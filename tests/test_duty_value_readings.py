"""Guards for the duty value one offered turn would settle on."""

from __future__ import annotations

from dataclasses import replace

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction
from pilgrim.model.enums import EventType, TurnResolutionType
from pilgrim.io.board.duty import capture_standing
from pilgrim.io.board.refusal import CannotProject
from pilgrim.model.actions import action_id
from pilgrim.model.enums import DutyStrength
from pilgrim.rules.duties import (
    action_options_for_duty_category,
    duty_strength,
    duty_value_and_silver_cost,
)
from pilgrim.rules.transition import (
    _sown_reading_for_action,
    apply_action,
    duty_value_for_action,
    legal_actions,
    standing_after_sow,
)

_RESOLUTION_SCENARIOS = (
    "scenarios/allocation_all_special_occupied_001.json",
    "scenarios/build_roads_minority_cost_001.json",
    "scenarios/bank_active_construct_minority_substitution_001.json",
    "scenarios/clerical_devotion_chapel_001.json",
    "scenarios/bank_active_give_alms_hire_mill_market_wheat3_001.json",
    "scenarios/bank_active_ordination_full_substitution_001.json",
    "scenarios/bank_hire_market_construct_substitution_001.json",
    "scenarios/taxation_three_bonus_types_001.json",
    "scenarios/deep_round_eighteen_seed_seven_two_player_001.json",
)

# Every duty category, and each of the three strengths, including both minorities and the silver
# they cost.  Pinned so the sweep above cannot quietly stop reaching one of them.
_EXPECTED_COVERAGE = frozenset(
    {
        ("allocation", "majority", 2, 0),
        ("allocation", "parity", 1, 0),
        ("build_roads", "minority", 1, 1),
        ("build_roads", "parity", 1, 0),
        ("clerical", "majority", 2, 0),
        ("clerical", "parity", 1, 0),
        ("construct", "minority", 1, 1),
        ("give_alms", "majority", 2, 0),
        ("give_alms", "parity", 1, 0),
        ("ordination", "majority", 2, 0),
        ("produce", "majority", 2, 0),
        ("produce", "parity", 1, 0),
        ("taxation", "majority", 2, 0),
        ("taxation", "parity", 1, 0),
    }
)


def _offered_full_turns(path: str, *, with_tithes: bool = False):
    scenario = load_scenario(path)
    offered = tuple(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and (with_tithes or action.resolution is not TurnResolutionType.TITHE)
    )
    return scenario, offered


def _one_per_duty_and_resolution(
    actions: tuple[FullTurnAction, ...],
) -> tuple[FullTurnAction, ...]:
    chosen: dict[tuple[int, TurnResolutionType], FullTurnAction] = {}
    for action in actions:
        chosen.setdefault((action.selected_duty, action.resolution), action)
    return tuple(chosen.values())


def _unmodified_offers(
    scenario,
    *,
    resolution: TurnResolutionType,
    selected_duty: int,
) -> tuple[FullTurnAction, ...]:
    return tuple(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is resolution
        and action.selected_duty == selected_duty
        and action.taxation_majority_building_id is None
        and action.effective_acolyte_building_id is None
    )


def _recorded_duty_resolution(scenario, action: FullTurnAction) -> dict[str, object]:
    result = apply_action(scenario.state, action, scenario.config)
    event = next(
        event for event in result.events if event.event_type is EventType.DUTY_RESOLUTION
    )
    return dict(event.details)


def _read(scenario, action: FullTurnAction) -> tuple[int, str, str, int, int]:
    reading = duty_value_for_action(scenario.state, scenario.config, action)
    return (
        reading.duty_position,
        reading.duty_category,
        reading.strength.value,
        reading.duty_value,
        reading.silver_cost,
    )


