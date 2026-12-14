"""CSV exports, read as a profile describes them.

Nothing is guessed: a value that does not fit the profile fails the whole file,
with the line on which its row starts and the number of its column.
"""

import codecs
import csv
import io
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

from finance_overview.config import ImportLimits
from finance_overview.money import (
    CURRENCY_EXPONENTS,
    InvalidAmount,
    InvalidCurrency,
    Money,
    parse_amount,
)
from finance_overview.parsers.csv_profile import (
    CsvProfile,
    IndicatorAmount,
    SignedAmount,
    SplitAmount,
)
from finance_overview.statements import (
    Location,
    ParsedTransaction,
    ParseResult,
    Problem,
    Statement,
    StatementFileError,
    TransactionStatus,
)

# How far into a file the header may be, after a preamble.
HEADER_SEARCH_ROWS = 100
# How many rows are shown to set up a profile.
SAMPLE_ROWS = 30
DELIMITERS = (";", ",", "\t", "|")
UTF16_MARKS = (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
SINGLE_BYTE = ("windows-1252", "iso-8859-15")
# Control characters other than tab and line breaks never belong into text.
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
IBAN = re.compile(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}")
# What banks write when there is no reference.
NO_END_TO_END_REFERENCE = "NOTPROVIDED"
NO_BANK_REFERENCE = "NONREF"

DATE_PATTERNS = {
    "DD.MM.YYYY": r"(?P<d>[0-9]{1,2})\.(?P<m>[0-9]{1,2})\.(?P<y>[0-9]{4})",
    "DD.MM.YY": r"(?P<d>[0-9]{1,2})\.(?P<m>[0-9]{1,2})\.(?P<y>[0-9]{2})",
    "YYYY-MM-DD": r"(?P<y>[0-9]{4})-(?P<m>[0-9]{2})-(?P<d>[0-9]{2})",
    # With slashes the order is a convention, so both parts need two digits.
    "DD/MM/YYYY": r"(?P<d>[0-9]{2})/(?P<m>[0-9]{2})/(?P<y>[0-9]{4})",
    "MM/DD/YYYY": r"(?P<m>[0-9]{2})/(?P<d>[0-9]{2})/(?P<y>[0-9]{4})",
}
# Two-digit years belong to this century: bank exports hold nothing older.
CENTURY = 2000
GROUPING = {",": ".", ".": ","}


def _amount_pattern(decimal: str) -> re.Pattern[str]:
    point, group = re.escape(decimal), re.escape(GROUPING[decimal])
    return re.compile(
        r"(?P<lead>[+-])?"
        rf"(?P<whole>[0-9]{{1,3}}(?:{group}[0-9]{{3}})+|[0-9]+)"
        rf"(?:{point}(?P<fraction>[0-9]+))?"
        r"(?P<trail>[+-])?"
    )


AMOUNT_PATTERNS = {decimal: _amount_pattern(decimal) for decimal in GROUPING}


@dataclass(frozen=True)
class Row:
    # The line on which the row starts, counted from one.
    line: int
    fields: tuple[str, ...]

    @property
    def blank(self) -> bool:
        return not any(field.strip() for field in self.fields)


@dataclass(frozen=True)
class Sample:
    """The start of a file, to set up a profile."""

    encoding: str
    delimiter: str
    rows: tuple[Row, ...]


def parse_csv(
    data: bytes, profile: CsvProfile, limits: ImportLimits | None = None
) -> ParseResult:
    """Read every row after the header, or fail as a whole."""
    limits = limits or ImportLimits()
    encoding, delimiter = _text_settings(profile)
    text = decode_text(data, encoding, limits)
    return parse_rows(read_rows(text, delimiter, limits), profile)


def parse_rows(rows: Iterator[Row], profile: CsvProfile) -> ParseResult:
    """Read the rows of any table: the lines of a CSV file or of a sheet."""
    header = find_header(rows, profile)
    reader = _RowReader(profile, _column_numbers(profile, header))

    # By the IBAN of the account; one report without it if no column names it.
    reports: dict[str | None, list[ParsedTransaction]] = {}
    position = 0
    for row in rows:
        if row.blank and profile.ends_at_blank_row:
            break
        if row.blank:
            continue
        if is_header(row, profile):
            raise error_at(Problem.AMBIGUOUS_HEADER, row.line)
        if len(row.fields) != len(profile.header):
            raise error_at(Problem.COLUMN_COUNT, row.line)
        iban, transaction = reader.read(row, position)
        reports.setdefault(iban, []).append(transaction)
        position += 1

    statements = tuple(
        Statement(
            account_iban=iban,
            opening_balance=None,
            closing_balance=None,
            transactions=tuple(transactions),
        )
        for iban, transactions in (reports or {None: []}).items()
    )
    return ParseResult(statements)


def _text_settings(profile: CsvProfile) -> tuple[str, str]:
    if profile.encoding is None or profile.delimiter is None:
        raise ValueError("The profile describes a spreadsheet")
    return profile.encoding, profile.delimiter


def header_matches(
    data: bytes, profile: CsvProfile, limits: ImportLimits | None = None
) -> bool:
    """Whether the file has the header of the profile.

    Only the header counts, so that a broken row is reported as such instead of
    making the file look unknown.
    """
    limits = limits or ImportLimits()
    if len(data) > limits.max_file_bytes:
        return False
    encoding, delimiter = _text_settings(profile)
    text = data.decode(_codec(encoding), errors="replace")
    try:
        find_header(read_rows(text, delimiter, limits), profile)
    except StatementFileError:
        return False
    return True


def sample(
    data: bytes,
    encoding: str | None = None,
    delimiter: str | None = None,
    limits: ImportLimits | None = None,
) -> Sample:
    """The first rows, with a suggestion for whatever is not given."""
    limits = limits or ImportLimits()
    encoding = encoding or suggest_encoding(data)
    text = decode_text(data, encoding, limits)
    delimiter = delimiter or suggest_delimiter(text)
    rows: list[Row] = []
    for row in read_rows(text, delimiter, limits):
        rows.append(row)
        if len(rows) == SAMPLE_ROWS:
            break
    return Sample(encoding, delimiter, tuple(rows))


def suggest_encoding(data: bytes) -> str:
    """A starting point for the user, who sees the resulting text."""
    if data.startswith(UTF16_MARKS):
        return "utf-16"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return "windows-1252"
    return "utf-8"


def suggest_delimiter(text: str) -> str:
    """The delimiter that splits the most of the first rows alike."""

    def score(delimiter: str) -> int:
        widths: dict[int, int] = {}
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
        try:
            for number, fields in enumerate(reader):
                if number == SAMPLE_ROWS:
                    break
                if len(fields) > 1:
                    widths[len(fields)] = widths.get(len(fields), 0) + 1
        except csv.Error:
            pass
        return max((width * count for width, count in widths.items()), default=0)

    return max(DELIMITERS, key=score)


def _codec(encoding: str) -> str:
    # Removes the byte order mark that many exports start with.
    return "utf-8-sig" if encoding == "utf-8" else encoding


def decode_text(data: bytes, encoding: str, limits: ImportLimits) -> str:
    if len(data) > limits.max_file_bytes:
        raise StatementFileError(Problem.FILE_TOO_LARGE)
    marked = data.startswith((codecs.BOM_UTF8, *UTF16_MARKS))
    if encoding == "utf-16" and not data.startswith(UTF16_MARKS):
        raise error_at(Problem.INVALID_ENCODING, 1)
    # A single-byte encoding reads almost anything, also UTF-8 as wrong text.
    if encoding in SINGLE_BYTE and (marked or _is_utf8_beyond_ascii(data)):
        raise StatementFileError(Problem.INVALID_ENCODING)
    try:
        text = data.decode(_codec(encoding))
    except UnicodeDecodeError as error:
        before = data[: error.start].decode(_codec(encoding), errors="replace")
        raise error_at(Problem.INVALID_ENCODING, _line_after(before)) from None
    control = CONTROL.search(text)
    if control:
        line = _line_after(text[: control.start()])
        raise error_at(Problem.INVALID_ENCODING, line)
    if not text.strip():
        raise StatementFileError(Problem.EMPTY_FILE)
    return text


def _is_utf8_beyond_ascii(data: bytes) -> bool:
    if data.isascii():
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _line_after(text: str) -> int:
    """The number of the line on which the text ends."""
    return text.count("\n") + text.count("\r") - text.count("\r\n") + 1


def read_rows(text: str, delimiter: str, limits: ImportLimits) -> Iterator[Row]:
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    count = 0
    while True:
        line = reader.line_num + 1
        try:
            fields = next(reader)
        except StopIteration:
            return
        except csv.Error:
            raise error_at(Problem.INVALID_CSV, line) from None
        count += 1
        if count > limits.max_csv_rows or len(fields) > limits.max_csv_columns:
            raise error_at(Problem.TOO_COMPLEX, line)
        yield Row(line, tuple(fields))


def is_header(row: Row, profile: CsvProfile) -> bool:
    return tuple(field.strip() for field in row.fields) == profile.header


def find_header(rows: Iterator[Row], profile: CsvProfile) -> Row:
    """Consume the rows up to and including the header."""
    for number, row in enumerate(rows, start=1):
        if is_header(row, profile):
            return row
        if number == HEADER_SEARCH_ROWS:
            break
    raise StatementFileError(Problem.HEADER_NOT_FOUND)


def _column_numbers(profile: CsvProfile, header: Row) -> dict[str, int]:
    """Where the used columns are, counted from zero."""
    numbers: dict[str, int] = {}
    used = set(profile.used_columns())
    for number, name in enumerate(profile.header):
        if name not in used:
            continue
        if name in numbers:
            raise error_at(Problem.AMBIGUOUS_HEADER, header.line, number + 1)
        numbers[name] = number
    return numbers


def error_at(
    problem: Problem, line: int, column: int | None = None
) -> StatementFileError:
    return StatementFileError(problem, Location(line=line, column=column))


class _RowReader:
    def __init__(self, profile: CsvProfile, numbers: dict[str, int]) -> None:
        self.profile = profile
        self.numbers = numbers
        status = profile.status
        self._status_in_booking_date = (
            status is not None and status.column == profile.columns.booking_date
        )

    def read(self, row: Row, position: int) -> tuple[str | None, ParsedTransaction]:
        columns = self.profile.columns
        status = self._status(row)
        # Such exports write placeholders instead of the dates of pending rows.
        marked_pending = (
            status is TransactionStatus.PENDING and self._status_in_booking_date
        )
        booking_date = None if marked_pending else self._date(row, columns.booking_date)
        value_date = (
            self._date_if_any(row, columns.value_date)
            if marked_pending
            else self._date(row, columns.value_date)
        )
        if booking_date is None and status is TransactionStatus.BOOKED:
            raise self._refuse(Problem.MISSING_ELEMENT, row, columns.booking_date)
        purpose = [self._text(row, name) for name in columns.purpose]
        end_to_end = self._text(row, columns.end_to_end_reference)
        bank = self._text(row, columns.bank_reference)
        transaction = ParsedTransaction(
            position=position,
            status=status,
            amount=self._amount(row),
            reversal=False,
            booking_date=booking_date,
            value_date=value_date,
            counterparty_name=self._text(row, columns.counterparty_name),
            # Some exports put account numbers or placeholders here.
            counterparty_iban=_iban(self._text(row, columns.counterparty_iban)),
            purpose="\n".join(line for line in purpose if line) or None,
            end_to_end_reference=(
                None if end_to_end == NO_END_TO_END_REFERENCE else end_to_end
            ),
            mandate_reference=self._text(row, columns.mandate_reference),
            creditor_id=self._text(row, columns.creditor_id),
            bank_reference=None if bank == NO_BANK_REFERENCE else bank,
            purchase_date=self._date(row, columns.purchase_date),
            original_amount=self._original_amount(row),
        )
        return self._account(row), transaction

    def _text(self, row: Row, column: str | None) -> str | None:
        if column is None:
            return None
        value = row.fields[self.numbers[column]]
        return value.replace("\r\n", "\n").replace("\r", "\n").strip() or None

    def _required(self, row: Row, column: str) -> str:
        value = self._text(row, column)
        if value is None:
            raise self._refuse(Problem.MISSING_ELEMENT, row, column)
        return value

    def _refuse(self, problem: Problem, row: Row, column: str) -> StatementFileError:
        return error_at(problem, row.line, self.numbers[column] + 1)

    def _account(self, row: Row) -> str | None:
        column = self.profile.columns.account_iban
        if column is None:
            return None
        iban = _iban(self._required(row, column))
        if iban is None:
            raise self._refuse(Problem.INVALID_VALUE, row, column)
        return iban

    def _status(self, row: Row) -> TransactionStatus:
        status = self.profile.status
        if status is None:
            return TransactionStatus.BOOKED
        value = (self._text(row, status.column) or "").casefold()
        if value == status.pending.casefold():
            return TransactionStatus.PENDING
        # Any other value is a booking date, which is checked as such.
        if status.booked is None or value == status.booked.casefold():
            return TransactionStatus.BOOKED
        raise self._refuse(Problem.UNSUPPORTED_STATUS, row, status.column)

    def _date(self, row: Row, column: str | None) -> date | None:
        value = self._text(row, column)
        if column is None or value is None:
            return None
        found = re.fullmatch(DATE_PATTERNS[self.profile.date_format], value)
        if found is None:
            raise self._refuse(Problem.INVALID_DATE, row, column)
        year = int(found["y"])
        if len(found["y"]) == 2:
            year += CENTURY
        try:
            return date(year, int(found["m"]), int(found["d"]))
        except ValueError:
            raise self._refuse(Problem.INVALID_DATE, row, column) from None

    def _date_if_any(self, row: Row, column: str | None) -> date | None:
        """A date if the cell is written like one, else none, such as for "--"."""
        value = self._text(row, column)
        if value is None:
            return None
        if re.fullmatch(DATE_PATTERNS[self.profile.date_format], value) is None:
            return None
        return self._date(row, column)

    def _currency(self, row: Row) -> str:
        currency = self.profile.currency
        if currency.column is None:
            return str(currency.code)
        value = self._required(row, currency.column)
        if value not in CURRENCY_EXPONENTS:
            raise self._refuse(Problem.INVALID_VALUE, row, currency.column)
        return value

    def _amount(self, row: Row) -> Money:
        currency = self._currency(row)
        match self.profile.amount:
            case SignedAmount() as rule:
                money, _ = self._number(row, rule.column, currency)
                if rule.positive_is_outgoing:
                    return Money(-money.amount_minor, currency)
                return money
            case IndicatorAmount() as rule:
                value = self._required(row, rule.indicator).casefold()
                signs = {rule.outgoing.casefold(): "-", rule.incoming.casefold(): "+"}
                if value not in signs:
                    raise self._refuse(Problem.INVALID_VALUE, row, rule.indicator)
                return self._directed(row, rule.column, currency, signs[value])
            case SplitAmount() as rule:
                debit = self._text(row, rule.debit)
                credit = self._text(row, rule.credit)
                if debit is None and credit is None:
                    raise self._refuse(Problem.MISSING_ELEMENT, row, rule.debit)
                if debit is not None and credit is not None:
                    raise self._refuse(Problem.AMBIGUOUS_AMOUNT, row, rule.credit)
                if debit is not None:
                    return self._directed(row, rule.debit, currency, "-")
                return self._directed(row, rule.credit, currency, "+")

    def _original_amount(self, row: Row) -> Money | None:
        """The amount of the purchase in its own currency, if the row has one."""
        columns = self.profile.columns
        if columns.original_amount is None or columns.original_currency is None:
            return None
        amount = self._text(row, columns.original_amount)
        currency = self._text(row, columns.original_currency)
        if amount is None and currency is None:
            return None
        if currency not in CURRENCY_EXPONENTS:
            raise self._refuse(Problem.INVALID_VALUE, row, columns.original_currency)
        money, _ = self._number(row, columns.original_amount, currency)
        rule = self.profile.amount
        if isinstance(rule, SignedAmount) and rule.positive_is_outgoing:
            return Money(-money.amount_minor, currency)
        return money

    def _directed(self, row: Row, column: str, currency: str, sign: str) -> Money:
        """An amount whose direction is known; a sign of its own must agree."""
        money, written = self._number(row, column, currency)
        if written is not None and written != sign:
            raise self._refuse(Problem.AMBIGUOUS_AMOUNT, row, column)
        minor = abs(money.amount_minor)
        return Money(-minor if sign == "-" else minor, currency)

    def _number(self, row: Row, column: str, currency: str) -> tuple[Money, str | None]:
        """The amount of a cell, and the sign that is written there."""
        value = self._required(row, column)
        separator = self.profile.decimal_separator
        found = AMOUNT_PATTERNS[separator].fullmatch(value)
        if found is None or (found["lead"] and found["trail"]):
            raise self._refuse(Problem.INVALID_AMOUNT, row, column)
        fraction = found["fraction"] or ""
        # "1.200" is twelve hundred in one notation and 1.2 in the other.
        if len(fraction) > max(CURRENCY_EXPONENTS[currency], 2):
            raise self._refuse(Problem.INVALID_AMOUNT, row, column)
        sign = found["lead"] or found["trail"]
        plain = found["whole"].replace(GROUPING[separator], "")
        if fraction:
            plain += "." + fraction
        if sign == "-":
            plain = "-" + plain
        try:
            return parse_amount(plain, currency), sign
        except (InvalidAmount, InvalidCurrency):
            raise self._refuse(Problem.INVALID_AMOUNT, row, column) from None


def _iban(text: str | None) -> str | None:
    """The IBAN in its plain form, or None if the text is none."""
    plain = "".join((text or "").split()).upper()
    return plain if IBAN.fullmatch(plain) else None
