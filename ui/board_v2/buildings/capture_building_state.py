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


def _tools():
    """The two engine names this command line needs, or a plain word about Python.

    NOT CALLED _engine() ANY MORE, AND THE RENAME IS THE POINT. It used to return the facade the
    projection was handed; it returns a loader and a projection now, and a test that reached for
    the old name got a tuple and an AttributeError three files away. A different shape deserves a
    different name.

    THE PROJECTION ITSELF IS NOT HERE ANY MORE. It is pilgrim/io/board/buildings.py, so a
    served game can ask for the same payload without writing a file first. What is left
    here is the command line: which scenario, where to write it, and what to say about
    what it found.
    """
    with engine_on_path(ROOT):
        from pilgrim.io.board import CannotProject, capture_buildings
        from pilgrim.io.scenarios import load_scenario
    return load_scenario, capture_buildings, CannotProject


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

    load, project, CannotProject = _tools()
    # A NAME UNDER scenarios/playtest, OR A PATH TO ANYWHERE -- see recorders.scenario_path.
    # This used to take the name alone, which meant it could not be pointed at a three- or
    # four-seat position at all, because every scenario under playtest has two seats.
    path = scenario_path(args.scenario, default_dir=SCENARIOS, root=ROOT)
    scenario = load(str(path))
    # A REFUSAL IS STILL AN EXIT HERE. The projection raises CannotProject so a
    # server can answer it; at a command line, saying why and stopping is right.
    try:
        record = project(scenario.state, scenario.config)
    except CannotProject as no:
        raise SystemExit(str(no)) from no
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