def test_the_reading_says_what_resolution_itself_records() -> None:
    """The reading is resolution's own answer, obtained without applying anything.

    Resolution writes the strength, the duty value and the silver cost into the duty-resolution
    event it emits, so that event is the only authority worth checking against.  Comparing the
    two for every offered turn of these scenarios is what stops the explanation drifting into a
    second rules engine.
    """
    covered: set[tuple[str, str, int, int]] = set()
    checked = 0
    for path in _RESOLUTION_SCENARIOS:
        scenario, offered = _offered_full_turns(path)
        for action in _one_per_duty_and_resolution(offered):
            reading = _read(scenario, action)
            recorded = _recorded_duty_resolution(scenario, action)
            assert reading == (
                recorded["duty_position"],
                recorded["duty_category"],
                recorded["strength"],
                recorded["duty_value"],
                recorded["silver_cost"],
            ), f"{path} disagrees with resolution for {action.resolution.value}"
            covered.add((reading[1], reading[2], reading[3], reading[4]))
            checked += 1

    assert checked == 26
    assert covered == _EXPECTED_COVERAGE


def test_the_reading_follows_the_sow_and_not_the_tile() -> None:
    """Two offers for one tile, differing only in the sow, read different duty values.

    Strength is settled once the acolytes have landed, so no duty value belongs to a tile on its
    own.  Both offers below take Taxation at position 2 -- the player is already standing there
    -- and the one whose route drops another acolyte on it reads a majority while the one that
    passes it by reads a parity.
    """
    scenario, _ = _offered_full_turns(
        "scenarios/deep_round_eighteen_seed_seven_two_player_001.json"
    )
    offers = _unmodified_offers(
        scenario,
        resolution=TurnResolutionType.TAXATION,
        selected_duty=2,
    )
    sows_the_tile = next(
        action for action in offers if action.origin == 0 and action.route == (2,)
    )
    passes_it_by = next(
        action for action in offers if action.origin == 0 and action.route == (1,)
    )

    assert _read(scenario, sows_the_tile) == (2, "taxation", "majority", 2, 0)
    assert _read(scenario, passes_it_by) == (2, "taxation", "parity", 1, 0)


def test_the_customs_house_lifts_the_taxation_reading_to_a_majority() -> None:
    """Taxation asks the Customs House question, and the reading asks it the same way.

    The two offers are the same sow onto the same tile; only one of them spends the Customs
    House.  A reading that compared acolytes directly, as the other duties do, would call both a
    parity and tell the player they were owed one resource instead of two.
    """
    scenario, _ = _offered_full_turns(
        "scenarios/customs_house_active_taxation_majority_001.json"
    )
    taxation = tuple(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is TurnResolutionType.TAXATION
        and action.selected_duty == 1
    )
    with_house = next(
        action for action in taxation if action.taxation_majority_building_id == "customs_house"
    )
    # BUILT RATHER THAN FOUND, BECAUSE IT IS NOT OFFERED ANY MORE. The building is passive, so
    # the turn without it left the legal set -- a seat holding a live Customs House is not
    # asked whether to be carried. It is still the right thing to READ: what this guard is for
    # is showing that the reading asks the Customs House question, and the only way to show
    # that is to read the same turn both ways.
    without_house = replace(
        with_house,
        taxation_majority_building_id=None,
        taxation_majority_building_source=None,
        taxation_step2_resources=(),
    )

    assert _read(scenario, with_house) == (1, "taxation", "majority", 2, 0)
    assert _read(scenario, without_house) == (1, "taxation", "parity", 1, 0)


