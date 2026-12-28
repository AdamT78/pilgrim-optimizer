"""What the engine offers, held against what it accepts.

A TURN IS PAID FOR IN TWO PLACES THAT WERE WRITTEN SEPARATELY. The list of turns a seat is offered
is built by one function and a turn handed back is checked by another, and nothing made them
agree about payment. Where a hire is its own committed step they do: the fee is paid against the
position as it stands and whatever follows reads what is left. Where a hire rides on the duty
action -- a Mill, an Infirmary, a Chapter House, the four bonus buildings -- the hire, the Wagon
Yard and the Bank are combined by hand for each duty, and that is where they part.

SO EVERY PAYMENT A TURN COULD NAME IS BUILT BY HAND AND APPLIED. For each turn on offer, and each
turn that would be on offer with a fuller purse, the payment is taken off and put back every way
the record can spell it: the action building's fee free, or in each resource; the Bank's silver
for the duty, in each amount. What the engine accepts is then held against what it offers.
Nothing is priced here. The engine's own apply is the judge of what a turn costs, and this only
asks whether the two halves of the engine say the same thing.

EVERY DIFFERENCE HAS A NAME OR THE RUN SAYS SO. Each one is sorted into a kind below, and a
difference that fits none of them is reported as NOT NAMED with what it was -- which is the
outcome this exists for. The kinds are faults, written down so that closing one moved a figure.

ALL NINE ARE CLOSED, and a run that finds one has found it coming back. They were found on 28
December 2026 and closed in the order "The Bank: what is left, in order" gives in
ui/board_v2/docs/buildings_brief.md: what was accepted and never offered is refused, and what
was accepted and should have been offered is. What a run still counts is what is left out on
purpose -- a payment that another on offer beats outright, which is silver for a wheat the Mill
was going to waive.

IT READS THE ENGINE AND CHANGES NOTHING. The positions are made here out of the one full board
the repository keeps for the Bank and are written to a temporary folder, not to the tree.

    PYTHONPATH=. python3 tools/audits/offered_against_accepted.py --what hands --every 40
    PYTHONPATH=. python3 tools/audits/offered_against_accepted.py --what all

The whole of it is about twenty minutes of one processor; `--part 0/2` and `--part 1/2` halve it.
"""

from __future__ import annotations

import argparse
import dataclasses
import itertools
import json
import sys
import tempfile
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import AlmsThresholdStep, FullTurnAction
from pilgrim.model.enums import EventType
from pilgrim.rules.buildings import building_ability_source
from pilgrim.rules.transition import apply_action, apply_turn_step, legal_actions, turn_steps

ROOT = Path(__file__).resolve().parents[2]
FULL_BOARD = ROOT / "positions" / "bank_on_a_full_board.json"

RESOURCES = ("stone", "silver", "wheat")
#: THE DUTIES WHOSE OWN COST THE BANK MAY PAY, which is the gate `_resolved_bank_payment_for_action`
#: keeps. A Bank payment is only built for these; for the rest the gate refuses it outright.
BANKED = frozenset({"ordination", "construct_building", "construct_building_and_road_deferred"})

# WHAT IS OFFERED AND CANNOT BE TAKEN.
OFFERED_AND_REFUSED = "offered and refused: the fee and the duty both in the Bank's silver"
# WHAT IS ACCEPTED, WOULD BE A NEW RESULT OR A NEW PRICE, AND IS NOT OFFERED.
FREE_HIRE_NO_BANK = "not offered: hired free by the Wagon Yard, with the Bank on the duty"
PAID_HIRE_NO_BANK = "not offered: hired for its fee, with the Bank on the duty"
OWN_COIN_FOR_MORE = "not offered: a Bank hired at the market paying more of that coin than its fee"
OWN_COIN_ONE_FOR_ONE = "not offered: a Bank hired at the market paying that coin one for one"
# WHAT IS ACCEPTED AND SHOULD NOT BE. None of these is ever offered.
ACCEPTED_BANK_SPENT = "accepted: the Bank again, after a step spent its one transaction"
ACCEPTED_FROM_EARNINGS = "accepted: a fee paid out of what the action itself earns"
ACCEPTED_BANK_ON_THE_ACTION = "accepted: a Bank hired on the action itself"
ACCEPTED_UNPAID_STEP = "accepted: a step naming no payment, with no Wagon Yard in hand"
# WHAT IS ACCEPTED AND LEFT OUT ON PURPOSE, because a turn on offer already does as well.
LEFT_OUT_SAME = "left out: the same result as a turn on offer"
LEFT_OUT_DEARER = "left out: pays more for a result already on offer"
NOT_NAMED = "NOT NAMED"

