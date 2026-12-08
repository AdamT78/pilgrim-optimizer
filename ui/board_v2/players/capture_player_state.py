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


class Engine:
    """The handful of engine names this recorder uses, so one import feeds every call."""

    __slots__ = ("load", "scores", "activity_ids", "activity_max", "resources",
                 "resource_cap", "resource_cap_updates", "slots_used", "slots_free",
                 "activity_capacity", "boosts_by_source")

    def __init__(self, **named):
        for key, value in named.items():
            setattr(self, key, value)


def _engine() -> Engine:
    """Import the engine, or say plainly why it could not be."""
    sys.path.insert(0, str(ROOT))
    try:
        from pilgrim.io.scenarios import load_scenario
        from pilgrim.model.resources import Resources
        from pilgrim.model.special_activities import (
            MAX_SPECIAL_ACTIVITY_ACOLYTES,
            SPECIAL_ACTIVITY_IDS,
        )
        from pilgrim.rules.buildings import (
            available_player_board_slots,
            used_player_board_slots,
        )
        from pilgrim.rules.duty_enhancements import enhancements_by_source
        from pilgrim.rules.round_end import EXCESS_RESOURCE_CAP, _resource_cap_updates
        from pilgrim.rules.scoring import score_all_players
        from pilgrim.rules.special_activities import special_activity_capacity
    except SyntaxError as bad:                       # the engine needs 3.12+; the board does not
        raise SystemExit(
            "the engine will not import under Python %d.%d -- it needs 3.12 or newer. This "
            "recorder is one of two things in ui/board_v2 that needs it, which is why it is a "
            "separate script run when the state changes rather than part of the page build: %s"
            % (sys.version_info[0], sys.version_info[1], bad)
        ) from bad
    return Engine(
        load=load_scenario,
        scores=score_all_players,
        activity_ids=tuple(SPECIAL_ACTIVITY_IDS),
        activity_max=int(MAX_SPECIAL_ACTIVITY_ACOLYTES),
        resources=Resources,
        resource_cap=int(EXCESS_RESOURCE_CAP),
        resource_cap_updates=_resource_cap_updates,
        slots_used=used_player_board_slots,
        slots_free=available_player_board_slots,
        activity_capacity=special_activity_capacity,
        boosts_by_source=enhancements_by_source,
    )


def _resource_caps(eng: Engine) -> dict:
    """Which resources the round end caps, and at what, asked of the rule rather than listed.

    round_end.py's cap is a function with no set to read -- it tests stone and wheat by name and
    says nothing about silver -- so the question is put to it the only way that cannot go stale:
    a purse one over the cap in every resource, and whatever comes back changed is capped.

    NULL MEANS UNCAPPED AND NOT UNKNOWN. The player board writes "(<=6)" beside wheat and stone
    and the infinity sign beside silver, and that difference is a rule rather than a layout
    choice, so it travels as one.
    """
    over = eng.resource_cap + 1
    probed = eng.resource_cap_updates(eng.resources(stone=over, silver=over, wheat=over))
    return {
        name: (int(probed[name][1]) if name in probed else None)
        for name in ("wheat", "stone", "silver")
    }


