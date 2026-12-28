from __future__ import annotations

from collections import Counter
from dataclasses import replace

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import BuildingActivationStep, FullTurnAction, action_summary
from pilgrim.model.enums import EventType, PlayerId, TurnResolutionType
from pilgrim.rules import transition
from pilgrim.rules.buildings import building_ability_source
from pilgrim.rules.merchant import taxation_board_position
from pilgrim.rules.payment import price
from pilgrim.rules.transition import (
    TransitionValidationError,
    apply_action,
    apply_turn_step,
    legal_actions,
    turn_steps,
)


def _events_of_type(events, event_type: EventType):
    return [event for event in events if event.event_type is event_type]


def _first_action(actions, predicate):
    return next(action for action in actions if predicate(action))


def _bank_actions(path: str):
    scenario = load_scenario(path)
    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    ]
    bank_actions = [action for action in actions if action.bank_payment_building_id == "bank"]
    return scenario, actions, bank_actions


def _bank_actions_behind_the_hire(path: str):
    """Hire the Bank as its own committed step, then read the actions that step opens up.

    THE HIRE IS A STEP AND THE SUBSTITUTION IS THE ACTION, which is two answers where there was
    one. An action used to hire a Bank inside the same fields that recorded the substitution,
    which was the only way in while a hired Bank could pay for nothing but the costs of the
    action that hired it. Its silver now settles hire fees too, in every window, so the hire has
    to be reachable before an action exists -- and two ways into one building would be two
    spellings of one turn. These tests therefore walk the step first; what they are about, the
    substitution and what it costs, is unchanged.
    """
    scenario = load_scenario(path)
    step = _first_action(
        turn_steps(scenario.state, scenario.config),
        lambda candidate: getattr(candidate, "building_id", None) == "bank",
    )
    state_after_hire = apply_turn_step(scenario.state, scenario.config, step)
    actions = [
        action
        for action in legal_actions(state_after_hire, scenario.config)
        if isinstance(action, FullTurnAction)
    ]
    bank_actions = [action for action in actions if action.bank_payment_building_id == "bank"]
    return scenario, step, state_after_hire, actions, bank_actions


def test_minority_fee_shortage_leaves_only_tithe_actions() -> None:
    scenario = load_scenario("scenarios/bank_hire_market_construct_substitution_001.json")
    acting_player = scenario.state.active_player
    player = scenario.state.player_state(acting_player)
    no_silver_state = scenario.state.with_player_state(
        acting_player,
        replace(player, resources=replace(player.resources, silver=0)),
    )

    affordable_counts = Counter(
        action.resolution for action in legal_actions(scenario.state, scenario.config)
    )
    no_silver_counts = Counter(
        (action.selected_duty, action.resolution)
        for action in legal_actions(no_silver_state, scenario.config)
    )

    # SIXTEEN AT THE ROOT AND TWENTY-EIGHT BEHIND THE BANK'S STEP, which is where the other
    # twelve went: the Bank on this board is on the market, and the substitution it sells is only
    # reachable once a committed step has paid for it. The second count is taken below so the
    # move is measured and not assumed.
    assert affordable_counts == Counter(
        {
            TurnResolutionType.CONSTRUCT_BUILDING: 16,
            TurnResolutionType.CONSTRUCT_ROAD_DEFERRED: 2,
            TurnResolutionType.TITHE: 5,
            TurnResolutionType.GIVE_ALMS_PAID: 4,
            # TWO EACH, AND THE SECOND IS THE ONE THAT DECLINES THE HIRE. The Well and the
            # Quarry are on the market here, and each produce action is offered with the hire
            # and without it -- a seat that would rather keep its silver than buy a bonus has a
            # turn to choose. It was one apiece while the hired form was the only one.
            TurnResolutionType.PRODUCE_WHEAT: 2,
            TurnResolutionType.PRODUCE_STONE: 2,
        }
    )
    assert no_silver_counts == Counter({(4, TurnResolutionType.TITHE): 1})

    bank_step = _first_action(
        turn_steps(scenario.state, scenario.config),
        lambda step: getattr(step, "building_id", None) == "bank",
    )
    behind_the_step = Counter(
        action.resolution
        for action in legal_actions(
            apply_turn_step(scenario.state, scenario.config, bank_step),
            scenario.config,
        )
    )
    assert behind_the_step[TurnResolutionType.CONSTRUCT_BUILDING] == 28