FAULTS = (
    OFFERED_AND_REFUSED,
    FREE_HIRE_NO_BANK,
    PAID_HIRE_NO_BANK,
    OWN_COIN_FOR_MORE,
    OWN_COIN_ONE_FOR_ONE,
    ACCEPTED_BANK_SPENT,
    ACCEPTED_FROM_EARNINGS,
    ACCEPTED_BANK_ON_THE_ACTION,
    ACCEPTED_UNPAID_STEP,
)
ONE_TRANSACTION = "the Bank settles one transaction a turn"
#: WHAT THE ENGINE RAISES WHEN IT TURNS A TURN AWAY: `TransitionValidationError`, which is a
#: `ValueError`, and the bare `ValueError` a stock that would go negative raises. Only these are
#: read as a refusal; anything else is a crash, and is left to be one.
REFUSALS = (ValueError,)


# ------------------------------------------------------------------------------------------------
# The positions.
# ------------------------------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Case:
    """One hand on the Bank's full board: who holds what, where the seat stands, what it has."""

    holds: tuple[str, ...]
    market: tuple[str, ...] = ()
    opponent_holds: tuple[str, ...] = ()
    acolytes_at: int = 5
    acolytes: int = 1
    stock: tuple[int, int, int] = (0, 0, 0)
    contested_at: int | None = None
    merchant: int = 1

    def label(self) -> str:
        said = "holds %s | market %s | opponent %s | %d at %d | stock %d/%d/%d | %s | merchant %d"
        return said % (
            "+".join(self.holds) or "-",
            "+".join(self.market) or "-",
            "+".join(self.opponent_holds) or "-",
            self.acolytes,
            self.acolytes_at,
            *self.stock,
            "uncontested" if self.contested_at is None else "contested at %d" % self.contested_at,
            self.merchant,
        )


def folder_for_positions(parent: Path) -> Path:
    """Somewhere a made position can be loaded from.

    A SCENARIO FINDS ITS CONFIGS BY WALKING UP FROM WHERE IT SITS, so the folder has the tree's
    shape above it -- as `tests/test_the_buildings_stand_together.py` does for the same reason.
    """
    folder = parent / "scenarios"
    folder.mkdir(exist_ok=True)
    configs = parent / "configs"
    if not configs.exists():
        configs.symlink_to(ROOT / "configs")
    return folder


