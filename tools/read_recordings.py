#!/usr/bin/env python3
"""Walk a folder of recordings and say what is in them worth looking at.

A RECORDER IS WORTH NOTHING UNTIL SOMETHING READS IT. Five hundred generated games are five
hundred files nobody opens; what turns them into work is a list that says which three have a
draw that fell over, which one the player marked, and which one shows a board that said one
thing and sent another.

NAMED FINDINGS AND NOT MATCHED SENTENCES. The board writes its events with a kind on them for
exactly this reason: a reader that went looking for "is not hired" in prose would stop finding
them the day somebody improves the wording.

AND ONE FINDING IS DERIVED RATHER THAN REPORTED, which is the one worth having. The board writes
what it was SHOWING beside what it SENT; the decision that follows carries the turn's own fields,
`hired_building_id` among them. A board showing a hire and a decision that does not carry it
cannot both be right, and neither side of that pair knows it alone -- which is why nothing on the
board can report it and this can.

    python3 tools/read_recordings.py                     # the games you played
    python3 tools/read_recordings.py recordings/generated --quiet
"""

from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from tools.board_server import recording                             # noqa: E402

#: What a reader is being asked to find, in the order a person would want to hear it. A mark is
#: first because somebody chose to put it there.
ORDER = ("marked", "shown_but_not_sent", "draw_fell_over", "hire_put_down", "torn", "stopped",
         "rules_moved")

SAYS = {
    "marked": "marked by hand",
    "shown_but_not_sent": "the board showed a hire the turn did not carry",
    "draw_fell_over": "a draw fell over",
    "hire_put_down": "a hire was put back down",
    "torn": "half-written lines",
    "stopped": "the recording stopped early",
    "rules_moved": "played under rules this checkout no longer has",
}


def findings(said: dict, *, rules: dict | None = None) -> list:
    """Everything in one recording worth a line, each with where in the game it happened."""
    found = []
    lines = said.get("lines") or []

    for line in lines:
        if line.get("line") != "event":
            continue
        kind = line.get("kind")
        if kind in ("marked", "draw_fell_over", "hire_put_down"):
            found.append({"kind": kind, "after": line.get("after"), "ms": line.get("ms"),
                          "detail": _detail(line)})

    found.extend(_shown_but_not_sent(lines))

    if said.get("torn"):
        found.append({"kind": "torn", "after": None, "ms": None,
                      "detail": "%d line(s) could not be read" % said["torn"]})
    setup = said.get("setup") or {}
    if rules is not None:
        was = (setup.get("rules") or {}).get("configs")
        if was and rules.get("configs") and was != rules["configs"]:
            found.append({"kind": "rules_moved", "after": None, "ms": None,
                          "detail": "the configs have changed since this was played"})
    return found


def _detail(line: dict) -> str:
    kind = line.get("kind")
    if kind == "marked":
        return line.get("text") or "(no words)"
    if kind == "hire_put_down":
        return str(line.get("building") or "")
    if kind == "draw_fell_over":
        return "%s: %s" % (line.get("where") or "?", line.get("message") or "")
    return ""


def _shown_but_not_sent(lines: list) -> list:
    """A board showing a hire, and the turn that followed not carrying one.

    THE DECISION IS THE ONE AFTER THE REPORT, because the board writes what it is sending BEFORE
    the engine has taken it -- a report describes the press, and the press is what produces the
    decision. Walking the file in order is what pairs them; a reader that matched on the id alone
    would pair a report with a decision the player sent twice.

    AND A DECISION THAT NEVER ARRIVED IS NOT A FINDING. A refused turn leaves a report with no
    decision after it, which is the engine declining rather than the board lying.
    """
    found, waiting = [], None
    for line in lines:
        if line.get("line") == "event" and line.get("kind") == "sent":
            showing = line.get("showing") or {}
            waiting = line if showing.get("hire") else None
        elif line.get("line") == "decision":
            if waiting is not None:
                shown = (waiting.get("showing") or {}).get("hire")
                carried = (line.get("fields") or {}).get("hired_building_id")
                if shown != carried:
                    found.append({
                        "kind": "shown_but_not_sent", "after": line.get("n"),
                        "ms": waiting.get("ms"),
                        "detail": "showing %s, the turn hired %s"
                                  % (shown, carried if carried else "nothing"),
                    })
            waiting = None
    return found


def walk(folder: pathlib.Path, *, quiet: bool = False) -> int:
    """Every recording in a folder, newest last, with what each one holds."""
    rules = {"configs": recording._configs_digest(), "commit": recording._commit()}
    files = sorted(path for path in folder.glob("*.jsonl") if path.is_file())
    if not files:
        print("no recordings in %s" % folder)
        return 0
    counted: dict = {}
    for path in files:
        try:
            said = recording.read(path)
        except OSError as bad:
            print("%-44s could not be read: %s" % (path.name, bad))
            continue
        found = findings(said, rules=rules)
        for one in found:
            counted[one["kind"]] = counted.get(one["kind"], 0) + 1
        if quiet and not found:
            continue
        setup = said.get("setup") or {}
        print("%-44s %dp seed %-11s %3d decisions%s"
              % (path.name, setup.get("player_count") or 0, setup.get("seed"),
                 len(said.get("decisions") or []),
                 "" if found else "   -"))
        for one in sorted(found, key=lambda f: ORDER.index(f["kind"])):
            where = "" if one["after"] is None else " at decision %d" % one["after"]
            print("    %-34s%s%s"
                  % (SAYS[one["kind"]], where,
                     "  --  " + one["detail"] if one["detail"] else ""))
    if counted:
        print("\n%s" % ", ".join("%d %s" % (counted[kind], SAYS[kind])
                                 for kind in ORDER if kind in counted))
    else:
        print("\nnothing to look at in %d recording(s)" % len(files))
    return len(counted)


def main(argv=None) -> int:
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument("folder", nargs="?", default=str(recording.PLAYED),
                     help="a folder of recordings (default: the games you played)")
    ask.add_argument("--quiet", action="store_true",
                     help="only the recordings with something in them")
    ask.add_argument("--strict", action="store_true",
                     help="answer non-zero when anything was found, for a build to fail on")
    said = ask.parse_args(argv)
    found = walk(pathlib.Path(said.folder), quiet=said.quiet)
    return 1 if (said.strict and found) else 0


if __name__ == "__main__":
    raise SystemExit(main())
