"""Document links API: link Paperless documents to transactions, series, contracts.

Linking asks Paperless for a snapshot of the document: its title, date, and
checksum, never its content. Listing shows the snapshots and, if Paperless
answers, marks documents that it no longer has. Removing a link needs no
connection.
"""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Annotated, Self

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from finance_overview import document_links, paperless, paperless_client
from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.paperless import Tokens
from finance_overview.paperless_client import PaperlessError
from finance_overview.storage.models import (
    Contract,
    DocumentKind,
    DocumentLink,
    RecurringSeries,
    Transaction,
)

# Paperless numbers its documents with 32-bit integers.
MAX_DOCUMENT_ID = 2**31 - 1
CONNECTED = "connected"

TargetId = Annotated[int, Field(ge=1, le=MAX_ID)]
LinkId = Annotated[int, Path(ge=1, le=MAX_ID)]


class Refusal(StrEnum):
    TRANSACTION_NOT_FOUND = "transaction_not_found"
    SERIES_NOT_FOUND = "series_not_found"
    CONTRACT_NOT_FOUND = "contract_not_found"
    DOCUMENT_NOT_FOUND = "document_not_found"
    LINK_NOT_FOUND = "document_link_not_found"
    ALREADY_LINKED = "document_already_linked"
    # Exactly one of transaction, series, and contract.
    INVALID_TARGET = "invalid_document_target"


class Target(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_id: TargetId | None = None
    series_id: TargetId | None = None
    contract_id: TargetId | None = None

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        chosen = (self.transaction_id, self.series_id, self.contract_id)
        if sum(value is not None for value in chosen) != 1:
            raise ValueError(Refusal.INVALID_TARGET)
        return self


class LinkRequest(Target):
    document_id: Annotated[int, Field(strict=True, ge=1, le=MAX_DOCUMENT_ID)]
    kind: DocumentKind


class LinkView(BaseModel):
    id: int
    document_id: int
    kind: DocumentKind
    confirmed_at: datetime
    title: str | None
    document_date: date | None
    # True if Paperless no longer has it, None if Paperless was not asked.
    missing: bool | None
    # Opens the document in Paperless; None without a stored address.
    url: str | None


class LinkList(BaseModel):
    links: list[LinkView]
    # "connected", or the code of the refusal or problem that kept Paperless
    # from being asked. The snapshots are shown either way.
    paperless: str


router = APIRouter(prefix="/document-links")


@router.get("")
def list_links(
    session: DatabaseSession,
    tokens: Tokens,
    transaction_id: Annotated[int | None, Query(ge=1, le=MAX_ID)] = None,
    series_id: Annotated[int | None, Query(ge=1, le=MAX_ID)] = None,
    contract_id: Annotated[int | None, Query(ge=1, le=MAX_ID)] = None,
) -> LinkList:
    try:
        target = Target(
            transaction_id=transaction_id, series_id=series_id, contract_id=contract_id
        )
    except ValueError as error:
        raise HTTPException(422, Refusal.INVALID_TARGET) from error
    _require_target(session, target)
    links = session.scalars(
        sa.select(DocumentLink)
        .where(*_belongs_to(target))
        .order_by(DocumentLink.document_id, DocumentLink.id)
    ).all()
    status, existing = _existing(session, tokens, [link.document_id for link in links])
    return LinkList(
        links=[_view(session, link, existing) for link in links], paperless=status
    )


@router.post("", status_code=201)
def create_link(
    data: LinkRequest, session: DatabaseSession, tokens: Tokens
) -> LinkView:
    transaction = _require_target(session, data)
    already = session.scalar(
        sa.select(DocumentLink.id).where(
            *_belongs_to(data), DocumentLink.document_id == data.document_id
        )
    )
    if already is not None:
        raise HTTPException(409, Refusal.ALREADY_LINKED)
    connection = paperless.open_connection(session, tokens)
    try:
        snapshot = paperless_client.fetch_document(
            connection.address, connection.token, data.document_id
        )
    except PaperlessError as error:
        raise HTTPException(502, error.problem.value) from error
    if snapshot is None:
        raise HTTPException(404, Refusal.DOCUMENT_NOT_FOUND)
    now = datetime.now(UTC)
    link = DocumentLink(
        transaction_id=data.transaction_id,
        series_id=data.series_id,
        contract_id=data.contract_id,
        document_id=snapshot.id,
        kind=data.kind,
        confirmed_at=now,
        title=snapshot.title,
        document_date=snapshot.created,
        original_checksum=snapshot.original_checksum,
    )
    session.add(link)
    if transaction is not None:
        # Undoing its import then asks first.
        transaction.changed_manually_at = now
        document_links.remember_correspondent(
            session, transaction, snapshot.correspondent_id
        )
    session.commit()
    return _view(session, link, {snapshot.id})


@router.delete("/{link_id}", status_code=204)
def delete_link(link_id: LinkId, session: DatabaseSession) -> Response:
    link = session.get(DocumentLink, link_id)
    if link is None:
        raise HTTPException(404, Refusal.LINK_NOT_FOUND)
    if link.transaction_id is not None:
        transaction = session.get(Transaction, link.transaction_id)
        if transaction is not None:
            transaction.changed_manually_at = datetime.now(UTC)
    session.delete(link)
    session.commit()
    return Response(status_code=204)


def _belongs_to(target: Target) -> tuple[sa.ColumnElement[bool], ...]:
    if target.transaction_id is not None:
        return (DocumentLink.transaction_id == target.transaction_id,)
    if target.series_id is not None:
        return (DocumentLink.series_id == target.series_id,)
    return (DocumentLink.contract_id == target.contract_id,)


def _require_target(session: Session, target: Target) -> Transaction | None:
    """The transaction of the target, if it is one; raises if it is missing."""
    if target.transaction_id is not None:
        transaction = session.get(Transaction, target.transaction_id)
        if transaction is None:
            raise HTTPException(404, Refusal.TRANSACTION_NOT_FOUND)
        return transaction
    if target.series_id is not None:
        if session.get(RecurringSeries, target.series_id) is None:
            raise HTTPException(404, Refusal.SERIES_NOT_FOUND)
        return None
    if session.get(Contract, target.contract_id) is None:
        raise HTTPException(404, Refusal.CONTRACT_NOT_FOUND)
    return None


def _existing(
    session: Session, tokens: paperless.TokenVault, ids: list[int]
) -> tuple[str, set[int] | None]:
    """Which documents Paperless still has, or why it was not asked."""
    try:
        connection = paperless.open_connection(session, tokens)
    except HTTPException as refusal:
        return str(refusal.detail), None
    if not ids:
        return CONNECTED, None
    try:
        found = paperless_client.fetch_existing(
            connection.address, connection.token, ids
        )
    except PaperlessError as error:
        return error.problem.value, None
    return CONNECTED, found


def _view(session: Session, link: DocumentLink, existing: set[int] | None) -> LinkView:
    return LinkView(
        id=link.id,
        document_id=link.document_id,
        kind=link.kind,
        confirmed_at=link.confirmed_at,
        title=link.title,
        document_date=link.document_date,
        missing=None if existing is None else link.document_id not in existing,
        url=paperless.document_url(session, link.document_id),
    )
