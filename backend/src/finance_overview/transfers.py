"""The API of transfers between own accounts."""

from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from finance_overview import transferring
from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.storage.models import (
    Transaction,
    Transfer,
    TransferSource,
    current_transactions,
)
from finance_overview.transactions import (
    MAX_PAGE,
    MAX_PAGE_SIZE,
    TransactionItem,
    item_of,
)
from finance_overview.transfer_matching import Certainty

TransferId = Annotated[int, Path(ge=1, le=MAX_ID)]
TransactionIds = Annotated[
    list[Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]],
    Field(min_length=1, max_length=2),
]

_STATUS = {
    transferring.Refusal.TRANSACTION_NOT_FOUND: 404,
    transferring.Refusal.TRANSFER_NOT_FOUND: 404,
    transferring.Refusal.ALREADY_LINKED: 409,
    transferring.Refusal.INVALID_TRANSFER: 422,
}


class LinkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A pair, or one transaction whose other side is not imported.
    transaction_ids: TransactionIds


class RejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_ids: Annotated[TransactionIds, Field(min_length=2)]


class TransferItem(BaseModel):
    id: int
    source: TransferSource
    # The outgoing side first.
    transactions: list[TransactionItem]


class TransferList(BaseModel):
    items: list[TransferItem]
    total: int


class SuggestionItem(BaseModel):
    outgoing: TransactionItem
    incoming: TransactionItem
    certainty: Certainty


class Detection(BaseModel):
    # Certain pairs that were linked by this search.
    linked: int
    # What the user has to decide.
    suggestions: list[SuggestionItem]


router = APIRouter(prefix="/transfers")


@router.get("")
def list_transfers(
    session: DatabaseSession,
    page: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 50,
) -> TransferList:
    total = session.execute(sa.select(sa.func.count(Transfer.id))).scalar_one()
    transfers = session.scalars(
        sa.select(Transfer)
        .order_by(Transfer.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return TransferList(items=[_view(session, t) for t in transfers], total=total)


@router.post("/detect")
def detect(session: DatabaseSession) -> Detection:
    """Link the certain pairs and list the others for a decision."""
    linked = transferring.link_certain(session)
    session.commit()
    return Detection(
        linked=linked,
        suggestions=[
            SuggestionItem(
                outgoing=item_of(s.outgoing),
                incoming=item_of(s.incoming),
                certainty=s.certainty,
            )
            for s in transferring.suggestions(session)
        ],
    )


@router.post("", status_code=201)
def link_transfer(data: LinkRequest, session: DatabaseSession) -> TransferItem:
    ids = data.transaction_ids
    if len(set(ids)) != len(ids):
        raise HTTPException(422, transferring.Refusal.INVALID_TRANSFER)
    transfer = _guarded(
        session, lambda: transferring.link(session, _transactions(session, ids))
    )
    session.commit()
    return _view(session, transfer)


@router.delete("/{transfer_id}", status_code=204)
def unlink_transfer(transfer_id: TransferId, session: DatabaseSession) -> Response:
    transfer = session.get(Transfer, transfer_id)
    if transfer is None:
        raise HTTPException(404, transferring.Refusal.TRANSFER_NOT_FOUND)
    transferring.unlink(session, transfer)
    session.commit()
    return Response(status_code=204)


@router.post("/rejections", status_code=204)
def reject_pair(data: RejectRequest, session: DatabaseSession) -> Response:
    ids = data.transaction_ids
    if len(set(ids)) != len(ids):
        raise HTTPException(422, transferring.Refusal.INVALID_TRANSFER)
    first, second = _transactions(session, ids)
    transferring.reject(session, first, second)
    session.commit()
    return Response(status_code=204)


def _guarded(session: DatabaseSession, action):  # type: ignore[no-untyped-def]
    try:
        return action()
    except transferring.TransferRefused as refusal:
        session.rollback()
        raise HTTPException(_STATUS[refusal.reason], refusal.reason) from None


def _transactions(session: DatabaseSession, ids: list[int]) -> list[Transaction]:
    found = {
        t.id: t
        for t in session.scalars(
            sa.select(Transaction).where(
                Transaction.id.in_(ids), current_transactions()
            )
        )
    }
    if len(found) != len(set(ids)):
        raise HTTPException(404, transferring.Refusal.TRANSACTION_NOT_FOUND)
    return [found[id_] for id_ in ids]


def _view(session: DatabaseSession, transfer: Transfer) -> TransferItem:
    members = session.scalars(
        sa.select(Transaction)
        .where(Transaction.id.in_(m.transaction_id for m in transfer.members))
        .order_by(Transaction.amount_minor, Transaction.id)
    )
    return TransferItem(
        id=transfer.id,
        source=transfer.source,
        transactions=[item_of(t) for t in members],
    )
