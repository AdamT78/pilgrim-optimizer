from __future__ import annotations

from dataclasses import replace

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction
from pilgrim.model.enums import EventType, PlayerId
from pilgrim.rules.buildings import HIRE_WINDOW_BUILDING_IDS
from pilgrim.rules.transition import (
    apply_action,
    apply_turn_step,
    hire_payment_resources,
    legal_actions,
    turn_steps,
)

SILVER = "silver"


def _events(events, event_type):
    return [event for event in events if event.event_type is event_type]


def _fees_paid_in_silver(state, config) -> set[str]:
    """Every building this position offers to hire for silver the Merchant did not ask for.

    BOTH SHAPES, because a hire arrives in two of them. A committed step records its fee in
    `hire_payment`; a hire an action carries records it in `hire_payments`. A fee is owed in the
    resource the Merchant named, so silver standing against a fee owed in wheat or stone is the
    Bank paying it, whichever shape it came in.
    """
    counter_by_building: dict[str, str | None] = {}

    def counter(building_id: str) -> str | None:
        if building_id not in counter_by_building:
            from pilgrim.rules.buildings import building_ability_source

            counter_by_building[building_id] = building_ability_source(
                state,
                config,
                acting_player=state.active_player,
                building_key=building_id,
            ).hire_resource
        return counter_by_building[building_id]

    reached: set[str] = set()
    actions = [
        action for action in legal_actions(state, config) if isinstance(action, FullTurnAction)
    ]
    for action in actions:
        for building_id, resource in action.hire_payments:
            if resource == SILVER and counter(building_id) not in (None, SILVER):
                reached.add(building_id)
    states = [state]
    if actions:
        # AND THE END-OF-TURN WINDOW IS BEHIND A COMMITTED TURN. The Library is hired after the
        # duty action, so a position that never resolves one cannot be asked about it.
        states.append(apply_action(state, actions[0], config).state)
    for walked in states:
        for step in turn_steps(walked, config):
            if step.hire_payment == SILVER and counter(step.building_id) not in (None, SILVER):
                reached.add(step.building_id)
    return reached


def _position_with(scenario, *, building_id: str, merchant: int, mancala: tuple[int, ...]):
    """The Kogge fixture's seat, with one building on the market, a Bank of its own, and silver.

    The state is rebuilt rather than written to a file: a scenario carries relative paths to the
    tree's setup and board, and a copy written anywhere else stops finding them.
    """
    state = scenario.state
    seat = state.player_state(PlayerId.PLAYER_ONE)
    workforce = replace(seat.workforce, mancala=tuple(mancala), village=8)
    # STOCK ENOUGH TO TRADE WITH AND SILVER TO SPEND. The wheat and stone are there because a
    # conversion has nothing to offer without them, not because the fee needs them -- the fee is
    # the thing this guard wants paid in silver.
    resources = replace(seat.resources, stone=3, silver=5, wheat=3)
    slots = replace(seat.player_board_slots, active_buildings=("bank",))
    return replace(
        state.with_player_state(
            PlayerId.PLAYER_ONE,
            replace(
                seat,
                workforce=workforce,
                resources=resources,
                player_board_slots=slots,
            ),
        ),
        building_market=(building_id,),
        building_availability=((building_id, 2),),
        merchant_board_position=merchant,
    )


def _state_with_a_bank(scenario):
    """One committed position, with a Bank put on the acting seat's board."""
    state = scenario.state
    seat = state.player_state(PlayerId.PLAYER_ONE)
    if "bank" in seat.player_board_slots.active_buildings:
        return state
    slots = replace(
        seat.player_board_slots,
        active_buildings=(*seat.player_board_slots.active_buildings, "bank"),
    )
    return state.with_player_state(PlayerId.PLAYER_ONE, replace(seat, player_board_slots=slots))


