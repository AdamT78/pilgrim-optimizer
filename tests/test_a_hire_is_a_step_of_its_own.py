"""A hire is a step of its own, paid when it is taken.

THE DESIGNER'S RULING, 28 DECEMBER 2026: "you must pay for hire immediately, no delayed payment
possible." Twelve buildings already were -- the Guild, the Pulpit, the conversions, the
relocations and the modifiers are committed steps. Nine were not: the Kogge and the Cloisters,
which carry a sow, and the Well, the Quarry, the Mint, the Chapel, the Infirmary, the Chapter
House and the Mill, which ride on a duty action. Their hire was a field of the whole turn, so
the fee left the hand when the turn was sent -- at whatever the Merchant named by then.

EACH OF THE NINE IS ALSO A STEP NOW, for a reader that asks: paid where it is taken, and from
there until the action is resolved the building is in hand. What that means is held here as one
comparison rather than nine cases of arithmetic: the turns a seat is offered after the step are
the turns it would be offered if it OWNED the building and held what the fee left, less the one
thing only an owner can do, which is give the building away.

THREE THINGS FOLLOW, each put to the designer and accepted on 29 December 2026, and each is a
test below: the price is the one the Merchant names when the hire is taken; a hire is not
un-taken on its own; and a building may be paid for and then not used.

THE WHOLE TURN STILL SPELLS THE HIRE, for a search and for every recording made before this. A
reader of whole turns is not offered the steps as well, and a hire taken as a step leaves the
whole turn nothing to hire.
"""

from __future__ import annotations

import pathlib
import re

import pytest

from pilgrim.io import transcript as transcript_module
from pilgrim.model.actions import FullTurnAction, action_id
from pilgrim.model.enums import EventType, PlayerId
from pilgrim.rules import transition as transition_module
from pilgrim.rules.buildings import (
    HIRED_FOR_THE_TURN_BUILDING_IDS,
    ROUTE_BUILDING_IDS,
    BuildingAbilityReason,
    building_ability_in_turn,
)
from pilgrim.rules.transition import (
    TransitionValidationError,
    apply_action,
    apply_turn_step,
    legal_actions,
    turn_step_id,
    turn_steps,
)
from tools.audits import offered_against_accepted as audit

# WHERE THE ACOLYTES START, so that the sow reaches the tile each building does its work on.
# The Kogge wants them in the City and the Cloisters wants a sow to lengthen.
STARTS = {
    "well": 0, "quarry": 0, "mint": 1, "chapel": 1, "infirmary": 5, "chapter_house": 6,
    "mill": 4, "kogge": 0, "cloisters": 5,
}
NINE = sorted(STARTS)


@pytest.fixture()
def folder(tmp_path):
    return audit.folder_for_positions(tmp_path)


def _stock(state, seat=None) -> tuple[int, int, int]:
    held = state.player_state(state.active_player if seat is None else seat).resources
    return (held.stone, held.silver, held.wheat)


def _hires(state, config, building: str) -> list:
    """The steps that hire this building, as a board is offered them."""
    return [
        step
        for step in turn_steps(state, config, hires_for_the_turn=True)
        if getattr(step, "building_id", None) == building and step.source != "own_active"
    ]


def _turns(state, config) -> dict[str, FullTurnAction]:
    return {
        action_id(action): action
        for action in legal_actions(state, config)
        if isinstance(action, FullTurnAction)
    }


def _names_a_hire(action: FullTurnAction) -> bool:
    return bool(action.hire_payments) or action.free_hire_target_building_id is not None


def _on_the_market(folder, building: str, **more):
    case = dict(holds=(), market=(building,), stock=(1, 1, 3), acolytes_at=STARTS[building],
                acolytes=2)
    case.update(more)
    return audit.position(folder, audit.Case(**case))


def test_the_nine_are_the_two_lists_the_engine_already_keeps() -> None:
    """Falsified by a tenth building hired late, or one of the nine left out of a list."""
    carried_by_an_action = frozenset().union(
        *transition_module._HIRED_BUILDINGS_BY_ACTION.values())
    assert transition_module._BUILDINGS_HIRED_FOR_THE_TURN == (
        frozenset(ROUTE_BUILDING_IDS) | carried_by_an_action)
    assert HIRED_FOR_THE_TURN_BUILDING_IDS == transition_module._BUILDINGS_HIRED_FOR_THE_TURN, (
        "the list a row is described from and the list the steps are offered from disagree")
    assert sorted(HIRED_FOR_THE_TURN_BUILDING_IDS) == NINE


