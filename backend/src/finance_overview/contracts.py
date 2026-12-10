"""The API of contracts: terms, deadlines, linked payments, and the lead time."""

from datetime import date, timedelta
from enum import StrEnum
from typing import Annotated, Self

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from sqlalchemy.orm import Session

from finance_overview import document_links
from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.categorizing import (
    adopt_series_category,
    categorize_automatically,
)
from finance_overview.config import (
    CONTRACT_DEFAULT_LEAD_DAYS,
    CONTRACT_EARLIEST_DATE,
    CONTRACT_LATEST_DATE,
    CONTRACT_MAX_LEAD_DAYS,
    CONTRACT_MAX_SERIES,
    CONTRACT_MAX_TERM_YEARS,
)
from finance_overview.contract_terms import (
    PAYMENTS_PER_YEAR,
    ContractStatus,
    Duration,
    Missing,
    PaymentInterval,
    Renewal,
    Schedule,
    StepKind,
    Terms,
    Unit,
    schedule,
)
from finance_overview.money import (
    CURRENCY_EXPONENTS,
    InvalidAmount,
    InvalidCurrency,
    parse_amount,
)
from finance_overview.recurrence import Interval
from finance_overview.recurring import SeriesItem, decided_series
from finance_overview.storage.models import (
    MAX_CONTRACT_TEXT_LENGTH,
    Category,
    Contract,
    ContractSeries,
    DocumentLink,
    RecurringSeries,
    SeriesStatus,
    Setting,
)

ContractId = Annotated[int, Path(ge=1, le=MAX_ID)]
LEAD_DAYS_KEY = "contract_lead_days"
EARLIEST = date(*CONTRACT_EARLIEST_DATE)
LATEST = date(*CONTRACT_LATEST_DATE)
# Each unit allows about the same span of time.
MAX_COUNT = {
    Unit.DAYS: CONTRACT_MAX_TERM_YEARS * 366,
    Unit.WEEKS: CONTRACT_MAX_TERM_YEARS * 53,
    Unit.MONTHS: CONTRACT_MAX_TERM_YEARS * 12,
    Unit.YEARS: CONTRACT_MAX_TERM_YEARS,
}


class Refusal(StrEnum):
    CONTRACT_NOT_FOUND = "contract_not_found"
    CATEGORY_NOT_FOUND = "category_not_found"
    SERIES_NOT_FOUND = "series_not_found"
    SERIES_NOT_CONFIRMED = "series_not_confirmed"
    SERIES_LINKED = "series_linked"
    INVALID_PRICE = "invalid_price"


def today() -> date:
    """The current day; tests replace it."""
    return date.today()


Today = Annotated[date, Depends(today)]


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


Text = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=MAX_CONTRACT_TEXT_LENGTH
    ),
    AfterValidator(_printable),
]
OptionalText = Annotated[Text | None, BeforeValidator(_empty_as_none)]
Day = Annotated[date, AfterValidator(_in_range)]


class DurationData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    count: Annotated[int, Field(ge=0, strict=True)]
    unit: Unit

    @model_validator(mode="after")
    def _bounded(self) -> Self:
        if self.count > MAX_COUNT[self.unit]:
            raise ValueError("Duration too long")
        return self

    def duration(self) -> Duration:
        return Duration(self.count, self.unit)


class PriceData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A decimal string such as "12.50", read exactly.
    amount: Annotated[str, StringConstraints(max_length=40)]
    currency: Annotated[str, StringConstraints(min_length=3, max_length=3)]


class ContractData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Text
    provider: OptionalText = None
    contract_number: OptionalText = None
    category_id: Annotated[int, Field(ge=1, le=MAX_ID, strict=True)] | None = None
    start_date: Day | None = None
    minimum_term: DurationData | None = None
    renewal: Renewal | None = None
    renewal_period: DurationData | None = None
    notice_period: DurationData | None = None
    price: PriceData | None = None
    payment_interval: PaymentInterval | None = None
    manual_end_date: Day | None = None
    manual_notice_deadline: Day | None = None
    status: ContractStatus = ContractStatus.ACTIVE
    cancelled_on: Day | None = None
    series_ids: Annotated[
        list[Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]],
        Field(max_length=CONTRACT_MAX_SERIES),
    ] = []

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.renewal_period is not None and self.renewal is not Renewal.FIXED:
            raise ValueError("A renewal period needs a fixed renewal")
        if self.renewal_period is not None and self.renewal_period.count < 1:
            raise ValueError("A renewal period must not be empty")
        if self.manual_notice_deadline is not None and (
            self.manual_end_date is None
            or self.manual_notice_deadline > self.manual_end_date
        ):
            raise ValueError("A manual deadline needs a later manual end")
        if (
            self.cancelled_on is not None
            and self.status is not ContractStatus.CANCELLED
        ):
            raise ValueError("Only a cancelled contract has a day of notice")
        if len(set(self.series_ids)) != len(self.series_ids):
            raise ValueError("A series is listed twice")
        return self


