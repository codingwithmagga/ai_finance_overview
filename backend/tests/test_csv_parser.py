import codecs
from datetime import date

import pytest
from csv_documents import HEADER, export, profile, row, table
from pydantic import ValidationError

from finance_overview.config import ImportLimits
from finance_overview.money import Money
from finance_overview.parsers.csv_statement import (
    header_matches,
    parse_csv,
    suggest_delimiter,
    suggest_encoding,
)
from finance_overview.statements import (
    ParsedTransaction,
    Problem,
    StatementFileError,
    TransactionStatus,
)

OWN_IBAN = "DE00000000000000000001"
# Lines are counted from one; the first data row follows the header.
FIRST_ROW = 2
DATE, VALUE_DATE, NAME, IBAN, PURPOSE, AMOUNT, CURRENCY = range(1, 8)


def parsed(data: bytes, **changes: object) -> tuple[ParsedTransaction, ...]:
    (statement,) = parse_csv(data, profile(**changes)).statements
    return statement.transactions


def refused(data: bytes, **changes: object) -> StatementFileError:
    with pytest.raises(StatementFileError) as raised:
        parse_csv(data, profile(**changes))
    return raised.value


def where(error: StatementFileError) -> tuple[Problem, int | None, int | None]:
    return error.problem, error.location.line, error.location.column


def test_reads_every_mapped_detail() -> None:
    data = export(
        row(
            "-1.234,56",
            "03.03.2026",
            "Möbelhaus Muster",
            value_date="04.03.2026",
            iban="de00 0000 0000 0000 0000 07",
            purpose="Rechnung 12",
        )
    )

    result = parse_csv(data, profile())

    (statement,) = result.statements
    assert statement.account_iban is None
    assert statement.opening_balance is None and statement.closing_balance is None
    assert statement.period is None
    assert statement.transactions == (
        ParsedTransaction(
            position=0,
            status=TransactionStatus.BOOKED,
            amount=Money(-123456, "EUR"),
            reversal=False,
            booking_date=date(2026, 3, 3),
            value_date=date(2026, 3, 4),
            counterparty_name="Möbelhaus Muster",
            counterparty_iban="DE00000000000000000007",
            purpose="Rechnung 12",
        ),
    )


def test_references_and_several_purpose_columns() -> None:
    header = ("Datum", "Betrag", "Zweck 1", "Zweck 2", "E2E", "Mandat", "ID", "Ref")
    data = table(
        header,
        ("03.03.2026", "5", "Erste", "Zweite", "E-1", "M-1", "DE00ZZZ", "B-1"),
        ("03.03.2026", "5", "", "Zweite", "NOTPROVIDED", "", "", "NONREF"),
    ).encode()

    first, second = parsed(
        data,
        header=header,
        columns={
            "booking_date": "Datum",
            "purpose": ["Zweck 1", "Zweck 2"],
            "end_to_end_reference": "E2E",
            "mandate_reference": "Mandat",
            "creditor_id": "ID",
            "bank_reference": "Ref",
        },
        amount={"kind": "signed", "column": "Betrag"},
        currency={"code": "EUR"},
    )

    assert first.purpose == "Erste\nZweite"
    assert (first.end_to_end_reference, first.mandate_reference) == ("E-1", "M-1")
    assert (first.creditor_id, first.bank_reference) == ("DE00ZZZ", "B-1")
    assert second.purpose == "Zweite"
    assert second.end_to_end_reference is None and second.bank_reference is None
    assert second.position == 1


def test_a_counterparty_account_that_is_not_an_iban_is_left_out() -> None:
    (transaction,) = parsed(export(row(iban="0000000000")))

    assert transaction.counterparty_iban is None


def test_identical_rows_both_survive() -> None:
    assert len(parsed(export(row(), row()))) == 2


@pytest.mark.parametrize(
    ("text", "minor"),
    [
        ("0,00", 0),
        ("5", 500),
        ("5,5", 550),
        ("+5,50", 550),
        ("-5,50", -550),
        ("5,50-", -550),
        (" -5,50 ", -550),
        ("1234,56", 123456),
        ("1.234", 123400),
        ("-1.234.567,89", -123456789),
    ],
)
def test_german_amounts(text: str, minor: int) -> None:
    (transaction,) = parsed(export(row(text)))

    assert transaction.amount == Money(minor, "EUR")


