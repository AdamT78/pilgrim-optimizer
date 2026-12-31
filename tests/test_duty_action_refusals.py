"""Why a duty action is closed, held against the one thing that decides whether it is.

THE OFFERS SAY WHETHER AND NOTHING ELSE CAN. A board draws the turns it is offered, so a duty
action the engine withholds arrives as an absence -- and read back to the player the absence is
"Allocation is not something this turn can do", which was read from a game on 30 December 2026 by
a seat stood on Allocation with nobody to relocate. `duty_action_refusal` names the cause. It
decides nothing: it is asked only of an action that is not offered.

SO THE GUARD IS THE TWO HELD TO EACH OTHER, over every saved position and every sow the board
holds a turn for. An action with a name is not on offer. An action that is not on offer has a
name. The second half is what keeps the safety net off the board: the one sentence left for a
closure nobody named is true of every refusal and of no use to anybody, and with this green no
saved position reaches it.

AND THE TILE'S OWN CAUSE IS BUILT BY HAND, because the corpus does not hold it. A seat outnumbered
where it stands owes a silver to act there; no saved position has a seat that cannot pay it, or
one whose silver was needed twice. Those are positions made here, and each is held against the
engine's own offers for it rather than against what this file expects them to be.
"""

from __future__ import annotations

import collections
import glob
import itertools
import json
from dataclasses import replace

import pytest

from pilgrim.io.board import capture_answers, capture_seats
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction, action_id
from pilgrim.model.enums import PlayerId, TurnResolutionType
from pilgrim.model.special_activities import SPECIAL_ACTIVITY_IDS
from pilgrim.rules.duties import (
    DUTY_ACTION_REFUSALS,
    DUTY_NO_BUILDING_TO_DONATE,
    DUTY_NOBODY_TO_RELOCATE,
    DUTY_NOT_ENOUGH_STONE,
    DUTY_NOTHING_TO_GIVE,
    DUTY_OUTNUMBERED_LEAVES_TOO_LITTLE,
    DUTY_OUTNUMBERED_NO_SILVER,
    DUTY_VALUE_TOO_LOW,
)
from pilgrim.rules.ordination import (
    ORDINATION_ABBEY_EMPTY,
    ORDINATION_DUTY_VALUE_SPENT,
    ORDINATION_FURTHER_STEP_REFUSALS,
    ORDINATION_NO_WHEAT,
    ORDINATION_REFUSALS,
    ORDINATION_STEP_TYPES,
    ORDINATION_VILLAGE_EMPTY,
    ORDINATION_WHEAT_SPENT,
    apply_ordination_step,
    legal_ordination_steps,
    ordination_step_refusal,
)
from pilgrim.rules.special_activities import legal_allocation_moves
from pilgrim.rules.transition import duty_action_refusal, legal_actions, standing_after_sow

# THE CORPORA EVERY CORPUS GUARD WALKS, AND THE POSITIONS A PLAYER CAN OPEN, which are where a
# sentence is actually read.
CORPORA_AND_POSITIONS = (
    sorted(glob.glob("scenarios/*.json")) + sorted(glob.glob("scenarios/playtest/*.json"))
    + sorted(glob.glob("positions/*.json")))

EVERY_NAME = set(DUTY_ACTION_REFUSALS) | set(ORDINATION_REFUSALS) | set(
    ORDINATION_FURTHER_STEP_REFUSALS)


def _hires_as_it_goes(said: dict) -> bool:
    """Whether a turn hires a building inside itself, which the board never holds.

    THE BOARD'S OWN DOOR, SPELLED A THIRD TIME ON PURPOSE. Every hire is a step of its own on the
    board, so a whole turn that hires as it goes is dropped where the offers are read -- see
    `hiresAsItGoes` in the page and its second spelling in tests/test_board_narrowing.py. What a
    player can press is what is left, and that is what a name has to agree with.
    """
    freed = said.get("wagon_yard") or []
    return said.get("hire") is not None or bool(said.get("payment")) or bool(freed and freed[0])


