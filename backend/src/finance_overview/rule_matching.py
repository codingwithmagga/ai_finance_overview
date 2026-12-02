"""Category rules: their conditions and which rule a transaction falls under.

Pure functions without a database. A rule holds simple conditions that must all
hold; there are no user-defined regular expressions. Text is compared without
regard to case, as in searches; umlauts stay distinct letters.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from finance_overview.money import (
    CURRENCY_EXPONENTS,
    InvalidAmount,
    Money,
    parse_amount,
)
from finance_overview.storage.database import fold_text

MAX_CONDITIONS = 10
MAX_CONDITION_TEXT_LENGTH = 200
MAX_ACCOUNT_ID = 2**63 - 1

TextField = Literal["counterparty", "purpose", "iban", "creditor_id"]
# Identifiers are compared without the spaces that banks and people add.
IDENTIFIER_FIELDS = {"iban", "creditor_id"}


class TextOperator(StrEnum):
    CONTAINS = "contains"
    EQUALS = "equals"
    STARTS_WITH = "starts_with"


class Direction(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


@dataclass(frozen=True)
class Facts:
    """What a rule can look at."""

    account_id: int
    amount_minor: int
    currency: str
    counterparty_name: str | None
    counterparty_iban: str | None
    purpose: str | None
    creditor_id: str | None


class TextCondition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field: TextField
    operator: TextOperator
    value: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=MAX_CONDITION_TEXT_LENGTH,
        ),
    ]

    @field_validator("value")
    @classmethod
    def _printable(cls, value: str) -> str:
        if not value.isprintable():
            raise ValueError("Control characters are not allowed")
        return value


class AmountCondition(BaseModel):
    """The size of the amount, whatever its sign, within a currency."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    field: Literal["amount"]
    currency: str
    min_amount: str | None = None
    max_amount: str | None = None

    @model_validator(mode="after")
    def _canonical(self) -> Self:
        if self.currency not in CURRENCY_EXPONENTS:
            raise ValueError("Unsupported currency")
        low, high = self.min_minor, self.max_minor
        if low is None and high is None:
            raise ValueError("An amount condition needs a bound")
        if low is not None and high is not None and low > high:
            raise ValueError("Empty amount range")
        # Stored in one notation, so that equal rules look equal.
        object.__setattr__(self, "min_amount", self._text(low))
        object.__setattr__(self, "max_amount", self._text(high))
        return self

    @property
    def min_minor(self) -> int | None:
        return self._minor(self.min_amount)

    @property
    def max_minor(self) -> int | None:
        return self._minor(self.max_amount)

    def _minor(self, value: str | None) -> int | None:
        if value is None:
            return None
        try:
            minor = parse_amount(value, self.currency).amount_minor
        except InvalidAmount:
            raise ValueError("Invalid amount") from None
        if minor < 0:
            raise ValueError("Negative amount size")
        return minor

    def _text(self, minor: int | None) -> str | None:
        if minor is None:
            return None
        exponent = CURRENCY_EXPONENTS[self.currency]
        digits = str(minor).rjust(exponent + 1, "0")
        split = len(digits) - exponent
        return f"{digits[:split]}.{digits[split:]}" if exponent else digits


class DirectionCondition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field: Literal["direction"]
    direction: Direction


class AccountCondition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field: Literal["account"]
    account_id: Annotated[int, Field(ge=1, le=MAX_ACCOUNT_ID, strict=True)]


Condition = Annotated[
    TextCondition | AmountCondition | DirectionCondition | AccountCondition,
    Field(discriminator="field"),
]
Conditions = Annotated[list[Condition], Field(min_length=1, max_length=MAX_CONDITIONS)]


@dataclass(frozen=True)
class Rule:
    id: int
    category_id: int
    conditions: Sequence[Condition]
    enabled: bool = True


def matches(conditions: Sequence[Condition], facts: Facts) -> bool:
    """Whether every condition holds."""
    return all(_holds(condition, facts) for condition in conditions)


def first_matching_rule(rules: Sequence[Rule], facts: Facts) -> Rule | None:
    """The first enabled rule, in the given order, that matches."""
    for rule in rules:
        if rule.enabled and matches(rule.conditions, facts):
            return rule
    return None


def _holds(condition: Condition, facts: Facts) -> bool:
    match condition:
        case TextCondition():
            return _text_holds(condition, facts)
        case AmountCondition():
            return _amount_holds(condition, facts)
        case DirectionCondition():
            if condition.direction is Direction.INCOME:
                return facts.amount_minor > 0
            return facts.amount_minor < 0
        case AccountCondition():
            return facts.account_id == condition.account_id


def _text_holds(condition: TextCondition, facts: Facts) -> bool:
    stated = {
        "counterparty": facts.counterparty_name,
        "purpose": facts.purpose,
        "iban": facts.counterparty_iban,
        "creditor_id": facts.creditor_id,
    }[condition.field]
    if stated is None:
        return False
    actual, wanted = fold_text(stated) or "", fold_text(condition.value) or ""
    if condition.field in IDENTIFIER_FIELDS:
        actual, wanted = "".join(actual.split()), "".join(wanted.split())
    match condition.operator:
        case TextOperator.CONTAINS:
            return wanted in actual
        case TextOperator.EQUALS:
            return wanted == actual
        case TextOperator.STARTS_WITH:
            return actual.startswith(wanted)


def _amount_holds(condition: AmountCondition, facts: Facts) -> bool:
    if facts.currency != condition.currency:
        return False
    size = abs(Money(facts.amount_minor, facts.currency).amount_minor)
    low, high = condition.min_minor, condition.max_minor
    return (low is None or size >= low) and (high is None or size <= high)
