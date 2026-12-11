"""Contract documents API: find a contract's documents in Paperless, read fields.

Suggestions search by the contract's provider and name, never by amount or
date, and are checked here before they are shown. Field values come from the
text of a document linked to the contract, through the transparent rules of
`contract_extraction`. Nothing is saved here: the user confirms each value,
and the contract is then changed through the contracts API. Document text is
read in memory only, never stored or logged.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy.orm import Session

from finance_overview import paperless, paperless_client
from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.config import PAPERLESS_MAX_SUGGESTIONS
from finance_overview.contract_extraction import Found, extract
from finance_overview.contract_terms import Duration, PaymentInterval, Renewal, Unit
from finance_overview.documents import CONNECTED, MAX_DOCUMENT_ID
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.paperless import Connection, Tokens
from finance_overview.paperless_client import (
    FoundDocument,
    NameResource,
    PaperlessError,
)
from finance_overview.receipt_matching import (
    PASSAGE_CHARS,
    WORD_PATTERN,
    name_words,
    names_match,
)
from finance_overview.storage.models import Contract, DocumentLink

ContractId = Annotated[int, Path(ge=1, le=MAX_ID)]
DocumentId = Annotated[int, Path(ge=1, le=MAX_DOCUMENT_ID)]
# Short words such as "AG" or "und" would find almost every correspondent.
MIN_LOOKUP_WORD_LENGTH = 3


class Refusal(StrEnum):
    CONTRACT_NOT_FOUND = "contract_not_found"
    LINK_NOT_FOUND = "document_link_not_found"
    DOCUMENT_NOT_FOUND = "document_not_found"


class Criterion(StrEnum):
    # The document's correspondent is the provider, or bears the contract's name.
    CORRESPONDENT = "correspondent"
    NAME_IN_TITLE = "name_in_title"
    NAME_IN_TEXT = "name_in_text"
    # It has a tag or document type that the user chose for contract documents.
    CONTRACT_DOCUMENT = "contract_document"


class SuggestionView(BaseModel):
    document_id: int
    title: str
    document_date: date | None
    correspondent: str | None
    criteria: list[Criterion]
    # The text around the name, to be shown as plain text only.
    passage: str | None
    # Links of this document to transactions, series, or other contracts.
    linked_elsewhere: int
    url: str | None


class SuggestionList(BaseModel):
    # "connected", or the code of the refusal or problem that kept Paperless
    # from being asked; then there are no suggestions.
    paperless: str
    suggestions: list[SuggestionView]


class FieldStatus(StrEnum):
    FOUND = "found"
    AMBIGUOUS = "ambiguous"
    MISSING = "missing"


class DurationValue(BaseModel):
    count: int
    unit: Unit


class RenewalValue(BaseModel):
    renewal: Renewal
    period: DurationValue | None


class PriceValue(BaseModel):
    amount_minor: int
    currency: str
    currency_exponent: int


class FieldView[T](BaseModel):
    status: FieldStatus
    # Only for a found field; ambiguous and missing ones stay empty.
    value: T | None
    # Where the value was read, as plain text; one per value if ambiguous.
    passages: list[str]


class Fields(BaseModel):
    contract_number: FieldView[str]
    start_date: FieldView[date]
    end_date: FieldView[date]
    minimum_term: FieldView[DurationValue]
    renewal: FieldView[RenewalValue]
    notice_period: FieldView[DurationValue]
    price: FieldView[PriceValue]
    payment_interval: FieldView[PaymentInterval]


class FieldSuggestions(BaseModel):
    document_id: int
    # The title stored with the link; the document's text is never sent whole.
    title: str | None
    fields: Fields


router = APIRouter(prefix="/contracts")


@router.get("/{contract_id}/document-suggestions")
def list_suggestions(
    contract_id: ContractId, session: DatabaseSession, tokens: Tokens
) -> SuggestionList:
    contract = _require_contract(session, contract_id)
    try:
        connection = paperless.open_connection(session, tokens)
    except HTTPException as refusal:
        return SuggestionList(paperless=str(refusal.detail), suggestions=[])
    try:
        suggestions = _suggest(session, connection, contract)
    except PaperlessError as error:
        return SuggestionList(paperless=error.problem.value, suggestions=[])
    return SuggestionList(paperless=CONNECTED, suggestions=suggestions)


@router.get("/{contract_id}/documents/{document_id}/fields")
def suggest_fields(
    contract_id: ContractId,
    document_id: DocumentId,
    session: DatabaseSession,
    tokens: Tokens,
) -> FieldSuggestions:
    """Contract fields the linked document states; nothing is saved."""
    _require_contract(session, contract_id)
    link = session.scalars(
        sa.select(DocumentLink)
        .where(
            DocumentLink.contract_id == contract_id,
            DocumentLink.document_id == document_id,
        )
        .limit(1)
    ).first()
    if link is None:
        raise HTTPException(404, Refusal.LINK_NOT_FOUND)
    connection = paperless.open_connection(session, tokens)
    try:
        content = paperless_client.fetch_content(
            connection.address, connection.token, document_id
        )
    except PaperlessError as error:
        raise HTTPException(502, error.problem.value) from error
    if content is None:
        raise HTTPException(404, Refusal.DOCUMENT_NOT_FOUND)
    found = extract(content)
    return FieldSuggestions(
        document_id=document_id,
        title=link.title,
        fields=Fields.model_validate(
            dict(
                contract_number=_field(found.contract_number, lambda v: v),
                start_date=_field(found.start_date, lambda v: v),
                end_date=_field(found.end_date, lambda v: v),
                minimum_term=_field(found.minimum_term, _duration),
                renewal=_field(
                    found.renewal,
                    lambda v: RenewalValue(
                        renewal=v.renewal,
                        period=None if v.period is None else _duration(v.period),
                    ),
                ),
                notice_period=_field(found.notice_period, _duration),
                price=_field(
                    found.price,
                    lambda v: PriceValue(
                        amount_minor=v.amount_minor,
                        currency=v.currency,
                        currency_exponent=CURRENCY_EXPONENTS[v.currency],
                    ),
                ),
                payment_interval=_field(found.payment_interval, lambda v: v),
            )
        ),
    )


def _field[T](found: Found[T], convert: Callable[[T], object]) -> dict[str, object]:
    """A field as Fields validates it."""
    return {
        "status": FieldStatus(found.status.value),
        "value": None if found.value is None else convert(found.value),
        "passages": list(found.passages),
    }


def _duration(duration: Duration) -> DurationValue:
    return DurationValue(count=duration.count, unit=duration.unit)


def _require_contract(session: Session, contract_id: int) -> Contract:
    contract = session.get(Contract, contract_id)
    if contract is None:
        raise HTTPException(404, Refusal.CONTRACT_NOT_FOUND)
    return contract


@dataclass(frozen=True)
class Wanted:
    """What a contract document of this contract looks like."""

    # The provider and the contract's name, each as its words.
    names: tuple[tuple[str, ...], ...]
    # The same words as written, with their accents, for the searches in
    # Paperless: it does not match "gebaude" to "Gebäude".
    written: tuple[tuple[str, ...], ...]
    tags: frozenset[int]
    document_types: frozenset[int]
    excluded_tags: frozenset[int]
    excluded_document_types: frozenset[int]

    @property
    def narrowed(self) -> bool:
        return bool(self.tags or self.document_types)


def _wanted(session: Session, contract: Contract) -> Wanted:
    names: list[tuple[str, ...]] = []
    written: list[tuple[str, ...]] = []
    for text in (contract.provider, contract.name):
        words = name_words(text or "")
        if words and words not in names:
            names.append(words)
            written.append(_written_words(text or ""))
    chosen = paperless.contract_document_settings(session)
    # Bank statements and similar documents that the user excluded from
    # receipt suggestions name every provider; they are no contract documents.
    receipts = paperless.suggestion_settings(session)
    return Wanted(
        names=tuple(names),
        written=tuple(written),
        tags=frozenset(chosen.tags),
        document_types=frozenset(chosen.document_types),
        excluded_tags=frozenset(receipts.excluded_tags),
        excluded_document_types=frozenset(receipts.excluded_document_types),
    )


def _written_words(text: str) -> tuple[str, ...]:
    """The words of a name as written, without its legal form."""
    kept = set(name_words(text))
    return tuple(
        word
        for word in WORD_PATTERN.findall(text.casefold())
        if name_words(word) and name_words(word)[0] in kept
    )


def _suggest(
    session: Session, connection: Connection, contract: Contract
) -> list[SuggestionView]:
    wanted = _wanted(session, contract)
    if not wanted.names:
        return []
    correspondents = _correspondents(connection, contract)
    found: dict[int, FoundDocument] = {}
    for search in _searches(wanted, set(correspondents)):
        for document in paperless_client.search_documents(
            connection.address, connection.token, search
        ):
            found.setdefault(document.id, document)
    linked_here = set(
        session.scalars(
            sa.select(DocumentLink.document_id).where(
                DocumentLink.contract_id == contract.id
            )
        )
    )
    candidates = [d for i, d in found.items() if i not in linked_here]
    names = _correspondent_names(connection, candidates, correspondents)
    evaluated = [
        e
        for d in candidates
        if (e := _evaluate(d, wanted, names, contract)) is not None
    ]
    evaluated.sort(key=_rank)
    best = evaluated[:PAPERLESS_MAX_SUGGESTIONS]
    elsewhere = _link_counts(session, {e.document.id for e in best})
    return [
        SuggestionView(
            document_id=e.document.id,
            title=e.document.title,
            document_date=e.document.created,
            correspondent=e.correspondent,
            criteria=list(e.criteria),
            passage=e.passage,
            linked_elsewhere=elsewhere.get(e.document.id, 0),
            url=paperless.document_url(session, e.document.id),
        )
        for e in best
    ]


def _correspondents(connection: Connection, contract: Contract) -> dict[int, str]:
    """Correspondents whose name matches the provider or the contract's name."""
    matching: dict[int, str] = {}
    for text in (contract.provider, contract.name):
        words = [
            w for w in _written_words(text or "") if len(w) >= MIN_LOOKUP_WORD_LENGTH
        ]
        if not text or not words:
            continue
        # The longest word narrows the most; the whole name is checked here.
        listed = paperless_client.find_correspondents(
            connection.address, connection.token, max(words, key=len)
        )
        matching |= {i: n for i, n in listed.items() if names_match(text, n)}
    return matching


