"""A building that trades is hired in one step and traded with in another.

THE DESIGNER'S RULING, 30 DECEMBER 2026, on the last four hires that were not paid at the press.
The Grain Store, the Stone Yard, Indulgences and the Brewery are used through a conversion step,
and from a hired source that one step paid the fee and made the trade: on a board, a row of
buttons ending in "Commit", with the fee travelling inside it. "If you want the fee paid at the
press - yes, I want this to be the case."

SO THE HIRE IS A STEP OF ITS OWN, for a reader that asks, and the trade follows from a building
in hand. What that means is held here the way `tests/test_a_hire_is_a_step_of_its_own.py` holds
it for the nine before these: the trades a seat is offered after the hire are the trades it
would be offered if it OWNED the building and held what the fee left, and the two steps together
reach what the one step reached.

THE HIRE IS OFFERED WHERE IT LEAVES SOMETHING TO TRADE AND NOWHERE ELSE, which is what a
conversion from a hired source has always been offered on. A Brewery paid for with the last
wheat was never a step, and its hire alone is not one either.

AND THE BANK MAY PAY A SALE'S GOODS, agreed 23 December 2026: silver handed over in place of the
wheat a Brewery takes, for the two silver the Brewery pays. A sale at one for one paid that way
comes to nothing, is the turn that did not trade spelled a second way, and is not offered. It is
the Bank's one transaction of the turn -- and counting it found that a duty's cost paid by the
Bank was not counted either, so a fee could be paid in the Bank's silver after it.

THE POSITIONS ARE MADE, by the audit's own maker, on the Bank's full board. No saved position
has a building that trades live on its market with a seat able to hire it more than one way.
"""

from __future__ import annotations

import itertools
from dataclasses import replace

import pytest

from pilgrim.io.board import capture_buildings, capture_step_trades
from pilgrim.io.board.duty import _bought_with_silver
from pilgrim.model.actions import (
    BuildingActivationStep,
    BuildingConversionStep,
    FullTurnAction,
    action_summary,
)
from pilgrim.model.enums import EventType
from pilgrim.rules.buildings import (
    SINGLE_ACT_BUILDING_IDS,
    TRADE_BUILDING_IDS,
    BuildingAbilityReason,
    building_ability_in_turn,
)
from pilgrim.rules.transition import (
    TransitionValidationError,
    apply_action,
    apply_turn_step,
    conversion_step_trade,
    legal_actions,
    turn_step_id,
    turn_steps,
)
from tools.audits import offered_against_accepted as audit

RESOURCES = ("stone", "silver", "wheat")
#: THE MERCHANT'S TILE FOR EACH RESOURCE on the Bank's full board, and the one that names none.
MERCHANT_ON = {"wheat": 1, "silver": 2, "stone": 3, None: 8}


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return audit.folder_for_positions(tmp_path_factory.mktemp("a_trade_is_hired_and_then_made"))


def _at(folder, *, holds=(), market=(), opponent=(), stock=(0, 0, 0), merchant="wheat", piety=0):
    """A seat on the Bank's full board: what it holds, what is live, what it has, in that order
    of stone, silver and wheat."""
    scenario = audit.position(folder, audit.Case(
        holds=tuple(holds), market=tuple(market), opponent_holds=tuple(opponent),
        stock=tuple(stock), merchant=MERCHANT_ON[merchant]))
    state, config = scenario.state, scenario.config
    if piety:
        me = state.active_player
        state = state.with_player_state(me, replace(state.player_state(me), piety=piety))
    return state, config


def _steps(state, config, building=None):
    """What a board is offered, which is the list a player takes a hire from."""
    return [step for step in turn_steps(state, config, hires_for_the_turn=True)
            if building is None or getattr(step, "building_id", None) == building]


def _hires(state, config, building):
    return [step for step in _steps(state, config, building)
            if isinstance(step, BuildingActivationStep)]


def _trades(state, config, building):
    return [step for step in _steps(state, config, building)
            if isinstance(step, BuildingConversionStep)]


def _holds(state):
    seat = state.player_state(state.active_player)
    return (seat.resources.stone, seat.resources.silver, seat.resources.wheat, seat.piety)


