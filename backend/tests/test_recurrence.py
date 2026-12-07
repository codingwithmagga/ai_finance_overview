"""Which payments form a series: the rules, without a database."""

from datetime import date, timedelta

import pytest

from finance_overview.recurrence import (
    Interval,
    Payment,
    PriceChange,
    Reason,
    add_months,
    classify,
    detect,
    group_key,
    merchant_of,
    next_day,
    periods_per_year,
    summarize,
)


class Ledger:
    """Builds invented payments with increasing IDs."""

    def __init__(self) -> None:
        self.payments: list[Payment] = []

    def add(
        self,
        day: date,
        minor: int = -999,
        key: str = "counterparty:invented streaming",
        currency: str = "EUR",
    ) -> Payment:
        payment = Payment(len(self.payments) + 1, day, minor, currency, key)
        self.payments.append(payment)
        return payment

    def monthly(self, year: int, months: range, day: int = 3, **options) -> None:
        for month in months:
            self.add(date(year, month, day), **options)


def ids(series) -> list[int]:
    return [p.id for p in series.payments]


def test_a_monthly_series_is_found() -> None:
    ledger = Ledger()
    ledger.monthly(2026, range(1, 7))

    [found] = detect(ledger.payments)

    assert found.interval is Interval.MONTHLY
    assert ids(found) == [1, 2, 3, 4, 5, 6]


def test_two_payments_are_no_series() -> None:
    ledger = Ledger()
    ledger.monthly(2026, range(1, 3))

    assert detect(ledger.payments) == []


def test_weekends_and_shifted_days_are_tolerated() -> None:
    ledger = Ledger()
    for day in (date(2026, 1, 30), date(2026, 3, 2), date(2026, 3, 31)):
        ledger.add(day)
    ledger.add(date(2026, 4, 28))
    ledger.add(date(2026, 6, 1))

    [found] = detect(ledger.payments)

    assert found.interval is Interval.MONTHLY
    assert len(found.payments) == 5


def test_month_ends_are_tolerated() -> None:
    ledger = Ledger()
    for day in (date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)):
        ledger.add(day)

    [found] = detect(ledger.payments)

    assert found.interval is Interval.MONTHLY


@pytest.mark.parametrize(
    ("step", "interval"),
    [
        (7, Interval.WEEKLY),
        (91, Interval.QUARTERLY),
        (365, Interval.YEARLY),
    ],
)
def test_other_intervals(step: int, interval: Interval) -> None:
    ledger = Ledger()
    day = date(2022, 1, 3)
    for _ in range(4):
        ledger.add(day)
        day += timedelta(days=step)

    [found] = detect(ledger.payments)

    assert found.interval is interval


def test_a_price_change_keeps_the_series_together() -> None:
    ledger = Ledger()
    ledger.monthly(2026, range(1, 4), minor=-999)
    ledger.monthly(2026, range(4, 7), minor=-1199)

    [found] = detect(ledger.payments)

    assert [p.amount_minor for p in found.payments] == [-999] * 3 + [-1199] * 3


def test_a_jump_beyond_the_tolerance_splits_a_counterparty_series() -> None:
    ledger = Ledger()
    ledger.monthly(2026, range(1, 4), minor=-999)
    ledger.monthly(2026, range(4, 7), minor=-5000)

    assert [ids(s) for s in detect(ledger.payments)] == [[4, 5, 6], [1, 2, 3]]


def test_one_mandate_may_change_its_amount_freely() -> None:
    ledger = Ledger()
    key = "mandate:DE00ZZZ00000000001|M-1"
    for month, minor in enumerate((-999, -1999, -3999, -999), start=1):
        ledger.add(date(2026, month, 3), minor, key=key)

    [found] = detect(ledger.payments)

    assert len(found.payments) == 4
    assert found.basis == "mandate"


def test_a_pause_does_not_end_the_series() -> None:
    ledger = Ledger()
    for month in (1, 2, 3, 6, 7):
        ledger.add(date(2026, month, 3))

    [found] = detect(ledger.payments)

    assert len(found.payments) == 5
    assert found.interval is Interval.MONTHLY


