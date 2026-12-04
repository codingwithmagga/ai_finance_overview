"""The Trade Republic export, read into transactions."""

from datetime import date
from decimal import Decimal

import pytest
from broker_documents import (
    HEADER,
    ISIN_A,
    NAME_A,
    export,
    record,
    trade,
)

from finance_overview.money import Money
from finance_overview.parsers import broker_csv
from finance_overview.parsers.broker_csv import TRADE_REPUBLIC
from finance_overview.statements import (
    Problem,
    SecurityKind,
    StatementFileError,
    TransactionStatus,
)


def read(*rows: tuple[str, ...]):
    result = broker_csv.parse_broker_csv(export(*rows), TRADE_REPUBLIC)
    (statement,) = result.statements
    assert statement.account_iban is None
    return statement.transactions


def refused(data: bytes) -> StatementFileError:
    with pytest.raises(StatementFileError) as error:
        broker_csv.parse_broker_csv(data, TRADE_REPUBLIC)
    return error.value


def test_a_purchase_has_quantity_price_and_security() -> None:
    (bought,) = read(trade(price="100.25", shares="1.5", amount="-150.38"))

    assert bought.kind is SecurityKind.BUY
    assert bought.symbol == ISIN_A
    assert bought.security_name == NAME_A
    assert bought.quantity == Decimal("1.5")
    assert bought.price == Decimal("100.25")
    assert bought.amount == Money(-15_038, "EUR")
    assert bought.booking_date == date(2026, 3, 3)
    assert bought.status is TransactionStatus.BOOKED
    assert bought.bank_reference == "trade-1"
    assert not bought.reversal


def test_a_sale_removes_the_quantity() -> None:
    (sold,) = read(trade("SELL", shares="2"))

    assert sold.kind is SecurityKind.SELL
    assert sold.quantity == Decimal("-2")
    assert sold.amount == Money(15_000, "EUR")


def test_a_savings_plan_is_a_purchase_of_its_own_kind() -> None:
    (bought,) = read(trade("SAVINGS_PLAN_EXECUTED"))

    assert bought.kind is SecurityKind.SAVINGS_PLAN
    assert bought.quantity == Decimal("1.5")


def test_a_trade_with_the_wrong_cash_direction_is_a_reversal() -> None:
    reversed_purchase, reversed_sale = read(
        trade("BUY", amount="150", transaction_id="a"),
        trade("SELL", amount="-150", transaction_id="b"),
    )

    assert reversed_purchase.reversal
    assert reversed_purchase.quantity == Decimal("-1.5")
    assert reversed_sale.reversal
    assert reversed_sale.quantity == Decimal("1.5")


def test_fees_and_taxes_become_transactions_of_their_own() -> None:
    bought, fee, tax = read(trade(fee="-1.00", tax="-0.25"))

    assert (bought.position, fee.position, tax.position) == (0, 1, 2)
    assert (fee.kind, tax.kind) == (SecurityKind.FEE, SecurityKind.TAX)
    assert fee.amount == Money(-100, "EUR")
    assert tax.amount == Money(-25, "EUR")
    assert bought.amount == Money(-15_000, "EUR")
    # Each part keeps its own reference, so that a repeated import finds them.
    assert [t.bank_reference for t in (bought, fee, tax)] == [
        "trade-1",
        "trade-1:fee",
        "trade-1:tax",
    ]
    assert fee.quantity is None
    assert fee.symbol == ISIN_A


def test_empty_and_zero_fees_add_nothing() -> None:
    assert len(read(trade(fee="0.00", tax=""))) == 1


def test_dividends_and_interest() -> None:
    dividend, tax, interest = read(
        record(
            category="CORPORATE_ACTION",
            type="DIVIDEND",
            name=NAME_A,
            symbol=ISIN_A,
            shares="3",
            amount="4.20",
            tax="-1.10",
            transaction_id="d-1",
        ),
        record(category="CASH", type="INTEREST_PAYMENT", amount="0.31"),
    )

    assert dividend.kind is SecurityKind.DIVIDEND
    assert dividend.quantity is None
    assert dividend.symbol == ISIN_A
    assert (tax.kind, tax.amount) == (SecurityKind.TAX, Money(-110, "EUR"))
    assert interest.kind is SecurityKind.INTEREST
    assert interest.symbol is None
    assert interest.amount == Money(31, "EUR")


