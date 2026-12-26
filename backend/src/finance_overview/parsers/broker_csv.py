"""CSV exports of brokers, read with profiles that ship with the app.

A broker's export is fixed, so its profile is code: the header, the types of
transactions, and what its columns mean. Everything else follows the rules of
the other CSV profiles: nothing is guessed, and a value that does not fit fails
the whole file with the line and the number of its column.

A row of Trade Republic becomes up to three transactions: the trade or payment
itself, its fees, and its taxes. Fees and taxes are separate cash flows, so that
they count as expenses while buying and selling do not. A row of comdirect is
one trade, or a transfer of securities if no money moved.
"""

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from finance_overview.config import ImportLimits
from finance_overview.money import (
    CURRENCY_EXPONENTS,
    InvalidAmount,
    Money,
    parse_amount,
)
from finance_overview.parsers.csv_statement import (
    AMOUNT_PATTERNS,
    DATE_PATTERNS,
    HEADER_SEARCH_ROWS,
    Row,
    decode_text,
    error_at,
    read_rows,
)
from finance_overview.statements import (
    TRADES,
    ParsedTransaction,
    ParseResult,
    Problem,
    SecurityKind,
    Statement,
    StatementFileError,
    TransactionStatus,
)

# An ISIN, or a ticker such as the one of a cryptocurrency.
SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9._-]{0,19}")
IBAN = re.compile(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}")
# Exports pad with zeros, so more places than any share has are accepted.
DECIMAL = re.compile(r"[0-9]{1,20}(\.[0-9]{1,20})?")
# Exports write the shares of a sale with a minus sign.
SIGNED_DECIMAL = re.compile(r"[+-]?[0-9]{1,20}(\.[0-9]{1,20})?")
# Prices of securities have more decimal places than money.
PRICE = re.compile(r"[0-9]{1,20}(\.[0-9]{1,20})?")
# A number that is a thousand times larger if its point groups digits.
MAYBE_GROUPED = re.compile(r"[+-]?[1-9][0-9]{0,2}(\.[0-9]{3})+")
# How far off a quantity must be to show that its point does group digits. Fees
# and exchange rates move the amount by less.
GROUPING_FACTOR = 100
# The direction of the cash that a kind of row normally moves.
INCOMING = frozenset(
    {
        SecurityKind.SELL,
        SecurityKind.DIVIDEND,
        SecurityKind.INTEREST,
        SecurityKind.DEPOSIT,
    }
)


COSTS = frozenset({SecurityKind.FEE, SecurityKind.TAX})


@dataclass(frozen=True)
class BrokerProfile:
    """What one broker's export looks like."""

    # Stored as the format of the import.
    key: str
    name: str
    header: tuple[str, ...]
    # The values of the type column, in capitals, and what they mean. Empty if
    # the export has no such column.
    types: Mapping[str, SecurityKind] = field(default_factory=dict)
    encoding: str = "utf-8"
    delimiter: str = ","
    date_format: str = "YYYY-MM-DD"
    # What the first cell of the file has to say, for a table that other exports
    # of the bank contain as well.
    title: str | None = None
    # The cash of the trades moves on another account, which the user imports.
    cash_elsewhere: bool = False


TRADE_REPUBLIC = BrokerProfile(
    key="trade_republic",
    name="Trade Republic",
    header=(
        "datetime",
        "date",
        "account_type",
        "category",
        "type",
        "asset_class",
        "name",
        "symbol",
        "shares",
        "price",
        "amount",
        "fee",
        "tax",
        "currency",
        "original_amount",
        "original_currency",
        "fx_rate",
        "description",
        "transaction_id",
        "counterparty_name",
        "counterparty_iban",
        "payment_reference",
        "mcc_code",
    ),
    types={
        "BUY": SecurityKind.BUY,
        "SELL": SecurityKind.SELL,
        "SAVINGS_PLAN_EXECUTED": SecurityKind.SAVINGS_PLAN,
        "DIVIDEND": SecurityKind.DIVIDEND,
        "DISTRIBUTION": SecurityKind.DIVIDEND,
        "INTEREST_PAYMENT": SecurityKind.INTEREST,
        "CUSTOMER_INBOUND": SecurityKind.DEPOSIT,
        "CUSTOMER_INPAYMENT": SecurityKind.DEPOSIT,
        "TRANSFER_INBOUND": SecurityKind.DEPOSIT,
        "TRANSFER_INSTANT_INBOUND": SecurityKind.DEPOSIT,
        "CUSTOMER_OUTBOUND": SecurityKind.WITHDRAWAL,
        "CUSTOMER_OUTBOUND_REQUEST": SecurityKind.WITHDRAWAL,
        "TRANSFER_OUTBOUND": SecurityKind.WITHDRAWAL,
        "TRANSFER_INSTANT_OUTBOUND": SecurityKind.WITHDRAWAL,
        # Taxes that the broker refunds by offsetting losses.
        "TAX_OPTIMIZATION": SecurityKind.TAX,
    },
)

