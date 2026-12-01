"""Check that the balances a report states add up with its booked transactions."""

from dataclasses import dataclass
from enum import StrEnum

from finance_overview.statements import Statement, TransactionStatus


class BalanceStatus(StrEnum):
    VERIFIED = "verified"
    MISMATCH = "mismatch"
    # A balance is missing, or several currencies are involved.
    NOT_VERIFIABLE = "not_verifiable"


@dataclass(frozen=True)
class BalanceCheck:
    status: BalanceStatus
    currency: str | None = None
    # Stated closing balance minus the one that the transactions lead to.
    difference_minor: int | None = None


def check_balances(statement: Statement) -> BalanceCheck:
    opening = statement.opening_balance
    closing = statement.closing_balance
    if opening is None or closing is None:
        return BalanceCheck(BalanceStatus.NOT_VERIFIABLE)
    booked = [
        transaction.amount
        for transaction in statement.transactions
        if transaction.status is TransactionStatus.BOOKED
    ]
    currency = opening.amount.currency
    if any(amount.currency != currency for amount in (closing.amount, *booked)):
        return BalanceCheck(BalanceStatus.NOT_VERIFIABLE)
    expected = opening.amount.amount_minor + sum(a.amount_minor for a in booked)
    difference = closing.amount.amount_minor - expected
    status = BalanceStatus.MISMATCH if difference else BalanceStatus.VERIFIED
    return BalanceCheck(status, currency, difference)
