"""The order the Bank and the Mill are applied in, which is a rule and not an implementation note.

A MILL MUST NEVER MAKE A SEAT WORSE OFF. It used to. The Mill waived two wheat off an
Ordination's price and the Bank was only allowed to buy what the Mill left behind, so a seat with
an empty granary could not reach a turn THE SAME SEAT WITHOUT A MILL could have funded entirely
in silver: the waiver it could not use carried a holding requirement, and holding is the one
thing silver cannot buy. Worse, the board offered that turn and the engine then refused it.

SO THE BANK GOES FIRST. Its silver stands in for wheat the seat cannot show, the Mill discounts
whatever is still shown, and the seat holds what the Bank did not buy. These guards pin the
property rather than the arithmetic: the comparison below is against the same board with the
Mill taken away, so it keeps meaning the same thing if the prices ever change.
"""

from __future__ import annotations

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction
from pilgrim.model.enums import TurnResolutionType
from pilgrim.rules.transition import apply_action, legal_actions
from tools import play_server

_WITH_A_MILL = "scenarios/ordination_mill_and_bank_empty_granary_001.json"
_WITHOUT_A_MILL = "scenarios/ordination_bank_no_mill_empty_granary_001.json"
_SOME_GRAIN_SHOWN = "scenarios/ordination_mill_and_bank_two_wheat_shown_001.json"


def _ordination_prices(path: str) -> dict[int, tuple[int, int]]:
    """The cheapest silver-and-wheat price for each length of Ordination on offer."""
    scenario = load_scenario(path)
    seat = scenario.state.active_player
    held = scenario.state.player_state(seat).resources
    prices: dict[int, tuple[int, int]] = {}
    for action in legal_actions(scenario.state, scenario.config):
        if not isinstance(action, FullTurnAction):
            continue
        if action.resolution is not TurnResolutionType.ORDINATION:
            continue
        after = apply_action(scenario.state, action, scenario.config).state.player_state(seat)
        price = (held.silver - after.resources.silver, held.wheat - after.resources.wheat)
        steps = len(action.ordination_steps)
        prices[steps] = min(price, prices.get(steps, price))
    return prices


def test_a_mill_never_costs_a_seat_an_ordination_it_could_otherwise_buy() -> None:
    """The property, stated against the same board with the Mill removed.

    This is the guard that would have caught the bug. Both seats hold no wheat and five silver,
    and the only difference between the two scenarios is the Mill on the board.
    """
    with_mill = _ordination_prices(_WITH_A_MILL)
    without_mill = _ordination_prices(_WITHOUT_A_MILL)

    assert without_mill, "the Mill-less seat is offered no Ordination, so there is nothing to match"
    for steps, price in without_mill.items():
        assert steps in with_mill, (
            f"a seat owning a Mill cannot take a {steps}-step Ordination that the same seat "
            f"without one can: owning a building made it worse off"
        )
        assert with_mill[steps] <= price, (
            f"a {steps}-step Ordination costs {with_mill[steps]} with a Mill and {price} "
            f"without one: owning a building made it dearer"
        )


def test_an_empty_granary_pays_the_ordinary_price_in_silver() -> None:
    """The arithmetic behind the property, so a change to it is visible rather than silent."""
    assert _ordination_prices(_WITH_A_MILL) == {1: (1, 0), 2: (2, 0), 3: (3, 0)}


def test_the_mill_still_waives_what_the_seat_can_show() -> None:
    """The Bank going first must not cost the Mill its discount where the grain is in hand.

    Two wheat shown: the Mill covers both, so one and two moves are free and only the third is
    owed -- and the Bank buys that one for a single silver.
    """
    assert _ordination_prices(_SOME_GRAIN_SHOWN) == {1: (0, 0), 2: (0, 0), 3: (1, 0)}


def test_no_silver_is_offered_for_a_move_the_mill_would_have_waived() -> None:
    """Every offer, not just the cheapest, because this is about what a player is SHOWN.

    Applied without a limit, "the Bank goes first" would offer a seat silver it has no reason to
    spend -- a coin for a move the Mill was going to waive out of grain already in its hand. An
    offer nobody would take is a worse answer than no offer, so it is refused by name.
    """
    scenario = load_scenario(_SOME_GRAIN_SHOWN)
    seat = scenario.state.active_player
    held = scenario.state.player_state(seat).resources
    spends: set[tuple[int, int]] = set()
    for action in legal_actions(scenario.state, scenario.config):
        if not isinstance(action, FullTurnAction):
            continue
        if action.resolution is not TurnResolutionType.ORDINATION:
            continue
        after = apply_action(scenario.state, action, scenario.config).state.player_state(seat)
        spends.add((len(action.ordination_steps), held.silver - after.resources.silver))

    assert spends == {(1, 0), (2, 0), (3, 1)}, (
        "a seat holding two wheat was offered silver for a move its Mill covers for nothing"
    )


@pytest.mark.parametrize(
    "path",
    [_WITH_A_MILL, _WITHOUT_A_MILL, _SOME_GRAIN_SHOWN],
    ids=["mill_and_bank_empty", "bank_alone_empty", "mill_and_bank_grain_shown"],
)
def test_the_board_can_draw_a_mill_and_bank_ordination(path: str) -> None:
    """The page's own rule had to learn the Mill exists, or it could not draw these at all.

    "An Ordination Bank payment must pay once for every move" was true until a seat could hold a
    Mill and a Bank at once: the Mill pays for up to two moves by waiving them, so a mix built
    from what was SPENT came up short of the number of moves and the page raised instead of
    rendering. It now reads "paid once, or waived by the Mill", with the waiver read off the
    engine's own event rather than worked out a second time on the board's side.
    """
    scenario = load_scenario(path)
    rows, _auto = play_server._turn_candidates_and_auto_family_indexes(
        scenario.state, scenario.config
    )

    mixes = {
        step["value"]
        for row in rows
        for step in row.get("steps", ())
        if step.get("kind") == "combination" and "Bank" in str(step.get("prompt"))
    }
    assert mixes, "the page drew no Bank question for a seat that owns a Bank and owes wheat"
