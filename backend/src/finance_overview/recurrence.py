"""Decide which payments form a series: the same payee at regular intervals.

A payment is an expense that is booked and not a transfer; the caller selects
them. Payments are grouped by the merchant of a purchase through a payment
service, otherwise by creditor ID and mandate, otherwise by counterparty, and
by currency, so that different currencies are never added
up or mixed. This module has no database.
"""

import calendar
import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from finance_overview.config import (
    RECURRING_AMOUNT_TOLERANCE_PERCENT,
    RECURRING_MAX_SKIPPED_PERIODS,
    RECURRING_MERCHANT_END,
    RECURRING_MERCHANT_PHRASE,
    RECURRING_MIN_PAYMENTS,
    RECURRING_MIN_WEEKLY_PAYMENTS,
    RECURRING_MIN_YEARLY_MANDATE_PAYMENTS,
    RECURRING_RECENT_PRICE_CHANGE_DAYS,
)

MANDATE_PREFIX = "mandate:"
MERCHANT_PREFIX = "merchant:"
COUNTERPARTY_PREFIX = "counterparty:"
_MERCHANT = re.compile(
    rf"{re.escape(RECURRING_MERCHANT_PHRASE)}\s+(?!{RECURRING_MERCHANT_END})"
    rf"(?P<merchant>.+?)(?=\s+{RECURRING_MERCHANT_END}|$)"
)


