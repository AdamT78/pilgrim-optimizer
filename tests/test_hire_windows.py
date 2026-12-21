"""When a hire is still worth making, which is the board's question and not the engine's.

WHAT THIS FILE IS GUARDING. `HIRE_WINDOW_BUILDING_IDS` names, for each building, which of the
turn's three moments a hire of it would still reach something the player is about to do. It
changes no rule: the engine decides what may be hired and when, and will happily take money for
a Kogge after the sow is over. The list exists so the board can say "if you are going to take
this, now is the moment", which nothing computes.

AND IT IS HAND-KEPT, SO WHAT IS GUARDED IS THE TWO WAYS A HAND-KEPT LIST GOES WRONG: a building
nobody put in a window, and a window naming a building that no longer exists. Both are silence on
the board -- a card that never offers its hire and never says why -- so they are caught here and
at the recorder.

AND WHERE THE ENGINE DOES HAVE AN OPINION, THE LIST AGREES WITH IT. `building_ability_windows()`
answers for every building it can reach through `turn_steps`; the list must not contradict it.
Where that projection has nothing to say -- the route buildings act through the sow action and
the permitters alter a later action's cost, so neither is a turn step -- the list is on its own,
which is the whole reason it exists.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pilgrim.io.board import CannotProject
from pilgrim.io.board import buildings as buildings_payload
from pilgrim.io.board import capture_buildings
from pilgrim.io.scenarios import load_scenario
from pilgrim.rules.buildings import (
    HIRE_WINDOW_BEFORE_ACTION,
    HIRE_WINDOW_BEFORE_SOW,
    HIRE_WINDOW_BUILDING_IDS,
    HIRE_WINDOW_END_OF_TURN,
    HIRE_WINDOW_NAMES,
    hire_windows_for,
)
from pilgrim.rules.buildings import HIRED_OUTSIDE_A_TURN, NOT_HIRED_AT_ALL
from pilgrim.rules.building_windows import building_ability_windows

ROOT = Path(__file__).resolve().parents[1]
# A POSITION WHOSE CATALOGUE IS THE WHOLE TWENTY-FOUR, which every scenario's is: the catalogue
# is the game's, and what a scenario varies is which of them were dealt.
ANY_SCENARIO = "scenarios/playtest/kogge_and_cloisters_2p.json"
RECORDINGS = ROOT / "ui" / "board_v2" / "buildings" / "recordings"


def _catalogue() -> set[str]:
    scenario = load_scenario(ANY_SCENARIO)
    return {str(entry.id) for entry in scenario.config.buildings.catalogue}


def test_every_building_in_the_catalogue_has_a_moment_and_no_window_invents_one() -> None:
    """The windows and the one set beside them cover the catalogue exactly, in both directions.

    A BUILDING WITH NO MOMENT IS INVISIBLE RATHER THAN WRONG, which is why this is worth a guard
    of its own: the board would simply never say when to hire it, and nothing would say so. The
    failure arrives the day a building is added to the catalogue, which is exactly when nobody is
    thinking about this file.

    AND NOT HAVING A WINDOW IS NOW AN ANSWER, which is the change. The Confession Box is taken in
    the round end's own sequence, in no moment of a turn, and `HIRED_OUTSIDE_A_TURN` is where that
    is said.

    AND THERE IS A THIRD ANSWER, WHICH IS "NEVER". The Wagon Yard frees a hire, so hiring it was
    paying for the thing that means not paying -- technically legal, never right, and a multiplier
    in any search. `NOT_HIRED_AT_ALL` says so. Three sets together are the catalogue; no two of
    them are.

    AND A BUILDING IS IN EXACTLY ONE OF THE THREE. Two would have the board saying "at this moment
    of your turn" and "when nobody has a turn" under one name, and the line has to pick.

    Falsify: drop a building from every window and from both sets; name a building no catalogue
    holds; name one in two of them.
    """
    catalogue = _catalogue()
    windowed = set().union(*HIRE_WINDOW_BUILDING_IDS.values())
    named = windowed | set(HIRED_OUTSIDE_A_TURN) | set(NOT_HIRED_AT_ALL)
    assert not (catalogue - named), (
        "%s are in the catalogue, in no hire window, and not named as hired outside a turn, so "
        "the board can never say when to hire them" % ", ".join(sorted(catalogue - named)))
    assert not (named - catalogue), (
        "the hire windows name %s, which the catalogue does not hold -- a rename leaves its old "
        "name behind in a window" % ", ".join(sorted(named - catalogue)))
    assert not (windowed & set(HIRED_OUTSIDE_A_TURN)), (
        "%s is named both as hired at a moment of a turn and as hired outside one"
        % ", ".join(sorted(windowed & set(HIRED_OUTSIDE_A_TURN))))
    assert not (windowed & set(NOT_HIRED_AT_ALL)), (
        "%s is named both as hireable at a moment of a turn and as never hired"
        % ", ".join(sorted(windowed & set(NOT_HIRED_AT_ALL))))
    assert not (set(HIRED_OUTSIDE_A_TURN) & set(NOT_HIRED_AT_ALL)), (
        "%s is named both as hired outside a turn and as never hired"
        % ", ".join(sorted(set(HIRED_OUTSIDE_A_TURN) & set(NOT_HIRED_AT_ALL))))
    # AND IT IS THE BOX, NAMED. A set that emptied would pass everything above by putting its one
    # member back in a window, which is the mistake this file exists to notice.
    assert set(HIRED_OUTSIDE_A_TURN) == {"confession_box"}, (
        "the buildings hired outside a turn are %s" % sorted(HIRED_OUTSIDE_A_TURN))
    assert not any("confession_box" in ids for ids in HIRE_WINDOW_BUILDING_IDS.values()), (
        "the Confession Box is back in a window of a turn, and it is hired in the round end")
    # AND THE WAGON YARD IS THE ONE THAT IS NEVER HIRED, named for the same reason: a set that
    # emptied would pass everything above by putting its member back in a window.
    assert set(NOT_HIRED_AT_ALL) == {"wagon_yard"}, (
        "the buildings that cannot be hired at all are %s" % sorted(NOT_HIRED_AT_ALL))
    assert hire_windows_for("wagon_yard") == (), (
        "the Wagon Yard has a hire window again, so a board would offer the press")


def test_the_four_trades_are_open_at_the_same_moments() -> None:
    """Four cards that buy or sell a resource for silver, and one of them is not like the others.

    THE GRAIN STORE AND THE BREWERY WERE OPEN ONLY AFTER THE SOW while the Stone Yard and
    Indulgences were open before it as well -- the same question answered two ways. Nothing
    distinguishes them: a trade is worth having before the acolytes go up for the same reason in
    every case, which is that what the turn is about to cost is not yet known. Found by reading
    the cards against the sets, not by anything failing, which is why it is written down here.

    NAMED RATHER THAN DERIVED FROM THE CARDS. A loop that worked out "which buildings are trades"
    from the catalogue's wording would agree with whatever the wording happened to be, and the
    claim is about these four.

    Falsify: take the first moment back from either wheat trade; take it from the stone or the
    piety one, which would make the four agree by making them all wrong.
    """
    trades = ("brewery", "grain_store", "indulgences", "stone_yard")
    windows = {one: hire_windows_for(one) for one in trades}
    assert all(HIRE_WINDOW_BEFORE_SOW in w for w in windows.values()), (
        "a trade cannot be hired before the sow: %s"
        % {k: v for k, v in windows.items() if HIRE_WINDOW_BEFORE_SOW not in v})
    assert all(HIRE_WINDOW_BEFORE_ACTION in w for w in windows.values()), (
        "a trade cannot be hired before the action: %s"
        % {k: v for k, v in windows.items() if HIRE_WINDOW_BEFORE_ACTION not in v})
    # AND THEY AGREE WITH EACH OTHER, which is the thing that was wrong rather than any one of
    # them being wrong on its own.
    assert len(set(windows.values())) == 1, (
        "the four trades are open at different moments: %s" % windows)


def test_the_windows_are_the_turns_own_three_and_hire_windows_for_keeps_their_order() -> None:
    """Three moments, in the order a turn passes them.

    THE ORDER IS LOAD-BEARING. A board asking "is this the last window this building has" takes
    the last element; if the names came back in set order that question would have a different
    answer on different days.

    Falsify: return the windows unordered; add a fourth moment without saying where it falls.
    """
    assert HIRE_WINDOW_NAMES == (
        HIRE_WINDOW_BEFORE_SOW, HIRE_WINDOW_BEFORE_ACTION, HIRE_WINDOW_END_OF_TURN)
    assert set(HIRE_WINDOW_BUILDING_IDS) == set(HIRE_WINDOW_NAMES), (
        "the window table and the window names disagree about which moments exist")
    # GUILD IS THE ONE IN ALL THREE, so it is the only building that can show the order at all.
    assert hire_windows_for("guild") == HIRE_WINDOW_NAMES, (
        "the windows a building holds do not come back in the turn's order: %s"
        % (hire_windows_for("guild"),))
    assert hire_windows_for("library") == (HIRE_WINDOW_END_OF_TURN,)
    assert hire_windows_for("dormitory") == (HIRE_WINDOW_BEFORE_SOW,)
    assert hire_windows_for("nothing_by_this_name") == ()


# WHAT THE ENGINE'S OWN PROJECTION SAYS, for the buildings it can reach. Read as (building, the
# engine windows it is offered in, the position it was read in), and checked against the list
# rather than restated by it.
#
# THE POSITION IS PART OF THE FACT. A building the scenario has not dealt is offered in no window
# at all -- Pulpit is dated in pulpit_2p and silent in movement_2p -- so a transcript that named
# only the windows would read as the engine changing its mind about a building it was never
# asked about.
ENGINE_HAS_AN_OPINION = (
    ("dormitory", ("beginning",), "movement_2p"),
    ("inquisition", ("beginning",), "movement_2p"),
    ("pulpit", ("beginning",), "pulpit_2p"),
    ("library", ("end",), "movement_2p"),
    ("guild", ("beginning", "end"), "movement_2p"),
)


@pytest.mark.parametrize("building_id, offered_in, scenario_name", ENGINE_HAS_AN_OPINION)
def test_the_list_agrees_with_the_engine_wherever_the_engine_is_asked(
    building_id: str, offered_in: tuple[str, ...], scenario_name: str
) -> None:
    """A building the engine dates must not be dated differently here.

    THE TWO VOCABULARIES ARE NOT THE SAME AND THE MAPPING IS THE POINT. The engine's `beginning`
    is everything before the resolution is committed, which spans both of the board's first two
    moments; its `end` is after. So a building the engine offers only at the beginning must hold
    no end-of-turn window here, and one it offers only at the end must hold nothing before it.

    AND THIS IS WHERE PULPIT AND GUILD WERE WRONG before the list existed: the board's three ID
    sets have no name for "beginning only but not a start-of-turn relocation", so Pulpit stayed
    open through the sow, and none for "both ends", so Guild shut at the commit.

    Falsify: give an end-only building a window before the action; give a beginning-only one an
    end-of-turn window.
    """
    mine = set(hire_windows_for(building_id))
    assert mine, "%s holds no window at all" % building_id
    if "end" not in offered_in:
        assert HIRE_WINDOW_END_OF_TURN not in mine, (
            "the engine offers %s only at %s, and the list keeps it hireable at the end of the "
            "turn" % (building_id, " and ".join(offered_in)))
    if "beginning" not in offered_in:
        assert mine == {HIRE_WINDOW_END_OF_TURN}, (
            "the engine offers %s only at the end of a turn, and the list offers it earlier: %s"
            % (building_id, sorted(mine)))


def test_the_engine_still_dates_the_buildings_this_file_says_it_does() -> None:
    """The table above is read off the engine, so the engine has to still say it.

    WITHOUT THIS THE GUARD ABOVE IS A COPY. ENGINE_HAS_AN_OPINION is a transcript of what
    `building_ability_windows()` answered when it was written; if the engine's answer moves and
    the transcript does not, the comparison passes while comparing the list against history.

    Falsify: change which window offers Library and leave the table alone.
    """
    for building_id, offered_in, scenario_name in ENGINE_HAS_AN_OPINION:
        scenario = load_scenario("scenarios/playtest/%s.json" % scenario_name)
        windows = building_ability_windows(
            scenario.state, scenario.config, acting_player=scenario.state.active_player)
        got = tuple(
            name for name in ("beginning", "end")
            if any(a.building_key == building_id and a.usable for a in windows[name].abilities)
        )
        assert got == offered_in, (
            "this file says the engine offers %s in %s in %s, and it offers it in %s"
            % (building_id, offered_in, scenario_name, got))


def test_the_recorder_puts_the_windows_in_what_it_writes() -> None:
    """The capture emits them, asked of the capture and not of a file it wrote once.

    THE RECORDINGS ON DISK ARE NOT EVIDENCE OF THIS. They carry the windows because they were
    re-recorded; rename the key the recorder writes and every file already on disk still has the
    old one, so the guard below passes while the next recording made is silently missing them.
    Found exactly that way: the mutation that stopped the recorder emitting them survived.

    ASKED OF THE PROJECTION, which is where the capture lives now -- pilgrim/io/board/buildings.py
    rather than the script that writes its answer to disk.
    """
    scenario = load_scenario(ANY_SCENARIO)
    record = capture_buildings(scenario.state, scenario.config)
    assert record.get("hire_window_names") == list(HIRE_WINDOW_NAMES), (
        "the recorder writes the moments as %r" % (record.get("hire_window_names"),))
    for window in HIRE_WINDOW_NAMES:
        assert (record.get("hire_windows") or {}).get(window) == sorted(
            HIRE_WINDOW_BUILDING_IDS[window]), (
            "the recorder writes a %s window of %r"
            % (window, (record.get("hire_windows") or {}).get(window)))
    # AND THE SET BESIDE THEM, FOR THE SAME REASON AND FOUND THE SAME WAY. A building hired
    # outside a turn is in no window, so a projection that stopped emitting this would leave the
    # board with a card it can say nothing about -- and the recordings on disk would go on
    # carrying it, exactly as they went on carrying the windows. The mutation that dropped this
    # line survived until it was written.
    assert record.get("hired_outside_a_turn") == sorted(HIRED_OUTSIDE_A_TURN), (
        "the recorder writes the buildings hired outside a turn as %r"
        % (record.get("hired_outside_a_turn"),))


def test_the_recorder_refuses_a_position_it_cannot_date() -> None:
    """A building standing in the position and in no window stops the recorder.

    WHICH IS THE WHOLE POINT OF CHECKING IT THERE. The list is hand-kept and the way it goes
    wrong is a building added to the catalogue and not added to a window -- and on the board that
    is silence, a card whose hire is never offered and never explained. The recorder is the last
    place that can still say which building and which file.

    DRIVEN BY TAKING ONE OUT OF THE ENGINE'S OWN SETS rather than by editing the position, so
    what is proved is the recorder's refusal and not a scenario's contents.

    Falsify: drop the check; narrow it to a building the position does not hold.
    """
    scenario = load_scenario(ANY_SCENARIO)
    # A COPY OF THE FACADE AND NOT THE ONE THE MODULE HOLDS. The projection builds its Engine once
    # at import now, so narrowing the shared object here would narrow it for every test that ran
    # after this one -- in whatever order they happened to run.
    engine = buildings_payload.Engine(**{
        name: getattr(buildings_payload._ENGINE, name)
        for name in buildings_payload.Engine.__slots__
    })
    # KOGGE STANDS IN THIS POSITION, which is what makes its absence from the windows a fault
    # rather than a building nobody is drawing.
    engine.hire_windows = {
        name: frozenset(ids) - {"kogge"} for name, ids in engine.hire_windows.items()
    }
    # A REFUSAL IS AN EXCEPTION NOW AND NOT AN EXIT. The projection is a library: a served
    # game has to be able to answer this, and a SystemExit would take the request's
    # thread with it. The command line still turns it back into an exit.
    with pytest.raises(CannotProject) as refused:
        buildings_payload.capture(scenario.state, scenario.config, engine)
    assert "kogge" in str(refused.value), (
        "the recorder refused without naming the building: %s" % refused.value)


@pytest.mark.parametrize("name", sorted(p.name for p in RECORDINGS.glob("building_state*.json")))
def test_the_recordings_carry_the_windows_the_engine_holds(name: str) -> None:
    """A board recording carries the list, and carries the same one.

    THE BOARD CANNOT IMPORT THE ENGINE, so the only way the windows reach it is the recording --
    and a recording made before the list grew would leave the page reading a stale set with no
    symptom but a hire that is never offered.

    Falsify: stop emitting the windows; emit them in set order; let a recording go stale.
    """
    rec = json.loads((RECORDINGS / name).read_text(encoding="utf-8"))
    assert rec.get("hire_window_names") == list(HIRE_WINDOW_NAMES), (
        "%s names the moments %r" % (name, rec.get("hire_window_names")))
    carried = rec.get("hire_windows") or {}
    for window in HIRE_WINDOW_NAMES:
        assert carried.get(window) == sorted(HIRE_WINDOW_BUILDING_IDS[window]), (
            "%s carries a stale %s window: %r" % (name, window, carried.get(window)))