@pytest.mark.parametrize("building", NINE)
def test_the_hire_is_a_step_for_a_reader_that_asks_and_only_for_one(building, folder) -> None:
    """Falsified by a search or a play view offered the hire twice, or a board offered none."""
    scenario = _on_the_market(folder, building)
    whole_turns = [step for step in turn_steps(scenario.state, scenario.config)
                   if getattr(step, "building_id", None) == building]
    assert whole_turns == [], (
        "a reader of whole turns is offered %s as a step as well" % building)
    offered = [turn_step_id(step) for step in _hires(scenario.state, scenario.config, building)]
    assert offered == ["turn_step:building_activation:%s:from:market:pay:wheat" % building]


@pytest.mark.parametrize("building", NINE)
def test_the_fee_leaves_the_hand_when_the_step_is_taken(building, folder) -> None:
    """Falsified by a hire recorded and not paid for, or paid in the wrong coin, or paid twice."""
    scenario = _on_the_market(folder, building)
    (step,) = _hires(scenario.state, scenario.config, building)
    after = apply_turn_step(scenario.state, scenario.config, step)

    stone, silver, wheat = _stock(scenario.state)
    assert _stock(after) == (stone, silver, wheat - 1), (
        "hiring %s moved the stock from %s to %s" % (building, _stock(scenario.state),
                                                     _stock(after)))
    hired = [dict(event.details) for event in after.turn_progress.events
             if event.event_type is EventType.BUILDING_HIRED]
    assert [(one["building_id"], one["resource"], one["amount"], one["payee"])
            for one in hired] == [(building, "wheat", 1, "bank")], hired
    assert building in after.turn_progress.used_buildings
    assert building in after.turn_progress.hired_buildings
    # AND IT IS NOT ON OFFER A SECOND TIME, as a step or inside a turn.
    assert _hires(after, scenario.config, building) == []
    assert not any(_names_a_hire(turn) for turn in _turns(after, scenario.config).values()), (
        "a turn after the step still hires something as it goes")
    # AND A ROW DESCRIBING IT SAYS IT IS IN EFFECT, not that it is spent: the fee is paid and
    # the action it was hired for is still to come.
    row = building_ability_in_turn(after, scenario.config, acting_player=after.active_player,
                                   building_key=building)
    assert row.usable is False
    assert row.reason == BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN, row.reason


@pytest.mark.parametrize("building", NINE)
def test_a_building_hired_in_a_step_is_in_hand_for_the_rest_of_the_turn(building, folder) -> None:
    """Falsified by a hired building that does less than an owned one, or more, or costs again.

    THE COMPARISON IS THE WHOLE CLAIM. A seat that has taken the step, and a seat that owns the
    building and holds what the fee left, are offered the same turns under the same names, and
    each of those turns leaves the same stock behind. So nothing about using the building has to
    be said here building by building: whatever an owner may do, the hirer may.

    LESS ONE THING: an owner may give the building away at Give Alms, and a hirer has nothing to
    give. Those are the only turns the two lists may differ by.
    """
    scenario = _on_the_market(folder, building)
    (step,) = _hires(scenario.state, scenario.config, building)
    after = apply_turn_step(scenario.state, scenario.config, step)
    owner = audit.position(folder, audit.Case(
        holds=(building,), market=(), stock=(1, 1, 2), acolytes_at=STARTS[building], acolytes=2))
    assert _stock(owner.state) == _stock(after), "the fixture's owner is not as rich as the hirer"

    hirers, owners = _turns(after, scenario.config), _turns(owner.state, owner.config)
    assert set(hirers) <= set(owners), (
        "a hirer of %s is offered turns its owner is not: %s"
        % (building, sorted(set(hirers) - set(owners))[:3]))
    given_away = ":action:give_alms_donate_building:building:%s" % building
    only_owners = sorted(set(owners) - set(hirers))
    assert all(given_away in ident for ident in only_owners), (
        "an owner of %s is offered turns a hirer is not, beyond giving it away: %s"
        % (building, [ident for ident in only_owners if given_away not in ident][:3]))
    assert len(hirers) > 1, "the fixture offers %s's hirer nothing to compare" % building
    for ident, turn in hirers.items():
        mine = apply_action(after, turn, scenario.config).state
        theirs = apply_action(owner.state, owners[ident], owner.config).state
        assert _stock(mine, after.active_player) == _stock(theirs, owner.state.active_player), (
            "%s leaves a hirer %s and an owner %s"
            % (ident, _stock(mine, after.active_player),
               _stock(theirs, owner.state.active_player)))


