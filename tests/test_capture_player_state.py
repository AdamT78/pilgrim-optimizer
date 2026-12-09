"""What crosses the seam to the three tables, and what deliberately does not.

THE TABLES ARE A PROJECTION AND NOT A SECOND RULES ENGINE. Every number on the alms table, the
seat table and the player board exists in the engine already, so the risk guarded here is not a
missing field. It is a field the recorder answers for ITSELF, in slightly different words from
the engine, after which two places disagree about the same game and the page is the one the
player is looking at.

AND A FACT GETS EXACTLY ONE HOME, which is the other half of what these tests are for. The nine
mancala positions are the duty wheel's and four of the five committed pools are the map's; a
copy of either here would be a second place to disagree about where a player's acolytes are
standing. committed.alms_table is the one exception, because the alms table is one of these
three tables.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import pathlib

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import PlayerId
from pilgrim.model.special_activities import (
    MAX_SPECIAL_ACTIVITY_ACOLYTES,
    SPECIAL_ACTIVITY_IDS,
)
from pilgrim.model.workforce import Workforce
from pilgrim.rules.buildings import available_player_board_slots, used_player_board_slots
from pilgrim.rules.round_end import EXCESS_RESOURCE_CAP
from pilgrim.rules.scoring import score_breakdown

RECORDER = (
    pathlib.Path(__file__).resolve().parents[1]
    / "ui"
    / "board_v2"
    / "players"
    / "capture_player_state.py"
)

# A position with two active buildings, one DONATED building and one cardinal favour tile on the
# same board: four slots used of six. Chosen because a recorder that counted only the active
# buildings would say two and look reasonable.
SLOTS = "scenarios/player_board_slots_001.json"
# Every one of the six special-activity spaces occupied, so an order or a name dropped on the way
# through cannot hide behind a row of zeroes.
ALL_ACTIVITIES = "scenarios/allocation_all_special_occupied_001.json"
# Two acolytes on the alms table, a donated building, a favour tile and one activity: the only
# position where every scoring category this engine implements is non-zero at once.
SCORING = "scenarios/scoring_basic_breakdown_001.json"
# Seat ONE acting, and no first-player marker set at all. Both matter: in most scenarios seat
# zero is acting, so a recorder wired to seat zero is indistinguishable from a correct one.
OFF_SEAT = "scenarios/alms_season_end_fourth_season_game_end_001.json"
# Trade routes on both boards, and different counts, so the row cannot be a constant.
ROUTES = "scenarios/round_end_trade_route_income_after_two_guild_moves_001.json"


def _recorder():
    """Load the script by path; it is a tool, not an importable module of the package."""
    spec = importlib.util.spec_from_file_location("capture_player_state", RECORDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _capture(recorder, scenario):
    """Captured through the recorder's OWN `_engine()`, not through a wiring the test invents."""
    return recorder.capture(scenario.state, scenario.config, recorder._engine())


def _seat(record, seat):
    return next(row for row in record["seats"] if row["seat"] == seat)


def test_the_mancala_and_the_map_s_pools_do_not_cross_this_seam() -> None:
    """A FACT GETS EXACTLY ONE HOME, AND THESE ONES ARE NOT HERE.

    The nine mancala positions belong to the duty wheel: eight duties and the City, each drawing
    its seat columns from the wheel's own capture, which is what the player is looking at when
    they ask where their acolytes are. Roads, shrines, market ports and pilgrimage sites belong
    to the map, where they were committed. A copy of either in this record would be a second
    place that can go stale, and the page would have no way to tell which was right.

    THE ALMS TABLE POOL IS THE EXCEPTION AND MUST BE HERE, because the alms table is one of the
    three tables this record draws and that count is what stands on it.

    ASKED OF THE KEYS AND NOT OF THE TEXT. The first version of this searched the serialised
    record for the words, and the boost table broke it: `build_roads_deferred` is an action key
    the registry owns and contains "roads", so a correct record failed. A pool crossing this seam
    would cross as a FIELD, so fields are what this walks.

    Falsify: publish `mancala`; publish the whole `committed` pool rather than its alms entry;
    publish `workforce` wholesale and let the rest ride along.
    """
    recorder = _recorder()
    record = _capture(recorder, load_scenario(SCORING))

    def keys(node):
        if isinstance(node, dict):
            for key, value in node.items():
                yield key
                yield from keys(value)
        elif isinstance(node, list):
            for value in node:
                yield from keys(value)

    published = set(keys(record))
    for absent in ("mancala", "workforce", "committed",
                   "roads", "shrines", "market_ports", "pilgrimage_sites"):
        assert absent not in published, (
            "%r is a field of the player-board record, and it already has a home elsewhere"
            % absent)
    assert "alms_table_acolytes" in published, (
        "the alms table's own pool did not cross, and the table cannot be drawn without it")