class LeadTime(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lead_days: Annotated[int, Field(ge=0, le=CONTRACT_MAX_LEAD_DAYS, strict=True)]


class DurationView(BaseModel):
    count: int
    unit: Unit


class StepView(BaseModel):
    kind: StepKind
    day: date
    duration: DurationView | None
    times: int | None


class MissedView(BaseModel):
    deadline: date
    end: date


class ScheduleView(BaseModel):
    # Terms that are needed for dates; none means the contract is complete.
    missing: list[Missing]
    end: date | None
    deadline: date | None
    missed: MissedView | None
    term_over: bool
    steps: list[StepView]


class LinkedSeries(BaseModel):
    id: int
    name: str | None
    interval: Interval
    currency: str
    currency_exponent: int
    # Negative: money that leaves the account.
    yearly_minor: int
    ended: bool


class ComparisonStatus(StrEnum):
    COMPARED = "compared"
    NO_PRICE = "no_price"
    NO_PAYMENTS = "no_payments"
    DIFFERENT_CURRENCY = "different_currency"


class Comparison(BaseModel):
    """The agreed price against what the linked active series pay, per year."""

    status: ComparisonStatus
    currency: str | None
    currency_exponent: int | None
    agreed_yearly_minor: int | None
    paid_yearly_minor: int | None
    # Paid minus agreed: positive means more is paid than agreed.
    difference_yearly_minor: int | None


class ContractView(BaseModel):
    id: int
    name: str
    provider: str | None
    contract_number: str | None
    category_id: int | None
    start_date: date | None
    minimum_term: DurationView | None
    renewal: Renewal | None
    renewal_period: DurationView | None
    notice_period: DurationView | None
    price_minor: int | None
    currency: str | None
    currency_exponent: int | None
    payment_interval: PaymentInterval | None
    manual_end_date: date | None
    manual_notice_deadline: date | None
    status: ContractStatus
    cancelled_on: date | None
    schedule: ScheduleView
    # The deadline lies within the lead time.
    due_soon: bool
    series: list[LinkedSeries]
    comparison: Comparison
    # Linked Paperless documents; deleting the contract removes the links.
    document_count: int


class ContractList(BaseModel):
    items: list[ContractView]
    lead_days: int


router = APIRouter(prefix="/contracts")


@router.get("")
def list_contracts(session: DatabaseSession, today: Today) -> ContractList:
    lead_days = _lead_days(session)
    series = _confirmed_series(session, today)
    contracts = session.scalars(sa.select(Contract)).all()
    documents = document_links.counts_by(session, DocumentLink.contract_id)
    items = [
        _view(c, series, today, lead_days, documents.get(c.id, 0)) for c in contracts
    ]
    items.sort(key=lambda i: (i.name.casefold(), i.id))
    return ContractList(items=items, lead_days=lead_days)


@router.post("", status_code=201)
def create_contract(
    data: ContractData, session: DatabaseSession, today: Today
) -> ContractView:
    contract = Contract()
    _apply(session, contract, data)
    session.add(contract)
    session.flush()
    categorize_automatically(session)
    session.commit()
    return _single_view(session, contract, today)


@router.put("/settings")
def change_lead_time(data: LeadTime, session: DatabaseSession) -> LeadTime:
    setting = session.get(Setting, LEAD_DAYS_KEY)
    if setting is None:
        session.add(Setting(key=LEAD_DAYS_KEY, value=str(data.lead_days)))
    else:
        setting.value = str(data.lead_days)
    session.commit()
    return data


@router.put("/{contract_id}")
def change_contract(
    contract_id: ContractId, data: ContractData, session: DatabaseSession, today: Today
) -> ContractView:
    contract = _existing(session, contract_id)
    _apply(session, contract, data)
    session.flush()
    categorize_automatically(session)
    session.commit()
    return _single_view(session, contract, today)


@router.delete("/{contract_id}", status_code=204)
def delete_contract(contract_id: ContractId, session: DatabaseSession) -> Response:
    """Forget a contract. Its payments and series stay as they are."""
    session.delete(_existing(session, contract_id))
    session.flush()
    categorize_automatically(session)
    session.commit()
    return Response(status_code=204)


def _existing(session: Session, contract_id: int) -> Contract:
    contract = session.get(Contract, contract_id)
    if contract is None:
        raise HTTPException(404, Refusal.CONTRACT_NOT_FOUND)
    return contract


def _lead_days(session: Session) -> int:
    setting = session.get(Setting, LEAD_DAYS_KEY)
    return CONTRACT_DEFAULT_LEAD_DAYS if setting is None else int(setting.value)


def _price(data: PriceData | None) -> tuple[int | None, str | None]:
    if data is None:
        return None, None
    try:
        money = parse_amount(data.amount, data.currency)
    except (InvalidAmount, InvalidCurrency):
        raise HTTPException(422, Refusal.INVALID_PRICE) from None
    if money.amount_minor < 0:
        raise HTTPException(422, Refusal.INVALID_PRICE)
    return money.amount_minor, money.currency


def _apply(session: Session, contract: Contract, data: ContractData) -> None:
    if data.category_id is not None and session.get(Category, data.category_id) is None:
        raise HTTPException(404, Refusal.CATEGORY_NOT_FOUND)
    price_minor, currency = _price(data.price)
    _check_series(session, contract, data.series_ids)
    contract.name = data.name
    contract.provider = data.provider
    contract.contract_number = data.contract_number
    contract.category_id = data.category_id
    contract.start_date = data.start_date
    contract.minimum_term_count, contract.minimum_term_unit = _columns(
        data.minimum_term
    )
    contract.renewal = data.renewal
    contract.renewal_count, contract.renewal_unit = _columns(data.renewal_period)
    contract.notice_count, contract.notice_unit = _columns(data.notice_period)
    contract.price_minor = price_minor
    contract.currency = currency
    contract.payment_interval = data.payment_interval
    contract.manual_end_date = data.manual_end_date
    contract.manual_notice_deadline = data.manual_notice_deadline
    contract.status = data.status
    contract.cancelled_on = data.cancelled_on
    kept = {link.series_id: link for link in contract.links}
    contract.links = [
        kept.get(id_) or ContractSeries(series_id=id_) for id_ in data.series_ids
    ]
    if set(data.series_ids) - kept.keys():
        # A newly linked series brings the category of its payments along.
        adopt_series_category(session, contract)


def _check_series(session: Session, contract: Contract, ids: list[int]) -> None:
    if not ids:
        return
    found = {
        s.id: s
        for s in session.scalars(
            sa.select(RecurringSeries).where(RecurringSeries.id.in_(ids))
        )
    }
    if len(found) != len(ids):
        raise HTTPException(404, Refusal.SERIES_NOT_FOUND)
    if any(s.status is not SeriesStatus.CONFIRMED for s in found.values()):
        raise HTTPException(409, Refusal.SERIES_NOT_CONFIRMED)
    taken = session.scalars(
        sa.select(ContractSeries).where(ContractSeries.series_id.in_(ids))
    )
    if any(link.contract_id != contract.id for link in taken):
        raise HTTPException(409, Refusal.SERIES_LINKED)


def _columns(data: DurationData | None) -> tuple[int | None, Unit | None]:
    return (None, None) if data is None else (data.count, data.unit)


def _duration(count: int | None, unit: Unit | None) -> Duration | None:
    return None if count is None or unit is None else Duration(count, unit)


def terms_of(contract: Contract) -> Terms:
    return Terms(
        start=contract.start_date,
        minimum_term=_duration(contract.minimum_term_count, contract.minimum_term_unit),
        renewal=contract.renewal,
        renewal_period=_duration(contract.renewal_count, contract.renewal_unit),
        notice_period=_duration(contract.notice_count, contract.notice_unit),
        manual_end=contract.manual_end_date,
        manual_deadline=contract.manual_notice_deadline,
        status=contract.status,
        cancelled_on=contract.cancelled_on,
    )


def _confirmed_series(session: Session, today: date) -> dict[int, SeriesItem]:
    return {
        item.id: item
        for item in decided_series(session, today)
        if item.status is SeriesStatus.CONFIRMED
    }


def _single_view(session: Session, contract: Contract, today: date) -> ContractView:
    session.refresh(contract)
    documents = document_links.counts_by(session, DocumentLink.contract_id)
    return _view(
        contract,
        _confirmed_series(session, today),
        today,
        _lead_days(session),
        documents.get(contract.id, 0),
    )


def _duration_view(duration: Duration | None) -> DurationView | None:
    if duration is None:
        return None
    return DurationView(count=duration.count, unit=duration.unit)


def _schedule_view(result: Schedule) -> ScheduleView:
    missed = result.missed
    return ScheduleView(
        missing=list(result.missing),
        end=result.end,
        deadline=result.deadline,
        missed=None
        if missed is None
        else MissedView(deadline=missed.deadline, end=missed.end),
        term_over=result.term_over,
        steps=[
            StepView(
                kind=step.kind,
                day=step.day,
                duration=_duration_view(step.duration),
                times=step.times,
            )
            for step in result.steps
        ],
    )


def _view(
    contract: Contract,
    series: dict[int, SeriesItem],
    today: date,
    lead_days: int,
    document_count: int,
) -> ContractView:
    terms = terms_of(contract)
    result = schedule(terms, today)
    deadline = result.deadline
    due_soon = (
        contract.status is ContractStatus.ACTIVE
        and deadline is not None
        and today <= deadline <= today + timedelta(days=lead_days)
    )
    linked = [
        series[link.series_id] for link in contract.links if link.series_id in series
    ]
    linked.sort(key=lambda s: s.id)
    return ContractView(
        id=contract.id,
        name=contract.name,
        provider=contract.provider,
        contract_number=contract.contract_number,
        category_id=contract.category_id,
        start_date=contract.start_date,
        minimum_term=_duration_view(terms.minimum_term),
        renewal=contract.renewal,
        renewal_period=_duration_view(terms.renewal_period),
        notice_period=_duration_view(terms.notice_period),
        price_minor=contract.price_minor,
        currency=contract.currency,
        currency_exponent=None
        if contract.currency is None
        else CURRENCY_EXPONENTS[contract.currency],
        payment_interval=contract.payment_interval,
        manual_end_date=contract.manual_end_date,
        manual_notice_deadline=contract.manual_notice_deadline,
        status=contract.status,
        cancelled_on=contract.cancelled_on,
        schedule=_schedule_view(result),
        due_soon=due_soon,
        series=[
            LinkedSeries(
                id=s.id,
                name=s.name,
                interval=s.interval,
                currency=s.currency,
                currency_exponent=s.currency_exponent,
                yearly_minor=s.yearly_minor,
                ended=s.ended,
            )
            for s in linked
        ],
        comparison=_comparison(contract, linked),
        document_count=document_count,
    )


def _comparison(contract: Contract, linked: list[SeriesItem]) -> Comparison:
    def outcome(status: ComparisonStatus) -> Comparison:
        return Comparison(
            status=status,
            currency=None,
            currency_exponent=None,
            agreed_yearly_minor=None,
            paid_yearly_minor=None,
            difference_yearly_minor=None,
        )

    if (
        contract.price_minor is None
        or contract.currency is None
        or contract.payment_interval is None
    ):
        return outcome(ComparisonStatus.NO_PRICE)
    active = [s for s in linked if not s.ended]
    if not active:
        return outcome(ComparisonStatus.NO_PAYMENTS)
    # Currencies are never added up or compared with each other.
    if any(s.currency != contract.currency for s in active):
        return outcome(ComparisonStatus.DIFFERENT_CURRENCY)
    agreed = contract.price_minor * PAYMENTS_PER_YEAR[contract.payment_interval]
    paid = -sum(s.yearly_minor for s in active)
    return Comparison(
        status=ComparisonStatus.COMPARED,
        currency=contract.currency,
        currency_exponent=CURRENCY_EXPONENTS[contract.currency],
        agreed_yearly_minor=agreed,
        paid_yearly_minor=paid,
        difference_yearly_minor=paid - agreed,
    )
