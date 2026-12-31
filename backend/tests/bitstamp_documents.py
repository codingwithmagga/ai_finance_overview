"""Invented transaction exports of Bitstamp."""

import csv
import io

HEADER = (
    "ID",
    "Account",
    "Type",
    "Subtype",
    "Datetime",
    "Amount",
    "Amount currency",
    "Value",
    "Value currency",
    "Rate",
    "Rate currency",
    "Fee",
    "Fee currency",
    "Order ID",
)


def record(**values: str) -> tuple[str, ...]:
    """A row; underscores in the names stand for spaces."""
    named = {name.replace("_", " "): value for name, value in values.items()}
    unknown = set(named) - set(HEADER)
    assert not unknown, unknown
    return tuple(named.get(name, "") for name in HEADER)


def trade(**values: str) -> tuple[str, ...]:
    """A purchase of half a bitcoin for 1000 euros by default."""
    defaults = {
        "ID": "trade-1",
        "Account": "Main Account",
        "Type": "Market",
        "Subtype": "Buy",
        "Datetime": "2026-03-03T22:15:30Z",
        "Amount": "0.50000000",
        "Amount_currency": "BTC",
        "Value": "1000.00",
        "Value_currency": "EUR",
        "Rate": "2000.00000",
        "Rate_currency": "EUR",
        "Fee": "4.99500",
        "Fee_currency": "EUR",
        "Order_ID": "order-1",
    }
    return record(**(defaults | values))


def movement(type_: str = "Deposit", **values: str) -> tuple[str, ...]:
    """A deposit of 1200 euros by default."""
    defaults = {
        "ID": "movement-1",
        "Account": "Main Account",
        "Type": type_,
        "Datetime": "2026-03-02T09:00:00Z",
        "Amount": "1200.00",
        "Amount_currency": "EUR",
    }
    return record(**(defaults | values))


def export(*rows: tuple[str, ...]) -> bytes:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows((HEADER, *rows))
    return out.getvalue().encode()
