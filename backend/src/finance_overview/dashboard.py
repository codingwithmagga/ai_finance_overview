"""The figures of the dashboard: months, categories, gaps, and balances.

Everything is added up here, per currency, and never across currencies.
Pending entries and transfers never count. A transaction without a category is
counted as uncategorized, so that no amount drops out of the sums.
"""

from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.coverage import AccountCoverage, account_coverage
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.statements import TransactionStatus
from finance_overview.storage.models import (
    Account,
    AccountType,
    Category,
    CategoryAssignment,
    ImportBatch,
    Transaction,
    TransferMember,
    current_transactions,
    is_asset_movement,
)

MAX_ACCOUNT_FILTERS = 100
MAX_MONTHS = 36
DEFAULT_MONTHS = 12

router = APIRouter(prefix="/dashboard")


class DashboardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Empty: all accounts.
    account_ids: list[Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]] = Field(
        default=[], max_length=MAX_ACCOUNT_FILTERS
    )
    # The last months that hold booked transactions, the newest month included.
    months: Annotated[int, Field(ge=1, le=MAX_MONTHS, strict=True)] = DEFAULT_MONTHS


class MonthView(BaseModel):
    # "2026-03"
    month: str
    first_day: date
    last_day: date
    # False if an account's imports leave out days of it, or it is not over yet.
    complete: bool


class MonthTotalsView(BaseModel):
    income_minor: int
    # Negative, like the amounts it adds up.
    expense_minor: int
    # Income plus expense.
    net_minor: int
    booked_count: int


class CategoryRowView(BaseModel):
    # A top-level category with its subcategories; null: uncategorized.
    category_id: int | None
    # Per month, in the order of `months`. Expenses are negative, and a refund
    # reduces them. Transfers are not part of it.
    amounts_minor: list[int]
    total_minor: int
    booked_count: int
    # The newest month minus the one before; null with only one month.
    change_minor: int | None


class CurrencyView(BaseModel):
    currency: str
    currency_exponent: int
    months: list[MonthTotalsView]
    categories: list[CategoryRowView]


class GapView(BaseModel):
    account_id: int
    start: date
    end: date


class BalancePointView(BaseModel):
    date: date
    balance_minor: int


class BalanceSeriesView(BaseModel):
    account_id: int
    currency: str
    currency_exponent: int
    # False: closing balances that imported files stated. True: the running
    # sum of a building savings account's booked transactions.
    computed: bool
    points: list[BalancePointView]


class DashboardView(BaseModel):
    months: list[MonthView]
    currencies: list[CurrencyView]
    # Days that the imports of an account leave out, inside the months.
    gaps: list[GapView]
    # Balances that imported files stated, and those of building savings
    # accounts computed from all their transactions; no balance is guessed.
    balances: list[BalanceSeriesView]


@dataclass(frozen=True)
class Window:
    months: list[tuple[int, int]]

    @property
    def first_day(self) -> date:
        year, month = self.months[0]
        return date(year, month, 1)

    @property
    def last_day(self) -> date:
        year, month = self.months[-1]
        return date(year, month, monthrange(year, month)[1])


@router.post("")
def dashboard(data: DashboardRequest, session: DatabaseSession) -> DashboardView:
    return build_dashboard(session, tuple(data.account_ids), data.months)


def build_dashboard(
    session: Session, account_ids: tuple[int, ...], month_count: int
) -> DashboardView:
    window = _window(session, account_ids, month_count)
    if window is None:
        return DashboardView(months=[], currencies=[], gaps=[], balances=[])
    coverage = [
        c
        for c in account_coverage(session)
        if (not account_ids or c.account_id in account_ids) and c.periods
    ]
    return DashboardView(
        months=[_month_view(month, coverage) for month in window.months],
        currencies=_currencies(session, account_ids, window),
        gaps=_gaps(coverage, window),
        balances=[
            *_balances(session, account_ids, window),
            *_computed_balances(session, account_ids, window),
        ],
    )


