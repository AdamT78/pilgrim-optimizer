"""The Bank, the Scriptorium, the Customs House and the two route buildings on one turn.

THESE WERE FIVE PAIRS THE ENGINE REFUSED AND CALLED DEFERRED. A turn could name one of these
buildings and no more: the validator turned the pair away, the enumeration was built one building
at a time to match, and the passive ones were a second pass that could only carry the turns it
had been written to reach. None of the five was a rule. Ruled 27 December 2026: how the acolytes
moved, what they count as and who carries the majority are separate facts from how a turn is paid.

NO POSITION IN EITHER CORPUS HOLDS TWO OF THEM, which is how it stood so long -- measured, the
change this file guards moved three offers in `scenarios/` and none in `scenarios/playtest/`. So
the positions are made here, out of the one full board the repository keeps for the Bank, and
written nowhere: a scenario file is a thing somebody has to maintain, and these are five edits to
one position.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pilgrim.io.board.duty import duty_value_for_action
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction
from pilgrim.model.enums import EventType, TurnResolutionType
from pilgrim.rules import transition
from pilgrim.rules.transition import apply_action, apply_turn_step, legal_actions, turn_steps

ROOT = Path(__file__).resolve().parents[1]
FULL_BOARD = ROOT / "positions" / "bank_on_a_full_board.json"

# WHERE THE TILES ARE ON THAT BOARD, by the engine's own numbering.
CITY, PRODUCE, GIVE_ALMS, ORDINATION, TAXATION = 0, 1, 5, 6, 8
CONSTRUCT = 4


def _position(
    tmp_path: Path,
    *,
    holds: tuple[str, ...],
    acolytes: dict[int, int],
    stone: int = 0,
    silver: int = 0,
    wheat: int = 0,
    opponent: dict[int, int] | None = None,
    live_in_market: tuple[str, ...] = (),
    merchant: int = 1,
):
    """The Bank's full board with a different hand: what the seat holds, and where it stands."""
    written = json.loads(FULL_BOARD.read_text(encoding="utf-8"))
    state = written["initial_state"]
    seat = state["players"]["player_one"]
    seat["player_board_slots"]["active_buildings"] = list(holds)
    seat["resources"] = {"stone": stone, "silver": silver, "wheat": wheat}
    mancala = [0] * 9
    for where, how_many in acolytes.items():
        mancala[where] = how_many
    seat["workforce"]["mancala"] = mancala
    for where, how_many in (opponent or {}).items():
        state["players"]["player_two"]["workforce"]["mancala"][where] = how_many
    state["merchant_board_position"] = merchant

    # A BUILDING IS ON A SEAT'S BOARD, IN THE MARKET, OR NOT IN THE GAME, and each one that is in
    # the game goes live in a round of its own. The position is in round three, so a round of two
    # is live and a round past it is not yet.
    market = [name for name in state["building_market"] if name not in holds]
    for name in live_in_market:
        if name not in market:
            market.append(name)
    state["building_market"] = market
    rounds: dict[str, int] = {}
    for at, name in enumerate(live_in_market):
        rounds[name] = 2 + at
    later = 14
    for name in list(market) + list(holds):
        if name in rounds:
            continue
        rounds[name] = later
        later += 1
    state["building_availability"] = rounds

    # A SCENARIO FINDS ITS SETUP, AND THE SETUP ITS CONFIGS, BY WALKING UP FROM WHERE IT SITS, so
    # the copy sits somewhere with the same shape above it -- as the Confession Box's CLI tests
    # already do.
    folder = tmp_path / "scenarios"
    folder.mkdir(exist_ok=True)
    configs = tmp_path / "configs"
    if not configs.exists():
        configs.symlink_to(ROOT / "configs")
    path = folder / "position.json"
    path.write_text(json.dumps(written), encoding="utf-8")
    return load_scenario(str(path))


def _turns(scenario) -> list[FullTurnAction]:
    return [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    ]


def _walks_with(action: FullTurnAction) -> str | None:
    return action.sow_route_building_id or action.sow_route_secondary_building_id


def _stock(state) -> tuple[int, int, int]:
    held = state.player_state(state.active_player).resources
    return (held.stone, held.silver, held.wheat)


