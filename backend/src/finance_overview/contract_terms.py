"""When a contract can end and when notice must be given, no database.

Term ends follow §§ 187, 188 BGB: a term that starts on a day ends on the day
before the corresponding day of the last month, or on the last day of that
month if it has no corresponding day. Notice is in time on the latest day from
which the notice period, counted forward the same way, still ends by the end of
the term. The dates are an aid computed from what the user entered, never a
guess: a contract with missing terms gets no dates.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from finance_overview.recurrence import add_months


class Unit(StrEnum):
    DAYS = "days"
    WEEKS = "weeks"
    MONTHS = "months"
    YEARS = "years"


class Renewal(StrEnum):
    # The contract ends with its term; no notice is needed.
    NONE = "none"
    # It renews by the renewal period unless notice is given in time.
    FIXED = "fixed"
    # After the minimum term it runs on and can end any day after notice.
    INDEFINITE = "indefinite"


class ContractStatus(StrEnum):
    ACTIVE = "active"
    # Notice was given; the contract runs until the end it reached.
    CANCELLED = "cancelled"
    ENDED = "ended"


class PaymentInterval(StrEnum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    HALF_YEARLY = "half_yearly"
    YEARLY = "yearly"


PAYMENTS_PER_YEAR = {
    PaymentInterval.WEEKLY: 52,
    PaymentInterval.MONTHLY: 12,
    PaymentInterval.QUARTERLY: 4,
    PaymentInterval.HALF_YEARLY: 2,
    PaymentInterval.YEARLY: 1,
}


class Missing(StrEnum):
    START = "start"
    MINIMUM_TERM = "minimum_term"
    RENEWAL = "renewal"
    RENEWAL_PERIOD = "renewal_period"
    NOTICE_PERIOD = "notice_period"
    CANCELLED_ON = "cancelled_on"


class StepKind(StrEnum):
    START = "start"
    MINIMUM_TERM = "minimum_term"
    MANUAL_END = "manual_end"
    RENEWALS = "renewals"
    NOTICE_PERIOD = "notice_period"
    MANUAL_DEADLINE = "manual_deadline"
    # Notice given on the day of the step's reference ends after the period.
    ANY_TIME = "any_time"
    CANCELLED_ON = "cancelled_on"


@dataclass(frozen=True)
class Duration:
    count: int
    unit: Unit

    @property
    def in_months(self) -> bool:
        return self.unit in (Unit.MONTHS, Unit.YEARS)

    @property
    def months(self) -> int:
        return self.count * 12 if self.unit is Unit.YEARS else self.count

    @property
    def days(self) -> int:
        return self.count * 7 if self.unit is Unit.WEEKS else self.count


@dataclass(frozen=True)
class Terms:
    start: date | None = None
    minimum_term: Duration | None = None
    renewal: Renewal | None = None
    renewal_period: Duration | None = None
    notice_period: Duration | None = None
    # The end of the current term as the user knows it, for example from a
    # letter; it replaces start and minimum term. Later terms renew from it.
    manual_end: date | None = None
    # The deadline for the manual end only.
    manual_deadline: date | None = None
    status: ContractStatus = ContractStatus.ACTIVE
    cancelled_on: date | None = None


@dataclass(frozen=True)
class Step:
    """One line of how a date was derived."""

    kind: StepKind
    day: date
    duration: Duration | None = None
    # How many renewals, for `RENEWALS`.
    times: int | None = None


@dataclass(frozen=True)
class MissedDeadline:
    deadline: date
    end: date


@dataclass(frozen=True)
class Schedule:
    missing: tuple[Missing, ...] = ()
    # The next possible end, or for a cancelled contract the end it reached.
    end: date | None = None
    # The last day on which notice for `end` is in time; none if no notice is
    # needed or notice is possible any day.
    deadline: date | None = None
    # A deadline that passed while its term still runs: the contract renewed.
    missed: MissedDeadline | None = None
    # The contract is over by its terms or by the user's word.
    term_over: bool = False
    steps: tuple[Step, ...] = ()


def _last_day(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def period_end(anchor: date, duration: Duration) -> date:
    """The last day of a term that starts on `anchor`."""
    if not duration.in_months:
        return anchor + timedelta(days=duration.days - 1)
    index = anchor.year * 12 + anchor.month - 1 + duration.months
    year, month = divmod(index, 12)
    month += 1
    if anchor.day > _last_day(year, month):
        return date(year, month, _last_day(year, month))
    return date(year, month, anchor.day) - timedelta(days=1)


def notice_end(given: date, notice: Duration) -> date:
    """The day a notice period ends if notice arrives on `given`."""
    if not notice.in_months:
        return given + timedelta(days=notice.days)
    return add_months(given, notice.months)


def latest_notice_day(end: date, notice: Duration) -> date:
    """The latest day from which the notice period ends by `end`."""
    if not notice.in_months:
        return end - timedelta(days=notice.days)
    earlier = add_months(end, -notice.months)
    if end.day == _last_day(end.year, end.month):
        # Notice on any later day of that month also ends on this month end.
        return earlier.replace(day=_last_day(earlier.year, earlier.month))
    return earlier


@dataclass(frozen=True)
class _Term:
    index: int
    end: date
    deadline: date | None
    # How the end and the deadline were derived.
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class _Renewal:
    """The end of the term after `times` renewals, for `times` from one."""

    period: Duration
    # The first day of the counting: the start of the contract, or the day
    # after the first term if the units differ or the user set that end.
    anchor: date
    # Months or days of the first term counted from the anchor.
    offset: int

    def end(self, times: int) -> date:
        each = self.period.months if self.period.in_months else self.period.days
        unit = Unit.MONTHS if self.period.in_months else Unit.DAYS
        return period_end(self.anchor, Duration(self.offset + each * times, unit))


@dataclass(frozen=True)
class _Terms:
    """The consecutive terms of a contract whose terms are complete."""

    first_end: date
    base: tuple[Step, ...]
    renewal: Renewal
    renewed: _Renewal | None
    notice: Duration | None
    manual_deadline: date | None
    start: date | None

    def term(self, index: int) -> _Term:
        end, steps = self.first_end, self.base
        if index > 0 and self.renewed is not None:
            end = self.renewed.end(index)
            steps = (*steps, Step(StepKind.RENEWALS, end, self.renewed.period, index))
        if index == 0 and self.manual_deadline is not None:
            deadline = self.manual_deadline
            return _Term(
                index, end, deadline, (*steps, Step(StepKind.MANUAL_DEADLINE, deadline))
            )
        if self.renewal is Renewal.NONE or self.notice is None:
            return _Term(index, end, None, steps)
        deadline = latest_notice_day(end, self.notice)
        notice_step = Step(StepKind.NOTICE_PERIOD, deadline, self.notice)
        return _Term(index, end, deadline, (*steps, notice_step))

    def first_in_time(self, day: date) -> tuple[_Term, _Term | None]:
        """The first term whose deadline is on or after `day`, and the one before.

        Only for contracts that renew by a fixed period, so a later term always
        comes.
        """
        index = self._skipped(day)
        previous = None
        while True:
            current = self.term(index)
            # Without a minimum term the first term ends before the start.
            exists = self.start is None or current.end >= self.start
            if exists and current.deadline is not None and current.deadline >= day:
                return current, previous
            if exists:
                previous = current
            index += 1

    def _skipped(self, day: date) -> int:
        """A term that ends before `day`, so that daily renewals over decades
        are not walked one by one. Terms in months are few enough."""
        if self.renewed is None or self.renewed.period.in_months:
            return 0
        return max(0, (day - self.first_end).days // self.renewed.period.days - 1)


def _complete(terms: Terms) -> _Terms | tuple[Missing, ...]:
    """The terms ready for counting, or what is missing for that."""
    missing = []
    first: tuple[date, tuple[Step, ...]] | None = None
    if terms.manual_end is not None:
        first = terms.manual_end, (Step(StepKind.MANUAL_END, terms.manual_end),)
    else:
        if terms.start is None:
            missing.append(Missing.START)
        if terms.minimum_term is None:
            missing.append(Missing.MINIMUM_TERM)
        if terms.start is not None and terms.minimum_term is not None:
            end = period_end(terms.start, terms.minimum_term)
            first = (
                end,
                (
                    Step(StepKind.START, terms.start),
                    Step(StepKind.MINIMUM_TERM, end, terms.minimum_term),
                ),
            )
    if terms.renewal is None:
        missing.append(Missing.RENEWAL)
    if terms.renewal is Renewal.FIXED and terms.renewal_period is None:
        missing.append(Missing.RENEWAL_PERIOD)
    needs_notice = terms.renewal in (Renewal.FIXED, Renewal.INDEFINITE)
    if needs_notice and terms.notice_period is None:
        missing.append(Missing.NOTICE_PERIOD)
    if terms.status is ContractStatus.CANCELLED and terms.cancelled_on is None:
        missing.append(Missing.CANCELLED_ON)
    if missing or first is None or terms.renewal is None:
        return tuple(missing)
    first_end, base = first
    return _Terms(
        first_end=first_end,
        base=base,
        renewal=terms.renewal,
        renewed=_renewal_of(terms, first_end),
        notice=terms.notice_period,
        manual_deadline=terms.manual_deadline,
        start=None if terms.manual_end is not None else terms.start,
    )


def _renewal_of(terms: Terms, first_end: date) -> _Renewal | None:
    period = terms.renewal_period
    if terms.renewal is not Renewal.FIXED or period is None:
        return None
    term, start = terms.minimum_term, terms.start
    if (
        terms.manual_end is None
        and start is not None
        and term is not None
        and term.in_months == period.in_months
    ):
        # Counted from the start, so month ends do not drift.
        offset = term.months if term.in_months else term.days
        return _Renewal(period, start, offset)
    return _Renewal(period, first_end + timedelta(days=1), 0)


_DEADLINE_STEPS = (StepKind.NOTICE_PERIOD, StepKind.MANUAL_DEADLINE)


def schedule(terms: Terms, today: date) -> Schedule:
    """The next end, its deadline, and how both were derived."""
    if terms.status is ContractStatus.ENDED:
        return Schedule(term_over=True)
    periods = _complete(terms)
    if isinstance(periods, tuple):
        return Schedule(missing=periods)
    if terms.cancelled_on is not None:
        return _cancelled(periods, terms.cancelled_on, today)
    if periods.renewal is Renewal.NONE:
        end = periods.first_end
        return Schedule(end=end, term_over=end < today, steps=periods.base)
    if periods.renewal is Renewal.INDEFINITE:
        return _indefinite(periods, today)
    current, previous = periods.first_in_time(today)
    missed = None
    if previous is not None and previous.deadline is not None and previous.end >= today:
        missed = MissedDeadline(previous.deadline, previous.end)
    return Schedule(
        end=current.end,
        deadline=current.deadline,
        missed=missed,
        steps=current.steps,
    )


def _indefinite(periods: _Terms, today: date) -> Schedule:
    first = periods.term(0)
    if first.deadline is not None and first.deadline >= today:
        return Schedule(end=first.end, deadline=first.deadline, steps=first.steps)
    missed = None
    if first.deadline is not None and first.end >= today:
        missed = MissedDeadline(first.deadline, first.end)
    end = _any_time_end(periods, today)
    return Schedule(end=end, missed=missed, steps=_any_time_steps(periods, end))


def _any_time_end(periods: _Terms, given: date) -> date:
    if periods.notice is None:
        # `_complete` requires one for indefinite contracts.
        raise ValueError("Indefinite contract without a notice period")
    return notice_end(given, periods.notice)


def _any_time_steps(periods: _Terms, end: date) -> tuple[Step, ...]:
    return (*periods.base, Step(StepKind.ANY_TIME, end, periods.notice))


def _cancelled(periods: _Terms, given: date, today: date) -> Schedule:
    if periods.renewal is Renewal.NONE:
        end, steps = periods.first_end, periods.base
    elif periods.renewal is Renewal.INDEFINITE:
        first = periods.term(0)
        if first.deadline is not None and first.deadline >= given:
            end, steps = first.end, periods.base
        else:
            end = _any_time_end(periods, given)
            steps = _any_time_steps(periods, end)
    else:
        term, _ = periods.first_in_time(given)
        end = term.end
        # Without the deadline: notice was given.
        steps = tuple(s for s in term.steps if s.kind not in _DEADLINE_STEPS)
    return Schedule(
        end=end,
        term_over=end < today,
        steps=(*steps, Step(StepKind.CANCELLED_ON, given)),
    )
