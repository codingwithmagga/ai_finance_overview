"""The API of recurring payments and subscriptions."""

from datetime import date
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from finance_overview import recurring_series as store
from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.categorizing import categorize_automatically
from finance_overview.money import CURRENCY_EXPONENTS
from finance_overview.recurrence import (
    Interval,
    Payment,
    Reason,
    Series,
    basis_of,
    group_key,
    merchant_of,
    summarize,
)
from finance_overview.storage.models import (
    RecurringSeries,
    SeriesStatus,
    Transaction,
)
from finance_overview.transactions import ContractRef, TransactionItem, item_of

SeriesId = Annotated[int, Path(ge=1, le=MAX_ID)]
MAX_SERIES_TRANSACTIONS = 1000

_STATUS = {
    store.Refusal.TRANSACTION_NOT_FOUND: 404,
    store.Refusal.SERIES_NOT_FOUND: 404,
    store.Refusal.ALREADY_IN_SERIES: 409,
    store.Refusal.NOT_CONFIRMED: 409,
    store.Refusal.INVALID_SERIES: 422,
}


def today() -> date:
    """The current day; tests replace it."""
    return date.today()


Today = Annotated[date, Depends(today)]


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_ids: Annotated[
        list[Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]],
        Field(min_length=2, max_length=MAX_SERIES_TRANSACTIONS),
    ]


class EndRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ended: bool


class MergeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series_id: Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]


class PriceChangeItem(BaseModel):
    day: date
    from_minor: int
    to_minor: int


class SeriesItem(BaseModel):
    # Zero for a suggestion, which has no decision yet.
    id: int
    status: SeriesStatus | None
    interval: Interval
    # What tied the payments together: the mandate, merchant, or counterparty.
    basis: str
    currency: str
    currency_exponent: int
    name: str | None
    ended: bool
    payment_count: int
    first_day: date
    last_day: date
    amount_minor: int
    monthly_minor: int
    yearly_minor: int
    next_expected: date | None
    missed: int
    price_changes: list[PriceChangeItem]
    reasons: list[Reason]
    # The contract this series pays for; forgetting the series unlinks it.
    contract: ContractRef | None
    # The payments that led here, newest first.
    transactions: list[TransactionItem]


class CurrencyTotal(BaseModel):
    currency: str
    currency_exponent: int
    monthly_minor: int
    yearly_minor: int
    count: int


class Overview(BaseModel):
    series: list[SeriesItem]
    suggestions: list[SeriesItem]
    rejected: list[SeriesItem]
    # Active confirmed series, per currency; currencies are never added up.
    totals: list[CurrencyTotal]


router = APIRouter(prefix="/recurring")


@router.post("/detect")
def detect_recurring(session: DatabaseSession, today: Today) -> Overview:
    """Let decided series take in new payments, then list everything."""
    store.refresh(session)
    # New payments of a series take the category of its contract.
    categorize_automatically(session)
    session.commit()
    return _overview(session, today)


@router.post("/series", status_code=201)
def confirm(
    data: DecisionRequest, session: DatabaseSession, today: Today
) -> SeriesItem:
    series = _decide(session, data, SeriesStatus.CONFIRMED)
    session.commit()
    return _view(session, series, today)


@router.post("/rejections", status_code=204)
def reject(data: DecisionRequest, session: DatabaseSession) -> Response:
    _decide(session, data, SeriesStatus.REJECTED)
    session.commit()
    return Response(status_code=204)


@router.patch("/series/{series_id}")
def end_series(
    series_id: SeriesId, data: EndRequest, session: DatabaseSession, today: Today
) -> SeriesItem:
    series = _series(session, series_id)
    _guarded(session, lambda: store.end(series, data.ended))
    session.commit()
    return _view(session, series, today)


@router.post("/series/{series_id}/merge")
def merge_series(
    series_id: SeriesId, data: MergeRequest, session: DatabaseSession, today: Today
) -> SeriesItem:
    target = _series(session, series_id)
    source = _series(session, data.series_id)
    _guarded(session, lambda: store.merge(session, target, source))
    categorize_automatically(session)
    session.commit()
    return _view(session, target, today)


@router.delete("/series/{series_id}", status_code=204)
def forget(series_id: SeriesId, session: DatabaseSession) -> Response:
    """Take back a decision. Its payments may be suggested again."""
    session.delete(_series(session, series_id))
    session.flush()
    # Its payments no longer get the category of its contract.
    categorize_automatically(session)
    session.commit()
    return Response(status_code=204)


def _guarded(session: DatabaseSession, action):  # type: ignore[no-untyped-def]
    try:
        return action()
    except store.SeriesRefused as refusal:
        session.rollback()
        raise HTTPException(_STATUS[refusal.reason], refusal.reason) from None


def _series(session: DatabaseSession, series_id: int) -> RecurringSeries:
    series = session.get(RecurringSeries, series_id)
    if series is None:
        raise HTTPException(404, store.Refusal.SERIES_NOT_FOUND)
    return series


def _decide(
    session: DatabaseSession, data: DecisionRequest, status: SeriesStatus
) -> RecurringSeries:
    ids = data.transaction_ids
    found = {
        t.id: t
        for t in session.scalars(sa.select(Transaction).where(Transaction.id.in_(ids)))
    }
    if len(found) != len(set(ids)):
        raise HTTPException(404, store.Refusal.TRANSACTION_NOT_FOUND)
    return _guarded(
        session, lambda: store.decide(session, [found[id_] for id_ in ids], status)
    )