def _hands(folder):
    """Every trading building live on the market, over what a seat can hold and what else is
    in its hand: nothing, a Bank, a Wagon Yard."""
    for building in sorted(TRADE_BUILDING_IDS):
        for holds in ((), ("bank",), ("wagon_yard",)):
            for merchant in ("wheat", "silver", "stone", None):
                for stock in itertools.product((0, 1, 3), repeat=3):
                    for piety in ((0, 2) if building == "indulgences" else (0,)):
                        state, config = _at(folder, holds=holds, market=(building,),
                                            stock=stock, merchant=merchant, piety=piety)
                        label = "%s | holds %s | merchant on %s | %d/%d/%d | piety %d" % (
                            building, "+".join(holds) or "-", merchant, *stock, piety)
                        yield building, state, config, label


def test_the_hire_is_offered_to_a_board_and_not_to_a_reader_of_whole_turns(folder) -> None:
    """Falsified by a search being offered the hire twice, or a board not at all.

    A CONVERSION FROM A HIRED SOURCE STILL SPELLS THE HIRE, fee and trade in one step, for every
    recording and every player written against it. The hire on its own is offered beside it
    where a reader asks for the hires a turn can also spell -- which a board does.
    """
    state, config = _at(folder, market=("grain_store",), stock=(0, 2, 2))
    plain = [step for step in turn_steps(state, config)
             if getattr(step, "building_id", None) == "grain_store"]
    assert plain and all(isinstance(step, BuildingConversionStep) for step in plain), plain
    asked = _steps(state, config, "grain_store")
    assert [turn_step_id(step) for step in asked if step not in plain] == [
        "turn_step:building_activation:grain_store:from:market:pay:wheat"], (
        "a board is offered %s beyond what a reader of whole turns is"
        % [turn_step_id(step) for step in asked if step not in plain])
    assert [step for step in asked if step in plain] == plain, (
        "asking for the hires took a conversion off the list a recording is replayed against")


def test_what_a_hire_leaves_is_what_an_owner_would_be_offered(folder) -> None:
    """Falsified by a hire that leaves trades its owner would not have, or leaves a hire behind.

    THE COMPARISON AND NOT THE ARITHMETIC. After the hire the seat holds what the fee left and
    has the building in hand; a seat that owns the building and holds the same is offered the
    same trades, by the same ids. And nothing more is to be hired: the building is not offered
    again, to be paid for twice.
    """
    seen = 0
    for building, state, config, label in _hands(folder):
        for hire in _hires(state, config, building):
            hired = apply_turn_step(state, config, hire)
            seen += 1
            assert building in hired.turn_progress.hired_buildings, label
            assert building not in hired.turn_progress.used_buildings, (
                "%s: the hire alone marked the building used, so its trade cannot follow" % label)
            assert not _hires(hired, config, building), (
                "%s: %s is offered for hire again after it was hired" % (label, building))
            after = _trades(hired, config, building)
            assert after and all(step.source == "own_active" and step.hire_payment is None
                                 for step in after), (
                "%s: after %s the trades are %s" % (label, turn_step_id(hire),
                                                    [turn_step_id(step) for step in after]))
            stone, silver, wheat, piety = _holds(hired)
            owner, owner_config = _at(
                folder,
                holds=tuple(sorted(
                    set(hired.player_state(hired.active_player)
                        .player_board_slots.active_buildings) | {building})),
                stock=(stone, silver, wheat), piety=piety)
            if "wagon_yard" in hired.turn_progress.used_buildings or (
                "bank" in owner.player_state(owner.active_player)
                .player_board_slots.active_buildings
                and hire.hire_payment == "silver" and label.split("merchant on ")[1][:6] != "silver"
            ):
                # THE HIRE SPENT SOMETHING AN OWNER STILL HAS: the Wagon Yard's free hire, or
                # the Bank's one transaction. The owner's seat is not the same seat, and the
                # Bank's part is held by the guard below.
                continue
            assert sorted(map(turn_step_id, after)) == sorted(
                map(turn_step_id, _trades(owner, owner_config, building))), (
                "%s: hired with %s, the seat is offered other trades than an owner holding "
                "%s would be" % (label, turn_step_id(hire), (stone, silver, wheat, piety)))
    assert seen > 400, "the hands hired a trading building only %d times" % seen


