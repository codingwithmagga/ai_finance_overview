import pytest

from finance_overview.money import (
    MAX_AMOUNT_MINOR,
    InvalidAmount,
    InvalidCurrency,
    Money,
    parse_amount,
)


@pytest.mark.parametrize(
    ("text", "currency", "minor"),
    [
        ("0", "EUR", 0),
        ("-0.00", "EUR", 0),
        ("12.34", "EUR", 1234),
        ("-12.34", "EUR", -1234),
        ("+7", "EUR", 700),
        ("0.1", "EUR", 10),
        # Binary floating point would give 28.999999999999996.
        ("0.29", "EUR", 29),
        # Trailing zeros do not change the value.
        ("12.34000", "EUR", 1234),
        ("1500", "JPY", 1500),
        ("1500.0", "JPY", 1500),
        ("-1.234", "KWD", -1234),
        ("90071992547409.91", "EUR", MAX_AMOUNT_MINOR),
        ("-90071992547409.91", "EUR", -MAX_AMOUNT_MINOR),
    ],
)
def test_amounts_are_parsed_exactly(text: str, currency: str, minor: int) -> None:
    assert parse_amount(text, currency) == Money(minor, currency)


@pytest.mark.parametrize(
    ("text", "currency"),
    [
        ("0.001", "EUR"),
        ("-12.345", "EUR"),
        # Beyond the default precision of Decimal arithmetic.
        ("1.00000000000000000000000000000001", "EUR"),
        ("1.5", "JPY"),
        ("0.0001", "KWD"),
    ],
)
def test_unsupported_precision_is_rejected(text: str, currency: str) -> None:
    with pytest.raises(InvalidAmount):
        parse_amount(text, currency)


@pytest.mark.parametrize(
    "text",
    ["90071992547409.92", "-90071992547409.92", "9" * 30, "0" * 10_000 + "1"],
)
def test_too_large_amounts_are_rejected(text: str) -> None:
    with pytest.raises(InvalidAmount):
        parse_amount(text, "EUR")


@pytest.mark.parametrize(
    "text",
    [
        "",
        " 1",
        "1 ",
        "1\n",
        "1,50",
        "1.234,56",
        "1_000",
        "1e3",
        ".5",
        "5.",
        "--1",
        "NaN",
        "Infinity",
        "abc",
        "١",
    ],
)
def test_other_notations_are_rejected(text: str) -> None:
    with pytest.raises(InvalidAmount):
        parse_amount(text, "EUR")


@pytest.mark.parametrize("currency", ["", "eur", "EU", "EURO", "XXX", "€", " EUR"])
def test_unknown_currencies_are_rejected(currency: str) -> None:
    with pytest.raises(InvalidCurrency):
        parse_amount("1", currency)
    with pytest.raises(InvalidCurrency):
        Money(1, currency)


@pytest.mark.parametrize("minor", [1.0, 1.5, True, "1", None, MAX_AMOUNT_MINOR + 1])
def test_money_holds_only_integers_in_range(minor: object) -> None:
    with pytest.raises(InvalidAmount):
        Money(minor, "EUR")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("text", "currency"), [("-4711.999", "EUR"), ("4711,99", "EUR"), ("1", "ZZZ")]
)
def test_errors_repeat_no_values(text: str, currency: str) -> None:
    with pytest.raises(ValueError) as failure:
        parse_amount(text, currency)

    assert "4711" not in str(failure.value)
    assert "ZZZ" not in str(failure.value)
    assert failure.value.__cause__ is None
