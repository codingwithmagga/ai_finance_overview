"""Links to Paperless documents in the database; nothing here talks to Paperless.

A link belongs to exactly one transaction, series, or contract, and goes away
with it. Nothing here commits: the caller does.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import InstrumentedAttribute, Session

from finance_overview import recurring_series
from finance_overview.receipt_matching import name_key
from finance_overview.storage.models import CorrespondentPair, DocumentLink, Transaction


def counts_by(
    session: Session, column: InstrumentedAttribute[int | None]
) -> dict[int, int]:
    """The number of links per target of one kind, such as per series."""
    rows = session.execute(
        sa.select(column, sa.func.count()).where(column.is_not(None)).group_by(column)
    )
    return {target: count for target, count in rows if target is not None}


@dataclass(frozen=True)
class SeriesWithDocuments:
    id: int
    name: str | None
    document_count: int


def series_losing_documents(
    session: Session, transaction_ids: set[int]
) -> list[SeriesWithDocuments]:
    """The series with links that would have no payments left without these.

    Such a series disappears, and its links with it.
    """
    counts = counts_by(session, DocumentLink.series_id)
    return [
        SeriesWithDocuments(
            series_id, recurring_series.series_name(members), counts[series_id]
        )
        for series_id, members in sorted(
            recurring_series.members_by_series(session).items()
        )
        if series_id in counts and {t.id for t in members} <= transaction_ids
    ]


def remember_correspondent(
    session: Session, transaction: Transaction, correspondent_id: int | None
) -> None:
    """Keep the pair of a confirmed link, so that it ranks higher next time."""
    key = name_key(transaction.counterparty_name)
    if key is None or correspondent_id is None:
        return
    known = session.scalar(
        sa.select(CorrespondentPair.id).where(
            CorrespondentPair.counterparty == key,
            CorrespondentPair.correspondent_id == correspondent_id,
        )
    )
    if known is None:
        session.add(
            CorrespondentPair(
                counterparty=key,
                correspondent_id=correspondent_id,
                confirmed_at=datetime.now(UTC),
            )
        )
