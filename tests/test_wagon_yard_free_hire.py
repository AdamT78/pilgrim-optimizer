from __future__ import annotations

from dataclasses import replace

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import BuildingActivationStep, FullTurnAction, action_summary
from pilgrim.model.enums import EventType, PlayerId, TurnResolutionType
from pilgrim.rules.transition import (
    TransitionValidationError,
    apply_action,
    apply_turn_step,
    legal_actions,
    turn_steps,
)


def _events(events, event_type):
    return [event for event in events if event.event_type is event_type]


def _wagon_actions(path: str, target: str):
    scenario = load_scenario(path)
    actions = tuple(legal_actions(scenario.state, scenario.config))
    return scenario, tuple(
        action for action in actions
        if isinstance(action, FullTurnAction)
        and action.free_hire_enabler_building_id == "wagon_yard"
        and action.free_hire_target_building_id == target
    )


def _wagon_free_activation(path: str, target: str):
    scenario = load_scenario(path)
    step = next(
        step
        for step in turn_steps(scenario.state, scenario.config)
        if isinstance(step, BuildingActivationStep) and step.building_id == target
    )
    assert step.hire_payment is None
    return scenario, apply_turn_step(scenario.state, scenario.config, step)


def _free_step(path: str, target: str):
    """The one step in this position that hires `target` and pays nothing for it."""
    scenario = load_scenario(path)
    steps = [
        step
        for step in turn_steps(scenario.state, scenario.config)
        if step.building_id == target and step.source != "own_active"
        and step.hire_payment is None
    ]
    assert steps, f"no free hire of {target} offered in {path}"
    return steps[0]


def _first(actions, predicate):
    return next(action for action in actions if predicate(action))


def test_own_active_wagon_yard_generates_market_and_opponent_free_hire_variants() -> None:
    market_scenario, market_state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_market_guild_001.json", "guild"
    )
    opponent_scenario, opponent_state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_opponent_customs_house_001.json",
        "customs_house",
    )
    market_hire = _events(market_state.turn_progress.events, EventType.BUILDING_HIRED)[0]
    assert dict(market_hire.details)["source"] == "market"
    assert dict(market_hire.details)["amount"] == 0
    assert market_scenario.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 0
    hired = _events(opponent_state.turn_progress.events, EventType.BUILDING_HIRED)[0]
    assert dict(hired.details)["source"] == "player_two"
    assert dict(hired.details)["amount"] == 0
    assert any(
        action.taxation_majority_building_id == "customs_house"
        for action in legal_actions(opponent_state, opponent_scenario.config)
        if isinstance(action, FullTurnAction)
    )


def test_wagon_yard_frees_a_hire_in_every_category_a_turn_can_reach() -> None:
    """ANY LIVE BUILDING, by the eligibility an ordinary hire already uses.

    The five below are one per way a building's ability reaches a turn: an activation (Guild), a
    pre-sow workforce move (Pulpit), a modifier (Scriptorium), a trade (Grain Store) and an
    acolyte's relocation (Dormitory). Three of those five were unreachable under the list of nine
    this replaced -- the Grain Store was named by it and still offered nothing, and neither the
    Dormitory nor any route building was named at all.

    Falsify: put the list of nine back; the Grain Store, the Dormitory and the Kogge stop being
    offered, each from a different enumerator.
    """
    for path, target in (
        ("scenarios/wagon_yard_active_free_hire_market_guild_001.json", "guild"),
        ("scenarios/wagon_yard_active_free_hire_market_pulpit_001.json", "pulpit"),
        ("scenarios/wagon_yard_active_free_hire_market_scriptorium_001.json", "scriptorium"),
        ("scenarios/wagon_yard_active_free_hire_market_bank_ordination_001.json", "bank"),
        ("scenarios/wagon_yard_active_free_hire_market_customs_house_001.json", "customs_house"),
    ):
        _scenario, state = _wagon_free_activation(path, target)
        assert target in state.turn_progress.used_buildings
        assert "wagon_yard" in state.turn_progress.used_buildings

    grain_store = _free_step(
        "scenarios/wagon_yard_active_free_hire_market_grain_store_001.json", "grain_store"
    )
    assert grain_store.hire_payment is None
    assert grain_store.source == "market"

    dormitory = _free_step(
        "scenarios/wagon_yard_active_free_hire_market_dormitory_001.json", "dormitory"
    )
    assert dormitory.hire_payment is None
    assert dormitory.source == "market"