def test_the_turns_after_the_step_use_what_the_building_gives(folder) -> None:
    """Falsified by a comparison above that passed because neither seat could use the building.

    Two of the nine, by what they add: an Infirmary's third step at Ordination, and a Kogge's
    way out of the City against the river.
    """
    scenario = _on_the_market(folder, "infirmary", stock=(0, 0, 5))
    before = _turns(scenario.state, scenario.config)
    (step,) = _hires(scenario.state, scenario.config, "infirmary")
    after = _turns(apply_turn_step(scenario.state, scenario.config, step), scenario.config)
    longest = max(len(turn.ordination_steps) for turn in after.values())
    plain = max(len(turn.ordination_steps) for turn in before.values()
                if not _names_a_hire(turn))
    assert longest == plain + 1, (longest, plain)

    scenario = _on_the_market(folder, "kogge")
    (step,) = _hires(scenario.state, scenario.config, "kogge")
    after = _turns(apply_turn_step(scenario.state, scenario.config, step), scenario.config)
    by_the_kogge = [turn for turn in after.values() if turn.sow_route_building_id == "kogge"]
    assert by_the_kogge and all(
        turn.sow_route_building_source == "own_active" and not _names_a_hire(turn)
        for turn in by_the_kogge), "the Kogge's routes are not walked as a building in hand"


def test_the_price_is_the_one_the_merchant_names_when_the_hire_is_taken(folder) -> None:
    """Falsified by a Kogge hired before a Guild and charged what the Guild moved him to.

    THE FAULT THIS WAS BUILT TO END, pressed on the board on 28 December 2026: a Kogge pressed at
    `1 wheat`, then a Guild, and the Kogge's fee became `1 silver` -- because a hire carried by
    the turn was paid when the turn was sent. The Merchant stands on wheat here and the Guild
    moves him on to silver.
    """
    scenario = audit.position(folder, audit.Case(
        holds=(), market=("kogge", "guild"), stock=(0, 2, 2), acolytes_at=0, acolytes=2))
    config = scenario.config

    def hire(state, building):
        (step,) = [s for s in turn_steps(state, config, hires_for_the_turn=True)
                   if s.building_id == building and s.source != "own_active"]
        return step, apply_turn_step(state, config, step)

    kogge, state = hire(scenario.state, "kogge")
    assert kogge.hire_payment == "wheat" and _stock(state) == (0, 2, 1)
    guild, state = hire(state, "guild")
    assert guild.hire_payment == "wheat" and _stock(state) == (0, 2, 0), (
        "the Guild's fee, or the Kogge's a second time: %s" % (_stock(state),))
    assert not any(_names_a_hire(turn) for turn in _turns(state, config).values())

    # AND THE OTHER WAY ROUND THE KOGGE COSTS SILVER, because by then that is what he names.
    guild, state = hire(scenario.state, "guild")
    kogge, state = hire(state, "kogge")
    assert kogge.hire_payment == "silver" and _stock(state) == (0, 1, 1), (
        kogge.hire_payment, _stock(state))


def test_a_building_may_be_paid_for_and_then_not_used(folder) -> None:
    """Falsified by a turn withheld because a hired building has no part in it, or by a refund.

    THE DESIGNER, 29 DECEMBER 2026: "You can pay for a building and then not use it -- this is
    ok." It overturns what `docs/architecture/design_principles.md` said, and what the board did
    until then, which was put an unused hire down unpaid.
    """
    scenario = _on_the_market(folder, "infirmary")
    (step,) = _hires(scenario.state, scenario.config, "infirmary")
    after = apply_turn_step(scenario.state, scenario.config, step)
    tithes = [turn for turn in _turns(after, scenario.config).values()
              if turn.resolution.value == "tithe" and turn.tithe_resource != "wheat"]
    assert tithes, "no turn without the Infirmary is offered once it is hired"
    done = apply_action(after, tithes[0], scenario.config).state
    assert _stock(done, after.active_player)[2] == _stock(after)[2], (
        "the fee came back when the building went unused")