def _reading(scenario, action: FullTurnAction) -> tuple[str, int, int, int]:
    read = duty_value_for_action(scenario.state, scenario.config, action)
    return (
        read.strength.value,
        read.duty_value,
        read.player_acolytes,
        read.effective_player_acolytes,
    )


def _ordinations(scenario) -> list[FullTurnAction]:
    return [
        action
        for action in _turns(scenario)
        if action.resolution is TurnResolutionType.ORDINATION
    ]


def _events(result, kind: EventType) -> list[dict]:
    return [dict(event.details) for event in result.events if event.event_type is kind]


def test_a_turn_paid_with_the_bank_keeps_the_scriptorium(tmp_path: Path) -> None:
    """A seat holding both is at a majority whichever way it pays.

    THE FAULT THIS WAS: one acolyte on Ordination against one of somebody else's is parity, and
    the Scriptorium makes it two against one. The seat holds one wheat and three silver, so a
    second ordination has to be paid with the Bank -- and the Bank's turns were enumerated in a
    pass that ran with the Scriptorium switched off. Pressing the Bank dropped the seat from a
    duty value of two to one, so the second ordination it was pressing the Bank FOR was not
    there to take.
    """
    both = _position(
        tmp_path,
        holds=("bank", "scriptorium"),
        acolytes={GIVE_ALMS: 1},
        silver=3,
        wheat=1,
        opponent={ORDINATION: 1},
    )
    offered = _ordinations(both)
    assert offered, "the position offers no ordination at all, so nothing below was looked at"
    assert all(action.effective_acolyte_building_id == "scriptorium" for action in offered), (
        "a seat holding a Scriptorium is offered an ordination that does not count it: %s"
        % [action for action in offered if action.effective_acolyte_building_id is None]
    )
    assert {_reading(both, action) for action in offered} == {("majority", 2, 1, 2)}

    twice = [
        action
        for action in offered
        if action.ordination_steps == ("ordain", "ordain")
        and action.bank_payment_silver_amount == 1
    ]
    assert len(twice) == 1, (
        "two ordinations for one wheat and one of the Bank's silver is offered %d times, and it "
        "is the turn the seat holds both buildings to take" % len(twice)
    )
    taken = apply_action(both.state, twice[0], both.config)
    assert _stock(both.state) == (0, 3, 1)
    assert _stock(taken.state) == (0, 2, 0)
    assert _events(taken, EventType.DUTY_RESOLUTION)[0]["strength"] == "majority"

    # AND WITHOUT THE SCRIPTORIUM THE SAME BOARD IS PARITY, which is what makes the above a
    # fact about the building and not about the position: one step, however it is paid.
    bank_alone = _position(
        tmp_path,
        holds=("bank",),
        acolytes={GIVE_ALMS: 1},
        silver=3,
        wheat=1,
        opponent={ORDINATION: 1},
    )
    alone = _ordinations(bank_alone)
    assert {_reading(bank_alone, action) for action in alone} == {("parity", 1, 1, 1)}
    assert {action.ordination_steps for action in alone} == {("ordain",)}


