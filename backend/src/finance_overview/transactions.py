"""The API of the transaction list: search, details, and personal notes.

Searches are POST requests so that search terms stay out of URLs.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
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
from sqlalchemy.orm import object_session

from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.categorizing import assign_manually
from finance_overview.money import CURRENCY_EXPONENTS, InvalidAmount, parse_amount
from finance_overview.recurrence import merchant_of
from finance_overview.statements import SecurityKind, TransactionStatus
from finance_overview.storage.models import (
    MAX_NOTE_LENGTH,
    AssignmentSource,
    Category,
    Contract,
    ContractSeries,
    ProofExemption,
    RecurringMember,
    Transaction,
    TransferSource,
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
MAX_BULK = 1000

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
    category_id: AccountId | None = None
    uncategorized: bool = False
    # Only transfers, or none of them.
    transfer: bool | None = None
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
        if self.category_id is not None and self.uncategorized:
            raise ValueError("A category and none at all exclude each other")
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
            category_id=self.category_id,
            uncategorized=self.uncategorized,
            transfer=self.transfer,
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


class CostRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # In the currency of the transaction; null removes it.
    cost: DecimalAmount | None


class CategoryChoice(BaseModel):
    # null puts the transaction back under the rules.
    model_config = ConfigDict(extra="forbid")

    category_id: AccountId | None


class BulkCategoryChoice(CategoryChoice):
    transaction_ids: Annotated[
        list[AccountId], Field(min_length=1, max_length=MAX_BULK)
    ]


class AssignmentView(BaseModel):
    category_id: int
    source: AssignmentSource
    # The rule behind a rule assignment.
    rule_id: int | None


class ContractRef(BaseModel):
    id: int
    name: str


class TransferView(BaseModel):
    id: int
    source: TransferSource
    # False if the other account is not imported.
    paired: bool


class TransactionItem(BaseModel):
    id: int
    account_id: int
    status: TransactionStatus
    amount_minor: int
    currency: str
    currency_exponent: int
    booking_date: date | None
    value_date: date | None
    # Credit cards: the day of the purchase and the amount in its own currency.
    purchase_date: date | None
    original_amount_minor: int | None
    original_currency: str | None
    original_currency_exponent: int | None
    counterparty_name: str | None
    purpose: str | None
    # A purchase through a payment service such as PayPal: the merchant that
    # its purpose names. The counterparty is the service for every purchase.
    merchant: str | None
    note: str | None
    # null: uncategorized.
    category: AssignmentView | None
    # null: income or expense. A transfer is neither.
    transfer: TransferView | None
    # Securities accounts: null for ordinary transactions. The quantity is signed
    # and both it and the price are exact decimals as text.
    kind: SecurityKind | None
    symbol: str | None
    security_name: str | None
    quantity: str | None
    price: str | None
    # What securities that were transferred in had cost, if the user entered it.
    cost_minor: int | None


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
    # Matching booked transfers, which the totals leave out too.
    transfer_count: int
    # Matching booked trades, transfers of securities, deposits, and withdrawals,
    # which the totals leave out.
    asset_movement_count: int


class Changed(BaseModel):
    changed: int


class ProofExemptionView(BaseModel):
    """Why the transaction needs no proof, in the user's words."""

    reason: str
    exempted_at: datetime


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
    # The other side of a transfer, if it is a pair.
    transfer_partner: TransactionItem | None
    # The contract that its series pays for; it may give the category.
    contract: ContractRef | None
    # Set when the user said that it needs no proof.
    proof_exemption: ProofExemptionView | None


router = APIRouter(prefix="/transactions")


@router.post("/search")
def search_transactions(data: SearchRequest, session: DatabaseSession) -> SearchResult:
    page = find_transactions(
        session, data.criteria(), data.sort, data.order, data.page, data.page_size
    )
    return SearchResult(
        items=[item_of(t) for t in page.transactions],
        matching_count=page.matching_count,
        totals=[
            CurrencyTotalsView(
                currency_exponent=CURRENCY_EXPONENTS[totals.currency],
                **vars(totals),
            )
            for totals in page.totals
        ],
        pending_count=page.pending_count,
        transfer_count=page.transfer_count,
        asset_movement_count=page.asset_movement_count,
    )


@router.put("/category")
def set_categories(data: BulkCategoryChoice, session: DatabaseSession) -> Changed:
    ids = set(data.transaction_ids)
    transactions = session.scalars(
        sa.select(Transaction).where(Transaction.id.in_(ids), current_transactions())
    ).all()
    if len(transactions) != len(ids):
        raise HTTPException(404, "transaction_not_found")
    _check_category(session, data.category_id)
    assign_manually(session, transactions, data.category_id)
    session.commit()
    return Changed(changed=len(transactions))


