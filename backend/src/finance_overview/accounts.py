"""Create, rename, and list accounts, and say what their imports cover.

Days in a gap that nothing was booked on can be confirmed as empty, and the
confirmation withdrawn again.
"""

from collections.abc import Iterator
from datetime import date, datetime
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator,
)
from sqlalchemy.orm import Session

from finance_overview.coverage import NotAGap, account_coverage, confirm_empty
from finance_overview.statements import Period
from finance_overview.storage.models import (
    MAX_ACCOUNT_NAME_LENGTH,
    Account,
    AccountType,
    EmptyPeriod,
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


class AccountRename(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: AccountName


class AccountCreate(AccountRename):
    type: AccountType


class AccountView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: AccountType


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

router = APIRouter(prefix="/accounts")


@router.get("")
def list_accounts(session: DatabaseSession) -> list[AccountView]:
    accounts = session.scalars(sa.select(Account).order_by(Account.id))
    return [AccountView.model_validate(account) for account in accounts]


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
def rename_account(
    account_id: Annotated[int, Path(ge=1, le=MAX_ID)],
    data: AccountRename,
    session: DatabaseSession,
) -> AccountView:
    account = session.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "account_not_found")
    account.name = data.name
    session.commit()
    return AccountView.model_validate(account)