@pytest.mark.parametrize(
    "building, acolytes",
    [
        # THE ONLY WAY FROM PRODUCE TO ORDINATION WITH THREE IS THROUGH THE CITY, against the
        # river, which is the Kogge's.
        ("kogge", {PRODUCE: 3}),
        # AND ONE ACOLYTE IN THE CITY REACHES ORDINATION ONLY BY STEPPING OVER GIVE ALMS, which
        # is the Cloisters'.
        ("cloisters", {CITY: 1}),
    ],
)
def test_the_bank_pays_on_a_walk_that_needs_a_route_building(
    tmp_path: Path, building: str, acolytes: dict[int, int]
) -> None:
    """How the acolytes moved is not a fact about how the turn is paid.

    A FLAG ON THE WALK SWITCHED THE BANK OFF and the validator refused the pair as deferred, so a
    seat that could only reach Ordination by its Kogge was offered one ordination for its one
    wheat and could not buy the second with three silver in hand.
    """
    scenario = _position(tmp_path, holds=("bank", building), acolytes=acolytes, silver=3, wheat=1)
    offered = _ordinations(scenario)
    assert offered
    assert {_walks_with(action) for action in offered} == {building}, (
        "the position was written so that Ordination is reached only by the %s, and it is "
        "reached some other way: %s" % (building, {_walks_with(action) for action in offered})
    )
    with_the_bank = {
        (action.ordination_steps, action.bank_payment_silver_amount)
        for action in offered
        if action.bank_payment_building_id == "bank"
    }
    assert with_the_bank == {
        (("ordain",), 1),
        (("ordain", "ordain"), 1),
        (("ordain", "ordain"), 2),
        (("ordain", "mission"), 1),
        (("ordain", "mission"), 2),
    }, "the Bank's turns on a %s walk are not the five a plain walk offers: %s" % (
        building,
        sorted(with_the_bank),
    )
    # AND EVERY ONE OF THEM CAN BE TAKEN, which is the validator's half of the same sentence.
    for action in offered:
        taken = apply_action(scenario.state, action, scenario.config)
        paid = action.bank_payment_silver_amount or 0
        steps = len(action.ordination_steps)
        assert _stock(taken.state) == (0, 3 - paid, 1 - (steps - paid)), (action, _stock(taken.state))


@pytest.mark.parametrize(
    "building, acolytes",
    [("kogge", {PRODUCE: 3}), ("cloisters", {CITY: 1})],
)
def test_the_scriptorium_counts_on_a_walk_that_needs_a_route_building(
    tmp_path: Path, building: str, acolytes: dict[int, int]
) -> None:
    """The extra acolyte is counted wherever the seat stands, however it got there.

    THE SCRIPTORIUM'S PASS REFUSED ANY TURN THAT NAMED A ROUTE BUILDING, so on a Kogge or a
    Cloisters walk the seat was counted without it: every such turn in a probe of 1,136, and
    here one acolyte against one where the card says two against one.
    """
    scenario = _position(
        tmp_path,
        holds=("scriptorium", building),
        acolytes=acolytes,
        silver=3,
        wheat=2,
        opponent={ORDINATION: 1},
    )
    walked = [action for action in _turns(scenario) if _walks_with(action) == building]
    assert walked
    # A TITHE AND A DONATED BUILDING READ NO DUTY VALUE, so there is nothing for it to count on.
    counted_on = [
        action
        for action in walked
        if action.resolution
        not in (TurnResolutionType.TITHE, TurnResolutionType.GIVE_ALMS_DONATE_BUILDING)
    ]
    assert counted_on
    missing = [action for action in counted_on if action.effective_acolyte_building_id is None]
    assert not missing, (
        "%d of the %d turns on a %s walk do not count the Scriptorium the seat holds"
        % (len(missing), len(counted_on), building)
    )
    offered = [
        action for action in counted_on if action.resolution is TurnResolutionType.ORDINATION
    ]
    assert {_reading(scenario, action) for action in offered} == {("majority", 2, 1, 2)}
    assert ("ordain", "ordain") in {action.ordination_steps for action in offered}
    for action in offered:
        taken = apply_action(scenario.state, action, scenario.config)
        assert _events(taken, EventType.DUTY_RESOLUTION)[0]["strength"] == "majority"


def test_the_customs_house_carries_a_taxation_reached_by_the_kogge(tmp_path: Path) -> None:
    """One acolyte against two is a majority on Taxation, for a seat holding the building.

    The Customs House's pass refused a route building's turns exactly as the Scriptorium's did.
    Three acolytes in the City reach Taxation only against the river, and the two that an
    opponent has standing there would otherwise leave the seat in a minority it cannot pay for.
    """
    scenario = _position(
        tmp_path,
        holds=("customs_house", "kogge"),
        acolytes={CITY: 3},
        opponent={TAXATION: 2},
    )
    offered = [
        action for action in _turns(scenario) if action.resolution is TurnResolutionType.TAXATION
    ]
    assert offered
    assert {_walks_with(action) for action in offered} == {"kogge"}
    assert all(action.taxation_majority_building_id == "customs_house" for action in offered)
    assert {_reading(scenario, action)[:2] for action in offered} == {("majority", 2)}
    for action in offered:
        assert len(action.taxation_step2_resources) == 2
        apply_action(scenario.state, action, scenario.config)


