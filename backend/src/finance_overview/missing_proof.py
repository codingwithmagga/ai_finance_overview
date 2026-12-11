"""The API of what has no proof yet, and of transactions that need none.

The list uses the stored document links only, so it works without Paperless.
Searches are POST requests so that their criteria stay out of URLs.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Self

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path, Response
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from sqlalchemy.orm import Session

from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.config import (
    PROOF_DEFAULT_MIN_AMOUNT,
    PROOF_MAX_MIN_AMOUNT_DIGITS,
)
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.proof_search import (
    ProofCriteria,
    ProofSort,
    find_unproven,
    find_unproven_obligations,
)
from finance_overview.recurrence import Interval
from finance_overview.storage.models import (
    MAX_PROOF_REASON_LENGTH,
    ProofExemption,
    Setting,
    Transaction,
    current_transactions,
)
from finance_overview.transaction_search import SortOrder
from finance_overview.transactions import (
    MAX_ACCOUNT_FILTERS,
    MAX_PAGE,
    MAX_PAGE_SIZE,
    ProofExemptionView,
    TransactionItem,
    item_of,
)

MIN_AMOUNT_KEY = "proof_min_amount"

TransactionId = Annotated[int, Path(ge=1, le=MAX_ID)]
PositiveId = Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]
# Whole units and at most two decimal places, such as "50" or "49.99".
MinAmount = Annotated[
    str,
    StringConstraints(
        pattern=rf"^[0-9]{{1,{PROOF_MAX_MIN_AMOUNT_DIGITS}}}(\.[0-9]{{1,2}})?$"
    ),
]


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("Control characters are not allowed")
    return value


Reason = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=MAX_PROOF_REASON_LENGTH
    ),
    AfterValidator(_printable),
]


def _plain(amount: Decimal) -> str:
    return format(amount.quantize(Decimal("0.01")), "f")


class ProofSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min_amount: MinAmount


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_ids: Annotated[list[PositiveId], Field(max_length=MAX_ACCOUNT_FILTERS)] = []
    # Booking dates, both days included, such as a tax year.
    booked_from: date | None = None
    booked_to: date | None = None
    # A category and its subcategories; without one, those that need proof.
    category_id: PositiveId | None = None
    # Without one, the configured minimum.
    min_amount: MinAmount | None = None
    include_income: bool = False
    sort: ProofSort = ProofSort.AMOUNT
    order: SortOrder = SortOrder.DESCENDING
    page: Annotated[int, Field(ge=1, le=MAX_PAGE, strict=True)] = 1
    page_size: Annotated[int, Field(ge=1, le=MAX_PAGE_SIZE, strict=True)] = 50

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.booked_from and self.booked_to and self.booked_from > self.booked_to:
            raise ValueError("Empty period")
        return self


class SearchResult(BaseModel):
    items: list[TransactionItem]
    matching_count: int
    # The minimum that was applied, in the currency of each transaction.
    min_amount: str


class ExemptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: Reason


class ContractView(BaseModel):
    id: int
    name: str
    provider: str | None
    # The series that pay for it; they are not listed on their own.
    series_ids: list[int]


class SeriesView(BaseModel):
    id: int
    name: str | None
    interval: Interval
    currency: str
    currency_exponent: int
    latest_amount_minor: int | None


class ObligationList(BaseModel):
    contracts: list[ContractView]
    series: list[SeriesView]


router = APIRouter(prefix="/missing-proof")


@router.get("/settings")
def read_settings(session: DatabaseSession) -> ProofSettings:
    return ProofSettings(min_amount=_plain(_min_amount(session)))


@router.put("/settings")
def change_settings(data: ProofSettings, session: DatabaseSession) -> ProofSettings:
    value = _plain(Decimal(data.min_amount))
    setting = session.get(Setting, MIN_AMOUNT_KEY)
    if setting is None:
        session.add(Setting(key=MIN_AMOUNT_KEY, value=value))
    else:
        setting.value = value
    session.commit()
    return ProofSettings(min_amount=value)


@router.post("/search")
def search(data: SearchRequest, session: DatabaseSession) -> SearchResult:
    min_amount = (
        _min_amount(session) if data.min_amount is None else Decimal(data.min_amount)
    )
    criteria = ProofCriteria(
        min_amount=min_amount,
        account_ids=tuple(data.account_ids),
        booked_from=data.booked_from,
        booked_to=data.booked_to,
        category_id=data.category_id,
        include_income=data.include_income,
    )
    page = find_unproven(
        session, criteria, data.sort, data.order, data.page, data.page_size
    )
    return SearchResult(
        items=[item_of(t) for t in page.transactions],
        matching_count=page.matching_count,
        min_amount=_plain(min_amount),
    )


@router.get("/obligations")
def list_obligations(session: DatabaseSession) -> ObligationList:
    found = find_unproven_obligations(session)
    return ObligationList(
        contracts=[ContractView(**vars(c)) for c in found.contracts],
        series=[
            SeriesView(currency_exponent=CURRENCY_EXPONENTS[s.currency], **vars(s))
            for s in found.series
        ],
    )


@router.put("/exemptions/{transaction_id}")
def exempt(
    transaction_id: TransactionId, data: ExemptionRequest, session: DatabaseSession
) -> ProofExemptionView:
    """The transaction needs no proof; a new reason replaces the old one."""
    transaction = _transaction(session, transaction_id)
    now = datetime.now(UTC)
    exemption = session.get(ProofExemption, transaction.id)
    if exemption is None:
        exemption = ProofExemption(transaction_id=transaction.id)
        session.add(exemption)
    exemption.reason = data.reason
    exemption.exempted_at = now
    # Undoing its import then asks first.
    transaction.changed_manually_at = now
    session.commit()
    return ProofExemptionView(
        reason=exemption.reason, exempted_at=exemption.exempted_at
    )


@router.delete("/exemptions/{transaction_id}", status_code=204)
def remove_exemption(
    transaction_id: TransactionId, session: DatabaseSession
) -> Response:
    exemption = session.get(ProofExemption, transaction_id)
    if exemption is None:
        raise HTTPException(404, "proof_exemption_not_found")
    transaction = session.get(Transaction, transaction_id)
    if transaction is not None:
        transaction.changed_manually_at = datetime.now(UTC)
    session.delete(exemption)
    session.commit()
    return Response(status_code=204)


def _transaction(session: Session, transaction_id: int) -> Transaction:
    transaction = session.scalar(
        sa.select(Transaction).where(
            Transaction.id == transaction_id, current_transactions()
        )
    )
    if transaction is None:
        raise HTTPException(404, "transaction_not_found")
    return transaction


def _min_amount(session: Session) -> Decimal:
    setting = session.get(Setting, MIN_AMOUNT_KEY)
    return Decimal(PROOF_DEFAULT_MIN_AMOUNT if setting is None else setting.value)
