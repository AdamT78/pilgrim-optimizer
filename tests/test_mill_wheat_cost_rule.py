from __future__ import annotations

from dataclasses import replace

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import action_summary
from pilgrim.model.enums import EventType, PlayerId, TurnResolutionType
from pilgrim.rules.buildings import mill_actual_wheat_cost, mill_wheat_waiver
from pilgrim.rules.merchant import current_merchant_resource
from pilgrim.rules.transition import apply_action, legal_actions
from pilgrim.rules.validation import TransitionValidationError


def _events_of_type(events, event_type: EventType):
    return [event for event in events if event.event_type is event_type]


@pytest.mark.parametrize(
    ("required_wheat", "waiver", "actual"),
    [
        (0, 0, 0),
        (1, 1, 0),
        (2, 2, 0),
        (3, 2, 1),
        (4, 2, 2),
        (5, 2, 3),
    ],
)
def test_mill_wheat_formula(required_wheat: int, waiver: int, actual: int) -> None:
    assert mill_wheat_waiver(required_wheat) == waiver
    assert mill_actual_wheat_cost(required_wheat) == actual


def test_mill_wheat_helpers_reject_negative_input() -> None:
    with pytest.raises(ValueError, match="cannot be negative"):
        mill_wheat_waiver(-1)
    with pytest.raises(ValueError, match="cannot be negative"):
        mill_actual_wheat_cost(-1)


def test_ordination_active_mill_two_steps_costs_zero_wheat() -> None:
    """Falsified by a Mill that spends the wheat it is supposed to waive -- or conjures it.

    THE WHEAT IS HELD AND NOT SPENT, which is the card's own sentence: the duties "do not expend
    wheat if the player holds up to 2 wheat". So the seat opens holding two, ordains twice, and
    still holds two at the end. It used to open holding NONE and ordain twice all the same.
    """
    scenario = load_scenario("scenarios/ordination_mill_active_two_steps_free_001.json")
    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
    ]
    action = next(action for action in actions if action.ordination_steps == ("ordain", "mission"))
    result = apply_action(scenario.state, action, scenario.config)

    duty_details = dict(_events_of_type(result.events, EventType.DUTY_RESOLUTION)[0].details)
    bonus_event = next(
        event
        for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
        if dict(event.details).get("building") == "mill"
    )
    bonus_details = dict(bonus_event.details)
    ordination_events = _events_of_type(result.events, EventType.ORDINATION)

    assert duty_details["duty_value"] == 2
    assert duty_details["effective_duty_value"] == 2
    assert _events_of_type(result.events, EventType.BUILDING_HIRED) == []
    assert bonus_details["wheat_waived"] == 2
    assert bonus_details["actual_wheat_spent"] == 0
    assert "duty_value_bonus" not in bonus_details
    assert [dict(event.details)["wheat_paid"] for event in ordination_events] == [0, 0]
    assert scenario.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 2, (
        "the seat must hold the wheat the Mill waives, or this is not the case it is about"
    )
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 2


def test_ordination_active_mill_three_steps_spends_one_wheat() -> None:
    """Falsified by a third step that costs nothing, or by one taken on wheat never held.

    A THIRD WHEAT MUST BE HELD AND SPENT, in the card's words, so a seat holding three ordains
    three times and ends holding two. It used to hold ONE and do the same.
    """
    scenario = load_scenario("scenarios/ordination_mill_active_three_steps_one_wheat_001.json")
    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
    ]
    action = next(action for action in actions if len(action.ordination_steps) == 3)
    result = apply_action(scenario.state, action, scenario.config)
    bonus_details = dict(
        next(
            event
            for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
            if dict(event.details).get("building") == "mill"
        ).details
    )
    ordination_events = _events_of_type(result.events, EventType.ORDINATION)

    assert bonus_details["wheat_waived"] == 2
    assert bonus_details["actual_wheat_spent"] == 1
    assert sum(int(dict(event.details)["wheat_paid"]) for event in ordination_events) == 1
    assert scenario.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 3
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 2