def test_a_seat_holding_both_passive_buildings_is_carried_by_both(tmp_path: Path) -> None:
    """Each pass ran with the other switched off, so one building went missing from the turn.

    On Taxation the Customs House's pass won and the Scriptorium was dropped; everywhere else it
    was the other way about and nothing was lost. A turn names what it was resolved with, so a
    Taxation that leaves one out is resolved without it.
    """
    scenario = _position(
        tmp_path,
        holds=("scriptorium", "customs_house"),
        acolytes={7: 1},
        opponent={TAXATION: 2},
    )
    offered = _turns(scenario)
    taxation = [action for action in offered if action.resolution is TurnResolutionType.TAXATION]
    assert taxation
    for action in taxation:
        assert action.taxation_majority_building_id == "customs_house"
        assert action.effective_acolyte_building_id == "scriptorium"
        taken = apply_action(scenario.state, action, scenario.config)
        carried_by = {details.get("building") for details in _events(taken, EventType.BUILDING_BONUS)}
        assert {"scriptorium", "customs_house"} <= carried_by, carried_by
    # AND THE CUSTOMS HOUSE IS NAMED ON TAXATION ALONE, which is all it acts on.
    assert not [
        action
        for action in offered
        if action.resolution is not TurnResolutionType.TAXATION
        and action.taxation_majority_building_id is not None
    ]


def test_a_route_building_hired_in_the_banks_silver_has_spent_the_one_transaction(
    tmp_path: Path,
) -> None:
    """The Bank on a walk does not become the Bank twice.

    The Kogge is in the market and the Merchant stands on Produce, so its fee is owed in wheat.
    A seat holding the Bank may pay that fee in silver, and that is the transaction: the duty's
    own cost is then paid in wheat or not at all. Paid in wheat, the Bank is still to be spent.
    """
    scenario = _position(
        tmp_path,
        holds=("bank",),
        acolytes={PRODUCE: 3},
        silver=3,
        wheat=2,
        live_in_market=("kogge",),
        merchant=PRODUCE,
    )
    offered = _ordinations(scenario)
    by_fee: dict[str, list[FullTurnAction]] = {"silver": [], "wheat": []}
    for action in offered:
        assert _walks_with(action) == "kogge"
        by_fee[dict(action.hire_payments)["kogge"]].append(action)
    assert by_fee["silver"] and by_fee["wheat"]

    assert not [
        action for action in by_fee["silver"] if action.bank_payment_building_id is not None
    ], "a turn that paid the Kogge's fee in the Bank's silver also pays its duty with the Bank"
    assert {
        (action.ordination_steps, action.bank_payment_silver_amount)
        for action in by_fee["wheat"]
        if action.bank_payment_building_id == "bank"
    } == {
        (("ordain",), 1),
        (("ordain", "ordain"), 1),
        (("ordain", "ordain"), 2),
        (("ordain", "mission"), 1),
        (("ordain", "mission"), 2),
    }
    for action in offered:
        taken = apply_action(scenario.state, action, scenario.config)
        spent_on_hires = [
            details
            for details in _events(taken, EventType.BUILDING_HIRED)
            if details.get("enabler_building") == "bank"
        ]
        spent_on_the_duty = [
            details
            for details in _events(taken, EventType.BUILDING_BONUS)
            if details.get("action") == "payment_substitution"
        ]
        assert len(spent_on_hires) + len(spent_on_the_duty) <= 1, action