def position(folder: Path, case: Case):
    """The Bank's full board with this hand dealt onto it.

    THE MARKET IS ONLY WHAT THE CASE NAMES. A building in the game goes live in a round of its
    own, so the round is set late enough for every building that can be hired to have come live;
    the buildings the seat holds are given rounds that have not come, which does not stop them
    being the seat's.
    """
    written = json.loads(FULL_BOARD.read_text(encoding="utf-8"))
    state = written["initial_state"]
    seat = state["players"]["player_one"]
    other = state["players"]["player_two"]
    seat["player_board_slots"]["active_buildings"] = list(case.holds)
    other["player_board_slots"] = {
        "active_buildings": list(case.opponent_holds),
        "donated_buildings": [],
        "cardinal_favor_tiles": 0,
    }
    hireable = list(case.market) + list(case.opponent_holds)
    rounds = {name: 2 + at for at, name in enumerate(hireable)}
    rounds.update({name: 14 + at for at, name in enumerate(case.holds)})
    this_round = max(3, 1 + len(hireable))
    state["timing"] = {
        "absolute_turn": 2 * (this_round - 1) + 1,
        "round_number": this_round,
        "season_number": 1,
        "turn_in_round": 1,
    }
    state["completed_rounds"] = this_round - 1
    state["building_market"] = list(case.market)
    state["building_availability"] = rounds
    mancala = [0] * 9
    mancala[case.acolytes_at] = case.acolytes
    seat["workforce"] = {"mancala": mancala, "village": 3, "abbey": 1}
    seat["resources"] = dict(zip(RESOURCES, case.stock, strict=True))
    other["resources"] = {"stone": 1, "silver": 1, "wheat": 1}
    if case.contested_at is not None:
        other["workforce"]["mancala"][case.contested_at] = 2
    state["merchant_board_position"] = case.merchant
    path = folder / "position.json"
    path.write_text(json.dumps(written), encoding="utf-8")
    return load_scenario(str(path))


_SOWS = ((5, 1), (5, 3), (4, 1), (3, 2), (6, 1), (2, 1), (0, 2))


def hands() -> Iterator[Case]:
    """The Bank, the Wagon Yard, the Mill and the Infirmary, in every hand.

    EACH OF THE FOUR IS THE SEAT'S OR IS NOT, and the Bank, the Mill and the Infirmary where they
    are not the seat's are out of the game, in the market, or the opponent's. A hand in which
    neither payer is anywhere is left out: there is nothing in it for this to ask about.
    """
    four = ("bank", "wagon_yard", "mill", "infirmary")
    stocks = [(st, si, wh) for st in (0, 1) for si in (0, 1, 2, 3) for wh in (0, 1, 2, 3)]
    turn = 0
    for size in range(len(four) + 1):
        for holds in itertools.combinations(four, size):
            rest = [name for name in ("bank", "mill", "infirmary") if name not in holds]
            for places in itertools.product(("out", "market", "opponent"), repeat=len(rest)):
                placed = list(zip(rest, places, strict=True))
                market = tuple(name for name, where in placed if where == "market")
                theirs = tuple(name for name, where in placed if where == "opponent")
                if not ({"bank", "wagon_yard"} & set(holds)) and "bank" not in market + theirs:
                    continue
                for (at, how_many), contested, merchant in itertools.product(
                    _SOWS, (None, 6, 5, 4), (1, 2, 3)
                ):
                    # SIX OF THE THIRTY-TWO STOCKS, a different six each time and no dice: the
                    # same case is the same position on every machine.
                    for pick in range(6):
                        yield Case(
                            holds=holds,
                            market=market,
                            opponent_holds=theirs,
                            acolytes_at=at,
                            acolytes=how_many,
                            stock=stocks[(7 * turn + 11 * pick) % len(stocks)],
                            contested_at=contested,
                            merchant=merchant,
                        )
                    turn += 1


def other_buildings() -> Iterator[Case]:
    """The other buildings a duty action can hire, and two a step can, beside the two payers."""
    stocks = [(st, si, wh) for st in (0, 1, 2) for si in (0, 1, 2) for wh in (0, 1, 2)]
    payers = (
        ("bank",),
        ("wagon_yard",),
        ("bank", "wagon_yard"),
        ("bank", "wagon_yard", "infirmary"),
        ("bank", "mill"),
    )
    hired = ("well", "quarry", "mint", "chapel", "chapter_house", "stone_yard", "grain_store")
    sows = _SOWS + ((1, 1), (7, 2), (8, 1))
    turn = 0
    for holds, name, where, beside in itertools.product(
        payers, hired, ("market", "opponent"), ((), ("infirmary",), ("mill",))
    ):
        if set(beside) & set(holds):
            continue
        for (at, how_many), contested, merchant in itertools.product(sows, (None, 6, 4), (1, 2, 3)):
            for pick in range(4):
                yield Case(
                    holds=holds,
                    market=((name,) if where == "market" else ()) + beside,
                    opponent_holds=(name,) if where == "opponent" else (),
                    acolytes_at=at,
                    acolytes=how_many,
                    stock=stocks[(5 * turn + 7 * pick) % len(stocks)],
                    contested_at=contested,
                    merchant=merchant,
                )
            turn += 1


