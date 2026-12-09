#!/usr/bin/env python3
"""Capture what the engine KNOWS about each seat, so the three tables can draw it without deciding.

WHAT CROSSES THIS SEAM. The column beside the board carries three tables -- the alms table, the
seat table, and the acting seat's own player board -- and every number on all three already
exists in the engine. The risk here is not a missing field. It is a field this recorder answers
for ITSELF, in slightly different words from the engine, after which two places disagree about
the same game and the page is the one people believe.

WHAT DELIBERATELY DOES NOT CROSS IT, BECAUSE A FACT GETS EXACTLY ONE HOME:

  * THE NINE MANCALA POSITIONS. They are the duty wheel's: eight duties and the City, each
    drawing four seat columns from the wheel's own capture. A copy here would be a second place
    that can disagree about where a player's acolytes are standing, and the wheel is the one
    the player is looking at.
  * FOUR OF THE FIVE COMMITTED POOLS -- roads, shrines, market ports, pilgrimage sites. Those
    are the map's, and the map draws them where they were committed.
  * COMMITTED.ALMS_TABLE IS THE EXCEPTION AND BELONGS HERE, because the alms table is one of
    these three tables and that count is what is standing on it. Which also answers a question
    the drawing kept asking: the four spaces are SHARED -- one per season, four seasons -- and
    the engine stores per player how many of them that player holds. The spaces are not four
    each, and the four counts cannot sum above the number of seasons.
  * VICTORY_POINTS. PlayerState carries the field and no rule anywhere increments it. The seat
    table's Points column comes from score_breakdown, which is the arithmetic that exists, and
    carries the engine's own list of what is not in it yet.

AND THE CEILINGS ARE ASKED FOR RATHER THAN TYPED, which is the other half of why this is a
script with the engine rather than a constant block on the page. Three of the numbers the tables
draw a box around are rules and one is not:

  * two acolytes to a special-activity space (MAX_SPECIAL_ACTIVITY_ACOLYTES),
  * six building-and-favour slots (configs/buildings.json; a DONATED building keeps its slot),
  * twelve piety and six positions on the alms track (configs/piety.json, configs/alms.json),
  * AND NO CEILING AT ALL ON THE ABBEY. Workforce only refuses a negative count. So the abbey
    box cannot be drawn to a fixed five; it needs the overflow the duty wheel already uses, and
    this file publishes `null` for it so the page is told that rather than left to assume.

WHICH RESOURCES ARE CAPPED IS MEASURED, NOT LISTED. round_end.py caps stone and wheat at 6 and
leaves silver alone, but it does so in a function with no set to read, so this recorder hands
that function a purse over the cap in every resource and publishes whichever ones come back
changed. A later cap on silver would then travel on its own.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
# Three hops to the repo root: ui/board_v2/players -> ui/board_v2 -> ui -> root. The buildings
# recorder's note about this is not decoration; a wrong depth puts sys.path at the repo's PARENT
# and fails with ModuleNotFoundError rather than anything that names the cause.
ROOT = HERE.parents[2]
OUT = HERE / "recordings" / "player_state.json"
SCENARIOS = ROOT / "scenarios" / "playtest"

# ONE HOP UP, FOR THE PREAMBLE THE THREE RECORDERS SHARE. The scenario and output lookups that
# used to live in this file's main() are in ui/board_v2/recorders.py now, because the other two
# recorders did not have them and could not be pointed at a three- or four-seat scenario.
sys.path.insert(0, str(HERE.parent))

from recorders import engine_on_path, out_path, scenario_path    # noqa: E402


def _tools():
    """The two engine names this command line needs, or a plain word about Python.

    NOT CALLED _engine() ANY MORE, AND THE RENAME IS THE POINT. It used to return the facade the
    projection was handed; it returns a loader and a projection now, and a test that reached for
    the old name got a tuple and an AttributeError three files away. A different shape deserves a
    different name.

    THE PROJECTION ITSELF IS NOT HERE ANY MORE -- see pilgrim/io/board/seats.py. What is
    left here is the command line.
    """
    with engine_on_path(ROOT):
        from pilgrim.io.board import CannotProject, capture_seats
        from pilgrim.io.scenarios import load_scenario
    return load_scenario, capture_seats, CannotProject


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scenario", required=True,
                    help="a scenario name under %s, or a path from the repository root to one "
                         "anywhere in scenarios/" % SCENARIOS)
    ap.add_argument("--out", default=None,
                    help="where to write; relative to %s (default %s)"
                         % (OUT.parent.name, OUT.name))
    args = ap.parse_args()

    load, project, CannotProject = _tools()
    # A NAME UNDER scenarios/playtest, OR A PATH TO ANYWHERE -- see recorders.scenario_path.
    # The playtest folder is where the board's own recordings come from and a bare name still
    # means that, but every scenario in it has two seats and the three tables have to be seen
    # at three and four.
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
    print("%s: %d seats at round %d -- acting seat %d, first player %s"
          % (record["scenario"], len(record["seats"]), record["round"],
             record["acting_seat"],
             "none" if record["first_player_seat"] is None else record["first_player_seat"]))
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
