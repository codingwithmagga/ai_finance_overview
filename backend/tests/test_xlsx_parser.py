import io
import zipfile
from datetime import date

import pytest
from pydantic import ValidationError
from xlsx_documents import HEADER, Day, card_export, card_row, workbook

from finance_overview.config import ImportLimits
from finance_overview.money import Money
from finance_overview.parsers.csv_profile import CsvProfile
from finance_overview.parsers.xlsx_statement import (
    header_matches,
    is_spreadsheet,
    parse_xlsx,
    sample,
)
from finance_overview.statements import (
    ParsedTransaction,
    Problem,
    StatementFileError,
)

FIRST_ROW = 2


def card_profile(**changes: object) -> CsvProfile:
    return CsvProfile.model_validate(
        {
            "sheet": "transactions",
            "header": HEADER,
            "date_format": "DD.MM.YYYY",
            "decimal_separator": ",",
            "columns": {
                "purchase_date": "TransactionDate",
                "booking_date": "BookDate",
                "value_date": "ValueDate",
                "counterparty_name": "Text",
                "purpose": ["Type", "Merchant Category", "Merchant Area"],
                "original_amount": "Currency Amount",
                "original_currency": "Currency",
            },
            "amount": {"kind": "signed", "column": "Amount"},
            "currency": {"code": "EUR"},
        }
        | changes
    )


def parsed(data: bytes, **changes: object) -> tuple[ParsedTransaction, ...]:
    (statement,) = parse_xlsx(data, card_profile(**changes)).statements
    return statement.transactions


def refused(data: bytes, **changes: object) -> StatementFileError:
    with pytest.raises(StatementFileError) as raised:
        parse_xlsx(data, card_profile(**changes))
    return raised.value


def test_reads_the_purchase_and_the_booking_of_a_card() -> None:
    (purchase,) = parsed(
        card_export(card_row(purchase="30.4.2026", booked="4.5.2026", value="5.5.2026"))
    )

    assert purchase.purchase_date == date(2026, 4, 30)
    assert purchase.booking_date == date(2026, 5, 4)
    assert purchase.value_date == date(2026, 5, 5)
    assert purchase.amount == Money(-55512, "EUR")
    assert purchase.original_amount == Money(-55512, "EUR")
    assert purchase.counterparty_name == "Test2"
    assert purchase.purpose == "Einkauf\nRECREATION SERVICES\nRotterdam"


def test_foreign_purchase_keeps_the_original_and_the_booked_amount() -> None:
    (purchase,) = parsed(
        card_export(card_row(original="-100,00", rate="1,09", currency="USD",
                             amount="-91,74"))
    )  # fmt: skip

    assert purchase.amount == Money(-9174, "EUR")
    assert purchase.original_amount == Money(-10000, "USD")


def test_reads_dates_and_numbers_stored_as_cells() -> None:
    data = card_export(
        card_row(
            purchase=Day(date(2026, 4, 30)),
            booked=Day(date(2026, 5, 4)),
            value=Day(date(2026, 5, 5)),
            original=-1234.5,
            amount=-1234.5,
        )
    )

    (purchase,) = parsed(data)

    assert purchase.purchase_date == date(2026, 4, 30)
    assert purchase.booking_date == date(2026, 5, 4)
    assert purchase.amount == Money(-123450, "EUR")
    assert purchase.original_amount == Money(-123450, "EUR")


def test_refunds_fees_and_cash_withdrawals_are_transactions_of_their_own() -> None:
    data = card_export(
        card_row(kind="Erstattung", original="20,00", amount="20,00"),
        card_row(kind="Gebühr", original="-3,00", amount="-3,00"),
        card_row(kind="Bargeld", original="-50,00", amount="-50,00"),
    )

    refund, fee, cash = parsed(data)

    assert [t.amount.amount_minor for t in (refund, fee, cash)] == [2000, -300, -5000]
    assert cash.purpose is not None and cash.purpose.startswith("Bargeld")


def test_a_purchase_without_original_amount_has_none() -> None:
    (purchase,) = parsed(card_export(card_row(original="", currency="")))

    assert purchase.original_amount is None


def test_original_amount_follows_the_direction_of_the_amount() -> None:
    profile = {"amount": {"kind": "signed", "column": "Amount",
                          "positive_is_outgoing": True}}  # fmt: skip
    (purchase,) = parsed(card_export(card_row(original="5,00", amount="5,00")),
                         **profile)  # fmt: skip

    assert purchase.amount == Money(-500, "EUR")
    assert purchase.original_amount == Money(-500, "EUR")


def test_rows_before_the_header_and_short_rows_are_read() -> None:
    sheet = [
        ("Invented card", "9999"),
        (),
        HEADER,
        card_row()[:10],
    ]
    data = workbook({"transactions": sheet})

    (purchase,) = parsed(data, columns=card_profile().columns.model_dump(
        exclude={"value_date"}) | {"purpose": ["Type"]})  # fmt: skip

    assert purchase.amount == Money(-55512, "EUR")
    assert purchase.value_date is None


def test_other_sheets_are_ignored() -> None:
    data = workbook({"summary": [("anything",)], "transactions": [HEADER, card_row()]})

    assert len(parsed(data)) == 1


def test_missing_sheet_is_refused() -> None:
    error = refused(card_export(card_row(), name="other"))

    assert error.problem is Problem.SHEET_NOT_FOUND