#: ONE POSITION FOR EACH FAULT, each of them read by hand before it was written here. The grids
#: find how often; these say what, and are small enough to check against the rules by eye.
NAMED: dict[str, Case] = {
    # Two ordinations for one wheat and one silver, the Infirmary free: accepted, not offered.
    FREE_HIRE_NO_BANK: Case(
        holds=("bank", "wagon_yard"), market=("infirmary",), stock=(0, 2, 1), contested_at=6
    ),
    # The Infirmary's fee in the one wheat, both ordinations in silver: accepted, not offered.
    PAID_HIRE_NO_BANK: Case(
        holds=("bank",), market=("infirmary",), stock=(0, 3, 1), contested_at=6
    ),
    # The Infirmary's fee in the Bank's silver and a step in the Bank's silver: offered, refused.
    OFFERED_AND_REFUSED: Case(
        holds=("bank",), market=("infirmary",), stock=(0, 3, 2), contested_at=6
    ),
    # The one wheat hires the Bank and two silver then ordain twice, where the wheat ordains once.
    OWN_COIN_FOR_MORE: Case(holds=(), market=("bank",), acolytes_at=0, acolytes=2, stock=(0, 2, 1)),
    # The same Bank asked for one wheat's worth: a wheat and a silver where a wheat would do.
    OWN_COIN_ONE_FOR_ONE: Case(
        holds=(), market=("bank",), acolytes_at=0, acolytes=2, stock=(0, 3, 2)
    ),
    # The Stone Yard's fee in the Bank's silver, and then the Bank again for the building's stone.
    ACCEPTED_BANK_SPENT: Case(
        holds=("bank",), market=("stone_yard",), acolytes_at=3, acolytes=2, stock=(2, 1, 1),
        contested_at=6,
    ),
    # No silver in hand, and the Mint's fee in the Bank's silver all the same: the silversmith
    # earns it. The engine pays an action building's fee after the duty and offers it before.
    ACCEPTED_FROM_EARNINGS: Case(
        holds=("bank",), opponent_holds=("mint",), acolytes_at=0, acolytes=2, stock=(2, 0, 2)
    ),
    # A Bank in the market named on the action, as it was before the hire became a step.
    ACCEPTED_BANK_ON_THE_ACTION: Case(
        holds=(), market=("bank",), acolytes_at=0, acolytes=2, stock=(0, 3, 2)
    ),
    # A Stone Yard step that names no payment where no Wagon Yard is held: charged, and taken.
    ACCEPTED_UNPAID_STEP: Case(
        holds=("bank",), market=("stone_yard",), acolytes_at=3, acolytes=2, stock=(2, 1, 1),
        contested_at=6,
    ),
}


# ------------------------------------------------------------------------------------------------
# The check.
# ------------------------------------------------------------------------------------------------


@dataclasses.dataclass
class Findings:
    """What a run counted, and up to three examples of each kind."""

    counts: Counter = dataclasses.field(default_factory=Counter)
    examples: dict[str, list[str]] = dataclasses.field(default_factory=dict)

    def add(self, kind: str, example: str) -> None:
        self.counts[kind] += 1
        kept = self.examples.setdefault(kind, [])
        if len(kept) < 3:
            kept.append(example)

    def not_named(self) -> dict[str, int]:
        return {kind: n for kind, n in self.counts.items() if kind.startswith(NOT_NAMED)}

    def faults(self) -> dict[str, int]:
        return {kind: self.counts[kind] for kind in FAULTS if self.counts[kind]}


