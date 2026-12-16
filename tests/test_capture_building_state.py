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

import dataclasses
import importlib.util
import pathlib

from pilgrim.io.board import buildings as buildings_payload
from pilgrim.io.board import capture_buildings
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
    """Captured through the projection itself, which is no longer inside the recorder.

    IT MOVED TO pilgrim/io/board/buildings.py so a served game could ask for the same payload
    without writing a file first; the script is one caller of it now. The argument is kept so the
    tests below read unchanged -- and because `_recorder()` still has a job: the guards further
    down are about the command line, which did not move.

    AN EARLIER VERSION OF THIS HELPER BUILT THE ENGINE FACADE ITSELF, which meant every assertion
    below held even when the recorder was being handed the bare position lookup. The facade is
    built once inside the projection now, so there is nothing left here to get wrong.
    """
    return capture_buildings(state, config)


def _row(record, building_id):
    return next(row for row in record["buildings"] if row["id"] == building_id)


def test_the_recorder_is_wired_to_the_turn_aware_lookup() -> None:
    """NAMED, BECAUSE EVERY OTHER TEST HERE WOULD PASS WITH THE WRONG ONE WIRED IN -- the two
    lookups agree on an untouched turn, and most positions are untouched turns.

    Falsify: wire `building_ability_source`; wire anything else of the same shape.
    """
    assert buildings_payload._ENGINE.source is building_ability_in_turn, (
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


def test_the_season_clock_is_the_drawn_pilgrimage_rounds():
    """THE NUMBER THE BOARD PRINTS UNDER THE CONTROLS, AND THE TWO WRONG ANSWERS IT CAN BE.

    THIS REPLACES A GUARD THAT PINNED ONE OF THE WRONG ANSWERS, and the name was half of the
    problem: it was called "the season clock is the ship's and not the round counter's" and it
    proved exactly that, position by position along a path the engine does not end seasons on.
    Three mechanisms here claim to end a season:

      * configs/timing.json's `rounds_per_season: 3`. pilgrim/rules/timing.py calls its own check
        "Legacy round-cadence season check (ship-triggered seasons are authoritative)".
      * configs/ship.json's pilgrimage site positions -- 4, 8, 13, 17, 21 and 0 on a 26-step
        path. transition.py used to end the game on a full loop of that path.
      * state.pilgrimage_rounds: four rounds rolled at setup. transition.py's step 4 resolves the
        season end when timing.round_number reaches one of them. Four drawn rounds, four
        seasons, four spaces on the alms table.

    ONLY THE THIRD IS THE RULE, and the engine asks it of the round it is moving INTO:
    `completed_round_number + 1`. So a season resolves as the round BEFORE a drawn one
    finishes, and a drawn round is where the NEXT season begins.

    THIS USED TO ANSWER WITH THE DRAWN ROUND ITSELF, one too many everywhere and plain
    nonsense at round 1. `pilgrimage_rounds_from_rolls` normalises the four rolls against
    the NW one, so site 1 lands on round 1 whatever was rolled -- it is where the ship
    STARTS -- and the engine can never fire it, because the round being entered is never
    the first. The board announced "Season ends this round" over a game nobody had played
    a turn of. Four sites, four seasons: the first marks the opening and the other three
    close one each, with the fourth ending the game.

    SO THE DISAGREEMENT IS ASSERTED AND NOT ASSUMED. On conversions_2p, with a draw of 1,
    5, 13, 21 and the ship a round behind, the two clocks now agree at NO round of the
    game -- which is asserted below rather than stated here, and is a stronger separation
    than the pair of rounds this used to name. A test taken at the recording's own round
    proves nothing about which clock produced the number.

    Falsify: walk a path of sites; divide by rounds_per_season; count to the site after
    next; answer 0 on a drawn round rather than on the round before it; end a season at
    site 1; count on past the last drawn round; answer 0 rather than nothing when no
    rounds were drawn at all.
    """
    from dataclasses import replace

    # THE CLOCK IS ASKED OF THE PROJECTION, which is where it lives now -- the script that
    # writes the file to disk never had an opinion about it.
    mod = buildings_payload
    eng = buildings_payload._ENGINE
    scenario = load_scenario("scenarios/playtest/conversions_2p.json")
    drawn = tuple(int(number) for number in scenario.state.pilgrimage_rounds)
    assert len(drawn) == 4, (
        "this scenario does not carry four drawn rounds, so it cannot exercise the clock: %s"
        % (drawn,))

    def at_round(number):
        return scenario.state.with_timing(
            replace(scenario.state.timing, round_number=number))

    # ---- EVERY ROUND THERE IS, against the draw read off the scenario rather than typed, and
    # three rounds past the last of them to catch a clock that wraps instead of stopping.
    for number in range(1, max(drawn) + 4):
        got = mod._rounds_to_season_end(at_round(number), eng)
        # THE NEXT DRAWN ROUND STRICTLY AFTER THIS ONE, LESS ONE. A drawn round opens a
        # season; the one before it is the last of the season running now.
        ahead = [number_drawn - number - 1 for number_drawn in drawn if number_drawn > number]
        want = min(ahead) if ahead else None
        assert got == want, (
            "at round %d the recorder says %r and the season has %r rounds left (draw %s)"
            % (number, got, want, (drawn,)))

    # ---- ZERO MEANS THIS ROUND, said again on its own because it is the edge the wording
    # downstream turns on: the board prints "Season ends this round" for it. It falls on the
    # round BEFORE a drawn one, which is the last round the season running now contains.
    for number in drawn:
        if number - 1 < 1:
            continue
        assert mod._rounds_to_season_end(at_round(number - 1), eng) == 0, (
            "round %d is the last of its season and is reported as a season still to come"
            % (number - 1))
    # ---- AND SITE 1 ENDS NOTHING. It is where the ship starts, it is round 1 for every
    # roll there is, and the engine cannot fire it -- so round 1 is an ordinary round with
    # a whole season ahead of it.
    assert 1 in drawn, (
        "this scenario does not draw site 1 on round 1, so it cannot show that the opening "
        "site ends nothing: %s" % (drawn,))
    first = mod._rounds_to_season_end(at_round(1), eng)
    assert first not in (0, None) and first == min(d for d in drawn if d > 1) - 2, (
        "round 1 is reported as settling a season, over a game nobody has played a turn "
        "of: %r" % first)

    # ---- AND NOTHING AT ALL WHEN NOTHING WAS DRAWN. scenarios/playtest/pulpit_2p.json carries
    # no pilgrimage rounds, and the page's own guard already says a null prints no footnote. The
    # wrong answer here is a confident countdown to a season that cannot arrive.
    bare = load_scenario("scenarios/playtest/pulpit_2p.json")
    assert not bare.state.pilgrimage_rounds, (
        "pulpit_2p has acquired drawn rounds, so it no longer exercises the empty draw")
    assert mod._rounds_to_season_end(bare.state, eng) is None, (
        "a scenario with no drawn rounds is given a countdown anyway")

    # ---- AND IT IS NOT A WALK OF THE SHIP'S PATH, FOR EVERY ALIGNMENT OF THE SHIP AT ONCE.
    # The path is closed, so walking it answers a number from every position on it and never runs
    # out; the draw stops because the game does. One round past the last drawn round therefore
    # separates the two clocks whatever position a round maps onto -- no assumption about the
    # alignment, which is the one thing a path-walking test cannot help assuming.
    #
    # THE SIX POSITIONS ARE WRITTEN DOWN HERE BECAUSE THE CONFIG NO LONGER CARRIES THEM. They were
    # `configs/ship.json`'s own idea of where the pilgrimage sites are -- six of them, against the
    # four a dealt game has -- and they are gone from the config as a second home for a fact the
    # deal owns. The walk they produce is still the wrong answer to this question, so it is still
    # worth asserting that nothing gives it.
    ship = scenario.config.ship
    sites = {4, 8, 13, 17, 21, 0}

    def ship_says(at):
        return 0 if at in sites else min((s - at) % int(ship.path_length) for s in sites)

    assert mod._rounds_to_season_end(at_round(max(drawn) + 1), eng) is None, (
        "the clock counts on past the last drawn round, which is the end of the game")
    assert all(isinstance(ship_says(at), int) for at in range(int(ship.path_length))), (
        "the ship's walk has a position it cannot answer from, so the two clocks are not "
        "separated by the draw running out after all")

    # ---- AND CONCRETELY, UNDER THE ALIGNMENT THE COMMITTED RECORDING ACTUALLY HAS. It is taken
    # at round 2 with the ship on 1, so on this path a round sits at position round - 1.
    assert int(scenario.state.ship_position) == int(scenario.state.timing.round_number) - 1, (
        "the scenario no longer has the ship one behind the round, so the walk below has no "
        "alignment to compare against")
    # THE TWO CLOCKS NOW PART AT EVERY ROUND OF THIS GAME, which is a stronger separation
    # than the pair of rounds this used to name -- and it fell out of the correction rather
    # than being arranged: the draw stopped answering with the drawn round and the ship
    # never did anything else.
    together = [number for number in range(1, max(drawn) + 1)
                if mod._rounds_to_season_end(at_round(number), eng) == ship_says(number - 1)]
    assert together == [], (
        "the drawn rounds and the ship's configured sites agree at rounds %s, so a reader "
        "of those rounds cannot tell which clock produced the number" % together)

    # ---- NOR THE CADENCE, which is the answer the replaced guard existed to rule out and is
    # still a wrong answer.
    per = int(scenario.config.timing.rounds_per_season)
    assert [number for number in range(1, max(drawn) + 1)
            if mod._rounds_to_season_end(at_round(number), eng) != -number % per], (
        "the drawn rounds and rounds_per_season agree at every round, so this test cannot tell "
        "those two apart")


def test_the_capture_carries_the_draw_and_whether_this_round_settles_a_season() -> None:
    """THE ANSWER TRAVELS WITH ITS WORKING, because without the working the wrong answer was
    unfalsifiable. For as long as this recorder walked configs/ship.json it published a countdown
    and nothing a reader could check it against, and the number it published was right at the
    round the recording happens to be taken at. The draw now travels beside the countdown, so
    anyone looking at the file can do the subtraction themselves.

    AND WHETHER THIS ROUND IS ITSELF A SEASON END, numbered as the engine numbers the sites --
    1 to 4, numbered around the map from the NW site the ship starts on. That index is what the
    alms table will draw its filled space from, so it has to be the engine's numbering rather than
    a count the page keeps for itself.

    Falsify: publish the countdown without the draw; publish the ship's configured sites as the
    draw; number the sites from zero; report an index on every round rather than only on a drawn
    one; report an index when nothing was drawn.
    """
    recorder = _recorder()
    scenario = load_scenario("scenarios/playtest/conversions_2p.json")
    drawn = [int(number) for number in scenario.state.pilgrimage_rounds]
    assert len(drawn) == 4, "this scenario no longer carries four drawn rounds: %s" % (drawn,)

    record = _capture(recorder, scenario.state, scenario.config)
    assert record["pilgrimage_rounds"] == drawn, (
        "the published draw is not the state's: %s against %s"
        % (record["pilgrimage_rounds"], drawn))
    # THE RECORDING'S OWN ROUND IS NOT A DRAWN ONE, which is the ordinary case and the one a
    # page that always draws a settled season would get wrong.
    assert int(scenario.state.timing.round_number) not in drawn
    assert record["season_site_index"] is None, (
        "an ordinary round is reported as settling a season: %r" % record["season_site_index"])

    # ---- AND ON EACH DRAWN ROUND, THE SITE'S OWN NUMBER, ONE TO FOUR.
    for ordinal, number in enumerate(drawn, start=1):
        settled = _capture(
            recorder,
            scenario.state.with_timing(
                dataclasses.replace(scenario.state.timing, round_number=number)),
            scenario.config,
        )
        assert settled["season_site_index"] == ordinal, (
            "round %d is the %d%s drawn round and is published as site %r"
            % (number, ordinal, "st" if ordinal == 1 else "th", settled["season_site_index"]))
        # AND THE COUNTDOWN THERE IS NOT ZERO, because a drawn round OPENS a season rather
        # than closing one -- the engine resolves the end as the round before it finishes.
        # The index and the countdown answer two different questions about the same round,
        # and this is the round where reading one as the other shows.
        ahead = [later - number - 1 for later in drawn if later > number]
        assert settled["rounds_to_season_end"] == (min(ahead) if ahead else None), (
            "round %d is a drawn round and its countdown says %r rather than the %r rounds "
            "the season it opens has to run"
            % (number, settled["rounds_to_season_end"], min(ahead) if ahead else None))

    # ---- AND NOTHING EITHER WAY WHEN NOTHING WAS DRAWN, which is a real scenario and not a
    # hypothetical: scenarios/playtest/pulpit_2p.json has an empty draw.
    bare = load_scenario("scenarios/playtest/pulpit_2p.json")
    assert not bare.state.pilgrimage_rounds
    empty = _capture(recorder, bare.state, bare.config)
    assert empty["pilgrimage_rounds"] == [], (
        "a scenario with no draw published one anyway: %s" % empty["pilgrimage_rounds"])
    assert empty["season_site_index"] is None, (
        "a scenario with no draw settles a season: %r" % empty["season_site_index"])
    assert empty["rounds_to_season_end"] is None, (
        "a scenario with no draw is given a countdown: %r" % empty["rounds_to_season_end"])


def test_the_final_season_is_told_apart_from_a_game_that_drew_no_rounds():
    """Both answer `None` to "how many rounds has this season left", and they are not the same.

    A GAME PAST ITS LAST DRAWN ROUND IS IN ITS FINAL SEASON. There is no next season end to
    count to because nothing comes after this one -- the fourth season end is also the end of
    the game -- and that is worth saying on a board. A scenario that drew no rounds at all also
    has nothing to count to, and saying "the game ends this season" over it would be an
    invention: there are no seasons in it to end.

    THE NUMBER CANNOT TELL THEM APART, so the recorder does. The board had no way to ask this
    question of its own payload and the obvious guess -- treat a null as the final season -- is
    wrong on every scenario with no draw.

    AND IT IS ASKED OF THE SAME FUNCTION, not of a second comparison. `now >= max(drawn)` would
    be a third thing in this engine claiming to know where a season ends, which is what
    _rounds_to_season_end's own docstring is mostly about.

    Falsify: answer True with no draw; answer False inside the last season; compare round
    numbers here instead of reading the clock.
    """
    from dataclasses import replace

    mod = buildings_payload
    eng = buildings_payload._ENGINE
    scenario = load_scenario("scenarios/playtest/conversions_2p.json")
    drawn = tuple(int(number) for number in scenario.state.pilgrimage_rounds)
    assert len(drawn) == 4, (
        "this scenario does not carry four drawn rounds: %s" % (drawn,))

    def at_round(number):
        return scenario.state.with_timing(
            replace(scenario.state.timing, round_number=number))

    # ---- EVERY ROUND THERE IS, and the answer turns exactly once: at the last drawn round,
    # which is where the final season opens and where the countdown runs out.
    for number in range(1, max(drawn) + 4):
        got = mod._last_season(at_round(number), eng)
        want = number >= max(drawn)
        assert got is want, (
            "at round %d the recorder says the final season is %r and the draw %s says %r"
            % (number, got, (drawn,), want))
        # AND THE TWO ANSWERS AGREE ABOUT WHAT A NULL MEANS, which is the whole point of the
        # pair: a null with a draw behind it is the final season and a number never is.
        if mod._rounds_to_season_end(at_round(number), eng) is not None:
            assert got is False, (
                "round %d is counting down to a season end and is also the final season"
                % number)

    # ---- AND NOTHING AT ALL WHEN NOTHING WAS DRAWN. Same null, different silence.
    bare = load_scenario("scenarios/playtest/pulpit_2p.json")
    assert not bare.state.pilgrimage_rounds, (
        "pulpit_2p has acquired drawn rounds, so it no longer exercises the empty draw")
    for number in (1, 20, 21, 30):
        state = bare.state.with_timing(replace(bare.state.timing, round_number=number))
        assert mod._rounds_to_season_end(state, eng) is None, (
            "a scenario with no drawn rounds is given a countdown at round %d" % number)
        assert mod._last_season(state, eng) is False, (
            "a scenario with no drawn rounds is told it is in its final season at round %d"
            % number)

    # ---- AND THE PAYLOAD CARRIES IT, because the board cannot work it out from the number.
    rows = capture_buildings(scenario.state, scenario.config)
    assert "last_season" in rows, (
        "the recorder does not publish the final season, so the board is left to guess: %s"
        % sorted(rows))
    assert rows["last_season"] is mod._last_season(scenario.state, eng), (
        "the payload disagrees with the function it is taken from")