def test_the_points_column_is_the_scoring_rule_and_not_the_inert_field() -> None:
    """PlayerState.victory_points IS A FIELD NO RULE INCREMENTS.

    It is carried, it validates, and nothing in pilgrim/rules ever adds to it. A seat table that
    printed it would print zero for every player all game and look like a working scoreboard.
    score_breakdown is the arithmetic that exists -- acolytes, piety, the alms table, donated
    buildings, and resources over three -- and it names what it has left out, which a total has
    to travel with or it reads as a score when it is a subtotal.

    THE FIELD IS SET TO A LIE HERE ON PURPOSE. If the recorder is reading it, these numbers come
    back as 99 and the engine's own breakdown is nowhere.

    Falsify: publish victory_points as the total; publish the total without the deferred list.
    """
    recorder = _recorder()
    scenario = load_scenario(SCORING)
    seat_zero = PlayerId(0)
    lying = scenario.state.with_player_state(
        seat_zero,
        dataclasses.replace(scenario.state.player_state(seat_zero), victory_points=99),
    )
    record = recorder.capture(lying, scenario.config, recorder._engine())

    wanted = score_breakdown(lying, seat_zero, scenario.config)
    got = _seat(record, 0)["score"]
    assert got["implemented_total"] == wanted.implemented_total != 99, (
        "the points column is %r and the engine's breakdown totals %r"
        % (got["implemented_total"], wanted.implemented_total))
    assert (got["acolytes"], got["piety"], got["alms_table"], got["donated_buildings"],
            got["resources"]) == (
        wanted.acolytes_vp, wanted.piety_vp, wanted.alms_vp,
        wanted.donated_buildings_vp, wanted.resources_vp)
    # AND THE CATEGORIES THAT ARE NOT IN IT YET, in the engine's own words.
    assert record["deferred_scoring_categories"] == list(wanted.deferred_categories), (
        "the record defers %s and the engine defers %s"
        % (record["deferred_scoring_categories"], list(wanted.deferred_categories)))
    assert record["deferred_scoring_categories"], (
        "the deferred list is empty, which would mean this total is the whole score")
    assert "victory_points" not in json.dumps(record), (
        "the inert field crossed the seam and something downstream may yet believe it")


def test_the_slot_count_is_the_engine_s_and_a_donated_building_keeps_its_slot() -> None:
    """SIX SLOTS HOLD BUILDINGS AND CARDINAL FAVOURS ALIKE, AND DONATING DOES NOT FREE ONE.

    This position has two active buildings, one donated building and one favour tile on the same
    board. A recorder that counted the active buildings says two, a page that subtracted the
    donated one says three, and the engine says four. The page cannot be allowed to do this
    arithmetic: offering a seventh slot is offering a move the engine refuses.

    Falsify: count only the active buildings; drop the favour tiles; subtract the donated ones;
    publish the limit and let the page do the subtraction.
    """
    recorder = _recorder()
    scenario = load_scenario(SLOTS)
    record = _capture(recorder, scenario)

    state = scenario.state
    for seat in range(state.player_count):
        player_state = state.player_state(PlayerId(seat))
        row = _seat(record, seat)
        assert row["slots"]["used"] == used_player_board_slots(player_state), (
            "seat %d: the record says %d slots used and the engine says %d"
            % (seat, row["slots"]["used"], used_player_board_slots(player_state)))
        assert row["slots"]["free"] == available_player_board_slots(
            player_state, scenario.config)

    # ---- AND THE SAMPLE REALLY DOES SEPARATE THE WRONG ANSWERS, which is why it was chosen.
    loaded = _seat(record, 0)["slots"]
    assert loaded["donated"] and loaded["cardinal_favor_tiles"], (
        "this scenario no longer has a donated building and a favour tile, so counting only the "
        "active buildings would pass: %s" % loaded)
    assert loaded["used"] > len(loaded["active"]), (
        "the slot count has collapsed to the active buildings: %s" % loaded)
    assert loaded["used"] + loaded["free"] == record["limits"]["slots"]


