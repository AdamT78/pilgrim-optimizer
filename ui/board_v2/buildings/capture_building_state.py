#!/usr/bin/env python3
"""Capture what the engine KNOWS about the twelve buildings, so a page can draw it without deciding it.

ON THIS SIDE OF THE SEAM ON PURPOSE, for the same reason capture_sow_offers.py is: this writes
the file that crosses the seam, so it is the one script that has to know both sides. The
generator still imports only the standard library and its own three modules, and still builds on
whatever Python a laptop happens to have. The engine needs 3.12; this does too, and nothing in
the board's build does.

WHY THIS EXISTS. ui/board_v2 has no building knowledge at all, and the sow recordings cannot
carry any -- a recording is a projection of one turn's offers and says nothing about who owns
what. So the column either invents its twelve or it is given them. Inventing them was the
obvious first move and is wrong for a reason worth writing down: every value the column draws
already exists in the engine, and most of them in one place. `BuildingAbilitySource` carries
`owner`, `usable`, `reason`, `hire_resource`, `hire_cost` and `payable_to` for one building and
one player, which is very nearly the column's row model as it stands. A fixture written by hand
would be a second, worse copy of that, and it would use names nobody else uses.

WHAT IS RECORDED, and what is deliberately not:

  * Every building the board may have to draw, as ids. That is NOT just the keys of
    `state.building_availability`, which was this recorder's first answer and was wrong:
    conversions_2p holds twelve in availability, eleven in the market and three owned, so two
    of the owned ones are outside availability altogether and were being dropped. The set is
    the union of availability, the market, and everything any player holds or has donated, and
    a building outside availability records `live_round: null` rather than a made-up number.
  * For each, the engine's own resolution of how the ACTIVE player may reach it right now:
    `source_type`, `owner`, `usable`, `reason`, and the hire's resource, cost and payee.
  * Who owns what and what has been donated, read off each player's `player_board_slots`.
  * The round and season, and which seat is acting.

  * NOT the names, levels, categories or effect text. Those are in configs/buildings.json and
    the board reads that file itself. Wording on this board comes from data and from one place;
    a capture that also carried the names would be a second place for them to drift.

WHAT IT RECORDS NOW THAT IT ONCE COULD NOT, because this paragraph used to say the opposite
and the engine has since answered it. "In effect for a player" -- owned by them, or hired by
them this turn -- was half recoverable: ownership was, the hire was not, because the turn folded
its hires into `used_buildings` and the engine afterwards knew a building had been used without
knowing somebody had paid to borrow it. `TurnProgress.hired_buildings` now derives that from the
turn's own BUILDING_HIRED events, so `hired_by` carries a seat and the in-effect iron on the
cards is driven by the engine rather than by the page's guess.

THE REASON IS ALSO THE TURN'S NOW, NOT JUST THE POSITION'S. This asks
`building_ability_in_turn()` rather than `building_ability_source()`, so a building whose
allowance this turn has already spent records ALREADY_USED, and a permitter still working
records EFFECT_APPLIES_FOR_REST_OF_TURN, instead of both recording the stale "you may hire this"
that the bare source lookup correctly still reports. The window reasons -- MID_SOW,
END_OF_TURN_NOT_REACHED, BEGINNING_OF_TURN_PASSED -- are deliberately NOT here: they belong to
`building_ability_windows()` and describe three turn windows at once, which is a projection this
column has no way to draw.

    python3 ui/board_v2/buildings/capture_building_state.py --scenario kogge_and_cloisters_2p \
        --out ui/board_v2/buildings/recordings/building_state.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
# Three hops to the repo root: ui/board_v2/buildings -> ui/board_v2 -> ui -> root. The sow
# recorder's note about this is not decoration; it has had the depth wrong twice, and a wrong
# depth puts sys.path at the repo's PARENT and fails with ModuleNotFoundError rather than
# anything that names the cause.
ROOT = HERE.parents[2]
OUT = HERE / "recordings" / "building_state.json"
SCENARIOS = ROOT / "scenarios" / "playtest"


class Engine:
    """The handful of engine names this recorder uses, so one import feeds every call."""

    __slots__ = ("load", "source", "start_of_turn", "end_of_turn", "route",
                 "hire_window_names", "hire_windows", "ship_advance", "ship_is_site")

    def __init__(self, **named):
        for key, value in named.items():
            setattr(self, key, value)


def _engine() -> Engine:
    """Import the engine, or say plainly why it could not be."""
    sys.path.insert(0, str(ROOT))
    try:
        from pilgrim.io.scenarios import load_scenario
        from pilgrim.rules.buildings import (
            END_OF_TURN_BUILDING_IDS,
            HIRE_WINDOW_BUILDING_IDS,
            HIRE_WINDOW_NAMES,
            ROUTE_BUILDING_IDS,
            START_OF_TURN_BUILDING_IDS,
            building_ability_in_turn,
        )
        # THE SHIP, BECAUSE THE SEASON IS ITS DOING AND NOT THE ROUND COUNTER'S. See
        # _rounds_to_season_end for why these two and not config.rounds_per_season.
        from pilgrim.rules.ship import advance_ship_position, is_pilgrimage_site
    except SyntaxError as bad:                       # the engine needs 3.12+; the board does not
        raise SystemExit(
            "the engine will not import under Python %d.%d -- it needs 3.12 or newer. This "
            "recorder is the only thing in ui/board_v2 that needs it, which is why it is a "
            "separate script run when the state changes rather than part of the page build: %s"
            % (sys.version_info[0], sys.version_info[1], bad)
        ) from bad
    return Engine(
        load=load_scenario,
        source=building_ability_in_turn,
        start_of_turn=frozenset(START_OF_TURN_BUILDING_IDS),
        end_of_turn=frozenset(END_OF_TURN_BUILDING_IDS),
        route=frozenset(ROUTE_BUILDING_IDS),
        hire_window_names=tuple(HIRE_WINDOW_NAMES),
        hire_windows={name: frozenset(ids) for name, ids in HIRE_WINDOW_BUILDING_IDS.items()},
        ship_advance=advance_ship_position,
        ship_is_site=is_pilgrimage_site,
    )


def _rounds_to_season_end(state, config, eng: Engine) -> int:
    """How many more rounds before the season ends, walked with the engine's own two functions.

    NOT config.rounds_per_season, WHICH WOULD BE WRONG AND LOOK RIGHT. timing.py's season check
    carries the reason in its own docstring -- "Legacy round-cadence season check (ship-triggered
    seasons are authoritative)" -- and the two disagree by more than a rounding. The ship walks
    one step a round along a 26-step path and the season ends when it reaches a pilgrimage site;
    configs/ship.json puts those at 4, 8, 13, 17, 21 and 0, so the seasons run 4, 4, 5, 4, 4, 5
    rounds. rounds_per_season says 3. Measured on conversions_2p at round 2 with the ship on 1:
    the ship says three more rounds and the legacy cadence says one.

    SO IT IS WALKED RATHER THAN SOLVED. advance_ship_position and is_pilgrimage_site are the
    engine's; stepping one and asking the other is reading the rule rather than restating where
    the sites are. A closed form here would be a second copy of configs/ship.json.

    AND ZERO MEANS THIS ROUND, which is what a board wants to say: the ship is standing on a
    site now, so the season ends when this round does.
    """
    ship = config.ship
    at = int(state.ship_position)
    if eng.ship_is_site(at, ship):
        return 0
    # THE PATH IS FINITE AND THE WALK IS CAPPED TO IT. A config with no sites on it at all would
    # otherwise spin here; one lap is enough to find every site there is.
    for step in range(1, int(ship.path_length) + 1):
        at = eng.ship_advance(at, ship)
        if eng.ship_is_site(at, ship):
            return step
    raise SystemExit(
        "the ship's path has no pilgrimage site on it, so no season can ever end: %s" % (ship,))


def _owner_and_donated(state) -> tuple[dict[str, int], set[str]]:
    """Who holds what, by seat index, and which of those have been given away.

    A donated building STAYS on its owner's board and still fills a slot, so it is both owned and
    donated at once. The two are recorded separately rather than as one enum for that reason:
    collapsing them would lose the owner of a donated building, which is the player the column
    has to name.
    """
    owner: dict[str, int] = {}
    donated: set[str] = set()
    for seat, player in enumerate(state.players):
        slots = getattr(player, "player_board_slots", None)
        if slots is None:
            continue
        for building_id in tuple(getattr(slots, "active_buildings", ()) or ()):
            owner[str(building_id)] = seat
        for building_id in tuple(getattr(slots, "donated_buildings", ()) or ()):
            owner[str(building_id)] = seat
            donated.add(str(building_id))
    return owner, donated


def capture(state, config, eng: Engine) -> dict:
    """Project the engine's building state onto the fields the column draws, and no others."""
    availability = {str(key): int(value) for key, value in state.building_availability}
    owner, donated = _owner_and_donated(state)
    acting = state.active_player
    market = tuple(str(building_id) for building_id in getattr(state, "building_market", ()) or ())
    used = {str(building_id) for building_id in state.turn_progress.used_buildings}
    # A TURN HAS ONE HIRER, so the set plus the acting seat is the whole of "hired by whom".
    # A map from building to seat would be a second place for the same fact to go stale.
    hired = {str(building_id) for building_id in state.turn_progress.hired_buildings}

    # The union, for the reason in the docstring: an owned building that has left the market
    # is still on somebody's board and still has to be drawn.
    ids = set(availability) | set(market) | set(owner) | set(donated)

    # AND EVERY ONE OF THEM HAS A MOMENT, CHECKED HERE RATHER THAN DISCOVERED ON THE BOARD.
    #
    # The window list is hand-kept, so the thing that goes wrong with it is a building added to
    # the catalogue and not added to a window -- which on the board is silence: a card that never
    # offers its hire and never says why. Caught at the recorder instead, where the fix is one
    # line in the set it belongs to.
    #
    # BOTH WAYS. A window naming a building this position has never heard of is the same mistake
    # read from the other end, and usually a rename.
    windowed = set().union(*eng.hire_windows.values())
    missing = sorted(ids - windowed)
    if missing:
        raise SystemExit(
            "%s stands in this position and no hire window names %s -- see "
            "HIRE_WINDOW_BUILDING_IDS in pilgrim/rules/buildings.py, which has to name every "
            "building the board may draw"
            % (", ".join(missing), "it" if len(missing) == 1 else "them"))
    catalogue = {str(entry.id) for entry in config.buildings.catalogue}
    stray = sorted(windowed - catalogue)
    if stray:
        raise SystemExit(
            "the hire windows name %s, which the building catalogue does not contain -- a "
            "renamed building leaves its old name behind in a window" % ", ".join(stray))

    rows = []
    for building_id in sorted(ids):
        # The engine answers "how may THIS player reach THIS building right now", which is the
        # question the column is asking on behalf of whoever is acting. Asking it per seat would
        # record four answers where the board can only ever draw one.
        source = eng.source(state, config, acting_player=acting, building_key=building_id)
        rows.append(
            {
                "id": building_id,
                "live_round": availability.get(building_id),
                "owner": owner.get(building_id),
                # THE SEAT THAT PAID TO BORROW IT, which is the acting one or nobody: see
                # `hired` above. This was null in every recording until the engine could derive
                # the turn's hires, and the page has been reading it the whole time.
                "hired_by": int(acting) if building_id in hired else None,
                "donated": building_id in donated,
                "in_market": building_id in market,
                "used_this_turn": building_id in used,
                "source_type": str(source.source_type),
                "usable": bool(source.usable),
                "reason": str(source.reason or ""),
                "hire_resource": (
                    None if source.hire_resource is None else str(source.hire_resource)
                ),
                "hire_cost": int(source.hire_cost),
                "payable_to": None if source.payable_to is None else str(source.payable_to),
            }
        )

    return {
        "scenario": None,                       # filled by main(), which is the only thing that
        "round": int(state.timing.round_number),  # knows what it was asked to load
        "season": int(state.timing.season_number),
        "turn_in_round": int(state.timing.turn_in_round),
        "acting_seat": int(acting),
        # WHAT THE ACTING SEAT CAN ACTUALLY PAY WITH. The frame states a hire's price, and a
        # price the player cannot meet should not read the same as one they can. The engine
        # already refuses an unaffordable hire with INSUFFICIENT_RESOURCE, so this is not the
        # page's licence to decide affordability -- it is what the frame needs to SAY the
        # arithmetic the engine performed.
        "acting_resources": {
            "stone": int(state.player_state(acting).resources.stone),
            "silver": int(state.player_state(acting).resources.silver),
            "wheat": int(state.player_state(acting).resources.wheat),
        },
        # WHICH BUILDINGS BELONG TO A MOMENT RATHER THAN TO THE WHOLE TURN, from the engine's
        # own sets rather than a list typed here. Dormitory and Inquisition act at the start of
        # a turn and their window shuts when the acolytes are picked up; Library acts at the end.
        #
        # THE PAGE CANNOT DERIVE THESE AND MUST NOT GUESS THEM. The engine has no state for "the
        # acolytes are up" -- a turn is atomic -- so the only place that moment exists is the
        # board's own preview, which is exactly why the lists have to travel to it. See
        # ui/board_v2/docs/buildings_brief.md section 12.
        "start_of_turn_buildings": sorted(eng.start_of_turn),
        "end_of_turn_buildings": sorted(eng.end_of_turn),
        # AND THE THIRD MOMENT, WHICH IS THE SOW ITSELF. Kogge and Cloisters shape where
        # acolytes may go while they are being placed, so their window opens with the turn and
        # shuts when the sow does -- the engine says the same thing from the other side, by
        # counting a committed sow's route buildings among the turn's spent abilities.
        #
        # ROUTE_BUILDING_IDS AND NOT PERMITTER_BUILDING_IDS. The permitters include Customs
        # House, Scriptorium and the Bank, which are not about the sow at all; the two that are
        # is exactly what the engine's route set holds.
        "route_buildings": sorted(eng.route),
        # AND WHEN A HIRE IS STILL WORTH MAKING, which is the same kind of fact as the three
        # above and travels for the same reason: the moments it names are the board's -- before
        # the acolytes are up, after the sow and before the action, after the action is confirmed
        # -- and the engine holds no state for any of them. See HIRE_WINDOW_BUILDING_IDS, which
        # says at length why this is a list rather than a projection.
        #
        # IN THE TURN'S OWN ORDER, so a page reading "the last window this building has" takes
        # the last name rather than sorting three strings it would have to know the order of.
        "hire_window_names": list(eng.hire_window_names),
        "hire_windows": {name: sorted(eng.hire_windows[name]) for name in eng.hire_window_names},
        "player_count": len(state.players),
        # AND HOW LONG THIS SEASON HAS LEFT, IN ROUNDS. The board prints it under the controls;
        # see _rounds_to_season_end for why it comes from the ship and not from the round
        # counter. The ship's own position travels with it so a reader can check the arithmetic
        # without loading the scenario.
        "ship_position": int(state.ship_position),
        "rounds_to_season_end": _rounds_to_season_end(state, config, eng),
        "buildings": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # NO DEFAULT, for the reason the sow recorder gives: a default scenario means a recording can
    # be rewritten from a different game than the one it was made from, and nothing says so.
    ap.add_argument("--scenario", required=True, help="scenario name under %s" % SCENARIOS)
    ap.add_argument("--out", default=None, help="where to write (default %s)" % OUT.name)
    args = ap.parse_args()

    eng = _engine()
    scenario = eng.load(SCENARIOS / ("%s.json" % args.scenario))
    record = capture(scenario.state, scenario.config, eng)
    record["scenario"] = args.scenario

    out = pathlib.Path(args.out) if args.out else OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    live = [row for row in record["buildings"] if row["usable"]]
    waiting = [
        row
        for row in record["buildings"]
        if row["live_round"] is not None and row["live_round"] > record["round"]
    ]
    held = [row for row in record["buildings"] if row["owner"] is not None]
    print(
        "%s: %d buildings at round %d -- %d usable by seat %d, %d not yet live, %d held"
        % (
            args.scenario,
            len(record["buildings"]),
            record["round"],
            len(live),
            record["acting_seat"],
            len(waiting),
            len(held),
        )
    )
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
