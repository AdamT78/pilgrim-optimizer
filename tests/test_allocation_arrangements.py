"""The invariant the board's Allocation rests on: an arrangement names one of the engine's turns.

THE ENGINE THROWS THE PATH AWAY AND KEEPS THE DESTINATION. `allocation_outcome` reduces a
sequence of moves to how many acolytes each space gained or lost, dropping any space that ends
level, and the enumerator walks breadth first keeping one spelling per outcome -- its own note
records "eight hundred and fifty-eight ways of doing forty-two things" at a duty value of three.

SO THE BOARD RECORDS THE ARRANGEMENT AND LOOKS THE TURN UP BY IT. That is only sound while no two
offers differ in nothing but their moves, which is what this file measures. It is an engine test
rather than a board one because it is the ENGINE's property: a change to the enumerator that
started offering two spellings of one outcome under one hire would break the board silently, and
it should break here instead.
"""

from __future__ import annotations

import collections
import dataclasses
import glob
import pathlib

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction
from pilgrim.model.enums import TurnResolutionType
from pilgrim.model.special_activities import MAX_SPECIAL_ACTIVITY_ACOLYTES, SPECIAL_ACTIVITY_IDS
from pilgrim.rules.special_activities import allocation_outcome
from pilgrim.rules.transition import legal_actions

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _allocation_offers():
    """Every allocation turn the scenario corpus offers, with the scenario it came from."""
    out = []
    for path in sorted(glob.glob(str(ROOT / "scenarios" / "*.json"))):
        try:
            scenario = load_scenario(path)
        except Exception:                                             # pragma: no cover
            continue
        offers = [a for a in legal_actions(scenario.state, scenario.config)
                  if isinstance(a, FullTurnAction)
                  and a.resolution is TurnResolutionType.ALLOCATION]
        if offers:
            out.append((pathlib.Path(path).name, offers))
    return out


def test_no_two_allocation_offers_differ_only_in_their_moves() -> None:
    """THE ARRANGEMENT IS A KEY, which is what lets the board stop recording presses.

    A player rearranging acolytes produces a POSITION, not a path -- they may move one out and
    back, or reach in two moves somewhere the engine spells in one. The board therefore compares
    where the acolytes ended up against each offer's own net, and sends the one that matches. That
    is only a decision if the match is unique.

    IT IS NOT UNIQUE ON THE ARRANGEMENT ALONE, and that is worth writing down because it looks as
    though it should be: 625 offers in this corpus share a sow, a tile AND an outcome. Every one
    of them is told apart by something else the turn carries -- the sow's own route answers, a
    hire, a Bank payment -- and those are answered by their own gestures elsewhere on the board.
    What must never happen is two offers alike in everything BUT their moves, because then the
    arrangement would name two turns and the board would send whichever it met first.

    THE INFIRMARY IS WHY THE WEAKER STATEMENT IS FALSE. It buys one extra move, and the
    enumerator is asked for sequences that actually use it, so the same outcome is offered both
    as its shortest spelling and as a longer one with the hire. Those two differ in the hire.

    Falsify: offer two spellings of one outcome under the same hire; drop the outcome dedup from
    the enumerator.
    """
    corpus = _allocation_offers()
    assert corpus, "no scenario in the corpus offers an allocation turn"
    offers = 0
    for name, found in corpus:
        offers += len(found)
        by_everything_else = collections.defaultdict(list)
        for action in found:
            fields = dataclasses.asdict(action)
            fields.pop("allocation_moves")
            key = (repr(sorted(fields.items(), key=lambda kv: kv[0])),
                   allocation_outcome(action.allocation_moves))
            by_everything_else[key].append(action.allocation_moves)
        for key, spellings in by_everything_else.items():
            assert len(spellings) == 1, (
                "%s offers one arrangement spelled %d ways with nothing else to tell them "
                "apart, so the board cannot name a turn by its arrangement: %s"
                % (name, len(spellings), spellings))
    assert offers > 1000, (
        "only %d allocation offers were measured, which is too few for this to mean much" % offers)