def test_the_six_activities_arrive_in_the_board_s_order_and_not_sorted() -> None:
    """THE SIX SPACES SIT IN A ROW IN THE ENGINE'S ORDER, AND SORTING THEM REORDERS THE BOARD.

    SPECIAL_ACTIVITY_IDS runs fields, road engineer, stone mason, alms house, engraver, vestry.
    Sorted alphabetically that is alms house, engraver, fields, road engineer, stone mason,
    vestry -- a different row, drawn without an error, with every name under the wrong box.

    AND TWO ACOLYTES IS A RULE. MAX_SPECIAL_ACTIVITY_ACOLYTES is 2, so a space is drawn with
    room for exactly two figures rather than for however many a layout guessed at.

    Falsify: sort the ids; publish them as a set; publish the counts without the order; type the
    ceiling as a constant on the page.
    """
    recorder = _recorder()
    record = _capture(recorder, load_scenario(ALL_ACTIVITIES))

    assert record["special_activity_ids"] == list(SPECIAL_ACTIVITY_IDS), (
        "the row arrived as %s and the board draws it as %s"
        % (record["special_activity_ids"], list(SPECIAL_ACTIVITY_IDS)))
    assert record["special_activity_ids"] != sorted(SPECIAL_ACTIVITY_IDS), (
        "the engine's order is now the alphabetical one, so this test can no longer tell a "
        "sorted record from a correct one")
    assert record["limits"]["special_activity_acolytes"]["max"] == MAX_SPECIAL_ACTIVITY_ACOLYTES

    occupied = _seat(record, 0)["special_activities"]
    assert list(occupied) == list(SPECIAL_ACTIVITY_IDS), (
        "the counts arrived in another order than the row they are drawn in: %s" % list(occupied))
    assert all(count > 0 for count in occupied.values()), (
        "this scenario no longer occupies every space, so a dropped name could hide behind a "
        "zero: %s" % occupied)
    assert all(count <= MAX_SPECIAL_ACTIVITY_ACOLYTES for count in occupied.values())


def test_the_abbey_has_no_ceiling_and_the_record_says_so() -> None:
    """THE ABBEY BOX CANNOT BE DRAWN TO A FIXED FIVE, AND THIS IS WHY.

    Workforce refuses a negative abbey and nothing else. There is no rule that caps it, so a box
    sized for five is a layout's guess wearing a rule's clothes -- and buildings that add
    acolytes will walk straight past it. The record publishes `null` so the page is TOLD there is
    no ceiling and reaches for the overflow chip the duty wheel already uses, instead of
    inheriting a five from whoever drew it first.

    THE NULL IS MEASURED AND NOT ASSERTED. An abbey far past any plausible box is built here, and
    the engine accepts it.

    Falsify: publish a number for the abbey; publish zero, which a page would read as a ceiling
    of none; cap the village, which nothing adds to either.
    """
    recorder = _recorder()
    scenario = load_scenario(SCORING)
    record = _capture(recorder, scenario)

    assert record["limits"]["abbey"] is None, (
        "the record names an abbey ceiling of %r, and no rule anywhere sets one"
        % record["limits"]["abbey"])
    assert "abbey" in record["limits"], (
        "the abbey is absent rather than null, and absent reads as an oversight")

    # ---- AND THE ENGINE REALLY DOES ACCEPT ONE THAT LARGE.
    crowded = Workforce(mancala=scenario.state.player_state(PlayerId(0)).workforce.mancala,
                        abbey=97, village=3)
    assert crowded.abbey == 97, "the engine now caps the abbey, and the null above is stale"