def _the_sows_the_board_stands_in(state, config):
    """Each sow the board holds a turn for, with those turns and the tiles it leaves stood on.

    A SOW THE BOARD NEVER STANDS IN IS LEFT OUT, and there is one kind: a Cloisters walk that
    gives back the tile it just stepped onto. The board sends the plain sow for it -- see
    tests/test_board_narrowing.py -- and the engine offers such a walk only the actions the
    plain sow does not already spell, so its absences are not refusals.
    """
    held = [one for one in capture_answers(state, config)["offers"]
            if not _hires_as_it_goes(one["answers"]) and one["answers"].get("tile") is not None]
    if not held:
        return
    by_id = {action_id(action): action for action in legal_actions(state, config)
             if isinstance(action, FullTurnAction)}
    sows: dict = collections.defaultdict(list)
    for one in held:
        sows[json.dumps(one["answers"]["walk"], sort_keys=True)].append(one["answers"])
    for turns in sows.values():
        walk = turns[0]["walk"]
        gives_back = walk["given_up"] is not None and any(
            route[-1] == walk["given_up"] for route in walk["paths"])
        first = next(one for one in held if one["answers"] is turns[0])
        yield gives_back, turns, standing_after_sow(state, config, by_id[first["id"]])


def _may_follow(seat, took: collections.Counter, step: str):
    """Whether `step` may follow `took`, asked of the ordination's own primitives with wheat lent.

    None where `took` could not have been taken at all -- a Mission out of an empty Abbey -- so
    the row for it is one no press reaches. Ordains first, which is legal wherever any order is.
    """
    walker = replace(seat, resources=replace(seat.resources, wheat=9))
    try:
        for kind in ORDINATION_STEP_TYPES:
            for _ in range(took[kind]):
                walker = apply_ordination_step(walker, kind)
    except ValueError:
        return None
    return step in legal_ordination_steps(walker)


def _held_against_the_offers(state, config, counted: collections.Counter, where: str) -> None:
    """Every action on every tile a sow leaves stood on: named if and only if it is not offered."""
    seat = state.player_state(state.active_player)
    held_by_the_seat = capture_seats(state, config)["seats"][int(state.active_player)]
    for gives_back, turns, tiles in _the_sows_the_board_stands_in(state, config):
        if gives_back:
            counted["sows the board sends as the plain sow"] += 1
            continue
        counted["sows"] += 1
        for position, tile in tiles.items():
            for resolution, reading in tile["resolutions"].items():
                mine = [one for one in turns
                        if one["tile"] == position and one["resolution"] == resolution]
                named = reading["refusal"]
                counted["actions asked"] += 1
                counted["closed" if named else "open"] += 1
                assert named is None or named in EVERY_NAME, (
                    "%s: %r is not a name the vocabulary holds" % (where, named))
                assert not (mine and named), (
                    "%s: %s on tile %d is called %s and the engine is offering it"
                    % (where, resolution, position, named))
                assert mine or named, (
                    "%s: %s on tile %d is not offered and nothing says why, so a board would "
                    "say only that it cannot be done" % (where, resolution, position))
                # AND WHAT THE SEAT HOLDS CLOSES IT ON EVERY TILE, or the mark greyed before the
                # sow would be grey over an action the sow then opens.
                before = held_by_the_seat["duty_actions"].get(resolution)
                assert before is None or named is not None, (
                    "%s: the seat's own holdings close %s (%s) and tile %d offers it"
                    % (where, resolution, before, position))
                if resolution != TurnResolutionType.ORDINATION.value:
                    continue
                taken = [collections.Counter(one.get("ordination") or []) for one in mine]
                for row in reading["steps"]:
                    took = collections.Counter(
                        {kind: row[kind] for kind in ORDINATION_STEP_TYPES})
                    if +took and not any(
                            all(seq[k] >= n for k, n in took.items()) for seq in taken):
                        continue
                    for step, why in row["next"].items():
                        allowed = _may_follow(seat, took, step)
                        if allowed is None:
                            continue
                        more = took + collections.Counter({step: 1})
                        can = allowed and any(
                            all(seq[k] >= n for k, n in more.items()) for seq in taken)
                        counted["steps asked"] += 1
                        assert why is None or why in EVERY_NAME, (where, why)
                        assert not (can and why), (
                            "%s: after %s a further %s is called %s and a turn on offer takes "
                            "it" % (where, dict(took), step, why))
                        assert can or why, (
                            "%s: after %s no turn takes a further %s and nothing says why"
                            % (where, dict(took), step))
                    # AND WHERE THE ORDINATION IS OPEN, OR THE TILE IS FREE, THE ROW FOR NOTHING
                    # PRESSED IS WHAT THE SEAT WAS TOLD BEFORE THE SOW. The board greys a step
                    # from the seat's own lack until the tile's reading lands and from the row
                    # after, and redraws only the line when it does -- so the two must agree
                    # about WHETHER, wherever the offers have not already said.
                    if not +took and (mine or reading["silver_cost"] == 0):
                        assert row["next"] == held_by_the_seat["ordination"], (
                            "%s: the ordination's row for nothing pressed (%s) is not what the "
                            "seat was told before the sow (%s)"
                            % (where, row["next"], held_by_the_seat["ordination"]))


