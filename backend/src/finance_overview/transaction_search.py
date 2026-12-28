"""Search, filter, sort, and total the transactions that exist for the user.

Search terms only ever travel as bound parameters; nothing here logs them.
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import reduce

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview.statements import TransactionStatus
from finance_overview.storage.database import fold_text
from finance_overview.storage.models import (
    Category,
    CategoryAssignment,
    Transaction,
    TransferMember,
    current_transactions,
    is_asset_movement,
)


class Direction(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


class SortField(StrEnum):
    BOOKING_DATE = "booking_date"
    AMOUNT = "amount"
    COUNTERPARTY = "counterparty"


class SortOrder(StrEnum):
    ASCENDING = "ascending"
    DESCENDING = "descending"


@dataclass(frozen=True)
class Criteria:
    account_ids: tuple[int, ...] = ()
    booked_from: date | None = None
    booked_to: date | None = None
    currency: str | None = None
    # The size of the amount, whatever its sign; only with a currency.
    min_size_minor: int | None = None
    max_size_minor: int | None = None
    terms: tuple[str, ...] = ()
    status: TransactionStatus | None = None
    direction: Direction | None = None
    # A category and its subcategories, or only what has none.
    category_id: int | None = None
    uncategorized: bool = False
    # Only transfers (True) or none of them (False).
    transfer: bool | None = None


@dataclass(frozen=True)
class CurrencyTotals:
    currency: str
    income_minor: int
    # Negative, like the amounts it adds up.
    expense_minor: int
    booked_count: int


@dataclass(frozen=True)
class Page:
    transactions: list[Transaction]
    matching_count: int
    totals: list[CurrencyTotals]
    # Matching entries that the totals leave out.
    pending_count: int
    # Matching booked transfers, which the totals leave out as well.
    transfer_count: int
    # Matching booked trades, deposits, and withdrawals, which they leave out too.
    asset_movement_count: int


# What a search term is looked for in.
SEARCHED_COLUMNS = (
    Transaction.counterparty_name,
    Transaction.counterparty_iban,
    Transaction.purpose,
    Transaction.note,
    Transaction.end_to_end_reference,
    Transaction.mandate_reference,
    Transaction.creditor_id,
    Transaction.bank_reference,
)


def search_terms(text: str) -> tuple[str, ...]:
    """The words of a search; an entry has to contain all of them."""
    return tuple(dict.fromkeys(fold_text(word) or "" for word in text.split()))


def _is_transfer() -> sa.ColumnElement[bool]:
    return sa.exists().where(TransferMember.transaction_id == Transaction.id)


def _counted() -> sa.ColumnElement[bool]:
    """Neither a transfer nor a trade, deposit, or withdrawal: income or expense."""
    return sa.and_(~_is_transfer(), ~is_asset_movement())


def _conditions(criteria: Criteria) -> list[sa.ColumnElement[bool]]:
    size = sa.func.abs(Transaction.amount_minor)
    conditions = [current_transactions()]
    if criteria.account_ids:
        conditions.append(Transaction.account_id.in_(criteria.account_ids))
    if criteria.booked_from is not None:
        conditions.append(Transaction.booking_date >= criteria.booked_from)
    if criteria.booked_to is not None:
        conditions.append(Transaction.booking_date <= criteria.booked_to)
    if criteria.currency is not None:
        conditions.append(Transaction.currency == criteria.currency)
    if criteria.min_size_minor is not None:
        conditions.append(size >= criteria.min_size_minor)
    if criteria.max_size_minor is not None:
        conditions.append(size <= criteria.max_size_minor)
    if criteria.status is not None:
        conditions.append(Transaction.status == criteria.status)
    # A transfer is neither income nor expense.
    if criteria.direction is Direction.INCOME:
        conditions += [Transaction.amount_minor > 0, _counted()]
    if criteria.direction is Direction.EXPENSE:
        conditions += [Transaction.amount_minor < 0, _counted()]
    if criteria.transfer is not None:
        conditions.append(_is_transfer() if criteria.transfer else ~_is_transfer())
    if criteria.category_id is not None:
        family = sa.select(Category.id).where(
            sa.or_(
                Category.id == criteria.category_id,
                Category.parent_id == criteria.category_id,
            )
        )
        conditions.append(
            sa.exists().where(
                CategoryAssignment.transaction_id == Transaction.id,
                CategoryAssignment.category_id.in_(family),
            )
        )
    if criteria.uncategorized:
        # A transfer, a trade, a deposit, and a withdrawal need no category.
        conditions.append(
            ~sa.exists().where(CategoryAssignment.transaction_id == Transaction.id)
        )
        conditions.append(_counted())
    if criteria.terms:
        # Joined with a line break, which no term contains.
        joined = reduce(
            lambda left, right: left + "\n" + right,
            (sa.func.coalesce(column, "") for column in SEARCHED_COLUMNS),
        )
        haystack = sa.func.fold(joined)
        conditions += [sa.func.instr(haystack, term) > 0 for term in criteria.terms]
    return conditions


def _order(field: SortField, order: SortOrder) -> list[sa.ColumnElement[object]]:
    key: sa.ColumnElement[object] = {
        SortField.BOOKING_DATE: Transaction.booking_date,
        SortField.AMOUNT: Transaction.amount_minor,
        SortField.COUNTERPARTY: sa.func.fold(
            sa.func.coalesce(Transaction.counterparty_name, "")
        ),
    }[field]
    direction = key.asc() if order is SortOrder.ASCENDING else key.desc()
    # The ID makes the order, and so the pages, stable.
    return [direction.nulls_last(), Transaction.id.desc()]


def find_transactions(
    session: Session,
    criteria: Criteria,
    field: SortField,
    order: SortOrder,
    page: int,
    page_size: int,
) -> Page:
    conditions = _conditions(criteria)
    transactions = session.scalars(
        sa.select(Transaction)
        .where(*conditions)
        .order_by(*_order(field, order))
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    matching_count = _count(session, conditions)
    pending_count = _count(
        session, [*conditions, Transaction.status == TransactionStatus.PENDING]
    )
    transfer_count = _count(
        session,
        [*conditions, Transaction.status == TransactionStatus.BOOKED, _is_transfer()],
    )
    movement_count = _count(
        session,
        [
            *conditions,
            Transaction.status == TransactionStatus.BOOKED,
            ~_is_transfer(),
            is_asset_movement(),
        ],
    )
    return Page(
        transactions=list(transactions),
        asset_movement_count=movement_count,
        matching_count=matching_count,
        totals=_totals(session, conditions),
        pending_count=pending_count,
        transfer_count=transfer_count,
    )


def uncategorized_transactions(session: Session) -> list[Transaction]:
    """All booked transactions that still need a category, newest first."""
    criteria = Criteria(uncategorized=True, status=TransactionStatus.BOOKED)
    return list(
        session.scalars(
            sa.select(Transaction)
            .where(*_conditions(criteria))
            .order_by(*_order(SortField.BOOKING_DATE, SortOrder.DESCENDING))
        )
    )


def _count(session: Session, conditions: list[sa.ColumnElement[bool]]) -> int:
    query = sa.select(sa.func.count()).select_from(Transaction).where(*conditions)
    return session.execute(query).scalar_one()


def _totals(
    session: Session, conditions: list[sa.ColumnElement[bool]]
) -> list[CurrencyTotals]:
    """Per currency, over everything that matches.

    Pending entries, transfers, and asset movements never count.
    """
    amount = Transaction.amount_minor
    query = (
        sa.select(
            Transaction.currency,
            sa.func.coalesce(sa.func.sum(sa.case((amount > 0, amount), else_=0)), 0),
            sa.func.coalesce(sa.func.sum(sa.case((amount < 0, amount), else_=0)), 0),
            sa.func.count(),
        )
        .where(
            *conditions,
            Transaction.status == TransactionStatus.BOOKED,
            _counted(),
        )
        .group_by(Transaction.currency)
        .order_by(Transaction.currency)
    )
    return [CurrencyTotals(*row) for row in session.execute(query)]
