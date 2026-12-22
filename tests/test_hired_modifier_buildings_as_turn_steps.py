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


def test_a_paid_bank_hire_is_a_committed_step_like_every_other_modifier_hire() -> None:
    """REWRITTEN. These two guards pinned the inline hire this change removes.

    THEY SAID IT WELL AND THE SHAPE WENT. One held that a paid Bank hire is carried by the action
    that spends its substitution, the other that the hire pays its market or its opponent from
    that same action. Both were true while the only thing a hired Bank could pay for was the
    costs of the action that hired it, which is what made the inline form the only way in.

    ITS SILVER SETTLES HIRE FEES NOW, in every window, including fees owed before an action
    exists -- so the hire had to be reachable earlier than an action, and two ways into one
    building would have been two spellings of one turn. The step is the one that was kept, and
    this is the same claim read off it: the hire is offered with its price, it pays whoever owns
    the building, and the substitution is on the other side of it.

    Falsify: offer the inline hire again; let an action name a market or an opponent as the
    source of a Bank it did not hire; take the substitution without taking the step.
    """
    opponent = load_scenario("scenarios/bank_hire_opponent_ordination_001.json")
    opponent_step = _activation_step(opponent.state, opponent.config, "bank")
    assert (opponent_step.source, opponent_step.hire_payment) == ("player_two", "silver")
    after_opponent = apply_turn_step(opponent.state, opponent.config, opponent_step)
    _assert_opponent_hire_payment(opponent.state, after_opponent, building_id="bank")

    market = load_scenario("scenarios/bank_hire_market_ordination_001.json")
    market_step = _activation_step(market.state, market.config, "bank")
    assert (market_step.source, market_step.hire_payment) == ("market", "silver")
    after_market = apply_turn_step(market.state, market.config, market_step)
    _assert_market_hire_pays_bank(after_market, building_id="bank")

    # NOTHING AT THE ROOT NAMES A BANK IT HAS NOT GOT. An action may still spend a substitution,
    # and it says so by naming no source for the Bank -- which is how it says the step paid.
    assert not [
        action
        for action in legal_actions(opponent.state, opponent.config)
        if isinstance(action, FullTurnAction) and action.bank_payment_building_id is not None
    ]
    enabled = [
        action
        for action in legal_actions(after_opponent, opponent.config)
        if isinstance(action, FullTurnAction) and action.bank_payment_building_id == "bank"
    ]
    assert enabled
    assert all(action.bank_payment_building_source is None for action in enabled)
    assert all(action.hire_payments == () for action in enabled)


def test_a_paid_bank_hire_pays_first_then_changes_the_later_transaction() -> None:
    """The hire is settled by its step, and the substitution it bought lands on the action."""
    scenario = load_scenario("scenarios/bank_hire_opponent_ordination_001.json")
    step = _activation_step(scenario.state, scenario.config, "bank")
    state_after_hire = apply_turn_step(scenario.state, scenario.config, step)

    hire_events = _building_hires(state_after_hire)
    assert dict(hire_events[0].details)["building_id"] == "bank"
    assert dict(hire_events[0].details)["payee"] == "player_two"

    action = next(
        action
        for action in legal_actions(state_after_hire, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.bank_payment_building_id == "bank"
        and action.bank_payment_replaced_resource == "wheat"
    )
    result = apply_action(state_after_hire, action, scenario.config)

    assert any(
        dict(event.details).get("building") == "bank"
        and dict(event.details).get("action") == "payment_substitution"
        for event in result.events
    )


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


def test_the_paid_bank_hire_window_stays_open_after_resolution() -> None:
    """REWRITTEN. This guard said the window closed, and the window is the Bank's own.

    IT WAS TRUE OF EVERY MODIFIER AND IT IS STILL TRUE OF THE OTHER TWO. A Scriptorium or a
    Customs House changes how a duty action is read, so hiring one after that action is resolved
    buys a reading of something already read. The Bank reads nothing: it pays, and a fee can
    still be owed at the end of a turn -- the Guild's and the Library's are the two.

    SO THE REFUSAL IS BY WINDOW NOW RATHER THAN BY RESOLUTION, and the Bank is named in the
    end-of-turn window. What closes after resolution is the SUBSTITUTION ON A DUTY'S OWN COSTS,
    which this still asks for: those costs are settled, so no action offers it.

    Falsify: take the Bank out of `HIRE_WINDOW_END_OF_TURN`, or refuse every modifier hire after
    resolution again, and the step below stops being offered.
    """
    scenario = load_scenario("scenarios/bank_hire_opponent_ordination_001.json")
    state = _pre_resolution_state(scenario)

    bank_steps = [
        step for step in turn_steps(state, scenario.config) if step.building_id == "bank"
    ]
    assert [(step.source, step.hire_payment) for step in bank_steps] == [
        ("player_two", "silver")
    ]
    assert not [
        step
        for step in turn_steps(state, scenario.config)
        if step.building_id in {"scriptorium", "customs_house"}
    ]
    assert not any(
        isinstance(action, FullTurnAction) and action.bank_payment_building_id is not None
        for action in legal_actions(state, scenario.config)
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


