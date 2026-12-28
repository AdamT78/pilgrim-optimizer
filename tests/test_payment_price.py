"""What a duty costs a seat, as one sum.

THE SUM WAS WRITTEN OUT WHEREVER A TURN WAS PAID. Each duty that read a turn back subtracted the
Bank's silver, asked the Mill and checked what was held, in its own lines; the list of turns a
seat is offered did the sums again in its own. `pilgrim/rules/payment.py` is the sum once, and
this file holds two things about it: that it is the rule, and that reading a turn back asks it.

IT CHANGED NOTHING, AND THAT IS HELD ELSEWHERE. Branch B of "Before step 3" in
ui/board_v2/docs/buildings_brief.md moved the arithmetic and not the answers:
`tests/test_offered_against_accepted.py` reads the same figures before and after, and so does
every guard that pins what a turn spends. What is here is what would not have been caught there
-- the order of the two buildings said as a rule, and the sum being asked at all.
"""

from __future__ import annotations

import itertools

import pytest

from pilgrim.model.actions import FullTurnAction
from pilgrim.rules import transition
from pilgrim.rules.payment import BANK_REPLACED_RESOURCES, Price, price
from pilgrim.rules.transition import apply_action, legal_actions
from tools.audits import offered_against_accepted as audit


def _every_price():
    """Every duty small enough to matter: the stone, the wheat, the tile, the Bank, the Mill."""
    for stone, wheat, tile, mill in itertools.product(range(4), range(5), range(2), (False, True)):
        yield price(stone=stone, wheat=wheat, tile_silver=tile, mill=mill)
        for bought in range(1, wheat + 1):
            yield price(
                stone=stone, wheat=wheat, tile_silver=tile, mill=mill,
                bank_resource="wheat", bank_silver=bought,
            )
        for bought in range(1, stone + 1):
            yield price(
                stone=stone, wheat=wheat, tile_silver=tile, mill=mill,
                bank_resource="stone", bank_silver=bought,
            )


def test_what_leaves_the_seat_follows_from_what_the_duty_names() -> None:
    """Falsified by any figure that does not add up, for any duty the game can ask for.

    THESE ARE THE RULE, EACH LINE OF IT. Silver stands in one for one and is added to the tile's;
    what the Bank bought is not the seat's to show; a Mill waives up to two of what is shown and
    nothing without a Mill is waived; and what is named is accounted for exactly once.
    """
    seen = 0
    for cost in _every_price():
        seen += 1
        said = repr(cost)
        assert cost.silver == cost.tile_silver + cost.bank_silver, said
        assert cost.stone == cost.named_stone - cost.bought("stone"), said
        assert cost.shown_wheat == cost.named_wheat - cost.bought("wheat"), said
        assert cost.waived_wheat == (min(2, cost.shown_wheat) if cost.mill else 0), said
        assert cost.wheat + cost.waived_wheat + cost.bought("wheat") == cost.named_wheat, said
        assert min(cost.stone, cost.wheat, cost.silver, cost.shown_wheat, cost.waived_wheat) >= 0
        assert cost.bought("stone") + cost.bought("wheat") == cost.bank_silver, said
    assert seen == 360, "the duties walked: measured %d, expected 360" % seen


# THE LINES THE BOARD PRINTS, as the buildings brief lists them under "What the line says". Each is
# a price, and the figures are the ones the line names.
LINES = [
    ("Ordain, Ordain · costs 1 wheat, 1 silver (Bank)",
     dict(wheat=2, bank_resource="wheat", bank_silver=1), (0, 1, 1, 0)),
    ("Ordain, Ordain · costs 2 silver (Bank)",
     dict(wheat=2, bank_resource="wheat", bank_silver=2), (0, 2, 0, 0)),
    ("three steps · costs no wheat (2 waived, Mill), 1 silver (Bank)",
     dict(wheat=3, bank_resource="wheat", bank_silver=1, mill=True), (0, 1, 0, 2)),
    ("Mill on a minority tile · costs no wheat (1 waived, Mill), 1 silver",
     dict(wheat=1, tile_silver=1, mill=True), (0, 1, 0, 1)),
    ("Chapel (cost: 1 stone) · costs 1 silver (Bank)",
     dict(stone=1, bank_resource="stone", bank_silver=1), (0, 1, 0, 0)),
    ("Cloisters (cost: 2 stones) · costs 1 stone, 1 silver (Bank)",
     dict(stone=2, bank_resource="stone", bank_silver=1), (1, 1, 0, 0)),
    ("Chapel (cost: 1 stone) · costs 2 silver (1 tile, 1 Bank)",
     dict(stone=1, tile_silver=1, bank_resource="stone", bank_silver=1), (0, 2, 0, 0)),
]


