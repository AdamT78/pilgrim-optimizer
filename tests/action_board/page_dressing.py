"""Run the page's own dressing over a payload, in node, and hand back what it made.

WHY A GUARD GOES THROUGH NODE TO ASK WHAT THE COLUMN DRAWS. The join between a payload and the
catalogue used to happen in Python while the page was written, so a guard could call
`building_stack()` and be handed the answer. It happens on the page now, because a served game
arrives after the build has finished and would otherwise have no names, no order and no wording
at all. The dressing therefore has exactly one spelling, and it is JavaScript -- so a guard that
re-implemented it in Python to check it would be creating the second spelling the move was made
to avoid.

NOT THE BUILT PAGE, THE TEMPLATE. `generated/action_board_v2.html` is 7.8 MB, is not in the
repository, and may not have been built; the template is the source and is always there. The four
constants the dressing reads are substituted from the generator, which is where the build gets
them too.

AND THE PAYLOAD IS HANDED IN, so a guard can ask what the page would make of a recording with one
thing changed -- the same question `_with` asks of the build's refusals.
"""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

#: Where the dressing starts and ends in the template. Named rather than line-numbered: a line
#: number is the one thing here that changes every time anybody edits the file.
FIRST = "function payeeSeat("
LAST = "var BUILDINGS = dressBuildings("


def dress(gen, which: str, payload: dict) -> dict:
    """`which` is "Buildings" or "Seats"; the answer is what the page would draw from `payload`."""
    if shutil.which("node") is None:                             # pragma: no cover -- skipped
        pytest.skip("node is not installed")
    src = gen.TMPL.read_text(encoding="utf-8")
    at, to = src.index(FIRST), src.index(LAST)
    assert at < to, "the dressing no longer sits between %r and %r" % (FIRST, LAST)
    # THE DRESSING ITSELF, WITHOUT THE CONSTANTS ABOVE IT. Those four sit before `payeeSeat` and
    # are supplied below from the generator, which is where the build reads them too.
    body = src[at:to]
    script = "\n".join([
        "var CATALOGUE = %s;" % json.dumps(gen.catalogue_cards()),
        "var ACTIVITIES = %s;" % json.dumps(_wording(gen)),
        "var SEAT_ORDINALS = %s;" % json.dumps(list(gen._SEAT_ORDINALS)),
        "var MAX_ROWS = %s;" % json.dumps(gen.G.BUILDINGS_MAX_ROWS),
        "var DRESS_NOTES = [];",
        body,
        "console.log(JSON.stringify({made: dress%s(%s), notes: DRESS_NOTES}));"
        % (which, json.dumps(payload)),
    ])
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, "the page's dressing threw:\n%s" % done.stderr.strip()
    return json.loads(done.stdout)


def _wording(gen) -> dict:
    """The six Special Activity names, for the ids the seats recording carries."""
    rec = json.loads(gen.SEATS_REC.read_text(encoding="utf-8"))
    return gen.assets.activity_text(list(rec["special_activity_ids"]))