def _legacy_paid_bank_step(scenario) -> BuildingActivationStep:
    """Build the retired paid Bank step so its outcome set remains directly comparable."""
    source = building_ability_source(
        scenario.state,
        scenario.config,
        acting_player=scenario.state.active_player,
        building_key="bank",
    )
    assert source.source_type in {"live_market_hire", "opponent_active_hire"}
    assert source.hire_resource is not None
    return BuildingActivationStep(
        building_id="bank",
        source="market" if source.source_type == "live_market_hire" else source.owner or "unknown",
        hire_payment=source.hire_resource,
    )


def _outcome_without_action_id_spellings(state):
    """Compare event content while allowing the retired step's action IDs to change."""
    return replace(
        state,
        turn_progress=replace(
            state.turn_progress,
            # The event list's sort order also follows its action ID, so normalize that ordering
            # after clearing the spelling that changes when the committed step becomes an action.
            events=tuple(
                sorted(
                    (replace(event, action_id="") for event in state.turn_progress.events),
                    key=repr,
                )
            ),
        ),
    )


def _physical_outcome(state):
    """Compare board and player state without treating two audit traces as distinct endpoints."""
    return replace(state, turn_progress=replace(state.turn_progress, events=()))


def test_own_active_bank_generates_partial_and_full_ordination_substitution_variants() -> None:
    _scenario, actions, bank_actions = _bank_actions(
        "scenarios/bank_active_ordination_substitution_001.json"
    )
    two_step_bank_variants = [
        action
        for action in bank_actions
        if action.resolution is TurnResolutionType.ORDINATION
        and action.ordination_steps == ("ordain", "ordain")
    ]

    assert two_step_bank_variants
    assert {
        action.bank_payment_silver_amount for action in two_step_bank_variants
    } == {1}
    assert all(action.bank_payment_replaced_resource == "wheat" for action in two_step_bank_variants)
    assert all(action.bank_payment_building_source == "own_active" for action in two_step_bank_variants)
    assert not any(
        action.resolution is TurnResolutionType.ORDINATION
        and action.ordination_steps == ("ordain", "ordain")
        and action.bank_payment_building_id is None
        for action in actions
    )

    _scenario_full, actions_full, bank_actions_full = _bank_actions(
        "scenarios/bank_active_ordination_full_substitution_001.json"
    )
    full_two_step_variants = [
        action
        for action in bank_actions_full
        if action.resolution is TurnResolutionType.ORDINATION
        and action.ordination_steps == ("ordain", "ordain")
    ]
    assert {action.bank_payment_silver_amount for action in full_two_step_variants} == {2}
    assert not any(
        action.resolution is TurnResolutionType.ORDINATION
        and action.ordination_steps == ("ordain", "ordain")
        and action.bank_payment_building_id is None
        for action in actions_full
    )


def test_apply_own_active_bank_partial_substitution_deducts_silver_and_remaining_wheat() -> None:
    scenario, _actions, bank_actions = _bank_actions("scenarios/bank_active_ordination_substitution_001.json")
    action = _first_action(
        bank_actions,
        lambda candidate: (
            candidate.resolution is TurnResolutionType.ORDINATION
            and candidate.ordination_steps == ("ordain", "ordain")
            and candidate.bank_payment_replaced_resource == "wheat"
            and candidate.bank_payment_silver_amount == 1
        ),
    )
    summary = action_summary(action, scenario.config)
    assert "use building: bank to replace 1 wheat with 1 silver for this transaction" in summary
    assert "hire building: bank" not in summary

    result = apply_action(scenario.state, action, scenario.config)
    bonus_event = _first_action(
        _events_of_type(result.events, EventType.BUILDING_BONUS),
        lambda event: dict(event.details).get("building") == "bank",
    )
    delta_event = _events_of_type(result.events, EventType.RESOURCE_DELTA)[0]
    sow_event = _events_of_type(result.events, EventType.SOWING)[0]
    bonus_details = dict(bonus_event.details)
    delta_details = dict(delta_event.details)

    assert bonus_details["replaced_resource"] == "wheat"
    assert bonus_details["silver_amount"] == 1
    assert delta_details == {"stone": 0, "silver": -1, "wheat": -1}
    assert result.events.index(bonus_event) < result.events.index(sow_event)
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 0
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 0


def test_apply_own_active_bank_full_substitution_can_resolve_without_wheat() -> None:
    scenario, _actions, bank_actions = _bank_actions(
        "scenarios/bank_active_ordination_full_substitution_001.json"
    )
    action = _first_action(
        bank_actions,
        lambda candidate: (
            candidate.resolution is TurnResolutionType.ORDINATION
            and candidate.ordination_steps == ("ordain", "ordain")
            and candidate.bank_payment_replaced_resource == "wheat"
            and candidate.bank_payment_silver_amount == 2
        ),
    )
    result = apply_action(scenario.state, action, scenario.config)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)

    assert delta_details["silver"] == -2
    assert delta_details["wheat"] == 0
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 0
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 0


