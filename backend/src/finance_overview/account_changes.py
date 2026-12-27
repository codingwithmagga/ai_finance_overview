"""Change the type of an account, and delete an account with what it holds."""

import hashlib
import json
from dataclasses import asdict, dataclass
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview.categorizing import categorize_automatically
from finance_overview.document_links import (
    SeriesWithDocuments,
    series_losing_documents,
)
from finance_overview.recurring_series import PaidContract, contracts_losing_series
from finance_overview.storage.models import (
    Account,
    AccountType,
    BuildingSavingsTerms,
    DocumentLink,
    ImportBatch,
    RecurringMember,
    RecurringSeries,
    Transaction,
    TransactionSighting,
    TransferMember,
)
from finance_overview.transferring import remove_broken

# Their transactions mean the same, so an account may move freely between them.
# Credit cards and securities accounts store fields of their own.
INTERCHANGEABLE_TYPES = frozenset(
    {
        AccountType.CHECKING,
        AccountType.SAVINGS,
        AccountType.SETTLEMENT,
        AccountType.BUILDING_SAVINGS,
    }
)


class Refusal(StrEnum):
    ACCOUNT_NOT_FOUND = "account_not_found"
    ACCOUNT_TYPE_LOCKED = "account_type_locked"
    ACCOUNT_CHANGED = "account_changed"


class AccountChangeRefused(Exception):
    def __init__(self, reason: Refusal) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class DeletionPlan:
    imports: int
    transactions: int
    # How many of its transactions the user changed by hand.
    manual_changes: int
    # Transfers that lose this account's side and go away.
    transfers: int
    # Series that lose payments; those without any left go away.
    series: int
    unlinked_contracts: list[PaidContract]
    # Documents linked to its transactions.
    document_links: int
    series_losing_documents: list[SeriesWithDocuments]
    has_terms: bool
    # Changes whenever any of the above or the account itself changes.
    token: str


def change_type(session: Session, account: Account, new_type: AccountType) -> None:
    """Give the account a new type, if its transactions mean the same in it.

    Leaving the building savings type removes the terms of the contract.
    """
    if new_type is account.type:
        return
    interchangeable = {account.type, new_type} <= INTERCHANGEABLE_TYPES
    if not interchangeable and _transaction_ids(session, account.id):
        raise AccountChangeRefused(Refusal.ACCOUNT_TYPE_LOCKED)
    if account.type is AccountType.BUILDING_SAVINGS:
        session.execute(
            sa.delete(BuildingSavingsTerms).where(
                BuildingSavingsTerms.account_id == account.id
            )
        )
    account.type = new_type


def plan_deletion(session: Session, account_id: int) -> DeletionPlan:
    """What deleting an account would remove."""
    account = _account(session, account_id)
    ids = _transaction_ids(session, account_id)
    imports = session.scalar(
        sa.select(sa.func.count(ImportBatch.id)).where(
            ImportBatch.account_id == account_id
        )
    )
    manual = session.scalar(
        sa.select(sa.func.count(Transaction.id)).where(
            Transaction.account_id == account_id,
            Transaction.changed_manually_at.is_not(None),
        )
    )
    transfers = session.scalar(
        sa.select(sa.func.count(sa.distinct(TransferMember.transfer_id))).where(
            TransferMember.transaction_id.in_(ids)
        )
    )
    series = session.scalar(
        sa.select(sa.func.count(sa.distinct(RecurringMember.series_id))).where(
            RecurringMember.transaction_id.in_(ids)
        )
    )
    links = session.scalar(
        sa.select(sa.func.count(DocumentLink.id)).where(
            DocumentLink.transaction_id.in_(ids)
        )
    )
    has_terms = session.get(BuildingSavingsTerms, account_id) is not None
    contracts = contracts_losing_series(session, ids)
    losing_documents = series_losing_documents(session, ids)
    counts = {
        "imports": imports or 0,
        "transactions": len(ids),
        "manual_changes": manual or 0,
        "transfers": transfers or 0,
        "series": series or 0,
        "unlinked_contracts": contracts,
        "document_links": links or 0,
        "series_losing_documents": losing_documents,
        "has_terms": has_terms,
    }
    # A further change by hand to an already changed transaction counts too.
    latest = session.scalar(
        sa.select(sa.func.max(Transaction.changed_manually_at)).where(
            Transaction.account_id == account_id
        )
    )
    state = [str(latest), account.name, account.type, sorted(ids)]
    return DeletionPlan(**counts, token=_token(account.id, state, counts))


def delete_account(session: Session, account_id: int, token: str) -> None:
    """Delete the account with its imports and everything they brought.

    Refused if anything changed since the plan with this token was shown.
    """
    # Takes the write lock first, so that the plan cannot change underneath.
    session.execute(
        sa.update(Account).where(Account.id == account_id).values(name=Account.name)
    )
    if plan_deletion(session, account_id).token != token:
        raise AccountChangeRefused(Refusal.ACCOUNT_CHANGED)
    batches = sa.select(ImportBatch.id).where(ImportBatch.account_id == account_id)
    session.execute(
        sa.delete(TransactionSighting).where(
            TransactionSighting.import_batch_id.in_(batches)
        )
    )
    # Categories, transfer sides, series members, document links, and proof
    # exemptions go with their transactions; terms and empty periods with the
    # account.
    session.execute(sa.delete(Transaction).where(Transaction.account_id == account_id))
    session.execute(sa.delete(ImportBatch).where(ImportBatch.account_id == account_id))
    session.execute(sa.delete(Account).where(Account.id == account_id))
    session.expunge_all()
    remove_broken(session)
    session.execute(
        sa.delete(RecurringSeries).where(
            ~sa.exists().where(RecurringMember.series_id == RecurringSeries.id)
        )
    )
    # Payments may have left a series and with it the category of its contract.
    categorize_automatically(session)


def _account(session: Session, account_id: int) -> Account:
    account = session.get(Account, account_id)
    if account is None:
        raise AccountChangeRefused(Refusal.ACCOUNT_NOT_FOUND)
    return account


def _transaction_ids(session: Session, account_id: int) -> set[int]:
    return set(
        session.scalars(
            sa.select(Transaction.id).where(Transaction.account_id == account_id)
        )
    )


def _token(account_id: int, state: list[object], counts: dict[str, object]) -> str:
    described = json.dumps(
        [
            account_id,
            *state,
            {
                key: [asdict(item) for item in value]
                if isinstance(value, list)
                else value
                for key, value in counts.items()
            },
        ]
    )
    return hashlib.sha256(described.encode()).hexdigest()
