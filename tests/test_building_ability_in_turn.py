"""The turn's spending is a second question, asked of a second function, on purpose.

WHY THE TWO ARE NOT ONE. `building_ability_source` answers how a player may reach an ability.
It is called twenty-seven times inside `transition.py` while the rules are computing a turn, so
it must not know what that turn has spent: a lookup that consulted `used_buildings` would have
the engine reading back its own bookkeeping mid-step.

THAT IS NOT A STYLE PREFERENCE, IT WAS MEASURED. Folding the check into the source lookup was
tried, and `test_wagon_yard_can_free_hire_bank_and_apply_substitution` went red: the wagon yard
free-hires the Bank, the hire marks it used, and the transition can then no longer enumerate the
bank payment it is in the middle of granting. The first test below is what keeps the halves
apart, so that the next person to try the merge finds a stated reason rather than a puzzle.
"""

from __future__ import annotations

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import TurnResolutionType
from pilgrim.rules.buildings import (
    BuildingAbilityReason,
    HIRED_MODIFIER_BUILDING_IDS,
    PERMITTER_BUILDING_IDS,
    ROUTE_BUILDING_IDS,
    building_ability_in_turn,
    building_ability_source,
    buildings_with_spent_turn_abilities,
    route_buildings_used_by_committed_sow,
    used_building_ability_reason,
)
from pilgrim.rules.transition import apply_action, apply_turn_step, legal_actions, turn_steps

# An ordinary activation the active player owns: used once, spent for the turn.
SPENT = ("scenarios/guild_active_move_merchant_001.json", "guild")
# An Allocation turn that may hire one of the two buildings which modify an allocation. That
# hire records BUILDING_HIRED and marks nothing used, which is the third source's whole reason.
HIRE = "scenarios/allocation_hire_infirmary_chapter_house_bank_001.json"
# A permitter the active player owns: used once, still permitting.
PERMITS = ("scenarios/wagon_yard_active_free_hire_market_bank_ordination_001.json", "bank")


def _use(scenario_path: str, building_id: str):
    """Commit the one turn step that uses this building, and return both states."""
    scenario = load_scenario(scenario_path)
    step = next(
        step
        for step in turn_steps(scenario.state, scenario.config)
        if step.building_id == building_id
    )
    return scenario, apply_turn_step(scenario.state, scenario.config, step)


def _both(scenario, state, building_id):
    kwargs = {"acting_player": state.active_player, "building_key": building_id}
    return (
        building_ability_source(state, scenario.config, **kwargs),
        building_ability_in_turn(state, scenario.config, **kwargs),
    )


def test_the_source_lookup_still_does_not_know_what_the_turn_spent() -> None:
    """THE INVARIANT THE RULES DEPEND ON, stated where somebody tempted to merge will read it.

    After the step, the two functions must disagree: the source lookup still reports a reachable
    ability, because reachability has not changed, and only the turn-aware one calls it spent.

    Falsify: teach `building_ability_source` to consult `turn_progress`; make
    `building_ability_in_turn` a plain alias of it.
    """
    scenario, after = _use(*SPENT)
    source, in_turn = _both(scenario, after, SPENT[1])

    assert SPENT[1] in after.turn_progress.used_buildings, (
        "the step did not mark the building used, so this scenario proves nothing"
    )
    spent_reasons = {
        BuildingAbilityReason.ALREADY_USED,
        BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN,
    }
    assert source.usable and source.reason not in spent_reasons, (
        "`building_ability_source` has started reading the turn's spending; the rules call it "
        "mid-step and will begin refusing what they are in the middle of granting"
    )
    assert not in_turn.usable
    assert in_turn.reason is BuildingAbilityReason.ALREADY_USED


def test_a_permitter_that_was_used_is_still_in_effect_and_not_spent() -> None:
    """THE DISTINCTION THE TWO REASONS EXIST TO CARRY. A permitter's effect is a permission that
    lasts the turn, so a second look must find it in effect rather than used up.

    Falsify: return ALREADY_USED for everything; put the wagon yard back in the permitter set.
    """
    scenario, after = _use(*PERMITS)
    _source, in_turn = _both(scenario, after, PERMITS[1])

    assert not in_turn.usable, "a permitter still offers its step after being used"
    assert in_turn.reason is BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN


