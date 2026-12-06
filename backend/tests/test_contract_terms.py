"""Contract dates: term ends, notice deadlines, renewals, and missing terms."""

from datetime import date

import pytest

from finance_overview.contract_terms import (
    ContractStatus,
    Duration,
    Missing,
    Renewal,
    StepKind,
    Terms,
    Unit,
    latest_notice_day,
    period_end,
    schedule,
)

MONTH = Duration(1, Unit.MONTHS)
YEAR = Duration(1, Unit.YEARS)
THREE_MONTHS = Duration(3, Unit.MONTHS)


def yearly_contract(**changes: object) -> Terms:
    values: dict[str, object] = {
        "start": date(2025, 1, 1),
        "minimum_term": Duration(24, Unit.MONTHS),
        "renewal": Renewal.FIXED,
        "renewal_period": YEAR,
        "notice_period": THREE_MONTHS,
    }
    return Terms(**(values | changes))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("anchor", "duration", "end"),
    [
        (date(2025, 1, 1), Duration(12, Unit.MONTHS), date(2025, 12, 31)),
        (date(2025, 1, 15), MONTH, date(2025, 2, 14)),
        (date(2025, 3, 1), MONTH, date(2025, 3, 31)),
        # The corresponding day is missing: the term ends on the month's last day.
        (date(2025, 1, 31), MONTH, date(2025, 2, 28)),
        (date(2024, 1, 31), MONTH, date(2024, 2, 29)),
        (date(2024, 1, 29), MONTH, date(2024, 2, 28)),
        (date(2025, 1, 30), MONTH, date(2025, 2, 28)),
        (date(2024, 2, 29), YEAR, date(2025, 2, 28)),
        (date(2024, 2, 29), Duration(4, Unit.YEARS), date(2028, 2, 28)),
        (date(2025, 12, 1), MONTH, date(2025, 12, 31)),
        (date(2025, 1, 1), Duration(30, Unit.DAYS), date(2025, 1, 30)),
        (date(2025, 2, 20), Duration(2, Unit.WEEKS), date(2025, 3, 5)),
        (date(2024, 2, 20), Duration(2, Unit.WEEKS), date(2024, 3, 4)),
        (date(2025, 1, 1), Duration(0, Unit.MONTHS), date(2024, 12, 31)),
    ],
)
def test_period_end(anchor: date, duration: Duration, end: date) -> None:
    assert period_end(anchor, duration) == end


@pytest.mark.parametrize(
    ("end", "notice", "deadline"),
    [
        (date(2026, 12, 31), THREE_MONTHS, date(2026, 9, 30)),
        (date(2026, 6, 30), MONTH, date(2026, 5, 31)),
        # A month end: notice on the last day of the month before still runs out.
        (date(2025, 2, 28), MONTH, date(2025, 1, 31)),
        (date(2024, 2, 29), MONTH, date(2024, 1, 31)),
        (date(2026, 3, 30), MONTH, date(2026, 2, 28)),
        (date(2028, 3, 30), MONTH, date(2028, 2, 29)),
        (date(2026, 3, 14), MONTH, date(2026, 2, 14)),
        (date(2026, 12, 31), YEAR, date(2025, 12, 31)),
        (date(2025, 2, 28), YEAR, date(2024, 2, 29)),
        (date(2026, 3, 10), Duration(14, Unit.DAYS), date(2026, 2, 24)),
        (date(2024, 3, 10), Duration(14, Unit.DAYS), date(2024, 2, 25)),
        (date(2026, 3, 10), Duration(6, Unit.WEEKS), date(2026, 1, 27)),
        (date(2026, 3, 10), Duration(0, Unit.DAYS), date(2026, 3, 10)),
    ],
)
def test_latest_notice_day(end: date, notice: Duration, deadline: date) -> None:
    assert latest_notice_day(end, notice) == deadline


def test_deadline_within_the_minimum_term() -> None:
    result = schedule(yearly_contract(), date(2025, 6, 1))

    assert result.missing == ()
    assert result.end == date(2026, 12, 31)
    assert result.deadline == date(2026, 9, 30)
    assert result.missed is None
    assert [step.kind for step in result.steps] == [
        StepKind.START,
        StepKind.MINIMUM_TERM,
        StepKind.NOTICE_PERIOD,
    ]
    assert result.steps[1].day == date(2026, 12, 31)
    assert result.steps[1].duration == Duration(24, Unit.MONTHS)