def _turns(state, config) -> list[FullTurnAction]:
    return [a for a in legal_actions(state, config) if isinstance(a, FullTurnAction)]


def _stock(state, seat) -> tuple[int, int, int]:
    held = state.player_state(seat).resources
    return (held.stone, held.silver, held.wheat)


def _unpaid(action: FullTurnAction) -> FullTurnAction:
    """The turn with its payment taken off: no Bank, and the action building's fee left unsaid."""
    hired = action.hired_building_id
    changes: dict = {
        "bank_payment_building_id": None,
        "bank_payment_building_source": None,
        "bank_payment_replaced_resource": None,
        "bank_payment_silver_amount": None,
        "hire_payments": tuple(
            (name, paid) for name, paid in action.hire_payments if name not in (hired, "bank")
        ),
    }
    if hired is not None and action.free_hire_target_building_id == hired:
        changes.update(
            free_hire_enabler_building_id=None,
            free_hire_target_building_id=None,
            free_hire_target_building_source=None,
        )
    return dataclasses.replace(action, **changes)


def _fee(action: FullTurnAction) -> str | None:
    """How the action building's fee is settled: `free`, a resource, or nothing hired."""
    hired = action.hired_building_id
    if hired is None:
        return None
    if action.free_hire_target_building_id == hired:
        return "free"
    return dict(action.hire_payments).get(hired)


def _payment(action: FullTurnAction) -> tuple:
    return (
        _unpaid(action),
        _fee(action),
        dict(action.hire_payments).get("bank"),
        action.bank_payment_building_source,
        action.bank_payment_replaced_resource,
        action.bank_payment_silver_amount,
    )


def _with_fee(shape: FullTurnAction, fee: str) -> FullTurnAction:
    hired = shape.hired_building_id
    if fee == "free":
        return dataclasses.replace(
            shape,
            free_hire_enabler_building_id="wagon_yard",
            free_hire_target_building_id=hired,
            free_hire_target_building_source=shape.hired_building_source,
        )
    paid = dict(shape.hire_payments)
    paid[hired] = fee
    return dataclasses.replace(shape, hire_payments=tuple(sorted(paid.items())))


def _bank_in_hand(state, config, seat) -> tuple[str, str | None]:
    """Where the Bank is for this seat, and the name an action would have to give it.

    `own` is the seat's; `hired` is one a step this turn has paid for, which an action names no
    source for; `hireable` is one in the market or on the opponent's board that nothing has paid
    for; `none` is anything else.
    """
    source = building_ability_source(state, config, acting_player=seat, building_key="bank")
    if source.source_type == "own_active":
        return "own", "own_active"
    if "bank" in state.turn_progress.used_buildings:
        return "hired", None
    if source.source_type == "live_market_hire":
        return "hireable", "market"
    if source.source_type == "opponent_active_hire":
        return "hireable", source.owner
    return "none", None


def _every_payment(shape: FullTurnAction, *, bank: tuple[str, str | None], silver: int):
    """Every way the record can spell this turn's payment."""
    fees = [shape]
    if shape.hired_building_id is not None:
        fees = [_with_fee(shape, resource) for resource in RESOURCES]
        if shape.free_hire_target_building_id is None:
            fees.append(_with_fee(shape, "free"))
    yield from fees
    if shape.resolution.value not in BANKED:
        return
    where, named = bank
    for paid in fees:
        # ONE MORE THAN THE SEAT HOLDS, so that silver it does not have is asked for once.
        for replaced, amount in itertools.product(("wheat", "stone"), range(1, min(silver, 5) + 2)):
            banked = dataclasses.replace(
                paid,
                bank_payment_building_id="bank",
                bank_payment_building_source=named,
                bank_payment_replaced_resource=replaced,
                bank_payment_silver_amount=amount,
            )
            if where != "hireable":
                yield banked
                continue
            # A BANK NOBODY HAS PAID FOR, NAMED ON THE ACTION, with its own fee each way.
            for own_fee in RESOURCES:
                fees_paid = dict(banked.hire_payments)
                fees_paid["bank"] = own_fee
                yield dataclasses.replace(banked, hire_payments=tuple(sorted(fees_paid.items())))


