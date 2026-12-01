"""Which periods of an account the imports cover, and which they leave out."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from itertools import pairwise

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview.statements import Period, Statement, TransactionStatus
from finance_overview.storage.models import (
    Account,
    ImportBatch,
    Transaction,
    TransactionSighting,
)

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class AccountCoverage:
    account_id: int
    last_imported_at: datetime | None
    # In order, neither overlapping nor adjacent.
    periods: list[Period]
    gaps: list[Period]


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
    result = []
    for account_id in session.scalars(sa.select(Account.id).order_by(Account.id)):
        own = [batch for batch in batches if batch.account_id == account_id]
        periods = [
            Period(batch.period_start, batch.period_end)
            if batch.period_start is not None
            else derived.get(batch.id)
            for batch in own
        ]
        covered = covered_periods(period for period in periods if period is not None)
        result.append(
            AccountCoverage(
                account_id=account_id,
                last_imported_at=max((b.imported_at for b in own), default=None),
                periods=covered,
                gaps=gaps_between(covered),
            )
        )
    return result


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
