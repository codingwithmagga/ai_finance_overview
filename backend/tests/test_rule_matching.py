"""Rule conditions, independent of the database."""

import pytest
from pydantic import TypeAdapter, ValidationError

from finance_overview.rule_matching import (
    Conditions,
    Facts,
    Rule,
    first_matching_rule,
    matches,
)

CONDITIONS = TypeAdapter(Conditions)


def facts(**changes: object) -> Facts:
    values = {
        "account_id": 1,
        "amount_minor": -1990,
        "currency": "EUR",
        "counterparty_name": "Müller & Söhne GmbH",
        "counterparty_iban": "DE00 0000 0000 0000 0001 23",
        "purpose": "Rechnung 42\nVielen Dank",
        "creditor_id": "DE00ZZZ00000000001",
    }
    return Facts(**(values | changes))


def conditions(*raw: dict) -> list:
    return CONDITIONS.validate_python(list(raw))


def text(field: str, operator: str, value: str) -> dict:
    return {"field": field, "operator": operator, "value": value}


@pytest.mark.parametrize(
    ("field", "operator", "value", "expected"),
    [
        ("counterparty", "contains", "söhne", True),
        ("counterparty", "contains", "SÖHNE", True),
        ("counterparty", "contains", "soehne", False),
        ("counterparty", "contains", "müller & söhne gmbh", True),
        ("counterparty", "equals", "müller & söhne gmbh", True),
        ("counterparty", "equals", "müller", False),
        ("counterparty", "starts_with", "MÜLLER", True),
        ("counterparty", "starts_with", "söhne", False),
        ("purpose", "contains", "vielen dank", True),
        ("purpose", "starts_with", "rechnung", True),
        ("iban", "equals", "de00000000000000000123", True),
        ("iban", "equals", "DE00 0000 0000 0000 0001 23", True),
        ("iban", "starts_with", "de0000", True),
        ("iban", "equals", "DE00", False),
        ("creditor_id", "equals", "de00zzz00000000001", True),
        ("creditor_id", "contains", "ZZZ", True),
    ],
)
def test_text_conditions_ignore_case_and_spaces_but_not_umlauts(
    field: str, operator: str, value: str, expected: bool
) -> None:
    assert matches(conditions(text(field, operator, value)), facts()) is expected


def test_composed_umlauts_equal_decomposed_ones() -> None:
    decomposed = "Müller"

    assert matches(conditions(text("counterparty", "starts_with", decomposed)), facts())


@pytest.mark.parametrize("field", ["counterparty", "purpose", "iban", "creditor_id"])
def test_a_missing_value_never_matches(field: str) -> None:
    empty = facts(
        counterparty_name=None, counterparty_iban=None, purpose=None, creditor_id=None
    )

    assert not matches(conditions(text(field, "contains", "a")), empty)


def test_all_conditions_have_to_hold() -> None:
    both = conditions(
        text("counterparty", "contains", "müller"),
        text("purpose", "contains", "rechnung"),
    )
    wrong = conditions(
        text("counterparty", "contains", "müller"),
        text("purpose", "contains", "mahnung"),
    )

    assert matches(both, facts())
    assert not matches(wrong, facts())


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        ({"currency": "EUR", "min_amount": "19.90"}, True),
        ({"currency": "EUR", "min_amount": "19.91"}, False),
        ({"currency": "EUR", "max_amount": "19.90"}, True),
        ({"currency": "EUR", "max_amount": "19.89"}, False),
        ({"currency": "EUR", "min_amount": "10", "max_amount": "20"}, True),
        ({"currency": "USD", "min_amount": "10"}, False),
    ],
)
def test_amount_compares_the_size_in_the_same_currency(
    condition: dict, expected: bool
) -> None:
    assert matches(conditions({"field": "amount", **condition}), facts()) is expected


def test_amount_ignores_the_sign() -> None:
    condition = conditions({"field": "amount", "currency": "EUR", "min_amount": "10"})

    assert matches(condition, facts(amount_minor=1990))
    assert matches(condition, facts(amount_minor=-1990))


@pytest.mark.parametrize(
    ("condition", "amount_minor", "expected"),
    [
        ({"field": "direction", "direction": "expense"}, -1, True),
        ({"field": "direction", "direction": "expense"}, 1, False),
        ({"field": "direction", "direction": "income"}, 1, True),
        ({"field": "direction", "direction": "income"}, -1, False),
        ({"field": "account", "account_id": 1}, -1, True),
        ({"field": "account", "account_id": 2}, -1, False),
    ],
)
def test_direction_and_account(
    condition: dict, amount_minor: int, expected: bool
) -> None:
    assert matches(conditions(condition), facts(amount_minor=amount_minor)) is expected


@pytest.mark.parametrize(
    "raw",
    [
        [],
        [text("counterparty", "contains", "")],
        [text("counterparty", "contains", "   ")],
        [text("counterparty", "matches", "a.*")],
        [text("counterparty", "contains", "a" * 201)],
        [text("counterparty", "contains", "a\x00b")],
        [text("note", "contains", "a")],
        [{"field": "amount", "currency": "EUR"}],
        [{"field": "amount", "currency": "XXX", "min_amount": "1"}],
        [{"field": "amount", "currency": "EUR", "min_amount": "-1"}],
        [{"field": "amount", "currency": "EUR", "min_amount": "1.234"}],
        [{"field": "amount", "currency": "EUR", "min_amount": "1e3"}],
        [{"field": "amount", "currency": "EUR", "min_amount": "5", "max_amount": "4"}],
        [{"field": "direction", "direction": "sideways"}],
        [{"field": "account", "account_id": 0}],
        [{"field": "account", "account_id": 1, "extra": 1}],
        [text("counterparty", "contains", "a")] * 11,
    ],
)
def test_invalid_conditions_are_refused(raw: list[dict]) -> None:
    with pytest.raises(ValidationError):
        CONDITIONS.validate_python(raw)


def test_text_values_are_stored_trimmed() -> None:
    (condition,) = conditions(text("counterparty", "contains", "  müller "))

    assert condition.value == "müller"


def test_amounts_are_stored_in_a_canonical_form() -> None:
    (condition,) = conditions(
        {"field": "amount", "currency": "EUR", "min_amount": "010.5"}
    )

    assert condition.min_amount == "10.50"


def test_first_matching_rule_wins_and_disabled_rules_are_skipped() -> None:
    contains_mueller = conditions(text("counterparty", "contains", "müller"))
    expense = conditions({"field": "direction", "direction": "expense"})
    rules = [
        Rule(
            id=1,
            category_id=10,
            conditions=conditions(text("purpose", "contains", "x")),
        ),
        Rule(id=2, category_id=20, conditions=contains_mueller, enabled=False),
        Rule(id=3, category_id=30, conditions=expense),
        Rule(id=4, category_id=40, conditions=contains_mueller),
    ]

    chosen = first_matching_rule(rules, facts())

    assert chosen is not None
    assert (chosen.id, chosen.category_id) == (3, 30)


def test_no_matching_rule_gives_nothing() -> None:
    rules = [
        Rule(
            id=1, category_id=10, conditions=conditions(text("purpose", "equals", "x"))
        )
    ]

    assert first_matching_rule(rules, facts()) is None