def test_the_wagon_yard_settles_the_step_and_is_spent_by_it(folder) -> None:
    """Falsified by a free step that charges, or a Wagon Yard that frees a second hire."""
    scenario = audit.position(folder, audit.Case(
        holds=("wagon_yard",), market=("infirmary", "well"), stock=(0, 0, 3), acolytes_at=5))
    config = scenario.config
    offered = sorted(turn_step_id(step) for step in _hires(scenario.state, config, "infirmary"))
    assert offered == ["turn_step:building_activation:infirmary:from:market",
                       "turn_step:building_activation:infirmary:from:market:pay:wheat"], offered
    free = [step for step in _hires(scenario.state, config, "infirmary")
            if step.hire_payment is None][0]
    after = apply_turn_step(scenario.state, config, free)
    assert _stock(after) == _stock(scenario.state), "the hire the Wagon Yard settled was paid for"
    assert {"infirmary", "wagon_yard"} <= set(after.turn_progress.used_buildings)
    assert [step.hire_payment for step in _hires(after, config, "well")] == ["wheat"], (
        "a second hire is still offered for nothing")
    # AND WITH NOTHING IN HAND IT IS THE ONLY WAY, which is the seat the free hire exists for.
    broke = audit.position(folder, audit.Case(
        holds=("wagon_yard",), market=("infirmary",), stock=(0, 0, 0), acolytes_at=5))
    assert [step.hire_payment for step in _hires(broke.state, broke.config, "infirmary")] == [
        None]


def test_the_banks_silver_pays_the_step_and_is_its_one_transaction(folder) -> None:
    """Falsified by a fee in silver that leaves the Bank free to pay the duty as well."""
    scenario = audit.position(folder, audit.Case(
        holds=("bank",), market=("infirmary",), stock=(0, 2, 2), acolytes_at=5))
    config = scenario.config
    by_coin = {step.hire_payment: step for step in _hires(scenario.state, config, "infirmary")}
    assert sorted(by_coin) == ["silver", "wheat"], sorted(by_coin, key=str)
    after = apply_turn_step(scenario.state, config, by_coin["silver"])
    assert _stock(after) == (0, 1, 2), _stock(after)
    assert not any(turn.bank_payment_building_id for turn in _turns(after, config).values()), (
        "the Bank paid a hire and is offered again for the duty")
    in_wheat = apply_turn_step(scenario.state, config, by_coin["wheat"])
    assert any(turn.bank_payment_building_id for turn in _turns(in_wheat, config).values()), (
        "the fixture never offers the Bank for the duty, so the line above proved nothing")


def test_a_fee_to_another_seat_reaches_it_with_the_step(folder) -> None:
    """Falsified by an owner paid when the turn ends, or not at all."""
    scenario = audit.position(folder, audit.Case(
        holds=(), opponent_holds=("infirmary",), stock=(0, 0, 3), acolytes_at=5))
    (step,) = _hires(scenario.state, scenario.config, "infirmary")
    assert step.source not in ("market", "own_active"), step.source
    other = (PlayerId.PLAYER_TWO if scenario.state.active_player is PlayerId.PLAYER_ONE
             else PlayerId.PLAYER_ONE)
    after = apply_turn_step(scenario.state, scenario.config, step)
    assert _stock(after, other)[2] == _stock(scenario.state, other)[2] + 1
    assert _stock(after)[2] == _stock(scenario.state)[2] - 1


def test_a_seat_that_holds_the_building_has_nothing_to_hire(folder) -> None:
    """Falsified by a step on an owner's card, which a board would draw as a bolt."""
    for building in NINE:
        scenario = audit.position(folder, audit.Case(
            holds=(building,), market=(), stock=(1, 1, 3), acolytes_at=STARTS[building]))
        mine = [step for step in turn_steps(scenario.state, scenario.config,
                                            hires_for_the_turn=True)
                if getattr(step, "building_id", None) == building]
        assert mine == [], "%s's owner is offered %s" % (
            building, [turn_step_id(step) for step in mine])