@pytest.mark.parametrize(("line", "named", "spent"), LINES, ids=[line for line, _, _ in LINES])
def test_each_line_the_board_prints_is_this_price(line: str, named: dict, spent: tuple) -> None:
    """Falsified by the sum and the board's line parting over a turn the designer has read."""
    cost = price(**named)
    assert (cost.stone, cost.silver, cost.wheat, cost.waived_wheat) == spent, line


def test_the_bank_is_taken_before_the_mill() -> None:
    """Falsified by taking the Mill first, which makes owning one a liability.

    AN EMPTY GRANARY, A MILL, AND TWO ORDINATIONS PAID IN SILVER. Bank first: nothing is left to
    show, the Mill has nothing to waive, and the seat pays the two silver it would pay with no
    Mill at all. Mill first, the two wheat are waived -- and waived wheat must be held, which is
    the one thing silver cannot buy.
    """
    all_in_silver = price(wheat=2, bank_resource="wheat", bank_silver=2, mill=True)
    assert (all_in_silver.shown_wheat, all_in_silver.waived_wheat) == (0, 0)
    assert (all_in_silver.wheat, all_in_silver.silver) == (0, 2)

    # AND ONE WHEAT HELD SAVES A SILVER: it is shown, the Mill waives it, and it is kept.
    one_shown = price(wheat=2, bank_resource="wheat", bank_silver=1, mill=True)
    assert (one_shown.shown_wheat, one_shown.waived_wheat) == (1, 1)
    assert (one_shown.wheat, one_shown.silver) == (0, 1)


@pytest.mark.parametrize(
    ("named", "refusal"),
    [
        (dict(wheat=2, bank_silver=1), "Bank silver_amount requires a replaced_resource."),
        (dict(wheat=2, bank_resource="silver", bank_silver=1),
         "Unsupported Bank replaced resource: silver."),
        (dict(wheat=2, bank_resource="wheat", bank_silver=0),
         "Bank substitution amount must be at least 1."),
        (dict(wheat=2, bank_resource="wheat", bank_silver=3),
         "Bank substitution exceeds required wheat."),
        (dict(wheat=2, bank_resource="stone", bank_silver=1),
         "Bank substitution exceeds required stone."),
        (dict(wheat=2, bank_resource="piety", bank_silver=1),
         "Bank substitution exceeds required piety."),
    ],
)
def test_the_bank_is_refused_what_it_cannot_do(named: dict, refusal: str) -> None:
    """Falsified by silver standing in for nothing, for silver, or for more than is owed."""
    with pytest.raises(ValueError) as said:
        price(**named)
    assert str(said.value) == refusal


def test_the_sum_the_offers_read_is_the_same_sum() -> None:
    """Falsified by `_costs_with_bank_substitution` doing arithmetic of its own again.

    THE LIST OF OFFERS STILL ASKS BY ITS OLD NAME, and will until it is moved onto the price
    whole. Until then the old name must be the new sum and nothing else.
    """
    assert transition._BANK_REPLACED_RESOURCES is BANK_REPLACED_RESOURCES
    for cost in _every_price():
        if cost.mill:
            continue
        assert transition._costs_with_bank_substitution(
            required_stone=cost.named_stone,
            required_silver=cost.tile_silver,
            required_wheat=cost.named_wheat,
            replaced_resource=cost.bank_resource,
            silver_amount=cost.bank_silver,
        ) == (cost.stone, cost.silver, cost.shown_wheat, 0), repr(cost)
    for steps, mill in itertools.product(range(5), (False, True)):
        assert transition._ordination_wheat_cost(steps, mill_active=mill) == (
            price(wheat=steps, mill=mill).wheat
        )