def test_no_allocation_offer_moves_nobody() -> None:
    """TAKING ALLOCATION AND MOVING NOBODY IS NOT A TURN, and it used to be on offer.

    An allocation move carries an acolyte and costs nothing, so a sequence can go out and come
    straight back: two moves, and every space ends level. `allocation_outcome` drops the spaces
    that end level, so such a sequence nets to the EMPTY arrangement -- and the enumerator, which
    keeps one shortest spelling per outcome, kept that one too. 29 of what were then 1,709
    allocation offers in this corpus were exactly that -- 1,680 now -- all of them two moves long, and fifteen of the 29 first
    paid to hire the Infirmary for the extra move they then declined to use.

    REPORTED AS A RULE, NOT AS A BUG: a player picking Allocation is choosing to rearrange, and
    "rearrange into exactly what you already had" is a turn nobody would mean to take. The board
    refuses to confirm one, which is a board enforcing something the engine was offering; this is
    the engine agreeing.

    MEASURED AGAINST THE CORPUS AND NOT AGAINST A SECOND COPY OF THE RULE. tests that compare the
    walk with an exhaustive reconstruction have to mirror this withdrawal into the reconstruction
    or they report it as a lost position, which means they cannot also be what guards it. This
    can, because it asks the offers themselves.

    Falsify: record the empty outcome again; record only the empty one; record none.

    AND WHAT THIS DOES NOT CATCH, measured rather than assumed: pruning the detour from the walk's
    FRONTIER as well as from the offers. Nothing in this repo fails on that, because a detour can
    be moved to the end of a path -- [out, back, X] and [X, out, back] spell the same outcome at
    the same length -- so the prune loses spellings that another ordering supplies. The engine
    therefore leaves the frontier alone as the smaller change, and this says so rather than
    claiming a guard it has not got.
    """
    corpus = _allocation_offers()
    assert corpus, "no scenario in the corpus offers an allocation turn"
    offers = 0
    for name, found in corpus:
        offers += len(found)
        for action in found:
            assert action.allocation_moves, (
                "%s offers an allocation with no moves at all, which the transition refuses: %r"
                % (name, action))
            assert allocation_outcome(action.allocation_moves), (
                "%s offers an allocation that moves nobody -- %s, which nets to nothing"
                % (name, tuple((move.source, move.destination)
                               for move in action.allocation_moves)))
    assert offers > 1000, (
        "only %d allocation offers were measured, which is too few for this to mean much" % offers)


def test_withdrawing_the_no_op_arrangement_strands_nobody() -> None:
    """A position that offered the no-op still offers a turn, and still offers an allocation.

    THE WITHDRAWAL COULD HAVE BEEN A STUCK GAME, which is the only way it could do real harm. It
    is not, and the reason is worth stating rather than trusting: the empty arrangement needs at
    least two moves to reach, so any position offering it also offers the one-move arrangement
    that is its first half. There is nothing to strand.

    Falsify: drop allocation entirely when the only arrangement left would be the empty one.
    """
    corpus = _allocation_offers()
    assert corpus, "no scenario in the corpus offers an allocation turn"
    one_move_seen = 0
    for name, found in corpus:
        assert found, "%s has an empty allocation offer list" % name
        shortest = min(len(action.allocation_moves) for action in found)
        assert shortest == 1, (
            "%s offers no single-move arrangement, so withdrawing the out-and-back could have "
            "left it with nothing to rearrange into" % name)
        one_move_seen += 1
    assert one_move_seen == len(corpus)


def test_an_arrangement_says_nothing_about_the_abbey_that_the_activities_do_not() -> None:
    """EVERY OUTCOME SUMS TO ZERO, because a move carries an acolyte rather than making one.

    The board draws seven spaces and compares all seven, which is right -- but it means the
    Abbey's delta is implied by the other six, and a board that read the Abbey from somewhere
    else would have a second opinion about it.

    AND NO SPACE EVER ENDS OUTSIDE WHAT IT CAN HOLD. The arrangement is applied to the position
    the turn started from, so a count that went negative or past the capacity would be the board
    drawing acolytes that are not there.

    Falsify: offer an outcome that does not balance.
    """
    for name, found in _allocation_offers():
        for action in found:
            outcome = allocation_outcome(action.allocation_moves)
            assert sum(delta for _space, delta in outcome) == 0, (
                "%s offers an arrangement that does not balance: %s" % (name, outcome))
            for space, delta in outcome:
                assert space == "abbey" or space in SPECIAL_ACTIVITY_IDS, (
                    "%s offers a move through %r, which is not a space the board draws"
                    % (name, space))
                if space != "abbey":
                    assert -MAX_SPECIAL_ACTIVITY_ACOLYTES <= delta <= (
                        MAX_SPECIAL_ACTIVITY_ACOLYTES), (
                        "%s moves %s by %d, past what it can hold" % (name, space, delta))