def test_the_scriptorium_lifts_the_reading_to_a_majority() -> None:
    """The reading walks the pre-sowing modifiers, so a lent acolyte counts in the comparison.

    The Scriptorium makes one acolyte count twice where the player already stands.  The two
    turns sow the same route onto the same tile and differ only in counting it.
    """
    scenario, _ = _offered_full_turns(
        "scenarios/scriptorium_taxation_majority_other_tiles_001.json"
    )
    taxation = tuple(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is TurnResolutionType.TAXATION
        and action.selected_duty == 1
    )
    with_scriptorium = next(
        action for action in taxation if action.effective_acolyte_building_id == "scriptorium"
    )
    # BUILT RATHER THAN FOUND, AS THE CUSTOMS HOUSE'S IS JUST ABOVE, and for the same reason
    # arrived at later. The building is passive, so the turn without it is not a turn anybody
    # is offered -- but this position went on offering three of them, because the majority
    # gives Taxation a second step and the swap that removed the weaker turn looked for an
    # equal one. This guard found its comparison among the three, which is how it kept
    # passing. They are gone now that the turns are enumerated once; what it reads is the same.
    assert not [
        action for action in taxation if action.effective_acolyte_building_id is None
    ], "a seat holding a Scriptorium is offered a Taxation that does not count it"
    without_scriptorium = replace(
        with_scriptorium,
        effective_acolyte_building_id=None,
        effective_acolyte_building_source=None,
        taxation_step2_resources=(),
    )

    assert _read(scenario, with_scriptorium) == (1, "taxation", "majority", 2, 0)
    assert _read(scenario, without_scriptorium) == (1, "taxation", "parity", 1, 0)


def test_the_reading_walks_the_route_modifiers_resolution_walks() -> None:
    """Every offer in a scenario that hires both route modifiers reads what resolution records.

    A Kogge spoke and a Cloisters omission change where the acolytes land, and so change the
    comparison that follows them.  The walk is the one place that knows this, and these are the
    only offers in the corpus that exercise it, so all of them are read and then applied rather
    than a sample.
    """
    scenario, offered = _offered_full_turns("scenarios/kogge_cloisters_hire_both_market_001.json")
    spellings: set[tuple[str | None, str | None, bool]] = set()
    for action in offered:
        spellings.add(
            (
                action.sow_route_building_id,
                action.sow_route_secondary_building_id,
                action.sow_route_omitted_location is not None,
            )
        )
        recorded = _recorded_duty_resolution(scenario, action)
        assert _read(scenario, action) == (
            recorded["duty_position"],
            recorded["duty_category"],
            recorded["strength"],
            recorded["duty_value"],
            recorded["silver_cost"],
        ), f"{action.sow_route_building_id} route disagrees with resolution"

    # 179 since the sow keeps one spelling per set of placements. It was 249 while every order of
    # a kept Cloisters route was offered, and 250 before that, while this scenario also offered
    # abbey -> fields, fields -> abbey, which nets to nothing and is no longer a turn on offer.
    #
    # THE READING IS WHAT THIS TEST IS ABOUT and the 70 that went carried no reading of their own:
    # each was the same turn as one still here, sown in another order, so every reading checked
    # above is still checked. The spellings are counted in tests/test_one_spelling_per_sow.py.
    assert len(offered) == 179
    assert spellings == {
        ("cloisters", None, True),
        ("kogge", "cloisters", True),
        ("kogge", None, False),
        (None, None, False),
    }


def test_a_minority_reading_carries_the_silver_it_costs() -> None:
    """A minority still earns a duty value of one, and the silver beside it is the price."""
    scenario, offered = _offered_full_turns("scenarios/build_roads_minority_cost_001.json")
    action = next(
        candidate
        for candidate in offered
        if candidate.resolution is TurnResolutionType.BUILD_ROADS_DEFERRED
    )

    assert _read(scenario, action) == (3, "build_roads", "minority", 1, 1)


def test_a_tithe_has_no_duty_value_to_read() -> None:
    """A tithe takes the counter drawn on the tile, and never consults a duty value.

    Resolution has no strength to settle on that path, so the reading refuses rather than
    inventing one -- the board asks for every offer it has narrowed to, tithes among them.
    """
    scenario, offered = _offered_full_turns(
        "scenarios/build_roads_minority_cost_001.json",
        with_tithes=True,
    )
    tithe = next(
        action for action in offered if action.resolution is TurnResolutionType.TITHE
    )

    with pytest.raises(ValueError, match="without settling a duty value"):
        duty_value_for_action(scenario.state, scenario.config, tithe)


