from __future__ import annotations

from dataclasses import replace

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import BuildingActivationStep, FullTurnAction
from pilgrim.rules.buildings import hire_windows_for
from pilgrim.model.enums import EventType, PlayerId
from pilgrim.rules.transition import apply_action, apply_turn_step, legal_actions, turn_steps


def _activation_step(state, config, building_id: str) -> BuildingActivationStep:
    return next(
        step
        for step in turn_steps(state, config)
        if isinstance(step, BuildingActivationStep) and step.building_id == building_id
    )


def _building_hires(state):
    return [event for event in state.turn_progress.events if event.event_type is EventType.BUILDING_HIRED]


def _assert_opponent_hire_payment(before, after, *, building_id: str) -> None:
    event = next(event for event in _building_hires(after) if dict(event.details)["building_id"] == building_id)
    details = dict(event.details)
    assert details["payee"] == "player_two"
    resource = details["resource"]
    assert getattr(after.player_state(PlayerId.PLAYER_TWO).resources, resource) == (
        getattr(before.player_state(PlayerId.PLAYER_TWO).resources, resource) + 1
    )


def _assert_market_hire_pays_bank(after, *, building_id: str) -> None:
    event = next(event for event in _building_hires(after) if dict(event.details)["building_id"] == building_id)
    details = dict(event.details)
    assert details["source"] == "market"
    assert details["payee"] == "bank"


def _pre_resolution_state(scenario):
    return replace(
        scenario.state,
        turn_progress=replace(scenario.state.turn_progress, resolution_committed=True),
    )


def test_hired_scriptorium_only_changes_actions_after_its_step() -> None:
    scenario = load_scenario("scenarios/scriptorium_hire_opponent_majority_selected_duty_001.json")

    assert not any(
        action.effective_acolyte_building_id == "scriptorium"
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    )

    after = apply_turn_step(
        scenario.state,
        scenario.config,
        _activation_step(scenario.state, scenario.config, "scriptorium"),
    )
    enabled = [
        action
        for action in legal_actions(after, scenario.config)
        if isinstance(action, FullTurnAction) and action.effective_acolyte_building_id == "scriptorium"
    ]
    assert enabled
    assert all(action.effective_acolyte_building_source is None for action in enabled)


def test_hired_scriptorium_pays_its_opponent_and_market_sources() -> None:
    opponent = load_scenario("scenarios/scriptorium_hire_opponent_majority_selected_duty_001.json")
    after_opponent = apply_turn_step(
        opponent.state,
        opponent.config,
        _activation_step(opponent.state, opponent.config, "scriptorium"),
    )
    _assert_opponent_hire_payment(opponent.state, after_opponent, building_id="scriptorium")

    market = load_scenario("scenarios/scriptorium_hire_market_majority_selected_duty_001.json")
    after_market = apply_turn_step(
        market.state,
        market.config,
        _activation_step(market.state, market.config, "scriptorium"),
    )
    _assert_market_hire_pays_bank(after_market, building_id="scriptorium")


def test_owned_scriptorium_is_free_immediate_and_step_free() -> None:
    scenario = load_scenario("scenarios/scriptorium_active_majority_selected_duty_001.json")

    assert not [step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "scriptorium"]
    assert any(
        action.effective_acolyte_building_id == "scriptorium"
        and action.effective_acolyte_building_source == "own_active"
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    )


def test_unaffordable_scriptorium_hire_is_not_offered() -> None:
    scenario = load_scenario("scenarios/scriptorium_insufficient_hire_resource_001.json")

    assert not [step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "scriptorium"]


def test_scriptorium_hire_window_closes_after_resolution() -> None:
    scenario = load_scenario("scenarios/scriptorium_hire_opponent_majority_selected_duty_001.json")

    assert not [step for step in turn_steps(_pre_resolution_state(scenario), scenario.config) if step.building_id == "scriptorium"]


def test_hired_customs_house_only_changes_actions_after_its_step() -> None:
    scenario = load_scenario("scenarios/customs_house_hire_opponent_taxation_majority_001.json")

    assert not any(
        action.taxation_majority_building_id == "customs_house"
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    )

    after = apply_turn_step(
        scenario.state,
        scenario.config,
        _activation_step(scenario.state, scenario.config, "customs_house"),
    )
    enabled = [
        action
        for action in legal_actions(after, scenario.config)
        if isinstance(action, FullTurnAction) and action.taxation_majority_building_id == "customs_house"
    ]
    assert enabled
    assert all(action.taxation_majority_building_source is None for action in enabled)