def test_a_very_long_pause_starts_a_new_series() -> None:
    ledger = Ledger()
    ledger.monthly(2025, range(1, 4))
    ledger.monthly(2026, range(1, 4))

    found = detect(ledger.payments)

    assert [ids(s) for s in found] == [[4, 5, 6], [1, 2, 3]]


def test_several_contracts_with_one_provider_stay_apart() -> None:
    ledger = Ledger()
    for month in range(1, 6):
        ledger.add(date(2026, month, 3), -999)
        ledger.add(date(2026, month, 5), -399)

    found = detect(ledger.payments)

    assert sorted(ids(s) for s in found) == [
        [1, 3, 5, 7, 9],
        [2, 4, 6, 8, 10],
    ]


def test_contracts_with_one_creditor_but_other_mandates_stay_apart() -> None:
    ledger = Ledger()
    for month in range(1, 5):
        ledger.add(date(2026, month, 3), -999, key="mandate:CRED|A")
        ledger.add(date(2026, month, 3), -999, key="mandate:CRED|B")

    found = detect(ledger.payments)

    assert sorted(len(s.payments) for s in found) == [4, 4]
    assert {s.key for s in found} == {"mandate:CRED|A", "mandate:CRED|B"}


def test_a_yearly_mandate_needs_two_payments_but_a_counterparty_three() -> None:
    ledger = Ledger()
    ledger.add(date(2024, 5, 2), -6000, key="mandate:CRED|Y")
    ledger.add(date(2025, 5, 2), -6000, key="mandate:CRED|Y")
    ledger.add(date(2024, 5, 2), -6000)
    ledger.add(date(2025, 5, 2), -6000)

    [found] = detect(ledger.payments)

    assert found.key == "mandate:CRED|Y"


def test_frequent_irregular_purchases_are_no_subscription() -> None:
    ledger = Ledger()
    key = "counterparty:invented market"
    day = date(2026, 1, 1)
    for step, minor in zip(
        (2, 3, 1, 5, 2, 7, 1, 3, 2, 6, 1, 4, 2, 3, 5, 1),
        (-1850, -4210, -990, -2575, -3120, -1420, -5600, -2210) * 2,
        strict=True,
    ):
        day += timedelta(days=step)
        ledger.add(day, minor, key=key)

    assert detect(ledger.payments) == []


def test_a_regular_series_between_other_purchases_is_still_found() -> None:
    ledger = Ledger()
    key = "counterparty:invented gym"
    for month in range(1, 7):
        ledger.add(date(2026, month, 1), -2990, key=key)
    ledger.add(date(2026, 2, 17), -1500, key=key)
    ledger.add(date(2026, 4, 9), -800, key=key)

    [found] = detect(ledger.payments)

    assert len(found.payments) == 6


def test_currencies_are_never_mixed() -> None:
    ledger = Ledger()
    ledger.add(date(2026, 1, 3), currency="EUR")
    ledger.add(date(2026, 2, 3), currency="USD")
    ledger.add(date(2026, 3, 3), currency="EUR")

    assert detect(ledger.payments) == []


def test_a_payment_belongs_to_one_series_only() -> None:
    ledger = Ledger()
    ledger.monthly(2026, range(1, 7))
    ledger.monthly(2026, range(1, 7), day=4)

    found = detect(ledger.payments)
    seen = [i for s in found for i in ids(s)]

    assert len(seen) == len(set(seen))


def test_detection_does_not_depend_on_the_order_of_the_input() -> None:
    ledger = Ledger()
    ledger.monthly(2026, range(1, 7))

    assert detect(list(reversed(ledger.payments))) == detect(ledger.payments)


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        ([7, 7, 8], Interval.WEEKLY),
        ([30, 31, 28], Interval.MONTHLY),
        ([91, 92], Interval.QUARTERLY),
        ([365, 366], Interval.YEARLY),
        ([61, 30, 31], Interval.MONTHLY),
        ([20, 50], None),
        ([], None),
    ],
)
def test_classify(days: list[int], expected: Interval | None) -> None:
    start = date(2026, 1, 1)
    stamps = [start]
    for gap in days:
        stamps.append(stamps[-1] + timedelta(days=gap))

    assert classify(stamps) is expected


