"""Preview, confirm, and undo imports.

A preview changes nothing. Confirming reads the same file again, inside the one
database transaction that also stores it. Nothing here commits: the caller does.
"""

import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy.orm import Session, selectinload

from finance_overview.balances import (
    BalanceCheck,
    BalanceStatus,
    check_balances,
    latest_closing_balance,
)
from finance_overview.categorizing import categorize_automatically
from finance_overview.coverage import month_period, months_of, upload_period
from finance_overview.document_links import SeriesWithDocuments, series_losing_documents
from finance_overview.matching import (
    Classification,
    Details,
    Known,
    Match,
    Sighting,
    fingerprint,
    match_transactions,
)
from finance_overview.profile_store import load_profiles
from finance_overview.recurring_series import (
    PaidContract,
    contracts_losing_series,
)
from finance_overview.recurring_series import refresh as refresh_recurring
from finance_overview.statement_files import is_broker_format, read_statement_file
from finance_overview.statements import (
    Balance,
    Notice,
    ParsedTransaction,
    ParseResult,
    Period,
    TransactionStatus,
)
from finance_overview.storage.models import (
    Account,
    AccountType,
    ImportBatch,
    Transaction,
    TransactionSighting,
    current_transactions,
)
from finance_overview.transferring import link_certain, remove_broken

SIGHTING_FIELDS = (
    "amount",
    "booking_date",
    "value_date",
    "counterparty_name",
    "counterparty_iban",
    "purpose",
    "end_to_end_reference",
    "bank_reference",
)


class Refusal(StrEnum):
    ACCOUNT_NOT_FOUND = "account_not_found"
    # The file does not tell which account it is about.
    ACCOUNT_REQUIRED = "account_required"
    # The file is about another account than the chosen one.
    ACCOUNT_MISMATCH = "account_mismatch"
    # A broker export belongs into a securities account.
    ACCOUNT_TYPE_MISMATCH = "account_type_mismatch"
    SEVERAL_ACCOUNTS = "several_accounts"
    PREVIEW_OUTDATED = "preview_outdated"
    BALANCE_MISMATCH = "balance_mismatch"
    NOTHING_TO_IMPORT = "nothing_to_import"
    INVALID_DECISIONS = "invalid_decisions"
    # The file holds nothing of the month that it is said to be about.
    INVALID_MONTH = "invalid_month"
    IMPORT_NOT_FOUND = "import_not_found"
    MANUAL_CHANGES = "manual_changes"


class ImportRefused(Exception):
    def __init__(self, reason: Refusal) -> None:
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class Upload:
    file_name: str
    content: bytes
    # The CSV profile that the user chose.
    profile_id: int | None = None


@dataclass(frozen=True)
class Decision:
    """The user's answer about an uncertain entry."""

    position: int
    # The transaction that the entry is, or None if it is a new one.
    same_as: int | None


@dataclass(frozen=True)
class Plan:
    """What confirming an upload into an account would do."""

    account_id: int
    source_format: str
    # The CSV profile that read the file.
    profile_id: int | None
    account_iban: str | None
    # The days that the upload is about.
    period: Period | None
    # The months that the user may say the file is about. Only for files read
    # with a profile, which never state their period.
    months: tuple[str, ...]
    entries: tuple[ParsedTransaction, ...]
    matches: tuple[Match, ...]
    # The known transactions that matches and candidates refer to.
    referenced: dict[int, Transaction]
    replaced_pending: int
    balances: tuple[BalanceCheck, ...]
    # What the stored import remembers; the checks above are not kept.
    closing_balance: Balance | None
    notices: tuple[Notice, ...]
    has_changes: bool
    token: str


@dataclass(frozen=True)
class UndoPlan:
    # Transactions that only this import holds.
    removed: int
    # Transactions that later imports hold as well.
    kept: int
    # How many of the removed ones the user changed by hand.
    manual_changes: int
    # Contracts that lose a series because none of its payments would be left.
    unlinked_contracts: list[PaidContract]
    # Series whose linked documents would go with them.
    series_losing_documents: list[SeriesWithDocuments]