def test_the_capped_resources_are_probed_and_silver_is_not_among_them() -> None:
    """WHEAT AND STONE ARE LOST ABOVE SIX AT ROUND END AND SILVER IS NOT.

    The player board writes the ceiling beside the number, so the difference between the three
    resources is a rule the page states rather than a layout choice. round_end.py applies it in a
    function with no set to read -- it tests stone and wheat by name -- so the recorder puts a
    purse over the cap to that function and publishes whichever resources come back changed. A
    cap added to silver later then travels on its own.

    NULL MEANS UNCAPPED AND NOT UNKNOWN, which is the infinity sign beside silver.

    Falsify: list the capped resources by name; publish the cap for all three; publish zero for
    silver; publish the cap as a single number with no resource attached.
    """
    recorder = _recorder()
    record = _capture(recorder, load_scenario(SCORING))
    caps = record["limits"]["resources"]

    assert caps == {"wheat": EXCESS_RESOURCE_CAP, "stone": EXCESS_RESOURCE_CAP, "silver": None}, (
        "the published caps are %s and round_end.py caps stone and wheat at %d"
        % (caps, EXCESS_RESOURCE_CAP))
    assert set(caps) == {"wheat", "stone", "silver"}, (
        "a resource is missing from the caps, and a missing key is not a stated uncapped: %s"
        % sorted(caps))


def test_a_purse_over_the_cap_is_recorded_as_it_stands() -> None:
    """THE CAP IS A ROUND-END RULE AND NOT A CEILING ON WHAT MAY BE HELD MID-ROUND.

    conversions_2p holds nine wheat and nine stone at round 2, which is legal and which the board
    must draw as nine beside "(<=6)" -- not clamp to six, and not mark as an error. The rule is
    applied by the round end, and a board that applied it early would be showing the player
    resources they still have as already lost.

    Falsify: clamp the recorded purse to the cap; drop a resource above it; swap the pair.
    """
    recorder = _recorder()
    scenario = load_scenario("scenarios/playtest/conversions_2p.json")
    record = _capture(recorder, scenario)

    held = scenario.state.player_state(PlayerId(0)).resources
    assert _seat(record, 0)["resources"] == {
        "wheat": held.wheat, "stone": held.stone, "silver": held.silver}, (
        "the recorded purse is %s and the seat holds %s -- the cap is applied by the round end, "
        "not by the board" % (_seat(record, 0)["resources"], held))
    assert held.wheat > EXCESS_RESOURCE_CAP and held.stone > EXCESS_RESOURCE_CAP, (
        "this position no longer holds more than the cap, so a clamping recorder would pass "
        "this test: %s" % (held,))


def test_the_acting_seat_and_the_marker_land_on_the_seats_that_hold_them() -> None:
    """EVERY SEAT IS DRAWN AND ONLY ONE OF THEM IS PLAYING.

    The column shows one expanded board -- the acting seat's -- beside a row of the others, so
    which seat is acting decides which board is drawn large. In most scenarios seat zero is the
    one acting, which is exactly why this position has seat ONE acting: a recorder wired to seat
    zero passes everywhere else.

    AND THE FIRST-PLAYER MARKER RIDES THE SEAT, not the table's header, because it moves between
    seasons and a header would have to name a seat anyway. Here it is set on nobody, which is a
    real state and the one a page is most likely to draw as seat zero.

    Falsify: flag seat zero as acting; flag every seat; publish the marker as a header; publish
    seat zero as the marker's holder when there is none.
    """
    recorder = _recorder()
    scenario = load_scenario(OFF_SEAT)
    record = _capture(recorder, scenario)

    acting = int(scenario.state.active_player)
    assert acting != 0, (
        "this position no longer has an off-seat actor, so a recorder wired to seat zero would "
        "pass: acting seat %d" % acting)
    assert record["acting_seat"] == acting
    assert [row["seat"] for row in record["seats"]] == list(range(scenario.state.player_count)), (
        "the seats are not every seat in seat order: %s"
        % [row["seat"] for row in record["seats"]])
    flagged = [row["seat"] for row in record["seats"] if row["acting"]]
    assert flagged == [acting], (
        "seat %d is acting and the record flags %s" % (acting, flagged))

    assert scenario.state.first_player_marker is None, (
        "this position has acquired a first-player marker, so the null below is no longer tested")
    assert record["first_player_seat"] is None, (
        "nobody holds the marker and the record names seat %r -- which is what `or 0` does to a "
        "seat id of zero as well" % record["first_player_seat"])
    assert not any(row["first_player"] for row in record["seats"]), (
        "seat %s is flagged as first player in a position where nobody is"
        % [row["seat"] for row in record["seats"] if row["first_player"]])


