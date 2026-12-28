"""The turns the engine took and never offered, offered -- and the one it offered and refused.

A HIRE THAT RODE ON THE DUTY ACTION WAS WEIGHED AGAINST THE DUTY BY HAND. A Mill, an Infirmary, a
Chapter House or one of the four bonus buildings hired on the action was an option with no
position behind it, and each duty put the hire, the Wagon Yard and the Bank together in its own
lines. The pairs nobody wrote were turns a seat could take and was not offered:

- a building hired free by the Wagon Yard, with the Bank paying the duty -- refused by name;
- a building hired for its fee, with the Bank paying the duty -- offered only where the seat
  could have shown the wheat itself, because only the seat that hired nothing had its silver
  counted towards the steps it could reach;
- a Bank hired at the market for a resource, asked to pay in that resource -- refused as never
  worth doing, which for more than its fee is false and for exactly its fee is a judgement.

And one that was offered and could not be taken: a fee in the Bank's silver and the duty in it
as well, two transactions, because the Bank was asked about the position before the hire.

THE HIRES ARE SETTLED FIRST NOW, AGAINST THE POSITION AS IT STANDS, and the duty is priced out of
what is left -- which is what a committed step has always done, and why none of these was ever
wrong for a step. Ruled 27 and 28 December 2026: a seat may hire several buildings in a turn,
each is used once, and how a building came to hand is not a fact about how the turn is paid.

Branch D of "Before step 3" in ui/board_v2/docs/buildings_brief.md. Each turn here is held by
what it is and what it leaves; `tests/test_offered_against_accepted.py` holds that nothing of
the kind is found anywhere else.
"""

from __future__ import annotations

import dataclasses
import json

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import AlmsThresholdStep, FullTurnAction
from pilgrim.rules.transition import apply_action, apply_turn_step, legal_actions, turn_steps
from pilgrim.rules.validation import TransitionValidationError
from tools.audits import offered_against_accepted as audit


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return audit.folder_for_positions(tmp_path_factory.mktemp("accepted_is_offered"))


def _ordinations(state, config) -> list[FullTurnAction]:
    return [
        turn
        for turn in legal_actions(state, config)
        if isinstance(turn, FullTurnAction) and turn.resolution.value == "ordination"
    ]


def _stock(state) -> tuple[int, int, int]:
    """The first seat's stock, whoever is to move: stone, silver, wheat."""
    held = state.players[0].resources
    return (held.stone, held.silver, held.wheat)


def _fee(turn: FullTurnAction) -> str | None:
    """How the building this turn hires was settled: `free`, a resource, or nothing hired."""
    if turn.hired_building_id is None:
        return None
    if turn.free_hire_target_building_id == turn.hired_building_id:
        return "free"
    return dict(turn.hire_payments)[turn.hired_building_id]


def _paid(turn: FullTurnAction) -> tuple:
    """What the turn is and how it is paid: steps, the hire, its fee, the Bank's silver."""
    return (
        len(turn.ordination_steps),
        turn.hired_building_id,
        _fee(turn),
        turn.bank_payment_silver_amount,
    )


def _left_by(state, config, turns) -> dict[tuple, set[tuple[int, int, int]]]:
    """Each way of paying on offer, and the stock it leaves."""
    left: dict[tuple, set[tuple[int, int, int]]] = {}
    for turn in turns:
        left.setdefault(_paid(turn), set()).add(_stock(apply_action(state, turn, config).state))
    return left


