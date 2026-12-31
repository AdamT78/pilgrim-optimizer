"""What the engine offers and what it accepts, held to each other about payment.

THE TWO WERE WRITTEN SEPARATELY AND NOTHING MADE THEM AGREE. The turns a seat is offered are built
by one function and a turn handed back is checked by another. `tools/audits/offered_against_
accepted.py` builds every payment a turn could name, applies it, and sorts each difference between
the two into a kind; this file holds the figures, so the difference is written down where a test
lane reads it and not in somebody's memory of a probe.

THEY DID NOT AGREE, AND THEY DO NOW. The Bank is one transaction a turn in which silver stands in
for a resource, and how the seat came to the tile, what it hired on the way and whether the hire
was free are separate facts from how the turn is paid -- ruled 27 and 28 December 2026. The
engine did that wherever a hire was its own committed step and did not where a hire rode on the
duty action. Nine kinds of difference were found, on 28 December 2026, and every figure for one
of them was a fault: four that were accepted and never offered, four that were accepted and
should have been offered, and one that was offered and refused when taken.

EVERY ONE IS AT NOUGHT, AND THIS FILE HOLDS THEM THERE. They were closed in the order written in
"The Bank: what is left, in order" in ui/board_v2/docs/buildings_brief.md: one function that
prices a turn; then the refusals, in `tests/test_what_is_never_offered_is_refused.py`; then the
offers, in `tests/test_what_is_accepted_is_offered.py`. Those two files say what each turn is
told and what it leaves. This one says that nothing of the nine kinds is found any more, in the
positions written for them, in a slice of two made grids, and in every saved position -- and
that nothing is found that has no name, which is a pair nobody knew about.

WHAT IS STILL COUNTED IS WHAT IS LEFT OUT ON PURPOSE, and since the offers were moved onto the
one price it is one thing: silver paid for a wheat the Mill was going to waive out of grain the
seat holds. A turn on offer reaches the same result for a coin less. A count that moves here is
a payment that has started or stopped being sorted that way, and is the first sign of a tenth
kind.

MEASURED WHOLE, which the lanes do not do because it is half an hour of one processor:
`PYTHONPATH=. python3 tools/audits/offered_against_accepted.py --what all`. The figures are in
the brief. The slices here are every 151st and every 311th position of the two grids in the
ordinary lane and every 23rd and 43rd in the slow one -- primes, because the grids are made by
nested loops and a round stride walks the same corner of every hand.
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


# HOW MANY TIMES EACH FAULT'S OWN POSITION SHOWED IT, WHEN IT WAS FOUND. Each was read by hand
# against the rule before it was written into `audit.NAMED`. They are all closed, and the figure
# every one of them is held to now is nought; these are kept as what the position is a witness of.
WAS_SHOWN = {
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
    assert set(audit.NAMED) == set(audit.FAULTS) == set(WAS_SHOWN), (
        "a fault without a position, or a position without a fault: %s"
        % sorted(set(audit.NAMED) ^ set(audit.FAULTS) ^ set(WAS_SHOWN))
    )


@pytest.mark.parametrize("kind", audit.FAULTS)
def test_no_fault_is_found_in_the_position_written_for_it(kind: str, folder) -> None:
    """Falsified by a fault coming back, in the one place it is certain to be seen.

    THE POSITION IS THE WITNESS THAT IT IS CLOSED. Each of these showed its fault the number of
    times `WAS_SHOWN` says, and shows nothing now -- no fault of any kind, no difference without
    a name, and nothing left out on purpose either, since none of the nine hands holds a Mill
    with wheat to waive.
    """
    findings = audit.check_cases([audit.NAMED[kind]], folder)
    assert not findings.not_named(), "a difference with no name: %s" % findings.examples
    assert not findings.faults(), "%s is back, %d times where it was found %d: %s" % (
        kind,
        findings.counts[kind],
        WAS_SHOWN[kind],
        {found: findings.examples[found] for found in findings.faults()},
    )
    assert set(findings.counts) <= {"positions", "steps offered", "turns offered"}, _measured(
        findings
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
    audit.LEFT_OUT_DEARER: 208,
    audit.LEFT_OUT_SAME: 40,
    "positions": 1000,
    "steps offered": 415,
    "turns offered": 14206,
}


def test_the_two_agree_over_a_slice_of_the_made_positions(folder) -> None:
    """Falsified by a turn offered or accepted that was not before, in either direction.

    THE WHOLE TABLE IS HELD AND NOT ONLY THAT IT HAS NO FAULT IN IT. How many turns are on offer
    is held, so a turn that stops being offered is seen though nothing refuses it; and how many
    payments are left out on purpose is held, because one that stops being sorted there has
    become a gap. Before the offers were moved this slice held 361 faults of five kinds.
    """
    findings = audit.check_cases(audit.every(audit.hands(), 151), folder)
    audit.check_cases(audit.every(audit.other_buildings(), 311), folder, findings)
    assert not findings.not_named(), "a difference with no name: %s" % {
        kind: findings.examples[kind] for kind in findings.not_named()
    }
    measured = _measured(findings)
    assert measured == ORDINARY_SLICE, _said(measured, ORDINARY_SLICE)


WIDER_SLICE = {
    audit.LEFT_OUT_DEARER: 1200,
    audit.LEFT_OUT_SAME: 178,
    "positions": 6828,
    "steps offered": 2849,
    "turns offered": 94343,
}


@pytest.mark.slow
def test_the_two_agree_over_a_wider_slice(folder) -> None:
    """Falsified as the ordinary slice is, over six times the positions.

    It held 2,299 faults of five kinds before the offers were moved, and 92,060 turns on offer.
    """
    findings = audit.check_cases(audit.every(audit.hands(), 23), folder)
    audit.check_cases(audit.every(audit.other_buildings(), 43), folder, findings)
    assert not findings.not_named(), "a difference with no name: %s" % {
        kind: findings.examples[kind] for kind in findings.not_named()
    }
    measured = _measured(findings)
    assert measured == WIDER_SLICE, _said(measured, WIDER_SLICE)


# TWENTY MORE POSITIONS, 392 MORE STEPS AND 3,957 MORE TURNS THAN BEFORE THE OFFERS WERE MOVED, and
# every one of them is behind a step that hires a Bank at the market: the fee of whatever is hired
# next, in the Bank's silver, where it is owed in the coin the Bank was hired in. No saved
# position offers a turn at its start that it did not offer before.
#
# AND ONE POSITION AND ELEVEN TURNS MORE WITH `wagon_yard_infirmary_and_bank_on_a_full_board`,
# which was written for the board on 28 December 2026 and is in `positions/`: ten ordinations --
# the free hire and the paid one, a wheat or silver -- and a tithe. Nothing in it is left out.
#
# AND ONE POSITION AND THREE TURNS MORE WITH `bank_spent_on_a_fee_on_a_full_board`, written for
# the board on 30 December 2026: an Ordain and a Mission on the Bank's silver, and a tithe. The
# Infirmary's hire there is a step the board asks for by name and this audit does not, so no
# step is added and nothing is left out.
#
# AND ONE POSITION AND 306 TURNS MORE WITH `kogge_and_cloisters_on_a_full_board`, written for
# the board on 30 December 2026: a seat holding both with two acolytes in the City, and every
# sow the two can carry between them. No step, and nothing left out.
#
# AND ONE POSITION, 22 STEPS AND 29 TURNS MORE ONCE THE BANK COULD PAY A BREWERY'S WHEAT,
# 31 December 2026, measured file by file against the tree before it. Four files moved and no
# other. The three season-end positions hold a Bank and a Brewery on one market and offer six
# steps more apiece: the sale paid in the Bank's silver, in the windows where the Bank has been
# hired and has not paid a fee. `bank_hire_market_construct_substitution_001` offers four more,
# and one of them leaves a position the walk had not stood in -- the Bank spent on the sale --
# with 29 turns to count. Nothing is left out that was not, and nothing is without a name.
#
# AND 49 POSITIONS, 48 STEPS AND 2463 TURNS MORE WITH
# `dormitory_inquisition_and_library_on_a_full_board`, written for the board on 31 December
# 2026: a seat holding all three, and every position its Dormitory, its Inquisition and then
# its Library lead to. Measured on its own it is exactly those three figures, and nothing in
# it is left out.
#
# AND ONE POSITION AND 106 TURNS MORE WITH `scriptorium_and_customs_house_on_a_full_board`,
# written for the board the same day: a seat holding the two passive buildings, neither of which
# is a step, so no step is added and no position is walked into. Measured on its own it is
# exactly those two figures, and nothing in it is left out.
SAVED_POSITIONS = {
    audit.LEFT_OUT_DEARER: 71,
    "positions": 4695,
    "steps offered": 87908,
    "turns offered": 280054,
}


@pytest.mark.slow
@pytest.mark.corpus_pin
def test_the_two_agree_over_the_saved_positions() -> None:
    """Falsified by a change in what the engine offers or accepts over the committed corpus.

    EVERY POSITION IN `scenarios/`, `scenarios/playtest/` AND `positions/`, and every position a
    committed step leaves, two steps deep. Three of the nine faults were never in a saved
    position at all, which is the measurement that says why no test had met them.
    """
    findings = audit.check_corpus(audit.corpus_paths(audit.CORPORA))
    assert not findings.not_named(), "a difference with no name: %s" % {
        kind: findings.examples[kind] for kind in findings.not_named()
    }
    measured = _measured(findings)
    assert measured == SAVED_POSITIONS, _said(measured, SAVED_POSITIONS)
