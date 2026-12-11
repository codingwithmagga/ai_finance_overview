"""Rules that suggest Paperless documents for a transaction, without network."""

from dataclasses import replace
from datetime import date

import pytest

from finance_overview.receipt_matching import (
    Candidate,
    Criterion,
    Facts,
    Level,
    Strength,
    amount_search_text,
    evaluate,
    find_amount,
    name_key,
    name_words,
    names_match,
    rank,
)

REFERENCE = date(2026, 3, 10)


def facts(**changes: object) -> Facts:
    values: dict[str, object] = {
        "amounts": ((4999, "EUR"),),
        "counterparty": "Erfundener Laden GmbH",
        "reference_date": REFERENCE,
        "window_days": 14,
        "remembered_correspondents": frozenset(),
        "excluded_tags": frozenset(),
        "excluded_document_types": frozenset(),
    }
    return Facts(**(values | changes))  # type: ignore[arg-type]


def candidate(**changes: object) -> Candidate:
    values: dict[str, object] = {
        "id": 7,
        "title": "Rechnung 2026-031",
        "created": date(2026, 3, 8),
        "correspondent_id": 3,
        "correspondent_name": "Erfundener Laden",
        "document_type_id": None,
        "tag_ids": (),
        "content": "Erfundener Laden\nSumme: 49,99 EUR\nVielen Dank",
    }
    return Candidate(**(values | changes))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("minor", "currency", "text", "strength"),
    [
        (4999, "EUR", "Summe 49,99 EUR", Strength.STRONG),
        (4999, "EUR", "Total: 49.99 EUR", Strength.WEAK),
        (123456, "EUR", "Gesamt 1.234,56 €", Strength.STRONG),
        (123456, "EUR", "Gesamt 1234,56 €", Strength.STRONG),
        (123456, "EUR", "Total 1,234.56", Strength.WEAK),
        (123456, "EUR", "Total 1234.56", Strength.WEAK),
        (4999, "EUR", "Gutschrift -49,99", Strength.STRONG),
        (4999, "EUR", "(49,99)", Strength.STRONG),
        (4999, "EUR", "Betrag:49,99.", Strength.STRONG),
        (1500, "JPY", "合計 1.500 円", Strength.STRONG),
        (1500, "JPY", "Total 1,500 JPY", Strength.WEAK),
        (12345, "KWD", "12,345 KWD", Strength.STRONG),
        (100000000, "EUR", "1.000.000,00", Strength.STRONG),
    ],
)
def test_finds_the_amount(
    minor: int, currency: str, text: str, strength: Strength
) -> None:
    found = find_amount(text, minor, currency)

    assert found is not None
    assert found.strength is strength


@pytest.mark.parametrize(
    "text",
    [
        "Summe 149,99 EUR",
        "Summe 49,999 EUR",
        "Summe 1.049,99 EUR",
        "Summe 49,99,5",
        "Konto 12349,991",
        "Summe 49 99",
        "Summe 4999",
        "",
    ],
)
def test_ignores_amounts_inside_larger_numbers(text: str) -> None:
    assert find_amount(text, 4999, "EUR") is None


def test_prefers_the_german_notation_when_both_appear() -> None:
    found = find_amount("Total 49.99, also 49,99", 4999, "EUR")

    assert found is not None
    assert found.strength is Strength.STRONG
    assert found.start == len("Total 49.99, also ")


def test_negative_amounts_are_compared_by_their_absolute_value() -> None:
    assert find_amount("Summe 49,99", -4999, "EUR") is not None


@pytest.mark.parametrize(
    ("minor", "currency", "text"),
    [
        (4999, "EUR", "49,99"),
        (123456, "EUR", "234,56"),
        (100000000, "EUR", "000,00"),
        (1500, "JPY", "500"),
        (-4999, "EUR", "49,99"),
    ],
)
def test_search_text_covers_both_german_forms(
    minor: int, currency: str, text: str
) -> None:
    assert amount_search_text(minor, currency) == text


