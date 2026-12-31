"""The Bitstamp export, read into transactions."""

from datetime import date
from decimal import Decimal

import pytest
from bitstamp_documents import HEADER, export, movement, trade

from finance_overview.money import Money
from finance_overview.parsers import broker_csv
from finance_overview.parsers.broker_csv import BITSTAMP
from finance_overview.statements import Problem, SecurityKind, StatementFileError


def read(*rows: tuple[str, ...]):
    (statement,) = broker_csv.parse_broker_csv(export(*rows), BITSTAMP).statements
    return statement.transactions


def test_a_purchase_has_a_quantity_and_a_separate_fee() -> None:
    bought, fee = read(trade())

    assert bought.kind is SecurityKind.BUY
    assert (bought.symbol, bought.security_name) == ("BTC", "BTC")
    assert bought.quantity == Decimal("0.5")
    assert bought.price == Decimal("2000")
    assert bought.amount == Money(-1000_00, "EUR")
    assert bought.booking_date == date(2026, 3, 3)
    assert bought.bank_reference == "trade-1"
    assert not bought.reversal
    assert (fee.kind, fee.amount) == (SecurityKind.FEE, Money(-5_00, "EUR"))
    assert fee.bank_reference == "trade-1:fee"
    assert fee.quantity is None
    assert [bought.position, fee.position] == [0, 1]


def test_a_sale_receives_cash_and_still_costs_a_fee() -> None:
    sold, fee = read(trade(Subtype="Sell"))

    assert sold.kind is SecurityKind.SELL
    assert sold.quantity == Decimal("-0.5")
    assert sold.amount == Money(1000_00, "EUR")
    assert fee.amount == Money(-5_00, "EUR")


@pytest.mark.parametrize(
    ("written", "minor"),
    [
        ("1.23499", [-123]),
        ("1.23500", [-124]),
        ("1.24500", [-125]),
        ("0.00500", [-1]),
        ("0.00499", []),
        ("0.00000", []),
        ("", []),
    ],
)
def test_only_the_fee_is_rounded_half_up(written: str, minor: list[int]) -> None:
    currency = "EUR" if written else ""
    _, *fees = read(trade(Fee=written, Fee_currency=currency))

    assert [fee.amount.amount_minor for fee in fees] == minor


def test_the_price_is_dropped_in_another_currency() -> None:
    assert read(trade(Rate_currency="USD"))[0].price is None


def test_money_is_deposited_and_withdrawn() -> None:
    paid_in, paid_out, fee = read(
        movement(),
        movement(
            "Withdrawal", ID="out", Amount="700.00", Fee="3.00", Fee_currency="EUR"
        ),
    )

    assert (paid_in.kind, paid_in.amount) == (
        SecurityKind.DEPOSIT,
        Money(1200_00, "EUR"),
    )
    assert (paid_out.kind, paid_out.amount) == (
        SecurityKind.WITHDRAWAL,
        Money(-700_00, "EUR"),
    )
    assert fee.amount == Money(-3_00, "EUR")
    assert {part.symbol for part in (paid_in, paid_out, fee)} == {None}


def test_coins_that_move_are_transfers_without_money() -> None:
    arrived, left = read(
        movement(Amount="2.00000000", Amount_currency="ETH"),
        movement(
            "Withdrawal",
            Amount="1.00000000",
            Amount_currency="ETH",
            Fee="0.00100000",
            Fee_currency="ETH",
        ),
    )

    assert arrived.kind is SecurityKind.TRANSFER_IN
    assert (arrived.quantity, arrived.amount) == (Decimal(2), Money(0, "EUR"))
    assert left.kind is SecurityKind.TRANSFER_OUT
    # The fee in coins leaves the holding as well.
    assert left.quantity == Decimal("-1.001")


@pytest.mark.parametrize(
    ("row", "problem", "column"),
    [
        (movement("Staking"), Problem.UNKNOWN_TRANSACTION_TYPE, "Type"),
        (movement(""), Problem.MISSING_ELEMENT, "Type"),
        (movement(Subtype="Other"), Problem.UNKNOWN_TRANSACTION_TYPE, "Subtype"),
        (trade(Subtype="Swap"), Problem.UNKNOWN_TRANSACTION_TYPE, "Subtype"),
        (trade(Subtype=""), Problem.MISSING_ELEMENT, "Subtype"),
        (trade(ID=""), Problem.MISSING_ELEMENT, "ID"),
        (trade(Datetime="2026-03-03"), Problem.INVALID_DATE, "Datetime"),
        (trade(Datetime="2026-02-30T10:00:00Z"), Problem.INVALID_DATE, "Datetime"),
        (trade(Datetime="2026-03-03T25:00:00Z"), Problem.INVALID_DATE, "Datetime"),
        (
            trade(Datetime="2026-03-03T10:00:00+01:00"),
            Problem.INVALID_DATE,
            "Datetime",
        ),
        (trade(Amount="-0.5"), Problem.INVALID_VALUE, "Amount"),
        (trade(Amount="0.00000000"), Problem.INVALID_VALUE, "Amount"),
        (trade(Amount_currency="USD"), Problem.INVALID_VALUE, "Amount currency"),
        (trade(Value_currency="BTC"), Problem.INVALID_VALUE, "Value currency"),
        (trade(Value="1000.005"), Problem.INVALID_AMOUNT, "Value"),
        (trade(Value="-1000.00"), Problem.INVALID_AMOUNT, "Value"),
        (trade(Value="0.00"), Problem.AMBIGUOUS_AMOUNT, "Value"),
        (trade(Fee="-1.00"), Problem.INVALID_AMOUNT, "Fee"),
        (trade(Fee_currency=""), Problem.MISSING_ELEMENT, "Fee currency"),
        (trade(Fee_currency="BTC"), Problem.INVALID_VALUE, "Fee currency"),
        (movement(Amount="0.00"), Problem.AMBIGUOUS_AMOUNT, "Amount"),
        (movement(Amount="1.005"), Problem.INVALID_AMOUNT, "Amount"),
    ],
)
def test_unclear_rows_fail_with_their_place(
    row: tuple[str, ...], problem: Problem, column: str
) -> None:
    with pytest.raises(StatementFileError) as error:
        read(movement(), row)

    assert error.value.problem is problem
    assert error.value.location.line == 3
    assert error.value.location.column == HEADER.index(column) + 1