def _taxation_groups():
    """Every Taxation offer in the corpus, grouped by the sow and the modifiers it was made with.

    A GROUP IS ONE QUESTION. The turns in it agree about where the acolytes went and which
    buildings the sow used, and differ only in the two answers Taxation itself takes -- which is
    exactly what the board has in front of it once it has narrowed to a tile and an action.
    """
    import os

    groups: list[tuple[str, tuple[FullTurnAction, ...]]] = []
    for name in sorted(path for path in os.listdir("scenarios") if path.endswith(".json")):
        scenario = load_scenario("scenarios/" + name)
        offers = [
            action
            for action in legal_actions(scenario.state, scenario.config)
            if isinstance(action, FullTurnAction)
            and action.resolution is TurnResolutionType.TAXATION
        ]
        if not offers:
            continue
        by_question: dict[tuple, list[FullTurnAction]] = {}
        for action in offers:
            by_question.setdefault(
                (
                    action.selected_duty,
                    action.origin,
                    action.route,
                    action.taxation_majority_building_id,
                    action.effective_acolyte_building_id,
                ),
                [],
            ).append(action)
        for question in by_question.values():
            groups.append((name, tuple(question)))
    return tuple(groups)


def test_step_one_offers_every_resource_in_every_group() -> None:
    """Step I is a free choice of all three, which is why the board never asks who pays for it.

    THE BOARD RESTS ON THIS. Step I's three stand in Taxation's own empty counter frame, offered
    to anybody who takes the duty -- no tile pays for them and no majority unlocks them. If a
    rule ever narrowed step I, that frame would be offering resources the turn cannot take, and
    the failure would show up as a refused decision rather than as a board that asked wrongly.
    So it is pinned here, where it is a fact about the engine.
    """
    groups = _taxation_groups()
    offered = {
        tuple(sorted({action.taxation_step1_resource for action in question}))
        for _name, question in groups
    }

    # 51 TO 49 WHEN THE CUSTOMS HOUSE FINISHED BECOMING PASSIVE. Two questions left, one from
    # each of the two Customs House positions: the Taxation turn without the majority, which
    # had survived the passive swap because the majority gives the turn a second step and so
    # the carried turn was never equal to the one it was replacing. Step I is unchanged in
    # what it offers -- the same three resources to anybody who takes the duty -- and that is
    # what the set below reads.
    #
    # AND 49 TO 48 WHEN THE TURNS WERE ENUMERATED ONCE. The Scriptorium had the same leak and
    # nobody had seen it on the board: `scriptorium_taxation_majority_other_tiles_001` offered
    # its three Taxation turns without the extra acolyte beside the nine with it, for the
    # reason given above. Those three were one question, and it is not asked any more.
    assert len(groups) == 48
    assert offered == {("silver", "stone", "wheat")}