def test_wagon_yard_works_when_merchant_is_on_taxation_or_has_no_hire_resource() -> None:
    for path, target in (
        ("scenarios/wagon_yard_active_free_hire_market_customs_house_001.json", "customs_house"),
        ("scenarios/wagon_yard_active_free_hire_opponent_scriptorium_001.json", "scriptorium"),
    ):
        _scenario, state = _wagon_free_activation(path, target)
        hired = _events(state.turn_progress.events, EventType.BUILDING_HIRED)[0]
        assert dict(hired.details)["amount"] == 0


def test_wagon_yard_free_hire_does_not_require_paid_hire_affordability() -> None:
    scenario = load_scenario("scenarios/wagon_yard_active_free_hire_market_guild_001.json")
    assert scenario.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 0
    step = _free_step("scenarios/wagon_yard_active_free_hire_market_guild_001.json", "guild")
    assert step.hire_payment is None


def test_wagon_yard_preserves_normal_paid_hire_variants_when_affordable() -> None:
    scenario = load_scenario("scenarios/wagon_yard_active_free_hire_market_guild_001.json")
    player = scenario.state.player_state(PlayerId.PLAYER_ONE)
    paid_state = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(player, resources=player.resources.add(silver=2, wheat=1)),
    )
    actions = tuple(legal_actions(paid_state, scenario.config))
    steps = [
        step
        for step in turn_steps(paid_state, scenario.config)
        if isinstance(step, BuildingActivationStep)
        and step.building_id == "guild"
        and step.source == "market"
    ]
    assert actions
    assert [step.hire_payment for step in steps if step.hire_payment is not None]
    assert [step for step in steps if step.hire_payment is None]


def test_wagon_yard_action_summary_includes_free_hire_and_target_effect() -> None:
    scenario, actions = _wagon_actions(
        "scenarios/wagon_yard_active_free_hire_market_kogge_001.json", "kogge"
    )
    assert actions
    summary = action_summary(actions[0], scenario.config)
    assert "use building: wagon_yard to hire kogge from market for free" in summary


def test_wagon_yard_opponent_free_activation_labels_opponent_source() -> None:
    scenario = load_scenario("scenarios/wagon_yard_active_free_hire_opponent_customs_house_001.json")
    step = next(
        step
        for step in turn_steps(scenario.state, scenario.config)
        if isinstance(step, BuildingActivationStep) and step.building_id == "customs_house"
    )

    assert step.source == "player_two"
    assert step.hire_payment is None


def test_wagon_yard_market_free_hire_cost_is_zero_and_effect_applies() -> None:
    scenario, state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_market_guild_001.json", "guild"
    )
    hired = _events(state.turn_progress.events, EventType.BUILDING_HIRED)[0]
    assert dict(hired.details)["amount"] == 0
    assert dict(hired.details)["payee"] == "none"
    assert state.player_state(PlayerId.PLAYER_ONE).resources == (
        scenario.state.player_state(PlayerId.PLAYER_ONE).resources
    )


def test_wagon_yard_opponent_free_hire_does_not_pay_owner() -> None:
    _scenario, state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_opponent_customs_house_001.json",
        "customs_house",
    )
    hired = _events(state.turn_progress.events, EventType.BUILDING_HIRED)[0]
    assert dict(hired.details)["payee"] == "none"
    assert dict(hired.details)["amount"] == 0


def test_wagon_yard_hire_cost_remains_zero_even_when_merchant_resource_exists() -> None:
    scenario = load_scenario("scenarios/wagon_yard_active_free_hire_market_guild_001.json")
    player = scenario.state.player_state(PlayerId.PLAYER_ONE)
    state = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(player, resources=player.resources.add(wheat=1)),
    )
    step = _first(
        [
            candidate
            for candidate in turn_steps(state, scenario.config)
            if isinstance(candidate, BuildingActivationStep) and candidate.building_id == "guild"
        ],
        lambda candidate: candidate.hire_payment is None,
    )
    after = apply_turn_step(state, scenario.config, step)
    assert after.player_state(PlayerId.PLAYER_ONE).resources.wheat == player.resources.wheat + 1