COMDIRECT = BrokerProfile(
    key="comdirect_depot",
    name="comdirect",
    header=(
        "Buchungstag",
        "Geschäftstag",
        "Stück / Nom.",
        "Bezeichnung",
        "WKN",
        "Währung",
        "Ausführungskurs",
        "Umsatz in EUR",
        "",
    ),
    encoding="windows-1252",
    delimiter=";",
    date_format="DD.MM.YYYY",
    title="Umsätze Depot",
    cash_elsewhere=True,
)

BROKER_PROFILES = (TRADE_REPUBLIC, COMDIRECT)


def parse_broker_csv(
    data: bytes, profile: BrokerProfile, limits: ImportLimits | None = None
) -> ParseResult:
    """Read every row after the header, or fail as a whole."""
    limits = limits or ImportLimits()
    text = decode_text(data, profile.encoding, limits)
    rows = read_rows(text, profile.delimiter, limits)
    header = _find_header(rows, profile)
    numbers = {name: number for number, name in enumerate(header.fields)}
    reader = READERS[profile.key](profile, numbers)
    transactions: list[ParsedTransaction] = []
    for row in rows:
        if row.blank:
            continue
        if _is_header(row, profile):
            raise error_at(Problem.AMBIGUOUS_HEADER, row.line)
        if len(row.fields) != len(profile.header):
            raise error_at(Problem.COLUMN_COUNT, row.line)
        transactions.extend(reader.read(row, len(transactions)))
    statement = Statement(
        account_iban=None,
        opening_balance=None,
        closing_balance=None,
        transactions=tuple(transactions),
    )
    return ParseResult((statement,))


def header_matches(
    data: bytes, profile: BrokerProfile, limits: ImportLimits | None = None
) -> bool:
    """Whether the file has the header of the profile; only that counts."""
    limits = limits or ImportLimits()
    if len(data) > limits.max_file_bytes:
        return False
    encoding = "utf-8-sig" if profile.encoding == "utf-8" else profile.encoding
    text = data.decode(encoding, errors="replace")
    try:
        _find_header(read_rows(text, profile.delimiter, limits), profile)
    except StatementFileError:
        return False
    return True


def _is_header(row: Row, profile: BrokerProfile) -> bool:
    return tuple(field.strip() for field in row.fields) == profile.header


def _find_header(rows: Iterator[Row], profile: BrokerProfile) -> Row:
    title = profile.title
    for number, row in enumerate(rows, start=1):
        if title is not None and not row.blank:
            if row.fields[0].strip() != title:
                break
            title = None
        if _is_header(row, profile):
            return Row(row.line, profile.header)
        if number == HEADER_SEARCH_ROWS:
            break
    raise StatementFileError(Problem.HEADER_NOT_FOUND)


