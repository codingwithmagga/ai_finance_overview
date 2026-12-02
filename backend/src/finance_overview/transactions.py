"""The API of the transaction list: search, details, and personal notes.

Searches are POST requests so that search terms stay out of URLs.
"""

from datetime import UTC, date, datetime
from typing import Annotated, Self

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.money import CURRENCY_EXPONENTS, InvalidAmount, parse_amount
from finance_overview.statements import TransactionStatus
from finance_overview.storage.models import (
    MAX_NOTE_LENGTH,
    Transaction,
    current_transactions,
)
from finance_overview.transaction_search import (
    Criteria,
    Direction,
    SortField,
    SortOrder,
    find_transactions,
    search_terms,
)

MAX_SEARCH_LENGTH = 200
MAX_SEARCH_TERMS = 10
MAX_ACCOUNT_FILTERS = 100
MAX_PAGE_SIZE = 100
MAX_PAGE = 10**9

AccountId = Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]
TransactionId = Annotated[int, Path(ge=1, le=MAX_ID)]
# A plain decimal number such as "12.50", read exactly by the backend.
DecimalAmount = Annotated[str, StringConstraints(max_length=40)]


def _note(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    # Line breaks are the only control characters that a note may hold.
    if not stripped.replace("\n", "").replace("\r", "").isprintable():
        raise ValueError("Control characters are not allowed")
    return stripped or None


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_ids: Annotated[list[AccountId], Field(max_length=MAX_ACCOUNT_FILTERS)] = []
    # Booking dates, both days included. Pending entries without one never match.
    booked_from: date | None = None
    booked_to: date | None = None
    currency: str | None = None
    # The size of the amount whatever its sign; needs a currency.
    min_amount: DecimalAmount | None = None
    max_amount: DecimalAmount | None = None
    text: Annotated[str, StringConstraints(max_length=MAX_SEARCH_LENGTH)] = ""
    status: TransactionStatus | None = None
    direction: Direction | None = None
    sort: SortField = SortField.BOOKING_DATE
    order: SortOrder = SortOrder.DESCENDING
    page: Annotated[int, Field(ge=1, le=MAX_PAGE, strict=True)] = 1
    page_size: Annotated[int, Field(ge=1, le=MAX_PAGE_SIZE, strict=True)] = 50

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.currency is not None and self.currency not in CURRENCY_EXPONENTS:
            raise ValueError("Unsupported currency")
        low, high = self._sizes()
        if low is not None and high is not None and low > high:
            raise ValueError("Empty amount range")
        if self.booked_from and self.booked_to and self.booked_from > self.booked_to:
            raise ValueError("Empty period")
        if len(search_terms(self.text)) > MAX_SEARCH_TERMS:
            raise ValueError("Too many search terms")
        return self

    def _sizes(self) -> tuple[int | None, int | None]:
        bounds = (self.min_amount, self.max_amount)
        if self.currency is None:
            if any(bound is not None for bound in bounds):
                raise ValueError("An amount needs a currency")
            return None, None
        low, high = (
            None if bound is None else _size(bound, self.currency) for bound in bounds
        )
        return low, high

    def criteria(self) -> Criteria:
        low, high = self._sizes()
        return Criteria(
            account_ids=tuple(self.account_ids),
            booked_from=self.booked_from,
            booked_to=self.booked_to,
            currency=self.currency,
            min_size_minor=low,
            max_size_minor=high,
            terms=search_terms(self.text),
            status=self.status,
            direction=self.direction,
        )


def _size(text: str, currency: str) -> int:
    try:
        minor = parse_amount(text, currency).amount_minor
    except InvalidAmount:
        raise ValueError("Invalid amount") from None
    if minor < 0:
        raise ValueError("Negative amount size")
    return minor


class NoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Empty or null removes the note.
    note: Annotated[
        Annotated[str, StringConstraints(max_length=MAX_NOTE_LENGTH)] | None,
        AfterValidator(_note),
    ]


class TransactionItem(BaseModel):
    id: int
    account_id: int
    status: TransactionStatus
    amount_minor: int
    currency: str
    currency_exponent: int
    booking_date: date | None
    value_date: date | None
    counterparty_name: str | None
    purpose: str | None
    note: str | None


class CurrencyTotalsView(BaseModel):
    currency: str
    currency_exponent: int
    income_minor: int
    expense_minor: int
    booked_count: int


class SearchResult(BaseModel):
    items: list[TransactionItem]
    # Everything that matches, not only this page.
    matching_count: int
    # Booked entries only, per currency, over everything that matches.
    totals: list[CurrencyTotalsView]
    # Matching pending entries, which the totals leave out.
    pending_count: int


class ImportOrigin(BaseModel):
    id: int
    source_name: str
    source_format: str
    imported_at: datetime


class TransactionDetail(TransactionItem):
    reversal: bool
    counterparty_iban: str | None
    # One entry per line of the purpose.
    purpose_lines: list[str]
    end_to_end_reference: str | None
    mandate_reference: str | None
    creditor_id: str | None
    bank_reference: str | None
    import_origin: ImportOrigin


router = APIRouter(prefix="/transactions")


@router.post("/search")
def search_transactions(data: SearchRequest, session: DatabaseSession) -> SearchResult:
    page = find_transactions(
        session, data.criteria(), data.sort, data.order, data.page, data.page_size
    )
    return SearchResult(
        items=[_item(t) for t in page.transactions],
        matching_count=page.matching_count,
        totals=[
            CurrencyTotalsView(
                currency_exponent=CURRENCY_EXPONENTS[totals.currency],
                **vars(totals),
            )
            for totals in page.totals
        ],
        pending_count=page.pending_count,
    )


@router.get("/{transaction_id}")
def get_transaction(
    transaction_id: TransactionId, session: DatabaseSession
) -> TransactionDetail:
    return _detail(_existing(session, transaction_id))


@router.put("/{transaction_id}/note")
def set_note(
    transaction_id: TransactionId, data: NoteRequest, session: DatabaseSession
) -> TransactionDetail:
    transaction = _existing(session, transaction_id)
    if transaction.note != data.note:
        transaction.note = data.note
        # Undoing the import that brought it in then asks first.
        transaction.changed_manually_at = datetime.now(UTC)
        session.commit()
    return _detail(transaction)


def _existing(session: DatabaseSession, transaction_id: int) -> Transaction:
    transaction = session.scalar(
        sa.select(Transaction).where(
            Transaction.id == transaction_id, current_transactions()
        )
    )
    if transaction is None:
        raise HTTPException(404, "transaction_not_found")
    return transaction


def _item(transaction: Transaction) -> TransactionItem:
    return TransactionItem(
        id=transaction.id,
        account_id=transaction.account_id,
        status=transaction.status,
        amount_minor=transaction.amount_minor,
        currency=transaction.currency,
        currency_exponent=CURRENCY_EXPONENTS[transaction.currency],
        booking_date=transaction.booking_date,
        value_date=transaction.value_date,
        counterparty_name=transaction.counterparty_name,
        purpose=transaction.purpose,
        note=transaction.note,
    )


def _detail(transaction: Transaction) -> TransactionDetail:
    batch = transaction.import_batch
    return TransactionDetail(
        **_item(transaction).model_dump(),
        reversal=transaction.reversal,
        counterparty_iban=transaction.counterparty_iban,
        purpose_lines=(transaction.purpose or "").splitlines(),
        end_to_end_reference=transaction.end_to_end_reference,
        mandate_reference=transaction.mandate_reference,
        creditor_id=transaction.creditor_id,
        bank_reference=transaction.bank_reference,
        import_origin=ImportOrigin(
            id=batch.id,
            source_name=batch.source_name,
            source_format=batch.source_format,
            imported_at=batch.imported_at,
        ),
    )
