"""The tables of the database.

The schema is created and changed by the migrations only; a test compares them
with these models.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    composite,
    mapped_column,
    relationship,
)

from finance_overview.contract_terms import (
    ContractStatus,
    PaymentInterval,
    Renewal,
    Unit,
)
from finance_overview.money import Money
from finance_overview.recurrence import Interval
from finance_overview.statements import SecurityKind, TransactionStatus

MAX_ACCOUNT_NAME_LENGTH = 100
MAX_PROFILE_NAME_LENGTH = 100
MAX_NOTE_LENGTH = 2000
MAX_CATEGORY_NAME_LENGTH = 100
MAX_CONTRACT_TEXT_LENGTH = 100
MAX_SETTING_KEY_LENGTH = 64
# Paperless allows titles of 128 characters; the rest leaves room for a change.
MAX_DOCUMENT_TITLE_LENGTH = 200
MAX_CHECKSUM_LENGTH = 128
MAX_PROOF_REASON_LENGTH = 200
MAX_TARIFF_LENGTH = 100


class AccountType(StrEnum):
    CHECKING = "checking"
    SAVINGS = "savings"
    CREDIT_CARD = "credit_card"
    SETTLEMENT = "settlement"
    SECURITIES = "securities"
    BUILDING_SAVINGS = "building_savings"


class AssignmentSource(StrEnum):
    MANUAL = "manual"
    RULE = "rule"
    # The category of the contract that the transaction's series pays for.
    CONTRACT = "contract"


class TransferSource(StrEnum):
    AUTO = "auto"
    MANUAL = "manual"


class SeriesStatus(StrEnum):
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class UtcDateTime(sa.TypeDecorator[datetime]):
    """A point in time, stored in UTC. SQLite itself keeps no time zone."""

    impl = sa.DateTime
    cache_ok = True

    def process_bind_param(
        self, value: datetime | None, dialect: sa.Dialect
    ) -> datetime | None:
        if value is None:
            return None
        if value.utcoffset() is None:
            raise ValueError("Timestamp without a time zone")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(
        self, value: datetime | None, dialect: sa.Dialect
    ) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


class DecimalText(sa.TypeDecorator[Decimal]):
    """An exact decimal number, stored as plain text.

    SQLite has no exact decimal type, and its numbers are floats.
    """

    impl = sa.Text
    cache_ok = True

    def process_bind_param(
        self, value: Decimal | None, dialect: sa.Dialect
    ) -> str | None:
        if value is None:
            return None
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError("Not an exact decimal number")
        return format(value.normalize(), "f")

    def process_result_value(
        self, value: str | None, dialect: sa.Dialect
    ) -> Decimal | None:
        return None if value is None else Decimal(value)


def string_enum(enum: type[StrEnum]) -> sa.Enum:
    """Store the values, not the names. The migrations add the check."""
    return sa.Enum(
        enum,
        native_enum=False,
        length=16,
        values_callable=lambda members: [member.value for member in members],
    )


class Base(DeclarativeBase):
    metadata = sa.MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(sa.String(MAX_ACCOUNT_NAME_LENGTH))
    type: Mapped[AccountType] = mapped_column(string_enum(AccountType))


class BuildingSavingsTerms(Base):
    """What the user knows about the contract behind a building savings account.

    Every term is optional. The balance is never stored: it is the sum of the
    account's booked transactions. The contract sum and its currency are set
    both or neither, as are the rating figure and the day it applies to.
    """

    __tablename__ = "building_savings_terms"

    account_id: Mapped[int] = mapped_column(
        sa.ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True
    )
    contract_sum_minor: Mapped[int | None] = mapped_column(sa.BigInteger)
    contract_sum_currency: Mapped[str | None] = mapped_column(sa.String(3))
    tariff: Mapped[str | None] = mapped_column(sa.String(MAX_TARIFF_LENGTH))
    contract_start: Mapped[date | None]
    # Percent per year, such as 0.10.
    interest_rate: Mapped[Decimal | None] = mapped_column(DecimalText)
    # The Bewertungszahl changes every year; the day says which one it is.
    rating_figure: Mapped[Decimal | None] = mapped_column(DecimalText)
    rating_date: Mapped[date | None]


class EmptyPeriod(Base):
    """Days of an account that the user confirmed had no transactions.

    They count as covered, so a gap between two imports that nothing was
    booked in stops being reported. Both days are included.
    """

    __tablename__ = "empty_periods"
    __table_args__ = (sa.CheckConstraint('start <= "end"', name="order"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(
        sa.ForeignKey("accounts.id", ondelete="CASCADE"), index=True
    )
    start: Mapped[date]
    end: Mapped[date]
    confirmed_at: Mapped[datetime] = mapped_column(UtcDateTime)


class CsvProfileRecord(Base):
    """A profile of a CSV export, set up by the user."""

    __tablename__ = "csv_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(sa.String(MAX_PROFILE_NAME_LENGTH))
    # The profile as JSON: column names and formats, no data from files.
    definition: Mapped[str] = mapped_column(sa.Text)


class ImportBatch(Base):
    """Where transactions came from: one file imported into one account."""

    __tablename__ = "import_batches"
    # The target of the foreign key that ties transactions to the same account.
    __table_args__ = (sa.UniqueConstraint("id", "account_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(sa.ForeignKey("accounts.id"), index=True)
    source_name: Mapped[str] = mapped_column(sa.Text)
    source_format: Mapped[str] = mapped_column(sa.String(32))
    imported_at: Mapped[datetime] = mapped_column(UtcDateTime)
    # The IBAN that the file named. It assigns later files to the account.
    account_iban: Mapped[str | None] = mapped_column(sa.Text)
    # The days that the file is about, both included; both are set or neither.
    # Imports from before the third migration have none.
    period_start: Mapped[date | None]
    period_end: Mapped[date | None]
    # The closing balance that the file states, if it does; all three are set
    # or none. Imports from before the eighth migration have none.
    closing_balance_minor: Mapped[int | None] = mapped_column(sa.BigInteger)
    closing_balance_currency: Mapped[str | None] = mapped_column(sa.String(3))
    closing_balance_date: Mapped[date | None]

    account: Mapped[Account] = relationship()


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["import_batch_id", "account_id"],
            ["import_batches.id", "import_batches.account_id"],
        ),
        sa.Index(None, "account_id", "booking_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(sa.ForeignKey("accounts.id"))
    import_batch_id: Mapped[int] = mapped_column(index=True)
    # Position of the entry in its source, counted from zero.
    source_position: Mapped[int | None]
    # Whether the bank marks this as undoing an earlier transaction.
    reversal: Mapped[bool] = mapped_column(default=False, server_default=sa.false())
    # Set when the user changes something by hand; undo then asks first.
    changed_manually_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    status: Mapped[TransactionStatus] = mapped_column(string_enum(TransactionStatus))
    # Negative amounts leave the account.
    amount_minor: Mapped[int] = mapped_column(sa.BigInteger)
    currency: Mapped[str] = mapped_column(sa.String(3))
    amount: Mapped[Money] = composite("amount_minor", "currency")
    # Calendar dates as stated by the bank; pending entries may have none.
    booking_date: Mapped[date | None]
    value_date: Mapped[date | None]
    # Credit cards: the day of the purchase, and the amount in the currency of
    # the purchase. Neither one counts towards totals. Imports from before the
    # ninth migration, and other accounts, have none; the amount and its
    # currency are both set or neither.
    purchase_date: Mapped[date | None]
    original_amount_minor: Mapped[int | None] = mapped_column(sa.BigInteger)
    original_currency: Mapped[str | None] = mapped_column(sa.String(3))
    counterparty_name: Mapped[str | None] = mapped_column(sa.Text)
    counterparty_iban: Mapped[str | None] = mapped_column(sa.Text)
    purpose: Mapped[str | None] = mapped_column(sa.Text)
    end_to_end_reference: Mapped[str | None] = mapped_column(sa.Text)
    mandate_reference: Mapped[str | None] = mapped_column(sa.Text)
    creditor_id: Mapped[str | None] = mapped_column(sa.Text)
    bank_reference: Mapped[str | None] = mapped_column(sa.Text)
    # The user's own remark. It belongs to the transaction, so later imports of
    # the same transaction leave it alone.
    note: Mapped[str | None] = mapped_column(sa.Text)
    # Securities accounts: what the row is (a trade, a payout, a fee, ...). Other
    # transactions, and those from before the eleventh migration, have none.
    kind: Mapped[SecurityKind | None] = mapped_column(string_enum(SecurityKind))
    # An ISIN, or a ticker for assets that have none.
    symbol: Mapped[str | None] = mapped_column(sa.Text)
    security_name: Mapped[str | None] = mapped_column(sa.Text)
    # Trades and transfers only. Signed: what the holding gains or loses. The
    # price is for display; amounts and invested money come from `amount`.
    quantity: Mapped[Decimal | None] = mapped_column(DecimalText)
    price: Mapped[Decimal | None] = mapped_column(DecimalText)
    # What securities that were transferred in had cost, in the currency of the
    # amount. Only the user knows it, so later imports leave it alone.
    cost_minor: Mapped[int | None] = mapped_column(sa.BigInteger)

    account: Mapped[Account] = relationship(overlaps="import_batch")
    import_batch: Mapped[ImportBatch] = relationship(overlaps="account")
    # Without one, the transaction is uncategorized.
    assignment: Mapped["CategoryAssignment | None"] = relationship(
        lazy="selectin", cascade="all, delete-orphan", passive_deletes=True
    )
    # Without one, the transaction is income or expense.
    transfer_member: Mapped["TransferMember | None"] = relationship(
        lazy="selectin", cascade="all, delete-orphan", passive_deletes=True
    )


class TransactionSighting(Base):
    """A later import that holds a transaction which already existed.

    It records how that file stated the transaction, so that it is recognized
    again, and lets the transaction survive when the earlier import is undone.
    """

    __tablename__ = "transaction_sightings"
    __table_args__ = (sa.UniqueConstraint("transaction_id", "import_batch_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(
        sa.ForeignKey("transactions.id", ondelete="CASCADE")
    )
    import_batch_id: Mapped[int] = mapped_column(
        sa.ForeignKey("import_batches.id"), index=True
    )
    source_position: Mapped[int]
    amount_minor: Mapped[int] = mapped_column(sa.BigInteger)
    currency: Mapped[str] = mapped_column(sa.String(3))
    amount: Mapped[Money] = composite("amount_minor", "currency")
    booking_date: Mapped[date]
    value_date: Mapped[date | None]
    counterparty_name: Mapped[str | None] = mapped_column(sa.Text)
    counterparty_iban: Mapped[str | None] = mapped_column(sa.Text)
    purpose: Mapped[str | None] = mapped_column(sa.Text)
    end_to_end_reference: Mapped[str | None] = mapped_column(sa.Text)
    bank_reference: Mapped[str | None] = mapped_column(sa.Text)

    import_batch: Mapped[ImportBatch] = relationship()


class Category(Base):
    """A category; a subcategory names a top-level category as its parent.

    Only two levels exist, which the application enforces.
    """

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(sa.String(MAX_CATEGORY_NAME_LENGTH))
    parent_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("categories.id"), index=True
    )
    # Its expenses need a receipt or another proof, such as for taxes. A
    # subcategory needs one when it or its parent is marked.
    needs_proof: Mapped[bool] = mapped_column(default=False, server_default=sa.false())


class Rule(Base):
    """An automatic categorization; the first enabled match in order wins."""

    __tablename__ = "rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Counted from zero; the application keeps the positions gap-free.
    position: Mapped[int]
    enabled: Mapped[bool] = mapped_column(default=True, server_default=sa.true())
    category_id: Mapped[int] = mapped_column(sa.ForeignKey("categories.id"), index=True)
    # The conditions as JSON; see rule_matching.
    conditions: Mapped[str] = mapped_column(sa.Text)


class CategoryAssignment(Base):
    """The category of a transaction and why it has it."""

    __tablename__ = "category_assignments"

    transaction_id: Mapped[int] = mapped_column(
        sa.ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    category_id: Mapped[int] = mapped_column(sa.ForeignKey("categories.id"), index=True)
    source: Mapped[AssignmentSource] = mapped_column(string_enum(AssignmentSource))
    # Set exactly for rule assignments. Deleting the rule removes them; the
    # rules are then applied again.
    rule_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("rules.id", ondelete="CASCADE"), index=True
    )


class Transfer(Base):
    """Money that moved between two own accounts: neither income nor expense.

    A transfer has two transactions, or one if the other account is not
    imported. If a transaction goes away, a transfer that has fewer than `size`
    left is removed; the application does that.
    """

    __tablename__ = "transfers"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Whether the app found it or the user decided it.
    source: Mapped[TransferSource] = mapped_column(string_enum(TransferSource))
    size: Mapped[int]

    members: Mapped[list["TransferMember"]] = relationship(
        back_populates="transfer", passive_deletes=True
    )


class TransferMember(Base):
    """The primary key lets a transaction belong to one transfer at most."""

    __tablename__ = "transfer_members"

    transaction_id: Mapped[int] = mapped_column(
        sa.ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    transfer_id: Mapped[int] = mapped_column(
        sa.ForeignKey("transfers.id", ondelete="CASCADE"), index=True
    )

    transfer: Mapped[Transfer] = relationship(back_populates="members", lazy="joined")


class TransferRejection(Base):
    """A pair that the user said is no transfer; it is not suggested again."""

    __tablename__ = "transfer_rejections"
    __table_args__ = (
        sa.CheckConstraint(
            "first_transaction_id < second_transaction_id", name="ordered"
        ),
    )

    first_transaction_id: Mapped[int] = mapped_column(
        sa.ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    second_transaction_id: Mapped[int] = mapped_column(
        sa.ForeignKey("transactions.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )


class RecurringSeries(Base):
    """A decision of the user about a series of payments.

    A confirmed series is a subscription or another recurring payment; a
    rejected one is a suggestion that the user turned down. Both own their
    transactions, so later heuristics never move them. If all transactions go
    away, the application removes the series.
    """

    __tablename__ = "recurring_series"

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[SeriesStatus] = mapped_column(string_enum(SeriesStatus))
    interval: Mapped[Interval] = mapped_column(string_enum(Interval))
    currency: Mapped[str] = mapped_column(sa.String(3))
    # The user has cancelled the contract: no payment is expected any more.
    ended: Mapped[bool] = mapped_column(default=False, server_default=sa.false())

    members: Mapped[list["RecurringMember"]] = relationship(
        back_populates="series", passive_deletes=True
    )


class RecurringMember(Base):
    """The primary key lets a transaction belong to one series at most."""

    __tablename__ = "recurring_members"

    transaction_id: Mapped[int] = mapped_column(
        sa.ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    series_id: Mapped[int] = mapped_column(
        sa.ForeignKey("recurring_series.id", ondelete="CASCADE"), index=True
    )

    series: Mapped[RecurringSeries] = relationship(back_populates="members")


class Contract(Base):
    """A contract that the user manages, such as an insurance or a subscription.

    Terms that the user does not know stay NULL; the contract then gets no
    deadline. A count and its unit are set both or neither, as are the price
    and its currency. The dates of the terms are computed, never stored.
    """

    __tablename__ = "contracts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(sa.String(MAX_CONTRACT_TEXT_LENGTH))
    provider: Mapped[str | None] = mapped_column(sa.String(MAX_CONTRACT_TEXT_LENGTH))
    # Never in a calendar export.
    contract_number: Mapped[str | None] = mapped_column(
        sa.String(MAX_CONTRACT_TEXT_LENGTH)
    )
    category_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("categories.id"), index=True
    )
    start_date: Mapped[date | None]
    minimum_term_count: Mapped[int | None]
    minimum_term_unit: Mapped[Unit | None] = mapped_column(string_enum(Unit))
    renewal: Mapped[Renewal | None] = mapped_column(string_enum(Renewal))
    renewal_count: Mapped[int | None]
    renewal_unit: Mapped[Unit | None] = mapped_column(string_enum(Unit))
    notice_count: Mapped[int | None]
    notice_unit: Mapped[Unit | None] = mapped_column(string_enum(Unit))
    # A positive price per payment interval.
    price_minor: Mapped[int | None] = mapped_column(sa.BigInteger)
    currency: Mapped[str | None] = mapped_column(sa.String(3))
    payment_interval: Mapped[PaymentInterval | None] = mapped_column(
        string_enum(PaymentInterval)
    )
    # The user's own dates; they win over the computed ones.
    manual_end_date: Mapped[date | None]
    manual_notice_deadline: Mapped[date | None]
    status: Mapped[ContractStatus] = mapped_column(
        string_enum(ContractStatus),
        default=ContractStatus.ACTIVE,
        server_default=ContractStatus.ACTIVE.value,
    )
    # The day notice was given, for a cancelled contract. Nothing is sent.
    cancelled_on: Mapped[date | None]

    links: Mapped[list["ContractSeries"]] = relationship(
        back_populates="contract",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )


class ContractSeries(Base):
    """A recurring series that pays for a contract.

    The primary key lets a series belong to one contract at most. Removing the
    series, for example by undoing its imports, removes the link.
    """

    __tablename__ = "contract_series"

    series_id: Mapped[int] = mapped_column(
        sa.ForeignKey("recurring_series.id", ondelete="CASCADE"), primary_key=True
    )
    contract_id: Mapped[int] = mapped_column(
        sa.ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )

    contract: Mapped[Contract] = relationship(back_populates="links")


class DocumentKind(StrEnum):
    RECEIPT = "receipt"
    CONTRACT = "contract"
    OTHER = "other"


class DocumentLink(Base):
    """A Paperless document that the user linked to one target.

    Exactly one of transaction, series, and contract is set. The document
    stays in Paperless; the snapshot of its title, date, and checksum is shown
    while Paperless cannot be asked. Removing the target removes the link.
    """

    __tablename__ = "document_links"
    __table_args__ = (
        sa.CheckConstraint(
            "(transaction_id IS NOT NULL) + (series_id IS NOT NULL)"
            " + (contract_id IS NOT NULL) = 1",
            name="one_target",
        ),
        sa.CheckConstraint("document_id > 0", name="document_id"),
        sa.UniqueConstraint("transaction_id", "document_id"),
        sa.UniqueConstraint("series_id", "document_id"),
        sa.UniqueConstraint("contract_id", "document_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("transactions.id", ondelete="CASCADE")
    )
    series_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("recurring_series.id", ondelete="CASCADE")
    )
    contract_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("contracts.id", ondelete="CASCADE")
    )
    document_id: Mapped[int]
    kind: Mapped[DocumentKind] = mapped_column(string_enum(DocumentKind))
    confirmed_at: Mapped[datetime] = mapped_column(UtcDateTime)
    title: Mapped[str | None] = mapped_column(sa.String(MAX_DOCUMENT_TITLE_LENGTH))
    document_date: Mapped[date | None]
    original_checksum: Mapped[str | None] = mapped_column(
        sa.String(MAX_CHECKSUM_LENGTH)
    )


class DocumentRejection(Base):
    """A suggested document that the user said does not belong to a transaction.

    It is never suggested for that transaction again. Removing the transaction
    removes the rejection.
    """

    __tablename__ = "document_rejections"
    __table_args__ = (
        sa.CheckConstraint("document_id > 0", name="document_id"),
        sa.UniqueConstraint("transaction_id", "document_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(
        sa.ForeignKey("transactions.id", ondelete="CASCADE")
    )
    document_id: Mapped[int]
    rejected_at: Mapped[datetime] = mapped_column(UtcDateTime)


class ProofExemption(Base):
    """A transaction that needs no proof, in the user's words why.

    It leaves the list of transactions without proof. Removing the transaction
    removes the exemption.
    """

    __tablename__ = "proof_exemptions"
    __table_args__ = (sa.CheckConstraint("reason <> ''", name="reason"),)

    transaction_id: Mapped[int] = mapped_column(
        sa.ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    reason: Mapped[str] = mapped_column(sa.String(MAX_PROOF_REASON_LENGTH))
    exempted_at: Mapped[datetime] = mapped_column(UtcDateTime)


class CorrespondentPair(Base):
    """A Paperless correspondent confirmed for a counterparty by a link.

    The counterparty is kept in the normalized form of `receipt_matching`, so
    "Laden GmbH" and "laden" are one. Such pairs rank suggestions higher.
    """

    __tablename__ = "correspondent_pairs"
    __table_args__ = (
        sa.CheckConstraint("correspondent_id > 0", name="correspondent_id"),
        sa.CheckConstraint("counterparty <> ''", name="counterparty"),
        sa.UniqueConstraint("counterparty", "correspondent_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    counterparty: Mapped[str] = mapped_column(sa.Text)
    correspondent_id: Mapped[int]
    confirmed_at: Mapped[datetime] = mapped_column(UtcDateTime)


class SecurityPrice(Base):
    """The closing price of a security on one day, from the price service.

    It belongs to the security, not to an account or an import.
    """

    __tablename__ = "security_prices"
    __table_args__ = (sa.UniqueConstraint("symbol", "currency", "day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # What the service was asked for: an ISIN, also if a holding has a WKN, or
    # the ticker of a cryptocurrency.
    symbol: Mapped[str] = mapped_column(sa.String(20))
    currency: Mapped[str] = mapped_column(sa.String(3))
    # The trading day of the price, not the day of the request.
    day: Mapped[date]
    price: Mapped[Decimal] = mapped_column(DecimalText)
    exchange: Mapped[str] = mapped_column(sa.String(20))
    # The currency of the quote if the price was converted; null if it was not.
    converted_from: Mapped[str | None] = mapped_column(sa.String(3))
    fetched_at: Mapped[datetime] = mapped_column(UtcDateTime)


class SecurityIsin(Base):
    """The ISIN that the user entered for a security known by its WKN.

    It belongs to the security, not to an account or an import.
    """

    __tablename__ = "security_isins"

    symbol: Mapped[str] = mapped_column(sa.String(20), primary_key=True)
    isin: Mapped[str] = mapped_column(sa.String(12))


class Setting(Base):
    """A setting of the user, such as the lead time of contract deadlines."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(
        sa.String(MAX_SETTING_KEY_LENGTH), primary_key=True
    )
    value: Mapped[str] = mapped_column(sa.Text)


