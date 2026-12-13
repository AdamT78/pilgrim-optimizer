from __future__ import annotations

from dataclasses import replace

import glob

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import action_summary
from pilgrim.model.actions import FullTurnAction
from pilgrim.model.enums import EventType, PlayerId, TurnResolutionType
from pilgrim.rules.transition import apply_action, legal_actions


def _action_for_resolution(actions, resolution: TurnResolutionType):
    """The first turn of this resolution, which is the one that hires nothing."""
    return next(action for action in actions if action.resolution is resolution)


def _hired_action_for_resolution(actions, resolution: TurnResolutionType):
    """The turn that HIRES, for the tests about what a hire does.

    THE PLAIN TURN STANDS BESIDE IT NOW. These four buildings add to an action rather than
    enabling it, so declining is a turn of its own -- and it sorts first, which would quietly
    turn a test of the hire into a test of the action without it.
    """
    return next(
        action
        for action in actions
        if action.resolution is resolution and action.hired_building_id is not None
    )


def _events_of_type(events, event_type: EventType):
    return [event for event in events if event.event_type is event_type]


def test_market_well_hire_variant_exists_for_produce_wheat() -> None:
    scenario = load_scenario("scenarios/produce_wheat_hire_well_market_001.json")
    actions = legal_actions(scenario.state, scenario.config)
    produce_wheat_actions = [
        action for action in actions if action.resolution is TurnResolutionType.PRODUCE_WHEAT
    ]

    # BOTH TURNS, AND THE HIRE IS THE SECOND OF THEM. The Well adds a wheat to Produce Wheat and
    # does not enable it, so a seat that would rather keep what the hire costs has a turn to
    # choose. This asserted one offer and that it hired, which was the enumerator's rule: while a
    # Well was on the market the hired Produce Wheat was the only one there was.
    assert len(produce_wheat_actions) == 2
    plain, hired = produce_wheat_actions
    assert plain.hired_building_id is None
    assert plain.hire_payments == ()
    assert "hire building" not in action_summary(plain, scenario.config)

    assert hired.hired_building_id == "well"
    assert hired.hired_building_source == "market"
    assert (
        "hire building: well from market"
        in action_summary(hired, scenario.config)
    )


def test_market_well_hire_pays_bank_and_adds_bonus() -> None:
    scenario = load_scenario("scenarios/produce_wheat_hire_well_market_001.json")
    action = _hired_action_for_resolution(
        legal_actions(scenario.state, scenario.config),
        TurnResolutionType.PRODUCE_WHEAT,
    )
    result = apply_action(scenario.state, action, scenario.config)

    hired_event = _events_of_type(result.events, EventType.BUILDING_HIRED)[0]
    hired_details = dict(hired_event.details)
    bonus_event = _events_of_type(result.events, EventType.BUILDING_BONUS)[0]
    bonus_details = dict(bonus_event.details)
    delta_event = _events_of_type(result.events, EventType.RESOURCE_DELTA)[0]
    delta_details = dict(delta_event.details)

    assert hired_details["building_id"] == "well"
    assert hired_details["source"] == "market"
    assert hired_details["payee"] == "bank"
    assert hired_details["resource"] == "wheat"
    assert hired_details["amount"] == 1
    assert bonus_details["building"] == "well"
    assert bonus_details["wheat_bonus"] == 1
    assert result.events.index(hired_event) < result.events.index(bonus_event)
    assert delta_details["wheat"] == 2
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 3


def test_opponent_well_hire_pays_owner_and_adds_bonus() -> None:
    scenario = load_scenario("scenarios/produce_wheat_hire_well_opponent_001.json")
    action = _hired_action_for_resolution(
        legal_actions(scenario.state, scenario.config),
        TurnResolutionType.PRODUCE_WHEAT,
    )
    result = apply_action(scenario.state, action, scenario.config)
    hired_details = dict(_events_of_type(result.events, EventType.BUILDING_HIRED)[0].details)

    assert hired_details["source"] == "player_two"
    assert hired_details["payee"] == "player_two"
    assert hired_details["resource"] == "wheat"
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 3
    assert result.state.player_state(PlayerId.PLAYER_TWO).resources.wheat == 1