def plan_import(
    session: Session, upload: Upload, account_id: int | None, today: date
) -> Plan:
    """Read the file and compare it with the account. Raises for unusable input."""
    read = read_statement_file(
        upload.file_name, upload.content, load_profiles(session), upload.profile_id
    )
    result = read.result
    iban = _file_iban(result)
    account_id, linked = _resolve_account(session, account_id, iban)
    if (
        is_broker_format(read.source_format)
        and session.get(Account, account_id).type is not AccountType.SECURITIES
    ):
        raise ImportRefused(Refusal.ACCOUNT_TYPE_MISMATCH)
    entries = tuple(
        entry for statement in result.statements for entry in statement.transactions
    )

    transactions = session.scalars(
        sa.select(Transaction)
        .where(Transaction.account_id == account_id, current_transactions())
        .options(selectinload(Transaction.import_batch))
        .order_by(Transaction.id)
    ).all()
    booked = {t.id: t for t in transactions if t.status is TransactionStatus.BOOKED}
    pending = [t for t in transactions if t.status is TransactionStatus.PENDING]
    known = _known(session, account_id, booked)
    matches = tuple(match_transactions(entries, known, read.source_format))
    referenced = {
        id_: booked[id_]
        for match in matches
        for id_ in (match.match_id, *match.candidate_ids)
        if id_ is not None
    }
    balances = tuple(check_balances(statement) for statement in result.statements)

    has_changes = (
        (iban is not None and not linked)
        or any(
            match.classification in (Classification.NEW, Classification.UNCERTAIN)
            for match in matches
        )
        or _pending_content(pending)
        != _pending_content(
            [e for e in entries if e.status is TransactionStatus.PENDING]
        )
    )
    token = _token(
        upload,
        account_id,
        # Another profile reads the same file differently.
        read.profile and read.profile.model_dump(mode="json"),
        [asdict(match) for match in matches],
        [t.id for t in pending],
    )
    return Plan(
        account_id=account_id,
        source_format=read.source_format,
        profile_id=read.profile_id,
        account_iban=iban,
        period=upload_period(result.statements),
        months=() if read.profile_id is None else months_of(entries, today),
        entries=entries,
        matches=matches,
        referenced=referenced,
        replaced_pending=len(pending),
        balances=balances,
        closing_balance=latest_closing_balance(result.statements),
        notices=result.notices,
        has_changes=has_changes,
        token=token,
    )


def confirm_import(
    session: Session,
    upload: Upload,
    account_id: int,
    token: str,
    decisions: Sequence[Decision],
    today: date,
    month: str | None = None,
) -> ImportBatch:
    """Store what the preview showed, with the user's decisions.

    With a month, the file covers all its days instead of only those between
    its first and last booking.
    """
    # A write that changes nothing: from here on no one else can change the data,
    # so what is compared is still true when it is stored.
    session.execute(
        sa.update(Account).where(Account.id == account_id).values(name=Account.name)
    )
    plan = plan_import(session, upload, account_id, today)
    if plan.token != token:
        raise ImportRefused(Refusal.PREVIEW_OUTDATED)
    if any(check.status is BalanceStatus.MISMATCH for check in plan.balances):
        raise ImportRefused(Refusal.BALANCE_MISMATCH)
    if not plan.has_changes:
        raise ImportRefused(Refusal.NOTHING_TO_IMPORT)
    decided = _decided(plan.matches, decisions)
    if month is not None and month not in plan.months:
        raise ImportRefused(Refusal.INVALID_MONTH)
    period = plan.period if month is None else month_period(month, today)

    closing = plan.closing_balance
    batch = ImportBatch(
        account_id=account_id,
        source_name=upload.file_name,
        source_format=plan.source_format,
        imported_at=datetime.now(UTC),
        account_iban=plan.account_iban,
        period_start=period and period.start,
        period_end=period and period.end,
        closing_balance_minor=closing and closing.amount.amount_minor,
        closing_balance_currency=closing and closing.amount.currency,
        closing_balance_date=closing and closing.date,
    )
    session.add(batch)
    session.flush()
    for entry, match in zip(plan.entries, plan.matches, strict=True):
        same_as = decided.get(match.position, match.match_id)
        if same_as is None:
            session.add(_transaction(batch, entry))
        else:
            session.add(_sighting(batch, same_as, entry))
    session.flush()
    # Only certain pairs; the others wait for the user's decision.
    link_certain(session)
    # Decided series take in what continues them.
    refresh_recurring(session)
    # In the same database transaction, so that no import is left uncategorized.
    # After the series: a contract categorizes the payments they took in.
    categorize_automatically(session, Transaction.import_batch_id == batch.id)
    return batch


