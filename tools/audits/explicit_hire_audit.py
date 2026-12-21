"""Which building hires can happen without a press, for the board and for the turn player.

HIRING IS EXPLICIT IN THE UI. A building is taken on its card, in one of the turn's three hire
moments, and nothing else may take one. This audit measures where the engine's offers leave the
board no room for that -- a group of turns, under everything a player has answered, where every
one of them hires or pays for the same building. There is then no version of that turn without
the hire, so making the move makes the hire.

IT READS THE ENGINE AND CHANGES NOTHING, which is `modifier_hire_change_audit`'s rule: the two
"explicit" columns in the document are the BOARD's and the PLAYER's rules, and both are read from
their own source here rather than written down a second time.

    PYTHONPATH=. python3 tools/audits/explicit_hire_audit.py
"""

from __future__ import annotations

import dataclasses
import json
import sys
from collections import Counter
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pilgrim.io.scenarios import load_scenario
from pilgrim.rules import legal_actions
from pilgrim.rules.buildings import ROUTE_BUILDING_IDS
from tools.turn_player.pressing import NOT_YET

OUTPUT_PATH = Path("docs/audits/explicit_hire_audit.json")
CATALOGUE_PATH = Path("tools/ui_debug/building_catalog.json")
SCENARIOS = Path("scenarios")

#: THE HIRE AND WHAT PAYS FOR IT, which are the fields a group is allowed to differ in. Grouping
#: by everything else is the key the board's own live-question rule uses: it asks whether, under
#: what has been answered, the hire is still a choice.
HIRE_FIELDS = frozenset({"hired_building_id", "hired_building_source", "hire_payments"})


def _named(action) -> set[str]:
    """Every building this turn hires or pays for, which is what makes a hire unavoidable."""
    out = {pair[0] for pair in (getattr(action, "hire_payments", ()) or ())}
    if getattr(action, "hired_building_id", None):
        out.add(action.hired_building_id)
    return out


def unavoidable_per_building() -> tuple[Counter, int, int]:
    """Count the groups where one building's hire is the only way the turn exists."""
    counts: Counter = Counter()
    groups = read = 0
    for path in sorted(SCENARIOS.glob("*.json")):
        try:
            loaded = load_scenario(str(path))
            acts = [a for a in legal_actions(loaded.state, loaded.config)
                    if getattr(a, "resolution", None) is not None]
        except Exception:                                                 # pragma: no cover
            # A SCENARIO THIS AUDIT CANNOT OPEN IS COUNTED AS UNREAD AND NOT AS EMPTY, so the
            # totals below cannot quietly shrink into agreement with whatever is expected.
            continue
        read += 1
        bag: dict[tuple, list] = {}
        for action in acts:
            key = tuple(sorted((f.name, str(getattr(action, f.name, None)))
                               for f in dataclasses.fields(action)
                               if f.name not in HIRE_FIELDS))
            bag.setdefault(key, []).append(action)
        for turns in bag.values():
            groups += 1
            for building in set().union(*(_named(t) for t in turns)) if turns else ():
                if all(building in _named(t) for t in turns):
                    counts[building] += 1
    return counts, groups, read


def main() -> int:
    catalogue = json.loads(CATALOGUE_PATH.read_text(encoding="utf-8"))["buildings"]
    counts, groups, read = unavoidable_per_building()

    # WHAT THE PLAYER CANNOT PRESS, READ FROM THE PLAYER. `NOT_YET` names the answers it refuses a
    # whole turn for; the route pair is hired by walking and has no press at all, which `_hire`
    # refuses in those words. Spelling either here would be a second opinion about the tool.
    cannot_press = {key: said for key, said in NOT_YET}
    rows = []
    for one in sorted(catalogue, key=lambda r: (r["level"], r["name"])):
        ident = one["id"]
        why = []
        if ident in cannot_press:
            why.append("%s has no press" % cannot_press[ident])
        if ident in ROUTE_BUILDING_IDS:
            why.append("hired by walking, not by a press")
        rows.append({
            "id": ident,
            "name": one["name"],
            "level": one["level"],
            "unavoidable_groups": counts.get(ident, 0),
            "player_can_press": not why,
            "player_reason": "; ".join(why) or None,
        })

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(
        {"scenarios_read": read, "groups": groups, "buildings": rows}, indent=2) + "\n",
        encoding="utf-8")
    print("%d scenarios, %d groups -> %s" % (read, groups, OUTPUT_PATH))
    for row in rows:
        if row["unavoidable_groups"] or not row["player_can_press"]:
            print("  %-16s unavoidable in %5d groups   player: %s"
                  % (row["name"], row["unavoidable_groups"],
                     row["player_reason"] or "can press it"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