def test_own_active_well_remains_free_and_has_no_hired_event() -> None:
    scenario = load_scenario("scenarios/produce_wheat_well_001.json")
    action = _action_for_resolution(
        legal_actions(scenario.state, scenario.config),
        TurnResolutionType.PRODUCE_WHEAT,
    )
    result = apply_action(scenario.state, action, scenario.config)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)

    assert action.hired_building_id is None
    assert _events_of_type(result.events, EventType.BUILDING_HIRED) == []
    assert delta_details["wheat"] == 3
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 3


def test_merchant_none_prevents_market_well_hire_variant() -> None:
    scenario = load_scenario("scenarios/produce_wheat_hire_well_merchant_none_001.json")
    action = _action_for_resolution(
        legal_actions(scenario.state, scenario.config),
        TurnResolutionType.PRODUCE_WHEAT,
    )
    result = apply_action(scenario.state, action, scenario.config)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)

    assert action.hired_building_id is None
    assert _events_of_type(result.events, EventType.BUILDING_HIRED) == []
    assert not any(
        dict(event.details).get("building") == "well"
        for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
    )
    assert delta_details["wheat"] == 2


def test_insufficient_resource_prevents_market_well_hire_variant() -> None:
    scenario = load_scenario("scenarios/produce_wheat_hire_well_insufficient_resource_001.json")
    action = _action_for_resolution(
        legal_actions(scenario.state, scenario.config),
        TurnResolutionType.PRODUCE_WHEAT,
    )
    result = apply_action(scenario.state, action, scenario.config)

    assert action.hired_building_id is None
    assert _events_of_type(result.events, EventType.BUILDING_HIRED) == []
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 2


def test_the_duty_is_paid_before_the_hire_and_the_offer_knows_it() -> None:
    """Falsified by an offered hire the acting player cannot pay once the duty is paid.

    A TURN PAYS FOR ITS DUTY FIRST AND THE HIRE AFTER. The seat here holds one silver and takes a
    duty it is in the minority on, which costs one silver; the Well in the market also costs one.
    So the Well cannot be hired on this turn, and the offer has to say so BEFORE the press.

    IT WAS OFFERED AND THEN REFUSED. `building_ability_source` asks whether the stock covers a
    hire, and the stock it sees is the one before the turn pays for anything, so a seat one silver
    short was shown a turn that died in its own payment with "Resources cannot be negative". Over
    seeded games at two, three and four players it refused 72 of the offers made at 4,985
    positions, and it killed two of every thirteen seeded games outright.

    THE PLAIN PRODUCE STILL STANDS, because the Well adds to the action rather than enabling it.
    """
    scenario = load_scenario("scenarios/produce_wheat_hire_well_duty_cost_001.json")
    actions = legal_actions(scenario.state, scenario.config)
    produce_wheat_actions = [
        action for action in actions if action.resolution is TurnResolutionType.PRODUCE_WHEAT
    ]

    assert produce_wheat_actions, "the duty's cost must not take the action away as well"
    assert all(action.hired_building_id is None for action in produce_wheat_actions), (
        "a hire was offered that the duty's own silver leaves nothing to pay for: "
        + ", ".join(action_summary(action) for action in produce_wheat_actions)
    )

    # AND THE DUTY REALLY DOES COST THE SILVER, so this is the boundary and not a seat that was
    # short of the hire all along.
    plain = _action_for_resolution(actions, TurnResolutionType.PRODUCE_WHEAT)
    result = apply_action(scenario.state, plain, scenario.config)
    assert scenario.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 1
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.silver == 0


def test_one_more_silver_and_the_well_is_offered_again() -> None:
    """Falsified by a fix that stops offering the hire rather than counting what it costs.

    THE SAME POSITION WITH ONE MORE SILVER PAYS FOR BOTH, so the Well comes back on offer. What
    the duty costs is what rules the hire out above, and nothing else about this seat does.
    """
    scenario = load_scenario("scenarios/produce_wheat_hire_well_duty_cost_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    richer = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(player_one, resources=replace(player_one.resources, silver=2)),
    )
    actions = legal_actions(richer, scenario.config)
    produce_wheat_actions = [
        action for action in actions if action.resolution is TurnResolutionType.PRODUCE_WHEAT
    ]

    hired = [action for action in produce_wheat_actions if action.hired_building_id == "well"]
    assert hired, "two silver covers the duty and the hire, so the Well is a turn again"
    for action in hired:
        apply_action(richer, action, scenario.config)