def test_the_banks_silver_reaches_every_fee_a_turn_can_owe() -> None:
    """THE CARD'S OWN CLAIM, ASKED OF THE WHOLE CATALOGUE.

    "Silver instead of any single resource for one transaction" is a claim about every fee a turn
    can owe, and a hire fee is a transaction. It reached seven buildings of the twenty-two: the
    seven whose hire an action happens to carry on `hired_building_id`, because the substitution
    was written into fields of the action and the other fifteen hires arrive as a committed step,
    settled the moment the step is taken. The gap was invisible because every guard named one of
    the seven.

    SO THIS ONE NAMES THE CATALOGUE INSTEAD. The hireable set is read from
    `HIRE_WINDOW_BUILDING_IDS` rather than typed here, so a building added to a window and not
    reached by the substitution fails this the day it arrives.

    THE ONE THAT IS NOT REACHED IS NAMED AND HAS A REASON. The Bank cannot pay its own fee: the
    transaction it would spend is the one that hire is meant to bring. The Reliquary is
    subtracted because its effect is `deferred` -- no turn and no step reaches it whoever pays --
    and that subtraction is read from the catalogue rather than typed, so it goes away by itself
    the day the Reliquary is implemented, and this guard then asks for it. The Confession Box and
    the Wagon Yard are in no hire window at all, so neither is in the set below.

    Falsify: take the silver variant off either shape -- the committed steps or the duty-action
    options -- and the buildings that shape reaches drop out.
    """
    template = load_scenario("scenarios/wagon_yard_active_free_hire_market_kogge_001.json")
    deferred = {
        building.id
        for building in template.config.buildings.catalogue
        if getattr(building, "effect_status", "") == "deferred"
    }
    assert deferred, "nothing in the catalogue is deferred; this subtraction guards nothing"
    hireable = set().union(*HIRE_WINDOW_BUILDING_IDS.values()) - deferred - {"bank"}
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
                reached |= _fees_paid_in_silver(state, template.config) & hireable

    # THE ALLOCATION'S OWN TWO are reached on an Allocation and nowhere else, so they are asked
    # for on the positions written for them rather than on a market of one.
    for name in (
        "allocation_hire_infirmary_insufficient_resource_001",
        "allocation_hire_infirmary_chapter_house_bank_001",
    ):
        scenario = load_scenario(f"scenarios/{name}.json")
        reached |= (
            _fees_paid_in_silver(_state_with_a_bank(scenario), scenario.config) & hireable
        )

    assert reached == hireable, f"the Bank's silver does not reach {sorted(hireable - reached)}"


def test_a_fee_owed_in_wheat_is_offered_in_silver_beside_it() -> None:
    """One question, two answers, and the engine is the one that says there are two."""
    scenario = load_scenario("scenarios/bank_active_silver_hire_is_one_per_turn_001.json")

    assert hire_payment_resources(
        scenario.state, scenario.config, building_key="scriptorium"
    ) == ("wheat", "silver")

    offered = {
        step.hire_payment
        for step in turn_steps(scenario.state, scenario.config)
        if step.building_id == "scriptorium"
    }
    assert offered == {"wheat", "silver"}


def test_a_seat_with_no_wheat_can_still_hire_a_building_priced_in_wheat() -> None:
    """The substitution is the whole point: the fee is paid, in a coin the seat actually holds."""
    scenario = load_scenario("scenarios/bank_active_silver_hire_market_guild_001.json")
    seat = scenario.state.player_state(PlayerId.PLAYER_ONE)

    assert seat.resources.wheat == 0

    step = next(
        step
        for step in turn_steps(scenario.state, scenario.config)
        if step.building_id == "guild"
    )
    assert step.hire_payment == SILVER

    after = apply_turn_step(scenario.state, scenario.config, step)
    spent = seat.resources.silver - after.player_state(PlayerId.PLAYER_ONE).resources.silver

    assert spent == 1
    assert after.player_state(PlayerId.PLAYER_ONE).resources.wheat == 0

    hired = _events(after.turn_progress.events, EventType.BUILDING_HIRED)[0]
    details = dict(hired.details)
    assert details["building_id"] == "guild"
    assert details["resource"] == SILVER
    # THE ENABLER IS ON THE EVENT, which is where `_the_banks_transaction_is_spent` reads the
    # turn's one substitution from. The Wagon Yard's free hire stamps the same key.
    assert details["enabler_building"] == "bank"


