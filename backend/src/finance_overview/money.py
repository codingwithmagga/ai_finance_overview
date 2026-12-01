"""Money as an integer number of minor units of one currency, never a float."""

import re
from dataclasses import dataclass
from decimal import Decimal

# The largest integer that JSON and the browser represent exactly.
MAX_AMOUNT_MINOR = 2**53 - 1
MAX_AMOUNT_LENGTH = 40
AMOUNT_PATTERN = re.compile(r"[+-]?[0-9]+(\.[0-9]+)?")

# Decimal places according to ISO 4217. A currency that is missing here is
# rejected; guessing its decimal places could shift amounts.
CURRENCY_EXPONENTS = {
    **dict.fromkeys(
        (
            "AED", "AUD", "BGN", "BRL", "CAD", "CHF", "CNY", "CZK", "DKK", "EGP",
            "EUR", "GBP", "HKD", "HUF", "IDR", "ILS", "INR", "MAD", "MXN", "MYR",
            "NOK", "NZD", "PHP", "PLN", "RON", "RSD", "SAR", "SEK", "SGD", "THB",
            "TRY", "USD", "ZAR",
        ),
        2,
    ),
    **dict.fromkeys(("CLP", "ISK", "JPY", "KRW", "VND"), 0),
    **dict.fromkeys(("BHD", "JOD", "KWD", "OMR", "TND"), 3),
}  # fmt: skip


# The messages never repeat the rejected value: it is private data.
class InvalidAmount(ValueError):
    def __init__(self) -> None:
        super().__init__("Amount is not an exact, supported number of minor units")


class InvalidCurrency(ValueError):
    def __init__(self) -> None:
        super().__init__("Unsupported currency")


@dataclass(frozen=True)
class Money:
    amount_minor: int
    currency: str

    def __post_init__(self) -> None:
        if self.currency not in CURRENCY_EXPONENTS:
            raise InvalidCurrency
        # type() rather than isinstance(): bool is a subclass of int.
        if type(self.amount_minor) is not int:
            raise InvalidAmount
        if abs(self.amount_minor) > MAX_AMOUNT_MINOR:
            raise InvalidAmount


def parse_amount(text: str, currency: str) -> Money:
    """Parse a decimal number such as "-12.34" without losing precision.

    Parsers of localized formats convert to this notation first.
    """
    if currency not in CURRENCY_EXPONENTS:
        raise InvalidCurrency
    if len(text) > MAX_AMOUNT_LENGTH or not AMOUNT_PATTERN.fullmatch(text):
        raise InvalidAmount
    # A ratio of integers: Decimal arithmetic would round long numbers.
    numerator, denominator = Decimal(text).as_integer_ratio()
    minor, remainder = divmod(
        numerator * 10 ** CURRENCY_EXPONENTS[currency], denominator
    )
    if remainder:
        raise InvalidAmount
    return Money(minor, currency)