def test_hired_customs_house_pays_its_opponent_and_market_sources() -> None:
    opponent = load_scenario("scenarios/customs_house_hire_opponent_taxation_majority_001.json")
    after_opponent = apply_turn_step(
        opponent.state,
        opponent.config,
        _activation_step(opponent.state, opponent.config, "customs_house"),
    )
    _assert_opponent_hire_payment(opponent.state, after_opponent, building_id="customs_house")

    market = load_scenario("scenarios/customs_house_hire_market_taxation_majority_001.json")
    after_market = apply_turn_step(
        market.state,
        market.config,
        _activation_step(market.state, market.config, "customs_house"),
    )
    _assert_market_hire_pays_bank(after_market, building_id="customs_house")


def test_owned_customs_house_is_free_immediate_and_step_free() -> None:
    scenario = load_scenario("scenarios/customs_house_active_taxation_majority_001.json")

    assert not [step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "customs_house"]
    assert any(
        action.taxation_majority_building_id == "customs_house"
        and action.taxation_majority_building_source == "own_active"
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    )


def test_unaffordable_customs_house_hire_is_not_offered() -> None:
    scenario = load_scenario("scenarios/customs_house_insufficient_hire_resource_001.json")

    assert not [step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "customs_house"]


def test_customs_house_hire_window_closes_after_resolution() -> None:
    scenario = load_scenario("scenarios/customs_house_hire_opponent_taxation_majority_001.json")

    assert not [step for step in turn_steps(_pre_resolution_state(scenario), scenario.config) if step.building_id == "customs_house"]


def test_paid_bank_hire_is_carried_by_the_substitution_action() -> None:
    scenario = load_scenario("scenarios/bank_hire_opponent_ordination_001.json")

    assert not [step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "bank"]
    enabled = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction) and action.bank_payment_building_id == "bank"
    ]
    assert enabled
    assert all(action.bank_payment_building_source == "player_two" for action in enabled)
    assert all(dict(action.hire_payments) == {"bank": "silver"} for action in enabled)


def test_paid_bank_hire_pays_its_opponent_and_market_sources_on_the_action() -> None:
    opponent = load_scenario("scenarios/bank_hire_opponent_ordination_001.json")
    opponent_action = next(
        action
        for action in legal_actions(opponent.state, opponent.config)
        if isinstance(action, FullTurnAction)
        and action.bank_payment_building_id == "bank"
        and action.bank_payment_building_source == "player_two"
    )
    after_opponent = apply_action(opponent.state, opponent_action, opponent.config).state
    _assert_opponent_hire_payment(opponent.state, after_opponent, building_id="bank")

    market = load_scenario("scenarios/bank_hire_market_ordination_001.json")
    market_action = next(
        action
        for action in legal_actions(market.state, market.config)
        if isinstance(action, FullTurnAction)
        and action.bank_payment_building_id == "bank"
        and action.bank_payment_building_source == "market"
    )
    after_market = apply_action(market.state, market_action, market.config).state
    _assert_market_hire_pays_bank(after_market, building_id="bank")


def test_free_wagon_yard_bank_hire_remains_a_step() -> None:
    scenario = load_scenario(
        "scenarios/wagon_yard_active_free_hire_market_bank_ordination_001.json"
    )

    step = _activation_step(scenario.state, scenario.config, "bank")
    assert step.source == "market"
    assert step.hire_payment is None


def test_owned_bank_is_free_immediate_and_step_free() -> None:
    scenario = load_scenario("scenarios/bank_active_ordination_substitution_001.json")

    assert not [
        step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "bank"
    ]
    assert any(
        action.bank_payment_building_id == "bank"
        and action.bank_payment_building_source == "own_active"
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    )


def test_unaffordable_paid_bank_hire_is_not_offered() -> None:
    scenario = load_scenario("scenarios/bank_hire_opponent_ordination_001.json")
    player = scenario.state.player_state(PlayerId.PLAYER_ONE)
    without_silver = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(player, resources=replace(player.resources, silver=0)),
    )

    assert not [
        step for step in turn_steps(without_silver, scenario.config) if step.building_id == "bank"
    ]
    assert not any(
        isinstance(action, FullTurnAction) and action.bank_payment_building_source == "player_two"
        for action in legal_actions(without_silver, scenario.config)
    )


