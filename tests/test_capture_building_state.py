"""What crosses the seam to the buildings column, and what deliberately does not.

THIS RECORDER IS THE ONLY THING IN ui/board_v2 THAT IMPORTS THE ENGINE, which is why it is a
script run when the state changes rather than part of the page build -- the generator still needs
nothing but the standard library. These tests live in the engine's own lane for the same reason:
the lab lane runs under whatever Python the laptop has, and the engine needs 3.12.

WHAT IS BEING GUARDED. The column draws ownership, liveness, a hire's price and an in-effect
light. Every one of those values exists in the engine already, so the risk here is not a missing
field -- it is a field the recorder answers for ITSELF, in slightly different words from the
engine, and then two places disagree about the same game.
"""

from __future__ import annotations

import importlib.util
import pathlib

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import TurnResolutionType
from pilgrim.rules.buildings import BuildingAbilityReason, building_ability_in_turn
from pilgrim.rules.transition import apply_action, apply_turn_step, legal_actions, turn_steps

RECORDER = (
    pathlib.Path(__file__).resolve().parents[1]
    / "ui"
    / "board_v2"
    / "buildings"
    / "capture_building_state.py"
)

HIRE = "scenarios/allocation_hire_infirmary_chapter_house_bank_001.json"
OWNED_STEP = "scenarios/guild_active_move_merchant_001.json"
PERMITTER_STEP = "scenarios/wagon_yard_active_free_hire_market_bank_ordination_001.json"
# A position where seat ONE is acting and the two purses differ. Both of those matter: a
# recorder hard-wired to seat zero passes every test taken from a scenario where seat zero
# happens to be the one acting, which is most of them.
OFF_SEAT_PURSE = "scenarios/alms_season_end_fourth_season_game_end_001.json"


def _recorder():
    """Load the script by path; it is a tool, not an importable module of the package."""
    spec = importlib.util.spec_from_file_location("capture_building_state", RECORDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _capture(recorder, state, config):
    """Captured through the recorder's OWN `_engine()`, not through a wiring the test invents.

    An earlier version of this helper built the Engine itself, which meant every assertion below
    held even when `_engine()` was handing the recorder the bare position lookup.
    """
    return recorder.capture(state, config, recorder._engine())


def _row(record, building_id):
    return next(row for row in record["buildings"] if row["id"] == building_id)


def test_the_recorder_is_wired_to_the_turn_aware_lookup() -> None:
    """NAMED, BECAUSE EVERY OTHER TEST HERE WOULD PASS WITH THE WRONG ONE WIRED IN -- the two
    lookups agree on an untouched turn, and most positions are untouched turns.

    Falsify: wire `building_ability_source`; wire anything else of the same shape.
    """
    recorder = _recorder()
    assert recorder._engine().source is building_ability_in_turn, (
        "the recorder is reading the bare position lookup, so a building this turn has already "
        "spent will be recorded as free to use"
    )


def test_a_hire_records_the_seat_that_paid_for_it() -> None:
    """THE FIELD THAT WAS NULL IN EVERY RECORDING UNTIL THE ENGINE COULD DERIVE IT, and which
    the page has been reading the whole time -- `inEffectFor()` has had its hire clause since the
    iron landed on the cards, and nothing was ever putting a seat in it.

    Falsify: write null again; record the hire against a seat other than the one acting; read the
    hires from `used_buildings`, which an allocation hire does not enter.
    """
    recorder = _recorder()
    scenario = load_scenario(HIRE)
    hire = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.ALLOCATION
        and action.hired_building_id == "chapter_house"
    )
    after = apply_action(scenario.state, hire, scenario.config).state

    record = _capture(recorder, after, scenario.config)
    assert _row(record, "chapter_house")["hired_by"] == int(after.active_player)

    # AND NOTHING ELSE IS MARKED HIRED, because the light is per building and a recorder that
    # set the flag on the whole catalogue would light the column.
    hired = [row["id"] for row in record["buildings"] if row["hired_by"] is not None]
    assert hired == ["chapter_house"]


def test_an_untouched_turn_records_no_hire_at_all() -> None:
    """THE FLOOR, so that "fills it in" cannot be satisfied by filling it in always.

    Falsify: default `hired_by` to the acting seat; set it from ownership.
    """
    recorder = _recorder()
    scenario = load_scenario(HIRE)
    record = _capture(recorder, scenario.state, scenario.config)
    assert [row["id"] for row in record["buildings"] if row["hired_by"] is not None] == []


