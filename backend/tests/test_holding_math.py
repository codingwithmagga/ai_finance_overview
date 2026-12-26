"""Quantity and invested money of one position."""

from decimal import Decimal

import pytest

from finance_overview.holding_math import Trade, market_value_minor, position_of


def bought(quantity: str, cash: int) -> Trade:
    return Trade(Decimal(quantity), -cash)


def sold(quantity: str, cash: int) -> Trade:
    return Trade(-Decimal(quantity), cash)


def test_nothing_held_is_an_empty_position() -> None:
    position = position_of([])

    assert (position.quantity, position.invested_minor) == (0, 0)
    assert not position.incomplete


def test_decimals_that_floats_get_wrong_add_up_exactly() -> None:
    position = position_of([bought("0.1", 100), bought("0.2", 200)])

    assert position.quantity == Decimal("0.3")
    assert position.invested_minor == 300


def test_a_sale_removes_cost_in_proportion() -> None:
    position = position_of([bought("10", 1000), bought("10", 1200), sold("5", 700)])

    assert position.quantity == 15
    assert position.invested_minor == 1650
    assert (position.bought_minor, position.sold_minor) == (2200, 700)


@pytest.mark.parametrize(
    ("cash", "left"), [(100, 67), (101, 67), (103, 69), (50, 33), (49, 33)]
)
def test_rounding_happens_once_at_the_end_and_half_goes_away_from_zero(
    cash: int, left: int
) -> None:
    # Two thirds of the cost remain after selling one of three shares.
    assert position_of([bought("3", cash), sold("1", 0)]).invested_minor == left


def test_selling_all_in_parts_leaves_no_cost() -> None:
    position = position_of(
        [bought("3", 100), sold("1", 40), sold("1", 40), sold("1", 40)]
    )

    assert (position.quantity, position.invested_minor) == (0, 0)


def test_selling_more_than_held_is_incomplete_and_keeps_the_cost_unchanged() -> None:
    position = position_of([bought("1", 100), sold("3", 330)])

    assert position.quantity == -2
    assert position.incomplete
    assert position.invested_minor == 0


def test_a_sale_without_any_purchase_changes_no_cost() -> None:
    position = position_of([sold("1", 100)])

    assert (position.quantity, position.invested_minor) == (-1, 0)
    assert position.sold_minor == 100


def test_a_reversed_purchase_undoes_quantity_cost_and_purchases() -> None:
    position = position_of(
        [bought("2", 200), bought("1", 100), Trade(Decimal(-1), 100, reversal=True)]
    )

    assert position.quantity == 2
    assert (position.invested_minor, position.bought_minor) == (200, 200)
    assert position.sold_minor == 0


def test_a_reversed_sale_takes_the_proceeds_back() -> None:
    position = position_of(
        [bought("2", 200), sold("1", 130), Trade(Decimal(1), -130, reversal=True)]
    )

    assert position.quantity == 2
    assert position.sold_minor == 0
    assert position.bought_minor == 200


def test_a_sale_realizes_proceeds_minus_the_cost_of_what_was_sold() -> None:
    position = position_of([bought("10", 1000), bought("10", 1200), sold("5", 700)])

    # The average cost of five shares is 550.
    assert position.realized_minor == 150


def test_a_sale_below_cost_realizes_a_loss() -> None:
    assert position_of([bought("2", 200), sold("1", 60)]).realized_minor == -40


def test_nothing_is_realized_without_a_sale() -> None:
    assert position_of([bought("2", 200)]).realized_minor == 0


def test_realized_results_of_several_sales_add_up() -> None:
    position = position_of(
        [bought("4", 400), sold("1", 130), sold("1", 70), sold("2", 190)]
    )

    assert position.realized_minor == 30 - 30 - 10
    assert position.quantity == 0


def test_the_realized_result_is_rounded_once_at_the_end() -> None:
    # Each sale of a third realizes 33.33... of cost: 100/3 per share.
    position = position_of(
        [bought("3", 100), sold("1", 34), sold("1", 34), sold("1", 34)]
    )

    assert position.realized_minor == 2


def test_only_the_part_that_was_held_is_realized() -> None:
    position = position_of([bought("1", 100), sold("2", 300)])

    # One of the two shares sold was held: half of the proceeds, all the cost.
    assert position.realized_minor == 50
    assert position.incomplete


def test_a_reversed_purchase_realizes_nothing() -> None:
    position = position_of([bought("2", 200), Trade(Decimal(-2), 200, reversal=True)])

    assert position.realized_minor == 0


@pytest.mark.parametrize(
    ("quantity", "price", "exponent", "value"),
    [
        ("15.5", "112.34", 2, 174127),
        # Exact until the end: half a cent is rounded away from zero, once.
        ("0.5", "0.01", 2, 1),
        ("0.333333", "3", 2, 100),
        ("2", "1500.5", 0, 3001),
        ("1", "0.0004", 2, 0),
    ],
)
def test_market_value(quantity: str, price: str, exponent: int, value: int) -> None:
    assert market_value_minor(Decimal(quantity), Decimal(price), exponent) == value


def moved(quantity: str, cost: int = 0) -> Trade:
    return Trade(Decimal(quantity), 0, transfer=True, cost_minor=cost)


def test_securities_that_were_transferred_in_bring_their_cost_but_no_purchase() -> None:
    position = position_of([moved("10", 1000), bought("10", 1200)])

    assert position.quantity == 20
    assert position.invested_minor == 2200
    assert position.bought_minor == 1200


def test_a_transfer_out_takes_its_share_of_the_cost_and_realizes_nothing() -> None:
    position = position_of([bought("10", 1000), moved("-4")])

    assert position.quantity == 6
    assert position.invested_minor == 600
    assert (position.sold_minor, position.realized_minor) == (0, 0)


def test_more_transferred_out_than_held_is_incomplete() -> None:
    position = position_of([bought("1", 100), moved("-4")])

    assert position.incomplete
    assert position.invested_minor == 0