@pytest.mark.parametrize(
    ("name", "words"),
    [
        ("Erfundener Laden GmbH", ("erfundener", "laden")),
        ("ERFUNDENER-LADEN gmbh & Co. KG", ("erfundener", "laden")),
        ("Café Größe AG", ("cafe", "grosse")),
        ("Verein der Beispiele e. V.", ("verein", "der", "beispiele")),
        ("Verein der Beispiele e.V.", ("verein", "der", "beispiele")),
        ("Example Ltd.", ("example",)),
        ("Example, Inc.", ("example",)),
        ("Beispiel SE", ("beispiel",)),
        ("GmbH", ()),
        ("", ()),
    ],
)
def test_normalizes_names(name: str, words: tuple[str, ...]) -> None:
    assert name_words(name) == words


def test_the_key_of_a_name_ignores_legal_forms_and_case() -> None:
    assert name_key("Erfundener Laden GmbH") == name_key("erfundener laden")
    assert name_key("GmbH") is None


@pytest.mark.parametrize(
    ("first", "second", "matches"),
    [
        ("Erfundener Laden GmbH", "erfundener laden", True),
        ("Erfundener Laden Filiale 12", "Erfundener Laden", True),
        ("Laden", "Erfundener Laden", True),
        ("Erfundener Laden", "Anderer Laden", False),
        ("Erfundener Laden", "GmbH", False),
        ("", "Erfundener Laden", False),
    ],
)
def test_compares_names_by_their_words(first: str, second: str, matches: bool) -> None:
    assert names_match(first, second) is matches


def test_amount_counterparty_and_date_rank_first() -> None:
    suggestion = evaluate(candidate(), facts())

    assert suggestion is not None
    assert suggestion.level is Level.AMOUNT_COUNTERPARTY_DATE
    assert suggestion.criteria == (Criterion.AMOUNT, Criterion.CORRESPONDENT)
    assert suggestion.passage == "Erfundener Laden Summe: 49,99 EUR Vielen Dank"
    assert suggestion.distance_days == 2


def test_amount_and_date_without_a_matching_counterparty() -> None:
    suggestion = evaluate(candidate(correspondent_name="Anderer Laden"), facts())

    assert suggestion is not None
    assert suggestion.level is Level.AMOUNT_DATE
    assert suggestion.criteria == (Criterion.AMOUNT,)


def test_counterparty_and_date_without_the_amount_is_possible() -> None:
    suggestion = evaluate(candidate(content="Erfundener Laden, Summe 12,00"), facts())

    assert suggestion is not None
    assert suggestion.level is Level.POSSIBLE
    assert suggestion.criteria == (Criterion.CORRESPONDENT,)
    assert suggestion.passage is None


def test_a_date_alone_is_never_a_suggestion() -> None:
    lonely = candidate(correspondent_name="Anderer Laden", content="Summe 12,00")

    assert evaluate(lonely, facts()) is None


@pytest.mark.parametrize("created", [date(2026, 2, 23), date(2026, 3, 25), None])
def test_documents_outside_the_window_are_not_suggested(created: date | None) -> None:
    assert evaluate(candidate(created=created), facts()) is None


@pytest.mark.parametrize("created", [date(2026, 2, 24), date(2026, 3, 24)])
def test_the_window_includes_its_last_days(created: date) -> None:
    assert evaluate(candidate(created=created), facts()) is not None


def test_a_wider_window_reaches_earlier_documents() -> None:
    early = candidate(created=date(2026, 1, 30))

    assert evaluate(early, facts()) is None
    assert evaluate(early, facts(window_days=45)) is not None


def test_excluded_tags_and_document_types_are_never_suggested() -> None:
    statement = candidate(tag_ids=(4, 9), document_type_id=2)

    assert evaluate(statement, facts(excluded_tags=frozenset({9}))) is None
    assert evaluate(statement, facts(excluded_document_types=frozenset({2}))) is None
    assert evaluate(statement, facts(excluded_tags=frozenset({5}))) is not None


