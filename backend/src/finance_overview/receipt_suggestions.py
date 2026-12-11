"""Receipt suggestions API: Paperless documents that may belong to a transaction.

Paperless is searched within a window around the transaction's date, and
every result is checked here with the rules of `receipt_matching`. Nothing is
linked automatically: the user confirms a suggestion by linking it (see
`documents`) or rejects it, and rejected documents do not return. Document
content is checked in memory and never stored or logged.
"""

from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from finance_overview import paperless, paperless_client
from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.config import PAPERLESS_MAX_SUGGESTIONS
from finance_overview.documents import CONNECTED, MAX_DOCUMENT_ID
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.paperless import Connection, Tokens
from finance_overview.paperless_client import (
    FoundDocument,
    NameResource,
    PaperlessError,
)
from finance_overview.receipt_matching import (
    Candidate,
    Criterion,
    Facts,
    Level,
    amount_phrase,
    amount_search_text,
    evaluate,
    name_key,
    rank,
)
from finance_overview.recurrence import Interval
from finance_overview.storage.models import (
    CorrespondentPair,
    DocumentLink,
    DocumentRejection,
    RecurringMember,
    RecurringSeries,
    SeriesStatus,
    Transaction,
)

TransactionId = Annotated[int, Path(ge=1, le=MAX_ID)]
DocumentId = Annotated[int, Path(ge=1, le=MAX_DOCUMENT_ID)]


class Refusal(StrEnum):
    TRANSACTION_NOT_FOUND = "transaction_not_found"


class SuggestionView(BaseModel):
    document_id: int
    title: str
    document_date: date
    correspondent: str | None
    level: Level
    criteria: list[Criterion]
    # The text around the amount, to be shown as plain text only.
    passage: str | None
    # Links of this document to other transactions, series, or contracts.
    linked_elsewhere: int
    url: str | None


class SuggestionList(BaseModel):
    # "connected", or the code of the refusal or problem that kept Paperless
    # from being asked; then there are no suggestions.
    paperless: str
    # The days searched around the reference date; None if nothing was searched.
    window_days: int | None
    suggestions: list[SuggestionView]


router = APIRouter(prefix="/transactions")


@router.get("/{transaction_id}/document-suggestions")
def list_suggestions(
    transaction_id: TransactionId, session: DatabaseSession, tokens: Tokens
) -> SuggestionList:
    transaction = _require_transaction(session, transaction_id)
    try:
        connection = paperless.open_connection(session, tokens)
    except HTTPException as refusal:
        return SuggestionList(
            paperless=str(refusal.detail), window_days=None, suggestions=[]
        )
    facts = _facts(session, transaction)
    if facts is None:
        return SuggestionList(paperless=CONNECTED, window_days=None, suggestions=[])
    try:
        suggestions = _suggest(session, connection, transaction, facts)
    except PaperlessError as error:
        return SuggestionList(
            paperless=error.problem.value, window_days=None, suggestions=[]
        )
    return SuggestionList(
        paperless=CONNECTED, window_days=facts.window_days, suggestions=suggestions
    )


@router.post(
    "/{transaction_id}/document-suggestions/{document_id}/rejection",
    status_code=204,
)
def reject_suggestion(
    transaction_id: TransactionId, document_id: DocumentId, session: DatabaseSession
) -> Response:
    """The document does not belong to the transaction; it is not suggested again."""
    transaction = _require_transaction(session, transaction_id)
    already = session.scalar(
        sa.select(DocumentRejection.id).where(
            DocumentRejection.transaction_id == transaction_id,
            DocumentRejection.document_id == document_id,
        )
    )
    if already is None:
        now = datetime.now(UTC)
        session.add(
            DocumentRejection(
                transaction_id=transaction_id, document_id=document_id, rejected_at=now
            )
        )
        # A decision of the user: undoing the import asks first.
        transaction.changed_manually_at = now
        session.commit()
    return Response(status_code=204)


def _require_transaction(session: Session, transaction_id: int) -> Transaction:
    transaction = session.get(Transaction, transaction_id)
    if transaction is None:
        raise HTTPException(404, Refusal.TRANSACTION_NOT_FOUND)
    return transaction


def _facts(session: Session, transaction: Transaction) -> Facts | None:
    """What the search uses; None without a date to search around."""
    reference = transaction.purchase_date or transaction.booking_date
    if reference is None:
        return None
    settings = paperless.suggestion_settings(session)
    yearly = _in_yearly_series(session, transaction.id)
    key = name_key(transaction.counterparty_name)
    remembered = (
        set(
            session.scalars(
                sa.select(CorrespondentPair.correspondent_id).where(
                    CorrespondentPair.counterparty == key
                )
            )
        )
        if key
        else set()
    )
    return Facts(
        amounts=_amounts(transaction),
        counterparty=transaction.counterparty_name,
        reference_date=reference,
        window_days=settings.yearly_window_days if yearly else settings.window_days,
        remembered_correspondents=frozenset(remembered),
        excluded_tags=frozenset(settings.excluded_tags),
        excluded_document_types=frozenset(settings.excluded_document_types),
    )


