"""Decide which transactions of a file the account already holds.

Independent of the file format, and without database access. Anything that is
neither clearly present nor clearly new is left to the user.
"""

import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Protocol

from finance_overview.money import Money
from finance_overview.statements import TransactionStatus

# How far apart two formats may date the same transaction.
SIMILAR_DAYS = 3
# What banks write when there is no reference.
PLACEHOLDER_REFERENCES = frozenset({"nonref", "notprovided"})


class Details(Protocol):
    """What identifies a transaction, as one file stated it."""

    @property
    def amount(self) -> Money: ...
    @property
    def booking_date(self) -> date | None: ...
    @property
    def value_date(self) -> date | None: ...
    @property
    def counterparty_name(self) -> str | None: ...
    @property
    def counterparty_iban(self) -> str | None: ...
    @property
    def purpose(self) -> str | None: ...
    @property
    def end_to_end_reference(self) -> str | None: ...
    @property
    def bank_reference(self) -> str | None: ...


class Incoming(Details, Protocol):
    @property
    def position(self) -> int: ...
    @property
    def status(self) -> TransactionStatus: ...


@dataclass(frozen=True)
class Sighting:
    source_format: str
    details: Details


@dataclass(frozen=True)
class Known:
    """A booked transaction of the account."""

    id: int
    # How files stated it: first the one that added it.
    sightings: tuple[Sighting, ...]


class Classification(StrEnum):
    NEW = "new"
    PRESENT = "present"
    UNCERTAIN = "uncertain"
    PENDING = "pending"


@dataclass(frozen=True)
class Match:
    position: int
    classification: Classification
    # The transaction that a present entry is.
    match_id: int | None = None
    # The transactions that an uncertain entry might be.
    candidate_ids: tuple[int, ...] = ()


def fingerprint(details: Details) -> tuple:
    """What two statements of one transaction have in common without a reference.

    The account is not part of it: only transactions of one account are compared.
    """
    return (
        details.booking_date,
        details.amount,
        _normalized(details.counterparty_name),
        _normalized(details.purpose),
        _normalized(details.end_to_end_reference),
    )


def match_transactions(
    incoming: Sequence[Incoming], known: Sequence[Known], source_format: str
) -> list[Match]:
    """Classify every entry of a file; each known transaction is used once.

    A bank reference counts first, then the fingerprint, once per occurrence.
    """
    booked = [one for one in incoming if one.status is TransactionStatus.BOOKED]
    matcher = _Matcher(booked, known, source_format)
    matcher.match_references()
    # The wording that added a transaction wins over later ones.
    matcher.match_fingerprints(lambda sightings: sightings[:1])
    matcher.match_fingerprints(lambda sightings: sightings[1:])
    return [matcher.result(one) for one in incoming]


class _Matcher:
    def __init__(
        self,
        booked: Sequence[Incoming],
        known: Sequence[Known],
        source_format: str,
    ) -> None:
        self.booked = booked
        self.known = sorted(known, key=lambda one: one.id)
        self.source_format = source_format
        # Known IDs by the position of the entry that they are.
        self.present: dict[int, int] = {}
        self.used: set[int] = set()
        # A reference that several entries or transactions share identifies none.
        uses = Counter(_reference(one) for one in booked)
        self.references = {
            one.position: _reference(one)
            for one in booked
            if _reference(one) is not None and uses[_reference(one)] == 1
        }
        self.holders: defaultdict[str, list[Known]] = defaultdict(list)
        self.by_amount: defaultdict[Money, list[Known]] = defaultdict(list)
        for one in self.known:
            for reference in _references(one):
                self.holders[reference].append(one)
            for amount in {sighting.details.amount for sighting in one.sightings}:
                self.by_amount[amount].append(one)

    def match_references(self) -> None:
        for entry in self.booked:
            holders = self.holders.get(self.references.get(entry.position, ""), [])
            if len(holders) != 1 or holders[0].id in self.used:
                continue
            if any(
                _reference(seen.details) == self.references[entry.position]
                and seen.details.amount == entry.amount
                and seen.details.booking_date == entry.booking_date
                and not _other_counterparty(entry, seen.details)
                for seen in holders[0].sightings
            ):
                self._take(entry, holders[0])

    def match_fingerprints(
        self, select: Callable[[tuple[Sighting, ...]], tuple[Sighting, ...]]
    ) -> None:
        index: defaultdict[tuple, list[tuple[Known, Details]]] = defaultdict(list)
        for one in self.known:
            for sighting in select(one.sightings):
                details = sighting.details
                index[fingerprint(details)].append((one, details))
        for entry in self.booked:
            if entry.position in self.present:
                continue
            for one, details in index.get(fingerprint(entry), []):
                if (
                    one.id not in self.used
                    and not self._other_reference(entry, one)
                    and not _other_counterparty(entry, details)
                ):
                    self._take(entry, one)
                    break

    def result(self, entry: Incoming) -> Match:
        if entry.status is TransactionStatus.PENDING:
            return Match(entry.position, Classification.PENDING)
        if entry.position in self.present:
            match_id = self.present[entry.position]
            return Match(entry.position, Classification.PRESENT, match_id=match_id)
        candidates = self._candidates(entry)
        if candidates:
            return Match(
                entry.position, Classification.UNCERTAIN, candidate_ids=candidates
            )
        return Match(entry.position, Classification.NEW)

    def _candidates(self, entry: Incoming) -> tuple[int, ...]:
        """Unmatched transactions that the entry might be after all."""
        reference = self.references.get(entry.position)
        found = {one.id for one in self.holders.get(reference or "", [])}
        found.update(
            one.id
            for one in self.by_amount.get(entry.amount, [])
            if any(self._similar(entry, one, seen) for seen in one.sightings)
        )
        return tuple(sorted(found - self.used))

    def _similar(self, entry: Incoming, one: Known, seen: Sighting) -> bool:
        details = seen.details
        if details.amount != entry.amount:
            return False
        if fingerprint(details) == fingerprint(entry):
            return True
        if _other_counterparty(entry, details):
            return False
        days = abs((_booked_on(entry) - _booked_on(details)).days)
        if days == 0:
            return True
        # One format dates a transaction the same way every time.
        formats = {sighting.source_format for sighting in one.sightings}
        return days <= SIMILAR_DAYS and self.source_format not in formats

    def _other_reference(self, entry: Incoming, one: Known) -> bool:
        reference = self.references.get(entry.position)
        held = _references(one)
        return reference is not None and bool(held) and reference not in held

    def _take(self, entry: Incoming, one: Known) -> None:
        self.present[entry.position] = one.id
        self.used.add(one.id)


def _reference(details: Details) -> str | None:
    """The bank reference, unless it is a placeholder."""
    value = (details.bank_reference or "").strip()
    if value.casefold() in PLACEHOLDER_REFERENCES:
        return None
    # Nothing, or only zeros and punctuation.
    if not any(character.isalnum() and character != "0" for character in value):
        return None
    return value


def _references(one: Known) -> set[str]:
    found = {_reference(sighting.details) for sighting in one.sightings}
    return {reference for reference in found if reference is not None}


def _booked_on(details: Details) -> date:
    if details.booking_date is None:
        raise ValueError("Booked transaction without a booking date")
    return details.booking_date


def _other_counterparty(first: Details, second: Details) -> bool:
    one = _normalized(first.counterparty_iban)
    other = _normalized(second.counterparty_iban)
    return bool(one and other) and one != other


def _normalized(text: str | None) -> str:
    """Without the differences in case, spacing, and encoding between exports."""
    composed = unicodedata.normalize("NFKC", text or "")
    return "".join(composed.split()).casefold()
