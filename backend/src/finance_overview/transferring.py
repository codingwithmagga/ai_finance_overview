"""Find, link, and unlink transfers between own accounts.

Nothing here commits: the caller does. The application is the only writer, so
the checks here keep the invariants that the tables cannot express: a pair has
two accounts, opposite amounts, and booked transactions.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy.orm import Session, aliased

from finance_overview.config import TRANSFER_WINDOW_DAYS
from finance_overview.statements import SecurityKind, TransactionStatus
from finance_overview.storage.models import (
    Account,
    AccountType,
    ImportBatch,
    Transaction,
    Transfer,
    TransferMember,
    TransferRejection,
    TransferSource,
)
from finance_overview.transfer_matching import (
    Candidate,
    Certainty,
    Leg,
    Proposal,
    propose,
)


class Refusal(StrEnum):
    TRANSACTION_NOT_FOUND = "transaction_not_found"
    TRANSFER_NOT_FOUND = "transfer_not_found"
    ALREADY_LINKED = "already_linked"
    # Not booked, or not opposite amounts in one currency in two accounts.
    INVALID_TRANSFER = "invalid_transfer"


class TransferRefused(Exception):
    def __init__(self, reason: Refusal) -> None:
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class Suggestion:
    outgoing: Transaction
    incoming: Transaction
    certainty: Certainty


def account_ibans(session: Session) -> dict[int, str]:
    """The IBAN of every account that an import has linked one to."""
    rows = session.execute(
        sa.select(ImportBatch.account_id, ImportBatch.account_iban)
        .where(ImportBatch.account_iban.is_not(None))
        .order_by(ImportBatch.id)
    )
    return {account_id: iban for account_id, iban in rows}


def _credit_cards(session: Session) -> set[int]:
    query = sa.select(Account.id).where(Account.type == AccountType.CREDIT_CARD)
    return set(session.scalars(query))


def _can_be_transfer(side: type[Transaction]) -> sa.ColumnElement[bool]:
    """Payments, deposits, and withdrawals.

    Trades stay in the account, and dividends, interest, fees, and taxes have no
    other side in an own account.
    """
    return sa.or_(
        side.kind.is_(None),
        side.kind.in_((SecurityKind.DEPOSIT, SecurityKind.WITHDRAWAL)),
    )


def _candidates(session: Session) -> list[tuple[Candidate, int, int]]:
    """Pairs that are free, in two accounts, and fit in amount, currency, and time."""
    out, inc = aliased(Transaction), aliased(Transaction)
    taken = sa.select(TransferMember.transaction_id)
    rejected = sa.exists().where(
        TransferRejection.first_transaction_id == sa.func.min(out.id, inc.id),
        TransferRejection.second_transaction_id == sa.func.max(out.id, inc.id),
    )
    days_apart = sa.func.abs(
        sa.func.julianday(out.booking_date) - sa.func.julianday(inc.booking_date)
    )
    rows = session.execute(
        sa.select(
            out.id,
            out.account_id,
            out.counterparty_iban,
            inc.id,
            inc.account_id,
            inc.counterparty_iban,
            rejected,
        )
        .where(
            out.status == TransactionStatus.BOOKED,
            inc.status == TransactionStatus.BOOKED,
            _can_be_transfer(out),
            _can_be_transfer(inc),
            out.amount_minor < 0,
            inc.amount_minor == -out.amount_minor,
            inc.currency == out.currency,
            inc.account_id != out.account_id,
            days_apart <= TRANSFER_WINDOW_DAYS,
            out.id.not_in(taken),
            inc.id.not_in(taken),
        )
        .order_by(out.booking_date, out.id, inc.id)
    ).all()
    ibans = account_ibans(session)
    cards = _credit_cards(session)
    return [
        (
            Candidate(
                Leg(out_id, ibans.get(out_account), out_iban, out_account in cards),
                Leg(inc_id, ibans.get(inc_account), inc_iban, inc_account in cards),
                rejected=is_rejected,
            ),
            out_id,
            inc_id,
        )
        for (
            out_id,
            out_account,
            out_iban,
            inc_id,
            inc_account,
            inc_iban,
            is_rejected,
        ) in rows
    ]


def _proposals(session: Session) -> list[Proposal]:
    return propose(
        [candidate for candidate, _, _ in _candidates(session)],
        own_ibans=account_ibans(session).values(),
    )


def link_certain(session: Session) -> int:
    """Link every certain pair that is still free. Returns how many."""
    certain = [
        proposal
        for proposal in _proposals(session)
        if proposal.certainty is Certainty.CERTAIN
    ]
    for proposal in certain:
        _store(
            session, TransferSource.AUTO, 2, proposal.outgoing_id, proposal.incoming_id
        )
    session.flush()
    return len(certain)


def suggestions(session: Session) -> list[Suggestion]:
    """The pairs that the user has to decide: not certain, not rejected."""
    open_ = [
        proposal
        for proposal in _proposals(session)
        if proposal.certainty is not Certainty.CERTAIN
    ]
    ids = {id_ for p in open_ for id_ in (p.outgoing_id, p.incoming_id)}
    found = {
        t.id: t
        for t in session.scalars(sa.select(Transaction).where(Transaction.id.in_(ids)))
    }
    return [
        Suggestion(found[p.outgoing_id], found[p.incoming_id], p.certainty)
        for p in open_
    ]


def link(session: Session, transactions: Sequence[Transaction]) -> Transfer:
    """Link by hand: a pair, or one transaction whose other side is not imported."""
    for transaction in transactions:
        if transaction.transfer_member is not None:
            raise TransferRefused(Refusal.ALREADY_LINKED)
        if transaction.status is not TransactionStatus.BOOKED:
            raise TransferRefused(Refusal.INVALID_TRANSFER)
    if len(transactions) == 2:
        first, second = transactions
        opposite = (
            first.currency == second.currency
            and first.amount_minor == -second.amount_minor
            and first.amount_minor != 0
        )
        if not opposite or first.account_id == second.account_id:
            raise TransferRefused(Refusal.INVALID_TRANSFER)
        session.execute(
            sa.delete(TransferRejection).where(*_rejection_key(first.id, second.id))
        )
    now = datetime.now(UTC)
    for transaction in transactions:
        transaction.changed_manually_at = now
    outgoing_first = sorted(transactions, key=lambda t: t.amount_minor)
    transfer = _store(
        session,
        TransferSource.MANUAL,
        len(transactions),
        *(t.id for t in outgoing_first),
    )
    session.flush()
    for transaction in transactions:
        session.refresh(transaction)
    return transfer


def unlink(session: Session, transfer: Transfer) -> None:
    """Dissolve a transfer. A pair is remembered, so it is not found again."""
    ids = sorted(member.transaction_id for member in transfer.members)
    transactions = session.scalars(
        sa.select(Transaction).where(Transaction.id.in_(ids))
    ).all()
    now = datetime.now(UTC)
    for transaction in transactions:
        transaction.changed_manually_at = now
    if len(ids) == 2:
        _reject(session, ids[0], ids[1])
    session.execute(sa.delete(Transfer).where(Transfer.id == transfer.id))
    session.flush()
    for transaction in transactions:
        session.refresh(transaction)


def reject(session: Session, first: Transaction, second: Transaction) -> None:
    """Remember that two transactions are no transfer."""
    if first.id == second.id:
        raise TransferRefused(Refusal.INVALID_TRANSFER)
    _reject(session, first.id, second.id)
    session.flush()


def remove_broken(session: Session) -> None:
    """Remove transfers that lost a transaction, so that no link is left half."""
    members = (
        sa.select(sa.func.count())
        .select_from(TransferMember)
        .where(TransferMember.transfer_id == Transfer.id)
        .scalar_subquery()
    )
    session.execute(sa.delete(Transfer).where(members < Transfer.size))
    session.flush()


def _rejection_key(first: int, second: int) -> list[sa.ColumnElement[bool]]:
    low, high = sorted((first, second))
    return [
        TransferRejection.first_transaction_id == low,
        TransferRejection.second_transaction_id == high,
    ]


def _reject(session: Session, first: int, second: int) -> None:
    low, high = sorted((first, second))
    exists = session.scalar(sa.select(sa.exists().where(*_rejection_key(low, high))))
    if not exists:
        session.add(
            TransferRejection(first_transaction_id=low, second_transaction_id=high)
        )


def _store(
    session: Session, source: TransferSource, size: int, *transaction_ids: int
) -> Transfer:
    transfer = Transfer(source=source, size=size)
    transfer.members = [TransferMember(transaction_id=id_) for id_ in transaction_ids]
    session.add(transfer)
    return transfer