@pytest.mark.corpus_pin
def test_a_name_and_the_offers_never_disagree_over_any_saved_position() -> None:
    """Falsified by a closed action with no name, or a name on an action the engine offers.

    EVERY SAVED POSITION, EVERY SOW THE BOARD STANDS IN, EVERY ACTION ON EVERY TILE IT LEAVES
    STOOD ON -- and for an ordination, every step that could follow every count of steps a turn
    on offer holds. See the module docstring for why both halves are held.

    THE COUNTS ARE PINNED so a guard that stopped looking is a failure here and not a quiet pass:
    the corpus changing under it moves them, and so does a name being lost.

    Falsify: name an offered action; return None for a closed one; ask the rule a second way and
    let it drift from the enumeration; forget the tile's silver; let the seat's holdings close
    what a tile opens.
    """
    counted: collections.Counter = collections.Counter()
    seen: collections.Counter = collections.Counter()
    for path in CORPORA_AND_POSITIONS:
        scenario = load_scenario(path)
        before = sum(counted.values())
        _held_against_the_offers(scenario.state, scenario.config, counted, path)
        counted["positions"] += sum(counted.values()) > before
        for _, _, tiles in _the_sows_the_board_stands_in(scenario.state, scenario.config):
            for tile in tiles.values():
                for reading in tile["resolutions"].values():
                    seen[reading["refusal"]] += 1
    # AND ONE POSITION MORE, 31 December 2026: `dormitory_inquisition_and_library_on_a_full_board`,
    # written for the board. Measured on its own it is four sows, seventeen actions asked and
    # all seventeen open, and twelve steps -- which is the whole of what moved, so nothing
    # closed that was open and nothing saved before it changed.
    #
    # AND ONE MORE THE SAME DAY: `scriptorium_and_customs_house_on_a_full_board`. Measured on
    # its own it is five sows, twenty-six actions asked and all twenty-six open, and ten steps,
    # which again is the whole of what moved.
    assert dict(counted) == {
        "positions": 357,
        "sows": 763,
        "sows the board sends as the plain sow": 111,
        "actions asked": 2211,
        "open": 1689,
        "closed": 522,
        "steps asked": 704,
    }, dict(counted)
    # AND WHICH NAMES THE CORPUS WITNESSES, so the ones it does not are known and not assumed.
    # The two a tile's cost gives are built by hand below; nothing saved reaches them.
    assert {name for name in seen if name} == EVERY_NAME - {
        DUTY_OUTNUMBERED_NO_SILVER, DUTY_OUTNUMBERED_LEAVES_TOO_LITTLE,
        ORDINATION_ABBEY_EMPTY, ORDINATION_WHEAT_SPENT, ORDINATION_DUTY_VALUE_SPENT,
    }, sorted(str(name) for name in seen)


# -------------------------------------------------------------------------------------------------
# THE TILE'S OWN CAUSE, WHICH NOTHING SAVED HOLDS.
# -------------------------------------------------------------------------------------------------

DUTY_AT = {"clerical": 2, "construct": 4, "give_alms": 5, "ordination": 6, "allocation": 7}