@pytest.mark.parametrize(
    ("text", "minor"), [("1,234.56", 123456), ("-5.5", -550), ("12", 1200)]
)
def test_amounts_with_a_decimal_point(text: str, minor: int) -> None:
    (transaction,) = parsed(export(row(text)), decimal_separator=".")

    assert transaction.amount == Money(minor, "EUR")


@pytest.mark.parametrize(
    ("separator", "text"),
    [
        # Written for the other decimal separator.
        (",", "12.50"),
        (",", "1,234.56"),
        (".", "12,50"),
        (".", "1.200"),
        # Grouping that does not fit.
        (",", "12.34,00"),
        (",", "1234.567,00"),
        (",", "1,2,3"),
        # More than a number.
        (",", "12,50 €"),
        (",", "EUR 12"),
        (",", "- 12"),
        (",", "-12-"),
        (",", ",50"),
        (",", "12,"),
        (",", "1e3"),
        (",", "NaN"),
        (",", "١٢"),
        # Beyond the precision of the currency.
        (",", "0,001"),
        (",", "1,230"),
        (",", "9" * 50),
    ],
)
def test_unclear_amounts_are_refused_with_row_and_column(
    separator: str, text: str
) -> None:
    error = refused(export(row("1"), row(text)), decimal_separator=separator)

    assert where(error) == (Problem.INVALID_AMOUNT, FIRST_ROW + 1, AMOUNT)


def test_error_never_quotes_the_file() -> None:
    error = refused(export(row("geheim")))

    assert str(error) == "invalid_amount (line 2, column 6)"


def test_amount_is_required() -> None:
    assert where(refused(export(row("")))) == (Problem.MISSING_ELEMENT, 2, AMOUNT)


def test_positive_amounts_may_leave_the_account() -> None:
    amount = {"kind": "signed", "column": "Betrag", "positive_is_outgoing": True}

    first, second = parsed(export(row("12,00"), row("-3,00")), amount=amount)

    assert (first.amount.amount_minor, second.amount.amount_minor) == (-1200, 300)


INDICATOR = {
    "kind": "indicator",
    "column": "Betrag",
    "indicator": "IBAN",
    "outgoing": "S",
    "incoming": "H",
}
NO_IBAN = {"booking_date": "Buchungstag"}


@pytest.mark.parametrize(
    ("amount", "indicator", "minor"),
    [
        ("12,00", "S", -1200),
        ("-12,00", "s", -1200),
        ("12,00", "H", 1200),
        ("+12,00", "H", 1200),
    ],
)
def test_sign_from_an_indicator(amount: str, indicator: str, minor: int) -> None:
    (transaction,) = parsed(
        export(row(amount, iban=indicator)), amount=INDICATOR, columns=NO_IBAN
    )

    assert transaction.amount.amount_minor == minor


@pytest.mark.parametrize(
    ("amount", "indicator", "problem", "column"),
    [
        ("-12,00", "H", Problem.AMBIGUOUS_AMOUNT, AMOUNT),
        ("+12,00", "S", Problem.AMBIGUOUS_AMOUNT, AMOUNT),
        ("12,00", "X", Problem.INVALID_VALUE, IBAN),
        ("12,00", "", Problem.MISSING_ELEMENT, IBAN),
    ],
)
def test_unclear_indicator_is_refused(
    amount: str, indicator: str, problem: Problem, column: int
) -> None:
    data = export(row(amount, iban=indicator))

    error = refused(data, amount=INDICATOR, columns=NO_IBAN)

    assert where(error) == (problem, 2, column)


# The columns "Empfänger" and "IBAN" serve as debit and credit.
SPLIT = {"kind": "split", "debit": "Empfänger", "credit": "IBAN"}


@pytest.mark.parametrize(
    ("debit", "credit", "minor"),
    [("12,00", "", -1200), ("-12,00", "", -1200), ("", "7", 700), ("", "+7", 700)],
)
def test_debit_and_credit_columns(debit: str, credit: str, minor: int) -> None:
    (transaction,) = parsed(
        export(row(name=debit, iban=credit)), amount=SPLIT, columns=NO_IBAN
    )

    assert transaction.amount.amount_minor == minor


