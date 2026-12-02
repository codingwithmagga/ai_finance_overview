"""Decide which candidate pairs are transfers between own accounts.

A candidate already has opposite amounts in one currency, in two accounts, and
booking dates within the window. This module weighs the IBANs and the
alternatives. It has no database.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum


class Certainty(StrEnum):
    # Both sides name the other's account, and no other candidate competes.
    CERTAIN = "certain"
    # Another candidate competes for one of the two transactions.
    AMBIGUOUS = "ambiguous"
    # Only one side names the other's account.
    UNCONFIRMED = "unconfirmed"


@dataclass(frozen=True)
class Leg:
    """One side of a candidate pair."""

    transaction_id: int
    # The IBAN that imports have linked to the account, if any.
    account_iban: str | None
    # The IBAN that the bank states for the other party, if any.
    counterparty_iban: str | None


@dataclass(frozen=True)
class Candidate:
    outgoing: Leg
    incoming: Leg
    # The user said these two are no transfer. They still count as competitors,
    # so that rejecting one pair never promotes another one to certain.
    rejected: bool = False


@dataclass(frozen=True)
class Proposal:
    outgoing_id: int
    incoming_id: int
    certainty: Certainty


def _normalized(iban: str) -> str:
    return "".join(iban.split()).upper()


def _names(leg: Leg, other: Leg) -> bool | None:
    """Whether the leg names the other's account: yes, no, or not known."""
    if leg.counterparty_iban is None or other.account_iban is None:
        return None
    return _normalized(leg.counterparty_iban) == _normalized(other.account_iban)


def propose(candidates: Sequence[Candidate]) -> list[Proposal]:
    """The pairs that look like transfers, each with how sure that is.

    A pair needs IBAN evidence: at least one side names the other's account, and
    none names a different one. Rejected pairs are never proposed.
    """
    supported = []
    for candidate in candidates:
        verdicts = (
            _names(candidate.outgoing, candidate.incoming),
            _names(candidate.incoming, candidate.outgoing),
        )
        if any(verdict is False for verdict in verdicts):
            continue
        if all(verdict is None for verdict in verdicts):
            continue
        supported.append((candidate, verdicts == (True, True)))
    taken = Counter(
        transaction_id
        for candidate, _ in supported
        for transaction_id in (
            candidate.outgoing.transaction_id,
            candidate.incoming.transaction_id,
        )
    )
    proposals = []
    for candidate, both_name_each_other in supported:
        if candidate.rejected:
            continue
        ids = (candidate.outgoing.transaction_id, candidate.incoming.transaction_id)
        if any(taken[id_] > 1 for id_ in ids):
            certainty = Certainty.AMBIGUOUS
        elif both_name_each_other:
            certainty = Certainty.CERTAIN
        else:
            certainty = Certainty.UNCONFIRMED
        proposals.append(Proposal(*ids, certainty))
    return proposals
