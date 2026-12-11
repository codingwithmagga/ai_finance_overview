"""Field suggestions from invented contract texts, without database or network."""

from datetime import date

import pytest

from finance_overview.config import CONTRACT_DOCUMENT_MAX_CHARS
from finance_overview.contract_extraction import (
    Price,
    RenewalTerms,
    Status,
    extract,
)
from finance_overview.contract_terms import Duration, PaymentInterval, Renewal, Unit

MONTHLY = PaymentInterval.MONTHLY
QUARTERLY = PaymentInterval.QUARTERLY
HALF_YEARLY = PaymentInterval.HALF_YEARLY
POLICY = """\
Erfundene Versicherung AG
Versicherungsschein

Versicherungsnummer: HV-2026-00417
Versicherungsbeginn: 01.03.2026
Mindestlaufzeit: 12 Monate
Der Vertrag verlängert sich stillschweigend um jeweils 12 Monate, wenn er
nicht gekündigt wird. Die Kündigungsfrist beträgt 3 Monate zum Ende der
Laufzeit.
Monatsbeitrag: 7,49 EUR
Zahlungsweise: monatlich
"""


def test_a_policy_states_every_field_with_its_passage() -> None:
    result = extract(POLICY)

    assert result.contract_number.status is Status.FOUND
    assert result.contract_number.value == "HV-2026-00417"
    assert "Versicherungsnummer: HV-2026-00417" in result.contract_number.passages[0]
    assert result.start_date.value == date(2026, 3, 1)
    assert "Versicherungsbeginn: 01.03.2026" in result.start_date.passages[0]
    assert result.minimum_term.value == Duration(12, Unit.MONTHS)
    assert result.renewal.value == RenewalTerms(
        Renewal.FIXED, Duration(12, Unit.MONTHS)
    )
    assert "verlängert sich stillschweigend" in result.renewal.passages[0]
    assert result.notice_period.value == Duration(3, Unit.MONTHS)
    assert result.price.value == Price(749, "EUR")
    assert result.payment_interval.value is PaymentInterval.MONTHLY
    assert result.end_date.status is Status.MISSING


def test_passages_are_single_lines_of_bounded_length() -> None:
    result = extract(POLICY)

    for found in (result.contract_number, result.renewal, result.notice_period):
        assert len(found.passages) == 1
        assert "\n" not in found.passages[0]
        assert len(found.passages[0]) <= 200


def test_an_empty_text_finds_nothing() -> None:
    result = extract("")

    for found in result.fields().values():
        assert found.status is Status.MISSING
        assert found.value is None
        assert found.passages == ()


def test_fields_that_are_not_stated_stay_missing() -> None:
    result = extract("Erfundener Stromanbieter\nVertragsnummer: S-778812\n")

    assert result.contract_number.value == "S-778812"
    missing = [
        name for name, f in result.fields().items() if f.status is Status.MISSING
    ]
    assert missing == [
        "start_date",
        "end_date",
        "minimum_term",
        "renewal",
        "notice_period",
        "price",
        "payment_interval",
    ]


def test_conflicting_dates_are_ambiguous_and_name_both_passages() -> None:
    text = "Vertragsbeginn: 01.04.2026\nBestätigung\nVertragsbeginn: 15.04.2026\n"

    result = extract(text)

    assert result.start_date.status is Status.AMBIGUOUS
    assert result.start_date.value is None
    assert len(result.start_date.passages) == 2
    assert "01.04.2026" in result.start_date.passages[0]
    assert "15.04.2026" in result.start_date.passages[1]


def test_the_same_value_stated_twice_is_no_conflict() -> None:
    text = "Vertragsbeginn: 01.04.2026\nnochmals: Vertragsbeginn 1. April 2026\n"

    result = extract(text)

    assert result.start_date.status is Status.FOUND
    assert result.start_date.value == date(2026, 4, 1)
    assert len(result.start_date.passages) == 1


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("01.03.2026", date(2026, 3, 1)),
        ("1.3.2026", date(2026, 3, 1)),
        ("01. 03. 2026", date(2026, 3, 1)),
        ("2026-03-01", date(2026, 3, 1)),
        ("1. März 2026", date(2026, 3, 1)),
        ("1. Maerz 2026", date(2026, 3, 1)),
        ("29.02.2028", date(2028, 2, 29)),
        # Typical OCR confusions inside digits.
        ("O1.03.2026", date(2026, 3, 1)),
        ("01.03.2O26", date(2026, 3, 1)),
        ("0l.03.2026", date(2026, 3, 1)),
        ("01.I0.2026", date(2026, 10, 1)),
    ],
)
def test_dates_in_several_forms(written: str, expected: date) -> None:
    result = extract(f"Vertragsbeginn: {written}")

    assert result.start_date.value == expected


