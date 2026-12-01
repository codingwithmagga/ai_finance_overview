from collections.abc import Sequence
from datetime import date

import pytest

from finance_overview.matching import (
    Classification,
    Known,
    Match,
    Sighting,
    match_transactions,
)
from finance_overview.money import Money
from finance_overview.statements import ParsedTransaction, TransactionStatus

FORMAT = "camt.052"
OTHER_FORMAT = "invented-csv"
NEW = Classification.NEW
PRESENT = Classification.PRESENT
UNCERTAIN = Classification.UNCERTAIN


def record(
    position: int = 0,
    *,
    cents: int = -420,
    currency: str = "EUR",
    day: int | None = 5,
    status: TransactionStatus = TransactionStatus.BOOKED,
    name: str | None = "Bäckerei Körnchen",
    iban: str | None = None,
    purpose: str | None = "Kartenzahlung",
    end_to_end: str | None = None,
    reference: str | None = None,
) -> ParsedTransaction:
    return ParsedTransaction(
        position=position,
        status=status,
        amount=Money(cents, currency),
        reversal=False,
        booking_date=None if day is None else date(2026, 1, day),
        counterparty_name=name,
        counterparty_iban=iban,
        purpose=purpose,
        end_to_end_reference=end_to_end,
        bank_reference=reference,
    )


def known(id_: int, *seen: ParsedTransaction, format_: str = FORMAT) -> Known:
    return Known(id_, tuple(Sighting(format_, one) for one in seen or [record()]))


def match(
    incoming: Sequence[ParsedTransaction],
    existing: Sequence[Known] = (),
    format_: str = FORMAT,
) -> list[Match]:
    return match_transactions(incoming, existing, format_)


def outcomes(matches: list[Match]) -> list[tuple[Classification, int | None]]:
    return [(one.classification, one.match_id) for one in matches]


def test_everything_is_new_in_an_empty_account() -> None:
    assert outcomes(match([record(0), record(1)])) == [(NEW, None), (NEW, None)]


def test_known_transaction_is_present() -> None:
    assert outcomes(match([record()], [known(7)])) == [(PRESENT, 7)]


@pytest.mark.parametrize(
    ("held", "stored", "expected_new"),
    [(2, 2, 0), (3, 2, 1), (1, 2, 0), (2, 0, 2)],
)
def test_identical_transactions_are_counted(
    held: int, stored: int, expected_new: int
) -> None:
    incoming = [record(position) for position in range(held)]
    existing = [known(number) for number in range(stored)]

    matches = match(incoming, existing)

    found = [one.match_id for one in matches if one.classification is PRESENT]
    assert len(found) == len(set(found)) == held - expected_new
    assert sum(one.classification is NEW for one in matches) == expected_new


def test_pending_transactions_are_not_matched() -> None:
    pending = record(status=TransactionStatus.PENDING, day=None)

    matches = match([pending], [known(1)])

    assert outcomes(matches) == [(Classification.PENDING, None)]


@pytest.mark.parametrize(
    "changes",
    [
        {"name": "BÄCKEREI  KÖRNCHEN"},
        {"purpose": "Karten\nzahlung"},
        {"name": "Bäckerei Körnchen"},
    ],
)
def test_fingerprint_ignores_case_spacing_and_unicode_form(
    changes: dict,
) -> None:
    assert outcomes(match([record(**changes)], [known(1)])) == [(PRESENT, 1)]


def test_bank_reference_wins_over_a_different_text() -> None:
    stored = record(reference="REF-1")
    incoming = record(reference="REF-1", name="Anders", purpose="Anders")

    assert outcomes(match([incoming], [known(1, stored)])) == [(PRESENT, 1)]


def test_bank_reference_chooses_among_equal_fingerprints() -> None:
    existing = [
        known(1, record(reference="REF-1")),
        known(2, record(reference="REF-2")),
    ]
    incoming = [record(0, reference="REF-2"), record(1, reference="REF-1")]

    assert outcomes(match(incoming, existing)) == [(PRESENT, 2), (PRESENT, 1)]


def test_second_identical_purchase_with_its_own_reference_is_new() -> None:
    incoming = [record(0, reference="REF-1"), record(1, reference="REF-2")]

    matches = match(incoming, [known(1, record(reference="REF-1"))])

    assert outcomes(matches) == [(PRESENT, 1), (NEW, None)]