def test_a_fund_distribution_is_income_like_a_dividend() -> None:
    distribution, tax = read(
        record(
            category="CASH",
            type="DISTRIBUTION",
            asset_class="FUND",
            name=NAME_A,
            symbol=ISIN_A,
            amount="3.20",
            tax="-0.80",
            transaction_id="x-1",
        )
    )

    assert distribution.kind is SecurityKind.DIVIDEND
    assert distribution.amount == Money(320, "EUR")
    assert distribution.symbol == ISIN_A
    assert tax.kind is SecurityKind.TAX


def test_deposits_and_withdrawals_keep_the_other_account() -> None:
    deposit, withdrawal = read(
        record(
            category="CASH",
            type="CUSTOMER_INBOUND",
            amount="500.00",
            counterparty_name="Invented Person",
            counterparty_iban="de00 0000 0000 0000 0000 01",
            description="Invented deposit",
            payment_reference="REF 1",
            transaction_id="c-1",
        ),
        record(category="CASH", type="CUSTOMER_OUTBOUND", amount="-20.00"),
    )

    assert deposit.kind is SecurityKind.DEPOSIT
    assert deposit.counterparty_iban == "DE00000000000000000001"
    assert deposit.counterparty_name == "Invented Person"
    assert deposit.purpose == "Invented deposit\nREF 1"
    assert withdrawal.kind is SecurityKind.WITHDRAWAL
    assert not deposit.reversal
    assert not withdrawal.reversal


@pytest.mark.parametrize(
    ("type_", "amount", "kind"),
    [
        ("TRANSFER_INBOUND", "10.00", SecurityKind.DEPOSIT),
        ("CUSTOMER_INPAYMENT", "10.00", SecurityKind.DEPOSIT),
        ("TRANSFER_OUTBOUND", "-10.00", SecurityKind.WITHDRAWAL),
        ("CUSTOMER_OUTBOUND_REQUEST", "-10.00", SecurityKind.WITHDRAWAL),
        ("TRANSFER_INSTANT_OUTBOUND", "-10.00", SecurityKind.WITHDRAWAL),
    ],
)
def test_the_other_ways_money_moves_are_deposits_and_withdrawals(
    type_: str, amount: str, kind: SecurityKind
) -> None:
    (moved,) = read(record(category="CASH", type=type_, amount=amount))

    assert moved.kind is kind
    assert not moved.reversal


def test_a_tax_optimization_is_a_refunded_tax_and_no_reversal() -> None:
    (refund,) = read(record(category="CASH", type="TAX_OPTIMIZATION", amount="2.50"))

    assert refund.kind is SecurityKind.TAX
    assert refund.amount == Money(250, "EUR")
    assert not refund.reversal


def test_a_trade_without_a_counterparty_is_named_after_the_security() -> None:
    (bought,) = read(trade())

    assert bought.counterparty_name == NAME_A


@pytest.mark.parametrize(
    "shares",
    [
        "0.000000001",
        "123456.123456",
        "0.1",
        "1000000",
        "7",
        # Exports pad with zeros.
        "129.5672000000",
        "0.1234567891",
    ],
)
def test_quantities_are_read_exactly(shares: str) -> None:
    (bought,) = read(trade(shares=shares))

    assert bought.quantity == Decimal(shares)


@pytest.mark.parametrize("shares", ["-2", "-2.0000000000", "+2", "2"])
def test_the_sign_of_the_shares_in_the_file_does_not_matter(shares: str) -> None:
    # The cash decides the direction: a sale brings money in.
    (sold,) = read(trade("SELL", shares=shares))
    (bought,) = read(trade("BUY", shares=shares))

    assert sold.quantity == Decimal("-2")
    assert bought.quantity == Decimal("2")


def test_a_ticker_is_as_good_as_an_isin() -> None:
    (bought,) = read(trade(symbol="ETH", name="Invented Coin", shares="1.5717040000"))

    assert bought.symbol == "ETH"
    assert bought.quantity == Decimal("1.571704")


def test_padded_zeros_do_not_change_the_value() -> None:
    (bought,) = read(trade(shares="129.5672000000", price="12.3400000000"))

    assert bought.quantity == Decimal("129.5672")
    assert bought.price == Decimal("12.34")