@pytest.mark.parametrize(
    "written",
    [
        "32.03.2026",
        "29.02.2027",
        "01.13.2026",
        # A two-digit year would need a guess of the century.
        "01.03.26",
        "01.03.1850",
        "Sommer 2026",
        "0?.03.2026",
    ],
)
def test_unreadable_dates_stay_missing(written: str) -> None:
    result = extract(f"Vertragsbeginn: {written}")

    assert result.start_date.status is Status.MISSING


def test_an_unreadable_date_next_to_a_readable_one_is_not_a_conflict() -> None:
    result = extract("Vertragsbeginn: 3?.04.2026\nVertragsbeginn: 01.04.2026")

    assert result.start_date.status is Status.FOUND
    assert result.start_date.value == date(2026, 4, 1)


def test_the_end_of_a_contract() -> None:
    result = extract("Vertragsende: 31.12.2027\nDer Vertrag endet am 31.12.2027.")

    assert result.end_date.value == date(2027, 12, 31)
    assert result.start_date.status is Status.MISSING


def test_a_date_far_from_its_label_is_not_taken() -> None:
    text = "Vertragsbeginn ist nach Eingang der Zahlung, Ihr Schreiben vom 01.02.2026"

    result = extract(text)

    assert result.start_date.status is Status.MISSING


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("Mindestlaufzeit: 24 Monate", Duration(24, Unit.MONTHS)),
        ("Mindestvertragslaufzeit 2 Jahre", Duration(2, Unit.YEARS)),
        ("Mindestlaufzeit von einem Jahr", Duration(1, Unit.YEARS)),
        ("Erstlaufzeit: zwölf Monate", Duration(12, Unit.MONTHS)),
        ("Laufzeit: 6 Wochen", Duration(6, Unit.WEEKS)),
        ("Mindestlaufzeit: 1 Monat", Duration(1, Unit.MONTHS)),
    ],
)
def test_minimum_terms(written: str, expected: Duration) -> None:
    assert extract(written).minimum_term.value == expected


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("Kündigungsfrist: 3 Monate", Duration(3, Unit.MONTHS)),
        ("Kündigungsfrist 30 Tage", Duration(30, Unit.DAYS)),
        ("Kündigungsfrist von 4 Wochen zum Monatsende", Duration(4, Unit.WEEKS)),
        ("Kuendigungsfrist: 1 Monat", Duration(1, Unit.MONTHS)),
        # OCR lost the umlaut.
        ("Kundigungsfrist: 6 Wochen", Duration(6, Unit.WEEKS)),
        (
            "Sie können mit einer Frist von einem Monat kündigen.",
            Duration(1, Unit.MONTHS),
        ),
        (
            "Die Kündigung ist unter Einhaltung einer Frist von 14 Tagen möglich.",
            Duration(14, Unit.DAYS),
        ),
    ],
)
def test_notice_periods(written: str, expected: Duration) -> None:
    assert extract(written).notice_period.value == expected


def test_a_payment_deadline_is_no_notice_period() -> None:
    result = extract("Zahlbar innerhalb einer Frist von 14 Tagen.")

    assert result.notice_period.status is Status.MISSING


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        (
            "Der Vertrag verlängert sich automatisch um 1 Jahr.",
            RenewalTerms(Renewal.FIXED, Duration(1, Unit.YEARS)),
        ),
        (
            "Er verlängert sich jeweils um weitere 12 Monate.",
            RenewalTerms(Renewal.FIXED, Duration(12, Unit.MONTHS)),
        ),
        (
            "Danach verlängert sich der Vertrag auf unbestimmte Zeit.",
            RenewalTerms(Renewal.INDEFINITE, None),
        ),
        (
            "Nach Ablauf läuft der Vertrag auf unbestimmte Zeit weiter.",
            RenewalTerms(Renewal.INDEFINITE, None),
        ),
        (
            "Der Vertrag verlangert sich um einen Monat.",
            RenewalTerms(Renewal.FIXED, Duration(1, Unit.MONTHS)),
        ),
    ],
)
def test_renewals(written: str, expected: RenewalTerms) -> None:
    assert extract(written).renewal.value == expected


def test_a_fixed_and_an_indefinite_renewal_conflict() -> None:
    text = (
        "Der Vertrag verlängert sich um 12 Monate.\n"
        "Danach läuft er auf unbestimmte Zeit."
    )

    result = extract(text)

    assert result.renewal.status is Status.AMBIGUOUS
    assert len(result.renewal.passages) == 2