def test_paid_bank_hire_window_closes_after_resolution() -> None:
    scenario = load_scenario("scenarios/bank_hire_opponent_ordination_001.json")

    state = _pre_resolution_state(scenario)
    assert not [step for step in turn_steps(state, scenario.config) if step.building_id == "bank"]
    assert not any(
        isinstance(action, FullTurnAction) and action.bank_payment_building_source == "player_two"
        for action in legal_actions(state, scenario.config)
    )


def test_paid_bank_hire_pays_first_then_changes_the_later_transaction() -> None:
    scenario = load_scenario("scenarios/bank_hire_opponent_ordination_001.json")
    action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.bank_payment_building_id == "bank"
        and action.bank_payment_building_source == "player_two"
        and action.bank_payment_replaced_resource == "wheat"
    )
    result = apply_action(scenario.state, action, scenario.config)
    events = _building_hires(result.state)

    assert dict(events[0].details)["building_id"] == "bank"
    assert dict(events[0].details)["payee"] == "player_two"
    assert any(
        dict(event.details).get("building") == "bank"
        and dict(event.details).get("action") == "payment_substitution"
        for event in result.events
    )


def test_a_wagon_yard_cannot_be_hired_from_a_market_or_from_a_player() -> None:
    """REWRITTEN. These two guards pinned the hire this change removes.

    THEY SAID IT WELL AND THE RULE WENT. One held that a hired Wagon Yard grants its free hires
    only after its own step is taken, one that the hire pays its market or its opponent like any
    other, and a third that the hire is paid BEFORE the free hire it enables -- an ordering with
    nothing left to order. All three were true of a move nobody should ever make: you paid to hire
    the building whose effect is not paying for a building, and whatever it then freed could have
    been paid for directly at the same price.

    SO THERE IS NO STEP AND NO WINDOW. `NOT_HIRED_AT_ALL` is the rule and this is it from the
    outside: in a position where an opponent owns one and in a position where one sits in the
    market, nothing offers it, nothing frees anything, and the Wagon Yard is in none of the
    turn's three hire moments.

    Falsify: offer its hire again from either source; put it back in a window; let a seat who does
    not own one free a hire with it.
    """
    for path in (
        "scenarios/wagon_yard_hire_opponent_free_hire_market_scriptorium_001.json",
        "scenarios/wagon_yard_market_not_hireable_001.json",
    ):
        scenario = load_scenario(path)
        offered = [
            step for step in turn_steps(scenario.state, scenario.config)
            if step.building_id == "wagon_yard"
        ]
        assert not offered, "%s still offers the Wagon Yard as a step: %s" % (path, offered)
        assert not any(
            action.free_hire_enabler_building_id == "wagon_yard"
            for action in legal_actions(scenario.state, scenario.config)
            if isinstance(action, FullTurnAction)
        ), "%s frees a hire with a Wagon Yard the acting seat does not own" % path

    assert hire_windows_for("wagon_yard") == (), (
        "the Wagon Yard is back in a hire window, so a board would offer the press again")


def test_owned_wagon_yard_is_free_immediate_and_step_free() -> None:
    scenario = load_scenario("scenarios/wagon_yard_active_free_hire_market_scriptorium_001.json")

    assert not [step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "wagon_yard"]
    step = _activation_step(scenario.state, scenario.config, "scriptorium")

    assert step.hire_payment is None
    after = apply_turn_step(scenario.state, scenario.config, step)
    assert any(
        action.effective_acolyte_building_id == "scriptorium"
        for action in legal_actions(after, scenario.config)
        if isinstance(action, FullTurnAction)
    )


def test_unaffordable_wagon_yard_hire_is_not_offered() -> None:
    scenario = load_scenario("scenarios/wagon_yard_hire_opponent_free_hire_market_scriptorium_001.json")
    player = scenario.state.player_state(PlayerId.PLAYER_ONE)
    without_wheat = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(player, resources=replace(player.resources, wheat=0)),
    )

    assert not [step for step in turn_steps(without_wheat, scenario.config) if step.building_id == "wagon_yard"]


def test_wagon_yard_hire_window_closes_after_resolution() -> None:
    scenario = load_scenario("scenarios/wagon_yard_hire_opponent_free_hire_market_scriptorium_001.json")

    assert not [step for step in turn_steps(_pre_resolution_state(scenario), scenario.config) if step.building_id == "wagon_yard"]