def _searches(wanted: Wanted, correspondents: set[int]) -> list[dict[str, str]]:
    base: dict[str, str] = {}
    if wanted.excluded_tags:
        base["tags__id__none"] = _listed(wanted.excluded_tags)
    if wanted.excluded_document_types:
        base["document_type__id__none"] = _listed(wanted.excluded_document_types)
    # Paperless combines filters with "and"; a tag or a type is asked apart.
    narrowings: list[dict[str, str]] = []
    if wanted.tags:
        narrowings.append({"tags__id__in": _listed(wanted.tags)})
    if wanted.document_types:
        narrowings.append({"document_type__id__in": _listed(wanted.document_types)})
    lookups: list[dict[str, str]] = [
        # All words of the name, in any order: the full-text search ranks them.
        {"query": " ".join(words)}
        for words in wanted.written
    ]
    if correspondents:
        lookups.append(
            {"correspondent__id__in": _listed(correspondents), "ordering": "-created"}
        )
    return [
        base | narrowing | lookup
        for lookup in lookups
        for narrowing in (narrowings or [{}])
    ]


def _listed(ids: set[int] | frozenset[int]) -> str:
    return ",".join(map(str, sorted(ids)))


def _correspondent_names(
    connection: Connection,
    documents: list[FoundDocument],
    known: dict[int, str],
) -> dict[int, str]:
    unknown = {
        d.correspondent_id
        for d in documents
        if d.correspondent_id is not None and d.correspondent_id not in known
    }
    if not unknown:
        return known
    return known | paperless_client.fetch_names(
        connection.address, connection.token, NameResource.CORRESPONDENTS, unknown
    )


