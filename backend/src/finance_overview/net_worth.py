"""The total of all accounts: the latest known value of each, and its history.

Values are added up per currency and never across currencies. A value is what
the data says and is never guessed:

- most accounts: the newest closing balance that an imported file stated;
- building savings accounts: the sum of their booked transactions, as on their
  own page, since a stated balance would count the same money twice;
- securities accounts: the invested money of their holdings. That is their
  cost, not a market value.

An account without any such value is listed as missing, so that it does not
drop out of the total unnoticed. In the history, an account counts from its
first value on, with its latest value until the next one.
"""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import date
from enum import StrEnum
from itertools import groupby

import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy.orm import Session

from finance_overview.accounts import DatabaseSession
from finance_overview.holding_math import position_of
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.securities import as_trade, trades_by_position
from finance_overview.statements import TransactionStatus
from finance_overview.storage.models import (
    Account,
    AccountType,
    ImportBatch,
    Transaction,
    current_transactions,
)

# A value that holds from its day until the next one.
Steps = list[tuple[date, int]]


class Basis(StrEnum):
    STATED = "stated"
    COMPUTED = "computed"
    COST = "cost"


class AccountValueView(BaseModel):
    account_id: int
    currency: str
    currency_exponent: int
    value_minor: int
    # The day of the balance, booking, or trade that the value comes from.
    as_of: date
    basis: Basis
    # Cost only: more was sold than the imports show, so the cost is too low.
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
    ) -> None:
        self.account_id = account_id
        self.currency = currency
        self.basis = basis
        self.steps = steps
        self.incomplete = incomplete


def net_worth(session: Session) -> NetWorthView:
    series = [
        *_stated(session),
        *_computed(session),
        *_cost(session),
    ]
    series.sort(key=lambda s: (s.account_id, s.currency, s.basis))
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
                as_of=one.steps[-1][0],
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


def _computed(session: Session) -> list[_Series]:
    rows = session.execute(
        sa.select(
            Transaction.account_id,
            Transaction.currency,
            Transaction.booking_date,
            sa.func.sum(Transaction.amount_minor),
        )
        .join(Account, Account.id == Transaction.account_id)
        .where(
            Account.type == AccountType.BUILDING_SAVINGS,
            Transaction.status == TransactionStatus.BOOKED,
            Transaction.booking_date.is_not(None),
            current_transactions(),
        )
        .group_by(
            Transaction.account_id, Transaction.currency, Transaction.booking_date
        )
        .order_by(
            Transaction.account_id, Transaction.currency, Transaction.booking_date
        )
    )
    steps: dict[tuple[int, str], Steps] = defaultdict(list)
    for account_id, currency, day, minor in rows:
        own = steps[(account_id, currency)]
        own.append((day, (own[-1][1] if own else 0) + minor))
    return [
        _Series(account_id, currency, Basis.COMPUTED, own)
        for (account_id, currency), own in steps.items()
    ]


def _cost(session: Session) -> list[_Series]:
    per_account: dict[tuple[int, str], list[Steps]] = defaultdict(list)
    incomplete: dict[tuple[int, str], bool] = defaultdict(bool)
    for (account_id, _, currency), rows in trades_by_position(session).items():
        key = (account_id, currency)
        steps = list(_invested_after_each_day(rows))
        per_account[key].append(steps)
        incomplete[key] |= position_of(as_trade(row) for row in rows).incomplete
    return [
        _Series(*key, Basis.COST, add_up(all_steps), incomplete[key])
        for key, all_steps in per_account.items()
    ]


def _invested_after_each_day(rows: Sequence[Transaction]) -> Iterable[tuple[date, int]]:
    for index, row in enumerate(rows):
        last_of_day = index + 1 == len(rows) or rows[index + 1].booking_date != (
            row.booking_date
        )
        if last_of_day and row.booking_date is not None:
            position = position_of(as_trade(r) for r in rows[: index + 1])
            yield row.booking_date, position.invested_minor