@pytest.mark.parametrize(
    ("debit", "credit", "problem", "column"),
    [
        ("1,00", "2,00", Problem.AMBIGUOUS_AMOUNT, IBAN),
        ("0,00", "2,00", Problem.AMBIGUOUS_AMOUNT, IBAN),
        ("+1,00", "", Problem.AMBIGUOUS_AMOUNT, NAME),
        ("", "-2,00", Problem.AMBIGUOUS_AMOUNT, IBAN),
        ("", "", Problem.MISSING_ELEMENT, NAME),
    ],
)
def test_unclear_debit_and_credit_are_refused(
    debit: str, credit: str, problem: Problem, column: int
) -> None:
    data = export(row(name=debit, iban=credit))

    error = refused(data, amount=SPLIT, columns=NO_IBAN)

    assert where(error) == (problem, 2, column)


@pytest.mark.parametrize(
    ("date_format", "text"),
    [
        ("DD.MM.YYYY", "03.04.2026"),
        ("DD.MM.YYYY", "3.4.2026"),
        ("DD.MM.YY", "03.04.26"),
        ("YYYY-MM-DD", "2026-04-03"),
        ("DD/MM/YYYY", "03/04/2026"),
        ("MM/DD/YYYY", "04/03/2026"),
    ],
)
def test_date_formats(date_format: str, text: str) -> None:
    (transaction,) = parsed(export(row(day=text)), date_format=date_format)

    assert transaction.booking_date == date(2026, 4, 3)


@pytest.mark.parametrize(
    ("date_format", "text"),
    [
        ("DD.MM.YYYY", "03.04.26"),
        ("DD.MM.YY", "03.04.2026"),
        ("DD.MM.YYYY", "2026-04-03"),
        ("DD.MM.YYYY", "31.02.2026"),
        ("DD.MM.YYYY", "04/13/2026"),
        ("DD/MM/YYYY", "04/13/2026"),
        ("DD/MM/YYYY", "3/4/2026"),
        ("YYYY-MM-DD", "20260403"),
        ("DD.MM.YYYY", "03.04.2026 12:00"),
    ],
)
def test_unclear_dates_are_refused_with_row_and_column(
    date_format: str, text: str
) -> None:
    good = {"DD.MM.YY": "01.01.26", "YYYY-MM-DD": "2026-01-01"}.get(
        date_format, "01/01/2026" if "/" in date_format else "01.01.2026"
    )

    error = refused(export(row(day=good), row(day=text)), date_format=date_format)

    assert where(error) == (Problem.INVALID_DATE, 3, DATE)


def test_value_date_is_checked_too() -> None:
    error = refused(export(row(value_date="morgen")))

    assert where(error) == (Problem.INVALID_DATE, 2, VALUE_DATE)


def test_booked_rows_need_a_booking_date() -> None:
    assert where(refused(export(row(day="")))) == (Problem.MISSING_ELEMENT, 2, DATE)


STATUS = {"column": "IBAN", "booked": "gebucht", "pending": "vorgemerkt"}


def test_pending_rows_may_lack_a_booking_date() -> None:
    data = export(row(iban="Gebucht"), row(day="", iban="vorgemerkt"))

    booked, pending = parsed(data, status=STATUS, columns=NO_IBAN)

    assert booked.status is TransactionStatus.BOOKED
    assert pending.status is TransactionStatus.PENDING
    assert pending.booking_date is None


def test_an_empty_status_can_mean_booked() -> None:
    status = STATUS | {"booked": ""}

    (transaction,) = parsed(export(row()), status=status, columns=NO_IBAN)

    assert transaction.status is TransactionStatus.BOOKED


# Some exports write a word instead of the booking date of pending rows.
DATE_STATUS = {"column": "Buchungstag", "booked": None, "pending": "offen"}


def test_pending_rows_marked_in_the_booking_date_column() -> None:
    data = export(row(), row(day="Offen", value_date=""))

    booked, pending = parsed(data, status=DATE_STATUS)

    assert booked.status is TransactionStatus.BOOKED
    assert booked.booking_date == date(2026, 3, 3)
    assert pending.status is TransactionStatus.PENDING
    assert pending.booking_date is None


@pytest.mark.parametrize("value_date", ["--", ""])
def test_pending_rows_may_lack_a_value_date(value_date: str) -> None:
    data = export(row(day="offen", value_date=value_date))

    (pending,) = parsed(data, status=DATE_STATUS)

    assert pending.value_date is None


def test_pending_rows_keep_a_value_date_that_they_have() -> None:
    data = export(row(day="offen", value_date="04.03.2026"))

    (pending,) = parsed(data, status=DATE_STATUS)

    assert pending.value_date == date(2026, 3, 4)