def test_ordination_hired_mill_market_pays_hire_and_waives_two() -> None:
    scenario = load_scenario("scenarios/ordination_hire_mill_market_three_steps_001.json")
    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
    ]
    action = next(
        action for action in actions if action.hired_building_id == "mill" and len(action.ordination_steps) == 3
    )
    assert "mill wheat spent=1" in action_summary(action, scenario.config)

    result = apply_action(scenario.state, action, scenario.config)
    hired_event = _events_of_type(result.events, EventType.BUILDING_HIRED)[0]
    bonus_event = next(
        event
        for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
        if dict(event.details).get("building") == "mill"
    )
    hired_details = dict(hired_event.details)
    bonus_details = dict(bonus_event.details)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)
    first_ordination_event = _events_of_type(result.events, EventType.ORDINATION)[0]

    assert hired_details["payee"] == "bank"
    assert hired_details["resource"] == "wheat"
    assert hired_details["amount"] == 1
    assert bonus_details["wheat_waived"] == 2
    assert bonus_details["actual_wheat_spent"] == 1
    assert delta_details["wheat"] == -2
    assert result.events.index(hired_event) < result.events.index(bonus_event)
    assert result.events.index(bonus_event) < result.events.index(first_ordination_event)


def test_ordination_hired_mill_opponent_pays_owner() -> None:
    scenario = load_scenario("scenarios/ordination_hire_mill_opponent_three_steps_001.json")
    action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
        and action.hired_building_id == "mill"
        and len(action.ordination_steps) == 3
    )
    result = apply_action(scenario.state, action, scenario.config)
    hired_details = dict(_events_of_type(result.events, EventType.BUILDING_HIRED)[0].details)

    assert hired_details["payee"] == "player_two"
    assert hired_details["resource"] == "wheat"
    # FOUR WHEAT IN HAND: three held for the three steps, and one paid to the owner for the Mill.
    # One of the three is spent, so two are left standing.
    assert scenario.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 4
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 2
    assert result.state.player_state(PlayerId.PLAYER_TWO).resources.wheat == 1


def test_ordination_hired_mill_blocked_by_merchant_none_or_insufficient_hire_resource() -> None:
    merchant_none_scenario = load_scenario("scenarios/ordination_hire_mill_merchant_none_001.json")
    merchant_none_actions = [
        action
        for action in legal_actions(merchant_none_scenario.state, merchant_none_scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
    ]
    assert all(action.hired_building_id is None for action in merchant_none_actions)

    insufficient_scenario = load_scenario("scenarios/ordination_hire_mill_insufficient_resource_001.json")
    insufficient_actions = [
        action
        for action in legal_actions(insufficient_scenario.state, insufficient_scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
    ]
    assert all(action.hired_building_id is None for action in insufficient_actions)


def test_ordination_own_active_mill_works_when_merchant_resource_none() -> None:
    scenario = load_scenario("scenarios/ordination_mill_active_two_steps_free_001.json")
    assert current_merchant_resource(scenario.state, scenario.config) is None
    ordination_actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
    ]
    assert any(action.ordination_steps == ("ordain", "mission") for action in ordination_actions)


def test_give_alms_active_mill_wheat3_spends_one_and_advances_three_rows() -> None:
    scenario = load_scenario("scenarios/give_alms_mill_active_wheat3_spend1_001.json")
    action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and action.alms_payment_silver == 0
        and action.alms_payment_wheat == 3
    )
    result = apply_action(scenario.state, action, scenario.config)

    bonus_event = next(
        event
        for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
        if dict(event.details).get("building") == "mill"
    )
    bonus_details = dict(bonus_event.details)
    alms_payment_details = dict(_events_of_type(result.events, EventType.ALMS_PAYMENT)[0].details)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)
    alms_progress = dict(_events_of_type(result.events, EventType.ALMS_PROGRESS)[0].details)

    assert _events_of_type(result.events, EventType.BUILDING_HIRED) == []
    assert bonus_details["wheat_waived"] == 2
    assert bonus_details["actual_wheat_spent"] == 1
    assert alms_payment_details["credited_silver"] == 0
    assert alms_payment_details["credited_wheat"] == 3
    assert alms_payment_details["actual_paid_silver"] == 0
    assert alms_payment_details["actual_paid_wheat"] == 1
    assert alms_progress["old_row"] == 0
    assert alms_progress["new_row"] == 3
    assert delta_details["wheat"] == -1