def test_donated_well_is_unavailable_for_hire_source() -> None:
    scenario = load_scenario("scenarios/produce_wheat_hire_well_market_001.json")
    player_two = scenario.state.player_state(PlayerId.PLAYER_TWO)
    donated_state = scenario.state.with_building_market(()).with_player_state(
        PlayerId.PLAYER_TWO,
        replace(
            player_two,
            player_board_slots=replace(
                player_two.player_board_slots,
                active_buildings=(),
                donated_buildings=("well",),
            ),
        ),
    )
    action = _action_for_resolution(
        legal_actions(donated_state, scenario.config),
        TurnResolutionType.PRODUCE_WHEAT,
    )

    assert action.hired_building_id is None


def test_not_live_well_is_unavailable_for_hire_source() -> None:
    scenario = load_scenario("scenarios/produce_wheat_hire_well_market_001.json")
    not_live_state = scenario.state.with_building_availability((("well", 7),))
    action = _action_for_resolution(
        legal_actions(not_live_state, scenario.config),
        TurnResolutionType.PRODUCE_WHEAT,
    )
    result = apply_action(not_live_state, action, scenario.config)

    assert action.hired_building_id is None
    assert _events_of_type(result.events, EventType.BUILDING_HIRED) == []


def test_fields_stacks_with_hired_well() -> None:
    scenario = load_scenario("scenarios/produce_wheat_fields_hire_well_market_001.json")
    action = _hired_action_for_resolution(
        legal_actions(scenario.state, scenario.config),
        TurnResolutionType.PRODUCE_WHEAT,
    )
    result = apply_action(scenario.state, action, scenario.config)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)

    assert action.hired_building_id == "well"
    assert delta_details["wheat"] == 3
    assert any(
        dict(event.details).get("activity") == "fields"
        for event in _events_of_type(result.events, EventType.SPECIAL_ACTIVITY_BONUS)
    )


def test_market_quarry_hire_adds_stone_and_applies_payment() -> None:
    scenario = load_scenario("scenarios/produce_stone_hire_quarry_market_001.json")
    action = _hired_action_for_resolution(
        legal_actions(scenario.state, scenario.config),
        TurnResolutionType.PRODUCE_STONE,
    )
    result = apply_action(scenario.state, action, scenario.config)
    hired_details = dict(_events_of_type(result.events, EventType.BUILDING_HIRED)[0].details)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)

    assert action.hired_building_id == "quarry"
    assert hired_details["resource"] == "wheat"
    assert delta_details["stone"] == 3
    assert delta_details["wheat"] == -1


def test_market_mint_hire_adds_silver_and_engraver_stacks() -> None:
    scenario = load_scenario("scenarios/clerical_silversmith_hire_mint_market_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    engraver_state = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(
            player_one,
            special_activities=player_one.special_activities.with_activity("engraver", True),
        ),
    )
    action = _hired_action_for_resolution(
        legal_actions(engraver_state, scenario.config),
        TurnResolutionType.CLERICAL_SILVERSMITH,
    )
    result = apply_action(engraver_state, action, scenario.config)
    delta_details = dict(_events_of_type(result.events, EventType.RESOURCE_DELTA)[0].details)

    assert action.hired_building_id == "mint"
    assert delta_details["silver"] == 4
    assert delta_details["wheat"] == -1


