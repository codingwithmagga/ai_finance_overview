"""Suggested contract fields from the text of a contract document, no database.

Transparent rules only: every value comes from a labelled place in the text,
such as "Kündigungsfrist: 3 Monate", and carries that passage. Nothing is
guessed. A field that the text does not state stays missing; a field that it
states with different values is ambiguous and gets no value. The text is
untrusted: only a bounded part is read, every pattern is anchored at a label,
and the text is never stored.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

from finance_overview.config import (
    CONTRACT_DOCUMENT_MAX_CHARS,
    CONTRACT_EARLIEST_DATE,
    CONTRACT_LATEST_DATE,
)
from finance_overview.contract_terms import Duration, PaymentInterval, Renewal, Unit
from finance_overview.money import InvalidAmount, InvalidCurrency, parse_amount
from finance_overview.storage.models import MAX_CONTRACT_TEXT_LENGTH

# Characters shown before and after a match in a passage, and the bound of one.
PASSAGE_CONTEXT_CHARS = 40
MAX_PASSAGE_CHARS = 200
# Passages kept for an ambiguous field: enough to compare, bounded.
MAX_PASSAGES = 5
EARLIEST = date(*CONTRACT_EARLIEST_DATE)
LATEST = date(*CONTRACT_LATEST_DATE)

FLAGS = re.IGNORECASE
# OCR reads 0 as O and 1 as l, I, or |; inside a date they are digits.
DIGIT = r"[0-9OoIl|]"
OCR_DIGITS = str.maketrans("OoIl|", "00111")
MONTHS = {
    "januar": 1,
    "jänner": 1,
    "februar": 2,
    "märz": 3,
    "maerz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
}
DATE = (
    rf"(?P<day>{DIGIT}{{1,2}})\s?\.\s?(?:(?P<month>{DIGIT}{{1,2}})\s?\.|"
    rf"\s?(?P<month_name>{'|'.join(MONTHS)}))\s?(?P<year>{DIGIT}{{4}})(?![0-9])"
    r"|(?P<iso_year>[0-9]{4})-(?P<iso_month>[0-9]{2})-(?P<iso_day>[0-9]{2})"
)
NUMBER_WORDS = {
    "ein": 1,
    "eine": 1,
    "einen": 1,
    "einem": 1,
    "einer": 1,
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fünf": 5,
    "sechs": 6,
    "sieben": 7,
    "acht": 8,
    "neun": 9,
    "zehn": 10,
    "elf": 11,
    "zwölf": 12,
    "vierundzwanzig": 24,
}
UNITS = {
    "tag": Unit.DAYS,
    "woche": Unit.WEEKS,
    "monat": Unit.MONTHS,
    "jahr": Unit.YEARS,
}
DURATION = (
    rf"(?P<count>[0-9]{{1,4}}|{'|'.join(NUMBER_WORDS)})\s*"
    r"(?P<unit>tag|woche|monat|jahr)(?:e|en|n|s|es)?\b"
)
# Words between a label and its value, such as "beträgt" or "von".
# Every repetition takes a word or a sign, so that nothing backtracks badly.
FILLER = r"\s*(?:(?:[:=-]|beträgt|betraegt|ist|von|am|zum|ab)\s*){0,3}"
UMLAUT_U = "(?:ü|ue|u)"
UMLAUT_A = "(?:ä|ae|a)"
INTERVALS = {
    "wöchentlich": PaymentInterval.WEEKLY,
    "woechentlich": PaymentInterval.WEEKLY,
    "monatlich": PaymentInterval.MONTHLY,
    "vierteljährlich": PaymentInterval.QUARTERLY,
    "vierteljaehrlich": PaymentInterval.QUARTERLY,
    "quartalsweise": PaymentInterval.QUARTERLY,
    "halbjährlich": PaymentInterval.HALF_YEARLY,
    "halbjaehrlich": PaymentInterval.HALF_YEARLY,
    "jährlich": PaymentInterval.YEARLY,
    "jaehrlich": PaymentInterval.YEARLY,
}
PER_UNIT = {
    "woche": PaymentInterval.WEEKLY,
    "monat": PaymentInterval.MONTHLY,
    "quartal": PaymentInterval.QUARTERLY,
    "halbjahr": PaymentInterval.HALF_YEARLY,
    "jahr": PaymentInterval.YEARLY,
}
PRICE_PREFIXES = {
    "wochen": PaymentInterval.WEEKLY,
    "monats": PaymentInterval.MONTHLY,
    "quartals": PaymentInterval.QUARTERLY,
    "halbjahres": PaymentInterval.HALF_YEARLY,
    "jahres": PaymentInterval.YEARLY,
}
INTERVAL_WORD = rf"(?P<interval>{'|'.join(sorted(INTERVALS, key=len, reverse=True))})"
PER = r"(?:pro|je|im|/)\s*(?P<per>woche|monat|quartal|halbjahr|jahr)\b"
AMOUNT = (
    r"(?<![0-9.,])(?P<units>[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]{1,12})"
    r",(?P<cents>[0-9]{2})(?![0-9])"
)
CURRENCY = r"(?P<{name}>€|euro\b|eur\b|(?-i:[A-Z]{{3}})\b)"


def _pattern(text: str) -> re.Pattern[str]:
    return re.compile(text, FLAGS)


CONTRACT_NUMBER = _pattern(
    r"\b(?:vertrags|versicherungsschein|versicherungs|policen?)[\s-]?(?:nummer|nr\b\.?)"
    r"\s*[:.]?\s*(?P<value>[A-Za-z0-9][A-Za-z0-9/.-]{0,98}[A-Za-z0-9]|[0-9])"
)
START_DATE = _pattern(
    r"\b(?:(?:vertrags|versicherungs|laufzeit)?beginn\b"
    r"|beginn\s+de[rs]\s+(?:vertrages|versicherung|laufzeit)|vertragsstart"
    rf"|g{UMLAUT_U}ltig\s+ab){FILLER}(?:{DATE})"
)
END_DATE = _pattern(
    r"\b(?:(?:vertrags|versicherungs|laufzeit)ende|ablaufdatum"
    r"|ende\s+de[rs]\s+(?:vertrages|versicherung|laufzeit)|endet"
    rf"|l{UMLAUT_A}uft\s+bis|g{UMLAUT_U}ltig\s+bis){FILLER}(?:{DATE})"
)
MINIMUM_TERM = _pattern(
    r"\b(?:mindest(?:vertrags)?laufzeit|erstlaufzeit|(?:vertrags)?laufzeit)"
    rf"{FILLER}(?:{DURATION})"
)
NOTICE_PERIOD = _pattern(
    rf"(?:\bk{UMLAUT_U}ndigungsfrist{FILLER}"
    r"|\b(?:mit\s+einer|unter\s+einhaltung\s+einer)\s+frist\s+von\s+)"
    rf"(?:{DURATION})"
)
RENEWAL_WORDS = (
    r"(?:automatisch|stillschweigend|jeweils|danach|dann|anschließend"
    r"|anschliessend|der|vertrag|er|um|weitere|weiteren)"
)
FIXED_RENEWAL = _pattern(
    rf"\bverl{UMLAUT_A}ngert\s+sich\s+(?:{RENEWAL_WORDS}\s+){{0,6}}(?:{DURATION})"
)
INDEFINITE_RENEWAL = _pattern(
    rf"\b(?:verl{UMLAUT_A}ngert\s+sich|l{UMLAUT_A}uft)\s+(?:{RENEWAL_WORDS}\s+){{0,6}}"
    r"auf\s+unbestimmte\s+zeit"
)
PRICE = _pattern(
    rf"\b(?P<prefix>{'|'.join(PRICE_PREFIXES)}|gesamt)?"
    r"(?:beitrag|prämie|praemie|grundgebühr|grundgebuehr|grundpreis|preis)\b"
    rf"{FILLER}(?:{CURRENCY.format(name='before')}\s*{AMOUNT}"
    rf"|{AMOUNT.replace('units', 'units2').replace('cents', 'cents2')}\s*"
    rf"{CURRENCY.format(name='after')})"
    rf"(?:\s*(?:{INTERVAL_WORD}\b|{PER}))?"
)
INTERVAL_LABEL = _pattern(rf"\bzahl(?:ungs)?weise\s*:?\s*{INTERVAL_WORD}\b")


class Status(StrEnum):
    FOUND = "found"
    # Stated with different values; the user decides from the passages.
    AMBIGUOUS = "ambiguous"
    MISSING = "missing"


@dataclass(frozen=True)
class RenewalTerms:
    renewal: Renewal
    # Only for a fixed renewal.
    period: Duration | None


@dataclass(frozen=True)
class Price:
    amount_minor: int
    currency: str


@dataclass(frozen=True)
class Found[T]:
    status: Status = Status.MISSING
    value: T | None = None
    # Where the value was read; for an ambiguous field, one per value.
    passages: tuple[str, ...] = ()


@dataclass(frozen=True)
class Extraction:
    contract_number: Found[str] = field(default_factory=Found)
    start_date: Found[date] = field(default_factory=Found)
    end_date: Found[date] = field(default_factory=Found)
    minimum_term: Found[Duration] = field(default_factory=Found)
    renewal: Found[RenewalTerms] = field(default_factory=Found)
    notice_period: Found[Duration] = field(default_factory=Found)
    price: Found[Price] = field(default_factory=Found)
    payment_interval: Found[PaymentInterval] = field(default_factory=Found)

    def fields(self) -> dict[str, Found[object]]:
        return {
            "contract_number": self.contract_number,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "minimum_term": self.minimum_term,
            "renewal": self.renewal,
            "notice_period": self.notice_period,
            "price": self.price,
            "payment_interval": self.payment_interval,
        }


def extract(text: str) -> Extraction:
    """Every field the text states, each with the passage it came from."""
    text = text[:CONTRACT_DOCUMENT_MAX_CHARS]
    price_matches = list(PRICE.finditer(text))
    renewals = [(m, _fixed(m)) for m in FIXED_RENEWAL.finditer(text)] + [
        (m, RenewalTerms(Renewal.INDEFINITE, None))
        for m in INDEFINITE_RENEWAL.finditer(text)
    ]
    intervals = [(m, _price_interval(m)) for m in price_matches] + [
        (m, INTERVALS[m["interval"].casefold()]) for m in INTERVAL_LABEL.finditer(text)
    ]
    return Extraction(
        contract_number=_decide(
            text, [(m, _contract_number(m)) for m in CONTRACT_NUMBER.finditer(text)]
        ),
        start_date=_decide(text, [(m, _date(m)) for m in START_DATE.finditer(text)]),
        end_date=_decide(text, [(m, _date(m)) for m in END_DATE.finditer(text)]),
        minimum_term=_decide(
            text, [(m, _duration(m)) for m in MINIMUM_TERM.finditer(text)]
        ),
        renewal=_decide(text, renewals),
        notice_period=_decide(
            text, [(m, _duration(m)) for m in NOTICE_PERIOD.finditer(text)]
        ),
        price=_decide(text, [(m, _price(m)) for m in price_matches]),
        payment_interval=_decide(text, intervals),
    )


def _decide[T](text: str, candidates: list[tuple[re.Match[str], T | None]]) -> Found[T]:
    """One value is found, several are ambiguous; unreadable ones do not count."""
    passages: dict[T, str] = {}
    for match, value in sorted(candidates, key=lambda pair: pair[0].start()):
        if value is not None and value not in passages:
            passages[value] = _passage(text, match)
    if not passages:
        return Found()
    if len(passages) == 1:
        value, passage = next(iter(passages.items()))
        return Found(Status.FOUND, value, (passage,))
    return Found(Status.AMBIGUOUS, None, tuple(passages.values())[:MAX_PASSAGES])


def _passage(text: str, match: re.Match[str]) -> str:
    start = max(0, match.start() - PASSAGE_CONTEXT_CHARS)
    end = min(len(text), match.end() + PASSAGE_CONTEXT_CHARS)
    return " ".join(text[start:end].split())[:MAX_PASSAGE_CHARS]


def _contract_number(match: re.Match[str]) -> str | None:
    value = match["value"]
    # A number has digits; "siehe oben" is no contract number.
    if not any(c.isdigit() for c in value) or len(value) > MAX_CONTRACT_TEXT_LENGTH:
        return None
    return value


def _ocr_number(text: str) -> int:
    return int(text.translate(OCR_DIGITS))


def _date(match: re.Match[str]) -> date | None:
    try:
        if match["iso_year"] is not None:
            day = date(
                int(match["iso_year"]), int(match["iso_month"]), int(match["iso_day"])
            )
        else:
            month = (
                MONTHS[match["month_name"].casefold()]
                if match["month_name"] is not None
                else _ocr_number(match["month"])
            )
            day = date(_ocr_number(match["year"]), month, _ocr_number(match["day"]))
    except ValueError:
        # Such as 32.03. or 29.02. of a common year: unreadable, not guessed.
        return None
    return day if EARLIEST <= day <= LATEST else None


def _duration(match: re.Match[str]) -> Duration:
    count = match["count"].casefold()
    number = NUMBER_WORDS[count] if count in NUMBER_WORDS else int(count)
    return Duration(number, UNITS[match["unit"].casefold()])


def _fixed(match: re.Match[str]) -> RenewalTerms | None:
    period = _duration(match)
    # A renewal by nothing is no renewal.
    return RenewalTerms(Renewal.FIXED, period) if period.count > 0 else None


def _price(match: re.Match[str]) -> Price | None:
    before, after = match["before"], match["after"]
    units = match["units"] if before is not None else match["units2"]
    cents = match["cents"] if before is not None else match["cents2"]
    symbol = (before or after).casefold()
    currency = "EUR" if symbol in ("€", "euro", "eur") else symbol.upper()
    # German notation to the exact form that parse_amount reads.
    try:
        money = parse_amount(f"{units.replace('.', '')}.{cents}", currency)
    except (InvalidAmount, InvalidCurrency):
        return None
    return Price(money.amount_minor, money.currency)


def _price_interval(match: re.Match[str]) -> PaymentInterval | None:
    if match["prefix"] is not None and match["prefix"].casefold() in PRICE_PREFIXES:
        return PRICE_PREFIXES[match["prefix"].casefold()]
    if match["interval"] is not None:
        return INTERVALS[match["interval"].casefold()]
    if match["per"] is not None:
        return PER_UNIT[match["per"].casefold()]
    return None
