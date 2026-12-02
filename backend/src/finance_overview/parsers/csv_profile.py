"""The declarative description of one CSV export.

A profile holds column names and formats only, never data from a file.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from finance_overview.money import CURRENCY_EXPONENTS

MAX_HEADER_COLUMNS = 200
MAX_COLUMN_NAME_LENGTH = 200

Delimiter = Literal[";", ",", "\t", "|"]
Encoding = Literal["utf-8", "utf-16", "windows-1252", "iso-8859-15"]
DateFormat = Literal["DD.MM.YYYY", "DD.MM.YY", "YYYY-MM-DD", "DD/MM/YYYY", "MM/DD/YYYY"]
DecimalSeparator = Literal[",", "."]

# A name in the header, without surrounding white space.
HeaderName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=MAX_COLUMN_NAME_LENGTH),
]
# A column that the profile reads. Unnamed columns cannot be referred to.
Column = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=MAX_COLUMN_NAME_LENGTH
    ),
]
# What a cell says, such as a status.
CellValue = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=MAX_COLUMN_NAME_LENGTH),
]


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Columns(_Part):
    """Which column states which detail."""

    booking_date: Column
    value_date: Column | None = None
    counterparty_name: Column | None = None
    counterparty_iban: Column | None = None
    # Joined as lines, in this order.
    purpose: Annotated[tuple[Column, ...], Field(max_length=20)] = ()
    end_to_end_reference: Column | None = None
    mandate_reference: Column | None = None
    creditor_id: Column | None = None
    bank_reference: Column | None = None
    # The IBAN of the account that the row belongs to.
    account_iban: Column | None = None

    def used(self) -> list[str]:
        values = (getattr(self, name) for name in type(self).model_fields)
        found: list[str] = []
        for value in values:
            if isinstance(value, tuple):
                found.extend(value)
            elif value is not None:
                found.append(value)
        return found


class SignedAmount(_Part):
    """One column whose sign gives the direction."""

    kind: Literal["signed"]
    column: Column
    # Credit card exports often state expenses as positive numbers.
    positive_is_outgoing: bool = False

    def used(self) -> list[str]:
        return [self.column]


class IndicatorAmount(_Part):
    """An amount, and a column that says whether it comes or goes."""

    kind: Literal["indicator"]
    column: Column
    indicator: Column
    outgoing: Annotated[CellValue, Field(min_length=1)]
    incoming: Annotated[CellValue, Field(min_length=1)]

    @model_validator(mode="after")
    def _distinct(self) -> "IndicatorAmount":
        if self.outgoing.casefold() == self.incoming.casefold():
            raise ValueError("Both directions have the same indicator")
        if self.column == self.indicator:
            raise ValueError("The indicator needs a column of its own")
        return self

    def used(self) -> list[str]:
        return [self.column, self.indicator]


class SplitAmount(_Part):
    """Separate columns for outgoing and incoming money."""

    kind: Literal["split"]
    debit: Column
    credit: Column

    @model_validator(mode="after")
    def _distinct(self) -> "SplitAmount":
        if self.debit == self.credit:
            raise ValueError("Debit and credit need columns of their own")
        return self

    def used(self) -> list[str]:
        return [self.debit, self.credit]


class Currency(_Part):
    """Either a column that names it, or the one currency of the whole export."""

    column: Column | None = None
    code: str | None = None

    @model_validator(mode="after")
    def _one_source(self) -> "Currency":
        if (self.column is None) == (self.code is None):
            raise ValueError("Exactly one of column and code is needed")
        if self.code is not None and self.code not in CURRENCY_EXPONENTS:
            raise ValueError("Unsupported currency")
        return self


class Status(_Part):
    """A column that tells booked from pending rows. Other values are refused."""

    column: Column
    # Empty if the export marks pending rows only.
    booked: CellValue
    pending: CellValue

    @model_validator(mode="after")
    def _distinct(self) -> "Status":
        if self.booked.casefold() == self.pending.casefold():
            raise ValueError("Booked and pending have the same value")
        return self


class CsvProfile(_Part):
    delimiter: Delimiter
    encoding: Encoding
    # The whole header row. A file matches only if its header is exactly this.
    header: Annotated[
        tuple[HeaderName, ...], Field(min_length=2, max_length=MAX_HEADER_COLUMNS)
    ]
    date_format: DateFormat
    decimal_separator: DecimalSeparator
    columns: Columns
    amount: Annotated[
        SignedAmount | IndicatorAmount | SplitAmount, Field(discriminator="kind")
    ]
    currency: Currency
    status: Status | None = None

    def used_columns(self) -> list[str]:
        optional = [self.currency.column, self.status and self.status.column]
        return [
            *self.columns.used(),
            *self.amount.used(),
            *(name for name in optional if name is not None),
        ]

    @model_validator(mode="after")
    def _columns_exist(self) -> "CsvProfile":
        if not set(self.used_columns()) <= set(self.header):
            raise ValueError("A column is not part of the header")
        return self