class _Cells:
    """The cells of a row, checked the way every broker needs it."""

    def __init__(self, profile: BrokerProfile, numbers: dict[str, int]) -> None:
        self.profile = profile
        self.numbers = numbers

    def _text(self, row: Row, column: str) -> str | None:
        value = row.fields[self.numbers[column]]
        return value.replace("\r\n", "\n").replace("\r", "\n").strip() or None

    def _required(self, row: Row, column: str) -> str:
        value = self._text(row, column)
        if value is None:
            raise self._refuse(Problem.MISSING_ELEMENT, row, column)
        return value

    def _refuse(self, problem: Problem, row: Row, column: str) -> StatementFileError:
        return error_at(problem, row.line, self.numbers[column] + 1)

    def _currency(self, row: Row, column: str) -> str:
        value = self._required(row, column)
        if value not in CURRENCY_EXPONENTS:
            raise self._refuse(Problem.INVALID_VALUE, row, column)
        return value

    def _date(self, row: Row, column: str) -> date:
        pattern = DATE_PATTERNS[self.profile.date_format]
        found = re.fullmatch(pattern, self._required(row, column))
        if found is None:
            raise self._refuse(Problem.INVALID_DATE, row, column)
        try:
            return date(int(found["y"]), int(found["m"]), int(found["d"]))
        except ValueError:
            raise self._refuse(Problem.INVALID_DATE, row, column) from None

    def _symbol(self, row: Row, column: str, *, required: bool) -> str | None:
        value = self._required(row, column) if required else self._text(row, column)
        if value is not None and not SYMBOL.fullmatch(value):
            raise self._refuse(Problem.INVALID_VALUE, row, column)
        return value

    def _decimal(
        self, row: Row, column: str, pattern: re.Pattern[str], *, required: bool
    ) -> Decimal | None:
        value = self._required(row, column) if required else self._text(row, column)
        if value is None:
            return None
        if not pattern.fullmatch(value):
            raise self._refuse(Problem.INVALID_VALUE, row, column)
        try:
            return Decimal(value)
        except InvalidOperation:  # pragma: no cover - the pattern prevents it
            raise self._refuse(Problem.INVALID_VALUE, row, column) from None


class _TradeRepublicReader(_Cells):
    def read(self, row: Row, position: int) -> list[ParsedTransaction]:
        kind = self._kind(row)
        currency = self._currency(row, "currency")
        amount = self._amount(row, "amount", currency)
        if amount.amount_minor == 0 and kind in TRADES:
            raise self._refuse(Problem.AMBIGUOUS_AMOUNT, row, "amount")
        booking_date = self._date(row, "date")
        reference = self._text(row, "transaction_id")
        name = self._text(row, "name")
        symbol = self._symbol(row, "symbol", required=kind in TRADES)
        # A refunded tax or fee is no reversal: costs have no fixed direction.
        reversal = kind not in COSTS and (amount.amount_minor > 0) != (kind in INCOMING)
        purpose = [self._text(row, "description"), self._text(row, "payment_reference")]
        shared = {
            "status": TransactionStatus.BOOKED,
            "booking_date": booking_date,
            "counterparty_name": self._text(row, "counterparty_name") or name,
            "counterparty_iban": _iban(self._text(row, "counterparty_iban")),
            "purpose": "\n".join(line for line in purpose if line) or None,
            "symbol": symbol,
            "security_name": name,
        }
        parts = [
            ParsedTransaction(
                position=position,
                amount=amount,
                reversal=reversal,
                bank_reference=reference,
                kind=kind,
                quantity=self._quantity(row, kind, amount),
                price=self._price(row) if kind in TRADES else None,
                **shared,
            )
        ]
        for column, cost_kind in (("fee", SecurityKind.FEE), ("tax", SecurityKind.TAX)):
            cost = self._optional_amount(row, column, currency)
            if cost is None or cost.amount_minor == 0:
                continue
            parts.append(
                ParsedTransaction(
                    position=position + len(parts),
                    amount=cost,
                    reversal=False,
                    # Without a reference of its own, a part would be taken for
                    # the transaction that it belongs to.
                    bank_reference=reference and f"{reference}:{column}",
                    kind=cost_kind,
                    **shared,
                )
            )
        return parts

    def _kind(self, row: Row) -> SecurityKind:
        value = self._required(row, "type")
        kind = self.profile.types.get(value.upper())
        if kind is None:
            raise self._refuse(Problem.UNKNOWN_TRANSACTION_TYPE, row, "type")
        return kind

    def _amount(self, row: Row, column: str, currency: str) -> Money:
        try:
            return parse_amount(self._required(row, column), currency)
        except InvalidAmount:
            raise self._refuse(Problem.INVALID_AMOUNT, row, column) from None

    def _optional_amount(self, row: Row, column: str, currency: str) -> Money | None:
        if self._text(row, column) is None:
            return None
        return self._amount(row, column, currency)

    def _quantity(self, row: Row, kind: SecurityKind, amount: Money) -> Decimal | None:
        """What the holding gains (cash left) or loses (cash came in)."""
        if kind not in TRADES:
            return None
        written = self._decimal(row, "shares", SIGNED_DECIMAL, required=True)
        # The direction comes from the cash, not from the sign in the file.
        shares = abs(written) if written is not None else None
        if shares is None or shares == 0:
            raise self._refuse(Problem.INVALID_VALUE, row, "shares")
        return shares if amount.amount_minor < 0 else -shares

    def _price(self, row: Row) -> Decimal | None:
        return self._decimal(row, "price", PRICE, required=False)