def test_step_two_takes_the_duty_value_and_only_from_the_tiles_that_pay() -> None:
    """What step II takes is the duty value, or nothing at all, and nothing between.

    TWO FACTS, AND THE BOARD READS THEM DIFFERENTLY. Where other tiles pay, step II takes exactly
    the duty value of their resources -- a gain is taken in full, so there is no legal way to take
    fewer. Where no other tile pays, step II takes nothing, and the duty value says only what the
    tile was worth.

    WHICH IS WHY A COUNT TAKEN FROM THE DUTY VALUE WOULD BE WRONG MOST OF THE TIME. 38 of the 51
    groups pay no bonus, and 17 of those 38 have a duty value of two: a board counting "(0/2)"
    off the duty value would wait there for two presses that cannot be made. The count comes from
    the offers, and the duty value is named beside it.
    """
    groups = _taxation_groups()
    empty, paying, forced = 0, 0, 0
    for name, question in groups:
        combinations = {tuple(action.taxation_step2_resources) for action in question}
        reading = duty_value_for_action(
            load_scenario("scenarios/" + name).state,
            load_scenario("scenarios/" + name).config,
            question[0],
        )
        if combinations == {()}:
            empty += 1
            continue
        paying += 1
        if len(combinations) == 1:
            forced += 1
        assert {len(one) for one in combinations} == {reading.duty_value}, (
            f"{name} offers step II combinations that are not the duty value: {combinations}"
        )

    # 38 TO 36 EMPTY, AND PAYING UNMOVED AT 13, when the Customs House finished becoming
    # passive. The two that went were the unlifted Taxation turns in the two Customs House
    # positions, and an unlifted turn is a duty value of one with no step II at all -- so they
    # could only ever have been empty, and the tiles that pay are the same tiles.
    #
    # AND 36 TO 35 FOR THE SCRIPTORIUM'S, by the same arithmetic: the question that went was
    # the one without the extra acolyte, at parity, with no step II to take.
    assert (empty, paying) == (35, 13)
    # AND A SINGLE COMBINATION IS NO CHOICE, which is what the board takes for the player rather
    # than asking. Pinned because it is the measurement that rule was written from.
    assert forced == 6


def test_the_duty_value_a_group_reads_is_one_answer_for_all_of_its_turns() -> None:
    """Every turn in a group reads the same duty value, which is what lets the board ask once.

    THE BOARD QUOTES THE FIRST OFFER IT HAS LEFT. It narrows to a tile and a sow, then asks the
    server about one of the turns still standing -- and that is only honest if they would all
    answer the same. They differ in the resources Taxation takes and in nothing the comparison
    reads, so they do; this says so rather than leaving the board to assume it.
    """
    for name, question in _taxation_groups():
        scenario = load_scenario("scenarios/" + name)
        readings = {
            (
                reading.duty_position,
                reading.strength,
                reading.duty_value,
                reading.silver_cost,
            )
            for reading in (
                duty_value_for_action(scenario.state, scenario.config, action)
                for action in question
            )
        }
        assert len(readings) == 1, f"{name} reads {readings} across one group of offers"


# =================================================================================================
# AND THE SAME READING FOR A TILE NOBODY IS OFFERING A TURN ON.
#
# `duty_value_for_action` answers for one offered turn, and a turn the engine withholds has no id
# to ask it with -- which is exactly the case a player needs explained. A seat in MINORITY owes
# one silver where it stands and a seat holding none is refused, so the board saw an absence and
# could say nothing about it. Reported as duty actions that could not be selected.


def test_standing_reports_only_the_tiles_the_sow_leaves_you_on():
    """Falsified by a reading that answers for tiles the seat has nobody on.

    A TILE YOU DO NOT STAND ON IS NOT A REFUSAL. It is not yours, which the board already draws
    and already has words for; reporting it here would let a line meant for "you cannot afford
    this" appear over a tile the seat was never standing on.

    AND THE COUNT IS THE SOW'S, not the position's. The whole point of reading after the sow is
    that the acolytes have moved, so a tile reported empty before the walk may be stood on after
    it -- and the reverse.
    """
    scenario, offered = _offered_full_turns("scenarios/build_roads_minority_cost_001.json")
    assert offered, "the scenario offers no whole turn to read a sow from"
    action = offered[0]
    standing = standing_after_sow(scenario.state, scenario.config, action)
    assert standing, "no tile at all was reported for a sow that must land somewhere"

    sown = _sown_reading_for_action(scenario.state, scenario.config, action)
    for position, reading in standing.items():
        assert sown.sowed_vector[position] > 0, (
            "position %s was reported with nobody of the acting seat's on it" % position)
        assert reading["standing"] == sown.sowed_vector[position], (
            "the reported standing disagrees with the vector the sow left: %r" % reading)
    for position in scenario.config.duty_positions():
        if sown.sowed_vector[position] > 0:
            assert position in standing, (
                "the seat stands on position %s and it was not reported" % position)


