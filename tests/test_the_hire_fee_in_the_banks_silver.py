"""What a hire's fee could be paid in, published beside the row that says whether it is usable.

THE ROW AND THE OFFERS HAVE TO AGREE ABOUT WHAT CAN BE HIRED. `building_ability_in_turn` refuses a
hire the seat cannot pay in the Merchant's resource, and the enumeration then lifts that refusal
where a Bank is in hand and offers the hire in silver. The board drew the row: a grey hire mark
over a step the engine was offering. `hire_payable_with` is the engine's own answer to "paid in
what", held against the seat's stock, and it is what the board lights the mark by.
"""

from __future__ import annotations

import pytest

from pilgrim.io.board.buildings import capture_buildings
from pilgrim.model.actions import FullTurnAction
from pilgrim.rules.transition import (
    apply_turn_step,
    hire_payment_resources,
    legal_actions,
    turn_steps,
)
from tools.audits import offered_against_accepted as audit


@pytest.fixture()
def folder(tmp_path):
    return audit.folder_for_positions(tmp_path)


def _row(state, config, building: str) -> dict:
    rows = [row for row in capture_buildings(state, config)["buildings"] if row["id"] == building]
    assert len(rows) == 1, "%s has %d rows" % (building, len(rows))
    return rows[0]


def _offered_in(state, config, building: str) -> set[str]:
    """Every resource some step or turn on offer pays this building's fee in."""
    paid = {
        str(step.hire_payment)
        for step in turn_steps(state, config)
        if step.building_id == building and step.hire_payment is not None
    }
    for turn in legal_actions(state, config):
        if isinstance(turn, FullTurnAction):
            paid |= {str(how) for what, how in turn.hire_payments if what == building}
    return paid


# THE HAND, THE BUILDING ASKED ABOUT, AND WHAT ITS FEE COULD BE PAID IN. The Merchant names wheat
# in every one of them; stock is stone, silver, wheat.
WAYS = {
    "a Bank, two silver and no wheat": (
        dict(holds=("bank",), market=("guild",), stock=(0, 2, 0)), "guild", ["silver"]),
    "a Bank, silver and wheat": (
        dict(holds=("bank",), market=("guild",), stock=(0, 2, 1)), "guild", ["wheat", "silver"]),
    "wheat and no Bank": (
        dict(holds=(), market=("guild",), stock=(0, 2, 1)), "guild", ["wheat"]),
    "silver and no Bank": (
        dict(holds=(), market=("guild",), stock=(0, 2, 0)), "guild", []),
    "a Bank and nothing to pay with": (
        dict(holds=("bank",), market=("guild",), stock=(0, 0, 0)), "guild", []),
    "a Bank on the market is not in hand": (
        dict(holds=(), market=("bank", "guild"), stock=(0, 2, 0)), "guild", []),
    "a Well, which a turn carries": (
        dict(holds=("bank",), market=("well",), stock=(0, 2, 0), acolytes_at=0), "well",
        ["silver"]),
}


@pytest.mark.parametrize("which", sorted(WAYS))
def test_the_row_says_what_the_fee_could_be_paid_in(which: str, folder) -> None:
    """Falsified by a row that calls a hire unusable while the engine offers it in silver.

    AND BY ONE THAT NAMES A RESOURCE THE SEAT DOES NOT HOLD. `hire_payment_resources` says which
    resources may settle the fee and does not look in the purse -- a seat with a Bank and no
    silver is told "silver" -- so the row holds each answer against the stock.

    AND WHAT THE OFFERS PAY IN IS NEVER MORE THAN THE ROW SAYS. A step or a turn paying this fee
    in a resource the row left out would be a hire the board draws as one that cannot be made.
    """
    case, building, ways = WAYS[which]
    scenario = audit.position(folder, audit.Case(**case))
    row = _row(scenario.state, scenario.config, building)
    assert row["hire_payable_with"] == ways, "%s: %s" % (which, row["hire_payable_with"])
    offered = _offered_in(scenario.state, scenario.config, building)
    assert offered <= set(ways), (
        "%s: the engine offers the fee in %s and the row says %s"
        % (which, sorted(offered), ways))
    if ways == ["silver"]:
        # THE CASE THIS IS FOR. The engine's own row is unchanged -- it still says the Merchant's
        # resource is not in the seat -- and the offer is there all the same.
        assert row["usable"] is False and row["reason"] == "insufficient_resource", row
        assert row["hire_resource"] == "wheat"
        assert offered == {"silver"}, "%s: nothing on offer pays it in silver" % which