def test_the_alms_spaces_are_shared_and_counted_per_seat() -> None:
    """FOUR SPACES, ONE PER SEASON, AND THE ENGINE STORES WHO HOLDS EACH.

    This is the question the drawing kept asking in another form -- four spaces each, or four
    shared. They are shared: the table has one space per season, an acolyte is moved there from
    the season's winner's abbey, and `committed.alms_table` is how many of them a seat holds. So
    the four counts across the seats cannot sum above the number of spaces, and the number of
    spaces is the last index of the scoring table rather than a four typed anywhere.

    AND THE SCORING IS INDEXED BY THAT COUNT: 0, 5, 11, 18, 26. Taking the largest VALUE instead
    of the last INDEX reads 26 spaces, which is what the first version of the recorder published.

    Falsify: publish a shared list and let the page work out whose; multiply the spaces by the
    seat count; read the space count off the scoring values; drop the thresholds at 2, 4 and 6.
    """
    recorder = _recorder()
    scenario = load_scenario(SCORING)
    record = _capture(recorder, scenario)

    spaces = record["limits"]["alms_spaces"]
    scoring = record["alms_table_scoring"]
    assert spaces == len(scoring) - 1, (
        "the space count (%r) is not the last index of the scoring table (%s)" % (spaces, scoring))
    assert spaces < max(scoring), (
        "the space count has been read off the scoring VALUES, which are victory points: %r "
        "against %s" % (spaces, scoring))

    held = [row["alms_table_acolytes"] for row in record["seats"]]
    assert sum(held) <= spaces, (
        "the seats hold %d acolytes between them on a table with %d spaces" % (sum(held), spaces))
    assert any(held), (
        "no seat holds an alms space in this position, so a recorder publishing zeroes would "
        "pass: %s" % held)
    for seat in range(scenario.state.player_count):
        assert _seat(record, seat)["alms_table_acolytes"] == (
            scenario.state.player_state(PlayerId(seat)).workforce.committed.alms_table)

    # ---- AND THE SPACE ABOVE THE TRACK, which the table draws as its top row. It is one row
    # above the last, holds one disc, and settles the season; a page handed only max_position
    # would draw a track with no "1st" on it at all.
    assert record["limits"]["alms_first_place"] == scenario.config.alms.first_place_position
    assert record["limits"]["alms_first_place"] == record["limits"]["alms_position"] + 1, (
        "the space is published at row %r and the track ends at %r"
        % (record["limits"]["alms_first_place"], record["limits"]["alms_position"]))

    # ---- AND THE THREE MARKED ROWS ON THE TRACK, which are the arrows at 2, 4 and 6.
    assert record["alms_thresholds"] == {
        str(row): reward for row, reward in scenario.config.alms.threshold_rewards}
    assert record["limits"]["alms_position"] == scenario.config.alms.max_position


def test_the_trade_route_row_is_each_seat_s_own_count() -> None:
    """TWO SEATS WITH DIFFERENT ROUTE COUNTS, SO THE ROW CANNOT BE A CONSTANT.

    Trade routes lost their frame and their "2 free" label in the drawing and became a number
    beside an icon, which makes a wrong number harder to notice rather than easier.

    Falsify: publish seat zero's count for every seat; publish the total across seats.
    """
    recorder = _recorder()
    scenario = load_scenario(ROUTES)
    record = _capture(recorder, scenario)

    counts = [row["trade_routes"] for row in record["seats"]]
    wanted = [int(scenario.state.player_state(PlayerId(seat)).trade_routes_count)
              for seat in range(scenario.state.player_count)]
    assert counts == wanted, "the recorded routes are %s and the seats hold %s" % (counts, wanted)
    assert len(set(wanted)) > 1, (
        "both seats now hold the same number of routes, so a recorder publishing one of them "
        "for all would pass: %s" % wanted)