def test_the_recorded_reason_is_the_turn_s_and_not_the_bare_position_s() -> None:
    """THE WHOLE POINT OF ASKING `building_ability_in_turn`. After the step that spends it, the
    bare source lookup still reports the Guild reachable -- correctly, because reachability has
    not changed -- and a recorder that asked it would hand the column a card saying "yours, free
    to use" for an ability that cannot fire again this turn.

    Falsify: ask `building_ability_source` instead; record the reason from before the step.
    """
    recorder = _recorder()
    scenario = load_scenario(OWNED_STEP)
    step = next(
        step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "guild"
    )
    after = apply_turn_step(scenario.state, scenario.config, step)

    row = _row(_capture(recorder, after, scenario.config), "guild")
    assert row["used_this_turn"] is True
    assert row["reason"] == BuildingAbilityReason.ALREADY_USED.value
    assert row["usable"] is False


def test_a_permitter_records_that_it_is_still_in_effect() -> None:
    """The other spent reason, because ALREADY_USED for a permitter would tell the player their
    Bank had stopped working halfway through the turn it is working through.

    Falsify: collapse both spent reasons into ALREADY_USED.
    """
    recorder = _recorder()
    scenario = load_scenario(PERMITTER_STEP)
    step = next(
        step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "bank"
    )
    after = apply_turn_step(scenario.state, scenario.config, step)

    row = _row(_capture(recorder, after, scenario.config), "bank")
    assert row["reason"] == BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN.value


def test_no_window_reason_reaches_the_column() -> None:
    """THE PROJECTION IS NOT THIS RECORDER'S TO CARRY. MID_SOW and the two window reasons
    describe three turn windows at once, which is a thing `building_ability_windows()` answers
    and this column has no way to draw. A recording that leaked one would be handing the page a
    reason it must then decide how to ignore.

    Falsify: record from the windows instead of the position; pass a window's entries through.
    """
    recorder = _recorder()
    windows_only = {
        BuildingAbilityReason.MID_SOW.value,
        BuildingAbilityReason.END_OF_TURN_NOT_REACHED.value,
        BuildingAbilityReason.BEGINNING_OF_TURN_PASSED.value,
    }
    for scenario_path in (HIRE, OWNED_STEP, PERMITTER_STEP):
        scenario = load_scenario(scenario_path)
        record = _capture(recorder, scenario.state, scenario.config)
        leaked = {row["reason"] for row in record["buildings"]} & windows_only
        assert not leaked, f"{scenario_path} leaked a window reason into the column: {leaked}"


def test_the_acting_purse_is_recorded_and_is_the_acting_seat_s() -> None:
    """THE FRAME STATES A PRICE, AND A PRICE THE PLAYER CANNOT MEET SHOULD NOT READ THE SAME AS
    ONE THEY CAN. This is not the page's licence to decide affordability -- the engine already
    refuses an unaffordable hire with INSUFFICIENT_RESOURCE -- it is what the frame needs in
    order to SAY the arithmetic the engine performed.

    Falsify: record seat zero's purse regardless of who is acting; record the sum of all purses.
    """
    recorder = _recorder()
    scenario = load_scenario(HIRE)
    record = _capture(recorder, scenario.state, scenario.config)

    acting = scenario.state.player_state(scenario.state.active_player).resources
    assert record["acting_resources"] == {
        "stone": acting.stone,
        "silver": acting.silver,
        "wheat": acting.wheat,
    }
    assert record["acting_seat"] == int(scenario.state.active_player)


def test_the_purse_follows_the_acting_seat_and_not_the_first_chair() -> None:
    """THE SAMPLE IS CHOSEN SO THAT THE WRONG ANSWER CANNOT PASS. In most scenarios seat zero is
    the one acting, so a recorder reading `players[0]` is indistinguishable from a correct one.
    This position has seat ONE acting and two different purses.

    Falsify: read `state.players[0]`; sum the table; record the seat without its purse.
    """
    recorder = _recorder()
    scenario = load_scenario(OFF_SEAT_PURSE)
    acting_seat = int(scenario.state.active_player)
    assert acting_seat != 0, "this sample no longer has an off-seat acting, so it proves nothing"

    purses = [
        {"stone": p.resources.stone, "silver": p.resources.silver, "wheat": p.resources.wheat}
        for p in scenario.state.players
    ]
    assert purses[0] != purses[acting_seat], (
        "the two purses are now equal, so reading the wrong chair would pass"
    )

    record = _capture(recorder, scenario.state, scenario.config)
    assert record["acting_seat"] == acting_seat
    assert record["acting_resources"] == purses[acting_seat]