def test_bank_construct_substitution_spends_silver_and_not_stone() -> None:
    scenario, actions, bank_actions = _bank_actions(
        "scenarios/bank_active_construct_minority_substitution_001.json"
    )
    construct_bank_actions = [
        action
        for action in bank_actions
        if action.resolution is TurnResolutionType.CONSTRUCT_BUILDING
        and action.construct_building_id == "well"
    ]
    assert construct_bank_actions
    assert {action.bank_payment_replaced_resource for action in construct_bank_actions} == {"stone"}
    assert {action.bank_payment_silver_amount for action in construct_bank_actions} == {1}
    assert not any(
        action.resolution is TurnResolutionType.CONSTRUCT_BUILDING
        and action.construct_building_id == "well"
        and action.bank_payment_building_id is None
        for action in actions
    )

    action = construct_bank_actions[0]
    result = apply_action(scenario.state, action, scenario.config)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)
    assert delta_details == {"stone": 0, "silver": -2, "wheat": 0}
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.stone == 0
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 0
    assert "well" in result.state.player_state(PlayerId.PLAYER_ONE).player_board_slots.active_buildings


def test_hired_market_bank_construct_substitution_is_reachable_with_the_hire_in_its_cost() -> None:
    scenario, _step, state_after_hire, _actions, bank_actions = _bank_actions_behind_the_hire(
        "scenarios/bank_hire_market_construct_substitution_001.json"
    )
    construct_bank_actions = [
        action
        for action in bank_actions
        if action.resolution is TurnResolutionType.CONSTRUCT_BUILDING
    ]

    def action_for_building(building_id: str) -> FullTurnAction:
        return _first_action(
            construct_bank_actions,
            lambda candidate: candidate.construct_building_id == building_id,
        )

    observed_costs = {}
    for building_id in ("well", "brewery", "customs_house"):
        action = action_for_building(building_id)
        result = apply_action(state_after_hire, action, scenario.config)
        # FROM BEFORE THE STEP, because the hire is part of what the turn pays even though it is
        # no longer part of what the action records.
        before_resources = scenario.state.player_state(scenario.state.active_player).resources
        resources = result.state.player_state(PlayerId.PLAYER_ONE).resources
        payment = {
            resource: max(0, getattr(before_resources, resource) - getattr(resources, resource))
            for resource in ("stone", "silver", "wheat")
        }
        observed_costs[building_id] = {
            "payment": payment,
            "total": sum(payment.values()),
            "retained_stone": resources.stone,
        }

    observed = {
        "building_ids": {action.construct_building_id for action in construct_bank_actions},
        "count": len(construct_bank_actions),
        "sources": {action.bank_payment_building_source for action in construct_bank_actions},
        "replaced_resources": {
            action.bank_payment_replaced_resource for action in construct_bank_actions
        },
        "substitution_silver": {
            action.bank_payment_silver_amount for action in construct_bank_actions
        },
        "hire_payments": {action.hire_payments for action in construct_bank_actions},
        "costs": observed_costs,
    }
    assert observed == {
        "building_ids": {
            "bank",
            "brewery",
            "chapel",
            "cloisters",
            "customs_house",
            "dormitory",
            "grain_store",
            "inquisition",
            "mint",
            "quarry",
            "wagon_yard",
            "well",
        },
        "count": 12,
        # THE HIRE IS THE STEP'S AND THE SUBSTITUTION IS THE ACTION'S, so the action records no
        # source for the Bank and no payment for it. The three costs below are measured from
        # before the step and are what they always were, which is the point: moving where the
        # hire is written down did not move what the turn pays.
        "sources": {None},
        "replaced_resources": {"stone"},
        "substitution_silver": {1},
        "hire_payments": {()},
        "costs": {
            "well": {
                "payment": {"stone": 0, "silver": 3, "wheat": 0},
                "total": 3,
                "retained_stone": 2,
            },
            "brewery": {
                "payment": {"stone": 1, "silver": 3, "wheat": 0},
                "total": 4,
                "retained_stone": 1,
            },
            "customs_house": {
                "payment": {"stone": 2, "silver": 3, "wheat": 0},
                "total": 5,
                "retained_stone": 0,
            },
        },
    }


