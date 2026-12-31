"""Which candidate pairs count as transfers, and how sure that is."""

import pytest

from finance_overview.transfer_matching import (
    Candidate,
    Certainty,
    Leg,
    Proposal,
    propose,
)

FIRST = "DE00000000000000000001"
SECOND = "DE00000000000000000002"


def pair(
    outgoing_id: int,
    incoming_id: int,
    *,
    out_names: str | None = SECOND,
    in_names: str | None = FIRST,
    rejected: bool = False,
) -> Candidate:
    """Two accounts with known IBANs; each side says whom it paid or was paid by."""
    return Candidate(
        Leg(outgoing_id, FIRST, out_names),
        Leg(incoming_id, SECOND, in_names),
        rejected=rejected,
    )


def certainties(*candidates: Candidate) -> list[tuple[int, int, str]]:
    return [(p.outgoing_id, p.incoming_id, p.certainty) for p in propose(candidates)]


def test_both_sides_naming_each_other_is_certain() -> None:
    assert propose([pair(1, 2)]) == [Proposal(1, 2, Certainty.CERTAIN)]


def test_iban_spelling_does_not_matter() -> None:
    lower = pair(1, 2, out_names="de00 0000 0000 0000 0000 02")

    assert propose([lower])[0].certainty is Certainty.CERTAIN


def test_one_side_naming_the_other_is_only_unconfirmed() -> None:
    assert certainties(pair(1, 2, in_names=None)) == [(1, 2, "unconfirmed")]
    assert certainties(pair(1, 2, out_names=None)) == [(1, 2, "unconfirmed")]


def test_without_any_iban_evidence_nothing_is_proposed() -> None:
    assert propose([pair(1, 2, out_names=None, in_names=None)]) == []


def test_a_side_naming_another_account_rules_the_pair_out() -> None:
    other = "DE00000000000000000077"

    assert propose([pair(1, 2, in_names=other)]) == []
    assert propose([pair(1, 2, out_names=other)]) == []


def test_unknown_account_iban_gives_no_evidence() -> None:
    candidate = Candidate(Leg(1, FIRST, SECOND), Leg(2, None, FIRST))

    assert propose([candidate]) == [Proposal(1, 2, Certainty.UNCONFIRMED)]


def without_iban(
    outgoing_id: int, incoming_id: int, *, out_names: str | None = None
) -> Candidate:
    """The incoming side is an account whose files never state its IBAN."""
    return Candidate(Leg(outgoing_id, FIRST, out_names), Leg(incoming_id, None, None))


@pytest.mark.parametrize("out_names", [None, "DE00000000000000000077"])
def test_an_account_without_a_known_iban_is_suggested(out_names: str | None) -> None:
    candidate = without_iban(1, 2, out_names=out_names)

    assert certainties(candidate) == [(1, 2, "unconfirmed")]


def test_money_leaving_an_account_without_a_known_iban_is_suggested() -> None:
    candidate = Candidate(Leg(1, None, None), Leg(2, FIRST, None))

    assert certainties(candidate) == [(1, 2, "unconfirmed")]


def test_naming_another_own_account_rules_out_one_without_a_known_iban() -> None:
    candidate = without_iban(1, 2, out_names="de00 0000 0000 0000 0000 02")

    assert propose([candidate], own_ibans=[FIRST, SECOND]) == []


def test_a_pair_with_iban_evidence_beats_one_without() -> None:
    result = certainties(pair(1, 2), without_iban(1, 3), without_iban(4, 3))

    assert result == [(1, 2, "certain"), (4, 3, "unconfirmed")]


def test_a_rejected_pair_does_not_hide_one_without_a_known_iban() -> None:
    result = certainties(pair(1, 2, rejected=True), without_iban(1, 3))

    assert [ids[:2] for ids in result] == [(1, 3)]


def test_competing_pairs_without_a_known_iban_are_ambiguous() -> None:
    result = certainties(without_iban(1, 2), without_iban(3, 2))

    assert result == [(1, 2, "ambiguous"), (3, 2, "ambiguous")]


def test_equal_amounts_on_one_day_are_all_ambiguous() -> None:
    result = certainties(pair(1, 3), pair(1, 4), pair(2, 3), pair(2, 4))

    assert {state for *_, state in result} == {"ambiguous"}
    assert len(result) == 4


def test_a_competitor_without_evidence_does_not_count() -> None:
    result = certainties(pair(1, 2), pair(1, 3, out_names=None, in_names=None))

    assert result == [(1, 2, "certain")]


def test_rejected_pairs_are_never_proposed_but_still_compete() -> None:
    result = certainties(pair(1, 2), pair(1, 3, rejected=True))

    assert result == [(1, 2, "ambiguous")]
    assert certainties(pair(1, 3, rejected=True)) == []


def card_settlement(*, card_is_incoming: bool = True, in_names: str | None = None):
    """A card has no IBAN: the other account only says who was paid."""
    card = Leg(2, None, in_names, credit_card=True)
    giro = Leg(1, FIRST, None)
    if card_is_incoming:
        return Candidate(giro, card)
    return Candidate(card, giro)


def test_a_card_settlement_without_iban_evidence_is_only_suggested() -> None:
    assert propose([card_settlement()]) == [Proposal(1, 2, Certainty.UNCONFIRMED)]


def test_money_leaving_a_card_is_no_settlement() -> None:
    assert propose([card_settlement(card_is_incoming=False)]) == []


def test_a_card_settlement_naming_another_account_is_left_alone() -> None:
    other = Candidate(
        Leg(1, FIRST, None),
        Leg(2, SECOND, "DE00000000000000000009", credit_card=True),
    )

    assert propose([other]) == []


def test_two_card_settlements_for_the_same_debit_are_ambiguous() -> None:
    card = Leg(3, None, None, credit_card=True)
    candidates = [card_settlement(), Candidate(Leg(1, FIRST, None), card)]

    assert [p.certainty for p in propose(candidates)] == [Certainty.AMBIGUOUS] * 2