def _result(state, seat) -> tuple:
    """What a taken turn left: the position without the seat's stock, and the stock."""
    cleared = dataclasses.replace(state, turn_progress=type(state.turn_progress)())
    player = cleared.player_state(seat)
    bare = cleared.with_player_state(
        seat, dataclasses.replace(player, resources=type(player.resources)())
    )
    return bare, _stock(state, seat)


def _the_banks_market_coin(state) -> str | None:
    """The resource this turn paid the supply for its Bank, when that is how it has one."""
    for event in state.turn_progress.events:
        details = dict(event.details)
        if event.event_type is EventType.BUILDING_HIRED and details.get("building_id") == "bank":
            return str(details.get("resource")) if details.get("payee") == "bank" else None
    return None


def _the_bank_is_spent(state) -> bool:
    return any(
        event.event_type is EventType.BUILDING_HIRED
        and dict(event.details).get("enabler_building") == "bank"
        for event in state.turn_progress.events
    )


def _said(action: FullTurnAction) -> str:
    said = [action.resolution.value]
    if action.ordination_steps:
        said.append(",".join(action.ordination_steps))
    if action.construct_building_id:
        said.append("builds %s" % action.construct_building_id)
    if action.hired_building_id:
        said.append("hires %s, fee %s" % (action.hired_building_id, _fee(action)))
    if "bank" in dict(action.hire_payments):
        said.append("hires the Bank on the action, fee %s" % dict(action.hire_payments)["bank"])
    if action.bank_payment_silver_amount:
        said.append(
            "Bank %d silver for %s"
            % (action.bank_payment_silver_amount, action.bank_payment_replaced_resource)
        )
    return " | ".join(said)