def test_booked_rows_still_need_a_valid_value_date() -> None:
    error = refused(export(row(value_date="--")), status=DATE_STATUS)

    assert where(error) == (Problem.INVALID_DATE, 2, VALUE_DATE)


def test_other_words_in_the_booking_date_column_are_refused() -> None:
    error = refused(export(row(day="storniert")), status=DATE_STATUS)

    assert where(error) == (Problem.INVALID_DATE, 2, DATE)


def test_any_value_means_booked_only_in_the_booking_date_column() -> None:
    with pytest.raises(ValidationError):
        profile(status=STATUS | {"booked": None}, columns=NO_IBAN)


def test_unknown_status_is_refused() -> None:
    error = refused(export(row(iban="storniert")), status=STATUS, columns=NO_IBAN)

    assert where(error) == (Problem.UNSUPPORTED_STATUS, 2, IBAN)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("€", Problem.INVALID_VALUE),
        ("XXX", Problem.INVALID_VALUE),
        ("", Problem.MISSING_ELEMENT),
    ],
)
def test_unknown_currency_is_refused(text: str, problem: Problem) -> None:
    error = refused(export(row(currency=text)))

    assert where(error) == (problem, 2, CURRENCY)


def test_currency_without_decimal_places() -> None:
    (transaction,) = parsed(export(row("1.500", currency="JPY")))

    assert transaction.amount == Money(1500, "JPY")


def account_column() -> dict:
    return {"booking_date": "Buchungstag", "account_iban": "IBAN"}


def test_account_iban_from_a_column() -> None:
    data = export(row(iban=OWN_IBAN), row(iban=OWN_IBAN))

    (statement,) = parse_csv(data, profile(columns=account_column())).statements

    assert statement.account_iban == OWN_IBAN
    assert len(statement.transactions) == 2


def test_each_account_gets_a_statement_of_its_own() -> None:
    other = "DE00000000000000000002"
    data = export(row(iban=OWN_IBAN), row(iban=other), row(iban=OWN_IBAN))

    result = parse_csv(data, profile(columns=account_column()))

    assert [s.account_iban for s in result.statements] == [OWN_IBAN, other]
    assert [t.position for s in result.statements for t in s.transactions] == [0, 2, 1]


def test_account_column_must_hold_ibans() -> None:
    error = refused(export(row(iban="123456")), columns=account_column())

    assert where(error) == (Problem.INVALID_VALUE, 2, IBAN)


@pytest.mark.parametrize(
    ("encoding", "profile_encoding"),
    [
        ("utf-8", "utf-8"),
        ("utf-8-sig", "utf-8"),
        ("utf-16", "utf-16"),
        ("cp1252", "windows-1252"),
        ("iso-8859-15", "iso-8859-15"),
    ],
)
def test_common_encodings(encoding: str, profile_encoding: str) -> None:
    data = export(row(name="Müller & Söhne €"), encoding=encoding)

    (transaction,) = parsed(data, encoding=profile_encoding)

    assert transaction.counterparty_name == "Müller & Söhne €"


@pytest.mark.parametrize(
    ("data", "encoding"),
    [
        (export(row(), encoding="cp1252"), "utf-8"),
        # Read as another encoding, umlauts would silently turn into other text.
        (export(row()), "windows-1252"),
        (export(row()), "iso-8859-15"),
        (codecs.BOM_UTF8 + export(row(name="A")), "windows-1252"),
        (export(row(), encoding="utf-16"), "utf-8"),
        (export(row(), encoding="utf-16-le"), "utf-16"),
        (export(row(), encoding="utf-16-le"), "windows-1252"),
        # The euro sign of Windows-1252 is a control character in ISO 8859-15.
        (export(row(name="€"), encoding="cp1252"), "iso-8859-15"),
        (export(row(name="a\x00b")), "utf-8"),
    ],
)
def test_wrong_encoding_is_refused(data: bytes, encoding: str) -> None:
    assert refused(data, encoding=encoding).problem is Problem.INVALID_ENCODING


def test_encoding_error_names_the_line() -> None:
    data = export(row(name="A")) + b"\xff"

    assert where(refused(data)) == (Problem.INVALID_ENCODING, 3, None)


@pytest.mark.parametrize("delimiter", [";", ",", "\t", "|"])
def test_delimiters(delimiter: str) -> None:
    data = table(HEADER, row(), delimiter=delimiter).encode()

    assert len(parsed(data, delimiter=delimiter)) == 1


