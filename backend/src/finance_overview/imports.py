"""The API of the import pipeline."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import date, datetime
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.balances import BalanceStatus
from finance_overview.importing import (
    Decision,
    ImportRefused,
    Plan,
    Refusal,
    Upload,
    confirm_import,
    plan_import,
    plan_undo,
    undo_import,
)
from finance_overview.matching import Classification, Details
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.original_amounts import original_amount_of
from finance_overview.statement_files import ProfileProblem, ProfileUnresolved
from finance_overview.statements import NoticeCode
from finance_overview.storage.models import (
    ImportBatch,
    Transaction,
    current_transactions,
)
from finance_overview.uploads import FileContent, invalid_file_errors

MAX_FILE_NAME_LENGTH = 255
# Refusals that are not a conflict with what is stored.
REFUSAL_STATUS = {
    Refusal.ACCOUNT_NOT_FOUND: 404,
    Refusal.IMPORT_NOT_FOUND: 404,
    Refusal.SEVERAL_ACCOUNTS: 422,
    Refusal.INVALID_DECISIONS: 422,
    Refusal.INVALID_MONTH: 422,
}
CONFLICT = 409


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("Control characters are not allowed")
    return value


def today() -> date:
    """The current day. A dependency, so that tests can set it."""
    return date.today()


Today = Annotated[date, Depends(today)]
AccountId = Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]
Position = Annotated[int, Field(ge=0, le=MAX_ID, strict=True)]
ImportId = Annotated[int, Path(ge=1, le=MAX_ID)]


class UploadData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_name: Annotated[
        str,
        StringConstraints(min_length=1, max_length=MAX_FILE_NAME_LENGTH),
        AfterValidator(_printable),
    ]
    content: FileContent
    # The CSV profile to read the file with; left out to find it by the header.
    profile_id: AccountId | None = None

    def upload(self) -> Upload:
        return Upload(self.file_name, self.content, self.profile_id)


class PreviewRequest(UploadData):
    # Left out to find the account by the IBAN in the file.
    account_id: AccountId | None = None


class DecisionData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    position: Position
    same_as: AccountId | None


class ConfirmRequest(UploadData):
    account_id: AccountId
    token: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    decisions: list[DecisionData] = []
    # The month that the file is about, one of those in the preview.
    month: (
        Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")] | None
    ) = None


class TransactionDetails(BaseModel):
    amount_minor: int
    currency: str
    # Decimal places, so that the display needs no list of its own.
    currency_exponent: int
    booking_date: date | None
    value_date: date | None
    # Credit cards only; known transactions state them if the import has them.
    purchase_date: date | None
    original_amount_minor: int | None
    original_currency: str | None
    original_currency_exponent: int | None
    counterparty_name: str | None
    counterparty_iban: str | None
    purpose: str | None


class KnownTransaction(BaseModel):
    id: int
    transaction: TransactionDetails


class PreviewEntry(BaseModel):
    position: int
    classification: Classification
    transaction: TransactionDetails
    # The transaction that a present entry is.
    match: KnownTransaction | None
    # The transactions that an uncertain entry might be.
    candidates: list[KnownTransaction]


class Counts(BaseModel):
    new: int = 0
    present: int = 0
    uncertain: int = 0
    pending: int = 0


class ReportBalance(BaseModel):
    # Number of the report within the upload, counted from one.
    report: int
    status: BalanceStatus
    currency: str | None
    currency_exponent: int | None
    difference_minor: int | None


class PreviewNotice(BaseModel):
    code: NoticeCode
    position: int
    file: int | None
    line: int | None
    entry: int | None


class Preview(BaseModel):
    account_id: int
    # The CSV profile that read the file.
    profile_id: int | None
    # Has to be sent back to confirm exactly what is shown here.
    token: str
    # False if confirming would change nothing.
    has_changes: bool
    # "2026-03": the months that the file can be said to be about.
    months: list[str]
    counts: Counts
    replaced_pending: int
    balances: list[ReportBalance]
    notices: list[PreviewNotice]
    entries: list[PreviewEntry]


class ImportView(BaseModel):
    id: int
    account_id: int
    source_name: str
    source_format: str
    imported_at: datetime
    # The transactions that belong to this import and still count.
    transaction_count: int


class UnlinkedContract(BaseModel):
    id: int
    name: str


class SeriesLosingDocuments(BaseModel):
    id: int
    name: str | None
    document_count: int


class UndoView(BaseModel):
    removed: int
    kept: int
    manual_changes: int
    unlinked_contracts: list[UnlinkedContract]
    series_losing_documents: list[SeriesLosingDocuments]


router = APIRouter(prefix="/imports")


@contextmanager
def _http_errors() -> Iterator[None]:
    try:
        with invalid_file_errors():
            yield
    except ImportRefused as refused:
        status = REFUSAL_STATUS.get(refused.reason, CONFLICT)
        raise HTTPException(status, refused.reason) from None
    except ProfileUnresolved as unresolved:
        status = 404 if unresolved.problem is ProfileProblem.NOT_FOUND else CONFLICT
        raise HTTPException(status, unresolved.problem) from None


@router.post("/preview")
def preview_import(
    data: PreviewRequest, session: DatabaseSession, day: Today
) -> Preview:
    with _http_errors():
        return _preview(plan_import(session, data.upload(), data.account_id, day))


@router.post("", status_code=201)
def create_import(
    data: ConfirmRequest, session: DatabaseSession, day: Today
) -> ImportView:
    decisions = [Decision(d.position, d.same_as) for d in data.decisions]
    with _http_errors():
        batch = confirm_import(
            session,
            data.upload(),
            data.account_id,
            data.token,
            decisions,
            day,
            data.month,
        )
    session.commit()
    (view,) = _views(session, ImportBatch.id == batch.id)
    return view


@router.get("")
def list_imports(session: DatabaseSession) -> list[ImportView]:
    """All imports, newest first."""
    return _views(session)


@router.get("/{import_id}/undo")
def preview_undo(import_id: ImportId, session: DatabaseSession) -> UndoView:
    with _http_errors():
        return UndoView(**asdict(plan_undo(session, import_id)))


@router.delete("/{import_id}", status_code=204)
def delete_import(
    import_id: ImportId,
    session: DatabaseSession,
    discard_manual_changes: bool = False,
) -> Response:
    with _http_errors():
        undo_import(session, import_id, discard_manual_changes)
    session.commit()
    return Response(status_code=204)


def _views(
    session: DatabaseSession, *conditions: sa.ColumnElement[bool]
) -> list[ImportView]:
    query = (
        sa.select(ImportBatch, sa.func.count(Transaction.id))
        .outerjoin(
            Transaction,
            sa.and_(
                Transaction.import_batch_id == ImportBatch.id, current_transactions()
            ),
        )
        .where(*conditions)
        .group_by(ImportBatch.id)
        .order_by(ImportBatch.id.desc())
    )
    return [
        ImportView(
            id=batch.id,
            account_id=batch.account_id,
            source_name=batch.source_name,
            source_format=batch.source_format,
            imported_at=batch.imported_at,
            transaction_count=count,
        )
        for batch, count in session.execute(query)
    ]


def _preview(plan: Plan) -> Preview:
    def known(id_: int) -> KnownTransaction:
        return KnownTransaction(id=id_, transaction=_details(plan.referenced[id_]))

    counts = Counts()
    entries = []
    for entry, match in zip(plan.entries, plan.matches, strict=True):
        name = match.classification.value
        setattr(counts, name, getattr(counts, name) + 1)
        entries.append(
            PreviewEntry(
                position=match.position,
                classification=match.classification,
                transaction=_details(entry),
                match=None if match.match_id is None else known(match.match_id),
                candidates=[known(id_) for id_ in match.candidate_ids],
            )
        )
    return Preview(
        account_id=plan.account_id,
        profile_id=plan.profile_id,
        token=plan.token,
        has_changes=plan.has_changes,
        months=list(plan.months),
        counts=counts,
        replaced_pending=plan.replaced_pending,
        balances=[
            ReportBalance(
                report=number,
                currency_exponent=CURRENCY_EXPONENTS.get(check.currency),
                **asdict(check),
            )
            for number, check in enumerate(plan.balances, start=1)
        ],
        notices=[
            PreviewNotice(
                code=notice.code,
                position=notice.position,
                file=notice.location.file,
                line=notice.location.line,
                entry=notice.location.entry,
            )
            for notice in plan.notices
        ],
        entries=entries,
    )


def _details(source: Details) -> TransactionDetails:
    original = original_amount_of(source)
    return TransactionDetails(
        purchase_date=getattr(source, "purchase_date", None),
        original_amount_minor=original and original.amount_minor,
        original_currency=original and original.currency,
        original_currency_exponent=original and CURRENCY_EXPONENTS[original.currency],
        amount_minor=source.amount.amount_minor,
        currency=source.amount.currency,
        currency_exponent=CURRENCY_EXPONENTS[source.amount.currency],
        booking_date=source.booking_date,
        value_date=source.value_date,
        counterparty_name=source.counterparty_name,
        counterparty_iban=source.counterparty_iban,
        purpose=source.purpose,
    )
