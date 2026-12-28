"""What a duty costs a seat, as one sum.

THE SUM WAS WRITTEN OUT WHEREVER A TURN WAS PAID. Each duty that read a turn back subtracted the
Bank's silver, asked the Mill and checked what was held, in its own lines; the list of turns a
seat is offered did the sums again in its own. `pilgrim/rules/payment.py` is the sum once, and
this file holds two things about it: that it is the rule, and that reading a turn back asks it.

IT CHANGED NOTHING WHEN IT WAS WRITTEN, AND THAT IS HELD ELSEWHERE. Branch B of "Before step 3"
in ui/board_v2/docs/buildings_brief.md moved the arithmetic and not the answers. What is here is
what would not have been caught there -- the order of the two buildings said as a rule, and the
sum being asked at all.

AND IT IS ASKED BOTH WAYS ROUND SINCE BRANCH D. `price` answers for a payment somebody named,
which is a turn read back; `ways_to_pay` answers for a stock, which is the list of turns a seat
is offered. Both are held here, and both are watched being asked.
"""

from __future__ import annotations

import itertools
from types import SimpleNamespace

import pytest

from pilgrim.model.actions import FullTurnAction
from pilgrim.rules import transition
from pilgrim.rules.payment import BANK_REPLACED_RESOURCES, Price, price, ways_to_pay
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


def _every_stock():
    for stone, silver, wheat in itertools.product(range(4), range(5), range(5)):
        yield SimpleNamespace(stone=stone, silver=silver, wheat=wheat)


def _every_duty():
    """A duty names stone or wheat and never both: a Construct, or an Ordination."""
    for tile, mill, bank in itertools.product(range(2), (False, True), (False, True)):
        for stone in range(1, 4):
            yield dict(stone=stone, tile_silver=tile, mill=mill, bank=bank)
        for wheat in range(1, 5):
            yield dict(wheat=wheat, tile_silver=tile, mill=mill, bank=bank)


def _prices_of(duty: dict) -> list[Price]:
    """The plain price and, where a Bank is in hand, each amount of silver it may stand in for."""
    named = {key: value for key, value in duty.items() if key != "bank"}
    prices = [price(**named)]
    if duty["bank"]:
        for resource in ("stone", "wheat"):
            for silver in range(1, duty.get(resource, 0) + 1):
                prices.append(price(**named, bank_resource=resource, bank_silver=silver))
    return prices


def _can_pay(held, cost: Price) -> bool:
    """Said here and not asked of the price: what leaves is held, and so is the wheat shown."""
    must_show = cost.named_wheat - (cost.bank_silver if cost.bank_resource == "wheat" else 0)
    return held.stone >= cost.stone and held.silver >= cost.silver and held.wheat >= must_show


def _beaten(cost: Price, by: Price) -> bool:
    return by.spent != cost.spent and all(a <= b for a, b in zip(by.spent, cost.spent, strict=True))


def test_the_ways_to_pay_are_the_prices_a_stock_can_meet_and_none_another_beats() -> None:
    """Falsified by a price offered that cannot be paid, and by one left out that could be.

    EVERY STOCK AGAINST EVERY DUTY. What is offered can be paid; what can be paid and is not
    offered is beaten outright by something that is; and nothing offered is beaten. The plain
    price comes first where it can be paid, and the Bank's in order of silver after it.
    """
    walked = 0
    for duty, held in itertools.product(_every_duty(), _every_stock()):
        walked += 1
        ways = ways_to_pay(held, **duty)
        payable = [cost for cost in _prices_of(duty) if _can_pay(held, cost)]
        said = "%s from %s" % (duty, held)
        assert [cost for cost in payable if cost in ways] == list(ways), said
        for cost in payable:
            beaten = any(_beaten(cost, by) for by in payable)
            assert (cost in ways) is not beaten, "%s: %r" % (said, cost)
        if not duty["bank"]:
            assert all(cost.bank_resource is None for cost in ways), said
    assert walked == 5600, "the pairs walked: measured %d, expected 5600" % walked


def test_the_one_price_left_out_is_silver_for_wheat_a_mill_would_have_waived() -> None:
    """Falsified by anything else being left out, and by that not being.

    THREE REFUSALS WERE WRITTEN BY NAME AND THIS IS THE ONE THAT WAS A FACT ABOUT A PAYMENT. With
    a Mill, silver is never worth paying for a wheat the seat holds and the Mill was going to
    waive: it is the same turn for a coin more. Said as it used to be -- the wheat still shown is
    less than both what the Mill would waive of the wheat named and what the seat holds -- it is
    exactly what "beaten outright" leaves out, over every stock and every duty.
    """
    left_out = 0
    for duty, held in itertools.product(_every_duty(), _every_stock()):
        ways = ways_to_pay(held, **duty)
        for cost in _prices_of(duty):
            if not _can_pay(held, cost) or cost in ways:
                continue
            left_out += 1
            assert cost.mill and cost.bank_resource == "wheat", "%r from %s" % (cost, held)
            assert cost.shown_wheat < min(min(2, cost.named_wheat), held.wheat), repr(cost)
        for cost in ways:
            if cost.mill and cost.bank_resource == "wheat":
                assert not cost.shown_wheat < min(min(2, cost.named_wheat), held.wheat), repr(cost)
    assert left_out == 436, "left out: measured %d, expected 436" % left_out


def test_the_bank_is_listed_once() -> None:
    """Falsified by a second list of what the Bank's silver may stand in for."""
    assert transition._BANK_REPLACED_RESOURCES is BANK_REPLACED_RESOURCES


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
def test_the_list_of_offers_asks_the_same_price(which: str, folder, monkeypatch) -> None:
    """Falsified by a duty that works out for itself which turns a seat can pay for.

    THE SAME THREE HANDS, FROM THE OTHER SIDE. The turn each is read back at must be among the
    prices `ways_to_pay` handed the list of offers -- which is what makes a turn on offer one
    that will be taken. Alms are the exception and are held to be: a gift is not a duty's cost,
    the Bank has no part in it, and its payments are listed by the alms rules.
    """
    case, wanted, asked_at, mill = READ_BACK[which]
    scenario = audit.position(folder, case)
    handed: list[Price] = []

    def watched(held, **duty):
        ways = ways_to_pay(held, **duty)
        handed.extend(ways)
        return ways

    monkeypatch.setattr(transition, "ways_to_pay", watched)
    turns = [
        turn
        for turn in legal_actions(scenario.state, scenario.config)
        if isinstance(turn, FullTurnAction) and wanted(turn)
    ]
    assert len(turns) == 1
    if turns[0].resolution.value == "give_alms_paid":
        assert not handed
        return
    assert asked_at.with_mill(mill) in handed, "%s: handed %s" % (which, handed)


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
    assert spent == cost.spent, "%s: spent %s, and the price says %s" % (which, spent, cost.spent)


def _stock_of_the_seat(state) -> tuple[int, int, int]:
    """The seat that took the turn, which is no longer the one to move."""
    held = state.players[0].resources
    return (held.stone, held.silver, held.wheat)
