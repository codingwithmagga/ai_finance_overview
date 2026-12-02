"""Invented CSV exports and the profile that reads them."""

from finance_overview.parsers.csv_profile import CsvProfile

HEADER = (
    "Buchungstag",
    "Wertstellung",
    "Empfänger",
    "IBAN",
    "Verwendungszweck",
    "Betrag",
    "Währung",
)


def profile(**changes: object) -> CsvProfile:
    return CsvProfile.model_validate(
        {
            "delimiter": ";",
            "encoding": "utf-8",
            "header": HEADER,
            "date_format": "DD.MM.YYYY",
            "decimal_separator": ",",
            "columns": {
                "booking_date": "Buchungstag",
                "value_date": "Wertstellung",
                "counterparty_name": "Empfänger",
                "counterparty_iban": "IBAN",
                "purpose": ["Verwendungszweck"],
            },
            "amount": {"kind": "signed", "column": "Betrag"},
            "currency": {"column": "Währung"},
        }
        | changes
    )


def row(
    amount: str = "-4,20",
    day: str = "03.03.2026",
    name: str = "Bäckerei Körnchen",
    *,
    value_date: str = "",
    iban: str = "",
    purpose: str = "Kartenzahlung",
    currency: str = "EUR",
) -> tuple[str, ...]:
    return (day, value_date, name, iban, purpose, amount, currency)


def table(*rows: tuple[str, ...], delimiter: str = ";", end: str = "\r\n") -> str:
    """Every field is quoted, so that any content survives."""
    return "".join(
        delimiter.join('"' + field.replace('"', '""') + '"' for field in fields) + end
        for fields in rows
    )


def export(*rows: tuple[str, ...], encoding: str = "utf-8") -> bytes:
    return table(HEADER, *rows).encode(encoding)
