from __future__ import annotations

from dataclasses import replace

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import EventType, PlayerId, TurnResolutionType
from pilgrim.model.resources import Resources
from pilgrim.model.special_activities import SpecialActivities
from pilgrim.rules.special_activities import (
    produce_stone_mason_bonus,
    produce_wheat_fields_bonus,
    road_engineer_duty_value_bonus_hook,
)
from pilgrim.rules.transition import apply_action, legal_actions


def test_player_board_full_setup_has_default_serfs_and_abbey_acolytes() -> None:
    scenario = load_scenario("scenarios/player_board_full_setup_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    player_two = scenario.state.player_state(PlayerId.PLAYER_TWO)

    assert player_one.workforce.village == 8
    assert player_two.workforce.village == 8
    assert player_one.workforce.abbey == 3
    assert player_two.workforce.abbey == 3
    assert player_one.special_activities.count == 0
    assert player_two.special_activities.count == 0


def test_existing_reduced_sandbox_scenarios_remain_valid() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    player_two = scenario.state.player_state(PlayerId.PLAYER_TWO)
    assert player_one.workforce.village == 0
    assert player_two.workforce.village == 0
    assert player_one.workforce.abbey == 0
    assert player_two.workforce.abbey == 0


def test_allocation_abbey_to_special_activity_occupies_target_and_conserves_acolytes() -> None:
    scenario = load_scenario("scenarios/allocation_abbey_to_special_activity_001.json")
    first_action = legal_actions(scenario.state, scenario.config)[0]

    before_total = scenario.state.total_acolytes(PlayerId.PLAYER_ONE)
    before = scenario.state.player_state(PlayerId.PLAYER_ONE)
    result = apply_action(scenario.state, first_action, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE)
    after_total = result.state.total_acolytes(PlayerId.PLAYER_ONE)

    assert first_action.resolution is TurnResolutionType.ALLOCATION
    assert after.workforce.abbey == before.workforce.abbey - 1
    assert after.special_activities.count_for("fields") == 1
    assert before.special_activities.count_for("fields") == 0
    assert before_total == after_total
    assert any(event.event_type is EventType.ALLOCATION for event in result.events)


def test_allocation_special_activity_to_abbey_clears_source() -> None:
    scenario = load_scenario("scenarios/allocation_special_activity_to_abbey_001.json")
    first_action = legal_actions(scenario.state, scenario.config)[0]
    before = scenario.state.player_state(PlayerId.PLAYER_ONE)
    result = apply_action(scenario.state, first_action, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE)

    assert first_action.resolution is TurnResolutionType.ALLOCATION
    assert before.special_activities.count_for("fields") == 1
    assert after.special_activities.count_for("fields") == 0
    assert after.workforce.abbey == before.workforce.abbey + 1


def test_allocation_special_activity_to_special_activity_moves_between_slots() -> None:
    scenario = load_scenario("scenarios/allocation_special_activity_to_special_activity_001.json")
    first_action = legal_actions(scenario.state, scenario.config)[0]
    before = scenario.state.player_state(PlayerId.PLAYER_ONE)
    result = apply_action(scenario.state, first_action, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE)

    assert first_action.resolution is TurnResolutionType.ALLOCATION
    assert before.special_activities.count_for("fields") == 1
    assert before.special_activities.count_for("engraver") == 0
    assert after.special_activities.count_for("fields") == 0
    assert after.special_activities.count_for("engraver") == 1
    assert after.workforce.abbey == before.workforce.abbey


def test_engraver_bonus_adds_silver_to_clerical_silversmith() -> None:
    scenario = load_scenario("scenarios/special_activity_clerical_001.json")
    action = next(
        candidate
        for candidate in legal_actions(scenario.state, scenario.config)
        if candidate.resolution is TurnResolutionType.CLERICAL_SILVERSMITH
    )
    result = apply_action(scenario.state, action, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE)

    assert after.resources.silver == 2
    assert any(
        event.event_type is EventType.SPECIAL_ACTIVITY_BONUS
        and dict(event.details).get("activity") == "engraver"
        for event in result.events
    )


def test_vestry_bonus_adds_piety_to_clerical_devotion() -> None:
    scenario = load_scenario("scenarios/special_activity_clerical_001.json")
    action = next(
        candidate
        for candidate in legal_actions(scenario.state, scenario.config)
        if candidate.resolution is TurnResolutionType.CLERICAL_DEVOTION
    )
    result = apply_action(scenario.state, action, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE)

    assert after.piety == 2
    assert any(
        event.event_type is EventType.SPECIAL_ACTIVITY_BONUS
        and dict(event.details).get("activity") == "vestry"
        for event in result.events
    )


def test_alms_house_raises_payment_ceiling_without_surcharge() -> None:
    scenario = load_scenario("scenarios/special_activity_alms_house_001.json")
    give_alms_actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    ]

    assert give_alms_actions
    assert any(
        action.alms_payment_silver + action.alms_payment_wheat == 2
        for action in give_alms_actions
    )


