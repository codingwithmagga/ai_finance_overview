"""Which periods of an account the imports cover."""

from datetime import date

import pytest

from finance_overview.coverage import covered_periods, gaps_between
from finance_overview.statements import Period


def january(start: int, end: int) -> Period:
    return Period(date(2026, 1, start), date(2026, 1, end))


@pytest.mark.parametrize(
    ("imported", "covered"),
    [
        ([], []),
        ([january(1, 5)], [january(1, 5)]),
        # Overlapping, in any order.
        ([january(4, 9), january(1, 5)], [january(1, 9)]),
        # One inside another.
        ([january(1, 9), january(3, 4)], [january(1, 9)]),
        # Adjacent days leave nothing out.
        ([january(1, 5), january(6, 9)], [january(1, 9)]),
        ([january(1, 5), january(7, 9)], [january(1, 5), january(7, 9)]),
    ],
)
def test_overlapping_and_adjacent_periods_are_merged(
    imported: list[Period], covered: list[Period]
) -> None:
    assert covered_periods(imported) == covered


def test_gaps_are_the_days_between_covered_periods() -> None:
    covered = [january(1, 5), january(7, 9), january(20, 25)]

    assert gaps_between(covered) == [january(6, 6), january(10, 19)]


def test_one_period_has_no_gap() -> None:
    assert gaps_between([january(1, 5)]) == []