def test_bank_helper_supports_one_resource_type_substitution_including_piety() -> None:
    """The same four sums, asked of the one price the engine has now.

    THIS USED TO ASK `_costs_with_bank_substitution`, the offers' own copy of the arithmetic. The
    offers ask `pilgrim.rules.payment` since they were moved onto it and the copy is gone; what
    is owed in each resource after the Bank's silver is read off the price in the same order --
    stone, silver, the wheat still to show, piety.
    """

    def owed(**named) -> tuple[int, int, int, int]:
        cost = price(**named)
        return (cost.stone, cost.silver, cost.shown_wheat, cost.piety)

    wheat_sub = owed(stone=1, wheat=2, bank_resource="wheat", bank_silver=2)
    stone_sub = owed(stone=1, wheat=2, bank_resource="stone", bank_silver=1)
    piety_sub = owed(piety=2, bank_resource="piety", bank_silver=1)
    assert wheat_sub == (1, 2, 0, 0)
    assert stone_sub == (0, 1, 2, 0)
    assert piety_sub == (0, 1, 0, 1)
    with pytest.raises(ValueError, match="exceeds required stone"):
        owed(stone=1, bank_resource="stone", bank_silver=2)


def test_bank_variants_only_exist_for_supported_payment_resolutions() -> None:
    scenario, actions, _bank_actions_all = _bank_actions(
        "scenarios/bank_active_construct_minority_substitution_001.json"
    )
    legal_bank_resolutions = {
        TurnResolutionType.ORDINATION,
        TurnResolutionType.CONSTRUCT_BUILDING,
        TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED,
    }
    for action in actions:
        if action.bank_payment_building_id is None:
            continue
        assert action.resolution in legal_bank_resolutions
        assert action.bank_payment_replaced_resource in {"wheat", "stone", "piety"}
        assert action.bank_payment_replaced_resource != "silver"
        assert (action.bank_payment_silver_amount or 0) >= 1
    assert scenario is not None


def test_hired_market_bank_pays_hire_before_substitution_and_cannot_use_merchant_none() -> None:
    scenario, _step, state_after_hire, _actions, bank_actions = _bank_actions_behind_the_hire(
        "scenarios/bank_hire_market_ordination_001.json"
    )
    action = _first_action(
        bank_actions,
        lambda candidate: (
            candidate.resolution is TurnResolutionType.ORDINATION
            and candidate.ordination_steps == ("ordain", "ordain")
            # NAMED BY NOBODY, because the step named it. An action that spends a substitution
            # out of a Bank a committed step already paid for records no source for it; that is
            # how it says the fee is settled rather than owed.
            and candidate.bank_payment_building_source is None
            and candidate.bank_payment_replaced_resource == "wheat"
            and candidate.bank_payment_silver_amount == 1
        ),
    )
    hired_details = dict(
        _events_of_type(state_after_hire.turn_progress.events, EventType.BUILDING_HIRED)[0].details
    )
    assert hired_details["building_id"] == "bank"
    assert hired_details["source"] == "market"
    assert hired_details["payee"] == "bank"

    result = apply_action(state_after_hire, action, scenario.config)
    bonus_event = _first_action(
        _events_of_type(result.events, EventType.BUILDING_BONUS),
        lambda event: dict(event.details).get("building") == "bank",
    )
    sow_event = _events_of_type(result.events, EventType.SOWING)[0]
    assert result.events.index(bonus_event) < result.events.index(sow_event)
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 0
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 0

    # 0 used to be Taxation, the first entry of the retired six-step path. It is the City now,
    # which the Merchant can never occupy, so the tile offering nothing is looked up instead.
    merchant_none_state = scenario.state.with_merchant_board_position(
        taxation_board_position(scenario.config)
    )
    assert not [step for step in turn_steps(merchant_none_state, scenario.config) if step.building_id == "bank"]


def test_hired_opponent_bank_pays_owner_before_substitution() -> None:
    scenario, _step, state_after_hire, _actions, bank_actions = _bank_actions_behind_the_hire(
        "scenarios/bank_hire_opponent_ordination_001.json"
    )
    action = _first_action(
        bank_actions,
        lambda candidate: (
            candidate.resolution is TurnResolutionType.ORDINATION
            and candidate.ordination_steps == ("ordain", "ordain")
            and candidate.bank_payment_building_source is None
            and candidate.bank_payment_replaced_resource == "wheat"
            and candidate.bank_payment_silver_amount == 1
        ),
    )
    hired_details = dict(
        _events_of_type(state_after_hire.turn_progress.events, EventType.BUILDING_HIRED)[0].details
    )
    assert hired_details["building_id"] == "bank"
    assert hired_details["source"] == "player_two"
    assert hired_details["payee"] == "player_two"
    assert state_after_hire.player_state(PlayerId.PLAYER_TWO).resources.silver == 1

    result = apply_action(state_after_hire, action, scenario.config)
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 0
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 0
    assert result.state.player_state(PlayerId.PLAYER_TWO).resources.silver == 1