def _stood(duty: str, *, stone=0, silver=0, wheat=0, village=2, abbey=0, holds=(),
           outnumbered=True):
    """A seat with one Acolyte a step short of `duty`, and three of another seat's waiting on it.

    Made from a saved position so everything not said here is a real game's: the board, the
    market and the round, in which the Chapel is already open to build. What the seat holds is
    put in its hand as it is, and a building it holds is open from the round the Bank was.
    """
    scenario = load_scenario("positions/bank_on_a_full_board.json")
    state, config = scenario.state, scenario.config
    me = state.active_player
    them = next(PlayerId(index) for index in range(state.player_count) if PlayerId(index) != me)
    at = DUTY_AT[duty]
    mine = [0] * len(state.player_vector(me))
    mine[at - 1] = 1
    theirs = [0] * len(mine)
    theirs[at] = 3 if outnumbered else 0
    seat = state.player_state(me)
    seat = replace(
        seat,
        resources=replace(seat.resources, stone=stone, silver=silver, wheat=wheat),
        workforce=replace(seat.workforce, mancala=tuple(mine), village=village, abbey=abbey),
        player_board_slots=replace(seat.player_board_slots, active_buildings=tuple(holds)),
    )
    opened = dict(state.building_availability)
    the_banks_round = opened.pop("bank")
    for building in holds:
        opened[building] = the_banks_round
    assert len(holds) <= 1, "one building in hand is what the Bank's round has room for"
    state = (state.with_player_state(me, seat)
             .with_player_vector(them, tuple(theirs))
             .with_building_market(tuple(b for b in state.building_market if b not in holds))
             .with_building_availability(tuple(sorted(opened.items()))))
    return state, config


def _on(state, config, duty: str) -> dict:
    """What the tile says of each of its actions, with the offers already held against it."""
    counted: collections.Counter = collections.Counter()
    _held_against_the_offers(state, config, counted, duty)
    assert counted["actions asked"], "the position offers no sow that ends on %s" % duty
    for gives_back, _, tiles in _the_sows_the_board_stands_in(state, config):
        if not gives_back and DUTY_AT[duty] in tiles:
            return tiles[DUTY_AT[duty]]["resolutions"]
    raise AssertionError("no sow the board stands in ends on %s" % duty)


def test_a_seat_that_cannot_pay_to_stand_is_outnumbered_and_not_short_of_anything_else() -> None:
    """Falsified by "no wheat" said to a seat that could not have acted with a barn of it.

    THE TILE'S SILVER COMES FIRST BECAUSE IT STOPS EVERYTHING. A seat outnumbered where it stands
    owes one silver to take any of the tile's own actions, and a seat holding none takes none --
    so naming its empty Abbey, its lack of a building or its wheat would point at something that
    is not what stopped it.

    Falsify: ask the action's own cause first; name the tile's cost only where nothing else is
    missing; charge a seat that is not outnumbered.
    """
    said = _on(*_stood("ordination", silver=0, wheat=0, village=0), "ordination")
    assert said["ordination"]["refusal"] == DUTY_OUTNUMBERED_NO_SILVER, said
    assert said["ordination"]["steps"][0]["next"] == {
        step: DUTY_OUTNUMBERED_NO_SILVER for step in ORDINATION_STEP_TYPES}, (
        "the steps are told something other than what closed the action they belong to: %s"
        % said["ordination"]["steps"][0])
    for duty in ("clerical", "give_alms", "allocation", "construct"):
        said = _on(*_stood(duty, silver=0, wheat=2, stone=3), duty)
        assert {reading["refusal"] for reading in said.values()} == {
            DUTY_OUTNUMBERED_NO_SILVER}, (duty, said)
    # AND THE TITHE SITS OUTSIDE THE COST, which is why it is what a seat that cannot pay still
    # has: nothing closes it, at any price.
    state, config = _stood("clerical", silver=0)
    assert duty_action_refusal(state, config, player=state.active_player,
                               resolution=TurnResolutionType.TITHE, silver_owed=1) is None, (
        "a seat that cannot pay to act was told it cannot take the tithe either")
    assert duty_action_refusal(
        state, config, player=state.active_player, silver_owed=1,
        resolution=TurnResolutionType.CLERICAL_DEVOTION) == DUTY_OUTNUMBERED_NO_SILVER
    # AND A SEAT NOBODY OUTNUMBERS OWES NOTHING, so the same empty purse is told the action's
    # own cause -- or nothing, where there is none.
    alone = _on(*_stood("clerical", silver=0, outnumbered=False), "clerical")
    assert {reading["refusal"] for reading in alone.values()} == {None}, alone
    alone = _on(*_stood("allocation", silver=0, outnumbered=False), "allocation")
    assert alone["allocation"]["refusal"] == DUTY_NOBODY_TO_RELOCATE, alone