# Rows that move assets between accounts or into securities. They are neither
# income nor expense, like transfers between own accounts.
ASSET_MOVEMENTS = (
    SecurityKind.BUY,
    SecurityKind.SELL,
    SecurityKind.SAVINGS_PLAN,
    SecurityKind.DEPOSIT,
    SecurityKind.WITHDRAWAL,
    SecurityKind.TRANSFER_IN,
    SecurityKind.TRANSFER_OUT,
)


def is_asset_movement(
    transaction: type[Transaction] = Transaction,
) -> sa.ColumnElement[bool]:
    """Whether a row is a trade, a transfer, a deposit, or a withdrawal.

    NULL (an ordinary transaction) is not one; `NOT IN` would turn into NULL.
    """
    return sa.and_(transaction.kind.is_not(None), transaction.kind.in_(ASSET_MOVEMENTS))


def current_transactions() -> sa.ColumnElement[bool]:
    """The condition for transactions that exist for the user.

    A pending one lasts until the next import of its account. It stays stored, so
    that undoing that import brings it back.
    """
    batch = sa.orm.aliased(ImportBatch)
    latest = (
        sa.select(sa.func.max(batch.id))
        .where(batch.account_id == Transaction.account_id)
        .correlate(Transaction)
        .scalar_subquery()
    )
    return sa.or_(
        Transaction.status == TransactionStatus.BOOKED,
        Transaction.import_batch_id == latest,
    )