class Interval(StrEnum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


# Days of one period and how far a payment may be off: weekends, holidays, and
# shifted booking days.
_PERIOD_DAYS = {
    Interval.WEEKLY: (7, 3),
    Interval.MONTHLY: (30, 5),
    Interval.QUARTERLY: (91, 8),
    Interval.YEARLY: (365, 10),
}
_MONTHS = {Interval.MONTHLY: 1, Interval.QUARTERLY: 3, Interval.YEARLY: 12}
_PER_YEAR = {
    Interval.WEEKLY: 52,
    Interval.MONTHLY: 12,
    Interval.QUARTERLY: 4,
    Interval.YEARLY: 1,
}


@dataclass(frozen=True)
class Payment:
    id: int
    day: date
    # Negative: the money left the account.
    amount_minor: int
    currency: str
    # What ties payments together, see `group_key`.
    key: str


@dataclass(frozen=True)
class Series:
    interval: Interval
    key: str
    currency: str
    payments: tuple[Payment, ...]

    @property
    def basis(self) -> str:
        return basis_of(self.key)


def basis_of(key: str | None) -> str:
    """What tied the payments together: the mandate, merchant, or counterparty."""
    if key and key.startswith(MANDATE_PREFIX):
        return "mandate"
    if key and key.startswith(MERCHANT_PREFIX):
        return "merchant"
    return "counterparty"


def _squeezed(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split())


def merchant_of(purpose: str | None) -> str | None:
    """The merchant of a purchase through a payment service, if the purpose names it."""
    if not purpose:
        return None
    # Banks wrap the purpose into lines, which may break inside the name.
    found = _MERCHANT.search(_squeezed(purpose))
    if found is None:
        return None
    return found["merchant"].rstrip(" .,") or None


def group_key(
    creditor_id: str | None,
    mandate: str | None,
    counterparty: str | None,
    purpose: str | None = None,
) -> str | None:
    """What a payment is grouped by, or None if nothing identifies the payee.

    A payment service shares its mandate and name among all purchases, so the
    merchant comes first. It is compared like a counterparty: by name, with
    stable amounts.
    """
    merchant = merchant_of(purpose)
    if merchant:
        return f"{MERCHANT_PREFIX}{merchant.casefold()}"
    if creditor_id and mandate:
        creditor = "".join(creditor_id.split()).upper()
        reference = _squeezed(mandate).upper()
        if creditor and reference:
            return f"{MANDATE_PREFIX}{creditor}|{reference}"
    if counterparty:
        name = _squeezed(counterparty).casefold()
        if name:
            return f"{COUNTERPARTY_PREFIX}{name}"
    return None


def periods_per_year(interval: Interval) -> int:
    return _PER_YEAR[interval]


def fits(interval: Interval, gap_days: int, max_periods: int = 1) -> int | None:
    """After how many periods a gap fits the interval, or None."""
    days, tolerance = _PERIOD_DAYS[interval]
    for periods in range(1, max_periods + 1):
        if abs(gap_days - periods * days) <= tolerance:
            return periods
    return None


def classify(days: Sequence[date]) -> Interval | None:
    """The interval that most gaps between the days fit exactly, if any."""
    ordered = sorted(days)
    gaps = [(b - a).days for a, b in zip(ordered, ordered[1:], strict=False)]
    best, best_hits = None, 0
    for interval in Interval:
        hits = sum(fits(interval, gap) == 1 for gap in gaps)
        if hits > best_hits:
            best, best_hits = interval, hits
    return best


def accepts(
    interval: Interval, key: str, previous: Payment, candidate: Payment
) -> bool:
    """Whether the candidate, later than the previous one, continues the series."""
    gap = (candidate.day - previous.day).days
    if fits(interval, gap, RECURRING_MAX_SKIPPED_PERIODS + 1) is None:
        return False
    return key.startswith(MANDATE_PREFIX) or _similar(previous, candidate)


def _stable(chain: "_Chain", payment: Payment) -> bool:
    """Whether the amounts of the chain with the payment stay in one band.

    Each step may be small and still drift far: weekly shopping with random
    amounts must not look like one subscription.
    """
    sizes = [abs(p.amount_minor) for p in chain.payments] + [abs(payment.amount_minor)]
    return (max(sizes) - min(sizes)) * 100 <= RECURRING_AMOUNT_TOLERANCE_PERCENT * max(
        sizes
    )


def _similar(first: Payment, second: Payment) -> bool:
    larger = max(abs(first.amount_minor), abs(second.amount_minor))
    difference = abs(first.amount_minor - second.amount_minor)
    return difference * 100 <= RECURRING_AMOUNT_TOLERANCE_PERCENT * larger


def next_day(interval: Interval, last: date) -> date:
    """The day after `last` on which the next payment is expected."""
    if interval is Interval.WEEKLY:
        return last + timedelta(days=7)
    return add_months(last, _MONTHS[interval])


def add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    last_day = calendar.monthrange(year, month + 1)[1]
    return date(year, month + 1, min(day.day, last_day))


def tolerance_days(interval: Interval) -> int:
    """How late a payment may be before it counts as missed."""
    return _PERIOD_DAYS[interval][1]


def detect(payments: Iterable[Payment]) -> list[Series]:
    """The series among the payments, newest first. A payment is in one at most."""
    groups: dict[tuple[str, str], list[Payment]] = {}
    for payment in sorted(payments, key=lambda p: (p.day, p.id)):
        groups.setdefault((payment.key, payment.currency), []).append(payment)
    found = []
    for (key, currency), group in groups.items():
        found.extend(_series_of_group(key, currency, group))
    found.sort(key=lambda s: (s.payments[-1].day, s.payments[-1].id), reverse=True)
    return found


@dataclass
class _Chain:
    payments: list[Payment]
    interval: Interval | None = None


def _series_of_group(key: str, currency: str, group: list[Payment]) -> list[Series]:
    chains = _chains(key, group)
    qualified = [c for c in chains if _long_enough(c, key)]
    if not key.startswith(MANDATE_PREFIX):
        qualified = _without_duplicates(
            _without_noisy(_without_gappy(qualified), group)
        )
    return [
        Series(c.interval, key, currency, tuple(c.payments))
        for c in qualified
        if c.interval is not None
    ]


def _chains(key: str, group: list[Payment]) -> list[_Chain]:
    chains: list[_Chain] = []
    for payment in group:
        best: tuple[tuple[int, int], _Chain, Interval] | None = None
        for chain in chains:
            interval = _continuation(chain, key, payment)
            if interval is None:
                continue
            last = chain.payments[-1]
            rank = (
                abs(last.amount_minor - payment.amount_minor),
                (payment.day - last.day).days,
            )
            if best is None or rank < best[0]:
                best = (rank, chain, interval)
        if best is None:
            chains.append(_Chain([payment]))
        else:
            _, chain, interval = best
            chain.payments.append(payment)
            chain.interval = interval
    return chains


def _continuation(chain: _Chain, key: str, payment: Payment) -> Interval | None:
    last = chain.payments[-1]
    if payment.day == last.day:
        return None
    if not key.startswith(MANDATE_PREFIX) and not _stable(chain, payment):
        return None
    if chain.interval is not None:
        return chain.interval if accepts(chain.interval, key, last, payment) else None
    for interval in Interval:
        if fits(interval, (payment.day - last.day).days) and accepts(
            interval, key, last, payment
        ):
            return interval
    return None


def _long_enough(chain: _Chain, key: str) -> bool:
    if chain.interval is None:
        return False
    if (
        chain.interval is Interval.YEARLY
        and key.startswith(MANDATE_PREFIX)
        and len(chain.payments) >= RECURRING_MIN_YEARLY_MANDATE_PAYMENTS
    ):
        return True
    minimum = (
        RECURRING_MIN_WEEKLY_PAYMENTS
        if chain.interval is Interval.WEEKLY
        else RECURRING_MIN_PAYMENTS
    )
    return len(chain.payments) >= minimum


def _without_noisy(chains: list[_Chain], group: list[Payment]) -> list[_Chain]:
    """Drop chains between which a payee is paid far more often than the chain.

    Weekly shopping at one market is not a subscription, even if some visits
    happen to line up. Payments of other series of the payee do not count.
    """
    in_series = {p.id for chain in chains for p in chain.payments}
    loose = [p for p in group if p.id not in in_series]
    kept = []
    for chain in chains:
        first, last = chain.payments[0].day, chain.payments[-1].day
        inside = sum(first <= p.day <= last for p in loose)
        if inside * 2 <= len(chain.payments):
            kept.append(chain)
    return kept


class Reason(StrEnum):
    """Why a series is worth a look before the next payment."""

    # The latest price change was an increase, and it is recent.
    PRICE_INCREASE = "price_increase"
    # Payments are overdue: perhaps cancelled already, or the account changed.
    MISSED = "missed"
    # Several active series pay the same counterparty. Decided by the caller.
    SEVERAL_CONTRACTS = "several_contracts"


@dataclass(frozen=True)
class PriceChange:
    day: date
    from_minor: int
    to_minor: int


@dataclass(frozen=True)
class Summary:
    first_day: date
    last_day: date
    # The latest payment, which is the current price.
    amount_minor: int
    # The current price over a month and a year, rounded to a minor unit.
    monthly_minor: int
    yearly_minor: int
    next_expected: date | None
    # Expected payments that are overdue by more than the tolerance.
    missed: int
    price_changes: tuple[PriceChange, ...]
    reasons: tuple[Reason, ...]


def _rounded_quotient(numerator: int, denominator: int) -> int:
    """Round half away from zero, with integers only."""
    quotient, remainder = divmod(abs(numerator), denominator)
    if remainder * 2 >= denominator:
        quotient += 1
    return quotient if numerator >= 0 else -quotient


def summarize(
    interval: Interval,
    payments: Sequence[Payment],
    today: date,
    ended: bool = False,
) -> Summary:
    """Costs, next payment, price changes, and missed payments of a series.

    The payments are all in one currency.
    """
    ordered = sorted(payments, key=lambda p: (p.day, p.id))
    latest = ordered[-1]
    yearly = latest.amount_minor * periods_per_year(interval)
    changes = tuple(
        PriceChange(after.day, before.amount_minor, after.amount_minor)
        for before, after in zip(ordered, ordered[1:], strict=False)
        if before.amount_minor != after.amount_minor
    )
    expected = None if ended else next_day(interval, latest.day)
    missed = 0
    if expected is not None:
        late = expected
        while late + timedelta(days=tolerance_days(interval)) < today:
            missed += 1
            late = next_day(interval, late)
    reasons = []
    if (
        not ended
        and changes
        and changes[-1].to_minor < changes[-1].from_minor
        and (today - changes[-1].day).days <= RECURRING_RECENT_PRICE_CHANGE_DAYS
    ):
        reasons.append(Reason.PRICE_INCREASE)
    if missed:
        reasons.append(Reason.MISSED)
    return Summary(
        first_day=ordered[0].day,
        last_day=latest.day,
        amount_minor=latest.amount_minor,
        monthly_minor=_rounded_quotient(yearly, 12),
        yearly_minor=yearly,
        next_expected=expected,
        missed=missed,
        price_changes=changes,
        reasons=tuple(reasons),
    )


def _without_duplicates(chains: list[_Chain]) -> list[_Chain]:
    """Keep one of two chains that pay the same amounts on mostly the same days.

    Two identical purchases on one day are not two contracts. Contracts are told
    apart by their amounts.
    """
    kept: list[_Chain] = []
    for chain in chains:
        stamps = {(p.day, p.amount_minor) for p in chain.payments}
        if any(
            len(stamps & {(p.day, p.amount_minor) for p in other.payments}) * 2
            > len(stamps)
            for other in kept
        ):
            continue
        kept.append(chain)
    return kept


def _without_gappy(chains: list[_Chain]) -> list[_Chain]:
    """Drop chains that miss as many periods as they hold payments.

    A pause or two is normal. A chain that hops over most of its periods is a
    few payments of someone paid often, which happen to line up.
    """
    kept = []
    for chain in chains:
        interval = chain.interval
        if interval is None:
            continue
        skipped = sum(
            (
                fits(
                    interval,
                    (b.day - a.day).days,
                    RECURRING_MAX_SKIPPED_PERIODS + 1,
                )
                or 1
            )
            - 1
            for a, b in zip(chain.payments, chain.payments[1:], strict=False)
        )
        if skipped * 2 <= len(chain.payments):
            kept.append(chain)
    return kept