def test_the_recorded_ids_are_the_union_and_not_the_availability_table() -> None:
    """THE BUG THIS RECORDER WAS BORN WITH, kept as a test because the wrong answer looks right:
    `building_availability` holds the market timeline, so a building a player simply HAS -- never
    offered by the market -- is absent from it and was being dropped from the column.

    Falsify: record only availability; drop the owned or donated sets from the union.
    """
    recorder = _recorder()
    scenario = load_scenario(HIRE)
    record = _capture(recorder, scenario.state, scenario.config)

    recorded = {row["id"] for row in record["buildings"]}
    availability = {str(key) for key, _value in scenario.state.building_availability}
    held = {
        str(building_id)
        for player in scenario.state.players
        for attribute in ("active_buildings", "donated_buildings")
        for building_id in tuple(getattr(player.player_board_slots, attribute, ()) or ())
    }
    assert held, "no player holds a building here, so the union proves nothing"
    assert held <= recorded, (
        "a building somebody holds is missing from the column: %s" % sorted(held - recorded)
    )
    assert availability <= recorded
    # A building outside the market timeline records a null round rather than an invented one.
    for building_id in sorted(held - availability):
        assert _row(record, building_id)["live_round"] is None


def test_the_season_clock_is_the_ships_and_not_the_round_counters():
    """THE NUMBER THE BOARD PRINTS UNDER THE CONTROLS, AND WHY IT IS NOT THE EASY ONE.

    There are two season rules in this engine and only one of them is true. `timing.json` carries
    `rounds_per_season: 3`, and `pilgrim/rules/timing.py` says in its own docstring what that is
    worth: "Legacy round-cadence season check (ship-triggered seasons are authoritative)." The
    ship walks one step a round along a 26-step path and the season ends when it reaches a
    pilgrimage site; `configs/ship.json` puts those at 4, 8, 13, 17, 21 and 0, so the seasons run
    4, 4, 5, 4, 4, 5 rounds and nothing divides evenly by three.

    WHICH MEANS THE EASY ANSWER IS WRONG AND LOOKS RIGHT. At round 2 the cadence says the season
    ends in one more round; the ship says three. A board that printed the first would be stating
    a plain falsehood in a confident gold corner, and nothing downstream could tell.

    SO THE RECORDER WALKS IT WITH THE ENGINE'S OWN TWO FUNCTIONS. advance_ship_position and
    is_pilgrimage_site are the rule; stepping one and asking the other is reading it. A closed
    form here would be a second copy of configs/ship.json, which is exactly how the cadence came
    to disagree with the ship in the first place.

    Falsify: divide a round number by rounds_per_season; hard-code the site positions; return the
    distance to the site after next; answer 1 instead of 0 when the ship is standing on one.
    """
    from pilgrim.rules.ship import is_pilgrimage_site

    mod = _recorder()
    scenario = load_scenario("scenarios/playtest/conversions_2p.json")
    eng = mod._engine()
    ship = scenario.config.ship

    # ---- EVERY POSITION ON THE PATH, against the sites read off the config rather than typed.
    sites = {p for p in range(int(ship.path_length)) if is_pilgrimage_site(p, ship)}
    assert sites, "the ship's path has no pilgrimage sites, so this proves nothing"
    for at in range(int(ship.path_length)):
        state = scenario.state.with_ship_position(at)
        got = mod._rounds_to_season_end(state, scenario.config, eng)
        want = 0 if at in sites else min(
            (s - at) % int(ship.path_length) for s in sites)
        assert got == want, (
            "from ship position %d the recorder says %d rounds and the next site is %d away"
            % (at, got, want))

    # ---- ZERO MEANS THIS ROUND, said once more on its own because it is the edge the wording
    # downstream turns on: the board prints "Season ends this round" for it.
    for at in sorted(sites):
        assert mod._rounds_to_season_end(
            scenario.state.with_ship_position(at), scenario.config, eng) == 0, (
            "standing on site %d is reported as a season still to come" % at)

    # ---- AND IT IS NOT THE CADENCE. Asked of the whole path rather than of one round, so a
    # recorder that happened to agree at the opening position cannot pass.
    per = int(scenario.config.timing.rounds_per_season)
    disagree = [at for at in range(int(ship.path_length))
                if mod._rounds_to_season_end(
                    scenario.state.with_ship_position(at), scenario.config, eng)
                != -at % per]
    assert disagree, (
        "the ship and the legacy cadence agree at every position on the path, so this test "
        "cannot tell which one the recorder is using")