def test_silver_the_tile_takes_is_named_where_the_action_needed_it_too() -> None:
    """Falsified by "nothing to give" said to a seat looking at a silver.

    A SEAT CAN PAY TO STAND AND THEN HAVE NOTHING LEFT TO ACT WITH. Its one silver was going to
    be its alms, or the Bank's stand-in for a wheat or a stone; the tile takes it first. Told
    "no silver or wheat to give" it would be told something untrue -- it has a silver, and it
    is the cost that is in the way. So where an action is open at no cost and closed at this
    one, the cost is what is named.

    AND ONLY THERE. A seat that would be short on a tile that cost nothing is told what it is
    short of, outnumbered or not.

    Falsify: name the action's own lack whatever caused it; name the cost wherever there is one;
    forget that a Bank's silver is spent twice.
    """
    said = _on(*_stood("give_alms", silver=1), "give_alms")
    assert said["give_alms_paid"]["refusal"] == DUTY_OUTNUMBERED_LEAVES_TOO_LITTLE, said
    assert said["give_alms_donate_building"]["refusal"] == DUTY_NO_BUILDING_TO_DONATE, (
        "a seat with no building was told about the tile's cost, which is not what stands "
        "between it and a donation: %s" % said)
    for enough in ({"silver": 2}, {"silver": 1, "wheat": 1}):
        said = _on(*_stood("give_alms", **enough), "give_alms")
        assert said["give_alms_paid"]["refusal"] is None, (enough, said)
    alone = _on(*_stood("give_alms", silver=0, outnumbered=False), "give_alms")
    assert alone["give_alms_paid"]["refusal"] == DUTY_NOTHING_TO_GIVE, alone

    # ---- THE BANK'S SILVER, standing in for the wheat an ordination costs.
    said = _on(*_stood("ordination", silver=1, holds=("bank",)), "ordination")
    assert said["ordination"]["refusal"] == DUTY_OUTNUMBERED_LEAVES_TOO_LITTLE, said
    assert said["ordination"]["steps"][0]["next"] == {
        step: DUTY_OUTNUMBERED_LEAVES_TOO_LITTLE for step in ORDINATION_STEP_TYPES}, said
    said = _on(*_stood("ordination", silver=2, holds=("bank",)), "ordination")
    assert said["ordination"]["refusal"] is None, said
    assert said["ordination"]["steps"][0]["next"] == {
        "ordain": None, "mission": ORDINATION_ABBEY_EMPTY}, said
    said = _on(*_stood("ordination", silver=1), "ordination")
    assert said["ordination"]["refusal"] == ORDINATION_NO_WHEAT, (
        "without a Bank the silver was never going to be wheat, and the seat is short of "
        "wheat on any tile: %s" % said)

    # ---- AND FOR THE STONE A BUILDING COSTS.
    built = dict(holds=("bank",))
    said = _on(*_stood("construct", silver=1, **built), "construct")
    assert said["construct_building"]["refusal"] == DUTY_OUTNUMBERED_LEAVES_TOO_LITTLE, said
    said = _on(*_stood("construct", silver=2, **built), "construct")
    assert said["construct_building"]["refusal"] is None, said
    said = _on(*_stood("construct", silver=1), "construct")
    assert said["construct_building"]["refusal"] == DUTY_NOT_ENOUGH_STONE, said
    assert said["construct_building_and_road_deferred"]["refusal"] == DUTY_VALUE_TOO_LOW, (
        "a building and a road in one action need a duty value of two, and that is what an "
        "outnumbered seat is short of before it is short of stone: %s" % said)