def test_the_wagon_yards_free_hire_and_the_banks_silver_on_one_turn(tmp_path) -> None:
    """Falsified by the pairing the ruling was asked about going unoffered again.

    THE EXAMPLE THE RULING WAS GIVEN ON. A Wagon Yard and a Bank held, an Infirmary in the market,
    a tile at parity worth one step, one wheat and two silver. The Wagon Yard hires the Infirmary
    for no fee, the Infirmary adds a step, and the Bank pays a wheat of the two in silver: two
    ordinations for a wheat and a silver. The engine offered one ordination and no more.
    """
    written = json.loads(
        (
            audit.ROOT
            / "scenarios"
            / "wagon_yard_active_free_hire_market_infirmary_ordination_001.json"
        ).read_text(encoding="utf-8")
    )
    seat = written["initial_state"]["players"]["player_one"]
    seat["player_board_slots"]["active_buildings"] = ["wagon_yard", "bank"]
    seat["resources"] = {"stone": 0, "silver": 2, "wheat": 1}
    seat["workforce"]["village"] = 3
    path = audit.folder_for_positions(tmp_path) / "the_example.json"
    path.write_text(json.dumps(written), encoding="utf-8")
    scenario = load_scenario(str(path))

    left = _left_by(scenario.state, scenario.config, _ordinations(scenario.state, scenario.config))
    # ONE STEP, IN THE WHEAT OR IN A SILVER, as it always was.
    assert left[(1, None, None, None)] == {(0, 2, 0)}
    assert left[(1, None, None, 1)] == {(0, 1, 1)}
    # AND TWO, THE INFIRMARY FREE: a wheat and a silver, or both in silver and the wheat kept.
    assert left[(2, "infirmary", "free", 1)] == {(0, 1, 0)}
    assert left[(2, "infirmary", "free", 2)] == {(0, 0, 1)}
    # THE INFIRMARY'S FEE IS A WHEAT HERE, so paid for it leaves nothing to ordain with but
    # silver: the fee in the wheat and both steps in silver.
    assert left[(2, "infirmary", "wheat", 2)] == {(0, 0, 0)}
    assert set(left) == {
        (1, None, None, None),
        (1, None, None, 1),
        (2, "infirmary", "free", 1),
        (2, "infirmary", "free", 2),
        (2, "infirmary", "wheat", 2),
    }, sorted(left, key=repr)


def test_a_building_hired_free_may_have_its_duty_paid_by_the_bank(folder) -> None:
    """Falsified by the free hire being refused the Bank, by name or by any other road.

    The made position the audit found it in: the tile is contested, so a silver goes to it, and
    the two steps are a wheat and the last silver.
    """
    scenario = audit.position(folder, audit.NAMED[audit.FREE_HIRE_NO_BANK])
    left = _left_by(scenario.state, scenario.config, _ordinations(scenario.state, scenario.config))
    assert left[(2, "infirmary", "free", 1)] == {(0, 0, 0)}
    assert (2, "infirmary", "free", None) not in left, "two wheat are not held"


def test_a_building_hired_for_its_fee_may_have_its_duty_paid_by_the_bank(folder) -> None:
    """Falsified by silver counting towards the steps only for the seat that hired nothing.

    One wheat and three silver, the tile contested. The wheat is the Infirmary's fee and the two
    steps are both in silver; or the fee is in the Bank's silver, and then the Bank is spent and
    the one wheat left ordains once -- which the Infirmary was not hired for, so it is not there.
    """
    scenario = audit.position(folder, audit.NAMED[audit.PAID_HIRE_NO_BANK])
    left = _left_by(scenario.state, scenario.config, _ordinations(scenario.state, scenario.config))
    assert left[(2, "infirmary", "wheat", 2)] == {(0, 0, 0)}
    assert [paid for paid in left if paid[1] == "infirmary"] == [(2, "infirmary", "wheat", 2)]


def test_the_bank_is_not_offered_twice_on_one_turn(folder) -> None:
    """Falsified by a turn on offer that pays a fee and a duty in the Bank's silver.

    Two wheat and three silver. The fee in the Bank's silver and both steps in wheat is one
    transaction and is offered; a step in silver as well was offered too, and was refused when
    it was taken. Every turn this position offers can be taken.
    """
    scenario = audit.position(folder, audit.NAMED[audit.OFFERED_AND_REFUSED])
    turns = _ordinations(scenario.state, scenario.config)
    left = _left_by(scenario.state, scenario.config, turns)
    assert left[(2, "infirmary", "silver", None)] == {(0, 1, 0)}
    assert not [paid for paid in left if paid[2] == "silver" and paid[3] is not None]
    for turn in legal_actions(scenario.state, scenario.config):
        if isinstance(turn, FullTurnAction):
            apply_action(scenario.state, turn, scenario.config)


# A SILVER FOR THE FEE AND A SILVER FOR THE TILE: the Merchant names silver and the tile is held in
# the minority. The hand, the building, how many turns hire it with two silver in hand.
TILE_SILVER = {
    "the Well on a Produce": (
        audit.Case(
            holds=(), market=("well",), acolytes_at=0, acolytes=2, stock=(0, 2, 0),
            contested_at=1, merchant=2,
        ),
        "well",
        1,
    ),
    "the Infirmary on an Allocation": (
        audit.Case(
            holds=(), market=("infirmary",), acolytes_at=6, acolytes=1, stock=(0, 2, 0),
            contested_at=7, merchant=2,
        ),
        "infirmary",
        6,
    ),
}