def check_turns(state, config, findings: Findings, label: str) -> None:
    """Hold the turns one position offers against the payments it accepts."""
    seat = state.active_player
    offered = _turns(state, config)
    if not offered:
        return
    findings.counts["positions"] += 1
    findings.counts["turns offered"] += len(offered)

    results: dict[FullTurnAction, tuple] = {}
    for action in offered:
        try:
            taken = apply_action(state, action, config).state
        except REFUSALS as refusal:
            kind = (
                OFFERED_AND_REFUSED
                if ONE_TRANSACTION in str(refusal)
                else "%s: offered and refused: %s" % (NOT_NAMED, str(refusal)[:80])
            )
            findings.add(kind, "%s :: %s" % (label, _said(action)))
            continue
        results[action] = _result(taken, seat)
    on_offer = {_payment(action) for action in offered}
    whole = set(results.values())
    stocks_by_position: dict = {}
    for bare, stock in results.values():
        stocks_by_position.setdefault(bare, []).append(stock)

    # THE SHAPES ARE THIS POSITION'S AND A RICHER ONE'S, because a turn the seat cannot pay for in
    # its own coin is not on offer here and may still be one the Bank or the Wagon Yard pays for.
    player = state.player_state(seat)
    richer = state.with_player_state(
        seat,
        dataclasses.replace(player, resources=player.resources.add(stone=3, silver=3, wheat=3)),
    )
    shapes = {_unpaid(action) for action in offered}
    shapes.update(_unpaid(action) for action in _turns(richer, config))

    bank = _bank_in_hand(state, config, seat)
    held = _stock(state, seat)
    silver = held[1]
    spent = _the_bank_is_spent(state)
    market_coin = _the_banks_market_coin(state)
    for shape in shapes:
        if shape.hired_building_id is None and shape.resolution.value not in BANKED:
            continue
        owed = None
        if shape.hired_building_id is not None:
            owed = building_ability_source(
                state, config, acting_player=seat, building_key=shape.hired_building_id
            ).hire_resource
        for candidate in _every_payment(shape, bank=bank, silver=silver):
            if _payment(candidate) in on_offer:
                continue
            try:
                taken = apply_action(state, candidate, config).state
            except REFUSALS:
                # A REFUSAL IS THE ENGINE AGREEING WITH ITSELF: not offered, and not accepted.
                continue
            bare, stock = _result(taken, seat)
            fee = _fee(candidate)
            fee_in_bank_silver = fee == "silver" and owed != "silver"
            on_the_duty = candidate.bank_payment_silver_amount
            replaced = candidate.bank_payment_replaced_resource
            if "bank" in dict(candidate.hire_payments):
                kind = ACCEPTED_BANK_ON_THE_ACTION
            elif spent and (on_the_duty or fee_in_bank_silver):
                kind = ACCEPTED_BANK_SPENT
            elif fee in RESOURCES and held[RESOURCES.index(fee)] < 1:
                kind = ACCEPTED_FROM_EARNINGS
            elif (bare, stock) in whole:
                kind = LEFT_OUT_SAME
            elif any(
                all(kept >= left for kept, left in zip(other, stock, strict=True))
                for other in stocks_by_position.get(bare, ())
            ):
                kind = LEFT_OUT_DEARER
            elif market_coin is not None and (
                (on_the_duty and replaced == market_coin)
                or (fee_in_bank_silver and owed == market_coin)
            ):
                kind = OWN_COIN_FOR_MORE if (on_the_duty or 0) > 1 else OWN_COIN_ONE_FOR_ONE
            elif on_the_duty and fee is not None and not fee_in_bank_silver:
                kind = FREE_HIRE_NO_BANK if fee == "free" else PAID_HIRE_NO_BANK
            else:
                kind = "%s: accepted and not offered: %s, fee %s owed in %s, Bank %s, Bank %s" % (
                    NOT_NAMED,
                    candidate.resolution.value,
                    fee,
                    owed,
                    "on the duty" if on_the_duty else "not on the duty",
                    bank[0],
                )
            findings.add(kind, "%s :: %s -> %d/%d/%d" % (label, _said(candidate), *stock))


def _step_result(state) -> tuple:
    hires = tuple(
        tuple(sorted((key, str(value)) for key, value in dict(event.details).items()))
        for event in state.turn_progress.events
        if event.event_type is EventType.BUILDING_HIRED
    )
    people = tuple(
        ((p.resources.stone, p.resources.silver, p.resources.wheat), p.workforce)
        for p in state.players
    )
    return people, state.turn_progress.used_buildings, state.building_market, hires


def check_steps(state, config, findings: Findings, label: str) -> None:
    """Hold the committed steps one position offers against the payments a step may name."""
    seat = state.active_player
    steps = [step for step in turn_steps(state, config) if not isinstance(step, AlmsThresholdStep)]
    if not steps:
        return
    findings.counts["steps offered"] += len(steps)
    after = []
    for step in steps:
        try:
            taken = apply_turn_step(state, config, step)
        except REFUSALS as refusal:
            findings.add(
                "%s: step offered and refused: %s" % (NOT_NAMED, str(refusal)[:80]),
                "%s :: %s" % (label, step),
            )
            continue
        after.append(_step_result(taken))
    wagon_yard = building_ability_source(
        state, config, acting_player=seat, building_key="wagon_yard"
    )
    hired = [step for step in steps if step.source != "own_active"]
    for shape in {dataclasses.replace(step, hire_payment=None) for step in hired}:
        for paid in (None, *RESOURCES):
            candidate = dataclasses.replace(shape, hire_payment=paid)
            if candidate in steps:
                continue
            try:
                taken = apply_turn_step(state, config, candidate)
            except REFUSALS:
                continue
            result = _step_result(taken)
            if paid is None and wagon_yard.source_type != "own_active":
                kind = ACCEPTED_UNPAID_STEP
            elif result in after:
                kind = LEFT_OUT_SAME
            else:
                kind = "%s: step accepted and not offered: %s paid %s" % (
                    NOT_NAMED,
                    candidate.building_id,
                    paid,
                )
            findings.add(kind, "%s :: %s" % (label, candidate))