def _stock(state) -> tuple[int, int, int]:
    held = state.player_state(state.active_player).resources
    return (held.stone, held.silver, held.wheat)


# ONE TURN FOR EACH DUTY THAT HAS A COST OF ITS OWN: the hand, which of its turns, the price the
# turn must be asked at, and whether a Mill is then found to be in it.
READ_BACK = {
    # Three steps naming three wheat: the Bank buys one, two are shown, and the Mill waives both.
    "an ordination the Bank and the Mill both pay": (
        audit.Case(holds=("bank", "mill", "infirmary"), stock=(0, 1, 2)),
        lambda turn: (
            turn.resolution.value == "ordination"
            and turn.ordination_steps == ("ordain", "ordain", "ordain")
            and turn.bank_payment_silver_amount == 1
        ),
        Price(named_wheat=3, bank_resource="wheat", bank_silver=1),
        True,
    ),
    # The Chapel's one stone, in silver.
    "a building the Bank pays the stone of": (
        audit.Case(holds=("bank",), market=("chapel",), stock=(0, 2, 0), acolytes_at=3),
        lambda turn: (
            turn.resolution.value == "construct_building"
            and turn.construct_building_id == "chapel"
            and turn.bank_payment_silver_amount == 1
        ),
        Price(named_stone=1, bank_resource="stone", bank_silver=1),
        False,
    ),
    # Two wheat given and both kept. The gift is asked about with the Mill already known.
    "alms given under a Mill": (
        audit.Case(holds=("mill",), stock=(0, 0, 2), acolytes_at=4),
        lambda turn: turn.resolution.value == "give_alms_paid" and turn.alms_payment_wheat == 2,
        Price(named_wheat=2, mill=True),
        True,
    ),
}


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return audit.folder_for_positions(tmp_path_factory.mktemp("payment_price"))


@pytest.mark.parametrize("which", sorted(READ_BACK))
def test_a_turn_read_back_asks_the_one_price(which: str, folder, monkeypatch) -> None:
    """Falsified by a duty working out its own cost again, and by the price being asked wrongly.

    THE PRICE IS WATCHED BEING ASKED, because a duty that did its own sums would still spend the
    right stock today and would be the first to part from the rest tomorrow. What the turn is
    asked at is held exactly, and what then leaves the seat is held to be what the price says.
    """
    case, wanted, asked_at, mill = READ_BACK[which]
    scenario = audit.position(folder, case)
    turns = [
        turn
        for turn in legal_actions(scenario.state, scenario.config)
        if isinstance(turn, FullTurnAction) and wanted(turn)
    ]
    assert len(turns) == 1, "%s: %d turns answer, expected the one" % (which, len(turns))

    asked: list[Price] = []

    def watched(**named):
        cost = price(**named)
        asked.append(cost)
        return cost

    monkeypatch.setattr(transition, "price", watched)
    before = _stock(scenario.state)
    after = _stock_of_the_seat(apply_action(scenario.state, turns[0], scenario.config).state)
    assert asked == [asked_at], "%s was asked at %s" % (which, asked)

    cost = asked_at.with_mill(mill)
    spent = tuple(was - now for was, now in zip(before, after, strict=True))
    assert spent == (cost.stone, cost.silver, cost.wheat), (
        "%s: spent %s, and the price says %s" % (which, spent, (cost.stone, cost.silver, cost.wheat))
    )


def _stock_of_the_seat(state) -> tuple[int, int, int]:
    """The seat that took the turn, which is no longer the one to move."""
    held = state.players[0].resources
    return (held.stone, held.silver, held.wheat)