def test_a_space_holds_one_acolyte_and_two_only_under_a_chapter_house() -> None:
    """TWO NUMBERS, NOT ONE, AND THEY WERE PUBLISHED HERE AS ONE.

    MAX_SPECIAL_ACTIVITY_ACOLYTES is 2 and reads like the capacity of a space. It is not:
    special_activity_capacity returns 1, and 2 only while a Chapter House is active. A box sized
    for two is right -- a second acolyte can arrive -- but a page told "2" and nothing else would
    draw two ordinary slots and offer a placement the engine refuses.

    AND WHETHER A CHAPTER HOUSE IS ACTIVE IS NOT A STATE TO READ. The engine decides it inside a
    turn from the source of the action being taken and keeps nothing afterwards, which is the
    same reason the hire windows have to travel as lists rather than as a flag. So both
    capacities travel and the page says "two with Chapter House".

    Falsify: publish the max as the capacity; publish the base as the box size; type either
    number rather than asking special_activity_capacity for it.
    """
    from pilgrim.rules.special_activities import special_activity_capacity

    recorder = _recorder()
    record = _capture(recorder, load_scenario(ALL_ACTIVITIES))
    capacity = record["limits"]["special_activity_acolytes"]

    assert capacity["base"] == special_activity_capacity(chapter_house_active=False), (
        "a space ordinarily holds %d acolytes and the record says %r"
        % (special_activity_capacity(chapter_house_active=False), capacity["base"]))
    assert capacity["with_chapter_house"] == special_activity_capacity(
        chapter_house_active=True), (
        "with a Chapter House a space holds %d and the record says %r"
        % (special_activity_capacity(chapter_house_active=True),
           capacity["with_chapter_house"]))
    assert capacity["max"] == MAX_SPECIAL_ACTIVITY_ACOLYTES, (
        "the box is sized for %r and the model accepts %d"
        % (capacity["max"], MAX_SPECIAL_ACTIVITY_ACOLYTES))
    assert capacity["base"] < capacity["with_chapter_house"], (
        "the two capacities are the same number (%s), so publishing one of them would no longer "
        "lose anything -- and this guard would no longer prove it does" % capacity)
    assert capacity["with_chapter_house"] <= capacity["max"], (
        "a Chapter House allows more acolytes than the model will accept: %s" % capacity)