def _amounts(transaction: Transaction) -> tuple[tuple[int, str], ...]:
    """The booked amount, then the foreign amount of a card payment."""
    amounts: list[tuple[int, str]] = []
    # Zero would match every "0,00" in a document.
    if transaction.amount_minor != 0:
        amounts.append((transaction.amount_minor, transaction.currency))
    original = transaction.original_amount_minor
    currency = transaction.original_currency
    if original and currency in CURRENCY_EXPONENTS and currency != transaction.currency:
        amounts.append((original, currency))
    return tuple(amounts)


def _in_yearly_series(session: Session, transaction_id: int) -> bool:
    return (
        session.scalar(
            sa.select(RecurringSeries.id)
            .join(RecurringMember, RecurringMember.series_id == RecurringSeries.id)
            .where(
                RecurringMember.transaction_id == transaction_id,
                RecurringSeries.status == SeriesStatus.CONFIRMED,
                RecurringSeries.interval == Interval.YEARLY,
            )
        )
        is not None
    )


def _searches(facts: Facts) -> list[dict[str, str]]:
    window = timedelta(days=facts.window_days)
    base = {
        "created__gte": (facts.reference_date - window).isoformat(),
        "created__lte": (facts.reference_date + window).isoformat(),
    }
    # Excluded documents are left out by Paperless and checked again here.
    if facts.excluded_tags:
        base["tags__id__none"] = ",".join(map(str, sorted(facts.excluded_tags)))
    if facts.excluded_document_types:
        base["document_type__id__none"] = ",".join(
            map(str, sorted(facts.excluded_document_types))
        )
    searches: list[dict[str, str]] = []
    for minor, currency in facts.amounts:
        searches.append(
            base | {"content__icontains": amount_search_text(minor, currency)}
        )
        # Quoted: an amount like 49,99 would otherwise be two terms.
        searches.append(base | {"query": amount_phrase(minor, currency)})
    if facts.remembered_correspondents:
        listed = ",".join(map(str, sorted(facts.remembered_correspondents)))
        searches.append(base | {"correspondent__id__in": listed})
    return searches


def _suggest(
    session: Session, connection: Connection, transaction: Transaction, facts: Facts
) -> list[SuggestionView]:
    found: dict[int, FoundDocument] = {}
    for search in _searches(facts):
        for document in paperless_client.search_documents(
            connection.address, connection.token, search
        ):
            found.setdefault(document.id, document)
    for decided in _decided(session, transaction.id):
        found.pop(decided, None)
    correspondent_ids = {
        d.correspondent_id for d in found.values() if d.correspondent_id is not None
    }
    names = (
        paperless_client.fetch_names(
            connection.address,
            connection.token,
            NameResource.CORRESPONDENTS,
            correspondent_ids,
        )
        if correspondent_ids
        else {}
    )
    evaluated = (
        evaluate(_candidate(document, names), facts) for document in found.values()
    )
    best = rank(s for s in evaluated if s is not None)[:PAPERLESS_MAX_SUGGESTIONS]
    elsewhere = _links_elsewhere(session, {s.document_id for s in best})
    return [
        SuggestionView(
            document_id=s.document_id,
            title=s.title,
            document_date=s.created,
            correspondent=s.correspondent_name,
            level=s.level,
            criteria=list(s.criteria),
            passage=s.passage,
            linked_elsewhere=elsewhere.get(s.document_id, 0),
            url=paperless.document_url(session, s.document_id),
        )
        for s in best
    ]


def _candidate(document: FoundDocument, names: dict[int, str]) -> Candidate:
    return Candidate(
        id=document.id,
        title=document.title,
        created=document.created,
        correspondent_id=document.correspondent_id,
        correspondent_name=(
            None
            if document.correspondent_id is None
            else names.get(document.correspondent_id)
        ),
        document_type_id=document.document_type_id,
        tag_ids=document.tag_ids,
        content=document.content,
    )


def _decided(session: Session, transaction_id: int) -> set[int]:
    """Documents already linked to the transaction or rejected for it."""
    linked = session.scalars(
        sa.select(DocumentLink.document_id).where(
            DocumentLink.transaction_id == transaction_id
        )
    )
    rejected = session.scalars(
        sa.select(DocumentRejection.document_id).where(
            DocumentRejection.transaction_id == transaction_id
        )
    )
    return set(linked) | set(rejected)


def _links_elsewhere(session: Session, document_ids: set[int]) -> dict[int, int]:
    """Links of these documents; those of the transaction itself were removed."""
    rows = session.execute(
        sa.select(DocumentLink.document_id, sa.func.count())
        .where(DocumentLink.document_id.in_(document_ids))
        .group_by(DocumentLink.document_id)
    )
    return {document_id: count for document_id, count in rows}
