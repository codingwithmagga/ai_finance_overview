"""Find what has no proof yet: transactions, contracts, and recurring series.

Only the stored document links count; nothing here talks to Paperless.

A transaction is covered by a document linked to it, to the confirmed series
it belongs to, or to the contract that series pays for, and by the user's
exemption. A contract and the series that pay for it are one obligation: a
contract document linked to any of them covers all of them.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview import recurring_series
from finance_overview.contract_terms import ContractStatus
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.recurrence import Interval
from finance_overview.statements import TransactionStatus
from finance_overview.storage.database import fold_text
from finance_overview.storage.models import (
    Category,
    CategoryAssignment,
    Contract,
    ContractSeries,
    DocumentKind,
    DocumentLink,
    ProofExemption,
    RecurringMember,
    RecurringSeries,
    SeriesStatus,
    Transaction,
    TransferMember,
    is_asset_movement,
)
from finance_overview.transaction_search import SortOrder


class ProofSort(StrEnum):
    AMOUNT = "amount"
    BOOKING_DATE = "booking_date"


@dataclass(frozen=True)
class ProofCriteria:
    # The smallest size of an amount, whatever its sign, in any currency.
    min_amount: Decimal
    account_ids: tuple[int, ...] = ()
    booked_from: date | None = None
    booked_to: date | None = None
    # A category and its subcategories; None: those that need proof.
    category_id: int | None = None
    # Refunds and other income as well as expenses.
    include_income: bool = False


@dataclass(frozen=True)
class ProofPage:
    transactions: list[Transaction]
    matching_count: int


def min_size_minor(min_amount: Decimal, currency: str) -> int:
    """The minimum in minor units; a fraction the currency lacks rounds up."""
    numerator, denominator = min_amount.as_integer_ratio()
    return -(-numerator * 10 ** CURRENCY_EXPONENTS[currency] // denominator)


def _categories(category_id: int | None) -> sa.Select[tuple[int]]:
    if category_id is not None:
        return sa.select(Category.id).where(
            sa.or_(Category.id == category_id, Category.parent_id == category_id)
        )
    marked = sa.select(Category.id).where(Category.needs_proof)
    return sa.select(Category.id).where(
        sa.or_(Category.needs_proof, Category.parent_id.in_(marked))
    )


def _large_enough(min_amount: Decimal) -> sa.ColumnElement[bool]:
    minimum = sa.case(
        {
            currency: min_size_minor(min_amount, currency)
            for currency in CURRENCY_EXPONENTS
        },
        value=Transaction.currency,
    )
    return sa.func.abs(Transaction.amount_minor) >= minimum


def _covered_through_series() -> sa.ColumnElement[bool]:
    """A document of the transaction's series or of the contract it pays for."""
    member = sa.orm.aliased(RecurringMember)
    paid = sa.orm.aliased(ContractSeries)
    series_document = sa.exists().where(DocumentLink.series_id == member.series_id)
    contract_document = sa.exists().where(
        paid.series_id == member.series_id,
        DocumentLink.contract_id == paid.contract_id,
    )
    return sa.exists().where(
        member.transaction_id == Transaction.id,
        RecurringSeries.id == member.series_id,
        RecurringSeries.status == SeriesStatus.CONFIRMED,
        sa.or_(series_document, contract_document),
    )


def _conditions(criteria: ProofCriteria) -> list[sa.ColumnElement[bool]]:
    # Booked entries are always current; pending ones never count.
    conditions = [
        Transaction.status == TransactionStatus.BOOKED,
        Transaction.amount_minor != 0
        if criteria.include_income
        else Transaction.amount_minor < 0,
        # Transfers between own accounts and asset movements are no expenses.
        ~sa.exists().where(TransferMember.transaction_id == Transaction.id),
        ~is_asset_movement(),
        sa.exists().where(
            CategoryAssignment.transaction_id == Transaction.id,
            CategoryAssignment.category_id.in_(_categories(criteria.category_id)),
        ),
        _large_enough(criteria.min_amount),
        ~sa.exists().where(DocumentLink.transaction_id == Transaction.id),
        ~sa.exists().where(ProofExemption.transaction_id == Transaction.id),
        ~_covered_through_series(),
    ]
    if criteria.account_ids:
        conditions.append(Transaction.account_id.in_(criteria.account_ids))
    if criteria.booked_from is not None:
        conditions.append(Transaction.booking_date >= criteria.booked_from)
    if criteria.booked_to is not None:
        conditions.append(Transaction.booking_date <= criteria.booked_to)
    return conditions


