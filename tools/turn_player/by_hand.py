"""Press named gestures on a real board and report what the board did.

WHY THIS EXISTS BESIDE THE SWEEP. `find --play` plays a whole turn the way the engine's own
answers say it should be played, and reports where the board and the engine disagree. That is
the right tool for "does this turn work" and the wrong one for "what happens when I click
this": it only ever presses the gestures a legal turn is made of, in the order the engine
canonicalises them. A player does neither. They press the thing in front of them, in the order
it occurs to them, including presses that turn out not to be moves at all.

THE FAULT THAT PROMPTED IT. Ordination was reported twice as not working. Every lane was green,
the sweep played ordinations cleanly, and the fault was real: a seat with a one-step budget
pressed Ordain and then Mission, and nothing happened. The sweep never pressed that pair in
that order, because the engine never offers it as a sequence -- so the board was wrong in a
place nothing was looking. It took pressing it by hand, in a browser, to see.

WHAT IT REPORTS. For each gesture: what the board held before, what it holds after, the status
line, and anything new on the note. Nothing is asserted here. This is a thing to read, and what
it is for is the question "did what I just shipped actually work when clicked".

    python -m tools.turn_player.by_hand --want "action:ordination" --press actionA actionB

THE SOW IS WALKED FIRST, because until the last acolyte lands there is no action to choose and
the duty tiles take the click as a route step. The walk comes from the offer the hunt found,
which is the only part of this that uses the engine's own answers.
"""
from __future__ import annotations

import argparse
import json
import sys

from tools.turn_player import driving, finding
from tools.turn_player.pressing import presses_for

#: WHAT THE BOARD IS HOLDING, read before and after every gesture. The status line is the one a
#: player is reading; the note is the board's diagnostics line, which carries the asset report in
#: a built board and is where answers to the player have been known to go by mistake.
READ = """() => ({
  phase: S.phase, duty: S.duty, slot: S.slot,
  steps: (S.steps || []).slice(),
  line: typeof statusLine === 'function' ? statusLine() : null,
  note: (document.getElementById('note') || {}).textContent || ''
})"""

#: THE ICON ON THE TILE, which is what a player presses. Named by the duty and the slot, which is
#: how the board's own marks are keyed -- not by position on screen.
ICON = """(said) => {
  const el = document.querySelector(
      '[data-duty="' + said.duty + '"][data-slot="' + said.slot + '"]');
  if (!el) return 'no icon for ' + said.duty + '/' + said.slot;
  el.click();
  return null;
}"""

#: AND THE BIG PICTURE, which is the other route into the same action. The two are meant to be
#: the same press; this is how you find out whether they are.
CARD = """(slot) => {
  const el = document.getElementById('art-' + slot);
  if (!el) return 'no card for ' + slot;
  el.click();
  return null;
}"""


def walk_the_sow(page, base, offer, *, settle: int = 2300, beat: int = 240) -> str | None:
    """Open the board and walk the turn's route, stopping before anything is chosen."""
    page.goto(base + "/")
    page.wait_for_timeout(settle)
    for one in presses_for(offer):
        if one["press"] != "sow":
            break
        trouble = driving.press(page, one)
        if trouble:
            return trouble
        page.wait_for_timeout(beat)
    driving.release_the_sow(page, {})
    page.wait_for_timeout(500)
    return None


def by_hand(page, base, offer, slug: str, gestures: list[str], *, fresh: bool) -> list[dict]:
    """Each gesture in turn, with what the board held before and after it.

    FRESH MEANS EACH GESTURE GETS ITS OWN BOARD, walked to the same place. That is the right
    shape for "what does this one press do"; without it the gestures compound, which is the
    right shape for "what does this SEQUENCE do". Both are worth asking and they are different
    questions, so it is an argument rather than a decision made here.
    """
    out = []
    for gesture in gestures:
        if fresh or not out:
            trouble = walk_the_sow(page, base, offer)
            if trouble:
                out.append({"gesture": gesture, "trouble": trouble})
                continue
        before = page.evaluate(READ)
        where, arg = (CARD, gesture[5:]) if gesture.startswith("card:") else (ICON, {
            "duty": slug, "slot": gesture})
        missed = page.evaluate(where, arg)
        page.wait_for_timeout(450)
        after = page.evaluate(READ)
        out.append({"gesture": gesture, "trouble": missed,
                    "before": before, "after": after,
                    "note": after["note"] if after["note"] != before["note"] else ""})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--want", default="action:ordination",
                    help="a regular expression over decision ids, as `find` takes")
    ap.add_argument("--press", nargs="+", default=["actionA", "actionB"],
                    help="gestures: a slot for the tile's icon, or card:<slot> for the picture")
    ap.add_argument("--players", type=int, default=2)
    ap.add_argument("--walks", type=int, default=6)
    ap.add_argument("--steps", type=int, default=110)
    ap.add_argument("--sequence", action="store_true",
                    help="press them onto one board rather than each on a board of its own")
    args = ap.parse_args(argv)

    from tools.turn_player.__main__ import Table, _playwright

    sync_playwright = _playwright()
    with sync_playwright() as play:
        table = Table(play)
        try:
            got = finding.hunt(table.session, finding.matching(args.want),
                               players=args.players, walks=args.walks, steps=args.steps)
            if got is None:
                print("nothing matching %r in any walk" % args.want)
                return 1
            print("reached: %s" % got["offer"]["decision_id"])
            table.session.resume(got["transcript"])
            trouble = walk_the_sow(table.page, table.session.base, got["offer"])
            if trouble:
                print("could not walk the sow: %s" % trouble)
                return 1
            slug = table.page.evaluate("(at) => sowSlug(at)",
                                       (got["offer"].get("answers") or {}).get("tile"))
            print("tile: %s" % slug)
            print()
            for said in by_hand(table.page, table.session.base, got["offer"], slug,
                                args.press, fresh=not args.sequence):
                print("%s" % said["gesture"])
                if said.get("trouble"):
                    print("   could not press: %s" % said["trouble"])
                    continue
                was, now = said["before"], said["after"]
                print("   duty %r -> %r   slot %r -> %r"
                      % (was["duty"], now["duty"], was["slot"], now["slot"]))
                print("   steps %s -> %s" % (was["steps"], now["steps"]))
                print("   line: %r" % (now["line"] or "")[:96])
                if said["note"]:
                    print("   note: %r" % said["note"][:96])
                print()
            if table.thrown:
                print("the page threw: %s" % json.dumps(table.thrown[:3]))
                return 1
        finally:
            table.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
