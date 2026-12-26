"""Quantity and invested money of one position, without a database.

Quantities are exact decimals and the cost is kept as an exact fraction of a
minor unit until the end, so nothing is rounded on the way. The invested money
of what is left is the average cost of everything held before each sale.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction


@dataclass(frozen=True)
class Trade:
    # What the holding gains (positive) or loses (negative).
    quantity: Decimal
    # The cash that left (negative) or arrived (positive), in minor units.
    amount_minor: int
    # Whether the broker undoes an earlier trade with this one.
    reversal: bool = False
    # Securities that arrive or leave without money.
    transfer: bool = False
    # What those that arrive had cost; zero if it is not known.
    cost_minor: int = 0


@dataclass(frozen=True)
class Position:
    quantity: Decimal
    # The cost of what is left, rounded half away from zero.
    invested_minor: int
    # Cash spent on purchases and received from sales, reversals deducted.
    bought_minor: int
    sold_minor: int
    # Proceeds of sales minus the cost of the shares that they sold, for the
    # part of each sale that the imports show as held. A loss is negative. It
    # says nothing about what is still held, which would need market prices.
    realized_minor: int

    @property
    def incomplete(self) -> bool:
        """More was sold than the imports show: the history starts too late."""
        return self.quantity < 0


def position_of(trades: Iterable[Trade]) -> Position:
    quantity = Decimal(0)
    cost = Fraction(0)
    realized = Fraction(0)
    bought = sold = 0
    for trade in trades:
        if trade.transfer:
            if trade.quantity > 0:
                cost += trade.cost_minor
            elif quantity > 0:
                cost -= cost * _share_leaving(trade, quantity)
        elif trade.quantity > 0:
            cost += -trade.amount_minor
            if trade.reversal:
                sold += trade.amount_minor
            else:
                bought += -trade.amount_minor
        elif trade.reversal:
            cost -= trade.amount_minor
            bought -= trade.amount_minor
        else:
            sold += trade.amount_minor
            if quantity > 0:
                share = _share_leaving(trade, quantity)
                # Two different parts: how much of the holding goes, and how
                # much of the sale the holding covers.
                covered = min(
                    Fraction(quantity) / Fraction(-trade.quantity), Fraction(1)
                )
                realized += trade.amount_minor * covered - cost * share
                cost -= cost * share
        quantity += trade.quantity
    return Position(quantity, _round(cost), bought, sold, _round(realized))


def _share_leaving(trade: Trade, held: Decimal) -> Fraction:
    """How much of the holding leaves, at most all of it."""
    return min(Fraction(-trade.quantity) / Fraction(held), Fraction(1))


def market_value_minor(quantity: Decimal, price: Decimal, exponent: int) -> int:
    """Quantity times price in minor units, rounded once, half away from zero."""
    return _round(Fraction(quantity) * Fraction(price) * 10**exponent)


def _round(value: Fraction) -> int:
    """Half away from zero."""
    whole, rest = divmod(abs(value.numerator), value.denominator)
    if 2 * rest >= value.denominator:
        whole += 1
    return whole if value >= 0 else -whole