def test_a_bank_that_has_paid_one_fee_pays_no_other(folder) -> None:
    """Falsified by a second hire lit on the strength of a transaction already spent.

    THE SCRIPTORIUM IS HIRED FIRST AND THE GUILD ASKED ABOUT, AND NOT THE OTHER WAY ROUND. The
    Guild's own effect moves the Merchant, who then names a different resource -- silver, on
    this board -- and a fee owed in silver is paid in silver by anybody.
    """
    scenario = audit.position(
        folder, audit.Case(holds=("bank",), market=("guild", "scriptorium"), stock=(0, 3, 0)))
    for building in ("guild", "scriptorium"):
        assert _row(scenario.state, scenario.config, building)["hire_payable_with"] == [
            "silver"], building
    in_silver = [
        step for step in turn_steps(scenario.state, scenario.config)
        if step.building_id == "scriptorium" and step.hire_payment == "silver"
    ]
    assert len(in_silver) == 1
    after = apply_turn_step(scenario.state, scenario.config, in_silver[0])
    assert after.player_state(after.active_player).resources.silver == 2
    row = _row(after, scenario.config, "guild")
    assert row["hire_resource"] == "wheat", "the Merchant moved, so this asks nothing"
    assert row["hire_payable_with"] == [], (
        "the Bank's one transaction is spent and the Guild's fee still reads as payable in %s"
        % row["hire_payable_with"])
    assert not _offered_in(after, scenario.config, "guild")
    # AND THE BUILDING JUST HIRED IS NOT A HIRE ANY MORE. Its row is refused for a reason that
    # has nothing to do with price, and a way to pay beside it would light a mark on a card
    # already in effect.
    hired = _row(after, scenario.config, "scriptorium")
    assert hired["usable"] is False and hired["reason"] != "insufficient_resource", hired
    assert hired["hire_payable_with"] == [], hired


def test_a_building_already_hired_is_not_priced_again(folder) -> None:
    """Falsified by a way to pay printed beside a building that is in effect for the turn.

    THE ENGINE'S ANSWER IS ABOUT THE POSITION AND THE ROW IS ABOUT THE TURN. Asked what may
    settle the Scriptorium's fee, `hire_payment_resources` says wheat while there is wheat --
    before the hire and after it, because it does not know the turn has made one. The row does:
    it is refused as in effect for the rest of the turn, and a fee it "could be paid in" beside
    that would light the hire mark on a card already hired.
    """
    scenario = audit.position(
        folder, audit.Case(holds=(), market=("scriptorium",), stock=(0, 0, 2)))
    assert _row(scenario.state, scenario.config, "scriptorium")["hire_payable_with"] == ["wheat"]
    hire = [step for step in turn_steps(scenario.state, scenario.config)
            if step.building_id == "scriptorium"]
    assert len(hire) == 1 and hire[0].hire_payment == "wheat"
    after = apply_turn_step(scenario.state, scenario.config, hire[0])
    assert after.player_state(after.active_player).resources.wheat == 1
    assert hire_payment_resources(after, scenario.config, building_key="scriptorium") == (
        "wheat",), "the engine no longer prices a building already hired, so this asks nothing"
    row = _row(after, scenario.config, "scriptorium")
    assert row["usable"] is False and row["reason"] == "effect_applies_for_rest_of_turn", row
    assert row["hire_payable_with"] == [], row


def test_a_card_that_is_not_a_hire_can_be_paid_for_in_nothing(folder) -> None:
    """Falsified by a way to pay printed beside a building the seat holds, or one not yet live."""
    scenario = audit.position(
        folder, audit.Case(holds=("bank",), market=("guild",), stock=(0, 2, 1)))
    rows = capture_buildings(scenario.state, scenario.config)["buildings"]
    assert all("hire_payable_with" in row for row in rows), "a row is missing the field"
    assert _row(scenario.state, scenario.config, "bank")["hire_payable_with"] == []
    for row in rows:
        if row["hire_payable_with"]:
            assert row["payable_to"] is not None and row["id"] != "bank", row
    waiting = [row for row in rows if row["live_round"] is not None
               and row["live_round"] > scenario.state.timing.round_number]
    assert waiting, "no building here is still to arrive, so that half is not asked"
    assert all(row["hire_payable_with"] == [] for row in waiting)
