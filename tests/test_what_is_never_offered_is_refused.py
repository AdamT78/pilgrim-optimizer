"""Four payments the engine took and never offered, refused.

A TURN HANDED BACK WAS CHECKED BY CODE THAT HAD NOT BEEN TOLD WHAT THE OFFERS KNEW. The list of
turns a seat is offered asks whether the Bank's one transaction is spent, asks the stock as it
stands, hires a Bank by a step, and names a payment on every step that owes one. Reading a turn
back asked none of the four, so each had a second spelling that no board could reach and any
hand-made turn or replayed transcript could: `tools/audits/offered_against_accepted.py` counted
them, 76,491 over its grids and 5,643 over the saved positions -- and 122 more there that it had
read as left out on purpose, each a second fee paid out of what the action earned.

THEY ARE REFUSED HERE BY WHAT THEY ARE, each beside the spelling that is offered. The audit's
figures for the four are nought now and stay pinned at nought, but a nought only says nothing was
found; these say what is turned away and what is said to it.

- the Bank paying a duty's cost after a step paid a fee in its silver: one transaction a turn;
- a fee paid out of what the action itself earns, which a seat could do in the Bank's silver or
  where the Merchant lets it choose the resource: ruled 28 December 2026, a hire's fee is paid at
  the moment of hiring and no payment is delayed;
- a Bank hired on the action that then pays with it: a Bank that is not the seat's own is hired
  by a step, which is the one way in since the hire became a step;
- a step that names no payment where no Wagon Yard is held: no payment named is how a step says
  the Wagon Yard settled it, and it was charged the fee and marked a Wagon Yard used.

Branch C of "Before step 3" in ui/board_v2/docs/buildings_brief.md. Nothing on offer changed.
"""

from __future__ import annotations

import dataclasses

import pytest

from pilgrim.model.actions import AlmsThresholdStep, FullTurnAction
from pilgrim.rules.transition import apply_action, apply_turn_step, legal_actions, turn_steps
from pilgrim.rules.validation import TransitionValidationError
from tools.audits import offered_against_accepted as audit


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return audit.folder_for_positions(tmp_path_factory.mktemp("never_offered"))


def _turns(state, config) -> list[FullTurnAction]:
    return [turn for turn in legal_actions(state, config) if isinstance(turn, FullTurnAction)]


def _steps(state, config, building: str) -> list:
    return [
        step
        for step in turn_steps(state, config)
        if not isinstance(step, AlmsThresholdStep) and step.building_id == building
    ]


def _stock(state) -> tuple[int, int, int]:
    """The first seat's stock, whoever is to move: stone, silver, wheat."""
    held = state.players[0].resources
    return (held.stone, held.silver, held.wheat)


def _with_the_bank(turn: FullTurnAction, *, source: str | None, silver: int, **fees: str):
    paid = dict(turn.hire_payments)
    paid.update(fees)
    return dataclasses.replace(
        turn,
        bank_payment_building_id="bank",
        bank_payment_building_source=source,
        bank_payment_replaced_resource="wheat",
        bank_payment_silver_amount=silver,
        hire_payments=tuple(sorted(paid.items())),
    )


def test_a_bank_that_paid_a_fee_does_not_pay_the_duty_as_well(folder) -> None:
    """Falsified by a turn read back that does not ask whether the Bank is spent.

    THE STONE YARD IS HIRED BY A STEP, IN WHEAT OR IN THE BANK'S SILVER. After the wheat the Bank
    is unspent and the Construct that follows is offered with its stone in silver. After the
    silver it is spent: nothing with the Bank is offered, and the very turns offered the other
    way are refused when handed in.
    """
    scenario = audit.position(folder, audit.NAMED[audit.ACCEPTED_BANK_SPENT])
    sale = [
        step
        for step in _steps(scenario.state, scenario.config, "stone_yard")
        if step.direction == "sell_stone" and step.amount == 1
    ]
    assert sorted(step.hire_payment for step in sale) == ["silver", "wheat"]
    after = {
        step.hire_payment: apply_turn_step(scenario.state, scenario.config, step) for step in sale
    }

    banked = [
        turn
        for turn in _turns(after["wheat"], scenario.config)
        if turn.bank_payment_silver_amount is not None
    ]
    assert len(banked) == 4, "the Bank's turns after the fee in wheat: %d, expected 4" % len(banked)
    assert not [
        turn
        for turn in _turns(after["silver"], scenario.config)
        if turn.bank_payment_silver_amount is not None
    ]
    for turn in banked:
        with pytest.raises(TransitionValidationError, match="settles one transaction a turn"):
            apply_action(after["silver"], turn, scenario.config)


def test_a_fee_in_the_banks_silver_is_paid_before_the_action(folder) -> None:
    """Falsified by a hire settled after the duty has paid out. Ruled 28 December 2026.

    THE SAME TURN, WITH A SILVER AND WITHOUT ONE. The Mint's fee is owed in wheat and a Bank is in
    hand, so it may be paid in silver. Holding a silver, the seat is offered that and it is taken.
    Holding none, it is not offered -- it never was -- and the same turn handed in is refused,
    where it used to be paid out of the silver the Mint had just helped the silversmith earn.
    """
    case = audit.Case(
        holds=("bank",), opponent_holds=("mint",), acolytes_at=0, acolytes=2, stock=(2, 1, 2)
    )

    def in_silver(scenario) -> list[FullTurnAction]:
        return [
            turn
            for turn in _turns(scenario.state, scenario.config)
            if turn.hired_building_id == "mint" and dict(turn.hire_payments)["mint"] == "silver"
        ]

    holding = audit.position(folder, case)
    hires = in_silver(holding)
    assert len(hires) == 1, "%d turns pay the Mint in silver, expected the one" % len(hires)
    apply_action(holding.state, hires[0], holding.config)

    without = audit.position(folder, dataclasses.replace(case, stock=(2, 0, 2)))
    assert not in_silver(without)
    with pytest.raises(TransitionValidationError, match="Resources cannot be negative"):
        apply_action(without.state, hires[0], without.config)


