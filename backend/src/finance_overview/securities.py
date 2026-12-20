"""Holdings of securities accounts: quantity and invested money, no market prices."""

from datetime import date
from decimal import Decimal

import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy.orm import Session

from finance_overview.accounts import DatabaseSession
from finance_overview.holding_math import Trade, position_of
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.statements import TRADES, TransactionStatus
from finance_overview.storage.models import Transaction, current_transactions


class HoldingView(BaseModel):
    account_id: int
    symbol: str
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
    last_booking_date: date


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
    """The booked trades per account, symbol, and currency, in booking order.

    Within a day, purchases come before sales, so that a sale is never taken for
    one of shares that were bought later the same day.
    """
    trades = session.scalars(
        sa.select(Transaction)
        .where(
            current_transactions(),
            Transaction.status == TransactionStatus.BOOKED,
            Transaction.kind.in_(TRADES),
            Transaction.symbol.is_not(None),
            Transaction.booking_date.is_not(None),
        )
        .order_by(
            Transaction.booking_date,
            Transaction.amount_minor.asc(),
            Transaction.id,
        )
    ).all()
    grouped: dict[tuple[int, str, str], list[Transaction]] = {}
    for trade in trades:
        key = (trade.account_id, trade.symbol, trade.currency)
        grouped.setdefault(key, []).append(trade)
    return grouped


def as_trade(row: Transaction) -> Trade:
    return Trade(row.quantity, row.amount_minor, row.reversal)


def holdings(session: Session) -> list[HoldingView]:
    """Every position that a booked trade created, in order of account and symbol."""
    grouped = trades_by_position(session)
    views = []
    for (account_id, symbol, currency), rows in sorted(grouped.items()):
        position = position_of(as_trade(row) for row in rows)
        views.append(
            HoldingView(
                account_id=account_id,
                symbol=symbol,
                name=rows[-1].security_name,
                currency=currency,
                currency_exponent=CURRENCY_EXPONENTS[currency],
                quantity=plain(position.quantity),
                invested_minor=position.invested_minor,
                bought_minor=position.bought_minor,
                sold_minor=position.sold_minor,
                realized_minor=position.realized_minor,
                incomplete=position.incomplete,
                last_booking_date=rows[-1].booking_date,
            )
        )
    return views