def test_the_hire_and_the_trade_reach_what_the_one_step_reached(folder) -> None:
    """Falsified by a seat left richer or poorer for hiring first and trading second.

    TWO SPELLINGS OF ONE THING. The older step pays the fee and trades; the hire and then the
    trade must land on the same stocks, for every way the fee can be paid and every trade --
    and every conversion the older spelling offers must be reachable the new way, so nothing a
    player could do with the row of buttons is lost with it.
    """
    pairs = 0
    for building, state, config, label in _hands(folder):
        together = {}
        for step in _trades(state, config, building):
            key = (step.source, step.hire_payment, step.direction, step.amount,
                   step.bank_replaced_resource)
            together[key] = _holds(apply_turn_step(state, config, step))
        apart = {}
        for hire in _hires(state, config, building):
            hired = apply_turn_step(state, config, hire)
            for trade in _trades(hired, config, building):
                key = (hire.source, hire.hire_payment, trade.direction, trade.amount,
                       trade.bank_replaced_resource)
                apart[key] = _holds(apply_turn_step(hired, config, trade))
        assert apart == together, (
            "%s: hiring and then trading reaches %s, and the one step reaches %s"
            % (label, sorted(set(apart.items()) - set(together.items()))[:3],
               sorted(set(together.items()) - set(apart.items()))[:3]))
        pairs += len(together)
    assert pairs > 3000, "only %d conversions were compared" % pairs


def test_a_hire_that_is_not_offered_is_refused_and_one_that_is_can_be_taken(folder) -> None:
    """Falsified by a hire the engine takes and never offered, or offers and will not take.

    EVERY HIRE A STEP COULD SPELL, held against the offers: from the market, paid in each
    resource or in none. One offered is taken. One not offered is refused -- a fee the seat
    cannot meet, a coin the Merchant did not name with no Bank to make it silver, a free hire
    with no Wagon Yard, and a hire that would leave nothing to trade.
    """
    counted = {"offered": 0, "refused": 0}
    for building, state, config, label in _hands(folder):
        offered = _hires(state, config, building)
        for paid in (None, *RESOURCES):
            step = BuildingActivationStep(building_id=building, source="market",
                                          hire_payment=paid)
            if step in offered:
                apply_turn_step(state, config, step)
                counted["offered"] += 1
                continue
            with pytest.raises(TransitionValidationError):
                apply_turn_step(state, config, step)
            counted["refused"] += 1
        # AND AN OWNER HAS NOTHING TO TAKE.
        with pytest.raises(TransitionValidationError):
            apply_turn_step(state, config, BuildingActivationStep(
                building_id=building, source="own_active"))
    assert counted["offered"] > 400 and counted["refused"] > 1500, counted


def test_a_hire_that_would_leave_nothing_to_trade_is_not_a_hire(folder) -> None:
    """Falsified by a Brewery paid for with the only wheat there was to sell.

    THE FEE IS ONE WHEAT AND THE SALE TAKES ONE. With one wheat the seat can pay or sell and not
    both, so the conversion was never offered -- and the hire on its own, which would take the
    wheat and leave a Brewery with nothing to do, is not offered either. With two it is.
    """
    state, config = _at(folder, market=("brewery",), stock=(0, 0, 1))
    assert not _steps(state, config, "brewery"), _steps(state, config, "brewery")
    with pytest.raises(TransitionValidationError, match="nothing to trade"):
        apply_turn_step(state, config, BuildingActivationStep(
            building_id="brewery", source="market", hire_payment="wheat"))

    state, config = _at(folder, market=("brewery",), stock=(0, 0, 2))
    (hire,) = _hires(state, config, "brewery")
    hired = apply_turn_step(state, config, hire)
    (sale,) = _trades(hired, config, "brewery")
    assert _holds(apply_turn_step(hired, config, sale)) == (0, 2, 0, 0)


def test_the_wagon_yards_free_hire_takes_a_trading_building_and_is_spent(folder) -> None:
    """Falsified by a free hire that marks the building used, or leaves the Wagon Yard unspent."""
    state, config = _at(folder, holds=("wagon_yard",), market=("stone_yard",), stock=(2, 1, 0),
                        merchant=None)
    free = BuildingActivationStep(building_id="stone_yard", source="market")
    assert free in _hires(state, config, "stone_yard")
    hired = apply_turn_step(state, config, free)
    assert hired.turn_progress.used_buildings == frozenset({"wagon_yard"}), (
        "a free hire of a trading building left %s used" % sorted(hired.turn_progress.used_buildings))
    assert _holds(hired) == _holds(state)
    assert {step.direction for step in _trades(hired, config, "stone_yard")} == {
        "buy_stone", "sell_stone"}