def _booked_figures(account_ids: tuple[int, ...]) -> list[sa.ColumnElement[bool]]:
    """What counts: booked, existing, no transfer, and no trade or deposit."""
    conditions = [
        current_transactions(),
        Transaction.status == TransactionStatus.BOOKED,
        ~sa.exists().where(TransferMember.transaction_id == Transaction.id),
        ~is_asset_movement(),
    ]
    if account_ids:
        conditions.append(Transaction.account_id.in_(account_ids))
    return conditions


def _window(
    session: Session, account_ids: tuple[int, ...], month_count: int
) -> Window | None:
    """The months up to the newest one that has a counted transaction."""
    newest = session.scalar(
        sa.select(sa.func.max(Transaction.booking_date)).where(
            *_booked_figures(account_ids)
        )
    )
    if newest is None:
        return None
    index = newest.year * 12 + newest.month - 1
    return Window(
        [(i // 12, i % 12 + 1) for i in range(index - month_count + 1, index + 1)]
    )


def _month_view(month: tuple[int, int], coverage: list[AccountCoverage]) -> MonthView:
    year, number = month
    first = date(year, number, 1)
    last = date(year, number, monthrange(year, number)[1])
    complete = bool(coverage) and all(
        any(p.start <= first and last <= p.end for p in c.periods) for c in coverage
    )
    return MonthView(
        month=f"{year:04d}-{number:02d}",
        first_day=first,
        last_day=last,
        complete=complete,
    )


def _gaps(coverage: list[AccountCoverage], window: Window) -> list[GapView]:
    return [
        GapView(account_id=c.account_id, start=gap.start, end=gap.end)
        for c in coverage
        for gap in c.gaps
        if gap.end >= window.first_day and gap.start <= window.last_day
    ]


def _currencies(
    session: Session, account_ids: tuple[int, ...], window: Window
) -> list[CurrencyView]:
    month_key = sa.func.strftime("%Y-%m", Transaction.booking_date)
    amount = Transaction.amount_minor
    in_window = [
        *_booked_figures(account_ids),
        Transaction.booking_date >= window.first_day,
        Transaction.booking_date <= window.last_day,
    ]
    keys = [f"{year:04d}-{month:02d}" for year, month in window.months]
    totals = {
        (currency, month): MonthTotalsView(
            income_minor=income,
            expense_minor=expense,
            net_minor=income + expense,
            booked_count=count,
        )
        for currency, month, income, expense, count in session.execute(
            sa.select(
                Transaction.currency,
                month_key,
                sa.func.sum(sa.case((amount > 0, amount), else_=0)),
                sa.func.sum(sa.case((amount < 0, amount), else_=0)),
                sa.func.count(),
            )
            .where(*in_window)
            .group_by(Transaction.currency, month_key)
        )
    }
    own = sa.orm.aliased(Category)
    top = sa.func.coalesce(own.parent_id, own.id)
    by_category: dict[str, dict[int | None, dict[str, tuple[int, int]]]] = defaultdict(
        lambda: defaultdict(dict)
    )
    for currency, category_id, month, total, count in session.execute(
        sa.select(
            Transaction.currency, top, month_key, sa.func.sum(amount), sa.func.count()
        )
        .select_from(Transaction)
        .outerjoin(
            CategoryAssignment, CategoryAssignment.transaction_id == Transaction.id
        )
        .outerjoin(own, own.id == CategoryAssignment.category_id)
        .where(*in_window)
        .group_by(Transaction.currency, top, month_key)
    ):
        by_category[currency][category_id][month] = (total, count)
    currencies = sorted({currency for currency, _ in totals})
    return [
        CurrencyView(
            currency=currency,
            currency_exponent=CURRENCY_EXPONENTS[currency],
            months=[
                totals.get(
                    (currency, key),
                    MonthTotalsView(
                        income_minor=0, expense_minor=0, net_minor=0, booked_count=0
                    ),
                )
                for key in keys
            ],
            categories=_rows(by_category[currency], keys),
        )
        for currency in currencies
    ]


def _rows(
    figures: dict[int | None, dict[str, tuple[int, int]]], keys: list[str]
) -> list[CategoryRowView]:
    rows = []
    for category_id, per_month in figures.items():
        amounts = [per_month.get(key, (0, 0))[0] for key in keys]
        rows.append(
            CategoryRowView(
                category_id=category_id,
                amounts_minor=amounts,
                total_minor=sum(amounts),
                booked_count=sum(count for _, count in per_month.values()),
                change_minor=amounts[-1] - amounts[-2] if len(amounts) > 1 else None,
            )
        )
    # The biggest expenses first; ties and the rest in a stable order.
    return sorted(
        rows, key=lambda r: (r.total_minor, r.category_id is None, r.category_id or 0)
    )


def _balances(
    session: Session, account_ids: tuple[int, ...], window: Window
) -> list[BalanceSeriesView]:
    query = (
        sa.select(
            ImportBatch.account_id,
            ImportBatch.closing_balance_currency,
            ImportBatch.closing_balance_date,
            ImportBatch.closing_balance_minor,
        )
        .where(
            ImportBatch.closing_balance_minor.is_not(None),
            ImportBatch.closing_balance_date >= window.first_day,
            ImportBatch.closing_balance_date <= window.last_day,
        )
        .order_by(ImportBatch.id)
    )
    if account_ids:
        query = query.where(ImportBatch.account_id.in_(account_ids))
    # The newest import wins for a day.
    points: dict[tuple[int, str | None], dict[date | None, int | None]] = defaultdict(
        dict
    )
    for account_id, currency, day, minor in session.execute(query):
        points[(account_id, currency)][day] = minor
    return [
        BalanceSeriesView(
            account_id=account_id,
            currency=currency,
            currency_exponent=CURRENCY_EXPONENTS[currency],
            computed=False,
            points=[
                BalancePointView(date=day, balance_minor=value)
                for day, value in sorted(by_day.items())
            ],
        )
        for (account_id, currency), by_day in sorted(points.items())
    ]


def _computed_balances(
    session: Session, account_ids: tuple[int, ...], window: Window
) -> list[BalanceSeriesView]:
    """The balance of building savings accounts after each day with bookings.

    Bookings before the window carry over to its first day, so that an account
    that books rarely still shows its balance.
    """
    query = (
        sa.select(
            Transaction.account_id,
            Transaction.currency,
            Transaction.booking_date,
            sa.func.sum(Transaction.amount_minor),
        )
        .join(Account, Account.id == Transaction.account_id)
        .where(
            Account.type == AccountType.BUILDING_SAVINGS,
            Transaction.status == TransactionStatus.BOOKED,
            current_transactions(),
            Transaction.booking_date <= window.last_day,
        )
        .group_by(
            Transaction.account_id, Transaction.currency, Transaction.booking_date
        )
        .order_by(
            Transaction.account_id, Transaction.currency, Transaction.booking_date
        )
    )
    if account_ids:
        query = query.where(Transaction.account_id.in_(account_ids))
    points: dict[tuple[int, str], dict[date, int]] = defaultdict(dict)
    totals: dict[tuple[int, str], int] = defaultdict(int)
    for account_id, currency, day, minor in session.execute(query):
        key = (account_id, currency)
        totals[key] += minor
        points[key][max(day, window.first_day)] = totals[key]
    return [
        BalanceSeriesView(
            account_id=account_id,
            currency=currency,
            currency_exponent=CURRENCY_EXPONENTS[currency],
            computed=True,
            points=[
                BalancePointView(date=day, balance_minor=value)
                for day, value in by_day.items()
            ],
        )
        for (account_id, currency), by_day in points.items()
    ]
