"""Which card in the seat's hand would take a hire for nothing, published beside the row.

THE ROW AND THE OFFERS HAVE TO AGREE ABOUT WHAT CAN BE HIRED, and this is the second place they
did not. `building_ability_in_turn` refuses a hire the seat cannot pay for; the enumeration then
lifts that refusal where a Wagon Yard is in hand with its free hire unspent, and offers the hire
at no fee. The board drew the row: a grey hire mark over a turn the engine was offering, and no
press that reached it. `hire_free_with` is the engine's own answer to "freed by what", and the
board lights the mark by it once that card's bolt has been pressed.
"""

from __future__ import annotations

import pytest

from pilgrim.io.board.buildings import capture_buildings
from pilgrim.model.actions import FullTurnAction
from pilgrim.rules.transition import (
    apply_turn_step,
    hire_freed_by,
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


def _offered_free(state, config, building: str) -> bool:
    """Whether some step or turn on offer hires this building and pays nothing for it."""
    for step in turn_steps(state, config):
        if step.building_id == building and step.source != "own_active" \
                and step.hire_payment is None:
            return True
    for turn in legal_actions(state, config):
        if isinstance(turn, FullTurnAction) and turn.free_hire_target_building_id == building:
            return True
    return False


# THE HAND, THE BUILDING ASKED ABOUT, WHAT WOULD FREE IT AND WHY THE ROW REFUSES IT. Stock is
# stone, silver, wheat; the Merchant names wheat at 1, stone at 3 and nothing at 8.
FREED = {
    "a Wagon Yard, and none of the Merchant's stone": (
        dict(holds=("wagon_yard",), market=("infirmary",), stock=(0, 0, 3), merchant=3),
        "infirmary", "wagon_yard", "insufficient_resource"),
    "a Wagon Yard, and the Merchant names nothing": (
        dict(holds=("wagon_yard",), market=("infirmary",), stock=(0, 0, 3), merchant=8),
        "infirmary", "wagon_yard", "merchant_resource_none"),
    "a Wagon Yard, and a hire the seat could also pay for": (
        dict(holds=("wagon_yard",), market=("infirmary",), stock=(0, 0, 3)),
        "infirmary", "wagon_yard", ""),
    "a Wagon Yard, and a Guild with nothing in hand": (
        dict(holds=("wagon_yard",), market=("guild",), stock=(0, 0, 0)),
        "guild", "wagon_yard", "insufficient_resource"),
    "a Wagon Yard, and the other seat's Infirmary": (
        dict(holds=("wagon_yard",), opponent_holds=("infirmary",), stock=(0, 0, 3), merchant=3),
        "infirmary", "wagon_yard", "insufficient_resource"),
    "no Wagon Yard": (
        dict(holds=(), market=("infirmary",), stock=(0, 0, 3), merchant=3),
        "infirmary", None, "insufficient_resource"),
    "a Wagon Yard on the market is not in hand": (
        dict(holds=(), market=("infirmary", "wagon_yard"), stock=(0, 0, 3), merchant=3),
        "infirmary", None, "insufficient_resource"),
    "an Infirmary the seat owns is not hired at all": (
        dict(holds=("wagon_yard", "infirmary"), market=("guild",), stock=(0, 0, 3)),
        "infirmary", None, ""),
    "the Wagon Yard does not free itself": (
        dict(holds=("wagon_yard",), market=("infirmary",), stock=(0, 0, 3)),
        "wagon_yard", None, ""),
}


@pytest.mark.parametrize("which", sorted(FREED))
def test_the_row_says_which_card_would_take_the_hire_for_nothing(which: str, folder) -> None:
    """Falsified by a row that calls a hire unusable and says nothing of the card that frees it.

    AND BY ONE THAT NAMES A CARD THE SEAT DOES NOT HOLD, or names one for a building that is not
    hired at all. The answer is the engine's -- whether a Wagon Yard is in hand, whether it is
    spent, which refusals it lifts -- and the row carries it.

    AND WHERE THE ROW NAMES ONE, THE ENGINE OFFERS THAT HIRE AT NO FEE, and where it names none
    the engine offers no such thing. A row and an offer that disagreed would be a mark lit over
    nothing, or the grey mark this was written to end.
    """
    case, building, freed, reason = FREED[which]
    scenario = audit.position(folder, audit.Case(**case))
    row = _row(scenario.state, scenario.config, building)
    assert row["hire_free_with"] == freed, "%s: %r" % (which, row["hire_free_with"])
    assert str(row["reason"] or "") == reason, "%s: the row is refused as %r" % (
        which, row["reason"])
    if building != "wagon_yard" and "owns" not in which:
        assert _offered_free(scenario.state, scenario.config, building) is (freed is not None), (
            "%s: the row says %r and the engine's offers say otherwise" % (which, freed))


def test_a_wagon_yard_that_has_freed_one_hire_frees_no_other(folder) -> None:
    """Falsified by a second hire lit on the strength of a free hire already taken."""
    scenario = audit.position(
        folder, audit.Case(holds=("wagon_yard",), market=("guild", "infirmary"), stock=(0, 0, 0)))
    for building in ("guild", "infirmary"):
        assert _row(scenario.state, scenario.config, building)["hire_free_with"] == "wagon_yard"
    free = [step for step in turn_steps(scenario.state, scenario.config)
            if step.building_id == "guild" and step.hire_payment is None]
    assert len(free) == 1
    after = apply_turn_step(scenario.state, scenario.config, free[0])
    for building in ("guild", "infirmary", "wagon_yard"):
        assert _row(after, scenario.config, building)["hire_free_with"] is None, building
    assert hire_freed_by(after, scenario.config, building_key="infirmary") is None


def test_a_building_already_hired_is_not_one_a_wagon_yard_could_free(folder) -> None:
    """Falsified by a freeing card named beside a building that is in use for the turn.

    THE ENGINE'S ANSWER IS ABOUT THE POSITION AND THE ROW IS ABOUT THE TURN, which is the reason
    `hire_payable_with` gives and is the same one here. Asked whether a Wagon Yard would free the
    Guild, `hire_freed_by` says yes while the Wagon Yard is unspent -- before the Guild is hired
    and after it, because it does not know the turn has hired one. The row does: it is refused,
    and not on price.
    """
    scenario = audit.position(
        folder, audit.Case(holds=("wagon_yard",), market=("guild",), stock=(0, 0, 2)))
    paid = [step for step in turn_steps(scenario.state, scenario.config)
            if step.building_id == "guild" and step.hire_payment is not None]
    assert len(paid) == 1, "the Guild is not on offer for a price here"
    after = apply_turn_step(scenario.state, scenario.config, paid[0])
    row = _row(after, scenario.config, "guild")
    assert row["usable"] is False and str(row["reason"]) not in (
        "insufficient_resource", "merchant_resource_none"), row
    assert hire_freed_by(after, scenario.config, building_key="guild") == "wagon_yard", (
        "the engine's answer no longer needs holding against the row, and this guard with it")
    assert row["hire_free_with"] is None, row