def test_the_standing_count_is_the_sows_and_is_not_assumed_to_be_one():
    """Falsified by a count hard-wired to one, which most tiles happen to be.

    A SOW LANDS MORE THAN ONE ACOLYTE SOMEWHERE, and the count is what a player reads to see
    why they are outnumbered. Pinned across the sweep rather than on one scenario, because a
    single position where every tile holds one would let an invented count pass unseen -- which
    it did, until a mutant replaced the vector with a literal and nothing failed.
    """
    counts = set()
    for path in _RESOLUTION_SCENARIOS:
        scenario, offered = _offered_full_turns(path)
        # EVERY DISTINCT SOW AND NOT THE FIRST ONE. A sow that drops one acolyte per tile is
        # the common shape, so reading a single offer per scenario found nothing but ones --
        # and a count hard-wired to 1 passed. The sows are what differ here, so they are what
        # is walked.
        seen_sows = set()
        for action in offered:
            key = (action.origin, action.route)
            if key in seen_sows:
                continue
            seen_sows.add(key)
            sown = _sown_reading_for_action(scenario.state, scenario.config, action)
            for position, reading in standing_after_sow(
                    scenario.state, scenario.config, action).items():
                assert reading["standing"] == sown.sowed_vector[position], (
                    "%s reported standing %s and the sow left %s"
                    % (position, reading["standing"], sown.sowed_vector[position]))
                counts.add(reading["standing"])
    assert counts - {1}, (
        "every tile in the sweep holds exactly one acolyte, so a count of 1 could be invented "
        "and nothing here would see it: %r" % sorted(counts))


def test_standing_prices_a_minority_and_leaves_the_rest_free():
    """Falsified by a cost that does not match the rule the resolution charges.

    ONE SILVER, AND ONLY WHERE OUTNUMBERED. `duty_value_and_silver_cost` is the whole rule:
    majority is worth two and costs nothing, parity is worth one and costs nothing, minority is
    worth one and costs one. This reading is what the board is about to say a refusal WITH, so
    a cost of its own invention would be a sentence the engine never agreed to.

    EVERY RESOLUTION THE TILE CARRIES, because Taxation reads its strength through the Customs
    House helper while every other duty compares acolytes directly -- so one resolution standing
    in for the rest would be a guess on the one tile where it differs.
    """
    seen = set()
    for path in _RESOLUTION_SCENARIOS:
        scenario, offered = _offered_full_turns(path)
        if not offered:
            continue
        standing = standing_after_sow(scenario.state, scenario.config, offered[0])
        for position, reading in standing.items():
            category = scenario.config.duty_category_for_position(position)
            carried = action_options_for_duty_category(category)
            assert set(reading["resolutions"]) == {one.value for one in carried}, (
                "position %s reported %r, and the tile carries %r"
                % (position, sorted(reading["resolutions"]), sorted(o.value for o in carried)))
            for name, priced in reading["resolutions"].items():
                strength = DutyStrength(priced["strength"])
                value, cost = duty_value_and_silver_cost(strength)
                assert (priced["duty_value"], priced["silver_cost"]) == (value, cost), (
                    "%s/%s priced at %r and the rule says %r"
                    % (position, name, priced, (value, cost)))
                seen.add(priced["strength"])
    assert "minority" in seen, (
        "no scenario in the sweep reached a minority, so the priced case is unguarded")


