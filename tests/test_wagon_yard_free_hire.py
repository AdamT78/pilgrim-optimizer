from __future__ import annotations

from dataclasses import replace

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.rules.buildings import HIRE_WINDOW_BUILDING_IDS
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


def _free_hire_targets_in(state, config) -> set[str]:
    """Every building this position offers to hire for nothing, by either route."""
    reached = set()
    actions = [
        action for action in legal_actions(state, config) if isinstance(action, FullTurnAction)
    ]
    for action in actions:
        if action.free_hire_target_building_id is not None:
            reached.add(action.free_hire_target_building_id)
    states = [state]
    if actions:
        # AND THE END-OF-TURN WINDOW IS BEHIND A COMMITTED TURN. The Library is hired after the
        # duty action, so a position that never resolves one cannot be asked about it.
        states.append(apply_action(state, actions[0], config).state)
    for walked in states:
        for step in turn_steps(walked, config):
            if step.source != "own_active" and step.hire_payment is None:
                reached.add(step.building_id)
    return reached


def _position_with(scenario, *, building_id: str, merchant: int, mancala: tuple[int, ...]):
    """The Kogge fixture's seat, with one building on the market instead and no silver to spend.

    The state is rebuilt rather than written to a file: a scenario carries relative paths to the
    tree's setup and board, and a copy written anywhere else stops finding them.
    """
    state = scenario.state
    seat = state.player_state(PlayerId.PLAYER_ONE)
    workforce = replace(seat.workforce, mancala=tuple(mancala), village=8)
    # Stock enough to TRADE with, and no silver, so every hire on offer is one the seat could not
    # pay for: the Grain Store has no conversion to offer until there is wheat to sell.
    resources = replace(seat.resources, stone=3, silver=0, wheat=3)
    return replace(
        state.with_player_state(
            PlayerId.PLAYER_ONE,
            replace(seat, workforce=workforce, resources=resources),
        ),
        building_market=(building_id,),
        building_availability=((building_id, 2),),
        merchant_board_position=merchant,
    )


def _state_with_a_wagon_yard(scenario):
    """One committed position, with a Wagon Yard put on the acting seat's board."""
    state = scenario.state
    seat = state.player_state(PlayerId.PLAYER_ONE)
    slots = replace(
        seat.player_board_slots,
        active_buildings=(*seat.player_board_slots.active_buildings, "wagon_yard"),
    )
    return state.with_player_state(
        PlayerId.PLAYER_ONE, replace(seat, player_board_slots=slots)
    )


def test_the_free_hire_reaches_every_building_a_turn_can_hire() -> None:
    """THE CARD'S OWN CLAIM, ASKED OF THE WHOLE CATALOGUE.

    "Hire any live building for no fee" is a claim about every building a turn can hire, and it
    has been wrong twice in the same way: a hand-kept list of nine reached five, and widening it
    through `_hire_payment_states` reached fourteen -- because the seven buildings an action
    carries on `hired_building_id` are enumerated as payment OPTIONS rather than as payment
    states, and that second shape was not asked. Each time the gap was invisible because every
    guard named buildings that worked.

    SO THIS ONE NAMES THE CATALOGUE INSTEAD. The hireable set is read from
    `HIRE_WINDOW_BUILDING_IDS` rather than typed here, so a building added to a window and not to
    the free hire fails this the day it arrives.

    THE THREE THAT ARE NOT REACHED ARE NAMED AND EACH HAS A REASON. The Confession Box is hired
    outside a turn (`HIRED_OUTSIDE_A_TURN`) and the Wagon Yard cannot free its own hire
    (`NOT_HIRED_AT_ALL`); neither is in a hire window, so neither is in the set below. The
    Reliquary IS in one, and is subtracted here because its effect is `deferred`: no turn and no
    step reaches it whoever pays, so there is nothing for a free hire to reach either. That
    subtraction is read from the catalogue rather than typed, so it goes away by itself the day
    the Reliquary is implemented -- and this guard then asks for it.

    Falsify: take any one enumerator off the free variant -- the duty-action options, the route
    sources, the committed steps -- and the buildings it reaches drop out.
    """
    template = load_scenario("scenarios/wagon_yard_active_free_hire_market_kogge_001.json")
    deferred = {
        building.id
        for building in template.config.buildings.catalogue
        if getattr(building, "effect_status", "") == "deferred"
    }
    assert deferred, "nothing in the catalogue is deferred; this subtraction guards nothing"
    hireable = set().union(*HIRE_WINDOW_BUILDING_IDS.values()) - deferred
    reached: set[str] = set()
    for building_id in sorted(hireable):
        for merchant in (1, 2, 3, 4, 5):
            for mancala in ((1, 0, 0, 0, 0, 0, 0, 0, 0), (0, 1, 0, 0, 0, 0, 0, 0, 0)):
                if building_id in reached:
                    continue
                state = _position_with(
                    template,
                    building_id=building_id,
                    merchant=merchant,
                    mancala=mancala,
                )
                reached |= _free_hire_targets_in(state, template.config) & hireable

    # THE ALLOCATION'S OWN TWO are reached on an Allocation and nowhere else, so they are asked
    # for on the positions written for them rather than on a market of one.
    for name in (
        "allocation_hire_infirmary_insufficient_resource_001",
        "allocation_hire_infirmary_chapter_house_bank_001",
    ):
        scenario = load_scenario(f"scenarios/{name}.json")
        reached |= (
            _free_hire_targets_in(_state_with_a_wagon_yard(scenario), scenario.config)
            & hireable
        )

    assert reached == hireable, f"the free hire does not reach {sorted(hireable - reached)}"


