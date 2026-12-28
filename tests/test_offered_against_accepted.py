"""What the engine offers and what it accepts, held to each other about payment.

THE TWO WERE WRITTEN SEPARATELY AND NOTHING MADE THEM AGREE. The turns a seat is offered are built
by one function and a turn handed back is checked by another. `tools/audits/offered_against_
accepted.py` builds every payment a turn could name, applies it, and sorts each difference between
the two into a kind; this file holds the figures, so the difference is written down where a test
lane reads it and not in somebody's memory of a probe.

THEY DO NOT AGREE, AND EVERY FIGURE HERE IS A FAULT. The Bank is one transaction a turn in which
silver stands in for a resource, and how the seat came to the tile, what it hired on the way and
whether the hire was free are separate facts from how the turn is paid -- ruled 27 and 28 December
2026. The engine does that wherever a hire is its own committed step, and does not where a hire
rides on the duty action: there the hire, the Wagon Yard and the Bank are put together by hand for
each duty, and the pairs nobody wrote are the figures below.

SO THESE ARE PINS TO BE MOVED, NOT HELD. They are closed in the order written in "The Bank: what
is left, in order" in ui/board_v2/docs/buildings_brief.md: one function that prices a turn, then
the refusals for what is accepted and never offered, then the offers for what is accepted and
should be. Each of those moves figures here, and each figure it moves is re-measured and written
back -- to nought, for the faults. What must never appear is a difference with no name: that is a
pair this file did not know about, and it is reported as NOT NAMED with what it was.

NO POSITION IN EITHER CORPUS HOLDS MOST OF THEM. Over the saved positions the only turn accepted
and left off the offer is a Bank hired at the market and asked for its own coin one for one; the
other three have never been in front of a test, which is how they stood. So the positions are
made, out of the one full board the repository keeps for the Bank, and written nowhere.

MEASURED WHOLE ON 28 DECEMBER 2026, which the lanes do not do because it is half an hour of one
processor: `PYTHONPATH=. python3 tools/audits/offered_against_accepted.py --what all`. The figures
are in the brief. The slices here are every 151st and every 311th position of the two grids in
the ordinary lane and every 23rd and 43rd in the slow one -- primes, because the grids are made
by nested loops and a round stride walks the same corner of every hand.
"""

from __future__ import annotations

import pytest

from tools.audits import offered_against_accepted as audit


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return audit.folder_for_positions(tmp_path_factory.mktemp("offered_against_accepted"))


def _measured(findings: audit.Findings) -> dict[str, int]:
    return dict(sorted(findings.counts.items()))


def _said(measured: dict[str, int], expected: dict[str, int]) -> str:
    """Every figure that moved, the measured beside the expected, so one run writes them back."""
    moved = [
        "    %-82s measured %6s, expected %6s" % (kind, measured.get(kind), expected.get(kind))
        for kind in sorted(set(measured) | set(expected))
        if measured.get(kind) != expected.get(kind)
    ]
    return "what the engine offers and what it accepts moved:\n" + "\n".join(moved)


# HOW MANY TIMES EACH FAULT'S OWN POSITION SHOWS IT. Each was read by hand against the rule before
# it was written into `audit.NAMED`, and the figure is small enough to count on the fingers.
SHOWN = {
    # Infirmary's fee in the Bank's silver, with `ordain, ordain` and `ordain, mission` each
    # carrying one silver for a step as well: two transactions, offered, refused.
    audit.OFFERED_AND_REFUSED: 2,
    # One wheat, two silver, the tile contested for one of them: the Infirmary free and the two
    # steps in a wheat and a silver, for each of the two sequences.
    audit.FREE_HIRE_NO_BANK: 2,
    # One wheat for the Infirmary's fee and both steps in silver, for each of the two sequences.
    audit.PAID_HIRE_NO_BANK: 2,
    # The one wheat hires the Bank; two silver then ordain twice, either sequence.
    audit.OWN_COIN_FOR_MORE: 2,
    # The same Bank for one step in silver: `ordain` and `mission`, with a wheat left or without.
    audit.OWN_COIN_ONE_FOR_ONE: 4,
    # The Stone Yard's fee in the Bank's silver, on either sale, and then the Bank for the stone
    # of the building or of the building and road.
    audit.ACCEPTED_BANK_SPENT: 4,
    # No silver held and the Mint's fee paid in silver.
    audit.ACCEPTED_FROM_EARNINGS: 1,
    # The Bank in the market named on the action, each of the ordinations it could then pay for.
    audit.ACCEPTED_BANK_ON_THE_ACTION: 6,
    # The Stone Yard's three trades, each as a step that names no payment.
    audit.ACCEPTED_UNPAID_STEP: 3,
}


def test_every_fault_is_named_once_and_has_a_position_of_its_own() -> None:
    """Falsified by a fault added to the audit without a position that shows what it is."""
    assert len(set(audit.FAULTS)) == len(audit.FAULTS)
    assert set(audit.NAMED) == set(audit.FAULTS) == set(SHOWN), (
        "a fault without a position, or a position without a fault: %s"
        % sorted(set(audit.NAMED) ^ set(audit.FAULTS) ^ set(SHOWN))
    )


@pytest.mark.parametrize("kind", audit.FAULTS)
def test_each_fault_has_a_position_that_shows_it(kind: str, folder) -> None:
    """Falsified by the fault being closed, and by the position no longer reaching it.

    WHICH OF THE TWO IS THE WHOLE QUESTION WHEN THIS FAILS. A figure that falls to nought because
    the engine now offers the turn, or refuses it, is the fault closed: the figure is written back
    as nought and the position stays, as the witness that it is closed. A figure that falls
    because the position stopped reaching the tile is this file broken.
    """
    findings = audit.check_cases([audit.NAMED[kind]], folder)
    assert not findings.not_named(), "a difference with no name: %s" % findings.examples
    assert findings.counts[kind] == SHOWN[kind], (
        "%s: measured %d, expected %d -- %s"
        % (kind, findings.counts[kind], SHOWN[kind], findings.examples.get(kind))
    )