def test_one_turn_pays_one_hire_fee_in_silver_and_not_two() -> None:
    """One transaction a turn, held across the whole of a turn rather than inside one enumerator."""
    scenario = load_scenario("scenarios/bank_active_silver_hire_is_one_per_turn_001.json")

    # TWO BUILDINGS, EACH OFFERED BOTH WAYS, and neither of them moves the Merchant -- which is
    # what makes the second question worth asking. A building whose effect advanced the counter
    # would leave the next fee owed in silver anyway, and the guard would pass without the rule.
    assert _fees_paid_in_silver(scenario.state, scenario.config) == {
        "scriptorium",
        "customs_house",
    }

    silver_step = next(
        step
        for step in turn_steps(scenario.state, scenario.config)
        if step.building_id == "scriptorium" and step.hire_payment == SILVER
    )
    after = apply_turn_step(scenario.state, scenario.config, silver_step)

    assert _fees_paid_in_silver(after, scenario.config) == set()
    assert {
        (step.building_id, step.hire_payment) for step in turn_steps(after, scenario.config)
    } == {("customs_house", "wheat")}


def test_a_turn_cannot_spend_the_substitution_on_a_fee_and_on_a_duty_cost() -> None:
    """The two things the Bank can do are two uses of one allowance, not two allowances."""
    scenario = load_scenario("scenarios/bank_active_one_transaction_fee_or_duty_cost_001.json")

    def bank_paid_duty_costs(state) -> int:
        return len([
            action
            for action in legal_actions(state, scenario.config)
            if isinstance(action, FullTurnAction) and action.bank_payment_building_id is not None
        ])

    # BEFORE EITHER STEP THE SUBSTITUTION IS THERE FOR THE TAKING, which is what makes the
    # refusal below a refusal rather than a position that never offered one.
    assert bank_paid_duty_costs(scenario.state) == 5

    steps = {
        step.hire_payment: step
        for step in turn_steps(scenario.state, scenario.config)
        if step.building_id == "scriptorium"
    }
    assert set(steps) == {"wheat", SILVER}

    # PAY THE FEE IN THE MERCHANT'S OWN COIN and the Ordination may still be paid in silver --
    # fewer of them, because a wheat spent on the hire is a wheat the duty cannot also replace.
    assert bank_paid_duty_costs(
        apply_turn_step(scenario.state, scenario.config, steps["wheat"])
    ) == 3
    # PAY IT IN THE BANK'S SILVER and the turn has nothing left to spend on the duty.
    assert bank_paid_duty_costs(
        apply_turn_step(scenario.state, scenario.config, steps[SILVER])
    ) == 0


def test_a_hire_an_action_carries_is_paid_in_silver_in_its_own_record() -> None:
    """A route hire records its fee where every hire payment is recorded, with no Bank field."""
    scenario = load_scenario("scenarios/bank_active_silver_hire_market_kogge_001.json")
    actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction) and action.sow_route_building_id == "kogge"
    ]

    assert actions
    assert all(dict(action.hire_payments)["kogge"] == SILVER for action in actions)
    assert all(action.bank_payment_building_id is None for action in actions)

    seat = scenario.state.player_state(PlayerId.PLAYER_ONE)
    after = apply_action(scenario.state, actions[0], scenario.config).state
    assert seat.resources.silver - after.player_state(PlayerId.PLAYER_ONE).resources.silver == 1