def _name(transactions: list[Transaction]) -> str | None:
    """The latest merchant, else the latest counterparty.

    A payment service is the counterparty of every purchase; the merchant is
    who is paid in the end.
    """
    newest_first = list(reversed(transactions))
    merchant = next((m for t in newest_first if (m := merchant_of(t.purpose))), None)
    return merchant or next(
        (t.counterparty_name for t in newest_first if t.counterparty_name), None
    )


def _item(
    series_id: int,
    status: SeriesStatus | None,
    interval: Interval,
    currency: str,
    transactions: list[Transaction],
    ended: bool,
    today: date,
    contract: store.PaidContract | None = None,
) -> SeriesItem:
    payments = [
        Payment(t.id, t.booking_date, t.amount_minor, currency, "")
        for t in transactions
        if t.booking_date is not None
    ]
    summary = summarize(interval, payments, today, ended)
    first = transactions[0]
    key = group_key(
        first.creditor_id,
        first.mandate_reference,
        first.counterparty_name,
        first.purpose,
    )
    return SeriesItem(
        id=series_id,
        status=status,
        interval=interval,
        basis=basis_of(key),
        currency=currency,
        currency_exponent=CURRENCY_EXPONENTS[currency],
        name=_name(transactions),
        ended=ended,
        payment_count=len(transactions),
        first_day=summary.first_day,
        last_day=summary.last_day,
        amount_minor=summary.amount_minor,
        monthly_minor=summary.monthly_minor,
        yearly_minor=summary.yearly_minor,
        next_expected=summary.next_expected,
        missed=summary.missed,
        price_changes=[
            PriceChangeItem(day=c.day, from_minor=c.from_minor, to_minor=c.to_minor)
            for c in summary.price_changes
        ],
        reasons=list(summary.reasons),
        contract=None
        if contract is None
        else ContractRef(id=contract.id, name=contract.name),
        transactions=[item_of(t) for t in reversed(transactions)],
    )


def _view(session: DatabaseSession, series: RecurringSeries, today: date) -> SeriesItem:
    transactions = store.members_by_series(session).get(series.id)
    if not transactions:
        raise HTTPException(404, store.Refusal.SERIES_NOT_FOUND)
    return _item(
        series.id,
        series.status,
        series.interval,
        series.currency,
        transactions,
        series.ended,
        today,
        store.paid_contracts(session).get(series.id),
    )


def decided_series(session: Session, today: date) -> list[SeriesItem]:
    """Confirmed and rejected series with their figures, oldest decision first."""
    members = store.members_by_series(session)
    paid = store.paid_contracts(session)
    return [
        _item(
            s.id,
            s.status,
            s.interval,
            s.currency,
            members[s.id],
            s.ended,
            today,
            paid.get(s.id),
        )
        for s in session.scalars(
            sa.select(RecurringSeries).order_by(RecurringSeries.id)
        )
        if s.id in members
    ]


def _overview(session: DatabaseSession, today: date) -> Overview:
    decided = decided_series(session, today)
    confirmed = _with_several_contracts(
        [i for i in decided if i.status is SeriesStatus.CONFIRMED]
    )
    rejected = [i for i in decided if i.status is SeriesStatus.REJECTED]
    return Overview(
        series=sorted(confirmed, key=lambda i: ((i.name or "").casefold(), i.id)),
        suggestions=_suggestions(session, today),
        rejected=rejected,
        totals=_totals(confirmed),
    )


def _suggestions(session: DatabaseSession, today: date) -> list[SeriesItem]:
    found = store.suggestions(session)
    ids = {p.id for s in found for p in s.payments}
    transactions = {
        t.id: t
        for t in session.scalars(sa.select(Transaction).where(Transaction.id.in_(ids)))
    }
    return [_suggestion(s, transactions, today) for s in found]


def _suggestion(
    series: Series, transactions: dict[int, Transaction], today: date
) -> SeriesItem:
    members = [transactions[p.id] for p in series.payments]
    return _item(0, None, series.interval, series.currency, members, False, today)


def _with_several_contracts(items: list[SeriesItem]) -> list[SeriesItem]:
    active = [i for i in items if not i.ended]
    payees = [(i.currency, group_key(None, None, i.name)) for i in active]
    for item, payee in zip(active, payees, strict=True):
        if payee[1] is not None and payees.count(payee) > 1:
            item.reasons.append(Reason.SEVERAL_CONTRACTS)
    return items


def _totals(items: list[SeriesItem]) -> list[CurrencyTotal]:
    totals: dict[str, CurrencyTotal] = {}
    for item in items:
        if item.ended:
            continue
        total = totals.setdefault(
            item.currency,
            CurrencyTotal(
                currency=item.currency,
                currency_exponent=item.currency_exponent,
                monthly_minor=0,
                yearly_minor=0,
                count=0,
            ),
        )
        total.monthly_minor += item.monthly_minor
        total.yearly_minor += item.yearly_minor
        total.count += 1
    return sorted(totals.values(), key=lambda t: t.currency)
