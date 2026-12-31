"""Decide which candidate pairs are transfers between own accounts.

A candidate already has opposite amounts in one currency, in two accounts, and
booking dates within the window. This module weighs the IBANs and the
alternatives. It has no database.
"""

from collections import Counter
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from enum import StrEnum


class Certainty(StrEnum):
    # Both sides name the other's account, and no other candidate competes.
    CERTAIN = "certain"
    # Another candidate competes for one of the two transactions.
    AMBIGUOUS = "ambiguous"
    # At most one side names the other's account.
    UNCONFIRMED = "unconfirmed"


@dataclass(frozen=True)
class Leg:
    """One side of a candidate pair."""

    transaction_id: int
    # The IBAN that imports have linked to the account, if any.
    account_iban: str | None
    # The IBAN that the bank states for the other party, if any.
    counterparty_iban: str | None
    # Whether the account is a credit card, which has no IBAN of its own.
    credit_card: bool = False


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


def _names_any(candidate: Candidate, ibans: Collection[str]) -> bool:
    return any(
        leg.counterparty_iban is not None
        and _normalized(leg.counterparty_iban) in ibans
        for leg in (candidate.outgoing, candidate.incoming)
    )


def _settles_card(candidate: Candidate) -> bool:
    return candidate.incoming.credit_card and not candidate.outgoing.credit_card


def _iban_unknown(candidate: Candidate) -> bool:
    """Whether the files of an account never stated its IBAN, so none can match.

    Cards have their own rule, because money leaving one is no settlement.
    """
    legs = (candidate.outgoing, candidate.incoming)
    return not any(leg.credit_card for leg in legs) and any(
        leg.account_iban is None for leg in legs
    )


def _transaction_ids(candidate: Candidate) -> tuple[int, int]:
    return candidate.outgoing.transaction_id, candidate.incoming.transaction_id


def propose(
    candidates: Sequence[Candidate], own_ibans: Collection[str] = ()
) -> list[Proposal]:
    """The pairs that look like transfers, each with how sure that is.

    IBAN evidence means that at least one side names the other's account, and
    none names a different one. Two kinds of pairs are suggested without it: the
    settlement of a credit card, and a pair with an account whose IBAN is not
    known, such as a building savings account. The latter gives way to a pair
    with evidence for the same transaction. Neither may name one of `own_ibans`,
    which is then a different own account. The user confirms them. Rejected pairs
    are never proposed.
    """
    own = {_normalized(iban) for iban in own_ibans}
    supported = []
    # Transactions that a pair with IBAN evidence already explains.
    explained: set[int] = set()
    for candidate in candidates:
        verdicts = (
            _names(candidate.outgoing, candidate.incoming),
            _names(candidate.incoming, candidate.outgoing),
        )
        if False in verdicts:
            continue
        if True in verdicts:
            if not candidate.rejected:
                explained.update(_transaction_ids(candidate))
        elif _names_any(candidate, own) or not (
            _settles_card(candidate) or _iban_unknown(candidate)
        ):
            continue
        supported.append((candidate, verdicts))
    supported = [
        (candidate, verdicts)
        for candidate, verdicts in supported
        if True in verdicts
        or _settles_card(candidate)
        or explained.isdisjoint(_transaction_ids(candidate))
    ]
    taken = Counter(
        transaction_id
        for candidate, _ in supported
        for transaction_id in _transaction_ids(candidate)
    )
    proposals = []
    for candidate, verdicts in supported:
        if candidate.rejected:
            continue
        ids = _transaction_ids(candidate)
        if any(taken[id_] > 1 for id_ in ids):
            certainty = Certainty.AMBIGUOUS
        elif verdicts == (True, True):
            certainty = Certainty.CERTAIN
        else:
            certainty = Certainty.UNCONFIRMED
        proposals.append(Proposal(*ids, certainty))
    return proposals