def test_an_ordination_under_way_is_told_what_its_own_steps_used_up() -> None:
    """Falsified by a seat that has just paid a wheat being told it has none.

    EACH STEP TAKEN CHANGES WHAT CAN FOLLOW. It costs a wheat, it counts against the duty
    value, and it moves somebody -- an Ordain fills the Abbey a Mission then empties. So the
    answer to "why not one more" is a row per count of steps taken, and three things can be on
    it that the answer before the first step never has: the wheat WENT, the duty value went,
    and the people are where the steps left them rather than where the turn began.

    AND THE BUILDINGS IN HAND MOVE THE ROWS THE WAY THEY MOVE THE OFFERS. An Infirmary is one
    more step. A Mill waives what a step costs and not the wheat the seat must hold to take it,
    which is the Mill's own rule: it does not ordain a seat with none.

    Every row here is also held against the engine's offers for the position, through `_on`.

    Falsify: say "no wheat" after a step was paid for; count the duty value before the wheat;
    read the Abbey as it stood when the turn began; forget the Infirmary; let the Mill walk a
    step the seat holds no wheat for.
    """
    def rows(**held):
        said = _on(*_stood("ordination", outnumbered=False, **held), "ordination")
        return {(row["ordain"], row["mission"]): row["next"]
                for row in said["ordination"]["steps"]}

    # A SEAT NOBODY OUTNUMBERS HAS A DUTY VALUE OF TWO.
    one_wheat = rows(wheat=1)
    assert one_wheat[0, 0] == {"ordain": None, "mission": ORDINATION_ABBEY_EMPTY}, one_wheat
    assert one_wheat[1, 0] == {"ordain": ORDINATION_WHEAT_SPENT,
                               "mission": ORDINATION_WHEAT_SPENT}, (
        "a seat that paid its one wheat for an Ordain is not told that the wheat went: %s"
        % one_wheat[1, 0])
    two_wheat = rows(wheat=2)
    assert two_wheat[1, 0] == {"ordain": None, "mission": None}, (
        "the Acolyte an Ordain has just put in the Abbey may not be sent out: %s"
        % two_wheat[1, 0])
    for full in ((2, 0), (1, 1)):
        assert two_wheat[full] == {"ordain": ORDINATION_DUTY_VALUE_SPENT,
                                   "mission": ORDINATION_DUTY_VALUE_SPENT}, (full, two_wheat)
    assert sorted(two_wheat) == [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (2, 0)], (
        "the rows are not one per count of steps up to the duty value: %s" % sorted(two_wheat))
    last_serf = rows(wheat=2, village=1)
    assert last_serf[1, 0] == {"ordain": ORDINATION_VILLAGE_EMPTY, "mission": None}, (
        "the Village is read as it stood before the Ordain that emptied it: %s"
        % last_serf[1, 0])
    out_and_gone = rows(wheat=2, village=0, abbey=1)
    assert out_and_gone[0, 1] == {"ordain": ORDINATION_VILLAGE_EMPTY,
                                  "mission": ORDINATION_ABBEY_EMPTY}, out_and_gone[0, 1]

    # ---- AN INFIRMARY IN HAND IS ONE MORE STEP.
    with_infirmary = rows(wheat=3, holds=("infirmary",))
    assert with_infirmary[2, 0] == {"ordain": ORDINATION_VILLAGE_EMPTY, "mission": None}, (
        "an Infirmary in hand does not raise the ceiling: %s" % with_infirmary[2, 0])
    assert with_infirmary[2, 1]["mission"] == ORDINATION_DUTY_VALUE_SPENT, with_infirmary

    # ---- AND A MILL WAIVES THE COST, NOT THE HOLDING, so the rows are the same with one in hand
    # as without: the name asks whether a step can be paid for, and the Mill does not change it.
    assert rows(wheat=2, holds=("mill",)) == two_wheat and rows(
        wheat=1, holds=("mill",)) == one_wheat, "a Mill in hand moved a row"
    assert rows(wheat=0, holds=("mill",))[0, 0] == {
        step: ORDINATION_NO_WHEAT for step in ORDINATION_STEP_TYPES}
    assert rows(wheat=1, holds=("mill",))[1, 0] == {
        step: ORDINATION_WHEAT_SPENT for step in ORDINATION_STEP_TYPES}