def test_alms_house_bonus_applies_and_emits_event() -> None:
    scenario = load_scenario("scenarios/special_activity_alms_house_001.json")
    action = next(
        candidate
        for candidate in legal_actions(scenario.state, scenario.config)
        if candidate.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and candidate.alms_payment_silver + candidate.alms_payment_wheat == 2
    )

    before = scenario.state.player_state(PlayerId.PLAYER_ONE)
    result = apply_action(scenario.state, action, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE)

    assert after.alms_position == before.alms_position + 2
    assert after.resources.silver == (
        before.resources.silver - action.alms_payment_silver
    )
    assert after.resources.wheat == (
        before.resources.wheat - action.alms_payment_wheat
    )
    assert any(
        event.event_type is EventType.SPECIAL_ACTIVITY_BONUS
        and dict(event.details).get("activity") == "alms_house"
        for event in result.events
    )


def test_alms_house_ceiling_still_requires_the_declared_payment() -> None:
    scenario = load_scenario("scenarios/special_activity_alms_house_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    reduced_resources_state = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(player_one, resources=Resources(stone=0, silver=1, wheat=0)),
    )

    give_alms_actions = [
        action
        for action in legal_actions(reduced_resources_state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    ]
    assert give_alms_actions
    assert {
        action.alms_payment_silver + action.alms_payment_wheat for action in give_alms_actions
    } == {1}


def test_special_activity_hooks_exist() -> None:
    scenario = load_scenario("scenarios/special_activity_clerical_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    assert produce_wheat_fields_bonus(player_one) == 0
    assert produce_stone_mason_bonus(player_one) == 0
    assert road_engineer_duty_value_bonus_hook(
        player_one, action_key=TurnResolutionType.BUILD_ROADS_DEFERRED.value
    ) == 0


def test_the_road_engineer_bonus_answers_to_the_resolution_that_asks_for_it() -> None:
    """The key is the resolution's own value, and the three places that name it now agree.

    IT USED TO ANSWER TO `"build_roads"`, a literal written here, in the hook, and at the single
    call site in transition.py -- which sits inside the branch for BUILD_ROADS_DEFERRED. The
    bonus was applied, because the two literals agreed with each other; they disagreed with the
    resolution around them and with the registry record in duty_enhancements.py, which has
    always said `build_roads_deferred`.

    SO THE OLD SPELLING IS ASSERTED TO GIVE NOTHING, rather than dropped. A hook that answered to
    both would keep the trap open: the point is that there is one key, and it is the one the
    runtime and the registry both already name.
    """
    scenario = load_scenario("scenarios/special_activity_clerical_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    player_with_road_engineer = replace(
        player_one,
        special_activities=player_one.special_activities.with_activity("road_engineer", True),
    )
    assert road_engineer_duty_value_bonus_hook(
        player_with_road_engineer,
        action_key=TurnResolutionType.BUILD_ROADS_DEFERRED.value,
    ) == 1
    for other in ("build_roads", "construct", "produce"):
        assert road_engineer_duty_value_bonus_hook(
            player_with_road_engineer, action_key=other
        ) == 0, "%r still buys a bonus, so there are two keys again" % other


def test_the_registry_and_the_hook_name_the_same_key() -> None:
    """Falsified by renaming one of the three and leaving the other two.

    THE REGISTRY IS METADATA AND THE HOOK IS THE RULE, which is exactly why they have to agree:
    its own docstring says the hooks remain the source of truth, so a record naming a key the
    hook refuses describes a bonus nobody can reach. All three are checked against each other --
    the enum the runtime branches on, the key the registry publishes, and the key the hook pays
    out for -- because agreeing in pairs is how they came to disagree in the first place.
    """
    from pilgrim.rules.duty_enhancements import enhancements_by_source, enhancements_for_action

    records = [e for e in enhancements_by_source("road_engineer") if e.duty == "build_roads"]
    assert len(records) == 1, "expected one Road Engineer record for build_roads"
    key = records[0].action_key
    assert key == TurnResolutionType.BUILD_ROADS_DEFERRED.value, (
        "the registry names %r and the runtime resolves %r"
        % (key, TurnResolutionType.BUILD_ROADS_DEFERRED.value))

    scenario = load_scenario("scenarios/special_activity_clerical_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    with_engineer = replace(
        player_one,
        special_activities=player_one.special_activities.with_activity("road_engineer", True),
    )
    assert road_engineer_duty_value_bonus_hook(with_engineer, action_key=key) == 1, (
        "the registry publishes action_key %r and the hook pays nothing for it" % key)

    # AND THE LOOKUP THE REGISTRY EXISTS FOR FINDS IT. enhancements_for_action is how anything
    # asks "what enhances this resolution"; a record filed under a key the runtime never uses
    # answers that question for nobody.
    found = [e.source_key for e in enhancements_for_action(key)]
    assert "road_engineer" in found, (
        "nothing looking up %r finds the Road Engineer record: %s" % (key, found))


def test_special_activity_model_rejects_non_boolean_flags() -> None:
    with pytest.raises(ValueError):
        SpecialActivities(fields=3)


def test_special_activity_model_allows_count_based_occupancy() -> None:
    activities = SpecialActivities(fields=2, vestry=1)
    assert activities.count_for("fields") == 2
    assert activities.count_for("vestry") == 1
    assert activities.count == 3


def test_fields_is_valid_special_activity_id() -> None:
    activities = SpecialActivities().with_activity("fields", True)
    assert activities.count_for("fields") == 1