def test_a_crash_is_not_read_as_a_refusal(folder, monkeypatch) -> None:
    """Falsified by catching everything, which is how the first version of the audit read itself.

    A REFUSAL IS THE ENGINE SAYING NO AND IT SAYS SO WITH A `ValueError`. Anything else it raises
    is a crash. An audit that swallows a crash counts it as agreement -- "not offered, and not
    accepted" -- and every figure in this file then reads lower than the truth, quietly.
    """

    def crash(*_args, **_kwargs):
        raise RuntimeError("not a refusal")

    monkeypatch.setattr(audit, "apply_action", crash)
    with pytest.raises(RuntimeError, match="not a refusal"):
        audit.check_cases([audit.NAMED[audit.FREE_HIRE_NO_BANK]], folder)


ORDINARY_SLICE = {
    audit.ACCEPTED_BANK_ON_THE_ACTION: 445,
    audit.ACCEPTED_UNPAID_STEP: 28,
    audit.ACCEPTED_BANK_SPENT: 38,
    audit.LEFT_OUT_DEARER: 220,
    audit.LEFT_OUT_SAME: 65,
    audit.OWN_COIN_FOR_MORE: 32,
    audit.OWN_COIN_ONE_FOR_ONE: 75,
    audit.PAID_HIRE_NO_BANK: 117,
    audit.FREE_HIRE_NO_BANK: 117,
    audit.OFFERED_AND_REFUSED: 20,
    "positions": 1000,
    "steps offered": 415,
    "turns offered": 13848,
}


def test_the_two_part_in_the_ways_that_are_named_and_in_no_other(folder) -> None:
    """Falsified by a turn offered or accepted that was not before, in either direction.

    THE WHOLE TABLE IS HELD AND NOT ONLY THE FAULTS, because the turns left out on purpose are
    half of what keeps this honest: a payment that reaches a result already on offer and costs no
    less is not a gap, and one that stops being sorted there has become one.
    """
    findings = audit.check_cases(audit.every(audit.hands(), 151), folder)
    audit.check_cases(audit.every(audit.other_buildings(), 311), folder, findings)
    assert not findings.not_named(), "a difference with no name: %s" % {
        kind: findings.examples[kind] for kind in findings.not_named()
    }
    measured = _measured(findings)
    assert measured == ORDINARY_SLICE, _said(measured, ORDINARY_SLICE)


WIDER_SLICE = {
    audit.ACCEPTED_BANK_ON_THE_ACTION: 2455,
    audit.ACCEPTED_FROM_EARNINGS: 7,
    audit.ACCEPTED_UNPAID_STEP: 185,
    audit.ACCEPTED_BANK_SPENT: 244,
    audit.LEFT_OUT_DEARER: 1324,
    audit.LEFT_OUT_SAME: 354,
    audit.OWN_COIN_FOR_MORE: 198,
    audit.OWN_COIN_ONE_FOR_ONE: 598,
    audit.PAID_HIRE_NO_BANK: 661,
    audit.FREE_HIRE_NO_BANK: 684,
    audit.OFFERED_AND_REFUSED: 158,
    "positions": 6828,
    "steps offered": 2849,
    "turns offered": 92060,
}


@pytest.mark.slow
def test_a_wider_slice_parts_in_the_same_ways(folder) -> None:
    """Falsified as the ordinary slice is, over six times the positions.

    THIS ONE HOLDS THE RARE KIND. A fee paid out of what the action itself earns needs a seat with
    none of the coin and a building whose duty pays it, which the ordinary slice does not land on.
    """
    findings = audit.check_cases(audit.every(audit.hands(), 23), folder)
    audit.check_cases(audit.every(audit.other_buildings(), 43), folder, findings)
    assert not findings.not_named(), "a difference with no name: %s" % {
        kind: findings.examples[kind] for kind in findings.not_named()
    }
    measured = _measured(findings)
    assert measured == WIDER_SLICE, _said(measured, WIDER_SLICE)


SAVED_POSITIONS = {
    audit.ACCEPTED_BANK_ON_THE_ACTION: 3917,
    audit.ACCEPTED_FROM_EARNINGS: 342,
    audit.ACCEPTED_UNPAID_STEP: 1381,
    audit.ACCEPTED_BANK_SPENT: 3,
    audit.LEFT_OUT_DEARER: 223,
    audit.LEFT_OUT_SAME: 122,
    audit.OWN_COIN_ONE_FOR_ONE: 136,
    "positions": 4621,
    "steps offered": 87446,
    "turns offered": 273179,
}


@pytest.mark.slow
@pytest.mark.corpus_pin
def test_the_saved_positions_part_in_the_ways_they_are_known_to() -> None:
    """Falsified by a change in what the engine offers or accepts over the committed corpus.

    EVERY POSITION IN `scenarios/`, `scenarios/playtest/` AND `positions/`, and every position a
    committed step leaves, two steps deep. The table has no row for a turn offered and refused, nor
    for a hire with the Bank on the duty beside it: no saved position holds one, which is the
    measurement that says why no test ever met them. A row for one appearing here is a saved
    position that now does, and this docstring is then out of date.
    """
    findings = audit.check_corpus(audit.corpus_paths(audit.CORPORA))
    assert not findings.not_named(), "a difference with no name: %s" % {
        kind: findings.examples[kind] for kind in findings.not_named()
    }
    measured = _measured(findings)
    assert measured == SAVED_POSITIONS, _said(measured, SAVED_POSITIONS)