def test_wagon_yard_keeps_non_conversion_target_effects() -> None:
    _scenario, guild_state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_market_guild_001.json", "guild"
    )
    assert "guild" in guild_state.turn_progress.used_buildings
    _scenario, pulpit_state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_market_pulpit_001.json", "pulpit"
    )
    assert "pulpit" in pulpit_state.turn_progress.used_buildings
    for path, target in (
        ("scenarios/wagon_yard_active_free_hire_market_scriptorium_001.json", "scriptorium"),
        ("scenarios/wagon_yard_active_free_hire_market_customs_house_001.json", "customs_house"),
    ):
        _scenario, state = _wagon_free_activation(path, target)
        assert target in state.turn_progress.used_buildings


def test_wagon_yard_hiring_the_guild_moves_the_merchant_in_the_same_step() -> None:
    """THE FREE HIRE OF THE GUILD IS THE GUILD'S ACTIVATION, and so it moves the Merchant.

    This used to assert the opposite -- that the hire and the activation were two separate things
    and the free one did not move anything. Both halves of that have since been answered: hiring
    the Guild moves the Merchant (the Guild's hire rides its activation step), and the free hire
    is a payment option on the same step rather than a field on the turn. There is no longer a
    position in which the Guild is free-hired and not activated.

    Falsify: drop the activation from the step and the Merchant stays put.
    """
    scenario, state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_market_guild_001.json", "guild"
    )
    hired = dict(_events(state.turn_progress.events, EventType.BUILDING_HIRED)[0].details)
    assert hired["building_id"] == "guild"
    assert hired["amount"] == 0
    assert state.merchant_board_position != scenario.state.merchant_board_position
    assert any(
        dict(event.details).get("building") == "guild"
        for event in _events(state.turn_progress.events, EventType.BUILDING_BONUS)
    )


def test_wagon_yard_pulpit_and_customs_house_effects_resolve() -> None:
    _scenario, pulpit_state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_market_pulpit_001.json", "pulpit"
    )
    pulpit_hire = _events(pulpit_state.turn_progress.events, EventType.BUILDING_HIRED)[0]
    assert _events(pulpit_state.turn_progress.events, EventType.WORKFORCE_MOVE)
    assert dict(pulpit_hire.details)["amount"] == 0
    assert dict(pulpit_hire.details)["payee"] == "none"

    scenario, customs_state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_market_customs_house_001.json", "customs_house"
    )
    action = next(
        action
        for action in legal_actions(customs_state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is TurnResolutionType.TAXATION
        and action.taxation_majority_building_id == "customs_house"
    )
    result = apply_action(customs_state, action, scenario.config)
    assert dict(_events(result.events, EventType.DUTY_RESOLUTION)[0].details)["strength"] == "majority"


def test_wagon_yard_scriptorium_and_customs_house_effects_resolve() -> None:
    scriptorium, scriptorium_state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_market_scriptorium_001.json", "scriptorium"
    )
    scriptorium_action = next(
        action
        for action in legal_actions(scriptorium_state, scriptorium.config)
        if isinstance(action, FullTurnAction) and action.effective_acolyte_building_id == "scriptorium"
    )
    scriptorium_result = apply_action(scriptorium_state, scriptorium_action, scriptorium.config)
    assert any(
        dict(event.details).get("building") == "scriptorium"
        for event in _events(scriptorium_result.events, EventType.BUILDING_BONUS)
    )

    customs, customs_state = _wagon_free_activation(
        "scenarios/wagon_yard_active_free_hire_market_customs_house_001.json", "customs_house"
    )
    customs_action = _first(
        [
            action
            for action in legal_actions(customs_state, customs.config)
            if isinstance(action, FullTurnAction)
        ],
        lambda action: action.resolution is TurnResolutionType.TAXATION
        and action.taxation_majority_building_id == "customs_house",
    )
    customs_result = apply_action(customs_state, customs_action, customs.config)
    assert any(
        dict(event.details).get("building") == "customs_house"
        for event in _events(customs_result.events, EventType.BUILDING_BONUS)
    )


