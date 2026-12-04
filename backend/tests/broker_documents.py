"""Invented exports of the Trade Republic profile."""

import csv
import io

HEADER = (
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
)
# Invented, but shaped like ISINs.
ISIN_A = "ZZ00INVENT01"
ISIN_B = "ZZ00SAMPLE02"
NAME_A = "Invented World ETF"
NAME_B = "Sample Energy Corp"


def record(**values: str) -> tuple[str, ...]:
    """One row; columns that are not given stay empty."""
    defaults = {
        "datetime": "2026-03-03T09:30:00.000Z",
        "date": "2026-03-03",
        "account_type": "DEFAULT",
        "currency": "EUR",
    }
    unknown = set(values) - set(HEADER)
    assert not unknown, unknown
    return tuple((defaults | values).get(name, "") for name in HEADER)


def trade(type_: str = "BUY", **values: str) -> tuple[str, ...]:
    """A purchase of one and a half shares by default."""
    sell = type_ == "SELL"
    defaults = {
        "category": "TRADING",
        "type": type_,
        "asset_class": "FUND",
        "name": NAME_A,
        "symbol": ISIN_A,
        "shares": "1.5",
        "price": "100",
        "amount": "150" if sell else "-150",
        "transaction_id": "trade-1",
    }
    return record(**defaults | values)


def export(*rows: tuple[str, ...], header: tuple[str, ...] = HEADER) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode()