def test_the_paid_bank_hire_is_a_step_and_nothing_hires_a_bank_inline() -> None:
    """One way into a Bank the seat does not own, and the turns behind it are still there.

    THIS GUARD USED TO SAY THE OPPOSITE. The paid Bank hire was kept off the step list while the
    only thing a hired Bank could pay for was the costs of the action that hired it: offering it
    as a step as well would have been the same hire written twice, and the guard measured that
    the step's outcomes were preserved by the inline form. The Bank's silver now settles hire
    fees too, including fees owed before an action exists, so the step is the one that survives
    and the inline hire is the one that is gone.

    FOUR CLAIMS, EACH MEASURED. No action hires a Bank of its own. The step is offered. What a
    turn can reach without the Bank is exactly what it could reach with the Bank switched off --
    so nothing moved except where the hire is written. And the substitution is still reachable,
    behind the step, with outcomes no root action has.
    """
    paid_hire_scenarios = (
        "bank_hire_market_ordination_001.json",
        "bank_hire_opponent_ordination_001.json",
        "kogge_donated_no_extra_routes_001.json",
        "kogge_hire_opponent_city_to_west_001.json",
        "stone_yard_buy_then_construct_001.json",
    )
    bank_steps_offered = 0
    root_outcomes_preserved = 0
    substitution_outcomes_behind_the_step = 0

    for scenario_name in paid_hire_scenarios:
        scenario = load_scenario(f"scenarios/{scenario_name}")
        root_actions = [
            action
            for action in legal_actions(scenario.state, scenario.config)
            if isinstance(action, FullTurnAction)
        ]
        assert all(
            action.bank_payment_building_source in (None, "own_active")
            for action in root_actions
        )

        baseline_actions = [
            action
            # THE SAME POSITION WITH THE BANK OFF, asked of the enumeration every turn comes
            # from. It used to be asked of the inner one, with a flag for each passive building
            # beside it; those two are facts about the position now and are not passed.
            for action in transition._legal_full_turn_actions(
                scenario.state,
                scenario.config,
                allow_bank_modifier=False,
            )
            if isinstance(action, FullTurnAction)
        ]
        root_without_bank = [
            action for action in root_actions if action.bank_payment_building_id is None
        ]
        assert {
            apply_action(scenario.state, action, scenario.config).state
            for action in root_without_bank
        } == {
            apply_action(scenario.state, action, scenario.config).state
            for action in baseline_actions
        }
        root_outcomes_preserved += len(baseline_actions)

        bank_step = _first_action(
            turn_steps(scenario.state, scenario.config),
            lambda step: getattr(step, "building_id", None) == "bank",
        )
        assert bank_step.source in {"market", "player_two"}
        assert bank_step.hire_payment is not None
        bank_steps_offered += 1

        state_after_hire = apply_turn_step(scenario.state, scenario.config, bank_step)
        behind_the_step = [
            action
            for action in legal_actions(state_after_hire, scenario.config)
            if isinstance(action, FullTurnAction) and action.bank_payment_building_id == "bank"
        ]
        assert all(action.bank_payment_building_source is None for action in behind_the_step)
        substitution_outcomes = {
            _physical_outcome(apply_action(state_after_hire, action, scenario.config).state)
            for action in behind_the_step
        }
        assert substitution_outcomes.isdisjoint(
            {
                _physical_outcome(apply_action(scenario.state, action, scenario.config).state)
                for action in root_actions
            }
        )
        substitution_outcomes_behind_the_step += len(substitution_outcomes)

    assert bank_steps_offered == 5
    assert root_outcomes_preserved == 68
    assert substitution_outcomes_behind_the_step == 6