@pytest.mark.parametrize("which", sorted(TILE_SILVER))
def test_the_tiles_silver_is_asked_of_what_the_hire_has_left(which: str, folder) -> None:
    """Falsified by a hire on offer that leaves nothing to pay the tile with.

    THE FEE IS PAID FIRST AND THE TILE OUT OF WHAT IS LEFT. With two silver the building is hired
    and the tile paid, and none is left. With one, the fee would take it: the hire is not on
    offer, and the same turn handed in is refused. No made grid has a rival on a Produce or an
    Allocation tile, so this is the only place the two silvers meet.
    """
    case, building, turns_that_hire = TILE_SILVER[which]
    scenario = audit.position(folder, case)

    def hires(position) -> list[FullTurnAction]:
        return [
            turn
            for turn in legal_actions(position.state, position.config)
            if isinstance(turn, FullTurnAction) and turn.hired_building_id == building
        ]

    offered = hires(scenario)
    assert len(offered) == turns_that_hire, "%s: %d turns hire it" % (which, len(offered))
    for turn in offered:
        assert dict(turn.hire_payments) == {building: "silver"}
        assert _stock(apply_action(scenario.state, turn, scenario.config).state)[1] == 0

    one_silver = audit.position(folder, dataclasses.replace(case, stock=(0, 1, 0)))
    assert not hires(one_silver)
    for turn in offered:
        with pytest.raises(TransitionValidationError):
            apply_action(one_silver.state, turn, one_silver.config)


def _hired_the_bank(scenario):
    """The position after the step that hires the Bank from the market."""
    steps = [
        step
        for step in turn_steps(scenario.state, scenario.config)
        if not isinstance(step, AlmsThresholdStep) and step.building_id == "bank"
    ]
    assert [(step.source, step.hire_payment) for step in steps] == [("market", "wheat")]
    return apply_turn_step(scenario.state, scenario.config, steps[0])


def test_a_bank_hired_for_a_wheat_may_buy_more_wheat_than_it_cost(folder) -> None:
    """Falsified by the Bank being refused the coin it was hired in, where that is a gain.

    One wheat and two silver. The wheat ordains once. Or it hires the Bank, and the two silver
    then ordain twice -- a step the seat could not otherwise take, refused because the same
    refusal covered the case where it buys nothing.
    """
    scenario = audit.position(folder, audit.NAMED[audit.OWN_COIN_FOR_MORE])
    unhired = _ordinations(scenario.state, scenario.config)
    assert max(len(turn.ordination_steps) for turn in unhired) == 1

    hired = _hired_the_bank(scenario)
    assert _stock(hired) == (0, 2, 0)
    left = _left_by(hired, scenario.config, _ordinations(hired, scenario.config))
    assert left[(2, None, None, 2)] == {(0, 0, 0)}
    assert left[(1, None, None, 1)] == {(0, 1, 0)}
    assert set(left) == {(2, None, None, 2), (1, None, None, 1)}


def test_a_bank_hired_for_a_wheat_may_pay_a_wheat(folder) -> None:
    """Falsified by a legal payment being refused because the turn would have gone better without.

    Two wheat and three silver. Hiring the Bank for a wheat and then paying a wheat in silver is a
    wheat and a silver where a wheat would have done, and it is the seat's to do: the Bank is
    hired by then, and what it may pay is asked of the position as it stands. Ruled 28 December
    2026. Whether to walk into it is the search's question.
    """
    scenario = audit.position(folder, audit.NAMED[audit.OWN_COIN_ONE_FOR_ONE])
    hired = _hired_the_bank(scenario)
    assert _stock(hired) == (0, 3, 1)
    left = _left_by(hired, scenario.config, _ordinations(hired, scenario.config))
    # THE ONE STEP: in the wheat that is left, or in a silver and the wheat kept.
    assert left[(1, None, None, None)] == {(0, 3, 0)}
    assert left[(1, None, None, 1)] == {(0, 2, 1)}
    # AND TWO: the wheat and a silver, or both in silver.
    assert left[(2, None, None, 1)] == {(0, 2, 0)}
    assert left[(2, None, None, 2)] == {(0, 1, 1)}
