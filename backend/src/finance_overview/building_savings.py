"""Building savings accounts: the terms of their contracts and their balance.

The balance is never stored or typed in. It is the sum of the account's booked
transactions, so it is right only if the imports reach back to the start of the
contract.
"""

import re
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    StringConstraints,
    model_validator,
)
from sqlalchemy.orm import Session

from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.config import CONTRACT_EARLIEST_DATE, CONTRACT_LATEST_DATE
from finance_overview.money import (
    CURRENCY_EXPONENTS,
    InvalidAmount,
    InvalidCurrency,
    parse_amount,
)
from finance_overview.storage.models import (
    MAX_TARIFF_LENGTH,
    Account,
    AccountType,
    BuildingSavingsTerms,
    Transaction,
    TransactionStatus,
    current_transactions,
)

AccountId = Annotated[int, Path(ge=1, le=MAX_ID)]
EARLIEST = date(*CONTRACT_EARLIEST_DATE)
LATEST = date(*CONTRACT_LATEST_DATE)
# Percent per year with at most four decimal places, such as "0.10".
RATE_PATTERN = re.compile(r"\d{1,3}(\.\d{1,4})?")
# A Bewertungszahl, such as "123.456".
FIGURE_PATTERN = re.compile(r"\d{1,9}(\.\d{1,6})?")
MAX_RATE = Decimal(100)

router = APIRouter(prefix="/building-savings")


class Refusal(StrEnum):
    ACCOUNT_NOT_FOUND = "account_not_found"
    ACCOUNT_TYPE_MISMATCH = "account_type_mismatch"
    INVALID_CONTRACT_SUM = "invalid_contract_sum"


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("Control characters are not allowed")
    return value


def _empty_as_none(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _in_range(value: date) -> date:
    if not EARLIEST <= value <= LATEST:
        raise ValueError("Date out of range")
    return value


def _decimal(pattern: re.Pattern[str], maximum: Decimal | None) -> AfterValidator:
    def parse(value: str) -> Decimal:
        if not pattern.fullmatch(value):
            raise ValueError("Not a decimal number in the expected form")
        number = Decimal(value)
        if maximum is not None and number > maximum:
            raise ValueError("Number too large")
        return number

    return AfterValidator(parse)


Tariff = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=MAX_TARIFF_LENGTH
    ),
    AfterValidator(_printable),
]
Rate = Annotated[
    str, StringConstraints(max_length=20, strict=True), _decimal(RATE_PATTERN, MAX_RATE)
]
Figure = Annotated[
    str, StringConstraints(max_length=20, strict=True), _decimal(FIGURE_PATTERN, None)
]
Day = Annotated[date, AfterValidator(_in_range)]


class ContractSumData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A decimal string such as "30000.00", read exactly.
    amount: Annotated[str, StringConstraints(max_length=40)]
    currency: Annotated[str, StringConstraints(min_length=3, max_length=3)]


class TermsData(BaseModel):
    """All terms at once; a term left out is cleared."""

    model_config = ConfigDict(extra="forbid")

    contract_sum: ContractSumData | None = None
    tariff: Annotated[Tariff | None, BeforeValidator(_empty_as_none)] = None
    contract_start: Day | None = None
    interest_rate: Rate | None = None
    rating_figure: Figure | None = None
    rating_date: Day | None = None

    @model_validator(mode="after")
    def _rating_with_its_day(self) -> Self:
        if (self.rating_figure is None) != (self.rating_date is None):
            raise ValueError("A rating figure needs the day it applies to")
        return self


class BalanceView(BaseModel):
    currency: str
    currency_exponent: int
    balance_minor: int


class BuildingSavingsView(BaseModel):
    account_id: int
    name: str
    contract_sum_minor: int | None
    contract_sum_currency: str | None
    contract_sum_exponent: int | None
    tariff: str | None
    contract_start: date | None
    # Exact decimals as text, such as "0.1".
    interest_rate: str | None
    rating_figure: str | None
    rating_date: date | None
    # Per currency, never added up; computed from the booked transactions.
    balances: list[BalanceView]
    last_booking_date: date | None


@router.get("")
def list_building_savings(session: DatabaseSession) -> list[BuildingSavingsView]:
    accounts = session.scalars(
        sa.select(Account)
        .where(Account.type == AccountType.BUILDING_SAVINGS)
        .order_by(Account.id)
    )
    return [_view(session, account) for account in accounts]


@router.put("/{account_id}")
def save_terms(
    account_id: AccountId, data: TermsData, session: DatabaseSession
) -> BuildingSavingsView:
    account = session.get(Account, account_id)
    if account is None:
        raise HTTPException(404, Refusal.ACCOUNT_NOT_FOUND)
    if account.type is not AccountType.BUILDING_SAVINGS:
        raise HTTPException(409, Refusal.ACCOUNT_TYPE_MISMATCH)
    sum_minor, sum_currency = _contract_sum(data.contract_sum)
    terms = session.get(BuildingSavingsTerms, account_id) or BuildingSavingsTerms(
        account_id=account_id
    )
    terms.contract_sum_minor = sum_minor
    terms.contract_sum_currency = sum_currency
    terms.tariff = data.tariff
    terms.contract_start = data.contract_start
    terms.interest_rate = data.interest_rate
    terms.rating_figure = data.rating_figure
    terms.rating_date = data.rating_date
    session.add(terms)
    session.commit()
    return _view(session, account)


def _contract_sum(data: ContractSumData | None) -> tuple[int | None, str | None]:
    if data is None:
        return None, None
    try:
        money = parse_amount(data.amount, data.currency)
    except (InvalidAmount, InvalidCurrency):
        raise HTTPException(422, Refusal.INVALID_CONTRACT_SUM) from None
    if money.amount_minor <= 0:
        raise HTTPException(422, Refusal.INVALID_CONTRACT_SUM)
    return money.amount_minor, money.currency


def account_balances(session: Session, account_id: int) -> list[BalanceView]:
    """The sum of the booked, current transactions per currency."""
    rows = session.execute(
        sa.select(Transaction.currency, sa.func.sum(Transaction.amount_minor))
        .where(
            Transaction.account_id == account_id,
            Transaction.status == TransactionStatus.BOOKED,
            current_transactions(),
        )
        .group_by(Transaction.currency)
        .order_by(Transaction.currency)
    )
    return [
        BalanceView(
            currency=currency,
            currency_exponent=CURRENCY_EXPONENTS[currency],
            balance_minor=total,
        )
        for currency, total in rows
    ]


def _last_booking_date(session: Session, account_id: int) -> date | None:
    return session.scalar(
        sa.select(sa.func.max(Transaction.booking_date)).where(
            Transaction.account_id == account_id,
            Transaction.status == TransactionStatus.BOOKED,
            current_transactions(),
        )
    )


def _text(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


def _view(session: Session, account: Account) -> BuildingSavingsView:
    terms = session.get(BuildingSavingsTerms, account.id) or BuildingSavingsTerms()
    currency = terms.contract_sum_currency
    exponent = None if currency is None else CURRENCY_EXPONENTS[currency]
    return BuildingSavingsView(
        account_id=account.id,
        name=account.name,
        contract_sum_minor=terms.contract_sum_minor,
        contract_sum_currency=currency,
        contract_sum_exponent=exponent,
        tariff=terms.tariff,
        contract_start=terms.contract_start,
        interest_rate=_text(terms.interest_rate),
        rating_figure=_text(terms.rating_figure),
        rating_date=terms.rating_date,
        balances=account_balances(session, account.id),
        last_booking_date=_last_booking_date(session, account.id),
    )
