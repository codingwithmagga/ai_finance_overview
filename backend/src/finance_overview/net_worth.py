"""The total of all accounts: the latest known value of each, and its history.

Values are added up per currency and never across currencies. A value is what
the data says and is never guessed:

- most accounts: the newest closing balance that an imported file stated;
- building savings accounts: the sum of their booked transactions, as on their
  own page, since a stated balance would count the same money twice;
- the cash of securities accounts: also the sum of the booked transactions,
  since brokers export no balance; one that a file did state comes first.
  Trades whose cash moves on another account leave none here;
- the holdings of securities accounts: quantity times the latest known closing
  price for each holding that has one, and the invested money for every other.
  The latter is their cost, not a market value, so the two are listed apart.

An account without any such value is listed as missing, so that it does not
drop out of the total unnoticed. In the history, an account counts from its
first value on, with its latest value until the next one. A holding counts with
its cost until its first price: earlier prices are not known.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from itertools import groupby

import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy.orm import Session

from finance_overview.accounts import DatabaseSession
from finance_overview.holding_math import market_value_minor, position_of
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.securities import (
    as_trade,
    lacks_cost,
    prices_by_security,
    trades_by_position,
)
from finance_overview.statement_files import FORMATS_WITH_CASH_ELSEWHERE
from finance_overview.statements import TransactionStatus
from finance_overview.storage.models import (
    Account,
    AccountType,
    ImportBatch,
    SecurityPrice,
    Transaction,
    current_transactions,
)

# A value that holds from its day until the next one.
Steps = list[tuple[date, int]]


class Basis(StrEnum):
    STATED = "stated"
    COMPUTED = "computed"
    COST = "cost"
    MARKET = "market"


# The holdings of an account come before its cash.
BASIS_ORDER = (Basis.MARKET, Basis.COST, Basis.STATED, Basis.COMPUTED)


class AccountValueView(BaseModel):
    account_id: int
    currency: str
    currency_exponent: int
    value_minor: int
    # The day of the balance, booking, or trade that the value comes from; for a
    # market value, the day of the oldest price in it.
    as_of: date
    basis: Basis
    # The imports start too late. Cost: more was sold than they show, or the cost
    # of securities that were transferred in is not entered. Cash of a
    # securities account: it is below zero, which a broker does not allow.
    incomplete: bool


class TotalPointView(BaseModel):
    date: date
    total_minor: int


class CurrencyTotalView(BaseModel):
    currency: str
    currency_exponent: int
    total_minor: int
    # Every day on which a value of the currency changed, oldest first.
    points: list[TotalPointView]


class NetWorthView(BaseModel):
    totals: list[CurrencyTotalView]
    accounts: list[AccountValueView]
    missing_account_ids: list[int]


router = APIRouter(prefix="/net-worth")


@router.get("")
def get_net_worth(session: DatabaseSession) -> NetWorthView:
    return net_worth(session)


class _Series:
    def __init__(
        self,
        account_id: int,
        currency: str,
        basis: Basis,
        steps: Steps,
        incomplete: bool = False,
        as_of: date | None = None,
    ) -> None:
        self.account_id = account_id
        self.currency = currency
        self.basis = basis
        self.steps = steps
        self.incomplete = incomplete
        self.as_of = as_of or steps[-1][0]


@dataclass(frozen=True)
class _Holding:
    steps: Steps
    quantity: Decimal
    # The day of the price that values it now, if one does.
    price_day: date | None
    cost_missing: bool


def net_worth(session: Session) -> NetWorthView:
    stated = _stated(session)
    series = [
        *stated,
        *_computed(session, {(s.account_id, s.currency) for s in stated}),
        *_securities(session),
    ]
    series.sort(key=lambda s: (s.account_id, s.currency, BASIS_ORDER.index(s.basis)))
    with_value = {s.account_id for s in series}
    account_ids = session.scalars(sa.select(Account.id).order_by(Account.id))
    by_currency: dict[str, list[Steps]] = defaultdict(list)
    for one in series:
        by_currency[one.currency].append(one.steps)
    totals = []
    for currency, steps in sorted(by_currency.items()):
        points = add_up(steps)
        totals.append(
            CurrencyTotalView(
                currency=currency,
                currency_exponent=CURRENCY_EXPONENTS[currency],
                total_minor=points[-1][1],
                points=[TotalPointView(date=d, total_minor=v) for d, v in points],
            )
        )
    return NetWorthView(
        totals=totals,
        accounts=[
            AccountValueView(
                account_id=one.account_id,
                currency=one.currency,
                currency_exponent=CURRENCY_EXPONENTS[one.currency],
                value_minor=one.steps[-1][1],
                as_of=one.as_of,
                basis=one.basis,
                incomplete=one.incomplete,
            )
            for one in series
        ],
        missing_account_ids=[i for i in account_ids if i not in with_value],
    )


def add_up(all_steps: Sequence[Steps]) -> Steps:
    """The sum of step series, each counting from its first day on."""
    changes = sorted(
        (day, index, value)
        for index, steps in enumerate(all_steps)
        for day, value in steps
    )
    latest: dict[int, int] = {}
    result: Steps = []
    for day, same_day in groupby(changes, key=lambda change: change[0]):
        for _, index, value in same_day:
            latest[index] = value
        result.append((day, sum(latest.values())))
    return result


def _stated(session: Session) -> list[_Series]:
    rows = session.execute(
        sa.select(
            ImportBatch.account_id,
            ImportBatch.closing_balance_currency,
            ImportBatch.closing_balance_date,
            ImportBatch.closing_balance_minor,
        )
        .join(Account, Account.id == ImportBatch.account_id)
        .where(
            Account.type != AccountType.BUILDING_SAVINGS,
            ImportBatch.closing_balance_minor.is_not(None),
        )
        .order_by(ImportBatch.id)
    )
    # The newest import wins for a day.
    by_day: dict[tuple[int, str], dict[date, int]] = defaultdict(dict)
    for account_id, currency, day, minor in rows:
        by_day[(account_id, currency)][day] = minor
    return [
        _Series(account_id, currency, Basis.STATED, sorted(days.items()))
        for (account_id, currency), days in by_day.items()
    ]


def _computed(session: Session, stated: set[tuple[int, str]]) -> list[_Series]:
    """The running sum of the bookings where no stated balance is used."""
    rows = session.execute(
        sa.select(
            Transaction.account_id,
            Account.type,
            Transaction.currency,
            Transaction.booking_date,
            sa.func.sum(Transaction.amount_minor),
        )
        .join(Account, Account.id == Transaction.account_id)
        .join(ImportBatch, ImportBatch.id == Transaction.import_batch_id)
        .where(
            # Their cash is part of the account that it moves on.
            ImportBatch.source_format.not_in(FORMATS_WITH_CASH_ELSEWHERE),
            Account.type.in_((AccountType.BUILDING_SAVINGS, AccountType.SECURITIES)),
            Transaction.status == TransactionStatus.BOOKED,
            Transaction.booking_date.is_not(None),
            current_transactions(),
        )
        .group_by(
            Transaction.account_id,
            Account.type,
            Transaction.currency,
            Transaction.booking_date,
        )
        .order_by(
            Transaction.account_id, Transaction.currency, Transaction.booking_date
        )
    )
    steps: dict[tuple[int, AccountType, str], Steps] = defaultdict(list)
    for account_id, account_type, currency, day, minor in rows:
        if (account_id, currency) in stated:
            continue
        own = steps[(account_id, account_type, currency)]
        own.append((day, (own[-1][1] if own else 0) + minor))
    return [
        _Series(
            account_id,
            currency,
            Basis.COMPUTED,
            own,
            incomplete=account_type is AccountType.SECURITIES and own[-1][1] < 0,
        )
        for (account_id, account_type, currency), own in steps.items()
    ]


def _securities(session: Session) -> list[_Series]:
    """Up to two series per account and currency: at market value and at cost."""
    prices = prices_by_security(session)
    holdings: dict[tuple[int, str], list[_Holding]] = defaultdict(list)
    for (account_id, symbol, currency), rows in trades_by_position(session).items():
        holdings[(account_id, currency)].append(
            _valued(rows, prices.get((symbol, currency), []))
        )
    found = []
    for key, own in holdings.items():
        at_market = [h for h in own if h.price_day is not None]
        # What was sold completely is worth nothing on either basis. It needs no
        # row of its own, but its past values belong to the history.
        sold = [h for h in own if h.price_day is None and h.quantity == 0]
        at_cost = [h for h in own if h.price_day is None and h.quantity != 0]
        if at_market:
            found.append(
                _Series(
                    *key,
                    Basis.MARKET,
                    add_up([h.steps for h in at_market + sold]),
                    # Not newer than the oldest price in it.
                    as_of=min(h.price_day for h in at_market),
                )
            )
        else:
            at_cost += sold
        if at_cost:
            found.append(
                _Series(
                    *key,
                    Basis.COST,
                    add_up([h.steps for h in at_cost]),
                    incomplete=any(h.quantity < 0 or h.cost_missing for h in at_cost),
                )
            )
    return found


def _valued(rows: Sequence[Transaction], prices: Sequence[SecurityPrice]) -> _Holding:
    """The value of a position on every day on which a trade or price changed it.

    It counts with its cost until the first price is known, and with the latest
    price from then on. Nothing is valued backwards.
    """
    exponent = CURRENCY_EXPONENTS[rows[0].currency]
    traded = {row.booking_date: index + 1 for index, row in enumerate(rows)}
    price_of_day = {price.day: price for price in prices}
    price: SecurityPrice | None = None
    position = position_of(())
    steps: Steps = []
    for day in sorted(traded.keys() | price_of_day.keys()):
        price = price_of_day.get(day, price)
        if day in traded:
            position = position_of(as_trade(row) for row in rows[: traded[day]])
        elif position.quantity <= 0:
            # A price changes nothing while nothing is held, or not yet.
            continue
        if price is not None and position.quantity > 0:
            value = market_value_minor(position.quantity, price.price, exponent)
        else:
            value = position.invested_minor
        steps.append((day, value))
    held_at_price = price is not None and position.quantity > 0
    return _Holding(
        steps,
        position.quantity,
        price.day if held_at_price else None,
        cost_missing=position.quantity != 0 and lacks_cost(rows),
    )
