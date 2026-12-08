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
DECISIONS = ("relocation", "origin", "route", "omit", "selected_duty")


class Engine:
    """The handful of engine names this recorder uses, so one import feeds every call."""

    __slots__ = ("load", "view", "FullTurnAction", "RelocationStep", "EndTurnAction",
                 "legal_actions", "turn_steps", "apply_turn_step", "apply_action",
                 "cloisters_candidates", "kogge_cloisters_candidates", "valid_omissions",
                 "after_omission")

    def __init__(self, **named):
        for key, value in named.items():
            setattr(self, key, value)


def _engine():
    """Import the engine, or say plainly why it could not be."""
    with engine_on_path(ROOT):
        from pilgrim.io.scenarios import load_scenario
        from pilgrim.io.view import view_payload
        from pilgrim.model.actions import (
            BuildingRelocationStep,
            EndTurnAction,
            FullTurnAction,
        )
        from pilgrim.rules.sow_routes import (
            cloisters_actual_placements_after_omission,
            cloisters_candidate_placements,
            kogge_cloisters_candidate_placements,
            valid_cloisters_omissions,
        )
        from pilgrim.rules.transition import (
            apply_action,
            apply_turn_step,
            legal_actions,
            turn_steps,
        )
    return Engine(load=load_scenario, view=view_payload, FullTurnAction=FullTurnAction,
                  RelocationStep=BuildingRelocationStep, legal_actions=legal_actions,
                  turn_steps=turn_steps, apply_turn_step=apply_turn_step,
                  apply_action=apply_action, EndTurnAction=EndTurnAction,
                  cloisters_candidates=cloisters_candidate_placements,
                  kogge_cloisters_candidates=kogge_cloisters_candidate_placements,
                  valid_omissions=valid_cloisters_omissions,
                  after_omission=cloisters_actual_placements_after_omission)


def _moved(before, after):
    """The one acolyte a committed step moved, as the two boards disagree about it.

    NOT A RULE ABOUT THE BUILDING. Dormitory brings somebody home from a duty and Inquisition
    sends somebody out to one; this reads which way it went off the engine's own vectors, so the
    next relocation building needs a name here and nothing else. A step that moved more than one
    acolyte, or none, is not something this recorder knows how to say, so it stops.
    """
    gone = [i for i, (was, now) in enumerate(zip(before, after)) if now == was - 1]
    came = [i for i, (was, now) in enumerate(zip(before, after)) if now == was + 1]
    if len(gone) != 1 or len(came) != 1 or sum(before) != sum(after):
        raise SystemExit(
            "a committed step moved %s and %s rather than one acolyte from one place to another "
            "(%s -> %s); this recorder can only say 'that one, to there'"
            % (gone or "nobody", came or "nobody", before, after))
    return gone[0], came[0]


def _moved_out(before, after):
    """Where the one acolyte came from, when it went somewhere the board's nine do not include.

    THE ABBEY IS NOT A POSITION. Library may send somebody there instead of to a Duty tile, and
    the mancala vector shows that as one fewer on the board with nobody arriving -- which `_moved`
    is right to refuse, because "that one, to there" is not what happened. This says the half
    that IS on the board and leaves the destination to the caller, which checks the pool it
    landed in. Measured either way; what differs is which two numbers carry the answer.
    """
    gone = [i for i, (was, now) in enumerate(zip(before, after)) if now == was - 1]
    came = [i for i, (was, now) in enumerate(zip(before, after)) if now == was + 1]
    if len(gone) != 1 or came or sum(after) != sum(before) - 1:
        raise SystemExit(
            "a committed step was meant to take one acolyte off the board and instead moved %s "
            "out and %s in (%s -> %s)" % (gone or "nobody", came or "nobody", before, after))
    return gone[0]