def test_a_name_in_the_text_is_a_weaker_counterparty_match() -> None:
    suggestion = evaluate(
        candidate(correspondent_id=None, correspondent_name=None), facts()
    )

    assert suggestion is not None
    assert suggestion.level is Level.AMOUNT_COUNTERPARTY_DATE
    assert suggestion.criteria == (Criterion.AMOUNT, Criterion.NAME_IN_TEXT)


def test_a_name_in_the_text_counts_only_without_a_correspondent() -> None:
    other = candidate(correspondent_name="Anderer Laden")

    suggestion = evaluate(other, facts())

    assert suggestion is not None
    assert suggestion.criteria == (Criterion.AMOUNT,)


def test_a_remembered_correspondent_counts_despite_another_name() -> None:
    renamed = candidate(correspondent_name="Ganz anderer Name")

    suggestion = evaluate(renamed, facts(remembered_correspondents=frozenset({3})))

    assert suggestion is not None
    assert suggestion.criteria == (Criterion.AMOUNT, Criterion.REMEMBERED)


def test_english_notation_is_marked_as_weaker() -> None:
    suggestion = evaluate(candidate(content="Erfundener Laden total 49.99"), facts())

    assert suggestion is not None
    assert suggestion.criteria == (Criterion.AMOUNT_ENGLISH, Criterion.CORRESPONDENT)


def test_the_original_amount_of_a_card_payment_counts() -> None:
    card = facts(amounts=((4612, "EUR"), (4999, "USD")))

    suggestion = evaluate(candidate(content="Total USD 49.99, thanks"), card)

    assert suggestion is not None
    assert suggestion.criteria == (Criterion.ORIGINAL_AMOUNT, Criterion.CORRESPONDENT)
    assert suggestion.level is Level.AMOUNT_COUNTERPARTY_DATE


def test_the_passage_is_bounded_and_on_one_line() -> None:
    text = "x" * 500 + "\n\tSumme 49,99\n" + "y" * 500

    suggestion = evaluate(candidate(content=text), facts())

    assert suggestion is not None
    assert suggestion.passage is not None
    assert "49,99" in suggestion.passage
    assert "\n" not in suggestion.passage
    assert len(suggestion.passage) < 160


def test_ranking_order() -> None:
    weak_amount = evaluate(candidate(id=1, content="Erfundener Laden 49.99"), facts())
    possible = evaluate(candidate(id=2, content="Erfundener Laden"), facts())
    amount_only = evaluate(candidate(id=3, correspondent_name="Anderer"), facts())
    best = evaluate(candidate(id=4), facts())
    farther = evaluate(candidate(id=5, created=date(2026, 3, 1)), facts())
    by_name = evaluate(
        candidate(id=6, correspondent_id=None, correspondent_name=None), facts()
    )
    remembered = evaluate(
        candidate(id=8, correspondent_name="Neu", created=date(2026, 3, 1)),
        facts(remembered_correspondents=frozenset({3})),
    )
    found = [weak_amount, possible, amount_only, best, farther, by_name, remembered]

    ranked = rank([s for s in found if s is not None])

    assert [s.document_id for s in ranked] == [8, 4, 5, 6, 1, 3, 2]


def test_a_closer_date_wins_a_tie_also_before_the_reference() -> None:
    after = evaluate(candidate(id=1, created=date(2026, 3, 13)), facts())
    before = evaluate(candidate(id=2, created=date(2026, 3, 9)), facts())

    ranked = rank([s for s in (after, before) if s is not None])

    assert [s.document_id for s in ranked] == [2, 1]


def test_a_transaction_without_a_counterparty_matches_by_amount() -> None:
    suggestion = evaluate(candidate(), facts(counterparty=None))

    assert suggestion is not None
    assert suggestion.level is Level.AMOUNT_DATE


def test_candidates_are_values() -> None:
    first = candidate()

    assert replace(first, id=8) != first