def test_the_banks_silver_pays_a_brewerys_wheat_and_nothing_at_one_for_one(folder) -> None:
    """Falsified by a Bank that cannot make a silver at the Brewery, or makes nothing elsewhere.

    ONE SILVER FOR THE WHEAT AND TWO BACK FOR THE SALE. A seat with a Bank and no wheat can make
    it; a seat with wheat as well has both sales to choose from.

    AND THE THREE THAT TRADE AT ONE FOR ONE OFFER NO SUCH SALE, whatever the seat holds: silver
    for the goods and the same silver back is the turn that did not trade.
    """
    state, config = _at(folder, holds=("bank", "brewery"), stock=(0, 3, 0))
    (banked,) = _trades(state, config, "brewery")
    assert banked.bank_replaced_resource == "wheat" and turn_step_id(banked) == (
        "turn_step:building_conversion:brewery:from:own_active"
        ":direction:sell_wheat_for_silver:amount:1:bank:wheat")
    sold = apply_turn_step(state, config, banked)
    assert _holds(sold) == (0, 4, 0, 0), _holds(sold)
    assert "brewery" in sold.turn_progress.used_buildings

    state, config = _at(folder, holds=("bank", "brewery"), stock=(0, 3, 2))
    assert sorted(step.bank_replaced_resource or "-" for step in
                  _trades(state, config, "brewery")) == ["-", "wheat"]

    # AND WITHOUT A BANK THERE IS NO SUCH SALE, nor with no silver to hand over.
    for holds, stock in ((("brewery",), (0, 3, 0)), (("bank", "brewery"), (0, 0, 0))):
        state, config = _at(folder, holds=holds, stock=stock)
        assert not _trades(state, config, "brewery"), (holds, stock)
        with pytest.raises(TransitionValidationError):
            apply_turn_step(state, config, replace(banked))
    # NOR FOR GOODS THE BREWERY DOES NOT TAKE.
    state, config = _at(folder, holds=("bank", "brewery"), stock=(0, 3, 0))
    with pytest.raises(TransitionValidationError):
        apply_turn_step(state, config, replace(banked, bank_replaced_resource="stone"))
    # AND IT IS SAID IN WORDS WHERE A TURN IS WRITTEN OUT.
    assert action_summary(banked, config) == (
        "use building: brewery to sell 1 wheat for 2 silver | bank pays the wheat in silver")

    for building in sorted(TRADE_BUILDING_IDS - {"brewery"}):
        for stock in itertools.product((0, 2, 4), repeat=3):
            state, config = _at(folder, holds=("bank", building), stock=stock, piety=2)
            trades = _trades(state, config, building)
            assert not [step for step in trades if step.bank_replaced_resource], (
                "%s offers a sale paid in the Bank's silver, which comes to nothing: %s"
                % (building, [turn_step_id(step) for step in trades]))
            for step in trades:
                if not step.direction.startswith("sell_"):
                    continue
                goods = step.direction.removeprefix("sell_")
                with pytest.raises(TransitionValidationError):
                    apply_turn_step(state, config, replace(step, bank_replaced_resource=goods))