@pytest.mark.parametrize(
    "scenario_name",
    (
        "kogge_donated_no_extra_routes_001.json",
        "kogge_hire_opponent_city_to_west_001.json",
    ),
)
def test_a_market_bank_bought_with_the_coin_it_would_replace_may_still_pay_in_it(
    scenario_name: str,
) -> None:
    """The two Kogge lines are each worse than their no-Bank twin, and are offered all the same.

    IT WAS REFUSED, AND THE REFUSAL WAS A JUDGEMENT AND NOT A RULE. Ruled 28 December 2026: the
    Bank is a substitution used once a turn, and how the seat came by it is not a fact about what
    it may pay. A Bank already hired is asked of the position as it stands, where silver for the
    Mill's fee is a legal payment and the other choice is the seat's last wheat. That the whole
    turn is dearer than never hiring the Bank is still true, is still measured below, and is the
    search's to act on: section 7 of docs/architecture/search_and_pruning_model.md.

    THE SEAT IS GIVEN A SECOND WHEAT HERE AND NOT IN THE FIXTURE, because the fixture is about
    Kogge routes and a dozen other guards read it. One wheat pays for the Mill, which the Merchant
    prices in wheat on this board, and one is given: the Mill waives the SPENDING of what is given
    and not the holding of it, so a seat holding one has nothing left to give once the hire is
    paid, and the twin this is about stops existing.

    THE WASTE IS THE SAME SHAPE IT ALWAYS WAS. The Bank is hired here for one wheat and the only
    thing its silver could then settle is the Mill's fee, which is also one wheat -- so the turn
    pays the wheat either way and pays a silver on top.
    """
    scenario = load_scenario(f"scenarios/{scenario_name}")
    seat = scenario.state.player_state(PlayerId.PLAYER_ONE)
    state = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(seat, resources=replace(seat.resources, wheat=seat.resources.wheat + 1)),
    )
    actions = legal_actions(state, scenario.config)
    twin = _first_action(
        actions,
        lambda candidate: (
            isinstance(candidate, FullTurnAction)
            and candidate.resolution is TurnResolutionType.GIVE_ALMS_PAID
            and candidate.hired_building_id == "mill"
            and candidate.hired_building_source == "market"
            and candidate.bank_payment_building_id is None
            and candidate.alms_payment_silver == 0
            and candidate.alms_payment_wheat == 1
        ),
    )
    assert twin in actions

    bank_step = _first_action(
        turn_steps(state, scenario.config),
        lambda step: getattr(step, "building_id", None) == "bank",
    )
    assert (bank_step.source, bank_step.hire_payment) == ("market", "wheat")

    state_after_hire = apply_turn_step(state, scenario.config, bank_step)
    behind_the_step = [
        action
        for action in legal_actions(state_after_hire, scenario.config)
        if isinstance(action, FullTurnAction)
    ]
    in_silver = [
        action
        for action in behind_the_step
        if dict(action.hire_payments).get("mill") == "silver"
        and action.alms_payment_silver == twin.alms_payment_silver
        and action.alms_payment_wheat == twin.alms_payment_wheat
        and (action.origin, action.route) == (twin.origin, twin.route)
    ]
    assert len(in_silver) == 1, "the Mill's fee in the Bank's silver, behind the step"
    # AND A DUTY'S OWN COST THE SAME WAY: an ordination's wheat in silver, from the Bank a wheat
    # hired. That was refused too, and is the same ruling.
    banked = [action for action in behind_the_step if action.bank_payment_building_id is not None]
    assert banked and all(
        action.resolution is TurnResolutionType.ORDINATION
        and action.bank_payment_replaced_resource == "wheat"
        for action in banked
    )

    before = state.player_state(PlayerId.PLAYER_ONE).resources

    def spent(after_state) -> dict[str, int]:
        after = after_state.player_state(PlayerId.PLAYER_ONE).resources
        return {
            resource: getattr(before, resource) - getattr(after, resource)
            for resource in ("stone", "silver", "wheat")
        }

    assert spent(apply_action(state, twin, scenario.config).state) == {
        "stone": 0,
        "silver": 0,
        "wheat": 1,
    }
    # THE SAME GIFT BY WAY OF THE BANK: its wheat, and a silver for the Mill on top.
    assert spent(apply_action(state_after_hire, in_silver[0], scenario.config).state) == {
        "stone": 0,
        "silver": 1,
        "wheat": 1,
    }


