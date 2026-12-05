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

WHAT IT CANNOT RECORD YET, said here because the column HAS wanted it since the in-effect iron
landed on the cards. "In effect for a player" -- owned by them, or hired by them this turn --
is only half recoverable from state: ownership is, and the hire is not. `transition.py`
folds a hire into the turn's used set (`used_buildings | hired_buildings`), so afterwards the
engine knows a building was used this turn but not that it is working for the player who paid.
`EFFECT_APPLIES_FOR_REST_OF_TURN` is the nearest thing and it is a reason an ability cannot fire
again, not a positive set. When the engine gains that state this recorder gains a field for it
and the page gains a light; until then the column draws ownership and liveness and no more.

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

    __slots__ = ("load", "source")

    def __init__(self, **named):
        for key, value in named.items():
            setattr(self, key, value)


def _engine() -> Engine:
    """Import the engine, or say plainly why it could not be."""
    sys.path.insert(0, str(ROOT))
    try:
        from pilgrim.io.scenarios import load_scenario
        from pilgrim.rules.buildings import building_ability_source
    except SyntaxError as bad:                       # the engine needs 3.12+; the board does not
        raise SystemExit(
            "the engine will not import under Python %d.%d -- it needs 3.12 or newer. This "
            "recorder is the only thing in ui/board_v2 that needs it, which is why it is a "
            "separate script run when the state changes rather than part of the page build: %s"
            % (sys.version_info[0], sys.version_info[1], bad)
        ) from bad
    return Engine(load=load_scenario, source=building_ability_source)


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

    # The union, for the reason in the docstring: an owned building that has left the market
    # is still on somebody's board and still has to be drawn.
    ids = set(availability) | set(market) | set(owner) | set(donated)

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
                # ALWAYS NULL, AND RECORDED ANYWAY. See the docstring: "hired by X this turn"
                # is not recoverable from state, so this is the shape of the answer with no
                # answer in it. A recorder that left the key out would make the page's rule read
                # as half a rule; a recorder that invented a value would be worse than both.
                "hired_by": None,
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
        "player_count": len(state.players),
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