def windows(state, config, depth: int = 2) -> Iterator[tuple[tuple[str, ...], object]]:
    """The position, and the positions each committed step leaves, two steps deep.

    A hired Bank arrives as a step, and so does a fee paid in its silver, so the turns that
    follow a step are where half of this is found.
    """
    yield (), state
    if depth <= 0:
        return
    for step in turn_steps(state, config):
        if isinstance(step, AlmsThresholdStep):
            continue
        try:
            after = apply_turn_step(state, config, step)
        except REFUSALS:
            # `check_steps` reports it, in the position that offered it.
            continue
        paid = "" if step.hire_payment is None else ":" + step.hire_payment
        said = step.building_id + paid
        for path, reached in windows(after, config, depth - 1):
            yield (said, *path), reached


def check_position(scenario, findings: Findings, label: str, *, depth: int = 2) -> None:
    for path, state in windows(scenario.state, scenario.config, depth):
        here = label if not path else "%s, after %s" % (label, " > ".join(path))
        check_turns(state, scenario.config, findings, here)
        check_steps(state, scenario.config, findings, here)


def check_cases(cases, folder: Path, findings: Findings | None = None) -> Findings:
    findings = Findings() if findings is None else findings
    for case in cases:
        check_position(position(folder, case), findings, case.label())
    return findings


#: THE SAVED POSITIONS, as the three folders that hold them.
CORPORA = ("scenarios/*.json", "scenarios/playtest/*.json", "positions/*.json")


def corpus_paths(corpora: tuple[str, ...] = CORPORA) -> list[Path]:
    found: list[Path] = []
    for pattern in corpora:
        found.extend(sorted(ROOT.glob(pattern)))
    return [path for path in found if not path.name.startswith("_")]


def check_corpus(paths, findings: Findings | None = None, *, depth: int = 2) -> Findings:
    findings = Findings() if findings is None else findings
    for path in paths:
        check_position(load_scenario(str(path)), findings, str(path.relative_to(ROOT)), depth=depth)
    return findings


def every(things, step: int, start: int = 0):
    """Each `step`-th of them, from `start`: a slice that is the same slice every time."""
    return itertools.islice(things, start, None, step)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    kinds = ("named", "hands", "others", "corpus", "all")
    parser.add_argument("--what", choices=kinds, default="all")
    parser.add_argument("--every", type=int, default=1, help="take each N-th position")
    parser.add_argument("--part", default="0/1", help="i/n: this run's share of them")
    parser.add_argument("--json", type=Path, help="also write the counts here")
    parser.add_argument("--depth", type=int, default=2, help="how many committed steps deep")
    args = parser.parse_args(argv)
    part, of = (int(x) for x in args.part.split("/"))
    findings = Findings()
    with tempfile.TemporaryDirectory() as scratch:
        folder = folder_for_positions(Path(scratch))
        if args.what in ("named", "all"):
            check_cases(NAMED.values(), folder, findings)
        if args.what in ("hands", "all"):
            check_cases(every(every(hands(), args.every), of, part), folder, findings)
        if args.what in ("others", "all"):
            check_cases(every(every(other_buildings(), args.every), of, part), folder, findings)
    if args.what in ("corpus", "all"):
        check_corpus(
            list(every(every(iter(corpus_paths()), args.every), of, part)),
            findings,
            depth=args.depth,
        )
    for kind, count in sorted(findings.counts.items()):
        print("%9d  %s" % (count, kind))
        for example in findings.examples.get(kind, ())[:2]:
            print("             e.g. %s" % example)
    if args.json is not None:
        args.json.write_text(json.dumps(dict(findings.counts), indent=2, sort_keys=True) + "\n")
    return 1 if findings.not_named() else 0


if __name__ == "__main__":
    raise SystemExit(main())
