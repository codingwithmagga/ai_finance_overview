"""Holdings of securities accounts: quantity, invested money, and market value.

The value needs a price from the optional price service (`security_prices`);
without one it stays unknown and is never estimated.
"""

from collections.abc import Iterable
from datetime import date
from decimal import Decimal

import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy.orm import Session

from finance_overview.accounts import DatabaseSession
from finance_overview.holding_math import Trade, market_value_minor, position_of
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.security_isins import entered_isins, takes_isin
from finance_overview.statements import (
    HOLDING_CHANGES,
    SECURITY_TRANSFERS,
    SecurityKind,
    TransactionStatus,
)
from finance_overview.storage.models import (
    SecurityPrice,
    Transaction,
    current_transactions,
)


class HoldingView(BaseModel):
    account_id: int
    symbol: str
    # Whether the symbol is a WKN, so that a price needs an ISIN from the user, and
    # the one they entered.
    takes_isin: bool
    isin: str | None
    # The name of the latest trade.
    name: str | None
    # Positions of one security in different currencies stay apart.
    currency: str
    currency_exponent: int
    # An exact decimal as text; negative if more was sold than the imports show.
    quantity: str
    # Cost of what is left, by the average cost of what was held before each sale.
    invested_minor: int
    bought_minor: int
    sold_minor: int
    # Proceeds of sales minus the average cost of what they sold; a loss is
    # negative. Nothing is said about what is still held.
    realized_minor: int
    incomplete: bool
    # Securities were transferred in and the user has not entered their cost, so
    # the invested money is too low and the gain is not known.
    cost_missing: bool
    last_booking_date: date
    # The latest known closing price, an exact decimal as text, with its trading
    # day and exchange; null without one.
    price: str | None
    price_date: date | None
    price_exchange: str | None
    # The currency of the quote if the price was converted, otherwise null.
    price_converted_from: str | None
    # Null without a price, for a closed position, and if the quantity is
    # incomplete. The gain is the value minus the invested money, and null if a
    # cost is missing.
    market_value_minor: int | None
    gain_minor: int | None


class Holdings(BaseModel):
    holdings: list[HoldingView]


router = APIRouter(prefix="/securities")


@router.get("/holdings")
def get_holdings(session: DatabaseSession) -> Holdings:
    return Holdings(holdings=holdings(session))


def plain(value: Decimal) -> str:
    return format(value.normalize(), "f")


def trades_by_position(
    session: Session,
) -> dict[tuple[int, str, str], list[Transaction]]:
    """The booked trades and transfers per account, symbol, and currency, in order.

    Within a day, transfers in and purchases come before sales, so that a sale is
    never taken for one of shares that arrived later the same day.
    """
    trades = session.scalars(
        sa.select(Transaction)
        .where(
            current_transactions(),
            Transaction.status == TransactionStatus.BOOKED,
            Transaction.kind.in_(HOLDING_CHANGES),
            Transaction.symbol.is_not(None),
            Transaction.booking_date.is_not(None),
        )
        .order_by(
            Transaction.booking_date,
            Transaction.kind != SecurityKind.TRANSFER_IN,
            Transaction.amount_minor.asc(),
            Transaction.id,
        )
    ).all()
    grouped: dict[tuple[int, str, str], list[Transaction]] = {}
    for trade in trades:
        key = (trade.account_id, trade.symbol, trade.currency)
        grouped.setdefault(key, []).append(trade)
    return grouped


def prices_by_security(session: Session) -> dict[tuple[str, str], list[SecurityPrice]]:
    """All prices per symbol and currency, the oldest first.

    Prices are stored under the ISIN; a WKN has those of the ISIN entered for it.
    """
    prices: dict[tuple[str, str], list[SecurityPrice]] = {}
    for price in session.scalars(sa.select(SecurityPrice).order_by(SecurityPrice.day)):
        prices.setdefault((price.symbol, price.currency), []).append(price)
    by_wkn = {
        (wkn, currency): found
        for wkn, isin in entered_isins(session).items()
        for (symbol, currency), found in prices.items()
        if symbol == isin
    }
    return prices | by_wkn


def latest_prices(session: Session) -> dict[tuple[str, str], SecurityPrice]:
    """The newest price per symbol and currency."""
    return {key: prices[-1] for key, prices in prices_by_security(session).items()}


def as_trade(row: Transaction) -> Trade:
    return Trade(
        row.quantity,
        row.amount_minor,
        row.reversal,
        transfer=row.kind in SECURITY_TRANSFERS,
        cost_minor=row.cost_minor or 0,
    )


def lacks_cost(rows: Iterable[Transaction]) -> bool:
    """Whether securities arrived whose cost the user has not entered."""
    return any(
        row.kind is SecurityKind.TRANSFER_IN and row.cost_minor is None for row in rows
    )


def holdings(session: Session) -> list[HoldingView]:
    """Every position that a booked trade created, in order of account and symbol."""
    grouped = trades_by_position(session)
    prices = latest_prices(session)
    isins = entered_isins(session)
    views = []
    for (account_id, symbol, currency), rows in sorted(grouped.items()):
        position = position_of(as_trade(row) for row in rows)
        cost_missing = lacks_cost(rows)
        price = prices.get((symbol, currency))
        value = (
            market_value_minor(
                position.quantity, price.price, CURRENCY_EXPONENTS[currency]
            )
            if price is not None and position.quantity > 0
            else None
        )
        views.append(
            HoldingView(
                account_id=account_id,
                symbol=symbol,
                takes_isin=takes_isin(symbol),
                isin=isins.get(symbol),
                name=rows[-1].security_name,
                currency=currency,
                currency_exponent=CURRENCY_EXPONENTS[currency],
                quantity=plain(position.quantity),
                invested_minor=position.invested_minor,
                bought_minor=position.bought_minor,
                sold_minor=position.sold_minor,
                realized_minor=position.realized_minor,
                incomplete=position.incomplete,
                cost_missing=cost_missing,
                last_booking_date=rows[-1].booking_date,
                price=plain(price.price) if price else None,
                price_date=price.day if price else None,
                price_exchange=price.exchange if price else None,
                price_converted_from=price.converted_from if price else None,
                market_value_minor=value,
                gain_minor=(
                    None
                    if value is None or cost_missing
                    else value - position.invested_minor
                ),
            )
        )
    return views