def test_the_wagon_yard_is_a_modifier_and_still_not_a_permitter() -> None:
    """THE ONE SUBTRACTION IN THE SET, AND THE REASON IT IS A SUBTRACTION. The wagon yard sits in
    the modifier tuple because the transition needs it there, and out of the permitter set
    because its effect is a single free hire -- an act, spent when taken.

    Falsify: define the permitter set as the two tuples unioned; drop the subtraction.
    """
    assert "wagon_yard" in HIRED_MODIFIER_BUILDING_IDS
    assert "wagon_yard" not in PERMITTER_BUILDING_IDS
    assert used_building_ability_reason("wagon_yard") is BuildingAbilityReason.ALREADY_USED
    assert PERMITTER_BUILDING_IDS == frozenset(
        (*ROUTE_BUILDING_IDS, *HIRED_MODIFIER_BUILDING_IDS)
    ) - {"wagon_yard"}


def _sow(scenario_path: str, route_id: str):
    """Commit the sow that carries this route building, and return the resulting state."""
    scenario = load_scenario(scenario_path)
    sow = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if route_id
        in {
            getattr(action, "sow_route_building_id", None),
            getattr(action, "sow_route_secondary_building_id", None),
        }
    )
    return scenario, apply_action(scenario.state, sow, scenario.config).state


def test_an_owned_route_is_spent_by_its_event_and_by_nothing_else() -> None:
    """THE CASE THE SECOND SOURCE EXISTS FOR, and the measurement that found it.

    A route building travels as a field of a sow action rather than as a turn step. When the
    player OWNS it, nothing is hired, so nothing writes `used_buildings` -- the committed
    BUILDING_BONUS event is the only record that it was spent. A turn-aware lookup reading only
    `used_buildings` would offer an owned Kogge twice in one turn.

    Falsify: read only `used_buildings`; widen `used_buildings` to cover owned routes, which
    would erase the distinction from the engine state rather than answer the question.
    """
    scenario, after = _sow("scenarios/kogge_active_city_to_west_001.json", "kogge")

    assert after.turn_progress.used_buildings == frozenset(), (
        "an owned route entered `used_buildings`, so this scenario no longer isolates the event "
        "read that the second source exists to perform"
    )
    assert route_buildings_used_by_committed_sow(after) == frozenset({"kogge"})
    assert "kogge" in buildings_with_spent_turn_abilities(after)

    in_turn = building_ability_in_turn(
        after,
        scenario.config,
        acting_player=after.active_player,
        building_key="kogge",
    )
    assert not in_turn.usable
    assert in_turn.reason is BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN


def test_a_hired_route_is_recorded_twice_over_and_the_answer_is_the_same() -> None:
    """AND THE OTHER HALF, WHICH CORRECTED A WRITTEN CLAIM. The comment this layer was moved from
    said route buildings "intentionally do not enter `used_buildings`". That is true only of an
    owned one: a HIRED route is marked used by the hire, so both sources name it.

    The point of the pair is that the two sources overlap rather than partition, and the union is
    therefore the only safe read. Tested because a future reader may otherwise "simplify" the
    union into whichever single source their one scenario happened to exercise.

    Falsify: make the spent set an exclusive-or of the two sources; drop either source.
    """
    scenario, after = _sow("scenarios/kogge_hire_opponent_city_to_west_001.json", "kogge")

    assert after.turn_progress.used_buildings == frozenset({"kogge"})
    assert route_buildings_used_by_committed_sow(after) == frozenset({"kogge"})
    assert buildings_with_spent_turn_abilities(after) == frozenset({"kogge"})

    in_turn = building_ability_in_turn(
        after,
        scenario.config,
        acting_player=after.active_player,
        building_key="kogge",
    )
    assert in_turn.reason is BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN


# Three committed actions that each emit a BUILDING_BONUS naming a building that was NOT spent:
# a payment substitution, an alms payment, a clerical devotion. None is a sow and none names a
# route, so the event read must ignore all three.
NON_SOW_BONUS_CASES = (
    ("scenarios/bank_active_construct_minority_substitution_001.json", "bank"),
    ("scenarios/bank_active_give_alms_hire_mill_market_wheat3_001.json", "mill"),
    ("scenarios/clerical_devotion_chapel_001.json", "chapel"),
)