def _order(sort: ProofSort, order: SortOrder) -> list[sa.ColumnElement[object]]:
    key: sa.ColumnElement[object] = (
        sa.func.abs(Transaction.amount_minor)
        if sort is ProofSort.AMOUNT
        else Transaction.booking_date
    )
    direction = key.asc() if order is SortOrder.ASCENDING else key.desc()
    # Sizes are compared within a currency only. The ID keeps pages stable.
    first = [Transaction.currency] if sort is ProofSort.AMOUNT else []
    return [*first, direction, Transaction.id.desc()]


def find_unproven(
    session: Session,
    criteria: ProofCriteria,
    sort: ProofSort,
    order: SortOrder,
    page: int,
    page_size: int,
) -> ProofPage:
    conditions = _conditions(criteria)
    transactions = session.scalars(
        sa.select(Transaction)
        .where(*conditions)
        .order_by(*_order(sort, order))
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    count = session.execute(
        sa.select(sa.func.count()).select_from(Transaction).where(*conditions)
    ).scalar_one()
    return ProofPage(list(transactions), count)


@dataclass(frozen=True)
class UnprovenContract:
    id: int
    name: str
    provider: str | None
    series_ids: list[int]


@dataclass(frozen=True)
class UnprovenSeries:
    id: int
    name: str | None
    interval: Interval
    currency: str
    # The latest payment, negative for an expense.
    latest_amount_minor: int | None


@dataclass(frozen=True)
class Obligations:
    contracts: list[UnprovenContract]
    series: list[UnprovenSeries]


def _has_contract_document() -> sa.ColumnElement[bool]:
    """A contract document linked to the contract or to a series paying for it."""
    direct = sa.exists().where(
        DocumentLink.contract_id == Contract.id,
        DocumentLink.kind == DocumentKind.CONTRACT,
    )
    through_series = sa.exists().where(
        ContractSeries.contract_id == Contract.id,
        DocumentLink.series_id == ContractSeries.series_id,
        DocumentLink.kind == DocumentKind.CONTRACT,
    )
    return sa.or_(direct, through_series)


def find_unproven_obligations(session: Session) -> Obligations:
    """Running contracts and active series that have no contract document."""
    contracts = session.scalars(
        sa.select(Contract).where(
            Contract.status != ContractStatus.ENDED,
            ~_has_contract_document(),
        )
    ).all()
    documented_series = sa.select(DocumentLink.series_id).where(
        DocumentLink.kind == DocumentKind.CONTRACT,
        DocumentLink.series_id.is_not(None),
    )
    series = session.scalars(
        sa.select(RecurringSeries)
        .where(
            RecurringSeries.status == SeriesStatus.CONFIRMED,
            ~RecurringSeries.ended,
            # A series that pays for a contract is listed with the contract.
            RecurringSeries.id.not_in(sa.select(ContractSeries.series_id)),
            RecurringSeries.id.not_in(documented_series),
        )
        .order_by(RecurringSeries.id)
    ).all()
    members = recurring_series.members_by_series(session) if series else {}
    return Obligations(
        contracts=[
            UnprovenContract(
                id=c.id,
                name=c.name,
                provider=c.provider,
                series_ids=sorted(link.series_id for link in c.links),
            )
            for c in sorted(contracts, key=lambda c: (fold_text(c.name), c.id))
        ],
        series=[_unproven_series(s, members.get(s.id, [])) for s in series],
    )


def _unproven_series(
    series: RecurringSeries, payments: list[Transaction]
) -> UnprovenSeries:
    return UnprovenSeries(
        id=series.id,
        name=recurring_series.series_name(payments),
        interval=series.interval,
        currency=series.currency,
        latest_amount_minor=payments[-1].amount_minor if payments else None,
    )