@pytest.mark.parametrize(
    ("interval", "last", "expected"),
    [
        (Interval.WEEKLY, date(2026, 1, 30), date(2026, 2, 6)),
        (Interval.MONTHLY, date(2026, 1, 31), date(2026, 2, 28)),
        (Interval.MONTHLY, date(2026, 12, 15), date(2027, 1, 15)),
        (Interval.QUARTERLY, date(2026, 11, 30), date(2027, 2, 28)),
        (Interval.YEARLY, date(2024, 2, 29), date(2025, 2, 28)),
    ],
)
def test_next_day(interval: Interval, last: date, expected: date) -> None:
    assert next_day(interval, last) == expected


def test_payments_per_year() -> None:
    assert [periods_per_year(i) for i in Interval] == [52, 12, 4, 1]


def test_group_key_prefers_creditor_and_mandate() -> None:
    assert (
        group_key(" de00 zzz00000000001", "m-1", "Invented Streaming")
        == "mandate:DE00ZZZ00000000001|M-1"
    )
    assert group_key(None, "m-1", "Invented Streaming") == (
        "counterparty:invented streaming"
    )
    assert group_key("DE00ZZZ00000000001", None, "  Invented   STREAMING ") == (
        "counterparty:invented streaming"
    )
    assert group_key(None, None, None) is None
    assert group_key(None, None, "   ") is None


# Invented purposes in the shapes a payment service prints them in.
PURCHASE = (
    "1234567890/PP.1234.PP/. Invented Shop Ltd, Ihr Einkauf bei Invented Shop Ltd"
)


@pytest.mark.parametrize(
    ("purpose", "merchant"),
    [
        (PURCHASE, "Invented Shop Ltd"),
        (
            f"{PURCHASE} EREF: 111 MREF: 222 CRED: LU00ZZZ0000000000000000001 "
            "IBAN: LU00000000000000000 BIC: INVENTED",
            "Invented Shop Ltd",
        ),
        (
            "12345/. Invented Streaming GmbH, Ihr Einkauf bei Invented Streaming "
            "GmbH EREF: 111 MREF: 222 CRED: L 333",
            "Invented Streaming GmbH",
        ),
        (
            "12345 . Invented Phones BV, Ihr Einkauf bei Invented Phones BV "
            "EREF: 111 PP.1234.PP PAYPAL MREF: 222",
            "Invented Phones BV",
        ),
        ("Ihr Einkauf bei Invented\nShop  Ltd\nEREF+111", "Invented Shop Ltd"),
        ("Ihr Einkauf bei Invented Shop Ltd.", "Invented Shop Ltd"),
        ("Miete Juni", None),
        ("Ihr Einkauf bei ", None),
        ("Ihr Einkauf bei EREF: 111", None),
        (None, None),
    ],
)
def test_merchant_of_a_purchase_through_a_payment_service(
    purpose: str | None, merchant: str | None
) -> None:
    assert merchant_of(purpose) == merchant


def test_group_key_prefers_the_merchant_of_a_payment_service() -> None:
    # A payment service debits every purchase with one mandate and its own
    # name, so only the merchant tells the purchases apart.
    assert (
        group_key("LU00ZZZ0000000000000000001", "m-1", "Invented Pay", PURCHASE)
        == "merchant:invented shop ltd"
    )
    assert group_key(None, None, "Invented Pay", "Rechnung 42") == (
        "counterparty:invented pay"
    )


def test_a_merchant_series_needs_stable_amounts() -> None:
    ledger = Ledger()
    for month, minor in zip(
        range(1, 7), (-1099, -63790, -1399, -2500, -899, -4999), strict=True
    ):
        ledger.add(date(2026, month, 3), minor, key="merchant:invented shop ltd")

    assert detect(ledger.payments) == []


def test_a_subscription_through_a_payment_service_is_found_by_its_merchant() -> None:
    ledger = Ledger()
    ledger.monthly(2026, range(1, 5), key="merchant:invented streaming")

    [found] = detect(ledger.payments)

    assert found.basis == "merchant"
    assert ids(found) == [1, 2, 3, 4]


def monthly_payments(*amounts: int, start: date = date(2026, 1, 3)) -> list[Payment]:
    return [
        Payment(i + 1, add_months(start, i), minor, "EUR", "counterparty:x")
        for i, minor in enumerate(amounts)
    ]