@pytest.mark.parametrize(
    "changes",
    [
        {"cents": -421},
        {"currency": "USD"},
        {"day": 20},
        {"iban": "DE00000000000000000009"},
    ],
)
def test_reference_of_a_different_transaction_is_uncertain(changes: dict) -> None:
    stored = record(reference="REF-1", iban="DE00000000000000000008")
    incoming = record(
        **({"reference": "REF-1", "iban": "DE00000000000000000008"} | changes)
    )

    (result,) = match([incoming], [known(1, stored)])

    assert result.classification is UNCERTAIN
    assert result.candidate_ids == (1,)


@pytest.mark.parametrize(
    "placeholder", ["NONREF", "nonref", "NOTPROVIDED", "", "  ", "0", "000-000"]
)
def test_placeholder_references_are_ignored(placeholder: str) -> None:
    stored = record(reference=placeholder, name="Erste", day=5)
    incoming = record(reference=placeholder, name="Zweite", day=20)

    assert outcomes(match([incoming], [known(1, stored)])) == [(NEW, None)]


def test_reference_repeated_in_the_file_identifies_nothing() -> None:
    incoming = [
        record(0, reference="DAY", name="Erste"),
        record(1, reference="DAY", name="Zweite"),
    ]
    existing = [known(1, record(reference="DAY", name="Zweite"))]

    assert outcomes(match(incoming, existing)) == [(NEW, None), (PRESENT, 1)]


def test_equal_fingerprint_with_another_reference_is_uncertain() -> None:
    (result,) = match(
        [record(reference="REF-2")], [known(1, record(reference="REF-1"))]
    )

    assert result.classification is UNCERTAIN
    assert result.candidate_ids == (1,)


def test_missing_reference_on_one_side_does_not_matter() -> None:
    assert outcomes(match([record()], [known(1, record(reference="R1"))])) == [
        (PRESENT, 1)
    ]


@pytest.mark.parametrize("day", [2, 5, 8])
def test_similar_transaction_from_another_format_is_uncertain(day: int) -> None:
    stored = known(1, record(name="BAECKEREI", purpose="x"), format_=OTHER_FORMAT)

    (result,) = match([record(day=day)], [stored])

    assert result.classification is UNCERTAIN
    assert result.candidate_ids == (1,)


def test_similar_transaction_far_away_is_new() -> None:
    stored = known(1, record(purpose="x"), format_=OTHER_FORMAT)

    assert outcomes(match([record(day=9)], [stored])) == [(NEW, None)]


def test_different_text_on_the_same_day_is_uncertain_in_one_format() -> None:
    (result,) = match([record(purpose="Neu")], [known(1)])

    assert result.classification is UNCERTAIN


def test_another_day_is_new_in_one_format() -> None:
    assert outcomes(match([record(day=6)], [known(1)])) == [(NEW, None)]


def test_other_counterparty_account_is_not_a_candidate() -> None:
    stored = record(iban="DE00000000000000000008", purpose="x")
    incoming = record(iban="DE00000000000000000009")

    assert outcomes(match([incoming], [known(1, stored)])) == [(NEW, None)]


def test_matched_transaction_is_no_candidate_for_another() -> None:
    incoming = [record(0, purpose="Neu"), record(1)]

    assert outcomes(match(incoming, [known(1)])) == [(NEW, None), (PRESENT, 1)]


def test_confirmed_other_wording_is_recognized_again() -> None:
    both = Known(
        1,
        (
            Sighting(OTHER_FORMAT, record(name="BAECKEREI", purpose="x")),
            Sighting(FORMAT, record()),
        ),
    )

    assert outcomes(match([record()], [both])) == [(PRESENT, 1)]


def test_own_wording_is_matched_before_a_confirmed_one() -> None:
    first = Known(
        1,
        (
            Sighting(FORMAT, record(name="Erste")),
            Sighting(OTHER_FORMAT, record(name="Zweite")),
        ),
    )
    second = known(2, record(name="Zweite"))

    matches = match(
        [record(0, name="Zweite"), record(1, name="Erste")], [first, second]
    )

    assert outcomes(matches) == [(PRESENT, 2), (PRESENT, 1)]