def test_deadline_day_itself_is_still_in_time() -> None:
    result = schedule(yearly_contract(), date(2026, 9, 30))

    assert result.deadline == date(2026, 9, 30)
    assert result.missed is None


def test_passed_deadline_moves_on_and_stays_visible_as_missed() -> None:
    result = schedule(yearly_contract(), date(2026, 10, 1))

    assert result.end == date(2027, 12, 31)
    assert result.deadline == date(2027, 9, 30)
    assert result.missed is not None
    assert result.missed.deadline == date(2026, 9, 30)
    assert result.missed.end == date(2026, 12, 31)
    renewals = [step for step in result.steps if step.kind is StepKind.RENEWALS]
    assert renewals[0].times == 1
    assert renewals[0].day == date(2027, 12, 31)


def test_missed_deadline_disappears_once_its_term_is_over() -> None:
    result = schedule(yearly_contract(), date(2027, 1, 1))

    assert result.end == date(2027, 12, 31)
    assert result.missed is None


def test_many_renewals_count_from_the_start() -> None:
    terms = yearly_contract(
        start=date(2020, 1, 31),
        minimum_term=MONTH,
        renewal_period=MONTH,
        notice_period=Duration(14, Unit.DAYS),
    )

    result = schedule(terms, date(2026, 5, 10))

    # Counted from the 31st: May 31 exists, so the term ends a day before.
    assert result.end == date(2026, 5, 30)
    assert result.deadline == date(2026, 5, 16)
    renewals = [step for step in result.steps if step.kind is StepKind.RENEWALS]
    assert renewals[0].times == 75


def test_leap_year_start_renews_on_february_28() -> None:
    terms = yearly_contract(start=date(2024, 2, 29), minimum_term=YEAR)

    result = schedule(terms, date(2027, 1, 1))

    assert result.end == date(2028, 2, 28)
    assert result.deadline == date(2027, 11, 28)


def test_weekly_renewal_after_a_term_in_months() -> None:
    terms = yearly_contract(
        start=date(2026, 1, 1),
        minimum_term=MONTH,
        renewal_period=Duration(1, Unit.WEEKS),
        notice_period=Duration(3, Unit.DAYS),
    )

    result = schedule(terms, date(2026, 2, 10))

    # Terms: until Jan 31, then a week each: Feb 7, Feb 14.
    assert result.end == date(2026, 2, 14)
    assert result.deadline == date(2026, 2, 11)


def test_daily_renewals_over_many_years_are_found_quickly() -> None:
    terms = yearly_contract(
        start=date(1900, 1, 1),
        minimum_term=Duration(1, Unit.DAYS),
        renewal_period=Duration(1, Unit.DAYS),
        notice_period=Duration(0, Unit.DAYS),
    )

    result = schedule(terms, date(2026, 5, 10))

    assert result.end == date(2026, 5, 10)
    assert result.deadline == date(2026, 5, 10)


def test_contract_without_renewal_ends_without_notice() -> None:
    terms = yearly_contract(
        renewal=Renewal.NONE, renewal_period=None, notice_period=None
    )

    running = schedule(terms, date(2026, 12, 31))
    over = schedule(terms, date(2027, 1, 1))

    assert running.missing == ()
    assert running.end == date(2026, 12, 31)
    assert running.deadline is None
    assert running.term_over is False
    assert over.term_over is True


def test_indefinite_contract_before_the_minimum_term_ends() -> None:
    terms = yearly_contract(renewal=Renewal.INDEFINITE, renewal_period=None)

    result = schedule(terms, date(2026, 3, 1))

    assert result.end == date(2026, 12, 31)
    assert result.deadline == date(2026, 9, 30)


def test_indefinite_contract_ends_any_time_after_the_minimum_term() -> None:
    terms = yearly_contract(
        renewal=Renewal.INDEFINITE, renewal_period=None, notice_period=MONTH
    )

    result = schedule(terms, date(2027, 3, 15))

    assert result.end == date(2027, 4, 15)
    assert result.deadline is None
    assert result.steps[-1].kind is StepKind.ANY_TIME
    assert result.steps[-1].day == date(2027, 4, 15)


