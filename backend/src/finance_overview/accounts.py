"""Create, edit, delete, and list accounts, and say what their imports cover.

Days in a gap that nothing was booked on can be confirmed as empty, and so can
the days after the last import, by stating until when the account is current.
Both can be withdrawn again.
"""

from collections.abc import Iterator
from datetime import date, datetime
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator,
)
from sqlalchemy.orm import Session

from finance_overview.account_changes import (
    AccountChangeRefused,
    DeletionPlan,
    Refusal,
    change_type,
    delete_account,
    plan_deletion,
)
from finance_overview.coverage import (
    NotAGap,
    NotCurrent,
    account_coverage,
    confirm_empty,
    state_current,
)
from finance_overview.statements import Period
from finance_overview.storage.models import (
    MAX_ACCOUNT_NAME_LENGTH,
    Account,
    AccountType,
    EmptyPeriod,
    ImportBatch,
    Transaction,
)

# The largest ID that SQLite can hold.
MAX_ID = 2**63 - 1


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("Control characters are not allowed")
    return value


AccountName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=MAX_ACCOUNT_NAME_LENGTH
    ),
    AfterValidator(_printable),
]


class AccountCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: AccountName
    type: AccountType


class AccountUpdate(BaseModel):
    """What changes; a field left out stays as it is."""

    model_config = ConfigDict(extra="forbid")

    name: AccountName | None = None
    type: AccountType | None = None

    @model_validator(mode="after")
    def _something(self) -> "AccountUpdate":
        if self.name is None and self.type is None:
            raise ValueError("Nothing to change")
        return self


class AccountView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: AccountType


class AccountSummary(AccountView):
    import_count: int
    transaction_count: int


class PaidContractView(BaseModel):
    id: int
    name: str


class SeriesLosingDocumentsView(BaseModel):
    id: int
    name: str | None
    document_count: int


class DeletionView(BaseModel):
    imports: int
    transactions: int
    manual_changes: int
    transfers: int
    series: int
    unlinked_contracts: list[PaidContractView]
    document_links: int
    series_losing_documents: list[SeriesLosingDocumentsView]
    has_terms: bool
    token: str


class PeriodView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # Both days are included.
    start: date
    end: date


class EmptyPeriodData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Both days are included.
    start: date
    end: date

    @model_validator(mode="after")
    def _in_order(self) -> "EmptyPeriodData":
        if self.start > self.end:
            raise ValueError("The period ends before it starts")
        return self


class CurrentUntilData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The day is included.
    until: date


class EmptyPeriodView(PeriodView):
    id: int


class CoverageView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: int
    last_imported_at: datetime | None
    # Includes the periods confirmed as empty.
    periods: list[PeriodView]
    gaps: list[PeriodView]
    confirmed_empty: list[EmptyPeriodView]


def open_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.database) as session:
        yield session


# Closed, and thereby rolled back if not committed, before the response is sent.
DatabaseSession = Annotated[Session, Depends(open_session, scope="function")]


def today() -> date:
    """The current day; tests replace it."""
    return date.today()


Today = Annotated[date, Depends(today)]

router = APIRouter(prefix="/accounts")

AccountId = Annotated[int, Path(ge=1, le=MAX_ID)]

REFUSAL_STATUS = {Refusal.ACCOUNT_NOT_FOUND: 404}


def _refused(refused: AccountChangeRefused) -> HTTPException:
    return HTTPException(REFUSAL_STATUS.get(refused.reason, 409), refused.reason)


@router.get("")
def list_accounts(session: DatabaseSession) -> list[AccountView]:
    accounts = session.scalars(sa.select(Account).order_by(Account.id))
    return [AccountView.model_validate(account) for account in accounts]


@router.get("/summary")
def list_summaries(session: DatabaseSession) -> list[AccountSummary]:
    """Every account with the number of its imports and transactions."""
    imports = (
        sa.select(sa.func.count(ImportBatch.id))
        .where(ImportBatch.account_id == Account.id)
        .scalar_subquery()
    )
    transactions = (
        sa.select(sa.func.count(Transaction.id))
        .where(Transaction.account_id == Account.id)
        .scalar_subquery()
    )
    rows = session.execute(
        sa.select(Account, imports, transactions).order_by(Account.id)
    )
    return [
        AccountSummary(
            id=account.id,
            name=account.name,
            type=account.type,
            import_count=import_count,
            transaction_count=transaction_count,
        )
        for account, import_count, transaction_count in rows
    ]


@router.get("/coverage")
def list_coverage(session: DatabaseSession) -> list[CoverageView]:
    return [CoverageView.model_validate(c) for c in account_coverage(session)]


@router.post("/{account_id}/empty-periods", status_code=201)
def confirm_empty_period(
    account_id: Annotated[int, Path(ge=1, le=MAX_ID)],
    data: EmptyPeriodData,
    session: DatabaseSession,
) -> EmptyPeriodView:
    if session.get(Account, account_id) is None:
        raise HTTPException(404, "account_not_found")
    try:
        empty = confirm_empty(session, account_id, Period(data.start, data.end))
    except NotAGap:
        raise HTTPException(409, "not_a_gap") from None
    session.commit()
    return EmptyPeriodView.model_validate(empty)


@router.post("/{account_id}/current-until", status_code=201)
def state_current_until(
    account_id: AccountId,
    data: CurrentUntilData,
    session: DatabaseSession,
    today: Today,
) -> EmptyPeriodView:
    """State that nothing was booked after the last covered day until this one."""
    if session.get(Account, account_id) is None:
        raise HTTPException(404, "account_not_found")
    try:
        empty = state_current(session, account_id, data.until, today)
    except NotCurrent as refused:
        raise HTTPException(409, refused.reason) from None
    session.commit()
    return EmptyPeriodView.model_validate(empty)


@router.delete("/empty-periods/{empty_period_id}", status_code=204)
def withdraw_empty_period(
    empty_period_id: Annotated[int, Path(ge=1, le=MAX_ID)],
    session: DatabaseSession,
) -> None:
    empty = session.get(EmptyPeriod, empty_period_id)
    if empty is None:
        raise HTTPException(404, "empty_period_not_found")
    session.delete(empty)
    session.commit()


@router.post("", status_code=201)
def create_account(data: AccountCreate, session: DatabaseSession) -> AccountView:
    account = Account(name=data.name, type=data.type)
    session.add(account)
    session.commit()
    return AccountView.model_validate(account)


@router.patch("/{account_id}")
def update_account(
    account_id: AccountId, data: AccountUpdate, session: DatabaseSession
) -> AccountView:
    account = session.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "account_not_found")
    if data.name is not None:
        account.name = data.name
    if data.type is not None:
        try:
            change_type(session, account, data.type)
        except AccountChangeRefused as refused:
            raise _refused(refused) from None
    session.commit()
    return AccountView.model_validate(account)


@router.get("/{account_id}/deletion")
def preview_deletion(account_id: AccountId, session: DatabaseSession) -> DeletionView:
    try:
        plan: DeletionPlan = plan_deletion(session, account_id)
    except AccountChangeRefused as refused:
        raise _refused(refused) from None
    return DeletionView.model_validate(plan, from_attributes=True)


@router.delete("/{account_id}", status_code=204)
def remove_account(
    account_id: AccountId,
    session: DatabaseSession,
    token: Annotated[str, Query(min_length=64, max_length=64)],
) -> Response:
    try:
        delete_account(session, account_id, token)
    except AccountChangeRefused as refused:
        raise _refused(refused) from None
    session.commit()
    return Response(status_code=204)
