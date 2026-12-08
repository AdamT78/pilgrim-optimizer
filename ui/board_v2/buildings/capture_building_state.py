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

# ONE HOP UP, FOR THE PREAMBLE THE THREE RECORDERS SHARE. ui/board_v2/recorders.py holds the
# engine import, the scenario lookup and the output lookup, because three copies of those had
# already drifted into disagreeing about what --scenario and --out mean. Not on sys.path yet,
# so this cannot be a plain top-of-file import.
sys.path.insert(0, str(HERE.parent))

from recorders import engine_on_path, out_path, scenario_path    # noqa: E402


class Engine:
    """The handful of engine names this recorder uses, so one import feeds every call."""

    __slots__ = ("load", "source", "start_of_turn", "end_of_turn", "route",
                 "hire_window_names", "hire_windows", "season_site_index")

    def __init__(self, **named):
        for key, value in named.items():
            setattr(self, key, value)


def _engine() -> Engine:
    """Import the engine, or say plainly why it could not be."""
    with engine_on_path(ROOT):
        from pilgrim.io.scenarios import load_scenario
        from pilgrim.rules.buildings import (
            END_OF_TURN_BUILDING_IDS,
            HIRE_WINDOW_BUILDING_IDS,
            HIRE_WINDOW_NAMES,
            ROUTE_BUILDING_IDS,
            START_OF_TURN_BUILDING_IDS,
            building_ability_in_turn,
        )
        # WHICH ROUND ENDS A SEASON, ASKED OF THE ENGINE RATHER THAN WORKED OUT HERE. See
        # _rounds_to_season_end for why this and not config.rounds_per_season, and not the
        # ship's configured sites either. Private in the engine because the transition asks it
        # of itself; borrowed rather than copied because the comparison has exactly one home,
        # and a copy here is how the other two season rules came to disagree with this one.
        from pilgrim.rules.transition import _pilgrimage_site_index_for_round_number
    return Engine(
        load=load_scenario,
        source=building_ability_in_turn,
        start_of_turn=frozenset(START_OF_TURN_BUILDING_IDS),
        end_of_turn=frozenset(END_OF_TURN_BUILDING_IDS),
        route=frozenset(ROUTE_BUILDING_IDS),
        hire_window_names=tuple(HIRE_WINDOW_NAMES),
        hire_windows={name: frozenset(ids) for name, ids in HIRE_WINDOW_BUILDING_IDS.items()},
        season_site_index=_pilgrimage_site_index_for_round_number,
    )


def _rounds_to_season_end(state, eng: Engine) -> int | None:
    """How many more rounds before the season ends, asked of the rounds drawn at setup.

    THREE THINGS IN THIS ENGINE CLAIM TO END A SEASON AND ONLY THE THIRD DOES. configs/timing.json
    carries `rounds_per_season: 3`, and pilgrim/rules/timing.py says in its own docstring what that
    is worth -- "Legacy round-cadence season check (ship-triggered seasons are authoritative)".
    configs/ship.json puts pilgrimage sites at 4, 8, 13, 17, 21 and 0 along a 26-step path, and
    transition.py names the end that follows from them "Legacy full-loop game end". What actually
    ends a season is transition.py's step 4: four rounds are drawn at setup into
    state.pilgrimage_rounds, and when timing.round_number reaches one of them the season-end block
    resolves and the fourth one ends the game. Four drawn rounds, four seasons, four spaces on the
    alms table.

    SO THE SHIP'S CONFIGURED SITES ARE A WRONG ANSWER THAT LOOKS LIKE THE RIGHT ONE, and looked
    like it here for as long as this recorder walked them. On conversions_2p the draw is 1, 5, 13,
    21 and the two agree up to round 5 -- at round 2, which is the round this recording is taken
    at, both say three -- and disagree at every round from 6 onward: at round 9 the ship says the
    season ends now while the draw has four rounds to run, and past round 21 the ship goes on
    counting a game the draw has already ended.

    ASKED, NOT RESTATED. The engine answers "does this round end a season", so the walk puts that
    question to each round in turn instead of comparing numbers here. The comparison has one home
    and this is not it.

    NONE MEANS NO SEASON IS COMING -- nothing was drawn, or the last drawn round is behind us and
    the game is over -- and the board says nothing rather than counting down to a date that will
    never arrive. ZERO MEANS THIS ROUND, which is what a board wants to say.
    """
    drawn = tuple(int(number) for number in state.pilgrimage_rounds)
    if not drawn:
        return None
    now = int(state.timing.round_number)
    # THE CAP ONLY BOUNDS THE WALK AND DOES NOT DECIDE ANYTHING. Past the last drawn round
    # there is no round left to find, so the loop would fall out to None at any length; what the
    # cap rules out is an unbounded walk looking for a fifth season that _is_final_season_site
    # has already made impossible. Widening it changes no answer, which is worth knowing before
    # anyone widens it in the belief that it does.
    for step in range(0, max(drawn) - now + 1):
        if eng.season_site_index(state, now + step) is not None:
            return step
    return None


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
        # see _rounds_to_season_end for why it is the rounds drawn at setup and neither the round
        # cadence nor the ship's configured sites. Null when nothing was drawn or the last drawn
        # round is past, and the board then says nothing.
        #
        # THE DRAW TRAVELS WITH THE ANSWER so a reader can check the arithmetic without loading
        # the scenario -- which is how the ship's answer went unchallenged, since the number it
        # produced was right at this recording's round and wrong four rounds later.
        "ship_position": int(state.ship_position),
        "pilgrimage_rounds": [int(number) for number in state.pilgrimage_rounds],
        # AND WHETHER THIS ROUND IS ITSELF A SEASON END, numbered 1 to 4 as the engine numbers
        # them, which is the season the alms table is about to settle. Null on every other round.
        "season_site_index": (
            None if (index := eng.season_site_index(state, int(state.timing.round_number))) is None
            else int(index)
        ),
        "rounds_to_season_end": _rounds_to_season_end(state, eng),
        "buildings": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # NO DEFAULT, for the reason the sow recorder gives: a default scenario means a recording can
    # be rewritten from a different game than the one it was made from, and nothing says so.
    ap.add_argument("--scenario", required=True,
                    help="a scenario name under %s, or a path from the repository root to one "
                         "anywhere in scenarios/" % SCENARIOS)
    ap.add_argument("--out", default=None,
                    help="where to write; relative to %s (default %s)"
                         % (OUT.parent.name, OUT.name))
    args = ap.parse_args()

    eng = _engine()
    # A NAME UNDER scenarios/playtest, OR A PATH TO ANYWHERE -- see recorders.scenario_path.
    # This used to take the name alone, which meant it could not be pointed at a three- or
    # four-seat position at all, because every scenario under playtest has two seats.
    path = scenario_path(args.scenario, default_dir=SCENARIOS, root=ROOT)
    scenario = eng.load(str(path))
    record = capture(scenario.state, scenario.config, eng)
    record["scenario"] = path.stem

    out = out_path(args.out, default=OUT)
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
            record["scenario"],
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