@router.get("/{transaction_id}")
def get_transaction(
    transaction_id: TransactionId, session: DatabaseSession
) -> TransactionDetail:
    return _detail(_existing(session, transaction_id))


@router.put("/{transaction_id}/category")
def set_category(
    transaction_id: TransactionId, data: CategoryChoice, session: DatabaseSession
) -> TransactionDetail:
    transaction = _existing(session, transaction_id)
    _check_category(session, data.category_id)
    assign_manually(session, [transaction], data.category_id)
    session.commit()
    return _detail(transaction)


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


@router.put("/{transaction_id}/cost")
def set_cost(
    transaction_id: TransactionId, data: CostRequest, session: DatabaseSession
) -> TransactionDetail:
    """What securities that were transferred in had cost; no export states it."""
    transaction = _existing(session, transaction_id)
    if transaction.kind is not SecurityKind.TRANSFER_IN:
        raise HTTPException(409, "cost_not_allowed")
    cost_minor = None
    if data.cost is not None:
        try:
            cost_minor = _size(data.cost, transaction.currency)
        except ValueError:
            raise HTTPException(422, "invalid_cost") from None
    if transaction.cost_minor != cost_minor:
        transaction.cost_minor = cost_minor
        transaction.changed_manually_at = datetime.now(UTC)
        session.commit()
    return _detail(transaction)


def _check_category(session: DatabaseSession, category_id: int | None) -> None:
    if category_id is not None and session.get(Category, category_id) is None:
        raise HTTPException(404, "category_not_found")


def _existing(session: DatabaseSession, transaction_id: int) -> Transaction:
    transaction = session.scalar(
        sa.select(Transaction).where(
            Transaction.id == transaction_id, current_transactions()
        )
    )
    if transaction is None:
        raise HTTPException(404, "transaction_not_found")
    return transaction


def _plain(value: Decimal | None) -> str | None:
    return None if value is None else format(value.normalize(), "f")


def item_of(transaction: Transaction) -> TransactionItem:
    return TransactionItem(
        kind=transaction.kind,
        symbol=transaction.symbol,
        security_name=transaction.security_name,
        quantity=_plain(transaction.quantity),
        price=_plain(transaction.price),
        cost_minor=transaction.cost_minor,
        id=transaction.id,
        account_id=transaction.account_id,
        status=transaction.status,
        amount_minor=transaction.amount_minor,
        currency=transaction.currency,
        currency_exponent=CURRENCY_EXPONENTS[transaction.currency],
        booking_date=transaction.booking_date,
        value_date=transaction.value_date,
        purchase_date=transaction.purchase_date,
        original_amount_minor=transaction.original_amount_minor,
        original_currency=transaction.original_currency,
        original_currency_exponent=(
            None
            if transaction.original_currency is None
            else CURRENCY_EXPONENTS[transaction.original_currency]
        ),
        counterparty_name=transaction.counterparty_name,
        purpose=transaction.purpose,
        merchant=merchant_of(transaction.purpose),
        note=transaction.note,
        category=(
            None
            if transaction.assignment is None
            else AssignmentView(
                category_id=transaction.assignment.category_id,
                source=transaction.assignment.source,
                rule_id=transaction.assignment.rule_id,
            )
        ),
        transfer=(
            None
            if transaction.transfer_member is None
            else TransferView(
                id=transaction.transfer_member.transfer_id,
                source=transaction.transfer_member.transfer.source,
                paired=transaction.transfer_member.transfer.size == 2,
            )
        ),
    )


def _partner(transaction: Transaction) -> Transaction | None:
    member = transaction.transfer_member
    if member is None:
        return None
    for other in member.transfer.members:
        if other.transaction_id != transaction.id:
            return object_session(transaction).get(Transaction, other.transaction_id)
    return None


def _detail(transaction: Transaction) -> TransactionDetail:
    batch = transaction.import_batch
    partner = _partner(transaction)
    return TransactionDetail(
        **item_of(transaction).model_dump(),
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
        transfer_partner=None if partner is None else item_of(partner),
        contract=_paid_contract(transaction),
        proof_exemption=_exemption(transaction),
    )


def _exemption(transaction: Transaction) -> ProofExemptionView | None:
    exemption = object_session(transaction).get(ProofExemption, transaction.id)
    if exemption is None:
        return None
    return ProofExemptionView(
        reason=exemption.reason, exempted_at=exemption.exempted_at
    )


def _paid_contract(transaction: Transaction) -> ContractRef | None:
    row = (
        object_session(transaction)
        .execute(
            sa.select(Contract.id, Contract.name)
            .join(ContractSeries, ContractSeries.contract_id == Contract.id)
            .join(
                RecurringMember, RecurringMember.series_id == ContractSeries.series_id
            )
            .where(RecurringMember.transaction_id == transaction.id)
        )
        .one_or_none()
    )
    return None if row is None else ContractRef(id=row.id, name=row.name)
