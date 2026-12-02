"""The amount of a credit card purchase in the currency it was made in."""

from finance_overview.money import Money
from finance_overview.statements import ParsedTransaction
from finance_overview.storage.models import Transaction


def original_amount_of(source: object) -> Money | None:
    """The original amount of an incoming entry or a stored transaction."""
    if isinstance(source, ParsedTransaction):
        return source.original_amount
    if isinstance(source, Transaction) and source.original_amount_minor is not None:
        assert source.original_currency is not None  # noqa: S101 - set in pairs
        return Money(source.original_amount_minor, source.original_currency)
    return None