@dataclass(frozen=True)
class Evaluated:
    document: FoundDocument
    correspondent: str | None
    criteria: tuple[Criterion, ...]
    passage: str | None


def _evaluate(
    document: FoundDocument,
    wanted: Wanted,
    names: dict[int, str],
    contract: Contract,
) -> Evaluated | None:
    """A suggestion if the document names the contract; checked again locally."""
    if not wanted.excluded_tags.isdisjoint(document.tag_ids) or (
        document.document_type_id in wanted.excluded_document_types
    ):
        return None
    chosen = not wanted.tags.isdisjoint(document.tag_ids) or (
        document.document_type_id in wanted.document_types
    )
    if wanted.narrowed and not chosen:
        return None
    correspondent = (
        None
        if document.correspondent_id is None
        else names.get(document.correspondent_id)
    )
    texts = [t for t in (contract.provider, contract.name) if t]
    criteria: list[Criterion] = []
    if correspondent is not None and any(names_match(t, correspondent) for t in texts):
        criteria.append(Criterion.CORRESPONDENT)
    title_words = set(name_words(document.title))
    content_words = set(name_words(document.content))
    if any(set(words) <= title_words for words in wanted.names):
        criteria.append(Criterion.NAME_IN_TITLE)
    elif any(set(words) <= content_words for words in wanted.names):
        criteria.append(Criterion.NAME_IN_TEXT)
    if not criteria:
        return None
    if wanted.narrowed:
        criteria.append(Criterion.CONTRACT_DOCUMENT)
    return Evaluated(
        document=document,
        correspondent=correspondent,
        criteria=tuple(criteria),
        passage=_passage(document.content, wanted, content_words),
    )


def _passage(content: str, wanted: Wanted, content_words: set[str]) -> str | None:
    """The text around the first word of a name that the content contains."""
    for words in wanted.names:
        if not set(words) <= content_words:
            continue
        match = re.search(rf"(?<!\w){re.escape(words[0])}(?!\w)", content, re.I)
        if match is not None:
            start = max(0, match.start() - PASSAGE_CHARS)
            end = min(len(content), match.end() + PASSAGE_CHARS)
            return " ".join(content[start:end].split())
    return None


def _rank(evaluated: Evaluated) -> tuple[bool, bool, int, int]:
    """The correspondent first, then the name in the title, then newer."""
    created = evaluated.document.created
    return (
        Criterion.CORRESPONDENT not in evaluated.criteria,
        Criterion.NAME_IN_TITLE not in evaluated.criteria,
        # Undated documents last; then newer before older.
        -created.toordinal() if created else 1,
        evaluated.document.id,
    )


def _link_counts(session: Session, document_ids: set[int]) -> dict[int, int]:
    """Links of these documents; those of this contract were left out before."""
    rows = session.execute(
        sa.select(DocumentLink.document_id, sa.func.count())
        .where(DocumentLink.document_id.in_(document_ids))
        .group_by(DocumentLink.document_id)
    )
    return {document_id: count for document_id, count in rows}
