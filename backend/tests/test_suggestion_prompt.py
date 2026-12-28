"""What the local model learns about a transaction, with invented data."""

import pytest

from finance_overview.suggestion_prompt import (
    CategoryName,
    TooManyCategories,
    key_of,
    labels_of,
    payee_of,
    prompt_for,
)

PAYPAL = "PP.1234.PP . Muster Schuhe, Ihr Einkauf bei Muster Schuhe EREF+1"


@pytest.mark.parametrize(
    "iban",
    [
        "DE89370400440532013000",
        "DE89 3704 0044 0532 0130 00",
        "de89 3704 0044 0532 0130 00",
        "DE89 37\n04 0044 0532 0130 00",
        "GB29 NWBK 6016 1331 9268 19",
        "FR1420041010050500013M02606",
    ],
)
def test_takes_out_ibans(iban: str) -> None:
    payee = payee_of("Vermieter", f"Miete {iban} Wohnung", -1)

    assert payee is not None
    left = payee.purpose.split()
    assert left[0] == "Miete" and left[-1] == "Wohnung"
    # At most a short remainder that identifies nothing.
    assert sum(c.isdigit() for c in payee.purpose) <= 2


def test_takes_out_long_numbers_and_keeps_short_ones() -> None:
    payee = payee_of("Kasse 12", "Kunde 1234567 Abschlag 03 vom 01.02.2026", -1)

    assert payee is not None
    assert payee.name == "Kasse 12"
    assert payee.purpose == "Kunde Abschlag 03 vom"


def test_bounds_the_text() -> None:
    payee = payee_of("n" * 500, "p " * 500, -1)

    assert payee is not None
    assert len(payee.name) == 80
    assert len(payee.purpose) <= 140


def test_a_payment_service_is_asked_by_merchant() -> None:
    payee = payee_of("Bezahldienst", PAYPAL, -1)

    assert payee is not None
    assert (payee.name, payee.purpose) == ("Muster Schuhe", "")
    other = PAYPAL.replace("Muster Schuhe", "Muster Hosen")
    assert key_of("Bezahldienst", PAYPAL, -1) != key_of("Bezahldienst", other, -1)


def test_groups_by_payee_and_direction() -> None:
    key = key_of("Laden  Muster", "eins", -1)

    assert key == key_of("LADEN Muster", "zwei", -500)
    assert key != key_of("Laden Muster", "eins", 1)
    assert key_of(None, "Nur Zweck\nmehr", -1) == key_of("", "nur zweck", -1)
    assert key_of(None, " ", -1) is None
    assert payee_of(None, "123456789", -1) is None


def test_labels_are_the_most_specific_and_unambiguous() -> None:
    labels = labels_of(
        [
            CategoryName(1, "Lebensmittel", None),
            CategoryName(2, "Internet", 1),
            CategoryName(3, "Wohnen", None),
            CategoryName(4, "Internet", 3),
            CategoryName(5, "Miete", 3),
            CategoryName(6, "Tiere", None),
            CategoryName(7, "unklar", None),
        ]
    )

    assert labels == {
        "Lebensmittel > Internet": 2,
        "Wohnen > Internet": 4,
        "Miete": 5,
        "Tiere": 6,
    }


def test_refuses_more_categories_than_fit() -> None:
    with pytest.raises(TooManyCategories):
        prompt_for([], [f"Kategorie {n} " + "x" * 80 for n in range(100)])