def test_summary_of_a_series_with_a_price_increase() -> None:
    payments = monthly_payments(-999, -999, -1199)

    summary = summarize(Interval.MONTHLY, payments, today=date(2026, 3, 20))

    assert summary.amount_minor == -1199
    assert summary.yearly_minor == -14388
    assert summary.monthly_minor == -1199
    assert summary.next_expected == date(2026, 4, 3)
    assert summary.missed == 0
    assert summary.price_changes == (PriceChange(date(2026, 3, 3), -999, -1199),)
    assert summary.reasons == (Reason.PRICE_INCREASE,)


def test_costs_of_other_intervals_are_whole_minor_units() -> None:
    weekly = summarize(
        Interval.WEEKLY, monthly_payments(-250, -250, -250), date(2026, 3, 4)
    )
    yearly = summarize(
        Interval.YEARLY, monthly_payments(-5999, -5999), date(2026, 3, 4)
    )

    assert weekly.yearly_minor == -13000
    assert weekly.monthly_minor == -1083
    assert yearly.monthly_minor == -500


def test_a_price_decrease_is_no_reason_to_cancel() -> None:
    summary = summarize(
        Interval.MONTHLY, monthly_payments(-1199, -999, -999), today=date(2026, 3, 20)
    )

    assert summary.reasons == ()
    assert len(summary.price_changes) == 1


def test_an_old_price_increase_is_no_reason_any_more() -> None:
    summary = summarize(
        Interval.MONTHLY,
        monthly_payments(-999, -1199, -1199),
        today=date(2028, 1, 1),
    )

    assert Reason.PRICE_INCREASE not in summary.reasons


def test_missed_payments_are_counted_after_the_tolerance() -> None:
    payments = monthly_payments(-999, -999, -999)  # last: 2026-03-03

    assert summarize(Interval.MONTHLY, payments, date(2026, 4, 8)).missed == 0
    on_time = summarize(Interval.MONTHLY, payments, date(2026, 4, 9))
    assert on_time.missed == 1
    assert on_time.reasons == (Reason.MISSED,)
    assert summarize(Interval.MONTHLY, payments, date(2026, 6, 20)).missed == 3


def test_an_ended_series_expects_nothing() -> None:
    summary = summarize(
        Interval.MONTHLY,
        monthly_payments(-999, -999, -999),
        date(2027, 1, 1),
        ended=True,
    )

    assert summary.next_expected is None
    assert summary.missed == 0
    assert summary.reasons == ()


def test_weekly_shopping_with_very_different_amounts_is_no_subscription() -> None:
    ledger = Ledger()
    key = "counterparty:invented market"
    for week, minor in enumerate((-2500, -3300, -4100, -5000, -6200, -7600, -9100)):
        ledger.add(date(2026, 1, 2) + timedelta(days=7 * week), minor, key=key)

    assert detect(ledger.payments) == []


def test_identical_purchases_on_the_same_days_form_one_series() -> None:
    ledger = Ledger()
    for month in range(1, 7):
        ledger.add(date(2026, month, 9), -420)
        ledger.add(date(2026, month, 9), -420)

    found = detect(ledger.payments)

    assert [len(s.payments) for s in found] == [6]


def test_different_amounts_on_the_same_days_stay_two_contracts() -> None:
    ledger = Ledger()
    for month in range(1, 7):
        ledger.add(date(2026, month, 9), -999)
        ledger.add(date(2026, month, 9), -399)

    assert sorted(len(s.payments) for s in detect(ledger.payments)) == [6, 6]


def test_a_chain_that_hops_over_most_of_its_periods_is_no_series() -> None:
    ledger = Ledger()
    key = "counterparty:invented market"
    # Weekly shopping where only some visits cost about the same.
    for week in (0, 1, 3, 4, 7, 10, 11, 14, 18, 21):
        ledger.add(date(2026, 1, 2) + timedelta(days=7 * week), -5000, key=key)

    assert detect(ledger.payments) == []


def test_three_weekly_payments_are_not_enough() -> None:
    ledger = Ledger()
    for week in range(3):
        ledger.add(date(2026, 1, 2) + timedelta(days=7 * week))

    assert detect(ledger.payments) == []