def test_a_bank_a_seat_does_not_own_is_hired_before_its_silver_can_pay() -> None:
    """The Bank has to be in hand, and a committed step is how a seat that lacks one gets it."""
    scenario = load_scenario(
        "scenarios/bank_hire_opponent_then_silver_hire_market_guild_001.json"
    )

    assert {
        (step.building_id, step.hire_payment)
        for step in turn_steps(scenario.state, scenario.config)
    } == {("guild", "wheat"), ("bank", "wheat")}

    bank_step = next(
        step
        for step in turn_steps(scenario.state, scenario.config)
        if step.building_id == "bank"
    )
    after = apply_turn_step(scenario.state, scenario.config, bank_step)

    assert {
        (step.building_id, step.hire_payment) for step in turn_steps(after, scenario.config)
    } == {("guild", SILVER)}
    # THE RIVAL WAS PAID, which is what makes this worth doing where a market Bank would not be.
    assert after.player_state(PlayerId.PLAYER_TWO).resources.wheat == 1


def test_a_market_bank_bought_with_the_coin_it_would_replace_pays_no_hire_fee() -> None:
    """A Bank bought from the supply in the round's own resource has nothing to sell a hire.

    EVERY HIRE IN A ROUND IS PRICED IN THE SAME RESOURCE, so a Bank hired from the market costs
    exactly what the fee it would settle costs. The turn hands over that resource either way and
    hands over a silver on top, which is strictly poorer than paying the fee. It is a real trade
    only where the Bank was free, already owned, or hired from a rival -- see the test above.
    """
    scenario = load_scenario("scenarios/bank_hire_market_ordination_different_resource_001.json")
    bank_step = next(
        step
        for step in turn_steps(scenario.state, scenario.config)
        if step.building_id == "bank"
    )
    after = apply_turn_step(scenario.state, scenario.config, bank_step)

    assert not [
        step for step in turn_steps(after, scenario.config) if step.hire_payment == SILVER
    ]
    assert not [
        action
        for action in legal_actions(after, scenario.config)
        if isinstance(action, FullTurnAction)
        and any(
            resource == SILVER and building != "bank"
            for building, resource in action.hire_payments
        )
    ]


def test_the_bank_is_hireable_after_the_duty_action_so_an_end_of_turn_fee_can_be_paid() -> None:
    """The Bank is in all three windows, and the last of them is the one that had to be argued.

    A MODIFIER THAT BOOSTS A DUTY ACTION IS MEANINGLESS ONCE THAT ACTION IS RESOLVED, which is
    why modifier hires are refused after resolution -- the Scriptorium and the Customs House
    change how a duty is read, and reading it again is not on offer. The Bank boosts nothing. It
    pays, and a fee can still be owed after the action: the Guild's and the Library's are the two
    the turn's last window holds. Refusing its hire there would have made its own window
    something the engine printed and did not honour.

    Falsify: take the Bank out of `HIRE_WINDOW_END_OF_TURN`, or refuse every modifier hire after
    resolution again, and the step below stops being offered.
    """
    scenario = load_scenario(
        "scenarios/bank_hire_opponent_then_silver_hire_market_guild_001.json"
    )
    plain_turn = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction) and action.hire_payments == ()
    )
    after_resolution = apply_action(scenario.state, plain_turn, scenario.config).state

    assert after_resolution.turn_progress.resolution_committed
    bank_step = next(
        step
        for step in turn_steps(after_resolution, scenario.config)
        if step.building_id == "bank"
    )
    assert (bank_step.source, bank_step.hire_payment) == ("player_two", "wheat")

    # AND THE OTHER MODIFIERS ARE STILL REFUSED THERE, which is what keeps the exemption narrow.
    assert not [
        step
        for step in turn_steps(after_resolution, scenario.config)
        if step.building_id in {"scriptorium", "customs_house"}
    ]

    after_hire = apply_turn_step(after_resolution, scenario.config, bank_step)
    assert "guild" in _fees_paid_in_silver(after_hire, scenario.config)
