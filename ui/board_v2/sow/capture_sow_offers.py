#!/usr/bin/env python3
"""Capture what the engine OFFERS during one turn's sow, so a page can draw it without deciding it.

ON THIS SIDE OF THE SEAM ON PURPOSE. It lived under tools/ui_debug until CI caught it:
`test_no_page_of_the_ui_reaches_for_the_engines_state_or_rules` forbids anything there from
importing the engine, and this imports `pilgrim.rules.transition` itself. The rule is right
and the file was on the wrong side of it -- the whole point of a dict crossing the seam is
that only one side knows the engine, and this IS that side: it is the thing that writes the
dict. It sits in tools/ beside capture_legal_actions.py and the rest, and what it writes is
all the drawing side ever sees.

WHY THIS EXISTS. generate_duty_sow.py used to work out for itself which tiles a player
could sow onto. THE RULE IT REPLACED WAS NOT WRONG, AND THE FIRST VERSION OF THIS NOTE SAID IT WAS.
`legal()` answered "a neighbour of where I am, with space", composed from the real board graph,
and measured against the PLAIN sow it agreed everywhere testable -- city offers north and south,
south_east offers south, west offers city and north_west, on both scenarios, and the tiles you
may lift from matched too. The claim that the engine offered nine from the city came from this
recorder unioning across turns that SOW WITH Kogge or Cloisters, which reach further. That
was a fault in the projection, not in the page.

AND THEY ARE NOT HIRED, WHICH THIS FILE SAID FOR A WHILE. The playtest scenarios OWN their
route buildings -- `sow_route_building_source` reads `own_active` and `hired_building_id` is
None on every legal turn of all four of them. So the separation below is not about hiring at
all; it is about recording one reach at a time, because a page cannot ask which building a
sow is using and a union of three reaches is a lie about every one of them.

It was replaced for the reason that survives the correction: it was a second implementation of
the rules living in a page, and it knew nothing about route buildings at all -- so it agreed
with the engine by luck on the cases it could express, and had no way to be right about the
rest.

WHAT IS RECORDED. legal_actions() returns complete turns: a FullTurnAction carries `origin`,
the whole `route`, the `selected_duty` and the `resolution` at once. So "which tiles may I
touch right now" is not a question the engine answers directly -- it is a PROJECTION of the
actions still reachable given what has been decided, and taking that projection needs no
knowledge of the game at all:

    decided so far  ->  keep the actions that match  ->  the distinct next values they offer

That is the whole recorder. It knows the names of four fields and nothing else: not what a duty
is, not what a route means, not which tiles are adjacent. Every set of lit tiles below is
something the engine said.

The tree is small because a turn is small, and smaller still for one reach at a time:
kogge_and_cloisters_2p records 12 nodes from the 55 turns that use no route building, leaving
out 989 that sow with one it owns. It fits in a file.

    python3 ui/board_v2/sow/capture_sow_offers.py --scenario cloisters_loop_2p \
        --route-building cloisters --out ui/board_v2/sow/recordings/duty_sow_offers_cloisters.json

records the same scenario's Cloisters sow instead, which asks a fourth kind of decision: with
the route walked, WHICH TILE WAS STEPPED OVER. The engine carries that on the action as
`sow_route_omitted_location`, so it is projected exactly as the other three are and no rule
about skipping is written here either.

AND A DECISION THAT IS NOT PART OF THE SOW AT ALL.

    python3 ui/board_v2/sow/capture_sow_offers.py --scenario dormitory_2p \
        --start-turn-building dormitory \
        --out ui/board_v2/sow/recordings/duty_sow_offers_dormitory.json

Dormitory returns one acolyte from a Duty action to the City at the START of a turn, before any
of this. IT IS A DIFFERENT SHAPE IN THE ENGINE and that is the whole of the work here. Kogge and
Cloisters are FIELDS ON THE SOW -- `sow_route_building_id`, `sow_route_omitted_location` -- so a
turn that uses them is still one FullTurnAction and `legal_actions` offers it whole. Dormitory is
a `BuildingRelocationStep`: `turn_steps()` offers it, `apply_turn_step()` returns a NEW STATE, and
`legal_actions` on that state offers a DIFFERENT SOW. In dormitory_2p the opening offers 46 whole
turns from three origins; take the return from north_east and it offers 30 from two, because an
acolyte that was standing on a duty is now in the City.

So this recording is two stages: WHICH ACOLYTE COMES HOME, and then the whole sow tree of
whichever board that left. Each branch is walked from its own state and its node ids carry the
answer that produced it, because two branches have the same positions in them and a shared id
would merge two different boards into one walk.

THE REFUSAL IS THE ENGINE'S TOO, AND IS NOT ASSUMED. You may decline and sow as though you had no
Dormitory at all -- which is not a rule written here either: it is that `legal_actions` on the
state with NOTHING committed still offers whole turns. A mandatory step would offer none, and then
there would be no `skip` on the node and the page would have nothing to draw for it. What the step
DID is measured the same way: the seat's acolyte row before and after `apply_turn_step` differs by
one leaving and one arriving, so `from` and `to` are read off the engine's own two boards rather
than from anything here knowing which way a Dormitory moves people. Inquisition and Library are
the same step type with the same field and move people the other way; recording one needs no new
projection, only its name.

WHAT IS NOT RECORDED. Where the sculpts stand as you move them. The engine has no state for
"halfway through sowing" -- it applies a whole turn -- so there is nothing to record and the
page animates that itself from the choices you made. The split is deliberate and is the line
worth holding: WHAT IS LEGAL comes from here, WHAT IT LOOKS LIKE while you decide is the
page's. If a future question needs an intermediate engine state, it needs the engine, not a
better guess.

Run it with the engine importable (Python 3.12+; the ui_debug tools themselves run on 3.10):

    python3 ui/board_v2/sow/capture_sow_offers.py --scenario movement_2p
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
# COUNT THE HOPS. This file has moved twice -- up out of tools/ui_debug on 2026-09-26 for the
# seam, and into ui/board_v2/sow/ for CI, which routes that tree to the lab lane and nothing
# else. Each move changed the depth, and the first time the old depth silently pointed
# sys.path at the repo's PARENT, so `import pilgrim` failed with ModuleNotFoundError rather
# than anything that named the cause.
#
# WHY IT LIVES UNDER ui/board_v2/ AND NOT IN tools/. It is the only thing in that tree that
# imports the engine, which looks wrong until you see what it is for: this writes the file
# that crosses the seam, so it is the one script that HAS to know both sides. Keeping it
# beside the recordings it writes also keeps a recorder change in the fast lane, which is
# what ui/board_v2/ exists for. Nothing here is imported by the board's build -- see the
# generator, which still imports only the standard library and its own three modules, and
# so still builds on the Python a laptop happens to have.
# and the old depth silently pointed sys.path at the repo's PARENT, so `import pilgrim` failed
# with ModuleNotFoundError rather than anything that named the cause.
ROOT = HERE.parents[2]
OUT = HERE / "recordings" / "duty_sow_offers.json"
SCENARIOS = ROOT / "scenarios" / "playtest"

# ONE HOP UP, FOR THE PREAMBLE THE THREE RECORDERS SHARE. ui/board_v2/recorders.py holds the
# engine import, the scenario lookup and the output lookup. The listing this file gave when a
# scenario name missed is the one the shared lookup gives now, for all three.
sys.path.insert(0, str(HERE.parent))

from recorders import engine_on_path, out_path, scenario_path    # noqa: E402

# EVERY DECISION A RECORDING MAY NAME, in the order a turn asks them. It is the recorder's own
# vocabulary and not the engine's field list -- `omit` is `sow_route_omitted_location` and
# `relocation` is a step's `selected_position`, neither of which is spelled that way anywhere in
# the engine. It used to be three names sitting here unused, which is how `omit` came to be
# written into recordings without ever appearing in a list of what a recording may say. Now
# nothing is written that is not in it.
def _tools():
    """The two engine names this command line needs, or a plain word about Python.

    THE TREE ITSELF IS NOT HERE ANY MORE -- it is pilgrim/io/board/sow.py, so a served game can
    be asked the same question without writing a file first. What is left here is the command
    line: which scenario, which reach, where to write it, and what to say about what it found.
    """
    with engine_on_path(ROOT):
        from pilgrim.io.board import CannotProject, capture_sow
        from pilgrim.io.board.sow import reach_name
        from pilgrim.io.scenarios import load_scenario
    return load_scenario, capture_sow, reach_name, CannotProject


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # NO DEFAULT. It was `movement_2p` while the committed recording was made from
    # kogge_and_cloisters_2p, so running this with no arguments silently replaced one deal's
    # offers with another's -- and since both are valid nothing would have complained. Which
    # scenario a recording is of is the most important thing about it; it gets said out loud.
    ap.add_argument("--scenario", required=True,
                    help="a file in scenarios/playtest, without the .json; or a path from the "
                         "repository root to a scenario anywhere in scenarios/")
    # THE SECOND HALF OF "WHICH RECORDING IS THIS". The scenario says which board; this says
    # which reach across it, and a recording of the wrong one is as silently wrong as a
    # recording of the wrong deal.
    ap.add_argument("--route-building", default=None,
                    help="record the sow as it stands using this route building, which the "
                         "scenario must already own (e.g. cloisters); omit for the plain sow")
    # AND THE SECOND HALF OF A REACH THAT HAS ONE. Kogge and Cloisters compose into a reach that
    # is neither of them alone, and the engine answers it as such; without this the filter asks
    # for a secondary of None and those turns are counted among the ones left out.
    ap.add_argument("--secondary-building", default=None,
                    help="record the reach this building makes TOGETHER with --route-building, "
                         "which the scenario must already own as well (e.g. cloisters beside "
                         "kogge); omit for a reach of one building")
    # AND THE DECISION THAT COMES BEFORE THE SOW. A relocation building is committed as a step
    # rather than carried on the sow, so this is not another reach: it is a question asked first,
    # whose answer is a different board to sow across.
    ap.add_argument("--start-turn-building", default=None,
                    help="also record the start-of-turn relocation this building offers, which "
                         "the scenario must already own (e.g. dormitory); omit to record the "
                         "sow alone")
    # AND THE DECISION THAT COMES AFTER IT, which is not the same question as the one before.
    # A start-of-turn step changes which sows are legal, so it is asked first and the sow follows
    # it; an end-of-turn step is asked of the board a finished turn leaves behind, so it hangs
    # off the far end of every sow and depends on what was taken there.
    ap.add_argument("--end-turn-building", default=None,
                    help="also record the end-of-turn relocation this building offers, which "
                         "the scenario must already own (e.g. library); omit to record the "
                         "sow alone")
    ap.add_argument("--out", default=None,
                    help="where to write; relative to %s (default %s)"
                         % (OUT.parent.name, OUT.name))
    args = ap.parse_args()

    # A SECOND BUILDING WITH NO FIRST IS NOT A REACH. The filter would ask for a primary of None
    # beside a named secondary, which no action carries, and the refusal further down would blame
    # the scenario for it.
    if args.secondary_building and not args.route_building:
        raise SystemExit("--secondary-building names the SECOND half of a reach; give "
                         "--route-building as well (e.g. --route-building kogge "
                         "--secondary-building cloisters)")
    if args.secondary_building and args.secondary_building == args.route_building:
        raise SystemExit("--route-building and --secondary-building are both %r, and a reach of "
                         "two buildings is two different ones" % args.route_building)

    load, project, reach_name, CannotProject = _tools()
    # A NAME UNDER scenarios/playtest, OR A PATH TO ANYWHERE -- see recorders.scenario_path.
    # This used to take the name alone, so a sow across a three- or four-seat board could not be
    # recorded at all without first copying the scenario into playtest.
    path = scenario_path(args.scenario, default_dir=SCENARIOS, root=ROOT)
    loaded = load(str(path))
    # A REFUSAL IS STILL AN EXIT HERE; see the same note in the buildings recorder.
    try:
        rec = project(loaded.state, loaded.config,
                      route_building=args.route_building,
                      secondary_building=args.secondary_building,
                      start_turn_building=args.start_turn_building,
                      end_turn_building=args.end_turn_building)
    except CannotProject as no:
        raise SystemExit(str(no)) from no
    rec["scenario"] = path.stem

    out = out_path(args.out, default=OUT)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")

    by = {}
    for n in rec["nodes"].values():
        by[n["decision"]] = by.get(n["decision"], 0) + 1
    root = rec["nodes"][rec["root"]]
    print("recorded %s -> %s" % (rec["scenario"], out))
    print("  seat %d  ·  %d nodes  ·  %s"
          % (rec["seat"], len(rec["nodes"]),
             ", ".join("%d asking %s" % (v, k) for k, v in sorted(by.items()))))
    if root["decision"] == "relocation":
        print("  %s may bring one home from: %s%s"
              % (root["building"], [rec["positions"][i] for i in root["lit"]],
                 ", or decline" if "skip" in root else " (and may not decline)"))
    else:
        print("  origins offered: %s" % [rec["positions"][i] for i in root["lit"]])
    # WHAT 'LEFT OUT' COVERS, said in full, because it is now two things. A turn can be left out
    # for sowing with a building this recording is not about, for hiring one mid-turn, or -- when
    # an end-of-turn building is being recorded -- for giving that very building away as alms.
    print("  %s: %d turns recorded, %d left out (a different reach, a hire%s)"
          % (reach_name(rec["route_building"], rec["route_secondary_building"])
             if rec["route_building"] else "plain sow", rec["turns_recorded"],
             rec["turns_left_out"],
             ", or donating the %s" % rec["end_turn_building"]
             if rec["end_turn_building"] else ""))
    if rec["end_turn_building"]:
        asked = [(n, v) for n, v in
                 ((nid, leaf.get("end_turn") or {}) for nid, leaf in rec["nodes"].items()
                  if leaf["decision"] == "selected_duty")]
        tiles = sum(len(v) for _n, v in asked)
        both = sum(1 for _n, v in asked for kinds in v.values() if len(kinds) == 2)
        only = sum(1 for _n, v in asked for kinds in v.values() if len(kinds) == 1)
        ends = [n for n in rec["nodes"].values()
                if n["decision"] == "relocation" and n.get("when") == "end_turn"]
        undrawn = sorted({u for n in ends for u in n.get("undrawable") or ()})
        print("  %s asks after %d of %d chosen tiles: %d after either, %d after one only"
              % (rec["end_turn_building"], tiles,
                 sum(len(leaf["lit"]) for leaf in rec["nodes"].values()
                     if leaf["decision"] == "selected_duty"),
                 both, only))
        if ends:
            print("    it may send one to %s%s"
                  % ([rec["positions"][i] for i in ends[0]["lit"]],
                     ", and to %s, which is recorded and not drawn" % undrawn if undrawn else ""))
    if rec["steps_left_out"]:
        print("  %d committed step(s) left out: this recording covers %s and nothing else"
              % (rec["steps_left_out"], rec["start_turn_building"] or "no start-of-turn step"))


if __name__ == "__main__":
    main()