def plan_undo(session: Session, import_id: int) -> UndoPlan:
    """What undoing an import would do."""
    batch = _batch(session, import_id)
    owned = _owned(session, batch)
    keepers = _keepers(session, batch)
    removed = [t for t in owned if t.id not in keepers]
    removed_ids = {t.id for t in removed}
    return UndoPlan(
        removed=len(removed),
        kept=len(owned) - len(removed),
        manual_changes=sum(t.changed_manually_at is not None for t in removed),
        unlinked_contracts=contracts_losing_series(session, removed_ids),
        series_losing_documents=series_losing_documents(session, removed_ids),
    )


def undo_import(
    session: Session, import_id: int, discard_manual_changes: bool = False
) -> None:
    """Remove what only this import added.

    A transaction that a later import holds too passes on to that import.
    """
    # Takes the write lock first, as in confirm_import.
    session.execute(
        sa.update(ImportBatch)
        .where(ImportBatch.id == import_id)
        .values(source_name=ImportBatch.source_name)
    )
    if plan_undo(session, import_id).manual_changes and not discard_manual_changes:
        raise ImportRefused(Refusal.MANUAL_CHANGES)
    batch = _batch(session, import_id)
    keepers = _keepers(session, batch)
    for transaction in _owned(session, batch):
        keeper = keepers.get(transaction.id)
        if keeper is None:
            session.delete(transaction)
        else:
            transaction.import_batch_id = keeper.import_batch_id
            transaction.source_position = keeper.source_position
    session.flush()
    session.execute(
        sa.delete(TransactionSighting).where(
            TransactionSighting.import_batch_id == batch.id
        )
    )
    session.delete(batch)
    session.flush()
    remove_broken(session)
    # Payments may have left a series and with it the category of its contract.
    categorize_automatically(session)


def _file_iban(result: ParseResult) -> str | None:
    ibans = {statement.account_iban for statement in result.statements}
    # A report without an IBAN might be about any account.
    if len(ibans) > 1:
        raise ImportRefused(Refusal.SEVERAL_ACCOUNTS)
    return ibans.pop()


def _resolve_account(
    session: Session, chosen: int | None, iban: str | None
) -> tuple[int, bool]:
    """The account of a file, and whether it is already linked to the file's IBAN.

    Earlier imports link IBANs and accounts, so undoing them removes the link.
    """
    if chosen is not None and session.get(Account, chosen) is None:
        raise ImportRefused(Refusal.ACCOUNT_NOT_FOUND)
    holder = None
    if iban is not None:
        holder = session.scalar(
            sa.select(ImportBatch.account_id)
            .where(ImportBatch.account_iban == iban)
            .limit(1)
        )
    if chosen is None:
        if holder is None:
            raise ImportRefused(Refusal.ACCOUNT_REQUIRED)
        return holder, True
    if holder is not None:
        if holder != chosen:
            raise ImportRefused(Refusal.ACCOUNT_MISMATCH)
        return chosen, True
    other = session.scalar(
        sa.select(ImportBatch.id)
        .where(ImportBatch.account_id == chosen, ImportBatch.account_iban.is_not(None))
        .limit(1)
    )
    if iban is not None and other is not None:
        raise ImportRefused(Refusal.ACCOUNT_MISMATCH)
    return chosen, False