def _unpaid_hires(action: FullTurnAction) -> tuple[str, ...]:
    """Buildings this action says it hired and recorded no payment for."""
    declared = (
        (action.hired_building_id, action.hired_building_source),
        (action.sow_route_building_id, action.sow_route_building_source),
        (action.sow_route_secondary_building_id, action.sow_route_secondary_building_source),
    )
    paid = dict(action.hire_payments)
    return tuple(
        building_id
        for building_id, source_label in declared
        if building_id is not None
        and source_label is not None
        and source_label != "own_active"
        and building_id not in paid
    )


def test_one_turn_takes_the_free_hire_on_the_sow_or_on_the_duty_action_and_not_both() -> None:
    """ONE FREE HIRE PER TURN, ACROSS THE WHOLE OF A TURN rather than inside each enumerator.

    A turn asks for hires in several places: the sow's routes first, then the duty action's own.
    Each asks whether the free hire is still to be had, so taking it has to be visible to the next
    question. The position below puts the Cloisters and a Chapel on the market with nothing to pay
    either with, so the seat may free-hire one and only one -- and which one is a real choice,
    because the Cloisters lets the sow skip a place and the Chapel adds to a Devotion.

    WITHOUT THE RECORD THIS IS NOT A WRONG ANSWER BUT A CRASH. The action naming two free hires
    is refused by `_with_hire_payment_for_source`, which raises rather than returning, so the
    whole position stops enumerating. That is the shape the defect took when it was found.

    Falsify: hand the free variant back with the state untouched instead of with the Wagon Yard
    spent, and enumerating this position raises.
    """
    scenario = load_scenario("scenarios/wagon_yard_active_free_hire_sow_or_duty_001.json")
    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    ]
    assert actions

    free_targets = {
        action.free_hire_target_building_id
        for action in actions
        if action.free_hire_target_building_id is not None
    }
    assert free_targets == {"cloisters", "chapel"}, free_targets

    for action in actions:
        assert len(_unpaid_hires(action)) <= 1, _unpaid_hires(action)
        if action.free_hire_target_building_id is not None:
            assert _unpaid_hires(action) == (action.free_hire_target_building_id,)