class _ComdirectReader(_Cells):
    """Trades and transfers, without a type, a reference, or fees of their own."""

    def read(self, row: Row, position: int) -> list[ParsedTransaction]:
        # Checked, but not kept: the booking date counts.
        self._date(row, "Geschäftstag")
        name = self._required(row, "Bezeichnung")
        price = self._german_price(row)
        amount_minor = self._amount_minor(row)
        quantity = self._quantity(row, price, amount_minor)
        arrives = quantity > 0
        if amount_minor == 0:
            # Nothing was paid: the securities come from or go to another place.
            kind = SecurityKind.TRANSFER_IN if arrives else SecurityKind.TRANSFER_OUT
        else:
            kind = SecurityKind.BUY if arrives else SecurityKind.SELL
        # The price is in the currency of the exchange, the amount in euros.
        in_euros = self._currency(row, "Währung") == "EUR"
        return [
            ParsedTransaction(
                position=position,
                status=TransactionStatus.BOOKED,
                amount=Money(-amount_minor if arrives else amount_minor, "EUR"),
                reversal=False,
                booking_date=self._date(row, "Buchungstag"),
                counterparty_name=name,
                kind=kind,
                symbol=self._symbol(row, "WKN", required=True),
                security_name=name,
                quantity=quantity,
                price=price if in_euros else None,
            )
        ]

    def _amount_minor(self, row: Row) -> int:
        """Without its sign: purchases are positive in the export, too."""
        column = "Umsatz in EUR"
        plain = self._german(row, column, Problem.INVALID_AMOUNT)
        try:
            return abs(parse_amount(plain, "EUR").amount_minor)
        except InvalidAmount:
            raise self._refuse(Problem.INVALID_AMOUNT, row, column) from None

    def _german_price(self, row: Row) -> Decimal:
        column = "Ausführungskurs"
        plain = self._german(row, column, Problem.INVALID_VALUE)
        if not PRICE.fullmatch(plain):
            raise self._refuse(Problem.INVALID_VALUE, row, column)
        return Decimal(plain)

    def _german(self, row: Row, column: str, problem: Problem) -> str:
        """A number such as "-1.234,50" in the notation "-1234.50"."""
        found = AMOUNT_PATTERNS[","].fullmatch(self._required(row, column))
        if found is None or found["trail"]:
            raise self._refuse(problem, row, column)
        sign = "-" if found["lead"] == "-" else ""
        fraction = f".{found['fraction']}" if found["fraction"] else ""
        return sign + found["whole"].replace(".", "") + fraction

    def _quantity(self, row: Row, price: Decimal, amount_minor: int) -> Decimal:
        """Signed: positive for a purchase, negative for a sale.

        Unlike the other numbers it has a decimal point. If the amount shows
        that the point groups thousands instead, the file is not understood.
        """
        column = "Stück / Nom."
        quantity = self._decimal(row, column, SIGNED_DECIMAL, required=True)
        if quantity is None or quantity == 0:
            raise self._refuse(Problem.INVALID_VALUE, row, column)
        expected_minor = abs(quantity) * price * 100
        if (
            MAYBE_GROUPED.fullmatch(self._required(row, column))
            and amount_minor > expected_minor * GROUPING_FACTOR
        ):
            raise self._refuse(Problem.INVALID_VALUE, row, column)
        return quantity


READERS: Mapping[str, type[_TradeRepublicReader] | type[_ComdirectReader]] = {
    TRADE_REPUBLIC.key: _TradeRepublicReader,
    COMDIRECT.key: _ComdirectReader,
}


def _iban(text: str | None) -> str | None:
    plain = "".join((text or "").split()).upper()
    return plain if IBAN.fullmatch(plain) else None