def test_a_fee_the_seat_may_choose_is_chosen_from_what_it_holds() -> None:
    """Falsified by the same, where the Merchant lets the fee be paid in any resource.

    A SAVED POSITION, BECAUSE THE CHOICE IS THE MERCHANT'S SPACE AND THE MADE BOARD HAS NONE. The
    seat holds six stone, a silver and no wheat, and the Well may be hired in whichever it likes.
    Stone is offered and taken. Wheat is not offered, and handed in it used to be taken all the
    same -- one of the wheat the Well had just helped produce -- and is refused.
    """
    scenario = audit.load_scenario(
        str(audit.ROOT / "scenarios" / "deep_round_eighteen_seed_seven_two_player_001.json")
    )
    assert audit._stock(scenario.state, scenario.state.active_player) == (6, 1, 0)
    in_stone = [
        turn
        for turn in _turns(scenario.state, scenario.config)
        if turn.resolution.value == "produce_wheat" and turn.hire_payments == (("well", "stone"),)
    ]
    # SIX WALKS REACH THE TILE, and the Well is hired the same way on each.
    assert len(in_stone) == 6, "%d turns hire the Well in stone, expected 6" % len(in_stone)
    offered = set(_turns(scenario.state, scenario.config))
    for turn in in_stone:
        apply_action(scenario.state, turn, scenario.config)
        in_wheat = dataclasses.replace(turn, hire_payments=(("well", "wheat"),))
        assert in_wheat not in offered
        with pytest.raises(TransitionValidationError, match="Resources cannot be negative"):
            apply_action(scenario.state, in_wheat, scenario.config)


def test_a_bank_is_hired_by_a_step_and_not_by_the_action_it_pays_for(folder) -> None:
    """Falsified by an action that names a Bank nobody has hired and pays with it.

    A BANK IN THE MARKET, AND AN ORDINATION THAT WANTS IT. Named on the action with its fee beside
    it -- the old way in -- it is refused. Hired by its step, the same ordination pays a wheat in
    silver; and it names no source for the Bank then, because the step did.
    """
    scenario = audit.position(folder, audit.NAMED[audit.ACCEPTED_BANK_ON_THE_ACTION])
    mission = [
        turn
        for turn in _turns(scenario.state, scenario.config)
        if turn.resolution.value == "ordination" and turn.ordination_steps == ("mission",)
    ]
    assert len(mission) == 1
    for fee in audit.RESOURCES:
        with pytest.raises(TransitionValidationError, match="hired by a step of its own"):
            apply_action(
                scenario.state,
                _with_the_bank(mission[0], source="market", silver=1, bank=fee),
                scenario.config,
            )

    hire = [
        step for step in _steps(scenario.state, scenario.config, "bank")
        if step.hire_payment == "wheat"
    ]
    assert len(hire) == 1
    hired = apply_turn_step(scenario.state, scenario.config, hire[0])
    assert _stock(hired) == (0, 3, 1)
    taken = apply_action(
        hired, _with_the_bank(mission[0], source=None, silver=1), scenario.config
    ).state
    assert _stock(taken) == (0, 2, 1), "a wheat's worth in silver: %s" % (_stock(taken),)
    with pytest.raises(TransitionValidationError, match="named by no source"):
        apply_action(
            hired, _with_the_bank(mission[0], source="market", silver=1), scenario.config
        )


def test_a_step_that_names_no_payment_is_the_wagon_yards_or_is_refused(folder) -> None:
    """Falsified by an unpaid step charged the fee, and by one that marks a Wagon Yard not held.

    NO PAYMENT NAMED IS HOW A STEP SAYS THE WAGON YARD SETTLED IT. Without a Wagon Yard every
    Stone Yard step on offer names its payment, and the same step with the payment taken off is
    refused. With one, the unpaid step is on offer, costs no fee, and spends the Wagon Yard.
    """
    case = audit.NAMED[audit.ACCEPTED_UNPAID_STEP]
    scenario = audit.position(folder, case)
    offered = _steps(scenario.state, scenario.config, "stone_yard")
    assert offered and all(step.hire_payment is not None for step in offered)
    for step in offered:
        with pytest.raises(TransitionValidationError, match="no Wagon Yard is in hand"):
            apply_turn_step(
                scenario.state, scenario.config, dataclasses.replace(step, hire_payment=None)
            )

    held = audit.position(folder, dataclasses.replace(case, holds=("bank", "wagon_yard")))
    free = [
        step
        for step in _steps(held.state, held.config, "stone_yard")
        if step.hire_payment is None and step.direction == "sell_stone" and step.amount == 1
    ]
    assert len(free) == 1
    after = apply_turn_step(held.state, held.config, free[0])
    # ONE STONE SOLD FOR ONE SILVER AND NOTHING PAID TO HIRE: 2/1/1 becomes 1/2/1.
    assert _stock(after) == (1, 2, 1)
    assert {"stone_yard", "wagon_yard"} <= after.turn_progress.used_buildings