def test_blocked_wagon_sources_produce_no_wagon_actions() -> None:
    for path in (
        "scenarios/wagon_yard_market_not_hireable_001.json",
        "scenarios/wagon_yard_opponent_not_hireable_001.json",
        "scenarios/wagon_yard_donated_no_modifier_001.json",
        "scenarios/wagon_yard_not_live_no_modifier_001.json",
        "scenarios/wagon_yard_no_live_target_no_modifier_001.json",
        "scenarios/wagon_yard_cannot_target_self_001.json",
    ):
        scenario = load_scenario(path)
        assert not any(
            isinstance(action, FullTurnAction)
            and action.free_hire_enabler_building_id == "wagon_yard"
            for action in legal_actions(scenario.state, scenario.config)
        )


def test_invalid_wagon_yard_target_is_rejected_without_conversion_fields() -> None:
    scenario = load_scenario("scenarios/wagon_yard_market_not_hireable_001.json")
    action = next(action for action in legal_actions(scenario.state, scenario.config)
                  if isinstance(action, FullTurnAction) and action.resolution is TurnResolutionType.TITHE)
    invalid = replace(
        action,
        free_hire_enabler_building_id="wagon_yard",
        free_hire_target_building_id="wagon_yard",
        free_hire_target_building_source="market",
    )
    with pytest.raises(TransitionValidationError):
        apply_action(scenario.state, invalid, scenario.config)


def test_apply_rejects_unavailable_free_hire_target_and_own_source() -> None:
    scenario = load_scenario("scenarios/wagon_yard_no_live_target_no_modifier_001.json")
    action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction) and action.resolution is TurnResolutionType.TITHE
    )
    unavailable = replace(
        action,
        free_hire_enabler_building_id="wagon_yard",
        free_hire_target_building_id="brewery",
        free_hire_target_building_source="market",
    )
    own_source = replace(unavailable, free_hire_target_building_source="player_one")
    with pytest.raises(
        TransitionValidationError,
        match="Wagon Yard free-hire target source is unavailable in current state",
    ):
        apply_action(scenario.state, unavailable, scenario.config)
    with pytest.raises(
        TransitionValidationError,
        match="Wagon Yard free-hire target source cannot be own active building",
    ):
        apply_action(scenario.state, own_source, scenario.config)


def test_the_free_hire_is_one_per_turn_and_taking_it_spends_the_wagon_yard() -> None:
    """ONE FREE HIRE, AND THE TURN THAT TAKES IT HAS NONE LEFT.

    The card gives one hire for no fee and a seat has one turn per round, so per turn and per
    round are the same count. The engine did not keep it: it offered the free hire from the
    Wagon Yard's own-active source alone, which does not change when the hire is taken, so a seat
    could free-hire the Pulpit and then free-hire the Scriptorium and the Customs House in the
    same turn. Taking it now records the Wagon Yard as used, and `used_buildings` is what closes
    the offer.

    Falsify: stop recording the Wagon Yard in `_buildings_spent_by_step` and three free hires
    stand where one should.
    """
    scenario = load_scenario("scenarios/wagon_yard_active_free_hire_is_one_per_turn_001.json")
    offered = {
        step.building_id
        for step in turn_steps(scenario.state, scenario.config)
        if step.hire_payment is None and step.source == "market"
    }
    assert offered == {"pulpit", "scriptorium", "customs_house"}

    first = _free_step(
        "scenarios/wagon_yard_active_free_hire_is_one_per_turn_001.json", "pulpit"
    )
    after = apply_turn_step(scenario.state, scenario.config, first)
    assert "wagon_yard" in after.turn_progress.used_buildings
    assert turn_steps(after, scenario.config) == ()


