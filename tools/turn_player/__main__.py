#!/usr/bin/env python3
"""Play turns through the board by pressing: python3 -m tools.turn_player <find|sweep>.

A BROWSER IS THE ONE THING THIS CANNOT PROVIDE FOR ITSELF, and it says so and stops rather than
failing somewhere further in. The pure half -- what to press for a given turn -- runs anywhere
and is tested without one.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.turn_player import driving, finding, watching            # noqa: E402
from tools.turn_player.pressing import Unplayable, presses_for      # noqa: E402


def _playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as no:                                        # pragma: no cover
        raise SystemExit(
            "the turn player drives a real page and needs playwright, which is not installed "
            "here. The finding half runs without it; see tools/turn_player/__init__.py."
        ) from no
    return sync_playwright


def _lines() -> dict:
    from ui.board_v2.action_board import geometry
    return geometry.LINES


def _serve():
    from tools.board_server.server import serve
    return serve


class Table:
    """A served game with a page open on it, which is what every command below needs."""

    def __init__(self, play, *, width: int = 2039, height: int = 1200) -> None:
        self.session = finding.Session(_serve())
        self.browser = play.chromium.launch(headless=True)
        self.page = self.browser.new_page(viewport={"width": width, "height": height},
                                          device_scale_factor=1)
        self.thrown: list[str] = []
        self.page.on("pageerror", lambda e: self.thrown.append(str(e).split("\n")[0]))

    def open(self, *, settle: int = 2500):
        self.page.goto(self.session.base + "/")
        self.page.wait_for_timeout(settle)

    def close(self) -> None:
        self.browser.close()
        self.session.close()

    def decisions(self) -> list[str]:
        said = self.session.ask("/transcript.json").get("decisions") or []
        return [one.get("decision_id") for one in said]


def _play_one(table: Table, offer: dict, lines: dict) -> dict:
    """One turn, pressed on a freshly opened board, with everything that happened about it."""
    before = table.decisions()
    table.thrown.clear()
    table.open()
    asking = table.page.evaluate(watching.A_QUESTION_WITH_NOTHING_MARKED)
    presses = presses_for(offer)
    # THE LAST PRESS IS THE CONFIRM AND IS MADE APART FROM THE REST, because what the board had
    # narrowed to has to be read while the turn is still standing: after the confirm the board
    # is drawing the next one and the answer is gone.
    played = driving.play(table.page, presses[:-1])
    unmarked = table.page.evaluate(watching.A_QUESTION_WITH_NOTHING_MARKED)
    after = table.page.evaluate(driving.AFTER_THE_PRESSES)
    if not played["trouble"]:
        # AND THE CONFIRM IS ADDED TO THE WALK RATHER THAN REPLACING IT. Written as a second
        # `played = ...` this threw away every press before it, so a turn that went wrong three
        # presses in was reported with nothing but the confirm to look at.
        confirmed = driving.play(table.page, presses[-1:])
        played = {"pressed": played["pressed"] + confirmed["pressed"],
                  "stopped_at": confirmed["stopped_at"], "trouble": confirmed["trouble"]}
        table.page.wait_for_timeout(900)
    now = table.decisions()
    sent = {"grew": len(now) > len(before), "last": now[-1] if now else None}
    found = watching.findings_for(offer=offer, played=played, after=after, sent=sent,
                                  thrown=list(table.thrown), lines=lines)
    for said in (asking, unmarked):
        if said:
            found.append({"kind": "question_unmarked", "said": said["said"], "ask": said["ask"]})
            break
    return {"offer": offer["decision_id"], "presses": presses, "findings": found,
            # THE WHOLE WALK OF THE TURN WHERE SOMETHING WENT WRONG, and only there: a sweep of
            # two hundred clean turns should not write a megabyte of boards nobody will read.
            "pressed": played["pressed"] if found else None,
            "line": after.get("line"), "note": (after.get("note") or "")[:120]}


def find(args) -> int:
    sync_playwright = _playwright()
    lines = _lines()
    with sync_playwright() as play:
        table = Table(play)
        try:
            got = finding.hunt(table.session, finding.matching(args.want),
                               players=args.players, walks=args.walks, steps=args.steps)
            if got is None:
                print("nothing matching %r in any walk" % args.want)
                return 1
            print("found after %d decisions: seed %d, walk %d"
                  % (got["decisions"], got["seed"], got["walk_seed"]))
            print("  offer: %s" % got["offer"]["decision_id"])
            if args.out:
                pathlib.Path(args.out).write_text(json.dumps(got["transcript"], indent=1))
                print("  position saved to %s" % args.out)
            if not args.play:
                return 0
            table.session.resume(got["transcript"])
            said = _play_one(table, got["offer"], lines)
            _report([said])
            return 1 if said["findings"] else 0
        finally:
            table.close()


def sweep(args) -> int:
    sync_playwright = _playwright()
    lines = _lines()
    rng = random.Random(args.walk_seed)
    every, skipped = [], {}
    with sync_playwright() as play:
        table = Table(play)
        try:
            for seed in args.seeds:
                table.session.start(players=args.players, seed=seed)
                played, steps = 0, 0
                # TURNS PLAYED AND NOT DECISIONS TAKEN. A game spends its first few decisions on
                # setup sows and every round end on questions that are not turns; counting those
                # against the budget means a sweep asked for ten turns plays two.
                while played < args.turns and steps < args.turns * 12:
                    steps += 1
                    offers = table.session.offers()
                    if not offers:
                        break
                    playable = []
                    for offer in offers:
                        try:
                            presses_for(offer)
                        except Unplayable as no:
                            skipped[str(no)] = skipped.get(str(no), 0) + 1
                            continue
                        playable.append(offer)
                    if not playable:
                        # END OF TURN IS PRESSED AND NOT SENT ROUND THE BACK. It is the one
                        # non-turn decision the board has a control for, it follows every turn
                        # this sweep plays, and a confirm that stopped working would otherwise
                        # be the one gesture nobody here ever tried.
                        ids = [one["decision_id"] for one in offers]
                        if ids == ["end_turn"]:
                            said = _press_end_of_turn(table)
                            if said["findings"]:
                                _say(said)
                                every.append(said)
                            if not said["findings"] and not said["sent"]:
                                table.session.decide("end_turn")
                            continue
                        # AND A ROUND END ASKS ITS OWN QUESTIONS, which the player has nothing
                        # to press for yet, so the game is wound on and the sweep goes back to
                        # looking for turns.
                        table.session.decide(rng.choice(offers)["decision_id"])
                        continue
                    said = _play_one(table, rng.choice(playable), lines)
                    said["seed"] = seed
                    played += 1
                    every.append(said)
                    if said["findings"]:
                        _say(said)
        finally:
            table.close()
    _report(every, skipped=skipped)
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(every, indent=1))
        print("every turn written to %s" % args.out)
    return 1 if any(one["findings"] for one in every) else 0


def _press_end_of_turn(table: Table) -> dict:
    """The one non-turn decision with a control of its own, pressed on the board."""
    before = table.decisions()
    table.thrown.clear()
    table.open()
    trouble = driving.press(table.page, {"press": "confirm"})
    table.page.wait_for_timeout(900)
    now = table.decisions()
    sent = len(now) > len(before) and now[-1] == "end_turn"
    found = []
    if trouble:
        found.append({"kind": "press_missed", "said": trouble, "press": {"press": "confirm"}})
    elif not sent:
        found.append({"kind": "not_sent",
                      "said": "End of Turn was pressed and the game recorded %r"
                              % (now[-1] if now else None)})
    if table.thrown:
        found.append({"kind": "threw", "said": table.thrown[0]})
    return {"offer": "end_turn", "presses": [{"press": "confirm"}], "findings": found,
            "sent": sent, "line": None, "note": ""}


def _say(said: dict) -> None:
    print("  %s" % said["offer"])
    for one in said["findings"]:
        print("    %-18s %s" % (one["kind"], one["said"]))


def _report(every: list[dict], skipped: dict | None = None) -> None:
    kinds: dict[str, int] = {}
    for said in every:
        for one in said["findings"]:
            kinds[one["kind"]] = kinds.get(one["kind"], 0) + 1
    print("\nplayed %d turns" % len(every))
    for kind, many in sorted(kinds.items(), key=lambda pair: -pair[1]):
        print("  %3d x %s" % (many, kind))
    if not kinds:
        print("  nothing to report")
    if skipped:
        print("turns the player could not press:")
        for said, many in sorted(skipped.items(), key=lambda pair: -pair[1]):
            print("  %4d x %s" % (many, said))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="what", required=True)

    one = sub.add_parser("find", help="walk to a position whose offer matches, and play it")
    one.add_argument("--want", required=True, help="a regular expression over decision ids")
    one.add_argument("--players", type=int, default=2)
    one.add_argument("--walks", type=int, default=3)
    one.add_argument("--steps", type=int, default=80)
    one.add_argument("--out", default=None, help="where to save the position found")
    one.add_argument("--play", action="store_true", help="press the turn once it is found")
    one.set_defaults(run=find)

    many = sub.add_parser("sweep", help="play many turns and report what disagreed")
    many.add_argument("--seeds", type=int, nargs="+", default=[1111, 606, 4242])
    many.add_argument("--turns", type=int, default=10, help="turns per game")
    many.add_argument("--players", type=int, default=2)
    many.add_argument("--walk-seed", type=int, default=0)
    many.add_argument("--out", default=None, help="where to write every turn played")
    many.set_defaults(run=sweep)

    args = ap.parse_args()
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