def test_the_board_is_handed_the_silver_beside_the_cost():
    """Falsified by a payload that makes the board find the silver for itself.

    "CAN THIS BE PAID" IS ONE COMPARISON AND BELONGS IN ONE PLACE. The board could read the
    seat's silver off the seat table and compare it here, and then two readings taken a beat
    apart could disagree about a refusal the player is looking at. The cost and the purse are
    published together so the comparison has one pair of numbers to make.
    """
    scenario, offered = _offered_full_turns("scenarios/build_roads_minority_cost_001.json")
    action = offered[0]
    said = capture_standing(
        scenario.state, scenario.config, decision_id=action_id(action))
    assert said["decision_id"] == action_id(action)
    assert said["silver"] == (
        scenario.state.player_state(scenario.state.active_player).resources.silver), (
        "the published silver is not the acting seat's: %r" % said["silver"])
    assert said["tiles"], "no tile was published for a sow that must land somewhere"
    assert all(key == str(int(key)) for key in said["tiles"]), (
        "the tiles are not keyed by board position as strings: %r" % sorted(said["tiles"]))


def test_a_reading_is_refused_for_a_turn_this_position_does_not_offer():
    """Falsified by a reading taken from whichever turn happens to sit in an unknown id's place.

    THE ID IS MATCHED AND NOT TRUSTED, which is capture_duty's rule beside it and is here for
    the same reason: a board that has moved on asks with an id naming no turn, and answering
    from a different sow would explain a refusal the player is not looking at.
    """
    scenario, _ = _offered_full_turns("scenarios/build_roads_minority_cost_001.json")
    with pytest.raises(CannotProject):
        capture_standing(scenario.state, scenario.config, decision_id="no:such:turn")


def test_the_reading_says_what_stood_on_the_tile_and_what_it_counted_as() -> None:
    """Falsified by publishing the acolytes on the tile as the number the comparison used.

    THE SCRIPTORIUM'S ACOLYTE IS NOT A PIECE. The engine adds one to a count and puts nothing
    down, so a board drawing the pieces draws a tile of one beside a tile of one and the
    building's whole effect is invisible. The reading carries both numbers so the board can
    show the difference rather than infer it.

    AND THE PAIR IS TIED TO THE STRENGTH IT WAS READ FROM, which is what keeps this from being
    a restatement of the line above it: the raised count against the best of the others has to
    reach the strength the engine settled on. Publish the wrong tile's acolytes, or the
    unraised count, and that comparison stops agreeing.

    TAXATION IS LEFT OUT OF THAT LAST CHECK ON PURPOSE. It asks the Customs House first and a
    majority there can be the building's with the counts untouched, so the comparison is
    deliberately NOT the strength -- which is the reason the reading publishes the strength
    separately instead of leaving the board to work it out from these three numbers.
    """
    raised = 0
    for path in (*_RESOLUTION_SCENARIOS, "scenarios/scriptorium_active_majority_selected_duty_001.json"):
        loaded = load_scenario(path)
        for action in legal_actions(loaded.state, loaded.config):
            if not isinstance(action, FullTurnAction):
                continue
            if action.resolution is TurnResolutionType.TITHE:
                continue
            reading = duty_value_for_action(loaded.state, loaded.config, action)
            sown = _sown_reading_for_action(loaded.state, loaded.config, action)
            assert reading.player_acolytes == sown.sowed_vector[action.selected_duty], (
                "the real count is not what the sow left on the tile in %s" % path
            )
            if action.effective_acolyte_building_id is None:
                assert reading.effective_player_acolytes == reading.player_acolytes, (
                    "a turn with no Scriptorium counted a tile higher than it stands in %s" % path
                )
            else:
                raised += 1
                assert reading.player_acolytes > 0, (
                    "the Scriptorium raised an empty tile in %s" % path
                )
                assert reading.effective_player_acolytes == reading.player_acolytes + 1, (
                    "the Scriptorium's tile did not count exactly one higher in %s" % path
                )
            if action.resolution is not TurnResolutionType.TAXATION:
                assert duty_strength(
                    reading.effective_player_acolytes, (reading.competing_acolytes,)
                ) is reading.strength, (
                    "the counts published do not reach the strength settled in %s" % path
                )
    assert raised, (
        "no turn in these scenarios used the Scriptorium, so the raised half checked nothing"
    )
