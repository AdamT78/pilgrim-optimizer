"""Build the page a game is started from.

A PAGE OF ITS OWN, AND IT BORROWS ITS COLOURS RATHER THAN KEEPING THEM. The board's `:root` is
where this board's palette lives; a second copy here would match by eye on the day it was written
and drift from then on. So the block is lifted out of the board's template at build time, which
makes the board the one home and this a reader of it -- the same arrangement the sow's vocabulary
and the duty board's phase list already have.

NOT THE REST OF THE BOARD'S CHROME. The sheet is a few controls on the same black; copying the
nine thousand lines of stylesheet that draw a duty wheel would be copying them to use four.

THE PLAYER COUNTS ARE THE ENGINE'S. SUPPORTED_PLAYER_COUNTS is a fact about the rules and this
page offers exactly what it names -- read through a text scan rather than an import, because this
build runs on whatever Python is to hand while the engine wants 3.12.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
TMPL = HERE / "setup.html.tmpl"
OUT = HERE / "generated" / "setup.html"
BOARD_TMPL = REPO / "ui" / "board_v2" / "action_board" / "action_board_v2.html.tmpl"
ENGINE_SETUP = REPO / "pilgrim" / "setup" / "generator.py"

#: WHAT EACH DEAL IS, in the two sentences a player needs to choose between them. Written here
#: rather than in the template because they are the one thing on this page that states a rule,
#: and a rule belongs with the build that can be asked whether it is still true.
NOTES = {
    "rolled": "Four dice decide when the pilgrimage sites fall, and four buildings of each "
              "level are shuffled out of eight. A different game every time.",
    "printed": "The timeline the rulebook prints: sites at rounds 1, 7, 14 and 20, and the "
               "twelve buildings arriving from round 3. The same deal every time.",
}


def board_tokens() -> str:
    """The board's `:root` block, lifted whole.

    WHOLE, AND NOT THE FIVE THIS PAGE USES. Picking out `--ink` and `--panel` would be a list to
    keep in step with a stylesheet nobody edits with this file open; the block is nine kilobytes
    and costs nothing to carry. Its comments come too, which is the point -- they say why each
    colour is the value it is, and that reasoning is as true here as it is there.
    """
    src = BOARD_TMPL.read_text(encoding="utf-8")
    at = src.index(":root{")
    to = src.index("\n}", at) + 2
    block = src[at:to]
    for name in ("--ink", "--film-black", "--panel", "--caption", "--edge"):
        if ("%s:" % name) not in block:
            raise SystemExit(
                "the board's :root no longer declares %s, which this page draws with. Either it "
                "was renamed -- in which case setup.html.tmpl wants the new name -- or the block "
                "this reads is not the one it used to be." % name)
    return block


def player_counts() -> list[int]:
    """What the rules support, read off the engine's own tuple."""
    src = ENGINE_SETUP.read_text(encoding="utf-8")
    found = re.search(r"^SUPPORTED_PLAYER_COUNTS[^=]*=\s*\(([^)]*)\)", src, re.M)
    if not found:
        found = re.search(r"SUPPORTED_PLAYER_COUNTS[^=]*=\s*\(([^)]*)\)", src)
    if not found:
        raise SystemExit(
            "pilgrim/setup/generator.py no longer declares SUPPORTED_PLAYER_COUNTS, so this page "
            "has no way to know which tables the rules support")
    counts = [int(n) for n in re.findall(r"\d+", found.group(1))]
    if not counts:
        raise SystemExit("SUPPORTED_PLAYER_COUNTS is declared and names no table size")
    return counts


def build() -> str:
    page = TMPL.read_text(encoding="utf-8")
    for token, value in (("__TOKENS__", board_tokens()),
                         ("__COUNTS__", json.dumps(player_counts())),
                         ("__NOTES__", json.dumps(NOTES))):
        if token not in page:
            raise SystemExit("setup.html.tmpl has no %s to fill" % token)
        page = page.replace(token, value)
    left = re.findall(r"__[A-Z_]+__", page)
    if left:
        raise SystemExit("the page still carries %s, which would render and lie"
                         % ", ".join(sorted(set(left))))
    return page


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=None, help="where to write it; the default sits beside this")
    args = ap.parse_args(argv)
    out = pathlib.Path(args.out) if args.out else OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    page = build()
    out.write_text(page, encoding="utf-8")
    print("%s  %d bytes" % (out, len(page.encode("utf-8"))))
    print("  players offered: %s" % ", ".join(str(n) for n in player_counts()))
    print("  colours: the board's own :root, %d bytes of it" % len(board_tokens().encode("utf-8")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
