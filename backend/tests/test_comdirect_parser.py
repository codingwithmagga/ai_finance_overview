"""The comdirect securities account export, read into trades."""

from datetime import date
from decimal import Decimal

import pytest
from comdirect_documents import HEADER, NAME, WKN, export, line, trade

from finance_overview.money import Money
from finance_overview.parsers import broker_csv
from finance_overview.parsers.broker_csv import COMDIRECT
from finance_overview.statements import Problem, SecurityKind, StatementFileError


def read(*rows: tuple[str, ...]):
    (statement,) = broker_csv.parse_broker_csv(export(*rows), COMDIRECT).statements
    assert statement.account_iban is None
    return statement.transactions


def refused(data: bytes) -> StatementFileError:
    with pytest.raises(StatementFileError) as error:
        broker_csv.parse_broker_csv(data, COMDIRECT)
    return error.value


def test_a_positive_quantity_is_a_purchase_although_the_amount_is_positive() -> None:
    (bought,) = read(trade())

    assert bought.kind is SecurityKind.BUY
    assert bought.symbol == WKN
    assert bought.security_name == NAME
    assert bought.counterparty_name == NAME
    assert bought.quantity == Decimal("2.5")
    assert bought.price == Decimal("100.40")
    assert bought.amount == Money(-251_00, "EUR")
    assert bought.booking_date == date(2026, 3, 10)
    assert bought.bank_reference is None
    assert not bought.reversal


@pytest.mark.parametrize("amount", ["1.251,00", "-1.251,00"])
def test_a_negative_quantity_is_a_sale_whatever_sign_the_amount_has(
    amount: str,
) -> None:
    (sold,) = read(trade(**{"Stück / Nom.": "-12.5", "Umsatz in EUR": amount}))

    assert sold.kind is SecurityKind.SELL
    assert sold.quantity == Decimal("-12.5")
    assert sold.amount == Money(1_251_00, "EUR")


@pytest.mark.parametrize(
    ("shares", "kind"),
    [("12", SecurityKind.TRANSFER_IN), ("-12", SecurityKind.TRANSFER_OUT)],
)
def test_a_row_without_money_is_a_transfer_of_securities(
    shares: str, kind: SecurityKind
) -> None:
    (moved,) = read(trade(**{"Stück / Nom.": shares, "Umsatz in EUR": "0,00"}))

    assert moved.kind is kind
    assert moved.quantity == Decimal(shares)
    assert moved.amount == Money(0, "EUR")
    assert moved.symbol == WKN


def test_the_point_of_a_quantity_separates_decimals() -> None:
    (bought,) = read(
        trade(
            **{
                "Stück / Nom.": "12.145",
                "Ausführungskurs": "10,00",
                "Umsatz in EUR": "121,45",
            }
        )
    )

    assert bought.quantity == Decimal("12.145")


def test_a_quantity_that_only_fits_as_thousands_is_refused() -> None:
    error = refused(
        export(
            trade(
                **{
                    "Stück / Nom.": "1.000",
                    "Ausführungskurs": "10,00",
                    "Umsatz in EUR": "10.000,00",
                }
            )
        )
    )

    assert error.problem is Problem.INVALID_VALUE
    assert (error.location.line, error.location.column) == (5, 3)


def test_a_price_in_another_currency_is_left_out() -> None:
    (bought,) = read(trade(Währung="USD"))

    assert bought.price is None
    assert bought.amount == Money(-251_00, "EUR")


@pytest.mark.parametrize(
    ("column", "value", "problem"),
    [
        ("Buchungstag", "31.02.2026", Problem.INVALID_DATE),
        ("Buchungstag", "2026-03-10", Problem.INVALID_DATE),
        ("Buchungstag", "", Problem.MISSING_ELEMENT),
        ("Geschäftstag", "--", Problem.INVALID_DATE),
        ("Stück / Nom.", "2,5", Problem.INVALID_VALUE),
        ("Stück / Nom.", "0", Problem.INVALID_VALUE),
        ("Stück / Nom.", "", Problem.MISSING_ELEMENT),
        ("Bezeichnung", "", Problem.MISSING_ELEMENT),
        ("WKN", "INV 01", Problem.INVALID_VALUE),
        ("WKN", "", Problem.MISSING_ELEMENT),
        ("Währung", "XXX", Problem.INVALID_VALUE),
        ("Ausführungskurs", "100.40", Problem.INVALID_VALUE),
        ("Ausführungskurs", "", Problem.MISSING_ELEMENT),
        ("Umsatz in EUR", "251.00", Problem.INVALID_AMOUNT),
        ("Umsatz in EUR", "251,001", Problem.INVALID_AMOUNT),
        ("Umsatz in EUR", "", Problem.MISSING_ELEMENT),
    ],
)
def test_an_unclear_value_is_refused_with_its_place(
    column: str, value: str, problem: Problem
) -> None:
    error = refused(export(trade(), trade(**{column: value})))

    assert error.problem is problem
    assert (error.location.line, error.location.column) == (
        6,
        HEADER.index(column) + 1,
    )


def test_a_table_below_the_trades_is_refused_instead_of_dropped() -> None:
    more = export(trade()) + ("\n" + line("Umsätze Konto", "")).encode("windows-1252")

    assert refused(more).problem is Problem.COLUMN_COUNT


def test_a_file_without_trades_is_empty() -> None:
    assert read() == ()


def test_the_file_has_to_start_with_the_table_of_trades() -> None:
    """The settlement account export has the same table further below."""
    assert broker_csv.header_matches(export(trade()), COMDIRECT)
    other = export(trade(), title=("Umsätze Verrechnungskonto", ""))
    assert not broker_csv.header_matches(other, COMDIRECT)
    assert refused(other).problem is Problem.HEADER_NOT_FOUND