def reach_name(route_building, secondary_building):
    """What to call the reach being recorded, in the one form every message here uses.

    A REACH CAN BE TWO BUILDINGS. Kogge and Cloisters compose -- Kogge reverses the City spokes
    and Cloisters lets one tile be stepped over -- and the engine answers that as a third reach,
    distinct from either alone: from Construct in kogge_and_cloisters_2p the plain sow reaches
    `south`, Cloisters also reaches `south_west`, and the two together reach `city`. The comment
    on the filter below has said so since the filter was written; what it could not do was record
    it, because the filter demanded a secondary of None.
    """
    if route_building is None:
        return "no route building"
    if secondary_building is None:
        return route_building
    return "%s + %s" % (route_building, secondary_building)


def offers(state, config, eng, seat=None, route_building=None, start_turn_building=None,
           end_turn_building=None, secondary_building=None):
    """The offer tree for the active player's turn, as nodes a page can walk.

    A node id is the decisions taken to reach it: "" is before anything is chosen, "4" after
    picking up at position 4, "4/5" after the first acolyte lands on 5. The page holds an id and
    nothing else; it never works out what is legal, it reads `lit`.
    """
    nodes: dict[str, dict] = {}
    kept = left_out = 0

    # ---- THE QUESTION AFTER THE TURN -------------------------------------------------------
    # LIBRARY IS DORMITORY'S MIRROR, and the engine says so in one line: turn_steps offers a
    # start-of-turn relocation while `resolution_committed` is false and an end-of-turn one once
    # it is true. So this question cannot be asked of the opening state at all -- measured on
    # library_2p, the opening offers NO steps whatever. It is asked of the state a WHOLE TURN
    # leaves behind, which is the only reason this recorder applies a turn anywhere.
    #
    # AND WHAT YOU TOOK DECIDES WHETHER IT IS ASKED AT ALL. Taking a Duty action sends the acting
    # acolyte home, so the City is never empty afterwards and somebody can always be sent out;
    # taking the Tithe leaves it standing, so a sow that lifted the City leaves nobody to send
    # and the engine offers nothing. Measured on library_2p: 6 of 11 leaves disagree between the
    # two. Collapsing them would either offer a move with nobody to move or hide one the engine
    # allows, and the board already asks action-or-Tithe, so recording the split asks the player
    # for nothing new.
    def took_tithe(action):
        return str(action.resolution).rsplit(".", 1)[-1] == "TITHE"

    def end_turn_node(st, here, live, duty, kind):
        """The node for one (tile, what-was-taken) pair, or None when nothing is offered.

        EVERY TURN IN THE PAIR IS ASKED, not the first one. Several turns can share a tile and a
        kind while differing in ways the page cannot see -- which resource a Taxation took, which
        acolytes an Allocation moved -- so if they disagreed about the step, what got recorded
        would depend on enumeration order. A disagreement stops the recorder instead.
        """
        matching = [a for a in live
                    if a.selected_duty == duty and took_tithe(a) == (kind == "tithe")]
        if not matching:
            return None
        answers, witness = set(), None
        for action in matching:
            after = eng.apply_action(st, action, config).state
            mine = tuple(s for s in eng.turn_steps(after, config)
                         if isinstance(s, eng.RelocationStep)
                         and s.building_id == end_turn_building
                         and s.hire_payment is None)
            answers.add(tuple(sorted(str(s.selected_position) for s in mine)))
            if mine and witness is None:
                witness = (after, mine)
        if len(answers) > 1:
            raise SystemExit(
                "after %s on %s, taking a %s, the engine offers %s depending on which turn it "
                "was -- this recorder says one thing per tile and kind, and cannot say 'it "
                "depends'"
                % (here or "nothing", config.board.positions[duty], kind, sorted(answers)))
        if witness is None:
            return None
        after, mine = witness
        nid = "%s>%d%s" % (here, duty, kind[0])
        if nid in nodes:
            return nid

        # WHO MOVES IS READ OFF TWO BOARDS, the same way the start-of-turn step reads it: apply
        # the step and see what the vectors disagree about. The direction is not written down
        # here, which is why Dormitory coming home and Library going out need no rule each.
        seat_now = after.active_player
        before = after.player_vector(seat_now)
        before_abbey = after.player_state(seat_now).workforce.abbey
        lit, moves, undrawn = [], {}, []
        for step in mine:
            landed = eng.apply_turn_step(after, config, step)
            vector = landed.player_vector(seat_now)
            if isinstance(step.selected_position, int):
                frm, to = _moved(before, vector)
                lit.append(step.selected_position)
                moves[str(step.selected_position)] = {"from": frm, "to": to}
                continue
            # A TARGET THAT IS NOT A PLACE ON THIS BOARD. Library may send somebody to the Abbey,
            # which is a pool on the player board and not one of the nine -- so it is RECORDED,
            # because what the engine offers is a fact about the engine, and it is not in `lit`,
            # because `lit` is what a page may light and there is nothing to light. The same
            # split `selected_duty` has had since the sow page refused to draw it.
            frm = _moved_out(before, vector)
            gained = landed.player_state(seat_now).workforce.abbey - before_abbey
            if gained != 1:
                raise SystemExit(
                    "%s to %r took one acolyte off the board and put %d into the abbey, so this "
                    "recorder cannot say where it went"
                    % (end_turn_building, step.selected_position, gained))
            moves[str(step.selected_position)] = {"from": frm, "to": step.selected_position}
            undrawn.append(str(step.selected_position))

        node = {"decision": "relocation", "building": end_turn_building,
                "when": "end_turn", "took": kind,
                # AND THE BOARD THE QUESTION IS ASKED OF, which is NOT the board the page is
                # showing. This is the whole difference between the two ends of a turn.
                #
                # A start-of-turn return is asked before anything has happened, so the page's
                # position and the engine's are the same position. By the end of a turn the engine
                # has resolved it -- and resolving sends the acting acolyte home to the City,
                # which is exactly why Library is worth having and exactly what the page does not
                # model: it draws the board after the SOW and knows nothing about what taking an
                # action did. Measured on this scenario, the City is empty after the sow and holds
                # somebody after the action, so a page asking the question against its own picture
                # would have found nobody to send out.
                #
                # SO THE SEAT'S ROW IS RECORDED AS THE ENGINE LEFT IT, and the page sets its
                # figures to match before asking -- the same thing startRecordedSow already does
                # with the opening row, not a new mechanism. No rule about what a resolution does
                # is written anywhere: this is one measurement of one board.
                "after": list(before),
                "lit": sorted(lit), "moves": moves, "next": {}}
        # AND WHETHER IT MAY BE REFUSED, WHICH IS THE ENGINE'S ANSWER AND NOT AN ASSUMPTION --
        # the same claim the start-of-turn `skip` makes, read the same way. Measured here:
        # legal_actions on the resolved state returns exactly one thing, an EndTurnAction, so
        # ending the turn without moving anybody is a move the engine offers. A step it made
        # mandatory would arrive with nothing to end the turn and this key would be absent.
        #
        # NOT `skip`, WHICH NAMES A NODE. Declining a start-of-turn return leads somewhere -- the
        # sow of the board you did not change -- and declining this leads nowhere, because the
        # turn is what ends. One key per shape of answer rather than one key meaning two things.
        if any(isinstance(a, eng.EndTurnAction) for a in eng.legal_actions(after, config)):
            node["decline"] = "ends_the_turn"
        if undrawn:
            # NAMED, so a page can tell "a target I am choosing not to draw" from "a target that
            # was never offered". Without this the two are the same absence.
            node["undrawable"] = sorted(undrawn)
        nodes[nid] = node
        return nid

    def sown_paths(action):
        """Every candidate path whose placements this action could have walked.

        A CLOISTERS SOW IS SOWN ONE TILE FURTHER THAN IT KEEPS. The engine builds a candidate
        route of N+1 placements and drops one of them, so the tiles the player touches are the
        candidate and the tiles that end up occupied are the candidate less the dropped one.
        The action carries the route it KEPT, under `route`, and the location it dropped, under
        `sow_route_omitted_location` -- and nothing in between, because the engine has no reason
        to remember the order it asked in.

        SO THE CANDIDATE IS RECOVERED BY ASKING THE ENGINE THE SAME QUESTION AGAIN, over its own
        enumeration, rather than by this file re-deriving a path. For each candidate the engine
        would offer from this origin, and each omission it calls valid there, the pair that leaves
        exactly this action's route IS a path that could have produced it.

        AND THERE MAY BE SEVERAL, which is not a problem to resolve but a fact to record: two
        candidate paths can drop to the same kept route, and a player walking either one has
        sown the same turn. Every one of them is returned, so every one of them leads to the
        action in the tree.

        A PLAIN SOW HAS NO CANDIDATE AND IS ITS OWN PATH. `route` is what was walked, which is
        what every recording before Cloisters meant by a route.
        """
        if action.sow_route_omitted_location is None:
            return (action.route,)
        uses = {action.sow_route_building_id, action.sow_route_secondary_building_id}
        # ONE GENERATOR PER REACH, because the Kogge changes which tiles are adjacent and so
        # changes which candidates exist at all. Asked by what the sow USES, which is the same
        # test the recording is filtered by -- a Cloisters sow on a board that holds a Kogge is
        # still a Cloisters sow, and gets the plain graph.
        candidates = (eng.kogge_cloisters_candidates if "kogge" in uses
                      else eng.cloisters_candidates)
        want = action.sow_route_omitted_location
        found = []
        for candidate in candidates(origin=action.origin, picked_up=len(action.route),
                                    board=config.board):
            for index, location in eng.valid_omissions(origin=action.origin,
                                                       candidate_placements=candidate,
                                                       board=config.board):
                if location != want:
                    continue
                if eng.after_omission(candidate, omitted_index=index) != action.route:
                    continue
                if candidate not in found:
                    found.append(candidate)
        if not found:
            # AND SILENCE HERE WOULD BE THE WORST OUTCOME. A sow whose candidate cannot be
            # recovered would record as a plain one, which draws a legal turn as though the
            # building were not in play -- so it stops the recorder instead.
            raise SystemExit(
                "no candidate route the engine offers from %d drops %d and leaves %r, so the "
                "path the player would have walked cannot be recovered -- the recorder will not "
                "write this sow as though it were a plain one"
                % (action.origin, want, action.route))
        return tuple(sorted(found))

    def sow_tree(st, stage):
        """Record the whole sow of one state under `stage`, and say how much of it that was.

        `stage` is what has already been answered before the sow begins -- nothing, or which
        acolyte came home -- and it is carried in every node id below it. WITHOUT IT the two
        branches of a Dormitory recording would write the same ids over each other: "0/3" means
        "lifted in the City, first one lands on east" on both boards, and they are different
        boards. The page never parses it; it holds the id the node gave it.
        """
        nonlocal kept, left_out
        every = [a for a in eng.legal_actions(st, config) if isinstance(a, eng.FullTurnAction)]

        # ONE REACH AT A TIME, which is what `route_building` picks.
        #
        # legal_actions returns WHOLE TURNS, and a whole turn may sow with Kogge or Cloisters,
        # which extend how far the acolytes travel. Projecting the next position without
        # separating those unions three different offers into one lit set: from Construct in
        # kogge_and_cloisters_2p the plain sow reaches `south`, cloisters also reaches
        # `south_west`, and kogge+cloisters reaches `city` -- and the page lit all three as
        # though they were equally free, two tiles further than the acolytes can actually walk.
        #
        # WHICH BUILDING A SOW USES IS NOT A QUESTION ABOUT A TILE, and the page has no way to
        # ask it. So one recording covers one reach and says which; how many turns that leaves
        # out is counted and written down rather than quietly dropped, or in a year the file
        # reads as though the engine only ever offered one step.
        #
        # AND NOTHING IS HIRED IN ANY OF IT. The scenarios own their route buildings, so the
        # filter is on what the sow USES. Turns that hire a building mid-turn are excluded as
        # well, for the same reason the building choice is: the page cannot ask.
        # AND NOT A TURN THAT GIVES THE BUILDING AWAY. give_alms may donate a building as its
        # resolution, and donating the one this recording is about ends with the player not
        # holding it -- so the engine offers no step and the question the recording exists to ask
        # cannot be asked. Excluded and COUNTED, exactly like a hire: both are turns the page has
        # no way to ask about, and a recording that dropped them in silence would read as the
        # engine refusing a move it in fact allows.
        # AND A REACH MAY BE TWO BUILDINGS, which is what `secondary_building` picks. It is
        # `None` for every reach that is one building or none, so the three recordings that
        # predate this ask exactly what they asked before: a secondary of None.
        actions = [a for a in every
                   if a.sow_route_building_id == route_building
                   and a.sow_route_secondary_building_id == secondary_building
                   and a.hired_building_id is None
                   and (end_turn_building is None
                        or a.donate_building_id != end_turn_building)]
        kept += len(actions)
        left_out += len(every) - len(actions)
        if not actions:
            return 0

        # AN OMISSION IS PART OF THE ID, AFTER A BAR. A node is the decisions taken to reach it,
        # and under Cloisters one of those is which tile was stepped over -- which is not a step
        # along the route and must not read as one.
        def node_id(origin, prefix, omitted=None):
            if origin is None:
                return stage
            base = stage + "/".join(str(v) for v in (origin,) + prefix)
            return base if omitted is None else "%s|%d" % (base, omitted)

        def walk(origin, prefix, omitted=None):
            here = node_id(origin, prefix, omitted)
            if here in nodes:
                return
            if origin is None:
                # NOTHING DECIDED. The tiles on offer are the distinct origins -- which happens
                # to be every tile the player has an acolyte on, but that is the engine's
                # conclusion and not a rule written here.
                lit = sorted({a.origin for a in actions})
                nodes[here] = {"decision": "origin", "lit": lit,
                               "next": {str(v): node_id(v, ()) for v in lit}}
                for v in lit:
                    walk(v, ())
                return
            # THE PREFIX IS THE PATH WALKED, NOT THE PLACEMENTS KEPT. Under Cloisters those
            # differ by one tile, and walking the kept route was what let the board offer a jump
            # no plain sow could make: from `west` it lit `north`, two tiles away, and only named
            # the tile it had hopped once the sow was over. Walking the candidate instead asks in
            # the order the turn happens -- sow, then step one further, then take one back.
            reaching = [(a, path) for a in actions if a.origin == origin
                        for path in sown_paths(a)
                        if path[: len(prefix)] == prefix
                        and (omitted is None or a.sow_route_omitted_location == omitted)]
            ahead = sorted({path[len(prefix)] for _, path in reaching
                            if len(path) > len(prefix)})
            # AND WHAT IS LIVE HERE IS WHAT STOPS HERE. An action still walking is a question
            # further down and not an answer at this node.
            live = [a for a, path in reaching if len(path) == len(prefix)]
            if ahead:
                nodes[here] = {"decision": "route", "lit": ahead,
                               "next": {str(v): node_id(origin, prefix + (v,), omitted)
                                        for v in ahead}}
                for v in ahead:
                    walk(origin, prefix + (v,), omitted)
                return
            # THE PATH IS WALKED AND ONE ACOLYTE HAS TO COME BACK. The candidate is N+1
            # placements and the turn keeps N of them, so with the whole path walked the question
            # left is which of the tiles standing under an acolyte gives one up. The engine
            # carries that tile on the action, so the distinct values the matching turns name ARE
            # the offer -- the same projection as the other three, and no rule written here.
            #
            # AND IT IS ALWAYS A TILE THAT RECEIVED SOMEBODY, which is the whole of what changed
            # when this moved off the kept route and onto the candidate. It used to be the tile
            # the sow HOPPED -- a tile nobody stood on, named after the fact -- and the question
            # read as bookkeeping about a route already settled. Now the acolyte is on the board
            # when the question is asked and the answer takes one off, which is the move the
            # player is actually making.
            #
            # THE EXTRA TILE IS AMONG THEM. Giving up the one just placed leaves the plain sow,
            # which is the same turn the confirm reaches -- the engine offers it both ways and
            # neither is this file's to withhold.
            if omitted is None:
                omits = sorted({a.sow_route_omitted_location for a in live
                                if a.sow_route_omitted_location is not None})
                if omits:
                    nodes[here] = {"decision": "omit", "lit": omits,
                                   "next": {str(v): node_id(origin, prefix, v) for v in omits}}
                    for v in omits:
                        walk(origin, prefix, v)
                    return
            # THE ROUTE IS DONE, so the question becomes which duty tile is acted on. A node with
            # no `next` is the end of what this recording covers: `resolution` -- duty action or
            # tithe -- is a decision about an already-chosen tile and no page draws it yet.
            duties = sorted({a.selected_duty for a in live})
            leaf = {"decision": "selected_duty", "lit": duties, "next": {}}
            if end_turn_building is not None:
                asked = {}
                for duty in duties:
                    per_duty = {}
                    for kind in ("action", "tithe"):
                        nid = end_turn_node(st, here, live, duty, kind)
                        if nid is not None:
                            per_duty[kind] = nid
                    if per_duty:
                        asked[str(duty)] = per_duty
                # ABSENT MEANS NOT ASKED, which is a thing the engine says and not a gap. A leaf
                # with no entry is a turn after which nobody is in the City to send out.
                leaf["end_turn"] = asked
            nodes[here] = leaf

        walk(None, ())
        return len(actions)

    # WHICH ACOLYTE COMES HOME, ASKED BEFORE THE SOW AND ANSWERED BY A COMMITTED STEP.
    #
    # The stage prefix is the answer: "" when there was no question, "r2:" when the acolyte on
    # position 2 came home, "r-:" when the offer was declined. The page holds whichever id the
    # node handed it and never reads the prefix; it is here so two boards cannot share a node.
    if start_turn_building is None:
        if not sow_tree(state, ""):
            raise SystemExit(
                "no legal turn here sows with %s and hires nothing -- the scenario has to own "
                "the building already, because this page cannot ask which one to use"
                % reach_name(route_building, secondary_building))
        steps_left_out = len(eng.turn_steps(state, config))
    else:
        every_step = eng.turn_steps(state, config)
        # OWN AND UNPAID, for the same reason the sow's route building must be owned: a hire is
        # a question about a price and the page has nowhere to ask it.
        mine = [s for s in every_step
                if isinstance(s, eng.RelocationStep)
                and s.building_id == start_turn_building
                and s.hire_payment is None]
        if not mine:
            raise SystemExit(
                "no committed step here relocates with %s for free -- the scenario has to own "
                "the building already, and somebody has to be standing somewhere it can move "
                "them from. The steps on offer are: %s"
                % (start_turn_building,
                   ", ".join(sorted(s.building_id for s in every_step)) or "none"))
        steps_left_out = len(every_step) - len(mine)

        before = state.player_vector(state.active_player)
        lit, moves, nxt = [], {}, {}
        for step in mine:
            after = eng.apply_turn_step(state, config, step)
            frm, to = _moved(before, after.player_vector(state.active_player))
            stage = "r%d:" % step.selected_position
            if not sow_tree(after, stage):
                raise SystemExit(
                    "taking %s at %d leaves no legal turn that sows with %s, so the page would "
                    "light a tile that leads nowhere"
                    % (start_turn_building, step.selected_position,
                       reach_name(route_building, secondary_building)))
            lit.append(step.selected_position)
            moves[str(step.selected_position)] = {"from": frm, "to": to}
            nxt[str(step.selected_position)] = stage

        # AND THE REFUSAL, WHICH IS THE ENGINE'S ANSWER AND NOT AN ASSUMPTION. `legal_actions`
        # on the state with nothing committed still offers whole turns, so declining is a
        # branch; a step the engine made mandatory would offer none and there would be no
        # `skip` here for the page to draw.
        # AND IT SAYS WHEN. Both buildings write a `relocation` node and they are asked at
        # opposite ends of a turn, so the page cannot tell them apart by the decision name. It
        # could infer it from where the node sits -- the root, or past a selected_duty -- but a
        # page that infers the phase it is in is a page that gets it wrong once.
        node = {"decision": "relocation", "building": start_turn_building,
                "when": "start_turn",
                "lit": sorted(lit), "moves": moves, "next": nxt}
        if sow_tree(state, "r-:"):
            node["skip"] = "r-:"
        nodes[""] = node

    stray = sorted({n["decision"] for n in nodes.values()} - set(DECISIONS))
    if stray:
        raise SystemExit("this recording says %s, which is not a decision this recorder names: %s"
                         % (", ".join(stray), ", ".join(DECISIONS)))

    payload = eng.view(state, config)
    return {
        "note": "Captured from the engine by ui/board_v2/sow/capture_sow_offers.py. Every `lit` "
                "list is a projection of legal_actions given the decisions in the node's id -- "
                "no rule about the board is written anywhere in this file or in the page that "
                "reads it. Re-record when the engine's offers change; the page cannot tell that "
                "they have.",
        "positions": payload["board_positions"],
        "seat": state.active_player if seat is None else seat,
        "acolytes": [list(row) for row in payload["state"]["acolytes"]],
        # THE DUMMY GROUPS COUNT AS OCCUPANTS. They are not a player's and cannot be lifted, but
        # they fill slots, and a page drawing the board without them shows tiles emptier than
        # they are -- which is the one thing the sculpt layout is judged on.
        "dummies": list((payload["state"].get("dummy_acolytes") or {}).get("total") or []),
        "duty_tiles": payload["duty_tiles"],
        "root": "",
        "nodes": nodes,
        # WHICH REACH THIS IS. None is the plain sow; a building id is that building's. The
        # page labels the recording with it, so the name a reader picks from comes from the
        # recording rather than from a filename somebody can rename.
        "route_building": route_building,
        # AND THE SECOND BUILDING OF THE REACH, when the reach is two. `None` on every recording
        # of a single reach, which is what the ones written before this all are -- so the page
        # reads a missing key and a null as the same thing, and nothing had to be re-recorded.
        "route_secondary_building": secondary_building,
        # AND WHICH START-OF-TURN STEP IT COVERS, which is the other half of what makes two
        # recordings different. A plain sow and a plain sow with Dormitory in front of it reach
        # exactly as far as each other, so the reach alone cannot tell them apart and the picker
        # would have shown one of them twice.
        "start_turn_building": start_turn_building,
        # AND THE ONE ASKED AFTER THE TURN. Two recordings of the same deal and the same reach
        # differ only by which committed step they cover, so each one is named rather than left
        # to a filename.
        "end_turn_building": end_turn_building,
        "turns_recorded": kept,
        "turns_left_out": left_out,
        # COUNTED, NOT DROPPED QUIETLY. Inquisition in a market would offer eight more
        # start-of-turn relocations; a recording that covered none of them while saying nothing
        # would read as the engine offering one.
        "steps_left_out": steps_left_out,
    }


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

    eng = _engine()
    # A NAME UNDER scenarios/playtest, OR A PATH TO ANYWHERE -- see recorders.scenario_path.
    # This used to take the name alone, so a sow across a three- or four-seat board could not be
    # recorded at all without first copying the scenario into playtest.
    path = scenario_path(args.scenario, default_dir=SCENARIOS, root=ROOT)
    loaded = eng.load(str(path))
    rec = offers(loaded.state, loaded.config, eng,
                 route_building=args.route_building,
                 secondary_building=args.secondary_building,
                 start_turn_building=args.start_turn_building,
                 end_turn_building=args.end_turn_building)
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