def test_give_alms_hired_mill_market_pays_hire_separately() -> None:
    scenario = load_scenario("scenarios/give_alms_hire_mill_market_wheat3_001.json")
    action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and action.hired_building_id == "mill"
        and action.alms_payment_wheat == 3
    )
    result = apply_action(scenario.state, action, scenario.config)

    hired_event = _events_of_type(result.events, EventType.BUILDING_HIRED)[0]
    bonus_event = next(
        event
        for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
        if dict(event.details).get("building") == "mill"
    )
    hired_details = dict(hired_event.details)
    alms_payment_details = dict(_events_of_type(result.events, EventType.ALMS_PAYMENT)[0].details)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)

    assert hired_details["payee"] == "bank"
    assert hired_details["resource"] == "wheat"
    assert hired_details["amount"] == 1
    assert alms_payment_details["credited_silver"] == 0
    assert alms_payment_details["credited_wheat"] == 3
    assert alms_payment_details["actual_paid_silver"] == 0
    assert alms_payment_details["actual_paid_wheat"] == 1
    assert delta_details["wheat"] == -2
    assert result.events.index(hired_event) < result.events.index(bonus_event)


def test_give_alms_hired_mill_opponent_transfers_hire_resource_to_owner() -> None:
    scenario = load_scenario("scenarios/give_alms_hire_mill_opponent_wheat3_001.json")
    action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and action.hired_building_id == "mill"
        and action.alms_payment_wheat == 3
    )
    assert "mill wheat spent=1" in action_summary(action, scenario.config)

    result = apply_action(scenario.state, action, scenario.config)
    hired_details = dict(_events_of_type(result.events, EventType.BUILDING_HIRED)[0].details)

    assert hired_details["payee"] == "player_two"
    assert hired_details["resource"] == "silver"
    assert result.state.player_state(PlayerId.PLAYER_TWO).resources.silver == 1


def test_give_alms_hired_mill_blocked_when_merchant_resource_is_none() -> None:
    scenario = load_scenario("scenarios/give_alms_hire_mill_merchant_none_001.json")
    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    ]
    assert actions
    assert all(action.hired_building_id is None for action in actions)


def test_give_alms_all_silver_payment_does_not_emit_mill_bonus() -> None:
    scenario = load_scenario("scenarios/give_alms_paid_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    state_with_mill = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(
            player_one,
            player_board_slots=replace(
                player_one.player_board_slots,
                active_buildings=("mill",),
                donated_buildings=(),
            ),
        ),
    )
    action = next(
        action
        for action in legal_actions(state_with_mill, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID and action.alms_payment_wheat == 0
    )
    result = apply_action(state_with_mill, action, scenario.config)
    alms_payment_details = dict(_events_of_type(result.events, EventType.ALMS_PAYMENT)[0].details)

    assert not any(
        dict(event.details).get("building") == "mill"
        for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
    )
    assert "credited_wheat" not in alms_payment_details
    assert "actual_paid_wheat" not in alms_payment_details


def test_give_alms_donate_building_is_not_modified_by_mill() -> None:
    scenario = load_scenario("scenarios/give_alms_mill_donate_building_no_effect_001.json")
    action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_DONATE_BUILDING
    )
    result = apply_action(scenario.state, action, scenario.config)

    assert _events_of_type(result.events, EventType.BUILDING_HIRED) == []
    assert not any(
        dict(event.details).get("building") == "mill"
        for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
    )
    progress_details = dict(_events_of_type(result.events, EventType.ALMS_PROGRESS)[0].details)
    assert progress_details["old_row"] == 0
    assert progress_details["new_row"] == 1


def test_give_alms_mill_waiver_uses_the_single_wheat_payment() -> None:
    scenario = load_scenario("scenarios/give_alms_mill_active_wheat3_spend1_001.json")
    action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and action.alms_payment_silver == 0
        and action.alms_payment_wheat == 3
    )
    result = apply_action(scenario.state, action, scenario.config)
    bonus_details = dict(
        next(
            event
            for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
            if dict(event.details).get("building") == "mill"
        ).details
    )

    assert bonus_details["required_wheat"] == action.alms_payment_wheat
    assert bonus_details["wheat_waived"] == 2
    assert bonus_details["actual_wheat_spent"] == 1


def _seat_holding_wheat(scenario, wheat: int):
    seat = scenario.state.player_state(PlayerId.PLAYER_ONE)
    return scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(seat, resources=replace(seat.resources, wheat=wheat)),
    )