def capture(state, config, eng: Engine) -> dict:
    """Every seat's own numbers, in seat order, with the ceilings the tables draw around them."""
    scores = eng.scores(state, config)
    seats = []
    for seat, (player, score) in enumerate(scores.items()):
        player_state = state.player_state(player)
        workforce = player_state.workforce
        slots = player_state.player_board_slots
        seats.append(
            {
                "seat": int(seat),
                "acting": player == state.active_player,
                # THE MARKER RIDES THE SEAT AND NOT THE TABLE'S HEADER, which is how Dune
                # Imperium's panels carry it and the reason it is a per-seat flag here.
                "first_player": state.first_player_marker == player,
                "village": int(workforce.village),
                "abbey": int(workforce.abbey),
                "resources": {
                    "wheat": int(player_state.resources.wheat),
                    "stone": int(player_state.resources.stone),
                    "silver": int(player_state.resources.silver),
                },
                "piety": int(player_state.piety),
                "trade_routes": int(player_state.trade_routes_count),
                # THE SLOTS ARE NAMED AND NOT JUST COUNTED, because the six frames below the
                # alms table draw the buildings themselves and a count cannot say which.
                #
                # AND THE COUNT IS THE ENGINE'S OWN, not this file adding three numbers.
                # used_player_board_slots counts active buildings, DONATED buildings and
                # cardinal favour tiles alike -- a donated building keeps its slot -- and
                # available_player_board_slots is what it has left against the limit. Summing
                # them here would be a second slot rule, and the page would offer a seventh
                # slot the engine refuses.
                "slots": {
                    "active": [str(building_id) for building_id in slots.active_buildings],
                    "donated": [str(building_id) for building_id in slots.donated_buildings],
                    "cardinal_favor_tiles": int(slots.cardinal_favor_tiles),
                    "used": int(eng.slots_used(player_state)),
                    "free": int(eng.slots_free(player_state, config)),
                },
                # IN THE ENGINE'S OWN ORDER, read off SPECIAL_ACTIVITY_IDS rather than sorted,
                # because the six boxes sit in a row on the board in that order and sorting them
                # alphabetically would quietly reorder the board.
                "special_activities": {
                    activity_id: int(player_state.special_activities.count_for(activity_id))
                    for activity_id in eng.activity_ids
                },
                "alms_position": int(player_state.alms_position),
                # HOW MANY OF THE SHARED SPACES THIS SEAT HOLDS. One per season, placed from the
                # winner's abbey at each season end.
                "alms_table_acolytes": int(workforce.committed.alms_table),
                # THE POINTS COLUMN, AND THE ENGINE'S OWN ADMISSION OF WHAT IS NOT IN IT. A
                # total printed without the second half reads as a score when it is a subtotal.
                "score": {
                    "acolytes": int(score.acolytes_vp),
                    "piety": int(score.piety_vp),
                    "alms_table": int(score.alms_vp),
                    "donated_buildings": int(score.donated_buildings_vp),
                    "resources": int(score.resources_vp),
                    "implemented_total": int(score.implemented_total),
                },
            }
        )

    first_score = next(iter(scores.values()))
    return {
        "scenario": None,                       # filled by main(), which is the only thing that
        "round": int(state.timing.round_number),  # knows what it was asked to load
        "season": int(state.timing.season_number),
        "acting_seat": int(state.active_player),
        "first_player_seat": (
            None if state.first_player_marker is None else int(state.first_player_marker)
        ),
        "player_count": int(state.player_count),
        "special_activity_ids": list(eng.activity_ids),
        # EVERY CEILING THE THREE TABLES DRAW A BOX AROUND, IN ONE PLACE, with null where there
        # is no rule. See the module docstring: the abbey's null is the load-bearing entry.
        "limits": {
            # ONE ACOLYTE TO A SPACE, OR TWO WHILE A CHAPTER HOUSE IS ACTIVE, which is two
            # different numbers and was published here as one. The box is sized by `max`
            # because a second acolyte can arrive; what may ordinarily stand there is `base`.
            # Both come from special_activity_capacity, asked once each way, so neither is a
            # constant typed beside a rule that could move.
            #
            # AND WHETHER A CHAPTER HOUSE IS ACTIVE IS NOT A STATE THIS CAN READ. The engine
            # decides it inside a turn, from the source of the action being taken, and holds
            # nothing afterwards -- the same reason the hire windows travel as lists. So the
            # page is given both capacities and says "two with Chapter House" rather than
            # being told which applies.
            "special_activity_acolytes": {
                "base": int(eng.activity_capacity(chapter_house_active=False)),
                "with_chapter_house": int(eng.activity_capacity(chapter_house_active=True)),
                "max": eng.activity_max,
            },
            "slots": int(config.buildings.player_board.building_and_cardinal_slot_limit),
            "piety": int(config.piety.max_position),
            "alms_position": int(config.alms.max_position),
            # AND THE SPACE ABOVE THE TRACK, which the board draws as "1st" and which the engine
            # now has: one disc fits, and standing on it settles the season rather than being
            # compared on position. It is published beside max_position rather than folded into
            # it because the track's rows and this space are not the same kind of thing -- a row
            # holds any number of discs and is compared, and this one is neither.
            "alms_first_place": int(config.alms.first_place_position),
            # alms_table_scoring IS INDEXED BY ACOLYTE COUNT, so the last index is the number
            # of spaces on the table and the last VALUE is what holding all of them is worth.
            # Taking the max of the values instead reads 26, which is the score and not a count
            # -- and it did, the first time this was written.
            "alms_spaces": len(config.alms.alms_table_scoring) - 1,
            "resources": _resource_caps(eng),
            "abbey": None,
            "village": None,
        },
        # WHICH DUTY ACTION EACH SPACE STRENGTHENS, AND WHETHER THAT IS LIVE YET, read off the
        # engine's own registry rather than paired up here. duty_enhancements.py carries one
        # record per boost with the duty, the action key, an `effect` string already written --
        # "+1 piety" -- and a `status`, and it is declarative precisely so that something other
        # than the rules hooks can be told the shape of them.
        #
        # THIS IS THE THREAD FROM A PLAYER BOARD TO THE DUTY WHEEL, and the reason the band on a
        # duty tile is a drawing question rather than a data one: five of the six spaces carry an
        # `implemented` boost, and Road Engineer's two records are `implemented_scaffolded`
        # because road building is not run yet. A page can draw the live ones and say nothing
        # about the scaffolded one without either fact being typed anywhere.
        #
        # ONE SPACE CAN BOOST MORE THAN ONE ACTION, so this is a list per space and not a field.
        #
        # AND THE source_type FILTER IS DEFENSIVE, NOT LOAD-BEARING. enhancements_by_source keys
        # on the source's id, and no building shares an id with a special-activity space, so
        # dropping the filter changes nothing today -- a mutation proved exactly that. It stays
        # because the registry holds building boosts beside these and the two id spaces are not
        # the same namespace, and it is recorded as a no-op so nobody removes it believing it
        # does something.
        "special_activity_boosts": {
            activity_id: [
                {
                    "duty": str(boost.duty),
                    "action_key": str(boost.action_key),
                    "effect": str(boost.effect),
                    "status": str(boost.status),
                }
                for boost in eng.boosts_by_source(activity_id)
                if boost.source_type == "special_activity"
            ]
            for activity_id in eng.activity_ids
        },
        # WHAT A FILLED SPACE IS WORTH, INDEXED BY HOW MANY A SEAT HOLDS -- 0, 5, 11, 18, 26 --
        # so the table can say what the season is being played for rather than only who won it.
        "alms_table_scoring": [int(score) for score in config.alms.alms_table_scoring],
        # AND THE THREE MARKED ROWS, which are the small arrows on the track at 2, 4 and 6. The
        # reward keys are the engine's; the wording for them is the page's and lives in
        # duty_text.json beside the duty names, not here.
        "alms_thresholds": {
            str(int(row)): str(reward) for row, reward in config.alms.threshold_rewards
        },
        "deferred_scoring_categories": list(first_score.deferred_categories),
        "seats": seats,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scenario", required=True, help="scenario name under %s" % SCENARIOS)
    ap.add_argument("--out", default=None, help="where to write (default player_state.json)")
    args = ap.parse_args()

    eng = _engine()
    # A NAME UNDER scenarios/playtest, OR A PATH TO ANYWHERE. The playtest folder is where the
    # board's own recordings come from and a bare name still means that -- but every scenario in
    # it has two seats, and the three tables have to be seen at three and four. The positions
    # that have more seats live elsewhere in scenarios/, so this takes a path as well rather
    # than asking anyone to copy one into playtest to look at it.
    name = args.scenario if args.scenario.endswith(".json") else args.scenario + ".json"
    path = pathlib.Path(name)
    if not path.is_absolute() and not path.parent.parts:
        path = SCENARIOS / name
    elif not path.is_absolute():
        path = ROOT / path
    if not path.is_file():
        raise SystemExit(
            "no scenario at %s. A bare name is looked for under %s; anything with a directory "
            "in it is read from the repository root." % (path, SCENARIOS))
    scenario = eng.load(str(path))
    record = capture(scenario.state, scenario.config, eng)
    record["scenario"] = path.stem

    # RELATIVE --out LANDS IN recordings/ AND NOT IN THE CURRENT DIRECTORY, which the buildings
    # recorder does not do and which left a stray recording at the repo root the first time this
    # one was asked for a second file.
    out = pathlib.Path(args.out) if args.out else OUT
    if not out.is_absolute():
        out = OUT.parent / out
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