def test_the_bank_settles_one_transaction_a_turn_whatever_it_was(folder) -> None:
    """Falsified by two payments out of one Bank: a sale and a fee, a fee and a sale, a duty's
    cost and a fee, or a fee and a sale inside one step.

    THE BANK'S SPENDING WAS READ OFF THE HIRE IT PAID FOR AND NOTHING ELSE, because a hire's
    fee was the only thing a step could pay with it. A duty's cost paid by the Bank leaves the
    Bank's own event and was not read: an Ordination's wheat paid in silver, and then a Guild's
    fee paid in silver after it. Found on 31 December 2026 while the sale was being added.
    """
    # ---- A SALE, AND THEN NO FEE IN SILVER.
    state, config = _at(folder, holds=("bank", "brewery"), market=("guild",), stock=(0, 3, 0),
                        merchant="stone")
    assert [step.hire_payment for step in _steps(state, config, "guild")] == ["silver"]
    (sale,) = _trades(state, config, "brewery")
    sold = apply_turn_step(state, config, sale)
    assert not _steps(sold, config, "guild"), (
        "the Bank paid a Brewery's wheat and then offers to pay a fee: %s"
        % [turn_step_id(step) for step in _steps(sold, config, "guild")])
    with pytest.raises(TransitionValidationError):
        apply_turn_step(sold, config, BuildingActivationStep(
            building_id="guild", source="market", hire_payment="silver"))

    # ---- A FEE, AND THEN NO SALE IN SILVER -- in two steps, or in one.
    state, config = _at(folder, holds=("bank",), market=("brewery",), stock=(1, 3, 1),
                        merchant="stone")
    by_fee = {step.hire_payment: step for step in _hires(state, config, "brewery")}
    assert sorted(by_fee) == ["silver", "stone"]
    paid_in_silver = apply_turn_step(state, config, by_fee["silver"])
    assert [step.bank_replaced_resource for step in
            _trades(paid_in_silver, config, "brewery")] == [None]
    paid_in_stone = apply_turn_step(state, config, by_fee["stone"])
    assert sorted(step.bank_replaced_resource or "-" for step in
                  _trades(paid_in_stone, config, "brewery")) == ["-", "wheat"]
    twice = BuildingConversionStep(
        building_id="brewery", source="market", direction="sell_wheat_for_silver", amount=1,
        hire_payment="silver", bank_replaced_resource="wheat")
    assert twice not in _steps(state, config)
    with pytest.raises(TransitionValidationError, match="Bank"):
        apply_turn_step(state, config, twice)
    # AND WITH NO WHEAT THE BANK CANNOT PAY THE FEE AT ALL: the sale it would then have to pay
    # as well is the second transaction, so that hire leaves nothing to trade.
    state, config = _at(folder, holds=("bank",), market=("brewery",), stock=(1, 3, 0),
                        merchant="stone")
    assert [step.hire_payment for step in _hires(state, config, "brewery")] == ["stone"]

    # ---- A DUTY'S COST, AND THEN NO FEE IN SILVER.
    state, config = _at(folder, holds=("bank",), market=("guild",), stock=(0, 3, 0))
    banked = [action for action in legal_actions(state, config)
              if isinstance(action, FullTurnAction)
              and action.bank_payment_building_id is not None]
    assert banked, "no turn pays its duty with the Bank, so the guard below would hold nothing"
    after = apply_action(state, banked[0], config).state
    assert after.turn_progress.resolution_committed
    assert not [step for step in _steps(after, config) if step.hire_payment == "silver"], (
        "the Bank paid a duty's cost and then offers to pay a fee: %s"
        % [turn_step_id(step) for step in _steps(after, config)])
    with pytest.raises(TransitionValidationError):
        apply_turn_step(after, config, BuildingActivationStep(
            building_id="guild", source="market", hire_payment="silver"))


def test_a_sale_the_bank_paid_for_is_not_read_as_a_dutys_cost(folder) -> None:
    """Falsified by a duty's line counting a Brewery's wheat among what the duty cost.

    THE TURN'S EVENTS HOLD EVERY STEP BEFORE THE ACTION, and the board works out what a duty
    cost by taking the turn and reading them. A sale settled in the Bank's silver is the Bank's
    event too, marked with the building it paid for, and it is not the duty's.
    """
    state, config = _at(folder, holds=("bank", "brewery"), stock=(0, 3, 0))
    (sale,) = _trades(state, config, "brewery")
    sold = apply_turn_step(state, config, sale)
    (event,) = [event for event in sold.turn_progress.events
                if event.event_type is EventType.BUILDING_BONUS
                and dict(event.details).get("building") == "bank"]
    assert dict(event.details) == {
        "building": "bank", "action": "payment_substitution", "replaced_resource": "wheat",
        "silver_amount": 1, "paid_for": "brewery"}, dict(event.details)
    turn = next(action for action in legal_actions(sold, config)
                if isinstance(action, FullTurnAction))
    taken = apply_action(sold, turn, config)
    assert event in taken.events, "the action's record no longer holds the steps before it"
    assert _bought_with_silver(taken) == {"resource": None, "amount": 0, "source": None}, (
        "a Brewery's wheat is counted as this duty's cost: %s" % _bought_with_silver(taken))


def test_a_building_hired_to_trade_with_is_in_hand_and_not_spent(folder) -> None:
    """Falsified by a board told the Grain Store it has just hired is already used.

    A BUILDING THAT TRADES IS SPENT BY ITS TRADE AND NOT BY ITS HIRE. The reading a board draws
    a card from called every building hired this turn spent, which was true while a hire and
    its use were one step.
    """
    state, config = _at(folder, market=("grain_store",), stock=(0, 2, 2))
    me = state.active_player
    (hire,) = _hires(state, config, "grain_store")
    hired = apply_turn_step(state, config, hire)
    source = building_ability_in_turn(hired, config, acting_player=me,
                                      building_key="grain_store")
    assert source.usable and not source.reason, (source.usable, source.reason)
    (row,) = [row for row in capture_buildings(hired, config)["buildings"]
              if row["id"] == "grain_store"]
    assert row["hired_by"] == int(me) and row["usable"] and row["reason"] == "", row

    traded = apply_turn_step(hired, config, _trades(hired, config, "grain_store")[0])
    source = building_ability_in_turn(traded, config, acting_player=me,
                                      building_key="grain_store")
    assert not source.usable and source.reason == BuildingAbilityReason.ALREADY_USED, (
        source.usable, source.reason)
    assert not _steps(traded, config, "grain_store")


