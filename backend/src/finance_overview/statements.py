"""What a parser returns, independent of the file format.

Parsers are pure: bytes in, these records or a `StatementFileError` out. Details
that a file does not state are `None`.
"""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from enum import StrEnum

from finance_overview.money import Money


class TransactionStatus(StrEnum):
    BOOKED = "booked"
    # Announced by the bank, not final. Never counts towards totals.
    PENDING = "pending"


class SecurityKind(StrEnum):
    """What a row of a securities account is, if it is not an ordinary payment."""

    BUY = "buy"
    SELL = "sell"
    SAVINGS_PLAN = "savings_plan"
    DIVIDEND = "dividend"
    INTEREST = "interest"
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    FEE = "fee"
    TAX = "tax"
    # Securities that arrive or leave without money, such as from another bank.
    TRANSFER_IN = "transfer_in"
    TRANSFER_OUT = "transfer_out"


TRADES = frozenset({SecurityKind.BUY, SecurityKind.SELL, SecurityKind.SAVINGS_PLAN})
SECURITY_TRANSFERS = frozenset({SecurityKind.TRANSFER_IN, SecurityKind.TRANSFER_OUT})
# The rows that have a quantity and so change a holding.
HOLDING_CHANGES = TRADES | SECURITY_TRANSFERS


@dataclass(frozen=True, kw_only=True)
class ParsedTransaction:
    # Counted from zero over everything in the parsed input.
    position: int
    status: TransactionStatus
    # Negative amounts leave the account.
    amount: Money
    # Whether the bank marks this as undoing an earlier transaction. The sign of
    # the amount already takes that into account.
    reversal: bool
    # Only pending transactions may lack it.
    booking_date: date | None
    value_date: date | None = None
    counterparty_name: str | None = None
    counterparty_iban: str | None = None
    # Several lines are separated by "\n".
    purpose: str | None = None
    end_to_end_reference: str | None = None
    mandate_reference: str | None = None
    creditor_id: str | None = None
    bank_reference: str | None = None
    # Credit cards: the day of the purchase, which can precede the booking, and
    # the amount in the currency in which the purchase was made.
    purchase_date: date | None = None
    original_amount: Money | None = None
    # Securities accounts only. The quantity is signed: what the holding gains
    # or loses. Quantity and price are exact decimals, never floats.
    kind: SecurityKind | None = None
    symbol: str | None = None
    security_name: str | None = None
    quantity: Decimal | None = None
    price: Decimal | None = None


@dataclass(frozen=True)
class Balance:
    amount: Money
    date: date


@dataclass(frozen=True)
class Period:
    """Calendar days, both included."""

    start: date
    end: date


@dataclass(frozen=True, kw_only=True)
class Statement:
    """One report about one account."""

    account_iban: str | None
    opening_balance: Balance | None
    closing_balance: Balance | None
    transactions: tuple[ParsedTransaction, ...]
    # The days that the report is about, if it says so.
    period: Period | None = None


@dataclass(frozen=True, kw_only=True)
class Location:
    """Where in the input something is. It never quotes the content."""

    # Number of the file within an archive, counted from one.
    file: int | None = None
    line: int | None = None
    column: int | None = None
    # Number of the entry within its file, counted from one.
    entry: int | None = None
    # Path of element names that the parser knows, never taken from the input.
    element: str | None = None

    def __str__(self) -> str:
        named = (
            ("file", self.file),
            ("line", self.line),
            ("column", self.column),
            ("entry", self.entry),
            ("element", self.element),
        )
        return ", ".join(f"{name} {value}" for name, value in named if value)


class NoticeCode(StrEnum):
    # The details of a batch do not add up to its amount, or some are missing.
    BATCH_NOT_SPLIT = "batch_not_split"


@dataclass(frozen=True)
class Notice:
    """Something the user should know about a transaction that was read."""

    code: NoticeCode
    position: int
    location: Location


@dataclass(frozen=True)
class ParseResult:
    statements: tuple[Statement, ...]
    notices: tuple[Notice, ...] = ()


class Problem(StrEnum):
    NOT_WELL_FORMED = "not_well_formed"
    DTD_NOT_ALLOWED = "dtd_not_allowed"
    UNSUPPORTED_FORMAT = "unsupported_format"
    MISSING_ELEMENT = "missing_element"
    DUPLICATE_ELEMENT = "duplicate_element"
    UNEXPECTED_ELEMENT = "unexpected_element"
    INVALID_VALUE = "invalid_value"
    UNSUPPORTED_STATUS = "unsupported_status"
    FILE_TOO_LARGE = "file_too_large"
    TOO_COMPLEX = "too_complex"
    DAMAGED_ARCHIVE = "damaged_archive"
    UNSUPPORTED_ARCHIVE = "unsupported_archive"
    ENCRYPTED_ARCHIVE = "encrypted_archive"
    EMPTY_ARCHIVE = "empty_archive"
    ARCHIVE_TOO_LARGE = "archive_too_large"
    TOO_MANY_FILES = "too_many_files"
    # The following ones concern CSV files.
    EMPTY_FILE = "empty_file"
    INVALID_ENCODING = "invalid_encoding"
    INVALID_CSV = "invalid_csv"
    HEADER_NOT_FOUND = "header_not_found"
    AMBIGUOUS_HEADER = "ambiguous_header"
    COLUMN_COUNT = "column_count"
    INVALID_DATE = "invalid_date"
    INVALID_AMOUNT = "invalid_amount"
    AMBIGUOUS_AMOUNT = "ambiguous_amount"
    # A securities export holds a type of transaction that the profile lacks.
    UNKNOWN_TRANSACTION_TYPE = "unknown_transaction_type"
    # The following ones concern spreadsheets.
    INVALID_SPREADSHEET = "invalid_spreadsheet"
    SHEET_NOT_FOUND = "sheet_not_found"


# The message holds the problem and the location only: a file is private data,
# including the names of the files in an archive.
class StatementFileError(Exception):
    def __init__(self, problem: Problem, location: Location | None = None) -> None:
        self.problem = problem
        self.location = location or Location()
        where = str(self.location)
        super().__init__(f"{problem} ({where})" if where else str(problem))

    def within(
        self, *, file: int | None = None, entry: int | None = None
    ) -> "StatementFileError":
        """The same error, located more precisely."""
        added = {"file": file, "entry": entry}
        location = replace(
            self.location, **{k: v for k, v in added.items() if v is not None}
        )
        return StatementFileError(self.problem, location)
