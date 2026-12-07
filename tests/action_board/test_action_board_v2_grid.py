"""Guards for the nine rectangles on ui/board_v2/action_board's v2 board.

WHY THESE. The things this board can get wrong all fail the same way: a duty in the wrong
rectangle, a plate that is clipped or quietly refused, and a row of acolytes that draws nobody
are all states the page reaches without an exception, without a console line, and without looking
obviously broken.

THE BANNERS HAVE GONE OFF THIS BOARD and the rectangles carry no name at all. The art and the
face are still in the tree -- recorded, and guarded by test_action_board_v2_banners.py -- because
they may come back; nothing on the page reads them, and
`test_no_rectangle_carries_a_name_any_more` holds both halves of that.

WHAT IS COVERED ELSEWHERE AND IS NOT REPEATED HERE. geometry.py checks itself -- the canvas, the
card row, the Tithe's slack, the controls column -- and `tests/action_board/test_board_assets.py`
holds the v1 board. v2 imports v1 for every piece of data bundling, so the art walk, the
attribution gate, the seals, the cues and the beds are all guarded over there and a v2-specific
copy would be a second statement of the same rule. What v2 forked is the TEMPLATE, and what it
invented inside the template is the grid. That is what this file covers.

THE ARITHMETIC IS RUN, NOT RESTATED. `gridArea`, `gridCells` and the per-cell plate block are
sliced out of the shipped template and evaluated in node -- the idiom
`tests/test_ui_debug_duty_board.py` already uses against that page's rules file. A Python
reimplementation to assert against was the alternative and it is the worse one twice over: it
would agree with the template on the day it was written and drift silently after, and it would
reproduce any error the template already has. Slicing means the test reads the real text, so a
refactor that moves the anchors fails loudly here rather than leaving a guard that passes against
nothing.

ONE NODE RUN FOR THE WHOLE SWEEP. The three sliders crossed with the two action counts is 250
arrangements and 2000 rectangles; a process per cell would be ten thousand of them. The `sweep`
fixture runs the lot in one `node -e` and every test below reads its output.

Each test names the failure it exists to catch and how to falsify it.
"""
import base64
import hashlib
import importlib.util
import functools
import json
import math
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BOARD = ROOT / "ui" / "board_v2"
TOOL = BOARD / "action_board"
TMPL = TOOL / "action_board_v2.html.tmpl"
UPSTREAM_HOOD = ROOT / "ui" / "render" / "population_sets.py"
# Kept in the tree, drawn by nothing. See test_no_rectangle_carries_a_name_any_more.
BANNERS_DIR = BOARD / "duty_actions" / "banners"

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

def _grid_defaults() -> dict:
    """The sliders' opening values, read out of the generator rather than restated here.

    Read as TEXT rather than imported: importing the generator pulls in v1 and everything v1
    imports, for one dict. A regex over the literal is the cheaper and more honest read.

    IT NO LONGER INSISTS ON ONE LINE. It did, and the dict outgrew it the day a sixth slider was
    added -- which failed here with a message about formatting, three tests away from anything
    to do with sliders. The literal is matched across lines instead; what is actually being
    relied on is that it IS a literal, not that it fits in eighty columns.
    """
    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    m = re.search(r"^GRID_DEFAULTS\s*=\s*(\{.*?\})\s*$", src, re.M | re.S)
    assert m, "the generator no longer declares GRID_DEFAULTS as a literal"
    out = {}
    # AND `None` IS A VALUE HERE, not an absence. The words slider is an OVERRIDE -- unset means
    # the size geometry publishes, so the geometry stays the single source and the generator
    # does not keep a second copy of a number it does not own. Read as True and False are, so a
    # default of None is a default and not a slider this guard cannot see.
    for k, v in re.findall(r"\"(\w+)\":\s*(True|False|None|-?\d+)", m.group(1)):
        if v in ("True", "False", "None"):
            out[k] = {"True": True, "False": False, "None": None}[v]
        else:
            out[k] = int(v)
    return out


_D = _grid_defaults()


# AN ARRANGEMENT THAT REACHES PAST THE MODULE, FOR THE GUARDS THAT MEASURE AN OVERHANG.
#
# Three guards here prove an INSTRUMENT and not a layout: that the arrangement can be centred on
# the gap at the price of reaching into the canvas's free column, that the readout reports a right
# edge run into the building stack, and that an overhang is counted rather than cropped. Each one
# needs an arrangement that actually overhangs, and each used to get one free from the shipped
# defaults: `cols` sat at -30 and the wheel opened 27px past the module's left edge.
#
# THEN THE DEFAULT MOVED TO -85 AND THE WHEEL CAME INSIDE THE MODULE -- its left edge is +28 now,
# and its right edge 170 clear of the stack -- so three instruments lost the thing they were
# measuring and failed with nothing wrong. A slider meant to be dragged by eye is not a fixture.
#
# SO THE ARRANGEMENT IS NAMED HERE AND CHOSEN FOR THE PURPOSE. `cols` +60 overhangs by 117 and
# brings the right edge within 25 of the stack, which is the shape all three want; everything else
# is left at the opening settings, so what these guards measure is still the board's own geometry
# and not a contrivance. Measured across the slider's travel: -150 opens at +93, -85 at +28, -60 at
# +3, -40 at -17, 0 at -57, +60 at -117.
def _grid_overhanging() -> dict:
    return dict(_grid_defaults(), cols=60)

# THE SLIDERS' FULL TRAVEL, AND BOTH ENDS OF IT. Every overflow this file exists to catch was
# found at an END rather than in the middle: the plate hung out of the box at size 40, and
# Ordination landed at x -12 at the opening default of edge 40. The rest are the opening
# defaults and two odd numbers, because an arrangement that only works on multiples of ten works
# by luck. `test_the_sweep_covers_the_sliders_the_page_actually_offers` holds these against the
# <input> elements, so widening a slider cannot quietly leave half of it unswept.
#
# THE DEFAULTS ARE READ RATHER THAN TYPED, and they were typed until the day all six moved at
# once. Two guards here assert things about the board AT ITS DEFAULTS -- the state anybody
# opening the page sees -- and they find that row by matching the four numbers; typed in, they
# went stale the moment the defaults changed and both failed with "the sweep does not cover the
# opening defaults", which is a true sentence that says nothing about what had actually been
# done. Derived, a default can move without this file knowing.
GAPS = tuple(sorted({0, 1, 73, 150, _D["gap"]}))
DISPS = tuple(sorted({0, 1, 97, 150, _D["disp"]}))
SIZES = tuple(sorted({40, 62, 100, 160, _D["size"]}))
# The height slider only goes UP from the 2:1 rectangle, so 100 is its floor and
# every claim about 2:1 is a claim about that one value.
HEIGHTS = tuple(sorted({100, 175, 250, _D["height"]}))
# THE COLUMN PULL, AT ITS ENDS, AT REST, AND WHERE IT OPENS. It moves rectangles, so it cannot be
# excused from the sweep the way the two figure sliders are -- but it is a plain horizontal shift
# applied after everything is sized, so those four are the only interesting values. Four rather
# than five of each, because every value here multiplies nine thousand rectangles.
#
# ZERO IS IN THE LIST WHATEVER THE DEFAULT IS, and it is not there because it used to be the
# default. It is the RESTING position: three guards measure the pull by comparing an arrangement
# against the same arrangement with the pull off, and two more make claims about the gap and the
# fit that are only true with it off. The day the board opened on -30 instead of 0, a list of
# "the ends and the default" quietly dropped the one value all five of them need.
COLS = tuple(sorted({-150, 0, 150, _D["cols"]}))
# THE DIVIDER SLIDER, AND IT COSTS THE SWEEP NOTHING. `divide` moves one line and touches neither
# the grid nor the frame nor the marks, so it is not a sixth dimension multiplying 9,000
# rectangles by five -- every rectangle is simply asked for its divider at each of these, inside
# the row it already produced. Both ends are covered, because both ends are where this board's
# overflows have always been.
NACTS = (1, 2)




def _tithe_keys() -> tuple:
    """The four resource keys the board can inline.

    ONE OF THEM IS A NAME, NOT A STRING. TITHE_KEYS reads
    `("wheat", "stone", "silver", TITHE_WILD)`, so stripping quotes off each entry yields the
    identifier `TITHE_WILD` where the key should be -- and every guard comparing against it then
    compares against a word that is not a resource. Resolved here rather than worked around at
    each call site.
    """
    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    m = re.search(r"^TITHE_KEYS\s*=\s*\((.*?)\)\s*$", src, re.M)
    assert m, "the generator no longer declares TITHE_KEYS on one line"
    w = re.search(r'^TITHE_WILD = "(\w+)"', src, re.M)
    assert w, "the generator no longer names the wildcard"
    out = []
    for part in m.group(1).split(","):
        part = part.strip()
        if not part:
            continue
        out.append(w.group(1) if part == "TITHE_WILD" else part.strip('"'))
    return tuple(out)


def _load(name: str, where: pathlib.Path = TOOL):
    spec = importlib.util.spec_from_file_location("_abv2g_" + name, where / (name + ".py"))
    if spec is None or spec.loader is None:                       # pragma: no cover
        pytest.skip("cannot import %s" % name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    sys.path.insert(0, str(where))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(where))
    return mod


@pytest.fixture(scope="module")
def geo():
    return _load("geometry")


@pytest.fixture(scope="module")
def hood():
    return _load("hood")


@pytest.fixture(scope="module")
def tmpl():
    return TMPL.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def gen():
    """The v2 generator as a MODULE, not as text.

    Most guards here read this file as a string, because what they are checking is how it is
    written. The open-effect rules are different: the stagger and the clip's length are
    arithmetic, and arithmetic is checked by running it. Reading `OPEN_STEPS` out of the source
    and adding the numbers up here would be this file doing the generator's sum and agreeing
    with itself.
    """
    return _load("generate_action_board_v2")


# ---------------------------------------------------------------- reading the template


def _hood_of(gen):
    """The figure table the page is actually handed, whichever figure is in the build.

    There are two -- the procedural hood and the drawn friar -- and they publish the same shape.
    The friar needs its overlay to build a dict at all, which only the generator can produce, so
    this falls back to the hood's: the colour table and the seat order are the hood's in both
    cases, because friar.py reads them from there rather than keeping a second copy.
    """
    import importlib
    return importlib.import_module("hood").as_dict()


# READ ONCE PER QUESTION, NOT ONCE PER ASKING.
#
# These four pull a declaration, a function, the comment-free code or a CSS rule out of the
# template. They are pure: the same text and the same name always give the same answer, and they
# change nothing. Guards call them in loops -- once per sweep row, once per recording, and the
# recording-driven ones rebuild a prelude of twenty or thirty functions every time round -- so
# this file was running 28,000 regular expressions over 300 KB of template per run and spending
# 16 of its 28 seconds doing it.
#
# KEYED ON THE TEXT, NOT ON A PATH, which is what makes the cache safe here: the mutation harness
# rewrites the template between runs and a rewritten template is a different string, so it gets a
# fresh parse rather than the last run's answer. Python hashes a string once and keeps it, so the
# lookup after the first call costs nothing.
#
# AND _rule RETURNS A COPY, because it answers with a dict: handing the same one to two callers
# would let either edit what the other sees. The other three answer with strings, which cannot be
# edited in place.
@functools.lru_cache(maxsize=None)
def _decl(text: str, name: str) -> str:
    """The right-hand side of a top-level `var NAME = ...;` in the template.

    Anchored on the declaration rather than on a line number, and it raises rather than returning
    a default: a guard that silently found nothing to check is the thing these tests are for.
    """
    m = re.search(r"^var %s\s*=\s*(.*?);\s*$" % re.escape(name), text, re.M | re.S)
    assert m, "the template has no top-level `var %s =` to read" % name
    return m.group(1).strip()


def _tmpl_text() -> str:
    """The template's own text, for a guard that already has `geo` and wants the page too."""
    return TMPL.read_text(encoding="utf-8")


def _board_rule(text: str) -> str:
    """The stylesheet's own `#board{...}` rule, so a guard can ask what the board declares.

    Anchored on the selector at the start of a line, because `#board > *` and `#board .iplate`
    are different rules with different jobs and a guard that caught any of them would pass on
    the wrong one.
    """
    m = re.search(r"^#board\{(.*?)\}", text, re.M | re.S)
    assert m, "the stylesheet has no `#board{...}` rule to read"
    return m.group(1)


@functools.lru_cache(maxsize=None)
def _building_rows():
    """The stack as the generator hands it to the page, read through the generator itself.

    NOT THE RECORDING AND NOT THE CATALOGUE. A guard that read either would be asking about a
    file; what the page draws is what building_stack() made of the two of them, including the
    filter that drops buildings the market never dealt.
    """
    return tuple(_load("generate_action_board_v2").building_stack()["rows"])


@functools.lru_cache(maxsize=None)
def _canvas_check():
    """The tool that owns the list of canvases the module has to fit inside."""
    return _load("generate_canvas_check", where=TOOL.parent / "canvas_check")


def _decl_tmpl(name: str) -> str:
    """The right-hand side of a top-level `var NAME = ...;` in the template, read from disk.

    The `tmpl` fixture holds the same text. This exists for the sweep-driven guards, which take
    the arrangement rather than the source and would otherwise grow a second parameter apiece
    just to read one constant -- and a constant typed into this file instead would be the second
    copy these tests exist to prevent.
    """
    return _decl(TMPL.read_text(encoding="utf-8"), name)


@functools.lru_cache(maxsize=None)
def _function(text: str, name: str) -> str:
    """One whole `function NAME(...){...}` from the template, by matching its braces."""
    head = "function %s(" % name
    assert text.count(head) == 1, "%s is declared %d times" % (name, text.count(head))
    i = text.index(head)
    j = text.index("{", i)
    depth = 0
    while True:
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    return text[i:j + 1]


@functools.lru_cache(maxsize=None)
def _code(text: str) -> str:
    """The same JavaScript with its whole-line `//` comments dropped.

    THIS FILE HAS TRIPPED ON ITS OWN PROSE FOUR TIMES. The comments on this board name variables,
    selectors and settings freely -- the plate block explains itself by talking about "the bare
    cell" -- so any guard that asks whether a word appears in a function has to ask about the
    CODE. Searching for a code form such as `GRID.bare` rather than a bare word is the other half
    of the same discipline, and both are used together below.
    """
    return "\n".join(ln for ln in text.split("\n") if not ln.strip().startswith("//"))


@functools.lru_cache(maxsize=None)
def _opening_deal_cached():
    """The deal the board opens on: the plain recording's, read by the build's own deal_of().

    THE RING IS NOT THIS FILE'S TO WRITE DOWN ANY MORE. It was V2_TITHE, a tuple in the generator,
    and several guards here read it to know which tile carried what. pilgrim/setup/generator.py
    deals it and every sow recording carries the result, so the guards ask the file -- through the
    build's own reader, not a second parse of the JSON, because a guard with its own parse would
    agree with itself about a malformed deal the build would have refused.
    """
    gen = _load("generate_action_board_v2")
    rec = gen.sow_offers()[0]
    return gen.deal_of(rec, "the opening recording"), tuple(
        (t["position_name"], t["duty"], t["tithe"]) for t in rec["duty_tiles"])


def _opening_deal() -> tuple:
    """A copy of it, so a caller editing what it got cannot change what the next one reads."""
    deal, tiles = _opening_deal_cached()
    return ({"duty": dict(deal["duty"]), "tithe": dict(deal["tithe"])},
            [{"position": i + 1, "position_name": f, "duty": d, "tithe": c}
             for i, (f, d, c) in enumerate(tiles)])


def _dealt_ring() -> dict:
    """Which resource each DUTY is standing on in the opening deal, keyed by slug.

    A CONVENIENCE AND NOT A FACT ABOUT DUTIES. The counter belongs to the tile; this is the
    answer for the one deal the board opens on, for guards that ask about seats and pools rather
    than about placement.
    """
    deal, _tiles = _opening_deal()
    return {slug: deal["tithe"][face] for face, slug in deal["duty"].items()}


def _py_code(text: str) -> str:
    """The same Python with its whole-line `#` comments dropped.

    THE JAVASCRIPT SIDE HAS HAD `_code` FOR FIVE OF THESE AND THE PYTHON SIDE JUST EARNED ONE. A
    guard asking whether the generator still pairs a resource with a duty tripped on the paragraph
    explaining that it no longer does -- the comment names the constant it replaced, as it should,
    and the search found the word. Same fault, same remedy: ask the CODE.
    """
    return "\n".join(ln for ln in text.split("\n") if not ln.strip().startswith("#"))


@functools.lru_cache(maxsize=None)
def _deal_prelude() -> str:
    """The deal, the ring and the two lookups that read them, for every harness in this file.

    THIRTY-THREE PRELUDES NEEDED THIS AND ONE PLACE HAS IT. Which duty stands on which tile used
    to be geometry's -- a `clock` on each duty -- so a harness that sliced `sowSlug` or `titheAt`
    out of the page got the pairing for free from the `var GEO` it was already declaring. The
    pairing is dealt now, read off the recording, and those functions ask the deal for it. Adding
    four lines to every prelude by hand would have been thirty-three chances to add three.

    THE OPENING DEAL, WHICH IS WHAT THE BOARD OPENS ON. A harness that cares which deal it is
    driving declares its own `DEAL` after this and wins, because that is what a later `var`
    assignment does -- which is how the guard that drives two deals of the same eight duties
    works.

    NOT GEO. Most preludes here declare their own `var GEO` with exactly the keys they need, and a
    second one would silently replace it. So the ring is `RING_FACES`, which is what the page calls
    it, and nothing here touches GEO at all.
    """
    tmpl = _tmpl_text()
    _deal, tiles = _opening_deal()
    return "\n".join([
        "var RING_FACES = %s;" % json.dumps(list(_load("geometry").COMPASS)),
        _function(tmpl, "dealFrom"),
        _function(tmpl, "dutyAtFace"),
        _function(tmpl, "faceOfDuty"),
        "var DEAL = dealFrom({duty_tiles: %s});" % json.dumps(tiles),
    ])


def _node(prelude: str, expression: str):
    """One expression, against a prelude of the template's own code, in node.

    The deal goes in front of every one of them -- see _deal_prelude.
    """
    script = "%s\n%s\nprocess.stdout.write(JSON.stringify(%s));\n" % (
        _deal_prelude(), prelude, expression)
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)




@pytest.fixture(scope="module")
def sweep(tmpl, geo):
    """Every arrangement, worked out by the template's own arithmetic, in one node run.

    Returns a list of dicts, one per (gap, edge, size, actions, cell): the cell `gridCells()`
    produced, and -- for the eight non-centre cells -- the plate and figure-row numbers the
    shipped block derives from it.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    script = "\n".join([
        "var GEO = %s;" % json.dumps(geo.as_dict()),
        # Read off the template rather than typed, so a board that re-lifts its card row is
        # measured the way it actually draws instead of the way this file remembers.
        "var TOP_GAP = %s;" % _decl(tmpl, "TOP_GAP"),
        "var LIFT = %s;" % _decl(tmpl, "LIFT"),
        "var CELL_BORDER = %s;" % _decl(tmpl, "CELL_BORDER"),
        "var PLATE_DROP = %s;" % _decl(tmpl, "PLATE_DROP"),
        # `merch` AT ITS DEFAULT THROUGH THE WHOLE SWEEP. It scales the marker and nothing
        # else, which is one short guard of its own below; running it as a sixth dimension would
        # multiply 18,000 rectangles by however many sizes were tried, to re-answer a question
        # that does not interact with any of the five.
        # THE DIMENSIONS THIS SWEEP DOES NOT VARY ARE HELD AT THE BOARD'S OWN DEFAULTS, and
        # `merch` was the only one that was. The other three were simply absent, which is not
        # the same as "not varied": `icon`, `fig` and `bare` are read by the plate block, so an
        # absent one arrives as undefined and the arithmetic downstream of it is NaN. That cost
        # nothing while the rectangles were wide enough to take a different branch, and the
        # moment the wheel was centred on the cards -- 1004 of area where there had been 1174 --
        # every plate in the sweep reported itself as not drawn while the page drew fifteen.
        # `bare` IS NOT ONE OF THEM. It is not a dimension held at a default, it is a switch that
        # takes the art off the rectangles, and holding it at the board's own `true` left the
        # sweep with no wagon to measure at all.
        "var GRID = {gap: 0, disp: 0, size: 100, height: 100, cols: 0,"
        " merch: %d, icon: %d, fig: %d};"
        % (_grid_defaults()["merch"], _grid_defaults()["icon"], _grid_defaults()["fig"]),
        "var PLATES_DROPPED = 0;",
        "var PLATE_H = 0;",
        "var CITY_RISE = %s;" % _decl(tmpl, "CITY_RISE"),
        _function(tmpl, "gridArea"),
        _function(tmpl, "gridCells"),
        # The plate block, verbatim, wrapped so it can be called per rectangle.
        "var PLATE_BORDER = %s;" % _decl(tmpl, "PLATE_BORDER"),
        "var DUTIES = %s;" % json.dumps({"a": {"actions": 1}, "b": {"actions": 2}}),
        _function(tmpl, "mostActions"),
        _function(tmpl, "plateHeight"),
        _function(tmpl, "plateFor"),
        "var LINE_MIN_GAP = %s;" % _decl(tmpl, "LINE_MIN_GAP"),
        _function(tmpl, "slotsFor"),
        _function(tmpl, "inkAt"),
        # markAt and titheMarkAt ask iconScale() for the icon slider, so it travels with
        # them: a prelude that slices a function without what it calls fails in node with
        # a ReferenceError and takes the whole fixture -- and 38 tests -- down with it.
        _function(tmpl, "iconScale"),
        _function(tmpl, "plateHang"),
        _function(tmpl, "cellRect"),
        _function(tmpl, "plateInset"),
        _function(tmpl, "markAt"),
        _function(tmpl, "titheMarkAt"),
        # THE PICTURE IS STUBBED AND ITS SHAPE IS NOT. The aspect is the only thing about the
        # drawing that reaches the arithmetic: the wagon is sized to its frame's column and its
        # HEIGHT follows the file, so a stub carries everything the placement depends on.
        #
        # LANDSCAPE NOW, AND STILL NOT 1. It was 1.5 while the merchant was a standing figure in
        # a slot; it is a wagon in a column and the real drawing is 0.8431 high per wide. 0.75
        # rather than 1 for the reason 1.5 was: an aspect of 1 makes "the height follows the
        # drawing" true by accident and a page that had dropped the term would pass. Deliberately
        # not the drawing's own number, because it is a stub and not a second copy of a measured
        # fact.
        "var MERCHANT = {h: 0.75, src: \"\"};",
        "var FRAME_GAP = %s;" % _decl(tmpl, "FRAME_GAP"),
        "var WAGON_INSET = %s;" % _decl(tmpl, "WAGON_INSET"),
        _function(tmpl, "merchantTileBox"),
        _function(tmpl, "placeFor"),
        # Flattened, so the tests below read one dict per rectangle rather than a nest.
        #
        # BOTH ANSWERS TO THE TITHE QUESTION, FROM ONE ROW. placeFor is asked twice -- once as a
        # duty that takes a resource and once as Taxation, which does not -- so the guards can
        # hold the geometry of the frame and the fact that Taxation never gets one without the
        # sweep growing a sixth dimension and doubling to 18,000 rectangles.
        "function placed(r, nAct){",
        "  var L = placeFor(r, nAct, true), P = L.p;",
        "  var N = placeFor(r, nAct, false);",
        "  return {sz: P.sz, rowW: P.rowW, plateX: L.x, plateY: L.y,",
        # `plateW` is what is DRAWN and `rowBox` is what the marks NEED -- two questions since the
        # frame started spanning its rectangle, and the tests below are careful about which one
        # they are asking.
        "          plateW: L.has ? L.width : 0, plateH: L.has ? P.height : 0,",
        "          fullH: P.height, fullW: L.width, hasPlate: L.has,",
        "          rowBox: P.rowBox, fullRow: P.fullRow,",
        "          igap: P.igap, ip: P.ip, mg: P.mg, g: P.g, most: P.most,",
        "          widths: P.line.w, at: P.line.at, band: P.line.band, box: P.line.box,",
        "          seats: L.seats,",
        "          marks: (function(){ var a = []; for (var k = 0; k < nAct; k++)",
        "                              a.push(markAt(P, k)); return a; })(),",
        "          hasTithe: L.hasTithe, titheWhenNoneIsDealt: N.hasTithe,",
        "          titheMark: L.titheMark,",
        # BOTH MERCHANTS FROM THE SAME ROW, for the reason both tithe answers come from it: the
        # one that stands between a frame and a resource, and the one Taxation puts on the other
        # side of its frame because it has no resource to stand beside.
        "          merchant: L.merchant, merchantAsTaxation: N.merchant,",
        # THE TWO FRAMES, so the guards can ask whether the row is still halved and whether the
        # resource sits in the middle of the second one. frameW is what is DRAWN; rowBox above
        # is still what the marks NEED, and the refusal is measured against that.
        "          frameW: L.frameW, titheFrame: L.titheFrame,",
        "          innerW: P.innerW, innerH: P.innerH, hang: plateHang(),",
        "          figLeft: L.figLeft, figRight: L.figRight};",
        "}",
        "var GAPS = %s, DISPS = %s, SIZES = %s, HEIGHTS = %s, COLS = %s, NACTS = %s;" % (
            json.dumps(list(GAPS)), json.dumps(list(DISPS)), json.dumps(list(SIZES)),
            json.dumps(list(HEIGHTS)), json.dumps(list(COLS)), json.dumps(list(NACTS))),
        "var out = [];",
        "GAPS.forEach(function(gap){ DISPS.forEach(function(disp){",
        "  SIZES.forEach(function(size){ HEIGHTS.forEach(function(height){",
        "  COLS.forEach(function(cols){",
        "    GRID = {gap: gap, disp: disp, size: size, height: height, cols: cols,",
        "            merch: %d};" % _grid_defaults()["merch"],
        "    var area = gridArea(), cells = gridCells();",
        "    NACTS.forEach(function(n){",
        "      cells.forEach(function(c){",
        "        var row = {gap: gap, disp: disp, size: size, height: height, cols: cols,",
        "                   nAct: n, area: area, cell: c, centre: c.centre};",
        # The rounding is the template's own: drawGrid() rounds the rectangle before anything
        # inside it is measured, so the plate is worked out against the integers the page uses.
        "        if (!c.centre){",
        "          var r = cellRect(c);",
        "          row.r = r; row.plate = placed(r, n);",
        "        }",
        "        out.push(row);",
        "      });",
        "    });",
        "  });",
        "  }); });",
        "}); });",
        "process.stdout.write(JSON.stringify(out));",
    ])
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, (
        "the template's own grid arithmetic would not run:\n%s" % done.stderr[-3000:])
    rows = json.loads(done.stdout)
    assert len(rows) == (len(GAPS) * len(DISPS) * len(SIZES) * len(HEIGHTS) * len(COLS)
                         * len(NACTS) * 9), (
        "the sweep produced %d rectangles" % len(rows))
    return rows


# THE BOARD'S OWN HEIGHT, which two guards now measure the wheel against because the wheel is
# pinned to its bottom edge rather than centred in the area above it.
def _canvas_height() -> float:
    import importlib.util as _il

    spec = _il.spec_from_file_location("_abv2geo", TOOL / "geometry.py")
    mod = _il.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return float(mod.as_dict()["canvas"]["height"])


GEO_CANVAS_H = _canvas_height()


def PLATE_DROP_OF(text: str) -> float:
    """How far the icon plate hangs below the bottom line, read off the page rather than typed."""
    return float(_decl(text, "PLATE_DROP"))


def _tag(row):
    at = "cell (col %d, row %d)" % (row["cell"]["col"], row["cell"]["row"])
    return "gap %d, edge %d, size %d, height %d, cols %d, %d action(s), %s" % (
        row["gap"], row["disp"], row["size"], row["height"], row["cols"], row["nAct"], at)


def _arrangements(rows):
    """One entry per (gap, edge, size, height, cols): its area and nine cells, actions collapsed.

    The cells do not depend on the action count, so the tests about the GRID walk this and the
    tests about the plate walk the rows.

    THE COLUMN PULL IS PART OF THE KEY and was left out of it for one run. Without it the three
    pulls collapsed into one entry carrying twenty-seven cells, and every test that looks up an
    arrangement and expects nine got a jumble of three different ones -- which showed up as
    rectangles 150px apart at a gap of zero, a true statement about cells that were never in the
    same arrangement.
    """
    seen = {}
    for row in rows:
        if row["nAct"] != NACTS[0]:
            continue
        key = (row["gap"], row["disp"], row["size"], row["height"], row["cols"])
        e = seen.setdefault(key, {"area": row["area"], "cells": [],
                                  "hang": row["cell"]["hang"]})
        e["cells"].append(row["cell"])
    return seen


# ---------------------------------------------------------------- which duty lands where


def test_the_ring_names_the_eight_faces_geometry_names(tmpl, geo):
    """A renamed face would put every duty in the wrong rectangle, or in none at all.

    `drawGrid` finds a duty by `byFace[RING_FACES[ring]]` and SILENTLY RETURNS when the lookup
    misses -- which is correct for the centre and catastrophic for anything else: rename `east` to
    `East` in geometry and this board draws seven rectangles, with no error anywhere. The names
    are a copy of geometry's COMPASS, so the copy is held against the original.

    Falsify: reorder or rename one entry of RING_FACES in the template.
    """
    # THE RING IS DERIVED RATHER THAN WRITTEN, which is stronger than the two agreeing. This used
    # to read the page's own eight names and compare them with geometry's; the page maps them off
    # geometry's `faces` payload now, so there is no second list that could disagree -- and the
    # deal reaches the drawing through these names, so a list that had drifted would put duties on
    # tiles nobody draws.
    assert _decl(tmpl, "RING_FACES") == "GEO.faces.map(function(f){ return f.face; })", (
        "the page writes its ring out again rather than reading geometry's: %s"
        % _decl(tmpl, "RING_FACES"))
    published = [f["face"] for f in geo.as_dict()["faces"]]
    assert published == list(geo.COMPASS), (
        "geometry publishes the faces as %s and its COMPASS is %s" % (published, geo.COMPASS))
    assert [f["clock"] for f in geo.as_dict()["faces"]] == [i * 45 for i in range(8)], (
        "the faces are not published at 45 degrees apart clockwise from north: %s"
        % geo.as_dict()["faces"])


def test_every_face_in_the_ring_is_a_face_some_duty_stands_on(tmpl, geo):
    """The lookup that misses is the one that draws nothing, so no slot may go unclaimed.

    This is the other half of the test above: agreeing with COMPASS is not enough on its own,
    because COMPASS could gain a ninth name and the ring would still agree with it while one
    rectangle went empty. Eight faces, eight duties, eight distinct cells, one each.

    Falsify: drop a duty from geometry's DUTIES, or name the same cell twice in RING_ORDER.
    """
    faces = [f["face"] for f in geo.as_dict()["faces"]]
    order = json.loads(_decl(tmpl, "RING_ORDER"))
    assert len(faces) == len(order) == 8, (
        "the ring is %d faces against %d cells" % (len(faces), len(order)))
    # AND IT IS THE DEAL THAT PUTS A DUTY ON EACH, not a clock angle on each duty. This read the
    # faces off the duties' own angles, which was the default pairing; the pairing is the engine's
    # and a face with nothing dealt to it is a rectangle with no duty in it.
    deal, _tiles = _opening_deal()
    assert sorted(deal["duty"]) == sorted(faces), (
        "the deal places duties on %s and the ring draws %s"
        % (sorted(deal["duty"]), sorted(faces)))
    assert len({tuple(c) for c in order}) == 8, "two ring slots name the same cell: %s" % order


def test_each_duty_lands_in_the_cell_its_clock_angle_points_at(tmpl, geo):
    """CLERICAL AT 0 DEGREES BELONGS AT THE TOP, and nothing but this says so.

    The ring is a literal pair of lists while the duties are placed by clock angle, so the two can
    disagree completely and the board still draws nine tidy rectangles with eight names on them.
    Give Alms and Ordination swapped is a correct-LOOKING board that is wrong, and the only way to
    notice is to remember which way round the wheel used to go.

    So the expected cell is DERIVED from the angle rather than restated: a compass bearing is a
    direction, and on a 3x3 grid the cell in that direction is the one the unit vector rounds to.
    0 degrees is north is up is row 0; 90 is east is right is col 2. A restatement of RING_ORDER
    would agree with a swapped RING_ORDER for the same reason it was wrong.

    Falsify: swap any two entries of RING_ORDER in the template.
    """
    # ASKED OF THE FACE, NOT OF THE DUTY. The angle belongs to the tile and the duty is dealt onto
    # it, so "Clerical stands at 0 degrees" is no longer a fact about Clerical -- it is a fact
    # about north, and it is north that has to land in the cell the angle points at. Which duty is
    # there changes with the deal; where north is drawn does not.
    published = geo.as_dict()["faces"]
    order = json.loads(_decl(tmpl, "RING_ORDER"))
    where = dict(zip([f["face"] for f in published], [tuple(c) for c in order]))

    for f in published:
        th = math.radians(f["clock"])
        want = (1 + round(math.sin(th)), 1 - round(math.cos(th)))
        got = where[f["face"]]
        assert got == want, (
            "%s stands at %d degrees, which points at cell (col %d, row %d), but the ring puts it "
            "at (col %d, row %d)" % (f["face"], f["clock"], want[0], want[1], got[0], got[1]))


def test_the_centre_is_not_in_the_ring(tmpl):
    """The City is the ninth rectangle and it is not a duty, so the ring must not claim it.

    If (1,1) appeared in RING_ORDER a duty would be looked up for the centre cell. `drawGrid`
    returns before the ring lookup for the centre, so the entry would sit there unused and shift
    nothing -- until someone moved that early return, and then eight duties would become seven
    with one of them drawn on top of the City's title.

    Falsify: add [1,1] to RING_ORDER.
    """
    order = [tuple(c) for c in json.loads(_decl(tmpl, "RING_ORDER"))]
    assert (1, 1) not in order, "the ring claims the centre cell, which is the City's"


# ---------------------------------------------------------------- the grid itself


@needs_node
def test_the_nine_rectangles_are_always_two_to_one(sweep):
    """The aspect IS the design question this fork was made to answer, at every OTHER slider
    setting. The height slider exists to depart from it deliberately, so 2:1 is a claim about
    height 100 -- which is where the board opens and where the other three sliders are judged.

    A rectangle that is 2.03:1 at one end of the size slider looks like nothing at all and means
    the inscribe is wrong -- which would be read off the page as a design finding rather than as a
    bug in the page.

    Falsify: change `var rh = rw / 2` to `rw / 2.05`.
    """
    rise = float(_decl_tmpl("CITY_RISE"))
    seen_city = 0
    for row in sweep:
        c = row["cell"]
        assert c["width"] > 0 and c["height"] > 0, (
            "%s: the rectangle came out %g x %g" % (_tag(row), c["width"], c["height"]))
        if row["height"] != 100:
            continue                       # the height slider's business; see below
        # AND THE CITY IS TALLER ON PURPOSE, BY A FIXED AMOUNT. It is the one rectangle that is
        # not 2:1, because it is the one rectangle whose depth is not a function of what a turn
        # puts on a tile -- every acolyte recalled from a duty goes there. Subtracting the rise
        # asks the same question of it as of the other eight: is the SHAPE the fork is about
        # still being drawn underneath.
        want = c["height"] - (rise if row["centre"] else 0)
        if row["centre"]:
            seen_city += 1
        assert abs(c["width"] / want - 2.0) < 1e-9, (
            "%s: the rectangle is %g x %g, which is %.4f:1"
            % (_tag(row), c["width"], want, c["width"] / want))
    assert seen_city, "the sweep never looked at the middle rectangle"


def test_the_sweep_covers_the_sliders_the_page_actually_offers(tmpl):
    """A sweep that stops short of a slider's end is a guard with a blind spot at the one place
    every overflow in this board has turned up.

    So the ends are read off the <input> elements and held against the lists above. Widening a
    slider without widening the sweep fails here, with the number to change.

    Falsify: change any slider's `max` in the template.
    """
    swept = {"rGap": GAPS, "rDisp": DISPS, "rSize": SIZES, "rHeight": HEIGHTS, "rCols": COLS}
    # A SLIDER THE SWEEP DOES NOT NEED, AND WHY. The sweep measures RECTANGLES -- where they
    # land and how big they are -- and this one does not move any: it scales the acolytes
    # standing in them and the grid is identical at either end of it. Named here rather than
    # left out, so a slider that joins the page has to be accounted for in one place or the
    # other instead of quietly falling outside both.
    not_swept = {"rWord": "sets the type size for the words in the buildings region -- the "
                          "card's round and the frame's three lines -- and no rectangle moves. "
                          "What it CAN do is push the frame's words past its bottom edge, which "
                          "is a different failure from anything the sweep measures and has a "
                          "guard of its own: "
                          "test_a_word_size_that_would_be_cut_off_is_counted_and_said",
                 "rFig": "scales the acolytes; no rectangle moves",
                 "rMerch": "scales the merchant on the duty line; no rectangle moves, and "
                           "nothing else on the line is placed from it",
                 "rIcon": "scales the duty marks and the tile's resource; no rectangle and no "
                          "SLOT moves, because the scale goes into inkAt(), which centres the ink "
                          "in a slot whose middle does not mention it -- "
                          "test_the_icon_slider_resizes_without_moving_anything runs that rather "
                          "than taking it on trust, which is what earns the place on this list"}
    offered = set(re.findall(r"<input type=range id=(\w+)", tmpl))
    unaccounted = sorted(offered - set(swept) - set(not_swept))
    assert not unaccounted, (
        "the page offers %s and this guard has never heard of %s. Add it to the sweep, or to "
        "not_swept with the reason it does not belong there -- a slider in neither is the blind "
        "spot this test exists to stop."
        % (", ".join(unaccounted), "it" if len(unaccounted) == 1 else "them"))
    for ident, values in swept.items():
        m = re.search(r"<input type=range id=%s min=(-?\d+) max=(-?\d+)" % ident, tmpl)
        assert m, "the template has no `<input type=range id=%s min=.. max=..>`" % ident
        lo, hi = int(m.group(1)), int(m.group(2))
        assert min(values) == lo and max(values) == hi, (
            "%s runs %d to %d and the sweep covers %d to %d"
            % (ident, lo, hi, min(values), max(values)))


def test_every_slider_on_the_page_is_actually_listened_to(tmpl):
    """A slider nobody subscribed moves and the board does nothing.

    THIS IS NOT HYPOTHETICAL. The acolyte slider was added with its markup, its default, its
    readout and its arithmetic all correct, and without the one line that subscribes it -- so it
    dragged smoothly from end to end and changed nothing at all. There is no error, no console
    line and no visual clue; the control simply does not work, which is indistinguishable from a
    control whose effect you have not understood yet.

    IT FOLLOWS THE VARIABLE RATHER THAN THE ID, because wireGrid looks each one up into a short
    local -- `rf` for `rFig` -- and it is that local the listener is attached to. Checking for
    the id in an addEventListener call would pass for a slider that is looked up and dropped.

    Falsify: delete any `rX.addEventListener("input", apply)` from wireGrid.
    """
    wire = _code(_function(tmpl, "wireGrid"))
    looked_up = dict(re.findall(r'var\s+(\w+)\s*=\s*document\.getElementById\("(\w+)"\)',
                                wire))
    for ident in sorted(re.findall(r"<input type=range id=(\w+)", tmpl)):
        local = [v for v, i in looked_up.items() if i == ident]
        assert local, ("wireGrid never looks %s up, so nothing can be listening to it" % ident)
        assert len(local) == 1, "%s is read into %s" % (ident, ", ".join(local))
        call = '%s.addEventListener("input", apply)' % local[0]
        assert call in wire, (
            "%s is read into `%s` and `%s` is never subscribed. The slider will drag and the "
            "board will not move." % (ident, local[0], call))


@needs_node
def test_nothing_is_displaced_out_of_the_grid_area(sweep):
    """ORDINATION LANDED AT X -12 AND CONSTRUCT RAN 17PX PAST THE BOTTOM, cut by overflow:hidden.

    This is the bug the standalone lab did not have, because the lab had margin around its stage
    to draw the overflow in. The board does not: #board is overflow:hidden, so a displaced
    rectangle is quietly cropped and reads as a rectangle of a different size -- and it happened
    at the OPENING DEFAULTS, which is how it shipped for one round.

    Up to size 100 the whole arrangement, displacement included, must sit inside the grid area.
    Above 100 it is deliberately allowed past the margins, which is the next test's business.

    Falsify: inset by the displacement after sizing instead of before, i.e. use `w.width` and
    `w.height` in place of `avW` and `avH`.
    """
    for row in sweep:
        if row["size"] > 100:
            continue
        # AND THE COLUMN PULL IS ALLOWED OUT, ONE WAY. Pulled IN -- the direction it exists for --
        # the outer columns move towards the middle and the arrangement can only get narrower, so
        # the claim still has to hold and is still checked. Pushed OUT it is the size slider's
        # bargain over again: asking for wider and silently being refused is worse than asking
        # and seeing it, and the readout reports the overflow. Unlike the EDGE slider, this one
        # is applied AFTER the rectangles are sized, which is the whole reason it does not shrink
        # them -- and the price of that is exactly this.
        if row["cols"] > 0:
            continue
        # THE LEFT EDGE IS NO LONGER THE AREA'S, AND THE CLAIM IS NOW ABOUT WIDTH. The wheel is
        # centred on the gap between the two cards while the area reaches past them to the
        # building stack, so the arrangement sits left of the area on purpose -- 27px at the
        # opening settings, into the canvas's free column, which a player sees as board. What
        # the displacement must still never do is make the arrangement WIDER than the area it
        # was sized in: insetting after sizing instead of before is the fault this guard was
        # written for, and it is what put Ordination at x -12 and cropped it.
        box, c = row["area"], row["cell"]
        assert c["width"] <= box["width"] + 1e-9, (
            "%s: a rectangle is %g wide inside an area of %g"
            % (_tag(row), c["width"], box["width"]))
        # THE TOP IS A CLAIM AT HEIGHT 100 ONLY. The height slider grows the rectangles upward
        # on purpose and is allowed to take them past the area -- that is the trade it makes to
        # keep every bottom edge where it was, and the readout reports it in amber. Everything
        # else about the box still has to stay inside.

        assert c["x"] + c["width"] <= box["x"] + box["width"] + 1e-9, (
            "%s: reaches x %g, past %g"
            % (_tag(row), c["x"] + c["width"], box["x"] + box["width"]))
        # AND DOWN, THE AREA IS NO LONGER THE TEST. The wheel is pinned to the bottom margin
        # now, not centred in the area, so where its top lands is whatever the arrangement's own
        # height makes it -- and the top row is allowed above the area, which is what pinning
        # the other end means. What must still hold is the pin itself, and that is the next
        # guard's business.
        assert c["y"] + c["height"] <= GEO_CANVAS_H + 1e-9, (
            "%s: reaches y %g, past the bottom of the board"
            % (_tag(row), c["y"] + c["height"]))


@needs_node
@pytest.mark.xfail(strict=True, reason="the size slider runs off the canvas above 104; see below")
def test_the_block_stays_on_the_canvas_at_every_setting(sweep, geo):
    """KNOWN FAILURE, RECORDED RATHER THAN EXCLUDED. The size slider's top half is off the board.

    Above 100 the block is deliberately allowed past the MARGINS, and the argument for that is
    that asking for bigger and silently being refused is worse than asking for bigger and seeing
    it. That argument only holds while you can see it. Past the CANVAS there is nothing to see:
    #board is overflow:hidden, so the rectangles are cropped and what the slider does from there
    on is shave the left and right columns.

    Measured on the shipped page, at the moment this was written:

        gap   0, edge   0   leaves the canvas at size 105; 174px off at 130, 375px at 160
        gap   0, edge  40   leaves the canvas at size 105; 162px off at 130, 351px at 160
        gap  20, edge  40   leaves the canvas at size 105; 156px off at 130, 339px at 160
        gap 150, edge 150   leaves the canvas at size 124;   8px off at 130,  45px at 160

    The slider's own range is `min=40 max=160`, so at the common settings 56 of its 120 steps do
    something nobody can look at. The range was chosen when the slider was added and the number
    was not derived from anything -- which is the bug. WHAT TO DO ABOUT IT IS A DESIGN DECISION
    and is left open: capping the slider near 104 keeps every step meaningful but takes away the
    "ask for bigger and see it" affordance that the overflow above 100 exists to give; letting it
    run and showing the crop keeps the affordance and keeps the waste.

    `strict=True` ON PURPOSE. When the slider is capped or the arrangement clamped, this test
    starts PASSING and the strict marker turns that into a failure that says so -- so the fix
    cannot land while the note above still claims the bug is open.

    Falsify, once it is fixed: widen the slider's `max` again.
    """
    for row in sweep:
        c = row["cell"]
        assert c["x"] >= -1e-9, (
            "%s: starts at x %g, off the left of the canvas" % (_tag(row), c["x"]))
        assert c["y"] >= -1e-9, (
            "%s: starts at y %g, off the top of the canvas" % (_tag(row), c["y"]))
        assert c["x"] + c["width"] <= geo.CANVAS_W + 1e-9, (
            "%s: reaches x %g on a canvas %d wide"
            % (_tag(row), c["x"] + c["width"], geo.CANVAS_W))
        assert c["y"] + c["height"] <= geo.CANVAS_H + 1e-9, (
            "%s: reaches y %g on a canvas %d tall"
            % (_tag(row), c["y"] + c["height"], geo.CANVAS_H))


@needs_node
def test_the_wheel_stands_on_the_bottom_margin_and_is_centred_across(sweep, tmpl, geo):
    """Across it is centred; down it is pinned, to the one gap this board already repeats.

    IT WAS CENTRED BOTH WAYS and the vertical half never held still: the slack moved with every
    slider, so the lowest plate finished a different distance off the bottom edge on every
    setting -- and the plates hang below the rectangles, so centring the OUTLINES put visibly
    more air above the drawing than below it. The wheel now sits so the lowest plate keeps
    exactly the drop a plate keeps from its own rectangle. The board ends on the spacing it is
    built from, and the number stops depending on where the sliders are.

    MEASURED TO THE LOWEST PLATE, not the lowest rectangle: the bottom row's middle cell is
    pushed down by the displacement and its plate hangs below that.

    ACROSS, NOTHING CHANGED. A plate is centred under its own rectangle and never wider than it,
    so the arrangement's left and right edges are the rectangles' -- and the slack is split.

    Falsify: centre the block vertically again, drop the displacement from the pin, or measure
    it to the rectangles instead of the plates.
    """
    drop = PLATE_DROP_OF(tmpl)
    CARD_A = geo.as_dict()["slots"]["actionA"]
    CARD_B = geo.as_dict()["slots"]["actionB"]
    by_arrangement = {}
    for row in sweep:
        key = (row["gap"], row["disp"], row["size"], row["height"], row["cols"])
        by_arrangement.setdefault(key, []).append(row)
    for key, rows in by_arrangement.items():
        cells = [r["cell"] for r in rows]
        left = min(c["x"] for c in cells)
        right = max(c["x"] + c["width"] for c in cells)
        tag = "gap %d, edge %d, size %d, height %d, cols %d" % key
        if key[4] <= 0:
            # ACROSS IS THE GAP BETWEEN THE TWO CARDS, NOT THE MIDDLE OF THE AREA. It was the
            # area for three releases, and the area reaches past the cards to the last object
            # standing in the row -- which put the middle column of duties 85px right of the
            # line between the two pictures the wheel is a choice about. The area still decides
            # how BIG the wheel may be; it no longer decides where its middle is.
            mid = ((CARD_A["x"] + CARD_A["width"]) + CARD_B["x"]) / 2
            assert abs((left + right) / 2 - mid) < 1e-6, (
                "%s: the arrangement is centred on %g and the cards' gap on %g"
                % (tag, (left + right) / 2, mid))
        # THE PIN, measured the way the page draws it: the lowest rectangle's bottom, the drop
        # below it, the plate's own height, and then the same drop again to the board's edge.
        plated = [r for r in rows if r.get("plate") and r["plate"]["hasPlate"]]
        if not plated:
            continue
        low = max(r["plate"]["plateY"] + r["plate"]["fullH"] for r in plated)
        assert abs((GEO_CANVAS_H - low) - drop) < 1e-6, (
            "%s: the lowest plate ends %g above the board's bottom edge, against the %g a plate "
            "keeps from its own rectangle" % (tag, GEO_CANVAS_H - low, drop))


@needs_node
def test_the_plate_reaches_exactly_what_the_arrangement_expects_of_it(sweep, tmpl):
    """What hangs below a rectangle is one expression, and the pin is built on it.

    THE RESERVE IS GONE AND THE AGREEMENT IS NOT. `gridCells` used to hold back `plateHang()`
    below the bottom row before centring the block on it, which meant the reserve and the drawn
    plate had to be the same number or the whole wheel sat a few pixels off with nothing to
    compare it against. Pinning the bottom replaced the reserve with the same arithmetic used
    the other way round -- the offset is worked out FROM the plate's drop and height -- so the
    two expressions still have to agree, and this is still where that is held.

    Falsify: drop PLATE_DROP from either end of the pin, or reserve for a plate of a different
    height than the one drawn.
    """
    drop = PLATE_DROP_OF(tmpl)
    checked = 0
    for row in sweep:
        p, r = row.get("plate"), row.get("r")
        if not p or not p["hasPlate"]:
            continue
        drawn_to = (p["plateY"] + p["fullH"]) - (r["y"] + r["height"])
        assert abs((drop + p["fullH"]) - drawn_to) < 1e-9, (
            "%s: a plate is built to hang %g below its rectangle and reaches %g"
            % (_tag(row), drop + p["fullH"], drawn_to))
        checked += 1
    assert checked > 500, "only %d plates were measured" % checked


@needs_node
def test_the_two_outer_columns_move_by_the_same_amount_and_the_middle_does_not(sweep):
    """One number, both ways, and the wheel stays centred on its middle column.

    THE BRIEF WAS "BY THE SAME AMOUNT" and that is the half a sign error destroys. Give both
    columns the same sign and the whole wheel slides sideways instead of closing up; move one
    and leave the other and the middle column stops being the middle. Neither raises, and at a
    small setting both look like a layout that was always slightly off rather than like a
    slider doing the wrong thing -- which is why they are worth a test and not a reading.

    IT IS MEASURED AGAINST THE SAME ARRANGEMENT AT REST, not against the slider in the abstract.
    The pull is applied after the rectangles are sized, so nothing else about the arrangement
    may move with it: same widths, same heights, same vertical positions, and the only
    difference in x is the pull itself, taken off column 0 and added to column 2.

    Falsify: flip either sign, drop either line, scale one by anything but one, or move the
    middle column with them.
    """
    at = {}
    for row in sweep:
        if row["nAct"] != NACTS[0]:
            continue
        key = (row["gap"], row["disp"], row["size"], row["height"])
        c = row["cell"]
        at.setdefault(key, {}).setdefault(row["cols"], {})[(c["col"], c["row"])] = c
    assert 0 in COLS, "the sweep has no arrangement with the pull at rest to measure against"
    checked = 0
    for key, pulls in at.items():
        rest = pulls[0]
        for cols, cells in pulls.items():
            if cols == 0:
                continue
            for (col, rw), c in cells.items():
                r = rest[(col, rw)]
                want = {0: -cols, 1: 0, 2: cols}[col]
                moved = c["x"] - r["x"]
                assert abs(moved - want) < 1e-9, (
                    "gap %d, edge %d, size %d, height %d: at a pull of %+d, column %d moved by "
                    "%+g where it should have moved %+g. The outer columns take the pull off "
                    "and add it on, by the SAME amount, and the middle column does not move at "
                    "all -- that is what keeps the wheel centred on the City."
                    % (key + (cols, col, moved, want)))
                for same in ("y", "width", "height", "bottom"):
                    assert abs(c[same] - r[same]) < 1e-9, (
                        "gap %d, edge %d, size %d, height %d: at a pull of %+d, column %d row "
                        "%d changed its %s from %g to %g. The pull is applied after the "
                        "rectangles are sized, so it may move them and nothing else -- if it "
                        "resizes anything it has become a second gap slider."
                        % (key + (cols, col, rw, same, r[same], c[same])))
                checked += 1
    assert checked, "no arrangement was compared against its own resting pull"

@needs_node
def test_the_four_edge_rectangles_move_the_way_the_slider_says(sweep):
    """Top up, bottom down, left left, right right -- by the SAME amount, which is the brief.

    Four `if`s with a hand-written sign each: one flipped is a grid that leans instead of
    expanding, and at the opening default of 40 a lean looks like a layout decision rather than a
    mistake.

    The movement is measured against the UNDISPLACED corners of the same row or column, not
    against the slider directly, because the sizing changes when the displacement does. That is
    the one question which survives the resize: is each edge rectangle exactly as far out of line
    as the slider says.

    Falsify: change any of the four signs, or any of the four `d`s to `d / 2`.
    """
    for key, a in _arrangements(sweep).items():
        gap, disp, size, _height, _cols = key
        if disp == 0:
            continue                    # nothing to measure, and the test above covers it
        at = {(c["col"], c["row"]): c for c in a["cells"]}
        tag = "gap %d, edge %d, size %d, height %d, cols %d" % key
        # MEASURED ON THE BOTTOM EDGE VERTICALLY, not the top. Two things now raise a top
        # without moving a rectangle -- the height slider and the City's own rise -- and both
        # leave `bottom` exactly where the displacement put it. Reading `y` here made this test
        # report the City's rise as a displacement of 50.
        moved = {
            "top rectangle rose":
                at[(1, 1)]["bottom"] - at[(1, 0)]["bottom"]
                - (at[(0, 1)]["bottom"] - at[(0, 0)]["bottom"]),
            "bottom rectangle fell":
                at[(1, 2)]["bottom"] - at[(1, 1)]["bottom"]
                - (at[(0, 2)]["bottom"] - at[(0, 1)]["bottom"]),
            "left rectangle moved":
                at[(1, 1)]["x"] - at[(0, 1)]["x"] - (at[(1, 0)]["x"] - at[(0, 0)]["x"]),
            "right rectangle moved":
                at[(2, 1)]["x"] - at[(1, 1)]["x"] - (at[(2, 0)]["x"] - at[(1, 0)]["x"]),
        }
        for what, by in moved.items():
            assert abs(by - disp) < 1e-6, "%s: the %s %g, not %g" % (tag, what, by, disp)


@needs_node
def test_at_the_sliders_zero_the_rectangles_touch(sweep):
    """GAP 0 AND EDGE 0 MEANS NO GAP ANYWHERE, which was a correction asked for by name.

    The first lab drew the three columns flush and left a seam between the ROWS, because the
    vertical spacing came from the 2:1 height rather than from the gap. One number serving both
    directions is the fix, and a seam of one pixel at zero is the symptom of it coming apart.

    Falsify: use a different term for `y`'s step than for `x`'s, e.g. `row * (rh + g + 1)`.
    """
    # AT REST ON THE PULL, because this is a claim about the GAP: it says that at gap 0
    # the rectangles touch, and the column pull exists precisely to move two of the three
    # columns away from where the gap put them.
    a = _arrangements(sweep)[(0, 0, 100, 100, 0)]
    at = {(c["col"], c["row"]): c for c in a["cells"]}
    for row in range(3):
        for col in range(3):
            c = at[(col, row)]
            if col < 2:
                nxt = at[(col + 1, row)]
                assert abs(nxt["x"] - (c["x"] + c["width"])) < 1e-9, (
                    "at gap 0 there is %g between the rectangles in columns %d and %d of row %d"
                    % (nxt["x"] - (c["x"] + c["width"]), col, col + 1, row))
            if row < 2:
                nxt = at[(col, row + 1)]
                # THE SEAM IS MEASURED TO THE BOTTOM EDGE AND THE CITY IS ALLOWED TO PASS IT.
                # Its rise grows upward from a fixed bottom, so at gap 0 the middle rectangle
                # deliberately overlaps the one above it -- the thing being asserted here is
                # that one number serves both directions, which `bottom` is what carries.
                gapv = nxt["bottom"] - nxt["height"] - c["bottom"]
                if (col, row + 1) == (1, 1):
                    gapv += float(_decl_tmpl("CITY_RISE"))
                assert abs(gapv) < 1e-9, (
                    "at gap 0 there is %g between the rectangles in rows %d and %d of column %d"
                    % (gapv, row, row + 1, col))


@needs_node
def test_the_grid_area_is_read_off_the_row_above_it_and_not_typed(tmpl, geo):
    """THE GRID LINES UP WITH THE ROW ABOVE, END TO END, and every number comes from that row.

    It used to run margin to margin -- the card's left edge to the same distance off the right of
    the canvas -- which lined it up with the BOARD rather than with the things on the board. Then
    it ran card to card, on the argument that the wheel answers to the two pictures it is a
    choice between and not to a box that is not a duty; that left it ending 170 short of the
    rightmost thing above it, which reads as a wheel that missed rather than as a wheel making a
    point.

    BOTH ENDS ARE OBJECTS: the first card's left edge and the right-hand end of the CONTROL
    COLUMN, which is the rightmost thing in the row now that the Take Tithe box is not drawn.
    The two rects end on the same line, so this is a change of reader rather than of number --
    and that is exactly why it has to be asserted: a grid lined up with a rect nothing draws is
    lined up with a coincidence, and the coincidence would survive deleting the rect.

    A constant that happened to equal today's 1174 would pass any check OF today's numbers, so
    this moves the objects and demands the area follow them.

    Falsify: type either end, read the second card's right edge again, or go back to GEO.tithe
    or GEO.controls -- neither is drawn, which is the whole point of reading an object.
    """
    def area(g):
        return _node("\n".join([
            "var GEO = %s;" % json.dumps(g),
            "var TOP_GAP = %s;" % _decl(tmpl, "TOP_GAP"),
            "var LIFT = %s;" % _decl(tmpl, "LIFT"),
            _function(tmpl, "gridArea"),
        ]), "gridArea()")

    base = area(geo.as_dict())
    want = geo.as_dict()
    assert base["x"] == want["slots"]["actionA"]["x"], (
        "the area starts at %g and the leftmost card at %g"
        % (base["x"], want["slots"]["actionA"]["x"]))
    far = want["buildings"]
    assert base["x"] + base["width"] == far["colX"] - want["gap"], (
        "the area ends at %g and one gap short of the building stack at %g"
        % (base["x"] + base["width"], far["colX"] - want["gap"]))

    # move the left end
    g = geo.as_dict()
    g["slots"]["actionA"]["x"] += 17
    g["slots"]["actionA"]["y"] += 9
    moved = area(g)
    assert moved["x"] == base["x"] + 17, (
        "the card moved 17 right and the area's left edge went from %g to %g"
        % (base["x"], moved["x"]))
    assert moved["width"] == base["width"] - 17, (
        "the first card moved 17 right, the second did not, and the width went from %g to %g"
        % (base["width"], moved["width"]))
    assert moved["y"] == base["y"] + 9 + 17, (
        "the card moved 9 down and the margin grew 17, and the top went from %g to %g"
        % (base["y"], moved["y"]))

    # and the right end, on its own
    g = geo.as_dict()
    g["buildings"]["colX"] -= 40
    shrunk = area(g)
    assert shrunk["x"] == base["x"], "moving the building stack moved the area's LEFT edge"
    assert shrunk["width"] == base["width"] - 40, (
        "the building stack moved 40 left and the width went from %g to %g"
        % (base["width"], shrunk["width"]))

    # AND THE BOX THE COLUMN REPLACED IS NO LONGER ONE OF ITS ENDS. The two rects agree today,
    # so nothing above can tell which one is being read; this is what does.
    g = geo.as_dict()
    g["tithe"]["x"] -= 40
    assert area(g)["width"] == base["width"], (
        "moving the Take Tithe box still moves the grid, so v2 is lined up with a box it does "
        "not draw")

    # AND THE SECOND CARD IS STILL NOT ONE OF ITS ENDS. The wheel is centred on the gap between
    # the two cards now, but that is gridCells()' business -- the AREA is what the wheel is
    # SIZED in, and it answers to the row. Separating the two is what let the wheel move left
    # without getting smaller.
    g = geo.as_dict()
    g["slots"]["actionB"]["x"] += 55
    assert area(g)["width"] == base["width"], (
        "moving the second action card changed the grid's width, so the size is answering to "
        "the centring")


@needs_node
def test_the_build_summary_says_what_the_page_will_draw(tmpl, geo):
    """A SECOND COPY OF gridArea() LIVES IN THE GENERATOR, AND IT HAS ALREADY DRIFTED ONCE.

    The template's version is the one that draws; the generator's only prints, in the build
    summary -- which is the one place somebody checks the number instead of measuring it. When
    the span stopped being margin-to-margin the template was changed and the summary was not, so
    the build announced 1344 while the page drew 1174.

    The two cannot share code across the language boundary, so they are held against each other
    here: the summary's own arithmetic, run, against gridArea() in node.

    Falsify: change either side's expression without the other.
    """
    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    m = re.search(r"print\(\"  the duty grid is fitted to %d x %d at \(%d, %d\)[^\n]*\n"
                  r"\s*% \((.*?)\)\)", src, re.S)
    assert m, "the build summary no longer prints the grid's area"
    d = geo.as_dict()
    # THE SAME TWO OBJECTS THE SUMMARY NAMES, bound here so the printed expression can be run.
    # They are the two action cards -- the wheel is symmetrical about the gap between them -- and
    # if the summary ever names something else this evaluates to nothing and says so, which is
    # the point of running it rather than reading it. It has named three different right-hand
    # objects now: the Tithe box, the control column, and the second card.
    card = d["slots"]["actionA"]
    far = {"x": d["buildings"]["colX"] - d["gap"], "width": 0}
    lift = d["art"]["y"] - (d["status"]["y"] + d["status"]["height"] + 16)
    m_ = card["x"]
    top = (card["y"] - lift) + card["height"] + m_
    # One line, because the printed expression is wrapped across several in the source and
    # `eval` will not take the indentation.
    expr = " ".join(line.strip() for line in m.group(1).splitlines())
    printed = eval(expr, {"__builtins__": {}},                              # noqa: S307
                   {"far": far, "card": card, "d": d, "top": top, "m": m_})
    said = _node("\n".join([
        "var GEO = %s;" % json.dumps(d),
        "var TOP_GAP = %s;" % _decl(tmpl, "TOP_GAP"),
        "var LIFT = %s;" % _decl(tmpl, "LIFT"),
        _function(tmpl, "gridArea"),
    ]), "gridArea()")
    assert printed[:4] == (said["width"], said["height"], said["x"], said["y"]), (
        "the build says the grid is %d x %d at (%d, %d) and the page draws it %g x %g at (%g, %g)"
        % (printed[0], printed[1], printed[2], printed[3],
           said["width"], said["height"], said["x"], said["y"]))


@needs_node
def test_the_height_slider_grows_the_boxes_upward_from_a_fixed_bottom(sweep):
    """THE LOWER EDGE DOES NOT MOVE, which is the whole of what was asked for.

    Three things hang off a rectangle's bottom edge and none of them may shift when this slider
    is dragged: the line the acolytes stand on, the icon plate PLATE_DROP under it, and the
    vertical balance of the wheel, which is centred on the un-extended block plus that plate.
    So the extension is applied AFTER the arrangement is laid out and centred -- `y` goes up and
    `height` grows by the same amount, leaving `y + height` untouched.

    AND THE WIDTH DOES NOT MOVE EITHER. Re-inscribing the taller shape would have kept the whole
    thing inside the area, by making the rectangles narrower -- which pays for the height out of
    the width and shifts every bottom edge to do it. The width is left alone and the top is
    allowed to leave the area instead, which the readout reports.

    Falsify: grow the box downward, or feed the extra height back into `fit`.
    """
    by = {}
    for row in sweep:
        if row["nAct"] != NACTS[0]:
            continue
        key = (row["gap"], row["disp"], row["size"], row["cols"],
               row["cell"]["col"], row["cell"]["row"])
        by.setdefault(key, {})[row["height"]] = row["cell"]
    compared = 0
    for key, at in by.items():
        base = at.get(100)
        assert base is not None, "height 100 is not in the sweep for %s" % (key,)
        for h, c in sorted(at.items()):
            tag = ("gap %d, edge %d, size %d, cols %d, cell (col %d, row %d) at height %d"
                   % (key + (h,)))
            assert abs((c["y"] + c["height"]) - (base["y"] + base["height"])) < 1e-9, (
                "%s: the bottom edge moved from %g to %g"
                % (tag, base["y"] + base["height"], c["y"] + c["height"]))
            assert abs(c["width"] - base["width"]) < 1e-9, (
                "%s: the width changed from %g to %g" % (tag, base["width"], c["width"]))
            # THE CITY'S RISE IS NOT SCALED, which is the point of its being a rise. The
            # slider is a percentage of the SHAPE the fork is about; the City's extra depth is
            # a fact about where recalled acolytes go, and a slider that scaled it would make
            # the City hold a different number of people at every setting.
            rise = float(_decl_tmpl("CITY_RISE")) if key[4:6] == (1, 1) else 0.0
            want = (base["height"] - rise) * h / 100.0 + rise
            assert abs(c["height"] - want) < 1e-6, (
                "%s: the box is %g tall where %d%% of %g plus a rise of %g is %g"
                % (tag, c["height"], h, base["height"] - rise, rise, want))
            if h > 100:
                assert c["y"] < base["y"] - 1e-9, (
                    "%s: the box got taller without its top rising" % tag)
                compared += 1
    assert compared, "the sweep never raised the height slider off 100"


@needs_node
def test_the_plates_and_the_figure_line_ignore_the_height_slider(sweep):
    """The plate hangs off the bottom edge and the acolytes stand on it, so neither may notice.

    This is the other half of the test above, said about the objects rather than the rectangle:
    if the extension leaked into `placeFor` the plates would walk up the board as the slider was
    dragged, which looks like the slider moving the wrong thing.

    Falsify: measure the plate from `r.y` instead of `r.y + r.height`.
    """
    by = {}
    for row in sweep:
        if row["centre"]:
            continue
        key = (row["gap"], row["disp"], row["size"], row["nAct"],
               row["cell"]["col"], row["cell"]["row"])
        by.setdefault(key, {})[row["height"]] = row["plate"]
    for key, at in by.items():
        base = at.get(100)
        for h, p in at.items():
            for field in ("plateY", "figLeft", "figRight", "plateX", "plateW", "plateH"):
                assert abs(p[field] - base[field]) < 1e-9, (
                    "gap %d, edge %d, size %d, %d action(s), cell (col %d, row %d): %s went from "
                    "%g to %g when the height slider moved to %d"
                    % (key + (field, base[field], p[field], h)))


def test_the_city_is_always_drawn(tmpl):
    """IT WAS A CHECKBOX WHILE THE CENTRE STOOD FOR NOTHING, and it stands for something now.

    The City is where the bottom-right panel went; it holds people like any duty does and it is
    the fullest rectangle on the board. A switch that removes it leaves a hole in the middle of
    the wheel and a figure pass sized against a board that is no longer the board -- the City is
    what sets the tallest pile.

    Falsify: put `cCentre` or a `GRID.centre` test back.
    """
    assert "cCentre" not in tmpl, "the centre checkbox is back in the toolbar"
    assert "GRID.centre" not in tmpl, "something still asks whether the City should be drawn"
    body = _code(_function(tmpl, "drawGrid"))
    assert "if (c.centre){" in body, (
        "drawGrid no longer has a branch for the centre rectangle, so the City is drawn as a "
        "duty or not at all")
    assert "return;" in body.split("if (c.centre){")[1][:900], (
        "the City's branch no longer returns early, so it would fall through into the ring "
        "lookup and be drawn as a ninth duty")


# ---------------------------------------------------------------- taking the frame off


@functools.lru_cache(maxsize=None)
def _rule_cached(text: str, selector: str) -> dict:
    """One CSS rule's declarations, as {property: value}.

    Comments are stripped first, because the prose around these rules names properties and
    selectors freely and a guard that reads a comment as a declaration is a guard that fails on
    an explanation. That has happened three times on this board.

    STRIPPED AS COMMENTS, NOT AS LINES THAT LOOK LIKE ONE. This dropped every line beginning `/*`,
    `*` or `*/`, which is most of a comment and not all of it: the continuation lines in this
    file's comments begin with ordinary words, so a comment sitting BETWEEN two declarations left
    its middle behind, and that text ran on into the declaration below it. The next declaration
    then came back under a key made of a paragraph of prose. Nothing failed -- the property was
    simply absent, and a guard asking whether it was there said no. `--plate-edge` was added
    between two comments and was invisible to this for exactly that reason.

    AND THE SELECTOR IS THE WHOLE SELECTOR. This     MATCHED A SELECTOR THAT WAS ONLY THE TAIL OF A LONGER ONE. `#board` found
    `#stage > #board{...}` -- a different rule, about a different thing -- because the pattern was
    unanchored and `#board{` is a substring of it. The guard that asks the board's background
    colour then read the canvas check's placement rule and failed with a message about black,
    which is as far from the actual fault as a message can get. So a rule has to START where the
    match starts: at the beginning, after a closing brace, after a newline, or after the comma
    that separates it from the selector before it.
    """
    body = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    m = re.search(r"(?:\A|[\n},])[^\S\n]*%s\s*\{([^}]*)\}" % re.escape(selector), body)
    assert m, "the template has no `%s` rule" % selector
    out = {}
    for d in m.group(1).split(";"):
        if ":" in d:
            k, v = d.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def _rule(text: str, selector: str) -> dict:
    """The cached answer, copied, so a caller editing it cannot change what the next one reads."""
    return dict(_rule_cached(text, selector))


def test_a_rule_is_the_whole_selector_and_not_the_end_of_a_longer_one(tmpl):
    """`#board` is not `#stage > #board`, and the helper must not confuse the two.

    THIS IS THE FAULT THAT PROMPTED IT, FOUND BY THE LANE AND NOT BY READING. Adding
    `#stage > #board{position:absolute;right:0;top:0}` to the sheet broke the guard that asks
    whether the board is the clip's black -- not because the board had changed, but because the
    unanchored search found the new rule first and reported the wrong one. A helper that answers
    a question about a DIFFERENT rule is worse than one that cannot find a rule at all: the
    second says so, and the first hands back a confident answer about something else.

    BOTH DIRECTIONS ARE HELD. The helper must still find a rule that follows a comma, because
    this sheet groups selectors on one line and several guards ask about the second of a pair.
    Tightening the anchor far enough to lose those would trade one silent wrong answer for
    another.

    Falsify: drop the anchor; anchor so hard that a comma-separated selector is unreachable.
    """
    sheet = """#stage > #board{position:absolute;right:0}
#board{background:var(--film-black);overflow:hidden}
#pane button,#top button{color:red}
"""
    assert _rule(sheet, "#board") == {"background": "var(--film-black)",
                                      "overflow": "hidden"}, (
        "the helper read a rule whose selector merely ENDS in the one it was asked for: %s"
        % _rule(sheet, "#board"))
    assert _rule(sheet, "#stage > #board") == {"position": "absolute", "right": "0"}, (
        "the helper can no longer find the longer selector either")
    assert _rule(sheet, "#top button") == {"color": "red"}, (
        "the helper lost the second selector of a comma-separated pair, which this sheet is "
        "full of")


def test_a_rule_read_twice_is_not_the_same_dictionary(tmpl):
    """THE ONE HAZARD THE CACHE BROUGHT WITH IT, held here rather than hoped about.

    These helpers are read once per question now instead of once per asking, which took sixteen
    seconds of regular expressions out of this file. Three of them answer with strings, which a
    caller cannot change. `_rule` answers with a dict: hand the SAME dict to two guards and the
    first one to edit it -- popping a key to test a refusal, say, which this file does -- decides
    what the second one reads, in a file whose order nobody chose. So the cached answer is copied
    on the way out.

    Falsify: return the cached dict itself.
    """
    first = _rule(tmpl, ":root")
    assert first, "the root rule is empty, so this guard proves nothing"
    key = sorted(first)[0]
    first[key] = "edited by a guard that came first"
    again = _rule(tmpl, ":root")
    assert again[key] != "edited by a guard that came first", (
        "a rule read twice is the same dictionary, so one guard editing it changes what every "
        "later guard reads")


def test_taking_the_frame_off_changes_colour_and_nothing_else(tmpl):
    """THE ONE THING THIS CHECKBOX MUST NOT DO IS MOVE THE ARRANGEMENT IT WAS ADDED TO LOOK AT.

    `border:none` or a zero width would give each cell back 4px of width and 4px of height, and
    everything inside is placed against the PADDING box -- so the plate, the parchment and the
    whole figure row would shift two pixels. The board would still look right, because every
    rectangle would shift by the same two pixels, and the comparison the checkbox exists for
    would be against a board that is no longer the board.

    So the rule is held to colour: a background and three border COLOURS, nothing else.

    Falsify: add `border:none`, `border-width:0` or any padding to the `.dcell.bare` rule.
    """
    d = _rule(tmpl, ".dcell.bare")
    allowed = {"background", "background-color",
               "border-top-color", "border-left-color", "border-right-color"}
    extra = sorted(set(d) - allowed)
    assert not extra, (
        "`.dcell.bare` sets %s, and anything but a colour moves what is inside the cell"
        % ", ".join(extra))
    assert "border-bottom-color" not in d, (
        "`.dcell.bare` hides the bottom edge too, and the acolytes stand on it -- their feet are "
        "6px above it, so that line is the floor of the drawing and not part of the frame")
    for k in ("border-top-color", "border-left-color", "border-right-color"):
        assert k in d, "`.dcell.bare` does not hide the %s" % k.replace("-", " ")


def test_the_bare_rule_comes_after_the_states_it_has_to_beat(tmpl):
    """IT WOULD WORK ON SEVEN RECTANGLES AND NOT ON THE OTHER TWO, which is the worst way to fail.

    `.dcell.sel` sets the ground and `.dcell.centre` sets both the ground and the border, and
    `.dcell.bare` takes both away. All three are two classes, so they have the same specificity
    and nothing but source order decides which wins. Move `bare` above them and the ground stays
    on the chosen rectangle and the City while it goes from the other seven: a board that looks
    like a bug rather than a rule in the wrong place.

    `.dcell.lit` IS NOT IN THIS LIST ANY MORE because it no longer exists -- hover has left the
    wheel. What `bare` leaves behind is the bottom edge, which now carries one state and not
    three: the offer pulse.

    Falsify: move the `.dcell.bare` rule above `.dcell.sel`.
    """
    assert ".dcell.lit{" not in _rule_free(tmpl), (
        "hover is back on the rectangles, sharing the line with the pulse")
    where = {}
    for sel in (".dcell.sel", ".dcell.centre", ".dcell.bare"):
        i = tmpl.find(sel + "{")
        assert i > 0, "the template has no `%s{` rule" % sel
        where[sel] = i
    for sel in (".dcell.sel", ".dcell.centre"):
        assert where[".dcell.bare"] > where[sel], (
            "`.dcell.bare` is declared before `%s`, which has the same specificity -- so %s wins "
            "and the frame stays on those cells" % (sel, sel))


@needs_node
def test_the_frame_is_not_in_any_of_the_arithmetic(tmpl):
    """A WAY OF LOOKING AT THE BOARD, NOT A STATE OF IT.

    `bare` must reach exactly one place: the class on the cell. If it ever reaches the sizing --
    a cell that sizes itself differently with the frame off, say, to use the 4px back -- then the
    two states stop being the same arrangement and the checkbox stops answering the question it
    was added to answer, silently, because both states would still look tidy.

    Falsify: read `GRID.bare` anywhere in gridArea, gridCells or the plate block.
    """
    for name in ("gridArea", "gridCells", "cellRect",
                 "plateHeight", "plateFor", "plateHang", "placeFor"):
        body = _code(_function(tmpl, name))
        assert "GRID.bare" not in body, (
            "%s reads the frame setting, so the arrangement is no longer the same with the frame "
            "on and off:\n%s" % (name, body))
    assert tmpl.count('classList.add("bare")') == 1, (
        "the bare class is added in %d places; one is the cell, and a second would be a state "
        "this file cannot follow" % tmpl.count('classList.add("bare")'))


def test_the_deal_comes_from_the_engine_and_is_not_invented_here(tmpl, gen):
    """Which duty is on which tile, and which counter the tile carries, are read from the file.

    THE BOARD USED TO INVENT BOTH AND WAS WRONG ABOUT BOTH. `V2_TITHE` was eight resources zipped
    against geometry's duty order, flagged as demo state "until there is a setup to deal them";
    setup had been dealing them for a long time, and every scenario and every sow recording has
    carried the answer under `duty_tiles` all along. Measured against the engine's deal, the
    invented board agreed on one of eight duty placements. A plausible invention is the hardest
    kind of wrong to notice, which is why this asks whether anything is invented at all rather
    than whether the numbers look right.

    AND NEITHER FACT IS A DUTY'S. pilgrim/rules/merchant.py: what the Merchant provides is the
    counter on the tile it occupies, "not a property of the duty, of the tile". So a duty carries
    no `tithe` and no `clock` into the page any more -- both were about where it was STANDING,
    and where it stands is dealt. `clock` was being published twice over and read neither time.

    Falsify: put a resource table back in the generator; put tithe or clock on a duty; stop
    requiring duty_tiles of a recording.
    """
    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    # THE CODE AND NOT THE PROSE. The comment where V2_TITHE stood names it on purpose -- it is
    # the record of what was removed and why -- and an unfiltered search finds that paragraph and
    # calls it the fault. This file has made that mistake six times now.
    code = _py_code(src)
    assert "V2_TITHE" not in code and "tithe_by_duty" not in code, (
        "the generator is pairing resources with duties again, which is a deal invented beside "
        "the one the engine dealt")
    for key in ("wheat", "silver", "stone", "cornucopia"):
        pairs = [ln for ln in code.splitlines()
                 if key in ln and "=" in ln and "TITHE_KEYS" not in ln
                 # NAMING WHICH KEY IS THE WILDCARD IS NOT PLACING IT. TITHE_WILD says that the
                 # cornucopia is the resource the paying player chooses against -- a fact about
                 # the resource, which pilgrim/rules/merchant.py states too. What this guard is
                 # looking for is a resource being put on a TILE.
                 and "TITHE_WILD" not in ln]
        assert not pairs, (
            "the generator assigns %r somewhere, so a resource is being placed here rather than "
            "read: %s" % (key, pairs))

    # EVERY RECORDING MUST CARRY IT, pinned to the list sow_offers() actually walks rather
    # than to the word appearing anywhere in the file.
    assert '"end_turn_building", "duty_tiles"' in src, (
        "a recording is accepted without a deal, so the board would draw a ring nobody dealt")

    # AND NOTHING ABOUT WHERE A DUTY STANDS TRAVELS WITH THE DUTY.
    payload = src[src.index("    duties = {}"):src.index("    page = TMPL.read_text")]
    for gone in ('"clock"', '"tithe"'):
        assert gone not in payload, (
            "the duties payload still carries %s, which is a property of the tile the duty was "
            "dealt to rather than of the duty" % gone)


def test_a_deal_the_engine_could_not_have_dealt_is_refused(gen):
    """Five ways a deal can be wrong, and a board that would draw every one of them in silence.

    EACH OF THESE IS A HOLE IN THE BOARD AND NOT AN EXCEPTION. A face left out leaves a tile with
    no duty; a duty dealt twice leaves another tile empty with nothing raised anywhere; a counter
    that is not one of the four has no picture, and an empty frame on this board MEANS "a resource
    belongs here and is missing" rather than "none belongs" -- so a typo would read as a different
    true statement. None of them throws.

    AND EXACTLY ONE TILE CARRIES NO COUNTER, WHICH IS TAXATION'S. The engine deals seven counters
    to the seven positions that are not Taxation's, so two empty tiles or an empty tile with
    something else standing on it did not come out of a setup. The board can draw that perfectly
    well, which is exactly why it has to be refused here.

    Falsify: drop any one of the five checks.
    """
    good = [{"position": i + 1, "position_name": f, "duty": d, "tithe": c}
            for i, (f, d, c) in enumerate(zip(
                ("north", "north_east", "east", "south_east",
                 "south", "south_west", "west", "north_west"),
                ("taxation", "give_alms", "produce", "construct",
                 "build_roads", "clerical", "allocation", "ordination"),
                (None, "cornucopia", "silver", "silver", "wheat", "wheat", "stone", "stone")))]
    ok = gen.deal_of({"duty_tiles": good}, "the good deal")
    assert ok["duty"]["north"] == "taxation" and ok["tithe"]["north_east"] == "cornucopia", (
        "the guard's own good deal does not come back intact, so nothing below means anything")

    def refused(tiles, why):
        with pytest.raises(SystemExit) as caught:
            gen.deal_of({"duty_tiles": tiles}, "the bad deal")
        return str(caught.value), why

    import copy
    cases = []
    # a face left out
    cases.append(refused(good[:-1], "a tile with no duty on it"))
    # a duty dealt twice
    two = copy.deepcopy(good); two[2]["duty"] = "taxation"
    cases.append(refused(two, "a duty on two tiles and another tile empty"))
    # a counter that is not one of the four
    bad = copy.deepcopy(good); bad[2]["tithe"] = "gold"
    cases.append(refused(bad, "a resource with no picture, drawn as an empty frame"))
    # two tiles with no counter
    empty = copy.deepcopy(good); empty[3]["tithe"] = None
    cases.append(refused(empty, "two tiles carrying nothing"))
    # the empty tile is not Taxation's
    moved = copy.deepcopy(good)
    moved[0]["tithe"], moved[1]["tithe"] = "cornucopia", None
    cases.append(refused(moved, "the empty tile under a duty that is not Taxation"))
    # and a face that is not a face at all
    nowhere = copy.deepcopy(good); nowhere[4]["position_name"] = "nor-east"
    cases.append(refused(nowhere, "a duty tile somewhere that is not one of the eight faces"))

    for said, why in cases:
        assert said.strip(), "a deal was refused with nothing said about why: %s" % why
        assert "the bad deal" in said, (
            "the refusal does not say WHICH recording was wrong, so a reader has four files to "
            "open: %r (%s)" % (said, why))

    # AND THE GOOD DEAL STILL PASSES AFTER ALL OF THAT, so none of the six checks is refusing
    # every deal it is shown -- which would pass this guard and fail the build.
    again = gen.deal_of({"duty_tiles": good}, "the good deal")
    assert again == ok, "deal_of is not stable over the same deal"


def test_the_board_draws_the_deal_it_is_handed_and_the_counter_is_the_tiles(tmpl):
    """Two deals of the same eight duties, and everything on the board follows the tiles.

    THE ONLY DEAL IN THE TREE IS ONE DEAL. Every playtest scenario carries the same layout, so
    "the board reads the file" and "the board agrees with the one deal we have" are the same
    sentence against anything real -- the shape of trap that let a `rows` guard pass against a
    layout ignoring `rows` entirely. So this drives a deal the engine has never produced: the
    same eight duties rotated round the ring, with the counters dealt elsewhere.

    AND THE COUNTER IS THE TILE'S. Each duty is asked for its resource under both deals; a board
    that still pinned the resource to the duty would answer the same twice, which is exactly what
    the generator's old table did and is the half of this that looked nearly right.

    Falsify: key the counter by duty; read the duty off anything but the face; leave the face
    lookup pointing at geometry's default pairing.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    faces = ["north", "north_east", "east", "south_east",
             "south", "south_west", "west", "north_west"]
    one = list(zip(faces,
                   ["taxation", "give_alms", "produce", "construct",
                    "build_roads", "clerical", "allocation", "ordination"],
                   [None, "cornucopia", "silver", "silver",
                    "wheat", "wheat", "stone", "stone"]))
    two = list(zip(faces,
                   ["clerical", "produce", "ordination", "taxation",
                    "allocation", "give_alms", "construct", "build_roads"],
                   ["wheat", "stone", "silver", None,
                    "cornucopia", "silver", "wheat", "stone"]))

    def tiles(deal):
        return [{"position": i + 1, "position_name": f, "duty": d, "tithe": c}
                for i, (f, d, c) in enumerate(deal)]

    got = _node("\n".join([
        "var GEO = {faces: %s};" % json.dumps([{"face": f, "clock": i * 45}
                                               for i, f in enumerate(faces)]),
        "var RING_FACES = GEO.faces.map(function(f){ return f.face; });",
        "var DUMMY = %s;" % json.dumps({"2": {"north": 1, "north_east": 1, "east": 1,
                                              "south": 1, "south_west": 1, "west": 1}}),
        "var FILMS = {offsets: %s};" % json.dumps(
            {f: i for i, f in enumerate(faces)}),
        "var S = {players: 2, merchant: null};",
        'var CITY_SLOT = "city";',
        "var SOW = {positions: %s};" % json.dumps(["city"] + faces),
        _function(tmpl, "dealFrom"), _function(tmpl, "dutyAtFace"),
        _function(tmpl, "faceOfDuty"), _function(tmpl, "clockOfFace"),
        _function(tmpl, "titheAt"), _function(tmpl, "nextClockwise"),
        _function(tmpl, "dummiesAt"), _function(tmpl, "sowPos"),
        _function(tmpl, "ringDuties"),
        # ringDuties() reads DUTIES for each duty's NAME, so the eight have to be there -- a page
        # that dealt a duty the payload does not carry would leave that tile out, which is the
        # second line of defence the build is the first for.
        "var DUTIES = %s;" % json.dumps({s: {"name": s} for s, _n, _d in
                                         _load("geometry").DUTIES}),
        "var DEAL = null;",
        "function look(ts){",
        "  DEAL = dealFrom({duty_tiles: ts});",
        "  var duties = {}, counters = {}, ring = [], dum = {}, pos = {}, f;",
        "  for (var i = 0; i < RING_FACES.length; i++){",
        "    f = RING_FACES[i];",
        "    duties[f] = dutyAtFace(f);",
        "    counters[f] = titheAt(dutyAtFace(f));",
        "    dum[f] = dummiesAt(dutyAtFace(f));",
        "    pos[f] = sowPos(dutyAtFace(f));",
        "    ring.push(nextClockwise(dutyAtFace(f)));",
        "  }",
        "  var bridge = {}, bf = ringDuties(), bk;",
        "  for (bk in bf) bridge[bk] = bf[bk].slug;",
        "  return {duties: duties, counters: counters, ring: ring, dummies: dum, pos: pos,",
        "          bridge: bridge,",
        "          byDuty: (function(){ var o = {}, k;",
        "            for (k in DEAL.face) o[k] = titheAt(k); return o; })()};",
        "}",
        "var out = {one: look(%s), two: look(%s)};" % (json.dumps(tiles(one)),
                                                       json.dumps(tiles(two))),
        ]), "out")

    for name, deal in (("one", one), ("two", two)):
        v = got[name]
        want_duty = {f: d for f, d, _c in deal}
        want_ctr = {f: c for f, _d, c in deal}
        assert v["duties"] == want_duty, (
            "deal %s: the board puts %s on the tiles where it was dealt %s"
            % (name, v["duties"], want_duty))
        assert v["counters"] == want_ctr, (
            "deal %s: the board draws %s where the tiles carry %s"
            % (name, v["counters"], want_ctr))
        # THE SOW'S INDEX FOLLOWS THE TILE TOO, or a recorded step would light a tile the engine
        # did not offer -- the one failure here that looks like the engine being wrong.
        assert v["pos"] == {f: i + 1 for i, f in enumerate(faces)}, (
            "deal %s: a duty's position index is %s and the ring is %s"
            % (name, v["pos"], {f: i + 1 for i, f in enumerate(faces)}))

    # ---- THE COUNTER MOVED WITH THE TILE AND NOT WITH THE DUTY
    moved = [d for d in got["one"]["byDuty"]
             if got["one"]["byDuty"][d] != got["two"]["byDuty"][d]]
    assert moved, (
        "every duty carries the same resource under both deals, so the resource is still pinned "
        "to the duty rather than to the tile it was dealt to: %s" % got["one"]["byDuty"])

    # ---- AND THE NEUTRAL GROUPS AND THE SMOKE STAYED ON THEIR TILES
    assert got["one"]["dummies"] == got["two"]["dummies"], (
        "the neutral groups moved when the duties were re-dealt, so they are following a duty "
        "round the ring instead of standing on the tiles the seed names: %s vs %s"
        % (got["one"]["dummies"], got["two"]["dummies"]))

    # ---- AND THE DRAWING'S OWN BRIDGE CARRIES IT. ringDuties() is what drawGrid asks which duty
    # is on each tile; every rectangle, plate, resource and figure row below it comes from that
    # answer. It is a function of its own precisely so a guard can reach it: as four lines inside
    # drawGrid, putting `GEO.duties.forEach(function(d){ byFace[d.face] = d; })` back -- the
    # default pairing, not the deal -- left this whole suite green and only the rendered board
    # disagreed. A mutation sweep found that, which is the one thing a sweep is for.
    for name, deal in (("one", one), ("two", two)):
        want = {f: d for f, d, _c in deal}
        assert got[name]["bridge"] == want, (
            "deal %s: the drawing is handed %s where the tiles were dealt %s"
            % (name, got[name]["bridge"], want))

    # ---- AND THE MERCHANT WALKS TILES, MEETING WHATEVER IS ON THEM
    for name, deal in (("one", one), ("two", two)):
        want = [deal[(i + 1) % len(deal)][1] for i in range(len(deal))]
        assert got[name]["ring"] == want, (
            "deal %s: from each tile the Merchant goes to %s where the next tile clockwise holds "
            "%s" % (name, got[name]["ring"], want))


def test_a_mark_is_part_of_the_tile_it_sits_on(tmpl, geo):
    """Pressing a mark you cannot act on brings the tile into view; it does not choose anything.

    THE MARKS WERE A HOLE IN THE TILE'S HITBOX. Clicking the BACKGROUND of a tile with none of
    your Acolytes on it brings it into view in charcoal -- S.duty set, S.slot left null, which is
    looking rather than selecting. Clicking an ICON on that same tile did nothing you could see:
    pickAction refused with explain(), which sets the status line and lights the compass face and
    never touches S.duty. Two routes into one tile and one of them dead. Measured on the built
    page before this guard existed.

    SO THE REFUSAL FALLS THROUGH TO THE TILE. pickDuty is what the background already runs, and it
    leaves S.slot null unless the duty is takeable -- so there is no new rule here, no second
    answer to keep in step, and the two routes cannot disagree again.

    AND IT CARRIES THE SOW GATE WITH IT, which is the whole of why this is one call and not a
    copy: during Sowing a mark takes the route step the tile under it would have taken. eligible()
    is false outside Action Selection, so every mark is "not takeable" then and every one of them
    goes through the gate.

    Falsify: refuse with explain() again; set a slot on a tile you may not act on; give the
    refusal its own body rather than the tile's.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    got = _node("\n".join([
        "var GEO = %s;" % json.dumps({"livePhase": geo.LIVE_PHASE, "sowPhase": geo.SOW_PHASE}),
        'var S = {seat: "p1", phase: GEO.livePhase, duty: null, slot: null, tithe: null,'
        ' occupancy: {standing: ["p1"], empty: []}};',
        "var SOWCLICKED = null;",
        "function standsOn(seat, slug){ return (S.occupancy[slug] || []).indexOf(seat) >= 0; }",
        "function onlySlot(){ return 'actionA'; }",
        "function sowAsksHere(){ return S.phase === GEO.sowPhase; }",
        "function sowClick(slug){ SOWCLICKED = slug; return true; }",
        "function render(){} function sfx(){} function sfxWake(){}",
        _function(tmpl, "actionPhase"), _function(tmpl, "eligible"),
        _function(tmpl, "takeable"), _function(tmpl, "pickDuty"),
        _function(tmpl, "pickAction"),
        "function look(){ return {duty: S.duty, slot: S.slot, sowClicked: SOWCLICKED}; }",
        "var out = {};",
        # ---- a mark on a tile you stand on, in Action Selection: it chooses
        "pickAction('standing', 'actionB'); out.chose = look();",
        # ---- a mark on a tile you do NOT stand on: it brings the tile into view
        "S.duty = null; S.slot = null; pickAction('empty', 'actionB'); out.looked = look();",
        # ---- and during Sowing every mark goes through the gate
        "S.phase = GEO.sowPhase; S.duty = null; S.slot = null;",
        "pickAction('standing', 'actionA'); out.sowing = look();",
        ]), "out")

    assert got["chose"] == {"duty": "standing", "slot": "actionB", "sowClicked": None}, (
        "a mark on a tile you may act on no longer chooses its own action: %s" % got["chose"])
    assert got["looked"]["duty"] == "empty", (
        "a mark on a tile you may not act on still does nothing, so the icons are a hole in the "
        "tile's hitbox: %s" % got["looked"])
    assert got["looked"]["slot"] is None, (
        "pressing a mark you may not act on SELECTS something, which is the one thing it must "
        "not do: %s" % got["looked"])
    assert got["sowing"]["sowClicked"] == "standing", (
        "during Sowing a mark does not take the route step the tile under it would take, so the "
        "icon and the tile behave differently in that phase: %s" % got["sowing"])

    # AND THE REFUSAL IS THE TILE'S OWN BODY, not a second copy of it.
    src = _code(_function(tmpl, "pickAction"))
    assert "pickDuty(duty)" in src, (
        "the refusal no longer falls through to the tile:\n%s" % src)
    assert "explain(" not in src, (
        "the refusal carries its own answer again, so the mark and the background can "
        "disagree:\n%s" % src)
    # THE RESOURCE IS THE SAME HOLE AND GETS THE SAME ANSWER.
    tithe = _code(_function(tmpl, "titheAtTile"))
    assert "pickDuty(duty)" in tithe, (
        "the tithe resource is still a dead patch over a tile worth looking at:\n%s" % tithe)


def test_a_mark_only_lights_where_pressing_it_would_choose_something(tmpl):
    """The brighten is a promise, and on a locked tile the board does not keep it.

    THE RULE IS ALREADY WRITTEN IN THIS STYLESHEET, one rule above the one that broke it: "only
    the choosable ones brighten... a label that responds to hover is a button that does nothing
    when pressed." That is why `.tmark.filled` -- a tile's resource -- never lights. The duty
    line's SEALS lit under the pointer on every tile, takeable or not, and then did nothing. The
    `.art` cards have had the opposite treatment since they gained a charcoal state: `.art.locked`
    drops them to cursor:default so they make no promise either.

    KEYED ON takeable, WHICH IS WHAT THE CLICK ASKS. One answer, so the cue and the gesture cannot
    drift apart -- and it falls out that no mark lights during Sowing, where nothing is choosable
    and a press is a step on a route.

    BOTH THE PLATE AND THE CELL WEAR IT, and that is not belt and braces. A seal hangs on the
    PLATE, which is a separate element below the rectangle -- so a rule written `.dcell.locked
    .seal` matches nothing whatever, which is what the first version of this did: measured on the
    built page, the marks went on brightening over a tile they could not act on. The plate IS the
    cell for a duty that has no plate, so both carry the class.

    Falsify: scope the rule to the cell alone; stop setting the class in either place; key it on
    anything but takeable.
    """
    rules = [ln.strip() for ln in tmpl.splitlines() if ".locked .seal.filled:hover" in ln]
    assert rules, "nothing holds a locked tile's marks at their rest weight"
    joined = " ".join(rules)
    for where in (".dcell.locked", ".iplate.locked"):
        assert "%s .seal.filled:hover" % where in joined, (
            "%s has no rule, and a seal hangs on the plate rather than in the cell -- so the "
            "marks would go on promising over a tile they cannot act on: %s" % (where, rules))

    mark = _code(_function(tmpl, "markChosen"))
    assert mark.count('toggle("locked", !takeable(') == 2, (
        "the locked class is set in %d places and it has to be on both the cell and the plate:"
        "\n%s" % (mark.count('toggle("locked", !takeable('), mark))
    assert 'f.classList.toggle("locked"' in mark and 'cell.classList.toggle("locked"' in mark, (
        "the class is not set on both the plate and the cell:\n%s" % mark)

    # AND THE RESOURCE STILL NEVER LIGHTS, which is the rule this one is an extension of.
    assert not re.search(r"\.tmark\.filled:hover\{[^}]*brightness\(1", tmpl), (
        "a tile's resource lights under the pointer, and it is a label with no state to enter")


def test_the_sowing_mist_is_the_question_and_stops_when_nobody_is_asking(tmpl, geo):
    """The haze marks where you may lift from: not before a seat stands there, not after the sow.

    THE OLD LINE HAD IT EXACTLY BACKWARDS AND SAID SO OUT LOUD. It read "a sow is over when the
    recording stops asking" -- and then turned the haze back ON at that moment. So the tiles you
    had just sown FROM were marked again, under a heading you had not left yet, saying "you may
    lift from here" about a question nobody was asking any more. Reported as the mist still being
    there after the sow, and reproduced on the built page before this guard existed: three tiles
    misted, lift, nothing misted, walk out, and two of them misted again.

    FOUR STATES AND THE MIDDLE TWO ARE THE POINT. Not begun; hand full; walked out but still in
    Sowing; and Action Selection afterwards. The hand and the walk cannot tell the first from the
    third -- both are empty in either -- so `WALK.leaf` is what answers: set exactly where a walk
    reaches its last node, null before one begins.

    AND A HAND SOW KEEPS ITS MIST, which is not an oversight. Nothing can say when a sow driven by
    hand is finished -- an empty hand reads as done before you have started, which is the fact
    sowDone() is built around -- so the question stays on the board.

    THE ACTION SELECTION FILM IS NOT TOUCHED. It asks a different question of the same tiles, and
    the leaf is still set when you arrive there, so a test that was not scoped to the sowing film
    would have taken that one down with it.

    Falsify: drop the leaf test; widen it past the sowing film; bring back the hand-only gate.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    sow, live = geo.SOW_PHASE, geo.LIVE_PHASE
    got = _node("\n".join([
        "var GEO = %s;" % json.dumps({"sowPhase": sow, "livePhase": live}),
        "var S = {hand: [], phase: %s};" % json.dumps(sow),
        'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
        "var NODE = {decision: null};",
        "function sowNode(){ return NODE; }",
        _function(tmpl, "filmOn"),
        "function look(){ return {sowFilm: filmOn('clerical', GEO.sowPhase, true),",
        "                        actionFilm: filmOn('clerical', GEO.livePhase, true),",
        "                        elsewhere: filmOn('clerical', GEO.sowPhase, false)}; }",
        "var out = {};",
        # ---- in Sowing, nobody has lifted: the question is on the board
        "out.notBegun = look();",
        # ---- the hand is full: it has been answered
        "S.hand = ['p1']; out.handFull = look();",
        # ---- a walk is live past its origin: still answered
        "S.hand = []; WALK.at = '0/1'; NODE = {decision: 'route'}; out.midWalk = look();",
        # ---- AN ORIGIN NODE IS NOT A SOW UNDER WAY: it is the lift being asked for
        "WALK.at = ''; NODE = {decision: 'origin'}; out.atOrigin = look();",
        # ---- walked out, still in Sowing: the reported fault
        "WALK.at = null; WALK.leaf = '0/1/2'; NODE = {decision: null}; out.walkedOut = look();",
        # ---- and in Action Selection afterwards, with the leaf still set
        "S.phase = GEO.livePhase; out.afterwards = look();",
        # ---- a sow driven by hand never sets a leaf
        "S.phase = GEO.sowPhase; WALK.leaf = null; out.byHand = look();",
        ]), "out")

    assert got["notBegun"]["sowFilm"] is True, (
        "the mist is not on the tiles a seat stands on before a sow begins, which is the one "
        "moment the question is being asked")
    assert got["atOrigin"]["sowFilm"] is True, (
        "an origin node is the lift being ASKED for, not a sow under way, and the mist is what "
        "marks the tiles it is asking about")
    assert got["handFull"]["sowFilm"] is False, (
        "the mist stays up with an acolyte in hand, marking the tile you just emptied")
    assert got["midWalk"]["sowFilm"] is False, (
        "the mist stays up mid-walk, marking every tile the sow is not asking about next to a "
        "pulse asking about one")

    # ---- THE FAULT ITSELF
    assert got["walkedOut"]["sowFilm"] is False, (
        "the mist comes back when the sow is walked out, so the tiles you sowed FROM are marked "
        "again under a heading you have not left -- which is the fault this guard is for")

    # ---- AND THE OTHER FILM IS LEFT ALONE
    assert got["afterwards"]["actionFilm"] is True, (
        "Action Selection's film is taken down with the sowing one; it asks a different question "
        "of the same tiles and the leaf is still set when you get there")

    # ---- a hand sow has no finish, so the question stays put
    assert got["byHand"]["sowFilm"] is True, (
        "a sow driven by hand loses its mist, and nothing can say when one is over")

    # ---- and a tile this seat is not on never wears one, in any state
    assert not any(v["elsewhere"] for v in got.values()), (
        "a film is shown on a tile this seat does not stand on: %s"
        % [k for k, v in got.items() if v["elsewhere"]])

    # ---- THE DECISION IS OUT WHERE IT CAN BE DRIVEN, which is why the above is possible at all.
    mark = _code(_function(tmpl, "markStanding"))
    assert "filmOn(" in mark, (
        "the decision is back inside markStanding, where it needs nine video elements and a DOM "
        "to run and no guard can reach it:\n%s" % mark)


def test_the_strip_says_which_phase_the_board_is_in(tmpl):
    """The current phase is painted, in both places a control can be current.

    THIS GUARD EXISTS BECAUSE THE BOARD SPENT TWO COMMITS NOT SAYING SO. The rule read
    `#bar button[aria-pressed="true"]` while the phase chips and the controls shared one bar. The
    move to a pane rewrote it as `#pane`, and the chips had gone the other way -- to the strip --
    so `aria-pressed` moved with every phase change and NOTHING ON SCREEN CHANGED. All four chips
    rendered identically: one background colour between them, measured on the built page.

    AND THAT IS INDISTINGUISHABLE FROM A CONFIRM THAT DOES NOTHING, which is how it was reported.
    The state was right the whole time. A guard that the controls had moved was written and
    passed; nothing asked whether the strip could still be READ, which is the whole reason the
    strip is what was left behind in it.

    Falsify: scope the rule to one of the two again.
    """
    rule = [ln for ln in tmpl.splitlines() if 'aria-pressed="true"]' in ln]
    assert rule, "nothing paints the pressed state at all"
    joined = " ".join(rule)
    for where in ("#pane", "#top"):
        assert '%s button[aria-pressed="true"]' % where in joined, (
            "%s has no rule for the control that is current, so anything current in it is drawn "
            "exactly like everything beside it: %s" % (where, rule))

    # AND THE CHIPS ARE WHERE THE STRIP'S aria-pressed COMES FROM, so the rule above has a subject.
    draw = _code(_function(tmpl, "drawPhases"))
    assert 'setAttribute("aria-pressed", String(p.key === S.phase))' in draw, (
        "the chips no longer mark which phase is current, so there is nothing for the strip's "
        "rule to paint:\n%s" % draw)


def test_the_board_opens_where_a_turn_starts_and_the_restart_is_alive_there(tmpl, geo):
    """The opening phase is the beginning of a turn, and the two copies are taken there.

    IT OPENED IN ACTION SELECTION, which is the one phase whose confirm is conditional -- so the
    board appeared with a hole in the control column where the confirm belongs and the first press
    landed on nothing. Every recording already forced the beginning of a turn and said why in its
    own comment; the page's own opening was the one thing disagreeing with a rule the board
    already stated.

    AND BOTH RESTARTS WERE DEAD UNTIL A BOUNDARY WAS CROSSED. The copies are taken on ENTRY to a
    phase, inside sowDraw, and the boot does not go through sowDraw -- so TURN_OPENED and
    PHASE_OPENED were both null on a freshly opened board, restartTurn() returned false, and the
    two marks did nothing whatever. Measured on the built page. They are taken in draw() now,
    beside the opening and before anything is drawn from them, which is the rule that line states.

    THE BOOT IS THE SECOND PLACE THEY ARE ARMED AND THERE WILL NOT BE A THIRD. sowDraw covers
    every draw after this one; between them every path on which a board comes into being is
    covered, which is what this holds.

    Falsify: open in any other phase; drop either arming from the boot; take the copies after the
    board has been drawn from.
    """
    opened = _decl(tmpl, "S")
    assert "phase: GEO.sowPhase" in opened, (
        "the board does not open at the beginning of a turn: %s"
        % [ln for ln in opened.splitlines() if "phase:" in ln])
    # READ FROM GEOMETRY, so "the beginning of a turn" is the phase geometry publishes first and
    # not a name this file agrees with by accident.
    assert geo.as_dict()["phases"][0]["key"] == geo.SOW_PHASE, (
        "geometry's first phase is %s and its sowPhase is %s"
        % (geo.as_dict()["phases"][0]["key"], geo.SOW_PHASE))
    # AND IT OPENS WITH NEITHER FACT, which is what "the beginning of a turn" now means. A board
    # that opened believing its acolytes were up would shut Dormitory's window before the first
    # press.
    for fact in ("lifted: false", "resolved: false"):
        assert fact in opened, (
            "the board opens without `%s`, so the turn starts part-way through itself" % fact)

    boot = _code(_function(tmpl, "draw"))
    for arm in ("armTurn();",):
        assert arm in boot, (
            "the boot does not take the %s copy, so the restart it feeds is dead until a "
            "boundary is crossed:\n%s" % (arm[3:-3].lower(), boot))
    assert boot.index("rememberOpening();") < boot.index("armTurn();") < boot.index("drawGrid();"), (
        "the copies are not taken between the seeding and the first draw, so they are either "
        "incomplete or already a state somebody has played with:\n%s" % boot)


def test_the_phase_strip_is_a_readout_and_the_confirm_is_the_only_door(tmpl):
    """A chip says which phase you are in. It is not a way of getting into one.

    A CHIP USED TO SET THE PHASE, and that is a second way in. The copies a restart puts a board
    back to are taken on ENTRY to a phase, so jumping to the beginning of a turn halfway through
    one took a fresh turn copy at a moment that was never a turn's opening -- and Restart Turn
    would then have put the board back to a point that never existed. One door means the copies
    are only ever taken at real boundaries.

    THEY STAY <button>, which is what carries aria-pressed and what the strip already looks like.
    What changed is that pressing one does nothing, and that it no longer looks as though it
    would: no pointer, and no hover.

    Falsify: wire a chip up again; give the strip a pointer or a hover.
    """
    draw = _code(_function(tmpl, "drawPhases"))
    assert "addEventListener" not in draw, (
        "a phase chip is wired to something again, so there are two ways into a phase and only "
        "one of them crosses a boundary:\n%s" % draw)
    assert "S.phase =" not in draw, (
        "drawPhases sets the phase, which is a draw deciding what it is drawing:\n%s" % draw)

    assert "#phases button{cursor:default}" in tmpl, (
        "the phase strip still takes a pointer, so it looks like something that can be pressed")
    hover = [ln for ln in tmpl.splitlines() if "button:hover" in ln]
    assert hover and not any("#top" in ln for ln in hover), (
        "the strip still lights under the pointer, which is a control saying it would answer: %s"
        % hover)

    # AND THE CONFIRM STILL CROSSES ALL FOUR, which is the other half of "the only door". The
    # boundaries themselves are held by test_a_turn_is_four_phases_and_the_confirm_crosses_every_
    # boundary; this is only that the mark is still wired to it.
    body = _code(tmpl)
    assert "if (name === COMMIT) e.addEventListener(\"click\"" in body, (
        "the confirm mark is no longer wired, and with the chips inert there would be no way "
        "between phases at all")


def test_a_reach_of_two_buildings_is_a_reach_of_its_own(gen):
    """Kogge, Cloisters and the two together are three reaches, and the picker names all three.

    THEY COMPOSE INTO SOMETHING NEITHER OF THEM REACHES ALONE. Kogge makes the City spokes
    passable both ways; Cloisters lets one tile be stepped over; together they reach tiles neither
    does -- the capture's own filter comment has said so since it was written: "from Construct in
    kogge_and_cloisters_2p the plain sow reaches `south`, cloisters also reaches `south_west`, and
    kogge+cloisters reaches `city`". What it could not do was record that, because the filter
    demanded a secondary of None, so those turns were counted among the ones left out.

    AND THE LABEL IS WHAT KEEPS THEM APART. The picker names a recording from its own buildings,
    and a combined recording that reported only its primary would read "kogge" beside the Kogge
    one -- which the duplicate refusal would throw out as though one of them were a mistake.

    A MISSING KEY IS A REACH OF ONE. Every recording written before the capture could name a
    secondary has no such key, and all of them are single reaches, so absent and null mean the
    same thing here and nothing had to be recorded again. That is asked of the recordings on
    disk, not assumed.

    Falsify: drop the secondary from the label; make a missing key anything but a single reach.
    """
    assert gen.sow_label({"route_building": "kogge",
                          "route_secondary_building": "cloisters"}) == "kogge + cloisters", (
        "a reach of two buildings is not named as one, so it cannot be told from either half")
    assert gen.sow_label({"route_building": "kogge"}) == "kogge", (
        "a reach of one building picked up a second name")
    assert gen.sow_label({"route_building": "cloisters"}) == "cloisters"
    assert gen.sow_label({}) == "plain", "a sow with no reach is no longer the plain one"
    # THE ORDER IS THE ORDER A TURN HAPPENS IN: what the sow reaches with, then what was asked
    # before it, then what is asked after.
    assert gen.sow_label({"route_building": "kogge", "route_secondary_building": "cloisters",
                          "start_turn_building": "dormitory",
                          "end_turn_building": "library"}) == \
        "kogge + cloisters + dormitory + library", (
        "the parts of a reach are not named in the order the turn takes them")

    # AND NO TWO RECORDINGS ON DISK SHARE A NAME, which is what the label is for.
    labels = [r["label"] for r in gen.sow_offers()]
    assert len(labels) == len(set(labels)), (
        "two recordings read the same in the picker: %s" % labels)


def test_the_capture_can_ask_for_a_reach_of_two_and_refuses_half_a_one(gen):
    """The filter takes both halves, and a secondary with no primary is refused before anything.

    THIS GUARD READS A TOOL IT CANNOT RUN. capture_sow_offers.py imports the engine, which wants
    Python 3.12 while this board builds under whatever is to hand -- the same split that keeps
    the dummy seed restated rather than imported. So what is checked is the SHAPE of the ask: the
    filter compares the secondary rather than demanding None, the flag exists, and the two ways
    of asking for half a reach are refused with a sentence rather than by the filter quietly
    matching nothing and the refusal blaming the scenario for it.

    Falsify: put `is None` back in the filter; drop the flag; let a secondary stand alone.
    """
    src = (ROOT / "ui" / "board_v2" / "sow" / "capture_sow_offers.py").read_text(encoding="utf-8")
    code = _py_code(src)

    assert "a.sow_route_secondary_building_id == secondary_building" in code, (
        "the filter still demands a secondary of None, so a reach of two buildings is counted "
        "among the turns left out and can never be recorded")
    assert "sow_route_secondary_building_id is None" not in code, (
        "the old single-reach filter is still in place somewhere")
    assert '"--secondary-building"' in code, "there is no way to ask for the second half"
    assert '"route_secondary_building": secondary_building' in code, (
        "the recording does not carry the second half, so the page cannot name it")

    # THE TWO WAYS OF ASKING FOR HALF A REACH, each refused in words.
    assert "if args.secondary_building and not args.route_building:" in code, (
        "a secondary with no primary is not refused, and the filter would ask for a primary of "
        "None beside a named secondary -- which no action carries")
    assert "args.secondary_building == args.route_building" in code, (
        "the same building may be given as both halves of a reach")

    # AND EVERY MESSAGE NAMES THE REACH THE SAME WAY, so a refusal can be matched to the ask.
    # EACH SITE BY NAME, NOT A COUNT. `>= 3` counted the definition among the callers, so
    # reverting ONE refusal to its old spelling still left three and passed -- which a mutation
    # found. The two refusals and the summary are asked for individually.
    # THE DEFINITION HAS THE SAME SHAPE AS A CALL, which is why it is taken out first -- counting
    # it among the callers is how `>= 3` came to pass with one refusal reverted.
    assert "def reach_name(route_building, secondary_building):" in code, (
        "the reach has no one name any more, so each message can spell it differently")
    calls = code.replace("def reach_name(route_building, secondary_building):", "")
    assert calls.count("reach_name(route_building, secondary_building)") == 2, (
        "the two refusals do not both name the reach they were asked for, so one of them blames "
        "the scenario for a reach it was never asked about: %d of 2"
        % calls.count("reach_name(route_building, secondary_building)"))
    assert 'reach_name(rec["route_building"], rec["route_secondary_building"])' in code, (
        "the summary does not say which reach was recorded, so a combined recording reads as "
        "though it were its primary alone")


def test_a_building_only_ever_adds_and_the_plain_routes_are_folded_in(gen):
    """Every reach offers the plain routes of its own position as well as the ones it reaches.

    THE BUG THIS EXISTS FOR WAS A SOW THAT FINISHED ITSELF. Load the Kogge scenario, lift the two
    Acolytes at Construct, and the whole sow ran into the City without being asked. At the node
    after the first Acolyte landed the plain route offers one tile and Kogge offers another, and a
    recording holding only the Kogge half had ONE answer there -- which the board reads as no
    choice at all and takes on your behalf. Using the extra movement is not mandatory; it only
    gives you the option, and a tree that has lost the plain option has lost the player's choice.

    FOLDED HERE RATHER THAN RECORDED THAT WAY. The capture keeps only turns whose sow USES the
    building it is about, which is the right thing to ask the engine -- one reach per recording,
    cleanly. The union is a question about a PLAYER rather than about a sow: what may somebody
    holding this building do. The two trees are the same tree up to the point the reach diverges,
    so laying them over each other invents nothing.

    ASKED OF THE RECORDINGS ON DISK, AND OF THEM BEFORE AND AFTER. The widening is measured by
    reading the same file twice -- raw off disk, and as sow_offers() hands it over -- because a
    superset check alone passes just as well when the fold does nothing at all.

    Falsify: drop the fold; fold the nodes but not their steps; let a reach narrow a plain step.
    """
    sows = gen.sow_offers()
    # EVERY RECORDED REACH OF EVERY POSITION, keyed by the SET of buildings its sow uses. The
    # rule is about sets: holding Kogge and Cloisters does not oblige you to use both, so what
    # the combined sow may offer includes everything each of them reaches alone. Keyed on the
    # plain sow alone, this guard watched the fold restore the plain routes and said nothing
    # about North-East and South-West, which were Cloisters' own and missing from the board.
    def reach_of(rec):
        """THE TEST'S OWN READING of which buildings a sow uses, spelled out here rather than
        borrowed from the generator.

        A GUARD THAT ASKS THE FUNCTION UNDER TEST WHAT TO EXPECT AGREES WITH IT BY CONSTRUCTION,
        and this one did: dropping the second building from buildings_of left every assertion
        below green, because the guard then also thought the combined sow was a reach of one and
        looked for nothing more. So the set is read off the recording here, and the build's
        version of it is checked against this one rather than trusted as it.
        """
        return frozenset(b for b in (rec.get("route_building"),
                                     rec.get("route_secondary_building")) if b)

    byset = {}
    for r in sows:
        assert gen.buildings_of(r) == reach_of(r), (
            "the build reads the %s recording as a reach of %s while its own keys say %s, so "
            "which trees fold into which is decided by the wrong set"
            % (gen.sow_label(r), sorted(gen.buildings_of(r)), sorted(reach_of(r))))
        byset.setdefault(gen.position_of(r), {})[reach_of(r)] = r
    reaches = [r for r in sows if reach_of(r)]
    assert reaches, "no reach is recorded at all, so this guard is asking nothing"

    folded = declinable = 0
    for rec in reaches:
        for smaller, base in sorted(byset[gen.position_of(rec)].items(),
                                    key=lambda kv: len(kv[0])):
            if not smaller < reach_of(rec):
                continue
            folded += 1
            for nid, node in base["nodes"].items():
                mine = rec["nodes"].get(nid)
                assert mine is not None, (
                    "the %s sow has no node %s, which the %s sow of its own position has -- so a "
                    "route reachable with less than it holds cannot be walked while holding more"
                    % (gen.sow_label(rec), nid, gen.spell_reach(smaller)))
                if mine["decision"] != node["decision"]:
                    # THE ONE MISMATCH THAT IS AN OFFER RATHER THAN A DISAGREEMENT. Kogge only adds
                    # routes on the shared part of the tree, so it asks the same question at every
                    # node the two share; Cloisters adds a STEP -- one tile further, paid for by an
                    # acolyte already standing -- where the plain sow is already finished. Both are
                    # the engine's answers about one path, so the longer one keeps its tiles and
                    # gains `skip`, pointing at the plain leaf kept beside it. Without that the
                    # extra step is compulsory, and a sow that must use the building is the
                    # auto-completed sow wearing a different hat.
                    #
                    # EITHER SPELLING, because the tree is keyed on the candidate route now: the
                    # extra tile is walked, so the node asks `route`. Keyed on the route the sow
                    # KEPT it asked `omit`, which a fold can still land on -- a plain sow with more
                    # acolytes can run out where a Cloisters one is choosing what to give up.
                    assert (node["decision"] == "selected_duty"
                            and mine["decision"] in ("omit", "route")), (
                        "%s asks %r in the %s sow of %s and %r in the %s one"
                        % (nid, node["decision"], gen.spell_reach(smaller), rec["scenario"],
                           mine["decision"], gen.sow_label(rec)))
                    done = mine.get("skip")
                    assert done, (
                        "%s of the %s sow asks which tile was stepped over where the %s sow is "
                        "FINISHED, and offers no way to decline it -- so holding the building makes "
                        "the extra step compulsory"
                        % (nid, gen.sow_label(rec), gen.spell_reach(smaller)))
                    assert set(node.get("lit") or []) <= set(rec["nodes"].get(done, {}).get("lit")
                                                             or []), (
                        "declining the skip at %s does not offer what the %s sow finishes with: %s"
                        % (nid, gen.spell_reach(smaller), rec["nodes"].get(done)))
                    assert rec["nodes"].get(done, {}).get("decision") == "selected_duty", (
                        "declining the skip at %s does not land on a finished sow: %s"
                        % (nid, rec["nodes"].get(done)))
                    declinable += 1
                    continue
                for where, to in (node.get("next") or {}).items():
                    assert (mine.get("next") or {}).get(where) == to, (
                        "%s on %r goes to %r in the %s sow and to %r in the %s one, so holding more "
                        "buildings has taken a route away"
                        % (nid, where, to, gen.spell_reach(smaller),
                           (mine.get("next") or {}).get(where), gen.sow_label(rec)))
                assert set(node.get("lit") or []) <= set(mine.get("lit") or []), (
                    "%s lights fewer tiles in the %s sow than in the %s sow of the same position"
                    % (nid, gen.sow_label(rec), gen.spell_reach(smaller)))
    assert folded, (
        "no reach has a smaller reach of its own position, so nothing was folded and every "
        "assertion above asked nothing")
    # AND EVERY SUBSET THAT IS MISSING IS NAMED, with the capture to run. A reach whose smaller
    # reaches are not all recorded cannot offer everything a player holding it may do -- that is
    # how lifting from the City came to pulse every tile but North-East and South-West -- and a
    # board that is quietly short of options is the hardest kind of wrong to notice.
    told = " ".join(gen.SOW_NOTES)
    for rec in reaches:
        here = byset[gen.position_of(rec)]
        for sub in gen.subsets_of(reach_of(rec)):
            if sub == reach_of(rec) or sub in here:
                continue
            assert "no %s sow of %s" % (gen.spell_reach(sub), rec["scenario"]) in told, (
                "the %s sow has no %s sow of %s to fold in and the build does not say so, so "
                "the board is short of options and silent about it: %s"
                % (gen.sow_label(rec), gen.spell_reach(sub), rec["scenario"], gen.SOW_NOTES))
    # AND ONE OF THEM IS A QUESTION THAT MAY BE DECLINED, which is the Cloisters half of this and
    # has its own branch above. It holds because a Cloisters reach is recorded on a position that
    # also has a plain sow -- duty_sow_offers_kogge_cloisters.json beside duty_sow_offers.json.
    assert declinable, (
        "no skip anywhere may be declined, so either no Cloisters reach shares a position with a "
        "plain sow or the fold stopped making its question optional")

    # AND SOMEWHERE THE CHOICE COMES BACK. Read off disk, the Kogge tree has one step at the node
    # Adam's sow ran through; read as the page gets it, that node has two. Without this the fold
    # could be a no-op and the superset above would still hold, because a tree is a superset of
    # itself.
    # KEYED ON THE RECORDING AND NOT ON ITS REACH NAME, because a reach name is not a key: the
    # Cloisters sow of cloisters_loop_2p and the Cloisters sow of kogge_and_cloisters_2p are both
    # "cloisters", so a dict keyed that way holds one of them and this guard then looked up the
    # other one's nodes in it and raised. Position plus reach is what the fold itself keys on and
    # is unique by construction.
    after = {(gen.position_of(r), reach_of(r)): r for r in sows}
    gained = []
    for path in sorted(gen.SOW_DIR.glob(gen.SOW_GLOB)):
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not reach_of(raw):
            continue
        if not any(s < reach_of(raw) for s in byset[gen.position_of(raw)]):
            continue
        for nid, node in raw["nodes"].items():
            was = set(node.get("next") or {})
            now = set(after[(gen.position_of(raw), reach_of(raw))]["nodes"][nid]
                      .get("next") or {})
            if now > was:
                gained.append((raw["scenario"], sorted(reach_of(raw)), nid, sorted(now - was)))
    assert gained, (
        "no node of any reach gained a step it did not have on disk, so the extra movement is "
        "still the only thing on offer where it applies and the sow has no choice left to make")


def test_two_recordings_merge_only_if_they_are_of_the_same_board(gen):
    """The position is what keeps two boards apart, and the fold refuses where they disagree.

    THE CLOISTERS RECORDING IS OF A DIFFERENT BOARD. It was taken on `cloisters_loop_2p` and the
    plain one on `kogge_and_cloisters_2p`, with different Acolytes on the tiles -- laid over each
    other their trees disagree about what several nodes are even asking. So a merge is conditional
    on the position, and the build SAYS which recordings it could not help: the note names the
    reach and the scenario a plain sow is wanted of.

    AND WHERE TWO OF ONE POSITION DISAGREE IT STOPS. A node asking a different question, a step
    going somewhere else, a different building committed, a different starting place: each one is
    the build refusing rather than preferring a half, because silently preferring one would be
    this file inventing a rule about a game it does not referee.

    Falsify: drop a field from the position; let any disagreement through; make a refusal a note.
    """
    def rec(**kw):
        made = {"scenario": "s", "seat": 0, "acolytes": {"a": 1}, "dummies": None,
                "duty_tiles": {"north": "clerical"}, "start_turn_building": None,
                "end_turn_building": None, "root": "0", "positions": {"a": 1},
                "nodes": {"0": {"decision": "origin", "next": {"a": "1"}, "lit": ["a"],
                                "took": 2}}}
        made.update(kw)
        return made

    # EVERY FIELD OF THE POSITION HAS TO COUNT, or two different boards are laid over each other.
    for field, other in (("scenario", "t"), ("seat", 1), ("acolytes", {"a": 2}),
                         ("dummies", {"d": 1}), ("duty_tiles", {"north": "taxation"}),
                         ("start_turn_building", "dormitory"), ("end_turn_building", "library")):
        assert gen.position_of(rec()) != gen.position_of(rec(**{field: other})), (
            "%r does not count towards what board a recording was taken on, so a reach would be "
            "folded into a plain sow of a different board" % field)
    assert gen.position_of(rec()) == gen.position_of(rec()), "a position is not even its own"

    # A REACH WITH NO PLAIN SOW OF ITS POSITION IS A NOTE: not a fold, and not a failure either.
    notes = gen.fold_in_the_smaller_reaches([rec(route_building="kogge", scenario="t"), rec()])
    assert len(notes) == 1 and "has no plain sow of" in notes[0], (
        "a reach of a position nothing else was recorded on is not reported: %s" % notes)
    assert "kogge" in notes[0] and "t" in notes[0], (
        "the note does not say which reach or which scenario to record: %s" % notes[0])
    assert "--scenario t" in notes[0], (
        "the note does not say what to run to fix it, which is the whole use of noticing: %s"
        % notes[0])

    # AND ONE THAT HAS A PLAIN SOW OF ITS POSITION GAINS ITS STEPS, ITS LIGHTS AND ITS KEYS.
    reach = rec(route_building="kogge",
                nodes={"0": {"decision": "origin", "next": {"b": "2"}, "lit": ["b"]},
                       "7": {"decision": "leaf", "next": {}}})
    notes = gen.fold_in_the_smaller_reaches([rec(), reach])
    assert reach["nodes"]["0"]["next"] == {"a": "1", "b": "2"}, (
        "the plain step was not folded in: %s" % reach["nodes"]["0"])
    assert reach["nodes"]["0"]["lit"] == ["a", "b"], (
        "the two trees' lit tiles were not unioned: %s" % reach["nodes"]["0"])
    assert reach["nodes"]["0"]["took"] == 2, (
        "a key the plain tree carries and the reach does not was dropped rather than copied")
    assert "7" in reach["nodes"], "the reach lost a node of its own"
    assert notes and "only ever adds" in notes[0], (
        "the fold does not say what it folded: %s" % notes)

    # EVERY WAY THE TWO CAN DISAGREE, EACH REFUSED IN WORDS.
    for says, bad in (
            ("do not start in the same place", rec(route_building="kogge", root="9")),
            ("not of the same board",
             rec(route_building="kogge", nodes={"0": {"decision": "leaf", "next": {}}})),
            ("goes to",
             rec(route_building="kogge", nodes={"0": {"decision": "origin",
                                                      "next": {"a": "9"}}})),
            ("disagrees about",
             rec(route_building="kogge", nodes={"0": {"decision": "origin",
                                                      "next": {"a": "1"}, "took": 3}}))):
        with pytest.raises(SystemExit) as stopped:
            gen.fold_in_the_smaller_reaches([rec(), bad])
        assert says in str(stopped.value), (
            "the fold stopped for the wrong reason, or not where it should: %r is not in %r"
            % (says, str(stopped.value)))

    # AND THE ONE MISMATCH THAT IS AN OFFER: a question where the plain sow is finished. The
    # plain leaf is kept beside the question under an id saying nothing was omitted, and `skip`
    # points at it -- which is what the confirm then follows.
    def leafed(**kw):
        """A sow of this position that is FINISHED at node 0, which is what makes the question
        asked there declinable. Its nodes may be given, because two smaller sows finishing at one
        point with different duties is a case nothing on disk covers."""
        made = rec(**kw)
        if "nodes" not in kw:
            made["nodes"] = {"0": {"decision": "selected_duty", "lit": [1], "next": {}}}
        return made

    asked = rec(route_building="kogge",
                nodes={"0": {"decision": "omit", "lit": [3], "next": {"3": "0|3"}},
                       "0|3": {"decision": "selected_duty", "lit": [1], "next": {}}})
    gen.fold_in_the_smaller_reaches([leafed(), asked])
    assert asked["nodes"]["0"].get("skip") == "0|none", (
        "the question offers no way out, so holding the building makes the extra step "
        "compulsory: %s" % asked["nodes"]["0"])
    assert asked["nodes"].get("0|none") == {"decision": "selected_duty", "lit": [1], "next": {}}, (
        "declining does not land on the plain sow's own leaf: %s"
        % asked["nodes"].get("0|none"))
    assert asked["nodes"]["0"]["lit"] == [3], (
        "the question lost its own tiles when it gained a way out: %s" % asked["nodes"]["0"])

    # AND TWO SMALLER SOWS CAN BOTH FINISH WHERE THE QUESTION IS ASKED. The plain sow of a
    # position is folded in before the Kogge one, so the second arrival finds the way out already
    # made -- and what it finishes with has to be added to it rather than dropped. On the
    # recordings as they stand the two agree, so nothing on disk asks this; a mutation that threw
    # one of them away was invisible until this drove it.
    both = rec(route_building="kogge", route_secondary_building="cloisters",
               nodes={"0": {"decision": "omit", "lit": [3], "next": {"3": "0|3"}},
                      "0|3": {"decision": "selected_duty", "lit": [1], "next": {}}})
    gen.fold_in_the_smaller_reaches([
        leafed(),
        leafed(route_building="kogge",
               nodes={"0": {"decision": "selected_duty", "lit": [2], "next": {}}}),
        both])
    assert both["nodes"]["0"].get("skip") == "0|none", (
        "the question offers no way out: %s" % both["nodes"]["0"])
    assert both["nodes"]["0|none"]["lit"] == [1, 2], (
        "declining lands on what ONE smaller sow finishes with and not on both, so a duty the "
        "plain sow resolves there or one the Kogge sow resolves there is lost: %s"
        % both["nodes"]["0|none"])

    # AND THE SAME FACT MET FROM THE OTHER SIDE. The fold is a union and a union has no order:
    # at `7/0` the smaller sow is finished and the bigger one asks which tile was stepped over,
    # and at `0/1/2` the Cloisters sow asks while the tree it is folded into is ALREADY finished
    # there -- because the plain sow went in first and left its leaf behind. Reading one
    # direction only made the second a flat refusal, and the build stopped on a recording that
    # was perfectly good. So whichever of the two carries the question is what the node becomes.
    mirror = rec(route_building="kogge", route_secondary_building="cloisters",
                 nodes={"0": {"decision": "selected_duty", "lit": [1], "next": {}}})
    gen.fold_in_the_smaller_reaches([
        leafed(route_building="cloisters",
               nodes={"0": {"decision": "omit", "lit": [3], "next": {"3": "0|3"}},
                      "0|3": {"decision": "selected_duty", "lit": [2], "next": {}}}),
        mirror])
    assert mirror["nodes"]["0"]["decision"] == "omit", (
        "the question a smaller sow asks was dropped because the tree it folds into was already "
        "finished there, so stepping a tile over became unreachable: %s" % mirror["nodes"]["0"])
    assert mirror["nodes"]["0"].get("skip") == "0|none", (
        "the adopted question offers no way out, so it is compulsory: %s" % mirror["nodes"]["0"])
    assert mirror["nodes"].get("0|none") == {"decision": "selected_duty", "lit": [1],
                                            "next": {}}, (
        "the finished sow that was already there did not move beside the question: %s"
        % mirror["nodes"].get("0|none"))
    assert "0|3" in mirror["nodes"], (
        "the question was adopted without the answers it leads to: %s" % sorted(mirror["nodes"]))

    # AND IT WILL NOT WRITE OVER A NODE OF ANOTHER KIND on that id, because one already there is
    # a real answer and keeping the finished sow by losing it would trade one for the other. Two
    # FINISHED sows on that id are not this -- they are unioned, just above. Nothing on disk has
    # such a clash; this is the only thing that asks.
    with pytest.raises(SystemExit) as stopped:
        gen.fold_in_the_smaller_reaches([
            leafed(),
            rec(route_building="kogge",
                nodes={"0": {"decision": "omit", "lit": [3], "next": {"3": "0|3"}},
                       "0|3": {"decision": "selected_duty", "lit": [1], "next": {}},
                       "0|none": {"decision": "route", "lit": [5], "next": {"5": "0|3"}}})])
    assert "already has a" in str(stopped.value), (
        "a node of another kind is written over to keep the finished sow, so a recorded answer "
        "is thrown away: %s" % stopped.value)

    # AND THE BUILD READS THE NOTES OUT, because a reach folded not at all is otherwise silent.
    src = _py_code((TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8"))
    assert "SOW_NOTES[:] = fold_in_the_smaller_reaches(out)" in src, (
        "the fold is not run over the recordings the page is handed")
    assert "for n in SOW_NOTES:" in src, (
        "the build never prints the notes, so a reach with no plain sow of its position would "
        "ship with the extra movement as the only thing on offer and say nothing about it")


def test_a_skip_that_may_be_declined_is_an_offer_and_not_an_errand(tmpl, geo):
    """Where the plain sow is finished, naming the tile it stepped over is optional.

    CLOISTERS DOES NOT ADD A ROUTE, IT ADDS A QUESTION, and that is the one thing a union of two
    recordings cannot simply widen. Kogge's tree asks the same question as the plain one at every
    shared node, so folding it in was arithmetic; Cloisters replaces a FINISHED sow with "which
    tile did you step over". Both are the engine's answers about the same path -- the plain
    recording holds `7/0` as a complete sow and the Kogge+Cloisters one holds it as a question --
    so a board that only ever asks the question has taken away a legal way to have sown. That is
    the sow which walked itself into the City, in the last place it could still happen.

    SO THE QUESTION KEEPS ITS TILES AND GAINS A WAY OUT: `skip`, the key a relocation already
    carries for exactly this, pointing at the plain sow's own leaf. Three things have to agree
    about it and are driven here together, because any two of them agreeing is the shape this
    board's bugs come in: the confirm is OFFERED, pressing it ENDS THE SOW at that leaf, and the
    line SAYS the sow is already complete. A confirm that works and says nothing is the bug that
    was reported as the phase strip not advancing.

    AND A FORCED SKIP IS STILL ANSWERED, A DECLINABLE ONE NEVER. The page answers an `omit` with
    one option itself, because a question with one answer is a click that teaches nothing -- but
    one option PLUS declining is two answers, and taking the one would be choosing again.

    liftFrom and dropAt are stubbed to true. They move figures; the subject here is which node
    the walk stops at, and a real placement would only decide whether the step happened at all.

    Falsify: withhold the confirm at a declinable skip; let the confirm leave the walk running;
    leave the line reading like the compulsory question; auto-answer a declinable skip; make a
    skip declinable without the plain leaf behind it.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    leaf = {"decision": "selected_duty", "lit": [4], "next": {}}
    rec = {"root": "", "positions": ["city", "north", "north_east", "east", "south_east",
                                     "south", "south_west", "west", "north_west"],
           "nodes": {
               # A ROUTE INTO EACH OF THE TWO KINDS OF SKIP, so the walk arrives the way it does
               # on the board rather than being placed at the node by hand.
               "": {"decision": "route", "lit": [1, 2], "next": {"1": "open", "2": "shut"}},
               "open": {"decision": "omit", "lit": [3], "next": {"3": "took"},
                        "skip": "plain"},
               "shut": {"decision": "omit", "lit": [3], "next": {"3": "took"}},
               "wide": {"decision": "omit", "lit": [3, 7], "next": {"3": "took", "7": "took"},
                        "skip": "plain"},
               "took": dict(leaf), "plain": dict(leaf)}}

    got = _node("\n".join([
        "var SOW = %s;" % json.dumps(rec),
        "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
        "var GEO = %s;" % json.dumps({"sowPhase": geo.SOW_PHASE,
                                      "livePhase": geo.LIVE_PHASE, "lines": {}}),
        'var S = {seat: 0, hand: [], occupancy: {}, offers: {}, phase: GEO.sowPhase};',
        'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
        "function liftFrom(){ return true; } function dropAt(){ return true; }"
        " function placeExtra(){ return true; }"
        " function takeBackFrom(){ return true; }",
        "function relocStep(){ return null; } function placeName(){ return \"somewhere\"; }",
        "function sowStopRun(){} function setWalk(w){ WALK = w; } function sowDraw(){}",
        # THE OTHER BOUNDARY IS STUBBED AND THE SOW'S IS THE PAGE'S OWN, because the gesture
        # under test is the confirm pressed in Sowing. The one it does not take would drag a
        # phase's worth of state in with it.
        "function commitTurn(){ return true; }",
        "function endTurn(){ return true; }",
        "function declineReturn(){ return false; }",
        "function crossToAction(){ S.phase = GEO.livePhase; sowDraw(); return true; }",
        "var SOW_ASKS = %s;" % _decl(tmpl, "SOW_ASKS"),
        _function(tmpl, "sowSlug"), _function(tmpl, "sowPos"), _function(tmpl, "sowNode"),
        _function(tmpl, "offersFrom"), _function(tmpl, "askedIn"), _function(tmpl, "refusable"),
        _function(tmpl, "sowRefusable"), _function(tmpl, "sowFinishedItself"),
        _function(tmpl, "declinableSkip"), _function(tmpl, "declineSkip"),
        _function(tmpl, "sowDone"), _function(tmpl, "sowLine"), _function(tmpl, "sowStep"),
        # confirmable() now also answers a waiting hire. These harnesses are about phases
        # and sows, so the state is declared empty; without it the first clause throws.
        _function(tmpl, "committable"), _function(tmpl, "confirmable"),
        _function(tmpl, "advancePhase"),
        "var out = {};",
        # ---- the walk arrives at a skip it may decline, and the board offers the way out
        'WALK.at = "wide";',
        "out.offered = {done: sowDone(), says: sowLine(), declinable: declinableSkip(),"
        " lit: sowNode().lit.slice()};",
        # ---- and pressing it ends the sow where the plain one ends
        "declineSkip();",
        "out.declined = {at: WALK.at, leaf: WALK.leaf, done: sowDone()};",
        # ---- a skip with no way out is the question it always was
        'WALK = {at: "shut", rel: null, leaf: null, shown: null, why: ""};',
        "out.compulsory = {done: sowDone(), says: sowLine(), declinable: declinableSkip()};",
        # ---- AND NOTHING IS ANSWERED ON THE WAY THROUGH: one tile and no way out still stops
        'WALK = {at: "", rel: null, leaf: null, shown: null, why: ""};',
        'sowStep(sowSlug(2));',
        "out.forced = {at: WALK.at, leaf: WALK.leaf};",
        # ---- and one tile WITH a way out does not even tempt it
        'WALK = {at: "", rel: null, leaf: null, shown: null, why: ""};',
        'sowStep(sowSlug(1));',
        "out.spared = {at: WALK.at, leaf: WALK.leaf};",
        # ---- AND THE GESTURE ITSELF, through the page's own confirm rather than by calling the
        # decline directly: the sow has to END at the plain leaf before the boundary is crossed,
        # because the leaf is the address the rest of the turn is looked up against.
        'WALK = {at: "wide", rel: null, leaf: null, shown: null, why: ""};',
        # AND SOMEBODY HAS BEEN PICKED UP, because a skip is asked part-way through a sow and a
        # board that had lifted nobody could not have reached this question at all.
        "S.phase = GEO.sowPhase; S.lifted = true;",
        # ---- AND THE SOW MUST NOT CROSS ITSELF WHILE THIS IS STILL OPEN. The hand is empty by
        # the time a skip is asked -- measured: a Cloisters sow asks it with nobody left in the
        # air -- so a crossing that only counted the hand would carry the board into Action and
        # answer an optional question by walking past it.
        "out.finishedAtSkip = sowFinishedItself();",
        "out.confirmed = {moved: advancePhase(), phase: S.phase, at: WALK.at, leaf: WALK.leaf};",
        # and once it has been answered, the same sow IS finished
        "out.finishedAfter = (S.phase = GEO.sowPhase, sowFinishedItself());",
        ]), "out")

    assert got["offered"]["declinable"] is True, (
        "a skip with a plain leaf behind it does not read as declinable: %s" % got["offered"])
    assert got["offered"]["done"] is True, (
        "the confirm is withheld where the plain sow is already finished, so naming the tile "
        "stepped over is compulsory after all: %s" % got["offered"])
    assert got["offered"]["lit"] == [3, 7], (
        "the tiles stopped being offered when the question became optional, which is the other "
        "half of it taken away: %s" % got["offered"])
    assert got["offered"]["says"] != got["compulsory"]["says"], (
        "the board reads the same whether the question may be declined or not, so an enabled "
        "confirm beside it is a secret: %r" % got["offered"]["says"])
    assert "confirm" in got["offered"]["says"], (
        "the line does not say the confirm is the way out: %r" % got["offered"]["says"])

    assert got["declined"] == {"at": None, "leaf": "plain", "done": True}, (
        "declining the skip does not end the sow at the plain leaf: %s" % got["declined"])

    assert got["compulsory"]["declinable"] is False and got["compulsory"]["done"] is False, (
        "a skip with no plain leaf behind it may be walked away from, so a question the engine "
        "does require is skippable: %s" % got["compulsory"])

    assert got["forced"] == {"at": "shut", "leaf": None}, (
        "a skip with one answer was taken on the way through -- which it used to be, while the "
        "answer moved nobody. Keyed on the candidate it LIFTS AN ACOLYTE OFF THE BOARD, so taking "
        "it empties a tile the player never pressed: %s" % got["forced"])
    assert got["spared"]["at"] == "open" and got["spared"]["leaf"] is None, (
        "a skip that may be declined was answered for the player because it offered one tile -- "
        "one tile plus declining is two answers: %s" % got["spared"])

    assert got["finishedAtSkip"] is False, (
        "the sow counts itself finished while a skip is still open, so the board crosses into "
        "Action and the question is answered by being walked past")
    assert got["finishedAfter"] is True, (
        "the sow never counts itself finished, so nothing would ever cross without a press")
    assert got["confirmed"] == {"moved": True, "phase": geo.LIVE_PHASE, "at": None,
                                "leaf": "plain"}, (
        "pressing the confirm at a declinable skip does not end the sow at the plain leaf before "
        "it crosses into Action Selection, so the rest of the turn is looked up against a sow "
        "abandoned mid-question: %s" % got["confirmed"])


def test_two_recordings_of_one_reach_are_told_apart_by_their_scenario(gen):
    """A reach is not a unique name, and the scenario is added only where it has to be.

    TWO POSITIONS CAN HOLD THE SAME REACH. The Cloisters sow of cloisters_loop_2p and the
    Cloisters sow of kogge_and_cloisters_2p are both "cloisters" and are different boards, and
    both have to exist -- the second is what the combined Kogge+Cloisters sow needs folded into
    it, because stepping a tile over without using Kogge is a thing a player holding both may do.
    Lifting from the City in that scenario pulsed every tile but North-East and South-West for
    exactly that reason.

    SO THE SCENARIO IS ADDED WHERE A NAME WOULD BE SHOWN TWICE, TO BOTH OF THEM, AND NOWHERE
    ELSE. A picker whose entries all grew a scenario would be a worse picker, and one that
    disambiguated only the second of a pair would hide which board the first was of.

    AND IT SAYS THE SCENARIO IS A BOARD. With a dot between them -- "cloisters \u00b7
    kogge_and_cloisters_2p" -- the entry read as the reach that uses BOTH buildings, because the
    scenario is named after the buildings it owns and the reader is left to guess which half of
    the label is which. Two readers out of two picked it over "kogge + cloisters" and reported
    the Kogge routes as missing; they were not missing, that entry is the Cloisters reach. So the
    reach comes first and the board is parenthesised behind the word "on".

    Falsify: name every recording with its scenario; name only the second of a pair; leave two
    of one reach reading alike; put the board where it could be read as part of the reach.
    """
    def rec(name, scenario, **kw):
        made = {"scenario": scenario, "route_building": name}
        made.update(kw)
        return made

    one = [rec("cloisters", "a"), rec("kogge", "b"), rec(None, "c")]
    gen.sow_labels(one)
    assert [r["label"] for r in one] == ["cloisters", "kogge", "plain"], (
        "a reach that reads once is not left alone: %s" % [r["label"] for r in one])

    # AND THE BOARD CANNOT BE READ AS PART OF THE REACH. "cloisters + kogge_and_cloisters_2p"
    # or "cloisters \u00b7 kogge_and_cloisters_2p" both read as a reach of two things, which is
    # how this entry came to be chosen instead of "kogge + cloisters".
    pair = [rec("cloisters", "kogge_and_cloisters_2p"), rec("cloisters", "cloisters_loop_2p")]
    gen.sow_labels(pair)
    for r in pair:
        shown = r["label"]
        assert shown.startswith("cloisters ("), (
            "the reach is not the first thing the entry says, so the board can be read as part "
            "of it: %r" % shown)
        assert shown.endswith(")") and ("on %s" % r["scenario"]) in shown, (
            "the board is not marked as a board: %r" % shown)
        assert " + " not in shown, (
            "the entry reads as a reach of two things: %r" % shown)

    two = [rec("cloisters", "a"), rec("cloisters", "b"), rec("kogge", "b")]
    gen.sow_labels(two)
    assert [r["label"] for r in two] == ["cloisters (on a)", "cloisters (on b)", "kogge"], (
        "two recordings of one reach are not told apart, or the one that reads once was dragged "
        "along with them: %s" % [r["label"] for r in two])

    # AND IT IS THE SHOWN NAME THE BUILD REFUSES COLLISIONS ON, which the build's own refusal
    # does over the real recordings; here it is only that the names come out distinct.
    found = gen.sow_offers()
    shown = [r["label"] for r in found]
    assert len(set(shown)) == len(shown), "two recordings read alike in the picker: %s" % shown
    assert all(r.get("label") for r in found), (
        "a recording reached the page with no name at all: %s" % shown)


def test_a_building_you_do_not_use_changes_nothing(gen):
    """Two boards differing only in a building the sow does not use answer the same sow.

    THIS IS THE RULE THE WHOLE SUBSET FOLD RESTS ON, and it was an inference until the board
    that owns Kogge alone was recorded. kogge_2p is kogge_and_cloisters_2p with Cloisters taken
    off player one and nothing else changed -- same deal, same Acolytes, same dummies -- so its
    plain sow and its Kogge sow are the same questions asked of a player who owns one more
    building they are not using. The engine answers them identically, node for node. "A building
    only ever adds" is measured here rather than reasoned from, which matters because every
    reach on this board is assembled out of smaller reaches on the strength of it.

    READ RAW OFF DISK, because sow_offers() folds and a fold is perfectly capable of making two
    trees agree where the engine did not. What is checked is what the ENGINE said.

    AND IT IS NOT A CLAIM THAT THE TWO POSITIONS ARE IDENTICAL. The plain capture recorded 55
    turns on the board that owns both and 54 on the board that owns one, so a turn exists on the
    first that the second has not got; it projects to the same sow decisions. The rule holds for
    the PROJECTION, which is all this board draws, and the turn counts are left out of the
    comparison deliberately rather than by oversight.

    Falsify: change one of the two boards' deal or Acolytes; compare the folded trees instead of
    the recorded ones; let a node differ.
    """
    raw = [json.loads(p.read_text(encoding="utf-8"))
           for p in sorted(gen.SOW_DIR.glob(gen.SOW_GLOB))]

    def board_but_for_the_scenario(rec):
        """Everything that makes two recordings the same question, except which board it was."""
        return (rec["seat"],
                json.dumps(rec["acolytes"], sort_keys=True),
                json.dumps(rec.get("dummies"), sort_keys=True),
                json.dumps(rec.get("duty_tiles"), sort_keys=True),
                rec.get("start_turn_building"), rec.get("end_turn_building"),
                json.dumps(sorted(b for b in (rec.get("route_building"),
                                              rec.get("route_secondary_building")) if b)))

    groups = {}
    for rec in raw:
        groups.setdefault(board_but_for_the_scenario(rec), []).append(rec)
    twins = [g for g in groups.values() if len(g) > 1]
    assert twins, (
        "no two recordings are the same sow on two boards, so this guard is asking nothing -- "
        "the pair is the plain and Kogge sows of kogge_2p beside those of "
        "kogge_and_cloisters_2p, and it exists to measure the rule the fold is built on")

    for group in twins:
        first = group[0]
        for other in group[1:]:
            where = "the %s sow of %s and of %s" % (gen.sow_label(first), first["scenario"],
                                                    other["scenario"])
            assert first["root"] == other["root"], "%s do not start in the same place" % where
            assert first["positions"] == other["positions"], "%s are not the same ring" % where
            assert set(first["nodes"]) == set(other["nodes"]), (
                "%s offer different nodes: %s"
                % (where, sorted(set(first["nodes"]) ^ set(other["nodes"]))))
            for nid in sorted(first["nodes"]):
                assert first["nodes"][nid] == other["nodes"][nid], (
                    "%s disagree at %s, so owning a building the sow DOES NOT USE changes what "
                    "the engine offers -- and every reach on this board is assembled out of "
                    "smaller reaches on the strength of that not happening:\n  %s\n  %s"
                    % (where, nid, first["nodes"][nid], other["nodes"][nid]))


def test_the_status_line_is_as_wide_as_the_two_cards_it_stands_over(geo):
    """The line follows the cards, not the module.

    IT SPANNED THE WHOLE MODULE and that was wrong at both ends. A long line ran out over the
    controls column, which belongs to nothing the line says -- the Give Alms description ran off
    the right edge of the board and was clipped there. And a short one floated in the middle of a
    width nothing else uses, so its first word landed somewhere different every phase.

    THE CARDS ARE WHAT IT IS READ AGAINST. It sits directly above them, it describes the choice
    they show, and they are the widest thing under it, so their span is its span: two cards and
    the gap between them.

    DERIVED, NOT TYPED. The width is written where ART_W is measured rather than beside STATUS,
    which is declared a long way above it -- a number typed in both places is one that disagrees
    the first time either moves.

    AND EVERY LINE IT CAN HOLD FITS. The widest is the return's, about 557 at this size against
    the 1004 the cards leave, so nothing it says needs to wrap or be cut. Measured in the browser
    rather than asserted here, which is why this holds the WIDTH and not the fitting.

    Falsify: put WORK_W back; type the number; move the line off the cards' left edge.
    """
    want = 2 * geo.ART_W + geo.ART_GAP
    assert geo.STATUS["width"] == want, (
        "the status line is %d wide and the two cards it stands over span %d, so it is measured "
        "against something else" % (geo.STATUS["width"], want))
    assert geo.STATUS["width"] != geo.WORK_W, (
        "the status line is back to the module's full width, which runs it out over the controls")
    assert geo.STATUS["x"] == geo.X0, (
        "the line starts at %d and the cards at %d, so they do not share a left edge"
        % (geo.STATUS["x"], geo.X0))

    # AND THE PAGE IS HANDED THAT NUMBER rather than working one out of its own.
    assert geo.as_dict()["status"]["width"] == want, (
        "the page is handed a status width of %s where geometry holds %d"
        % (geo.as_dict()["status"]["width"], want))


def test_the_canvases_are_named_once_and_the_board_asks_for_the_list(tmpl):
    """The three canvases live in canvas_check/, and the board reads them from there.

    THE WHOLE POINT OF PUTTING THIS ON THE BOARD IS THAT IT CANNOT FALL OUT OF DATE, and three
    integers typed into a second file is exactly how it would. ui/render/gen_game_view.py owns
    what a canvas IS; canvas_check/ owns which three this project measures against; the board
    asks the second, which asks the first. So this guard refuses a literal width in the board's
    generator even if the numbers happen to agree today -- agreeing today is what a copied
    constant always does.

    AND A MISSING TOOL IS A BOARD WITHOUT THE CHECK, NOT A BUILD THAT REFUSES. canvas_check is a
    measuring instrument and rightly will not write itself with no numbers; the board is the
    game, and the check is one thing on it. bundled_canvases() therefore returns an empty list
    and a note, which is the rule every other absent picture on this page is already held to --
    and the page reads an empty list as "there is no canvas check" rather than drawing nothing
    at a size nobody measured.

    Falsify: type the widths into the generator; raise instead of noting when the tool is gone;
    hand the page a list it did not get from the tool.
    """
    check = _load("generate_canvas_check", where=TOOL.parent / "canvas_check")
    widths = check.CANVAS_WIDTHS
    assert len(widths) >= 2 and all(isinstance(w, int) for w in widths), (
        "canvas_check no longer names its widths in one place: %r" % (widths,))

    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    body = src[src.index("def bundled_canvases("):]
    body = body[:body.index("\ndef ")]
    copied = [w for w in widths if str(w) in body]
    assert not copied, (
        "the board's generator carries the canvas widths %s itself, so the two lists can "
        "disagree the first time one of them moves" % copied)

    # WHAT THE PAGE IS HANDED IS WHAT THE TOOL SAYS, not a reshaped copy of it.
    gen_mod = _load("generate_action_board_v2")
    got, notes = gen_mod.bundled_canvases()
    assert got == check.canvases(), (
        "the board bundles %r where the tool that owns the question says %r" % (got,
                                                                               check.canvases()))
    assert [w["w"] for w in got] == list(widths), (
        "the bundled canvases are not the widths canvas_check names: %r" % (got,))
    assert notes and all(isinstance(n, str) for n in notes), (
        "the build says nothing about the canvas check, so a board without one is silent")

    # AND THE PAGE HAS A SLOT FOR THEM. A template that stopped reading the list would leave the
    # generator computing something nothing uses.
    assert tmpl.count("var CANVASES = __CANVASES__;") == 1, (
        "the page no longer takes its canvases from the build")
    assert '"__CANVASES__"' in src, "the generator no longer fills the page's canvas slot"


def test_a_canvas_check_that_cannot_be_read_costs_the_check_and_not_the_board(tmp_path,
                                                                              monkeypatch):
    """No tool, or a tool that raises: a note and an empty list, never a build that stops.

    THIS IS HERE BECAUSE THE DOCSTRING ABOVE CLAIMED IT AND NOTHING RAN IT. Breaking the failure
    path -- `raise` where the note should be -- left the whole lane green, because every guard
    was driving the happy path with the real tool sitting there importable. An untaken branch
    with a paragraph above it explaining its reasoning is exactly the shape of thing this file
    exists to catch, and it was mine.

    AND THE TWO WAYS IT CAN GO WRONG ARE DIFFERENT. A tool that is not there at all is a missing
    file; a tool that is there and raises is canvas_check doing its own job correctly -- it
    refuses to name canvases it cannot derive, which is right for a measuring instrument and
    must not become the board refusing to exist. Both end the same way here: an empty list, a
    note that says so in words, and a board that still builds.

    Falsify: raise from either branch; return a note-less empty list; invent a default canvas.
    """
    gen_mod = _load("generate_action_board_v2")

    # ---- the tool is not there at all
    monkeypatch.setattr(gen_mod.assets, "BOARD", tmp_path)
    got, notes = gen_mod.bundled_canvases()
    assert got == [], "a board with no canvas_check tool bundled %r" % (got,)
    assert notes and "canvas check" in notes[0], (
        "the build is silent about a canvas check it did not bundle: %r" % (notes,))

    # ---- the tool is there and refuses, which is canvas_check doing its job
    d = tmp_path / "canvas_check"
    d.mkdir()
    (d / "generate_canvas_check.py").write_text(
        "raise SystemExit('cannot import gen_game_view, which owns the canvas sizes')\n",
        encoding="utf-8")
    got, notes = gen_mod.bundled_canvases()
    assert got == [], "a canvas_check that refused still produced %r" % (got,)
    assert notes and "canvas" in notes[0], (
        "the build says nothing about a canvas check that refused: %r" % (notes,))
    assert "canvas sizes" in notes[0], (
        "the note does not carry the tool's own reason, so the build says a thing is missing "
        "without saying why: %r" % (notes,))

    # ---- AND THE BOARD IS STILL BUILDABLE, which is the whole claim. A SystemExit escaping
    # bundled_canvases would refuse the whole board over a measuring aid nobody asked for.
    (d / "generate_canvas_check.py").write_text("def canvases():\n    return []\n",
                                                encoding="utf-8")
    got, notes = gen_mod.bundled_canvases()
    assert got == [] and notes, "a tool naming no canvases was not reported: %r" % (notes,)


def test_the_canvas_check_measures_the_room_left_beside_the_module(tmpl):
    """A canvas, the module flush right inside it, and the gap on the left said out loud.

    THE QUESTION IS ONE SUBTRACTION AND THE ANSWER MUST BE READ BACK OFF THE BOXES. The board is
    a settled 1400 x 1200 composition; drop it into a wider canvas and what is left on the left
    is the room the map and everything else in the game have to live in. So this drives the
    page's own drawCanvas() and then checks the drawn rectangles against each other and the
    LABEL against the rectangles -- never against arithmetic restated here, which would agree
    with a page that had stopped measuring anything.

    THE CANVASES IT DRIVES ARE NOT THE THREE THAT SHIP. One of them is SHORTER than the module,
    which no real canvas is today, so the overrun line is exercised rather than taken on trust --
    the board once scaled on width alone and lost the bottom 200 rows of the wheel with no sign
    that anything was missing, and this is the warning that would have said so.

    AND fit() IS THE REAL ONE. A stub would have scaled whatever it was handed and agreed with
    any version of the page; the shipped function is run against a stub window, and what it
    writes is checked for the CANVAS's shape rather than the module's -- which is the one way to
    tell a fit() that scales the stage from one that still scales GEO.canvas and pushes the
    canvas off the side of the window.

    Falsify: scale GEO.canvas in fit(); set the free box to anything but the gap; let the label
    carry its own numbers; answer the keys outside full screen; keep the canvas on the way out.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")

    # A STUB PAGE, AND IT HAS TO BE ABLE TO TELL THE TWO RECTANGLES APART: the strip, the note
    # and the pane are given sizes so a fit() that forgot one of them is not quietly forgiven.
    stub = """
var CANVASES = [{w:1600,h:1200},{w:2039,h:1200},{w:1700,h:1000}];
var CANVAS_AT = -1, FULL = false, CLASSES = {};
function el(){ return {style:{}, innerHTML:"", offsetWidth:0, offsetHeight:0,
  textContent:"", className:"", appendChild:function(){},
  _b:{textContent:""}, _s:{textContent:""},
  querySelector:function(q){ return q === "b" ? this._b : this._s; }}; }
var ELS = {fit:el(), wrap:el(), top:el(), note:el(), pane:el(),
           stage:el(), free:el(), board:el(), canvaskeys:el()};
ELS.top.offsetHeight = 40; ELS.note.offsetHeight = 22; ELS.pane.offsetWidth = 260;
var document = {getElementById:function(id){ return ELS[id] || el(); },
  createElement:function(){ return el(); },
  body:{classList:{toggle:function(k,v){ CLASSES[k] = !!v; },
                   contains:function(k){ return !!CLASSES[k]; }}}};
function getComputedStyle(){ return {paddingLeft:"14px", paddingRight:"14px",
                                     paddingTop:"14px", paddingBottom:"14px"}; }
var window = {innerWidth:1680, innerHeight:1050};
function px(n){ return n + "px"; }
var GEO = {canvas:{width:1400, height:1200}, phases:[
  {key:"sow", label:"Sowing"}, {key:"action", label:"Action"}]};
var S = {phase:"action", seat:"p1"};
GEO.players = [{id:"p1"},{id:"p2"}];
function num(v){ return parseFloat(String(v)); }
function snap(){ return {at:CANVAS_AT, meas:!!CLASSES.measuring, full:!!CLASSES.full,
  stage:[num(ELS.stage.style.width), num(ELS.stage.style.height)],
  free:[num(ELS.free.style.width), num(ELS.free.style.height)],
  label:[ELS.free._b.textContent, ELS.free._s.textContent],
  keys:ELS.canvaskeys.innerHTML,
  fit:[num(ELS.fit.style.width), num(ELS.fit.style.height)]}; }
"""
    drive = """
var out = {};
drawCanvas();
out.off = snap();
out.labRefused = pickCanvas(0);          // a digit before full screen
out.labAfter = snap();
setFull(true);
out.picked = [];
for (var i = 0; i < CANVASES.length; i++){ pickCanvas(i); out.picked.push(snap()); }
out.sameAgain = pickCanvas(CANVASES.length - 1);
out.afterAgain = snap();
pickCanvas(1);
out.held = snap();
setFull(false);
out.left = snap();
"""
    got = _node("\n".join([
        stub,
        _function(tmpl, "stageBox"), _function(tmpl, "fit"),
        _function(tmpl, "drawCanvas"), _function(tmpl, "pickCanvas"),
        _function(tmpl, "setFull"),
        drive]), "out")

    MOD_W, MOD_H = 1400, 1200
    cans = [(1600, 1200), (2039, 1200), (1700, 1000)]

    def aspect(pair):
        return round(pair[0] / pair[1], 6)

    # ---- WITH NO KEY PRESSED THE STAGE IS THE GAME'S CANVAS, AND NOTHING IS MEASURED.
    #
    # It used to be the MODULE -- 1400 wide, the board and nothing else -- and the wider canvases
    # existed only while a key was held down. That made the room the player boards will stand in
    # a thing you had to ask for, and drew the board, by default, in a canvas the game never
    # uses. The first canvas in the list is the game's; the rest are checks against it.
    #
    # AND THE OVERLAY IS NOT THE CANVAS. Standing in the game's canvas is not measuring it, so
    # the striped box and its caption stay down until a key asks for them. These were one flag
    # and had to come apart, or the game would have shipped with a ruler across it.
    off = got["off"]
    assert off["at"] == -1 and not off["meas"], "the page opens measuring something"
    assert off["stage"] == list(cans[0]), (
        "the stage is %s where the game's canvas is %s, so the board is standing somewhere the "
        "game never shows it" % (off["stage"], list(cans[0])))
    assert aspect(off["fit"]) == aspect(list(cans[0])), (
        "fit() scaled %s, which is not the game canvas's shape" % off["fit"])

    # THE TRACK THAT USED TO BE MEASURED HERE HAS GONE. It stood in the canvas's spare width and
    # drew itself only where four phase names fitted; with two phases and a status line that
    # already names the moment in words, it was a third copy of something visible twice, and the
    # spare width is simply spare.

    # ---- A DIGIT IN THE LAB DOES NOTHING AT ALL, and says so, so the key falls through
    assert got["labRefused"] is False, "the canvas keys answer outside full screen"
    assert got["labAfter"] == off, "a digit in the lab moved the board"

    # ---- each canvas: the module flush right, the gap measured, the label reading the boxes
    for i, (cw, ch) in enumerate(cans):
        v = got["picked"][i]
        where = "canvas %d (%d x %d)" % (i + 1, cw, ch)
        assert v["at"] == i and v["meas"], "%s was not chosen" % where
        assert v["stage"] == [cw, ch], "%s: the stage is %s" % (where, v["stage"])

        # THE ONE PIECE OF ARITHMETIC THAT IS THE WHOLE POINT.
        assert v["free"] == [cw - MOD_W, ch], (
            "%s: the free box is %s where the canvas less the module is %s"
            % (where, v["free"], [cw - MOD_W, ch]))

        # AND THE WORDS AGREE WITH THE BOXES, rather than with a sum of their own.
        assert v["label"][0] == "%d \u00d7 %d" % (v["free"][0], v["stage"][1]), (
            "%s: the box says %r and measures %s" % (where, v["label"][0], v["free"]))
        said = float(re.search(r"([\d.]+)%", v["label"][1]).group(1))
        drawn = round(100 * v["free"][0] / v["stage"][0], 1)
        assert said == drawn, (
            "%s: the box says %s%% free and measures %s%%" % (where, said, drawn))

        # THE WHOLE CANVAS IS WHAT HAS TO FIT, not the module standing in it.
        assert aspect(v["fit"]) == aspect([cw, ch]), (
            "%s: fit() scaled %s, which is the module's shape rather than the canvas's -- the "
            "canvas would run off the side of the window" % (where, v["fit"]))
        assert v["fit"][0] <= 1680 - 28 and v["fit"][1] <= 1050 - 28 - 62, (
            "%s: the canvas does not fit in the window at %s" % (where, v["fit"]))

        # THE READOUT BOLDS THE ONE IN FRONT OF YOU AND NO OTHER.
        bold = re.findall(r"<b>(.*?)</b>", v["keys"])
        assert any("%d \u00d7 %d" % (cw, ch) in k for k in bold), (
            "%s: the readout does not mark the canvas on screen: %r" % (where, v["keys"]))
        for j, (ow, oh) in enumerate(cans):
            if j != i:
                assert not any("%d \u00d7 %d" % (ow, oh) in k for k in bold), (
                    "%s: the readout also marks canvas %d" % (where, j + 1))

        # AND A MODULE TALLER THAN ITS CANVAS SAYS SO instead of being quietly cropped.
        if ch < MOD_H:
            assert "overrun" in v["keys"] and str(MOD_H - ch) in v["keys"], (
                "%s is shorter than the module and the page says nothing: %r" % (where, v["keys"]))
        else:
            assert "overrun" not in v["keys"], (
                "%s fits the module exactly and the page warns anyway" % where)

    # ---- the same key again puts it away, so "none" is one keystroke off
    assert got["sameAgain"] is True, "the key was not taken"
    assert got["afterAgain"]["at"] == -1 and not got["afterAgain"]["meas"], (
        "pressing the same canvas again did not put it away")
    assert got["afterAgain"]["stage"] == list(cans[0]), (
        "the stage kept the chosen canvas after it was put away: %s"
        % got["afterAgain"]["stage"])

    # ---- AND SO DOES LEAVING FULL SCREEN, by any route: F, Esc and the window chrome all come
    # through setFull, which is why it is cleared there and not in the key handler. A canvas left
    # standing outside full screen is a measurement with no key that will change or clear it.
    assert got["held"]["at"] == 1, "the harness never had a canvas to leave with"
    assert got["left"]["at"] == -1 and not got["left"]["meas"], (
        "leaving full screen left the board standing in a canvas")
    assert got["left"]["stage"] == list(cans[0]), (
        "leaving full screen left the stage at %s" % got["left"]["stage"])

    # ---- and said in the source as well, so a fit() that reaches for the module again is caught
    # here rather than only by the shape it happens to produce.
    code = _code(_function(tmpl, "fit"))
    assert "stageBox()" in code, "fit() no longer asks what it is scaling:\n%s" % code
    assert "GEO.canvas" not in code, (
        "fit() reaches for the module directly, so a chosen canvas is not what gets "
        "scaled:\n%s" % code)


def test_the_module_stands_flush_against_the_right_of_the_canvas(tmpl):
    """The board is pushed to the right-hand edge, and the stage is always given a size.

    FLUSH RIGHT IS THE MEASUREMENT. The right is where the module lives on a real canvas and the
    left is the whole question being asked, so a margin or a centring invented on this page would
    be a layout decision smuggled into a measurement -- the gap would still be drawn, and it
    would no longer be the gap.

    TWO IDS ON PURPOSE. #board sets position:relative further down the sheet, and a one-id rule
    here would depend on which of the two came last. Written as `#stage > #board` it wins on
    specificity wherever it sits, so a stylesheet reordered for any other reason cannot silently
    drop the board back into the flow.

    AND #stage IS ALWAYS SIZED, because #board is lifted out of the flow: a stage left to its
    contents has no height at all, and the ordinary board -- the one with no canvas chosen --
    would collapse. drawCanvas() sets it on every call, which the guard above drives.

    Falsify: centre the module; write the rule with one id; size the stage only while measuring.
    """
    rules = [ln.strip() for ln in tmpl.splitlines() if ln.strip().startswith("#stage > #board")]
    assert len(rules) == 1, "the board's place in the canvas is set in %d rules" % len(rules)
    rule = rules[0]
    assert "position:absolute" in rule and "right:0" in rule, (
        "the module is not pinned to the right of the canvas: %s" % rule)
    assert "left:" not in rule and "margin" not in rule, (
        "the module is offset from the right-hand edge, so the gap on the left is no longer the "
        "gap: %s" % rule)
    assert tmpl.count("#board{position:relative") == 1, (
        "#board no longer sets position:relative, so the two-id rule above is guarding against "
        "something that is not there any more")

    draw = _code(_function(tmpl, "drawCanvas"))
    assert draw.index("stage.style.width") < draw.index("if (CANVAS_AT >= 0)"), (
        "the stage is sized only while a canvas is chosen, so the ordinary board has a stage "
        "with no height:\n%s" % draw)


def test_every_control_is_in_the_pane_and_the_pane_is_not_the_game(tmpl):
    """The controls are all in the pane, the strip holds none of them, and `f` hides it.

    THE PANE IS THE LAB AND THE BOARD IS THE GAME. That line is the whole reason the sliders are
    allowed to exist at all -- the canvas stays 1400 x 1200 with nothing in it that is not the
    board -- and `f` is where the line is drawn. A control that stayed behind in the strip would
    be a control still on screen in a full-screen look at the result, which is exactly what the
    stylesheet's own note says must not happen.

    AND THE PANE'S WIDTH IS MEASURED, NEVER NAMED. fit() reads it off the page, so hiding it
    leaves nothing to subtract and the board takes the window -- the same way the strip's height
    has always worked, and the reason neither needed a constant when they moved. A number here
    would be a second place the pane's width lives, wrong the moment the stylesheet changed.

    Falsify: leave a control in the strip; drop #pane from the full-screen rule; subtract a
    typed width in fit().
    """
    a = tmpl.index("<aside id=pane>")
    pane = tmpl[a:tmpl.index("</aside>", a)]
    strip = tmpl[tmpl.index("<div id=top>"):tmpl.index("</div>", tmpl.index("<div id=top>"))]

    # EVERY ONE OF THEM, NAMED HERE ON PURPOSE. A guard that walked whatever it found in the
    # pane would agree with a pane that had lost one.
    controls = ["rCount", "rSeat", "rCell", "bLess", "bMore",          # the table
                "rSow", "bSow", "cAuto",                               # the sow
                "bReset", "bMerch",                                    # the turn
                "rGap", "rDisp", "rSize", "rHeight", "rFig", "rCols",  # the arrangement
                "rIcon", "rMerch", "cBare",
                "bSound"]                                              # the session
    missing = [c for c in controls if ("id=%s " % c) not in pane and ("id=%s>" % c) not in pane]
    assert not missing, "these controls are not in the pane: %s" % missing
    left = [c for c in controls if ("id=%s " % c) in strip or ("id=%s>" % c) in strip]
    assert not left, "these controls stayed in the strip, so `f` will not hide them: %s" % left

    # AND THE GROUPS ARE GROUPS, not one long list with headings that mean nothing.
    # EVERY HEADING OPENS A GROUP. Counting sections alone is a floor and a floor is no use:
    # a group flattened to a plain div leaves its heading behind and the count still clears it.
    # A mutation walked straight through exactly that.
    assert pane.count("<details") == pane.count("<summary") >= 5, (
        "%d sections carry %d headings, so a heading is not opening a group"
        % (pane.count("<details"), pane.count("<summary")))
    assert "<details><summary>the arrangement" in pane, (
        "the arrangement is not the group that starts closed -- it is the one that grows and "
        "the one you leave alone for weeks")

    full = [l for l in tmpl.splitlines() if l.startswith("body.full") and "display:none" in l]
    assert full and "#pane" in full[0], (
        "the full-screen rule does not hide the pane, so a look at the result has the lab in "
        "it: %s" % full)

    fit = _code(_function(tmpl, "fit"))
    assert 'getElementById("pane").offsetWidth' in fit, (
        "fit() does not measure the pane off the page:\n%s" % fit)
    assert "#pane" not in fit and not re.search(r"-\s*\d{2,}\s*;", fit), (
        "fit() carries a width for the pane rather than measuring it, so the two can "
        "disagree:\n%s" % fit)


def test_the_stand_control_puts_the_chosen_seats_people_on_any_of_the_nine(tmpl):
    """A DEMO CONTROL, AND THE ONLY WAY TO SEE A DEEP PILE ON A BOARD WITH NO ENGINE.

    v2 deals an occupancy once at load and then leaves it there: no turn order, nothing recalls
    anybody to the City, and the deepest pile the deal produces is four. The rules a rectangle
    is drawn by -- what it holds, and the tag that counts what it cannot -- are reachable only
    by putting the people there.

    IT WORKS ON THE SEAT THE PICKER NAMES. The two read as one sentence: this seat, that
    rectangle, one more. A player selector of its own would be the same fact twice, and the
    first thing it would do is disagree with the one beside it.

    THE NINE, FROM GEOMETRY. The City is a rectangle people stand in like any other and it is
    the one whose depth this exists to test, so it is in the list; the eight come off GEO.duties
    rather than a list typed here, which would be the ring in a second order the day a duty was
    renamed.

    AND NO CEILING ON THE PLUS. Past what a rectangle holds the extra are counted rather than
    drawn, and that is the behaviour the button is here to reach -- one that refused at seven
    could not show what happens at eight.

    Falsify: type the nine, give it its own player, stop at what fits, or redraw the figures
    without re-asking who is standing where.
    """
    body = _code(_function(tmpl, "wireGrid"))

    for el in ("rCell", "bLess", "bMore", "vCell"):
        assert 'getElementById("%s")' % el in body, (
            "the stand control has no %s:\n%s" % (el, body))
        assert re.search(r"id=%s[\s>]" % el, tmpl), (
            "%s is reached for in the script and is not in the toolbar" % el)

    # THE NINE, AND NOT A LIST OF THEM.
    assert "GEO.duties.forEach" in body.split('getElementById("rCell")')[1], (
        "the rectangles are not read off geometry:\n%s" % body)
    assert "CITY_SLOT" in body.split('getElementById("rCell")')[1], (
        "the City is not one of the rectangles people can be put on")
    for slug in ("clerical", "taxation", "produce", "build_roads",
                 "construct", "give_alms", "ordination", "allocation"):
        assert '"%s"' % slug not in body, (
            "wireGrid writes the duty %r out instead of reading GEO.duties" % slug)

    # THE SEAT IS THE PICKER'S.
    stand = body[body.index("function stand("):]
    stand = stand[:stand.index("\n  }")]
    assert "S.seat" in stand and "rSeat" not in stand, (
        "the buttons do not act on the seat the picker names:\n%s" % stand)
    assert "here.push(S.seat)" in stand, "the plus puts nobody on the rectangle"
    assert "lastIndexOf(S.seat)" in stand and "splice" in stand, (
        "the minus does not take one of this seat's own people off:\n%s" % stand)
    # THE PLUS IS ONE STATEMENT WITH NOTHING IN FRONT OF IT. A ceiling of any kind -- what the
    # rectangle holds, a round number, a supply -- would put a second early return in here, and
    # the one that belongs is the minus finding nobody of this seat to take away.
    assert "if (delta > 0) here.push(S.seat);" in stand, (
        "the plus is no longer an unconditional add, so the tag cannot be reached:\n%s" % stand)
    assert stand.count("return;") == 1, (
        "stand() has %d early returns; the only one that belongs is the minus finding nobody "
        "to take away:\n%s" % (stand.count("return;"), stand))

    # AND THE WHOLE BOARD FOLLOWS, not only the figures. Standing somewhere is what the mist
    # draws and what decides whether a counter may be pressed; a tithe chosen at a tile this
    # seat has just left has to be put down, which is why reconcile comes first.
    assert re.search(r"reconcile\(\); render\(\); drawFigures\(\); showStand\(\);", stand), (
        "a change of occupancy does not reach the mist, the counters and the figures:\n%s"
        % stand)

    # THE MINUS GOES DEAD AT ZERO rather than disappearing: a control that vanishes moves the
    # two beside it, and a row of buttons that reflows as you press one is one you cannot keep
    # the pointer in.
    assert "less.disabled = n === 0;" in body, (
        "the minus stays live with nobody to take away:\n%s" % body)
    assert "#pane button[disabled]" in tmpl, (
        "a dead button is not drawn as one, so it looks pressable and does nothing")


def test_the_player_count_control_narrows_the_seats_with_it(tmpl):
    """THE ONE CONTROL HERE THAT CHANGES WHO IS ON THE BOARD rather than where anybody is.

    Below four the rules seed two neutral groups and the row grows a dark grey column for them.
    The seat picker has to come down with it: a list that kept four chairs at a two-player table
    would offer a board belonging to somebody who is not at it, and standsOn would answer for
    them -- so the mist and the pressable counters would all be about a player with no figures
    anywhere.

    AND THE SEAT FOLLOWS IT DOWN. Dropping from four to two with p4 selected leaves S.seat
    naming a player who has left the table, which is the same failure arriving by the back door.

    THE WHOLE BOARD REDRAWS, for the reason the stand buttons give: who is standing where
    decides the mist and which counters may be pressed, and a seat that has just left has to put
    down anything it had chosen -- which is reconcile's job and why it comes first.

    Falsify: fill the seat list once, leave S.seat alone when the table shrinks, or redraw only
    the figures.
    """
    body = _code(_function(tmpl, "wireGrid"))

    for el in ("rCount",):
        assert 'getElementById("%s")' % el in body, "there is no %s control:\n%s" % (el, body)
        assert re.search(r"id=%s[\s>]" % el, tmpl), (
            "%s is reached for in the script and is not in the toolbar" % el)
    assert re.search(r"^var PLAYER_COUNTS = \[2, 3, 4\];$", tmpl, re.M), (
        "the counts the control offers are not the three the rules support")
    assert "PLAYER_COUNTS.forEach" in body, (
        "the control's options are not read off PLAYER_COUNTS:\n%s" % body)

    fill = body[body.index("function fillSeats("):]
    fill = fill[:fill.index("\n  }")]
    # THE TWO LINES WHOLE, NOT THE PHRASE THEY SHARE. `GEO.players.slice(0, S.players)` appears
    # in both of them, so a membership test passes on either one while the other is gone --
    # which is how the list went back to four chairs with this guard green.
    assert "GEO.players.slice(0, S.players).forEach(function(pl){" in fill, (
        "the seat picker is not narrowed to the players at the table:\n%s" % fill)
    assert ("if (!GEO.players.slice(0, S.players).some(function(pl){ return pl.id === S.seat; }))"
            in fill), (
        "nothing asks whether the chosen seat is still at the table:\n%s" % fill)
    assert "S.seat = GEO.players[0].id" in fill, (
        "a seat that has left the table is not put back to a chair that exists:\n%s" % fill)

    change = body[body.index('count.addEventListener("change"'):]
    change = change[:change.index("\n  });")]
    assert "S.players = parseInt(count.value, 10);" in change, (
        "the control does not set the player count:\n%s" % change)
    assert re.search(r"fillSeats\(\); reconcile\(\); render\(\); drawFigures\(\); showStand\(\);",
                     change), (
        "a change of table size does not reach the seats, the mist, the counters and the "
        "figures:\n%s" % change)


def test_the_frame_checkbox_is_wired_to_a_redraw(tmpl):
    """A checkbox that sets a flag nothing re-reads is a checkbox that does nothing until the next
    time a slider moves -- which looks like a checkbox that works, as long as you touch a slider
    first.

    The class is added in `drawGrid`, so the box has to cause a `drawGrid`. It shares `apply()`
    with the three sliders and the centre box, which is the only path that redraws.

    Falsify: drop the `cb.addEventListener("change", apply)` line.
    """
    body = _function(tmpl, "wireGrid")
    assert 'document.getElementById("cBare")' in body, "wireGrid never looks the checkbox up"
    assert re.search(r"GRID\.bare\s*=\s*\w+\.checked", body), (
        "wireGrid does not read the checkbox into GRID.bare:\n%s" % body)
    assert re.search(r"\w+\.addEventListener\(\"change\", apply\)", body), (
        "nothing redraws when the checkbox changes")
    changes = re.findall(r"(\w+)\.addEventListener\(\"change\", apply\)", body)
    assert len(changes) == 1, (
        "%d change listeners on apply(); the frame box is the only checkbox left -- the City's "
        "went when it stopped being optional -- and a second one here is a control this guard "
        "does not know about" % len(changes))
    assert '<input type=checkbox id=cBare' in tmpl, "the toolbar has no `bare` checkbox"


def test_the_generator_publishes_every_setting_the_page_reads(tmpl):
    """`GRID.bare` with no default is `undefined`, which is falsy, so the page opens framed and
    the checkbox works from the first click. Nothing breaks -- it just stops being true that the
    generator decides what the board opens on, and the `--gap`/`--edge`/`--size` flags and the
    build summary go on describing a dict the page is only half reading.

    So the two are held against each other both ways: every default must be read, and every
    setting the page reads must have a default.

    Falsify: drop `bare` from GRID_DEFAULTS, or read a new `GRID.x` in the template.
    """
    published = set(_grid_defaults())
    read = set(re.findall(r"GRID\.([A-Za-z_][A-Za-z0-9_]*)", tmpl))
    assert not read - published, (
        "the template reads GRID.%s and the generator has no default for %s"
        % (", GRID.".join(sorted(read - published)),
           "it" if len(read - published) == 1 else "them"))
    assert not published - read, (
        "the generator publishes %s and the page never reads %s"
        % (", ".join(sorted(published - read)),
           "it" if len(published - read) == 1 else "them"))


# ---------------------------------------------------------------- what the readout says


@needs_node
def test_the_wheel_measurement_is_the_rectangles_own_extent(tmpl, sweep):
    """REPORTING THE AREA INSTEAD WOULD BE RIGHT ON THE NUMBER ANYBODY CHECKS FIRST.

    `gridArea()` is the room the nine are centred in; the readout is meant to say what was PUT in
    it -- the arrangement's own width and height, displacement and all. At the opening defaults
    the room is 1344 x 842 and the arrangement is 1344 x 732: the SAME width, because width is the
    binding dimension and the block fills it exactly. So a tag that printed `a.width` would agree
    with this one on the width at the defaults and be 110 out on the height, which reads as a
    number you have misremembered rather than as the wrong number.

    The test holds both halves: the readout is built from the extent, and the extent and the area
    really are confusable -- identical on one axis and not the other -- so this is worth holding.

    Falsify: build the wheel term from `a.width` and `a.height`.
    """
    body = _function(tmpl, "wireGrid")
    m = re.search(r'"\s*·\s*wheel "\s*\+\s*Math\.round\((\w+) - (\w+)\)'
                  r'\s*\+\s*" × "\s*\+\s*Math\.round\((\w+) - (\w+)\)', body)
    assert m, (
        "the readout no longer reports the wheel as one extent minus another:\n%s" % body)
    assert (m.group(1), m.group(2)) == ("r", "l"), (
        "the wheel's width is %s - %s, and the rectangles' own span is r - l"
        % (m.group(1), m.group(2)))
    assert (m.group(3), m.group(4)) == ("bt", "tp"), (
        "the wheel's height is %s - %s, and the rectangles' own span is bt - tp"
        % (m.group(3), m.group(4)))

    # AND THERE IS A SETTING WHERE THEY ARE INDISTINGUISHABLE, which is what makes naming the
    # right one worth a guard. At size 100 the block fills the area exactly across -- width is
    # the binding dimension -- so a readout printing the AREA would agree with this one on the
    # number anybody checks first and be short only on the height. At the board's own defaults
    # the two are far apart, so the mistake would be obvious there; it is the size-100 case that
    # would hide it.
    d = _grid_defaults()
    a = _arrangements(sweep)
    # AT REST ON THE PULL for the same reason as the gap test above: "the block fills the area
    # exactly across" is a fact about the fit, and the pull moves two columns off it on purpose.
    fills = (d["gap"], d["disp"], 100, 100, 0)
    for key, why in ((fills, "where the block fills the area"),
                     ((d["gap"], d["disp"], d["size"], d["height"], d["cols"]),
                      "at the opening defaults")):
        assert key in a, (
            "the sweep does not cover gap %d, edge %d, size %d, height %d, cols %d -- add it to "
            "GAPS, DISPS, SIZES, HEIGHTS and COLS" % key)
    cells, area = a[fills]["cells"], a[fills]["area"]
    w = max(c["x"] + c["width"] for c in cells) - min(c["x"] for c in cells)
    h = max(c["y"] + c["height"] for c in cells) - min(c["y"] for c in cells)
    assert abs(w - area["width"]) < 1e-6, (
        "at size 100 the arrangement is %g wide and the area %g -- they were the same, which is "
        "the case where reporting the area instead of the extent would look right"
        % (w, area["width"]))
    assert h < area["height"] - 1, (
        "at size 100 the arrangement is %g tall and the area %g; if those agreed too then the "
        "readout could not be wrong and this guard would be checking nothing"
        % (h, area["height"]))


@needs_node
def test_the_readout_still_says_the_size_of_one_rectangle(tmpl, sweep):
    """The per-rectangle size is the number to watch while dragging, and it is the one the board
    itself cannot show -- both sliders shrink the rectangles, so the thing you are setting is not
    the thing you are reading.

    Adding the wheel's total beside it must not have replaced it.

    Falsify: drop the `c.width × c.height` term from the tag.
    """
    body = _function(tmpl, "wireGrid")
    assert re.search(r"Math\.round\(c\.width\)\s*\+\s*\" × \"\s*\+\s*Math\.round\(c\.height\)",
                     body), ("the readout no longer leads with the size of one rectangle:\n%s"
                             % body)
    assert "var cs = gridCells(), a = gridArea(), c = cs[0];" in body, (
        "the readout's three numbers no longer come off one call each")


def test_choosing_an_action_makes_the_sound_whichever_route_you_took(tmpl):
    """TWO WAYS TO MAKE THE SAME CHOICE, AND ONE OF THEM WAS SILENT.

    An action is chosen either by its duty-action ICON, which goes through `pickAction`, or by
    clicking the PICTURE of it, which goes through `select` -- and the cue lived in the first
    only. Clicking the picture chose the action and said nothing, which reads as the sound being
    broken rather than as a route that skips it; and it is the quieter kind of bug, because the
    board plainly did the right thing on screen.

    The Tithe comes through `select` too and gets the cue for the same reason: it is a choice of
    what to do this turn, like the other two.

    NOT A THIRD COPY OF THE CUE. `pickAction` does not call `select` -- it sets the duty and the
    slot together to avoid rendering twice -- so the two routes each say it once and neither
    double-plays.

    Falsify: take `sfx("select")` out of `select`, or add a call to it inside `pickAction`.
    """
    sel = _code(_function(tmpl, "select"))
    assert 'sfx("select")' in sel, (
        "choosing an action by its picture is silent again:\n%s" % sel)
    assert "sfxWake()" in sel, (
        "the cue is played without waking the audio context first, so the first click of a "
        "session makes no sound:\n%s" % sel)
    act = _code(_function(tmpl, "pickAction"))
    assert 'sfx("select")' in act, "choosing an action by its icon has gone silent"
    assert "select(" not in act, (
        "pickAction now calls select(), so the cue is played twice for one choice:\n%s" % act)


def test_both_action_pictures_are_click_targets_for_their_own_action(tmpl):
    """The picture is the one-click route to an action and is what the cards are for.

    Each card carries its own slot and hands that slot to the click, so the two cannot end up
    both selecting the same one -- which is the failure a shared handler reading `S.slot` would
    produce, and it would look like the second card being ignored.

    Falsify: drop the click listener, or close over one slot for both cards.
    """
    body = _code(_function(tmpl, "drawArt"))
    assert '["actionA","actionB"].forEach(function(slot){' in body, (
        "the two cards are no longer drawn from one list of slots:\n%s" % body)
    assert re.search(r'art\.addEventListener\("click", function\(\)\{ select\(slot\); \}\);',
                     body), (
        "an action card is no longer wired to choose its own slot:\n%s" % body)
    # AND IT REACHES select() DIRECTLY. The click used to go through slotOrSelect, which existed
    # to ask whether pictures were being replaced before it would choose anything. Picture
    # replacement has gone off this board, so that wrapper had one call left in its body and the
    # listener names select itself -- a pass-through kept for old times' sake is a second place
    # for this click to be changed and only one of them would be.
    assert "slotOrSelect" not in tmpl, (
        "the card's click is behind a wrapper again, and the wrapper has no question left to "
        "ask")


def test_one_click_on_a_mark_chooses_its_action_whatever_duty_you_were_on(tmpl, geo):
    """IT WORKED ON TWO DUTIES OF EIGHT, AND THE TWO WERE THE ONES WITH A SINGLE ACTION.

    `slotClick` used to ask where you already were: on a duty you were not standing on, the
    click chose the DUTY and left the action unanswered, so reaching an action took two clicks.
    But `pickDuty` answers the slot itself when a duty has only ONE action -- so Allocation and
    Taxation lit their picture on the first click and the other six did not. The same gesture
    did two different things depending on a property of the duty you cannot see from the mark
    you are clicking, which is the hardest kind of inconsistency to attribute.

    THE TRADE IT CAME FROM IS GONE WITH THE RIBBON. Two marks used to cover 52% of a tile --
    39x39 each inside 57x101 -- so aiming at a tile and hitting an action was the usual case.
    The marks sit on a plate BELOW the rectangle now, outside the element entirely, and the
    rectangle is its own target. The two questions have two places to be asked.

    Falsify: put the `d.duty !== S.duty` branch back in slotClick.
    """
    body = _code(_function(tmpl, "slotClick"))
    assert "pickAction(d.duty, d.slot)" in body, (
        "a mark no longer chooses its own action:\n%s" % body)
    # THE COMPARISON, NOT THE NAME. `S.duty` legitimately appears on the edit-mode line, where
    # it is the duty a dropped picture belongs to; what must not come back is slotClick asking
    # whether you are ALREADY on the duty it belongs to.
    for cmp_ in ("!== S.duty", "=== S.duty", "!= S.duty", "== S.duty"):
        assert cmp_ not in body, (
            "slotClick asks where you already are again (`%s`), so a mark means one thing on "
            "the duty you are on and another everywhere else:\n%s" % (cmp_, body))
    assert "pickDuty" not in body, (
        "a mark routes through pickDuty again, which leaves the action unanswered on the six "
        "duties that have two of them:\n%s" % body)

    # AND THE RECTANGLE STILL ASKS THE OTHER QUESTION, which is what makes one click on a mark
    # safe: the tile is where "which duty" is asked, and it answers the action only when there
    # is no choice to make.
    grid = _code(_function(tmpl, "drawGrid"))
    assert "pickDuty(slug)" in grid, (
        "clicking a rectangle no longer chooses its duty, so the two targets have collapsed "
        "into one question")
    only = _code(_function(tmpl, "onlySlot"))
    assert "actions === 1" in only, (
        "onlySlot no longer answers the slot for a one-action duty, which is what lets the "
        "rectangle choose a duty AND its action when there is only one:\n%s" % only)
    counts = {slug: None for slug, _n, _d in geo.DUTIES}
    assert len(counts) == 8, "expected eight duties, found %d" % len(counts)


# ---------------------------------------------------------------- the icon plate


@needs_node
def test_the_plate_hangs_below_the_line_and_is_flush_with_its_left_edge(sweep, tmpl):
    """FLUSH LEFT AND SIX BELOW, which is the whole of what was asked for.

    The plate used to sit in the rectangle's top right corner and was bounded by it. Then it hung
    under the bottom line, CENTRED, which this test held for several rounds -- and it is centred no
    longer: there are two frames under the line now and they are pushed to opposite edges, so the
    claim that replaces centring is that the plate's left edge IS the rectangle's inner left edge,
    exactly, with no term between them.

    EXACT, NOT WITHIN HALF A PIXEL. The centring claim had to be held to a tolerance because it
    went through a `/ 2` and a `Math.round`; flush does not, and a tolerance on an equality that
    can be exact is a tolerance that hides a one-pixel bug of the kind this file has already had
    three of.

    Falsify: put the centring term back, pay CELL_BORDER twice, or replace PLATE_DROP with a
    literal.
    """
    drew = 0
    border = float(_decl(tmpl, "CELL_BORDER"))
    drop = float(_decl(tmpl, "PLATE_DROP"))
    for row in sweep:
        if row["centre"]:
            continue
        p, r = row["plate"], row["r"]
        if not p["hasPlate"]:
            assert p["plateW"] == 0 and p["plateH"] == 0, (
                "%s: no plate, but it still has a size of %g x %g"
                % (_tag(row), p["plateW"], p["plateH"]))
            continue
        drew += 1
        assert p["plateX"] == r["x"] + border, (
            "%s: the rectangle's inner left edge is at %g and the plate starts at %g"
            % (_tag(row), r["x"] + border, p["plateX"]))
        assert p["plateY"] == r["y"] + r["height"] + drop, (
            "%s: the line's outer edge is at %g and the plate starts at %g, which is %g below "
            "instead of %g" % (_tag(row), r["y"] + r["height"], p["plateY"],
                               p["plateY"] - (r["y"] + r["height"]), drop))
    assert drew, "no arrangement in the sweep drew a plate at all, so nothing was checked"


# ---------------------------------------------------------------- the tithe resource


@needs_node
def test_the_frame_is_built_to_the_marks_and_the_resource_is_outside_it(sweep, tmpl):
    """THE FRAME IS THE SIGNAL, which is what it was reshaped to be.

    It has been three things. A frame of its own beside the resource's; then one frame spanning
    the rectangle with the resource at its right-hand end; and now a frame built to the row of
    marks, with the resource standing outside it on bare ground. The first two both made the two
    objects look alike -- same ground, same border, or no border and the same ground -- and they
    are not alike. An action is CHOSEN; a resource says what the tile provides, to anyone,
    standing there or not. Inside a frame you can choose it; outside, it is telling you something.

    READABLE AT REST, which is the whole point. The distinction used to live entirely in what
    happened on hover, so a still board said nothing about which of the three objects on that line
    could be pressed.

    AND ONE WIDTH ON EVERY TILE, at every slider setting: `rowBox` is the widest row any duty
    needs plus its margin, and it does not depend on the rectangle at all. So Taxation's frame is
    the same object as everyone else's with nothing beside it.

    Falsify: span the rectangle again, inset the frame from the left edge, or size it from the
    duty's own marks.
    """
    border = float(_decl(tmpl, "CELL_BORDER"))
    widths, drew = set(), 0
    for row in sweep:
        if row["centre"] or not row["plate"]["hasPlate"]:
            continue
        p_, r = row["plate"], row["r"]
        drew += 1
        widths.add(p_["plateW"])
        assert p_["plateX"] == r["x"] + border, (
            "%s: the rectangle's inner left edge is at %g and the frame starts at %g"
            % (_tag(row), r["x"] + border, p_["plateX"]))
        assert p_["plateW"] == p_["rowBox"], (
            "%s: the frame is %g wide and the row it holds needs %g"
            % (_tag(row), p_["plateW"], p_["rowBox"]))
        assert p_["plateX"] + p_["plateW"] < r["x"] + r["width"] - border, (
            "%s: the frame still reaches the rectangle's far edge" % _tag(row))
    assert drew, "no arrangement in the sweep drew a frame, so nothing was checked"
    # ONE WIDTH PER ARRANGEMENT, WHICH IS THE CLAIM THAT SURVIVED THE LINE BEING JUSTIFIED. The
    # frame used to be one number for the whole board at every setting -- the widest row any duty
    # needs plus its margin -- because the spacing inside it was fixed at `igap`. The spacing is
    # now whatever the line's leftover divides into, so the frame grows and shrinks with the
    # rectangles. What must still hold is that every duty's frame is the same object: at one
    # slider setting, all eight are identical, however many marks they hold.
    by_arrangement = {}
    for row in sweep:
        if row["centre"] or not row["plate"]["hasPlate"]:
            continue
        key = (row["gap"], row["disp"], row["size"], row["height"], row["cols"])
        by_arrangement.setdefault(key, set()).add(round(row["plate"]["plateW"], 6))
    bad = {k: sorted(v) for k, v in by_arrangement.items() if len(v) > 1}
    assert not bad, (
        "within one arrangement the frames come in more than one width, so a duty is being "
        "framed to what IT holds rather than to the widest row: %s" % sorted(bad.items())[:3])
    assert len(widths) > 1, (
        "the frame is one width at every setting, so it is no longer built to the line's own "
        "spacing and this guard is watching a constant")


def test_the_resource_is_level_with_the_marks_and_centred_in_its_own_frame(sweep, tmpl, geo):
    """THE RESOURCE MOVED, ON PURPOSE, AND ONLY SIDEWAYS.

    This guard held the opposite for a round, and the reason is worth keeping rather than
    overwriting: when the frame shrank off the resource, the resource stayed where it was -- a
    pad in from the rectangle's inner right edge -- so that the only visible change was the
    missing edge and the change could be judged for what it was.

    THE MERCHANT LEAVING THE LINE IS WHAT CHANGED IT. Its slot stayed (the third acolyte stands
    over it) but nothing is drawn there, so the row had a hole between the duty's frame and the
    resource. What closes the hole is a second frame covering both the vacated slot and the
    resource -- and a drawing pinned to the far right of a frame two slots wide reads as pushed
    against the edge. So the drawing is centred in its frame. The SLOT did not move; see
    test_nothing_on_the_line_moved_when_the_merchant_left_it.

    AND IT IS STILL LEVEL WITH THE MARKS BESIDE IT, which is the half that did not change.
    `P.ip` does both jobs: the margin from the rectangle's edge, and the inset that centres a
    50px mark on a 62px line. A resource that drifted vertically would mean the two had come
    apart -- and nothing in this change touches the vertical.

    Falsify: pin the resource to either edge of its frame, or move it vertically.
    """
    drew = 0
    for row in sweep:
        if row["centre"] or not row["plate"]["hasTithe"]:
            continue
        p_ = row["plate"]
        drew += 1
        tf = p_["titheFrame"]
        mid = p_["titheMark"]["x"] + p_["titheMark"]["w"] / 2
        assert abs(mid - (tf["x"] + tf["w"] / 2)) < 1e-9, (
            "%s: the resource's middle is %g and its frame's is %g"
            % (_tag(row), mid, tf["x"] + tf["w"] / 2))
        # AND IT IS THE SAME HEIGHT AS EVERYTHING ELSE ON THE LINE. The drawings are not the
        # same shape, so sizing them by a box makes them look like different sizes: what they
        # share is the band, and the width each one takes follows its own drawing.
        assert abs(p_["titheMark"]["h"] - p_["band"]) < 1e-9, (
            "%s: the resource is %g tall and the line's band is %g"
            % (_tag(row), p_["titheMark"]["h"], p_["band"]))
        # LEVEL WITH THE MARKS, measured rather than argued. The marks are placed against the
        # frame's PADDING box, one PLATE_BORDER inside its top; the resource is placed against the
        # board. Comparing them without that border is off by one -- which is the size of error
        # this guard exists to catch and would therefore have hidden.
        pb = float(_decl(tmpl, "PLATE_BORDER"))
        assert p_["titheMark"]["y"] - p_["plateY"] == pb + p_["marks"][0]["top"], (
            "%s: the resource sits %g below the frame's top and the marks sit %g"
            % (_tag(row), p_["titheMark"]["y"] - p_["plateY"], pb + p_["marks"][0]["top"]))
    assert drew, "no arrangement in the sweep drew a resource, so nothing was checked"


def test_every_gap_on_the_duty_line_is_the_same(sweep):
    """FOUR OBJECTS, THREE SPACES, ONE NUMBER -- which is the whole of what was asked for.

    The line was 6, 13 and 17.6 at the opening settings: the frame padded its own marks, the
    merchant stood in what was left over, and the resource was pinned to the rectangle's far
    edge. Three different gaps on one line read as three unrelated pairs rather than as a row,
    and no amount of saying "the frame is the signal" fixes that -- the eye measures the spaces.

    SO THE ROW IS JUSTIFIED BETWEEN TWO FIXED ENDS and everything between is spaced by one
    number. That number also decides the frame's width, because the gap INSIDE the frame is the
    same gap as the ones outside it.

    MEASURED MARK TO MARK, NOT FROM THE FRAME'S EDGE. The frame carries `ip` of ground past its
    last mark; that ground belongs to the mark it surrounds, not to the space after it, so a
    guard measuring from the frame's outer edge would be asking for `g + ip` between two of the
    four pairs and `g` between the others -- the very unevenness this replaced.

    Falsify: pad the frame into the gap, pin the merchant to the frame's edge, or give the
    resource a margin of its own.
    """
    drew = 0
    for row in sweep:
        if row["centre"]:
            continue
        p = row["plate"]
        if not (p["hasPlate"] and p["hasTithe"] and p["merchant"]):
            continue
        drew += 1
        g, at, w = p["g"], p["at"], p["widths"]
        assert g >= p["igap"] - 1e-9, (
            "%s: the line is spaced %g apart, under the %g a mark keeps from a mark"
            % (_tag(row), g, p["igap"]))
        # EVERY PAIR IN THE LINE, FROM THE SLOTS THEMSELVES. There is no arithmetic here that
        # repeats the layout's -- the slots say where each drawing starts and how wide it came
        # out, and the only claim is that the space between any two of them is the same number.
        assert len(at) == len(w) == p["most"] + 2, (
            "%s: the line has %d slots and %d widths" % (_tag(row), len(at), len(w)))
        for k in range(1, len(at)):
            assert abs((at[k] - (at[k - 1] + w[k - 1])) - g) < 1e-9, (
                "%s: slot %d starts %g after slot %d ends, against a spacing of %g"
                % (_tag(row), k + 1, at[k] - (at[k - 1] + w[k - 1]), k, g))
        # AND THE TWO ENDS ARE WHERE THE RECTANGLE PUT THEM.
        assert abs(at[0] - p["ip"]) < 1e-9, (
            "%s: the line starts %g inside the rectangle, not %g" % (_tag(row), at[0], p["ip"]))
        assert abs((at[-1] + w[-1]) - (p["innerW"] - p["ip"])) < 1e-9, (
            "%s: the line ends %g from the rectangle's far edge, not %g"
            % (_tag(row), p["innerW"] - (at[-1] + w[-1]), p["ip"]))
        # AND THE FRAME STILL ENDS BEFORE WHAT COMES NEXT. Its padding eats into the gap by `ip`,
        # so at the tightest settings its edge comes close -- but never past.
        assert p["plateX"] + p["plateW"] <= p["plateX"] + at[p["most"]] + 1e-9, (
            "%s: the frame's edge has reached into the merchant's slot" % _tag(row))
    assert drew > 500, "only %d arrangements drew the whole line" % drew


@needs_node
def test_the_line_is_drawn_whole_or_not_at_all(sweep):
    """A frame with no resource beside it was a state; it is not one any more.

    THE LINE USED TO BE GIVEN UP A PIECE AT A TIME -- the merchant first, then the resource, then
    the frame -- because each was fitted into what the one before it had left. Justifying the row
    took that apart: every piece is sized from the same band and the same leftover, so when the
    leftover closes it closes for all of them at once. There is nothing left to order.

    WHICH IS WORTH A GUARD BECAUSE IT IS EASY TO BREAK QUIETLY. A refusal written against one
    piece -- a floor on the merchant, a clearance on the resource -- would bring back a line that
    is drawn in parts, and a tile missing only its resource looks exactly like Taxation.

    Falsify: refuse any one piece on a rectangle that drew the rest.
    """
    checked = 0
    for row in sweep:
        if row["centre"]:
            continue
        p = row["plate"]
        if not p["hasPlate"]:
            assert not p["hasTithe"] and not p["merchant"], (
                "%s: a rectangle with no frame drew the rest of its line" % _tag(row))
            continue
        assert p["hasTithe"], (
            "%s: the frame is drawn and its resource is not, which is the one state Taxation's "
            "empty end is supposed to mean" % _tag(row))
        assert p["merchant"], (
            "%s: the frame and the resource are drawn and the merchant between them is not"
            % _tag(row))
        checked += 1
    assert checked > 500, "only %d rectangles drew a line" % checked


@needs_node
def test_a_duty_dealt_no_resource_gets_no_resource_at_any_setting(sweep):
    """TAXATION'S EMPTY RIGHT-HAND END IS CORRECT, and it has to stay distinguishable from the
    two other ways that end can be empty: a resource whose cut is missing from the tree, which
    draws an empty dashed slot, and a rectangle too narrow for one, which draws nothing and is
    counted.

    IT READS DIFFERENTLY SINCE THE FRAMES MERGED, and that is worth saying out loud rather than
    discovering on the board. Taxation used to have no right-hand frame at all; it now has the
    same full-width frame as every other duty with nothing at that end of it. The frame is the
    same width everywhere on purpose -- that was the point of giving a one-mark duty the same
    ground as a two-mark one -- so the empty end is Taxation saying "none belongs here" in the
    same object the others say "here is yours" in.

    The first is what `tkey === null` is for and the second is what `hasTithe` is for, and this
    holds the first across every rectangle the sliders can make -- including the wide ones, where
    there is plenty of room and nothing but the deal to stop a frame appearing.

    Falsify: make placeFor ignore its third argument, or test it for truthiness somewhere that a
    missing argument reads as "yes".
    """
    for row in sweep:
        if row["centre"]:
            continue
        assert row["plate"]["titheWhenNoneIsDealt"] is False, (
            "%s: a duty dealt no resource was given one anyway" % _tag(row))


# ---------------------------------------------------------------- the tithe pool


def _v2_seats() -> dict:
    """The demo occupancy the page opens on, read out of the template as JSON-ish text."""
    src = TMPL.read_text(encoding="utf-8")
    m = re.search(r"^var V2_SEATS = (\{.*?\n\};)", src, re.M | re.S)
    assert m, "the template no longer declares V2_SEATS"
    body = m.group(1).rstrip(";")
    body = re.sub(r"(\w+):", r'"\1":', body)
    return json.loads(body)


def _lift(geo) -> int:
    """The template's own LIFT, worked out from geometry the way the page works it out."""
    d = geo.as_dict()
    return d["art"]["y"] - (d["status"]["y"] + d["status"]["height"] + 16)


def _wild_duty(geo, ring) -> str:
    """The slug the wildcard is dealt to, found rather than typed -- it has moved once already.

    AND IT IS A MAP NOW, NOT A SEQUENCE. `ring` was V2_TITHE, eight entries in geometry's duty
    order, zipped against DUTIES to find whose it was; the ring is the engine's and arrives keyed
    by slug, and zipping a dict hands back its KEYS -- so this compared slugs against a resource
    name, found nothing, and said the wildcard had not been dealt.
    """
    wild = _tithe_token()["wild"]
    for slug, key in ring.items():
        if key == wild:
            return slug
    raise AssertionError("no duty is dealt the wildcard, so its rule cannot be isolated")


def _single_duty(geo, ring) -> str:
    """A duty offering exactly one ordinary resource, for the pool-of-one case."""
    wild = _tithe_token()["wild"]
    for (slug, _, _), key in zip(geo.DUTIES, ring):
        if key is not None and key != wild:
            return slug
    raise AssertionError("no duty offers a plain resource")


# THE HEIGHT THE DUTY LINE HANDS THE CONTROL COLUMN AND THE WILDCARD'S THREE, in board pixels at
# the shipped defaults.
#
# The page works it out with lineMarkHeight(), which is bandFor() on the first cell times the
# icons slider; that needs plateFor, gridCells and a live #board, none of which a question about
# the control column should have to drag in. So both take the size as an argument and this drives
# them -- and each is driven at two other heights beside this one, so no rule below can be true
# only at today's number.
BOX_MARK_H = 51.83

# AND THE FRAME ONE RESOURCE SITS IN, at the same defaults: half a duty's row less half the air
# between the two frames. Driven as a rect rather than measured off placeFor for the reason the
# height above is driven rather than fetched -- titheTrio is a function of a frame, a list of
# aspects and a height, and a guard that had to stand a grid up to ask it anything would be
# asking about the grid.
FRAME_W, FRAME_H = 131.5, 62.0

# AND THREE ASPECTS TO LAY IN IT, AS A STUB. One narrow drawing and two square ones, which is the
# shape of today's ring -- wheat is a little over half as wide as it is tall and stone and silver
# are square. Stubbed rather than read out of the cut images for the reason MERCHANT's aspect is
# stubbed in the sweep above: the aspect is the only thing about a drawing that reaches this
# arithmetic, so a made-up one carries everything the layout depends on, and a second copy of a
# measured number is a second thing to keep in step.
#
# NOT THREE EQUAL ONES. Packing the ink and giving three equal slots agree exactly when every
# drawing is square, so a guard driven only on squares cannot tell the two arrangements apart --
# which is the one thing these were chosen over.
TRIO_SHAPES = (0.55, 1.0, 1.0)

# AND FOUR FOR THE CONTROL COLUMN, stubbed for the same reason and chosen the same way. One
# drawing wider than its square, one square, one taller than wide and one a hair under square:
# NOT four equal ones, because spacing the boxes and spacing the ink give the same answer when
# every drawing is square, which is the one arrangement that cannot tell the two rules apart.
# The real aspects are measured at build time and
# test_every_mark_in_the_column_is_measured_before_it_is_spaced holds the build to handing the
# page one for each mark; what reaches this arithmetic is only the number.
COLUMN_SHAPES = {"control:map": 1.25, "control:hire": 1.0, "control:redo_phase": 0.8,
                 "control:redo_turn": 1.05, "control:commit": 0.99,
                 "seal:allocation:actionA": 1.1}

# AND ONE MARK TOLD TO SIT SMALLER IN ITS SLOT, which the build decides and the page applies. The
# value is this file's own, not the build's: what reaches the arithmetic is a number, and a copy
# of the real one would be a second thing to keep in step. 0.8 rather than something near 1 so a
# layout that dropped it fails loudly here.
COLUMN_OPTICAL = {"control:redo_phase": 0.8}

@pytest.fixture(scope="module")
def pool(tmpl, geo):
    """Every seat's tithe pool, worked out by the template's own functions in node.

    Driven against the REAL demo occupancy and the REAL deal rather than a fixture of this file's
    own, because what is being checked is partly the deal: that the wildcard reaches whoever is
    standing on the tile it was dealt to, and that the seats on Taxation's tile bring nothing. A
    stub here would check the arithmetic and miss the thing the arithmetic is for.

    THE DEAL IS THE ENGINE'S, so which duty that is depends on the recording rather than on a
    name written here -- see _opening_deal(). Naming Construct, as this did while the ring was a
    constant in the generator, would be this file holding a copy of the deal.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    deal, tiles = _opening_deal()
    ring = _dealt_ring()
    duties = [{"slug": s, "face": deal["duty"] and
               next(f for f, d in deal["duty"].items() if d == s)}
              for s, _n, _d in geo.DUTIES]
    # NO `tithe` ON A DUTY. titheAt() asks the deal which tile the duty is on and what that tile
    # carries, so handing one here would let a page that still read d.tithe pass this.
    dmap = {s: {} for s, _n, _d in geo.DUTIES}
    seats = _v2_seats()
    occ = {slug: seats.get(slug, []) for slug in dmap}
    players = [p["id"] for p in geo.as_dict()["players"]]
    script = "\n".join([
        "var GEO = %s;" % json.dumps({
            "duties": duties,
            "art": geo.as_dict()["art"],
            # NO `controls` RECT. The marks are a row under the City and geometry publishes no
            # box for them -- see test_the_control_row_is_centred_under_the_city for why it
            # cannot. Handing one to this harness would let a guard pass against a rect the
            # board does not have.
            #
            # THE ROW COMES FROM GEOMETRY like everything else here, so a guard cannot pass by
            # agreeing with an order this file invented.
            "marks": {"pad": geo.as_dict()["marks"]["pad"],
                      "order": list(geo.as_dict()["marks"]["order"]),
                      "row": list(geo.as_dict()["marks"]["row"])},
            "canvas": geo.as_dict()["canvas"], "slots": geo.as_dict()["slots"],
            # THE PHASE COMES FROM GEOMETRY HERE TOO, so a guard on the gate cannot pass by
            # agreeing with a string this file typed. eligible() reads S.phase against this.
            "livePhase": geo.LIVE_PHASE}),
        "var PANEL_BORDER = %s;" % _decl(tmpl, "PANEL_BORDER"),
        # THE SHAPES THE COLUMN IS SPACED BY, and they are not all 1 on purpose: a square mark
        # cannot tell a rule that divides the ink from one that divides the boxes. These are the
        # real cuts' aspects, rounded as the build rounds them -- a wide drawing (the map), two
        # near-square ones and one taller than wide -- so every branch of inkHeight is taken.
        "var SHAPES = %s;" % json.dumps(COLUMN_SHAPES),
        # THE CORRECTION THE BUILD APPLIES, driven as a real one: a column where every mark is
        # told 1 cannot tell a layout that applies this from one that ignores it.
        "var OPTICAL = %s;" % json.dumps(COLUMN_OPTICAL),
        # AND A CUT FOR EACH OF THEM, so inkHeight reads the mark's own shape rather than the
        # placeholder's. The fallback is exercised by its own guard below.
        "var IMAGES = %s;" % json.dumps({k: "data:," for k in COLUMN_SHAPES}),
        "var LIFT = %d;" % _lift(geo),
        "var DUTIES = %s;" % json.dumps(dmap),
        "var TITHE = %s;" % json.dumps(_tithe_token()),
        # THE DEAL, FROM THE ONE PLACE THAT BUILDS IT. This fixture runs node itself rather than
        # through _node, so the block _node puts in front of every other harness has to be asked
        # for here by name -- not restated, which is the whole reason it is a function.
        _deal_prelude(),
        "var S = {occupancy: %s, seat: null, slot: null, tithe: null, phase: GEO.livePhase};"
        % json.dumps(occ),
        "function dutyOf(slug){ return DUTIES[slug]; }",
        # THE STANDING RULE THE POOL IS NOW BUILT ON, and the eligibility that reads it beside
        # it. Both are driven here rather than restated, for the reason the pool already is:
        # these two answers have to come from ONE walk of the occupancy or the box and the tiles
        # can disagree on screen, and a test that asked them separately would not notice.
        _function(tmpl, "standsOn"),
        _function(tmpl, "actionPhase"),
        _function(tmpl, "eligible"),
        _function(tmpl, "takeable"),
        _function(tmpl, "titheAt"),
        _function(tmpl, "canTitheAt"),
        _function(tmpl, "lifted"),
        _function(tmpl, "markIcon"), _function(tmpl, "inkRect"), _function(tmpl, "controlRow"),
        "var TRIO_SCALE = %s;" % _decl(tmpl, "TRIO_SCALE"),
        "var TRIO_MIN_AIR = %s;" % _decl(tmpl, "TRIO_MIN_AIR"),
        _function(tmpl, "titheTrio"),
        # THE SIZE THE DUTY LINE HANDS THE BOX, driven here rather than fetched. The page
        # works it out with lineMarkHeight(), which needs plateFor, bandFor, gridCells and a
        # live #board; the box itself only needs the number, which is the whole reason it is
        # an argument. 51.83 is what the line gives at the shipped defaults, and the layout is
        # driven at two other sizes as well so nothing here can be true only at that one.
        "var MARK_H = %s;" % BOX_MARK_H,
        "var FR = {x: 0, y: 0, w: %s, h: %s};" % (FRAME_W, FRAME_H),
        "var out = {tithable: {}, trio: {}, iso: {}, carries: {},",
        "           can: {}, canIso: {}, canIsoOff: {}, canOff: {}};",
        "function _can(){ return GEO.duties.filter(function(d){ return eligible(d.slug); })",
        "                     .map(function(d){ return d.slug; }); }",
        # WHICH TILES THIS SEAT MAY TITHE AT, which is what replaced the pool. The pool was a set
        # of RESOURCES across the whole board; this is a set of TILES, because the tithe is
        # declared on one.
        "function _tithable(){ return GEO.duties.filter(function(d){ return canTitheAt(d.slug); })",
        "                          .map(function(d){ return d.slug; }); }",
        "out.carries = {};",
        "GEO.duties.forEach(function(d){ out.carries[d.slug] = titheAt(d.slug); });",
        "%s.forEach(function(p){ S.seat = p;" % json.dumps(players),
        "  out.tithable[p] = _tithable();",
        "  out.can[p] = _can();",
        # AND THE SAME SEATS WITH THE PHASE TURNED OFF. The gate is the one part of this rule
        # whose failure LOOKS like success -- every duty open reads as a board with no rule --
        # so the off state is measured rather than assumed from the on state.
        "  S.phase = 'not-' + GEO.livePhase; out.canOff[p] = _can(); S.phase = GEO.livePhase; });",
        # THE WILDCARD'S THREE, DRIVEN AT FIVE ARRANGEMENTS AND NOT ONE. `real` is the shipped
        # frame, the shipped band and the three resources' own aspects; `square` replaces the
        # aspects with ones, so a rule that depended on wheat being narrow shows; `tall` gives
        # the frame height to spare and width to spare, which is the only arrangement where the
        # band can bind; `small` and `big` are the same question at two other sizes, so nothing
        # below can be true only at 51.83.
        "var SH = %s;" % json.dumps(list(TRIO_SHAPES)),
        "out.shapes = SH;",
        "out.trio.real   = titheTrio(FR, SH, MARK_H);",
        # THE SAME THREE IN TWO OTHER ORDERS, so nothing below can be true only while the narrow
        # drawing is first. A rule that laid the block out from one end and happened to agree
        # with centring would show here and nowhere else.
        "out.trio.mid    = titheTrio(FR, [1, %s, 1], MARK_H);" % TRIO_SHAPES[0],
        "out.trio.last   = titheTrio(FR, [1, 1, %s], MARK_H);" % TRIO_SHAPES[0],
        # SQUARES, so a rule that depended on one of them being narrow shows as well.
        "out.trio.square = titheTrio(FR, [1, 1, 1], MARK_H);",
        # ROOM TO SPARE ACROSS: the share binds and the air is simply larger.
        "out.trio.wide   = titheTrio({x: 0, y: 0, w: 400, h: %s}, SH, MARK_H);" % FRAME_H,
        # AND A FRAME TOO NARROW FOR THE SHARE, which is the only arrangement where the second
        # half of the ceiling does anything. The sliders reach 1.64 counters across; this is
        # 1.93, inside that, so it is a frame the board can actually produce.
        "out.trio.narrow = titheTrio({x: 0, y: 0, w: 100, h: %s}, SH, MARK_H);" % FRAME_H,
        "out.trio.small  = titheTrio(FR, SH, 30);",
        # 58 AND NOT 66: a band taller than the frame is not an arrangement this board can
        # reach -- the frame's height IS the plate's and the band is drawn inside it -- and a
        # guard driven at one would be holding a rule about a negative margin.
        "out.trio.big    = titheTrio(FR, SH, 58);",
        "out.trio.two    = titheTrio(FR, [1, 1], MARK_H);",
        "out.trio.none   = titheTrio(null, SH, MARK_H);",
        "out.trio.empty  = titheTrio(FR, [], MARK_H);",
        # AND AT AN OFFSET FRAME, because a layout that forgot to add the frame's own x would be
        # right at the origin and wrong on seven tiles out of eight.
        "out.trio.moved  = titheTrio({x: 500, y: 300, w: %s, h: %s}, SH, MARK_H);" % (FRAME_W, FRAME_H),
        "out.frame = FR;",
        # THE CONTROL ROW'S ARRANGEMENT, worked out by the page's own function. It has no
        # coordinates in it and that is the point: where the row STANDS is not knowable until
        # the wheel has placed the City, so what is measured here is the arrangement inside it.
        "var _C = controlRow(MARK_H);",
        "out.row = {width: _C.width, height: _C.height, size: _C.size, gutter: _C.gutter,",
        "           rects: GEO.marks.row.map(function(name){ var r = _C.rects[name];",
        "             return {name: name, left: r.left, top: r.top,",
        "                     width: r.width, height: r.height}; })};",
        # EVERY MARK'S DRAWN RECTANGLE IN BOARD COORDINATES. The box a mark is given IS the
        # drawing it holds now, so these are the inks and there is no second set of numbers.
        # AGAINST THE PANEL'S OWN TOP, with no border added. `.cbox` paints none -- its rule is
        # `position:absolute` and nothing else -- so a child is placed against the box itself,
        # and the browser agrees: photographed, the first mark sits exactly the column's air
        # below the panel's top edge. This harness used to add one here and the guard above used
        # to take one off again, which is how the two agreed with each other and not with the
        # board.
        # EACH COLUMN ON ITS OWN, because the block is two lists now and a flat walk would read
        # the foot of one as the head of the other. The LONG column keeps the name `rects` --
        # it is the one that divides the row and the one the rhythm guard measures -- and
        # `lines` is the set of centres both columns are placed against.
        # AND AT TWO OTHER MARK SIZES, because the row's width and its spacing both follow the
        # icons slider and a rule stated once at the default is a rule about the default.
        "out.rowSized = {};",
        "[30, %s, 66].forEach(function(z){ var c = controlRow(z);" % BOX_MARK_H,
        "  out.rowSized[z] = {width: c.width, height: c.height, size: c.size, gutter: c.gutter,",
        "                     drawn: GEO.marks.row.map(function(n){",
        "                       return c.rects[n].width; })}; });",
        # THE DEMO OCCUPANCY PROVES LESS THAN IT LOOKS, which three mutations found at once. Every
        # seat that stands on the cornucopia ALSO stands on a silver tile, so removing the union
        # changes nothing; every seat on Taxation already holds wheat, so counting Taxation
        # changes nothing; and no seat has a pool of exactly one, so the branch that answers a
        # single resource was never taken. A guard driven only by the real state agreed with all
        # three mistakes. These stand one figure on one tile so each rule is the only thing that
        # could produce the answer.
        "var REAL = S.occupancy;",
        "var ISO = {wildOnly: %s, taxOnly: %s, oneOnly: %s, nowhere: {}};" % (
            json.dumps({_wild_duty(geo, ring): ["z"]}),
            json.dumps({"taxation": ["z"]}),
            json.dumps({_single_duty(geo, ring): ["z"]})),
        "for (var k in ISO){ S.occupancy = ISO[k]; S.seat = 'z';",
        "  out.iso[k] = _tithable(); out.canIso[k] = _can();",
        # AND THE SAME ONE FIGURE WITH THE PHASE TURNED OFF, which is the only place left where
        # the gate's difference can be SEEN. Every seat in the demo deal now stands on every
        # tile, so "what this seat may act on" and "every duty" are the same list for all four
        # of them, live or not -- a gate that had stopped working would agree with that.
        "  S.phase = 'not-' + GEO.livePhase; out.canIsoOff[k] = _can();",
        "  S.phase = GEO.livePhase; }",
        "S.occupancy = REAL;",
        "process.stdout.write(JSON.stringify(out));",
    ])
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, (
        "the template's own tithe arithmetic would not run:\n%s" % done.stderr[-3000:])
    return json.loads(done.stdout)


def _tithe_token() -> dict:
    """What the generator hands the page as __TITHE__ -- the order and the wildcard."""
    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    m = re.search(r'^TITHE_WILD = "(\w+)"', src, re.M)
    assert m, "the generator no longer names the wildcard"
    wild = m.group(1)
    keys = _tithe_keys()
    return {"order": [k for k in keys if k != wild], "wild": wild}


@needs_node
def test_a_seat_may_tithe_exactly_where_it_stands_on_a_counter(pool, geo):
    """WHICH TILES, NOT WHICH RESOURCES, and that is the whole of what changed here.

    This guard used to read "the box is not a property of the selected duty" and check a POOL --
    the set of resources under every figure this seat had. The rules say otherwise:
    FullTurnAction carries `selected_duty` beside a `resolution` of RESOLVE_DUTY or TITHE,
    tithe_resources_for_position is keyed by position, and the event text reads "took the tithe
    at {duty}". A tithe is declared on a tile.

    SO THE ANSWER IS A SET OF TILES: the ones this seat stands on that carry a counter. Taxation
    carries none and is therefore never tithable however many figures are on it -- which is the
    same thing the old guard said about the pool, one object over.

    Checked against the page's REAL demo occupancy and the REAL ring, because half of what is
    being held here is the deal rather than the arithmetic.

    Falsify: offer a tile the seat does not stand on, or a tile with no counter.
    """
    seats = _v2_seats()
    ring = _dealt_ring()
    for seat, got in pool["tithable"].items():
        want = sorted(slug for slug, key in ring.items()
                      if key is not None and seat in seats.get(slug, []))
        assert sorted(got) == want, (
            "%s stands on tiles carrying something at %s and may tithe at %s"
            % (seat, want, sorted(got)))
    assert any(pool["tithable"].values()), "no seat may tithe anywhere, so this proves nothing"
    assert pool["carries"]["taxation"] is None, (
        "Taxation carries a counter in this deal, so the guard below is not testing anything")
    for seat, got in pool["tithable"].items():
        assert "taxation" not in got, "%s is offered a tithe at Taxation" % seat

    # AND THE DEAL CANNOT SHOW THE STANDING RULE, which is why the isolated cases exist. Every
    # seat in the demo occupancy stands on every duty, so "where I stand" and "every tile with a
    # counter" are the same list for all four of them -- a page that had dropped the standing
    # test entirely would agree with every line above. One figure nowhere is the whole case.
    assert pool["iso"]["nowhere"] == [], (
        "a seat standing on nothing may still tithe at %s" % pool["iso"]["nowhere"])
    assert pool["iso"]["oneOnly"] and len(pool["iso"]["oneOnly"]) < len(pool["carries"]), (
        "a seat standing on one tile may tithe at %s, which is not one tile"
        % pool["iso"]["oneOnly"])


@needs_node
def test_two_tiles_carrying_the_same_counter_are_two_different_tithes(pool, geo):
    """THE THING THE POOL COULD NOT SAY, and the reason it had to go.

    A pool is a set of resources, so two tiles both carrying stone collapsed into one entry and
    the board could not name which stone you had taken. The old guard asserted that collapse as
    a feature -- "figures on two stone tiles give you stone, not stone twice" -- which is true
    about the RESOURCE and false about the MOVE: the engine's tithe is declared at a position,
    so those are two different declarations that happen to gain the same thing.

    THE DEAL HAS A PAIR IN IT, which is what makes this checkable at all rather than a statement
    about a board that might never occur. If a future ring has no duplicate counter under one
    seat this fails loudly rather than passing vacuously.

    Falsify: collapse the tithable tiles by their resource again.
    """
    ring = _dealt_ring()
    pairs = {}
    for seat, got in pool["tithable"].items():
        by_key = {}
        for slug in got:
            by_key.setdefault(ring[slug], []).append(slug)
        twins = {k: v for k, v in by_key.items() if len(v) > 1}
        if twins:
            pairs[seat] = twins
    assert pairs, (
        "no seat in this deal stands on two tiles carrying the same counter, so the collapse "
        "this guard exists to prevent could not be seen: %s" % pool["tithable"])
    for seat, twins in pairs.items():
        for key, slugs in twins.items():
            assert len(set(slugs)) == len(slugs), (
                "%s is offered %s twice at the same tile" % (seat, key))


@needs_node
def test_the_wildcard_is_the_only_counter_that_asks_which_resource(pool, tmpl):
    """ONE TILE IN FOUR ASKS A QUESTION, AND IT IS THE ONLY ONE THAT EXPANDS.

    tithe_resources_for_position returns nothing on Taxation, ONE resource on a plain counter and
    three on the cornucopia. So the resource is only a decision on the wildcard, and everywhere
    else it is whatever is sitting on the tile.

    THE WILDCARD USED TO UNION ITSELF AWAY. Under the pool it never appeared as a thing to
    choose -- it put the other three in and vanished -- which was the right rendering of a pool
    and is the wrong one of a tile. It IS a tile, you stand on it, and you may tithe there; what
    it cannot do is name your resource for you.

    AND THE ANSWER IS GIVEN WHERE THE QUESTION IS ASKED. It used to be given in a panel on the
    other side of the board; the cornucopia's own frame holds the three now, and only that
    tile's frame has a second face to show.

    Falsify: expand a plain counter, or set a resource when the wildcard is taken.
    """
    wild = _tithe_token()["wild"]
    order = _tithe_token()["order"]

    # THE PAGE'S OWN RULE FOR WHEN THE THREE ARE THERE, read rather than re-derived.
    draw = _code(_function(tmpl, "drawExpansion"))
    assert "titheAt(S.duty) === TITHE.wild" in draw, (
        "the three no longer appear for the wildcard alone:\n%s" % draw)
    # BOTH SWEEPS, WHICH THE COUNT IS WHAT HOLDS. The function hides the counter and shows the
    # three, and a membership test passes while either one of them still names the tile -- so
    # dropping the test from the counter's sweep would leave every wildcard tile on the board
    # standing its cornucopia down whenever any one of them was chosen. There is one such tile
    # in today's deal, which is exactly the kind of fact that stops being true in a ring edit.
    assert draw.count("m.dataset.duty === S.duty") == 2, (
        "the expansion is not tied to the tile it belongs to on both sweeps:\n%s" % draw)
    # AND THEY ARE BUILT STANDING DOWN. drawGrid runs after render() at boot and on every slider
    # event, so a pick created without `away` is on the board for as long as it takes something
    # else to happen -- which at boot is until the first click.
    assert '"tmark pick away"' in _tithe_block(tmpl), (
        "the wildcard's three are drawn showing and hidden afterwards, so they flash on every "
        "rebuild:\n%s" % _tithe_block(tmpl))

    # AND ONLY THE WILDCARD'S TILE BUILDS THEM, which is the other half: a board that drew three
    # picks on every tile and hid them would still be one class away from showing them.
    block = _tithe_block(tmpl)
    assert "tkey === TITHE.wild" in block, (
        "every tile builds the three, not just the one that asks:\n%s" % block)
    assert "TITHE.order" in block and "tithePool" not in block, (
        "the wildcard is not offering every resource there is:\n%s" % block)

    # AND THE CLICK THAT SETS THE RESOURCE EVERYWHERE ELSE.
    take = _code(_function(tmpl, "titheAtTile"))
    assert "=== TITHE.wild ? null :" in take.replace("\n", " "), (
        "a plain counter no longer names its own resource:\n%s" % take)

    # A FIGURE ON THE CORNUCOPIA ALONE may tithe, and only there.
    assert pool["iso"]["wildOnly"], (
        "a figure on the cornucopia alone may not tithe anywhere")
    carried = {pool["carries"][s] for s in pool["iso"]["wildOnly"]}
    assert carried == {wild}, (
        "a figure on the cornucopia alone may tithe at %s, which carry %s"
        % (pool["iso"]["wildOnly"], sorted(carried)))
    assert len(order) == 3, "the wildcard's three answers are no longer three"


@needs_node
def test_a_plain_counter_is_not_a_choice_and_the_tile_names_it(pool, tmpl):
    """WHERE THERE IS NOTHING TO CHOOSE, CHOOSING THE TILE CHOOSES IT.

    `onlySlot` settled this shape for a duty holding one action and `onlyTithe` used to settle it
    for a pool holding one resource. The pool is gone and the shape survives it in a stronger
    form: on a plain counter there was never a decision to make at all, because the rules give
    you what is sitting on the tile. So the resource is set by the click that picks the tile, and
    the confirm is live immediately.

    THE CONFIRM IS THE PROOF. `ready` withholds it while a tithe has no resource, so a plain
    counter that failed to name itself would leave the board with a tile chosen, a resource lit
    and no way to proceed -- which is exactly the state the old onlyTithe existed to avoid.

    Falsify: leave S.tithe null for a plain counter, or set one for the wildcard.
    """
    take = " ".join(_code(_function(tmpl, "titheAtTile")).split())
    assert "var key = el.dataset.tithe;" in take, (
        "the click no longer reads the resource off the element it landed on, so three picks on "
        "one tile would all set the same thing:\n%s" % take)
    assert "S.tithe = key === TITHE.wild ? null : key;" in take, (
        "the tile no longer names its own resource:\n%s" % take)
    ready = _code(tmpl)
    assert "S.slot && !(S.slot === TITHE_SLOT && !S.tithe)" in " ".join(ready.split()), (
        "the confirm no longer waits for a tithe to name a resource")

    # AND THE RECONCILE RE-DERIVES IT rather than remembering, which is what makes a tithe
    # carried across a seat change impossible to leave pointing at the wrong resource.
    rec = " ".join(_code(_function(tmpl, "reconcileTithe")).split())
    assert "var key = titheAt(S.duty)" in rec and "TITHE.wild" in rec, (
        "the reconcile no longer re-derives the resource from the tile:\n%s" % rec)
    assert pool["iso"]["oneOnly"], "the isolated single-tile case offers no tithe at all"


@needs_node
def test_the_wildcards_three_are_drawn_at_one_height(pool, tmpl):
    """THREE PICTURES OF THREE THINGS, AT ONE SIZE, so they can be compared at a glance.

    This is the rule the Take Tithe box's column was built on and it has outlived the box. An
    icon whose size carries something other than what it is a picture of is an icon you cannot
    read against the one beside it: in the box it was how many OTHER resources you happened to
    hold, and here it would be its own aspect, with the narrow drawing coming out taller to use
    up the width it did not need.

    AND SMALLER THAN THE COUNTER THEY REPLACE, BY CONSTRUCTION. TRIO_SCALE is below 1 and the
    size is the band times it, so "never taller than the cornucopia" is arithmetic rather than a
    check somebody has to keep. The frame WILL hold them larger -- 86% of a counter, packed as
    tightly as it allows -- and that size is refused on purpose, because what is left over at it
    is 4px between the drawings inside a frame whose ends keep 5.1.

    THE CEILING HAS TWO HALVES AND BOTH DO WORK. Normally the share binds and the air is whatever
    the frame has spare; on a frame too narrow to hold three at that share with their air, the
    DRAWINGS give way rather than the gaps, down to TRIO_MIN_AIR of their own height. Both are
    exercised below, because a `min` with one reachable term is a term and a comment.

    THE SHAPES AND THE HEIGHT ARE BOTH ARGUMENTS. Nothing in here fetches SHAPES, TITHE.order or
    the grid, which is what lets this question be asked at eight arrangements without standing a
    board up -- and is the same reason the box's layout took its size as an argument.

    Falsify: size each drawing by its own aspect, drop either half of the ceiling, or go and
    fetch the aspects instead of being handed them.
    """
    src = _code(_function(tmpl, "titheTrio"))
    assert re.search(r"function titheTrio\(fr, shapes, band\)", src), (
        "the trio no longer takes its shapes and its height:\n%s" % src)
    for fetched in ("SHAPES", "TITHE.", "GEO."):
        assert fetched not in src, (
            "the trio reaches for %s instead of being handed it:\n%s" % (fetched, src))
    assert not re.search(r"[^.\w]\d{2,}", src), (
        "the trio's layout has a number typed into it:\n%s" % src)
    # ITS OWN TWO CONSTANTS AND NOT THE FRAMES' GAP. FRAME_GAP answers "how much air between the
    # duty's frame and the resource's"; moving it to settle that question must not resize every
    # drawing on every wildcard tile.
    assert "TRIO_SCALE" in src and "TRIO_MIN_AIR" in src, (
        "the trio no longer reads its own size and floor:\n%s" % src)
    assert "FRAME_GAP" not in src and "TRIO_GAP" not in src, (
        "the trio is spaced by the air between the FRAMES:\n%s" % src)

    band = BOX_MARK_H
    share = float(_decl(tmpl, "TRIO_SCALE"))
    floor = float(_decl(tmpl, "TRIO_MIN_AIR"))
    assert 0 < share < 1, (
        "the three are drawn at %g of a counter, which is not smaller than one" % share)

    for name, rects in pool["trio"].items():
        if rects is None:
            continue
        heights = {r["h"] for r in rects}
        assert len(heights) == 1, (
            "%s: the three are drawn at %s" % (name, sorted(heights)))

    for name, b in (("real", band), ("mid", band), ("last", band), ("square", band),
                    ("wide", band), ("narrow", band), ("small", 30), ("big", 58),
                    ("two", band)):
        rects = pool["trio"][name]
        assert rects[0]["h"] <= b * share + 1e-9, (
            "%s: the three are drawn at %g, past %g of a counter of %g"
            % (name, rects[0]["h"], share, b))

    # THE SHARE BINDS WHERE THE FRAME HAS THE ROOM.
    for name in ("real", "wide", "two"):
        assert abs(pool["trio"][name][0]["h"] - band * share) < 1e-9, (
            "%s: the three come out at %g rather than at their share of a counter, %g"
            % (name, pool["trio"][name][0]["h"], band * share))

    # AND THE FRAME BINDS WHERE IT HAS NOT, with the floor left standing underneath. Without this
    # the second term could be deleted and every measurement above would still pass.
    fr = pool["frame"]
    for name, width in (("narrow", 100.0), ("square", fr["w"])):
        rects = pool["trio"][name]
        assert rects[0]["h"] < band * share - 1e-9, (
            "%s: the frame no longer binds, so the floor is never reached" % name)
        gap = rects[1]["x"] - (rects[0]["x"] + rects[0]["w"])
        assert abs(gap - floor * rects[0]["h"]) < 1e-9, (
            "%s: squeezed into its frame the three sit %g apart, not the %g of their own height "
            "they may never be closer than" % (name, gap, floor * rects[0]["h"]))

    # AND EACH IS ITS OWN WIDTH AT THAT ONE HEIGHT, which is what "one size" has to mean for
    # drawings that are not all the same shape.
    for name, shapes in (("real", list(TRIO_SHAPES)),
                         ("mid", [1, TRIO_SHAPES[0], 1]),
                         ("last", [1, 1, TRIO_SHAPES[0]]),
                         ("square", [1, 1, 1])):
        rects = pool["trio"][name]
        for r, want in zip(rects, shapes):
            assert abs(r["w"] - r["h"] * want) < 1e-9, (
                "%s: a drawing of aspect %g is %g wide at a height of %g"
                % (name, want, r["w"], r["h"]))


@needs_node
def test_the_three_are_packed_by_ink_and_spaced_by_four_equal_gaps(pool, tmpl):
    """OUTSIDE, BETWEEN, BETWEEN, OUTSIDE -- one number, which is the control column's own rule.

    The arrangement before this one packed the ink as tightly as the frame allowed and spent the
    frame's OWN vertical margin at the two ends: 4.0 between the drawings against 5.1 outside
    them. Three things pushed together inside a box with room at the edges, and the gap that
    says "these are separate choices" was the smallest one on the line. Drawing them a little
    smaller and sharing what is left four ways fixes both at once.

    AND IT IS STILL PACKED BY INK, WHICH IS A DIFFERENT QUESTION FROM THE SPACING. The line's own
    rule is equal boxes sized by the widest drawing in the set -- slotsFor -- and it is right
    there, because four acolytes stand over four slots and the columns have to line up. Nothing
    stands over these. Wheat is a little over half as wide as it is tall, so equal slots would
    put a wide gap beside it and a narrow one beside the others: the INK is what is spaced here,
    which is what makes the four gaps equal and is why the row is even.

    THE TOTAL INK IS THE TEST OF THAT. Three equal slots would give every drawing the widest
    one's box, so the row would occupy three heights across; packed, it occupies the sum of the
    aspects, which for this set is 2.55.

    AND THE FRAME'S OWN CORNER IS ADDED. A layout that forgot it would be right on a tile at the
    origin and wrong on the other seven.

    Falsify: keep a margin that belongs to the frame rather than to the arrangement, give each
    drawing an equal slot, or drop the frame's x and y.
    """
    fr = pool["frame"]
    frames = {"real": fr, "square": fr, "small": fr, "big": fr, "two": fr,
              "mid": fr, "last": fr,
              "wide": {"x": 0, "y": 0, "w": 400, "h": FRAME_H},
              "narrow": {"x": 0, "y": 0, "w": 100, "h": FRAME_H},
              "moved": {"x": 500, "y": 300, "w": FRAME_W, "h": FRAME_H}}

    for name, frame in frames.items():
        rects = pool["trio"][name]
        gaps = [round(rects[0]["x"] - frame["x"], 9)]
        for i in range(len(rects) - 1):
            gaps.append(round(rects[i + 1]["x"] - (rects[i]["x"] + rects[i]["w"]), 9))
        gaps.append(round((frame["x"] + frame["w"])
                          - (rects[-1]["x"] + rects[-1]["w"]), 9))
        assert len(set(gaps)) == 1, (
            "%s: the row's gaps are %s -- outside, between, outside should be one number"
            % (name, gaps))
        assert gaps[0] >= -1e-9, "%s: the row starts %g outside its frame" % (name, -gaps[0])
        assert len(gaps) == len(rects) + 1, (
            "%s: %d drawings should make %d gaps, not %d"
            % (name, len(rects), len(rects) + 1, len(gaps)))

        # AND CENTRED VERTICALLY ON THE FRAME, which is a second question: the drawings are
        # shorter than the counter they replace, so there is more room above and below than one
        # resource keeps and all of it belongs at both ends.
        top = rects[0]["y"] - frame["y"]
        bottom = (frame["y"] + frame["h"]) - (rects[0]["y"] + rects[0]["h"])
        assert abs(top - bottom) < 1e-9, (
            "%s: %g of air above the row and %g below" % (name, top, bottom))

    # PACKED, NOT SLOTTED. The ink across is the sum of the aspects at one height; three equal
    # slots would make it three heights, and for a set that is all squares the two are the same
    # thing -- which is why this is asked of the set that is not.
    rects = pool["trio"]["real"]
    h = rects[0]["h"]
    ink = sum(r["w"] for r in rects)
    assert abs(ink - h * sum(TRIO_SHAPES)) < 1e-9, (
        "the row's ink is %g where three drawings of these shapes at %g come to %g"
        % (ink, h, h * sum(TRIO_SHAPES)))
    assert ink < h * len(TRIO_SHAPES) * max(TRIO_SHAPES) - 1, (
        "the row occupies as much as three equal slots would, so nothing is packed")

    # AND THE ORDER OF THE THREE CHANGES NOTHING. A row laid from one end would agree with this
    # while the narrow drawing was first and part company the moment it moved.
    sizes = {pool["trio"][k][0]["h"] for k in ("real", "mid", "last")}
    assert len(sizes) == 1, (
        "moving the narrow drawing along the row resizes all three: %s" % sorted(sizes))

    # NOTHING TO LAY OUT IS ANSWERED WITH NOTHING, rather than with an empty frame's worth of
    # rectangles at a height nobody asked for.
    assert pool["trio"]["none"] is None, "a trio was laid out in a frame that is not there"
    assert pool["trio"]["empty"] is None, "a trio was laid out for no resources"


def test_a_control_is_drawn_at_the_height_the_duty_line_draws_a_resource(tmpl):
    """ONE SLIDER CARRIES EVERY MARK ON THE BOARD, and the column is told rather than asked.

    The wheat on a tile and the wheat in the Take Tithe box were the same thing said twice and
    were drawn at 51.8 and at 65, because the tile sized its resource from the duty line's band
    and the box divided its own column by three. Nothing failed; the two were simply never
    compared, and a player cannot compare them either when they are two sizes.

    THE BOX IS GONE AND THE RULE OUTLIVED IT, because the control column was laid out on the
    box's rows and inherited it. Map, Hire and Confirm are read down the same board as the duty
    marks, so they are drawn at the same height, and the icons slider moves all of them.

    TOLD, NOT ASKED. controlRow takes the size as an argument so that a question about the column
    does not drag plateFor, bandFor, gridCells and a live #board in with it -- which is what lets
    the guards above drive it at three sizes. What this asserts is the other half: that the page
    hands it the DUTY LINE's number and not one of its own.

    AND THE WILDCARD'S THREE ARE HANDED IT TOO, through the single resource's own drawn height,
    so a tile that expands cannot put three drawings on the board at a size the slider does not
    reach.

    Falsify: type a size at either call site, or let controlRow work the height out again.
    """
    src = _code(_function(tmpl, "lineMarkHeight"))
    assert "bandFor(" in src and "iconScale()" in src, (
        "the duty line's resource height is no longer read off the grid's own band:\n%s" % src)
    assert "plateFor(" in src and "gridCells()" in src, (
        "the height is no longer measured from a real cell:\n%s" % src)

    body = _code(tmpl)
    assert "controlRow(lineMarkHeight())" in body, (
        "the control column is not sized from the duty line, so it can drift from the marks")
    assert re.search(r"titheTrio\(L\.titheFrame, tshapes, tat\.h\)", body), (
        "the wildcard's three are not sized from the resource they replace")

    # AND NOBODY HANDS EITHER A NUMBER. A literal at a call site is the whole failure coming
    # back, with the column and the line agreeing until either moves.
    typed = re.findall(r"(?:controlRow\(|titheTrio\([^)]*,)\s*[\d.]+\s*[,)]", body)
    assert not typed, "a size is typed into a call instead of coming from the line: %s" % typed


def test_choosing_an_action_puts_the_resource_down(tmpl):
    """S.slot AND S.tithe ARE TWO HALVES OF ONE ANSWER, so one cannot outlive the other.

    "I am taking a tithe, and it is stone" is one sentence. Choose an action afterwards and the
    resource has to go with it, or the board keeps a resource chosen underneath an action and the
    confirm gate reads a stale yes.

    ALL THREE ROUTES, which is the half that was missed. The line went into `select()` -- the
    route the action PICTURES take -- and not into `pickAction`, the route the action MARKS take,
    so clicking a mark left the resource set while clicking the picture cleared it. Two ways to
    make one choice, disagreeing. Found by driving the page rather than by reading it.

    Falsify: drop `S.tithe = null` from any of select, pickAction or pickDuty.
    """
    for fn in ("select", "pickAction", "pickDuty"):
        body = _code(_function(tmpl, fn))
        assert re.search(r"S\.tithe = null;", body), (
            "%s does not put the resource down, so it can outlive the action:\n%s" % (fn, body))


@needs_node
def test_the_tile_a_tithe_is_declared_on_wears_the_chosen_rim(tmpl):
    """A TITHE IS A CHOICE AT A TILE, so the tile it is taken at is chosen.

    THIS GUARD SAID THE OPPOSITE FOR A ROUND AND THE REASON IS WORTH KEEPING. While a tithe came
    out of a pool it belonged to no tile -- "nobody moves when you take a tithe, so it does not
    matter which duty was selected" -- and the board sat with the gold rim on whichever tile you
    happened to be looking at while the Take Tithe box was lit, which was two answers to a
    question with one. So dutyChosen grew a `S.slot !== TITHE_SLOT` half.

    THE ENGINE SAYS THE TITHE IS AT A TILE. FullTurnAction carries `selected_duty` beside a
    `resolution` of RESOLVE_DUTY or TITHE, and the event text reads "took the tithe at {duty}".
    The tile a tithe is declared on is chosen in exactly the sense this asks about, so the half
    has come back off and the rule is the plain one again.

    THE CASE IN THE MIDDLE IS STILL NOT A MISTAKE. A duty with no action chosen yet wears the
    rim -- pickDuty puts the duty down and clears the slot -- so a null slot is chosen. A guard
    demanding a slot as well would forbid the state the board is in for the whole moment between
    picking a duty and picking what to do there.

    AND NOTHING IS CHOSEN WHILE PEOPLE ARE BEING SOWN, which is the half this rule gained last.
    "Chosen" answers which duty ACTION you are taking and a sow does not ask that -- and the rim
    lives on the bottom edge, which is the edge the sow marks use. The duty itself survives: this
    hides the rim, S.duty is untouched, and reconcile() still decides whether the choice is legal
    when Action Selection comes back.

    AND IT IS STILL ONE RULE IN ONE PLACE: test_both_places_that_draw_the_rim_ask_the_one_rule
    holds render() and drawGrid()'s sweep to asking dutyChosen rather than either of them
    spelling the question out again. That guard is why the phase belongs HERE. Written into
    drawGrid's sweep instead it changed nothing a player could see, because render() sets the
    same class and does not call drawGrid -- the rim simply stayed put across a phase change.

    Falsify: put the tithe exclusion back and the tile a tithe is taken at goes dark; drop the
    phase and the chosen rim burns through the sow.
    """
    prelude = "\n".join([
        "var TITHE_SLOT = %s;" % _decl(tmpl, "TITHE_SLOT"),
        # The phase is part of the rule now, so the stand-in state has to carry one -- and the
        # name comes from the module rather than from this file, exactly as the page reads it.
        'var GEO = {sowPhase: "sow", livePhase: "action"};',
        'var S = {duty: null, slot: null, phase: "action"};',
        _function(tmpl, "actionPhase"),
        _function(tmpl, "dutyChosen"),
        "function at(duty, slot){ S.duty = duty; S.slot = slot; return dutyChosen('clerical'); }",
        'function sowing(duty){ S.phase = "sow"; var r = at(duty, "actionA");'
        ' S.phase = "action"; return r; }',
    ])
    got = _node(prelude, "[at('clerical', 'actionA'), at('clerical', null),"
                         " at('clerical', TITHE_SLOT), at('produce', 'actionA'),"
                         " at('produce', TITHE_SLOT), sowing('clerical'),"
                         " at('clerical', 'actionA')]")
    assert got == [True, True, True, False, False, False, True], (
        "dutyChosen answered %s for: clerical+action, clerical+nothing, clerical+tithe, "
        "another duty+action, another duty+tithe, clerical while sowing, and clerical again "
        "after the sow -- the last two being that the rim goes out during a sow and the choice "
        "itself survives it" % got)


def test_the_confirm_waits_for_the_resource(tmpl):
    """A TITHE IS TWO HALVES AND THE CONFIRM MAY NOT APPEAR ON THE FIRST.

    `S.slot` alone used to be the whole question, because every answer it could hold was
    complete. A tithe is not: offering the confirm the moment the box is pressed lets you commit
    a choice you have not made. A pool of one answers itself, so this is never in the way of the
    common case.

    AND IT IS ONE RULE WITH TWO READERS NOW. The condition was a local in render() while the
    only thing that cared was whether the mark was drawn. Pressing the mark does something, so
    "is it offered" and "what does pressing it do" have to be the same question -- a second copy
    is how a mark that is hidden ends up still acting, or a mark that is shown ends up inert.

    Falsify: gate the confirm on S.slot alone again; let render draw the mark from its own copy
    of the condition; let the press skip it.
    """
    cond = _code(_function(tmpl, "committable"))
    assert "S.slot" in cond and "S.tithe" in cond and "TITHE_SLOT" in cond, (
        "the confirm no longer waits for a resource when a tithe is being taken: %s" % cond)
    body = _code(_function(tmpl, "render"))
    # AND THE MARK IS DRAWN FROM WHETHER THIS PHASE MAY BE LEFT, of which a committable choice
    # is one case. Action Selection waits for a choice and Sowing waits for the sow; the two
    # outer phases have nothing to wait for, because taking either building's offer is optional.
    assert re.search(r'toggle\("off", !confirmable\(\)\)', body), (
        "the confirm is not drawn from whether this phase may be left:\n%s" % body[-900:])
    ready = _code(_function(tmpl, "confirmable"))
    assert "committable()" in ready, (
        "leaving Action Selection no longer waits for a choice: %s" % ready)
    # AND SOWING HAS NO CONFIRM OF ITS OWN ANY MORE, so what is asked there is whether anything
    # is still open to refuse -- and, with no recording driving, whether the hand is empty, which
    # is the only thing a hand-worked sow can say about being finished.
    assert "sowRefusable()" in ready, (
        "leaving Sowing no longer asks whether a question is open to refuse: %s" % ready)
    assert "S.hand.length" in ready, (
        "the hand-worked sow may be left with people still in the air: %s" % ready)
    assert "var ready" not in body, (
        "render works the condition out a second time instead of asking committable()")
    asks = _code(_function(tmpl, "endTurnAsk"))
    assert "committable()" in asks, (
        "pressing the confirm does not ask whether there was anything to confirm: %s" % asks)


def test_a_change_of_seat_reconciles_a_tithe_already_chosen(tmpl):
    """THE POOL BELONGS TO THE SEAT, so changing seat can take the chosen resource away.

    Left alone the board sat with the Take Tithe box lit and NOTHING IN IT, offering a confirm
    for a move the new seat cannot make. A resource no longer in the pool falls back to whatever
    the pool answers by itself; an empty pool puts the whole choice down.

    AND IT IS NOT DONE IN render(). render is called from everywhere, and a render that quietly
    rewrites the state is one nobody can reason about -- so the reconciliation happens where the
    seat changes, which is the only place it can be needed.

    Falsify: drop the call from the seat handler, or move it inside render.
    """
    body = _code(_function(tmpl, "reconcileTithe"))
    assert "canTitheAt(S.duty)" in body, (
        "the reconciliation no longer asks whether the new seat may tithe at the tile\n"
        "the choice was declared on")
    assert "S.slot = null" in body, (
        "a tithe at a tile this seat has lost no longer puts the choice down:\n%s" % body)
    # AND THE RESOURCE IS RE-DERIVED, not remembered. A plain counter has one answer and the new
    # tile is where it comes from, so a tithe carried across a seat change cannot keep pointing
    # at a resource the tile does not offer. Only the wildcard remembers, and only while what it
    # remembers is still one of the three.
    assert "var key = titheAt(S.duty)" in body, (
        "the resource is no longer taken from the tile on reconcile:\n%s" % body)
    assert "TITHE.order.indexOf(S.tithe)" in body, (
        "a wildcard tithe can survive with a resource that is not one of the three:\n%s" % body)
    # THROUGH reconcile(), WHICH IS THE PAIR. The seat picker called reconcileTithe alone while
    # the tithe was the only half there was; the duty half arrived with eligibility and was
    # forgotten at exactly this call site in the first draft. So what is pinned is that the seat
    # change reconciles BOTH, by whatever name the pair goes under -- parsed, not matched, so the
    # guard keeps meaning this when the pair grows a third member.
    wire = _code(_function(tmpl, "wireGrid"))
    assert re.search(r"S\.seat = seat\.value;\s*reconcile\(\);", wire), (
        "the seat picker does not reconcile:\n%s" % wire[-400:])
    pair = _code(_function(tmpl, "reconcile"))
    assert "reconcileTithe()" in pair and "reconcileDuty()" in pair, (
        "reconcile() no longer does both halves: %s" % pair)
    assert "reconcileTithe" not in _code(_function(tmpl, "render")), (
        "render rewrites the state, so what it draws depends on how often it has run")


@needs_node
def test_a_seat_may_act_exactly_where_its_figures_stand(pool):
    """BOTH MOVES IN ACTION SELECTION NEED AN ACOLYTE ON A DUTY TILE, so this is the rule.

    Driven against the real demo occupancy and against four isolated cases, because the demo
    state is generous: p3 stands on seven of the eight duties, so a rule that answered "all" and
    a rule that answered correctly look nearly identical from p3's seat alone.

    Falsify: return every duty, or read S.duty instead of the occupancy.
    """
    seats = _v2_seats()
    for seat, got in pool["can"].items():
        want = sorted(s for s, on in seats.items() if seat in on)
        assert sorted(got) == want, (
            "%s stands on %s and the board offers %s" % (seat, want, sorted(got)))

    # A SEAT STANDING NOWHERE MAY ACT NOWHERE, which is the state the engine cannot produce --
    # sowing guarantees a figure on at least one tile. Kept because it is the cheapest way to
    # find a rule that quietly divides by the number of your own figures, and driven by a seat
    # standing on nothing rather than by whichever seat the demo deal happens to leave out.
    assert pool["canIso"]["nowhere"] == [], pool["canIso"]["nowhere"]
    assert pool["canIso"]["taxOnly"] == ["taxation"], pool["canIso"]["taxOnly"]


@needs_node
def test_being_able_to_act_is_wider_than_being_able_to_tithe(pool):
    """TAXATION IS THE WHOLE OF THIS TEST, and it is why the two questions stay separate.

    It is the one duty with no counter, so figures there make its ACTIONS available and offer no
    tithe. "You may act here" is a SUPERSET of "you may tithe here" -- so a board that defined
    one as the other would have quietly made Taxation unplayable, which reads as a missing
    feature rather than as a bug.

    Falsify: define eligibility as canTitheAt, or give Taxation a counter.
    """
    assert pool["canIso"]["taxOnly"] == ["taxation"] and pool["iso"]["taxOnly"] == [], (
        "a figure on Taxation alone: may act on %s, may tithe at %s"
        % (pool["canIso"]["taxOnly"], pool["iso"]["taxOnly"]))
    for seat, can in pool["can"].items():
        got = pool["tithable"][seat]
        assert set(got) <= set(can), (
            "%s may tithe at %s but may only act at %s" % (seat, got, can))


@needs_node
def test_everything_is_refused_outside_action_selection(pool):
    """ELIGIBILITY BELONGS TO ONE PHASE, AND THE OTHER THREE NOW SAY SO.

    This guard used to assert the opposite, and the comment it carried said why: the other
    phases were labels with nothing behind them, so refusing there would have been the board
    answering a question it had not put. They all have questions now -- a Dormitory return, a
    recorded sow, a Library move -- and none of those questions is "which duty do you act on".
    An action is choosable in the phase that asks for one, and nowhere else.

    AND THE ON STATE IS MEASURED, which is the half this guard has always been for. It used to
    measure the off state because a gate stuck open looks like a board with no rule; now the
    risk runs the other way -- a gate stuck shut would produce the refusals below and nothing
    else -- so what has to be shown is that Action Selection still opens exactly where this seat
    stands.

    Falsify: open the duties again outside Action Selection; close them inside it; compare
    against a typed "action".
    """
    want = sorted(d for d in _v2_seats())
    # THE GATE IS SHUT EVERYWHERE ELSE.
    for seat, got in pool["canOff"].items():
        assert got == [], (
            "outside Action Selection %s may still act on %s" % (seat, sorted(got)))
    # AND OPEN WHERE IT SHOULD BE, which is what tells a working gate from one stuck shut. The
    # demo deal stands every seat on every tile, so the whole ring is the right answer here.
    for seat, got in pool["can"].items():
        assert sorted(got) == want, (
            "in Action Selection %s is refused %s" % (seat, sorted(set(want) - set(got))))
    # AND ONE FIGURE SHOWS BOTH HALVES AT ONCE: a seat standing on Taxation alone may act on
    # Taxation while the phase is live, and on nothing at all outside it.
    assert pool["canIso"]["taxOnly"] == ["taxation"], pool["canIso"]["taxOnly"]
    assert pool["canIsoOff"]["taxOnly"] == [], (
        "outside Action Selection a seat standing on one tile may still act on %s"
        % pool["canIsoOff"]["taxOnly"])
    assert not pool["canIso"]["nowhere"] and not pool["canIsoOff"]["nowhere"], (
        "a seat standing nowhere may act somewhere")


def test_everything_a_tile_offers_asks_one_rule(tmpl):
    """ONE WALK OF THE OCCUPANCY, FOUR READERS, because a disagreement would be ON SCREEN.

    A tile offers three things -- two actions and a tithe -- and the board draws a fourth thing
    about them, which is whether the cards are charcoal. Written separately they drift, and the
    drift is visible: the board offered an ACTION at a tile where it refused the TITHE.

    THAT IS NOT HYPOTHETICAL, IT SHIPPED. A tithe asked `standsOn` AND `eligible`; an action
    asked `eligible` alone, and eligible() opens with "outside Action Selection every duty is
    open" -- so in Beginning of Turn a charcoal card could be pressed, its frame went gold and the
    commit mark came up, for a duty with none of your Acolytes on it. Reported from the board.

    SO THERE IS ONE PREDICATE AND EVERYTHING ASKS IT. takeable() is standing AND eligibility;
    the phase half is an AND, so while eligible() stays open outside Action Selection the pair
    reduces to standing, which is what the cards draw -- and if the phase rule ever tightens,
    all four readers tighten together.

    Falsify: inline the occupancy walk anywhere; let one of the three gestures ask eligible()
    alone again; draw the cards from a different question.
    """
    rule = _code(_function(tmpl, "takeable"))
    assert "standsOn(S.seat, slug)" in rule and "eligible(slug)" in rule, (
        "the one rule no longer asks both halves: %s" % rule)
    for name in ("takeable", "eligible", "canTitheAt"):
        body = _code(_function(tmpl, name))
        assert "indexOf(seat)" not in body and "indexOf(S.seat)" not in body, (
            "%s walks the occupancy itself, so there are two answers again:\n%s" % (name, body))
    can = _code(_function(tmpl, "canTitheAt"))
    assert "takeable(slug)" in can, (
        "a tithe is gated by something other than the one rule:\n%s" % can)
    for name, asked in (("pickAction", "duty"), ("select", "S.duty")):
        body = _code(_function(tmpl, name))
        assert "takeable(%s)" % asked in body, (
            "%s no longer asks the one rule, so an action can be taken where a tithe cannot:\n%s"
            % (name, body))
    assert "takeable(S.duty)" in _code(_function(tmpl, "render")), (
        "the cards are drawn from a different question than the one that gates the press")
    assert "takeable(slug) ? onlySlot(slug)" in _code(_function(tmpl, "pickDuty")), (
        "a duty with one action still chooses it where it cannot be taken, which puts the "
        "commit mark up for a choice the board refuses")
    standing = _code(_function(tmpl, "standsOn"))
    assert "S.occupancy[slug]" in standing and "indexOf(seat)" in standing, (
        "the standing rule no longer reads the occupancy: %s" % standing)


def test_a_refused_press_changes_nothing_and_makes_no_sound(tmpl):
    """A PRESS YOU CANNOT MAKE MUST NOT COST YOU THE ONE YOU HAD.

    Three routes reach a choice -- the rectangle, the mark, and the card above -- and each
    refuses BEFORE it touches the state or the sound. A refusal that also cleared the selection
    would be the worst of both: you learn you cannot do this, and you have to redo the thing you
    could. A refusal that played `select` would sound exactly like being accepted.

    THE CARD ASKS A DIFFERENT QUESTION, and that is deliberate. pickAction asks about the duty in
    the press; select() has no duty in the press at all, so it asks about S.duty -- which a change
    of SEAT can make ineligible with nothing clicked.

    pickDuty HAS LEFT THIS TRIO, and only it. Pressing a tile moves what you are LOOKING at, which
    is a thing you may do anywhere; taking one of its actions is what standing gates, and these
    two still refuse it. The two halves used to be one press, which is why the pictures of a duty
    you had nobody on could not be seen at all. See
    test_a_duty_you_cannot_take_can_still_be_looked_at.

    Falsify: move any guard below its sfx call, or give select() the others' test.
    """
    # THE CARD REFUSES AND THE MARK LOOKS, AND THE TWO ARE NOT INCONSISTENT. An `.art` card shows
    # an action of the duty you are ALREADY looking at, so a press it cannot honour has nowhere
    # to go and refusing is the whole of the right answer -- silently, costing nothing. A MARK
    # sits on a different tile, so a press it cannot honour has somewhere perfectly sensible to
    # go: that tile, in charcoal. Which is what pressing its background already did.
    body = _code(_function(tmpl, "select"))
    m = re.search(r"if \(!takeable\(S\.duty\)\) return;", body)
    assert m, "the card no longer refuses an action it cannot honour:\n%s" % body
    sound = body.find("sfx(")
    assert sound < 0 or m.start() < sound, (
        "the card refuses after it has already sounded like a choice:\n%s" % body)

    # AND THE REFUSAL IS SILENT NOW, WHICH IS A SMALLER CLAIM THAN IT WAS. It used to return
    # explain(), which took the hover state and put the duty's two action labels and the reason
    # on the status line -- the only answer a touch screen got, since a finger has no hover. The
    # line carries the phase's instruction and nothing else, so there is no sentence left to give
    # and nothing after the `return`: the refusal is the whole of the branch.
    assert "explain" not in body, (
        "the card refuses by describing itself, and the line does not describe:\n%s" % body)
    assert "function explain" not in _code(tmpl), (
        "explain() is back, so a refused press writes over the phase's instruction")

    # AND A MARK CHOOSES NOTHING, AND THE SOUND IS THE TILE'S OWN. Pressing a mark on a tile you
    # may not act on is not a refusal any more -- it brings that tile into view, exactly as its
    # background does, with the same cue the background plays. What it must never do is SELECT:
    # S.slot is left null, which is the line that says "looking, not choosing".
    # test_a_mark_is_part_of_the_tile_it_sits_on drives that end to end.
    for name in ("pickAction", "titheAtTile"):
        src = _code(_function(tmpl, name))
        assert "pickDuty(duty)" in src, (
            "%s refuses with an answer of its own again, so a mark and the background it sits on "
            "can disagree about the same tile:\n%s" % (name, src))
    look = _code(_function(tmpl, "pickDuty"))
    assert "takeable(slug) ? onlySlot(slug) : null" in look, (
        "looking at a tile you may not act on would select something on it:\n%s" % look)


def test_a_duty_you_cannot_take_can_still_be_looked_at(tmpl, geo):
    """RUN, NOT READ: every duty, from every seat, pressed.

    THE PRESS AND THE TAKING WERE ONE THING AND ARE TWO. pickDuty refused a tile with none of this
    seat's Acolytes on it, and the two cards show S.duty and nothing else moves them -- so the
    pictures of a duty you were not standing on could not be seen for the whole turn. With a real
    position on the board that is five or six duties out of eight, which is most of the board most
    of the time. The board's own opening deal hides it completely: it puts this seat on all eight.

    WHAT IT MUST NOT DO IS LET YOU TAKE ONE. A duty with a single action chooses that action for
    you -- Taxation and Allocation, today -- and doing that for a duty you cannot act on would put
    the commit mark up for a choice the board then refuses. So the slot is auto-chosen only where
    you may act, and this asks that of every duty rather than of the two that have one action now.

    Falsify: refuse the press again; auto-choose the slot regardless; leave the tithe behind.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    g = geo.as_dict()
    duties = [d["slug"] for d in g["duties"]]
    seats = [p["id"] for p in g["players"]]
    got = _node("\n".join([
        "var GEO = %s;" % json.dumps({"duties": g["duties"], "players": g["players"],
                                      "livePhase": g["livePhase"], "sowPhase": g["sowPhase"]}),
        "var DUTIES = %s;" % json.dumps({d: {"actions": 1 if i % 3 == 0 else 2}
                                         for i, d in enumerate(duties)}),
        'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
        'var S = {phase: GEO.livePhase, seat: null, duty: null, slot: null, tithe: "stone",'
        ' occupancy: {}, editing: false};',
        "var sounded = 0, explained = 0, drawn = 0;",
        "function sfxWake(){}",
        "function sfx(){ sounded++; }",
        "function render(){ drawn++; }",
        # EXPLAIN IS GONE FROM THE PAGE and the stub stays anyway, which is the point: nothing
        # sliced in here defines it, so a refusal that starts describing itself again lands on
        # this counter instead of throwing somewhere less legible.
        "function explain(){ explained++; }",
        "function sowClick(){ throw new Error('a walk took the click'); }",
        "function dutyOf(slug){ return DUTIES[slug]; }",
        "function standsOn(seat, slug){ return (S.occupancy[slug] || []).indexOf(seat) >= 0; }",
        _function(tmpl, "actionPhase"),
        _function(tmpl, "eligible"),
        _function(tmpl, "takeable"),
        _function(tmpl, "onlySlot"),
        # THE CLICK ASKS WHETHER THE WALK IS ASKING ANYTHING HERE, so the harness needs the
        # predicate and a node to ask it about. With no walk running it answers "only in the
        # sow phase", which is what keeps sowClick out of this test's way.
        "function sowNode(){ return {decision: null, lit: [], next: {}}; }",
        _function(tmpl, "askedIn"),
        _function(tmpl, "sowAsksHere"),
        _function(tmpl, "pickDuty"),
        """
        function every(){
          var out = [];
          GEO.duties.forEach(function(d){
            GEO.players.forEach(function(p){
              // this seat stands on the FIRST duty only, so every other one is out of reach
              S.occupancy = {}; S.occupancy[GEO.duties[0].slug] = [p.id];
              S.seat = p.id; S.duty = null; S.slot = "actionB"; S.tithe = "stone";
              sounded = 0; explained = 0; drawn = 0;
              pickDuty(d.slug);
              out.push({duty: d.slug, seat: p.id, eligible: takeable(d.slug),
                        actions: DUTIES[d.slug].actions,
                        looked: S.duty === d.slug, slot: S.slot, tithe: S.tithe,
                        sounded: sounded, explained: explained, drawn: drawn});
            });
          });
          return out;
        }
        """]), "every()")

    assert len(got) == len(duties) * len(seats), "not every duty was pressed from every seat"
    for r in got:
        where = "%s from %s" % (r["duty"], r["seat"])
        assert r["looked"], (
            "%s: the press did not move what the cards are showing, so its pictures cannot be "
            "seen at all" % where)
        assert r["drawn"] == 1 and r["explained"] == 0, (
            "%s: the press refused instead of looking (%s)" % (where, r))
        assert r["sounded"] == 1, "%s: a press that changed the board made no sound" % where
        assert r["tithe"] is None, "%s: the old tithe survived the press" % where
        want = "actionA" if (r["eligible"] and r["actions"] == 1) else None
        assert r["slot"] == want, (
            "%s: a duty with %d action(s) that you may%s act on came out with slot %r, wanted %r "
            "-- a slot chosen where you may not act puts the commit mark up for a choice the "
            "board refuses" % (where, r["actions"], "" if r["eligible"] else " not",
                               r["slot"], want))


def test_the_card_holds_three_pictures_and_shows_one_of_them(tmpl):
    """CHARCOAL, COLD SLATE, COLOUR -- out of reach, reachable, chosen.

    ONE STACK, BOTTOM TO TOP IN THE ORDER THE STATES RUN. The charcoal picture is the floor; the
    Cold Slate one lies over it and is lifted away where the duty is out of reach; the colour one
    crossfades over both. All three are the same drawing graded per-pixel from luminance, which is
    what lets them sit exactly over one another -- see the attribution guards, which re-run both
    scripts over every pair.

    LOCKED IS A FACT ABOUT THE DUTY, NOT THE SLOT. Both cards of a duty you cannot act on are out
    of reach together, so the class is lifted off S.duty rather than off the action.

    AND IT IS STANDING, NOT ELIGIBILITY, WHICH IS A DISTINCTION THIS GOT WRONG ONCE.
    eligible() opens with "outside Action Selection every duty is open", which is right for what
    it is for -- refusals and the films, in phases where nobody is choosing an action. Asked by
    the card it made the charcoal layer invisible in two phases of three: the Dormitory recording
    opens in Beginning of Turn, and there a duty with none of your Acolytes on it came up Cold Slate and
    warmed under the pointer. The card agrees with the MIST instead, which marks standing in every
    phase from the same walk of the same occupancy. In Action Selection the two have the same
    answer, which is why this changed nothing there and why the board had to be looked at in
    another phase to see it at all.

    AND NOTHING WARMS ON A LOCKED CARD. `.art:hover` takes the colour layer most of the way
    towards chosen, and select() refuses the click that would finish it: left in, the card would
    make a promise the board does not keep.

    Falsify: key the lock off the slot or off eligible(); let hover warm a locked card; stack the
    charcoal above the cold one, which would make every reachable card grey.
    """
    body = _code(tmpl)
    assert 'a.art.replace("art:", "ineligible:")' in body, (
        "the third picture is not found the way the second one is, by its key's prefix")
    rend = _code(_function(tmpl, "render"))
    assert 'classList.toggle("locked", !takeable(S.duty)' in rend, (
        "the lock is not lifted off the one rule, so the cards can say one thing while the "
        "press does another: %s" % rend)
    assert "eligible(" not in rend.split('classList.toggle("locked"')[1][:120], (
        "the lock is back on eligible() alone, which answers true in every phase but one -- so "
        "the charcoal layer would be invisible wherever the board is not asking for an action")

    # AND THE REASON, RUN RATHER THAN ASSERTED: the two questions come apart in exactly the
    # phases where the bug was visible. A guard that only pinned the spelling would pass again
    # the day somebody "tidied" it back.
    if shutil.which("node") is not None:
        g = _load("geometry").as_dict()
        apart = _node("\n".join([
            "var GEO = %s;" % json.dumps({"livePhase": g["livePhase"], "sowPhase": g["sowPhase"]}),
            'var S = {seat: "p1", phase: null, occupancy: {taxation: ["p1"]}};',
            _function(tmpl, "standsOn"),
            _function(tmpl, "actionPhase"),
            _function(tmpl, "eligible"),
            """
            function across(){
              return [GEO.sowPhase, GEO.sowPhase, GEO.livePhase].map(function(ph){
                S.phase = ph;
                return {phase: ph, stands: standsOn(S.seat, "clerical"),
                        eligible: eligible("clerical")};
              });
            }
            """]), "across()")
        assert [r["stands"] for r in apart] == [False, False, False], (
            "standing is not the same answer in every phase, so the card would say different "
            "things about one board: %s" % apart)
        # THE CLAIM HAS BEEN RE-READ, and the tripwire did its job: it fired the day
        # eligible() stopped opening every duty outside Action Selection. The card's lock asks
        # takeable(), which is standing AND eligibility -- and both halves now say no outside
        # Action Selection, where they used to disagree. So the charcoal layer shows in every
        # phase but the one that asks for an action, which is what this guard is about: three
        # pictures, one showing, and never a card promising a press that would be refused.
        assert [r["eligible"] for r in apart] == [False, False, False], (
            "eligible() opens a duty this seat is not standing on, in some phase: %s" % apart)
    assert "&& !!grey" in rend, (
        "a card with no charcoal twin is locked anyway, so it would show nothing at all")
    # THE ORDER IN THE DOM IS THE ORDER IN THE STACK: no z-index anywhere near these.
    assert body.index('className = "grey"') < body.index('className = "cold"') < \
        body.index('className = "hot"'), (
        "the three layers are not appended floor-first, so the wrong one is on top")
    sheet = _rule_free(tmpl)
    assert ".art.locked img.cold{opacity:0}" in sheet, (
        "a locked card still shows its Cold Slate layer, so the charcoal one never appears")
    assert ".art.locked img.hot,.art.locked:hover img.hot{opacity:0}" in sheet, (
        "a locked card warms under the pointer, which promises a click select() refuses")
    # AND THE FRAME ROUND IT SAYS NOTHING EITHER. The picture was held at charcoal and the
    # OUTLINE was not: a locked card still lit under the pointer, and -- until the press itself
    # was gated -- went gold when pressed. Both states in one rule because `.art:hover` and
    # `.art.sel` are two classes each and so is this, so it wins only by coming after them.
    quiet = ".art.locked,.art.locked:hover{outline-color:var(--edge);cursor:default}"
    assert quiet in sheet, (
        "a card you cannot take still answers the pointer with its frame")
    assert sheet.index(quiet) > sheet.index(".art.sel{") and \
        sheet.index(quiet) > sheet.index(".art:hover{"), (
        "the quiet rule is declared before the two it has to beat, which have the same weight")

    # AND THE FALLBACK SURVIVES. A card with no cold twin is still drawn in colour outright.
    assert ".art.nocold img.hot{opacity:1" in sheet, (
        "the no-cold-twin fallback has gone, so an ungraded action would fade to nothing")


def test_the_status_line_says_what_to_do_and_the_pointer_cannot_move_it(tmpl):
    """ONE LINE, ONE JOB. Crossing the whole board with the pointer does not change a word of it.

    IT USED TO BE TWO JOBS IN ONE PLACE. The line was the phase's instruction while nothing was
    under the pointer and a DESCRIPTION of whatever was while something was: a duty's two action
    labels with "no Acolytes present" after an em dash, a resource's name, a control's name, a
    refused press's own sentence. So the one sentence a player needs while they are deciding was
    the first thing to go the moment they moved the mouse to read a tile, and it came back only
    once the pointer left the board.

    SO THE DESCRIPTIONS ARE GONE AND THE INSTRUCTION STAYS. What a duty action does is going onto
    the duty action images, beside the thing it describes rather than a board's width above it.

    AND THE TILE STILL LIGHTS, which is asserted here too -- otherwise "the line does not move"
    would be satisfied by a hover that had stopped doing anything at all. Hovering lost its
    voice, not its effect.

    DRIVEN, NOT READ. Every hover route is called in turn, in a phase with no walk and in a phase
    with one, and the line is read after each; a new branch in setStatus fails this even if it is
    spelled in a way no source assertion thought to look for.

    Falsify: put any hover branch back in setStatus; make a refusal speak; stop lighting the
    face; let hover() write the line.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()
    got = _node("\n".join([
        "var GEO = %s;" % json.dumps(geo),
        "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
        "var TITHE_SLOT = %s;" % _decl(tmpl, "TITHE_SLOT"),
        "var COMMIT = %s;" % _decl(tmpl, "COMMIT"),
        "var SOW_ASKS = %s;" % _decl(tmpl, "SOW_ASKS"),
        "var SOW = {root: 0, seat: 0, nodes: {0: {decision: \"origin\", lit: [0], next: {}}}};",
        'var S = {phase: GEO.livePhase, seat: null, slot: null, tithe: null, duty: null,'
        ' offers: {}, hand: []};',
        'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
        # THE PAGE'S OWN DECLARATION, sliced rather than typed: hover() READS it before anything
        # writes it, and reading a global that was never declared throws rather than answering
        # undefined. Asked of the template so that a rename reaches this harness too.
        "var hoveredDuty = %s;" % _decl(tmpl, "hoveredDuty"),
        "var BOX = {textContent: \"\"};",
        "var LIT = [], FETCHED = [];",
        "var document = {getElementById: function(){ return BOX; }};",
        "function titheName(k){ return k; }",
        "function lightFace(x){ LIT.push(x === undefined ? null : x); }",
        "function bedPrefetch(k){ FETCHED.push(k); }",
        "function dutyOf(){ return {actions: 2}; }",
        _function(tmpl, "sowSlug"), _function(tmpl, "sowPos"), _function(tmpl, "sowNode"),
        _function(tmpl, "placeName"), _function(tmpl, "refusable"),
        _function(tmpl, "askedIn"), _function(tmpl, "committable"),
        _function(tmpl, "endTurnAsk"), _function(tmpl, "endTurnWhyNot"),
        _function(tmpl, "phaseAsks"), _function(tmpl, "declinableSkip"),
        "function buildingById(){ return null; }",
        _function(tmpl, "sowLine"), _function(tmpl, "phaseLine"),
        _function(tmpl, "setStatus"), _function(tmpl, "hoverMark"),
        _function(tmpl, "hoverTithe"), _function(tmpl, "hover"),
        """
        // EVERY WAY THERE IS OF POINTING AT SOMETHING, one after the other, reading the line
        // after each one. setStatus() is asked again between them because on the page it is
        // called from render() as well, and a branch that only fires on the second ask would
        // slip past a single sweep.
        function sweep(){
          var out = [], slug = GEO.duties[0].slug;
          function note(what){ out.push({what: what, line: BOX.textContent}); }
          setStatus(); note("nothing under the pointer");
          hover(slug, "actionA"); setStatus(); note("a duty");
          hover(slug, null); setStatus(); note("a whole tile");
          hoverTithe("wheat", slug); setStatus(); note("a tithe resource");
          hoverMark(COMMIT); setStatus(); note("a control");
          hover(null, null); setStatus(); note("the pointer leaves");
          return out;
        }
        function bothWays(){
          var out = {};
          out.quiet = sweep();                       // the live phase, no walk running
          S.phase = GEO.sowPhase;
          WALK.at = SOW.root;
          out.walking = sweep();                     // a walk, asking in this phase
          return {runs: out, lit: LIT, fetched: FETCHED.length};
        }
        """]), "bothWays()")

    for where, steps in got["runs"].items():
        said = set(s["line"] for s in steps)
        assert len(said) == 1, (
            "with a walk %s the line changes as the pointer moves: %s"
            % (where, [(s["what"], s["line"]) for s in steps]))
        assert steps[0]["line"], "the line is empty with nothing under the pointer (%s)" % where
    # AND THE TWO STATES DO NOT SAY THE SAME THING, or the sweep above would pass on a line that
    # never changes at all -- including one wired to a constant.
    assert got["runs"]["quiet"][0]["line"] != got["runs"]["walking"][0]["line"], (
        "the line says %r whether a walk is asking or not, so it is not reading the state"
        % got["runs"]["quiet"][0]["line"])

    # AND THE POINTER STILL LIGHTS WHAT IT IS OVER: the duty for a tile and for a resource drawn
    # on one, nothing for a control and nothing once the pointer has left.
    slug = geo["duties"][0]["slug"]
    want = [slug, slug, slug, None, None] * 2
    assert got["lit"] == want, (
        "the pointer no longer lights what it is over, so the hover has gone silent AND dark: "
        "%s, wanted %s" % (got["lit"], want))
    assert got["fetched"], "the bed prefetch no longer fires, so the change test was lost"

    # AND THE LINE'S ONE ROUTE IS THE PHASE'S OWN, in source as well as in the driving: six
    # functions existed only to describe what the pointer was over, and they are gone rather
    # than left unreachable.
    says = _code(_function(tmpl, "setStatus"))
    assert "phaseLine()" in says, "the line is no longer the phase's:\n%s" % says
    for dead in ("hovered", "hoveredDuty", "lineFor", "titheLine", "controlLine"):
        assert dead not in says, (
            "the status line reads %s again, so the pointer can move it:\n%s" % (dead, says))
    for dead in ("function lineFor", "function titheLine", "function reasonFor",
                 "function say(", "function explain(", "function explainWhy"):
        assert dead not in _code(tmpl), (
            "%s is still here with nothing to call it" % dead)


def test_the_refusal_wording_is_published_by_geometry(tmpl, geo):
    """THE STATUS LINE'S OWN SENTENCES LIVE WITH THE PHASES, and reach the page as data.

    duty_text.json holds what the game's things are CALLED and is read by both boards and the
    icon lab; these are the board's chrome, which no card carries. PHASES has held exactly that
    kind of string in geometry since there were phases, so one clause does not start a second
    home -- but it does have to be EXPORTED, or the page falls back to an empty string and the
    refusal is silent.

    Falsify: drop `lines` from as_dict(), or empty a clause.
    """
    lines = geo.as_dict().get("lines")
    assert lines, "geometry publishes no status lines, so the page cannot say why"
    # EVERY LINE IN THE TABLE, not a list of the ones that existed when this was written. A new
    # sentence added to LINES and left out of here is a sentence nothing checks, which is the
    # same shape of hole as a walk that names its file types.
    assert set(lines) >= {"endTurnNobody", "sowOpen", "endTurn"}, sorted(lines)
    for key, text in sorted(lines.items()):
        assert text, "`%s` is missing or empty: %s" % (key, lines)
        assert text == text.strip(), "`%s` is padded: %r" % (key, text)
    assert lines == geo.LINES, "the export is not the table"

    # AND NOTHING IS PUBLISHED THAT NOTHING READS, which is the trap three of these fell into.
    # `noAcolytes` and `titheResource` were read only by the hover and went with it;
    # `noTithe` had already lost its last reader a release earlier, when the Take Tithe box
    # stopped refusing an empty pool, and sat here looking exactly like wording in use. A
    # sentence nothing reads is worse than a missing one: it reads as a decision somebody made.
    page = _code(_rule_free(tmpl))
    for key in sorted(lines):
        assert "GEO.lines.%s" % key in page, (
            "geometry publishes `%s` (%r) and the page never reads it" % (key, lines[key]))
    for gone in ("noAcolytes", "noTithe", "titheResource"):
        assert gone not in lines, (
            "`%s` is back in the table; the status line does not describe what the pointer is "
            "over, so nothing would read it" % gone)

    # AND THE PHASE NAMES THE CONDITION. The line a player reads while deciding has to say what
    # makes a duty choosable, or seven unpressable tiles have nothing explaining them.
    action = [p for p in geo.as_dict()["phases"] if p["key"] == geo.LIVE_PHASE]
    assert len(action) == 1, geo.as_dict()["phases"]
    assert "Acolytes" in action[0]["line"], (
        "the live phase's line does not say what makes a duty choosable: %r" % action[0]["line"])


def test_the_city_is_lit_in_sowing_and_in_no_other_phase(gen, tmpl):
    """THE TWO FILMS ARE NOT ASKING THE SAME QUESTION OF THE SAME PLACES.

    It looked at first as though one set wore two clips. It does not. Action Selection marks the
    tiles whose ACTIONS you may take, and the City has none -- it is not a duty, takes no pointer
    and carries no icons. Sowing marks where your people ARE, and the City is the fullest place
    on the board and the one Acolytes walk out of. So the rule is "where this seat stands" in
    both, and what differs is WHERE that question is asked.

    THE CITY GETS NO ELEMENT IT COULD NOT SHOW. filmPhases hands it only the phases that name
    it, and buildFilms builds from that -- so there is no Action Selection video sitting paused
    in the middle of the board forever, which is the kind of thing that is invisible until
    somebody counts decoders.

    AND IT CANNOT RUN IN STEP WITH A DUTY. The City is not on the ring, so it has no clock angle
    and no place in the alternating walk that gives the eight their offsets. It takes the
    smallest second the ring leaves free -- derived, so changing the steps moves the City with
    them instead of silently landing it on top of a duty. It is the largest rectangle with the
    most figures in it, so a coincidence there would be the most visible one available.

    Falsify: light the City in Action Selection, build it a film it cannot wear, or give it a
    start time a duty already has.
    """
    assert gen.FILM_CITY, "no phase lights the City, so it is dark in all of them"
    assert set(gen.FILM_CITY) <= set(gen.FILM_STEMS), (
        "the City is named for a phase that has no film: %s"
        % (set(gen.FILM_CITY) - set(gen.FILM_STEMS)))
    assert "action" not in gen.FILM_CITY, (
        "the City is lit in Action Selection, where it has no action to take")

    ring = gen.open_offsets()
    city = gen.city_offset()
    assert city not in set(ring.values()), (
        "the City starts at %ds, which is already %s's" % (city, [k for k, v in ring.items()
                                                                 if v == city]))
    assert 0 <= city < gen.open_span(), "the City starts outside the loop: %s" % city
    assert city == min(set(range(gen.open_span())) - set(ring.values())), (
        "the City's start is not the first second the ring leaves free, so it is chosen rather "
        "than derived: %s" % city)

    out, _notes = gen.bundled_films()
    assert out["offsets"][gen.CITY_SLUG] == city, "the City's start is not published"
    assert out["city"] == [p for p in gen.FILM_CITY if p in gen.FILM_STEMS], out["city"]

    # AND THE PAGE ASKS, RATHER THAN KNOWING. A list of phases typed into the template would be
    # a second copy of FILM_CITY, and the two would part company the first time one was edited.
    body = _code(_function(tmpl, "filmPhases"))
    assert "FILMS.city" in body, (
        "the page decides for itself which phases light the City:\n%s" % body)
    assert "CITY_SLOT" in body, "the City is not what the exception is about:\n%s" % body


def test_a_resource_lights_its_own_tile_wherever_it_is_drawn(tmpl):
    """THE SAME QUESTION IN TWO PLACES GETS THE SAME ANSWER.

    The four resources are drawn in two kinds of place -- as the counter beside each duty's
    icons, and as the three a wildcard tile shows in its counter's stead -- and a player
    pointing at any of them is asking the same thing. So all of them carry `hoverTithe` and all
    reach one line; two routes answering separately is how a board ends up knowing a name in one
    place and not the other.

    AND WHAT THEY DO WITH IT IS LIGHT THE TILE. Pointing at a resource used to name it at the top
    of the board -- "Tithe resource: Silver coin" -- and the status line carries the phase's
    instruction now and no descriptions at all. The route stays because the lighting does and
    because the resource is still the subject: see
    test_the_status_line_says_what_to_do_and_the_pointer_cannot_move_it.

    AND A RESOURCE IS ASKED BEFORE THE DUTY IT SITS ON. A tile's resource carries both: itself
    and the duty it belongs to. Asked the other way round the duty would answer for it, which is
    true of the tile and not of the thing under the pointer. The duty travels anyway, so the
    face still lights.

    THE NAME IS STILL THE ICON LAB'S, where it is still said: the line names the resource once
    you are taking it ("Confirm to take Silver coin"), and that reads titheName for the same
    reason the hover did -- a resource renamed in the lab is renamed on the board with nobody
    remembering to.

    Falsify: drop either route, read the duty first, stop lighting the face, or name the
    resource from a capital letter put on the key.
    """
    # BOTH KINDS ARE BUILT IN ONE BLOCK NOW, so the count is what holds the second one: a
    # single `hoverTithe` in there would pass a membership test while the three picks said
    # nothing at all under the pointer.
    block = _tithe_block(tmpl)
    assert block.count("hoverTithe") >= 2, (
        "only one kind of resource names itself on hover:\n%s" % block)
    assert "pk.dataset.hoverTithe = tkeyi;" in block, (
        "the wildcard's three do not name themselves on hover:\n%s" % block)

    on = _code(_function(tmpl, "hoverTithe"))
    assert "lightFace(duty" in on, (
        "a resource no longer lights the tile it is drawn on, so the route does nothing:\n%s" % on)
    assert "setStatus" not in on, (
        "a resource writes the status line again, which is the phase's instruction:\n%s" % on)

    # AND THE NAME IS READ WHERE IT IS STILL SAID. phaseLine names the resource being taken, and
    # it asks the generator for the name rather than dressing up the key.
    named = _code(_function(tmpl, "phaseLine"))
    assert "titheName(" in named, (
        "the line names the resource from the key rather than from the lab's own label:\n%s"
        % named)

    seen = _code(_function(tmpl, "hoverDataOf"))
    assert "d.hoverTithe" in seen, (
        "the delegation cannot see a resource, so neither route ever fires:\n%s" % seen)

    body = _code(tmpl)
    i, j = body.index("if (d.hoverTithe)"), body.index("hover(d.hoverDuty || S.duty")
    assert i < j, "the duty is asked before the resource, so a label announces the tile instead"
    assert "hoverTithe(d.hoverTithe, d.hoverDuty)" in body, (
        "the duty does not travel with the resource, so the face goes dark under the pointer")


def test_a_chosen_action_does_not_survive_losing_the_right_to_it(tmpl):
    """TWO THINGS CHANGE UNDERNEATH YOU, and both can take away the action you had chosen.

    Picking another seat and moving to Action Selection are the same hole one object apart: the
    board kept the commit up over a move the new state refuses. That is exactly what
    reconcileTithe was written for, so the duty half is done the same way and the two are called
    together by one name.

    THE DUTY STAYS; ONLY THE CHOICE GOES. S.duty is what you are LOOKING at and the two cards
    above belong to it, so clearing it would empty the board's largest objects to say something
    about a small one.

    Falsify: clear S.duty as well, choose some other duty in its place, or call the pair from one
    of its two sites only.
    """
    body = _code(_function(tmpl, "reconcileDuty"))
    assert "eligible(S.duty)" in body, "the reconciliation does not ask the new state: %s" % body
    assert "S.slot = null" in body, "the chosen action is not put down: %s" % body
    assert "S.duty =" not in body, "the duty being looked at is cleared as well: %s" % body
    assert "TITHE_SLOT" in body, (
        "a tithe is reconciled as though it were an action: %s" % body)

    # THROUGH sowDraw, WHICH IS WHAT A CHANGE OF PHASE REDRAWS WITH. It used to call reconcile()
    # itself, among three other pieces; that subset was how an end-of-turn question came to be
    # lit in state and undrawn on screen, so a phase change now redraws the way the walk does.
    #
    # ASKED OF THE TRANSITIONS AND NO LONGER OF drawPhases. The phase chips used to set the phase,
    # so the row that drew them was also a place one changed and the redraw belonged there. They
    # are a readout now and the confirm is the only door, so the four things advancePhase can do
    # are every way a phase changes -- and each has to redraw, or a choice the new phase refuses
    # stays marked on screen.
    advance = _code(_function(tmpl, "advancePhase"))
    assert "sowDraw();" in advance, (
        "the sow-to-action step does not redraw:\n%s" % advance)
    for step in ("crossToAction", "commitTurn", "endTurn"):
        assert step in advance, "advancePhase no longer reaches %s:\n%s" % (step, advance)
        assert "sowDraw()" in _code(_function(tmpl, step)), (
            "%s changes the phase without redrawing, so a choice the new phase refuses stays "
            "marked on screen" % step)
    assert "reconcile()" in _code(_function(tmpl, "sowDraw")), (
        "sowDraw no longer reconciles, so changing phase leaves a choice the new phase refuses")
    # ALSO THROUGH sowDraw, for the same reason the reconcile above goes through it.
    assert "render()" in _code(_function(tmpl, "sowDraw")), (
        "sowDraw no longer renders, so a change of phase leaves the cue stale")


def test_the_open_tile_is_lit_and_nothing_is_dimmed(tmpl):
    """ADDITIVE, AND ON THE LARGEST THING A DUTY HAS.

    The open set is the MINORITY -- your figures are on one or two tiles of eight -- so dimming
    would change six or seven objects to say something about two, on a palette with no room below
    the one the board is already at, and would take the board away from the three players who are
    not taking this turn.

    ON THE RECTANGLE, WHICH IS THE SECOND PLACE THIS LIVED. It was the icon frame's 1px edge
    first: a real step in colour over about forty pixels of a 1400-wide board, which measured
    fine and could not be seen. A cue that has to be found at a glance across eight tiles needs
    AREA. That is the finding worth keeping, and it is why this guard pins the carrier.

    Falsify: move the cue back onto the frame, or dim the shut tiles instead.
    """
    film = _rule(tmpl, ".smoke")
    assert film.get("object-fit") == "cover", (
        "the clip is not scaled to fill the rectangle: %s" % film)
    assert film.get("object-position") == "bottom", (
        "the plume is not anchored to the line the Acolytes stand on, so a short tile crops the "
        "wrong end of it: %s" % film)
    assert film.get("display") == "none" and film.get("pointer-events") == "none", (
        "the clip shows on every tile, or takes clicks meant for one: %s" % film)
    assert _rule(tmpl, ".smoke.on").get("display") == "block", (
        "a chosen film is never shown")

    # NOT FOUR NAMED SELECTORS, BUT EVERY RULE THAT REACHES A RECTANGLE. Written as a list of
    # selectors this guard slept through `.dcell:not(.eligible){opacity:.6}` -- a dimming rule
    # that is obviously the thing being forbidden and is not any of the four names it was
    # looking under. A mutation found it; the fix is to ask the question of the whole stylesheet.
    body = _rule_free(tmpl)
    sheet = body.split("</style>")[0]
    # THE RULE HAS TO BE ABOUT THE RECTANGLE, NOT MERELY MENTION IT. Asked of every selector that
    # contained `dcell`, this caught `.dcell.locked .seal.filled:hover` -- a rule that holds a
    # MARK at the same rest weight every other mark on the board already has, and touches the
    # rectangle not at all. So the test is the LAST compound in each selector: that is what the
    # declarations actually land on. `.dcell:not(.eligible){opacity:.6}` still ends in the
    # rectangle and is still caught, which is the mutation this guard was rewritten for.
    def lands_on_a_rectangle(sel):
        last = sel.strip().replace(">", " ").replace("+", " ").replace("~", " ").split()[-1]
        return re.search(r"\bdcell\b|\bsmoke\b", last) is not None

    dim = sorted(sel.strip() for sel, decls in re.findall(r"([^{}]+)\{([^}]*)\}", sheet)
                 if any(lands_on_a_rectangle(part) for part in sel.split(","))
                 and re.search(r"(^|;)\s*(opacity|filter)\s*:", decls))
    assert not dim, (
        "a rectangle is dimmed by %s, so a shut tile wears a disabled look" % ", ".join(dim))
    assert ".iplate.eligible" not in body, (
        "the frame carries the cue as well, so the board says one thing in two places")
    assert "--open-wash" not in _code(body).replace("NO --open-wash", ""), (
        "the gold wash is still declared beside the film, so there are two cues")


def test_the_clip_is_lightened_and_nothing_above_it_isolates(tmpl):
    """THE CLIP HAS NO ALPHA AND NEEDS NONE, AND THE BLEND IS WHAT STANDS IN FOR ONE.

    `screen` WAS WRONG AND LOOKED RIGHT, which is why this is pinned. Screening black is a no-op
    for TRUE black; the clip is drawn on rgb(4, 6, 8), so screen left four levels standing and
    every open tile wore a cool dark rectangle. Matching the board to the clip's own ground made
    it WORSE -- screen combines, so (4,6,8) over (4,6,8) is (8,12,16), the same gap again.

    `lighten` takes the greater of the two, so a clip pixel at or below the board's ground is
    exactly the board's ground and only what is brighter shows. It works only in company with
    --film-black; the two together are the mechanism and neither half does anything alone, which
    is why the guard on that colour and this one both exist.

    AND NOTHING ABOVE IT MAY ISOLATE. Inside an isolated group the backdrop is transparent,
    `lighten` returns the source unchanged, and the clip's ground paints a solid rectangle over
    the board -- the cue becomes a hole. `.dcell` must stay a non-stacking context, which means
    no isolation and no z-index on the way down to it.

    Falsify: go back to screen, or isolate `.dcell` or `.smoke`.
    """
    film = _rule(tmpl, ".smoke")
    assert film.get("mix-blend-mode") == "lighten", (
        "the clip's ground is not hidden by the blend, so it draws a rectangle: %s" % film)
    for sel in (".dcell", ".smoke"):
        rule = _rule(tmpl, sel)
        assert "isolation" not in rule, (
            "%s isolates, so screen returns the clip unchanged and its black becomes a hole" % sel)
        assert "z-index" not in rule, (
            "%s takes a z-index, which makes it a stacking context and isolates the blend" % sel)


def test_the_board_is_the_same_black_the_clip_is_drawn_on(tmpl):
    """`screen` ONLY MAKES TRUE BLACK DISAPPEAR, AND THE CLIP'S BLACK IS NOT TRUE BLACK.

    It renders at rgb(4, 6, 8) -- measured off the page, steady to within one level across the
    loop -- so screened over a pure black board that pedestal survived untouched and every open
    tile wore a cool dark rectangle. Not the border, which is transparent in the view the board
    opens in: the clip's own ground, showing wherever the board's was darker.

    THE BOARD MOVED TO MEET THE FILM. Crushing four levels out of the clip instead would be a
    filter running on every frame of eight videos, and it would take the smoke's own darkest
    values with it; the canvas is one declaration and costs nothing.

    AND THE TWO ARE HELD TOGETHER, which is the point of this guard rather than the colour. The
    pedestal is a fact about a FILE: a clip drawn on a different black needs this declaration to
    move with it. So the number lives in the clip's own attribution record and the stylesheet is
    checked against it -- neither is the other's copy, and a new clip that forgets this fails
    here rather than looking slightly wrong to somebody eventually.

    Falsify: put the board back to #000, or change one of the two without the other.
    """
    root = _rule(tmpl, ":root")
    named = (root.get("--film-black") or "").strip().lstrip("#")
    assert len(named) == 6, "the clip's black is not a name: %r" % root.get("--film-black")
    css = tuple(int(named[i:i + 2], 16) for i in (0, 2, 4))

    board = _rule(tmpl, "#board")
    assert board.get("background") == "var(--film-black)", (
        "the canvas is not the clip's black, so a lit tile draws a rectangle: %s" % board)

    # EVERY CLIP, NOT THE CLIP. There is more than one film now and they share one canvas, so
    # they have to share one ground: a clip drawn on a different black cannot be absorbed by the
    # same --film-black and would wear a rectangle in its own phase only, which is the kind of
    # fault that gets noticed late because the board looks right in whichever phase you are in.
    rec = json.loads((BOARD / "attribution.json").read_text(encoding="utf-8"))["files"]
    clips = sorted(k for k in rec if k.startswith("effects/") and k.endswith(".mp4"))
    assert clips, "no clip is recorded, so nothing says what black the canvas is matching"
    for clip in clips:
        m = re.search(r"rgb\((\d+),\s*(\d+),\s*(\d+)\)", rec[clip]["measured"])
        assert m, "%s does not say what black it is drawn on" % clip
        assert css == tuple(int(g) for g in m.groups()), (
            "the canvas is %s and %s is recorded as being drawn on %s"
            % (css, clip, m.groups()))


def test_the_clip_is_an_element_so_bare_cannot_clear_it(tmpl):
    """THE CUE STOPPED BEING A BACKGROUND, AND TWO TRAPS WENT WITH IT.

    The gold wash this replaces had to be declared after `.dcell.bare`, because bare sets
    `background` and is the view the board opens in; and it had to carry `no-repeat`, because a
    background's origin is the padding box while its clip is the border box, so the strip above
    the padding box repeated the image and drew its strong end as a hard line along every open
    tile's top edge. A child element has neither problem, and this guard exists so that nobody
    re-introduces them by moving the cue back into `background`.

    Falsify: light an open tile with a background again.
    """
    body = _rule_free(tmpl)
    assert ".dcell.eligible{" not in body and ".dcell.yours{" not in body, (
        "a marked tile is lit by a rule on the cell itself again, which `bare` can clear")
    shown = _rule(tmpl, ".smoke.on")
    assert set(shown) == {"display"}, (
        "the shown state says more than which element to show: %s" % shown)
    assert "background" not in _code(_function(tmpl, "markStanding")), (
        "the cue is being painted from script, where the stylesheet cannot be read")


def test_the_tiles_say_it_in_light_and_there_is_no_box_to_say_it_in_words(tmpl):
    """ONE STATEMENT PER OBJECT, IN WHATEVER LANGUAGE THAT OBJECT HAS.

    The Take Tithe box wore the rectangles' own eligible wash for a round and it was taken back
    out: a box with nothing in it already wrote "no tithe available" across its own middle, so
    the light was the board saying one thing twice on one object. The rectangles keep it because
    they have nowhere to write a sentence -- a duty tile is figures and icons and no room.

    AND NOW THERE IS NO BOX AT ALL, which settles the question rather than answering it. Nothing
    is left in the row that could carry a second statement, and the sentence about an empty pool
    has nowhere to go and nothing to say: a tile that carries no counter says so by having no
    resource on its line, in the place the choice is made.

    THE REFUSAL IS NOT WHAT WENT. A press you have no claim to still answers out loud; what was
    removed is the resting cue, and then the object.

    Falsify: bring the wash, the panel or the empty-pool sentence back, or make the press silent.
    """
    # A SELECTOR, NOT A MENTION. The word survives in prose about why the border term is still
    # paid for; what must not come back is a rule that styles the object.
    assert not re.search(r"^\.panel[.:,{ ]", _code(tmpl), re.M), (
        "the Take Tithe box's panel is back in the stylesheet, so it can be lit again")
    sweep = _code(_function(tmpl, "markStanding"))
    assert '"tithe"' not in sweep and "tbox" not in sweep, (
        "the box is still given a class nothing draws, which is a write with no reader:\n%s"
        % sweep)

    code = _code(tmpl)
    assert "no tithe available" not in code, (
        "the page still writes about an empty pool, and there is no pool")
    assert 'id = "tithe"' not in code and 'getElementById("tithe")' not in code, (
        "something still builds or reaches for the Take Tithe box")

    # AND THE COUNTER IS PART OF ITS TILE, which is where the refusal went. It was a press on an
    # empty box; then it was a press on a counter at a tile you are not standing on, refused out
    # loud with explain(); now it brings that tile into view, exactly as the tile's own background
    # does -- because a dead patch over a tile worth looking at is the same hole the duty marks
    # had. Nothing is CHOSEN by it, which test_a_mark_is_part_of_the_tile_it_sits_on drives.
    take = _code(_function(tmpl, "titheAtTile"))
    assert "pickDuty(duty)" in take, (
        "a press on a counter you have no claim to does nothing again, so the resource is a hole "
        "in its tile's hitbox:\n%s" % take)
    assert "canTitheAt(duty)" in take, (
        "the counter no longer asks whether this seat may take it:\n%s" % take)

def test_the_phase_picks_the_film_and_the_occupancy_picks_the_tiles(tmpl):
    """TWO QUESTIONS, AND THEY MUST NOT BE ANSWERED BY ONE RULE.

    WHICH TILES are marked is where this seat's Acolytes stand -- the same set in Action
    Selection and in Sowing, because that set is what both films are about. WHICH FILM they wear
    is the phase.

    IT MUST NOT ASK eligible(). That is the REFUSAL rule, and it answers `true` for every duty
    outside Action Selection so that nothing is refused in a phase with no rules behind it -- so
    a sweep built on it would light all eight tiles during Sowing. The two questions shared a
    name until Sowing got a film, and this guard is what stops them sharing one again.

    A PHASE WITH NO FILM MARKS NOTHING, which is the gate: `ready` has no entry in FILMS.byPhase
    and needs no list of its own saying so.

    ONE SWEEP, TWO CALLERS. render() sets it because it is state; drawGrid() sets it because the
    sliders throw these nine elements away and build them again, and a rebuild that left it to
    the next render would drop the cue under the pointer on every slider move.

    Falsify: mark from eligible(), light a tile in the wrong phase, or set the class in only one
    of the two callers.
    """
    body = _code(_function(tmpl, "markStanding"))
    assert "standsOn(S.seat, slug)" in body, (
        "the marked places are not the ones this seat stands on:\n%s" % body)
    # AND THE CITY IS ONE OF THE PLACES WALKED. It is not a duty, so GEO.duties alone leaves it
    # out -- which is correct in Action Selection, where it has no actions to take, and wrong in
    # Sowing, where it is the fullest place on the board and the one Acolytes walk out of.
    assert "CITY_SLOT" in body, (
        "the City is not among the places the sweep walks, so it can never be marked:\n%s"
        % body)
    assert "filmPhases(slug)" in body, (
        "the sweep does not ask which films a place may wear, so the City would be handed one "
        "it cannot show:\n%s" % body)
    assert "eligible(" not in body, (
        "the sweep asks the refusal rule, which is true of every duty outside Action Selection "
        "and would light all eight during Sowing:\n%s" % body)
    # THE PHASE TEST IS ONE FUNCTION ALONG NOW, which is where it moved when the decision was
    # lifted out so a guard could drive it -- see filmOn and the guard on it. The sweep's job is
    # still to walk the places and show the answer; what it no longer holds is the answer itself.
    assert "filmOn(" in body, (
        "the sweep no longer asks whether a film should be on:\n%s" % body)
    assert re.search(r'toggle\("on",\s*on\)', body), (
        "the chosen film is not shown from that answer:\n%s" % body)
    decide = _code(_function(tmpl, "filmOn"))
    assert re.search(r"phase !== S\.phase", decide), (
        "the film is not chosen by the phase:\n%s" % decide)
    # THE BUNDLE IS READ ONE FUNCTION DOWN, which is where the question moved when the City
    # arrived: the sweep asks filmPhases, and filmPhases is what consults FILMS. Pinned where it
    # lives rather than where it used to, so this keeps meaning "no typed list of phases".
    phases = _code(_function(tmpl, "filmPhases"))
    assert "FILMS.byPhase" in phases, (
        "the phases are not taken from the bundle, so a phase with no film is not simply a "
        "phase with no film:\n%s" % phases)

    for caller in ("render", "drawGrid"):
        assert "markStanding()" in _code(_function(tmpl, caller)), (
            "%s does not set the cue, so it is stale after %s runs"
            % (caller, "a state change" if caller == "render" else "a rebuild"))


def test_every_phase_with_a_film_has_one_that_is_recorded_and_its_own(gen):
    """A FILM PER PHASE, EACH A DIFFERENT FILM, EACH THE SAME LENGTH.

    THE SAME LENGTH because they share one set of offsets and one clock: a clip of some other
    length would be in step for one cycle and adrift from then on. THE SAME GROUND because they
    share one canvas -- see the guard on --film-black. A DIFFERENT FILM because the phase is what
    the clip is there to say, and two that looked alike would leave the phase carried by nothing
    but the word in the bar.

    Falsify: point two phases at one clip, or add a phase to the map with no file behind it.
    """
    geo = _load("geometry")
    keys = {p["key"] for p in geo.as_dict()["phases"]}
    assert set(gen.FILM_STEMS) <= keys, (
        "a film is keyed by something that is not a phase: %s"
        % (set(gen.FILM_STEMS) - keys))
    assert len(set(gen.FILM_STEMS.values())) == len(gen.FILM_STEMS), (
        "two phases are pointed at one clip: %s" % gen.FILM_STEMS)

    out, _notes = gen.bundled_films()
    assert set(out["byPhase"]) == set(gen.FILM_STEMS), (
        "a phase in the map shipped no clip: %s" % sorted(
            set(gen.FILM_STEMS) - set(out["byPhase"])))
    assert len(set(out["byPhase"].values())) == len(out["byPhase"]), (
        "two phases shipped the same bytes, so the films cannot tell them apart")

    rec = json.loads((BOARD / "attribution.json").read_text(encoding="utf-8"))["files"]
    for phase, stem in gen.FILM_STEMS.items():
        clip = sorted(gen.OPEN_DIR.glob("%s_v*.mp4" % stem))[-1]
        rel = "effects/%s" % clip.name
        assert rel in rec, "%s ships the unrecorded %s" % (phase, rel)
        assert hashlib.sha256(clip.read_bytes()).hexdigest() == rec[rel]["sha256"], (
            "%s is not the file that was recorded" % rel)
        assert abs(gen._mp4_seconds(clip) - gen.open_span()) < 0.05, (
            "%s does not close the loop the stagger divides" % rel)


def test_the_stagger_is_the_sequence_that_was_asked_for(gen):
    """EIGHT START TIMES ROUND THE RING: 0, 1, 3, 4, 6, 7, 9, 10 SECONDS, CLOCKWISE FROM NORTH.

    The generator derives them by alternating +1 and +2 rather than listing them, because eight
    numbers that look arbitrary are exactly what gets copied wrong -- but a derivation can drift
    from the intent silently, which a list cannot. So the rule is in the code and the sequence it
    has to produce is here, and neither is the other's copy.

    Falsify: change the steps, their order, or where the ring starts.
    """
    geo = _load("geometry")
    off = gen.open_offsets()
    # BY FACE, BECAUSE THE SWEEP IS THE RING'S. The smoke opens at north first whatever duty was
    # dealt there; keyed by duty it rode on geometry's duty order being clock order, and a dealt
    # board would have sent the wave round in whatever order the duties happened to land in.
    assert [off[f] for f in geo.COMPASS] == [0, 1, 3, 4, 6, 7, 9, 10], (
        "the stagger is not the sequence asked for: %s" % off)
    assert off["north"] == 0, "north does not start at the beginning of the clip"
    assert len(set(off.values())) == len(geo.COMPASS), (
        "two tiles share a start time, which is the one thing the stagger exists to prevent")


def test_the_stagger_closes_the_loop_and_the_build_refuses_when_it_cannot(gen):
    """EIGHT STEPS THAT ADD UP TO THE LENGTH OF THE CLIP, which is what makes it a ring.

    The arrangement repeats exactly and no two tiles ever coincide ONLY while the steps sum to
    the loop. A clip of some other length turns the stagger into a collision, so the build reads
    the duration out of the file's own header and refuses rather than noting it -- a board that
    reports this in a line nobody reads is a board that ships it.

    AND THE DURATION IS READ, NOT ASSUMED. _mp4_seconds walks to `mvhd` and divides; this checks
    it against the clip on disk and against what attribution.json measured, which are three
    independent statements of one fact.

    Falsify: drop the length check, or let the steps sum to something else.
    """
    span = gen.open_span()
    assert span == sum(gen.OPEN_STEPS) * 4, "the ring no longer walks the steps evenly"

    rec = json.loads((BOARD / "attribution.json").read_text(encoding="utf-8"))["files"]
    for stem in sorted(set(gen.FILM_STEMS.values())):
        found = sorted(gen.OPEN_DIR.glob("%s_v*.mp4" % stem))
        assert found, "there is no %s clip in %s" % (stem, gen.OPEN_DIR)
        clip = found[-1]
        seconds = gen._mp4_seconds(clip)
        assert seconds is not None, "%s: no duration in its header, so nothing is checked" % stem
        assert abs(seconds - span) < 0.05, (
            "%s is %.3f s and the stagger closes a %d s loop" % (clip.name, seconds, span))
        entry = rec["effects/%s" % clip.name]
        assert "%.3f s" % seconds in entry["measured"], (
            "%s measures something other than what the file says: %s"
            % (clip.name, entry["measured"]))

    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    body = src.split("def bundled_films")[1].split("\ndef ")[0]
    assert "raise SystemExit" in body, (
        "a clip of the wrong length is noted rather than refused, so it ships")


def test_the_clip_ships_as_its_own_bytes_and_is_gated_on_the_record(gen):
    """TWO RULES THIS TREE ALREADY HAS, APPLIED TO THE FIRST ASSET THAT IS NOT A PICTURE.

    AN UNRECORDED ASSET IS LEFT OUT AND NAMED. Every picture on this board is gated on
    attribution.json, and a board that quietly inlined an unrecorded clip would be that rule
    broken by the newest kind of file -- which is how the interface sounds went uncredited for
    months, invisible to a walk that knew only about pictures.

    AND NOTHING IS RE-ENCODED ON THE WAY IN. The loop was authored at 48 fps; re-encoding is the
    one thing that would quietly cost that and make the wrap stop being seamless. What the page
    carries is base64 of the file, byte for byte, which this checks against the recorded sha256
    rather than against a promise in a comment.

    Falsify: drop the record check, or pass the clip through any encoder.
    """
    rec = json.loads((BOARD / "attribution.json").read_text(encoding="utf-8"))
    out, notes = gen.bundled_films()
    assert out["loop"] == gen.open_span()
    # THE RING'S OFFSETS ARE IN THE TABLE UNCHANGED, and the City is added to it rather than
    # replacing it: the page asks for a start time by slug and does not care which kind of
    # place it is holding.
    for slug, when in gen.open_offsets().items():
        assert out["offsets"][slug] == when, "%s moved in the published table" % slug

    for phase, stem in sorted(gen.FILM_STEMS.items()):
        clip = sorted(gen.OPEN_DIR.glob("%s_v*.mp4" % stem))[-1]
        rel = "effects/%s" % clip.name
        assert rel in rec["files"], "%s is shipped with no attribution entry" % rel
        assert hashlib.sha256(clip.read_bytes()).hexdigest() == rec["files"][rel]["sha256"], (
            "%s is not the file that was recorded" % rel)
        uri = out["byPhase"][phase]
        assert uri.startswith("data:video/mp4;base64,"), uri[:40]
        assert base64.b64decode(uri.split(",", 1)[1]) == clip.read_bytes(), (
            "%s carries something other than the clip's own bytes, so the 48 fps is a claim"
            % phase)

    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    body = src.split("def bundled_films")[1].split("\ndef ")[0]
    assert "no attribution entry, left out" in body, (
        "an unrecorded clip is no longer refused, so it can ship uncredited")

    # AND effects/ IS WALKED AT ALL. A folder missing from assetDirs is a folder the verifier
    # never opens, which is the other half of how the sounds stayed invisible.
    assert "effects" in rec["assetDirs"], "effects/ is not a directory the asset walk opens"


def test_the_clip_is_built_for_every_tile_and_played_by_the_state(tmpl):
    """EIGHT ELEMENTS, BUILT ONCE; PLAYED, PAUSED AND SOUGHT FROM THE STATE.

    HIDDEN IS NOT PAUSED. `display:none` stops a video being drawn and does not stop it being
    decoded, so seven invisible films would run for the whole of a turn on a board where one or
    two tiles are open.

    SOUGHT ONLY ON THE WAY IN. render() runs on every click, hover cue and slider nudge, and
    setting currentTime on a playing video is a seek -- done every render it would hold the clip
    on one frame forever.

    MUTED AS AN ATTRIBUTE AS WELL AS A PROPERTY, because that is what a browser reads when it
    decides whether a video may autoplay without a gesture. Set only as a property, the play()
    is refused on a page nobody has clicked yet, which is every page on first paint.

    Falsify: build the elements on demand, leave a shut tile playing, seek on every render, or
    drop the muted attribute.
    """
    build = _code(_function(tmpl, "buildFilms"))
    assert 'el("video", "smoke"' in build, "the films are not built as elements"
    assert 'sm.setAttribute("muted"' in build and "sm.muted = true" in build, (
        "muted is not set both ways, so autoplay is refused before the first gesture")
    for want in ("sm.loop = true", "playsinline", 'sm.id = "smoke-" + phase'):
        assert want in build, "the films are missing %s" % want
    assert "filmPhases(slug)" in build, (
        "the elements are not built from the phases that place may actually wear, so the City "
        "carries a film it can never show")

    # ONE BUILDER FOR THE RING AND THE CITY. Written at both ends they would be two answers the
    # first time one was edited, and the City's copy is the one nobody would remember to edit.
    grid = _code(_function(tmpl, "drawGrid"))
    assert grid.count("buildFilms(cell,") == 2, (
        "the ring and the City do not both go through one builder:\n%s" % grid[-900:])
    assert 'el("video"' not in grid, (
        "drawGrid builds a video of its own again, beside the builder")

    mark = _code(_function(tmpl, "markStanding"))
    assert re.search(r"if \(!on\)\{ if \(!sm\.paused\) sm\.pause\(\); return; \}", mark), (
        "a film that is not showing is hidden without being paused:\n%s" % mark)
    assert re.search(r"if \(!sm\.paused\) return;\s*\n\s*try \{ sm\.currentTime", mark), (
        "a clip is sought on every render, which holds it on one frame:\n%s" % mark)
    assert "filmAt(slug)" in mark, "a clip does not join at its own place in the loop"


def test_a_tile_that_opens_later_joins_the_others_in_step(tmpl):
    """THE STAGGER IS A RELATIONSHIP, AND IT HAS TO SURVIVE THE SEAT PICKER.

    The open set changes several times a turn -- a different seat, a different phase -- so a tile
    starting its own clock when it happens to light up is the normal case, not an edge one. Eight
    clips each begun at a different wall-clock moment are eight unrelated films; what makes this
    one arrangement is that every tile's position is read off ONE clock that started with the
    page.

    Falsify: seek to the bare offset, or restart the clock when a tile opens.
    """
    body = _code(_function(tmpl, "filmAt"))
    assert "FILM_T0" in body, "the position is not measured from the page's own clock"
    assert re.search(r"%\s*span", body), (
        "the position is not wrapped into the loop, so it runs past the end of the clip")
    assert "FILMS.offsets" in body, "the position ignores the duty's own start time"
    assert "Date.now" in _decl(tmpl, "FILM_T0"), (
        "the clock is not started when the page is: %s" % _decl(tmpl, "FILM_T0"))
    assert "FILM_T0 =" not in _code(_function(tmpl, "markStanding")), (
        "the clock is restarted where tiles are marked, so the eight drift apart")
    # AND ONE CLOCK FOR BOTH FILMS. Changing phase swaps which clip a tile shows; a second clock
    # would restart the ring at that moment, which is the one thing the stagger is for.
    assert _code(tmpl).count("FILM_T0 =") == 1, (
        "there is more than one clock, so the films cannot stay in step with each other")


def test_a_token_named_twice_fails_the_build(gen):
    """A TOKEN IN PROSE IS STILL A TOKEN.

    The build already refuses a token left IN the page. This is the same hole from the other
    side, and it is not hypothetical: a comment in the stylesheet mentioned the open bundle's
    token by name while explaining what had replaced the gradient, and the fill duly wrote 130 KB
    of base64 video into a CSS comment. The page still worked. It cost a quarter of a megabyte
    and showed up as nothing but a bigger number in the build line, which is exactly the kind of
    fault that survives for months.

    Falsify: drop the count check from build().
    """
    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    # ANCHORED ON THE WHOLE NAME. `def build` is a prefix of `def buildings_of`, and the day
    # that function was written this guard quietly started reading it instead -- the same
    # shape of fault as a CSS selector that is only the tail of a longer one.
    body = src.split("def build(")[1].split("\ndef ")[0]
    assert re.search(r"page\.count\(t\) > 1", body), (
        "the build no longer notices a token written twice")
    assert "raise SystemExit" in body.split("page.count(t) > 1")[1][:400], (
        "a token written twice is noted rather than refused")

    # AND THE TEMPLATE IS CLEAN TODAY, which is the thing the check is for.
    page = (TOOL / "action_board_v2.html.tmpl").read_text(encoding="utf-8")
    twice = sorted(set(t for t in re.findall(r"__[A-Z_]+__", page) if page.count(t) > 1))
    assert not twice, "the template names %s more than once" % ", ".join(twice)


def _rule_free(text: str) -> str:
    """The template with its CSS comments stripped as well as its JS ones.

    A guard asking whether a string is TYPED into the page reads the prose too, and this file's
    prose quotes the strings it is about -- which is how an earlier guard found "Show Map" in an
    explanation of where "Show Map" comes from and passed on a page that had lost it.
    """
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def test_a_tiles_resource_is_a_choice_where_you_stand_and_nowhere_else(tmpl):
    """IT WAS A LABEL FOR A ROUND, AND THE RULES TOOK THAT BACK.

    The guard this replaces said "you do not get Build Roads' stone by clicking Build Roads'
    stone", on the reasoning that a tithe came out of a pool and the tile merely advertised what
    it offered. The engine disagrees: a tithe is declared at a position, so at a tile you may act
    on, its counter is the third thing you may choose there beside the two actions.

    WHERE YOU STAND AND NOWHERE ELSE, which is what answers the original objection. The old
    worry was that a click would offer something you may have no claim to -- and `takeable` is
    the claim, drawn from the same standing the mist is drawn from, so a resource on a tile you
    are not on takes no pointer and no cursor.

    IT IS LIT LIKE A MARK, NOT FRAMED LIKE ONE. render()'s loop over `#board .seal, #board
    .tmark` sets `on` by duty AND slot, so the resource and the action marks are chosen by one
    rule; the frame around the resource is left alone, because its fill already says where the
    Merchant is.

    Falsify: wire the click without the standing test, drop `dataset.slot`, or take the hover
    brightening off a takeable resource.
    """
    block = _tithe_block(tmpl)
    assert 'tm.dataset.slot = TITHE_SLOT' in block, (
        "the resource answers for no slot, so render() can never light it:\n%s" % block)
    assert 'tm.addEventListener("click", titheAtTile)' in block, (
        "the resource takes no click:\n%s" % block)
    assert "canTitheAt(d.slug)" in block, (
        "the resource is drawn pressable without asking whether this seat may:\n%s" % block)
    for bad in ('"seal"', "wireDrop", "pickFile"):
        assert bad not in block, (
            "the tile's resource carries %s, so the art machinery will find it:\n%s"
            % (bad, block))

    rule = _rule(tmpl, ".tmark")
    assert rule.get("pointer-events") == "auto", (
        "the tile's resource takes no pointer events, so it cannot answer a click")
    assert _rule(tmpl, ".tmark.filled.takeable").get("cursor") == "pointer", (
        "a takeable resource does not say so with the cursor")
    lit = _rule(tmpl, ".tmark.filled.takeable:hover, .tmark.filled.on")
    assert lit.get("filter"), "a takeable resource neither brightens under the pointer nor when chosen"
    body = _code(tmpl)
    assert ".tmark.filled.feeds" not in body, (
        "the pool's feeds wash is still here, and there is no pool to make legible")


def test_the_seat_is_demo_state_and_says_so(tmpl):
    """THE FIRST PRIVATE THING ON THIS BOARD, and it has no engine behind it.

    Everything else v2 draws is public -- where every seat stands, what each duty offers, which
    action is being looked at. The pool belongs to ONE player, and v2 has no turn order, so the
    seat is picked in the bar. That is a placeholder and has to be labelled as one, the way
    V2_SEATS already is, or it becomes a fact nobody remembers inventing.

    Falsify: hard-code a seat, or read it from somewhere that is not the picker.
    """
    assert re.search(r'^var V2_SEAT = "p\d";$', tmpl, re.M), (
        "the template no longer opens on a named demo seat")
    i = tmpl.index("var V2_SEAT")
    preamble = tmpl[max(0, i - 1200):i]
    assert "DEMO STATE" in preamble.upper(), (
        "the demo seat is not flagged as demo state, so it reads as a decision")
    assert re.search(r'<select id=rSeat', tmpl), "there is no seat picker in the bar"
    wire = _code(_function(tmpl, "wireGrid"))
    assert "S.seat = seat.value" in wire, "the picker does not set the seat"
    # AND THE POOL READS IT RATHER THAN A PLAYER INDEX.
    assert "canTitheAt(" in _code(tmpl), "nothing asks what the chosen seat may tithe at"


def test_the_top_line_answers_for_the_tithe_once_it_is_being_taken(tmpl):
    """THE PHASE LINE IS WRITTEN FOR THE COMMON CASE, and the tithe stops being it.

    "Select a Duty Action or take Tithe" is the right line while you are deciding WHICH of those
    to do. The moment you have decided on the tithe it is describing a choice already made and
    saying nothing about the one still open -- which resource.

    TWO STATES, NOT THREE. A line for the empty pool was written and driving the page found it
    unreachable: takeTithe refuses an empty pool, a box with nothing in it has no slots to click,
    and reconcileTithe puts the whole choice down when a change of seat empties it. So the slot
    cannot be the tithe with nothing to take, and a seat with no tithe keeps the phase line
    because it has chosen nothing. This file has carried three conditions that could not fail.

    Falsify: drop the tithe branch, or put the unreachable third state back.
    """
    body = _code(_function(tmpl, "phaseLine"))
    assert "S.slot === TITHE_SLOT" in body, (
        "the top line no longer answers for the tithe:\n%s" % body)
    assert "S.tithe" in body and "titheName(" in body, (
        "the chosen line does not name the resource, so it and the lit mark can disagree:\n%s"
        % body)
    assert "tithePool(" not in body, (
        "the top line asks the pool a question it cannot answer -- the slot cannot be the tithe "
        "with an empty pool:\n%s" % body)
    assert "GEO.phases" in body, "the phase line has stopped being the fallback"


def test_hovering_a_control_clears_the_wheel_and_says_nothing(tmpl):
    """A CONTROL TAKES THE POINTER OFF THE WHEEL, and that is all it does now.

    IT USED TO SPEAK. Show Map, Hire a building and Confirm put their names on the status line
    when the pointer crossed them, because the line described whatever was under the pointer.
    The line is the phase's instruction now and carries no descriptions, so the three marks say
    nothing up there -- see
    test_the_status_line_says_what_to_do_and_the_pointer_cannot_move_it.

    A CONTROL IS NOT A DUTY AND HAS NO SLOT, so it still cannot go through the duty route:
    passing it `S.duty` would light whichever duty happened to be selected, which is the board
    answering about the wrong object. The mark keeps its own route and its own name.

    AND IT CLEARS THE WHEEL, which is the part that is visible. The pointer has left the tiles; a
    tile still lit under a pointer that is somewhere else is two objects claiming it at once.

    AND THE COMMIT'S OWN SENTENCE IS NOT DISPLAYED ANYWHERE TODAY. controlLine resolves it per
    phase -- "Confirm -- begin the Sowing", and the three others -- and the status line was its
    only reader. The phase table still publishes them and
    test_a_turn_is_four_phases_and_the_confirm_crosses_every_boundary still drives them, so the
    wording is held; where it is SHOWN is a separate decision and is reported rather than
    guessed at here.

    Falsify: route a control through hover(), drop the lightFace(null), let a mark write the
    line, or read the name from anywhere but the shared wording.
    """
    draw = _code(_function(tmpl, "drawMarks"))
    assert "e.dataset.hoverMark = name;" in draw, (
        "a control no longer carries its own name for the hover:\n%s" % draw)
    assert "CONTROLS[name]" in draw, (
        "the controls' names are no longer read from the shared wording:\n%s" % draw)

    picked = _code(_function(tmpl, "hoverDataOf"))
    assert "hoverMark" in picked, (
        "the hover walk does not stop on a control, so nothing reaches the status line:\n%s"
        % picked)

    code = _code(tmpl)
    assert re.search(r"if \(d\.hoverMark\) return hoverMark\(d\.hoverMark\);", code), (
        "a control does not take its own route out of the delegation, so it would be announced "
        "as whatever duty is selected")

    on = _code(_function(tmpl, "hoverMark"))
    assert "hoveredDuty = null" in on, (
        "hovering a control does not put the duty under the pointer down:\n%s" % on)
    assert "lightFace(null)" in on, (
        "hovering a control leaves a duty tile lit, so two objects claim the pointer:\n%s" % on)
    assert "setStatus" not in on, (
        "a control writes the status line again, which is the phase's instruction:\n%s" % on)

    line = _code(_function(tmpl, "controlLine"))
    assert "CONTROLS[" in line, "the line is not read from the shared wording:\n%s" % line
    assert "shortLabel" not in line, (
        "the status line is carrying the tooltip's sentence:\n%s" % line)

    # AND THE WORDING IS NOT TYPED HERE. Asked of the code: the prose on this board names these
    # marks freely -- the control column's own rule explains itself by saying Show Map and Hire a
    # building are never chosen -- so both comment kinds come off first.
    bare = _code(re.sub(r"/\*.*?\*/", "", tmpl, flags=re.S))
    said = json.loads((BOARD / "duty_text.json").read_text(encoding="utf-8"))["controls"]
    for entry in said.values():
        assert '"%s"' % entry["name"] not in bare, (
            "%r is typed into the template, so it can differ from duty_text.json"
            % entry["name"])
    assert [said[k]["name"] for k in ("map", "hire", "commit")] == [
        "Show Map", "Hire a building", "Confirm"], (
        "the shipped control wording changed: %s" % [said[k]["name"] for k in said])


def test_a_resources_name_comes_from_the_tree_and_not_from_a_capital_letter(tmpl):
    """THE BOARD'S OWN RULE, stated where the controls are drawn: the wording comes from data.

    A labels object typed into the tool is one file restating another, which is what the controls
    column already learned -- so the four resource names are read from
    tools/ui_debug/duty_wheel_layout.json, which names all four and which ui/render/gen_board.py
    already reads. That is a second reader of an existing source, not a new dependency. It also
    means "Silver coin" rather than "Silver", which no amount of capitalising a key would give.

    AND A MISSING LABEL IS NOT FATAL. It falls back to the key with a capital on it and says so
    in the build notes, the same bargain every other missing thing on this board strikes. A build
    that refused over a caption would be refusing the wrong thing.

    Falsify: capitalise the key in the template, or make a missing label fatal.
    """
    body = _code(_function(tmpl, "titheName"))
    assert "TITHE.names" in body, (
        "the page is no longer taking resource names from the generator:\n%s" % body)
    assert "capitalize" not in _code(tmpl) and "toUpperCase" not in body, (
        "the page is inventing a display name from the key")

    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    assert "duty_wheel_layout.json" in src, (
        "the generator no longer reads the file that names the resources")
    assert '"names": names' in src, "the names never reach the page"
    fn = src[src.index("def tithe_names("):src.index("def bundled_tithe(")]
    assert "raise" not in fn, "a missing caption stops the build"

    # RUN, NOT READ. Asking whether `notes.append` APPEARS in the source is satisfied by a branch
    # that can never be taken -- a mutation turning `if missing:` into `if False:` passed this
    # guard untouched. The function is sliced out and executed against a tree of this test's own
    # making instead, which is the trick the JS side of this file has used all along.
    keys = _tithe_keys()
    ns = {"json": json, "TITHE_KEYS": keys}
    with tempfile.TemporaryDirectory() as tmp:
        layout = pathlib.Path(tmp) / "duty_wheel_layout.json"
        ns["WHEEL_LAYOUT"] = layout
        exec(compile(fn, "<tithe_names>", "exec"), ns)          # noqa: S102 - this file's own text
        tithe_names = ns["tithe_names"]

        # EVERY LABEL PRESENT: taken as given, nothing said.
        layout.write_text(json.dumps(
            {"tithe_icons": {k: {"label": k.upper()} for k in keys}}), encoding="utf-8")
        out, notes = tithe_names()
        assert out == {k: k.upper() for k in keys}, out
        assert not notes, "a complete tree still reports something: %s" % notes

        # ONE MISSING: named after its key, AND SAID.
        short = {k: {"label": k.upper()} for k in keys[1:]}
        layout.write_text(json.dumps({"tithe_icons": short}), encoding="utf-8")
        out, notes = tithe_names()
        assert out[keys[0]] == keys[0].capitalize(), (
            "a resource with no label is not named after its key: %r" % out[keys[0]])
        assert notes and keys[0] in notes[0], (
            "a missing label is not reported, so the board would quietly name a resource after "
            "its key: %s" % notes)

        # NO FILE AT ALL: all four fall back, and that is said too.
        layout.unlink()
        out, notes = tithe_names()
        assert out == {k: k.capitalize() for k in keys}, out
        assert notes, "an unreadable layout file is not reported"


def test_the_resource_order_and_the_wildcard_come_from_the_generator(tmpl):
    """TWO FACTS ABOUT THE TREE, AND THE TREE IS WHAT THE GENERATOR WALKS.

    The page needs the ORDER to list the wildcard's three answers the same way every time, and
    the WILD one to know which counter asks a question at all. Written out in the template they
    would be a second list to keep in step with TITHE_KEYS -- and the failure would be silent: a
    page whose order had drifted would simply list resources in a different sequence from the
    one the build reports, and one whose wildcard had drifted would open the box on the wrong
    tile.

    THE THREE READERS ARE drawGrid's tithe block, drawExpansion AND titheAtTile now, which is
    where the pool used to be: one builds the wildcard's three in the order the generator gives,
    one decides when they are shown, and the third decides whether the tile names its own
    resource. All read the generator's answer rather than a name typed here.

    Falsify: write the three names or the wildcard into the template.
    """
    assert re.search(r"^var TITHE = __TITHE__;$", tmpl, re.M), (
        "the page no longer takes the resources from the generator")
    body = (_tithe_block(tmpl) + _code(_function(tmpl, "drawExpansion"))
            + _code(_function(tmpl, "titheAtTile")))
    assert "TITHE.order" in body and "TITHE.wild" in body, (
        "the box and the tile no longer read the generator's answer:\n%s" % body)
    for key in _tithe_keys():
        assert '"%s"' % key not in _code(tmpl), (
            "the template writes the resource name %r out instead of reading TITHE" % key)


def test_the_deal_is_read_out_in_the_form_the_mistake_would_be_visible_in(gen):
    """The build prints the deal by face, and what it prints is the deal it read.

    THIS GUARD CHANGED SUBJECT RATHER THAN BEING DROPPED. It used to pin V2_TITHE's eight entries
    by compass face, because a bare tuple zipped against geometry's duty order was one step from
    being silently wrong -- rotate it and every duty quietly takes its neighbour's resource. The
    tuple is gone and so is that failure: the deal is keyed by face in the file it comes from, so
    there is no index to slip.

    WHAT IS STILL TRUE IS THAT NOBODY LOOKS AT IT. Eight placeholders on a ring are the kind of
    thing that goes unexamined for weeks, and the deal is now something a reader may want to check
    against a scenario without opening either file. So the build says it, per recording, face by
    face -- and this holds the saying to the reading, which is the part that could drift: a
    summary built from anything but deal_of() would be a second copy of the answer.

    Falsify: stop printing the deal; print it from somewhere other than the deal the build reads;
    print it in duty order rather than by face.
    """
    recs = gen.sow_offers()
    said = {}
    for rec in recs:
        deal = gen.deal_of(rec, "the %s recording" % gen.sow_label(rec))
        said[gen.sow_label(rec)] = deal

    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    code = _py_code(src)
    assert 'print("  deal' in code, (
        "the build no longer reads the deal out, so nothing says what was dealt without opening "
        "the recording")
    # BY FACE, IN THE RING'S ORDER. A line in duty order would be a line whose first entry moves
    # with the deal, which is the one form the reader cannot check against a scenario.
    assert "for f in G.COMPASS" in code, (
        "the deal is not read out face by face, so the line cannot be compared with the scenario "
        "it came from")
    assert "deal_of(" in code.split('print("  deal')[0].rsplit("def main", 1)[-1], (
        "the printed deal is not the deal the build read, so the two can disagree")

    # AND EVERY RECORDING'S DEAL IS COMPLETE, which is what the line would show.
    for label, deal in said.items():
        assert set(deal["duty"]) == set(gen.G.COMPASS), (
            "the %s recording names %s and the ring is %s"
            % (label, sorted(deal["duty"]), sorted(gen.G.COMPASS)))
        assert sorted(deal["duty"].values()) == sorted(s for s, _n, _d in gen.G.DUTIES), (
            "the %s recording deals %s, which is not the eight duties"
            % (label, sorted(deal["duty"].values())))

def test_only_taxation_is_dealt_no_resource(gen):
    """THE ONE EXCEPTION, NAMED RATHER THAN COUNTED, AND NOW ASKED OF THE RECORDINGS WE SHIP.

    "Every tile but Taxation's carries a counter" is the rule, and the two halves of it fail
    differently: a second empty tile is a counter quietly missing, and an empty tile that has MOVED
    is two tiles wrong at once with the count still right. Asserting there is exactly one empty
    tile would catch the first and miss the second, so this asks which duty is standing on it.

    THE SUBJECT CHANGED AND THE RULE DID NOT. This used to read V2_TITHE, the resource ring the
    generator invented; the ring is the engine's now, dealt per game and carried in every sow
    recording. So the rule is asked of the FILES -- what the board will actually draw -- rather
    than of a constant, which is a stronger question than the one it replaces. deal_of() refuses a
    deal that breaks it; this says the deals in the tree do not.

    Falsify: record a scenario whose Taxation tile carries a counter, or whose empty tile is
    somewhere else.
    """
    for rec in gen.sow_offers():
        deal = gen.deal_of(rec, "the %s recording" % gen.sow_label(rec))
        empty = [f for f, key in deal["tithe"].items() if key is None]
        assert len(empty) == 1, (
            "the %s recording leaves %d tiles without a counter: %s"
            % (gen.sow_label(rec), len(empty), ", ".join(empty) or "none"))
        assert deal["duty"][empty[0]] == "taxation", (
            "the %s recording leaves the %s tile empty and %s is standing on it"
            % (gen.sow_label(rec), empty[0], deal["duty"][empty[0]]))


def test_every_resource_the_ring_deals_is_one_the_tree_can_draw(gen):
    """A KEY WITH NO CUT BEHIND IT DRAWS AN EMPTY FRAME, SILENTLY, which is the failure this
    catches before it reaches the board.

    The page looks a resource up in IMAGES by `tithe:<key>` and falls back to an empty frame, which
    is the right behaviour at draw time -- a visible hole beats a crash -- and is exactly why a
    typo in a recording would survive a build and a look at the page. So the names the recordings
    deal are held against TITHE_KEYS, and TITHE_KEYS against what is actually on disk AND
    recorded, which is the pair of conditions the bundler gates on.

    Falsify: record a resource the tree has no cut for, or rename a cut without renaming the key.
    """
    keys = _tithe_keys()
    # ASKED OF THE RECORDINGS, for the reason the guard above it is: the ring is dealt by the
    # engine and carried in the files, so what the board can be asked to draw is what they deal.
    dealt = set()
    for rec in gen.sow_offers():
        deal = gen.deal_of(rec, "the %s recording" % gen.sow_label(rec))
        dealt |= {k for k in deal["tithe"].values() if k is not None}
    assert dealt, "no recording deals a resource at all, so nothing below is being checked"
    assert dealt <= set(keys), (
        "the recordings deal %s, which TITHE_KEYS does not name"
        % ", ".join(sorted(dealt - set(keys))))

    folder = BOARD / "tokens" / "resources" / "icons"
    rec = json.loads((BOARD / "attribution.json").read_text(encoding="utf-8"))["files"]
    for key in sorted(dealt):
        cuts = sorted(f for f in folder.glob("resource_%s_icon_v*" % key)
                      if f.is_file() and f.suffix.lower() in (".png", ".webp"))
        assert cuts, "no cut on disk for the %s resource, so its frame would draw empty" % key
        rel = "tokens/resources/icons/%s" % cuts[-1].name
        assert rel in rec, (
            "%s is the newest %s cut and has no attribution entry, so the bundler leaves it out "
            "and the frame draws empty" % (rel, key))


def _tithe_block(tmpl: str) -> str:
    """drawGrid's `if (L.hasTithe){...}` alone, by its own braces.

    By braces rather than by a prose anchor, because _code() strips whole-line comments -- slicing
    to one reads to the end of drawGrid, which includes every seal the duty plate makes, and a
    guard asking "does this block mention `seal`" then passes on anything.
    """
    grid = _code(_function(tmpl, "drawGrid"))
    head = "if (L.hasTithe){"
    assert head in grid, "drawGrid no longer has a tithe block"
    i = grid.index(head)
    j, depth = grid.index("{", i), 0
    while True:
        if grid[j] == "{":
            depth += 1
        elif grid[j] == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    return grid[i:j + 1]


def test_the_tithe_box_and_the_chosen_resource_are_lit_from_the_state(tmpl):
    """EVERY ROUTE TO ONE FACT AGREES BECAUSE NONE OF THEM SETS THE CUE.

    The chosen resource is reached two ways -- a plain counter, which answers for itself, and one
    of the wildcard's three -- and it has to light the way a chosen action mark does. Both are
    set from the state in render(), which is that function's own stated rule for exactly this
    reason: a class set where it is CLICKED is right on one route and stale on the other.

    AND A PICK NEEDS A THIRD PART TO THE TEST. The three share a duty and a slot, so render()'s
    two-part rule lights all of them at once; which one is chosen is `S.tithe`, and it is asked
    only of the elements that have an answer to give. A plain counter has no third part because
    there is nothing it could be instead -- adding one there would be a condition that cannot
    fail, which this file has carried three of before.

    THEY ARE LIT BY THE MARK'S OWN RULE: same artwork at the same size, chosen the same way, so
    a different fraction of brightness would claim there are two kinds of choosable mark.

    Falsify: light any of them in a click handler, drop the resource from the pick's test, or
    give the picks a brightening rule of their own.
    """
    render = _code(_function(tmpl, "render"))
    assert re.search(r'var on = s\.dataset\.duty === S\.duty && s\.dataset\.slot === S\.slot;',
                     render), (
        "the marks are no longer lit from the state by duty and slot:\n%s" % render)
    assert re.search(r'if \(s\.classList\.contains\("pick"\)\) '
                     r'on = on && s\.dataset\.tithe === S\.tithe;', render), (
        "the wildcard's three are not told apart by which resource is chosen, so all three "
        "light at once:\n%s" % render)

    for fn in ("titheAtTile", "select", "pickAction"):
        body = _code(_function(tmpl, fn))
        assert "classList" not in body, (
            "%s sets a cue where the click happens rather than leaving it to the draw:\n%s"
            % (fn, body))

    lit = _rule(tmpl, ".seal.filled, .tmark.filled")
    assert lit.get("filter"), (
        "the board's marks no longer share one rest weight: %s" % lit)
    flat = re.sub(r"\s+", "", tmpl)
    assert ".tmark.filled.on{filter" in flat or ".tmark.filled.on," in flat, (
        "the chosen resource is not lit by the rule that lights a chosen action mark")


@needs_node
def test_the_control_row_is_centred_under_the_city(pool, geo, tmpl):
    """THE ROW STANDS ON THE CITY, AND THE DUTY GRID NO LONGER READS A BOX NOBODY DRAWS.

    The marks spent two releases in a column at the end of the action row, right-aligned inside a
    rect geometry published for them. The buildings want that end of the row, and the question
    "where do five marks go" turned out to have a better answer than "where they were": under the
    City, which is the one cell on the wheel with dead space beneath it and the middle of the
    board.

    WHICH MEANS THE ROW HAS NO RECT, and cannot. The City is a cell three sliders move, so the
    row is placed at the end of drawGrid() once the wheel knows where it put things, and what
    controlRow() works out is the arrangement INSIDE it and nothing else. A coordinate in there
    would be a coordinate about a place this function cannot know.

    AND THE GRID READS AN OBJECT THAT IS DRAWN. gridArea() ended on GEO.controls, which is no
    longer published for exactly this reason -- a grid lined up with a rect nothing draws is
    lined up with a coincidence. It ends one gap short of the building stack now, which is the
    same number and a reader you can see.

    Falsify: put a coordinate back in controlRow, send gridArea back to GEO.controls or
    GEO.tithe, or place the row off anything but the City's own cell.
    """
    src = _code(_function(tmpl, "controlRow"))
    for gone in ("GEO.controls", "GEO.tithe", "GEO.canvas", "GEO.slots", "lifted("):
        assert gone not in src, (
            "controlRow is reading a position again (%s):\n%s" % (gone, src))
    bare = src
    for allowed in ("GEO.marks.pad", "GEO.marks.row"):
        bare = bare.replace(allowed, "")
    assert "GEO." not in bare, (
        "controlRow is reading geometry for something other than its names and its pad:\n%s" % src)

    area = _code(_function(tmpl, "gridArea"))
    # ASKED OF THE WIDTH AND NOT OF THE FUNCTION. Naming a rect somewhere in here proves nothing:
    # an earlier version of this guard passed a mutation that declared one object and then
    # measured with another that is the same number today and a different thing tomorrow. What
    # has to be read is the expression the width is actually made of.
    width = re.search(r"width:\s*\(([^)]*)\)\s*-\s*a\.x", area)
    assert width and "colX" in width.group(1), (
        "the duty grid's width is not measured from the building stack's own edge:\n%s" % area)
    for gone in ("GEO.controls", "GEO.tithe", "GEO.side"):
        assert gone not in area, (
            "the duty grid is back on a rect nothing draws (%s):\n%s" % (gone, area))

    # THE NUMBER DID NOT CHANGE, WHICH IS THE WHOLE POINT. One slice in from the working column's
    # right edge, less one gap, is where the action row has always stopped.
    g = geo.as_dict()
    row_end = g["side"]["x"] - g["gap"]
    assert g["buildings"]["colX"] - g["gap"] == row_end, (
        "the stack puts the row's end at %g where it has always been %g"
        % (g["buildings"]["colX"] - g["gap"], row_end))

    place = _code(_function(tmpl, "placeControlRow"))
    assert 'GRIDPOS["city"]' in place or "GRIDPOS.city" in place, (
        "the row is not placed off the City's own cell:\n%s" % place)
    assert "GEO.gapWide" in place, (
        "the air under the City is a number of its own again rather than the board's:\n%s" % place)
    assert "offsetWidth" in place, (
        "the row is centred on a width it assumed rather than the one it was drawn at:\n%s"
        % place)

    draw = _code(_function(tmpl, "drawMarks"))
    assert re.search(r"left:\s*px\(R\.left\)", draw) and "C.rects[name]" in draw, (
        "the marks are not placed on the rectangles the row worked out for them:\n%s" % draw)
    assert re.search(r"width:\s*px\(R\.width\)", draw), (
        "the marks are not drawn at the rectangle the row measured for them:\n%s" % draw)


@needs_node
def test_the_wheel_is_centred_on_the_gap_between_the_two_cards(geo, tmpl):
    """THE MIDDLE COLUMN OF DUTIES SITS ON THE GAP BETWEEN THE TWO PICTURES IT IS A CHOICE ABOUT.

    The area ran to the last object standing in the action row for three releases -- the Tithe
    box, then the control column, then the building stack -- and every one of those put its
    centre to the RIGHT of the cards' own. Measured: 615 against 530, which is 85px of a wheel
    that is off-centre from the only thing it answers to.

    ENDING ON THE SECOND CARD MAKES IT SYMMETRICAL BY CONSTRUCTION. The area is the two cards end
    to end, so its centre IS the centre of the gap between them, and no arithmetic anywhere has
    to agree with anything for that to stay true.

    Falsify: send the area back to the stack, to GEO.side or to the canvas, or centre the block
    on anything but the area.
    """
    g = geo.as_dict()
    area = _node("\n".join([
        "var GEO = %s;" % json.dumps(g),
        "var TOP_GAP = %s;" % _decl(tmpl, "TOP_GAP"),
        "var LIFT = %s;" % _decl(tmpl, "LIFT"),
        _function(tmpl, "gridArea"),
    ]), "gridArea()")

    a, b = g["slots"]["actionA"], g["slots"]["actionB"]
    gap_centre = ((a["x"] + a["width"]) + b["x"]) / 2

    # THE AREA IS NOT WHAT IS CENTRED. It is what the wheel is SIZED in and it answers to the
    # row, ending one gap short of the building stack -- which is why the wheel could move left
    # without getting smaller. Both halves asserted, so the two cannot be quietly joined up.
    assert area["x"] + area["width"] == g["buildings"]["colX"] - g["gap"], (
        "the area no longer ends on the building stack, so the size is answering to the centring")
    assert abs((area["x"] + area["width"] / 2) - gap_centre) > 1, (
        "the area happens to be centred on the gap, so this guard cannot tell the two apart")

    def arrangement(grid):
        return _node("\n".join([
            "var GEO = %s;" % json.dumps(g),
            "var TOP_GAP = %s;" % _decl(tmpl, "TOP_GAP"),
            "var LIFT = %s;" % _decl(tmpl, "LIFT"),
            "var GRID = %s;" % json.dumps(grid),
            "var CITY_RISE = %s;" % _decl(tmpl, "CITY_RISE"),
            # THE PLATES' HANG IS PART OF THE ARRANGEMENT, so gridCells() calls plateHang() to
            # pay for it and the harness has to carry that whole chain. Stubbing it would be
            # worse than leaving it out: a stub that returned 0 would move the rectangles
            # vertically and this guard would still pass, because what it measures is horizontal.
            "var PLATE_DROP = %s;" % _decl(tmpl, "PLATE_DROP"),
            _function(tmpl, "plateHeight"),
            _function(tmpl, "plateHang"),
            _function(tmpl, "gridArea"),
            _function(tmpl, "gridCells"),
        ]), "gridCells()")

    # CENTRED AT THE SETTINGS THE BOARD OPENS ON, because that is the arrangement a player sees.
    cells = arrangement(_grid_defaults())
    left = min(c["x"] for c in cells)
    right = max(c["x"] + c["width"] for c in cells)
    assert abs((left + right) / 2 - gap_centre) < 1e-6, (
        "the arrangement is centred on %g and the gap between the cards on %g"
        % ((left + right) / 2, gap_centre))

    # AND CENTRED WHEREVER THE COLUMNS SIT, which is the half that says the centring is a
    # construction and not a number that happens to land right. `cols` pulls both outer columns
    # by the same amount for exactly this reason.
    wide = arrangement(_grid_overhanging())
    wleft = min(c["x"] for c in wide)
    wright = max(c["x"] + c["width"] for c in wide)
    assert abs((wleft + wright) / 2 - gap_centre) < 1e-6, (
        "the arrangement is centred on %g with the columns pushed out and on %g at the opening "
        "settings, so the centring answers to the slider"
        % ((wleft + wright) / 2, (left + right) / 2))

    # AND IT MAY REACH PAST THE MODULE, which is the price of the centring and is deliberate: the
    # overhang lands in the canvas's free column, and drawGrid counts anything that leaves the
    # CANVAS instead. Driven at an arrangement that overhangs rather than at the opening one,
    # which came inside the module when `cols` was tuned to -85 -- see _grid_overhanging.
    assert wleft < 0, (
        "no arrangement reaches past the module any more, so either the wheel shrank or the "
        "cards moved")

    # AND THE STACK IS CLEAR OF IT, which is the other half of why this is safe to do: the room
    # the wheel gives up is board nobody else is standing in.
    assert area["x"] + area["width"] <= g["buildings"]["colX"] - g["gap"], (
        "the wheel's area runs into the building stack")


@needs_node
def test_the_control_row_spaces_its_marks_by_ink_end_to_end(pool, geo, tmpl):
    """EQUAL GAPS BETWEEN THE DRAWINGS, ACROSS INSTEAD OF DOWN, and the same argument as before.

    Measured by box, the gaps come out uneven by the difference between the map's drawing and the
    confirm's -- the two are 94% and 99% of their squares -- and nothing in the arrangement says
    why. What the eye measures is ink to ink, so that is what is spaced.

    AND THEY SIT ON ONE LINE. A row of five drawings of different heights has to agree about
    something vertical; what it agrees on is their middles, so the tallest sets the row's height
    and every other one is centred in it.

    THE GUTTER IS NOT A NUMBER OF ITS OWN. It is twice the pad a mark already keeps, because two
    edges face each other across it -- the same gutter the two panels used to have between them,
    which is the one piece of that arrangement worth keeping.

    Falsify: space the boxes instead of the ink, top-align the drawings, or type a gutter.
    """
    R = pool["row"]
    order = geo.as_dict()["marks"]["row"]
    rects = R["rects"]
    # THREE, AND IT WAS FIVE. Hiring left for the building frame and the phase restart left
    # with the phase; the row is the map, the one restart and the confirm.
    assert [r["name"] for r in rects] == order and len(order) == 3, (
        "the row no longer holds one rectangle per mark of %s: %s" % (order, rects))

    gaps = [round(rects[i + 1]["left"] - (rects[i]["left"] + rects[i]["width"]), 9)
            for i in range(len(rects) - 1)]
    assert set(gaps) == {round(R["gutter"], 9)}, (
        "the drawings are %s apart against a gutter of %g" % (gaps, R["gutter"]))

    pad = geo.as_dict()["marks"]["pad"]
    assert abs(R["gutter"] - 2 * pad) < 1e-9, (
        "the gutter is %g against a pad of %g" % (R["gutter"], pad))

    # THE ROW IS AS TALL AS ITS TALLEST DRAWING, and every other one is centred in that.
    tall = max(r["height"] for r in rects)
    assert abs(R["height"] - tall) < 1e-9, (
        "the row is %g tall against a tallest drawing of %g" % (R["height"], tall))
    for r in rects:
        want = (tall - r["height"]) / 2
        assert abs(r["top"] - want) < 1e-9, (
            "%s sits %g down the row where centring it puts it at %g"
            % (r["name"], r["top"], want))

    # AND EVERY DRAWING IS ITS OWN INK AT THIS SIZE, which is what makes the spacing mean
    # anything: equal gaps between boxes that are not the drawings would be equal gaps between
    # the wrong things.
    for r in rects:
        shape = COLUMN_SHAPES["control:" + r["name"]]
        fit = R["size"] * COLUMN_OPTICAL.get("control:" + r["name"], 1)
        want = ({"width": fit, "height": fit / shape} if shape >= 1
                else {"width": fit * shape, "height": fit})
        assert abs(r["width"] - want["width"]) < 1e-9 and (
            abs(r["height"] - want["height"]) < 1e-9), (
            "%s is drawn %g x %g where its ink at this size is %g x %g"
            % (r["name"], r["width"], r["height"], want["width"], want["height"]))
        assert max(r["width"], r["height"]) <= R["size"] + 1e-9, (
            "%s is drawn bigger than the row's own size: %s against %g"
            % (r["name"], r, R["size"]))

    # THE HARNESS HAS TO HOLD MARKS OF DIFFERENT SHAPES or none of the above proves anything.
    assert len({round(r["width"], 6) for r in rects}) > 1, (
        "every mark in this harness is the same width: %s" % rects)

    # AND AT EVERY MARK SIZE, because the width follows the icons slider.
    for z, v in pool["rowSized"].items():
        want = sum(v["drawn"]) + (len(v["drawn"]) - 1) * v["gutter"]
        assert abs(v["width"] - want) < 1e-9, (
            "at a mark of %s the row is %g wide where its drawings and gutters come to %g"
            % (z, v["width"], want))


def test_a_mark_with_no_cut_is_spaced_as_the_drawing_it_borrows(tmpl, geo):
    """THE PLACEHOLDER HAS A SHAPE TOO, AND THE COLUMN IS SPACED BY SHAPES.

    A control with no cut filed draws Allocation's seal -- deliberately, because an empty column
    looks finished and a borrowed emblem looks wrong. That was free while every mark was a square
    box: whatever it drew, the slot was the same. Spacing by ink makes the slot the drawing's own
    rectangle, so a mark measured as a square while it borrows a seal that is not square gets a
    slot of the wrong height, and every mark below it moves.

    SO THE MEASUREMENT FOLLOWS THE SAME FALLBACK THE DRAWING DOES, out of the same table. Not a
    square, and not Allocation's shape pretending to be the mark's own either -- the slot is the
    shape of what is actually in it.

    Falsify: measure by the mark's own key regardless of whether a cut exists; fall back to 1.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    order = list(geo.as_dict()["marks"]["order"])
    # ANY MARK IN THE ROW WILL DO NOW. This used to have to be one of the three in the long
    # column, because a borrowed drawing in the short one changed no gap at all and the evenness
    # half of the guard would have held however wrongly the borrow was measured. One row means
    # every mark's width is in every gap after it.
    long = list(geo.as_dict()["marks"]["row"])
    missing = long[-1]
    size = 50.0
    # A PLACEHOLDER THAT IS NOT SQUARE AND NOT THE MARK'S OWN SHAPE, so a slot measured from
    # either of the two wrong tables is a different height from one measured right.
    # WIDER THAN TALL, so the slot it needs is SHORTER than a square and the difference shows in
    # the heights. A placeholder taller than wide fills the height whatever the rule, which is
    # the one shape that cannot tell a right answer from a lazy one.
    shapes = dict(COLUMN_SHAPES, **{"seal:allocation:actionA": 1.6})
    images = {"control:%s" % n: "data:," for n in order if n != missing}
    got = _node("\n".join([
        "var GEO = %s;" % json.dumps({
            "art": geo.as_dict()["art"],
            "marks": {"pad": geo.as_dict()["marks"]["pad"], "order": order,
                      "row": list(geo.as_dict()["marks"]["row"])}}),
        "var PANEL_BORDER = %s;" % _decl(tmpl, "PANEL_BORDER"),
        "var LIFT = %d;" % _lift(geo),
        "var SHAPES = %s;" % json.dumps(shapes),
        "var OPTICAL = {};" ,
        "var IMAGES = %s;" % json.dumps(images),
        _function(tmpl, "lifted"), _function(tmpl, "markIcon"), _function(tmpl, "inkRect"), _function(tmpl, "controlRow"),
        "function readOut(){ var c = controlRow(%g);"
        " return {rects: c.rects, gutter: c.gutter}; }"
        % size]), "readOut()")

    r = got["rects"][missing]
    want = size / shapes["seal:allocation:actionA"]
    assert abs(r["height"] - want) < 1e-9 and abs(r["width"] - size) < 1e-9, (
        "the borrowed mark is spaced %g x %g where the drawing it actually shows is %g x %g"
        % (r["width"], r["height"], size, want))
    assert abs(r["height"] - size) > 1e-9, (
        "the borrowed mark is spaced as a square, so the slot is the wrong height and every "
        "mark under it moves")
    assert abs(r["height"] - size / shapes["control:%s" % missing]) > 1e-9, (
        "the borrowed mark is spaced by the shape of the cut it does NOT have")
    # AND THE ROW IS STILL EVEN WITH ONE BORROWED MARK IN IT. Across now rather than down: a
    # borrowed drawing measured as a square would be the wrong WIDTH, and every mark after it
    # would sit that much out.
    across = [got["rects"][n] for n in long]
    gaps = [round(across[i + 1]["left"] - (across[i]["left"] + across[i]["width"]), 9)
            for i in range(len(long) - 1)]
    assert set(gaps) == {round(got["gutter"], 9)}, (
        "with one mark borrowing a drawing the row is %s apart against a gutter of %g"
        % (gaps, got["gutter"]))




@needs_node
def test_the_control_row_is_one_element_that_paints_nothing(tmpl, geo):
    """ONE ELEMENT, NO GROUND, NO EDGE -- and it keeps the id every probe photographs.

    The column wore a panel because three marks stacked in a corner needed one to read as a
    group. Five on a line under the City do not, and a plate there would read as a thirteenth
    duty on the wheel and lie about the hit target, which is the whole plate for a duty and the
    glyph here. So the row positions and paints nothing.

    THE TWO PANELS ARE GONE WITH IT. They existed so the gutter between the things you do and the
    things you undo was ground rather than panel; with nothing painted anywhere, every gap is
    ground and the distinction costs no elements at all.

    Falsify: give `.crow` a background or a border, split it into panels again, or rename it out
    from under the probes.
    """
    draw = _code(_function(tmpl, "drawMarks"))
    assert "C.panels" not in draw and "panels[R.col]" not in draw, (
        "the marks are being drawn into panels again:\n%s" % draw)
    assert '"controls"' in draw, (
        "the row has lost the id every probe photographs")
    assert '"crow"' in draw, "the row is not the class the stylesheet knows it by"
    assert "rowbox" in draw, "the marks are not drawn into one element"

    sheet = re.sub(r"/\*.*?\*/", "", tmpl, flags=re.S).split("</style>")[0]
    rules = re.findall(r"\.crow\s*\{([^}]*)\}", sheet)
    assert rules, "there is no .crow rule at all"
    for body in rules:
        for painted in ("background", "border", "box-shadow", "outline"):
            assert painted not in body, (
                "the control row paints a %s of its own: %s" % (painted, body.strip()))


def test_every_mark_in_the_column_is_measured_before_it_is_spaced(gen, geo):
    """THE ARITHMETIC ABOVE IS DRIVEN ON STUB ASPECTS, AND THIS IS WHAT TIES IT TO THE BUILD.

    A column spaced by ink needs a shape for every mark in it. A missing one falls back to 1 --
    "this drawing is square" -- which is a quiet wrong answer rather than a loud one: the column
    still draws, evenly, in the wrong places. So the build has to hand the page a measured shape
    for each mark, and the marks it measures have to be the ones the column holds.

    Falsify: leave the controls out of the ink pass, as they were before the column was spaced
    this way; bundle by v1's three names so the fourth mark arrives with no cut and no shape.
    """
    controls, cnotes = gen.assets.bundled_controls()
    # THROUGH THE MAPPING, because a mark no longer always wears the cut named after it: the one
    # restart keeps the swirled arrow filed for the phase restart that has gone.
    missing = [n for n in geo.MARKS_ORDER
               if "control:%s" % geo.MARK_ICON.get(n, n) not in controls]
    assert not missing, (
        "the build bundles no cut for %s, so the column would draw the placeholder there: %s"
        % (", ".join(missing), cnotes))
    _inked, shapes, _notes = gen.fitted_to_ink(controls, geo.MARK * 2)
    for name in geo.MARKS_ORDER:
        key = "control:%s" % geo.MARK_ICON.get(name, name)
        assert key in shapes and shapes[key] > 0, (
            "%s reaches the page with no measured shape, so the column would space it as a "
            "square: %s" % (name, sorted(shapes)))
    # AND THEY ARE NOT ALL SQUARE, which is the reason this rule exists at all. If they ever are,
    # the column is even either way and the guard above is the only thing holding the shape of
    # the arrangement.
    got = {n: shapes["control:%s" % geo.MARK_ICON.get(n, n)] for n in geo.MARKS_ORDER}
    assert any(abs(v - 1) > 0.005 for v in got.values()), (
        "every control is square to within half a percent, so spacing by ink and spacing by box "
        "agree: %s" % got)


def test_the_control_column_draws_no_ground_and_no_edge(tmpl):
    """THE MARKS FLOAT, because the object they were matching is not on the board.

    LOST ONCE ALREADY, which is worth recording here rather than in a commit nobody re-reads.
    This guard was written when each control carried its own ground, and it was deleted by a
    slice-and-replace whose two anchors sat either side of it -- the third time this file has
    lost a test that way.

    The ground and the border were this column's answer to standing beside the Take Tithe box:
    one panel holding three marks, level with one panel holding three resources, two objects of
    a kind. They shared `--plate-ground` with the duty frames so the row and the wheel could not
    drift into two materials. The box is gone and the column is the only furniture left in that
    row -- a lone plate with nothing to pair with reads as a leftover, and cream marks have all
    the contrast they need on the board's own black.

    THE RECTANGLE IS STILL PLACED AND STILL PAYS FOR ITS BORDER. It is what the three rows are
    positioned in, and PANEL_BORDER is still in the arithmetic, so taking the paint off moves
    nothing -- which is the thing to check, because "it is invisible now" is exactly the state in
    which a layout can quietly go wrong.

    AND THE TOKEN IS NOT DELETED WITH IT. `--plate-ground` is the duty frames' own ground and is
    read by `.iplate`; this column simply stopped being a second reader.

    Falsify: give the column a background or a border again, or drop PANEL_BORDER from its
    arithmetic now that no edge is drawn.
    """
    root = _rule(tmpl, ":root")
    ground = root.get("--plate-ground")
    assert ground, "there is no --plate-ground token for the duty frames to share"
    assert "var(--tile-alpha)" in ground and "var(--plate)" in ground, (
        "the shared ground no longer goes through the numbers somebody would tune: %s" % ground)

    frame = _rule(tmpl, ".iplate")
    assert frame.get("background") == "var(--plate-ground)", (
        "the duty frame no longer reads the shared ground: %s" % frame)

    column = _rule(tmpl, ".cbox")
    for gone in ("background", "border", "border-radius"):
        assert gone not in column, (
            "the control column is drawing a %s again: %s" % (gone, column))
    assert column.get("position") == "absolute", (
        "the control column has stopped being a placed rectangle: %s" % column)

    # IT PAYS FOR THE BORDER ACROSS AND NOT DOWN, which is not an inconsistency but the
    # difference between a term that moves everything by the same pixel and one that did not.
    # The width still carries it twice -- the panel's width and the centring inside it -- where
    # it shifts every mark alike and nothing can be read off it. The HEIGHT carried it too, and
    # there it came off the interior before the gaps were divided, so the two unspent pixels
    # collected under the last mark and the column's foot was deeper than its own spacing. A
    # photograph of the rendered column is what told the two apart; the arithmetic could not,
    # because the guard subtracted the same phantom the layout had added.
    # AND IT PAYS FOR NO BORDER, which is the other half of painting none. The column carried
    # PANEL_BORDER through its width because a mark was centred in a padding box; the row has no
    # box, so a border term in here would be pixels taken off an edge that is never drawn --
    # the same fault the column had when it divided a height it did not have.
    src = _code(_function(tmpl, "controlRow"))
    assert "PANEL_BORDER" not in src, (
        "the row is paying for a border it does not paint:\n%s" % src)

    # NO PER-MARK GROUND SURVIVES. A mark is drawn at the line's own size now and a ground of
    # `pad` either side of it is taller than the row pitch, so three of them would overlap.
    #
    # ASKED OF THE CONTROLS, NOT OF THE STYLESHEET. This used to ban `::before` anywhere on the
    # page, which caught the regression it was written for and also everything else: the hand's
    # pen draws two corner stubs that way and has nothing to do with the control column. A guard
    # that fails on unrelated work teaches people to loosen it, which is how the real claim gets
    # lost -- so it now names the things it is actually about.
    sheet = re.sub(r"/\*.*?\*/", "", tmpl, flags=re.S).split("</style>")[0]
    control_pseudos = [sel for sel in re.findall(r"([^{}\n]*::(?:before|after)[^{}]*)\{", sheet)
                       if re.search(r"\.(cbox|seal|tmark|mmark)\b", sel)]
    assert not control_pseudos, (
        "a control is drawing a ground of its own again, which cannot fit the line pitch: %s"
        % control_pseudos)

    # THE MIX IS WRITTEN ONCE, WHICH IS NOT THE SAME AS BEING THE ONLY MIX ON THE PAGE. This read
    # "no color-mix survives outside the token", which was true while this was the only thing on
    # the board mixed from anything -- and it failed the moment an UNRELATED mix arrived (the gold
    # wash that lights an open tile) without a copy of this one existing anywhere. A guard that
    # fires on a stranger is a guard that gets edited under pressure, so it now says what it
    # means: this ground appears once, and nothing else is mixed from --plate.
    # AND THE OTHER THREE ARE TOKENS TOO, not copies of this mix with a colour swapped in. The
    # frame has four grounds -- plain, the Merchant's tile, the chosen duty's two frames, and the
    # tile that is both -- and every one of them goes through the same mix at the same alpha with
    # a different base. They are named here so this check keeps catching a SECOND COPY of any of
    # them while letting the four exist.
    body = _code(tmpl)
    known = {ground}
    for name in ("--plate-trade-ground", "--plate-sel-ground", "--plate-trade-sel-ground"):
        value = root.get(name)
        assert value and "var(--tile-alpha)" in value, (
            "%s is not mixed through the same alpha as the others: %s" % (name, value))
        known.add(value)
    strangers = re.findall(r"color-mix\([^;)]*(?:\([^)]*\))?[^;)]*\)", body)
    assert not [m for m in strangers if "--plate" in m and not any(m in k for k in known)], (
        "a second mix of the plate has appeared outside the tokens: %s" % strangers)
    for tok in known:
        assert body.count(tok) == 1, (
            "%s is written out %d times instead of read from its token" % (tok, body.count(tok)))


def test_the_word_tithe_is_written_once_in_the_selection(tmpl):
    """SEVERAL PLACES NEED THE SAME STRING AND A MISSPELLING IN ANY ONE IS A SILENT DEAD CLICK.

    `S.slot` has held `"tithe"` since the box was first wired, as a bare literal. There were two
    such places and it was survivable. A clickable counter made five, and the wildcard's three
    make more -- the counter's dataset, each pick's dataset, the picker, render()'s lighting loop
    and the expansion -- and none of them check each other: a typo in one gives a resource that
    selects nothing while everything around it still works. Nothing throws and nothing fails a
    build.

    AND THE ELEMENT ID THAT USED TO COLLIDE WITH IT IS GONE. The Take Tithe box was `#tithe`,
    which is the same word meaning a DOM identifier rather than what `S.slot` holds -- a
    coincidence this guard had to set aside by name. The box is not drawn, so the word has one
    meaning in the page again and nothing has to be excused.

    Falsify: write `"tithe"` into any of them, or bring the colliding id back.
    """
    assert re.search(r'^var TITHE_SLOT = "tithe";$', tmpl, re.M), (
        "the template no longer names the tithe slot in one place")

    for fn in ("render", "titheAtTile", "drawExpansion", "reconcileTithe"):
        body = _code(_function(tmpl, fn))
        assert '"tithe"' not in body, (
            "%s writes the slot name out instead of reading TITHE_SLOT:\n%s" % (fn, body))
    block = _tithe_block(tmpl)
    assert block.count("TITHE_SLOT") >= 2, (
        "the counter and the picks do not both read the slot from the constant:\n%s" % block)
    assert '"tithe"' not in block.replace('"tithe:"', ""), (
        "a resource's dataset writes the slot name out instead of reading TITHE_SLOT:\n%s"
        % block)


def test_a_frame_that_would_not_fit_is_counted_apart_from_the_plates(tmpl):
    """TWO COUNTERS BECAUSE THEY ARE TWO LOSSES, AND THEY HAPPEN AT DIFFERENT SETTINGS.

    The frame is refused when the rectangle has no width left BESIDE the plate, which comes first:
    at the opening gap and edge the marks are all drawn from size 56 up and the resources only from
    85. A single counter would print "8 without room for icons" on a board whose icons are all
    drawn -- a readout that is wrong in the direction of looking broken.

    AND IT IS RESET WHERE THE OTHER IS. A counter incremented in drawGrid and zeroed nowhere grows
    on every slider event, so the readout would be right once and absurd by the tenth drag.

    Falsify: fold the two counters into one, drop the reset, or stop the readout mentioning it.
    """
    grid = _code(_function(tmpl, "drawGrid"))
    assert "TITHES_DROPPED = 0;" in grid, (
        "drawGrid no longer zeroes the resource counter, so it grows on every slider event")
    assert "TITHES_DROPPED++" in grid, "nothing counts a refused resource frame"
    assert "PLATES_DROPPED++" in grid, "nothing counts a refused plate any more"
    wire = _code(_function(tmpl, "wireGrid"))
    assert "TITHES_DROPPED" in wire, "the readout never mentions a refused resource"
    assert "PLATES_DROPPED" in wire, "the readout never mentions a refused plate"
    # The two are reported as different things, not summed into one phrase.
    assert "PLATES_DROPPED + TITHES_DROPPED" not in wire, (
        "the two losses are added together, so the readout cannot say which one happened")


@needs_node
def test_the_resource_is_right_aligned_and_not_centred_like_a_short_row(sweep, tmpl):
    """THE ONE PLACE THE TWO FRAMES MUST NOT SHARE ARITHMETIC, and it looks like the place they
    should.

    `P.inset` centres a SHORT row of marks inside the widest row any duty needs -- it is what puts
    Allocation's single mark in the middle of the span a two-mark duty fills. The resource is not
    in that row and is not centred in anything: it is pinned to the frame's right-hand end. Borrow
    `inset` for it and it would move right by half the difference between one mark and two, 28px,
    and only on the duties that hold a single action -- so Allocation's and Taxation's resources
    would sit somewhere no other duty's does, which looks like two of the eight being drawn wrong
    rather than like one expression being shared where it should not be.

    WHICH GIVES THE CLAIM ITS SHARPEST FORM: the resource sits in the same place whether its duty
    holds one action or two. Nothing about how many marks a duty has may reach it.

    Falsify: call markAt(P, 0) for the resource, or add P.inset to titheMarkAt.
    """
    src = _code(_function(tmpl, "titheMarkAt"))
    assert "P.ip" in src, (
        "the resource's margin is no longer the board's own:\n%s" % src)
    assert "inset" not in src, (
        "the resource has picked up the short-row centring term:\n%s" % src)

    by_cell = {}
    for row in sweep:
        if row["centre"] or not row["plate"]["hasTithe"]:
            continue
        key = (row["gap"], row["disp"], row["size"], row["height"],
               row["cell"]["col"], row["cell"]["row"])
        by_cell.setdefault(key, {})[row["nAct"]] = row["plate"]["titheMark"]["x"]
    compared = 0
    for key, lefts in by_cell.items():
        if len(lefts) < 2:
            continue
        compared += 1
        assert len(set(lefts.values())) == 1, (
            "gap %d, edge %d, size %d, height %d, cell (col %d, row %d): the resource sits at %g "
            "for a duty holding one action and %g for one holding two"
            % (key + (lefts[min(lefts)], lefts[max(lefts)])))
    assert compared, (
        "no rectangle drew a resource at both action counts, so the one thing this guard is "
        "about was never compared")
    # AND THE RESOURCE IS WHERE THE LINE ENDS, which is what makes the equality above worth
    # asserting rather than merely true: it is one of the two fixed points the rest of the row is
    # justified between, so if anything about a duty's own marks could reach it, the whole line
    # would move on two tiles out of eight.
    assert any(row["plate"]["g"] > row["plate"]["igap"] for row in sweep if not row["centre"]), (
        "every rectangle in the sweep was spaced at the minimum, so the justification never "
        "actually divided anything")


@needs_node
def test_the_acolytes_stand_on_the_line_and_the_plate_hangs_below_it(tmpl):
    """TWO DIFFERENT CLAIMS ABOUT THE SAME LINE, and they used to be one.

    The feet kept a 6px clearance and the plate kept the same below, read off a single constant
    so the two could not drift into different numbers that only measuring would find. The feet
    are flush to the inner bottom edge now and the plate still drops -- so the symmetry is gone
    on purpose and the constant belongs to the plate alone, which is why it stopped being called
    FOOT_GAP.

    THE FEET HAVE NO TERM AT ALL, not a zero. A zero is a number somebody can tune, and there is
    nothing here to tune: the line is where they stand.

    Falsify: give `foot` a clearance again, or write the plate's drop as a literal.
    """
    drop = float(_decl(tmpl, "PLATE_DROP"))
    assert drop > 0, "PLATE_DROP is not a positive number"

    figures = _code(_function(tmpl, "drawFigures"))
    m = re.search(r"var foot = r\.y \+ r\.height - CELL_BORDER;", figures)
    assert m, (
        "the acolytes no longer stand on the rectangle's own inner bottom edge:\n%s"
        % "\n".join(ln for ln in figures.split("\n") if "foot" in ln))
    assert not re.search(r"var foot =[^;]*(PLATE_DROP|- \d)", figures), (
        "something has put a clearance back under the acolytes' feet")

    place = _code(_function(tmpl, "placeFor"))
    assert re.search(r"var y = r\.y \+ r\.height \+ PLATE_DROP;", place), (
        "the plate no longer hangs PLATE_DROP below the line:\n%s" % place)
    hang = _code(_function(tmpl, "plateHang"))
    assert "PLATE_DROP + plateHeight()" in hang, (
        "the room reserved for the plates below the bottom row no longer includes the same drop "
        "the plate is actually drawn with:\n%s" % hang)


@needs_node
def test_the_pile_has_the_whole_inner_height_to_grow_into(tmpl):
    """It used to lose a clearance at each end -- the gap under the feet, and the same again at
    the top for symmetry -- and with the bottom gap gone there is nothing left to subtract.

    A cap that still took 12px off would answer this question against a rectangle 12px shorter
    than the one the figures stand in, which is invisible until you measure it.

    AND IT IS A COUNT NOW RATHER THAN A SIZE. The same inner height used to be divided by the
    deepest pile on the board to work out how much to SHRINK everybody; it is divided by one
    figure to work out how many FIT. The clearance question is the same either way, which is
    why this guard outlived the thing it was written about.

    Falsify: put a clearance back into it, or measure to the outer edge.
    """
    body = _code(_function(tmpl, "pileFits"))
    assert re.search(r"var inner = r\.height - 2 \* CELL_BORDER;", body), (
        "the pile no longer has the rectangle's whole inner height:\n%s" % body)
    assert "HOOD.step" in body and "/ HOOD.step" in body, (
        "the count is not made of the step the pile actually rises by:\n%s" % body)
    assert "S.occupancy" not in body and "counts" not in body, (
        "pileFits looks at who is standing there; it answers for the RECTANGLE:\n%s" % body)


@needs_node
def test_the_plate_is_refused_rather_than_cropped(sweep, geo):
    """IT IS OUTSIDE THE CELL NOW, SO THE CELL NO LONGER PROTECTS IT -- and #board is
    `overflow:hidden` as well.

    A plate under the bottom row hangs into the margin below it, and at a tall arrangement it
    runs off the board. Cropped, it reads as a plate of a different shape; refused, the duty
    simply has no icons, which is wrong in a way somebody can see and ask about. Refusing is the
    choice, and `PLATES_DROPPED` is what stops it being silent.

    Falsify: drop the `plateY + plateH <= GEO.canvas.height` term from `hasPlate`.
    """
    for row in sweep:
        if row["centre"] or not row["plate"]["hasPlate"]:
            continue
        p = row["plate"]
        assert p["plateY"] + p["plateH"] <= geo.CANVAS_H, (
            "%s: the plate reaches %g down a board %d tall, so overflow:hidden takes the rest"
            % (_tag(row), p["plateY"] + p["plateH"], geo.CANVAS_H))



@needs_node
def test_the_icons_are_never_drawn_smaller_than_geometry_draws_them(sweep, geo, tmpl):
    """AN ICON THAT CHANGES SIZE WITH A LAYOUT SLIDER IS AN ICON YOU CANNOT COMPARE.

    The size used to be the smallest of geometry's 50, what the row could take across the
    rectangle and what the rectangle's height allowed -- so a duty's marks came out at 32px at
    the settings this board opens on, against the 50 the same mark is drawn at everywhere else
    in the game. These are the one object on a rectangle that carries meaning rather than
    arrangement, so the size is fixed and the ROOM is what gives.

    Falsify: put any `Math.min` back around the icon size.
    """
    seal = geo.as_dict()["ribbon"]["seal"]
    assert seal > 0
    body = _code(_function(tmpl, "plateFor"))
    assert re.search(r"var sz = GEO\.ribbon\.seal;", body), (
        "the icon size is no longer geometry's own number, plainly:\n%s" % body)
    assert "Math.min" not in body and "Math.floor" not in body, (
        "something is capping or rounding the icon size again:\n%s" % body)
    for row in sweep:
        if row["centre"]:
            continue
        assert row["plate"]["sz"] == seal, (
            "%s: the icon came out %g where geometry draws it at %g"
            % (_tag(row), row["plate"]["sz"], seal))
        # The frame is the emblem plus its margin, border included -- which is how a control
        # mark's ground is drawn, and the point of matching it.
        assert row["plate"]["fullH"] == seal + 2 * row["plate"]["ip"], (
            "%s: the plate is %g tall around a %g icon with %g of margin"
            % (_tag(row), row["plate"]["fullH"], seal, row["plate"]["ip"]))


@needs_node
def test_a_plate_too_wide_for_its_rectangle_is_refused(sweep):
    """THE WIDTH TEST WAS DEAD CODE UNTIL THE ICON STOPPED SHRINKING, and now it does the work.

    It was in `hasPlate` for a round, a mutation proved no slider setting could fail it -- the
    icon shrank to fit first -- and it was removed as dead. With the size fixed, a two-action
    plate is 130 wide whatever rectangle it belongs to, and the sliders make rectangles smaller
    than that. A plate wider than the thing it captions reaches under its neighbours and stops
    saying which duty it belongs to, so it is refused.

    Measured across the whole slider space: 52% of settings draw all eight plates, and at the
    opening gap and edge all eight hold from size 50 upward -- twelve steps below the default.

    IT IS THE ROW THAT CAN FAIL TO FIT, NOT THE FRAME, and that distinction arrived with the
    tithe resource. The frame now spans its rectangle, so asking whether the frame fits would be
    asking whether `innerW <= innerW` -- the third dead condition this file would have carried.
    What the sliders can make too narrow is the ROW BOX: the widest row any duty needs plus its
    margin either side.

    Falsify: drop the `P.rowBox <= P.innerW` term from placeFor's `has`, or test `P.innerW`
    against itself.
    """
    drew = refused = 0
    for row in sweep:
        if row["centre"]:
            continue
        p = row["plate"]
        if p["hasPlate"]:
            drew += 1
            assert p["rowBox"] <= p["innerW"] + 1e-9, (
                "%s: a row needing %g was drawn in a %g-wide rectangle"
                % (_tag(row), p["rowBox"], p["innerW"]))
        else:
            refused += 1
    assert drew, "no plate was drawn anywhere in the sweep"
    assert refused, (
        "no plate was refused anywhere in the sweep, so the width test cannot be doing anything "
        "-- which is what it was removed for last time")


def test_a_plate_that_would_not_fit_is_counted_and_said(tmpl):
    """THREE DUTIES QUIETLY WITHOUT ICONS LOOKS LIKE THREE DUTIES THAT HAVE NONE.

    The refusal above is right and it is still a loss. The readout already says when the grid
    passes the margin; this is the same kind of fact about the same drag, so it is said in the
    same place. Without it the only way to notice is to count the plates.

    Falsify: stop incrementing PLATES_DROPPED, or drop the term from the readout.
    """
    grid = _code(_function(tmpl, "drawGrid"))
    assert "PLATES_DROPPED++" in grid, (
        "nothing counts a refused plate, so the readout cannot report one")
    assert "PLATES_DROPPED = 0" in grid, (
        "drawGrid does not reset the count, so it climbs on every slider event")
    wire = _code(_function(tmpl, "wireGrid"))
    assert "PLATES_DROPPED" in wire, "the readout never mentions the refused plates"
    # THE CONDITION IS PARSED, NOT MATCHED WHOLE. This used to pin the expression verbatim --
    # `(over > 0.5 || PLATES_DROPPED)` -- and that broke the day the tithe frames got a loss of
    # their own to report, which is a guard failing because the page learned something rather than
    # because it forgot something. What it is really asserting is that losing a plate is one of
    # the things that colours the tag, so that is what it asks, and a new disjunct is allowed to
    # join without this needing an edit.
    m = re.search(r"tag\.style\.color = \((.*?)\)\s*\?", wire)
    assert m, "the readout no longer colours itself at all"
    terms = [t.strip() for t in m.group(1).split("||")]
    assert "PLATES_DROPPED" in terms, (
        "the readout does not colour itself when a duty has lost its icons, so the number is "
        "printed in the same grey as the numbers that are fine: %s" % terms)
    assert "over > 0.5" in terms, (
        "the readout no longer colours itself when the arrangement passes the margin: %s" % terms)


def test_one_size_carries_every_word_in_the_region_but_a_name(tmpl, geo):
    """FOUR PLACES, ONE NUMBER, AND THE LAB MAY DRAG IT.

    The card's go-live round and the frame's effect, terms and build cost were 11, 12, 11 and
    11 -- four values that nothing distinguished except that they had been arrived at
    separately. They are the same kind of thing, small type under a name, and what tells them
    apart is colour, which already means something here.

    IT IS READ THROUGH A FUNCTION rather than taken from GEO at each site, because it is the one
    measurement on this board that depends on the SCREEN and not on the board: type that reads
    on a monitor does not on a laptop, and nothing in geometry.py can know which one somebody is
    sitting at. Unset means the geometry's own answer, so the slider is an override and not a
    second source of the number.

    Falsify: give one of the four a size of its own; read GEO.buildings.wordSize directly at a
    draw site; give GRID.word a number in the generator instead of None.
    """
    body = _code(tmpl)
    # EVERY SITE GOES THROUGH THE ONE READER. A literal size at a draw site is a fifth value
    # that the slider would not move, which is the failure this collapses four numbers to avoid.
    # ASKED OF EACH DRAWING BY NAME, not counted. A count passes the moment there are enough
    # calls somewhere, and the mutation that put the card's round back to a literal 11 left four
    # of them standing -- so the guard counted its way to a pass while the stack and the frame
    # drew at two different sizes.
    assert "buildingWordSize()" in _code(_function(tmpl, "drawBuildings")), (
        "the card's go-live round does not read the shared size, so the stack and the frame "
        "can drift apart")
    frame = _code(_function(tmpl, "drawFrame"))
    assert frame.count("buildingWordSize()") >= 3, (
        "the frame's effect, terms and cost do not all read the shared size: %d of 3"
        % frame.count("buildingWordSize()"))
    # SCOPED TO THE DRAWING IT IS ABOUT. Asked of the whole template this caught a 15px in a
    # rule that has nothing to do with buildings -- a guard failing on a part of the page it was
    # never meant to speak for, which is worse than not asking at all.
    assert not re.search(r"\d+px/[\d.]+ Georgia", _code(_function(tmpl, "drawBuildings"))), (
        "the card writes a type size out beside the face instead of reading the shared one")
    assert "B.roundSize" not in body and "B.textSize" not in body and "B.termsSize" not in body, (
        "a draw site still reads a per-place size that geometry no longer publishes")
    assert "wordSize" in _code(_function(tmpl, "buildingWordSize")), (
        "the reader does not fall back to the geometry, so the slider IS the source")
    assert _grid_defaults()["word"] is None, (
        "the generator gives the words slider a number of its own, which is a second copy of a "
        "size geometry already owns")
    # AND THE GEOMETRY STILL OWNS ONE, so an unset slider has something to fall back to.
    assert isinstance(geo.BUILDINGS_WORD_SIZE, int) and geo.BUILDINGS_WORD_SIZE > 0


@needs_node
def test_a_word_size_that_would_be_cut_off_is_counted_and_said(tmpl):
    """THE FRAME CROPS, AND A CROP IS WHAT THIS BOARD KEEPS LEARNING NOT TO DO.

    The frame is an `.art`, which is `overflow:hidden`. Drag the words slider up and the longest
    effect in the catalogue runs past the bottom -- and the bottom is where the terms and the
    build cost are, so what is lost is the two lines the frame exists to carry. Measured on the
    built page: at the opening 12 the worst of the twelve reaches 176 of 247; at 15 two are
    past; at 20 eight are, the worst by 160.

    ALL TWELVE AND NOT THE ONE ON SCREEN. The slider is for choosing one size for the whole
    stack, so "the building I am looking at fits" is not the question being asked.

    Falsify: count only the selected building; stop counting; drop the term from the readout or
    from the colour that marks the readout as carrying a fault.
    """
    src = _code(_function(tmpl, "measureWordFit"))
    assert "rows.length" in src and "for (" in src, (
        "the fit is not measured over the whole stack:\n%s" % src)
    assert "offsetHeight" in src, (
        "the text's height is worked out rather than measured, so it is a second opinion about "
        "what the browser will do with a wrapped line")
    # AND THE COMPARISON ITSELF IS PINNED, because nothing here can run it. measureWordFit needs
    # a document to measure in and this lane has no browser, so the arithmetic is held by its
    # spelling: a threshold moved to any other number counts nothing and says nothing, and the
    # readout would go quiet exactly when it should speak.
    assert re.search(r"var over = deep - B\.height;", src), (
        "the overflow is no longer the drawing's depth against the frame's own height:\n%s" % src)
    assert re.search(r"if \(over > 0\)\{", src), (
        "the threshold is not zero, so some amount of cut-off text is being allowed:\n%s" % src)
    assert "measureWordFit()" in _code(_function(tmpl, "drawFrame")), (
        "nothing asks the question when the size is spent")

    wire = _code(_function(tmpl, "wireGrid"))
    assert "WORDS_OVER" in wire, "the readout never mentions the words that would be cut off"
    m = re.search(r"tag\.style\.color = \((.*?)\)\s*\?", wire)
    assert m, "the readout no longer colours itself at all"
    terms = [t.strip() for t in m.group(1).split("||")]
    assert "WORDS_OVER" in terms, (
        "the readout does not colour itself when words are cut off, so the count is printed in "
        "the same grey as the numbers that are fine: %s" % terms)
    assert "drawFrame()" in wire, (
        "the slider redraws the stack but not the frame, so the two end up at different sizes")


@needs_node
def test_the_frames_line_says_only_what_the_names_colour_cannot(tmpl):
    """THE COLOUR ALREADY CARRIES THE STATE, SO THE WORDS MUST NOT REPEAT IT.

    A card's name is ink when the building is live, grey when it has not arrived and red when it
    has been donated, and the frame's title is the same name in the same three colours. A line
    under it that also wrote "Donated by Player 2" would be saying it twice, and the second time
    in the one line that has something else to do.

    So the line answers only what a colour cannot. Donated says NOTHING -- the red has said it.
    Waiting says the round, which no colour can carry. Live says whose it is and what the hire
    costs, which is the only thing in this frame that changes from player to player and from
    turn to turn.

    AND IT READS THE ENGINE'S OWN CLASSIFICATION rather than re-deriving one from owner and
    donated beside it. `sourceType` is what building_ability_source() concluded.

    Falsify: write the word "donated" into the line; drop the round; derive the terms from
    `owner` instead of `sourceType`.
    """
    src = _code(_function(tmpl, "buildingTerms"))
    assert "sourceType" in src, (
        "the terms are worked out from something other than the engine's own answer:\n%s" % src)
    assert "TITHE.wild" in src, (
        "the wildcard resource is named in the template instead of being read from the "
        "generator:\n%s" % src)

    said = _node("\n".join([
        'var GEO = {players: [{id: "p1", label: "Player 1"}, {id: "p2", label: "Player 2"}]};',
        'var TITHE = {wild: "cornucopia"};',
        "var BUILDINGS = {round: 5};",
        # THE LINE ANSWERS TO THREE ENGINE REASONS BY NAME, so the harness has to carry them or
        # the first branch throws. Read from the template rather than spelt here, which is how
        # the rest of this file reads a constant: a renamed value fails loudly instead of
        # silently testing a copy.
        "var BUILDING_REASON_USED = %s;" % _decl(tmpl, "BUILDING_REASON_USED"),
        "var BUILDING_REASON_IN_EFFECT = %s;" % _decl(tmpl, "BUILDING_REASON_IN_EFFECT"),
        "var BUILDING_REASON_NO_MERCHANT_RESOURCE = %s;"
        % _decl(tmpl, "BUILDING_REASON_NO_MERCHANT_RESOURCE"),
        _function(tmpl, "buildingPayee"),
        _function(tmpl, "buildingTerms"),
        "function b(o){ o.liveRound = o.liveRound === undefined ? 1 : o.liveRound;",
        "               o.donated = !!o.donated; return o; }",
    ]), "({"
        " donated: buildingTerms(b({donated: true, sourceType: 'own_active'})),"
        " donatedWaiting: buildingTerms(b({donated: true, liveRound: 9})),"
        " waiting: buildingTerms(b({liveRound: 9, sourceType: 'unavailable'})),"
        " own: buildingTerms(b({sourceType: 'own_active'})),"
        " market: buildingTerms(b({sourceType: 'live_market_hire', hireResource: 'wheat',"
        "                          hireCost: 2, payableTo: 'bank'})),"
        " wild: buildingTerms(b({sourceType: 'live_market_hire', hireResource: 'cornucopia',"
        "                        hireCost: 1, payableTo: 'bank'})),"
        " player: buildingTerms(b({sourceType: 'opponent_active_hire', hireResource: 'wheat',"
        "                          hireCost: 2, payableTo: 'player_two', payableToSeat: 1})),"
        " strangePayee: buildingTerms(b({sourceType: 'live_market_hire',"
        "                                hireResource: 'wheat', hireCost: 2,"
        "                                payableTo: 'the_abbot', payableToSeat: null})),"
        " nothing: buildingTerms(null)"
        "})")

    assert said["donated"] == "", (
        "a donated building states it in words as well as in the red name: %r"
        % said["donated"])
    assert said["donatedWaiting"] == "", (
        "donated and not yet arrived says something; donated is the stronger of the two and is "
        "already in the colour: %r" % said["donatedWaiting"])
    assert said["waiting"] == "Arrives in round 9", (
        "a building that has not arrived does not name the round, which is the one thing its "
        "grey cannot carry: %r" % said["waiting"])
    assert said["own"] == "Yours \u2014 free to use", said["own"]
    assert said["market"] == "Hire: 2 wheat to the bank", said["market"]
    assert said["wild"] == "Hire: any 1 resource to the bank", (
        "the wildcard is named rather than described: %r" % said["wild"])
    assert said["player"] == "Hire: 2 wheat to Player 2", (
        "the payee is the engine's seat key rather than the board's own name for that chair: "
        "%r" % said["player"])
    # AND A PAYEE THE GENERATOR COULD NOT PLACE IS PRINTED RAW. Ugly on purpose: a wrong name
    # here is a player paying the wrong person, where an unfamiliar one is a bug report.
    assert "the_abbot" in said["strangePayee"], (
        "an unplaceable payee is given a name anyway: %r" % said["strangePayee"])
    assert said["nothing"] == "", "a frame with no building states terms for it"


@needs_node
def test_the_frame_opens_on_the_most_recently_arrived_building(tmpl):
    """THE FIRST BUILDING AND THE NEWEST ONE ARE THE SAME SENTENCE.

    The stack is sorted by the round a building arrives, so "the most recently arrived" is
    simply the lowest live card in it -- and at the opening only one has arrived and it is also
    the top card. One rule, and no case of its own for the first turn.

    IT IS A FALLBACK AND NOT AN INITIALISATION, which is the part worth guarding. Seeding the
    selection when the stack was BUILT made the frame right only if it was drawn after the
    stack, and it is drawn before it -- the board opened on the word "Buildings" with nothing
    under it while the state said otherwise. Asked as a fallback there is no order to get wrong.

    Falsify: return the first row; return the last row whatever its round; seed BUILDING_SEL in
    drawBuildings again.
    """
    assert "BUILDING_SEL = newestLive()" not in _code(_function(tmpl, "drawBuildings")), (
        "the stack seeds the selection again, so the frame is right only when it is drawn "
        "second")

    rows = [{"id": r["id"], "liveRound": r["liveRound"]} for r in _building_rows()]
    out = _node("\n".join([
        "var BUILDINGS = {rows: %s, round: 0};" % json.dumps(rows),
        "var BUILDING_SEL = null;",
        _function(tmpl, "newestLive"),
        _function(tmpl, "selectedBuilding"),
    ]), "(function(){"
        " var seen = [];"
        " [0, 2, 3, 10, 99].forEach(function(r){ BUILDINGS.round = r;"
        "   var s = selectedBuilding(); seen.push(s ? s.id : null); });"
        " BUILDINGS.round = 10; BUILDING_SEL = 'scriptorium';"
        " var held = selectedBuilding();"
        " return {seen: seen, held: held ? held.id : null};"
        "})()")

    live = lambda r: [x["id"] for x in rows if x["liveRound"] <= r]
    want = [(live(r) or [None])[-1] for r in (0, 2, 3, 10, 99)]
    assert out["seen"] == want, (
        "the frame opens on %s where the lowest live card is %s" % (out["seen"], want))
    assert out["seen"][0] is None, (
        "something is selected before any building has arrived")
    assert out["seen"][1] == rows[0]["id"], (
        "at the round the first building arrives the frame does not open on it, so the opening "
        "turn needs a case of its own after all")
    assert out["held"] == "scriptorium", (
        "a building the player chose is replaced by the newest arrival, so a press does not "
        "hold")


@needs_node
def test_in_effect_is_ownership_or_a_hire_inside_an_open_window(tmpl):
    """THE ONE RULE THAT SAYS WHOSE OPTIONS A BUILDING WIDENS, ASKED FOURTEEN WAYS.

    In effect means the viewing player's choices are wider because of this building: they own it
    or they hired it this turn, AND its moment has not gone. It is the one thing a card carries
    that is about the PLAYER rather than about the building, which is why none of the four
    existing channels could say it -- the name's colour is liveness, the left edge is ownership
    by whoever, the frame is selection and the round is arrival.

    THE WINDOW WAS THE HALF THIS RULE WAS MISSING, AND OWNING ONE IS NOT AN EXEMPTION. The rule
    read ownership-or-hire and stopped, so after the acolytes were up an owned Dormitory kept its
    iron turning beside a name that had already gone grey -- one card making two opposite claims,
    and the lit one promising an ability the engine would refuse. A window is a rule about WHEN,
    and it closes on the owner exactly as it closes on a hirer.

    THE THREE NEAR MISSES ARE STILL THE POINT. Owned by somebody else is not it. Hired by
    somebody else is not it. And a donated building is not it either, provisionally -- the rule
    is one named constant so that changing the answer is changing one line. Each of those is a
    rule that a plausible one-line predicate gets wrong.

    DONATED OUTRANKS THE WINDOW, which is the same order the name's ink keeps: gone for good
    beats gone for now, and a red card does not turn grey for a passing reason.

    Falsify: drop the seat comparison and light every owned building; drop the hire clause; read
    the donated answer from anywhere but BUILDING_DONATED_IN_EFFECT; or drop the window check and
    let an owned Dormitory stay lit through the sow.
    """
    src = _code(_function(tmpl, "inEffectFor"))
    assert "windowPassed" in src, (
        "the predicate never asks the window, so an owned start-of-turn building stays in "
        "effect after its moment has gone:\n%s" % src)
    assert "BUILDING_DONATED_IN_EFFECT" in src, (
        "the donated answer is written into the predicate instead of being the one named "
        "constant it is meant to be:\n%s" % src)
    assert "hiredBy" in src, "the predicate has no hire clause, so it is half the rule"

    answers = _node("\n".join([
        'var GEO = {players: [{id: "p1"}, {id: "p2"}, {id: "p3"}, {id: "p4"}],',
        '           sowPhase: "sow", livePhase: "action"};',
        'var S = {phase: "sow", lifted: false, slot: null, tithe: null};',
        'var TITHE_SLOT = "tithe";',
        'var BUILDINGS = {startOfTurn: ["dormitory"], endOfTurn: ["library"],',
        '                 routes: ["cloisters"]};',
        "var BUILDING_DONATED_IN_EFFECT = %s;" % _decl(tmpl, "BUILDING_DONATED_IN_EFFECT"),
        _function(tmpl, "seatIndexOf"),
        _function(tmpl, "committable"),
        _function(tmpl, "windowPassed"),
        _function(tmpl, "inEffectFor"),
        "function b(o){ return {id: o.id || 'guild',",
        "                      owner: o.owner === undefined ? null : o.owner,",
        "                      hiredBy: o.hiredBy === undefined ? null : o.hiredBy,",
        "                      donated: !!o.donated}; }",
        "function ask(state){"
        "  S.phase = state.phase; S.lifted = !!state.lifted;"
        "  S.slot = state.slot || null; S.tithe = state.tithe || null; return {",
        "  ownedByViewer: inEffectFor(b({owner: 1}), 'p2'),",
        "  ownedByOther: inEffectFor(b({owner: 0}), 'p2'),",
        "  hiredByViewer: inEffectFor(b({hiredBy: 1}), 'p2'),",
        "  hiredByOther: inEffectFor(b({hiredBy: 0}), 'p2'),",
        "  donatedAndOwned: inEffectFor(b({owner: 1, donated: true}), 'p2'),",
        "  donatedAndHired: inEffectFor(b({owner: 1, hiredBy: 1, donated: true}), 'p2'),",
        "  market: inEffectFor(b({}), 'p2'),",
        "  noSuchSeat: inEffectFor(b({owner: 1}), 'p9'),",
        "  nothing: inEffectFor(null, 'p2'),",
        "  ownedWindowBuilding: inEffectFor(b({id: 'dormitory', owner: 1}), 'p2'),",
        "  hiredWindowBuilding: inEffectFor(b({id: 'dormitory', hiredBy: 1}), 'p2'),",
        "  ownedLibrary: inEffectFor(b({id: 'library', owner: 1}), 'p2'),",
        "  ownedRoute: inEffectFor(b({id: 'cloisters', owner: 1}), 'p2'),",
        "  hiredRoute: inEffectFor(b({id: 'cloisters', hiredBy: 1}), 'p2'),",
        "  donatedWindowBuilding:",
        "    inEffectFor(b({id: 'dormitory', owner: 1, donated: true}), 'p2')",
        "}; }",
    ]), "({opening: ask({phase: 'sow', lifted: false}),"
        "  sowing:  ask({phase: 'sow', lifted: true}),"
        "  acting:  ask({phase: 'action', lifted: true}),"
        "  chosen:  ask({phase: 'action', lifted: true, slot: 'actionA'})})")

    donated = _decl(tmpl, "BUILDING_DONATED_IN_EFFECT") == "true"
    # THE HALF THAT NO PHASE CHANGES: whose building it is. Somebody else's is never in effect
    # for you, an unowned one is nobody's, and a seat nobody holds answers for no one.
    for phase in ("opening", "sowing", "acting", "chosen"):
        got = answers[phase]
        assert got["ownedByOther"] is False, "%s: somebody else's building is in effect" % phase
        assert got["hiredByOther"] is False, "%s: somebody else's hire is in effect" % phase
        assert got["market"] is False and got["nothing"] is False
        assert got["noSuchSeat"] is False, "%s: a seat nobody holds is in effect" % phase
        assert got["donatedAndOwned"] is donated and got["donatedAndHired"] is donated
        # AND DONATED OUTRANKS THE WINDOW IN EVERY PHASE, red over grey: gone for good beats
        # gone for now, which is the order the name's ink already keeps.
        assert got["donatedWindowBuilding"] is donated, (
            "%s: a donated building answers the window instead of its own permanent fact"
            % phase)

    # AND THE HALF THAT EVERY PHASE CHANGES, for a card that IS yours. Three buildings, three
    # windows: Guild has none and runs until the resolution, Dormitory's is the start of the
    # turn, Library's is the end. Each is asked as an owner's card AND as a hire, because the
    # whole point of the fix is that those two are not treated differently.
    # FOUR MOMENTS OF A TURN, WHICH USED TO BE FOUR PHASES WITH A PRESS BETWEEN EACH. Library is
    # false until its own moment now, which the phases could not say: "not yet" and "no longer"
    # are the same answer to "may I use this", and only one of them had been written down.
    want = {"opening": {"guild": True,  "dormitory": True,  "library": False,
                        "cloisters": True},
            "sowing":  {"guild": True,  "dormitory": False, "library": False,
                        "cloisters": True},
            "acting":  {"guild": True,  "dormitory": False, "library": False,
                        "cloisters": False},
            "chosen":  {"guild": False, "dormitory": False, "library": True,
                        "cloisters": False}}
    for phase, row in want.items():
        assert answers[phase]["ownedByViewer"] is row["guild"], (
            "%s: a building with no window answers %s and should answer %s"
            % (phase, answers[phase]["ownedByViewer"], row["guild"]))
        assert answers[phase]["hiredByViewer"] is row["guild"]
        assert answers[phase]["ownedWindowBuilding"] is row["dormitory"], (
            "%s: an OWNED Dormitory answers %s and should answer %s -- owning one is not an "
            "exemption from its window, and a lit card whose moment has gone promises an "
            "ability the engine would refuse"
            % (phase, answers[phase]["ownedWindowBuilding"], row["dormitory"]))
        assert answers[phase]["hiredWindowBuilding"] is row["dormitory"], (
            "%s: a HIRED Dormitory answers %s and should answer %s"
            % (phase, answers[phase]["hiredWindowBuilding"], row["dormitory"]))
        assert answers[phase]["ownedLibrary"] is row["library"], (
            "%s: Library answers %s and should answer %s -- its moment is the end of a turn "
            "and it is the one card still live there"
            % (phase, answers[phase]["ownedLibrary"], row["library"]))
        # AND THE SOW'S OWN PAIR, whose moment no card prints: live while acolytes are being
        # put down, finished the moment the last one lands.
        assert answers[phase]["ownedRoute"] is row["cloisters"], (
            "%s: an OWNED Cloisters answers %s and should answer %s -- a route building shapes "
            "where acolytes may GO, so it is spent when the sow is and not when the turn is"
            % (phase, answers[phase]["ownedRoute"], row["cloisters"]))
        assert answers[phase]["hiredRoute"] is row["cloisters"]


@needs_node
def test_every_card_enters_the_iron_on_a_frame_of_its_own(tmpl):
    """TWELVE CARDS ON ONE FRAME WOULD BE ONE OBJECT, NOT TWELVE.

    The sheet is a single eight-second loop shared by every lit card, so the only thing keeping
    them from pulsing together is where each one enters it. The offset is a hash of the building
    id -- stable for a building, and with something to say about a building a scenario deals
    that this stack has never seen -- which means it COLLIDES, and twelve into 192 collide about
    a third of the time. The first stack built here did: dormitory and pulpit both landed on 32.

    SO THE COLLISION IS RESOLVED, AND BY A COPRIME STRIDE. Stepping by one would separate two
    cards by a twenty-fourth of a second, which is not separation. 79 shares no factor with 192,
    so the walk reaches every slot before repeating one.

    Falsify: return the bare hash; step by 1; or seed the hash with something other than the id.
    """
    frames = int(_decl(tmpl, "ORBIT_FRAMES"))
    stride = int(_decl(tmpl, "ORBIT_STRIDE"))
    import math
    assert math.gcd(stride, frames) == 1, (
        "a stride of %d shares a factor with %d frames, so the walk revisits slots it has "
        "already refused and a collision can go unresolved" % (stride, frames))
    # AND BIG ENOUGH TO BE A SEPARATION RATHER THAN A DIFFERENT NUMBER. A stride of 1 is coprime
    # with anything and resolves a collision arithmetically: the two cards end a twenty-fourth
    # of a second apart, which is two cards in unison with a tidier data structure. A quarter of
    # the loop is the least that reads as a different moment.
    assert stride >= frames // 4, (
        "a stride of %d moves a collided card %g s away in an %s s loop, which is not far "
        "enough to see" % (stride, stride / 24.0, _decl(tmpl, "ORBIT_SECONDS")))

    ids = [row["id"] for row in _building_rows()]
    assert len(ids) >= 8, "too few buildings in the recording to say anything about spread"

    out = _node("\n".join([
        "var BUILDINGS = {rows: %s};" % json.dumps([{"id": i} for i in ids]),
        "var ORBIT_FRAMES = %d;" % frames,
        "var ORBIT_STRIDE = %d;" % stride,
        "var ORBIT_PHASES = null;",
        _function(tmpl, "orbitHash"),
        _function(tmpl, "orbitPhases"),
        _function(tmpl, "orbitPhase"),
    ]), "({phases: %s.map(orbitPhase), again: %s.map(orbitPhase),"
        "  stranger: orbitPhase('a_building_no_stack_holds'),"
        "  strangerHash: orbitHash('a_building_no_stack_holds')})"
        % (json.dumps(ids), json.dumps(ids)))

    phases = out["phases"]
    assert out["again"] == phases, (
        "asking twice gives two answers, so a card's phase is not stable within one page")
    assert len(set(phases)) == len(phases), (
        "two buildings share a starting frame, so they pulse in step: %s"
        % sorted(p for p in phases if phases.count(p) > 1))
    assert all(0 <= p < frames for p in phases), (
        "a phase is outside the sheet's %d frames: %s" % (frames, phases))
    # AND A BUILDING THE STACK DOES NOT HOLD FALLS BACK TO ITS OWN HASH, not to zero. Zero is
    # the one value every other card is being kept away from, so falling back to it is falling
    # back onto whichever card happens to be sitting there.
    assert 0 <= out["stranger"] < frames, (
        "a building the stack does not hold gets no usable phase")
    assert out["stranger"] == out["strangerHash"], (
        "a building outside the stack is given %d rather than its own hash of %d"
        % (out["stranger"], out["strangerHash"]))


def test_the_iron_is_loaded_after_the_card_it_dresses(tmpl):
    """SPECIFICITY WOULD CARRY IT, AND ORDER IS WHAT WAS ASKED FOR.

    `.bcard.is-in-effect` is two classes against `.bcard`'s one, so it would win from anywhere
    in this stylesheet. The pack it comes from says to load it after the existing card styles,
    and a rule that holds only because of specificity is a rule that breaks the first time
    somebody writes a second two-class selector for a card.

    AND IT IS SUBSTITUTED, NOT LINKED. This page is one file. A `<link>` would point at a
    stylesheet nobody ships.

    Falsify: move the token above .bcard, or link the stylesheet instead of inlining it.
    """
    i = tmpl.index(".bcard{")
    j = tmpl.index("__ORBIT_CSS__")
    assert j > i, "the in-effect stylesheet is substituted before the card rules it follows"
    assert "<link" not in tmpl or "pilgrim-iron-orbit" not in tmpl.split("<link")[1][:200], (
        "the stylesheet is linked rather than inlined, and this page ships nothing beside it")
    assert tmpl.count("__ORBIT_CSS__") == 1, "the stylesheet is substituted more than once"


def test_the_iron_sheet_is_the_shape_of_the_card_it_is_drawn_on(geo):
    """A FRAME AND A CARD MUST BE THE SAME SHAPE OR THE IRON IS STRETCHED INTO IT.

    The keyframes position frames as twelfths and sixteenths of the card's own box, so nothing
    enforces the sheet's aspect at runtime -- a mismatch does not fail, it just looks wrong, and
    looking wrong is what gets lived with. The generator says so in a build note; this is the
    hard gate at the shipped numbers.

    Falsify: change BUILDINGS_COL_W or BUILDINGS_ROW_H without re-rendering the sheet.
    """
    gen = _load("generate_action_board_v2")
    if not gen.ORBIT_SHEET.is_file():
        pytest.skip("no iron sheet in the tree")
    from PIL import Image
    with Image.open(gen.ORBIT_SHEET) as im:
        sw, sh = im.size
    assert sw % gen.ORBIT_COLS == 0 and sh % gen.ORBIT_ROWS == 0, (
        "the sheet is %d x %d, which does not divide into %d x %d whole frames"
        % (sw, sh, gen.ORBIT_COLS, gen.ORBIT_ROWS))
    fw, fh = sw // gen.ORBIT_COLS, sh // gen.ORBIT_ROWS
    card_w, card_h = geo.BUILDINGS_COL_W, geo.BUILDINGS_ROW_H
    assert abs(fw / fh - card_w / card_h) < 1e-6, (
        "a frame is %d x %d and a card is %d x %d, so the iron is stretched to fit"
        % (fw, fh, card_w, card_h))
    assert fw % card_w == 0 and fh % card_h == 0, (
        "a frame is %d x %d against a %d x %d card, which is not a whole multiple -- the sheet "
        "is meant to be the card at an integer density" % (fw, fh, card_w, card_h))


@needs_node
def test_the_readout_measures_each_edge_against_what_actually_stops_it(geo, tmpl):
    """A WARNING THAT IS ALWAYS ON IS THE SAME AS NO WARNING.

    `over` was one comparison against the wheel's own area, which was right for exactly as long
    as the area was also the line #board cropped at. The wheel is centred on the gap between the
    duty cards now and opens 27 left of its area, so measured the old way the board reported
    itself 55 past the margin and held the tag amber before anybody had touched a slider.

    The four edges do not answer to the same thing any more. LEFT answers to the canvas, whose
    free column is empty board and is what the centring reaches into. RIGHT answers to the area,
    which stops one gap short of the building stack -- there is something standing there. TOP and
    BOTTOM answer to the area as before.

    THE TWO LEFT CASES ARE THE WHOLE POINT. An arrangement inside the free column must be silent
    and one past it must not, and a measurement that could not tell them apart would either cry
    wolf at rest or say nothing when the wheel walks off the table.

    Falsify: measure the left edge against `a.x` again, or drop the `free` term, or make the
    right edge answer to the canvas.
    """
    # THE PAGE'S OWN ARITHMETIC, sliced from the readout. A second copy here would agree with a
    # mistake in the first, which is what this file keeps relearning.
    start = tmpl.index("    var l = Math.min.apply(null, cs.map(")
    end = tmpl.index("var over = Math.max(", start)
    end = tmpl.index(";", end) + 1
    block = tmpl[start:end]
    assert tmpl.count("    var l = Math.min.apply(null, cs.map(") == 1, "the slice is not unique"
    assert "stageBox" in block, (
        "the readout no longer asks the stage how wide it is, so the left edge cannot know about "
        "the free column")

    g = geo.as_dict()
    prelude = "\n".join([
        "var GEO = %s;" % json.dumps(g),
        "var TOP_GAP = %s;" % _decl(tmpl, "TOP_GAP"),
        "var LIFT = %s;" % _decl(tmpl, "LIFT"),
        "var GRID = %s;" % json.dumps(_grid_defaults()),
        "var CITY_RISE = %s;" % _decl(tmpl, "CITY_RISE"),
        "var PLATE_DROP = %s;" % _decl(tmpl, "PLATE_DROP"),
        _function(tmpl, "plateHeight"),
        _function(tmpl, "plateHang"),
        _function(tmpl, "gridArea"),
        _function(tmpl, "gridCells"),
        "var CANVASES = %s;" % json.dumps(_canvas_check().canvases()),
        "var CANVAS_AT = -1;",
        _function(tmpl, "stageBox"),
        # The block reads `cs` and `a` out of the scope it was sliced from, so the harness binds
        # the same two names and slides the arrangement under it.
        "function over(dx, dy){",
        "  var a = gridArea();",
        "  var cs = gridCells().map(function(k){",
        "    return {x: k.x + dx, y: k.y + dy, width: k.width, height: k.height}; });",
        block,
        "  return over;",
        "}",
        # HOW FAR RIGHT THE ARRANGEMENT HAS TO GO TO RUN INTO THE STACK, WORKED OUT AND NOT TYPED.
        #
        # It was 150, with a comment explaining that the arrangement's right edge was 1087 and the
        # area's 1202, so 150 put it 35 past the area's limit and still 163 clear of the canvas.
        # Both of those numbers moved the day `cols` was tuned to -85: the right edge came in to
        # 1032 and 150 left it 20 SHORT of the limit, so the case stopped being the case and the
        # guard failed with nothing wrong.
        #
        # SO IT IS MEASURED. Just past the area's right edge, which is the only thing that can
        # tell a right edge reading the area from one reading the canvas -- and the clearance that
        # has to survive is returned and asserted below rather than left to a comment.
        "function pastStack(){",
        "  var a = gridArea();",
        "  var r = Math.max.apply(null, gridCells().map(",
        "    function(k){ return k.x + k.width; }));",
        "  return Math.ceil(a.x + a.width - r) + 35;",
        "}",
        "function clearance(){",
        "  var r = Math.max.apply(null, gridCells().map(",
        "    function(k){ return k.x + k.width; }));",
        "  return stageBox().w - (r + pastStack());",
        "}",
    ])
    free = _canvas_check().canvases()[0]["w"] - g["canvas"]["width"]
    (rest, into_column, past_column, past_stack, into_air, past_cards,
     push, room) = _node(
        prelude,
        "[over(0, 0), over(-%d, 0), over(-%d, 0), over(pastStack(), 0), over(0, -2), "
        "over(0, -20), pastStack(), clearance()]"
        % (free - 100, free + 100))

    # AND THE PUSH HAS TO BE THE AWKWARD ONE. Past the area's own limit and still inside the
    # canvas: a shift big enough to leave the canvas as well passes whichever edge the readout is
    # measuring against, and the mutation that swaps the two survives.
    assert room > 0, (
        "the push that runs the arrangement into the stack (%d) also takes it off the canvas, by "
        "%d -- so it cannot tell a right edge reading the area from one reading the canvas"
        % (push, -room))

    assert rest <= 0.5, (
        "the board reports itself %g past a limit at the opening settings, so the tag is amber "
        "before anybody has touched a slider" % rest)
    assert into_column <= 0.5, (
        "an arrangement still inside the canvas's free column is reported as %g past a limit, so "
        "the left edge is being measured against the module instead of the canvas" % into_column)
    assert past_column > 0.5, (
        "an arrangement %d past the free column is not reported at all, so the left edge has no "
        "limit rather than a further one" % 100)
    # AN AWKWARD PUSH RATHER THAN A COMFORTABLE ONE, which pastStack() above works out and the
    # clearance asserted there keeps honest. 35 past the area's own limit and still on the canvas
    # is the only shift that can tell a right edge reading the area from one reading the canvas;
    # a bigger push passes both and the mutation that swaps them survives, which it did.
    assert past_stack > 0.5, (
        "an arrangement run into the building stack is not reported, so the right edge stopped "
        "answering to the area it has to share")

    # AND THE SAME PAIR GOING UP. The wheel opens 25 into the margin between it and the cards and
    # is meant to: the bottom is pinned, so what will not fit comes off the top. The cards are
    # where that stops, and at the opening settings there is under 3 of headroom left -- which is
    # why the pair is 2 and 20 rather than anything rounder. A top measured against the area
    # would report the board's own resting state; one measured against nothing would let the
    # wheel climb into the pictures.
    assert into_air <= 0.5, (
        "the wheel is reported %g past a limit for using the margin above it, which it does at "
        "rest and is allowed to do" % into_air)
    assert past_cards > 0.5, (
        "an arrangement climbing into the duty cards is not reported, so the top edge has no "
        "limit at all")


@needs_node
def test_what_is_drawn_outside_the_canvas_is_counted_rather_than_cropped(geo, tmpl):
    """#board USED TO HIDE ITS OVERFLOW, AND HIDING IT WAS THE BUG.

    The crop was doing a real job -- a slider could put Ordination at x -12 and Construct 17 past
    the bottom and both were quietly halved -- but it stopped being safe the day the wheel was
    centred on the gap between the two duty cards instead of on its own area. The wheel now
    reaches 27px past the module's left edge ON PURPOSE, into the free column the canvas keeps
    for the player boards, and a crop there would cut off the ink the centring was for. So the
    crop is gone and a count stands in its place: louder than a crop, and it names the fault.

    THE PREDICATE IS LIFTED OUT OF drawGrid RATHER THAN WRITTEN AGAIN. A second copy of "is this
    rectangle on the canvas" would agree with a mistake in the first, which is the failure three
    other guards in this file were rewritten to stop making.

    WHAT MAKES THE OVERHANG LEGAL IS THE FREE COLUMN, and that is the half worth proving: the
    same cells, checked against a stage no wider than the module, must be counted. A predicate
    that could not tell those two stages apart would pass everything.

    Falsify: drop the `r.x < -SPARE` term, or set SPARE to 0, or stop resetting the count.
    """
    grid = _code(_function(tmpl, "drawGrid"))
    assert "CELLS_OUTSIDE = 0" in grid, (
        "drawGrid does not reset the count, so it climbs on every slider event")
    assert "overflow" not in _code(_board_rule(tmpl)), (
        "#board sets overflow again, so a misplaced wheel is cropped and the count is decoration")

    # THE PAGE'S OWN CHECK, sliced from the loop that draws. It opens the forEach itself, so the
    # harness closes it and reads the counter the page's own line incremented.
    start = tmpl.index("  var SPARE = (typeof stageBox")
    end = tmpl.index("CELLS_OUTSIDE++;", start) + len("CELLS_OUTSIDE++;")
    check = tmpl[start:end]
    assert tmpl.count("  var SPARE = (typeof stageBox") == 1, "the slice is no longer unique"
    assert "gridCells()" in check and "cellRect(c)" in check, (
        "the sliced check no longer runs over the cells drawGrid draws")

    def counted(grid):
        return _node("\n".join([
            "var GEO = %s;" % json.dumps(geo.as_dict()),
            "var TOP_GAP = %s;" % _decl(tmpl, "TOP_GAP"),
            "var LIFT = %s;" % _decl(tmpl, "LIFT"),
            "var GRID = %s;" % json.dumps(grid),
            "var CITY_RISE = %s;" % _decl(tmpl, "CITY_RISE"),
            "var PLATE_DROP = %s;" % _decl(tmpl, "PLATE_DROP"),
            _function(tmpl, "plateHeight"),
            _function(tmpl, "plateHang"),
            _function(tmpl, "gridArea"),
            _function(tmpl, "gridCells"),
            _function(tmpl, "cellRect"),
            # THE REAL STAGE, from the tool that owns the list, so the free column this test
            # turns on and off is the one the game is actually played in.
            "var CANVASES = %s;" % json.dumps(_canvas_check().canvases()),
            "var CANVAS_AT = -1;",
            _function(tmpl, "stageBox"),
            "var CELLS_OUTSIDE = 0;",
            "function count(){ CELLS_OUTSIDE = 0;\n" + check + "\n}); return CELLS_OUTSIDE; }",
        ]), "[count(), (CANVASES[0] = {w: GEO.canvas.width, h: GEO.canvas.height}, count())]")

    # AT THE SETTINGS THE BOARD OPENS ON, nothing may leave the game's canvas.
    wide, _ = counted(_grid_defaults())
    assert wide == 0, (
        "%d of the wheel's rectangles are drawn outside the game's canvas at the opening "
        "settings, which is not an overhang into the free column but ink off the table" % wide)

    # AND AN ARRANGEMENT THAT DOES OVERHANG MUST BE COUNTED ON A STAGE NO WIDER THAN THE MODULE,
    # which is the half that proves the predicate rather than the layout. Driven at an arrangement
    # chosen to overhang: the opening one came inside the module when `cols` was tuned to -85, and
    # a check with nothing to count passes whatever it is doing -- see _grid_overhanging.
    out_wide, narrow = counted(_grid_overhanging())
    assert out_wide == 0, (
        "%d rectangles leave the game's canvas with the columns pushed out, so the overhang this "
        "half relies on is already off the table and not in the free column" % out_wide)
    assert narrow, (
        "the wheel's overhang goes uncounted even on a stage no wider than the module, so the "
        "check cannot tell the free column from the edge of the table")


@needs_node
def test_the_icons_sit_inside_the_plate_that_was_sized_for_them(sweep, tmpl):
    """THE PLATE'S SIZE AND THE ICONS' PLACEMENT ARE TWO EXPRESSIONS, and they must agree.

    `plateW` comes out of the sliced block; the icons are placed by a separate line further down
    -- `left: px(ip + k * (sz + igap))` -- so the row can be sized against one arithmetic and
    drawn by another. The plate is the icon's own ground, so a row that overruns it puts a disc
    half on the plate and half on the board.

    Falsify: change the icons' `left` to `ip + k * sz`, or drop the `(nAct - 1) * igap` from the
    plate's own width.
    """
    # THE PAGE'S OWN PLACEMENT, not a second copy of it. These numbers come from `markAt`,
    # which drawGrid also calls, so the mutation that moves a mark moves what is checked here.
    assert re.search(r"var at = markAt\(P, k\);", tmpl), (
        "drawGrid no longer places its marks with markAt, so the sweep and the page are working "
        "out two different positions")
    for row in sweep:
        if row["centre"] or not row["plate"]["hasPlate"]:
            continue
        p, n = row["plate"], row["nAct"]
        border = float(_decl(tmpl, "PLATE_BORDER"))
        # THE ROW BOX, NOT THE FRAME. The frame spans the whole rectangle now, so bounding the
        # marks by it would pass on a row three times too wide -- the frame has room to spare and
        # the point of this guard is that the row and the space reserved for it agree.
        inner_w = p["rowBox"] - 2 * border
        inner_h = p["plateH"] - 2 * border
        assert len(p["marks"]) == n, (
            "%s: %d mark(s) placed for a duty with %d" % (_tag(row), len(p["marks"]), n))
        first, last = p["marks"][0], p["marks"][-1]
        assert first["left"] >= 0, (
            "%s: the first mark starts at %g, outside its own frame"
            % (_tag(row), first["left"]))
        assert last["left"] + last["w"] <= inner_w + 1e-9, (
            "%s: the last of %d mark(s) reaches %g inside a frame %g wide"
            % (_tag(row), n, last["left"] + last["w"], inner_w))
        # AND THE SAME GAP TOP AND BOTTOM, which is what the frame's height is for.
        assert abs(first["top"] - (inner_h - (first["top"] + first["h"]))) < 1e-9, (
            "%s: a mark sits %g from the top of its frame and %g from the bottom"
            % (_tag(row), first["top"], inner_h - (first["top"] + first["size"])))


def test_the_plate_lives_on_the_board_and_is_swept_with_the_grid(tmpl):
    """`.dcell` IS overflow:hidden, SO A PLATE INSIDE IT WOULD BE CLIPPED TO NOTHING.

    That is the failure this arrangement invites: the plate hangs below the cell's own bottom
    edge, so as a child of the cell it would simply not be drawn -- no error, no warning, and a
    board whose icons had all vanished. It is a child of #board instead, which costs one thing:
    removing the cells no longer removes the plates, so drawGrid has to sweep them itself or
    nine orphans accumulate on every slider event.

    Falsify: append the plate to `cell`, or sweep only `.dcell` in drawGrid.
    """
    body = _code(_function(tmpl, "drawGrid"))
    m = re.search(r'el\("div", "iplate", \{[^}]*\}\)', body)
    assert m, (
        "the plate is no longer created with `el(\"div\", \"iplate\", {...})` and no parent -- a "
        "fourth argument here would put it back inside the cell, where overflow:hidden is:\n%s"
        % body)
    # PARSED, NOT PINNED. This held the selector verbatim and broke the day the resources left
    # the plate and had to join the sweep -- a guard failing because the page learned something
    # rather than because it forgot something. What it is really asserting is that everything
    # drawGrid makes outside the cells is swept by it, so that is what it asks.
    m = re.search(r'querySelectorAll\("([^"]+)"\)', body)
    assert m, "drawGrid no longer sweeps anything before rebuilding"
    swept = {s.strip() for s in m.group(1).split(",")}
    for need in (".dcell", ".iplate", ".tmark", ".mmark"):
        assert need in swept, (
            "drawGrid does not sweep %s, which is not a child of the cells it does sweep -- so "
            "every slider event leaves one behind per duty: %s" % (need, sorted(swept)))


@needs_node
def test_every_duty_gets_the_same_frame_whatever_it_holds(sweep, tmpl):
    """TWO SIZES OF THE SAME OBJECT IN ONE ROW READS AS TWO KINDS OF THING.

    Allocation and Taxation hold a single mark each and used to get a plate 74 wide against the
    other six's 130. The frame is now the widest row ANY duty needs, and a short row is centred
    in it -- so what differs between duties is the marks, not the ground they sit on.

    THE WIDTH IS COUNTED, NOT TYPED. `mostActions()` walks the duties, so a duty gaining a third
    action widens every plate to match without anything else changing. A literal 2 here would
    leave the new mark hanging off the edge of seven frames.

    ASKED PER ARRANGEMENT NOW, NOT ACROSS THE WHOLE SWEEP. This used to collect every frame width
    in the sweep and demand there be exactly one, which worked while the frame was built to its
    contents and was therefore the same 118 at every slider setting. The frame spans its rectangle
    now, so its width changes with the sliders by design -- and a test still demanding one width
    everywhere would be failing on the feature rather than on a fault. What the claim was always
    about is two duties SIDE BY SIDE: at one setting, in one rectangle, a duty holding one mark
    gets the same frame as a duty holding two.

    Falsify: size the plate from `rowW` again, or write the full row as `2 * sz + igap`.
    """
    by_cell = {}
    for row in sweep:
        if row["centre"]:
            continue
        key = (row["gap"], row["disp"], row["size"], row["height"],
               row["cell"]["col"], row["cell"]["row"])
        by_cell.setdefault(key, {})[row["nAct"]] = row["plate"]["fullW"]
    assert by_cell, "the sweep produced no rectangles to compare"
    for key, widths in by_cell.items():
        assert len(set(widths.values())) == 1, (
            "gap %d, edge %d, size %d, height %d, cell (col %d, row %d): a duty holding one mark "
            "gets a %g-wide frame and one holding two gets %g"
            % (key + (widths[min(widths)], widths[max(widths)])))
    assert any(len(w) > 1 for w in by_cell.values()), (
        "no rectangle was measured at more than one action count, so nothing was compared")
    body = _code(_function(tmpl, "plateFor"))
    assert "mostActions()" in body, (
        "the frame is no longer built to the widest row any duty needs:\n%s" % body)
    assert not re.search(r"(?<!most)\b2 \* sz", body), (
        "the full row is written as a literal two marks, so a third action would hang off the "
        "edge of every frame:\n%s" % body)


@needs_node
def test_a_short_row_leaves_its_slot_empty_rather_than_closing_up(sweep, tmpl):
    """ONE MARK IN A FRAME BUILT FOR TWO SITS IN THE FIRST SLOT, and that is a reversal.

    It used to be centred: an inset of half the difference put Allocation's single mark in the
    middle of the span a two-mark duty fills, so the frame read as one object holding what it
    had. That was right while the frame was the only thing on the line -- and is wrong now that
    four acolytes stand over four slots. Centred, Allocation's mark would sit BETWEEN the first
    and second acolyte, with a person over each side of it.

    SO A SLOT IS A PLACE AND NOT A THING THAT HAPPENS TO BE FILLED. A duty with fewer marks
    leaves the slot empty; the frame is the same width on every tile, and every tile's people
    line up with the same four positions.

    Falsify: put the inset back, or build the frame to the marks the duty actually holds.
    """
    assert "inset" not in _code(_function(tmpl, "markAt")), (
        "the short-row centring term is back in markAt, which moves a single mark off its slot")
    seen, border = set(), float(_decl(tmpl, "PLATE_BORDER"))
    for row in sweep:
        if row["centre"] or not row["plate"]["hasPlate"]:
            continue
        p, n = row["plate"], row["nAct"]
        seen.add(n)
        # THE FIRST MARK IS ALWAYS IN THE SAME PLACE, whatever the duty holds: one padding in
        # from the frame's outer edge, which is `ip` less the border the padding box already
        # paid for.
        assert abs(p["marks"][0]["left"] - (p["ip"] - border)) < 1e-9, (
            "%s: the first of %d mark(s) sits %g from the frame's padding box, against %g"
            % (_tag(row), n, p["marks"][0]["left"], p["ip"] - border))
        # AND EVERY MARK AFTER IT IS ONE SLOT ON.
        for k in range(1, n):
            assert abs(p["marks"][k]["left"]
                       - (p["marks"][0]["left"] + k * (p["sz"] + p["g"]))) < 1e-9, (
                "%s: mark %d is not one slot past the one before it" % (_tag(row), k))
    assert seen == {1, 2}, (
        "the sweep did not cover both a short row and a full one: %s" % sorted(seen))


def test_no_rectangle_carries_a_name_any_more(tmpl):
    """THE PARCHMENTS WENT AND THE WORDS WENT WITH THEM, which was the decision, not an accident.

    `banner()` had a fallback that drew the duty's name as text whenever the art was missing --
    which is exactly what a half-finished removal would leave behind: delete the images, keep the
    function, and the board quietly grows nine serif captions nobody asked for. Both are gone,
    and this is what says so.

    THE FILES ARE NOT GONE and must not be: duty_actions/banners/ and fonts/ stay in the tree,
    recorded and guarded by tests/action_board/test_action_board_v2_banners.py, because they may
    come back and a resource deleted and re-fetched comes back as a different file.

    Falsify: put the `.dn` rule, the `banner()` function or the `__BANNERS__` token back.
    """
    # EVERY ONE OF THESE IS A CODE FORM, not a word. The template EXPLAINS the removal in a
    # comment that says "no @font-face here any more", and a guard asking for the bare word would
    # fail on the sentence describing the thing it is checking for. That has happened five times
    # on this board; `{` and `(` are what tell a rule or a function from a mention of one.
    for gone in ("__BANNERS__", "__BANNERMETA__", "__BANNERFONT__", "@font-face{",
                 "function banner(", ".ban{", ".dcell .dn{"):
        assert gone not in tmpl, (
            "the page still carries %r, so a rectangle can still end up wearing a name" % gone)
    assert BANNERS_DIR.is_dir(), (
        "the banner art has been deleted from the tree; it is meant to stay, unused and recorded")
    assert any(BANNERS_DIR.glob("*.webp")), "duty_actions/banners/ has no art left in it"


@needs_node
def test_a_duty_plate_keeps_the_same_margin_as_a_control_mark(sweep, tmpl, geo):
    """TWO FRAMES ROUND THE SAME 50px EMBLEMS SHOULD NOT KEEP TWO DIFFERENT MARGINS.

    The plate used the ribbon's `pad` -- 12, what a tile kept around its marks when the marks
    were on tiles -- against the 6 the Map and Hire controls keep. The duty plates read as a
    looser kind of object than the controls rather than as the same kind in another place.

    THE NUMBER IS READ FROM THE CONTROLS, NOT COPIED. `GEO.marks.pad` is what `.mark::before`
    is inset by, so the two cannot be tuned apart -- and a control column that retightens takes
    the duty plates with it.

    THE HEIGHT FOLLOWS FROM IT, which is the other half of what was asked: emblem plus margin
    either side is 62, the same as a control's frame, and geometry publishes that box so the two
    are held against each other here rather than against a number typed in this file.

    Falsify: put `GEO.ribbon.pad` back in plateFor.
    """
    g = geo.as_dict()
    pad = g["marks"]["pad"]
    seal = g["ribbon"]["seal"]
    # AGAINST THE CONSTANT, NOT A PUBLISHED RECT. This read a mark's own box out of the payload
    # until geometry stopped placing the column -- the page divides the row itself now -- so the
    # sanity check is the box geometry still defines rather than one it used to hand out.
    box = {"height": geo.CONTROL_BOX}
    assert box["height"] == seal + 2 * pad, (
        "a control's own published box is %g tall round a %g emblem with %g of margin, so this "
        "test's idea of 'the same' is wrong before it starts"
        % (box["height"], seal, pad))

    body = _code(_function(tmpl, "plateFor"))
    assert "GEO.marks.pad" in body, (
        "the plate's margin is no longer the controls' own number:\n%s" % body)
    assert "GEO.ribbon.pad" not in body, (
        "the plate is back on the ribbon's padding, which is twice the controls':\n%s" % body)

    for row in sweep:
        if row["centre"]:
            continue
        p = row["plate"]
        assert p["ip"] == pad, (
            "%s: the plate keeps %g of margin and a control mark keeps %g"
            % (_tag(row), p["ip"], pad))
        assert p["fullH"] == box["height"], (
            "%s: the plate is %g tall and a control's frame is %g"
            % (_tag(row), p["fullH"], box["height"]))


# ---------------------------------------------------------------- where the acolytes stand


@needs_node
def test_the_figures_row_always_has_somewhere_to_stand(sweep):
    """A NEGATIVE SPAN DRAWS NOBODY, SILENTLY, and a board with four empty duties looks exactly
    like a board with no acolytes on it.

    `drawFigures` divides `figRight - figLeft` into slots and returns early when a figure comes
    out under three pixels. That early return is right -- a hood of two pixels is a smudge -- and
    it is also the one place where a geometry error turns into an ABSENCE rather than a mess.
    Nothing downstream can tell the two apart, so the span is checked where it is set, which is
    here.

    Falsify: swap `figLeft` and `figRight`, or drop the `CELL_BORDER` from either.
    """
    for row in sweep:
        if row["centre"]:
            continue
        p, r = row["plate"], row["r"]
        assert p["figRight"] > p["figLeft"], (
            "%s: the row runs from %g to %g, which is backwards or nothing"
            % (_tag(row), p["figLeft"], p["figRight"]))
        assert p["figLeft"] >= r["x"], (
            "%s: the row starts at %g, left of the rectangle's own %g"
            % (_tag(row), p["figLeft"], r["x"]))
        assert p["figRight"] <= r["x"] + r["width"], (
            "%s: the row ends at %g and the rectangle ends at %g"
            % (_tag(row), p["figRight"], r["x"] + r["width"]))


@needs_node
def test_the_row_is_the_whole_rectangle_and_is_margined_evenly(sweep, tmpl):
    """THE ROW IS THE ROOM NOW, because there is nothing left in the rectangle to share it with.

    It ran from the banner's left edge to the plate's while both were in there -- half the width,
    and the alignment was the brief. Both have gone, so the row takes the whole rectangle less one
    margin at each end. The failure to guard against is asymmetry: a row that keeps the old
    right-hand expression would end where a plate that is no longer there used to start, which
    leaves the acolytes bunched to the left in a rectangle with space to spare on the right. That
    looks like a design decision.

    The row is placed against the cell's PADDING box, which is why the border is in both terms and
    is the one that is easy to lose on one side only.

    Falsify: drop the `mg` from `r.figLeft`, or the `- mg` from `r.figRight`.
    """
    border = float(_decl(tmpl, "CELL_BORDER"))
    for row in sweep:
        if row["centre"]:
            continue
        p, r = row["plate"], row["r"]
        want_l = r["x"] + border + p["mg"]
        want_r = r["x"] + border + p["innerW"] - p["mg"]
        assert abs(p["figLeft"] - want_l) < 1e-9, (
            "%s: the row starts at %g and one margin inside the rectangle is %g"
            % (_tag(row), p["figLeft"], want_l))
        assert abs(p["figRight"] - want_r) < 1e-9, (
            "%s: the row ends at %g and one margin inside the far edge is %g"
            % (_tag(row), p["figRight"], want_r))
        left = p["figLeft"] - (r["x"] + border)
        right = (r["x"] + border + p["innerW"]) - p["figRight"]
        assert abs(left - right) < 1e-9, (
            "%s: the row keeps %g at one end and %g at the other" % (_tag(row), left, right))


def test_the_row_is_divided_into_as_many_slots_as_there_are_players(tmpl, geo, hood):
    """FOUR IS WRITTEN INTO THE DIVISOR, so a fifth player would be drawn off the end of the row.

    `drawFigures` sizes a figure as span / (4 + 3 * HOOD.gap) and then puts seat j at
    `figLeft + j * (fw + gap)`. Both 4s are literals and neither counts anything. Seat the board
    for five and the fifth pile is drawn past the plate's left edge, over the icons, with nothing
    raised -- and the loop walks `HOOD.order` while the counts come from geometry's PLAYERS, so
    all three numbers have to be the same one.

    Falsify: add a fifth player to geometry's PLAYERS, or a fifth seat to hood's SEAT_ORDER.
    """
    m = re.search(r"\(r\.figRight - r\.figLeft\)\s*/\s*\((\d+)\s*\+\s*(\d+)\s*\*\s*HOOD\.gap\)",
                  tmpl)
    assert m, "the figure width is no longer span / (n + (n - 1) * HOOD.gap)"
    slots, gaps = int(m.group(1)), int(m.group(2))
    assert gaps == slots - 1, "the row divides into %d slots but allows %d gaps" % (slots, gaps)
    assert slots == len(hood.SEAT_ORDER), (
        "the row has %d slots and the hood table has %d seats (%s)"
        % (slots, len(hood.SEAT_ORDER), ", ".join(hood.SEAT_ORDER)))
    assert slots == len(geo.PLAYERS), (
        "the row has %d slots and the board has %d players" % (slots, len(geo.PLAYERS)))


def test_the_piles_are_keyed_by_who_is_in_the_column_and_not_by_a_colour(tmpl):
    """KEYING THEM BY THE HOOD'S NAMES FOUND NOTHING AND DREW NOBODY, which is the bug this is for.

    S.occupancy holds player ids -- p1..p4 -- and the figure's own table is keyed
    sage/pewter/plum/bone. The count has to go through the player id to get from one to the
    other. When it did not, it returned zeros for every rectangle and the board drew an empty
    grid, with no error and nothing in the console: a board with four empty duties is a legal
    board.

    THE COLUMNS ARE NOT THE FOUR SEATS ANY MORE, which is why this goes through columnsNow().
    At a short table the last column is the dummies', whose count comes from the published seed
    rather than from the occupancy -- there is no player id to look up, and looking one up would
    find nothing and draw the neutral column empty, which is the same silent failure one object
    along.

    THE COUNT AT j AND THE COLOUR AT j MUST BE THE SAME COLUMN, which is the other half: the
    placement loop walks the same list in the same order, so the two cannot drift.

    Falsify: key the counts by HOOD.order, read the dummies out of the occupancy, or walk a
    different list in the placement loop than in the count.
    """
    body = _function(tmpl, "countsFor")
    assert "S.occupancy" in body, "countsFor no longer reads the board's occupancy"
    assert "columnsNow()" in body, (
        "countsFor no longer asks who is in each column, so the piles are keyed by something "
        "that is not a column:\n%s" % body)
    assert "by[c.who]" in body, (
        "a player's pile is no longer counted by his own id:\n%s" % body)
    assert "dummiesAt(slug)" in body, (
        "the neutral column is counted out of the occupancy, where it is not:\n%s" % body)
    assert "HOOD.order" not in body, (
        "countsFor reads the hood's order, which answers who the PLAYERS are:\n%s" % body)
    assert "columnsNow().forEach(function(col, j)" in tmpl, (
        "the placement loop no longer walks the same columns as the count, so the count at "
        "index j and the colour at index j may be different people")


@needs_node
def test_a_short_table_grows_one_neutral_column_and_never_a_fifth(tmpl, gen):
    """THE DUMMIES ARE ONE COLUMN FOR TWO GROUPS, AND THAT IS WHY THE ROW NEVER NEEDS A FIFTH.

    Below four players the rules put two neutral groups on the duty tiles -- three tiles each at
    two players, two each at three. Drawn as two columns that would be five at three players,
    against a row with four places and no room to shrink into. They are one column because they
    never share a tile: each group is seeded as a contiguous block and moves its rearmost to the
    first tile free FOR ITSELF, which for a contiguous block is the one after its foremost, so
    both advance a tile a season and the half-ring between them never closes.

    SO THE COUNTS ARE THREE, FOUR AND FOUR. Two players and a neutral column, three and a
    neutral column, four and none -- and the four slots the line already has cover all of it.

    THE FIRST N SLOTS, with the neutral column last. Slots one and two are exactly over the two
    duty marks; slot three is the merchant's and carries no icon, and slot four stopped being
    over the resource when the resource was centred in its frame. The alignment worth keeping is
    on the left, so the columns start there and the dummies take the slot furthest from it.

    Falsify: give the two groups a column each, re-centre the row on the count, or put the
    neutral column anywhere but last.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    players = [p["id"] for p in gen.G.as_dict()["players"]]
    hood = _hood_of(gen)
    pre = "\n".join([
        "var GEO = %s;" % json.dumps({"players": [{"id": i} for i in players],
                                      "duties": [{"slug": s} for s, _n, _d in gen.G.DUTIES]}),
        "var HOOD = %s;" % json.dumps({"order": hood["order"], "dummy": hood["dummy"]}),
        "var DUMMY = %s;" % json.dumps(gen.dummy_seed()),
        "var S = {players: 4};",
        _function(tmpl, "columnsNow"),
        _function(tmpl, "dummiesAt"),
    ])
    for count in (2, 3, 4):
        cols = _node(pre, "(function(){ S.players = %d; return columnsNow(); })()" % count)
        want = count + (1 if count < 4 else 0)
        assert len(cols) == want, (
            "%d players gives %d columns, not %d: %s" % (count, len(cols), want, cols))
        assert len(cols) <= len(hood["order"]), (
            "%d players wants %d columns against a line with %d places"
            % (count, len(cols), len(hood["order"])))
        # THE PLAYERS FIRST, IN THEIR OWN ORDER, EACH IN HIS OWN SLOT.
        for i in range(count):
            assert cols[i]["who"] == players[i], (
                "%d players: slot %d belongs to %s and not to %s"
                % (count, i + 1, cols[i]["who"], players[i]))
            assert cols[i]["swatch"] == hood["order"][i], (
                "%d players: slot %d is drawn in %s and not in %s"
                % (count, i + 1, cols[i]["swatch"], hood["order"][i]))
        # AND THE NEUTRAL ONE LAST, OR NOT AT ALL.
        if count < 4:
            assert cols[-1]["who"] == hood["dummy"], (
                "%d players: the last column is %s, not the dummies'" % (count, cols[-1]["who"]))
            assert cols[-1]["swatch"] == hood["dummy"], (
                "%d players: the neutral column is drawn in a player's colour")
        else:
            assert all(c["who"] != hood["dummy"] for c in cols), (
                "a full table has a neutral column, which the rules do not seed")

    # AND NEVER MORE THAN ONE ON A TILE, which is what the single column rests on.
    # A MAP OF FACES NOW, NOT A VECTOR OVER THE DUTIES -- which is what stopped the neutral groups
    # following a duty around the ring once the duties were dealt onto it. max() over a dict walks
    # its KEYS, so these two read .values() or they compare a face name with a number.
    for count, v in sorted(gen.dummy_seed().items()):
        assert set(v) <= set(gen.G.COMPASS), (
            "the %s-player seed names %s, which is not a tile" % (count, sorted(set(v) - set(gen.G.COMPASS))))
        assert max(v.values(), default=0) <= 1, (
            "the %s-player seed stacks dummies: %s" % (count, v))
        per = gen.DUMMY_PER_GROUP[int(count)]
        assert sum(v.values()) == 2 * per, (
            "the %s-player seed puts %d dummies out, not two groups of %d"
            % (count, sum(v.values()), per))

    # THE CITY NEVER HAS ONE. A dummy is never recalled anywhere, and the seed is published over
    # the eight duties, so this falls out rather than being a case -- which is worth asserting,
    # because "it falls out" is exactly what stops being true when the lookup changes.
    for count in (2, 3, 4):
        got = _node(pre, '(function(){ S.players = %d; return dummiesAt("city"); })()' % count)
        assert got == 0, "%d players puts %d dummies in the City" % (count, got)


def test_the_dummies_colour_is_not_a_players(tmpl, gen):
    """A NEUTRAL PIECE MUST NOT READ AS A PLAYER, which is the whole of the colour decision.

    `bone` is already a light grey and it is player four's. The two never appear together --
    dummies exist only at two and three players -- so the clash is not literal; but a neutral
    piece in a colour the eye has learned to read as a PLAYER is a piece you have to think
    about. Dark grey reads as not-yours at a glance, and the figure's own ink outline and face
    keep it off the board's black.

    IT IS OUT OF SEAT_SWATCH AND SEAT_ORDER ON PURPOSE. Those two answer "who are the players",
    and every loop that walks them means exactly that; a fifth entry would quietly make the
    dummies a fifth seat everywhere the order is iterated.

    AND IT IS SHADED BY THE SAME RULE a seat's colour is, because a neutral acolyte is drawn by
    exactly the drawing a player's is.

    Falsify: give the dummies a seat's colour, add them to the seat order, or leave them out of
    the shade table.
    """
    hood = _hood_of(gen)
    key = hood["dummy"]
    assert key not in hood["order"], (
        "the dummies are in the seat order, which makes them a fifth player to every loop")
    assert key in hood["swatch"], "the dummies have no colour to be drawn in"
    seats = {hood["swatch"][k] for k in hood["order"]}
    assert hood["swatch"][key] not in seats, (
        "the dummies are drawn in %s, which is a player's colour" % hood["swatch"][key])
    if "shadeOf" in hood:
        assert key in hood["shadeOf"], (
            "the dummies have no shadow, so the drawing's shaded layer falls back to its robe")


def test_no_rectangle_is_sized_by_another_rectangles_pile(tmpl):
    """ONE FIGURE SIZE FOR THE BOARD, AND IT IS NOT THE DEEPEST PILE THAT SETS IT.

    It was: `tallest` was found across all nine rectangles and every cell was then capped to
    hold a pile that deep. The intent is right -- one size, so the row of piles the eye compares
    stays comparable -- and the method made every cell pay for the worst one. Ten in the City
    took every figure on every duty tile down to 41.75, sizing eight rectangles to hold a pile
    none of them can have. The City is where this bites, because it is both the deepest cell and
    the only one with depth of its own.

    SO THE SIZE IS THE PLATE AND THE ROW, both facts about the drawing rather than about
    anybody's turn, and a cell that cannot hold its pile counts the rest instead of shrinking
    the board. The City is still in the list -- it is drawn from it -- it simply no longer
    reaches the other eight.

    Falsify: bring `tallest` back, or drop the City from the list of rectangles.
    """
    body = _function(tmpl, "drawFigures")
    assert 'CELLS.push("city")' in body, (
        "the City is not in drawFigures' list of rectangles, so it is not drawn at all")
    assert "tallest" not in _code(body), (
        "a pile somewhere on the board is sizing the figures again:\n%s"
        % "\n".join(ln for ln in _code(body).split("\n") if "tallest" in ln))
    assert re.search(r"fw = Math\.min\(fw, w\);", _code(body)), (
        "the figure size is no longer just the plate and the row:\n%s" % _code(body))


@needs_node
def test_the_city_is_taller_than_a_duty_tile_by_a_fixed_rise(sweep, tmpl):
    """THE ONE RECTANGLE WHOSE DEPTH IS NOT A FUNCTION OF THE OTHERS.

    The eight duties hold what a turn puts on them. The City is where a duty action SENDS them
    -- the rules recall every acolyte on a tile to the middle when it is used -- so it is the
    cell that has to be deep, and the only one. At the opening settings a duty tile holds seven
    acolytes at full size and the City holds ten.

    A RISE AND NOT A HEIGHT. 240 typed in would stop meaning anything the moment the size or
    height slider moved: at the small end a City taller than the board, at the large end a City
    shorter than the tiles around it. Fifty more than whatever a tile is keeps the relationship
    the drawing is about, and it is what the room allows -- the lowest ink above the middle cell
    is the top-middle tile's icon plates, 57 above the City's top at the opening settings.

    UPWARD, FROM THE SAME BOTTOM, exactly like the height slider: the line the City's people
    stand on is still the middle row's line.

    Falsify: scale the rise with a slider, give it to another cell, or grow the City downward.
    """
    rise = float(_decl_tmpl("CITY_RISE"))
    assert rise > 0, "the City is no longer given any depth of its own"

    seen = 0
    for key, a in _arrangements(sweep).items():
        at = {(c["col"], c["row"]): c for c in a["cells"]}
        tag = "gap %d, edge %d, size %d, height %d, cols %d" % key
        city, above, left = at[(1, 1)], at[(1, 0)], at[(0, 1)]

        # TALLER THAN THE CELLS EITHER SIDE OF IT, BY THE RISE AND BY NOTHING ELSE. The left and
        # right cells share its row, so they share its `extra` and its `rh`; the difference
        # between them is the whole of what the rise does.
        assert abs((city["height"] - left["height"]) - rise) < 1e-9, (
            "%s: the City is %g taller than the cell beside it, not %g"
            % (tag, city["height"] - left["height"], rise))

        # AND ITS FEET HAVE NOT MOVED. `bottom` is what the plate, the figure line and the
        # wheel's balance all hang off, and the rise must not reach any of them.
        assert abs(city["bottom"] - left["bottom"]) < 1e-9, (
            "%s: the City's bottom edge is at %g against %g for the cell beside it"
            % (tag, city["bottom"], left["bottom"]))
        assert abs((city["bottom"] - city["height"]) - (city["y"])) < 1e-9, (
            "%s: the City's own top and height do not agree with its bottom" % tag)

        # NOBODY ELSE GETS IT. Eight rectangles, one rise.
        for pos, c in at.items():
            if pos == (1, 1):
                continue
            assert abs(c["height"] - left["height"]) < 1e-9, (
                "%s: the cell at %s is %g tall against %g for the rest of the ring"
                % (tag, pos, c["height"], left["height"]))
        seen += 1
        _ = above
    assert seen, "the sweep produced no arrangements to measure"


@needs_node
def test_the_mist_is_drawn_to_the_tiles_shape_and_not_the_cells(sweep, tmpl):
    """object-fit:cover CROPS TO THE BOX IT IS GIVEN, so the box's shape IS the drawing.

    The smoke is one 192 x 128 clip filling its cell. A cell of another shape is a different
    crop of the same film -- and when the City was given 50 of headroom its box went from
    267 x 186 to 267 x 236, so cover scaled the clip up 27% to reach the height and took 87px
    off each side. The haze's soft falloff went outside the element and what was left was a
    hard-edged rectangle of smoke in the middle of the wheel. Reported from a screenshot; it is
    invisible in any numbers except these.

    THE RISE IS HEADROOM, NOT GROUND. It was given to the City so a deeper pile has somewhere
    to go, and nothing about the weather changed. So the mist takes the cell less its rise,
    which on the eight duties is the whole cell and on the City is a tile's own shape -- one
    clip cropped one way on all nine.

    Falsify: drop the inset from `.smoke`, stop publishing `--rise` on the cell, or give the
    rise to the mist by making it part of the tile.
    """
    rule = _rule(tmpl, ".smoke")
    assert rule.get("top") == "var(--rise,0px)", (
        "the mist no longer starts below the cell's headroom: %s" % rule)
    assert rule.get("height") == "calc(100% - var(--rise,0px))", (
        "the mist still takes the whole cell, so a cell with headroom crops the clip "
        "differently from its neighbours: %s" % rule)
    assert rule.get("object-fit") == "cover", (
        "the mist is no longer cover-cropped, which is what makes the box's shape matter")

    grid = _code(_function(tmpl, "drawGrid"))
    assert 'cell.style.setProperty("--rise", px(c.rise))' in grid, (
        "the cell does not tell the mist how much of it is headroom:\n%s"
        % "\n".join(ln for ln in grid.split("\n") if "rise" in ln))

    # AND THE SHAPE COMES OUT THE SAME ON ALL NINE, at every setting of the sliders. This is the
    # claim the two above are the mechanism for, and it is the one that would have caught it.
    for key, a in _arrangements(sweep).items():
        tag = "gap %d, edge %d, size %d, height %d, cols %d" % key
        shapes = {}
        for c in a["cells"]:
            mist = round(c["height"] - c.get("rise", 0), 9)
            shapes.setdefault((round(c["width"], 9), mist), []).append((c["col"], c["row"]))
        assert len(shapes) == 1, (
            "%s: the mist is drawn at %d different shapes across the nine rectangles: %s"
            % (tag, len(shapes), {k: v for k, v in shapes.items()}))


@needs_node
def test_a_rectangle_holds_what_it_holds_and_the_city_holds_more(tmpl, geo):
    """HOW MANY FIT IS A PROPERTY OF THE RECTANGLE, asked without anybody standing in it.

    The pile stands on the inner bottom edge and rises by `step` of a figure each time, so the
    first costs its whole height and every one after it costs the step. Nothing in pileFits
    looks at the occupancy, which is what lets a guard drive it and what lets the City be given
    its own height and simply hold more.

    THE NUMBERS AT THE OPENING SETTINGS are seven on a duty tile and ten in the City, and they
    are asserted as the arithmetic rather than as the pair: a board that reached them by some
    other route would be two numbers that happen to agree today.

    Falsify: take a clearance off the inner height, count the first figure at the step, or let
    the City use a duty tile's rectangle.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    pre = "\n".join([
        "var CELL_BORDER = %s;" % _decl(tmpl, "CELL_BORDER"),
        "var HOOD = %s;" % json.dumps({"h": 1.2037, "step": 0.3}),
        _function(tmpl, "pileFits"),
    ])
    fh = 62.0

    def fits(h):
        return _node(pre, "pileFits({height: %r}, %r)" % (h, fh))

    border = float(_decl(tmpl, "CELL_BORDER"))
    step = 0.3

    def want(h):
        return 1 + int(((h - 2 * border) / fh - 1) / step + 1e-9)

    for h in (120.0, 190.0, 240.0, 300.0, 420.0):
        assert fits(h) == want(h), (
            "a rectangle %g tall holds %d where the step gives %d" % (h, fits(h), want(h)))

    # THE TWO THE BOARD ACTUALLY DRAWS, at the shipped rectangle and the shipped figure.
    assert fits(190.0) == 7, "a duty tile no longer holds seven at full size"
    assert fits(190.0 + float(_decl_tmpl("CITY_RISE"))) == 10, (
        "the City no longer holds ten at full size")

    # AND ONE, ALWAYS. A rectangle too short for a figure is a board the sliders can reach, and
    # the honest drawing of one acolyte there is one acolyte overflowing his box -- not an empty
    # tile, and not a count with nothing to say whose it is.
    assert fits(10.0) == 1, "a rectangle too short for a figure holds nobody at all"


def test_a_pile_deeper_than_its_rectangle_is_counted_rather_than_drawn(tmpl):
    """THE TAG TAKES THE TOP FIGURE'S PLACE, and it is not a label above the pile.

    A full pile reaches the inner top edge -- that is what full means -- so at the moment a tag
    is needed there are 12 pixels of room above a duty tile's pile and 7 above the City's, and
    anything legible in either would be sitting on the hood below. Standing it where the last
    figure would have stood costs exactly one figure of room, which by construction exists, and
    leaves the column's silhouette and its feet where they were.

    SO THE COUNT INCLUDES THE ONE IT REPLACED. Seven fit and you have nine: six are drawn and
    the tag says three, because three of yours are not on the board. A tag reading `n - fits`
    would say two and be a lie by one every time.

    IT IS THE SEAT'S OWN COLOUR, which is the only thing saying whose pile it belongs to -- and
    it is nudged with the row it stands on, because a tag that ignored the lean would break the
    zigzag at exactly the point the eye is counting.

    AND IT IS SWEPT WITH THE FIGURES. The tags are siblings of `.fig` rather than children, so a
    rebuild that cleared only `.fig` would leave one behind -- and a stale tag is a count of a
    pile that is no longer there, which is worse than no count at all.

    Falsify: count `n - fits`, drop the lean from the tag, hide it above the pile, or sweep
    `.fig` alone.
    """
    body = _code(_function(tmpl, "drawFigures"))
    assert "var tag = n > fits ? n - fits + 1 : 0;" in body, (
        "the overflow count is not the figures that are missing plus the one it replaced:\n%s"
        % "\n".join(ln for ln in body.split("\n") if "tag" in ln))
    assert "var shown = tag ? fits - 1 : n;" in body, (
        "a tagged pile does not give up a figure to stand the tag on:\n%s" % body)
    assert re.search(r"for \(var i = 0; i < shown; i\+\+\)", body), (
        "the pile is still drawn to its full count, so the tag and the figures disagree")
    assert re.search(r'var tside = \(shown % 2\) \? lean : 0;', body), (
        "the tag does not take the lean of the row it stands on")
    assert "HOOD.swatch[seat]" in body.split("var tag =")[1], (
        "the tag is not drawn in the seat's own colour, so it says how many but not whose")
    m = re.search(r'querySelectorAll\("([^"]+)"\)', body)
    swept = [part.strip() for part in (m.group(1) if m else "").split(",")]
    assert ".fig" in swept and ".ftag" in swept, (
        "the tags are not swept with the figures, so a stale count survives a rebuild: %s" % swept)
    # AND THE HAND'S OWN PARTS ARE NOT SWEPT HERE ANY MORE, because they are not drawn here.
    # `.hline` and `.hcap` belonged to this pass while the hand stood in the column beside the
    # wheel; they are the frame's now, and the frame is rebuilt whole on every call rather than
    # swept. Sweeping them from the board would be this pass reaching into a box it does not own
    # -- harmless today, because the frame redraws immediately afterwards, and exactly the kind
    # of ordering that stops being harmless the first time it does not.
    for part in (".hline", ".hcap"):
        assert part not in swept, (
            "%s is swept with the board's figures, but it is drawn inside the building frame "
            "and the frame rebuilds itself: %s" % (part, swept))

    # AND THE RULE IS NOT WRITTEN TWICE. `fits` is asked of the rectangle once per cell, not
    # once per seat -- four seats asking separately is four chances for them to disagree.
    assert body.count("pileFits(") == 1, (
        "pileFits is called %d times in drawFigures" % body.count("pileFits("))


def test_the_city_keeps_a_figure_row_of_its_own(tmpl):
    """THE CITY HOLDS PEOPLE LIKE ANY DUTY DOES; it simply has no icon plate.

    `drawFigures` walks GRIDPOS and reads `figLeft`/`figRight` off whatever it finds, so the City
    is drawn only because its own branch registers those two numbers before returning. That branch
    returns EARLY -- before the plate arithmetic every other rectangle runs -- so if it stopped
    setting them the City's figures would be placed at `undefined`, which is NaN, which is a
    figure that is simply not on the page. No error, and eight rectangles still full.

    Falsify: delete `GRIDPOS.city = r` or either of the City's own figLeft/figRight lines.
    """
    body = _function(tmpl, "drawGrid")
    i = body.index("if (c.centre){")
    j = body.index("var ring = -1;")
    centre = body[i:j]
    for want in ("r.figLeft", "r.figRight", "GRIDPOS.city = r"):
        assert want in centre, (
            "the City's branch no longer sets %s, so it is registered without everything "
            "drawFigures reads off it" % want)
    assert "iplate" not in centre, (
        "the City's branch now draws a plate; it has no actions to put on one, and the missing "
        "plate is part of what separates it from its eight neighbours")


@needs_node
def test_an_acolyte_is_as_tall_as_the_plate_below_his_rectangle(tmpl):
    """ONE HEIGHT FOR THE TWO OBJECTS A DUTY IS READ BY, which is what was asked for.

    The plates are sized in drawGrid and the figures in drawFigures, two passes with nothing
    between them, so the height has to travel. Re-deriving it in the second pass would be the
    same arithmetic written twice -- and the failure that produces is a figure ALMOST the height
    of the plate beside it, which nobody finds by looking.

    IT IS THE HEIGHT THE PLATE WOULD HAVE, captured before a plate that will not fit is zeroed.
    A board whose bottom row lost its icons must not draw its people to match a plate of nothing.

    Falsify: read PLATE_H after the `if (!hasPlate)` line, or set `fw` from the row again.
    """
    plate = _code(_function(tmpl, "drawGrid"))
    take = plate.index("PLATE_H = Math.max(PLATE_H, plateH)")
    zero = plate.index("if (!hasPlate)")
    assert take < zero, (
        "PLATE_H is taken after a refused plate has been zeroed, so a board that lost its icons "
        "would size its acolytes against nothing")
    figures = _code(_function(tmpl, "drawFigures"))
    assert re.search(r"var fw = PLATE_H / HOOD\.h", figures), (
        "drawFigures no longer asks for the plate's height:\n%s" % figures)
    assert "fw = Math.min(fw, w);" in figures, (
        "the plate's height is no longer held against the row, so a narrow rectangle can no "
        "longer shrink its people")
    grid = _code(_function(tmpl, "drawGrid"))
    assert "PLATE_H = 0" in grid, (
        "drawGrid does not reset PLATE_H, so the tallest plate of any earlier arrangement keeps "
        "sizing the figures after the sliders have moved")


def test_the_figure_row_is_centred_in_its_rectangle(tmpl):
    """THE SLACK IS SPLIT, because sized by the plate the row no longer fills the room.

    While the figures were sized BY the row they filled it exactly and there was nothing to
    centre. Sized by the plate they come out narrower -- 291 of 380 at the opening settings --
    and left anchored the group would read as people pushed against an edge, with the icon plate
    centred underneath disagreeing with them.

    THE SLACK MUST BE MEASURED AGAINST THE ROW BEING DRAWN. This used to be put as "the row's
    width and the width that would fill the row are one expression" -- `(4 + 3 * HOOD.gap)`
    appearing in the cap and again in the slack -- and that held while the cap was the only
    thing deciding either. It stopped holding when two sliders arrived that move the drawn row
    without moving the cap: `folk` scales the figures past what fits, and `apart` opens the gaps.
    Measured against the cap's width the row would now be centred against a width it does not
    have, which looks like a small, consistent lean that gets worse as either is dragged.

    SO THE TWO THINGS THAT HAVE TO AGREE ARE THE SLACK AND THE STEP. Placement walks j from 0 to
    3 by `fw + gap`, so the row really occupies four figures and three gaps; the slack has to
    subtract exactly that, out of the same two variables.

    Falsify: drop the `/ 2`, subtract the cap's width instead of the drawn one, or step by
    something other than what the slack was measured with.
    """
    body = _code(_function(tmpl, "drawFigures"))
    assert re.search(r"var slack = \(r\.figRight - r\.figLeft\) - \(fw \* 4 \+ gap \* 3\);",
                     body), \
        "the row's slack is no longer the span less four figures and three gaps:\n%s" % body
    # THE FALLBACK, WHICH IS NOW THE CITY'S. The eight duties stand their people over the slots
    # on the line below them; the City has no line, so it keeps the even spread -- and the spread
    # is still centred, for the reason this whole guard exists.
    assert re.search(r"x = r\.figLeft \+ slack / 2 \+ j \* \(fw \+ gap\);", body), (
        "the row is no longer placed at half the slack, so it is not centred:\n%s" % body)
    assert re.search(r"if \(r\.seats && r\.seats\[j\] != null\)", body), (
        "the figures no longer stand over the duty line's slots, so the spread below is the "
        "only rule left and nothing lines up with anything:\n%s" % body)
    assert "fw * (4 + 3 * HOOD.gap)" not in body, (
        "the slack is measured against the width that would FIT rather than the width being "
        "DRAWN. Those are the same number only while no slider has moved the figures.")


@needs_node
def test_the_plate_height_is_a_ceiling_the_figures_never_pass(sweep, geo, hood):
    """A TARGET, NOT A GUARANTEE -- and at the board's own defaults it is not reached.

    The plate's height is what the figures ask for; the row's width and the deepest pile are
    still what makes a figure impossible, and on a narrow rectangle the row wins and the
    acolytes come out SHORTER than the plate. That is correct, and at the opening settings it is
    what happens: gap 120, edge 60, size 62 gives a 168 x 84 rectangle whose plate is 56 tall,
    while the row allows a figure only 29.7 wide against the 46.7 the plate asks for. The plate
    does not start setting the size until size 118 at that gap and edge; at gap 20, edge 40 it
    takes over at 91, and at gap 0, edge 0 at 82.

    So what holds everywhere is the one-directional claim: a figure is never TALLER than the
    plate below its rectangle. Dropping the plate from `Math.min(fw, w, cap)` breaks it at the
    wide settings, where the row would otherwise allow more.

    Falsify: drop the `fw` term from `Math.min(fw, w, cap)` in drawFigures.
    """
    h = hood.as_dict()["h"]
    slots = 4 + 3 * hood.as_dict()["gap"]
    d = _grid_defaults()
    defaults = (d["gap"], d["disp"], d["size"], d["height"], d["cols"])

    def wants_vs_allows(row):
        """What the plate asks of a figure's width, and what the row leaves for one."""
        p = row["plate"]
        return p["fullH"] / h, (p["figRight"] - p["figLeft"]) / slots

    # AT THE BOARD'S OWN DEFAULTS THE TWO AGREE, which is what replaced a claim that has now
    # flipped twice in a day. It used to be that the row was the tighter of the two and the
    # acolytes came out shorter than their plate; widening the wheel to the Take Tithe box made
    # the plate the tighter one; opening the size slider at 100 instead of 110 brought the row
    # back to within a fifth of a pixel of it. Which of them wins at the opening settings is not
    # a property of this board -- it is where three sliders happen to sit -- so what is pinned is
    # that they agree, and that a figure is the smaller of the two whichever that is.
    at_default = [r for r in sweep if not r["centre"] and r["plate"]["hasPlate"]
                  and (r["gap"], r["disp"], r["size"], r["height"],
                       r["cols"]) == defaults]
    assert at_default, "the sweep does not cover the opening defaults"
    for row in at_default:
        wants, allows = wants_vs_allows(row)
        assert abs(allows - wants) < 1.0, (
            "%s: the plate asks for a %g-wide figure and the row allows %g. They are a pixel "
            "apart at the settings the board opens on, and were tuned to be; if that is no "
            "longer wanted this guard is the place to say so."
            % (_tag(row), wants, allows))

    # AND IT IS REACHED SOMEWHERE, or asking for it is decoration.
    reached = [r for r in sweep if not r["centre"] and r["plate"]["hasPlate"]
               and wants_vs_allows(r)[0] <= wants_vs_allows(r)[1]]
    assert reached, (
        "the row is narrower than the plate at every setting in the sweep, so the acolytes are "
        "never the plate's height and the term in `Math.min(fw, w, cap)` does nothing")


# ---------------------------------------------------------------- the copied figure


def test_the_hood_has_not_drifted_from_the_tree_it_was_copied_from(hood):
    """A COPY WITH NOTHING WATCHING IT IS THE PRICE OF NOT READING ACROSS AT BUILD TIME.

    board_v2 copies the hood rather than importing it, deliberately and for the same reason the
    banners are copied: this board must read nothing out of ui/render/, so that a change over there
    cannot alter it and neither tree's guards reach the other. The cost is that the two can
    disagree, and a figure that disagrees by one coordinate, or by one hex digit of plum, is not
    something anybody would see.

    Skipped rather than failed if the original is gone: this board does not depend on it, and a
    guard that fails because an unrelated tree was retired is a guard that gets deleted.

    Falsify: change any coordinate in HOOD_PATH, or plum's hex, or a number in TILE.
    """
    if not UPSTREAM_HOOD.exists():
        pytest.skip("ui/render/population_sets.py is gone; the copy is now the only one")
    up = _load("population_sets", UPSTREAM_HOOD.parent)

    assert hood.HOOD_PATH == up.hood_path(), (
        "the outline has drifted from population_sets.hood_path()")
    for name in ("HOOD_H", "HOOD_FACE", "HOOD_INK", "HOOD_STROKE", "SEAT_SWATCH"):
        assert getattr(hood, name) == getattr(up, name), (
            "%s is %r here and %r in population_sets"
            % (name, getattr(hood, name), getattr(up, name)))
    assert tuple(hood.SEAT_ORDER) == tuple(up.SEAT_ORDER), (
        "the seat order is %r here and %r there" % (hood.SEAT_ORDER, up.SEAT_ORDER))

    theirs = up.SETS["hood"]["tile"]
    for k in ("overlap", "gap", "step", "lean"):
        assert hood.TILE[k] == theirs[k], (
            "the pile's %s is %r here and %r in population_sets' hood set"
            % (k, hood.TILE[k], theirs[k]))


def test_the_page_is_handed_every_number_the_figure_needs(tmpl, hood):
    """The template holds NO copy of any of this, so a key the page reads and no figure publishes
    is `undefined` arithmetic -- which in JavaScript is NaN, and a NaN position is a figure that
    is not on the page rather than a figure in the wrong place.

    THERE ARE TWO FIGURES NOW AND THE SCOPE HAD TO FOLLOW. This read hood.as_dict() alone, and
    fired the day the template learned to draw the drawn acolyte -- correctly, because `over`
    and `shadeOf` really are read and really are not the hood's. Widening it to the union of the
    two would have been the lazy fix and a worse guard: it would then pass for a key published
    only by the friar and read where EITHER figure is drawn, which is the same NaN as before.
    So the template is split instead. There are exactly TWO places that know which figure is
    being drawn -- hoodSvg, past the line that sends the drawn acolyte elsewhere, and
    friarLayers -- and inside those a key need only be that figure's. Everywhere else, which is
    everything that MEASURES a figure rather than draws one, it has to be BOTH.

    Falsify: remove any key from either as_dict(), or read a new `HOOD.x` outside those two
    functions that only one figure publishes.
    """
    friar = _load("friar")
    draws = [_function(tmpl, "hoodSvg"), _function(tmpl, "friarLayers")]
    everywhere = tmpl
    for d in draws:
        everywhere = everywhere.replace(d, "")

    hood_keys, friar_keys = set(hood.as_dict()), set(friar.as_dict(""))
    both = hood_keys & friar_keys

    def reads(text):
        return set(re.findall(r"HOOD\.([A-Za-z_][A-Za-z0-9_]*)", text))

    missing = sorted(reads(everywhere) - both)
    assert not missing, (
        "the template reads HOOD.%s where either figure may be drawn, and %s not published by "
        "BOTH of them. "
        "Everything drawn for either acolyte has to be answerable by either, or the board draws "
        "one of them out of undefined."
        % (", HOOD.".join(missing), "it is" if len(missing) == 1 else "they are"))
    for fn, keys, who in ((draws[0], hood_keys | {"kind"}, "hoodSvg"),
                          (draws[1], friar_keys, "friarLayers")):
        missing = sorted(reads(fn) - keys)
        assert not missing, (
            "%s reads HOOD.%s, which the figure it draws does not publish"
            % (who, ", HOOD.".join(missing)))
    for k in ("path", "h", "face", "ink", "stroke", "swatch", "order", "step", "lean", "gap"):
        assert k in hood_keys, "hood.as_dict() no longer publishes %r" % k
    for k in ("kind", "h", "over", "shadeOf", "swatch", "order", "step", "lean", "gap"):
        assert k in friar_keys, "friar.as_dict() no longer publishes %r" % k


# =================================================================================================
# THE MERCHANT, WHICH IS NO LONGER ON THE LINE AT ALL.
#
# IT WAS THE THIRD THING IN A ROW OF THREE AND IT WAS NONE OF THEM. A duty's line holds two
# actions you may choose and the resource the tile hands you; the merchant was neither, and the
# stylesheet said so in those words -- "not a choice, so it takes no pointer, and not this tile's
# property either". It was drawn on all eight tiles, identically, so it carried no information
# about any of them, and a player parsed four objects on every tile and discarded one.
#
# AND IT SIZED THE OTHERS. Its aspect went into bandFor's maximum alongside the marks and the
# resources, so the one drawing nobody chooses decided how tall every drawing people do choose
# was drawn. A wagon tried at 1.186:1 took 4% off every icon on the board.
#
# WHAT THE RULES SAY, WHICH THE BOARD HAD NOT CAUGHT UP WITH. pilgrim/rules/merchant.py: the
# Merchant rides the eight duty tiles, starts on Taxation, advances one tile clockwise at each
# round end, and what it provides is the TITHE COUNTER on the tile it occupies. One tile, moving.
# Eight identical copies were a placeholder for a marker that belongs on one.
#
# SO IT IS ON THE TILE NOW, in the column of that tile's resource and above it, and the resource's
# frame is washed warm. The guards below are about three things: that it has really left the line
# (and cannot size anything), that it is drawn once and in the right column, and that the slot it
# vacated was closed by a FRAME rather than by moving anything.


@needs_node
def test_the_merchant_is_not_on_the_duty_line_any_more(sweep, tmpl):
    """THE SLOT STAYS AND THE DRAWING GOES, which is the whole shape of this change.

    A slot is a position on the line and not a thing that happens to be drawn in it -- the four
    acolyte columns ARE the four slot middles, so dropping the slot would have moved three of
    them. lineShapes therefore pushes a square where the merchant's aspect used to go: the line
    still has four places and nothing on it has moved a pixel.

    AND THE MERCHANT'S BOX IS NOT A SLOT. What placeFor returns for it now has a width, a height
    and a distance off the tile's floor, and no x and no y on the line. A box that still carried
    a line position would be a merchant halfway out of the row with nothing saying so.

    Falsify: put `1 / MERCHANT.h` back into lineShapes, or give merchantTileBox an x.
    """
    shapes = _code(_function(tmpl, "lineShapes"))
    assert "MERCHANT" not in shapes, (
        "the merchant is back in the shapes bandFor takes its maximum over:\n%s" % shapes)
    band = _code(_function(tmpl, "bandFor"))
    assert "MERCHANT" not in band, (
        "the band is being decided by the merchant again:\n%s" % band)

    seen = 0
    for row in sweep:
        pl = row.get("plate")
        if not pl or not pl["hasPlate"]:
            continue
        seen += 1
        m = pl["merchant"]
        if m is None:
            continue
        assert "x" not in m and "y" not in m, (
            "%s: the merchant still has a place on the line: %s" % (_tag(row), m))
        assert set(m) == {"w", "h", "bottom"}, (
            "%s: the merchant's box is %s, which is not a width, a height and a floor"
            % (_tag(row), sorted(m)))
    assert seen, "no rectangle in the sweep drew a line at all"


@needs_node
def test_nothing_on_the_line_moved_when_the_merchant_left_it(sweep):
    """FOUR SLOTS, EVENLY PITCHED, EXACTLY AS BEFORE -- which is what makes this safe.

    The acolytes stand over the slot middles and the seats are derived from them, so a change
    that closed the merchant's slot would have re-spaced the four columns above every tile. The
    frame is drawn OVER the grid instead, and this is the guard that says the grid underneath it
    is untouched: four slots, one spacing, one box width, all the way across the sweep.

    Falsify: drop a slot from slotsFor, or lay the frames out with the grid instead of over it.
    """
    checked = 0
    for row in sweep:
        pl = row.get("plate")
        if not pl or not pl["hasPlate"]:
            continue
        checked += 1
        at, w, g = pl["at"], pl["widths"], pl["g"]
        assert len(at) == pl["most"] + 2, (
            "%s: the line has %d slots and the board stands %d acolytes over it"
            % (_tag(row), len(at), pl["most"] + 2))
        assert len(set(w)) == 1, "%s: the slots are not one width: %s" % (_tag(row), w)
        for k in range(1, len(at)):
            assert abs((at[k] - (at[k - 1] + w[k - 1])) - g) < 1e-9, (
                "%s: slot %d sits %g past the one before it, against a spacing of %g"
                % (_tag(row), k + 1, at[k] - (at[k - 1] + w[k - 1]), g))
        assert len(pl["seats"] or []) == len(at), (
            "%s: %d seats over %d slots" % (_tag(row), len(pl["seats"] or []), len(at)))
    assert checked, "no rectangle in the sweep drew a line at all"


@needs_node
def test_the_row_is_two_frames_of_one_size(sweep, tmpl):
    """TWO FRAMES, EQUAL, SPANNING THE TILE, with the air between them the board's own number.

    The duty's frame covers its two action slots; the second covers the slot the merchant left
    and the resource. Equal is the claim a reader can check at a glance and is therefore the one
    worth pinning: a row of two different frames reads as a frame and an afterthought.

    AND THE SECOND FRAME IS WHAT CLOSES THE HOLE. Taking the merchant off the line left a slot's
    worth of nothing between the duty's frame and the resource. Nothing was moved to close it --
    see the guard above -- so what closes it is a frame drawn across both.

    Falsify: size either frame independently, or let the row stop short of its rectangle.
    """
    gap = float(_decl(tmpl, "FRAME_GAP"))
    checked = 0
    for row in sweep:
        pl = row.get("plate")
        if not pl or not pl["hasPlate"] or not pl["hasTithe"]:
            continue
        checked += 1
        f1, tf = pl["frameW"], pl["titheFrame"]
        assert tf, "%s: a duty with a resource has no frame for it" % _tag(row)
        assert abs(tf["w"] - f1) < 1e-9, (
            "%s: the frames are %g and %g wide" % (_tag(row), f1, tf["w"]))
        assert abs((tf["x"] - (pl["plateX"] + f1)) - gap) < 1e-9, (
            "%s: the frames are %g apart" % (_tag(row), tf["x"] - (pl["plateX"] + f1)))
        span = (tf["x"] + tf["w"]) - pl["plateX"]
        assert abs(span - pl["innerW"]) < 1e-9, (
            "%s: the row spans %g of a %g rectangle" % (_tag(row), span, pl["innerW"]))
    assert checked, "no rectangle in the sweep drew both frames"


@needs_node
def test_the_resource_sits_in_the_middle_of_its_own_frame(sweep):
    """THE DRAWING MOVES, THE SLOT DOES NOT, and those are different objects.

    The resource used to sit on the last slot at the end of a bare row. Its frame now covers two
    slots -- its own and the one the merchant left -- and the drawing is centred in that frame
    rather than left on the slot, which is what makes the vacated half read as part of the
    resource's frame instead of as a gap in the line.

    THE SLOT STAYS WHERE IT WAS, which is the half that matters: the fourth acolyte stands over
    it. Centring the drawing and centring the slot are not the same change, and only the first
    one was asked for.

    Falsify: leave the resource on its slot, or centre the slot with it.
    """
    checked = 0
    for row in sweep:
        pl = row.get("plate")
        if not pl or not pl["hasPlate"] or not pl["hasTithe"]:
            continue
        checked += 1
        tf, tm = pl["titheFrame"], pl["titheMark"]
        mid_frame = tf["x"] + tf["w"] / 2
        mid_mark = tm["x"] + tm["w"] / 2
        assert abs(mid_frame - mid_mark) < 1e-9, (
            "%s: the resource's middle is %g and its frame's is %g"
            % (_tag(row), mid_mark, mid_frame))
        assert tm["x"] >= tf["x"] - 1e-9 and tm["x"] + tm["w"] <= tf["x"] + tf["w"] + 1e-9, (
            "%s: the resource is drawn outside its own frame" % _tag(row))
        # AND THE SLOT IT CAME OFF IS STILL THERE, with the fourth acolyte over it.
        last = pl["at"][-1] + pl["box"] / 2 + pl["plateX"]
        assert abs((pl["seats"][-1]) - last) < 1e-9, (
            "%s: the last seat is at %g and the last slot's middle at %g"
            % (_tag(row), pl["seats"][-1], last))
    assert checked, "no rectangle in the sweep drew a resource in a frame"


@needs_node
def test_the_wagon_is_its_frames_column_less_a_fixed_inset(sweep, tmpl):
    """ITS WIDTH IS THE FRAME'S, ITS HEIGHT IS THE DRAWING'S, AND THE INSET IS FROZEN.

    The wagon stands in the column of the resource it is providing, inset from that frame's edges
    by the same margin an icon keeps from a frame's top and bottom at the shipped defaults. That
    margin was MEASURED once and then written down as a number: derived, it would move the wagon
    every time the icons slider was touched, which is a drawing being re-placed by a control that
    has nothing to do with it.

    AND THE HEIGHT COMES FROM THE FILE. bundled_merchant measures the picture it inlines rather
    than reading a constant, so a redrawn merchant at another aspect is drawn at its own shape.
    A height worked out from the width by a typed ratio would stretch the next drawing silently.

    Falsify: derive the inset from the icon height again, or fix the height instead of the aspect.
    """
    src = _code(_function(tmpl, "merchantTileBox"))
    assert "MERCHANT.h" in src, (
        "the wagon's height no longer follows the drawing's own aspect:\n%s" % src)
    assert "iconScale" not in src and "band" not in src, (
        "the wagon is being sized from the duty line again:\n%s" % src)
    inset = float(_decl(tmpl, "WAGON_INSET"))

    checked = 0
    for row in sweep:
        pl = row.get("plate")
        if not pl or not pl["hasPlate"] or pl["merchant"] is None:
            continue
        checked += 1
        m = pl["merchant"]
        assert abs(m["w"] - (pl["frameW"] - 2 * inset)) < 1e-6, (
            "%s: the wagon is %g wide in a %g frame with a %g inset"
            % (_tag(row), m["w"], pl["frameW"], inset))
        assert abs(m["h"] - m["w"] * 0.75) < 1e-6, (
            "%s: the wagon is %g x %g, so the aspect is not the drawing's"
            % (_tag(row), m["w"], m["h"]))
        # AND IT STANDS ON THE FLOOR, WHICH IS A ZERO AND NOT A MARGIN. It was lifted by the
        # same WAGON_INSET that holds it off the frame's sides, on the reasoning that a drawing
        # inside a frame keeps a margin all round -- and it is not inside a frame. The inner
        # bottom edge is the tile's floor: the acolytes' feet are flush to it, the smoke stands
        # on it, and a wagon five pixels above it hovers. The marker's art reaches the last row
        # of its own file, so a zero puts the wheels on the line rather than near it.
        assert m["bottom"] == 0, (
            "%s: the wagon stands %g off the tile's floor rather than on it"
            % (_tag(row), m["bottom"]))
    assert checked, "the wagon was refused on every rectangle in the sweep"


@needs_node
def test_a_wagon_that_will_not_fit_its_tile_is_refused_and_counted(sweep, tmpl):
    """IT IS INSIDE THE CELL NOW, AND THE CELL IS `overflow:hidden`.

    On the line the merchant ran out of ROOM BESIDE things and was dropped. In the tile it runs
    out of room INSIDE one: the sliders take a rectangle to 215 x 107, and a wagon taller than
    its tile is not a small wagon, it is a wagon with its roof cut off -- which looks like a
    drawing error rather than a board at a setting nobody should use.

    AND THE COUNTER SURVIVED THE MOVE, which is the part that would have rotted quietly.
    MERCHANTS_DROPPED still exists and still counts, but it counts ONE tile now rather than
    eight, because only one tile has a merchant to lose.

    Falsify: draw it regardless of the cell, or count a tile the Merchant is not standing on.
    """
    border = int(_decl(tmpl, "CELL_BORDER"))
    body = _code(tmpl)
    # AND IT IS MEASURED AGAINST THE INNER HEIGHT, WHOLE. The wagon stands on the tile's floor,
    # so there is no bottom margin to pay for, and a full pile of acolytes already reaches the
    # inner top edge -- so touching that edge is not what this refuses. The old rule subtracted
    # a WAGON_INSET at each end, which is the same number that used to hold the wagon up.
    fit = re.search(r"var mer = \(has && (.*?)\) \? wag : null;", body)
    assert fit, "the wagon's fit test is no longer a single readable condition"
    assert "WAGON_INSET" not in fit.group(1), (
        "the fit test pays for a margin the wagon no longer keeps: %s" % fit.group(1))
    assert "MERCHANTS_DROPPED++" in body, "nothing counts a merchant that could not be drawn"
    assert "d.slug === S.merchant && !L.merchant" in body, (
        "the dropped count is being taken on tiles the Merchant is not standing on")

    fits = refused = 0
    for row in sweep:
        pl = row.get("plate")
        if not pl or not pl["hasPlate"]:
            continue
        room = row["r"]["height"] - 2 * border
        m = pl["merchant"]
        if m is None:
            refused += 1
            continue
        fits += 1
        # THE WHOLE INNER HEIGHT, WITH NO MARGIN AT EITHER END. The wagon stands on the floor,
        # so there is no bottom margin to pay for, and a full pile of acolytes already reaches
        # the inner top edge -- so touching that edge is not what this refuses.
        assert m["h"] <= room + 1e-9, (
            "%s: a %g-tall wagon was drawn in %g of room" % (_tag(row), m["h"], room))
    assert fits, "the wagon was refused everywhere, so the fit test refuses everything"
    # THE REFUSAL ITSELF IS PROVED BY THE TRADE SLIDER'S GUARD, which drives the wagon past the
    # top of the tile deliberately. Every rectangle the sweep makes is roomy enough to hold it,
    # which is worth knowing and is not the same as the branch being untested -- so this says so
    # rather than asserting a refusal the sweep cannot produce.
    assert refused == 0, (
        "%d of the sweep's rectangles are too small for the wagon, which the sweep was not "
        "expected to reach -- check the fit test rather than deleting this line" % refused)


def test_the_wagon_is_drawn_on_one_tile_and_in_the_resources_column(tmpl):
    """ONE TILE, THE ONE THE MERCHANT IS STANDING ON, AND BEHIND THE ACOLYTES.

    This is the claim the whole change rests on, and it is three separate things that are easy to
    get individually right and collectively wrong.

    ONE TILE: the draw is gated on `d.slug === S.merchant`. Drawn on all eight it is decoration
    again, which is the state it is being moved out of.

    THE RIGHT COLUMN: it is placed from the second frame's own left edge, so it stands over the
    counter it is providing rather than somewhere on the tile. Hard-coding a left would be right
    at one rectangle size and wrong at the other 2,999.

    AND THE STACKING ORDER, WHICH IS A PARENT AND NOT A z-index. Appended to the cell, after the
    smoke videos: above the artwork and the haze because the cell paints those first, below the
    acolytes because they are later siblings of the cell. Nothing declares a z-index, which is
    why nothing can be broken by one. It is also NOT part of the smoke -- that is video with a
    per-tile timing offset and this is still, so baking it in would drag it along behind every
    future change to the smoke.

    Falsify: drop the S.merchant test, place the wagon from a constant, or parent it elsewhere.
    """
    body = _code(tmpl)
    i = body.index('el("div", "merchbg"')
    head = body[max(0, i - 900):i]
    assert "d.slug === S.merchant" in head, (
        "the wagon is drawn without asking which tile the Merchant is on:\n%s" % head[-300:])
    assert "MERCHANT.src" in head, (
        "a tree with no marker filed would put an empty background-image on a tile")
    call = body[i:i + 700]
    assert "L.frameW + FRAME_GAP + WAGON_INSET" in call, (
        "the wagon is no longer placed from the resource frame's own edge:\n%s" % call[:300])
    assert call.count("}, cell)"), "the wagon is not a child of the tile:\n%s" % call[:300]
    assert "z-index" not in _rule(tmpl, ".merchbg"), (
        "the wagon is declaring a z-index instead of taking its place from the DOM order")


def test_the_board_opens_where_the_rules_start_the_merchant(tmpl):
    """TAXATION, WHICH IS THE ONE OPENING THAT LOOKS LIKE A BUG AND IS NOT.

    pilgrim/rules/merchant.py starts the Merchant on Taxation. Taxation is also the one duty that
    carries no tithe counter -- so at the opening there is a wagon on a tile and NOTHING LIT
    anywhere on the board. A player cannot tell that from "the lighting is broken" or "I have not
    noticed it yet", and the wagon is the only thing that says which it is. That is the whole
    argument for drawing the wagon as well as washing the frame, so the opening is the state the
    page opens in rather than one you have to ask for.

    Falsify: open on a duty that has a counter, or let the generator default to nowhere.
    """
    src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    m = re.search(r'^MERCHANT_AT = "([a-z_]+)"', src, re.M)
    assert m, "the generator no longer names the duty the Merchant opens on"
    assert m.group(1) == "taxation", (
        "the board opens with the Merchant on %s; the rules start it on Taxation" % m.group(1))
    assert '"__MERCHANT_AT__": json.dumps(MERCHANT_AT)' in src, (
        "the page is not told where the Merchant is")
    assert '"--merchant"' in src, "there is no way to look at the Merchant on another tile"

    # AND THE PAGE READS IT, rather than carrying a duty of its own.
    assert re.search(r"^var MERCHANT_AT = __MERCHANT_AT__;$", tmpl, re.M), (
        "the template does not take the Merchant's tile from the build")


def test_the_merchants_tile_is_lit_on_the_resource_and_nowhere_else(tmpl):
    """THE WASH GOES ON THE COUNTER, BECAUSE THE COUNTER IS WHAT THE MERCHANT PROVIDES.

    "What it provides is the TITHE COUNTER on the tile it currently occupies" -- so the thing to
    mark is that counter. Marking the wagon instead would ask a player to find a wagon, remember
    what a wagon means, and then map it onto a resource three tiles away.

    A GROUND AND NOT A RIM, which is a decision about channels rather than taste. --line already
    means "chosen" and --edge-lit means "under the pointer"; a lit border would be a third thing
    said in the same channel as those two, on an object that is neither chosen nor hovered. The
    fill is a channel nothing else on this board uses.

    AND IT IS THE SAME PLATE IN ANOTHER HUE. The lit frame goes through the same color-mix at the
    same --tile-alpha as every other frame, so it reads as the ordinary frame warmed rather than
    as a patch pasted over it -- and --tile-alpha still reaches it.

    Falsify: light the border, light the wagon, or write the wash as a flat colour.
    """
    root = _rule(tmpl, ":root")
    lit = root.get("--plate-trade-ground")
    assert lit, "there is no token for the ground the Merchant's tile wears"
    assert "var(--tile-alpha)" in lit and "var(--plate-trade)" in lit, (
        "the lit ground does not go through the numbers somebody would tune: %s" % lit)

    rule = _rule(tmpl, ".iplate.trade")
    assert rule.get("background") == "var(--plate-trade-ground)", (
        "the Merchant's tile is not washed from the token: %s" % rule)
    assert not any(k for k in rule if k != "background"), (
        "the lit frame changes more than its ground, so it is a second kind of frame: %s" % rule)

    body = _code(tmpl)
    assert body.count('classList.add("trade")') == 1, (
        "the lit class is applied in %d places" % body.count('classList.add("trade")'))
    i = body.index('classList.add("trade")')
    assert "d.slug === S.merchant" in body[max(0, i - 200):i], (
        "a tile is lit without asking whether the Merchant is standing on it")
    # AND ONLY WHERE THERE IS A COUNTER TO LIGHT, which is what Taxation is for: the frame is
    # built inside `if (hasPlate && L.titheFrame)`, so a duty with no resource has nothing to wash.
    assert "if (hasPlate && L.titheFrame)" in body, (
        "the resource frame is built without asking whether there is a resource")


# =================================================================================================
# AND THE MERCHANT WALKS. pilgrim/rules/merchant.py rides it round the eight duty tiles, one step
# clockwise at every round end, never into the City. v2 has no rounds, so the step is a press --
# and the ring it steps round is the one the wheel is already drawn on.
# =================================================================================================


def test_the_merchant_walks_the_ring_the_wheel_is_drawn_on(tmpl, geo):
    """RUN, NOT READ, BECAUSE A RING IS EXACTLY THE KIND OF THING A COPY GETS NEARLY RIGHT.

    The engine derives the same step from the board graph and says why in as many words: a second
    ordering is a copy that can disagree with the ring the sow moves over, and the disagreement
    would be silent. This page has no graph -- it is not allowed one -- but it has the angle every
    duty is placed at, which IS that ring and which the grid is laid out from.

    SO THE SUCCESSOR IS ASKED OF THE PAGE'S OWN FUNCTION, over the real geometry, and what it has
    to be is a single cycle through all eight. Not "eight distinct answers" -- two three-cycles
    would pass that -- and not "each is adjacent" either, which is what a reversed ring also is.

    AND THE CITY IS NOT IN IT, for free rather than by a rule: `GEO.duties` is the eight.

    Falsify: write a compass list into the page; sort by something other than the angle; skip a
    tile; walk it anticlockwise; let the City in.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    src = _code(_function(tmpl, "nextClockwise"))
    # THE STEP IS TAKEN ON THE RING AND THE ANSWER IS WHOEVER IS THERE. This used to require the
    # duties be sorted by their own clock angle, which only worked while a duty HAD one. The angle
    # is the tile's now; pilgrim/rules/merchant.py takes the same step the same way, reading the
    # one onward edge that is not the City off the board's own graph.
    assert "RING_FACES" in src and "faceOfDuty" in src and "dutyAtFace" in src, (
        "the Merchant is not walking the ring of tiles: %s" % src)
    assert "GEO.duties" not in src, (
        "the Merchant's ring is read off the default pairing geometry publishes for v1 rather "
        "than off the deal: %s" % src)
    for written_down in ("north", "south", "east", "west"):
        assert '"%s"' % written_down not in src, (
            "the ring is written down a second time, as %r: %s" % (written_down, src))

    duties = geo.as_dict()["duties"]
    walked = _node("\n".join(["var GEO = %s;" % json.dumps({"duties": duties}),
                              _function(tmpl, "nextClockwise"),
                              """
                              function walk(){
                                var at = GEO.duties[0].slug, out = [at], i;
                                for (i = 0; i < 12; i++){ at = nextClockwise(at); out.push(at); }
                                return {walk: out, offBoard: nextClockwise("city"),
                                        nowhere: nextClockwise(null)};
                              }
                              """]), "walk()")

    ring = walked["walk"]
    assert len(set(ring[:len(duties)])) == len(duties), (
        "the walk visits %d of the %d duties before coming back, so it is not one ring: %s"
        % (len(set(ring[:len(duties)])), len(duties), ring))
    assert ring[len(duties)] == ring[0], (
        "%d steps do not come home, so the ring is not closed: %s" % (len(duties), ring))

    # AND IT IS THE WHEEL'S OWN ORDER, which is what "clockwise" means on this board: the faces in
    # ascending angle, and on each of them whatever the deal put there. Derived here the same way
    # and compared, rather than a compass list being typed into the test -- which would be the copy
    # this is against.
    #
    # IT USED TO BE THE DUTIES SORTED BY THEIR OWN ANGLE and that is the default pairing geometry
    # publishes for v1's ribbon. The board does not draw it: the engine deals the duties onto the
    # faces, so the Merchant meets them in whatever order that deal produced. Asking the old
    # question of the new board said the walk was wrong when it was the expectation that was.
    deal, _tiles = _opening_deal()
    by_angle = [deal["duty"][f["face"]]
                for f in sorted(geo.as_dict()["faces"], key=lambda f: f["clock"])]
    start = by_angle.index(ring[0])
    assert ring[:len(duties)] == by_angle[start:] + by_angle[:start], (
        "the Merchant walks %s and the wheel is drawn %s" % (ring[:len(duties)], by_angle))

    assert walked["offBoard"] is None and walked["nowhere"] is None, (
        "the Merchant can be walked on from the City or from nowhere: %s" % walked)


def test_where_the_merchant_stands_is_state_and_the_reset_puts_it_back(tmpl):
    """IT WAS A CONSTANT, AND A CONSTANT CANNOT BE PUT BACK.

    `MERCHANT_AT` is the build's opening position and is now exactly that: the board's own copy is
    `S.merchant`, the three places that draw it ask the state, and the reset carries it like every
    other thing the board can be left in the middle of.

    AND THE RESET REBUILDS THE NINE, which is the part that would have rotted quietly. The wagon
    is a CHILD of the tile it stands on, not something drawn over the grid -- so restoring the
    state without a rebuild puts the value back and leaves the wagon where it walked to, and the
    board would be two things at once with nothing to say which was true.

    Falsify: read MERCHANT_AT in the drawing again; leave the merchant out of the opening; reset
    without rebuilding the grid; move the merchant without one.
    """
    body = _code(tmpl)
    # ASKED OF THE DRAWING ITSELF rather than counted over the page: the file mentions the name
    # twice on its own declaration line, and a count would be a number nobody could read.
    assert "MERCHANT_AT" not in _code(_function(tmpl, "drawGrid")), (
        "the drawing reads the build's opening position rather than where the Merchant now is, "
        "so the wagon would stay put while the board says it moved")
    assert "merchant: MERCHANT_AT" in body, "the board does not open where the build put it"

    # AND IT RIDES IN THE COPY RATHER THAN BEING LISTED IN IT. The opening takes whatever is in
    # S, so the Merchant is in it by being in S and by nothing else.
    # test_the_board_can_always_be_put_back_the_way_it_opened drives the round trip itself.
    opening = _code(_function(tmpl, "rememberOpening"))
    assert "snapTurn()" in opening, (
        "the opening is not the copy a turn is taken as, so what the reset puts back is a list "
        "again: %s" % opening)
    # THERE IS NOTHING LEFT TO FALL OUT OF. This used to check that the Merchant was not named
    # on NOT_THE_TURN, the list of what a copy skips; that list had one member, edit mode, and
    # it went when picture replacement went. The claim is stronger now and is asked of the copy
    # rather than of a list: it takes every key, so no field of S can be excluded from a reset
    # without the loop itself being changed.
    assert "NOT_THE_TURN" not in tmpl, (
        "a list of what is not part of a turn is back, and where the Merchant stands can now "
        "fall out of a reset by being put on it")
    snap = _code(_function(tmpl, "snapTurn"))
    assert "for (k in S) keep[k] = S[k];" in snap, (
        "the copy no longer takes whatever is in S, so where the Merchant stands can be left "
        "out of it: %s" % snap)

    reset = body[body.index('reset.addEventListener("click"'):]
    reset = reset[:reset.index("});") + 3]
    assert "drawGrid();" in reset and reset.index("restoreOpening") < reset.index("drawGrid();"), (
        "the reset puts the state back without rebuilding the tile the wagon is a child of: %s"
        % reset)

    # WHAT A PRESS DOES IS RUN, NOT READ. "It moves the state and redraws" is two claims, and a
    # test that matches the text of the second passes just as well with the call behind a
    # condition that is never true.
    if shutil.which("node") is not None:
        pressed = _node("\n".join([
            "var GEO = %s;" % json.dumps({"duties": _load("geometry").as_dict()["duties"]}),
            "var S = {merchant: null};",
            "var drawn = 0;",
            "function drawGrid(){ drawn++; }",
            _function(tmpl, "nextClockwise"),
            _function(tmpl, "moveMerchant"),
            """
            function presses(){
              var out = {};
              out.nowhere = {took: moveMerchant(), at: S.merchant, drawn: drawn};
              S.merchant = GEO.duties[0].slug;
              drawn = 0;
              out.once = {took: moveMerchant(), at: S.merchant, drawn: drawn};
              var seen = [S.merchant], i;
              for (i = 1; i < GEO.duties.length; i++){ moveMerchant(); seen.push(S.merchant); }
              out.ring = seen;
              out.home = S.merchant === GEO.duties[0].slug;
              out.drawnInAll = drawn;
              return out;
            }
            """]), "presses()")
        assert pressed["nowhere"] == {"took": False, "at": None, "drawn": 0}, (
            "a board with no Merchant walks one in from nowhere when the control is pressed: %s"
            % pressed["nowhere"])
        assert pressed["once"]["took"] is True and pressed["once"]["drawn"] == 1, (
            "one press does not move the wagon exactly once: %s" % pressed["once"])
        assert pressed["once"]["at"] != _load("geometry").as_dict()["duties"][0]["slug"], (
            "the Merchant did not move: %s" % pressed["once"])
        assert pressed["home"] and pressed["drawnInAll"] == len(
            _load("geometry").as_dict()["duties"]), (
            "a lap of the ring does not come home in one press per tile: %s" % pressed)

    # AND THE CONTROL IS NOT OFFERED WHEN THERE IS NOTHING TO MOVE. The generator can be told to
    # draw no Merchant at all; a live button there would be the page offering a move the board
    # has nobody to make.
    stood = [line for line in body.splitlines() if "merch.disabled" in line]
    assert len(stood) == 1 and "!S.merchant" in stood[0] and "!MERCHANT.src" in stood[0], (
        "the control is offered without asking whether there is a Merchant to move: %s" % stood)



@needs_node
def test_the_trade_slider_scales_the_wagon_and_moves_nothing_else(tmpl, geo):
    """One rectangle, one setting, the slider swept across its whole range.

    KEPT OUT OF THE SWEEP ON PURPOSE and therefore asked here. The five sliders in the sweep all
    move rectangles; this one moves nothing, and running it as a sixth dimension would multiply
    eighteen thousand arrangements to re-answer a question none of them interact with.

    IT STILL EXISTS, WHICH WAS A DECISION. The wagon's box is frozen rather than derived, so the
    slider is the only way left to try it at another size by eye -- and a size chosen by eye is
    how this one was arrived at in the first place. It opens at 100 now rather than 110, because
    100 is the size the drawing was placed at.

    AND IT MOVES NOTHING ELSE, which is easier to be sure of than it used to be: the wagon is no
    longer on the line, so there is no row to re-justify around it. The line is checked anyway --
    the slots, the band and the resource are all read back at every setting -- because "it cannot
    affect them" is exactly the kind of thing that stops being true.

    THE TOP OF THE RANGE IS REFUSED, AND THAT IS THE RIGHT ANSWER. On the line the slider was
    allowed past every edge, because growing into the gap was visible and reversible. Inside a
    tile it is not: `.dcell` is `overflow:hidden`, so a wagon taller than its tile is not a big
    wagon, it is a wagon with its roof cut off. So the refusal is part of what the slider does
    now, and this is where it is proved -- the sweep's rectangles are all roomy enough that the
    fit test is never taken there.

    Falsify: scale the line with it, stop the wagon scaling at all, or let it be cropped.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    tmplsrc = tmpl
    script = "\n".join([
        "var GEO = %s;" % json.dumps(geo.as_dict()),
        "var CELL_BORDER = %s;" % _decl(tmplsrc, "CELL_BORDER"),
        "var PLATE_BORDER = %s;" % _decl(tmplsrc, "PLATE_BORDER"),
        "var PLATE_DROP = %s;" % _decl(tmplsrc, "PLATE_DROP"),
        "var LINE_MIN_GAP = %s;" % _decl(tmplsrc, "LINE_MIN_GAP"),
        "var LIFT = %d;" % _lift(geo),
        "var FRAME_GAP = %s;" % _decl(tmplsrc, "FRAME_GAP"),
        "var WAGON_INSET = %s;" % _decl(tmplsrc, "WAGON_INSET"),
        "var MERCHANT = {h: 0.75, src: \"\"};",
        "var SHAPES = {};",
        "var GRID = {gap: 120, disp: 60, size: 100, height: 140, cols: 0, icon: 100, merch: 100};",
        "function dutyOf(){ return null; }",
        "function mostActions(){ return 2; }",
        "var CITY_RISE = %s;" % _decl(tmplsrc, "CITY_RISE"),
        _function(tmplsrc, "iconScale"),
        _function(tmplsrc, "gridArea"),
        _function(tmplsrc, "gridCells"),
        _function(tmplsrc, "cellRect"),
        _function(tmplsrc, "plateFor"),
        _function(tmplsrc, "plateHeight"),
        _function(tmplsrc, "plateHang"),
        _function(tmplsrc, "plateInset"),
        _function(tmplsrc, "slotsFor"),
        _function(tmplsrc, "inkAt"),
        _function(tmplsrc, "markAt"),
        _function(tmplsrc, "titheMarkAt"),
        _function(tmplsrc, "merchantTileBox"),
        _function(tmplsrc, "placeFor"),
        # TWO PASSES, AND THE SECOND ONE IS WHY. The first is the shipped rectangle and carries
        # every claim about what the slider does and does not move. The refusal cannot be
        # reached there -- at 271 x 190 the wagon still fits the tile at the slider's own
        # maximum -- so the second pass drops the HEIGHT slider to its minimum, which is the
        # flattest tile the board can be put into, and the wagon runs out of tile at about 140.
        # Driving `merch` past 200 instead would be testing a setting the slider cannot reach.
        "function sweepAt(h){",
        "  GRID.height = h; GRID.merch = 100;",
        "  var R = cellRect(gridCells().filter(function(c){ return !c.centre; })[0]);",
        "  var rows = [];",
        # 140 IS THE ONE THAT DISCRIMINATES, and it is here for that and nothing else. On the
        # flat tile the wagon runs out of room at 146 measured against the inner height, and at
        # 134 measured against the inner height less a margin at each end. Every other sample
        # agrees under both rules; 140 is drawn under the first and refused under the second.
        "  [40, 70, 100, 130, 140, 160, 200].forEach(function(v){",
        "    GRID.merch = v;",
        "    var L = placeFor(R, 2, true);",
        "    rows.push({v: v, m: L.merchant, has: L.has, frameW: L.frameW, at: L.p.line.at,",
        "               room: R.height - 2 * CELL_BORDER,",
        "               widths: L.p.line.w, g: L.p.line.g, band: L.p.line.band,",
        "               mark: markAt(L.p, 0), tithe: L.titheMark, seats: L.seats}); });",
        "  return rows;",
        "}",
        "var out = {tall: sweepAt(140), flat: sweepAt(100)};",
        "process.stdout.write(JSON.stringify(out));",
    ])
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, (
        "the template's own merchant arithmetic would not run:\n%s" % done.stderr[-3000:])
    data = json.loads(done.stdout)
    rows = {row["v"]: row for row in data["tall"]}
    flat = {row["v"]: row for row in data["flat"]}
    base = rows[100]
    assert base["m"], "the wagon is not drawn at the setting the board opens at"
    room = base["room"]

    # THE REFUSAL, PROVED ON THE FLATTEST TILE THE SLIDERS CAN MAKE. At the shipped rectangle
    # the wagon fits at every setting the trade slider has, which is worth knowing and is not
    # the same as the branch being dead -- so it is driven where it is live rather than by
    # pushing a slider past its own maximum.
    flat_base = flat[100]
    assert flat_base["m"], "the wagon is already refused at 100% on the flat tile"
    refused = [v for v, row in flat.items() if row["has"] and row["m"] is None]
    assert refused, (
        "the wagon is drawn at every setting of the trade slider on the flattest tile the "
        "height slider can make, so the fit test is never taken anywhere")
    for v in refused:
        would = (flat_base["m"]["w"] * v / 100) * 0.75
        assert would > flat_base["room"] + 1e-9, (
            "at %d%% a %g-tall wagon was refused in %g of room"
            % (v, would, flat_base["room"]))
    for v, row in sorted(flat.items()):
        if row["m"] is not None:
            assert row["m"]["h"] <= row["room"] + 1e-9, (
                "at %d%% a %g-tall wagon was drawn in %g of room"
                % (v, row["m"]["h"], row["room"]))

    for v, row in sorted(rows.items()):
        m = row["m"]
        if m is None:
            continue
        assert m["h"] <= room + 1e-9, (
            "at %d%% a %g-tall wagon was drawn in %g of room" % (v, m["h"], room))
        assert abs(m["w"] - base["m"]["w"] * v / 100) < 1e-6, (
            "at %d%% the wagon is %.3f wide against %.3f at 100%%"
            % (v, m["w"], base["m"]["w"]))
        assert abs(m["h"] - m["w"] * 0.75) < 1e-6, (
            "at %d%% the wagon is %.3f x %.3f, so the slider is stretching it rather than "
            "scaling it" % (v, m["w"], m["h"]))
        assert m["bottom"] == base["m"]["bottom"], (
            "at %d%% the wagon has left the floor it stands on" % v)
        # AND THE LINE IS WHERE IT WAS, every part of it.
        assert row["at"] == base["at"], "at %d%% the slots have moved" % v
        assert row["widths"] == base["widths"], "at %d%% the slots have changed width" % v
        assert row["band"] == base["band"], "at %d%% the drawings have changed height" % v
        assert row["frameW"] == base["frameW"], "at %d%% the frames have changed width" % v
        assert row["mark"] == base["mark"], "at %d%% the first mark has moved" % v
        assert row["tithe"] == base["tithe"], "at %d%% the resource has moved" % v
        assert row["seats"] == base["seats"], "at %d%% the acolytes have moved" % v


@needs_node
def test_the_icons_slider_does_not_move_the_wagon(tmpl, geo):
    """THE WAGON IS FROZEN AND THE ICONS SLIDER IS WHAT WOULD HAVE UNFROZEN IT.

    The inset it sits at was measured as the margin an icon keeps inside a frame -- (62 - 51.83)
    / 2 at the shipped defaults -- and then written down as a number rather than left as that
    expression. Left derived, dragging the icons slider would re-place a drawing that has nothing
    to do with the icons, and it would do it silently, because the wagon is behind the acolytes
    and at a quarter opacity.

    Falsify: write the inset back as an expression in the icon height.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    script = "\n".join([
        "var GEO = %s;" % json.dumps(geo.as_dict()),
        "var CELL_BORDER = %s;" % _decl(tmpl, "CELL_BORDER"),
        "var PLATE_BORDER = %s;" % _decl(tmpl, "PLATE_BORDER"),
        "var PLATE_DROP = %s;" % _decl(tmpl, "PLATE_DROP"),
        "var LINE_MIN_GAP = %s;" % _decl(tmpl, "LINE_MIN_GAP"),
        "var LIFT = %d;" % _lift(geo),
        "var FRAME_GAP = %s;" % _decl(tmpl, "FRAME_GAP"),
        "var WAGON_INSET = %s;" % _decl(tmpl, "WAGON_INSET"),
        "var MERCHANT = {h: 0.75, src: \"\"};",
        "var SHAPES = {};",
        "var GRID = {gap: 120, disp: 60, size: 100, height: 140, cols: 0, icon: 100, merch: 100};",
        "function dutyOf(){ return null; }",
        "function mostActions(){ return 2; }",
        _function(tmpl, "iconScale"),
        "var CITY_RISE = %s;" % _decl(tmpl, "CITY_RISE"),
        _function(tmpl, "gridArea"),
        _function(tmpl, "gridCells"),
        _function(tmpl, "cellRect"),
        _function(tmpl, "plateFor"),
        _function(tmpl, "plateHeight"),
        _function(tmpl, "plateHang"),
        _function(tmpl, "plateInset"),
        _function(tmpl, "slotsFor"),
        _function(tmpl, "inkAt"),
        _function(tmpl, "markAt"),
        _function(tmpl, "titheMarkAt"),
        _function(tmpl, "merchantTileBox"),
        _function(tmpl, "placeFor"),
        "var out = [];",
        "var R = cellRect(gridCells().filter(function(c){ return !c.centre; })[0]);",
        "[40, 100, 105, 160, 200].forEach(function(v){",
        "  GRID.icon = v;",
        "  var L = placeFor(R, 2, true);",
        "  out.push({v: v, m: L.merchant, mark: markAt(L.p, 0)}); });",
        "process.stdout.write(JSON.stringify(out));",
    ])
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-2000:]
    rows = json.loads(done.stdout)
    first = rows[0]["m"]
    assert first, "the wagon is not drawn at all"
    heights = {r["v"]: r["mark"]["h"] for r in rows}
    assert len(set(heights.values())) > 1, (
        "the icons slider changed nothing, so this proves nothing: %s" % heights)
    for r in rows:
        assert r["m"] == first, (
            "at icons %d%% the wagon is %s against %s at 40%%" % (r["v"], r["m"], first))
@needs_node
def test_every_acolyte_has_a_place_on_the_line_below_it(sweep):
    """Seat one over the first mark, seat two over the second, seat three over the slot the
    merchant used to stand in, seat four over the resource's slot -- on every tile, at every
    setting.

    THIS IS WHY THE SLOTS ARE FIXED. A player's figures and the thing those figures can take are
    the same question asked twice, and the answer should be readable by looking straight down
    rather than by counting across. Spread evenly instead -- which is what they did -- four
    people sit over four places that have nothing to do with the four objects beneath them, and
    the board quietly stops saying who may do what.

    AND A SLOT THAT IS EMPTY STILL HAS A MIDDLE. Taxation takes no tithe and Allocation holds one
    mark; their people stand in the same four places as everyone else's, because a slot is a
    position on the line rather than a thing that happens to be drawn in it. A line that closed
    up would move two tiles' people out of step with the other six.

    Falsify: publish three seats, order them differently, anchor them to a slot's left edge
    instead of its middle, or let a missing resource close the line up.
    """
    checked = 0
    for row in sweep:
        if row["centre"]:
            continue
        pl = row["plate"]
        if not pl["hasPlate"]:
            assert pl["seats"] is None, (
                "%s: a rectangle with no line published places to stand over it" % _tag(row))
            continue
        seats = pl["seats"]
        assert seats and len(seats) == pl["most"] + 2, (
            "%s: the line publishes %s places against %d slots"
            % (_tag(row), seats and len(seats), pl["most"] + 2))
        at, w = pl["at"], pl["widths"]
        for k in range(len(at)):
            want = pl["plateX"] + at[k] + w[k] / 2
            assert abs(seats[k] - want) < 1e-9, (
                "%s: seat %d stands at %g and slot %d is centred at %g"
                % (_tag(row), k + 1, seats[k], k + 1, want))
        # AND THE LAST OF THEM IS OVER ITS SLOT, which is no longer the same thing as being
        # over the resource's DRAWING. The resource is centred in the frame that covers its slot
        # and the merchant's vacated one, so the drawing sits half a slot to the left of where
        # it used to; the slot did not move and neither did the acolyte above it. Asking the
        # drawing instead -- which this did -- would now be asking the wrong object, and the
        # answer would change the day anything inside that frame was re-centred.
        last = pl["plateX"] + pl["at"][-1] + pl["box"] / 2
        assert abs(seats[-1] - last) < 1e-9, (
            "%s: the last seat stands at %g and its slot is centred at %g"
            % (_tag(row), seats[-1], last))
        checked += 1
    assert checked > 500, "only %d lines published places to stand" % checked


@needs_node
def test_the_places_are_the_same_whether_a_duty_fills_its_slots_or_not(sweep):
    """Allocation holds one mark and Taxation takes no tithe; their people stand where everyone
    else's do.

    THE TWO TILES THE WHOLE ARRANGEMENT TURNS ON. Every other duty fills all four slots, so any
    rule at all lines their people up; these two are where a line that closed up would show
    itself, and they are the pair the board has got wrong before -- the frame used to centre
    Allocation's single mark, which put it between two acolytes rather than under one.

    Falsify: size the line from the marks a duty actually holds, or skip the empty slot.
    """
    by_cell = {}
    for row in sweep:
        if row["centre"] or not row["plate"]["hasPlate"]:
            continue
        key = (row["gap"], row["disp"], row["size"], row["height"], row["cols"],
               row["cell"]["col"], row["cell"]["row"])
        by_cell.setdefault(key, {})[row["nAct"]] = row["plate"]["seats"]
    compared = 0
    for key, seats in by_cell.items():
        if len(seats) < 2:
            continue
        compared += 1
        one, two = seats[min(seats)], seats[max(seats)]
        assert one == two, (
            "a duty holding one action stands its people at %s and one holding two at %s"
            % (one, two))
    assert compared > 100, "only %d rectangles were asked at both action counts" % compared


def test_a_figure_stands_centred_on_its_slot_rather_than_beside_it(tmpl):
    """The slot's middle, less half a figure -- and the half is the whole guard.

    EVERYTHING ELSE ABOUT THIS IS CHECKED IN placeFor, which publishes the four slot middles and
    is run by the sweep above. What no sweep can see is what drawFigures does with them: it
    places a figure by its LEFT edge, so a line that forgot to take half the figure off would
    put every acolyte half a body to the right of the thing it stands over -- about 25 pixels,
    on all nine rectangles, with the arithmetic behind it still perfectly correct.

    AND THE FALLBACK HAS TO STAY A FALLBACK. Reading the spread's expression where the slots
    exist is the other half of the same mistake: the people would be evenly spaced and line up
    with nothing, which is exactly what the board did before.

    Falsify: drop the `- fw / 2`, or place from `r.figLeft` where `r.seats` is set.
    """
    body = _code(_function(tmpl, "drawFigures"))
    assert re.search(r"x = r\.seats\[j\] - fw / 2;", body), (
        "a figure is no longer centred on the slot it stands over:\n%s" % body)
    # THE TWO BRANCHES ARE IN THE RIGHT ORDER, which a regex for each cannot tell on its own.
    i, k = body.index("r.seats[j] - fw / 2"), body.index("r.figLeft + slack / 2")
    assert i < k, "the even spread is being taken before the slots are looked at"


def test_every_seat_stands_on_every_duty_in_the_demo_deal(geo):
    """Four acolytes, four slots, on all eight tiles -- which is what makes the alignment
    checkable by looking.

    THE BOARD IS A BENCH BEFORE IT IS A GAME. A duty's line has four places on it and a player's
    figures stand over them one each; on a tile where the fourth seat has nobody, the fourth
    column is empty and "seat four stands over the resource" is a claim rather than something
    anybody can see. The deal used to leave p4 off the board entirely, so the one alignment
    hardest to get right was the one never on screen.

    AND THE DEGENERATE CASE DID NOT GO WITH IT. A seat standing nowhere is still driven, by a
    seat of the tests' own -- see `nowhere` in the pool fixture -- rather than by whichever seat
    the demo happens to leave out. A deal arranged for looking at is the wrong place to keep it.

    Falsify: drop a seat from any duty in V2_SEATS.
    """
    seats = _v2_seats()
    players = [p["id"] for p in geo.as_dict()["players"]]
    duties = [slug for slug, _name, _deg in geo.DUTIES]
    assert sorted(seats) == sorted(duties), (
        "the deal covers %s and the ring has %s" % (sorted(seats), sorted(duties)))
    for slug in duties:
        missing = [p for p in players if p not in seats[slug]]
        assert not missing, (
            "%s has nobody from %s standing on it, so %s of the four slots below it cannot be "
            "checked against anybody" % (slug, ", ".join(missing), len(missing)))


@needs_node
def test_the_acolytes_stand_at_one_pitch(sweep):
    """Evenly spaced, because the slots they stand over are.

    THIS IS THE WHOLE REASON THE BOXES ARE EVEN. The line was laid out the other way for an
    afternoon -- slots as wide as the drawings they hold, with the space between the pictures
    shared equally -- and the people above it inherited slot middles that were not evenly
    spaced: a figure beside a narrow drawing came within a pixel of its neighbour while the one
    beside the wheat stalk had a hand's width of air. Four figures of one width cannot be evenly
    spaced over unevenly spaced slots; the drawings gave way instead.

    Falsify: size a slot from the drawing it holds.
    """
    checked = 0
    for row in sweep:
        if row["centre"] or not row["plate"]["hasPlate"]:
            continue
        seats = row["plate"]["seats"]
        if not seats or len(seats) < 3:
            continue
        pitch = seats[1] - seats[0]
        for k in range(2, len(seats)):
            assert abs((seats[k] - seats[k - 1]) - pitch) < 1e-9, (
                "%s: seat %d stands %g past the one before it and seat 2 stands %g past seat 1"
                % (_tag(row), k + 1, seats[k] - seats[k - 1], pitch))
        checked += 1
    assert checked > 500, "only %d lines were measured" % checked


@needs_node
def test_a_drawing_is_one_height_and_centred_in_its_slot(tmpl, geo):
    """Driven with shapes nothing like each other, because squares prove nothing here.

    THE SWEEP RUNS ON SQUARES. placeFor's own default is a square drawing in every slot, which is
    what every guard above is written against -- and in a line of squares, "centred in its slot"
    and "flush with its slot" are the same arithmetic. The two drawings this board actually has
    trouble with are a stone block at 1.30 and a wheat stalk at 0.29, so they are what this runs.

    ONE HEIGHT IS THE CLAIM THAT MAKES THEM A SET. Fit each drawing to its box instead and the
    wide ones come out short and the narrow ones tall, which is what the board looked like before
    any of this: four pictures in four identical boxes, all apparently different sizes.

    Falsify: fit the drawings to their boxes, or anchor them to a slot's left edge.
    """
    shapes = [1.30, 0.29, 0.687, 1.00]
    body = _node("\n".join([
        "var GEO = %s;" % json.dumps(geo.as_dict()),
        "var CELL_BORDER = %s;" % _decl(tmpl, "CELL_BORDER"),
        "var PLATE_DROP = %s;" % _decl(tmpl, "PLATE_DROP"),
        "var PLATE_BORDER = %s;" % _decl(tmpl, "PLATE_BORDER"),
        "var LINE_MIN_GAP = %s;" % _decl(tmpl, "LINE_MIN_GAP"),
        "var MERCHANT = {h: 1.4547, src: \"\"};",
        "var FRAME_GAP = %s;" % _decl(tmpl, "FRAME_GAP"),
        "var WAGON_INSET = %s;" % _decl(tmpl, "WAGON_INSET"),
        "var DUTIES = %s;" % json.dumps({"a": {"actions": 1}, "b": {"actions": 2}}),
        "var GRID = {merch: 100};",
        _function(tmpl, "mostActions"),
        _function(tmpl, "plateHeight"),
        _function(tmpl, "plateFor"),
        _function(tmpl, "slotsFor"),
        _function(tmpl, "inkAt"),
        # markAt and titheMarkAt ask iconScale() for the icon slider, so it travels with
        # them: a prelude that slices a function without what it calls fails in node with
        # a ReferenceError and takes the whole fixture -- and 38 tests -- down with it.
        _function(tmpl, "iconScale"),
        _function(tmpl, "plateInset"),
        _function(tmpl, "markAt"),
        _function(tmpl, "titheMarkAt"),
        _function(tmpl, "merchantTileBox"),
        _function(tmpl, "placeFor"),
        "var r = {x: 100, y: 200, width: 236, height: 165};",
        "var SHAPES_IN = %s;" % json.dumps(shapes),
    ]), "(function(){ var L = placeFor(r, 2, true, SHAPES_IN, {band: 36, box: 47}); "
        "  return {marks: [markAt(L.p, 0), markAt(L.p, 1)], tithe: L.titheMark, "
        "          merchant: L.merchant, seats: L.seats, at: L.p.line.at, box: L.p.line.box, "
        "          band: L.p.line.band, x: L.x, plateY: L.y}; })()")

    band, box = body["band"], body["box"]
    drawn = [(body["marks"][0], shapes[0]), (body["marks"][1], shapes[1])]
    for mark, aspect in drawn:
        assert abs(mark["h"] - band) < 1e-9, (
            "a mark of aspect %.2f is %g tall and the band is %g" % (aspect, mark["h"], band))
        assert abs(mark["w"] - band * aspect) < 1e-9, (
            "a mark of aspect %.2f is %g wide, which is not that shape at %g tall"
            % (aspect, mark["w"], band))
    # CENTRED, which is only visible when the drawing is narrower than its slot. A mark is
    # placed against the frame's PADDING box, one border inside its outer edge, so that border
    # is paid before the two middles are compared -- the omission this file has been bitten by
    # three times.
    pb = float(_decl(tmpl, "PLATE_BORDER"))
    for k, (mark, aspect) in enumerate(drawn):
        drawn_mid = body["x"] + pb + mark["left"] + mark["w"] / 2
        slot_mid = body["x"] + body["at"][k] + box / 2
        assert abs(drawn_mid - slot_mid) < 1e-9, (
            "the mark of aspect %.2f is centred at %g and its slot at %g"
            % (aspect, drawn_mid, slot_mid))
    assert abs(body["tithe"]["h"] - band) < 1e-9, "the resource is not the band's height"
    # THE MERCHANT IS NOT ASKED, BECAUSE IT IS NOT ON THIS LINE. It stood in a slot and was
    # drawn at the band like everything beside it; it is a wagon inside the tile now, sized to
    # its frame's column and not to the band at all. Asking it here would be asking the line a
    # question about something that left it -- see the merchant block above for what it is held
    # to instead.
    # AND THE SEATS ARE THE SLOT MIDDLES, whatever is drawn in them.
    for k in range(len(body["seats"])):
        assert abs(body["seats"][k] - (body["x"] + body["at"][k] + box / 2)) < 1e-9, (
            "seat %d does not stand over the middle of slot %d" % (k + 1, k + 1))


@needs_node
def test_four_figures_fit_between_the_slots_they_stand_over(sweep):
    """The pitch is wider than the row allows a figure to be, so nobody overlaps anybody.

    DRAWN FIGURES ARE SIZED BY THE ROW AND PLACED BY THE SLOTS, and those are two different
    numbers. While the slots were as wide as the drawings they held, the gap between two of them
    could close to nothing and the people above them walked into each other -- which is what the
    even boxes fixed. This is the claim that replaced the cap drawFigures briefly grew: a quarter
    of the figure row is never wider than the distance between two slot middles.

    Falsify: narrow a slot to its drawing, or widen the figure row past the rectangle.
    """
    checked = 0
    for row in sweep:
        if row["centre"] or not row["plate"]["hasPlate"]:
            continue
        pl = row["plate"]
        seats = pl["seats"]
        if not seats or len(seats) < 2:
            continue
        pitch = seats[1] - seats[0]
        room = (pl["figRight"] - pl["figLeft"]) / 4
        assert room <= pitch + 1e-9, (
            "%s: the row allows a figure %g wide and the slots are %g apart, so two of them "
            "overlap" % (_tag(row), room, pitch))
        checked += 1
    assert checked > 500, "only %d lines were measured" % checked


@needs_node
def test_the_widest_drawing_on_the_board_still_fits_its_slot(tmpl, geo):
    """The box is sized FROM the widest drawing, which is the only order that works.

    ONE HEIGHT AND EVEN BOXES ARE TWO CLAIMS AND THEY CONSTRAIN EACH OTHER. Pick the box first
    and the broadest drawing -- a block of stone at 1.30 against a wheat stalk at 0.29 -- has to
    shrink to fit it, and shrinking takes its height with it: the set stops being one size, which
    was the whole point. So the height is whatever makes the widest drawing exactly fill a box,
    and every narrower one keeps air at its sides.

    THE SWEEP CANNOT SEE THIS. It drives placeFor with square drawings and a band handed to it,
    which is the arithmetic below the decision; bandFor is where the decision is, it reads the
    whole board to make it, and nothing else in this file runs it.

    Falsify: drop the divide by the widest aspect, or measure the merchant at the trade slider's
    size, which would shrink every icon on the board as it was dragged.
    """
    shapes = {"seal:a:actionA": 1.30, "seal:a:actionB": 0.29,
              "seal:b:actionA": 1.00, "seal:b:actionB": 0.90, "tithe:x": 1.21}
    duties = {"a": {"actions": 2, "tithe": "x", "actionA": {"seal": "seal:a:actionA"},
                    "actionB": {"seal": "seal:a:actionB"}},
              "b": {"actions": 2, "tithe": None, "actionA": {"seal": "seal:b:actionA"},
                    "actionB": {"seal": "seal:b:actionB"}}}
    merch_h = 1.4547
    body = _node("\n".join([
        "var GEO = %s;" % json.dumps({"duties": [{"slug": "a"}, {"slug": "b"}],
                                      "canvas": geo.as_dict()["canvas"],
                                      "ribbon": geo.as_dict()["ribbon"],
                                      "marks": geo.as_dict()["marks"]}),
        "var CELL_BORDER = %s;" % _decl(tmpl, "CELL_BORDER"),
        "var LINE_MIN_GAP = %s;" % _decl(tmpl, "LINE_MIN_GAP"),
        "var MERCHANT = {h: %s, src: \"\"};" % merch_h,
        "var SHAPES = %s;" % json.dumps(shapes),
        "var DUTIES = %s;" % json.dumps(duties),
        "var GRID = {merch: 200};",
        "function dutyOf(slug){ return DUTIES[slug]; }",
        # bandFor() ASKS EACH TILE WHAT IT CARRIES, so this harness needs a deal of its own and
        # the lookup that reads it -- the resource is the tile's now, not the duty's, and the
        # whole point here is that the widest drawing on the board is the tithe's. Declared after
        # the shared prelude's deal, which is what a later `var` assignment is for.
        "var DEAL = dealFrom({duty_tiles: %s});" % json.dumps(
            [{"position": 1, "position_name": "north", "duty": "a", "tithe": "x"},
             {"position": 2, "position_name": "north_east", "duty": "b", "tithe": None}]),
        _function(tmpl, "titheAt"),
        _function(tmpl, "mostActions"),
        _function(tmpl, "plateHeight"),
        _function(tmpl, "plateFor"),
        _function(tmpl, "lineShapes"),
        _function(tmpl, "bandFor"),
    ]), "(function(){ var P = plateFor(236, 165, 2); var L = bandFor(P); "
        "  return {band: L.band, box: L.box, span: P.span, gaps: P.gaps, most: P.most, "
        "          sz: P.sz}; })()")

    widest = max(list(shapes.values()) + [1 / merch_h])
    assert body["band"] * widest <= body["box"] + 1e-9, (
        "the widest drawing is %g wide at a band of %g and its box is %g, so it is drawn outside "
        "its own slot" % (body["band"] * widest, body["band"], body["box"]))
    assert body["band"] <= body["sz"] + 1e-9, (
        "the drawings are %g tall against a %g mark" % (body["band"], body["sz"]))
    n = body["most"] + 2
    g = (body["span"] - n * body["box"]) / body["gaps"]
    assert g >= float(_decl(tmpl, "LINE_MIN_GAP")) - 1e-9, (
        "the line comes out spaced %g apart, under its own minimum" % g)
    # AND THE TRADE SLIDER IS NOT ALLOWED TO DECIDE IT. This runs at 200%, where a merchant
    # measured at its drawn size would be the widest thing on the board by a distance.
    assert abs(body["band"] - min(body["sz"], body["box"] / widest)) < 1e-9, (
        "the band moved with the trade slider: %g" % body["band"])


@needs_node
def test_the_city_stands_its_people_at_the_same_pitch_as_a_duty(sweep):
    """The ninth rectangle has no line, and it spaces its four columns like the eight that do.

    IT HAD A SPREAD OF ITS OWN -- four figures and three gaps shared across the rectangle --
    which was the right answer while the duties had one too. The day the duties started standing
    their people over the slots on their own lines, the City became the one tile where the
    distance between two acolytes meant something different, and on a board whose whole job is
    comparing nine piles that is the worst place for an exception.

    SO IT BORROWS THE PITCH. Every cell in the wheel is the same size, so the line the City does
    not draw would have the same slots as the one next door; its four columns are centred on its
    middle at that spacing.

    Falsify: give the City its own spread again, or centre it on anything but the rectangle.
    """
    # THE SWEEP DOES NOT PLACE THE CITY -- it has no plate and no line -- so what is held here is
    # the number it borrows: a duty's seats are exactly one slot plus one gap apart, which is
    # what drawGrid centres four City columns on. The guard below holds that it reads it from
    # placeFor rather than working it out a second time.
    checked = 0
    for row in sweep:
        if row["centre"] or not row.get("plate") or not row["plate"]["hasPlate"]:
            continue
        pl = row["plate"]
        pitch = pl["box"] + pl["g"]
        seats = pl["seats"]
        if not seats:
            continue
        assert abs((seats[1] - seats[0]) - pitch) < 1e-9, (
            "%s: a duty's seats are %g apart and its slots are %g"
            % (_tag(row), seats[1] - seats[0], pitch))
        checked += 1
    assert checked > 500, "only %d lines were measured" % checked


def test_the_city_reads_its_pitch_off_a_line_rather_than_inventing_one(tmpl):
    """drawGrid is the one function the guards cannot call, so its source is asked instead.

    THE CITY'S FOUR COLUMNS ARE PLACED IN drawGrid, in the branch that returns before any line
    is drawn -- there is no plate, no marks and no resource on that rectangle. The pitch
    therefore has to come from placeFor, run against the City's own rectangle, or it is a second
    copy of the line's arithmetic living where nothing can compare it.

    Falsify: type a pitch into the City's branch, or spread its people across the rectangle.
    """
    body = _code(_function(tmpl, "drawGrid"))
    city = body[:body.index("GRIDPOS.city")]
    assert "placeFor(r, 1, false, null, LINE)" in city, (
        "the City no longer asks placeFor for the line it would have had:\n%s" % city[-600:])
    assert re.search(r"r\.seats\.push\(cmid \+ \(cs - 1\.5\) \* cpitch\)", city), (
        "the City's four columns are no longer centred on its middle at the line's own pitch")


def test_what_a_chosen_duty_wears_is_marked_in_one_place(tmpl):
    """TWO SWEEPS WITH THE SAME CONDITION IS HOW THIS PAIR CAME APART ONCE ALREADY.

    render() held the rule in full and drawGrid()'s post-rebuild sweep held `d.slug === S.duty`
    alone, so with a tithe taken one slider drag put the gold back on the grid cell while its own
    card stayed clear -- the two halves of one answer visibly disagreeing until the next render().
    Only the sliders call drawGrid() without a render() behind it, which is why no player met it
    and a tuning session did.

    SO THERE IS ONE SWEEP AND BOTH CALL IT. The mark gained the two icon frames when it left the
    line, and a second copy would have gained them in one place and not the other -- the same
    drift again, in a channel where it would look like a tile half-chosen.

    THE CARD BELOW IS NOT IN IT. The action row keeps the gold edge it has always had, because
    nothing pulses down there; render() sets that and markChosen does not touch it.

    THE TAKE TITHE BOX IS LEFT OUT ON PURPOSE. It asks `S.slot === TITHE_SLOT` directly, which is
    not this rule and not a copy of it: it is the other side of the same choice, and the box has
    no duty to be chosen for.

    Falsify: sweep the cells or the frames anywhere but markChosen; ask about S.duty directly;
    let either caller stop calling it.
    """
    mark = _code(_function(tmpl, "markChosen"))
    assert mark.count("dutyChosen(") == 2, (
        "markChosen no longer asks the one rule of both the cell and the frames: %s" % mark)
    assert '"#board .iplate"' in mark, (
        "the chosen duty's frames are not swept, so the mark lives on the line again: %s" % mark)
    # THREE TOGGLES, TWO OF THEM MARKCHOSEN'S. The cell and the frames are the wheel's pair; the
    # third is the action row's card, which keeps the gold edge it has always had. Counted so a
    # fourth -- a second sweep of either -- has to be deliberate.
    body = _code(tmpl)
    assert body.count('classList.toggle("sel", dutyChosen(') == 3, (
        "the chosen mark is set in %d places rather than the three"
        % body.count('classList.toggle("sel", dutyChosen('))
    for caller in ("render", "drawGrid"):
        assert "markChosen();" in _code(_function(tmpl, caller)), (
            "%s does not mark the chosen duty, so a %s without the other leaves it unsaid"
            % (caller, caller))
    assert not re.search(r'toggle\("sel",[^)]*S\.duty', body), (
        "something compares S.duty where it marks the chosen duty instead of asking dutyChosen()")


def test_the_action_row_wears_the_wheels_three_states(tmpl):
    """The cards and the Tithe box say rest, hover and chosen in the rectangles' own colours.

    THE TWO HALVES OF THE BOARD USED TO DISAGREE ABOUT WHAT AN EDGE MEANS. The nine rectangles
    have had three states since they replaced the wheel; the action row had one -- a card at rest
    carried no frame at all and hover was said entirely by the picture lifting -- so the only
    edge-state the row could show was the gold, and an edge meant "chosen" above the fold and
    "this is a thing" below it.

    AND IT IS ONE TOKEN, NOT TWO MATCHING NUMBERS. --edge and --edge-lit exist because four rules
    read them; --line already named the third. A guard that allowed the literals back would allow
    the row and the wheel to drift a shade apart, which is the failure that cannot be seen in a
    screenshot of either one alone.

    AND THE RECTANGLES REACH --edge THROUGH A SECOND NAME, which is still one token. A cell
    declares `--rest`, the colour its own edge sits at when nothing is happening, because the
    offer pulse has to put that edge back where it found it -- and the City does not rest where
    the other eight do. For a duty tile `--rest` IS `--edge`, which is what this follows; the hop
    is an indirection and not a second colour.

    OUTLINE ON THE ROW, BORDER ON THE RECTANGLES, AND THAT ASYMMETRY IS LOAD-BEARING. `.art` is
    overflow:hidden round an image at width:100%, so a border on it would rescale fourteen
    pictures geometry.py owns the size of. The colours are shared; the property carrying them
    cannot be.

    `.panel` HAS LEFT THE ROW. The Take Tithe box wore all three of these states and was the
    second reader of every token below; it is not drawn in v2, so the row is the two cards.

    Falsify: type a literal back into any of the six declarations, or give the row a border.
    """
    root = _rule(tmpl, ":root")
    assert root.get("--edge") and root.get("--edge-lit"), (
        "the rest and hover edges are no longer names, so nothing holds the row and the wheel "
        "to one pair of colours: %s" % {k: v for k, v in root.items() if "edge" in k})

    cell = _rule(tmpl, ".dcell")
    assert cell.get("border") == "2px solid var(--rest)", (
        ".dcell no longer draws its rest edge from the name it rests on: %s" % cell.get("border"))
    assert cell.get("--rest") == "var(--edge)", (
        ".dcell's resting edge no longer resolves to --edge, so the row and the wheel can drift "
        "a shade apart: %s" % cell.get("--rest"))
    assert _rule(tmpl, ".art").get("outline") == "2px solid var(--edge)", (
        ".art no longer draws its rest edge from --edge: %s" % _rule(tmpl, ".art").get("outline"))

    assert _rule(tmpl, ".art:hover").get("outline-color") == "var(--edge-lit)", (
        "the row's hover no longer comes from --edge-lit")
    assert _rule(tmpl, ".art.sel").get("outline-color") == "var(--line)", (
        "the row's chosen edge no longer comes from --line")

    # AND THE WHEEL NO LONGER WEARS EITHER OF THOSE ON ITS LINE. Both states shared the bottom
    # edge with the offer pulse, which is an ANIMATION and outranks them -- so the pulse had to
    # be scoped to stand down under them, and a tile that was chosen and on offer showed nothing.
    # Hover left the rectangles; chosen moved into the two icon frames. --edge-lit and --line are
    # still one pair of names, still read by the row, and --line is still what the pulse breathes
    # towards, which is what keeps the two halves of the board speaking one language.
    # ASKED OF THE STYLESHEET WITH ITS PROSE STRIPPED. The comment that retired this rule names
    # it, as it has to: a guard that reads an explanation as a declaration fails on the writing
    # up rather than on the code.
    assert ".dcell.lit" not in _rule_free(tmpl), (
        "hover is back on the rectangles, in the channel the pulse needs")
    assert "border-color" not in _rule(tmpl, ".dcell.sel"), (
        "the chosen rectangle is drawing an edge again, which is the pulse's line: %s"
        % _rule(tmpl, ".dcell.sel"))
    assert _rule(tmpl, ".iplate.sel").get("background") == "var(--plate-sel-ground)", (
        "the chosen duty's frames are not washed, so nothing says which tile is chosen")
    assert "var(--line)" in _code(tmpl), (
        "--line has no reader left, so the gold the pulse breathes towards is unnamed")

    # AND THE ROW KEEPS ITS LAYOUT OUT OF IT. A border here would rescale fourteen pictures.
    assert "px solid var(--edge)" not in _rule(tmpl, ".art").get("border", ""), (
        ".art draws its rest edge with a border, which changes the box")
    # AND `.panel` IS GONE RATHER THAN QUIETLY STILL HERE. The rules styled one element, the
    # Take Tithe box, and a stylesheet that goes on describing an object the page stopped
    # drawing is how a board ends up with two of it.
    assert not re.search(r"^\.panel[.:{ ]", _code(tmpl), re.M), (
        "the Take Tithe box's panel rules are still in the stylesheet")


def test_the_card_crossfades_between_its_two_pictures(tmpl):
    """Rest is the cold picture, hover is 65% of the colour one, chosen is all of it.

    ONE DRAWING, TWO FILES, AND NO THIRD STATE TO PAINT. The cold layer is a luminance-to-palette
    grade of the colour one -- nothing resized or regenerated -- so the two sit pixel over pixel
    and an opacity between them reads as colour arriving rather than as two pictures dissolving.
    tests/layout_lab/test_board_v2_attribution.py holds that claim by re-running the transform.

    65% IS NOT A SATURATION OF 65% and the two cannot be swapped. This is 65% of the colour
    picture over 35% of the cold one; a saturation filter moves each pixel along its own hue axis
    and cannot reach this palette at all, which is the whole reason there are two files to ship.

    ORDER CARRIES THE PRECEDENCE, because all four rules weigh the same. Hover before chosen, so
    a chosen card under the pointer stays in full colour; both before `nocold`, so an action
    whose cold layer is missing shows its colour picture outright instead of fading to nothing.

    Falsify: reorder the three rules, or let the pictures lay out in flow instead of on top of
    each other.
    """
    base = _rule(tmpl, ".art img")
    assert base.get("position") == "absolute" and base.get("inset") == "0", (
        "the two pictures no longer share one rectangle, so they stack in flow: %s" % base)
    assert _rule(tmpl, ".art img.hot").get("opacity") == "0", "the card does not open cold"
    assert _rule(tmpl, ".art:hover img.hot").get("opacity") == ".65", "hover is not 65% colour"
    assert _rule(tmpl, ".art.sel img.hot").get("opacity") == "1", "chosen is not full colour"
    assert _rule(tmpl, ".art.nocold img.hot").get("opacity") == "1", (
        "an action with no cold twin no longer shows its colour picture, so it draws as blank")

    css = _rule_free(tmpl)
    hover, sel, nocold = (css.index(".art:hover img.hot"), css.index(".art.sel img.hot"),
                          css.index(".art.nocold img.hot"))
    assert hover < sel < nocold, (
        "the crossfade rules are out of order, so hover beats chosen or a missing twin fades: "
        "hover@%d sel@%d nocold@%d" % (hover, sel, nocold))

    draw = _code(_function(tmpl, "render"))
    assert 'a.art.replace("art:", "cold:")' in draw, (
        "the cold twin is no longer found from the colour key, so an action that gains a layer "
        "has to be taught about somewhere else as well")
    assert 'classList.toggle("nocold", !cold)' in draw, (
        "nothing tells the card whether it has a cold twin")
    assert draw.index('classList.toggle("nocold"') < draw.index("if (has){"), (
        "`nocold` is set inside the branch that has a picture, so a card that loses its twin "
        "keeps the old answer -- innerHTML clears children, not classes")
    assert draw.index('ci.className = "cold"') < draw.index('im.className = "hot"'), (
        "the colour picture is appended first, so the cold one covers it and nothing fades")


def test_the_icon_slider_resizes_without_moving_anything(tmpl):
    """One number sizes the duty line's marks AND its resource, and no column moves.

    THE COLUMNS ARE WHAT THE ACOLYTES ARE ALIGNED TO. p1 stands over the first mark, p2 over the
    second, p3 over the merchant and p4 over the resource, and that alignment is the whole reason
    the line was rebuilt as four even slots. A size control that shifted a slot would quietly undo
    it -- and would do it on a slider, where nobody is looking at the figures.

    SO THE SCALE GOES INTO inkAt(), WHICH CENTRES THE INK IN ITS SLOT. A slot's middle is
    `at[k] + box/2` and does not mention the scale at all, so the centre is invariant by
    construction; this runs it rather than reading it, at sizes either side of 100.

    ONE SLIDER, NOT TWO. The marks and the resource share a line and are read against each other
    -- a duty's actions and what it hands out are meant to be the same weight -- so both callers
    take the same iconScale(). Two numbers would let that be broken by moving one of them.

    Falsify: pass a literal 1 back into either caller, give the resource its own slider, or make
    inkAt place the ink from an edge rather than from the middle.
    """
    prelude = "\n".join([
        "var GRID = {icon: 100};",
        _function(tmpl, "iconScale"),
        _function(tmpl, "inkAt"),
        # markAt and titheMarkAt ask iconScale() for the icon slider, so it travels with
        # them: a prelude that slices a function without what it calls fails in node with
        # a ReferenceError and takes the whole fixture -- and 38 tests -- down with it.
        _function(tmpl, "iconScale"),
        "var P = {line: {band: 40, box: 60, at: [0, 70, 140, 210]}, shapes: [1.4, 0.8, 1, 1.1]};",
        "function mid(k, pct){ GRID.icon = pct; var i = inkAt(P, k, iconScale());"
        "  return {c: i.x + i.w / 2, h: i.h, w: i.w}; }",
    ])
    got = _node(prelude, "[[0,1,2,3].map(function(k){ return mid(k, 100).c; }),"
                         " [40, 60, 100, 160, 200].map(function(p){ return mid(2, p); })]")
    centres, sizes = got
    for pct in (40, 60, 160, 200):
        moved = _node(prelude, "[0,1,2,3].map(function(k){ return mid(k, %d).c; })" % pct)
        for k, (a, b) in enumerate(zip(centres, moved)):
            assert abs(a - b) < 1e-9, (
                "slot %d's middle moves from %g to %g at icons %d%%, so the acolyte standing "
                "under it no longer lines up" % (k, a, b, pct))
    # and it actually resizes, in proportion, or the slider is a number that does nothing
    for (pct, got_) in zip((40, 60, 100, 160, 200), sizes):
        assert abs(got_["h"] - 40 * pct / 100.0) < 1e-9, (
            "icons %d%% gave an ink height of %g against the band's 40" % (pct, got_["h"]))

    body = _rule_free(tmpl)
    assert "inkAt(P, k, iconScale())" in body, (
        "the duty marks no longer take the icon slider")
    assert "inkAt(P, P.line.w.length - 1, iconScale())" in body, (
        "the tile's tithe resource no longer takes the icon slider, so the line can be sized "
        "into disagreeing with itself")
    assert body.count("function iconScale()") == 1, "the scale is stated more than once"
    assert 'id=rIcon' in body and 'id=vIcon' in body, "the slider is not on the page"




def test_every_icon_the_board_ships_is_one_flat_cream(gen):
    """What gets DRAWN is one colour, asked of the winners rather than of the folders.

    THE BOARD HAS ONE CREAM AND IT IS A CONSTANT. tools/duty_art/knockout_icons.py holds
    CREAM = (248, 236, 201), averaged over the bright pixels of the original set, and the reason
    it is a constant rather than a per-file choice is that the spread BETWEEN icons must stay
    smaller than the spread inside any one of them. One icon a shade off reads as a mistake on
    the board and as nothing at all in a file listing.

    IT HAS ALREADY HAPPENED ONCE. Of the eighteen icons delivered on 2026-11-28, sixteen were
    exactly on the cream and two were not: the Cornucopia arrived around (245,228,193) with some
    1,120 tones in its opaque pixels and a mean ink luminance of 229 against the others' 236.
    Nothing would have failed; it would simply have been duller than its neighbours for as long
    as anybody failed to notice. Both were flattened before filing, and this is what makes that
    permanent rather than a thing that was done once.

    THE WINNERS, NOT THE FOLDERS, and that distinction is the whole design of this guard. The
    v01 files under tokens/resources/icons/ and controls/icons/ are the DRAWN originals, dark
    field and all, kept as the sources their cut-outs came from -- seven files that are correctly
    not cream. Asking the folders would either fail on those or need a skip list that goes stale.
    So the generator is asked which file actually wins each slot, exactly as it is asked when
    somebody wants to know which picture a slot is drawing.

    Falsify: file an icon a shade off the cream, or one with tonal variation in its ink.
    """
    np = pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")
    assets = gen.assets
    cream = _cream_constant()

    winners = {}
    _, seal_by_duty, _ = assets.bundled_seals()
    for duty, slots in seal_by_duty.items():
        for slot, info in slots.items():
            winners["seal:%s:%s" % (duty, slot)] = info[1]
    found = {}
    for name in winners.values():
        hits = sorted(assets.ART_DIR.rglob(name))
        assert hits, "the generator named %s and it is not in the tree" % name
        found[name] = hits[0]
    for key in ("wheat", "stone", "silver", "cornucopia"):
        picks = sorted(f for f in (assets.BOARD / "tokens" / "resources" / "icons")
                       .glob("resource_%s_icon_v*" % key)
                       if f.suffix.lower() in set(assets.image_suffixes()))
        assert picks, "no %s resource icon at all" % key
        found[picks[-1].name] = picks[-1]          # the highest version is what bundled_tithe takes

    assert len(found) >= 18, "only %d shipped icons were found to check" % len(found)
    bad = []
    for name, f in sorted(found.items()):
        a = np.array(Image.open(f).convert("RGBA"))
        ink = a[:, :, :3][a[:, :, 3] > 0]
        tones = np.unique(ink.reshape(-1, 3), axis=0)
        if len(tones) != 1 or tuple(int(v) for v in tones[0]) != cream:
            bad.append("%s: %d tone(s), most common %s"
                       % (name, len(tones),
                          tuple(int(v) for v in tones[0]) if len(tones) else None))
    assert not bad, (
        "%d shipped icon(s) are not the one cream %s:\n  %s"
        % (len(bad), cream, "\n  ".join(bad)))


def _cream_constant():
    """CREAM, read out of the cutter rather than typed here, so there is one source for it."""
    src = (ROOT / "tools" / "duty_art" / "knockout_icons.py").read_text(encoding="utf-8")
    m = re.search(r"^CREAM\s*=\s*\((\d+),\s*(\d+),\s*(\d+)\)", src, re.M)
    assert m, "knockout_icons.py no longer declares CREAM, so nothing names the board's one cream"
    return tuple(int(g) for g in m.groups())


# =================================================================================================
# THE SOW MAY CONTINUE HERE. The board had marks for "your people are here" (both films), "this
# one is chosen" (gold, and the ground with it) and "you are pointing at this" (the lit edge). It
# had nothing for the one question sowing actually asks, which is where the next acolyte may go.
# =================================================================================================


def _keyframes(text: str, name: str) -> str:
    """One @keyframes block, comments stripped, as written.

    Read as text and not through `_rule`, which takes a rule and these are a rule of rules.
    """
    body = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    m = re.search(r"@keyframes\s+%s\s*\{(.*?\})\s*\}" % re.escape(name), body, re.S)
    assert m, "the template declares no @keyframes %s" % name
    return m.group(1)


def test_the_offer_pulse_moves_the_line_and_never_its_width(tmpl):
    """COLOUR ONLY, BECAUSE BORDER WIDTH IS GEOMETRY ON THIS BOARD.

    Everything inside a cell is placed against the PADDING box, which is why taking the frame
    off makes three edges transparent rather than removing them -- `border:none` would hand the
    cell back 4px each way and move the plate, the parchment and the whole figure row. The floor
    mark this descends from, on the sow page, was "lit AND WIDENED". Only the light can travel
    here, and a guard is the only thing standing between that sentence and someone widening it.

    AND IT TRAVELS BETWEEN TWO NAMED COLOURS, not between two literals. The far end is the gold
    that already means chosen, which is the whole idea: a tile on offer is rehearsing the state
    it would reach if you clicked it. The near end is wherever that cell's edge sits at rest,
    which is not the same hue on all nine -- see the City.

    Falsify: animate `border-bottom-width`, `height` or `padding`; peak at a hard-coded gold;
    return to a hard-coded `--edge`.
    """
    frames = _keyframes(tmpl, "offer")
    props = set(re.findall(r"([-a-z]+)\s*:", frames))
    assert props == {"border-bottom-color"}, (
        "the pulse moves something other than the colour of the bottom edge, and anything that "
        "changes a cell's size moves everything inside it: %s" % sorted(props))
    assert "var(--rest)" in frames, (
        "the pulse no longer returns the edge to where that cell rests: %s" % frames)
    assert "var(--line)" in frames, (
        "the pulse no longer reaches the gold that means chosen, which is the thing that makes "
        "it legible without being learnt: %s" % frames)


def test_a_tile_on_offer_pulses_whatever_else_is_true_of_it(tmpl):
    """IT USED TO STAND DOWN, AND THE STANDING DOWN WAS THE BUG.

    A running animation outranks every normal declaration in the cascade, so while hover and
    chosen also lived on the bottom edge the pulse had to be scoped `:not(.lit):not(.sel)` or it
    would have swallowed both. The cost was not stylistic. MEASURED ON THE BOARD: with a Dormitory
    return being asked, the engine offered two tiles and the board drew one, because the other was
    the chosen duty and sat at flat --line -- the colour the pulse breathes towards, so it read as
    a tile frozen at the top of its cycle. Pointing at an offered tile stopped its pulse too.
    The board was under-reporting the engine in a state anyone could reach, since it opens with a
    duty chosen and Beginning of Turn keeps it chosen.

    BOTH OF THOSE STATES HAVE LEFT THE LINE, so there is nothing to defer to and the scoping is
    gone -- from the live rule and from the reduced-motion one, which re-states the selector.

    Falsify: scope either rule again; let anything else declare a bottom-edge colour on a cell.
    """
    live = ".dcell.offer"
    assert tmpl.count(live + "{") == 2, (
        "the pulse rule and its reduced-motion twin are not both written plainly; found %d of "
        "`%s{`" % (tmpl.count(live + "{"), live))
    bare = _rule_free(tmpl)
    assert ":not(.lit)" not in bare and ":not(.sel)" not in bare, (
        "the pulse is being stood down again, so a chosen or pointed-at tile on offer would stop "
        "saying it is on offer")
    rule = _rule(tmpl, live)
    assert rule.get("animation", "").startswith("offer "), (
        "the offered tile no longer runs the offer animation: %s" % rule)


def test_every_cell_declares_the_edge_the_pulse_returns_it_to(tmpl):
    """THE CITY RESTS ON A DIFFERENT COLOUR, AND IT IS OFFERED LIKE ANY OTHER STEP.

    Acolytes are sown TO the City and THROUGH it, so as a step on a route it is not special --
    which is new, because in every other way it is: it takes no pointer and never wears `lit` or
    `sel`, so the eight things you may pick stay eight. Its edge is the old City panel's #46413a
    rather than `--edge`.

    SO THE RESTING COLOUR IS A VARIABLE AND NOT A KEYFRAME LITERAL. A hue written into
    `@keyframes` would be right for eight tiles and wrong for the ninth, and the ninth is the one
    at the middle of every route. Each cell says where its own edge sits and the animation puts
    it back there.

    AND THE BORDER READS THAT SAME VARIABLE, so a cell cannot rest on one colour and return to
    another -- which is what a second copy of #46413a would eventually mean.

    Falsify: hard-code either end of the pulse; set the City's border without setting `--rest`;
    set `--rest` to something the border does not use.
    """
    cell = _rule(tmpl, ".dcell")
    assert cell.get("--rest") == "var(--edge)", (
        "a duty tile no longer names the edge it rests on: %s" % cell)
    assert "var(--rest)" in cell.get("border", ""), (
        "a duty tile's border no longer draws the colour it says it rests on: %s" % cell)

    centre = _rule(tmpl, ".dcell.centre")
    assert centre.get("--rest") == "#46413a", (
        "the City no longer names its own resting edge, so the pulse would return it to a duty "
        "tile's colour and the middle of the wheel would change hue every cycle: %s" % centre)
    assert centre.get("border-color") == "var(--rest)", (
        "the City's border and the colour it rests on are two separate statements again, which "
        "is one edit away from disagreeing: %s" % centre)


def test_the_offer_sweep_covers_the_same_nine_the_mist_does(tmpl):
    """ONE LIST OF THE NINE, WALKED THE SAME WAY TWICE.

    `markStanding` reaches the City by putting it in the list rather than by a second loop after
    the eight, and the comment there says why: nothing in it knows the City is special beyond the
    fact that it is in the list. The offers want exactly that shape, for a different reason --
    the City is a sow step like any other -- and a sweep that walked only `GEO.duties` would
    silently never light the middle of the wheel, which is where most routes bend.

    A SWEEP AND NOT A TOGGLE WHERE THE CHANGE HAPPENS. The sliders rebuild these nine elements on
    every input event, so a class set once when the offer was made is gone the next time anything
    moves. That is also why `render()` calls it.

    Falsify: drop the City from the list; set the class at the click instead of sweeping; stop
    calling it from the redraw.
    """
    sweep_code = _code(_function(tmpl, "markOffers"))
    assert "concat([CITY_SLOT])" in sweep_code, (
        "the offer sweep no longer includes the City, so the one tile every route bends through "
        "can never be shown as a step: %s" % sweep_code)
    assert 'classList.toggle("offer"' in sweep_code, (
        "the sweep no longer sets the class the stylesheet animates: %s" % sweep_code)
    assert "concat([CITY_SLOT])" in _code(_function(tmpl, "markStanding")), (
        "the mist has stopped walking the nine this way, so the two sweeps no longer agree "
        "about what the board's list of places is")
    assert "markOffers()" in _code(_function(tmpl, "drawGrid")), (
        "the redraw no longer runs the offer sweep, so a rebuild -- which is every nudge of a "
        "slider -- would drop the marks until something else happened to set them again. "
        "Asked of drawGrid and not of the file, because the control calls it too and a "
        "membership test over the whole template is answered by that second call alone")


def test_a_turn_is_one_thing_a_copy_can_be_taken_of(tmpl):
    """WHERE A RECORDING HAS GOT TO WAS FIVE LOOSE GLOBALS, AND NINE FUNCTIONS WROTE THEM.

    Four of those nine each carried their own list of what to put back, and the lists did not
    agree -- which is correct in places and was indistinguishable from a mistake everywhere:
    `commitTurn` keeps the leaf on purpose, `stopRecordedSow` kept the leaf and the shown
    question by not mentioning them, and nothing said which of those was a decision. Worse, a
    turn's state being in two places meant no copy of a turn could be taken at all, and taking
    one is what restarting a phase is.

    SO THE WALK IS ONE OBJECT AND `setWalk` SETS ALL OF IT. Anything a caller does not name goes
    back to nothing, so a site that KEEPS something has to say so, and the saying is where the
    reason goes.

    THIS GUARD IS ASKED OF THE OBJECT, NOT OF A LIST TYPED IN HERE. It reads the declaration,
    sends a sentinel through every field it finds, and requires each one to arrive -- so a sixth
    field added to the walk and forgotten in `setWalk` fails here rather than in whichever reset
    quietly stopped clearing it.

    Falsify: add a field to the walk and not to setWalk; make setWalk merge rather than replace;
    put a second hand-written reset back in any function.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    declared = _decl(tmpl, "WALK")

    got = _node("\n".join([
        "var DECLARED = %s;" % declared,
        "var WALK = %s;" % declared,
        _function(tmpl, "setWalk"),
        """
        function everyField(){
          var keys = Object.keys(DECLARED).sort(), sent = {};
          keys.forEach(function(k, i){ sent[k] = "sentinel-" + i; });
          setWalk(sent);
          var carried = keys.filter(function(k){ return WALK[k] === sent[k]; }).sort();
          var extra = Object.keys(WALK).filter(function(k){ return keys.indexOf(k) < 0; });
          // AND AN EMPTY CALL IS THE DECLARED STATE, which is what every reset site now uses.
          setWalk();
          var bare = {};
          Object.keys(WALK).forEach(function(k){ bare[k] = WALK[k]; });
          return {keys: keys, carried: carried, extra: extra, bare: bare, declared: DECLARED};
        }
        """]), "everyField()")

    assert got["keys"], "the walk declares no fields at all"
    assert got["carried"] == got["keys"], (
        "setWalk does not carry every field of the walk: %s arrived of %s, so a caller naming "
        "one of the others would be silently ignored"
        % (got["carried"], got["keys"]))
    assert got["extra"] == [], (
        "setWalk puts fields on the walk that it does not declare: %s" % got["extra"])
    assert got["bare"] == got["declared"], (
        "setWalk with nothing named does not leave the walk as it is declared -- %s against %s "
        "-- so the resets that call it leave something standing from the walk before"
        % (got["bare"], got["declared"]))

    # AND NO FUNCTION KEEPS A SECOND LIST. Setting one field is moving a walk along, which is
    # what sowStep and relocStep do; setting two or more of them to nothing is a reset written
    # out by hand, and that is the thing that disagreed in four places.
    page = _code(tmpl)
    for name in sorted(set(re.findall(r"^function (\w+)\(", page, re.M))):
        body = _code(_function(tmpl, name))
        blanked = re.findall(r"WALK\.(\w+) = (?:null|\"\"|'')\s*;", body)
        assert len(blanked) < 2, (
            "%s puts the walk down a field at a time (%s), which is a second list of what a walk "
            "is -- setWalk sets all of it, and names whatever is kept"
            % (name, ", ".join(blanked)))

    # AND THE OLD LOOSE GLOBALS DO NOT COME BACK, under their own names or beside the object.
    for old in ("SOWAT", "SOWREL", "SOWLEAF", "SOWSHOWN", "SOWWHY"):
        assert not re.search(r"\b%s\b" % old, tmpl), (
            "%s is back as a global of its own, so the walk is in two places again" % old)


def test_the_board_can_always_be_put_back_the_way_it_opened(tmpl):
    """A LAB NEEDS A WAY BACK MORE THAN IT NEEDS ANOTHER WAY FORWARD.

    This replaced the offer toggle, which was the wrong control twice over: it marked a tile
    from a picker naming a different tile from the one just clicked, into a set that kept
    everything ever pressed. The engine's recording says where a sow may go now, which is what
    that control was standing in for. What was actually missing was the undo.

    TAKEN, NOT DESCRIBED. The opening is seeded in several places -- the demo deal, the slot the
    first duty resolves to, the seat, the size of the table -- and a reset listing what to put
    back is a second copy of all of it, correct until somebody adds a fifth thing to the opening
    and not to the list. So it copies whatever is there once the seeding has run, which means
    the capture has to happen after the seeding and before anything can be clicked.

    AND THE WALK IS PUT DOWN WITH IT. Where a recording has got to is not part of S -- it is
    about the recording, not the board -- so a reset that only restored S would hand back an
    opening board with the engine still mid-sow across it.

    AND THE SLIDERS ARE LEFT ALONE, which is the one deliberate exception: they are the
    arrangement being tuned, not the state being played with, and throwing away an afternoon of
    them would make the button a trap rather than an undo.

    AND THE GUARD ITSELF USED TO BE THE LIST. It required each key to be NAMED in the snapshot,
    which is exactly the second copy the paragraph above argues against: it passed on eleven keys
    written out by hand, and it would have passed on twelve the day a thirteenth was added. So it
    is asked of the copy instead, with a key in S that the page's source never mentions -- which
    only a snapshot that takes whatever is there can bring back.

    AND THERE IS NO LONGER ANYTHING LEFT OUT. A copy used to skip one field -- the lab's own edit
    mode, which would have dropped a file picker over somebody's board had a reset put it back.
    Picture replacement has gone off this board, every field in S is part of the turn, and the
    list of exceptions went with it rather than staying as an empty array no mutation could
    falsify. The sliders are still left alone, and still by living OUTSIDE S, which is why they
    never appeared on that list either.

    Falsify: list the keys to restore; capture before the seeding or after a click is possible;
    leave WALK.at running; put the sliders in the snapshot.
    """
    assert "bOffer" not in tmpl, (
        "the offer toggle is back: it offered the tile the picker named rather than the one you "
        "clicked, and never cleared, which is what made the sow unusable by hand")
    if shutil.which("node") is None:
        pytest.skip("node is not installed")

    remember = _code(_function(tmpl, "rememberOpening"))
    assert "snapTurn()" in remember, (
        "the opening is not the one copy a turn is taken as: %s" % remember)
    assert "GRID" not in _code(_function(tmpl, "snapTurn")), (
        "the sliders are in the snapshot, so a reset would throw away the arrangement being "
        "tuned rather than the state being played with")

    board = {"occupancy": {"clerical": ["p1"]}, "hand": [], "offers": {"taxation": 1},
             "duty": "taxation", "slot": None, "tithe": None, "seat": "p1", "players": 4,
             "phase": "sow", "city": 2, "merchant": 3}
    walk = {"at": "0/1", "rel": 2, "leaf": "0/1/2", "shown": "done", "why": "no room"}
    got = _node("\n".join([
        # A KEY THE PAGE NEVER NAMES, which is the whole claim: a snapshot that lists what to put
        # back cannot bring this one home, and nor can one that lists what to leave out.
        "var S = %s;" % json.dumps(dict(board, unnamedByTheSource="kept")),
        "var WALK = %s;" % json.dumps(walk),
        _function(tmpl, "setWalk"), _function(tmpl, "snapTurn"),
        _function(tmpl, "restoreTurn"),
        """
        function roundTrip(){
          var snap = snapTurn(), took = JSON.parse(snap);
          // and then an afternoon in the lab happens to all of it
          S.occupancy = {}; S.offers = {}; S.duty = null; S.phase = "ready"; S.merchant = 7;
          S.unnamedByTheSource = "lost"; S.hand = ["p1"];
          setWalk({at: "somewhere else"});
          var back = restoreTurn(snap);
          return {keys: Object.keys(took.board).sort(), walkTaken: took.walk, back: back,
                  board: S, walk: WALK};
        }
        """]), "roundTrip()")

    want = sorted(list(board) + ["unnamedByTheSource"])
    assert got["keys"] == want, (
        "the copy is not of whatever is in S: it took %s where S held %s" % (got["keys"], want))
    assert got["walkTaken"] == walk, (
        "the copy leaves the walk out, so a reset would hand back an opening board with the "
        "engine still mid-sow across it: %s" % got["walkTaken"])
    assert got["back"] is True
    for key, value in board.items():
        assert got["board"][key] == value, (
            "%r came back as %r rather than %r" % (key, got["board"][key], value))
    assert got["board"]["unnamedByTheSource"] == "kept", (
        "a key the page's source never names did not come back, so the snapshot is a list of "
        "keys again and the next thing added to a turn will quietly stop being restored")
    assert got["walk"] == walk, (
        "the walk did not come back whole: %s" % got["walk"])

    restore = _code(_function(tmpl, "restoreTurn"))
    assert "for (k in o.board) S[k] = o.board[k];" in restore, (
        "the restore names the keys it puts back rather than putting back what it took, which "
        "is the copy that goes stale the next time the opening grows: %s" % restore)
    assert "WALK = o.walk" in restore, (
        "the walk is not carried in the copy, so a reset would leave a half-walked recording "
        "running over an opening board -- the opening's copy is taken with nothing running, so "
        "restoring it is also what puts a walk down: %s" % restore)

    boot = _code(_function(tmpl, "draw"))
    # AND THE PHASE'S AND THE TURN'S COPIES ARE TAKEN WITH IT. This pinned the two lines either
    # side of rememberOpening as one string, which broke the moment anything correct was added
    # between them -- and what was added is the arming the two restarts need to be alive on a
    # freshly opened board. Stated as an ORDER now rather than as a spelling: seeded, then
    # copied, then drawn.
    for call in ("rememberOpening();", "armTurn();", "drawGrid();", "wireGrid();"):
        assert call in boot, "the boot no longer calls %s:\n%s" % (call, boot)
    assert boot.index("rememberOpening();") < boot.index("armTurn();"), (
        "the turn's copy is taken before the opening is remembered:\n%s" % boot)
    assert boot.index("armTurn();") < boot.index("drawGrid();"), (
        "the copies are taken after the board has been drawn from, so they are a state somebody "
        "could already have played with:\n%s" % boot)


def _hex(value: str) -> tuple:
    v = value.strip().lstrip("#")
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))


def _lum(rgb) -> float:
    """Relative luminance, the ordinary weighting. Used only to compare two colours here."""
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _ground(root: dict, token: str) -> tuple:
    """What `--<token>-ground` actually renders as, composited the way the board composites it.

    A frame's ground is `color-mix(in srgb, <base> <alpha>, transparent)` painted over the film
    black behind the tiles, so THE TOKEN IS NOT THE COLOUR ANYBODY SEES -- the measured plain
    frame is rgb(13,18,23) where its base is #151E25. Resolved here rather than asserted on the
    base, because the base is not what the eye compares.
    """
    alpha = float(root["--tile-alpha"].strip().rstrip("%")) / 100.0
    back = _hex(root["--film-black"])
    base = _hex(root[token])
    return tuple(alpha * base[i] + (1 - alpha) * back[i] for i in range(3))


def test_the_four_frame_grounds_are_a_ladder_and_keep_their_edge(tmpl):
    """A FRAME HAS FOUR GROUNDS NOW, AND THEY HAVE TO STAY ONE KIND OF OBJECT.

    Plain, the Merchant's tile, the chosen duty's two frames, and the tile that is both. Four
    named values in one channel is not the overloading this board worries about -- that is three
    MEANINGS sharing one value, which is what the bottom edge had. This is one meaning per value,
    with the combination named rather than left to whichever rule the cascade reached last.

    THE RULE THEY ALL KEEP IS THE EDGE'S. Measured at 4x, every frame's border is rgb(42,39,33)
    and nothing changes it; what the Merchant's wash changed was the POLARITY -- its fill came out
    at luminance 47.2 against the edge's 39.2, so a line that is lighter than its panel everywhere
    else became darker than it there. The colour of the edge never moved. It read as a different
    kind of object because the relationship did, which is why the fix was the ground and not the
    border, and why this is a comparison and not a constant.

    AND A LADDER, so the four are told apart by more than hue: every state is lighter than plain,
    and the overlap sits between the two it is made of.

    Falsify: brighten any ground past its own edge; make the Merchant's and the chosen tile's the
    same weight; put the overlap outside the pair it combines.
    """
    root = _rule(tmpl, ":root")
    edge = _lum(_hex(root["--plate-edge"]))
    grounds = {name: _lum(_ground(root, "--plate" + suffix))
               for name, suffix in (("plain", ""), ("merchant", "-trade"),
                                    ("chosen", "-sel"), ("both", "-trade-sel"))}

    for name, lit in grounds.items():
        assert lit < edge, (
            "the %s frame's ground is lighter than the edge round it (%.1f against %.1f), so its "
            "border reads as cut into the panel rather than drawn round it" % (name, lit, edge))

    assert grounds["plain"] < grounds["merchant"], (
        "the Merchant's tile is no lighter than an ordinary one: %s" % grounds)
    assert grounds["plain"] < grounds["chosen"], (
        "a chosen tile's frames are no lighter than an ordinary one's: %s" % grounds)
    assert grounds["merchant"] < grounds["both"] < grounds["chosen"], (
        "the ground for a chosen tile the Merchant is standing on is not between the two it is "
        "made of: %s" % grounds)
    # AND THE FOUR ARE ACTUALLY FOUR. Two tokens that resolve to the same weight would leave the
    # pair to be told apart by hue alone, at the bottom of the range where hue carries least.
    weights = sorted(grounds.values())
    assert all(b - a > 1.5 for a, b in zip(weights, weights[1:])), (
        "two of the four grounds land on the same weight: %s" % grounds)


def test_both_frames_of_the_chosen_duty_are_lit_and_they_know_whose_they_are(tmpl):
    """BOTH ICONS ARE LIVE ON A CHOSEN TILE, so lighting one frame states half of it.

    A chosen duty offers its action and its tithe. Marking the action frame alone would read as
    "the action is the chosen thing", which is a different claim and a wrong one -- and on
    Taxation, which carries no tithe counter and therefore has no resource frame at all, marking
    the resource frame alone would say nothing whatsoever.

    AND THE FRAMES ARE SWEPT BY NAME, because they are children of #board rather than of the
    cell: they are positioned over the grid, not laid out inside it, so a descendant selector
    cannot reach them from the cell's own class. They carry `data-duty` the way the seals and the
    resource marks already do.

    Falsify: mark one frame; parent the mark to the cell and rely on inheritance; drop the
    data-duty so the sweep matches nothing.
    """
    grid = _code(_function(tmpl, "drawGrid"))
    # WITH THE CONDITION, NOT JUST THE ASSIGNMENT. "a plate is told whose it is" and "a plate is
    # told whose it is whenever there is one" are different claims, and only the second is what
    # the sweep depends on.
    assert "if (hasPlate) plate.dataset.duty = d.slug;" in grid, (
        "the action plate does not say whose it is on every tile that has one, so the sweep "
        "cannot find it")
    assert "tf.dataset.duty = d.slug;" in grid, (
        "the resource frame does not say whose it is, so the sweep cannot find it")
    mark = _code(_function(tmpl, "markChosen"))
    assert 'querySelectorAll("#board .iplate")' in mark, (
        "the sweep no longer reaches the frames where they actually live: %s" % mark)
    assert "f.dataset.duty" in mark, (
        "the sweep does not ask a frame whose it is: %s" % mark)
    # AND THE STYLESHEET LIGHTS BOTH, which is the same claim at the other end: `.iplate` is both
    # the action plate and the resource frame, and only `.trade` has ever told them apart.
    assert _rule(tmpl, ".iplate.sel").get("background") == "var(--plate-sel-ground)", (
        "the chosen wash does not reach both frames")
    assert _rule(tmpl, ".iplate.trade.sel").get("background") == "var(--plate-trade-sel-ground)", (
        "a chosen tile the Merchant stands on has no ground of its own, so two rules fight over "
        "its resource frame")


def test_hover_left_the_wheel_and_the_card_kept_it(tmpl):
    """ONE OF THE TWO THINGS THAT LEFT THE LINE, AND THE ONLY ONE THAT LEFT ENTIRELY.

    Hover was `--edge-lit` on all four of a cell's edges and a lifted ground. It shared the bottom
    edge with the pulse, so the pulse was scoped to stand down under it -- which meant pointing at
    a tile the engine was asking about stopped the tile saying so. The status line already names
    what the pointer is on, and the pointer is on it.

    THE ACTION ROW KEEPS IT, where it is the only affordance a card has and where nothing pulses.
    So lightFace still runs; it just has one reader instead of two.

    Falsify: light the cell again from lightFace; drop the card's hover with it.
    """
    light = _code(_function(tmpl, "lightFace"))
    assert "dcell-" not in light, (
        "the pointer lights a rectangle again, in the channel the pulse needs: %s" % light)
    assert 'tile-" + d.slug' in light and '"lit"' in light, (
        "the action row has lost its hover as well, which was the only edge a card had: %s"
        % light)
    assert _rule(tmpl, ".art:hover").get("outline-color") == "var(--edge-lit)", (
        "the card's hover no longer comes from --edge-lit")

def test_the_pulse_keeps_its_meaning_when_the_motion_is_turned_off(tmpl):
    """THE INFORMATION IS IN THE COLOUR, NOT IN THE TRAVEL.

    This board already honours `prefers-reduced-motion` in two places. The easy mistake is to
    switch the animation off and stop there, which on a mark whose whole existence is an
    animation would remove the answer to "where may this go" rather than its movement. So the
    line is held AT the gold instead: still, and still saying the same thing.

    Falsify: drop the media block; set `animation:none` without holding the colour.
    """
    body = re.sub(r"/\*.*?\*/", "", tmpl, flags=re.S)
    m = re.search(
        r"@media\s*\(prefers-reduced-motion:reduce\)\s*\{\s*"
        r"\.dcell\.offer\s*\{([^}]*)\}", body, re.S)
    assert m, "the offer pulse no longer stands down for a reader who has asked for less motion"
    decl = m.group(1)
    assert "animation:none" in decl.replace(" ", ""), (
        "the motion is not actually turned off: %s" % decl)
    assert "border-bottom-color:var(--line)" in decl.replace(" ", ""), (
        "turning the motion off also took away the mark, so a tile on offer now looks exactly "
        "like a tile that is not: %s" % decl)


# =================================================================================================
# WHAT IS IN HAND. Sowing lifts a seat's acolytes off one tile and puts them down one at a time,
# so between those two moments the people are nowhere on the board -- and a board that cannot draw
# them there cannot show the only part of a sow a player has to keep track of.
# =================================================================================================


def test_the_hand_stands_in_the_building_frame_and_the_column_is_gone(geo, tmpl):
    """TWO THINGS WERE DRAWING IN ONE COLUMN, AND ONE OF THEM HAS MOVED OUT.

    The hand was put in the side column when that column held nothing: the City panel had gone
    into the middle of the wheel and the space was free. The building stack moved into the SAME
    column afterwards -- BUILDINGS_COL_X is SIDE_X and BUILDINGS_COL_W is SIDE_W -- and from
    then on a full hand was drawn over the cards. Measured on a twelve-card market with four in
    hand: the figures covered Indulgences by 50 and Library by 34, and the words sat across a
    card's name.

    SO THE HELD FIGURES STAND IN THE BUILDING FRAME, which is 324 wide against the column's 154
    and free at exactly the moment the hand is full -- hiring is refused while you are holding
    people, so the one thing the frame has to say about a card is the one thing you cannot act
    on. Two claims on one box that never want it at the same time.

    AND NOTHING IS PUBLISHED FOR THE OLD HOME. A rectangle nobody draws into is a second home
    for the hand waiting to be found and used, which is how the collision happened the first
    time.

    Falsify: publish a `hand` rect from geometry again; keep a drawHand(); size the frame's hand
    from anything but the frame's own box.
    """
    d = geo.as_dict()
    assert "hand" not in d, (
        "geometry still publishes a column for the hand, which nothing draws into: %s"
        % sorted(d))
    assert "\nHAND = " not in (TOOL / "geometry.py").read_text(encoding="utf-8"), (
        "the HAND constant is still in geometry.py, so the column can be drawn into again "
        "without anybody deciding to")
    assert "function drawHand(" not in tmpl, (
        "drawHand() is still in the page, so there are two places a hand can be drawn")

    # AND THE FRAME'S OWN BOX IS WHAT IT IS LAID OUT IN, not a number of its own.
    held = _code(_function(tmpl, "drawHandHeld"))
    assert "f.width" in held and "f.height" in held, (
        "the held figures are placed against something other than the frame's own box, so they "
        "stop following it the first time the frame is resized:\n%s" % held)
    assert "B.padX" in held, (
        "the hand keeps an inset of its own instead of the frame's, so the figures and the "
        "building's words would start from two different margins")
    assert "SIDE_X" not in held and "GEO.hand" not in held, (
        "the hand is still reaching for the old column")


def test_what_is_held_is_scaled_from_the_boards_figure_and_the_size_is_frozen(tmpl):
    """THE HELD PEOPLE ARE THE BOARD'S PEOPLE, DRAWN BIGGER -- WHICH IS A TRADE, NOT AN ACCIDENT.

    The column drew them at exactly the board's size so four in hand and four on a tile read as
    the same four people. The frame is 324 wide against that column's 154, and the figures grow
    into it: what is bought is a hand you can count at a glance, what is sold is that reading.
    It is written down here because a rule given up quietly comes back as a bug report.

    SO THE SIZE IS STILL THE BOARD'S, SCALED. drawFigures derives the figure from the plate's
    height and the row's width against four sliders and publishes it; the frame multiplies that
    one number. A second derivation would be a second thing to keep in step, and it would come
    apart silently -- both drawings would look right on their own.

    AND IT IS DRAWN FROM INSIDE THAT PASS, the only place the size is known to be current.

    AND THE SCALE IS FROZEN WHEN THE HAND IS LIFTED. Fitted to the live count it would grow the
    survivors on every placement -- four at 1.48 becoming three at 1.7 -- a resize on each click
    of the one gesture where the eye is on the board. Chosen once, held, and cleared by the
    frame that draws no hand at all.

    Falsify: derive a figure size inside the frame; stop publishing FIGSIZE; draw the hand from
    render(); recompute the scale on every call; forget to clear it when the hand empties.
    """
    figures = _code(_function(tmpl, "drawFigures"))
    assert "FIGSIZE = {" in figures, (
        "the figure pass no longer publishes the size it landed on, so anything else that draws "
        "a person has to work it out again")
    assert "drawFrame();" in figures, (
        "the hand is no longer drawn by the pass that sizes the figures, so it can be drawn at "
        "a size that is one redraw out of date")

    held = _code(_function(tmpl, "drawHandHeld"))
    sizing = _code(_function(tmpl, "handRowAt"))
    assert "FIGSIZE.fw" in sizing and "FIGSIZE.fh" in sizing, (
        "the hand no longer scales off the board's figure:\n%s" % sizing)
    for sized in ("PLATE_H", "HOOD.h", "GRID.fig", "figRight"):
        assert sized not in held + sizing, (
            "the hand works out its own figure from %s instead of scaling the board's: a hand "
            "and a tile would stop drawing the same people" % sized)
    # AND THE WIDTH IT SPENDS IS NEVER MORE THAN THE FIT ALLOWED. Rounding each figure up spends
    # width the scale was not given -- five at 60.8 became five at 61, 305 across 304, and a hand
    # that fitted exactly overflowed by one.
    assert "Math.floor(FIGSIZE.fw" in sizing, (
        "the figure width is not floored, so a row fitted to the frame can still overflow it "
        "by a pixel per acolyte:\n%s" % sizing)

    # THE FREEZE, READ AS CODE: computed only when there is no size yet, and cleared in the one
    # branch that draws a frame with no hand in it.
    assert "handRowAt(HAND_SCALE," in held, (
        "the row is laid out from a freshly fitted size rather than the frozen one, so the "
        "figures resize as the hand empties:\n%s" % held)
    assert re.search(r"if \(HAND_SCALE === null\)", held), (
        "the scale is worked out on every draw, so the figures resize as the hand empties:\n%s"
        % held)
    frame = _code(_function(tmpl, "drawFrame"))
    assert "HAND_SCALE = null;" in frame, (
        "nothing clears the frozen size, so the next hand is drawn at the last one's scale:\n%s"
        % frame)

    # AND THE RULE ITSELF, ASKED OF THE RUNNING CODE ACROSS EVERY HAND A SOW CAN HOLD.
    out = _node("\n".join([
        "var FIGSIZE = {fw: 52, fh: 62};",
        "var HAND_SCALE_MAX = %s;" % _decl(tmpl, "HAND_SCALE_MAX"),
        "var HAND_SCALE_MIN = %s;" % _decl(tmpl, "HAND_SCALE_MIN"),
        _function(tmpl, "handRow"),
        _function(tmpl, "handRowAt"),
        # THE FRAME'S OWN WIDTH LESS ITS OWN INSET, which is what drawHandHeld hands it.
        "var USABLE = 324 - 2 * 10;",
        "function fit(n){ return handRow(n, USABLE); }",
    ]), "({one: fit(1), two: fit(2), three: fit(3), four: fit(4), five: fit(5),"
        "  six: fit(6), nine: fit(9)})")

    top = float(_decl(tmpl, "HAND_SCALE_MAX"))
    floor = float(_decl(tmpl, "HAND_SCALE_MIN"))
    assert floor == 1, (
        "the floor is %s rather than the board's own figure size, so a crowded hand is drawn "
        "smaller than the same people standing on a tile" % floor)
    assert top > floor, "the ceiling is not above the floor"

    # A SMALL HAND IS DRAWN AT THE CEILING, not at whatever would fill the frame -- one acolyte
    # stretched across 304 would be a portrait rather than one of the people on the board.
    for key in ("one", "two", "three"):
        assert out[key]["scale"] == top, (
            "%s acolytes are drawn at %s instead of the ceiling %s"
            % (key, out[key]["scale"], top))
        assert out[key]["more"] == 0

    # AND A BIGGER ONE SHRINKS TO STAND IN ONE ROW, rather than overflowing while there is still
    # room to be had. Four is an ordinary fistful -- it must not need a tag.
    assert floor < out["four"]["scale"] < top, (
        "four in hand are drawn at %s, which is not between the floor and the ceiling"
        % out["four"]["scale"])
    assert out["four"]["more"] == 0, "an ordinary fistful of four already overflows"
    assert out["five"]["more"] == 0, "five overflow while the row could still have shrunk"
    assert out["five"]["scale"] < out["four"]["scale"] < out["three"]["scale"], (
        "the row does not shrink as the hand grows")

    # AND THE FLOOR IS WHERE SHRINKING STOPS AND COUNTING STARTS.
    for key in ("six", "nine"):
        assert out[key]["scale"] == floor, (
            "%s acolytes are drawn below the board's own figure size" % key)
        assert out[key]["more"] > 0, "%s in hand neither fit nor are counted" % key
    assert out["nine"]["shown"] + out["nine"]["more"] == 9, (
        "the overflow count and the figures drawn do not add up to the hand: %s"
        % out["nine"])


def test_the_hand_is_not_a_tenth_rectangle(tmpl):
    """A RECTANGLE ON THIS BOARD MEANS A PLACE, AND THE HAND IS THE ONE THING THAT IS NOT ONE.

    Give it an edge and a ground and it becomes the tenth tile: somewhere to sow to, in a column
    beside the eight duties and the City. So the held figures stand on a line and nothing is drawn
    around them -- the line because people standing on nothing read as people falling, and nothing
    else because anything else would be a claim.

    AND IT IS NOT IN THE MACHINERY EITHER. The nine are walked by name in several places; a hand
    registered in GRIDPOS or pushed onto the figure pass's CELLS would be swept up by all of them
    and would start answering questions about standing, tithes and mist.

    Falsify: draw the hand as a `.dcell`; give `.hline` a border; register the hand in GRIDPOS or
    add it to the pass over the nine.
    """
    hand = _code(_function(tmpl, "drawHandHeld"))
    assert "dcell" not in hand, (
        "the hand is drawn as one of the board's rectangles, which makes it a tenth place to sow "
        "to: %s" % hand)
    # READING one of the nine is how the hand lines up with the City; being REGISTERED as one is
    # what would make every pass over them walk it too.
    assert "GRIDPOS.hand" not in tmpl and not re.search(r"GRIDPOS\.\w+\s*=[^=]", hand), (
        "the hand has been registered among the nine rectangles, and everything that walks them "
        "will now walk it too: %s" % hand)
    assert 'CELLS.push("hand")' not in tmpl, (
        "the hand has been added to the pass over the nine rectangles")

    line = _rule(tmpl, ".hline")
    assert "border" not in " ".join(line.keys()), (
        "the line the held figures stand on has grown an edge of its own: %s" % line)

    # AND NOTHING IS DRAWN AROUND THEM AT ALL. A pen was tried -- two sides and a floor, open
    # at the top -- and taken back out: on a board where every rectangle is a place an acolyte
    # can be sown to, even three sides of one reads as the beginning of a tenth. The line and
    # the words are the whole of it.
    assert ".hbox" not in tmpl, (
        "the hand has an enclosure again, which is the first half of a rectangle and so the "
        "first half of a tenth place to sow to")
    assert "border" not in hand, (
        "the hand is drawing an edge of some kind around its people: %s" % hand)

    # AND THE FRAME IT NOW STANDS IN IS NOT THAT ENCLOSURE EITHER, which is worth saying out
    # loud because the frame plainly has an edge. That edge is the inspector's and was on the
    # board before the hand moved in: it says "here is the thing you are looking at", not "here
    # is somewhere to put people". The test is that the hand adds NOTHING to it -- no rectangle
    # of its own inside it, and no registering of the frame among the places.
    assert "GRIDPOS.buildings" not in tmpl and 'CELLS.push("buildings")' not in tmpl, (
        "the building frame has been registered among the nine rectangles, so every pass over "
        "the places an acolyte may stand now walks the box they are drawn in while held")


def test_lifting_and_putting_down_move_people_and_never_make_them(tmpl):
    """THE TWO HALVES OF A SOW, RUN RATHER THAN READ.

    These are the only two functions in the page that move an acolyte, and between them they must
    conserve: a lift takes exactly this seat's people off one tile and leaves everybody else's
    where they stand, and a drop puts exactly one of them down. A sow that quietly created or ate
    a person would be invisible on the board -- you cannot count what you are not looking at --
    and would show up a turn later as a pile that is wrong by one.

    AND A DROP FROM AN EMPTY HAND REFUSES rather than putting down an undefined, which is what an
    extra click at the end of a route is.

    Falsify: lift everyone rather than this seat's; drop without removing from the hand; let an
    empty hand put something down.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    prelude = "\n".join([
        'var S = {seat: "p1", hand: [],',
        '         occupancy: {alpha: ["p1", "p2", "p1", "p1"], beta: ["p3"], gamma: ["p2"]}};',
        _function(tmpl, "liftFrom"),
        _function(tmpl, "dropAt"),
        _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
    ])
    got = _node(prelude, """(function(){
      var before = S.occupancy.alpha.length + S.occupancy.beta.length + S.occupancy.gamma.length + S.hand.length;
      var lifted = liftFrom("alpha");
      var afterLift = {hand: S.hand.slice(), alpha: S.occupancy.alpha.slice(),
                       total: S.occupancy.alpha.length + S.occupancy.beta.length + S.occupancy.gamma.length + S.hand.length};
      dropAt("beta"); dropAt("beta"); dropAt("beta");
      return {before: before, lifted: lifted, afterLift: afterLift,
              hand: S.hand.slice(), beta: S.occupancy.beta.slice(),
              total: S.occupancy.alpha.length + S.occupancy.beta.length + S.occupancy.gamma.length + S.hand.length,
              onceMore: dropAt("beta"), nothingLifted: liftFrom("gamma"),
              gamma: S.occupancy.gamma.slice()};
    })()""")

    assert got["lifted"] is True and got["afterLift"]["hand"] == ["p1", "p1", "p1"], (
        "a lift no longer takes this seat's acolytes into the hand: %s" % got["afterLift"])
    assert got["afterLift"]["alpha"] == ["p2"], (
        "a lift took somebody else's people off the tile as well as this seat's: %s"
        % got["afterLift"]["alpha"])
    assert got["before"] == got["afterLift"]["total"] == got["total"] == 6, (
        "people were made or lost between the tile, the hand and the next tile: %s" % got)
    assert got["hand"] == [] and sorted(got["beta"]) == ["p1", "p1", "p1", "p3"], (
        "the hand did not empty onto the tile it was put down on: %s" % got)
    assert got["onceMore"] is False, (
        "an empty hand still puts something down, so a stray click at the end of a route adds a "
        "person to the board")
    assert got["nothingLifted"] is False and got["gamma"] == ["p2"], (
        "lifting from a tile this seat does not stand on reports that it lifted something, or "
        "took somebody else's: %s" % got)


def test_the_sowing_click_lifts_or_puts_down_and_never_chooses_a_duty(tmpl):
    """ONE CLICK WITH TWO MEANINGS AND NO THIRD, AND THE PHASE DECIDES WHICH.

    A tile is a duty you may select in the live phase and a step on a route while people are being
    sown, and the two cannot both have the pointer. So the sowing branch is taken BEFORE anything
    the selection does -- a click that fell through to pickDuty's body would select an action
    underneath the sow and leave it chosen when the phase changed back.

    AND THE CITY GETS THE CLICK WITHOUT BECOMING A NINTH CHOICE. It is a sow step like any other,
    so it must answer a click; it is not a duty, so its handler must never reach pickDuty.

    AND THE OFFERS ARE WHAT A DROP IS ALLOWED BY, which is the board saying the same thing to the
    player and to itself: the pulse marks where the sow may continue, and that is exactly the set
    a put-down is permitted on.

    Falsify: take the sowing branch after the selection; route the City through pickDuty; let a
    drop land on a tile that is not on offer.
    """
    pick = _code(_function(tmpl, "pickDuty"))
    body = pick[pick.index("{") + 1:]
    first = [ln.strip() for ln in body.splitlines() if ln.strip()][:2]
    assert any("sowClick" in ln for ln in first), (
        "the sowing branch is no longer the first thing a click on a tile does, so a sow can "
        "select a duty action underneath itself: %s" % first)
    assert "sowAsksHere()" in pick, (
        "the click no longer asks the phase by name, so which question a tile answers is decided "
        "by a string typed in the page")

    grid = _code(_function(tmpl, "drawGrid"))
    assert "sowClick(CITY_SLOT)" in grid, (
        "the City no longer answers a click, so the tile every route bends through cannot be "
        "stepped on")
    city = grid[grid.index("sowClick(CITY_SLOT)") - 400:grid.index("sowClick(CITY_SLOT)")]
    assert "pickDuty" not in city, (
        "the City's click reaches pickDuty, which makes the middle of the wheel a ninth thing "
        "you can select")

    # AND A RECORDED PUT-DOWN IS LIMITED TO THE TILES THE BOARD IS MARKING, which is sowStep's
    # job and not sowClick's: the walk refuses a position its node did not light, so the pulse
    # and the gesture cannot disagree.
    step = _code(_function(tmpl, "sowStep"))
    assert "n.lit.indexOf(pos) < 0" in step, (
        "the recorded sow no longer refuses a tile its node did not light, so a drop can land "
        "where the engine never offered: %s" % step)

    # AND THE HAND-WORKED ONE IS NOT LIMITED, BECAUSE NOTHING IS LEFT TO LIMIT IT WITH. That
    # branch runs only when no walk is running, and S.offers is filled from a walk's node and
    # cleared when there is none -- so gating the drop on it did not limit the by-hand sow, it
    # made it impossible. Lifting left a full hand with nowhere to land and no confirm, and
    # reset was the only way out of the turn. With no recording the page knows nothing about
    # where a sow may go, so it does not get to refuse a tile either.
    sow = _code(_function(tmpl, "sowClick"))
    assert "S.offers[slug]" not in sow, (
        "the by-hand drop is gated on offers again, which are always empty on that path -- so "
        "lifting by hand strands the acolytes in a hand that cannot be put down: %s" % sow)
    assert "holding ? dropAt(slug) : liftFrom(slug)" in sow, (
        "the by-hand branch no longer simply lifts or puts down: %s" % sow)


def test_the_hand_is_drawn_while_somebody_is_in_it_and_never_otherwise(tmpl, geo):
    """IT IS A STATE OF A MOVE AND NOT A FEATURE OF THE BOARD.

    Drawn in Action Selection it would be a column of people beside a board whose question is
    which duty to take -- and worse, it would still be there after the sow it belonged to had
    finished, because nothing else clears it.

    AND A RETURN HOLDS SOMEBODY A PHASE EARLIER. Gated on the sow phase alone, the acolyte a
    Dormitory brings home was drawn NOWHERE between the two clicks: gone from the tile, not yet
    in the City, not in the hand either. A figure that vanishes and reappears is the one motion
    this board does not make, and it is the motion the two beats exist to avoid -- so the gate
    is the hand's own question, not the phase's alone.

    AND THE PHASE IS NAMED BY geometry, NOT TYPED HERE. The board asks "am I sowing" in three
    places now; three copies of the string would be two too many, and `livePhase` already set the
    precedent for the other end of the same question.

    Falsify: drop the phase check; draw the hand in Action Selection; leave the returning acolyte
    undrawn between the lift and the landing; type the phase as a literal; stop publishing it.
    """
    hand = _code(_function(tmpl, "handShowing"))
    assert "S.phase !== GEO.sowPhase" in hand, (
        "the hand is drawn whatever the board is being asked: %s" % hand)
    assert "WALK.rel === null" in hand, (
        "an acolyte on their way home is drawn nowhere at all: %s" % hand)
    assert "S.hand.length" in hand, (
        "nothing asks whether anybody is actually being held: %s" % hand)
    assert geo.as_dict().get("sowPhase") == "sow", (
        "geometry no longer names the sowing phase, so the page has to type it")
    assert '"sow"' not in hand + _code(_function(tmpl, "sowClick")), (
        "the phase is typed into the page as a literal beside the name geometry publishes")

    # AND IT IS ONE QUESTION ASKED IN ONE PLACE, which is the point of its being a function at
    # all. The frame decides what to draw by asking it; a second copy of these three tests
    # inside the drawing would be a second thing to keep in step with the first.
    frame = _code(_function(tmpl, "drawFrame"))
    assert "handShowing()" in frame, (
        "the frame works out for itself whether a hand is showing: %s" % frame)
    held = _code(_function(tmpl, "drawHandHeld"))
    assert "S.phase" not in held and "WALK.rel" not in held, (
        "the drawing asks the showing question over again, so the two can disagree about "
        "whether there is a hand at all:\n%s" % held)

    # AND THE RUNNING ANSWER, over the states that surround a sow.
    out = _node("\n".join([
        'var GEO = {sowPhase: "sow"};',
        "var FIGSIZE = {fw: 52, fh: 62};",
        "var S = {phase: \"sow\", hand: []};",
        "var WALK = {rel: null};",
        _function(tmpl, "handShowing"),
        "function ask(phase, held, rel){"
        "  S.phase = phase; S.hand = new Array(held).fill('p1'); WALK.rel = rel;"
        "  return handShowing(); }",
    ]), "({sowingHolding: ask('sow', 2, null),"
        "  sowingEmpty: ask('sow', 0, null),"
        "  actingHolding: ask('action', 2, null),"
        "  returningMidBeat: ask('ready', 1, 2),"
        "  returningEmpty: ask('ready', 0, 2),"
        "  readyIdle: ask('ready', 0, null)})")
    assert out == {"sowingHolding": True, "sowingEmpty": False, "actingHolding": False,
                   "returningMidBeat": True, "returningEmpty": False, "readyIdle": False}, (
        "the hand shows in the wrong states: %s" % out)


# =================================================================================================
# WALKING A SOW THE ENGINE ALREADY ANSWERED. The page cannot work out where a sow may go -- it is
# not allowed to know -- so it reads a recording of one real sow and holds a node id. These hold
# it to reading rather than deciding, and hold the recording to being walkable.
# =================================================================================================


def test_the_walk_decides_nothing_and_only_looks_things_up(tmpl):
    """THE PAGE MUST NOT LEARN THE SOWING RULES, and this is the only thing standing in the way.

    Everything about where acolytes may go is the engine's: which tiles can be lifted from, how
    far a fistful travels, where a route bends, what is left to resolve. The page reads a node's
    `lit` and follows its `next`. The failure this guards against is not malice, it is
    convenience -- the moment somebody adds "and if the City is empty, skip it", the board is
    carrying half a rule that nothing tests and the recording silently stops being the truth.

    Falsify: work a next position out instead of reading `next`; filter `lit` by anything.
    """
    step = _code(_function(tmpl, "sowStep"))
    assert "n.lit.indexOf(pos)" in step, (
        "the walk no longer refuses what the recording did not offer: %s" % step)
    assert "n.next[String(pos)]" in step, (
        "the walk no longer follows the recording to the next decision, so it is working out "
        "where a sow goes: %s" % step)
    # Named rather than sniffed for: "ring" alone matches String(), which is how the first
    # version of this guard failed on code that was doing exactly the right thing.
    for worked_out in ("% 8", "% 9", ".clock", "RING_ORDER", "RING_FACES"):
        assert worked_out not in step, (
            "the walk contains ring arithmetic (%r), which means the page is deciding where a "
            "sow goes rather than reading it: %s" % (worked_out, step))

    offers = _code(_function(tmpl, "offersFrom"))
    assert "S.offers = {}" in offers, (
        "the lit set is added to rather than replaced, so a tile the recording stopped offering "
        "goes on blinking -- which is how this looked when it was a lab toggle: %s" % offers)


def test_the_recording_is_read_by_ring_position_and_not_by_duty(tmpl):
    """A SOW IS A SHAPE ON THE RING BEFORE IT IS ANYTHING ELSE.

    The recording names positions -- north, south_east, city -- because that is what the rules
    move along. Which duty sits at each position is this board's own arrangement and differs from
    the one the recording was taken against. Mapping through duty NAMES would walk the same eight
    duties in a different order around the wheel: every step would be legal and the route would
    be a shape no sow has ever made, which is the one thing watching this is for.

    Falsify: match the recording's positions against `slug` instead of `face`.
    """
    slug_of = _code(_function(tmpl, "sowSlug"))
    pos_of = _code(_function(tmpl, "sowPos"))
    # THROUGH THE DEAL, WHICH IS THE SAME CLAIM ONE LAYER DOWN. A recording names POSITIONS, and
    # the tile at a position is whatever the deal put there -- so matching a position against the
    # default pairing geometry publishes would draw the route through whichever tiles happen to
    # carry those duties, which is exactly the fault this guard was written for.
    assert "dutyAtFace(name)" in slug_of, (
        "the recording's positions are no longer matched against the ring, so the route is "
        "drawn through whichever tiles happen to carry those duties: %s" % slug_of)
    assert "SOW.positions.indexOf(faceOfDuty(slug))" in pos_of, (
        "a clicked tile is no longer turned back into a ring position: %s" % pos_of)
    for src, name in ((slug_of, "sowSlug"), (pos_of, "sowPos")):
        assert "GEO.duties" not in src, (
            "%s reads the default pairing rather than the deal: %s" % (name, src))


def test_a_running_walk_owns_the_board(tmpl):
    """TWO THINGS SAYING WHERE THE SOW MAY GO IS WORSE THAN NEITHER.

    While a recording is running the lit set is the engine's, and nothing else may add to it or
    be left behind by it. This was reported before the recording existed and the toggle was
    removed: two tiles blinking from two different questions, with no way to clear either.

    AND STOPPING ONE PUTS THE WALK DOWN WITHOUT UNDOING THE TURN. The button stops the recording;
    it does not unsow a sow already walked, so the leaf and a question already shown stay standing
    while the node being asked and the lit set go. That was true before as a side effect of which
    two fields the function happened to write, and is now said in the one call that sets the walk.

    Falsify: let a click reach the by-hand path while a walk is running; stop clearing the set
    when the walk stops; clear the leaf with it, which would make a sown turn look unsown.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    stop = _code(_function(tmpl, "stopRecordedSow"))
    assert "setWalk(" in stop and "S.offers = {}" in stop, (
        "stopping a walk leaves its lit tiles behind: %s" % stop)
    walk = {"at": "0/1", "rel": 2, "leaf": "0/1/2", "shown": "done", "why": "no room"}
    got = _node("\n".join([
        'var S = {offers: {taxation: 1, clerical: 1}};',
        "var WALK = %s;" % json.dumps(walk),
        "function sowStopRun(){} function sowDraw(){}",
        _function(tmpl, "setWalk"), _function(tmpl, "stopRecordedSow"),
        "function stopped(){ stopRecordedSow(); return {walk: WALK, offers: S.offers}; }"]),
        "stopped()")
    assert got["offers"] == {}, (
        "stopping a walk leaves its lit tiles behind: %s" % got["offers"])
    assert got["walk"]["at"] is None and got["walk"]["rel"] is None, (
        "stopping a walk leaves it running: %s" % got["walk"])
    assert got["walk"]["leaf"] == walk["leaf"] and got["walk"]["shown"] == walk["shown"], (
        "stopping the recording also unsowed the turn it had already walked, so a sown turn "
        "reads as unsown to everything that asks: %s" % got["walk"])
    sow_click = _code(_function(tmpl, "sowClick"))
    assert sow_click.index("WALK.at !== null") < sow_click.index("liftFrom"), (
        "a click is handled by the by-hand path before the recording gets it, so a running walk "
        "can be stepped around: %s" % sow_click)


def test_a_walk_takes_the_clicks_it_asked_for_and_leaves_the_rest(tmpl, gen, geo):
    """RUN, NOT READ: a real recording, at a real node, clicked on both kinds of tile.

    "A RUNNING WALK OWNS THE BOARD" WAS TOO WIDE BY SIX TILES. A walk asks about two or three of
    the nine; the rest were inert while one was up -- pressing them did nothing at all. With the
    Dormitory recording that is most of the board, and since that recording opens on a duty you
    are not standing on, its charcoal cards were the only cards reachable: no other duty's
    pictures could be looked at without putting the walk down first.

    SO THE WALK GETS FIRST REFUSAL AND NOT THE WHOLE BOARD. sowClick says whether it took the
    click; a tile that is part of the question is answered, and a tile that is not becomes a look
    at that duty. Which leaves the rule exactly as true where it matters -- a lit tile is the
    walk's and cannot be browsed out from under it.

    Falsify: swallow every click while a walk is running; let a lit tile move the selection, which
    would answer the recording and change the cards from one press; report "took it" when the walk
    refused.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    rec = next((r for r in gen.sow_offers() if r.get("start_turn_building")), None)
    assert rec, "nothing recorded asks a start-of-turn question, so there is no walk to interrupt"
    g = geo.as_dict()

    got = _node("\n".join([
        "var SOWS = [%s];" % json.dumps(rec),
        "var SOW = SOWS[0];",
        "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
        "var GEO = %s;" % json.dumps({"duties": g["duties"], "players": g["players"],
                                      "livePhase": g["livePhase"], "sowPhase": g["sowPhase"]}),
        "var DUTIES = %s;" % json.dumps({d["slug"]: {"actions": 2} for d in g["duties"]}),
        'var S = {seat: null, hand: [], occupancy: {}, offers: {}, duty: null, slot: null,'
        ' tithe: null, phase: "action", editing: false};',
        'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""}, looks = 0, draws = 0;',
        "function sfxWake(){} function sfx(){}",
        "function sowDraw(){ draws++; }",
        "function sowRunOn(){}",
        "function sowStopRun(){}",
        "function render(){ looks++; }",
        "function explain(){}",
        "function onlySlot(){ return null; }",
        "function dutyOf(slug){ return DUTIES[slug]; }",
        "var document = {getElementById: function(){ return null; }};",
        _function(tmpl, "setWalk"),
        _function(tmpl, "standsOn"),
        _function(tmpl, "actionPhase"),
        _function(tmpl, "eligible"),
        _function(tmpl, "takeable"),
        _function(tmpl, "sowSlug"),
        _function(tmpl, "sowPos"),
        _function(tmpl, "sowNode"),
        _function(tmpl, "offersFrom"),
        _function(tmpl, "liftFrom"),
        _function(tmpl, "dropAt"),
        _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
        _function(tmpl, "landed"), _function(tmpl, "gathered"),
        _function(tmpl, "startRecordedSow"),
        _function(tmpl, "relocStep"),
        _function(tmpl, "refusable"),
        _function(tmpl, "forcedStep"),
        _function(tmpl, "sowStep"),
        _function(tmpl, "sowRefusable"), _function(tmpl, "sowFinishedItself"),
        _function(tmpl, "crossToAction"),
        _function(tmpl, "sowClick"),
        _function(tmpl, "askedIn"),
        _function(tmpl, "sowAsksHere"),
        _function(tmpl, "pickDuty"),
        """
        function headcount(){
          var n = S.hand.length;
          for (var k in S.occupancy) n += S.occupancy[k].length;
          return n;
        }
        function press(slug){
          var was = {duty: S.duty, at: WALK.at, rel: WALK.rel, people: headcount(),
                     hand: S.hand.length, board: JSON.stringify(S.occupancy)};
          looks = 0;
          pickDuty(slug);
          return {tile: slug,
                  dutyMoved: S.duty !== was.duty, duty: S.duty,
                  walkMoved: WALK.at !== was.at || WALK.rel !== was.rel,
                  // A LIFT IS NOT A CHANGE IN HEADCOUNT. It moves somebody from a tile into the
                  // hand, which conserves the total -- so "did the sow take this click" is asked
                  // of the hand and the tiles, and the total is checked separately for the thing
                  // it is actually about: nobody made or lost.
                  handMoved: S.hand.length !== was.hand,
                  boardMoved: JSON.stringify(S.occupancy) !== was.board,
                  peopleKept: headcount() === was.people, looked: looks};
        }
        function both(){
          startRecordedSow();
          var asking = Object.keys(S.offers);
          var dark = GEO.duties.map(function(d){ return d.slug; })
                       .filter(function(s){ return asking.indexOf(s) < 0; });
          S.duty = dark[0];
          var out = {asking: asking, dark: dark};
          out.onDark = press(dark[1]);
          startRecordedSow();
          S.duty = dark[0];
          out.onLit = press(asking[0]);

          // AND THE SAME TWO AGAINST THE BY-HAND SOW, which is the other half of sowClick: no
          // recording, the Sowing phase, a click that lifts if your people are there and means
          // nothing if they are not.
          WALK.at = null; WALK.rel = null; S.offers = {}; S.hand = [];
          S.phase = GEO.sowPhase; S.seat = GEO.players[0].id;
          S.occupancy = {}; S.occupancy[dark[0]] = [S.seat];
          S.duty = dark[1];
          out.setup = {seat: S.seat, phase: S.phase, sowPhase: GEO.sowPhase,
                       standsThere: standsOn(S.seat, dark[0]),
                       occupancy: JSON.stringify(S.occupancy)};
          out.byHandWhereIStand = press(dark[0]);
          S.hand = []; S.occupancy = {}; S.occupancy[dark[0]] = [S.seat];
          S.duty = dark[1];
          out.byHandWhereIDoNot = press(dark[2]);
          return out;
        }
        """]), "both()")

    assert len(got["asking"]) >= 1 and len(got["dark"]) >= 2, (
        "this recording does not have both kinds of tile at its first question: %s" % got)

    dark = got["onDark"]
    assert dark["dutyMoved"] and dark["duty"] == dark["tile"], (
        "a tile the walk is not asking about still does nothing, so most of the board is dead "
        "while a recording is up: %s" % dark)
    assert not dark["walkMoved"] and not dark["boardMoved"] and not dark["handMoved"], (
        "looking at another duty moved the walk or the people: %s" % dark)
    assert dark["peopleKept"], "looking at another duty made or lost somebody: %s" % dark
    assert dark["looked"] == 1, "the look did not redraw exactly once: %s" % dark

    lit = got["onLit"]
    assert not lit["dutyMoved"], (
        "a tile the walk IS asking about moved the selection as well as answering, so one press "
        "did two things: %s" % lit)
    assert lit["walkMoved"], (
        "the walk did not take the click it had asked for: %s" % lit)

    # AND THE BY-HAND SOW ANSWERS THE SAME WAY, because it is the other half of the same
    # function: a lift is the sow's click and a tile with none of your people on it is not.
    mine = got["byHandWhereIStand"]
    assert got["setup"]["standsThere"] and got["setup"]["phase"] == got["setup"]["sowPhase"], (
        "the by-hand half of this guard did not set up: %s" % got["setup"])
    assert mine["handMoved"] and mine["boardMoved"] and mine["peopleKept"], (
        "lifting by hand did not take somebody off the tile and into the hand: %s" % mine)
    assert not mine["dutyMoved"], (
        "lifting by hand moved the selection as well, so one press did two things: %s" % mine)
    theirs = got["byHandWhereIDoNot"]
    assert theirs["dutyMoved"] and not theirs["handMoved"] and not theirs["boardMoved"], (
        "a tile the by-hand sow cannot lift from is still dead, so the duties you are not "
        "standing on cannot be looked at during a sow: %s" % theirs)


def test_the_pulse_lights_the_questions_the_sow_asks_and_nothing_else(tmpl):
    """A MARK THAT MEANS FOUR THINGS IS A MARK YOU HAVE TO WORK OUT.

    A recording asks about tiles at three of its decisions and the board draws exactly those. At
    `origin` the lit set is where this seat may lift from, which is where its people are
    standing, and the sow film has marked that since before any of this existed. At
    `selected_duty` the sow is over and the question belongs to Action Selection, whose own film
    marks it. So `route`, `omit` and `relocation` light, and those three only.

    IT WAS REPORTED, NOT REASONED OUT. The first version lit everything the recording lit, and
    the first thing asked of it was why the tiles you were standing on were blinking.

    AND A RETURN LIGHTS TWO DIFFERENT SETS FROM ONE NODE, which is the only place on this board
    where that happens: the tiles somebody may come home from, and then -- once one of them is
    answered and an acolyte is in the air -- the single place the engine's own step says they
    land. Never both at once, because the first set is a question and the second is where the
    hand must put down.

    Falsify: light `origin` or `selected_duty`; stop lighting the skip; keep the duty tiles lit
    while somebody is in the air; light the whole lit set instead of the one destination.
    """
    offers = _code(_function(tmpl, "offersFrom"))
    for asks in ("route", "omit", "relocation"):
        assert '"%s"' % asks in offers, (
            "the pulse no longer lights %r, which is a question about a tile: %s" % (asks, offers))
    assert offers.index("forEach") > max(offers.index('"%s"' % a)
                                         for a in ("route", "omit", "relocation")), (
        "the decision is checked after the tiles are lit rather than before: %s" % offers)
    for never in ("origin", "selected_duty"):
        assert '"%s"' % never not in offers, (
            "the pulse lights %r, which the films already draw: %s" % (never, offers))
    assert "WALK.rel === null" in offers and "moves" in offers, (
        "a return lights the same tiles before and after its lift, so the hand has nowhere "
        "named to put down: %s" % offers)


def test_answering_the_skip_moves_nobody(tmpl):
    """THE STEPPED-OVER TILE NEVER RECEIVED ANYBODY.

    Under Cloisters the engine walks a candidate route one longer than the hand and drops one
    placement; what the page walks is the ACTUAL route, so by the time the skip is asked every
    acolyte is already standing where it will stand. Checked against the recording of
    cloisters_loop_2p: across every `omit` node, the tiles on offer and the tiles the route
    placed on do not overlap once.

    SO ANSWERING IT MUST NOT TOUCH THE BOARD. A branch here that put somebody down, or took one
    back, would be the page inventing a rule -- and it would be invisible, because the only
    thing that would disagree is a pile count somebody checks a turn later.

    Falsify: lift or drop on the skip.
    """
    step = _code(_function(tmpl, "sowStep"))
    assert '"omit"' in step, "the walk no longer knows what a skip is: %s" % step
    branch = step[step.index('n.decision === "omit"'):]
    branch = branch[:branch.index("} else {")]
    for moves in ("liftFrom", "dropAt", "S.hand", "S.occupancy"):
        assert moves not in branch, (
            "answering the skip %s, which moves people for a question that changes nothing on "
            "the board: %s" % (moves, branch))


def test_nothing_in_a_sow_is_answered_for_the_player(tmpl):
    """NO STEP AND NO SKIP IS TAKEN ON THE PLAYER'S BEHALF, because every one of them moves an
    acolyte now.

    A LONE SKIP USED TO BE TAKEN, and fairly: while the tree was keyed on the route the sow KEPT,
    the answer named a tile that had been stepped over and moved nobody at all -- 34 of the 37
    `omit` nodes in cloisters_loop_2p were settled by the route already walked, so asking put a
    pulse on a tile nobody was choosing between. Keyed on the candidate the acolyte is STANDING on
    the tile when the question is asked and the answer takes them off, so taking it would empty a
    tile the player never pressed.

    AND A FORCED ROUTE STEP WAS NEVER TAKEN. Six of the nine shapes have one successor, so
    auto-advancing those would walk most of a sow by itself -- and those are the steps where the
    hand visibly empties, which is most of what there is to watch.

    THE AUTOMATIC WALK IS A SEPARATE THING and still runs: forcedStep names what it may take, and
    a node with a way past it is never one of those. Driven over every recording by
    test_what_is_forced_is_decided_without_a_clock; what is asserted here is that sowStep itself
    answers nothing, which is a claim about absence and so has to be read off the source.

    Falsify: take a forced route step automatically; answer a skip that has one answer; let the
    automatic walk step onto Cloisters' extra tile.
    """
    step = _code(_function(tmpl, "sowStep"))
    assert 'sowNode().decision === "omit" && sowNode().lit.length === 1' not in step, (
        "a skip with one answer is answered for the player, so an acolyte is lifted off a tile "
        "nobody pressed: %s" % step)
    assert 'decision === "route" && sowNode().lit.length === 1' not in step, (
        "a forced route step is taken for you, so the hand empties without being watched")
    forced = _code(_function(tmpl, "forcedStep"))
    assert "refusable(n)" in forced, (
        "the automatic walk does not ask whether a step may be declined, so it steps onto "
        "Cloisters' extra tile and charges an acolyte for it: %s" % forced)


def test_the_films_are_down_for_the_whole_sow_and_not_just_a_full_hand(tmpl):
    """CLOISTERS IS WHERE "SOWING" AND "HOLDING SOMEBODY" COME APART.

    The films mark where this seat stands, which during a sow is "where may I lift from" -- a
    question answered the moment you have lifted. Keyed on the hand alone that worked, until the
    last thing a Cloisters sow asks turned out to be which tile it stepped over, with the hand
    already empty. The films would have come back up underneath that question.

    A SOW IS OVER WHEN THE RECORDING STOPS ASKING, which is the rule that covers both, and it
    needs nothing that knows what an omission is -- a decision this file has never heard of
    would be handled by it too.

    Falsify: key the films on the hand alone; let them up at any decision but the origin.
    """
    # ASKED OF filmOn, where the decision now lives, and asked of its BEHAVIOUR as well as its
    # spelling -- test_the_sowing_mist_is_the_question_and_stops_when_nobody_is_asking drives all
    # four states. This keeps the half that is about the Cloisters case specifically: the hand is
    # already empty when the last thing a Cloisters sow asks is which tile it stepped over, so a
    # gate keyed on the hand alone brings the films back up underneath that question.
    decide = _code(_function(tmpl, "filmOn"))
    assert "S.hand.length > 0" in decide and 'sowNode().decision !== "origin"' in decide, (
        "the films are no longer down for the whole of a sow, so the skip would be asked "
        "underneath them: %s" % decide)
    # AND THE HALF THAT WAS MISSING: over is a reason to stop marking, not to start again.
    assert "WALK.leaf !== null" in decide, (
        "the films come back when the sow is walked out, marking the tiles you sowed FROM under "
        "a heading you have not left: %s" % decide)


def test_the_walk_ends_the_moment_the_hand_does(tmpl):
    """THE SOW IS OVER WHEN THERE IS NOBODY LEFT TO PUT DOWN.

    The recording's last decision is which duty to resolve, and that is Action Selection's whole
    question -- asked, on every path this recording contains, of exactly the tiles the seat now
    stands on. The board already draws that with the action film. So the walk hands the board
    back as it arrives there rather than holding the sowing phase open to collect one more
    click, which would mean a fourth thing marked during a sow for a question the sow is not
    asking.

    Falsify: stay in the walk at `selected_duty`; end it without leaving the sowing phase.
    """
    step = _code(_function(tmpl, "sowStep"))
    tail = step[step.index("var to = n.next"):]
    assert 'sowNode().decision === "selected_duty"' in tail, (
        "the walk no longer notices that the sow is over: %s" % tail)
    # AND IT DOES NOT HAND THE BOARD ON BY ITSELF. The sow being over and the player being done
    # with Sowing are two different facts; the board used to treat the first as the second, so
    # the turn carried you along and no boundary was ever crossed on purpose. The confirm does
    # it now, which is what makes a phase something you can be offered a second go at.
    assert "WALK.at = null" in tail and "S.phase" not in tail, (
        "the walk still moves the phase itself, so the boundary is a side effect rather than a "
        "press: %s" % tail)
    assert "WALK.leaf = WALK.at" in tail, (
        "the walk no longer leaves its address, which is what an end-of-turn question hangs "
        "on: %s" % tail)
    assert step.count('"selected_duty"') == 1, (
        "there is still a branch handling a click at the last decision, which cannot be "
        "reached now that arriving there ends the walk: %s" % step)


def test_every_path_through_every_recording_empties_the_hand(tmpl, gen):
    """RUN, NOT READ -- AND IT IS THE RECORDINGS BEING CHECKED AS MUCH AS THE PAGE.

    A sow that ends with somebody still in hand is a turn that cannot be finished, and it would
    reach the board as a column of figures beside a wheel with nothing lit and no way forward.
    Neither the page nor the build can tell whether a recording is consistent -- that is the
    price of the seam being a file -- so this walks every path in every recording, through the
    page's own functions, and checks that each ends with the hand empty and nobody made or lost.

    THE PAGE'S FUNCTIONS, NOT A MODEL OF THEM. liftFrom, dropAt, sowStep and the position
    mapping are taken out of the template as written. Only the drawing and the DOM are stubbed.

    AND IT ALLOWS FOR THE FORCED SKIP BEING TAKEN ON THE WAY THROUGH. The page answers an `omit`
    with one option itself, so a path that names that answer finds the walk already past it;
    the driver steps over such a choice rather than failing, which is also a check that the page
    only ever does this for a skip.

    AND IT WALKS A RETURN AS THE TWO BEATS IT IS DRAWN AS. One click lifts, one puts down, and
    declining is its own branch -- so the paths through a Dormitory recording include the board
    where nobody moved. A return that lifted without a place to put down would leave the hand
    full exactly the way a short route does, which is what this has always been looking for.

    Falsify: record a sow whose route is shorter than the fistful; make lifting take the wrong
    people; let a step run without a matching placement; auto-advance something that is not a
    forced skip; lift the whole fistful for a return; let declining abandon the walk instead of
    taking the recorded branch.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()
    recordings = gen.sow_offers()
    assert recordings, "there is nothing recorded to walk"

    for rec in recordings:
        label = gen.sow_label(rec)
        prelude = "\n".join([
            "var SOWS = [%s];" % json.dumps(rec),
            "var SOW = SOWS[0];",
            "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
            # THE PHASE TABLE AND BOTH ITS ENDS, because declining now reads the chip that
            # does it off the order geometry.py owns rather than naming a phase.
            "var GEO = %s;" % json.dumps({"duties": geo["duties"], "players": geo["players"],
                                          "livePhase": geo["livePhase"],
                                          "sowPhase": geo["sowPhase"],
                                                                                                                              "phases": geo["phases"]}),
            'var S = {seat: null, hand: [], occupancy: {}, offers: {}, duty: null, slot: null,'
            ' phase: "action"};',
            'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
            # AND WHERE THE WALK ENDED, which sowStep records on its way out. Undeclared it would
            # become an implicit global and the harness would stop resembling the page.
            'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
            "function sowDraw(){}",
            "function sowStopRun(){}",
            "function onlySlot(){ return null; }",
            "var document = {getElementById: function(){ return null; }};",
            _function(tmpl, "setWalk"),
            _function(tmpl, "sowSlug"),
            _function(tmpl, "sowPos"),
            _function(tmpl, "sowNode"),
            _function(tmpl, "offersFrom"),
            _function(tmpl, "liftFrom"),
            _function(tmpl, "dropAt"),
            _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
            _function(tmpl, "startRecordedSow"),
            _function(tmpl, "relocStep"),
            _function(tmpl, "refusable"),
            _function(tmpl, "askedIn"),
            _function(tmpl, "declineReturn"),
            _function(tmpl, "declinableSkip"),
            _function(tmpl, "declineSkip"),
            _function(tmpl, "refusable"),
            _function(tmpl, "forcedStep"),
            _function(tmpl, "sowStep"),
            """
            function headcount(){
              var n = S.hand.length;
              for (var k in S.occupancy) n += S.occupancy[k].length;
              return n;
            }
            function paths(id, so_far, out){
              var node = SOW.nodes[id];
              var keys = Object.keys(node.next || {});
              if (!keys.length) return out.push({steps: so_far, last: id}), out;
              keys.forEach(function(k){
                paths(node.next[k], so_far.concat([{d: node.decision, v: Number(k)}]), out);
              });
              // DECLINING IS A BRANCH LIKE ANY OTHER, and the board it leads to is the one
              // nothing was committed on. Left out, half the paths through a recording that
              // begins with a return would never be walked at all.
              if (node.skip !== undefined)
                paths(node.skip, so_far.concat([{d: node.decision, v: null}]), out);
              return out;
            }
            function standing(){
              var out = [];
              SOW.positions.forEach(function(name, pos){
                if (name === CITY_SLOT) return;
                var slug = sowSlug(pos), here = slug && S.occupancy[slug];
                if (here && here.indexOf(S.seat) >= 0) out.push(pos);
              });
              return out.sort(function(a, b){ return a - b; });
            }
            function walk(p){
              startRecordedSow();
              var start = headcount(), i, step, taken = 0, autoed = 0, declined = false,
                  skipped = false;
              for (i = 0; i < p.steps.length; i++){
                step = p.steps[i];
                // The page answers a forced skip itself, so a path naming that answer arrives
                // with the walk already past it -- and when the skip was the last thing left,
                // with the walk already finished. Asked before anything else, because "the
                // walk is over" is one of the shapes "already past it" takes.
                // NOTHING IS ANSWERED FOR THE PLAYER ANY MORE, so being out of step is always a
                // disagreement. A lone skip used to be taken on the way through and a path naming
                // that answer arrived with the walk already past it; now the answer lifts an
                // acolyte off the board, so it waits to be pressed like everything else.
                if (sowNode().decision !== step.d){
                  return {steps: p.steps, outOfStepAt: i,
                          expected: step.d, asking: sowNode().decision};
                }
                // AND A SKIP THAT MAY BE DECLINED IS DECLINED WITH THE CONFIRM, not with a
                // tile -- there is no tile for "I stepped over nothing", and the sow ends where
                // the plain one does. Walked as its own branch for the same reason a declined
                // return is: the board it leads to is one no other path reaches.
                // EITHER OF THE TWO TILE QUESTIONS CAN BE THE ONE WITH A WAY OUT. Keyed on the
                // candidate it is the `route` step onto Cloisters' extra tile; keyed on the route
                // the sow kept it was the `omit`, which a fold can still land a skip on.
                if ((step.d === "omit" || step.d === "route") && step.v === null){
                  if (!declineSkip()) return {steps: p.steps, failedAt: i, declining: true};
                  // AND IT IS NOT THE SAME DECLINING AS A RETURN'S, which is why it has a flag of
                  // its own. Refusing a return MOVES THE PHASE -- where a refusal leaves you is
                  // part of what refusing means -- while a declined skip only ends the sow where
                  // the plain one ends, and the phase is crossed afterwards by the confirm. One
                  // flag for both read as "the walk moved the phase" and said so of a sow that
                  // had not.
                  skipped = true;
                  taken++;
                  continue;
                }
                // A RETURN IS TWO CLICKS OR NONE: the tile, then where the step says they go
                // -- or the phase chip, which is what declining is.
                if (step.d === "relocation"){
                  if (step.v === null){
                    if (!declineReturn()) return {steps: p.steps, failedAt: i, declining: true};
                    declined = true;
                    taken++;
                    continue;
                  }
                  if (!sowStep(sowSlug(step.v))) return {steps: p.steps, failedAt: i};
                  if (S.hand.length !== 1) return {steps: p.steps, failedAt: i, lifted: S.hand.length};
                  if (!sowStep(sowSlug(forcedStep()))) return {steps: p.steps, failedAt: i,
                                                               landing: true};
                  taken++;
                  continue;
                }
                if (!sowStep(sowSlug(step.v))) return {steps: p.steps, failedAt: i};
                taken++;
              }
              var last = SOW.nodes[p.last];
              return {steps: p.steps, hand: S.hand.length, start: start, end: headcount(),
                      declined: declined, skipped: skipped,
                      running: WALK.at !== null, phase: S.phase, lit: Object.keys(S.offers).length,
                      lastAsk: last.decision, taken: taken, autoed: autoed,
                      offered: (last.lit || []).slice().sort(function(a, b){ return a - b; }),
                      standing: standing()};
            }
            """,
        ])
        got = _node(prelude, "paths(SOW.root, [], []).map(walk)")
        assert got, "%s contains no path at all" % label

        for r in got:
            where = "%s route %s" % (label, [st["v"] for st in r["steps"]])
            assert "failedAt" not in r, (
                "the page could not take step %s of %s" % (r.get("failedAt"), where))
            assert "outOfStepAt" not in r, (
                "at step %s of %s the recording asks %r and the page is asking %r"
                % (r.get("outOfStepAt"), where, r.get("expected"), r.get("asking")))
            assert r["hand"] == 0, (
                "%s ends with %d still in hand, which is a turn that cannot be finished"
                % (where, r["hand"]))
            assert r["start"] == r["end"], (
                "%s started with %d acolytes and ended with %d" % (where, r["start"], r["end"]))
            assert "lifted" not in r, (
                "%s lifts %s for a return, which brings one acolyte home and not a fistful"
                % (where, r.get("lifted")))
            assert "landing" not in r and "declining" not in r, (
                "%s could not finish a return: %s" % (where, r))
            assert r["lastAsk"] == "selected_duty", (
                "%s does not end on a duty to resolve: %s" % (where, r))
            # AND IT LEAVES THE PHASE WHERE IT FOUND IT. The walk used to hand the board to
            # Action Selection the moment the hand emptied; the confirm crosses that boundary
            # now, so a finished walk is a finished walk and nothing more. The harness starts
            # each path with startRecordedSow, which opens at the beginning of a turn.
            #
            # UNLESS THE PATH REFUSED A RETURN, which is the one thing in a walk that does move
            # the phase -- because where a refusal leaves you is part of what refusing means,
            # and it is the same move the confirm makes when you press it having taken nothing.
            # A DECLINED SKIP IS NOT ONE OF THEM. It ends the sow where the plain sow ends and
            # leaves the phase alone, because the gesture that declines it is the confirm, and
            # the confirm crosses the boundary itself one line later.
            want = geo["sowPhase"] if r["declined"] else geo["sowPhase"]
            assert not (r["declined"] and r["skipped"]), (
                "%s both refused a return and declined a skip, and the two move the phase "
                "differently: %s" % (where, r))
            assert not r["running"] and r["lit"] == 0 and r["phase"] == want, (
                "%s leaves the walk running, a tile lit, or the phase somewhere the walk should "
                "not have put it: %s" % (where, r))
            assert r["offered"] == r["standing"], (
                "%s ends with the engine offering %s but this seat standing on %s, so handing "
                "the board back to Action Selection would mark the wrong duties"
                % (where, r["offered"], r["standing"]))


def test_the_board_names_two_phases_and_the_facts_carry_the_rest(tmpl):
    """TWO PHASES AND TWO FACTS, WHERE THERE WERE FOUR ROOMS.

    "Beginning of Turn" and "End of Turn" were phases of their own, each with a screen and a
    press. Neither is a place a player sits: the beginning of a turn is the turn before anybody
    has been picked up, and the end of one is the turn after a duty action or a Tithe has been
    chosen. Both happen INSIDE the two phases that remain, and both are facts the board already
    holds -- `S.lifted` and `S.resolved`.

    THE ENGINE SAID SO ALL ALONG. It has no phases: turn_steps offers a start-of-turn
    relocation while `resolution_committed` is false and an end-of-turn one once it is true.
    One flag, two sides, drawn here for a while as four rooms.

    THE KEY IS NOT THE LABEL. The page compares S.phase against the keys in a dozen places and
    the recordings never mention them, so a label may change without the page noticing.

    Falsify: add a phase back; rename a key; publish the table without the constants the page
    compares against; type "ready" or "endturn" into the page instead of asking the facts.
    """
    geo = _load("geometry")
    labels = [lbl for _k, lbl, _line, _done in geo.PHASES]
    assert labels == ["Sowing", "Action"], (
        "the board no longer names the two phases it has: %s" % labels)
    assert geo.SOW_PHASE == "sow" and geo.LIVE_PHASE == "action", (
        "the phase keys moved, and the page compares against them")
    payload = geo.as_dict()
    for key in ("sowPhase", "livePhase"):
        assert key in payload, "the page is not told which phase %r is" % key
    # AND THE TWO THAT HAVE GONE ARE NOT STILL PUBLISHED. A key nothing draws is a room waiting
    # to be walked back into.
    for gone in ("readyPhase", "endTurnPhase"):
        assert gone not in payload, (
            "geometry still publishes %r, so the phase it names can be set again without "
            "anybody deciding to" % gone)
    assert [p["key"] for p in payload["phases"]] == [k for k, _l, _n, _d in geo.PHASES], (
        "the phase row and the constants disagree about the order")

    # AND THE PAGE ASKS THE FACTS RATHER THAN SPELLING THE ROOMS. A typed "endturn" is a typo
    # nothing catches, and now it is a typo naming something that does not exist.
    page = _code(tmpl)
    assert "GEO.livePhase" in page and "GEO.sowPhase" in page, (
        "the page does not read the phases it was given")
    for gone in ('"endturn"', "'endturn'", '"ready"', "'ready'"):
        assert gone not in page, (
            "the page still types %s, which is a phase the board no longer has" % gone)
    for fact in ("S.lifted", "S.resolved"):
        assert fact in page, (
            "the page does not carry %s, so the moments the two phases absorbed have nowhere "
            "to live" % fact)


def test_what_follows_a_turn_is_asked_of_the_tile_and_of_what_was_taken(gen):
    """THE ENGINE'S ANSWER DEPENDS ON BOTH, SO THE RECORDING IS KEYED BY BOTH.

    Taking a Duty action sends the acting acolyte home to the City, so there is always somebody
    to send out again; taking the Tithe leaves it standing, so a sow that lifted the City leaves
    nobody. Measured when library_2p was recorded: six of its eleven chosen tiles disagree
    between the two, which is why collapsing them would either offer a move with nobody to move
    or hide one the engine allows.

    AND BOTH KINDS REALLY OCCUR, because a recording that only ever had one would let a page
    that ignored the distinction pass this.

    Falsify: key the question on the tile alone; record only one kind; let a leaf ask about a
    tile it never offered; point a kind at the other kind's node.
    """
    asked = [r for r in gen.sow_offers() if r.get("end_turn_building")]
    assert asked, "nothing recorded asks a question after the turn"
    for rec in asked:
        where = gen.sow_label(rec)
        kinds, split = set(), 0
        for nid, leaf in rec["nodes"].items():
            if leaf["decision"] != "selected_duty":
                assert "end_turn" not in leaf, (
                    "%s hangs an end-of-turn question on %r, which asks %r"
                    % (where, nid, leaf["decision"]))
                continue
            for duty, per_kind in (leaf.get("end_turn") or {}).items():
                assert int(duty) in leaf["lit"], (
                    "%s asks after %s at %r, a tile it never offered" % (where, duty, nid))
                kinds |= set(per_kind)
                if len(per_kind) == 1:
                    split += 1
                for kind, to in per_kind.items():
                    node = rec["nodes"][to]
                    assert node.get("when") == "end_turn" and node.get("took") == kind, (
                        "%s reaches %r by taking %r and it says %r was taken when %r"
                        % (where, to, kind, node.get("took"), node.get("when")))
        assert kinds == {"action", "tithe"}, (
            "%s records %s, so one side of the distinction is never exercised" % (where, sorted(kinds)))
        assert split, (
            "%s offers the move after every tile and kind alike, so nothing in it would notice a "
            "page that stopped asking what was taken" % where)


def test_the_abbey_is_recorded_and_the_board_does_not_draw_it(gen):
    """WHAT THE ENGINE OFFERS AND WHAT A PAGE SHOWS ARE DIFFERENT QUESTIONS.

    Library may send somebody to the Abbey, which is a pool on the player board this board does
    not draw -- so it is in `moves`, because that is a fact about the engine, and out of `lit`,
    because `lit` is what may be lit and there is nothing to light. `undrawable` is what tells
    that apart from a target the recording simply forgot, which is the same split `selected_duty`
    has had since the sow page refused to draw it.

    AND IT IS NOT A PLACE ON THE BOARD, which is why it is recorded as a name rather than an
    index: the acolyte leaves the nine positions without arriving at any of them.

    Falsify: drop the abbey from the recording; light it; leave it out of `undrawable` so the two
    lists stop accounting for each other.
    """
    wheel = _load("geometry").as_dict()["duties"]
    for rec in gen.sow_offers():
        if not rec.get("end_turn_building"):
            continue
        where = gen.sow_label(rec)
        ends = [n for n in rec["nodes"].values() if n.get("when") == "end_turn"]
        assert ends, "%s names an end-of-turn building and records no question" % where
        for node in ends:
            undrawn = node.get("undrawable") or []
            assert "abbey" in undrawn, (
                "%s no longer records the Abbey, so the recording understates the engine" % where)
            assert set(node["moves"]) == {str(p) for p in node["lit"]} | set(undrawn), (
                "%s moves %s, draws %s and declares %s undrawable, so one is unaccounted for"
                % (where, sorted(node["moves"]), sorted(node["lit"]), sorted(undrawn)))
            for name in undrawn:
                assert not name.isdigit(), (
                    "%s declares position %s undrawable, and every position can be drawn" % (where, name))
            # AND IT OFFERS THE WHOLE WHEEL, which is what the engine said: the targets come
            # from config.duty_positions() and not from where anybody is standing.
            assert len(node["lit"]) == len(wheel), (
                "%s offers %d tiles to send somebody to and the wheel has %d"
                % (where, len(node["lit"]), len(wheel)))


def test_the_end_of_turn_move_is_two_beats_that_conserve_everybody(tmpl, gen):
    """RUN, NOT READ -- every end-of-turn question in every recording, through the page itself.

    THE BOARD HAS TO CATCH UP WITH THE TURN BEFORE IT CAN ASK. The page draws the position after
    the SOW and models nothing about resolving it, but resolving sends the acting acolyte home to
    the City -- which is the whole reason Library is worth having. Asked against the page's own
    picture the City was empty and the lift found nobody, which is exactly what the board did
    before the node's `after` row was applied. So this checks there is somebody to send BEFORE it
    checks that sending them works.

    TWO BEATS, LIKE A RETURN, AND THE SAME ARITHMETIC. One click chooses the tile and lifts
    somebody out of the City; one puts them down there. Nobody is made or lost in between, and
    the hand is empty at the end -- a hand left full is a turn that cannot be finished.

    AND REFUSING IS THE OTHER ANSWER. legal_actions on the resolved state offers exactly one
    thing, an EndTurnAction, so declining is the engine's own branch and not an escape from the
    recording. It moves nobody and leaves the board at the beginning of the next turn.

    Falsify: ask the question without applying the row the engine measured; lift from the tile
    under the pointer instead of from where the step says; lift the fistful; let the landing go
    anywhere; let declining move somebody or leave the walk running; leave the board in the
    phase it was in.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()
    asked = [r for r in gen.sow_offers() if r.get("end_turn_building")]
    assert asked, "nothing recorded asks a question after the turn"

    # AND THE WHOLE BOARD IS REDRAWN, not a subset of it that happens to look right.
    #
    # THIS GUARD USED TO NAME THE PIECES and that is exactly how the bug got in. The commit
    # called render, drawPhases and drawFigures -- three of sowDraw's six -- and the three it
    # named were the three the guard asked for, so the guard agreed with the mistake. What was
    # missing was markOffers(), so the eight tiles the engine had offered sat in S.offers with
    # not one of them drawn: no `offer` class on the board and no pulse running. The state was
    # right and the screen was blank, which no assertion about S.offers can tell you.
    #
    # sowDraw EXISTS FOR THIS AND SAYS SO: "a walk moves four things at once and four callers
    # each remembering a different subset of that is how half-drawn states happen." So the
    # question asked here is whether the commit redraws the way the walk redraws, by name.
    commit = _code(_function(tmpl, "commitTurn"))
    assert "sowDraw()" in commit, (
        "the commit does not redraw the way the walk does, so some part of the board is left "
        "saying the old thing: %s" % commit)
    # AND IT REDRAWS NO OTHER WAY. Presence alone stopped being enough once the commit had two
    # exits, each with its own sowDraw: dropping one of them left the other behind and a
    # presence check saw nothing wrong. What makes this safe is that NONE of sowDraw's parts may
    # be called here directly -- a subset is exactly the shape of the bug.
    for piece in ("markOffers()", "markStanding()", "refreshSowControls()",
                  "render()", "drawPhases()", "drawFigures()", "reconcile()"):
        assert piece not in commit, (
            "the commit hand-rolls %s instead of calling sowDraw, which is the subset problem "
            "sowDraw was written to end: %s" % (piece, commit))
    # BOTH EXITS THAT CHANGE THE BOARD REDRAW IT. The third exit -- nothing to do at all --
    # deliberately does not, because it changed nothing.
    assert commit.count("sowDraw()") == 2, (
        "the commit has %d redraws and it has two ways of ending a turn: one that asks a "
        "question and one that explains why there is none" % commit.count("sowDraw()"))

    driver = """
    function headcount(){
      var n = S.hand.length, k;
      for (k in S.occupancy) n += S.occupancy[k].length;
      return n;
    }
    function mine(slug){
      var who = GEO.players[SOW.seat].id;
      return (S.occupancy[slug] || []).filter(function(x){ return x === who; }).length;
    }
    // THE ANSWERS THAT REACH ONE LEAF, found by walking the recording rather than by taking the
    // node id apart. An id is the decisions taken to get there and this could parse it, but then
    // the harness would carry its own copy of how ids are built and could agree with a page that
    // had stopped building them that way.
    function pathTo(want){
      var found = null;
      (function go(id, so_far){
        if (found) return;
        if (id === want) { found = so_far; return; }
        var node = SOW.nodes[id], k;
        for (k in (node.next || {})) go(node.next[k], so_far.concat([Number(k)]));
        if (node.skip !== undefined) go(node.skip, so_far);
      })(SOW.root, []);
      return found;
    }
    function arrive(leafId, duty, kind){
      // THE SOW IS WALKED, NOT SKIPPED. Jumping to the leaf would leave the board in its opening
      // position, where the City is full -- and then nothing here could tell whether the page
      // catches up with the turn before asking, which is the one thing this most needs to prove.
      startRecordedSow();
      var steps = pathTo(leafId), i;
      if (steps === null) return "no path to " + leafId;
      for (i = 0; i < steps.length && WALK.at !== null; i++) sowStep(sowSlug(steps[i]));
      if (WALK.leaf !== leafId) return "walked to " + WALK.leaf + " and wanted " + leafId;
      // AND THE BOARD IS IN ACTION BY NOW, because the last acolyte landing is what puts it
      // there. The walk above is driven step by step rather than clicked, so the crossing that
      // rides on a click has to be made here instead.
      S.phase = GEO.livePhase;
      S.duty = sowSlug(duty);
      S.slot = kind === "tithe" ? TITHE_SLOT : "actionA";
      S.tithe = kind === "tithe" ? "wheat" : null;
      return commitTurn();
    }
    function everyEndOfTurn(){
      var out = [];
      Object.keys(SOW.nodes).forEach(function(leafId){
        var leaf = SOW.nodes[leafId];
        if (leaf.decision !== "selected_duty") return;
        Object.keys(leaf.end_turn || {}).forEach(function(duty){
          Object.keys(leaf.end_turn[duty]).forEach(function(kind){
            var r = {leaf: leafId, duty: Number(duty), kind: kind,
                     wanted: leaf.end_turn[duty][kind]};
            r.asked = arrive(leafId, Number(duty), kind);
            r.at = WALK.at;
            r.row = (sowNode() || {}).after;
            r.phase = S.phase;
            r.resolved = S.resolved;
            if (WALK.at === null){ out.push(r); return; }
            var node = sowNode(), target = node.lit[0], slug = sowSlug(target);
            r.target = target;
            r.inCity = mine(CITY_SLOT);
            r.lit = Object.keys(S.offers).length;
            r.offered = node.lit.length;
            r.before = headcount();
            r.targetBefore = mine(slug);
            r.firstBeat = sowStep(slug);
            r.hand = S.hand.length;
            r.cityAfterLift = mine(CITY_SLOT);
            r.litAfterLift = Object.keys(S.offers).length;
            r.secondBeat = sowStep(slug);
            r.handEnd = S.hand.length;
            r.targetAfter = mine(slug);
            r.after = headcount();
            r.running = WALK.at !== null;
            r.endPhase = S.phase;
            // and the other answer, from a fresh arrival
            arrive(leafId, Number(duty), kind);
            var was = JSON.stringify(S.occupancy);
            r.refused = declineReturn();
            r.kept = JSON.stringify(S.occupancy) === was;
            r.refusedPhase = S.phase;
            r.refusedRunning = WALK.at !== null;
            out.push(r);
          });
        });
      });
      return out;
    }
    """

    for rec in asked:
        where = gen.sow_label(rec)
        prelude = "\n".join([
            "var SOWS = [%s];" % json.dumps(rec),
            "var SOW = SOWS[0];",
            "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
            "var TITHE_SLOT = %s;" % _decl(tmpl, "TITHE_SLOT"),
            "var GEO = %s;" % json.dumps(geo),
            'var S = {seat: null, hand: [], occupancy: {}, offers: {}, duty: null, slot: null,'
            ' tithe: null, phase: "action", lifted: false, resolved: false};',
            'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
            "function sowDraw(){}",
            "function sowStopRun(){}",
            "function render(){}",
            "function drawFigures(){}",
            "function drawPhases(){}",
            "function onlySlot(){ return null; }",
            "var document = {getElementById: function(){ return null; }};",
            _function(tmpl, "setWalk"),
            _function(tmpl, "sowSlug"),
            _function(tmpl, "sowPos"),
            _function(tmpl, "sowNode"),
            _function(tmpl, "offersFrom"),
            _function(tmpl, "liftFrom"),
            _function(tmpl, "dropAt"),
            _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
            _function(tmpl, "startRecordedSow"),
            _function(tmpl, "relocStep"),
            _function(tmpl, "refusable"),
            _function(tmpl, "askedIn"),
            _function(tmpl, "declineReturn"),
            _function(tmpl, "refusable"),
            _function(tmpl, "forcedStep"),
            _function(tmpl, "sowStep"),
            _function(tmpl, "seatRowTo"),
            _function(tmpl, "committable"),
            _function(tmpl, "endTurnAsk"),
            _function(tmpl, "commitTurn"),
            driver,
        ])
        got = _node(prelude, "everyEndOfTurn()")
        assert got, "%s records no end-of-turn question to walk" % where

        for r in got:
            at = "%s after %s on %s" % (where, r["kind"], r["leaf"])
            assert r["asked"] is True, (
                "%s: the commit did not ask it (%r)" % (at, r["asked"]))
            assert r["at"] == r["wanted"], (
                "%s: committing went to %r and the leaf names %r" % (at, r["at"], r["wanted"]))
            assert r["phase"] == geo["livePhase"], (
                "%s: the question is asked under %r" % (at, r["phase"]))
            assert r["resolved"] is True, (
                "%s: the turn is not marked resolved, so the board cannot tell a turn still "
                "being chosen from one waiting to be ended" % at)
            assert r["inCity"] >= 1, (
                "%s: the question is asked with nobody in the City, so the board never caught up "
                "with the turn" % at)
            assert r["lit"] == r["offered"], (
                "%s: %d tiles lit for %d offered" % (at, r["lit"], r["offered"]))
            assert r["firstBeat"] == "relocation", (
                "%s: the first click did not take (%r)" % (at, r["firstBeat"]))
            assert r["hand"] == 1, (
                "%s: the lift put %d in hand, and this moves one Acolyte" % (at, r["hand"]))
            assert r["cityAfterLift"] == r["inCity"] - 1, (
                "%s: the City went from %d to %d, so the lift came from somewhere else"
                % (at, r["inCity"], r["cityAfterLift"]))
            assert r["litAfterLift"] == 1, (
                "%s: %d tiles lit with somebody in the air, and there is one place to put them"
                % (at, r["litAfterLift"]))
            assert r["secondBeat"] == "relocated", (
                "%s: the landing did not take (%r)" % (at, r["secondBeat"]))
            assert r["handEnd"] == 0, "%s: the hand is still full" % at
            assert r["targetAfter"] == r["targetBefore"] + 1, (
                "%s: the tile went from %d to %d" % (at, r["targetBefore"], r["targetAfter"]))
            assert r["after"] == r["before"], (
                "%s: started with %d and ended with %d" % (at, r["before"], r["after"]))
            assert r["running"] is False, "%s: the walk is still running afterwards" % at
            assert r["endPhase"] == geo["livePhase"], (
                "%s: the board left the end of the turn on its own" % at)
            # NO CHIP REFUSES IT ANY MORE. Declining is the confirm, at both ends of a turn,
            # which is held by the guard on where declining is called from.
            assert r["refused"] is True, "%s: it cannot be refused at all" % at
            assert r["kept"] is True, "%s: refusing moved somebody" % at
            assert r["refusedRunning"] is False, "%s: refusing left the walk running" % at
            assert r["refusedPhase"] == geo["sowPhase"], (
                "%s: refusing left the board at %r rather than the beginning of the next turn"
                % (at, r["refusedPhase"]))


def test_the_pulse_travels_round_the_wheel_rather_than_flashing_at_once(tmpl):
    """EIGHT TILES ON ONE CLOCK IS A STROBE, AND EIGHT IS NEW.

    The pulse had never lit more than four. Measured over every committed recording: a route
    lights one or two and at most four, an omission one, a start-of-turn return two. The
    end-of-turn question lights all EIGHT and always will -- the engine's targets are
    `config.duty_positions()` and do not depend on where anybody stands -- so for the first time
    the whole wheel breathes at once, and in unison that reads as the board flashing rather than
    as a set of choices.

    SO IT LAGS BY WHERE THE TILE SITS, which is the idea the smoke film already uses: eight
    tiles, eight places in one loop. The fraction comes off the clock angle the duty is drawn
    at -- the same number the Merchant's ring is derived from -- so there is no second ordering
    here that could disagree with the ring the sow moves over.

    ONE DURATION, NAMED ONCE. The delay is a fraction of the beat, so a second literal is how a
    wave ends up not closing: the tiles would drift apart instead of travelling.

    AND THE DELAY IS NEGATIVE, so the tiles are already mid-breath when the question arrives
    rather than lighting up one after another the first time round.

    Falsify: put the duration back as a literal in either place; drop the per-tile fraction;
    set it from something other than where the tile is; make the delay positive.
    """
    page = _code(tmpl)
    assert "--offer-beat" in page, "the pulse's duration is no longer named, so the delay cannot be a fraction of it"
    assert "animation:offer var(--offer-beat)" in page, (
        "the pulse no longer takes its duration from the token the delay is computed from")
    assert "animation-delay:calc(-1 * var(--offer-turn, 0) * var(--offer-beat))" in page, (
        "the pulse no longer lags by where the tile sits, so eight lit tiles flash together")
    assert "offer 1.15s" not in page, (
        "the duration is written out a second time, and the two will part company")

    # AND THE FRACTION IS WHERE THE TILE IS, not a counter or an index into a list.
    assert 'setProperty("--offer-turn"' in page, "no tile is told where it sits round the wheel"
    # OFF THE TILE'S ANGLE AND NOT THE DUTY'S. The duty has no angle any more -- it is dealt onto
    # a tile that has one -- and a wave computed from the duty would travel in whatever order the
    # duties happened to land in rather than round the wheel.
    assert re.search(r'setProperty\("--offer-turn",\s*\n?\s*String\(\(clockOfFace\('
                     r'RING_FACES\[ring\]\) % 360\) / 360\)\)', page), (
        "the lag is no longer read off the tile's own clock angle: %s"
        % page[page.index('setProperty("--offer-turn"'):][:220])

    # EIGHT PLACES, EIGHT LAGS. If two duties shared an angle they would breathe together, and
    # the wave would have a seam in it.
    faces = _load("geometry").as_dict()["faces"]
    turns = {f["clock"] % 360 for f in faces}
    assert len(turns) == len(faces) == 8, (
        "%d tiles share %d places round the wheel, so the pulse would pair them up"
        % (len(faces), len(turns)))


def test_the_line_answers_for_the_phase_the_board_says_it_is_in(tmpl, gen):
    """THE HEADING AND THE LINE UNDER IT HAVE TO BE TALKING ABOUT THE SAME THING.

    The status line let a running walk answer whenever there was one, which was right while every
    question a recording had was asked in the phase the walk put the board in. The chips broke
    that: they move the board to any phase, and the end of a turn is the first phase whose
    question a chip cannot reach -- it is asked of the board a confirmed turn leaves behind. So
    loading a Library recording and pressing End of Turn gave a heading saying "End of Turn", no
    tile lit, and a line underneath still reading "Pick up your Acolytes". Three things, two
    stories.

    A WALK ANSWERS FOR ITS OWN PHASE AND NOT FOR ANY OTHER. Which phase that is comes from the
    node -- a relocation says when it is asked, and the sow's three decisions are the sow -- so
    there is one rule rather than a list of cases.

    AND THE END OF A TURN SAYS WHEN ITS QUESTION IS STILL AHEAD, because "nothing lit" and
    "nothing to do here" look identical otherwise.

    Falsify: let the walk answer in every phase again; answer from the phase alone and lose the
    walk's question where it belongs; drop the clause; show the clause once the question has been
    answered.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()
    keys = [p["key"] for p in geo["phases"]]
    lines = {p["key"]: p["line"] for p in geo["phases"]}

    for rec in gen.sow_offers():
        where = gen.sow_label(rec)
        got = _node("\n".join([
            "var SOW = %s;" % json.dumps(rec),
            "var GEO = %s;" % json.dumps(geo),
            "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
            "var TITHE_SLOT = %s;" % _decl(tmpl, "TITHE_SLOT"),
            'var S = {phase: "sow", slot: null, tithe: null, duty: null, offers: {},'
            ' lifted: true, resolved: false};',
            'var WALK = {at: SOW.root, rel: null, leaf: null, shown: null, why: ""};',
            "function titheName(k){ return k; }",
            "function anythingHireable(){ return false; }",
            "function endTurnLine(){ return 'the turn is over'; }",
            "var SOW_ASKS = %s;" % _decl(tmpl, "SOW_ASKS"),
            _function(tmpl, "sowSlug"),
            _function(tmpl, "sowPos"),
            _function(tmpl, "sowNode"),
            _function(tmpl, "placeName"),
            _function(tmpl, "refusable"),
            _function(tmpl, "askedIn"),
            _function(tmpl, "committable"),
            _function(tmpl, "endTurnAsk"),
            _function(tmpl, "endTurnWhyNot"),
            _function(tmpl, "phaseAsks"),
            _function(tmpl, "declinableSkip"),
            _function(tmpl, "sowLine"),
                "function buildingById(){ return null; }",
            _function(tmpl, "endTurnLine"), _function(tmpl, "phaseLine"),
            """
            function everyPhase(){
              var out = {};
              %s.forEach(function(key){
                S.phase = key;
                out[key] = {line: phaseLine(), mine: askedIn(sowNode()) === key,
                            walk: sowLine()};
              });
              return out;
            }
            """ % json.dumps(keys)]), "everyPhase()")

        for key, r in got.items():
            at = "%s in %s" % (where, key)
            if r["mine"]:
                assert r["line"] == r["walk"], (
                    "%s: the walk is asking here and the line says %r instead of %r"
                    % (at, r["line"], r["walk"]))
                continue
            assert r["line"].startswith(lines[key]), (
                "%s: the walk is not asking here and the line says %r rather than this phase's "
                "own %r" % (at, r["line"], lines[key]))
            assert r["walk"] not in r["line"], (
                "%s: the line still carries the walk's question, %r" % (at, r["walk"]))
        # AND THE CLAUSE THAT USED TO HANG OFF THE END OF A TURN HAS GONE WITH THE PHASE. It
        # read "asked once a turn is confirmed", and it existed because a chip could put the
        # board in End of Turn before the turn had been played -- a heading with nothing lit
        # under it. There is no chip and no such phase: the end of a turn is reached only by
        # resolving one, so the question is never ahead of the board that is showing it.
        assert "endTurnNotYet" not in geo["lines"], (
            "geometry still publishes a clause for a phase that cannot be entered early")


def test_a_confirmed_turn_that_asks_nothing_still_says_what_happened(tmpl, gen):
    """CORRECT AND SILENT CANNOT BE TOLD APART FROM BROKEN, AND IT WAS REPORTED AS BROKEN.

    Confirming a turn the engine offers no step after used to do nothing at all: no phase change,
    no tiles, no sentence. The commonest way in is the one that looks most like a bug -- walk
    from the City, take the Tithe on the tile that is already selected, confirm. The sow emptied
    the City and a Tithe brings nobody home, so there is nobody to send out; the board said so by
    saying nothing.

    THE TURN NOW ENDS EITHER WAY. What differs is whether there is a question in it, and the line
    carries the reason. The reason is read off the leaf and not worked out: a tile that asks
    after its action and not after its Tithe names exactly the rule Library turns on.

    WHAT THIS DOES NOT CHECK is whether a tile can be tithed at all -- that is `canTitheAt`'s
    business and it is held elsewhere. This drives the decision the board makes once the state
    exists, which is where the silence was.

    Falsify: go back to doing nothing; move the phase and say nothing; give the same reason for
    both cases; let the clause survive once a question is being asked.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()
    kept, nobody = geo["lines"]["endTurnTitheKept"], geo["lines"]["endTurnNobody"]
    assert kept != nobody, "the two reasons read the same, so neither tells you which it was"

    for rec in gen.sow_offers():
        if not rec.get("end_turn_building"):
            continue
        where = gen.sow_label(rec)
        got = _node("\n".join([
            "var SOWS = [%s];" % json.dumps(rec),
            "var SOW = SOWS[0];",
            "var GEO = %s;" % json.dumps(geo),
            "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
            "var TITHE_SLOT = %s;" % _decl(tmpl, "TITHE_SLOT"),
            'var S = {seat: null, hand: [], occupancy: {}, offers: {}, duty: null, slot: null,'
            ' tithe: null, phase: "action"};',
            'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
            "function sowStopRun(){} function sowDraw(){} function render(){}",
            "function drawFigures(){} function drawPhases(){} function reconcile(){}",
            "function markStanding(){} function markOffers(){} function refreshSowControls(){}",
            "function onlySlot(){ return null; } function titheName(k){ return k; }",
            "var document = {getElementById: function(){ return null; }};",
            "var SOW_ASKS = %s;" % _decl(tmpl, "SOW_ASKS"),
            _function(tmpl, "setWalk"),
            _function(tmpl, "sowSlug"), _function(tmpl, "sowPos"), _function(tmpl, "sowNode"),
            _function(tmpl, "placeName"), _function(tmpl, "refusable"),
            _function(tmpl, "askedIn"), _function(tmpl, "offersFrom"),
            _function(tmpl, "liftFrom"), _function(tmpl, "dropAt"),
            _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
            _function(tmpl, "startRecordedSow"), _function(tmpl, "seatRowTo"),
            _function(tmpl, "committable"), _function(tmpl, "endTurnAsk"),
            _function(tmpl, "endTurnWhyNot"), _function(tmpl, "phaseAsks"),
            _function(tmpl, "commitTurn"), _function(tmpl, "sowLine"),
            _function(tmpl, "declinableSkip"),
                "function buildingById(){ return null; }",
            _function(tmpl, "endTurnLine"), _function(tmpl, "phaseLine"),
            """
            function tryIt(leafId, duty, kind){
              startRecordedSow();
              WALK.leaf = leafId;
              S.phase = GEO.livePhase;
              S.duty = sowSlug(duty);
              S.slot = kind === "tithe" ? TITHE_SLOT : "actionA";
              S.tithe = kind === "tithe" ? "wheat" : null;
              var asked = commitTurn();
              return {asked: asked, phase: S.phase, at: WALK.at, stored: WALK.why,
                      lit: Object.keys(S.offers).length, line: phaseLine(),
                      why: endTurnWhyNot()};
            }
            function everyQuietOne(){
              var out = [];
              Object.keys(SOW.nodes).forEach(function(id){
                var leaf = SOW.nodes[id];
                if (leaf.decision !== "selected_duty" || !leaf.end_turn) return;
                leaf.lit.forEach(function(duty){
                  var kinds = leaf.end_turn[String(duty)] || {};
                  ["action", "tithe"].forEach(function(kind){
                    if (kinds[kind]) return;
                    var r = tryIt(id, duty, kind);
                    r.leaf = id; r.duty = duty; r.kind = kind;
                    r.otherKind = !!kinds[kind === "tithe" ? "action" : "tithe"];
                    out.push(r);
                  });
                });
              });
              return out;
            }
            """]), "everyQuietOne()")
        assert got, "%s has no turn the engine declines to ask after" % where

        for r in got:
            at = "%s after %s on %s/%s" % (where, r["kind"], r["leaf"], r["duty"])
            # IT ADVANCED, AND IT ASKED NOTHING, which are two different facts. The press
            # always leaves Action Selection now -- it used to refuse when the engine offered
            # no step, which left the board exactly as it was and read as the confirm not
            # working. What is empty here is the question, not the press.
            assert r["asked"] is True, "%s: the confirm did not leave Action Selection" % at
            assert r["at"] is None, (
                "%s: it moved on with a question after all (%r)" % (at, r["at"]))
            assert r["phase"] == geo["livePhase"], (
                "%s: the turn was confirmed and the board stayed in %r" % (at, r["phase"]))
            assert r["at"] is None and r["lit"] == 0, (
                "%s: nothing is offered and the board lit %d tiles" % (at, r["lit"]))
            want = kept if (r["kind"] == "tithe" and r["otherKind"]) else nobody
            assert r["why"] == want, (
                "%s: the reason given is %r and it should be %r" % (at, r["why"], want))
            # AND IT IS KEPT, not recomputed. Entering End of Turn refuses the choice the reason
            # was read from -- the action phase has passed -- so a line that worked it out again
            # would find nothing to read and say the question was still ahead.
            assert r["stored"] == want, (
                "%s: the reason was not kept at the commit (%r)" % (at, r["stored"]))
            assert want in r["line"], (
                "%s: the line does not carry the reason: %r" % (at, r["line"]))
            # THE CLAUSE THAT SAID "STILL AHEAD" HAS GONE WITH THE PHASE IT GUARDED. It
            # existed because a chip could put the board at the end of a turn before one
            # had been played; the end of a turn is reached only by resolving one now, so
            # there is no state where the question is ahead of the board showing it.
            assert "endTurnNotYet" not in geo["lines"], (
                "geometry still publishes a clause for a moment that cannot be reached "
                "early, so the line can promise a question that is already answered")

    # AND THE LINE READS THE KEPT ONE. This harness stubs reconcile(), so working the reason out
    # again would still answer here -- on the real page it would not, because entering End of
    # Turn refuses the choice it is read from and the sentence would come back empty. A driven
    # check cannot show that without rebuilding half the board, so the source is pinned instead.
    # IT MOVED WITH THE PHASE IT BELONGED TO. The reason used to be appended to the end-of-turn
    # phase's own line inside phaseLine; that phase has gone and the sentence that replaced it
    # is endTurnLine, so the reading moved there rather than being dropped.
    line_fn = _code(_function(tmpl, "endTurnLine"))
    assert "WALK.why" in line_fn, "the line no longer reads the reason that was kept"
    assert "endTurnWhyNot()" not in line_fn, (
        "the line works the reason out again, and by then the choice it reads has been refused")


def test_the_end_of_turn_question_is_reached_by_confirming_and_not_by_browsing(tmpl):
    """Confirming out of Action Selection is what puts the end-of-turn question on the board.

    THIS GUARD HELD THE OPPOSITE AND ITS SUBJECT IS GONE. Pressing the End of Turn chip used to
    call showEndTurn(), which borrowed a recorded end-of-turn question so the phase had something
    to show without a whole turn being played. The chips are a readout now -- the confirm is the
    only way between phases -- so that gesture does not exist, and showEndTurn() and the
    anEndTurnQuestion() it leaned on went with it rather than staying as code nothing reaches.

    WHAT REPLACES IT IS THE REAL THING. commitTurn() asks the engine what this turn offers and
    puts THAT up, and says why when the answer is nothing -- which was already the behaviour for
    a turn you played, and is now the only behaviour. A borrowed question was a demonstration; the
    board shows your own turn's.

    Falsify: wire the browsing back in; let commitTurn leave the phase without asking or saying
    why.
    """
    body = _code(tmpl)
    for gone in ("showEndTurn", "anEndTurnQuestion"):
        assert gone not in body, (
            "%s is back, so a question nobody reached can be put on the board again" % gone)

    commit = _code(_function(tmpl, "commitTurn"))
    assert "endTurnAsk()" in commit, (
        "the turn no longer asks the engine what it offers:\n%s" % commit)
    assert "setWalk(" in commit, (
        "the question is not put on the board when the turn is confirmed:\n%s" % commit)
    assert "endTurnWhyNot()" in commit, (
        "a turn that offers nothing no longer says why, which is indistinguishable from the "
        "confirm not having registered -- the fault this whole control was built around:\n%s"
        % commit)


def test_a_duty_action_is_choosable_only_in_the_phase_that_asks_for_one(tmpl):
    """ONE RULE, AND IT USED TO BE A LIST OF EXCEPTIONS.

    "Outside Action Selection every duty is open" was never a claim about the game -- it was the
    honest state of phases that were labels with nothing behind them. One by one they stopped
    being labels: Beginning of Turn asks a Dormitory return, Sowing walks a recorded sow, End of
    Turn sends somebody out. In all three the board is asking something that is not "which duty
    do you act on", and a duty action is not choosable in any of them.

    SO THE RULE COLLAPSED to the thing it was always circling: an action may be taken in the
    phase that asks for one, by a seat standing there. The phases are not symmetrical in WHY --
    before, the choice has not been offered; after, it has been made -- but neither is yours now.

    ONE PREDICATE, FOUR READERS. Both cards, the Tithe and the charcoal layer all ask takeable(),
    so this is one line rather than a rule in four places, and none of the readers names a phase.

    AND THE TILE STILL ANSWERS. A return, a sow step and a Library move are different questions
    asked on the same tiles; the guards that drive those run in those phases.

    Falsify: open the duties again in any phase but Action Selection; close them in Action
    Selection; name a phase inside takeable; leave the chosen-duty gold on where the cards are
    out of reach.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()
    got = _node("\n".join([
        "var GEO = %s;" % json.dumps(geo),
        'var S = {seat: "p1", occupancy: {}, duty: null, phase: "action"};',
        "GEO.duties.forEach(function(d){ S.occupancy[d.slug] = ['p1']; });",
        _function(tmpl, "standsOn"),
        _function(tmpl, "actionPhase"),
        _function(tmpl, "eligible"),
        _function(tmpl, "dutyChosen"),
        """
        function sweep(){
          var out = {};
          GEO.phases.forEach(function(p){
            S.phase = p.key;
            out[p.key] = {
              open: GEO.duties.filter(function(d){ return eligible(d.slug); }).length,
              chosen: GEO.duties.filter(function(d){ S.duty = d.slug;
                                                     return dutyChosen(d.slug); }).length
            };
          });
          return out;
        }
        """]), "sweep()")

    n = len(geo["duties"])
    live = geo["livePhase"]
    assert got[live]["open"] == n, (
        "Action refuses a duty this seat is standing on")
    # AND SOWING IS THE OTHER ONE, which is the whole of "every phase but this". It was a list
    # of three while there were four rooms; the two that have gone took their entries with them.
    assert got[geo["sowPhase"]]["open"] == 0, (
        "%d of %d duties are choosable in Sowing, which is not the phase that asks for one"
        % (got[geo["sowPhase"]]["open"], n))

    # AND THE GOLD IS ON ONLY WHILE THE CHOOSING IS. Frames saying "chosen" over cards saying
    # "out of reach" is the board contradicting itself about the same tile.
    assert got[live]["chosen"] == n, "Action no longer marks the duty you have chosen"
    assert got[geo["sowPhase"]]["chosen"] == 0, (
        "the chosen-duty frames are still lit in Sowing")

    # AND NO READER NAMES A PHASE. takeable is the one predicate; the phase half lives in
    # eligible, so tightening it reaches all four readers at once.
    takeable = _code(_function(tmpl, "takeable"))
    assert "eligible(" in takeable and "standsOn(" in takeable, (
        "takeable no longer asks both halves: %s" % takeable)
    for named in ("sowPhase", "livePhase"):
        assert named not in takeable, (
            "takeable names %s as well as eligible, so there are two places to change: %s"
            % (named, takeable))


def SOW_HAS_REFUSAL(rec):
    """Whether a recording holds a question the engine lets you refuse, at either end."""
    return any(("skip" in n) or ("decline" in n) for n in rec["nodes"].values())


def test_a_turn_is_two_phases_and_the_last_acolyte_crosses_the_first_boundary(tmpl, gen):
    """A TURN WAS FOUR ROOMS WITH A PRESS BETWEEN EACH, AND IT IS TWO WITH ONE PRESS INSIDE.

    "Beginning of Turn" was never somewhere a player sits -- it is the turn before anybody has
    been picked up, which happens inside Sowing. "End of Turn" is not one either -- it is the
    turn after a duty action or a Tithe has been chosen, which happens inside Action. Each was
    a whole screen with its own confirm, standing for a fact about the turn so far.

    AND THE SOW'S BOUNDARY IS NOT A PRESS AT ALL. The last acolyte landing is what crosses it:
    a press that can only mean "yes, I have finished" at a moment the board can already see is
    a press for nothing. What is left is one press in Action that takes the duty action or the
    Tithe, and one that ends the turn.

    EXCEPT WHERE SOMETHING IS STILL OPEN TO REFUSE. A skip the engine offers is optional, and
    refusing it is a move rather than an absence -- so the confirm comes back in Sowing for
    exactly as long as there is something to refuse. Measured: a Cloisters sow asks its skip
    with the hand already empty, so a board that crossed on the landing alone would walk past
    the question.

    Falsify: make the sow wait for a press again; cross while somebody is still in hand; offer
    the confirm in Action before anything is chosen; let the turn stop instead of coming round.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()
    order = [p["key"] for p in geo["phases"]]
    assert order == ["sow", "action"], (
        "a turn is no longer the two phases this guard was written for: %s" % order)

    for rec in gen.sow_offers():
        where = gen.sow_label(rec)
        got = _node("\n".join([
            "var SOWS = [%s];" % json.dumps(rec),
            "var SOW = SOWS[0];",
            "var GEO = %s;" % json.dumps(geo),
            "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
            "var TITHE_SLOT = %s;" % _decl(tmpl, "TITHE_SLOT"),
            "var COMMIT = %s;" % _decl(tmpl, "COMMIT"),
            "var CONTROLS = {};",
            'var S = {seat: null, hand: [], occupancy: {}, offers: {}, duty: null, slot: null,'
            ' tithe: null, phase: "action"};',
            'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
            "function sowStopRun(){} function sowDraw(){} function render(){}",
            "function drawFigures(){} function drawPhases(){} function reconcile(){}",
            "function markStanding(){} function markOffers(){} function refreshSowControls(){}",
            "function onlySlot(){ return null; } function forcedStep(){ return -1; }",
            # THE WALK IS DRIVEN THROUGH THE PAGE'S OWN CLICK, not through sowStep underneath
            # it. The crossing rides on the click -- it is what a landing does -- so a guard
            # that stepped the walk directly would never ask for it.
            "function sfxWake(){} function sfx(){} function sowRunOn(){}",
            _function(tmpl, "landed"), _function(tmpl, "gathered"),
            _function(tmpl, "sowClick"),
            "var document = {getElementById: function(){ return null; }};",
            _function(tmpl, "setWalk"),
            _function(tmpl, "sowSlug"), _function(tmpl, "sowPos"), _function(tmpl, "sowNode"),
            _function(tmpl, "askedIn"), _function(tmpl, "refusable"),
            _function(tmpl, "offersFrom"),
            _function(tmpl, "liftFrom"), _function(tmpl, "dropAt"),
            _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
            _function(tmpl, "startRecordedSow"), _function(tmpl, "relocStep"),
            _function(tmpl, "sowStep"), _function(tmpl, "declineReturn"),
            _function(tmpl, "seatRowTo"), _function(tmpl, "committable"),
            _function(tmpl, "declinableSkip"), _function(tmpl, "declineSkip"),
            # confirmable() now also answers a waiting hire. These harnesses are about phases
            # and sows, so the state is declared empty; without it the first clause throws.
                _function(tmpl, "sowDone"), _function(tmpl, "sowRefusable"),
            _function(tmpl, "sowFinishedItself"), _function(tmpl, "crossToAction"),
            _function(tmpl, "confirmable"),
            _function(tmpl, "endTurnAsk"), _function(tmpl, "endTurnWhyNot"),
            _function(tmpl, "phaseAsks"), _function(tmpl, "commitTurn"),
            _function(tmpl, "endTurn"), _function(tmpl, "advancePhase"),
            """
            // ANSWER WHATEVER THE SOW IS ASKING, one beat at a time -- a relocation is two of
            // them, a lift and a landing, and the rest are one each.
            function walkTheSow(){
              var spin = 0;
              while (WALK.at !== null && askedIn(sowNode()) === GEO.sowPhase && spin++ < 60){
                var n = sowNode();
                if (n.decision === "relocation"){
                  if (WALK.rel === null) sowClick(sowSlug(n.lit[0]));
                  else sowClick(sowSlug((n.moves[String(WALK.rel)] || {}).to));
                  continue;
                }
                if (!n.lit || !n.lit.length) break;
                if (!sowClick(sowSlug(n.lit[0]))) break;
                if (S.phase !== GEO.sowPhase) break;   // the last landing crossed it
              }
            }
            function aTurn(){
              startRecordedSow();
              var out = [];
              // 1. the turn opens in Sowing with nobody picked up
              out.push({at: S.phase, ready: confirmable(), lifted: S.lifted});
              walkTheSow();
              // 2. and the sow crosses itself, unless something is still open to refuse
              out.push({at: S.phase, ready: confirmable(), lifted: S.lifted});
              if (S.phase === GEO.sowPhase) advancePhase();   // a refusable skip wants the press
              out.push({at: S.phase, ready: confirmable(), lifted: S.lifted});
              // 3. Action waits for a choice
              S.duty = sowSlug(SOW.nodes[WALK.leaf] ? SOW.nodes[WALK.leaf].lit[0] : 1);
              S.slot = "actionA";
              out.push({at: S.phase, ready: confirmable(), resolved: S.resolved});
              advancePhase();
              // 4. resolved, and the press is always there to end the turn
              out.push({at: S.phase, ready: confirmable(), resolved: S.resolved});
              advancePhase();
              // 5. and round again, with both facts put down
              out.push({at: S.phase, ready: confirmable(), lifted: S.lifted,
                        resolved: S.resolved});
              return out;
            }
            // AND SOWING BY HAND, which has no walk to ask. The only completion a by-hand sow
            // has is an empty hand: nothing recorded it, so nothing can say how long it should
            // be. Holding people is the one thing that certainly means it is not finished.
            function withPeopleInHand(){
              startRecordedSow();
              S.phase = GEO.sowPhase;
              WALK.at = null;
              var empty = confirmable();
              S.hand = [GEO.players[SOW.seat].id];
              return {emptyHanded: empty, holding: confirmable()};
            }
            """]), "[aTurn(), withPeopleInHand()]")
        got, byHand = got

        # THE SOW IS LEFT WITHOUT A PRESS WHEREVER NOTHING IS OPEN TO REFUSE, and the board is
        # in Action by the third reading either way.
        assert got[0]["at"] == "sow" and got[0]["lifted"] is False, (
            "%s does not open in Sowing with nobody picked up: %s" % (where, got[0]))
        assert got[1]["lifted"] is True, (
            "%s walked a whole sow without picking anybody up: %s" % (where, got[1]))
        # AND THE LANDING IS WHAT CROSSED IT, wherever nothing was left to refuse. Read off the
        # second reading, which is taken before any press: a board still in Sowing there has to
        # have had a question open, and the press that follows answers it.
        assert got[2]["at"] == "action", (
            "%s is still in Sowing after the sow and the press that follows a refusable "
            "question: %s" % (where, [r["at"] for r in got]))
        if got[1]["at"] == "sow":
            assert SOW_HAS_REFUSAL(rec), (
                "%s did not cross on its last landing and had nothing open to refuse, so the "
                "sow needs a press it should not need" % where)
        else:
            assert got[1]["at"] == "action", (
                "%s crossed into %r rather than Action" % (where, got[1]["at"]))
        assert got[3]["ready"] is True and got[3]["resolved"] is False, (
            "%s does not offer the confirm once a duty action is chosen: %s" % (where, got[3]))
        assert got[4]["at"] == "action" and got[4]["resolved"] is True, (
            "%s leaves Action to resolve the turn, which is a phase that no longer exists: %s"
            % (where, got[4]))
        assert got[4]["ready"] is True, (
            "%s withdraws the confirm once the turn is resolved, so the turn cannot be ended"
            % where)
        # AND ROUND AGAIN, WITH BOTH FACTS PUT DOWN. A turn that opened believing its acolytes
        # were up would shut Dormitory's window before the first press of the next one.
        assert got[5]["at"] == "sow", (
            "%s does not come round to the beginning of the next turn: %s" % (where, got[5]))
        assert got[5]["lifted"] is False and got[5]["resolved"] is False, (
            "%s carries a turn's facts into the next one: %s" % (where, got[5]))

        # AND A SOW WORKED BY HAND IS NOT FINISHED WHILE YOU ARE HOLDING ANYBODY. With no walk
        # running the board cannot tell a sow that has not begun from one that is over, so an
        # empty hand reads as done -- which is honest, and would strand nobody. A full hand is
        # the one state that certainly is not.
        assert byHand["emptyHanded"] is True, (
            "%s refuses the confirm in a by-hand sow with nothing in hand, which no recording "
            "can contradict and which would strand anybody sowing by hand" % where)
        assert byHand["holding"] is False, (
            "%s offers the confirm with Acolytes still in hand, so the sow can be called "
            "finished halfway through" % where)


def test_a_finished_sow_cannot_be_started_again_by_hand(tmpl, gen):
    """A WALK THAT IS OVER IS NOT A WALK THAT WAS NEVER THERE.

    A recorded sow puts itself down at its leaf: WALK.at goes back to null while the phase waits
    for the confirm, because the sow being finished and the player being finished with Sowing
    are two different facts. For that gap the board read "no walk" as "sow this one by hand" --
    and pressing a duty you still stood on lifted somebody into the hand with every offer
    already gone. There was no tile that would take them, so they could not be put down; and a
    full hand withdraws the confirm, so the turn could not be finished either. Reset was the
    only way out of a phase you had done nothing wrong in. Reported from the board.

    SO THE HAND-WORKED SOW IS WHAT HAPPENS WHEN NO RECORDING HAS SOWN THIS TURN, which WALK.leaf
    answers: it is the walk's address, set at the leaf and cleared when the turn ends.

    Falsify: let the by-hand lift wake up again once WALK.at is null; or hold the walk open at its
    leaf to prevent it, which takes the confirm's boundary away again.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()
    COMMIT = _decl(tmpl, "COMMIT")

    for rec in gen.sow_offers():
        where = gen.sow_label(rec)
        got = _node("\n".join([
            "var SOWS = [%s];" % json.dumps(rec),
            "var SOW = SOWS[0];",
            "var GEO = %s;" % json.dumps(geo),
            "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
            "var COMMIT = %s;" % COMMIT,
            'var S = {seat: null, hand: [], occupancy: {}, offers: {}, duty: null, slot: null,'
            ' tithe: null, phase: "action", editing: false};',
            'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
            "function sfxWake(){} function sfx(){} function render(){}",
            "function sowStopRun(){} function sowDraw(){} function sowRunOn(){}",
            "function drawFigures(){} function drawPhases(){} function reconcile(){}",
            "function markStanding(){} function markOffers(){} function refreshSowControls(){}",
            "function onlySlot(){ return null; } function forcedStep(){ return -1; }",
            "var document = {getElementById: function(){ return null; }};",
            _function(tmpl, "setWalk"),
            _function(tmpl, "sowSlug"), _function(tmpl, "sowPos"), _function(tmpl, "sowNode"),
            _function(tmpl, "askedIn"), _function(tmpl, "sowAsksHere"),
            _function(tmpl, "refusable"),
            _function(tmpl, "offersFrom"), _function(tmpl, "liftFrom"),
            _function(tmpl, "dropAt"), _function(tmpl, "landed"), _function(tmpl, "gathered"),
            _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
            _function(tmpl, "startRecordedSow"), _function(tmpl, "relocStep"),
            _function(tmpl, "sowStep"), _function(tmpl, "sowClick"),
            _function(tmpl, "declineReturn"), _function(tmpl, "seatRowTo"),
            _function(tmpl, "committable"), _function(tmpl, "sowDone"),
            _function(tmpl, "sowRefusable"), _function(tmpl, "sowFinishedItself"),
            _function(tmpl, "crossToAction"),
            _function(tmpl, "declinableSkip"), _function(tmpl, "declineSkip"),
            # confirmable() now also answers a waiting hire. These harnesses are about phases
            # and sows, so the state is declared empty; without it the first clause throws.
                _function(tmpl, "confirmable"), _function(tmpl, "endTurnAsk"),
            _function(tmpl, "endTurnWhyNot"), _function(tmpl, "commitTurn"),
            _function(tmpl, "endTurn"),
            _function(tmpl, "advancePhase"), _function(tmpl, "standsOn"),
            _function(tmpl, "actionPhase"), _function(tmpl, "eligible"),
            _function(tmpl, "takeable"), _function(tmpl, "pickDuty"),
            """
            function board(){ return JSON.stringify([S.occupancy, S.hand]); }
            function walkTheSow(){
              var spin = 0;
              while (WALK.at !== null && askedIn(sowNode()) === GEO.sowPhase && spin++ < 40){
                if (sowNode().decision === "relocation") break;
                sowStep(sowSlug(sowNode().lit[0]));
              }
            }
            function afterTheSow(){
              startRecordedSow();
              advancePhase();                      // the confirm, into Sowing
              walkTheSow();
              var mine = GEO.duties.map(function(d){ return d.slug; })
                           .filter(function(s){ return standsOn(S.seat, s); });
              var was = board(), ready = confirmable();
              mine.forEach(function(slug){ pickDuty(slug); });
              return {phase: S.phase, at: WALK.at, leaf: WALK.leaf, pressed: mine.length,
                      readyBefore: ready, readyAfter: confirmable(), hand: S.hand.length,
                      moved: board() !== was, asks: sowAsksHere()};
            }
            """]), "afterTheSow()")

        assert got["phase"] == geo["sowPhase"] and got["at"] is None, (
            "%s is not sitting in a finished sow: phase=%r WALK.at=%r"
            % (where, got["phase"], got["at"]))
        assert got["leaf"] is not None, (
            "%s walked its sow out and kept no leaf, so nothing can tell a finished walk from an "
            "absent one" % where)
        # AND THE PHASE IS STILL FINISHABLE AFTERWARDS, which is the half of this that strands a
        # turn rather than merely moving somebody: the confirm waits on an empty hand.
        assert got["readyBefore"] is True, (
            "%s does not offer the confirm on a sow it has walked out" % where)
        assert got["pressed"] > 0, (
            "%s leaves the seat standing nowhere after its sow, so nothing was pressed" % where)
        assert got["moved"] is False and got["hand"] == 0, (
            "%s lifted %d into the hand when %d duties it stands on were pressed after the sow "
            "was finished -- with no offer left they cannot be put down"
            % (where, got["hand"], got["pressed"]))
        assert got["readyAfter"] is True, (
            "%s stops offering the confirm after a press in a finished sow, so the turn cannot "
            "be finished and Reset is the only way out" % where)
        assert got["asks"] is False, (
            "%s still says the sow is asking something here after its walk is over" % where)


def test_the_caption_takes_all_four_of_its_measurements_from_geo(tmpl):
    """PORTED FROM THE BOARD THAT IS BEING DELETED, because the claim was never v1's.

    The caption over an action card is drawn from four numbers -- its size, its line height and
    its padding on each axis -- and all four are geometry's, because the row's height is computed
    from them. `capLh` is the one with history: it was exported and never applied, so the caption
    took the body's 1.4 while CAP_H had been worked out from a line height the page did not use,
    and the Take Tithe line beside it sat half a pixel out. Both boards drew the caption the same
    way and only v1's copy was guarded; this is that guard, pointed at the board that remains.

    Falsify: type any of the four into the page, or drop capLh again and let the body decide it.
    """
    body = _code(tmpl)
    for key in ("GEO.art.capSize", "GEO.art.capLh", "GEO.art.capPadY", "GEO.art.capPadX"):
        assert key in body, "the action caption no longer takes %s from GEO" % key


def test_hovering_a_duty_makes_no_sound_and_warms_the_beds_on_the_change(tmpl):
    """ALSO PORTED, and it is two rules that come apart in opposite directions.

    NO CUE ON A HOVER. `mouseover` bubbles, so it fires again every time the pointer crosses from
    a tile to the mark inside it -- the same duty twice. A cue fired here rattles while you sit
    still over one tile, and the hover cue has no gain of its own to make it quiet.

    AND THE BEDS ARE WARMED, ONCE. An action with eleven beds is nearly 3 MB and takes a moment to
    decode; asked for on the click, the fade starts into silence. Asked for on every crossing, a
    slow sweep re-requests the same buffers over and over. So the prefetch is guarded by the duty
    actually changing, and the guard has to be read BEFORE the new duty is recorded -- afterwards
    there is nothing left to compare against.

    Falsify: play a cue on hover; prefetch unguarded; record the duty before reading what it was.
    """
    body = _code(_function(tmpl, "hover"))
    assert "sfx(" not in body, "hovering a duty plays a cue again: %s" % body
    assert "bedPrefetch(" in body, (
        "hovering no longer warms the beds, so a switch fades in late: %s" % body)
    assert "duty !== was" in body, (
        "the prefetch is not guarded by the duty changing, so crossing one tile re-asks for the "
        "same buffers: %s" % body)
    assert body.index("was = ") < body.index("duty !== was"), (
        "what the pointer was over is recorded before it is read, so the comparison is against "
        "the duty it just moved to: %s" % body)


def test_the_one_restart_is_always_there_and_wears_geometrys_own_name(tmpl, geo):
    """THE CONFIRM COMES AND GOES; THIS ONE DOES NOT.

    The commit is drawn `display:none` until there is something to commit, because a mark that
    is always there reads as a button that is always pressable and it would offer to commit
    nothing. The restart is the opposite case and keeps the opposite rule: restarting a turn
    nobody has touched costs nothing, changes nothing, and asking a player to work out whether
    this one is available today would be a second thing to read in a row whose whole job is to
    be read at a glance.

    AND THERE IS ONE OF THEM NOW. There were two, a phase restart and a turn restart, and they
    stopped being different things when a turn stopped being four rooms: with two phases, one of
    them crossed by the last acolyte landing rather than by a press, "again from the top of this
    phase" and "again from the top of this turn" answer the same question nearly always. The one
    that is left keeps the turn's reach and the phase's cut -- the swirled arrow -- because that
    is the drawing that reads as "again" rather than as "back".

    AND THE NAME IS GEOMETRY'S, like the commit's: two rules turn on it here -- the press it
    answers and the cue it plays -- and a string typed twice is a mark that silently stops
    working the day the row is renamed.

    Falsify: gate the restart on anything; name it in the page; bring the second one back; wire
    the press to something other than the turn's own copy.
    """
    assert _decl(tmpl, "REDO_TURN") == '"%s"' % geo.REDO_TURN_MARK, (
        "the page names the restart %s where geometry calls it %r"
        % (_decl(tmpl, "REDO_TURN"), geo.REDO_TURN_MARK))
    assert geo.REDO_TURN_MARK in geo.MARKS_ORDER, (
        "the restart is not in the row geometry publishes: %s" % (geo.MARKS_ORDER,))
    assert geo.MARKS_ORDER[-1] != geo.REDO_TURN_MARK and geo.MARKS_ORDER[-2] == geo.REDO_TURN_MARK, (
        "the restart is not directly before the mark that ends the turn: %s"
        % (geo.MARKS_ORDER,))
    # AND THERE IS NOT A SECOND ONE, in the row or in the page.
    assert len([m for m in geo.MARKS_ORDER if "redo" in m]) == 1, (
        "the row holds more than one restart again: %s" % (geo.MARKS_ORDER,))
    assert "restartPhase" not in _code(tmpl), (
        "the phase restart is back in the page, so there are two copies of a turn to put back")

    # AND IT WEARS THE CUT GEOMETRY NAMES FOR IT, which is not its own name -- asked of
    # geometry AND of the page, because a mapping nothing reads is a mapping that does nothing.
    # Unread, the lookup falls through to `control:redo_turn`, which no cut answers, and the
    # mark draws the placeholder dimmed as a stand-in: visibly wrong, and wrong in a way no
    # assertion about geometry alone would notice.
    assert geo.MARK_ICON.get(geo.REDO_TURN_MARK) == geo.REDO_ICON, (
        "the restart no longer wears the swirled arrow: %s" % geo.MARK_ICON)
    worn = _node("\n".join([
        "var GEO = {marks: %s};" % json.dumps(geo.as_dict()["marks"]),
        _function(tmpl, "markIcon"),
    ]), "({restart: markIcon(%s), plain: markIcon(\"commit\")})" % json.dumps(geo.REDO_TURN_MARK))
    assert worn["restart"] == "control:%s" % geo.REDO_ICON, (
        "the page asks for %r for the restart, so the mapping geometry publishes is not read "
        "and the mark draws a placeholder" % worn["restart"])
    assert worn["plain"] == "control:commit", (
        "a mark with no exception no longer wears the cut named after it: %r" % worn["plain"])

    draw = _code(_function(tmpl, "drawMarks"))
    assert "name === REDO_TURN" in draw and "restartTurn()" in draw, (
        "the restart mark is not wired to the turn's own copy:\n%s" % draw)

    # AND NOTHING HIDES IT. The commit is the one mark with a rule about being drawn at all, and
    # the page says so in one place -- the line that toggles `off` by name.
    page = _code(tmpl)
    for line in page.splitlines():
        if '"off"' in line:
            assert "COMMIT" in line and "RESTART" not in line, (
                "a mark other than the confirm is being hidden, so the row's contents move "
                "about: %s" % line.strip())


def test_the_turn_restart_goes_back_to_the_turn_and_not_to_the_page(tmpl):
    """The whole turn back: this turn's beginning, on this board, in the first phase.

    BOTH HALVES OF THIS WERE REPORTED FROM USE AND BOTH WERE THE SAME MISTAKE. The first version
    hung the turn restart on `OPENING`, which is the board as the PAGE opened -- the default deal
    before any recording was loaded. Pressing it after choosing the Library scenario threw the
    scenario away along with the decisions made inside it, and left the board in whatever phase
    the page had opened in rather than at the beginning of a turn. Going back to the start of
    this turn and going back to the start of the session are two different journeys.

    SO THE COPY IS TAKEN ON ENTRY TO THE FIRST PHASE, and the hard case is the one a phase cannot
    notice by itself: a new board dealt while the phase does not change. A recording loads into
    the beginning of a turn, which is usually the phase already on screen, so entry alone would
    not fire and the copy would survive as the board the recording had just replaced -- which is
    exactly the bug, one layer down. Whatever deals a board drops the copy, and this drives that.

    Falsify: restore OPENING; take the copy anywhere but the first phase; keep the copy when a
    board is dealt; let the restored board carry the phase it was restarted from.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()
    got = _node("\n".join([
        "var GEO = %s;" % json.dumps({                                      "sowPhase": geo["sowPhase"]}),
        'var S = {seat: "a", hand: [], occupancy: {}, duty: null, slot: null,'
        ' phase: GEO.sowPhase};',
        'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
        "var PHASE_OPENED = null;",
        "var TURN_OPENED = %s;" % _decl(tmpl, "TURN_OPENED"),
        "var PHASE_SEEN = %s;" % _decl(tmpl, "PHASE_SEEN"),
        "function sowStopRun(){} function drawGrid(){}",
        # THE PAGE'S OWN sowDraw ARMS BOTH COPIES; the stub has to arm the turn's or this guard
        # drives a board that never notices a turn beginning. That the real one does it first is
        # held by its own assertion at the end.
        "function sowDraw(){ armTurn(); }",
        _function(tmpl, "setWalk"), _function(tmpl, "snapTurn"), _function(tmpl, "restoreTurn"),
        _function(tmpl, "armTurn"), _function(tmpl, "restartTurn"),
        "function board(){ return JSON.stringify([S, WALK]); }",
        "var out = {};",
        # ---- a turn on the FIRST board, played well away from its beginning
        "S.occupancy = {north: ['a']}; sowDraw();",
        "out.firstOpening = board();",
        "S.occupancy = {south: ['a','a']}; S.duty = 'south'; S.phase = GEO.sowPhase;",
        "setWalk({at: 2, leaf: 1, why: 'mid'}); sowDraw();",
        "out.firstPlayed = board();",
        "out.firstRestarted = restartTurn() && board();",
        # pressing it twice must not walk the board anywhere new
        "out.firstTwice = restartTurn() && board();",
        # ---- A SECOND TURN, reached the way the board reaches one: out of Sowing and back into
        # it, with nothing dealing a board and nothing dropping the copy. Each turn gets its
        # own, or the restart offers the turn before last.
        #
        # OUT MEANS ACTION, which is the only other room there is. It was Sowing-to-Sowing after
        # the phases collapsed, which is not leaving at all -- armTurn never saw the boundary
        # and the second turn kept the first one's copy.
        "S.phase = GEO.livePhase; sowDraw();",
        "S.occupancy = {north: ['a','a']}; S.phase = GEO.sowPhase; setWalk({}); sowDraw();",
        "out.nextTurnOpening = board();",
        "S.occupancy = {city: ['a']}; S.phase = GEO.sowPhase; setWalk({at: 3}); sowDraw();",
        "out.nextTurnRestarted = restartTurn() && board();",
        # ---- now DEAL A NEW BOARD without the phase changing, as loading a recording does
        "S.phase = GEO.livePhase; sowDraw();",
        "S.occupancy = {east: ['a']}; S.duty = null; S.phase = GEO.sowPhase;",
        "setWalk({}); TURN_OPENED = null;",           # what the recording load does
        "sowDraw();",
        "out.secondOpening = board();",
        "S.occupancy = {west: ['a','a']}; S.phase = GEO.sowPhase; setWalk({at: 1, leaf: 0});",
        "sowDraw();",
        "out.secondRestarted = restartTurn() && board();",
        ]), "out")

    assert got["firstPlayed"] != got["firstOpening"], (
        "the harness never moved the board away from the turn's opening, so nothing below means "
        "anything")
    assert got["firstRestarted"] == got["firstOpening"], (
        "the restart landed on %s where the turn opened at %s"
        % (got["firstRestarted"], got["firstOpening"]))
    assert json.loads(got["firstRestarted"])[0]["phase"] == geo["sowPhase"], (
        "the restart leaves the board in %s rather than at the beginning of a turn"
        % json.loads(got["firstRestarted"])[0]["phase"])
    assert got["firstTwice"] == got["firstOpening"], (
        "pressing the restart twice moves the board the second time")

    # AND EACH TURN HAS ITS OWN COPY. A restart that only ever took one would put the board
    # back to the first turn of the session for the rest of it -- which is the reported bug
    # again, reached by playing on rather than by loading anything.
    assert got["nextTurnRestarted"] == got["nextTurnOpening"], (
        "the second turn's restart landed on %s where that turn opened at %s"
        % (got["nextTurnRestarted"], got["nextTurnOpening"]))
    assert got["nextTurnRestarted"] != got["firstOpening"], (
        "the restart still offers the first turn of the session once a second one has begun")

    # THE REPORTED BUG, EXACTLY: a second board dealt in the same phase, and a restart that must
    # come back to THAT one rather than to the first.
    assert got["secondRestarted"] == got["secondOpening"], (
        "after a new board was dealt the restart went back to %s, which is the board it replaced"
        % got["secondRestarted"])
    assert got["secondRestarted"] != got["firstOpening"], (
        "the restart goes back to the page's first board whatever has been dealt since")

    src = _code(_function(tmpl, "restartTurn"))
    assert "OPENING" not in src.replace("TURN_OPENED", ""), (
        "the turn restart is reaching for the page's opening again:\n%s" % src)
    assert "TURN_OPENED" in src, "the turn restart no longer restores the turn's own copy"
    draw = _code(_function(tmpl, "sowDraw"))
    assert "armTurn()" in draw, (
        "the turn's copy is not armed where every draw passes, so a turn that began without one "
        "of the four transitions firing would have none:\n%s" % draw)


def test_a_click_reaches_the_walk_only_where_the_walk_is_asking(tmpl, gen):
    """"A RUNNING WALK OWNS THE BOARD" WAS TRUE UNTIL THE TWO COULD COME APART.

    It was safe while the walk put the board in the phase its question belonged to: there was
    only ever one question going, so any click during a walk was that question's. Opening every
    recording at the beginning of a turn broke it on purpose. Load a Library recording and the
    walk is sitting at the sow's FIRST question while the board is at the beginning of the turn,
    where that question is not asked -- and clicking an Acolyte lifted a fistful as though you
    were sowing, into a hand the beginning of a turn does not draw. The figures left the tile
    and appeared nowhere at all.

    SO THE CLICK ASKS WHERE THE QUESTION BELONGS, not whether a walk exists. A Dormitory return
    is asked at the beginning of a turn and still answers there; a sow node does not, and the
    press falls through to looking at the duty, which is what a press means when nothing is
    being asked of that tile.

    Falsify: take the click whenever a walk is running; take it on the phase alone; let the City
    decide it differently from the duty tiles.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = _load("geometry").as_dict()

    for rec in gen.sow_offers():
        where = gen.sow_label(rec)
        # THE WALK IS ASKING AT THE BEGINNING OF A TURN WHATEVER SHAPE ITS FIRST QUESTION HAS.
        # It used to be a relocation or nothing: an origin belonged to Sowing and the turn began
        # in a room before it, so a recording without a return opened on a board where no press
        # reached the walk. Sowing IS the beginning of a turn now, so both are asked here.
        asksHere = True
        opensWith = rec["nodes"][rec["root"]]["decision"]
        got = _node("\n".join([
            "var SOWS = [%s];" % json.dumps(rec),
            "var SOW = SOWS[0];",
            "var GEO = %s;" % json.dumps(geo),
            "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
            'var S = {seat: null, hand: [], occupancy: {}, offers: {}, duty: null, slot: null,'
            ' tithe: null, phase: "action", editing: false};',
            'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
            "function sfxWake(){} function sfx(){} function render(){}",
            "function sowDraw(){} function sowStopRun(){} function sowRunOn(){}",
            "function onlySlot(){ return null; }",
            "var document = {getElementById: function(){ return null; }};",
            _function(tmpl, "setWalk"),
            _function(tmpl, "sowSlug"), _function(tmpl, "sowPos"), _function(tmpl, "sowNode"),
            _function(tmpl, "askedIn"), _function(tmpl, "sowAsksHere"),
            _function(tmpl, "offersFrom"), _function(tmpl, "liftFrom"),
            _function(tmpl, "dropAt"), _function(tmpl, "landed"), _function(tmpl, "gathered"),
            _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
            _function(tmpl, "startRecordedSow"), _function(tmpl, "relocStep"),
            _function(tmpl, "refusable"),
            _function(tmpl, "forcedStep"), _function(tmpl, "sowStep"),
            _function(tmpl, "sowRefusable"),
            _function(tmpl, "declinableSkip"), _function(tmpl, "sowDone"),
            _function(tmpl, "sowFinishedItself"),
            _function(tmpl, "crossToAction"),
            _function(tmpl, "sowClick"), _function(tmpl, "standsOn"),
            _function(tmpl, "actionPhase"), _function(tmpl, "eligible"),
            _function(tmpl, "takeable"), _function(tmpl, "pickDuty"),
            """
            function board(){
              return JSON.stringify([S.occupancy, S.hand, WALK.at, WALK.rel]);
            }
            function pressEverything(){
              startRecordedSow();
              var asksHere = sowAsksHere();
              var was = board(), moved = [], mine = [];
              GEO.duties.forEach(function(d){
                if ((S.occupancy[d.slug] || []).indexOf(S.seat) >= 0) mine.push(d.slug);
              });
              mine.concat([CITY_SLOT]).forEach(function(slug){
                var before = board();
                pickDuty(slug);
                if (board() !== before) moved.push(slug);
              });
              return {phase: S.phase, asksHere: asksHere, pressed: mine.length + 1,
                      moved: moved, changed: board() !== was};
            }
            """]), "pressEverything()")

        assert got["phase"] == geo["sowPhase"], (
            "%s does not open at the beginning of a turn" % where)
        assert got["asksHere"] is asksHere, (
            "%s opens with the walk asking %r at the beginning of a turn, and its first node is "
            "%r -- both a return and an origin are asked in Sowing now"
            % (where, got["asksHere"], opensWith))
        assert got["moved"], (
            "%s asks %r at the beginning of a turn and no tile would answer it -- so the turn "
            "opens on a board where nothing a player presses reaches the walk"
            % (where, opensWith))


def test_the_recordings_are_found_and_named_by_what_they_cover(gen, tmpl):
    """ADDING ONE SHOULD BE RECORDING A FILE AND NOTHING ELSE.

    One recording covers one reach, because a page cannot ask which building a sow is using and
    a union of several would light tiles further than the acolytes can walk. So there is more
    than one file, and the build finds them rather than carrying a list that somebody has to
    remember to add to.

    AND THE NAME COMES OUT OF THE RECORDING, because a filename is the one part of this anybody
    can rename without meaning to.

    THE REACH ALONE STOPPED BEING THE NAME. A Dormitory recording sows no further than the plain
    one -- the return happens before the sow and uses no route building at all -- so naming by
    reach called two different questions "plain" and the duplicate refusal below would have
    thrown out a perfectly good recording. What tells them apart is the pair: how far the
    acolytes walk, and what was asked before they set off.

    THE PLAIN SOW FIRST, because it is the one the board opens able to walk and the one with
    nothing to explain.

    Falsify: hard-code the list of recordings; label them off their filenames; name them by the
    reach alone again; let the page and the build spell a name differently, which would make the
    picker's labels disagree with the ones the build checked for collisions.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    found = gen.sow_offers()
    assert isinstance(found, list) and len(found) >= 4, (
        "the build is back to fewer recordings than there are questions to ask")
    # THE NAME THE PICKER SHOWS, which the build settles -- the reach, plus the scenario where
    # two recordings of one reach would otherwise read alike.
    labels = [d["label"] for d in found]
    # THE REACH OF THE FIRST ENTRY, not its shown name. The board opens able to walk a sow that
    # needs no building, which is what this holds; once a second board had a plain sow recorded
    # the two collided and both took their scenario, so the first entry reads "plain (on ...)"
    # and the thing being asked is that it is a PLAIN one.
    assert gen.sow_label(found[0]) == "plain", (
        "the board no longer opens on a sow it can walk with no building at all: %s" % labels)
    assert len(set(labels)) == len(labels), "two recordings cover the same thing: %s" % labels
    # AND BOTH ENDS OF A TURN ARE AMONG THEM. Dormitory asks before the sow and Library after
    # the action, and each is only reachable if its own recording is found -- the board cannot
    # ask either question out of nowhere.
    # ASKED OF THE REACH AND NOT OF THE SHOWN NAME, because those came apart the day a second
    # Cloisters recording arrived: the Cloisters sow of cloisters_loop_2p and the Cloisters sow
    # of kogge_and_cloisters_2p both read "cloisters", so both now carry their scenario and
    # neither reads "cloisters" alone. What makes the question REACHABLE is that the reach is
    # recorded at all; what the label has to be is distinct, which the line above holds.
    reaches = [gen.sow_label(d) for d in found]
    for want in ("cloisters", "dormitory", "library"):
        assert want in reaches, (
            "the %s recording is not among them, so that question can never be reached: %s"
            % (want, reaches))
    # AND A RECORDING IS NAMED BY WHICHEVER END IT COVERS, not just by the one that existed
    # first. A label that dropped `end_turn_building` would collide with the plain sow, which
    # reaches exactly as far.
    for rec in found:
        for key in ("route_building", "start_turn_building", "end_turn_building"):
            if rec.get(key):
                assert rec[key] in rec["label"], (
                    "%s covers %s and does not say so in its name (%r)"
                    % (rec["scenario"], rec[key], rec["label"]))

    page = _code(tmpl)
    assert "SOWS.forEach" in page and "sowLabel(rec)" in page, (
        "the picker is not built from the recordings themselves")
    # THE PAGE SHOWS THE NAME THE BUILD SETTLED AND DERIVES NOTHING OF ITS OWN. It used to
    # spell the name itself and drifted three times -- a Dormitory recording read "plain", a
    # Library one read "plain", and the second half of a reach went unnamed so two entries both
    # read "kogge" and the second was unreachable. Each was caught here and each had shipped, so
    # the duplication went rather than being guarded again.
    spell = _code(_function(tmpl, "sowLabel"))
    assert "rec.label" in spell, (
        "the picker does not show the name the build wrote:\n%s" % spell)
    for key in ("route_building", "route_secondary_building", "start_turn_building",
                "end_turn_building", "scenario"):
        assert key not in spell, (
            "the picker spells the name itself again, out of %r -- which is the duplication "
            "that called a Dormitory recording \"plain\" and gave two recordings one "
            "name:\n%s" % (key, spell))
    # AND IT IS STILL RUN over the real recordings, because a recording the build forgot to name
    # would otherwise reach the picker reading "undefined".
    spelled = _node("\n".join(["var SOWS = %s;" % json.dumps(found),
                               _function(tmpl, "sowLabel")]),
                    "SOWS.map(sowLabel)")
    assert spelled == labels, (
        "the picker spells the recordings %s and the build checked %s" % (spelled, labels))


def test_choosing_a_recording_does_not_load_it(tmpl):
    """THE PICKER MUST NOT MOVE THE BOARD UNDER YOU.

    Each recording carries the position it was taken against, so loading one replaces who stands
    where. Doing that on a change event means glancing at the list costs you the board you were
    looking at -- and worse, a walk already running would be half-swapped onto a position it was
    never recorded against, where its lit sets mean nothing.

    Falsify: load on change; leave a running walk alone when the recording changes.
    """
    page = _code(tmpl)
    handler = page[page.index('pickSow.addEventListener("change"'):]
    handler = handler[:handler.index("});") + 3]
    assert "startRecordedSow" not in handler, (
        "choosing a recording loads it, so the board moves when you look at the list: %s"
        % handler)
    assert "stopRecordedSow" in handler, (
        "a running walk survives the recording changing underneath it, and its lit sets no "
        "longer describe the board: %s" % handler)


def test_the_build_refuses_a_recording_it_cannot_walk(gen, tmp_path):
    """A NODE ID THAT LEADS NOWHERE STOPS THE SOW MID-ROUTE, HAND FULL, NOTHING LIT.

    Which looks precisely like the page being broken, and is the one failure a reader of this
    board could not diagnose. The recordings are written by a tool in another language against
    an engine this build may not import, so the build checks the shape it is about to inline
    rather than trusting it -- and it checks every file it found, not the first.

    AND A RECORDING THAT DOES NOT SAY WHAT IT COVERS IS REFUSED TOO, because the picker would
    have nothing to call it and two unnamed ones would collide silently.

    A RETURN BRINGS THREE MORE WAYS TO BE UNWALKABLE, and they fail in the same silent manner:
    a refusal that leads nowhere, an offer that does not say who moves where -- the page would
    light a tile, lift somebody and have no named place to put them -- and a branch that asks
    for something other than an origin, which would leave the board in Sowing for a question
    that is not a sow.

    Falsify: inline the files without checking that every `next` lands somewhere; accept a
    recording with no `route_building`, a `skip` into nothing, an option with no `moves`, or a
    return answered into something that is not a sow.
    """
    good = gen.sow_offers()
    assert good and good[0]["root"] in good[0]["nodes"]

    def refuse(files, because):
        for p in tmp_path.glob("duty_sow_offers*.json"):
            p.unlink()
        for name, d in files.items():
            (tmp_path / name).write_text(json.dumps(d), encoding="utf-8")
        where = gen.SOW_DIR
        try:
            gen.SOW_DIR = tmp_path
            with pytest.raises(SystemExit) as raised:
                gen.sow_offers()
        finally:
            gen.SOW_DIR = where
        assert because in str(raised.value), (
            "the build accepted recordings that %s: %s" % (because, raised.value))

    def one(mangle):
        d = json.loads(json.dumps(good[0]))
        mangle(d)
        return {"duty_sow_offers.json": d}

    def break_next(d):
        first = sorted(k for k, v in d["nodes"].items() if v.get("next"))[0]
        key = sorted(d["nodes"][first]["next"])[0]
        d["nodes"][first]["next"][key] = "nowhere"
    refuse(one(break_next), "nowhere")
    refuse(one(lambda d: d.pop("route_building")), "route_building")
    refuse(one(lambda d: d.pop("start_turn_building")), "start_turn_building")

    # AND THE THREE A RETURN ADDS, mangled on the recording that has one rather than on a
    # hand-written node, so these are checking the build against a real shape.
    returns = [r for r in good if r.get("start_turn_building")]
    assert returns, "no recording asks a start-of-turn question, so these refusals are untested"

    def one_return(mangle):
        d = json.loads(json.dumps(returns[0]))
        mangle(d)
        return {"duty_sow_offers_return.json": d}

    def root_of(d):
        return d["nodes"][d["root"]]

    def break_skip(d):
        root_of(d)["skip"] = "nowhere"

    def drop_moves(d):
        root_of(d)["moves"].pop(str(root_of(d)["lit"][0]))

    def answer_into_something_else(d):
        into = root_of(d)["next"][str(root_of(d)["lit"][0])]
        d["nodes"][into]["decision"] = "selected_duty"

    refuse(one_return(break_skip), "declined")
    refuse(one_return(drop_moves), "who moves where")
    refuse(one_return(answer_into_something_else), "not a sow")

    # AND TWO RECORDINGS OF ONE REACH. The picker would show the same name twice and the second
    # would be unreachable -- a file recorded, committed, and silently never walked.
    # TWO RECORDINGS OF ONE REACH ON ONE BOARD ARE THE SAME QUESTION RECORDED TWICE, and still
    # a refusal: there is nothing left to tell them apart by.
    refuse({"duty_sow_offers.json": json.loads(json.dumps(good[0])),
            "duty_sow_offers_twin.json": json.loads(json.dumps(good[0]))}, "same thing")

    # AND TWO OF ONE REACH ON DIFFERENT BOARDS ARE TOLD APART BY THEIR SCENARIO RATHER THAN
    # REFUSED, which is what lets the Cloisters sow of one scenario sit beside the Cloisters sow
    # of another -- and the second of those is exactly what a combined reach needs folded into
    # it. This used to be the refusal above, with a twin whose scenario had been changed.
    elsewhere = json.loads(json.dumps(good[0]))
    elsewhere["scenario"] = "somewhere_else"
    for p in tmp_path.glob("duty_sow_offers*.json"):
        p.unlink()
    (tmp_path / "duty_sow_offers.json").write_text(json.dumps(good[0]), encoding="utf-8")
    (tmp_path / "duty_sow_offers_elsewhere.json").write_text(json.dumps(elsewhere),
                                                             encoding="utf-8")
    where = gen.SOW_DIR
    try:
        gen.SOW_DIR = tmp_path
        both = gen.sow_offers()
    finally:
        gen.SOW_DIR = where
    assert sorted(d["label"] for d in both) == [
        "plain (on %s)" % good[0]["scenario"], "plain (on somewhere_else)"], (
        "two recordings of one reach on different boards are not told apart by their scenario: "
        "%s" % [d["label"] for d in both])


def test_the_marking_note_names_guards_that_exist():
    """A DOC THAT NAMES A TEST IS A CLAIM THE READER CAN CHECK -- UNTIL THE TEST IS RENAMED.

    `ui/board_v2/docs/sow-marking.md` is the note somebody wiring the engine reads first, and it
    was rewritten precisely because the version before it had gone quietly wrong: it still
    described arrows that had been removed, a mark ladder that was superseded, and six open
    questions of which three were settled. A stale note beside correct code is worse than no note,
    because it is the thing that gets believed.

    SO IT CITES ITS GUARDS BY NAME RATHER THAN RESTATING WHAT THEY HOLD, and this is what keeps
    those citations honest. It cannot check that the prose is still true -- nothing can -- but a
    renamed or deleted guard is the common way a sentence stops being backed by anything, and that
    is catchable.

    Falsify: rename a guard the note cites and leave the note alone.
    """
    note = (ROOT / "ui" / "board_v2" / "docs" / "sow-marking.md").read_text(encoding="utf-8")
    cited = sorted(set(re.findall(r"test_[a-z0-9_]+", note)))
    assert cited, "the marking note no longer cites a single guard, so none of it is checkable"

    have = set()
    for path in sorted((ROOT / "tests").rglob("test_*.py")):
        have |= set(re.findall(r"^def (test_[a-z0-9_]+)", path.read_text(encoding="utf-8"), re.M))

    missing = [name for name in cited if name not in have]
    assert not missing, (
        "the marking note cites %s, which no longer exist -- so the note is making claims with "
        "nothing behind them. Rename them in the note, or say in it what replaced them."
        % ", ".join(missing))

# =================================================================================================
# TAKING THE STEPS THAT HAVE ONE ANSWER. Six of the nine shapes have a single successor, so most
# of a sow is a sequence with nothing to decide -- the same observation that took the arrows off
# the wheel. This is the first thing in the page that changes the board without a click.
# =================================================================================================


def test_what_is_forced_is_decided_without_a_clock(tmpl, gen):
    """THE DECISION IS SEPARATE FROM THE TIMER, AND THIS IS WHY.

    A test that waits for a tick and then looks is a test that passes for a year and fails on a
    loaded machine. So the whole of "is the next step forced, and which is it" lives in one
    function with no timer, no drawing and no state in it, and that function is asked here about
    every node of every recording.

    ROUTE STEPS AND LANDINGS, which is four claims at once. A forced skip is taken inside
    sowStep, where nobody moves for it and there is nothing to pace. A single origin is never
    taken: that click is you starting a sow rather than answering a question. `selected_duty` is
    the next phase's business. And a return is both at once -- the lift is a real question and
    is never answered for you, while the landing after it has exactly one place to go, because
    the engine's own step says where, so it is paced like any other placement.

    Falsify: auto-advance an origin, a skip or the lift of a return; leave a landing unforced,
    which would strand an acolyte in the air with the automatic sow on; take a step where more
    than one tile is offered; put a timer or a redraw in the decision.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")

    src = _code(_function(tmpl, "forcedStep"))
    for impure in ("setTimeout", "sowDraw", "sowStep", "S.hand", "S.occupancy", "sfx("):
        assert impure not in src, (
            "the forced-step decision does %s, so it cannot be asked without the board moving "
            "or a clock running: %s" % (impure, src))

    for rec in gen.sow_offers():
        label = rec["route_building"] or "plain"
        prelude = "\n".join([
            "var SOW = %s;" % json.dumps(rec),
            'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
            _function(tmpl, "sowNode"),
            _function(tmpl, "refusable"),
            _function(tmpl, "forcedStep"),
            """
            function answers(){
              var out = {};
              Object.keys(SOW.nodes).forEach(function(id){
                WALK.at = id;
                var n = SOW.nodes[id];
                out[id] = {decision: n.decision, lit: n.lit.length, forced: forcedStep(),
                           refusable: refusable(n)};
                // AND A RETURN IS ASKED TWICE, because one node holds both of its beats: with
                // nobody in the air it is your question, and with somebody in it the landing
                // is the engine's.
                if (n.decision === "relocation"){
                  out[id].inAir = n.lit.map(function(pos){
                    WALK.rel = pos;
                    var was = forcedStep();
                    WALK.rel = null;
                    return {answered: pos, forced: was, to: n.moves[String(pos)].to};
                  });
                }
              });
              WALK.at = null;
              out.__none = forcedStep();
              return out;
            }
            """,
        ])
        got = _node(prelude, "answers()")
        assert got.pop("__none") == -1, (
            "%s: something is forced when no walk is running at all" % label)
        for nid, a in got.items():
            # AND A STEP WITH A WAY PAST IT IS NOT FORCED, however lonely. The step onto
            # Cloisters' extra tile is usually the only one offered, and taking it would be the
            # board using the building for you -- and then charging an acolyte for it.
            want = a["lit"] == 1 and a["decision"] == "route" and not a["refusable"]
            assert (a["forced"] >= 0) == want, (
                "%s node %r asks %r with %d on offer%s, and the page %s take it for you"
                % (label, nid, a["decision"], a["lit"],
                   " and a way past it" if a["refusable"] else "",
                   "would" if a["forced"] >= 0 else "would not"))
            for air in a.get("inAir", []):
                assert air["forced"] == air["to"], (
                    "%s node %r answered at %s leaves the landing at %s unforced (%s), so with "
                    "the automatic sow on the acolyte would stay in the air"
                    % (label, nid, air["answered"], air["to"], air["forced"]))


def test_the_run_is_put_down_by_everything_that_moves_the_board(tmpl):
    """A TICK THAT ARRIVES AFTER ITS BOARD HAS GONE IS THE WHOLE RISK HERE.

    Nothing else in this page changes the board without a click, so every control is written
    assuming nothing can be half-done when it runs: reset restores the opening, the picker swaps
    the recording, a slider tears down all nine rectangles. A run in flight breaks that, and the
    failure is not subtle -- it is an acolyte appearing on the board you just reset.

    SO THERE IS ONE CANCEL AND EVERY PATH GOES THROUGH IT, and the tick carries a token besides,
    so a cancel somebody forgets to add later makes a stale tick inert rather than wrong. Belt
    and braces on purpose: the belt is a list that can be added to incompletely.

    Falsify: load, stop, reset or turn the run off without cancelling; drop the token check.
    """
    page = _code(tmpl)
    stop = _code(_function(tmpl, "sowStopRun"))
    assert "clearTimeout" in stop and "SOWTOKEN++" in stop, (
        "the cancel does not both stop the pending tick and retire the run: %s" % stop)

    for owner in ("startRecordedSow", "stopRecordedSow"):
        assert "sowStopRun();" in _code(_function(tmpl, owner)), (
            "%s leaves a run in flight across a change of board" % owner)

    reset = page[page.index('reset.addEventListener("click"'):]
    reset = reset[:reset.index("});") + 3]
    assert "sowStopRun();" in reset and reset.index("sowStopRun();") < reset.index("restoreOpening"), (
        "reset puts the board back before putting the run down, so a tick can land on the "
        "opening: %s" % reset)

    run = _code(_function(tmpl, "sowRunOn"))
    assert "mine !== SOWTOKEN" in run, (
        "a tick does not check it still belongs to the run it was scheduled for: %s" % run)
    assert run.index("sowStopRun();") < run.index("setTimeout"), (
        "a second run can be scheduled on top of one already in flight: %s" % run)


def test_the_first_automatic_step_waits_like_the_rest(tmpl):
    """AN EVEN BEAT IS WHAT SEPARATES "YOU DID THAT" FROM "IT IS CARRYING ON".

    Placing the first forced acolyte immediately and pausing before the second makes the click
    you just made and the step the board took for you read as one event. Every step waits,
    including the first.

    AND ASKING FOR LESS MOTION TAKES THE TRAVEL, NOT THE RESULT -- the same bargain the pulse
    makes when it holds its colour instead of breathing. One cue for the run, because eight at
    once is a noise rather than a rhythm.

    Falsify: step once before scheduling; pace the run for a reader who asked for less motion.
    """
    run = _code(_function(tmpl, "sowRunOn"))
    # EVERYTHING THAT STEPS IS INSIDE THE TICK. Asked by taking the closure out and looking at
    # what is left, because "does the first step wait" is exactly "is there a step that runs
    # before the first timeout" -- and the step inside the tick is the one that is supposed to.
    paced = run[run.index("var mine"):]
    inside = paced[paced.index("var tick = function(){"):paced.rindex("};") + 2]
    outside = paced.replace(inside, "")
    assert "sowStep" not in outside, (
        "a forced step is taken before the first wait, so it lands on the same beat as your own "
        "click: %s" % outside)
    assert outside.count("setTimeout") == 1, (
        "the paced run does not end by scheduling exactly one tick: %s" % outside)

    assert "lessMotion()" in run, "the run ignores a reader who has asked for less motion: %s" % run
    quiet = run[run.index("lessMotion()"):run.index("var mine")]
    assert "while" in quiet and quiet.count('sfx("place")') == 1, (
        "reduced motion does not resolve the run at once with a single cue: %s" % quiet)


def test_an_acolyte_landing_has_its_own_cue_whichever_way_it_was_placed(tmpl, gen):
    """THE CUE BELONGS TO THE EVENT, NOT TO THE CONTROL THAT CAUSED IT.

    A placement that was silent when you clicked it and audible when the board took it for you
    would read as a bug in one of the two. So both paths play the same cue, and it is a cue of
    its own.

    AND LIFTING IS NO LONGER ONE OF THE THINGS THAT KEEP THE CHOOSING SOUND. This said that
    "lifting a fistful and naming the tile a route stepped over are you choosing", and the first
    half of that has gone: picking people up off a misted tile has its own cue now. Naming a
    skipped tile still has no sound of its own, because it moves nobody.

    AND THE PAGE ASKS FOR IT BY NAME, WHICH IS WHY THE LOAN COULD END WITHOUT TOUCHING IT. This
    guard used to assert that `place` was BORROWING set 1's click, because it had no clip of its
    own and the build said so on every run. Three were filed into sfx/general and the borrow went
    out of service with no edit to the page and none to the build -- which is the whole of what
    the indirection was for, and is worth leaving written down here rather than quietly updating.

    AND NOW THERE ARE THREE OF THEM. An acolyte lands eight or ten times in a sow and twice a
    second in an automatic one, so one clip at that rate becomes a tick. The page still asks for
    `place` and still never learns which clip answered.

    Falsify: play `select` when an acolyte lands; sound only one of the two paths; let `place`
    fall out of the cue set, which would make every placement silent; put the loan back while
    there are clips on disk.
    """
    clicks = _code(_function(tmpl, "sowClick"))
    assert clicks.count('sfx("place")') == 0, (
        "the cue is chosen by a branch rather than by what happened: %s" % clicks)
    assert 'sfx(landed(took) ? "place" : gathered(took) ? "lift" : "select")' in clicks, (
        "a step that puts somebody down does not sound different from a choice: %s" % clicks)
    # AND WHICH GESTURES THOSE ARE IS ASKED OF THE PAGE'S OWN FUNCTION. A return has two beats
    # and only the second one lands; reading the list off the source would pass just as well
    # with the two the wrong way round.
    if shutil.which("node") is not None:
        sounds = _node(_function(tmpl, "landed"),
                       '["origin", "route", "omit", "relocation", "relocated"].map(landed)')
        assert sounds == [False, True, False, False, True], (
            "the gestures that put an acolyte down are not the ones that sound like it: %s"
            % sounds)
    assert 'sfx(holding ? "place" : "lift")' in clicks, (
        "placing by hand does not make the same sound as placing automatically: %s" % clicks)
    assert "var holding = S.hand.length > 0;" in clicks and \
        clicks.index("var holding") < clicks.index("dropAt"), (
        "whether you were holding anybody is read after the move that empties your hand: %s"
        % clicks)

    # BOTH WAYS THE RUN CAN PLACE SOMEBODY: a tick, and the single resolve for a reader who has
    # asked for less motion. Counted rather than looked for, because either one alone answers a
    # membership test and leaves the other silent.
    assert _code(_function(tmpl, "sowRunOn")).count('sfx("place")') == 2, (
        "one of the two ways the run places an acolyte does it in silence: %s"
        % _code(_function(tmpl, "sowRunOn")))

    gen = _load("generate_action_board_v2")
    assert "place" in gen.CUE_SLOTS, (
        "this board no longer asks for a placement sound, so every acolyte lands in silence: %s"
        % (gen.CUE_SLOTS,))
    assets = _load("board_assets")
    assert "place" not in assets.CUE_SLOTS, (
        "v1 asks for a cue it has no way to play, so its page carries a clip it never sounds")
    sfx, notes = assets.bundled_sfx(gen.CUE_SLOTS)
    voices = sfx.get("place") or []
    assert len(voices) > 1, "the placement cue is not bundled into the page: %s" % notes
    for v in voices:
        assert v["src"].startswith("data:audio/ogg;base64,"), (
            "a placement voice is not an inlined clip: %s" % notes)

    # AND THE LOAN IS OVER, which is the state this guard used to hold the opposite of. A loan
    # that outlives the clips it was standing in for is the quiet failure here: the build would
    # go on playing set 1's click with three files on disk that nothing reads.
    assert not any("place" in n and "on loan" in n for n in notes), (
        "the placement cue is still borrowing a clip although it has its own: %s" % notes)
    assert any("place" in n and "voices" in n for n in notes), (
        "the build does not say how many clips answer the placement cue: %s" % notes)
    # AND IT IS NOT THE CLIP THE BOARD ALREADY PRESSES. Borrowing select's would make an
    # acolyte landing sound exactly like choosing something, which is what a cue of its own
    # is for -- the reason this is a file from another set rather than a slot in this one.
    said = {v["src"] for v in voices}
    assert said.isdisjoint({v["src"] for v in sfx["select"]}), (
        "a placement sounds exactly like a selection, so the cue carries nothing")
    assert len(said) == len(voices), "two of the placement voices are the same clip twice"

    # AND A LOAN THAT CANNOT BE HONOURED STILL STOPS THE BUILD. A borrowed clip that is not
    # there would leave the cue silent, and a silent cue and a missing one look identical from
    # the page -- every acolyte would land without a sound and nothing would say why.
    #
    # ASKED OF A CUE WITH NOTHING OF ITS OWN, which `place` no longer is. Pointing a loan at a
    # cue that has three clips on disk does not reach the borrow at all, so the version of this
    # that named `place` passed for the wrong reason the moment the clips landed and would have
    # gone on passing if the branch had been deleted.
    was = assets.CUE_BORROWS
    try:
        assets.CUE_BORROWS = {"no_such_cue": "no_such_clip.ogg"}
        with pytest.raises(SystemExit) as raised:
            assets.bundled_sfx(("no_such_cue",))
    finally:
        assets.CUE_BORROWS = was
    assert "no_such_clip.ogg" in str(raised.value), (
        "the build accepted a loan it could not honour: %s" % raised.value)

    # AND A CUE THAT HAS ITS OWN CLIPS NEVER REACHES THE LOAN, however the table is set.
    try:
        assets.CUE_BORROWS = {"place": "no_such_clip.ogg"}
        again, said = assets.bundled_sfx(("place",))
    finally:
        assets.CUE_BORROWS = was
    assert len(again["place"]) == len(voices) and not any("loan" in n for n in said), (
        "a cue with clips of its own is still consulting the loan table: %s" % said)


def test_a_cue_with_voices_plays_a_different_one_each_time(tmpl):
    """Three clips behind one cue, and never the same one twice running.

    A REPEAT IS THE ONE THING THE EAR CATCHES. An acolyte lands eight or ten times in a sow and
    twice a second in an automatic one, and three voices picked freely at random hand you the
    same clip twice in a row about a third of the time -- which sounds less like variety than
    one clip with a stutter in it. So the pick refuses its own predecessor.

    BY IDENTITY, NOT BY INDEX. The voices are decoded asynchronously and the array fills in
    whatever order the decoder finishes in, so index 1 is not the same clip from one call to the
    next while the page is still loading; what plays is also filtered for the holes. Comparing
    indices would both miss repeats and invent them.

    AND THE TWO GAINS MULTIPLY. The cue's gain is its place in the mix and the voice's trim is
    its place among its siblings; a voice added later must not change how loud the cue is
    against the rest of the board, and a cue re-priced must not undo the levelling of its own
    voices. Driven here with the page's own SFX_GAIN, so re-pricing `place` without re-reading
    this is caught.

    A LONE VOICE REPEATS HAPPILY, which is the other half: select has one clip and pressing
    twice must sound twice. A refusal written without that test would silence every second
    press of everything on the board.

    Falsify: pick freely; compare by index; drop the trim; drop the cue gain; refuse to repeat a
    cue that has only one voice.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    got = _node("\n".join([
        "var SFX_ON = true;",
        "var SFX_GAIN = %s;" % _decl(tmpl, "SFX_GAIN"),
        'var BUF = {place: [{buf: "a", trim: 0.8913}, {buf: "b", trim: 0.5188},'
        ' {buf: "c", trim: 1.0}], select: [{buf: "s", trim: 1.0}]};',
        "var SFX_LAST = {};",
        "var LASTG = null, played = [];",
        'var actx = {state: "running", resume: function(){}, destination: {},'
        ' createGain: function(){ LASTG = {gain: {value: 0}, connect: function(){}};'
        ' return LASTG; },'
        ' createBufferSource: function(){'
        ' var s = {buffer: null, connect: function(){},'
        ' start: function(){ played.push({v: s.buffer, g: LASTG.gain.value}); }};'
        ' return s; }};',
        _function(tmpl, "sfx"),
        """
        function sweep(){
          var i;
          for (i = 0; i < 400; i++) sfx("place");
          var repeats = 0, seen = {}, gains = {};
          for (i = 0; i < played.length; i++){
            seen[played[i].v] = (seen[played[i].v] || 0) + 1;
            gains[played[i].v] = Math.round(played[i].g * 100000) / 100000;
            if (i && played[i].v === played[i - 1].v) repeats++;
          }
          var was = played.length;
          for (i = 0; i < 5; i++) sfx("select");
          var lone = played.slice(was);
          return {n: was, repeats: repeats, seen: seen, gains: gains,
                  lone: lone.length, loneV: lone.map(function(p){ return p.v; }),
                  loneG: Math.round(lone[0].g * 100000) / 100000};
        }
        """]), "sweep()")

    assert got["n"] == 400, "the cue did not play every time it was asked: %s" % got["n"]
    assert got["repeats"] == 0, (
        "the same voice played twice running %d times out of 400" % got["repeats"])
    assert set(got["seen"]) == {"a", "b", "c"}, (
        "not every voice is reachable: %s" % got["seen"])
    # AND NONE OF THEM IS RARE. Refusing the predecessor alone would also be satisfied by two
    # voices alternating while the third is never chosen.
    for v, n in got["seen"].items():
        assert n > 60, "voice %s played %d times in 400, so the pick is not even: %s" % (
            v, n, got["seen"])

    gains = {"a": 0.8913, "b": 0.5188, "c": 1.0}
    cue = float(re.search(r"place:\s*([0-9.]+)", _decl(tmpl, "SFX_GAIN")).group(1))
    for v, trim in gains.items():
        want = round(cue * trim, 5)
        assert got["gains"][v] == want, (
            "voice %s plays at %s and the cue's %s times its own %s is %s"
            % (v, got["gains"][v], cue, trim, want))

    assert got["lone"] == 5 and got["loneV"] == ["s"] * 5, (
        "a cue with one voice went quiet when it was asked twice: %s" % got["loneV"])
    assert got["loneG"] == round(
        float(re.search(r"select:\s*([0-9.]+)", _decl(tmpl, "SFX_GAIN")).group(1)), 5), (
        "a lone voice is not played at its cue's own gain: %s" % got["loneG"])


def test_picking_acolytes_up_has_its_own_cue_and_only_that_gesture_does(tmpl):
    """The sow has three sounds and they mean lift, land, and choose.

    LIFTING USED TO BE `select`. Pressing a misted tile empties it into your hand, and it made
    exactly the noise that choosing a duty action makes -- so the one gesture that takes people
    off the board sounded like a decision about a card. It has a cue of its own now and `select`
    keeps only the gestures that really are decisions.

    BOTH WAYS OF LIFTING, which is the same rule the landing cue lives under: a gesture must not
    sound different depending on whether you clicked it or a recorded walk took it for you. The
    by-hand branch lifts when you are not holding anybody; the recorded branch lifts on `origin`.

    AND `omit` IS THE OTHER ONE, which it was not while the tree was keyed on the route the sow
    kept: the answer named a tile the sow had stepped over and moved nobody, so it was a decision
    and sounded like one. Keyed on the candidate it takes an acolyte off the board -- the player is
    asked to pick one up -- so it makes the lifting noise.

    AND NOTHING ELSE. A relocation lifts somebody too -- the first beat of a Dormitory return
    calls the same liftFrom -- and it deliberately keeps the choosing sound: it moves one named
    acolyte as the answer to a question the board asked, which is a choice being made, not a
    fistful being picked up. Driven over all five gestures rather than read off the source,
    because a list in a comment can be right while the code is not.

    Falsify: give the lift cue to a relocation; take it away from omit; leave either way of
    lifting on `select`; let `lift` fall out of the cue set; price it at nothing.
    """
    clicks = _code(_function(tmpl, "sowClick"))
    assert 'sfx(holding ? "place" : "lift")' in clicks, (
        "lifting by hand does not have its own sound: %s" % clicks)
    assert 'gathered(took) ? "lift"' in clicks, (
        "a recorded walk's lift does not have its own sound: %s" % clicks)

    if shutil.which("node") is not None:
        got = _node(_function(tmpl, "gathered"),
                    '["origin", "route", "omit", "relocation", "relocated"].map(gathered)')
        assert got == [True, False, True, False, False], (
            "the gestures that take acolytes off the board are not the ones that sound like "
            "it: %s" % got)

    # AND THE BUILD ASKS FOR THE CLIP, AND THE PAGE PRICES IT. A cue played but unpriced is
    # silent, and a cue priced but unasked-for is weight in the page that never sounds.
    gen = _load("generate_action_board_v2")
    assert "lift" in gen.CUE_SLOTS, (
        "the board no longer asks for a lift sound, so picking people up is silent: %s"
        % (gen.CUE_SLOTS,))
    assets = _load("board_assets")
    assert "lift" not in assets.CUE_SLOTS, (
        "v1 asks for a cue it has no way to play, so its page carries a clip it never sounds")
    sfx, notes = assets.bundled_sfx(gen.CUE_SLOTS)
    voices = sfx.get("lift") or []
    assert len(voices) == 1, (
        "the lift cue is not bundled into the page as one clip: %s" % notes)
    assert voices[0]["src"].startswith("data:audio/ogg;base64,"), notes
    assert not any("lift" in n and "on loan" in n for n in notes), (
        "the lift cue is borrowing a clip although it has its own: %s" % notes)

    # AND IT IS NOT ANY OF THE SOUNDS IT SITS BESIDE. Taking over from `select` and then being
    # select's own clip would be the whole change undone and nothing to show for it.
    for other in ("select", "place"):
        assert voices[0]["src"] not in {v["src"] for v in sfx[other]}, (
            "lifting plays the same clip as %s, so the cue carries nothing" % other)


def test_the_recording_covers_one_reach_and_says_which():
    """ONE REACH, NOT EVERY STEP A ROUTE BUILDING COULD BUY.

    legal_actions returns whole turns, and a whole turn may sow with Kogge or Cloisters, which
    reach further. Projecting the next position without separating those unioned them: from
    Construct in kogge_and_cloisters_2p the plain sow reaches `south`, cloisters also reaches
    `south_west` and kogge+cloisters reaches `city`, and the page lit all three as equally
    free -- two tiles beyond where the acolytes can actually walk.

    AND NOTHING IS HIRED, WHICH THIS TEST SAID FOR A WHILE. The playtest scenarios OWN their
    route buildings: `sow_route_building_source` reads `own_active` and `hired_building_id` is
    None on every legal turn of all four. So the filter is on what a sow USES, not on what a
    turn hires -- the old wording described a cause that was never there, while the behaviour
    it guarded was right.

    Which building a sow uses is not a question about a tile and no page here can ask it. So one
    recording covers one reach and SAYS WHICH, and what it leaves out is COUNTED IN THE FILE
    rather than dropped: an omission nothing states reads, later, as something the engine never
    offered.
    """
    rec = json.loads((ROOT / "ui" / "board_v2" / "sow" / "recordings"
                  / "duty_sow_offers.json").read_text(encoding="utf-8"))
    assert "route_building" in rec, "the recording no longer says which reach it covers"
    assert rec["route_building"] is None, (
        "the recording at the plain sow's own path covers %r instead" % rec["route_building"])
    assert rec.get("turns_recorded", 0) > 0
    assert "turns_left_out" in rec, "the recording does not say how much it left out"
    # AND THE CAUSE, which is what actually keeps it one reach at a time.
    # OUTSIDE ui_debug: it imports the engine, and the seam test forbids that in there.
    # AND THIS GUARD MOVED WITH IT. It lived in the engine lane's suite, which meant a
    # one-line change to the recorder ran 2,739 engine tests to prove nothing about it --
    # and, the one time it mattered, a change to the recorder broke this and the lane that
    # would have said so was not the lane anyone runs by hand.
    rec_src = (ROOT / "ui" / "board_v2" / "sow"
           / "capture_sow_offers.py").read_text(encoding="utf-8")
    assert "a.sow_route_building_id == route_building" in rec_src, (
        "the recorder no longer records one reach at a time")
    assert "a.hired_building_id is None" in rec_src, (
        "the recorder would record a turn that hires something, which is a decision about a "
        "building and no page here can ask it")


def _slug_for(rec, pos, geo):
    """The board's own name for a recorded position, the way the page maps it: BY RING POSITION.

    The recording names faces -- north_east and the rest -- and the board's duties are laid out
    by their own clock angle, so the duty standing on a face here need not be the duty the
    scenario put there. That is the mapping the page uses and the one a guard has to use too.
    """
    name = rec["positions"][pos]
    if name == "city":
        return "city"
    for duty in geo.as_dict()["duties"]:
        if duty["face"] == name:
            return duty["slug"]
    raise AssertionError("no tile on this board stands on %r" % name)


# =================================================================================================
# THE QUESTION BEFORE THE SOW. Dormitory returns one Acolyte from a Duty action to the City at the
# start of a turn, which the engine offers as a COMMITTED STEP rather than as a field on the sow:
# turn_steps() offers it, apply_turn_step() hands back a different board, and the sow that follows
# is that board's. So a recording of one is two stages, and the board asks the first in Beginning of Turn.
# =================================================================================================


def test_a_return_is_one_answer_the_board_draws_as_two_beats(tmpl, gen, geo):
    """RUN, NOT READ. The lift, the landing, and what each of them is allowed to be.

    ONE ANSWER, because that is what the engine has: a committed step that moves one acolyte in
    a single commit, recorded as ONE node. The page draws it as two beats -- lift, then put down
    -- because every other figure on this board moves through the hand, and a return that
    teleported somebody would be the only motion here with no middle.

    SO THE WALK ADVANCES ON THE ANSWER AND NOT ON THE LANDING. Which tile you chose is what the
    recording branches on; where they came down was the step's to decide, and the two are
    different positions on every path a Dormitory has.

    Falsify: advance the walk on the lift, which would light a sow's origins with somebody still
    in hand; advance on the landing's position, which is the City on every path and branches
    nowhere; lift the fistful; let a click anywhere but the named destination put them down.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    returns = [r for r in gen.sow_offers() if r.get("start_turn_building")]
    assert returns, "nothing recorded asks a start-of-turn question, so this guard holds nothing"

    for rec in returns:
        prelude = "\n".join([
            "var SOWS = [%s];" % json.dumps(rec),
            "var SOW = SOWS[0];",
            "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
            "var GEO = %s;" % json.dumps({"duties": geo.as_dict()["duties"],
                                          "players": geo.as_dict()["players"],
                                          "livePhase": geo.as_dict()["livePhase"],
                                          "sowPhase": geo.as_dict()["sowPhase"]}),
            'var S = {seat: null, hand: [], occupancy: {}, offers: {}, duty: null, slot: null,'
            ' phase: "action"};',
            'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
            "function sowDraw(){}",
            "function sowStopRun(){}",
            "var document = {getElementById: function(){ return null; }};",
            _function(tmpl, "setWalk"),
            _function(tmpl, "sowSlug"),
            _function(tmpl, "sowPos"),
            _function(tmpl, "sowNode"),
            _function(tmpl, "offersFrom"),
            _function(tmpl, "liftFrom"),
            _function(tmpl, "dropAt"),
            _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
            _function(tmpl, "startRecordedSow"),
            _function(tmpl, "relocStep"),
            _function(tmpl, "refusable"),
            _function(tmpl, "forcedStep"),
            _function(tmpl, "sowStep"),
            """
            function headcount(){
              var n = S.hand.length;
              for (var k in S.occupancy) n += S.occupancy[k].length;
              return n;
            }
            function at(slug){ return (S.occupancy[slug] || []).length; }
            function answerEach(){
              var root = SOW.nodes[SOW.root];
              return root.lit.map(function(pos){
                startRecordedSow();
                var move = root.moves[String(pos)], from = sowSlug(move.from),
                    to = sowSlug(move.to);
                // A SECOND OF THIS SEAT'S PEOPLE ON THE TILE, WHICH THE RECORDING NEED NOT
                // HAVE. Every tile dormitory_2p may answer holds exactly one acolyte, so
                // lifting the fistful and lifting one are the same gesture there -- a page
                // that took everybody would pass this against that recording and empty a tile
                // the engine moved one person off. Put somebody beside them and the two
                // gestures come apart.
                (S.occupancy[from] || (S.occupancy[from] = [])).push(S.seat);
                var start = headcount(), stood = at(from);
                var lift = sowStep(sowSlug(pos));
                var afterLift = {took: lift, hand: S.hand.length, at: WALK.at,
                                 lit: Object.keys(S.offers), left: at(from),
                                 phase: S.phase, count: headcount()};
                // A CLICK ANYWHERE ELSE WHILE THEY ARE IN THE AIR MUST DO NOTHING.
                var elsewhere = SOW.positions
                      .map(function(_, i){ return i; })
                      .filter(function(i){ return i !== move.to && sowSlug(i); })[0];
                var stray = sowStep(sowSlug(elsewhere));
                var land = sowStep(to);
                return {answered: pos, from: move.from, to: move.to, stood: stood,
                        start: start, afterLift: afterLift, stray: stray, took: land,
                        hand: S.hand.length, at: WALK.at, rel: WALK.rel, phase: S.phase,
                        arrived: at(to), count: headcount(),
                        want: root.next[String(pos)],
                        asks: WALK.at === null ? null : SOW.nodes[WALK.at].decision};
              });
            }
            """,
        ])
        got = _node(prelude, "answerEach()")
        assert got, "the recording offers no return to answer"
        for r in got:
            where = "%s answered at %s" % (gen.sow_label(rec), r["answered"])
            lift = r["afterLift"]
            assert lift["took"] == "relocation", (
                "%s: the lift reports %r rather than the question it answered" % (where, lift["took"]))
            assert lift["hand"] == 1, (
                "%s lifts %d acolytes, and a return brings one home" % (where, lift["hand"]))
            assert lift["left"] == r["stood"] - 1, (
                "%s takes the wrong number off the tile: %d standing, %d left"
                % (where, r["stood"], lift["left"]))
            assert lift["at"] == rec["root"], (
                "%s advances the walk on the lift, so a sow's origins are lit with somebody "
                "still in hand: %r" % (where, lift["at"]))
            assert lift["lit"] == [_slug_for(rec, r["to"], geo)], (
                "%s lights %s while somebody is in the air rather than the one place the step "
                "names" % (where, lift["lit"]))
            assert lift["phase"] == geo.as_dict()["sowPhase"], (
                "%s leaves Beginning of Turn before the acolyte has landed: %r" % (where, lift["phase"]))
            assert r["stray"] is None, (
                "%s lets a click somewhere other than the destination put them down" % where)
            assert r["took"] == "relocated", (
                "%s: the landing reports %r, so it would not sound like a placement"
                % (where, r["took"]))
            assert r["hand"] == 0 and r["rel"] is None, (
                "%s ends with %d in hand and %r still in the air" % (where, r["hand"], r["rel"]))
            assert r["count"] == r["start"], (
                "%s started with %d acolytes and ended with %d" % (where, r["start"], r["count"]))
            assert r["at"] == r["want"], (
                "%s walks to %r rather than to the branch the recording names for it (%r)"
                % (where, r["at"], r["want"]))
            assert r["asks"] == "origin", (
                "%s lands in a node asking %r rather than at the start of a sow"
                % (where, r["asks"]))
            # AND THE BOARD WAITS. Bringing somebody home is not the same act as being done
            # with the beginning of your turn -- you may answer the return and then look at the
            # board before setting off -- so the phase is crossed by the confirm and not by the
            # landing. It was the landing, and then there was no press to restart.
            assert r["phase"] == geo.as_dict()["sowPhase"], (
                "%s moves the board on by itself, so nothing is left for the confirm to do: %r"
                % (where, r["phase"]))


def test_every_recording_opens_at_the_beginning_of_a_turn(tmpl, gen, geo):
    """A TURN STARTS WHERE A TURN STARTS, WHATEVER THE RECORDING ASKS FIRST.

    This used to open wherever the root was: at the beginning for a Dormitory recording, whose
    first node is a return, and in Sowing for every other one. That was right while the phases
    were somewhere the board drifted through -- the heading followed the question. Each phase is
    left by a press now, so where a recording opens is where the player starts pressing, and two
    recordings opening in two different places would make the same four presses mean different
    things.

    A SOW ROOT UNDER "BEGINNING OF TURN" IS NOT A MISMATCH. An origin node lights nothing -- the
    mist already marks where the acolytes stand -- so the board is not showing sow tiles under
    the wrong heading. It is waiting to be told to begin.

    AND THE PHASE IS NAMED BY geometry, like the other three.

    Falsify: open a walk in Sowing again; decide the opening phase from the root; type "ready"
    into the page.
    """
    start = _code(_function(tmpl, "startRecordedSow"))
    assert "S.phase = GEO.sowPhase;" in start, (
        "a recording no longer opens at the beginning of a turn: %s" % start)
    # AND WITH NEITHER FACT, WHICH IS WHAT "THE BEGINNING OF A TURN" NOW MEANS. The beginning
    # used to be a phase of its own and a recording was pushed into it; it is the state of a
    # turn nobody has picked up from and nothing has been chosen in, and a recording that
    # opened carrying either would start part-way through itself -- with Dormitory's window
    # already shut before the first press.
    for fact in ("S.lifted = false;", "S.resolved = false;"):
        assert fact in start, (
            "a recording opens without `%s`, so the turn it opens is already part-spent: %s"
            % (fact, start))
    assert geo.as_dict().get("sowPhase") == "sow", (
        "geometry no longer names the phase a turn begins in, so the page has to type it")
    # AND IT IS A PHASE THE BOARD HAS, with a line already written for it. A key nothing else
    # knows would open the walk into a blank heading.
    assert geo.as_dict()["sowPhase"] in [ph["key"] for ph in geo.as_dict()["phases"]], (
        "a recording opens in a phase this board does not have")
    assert geo.as_dict()["phases"][0]["key"] == geo.as_dict()["sowPhase"], (
        "the phase a turn opens in is not the first one the board lists")

    # AND WHICH RECORDINGS ASK A RETURN IS STILL THE RECORDING'S OWN BUSINESS -- it is what the
    # first node says, and nothing about the opening phase decides it either way now.
    for rec in gen.sow_offers():
        asks = rec["nodes"][rec["root"]]["decision"]
        assert (asks == "relocation") == bool(rec.get("start_turn_building")), (
            "%s names %r as its start-of-turn building and opens by asking %r"
            % (gen.sow_label(rec), rec.get("start_turn_building"), asks))


def test_declining_a_return_takes_the_engines_own_branch(tmpl, gen):
    """DECLINING IS NOT ABANDONING, AND THE DIFFERENCE IS THE WHOLE POINT.

    You may leave your people where they are and sow as though you had no Dormitory -- which is
    not a rule written in the page: it is that legal_actions on the state with NOTHING committed
    still offers whole turns. That is why the recording carries a `skip`, and why a step the
    engine made mandatory would arrive without one and this would refuse.

    SO THE WALK CONTINUES INTO THE BOARD WHERE NOBODY MOVED, rather than the recording being put
    down and the page falling back to the by-hand sow -- which would look identical for one click
    and then light tiles nothing recorded.

    AND NOT WITH SOMEBODY IN THE AIR. Half an answer is not a state the recording has.

    Falsify: decline into null; decline from a node that is not a return, or one with no skip;
    decline mid-flight; let the chip reach the walk by another path.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    decline = _code(_function(tmpl, "declineReturn"))
    assert "WALK.rel !== null" in decline, "a return can be declined mid-flight: %s" % decline
    # WHETHER THERE IS A WAY OUT IS ASKED, NOT SPELLED OUT HERE. The two ends of a turn record it
    # under different names, because the answers have different shapes: `skip` names the branch
    # to continue into and `decline` names none, since what ends is the turn. One predicate, so a
    # third shape is one place to change.
    assert "refusable(n)" in decline, (
        "declining no longer asks whether the engine left a way out: %s" % decline)
    refusable = _code(_function(tmpl, "refusable"))
    for want in ("skip", "decline"):
        assert want in refusable, (
            "a recording with no refusal can still be declined at one end of the turn, so the "
            "walk would leave its own branches: %s" % refusable)
    assert "sowStopRun()" in decline, "declining leaves a run in flight: %s" % decline

    # AND THE CONFIRM IS THE ONLY WAY IN. Declining used to be the phase chip, which made one
    # control half a way of moving around the board and half an answer to a question. It is the
    # confirm now, at both ends of a turn -- so there is one implementation and exactly two
    # callers, and the chips went back to being navigation.
    page = _code(tmpl)
    assert page.count("declineReturn(") == 3, (
        "declining has %d mentions and it should have three: the function and the two presses "
        "that can refuse" % page.count("declineReturn("))
    assert "if (!declineReturn())" in _code(_function(tmpl, "advancePhase")), (
        "the press in Sowing no longer refuses the return it did not take")
    assert "declineReturn()" in _code(_function(tmpl, "endTurn")), (
        "ending a turn no longer refuses the move it did not make")
    assert "declineReturn" not in _code(_function(tmpl, "drawPhases")), (
        "a phase chip still declines, so the chips are gestures again")
    # AND REFUSING LEAVES YOU WHERE THE QUESTION WAS ASKED, now that both moments live inside
    # the phases that hold them. A start-of-turn return refused leaves a whole sow still to
    # walk; an end-of-turn move refused ends the turn, which opens the next one. Both are
    # Sowing, by two different routes -- and reading the phase AFTER the question, which is
    # what this did while each moment had a room of its own, would have skipped the sow.
    assert "GEO.sowPhase" in decline, (
        "refusing no longer leaves the board in Sowing: %s" % decline)
    assert "phaseAfter" not in decline, (
        "refusing still reads the phase after the question, which under two phases sends a "
        "refused return straight past the sow: %s" % decline)

    returns = [r for r in gen.sow_offers() if r.get("start_turn_building")]
    assert returns, "nothing recorded asks a start-of-turn question"
    for rec in returns:
        root = rec["nodes"][rec["root"]]
        assert "skip" in root, (
            "%s records a return nobody may decline, which the engine does not offer here"
            % gen.sow_label(rec))
        got = _node("\n".join([
            "var SOW = %s;" % json.dumps(rec),
            # THE REAL PHASE TABLE, because declining now reads the order off it. A hand-written
            # one here would let this pass while the board's own row disagreed.
            "var GEO = %s;" % json.dumps(_load("geometry").as_dict()),
            "var S = {phase: \"sow\", offers: {}};",
            'var WALK = {at: SOW.root, rel: null, leaf: null, shown: null, why: ""};',
            "function sowStopRun(){}",
            "function sowSlug(){ return null; }",
            _function(tmpl, "offersFrom"),
            _function(tmpl, "sowNode"),
            _function(tmpl, "refusable"),
            _function(tmpl, "askedIn"),
            _function(tmpl, "declineReturn"),
            """
            function tries(){
              var out = {};
              out.inAir = (WALK.rel = SOW.nodes[SOW.root].lit[0], declineReturn());
              WALK.rel = null;
              out.taken = declineReturn();
              out.landedOn = WALK.at;
              out.asks = SOW.nodes[WALK.at].decision;
              out.again = declineReturn();
              WALK.at = null;
              out.notRunning = declineReturn();
              return out;
            }
            """]), "tries()")
        where = gen.sow_label(rec)
        assert got["inAir"] is False, "%s declines with somebody in the air" % where
        assert got["taken"] is True, "%s cannot be declined at all" % where
        assert got["landedOn"] == root["skip"], (
            "%s declines into %r rather than the branch it recorded (%r)"
            % (where, got["landedOn"], root["skip"]))
        assert got["asks"] == "origin", (
            "%s declines into a node asking %r rather than into a sow" % (where, got["asks"]))
        assert got["again"] is False and got["notRunning"] is False, (
            "%s can be declined twice, or with no walk running" % where)


def test_a_return_brings_one_home_and_a_sow_lifts_the_fistful(tmpl):
    """TWO QUESTIONS ANSWERED BY ONE FUNCTION, AND NEITHER OF THEM IS A RULE IT KNOWS.

    A sow lifts everybody this seat has on the tile it starts from -- that is what a fistful is
    -- and a return brings ONE person home. Both are the caller's business: liftFrom moves people
    from a list to a list, and which question is being answered was decided before it was called.

    Falsify: lift one for a sow, which would break every route in every recording; lift the
    fistful for a return, which would empty a tile the engine moved one acolyte off.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    got = _node("\n".join([
        'var S = {seat: "me", hand: [], occupancy: {}};',
        _function(tmpl, "liftFrom"),
        """
        function both(){
          var out = {};
          S.occupancy = {tile: ["me", "them", "me", "me"]};
          S.hand = [];
          out.fistful = {took: liftFrom("tile"), hand: S.hand.length,
                         left: S.occupancy.tile.slice()};
          S.occupancy = {tile: ["me", "them", "me", "me"]};
          S.hand = [];
          out.one = {took: liftFrom("tile", true), hand: S.hand.length,
                     left: S.occupancy.tile.slice()};
          S.occupancy = {tile: ["them"]};
          S.hand = [];
          out.nobodyOfMine = liftFrom("tile", true);
          return out;
        }
        """]), "both()")
    assert got["fistful"]["hand"] == 3 and got["fistful"]["left"] == ["them"], (
        "a sow no longer lifts the whole fistful: %s" % got["fistful"])
    assert got["one"]["hand"] == 1, (
        "a return lifts %d acolytes rather than one: %s" % (got["one"]["hand"], got["one"]))
    assert got["one"]["left"].count("me") == 2 and "them" in got["one"]["left"], (
        "a return takes the wrong people off the tile: %s" % got["one"])
    assert got["nobodyOfMine"] is False, (
        "a return reports success from a tile this seat is not standing on")


def test_the_city_takes_the_click_that_lands_a_return(tmpl):
    """THE ONE LIT TILE ON THE BOARD HAS TO BE PRESSABLE.

    The City's click was gated on the sowing phase, which was right while the only thing it did
    was take a step on a route. A return is answered a phase earlier and lands in the City -- so
    with the automatic sow turned off, the acolyte was in the air, the City was pulsing, and
    clicking it did nothing. Reported from the board, not reasoned out.

    THE SAME RULE THE DUTY TILES USE, and it is no longer "a running walk owns the board": it is
    "the walk is asking something HERE". The two came apart the day every recording began opening
    at the beginning of a turn, and the City, the duty tiles and the cursor all have to read the
    one predicate or the board invites a click it will refuse.

    Falsify: gate the City, the duty tiles or the pointer on the phase alone, or on a walk merely
    running.
    """
    page = _code(tmpl)
    city = page[page.index('cell.id = "dcell-" + CITY_SLOT;'):]
    city = city[:city.index("sowClick(CITY_SLOT);")]
    # AND IT ASKS THE SAME QUESTION THE DUTY TILES DO. "A running walk owns the board" was the
    # rule here, and it stopped being true the day every recording began opening at the
    # beginning of a turn: a Library walk sits at the sow's first question while the board is
    # somewhere that question is not asked. One predicate, so the City and the tiles cannot
    # disagree about whose click it is.
    assert "!sowAsksHere()" in city, (
        "the City decides whose click it is some other way than the duty tiles do: %s" % city)
    duty = _code(_function(tmpl, "pickDuty"))
    assert "sowAsksHere()" in duty, (
        "a duty tile decides whose click it is some other way than the City does: %s" % duty)
    # AND THE PREDICATE IS THE ONE THING THAT DECIDES IT, for both. Written out in either place
    # it would be two rules, and the day they disagreed one of them would be silently wrong --
    # which is how clicking an Acolyte at the beginning of a turn came to lift a fistful into a
    # hand that phase does not draw.
    asks = _code(_function(tmpl, "sowAsksHere"))
    assert "askedIn(sowNode()) === S.phase" in asks and "GEO.sowPhase" in asks, (
        "whose click it is no longer asks where the walk's question belongs: %s" % asks)
    # AND THE POINTER AGREES WITH BOTH OF THEM. This class is the only thing that tells you the
    # City is pressable. On its own rule it says "press me" at the beginning of a turn, where a
    # loaded Library walk is sitting at a sow question that is not asked there and the press is
    # refused -- a cursor that lies is how you find out by clicking.
    sowing = [ln for ln in _code(_function(tmpl, "drawPhases")).splitlines()
              if '"sowing"' in ln]
    assert sowing and all("sowAsksHere()" in ln for ln in sowing), (
        "the pointer decides whose click it is some other way than the click does: %s" % sowing)


def test_what_a_return_moves_is_measured_from_the_engines_two_boards(gen):
    """NOT A RULE ABOUT THE BUILDING, WHICH IS WHAT MAKES THE NEXT ONE FREE.

    Dormitory brings somebody home from a duty; Inquisition sends somebody out to one; Library
    sends them out or to the Abbey. The recorder reads which way the acolyte went off the seat's
    own row before and after apply_turn_step -- one leaving, one arriving -- so recording the
    next relocation building needs its name and no new projection.

    AND THE PAGE DRAWS WHAT THAT SAID. `from` is where the lift comes from and `to` is where the
    hand puts down; neither is worked out from the tile you clicked.

    Falsify: let the recorder assume a return goes to the City; record a move with no `from`;
    let a step that moved two acolytes through unmeasured.
    """
    src = (ROOT / "ui" / "board_v2" / "sow" / "capture_sow_offers.py").read_text(encoding="utf-8")
    assert "def _moved(" in src, "the recorder no longer measures what a step moved"
    measured = src[src.index("def _moved("):]
    measured = measured[:measured.index("\ndef ")]
    assert "now == was - 1" in measured and "now == was + 1" in measured, (
        "the move is not read off the two boards: %s" % measured)
    assert "sum(before) != sum(after)" in measured, (
        "a step that made or lost an acolyte would be recorded as a move: %s" % measured)
    assert "city" not in measured.lower(), (
        "the recorder knows where a return goes, which is the building's rule and not its own: "
        "%s" % measured)

    for rec in gen.sow_offers():
        root = rec["nodes"][rec["root"]]
        if root["decision"] != "relocation":
            continue
        seat = rec["acolytes"][rec["seat"]]
        for pos in root["lit"]:
            move = root["moves"][str(pos)]
            assert move["from"] != move["to"], (
                "%s records a return that moves somebody nowhere" % gen.sow_label(rec))
            assert seat[move["from"]] > 0, (
                "%s lifts from %s, where this seat has nobody standing on the board the "
                "recording was taken against" % (gen.sow_label(rec), move["from"]))


def test_the_recorder_names_every_decision_it_writes(gen):
    """A RECORDING MAY NOT SAY SOMETHING NOTHING HAS A NAME FOR.

    The recorder's vocabulary is its own and not the engine's field list: `omit` is
    `sow_route_omitted_location` and `relocation` is a step's `selected_position`, neither of
    which is spelled that way anywhere in the engine. That list sat here unused for a while,
    which is how `omit` came to be written into recordings without ever appearing in a list of
    what a recording may say.

    Falsify: write a decision that is not in the list; drop the check; let a recording carry a
    decision the page has no branch for.
    """
    src = (ROOT / "ui" / "board_v2" / "sow" / "capture_sow_offers.py").read_text(encoding="utf-8")
    found = re.search(r"^DECISIONS = \(([^)]*)\)", src, re.M)
    assert found, "the recorder no longer names the decisions it may write"
    named = set(re.findall(r'"([a-z_]+)"', found.group(1)))
    assert "set(DECISIONS)" in src, (
        "the list is declared and never used, which is how the last one went stale")

    said = {n["decision"] for rec in gen.sow_offers() for n in rec["nodes"].values()}
    assert said <= named, (
        "the recordings say %s, which the recorder does not name" % sorted(said - named))
    # AND THE PAGE HAS A BRANCH FOR EACH, which is the other end of the same claim: a decision
    # nobody draws is a walk that stops at a node with nothing lit.
    drawn = {"origin", "route", "omit", "selected_duty", "relocation"}
    assert said <= drawn, (
        "the recordings ask %s, which the page has no branch for" % sorted(said - drawn))

# ---------------------------------------------------------------------------------------------
# THE MERCHANT LEAVING, WHICH IS THE ONE THING ON THIS BOARD THAT TAKES TIME.


def _wagon_prelude(tmpl) -> str:
    """The departure's arithmetic, and nothing that needs a page."""
    return "\n".join([
        "var MERCHANT_STEPS = %s;" % _decl(tmpl, "MERCHANT_STEPS"),
        "var MERCHANT_LEAN_DEG = %s;" % _decl(tmpl, "MERCHANT_LEAN_DEG"),
        _function(tmpl, "wagonBump"),
        _function(tmpl, "wagonAccel"),
        _function(tmpl, "wagonProfile"),
        # the speed the page never stores, derived here from the distance it does
        "function speeds(P){ var v = [], i; for (i = 1; i < P.d.length; i++)"
        " v.push(P.d[i] - P.d[i - 1]); return v; }",
    ])


def test_the_departure_covers_exactly_the_road_it_is_given(tmpl):
    """The last step lands ON the travel, not near it.

    THE WAGON HAS TO BE GONE, and how far gone is not a matter of taste: departMerchant measures
    the distance to the edge the Merchant is leaving by and hands it to the profile. A curve that
    integrated to "about" that distance would leave a sliver of wagon on the tile on some
    arrangements and not on others, which is the sort of thing that is only ever noticed on a
    board nobody is testing.
    """
    out = _node(_wagon_prelude(tmpl),
                "[40, 106.2, 215.67, 1000].map(function(T){"
                " var P = wagonProfile(T); return [T, P.d[P.d.length - 1]]; })")
    for asked, got in out:
        assert abs(got - asked) < 1e-9, "asked for %r of road and the profile covered %r" % (asked, got)


def test_the_team_takes_the_strain_before_the_wagon_takes_the_road(tmpl):
    """It rocks BACK before it goes forward, and only at the very start.

    THAT IS THE TRACES COMING TAUT. A loaded wagon does not leave from rest smoothly and it does
    not leave instantly either; the horses lean into the collar and the wagon settles back a
    fraction before anything moves forward. It is under a pixel on a shipped board and it is the
    difference between a wagon and a box on ice.
    """
    P = _node(_wagon_prelude(tmpl), "(function(){ var P = wagonProfile(200);"
                                    " return {d: P.d, n: P.d.length}; })()")
    d = P["d"]
    low = min(range(len(d)), key=lambda i: d[i])
    assert d[low] < 0, "the wagon never settles back: its least distance is %r" % d[low]
    assert low < len(d) * 0.1, ("it settles back %d%% of the way through the departure, which is "
                                "a stumble and not the traces tightening" % (100 * low / len(d)))


def test_the_load_very_nearly_stalls_once_it_has_broken_away(tmpl):
    """The speed goes DOWN again after the first surge, and then recovers.

    THIS IS THE BEAT THAT CARRIES THE WEIGHT. Without it the curve is an ease-in, and an ease-in
    reads as a thing being slid rather than a thing being pulled. The guard is deliberately about
    the SPEED rather than about the shape of the acceleration that produced it: what a player sees
    is the wagon hesitating, and any curve that delivers that hesitation passes.
    """
    v = _node(_wagon_prelude(tmpl), "speeds(wagonProfile(200))")
    top = max(v)
    # HOW DEEP THE DIP IS, not merely that there is one. The speed climbs overall, so the stall
    # is a dip in a rising line: asking only whether some step is smaller than the one before it
    # is answered by floating point, and was -- a first version of this guard passed happily with
    # the stall taken out of the curve, on steps that differed in their last bits. As shipped the
    # speed falls to 0.80 of what it had reached; with the stall removed the deepest it falls to
    # is 1.00. 0.95 sits in that gap with room on both sides.
    rolling = [i for i in range(1, len(v)) if v[i - 1] > 0.2 * top]
    assert rolling, "the wagon never gets up to a fifth of its own top speed"
    depth, i0 = min((min(v[i:]) / v[i - 1], i) for i in rolling)
    assert depth <= 0.95, ("once rolling, the speed never falls below %.2f of what it had "
                           "reached, so there is no stall in this curve" % depth)
    assert i0 < len(v) * 0.5, ("it does not slow until %d%% of the way out, which is a wagon "
                               "arriving rather than one struggling to start" % (100 * i0 / len(v)))
    assert max(v[i0:]) > v[i0 - 1], (
        "it stalls and never recovers, which is a wagon stopping rather than a wagon starting")


def test_the_bed_leans_by_how_hard_it_is_pulled_and_not_by_how_fast_it_is_going(tmpl):
    """The deepest lean comes while the wagon is still barely moving.

    IT IS THE WHOLE DIFFERENCE BETWEEN WEIGHT AND SPEED. A bed tipped by VELOCITY leans furthest
    at the end, when the wagon is flat out -- which is what a wagon coasting looks like, not what
    a wagon being started looks like. Tipped by ACCELERATION it leans furthest at the moment the
    load breaks away and comes back up as the pull evens out. So: at the deepest lean the wagon
    must still be slow.
    """
    out = _node(_wagon_prelude(tmpl),
                "(function(){ var P = wagonProfile(200), v = speeds(P), i, hard = 0, soft = 0;"
                " for (i = 0; i < P.a.length; i++){ if (P.a[i] > P.a[hard]) hard = i;"
                " if (P.a[i] < P.a[soft]) soft = i; }"
                " return {hard: hard, soft: soft, vAtHard: v[Math.min(hard, v.length - 1)],"
                " vMax: Math.max.apply(null, v), n: P.a.length}; })()")
    assert out["vAtHard"] < 0.25 * out["vMax"], (
        "at its hardest pull the wagon is already at %.0f%% of its top speed, so the lean is "
        "following the speed" % (100 * out["vAtHard"] / out["vMax"]))
    assert out["soft"] > out["hard"], (
        "the bed never comes back the other way after the break-away, so the stall is not drawn")


def test_the_wheels_turn_by_the_distance_travelled_and_by_nothing_else(tmpl):
    """The one expression that sets the wheels is distance over radius, run rather than read.

    A WHEEL THAT KNOWS THE TIME CAN SLIP. The departure's duration, its easing and its frame rate
    are all free to change -- and the moment the wheel angle is computed from any of them instead
    of from how far the wagon has actually come, the wheels turn at a rate that has nothing to do
    with the ground and the whole thing reads as a sticker sliding across a tile. So this takes
    the template's own line, evaluates it against distances and radii it has never seen, and
    requires the one answer that cannot slip.
    """
    body = _function(tmpl, "departMerchant")
    m = re.search(r"var deg = (.*?);", body)
    assert m, "departMerchant no longer has a `var deg = ...` to check"
    got = _node("function deg(P, i, radius){ return %s; }" % m.group(1),
                "[[10, 4], [106.2, 15.97], [1000, 31.5], [0, 8]].map(function(c){"
                " return deg({d: [c[0]]}, 0, c[1]); })")
    want = [d / r * 180 / math.pi for d, r in ((10, 4), (106.2, 15.97), (1000, 31.5), (0, 8))]
    for a, b in zip(got, want):
        assert abs(a - b) < 1e-9, "the wheels turn by %r where the distance says %r" % (a, b)


def test_the_merchant_always_leaves_to_the_right(tmpl):
    """One departure, not eight: no heading, no mirror, and always enough road to be gone.

    HE IS ONE RECURRING CHARACTER DOING ONE RECURRING THING. An earlier version read the step
    round the ring and sent him the way it pointed, mirroring the drawing for the leftward half.
    It was defensible and it was wrong to watch -- the same event looked different depending on
    which tile he happened to be standing on. So there is no direction in here at all, and this
    guard is as much about the absence as about the distance: a heading that creeps back in is a
    heading nobody asked for.
    """
    assert "function merchantHeading" not in tmpl, (
        "the departure has grown a heading again, so he no longer always leaves the same way")
    body = _code(_function(tmpl, "departMerchant"))
    assert "scaleX" not in body, "the wagon is mirrored again, so he drives off to the left"
    m = re.search(r"var travel = (.*?);", body)
    assert m, "departMerchant no longer has a `var travel = ...` to check"
    # FAR ENOUGH ON EVERY ARRANGEMENT THE SLIDERS REACH, not just on the shipped one: his LEFT
    # edge has to pass the tile's right edge, or a sliver of wagon is left standing on the tile.
    # THE TWO WIDTHS ARE DELIBERATELY DIFFERENT HERE, and that is the whole point of this
    # half of the guard. The wagon is placed and moved in the board's own LAYOUT pixels --
    # `style.left`, which is what departMerchant reads -- and the board is drawn scaled, so the
    # same cell measures 267 wide in layout and 215.67 on screen. An earlier version of this
    # test handed the stub one number for both and passed happily while the code subtracted a
    # screen width from a layout offset: 79 pixels of road where 130 were needed, and about
    # forty pixels of wagon vanishing where they stood. A stub that cannot tell the two apart
    # cannot catch that, so this one tells them apart.
    cases = [(267.0, 215.67, 140.59), (200.0, 160.0, 20.0), (380.0, 300.0, 310.0),
             (150.0, 120.0, 0.0)]
    got = _node("function travelFor(cell, L){ return %s; }" % m.group(1),
                "%s.map(function(c){ return travelFor({clientWidth: c[0],"
                " getBoundingClientRect: function(){ return {width: c[1]}; }},"
                " {left: c[2], w: 96.5}); })" % json.dumps([list(c) for c in cases]))
    for (layout, screen, left), travel in zip(cases, got):
        # EVERY CASE HAS THE SCREEN WIDTH SMALLER THAN THE LAYOUT ONE, as the real board does,
        # so this single assertion separates the two: measured in layout pixels it clears the
        # tile, and measured in screen pixels it falls short of this line every time.
        assert travel >= layout - left, (
            "on a tile %r wide in layout (%r on screen) with the wagon at %r he travels only "
            "%r, which leaves him standing on it" % (layout, screen, left, travel))


def test_the_wagon_settles_when_it_stops_instead_of_simply_being_there(tmpl):
    """The bed pitches forward, rocks back once, and finishes at exactly level.

    IT IS THE DEPARTURE RUN BACKWARDS. Leaving, the bed leans away from the pull; arriving, the
    load carries it over the axles the other way, so what is left when the wagon is halted is a
    bed tipped FORWARD with nowhere to go but back. A settle that began at nought and worked up
    to a tip would be a wagon starting to move again.

    AND IT HAS TO LAND ON NOUGHT. What the rock hands back to is the resting marker, which is
    the bed at zero degrees; a settle finishing a tenth of a degree out would snap that tenth
    away in a single frame, at the one moment the player is looking straight at it.

    ONCE, NOT A WOBBLE. Three crossings of the level line is over, back, and done.
    """
    pre = "\n".join([
        "var MERCHANT_TIP_DEG = %s;" % _decl(tmpl, "MERCHANT_TIP_DEG"),
        "var MERCHANT_SETTLE_SWINGS = %s;" % _decl(tmpl, "MERCHANT_SETTLE_SWINGS"),
        "var MERCHANT_SETTLE_DAMP = %s;" % _decl(tmpl, "MERCHANT_SETTLE_DAMP"),
        _function(tmpl, "wagonTip"),
    ])
    s = _node(pre, "Array.from({length: 241}, function(_, i){ return wagonTip(i / 240); })")
    assert s[0] > 0.5, "the bed does not start tipped forward: it opens at %r" % s[0]
    assert abs(s[-1]) < 0.02, (
        "the settle ends at %r degrees rather than level, so the last of it is snapped away "
        "in one frame" % s[-1])
    crossings = sum(1 for i in range(1, len(s)) if (s[i] < 0) != (s[i - 1] < 0))
    assert 1 <= crossings <= 4, (
        "the bed crosses level %d times, which is a spring rather than a wagon settling"
        % crossings)
    assert min(s) < 0, "it never comes back past level at all, so it does not rock"
    # and every swing is smaller than the one before it -- that is what damped means
    assert abs(min(s)) < s[0], (
        "it swings back further (%r) than it was tipped (%r), which no stopped load does"
        % (min(s), s[0]))


def test_the_last_of_the_roll_is_over_before_the_rocking_is(tmpl):
    """He creeps forward into the stop and is still well before the bed stops moving.

    A WAGON STILL CREEPING WHILE ITS BED SWINGS IS A WAGON ON ICE. The rock is what the STOP
    produces, so the rolling has to be finished while the rocking is still going on -- and the
    roll must never run backwards, because a wheel that reverses at the end of a journey is a
    wheel that has been animated rather than driven.
    """
    pre = _function(tmpl, "wagonSettleRoll")
    r = _node(pre, "Array.from({length: 101}, function(_, i){ return wagonSettleRoll(i / 100); })")
    assert abs(r[0]) < 1e-9, "the roll does not start from nothing: %r" % r[0]
    assert abs(r[-1] - 1) < 1e-9, "the roll never completes: it ends at %r" % r[-1]
    for i in range(1, len(r)):
        assert r[i] >= r[i - 1] - 1e-12, "the roll goes backwards at %d%%" % i
    done = next(i for i in range(len(r)) if r[i] > 0.999)
    assert done < 50, (
        "he is still rolling %d%% of the way through the settle, so the bed rocks while the "
        "wagon is still moving" % done)


def test_the_arrival_changes_nothing_and_hands_back_what_it_found(tmpl):
    """The rock is decoration over a board that is already correct.

    THE MOVE HAS ALREADY HAPPENED BY THEN. arriveMerchant runs after moveMerchant, on a board
    drawGrid has already drawn right, so it must not touch the state at all: if the layers are
    missing, or a rebuild sweeps its pieces away mid-rock, what is left behind has to be the
    resting wagon and nothing else. That is why the resting one is HIDDEN rather than removed --
    the cheapest way to hand back to a thing is to have kept it.
    """
    body = _code(_function(tmpl, "arriveMerchant"))
    assert "S.merchant =" not in body and "moveMerchant" not in body, (
        "the arrival moves the Merchant, which is a second place the state changes")
    assert "drawGrid" not in body, "the arrival rebuilds the board it was handed"
    assert "rest.remove()" not in body, (
        "the arrival removes the resting wagon instead of hiding it, so there is nothing to "
        "hand back to if a rebuild interrupts the rock")
    assert 'rest.style.visibility = "hidden"' in body and 'rest.style.visibility = ""' in body, (
        "the resting wagon is not hidden and shown again around the rock")
    assert "isConnected" in body, (
        "the rock does not notice being swept away by a rebuild, so it goes on posing elements "
        "that are no longer on the board")


def test_the_board_is_empty_for_a_beat_between_leaving_and_arriving(tmpl):
    """The move waits out MERCHANT_GAP_MS, and is dropped if he moved meanwhile.

    THIRTY-TWO MILLISECONDS IS NOT ROOM FOR TWO SOUNDS. Measured on the built page: the wagon's
    last visible pixel leaves at 98.4% of a run that is still accelerating, so leaving and
    arriving were two names for one moment and two cues fired across it would have been one
    noise. The pause is the sound's, not the picture's -- nothing is drawn during it.

    AND THE TIMER IS NOT ALLOWED TO BE RIGHT ABOUT A STALE WORLD. A reset during the pause puts
    the Merchant back where the build opened him; a timer that fired regardless would walk him
    one tile on from there, which is a press nobody made. So the move is conditional on his
    still standing where this departure left from -- the same lesson the orphan check learned,
    at the other end of the run.
    """
    gap = _decl(tmpl, "MERCHANT_GAP_MS")
    assert float(gap) > 0, "the gap is %s, so the two cues land on top of each other" % gap
    body = _code(_function(tmpl, "departMerchant"))
    assert "MERCHANT_GAP_MS" in body, "the departure no longer waits for anything"
    # the move must be BEHIND the wait, not beside it
    held = body[body.index("setTimeout"):]
    assert "moveMerchant()" in held, "the move does not happen inside the pause"
    assert "S.merchant !== from" in held, (
        "the delayed move is not checked against where he actually is, so a reset during the "
        "pause would move him from wherever the reset put him")
    assert held.index("S.merchant !== from") < held.index("moveMerchant()"), (
        "the check comes after the move, which is not a check")
    for cue in ("wagon_leaves", "wagon_arrives"):
        assert 'sfx("%s")' % cue in body, "nothing sounds the %s cue" % cue


def test_a_rebuild_moves_the_films_rather_than_making_them_again(tmpl):
    """buildFilms hands back the elements it already made, so a rebuild decodes nothing.

    SEVENTEEN UNDECODED VIDEOS AT ONCE IS A BLINK, and drawGrid rebuilds the nine on every slider
    event, every seat change and every move of the Merchant. A freshly made video carrying a
    95 KB data URI starts at readyState 0 and takes a few hundred milliseconds to reach 4 --
    measured on the board as 4, then 0 straight after a bare drawGrid(), then 4 again about
    400 ms later -- and for that moment every marked tile has a video with nothing to paint.
    Re-parenting what already exists costs nothing and decodes nothing.

    RUN AGAINST A STUB RATHER THAN READ. What matters is the IDENTITY of the elements across two
    builds, which no amount of reading the source establishes: the second call must hand back the
    very same objects, and must not have made any more.
    """
    prelude = "\n".join([
        "var made = 0;",
        "function el(tag, cls, css, parent){ made++;"
        " var e = {tag: tag, className: cls, dataset: {}, style: {}, kids: [],"
        " setAttribute: function(){}, appendChild: function(k){ this.kids.push(k); }};"
        " parent.appendChild(e); return e; }",
        "var FILMS = {byPhase: {action: 'data:a', sow: 'data:b'}};",
        "function filmPhases(slug){ return slug === 'city' ? ['sow'] : ['action', 'sow']; }",
        _function(tmpl, "buildFilms"),
        "var FILM_ELS = {};",
        "function cell(){ return {kids: [], appendChild: function(k){ this.kids.push(k); }}; }",
    ])
    out = _node(prelude,
                "(function(){ var a = cell(), b = cell();"
                " buildFilms(a, 'north'); var first = made;"
                " buildFilms(b, 'north'); "
                " return {first: first, total: made, moved: a.kids.length === b.kids.length"
                " && a.kids.every(function(e, i){ return e === b.kids[i]; }),"
                " ids: a.kids.map(function(e){ return e.id; })}; })()")
    assert out["first"] == 2, "the first build made %r films for a duty, not two" % out["first"]
    assert out["total"] == out["first"], (
        "a second build made %d more films instead of moving the ones that exist"
        % (out["total"] - out["first"]))
    assert out["moved"], "the second build did not put the same elements in the new cell"
    assert out["ids"] == ["smoke-action-north", "smoke-sow-north"], (
        "the films are no longer keyed by the id they already carry: %r" % out["ids"])


def test_a_press_still_ends_in_the_one_function_that_moves_the_merchant(tmpl):
    """The button runs the departure, and every way out of the departure is a move.

    THE STATE STILL CHANGES IN ONE PLACE. moveMerchant has always been where the Merchant moves
    and every guard about moving him is written against it; the departure runs IN FRONT of that
    rather than instead of it. The danger of an animation is that it becomes a second place where
    the state is set -- so this requires that the press reaches departMerchant, and that
    departMerchant's only way of finishing is to call the old function.
    """
    code = _code(tmpl)
    assert 'merch.addEventListener("click", departMerchant)' in code, (
        "the merchant button no longer runs the departure")
    body = _code(_function(tmpl, "departMerchant"))
    assert body.count("moveMerchant()") == 2, (
        "departMerchant reaches moveMerchant %d times; it should be exactly two -- the early "
        "return when there is nothing to animate, and the end of the run"
        % body.count("moveMerchant()"))
    assert "S.merchant =" not in body, "the departure sets the state itself instead of moving him"


def test_the_merchant_can_be_taken_apart_and_put_back_together(gen):
    """The shipped layers, composed at the shipped pivots, ARE the shipped marker.

    A CONSTANT BESIDE A DRAWING IS TWO PLACES FOR ONE FACT. MERCHANT_PIVOTS says where the axles
    are and the drawing is where they actually are, and nothing stops those two drifting apart
    except this. The build already refuses to animate a wagon that does not compose -- it sends
    empty layers and a note -- so what this guard is really for is noticing that it HAS refused,
    which on a board is otherwise indistinguishable from a wagon that simply never moves.
    """
    layers, notes = gen.bundled_merchant_layers()
    assert layers, ("the merchant's layers were refused, so the wagon will not move: %s"
                    % "; ".join(notes))
    for key in ("body", "wheel", "bodyH", "wheelW", "wheelH", "rearL", "frontL", "wheelT",
                "radius"):
        assert key in layers, "the layers reach the page without %s" % key
    assert layers["body"].startswith("data:image/png;base64,")
    assert layers["wheel"].startswith("data:image/png;base64,")
    # every measurement is a FRACTION of the box, so none of them may be a pixel count
    for key in ("bodyH", "wheelW", "wheelH", "rearL", "frontL", "wheelT", "radius"):
        assert 0 < layers[key] <= 1, "%s is %r, which is not a fraction of anything" % (
            key, layers[key])
    # the two wheels sit apart, and neither hangs off the drawing
    assert layers["frontL"] > layers["rearL"], "the front wheel is not in front of the rear one"
    assert layers["frontL"] + layers["wheelW"] <= 1.0, "the front wheel hangs off the marker"


def test_a_wheel_that_is_not_its_own_disc_is_refused(gen, tmp_path, monkeypatch):
    """A wheel whose file is wider than the pivots say turns about a point that is not its axle.

    THE TRIM IS LOAD-BEARING. The board rotates the wheel about the CENTRE OF ITS BOX, which is
    its axle only while the file is the disc and nothing else. A wheel re-exported with a margin
    down one side still looks like a wheel, still composes close enough to pass by eye, and
    wobbles. So the build measures it against the radius it was given and refuses the pair
    rather than shipping a wobble.
    """
    from PIL import Image
    fake = tmp_path / "markers"
    (fake / "masters").mkdir(parents=True)
    src = gen.MERCHANT_DIR
    import shutil
    for f in src.glob("merchant_*_v*"):
        if f.is_file():
            shutil.copyfile(f, fake / f.name)
    wheel = sorted(fake.glob("merchant_wagon_wheel_v*"))[-1]
    with Image.open(wheel) as im:
        wide = Image.new("RGBA", (im.width + 6, im.height), (0, 0, 0, 0))
        wide.alpha_composite(im.convert("RGBA"), (6, 0))
    wide.save(wheel, "WEBP", lossless=True, quality=100, method=6, exact=True)
    monkeypatch.setattr(gen, "MERCHANT_DIR", fake)
    layers, notes = gen.bundled_merchant_layers()
    assert not layers, "a wheel 6 pixels wider than its own disc was accepted"
    assert any("axle" in n for n in notes), "the refusal does not say why: %r" % notes



def test_every_cue_the_page_sounds_is_a_cue_the_build_bundles(tmpl, gen):
    """Every `sfx("x")` in the page names a slot the build actually fills.

    A CUE THAT RESOLVES TO NOTHING IS SILENCE WITH NOTHING SAYING WHY. The asset side of this
    is already guarded -- every slot in CUE_SLOTS must have a clip or a recorded loan -- but
    that guard walks the SLOTS, so a call in the page for a cue nobody ever declared is
    invisible to it: sfx() looks the name up, finds no buffer, and returns. This walks the
    other way, from the calls to the slots, and closes that side.

    It was written because the author of the wagon cues did exactly that: wired two sfx()
    calls for cues that were not in CUE_SLOTS, on the reasoning that they would simply be quiet
    until the clips arrived. They would have been -- permanently and silently.
    """
    cues = sorted(set(re.findall(r'\bsfx\("([a-z_]+)"\)', _code(tmpl))))
    assert cues, "the page sounds no cues at all, which cannot be right"
    unknown = [c for c in cues if c not in gen.CUE_SLOTS]
    assert not unknown, (
        "the page sounds %s and the build bundles %s, so %s resolve%s to nothing"
        % (cues, sorted(gen.CUE_SLOTS), unknown, "" if len(unknown) > 1 else "s"))


@needs_node
def test_pressing_the_card_already_chosen_changes_nothing(tmpl):
    """A SELECTION CAN ONLY BE REPLACED, WHICH IS A DECISION AND NOT AN OVERSIGHT.

    The brief promised "pressing the same one clears it" and the code never did it. Clearing was
    dropped rather than built, because it had nowhere to go: `selectedBuilding()` falls back to
    the newest live building whenever BUILDING_SEL is null, so the frame always shows something
    and a cleared selection could only have meant "showing a different building". Pressing any
    other card is the whole of undo.

    THE NO-OP HAS TO BE A REAL NO-OP, not merely a selection that lands on the same value. The
    early return is what keeps a press off the repaint path: without it, pressing the lit card
    would call markBuildingSel and drawFrame, and every card in effect would be handed a fresh
    element to animate -- which is the cost drawBuildings was restructured to avoid.

    Falsify: drop the early return; set BUILDING_SEL to null when the pressed card is already
    selected; repaint anyway.
    """
    out = _node("\n".join([
        "var BUILDING_SEL = 'guild';",
        "var painted = 0, framed = 0;",
        "function markBuildingSel(){ painted++; }",
        "function drawFrame(){ framed++; }",
        _function(tmpl, "pickBuilding"),
    ]), "(function(){"
        " pickBuilding('guild');"
        " var same = {sel: BUILDING_SEL, painted: painted, framed: framed};"
        " pickBuilding('kogge');"
        " var other = {sel: BUILDING_SEL, painted: painted, framed: framed};"
        " return {same: same, other: other};"
        "})()")

    assert out["same"]["sel"] == "guild", (
        "pressing the chosen card changed the selection to %r; clearing was dropped by decision"
        % out["same"]["sel"])
    assert (out["same"]["painted"], out["same"]["framed"]) == (0, 0), (
        "pressing the chosen card repainted the stack and redrew the frame, so every lit card "
        "was handed a new element to animate for no change")
    assert out["other"]["sel"] == "kogge", "pressing another card did not replace the selection"
    assert (out["other"]["painted"], out["other"]["framed"]) == (1, 1), (
        "a real change did not repaint exactly once: %s" % (out["other"],))


@needs_node
def test_the_terms_line_never_offers_what_the_engine_refuses(tmpl):
    """A PRICE IS AN OFFER, AND AN UNUSABLE BUILDING IS NOT OFFERING ANYTHING.

    The line used to branch on donated, arrival, ownership and a hire resource, and never once
    on `usable` or `reason`. So a building already hired this turn still read "Hire: 1 silver to
    Player 2", and one already used still read "Yours - free to use". Swept across the scenario
    corpus that was 42 rows telling a player to take an action the engine would refuse.

    THE THREE NAMED REASONS SAY WHAT IS TRUE INSTEAD. The fourth refusal this can carry,
    INSUFFICIENT_RESOURCE, keeps its price on purpose -- the price is still the truth and the
    player's purse is what fails -- and loses its gold instead, which is tested below it.

    Falsify: drop any of the three branches; put them after the hire branch, where the hire wins;
    answer `usable` instead of the reason, which would silence the unaffordable price too.
    """
    answers = _node("\n".join([
        'var BUILDINGS = {round: 8};',
        'var TITHE = {wild: "cornucopia"};',
        "var BUILDING_REASON_USED = %s;" % _decl(tmpl, "BUILDING_REASON_USED"),
        "var BUILDING_REASON_IN_EFFECT = %s;" % _decl(tmpl, "BUILDING_REASON_IN_EFFECT"),
        "var BUILDING_REASON_NO_MERCHANT_RESOURCE = %s;"
        % _decl(tmpl, "BUILDING_REASON_NO_MERCHANT_RESOURCE"),
        'function buildingPayee(b){ return "to the bank"; }',
        _function(tmpl, "buildingTerms"),
        "function row(o){ return {donated: !!o.donated, liveRound: o.liveRound || 4,"
        "   reason: o.reason === undefined ? null : o.reason,"
        "   sourceType: o.sourceType || 'unavailable', usable: !!o.usable,"
        "   hireResource: o.hireResource === undefined ? null : o.hireResource,"
        "   hireCost: o.hireCost === undefined ? 1 : o.hireCost}; }",
    ]), "({"
        " usedHire: buildingTerms(row({reason: 'already_used', sourceType: 'live_market_hire',"
        "                              hireResource: 'silver'})),"
        " usedOwn: buildingTerms(row({reason: 'already_used', sourceType: 'own_active'})),"
        " permitter: buildingTerms(row({reason: 'effect_applies_for_rest_of_turn',"
        "                               hireResource: 'wheat'})),"
        " noMerchant: buildingTerms(row({reason: 'merchant_resource_none'})),"
        " poor: buildingTerms(row({reason: 'insufficient_resource', hireResource: 'wheat'})),"
        " freeOwn: buildingTerms(row({sourceType: 'own_active', usable: true})),"
        " offered: buildingTerms(row({sourceType: 'live_market_hire', usable: true,"
        "                             hireResource: 'wheat'}))"
        "})")

    assert "Hire" not in answers["usedHire"], (
        "a building already hired this turn still offers a hire: %r" % answers["usedHire"])
    assert "free to use" not in answers["usedOwn"], (
        "a building already used still calls itself free to use: %r" % answers["usedOwn"])
    assert "Hire" not in answers["permitter"], (
        "a permitter in effect still offers a hire: %r" % answers["permitter"])
    # SAYING NOTHING IS ITS OWN BUG, which is why this asks for the sentence rather than for
    # the absence of a price. With no branch, this row carries no hire resource and falls
    # through to the empty string -- so a live building the player cannot hire would show a
    # blank where its terms belong, and the frame would look like it had forgotten the card.
    assert "Hire" not in answers["noMerchant"], (
        "a hire with no merchant resource still offers a price: %r" % answers["noMerchant"])
    assert "Merchant" in answers["noMerchant"], (
        "a live building that cannot be hired because the Merchant names no resource says %r, "
        "which leaves the terms line blank" % answers["noMerchant"])

    # AND THE TWO THAT ARE REAL OFFERS STILL READ AS OFFERS, so the fix cannot have been
    # "say nothing whenever anything is set".
    assert answers["freeOwn"].startswith("Yours")
    assert answers["offered"].startswith("Hire:")
    # THE UNAFFORDABLE ONE KEEPS ITS PRICE. Its refusal is carried by colour, not by silence.
    assert answers["poor"].startswith("Hire:"), (
        "an unaffordable hire stopped naming its price, so the player cannot see what they are "
        "short of: %r" % answers["poor"])


@needs_node
def test_only_a_line_the_player_may_act_on_is_gold(tmpl):
    """GOLD MEANS "YOU MAY CHOOSE THIS" EVERYWHERE ON THIS BOARD, which is the argument that kept
    it off the phase marker and off a card that has not arrived. A terms line the engine will
    refuse must not wear it.

    Falsify: paint every arrived line gold; key the colour on the arrival round alone, which is
    what it used to do; key it on `reason` being null, which misses the unaffordable hire.
    """
    paint = _code(_function(tmpl, "drawFrame"))
    assert "b.usable" in paint, (
        "the frame paints its terms line without consulting `usable`, so a refusal can still "
        "arrive in the colour that means you may take it")
    match = re.search(r"color:\s*\(([^)]*)\)\s*\n?\s*\?\s*\"var\(--line\)\"", paint)
    assert match, "the gold branch of the terms colour is no longer a condition this can read"
    condition = match.group(1)
    assert "usable" in condition and "liveRound" in condition, (
        "the gold condition is %r, which does not weigh both whether it has arrived and whether "
        "the engine would allow it" % condition)


@needs_node
def test_a_hire_is_one_press_in_the_frame_and_is_drawn_only_where_it_may_be_taken(tmpl):
    """SELECT THE CARD, PRESS THE BUTTON ON IT. That is the whole transaction.

    IT USED TO ASK TWICE AND THE SECOND PRESS WAS PAYING FOR THE FIRST ONE'S AMBIGUITY. The hire
    mark stood in the control row with twelve cards beside it, so pressing it could only mean
    "the selected one" -- and the confirm was where you checked the board had the same card in
    mind as you did. The press is in the frame now, on the card it hires, under the two lines
    saying what that card does and what it costs. The thing you click IS the thing you are
    reading, so there is nothing left for a second press to confirm. Redo turn is the way back.

    AND IT IS DRAWN ONLY WHERE A HIRE MAY BE TAKEN, which is the second thing the move buys. The
    mark in the row was always there and did nothing at all on a card that could not be hired --
    no line, no sound, no reason -- and that silence was recorded as deliberate and temporary. A
    press that is simply absent says the same thing better, and says it before you reach for it.

    WHAT CANNOT BE ISOLATED, SAID RATHER THAN HIDDEN. `donated` and `usable` are not independent
    in engine data -- donated sets `usable` false -- so no realistic row tells the two checks
    apart, and removing the donated check alone survives this test. It is kept because the two
    mean different things to a reader.

    Falsify: draw the press on a card that cannot be hired; make it ask twice again; let it take
    a hire the engine would refuse; leave the card lit after redo turn.
    """
    out = _node("\n".join([
        'var GEO = {players: [{id: "p1"}, {id: "p2"}],'
        '           sowPhase: "sow", livePhase: "action",'
        '           buildings: {padX: 10, hire: 50}};',
        'var S = {seat: "p1", phase: "sow", hand: [], lifted: false, resolved: false,'
        '         slot: null, tithe: null};',
        'var TITHE_SLOT = "tithe";',
        'var BUILDINGS = {round: 8, startOfTurn: ["dormitory"], endOfTurn: ["library"],'
        '                 routes: [], rows: ['
        '  {id: "guild", name: "Guild", liveRound: 4, owner: 1, hiredBy: null,'
        '   donated: false, usable: true},'
        '  {id: "dormitory", name: "Dormitory", liveRound: 4, owner: null, hiredBy: null,'
        '   donated: false, usable: true},'
        '  {id: "library", name: "Library", liveRound: 4, owner: null, hiredBy: null,'
        '   donated: false, usable: true},'
        '  {id: "kogge", name: "Kogge", liveRound: 4, owner: 0, hiredBy: null,'
        '   donated: false, usable: true},'
        '  {id: "well", name: "Well", liveRound: 9, owner: null, hiredBy: null,'
        '   donated: false, usable: true},'
        '  {id: "mint", name: "Mint", liveRound: 4, owner: null, hiredBy: null,'
        '   donated: true, usable: false},'
        # ARRIVED, NOT DONATED, AND STILL REFUSED -- what INSUFFICIENT_RESOURCE looks like in a
        # row. Without it the donated sample carries both refusals and either check alone
        # appears to do the work of both.
        '  {id: "bank", name: "Bank", liveRound: 4, owner: null, hiredBy: null,'
        '   donated: false, usable: false}]};',
        "var HIRED = %s;" % _decl(tmpl, "HIRED"),
        "var BUILDING_DONATED_IN_EFFECT = %s;" % _decl(tmpl, "BUILDING_DONATED_IN_EFFECT"),
        _function(tmpl, "seatIndexOf"),
        _function(tmpl, "committable"),
        _function(tmpl, "windowPassed"),
        _function(tmpl, "inEffectFor"),
        "function markBuildingSel(){}",
        "function paintBuildingsInEffect(){}",
        "function drawFrame(){}",
        "function setStatus(){}",
        _function(tmpl, "buildingById"),
        _function(tmpl, "hireableNow"),
        _function(tmpl, "takeHireOf"),
        _function(tmpl, "clearHires"),
    ]), "(function(){"
        " var out = {}, ids = ['guild', 'dormitory', 'library', 'kogge', 'well', 'mint', 'bank'];"
        " function pressed(){ var o = {};"
        "   ids.forEach(function(id){ o[id] = hireableNow(buildingById(id)); }); return o; }"
        " out.opening = pressed();"
        " S.lifted = true; out.sowing = pressed();"
        " S.phase = 'action'; out.acting = pressed();"
        " S.slot = 'actionA'; out.chosen = pressed();"
        " S.phase = 'sow'; S.lifted = false; S.slot = null;"
        " S.hand = ['p1']; out.holding = pressed(); S.hand = [];"
        # and the press itself: one call, and redo turn puts it back
        " out.litBefore = inEffectFor(buildingById('guild'), 'p1');"
        " out.took = takeHireOf('guild');"
        " out.litAfter = inEffectFor(buildingById('guild'), 'p1');"
        " clearHires();"
        " out.litAfterRedo = inEffectFor(buildingById('guild'), 'p1');"
        " return out;"
        "})()")

    # ---- AND THE DRAWING ASKS THAT PREDICATE RATHER THAN A COPY OF IT. Everything below is
    # about hireableNow; if the press did not consult it, every answer here could be right and
    # the button could still be sitting on a card the engine would refuse.
    drawn = _code(_function(tmpl, "drawHirePress"))
    assert "if (!hireableNow(b)) return;" in drawn, (
        "the press is drawn without asking whether the card may be hired, so it appears on "
        "cards that would refuse it:\n%s" % drawn)
    assert "takeHireOf(" in drawn, (
        "the press is drawn but wired to nothing, so it is a button that does not hire")

    # ---- WHERE THE PRESS IS DRAWN AT ALL, which is the same question as whether a hire may be
    # taken: one predicate, so the button and the transaction cannot disagree.
    opening = out["opening"]
    assert opening["guild"] is True, "an opponent's live building offers no press"
    assert opening["dormitory"] is True, "a live unowned building offers no press in its window"
    assert opening["kogge"] is False, "a building the viewer owns offers a press"
    assert opening["well"] is False, "a building that has not arrived offers a press"
    assert opening["mint"] is False, "a donated building offers a press"
    assert opening["bank"] is False, (
        "a building the engine marks unusable offers a press, so the frame would ask for "
        "something the engine will not grant")
    assert opening["library"] is False, (
        "Library offers a press before its own moment, which is a purchase that buys nothing")

    # ---- AND THE WINDOWS CLOSE IT, each at its own moment.
    assert out["sowing"]["dormitory"] is False, (
        "Dormitory still offers a press once the acolytes are up, so the frame asks for a hire "
        "the engine would refuse")
    assert out["sowing"]["guild"] is True, "a building with no window lost its press in the sow"
    assert out["chosen"]["library"] is True, (
        "Library offers no press at the one moment it is for")
    assert out["chosen"]["guild"] is False, (
        "a building with no end-of-turn ability still offers a press once an action is chosen")

    # ---- AND A HAND IN THE AIR CLOSES ALL OF THEM. A hand is lifted and put down inside one
    # sow, and the sow is not a moment you may step out of to take a building into service.
    assert all(v is False for v in out["holding"].values()), (
        "a press is drawn with acolytes in hand: %s" % out["holding"])

    # ---- AND THE PRESS TAKES THE HIRE ON ITS OWN, with redo turn as the way back.
    assert out["litBefore"] is False
    assert out["took"] is True and out["litAfter"] is True, (
        "the press did not take the hire, so the frame asks and nothing answers")
    assert out["litAfterRedo"] is False, (
        "redo turn left the card lit, so the board remembers a decision just taken back")


@needs_node
def test_a_building_whose_moment_has_gone_goes_grey(tmpl):
    """THE NAME'S COLOUR GAINS A SECOND CAUSE, AND SECTION 4 SAW IT COMING.

    The colour was liveness: ink for live, grey for not yet arrived, red for donated. A building
    whose window has passed is not available either, so it takes the same grey -- which makes the
    grey mean NOT AVAILABLE TO YOU at either end of a turn rather than only "not yet".

    THAT IS ONLY SAFE BECAUSE THE COUNTDOWN WAS RE-GATED ON THE ROUND. An earlier draft gated the
    arrival line on the colour; section 4 changed it on the grounds that the colour would acquire
    other causes. This is one, arriving as predicted, and the gating is what keeps a card whose
    moment has gone from advertising a round that has already passed.

    RED OUTRANKS GREY, because a donated building is gone for good and a passed window is not.

    Falsify: grey a donated card; grey in the ready phase; grey Library at the end of a turn;
    grey a start-of-turn building before the acolytes are up; leave everything ink after the
    resolution.
    """
    out = _node("\n".join([
        'var GEO = {sowPhase: "sow", livePhase: "action"};',
        'var S = {phase: "sow", lifted: false, slot: null, tithe: null};',
        'var TITHE_SLOT = "tithe";',
        'var BUILDINGS = {round: 8, startOfTurn: ["dormitory", "inquisition"],'
        '                 endOfTurn: ["library"], routes: ["cloisters", "kogge"]};',
        "var BUILDING_LIVE = %s;" % _decl(tmpl, "BUILDING_LIVE"),
        "var BUILDING_WAITING = %s;" % _decl(tmpl, "BUILDING_WAITING"),
        "var BUILDING_DONATED = %s;" % _decl(tmpl, "BUILDING_DONATED"),
        _function(tmpl, "committable"),
        _function(tmpl, "windowPassed"),
        _function(tmpl, "buildingInk"),
        "function b(id, o){ o = o || {}; return {id: id, liveRound: o.live || 4,"
        "   donated: !!o.donated}; }",
        # THE FOUR MOMENTS OF A TURN, SET AS THE FACTS THEY ARE. They were four phases and the
        # board stepped through them with a press each; they are two phases and two flags now,
        # and the same four states fall out of the combinations that can actually occur.
        "function at(state){"
        "  S.phase = state.phase; S.lifted = !!state.lifted;"
        "  S.slot = state.slot || null; S.tithe = state.tithe || null;"
        "  return {dormitory: buildingInk(b('dormitory')),"
        "          guild: buildingInk(b('guild')),"
        "          library: buildingInk(b('library')),"
        "          cloisters: buildingInk(b('cloisters')),"
        "          donated: buildingInk(b('dormitory', {donated: true})),"
        "          donatedRoute: buildingInk(b('cloisters', {donated: true})),"
        "          waiting: buildingInk(b('guild', {live: 9}))}; }",
    ]), "({opening: at({phase: 'sow', lifted: false}),"
        "  sowing:  at({phase: 'sow', lifted: true}),"
        "  acting:  at({phase: 'action', lifted: true}),"
        "  chosen:  at({phase: 'action', lifted: true, slot: 'actionA'})})")

    ink, grey, red = out["opening"]["guild"], out["opening"]["waiting"], out["opening"]["donated"]
    assert ink != grey and grey != red and ink != red, "the three inks are not three colours"

    # BEFORE THE ACOLYTES ARE UP, a start-of-turn building is live and so is everything with no
    # window -- and Library is NOT, because its moment is still ahead of it. The grey says NOT
    # AVAILABLE TO YOU, which covers both ends.
    assert out["opening"]["dormitory"] == ink, "a start-of-turn building is grey before its moment"
    assert out["opening"]["guild"] == ink
    assert out["opening"]["cloisters"] == ink, "a route building is grey before the sow"
    assert out["opening"]["library"] == grey, (
        "Library reads as available before anything has been chosen, which is the board "
        "offering an ability the engine would refuse")

    # ONCE THEY ARE, the start-of-turn pair has gone and the rest has not. THE FIRST LIFT IS WHAT
    # DOES IT, not a press: there is no press left there to do it with.
    for when in ("sowing", "acting"):
        assert out[when]["dormitory"] == grey, (
            "%s leaves a start-of-turn building ink after the acolytes are up" % when)
        assert out[when]["guild"] == ink, "%s greys a building with no window" % when

    # AND THE SOW IS ITS OWN MOMENT, WHICH NO CARD PRINTS. Kogge and Cloisters shape where
    # acolytes may go while they are being put down, so they are live for the sow and finished
    # the moment it is -- which is the moment the board begins choosing an action, because the
    # last acolyte landing is what crosses it.
    assert out["sowing"]["cloisters"] == ink, (
        "a route building is grey during the sow, which is the one moment it is for")
    assert out["acting"]["cloisters"] == grey, (
        "a route building is still ink after the sow, so the board offers a route decision "
        "over a board where every acolyte has already landed")

    # AND ONCE A DUTY ACTION IS CHOSEN THE TURN IS OVER BUT FOR THE CONFIRM, which leaves Library
    # alone on the board. This is the moment "End of Turn" used to be a whole phase for.
    assert out["chosen"]["library"] == ink, (
        "Library is grey at its own moment, which is the one thing left to do")
    for card in ("guild", "dormitory", "cloisters"):
        assert out["chosen"][card] == grey, (
            "%s is still ink once an action is chosen, so the board offers a move in a turn "
            "that is already decided" % card)

    # RED OUTRANKS GREY AT EVERY MOMENT, for all three windows.
    for when in ("opening", "sowing", "acting", "chosen"):
        assert out[when]["donated"] == red, (
            "%s greys a donated building, replacing a permanent fact with a passing one" % when)
        assert out[when]["donatedRoute"] == red, (
            "%s greys a donated route building once the sow is over" % when)
        assert out[when]["waiting"] == grey


def test_the_names_are_re_inked_every_render_and_not_only_when_built(tmpl):
    """A RULE NOBODY ASKS AGAIN IS A RULE THAT DOES NOT RUN, and this one was exactly that.

    `buildingInk` was taught that a window can close, its own guard passed, the sets arrived in
    the recording -- and the board stayed cream in every phase. `drawBuildings` sets a name's
    colour when it BUILDS the card, and `drawGrid` builds cards only when a rectangle moves. A
    phase closing a window moves nothing, so nothing was rebuilt and nothing re-inked.

    THE FIX IS THE SHAPE THE IRON ALREADY HAS. `paintBuildingsInEffect` exists because whose
    board this is changes without the layout changing; the ink changes the same way, so it is
    repainted beside it from the same place.

    This is a wiring test on purpose: the colour rule has a guard of its own above, and that
    guard passed throughout the bug.

    Falsify: drop the call from render(); set the ink only in drawBuildings; repaint from
    drawGrid, which the phase does not run.
    """
    assert "function paintBuildingNames" in tmpl, (
        "there is no per-render repaint for the names, so an ink rule can only take effect when "
        "a rectangle happens to move")
    rendered = _code(_function(tmpl, "render"))
    assert "paintBuildingNames()" in rendered, (
        "render() does not re-ink the names, so a window closing leaves every card the colour it "
        "was built in:\n%s" % rendered)
    # AND IT IS NOT ONLY IN drawGrid, which is the place that cannot answer a phase change.
    grid = _code(_function(tmpl, "drawGrid"))
    assert "paintBuildingNames()" not in grid or "paintBuildingNames()" in rendered, (
        "the repaint lives only where the layout is rebuilt")




def test_a_cloisters_omit_names_a_tile_the_sow_stood_on(gen):
    """THE TILES OFFERED AT A SKIP ARE TILES THE WALK PUT SOMEBODY ON, and that is the whole of
    what re-keying the tree on the candidate route did.

    THE RECORDING USED TO BE KEYED ON THE ROUTE THE SOW KEPT. The extra tile was never walked --
    it was named afterwards, as the tile the sow had stepped OVER -- so the question's tiles were
    DISJOINT from the route that reached it, and the board let you click a tile no plain sow could
    reach and then asked which one you had hopped. From `west` it offered `north`, two tiles away.

    KEYED ON THE CANDIDATE, the path walked is the N+1 placements the engine considered and the
    skip asks which of THEM gives an acolyte back. So every tile a skip offers is a tile somewhere
    on the way to it, which is what the player asked for: "all duty tiles where acolytes were
    placed during sow should pulsate".

    ASKED OF THE RECORDINGS ON DISK, over every Cloisters path in each of them, because this is a
    property of the capture and not of the page.

    Falsify: key the tree on `a.route` again; drop the extra tile from the walk; let a skip offer
    a tile the walk never reached.
    """
    looked = 0
    for rec in gen.sow_offers():
        if "cloisters" not in gen.buildings_of(rec):
            continue
        nodes = rec["nodes"]

        def walked(nid):
            """The placements the walk made to reach this node, read off the node's own id.

            An id IS the decisions taken to reach it: a stage, then the origin and each placement
            joined by `/`, then any omission after a bar. The origin is where the acolytes were
            LIFTED from rather than put down, so it is not a placement and is dropped.
            """
            base = nid.split("|")[0]
            steps = [s for s in base.split("/") if s.lstrip("-").isdigit()]
            return set(int(s) for s in steps[1:])

        for nid, node in nodes.items():
            if node["decision"] != "omit":
                continue
            looked += 1
            stood = walked(nid)
            assert stood, (
                "%s of %s asks which tile gives an acolyte back before the walk has placed "
                "anybody" % (nid, gen.sow_label(rec)))
            assert set(node["lit"]) <= stood, (
                "%s of %s offers %s, and the walk to it only ever stood on %s -- so the skip "
                "names a tile nobody is standing on, which is the tree keyed on the route the sow "
                "KEPT rather than on the candidate it walked"
                % (nid, gen.sow_label(rec), sorted(set(node["lit"]) - stood), sorted(stood)))
    assert looked, "no Cloisters recording asks a skip at all, so this guard proved nothing"


def test_the_extra_tile_is_stepped_onto_with_an_empty_hand_and_paid_for_afterwards(tmpl, geo):
    """CLOISTERS SOWS ONE TILE FURTHER THAN THE FISTFUL REACHES, AND AN ACOLYTE ALREADY DOWN PAYS.

    The player described the gesture: "If player clicks any of these extra duty tiles ... an
    acolyte is placed there, despite having 0 in hand - this acolyte is coming from a duty tile
    that was placed at north, north east or east." So the board holds one person too many between
    those two clicks, and the second click says who paid.

    THREE THINGS HAVE TO AGREE and are driven together here, because any two of them agreeing is
    the shape this board's bugs come in: the step is TAKEN with nothing in hand, somebody APPEARS
    on the tile, and the line SAYS the building is what the click uses. A step that works and
    reads as an ordinary placement is the bug where the player cannot tell what the extra tile is.

    AND THE HAND IS NOT INVOLVED IN THE PAYMENT. Taking the acolyte back is a removal, not a lift:
    a board that put them in the hand would leave the sow holding somebody with nowhere to go,
    which is the shape of the stranded turn reported as the sow not auto-progressing.

    Falsify: refuse a route step with an empty hand; leave the tile empty; let the extra step read
    like an ordinary one; put the returned acolyte in the hand.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    leaf = {"decision": "selected_duty", "lit": [1], "next": {}}
    rec = {"root": "", "positions": ["city", "north", "north_east", "east", "south_east",
                                     "south", "south_west", "west", "north_west"],
           "nodes": {
               "": {"decision": "origin", "lit": [7], "next": {"7": "7"}},
               # THE PLAIN SOW'S OWN LAST PLACEMENT, which empties the hand.
               "7": {"decision": "route", "lit": [8], "next": {"8": "7/8"}},
               # AND THE STEP CLOISTERS ADDS, declinable because the sow is already finished here.
               "7/8": {"decision": "route", "lit": [1], "next": {"1": "7/8/1"},
                       "skip": "plain"},
               # AND THE TILE THAT GIVES ONE BACK, which is one of the two just stood on.
               "7/8/1": {"decision": "omit", "lit": [1, 8],
                         "next": {"1": "7/8/1|1", "8": "7/8/1|8"}},
               "7/8/1|1": leaf, "7/8/1|8": leaf, "plain": leaf,
           }}
    prelude = "\n".join([
        "var GEO = %s;" % json.dumps(geo.as_dict()),
        "var CITY_SLOT = %s;" % _decl(tmpl, "CITY_SLOT"),
        "var SOW = %s;" % json.dumps(rec),
        # THE TILES ARE NAMED BY THE BOARD AND NOT BY THE COMPASS. A ring position is a DUTY
        # slug on the page -- 7 is whichever duty sits at `west` in this layout -- so the stack is
        # built through sowSlug below rather than spelled out here and silently missing.
        'var S = {seat: 0, hand: [], occupancy: {}, offers: {},'
        ' phase: GEO.sowPhase, lifted: false, resolved: false};',
        'var WALK = {at: "", rel: null, leaf: null, shown: null, why: ""};',
        "function sowDraw(){} function sowStopRun(){} function sfx(){} function sfxWake(){}",
        "function relocStep(){ return null; } function placeName(){ return \"somewhere\"; }",
        "function committable(){ return false; }",
        "var SOW_ASKS = %s;" % _decl(tmpl, "SOW_ASKS"),
        _function(tmpl, "sowSlug"), _function(tmpl, "sowPos"), _function(tmpl, "sowNode"),
        _function(tmpl, "offersFrom"), _function(tmpl, "askedIn"), _function(tmpl, "refusable"),
        _function(tmpl, "liftFrom"), _function(tmpl, "dropAt"),
        _function(tmpl, "placeExtra"), _function(tmpl, "takeBackFrom"),
        _function(tmpl, "declinableSkip"), _function(tmpl, "declineSkip"),
        _function(tmpl, "sowDone"), _function(tmpl, "sowLine"), _function(tmpl, "sowStep"),
        """
        function at(pos){
          return (S.occupancy[sowSlug(pos)] || [])
                   .filter(function(v){ return v === S.seat; }).length;
        }
        function mine(){ return {p7: at(7), p8: at(8), p1: at(1)}; }
        function run(){
          var out = {};
          S.occupancy[sowSlug(7)] = [S.seat];
          S.occupancy[sowSlug(8)] = [];
          S.occupancy[sowSlug(1)] = [];
          sowStep(sowSlug(7));                      // lift the fistful
          sowStep(sowSlug(8));                      // the plain sow's last placement
          out.beforeExtra = {hand: S.hand.length, on: mine(), says: sowLine(),
                             asking: sowNode().decision, declinable: declinableSkip()};
          out.tookExtra = !!sowStep(sowSlug(1));    // the extra tile, with nothing in hand
          out.afterExtra = {hand: S.hand.length, on: mine(), asking: sowNode().decision,
                            offered: (sowNode().lit || []).slice()};
          out.paid = !!sowStep(sowSlug(8));         // and north_west gives one back
          out.afterPaid = {hand: S.hand.length, on: mine(), at: WALK.at};
          return out;
        }
        """,
    ])
    got = _node(prelude, "run()")

    assert got["beforeExtra"]["hand"] == 0, (
        "the hand is not empty where Cloisters is offered, so the step under test is an ordinary "
        "placement: %s" % got["beforeExtra"])
    assert got["beforeExtra"]["declinable"] is True, (
        "the extra step cannot be declined, so using the building is compulsory: %s"
        % got["beforeExtra"])
    assert "Cloisters" in got["beforeExtra"]["says"], (
        "the line does not name the building the click would use: %r"
        % got["beforeExtra"]["says"])
    assert "confirm" in got["beforeExtra"]["says"], (
        "the line does not offer the sow the player already has: %r"
        % got["beforeExtra"]["says"])

    assert got["tookExtra"] is True, (
        "the step onto the extra tile was refused with an empty hand, so Cloisters cannot be "
        "used at all: %s" % got)
    assert got["afterExtra"]["on"]["p1"] == 1, (
        "nobody appears on the extra tile, so the board shows a sow one tile shorter than the "
        "one being walked: %s" % got["afterExtra"])
    assert got["afterExtra"]["hand"] == 0, (
        "the extra placement came out of the hand, which was empty: %s" % got["afterExtra"])

    assert got["paid"] is True, "the tile offered at the skip would not give an acolyte back"
    assert got["afterPaid"]["on"] == {"p7": 0, "p8": 0, "p1": 1}, (
        "paying for the extra tile left the wrong board: %s" % got["afterPaid"]["on"])
    assert got["afterPaid"]["hand"] == 0, (
        "the acolyte taken back off the path went into the hand, so the sow is holding somebody "
        "with nowhere to put them: %s" % got["afterPaid"])


def test_the_top_most_acolyte_is_the_one_that_comes_back(tmpl):
    """WHERE A TILE HOLDS SEVERAL, THE TOP ONE GOES.

    The player said so: "if multiple acolytes were placed on a duty tile player selects to pick up
    from, the top most is removed." They are one seat's and identical, so which one leaves changes
    nothing about the turn -- but the figure drawn on top is the one the eye is on, and any other
    vanishing reads as the wrong acolyte being taken.

    DRIVEN WITH ANOTHER SEAT IN THE STACK, because "the last one" and "the last one of MINE" are
    different answers and only a mixed tile tells them apart.

    Falsify: take the bottom-most; take the last figure whoever it belongs to; take them all.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    prelude = "\n".join([
        'var S = {seat: 0, hand: [], occupancy: {north: [0, 1, 0], south: [1], east: []}};',
        _function(tmpl, "takeBackFrom"),
        """
        function run(){
          var out = {};
          out.took = !!takeBackFrom("north");
          out.north = S.occupancy.north.slice();
          out.hand = S.hand.length;
          out.notMine = !!takeBackFrom("south");
          out.south = S.occupancy.south.slice();
          out.empty = !!takeBackFrom("east");
          return out;
        }
        """,
    ])
    got = _node(prelude, "run()")
    assert got["took"] is True, "nobody came back off a tile this seat is standing on"
    assert got["north"] == [0, 1], (
        "the acolyte taken back is not the top-most of this seat's: north reads %s, and taking "
        "the bottom one would leave [1, 0]" % got["north"])
    assert got["hand"] == 0, (
        "taking one back off the path put them in the hand, which is a lift and not a removal")
    assert got["notMine"] is False and got["south"] == [1], (
        "another seat's acolyte was taken off the board: south reads %s" % got["south"])
    assert got["empty"] is False, "an empty tile gave somebody back"


def test_the_frame_keeps_the_hand_until_the_sow_stops_asking(tmpl, geo):
    """AN EMPTY HAND IS STILL A HAND WHILE THE SOW IS STILL ASKING.

    HOLDING SOMEBODY WAS THE WHOLE TEST, and it was the same thing as "a sow is under way" until
    Cloisters. There the hand empties one tile early -- the extra placement is made with nothing in
    it -- so the frame handed the box back to the building stack while the board was still asking
    whether to step one further and which tile would pay. Reported from the board: the frame
    "should still show hand (i.e., empty) and not switch to buildings as the sow phase is not
    complete when cloister is utilized".

    ASKED OF THE WALK, which is the thing that knows. A sow by hand has no open question and still
    gives the box back when the last acolyte goes down, which is the behaviour this must not undo.

    AND NOT BEFORE THE SOW BEGINS, or a loaded recording opens on an empty hand instead of the
    stack -- the frame claiming a sow that nobody has started.

    Falsify: go back to the hand count alone; keep the box while Action is asking; keep it after
    the walk ends; show it before anybody is lifted; show it in Action.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    rec = {"root": "", "positions": ["city", "north", "north_east", "east", "south_east",
                                     "south", "south_west", "west", "north_west"],
           "nodes": {
               "": {"decision": "origin", "lit": [7], "next": {"7": "7"}},
               # THE STEP CLOISTERS ADDS, which is asked with the hand already empty.
               "7": {"decision": "route", "lit": [1], "next": {"1": "7/1"}, "skip": "plain"},
               # AND ACTION SELECTION'S OWN QUESTION, which belongs to the other phase.
               "7/1": {"decision": "selected_duty", "lit": [1], "next": {}},
               "plain": {"decision": "selected_duty", "lit": [1], "next": {}},
           }}
    prelude = "\n".join([
        "var GEO = %s;" % json.dumps(geo.as_dict()),
        "var SOW = %s;" % json.dumps(rec),
        "var FIGSIZE = {fw: 10, fh: 20};",
        'var S = {seat: 0, hand: [], occupancy: {}, offers: {}, phase: GEO.sowPhase,'
        ' lifted: false};',
        'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
        _function(tmpl, "sowNode"), _function(tmpl, "askedIn"),
        _function(tmpl, "handShowing"),
        """
        function at(where, hand, lifted, phase, rel){
          WALK.at = where; WALK.rel = rel === undefined ? null : rel;
          S.hand = []; while (S.hand.length < hand) S.hand.push(S.seat);
          S.lifted = lifted; S.phase = phase;
          return handShowing();
        }
        function run(){
          return {
            // nothing lifted yet, the recording merely loaded
            loaded:      at("", 0, false, GEO.sowPhase),
            // a fistful in hand, which always showed
            holding:     at("", 2, true,  GEO.sowPhase),
            // the hand empty and Cloisters' extra step still on the table
            asking:      at("7", 0, true,  GEO.sowPhase),
            // the walk has moved on to Action Selection's own question
            handedBack:  at("7/1", 0, true, GEO.sowPhase),
            // and a sow by hand, which has no open question at all
            byHand:      at(null, 0, true, GEO.sowPhase),
            // and nothing of this applies once the phase has turned
            inAction:    at("7", 0, true, GEO.livePhase),
            // except a relocation, which lifts one acolyte outside the sow
            relocating:  at("7", 1, true, GEO.livePhase, 3),
            noFigures:   (function(){ var was = FIGSIZE; FIGSIZE = null;
                                      var got = at("7", 2, true, GEO.sowPhase);
                                      FIGSIZE = was; return got; })()
          };
        }
        """,
    ])
    got = _node(prelude, "run()")

    assert got["holding"] is True, "a fistful in hand does not take the frame: %s" % got
    assert got["asking"] is True, (
        "the frame gave the box back to the building stack while the sow was still asking -- "
        "which is Cloisters' extra step, taken with an empty hand: %s" % got)
    assert got["loaded"] is False, (
        "the frame shows an empty hand before anybody has been picked up, so a loaded recording "
        "opens claiming a sow nobody has started: %s" % got)
    assert got["handedBack"] is False, (
        "the frame still shows a hand once the question belongs to Action Selection: %s" % got)
    assert got["byHand"] is False, (
        "a sow by hand never gives the box back, so the building stack cannot be reached without "
        "a recording: %s" % got)
    assert got["inAction"] is False, "the hand takes the frame in Action: %s" % got
    assert got["relocating"] is True, (
        "the acolyte lifted by a relocation is not drawn, which is the vanishing the frame exists "
        "to prevent: %s" % got)
    assert got["noFigures"] is False, (
        "the frame draws a hand before the board has a figure size to draw it at: %s" % got)