def test_every_trade_says_what_it_hands_over_and_what_it_brings_in(folder) -> None:
    """Falsified by a board left to read a trade off the name of its direction.

    A STEP SAYS `sell_wheat_for_silver` AND AN AMOUNT. That it costs one wheat and pays two
    silver is the Brewery's rule, and with a Bank in hand the same step may cost a silver
    instead; the board frames the stocks a trade moves and says the trade on its line, so it is
    told. One resource handed over and one brought in, for every conversion a hand offers --
    and never the hire's fee, which is paid before and recorded on the hire.
    """
    state, config = _at(folder, holds=("bank", "brewery"), market=("grain_store",),
                        stock=(0, 3, 2))
    said = capture_step_trades(state, config, _steps(state, config))
    brewery = {key.split(":bank:")[-1] if ":bank:" in key else "-": trade
               for key, trade in said.items() if ":brewery:" in key}
    assert brewery == {
        "-": {"gives": {"resource": "wheat", "amount": 1},
              "gets": {"resource": "silver", "amount": 2}, "bank": None},
        "wheat": {"gives": {"resource": "silver", "amount": 1},
                  "gets": {"resource": "silver", "amount": 2}, "bank": "wheat"},
    }, brewery
    # FROM THE MARKET, FEE AND TRADE IN ONE STEP: the fee is a wheat and is not in the trade.
    hired = {key: trade for key, trade in said.items() if ":grain_store:from:market:" in key}
    assert hired and all(
        (trade["gives"]["amount"], trade["gets"]["amount"]) == (amount, amount)
        for key, trade in hired.items()
        for amount in [int(key.split(":amount:")[1].split(":")[0])]), hired
    # AND A STEP THAT IS NOT A CONVERSION IS NOT IN HERE.
    assert all(":building_conversion:" in key for key in said), sorted(said)
    # AND A TRADE IS THE STEP'S OWN, however many were made before it this turn: a wheat
    # bought at the Grain Store is not part of what the Brewery then sells.
    state, config = _at(folder, holds=("brewery", "grain_store"), stock=(0, 2, 2))
    (bought,) = [step for step in _trades(state, config, "grain_store")
                 if (step.direction, step.amount) == ("buy_wheat", 1)]
    later = apply_turn_step(state, config, bought)
    (sale,) = _trades(later, config, "brewery")
    assert conversion_step_trade(later, config, sale) == {
        "gives": {"resource": "wheat", "amount": 1},
        "gets": {"resource": "silver", "amount": 2}, "bank": None}

    seen = set()
    for building, state, config, label in _hands(folder):
        for step in _trades(state, config, building):
            trade = conversion_step_trade(state, config, step)
            assert trade["gives"]["amount"] > 0 and trade["gets"]["amount"] > 0, (label, trade)
            assert trade["gives"]["resource"] != trade["gets"]["resource"] or trade["bank"], (
                "%s: %s hands over what it brings in" % (label, turn_step_id(step)))
            seen.add((building, step.direction, trade["gives"]["resource"],
                      trade["gets"]["resource"]))
    assert seen == {
        ("brewery", "sell_wheat_for_silver", "wheat", "silver"),
        ("brewery", "sell_wheat_for_silver", "silver", "silver"),
        ("grain_store", "buy_wheat", "silver", "wheat"),
        ("grain_store", "sell_wheat", "wheat", "silver"),
        ("indulgences", "buy_piety", "silver", "piety"),
        ("indulgences", "sell_piety", "piety", "silver"),
        ("stone_yard", "buy_stone", "silver", "stone"),
        ("stone_yard", "sell_stone", "stone", "silver"),
    }, sorted(seen)


def test_the_four_that_trade_are_not_among_the_acts() -> None:
    """A building is taken whole or traded with, and the two lists say which."""
    assert TRADE_BUILDING_IDS == {"brewery", "grain_store", "indulgences", "stone_yard"}
    assert not TRADE_BUILDING_IDS & SINGLE_ACT_BUILDING_IDS