@pytest.mark.parametrize(
    ("held", "refused"),
    [(1, True), (2, True), (3, False)],
)
def test_an_ordination_that_names_wheat_the_seat_does_not_hold_is_refused(
    held: int,
    refused: bool,
) -> None:
    """Falsified by a Mill that lets a seat ordain on wheat it never had.

    THE WAIVER IS OF THE SPENDING AND NOT OF THE HOLDING. Three steps name three wheat; the Mill
    waives the spending of two of them, so the seat must still SHOW three and ends holding two.
    Holding one or two it cannot take the third step at all, even though the one wheat the Mill
    actually charges is affordable -- which is the shape the old code got wrong, because crediting
    the waiver to the purse before the payment asks nothing about what was there to begin with.

    AND THE REFUSAL IS THE RULE AND NOT THE OFFER SHEET, so a hand-made action meets it too.
    """
    scenario = load_scenario("scenarios/ordination_mill_active_three_steps_one_wheat_001.json")
    three_steps = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
        and len(action.ordination_steps) == 3
    )
    state = _seat_holding_wheat(scenario, held)

    assert (three_steps in legal_actions(state, scenario.config)) is not refused
    if not refused:
        result = apply_action(state, three_steps, scenario.config)
        assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == held - 1
        return
    with pytest.raises(TransitionValidationError, match="not holding it"):
        apply_action(state, three_steps, scenario.config)


@pytest.mark.parametrize(
    ("held", "refused"),
    [(0, True), (1, True), (2, True), (3, False)],
)
def test_give_alms_that_names_wheat_the_seat_does_not_hold_is_refused(
    held: int,
    refused: bool,
) -> None:
    """Falsified by alms given out of a Mill's waiver rather than out of the seat's store.

    THREE WHEAT OF ALMS IS THREE WHEAT HELD. The Mill pays two of them, so the seat spends one --
    but it gives three, and what a seat gives is what it has. A seat holding none used to be
    offered two wheat of alms and gave them away without ever having them.
    """
    scenario = load_scenario("scenarios/give_alms_mill_active_wheat3_spend1_001.json")
    alms = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and action.alms_payment_silver == 0
        and action.alms_payment_wheat == 3
        and action.hired_building_id is None
    )
    state = _seat_holding_wheat(scenario, held)

    assert (alms in legal_actions(state, scenario.config)) is not refused
    if not refused:
        result = apply_action(state, alms, scenario.config)
        assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == held - 1
        return
    with pytest.raises(TransitionValidationError, match="not holding it"):
        apply_action(state, alms, scenario.config)


@pytest.mark.parametrize(
    "scenario_name",
    (
        "ordination_mill_active_three_steps_one_wheat_001.json",
        "give_alms_mill_active_wheat3_spend1_001.json",
    ),
)
def test_a_mill_seat_holding_no_wheat_is_offered_none_of_either_duty(scenario_name: str) -> None:
    """Falsified by a single offer that spends a Mill's waiver out of an empty store.

    A MILL IS NOT A GRANARY. Emptied of wheat, a seat with a Mill standing has no ordination and
    no wheat alms to choose from -- the same as a seat with no Mill at all, because the Mill never
    had wheat of its own to lend. Both of these scenarios offered two of each before.
    """
    scenario = load_scenario(f"scenarios/{scenario_name}")
    actions = legal_actions(_seat_holding_wheat(scenario, 0), scenario.config)

    assert [
        action for action in actions if action.resolution is TurnResolutionType.ORDINATION
    ] == []
    assert [
        action
        for action in actions
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and action.alms_payment_wheat > 0
    ] == []


def test_the_banks_share_of_the_mill_wheat_is_not_held() -> None:
    """Falsified by a holding rule that counts wheat the Bank is paying for.

    THE BANK REALLY DOES PAY, which is the whole difference between it and the Mill: it puts a
    silver down in place of a wheat, so that wheat is never the seat's to show. The Mill waives
    the spending of two, the Bank buys the third, and a seat holding two takes three steps and
    still holds two at the end.

    WITHOUT THE BANK THE SAME THREE STEPS ARE REFUSED, which is what makes the credit load-bearing
    rather than decorative: one line of this test is the rule and the other is the exception.
    """
    scenario = load_scenario("scenarios/ordination_mill_active_three_steps_one_wheat_001.json")
    seat = scenario.state.player_state(PlayerId.PLAYER_ONE)
    state = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(
            seat,
            player_board_slots=replace(
                seat.player_board_slots,
                active_buildings=(*seat.player_board_slots.active_buildings, "bank"),
            ),
            resources=replace(seat.resources, wheat=2, silver=1),
        ),
    )
    state = replace(
        state,
        building_market=tuple(key for key in state.building_market if key != "bank"),
        building_availability=tuple(
            entry for entry in state.building_availability if entry[0] != "bank"
        ),
    )
    actions = legal_actions(state, scenario.config)
    bank_three_steps = next(
        action
        for action in actions
        if action.resolution is TurnResolutionType.ORDINATION
        and len(action.ordination_steps) == 3
    )
    unbanked = replace(
        bank_three_steps,
        bank_payment_building_id=None,
        bank_payment_building_source=None,
        bank_payment_replaced_resource=None,
        bank_payment_silver_amount=None,
        bank_payment_hired_building_id=None,
        hire_payments=(),
    )
    result = apply_action(state, bank_three_steps, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE).resources

    assert bank_three_steps.bank_payment_replaced_resource == "wheat"
    assert bank_three_steps.bank_payment_silver_amount == 1
    assert (after.wheat, after.silver) == (2, 0)
    assert unbanked not in actions
    with pytest.raises(TransitionValidationError, match="not holding it"):
        apply_action(state, unbanked, scenario.config)