def test_market_chapel_hire_adds_piety_and_vestry_stacks() -> None:
    scenario = load_scenario("scenarios/clerical_devotion_vestry_hire_chapel_market_001.json")
    action = _hired_action_for_resolution(
        legal_actions(scenario.state, scenario.config),
        TurnResolutionType.CLERICAL_DEVOTION,
    )
    result = apply_action(scenario.state, action, scenario.config)
    hired_event = _events_of_type(result.events, EventType.BUILDING_HIRED)[0]
    bonus_event = next(
        event
        for event in _events_of_type(result.events, EventType.BUILDING_BONUS)
        if dict(event.details).get("building") == "chapel"
    )
    piety_details = dict(_events_of_type(result.events, EventType.PIETY_DELTA)[0].details)

    assert action.hired_building_id == "chapel"
    assert result.events.index(hired_event) < result.events.index(bonus_event)
    assert piety_details["new_piety_position"] == 4
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 0


def test_no_duty_action_is_offered_only_with_its_hire() -> None:
    """A hire that may be made is not a hire that must be, anywhere in the corpus.

    THESE FOUR ADD TO AN ACTION AND DO NOT ENABLE IT. `duty_enhancements.py` calls the Well
    "+1 wheat" and the Quarry "+1 stone", beside the four entries that raise an effective duty
    value -- so Produce Wheat without a Well is a turn, and a seat that would rather keep what the
    hire costs is entitled to it.

    IT WAS WITHHELD, AND NOT HARMLESSLY. `_legal_action_variants_for_resolution` returned the
    plain action on every path except the one where the hire could actually be made, so the
    moment a Well reached the market the only Produce Wheat on offer was one that hired it. In
    eighteen corpus positions that hire was paid in a resource the action does not produce -- two
    stone for wheat, two silver for wheat -- so the player lost stock to a decision never made.

    ASKED OF EVERY SOW AND TILE, because that is the unit a player chooses in: escaping by
    walking somewhere else is not the same as being able to decline. In the deep fixture all
    sixty Produce Wheat offers across thirteen walks hired the Well before this held.

    Falsify: return only the hired variants again; drop the plain action from one of the four;
    offer it on a different tile instead of the same one.
    """
    forced = []
    for path in sorted(glob.glob("scenarios/*.json")):
        scenario = load_scenario(path)
        actions = [
            action
            for action in legal_actions(scenario.state, scenario.config)
            if isinstance(action, FullTurnAction)
        ]
        groups: dict[tuple, set] = {}
        for action in actions:
            key = (
                action.origin,
                tuple(action.route or ()),
                action.sow_route_omitted_location,
                action.selected_duty,
                action.resolution,
            )
            groups.setdefault(key, set()).add(action.hired_building_id)
        for key, hired in groups.items():
            if hired and None not in hired:
                forced.append((path, key[3], key[4].value, sorted(h for h in hired if h)))

    assert not forced, (
        "a duty action is offered only with a hire, so it cannot be declined: %s" % forced[:6]
    )


def test_declining_the_hire_pays_the_unraised_amount() -> None:
    """The declined turn is a real turn: it applies, and it pays what the action is worth alone.

    Falsify: offer a plain action the engine then refuses; give it the bonus anyway; charge for
    a hire that was not taken.
    """
    scenario = load_scenario("scenarios/produce_wheat_hire_well_market_001.json")
    acting = scenario.state.active_player
    before = scenario.state.player_state(acting).resources

    offered = legal_actions(scenario.state, scenario.config)
    plain = _action_for_resolution(offered, TurnResolutionType.PRODUCE_WHEAT)
    hired = _hired_action_for_resolution(offered, TurnResolutionType.PRODUCE_WHEAT)
    assert plain.hired_building_id is None

    result = apply_action(scenario.state, plain, scenario.config)
    after = result.state.player_state(acting).resources
    hired_after = apply_action(scenario.state, hired, scenario.config).state.player_state(
        acting
    ).resources

    # THE TWO ARE COMPARED RATHER THAN COUNTED, because what the action is worth on its own is
    # the duty value and whatever else this seat holds -- a number this test would be restating.
    # What belongs to the hire is the difference: one more wheat, and the wheat it costs.
    assert hired_after.wheat - after.wheat == 0
    assert plain.hire_payments == ()
    assert hired.hire_payments == (("well", "wheat"),)
    # AND THE PRICE IS NOT PAID, which is the whole of what declining means.
    assert after.silver == before.silver
    assert after.stone == before.stone
    assert not _events_of_type(result.events, EventType.BUILDING_HIRED)
