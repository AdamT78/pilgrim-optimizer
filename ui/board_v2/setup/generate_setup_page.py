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
import ast
import base64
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
HOOD = REPO / "ui" / "board_v2" / "action_board" / "hood.py"
GEOMETRY = REPO / "ui" / "board_v2" / "action_board" / "geometry.py"
LOGO_DIR = REPO / "ui" / "board_v2" / "logo"
ATTRIB_FILE = REPO / "ui" / "board_v2" / "attribution.json"

#: WHAT EACH DEAL IS, in the two sentences a player needs to choose between them. Written here
#: rather than in the template because they are the one thing on this page that states a rule,
#: and a rule belongs with the build that can be asked whether it is still true.
NOTES = {
    "rolled": "Four dice decide when the pilgrimage sites fall, and four buildings of each "
              "level are shuffled out of eight. A different game every time.",
    "printed": "The timeline the rulebook prints: sites at rounds 1, 7, 14 and 20, and the "
               "twelve buildings arriving from round 3. The same deal every time -- which is "
               "the one to learn the game on.",
}

#: WHY THE AI SIDE OF EVERY SEAT IS DEAD, said once here rather than guessed at from the grey.
#: The pair is drawn now so the shape of the choice is settled before there is anything to
#: choose; the day a bot exists this page gains a seat it can be set on and nothing else.
NO_BOTS_YET = "A seat is played by whoever is sitting at it. Bots are not here yet."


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


def seat_colours() -> list[str]:
    """The colour each seat's figures are drawn in, in seating order, from hood.py.

    FROM THE ONE HOME AND NOT A SECOND COPY. geometry.py used to carry an opinion about this and
    it was wrong about the fourth seat -- amber, where every acolyte of that seat is bone -- and
    the comment it left behind says so. A setup page that typed four hex values here would be
    the same mistake made again, one page further out, and it would be invisible until somebody
    put this sheet and the board side by side.

    READ RATHER THAN IMPORTED, like every other fact this build lifts: hood.py sits in another
    directory and importing it would want a sys.path line, where the file is two literals and a
    docstring.
    """
    src = HOOD.read_text(encoding="utf-8")
    swatch = re.search(r"^SEAT_SWATCH\s*=\s*(\{[^}]*\})", src, re.M)
    order = re.search(r"^SEAT_ORDER\s*=\s*(\([^)]*\))", src, re.M)
    if not swatch or not order:
        raise SystemExit(
            "hood.py no longer declares SEAT_SWATCH and SEAT_ORDER, which is where a seat's "
            "colour lives. This page draws a chip per seat and has nowhere else to ask.")
    table = ast.literal_eval(swatch.group(1))
    names = ast.literal_eval(order.group(1))
    missing = [one for one in names if one not in table]
    if missing:
        raise SystemExit("SEAT_ORDER names %s, which SEAT_SWATCH has no colour for"
                         % ", ".join(missing))
    return [table[one] for one in names]


def seat_labels() -> list[str]:
    """What each seat is called, from geometry's PLAYERS -- the board's own wording."""
    src = GEOMETRY.read_text(encoding="utf-8")
    found = re.search(r"^PLAYERS\s*=\s*\((.*?)\n\)", src, re.M | re.S)
    if not found:
        raise SystemExit(
            "geometry.py no longer declares PLAYERS, which is where a seat's name lives")
    labels = re.findall(r'"label"\s*:\s*"([^"]+)"', found.group(1))
    if not labels:
        raise SystemExit("geometry's PLAYERS names no seat")
    return labels