def test_paid_market_bank_hire_with_a_different_resource_remains_a_real_trade() -> None:
    """A Bank bought in stone to spare a wheat is a trade, not a waste, and is still offered."""
    scenario = load_scenario(
        "scenarios/bank_hire_market_ordination_different_resource_001.json"
    )
    bank_step = _first_action(
        turn_steps(scenario.state, scenario.config),
        lambda step: getattr(step, "building_id", None) == "bank",
    )
    assert (bank_step.source, bank_step.hire_payment) == ("market", "stone")
    state_after_hire = apply_turn_step(scenario.state, scenario.config, bank_step)
    actions = legal_actions(scenario.state, scenario.config)
    ordinary_action = _first_action(
        actions,
        lambda candidate: (
            isinstance(candidate, FullTurnAction)
            and candidate.resolution is TurnResolutionType.ORDINATION
            and candidate.ordination_steps == ("ordain",)
            and candidate.bank_payment_building_id is None
        ),
    )
    bank_action = _first_action(
        legal_actions(state_after_hire, scenario.config),
        lambda candidate: (
            isinstance(candidate, FullTurnAction)
            and candidate.resolution is TurnResolutionType.ORDINATION
            and candidate.ordination_steps == ("ordain",)
            and candidate.bank_payment_building_id == "bank"
            and candidate.bank_payment_building_source is None
            and candidate.bank_payment_replaced_resource == "wheat"
        ),
    )

    before = scenario.state.player_state(PlayerId.PLAYER_ONE).resources
    ordinary_after = apply_action(
        scenario.state,
        ordinary_action,
        scenario.config,
    ).state.player_state(PlayerId.PLAYER_ONE).resources
    bank_after = apply_action(state_after_hire, bank_action, scenario.config).state.player_state(
        PlayerId.PLAYER_ONE
    ).resources
    ordinary_spend = {
        resource: getattr(before, resource) - getattr(ordinary_after, resource)
        for resource in ("stone", "silver", "wheat")
    }
    bank_spend = {
        resource: getattr(before, resource) - getattr(bank_after, resource)
        for resource in ("stone", "silver", "wheat")
    }

    assert (ordinary_spend, bank_spend) == (
        ({"stone": 0, "silver": 0, "wheat": 1}, {"stone": 1, "silver": 1, "wheat": 0})
    )
    assert bank_spend["wheat"] < ordinary_spend["wheat"]


def test_wagon_yard_can_free_hire_bank_and_apply_substitution() -> None:
    scenario = load_scenario(
        "scenarios/wagon_yard_active_free_hire_market_bank_ordination_001.json"
    )
    free_hire = next(
        step for step in turn_steps(scenario.state, scenario.config) if step.building_id == "bank"
    )
    assert free_hire.source == "market"
    assert free_hire.hire_payment is None
    state = apply_turn_step(scenario.state, scenario.config, free_hire)
    bank_actions = [
        action
        for action in legal_actions(state, scenario.config)
        if isinstance(action, FullTurnAction) and action.bank_payment_building_id == "bank"
    ]
    action = _first_action(
        bank_actions,
        lambda candidate: (
            candidate.bank_payment_building_source is None
            and candidate.resolution is TurnResolutionType.ORDINATION
            and candidate.ordination_steps == ("ordain", "ordain")
            and candidate.bank_payment_silver_amount == 2
        ),
    )
    result = apply_action(state, action, scenario.config)
    hired_event = _events_of_type(result.events, EventType.BUILDING_HIRED)[0]
    hired_details = dict(hired_event.details)
    assert hired_details["building_id"] == "bank"
    assert hired_details["source"] == "market"
    assert hired_details["resource"] == "none"
    assert hired_details["amount"] == 0
    assert hired_details["payee"] == "none"
    assert hired_details["free_with_wagon_yard"] is True
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 0
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 0


def test_apply_rejects_bank_fields_on_unsupported_resolution() -> None:
    scenario = load_scenario("scenarios/bank_active_ordination_substitution_001.json")
    base_action = _first_action(
        [
            action
            for action in legal_actions(scenario.state, scenario.config)
            if isinstance(action, FullTurnAction)
        ],
        lambda candidate: candidate.resolution is TurnResolutionType.TITHE,
    )
    invalid_action = replace(
        base_action,
        bank_payment_building_id="bank",
        bank_payment_building_source="own_active",
        bank_payment_replaced_resource="wheat",
        bank_payment_silver_amount=1,
    )
    with pytest.raises(
        TransitionValidationError,
        match="Bank payment substitution is only supported for Ordination and Construct building actions",
    ):
        apply_action(scenario.state, invalid_action, scenario.config)