def test_a_name_at_no_cost_is_what_the_seat_holds_and_is_published_with_it() -> None:
    """Falsified by a mark greyed before the sow for something a tile then opens.

    ASKED WITH NO TILE, THE NAME IS A FACT ABOUT THE SEAT, true wherever its sow ends: nobody to
    relocate, no building to give, nothing to give. That is what a board may grey before the
    sow, and the seats payload carries it for every seat -- only the closed ones, so an action
    missing there is open as far as the seat's holdings go.

    AND THE SEAT TO ACT HAS A BANK WHERE ITS TURN HAS ONE IN HAND, which is the caller's to
    say: a seat whose silver may stand in for stone is not short of stone.

    Falsify: publish an open action; ask at a cost; read another seat's Bank; write the tithe.
    """
    state, config = _stood("construct", silver=1)
    seats = capture_seats(state, config)["seats"]
    assert seats[0]["duty_actions"] == {
        "allocation": DUTY_NOBODY_TO_RELOCATE,
        "construct_building": DUTY_NOT_ENOUGH_STONE,
        "construct_building_and_road_deferred": DUTY_NOT_ENOUGH_STONE,
        "give_alms_donate_building": DUTY_NO_BUILDING_TO_DONATE,
        "ordination": ORDINATION_NO_WHEAT,
    }, seats[0]["duty_actions"]
    assert "tithe" not in seats[1]["duty_actions"], seats[1]["duty_actions"]
    assert seats[1]["duty_actions"]["give_alms_paid"] == DUTY_NOTHING_TO_GIVE, (
        "a seat that is not acting is not answered for: %s" % seats[1]["duty_actions"])
    for resolution in TurnResolutionType:
        named = duty_action_refusal(state, config, player=state.active_player,
                                    resolution=resolution)
        assert seats[0]["duty_actions"].get(resolution.value) == named, (resolution, named)

    banked, config = _stood("construct", silver=1, holds=("bank",))
    held = capture_seats(banked, config)["seats"][0]["duty_actions"]
    assert held == {"allocation": DUTY_NOBODY_TO_RELOCATE}, (
        "a seat whose silver may stand in for stone and wheat is told it is short of them, or "
        "one that owns a building is told it has none to give: %s" % held)


def test_there_are_no_allocation_moves_only_where_there_is_nobody_to_move() -> None:
    """Falsified by "nobody to relocate" said to a seat with an Acolyte it could have moved.

    THE NAME IS GIVEN WHEREVER THE ALLOCATION HAS NO MOVE, and it is only honest if those are
    the same thing. They are: one Acolyte anywhere is a move -- out of the Abbey onto a space, or
    off a space back into it. Every small seat is asked, so a rule that one day stops a move for
    another reason is a failure here and not a wrong sentence on a board.
    """
    scenario = load_scenario("positions/bank_on_a_full_board.json")
    seat = scenario.state.player_state(scenario.state.active_player)
    for abbey in range(3):
        for spaces in itertools.product(range(2), repeat=len(SPECIAL_ACTIVITY_IDS)):
            placed = seat.special_activities
            for activity_id, many in zip(SPECIAL_ACTIVITY_IDS, spaces, strict=True):
                placed = placed.with_count(activity_id, many)
            made = replace(seat, workforce=replace(seat.workforce, abbey=abbey),
                           special_activities=placed)
            nobody = abbey == 0 and not any(spaces)
            assert (not legal_allocation_moves(made, capacity=1)) == nobody, (abbey, spaces)


def test_the_row_before_a_step_is_the_rule_the_step_has_always_had() -> None:
    """Falsified by two spellings of one rule that have come apart.

    `ordination_step_refusal` IS THE RULE THE LEGAL STEPS ARE WRITTEN FROM, and the row for
    nothing pressed on a tile that costs nothing answers the same question by another road --
    through the price, because it has to agree with the offers where a tile does cost. So the
    two are asked of the same seats and must say the same thing.
    """
    for held in (dict(wheat=0), dict(wheat=1, village=0), dict(wheat=1, abbey=1, village=0),
                 dict(wheat=0, silver=1, holds=("bank",)), dict(wheat=0, holds=("bank",))):
        state, config = _stood("ordination", outnumbered=False, **held)
        seat = state.player_state(state.active_player)
        stand_in = seat.resources.silver if "holds" in held else 0
        said = _on(state, config, "ordination")["ordination"]["steps"][0]["next"]
        assert said == {step: ordination_step_refusal(seat, step, stand_in=stand_in)
                        for step in ORDINATION_STEP_TYPES}, (held, said)