def _known(
    session: Session, account_id: int, booked: dict[int, Transaction]
) -> list[Known]:
    """The booked transactions with every way in which files have stated them."""
    later: dict[int, list[Sighting]] = {}
    sightings = session.scalars(
        sa.select(TransactionSighting)
        .join(ImportBatch)
        .where(ImportBatch.account_id == account_id)
        .options(selectinload(TransactionSighting.import_batch))
        .order_by(TransactionSighting.import_batch_id, TransactionSighting.id)
    )
    for seen in sightings:
        later.setdefault(seen.transaction_id, []).append(
            Sighting(seen.import_batch.source_format, seen)
        )
    return [
        Known(
            id_,
            (
                Sighting(transaction.import_batch.source_format, transaction),
                *later.get(id_, []),
            ),
        )
        for id_, transaction in booked.items()
    ]


def _pending_content(entries: Sequence[Details]) -> Counter:
    return Counter(
        (fingerprint(entry), entry.value_date, entry.bank_reference)
        for entry in entries
    )


def _token(upload: Upload, account_id: int, *state: object) -> str:
    """Changes with the file, the account, and anything the user was shown."""
    digest = hashlib.sha256(upload.content).hexdigest()
    described = json.dumps([digest, account_id, *state])
    return hashlib.sha256(described.encode()).hexdigest()


def _decided(
    matches: Sequence[Match], decisions: Sequence[Decision]
) -> dict[int, int | None]:
    """The decisions by position, if they answer every uncertain entry once."""
    candidates = {
        match.position: match.candidate_ids
        for match in matches
        if match.classification is Classification.UNCERTAIN
    }
    decided = {decision.position: decision.same_as for decision in decisions}
    chosen = [same_as for same_as in decided.values() if same_as is not None]
    if (
        len(decided) != len(decisions)
        or decided.keys() != candidates.keys()
        or any(
            same_as is not None and same_as not in candidates[position]
            for position, same_as in decided.items()
        )
        # Two entries cannot be the same transaction.
        or len(chosen) != len(set(chosen))
    ):
        raise ImportRefused(Refusal.INVALID_DECISIONS)
    return decided


def _transaction(batch: ImportBatch, entry: ParsedTransaction) -> Transaction:
    values = asdict(entry)
    # asdict() also turns the amount into a dictionary.
    values["amount"] = entry.amount
    values["source_position"] = values.pop("position")
    original = values.pop("original_amount")
    if original is not None:
        values["original_amount_minor"] = original["amount_minor"]
        values["original_currency"] = original["currency"]
    return Transaction(account_id=batch.account_id, import_batch_id=batch.id, **values)


def _sighting(
    batch: ImportBatch, transaction_id: int, entry: ParsedTransaction
) -> TransactionSighting:
    return TransactionSighting(
        transaction_id=transaction_id,
        import_batch_id=batch.id,
        source_position=entry.position,
        **{name: getattr(entry, name) for name in SIGHTING_FIELDS},
    )


def _batch(session: Session, import_id: int) -> ImportBatch:
    batch = session.get(ImportBatch, import_id)
    if batch is None:
        raise ImportRefused(Refusal.IMPORT_NOT_FOUND)
    return batch


def _owned(session: Session, batch: ImportBatch) -> Sequence[Transaction]:
    return session.scalars(
        sa.select(Transaction).where(Transaction.import_batch_id == batch.id)
    ).all()


def _keepers(session: Session, batch: ImportBatch) -> dict[int, TransactionSighting]:
    """For each transaction of the batch, the first other import that holds it."""
    sightings = session.scalars(
        sa.select(TransactionSighting)
        .join(Transaction)
        .where(
            Transaction.import_batch_id == batch.id,
            TransactionSighting.import_batch_id != batch.id,
        )
        .order_by(TransactionSighting.import_batch_id.desc())
    )
    # Later ones are overwritten by earlier ones.
    return {seen.transaction_id: seen for seen in sightings}