def test_a_free_hire_is_not_subtracted_from_what_the_turn_can_afford() -> None:
    """THE PRICE GOES WITH THE REFUSAL, which is what "for no fee" has to mean to a turn.

    The seat below holds one wheat and faces a Give Alms that wants it. The Mill is on the market
    and the Merchant prices it in wheat, so the paid hire asks for a second wheat the seat does
    not have -- and without a Wagon Yard this position offers no Mill turn at all. The free hire
    asks for nothing, so the wheat goes into the alms and the Mill still stands.

    IT WAS A JOINT QUESTION AND THAT IS WHY IT COULD GO WRONG. The hire's cost used to be added
    to the duty's before asking whether the seat could pay, and a source with no resource read
    as one that could not be paid for -- true of a hire the payer settles, exactly wrong for one
    they do not. The hire is settled first now and the alms asked of the position it leaves, and
    a hire the Wagon Yard settles leaves the stock as it was.

    Falsify: leave the Merchant's price on the freed source and this turn is refused for want of
    a wheat nobody spends.
    """
    scenario = load_scenario("scenarios/wagon_yard_active_free_hire_market_mill_alms_001.json")
    seat = scenario.state.player_state(PlayerId.PLAYER_ONE)
    assert seat.resources.wheat == 1
    assert seat.resources.silver == 0

    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction) and action.hired_building_id == "mill"
    ]
    assert actions, "no Mill turn on offer, so this guards nothing"
    assert all(action.free_hire_target_building_id == "mill" for action in actions)
    assert all(action.hire_payments == () for action in actions)

    spending = max(action.alms_payment_wheat or 0 for action in actions)
    assert spending == 1, "the alms does not reach the wheat this seat holds"

    # AND THE WHEAT IS STILL THERE AFTERWARDS, which is the Mill's own effect rather than this
    # one: it waives the spending of up to two wheat. The seat gives a wheat of alms, keeps it,
    # and paid nothing for the building that let it -- so the only thing that left the seat is the
    # Wagon Yard's free hire, which `used_buildings` records.
    result = apply_action(
        scenario.state,
        next(action for action in actions if (action.alms_payment_wheat or 0) == 1),
        scenario.config,
    )
    seat_after = result.state.player_state(PlayerId.PLAYER_ONE)
    assert seat_after.resources.wheat == 1
    assert seat_after.resources.silver == 0
    assert seat_after.alms_position == seat.alms_position + 1
    assert "wagon_yard" in result.state.turn_progress.used_buildings


def test_a_free_ordination_hire_leaves_the_wheat_the_ordination_itself_needs() -> None:
    """THE SECOND PLACE A HIRE'S PRICE IS SUBTRACTED, and the one a free hire has to survive.

    An Ordination is walked from hands, and a hired Infirmary's hand is the position its hire
    left: the fee is out of the seat before anything asks how many steps the remaining wheat can
    pay for. The seat below holds exactly two wheat and faces an Infirmary
    the Merchant prices in wheat: paying for it leaves one, which is one step, and the position
    is named for being unable to buy the extra step at all. With the Wagon Yard the hire takes no
    wheat, so both wheat stay in the seat and the extra step is there to take.

    Falsify: leave the Merchant's price on the freed source and the hand loses a wheat nobody
    spends, which takes the second ordination step with it.
    """
    scenario = load_scenario(
        "scenarios/wagon_yard_active_free_hire_market_infirmary_ordination_001.json"
    )
    seat = scenario.state.player_state(PlayerId.PLAYER_ONE)
    assert (seat.resources.wheat, seat.resources.silver) == (2, 0)

    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is TurnResolutionType.ORDINATION
    ]
    hired = [action for action in actions if action.hired_building_id == "infirmary"]
    assert hired, "the free Infirmary hire is not on offer, so this guards nothing"
    assert all(action.free_hire_target_building_id == "infirmary" for action in hired)
    assert all(action.hire_payments == () for action in hired)

    # THE EXTRA STEP IS WHAT THE INFIRMARY BUYS, so the free hire is only worth anything if it
    # arrives with the wheat still in the seat. One step is the plain Ordination; two is this.
    assert max(len(action.ordination_steps) for action in actions) == 2
    assert max(len(action.ordination_steps) for action in hired) == 2

    result = apply_action(
        scenario.state,
        max(hired, key=lambda action: len(action.ordination_steps)),
        scenario.config,
    )
    assert "wagon_yard" in result.state.turn_progress.used_buildings