def test_indefinite_contract_shows_a_just_missed_minimum_term_end() -> None:
    terms = yearly_contract(
        renewal=Renewal.INDEFINITE, renewal_period=None, notice_period=MONTH
    )

    result = schedule(terms, date(2026, 12, 15))

    assert result.end == date(2027, 1, 15)
    assert result.missed is not None
    assert result.missed.end == date(2026, 12, 31)


@pytest.mark.parametrize(
    ("changes", "missing"),
    [
        ({"start": None}, (Missing.START,)),
        ({"minimum_term": None}, (Missing.MINIMUM_TERM,)),
        ({"renewal": None}, (Missing.RENEWAL,)),
        ({"renewal_period": None}, (Missing.RENEWAL_PERIOD,)),
        ({"notice_period": None}, (Missing.NOTICE_PERIOD,)),
        (
            {
                "renewal": Renewal.INDEFINITE,
                "renewal_period": None,
                "notice_period": None,
            },
            (Missing.NOTICE_PERIOD,),
        ),
        (
            {"start": None, "minimum_term": None, "notice_period": None},
            (Missing.START, Missing.MINIMUM_TERM, Missing.NOTICE_PERIOD),
        ),
        (
            {"status": ContractStatus.CANCELLED},
            (Missing.CANCELLED_ON,),
        ),
    ],
)
def test_missing_terms_give_no_dates(
    changes: dict[str, object], missing: tuple[Missing, ...]
) -> None:
    result = schedule(yearly_contract(**changes), date(2026, 1, 1))

    assert result.missing == missing
    assert result.end is None
    assert result.deadline is None
    assert result.missed is None
    assert result.steps == ()


def test_manual_end_replaces_start_and_minimum_term() -> None:
    terms = yearly_contract(
        start=None,
        minimum_term=None,
        manual_end=date(2026, 8, 31),
        manual_deadline=date(2026, 5, 15),
    )

    result = schedule(terms, date(2026, 1, 1))

    assert result.missing == ()
    assert result.end == date(2026, 8, 31)
    assert result.deadline == date(2026, 5, 15)
    assert [step.kind for step in result.steps] == [
        StepKind.MANUAL_END,
        StepKind.MANUAL_DEADLINE,
    ]


def test_terms_after_a_manual_end_renew_from_it() -> None:
    terms = yearly_contract(
        manual_end=date(2026, 8, 31), manual_deadline=date(2026, 5, 15)
    )

    result = schedule(terms, date(2026, 5, 16))

    assert result.end == date(2027, 8, 31)
    # Later terms use the notice period, not the manual deadline.
    assert result.deadline == date(2027, 5, 31)
    assert result.missed is not None
    assert result.missed.deadline == date(2026, 5, 15)
    assert [step.kind for step in result.steps] == [
        StepKind.MANUAL_END,
        StepKind.RENEWALS,
        StepKind.NOTICE_PERIOD,
    ]


def test_manual_end_without_a_deadline_uses_the_notice_period() -> None:
    terms = yearly_contract(manual_end=date(2026, 8, 31))

    result = schedule(terms, date(2026, 1, 1))

    assert result.deadline == date(2026, 5, 31)


def test_cancelled_contract_ends_at_the_first_term_end_in_time() -> None:
    terms = yearly_contract(
        status=ContractStatus.CANCELLED, cancelled_on=date(2026, 10, 2)
    )

    running = schedule(terms, date(2027, 6, 1))
    over = schedule(terms, date(2028, 1, 1))

    assert running.end == date(2027, 12, 31)
    assert running.deadline is None
    assert running.missed is None
    assert running.term_over is False
    assert running.steps[-1].kind is StepKind.CANCELLED_ON
    assert over.term_over is True


def test_cancelled_indefinite_contract_ends_after_the_notice_period() -> None:
    terms = yearly_contract(
        renewal=Renewal.INDEFINITE,
        renewal_period=None,
        notice_period=MONTH,
        status=ContractStatus.CANCELLED,
        cancelled_on=date(2027, 3, 31),
    )

    assert schedule(terms, date(2027, 4, 1)).end == date(2027, 4, 30)


def test_ended_contract_has_no_dates_and_misses_nothing() -> None:
    terms = Terms(status=ContractStatus.ENDED)

    result = schedule(terms, date(2026, 1, 1))

    assert result.missing == ()
    assert result.end is None
    assert result.deadline is None
    assert result.term_over is True