@pytest.mark.parametrize(
    ("written", "price", "interval"),
    [
        ("Monatsbeitrag: 7,49 EUR", Price(749, "EUR"), PaymentInterval.MONTHLY),
        ("Jahresbeitrag 1.234,56 €", Price(123456, "EUR"), PaymentInterval.YEARLY),
        (
            "Beitrag: 89,00 € vierteljährlich",
            Price(8900, "EUR"),
            PaymentInterval.QUARTERLY,
        ),
        (
            "Grundgebühr EUR 12,90 pro Monat",
            Price(1290, "EUR"),
            PaymentInterval.MONTHLY,
        ),
        (
            "Prämie: 45,00 Euro halbjährlich",
            Price(4500, "EUR"),
            PaymentInterval.HALF_YEARLY,
        ),
        ("Preis: 19,99 CHF / Monat", Price(1999, "CHF"), PaymentInterval.MONTHLY),
        ("Beitrag: 3,50 € wöchentlich", Price(350, "EUR"), PaymentInterval.WEEKLY),
        ("Gesamtbeitrag: 120,00 EUR", Price(12000, "EUR"), None),
    ],
)
def test_prices_and_their_interval(
    written: str, price: Price, interval: PaymentInterval | None
) -> None:
    result = extract(written)

    assert result.price.value == price
    assert result.payment_interval.value == interval


@pytest.mark.parametrize(
    "written",
    [
        # No currency: the app does not guess one.
        "Beitrag: 7,49",
        # Not a price of the contract.
        "Mahngebühr: 5,00 EUR",
        "Preisänderung zum 01.01.2027",
        # Unknown currency code.
        "Beitrag: 7,49 XYZ",
        # Yen have no minor units.
        "Beitrag: 7,49 JPY",
    ],
)
def test_prices_that_are_not_taken(written: str) -> None:
    assert extract(written).price.status is Status.MISSING


def test_different_prices_are_ambiguous() -> None:
    text = "Monatsbeitrag: 7,49 EUR\nab 2027 Monatsbeitrag: 8,49 EUR"

    result = extract(text)

    assert result.price.status is Status.AMBIGUOUS
    assert result.price.value is None
    # The interval agrees, so it is still found.
    assert result.payment_interval.value is PaymentInterval.MONTHLY


def test_different_intervals_are_ambiguous() -> None:
    text = "Zahlungsweise: monatlich\nZahlweise: jährlich"

    assert extract(text).payment_interval.status is Status.AMBIGUOUS


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("Vertragsnummer: VN-0000-1", "VN-0000-1"),
        ("Vertrags-Nr. 123/456", "123/456"),
        ("Versicherungsschein-Nr.: AB12345", "AB12345"),
        ("Policennummer 9988776655", "9988776655"),
    ],
)
def test_contract_numbers(written: str, expected: str) -> None:
    assert extract(written).contract_number.value == expected


@pytest.mark.parametrize(
    "written",
    [
        # A word, not a number.
        "Vertragsnummer: siehe oben",
        "Versicherungsbeginn: 01.03.2026",
    ],
)
def test_text_that_is_no_contract_number(written: str) -> None:
    assert extract(written).contract_number.status is Status.MISSING


def test_labels_ignore_case_and_line_breaks() -> None:
    text = "VERTRAGSBEGINN:\n01.03.2026\nKÜNDIGUNGSFRIST:\n3 MONATE"

    result = extract(text)

    assert result.start_date.value == date(2026, 3, 1)
    assert result.notice_period.value == Duration(3, Unit.MONTHS)


def test_text_beyond_the_bound_is_not_read() -> None:
    filler = "x" * CONTRACT_DOCUMENT_MAX_CHARS

    result = extract(f"{filler}\nVertragsbeginn: 01.03.2026")

    assert result.start_date.status is Status.MISSING


def test_many_conflicting_values_keep_a_bounded_number_of_passages() -> None:
    text = "\n".join(f"Vertragsbeginn: {day:02d}.03.2026" for day in range(1, 29))

    result = extract(text)

    assert result.start_date.status is Status.AMBIGUOUS
    assert 2 <= len(result.start_date.passages) <= 5


def test_a_long_text_without_labels_is_read_quickly() -> None:
    # No pattern may backtrack badly on long runs of digits, spaces, or words.
    text = ("1" * 5000 + " " * 5000 + "Beitrag " * 5000)[:CONTRACT_DOCUMENT_MAX_CHARS]

    result = extract(text)

    assert result.price.status is Status.MISSING