def test_an_unknown_type_stops_the_import_at_its_cell() -> None:
    error = refused(
        export(trade(), record(category="CASH", type="CARD_TRANSACTION", amount="-1"))
    )

    assert error.problem is Problem.UNKNOWN_TRANSACTION_TYPE
    assert (error.location.line, error.location.column) == (3, 5)
    assert "CARD_TRANSACTION" not in str(error)


@pytest.mark.parametrize(
    ("values", "problem", "column"),
    [
        ({"shares": ""}, Problem.MISSING_ELEMENT, 9),
        ({"shares": "0"}, Problem.INVALID_VALUE, 9),
        ({"shares": "1,5"}, Problem.INVALID_VALUE, 9),
        ({"shares": "1." + "0" * 21}, Problem.INVALID_VALUE, 9),
        ({"shares": "1e3"}, Problem.INVALID_VALUE, 9),
        ({"shares": "--1"}, Problem.INVALID_VALUE, 9),
        ({"shares": "-0"}, Problem.INVALID_VALUE, 9),
        ({"symbol": ""}, Problem.MISSING_ELEMENT, 8),
        ({"symbol": "zz00invent01"}, Problem.INVALID_VALUE, 8),
        ({"symbol": "A B"}, Problem.INVALID_VALUE, 8),
        ({"symbol": "X" * 21}, Problem.INVALID_VALUE, 8),
        ({"price": "abc"}, Problem.INVALID_VALUE, 10),
        ({"price": "-1"}, Problem.INVALID_VALUE, 10),
        ({"amount": ""}, Problem.MISSING_ELEMENT, 11),
        ({"amount": "0"}, Problem.AMBIGUOUS_AMOUNT, 11),
        ({"amount": "-1,50"}, Problem.INVALID_AMOUNT, 11),
        ({"amount": "-1.505"}, Problem.INVALID_AMOUNT, 11),
        ({"fee": "x"}, Problem.INVALID_AMOUNT, 12),
        ({"tax": "1.001"}, Problem.INVALID_AMOUNT, 13),
        ({"currency": "XXX"}, Problem.INVALID_VALUE, 14),
        ({"currency": ""}, Problem.MISSING_ELEMENT, 14),
        ({"date": "03.03.2026"}, Problem.INVALID_DATE, 2),
        ({"date": "2026-02-30"}, Problem.INVALID_DATE, 2),
        ({"date": ""}, Problem.MISSING_ELEMENT, 2),
        ({"type": ""}, Problem.MISSING_ELEMENT, 5),
    ],
)
def test_unclear_values_name_row_and_column(
    values: dict[str, str], problem: Problem, column: int
) -> None:
    error = refused(export(trade(), trade(**values | {"transaction_id": "x"})))

    # The row is on line 3 and the file is refused as a whole.
    assert error.problem is problem
    assert (error.location.line, error.location.column) == (3, column)


def test_a_deposit_needs_no_security() -> None:
    assert len(read(record(category="CASH", type="CUSTOMER_INBOUND", amount="1"))) == 1


def test_a_short_row_and_a_repeated_header_fail() -> None:
    short = export(trade()) + b"2026-03-03,x\n"
    assert refused(short).problem is Problem.COLUMN_COUNT
    twice = export(trade()) + export()
    assert refused(twice).problem is Problem.AMBIGUOUS_HEADER


def test_empty_rows_are_skipped_and_a_file_without_rows_is_empty() -> None:
    assert read(trade(), ("",) * len(HEADER)) == read(trade())
    assert read() == ()


def test_the_header_decides_whether_the_profile_applies() -> None:
    assert broker_csv.header_matches(export(), TRADE_REPUBLIC)
    assert broker_csv.header_matches(b"\xef\xbb\xbf" + export(), TRADE_REPUBLIC)
    changed = (*HEADER[:-1], "other")
    assert not broker_csv.header_matches(export(header=changed), TRADE_REPUBLIC)
    assert not broker_csv.header_matches(b"a,b\n1,2\n", TRADE_REPUBLIC)
    assert not broker_csv.header_matches(b"", TRADE_REPUBLIC)


def test_a_file_that_is_too_large_is_refused() -> None:
    big = export() + b"\n" * (10 * 1024 * 1024)
    assert refused(big).problem is Problem.FILE_TOO_LARGE
