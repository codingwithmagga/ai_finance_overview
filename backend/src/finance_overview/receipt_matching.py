"""Rules that judge whether a Paperless document may belong to a transaction.

Pure functions only: no database, no network. Every suggestion names the
criteria it met, so the user can see why a document was proposed.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from finance_overview.money import CURRENCY_EXPONENTS

# Characters shown on each side of the amount in a passage.
PASSAGE_CHARS = 60

# Legal forms carry no meaning for the comparison of names. Longer sequences
# come first, so that "GmbH & Co. KG" goes away as a whole.
LEGAL_FORMS = (
    ("gmbh", "co", "kg"),
    ("co", "kg"),
    ("e", "v"),
    ("gmbh",),
    ("ag",),
    ("se",),
    ("kg",),
    ("ev",),
    ("ltd",),
    ("inc",),
)
WORD_PATTERN = re.compile(r"[^\W_]+")


class Strength(StrEnum):
    STRONG = "strong"
    WEAK = "weak"


class Criterion(StrEnum):
    # The booked amount in German notation.
    AMOUNT = "amount"
    # The booked amount in English notation only: a weaker match.
    AMOUNT_ENGLISH = "amount_english"
    # The amount in the foreign currency of a card payment.
    ORIGINAL_AMOUNT = "original_amount"
    CORRESPONDENT = "correspondent"
    # A correspondent that the user confirmed for this counterparty before.
    REMEMBERED = "remembered"
    # The counterparty in the title or content of a document without a
    # correspondent: a weaker match.
    NAME_IN_TEXT = "name_in_text"


class Level(StrEnum):
    AMOUNT_COUNTERPARTY_DATE = "amount_counterparty_date"
    AMOUNT_DATE = "amount_date"
    POSSIBLE = "possible"


LEVEL_ORDER = {level: index for index, level in enumerate(Level)}


@dataclass(frozen=True)
class AmountMatch:
    start: int
    end: int
    strength: Strength


@dataclass(frozen=True)
class Candidate:
    """A document as Paperless returned it; its content is never stored."""

    id: int
    title: str
    created: date | None
    correspondent_id: int | None
    correspondent_name: str | None
    document_type_id: int | None
    tag_ids: tuple[int, ...]
    content: str


@dataclass(frozen=True)
class Facts:
    """What is known about the transaction, and what the user chose."""

    # The booked amount first, then the original amount of a card payment.
    amounts: tuple[tuple[int, str], ...]
    counterparty: str | None
    reference_date: date
    window_days: int
    remembered_correspondents: frozenset[int]
    excluded_tags: frozenset[int]
    excluded_document_types: frozenset[int]


@dataclass(frozen=True)
class Suggestion:
    document_id: int
    title: str
    created: date
    correspondent_name: str | None
    level: Level
    criteria: tuple[Criterion, ...]
    # The text around the amount, on one line; None without an amount.
    passage: str | None
    distance_days: int

    @property
    def sort_key(self) -> tuple[int, bool, bool, bool, int, int]:
        return (
            LEVEL_ORDER[self.level],
            Criterion.REMEMBERED not in self.criteria,
            Criterion.AMOUNT_ENGLISH in self.criteria,
            Criterion.NAME_IN_TEXT in self.criteria,
            self.distance_days,
            self.document_id,
        )


def _digits(minor: int, currency: str) -> tuple[int, str]:
    """The whole units and the decimal places of an absolute amount."""
    exponent = CURRENCY_EXPONENTS[currency]
    units, fraction = divmod(abs(minor), 10**exponent)
    return units, f"{fraction:0{exponent}d}" if exponent else ""


def _grouped(units: int, separator: str) -> str:
    return f"{units:,}".replace(",", separator)


def _notations(minor: int, currency: str) -> tuple[list[str], list[str]]:
    """German forms, with and without thousands separators, then English ones."""
    units, fraction = _digits(minor, currency)

    def forms(thousands: str, decimal: str) -> list[str]:
        tail = f"{decimal}{fraction}" if fraction else ""
        plain = f"{units}{tail}"
        grouped = f"{_grouped(units, thousands)}{tail}"
        return list(dict.fromkeys((grouped, plain)))

    german = forms(".", ",")
    english = [form for form in forms(",", ".") if form not in german]
    return german, english


def _pattern(form: str) -> re.Pattern[str]:
    # Not part of a larger number: "49,99" is not found in "149,99", "1.049,99",
    # or "49,995".
    return re.compile(rf"(?<!\d)(?<!\d[.,]){re.escape(form)}(?![.,]?\d)")


def find_amount(text: str, minor: int, currency: str) -> AmountMatch | None:
    """The first place of the absolute amount, German notation preferred."""
    german, english = _notations(minor, currency)
    for forms, strength in ((german, Strength.STRONG), (english, Strength.WEAK)):
        found = [m for form in forms if (m := _pattern(form).search(text))]
        if found:
            first = min(found, key=lambda m: m.start())
            return AmountMatch(first.start(), first.end(), strength)
    return None


def amount_search_text(minor: int, currency: str) -> str:
    """What a substring search in Paperless asks for.

    Without the thousands it matches "1.234,56" and "1234,56" alike; local
    checks then remove amounts that are part of larger numbers.
    """
    units, fraction = _digits(minor, currency)
    whole = str(units) if units < 1000 else f"{units % 1000:03d}"
    return f"{whole},{fraction}" if fraction else whole


def amount_phrase(minor: int, currency: str) -> str:
    """The amount for the full-text search: quoted, or it splits into terms."""
    german, _ = _notations(minor, currency)
    return f'"{german[-1]}"'


def name_words(name: str) -> tuple[str, ...]:
    """The words of a name without case, accents, punctuation, and legal forms."""
    decomposed = unicodedata.normalize("NFKD", name)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    words = WORD_PATTERN.findall(plain.casefold())
    kept: list[str] = []
    index = 0
    while index < len(words):
        form = next(
            (f for f in LEGAL_FORMS if tuple(words[index : index + len(f)]) == f),
            None,
        )
        if form is None:
            kept.append(words[index])
            index += 1
        else:
            index += len(form)
    return tuple(kept)


def name_key(name: str | None) -> str | None:
    """A name in one form, to remember which correspondent it belongs to."""
    words = name_words(name or "")
    return " ".join(words) if words else None


def names_match(first: str, second: str) -> bool:
    """Whether all words of one name appear in the other."""
    a, b = set(name_words(first)), set(name_words(second))
    return bool(a and b) and (a <= b or b <= a)


def _passage(text: str, match: AmountMatch) -> str:
    start = max(0, match.start - PASSAGE_CHARS)
    end = min(len(text), match.end + PASSAGE_CHARS)
    return " ".join(text[start:end].split())


def _amount(candidate: Candidate, facts: Facts) -> tuple[Criterion, AmountMatch] | None:
    found: list[tuple[Criterion, AmountMatch]] = []
    for index, (minor, currency) in enumerate(facts.amounts):
        match = find_amount(candidate.content, minor, currency)
        if match is None:
            continue
        if index > 0:
            found.append((Criterion.ORIGINAL_AMOUNT, match))
        elif match.strength is Strength.STRONG:
            found.append((Criterion.AMOUNT, match))
        else:
            found.append((Criterion.AMOUNT_ENGLISH, match))
    # A strong match first, then the booked amount before the original one.
    return min(found, key=lambda pair: pair[1].strength is Strength.WEAK, default=None)


def _counterparty(candidate: Candidate, facts: Facts) -> Criterion | None:
    if candidate.correspondent_id in facts.remembered_correspondents:
        return Criterion.REMEMBERED
    if facts.counterparty is None:
        return None
    if candidate.correspondent_id is not None:
        if candidate.correspondent_name and names_match(
            facts.counterparty, candidate.correspondent_name
        ):
            return Criterion.CORRESPONDENT
        return None
    wanted = set(name_words(facts.counterparty))
    present = set(name_words(f"{candidate.title} {candidate.content}"))
    return Criterion.NAME_IN_TEXT if wanted and wanted <= present else None


def excluded(candidate: Candidate, facts: Facts) -> bool:
    return (
        not facts.excluded_tags.isdisjoint(candidate.tag_ids)
        or candidate.document_type_id in facts.excluded_document_types
    )


def evaluate(candidate: Candidate, facts: Facts) -> Suggestion | None:
    """A suggestion if the document is in the window and more than its date fits."""
    if excluded(candidate, facts) or candidate.created is None:
        return None
    distance = abs((candidate.created - facts.reference_date).days)
    if distance > facts.window_days:
        return None
    amount = _amount(candidate, facts)
    counterparty = _counterparty(candidate, facts)
    if amount and counterparty:
        level = Level.AMOUNT_COUNTERPARTY_DATE
    elif amount:
        level = Level.AMOUNT_DATE
    elif counterparty:
        level = Level.POSSIBLE
    else:
        return None
    criteria = tuple(
        c for c in (amount[0] if amount else None, counterparty) if c is not None
    )
    return Suggestion(
        document_id=candidate.id,
        title=candidate.title,
        created=candidate.created,
        correspondent_name=candidate.correspondent_name,
        level=level,
        criteria=criteria,
        passage=_passage(candidate.content, amount[1]) if amount else None,
        distance_days=distance,
    )


def rank(suggestions: Iterable[Suggestion]) -> list[Suggestion]:
    """Best first: more criteria, remembered, strong matches, then closer dates."""
    return sorted(suggestions, key=lambda s: s.sort_key)