def test_the_hire_is_taken_before_the_action_and_not_after_it(folder) -> None:
    """Falsified by a fee taken for a building the turn has no work left for.

    AND BY A HIRE TAKEN TWICE: once as a step, and again by a whole turn that spells it.
    """
    scenario = _on_the_market(folder, "infirmary", stock=(0, 0, 5))
    config = scenario.config
    (step,) = _hires(scenario.state, config, "infirmary")
    spelled_whole = [turn for turn in _turns(scenario.state, config).values()
                     if turn.hired_building_id == "infirmary"]
    assert spelled_whole, "the fixture no longer offers the whole turn that hires the Infirmary"

    plain = [turn for turn in _turns(scenario.state, config).values()
             if turn.resolution.value == "tithe"][0]
    resolved = apply_action(scenario.state, plain, config).state
    assert resolved.turn_progress.resolution_committed
    assert _hires(resolved, config, "infirmary") == []
    with pytest.raises(TransitionValidationError):
        apply_turn_step(resolved, config, step)

    after = apply_turn_step(scenario.state, config, step)
    with pytest.raises(TransitionValidationError):
        apply_action(after, spelled_whole[0], config)
    with pytest.raises(TransitionValidationError):
        apply_turn_step(after, config, step)

    # AND ONCE THE ACTION IS RESOLVED THE ROW SAYS "USED", whichever way the hire was made: the
    # work it was hired for is done.
    for done in (apply_action(after, _turns(after, config)[action_id(plain)], config).state,
                 apply_action(scenario.state, spelled_whole[0], config).state):
        row = building_ability_in_turn(done, config, acting_player=scenario.state.active_player,
                                       building_key="infirmary")
        assert row.reason == BuildingAbilityReason.ALREADY_USED, row.reason


def test_only_a_hire_this_turn_has_paid_for_is_read_as_in_hand(folder) -> None:
    """Falsified by a seam that hands a building to a seat that has not taken it.

    FOUR THINGS IT MUST NOT ANSWER FOR. A Guild is hired in a step too and is not in hand
    afterwards -- its hire is its use. Another seat has hired nothing. A turn that is over has
    nothing left in hand, though a route it hired as it went is written where the steps write
    theirs. And a building nobody has hired is on the market still.
    """
    seam = transition_module._source_this_turn
    scenario = audit.position(folder, audit.Case(
        holds=(), market=("kogge", "guild", "infirmary"), stock=(0, 2, 3), acolytes_at=0,
        acolytes=2))
    config, seat = scenario.config, scenario.state.active_player
    other = PlayerId.PLAYER_TWO if seat is PlayerId.PLAYER_ONE else PlayerId.PLAYER_ONE

    def reads(state, building, who=seat):
        return seam(state, config, acting_player=who, building_key=building).source_type

    assert reads(scenario.state, "kogge") == "live_market_hire"
    (kogge,) = _hires(scenario.state, config, "kogge")
    state = apply_turn_step(scenario.state, config, kogge)
    assert reads(state, "kogge") == "own_active"
    assert reads(state, "infirmary") == "live_market_hire", "a building nobody hired is in hand"
    assert reads(state, "kogge", other) == "live_market_hire", (
        "the other seat is handed a building this one hired")
    (guild,) = [step for step in turn_steps(state, config) if step.building_id == "guild"]
    state = apply_turn_step(state, config, guild)
    assert reads(state, "guild") != "own_active", "a Guild hired is read as a Guild owned"

    # AND A ROUTE HIRED BY THE WHOLE TURN, once that turn is resolved.
    whole = [turn for turn in _turns(scenario.state, config).values()
             if turn.sow_route_building_id == "kogge" and _names_a_hire(turn)][0]
    resolved = apply_action(scenario.state, whole, config).state
    assert "kogge" in resolved.turn_progress.used_buildings
    assert reads(resolved, "kogge") != "own_active", (
        "a turn that is over still holds the route it hired")


def test_every_lookup_in_the_transition_goes_through_the_one_seam() -> None:
    """Falsified by a twentieth place that asks about a building and forgets the hire.

    A BUILDING HIRED IN A STEP IS IN HAND BECAUSE ONE FUNCTION SAYS SO. Every enumerator and every
    check in the transition asks `_source_this_turn`, and the position's own answer --
    `building_ability_source` -- is read exactly once, inside it. A lookup added beside the seam
    would offer a fee already paid, in one corner of one duty.

    AND THE BOARD'S DOOR ASKS FOR THE STEPS, in the two places it reads a position's steps: the
    list a session offers and the replay that matches a decision against it.
    """
    source = pathlib.Path(transition_module.__file__).read_text(encoding="utf-8")
    calls = [match.start() for match in re.finditer(r"\bbuilding_ability_source\(", source)]
    assert len(calls) == 1, "%d direct lookups in transition.py" % len(calls)
    seam = source.index("def _source_this_turn(")
    assert seam < calls[0] < source.index("\ndef ", seam + 1), (
        "the one direct lookup is not inside the seam")
    assert source.count("_source_this_turn(") >= 18

    door = pathlib.Path(transcript_module.__file__).read_text(encoding="utf-8")
    assert len(re.findall(r"\bturn_steps\(", door)) == 2
    assert door.count("hires_for_the_turn=True") == 2, (
        "a board's list of steps, or the replay of one, does not ask for the hires")