def test_the_boost_each_space_gives_is_the_engine_s_registry_and_not_a_pairing_here() -> None:
    """THE THREAD FROM A PLAYER BOARD TO THE DUTY WHEEL, AND WHY IT IS NOT TYPED.

    Five of the six spaces strengthen a duty action and one does not yet, which is a fact nobody
    should have to keep in their head while drawing either board. duty_enhancements.py already
    carries it: one record per boost, with the duty, the action key, an `effect` string written
    out, and a `status`. The record publishes those records. Pairing the spaces to duty actions
    in the recorder instead would be a second copy of a mapping that is going to grow -- the
    registry already holds BUILDING boosts beside these, which is where Mill will land.

    AND THE REGISTRY IS METADATA, SO IT IS CHECKED AGAINST THE HOOKS THAT ACT. Its own docstring
    says the rules hooks remain the source of truth, which makes "the metadata agrees with the
    hooks" a claim worth holding rather than assuming: an acolyte is placed on each space in turn
    and the live hook for its action is asked what it now gives.

    A FINDING THIS TURNED UP, SINCE FIXED: Road Engineer's registry record named action_key
    `build_roads_deferred` while road_engineer_duty_value_bonus_hook answered only to
    `build_roads` -- a literal written in the hook and again at its one call site, which sits
    inside the branch for BUILD_ROADS_DEFERRED. The bonus was paid, because the two literals
    agreed with each other; what they disagreed with was the resolution around them and the
    record describing them. All three name the resolution's own value now, and
    test_the_registry_and_the_hook_name_the_same_key holds them together. Both of Road
    Engineer's records remain implemented_scaffolded, so the board still draws the space and
    says nothing about its effect, which is why the comparison below is asserted as the
    scaffolded state it is rather than papered over.

    Falsify: pair the spaces to actions in the recorder; publish only the first boost per space;
    drop the status, which is the difference between a band drawn and a band withheld; let a
    space claim a boost the hook does not give.
    """
    from pilgrim.rules.duty_enhancements import enhancements_by_source
    from pilgrim.rules.special_activities import (
        alms_house_duty_value_bonus_capacity,
        clerical_devotion_bonus,
        clerical_silversmith_bonus,
        produce_stone_mason_bonus,
        produce_wheat_fields_bonus,
    )

    # The live hook for each action key the registry calls implemented. Named here because this
    # is the test that checks the registry against them; the recorder names none of them.
    HOOKS = {
        "produce_wheat": produce_wheat_fields_bonus,
        "produce_stone": produce_stone_mason_bonus,
        "clerical_devotion": clerical_devotion_bonus,
        "clerical_silversmith": clerical_silversmith_bonus,
        "give_alms_paid": alms_house_duty_value_bonus_capacity,
    }

    recorder = _recorder()
    scenario = load_scenario(SCORING)
    record = _capture(recorder, scenario)
    published = record["special_activity_boosts"]

    assert sorted(published) == sorted(SPECIAL_ACTIVITY_IDS), (
        "the boost table does not cover the six spaces: %s" % sorted(published))

    empty = dataclasses.replace(
        scenario.state.player_state(PlayerId(0)),
        special_activities=dataclasses.replace(
            scenario.state.player_state(PlayerId(0)).special_activities,
            **{activity_id: 0 for activity_id in SPECIAL_ACTIVITY_IDS},
        ),
    )

    live = 0
    scaffolded = 0
    for activity_id in SPECIAL_ACTIVITY_IDS:
        wanted = [entry for entry in enhancements_by_source(activity_id)
                  if entry.source_type == "special_activity"]
        assert published[activity_id] == [
            {"duty": entry.duty, "action_key": entry.action_key,
             "effect": entry.effect, "status": entry.status}
            for entry in wanted], (
            "%s's published boosts are not the registry's: %s against %s"
            % (activity_id, published[activity_id], wanted))

        for entry in wanted:
            if entry.status != "implemented":
                scaffolded += 1
                continue
            live += 1
            hook = HOOKS.get(entry.action_key)
            assert hook is not None, (
                "the registry calls %s -> %s implemented and this test knows no hook for it, so "
                "the metadata is no longer being checked against anything"
                % (activity_id, entry.action_key))
            # ---- THE SPACE EMPTY, THEN HOLDING ONE, ASKED OF THE HOOK THAT ACTS.
            assert hook(empty) == 0, (
                "%s gives %d from an empty board" % (entry.action_key, hook(empty)))
            occupied = dataclasses.replace(
                empty,
                special_activities=empty.special_activities.with_count(activity_id, 1),
            )
            assert hook(occupied) == 1, (
                "the registry says %s on %s gives %r, and the hook gives %d for one acolyte"
                % (activity_id, entry.action_key, entry.effect, hook(occupied)))

    assert (live, scaffolded) == (5, 2), (
        "five spaces boost a live action and Road Engineer carries two scaffolded records; this "
        "now reads %d live and %d scaffolded" % (live, scaffolded))
    assert all(entry["status"] == "implemented_scaffolded"
               for entry in published["road_engineer"]), (
        "Road Engineer's boosts are no longer scaffolded, so the board may now draw them: %s"
        % published["road_engineer"])