def newest_logo() -> pathlib.Path:
    """The drawing the board's corner uses, picked and gated the way the board picks it.

    THE NEWEST VERSION WINS, by the sort the board uses: `pilgrim_logo_v02.webp` supersedes v01
    by being filed, with nothing here to edit.

    GATED BY THE RECORD, exactly as the board gates it. A drawing nobody can say where it came
    from is worse than an empty corner, because an empty corner is a thing you can see.
    """
    if not LOGO_DIR.is_dir():
        raise SystemExit("no logo/ folder at %s, so this page has no name to draw" % LOGO_DIR)
    found = sorted(one for one in LOGO_DIR.glob("pilgrim_logo_v*")
                   if one.is_file() and one.suffix.lower() in (".webp", ".png"))
    if not found:
        raise SystemExit("no pilgrim_logo_v* in %s, so this page has no name to draw" % LOGO_DIR)
    newest = found[-1]
    rel = "logo/%s" % newest.name
    record = {}
    if ATTRIB_FILE.is_file():
        record = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    if rel not in record:
        raise SystemExit("%s has no attribution entry, so it is not drawn" % rel)
    return newest


def wordmark_shape() -> tuple[int, int]:
    """How wide and tall the drawing is, read out of its own header.

    NO SHAPE WRITTEN DOWN ANYWHERE, WHICH IS THE WHOLE OF THE SIZING -- the rule the board draws
    its wordmark by, kept here by other means. There, an <img> is given a height and the browser
    works the width out; here the drawing is a MASK and a mask has no shape of its own, so the
    aspect has to be stated in CSS. Stated from the file, a wordmark redrawn at another shape
    still comes out right with nothing to edit; typed into the stylesheet it would come out
    stretched, and the stretch would be small enough to argue about.

    AND NOT THROUGH PILLOW. This build runs on whatever Python is to hand -- that is why every
    other fact here is read rather than imported -- and an image library would be the one
    dependency on the list. A WebP says its own size in the first two dozen bytes.
    """
    raw = newest_logo().read_bytes()
    if raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
        raise SystemExit("%s is not a WebP, so its shape cannot be read" % newest_logo().name)
    kind = raw[12:16]
    if kind == b"VP8L":
        # 0x2f, then 14 bits of width-1 and 14 of height-1, little end first.
        bits = int.from_bytes(raw[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if kind == b"VP8X":
        return (int.from_bytes(raw[24:27], "little") + 1,
                int.from_bytes(raw[27:30], "little") + 1)
    if kind == b"VP8 ":
        if raw[23:26] != b"\x9d\x01\x2a":
            raise SystemExit("%s has no VP8 sync code where one belongs" % newest_logo().name)
        return (int.from_bytes(raw[26:28], "little") & 0x3FFF,
                int.from_bytes(raw[28:30], "little") & 0x3FFF)
    raise SystemExit("%s is a WebP this build cannot measure (%s)"
                     % (newest_logo().name, kind.decode("ascii", "replace")))


def wordmark() -> str:
    """The game's name as a data URL, the same file the board's corner draws.

    THE BYTES AS FILED, AND NO RE-ENCODING. The board runs its cuts through Pillow because it
    resizes them; this one is carried at the size it was drawn, so there is nothing for an
    encoder to do and no reason to make this build want a library the engine's own does not.

    ONCE, AND AS A MASK. A hundred kilobytes is worth carrying for the game's own name; it is
    not worth carrying twice, which is what an <img> beside the mask would cost.
    """
    newest = newest_logo()
    kind = "webp" if newest.suffix.lower() == ".webp" else "png"
    return "data:image/%s;base64,%s" % (
        kind, base64.b64encode(newest.read_bytes()).decode("ascii"))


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
                         ("__NOTES__", json.dumps(NOTES)),
                         ("__NO_BOTS__", json.dumps(NO_BOTS_YET)),
                         ("__SWATCHES__", json.dumps(seat_colours())),
                         ("__LABELS__", json.dumps(seat_labels())),
                         ("__ASPECT__", "%d / %d" % wordmark_shape()),
                         ("__WORDMARK__", wordmark())):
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
    print("  seats: %s" % ", ".join(
        "%s %s" % (name, hue) for name, hue in zip(seat_labels(), seat_colours())))
    print("  wordmark: %s, %d by %d, %d bytes inlined"
          % ((newest_logo().name,) + wordmark_shape() + (len(wordmark().encode("utf-8")),)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