@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"])
def test_line_endings_and_a_missing_final_one(end: str) -> None:
    data = table(HEADER, row(), row(), end=end).removesuffix(end).encode()

    assert len(parsed(data)) == 2


def test_quoted_line_breaks_delimiters_and_quotes() -> None:
    data = export(
        row(purpose='Erste Zeile\r\nzweite; mit "Anführung"'),
        row("kaputt"),
    )

    error = refused(data)
    (transaction,) = parsed(export(row(purpose='a\r\nb; "c"')))

    assert transaction.purpose == 'a\nb; "c"'
    # The first record takes two lines.
    assert where(error) == (Problem.INVALID_AMOUNT, 4, AMOUNT)


def test_preamble_lines_are_skipped() -> None:
    preamble = 'Konto;DE00000000000000000001\r\n\r\n"Zeitraum:\r\nMärz"\r\n'
    data = (preamble + table(HEADER, row("x"))).encode()

    assert where(refused(data)) == (Problem.INVALID_AMOUNT, 6, AMOUNT)
    assert len(parsed((preamble + table(HEADER, row())).encode())) == 1


def test_blank_rows_are_not_transactions() -> None:
    data = export(row()) + b"\r\n;;;;;;\r\n   \r\n"

    assert len(parsed(data)) == 1


def test_the_table_may_end_at_the_first_blank_row() -> None:
    other_table = '\r\n"Umsätze Depot";"Zeitraum";\r\n"Buchungstag";"Stück"\r\n'
    data = export(row(), row("1,00")) + other_table.encode() + table(row("x")).encode()

    assert len(parsed(data, ends_at_blank_row=True)) == 2
    assert refused(data).problem is Problem.COLUMN_COUNT


def test_a_table_that_ends_at_a_blank_row_may_end_with_the_file() -> None:
    assert len(parsed(export(row()), ends_at_blank_row=True)) == 1


@pytest.mark.parametrize(
    "extra", ["Kontostand;100,00\r\n", ";;;;;;;\r\n;;;;;x;;\r\n", "x\r\n"]
)
def test_rows_that_do_not_fit_the_header_are_refused(extra: str) -> None:
    error = refused(export(row()) + extra.encode())

    assert error.problem is Problem.COLUMN_COUNT
    assert error.location.line is not None


@pytest.mark.parametrize("broken", ['"offen;', '"a"b;;;;;;\r\n'])
def test_broken_quoting_is_refused(broken: str) -> None:
    error = refused(export(row()) + broken.encode())

    assert where(error) == (Problem.INVALID_CSV, 3, None)


@pytest.mark.parametrize("data", [b"", b"\r\n\r\n", codecs.BOM_UTF8, b"  \n"])
def test_empty_files_are_refused(data: bytes) -> None:
    assert refused(data).problem is Problem.EMPTY_FILE


def test_a_header_without_rows_holds_no_transactions() -> None:
    assert parsed(export()) == ()


@pytest.mark.parametrize(
    "header",
    [
        HEADER[:-1],
        (*HEADER, "Neu"),
        (*HEADER[:-1], "Waehrung"),
        (HEADER[1], HEADER[0], *HEADER[2:]),
    ],
    ids=["missing", "added", "renamed", "reordered"],
)
def test_changed_headers_do_not_match(header: tuple[str, ...]) -> None:
    data = table(header).encode()

    assert not header_matches(data, profile())
    assert refused(data).problem is Problem.HEADER_NOT_FOUND


def test_header_matches_whatever_the_rows_hold() -> None:
    assert header_matches(export(row("kaputt")), profile())
    assert header_matches(export(row()) + b"\xff", profile())
    assert not header_matches(export(row()), profile(delimiter=","))


def test_spaces_around_column_names_do_not_matter() -> None:
    data = table(tuple(f" {name} " for name in HEADER), row()).encode()

    assert len(parsed(data)) == 1


def test_header_is_searched_only_near_the_start() -> None:
    data = b"x\r\n" * 200 + export(row())

    assert refused(data).problem is Problem.HEADER_NOT_FOUND


def test_a_repeated_header_is_ambiguous() -> None:
    error = refused(export(row(), HEADER, row()))

    assert where(error) == (Problem.AMBIGUOUS_HEADER, 3, None)


def test_a_mapped_column_that_appears_twice_is_ambiguous() -> None:
    header = (*HEADER, "Betrag")
    data = table(header, (*row(), "1")).encode()

    error = refused(data, header=header)

    assert where(error) == (Problem.AMBIGUOUS_HEADER, 1, 8)


