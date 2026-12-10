"""Suggest, decide on, and extend series of recurring payments in the database.

Nothing here commits: the caller does. A decision of the user, confirmed or
rejected, owns its transactions, so heuristics never move them. Later
transactions of the same payee that continue the series join it, which is how
decisions survive new imports.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview.recurrence import (
    Payment,
    Series,
    accepts,
    classify,
    detect,
    group_key,
    merchant_of,
)
from finance_overview.statements import TransactionStatus
from finance_overview.storage.models import (
    Contract,
    ContractSeries,
    RecurringMember,
    RecurringSeries,
    SeriesStatus,
    Transaction,
    is_asset_movement,
)


class Refusal(StrEnum):
    TRANSACTION_NOT_FOUND = "transaction_not_found"
    SERIES_NOT_FOUND = "series_not_found"
    ALREADY_IN_SERIES = "already_in_series"
    # Not booked expenses in one currency that follow an interval.
    INVALID_SERIES = "invalid_series"
    # Only a confirmed series can be ended or merged.
    NOT_CONFIRMED = "not_confirmed"


class SeriesRefused(Exception):
    def __init__(self, reason: Refusal) -> None:
        self.reason = reason
        super().__init__(reason)


# Booked expenses that are not transfers between own accounts. Pending
# transactions never count, and income is no recurring payment.
ELIGIBLE = (
    Transaction.status == TransactionStatus.BOOKED,
    Transaction.amount_minor < 0,
    ~Transaction.transfer_member.has(),
    # A savings plan is a regular purchase, not a payment to a provider.
    ~is_asset_movement(),
)


def _payment(transaction: Transaction) -> Payment | None:
    if transaction.booking_date is None:
        return None
    # Without anything that names the payee the key is empty: such a
    # transaction can be part of a series by hand but is never suggested.
    key = group_key(
        transaction.creditor_id,
        transaction.mandate_reference,
        transaction.counterparty_name,
        transaction.purpose,
    )
    return Payment(
        transaction.id,
        transaction.booking_date,
        transaction.amount_minor,
        transaction.currency,
        key or "",
    )


def eligible_payments(session: Session) -> dict[int, Payment]:
    transactions = session.scalars(sa.select(Transaction).where(*ELIGIBLE))
    payments = (_payment(t) for t in transactions)
    return {p.id: p for p in payments if p is not None}


def members_by_series(session: Session) -> dict[int, list[Transaction]]:
    """The valid transactions of every series, oldest first."""
    rows = session.execute(
        sa.select(RecurringMember.series_id, Transaction)
        .join(Transaction, Transaction.id == RecurringMember.transaction_id)
        .where(*ELIGIBLE)
        .order_by(Transaction.booking_date, Transaction.id)
    )
    found: dict[int, list[Transaction]] = {}
    for series_id, transaction in rows:
        found.setdefault(series_id, []).append(transaction)
    return found


def series_name(transactions: list[Transaction]) -> str | None:
    """The latest merchant, else the latest counterparty.

    A payment service is the counterparty of every purchase; the merchant is
    who is paid in the end.
    """
    newest_first = list(reversed(transactions))
    merchant = next((m for t in newest_first if (m := merchant_of(t.purpose))), None)
    return merchant or next(
        (t.counterparty_name for t in newest_first if t.counterparty_name), None
    )


@dataclass(frozen=True)
class PaidContract:
    id: int
    name: str


def paid_contracts(session: Session) -> dict[int, PaidContract]:
    """The contract that each linked series pays for, by series."""
    rows = session.execute(
        sa.select(ContractSeries.series_id, Contract.id, Contract.name).join(
            Contract, Contract.id == ContractSeries.contract_id
        )
    )
    return {row.series_id: PaidContract(row.id, row.name) for row in rows}


def contracts_losing_series(
    session: Session, transaction_ids: set[int]
) -> list[PaidContract]:
    """The contracts whose series would have no payments left without these.

    Such a series disappears, and with it the link to its contract.
    """
    paid = paid_contracts(session)
    lost = {
        paid[series_id]
        for series_id, members in members_by_series(session).items()
        if series_id in paid and {t.id for t in members} <= transaction_ids
    }
    return sorted(lost, key=lambda c: (c.name.casefold(), c.id))


def refresh(session: Session) -> None:
    """Remove empty series, then let series take in the payments that continue them."""
    session.execute(
        sa.delete(RecurringSeries).where(
            ~sa.exists().where(RecurringMember.series_id == RecurringSeries.id)
        )
    )
    payments = eligible_payments(session)
    owner = {
        transaction_id: series_id
        for transaction_id, series_id in session.execute(
            sa.select(RecurringMember.transaction_id, RecurringMember.series_id)
        )
    }
    free = sorted(
        (p for id_, p in payments.items() if id_ not in owner and p.key),
        key=lambda p: (p.day, p.id),
    )
    for series in session.scalars(
        sa.select(RecurringSeries).order_by(RecurringSeries.id)
    ):
        members = [
            payments[id_]
            for id_, series_id in owner.items()
            if series_id == series.id and id_ in payments
        ]
        for payment in _joining(series, members, free):
            session.add(RecurringMember(transaction_id=payment.id, series_id=series.id))
            free.remove(payment)
    session.flush()


def _joining(
    series: RecurringSeries, members: list[Payment], free: list[Payment]
) -> list[Payment]:
    keys = {m.key for m in members if m.key}
    joined: list[Payment] = []
    changed = True
    while changed:
        changed = False
        for candidate in free:
            if (
                candidate in joined
                or candidate.currency != series.currency
                or candidate.key not in keys
                or not members
                or not _continues(series, members, candidate)
            ):
                continue
            joined.append(candidate)
            members.append(candidate)
            changed = True
    return joined


def _continues(
    series: RecurringSeries, members: list[Payment], candidate: Payment
) -> bool:
    nearest = min(
        members, key=lambda m: (abs((m.day - candidate.day).days), m.day, m.id)
    )
    earlier, later = (
        (candidate, nearest) if candidate.day < nearest.day else (nearest, candidate)
    )
    return accepts(series.interval, candidate.key, earlier, later)


def suggestions(session: Session) -> list[Series]:
    """Series among the payments that no decision owns."""
    taken = set(session.scalars(sa.select(RecurringMember.transaction_id)))
    return detect(
        p for id_, p in eligible_payments(session).items() if id_ not in taken and p.key
    )


def decide(
    session: Session, transactions: Sequence[Transaction], status: SeriesStatus
) -> RecurringSeries:
    """Confirm or reject a series of payments."""
    payments = []
    for transaction in transactions:
        payment = _payment(transaction)
        if (
            payment is None
            or transaction.status is not TransactionStatus.BOOKED
            or transaction.amount_minor >= 0
            or transaction.transfer_member is not None
        ):
            raise SeriesRefused(Refusal.INVALID_SERIES)
        payments.append(payment)
    ids = [t.id for t in transactions]
    owned = session.scalar(
        sa.select(sa.exists().where(RecurringMember.transaction_id.in_(ids)))
    )
    if owned:
        raise SeriesRefused(Refusal.ALREADY_IN_SERIES)
    interval = classify([p.day for p in payments])
    if (
        len(set(ids)) != len(ids)
        or len(ids) < 2
        or len({p.currency for p in payments}) != 1
        or interval is None
    ):
        raise SeriesRefused(Refusal.INVALID_SERIES)
    now = datetime.now(UTC)
    for transaction in transactions:
        transaction.changed_manually_at = now
    series = RecurringSeries(
        status=status, interval=interval, currency=payments[0].currency
    )
    series.members = [RecurringMember(transaction_id=id_) for id_ in ids]
    session.add(series)
    session.flush()
    return series


def merge(session: Session, target: RecurringSeries, source: RecurringSeries) -> None:
    """Move everything of `source` into `target`, for example after a new contract."""
    if target.status is not SeriesStatus.CONFIRMED:
        raise SeriesRefused(Refusal.NOT_CONFIRMED)
    if source.status is not SeriesStatus.CONFIRMED:
        raise SeriesRefused(Refusal.NOT_CONFIRMED)
    if source.id == target.id or source.currency != target.currency:
        raise SeriesRefused(Refusal.INVALID_SERIES)
    session.execute(
        sa.update(RecurringMember)
        .where(RecurringMember.series_id == source.id)
        .values(series_id=target.id)
    )
    # The contract of the old series is paid by the new one now, unless that
    # one already pays for a contract.
    if session.get(ContractSeries, target.id) is None:
        session.execute(
            sa.update(ContractSeries)
            .where(ContractSeries.series_id == source.id)
            .values(series_id=target.id)
        )
    session.execute(sa.delete(RecurringSeries).where(RecurringSeries.id == source.id))
    session.expire_all()


def end(series: RecurringSeries, ended: bool) -> None:
    if series.status is not SeriesStatus.CONFIRMED:
        raise SeriesRefused(Refusal.NOT_CONFIRMED)
    series.ended = ended