def test_a_free_hire_stands_beside_the_paid_hires_rather_than_replacing_them() -> None:
    """A HIRE THE WAGON YARD SETTLES IS ONE WAY OF PAYING, not the only way on offer.

    The free hire used to be written into each enumerator by a branch that returned the free step
    INSTEAD of the paid ones, so a seat holding both silver and an unspent Wagon Yard was never
    offered the paid hire at all -- it could not pay for one building and free-hire another,
    because the first hire it took always spent the Wagon Yard. Both are offered now and the
    player chooses.

    Falsify: return the free variant in place of the paid ones and each building is offered once.
    """
    scenario = load_scenario("scenarios/wagon_yard_active_free_hire_beside_a_paid_hire_001.json")
    steps = turn_steps(scenario.state, scenario.config)
    for building_id in ("pulpit", "scriptorium", "customs_house"):
        payments = {
            step.hire_payment for step in steps if step.building_id == building_id
        }
        assert None in payments, f"{building_id} offers no free hire"
        assert payments - {None}, f"{building_id} offers no paid hire"


def test_the_window_belongs_to_the_target_whatever_paid_for_the_hire() -> None:
    """THE RULE THE TRIPWIRE IN test_window_buildings.py WAS STANDING IN FOR.

    The Dormitory acts at the start of a turn and the Library at the end; neither window moves
    because the Wagon Yard paid instead of a wheat. Both are reached through the same enumerators
    as any other hire of them, and `turn_steps` is what splits the two windows -- which is why a
    free hire cannot widen one.

    Falsify: offer the free hire from a branch of its own and the split stops applying to it.
    """
    dormitory_scenario = load_scenario(
        "scenarios/wagon_yard_active_free_hire_market_dormitory_001.json"
    )
    before = turn_steps(dormitory_scenario.state, dormitory_scenario.config)
    assert {step.building_id for step in before} == {"dormitory"}
    assert all(step.hire_payment is None for step in before)

    library_scenario = load_scenario(
        "scenarios/wagon_yard_active_free_hire_market_library_001.json"
    )
    assert turn_steps(library_scenario.state, library_scenario.config) == ()
    action = next(
        action
        for action in legal_actions(library_scenario.state, library_scenario.config)
        if isinstance(action, FullTurnAction)
    )
    resolved = apply_action(library_scenario.state, action, library_scenario.config).state
    assert resolved.turn_progress.resolution_committed
    after = turn_steps(resolved, library_scenario.config)
    assert {step.building_id for step in after} == {"library"}
    assert all(step.hire_payment is None for step in after)


def test_a_route_building_can_be_free_hired_and_the_action_carries_it() -> None:
    """A HIRE THE ACTION CARRIES, which the list of nine never reached.

    The Kogge is hired for the sow, so its hire lives on the turn rather than on a step before
    it. The action records which hire the Wagon Yard settled and pays nothing: the seat below
    holds no resource at all and still reverses the City spokes.

    Falsify: charge the freed route source and the seat cannot afford the turn.
    """
    scenario, actions = _wagon_actions(
        "scenarios/wagon_yard_active_free_hire_market_kogge_001.json", "kogge"
    )
    assert actions
    assert {action.free_hire_target_building_source for action in actions} == {"market"}
    assert all(action.hire_payments == () for action in actions)
    before = scenario.state.player_state(PlayerId.PLAYER_ONE).resources
    assert (before.stone, before.silver, before.wheat) == (0, 0, 0)

    result = apply_action(scenario.state, actions[0], scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE).resources
    assert (after.stone, after.silver, after.wheat) == (0, 0, 0)
    assert {"kogge", "wagon_yard"} <= set(result.state.turn_progress.used_buildings)


def test_a_paid_route_hire_survives_beside_the_free_one() -> None:
    """THE SAME CLAIM AS THE STEPS, on the side of the turn that carries its own hires.

    Falsify: offer the free route variant in place of the paid one and the paid action goes.
    """
    scenario = load_scenario(
        "scenarios/wagon_yard_active_free_or_paid_hire_market_kogge_001.json"
    )
    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction) and action.sow_route_building_id == "kogge"
    ]
    assert [action for action in actions if action.free_hire_target_building_id == "kogge"]
    assert [action for action in actions if action.free_hire_target_building_id is None]
