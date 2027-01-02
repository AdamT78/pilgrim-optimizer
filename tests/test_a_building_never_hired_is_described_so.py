"""A building that is never hired is described as one, by the lookup every board is drawn from.

THE RULE AND THE DESCRIPTION WERE TWO ANSWERS. `NOT_HIRED_AT_ALL` names the Wagon Yard, and the
transition has skipped it ever since: no turn and no step hires one. `building_ability_source`
did not know the set existed. It described a Wagon Yard on the market, or in another seat's hand,
as it describes any building -- a hire at the Merchant's price, usable where the seat could pay
-- and everything drawn from that description quoted a price for a hire the game never offers.

FOUND FROM THE BOARD, 2 January 2027: a Wagon Yard's card reading "Hire: 1 wheat" in gold over a
hire mark that no moment would light. The board now reads the rule itself; this is the other half,
so that the engine's own description agrees with it and no later reader has to know to ask twice.
"""

from __future__ import annotations

from dataclasses import replace

from pilgrim.io.board.buildings import capture_buildings
from pilgrim.io.scenarios import load_scenario
from pilgrim.rules.buildings import (
    NOT_HIRED_AT_ALL,
    BuildingAbilityReason,
    building_ability_in_turn,
    building_ability_source,
    building_live_round,
)

ON_THE_MARKET = "scenarios/wagon_yard_market_not_hireable_001.json"
ANOTHER_SEATS = "scenarios/wagon_yard_opponent_not_hireable_001.json"
THE_SEATS_OWN = "scenarios/wagon_yard_active_free_hire_market_scriptorium_001.json"
GIVEN_AWAY = "scenarios/wagon_yard_donated_no_modifier_001.json"


def _described(path: str, building: str = "wagon_yard", state=None):
    scenario = load_scenario(path)
    state = scenario.state if state is None else state
    named = {"acting_player": state.active_player, "building_key": building}
    return (building_ability_source(state, scenario.config, **named),
            building_ability_in_turn(state, scenario.config, **named))


def test_a_wagon_yard_the_seat_does_not_hold_is_described_as_never_hired() -> None:
    """Falsified by a Wagon Yard on the market described as a hire at the Merchant's price.

    UNAVAILABLE, FOR A REASON OF ITS OWN, AND WITH NO PRICE. Not a refusal about price -- those
    are lifted by a fuller purse, another round or the Wagon Yard's own free hire -- but about
    the building, so the description names no resource, no cost and nobody to pay.

    BOTH LOOKUPS, because they are a deliberate pair: the transition reads the first and every
    board, view and recorder reads the second, and a rule stated in one alone is the fault this
    guard exists for.

    Falsify: describe it as a hire from the market, or from the seat that holds it; leave a
    price, a cost or a payee on the description; say so in one lookup and not the other.
    """
    for path, owner in ((ON_THE_MARKET, None), (ANOTHER_SEATS, "player_two")):
        for source in _described(path):
            assert (source.source_type, source.usable, source.reason) == (
                "unavailable", False, BuildingAbilityReason.NOT_HIRED_AT_ALL), (
                "%s describes a Wagon Yard nobody can hire as %s" % (path, source))
            assert (source.hire_resource, source.hire_cost, source.payable_to) == (None, 0, None), (
                "%s still prices a hire that is never offered: %s" % (path, source))
            assert source.owner == owner, (path, source.owner)


def test_whatever_is_truer_of_a_wagon_yard_is_still_what_is_said() -> None:
    """Falsified by "never hired" said to the seat that holds it, or of a card not yet on the board.

    THE RULE IS ABOUT HIRING AND ABOUT NOTHING ELSE. The seat that holds a Wagon Yard uses it, a
    Wagon Yard given away is given away, and one that has not arrived has not arrived -- each of
    those is said first, as it is of any building, and "never hired" is what is left.

    Falsify: ask the set before asking whose the building is; ask it before asking whether the
    building is live.
    """
    for source in _described(THE_SEATS_OWN):
        assert (source.source_type, source.usable, source.reason) == ("own_active", True, ""), (
            "the seat that holds the Wagon Yard is told %s" % (source,))
    for source in _described(GIVEN_AWAY):
        assert source.reason == BuildingAbilityReason.DONATED, source
    # AND ONE THAT HAS NOT ARRIVED: the market's own Wagon Yard, a round before it goes live.
    scenario = load_scenario(ON_THE_MARKET)
    arrives = building_live_round(scenario.state, "wagon_yard")
    assert arrives is not None and arrives > 1, "the scenario no longer has a round before it"
    early = replace(scenario.state,
                    timing=replace(scenario.state.timing, round_number=arrives - 1))
    for source in _described(ON_THE_MARKET, state=early):
        assert source.reason == BuildingAbilityReason.NOT_LIVE, (
            "a Wagon Yard that has not arrived is described as %s" % (source,))


def test_no_other_building_is_described_as_never_hired() -> None:
    """Falsified by the new reason reaching a building the rule does not name.

    ONE BUILDING, AND THE SET SAYS WHICH. Every other building in the two positions is asked the
    same question and answers as it always has: whatever it says, it does not say this.

    Falsify: answer the reason for every building on the market; key it on anything but the set.
    """
    assert set(NOT_HIRED_AT_ALL) == {"wagon_yard"}
    for path in (ON_THE_MARKET, ANOTHER_SEATS):
        scenario = load_scenario(path)
        others = [entry.id for entry in scenario.config.buildings.catalogue
                  if entry.id not in NOT_HIRED_AT_ALL]
        assert len(others) == 23
        hired = 0
        for building in others:
            for source in _described(path, building):
                assert source.reason != BuildingAbilityReason.NOT_HIRED_AT_ALL, (
                    "%s: %s is described as never hired" % (path, building))
                hired += source.source_type.endswith("_hire")
        assert hired, "%s holds no building described as a hire, so this compared nothing" % path


def test_the_board_and_the_play_view_are_handed_that_description() -> None:
    """Falsified by a board row, or a sentence in the play view, still offering the hire.

    WHAT A PLAYER SEES IS DRAWN FROM THE DESCRIPTION, so the two surfaces are asked directly. The
    board's row carries the reason and no price; the play view's sentence is a refusal and not
    "Usable: pay 1 wheat to the supply", which is what it read.

    Falsify: leave the reason without a sentence; word the sentence as an offer; let the board's
    row keep a resource to pay in.
    """
    from tools.play_server import _building_ability_status_text

    for path in (ON_THE_MARKET, ANOTHER_SEATS):
        scenario = load_scenario(path)
        row = next(row for row in capture_buildings(scenario.state, scenario.config)["buildings"]
                   if row["id"] == "wagon_yard")
        assert (row["source_type"], row["usable"], row["reason"]) == (
            "unavailable", False, "not_hired_at_all"), row
        assert (row["hire_resource"], row["hire_payable_with"], row["hire_free_with"]) == (
            None, [], None), "the board's row still says what a hire would be paid in: %s" % row
        said = _building_ability_status_text(_described(path)[1])
        assert said == "Cannot be hired.", said
