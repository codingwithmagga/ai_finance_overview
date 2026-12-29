"""Which periods of an account the imports cover, and which they leave out."""

from calendar import monthrange
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from itertools import pairwise

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview.statements import (
    ParsedTransaction,
    Period,
    Statement,
    TransactionStatus,
)
from finance_overview.storage.models import (
    Account,
    EmptyPeriod,
    ImportBatch,
    Transaction,
    TransactionSighting,
)

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class ConfirmedEmpty:
    id: int
    start: date
    end: date


@dataclass(frozen=True)
class AccountCoverage:
    account_id: int
    last_imported_at: datetime | None
    # In order, neither overlapping nor adjacent; imports and the periods that
    # the user confirmed had no transactions.
    periods: list[Period]
    gaps: list[Period]
    # In order of their start.
    confirmed_empty: list[ConfirmedEmpty]


class NotAGap(Exception):
    """The days are not all inside one gap of the account."""


class CurrentRefusal(StrEnum):
    # No import covers a day, so there is nothing to continue from.
    NOTHING_COVERED = "nothing_covered"
    ALREADY_COVERED = "already_covered"
    DAY_NOT_OVER = "day_not_over"


class NotCurrent(Exception):
    """The account cannot be stated as current until the day."""

    def __init__(self, reason: CurrentRefusal) -> None:
        super().__init__(reason)
        self.reason = reason


def upload_period(statements: Sequence[Statement]) -> Period | None:
    """The days that one upload is about.

    A report says so itself, or else its booked transactions tell. The reports of
    one upload belong to one export, so the days between them count too.
    """
    days: list[date] = []
    for statement in statements:
        if statement.period is not None:
            days += (statement.period.start, statement.period.end)
        else:
            days += (
                transaction.booking_date
                for transaction in statement.transactions
                if transaction.status is TransactionStatus.BOOKED
            )
    return Period(min(days), max(days)) if days else None


def months_of(
    transactions: Iterable[ParsedTransaction], today: date
) -> tuple[str, ...]:
    """The months, such as "2026-03", that an export of these can be about.

    Purchases count too: a card export for one month can hold purchases that
    were only booked in the next. A month without a finished day is left out.
    """
    days = {
        day
        for transaction in transactions
        if transaction.status is TransactionStatus.BOOKED
        for day in (transaction.booking_date, transaction.purchase_date)
        if day is not None and day.replace(day=1) < today
    }
    return tuple(sorted({f"{day.year:04d}-{day.month:02d}" for day in days}))


def month_period(month: str, today: date) -> Period:
    """The finished days of a month: later exports can still add to today."""
    first = date.fromisoformat(f"{month}-01")
    last = first.replace(day=monthrange(first.year, first.month)[1])
    return Period(first, min(last, today - ONE_DAY))


def covered_periods(imported: Iterable[Period]) -> list[Period]:
    covered: list[Period] = []
    for period in sorted(imported, key=lambda p: p.start):
        if covered and period.start <= covered[-1].end + ONE_DAY:
            end = max(covered[-1].end, period.end)
            covered[-1] = Period(covered[-1].start, end)
        else:
            covered.append(period)
    return covered


def gaps_between(covered: Sequence[Period]) -> list[Period]:
    return [
        Period(earlier.end + ONE_DAY, later.start - ONE_DAY)
        for earlier, later in pairwise(covered)
    ]


def account_coverage(session: Session) -> list[AccountCoverage]:
    """The coverage of every account, in the order of their creation."""
    batches = session.scalars(sa.select(ImportBatch).order_by(ImportBatch.id)).all()
    derived = _periods_from_transactions(session)
    empty = session.scalars(
        sa.select(EmptyPeriod).order_by(EmptyPeriod.start, EmptyPeriod.id)
    ).all()
    result = []
    for account_id in session.scalars(sa.select(Account.id).order_by(Account.id)):
        own = [batch for batch in batches if batch.account_id == account_id]
        confirmed = [
            ConfirmedEmpty(id=e.id, start=e.start, end=e.end)
            for e in empty
            if e.account_id == account_id
        ]
        periods = [
            Period(batch.period_start, batch.period_end)
            if batch.period_start is not None
            else derived.get(batch.id)
            for batch in own
        ]
        covered = covered_periods(
            [
                *(period for period in periods if period is not None),
                *(Period(c.start, c.end) for c in confirmed),
            ]
        )
        result.append(
            AccountCoverage(
                account_id=account_id,
                last_imported_at=max((b.imported_at for b in own), default=None),
                periods=covered,
                gaps=gaps_between(covered),
                confirmed_empty=confirmed,
            )
        )
    return result


def confirm_empty(session: Session, account_id: int, period: Period) -> EmptyPeriod:
    """Record that nothing was booked on these days, which lie in one gap.

    Raises NotAGap otherwise, so that no imported day is declared empty.
    """
    coverage = _coverage_of(session, account_id)
    if not any(
        gap.start <= period.start and period.end <= gap.end for gap in coverage.gaps
    ):
        raise NotAGap
    return _add_empty(session, account_id, period)


def state_current(
    session: Session, account_id: int, until: date, today: date
) -> EmptyPeriod:
    """Record that nothing was booked from the last covered day until this one.

    Without a stated period, an import ends at its last booking, although the
    export may have been about more days. Raises NotCurrent if the day is
    covered already or not over yet.
    """
    covered = _coverage_of(session, account_id).periods
    if not covered:
        raise NotCurrent(CurrentRefusal.NOTHING_COVERED)
    if until >= today:
        raise NotCurrent(CurrentRefusal.DAY_NOT_OVER)
    if until <= covered[-1].end:
        raise NotCurrent(CurrentRefusal.ALREADY_COVERED)
    return _add_empty(session, account_id, Period(covered[-1].end + ONE_DAY, until))


def _coverage_of(session: Session, account_id: int) -> AccountCoverage:
    (coverage,) = (c for c in account_coverage(session) if c.account_id == account_id)
    return coverage


def _add_empty(session: Session, account_id: int, period: Period) -> EmptyPeriod:
    empty = EmptyPeriod(
        account_id=account_id,
        start=period.start,
        end=period.end,
        confirmed_at=datetime.now(UTC),
    )
    session.add(empty)
    return empty


def _periods_from_transactions(session: Session) -> dict[int, Period]:
    """For imports without a stored period: from the booked entries they hold."""
    held = sa.union_all(
        sa.select(Transaction.import_batch_id, Transaction.booking_date).where(
            Transaction.status == TransactionStatus.BOOKED
        ),
        sa.select(
            TransactionSighting.import_batch_id, TransactionSighting.booking_date
        ),
    ).subquery()
    query = (
        sa.select(
            held.c.import_batch_id,
            sa.func.min(held.c.booking_date),
            sa.func.max(held.c.booking_date),
        )
        .join(ImportBatch, ImportBatch.id == held.c.import_batch_id)
        .where(ImportBatch.period_start.is_(None))
        .group_by(held.c.import_batch_id)
    )
    return {
        batch_id: Period(start, end) for batch_id, start, end in session.execute(query)
    }