@pytest.mark.parametrize(
    ("held", "step_counts"),
    [(1, set()), (2, {1}), (3, {1, 2}), (4, {1, 2, 3})],
)
def test_a_mill_hired_in_wheat_is_paid_before_the_wheat_that_must_be_held(
    held: int,
    step_counts: set[int],
) -> None:
    """Falsified by an offer to ordain on the wheat that just paid for the Mill.

    THE HIRE IS PAID FIRST AND THE REST IS WHAT CAN BE HELD. The Merchant prices this board's
    hires in wheat, so a seat holding two gives one for the Mill and has one left: one step, not
    two. Holding one it cannot hire and ordain at all, because the Mill would take the only wheat
    there was to show.

    AND EVERY OFFER HERE APPLIES, which is the point of measuring it from the offer sheet: the
    rule refuses wheat the seat does not hold, so an offer sheet that counted the hire twice over
    would be offering turns that the rule then throws out. No committed scenario holds a seat this
    tight, so the seat is emptied here instead.
    """
    scenario = load_scenario("scenarios/ordination_hire_mill_market_three_steps_001.json")
    assert current_merchant_resource(scenario.state, scenario.config) == "wheat"
    state = _seat_holding_wheat(scenario, held)
    hired_mill_ordinations = [
        action
        for action in legal_actions(state, scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
        and action.hired_building_id == "mill"
    ]

    assert {len(action.ordination_steps) for action in hired_mill_ordinations} == step_counts
    for action in hired_mill_ordinations:
        apply_action(state, action, scenario.config)


@pytest.mark.parametrize(("held", "offered"), [(3, False), (4, True)])
def test_an_infirmary_hired_in_wheat_is_paid_before_the_mills_held_wheat(
    held: int,
    offered: bool,
) -> None:
    """Falsified by an Infirmary's extra step taken on the wheat that paid for the Infirmary.

    THE SAME RULE AS THE MILL'S OWN HIRE, one building further out. The Infirmary buys a third
    ordination step, the Mill waives the spending of two of the three wheat that step names, and
    the Merchant charges a wheat for the Infirmary itself -- so the seat needs four: three to show
    and one to pay. Holding three it is not offered the turn, because taking it would spend the
    hire out of the wheat the Mill only waives.

    NO COMMITTED SCENARIO PUTS A MILL AND A HIRABLE INFIRMARY ON THE SAME BOARD, so this one is
    built here: the Mill moves onto the seat's board and the Infirmary onto the market.
    """
    scenario = load_scenario("scenarios/ordination_hire_mill_market_three_steps_001.json")
    assert current_merchant_resource(scenario.state, scenario.config) == "wheat"
    seat = scenario.state.player_state(PlayerId.PLAYER_ONE)
    state = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(
            seat,
            player_board_slots=replace(
                seat.player_board_slots,
                active_buildings=(
                    *(
                        key
                        for key in seat.player_board_slots.active_buildings
                        if key != "infirmary"
                    ),
                    "mill",
                ),
            ),
            resources=replace(seat.resources, wheat=held),
        ),
    )
    state = replace(
        state,
        building_market=("infirmary", *(key for key in state.building_market if key != "mill")),
        building_availability=(
            ("infirmary", 2),
            *(entry for entry in state.building_availability if entry[0] != "mill"),
        ),
    )
    hired_infirmary_ordinations = [
        action
        for action in legal_actions(state, scenario.config)
        if action.resolution is TurnResolutionType.ORDINATION
        and action.hired_building_id == "infirmary"
    ]

    assert [len(action.ordination_steps) for action in hired_infirmary_ordinations] == (
        [3] if offered else []
    )
    for action in hired_infirmary_ordinations:
        result = apply_action(state, action, scenario.config)
        assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == held - 2