def test_the_turns_are_enumerated_once_with_what_the_seat_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One enumeration, told up front what is in play -- and not one per building.

    A SECOND PASS IS WHAT BROUGHT THE TWINS. While a passive building was a pass of its own, the
    turn without it had been made already and had to be found and removed, first by equality and
    then by a key; each of those missed something. With one enumeration the weaker turn is never
    made, so the guard worth having is that it stays one.
    """
    said: list[tuple[bool, bool]] = []
    enumerate_turns = transition._legal_full_turn_actions_for_state

    def counted(state, config, **flags):
        said.append(
            (
                flags["uses_scriptorium_effective_counts"],
                flags["uses_customs_house_taxation_override"],
            )
        )
        return enumerate_turns(state, config, **flags)

    monkeypatch.setattr(transition, "_legal_full_turn_actions_for_state", counted)
    for holds, expected in (
        (("bank",), (False, False)),
        (("scriptorium",), (True, False)),
        (("customs_house",), (False, True)),
        (("bank", "scriptorium", "customs_house"), (True, True)),
    ):
        del said[:]
        scenario = _position(tmp_path, holds=holds, acolytes={GIVE_ALMS: 1}, silver=2, wheat=1)
        legal_actions(scenario.state, scenario.config)
        assert said == [expected], (
            "a seat holding %s had its turns enumerated %d times, with these counts: %s"
            % (", ".join(holds), len(said), said)
        )


def test_the_bank_switched_off_is_the_same_turns_less_the_ones_it_pays(tmp_path: Path) -> None:
    """The one switch the enumeration keeps does one thing, and this is where that is held.

    A BANK PAYMENT IS A CHOICE, so its turns stand beside the turns without it and a guard may
    ask for the position with the Bank off -- the Bank's own guard does, to show that a hire
    moved and nothing else did. But every position that guard reads holds no Bank of its own, so
    the switch changes nothing there and a switch that did nothing would have passed it.
    Measured, by removing it. Here the seat holds one.
    """
    scenario = _position(
        tmp_path,
        holds=("bank", "scriptorium"),
        acolytes={GIVE_ALMS: 1},
        silver=3,
        wheat=1,
        opponent={ORDINATION: 1},
    )
    offered = _turns(scenario)
    paid_with_the_bank = [
        action for action in offered if action.bank_payment_building_id is not None
    ]
    assert paid_with_the_bank, "the position offers no turn paid with the Bank to switch off"
    switched_off = [
        action
        for action in transition._legal_full_turn_actions(
            scenario.state,
            scenario.config,
            allow_bank_modifier=False,
        )
        if isinstance(action, FullTurnAction)
    ]
    assert len(switched_off) == len(offered) - len(paid_with_the_bank)
    assert set(switched_off) == set(offered) - set(paid_with_the_bank)


@pytest.mark.parametrize(
    "building, acolytes, tile, resolution, expected",
    [
        # TWO SOWN ONTO ALLOCATION AND TAXATION, two of somebody else's on Taxation and no
        # silver: a minority the seat could not pay for, and a majority with the building.
        (
            "customs_house",
            {ORDINATION: 2},
            TAXATION,
            "taxation",
            {"strength": "majority", "duty_value": 2, "silver_cost": 0, "refusal": None},
        ),
        # AND TWO SOWN ONTO GIVE ALMS AND ORDINATION, two opposing on Ordination: one against
        # two is a minority, and counted as two it is parity with nothing to pay. The seat holds
        # no wheat, so the ordination is closed all the same -- and for THAT, which is a thing
        # it is short of on any tile, and not for a cost the Scriptorium has just lifted.
        (
            "scriptorium",
            {CONSTRUCT: 2},
            ORDINATION,
            "ordination",
            {"strength": "parity", "duty_value": 1, "silver_cost": 0, "refusal": "no_wheat"},
        ),
    ],
)
def test_the_standing_reading_counts_a_passive_building_whatever_turn_asks_it(
    tmp_path: Path,
    building: str,
    acolytes: dict[int, int],
    tile: int,
    resolution: str,
    expected: dict[str, object],
) -> None:
    """Why a tile is open or closed is read from the position, not from the turn asking.

    THE BOARD ASKS THROUGH WHICHEVER TURN OF THE SOW IT HAS TO HAND, and that is usually a tithe
    -- which names neither building, because neither acts on a tithe. The reading took its
    counts from the turn's own fields, so a seat holding the building was told it was
    outnumbered with no silver to pay, and the board printed "take a Tithe" over a duty the
    engine was offering. Seen on the board for both buildings, on main, on a plain walk.

    AND THE CAUSE THE READING NAMES IS READ THE SAME WAY, now that it names one. The same counts
    settle what the tile costs, and the cost is the first thing a closed action is told -- so a
    reading that forgot the building would tell its owner they were outnumbered again, in the
    new words.
    """
    scenario = _position(tmp_path, holds=(building,), acolytes=acolytes, opponent={tile: 2})
    # ONLY THE SOWS THAT LEAVE THE SEAT ON THE TILE HAVE ANYTHING TO SAY ABOUT IT. A tile the
    # sow does not reach is absent from the reading rather than present and closed.
    asked: list[tuple[FullTurnAction, dict[str, object]]] = []
    for action in _turns(scenario):
        standing = transition.standing_after_sow(scenario.state, scenario.config, action)
        if tile in standing:
            asked.append((action, standing[tile]["resolutions"][resolution]))
    assert TurnResolutionType.TITHE in {action.resolution for action, _read in asked}, (
        "no tithe is among the turns that reach the tile, and a tithe is the turn the fault "
        "was asked through"
    )
    assert any(action.selected_duty != tile for action, _read in asked)
    for action, read in asked:
        # THE ORDINATION'S ROWS ARE ITS OWN GUARD'S, in tests/test_duty_action_refusals.py; what
        # is held here is everything the tile says of the action as a whole.
        read = {key: said for key, said in read.items() if key != "steps"}
        assert read == expected, (
            "asked through a %s on tile %d, the %s owner's standing on tile %d reads %s"
            % (action.resolution.value, action.selected_duty, building, tile, read)
        )


def test_no_position_offers_a_turn_short_of_a_passive_building_the_seat_holds() -> None:
    """Over every written position: a building in play is on every turn it acts on.

    THE GENERAL FORM OF THE THREE SPECIFIC FAULTS ABOVE, asked of the corpora rather than of
    positions written to show it. It would have caught the Customs House's surviving twins and
    the Scriptorium's, which were found one at a time and from the board.
    """
    held, read = {"scriptorium": 0, "customs_house": 0}, 0
    paths = sorted((ROOT / "scenarios").glob("*.json"))
    paths += sorted((ROOT / "scenarios" / "playtest").glob("*.json"))
    paths += sorted((ROOT / "positions").glob("*.json"))
    for path in paths:
        scenario = load_scenario(str(path))
        # THE POSITION AS IT STANDS, AND AS IT STANDS ONCE EITHER BUILDING HAS BEEN HIRED. A
        # passive building hired by a step is in play for the rest of the turn exactly as an
        # owned one is, and the turns after the step are a different set from the turns before.
        windows = [scenario.state]
        for step in turn_steps(scenario.state, scenario.config):
            if getattr(step, "building_id", None) in held:
                windows.append(apply_turn_step(scenario.state, scenario.config, step))
        for state in windows:
            scriptorium = transition.a_scriptorium_is_in_play(state, scenario.config)
            customs_house = transition.a_customs_house_is_in_play(state, scenario.config)
            held["scriptorium"] += scriptorium
            held["customs_house"] += customs_house
            if not scriptorium and not customs_house:
                continue
            for action in legal_actions(state, scenario.config):
                if not isinstance(action, FullTurnAction):
                    continue
                read += 1
                if scriptorium and action.resolution not in (
                    TurnResolutionType.TITHE,
                    TurnResolutionType.GIVE_ALMS_DONATE_BUILDING,
                ):
                    assert action.effective_acolyte_building_id == "scriptorium", (
                        path.name,
                        action,
                    )
                if customs_house and action.resolution is TurnResolutionType.TAXATION:
                    assert action.taxation_majority_building_id == "customs_house", (
                        path.name,
                        action,
                    )
    # AND IT LOOKED AT SOMETHING. Measured on the day it was written; a corpus that lost every
    # one of these positions would pass the loop above by reading nothing.
    #
    # AND ONE WINDOW OF EACH BUILDING AND 106 TURNS MORE, 31 December 2026, with
    # `scriptorium_and_customs_house_on_a_full_board`: a seat holding both, so its one window
    # counts once for each, and every one of its 106 turns is read. It was 16, 21 and 606.
    assert (held["scriptorium"], held["customs_house"], read) == (17, 22, 712)