@pytest.mark.parametrize(("scenario_path", "building_id"), NON_SOW_BONUS_CASES)
def test_a_building_bonus_that_is_not_a_sow_spends_nothing(
    scenario_path: str, building_id: str
) -> None:
    """THE READ IS NARROW, AND THIS IS THE PART OF ITS NARROWNESS THAT CAN BE SEEN.

    `BUILDING_BONUS` is emitted for a dozen different things -- a payment substitution, an alms
    payment, a devotion. Each one names the building that helped, and in none of these cases was
    that building spent: all three leave `used_buildings` empty and stay usable. A read that took
    any building bonus as a spent route would grey out a building the player may still use.

    WHAT THIS TEST CANNOT SEE, MEASURED RATHER THAN GUESSED. The read carries three filters --
    event type, `action == "sowing"`, and route membership -- and in the engine as it stands they
    are MUTUALLY redundant: any two of the three suffice. Mutation testing found that removing
    any single filter survives this file, and so does removing the type and action filters while
    keeping route membership. Only removing all three is caught, by these three cases.

    That is a property of today's event stream, not of the question: a committed owned-route sow
    emits exactly one event naming a building, and sowing bonuses so far name only routes. The
    conjunction is kept because a new event satisfying two of the three would otherwise start
    marking a building spent, and nothing here would notice. A reader who wants fewer filters
    should add the event that makes the dropped one load-bearing, not delete the guard.

    Falsify: read every event that names a building; return the named building rather than only
    a route; count a bonus as a use.
    """
    scenario = load_scenario(scenario_path)
    after = next(
        state
        for state in (
            apply_action(scenario.state, action, scenario.config).state
            for action in legal_actions(scenario.state, scenario.config)[:3]
        )
        if any(
            dict(event.details).get("building") == building_id
            for event in state.turn_progress.events
        )
    )

    assert route_buildings_used_by_committed_sow(after) == frozenset(), (
        "a building bonus that was not a sow was read as a spent route"
    )

    # AND THE BONUS ALONE DOES NOT SPEND IT. Guarded on the hire, because one of these three
    # samples pays to borrow the building it then takes a bonus from, and a hire DOES spend it.
    # Asserting "still usable" for all three would make this test a claim about which scenarios
    # happen to contain a hire rather than about the event read.
    if building_id in after.turn_progress.hired_buildings:
        return

    assert buildings_with_spent_turn_abilities(after) == frozenset()
    in_turn = building_ability_in_turn(
        after,
        scenario.config,
        acting_player=after.active_player,
        building_key=building_id,
    )
    assert in_turn.reason not in {
        BuildingAbilityReason.ALREADY_USED,
        BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN,
    }, f"{building_id} helped with one action and was reported spent for the turn"


def test_a_building_hired_this_turn_is_spent_even_when_nothing_marked_it_used() -> None:
    """THE THIRD SOURCE, AND THE BUG THAT MADE IT NECESSARY.

    An Allocation turn may hire Chapter House or Infirmary -- the two buildings that modify an
    allocation -- paying their owner. That hire records BUILDING_HIRED and leaves
    `used_buildings` EMPTY, because nothing about the allocation is a turn step.

    The engine already refuses a second hire: after one, it offers zero turn steps and zero
    legal actions for that building. But a spent-set reading only `used_buildings` did not know
    that, and reported the building free to hire -- so a board drawn from it would offer a hire
    the engine will not accept. Two places disagreeing about one game is the whole thing this
    layer exists to prevent, so the hire is the third source.

    Falsify: drop `hired_buildings` from the union; read it only for route buildings; decide
    this from `turn_steps` instead, which answers for a window rather than for the turn.
    """
    scenario = load_scenario(HIRE)
    hire = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.ALLOCATION
        and action.hired_building_id == "chapter_house"
    )
    after = apply_action(scenario.state, hire, scenario.config).state

    assert after.turn_progress.used_buildings == frozenset(), (
        "the allocation hire now marks the building used, so this test no longer covers the "
        "case where it does not -- which may be the right rule, but it is a change of rule"
    )
    assert "chapter_house" in buildings_with_spent_turn_abilities(after)

    in_turn = building_ability_in_turn(
        after,
        scenario.config,
        acting_player=after.active_player,
        building_key="chapter_house",
    )
    assert not in_turn.usable
    assert in_turn.reason is BuildingAbilityReason.ALREADY_USED

    # AND THE ENGINE AGREES, which is the point. Asked of both the step enumerator and the
    # action list, because the disagreement this caught was with exactly these two.
    assert not [
        step for step in turn_steps(after, scenario.config)
        if getattr(step, "building_id", None) == "chapter_house"
    ]
    assert not [
        action for action in legal_actions(after, scenario.config)
        if getattr(action, "hired_building_id", None) == "chapter_house"
    ]


def test_an_untouched_turn_spends_nothing() -> None:
    """THE FLOOR. Before anything is used, the two functions must agree exactly -- otherwise the
    layer is adding a reason to a position that has not been played yet.

    Falsify: make the spent set default to the whole catalogue; invert the membership test.
    """
    scenario = load_scenario(SPENT[0])
    assert buildings_with_spent_turn_abilities(scenario.state) == frozenset()
    for building in scenario.config.buildings.catalogue:
        kwargs = {
            "acting_player": scenario.state.active_player,
            "building_key": building.id,
        }
        assert building_ability_in_turn(
            scenario.state, scenario.config, **kwargs
        ) == building_ability_source(scenario.state, scenario.config, **kwargs)