def test_bank_replaces_a_hired_mill_payment_without_changing_total_spend() -> None:
    scenario = load_scenario("scenarios/bank_active_give_alms_hire_mill_market_wheat3_001.json")
    actions = legal_actions(scenario.state, scenario.config)
    ordinary_action = _first_action(
        actions,
        lambda action: (
            isinstance(action, FullTurnAction)
            and action.resolution is TurnResolutionType.GIVE_ALMS_PAID
            and action.hired_building_id == "mill"
            # PAID IN THE MERCHANT'S OWN COIN, which is the twin this one is measured against.
            # Both forms now record their fee in `hire_payments` and neither names a Bank field,
            # so the resource is what tells them apart.
            and dict(action.hire_payments).get("mill") == "wheat"
            and action.bank_payment_building_id is None
            and action.alms_payment_silver == 0
            and action.alms_payment_wheat == 3
        ),
    )
    bank_action = _first_action(
        actions,
        lambda action: (
            isinstance(action, FullTurnAction)
            and action.resolution is TurnResolutionType.GIVE_ALMS_PAID
            and action.hired_building_id == "mill"
            # THE FEE IS RECORDED WHERE EVERY FEE IS RECORDED, and silver where the Merchant's
            # counter says wheat is the Bank saying so. The `bank_payment_*` fields are the
            # Bank's other use, a duty's own costs, and this action is not making it.
            and dict(action.hire_payments).get("mill") == "silver"
            and action.bank_payment_building_id is None
            and action.alms_payment_silver == 0
            and action.alms_payment_wheat == 3
        ),
    )

    before = scenario.state.player_state(PlayerId.PLAYER_ONE).resources
    ordinary_result = apply_action(scenario.state, ordinary_action, scenario.config)
    bank_result = apply_action(scenario.state, bank_action, scenario.config)
    ordinary_after = ordinary_result.state.player_state(PlayerId.PLAYER_ONE).resources
    bank_after = bank_result.state.player_state(PlayerId.PLAYER_ONE).resources
    ordinary_spend = {
        resource: getattr(before, resource) - getattr(ordinary_after, resource)
        for resource in ("stone", "silver", "wheat")
    }
    bank_spend = {
        resource: getattr(before, resource) - getattr(bank_after, resource)
        for resource in ("stone", "silver", "wheat")
    }

    assert ordinary_spend == {"stone": 0, "silver": 0, "wheat": 2}
    assert bank_spend == {"stone": 0, "silver": 1, "wheat": 1}
    assert sum(bank_spend.values()) == sum(ordinary_spend.values())


def test_a_turn_pays_one_hire_fee_in_silver_and_names_no_bank_fields_for_it() -> None:
    """One transaction, and a fee paid in silver spends it without any Bank field saying so."""
    scenario = load_scenario("scenarios/bank_active_give_alms_hire_mill_market_wheat3_001.json")
    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    ]
    silver_fee_actions = [
        action
        for action in actions
        if any(resource == "silver" for _building, resource in action.hire_payments)
    ]

    assert silver_fee_actions
    assert all(
        [resource for _building, resource in action.hire_payments].count("silver") == 1
        for action in silver_fee_actions
    )
    assert all(
        dict(action.hire_payments).get("mill") == "silver" for action in silver_fee_actions
    )
    assert all(action.hired_building_id == "mill" for action in silver_fee_actions)
    assert all(action.bank_payment_building_id is None for action in silver_fee_actions)


def test_the_bank_cannot_pay_its_own_hire_fee_in_its_own_silver() -> None:
    """The substitution a Bank hire would spend is the one that hire is meant to bring."""
    scenario = load_scenario("scenarios/bank_hire_market_ordination_001.json")
    offered_by_counter: dict[str | None, set[str | None]] = {}
    for position in scenario.config.duty_positions():
        state = scenario.state.with_merchant_board_position(position)
        counter = building_ability_source(
            state,
            scenario.config,
            acting_player=state.active_player,
            building_key="bank",
        ).hire_resource
        payments = {
            step.hire_payment
            for step in turn_steps(state, scenario.config)
            if getattr(step, "building_id", None) == "bank"
        }
        if payments:
            offered_by_counter.setdefault(counter, set()).update(payments)

    # EVERY OTHER HIRE ON THIS BOARD IS OFFERED IN SILVER AS WELL AS THE COUNTER'S RESOURCE,
    # because the seat owns no Bank until this step pays for one -- so a wheat round offering
    # the Bank in wheat alone is the refusal, measured rather than asserted.
    assert "wheat" in offered_by_counter
    assert offered_by_counter == {counter: {counter} for counter in offered_by_counter}

    wheat_position = _first_action(
        scenario.config.duty_positions(),
        lambda position: building_ability_source(
            scenario.state.with_merchant_board_position(position),
            scenario.config,
            acting_player=scenario.state.active_player,
            building_key="bank",
        ).hire_resource
        == "wheat",
    )
    wheat_state = scenario.state.with_merchant_board_position(wheat_position)
    bank_step = _first_action(
        turn_steps(wheat_state, scenario.config),
        lambda step: getattr(step, "building_id", None) == "bank",
    )
    invalid_step = replace(bank_step, hire_payment="silver")
    with pytest.raises(
        TransitionValidationError,
        match="hire payment does not match the Merchant's current counter",
    ):
        apply_turn_step(wheat_state, scenario.config, invalid_step)