def test_unmapped_columns_may_share_a_name() -> None:
    header = (*HEADER, "", "")
    data = table(header, (*row(), "", "")).encode()

    assert len(parsed(data, header=header)) == 1


@pytest.mark.parametrize(
    ("limits", "problem"),
    [
        (ImportLimits(max_file_bytes=10), Problem.FILE_TOO_LARGE),
        (ImportLimits(max_csv_rows=2), Problem.TOO_COMPLEX),
        (ImportLimits(max_csv_columns=3), Problem.TOO_COMPLEX),
    ],
)
def test_limits(limits: ImportLimits, problem: Problem) -> None:
    with pytest.raises(StatementFileError) as raised:
        parse_csv(export(row(), row()), profile(), limits)

    assert raised.value.problem is problem


@pytest.mark.parametrize(
    "changes",
    [
        {"delimiter": "#"},
        {"encoding": "latin-1"},
        {"date_format": "%d.%m.%Y"},
        {"header": ()},
        {"columns": {"booking_date": "Fehlt"}},
        {"amount": {"kind": "signed", "column": "Fehlt"}},
        {"amount": INDICATOR | {"incoming": "s"}},
        {"amount": SPLIT | {"credit": "Empfänger"}},
        {"currency": {}},
        {"currency": {"column": "Währung", "code": "EUR"}},
        {"currency": {"code": "XXX"}},
        {"status": STATUS | {"pending": "Gebucht"}},
        {"extra": 1},
    ],
)
def test_invalid_profiles_are_rejected(changes: dict) -> None:
    with pytest.raises(ValidationError):
        profile(**changes)


@pytest.mark.parametrize(
    ("data", "encoding"),
    [
        (export(row()), "utf-8"),
        (export(row(), encoding="utf-8-sig"), "utf-8"),
        (export(row(), encoding="utf-16"), "utf-16"),
        (export(row(), encoding="cp1252"), "windows-1252"),
    ],
)
def test_suggested_encoding(data: bytes, encoding: str) -> None:
    assert suggest_encoding(data) == encoding


@pytest.mark.parametrize("delimiter", [";", ",", "\t", "|"])
def test_suggested_delimiter(delimiter: str) -> None:
    preamble = "Konto: 1, 2\r\n"
    text = preamble + table(HEADER, row(), row(), delimiter=delimiter)

    assert suggest_delimiter(text) == delimiter


COMDIRECT_HEADER = (
    "Buchungstag",
    "Wertstellung (Valuta)",
    "Vorgang",
    "Buchungstext",
    "Umsatz in EUR",
    "",
)


def test_an_export_with_a_preamble_pending_rows_and_a_second_table() -> None:
    """Shaped like the settlement account export of a German bank."""
    text = (
        '"Umsätze Verrechnungskonto";"Zeitraum: 01.01.2026 - 31.03.2026";\r\n'
        '"Neuer Kontostand";"1.000,00 EUR";\r\n'
        "\r\n"
        + table(
            COMDIRECT_HEADER,
            ("offen", "--", "", "Kartenzahlung Bäckerei Körnchen", "-4,20", ""),
            ("02.03.2026", "02.03.2026", "Gutschrift", "Zinsen", "1.234,56", ""),
        )
        + "\r\n"
        + '"Umsätze Depot";"Zeitraum: 01.01.2026 - 31.03.2026";\r\n'
        + table(("Buchungstag", "Geschäftstag", "Stück / Nom.", "Umsatz in EUR", ""))
    )
    comdirect = profile(
        encoding="windows-1252",
        header=COMDIRECT_HEADER,
        columns={
            "booking_date": "Buchungstag",
            "value_date": "Wertstellung (Valuta)",
            "purpose": ["Vorgang", "Buchungstext"],
        },
        amount={"kind": "signed", "column": "Umsatz in EUR"},
        currency={"code": "EUR"},
        status=DATE_STATUS,
        ends_at_blank_row=True,
    )

    (statement,) = parse_csv(text.encode("windows-1252"), comdirect).statements

    pending, booked = statement.transactions
    assert pending.status is TransactionStatus.PENDING
    assert pending.amount == Money(-420, "EUR")
    assert pending.purpose == "Kartenzahlung Bäckerei Körnchen"
    assert booked.booking_date == date(2026, 3, 2)
    assert booked.amount == Money(123456, "EUR")
    assert booked.purpose == "Gutschrift\nZinsen"
