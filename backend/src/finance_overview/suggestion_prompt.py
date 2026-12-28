"""What the local model is asked: payees, categories, and the text; no database.

The model learns the payee, the purpose, and the direction, but no amounts,
dates, or accounts. IBANs and long numbers are taken out: they say nothing about
a category.
"""

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from finance_overview.config import (
    LOCAL_MODEL_MAX_CATEGORY_CHARS,
    LOCAL_MODEL_MAX_PAYEE_CHARS,
    LOCAL_MODEL_MAX_PURPOSE_CHARS,
)
from finance_overview.recurrence import merchant_of
from finance_overview.storage.database import fold_text

UNKNOWN = "unklar"
# Digits with spaces or line breaks anywhere, or groups of four that may hold
# letters, as in some countries.
_IBAN = re.compile(
    r"\b[A-Z]{2}\s?\d(?:\s?\d){12,}"
    r"|\b[A-Z]{2}\s?\d{2}\s?[A-Z0-9]{4}(?:\s?(?=[A-Z]*\d)[A-Z0-9]{4}){2,}",
    re.IGNORECASE,
)
# Customer numbers, references, and dates.
_MAX_DIGITS_PER_WORD = 4


class TooManyCategories(Exception):
    """The list of categories does not fit into one question."""


@dataclass(frozen=True)
class CategoryName:
    id: int
    name: str
    parent_id: int | None


@dataclass(frozen=True)
class Payee:
    """What all transactions of one payee and direction are asked as."""

    name: str
    purpose: str
    income: bool


@dataclass(frozen=True)
class PayeeKey:
    text: str
    income: bool


def key_of(
    counterparty: str | None, purpose: str | None, amount_minor: int
) -> PayeeKey | None:
    """What transactions are grouped by; None if no text describes them."""
    first_line = (purpose or "").strip().split("\n")[0]
    text = merchant_of(purpose) or (counterparty or "").strip() or first_line
    folded = fold_text(" ".join(text.split()))
    return PayeeKey(folded, amount_minor > 0) if folded else None


def payee_of(
    counterparty: str | None, purpose: str | None, amount_minor: int
) -> Payee | None:
    """The payee as the model may see it; None if nothing is left to go by."""
    merchant = merchant_of(purpose)
    payee = Payee(
        name=_presentable(merchant or counterparty, LOCAL_MODEL_MAX_PAYEE_CHARS),
        # The purpose only repeats the merchant between the service's own words.
        purpose=(
            "" if merchant else _presentable(purpose, LOCAL_MODEL_MAX_PURPOSE_CHARS)
        ),
        income=amount_minor > 0,
    )
    return payee if payee.name or payee.purpose else None


def _presentable(text: str | None, limit: int) -> str:
    without_ibans = _IBAN.sub(" ", " ".join((text or "").split()))
    words = (
        word
        for word in without_ibans.split()
        if sum(c.isdigit() for c in word) <= _MAX_DIGITS_PER_WORD
    )
    return " ".join(words)[:limit].strip()


def labels_of(categories: Sequence[CategoryName]) -> dict[str, int]:
    """The categories to choose from, by a name that is clear on its own.

    As in the app, a top-level category with subcategories is not offered.
    """
    names = {category.id: category.name for category in categories}
    parents = {category.parent_id for category in categories}
    leaves = [category for category in categories if category.id not in parents]
    uses = Counter(category.name for category in leaves)
    labels: dict[str, int] = {}
    for leaf in leaves:
        label = leaf.name
        if uses[label] > 1 and leaf.parent_id is not None:
            label = f"{names[leaf.parent_id]} > {label}"
        if label != UNKNOWN:
            labels.setdefault(label, leaf.id)
    return labels


def prompt_for(payees: Iterable[Payee], labels: Iterable[str]) -> str:
    choices = ", ".join([*labels, UNKNOWN])
    if len(choices) > LOCAL_MODEL_MAX_CATEGORY_CHARS:
        raise TooManyCategories
    entries = "\n".join(
        f"{number}. {'Einnahme' if payee.income else 'Ausgabe'}"
        f" | {payee.name or '-'} | {payee.purpose or '-'}"
        for number, payee in enumerate(payees, start=1)
    )
    # The categories come first and stay the same, so that the model reads them
    # only once per run.
    return (
        "Welche Kategorie passt zu jedem Bankumsatz"
        " (Richtung | Empfänger oder Absender | Zweck)?"
        " Wähle die wahrscheinlichste."
        f" '{UNKNOWN}' nur, wenn der Text keinen Hinweis gibt.\n"
        f"Kategorien: {choices}\n{entries}"
    )