def test_the_wording_file_names_the_engine_s_six_spaces_in_the_engine_s_order() -> None:
    """THE JOIN BETWEEN THE WORDING AND THE ENGINE, ASKED WHERE THE ENGINE CAN BE IMPORTED.

    ui/board_v2/duty_text.json holds the name of each Special Activity space. The ids it keys
    them by are the engine's, and the ORDER is the row they are drawn in -- so a space renamed
    in the engine leaves a name in this file pointing at nothing, and a block sorted
    alphabetically draws every name under the wrong box without erroring.

    THIS LIVES HERE AND NOT IN tests/layout_lab/test_duty_text.py FOR THE REASON THAT FILE'S
    LANE EXISTS. The lab lane runs under whatever Python the laptop has and must not import the
    engine, which needs 3.12. It checks what the file can be held to on its own -- the wording,
    and that the block is not in alphabetical order. The comparison against SPECIAL_ACTIVITY_IDS
    needs the engine, so it is asked from the engine's lane.

    Falsify: key the block by display names; drop a space; sort it; let the engine rename a space
    without the wording following.
    """
    text = json.loads(
        (pathlib.Path(__file__).resolve().parents[1] / "ui" / "board_v2" / "duty_text.json")
        .read_text(encoding="utf-8")
    )
    assert list(text["activities"]) == list(SPECIAL_ACTIVITY_IDS), (
        "the wording names %s and the engine's row is %s"
        % (list(text["activities"]), list(SPECIAL_ACTIVITY_IDS)))


def test_hiring_takes_no_slot_and_constructing_takes_one() -> None:
    """WHAT THE PIPS ON THE PLAYER BOARD COUNT, ASKED OF THE ENGINE.

    Three things sit in a player board's six slots: a building this seat CONSTRUCTED, a building
    it constructed and then DONATED -- which keeps the slot it took -- and a cardinal favour
    tile. A hired building is none of them: hiring is the use of a building for a turn, tracked
    in BuildingHireTurnContext, which carries a tuple of ids and no player state at all. So a
    board that counted hires against the limit would refuse a construction the engine allows.

    THIS LIVES WITH THE RECORDER because the recorder publishes the counts the pips are drawn
    from, and because the claim is the engine's rather than the page's.

    Falsify: give the hire context a slot field; let construct_building through on a full board;
    free a donated building's slot, which is the one of the three that looks like it should.
    """
    from dataclasses import fields

    from pilgrim.model.buildings import PlayerBoardSlots
    from pilgrim.rules.buildings import (
        BuildingHireTurnContext,
        construct_building_from_market,
        record_hired_building_this_turn,
    )

    # ---- A HIRE IS NOT A SLOT, AND THE TYPE SAYS SO. It has nowhere to put one.
    named = {f.name for f in fields(BuildingHireTurnContext)}
    assert named == {"hired_buildings"}, (
        "the hire context carries %s, so a hire may now reach a player board" % sorted(named))
    after = record_hired_building_this_turn(BuildingHireTurnContext(), building_key="library")
    assert after.hired_buildings == ("library",)

    # ---- AND A CONSTRUCTION IS, WHICH A FULL BOARD REFUSES.
    scenario = load_scenario(SLOTS)
    seat = PlayerId(0)
    player_state = scenario.state.player_state(seat)
    limit = scenario.config.buildings.player_board.building_and_cardinal_slot_limit
    full = dataclasses.replace(
        player_state,
        player_board_slots=PlayerBoardSlots(
            active_buildings=player_state.player_board_slots.active_buildings,
            donated_buildings=player_state.player_board_slots.donated_buildings,
            cardinal_favor_tiles=limit - len(player_state.player_board_slots.active_buildings)
            - len(player_state.player_board_slots.donated_buildings),
        ),
    )
    assert used_player_board_slots(full) == limit, "the board under test is not full"
    with pytest.raises(ValueError, match="slot"):
        construct_building_from_market(
            full,
            building_id="library",
            building_market=("library",),
            config=scenario.config,
        )

    # ---- AND A DONATED BUILDING IS STILL HOLDING ONE, which is why the pips are three fills.
    donated_only = dataclasses.replace(
        player_state,
        player_board_slots=PlayerBoardSlots(
            active_buildings=(),
            donated_buildings=player_state.player_board_slots.donated_buildings,
            cardinal_favor_tiles=0,
        ),
    )
    assert used_player_board_slots(donated_only) == len(
        player_state.player_board_slots.donated_buildings) > 0, (
        "a donated building no longer holds its slot, and the red pip beside it is a lie")