def test_missing_header_is_refused() -> None:
    data = workbook({"transactions": [("A", "B"), card_row()]})

    assert refused(data).problem is Problem.HEADER_NOT_FOUND


@pytest.mark.parametrize(
    ("changes", "problem", "column"),
    [
        ({"purchase": "31.4.2026"}, Problem.INVALID_DATE, 1),
        ({"amount": "viel"}, Problem.INVALID_AMOUNT, 7),
        ({"original": "-1,234", "currency": "EUR"}, Problem.INVALID_AMOUNT, 4),
        ({"currency": "ABC"}, Problem.INVALID_VALUE, 6),
        ({"booked": ""}, Problem.MISSING_ELEMENT, 10),
    ],
)
def test_invalid_cells_fail_with_their_location(
    changes: dict[str, object], problem: Problem, column: int
) -> None:
    error = refused(card_export(card_row(), card_row(**changes)))

    assert (error.problem, error.location.line, error.location.column) == (
        problem,
        FIRST_ROW + 1,
        column,
    )
    assert "viel" not in str(error)


def test_a_boolean_cell_is_refused() -> None:
    error = refused(card_export(card_row(rate=True, amount=True)))

    assert error.problem is Problem.INVALID_SPREADSHEET
    assert error.location.line == FIRST_ROW


def test_a_row_with_more_columns_is_refused() -> None:
    row = (*card_row(), "extra")

    assert refused(card_export(row)).problem is Problem.COLUMN_COUNT


def test_header_matches_by_sheet_and_header() -> None:
    data = card_export(card_row())

    assert header_matches(data, card_profile())
    assert not header_matches(data, card_profile(sheet="other"))
    assert not header_matches(b"not a spreadsheet", card_profile())


def test_sample_names_the_sheets_and_shows_the_first_rows() -> None:
    data = workbook({"first": [("A",)], "transactions": [HEADER, card_row()]})

    found = sample(data, "transactions")

    assert found.sheets == ("first", "transactions")
    assert found.sheet == "transactions"
    assert found.rows[0].fields == HEADER
    assert sample(data).sheet == "first"
    with pytest.raises(StatementFileError):
        sample(data, "missing")


def test_a_spreadsheet_is_recognized_by_its_signature() -> None:
    assert is_spreadsheet(card_export(card_row()))
    assert not is_spreadsheet(b"TransactionDate;Text\r\n")


# --- Untrusted files ------------------------------------------------------


def test_a_document_type_definition_is_refused() -> None:
    entity = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]>'
    sheet = f'{entity}<worksheet xmlns="x"><sheetData/></worksheet>'

    error = refused(
        workbook({"transactions": []}, parts={"xl/worksheets/sheet1.xml": sheet})
    )

    assert error.problem is Problem.DTD_NOT_ALLOWED


def test_broken_xml_is_refused() -> None:
    error = refused(
        workbook({"transactions": []}, parts={"xl/worksheets/sheet1.xml": "<a>"})
    )

    assert error.problem is Problem.NOT_WELL_FORMED


def test_something_else_than_a_workbook_is_refused() -> None:
    assert refused(b"PK\x03\x04 broken").problem is Problem.DAMAGED_ARCHIVE
    empty = io.BytesIO()
    with zipfile.ZipFile(empty, "w") as archive:
        archive.writestr("hello.txt", "hi")

    assert refused(empty.getvalue()).problem is Problem.INVALID_SPREADSHEET


def test_a_workbook_that_expands_too_far_is_refused() -> None:
    data = workbook(
        {"transactions": [HEADER]}, parts={"xl/media/big.bin": "0" * 200_000}
    )
    limits = ImportLimits(max_file_bytes=100_000, max_archive_bytes=10_000_000)

    with pytest.raises(StatementFileError) as raised:
        parse_xlsx(data, card_profile(), limits)

    assert raised.value.problem is Problem.FILE_TOO_LARGE


def test_too_many_rows_and_columns_are_refused() -> None:
    data = card_export(*[card_row()] * 5)

    with pytest.raises(StatementFileError) as raised:
        parse_xlsx(data, card_profile(), ImportLimits(max_csv_rows=3))
    assert raised.value.problem is Problem.TOO_COMPLEX

    with pytest.raises(StatementFileError) as raised:
        parse_xlsx(data, card_profile(), ImportLimits(max_csv_columns=5))
    assert raised.value.problem is Problem.TOO_COMPLEX


def test_too_many_xml_elements_are_refused() -> None:
    data = card_export(*[card_row()] * 5)

    with pytest.raises(StatementFileError) as raised:
        parse_xlsx(data, card_profile(), ImportLimits(max_elements=20))

    assert raised.value.problem is Problem.TOO_COMPLEX


# --- Profiles -------------------------------------------------------------


def test_profile_needs_original_amount_and_currency_together() -> None:
    columns = card_profile().columns.model_dump() | {"original_currency": None}

    with pytest.raises(ValidationError):
        card_profile(columns=columns)


def test_profile_of_a_spreadsheet_has_no_delimiter() -> None:
    with pytest.raises(ValidationError):
        card_profile(delimiter=";")


def test_profile_of_a_csv_file_needs_delimiter_and_encoding() -> None:
    with pytest.raises(ValidationError):
        card_profile(sheet=None)


def test_original_amount_needs_a_signed_amount() -> None:
    amount = {"kind": "split", "debit": "Amount", "credit": "Currency Rate"}

    with pytest.raises(ValidationError):
        card_profile(amount=amount)
