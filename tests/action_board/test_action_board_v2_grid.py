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

# THE DRESSING RUNS ON THE PAGE NOW, so a guard asking what the column draws asks the page. See
# page_dressing: the join between a payload and the catalogue has one spelling and it is
# JavaScript, because a served game is dealt after this build has finished.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import page_dressing                                            # noqa: E402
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
# AND THEN THE WHOLE BLOCK MOVED RIGHT, and the arrangement stopped overhanging at all. With the
# wheel between two building columns there is no slider setting that reaches past the module: at
# `cols` +150, the far end of the travel, it still opens 13 inside. What +60 does now is push the
# wheel INTO the left-hand column -- measured, it opens at 75 against the column's edge at 188 --
# which is a real thing to know about the slider and a terrible fixture.
#
# SO THE TWO JOBS SPLIT. A guard that wants a second ARRANGEMENT takes the one below: `cols` -150,
# the far end that pulls the columns in, which is as different from the opening settings as the
# slider goes and stays clear of everything. A guard that wants an OVERHANG synthesises one by
# offsetting the cells, which is what the readout guard already did -- and is better, because an
# overhang borrowed from the layout is a fixture the next layout change takes away again.
#
# Measured across the travel with the wheel at 220: -150 opens at 285, -85 at 220, -60 at 195,
# 0 at 135, +60 at 75. The left-hand column's right edge is 188.
def _grid_columns_in() -> dict:
    return dict(_grid_defaults(), cols=-150)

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
    gen = _load("generate_action_board_v2")
    return tuple(page_dressing.dress(gen, "Buildings", gen.building_stack())
                 ["made"]["rows"])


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


def _table(text: str, name: str) -> str:
    """One whole `var NAME = [...];` from the template, by matching its brackets.

    `_decl` CANNOT READ A TABLE WHOSE ROWS HOLD FUNCTIONS. It matches to the first `;` that ends a
    line, which inside `ASKS` is a statement in one of the matchers -- so it lifted a third of the
    table and node failed on the fragment. Brackets are matched here for the same reason
    `_function` matches braces.
    """
    head = "var %s = [" % name
    assert text.count(head) == 1, "%s is declared %d times" % (name, text.count(head))
    i = text.index(head)
    j = text.index("[", i)
    depth = 0
    while True:
        if text[j] == "[":
            depth += 1
        elif text[j] == "]":
            depth -= 1
            if depth == 0:
                break
        j += 1
    return text[i:j + 2]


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


def _alms_quiet(tmpl) -> str:
    """Give Alms' own state and functions, for a harness whose subject is something else.

    liveStillOffered consults the payment and confirmable asks whether one is still wanted, so a
    harness driving either reaches these whether it means to or not. Lifted rather than stubbed,
    for the reason _alloc_quiet gives: with anything but Give Alms chosen they answer null and
    false exactly as they do on the board.
    """
    return "\n".join([
        "var ALMS = null, ALMS_ASKING = null;",
        _function(tmpl, "almsSame"),
        _function(tmpl, "almsPaid"),
        _function(tmpl, "almsPaidTotal"),
        _function(tmpl, "almsQuestion"),
        _function(tmpl, "almsReading"),
        _function(tmpl, "almsCeiling"),
        _function(tmpl, "almsWantsMore"),
        _function(tmpl, "almsStillAsking"),
        _function(tmpl, "almsSpent"),
        _function(tmpl, "almsLine"),
    ])


def _alms_absent(tmpl) -> str:
    """The same, for a prelude with no offers for almsQuestion to narrow.

    One function pinned and the rest lifted, exactly as _alloc_absent does it: these harnesses
    have a chosenResolution that is never Give Alms, and null is the board's own answer there.
    """
    return "\n".join([
        "var ALMS = null, ALMS_ASKING = null;",
        "function almsQuestion(){ return null; }",
        _function(tmpl, "almsSame"),
        _function(tmpl, "almsPaid"),
        _function(tmpl, "almsPaidTotal"),
        _function(tmpl, "almsWantsMore"),
        _function(tmpl, "almsStillAsking"),
        _function(tmpl, "almsLine"),
    ])


def _still_to_choose_quiet(tmpl) -> str:
    """The page's own naming of the open questions, with no question table to read.

    LIFTED RATHER THAN STUBBED, for the reason `_alloc_quiet` gives. With `QUESTIONS` empty --
    which is a board no position has arrived at -- `questionsStillOpen` finds nothing and the line
    falls back to "Something in this turn is still to be chosen", exactly as the board does. A
    harness about the line gets the fallback; the naming has a test of its own.
    """
    return "\n".join([
        # NO POSITION HAS ARRIVED, which is one coherent state and not two: no questions
        # published and no rows to ask them with.
        "var QUESTIONS = {}, ASKS = [];",
        # THE OFFERS LEFT, WHICH THESE HARNESSES HOLD AT ONE. Naming the open questions needs two
        # or more offers to disagree about something; with one there is nothing open, which is
        # the state a harness about the line is in -- it has already decided whether the turn is
        # made. The page's own filter needs the whole answer table and would be answering a
        # question these preludes are not asking.
        "function liveStillOffered(){ return LIVE_TURN || []; }",
        _function(tmpl, "questionsStillOpen"),
        _function(tmpl, "stillToChoose"),
    ])


def _the_table(tmpl) -> str:
    """The one table the board narrows by, and the two helpers it reads with.

    LIFTED WHOLE, for the reason `_alloc_quiet` gives: these are the page's own rows and its own
    matchers, and a harness that spelled either again would be measuring a second opinion. Step 5b
    of the seam plan.
    """
    return "\n".join([
        _function(tmpl, "answeredResolution"),
        _function(tmpl, "allocSamePairs"),
        # AND THE HIRE'S OWN THREE, WHICH ARRIVED WITH STEP 6. `liveValuesOf` is what makes the
        # live-question rule a rule and not a special case; the sentinel is how a row says "no
        # building" where null already means "not answered". Lifted, not stubbed, because the
        # whole claim of 6a is about what the silence means.
        "var NOTHING_HIRED = %s;" % _decl(tmpl, "NOTHING_HIRED"),
        _function(tmpl, "liveValuesOf"),
        _function(tmpl, "paymentsPressed"),
        _function(tmpl, "paysAll"),
        _table(tmpl, "ASKS"),
    ])


def _as_answers(fields: dict, origin=None, route=None) -> dict:
    """What a turn ANSWERS, from the fields a fixture spells, the way the server publishes it.

    THE FIXTURES SPELL FIELDS AND THE WIRE CARRIES ANSWERS since step 5c, so the two have to be
    joined somewhere. It is here rather than on the page, where it used to be: the page's own
    `answersFromFields` went with the raw fields, and a harness that kept it alive would be
    testing the board against a dressing the board no longer has.

    THE WALK IS THE PLACEMENTS AND NOT A TREE. `pilgrim/io/board/offers.py` publishes every path
    that reaches an offer; a plain fixture sow is reached by its own route and nothing else, which
    is what these offers are. The filter matches the walk through the tree in any case -- this is
    here so that two offers sharing a sow share a sow KEY, which is what the three questions ask.
    """
    moves = fields.get("allocation_moves") or []
    net: dict = {}
    for one in moves:
        net[one["destination"]] = net.get(one["destination"], 0) + 1
        net[one["source"]] = net.get(one["source"], 0) - 1
    walked = [fields["origin"]] + list(fields.get("route") or ())
    return {
        "walk": {"paths": [walked], "given_up": fields.get("sow_route_omitted_location")},
        "tile": fields["selected_duty"],
        "resolution": fields["resolution"],
        "ordination": list(fields.get("ordination_steps") or ()),
        "tithe": fields.get("tithe_resource"),
        "tax_i": fields.get("taxation_step1_resource") or None,
        "tax_ii": sorted(fields.get("taxation_step2_resources") or ()),
        "allocation": [[space, net[space]] for space in sorted(net) if net[space]],
        "alms": [fields.get("alms_payment_silver") or 0, fields.get("alms_payment_wheat") or 0],
        # AND THE HIRE AND ITS PAYMENT, which are two answers and not one: a turn may pay for a
        # building nobody pressed -- the Cloisters and the Kogge are hired by walking -- so the
        # payment is keyed by building and the pressed hire stands on its own.
        "hire": fields.get("hired_building_id"),
        "payment": [list(one) for one in (fields.get("hire_payments") or ())],
    }


def _offered(entry: dict) -> dict:
    """A fixture's offer as /actions.json now sends it: an id, its answers, and what it spends."""
    fields = entry["fields"]
    return {
        "type": entry["type"],
        "decision_id": entry["decision_id"],
        "answers": _as_answers(fields),
        "allocation_cost": len(fields.get("allocation_moves") or ()),
    }


def _walk_quiet(tmpl) -> str:
    """The walk's own function and an empty tree, for a harness whose subject is something else.

    liveStillOffered ASKS THE TREE WHICH TURNS THE WALK HAS REACHED since the page stopped
    parsing node ids (step 4 of the seam plan), so every harness that drives the filter reaches
    `idsUnder` whether it means to or not.

    LIFTED RATHER THAN STUBBED, for the reason `_alloc_quiet` gives: the page's own function
    standing on no node answers null and narrows nothing, which is exactly what a harness about
    the other answers wants, and a stub could answer differently from the board.

    THE TREE IS EMPTY AND NOT ABSENT. `idsUnder` reads `SOW.nodes`, so a harness that gave it
    nothing would throw rather than answer -- and a harness that gave it a tree would be
    answering a question it is not asking. Where the walk IS the subject, `_walk_at` builds the
    tree instead.
    """
    return "\n".join([
        "var SOW = {nodes: {}};",
        _function(tmpl, "forgetIdsUnder"),
        _function(tmpl, "idsEndingAt"),
        _function(tmpl, "idsUnder"),
        "var IDS_UNDER = {};",
    ])


def _walk_tree_from_the_offers() -> str:
    """The tree a recorder would have written for these offers, built from the offers themselves.

    THE IDS HAVE TO COME FROM THE RECORDER AND NOT FROM A KEYBOARD, which is finding 8 of the
    seam plan: the old harness set `WALK.at = "1"` and `WALK.leaf = "1/2"` and never fed the
    filter an id a node had produced, so the route filter could be broken in three different ways
    and every one of these tests stayed green.

    SO THE NODE IDS ARE DERIVED THE WAY `node_id` DERIVES THEM -- the origin, then each placement
    after a slash -- and each offer's id is written at the node its own walk ends at. These
    fixtures are plain sows, where the walk IS the route, so that is the whole of the derivation.
    The recorded trees are driven against the page's filter in test_sow_recordings_drive_the_filter.
    """
    return """
    SOW = (function(){
      var nodes = {"": {decision: "origin", lit: [], ids: [], next: {}}}, i, j, one, path,
          here, parent;
      for (i = 0; i < LIVE_TURN.length; i++){
        one = LIVE_TURN[i];
        // THE WALK COMES OFF THE ANSWER SHEET NOW. An offer carried `origin` and `route` until
        // step 5c took the raw fields off the wire; the sheet publishes every path that reaches
        // it, and a plain fixture sow is reached by one.
        path = one.answers.walk.paths[0];
        here = "";
        for (j = 0; j < path.length; j++){
          parent = here;
          here = j === 0 ? String(path[0]) : parent + "/" + String(path[j]);
          if (!nodes[here]) nodes[here] = {decision: "route", lit: [], ids: [], next: {}};
          nodes[parent].next[String(path[j])] = here;
        }
        nodes[here].ids.push(one.id);
      }
      return {nodes: nodes};
    })();
    forgetIdsUnder();
    """


def _walk_at(nodes: dict) -> str:
    """A tree the walk can stand in, from nodes a recording could have written.

    THE IDS ARE THE POINT. A node says which offers end there and the page filters on that list,
    so a harness testing the walk has to hand it a tree with ids in it -- which is what finding 8
    of the seam plan was about: the old harness typed `WALK.at = "1"` and never fed the filter an
    id the recorder had produced.
    """
    import json as _json

    return "SOW = {nodes: %s}; forgetIdsUnder();" % _json.dumps(nodes)


def _alloc_quiet(tmpl) -> str:
    """Allocation's own state and functions, for a harness whose subject is something else.

    THREE OF THIS BOARD'S FUNCTIONS NOW RUN ALLOCATION'S CODE whatever they were lifted for.
    liveStillOffered consults the arrangement, confirmable asks whether an acolyte is in the air,
    and phaseLine gives allocation a chance to speak -- so a harness driving any of them reaches
    these whether it means to or not.

    LIFTED RATHER THAN STUBBED. A stub here could answer differently from the board, which this
    file has been bitten by more than once; these are the page's own functions, and with anything
    other than Allocation chosen they answer null and false exactly as they do on the board.

    FOR A PRELUDE THAT HAS liveStillOffered AND chosenResolution, which is what allocQuestion
    reads. Where those are absent, _alloc_absent pins the one answer instead.
    """
    return "\n".join([
        "var ALLOC = null, ALLOC_ASKING = null;",
        # THE RUNNING TOTAL OF WHAT HAS BEEN DRAGGED, which allocPlus adds to a press at a time.
        # `allocNetOf` went with the raw fields in step 5c: an offer carries its arrangement as
        # the engine's own outcome now, so there is nothing left for the page to net up.
        _function(tmpl, "allocTrim"),
        _function(tmpl, "allocSame"),
        _function(tmpl, "allocPlus"),
        _function(tmpl, "allocMoved"),
        _function(tmpl, "allocAny"),
        _function(tmpl, "allocQuestion"),
        _function(tmpl, "allocReading"),
        _function(tmpl, "allocStillAsking"),
        _function(tmpl, "allocCost"),
        _function(tmpl, "allocLine"),
        _alms_quiet(tmpl),
    ])


def _alloc_absent(tmpl) -> str:
    """The same, for a prelude with no offers to narrow at all.

    ONE FUNCTION PINNED AND THE REST LIFTED. allocQuestion reads liveStillOffered, which these
    harnesses do not have; what they DO have is a chosenResolution that is never Allocation, and
    the board's own answer in that case is null. So that one answer is written down here and
    everything above it is the page's own code reading it -- which is not a blanket stub, it is
    the real chain with its one input fixed at the value the prelude already implies.
    """
    return "\n".join([
        "var ALLOC = null, ALLOC_ASKING = null;",
        "function allocQuestion(){ return null; }",
        _function(tmpl, "allocTrim"),
        _function(tmpl, "allocSame"),
        _function(tmpl, "allocPlus"),
        _function(tmpl, "allocMoved"),
        _function(tmpl, "allocAny"),
        _function(tmpl, "allocReading"),
        _function(tmpl, "allocStillAsking"),
        _function(tmpl, "allocLine"),
        _alms_absent(tmpl),
    ])


def _node(prelude: str, expression: str):
    """One expression, against a prelude of the template's own code, in node.

    The deal goes in front of every one of them -- see _deal_prelude.

    THROUGH A FILE WHEN THE SCRIPT IS LONG, because `node -e` takes the whole program as one
    argument and the operating system has a limit on that. A prelude carrying a recorded tree and
    its offers passes it -- the kogge+cloisters recording is 131 nodes and 1,847 ids -- and the
    failure is an OSError from subprocess rather than anything about the board.
    """
    script = "%s\n%s\nprocess.stdout.write(JSON.stringify(%s));\n" % (
        _deal_prelude(), prelude, expression)
    if len(script) < 100_000:
        done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
        return json.loads(done.stdout)
    with tempfile.TemporaryDirectory(prefix="action-board-") as where:
        path = pathlib.Path(where) / "run.js"
        path.write_text(script, encoding="utf-8")
        done = subprocess.run(["node", str(path)], capture_output=True, text=True, check=True)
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

    THE LEFT END IS STILL AN OBJECT -- the first card's left edge -- AND THE RIGHT END IS NOW A
    PUBLISHED WIDTH. It was read off the building stack, the rightmost thing standing in the row,
    which was the right way to do it while something stood there. The stack is gone: six and six
    flank the wheel, and the line the stack held has nothing on it. Reading the far end off an
    object would now mean reading it off a margin pretending to be one.

    SO GEOMETRY NAMES THE WIDTH AND THE PAGE TAKES IT. GRID_W keeps the width the wheel has
    always been sized in -- see the note there about why sizing it to the new right-hand column
    instead would shrink the arrangement thirteen percent out of a change meant to move it.

    A constant that happened to equal today's 1174 would pass any check OF today's numbers, so
    this moves both the card and the published width, and demands the area follow each.

    Falsify: type either end; read the second card's right edge again; go back to GEO.buildings,
    GEO.tithe or GEO.controls -- none of them is drawn, which is the whole point.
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
    assert base["width"] == want["gridW"], (
        "the area is %g wide where geometry publishes %g, so the page is working one out"
        % (base["width"], want["gridW"]))

    # AND IT FOLLOWS THE PUBLISHED WIDTH, which is what says the number is taken rather than
    # typed. A page with 1174 written into it passes every assertion above.
    wider = geo.as_dict()
    wider["gridW"] += 23
    assert area(wider)["width"] == base["width"] + 23, (
        "geometry widened the area by 23 and the page drew it at %g"
        % area(wider)["width"])

    # move the left end
    g = geo.as_dict()
    g["slots"]["actionA"]["x"] += 17
    g["slots"]["actionA"]["y"] += 9
    moved = area(g)
    assert moved["x"] == base["x"] + 17, (
        "the card moved 17 right and the area's left edge went from %g to %g"
        % (base["x"], moved["x"]))
    # AND THE WIDTH DOES NOT FOLLOW IT, WHICH IS THE CHANGE. The area was pinned at both ends --
    # the card and the stack -- so moving the card shortened it. It is pinned at one end and
    # given a width now, so the card carries the whole box rather than squeezing it.
    assert moved["width"] == base["width"], (
        "the first card moved 17 right and the width went from %g to %g, so the far end is "
        "still being read off something" % (base["width"], moved["width"]))
    # AND THE TOP FOLLOWS THE CARD AND NOT THE CARD'S x. The vertical margin was `a.x`, which was
    # the board's margin only while the card stood on it; the day the row moved right that
    # dropped the wheel 192px and shrank it to 386 wide.
    assert moved["y"] == base["y"] + 9, (
        "the card moved 9 down and the top went from %g to %g" % (base["y"], moved["y"]))

    # AND THE VERTICAL MARGIN IS THE BOARD'S OWN, asked by moving it rather than the card. These
    # were one number for three releases and the difference only showed when the row moved.
    g = geo.as_dict()
    g["x0"] += 11
    inset = area(g)
    assert inset["y"] == base["y"] + 11, (
        "the board's margin grew 11 and the area's top went from %g to %g"
        % (base["y"], inset["y"]))
    assert inset["x"] == base["x"], "the board's margin moved the area's LEFT edge"

    # AND THE OLD FAR END, WHICH IS NO LONGER ONE OF ITS ENDS -- OR A PUBLISHED NUMBER.
    #
    # This used to move `buildings.colX` by 40 and assert the width did not follow, which showed
    # the page was not reading a rect nothing draws. geometry stopped publishing colX, along
    # with six others nothing read, so the same claim is now stronger and simpler: the page
    # cannot read it, because it is not there. Asserted as that rather than quietly deleted --
    # the day something publishes it again is the day this question matters again.
    assert "colX" not in geo.as_dict()["buildings"], (
        "the building stack's old column is published again; the area's width must not follow "
        "it, and the mutation this replaced is how that was asked")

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
    lift = d["art"]["y"] - (d["status"]["y"] + d["status"]["height"] + 16)
    # THE MARGIN IS THE BOARD'S AND NOT THE CARD'S, which this bound wrongly for as long as the
    # card stood on it. The two parted the day the row moved right to make room for a building
    # column: the summary read 522 for a grid the page draws at 330, and the only reason it was
    # caught is that this guard runs both.
    m_ = d["x0"]
    top = (card["y"] - lift) + card["height"] + m_
    # One line, because the printed expression is wrapped across several in the source and
    # `eval` will not take the indentation.
    expr = " ".join(line.strip() for line in m.group(1).splitlines())
    printed = eval(expr, {"__builtins__": {}},                              # noqa: S307
                   {"card": card, "d": d, "top": top, "m": m_})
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
        # NULL, WHICH IS WHAT A PAGE WITH NO GAME BEHIND IT HOLDS. dummiesAt prefers a served
        # game's own neutral groups and falls back to the seeded arrangement below; a sandbox
        # that did not declare it would fail on the name rather than on the answer.
        "var LIVE_DUMMIES = null;",
        "var DUMMY = %s;" % json.dumps({"2": {"north": 1, "north_east": 1, "east": 1,
                                              "south": 1, "south_west": 1, "west": 1}}),
        "var FILMS = {offsets: %s};" % json.dumps(
            {f: i for i, f in enumerate(faces)}),
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, players: 2, merchant: null};",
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

    SO THE REFUSAL FALLS THROUGH TO LOOKING. lookAtDuty is what the background already reaches,
    and it leaves S.slot null unless the duty is takeable -- so there is no new rule here, no
    second answer to keep in step, and the two routes cannot disagree again.

    AND IT DOES NOT CARRY THE SOW GATE, WHICH IS THE RULE THAT CHANGED HERE. This fell through to
    `pickDuty`, which gives the sow first refusal, and the note in its place read "during Sowing a
    mark takes the route step the tile under it would have taken". That was deliberate and it was
    wrong at the table: pressing a duty action's icon on a tile you stand on PICKED YOUR ACOLYTES
    UP instead of showing you the duty's pictures, while the same press on a tile you do not stand
    on looked -- so the board worked differently depending on where your people were. Reported
    from the board.

    LIFTING HAS ONE HANDLE NOW AND IT IS THE BOX ABOVE THE LINE. Measured: the cell is 188 x 132
    with nothing in it but its two films, and the icons hang on plates seven pixels BELOW it, at
    139. They were never part of the box the acolytes stand in, and now they do not behave as
    though they were.

    Falsify: refuse with explain() again; set a slot on a tile you may not act on; give the
    refusal its own body rather than the tile's; route either press back through the sow.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    got = _node("\n".join([
        "var GEO = %s;" % json.dumps({"livePhase": geo.LIVE_PHASE, "sowPhase": geo.SOW_PHASE}),
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, seat: "p1", phase: GEO.livePhase, duty: null, slot: null, tithe: null,'
        ' occupancy: {standing: ["p1"], empty: []}};',
        "var SOWCLICKED = null;",
        "function standsOn(seat, slug){ return (S.occupancy[slug] || []).indexOf(seat) >= 0; }",
        "function onlySlot(){ return 'actionA'; }",
        "function sowAsksHere(){ return S.phase === GEO.sowPhase; }",
        "function sowClick(slug){ SOWCLICKED = slug; return true; }",
        "function render(){} function sfx(){} function sfxWake(){}",
        _function(tmpl, "actionPhase"), _function(tmpl, "eligible"),
        _function(tmpl, "takeable"), _function(tmpl, "lookAtDuty"),
        # AND THE TILE'S OWN PRESS BESIDE IT, because the rule is a PAIR: the icon looks and the
        # box above the line lifts. Asserting only the first half would pass a board where
        # nothing lifts at all.
        _function(tmpl, "pickDuty"),
        _function(tmpl, "pickAction"),
        # THE RESOURCES GO DOWN FOR REAL, because this is one of the three routes that has to
        # put them down and a stub would be the guard agreeing with itself.
        _function(tmpl, "putResourcesDown"),
        # AND TAXATION'S OWN QUESTION IS NOT WHAT IS BEING ASKED HERE. The press asks the server
        # for a duty value when it lands on one, which this harness has no server for.
        # THE READING IS ASKED FOR IN ONE WORD NOW, two duties wanting one; see dutyAsk.
        "function dutyActionChosen(){}",
        "function look(){ return {duty: S.duty, slot: S.slot, sowClicked: SOWCLICKED}; }",
        "var out = {};",
        # ---- a mark on a tile you stand on, in Action Selection: it chooses
        "pickAction('standing', 'actionB'); out.chose = look();",
        # ---- a mark on a tile you do NOT stand on: it brings the tile into view
        "S.duty = null; S.slot = null; pickAction('empty', 'actionB'); out.looked = look();",
        # ---- and during Sowing a mark LOOKS: the acolytes stay where they are
        "S.phase = GEO.sowPhase; S.duty = null; S.slot = null;",
        "pickAction('standing', 'actionA'); out.sowing = look();",
        # ---- while the tile under it lifts, which is the other half of the rule
        "S.duty = null; S.slot = null; SOWCLICKED = null;",
        "pickDuty('standing'); out.sowTile = look();",
        # ---- AND THE TILE STILL LOOKS WHERE THE SOW DOES NOT WANT IT. The gate is a first
        # refusal and not a mode: outside a sow the same press brings the tile into view.
        "S.phase = GEO.livePhase; S.duty = null; S.slot = null; SOWCLICKED = null;",
        "pickDuty('empty'); out.lookTile = look();",
        ]), "out")

    assert got["chose"] == {"duty": "standing", "slot": "actionB", "sowClicked": None}, (
        "a mark on a tile you may act on no longer chooses its own action: %s" % got["chose"])
    assert got["looked"]["duty"] == "empty", (
        "a mark on a tile you may not act on still does nothing, so the icons are a hole in the "
        "tile's hitbox: %s" % got["looked"])
    assert got["looked"]["slot"] is None, (
        "pressing a mark you may not act on SELECTS something, which is the one thing it must "
        "not do: %s" % got["looked"])
    # AND DURING SOWING IT LOOKS RATHER THAN LIFTING, which is the inversion.
    assert got["sowing"]["sowClicked"] is None, (
        "during Sowing a mark still takes the route step the tile under it would take, so "
        "pressing an icon picks your Acolytes up instead of showing you the pictures: %s"
        % got["sowing"])
    assert got["sowing"]["duty"] == "standing", (
        "during Sowing a mark on a tile you stand on does not even bring it into view: %s"
        % got["sowing"])
    # AND THE BOX ABOVE THE LINE IS WHAT LIFTS, which is the half that would otherwise go
    # unasserted: a board where nothing lifts at all would pass everything above.
    assert got["sowTile"]["sowClicked"] == "standing", (
        "the tile's own press does not take the route step, so there is nothing left on the "
        "board that picks acolytes up: %s" % got["sowTile"])
    assert got["lookTile"] == {"duty": "empty", "slot": None, "sowClicked": None}, (
        "outside a sow the tile's press stops looking, so the gate has become a mode rather "
        "than a first refusal: %s" % got["lookTile"])

    # AND THE REFUSAL IS THE TILE'S OWN BODY, not a second copy of it.
    src = _code(_function(tmpl, "pickAction"))
    assert "lookAtDuty(duty)" in src, (
        "the refusal no longer falls through to looking:\n%s" % src)
    # AND NOT THROUGH THE TILE'S OWN PRESS, which is where the sow gets first refusal.
    assert "pickDuty(" not in src, (
        "the refusal routes through the tile's press again, so a mark can pick acolytes "
        "up:\n%s" % src)
    assert "explain(" not in src, (
        "the refusal carries its own answer again, so the mark and the background can "
        "disagree:\n%s" % src)
    # THE RESOURCE IS THE SAME HOLE AND GETS THE SAME ANSWER.
    tithe = _code(_function(tmpl, "titheAtTile"))
    assert "lookAtDuty(duty)" in tithe, (
        "the tithe resource is still a dead patch over a tile worth looking at:\n%s" % tithe)
    assert "pickDuty(" not in tithe, (
        "a tithe counter routes through the tile's press again, so pressing one picks acolytes "
        "up:\n%s" % tithe)
    # AND THE ONE HANDLE THAT MAY LIFT IS THE TILE ITSELF, which is the box above the line. Every
    # other route into a duty looks; this one asks the sow first.
    lift = _code(_function(tmpl, "pickDuty"))
    assert "sowAsksHere() && sowClick(slug)" in lift and "lookAtDuty(slug)" in lift, (
        "the tile's own press no longer offers the sow its step before looking:\n%s" % lift)
    presses = _code(tmpl).count("pickDuty(")
    assert presses == 2, (
        "pickDuty is reached from %d places; it is the tile's own press and nothing else should "
        "be able to lift" % (presses - 1))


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

    AND A HAND SOW HAS THE SAME TWO STATES, read off the hand instead of the recording. This
    used to say nothing could tell when one was finished, and the board behaved that way:
    reported from a setup sow, where placing the last acolyte brought the haze up on the
    tile they had just landed on. An empty hand alone genuinely cannot say it -- a turn
    nobody has started reads exactly the same -- but `S.lifted` with an empty hand can, and
    sowFinishedItself has read that same pair since it was written.

    AND THE GUARD BELOW USED TO PASS ON A FIELD IT NEVER SET. `S.lifted` was missing from
    the stub state, so a clause reading it saw undefined and the hand case went green
    whatever the page did. It is declared now, and set in both directions.

    THE ACTION SELECTION FILM IS NOT TOUCHED. It asks a different question of the same tiles, and
    the leaf is still set when you arrive there, so a test that was not scoped to the sowing film
    would have taken that one down with it.

    Falsify: drop the leaf test; drop the lift test; widen either past the sowing film;
    invert the lift so a sow loses its mist before it begins.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    sow, live = geo.SOW_PHASE, geo.LIVE_PHASE
    got = _node("\n".join([
        "var GEO = %s;" % json.dumps({"sowPhase": sow, "livePhase": live}),
        # DECLARED, AND NOT ONLY BECAUSE JAVASCRIPT WOULD READ UNDEFINED. A sow driven by
        # hand says it is over by what it picked up, so a stub without this field measures
        # nothing at all in the two cases at the bottom.
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, hand: [], lifted: false, phase: %s};" % json.dumps(sow),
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
        # ---- a sow driven by hand never sets a leaf, and has two states of its own
        "S.phase = GEO.sowPhase; WALK.leaf = null; out.byHandNotBegun = look();",
        "S.lifted = true; out.byHandDone = look();",
        # ---- AND THE ACTION FILM AFTER ONE, which the lift must not reach: it asks where
        # you may ACT, and a turn sown by hand has certainly lifted by the time you are
        # there.
        "S.phase = GEO.livePhase; out.byHandAfterwards = look();",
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

    # ---- A HAND SOW BEFORE IT BEGINS IS A QUESTION, exactly like a recorded one.
    assert got["byHandNotBegun"]["sowFilm"] is True, (
        "a sow driven by hand has no mist before it begins, so the one moment the board is "
        "asking where you may lift from is the moment it says nothing")
    # ---- AND ONCE IT IS MADE, IT IS NOT. The reported fault, in the half the leaf cannot
    # reach: place the last acolyte by hand and the haze came up on the tile they had just
    # landed on, saying "you may lift from here" about a sow that had just finished.
    assert got["byHandDone"]["sowFilm"] is False, (
        "the mist comes back when a sow made by hand empties, marking the tiles it has just "
        "sown TO as though they were tiles to lift from")
    assert got["byHandAfterwards"]["actionFilm"] is True, (
        "the lift took Action Selection's film down with the sowing one, and every turn "
        "sown by hand has lifted by the time it gets there")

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


def test_a_reach_of_two_buildings_is_covered_rather_than_named(gen):
    """Kogge, Cloisters and the two together are three reaches, and one recording holds them all.

    THEY COMPOSE INTO SOMETHING NEITHER OF THEM REACHES ALONE. Kogge makes the City spokes
    passable both ways; Cloisters lets one tile be stepped over; together they reach tiles neither
    does -- the capture's own filter comment said so from the day it was written: "from Construct
    in kogge_and_cloisters_2p the plain sow reaches `south`, cloisters also reaches `south_west`,
    and kogge+cloisters reaches `city`". What it could not do was RECORD that, because the filter
    demanded one named reach and counted every turn reaching another way among the ones left out.

    THE FILTER IS GONE AND THE TREE IS THE BETTER ANSWER. A reach is never asked of a player:
    across all 327 positions and 7,981 legal turns in the corpus there is no position holding two
    turns that differ only in which buildings their route used -- the reach always arrives with
    another difference, chiefly the tile a Cloisters walk stepped over. So the reach is a
    CONSEQUENCE of the walk and not a question about it, and a recording covers every reach its
    position offers and says which they were. kogge_and_cloisters_2p offers four.

    AND THE NAME NO LONGER CARRIES IT, because a name that said "kogge" would be naming a filter
    that is not there. What tells two recordings apart is the relocation asked before or after
    the sow, and failing that the board they were taken on.

    Falsify: drop a reach from the tree; name a reach in the label; let two recordings read alike.
    """
    combined = [rec for rec in gen.sow_offers()
                if {"route_building": "kogge", "secondary_building": "cloisters"}
                in rec["reaches"]]
    assert len(combined) == 1, (
        "the reach that needs both buildings is covered by %d recordings rather than the one: %s"
        % (len(combined), [rec["label"] for rec in combined]))
    covered = {(one["route_building"], one["secondary_building"])
               for one in combined[0]["reaches"]}
    assert covered == {(None, None), ("cloisters", None), ("kogge", None),
                       ("kogge", "cloisters")}, (
        "the recording that reaches with both buildings no longer holds every reach its position "
        "offers, so the page would light a tile and then refuse the turn that gets there: %s"
        % sorted(covered, key=lambda pair: (pair[0] or "", pair[1] or "")))

    # THE LABEL IS THE RELOCATIONS, IN THE ORDER A TURN TAKES THEM: what was asked before the
    # acolytes set off, then what is asked once they have landed.
    assert gen.sow_label({}) == "plain", "a sow with nothing asked around it is not the plain one"
    assert gen.sow_label({"start_turn_building": "dormitory",
                          "end_turn_building": "library"}) == "dormitory + library", (
        "the parts of a recording are not named in the order the turn takes them")
    assert gen.sow_label({"route_building": "kogge"}) == "plain", (
        "the label names a reach again, which is a filter the capture no longer applies -- and a "
        "recording covering four reaches cannot honestly be called by one of them")

    # AND NO TWO RECORDINGS ON DISK SHARE A NAME, which is what the label is for.
    labels = [r["label"] for r in gen.sow_offers()]
    assert len(labels) == len(set(labels)), (
        "two recordings read the same in the picker: %s" % labels)


def test_the_capture_asks_for_no_reach_because_a_reach_is_not_a_question(gen):
    """Neither the projection nor the command line can be asked to narrow a tree to one reach.

    THIS GUARD READS TWO FILES IT CANNOT RUN, and it is two because the tree moved. The filter
    lives in pilgrim/io/board/sow.py, so a served game projects the same sow the board does; the
    command line is ui/board_v2/sow/capture_sow_offers.py. Both import the engine, which wants
    Python 3.12 while this board builds under whatever is to hand -- the same split that keeps the
    dummy seed restated here rather than imported.

    SO WHAT IS CHECKED IS THE SHAPE: no reach flag to pass, no comparison against a named reach,
    and the reaches the kept turns actually used gathered AS THEY ARE KEPT rather than asked for.
    A flag that came back would be a question put to the player that the engine never asks, and
    the filter behind it would drop most of the position's turns again -- 989 of 1,044 on the
    board that owns both buildings, which is what it used to drop.

    Falsify: put the comparison back in the filter; add either flag back to the command line;
    stop gathering what the engine attributed the kept turns to.
    """
    script = _py_code(
        (ROOT / "ui" / "board_v2" / "sow" / "capture_sow_offers.py").read_text(encoding="utf-8"))
    projection = _py_code(
        (ROOT / "pilgrim" / "io" / "board" / "sow.py").read_text(encoding="utf-8"))

    assert "sow_route_building_id == route_building" not in projection, (
        "the filter compares the route against a named building again, so every turn that "
        "reaches another way is counted among the ones left out")
    assert "sow_route_secondary_building_id == secondary_building" not in projection, (
        "the filter compares the second half of a reach again")
    assert "sow_route_secondary_building_id is None" not in projection, (
        "the oldest single-reach filter is back in place")
    assert "reach_name" not in projection, (
        "a reach is spelled into a message again, which only the refusal of an ask ever needed")

    # AND WHAT THE ENGINE ATTRIBUTED THE KEPT TURNS TO IS STILL WRITTEN DOWN. It is the one
    # thing a reader of the tree cannot work out from the nodes: a node says which tiles were
    # walked, never which building made that walk legal.
    assert "reaches_covered.add((one.sow_route_building_id," in projection, (
        "the projection no longer gathers the reaches its kept turns used")
    assert '"reaches": [{"route_building": one, "secondary_building": two}' in projection, (
        "the tree does not say which reaches it covers")

    for flag in ('"--route-building"', '"--secondary-building"'):
        assert flag not in script, (
            "%s is back on the command line, so a recording can be narrowed to one reach again "
            "-- and most of the position's legal turns go missing with it" % flag)
    assert "args.secondary_building" not in script, (
        "the command line still reads a reach it can no longer be given")


def test_a_building_only_ever_adds_and_no_legal_turn_is_left_out(gen):
    """Every recording covers the plain sow as well as whatever its buildings reach.

    A BUILDING ONLY EVER ADDS. Kogge makes the City spokes passable both ways; Cloisters lets a
    tile be stepped over; neither takes a route AWAY. So a position holding those buildings still
    offers every plain route, and a tree of it that lacked them would be a board where owning a
    building lost you moves -- which is how this went wrong before: a sow that had to use the
    building it was recorded for finished itself with no plain route in sight.

    THE FOLD IS GONE BECAUSE THE FILTER IS. The generator used to merge a plain recording into a
    reach recording, subset by subset, to put those routes back: about five hundred lines of
    apparatus to rebuild what the filter had thrown away. Dropping the filter puts every route in
    the one tree and the fold has nothing left to do.

    SO THE RULE IS NOW READ OFF THE FILES RATHER THAN RELIED ON. Each recording carries the
    reaches its kept turns used, and the plain reach -- no route building at all -- is in every
    one of them. And nothing is left out: the counters say so position by position.

    THE ONE EXCEPTION IS A RECORDING THAT NAMES A RELOCATION TAKEN AFTER THE SOW. Its tree is of
    the board BEFORE that is committed, so a turn that commits it belongs to a different board
    and is left out on purpose. That is the only filter the capture still applies, besides
    hiring, and it is asked for by name here rather than excused by a count.

    Falsify: drop the plain reach from a recording; leave a legal turn out of one; let the
    end-of-turn recording leave nothing out.
    """
    for rec in gen.sow_offers():
        covered = {(one["route_building"], one["secondary_building"])
                   for one in rec["reaches"]}
        assert (None, None) in covered, (
            "%s does not cover the plain sow, so owning a building took routes away: %s"
            % (rec["label"], sorted(covered, key=lambda pair: (pair[0] or "", pair[1] or ""))))
        assert rec["steps_left_out"] == 0, (
            "%s leaves %d turn steps out of the tree" % (rec["label"], rec["steps_left_out"]))
        if not rec.get("end_turn_building"):
            assert rec["turns_left_out"] == 0, (
                "%s leaves %d of its %d legal turns out of the tree, so the page would walk a "
                "route and then be refused a turn the engine allows"
                % (rec["label"], rec["turns_left_out"], rec["turns_recorded"]))

    named = [rec for rec in gen.sow_offers() if rec.get("end_turn_building")]
    assert named, (
        "no recording asks for a relocation after the sow any more, so the exception below is "
        "asking nothing")
    for rec in named:
        assert rec["turns_left_out"] > 0, (
            "%s names %r as taken after the sow but leaves no turn out -- either the position "
            "never offered that relocation, which makes the recording pointless, or the one "
            "filter the capture still applies has stopped applying"
            % (rec["label"], rec["end_turn_building"]))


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
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, seat: 0, hand: [], occupancy: {}, offers: {}, phase: GEO.sowPhase};',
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
        # THE SOW AND THE TURN BOTH ANSWER BEFORE THE PHASE DOES, in phaseLine and in the
        # two presses, so a harness that lifts any of them has to say whether either is
        # being offered. None of these are about a setup sow or a whole turn, and a lifted
        # function reading a global nobody declared throws rather than answering undefined.
        "var SETUP_SOW = null;",
        "function setupSowMade(){ return null; }",
        "var LIVE_TURN = null;",
        "var LIVE_END = null;",
        "function liveTurnMade(){ return null; }",
        "function chosenResolution(){ return null; }",
        _function(tmpl, "committable"), _function(tmpl, "confirmable"),
        _alloc_absent(tmpl),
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


def test_two_recordings_of_one_name_are_told_apart_by_their_scenario(gen):
    """A name is not unique, and the scenario is added only where it has to be.

    THREE BOARDS NOW ASK THE SAME QUESTION. A recording is named for the relocation asked before
    or after its sow, and three of the five ask for neither -- kogge_and_cloisters_2p,
    cloisters_loop_2p and kogge_2p all read "plain" and are three different boards. All three
    have to exist: they are the positions those scenarios were built to test, and what they offer
    differs because what their players own differs.

    SO THE SCENARIO IS ADDED WHERE A NAME WOULD BE SHOWN TWICE, TO EVERY ONE OF THEM, AND NOWHERE
    ELSE. A picker whose entries all grew a scenario would be a worse picker, and one that
    disambiguated all but the first of a group would hide which board the first was of.

    AND IT SAYS THE SCENARIO IS A BOARD. With a dot between them -- "cloisters \u00b7
    kogge_and_cloisters_2p" -- the entry read as a reach of two buildings, because the scenario is
    named after the buildings it owns and the reader was left to guess which half of the label was
    which. Two readers out of two picked it over "kogge + cloisters" and reported the Kogge routes
    as missing; they were not missing. So the name comes first and the board is parenthesised
    behind the word "on".

    Falsify: name every recording with its scenario; disambiguate all but one of a group; leave
    two of one name reading alike; put the board where it could be read as part of the name.
    """
    def rec(scenario, **kw):
        made = {"scenario": scenario}
        made.update(kw)
        return made

    one = [rec("a", start_turn_building="dormitory"), rec("b", end_turn_building="library"),
           rec("c")]
    gen.sow_labels(one)
    assert [r["label"] for r in one] == ["dormitory", "library", "plain"], (
        "a name that reads once is not left alone: %s" % [r["label"] for r in one])

    # AND THE BOARD CANNOT BE READ AS PART OF THE NAME. "plain + kogge_2p" or
    # "plain \u00b7 kogge_2p" both read as a recording of two things.
    pair = [rec("kogge_and_cloisters_2p"), rec("cloisters_loop_2p"), rec("kogge_2p")]
    gen.sow_labels(pair)
    for r in pair:
        shown = r["label"]
        assert shown.startswith("plain ("), (
            "the name is not the first thing the entry says, so the board can be read as part "
            "of it: %r" % shown)
        assert shown.endswith(")") and ("on %s" % r["scenario"]) in shown, (
            "the board is not marked as a board: %r" % shown)
        assert " + " not in shown, (
            "the entry reads as a recording of two things: %r" % shown)

    two = [rec("a", start_turn_building="dormitory"), rec("b", start_turn_building="dormitory"),
           rec("b", end_turn_building="library")]
    gen.sow_labels(two)
    assert [r["label"] for r in two] == ["dormitory (on a)", "dormitory (on b)", "library"], (
        "two recordings of one name are not told apart, or the one that reads once was dragged "
        "along with them: %s" % [r["label"] for r in two])

    # AND IT IS THE SHOWN NAME THE BUILD REFUSES COLLISIONS ON, which the build's own refusal
    # does over the real recordings; here it is only that the names come out distinct.
    found = gen.sow_offers()
    shown = [r["label"] for r in found]
    assert len(set(shown)) == len(shown), "two recordings read alike in the picker: %s" % shown
    assert all(r.get("label") for r in found), (
        "a recording reached the page with no name at all: %s" % shown)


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
    # AND IT SHARES THEIR LEFT EDGE, WHEREVER THAT IS. This read X0 while the cards opened on
    # the module's margin, which was the same number and a different claim -- and the day the row
    # moved right to make room for a building column, the line went with it and the guard did
    # not. The cards are what it follows.
    assert geo.STATUS["x"] == geo.ROW_X, (
        "the line starts at %d and the cards at %d, so they do not share a left edge"
        % (geo.STATUS["x"], geo.ROW_X))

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
var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase:"action", seat:"p1"};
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
        _function(tmpl, "stageBox"), _function(tmpl, "freeColumnWidth"),
        _function(tmpl, "fit"),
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


def test_the_served_position_puts_its_acolytes_on_duties_and_its_dummies_on_places(tmpl, gen):
    """THE BOARD KEEPS TWO KEYS AND THE ENGINE KEEPS ONE, which is where this went wrong once.

    The engine counts positions 0..8 over `board_positions` and names them -- `north`. The
    neutral groups are keyed by that name, because a dummy stands on a PLACE and `dummiesAt`
    looks its answer up by face. The acolytes are keyed by the DUTY standing there, because
    everything that draws a figure asks "who is on Clerical". The two strings are the same only
    until a deal moves a duty, and a deal moves one every game.

    KEYED BY NAME, THE BOARD DREW THE NEUTRAL GROUPS AND NOT ONE PLAYER. That was the first
    version of this and the screenshot is what caught it: six grey figures on an otherwise empty
    ring, with the seat table beside it correctly reporting two players holding ten acolytes.
    Nothing threw, nothing was logged, and every number in the payload was right.

    SO THIS DEALS A RING WHERE THE TWO KEYS DISAGREE ON PURPOSE. `clerical` is put on `north`
    and the acolytes are placed at position 1, which IS `north`: keyed by place the answer comes
    back under `north`, and keyed by duty it comes back under `clerical`. One of those is a tile
    the drawing can find.

    Falsify: key the acolytes by place; key the dummies by duty; read the deal from the sow
    instead of from the position.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    at = ["city", "north", "north_east", "east", "south_east", "south", "south_west", "west",
          "north_west"]
    # A DEAL THAT IS NOT THE IDENTITY. Clerical on north, and the duty whose name matches a face
    # nowhere -- so a key taken from the wrong one of the two cannot pass by coincidence.
    tiles = [{"position": i + 1, "position_name": at[i + 1], "duty": slug, "tithe": None}
             for i, slug in enumerate(["clerical", "produce", "ordination", "taxation",
                                       "allocation", "give_alms", "construct", "build_roads"])]
    payload = {"board_positions": at,
               "duty_tiles": tiles,
               "state": {"table_player_count": 2,
                         "active_player": "player_two",
                         "phase": "sow",
                         "acolytes": [[0, 2, 0, 0, 0, 0, 0, 0, 0],
                                      [0, 0, 1, 0, 0, 0, 0, 0, 0]],
                         "dummy_acolytes": {"total": [0, 0, 0, 1, 0, 0, 0, 0, 0]}}}
    pre = "\n".join([
        "var GEO = %s;" % json.dumps({"players": [{"id": i["id"]}
                                                  for i in gen.G.as_dict()["players"]]}),
        "var CITY_SLOT = \"city\";",
        "var SEAT_ORDINALS = %s;" % json.dumps(list(gen._SEAT_ORDINALS)),
        "var DEAL = null;",
        _function(tmpl, "dealFrom"),
        _function(tmpl, "dutyAtFace"),
        _function(tmpl, "payeeSeat"),
        tmpl[tmpl.index("var BOARD_PHASE = {"):tmpl.index("function dressState(")],
        _function(tmpl, "dressState"),
    ])
    got = _node(pre, "(function(){ DEAL = dealFrom(%s); return dressState(%s); })()"
                % (json.dumps(payload), json.dumps(payload)))

    assert got["occupancy"] == {"clerical": ["p1", "p1"], "produce": ["p2"]}, (
        "the acolytes are not keyed by the duty standing on their tile, so nothing that draws a "
        "figure can find them: %s" % got["occupancy"])
    assert got["dummies"] == {"east": 1}, (
        "the neutral groups are not keyed by the place they stand on, which is what dummiesAt "
        "looks them up by: %s" % got["dummies"])
    assert got["players"] == 2, "the table is not the one the position says"
    # `asked` AND NOT `seat`, which is the same fact under a truer name. It was whose turn it is;
    # it is now whose question it is, and the two differ between turns -- see the guard above,
    # which is where that difference is measured. This payload is a sow, so they agree.
    assert got["asked"] == 1, (
        "whose turn it is did not survive the engine's spelling: %r" % got["asked"])

    # AND THE DRAWING ASKS THE SERVED PLACEMENT, NOT THE SEEDED ONE. dummiesAt falls back to the
    # rules' opening arrangement for a table of that size, which is right for a page with no game
    # behind it and wrong for every game that has taken a turn. Measured here rather than
    # reasoned from: dropping the preference left every guard in this file green, because every
    # other sandbox sets LIVE_DUMMIES to null and asks about the fallback.
    seeded = gen.dummy_seed()["2"]
    moved = {"north_west": 1}
    assert not seeded.get("north_west"), (
        "the seeded two-player arrangement already holds north_west, so this proves nothing")
    live = "\n".join([
        "var DEAL = dealFrom(%s);" % json.dumps(payload),
        _function(tmpl, "dealFrom"),
        _function(tmpl, "dutyAtFace"),
        _function(tmpl, "faceOfDuty"),
        "var DUMMY = %s;" % json.dumps(gen.dummy_seed()),
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, players: 2};",
        "var LIVE_DUMMIES = %s;" % json.dumps(moved),
        _function(tmpl, "dummiesAt"),
    ])
    where = _node(live, "({onNorthWest: dummiesAt(dutyAtFace(\"north_west\")), "
                        "onNorth: dummiesAt(dutyAtFace(\"north\"))})")
    assert where["onNorthWest"] == 1, (
        "a served game's neutral groups are not what the ring draws, so the board shows the "
        "rules' opening placement over a game that has moved on from it")
    assert where["onNorth"] == 0, (
        "the seeded arrangement is still showing through beside the served one: %s" % where)


def test_the_served_board_deals_from_the_position_before_it_keys_anything_to_it(tmpl):
    """THE ORDER IS THE WHOLE OF IT, and getting it wrong is silent.

    dressState keys every acolyte by the duty standing on its tile, and the duty standing on a
    tile is DEAL. DEAL is the inlined recording's until the served position replaces it -- so
    dressing before dealing keys the game's acolytes against another game's ring. Every figure
    lands on a tile that exists, the board looks entirely plausible, and it is wrong.

    AND THE DEAL COMES FROM THE POSITION, NOT FROM THE SOW. Which duty sits where is dealt at
    setup and is a fact about the game; a position that is not at a sow has no tree to read it
    from at all. Dealing from both would be two spellings of one fact, which agree until they
    do not.

    Falsify: deal after dressing; deal from the sow tree; deal twice.
    """
    # IT LIVES IN takeThePosition NOW, which is the same body under a name. It was inline in
    # findTheGame while a position was taken exactly once; a decision sent from the board is a
    # new position, so the body that applies one had to become callable again.
    found = _code(_function(tmpl, "takeThePosition"))
    deal = found.index("DEAL = dealFrom(")
    dress = found.index("dressState(")
    assert deal < dress, (
        "the board is dressed before it is dealt, so the position's acolytes are keyed against "
        "the recording's ring:\n%s" % found)
    assert found.count("DEAL = dealFrom(") == 1, (
        "the board is dealt more than once while it goes live, so two lines own one fact:\n%s"
        % found)
    assert "dealFrom(SOW)" not in found, (
        "the deal is read from the sow tree, which a position that is not at a sow has not got")
    # AND IT IS CALLED FROM BOTH PLACES A POSITION ARRIVES. Once when the page opens, and once
    # per decision the board sends -- a redraw from a stale position would show the game as it
    # was before the press, which is the failure this split exists to prevent.
    whole = _code(tmpl)
    assert whole.count("takeThePosition(got)") >= 1, (
        "nothing applies a position, so the board draws whatever it last had")
    sending = _code(_function(tmpl, "sendDecision"))
    assert "findTheGame(" in sending, (
        "a decision does not ask for the position it produced, so the board would redraw the "
        "one it pressed from:\n%s" % sending)


def test_every_phase_the_engine_has_is_one_the_strip_can_account_for(tmpl):
    """A phase added to the engine arrives here as a question rather than as a blank board.

    THE STRIP DESCRIBES A TURN -- sow, then act -- and the engine has five phases, two of which
    are not part of one. BOARD_PHASE is where that is written down: a chip for the three that are
    a turn, and null for the two that are not. What this guards is COVERAGE. A phase the table
    has never heard of lights no chip and says "waiting on the game: <name>", which is honest and
    is not a board anybody wants to meet.

    READ AS TEXT, for the reason the sow's vocabulary is: this lane runs on whatever Python a
    laptop has and the engine wants 3.12. The enum is the one spelling, and this is one of three
    readers of it.

    Falsify: add a phase to the engine and not to the table; drop one from the table.
    """
    enums = (ROOT / "pilgrim" / "model" / "enums.py").read_text(encoding="utf-8")
    block = enums[enums.index("class TurnPhase(Enum):"):]
    block = block[:block.index("\n    @classmethod")]
    engine = set(re.findall(r'^    [A-Z_]+ = "([a-z_]+)"$', block, re.M))
    assert len(engine) >= 5, "the engine's phases were not read: %s" % sorted(engine)

    table = _code(tmpl[tmpl.index("var BOARD_PHASE = {"):])
    table = table[:table.index("};") + 2]
    named = set(re.findall(r"^  ([a-z_]+):", table, re.M))
    assert engine <= named, (
        "the engine has %s and the strip accounts for %s -- the board would meet a phase it "
        "cannot name and say so on the line, which is honest and is not a board anybody wants"
        % (sorted(engine), sorted(engine - named)))

    # AND THE TWO THAT ARE NOT A TURN LIGHT NOTHING. The engine says so itself where the phase is
    # declared: the player who answers is not the player whose turn just ended.
    assert re.search(r"^  start_player_selection: null,?$", table, re.M), (
        "naming the start player lights a chip, so the strip says a turn is happening when the "
        "engine is between two of them:\n%s" % table)
    assert re.search(r"^  start_player_confession: null,?$", table, re.M), (
        "the Confession Box question lights a chip:\n%s" % table)
    # AND A SOW IS A SOW whichever of the two the engine calls it.
    assert re.search(r'^  setup_sow: "sow",?$', table, re.M), (
        "the setup sow does not light Sowing, which is the phase it is:\n%s" % table)
    assert re.search(r'^  duty: "action",?$', table, re.M), (
        "the duty phase does not light Action:\n%s" % table)

    # AND EVERY PHASE THAT LIGHTS NOTHING HAS SOMETHING TO SAY. A blank strip over a blank line
    # is indistinguishable from the page having broken.
    lines = _code(tmpl[tmpl.index("var BETWEEN_LINE = {"):])
    lines = lines[:lines.index("};") + 2]
    for name in re.findall(r"^  ([a-z_]+): null,?$", table, re.M):
        assert re.search(r"^  %s: " % name, lines, re.M), (
            "%s lights no chip and has no line either, so the board would stand empty with "
            "nothing saying what it is waiting for" % name)


def test_between_turns_the_board_asks_whoever_the_engine_is_asking(tmpl, gen):
    """WHOSE QUESTION IT IS, which between turns is not whose turn it was.

    The active player at the end of a round is whoever just finished. The marker holder is the
    one with a question in front of them, and they are different players about as often as they
    are the same -- the marker decides who DECIDES, and the player it names may be neither of the
    two the last turn involved. A board showing one player while the line asks another to choose
    is the kind of wrong that reads as the board being broken.

    Falsify: read the active player between turns; light a chip for a phase that is not a turn;
    drop the chair from the line.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    at = ["city", "north", "north_east", "east", "south_east", "south", "south_west", "west",
          "north_west"]
    tiles = [{"position": i + 1, "position_name": at[i + 1], "duty": slug, "tithe": None}
             for i, slug in enumerate(["clerical", "produce", "ordination", "taxation",
                                       "allocation", "give_alms", "construct", "build_roads"])]

    def payload(phase, active, marker, setup=None):
        state = {"table_player_count": 3, "phase": phase, "active_player": active,
                 "first_player_marker": marker,
                 "acolytes": [[0] * 9, [0] * 9, [0] * 9],
                 "dummy_acolytes": {"total": [0] * 9}}
        # THE SETUP BLOCK IS WRITTEN ONLY WHEN THE CASE IS ABOUT IT, so every other case
        # here also measures what the board does with a payload that carries none -- which
        # is every recording it draws when it is opened with no game behind it.
        if setup is not None:
            state["setup"] = setup
        return {"board_positions": at, "duty_tiles": tiles, "state": state}

    pre = "\n".join([
        "var GEO = %s;" % json.dumps({"players": [{"id": i["id"]}
                                                  for i in gen.G.as_dict()["players"]]}),
        "var CITY_SLOT = \"city\";",
        "var SEAT_ORDINALS = %s;" % json.dumps(list(gen._SEAT_ORDINALS)),
        "var DEAL = null;",
        _function(tmpl, "dealFrom"),
        _function(tmpl, "dutyAtFace"),
        _function(tmpl, "payeeSeat"),
        tmpl[tmpl.index("var BOARD_PHASE = {"):tmpl.index("function dressState(")],
        _function(tmpl, "dressState"),
    ])

    def ask(phase, active, marker, setup=None):
        body = json.dumps(payload(phase, active, marker, setup))
        return _node(pre, "(function(){ DEAL = dealFrom(%s); return dressState(%s); })()"
                     % (body, body))

    # BETWEEN TURNS: the engine is asking player three, and player two began the round that
    # is ending -- so the marker is player two's and is NOT who the question is for.
    between = ask("start_player_selection", "player_three", "player_two")
    assert between["boardPhase"] is None, (
        "naming the start player lights a chip: %r" % between["boardPhase"])
    assert between["betweenLine"] == "startPlayer", (
        "the board has no line for the question it is waiting on: %s" % between)
    # THE SEAT ASKED IS THE ENGINE'S `active_player`, which is what it sets at every award.
    #
    # THIS USED TO READ THE MARKER, and that worked only while the marker was written to
    # whoever won the choice. The marker is the thing in front of the player going FIRST,
    # so reading it here names the player who began the LAST round -- and at a game just
    # dealt there is no marker to read at all, which is the position the board opens on.
    assert between["asked"] == 2, (
        "the board asks seat %r, and the engine is asking player three -- so it would show "
        "one player's board while the line asks a different one to choose" % between["asked"])
    # AND THE MARKER BEING ABSENT CHANGES NOTHING, because it was never the answer.
    opening = ask("start_player_selection", "player_three", None)
    assert opening["asked"] == 2, (
        "a board with no marker on the table cannot say who is being asked: %r"
        % opening["asked"])

    # AND DURING A TURN IT IS THE ACTIVE PLAYER, marker or no marker.
    during = ask("sow", "player_three", "player_two")
    assert during["boardPhase"] == "sow", "a sow does not light Sowing: %r" % during["boardPhase"]
    assert during["betweenLine"] is None, "a sow has a between-turns line: %s" % during
    assert during["asked"] == 2, (
        "the board is not showing the player whose turn it is: %r" % during["asked"])
    assert ask("setup_sow", "player_one", "player_two")["boardPhase"] == "sow"
    assert ask("duty", "player_one", "player_two")["boardPhase"] == "action"

    # AND A PHASE NOBODY HAS HEARD OF LIGHTS NOTHING rather than guessing at one.
    unknown = ask("harvest", "player_one", "player_two")
    assert unknown["boardPhase"] is None, (
        "a phase this board has never heard of lights a chip, so the board claims to know where "
        "the game is when it does not: %r" % unknown["boardPhase"])
    assert unknown["betweenLine"] is None, "an unknown phase was given a line it has not got"

    # ---- AND WHETHER THE GAME HAS BEGUN AT ALL, WHICH IS A PAIR AND NOT A PHASE.
    #
    # Both phases of the opening happen again later: `start_player_selection` is every round
    # boundary, and `setup_sow` is a sow as far as the strip is concerned. So the board reads
    # the engine's own pair -- a setup sow is required, and not every seat has taken one --
    # rather than inferring the opening from a phase or from a null start player.
    opening = {"setup_sow_required": True, "setup_sow_complete": False,
               "setup_sow_completed_by": []}
    done = {"setup_sow_required": True, "setup_sow_complete": True,
            "setup_sow_completed_by": ["player_one", "player_two", "player_three"]}
    assert ask("start_player_selection", "player_one", "player_one", opening)["setup"] is True, (
        "the board does not know that a game just dealt is still being set up")
    # AND STILL AFTER SOMEBODY HAS BEEN NAMED, which is the case a null start player gets
    # wrong: it is true for exactly the first of these states, with a sow per seat to come.
    assert ask("setup_sow", "player_two", "player_one", opening)["setup"] is True, (
        "the board stops saying Setup the moment a start player is named, with every setup "
        "sow still ahead of it")
    assert ask("sow", "player_one", "player_one", done)["setup"] is False, (
        "the board still says Setup once every seat has sown and the first real turn is open")
    assert ask("sow", "player_one", "player_one",
               {"setup_sow_required": False, "setup_sow_complete": False,
                "setup_sow_completed_by": []})["setup"] is False, (
        "a game that needs no setup sow reads as one whose setup never finished")
    assert ask("sow", "player_one", "player_one")["setup"] is False, (
        "a payload with no setup block at all reads as a game still being set up")


def test_the_line_carries_the_question_when_no_chip_is_lit(tmpl, gen):
    """The strip is about a turn, so between two of them the sentence is all there is.

    A BLANK STRIP OVER A BLANK LINE IS A BROKEN PAGE, as far as anybody looking at it can tell.
    The one state where no chip lights is also the one state where the board most needs to say
    something, because what it is waiting for is a press nobody has been told to make.

    AND IT NAMES THE CHAIR, for the reason the whole phase exists: the player who must answer is
    not the player whose turn just ended. "Choose who begins" with no name on it is an
    instruction to whoever happens to be looking.

    Falsify: drop the chair; drop the phrase; return an empty line for a phase with no chip.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    said = gen.G.as_dict()["lines"]
    assert "startPlayer" in said and "confession" in said, (
        "geometry has no wording for the phases that light no chip: %s" % sorted(said))
    for key in ("startPlayer", "confession"):
        assert "%s" not in said[key] and "Player" not in said[key], (
            "%r carries a player's name, and which player is asked is a fact of the position "
            "that geometry has never known: %r" % (key, said[key]))

    pre = "\n".join([
        "var GEO = %s;" % json.dumps({"players": [{"id": i["id"], "label": i["label"]}
                                                  for i in gen.G.as_dict()["players"]],
                                      "lines": said, "phases": gen.G.as_dict()["phases"],
                                      "sowPhase": gen.G.as_dict()["sowPhase"],
                                      "livePhase": gen.G.as_dict()["livePhase"]}),
        # THE LINE HAS FOUR ANSWERS BEFORE IT REACHES THIS ONE -- a running walk, a declared
        # tithe, the sow's opening and the end of a turn -- and each is stubbed into the state
        # that does not claim the question, so what is measured is the clause under test.
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: null, lifted: true, resolved: false, slot: null, tithe: null};",
        "var BETWEEN = null;",
        "var WALK = {at: null};",
        "var TITHE_SLOT = \"tithe\";",
        "function askedIn(){ return null; }",
        "function sowNode(){ return {}; }",
        "function sowLine(){ return \"a walk is running\"; }",
        "function titheName(x){ return x; }",
        "function anythingHireable(){ return false; }",
        "function endTurnLine(){ return \"\"; }",
        # THE SOW AND THE TURN BOTH ANSWER BEFORE THE PHASE DOES, in phaseLine and in the
        # two presses, so a harness that lifts any of them has to say whether either is
        # being offered. None of these are about a setup sow or a whole turn, and a lifted
        # function reading a global nobody declared throws rather than answering undefined.
        "var SETUP_SOW = null;",
        "function setupSowMade(){ return null; }",
        "var LIVE_TURN = null;",
        "var LIVE_END = null;",
        "function liveTurnMade(){ return null; }",
        "function chosenResolution(){ return null; }",
        _still_to_choose_quiet(tmpl),
        _function(tmpl, "phaseLine"),
        _alloc_absent(tmpl),
    ])
    shown = _node(pre, "(function(){ BETWEEN = {phase: \"start_player_selection\", "
                       "line: \"startPlayer\", seat: 1}; return phaseLine(); })()")
    assert "Player 2" in shown, (
        "the line does not name the chair being asked, so it is an instruction to whoever "
        "happens to be looking: %r" % shown)
    assert said["startPlayer"] in shown, "the line does not carry the question: %r" % shown

    # AND A PHASE WITH NO WORDING SAYS SO rather than leaving the board silent.
    lost = _node(pre, "(function(){ BETWEEN = {phase: \"harvest\", line: null, seat: 0}; "
                      "return phaseLine(); })()")
    assert "harvest" in lost, (
        "a phase with no line of its own leaves the board saying nothing at all: %r" % lost)


def test_the_opening_is_named_in_front_of_the_line_until_the_first_turn(tmpl, gen):
    """THE SENTENCE SAYS WHICH GAME IT IS ASKING ABOUT, while there is not a round yet.

    "Player 1 -- choose who begins the round" is the same words at the opening of a game and
    at every round boundary after it, and the only other thing on screen that could tell the
    two apart was the round number -- which reads 1 for the whole of the opening. So the
    board asked its very first question in words indistinguishable from its hundredth.

    AND THE CHAIR IS NAMED ONCE. phaseLine already puts it in front of a question no chip is
    lit for, so a prefix that named it again would read "Player 1 -- Player 1 -- choose who
    begins". Where a chip IS lit the line is an instruction with no name on it, and during
    the opening the name is the point: the seats sow one after another and the board swaps
    to each of theirs as they do, with nothing until now saying whose it was.

    Falsify: drop the prefix; put it on a game under way; name the chair twice; name none at
    a setup sow; return the prefix without the line.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    said = gen.G.as_dict()["lines"]
    word = said["setup"]
    assert word and "Player" not in word and "%s" not in word, (
        "the opening's word carries a chair or a placeholder, and which seat is asked is a "
        "fact of the position that geometry has never known: %r" % word)

    pre = "\n".join([
        "var GEO = %s;" % json.dumps({"players": [{"id": i["id"], "label": i["label"]}
                                                  for i in gen.G.as_dict()["players"]],
                                      "lines": said, "phases": gen.G.as_dict()["phases"],
                                      "sowPhase": gen.G.as_dict()["sowPhase"],
                                      "livePhase": gen.G.as_dict()["livePhase"]}),
        # THE FOUR ANSWERS phaseLine REACHES FIRST are stubbed out of the way, exactly as
        # they are where the question-carrying clause is measured: what is under test here
        # is the wrapper around whatever phaseLine decided.
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: null, lifted: false, resolved: false, slot: null, tithe: null};",
        "var BETWEEN = null;",
        "var SETUP = null;",
        "var WALK = {at: null};",
        "var TITHE_SLOT = \"tithe\";",
        "function askedIn(){ return null; }",
        "function sowNode(){ return {}; }",
        "function sowLine(){ return \"a walk is running\"; }",
        "function titheName(x){ return x; }",
        "function anythingHireable(){ return false; }",
        "function endTurnLine(){ return \"\"; }",
        # THE SOW AND THE TURN BOTH ANSWER BEFORE THE PHASE DOES, in phaseLine and in the
        # two presses, so a harness that lifts any of them has to say whether either is
        # being offered. None of these are about a setup sow or a whole turn, and a lifted
        # function reading a global nobody declared throws rather than answering undefined.
        "var SETUP_SOW = null;",
        "function setupSowMade(){ return null; }",
        "var LIVE_TURN = null;",
        "var LIVE_END = null;",
        "function liveTurnMade(){ return null; }",
        "function chosenResolution(){ return null; }",
        _still_to_choose_quiet(tmpl),
        _function(tmpl, "phaseLine"),
        _alloc_absent(tmpl),
        _function(tmpl, "statusLine"),
    ])

    def ask(js):
        return _node(pre, "(function(){ %s return statusLine(); })()" % js)

    naming = ("BETWEEN = {phase: \"start_player_selection\", line: \"startPlayer\", "
              "seat: 0}; S.phase = null; ")
    opening = ask(naming + "SETUP = {seat: 0};")
    assert opening.startswith(word + " \u00b7 "), (
        "the opening is not named in front of the line: %r" % opening)
    assert said["startPlayer"] in opening, (
        "the prefix arrived and the question it belongs to did not: %r" % opening)
    assert opening.count("Player 1") == 1, (
        "the chair is named twice, because phaseLine already names it when no chip is lit: "
        "%r" % opening)

    # THE SAME QUESTION AT A ROUND BOUNDARY IS NOT THE OPENING, and says so by not saying it.
    boundary = ask(naming + "SETUP = null;")
    assert word not in boundary, "a round boundary is announced as the opening: %r" % boundary
    assert said["startPlayer"] in boundary and "Player 1" in boundary, (
        "the round-boundary line lost the chair or the question: %r" % boundary)

    # AND A SETUP SOW LIGHTS A CHIP, so its line is an instruction with nobody in it and the
    # chair is this prefix's to name. Seat two, so a prefix hard-coded to the first chair
    # cannot pass.
    sowing = ask("S.phase = GEO.sowPhase; SETUP = {seat: 1};")
    assert sowing.startswith(word + " \u00b7 Player 2 \u2014 "), (
        "a setup sow does not say whose sow it is: %r" % sowing)
    assert said["sowOpen"] in sowing, "the sow's own instruction has gone: %r" % sowing

    # AND A SOW IN A GAME UNDER WAY IS THE INSTRUCTION AND NOTHING ELSE.
    live = ask("S.phase = GEO.sowPhase; SETUP = null;")
    assert live == said["sowOpen"], "a sow in round 9 is dressed as the opening: %r" % live


def test_a_served_board_crosses_only_inside_a_turn_it_is_assembling(tmpl, gen):
    """THE ENGINE LEAVES A PHASE WHEN A DECISION IS SENT TO IT, and this page is not the engine.

    The turn machinery was written for the recordings, where the page IS the game: the last
    acolyte lands, the sow is over, and nothing but the board is going to say so. Over a served
    position the same line is a second rules engine.

    REPORTED FROM A SETUP SOW, which is where it shows plainest. Placing the fifth acolyte by
    hand lit Action, put "Select a Duty Action where your Acolytes stand, or take a Tithe" on the
    line and brought the action film up on the tile they had just landed on -- three claims about
    a phase the engine does not reach until every seat has had its setup sow, over a server that
    had been told nothing and would have wiped the sow on the next read.

    AND THE SOW ITSELF IS NOT REFUSED. The acolytes still move and the board still redraws; what
    stops is the claim that the game went with them.

    BUT ONE CROSSING IS STILL THE BOARD'S, and the rule is narrower than it first looked.
    The engine's `sow` phase is a WHOLE TURN -- a FullTurnAction carries the sow, the tile
    being resolved and what that duty does, and the engine stays in `sow` until the lot
    arrives as one decision. So while the board is assembling such a turn its two chips are
    a finer view of one engine phase, and moving between them claims nothing. A setup sow
    has no turn to assemble, which is why that crossing was a lie and this one is not.

    Falsify: cross while served with no turn to assemble; refuse to cross inside one;
    refuse the redraw along with the crossing; walk a served board back into Sowing from
    the Action the engine lit; stop a recorded board crossing at all.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = gen.G.as_dict()
    sowing, action = geo["sowPhase"], geo["livePhase"]
    pre = "\n".join([
        "var GEO = %s;" % json.dumps({"sowPhase": sowing, "livePhase": action}),
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: null, lifted: true, resolved: true, hand: []};",
        # THE TWO THE RULE READS: whether a game is behind the page at all, and whether a
        # whole turn is being put together on it.
        "var SERVED = false;",
        "var LIVE_TURN = null;",
        "var DREW = 0;",
        "function sowDraw(){ DREW++; }",
        # THE RECORDING'S OWN QUESTION, answered "nothing to decline" so that what is measured
        # is the phase move and not the branch in front of it.
        "function declineReturn(){ return false; }",
        "function setWalk(){}",
        "function offersFrom(){}",
        _function(tmpl, "boardMayMoveThePhase"),
        _function(tmpl, "crossToAction"),
        _function(tmpl, "endTurn"),
    ])

    def ask(js):
        return _node(pre, "(function(){ %s })()" % js)

    # ---- A PAGE WITH NO GAME BEHIND IT IS THE GAME, and crosses exactly as it always has.
    loose = ask("S.phase = GEO.sowPhase; crossToAction();"
                " return {phase: S.phase, drew: DREW};")
    assert loose["phase"] == action, (
        "a board drawing its recordings no longer crosses into Action when the sow finishes "
        "itself, so the recorded boards have lost their only way out of Sowing: %r"
        % loose["phase"])
    assert loose["drew"] == 1, "the crossing no longer redraws: %s" % loose

    # ---- AND A SERVED ONE DOES NOT, because the server has not been told anything.
    served = ask("SERVED = true; S.phase = GEO.sowPhase; crossToAction();"
                 " return {phase: S.phase, drew: DREW};")
    assert served["phase"] == sowing, (
        "a served board with no turn to assemble crossed into Action by itself, so the "
        "strip, the line and the film all describe a phase the engine has not reached: %r"
        % served["phase"])

    # ---- AND INSIDE A TURN IT IS ASSEMBLING, IT DOES. Sowing and Action are two halves of
    # the engine's one `sow` phase there, so crossing between them says nothing about where
    # the game is -- and refusing would strand the player in Sowing with the duty still to
    # choose and nothing asking for it.
    inside = ask("SERVED = true; LIVE_TURN = [{id: 'turn:x'}];"
                 " S.phase = GEO.sowPhase; crossToAction();"
                 " return {phase: S.phase, drew: DREW};")
    assert inside["phase"] == action, (
        "a served board will not cross into Action while it is assembling a whole turn, so "
        "the sow ends with the duty still to choose and nothing asking for it: %r"
        % inside["phase"])
    assert served["drew"] == 1, (
        "refusing the crossing lost the redraw with it, and the redraw is a change to the board "
        "that has nothing to do with the phase: %s" % served)

    # ---- AND THE OTHER BOUNDARY, WHICH A SERVED BOARD REALLY DOES REACH. `duty` is a phase the
    # engine stops in, so Action is lit there honestly -- and a confirm pressed under it used to
    # walk the board back into Sowing while the server still had that seat choosing.
    back = ask("SERVED = true; S.phase = GEO.livePhase; endTurn();"
               " return {phase: S.phase, lifted: S.lifted};")
    assert back["phase"] == action, (
        "a confirm on a served board ended the turn into Sowing by itself: %r" % back["phase"])
    kept = ask("S.phase = GEO.livePhase; endTurn(); return {phase: S.phase};")
    assert kept["phase"] == sowing, (
        "a recorded board no longer ends its turn into Sowing: %r" % kept["phase"])


def _setup_offers(**kinds):
    """The six setup sows an opening position offers, in the shape /actions.json hands over."""
    routes = kinds.pop("routes", [[1, 2, 3, 4, 5], [1, 2, 3, 0, 1], [5, 6, 7, 8, 1]])
    # AND SOMETHING THAT IS NOT ONE, because the engine's list is not all setup sows even
    # here -- and a board that read every legal action as a route would walk a sow out of
    # whatever happened to be first in it.
    other = {"decision_id": "start_player_selection:player_two",
             "type": "StartPlayerSelectionAction",
             "fields": {"chosen_start_player": 1, "origin": 7, "route": [7, 7, 7]}}
    return {"token": "abc123", "action": [other] + [
        {"decision_id": "setup_sow:sow:0:" + "->".join(str(p) for p in r),
         "type": "SetupSowAction",
         "fields": {"origin": 0, "route": r, "action_type": "setup_sow"}}
        for r in routes]}


def test_the_setup_sow_is_the_engines_offers_and_the_hand_may_not_wander(tmpl, gen):
    """THE BY-HAND SOW PUT PEOPLE DOWN ANYWHERE, and was right to while nothing had told it.

    Its own note said so: with no recording the page knows nothing about where a sow may go, so
    it does not get to refuse a tile either. `/actions.json` tells it. A setup sow arrives as
    `{origin, route}` and there are six of them, so the board refuses what the engine did not
    offer -- from the engine's list, not from a rule written on the page.

    AND THE SECOND LIFT IS WHAT THIS WAS WRITTEN FOR. A seat sows once at setup and the engine
    will not take another, but the by-hand sow had nothing to stop one: reported from the board
    as player one picking their Acolytes back up and carrying on after their setup sow was made,
    while the seat after them waited for a decision that was never sent.

    Falsify: take a tile no offer names; take a second lift; lift from somewhere that is not an
    origin; call a walk made before its route is run out; match an offer on a prefix it does not
    have.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    pre = "\n".join([
        "var LEGAL = %s;" % json.dumps(_setup_offers()),
        "var SETUP_SOW = null, SETUP_WALK = [];",
        "var CITY_SLOT = \"city\";",
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, hand: [], lifted: false, seat: 'p1', offers: {},"
        " occupancy: {city: ['p1','p1','p1','p1','p1'], tile4: ['p1']}};",
        # THE TWO THAT MAP A POSITION TO A TILE, stubbed to the identity so what is measured is
        # which POSITIONS the offers allow, not the deal that happens to be on the wheel.
        "function sowSlug(pos){ return 'tile' + pos; }",
        "function sowPos(slug){ return slug === CITY_SLOT ? 0 : Number(String(slug).slice(4)); }",
        "function sfx(){} function sfxWake(){} function sowDraw(){} function sowStopRun(){}",
        "function lessMotion(){ return true; }",
        "var SOWTOKEN = 0, SOWRUN = null, SOW_STEP_MS = 1;",
        _function(tmpl, "liftFrom"),
        _function(tmpl, "dropAt"),
        _function(tmpl, "setupSowOffers"),
        _function(tmpl, "setupStillOffered"),
        _function(tmpl, "setupNext"),
        _function(tmpl, "setupSowMade"),
        _function(tmpl, "setupOffers"),
        _function(tmpl, "setupPlace"),
        _function(tmpl, "setupRunOn"),
        _function(tmpl, "setupSowClick"),
        "SETUP_SOW = setupSowOffers();",
    ])

    def ask(js):
        return _node(pre, "(function(){ %s })()" % js)

    # ---- THE OFFERS ARE READ, AND THE CITY IS WHERE THEY START.
    start = ask("return {routes: SETUP_SOW.routes.length, origins: SETUP_SOW.origins,"
                " next: setupNext(), made: setupSowMade()};")
    assert start["routes"] == 3, "the offers were not read off the legal list: %s" % start
    assert start["origins"] == [0], (
        "the board lifts from somewhere the offers do not name: %s" % start["origins"])
    assert sorted(start["next"]) == [1, 5], (
        "the first step is not the set of first steps the offers allow: %s" % start["next"])
    assert start["made"] is None, (
        "a sow with nothing placed reads as one the engine would accept")

    # ---- A LIFT FROM A TILE NO OFFER NAMES IS REFUSED, and there is somebody standing on
    # it, so what refuses it is the origin test rather than an empty tile.
    wrong_lift = ask("var took = setupSowClick('tile4');"
                     " return {took: took, hand: S.hand.length,"
                     "         left: S.occupancy.tile4.length, lifted: S.lifted};")
    assert wrong_lift["took"] is False, (
        "the board lifted from a tile that is not an origin of any offer")
    assert wrong_lift["hand"] == 0 and wrong_lift["left"] == 1, (
        "the refused lift still took somebody off the board: %s" % wrong_lift)
    assert wrong_lift["lifted"] is False, (
        "a refused lift still counted as this seat having sown")

    # ---- THE WALK NARROWS WITH EVERY PLACEMENT.
    walked = ask("setupSowClick(CITY_SLOT);"
                 " var lifted = {hand: S.hand.length, next: setupNext()};"
                 " var wrong = setupSowClick('tile4');"
                 " setupSowClick('tile1');"
                 " return {lifted: lifted, wrong: wrong, walk: SETUP_WALK,"
                 "         next: setupNext(), hand: S.hand.length};")
    assert walked["lifted"]["hand"] == 5, (
        "lifting the City did not take the seat's Acolytes: %s" % walked["lifted"])
    assert walked["wrong"] is False, (
        "a placement was taken on a tile none of the offers allow next")
    # AND THE FORCED STEPS WENT WITH IT. From position 1 every offer runs 1,2,3 before it
    # branches, so one click is one click and the board takes the rest.
    assert walked["walk"][:3] == [1, 2, 3], (
        "the walk did not follow the only route the offers left: %s" % walked["walk"])
    assert sorted(walked["next"]) == [0, 4], (
        "the walk did not stop where the offers actually branch: %s" % walked["next"])

    # ---- AND A SOW THAT IS RUN OUT IS ONE OF THE ENGINE'S, by its own id.
    made = ask("setupSowClick(CITY_SLOT); setupSowClick('tile1'); setupSowClick('tile4');"
               " return {made: setupSowMade(), walk: SETUP_WALK, hand: S.hand.length,"
               "         lit: Object.keys(S.offers)};")
    assert made["walk"] == [1, 2, 3, 4, 5], "the walk is not the offer's route: %s" % made["walk"]
    assert made["made"]["id"] == "setup_sow:sow:0:1->2->3->4->5", (
        "the walk did not become the offer it ran out into: %s" % made["made"])
    assert made["lit"] == [], (
        "tiles are still lit once the sow is made, so the board is asking a question that has "
        "no answer left: %s" % made["lit"])

    # ---- THE SECOND LIFT, WHICH IS THE REPORTED FAULT.
    again = ask("setupSowClick(CITY_SLOT); setupSowClick('tile1'); setupSowClick('tile4');"
                " S.occupancy.city = ['p1'];"
                " var took = setupSowClick(CITY_SLOT);"
                " return {took: took, hand: S.hand.length, walk: SETUP_WALK,"
                "         city: S.occupancy.city.length};")
    assert again["took"] is False, (
        "the seat picked its Acolytes back up after its setup sow was made, so it can sow twice "
        "over a position the engine has not moved")
    assert again["hand"] == 0 and again["walk"] == [1, 2, 3, 4, 5], (
        "the refused lift still changed the board: %s" % again)
    assert again["city"] == 1, (
        "the second lift emptied the City, so it was refused by the arithmetic and not by "
        "the rule: %s" % again)


def test_a_made_setup_sow_asks_for_the_press_and_the_press_sends_it(tmpl, gen):
    """A SETUP SOW IS SENT, NOT CROSSED, because the engine is what moves next.

    Every other sow on this board ends at a boundary the page may walk over by itself. This one
    ends at a decision: the engine holds the position, the seat after this one is waiting on it,
    and nothing moves until the decision arrives.

    AND THE LINE ASKS FOR THE PRESS FIRST. "Pick up Acolytes and Sow" under a sow already walked
    is an instruction to do the one thing the engine will refuse.

    Falsify: offer the press before the sow is made; cross instead of sending; send something
    that is not the offer the walk became; leave the line on the sow's opening instruction.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    said = gen.G.as_dict()["lines"]
    assert said.get("setupSowConfirm"), "geometry has no wording for the setup sow's press"

    pre = "\n".join([
        "var GEO = %s;" % json.dumps({"lines": said, "phases": gen.G.as_dict()["phases"],
                                      "sowPhase": gen.G.as_dict()["sowPhase"],
                                      "livePhase": gen.G.as_dict()["livePhase"],
                                      "players": [{"id": i["id"], "label": i["label"]}
                                                  for i in gen.G.as_dict()["players"]]}),
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: GEO.sowPhase, hand: [], lifted: false, resolved: false,"
        " slot: null, tithe: null};",
        "var SETUP = null, BETWEEN = null, WALK = {at: null};",
        # A WHOLE TURN IS THE OTHER THING THESE THREE ASK ABOUT, and this guard is about a
        # setup sow, which is a position that offers no turn at all.
        "var LIVE_TURN = null;",
        "var LIVE_END = null;",
        "function liveTurnMade(){ return null; }",
        "function chosenResolution(){ return null; }",
        "var TITHE_SLOT = 'tithe';",
        "var MADE = null;",
        "function setupSowMade(){ return MADE; }",
        "var SENT = [];",
        "function sendDecision(kind, id){ SENT.push({kind: kind, id: id}); }",
        "function sowRefusable(){ return false; }",
        "function declineReturn(){ return false; } function declineSkip(){}",
        "function sowFinishedItself(){ return false; } function crossToAction(){ return 'crossed'; }",
        "function commitTurn(){ return 'committed'; } function endTurn(){ return 'ended'; }",
        "function committable(){ return false; } function sowDraw(){}",
        "function askedIn(){ return null; } function sowNode(){ return {}; }",
        "function sowLine(){ return 'a walk is running'; } function titheName(x){ return x; }",
        "function anythingHireable(){ return false; } function endTurnLine(){ return ''; }",
        "var SETUP_SOW = null;",
        _function(tmpl, "confirmable"),
        _still_to_choose_quiet(tmpl),
        _function(tmpl, "phaseLine"),
        _alloc_absent(tmpl),
        _function(tmpl, "advancePhase"),
    ])

    def ask(js):
        return _node(pre, "(function(){ %s })()" % js)

    # ---- BEFORE THE SOW IS MADE there is nothing to confirm, and the line says what to do.
    before = ask("SETUP_SOW = {routes: []}; MADE = null;"
                 " return {press: confirmable(), line: phaseLine()};")
    assert before["press"] is False, (
        "the press is offered during a setup sow that has not been made, at a moment with "
        "nothing whatever to confirm")
    assert before["line"] == said["sowOpen"], (
        "the line is not the sow's own instruction before one is made: %r" % before["line"])

    # ---- ONCE IT IS MADE the line asks for the press and the press is there.
    after = ask("SETUP_SOW = {routes: []}; MADE = {id: 'setup_sow:sow:0:1->2->3->4->5'};"
                " return {press: confirmable(), line: phaseLine()};")
    assert after["press"] is True, "a made setup sow cannot be confirmed"
    assert after["line"] == said["setupSowConfirm"], (
        "a made setup sow still reads as one still to be made: %r" % after["line"])

    # ---- AND THE PRESS SENDS THE OFFER THE WALK BECAME, rather than crossing a boundary.
    sent = ask("SETUP_SOW = {routes: []}; MADE = {id: 'setup_sow:sow:0:1->2->3->4->5'};"
               " var answered = advancePhase();"
               " return {answered: answered, sent: SENT, phase: S.phase};")
    assert sent["sent"] == [{"kind": "action", "id": "setup_sow:sow:0:1->2->3->4->5"}], (
        "the press did not send the setup sow the walk became: %s" % sent["sent"])
    assert sent["answered"] is True, "the press was not answered: %s" % sent
    assert sent["phase"] == gen.G.as_dict()["sowPhase"], (
        "the press moved the board's own phase as well as sending, so the board claims the "
        "turn advanced before the server has said anything: %r" % sent["phase"])

    # ---- AND A BOARD WITH NO SETUP SOW IN FRONT OF IT IS UNTOUCHED.
    plain = ask("SETUP_SOW = null; MADE = {id: 'nope'};"
                " return {press: confirmable(), line: phaseLine(), sent: SENT};")
    assert plain["sent"] == [], "a board with no setup sow offered still sent one"
    assert plain["line"] == said["sowOpen"], (
        "the setup sow's line reached a board that is not being offered one: %r" % plain["line"])


def _whole_turns():
    """A handful of whole turns in the shape /actions.json hands them over.

    Two sows, two tiles, and on one tile the same engine action twice with different steps --
    which is the case the slot-to-action join exists for, because those two are one tile's two
    pictures and nothing but `engineStep` tells them apart.
    """
    def turn(origin, route, duty, resolution, steps=(), tithe=None):
        name = "turn:sow:%d:%s:duty:%d:action:%s" % (
            origin, ":".join(str(p) for p in route), duty, resolution)
        if steps:
            name += ":steps:" + ",".join(steps)
        if tithe:
            name += ":gain:" + tithe
        return {"decision_id": name, "type": "FullTurnAction",
                "fields": {"origin": origin, "route": list(route), "selected_duty": duty,
                           "resolution": resolution, "ordination_steps": list(steps),
                           "tithe_resource": tithe}}
    return {"token": "tok", "action": [
        # NOT A TURN, and first in the list, so a board that read everything legal as one would
        # walk a sow out of it. IT KEEPS ITS FIELDS, because a decision with no answers is still
        # a decision the board has to draw -- which is what the wire does since step 5c.
        {"decision_id": "end_turn", "type": "EndTurnAction", "fields": {}},
        _offered(turn(1, [2], 2, "ordination", steps=("ordain",))),
        _offered(turn(1, [2], 2, "ordination", steps=("mission",))),
        _offered(turn(1, [2], 2, "tithe", tithe="wheat")),
        _offered(turn(1, [2], 3, "produce_wheat")),
        _offered(turn(1, [2], 3, "tithe", tithe="stone")),
        _offered(turn(1, [2, 3], 3, "produce_wheat")),
        _offered(turn(5, [6], 2, "ordination", steps=("ordain",))),
    ]}


def test_the_live_turn_is_narrowed_by_the_engines_own_names(tmpl, gen):
    """A WHOLE TURN IS ONE DECISION AND THE BOARD ASKS IT AS FOUR QUESTIONS.

    The engine offers `FullTurnAction`s carrying `origin`, `route`, `selected_duty` and
    `resolution` -- where you lifted, where you put them, whose duty you are resolving and what
    that duty does. Every answer removes the turns it rules out, and the press sends what is left
    when one is. Nothing here works out what is legal: the list came from the engine and only
    ever gets shorter.

    THE NODE ID IS THE SOW, ALREADY SPELLED. A recording's nodes are keyed by the path walked to
    reach them -- "1/2" lifted from 1 and put one down on 2 -- which is exactly `origin` and
    `route`. So the join needs no bookkeeping of its own.

    AND THE PRESSED PICTURE IS MATCHED ON `engineAction`, NEVER ON WHICH SIDE IT IS DRAWN.
    duty_text.json has carried that id since the boxes were worded, and
    tests/layout_lab/test_duty_text.py holds every one of them to the canonical table in
    docs/rules/DutyTiles.md. Where one action is drawn twice -- Ordination ordaining and
    missioning -- `engineStep` says which.

    Falsify: read every legal action as a turn; match the route whole rather than as a prefix;
    let a finished sow match a longer route; take the tile as an answer before an action is
    pressed on it; ignore engineAction; ignore engineStep; call a turn made while two remain.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    pre = "\n".join([
        "var LEGAL = %s;" % json.dumps(_whole_turns()),
        "var LIVE_TURN = null;",
        "var TITHE_SLOT = \"tithe\";",
        # THE TWO BOXES OF A TILE, as the page is handed them -- the engine's own name for what
        # each draws, and the step where one action is drawn twice.
        "var DUTIES = {ordination: {actionA: {engineAction: \"ordination\", engineStep: "
        "\"ordain\"}, actionB: {engineAction: \"ordination\", engineStep: \"mission\"}},"
        " produce: {actionA: {engineAction: \"produce_wheat\"}, actionB: null},"
        " build_roads: {actionA: {engineAction: null}, actionB: null}};",
        "function dutyOf(slug){ return DUTIES[slug]; }",
        # POSITION AND TILE, stubbed to each other so what is measured is which turns survive.
        "function sowPos(slug){ return {ordination: 2, produce: 3, build_roads: 4}[slug]; }",
        # TAXATION'S TWO ANSWERS ARE PART OF THE SELECTION NOW, and an undeclared one would
        # read as `undefined` and quietly stop narrowing -- which is how the mist guard went
        # green for a round while measuring nothing.
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, duty: null, slot: null, tithe: null, tax1: null, tax2: []};",
        "var WALK = {at: null, leaf: null};",
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "liveTurnOffers"),
        _function(tmpl, "sowKey"),
        _walk_quiet(tmpl),
        _function(tmpl, "chosenResolution"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        _alloc_quiet(tmpl),
        _function(tmpl, "liveTurnMade"),
        "LIVE_TURN = liveTurnOffers();",
        _walk_tree_from_the_offers(),
    ])

    def ask(js):
        return _node(pre, "(function(){ %s })()" % js)

    # ---- ONLY THE TURNS, and the end_turn beside them is not one.
    start = ask("return {read: LIVE_TURN.length, still: liveStillOffered().length,"
                " made: liveTurnMade()};")
    assert start["read"] == 7, (
        "the board read %r entries as whole turns; seven of the eight offered are"
        % start["read"])
    assert start["still"] == 7 and start["made"] is None, (
        "a board that has been told nothing has already made its mind up: %s" % start)

    # ---- THE SOW NARROWS AS IT IS WALKED, and everything below the node is still on offer.
    mid = ask("WALK.at = \"1\"; return {under: Object.keys(idsUnder(WALK.at)).length,"
              " still: liveStillOffered().length};")
    assert mid["under"] == 6 and mid["still"] == 6, (
        "lifting from 1 left %r turns, and six of the seven start there" % mid["still"])

    # ---- AND A FINISHED SOW IS THE TURNS THAT END THERE, not the ones that walk further.
    done = ask("WALK.leaf = \"1/2\"; return {ending: Object.keys(idsEndingAt(WALK.leaf)).length,"
               " still: liveStillOffered().length};")
    assert done["ending"] == 5 and done["still"] == 5, (
        "a sow that has run out still matches a turn that sows further: %r left" % done)

    # ---- AND A NODE THE TREE DOES NOT HOLD NARROWS TO NOTHING RATHER THAN TO EVERYTHING,
    # which is the shape of finding 1: the page used to parse the node id, and an id it could not
    # parse -- a Cloisters leaf ending in "|<tile>", a Dormitory stage starting "r2:" -- made it
    # skip the route filter altogether and keep every turn on the board.
    nowhere = ask("WALK.leaf = \"0/9|4\"; return liveStillOffered().length;")
    assert nowhere == 0, (
        "standing on a node this tree has never heard of left %r turns on offer" % nowhere)

    # ---- THE TILE IS NOT AN ANSWER UNTIL A PICTURE ON IT IS PRESSED.
    looked = ask("WALK.leaf = \"1/2\"; S.duty = \"ordination\";"
                 " return liveStillOffered().length;")
    assert looked == 5, (
        "looking at a tile narrowed the turns, and the board carries a tile from its first "
        "frame -- so this would answer for a player who has pressed nothing: %r" % looked)

    # ---- AND THE PRESSED PICTURE IS MATCHED ON THE ENGINE'S NAME, STEP AND ALL.
    ordain = ask("WALK.leaf = \"1/2\"; S.duty = \"ordination\"; S.slot = \"actionA\";"
                 " return {said: chosenResolution(), still: liveStillOffered().length,"
                 "         made: (liveTurnMade() || {}).id || null};")
    assert ordain["said"] == {"resolution": "ordination", "step": "ordain", "tithe": None}, (
        "the pressed box was not read as the engine action it draws: %s" % ordain["said"])
    assert ordain["made"] == "turn:sow:1:2:duty:2:action:ordination:steps:ordain", (
        "ordaining and missioning are one tile's two pictures and the same engine action, so a "
        "board that matched on the action alone cannot tell them apart: %s" % ordain)

    mission = ask("WALK.leaf = \"1/2\"; S.duty = \"ordination\"; S.slot = \"actionB\";"
                  " return (liveTurnMade() || {}).id || null;")
    assert mission == "turn:sow:1:2:duty:2:action:ordination:steps:mission", (
        "the other picture on the same tile sends the same turn: %r" % mission)

    # ---- A TITHE IS A RESOLUTION TOO, and carries its own resource.
    tithe = ask("WALK.leaf = \"1/2\"; S.duty = \"ordination\"; S.slot = TITHE_SLOT;"
                " S.tithe = \"wheat\"; return (liveTurnMade() || {}).id || null;")
    assert tithe == "turn:sow:1:2:duty:2:action:tithe:gain:wheat", (
        "a declared tithe does not reach its turn: %r" % tithe)

    # ---- AND WHERE NO STEP TELLS TWO TURNS APART, THE ENGINE ACTION DOES. Produce's
    # tile offers the duty action and a Tithe, neither carrying a step -- so this is the
    # case that measures the action being matched at all, and the ordaining one above is
    # not: a mutation that dropped the action entirely left that one pinned by its step.
    produce = ask("WALK.leaf = \"1/2\"; S.duty = \"produce\";"
                  " S.slot = \"actionA\";"
                  " return {still: liveStillOffered().length,"
                  "         made: (liveTurnMade() || {}).id || null};")
    assert produce["made"] == "turn:sow:1:2:duty:3:action:produce_wheat", (
        "the duty action and the Tithe on one tile are told apart by nothing, so pressing "
        "the picture leaves both still matching: %s" % produce)

    # ---- AND A BOX THE ENGINE HAS NO ACTION FOR SAYS SO rather than matching everything.
    unbuilt = ask("WALK.leaf = \"1/2\"; S.duty = \"build_roads\"; S.slot = \"actionA\";"
                  " return {said: chosenResolution(), made: liveTurnMade()};")
    assert unbuilt["said"] == {"unbuilt": True}, (
        "a box with no engine action is read as one that has one: %s" % unbuilt["said"])
    assert unbuilt["made"] is None, (
        "a box the engine has no action for still sent a turn")


def test_the_press_sends_the_turn_and_then_ends_it(tmpl, gen):
    """A TURN IS TWO DECISIONS, and the second is not a question about a phase.

    Sending a whole turn leaves the engine in `sow` with the same seat active and exactly one
    thing on offer: `end_turn`. The board is still standing in whatever phase it was in when it
    sent, so a press that consulted the phase first never reached the send at all -- the sow
    branch answered it and redrew the board. Found by driving a whole round against the engine:
    the line read "Confirm End of Turn", the press did nothing, and the seat never changed.

    Falsify: ask the phase before the end of the turn; offer the press while two turns still
    match; send a turn that is not the one the board assembled; leave the end of the turn to the
    board's own machinery.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    geo = gen.G.as_dict()
    pre = "\n".join([
        "var GEO = %s;" % json.dumps({"sowPhase": geo["sowPhase"], "livePhase": geo["livePhase"],
                                      "lines": geo["lines"], "phases": geo["phases"],
                                      "players": [{"id": i["id"], "label": i["label"]}
                                                  for i in geo["players"]]}),
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: GEO.sowPhase, hand: [], lifted: true, resolved: false,"
        " slot: null, tithe: null, duty: null};",
        "var SETUP = null, BETWEEN = null, WALK = {at: null}, SETUP_SOW = null;",
        "var TITHE_SLOT = 'tithe';",
        "var LIVE_TURN = null, LIVE_END = null, MADE = null;",
        "function setupSowMade(){ return null; }",
        "function liveTurnMade(){ return MADE; }",
        # WHAT HAS BEEN PRESSED, which the confirm now asks about: one turn left is not the
        # same as the player having named it.
        "var CHOSEN = {resolution: 'produce_wheat', step: null};",
        "function chosenResolution(){ return CHOSEN; }",
        "var SENT = [];",
        "function sendDecision(kind, id){ SENT.push({kind: kind, id: id}); }",
        "function sowRefusable(){ return false; }",
        "function declineReturn(){ return false; } function declineSkip(){}",
        "function sowFinishedItself(){ return false; }",
        "function crossToAction(){ return 'crossed'; }",
        "function commitTurn(){ return 'committed'; } function endTurn(){ return 'ended'; }",
        "function committable(){ return false; } function sowDraw(){ SENT.push('redrew'); }",
        "function askedIn(){ return null; } function sowNode(){ return {}; }",
        "function sowLine(){ return 'a walk'; } function titheName(x){ return x; }",
        "function anythingHireable(){ return false; } function endTurnLine(){ return ''; }",
        "function boardMayMoveThePhase(){ return true; }",
        # NO TAXATION QUESTION IN THIS ONE. The line asks whether a duty action has questions of
        # its own before falling back; here there is no duty action at all.
        "function taxLine(){ return null; }",
        # AND WHETHER A DUTY ACTION IS STILL ASKING SOMETHING, which is not the same question as
        # whether one turn is left -- see taxStillAsking.
        "var ASKING = false;",
        "function taxStillAsking(){ return ASKING; }",
        _function(tmpl, "confirmable"),
        _still_to_choose_quiet(tmpl),
        _function(tmpl, "phaseLine"),
        _alloc_absent(tmpl),
        _function(tmpl, "advancePhase"),
    ])

    def ask(js):
        return _node(pre, "(function(){ %s })()" % js)

    # ---- THE END OF A TURN IS SENT FROM THE SOW PHASE, which is where the board is left.
    ended = ask("LIVE_END = {id: 'end_turn'}; S.phase = GEO.sowPhase;"
                " var answered = advancePhase();"
                " return {answered: answered, sent: SENT, line: phaseLine(),"
                "         press: confirmable()};")
    assert ended["sent"] == [{"kind": "action", "id": "end_turn"}], (
        "the press did not send the end of the turn: %s" % ended["sent"])
    assert ended["press"] is True, "the end of a turn cannot be confirmed"
    assert ended["line"] == geo["lines"]["endTurn"], (
        "the line does not ask for the press that ends the turn: %r" % ended["line"])

    # ---- AND A TURN WITH ONE OFFER LEFT IS NOT A TURN WITH EVERY ANSWER IN.
    #
    # Taxation's step II can have a single combination on offer -- 6 of the 13 groups that pay
    # anything -- so answering step I narrows the engine's turns to ONE while the player has
    # pressed nothing in step II. The confirm reads "is there one turn left", so it lit there,
    # and the press would have sent resources nobody chose out of a board still asking for them.
    asking = ask("LIVE_END = null; LIVE_TURN = [{id: 'whole_turn'}];"
                 " MADE = {id: 'whole_turn'}; ASKING = true;"
                 " S.phase = GEO.livePhase; SENT = [];"
                 " var answered = advancePhase();"
                 " return {press: confirmable(), sent: SENT, answered: answered};")
    assert asking["press"] is False, (
        "the confirm is lit over a duty action that is still asking something: %s" % asking)
    assert asking["sent"] == [], (
        "the press sent a turn while the board was still asking about it: %s" % asking)
    # ---- AND A TURN NOBODY HAS PRESSED AN ACTION ON IS NOT CONFIRMABLE EITHER.
    #
    # A sow can land somewhere the engine offers exactly ONE whole turn -- measured, ten
    # decisions into seed 808, sowing from 7 over 0 to 5 leaves a single Tithe on duty 5. The
    # confirm read "is there one turn left", so it lit over a board nobody had pressed anything
    # on, and the press would have taken a tithe and its resource that was never chosen.
    unchosen = ask("LIVE_END = null; LIVE_TURN = [{id: 'whole_turn'}];"
                   " MADE = {id: 'whole_turn'}; ASKING = false; CHOSEN = null;"
                   " S.phase = GEO.livePhase; SENT = [];"
                   " var answered = advancePhase();"
                   " return {press: confirmable(), sent: SENT, answered: answered};")
    assert unchosen["press"] is False, (
        "the confirm is lit over a turn nobody has pressed a duty action or the tithe on: %s"
        % unchosen)
    assert unchosen["sent"] == [], (
        "the press sent a turn the player never chose: %s" % unchosen)

    # AND IT GOES BACK THE MOMENT THE ANSWERS ARE IN.
    answered = ask("LIVE_END = null; LIVE_TURN = [{id: 'whole_turn'}];"
                   " MADE = {id: 'whole_turn'}; ASKING = false;"
                   " S.phase = GEO.livePhase; SENT = [];"
                   " var answered = advancePhase();"
                   " return {press: confirmable(), sent: SENT, answered: answered};")
    assert answered["press"] is True, (
        "a turn with every answer in cannot be confirmed: %s" % answered)
    assert answered["sent"] == [{"kind": "action", "id": "whole_turn"}], (
        "the press does not send a turn with every answer in: %s" % answered)

    # ---- AND FROM THE ACTION PHASE TOO, because which phase the board is in is not the question.
    other = ask("LIVE_END = {id: 'end_turn'}; S.phase = GEO.livePhase; advancePhase();"
                " return SENT;")
    assert other == [{"kind": "action", "id": "end_turn"}], (
        "the end of a turn is sent from one phase and not the other: %s" % other)

    # ---- A WHOLE TURN IS SENT WHEN IT IS ONE OF THE ENGINE'S, and not before.
    half = ask("LIVE_TURN = [1, 2]; MADE = null; S.phase = GEO.livePhase; S.slot = 'actionA';"
               " return {press: confirmable(), answered: advancePhase(), sent: SENT,"
               "         line: phaseLine()};")
    assert half["press"] is False and half["sent"] == [], (
        "the press is offered and taken while two of the engine's turns still match: %s" % half)
    assert half["line"] == geo["lines"]["turnStillOpen"], (
        "the dark confirm is left without a reason: %r" % half["line"])

    whole = ask("LIVE_TURN = [1]; MADE = {id: 'turn:sow:1:2:duty:2:action:produce_wheat'};"
                " S.phase = GEO.livePhase; S.slot = 'actionA';"
                " return {press: confirmable(), answered: advancePhase(), sent: SENT};")
    assert whole["press"] is True, "a turn the engine is offering cannot be confirmed"
    assert whole["sent"] == [{"kind": "action",
                              "id": "turn:sow:1:2:duty:2:action:produce_wheat"}], (
        "the press did not send the turn the board assembled: %s" % whole["sent"])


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

    AND THE FILLING IS NO LONGER THE CONTROL'S OWN. `fillSeats` was a closure inside wireGrid
    while the only thing that could change the count was the control beside it. A served game
    answers with a table of its own, after the controls have been built, so the one function that
    knows what a seat list is made of sits at the top level where that answer can reach it -- and
    the served page calls it rather than spelling the slice a second time.

    Falsify: fill the seat list once, leave S.seat alone when the table shrinks, redraw only the
    figures, or put fillSeats back inside the control so a served game cannot call it.
    """
    body = _code(_function(tmpl, "wireGrid"))
    assert "function fillSeats(" not in body, (
        "fillSeats is inside wireGrid again, so a served game has no way to narrow the seat "
        "list to the table it was handed")

    for el in ("rCount",):
        assert 'getElementById("%s")' % el in body, "there is no %s control:\n%s" % (el, body)
        assert re.search(r"id=%s[\s>]" % el, tmpl), (
            "%s is reached for in the script and is not in the toolbar" % el)
    assert re.search(r"^var PLAYER_COUNTS = \[2, 3, 4\];$", tmpl, re.M), (
        "the counts the control offers are not the three the rules support")
    assert "PLAYER_COUNTS.forEach" in body, (
        "the control's options are not read off PLAYER_COUNTS:\n%s" % body)

    assert "fillSeats();" in body, "the control no longer refills the seat list"
    fill = _code(_function(tmpl, "fillSeats"))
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
    # AND THE SERVED PAGE NARROWS THE LIST THE SAME WAY, which is the whole reason the function
    # was lifted out of the control. A board handed a two-player game while the picker still
    # offers four chairs is the exact failure above, arriving from the server instead of from a
    # dropdown.
    found = _code(_function(tmpl, "takeThePosition"))
    assert "S.players = here.players" in found, (
        "a served game does not set how many are at the table:\n%s" % found)
    # AND THE PICKER IS REBUILT WHEREVER A SERVED BOARD IS MADE. That is becomeTheGame now, which
    # runs when the page opens AND after every decision -- naming a start player can end a round,
    # and what a round end changes the seat list has to follow.
    served = _code(_function(tmpl, "becomeTheGame"))
    assert "fillSeats();" in served, (
        "a served game does not narrow the seat list, so the picker keeps the lab's four "
        "chairs over a table that has two:\n%s" % served)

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
            # NO `controls` RECT. The marks are a column beside the second duty card and
            # geometry publishes no box for them -- see
            # test_the_control_column_knows_no_coordinates_of_its_own for why it cannot. Handing
            # one to this harness would let a guard pass against a rect the board does not have.
            #
            # THE BOARD'S OWN GAP IS HERE because controlStack spends it between its two frames.
            # A stub without it made the second frame's top NaN, which JSON hands back as null.
            "gap": geo.as_dict()["gap"],
            # THE ORDER COMES FROM GEOMETRY like everything else here, so a guard cannot pass by
            # agreeing with an order this file invented.
            "marks": {"pad": geo.as_dict()["marks"]["pad"],
                      "order": list(geo.as_dict()["marks"]["order"]),
                      "row": list(geo.as_dict()["marks"]["row"])},
            "canvas": geo.as_dict()["canvas"], "slots": geo.as_dict()["slots"],
            # THE PHASE COMES FROM GEOMETRY HERE TOO, so a guard on the gate cannot pass by
            # agreeing with a string this file typed. eligible() reads S.phase against this.
            "livePhase": geo.LIVE_PHASE}),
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
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, occupancy: %s, seat: null, slot: null, tithe: null, phase: GEO.livePhase};"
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
        _function(tmpl, "markIcon"), _function(tmpl, "inkRect"), _function(tmpl, "controlStack"),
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
        "var _C = controlStack(MARK_H);",
        "out.row = {width: _C.width, height: _C.height, size: _C.size, gutter: _C.gutter,",
        # THE FRAMES COME OUT TOO, because a mark's top is relative to the plate it stands in.
        # A flat walk down the three would read the foot of the first frame as the head of the
        # second, which is the same trap the two-column arrangement set before it.
        "           plates: _C.plates,",
        "           rects: GEO.marks.row.map(function(name){ var r = _C.rects[name];",
        "             return {name: name, left: r.left, top: r.top,",
        "                     width: r.width, height: r.height}; })};",
        # EVERY MARK'S DRAWN RECTANGLE IN BOARD COORDINATES. The box a mark is given IS the
        # drawing it holds now, so these are the inks and there is no second set of numbers.
        # AGAINST THE COLUMN'S OWN TOP, with no border added. `.crow` paints none -- its rule is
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
        "[30, %s, 66].forEach(function(z){ var c = controlStack(z);" % BOX_MARK_H,
        "  out.rowSized[z] = {width: c.width, height: c.height, size: c.size, gutter: c.gutter,",
        "                     plates: c.plates,",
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

    # THE PAGE'S OWN RULE FOR WHEN THE THREE ARE THERE, read rather than re-derived. It is a
    # function of its own now, because Taxation gave the spread a second reason: step II is paid
    # by other tiles, so on a PAYING cornucopia the three behind it are what may be pressed.
    draw = _code(_function(tmpl, "drawExpansion"))
    spread = _code(_function(tmpl, "markSpreadAt"))
    assert "titheAt(S.duty) === TITHE.wild" in spread, (
        "the three no longer appear for the wildcard alone:\n%s" % spread)
    # BOTH SWEEPS, WHICH THE COUNT IS WHAT HOLDS. The function hides the counter and shows the
    # three, and a membership test passes while either one of them still names the tile -- so
    # dropping the test from the counter's sweep would leave every wildcard tile on the board
    # standing its cornucopia down whenever any one of them was chosen. There is one such tile
    # in today's deal, which is exactly the kind of fact that stops being true in a ring edit.
    # BOTH SWEEPS ASK ONE QUESTION NOW, because Taxation gave them a second reason to spread:
    # step II is paid by other tiles, so on a PAYING cornucopia the three behind it are what may
    # be pressed. The tie to the tile moved into spreadAt and both sweeps go through it -- so
    # this counts the calls, and dropping the test from either sweep drops one of them.
    assert "slug === S.duty" in spread, (
        "the expansion is no longer tied to the tile it belongs to:\n%s" % spread)
    assert draw.count("markSpreadAt(m.dataset.duty)") == 2, (
        "the expansion is not asked per tile on both sweeps:\n%s" % draw)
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

    TOLD, NOT ASKED. controlStack takes the size as an argument so that a question about the column
    does not drag plateFor, bandFor, gridCells and a live #board in with it -- which is what lets
    the guards above drive it at three sizes. What this asserts is the other half: that the page
    hands it the DUTY LINE's number and not one of its own.

    AND THE WILDCARD'S THREE ARE HANDED IT TOO, through the single resource's own drawn height,
    so a tile that expands cannot put three drawings on the board at a size the slider does not
    reach.

    Falsify: type a size at either call site, or let controlStack work the height out again.
    """
    src = _code(_function(tmpl, "lineMarkHeight"))
    assert "bandFor(" in src and "iconScale()" in src, (
        "the duty line's resource height is no longer read off the grid's own band:\n%s" % src)
    assert "plateFor(" in src and "gridCells()" in src, (
        "the height is no longer measured from a real cell:\n%s" % src)

    body = _code(tmpl)
    assert "controlStack(lineMarkHeight())" in body, (
        "the control column is not sized from the duty line, so it can drift from the marks")
    assert re.search(r"titheTrio\(L\.titheFrame, tshapes, tat\.h\)", body), (
        "the wildcard's three are not sized from the resource they replace")

    # AND NOBODY HANDS EITHER A NUMBER. A literal at a call site is the whole failure coming
    # back, with the column and the line agreeing until either moves.
    typed = re.findall(r"(?:controlRow\(|titheTrio\([^)]*,)\s*[\d.]+\s*[,)]", body)
    assert not typed, "a size is typed into a call instead of coming from the line: %s" % typed


def test_choosing_an_action_puts_every_resource_down(tmpl):
    """S.slot AND THE RESOURCES BESIDE IT ARE HALVES OF ONE ANSWER, so none can outlive it.

    "I am taking a tithe, and it is stone" is one sentence. Choose an action afterwards and the
    resource has to go with it, or the board keeps a resource chosen underneath an action and the
    confirm gate reads a stale yes.

    ALL THREE ROUTES, which is the half that was missed. The line went into `select()` -- the
    route the action PICTURES take -- and not into `pickAction`, the route the action MARKS take,
    so clicking a mark left the resource set while clicking the picture cleared it. Two ways to
    make one choice, disagreeing. Found by driving the page rather than by reading it.

    AND THERE ARE THREE RESOURCES TO PUT DOWN NOW, not one: Taxation asks for a resource freely
    and then for the ones other tiles are paying. Three facts down each of three routes is nine
    places to forget, so the three routes name one function and this asks what that one does.

    Falsify: drop the call from any of select, pickAction or pickDuty; drop any of the three
    fields from putResourcesDown.
    """
    for fn in ("select", "pickAction", "lookAtDuty"):
        body = _code(_function(tmpl, fn))
        assert re.search(r"putResourcesDown\(\);", body), (
            "%s does not put the resources down, so they can outlive the action:\n%s"
            % (fn, body))
    down = _code(_function(tmpl, "putResourcesDown"))
    for field in ("S.tithe = null;", "S.tax1 = null;", "S.tax2 = [];"):
        assert field in down, (
            "putResourcesDown leaves %r standing, so it outlives the action it was chosen "
            "under:\n%s" % (field, down))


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
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, duty: null, slot: null, phase: "action"};',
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
    # AND EVERY OTHER HALF THERE IS. The pair has grown to five -- taxation, allocation and now
    # the hire's payment -- and each was added because an answer survived a change that made it
    # impossible. A function written and then not called from here is that fault again, so what
    # is pinned is the whole set rather than the names of the day: every `reconcileX` the page
    # declares has to be in it.
    halves = set(re.findall(r"^function (reconcile\w+)\(", tmpl, re.M))
    missing = sorted(one for one in halves if one + "()" not in pair)
    assert not missing, (
        "the page declares %s and reconcile() never calls %s, so an answer it was written to put "
        "down survives whatever changes underneath it" % (sorted(halves), missing)
    )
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
    assert "takeable(slug) ? onlySlot(slug)" in _code(_function(tmpl, "lookAtDuty")), (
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
        assert "lookAtDuty(duty)" in src, (
            "%s refuses with an answer of its own again, so a mark and the background it sits on "
            "can disagree about the same tile:\n%s" % (name, src))
    look = _code(_function(tmpl, "lookAtDuty"))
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
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: GEO.livePhase, seat: null, duty: null, slot: null, tithe: "stone",'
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
        # THE RESOURCES GO DOWN FOR REAL, because the tithe this asserts about is one of them.
        _function(tmpl, "putResourcesDown"),
        # AND NO SERVER IS ASKED FOR A DUTY VALUE. A press that lands on Taxation asks for one,
        # and there is nothing here to answer.
        # THE READING IS ASKED FOR IN ONE WORD NOW, two duties wanting one; see dutyAsk.
        "function dutyActionChosen(){}",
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
        _function(tmpl, "lookAtDuty"),
        """
        function every(){
          var out = [];
          GEO.duties.forEach(function(d){
            GEO.players.forEach(function(p){
              // this seat stands on the FIRST duty only, so every other one is out of reach
              S.occupancy = {}; S.occupancy[GEO.duties[0].slug] = [p.id];
              S.seat = p.id; S.duty = null; S.slot = "actionB"; S.tithe = "stone";
              sounded = 0; explained = 0; drawn = 0;
              lookAtDuty(d.slug);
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
            'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, seat: "p1", phase: null, occupancy: {taxation: ["p1"]}};',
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
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: GEO.livePhase, seat: null, slot: null, tithe: null, duty: null,'
        ' offers: {}, hand: []};',
        'var WALK = {at: null, rel: null, leaf: null, shown: null, why: ""};',
        # THE PAGE'S OWN DECLARATION, sliced rather than typed: hover() READS it before anything
        # writes it, and reading a global that was never declared throws rather than answering
        # undefined. Asked of the template so that a rename reaches this harness too.
        "var hoveredDuty = %s;" % _decl(tmpl, "hoveredDuty"),
        "var BOX = {textContent: \"\"};",
        "var LIT = [], FETCHED = [];",
        # AND WHETHER THE GAME HAS BEGUN, which statusLine reads. Null is a game under way,
        # which is what every sweep below is about: what the POINTER can do to the line.
        # The opening's own prefix is measured where it is written. A lifted function that
        # reads a global nobody declared throws rather than answering undefined.
        "var SETUP = null;",
        # AND THE SAME FOR THE SOW AND THE TURN THE ENGINE MAY BE OFFERING: neither is what
        # this sweep is about, and both are read before the phase line gets its say.
        "var SETUP_SOW = null;",
        "function setupSowMade(){ return null; }",
        "var LIVE_TURN = null;",
        "var LIVE_END = null;",
        "function liveTurnMade(){ return null; }",
        "function chosenResolution(){ return null; }",
        "var document = {getElementById: function(){ return BOX; }};",
        "function titheName(k){ return k; }",
        # setStatus PUTS THE HAND ON THE LINE NOW, and the subject here is the sentence.
        # Stubbed rather than carried: the acolytes have their own guard, and a real one
        # would drag HOOD and the figure layers into a test about words.
        "function paintHandOnStatus(){}",
        "function lightFace(x){ LIT.push(x === undefined ? null : x); }",
        "function bedPrefetch(k){ FETCHED.push(k); }",
        "function dutyOf(){ return {actions: 2}; }",
        _function(tmpl, "sowSlug"), _function(tmpl, "sowPos"), _function(tmpl, "sowNode"),
        _function(tmpl, "placeName"), _function(tmpl, "refusable"),
        _function(tmpl, "askedIn"), _function(tmpl, "committable"),
        _function(tmpl, "endTurnAsk"), _function(tmpl, "endTurnWhyNot"),
        _function(tmpl, "phaseAsks"), _function(tmpl, "declinableSkip"),
        "function buildingById(){ return null; }",
        _function(tmpl, "sowLine"), # THE SETUP SOW'S OWN CLAUSE ANSWERS FIRST IN phaseLine, so a harness that lifts it
        # has to say whether one is being offered. None of these are about a setup sow,
        # and a lifted function reading a global nobody declared throws rather than
        # answering undefined.
        "var SETUP_SOW = null;",
        "function setupSowMade(){ return null; }",
        _still_to_choose_quiet(tmpl),
        _function(tmpl, "phaseLine"),
        _alloc_absent(tmpl),
        _function(tmpl, "statusLine"),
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
    assert "statusLine()" in says, "the line is no longer the state's:\n%s" % says
    # AND statusLine IS phaseLine WITH THE OPENING NAMED IN FRONT, which is the whole of
    # what it adds. A wrapper that stopped calling phaseLine would leave a prefix with no
    # instruction after it, and the sweep above would not notice: the line would simply
    # never change as the pointer moved, which is exactly what it is checking for.
    wrap = _code(_function(tmpl, "statusLine"))
    assert "phaseLine()" in wrap, "the status line is no longer the phase's:\n%s" % wrap
    for dead in ("hovered", "hoveredDuty", "lineFor", "titheLine", "controlLine"):
        assert dead not in says and dead not in wrap, (
            "the status line reads %s again, so the pointer can move it:\n%s\n%s"
            % (dead, says, wrap))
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
    # READ IN ONE OF TWO WAYS, AND NAMED IN BOTH. Most lines are reached by their own name --
    # `GEO.lines.sowOpen`. The two that belong to a phase with no chip are reached through
    # BETWEEN_LINE, which maps an engine phase to the key to say, so the key is spelled there
    # instead of at the lookup. Both are a reader; neither is a string nobody names. What is NOT
    # allowed is a key that appears in neither, which is the hole this clause was written for.
    named = set(re.findall(r"^  [a-z_]+: \"([A-Za-z]+)\",?$",
                           tmpl[tmpl.index("var BETWEEN_LINE = {"):
                                tmpl.index("var BETWEEN_LINE = {") + 400], re.M))
    for key in sorted(lines):
        assert "GEO.lines.%s" % key in page or key in named, (
            "geometry publishes `%s` (%r) and the page never reads it, by name or through "
            "BETWEEN_LINE" % (key, lines[key]))
    # AND EVERY KEY BETWEEN_LINE NAMES IS ONE GEOMETRY HAS. A phase pointing at a line that does
    # not exist draws the board's "waiting on the game" fallback, which is the honest answer to a
    # phase nobody has worded and the wrong one for a typo.
    for key in sorted(named):
        assert key in lines, (
            "BETWEEN_LINE names `%s` and geometry publishes %s" % (key, sorted(lines)))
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

    # AND EVERYTHING BEHIND THE BOARD IS THE SAME BLACK, which is the same argument two levels
    # further out and was found on a widescreen rather than reasoned to. There were three: the
    # board and the stage at --film-black, the page at #07070a and full screen at #000. On a
    # laptop the stage nearly fills the window and the surround is a strip nobody reads; at 3440
    # wide it is 700px of a different black down each side, with the board sitting in it as a
    # visible rectangle -- which says "a page showing a board" rather than "a board".
    #
    # ASKED OF THE RULES THAT PAINT THE SURROUND, not of the whole sheet: the lab's own chrome
    # is meant to be a different colour, because it is not the board.
    for sel in ("html,body", "#stage"):
        rule = _rule(tmpl, sel)
        assert rule.get("background") == "var(--film-black)", (
            "`%s` paints a different black from the canvas, so the board wears an edge: %s"
            % (sel, rule))
    assert "body.full{background:" not in tmpl, (
        "full screen overrides the page's black with a fourth one, which is the join with "
        "nothing else on the page to look at")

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
    assert "lookAtDuty(duty)" in take, (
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
def test_the_control_column_knows_no_coordinates_of_its_own(pool, geo, tmpl):
    """THE MARKS HAVE MOVED THREE TIMES AND THIS HAS HELD THROUGH ALL OF THEM.

    First a column at the end of the action row, right-aligned inside a rect geometry published
    for them. Then a bare line under the City, when the buildings took that end of the row. Now
    a column of two frames beside the second duty card, on the right-hand building column's own
    axis.

    EACH TIME, THE ARRANGEMENT SURVIVED THE MOVE AND THE POSITION WAS NEVER IN IT. What
    controlStack() works out is the order and the spacing INSIDE the column; where the column
    stands is placeControlColumn()'s, at the end of drawGrid() once the grid it lines up with
    has been measured. That is why three moves cost three lines and not three rewrites -- and a
    coordinate in here would be a coordinate about a place this function cannot know, because
    three sliders move it.

    AND THE GRID READS AN OBJECT THAT IS DRAWN. gridArea() ended on GEO.controls, which is no
    longer published for exactly this reason -- a grid lined up with a rect nothing draws is
    lined up with a coincidence. It ends one gap short of the building stack now, which is the
    same number and a reader you can see.

    Falsify: put a coordinate back in controlRow, send gridArea back to GEO.controls or
    GEO.tithe, or place the row off anything but the City's own cell.
    """
    src = _code(_function(tmpl, "controlStack"))
    for gone in ("GEO.controls", "GEO.tithe", "GEO.canvas", "GEO.slots", "lifted("):
        assert gone not in src, (
            "controlStack is reading a position again (%s):\n%s" % (gone, src))
    bare = src
    # GEO.gap JOINED THE TWO, and it is a spacing rather than a place: it is what the two duty
    # cards keep between themselves, spent here between the frame that holds the map and the
    # frame that holds the two turn controls. A number of its own there would be a fourth gap on
    # a board that keeps two.
    for allowed in ("GEO.marks.pad", "GEO.marks.row", "GEO.gap"):
        bare = bare.replace(allowed, "")
    assert "GEO." not in bare, (
        "controlStack is reading geometry for something other than its names, its pad and the "
        "board's own gap:\n%s" % src)

    area = _code(_function(tmpl, "gridArea"))
    # ASKED OF THE WIDTH AND NOT OF THE FUNCTION. Naming a rect somewhere in here proves nothing:
    # an earlier version of this guard passed a mutation that declared one object and then
    # measured with another that is the same number today and a different thing tomorrow. What
    # has to be read is the expression the width is actually made of.
    width = re.search(r"width:\s*([A-Za-z0-9_.]+)\s*,", area)
    assert width and width.group(1) == "GEO.gridW", (
        "the duty grid's width is not geometry's own published one:\n%s" % area)
    for gone in ("GEO.controls", "GEO.tithe", "GEO.side"):
        assert gone not in area, (
            "the duty grid is back on a rect nothing draws (%s):\n%s" % (gone, area))

    # THE NUMBER DID NOT CHANGE, WHICH IS STILL THE WHOLE POINT. One slice in from the working
    # column's right edge, less one gap, is the width the wheel has always been sized in -- and
    # it is a published width now rather than a rect's edge, because the stack that stood there
    # is two columns flanking the wheel and nothing is on that line.
    g = geo.as_dict()
    row_end = g["side"]["x"] - g["gap"]
    assert g["slots"]["actionA"]["x"] + g["gridW"] == row_end + (g["slots"]["actionA"]["x"]
                                                                 - g["x0"]), (
        "the published width puts the area's end at %g where the row has always stopped at %g"
        % (g["slots"]["actionA"]["x"] + g["gridW"], row_end))
    assert g["gridW"] == row_end - g["x0"], (
        "the area is %g wide where the row's own span has always been %g"
        % (g["gridW"], row_end - g["x0"]))

    # ---- AND WHERE IT STANDS IS MEASURED, FROM THE THING IT LINES UP WITH.
    #
    # The column sits on the right-hand building column's axis, and that column is itself placed
    # from the measured edges of a wheel three sliders move -- so a number worked out from
    # geometry would line up with the sites at the opening settings and nowhere else. It reads
    # the grid the sites were drawn into, which drawGrid() builds immediately before this runs.
    place = _code(_function(tmpl, "placeControlColumn"))
    assert '"building-grid"' in place, (
        "the column is not placed off the grid the building sites were drawn into, so it lines "
        "up with them only at the opening slider settings:\n%s" % place)
    # AND THE GRID IS WHAT THE CENTRE IS MADE OF, not merely something the function mentions.
    # A mutation that fetched the grid and then worked the centre out from GEO.canvas passed the
    # line above: the element was named and never measured.
    assert "grid.offsetLeft" in place and "grid.offsetWidth" in place, (
        "the grid is fetched and not measured, so the column's centre is worked out from "
        "something that does not move with the sites:\n%s" % place)
    assert "GEO.canvas" not in place, (
        "the column is placed against the canvas, which the building columns are not:\n%s"
        % place)
    assert "GEO.site.width" in place, (
        "the right-hand column's own width is a number of its own again rather than the one "
        "geometry publishes for a site:\n%s" % place)
    assert "offsetWidth" in place, (
        "the column is centred on a width it assumed rather than the one it was drawn at:\n%s"
        % place)
    # AND LEVEL WITH THE CARDS, by the same pair gridArea() uses: the slot's own y less the lift
    # the row is drawn at. Reading the slot without the lift puts it 186 down the board.
    assert "LIFT" in place and "GEO.slots" in place, (
        "the column's top is not the card row's own, so it stands level with the cards only "
        "while the lift happens to be zero:\n%s" % place)
    # AND IT NO LONGER STANDS ON THE CITY, which is where it was and is the move being made.
    assert 'GRIDPOS["city"]' not in place and "GRIDPOS.city" not in place, (
        "the column is still placed off the City's cell:\n%s" % place)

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

    # THE AREA IS NOT WHAT IS CENTRED. It is what the wheel is SIZED in, and its width is
    # geometry's own -- which is why the wheel can move without getting smaller. Both halves
    # asserted, so the two cannot be quietly joined up.
    assert area["width"] == g["gridW"], (
        "the area is not geometry's published width, so the size is answering to the centring")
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
    wide = arrangement(_grid_columns_in())
    wleft = min(c["x"] for c in wide)
    wright = max(c["x"] + c["width"] for c in wide)
    assert abs((wleft + wright) / 2 - gap_centre) < 1e-6, (
        "the arrangement is centred on %g with the columns pushed out and on %g at the opening "
        "settings, so the centring answers to the slider"
        % ((wleft + wright) / 2, (left + right) / 2))

    # AND IT NO LONGER REACHES PAST THE MODULE, WHICH IS A CLAIM THAT RETIRED RATHER THAN BROKE.
    #
    # The centring used to cost an overhang: the wheel sat on the module's left margin, so
    # centring it on the gap between the cards pushed it past that edge and into the canvas's
    # free column -- empty board the player boards keep. That was deliberate and was asserted
    # here.
    #
    # THE FREE COLUMN IS NOT FREE ANY MORE. Six buildings stand in it, the row moved right to
    # make room, and the wheel sits between two columns rather than against an edge. There is no
    # slider setting that reaches past the module now -- at `cols` +150, the far end of its
    # travel, the arrangement still opens 13 inside it.
    #
    # SO WHAT IS ASSERTED IS THE NEW COST: the wheel stays inside the module, and what it must
    # not do is walk into the column standing beside it. The overhang predicate itself is still
    # proved, by test_what_is_drawn_outside_the_canvas_is_counted_rather_than_cropped, which
    # synthesises one rather than borrowing the layout's.
    assert wleft >= 0, (
        "the arrangement opens at %g, past the module's own edge -- which used to be deliberate "
        "and is now a wheel walking into the left-hand building column" % wleft)

    # AND THE OVERHANG LANDS IN BOARD NOBODY IS STANDING IN, which is the other half of why this
    # is safe. The left-hand building column is the thing it could run into now, so that is what
    # is measured -- the stack it used to clear is gone.
    left_column_end = (g["slots"]["actionA"]["x"] - g["gapWide"] - g["site"]["width"]
                       + g["site"]["width"])
    assert wleft >= left_column_end, (
        "the arrangement reaches %g, past the left-hand building column's edge at %g"
        % (wleft, left_column_end))


def test_the_wordmark_stands_in_the_canvas_corner_and_not_the_modules(tmpl, geo):
    """THE NAME BELONGS TO THE TABLE, NOT TO THIS BOX, AND THAT IS THE WHOLE CORRECTION.

    The module is 1400 wide and is one thing standing on a canvas of 2039, with the extra 639
    kept to the LEFT of it for the player boards. A name at `left: 16` is therefore 16 inside
    the MODULE and 655 inside the canvas -- the middle of the table with a column of empty board
    beside it, which is where this first went and what came back as a screenshot with an arrow
    on it. Subtracting the free column puts it where the canvas begins.

    #board NO LONGER CROPS, WHICH IS WHAT MAKES A NEGATIVE LEFT LEGAL. The overflow came off
    when the wheel was centred on the gap between the two duty cards and began overhanging the
    module on purpose; drawGrid's own counter treats that column as fair ground by exactly this
    measurement. The name is the second thing to use it and the first to use all of it.

    AND IT CARRIES NO WIDTH, ANYWHERE. geometry publishes the height -- 80, which is what was
    asked for -- and the browser takes the width from the drawing's aspect. The constraint moved
    with the logo: against the first duty card the WIDTH was what ran out, and in the free column
    nothing does, so the chosen number is the one you can see. The 248 it comes to is in no file.

    THE NAME IS A DRAWING AND NOT A SHAPE TO BE INKED, which is the opposite of an engraving. An
    engraving is a mask with a colour behind it because one file has to serve the market's amber,
    four owners' hues and a slate. A wordmark has one colour of its own and always will.

    Falsify: drop the free-column subtraction; draw it as a mask; give it a width in any of the
    three places; let it answer the pointer; make it taller than the column has room for.
    """
    d = geo.as_dict()
    assert "logo" in d and set(d["logo"]) == {"x", "height"}, (
        "the wordmark's box publishes something other than its inset and its height, so a width "
        "exists somewhere it can go stale: %s" % d.get("logo"))
    assert not geo.check(), "geometry complains: %s" % geo.check()
    # THE SAME MARGIN AT BOTH ENDS -- geometry's own claim, re-asked because check()'s
    # complaints are a list nobody reads unless a guard does.
    assert d["logo"]["x"] == d["canvas"]["width"] - (d["canvas"]["width"] - d["gap"]), (
        "the wordmark's margin is not the one the right-hand column keeps")

    draw = _code(_function(tmpl, "drawLogo"))
    assert 'el("img", "blogo"' in draw, (
        "the wordmark is not drawn as a picture, so it is either a mask to be inked or a "
        "background nothing can measure:\n%s" % draw)
    # THE MEASUREMENT HAS ONE HOME NOW. This read `stageBox()` and `GEO.canvas.width` while the
    # expression was written out here; four things stand in that column and they share
    # freeColumnWidth(), which test_the_free_column_is_measured_in_one_place holds to being the
    # only place the subtraction happens. So naming the helper is the same claim, not a looser
    # one -- the helper cannot be anything else.
    assert "freeColumnWidth()" in draw, (
        "the wordmark does not subtract the canvas's free column, so it stands 639 inside the "
        "table rather than at its edge:\n%s" % draw)
    assert "GEO.logo.x - free" in draw, (
        "the inset is not measured from the canvas's own edge:\n%s" % draw)
    assert "GEO.logo.height" in draw and "LIFT" in draw and "GEO.slots.actionA.y" in draw, (
        "the wordmark is sized or placed from something other than what is published for it, so "
        "it stands level with the cards only by luck:\n%s" % draw)
    # A WIDTH MAY COME FROM THE PICTURE AND FROM NOWHERE ELSE. This used to refuse any `width:`
    # at all, which was the same claim while the wordmark was one <img> that sized itself. It is
    # two boxes now -- the picture, which still measures itself, and the ink masked by it, which
    # has to be given the size the picture turned out to be. So what is refused is a width that
    # does not come from naturalWidth: a number from geometry or a literal would be the second
    # opinion this always existed to catch.
    from_picture = {name for name, value
                    in re.findall(r"var\s+(\w+)\s*=\s*([^;]*naturalWidth[^;]*);", draw)}
    for setting in re.findall(r"width:\s*px\(([^)]*)\)", draw):
        assert setting.strip() in from_picture or "naturalWidth" in setting, (
            "the wordmark is given a width of %r, which is not the picture's own: the only "
            "names taken from it here are %s\n%s"
            % (setting.strip(), sorted(from_picture) or "none", draw))
    assert "naturalWidth" in draw and "naturalHeight" in draw, (
        "the wordmark no longer takes its shape from the picture:\n%s" % draw)
    assert 'e.alt = "Pilgrim"' in draw, "the name is a picture with no name on it"

    rule = _rule(tmpl, ".blogo")
    assert rule.get("width") == "auto", (
        "the wordmark's rule names a width rather than taking the drawing's: %s" % rule)
    assert "height" not in rule, (
        "the wordmark's height is in the stylesheet as well as in geometry: %s" % rule)
    assert rule.get("pointer-events") == "none", (
        "the name answers the pointer, though nothing about it is a choice: %s" % rule)
    # THE PICTURE IS NOT INKED; THE BOX BESIDE IT IS. The artwork is one tan colour with an
    # alpha channel and is used as a mask over a flat fill, because a filter would land NEAR the
    # seat table's grey and a mask lands ON it. This rule used to refuse a mask outright, which
    # was right while nothing re-inked the name; what it was guarding against is an accidental
    # re-ink, so what it asks now is that the one deliberate one uses the board's NAMED grey --
    # a literal here would be the second nearly-identical grey the palette's own note warns of.
    assert "mask" not in str(rule), (
        "the picture itself is masked; the ink is a box of its own: %s" % rule)
    ink = _rule(tmpl, "#logoink")
    assert ink.get("mask-size") == "100% 100%", (
        "the ink is not stretched to the box the picture measured, so its shape is a guess: %s"
        % ink)
    # THE MASK'S SOURCE IS SET IN THE DRAWING AND NOT IN THE STYLESHEET, because it is the same
    # data URI the picture is given -- one source for both, so the ink cannot be masked by a
    # different file than the one that sized it.
    assert "maskImage" in draw and 'url(" + src + ")' in draw, (
        "the ink is masked by something other than the picture's own source:\n%s" % draw)
    assert ink.get("background") == "var(--caption)", (
        "the wordmark is inked in %r rather than the board's own caption grey, which is the "
        "colour it was asked to match" % ink.get("background"))

    # ---- AND EVERY CANVAS THE GAME IS PLAYED ON HAS ROOM FOR IT, asked of the real list
    # because geometry never sees it -- the canvases are a build input, which is exactly why the
    # fit cannot be asserted in check().
    #
    # MEASURED AT THE DRAWN SIZE, from the file rather than from a number: the width is the
    # drawing's and this is the one place that may know it.
    from PIL import Image
    cuts = sorted((ROOT / "ui" / "board_v2" / "logo").glob("pilgrim_logo_v*"))
    assert cuts, "there is no wordmark on disk"
    w, h = Image.open(cuts[-1]).size
    drawn = d["logo"]["height"] * w / h
    for canvas in _canvas_check().canvases():
        free = canvas["w"] - d["canvas"]["width"]
        assert free >= d["logo"]["x"] + drawn + d["gap"], (
            "on the %d x %d canvas the free column is %d and the wordmark needs %d with its own "
            "margin and a gap before the module -- so the name would run under the board"
            % (canvas["w"], canvas["h"], free, d["logo"]["x"] + drawn + d["gap"]))



@needs_node
def test_the_round_starts_where_the_map_does_and_the_season_is_carried(tmpl, geo, gen):
    """TWO LINES IN THE RIGHT-HAND COLUMN: the game's clock, and what follows from it.

    THE ROUND IS THE STATUS LINE'S OWN TYPE IN ITS OWN COLOUR. The same size and leading as the
    sentence beside it, so the two read as one row of words rather than a heading and a caption;
    gold, because this is the game's clock and not the turn's question.

    AND IT IS LEFT-ALIGNED NOW, WHICH IS THE CHANGE. It used to end at the canvas edge inside a
    box as wide as a frame the board stopped drawing, so where the WORDS began moved with how
    long they were -- "Round: 9" and "Round: 12" started two characters apart. Pinned to the
    control column's axis, the first letter sits over the map below it.

    THE SEASON'S FOOTNOTE IS CARRIED, NOT COUNTED, AND THAT IS NOT PEDANTRY. The season ends
    when the ship reaches a pilgrimage site; configs/ship.json puts those at 4, 8, 13, 17, 21
    and 0, so the seasons run 4, 4, 5, 4, 4, 5 rounds. timing.json's `rounds_per_season` says 3,
    and pilgrim/rules/timing.py calls its own round-cadence check legacy in the docstring -- so
    a page that divided by a cadence would print a confident wrong number. Measured on
    conversions_2p at round 2: the ship says three more rounds, the cadence says one.

    AND NOTHING AT ALL WHEN THE FIELD IS ABSENT, because zero is a real answer meaning THIS
    round. A board printing "0" for "this recording predates the field" would be announcing a
    season end nobody has reached.

    Falsify: right-align the round again; size it from anything but the status line; divide a
    round number by a cadence anywhere on the page; print a zero for a missing field.
    """
    draw = _code(_function(tmpl, "drawRound"))
    # THE STATUS LINE'S OWN NUMBERS, not a size that happens to equal them today.
    assert "S.size" in draw and "px(S.line)" in draw and "GEO.status" in draw, (
        "the round is sized from something other than the status line, so the two agree only "
        "while two numbers happen to match:\n%s" % draw)
    assert 'color: "var(--line)"' in draw, "the round has stopped being the board's gold"
    # AND NO LEFT OF ITS OWN, because the column's axis is placeControlColumn's to know.
    assert "textAlign" not in draw and "GEO.buildings.width" not in draw, (
        "the round is right-aligned inside a box again, so where its first letter falls moves "
        "with how long the number is:\n%s" % draw)
    place = _code(_function(tmpl, "placeControlColumn"))
    assert 'getElementById("roundline")' in place and "round.style.left = box.style.left" in place, (
        "the round is not pinned to the control column's own left edge:\n%s" % place)

    # ---- THE SEASON IS READ AND NOT WORKED OUT. No cadence, no modulo, no division.
    body = _code(tmpl)
    for sum_it_up in ("roundsPerSeason", "rounds_per_season", "seasonLength"):
        assert sum_it_up not in body, (
            "the page carries `%s`, which is the legacy cadence the engine's own docstring "
            "warns against" % sum_it_up)
    assert "BUILDINGS.roundsToSeasonEnd" in draw, (
        "the season line does not read the number the recording carries:\n%s" % draw)
    assert not re.search(r"roundsToSeasonEnd[^;]*[%/]", draw), (
        "the page is doing arithmetic on the season clock rather than printing it:\n%s" % draw)

    # ---- AND THE THREE THINGS IT CAN SAY, RUN.
    said = _node("\n".join([
        "var SAID = [];",
        "var BUILDINGS = {round: 2, roundsToSeasonEnd: 0};",
        "var GEO = {status: {y: 10, height: 29, size: 18, line: 22},"
        " lines: {setup: %s}};" % json.dumps(gen.G.as_dict()["lines"]["setup"]),
        # WHETHER THE GAME HAS BEGUN, which this builder has to ask now. The opening sits
        # inside round 1, so the number alone cannot say that a round has started. Null is
        # a game under way, which is every case below but the last.
        "var SETUP = null;",
        "function px(n){ return n + 'px'; }",
        "function el(tag, cls, css){ var e = {textContent: '', style: {}, id: ''};"
        "  SAID.push(e); return e; }",
        "var document = {getElementById: function(){ return null; }};",
        # A BUILDER TAKES ITS OWN LAST OUTPUT DOWN BEFORE IT RUNS, now that it runs more than
        # once -- a decision sent from the board draws the position that came back. There is no
        # DOM in here to take anything down from, and what is under test is the words, so the
        # sweep is a no-op rather than the sandbox growing a document.
        "function unbuild(){}",
        _function(tmpl, "drawRound"),
        "function at(n){ SAID = []; SETUP = null; BUILDINGS.roundsToSeasonEnd = n;"
        "  drawRound(); return SAID.map(function(e){ return e.textContent; }); }",
        "function opening(){ SAID = []; SETUP = {seat: 0};"
        "  BUILDINGS.roundsToSeasonEnd = 3; drawRound();"
        "  return SAID.map(function(e){ return e.textContent; }); }",
    ]), "({none: at(null), zero: at(0), one: at(1), three: at(3), setup: opening()})")

    assert said["none"] == ["Round: 2"], (
        "a recording with no season field still printed a footnote: %s" % said["none"])
    assert said["zero"][1] == "Season ends this round", (
        "zero prints as a number rather than as what it means: %r" % said["zero"][1])
    assert said["one"][1] == "Season ends next round", (
        "one prints as %r" % said["one"][1])
    assert said["three"][1] == "Season ends in 3 rounds", (
        "three prints as %r" % said["three"][1])

    # ---- AND BEFORE THE FIRST TURN IT DOES NOT ANNOUNCE A ROUND AT ALL.
    #
    # The opening -- name a start player, then one sow per seat -- happens inside round 1,
    # so this line read "Round: 1" from the moment the game was dealt: a round whose first
    # turn nobody had taken, announced as under way. The word REPLACES the number rather
    # than joining it, because "Setup -- Round: 1" is two answers to one question.
    assert said["setup"][0] == gen.G.as_dict()["lines"]["setup"], (
        "the round line says %r during the opening rather than geometry's one word for it"
        % said["setup"][0])
    assert "Round" not in said["setup"][0], (
        "the opening still announces a round beside the word for not having started: %r"
        % said["setup"][0])
    # AND THE SEASON FOOTNOTE STAYS UNDER IT, because how far the ship has to go is true of
    # the game from the moment it is dealt -- it is not a claim about a round having begun.
    assert said["setup"][1] == "Season ends in 3 rounds", (
        "the opening lost the season footnote: %s" % said["setup"])

    # ---- AND THE GENERATOR HANDS IT OVER, with the recording's own answer.
    stack = page_dressing.dress(gen, "Buildings", gen.building_stack())["made"]
    assert "roundsToSeasonEnd" in stack, (
        "the generator does not pass the season clock, so the footnote never draws: %s"
        % sorted(stack))
    rec = json.loads((ROOT / "ui" / "board_v2" / "buildings" / "recordings"
                      / "building_state.json").read_text(encoding="utf-8"))
    assert stack["roundsToSeasonEnd"] == rec["rounds_to_season_end"], (
        "the generator changed the number on the way through: %s against %s"
        % (stack["roundsToSeasonEnd"], rec["rounds_to_season_end"]))
    # AND IT IS THE SHIP'S ANSWER AND NOT THE CADENCE'S, which is the whole point of carrying it.
    cadence = json.loads((ROOT / "configs" / "timing.json").read_text(encoding="utf-8"))
    naive = -rec["round"] % int(cadence["rounds_per_season"])
    assert rec["rounds_to_season_end"] != naive, (
        "the recorded answer (%s) equals what the legacy cadence would have said, so this "
        "recording cannot tell the two apart -- pick a round where they differ"
        % rec["rounds_to_season_end"])


def test_looking_and_acting_are_in_two_frames(pool, geo, tmpl):
    """THE MAP IS A VIEW OF THE BOARD. REDO AND CONFIRM ARE THINGS YOU DO TO A TURN.

    One frame around each kind is the only thing on this board that separates looking from
    acting, and it costs nothing to say: the marks were going to stand in frames anyway, and
    where the break falls is the whole of the statement.

    READ OFF THE PUBLISHED ORDER, NOT TYPED. The first mark stands alone and the rest share the
    second frame, so a fourth control added to the row joins the acting group without anything
    in the page changing -- and nothing here hard-codes which three they are.

    AND THE MARKS GO INTO THE FRAMES, which is not the same claim. controlStack can group them
    perfectly and drawMarks can still append all three to the column, leaving two empty frames
    and three marks floating over them at the right coordinates. That looked correct in a
    screenshot taken at the opening settings.

    Falsify: one frame round all three; a frame each; put the map in with the turn controls;
    append the marks to the column instead of to the frame that holds them.
    """
    R = pool["row"]
    order = geo.as_dict()["marks"]["row"]
    held = [p["names"] for p in sorted(R["plates"], key=lambda p: p["top"])]
    assert len(held) == 2, (
        "the column is built from %d frames rather than two, so it is not saying which of the "
        "three is a different kind of thing: %s" % (len(held), held))
    assert held[0] == order[:1], (
        "the first frame holds %s where the first mark of the published order is %s"
        % (held[0], order[:1]))
    assert held[1] == order[1:], (
        "the second frame holds %s where the rest of the published order is %s"
        % (held[1], order[1:]))
    # AND BOTH KINDS ARE ACTUALLY REPRESENTED, so the split is not two frames one of which is
    # empty, or all three in the first with a frame drawn round nothing.
    assert held[0] and len(held[1]) >= 2, (
        "one of the two frames holds fewer than it should: %s" % held)

    # ---- AND EACH MARK IS BUILT INTO THE FRAME THAT HOLDS IT.
    drawn = _code(_function(tmpl, "drawMarks"))
    # A SPELLING CLAIM, AND SAID TO BE ONE. What this wants to assert is that each mark is a
    # CHILD of its frame, and this lane has no document to ask. `holder[name] = frame` is the
    # one line that makes it true, so it is pinned exactly -- a mutation that pointed holder at
    # the column instead left every other shape in here intact and passed.
    assert "holder[name] = frame;" in drawn, (
        "the frames are built but nothing puts a mark inside one, so they would be drawn empty "
        "with the marks floating over them:\n%s" % drawn)
    assert re.search(r'el\("div", "mark",.*?\}, holder\[name\]\)', drawn, re.S), (
        "the marks are appended to something other than the frame that holds them, so the "
        "frames would be drawn empty and the marks would float over them:\n%s" % drawn)


@needs_node
def test_the_control_column_spaces_its_marks_by_ink_top_to_bottom(pool, geo, tmpl):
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

    # WITHIN A FRAME AND NOT DOWN THE WHOLE COLUMN. A mark's top is relative to the plate it
    # stands in, so a flat walk of the three would read the foot of the first frame as the head
    # of the second and call the difference a gutter.
    at = {r["name"]: r for r in rects}
    gaps = []
    for plate in R["plates"]:
        held = [at[n] for n in plate["names"]]
        gaps += [round(held[i + 1]["top"] - (held[i]["top"] + held[i]["height"]), 9)
                 for i in range(len(held) - 1)]
    assert gaps, "no frame holds two marks, so nothing here measures a gutter at all"
    assert set(gaps) == {round(R["gutter"], 9)}, (
        "the drawings are %s apart against a gutter of %g" % (gaps, R["gutter"]))

    pad = geo.as_dict()["marks"]["pad"]
    assert abs(R["gutter"] - 2 * pad) < 1e-9, (
        "the gutter is %g against a pad of %g" % (R["gutter"], pad))

    # THE COLUMN IS AS WIDE AS ITS WIDEST DRAWING PLUS ITS OWN PAD AT EACH EDGE, and every
    # drawing is centred across it. A column of frames each as wide as their own contents would
    # be a ragged edge beside a column of building sites that is not.
    pad0 = geo.as_dict()["marks"]["pad"]
    wide = max(r["width"] for r in rects)
    assert abs(R["width"] - (wide + 2 * pad0)) < 1e-9, (
        "the column is %g wide against a widest drawing of %g and a pad of %g"
        % (R["width"], wide, pad0))
    for r in rects:
        want = round((R["width"] - r["width"]) / 2)
        assert abs(r["left"] - want) < 1e-9, (
            "%s sits %g across its frame where centring it puts it at %g"
            % (r["name"], r["left"], want))

    # AND EACH FRAME IS ITS OWN DRAWINGS PLUS THE SAME PAD, top and bottom.
    for plate in R["plates"]:
        held = [at[n] for n in plate["names"]]
        ink = sum(r["height"] for r in held) + (len(held) - 1) * R["gutter"]
        assert abs(plate["height"] - (ink + 2 * pad0)) < 1e-9, (
            "the frame holding %s is %g tall against %g of drawing and a pad of %g"
            % (plate["names"], plate["height"], ink, pad0))

    # AND THE TWO FRAMES ARE THE BOARD'S OWN GAP APART, which is what the duty cards keep
    # between themselves. Looking and acting are two things, not two halves of one.
    tops = sorted(R["plates"], key=lambda p: p["top"])
    between = [round(tops[i + 1]["top"] - (tops[i]["top"] + tops[i]["height"]), 9)
               for i in range(len(tops) - 1)]
    assert set(between) == {round(geo.as_dict()["gap"], 9)}, (
        "the frames are %s apart against the board's gap of %g"
        % (between, geo.as_dict()["gap"]))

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

    # AND AT EVERY MARK SIZE, because the column's width follows the icons slider.
    #
    # ACROSS RATHER THAN ALONG, which is what turning the row into a column changed here. A row
    # is as wide as its drawings laid end to end with a gutter between each; a column is as wide
    # as its WIDEST drawing and no wider, with its own pad at either edge. The sum is what this
    # used to assert and it is now the wrong arithmetic for the right reason.
    pad1 = geo.as_dict()["marks"]["pad"]
    for z, v in pool["rowSized"].items():
        want = max(v["drawn"]) + 2 * pad1
        assert abs(v["width"] - want) < 1e-9, (
            "at a mark of %s the column is %g wide where its widest drawing and its pads come "
            "to %g" % (z, v["width"], want))
        # AND THE COLUMN'S OWN HEIGHT IS ITS FRAMES PLUS THE BOARD'S GAP BETWEEN THEM, which is
        # the measurement the row had no equivalent of: a row's height was one drawing.
        frames = sum(pl["height"] for pl in v["plates"])
        tall = frames + (len(v["plates"]) - 1) * geo.as_dict()["gap"]
        assert abs(v["height"] - tall) < 1e-9, (
            "at a mark of %s the column is %g tall where its frames and the gap between them "
            "come to %g" % (z, v["height"], tall))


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
            "gap": geo.as_dict()["gap"],
            "marks": {"pad": geo.as_dict()["marks"]["pad"], "order": order,
                      "row": list(geo.as_dict()["marks"]["row"])}}),
        "var LIFT = %d;" % _lift(geo),
        "var SHAPES = %s;" % json.dumps(shapes),
        "var OPTICAL = {};" ,
        "var IMAGES = %s;" % json.dumps(images),
        _function(tmpl, "lifted"), _function(tmpl, "markIcon"), _function(tmpl, "inkRect"), _function(tmpl, "controlStack"),
        "function readOut(){ var c = controlStack(%g);"
        " return {rects: c.rects, gutter: c.gutter, plates: c.plates}; }"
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
    # AND THE COLUMN IS STILL EVEN WITH ONE BORROWED MARK IN IT. Down rather than across now,
    # and within a frame: a borrowed drawing measured as a square would be the wrong HEIGHT, and
    # every mark under it in the same frame would sit that much out.
    gaps = []
    for plate in got["plates"]:
        held = [got["rects"][n] for n in plate["names"]]
        gaps += [round(held[i + 1]["top"] - (held[i]["top"] + held[i]["height"]), 9)
                 for i in range(len(held) - 1)]
    assert gaps, "no frame holds two marks, so the borrowed slot's height changes no gap"
    assert set(gaps) == {round(got["gutter"], 9)}, (
        "with one mark borrowing a drawing the column is %s apart against a gutter of %g"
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


def test_the_column_paints_nothing_and_its_two_frames_are_the_duty_plates(tmpl):
    """THE COLUMN PAINTS NOTHING AND THE TWO FRAMES IN IT PAINT EVERYTHING.

    LOST ONCE ALREADY, which is worth recording here rather than in a commit nobody re-reads.
    This guard was written when each control carried its own ground, and it was deleted by a
    slice-and-replace whose two anchors sat either side of it -- the third time this file has
    lost a test that way.

    IT HAS BEEN ALL THREE STATES AND THE TOKEN SURVIVED EACH. First a panel holding three marks,
    sharing `--plate-ground` with the duty frames so the row and the wheel could not drift into
    two materials. Then nothing at all: the Take Tithe box it was paired with went, a lone plate
    with nothing to pair with reads as a leftover, and cream marks have all the contrast they
    need on the board's own black. Now two frames again, standing beside two duty cards -- but
    they do not reach for the token, they carry `.iplate` and ARE duty plates, which is the move
    the hire press made when it left this row.

    SO THE CLAIM IS NARROWER AND STRONGER. The container paints nothing, the frames paint only
    what `.iplate` already says, no control draws a ground of its own, and nothing pays for a
    border any more -- PANEL_BORDER corrected a mark centred in a padding box with no edge, and
    there are real edges now.

    Falsify: give the container a background or a border; restate `.iplate`'s paint on
    `.cplate`; bring PANEL_BORDER back; let a control draw a ground with `::before`.
    """
    root = _rule(tmpl, ":root")
    ground = root.get("--plate-ground")
    assert ground, "there is no --plate-ground token for the duty frames to share"
    assert "var(--tile-alpha)" in ground and "var(--plate)" in ground, (
        "the shared ground no longer goes through the numbers somebody would tune: %s" % ground)

    frame = _rule(tmpl, ".iplate")
    assert frame.get("background") == "var(--plate-ground)", (
        "the duty frame no longer reads the shared ground: %s" % frame)

    column = _rule(tmpl, ".crow")
    for gone in ("background", "border", "border-radius"):
        assert gone not in column, (
            "the control column is drawing a %s again: %s" % (gone, column))
    assert column.get("position") == "absolute", (
        "the control column has stopped being a placed rectangle: %s" % column)
    assert ".cbox{" not in tmpl, (
        "the panel rule is back, and nothing has worn it since that column became a line")

    # AND THE PAINT IS THE FRAMES', NOT A SECOND OPINION ABOUT WHAT A FRAME LOOKS LIKE. The two
    # plates carry `.iplate`, so the border, the ground and the corner are the duty plates' own
    # and cannot drift from them -- the move the hire press made when it left this row.
    drawn = _code(_function(tmpl, "drawMarks"))
    assert '"iplate cplate"' in drawn, (
        "the column's frames are not duty plates, so their edge and ground are a second "
        "opinion about what a frame on this board looks like:\n%s" % drawn)
    plate = _rule(tmpl, ".cplate") if ".cplate{" in tmpl else {}
    for own in ("background", "border", "border-radius"):
        assert own not in plate, (
            "`.cplate` restates the duty plate's own `%s` rather than inheriting it: %s"
            % (own, plate))
    # AND THE MARKS TAKE THE POINTER THAT THE PLATE REFUSES. `.iplate` is scenery; these two
    # hold the only three controls on the board, and the drawing is what is pressed rather than
    # the frame around it.
    assert _rule(tmpl, "#controls .mark").get("pointer-events") == "auto", (
        "the marks inherit the duty plate's refusal of the pointer, so none of the three can "
        "be pressed at all")

    # IT PAYS FOR THE BORDER ACROSS AND NOT DOWN, which is not an inconsistency but the
    # difference between a term that moves everything by the same pixel and one that did not.
    # The width still carries it twice -- the panel's width and the centring inside it -- where
    # it shifts every mark alike and nothing can be read off it. The HEIGHT carried it too, and
    # there it came off the interior before the gaps were divided, so the two unspent pixels
    # collected under the last mark and the column's foot was deeper than its own spacing. A
    # photograph of the rendered column is what told the two apart; the arithmetic could not,
    # because the guard subtracted the same phantom the layout had added.
    # AND NOTHING PAYS FOR A BORDER ANY MORE. PANEL_BORDER was a correction for a mark centred
    # in a padding box whose edge was never drawn; the marks stand in real frames now and are
    # placed against each frame's own padding, so the term has nothing to correct. It is gone
    # rather than left at 1: a constant nothing reads is one that will be wrong unnoticed.
    # ASKED OF THE DECLARATION AND NOT OF THE WORD, because the page says in a note where the
    # constant went and why -- a note this would otherwise read as the thing it warns about.
    assert "var PANEL_BORDER" not in tmpl, (
        "PANEL_BORDER is back on the page, paying for an edge that `.iplate` draws now")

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
                       if re.search(r"\.(crow|cplate|seal|tmark|mmark)\b", sel)]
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

    A site's go-live round and the panel's effect, terms and build cost were 11, 12, 11 and 11
    -- four values that nothing distinguished except that they had been arrived at separately.
    They are the same kind of thing, small type under a name, and what tells them apart is
    colour, which already means something here. The redesign put them back as 13, 15, 14 and 14,
    which is the same fault in fresh numerals, and this is the guard that caught it.

    IT IS READ THROUGH A FUNCTION rather than taken from GEO at each site, because it is the one
    measurement on this board that depends on the SCREEN and not on the board: type that reads
    on a monitor does not on a laptop, and nothing in geometry.py can know which one somebody is
    sitting at. Unset means the geometry's own answer, so the slider is an override and not a
    second source of the number.

    AND IT IS SPENT ONCE, WHICH IS NOT HOW THIS WAS GUARDED BEFORE. It used to ask that each of
    the four draw sites CALL the reader: four calls, so four places a literal could come back,
    and the guard could only ever fail on the one it had been told to look at -- the mutation
    that put the go-live round back to a literal left four calls standing and the file counted
    its way to a pass. The size is published once as a custom property now and the four regions
    inherit it, so the claim is the stronger one: there is exactly one spend, and no rule in the
    region names a size of its own except a name.

    Falsify: give one of the four a size of its own; spend the property in a second place; read
    GEO.buildings.wordSize directly at a draw site; give GRID.word a number in the generator
    instead of None.
    """
    body = _code(tmpl)
    # ONE SPEND, AND IT IS IN THE PASS THAT RUNS EVERY RENDER. Published anywhere else and the
    # panel would open at whatever size the last drag left on the document.
    assert body.count('setProperty("--word-size"') == 1, (
        "the one size is spent %d times, so there are that many places for a literal to come "
        "back" % body.count('setProperty("--word-size"'))
    assert 'setProperty("--word-size"' in _code(_function(tmpl, "paintBuildingSites")), (
        "the size is not spent by the pass that runs every render, so a drag of the slider can "
        "leave the region at the size before it")
    assert "buildingWordSize()" in _code(_function(tmpl, "paintBuildingSites")), (
        "the spend does not go through the reader, so the slider is not what it pays out")

    # AND THE FOUR REGIONS TAKE IT AND NAME NOTHING. A size written into one of these rules is a
    # fifth value the slider would not move, which is the failure the one number exists to avoid.
    for sel, what in ((".bwhen", "a site's go-live round"),
                      (".binfo", "the panel the other three stand in"),
                      (".seasonline", "the season's footnote under the controls")):
        rule = _rule(tmpl, sel)
        assert rule.get("font-size") == "var(--word-size)", (
            "%s sizes itself as %r instead of taking the one size"
            % (what, rule.get("font-size")))
        assert "font" not in rule, (
            "%s uses the `font` shorthand, which cannot carry a custom property for the size "
            "without naming a family and a leading beside it: %s" % (what, rule))
    # NO RULE AT ALL IS THE STRONGEST FORM OF THIS, which is where the terms ended up: the
    # `.biterms,.bicost{font-size:14px}` that the redesign wrote is gone rather than corrected.
    for sel, what in ((".bibody", "the effect"), (".biterms", "the terms"),
                      (".bicost", "the build cost")):
        rule = _rule(tmpl, sel) if (sel + "{") in tmpl else {}
        assert "font-size" not in rule and "font" not in rule, (
            "%s names a size of its own rather than inheriting the panel's: %s" % (what, rule))

    # AND A NAME IS THE EXCEPTION, WHICH IS HALF THE TITLE OF THIS TEST. Both of them say their
    # own size out loud, so "no sizes in the region" cannot be what is being asked.
    assert "17.5px" in _rule(tmpl, ".bsite").get("font", ""), (
        "a building's name on its site no longer carries its own size, so the one number has "
        "quietly taken over a name as well")
    assert "21px" in _rule(tmpl, ".bititle").get("font", ""), (
        "the panel's name no longer carries its own size")

    # SCOPED TO THE DRAWING IT IS ABOUT. Asked of the whole template this caught a 15px in a
    # rule that has nothing to do with buildings -- a guard failing on a part of the page it was
    # never meant to speak for, which is worse than not asking at all.
    assert not re.search(r"\d+px/[\d.]+ Georgia", _code(_function(tmpl, "drawBuildings"))), (
        "the site writes a type size out beside the face instead of reading the shared one")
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
    """THE PANEL CROPS, AND A CROP IS WHAT THIS BOARD KEEPS LEARNING NOT TO DO.

    The panel stands in a duty frame, which is an `.art` and therefore `overflow:hidden`. Drag
    the words slider up and the longest effect in the catalogue runs past the bottom -- and the
    bottom is where the terms and the build cost are, so what is lost is the two lines the panel
    exists to carry.

    ALL TWELVE AND NOT THE ONE ON SCREEN. The slider is for choosing one size for the whole
    region, so "the building I am looking at fits" is not the question being asked.

    AND THE PROBE IS A PANEL, WHICH IS THE CLAIM THIS GREW. The measurement used to add seven
    geometry numbers together -- textTop, the effect's height, blockGap, the terms, lineGap and a
    line of cost, against the frame's own height -- and every one of them was a second copy of
    something the drawing also knew. The day the words moved into a flex panel with padding and
    a gap, all seven stopped describing anything and the sum still produced a number, which is
    the dangerous kind of wrong. So the probe wears the panel's own class and its own four
    children and the browser does the adding.

    Falsify: count only the selected building; stop counting; measure in a bare div again; add
    the depth up from constants; drop the term from the readout or from the colour that marks
    the readout as carrying a fault.
    """
    src = _code(_function(tmpl, "measureWordFit"))
    assert "rows.length" in src and "for (" in src, (
        "the fit is not measured over the whole catalogue:\n%s" % src)
    assert "offsetHeight" in src, (
        "the depth is worked out rather than measured, so it is a second opinion about what the "
        "browser will do with a wrapped line")

    # THE PROBE IS THE DRAWING. One class and four children, so the padding, the gaps, the
    # leading, the one word size and the name's own size all come from the stylesheet that draws
    # the real panel -- and there is nothing in here to keep in step with it.
    assert 'probe.className = "binfo"' in src, (
        "the probe is not a panel, so the padding and the gaps it measures are whatever a bare "
        "div has:\n%s" % src)
    for child in ("bititle", "bibody", "biterms", "bicost"):
        assert child in src, (
            "the probe has no `%s`, so the panel's depth is measured short by one block" % child)
    # AND NONE OF THE SEVEN NUMBERS CAME WITH IT.
    for gone in ("textTop", "blockGap", "lineGap", "termsW", "textLh", "B.textW", "costW"):
        assert gone not in src, (
            "the measurement still reads `%s`, which described the frame the panel replaced and "
            "describes nothing now" % gone)
    # AND THE COMPARISON ITSELF IS PINNED, because nothing here can run it. measureWordFit needs
    # a document to measure in and this lane has no browser, so the arithmetic is held by its
    # spelling: a threshold moved to any other number counts nothing and says nothing, and the
    # readout would go quiet exactly when it should speak.
    assert re.search(r"var over = deep - f\.height;", src), (
        "the overflow is no longer the panel's measured depth against the height of the frame it "
        "stands in:\n%s" % src)
    assert re.search(r"if \(over > 0\)\{", src), (
        "the threshold is not zero, so some amount of cut-off text is being allowed:\n%s" % src)
    assert "measureWordFit()" in _code(_function(tmpl, "paintBuildingPanel")), (
        "nothing asks the question where the size is spent")

    wire = _code(_function(tmpl, "wireGrid"))
    assert "WORDS_OVER" in wire, "the readout never mentions the words that would be cut off"
    m = re.search(r"tag\.style\.color = \((.*?)\)\s*\?", wire)
    assert m, "the readout no longer colours itself at all"
    terms = [t.strip() for t in m.group(1).split("||")]
    assert "WORDS_OVER" in terms, (
        "the readout does not colour itself when words are cut off, so the count is printed in "
        "the same grey as the numbers that are fine: %s" % terms)
    assert "paintBuildingPanel()" in wire, (
        "the slider redraws the sites but not the panel standing open over them, so the two end "
        "up at different sizes")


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
        # NO POSITION AND SO NO IMPLIED HIRE, for the reason the refusal guard below gives: this
        # is about what a card's words carry that its colour cannot, and whether every remaining
        # turn hires it is a fact about offers there are none of here.
        "function liveStillOffered(){ return []; }",
        _function(tmpl, "paysFor"),
        _function(tmpl, "hireIsImplied"),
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
def test_nothing_is_read_until_a_building_is_pressed_and_a_press_holds(tmpl):
    """THE BOARD NO LONGER CHOOSES WHAT YOU ARE READING, AND THAT IS THE CHANGE.

    It used to open on the most recently arrived building: the stack is sorted by the round a
    card arrives, so "the newest" was the lowest live card in it, asked as a fallback rather
    than seeded when the stack was built -- because the frame was drawn BEFORE the stack and a
    seeded selection made it right only by luck of ordering.

    THE FRAME IS GONE AND WITH IT THE QUESTION. The words open over the board on the site that
    was pressed, so there is no box standing empty waiting to be filled and nothing for the
    board to pick on your behalf. `newestLive` and `selectedBuilding` went with it.

    WHAT IS LEFT IS SMALLER AND HAS TO BE EXACT. Nothing is being read until you press a site; a
    press holds until you press another or close it; and the board asks the state rather than
    remembering what it drew. Reading is not taking -- a press grants nothing and costs nothing,
    which is why a card that has not arrived may be read like any other.

    Falsify: seed BUILDING_SEL anywhere; have pickBuilding keep the previous selection; stop
    repainting the sites, so the pressed one never shows its underline; have the panel draw a
    building when nothing is selected.
    """
    assert "function newestLive" not in tmpl and "function selectedBuilding" not in tmpl, (
        "the board still works out a building for you, which is the behaviour the panel "
        "replaced")
    assert re.search(r"^var BUILDING_SEL = null;$", tmpl, re.M), (
        "the selection does not open at nothing, so the board is reading something before "
        "anybody has pressed a site")
    for where in ("drawBuildings", "drawGrid", "paintBuildingSites"):
        assert "BUILDING_SEL =" not in _code(_function(tmpl, where)), (
            "%s assigns the selection, so what is being read depends on when the sites were "
            "last built" % where)
    panel = _code(_function(tmpl, "paintBuildingPanel"))
    assert "if (BUILDING_SEL === null) return;" in panel, (
        "the panel does not give up when nothing is selected, so it has to invent a building to "
        "show:\n%s" % panel)

    # AND THE TWO PRESSES, RUN. The repaint is stubbed, because what is being asked is what the
    # selection does and who is told about it -- not what anything draws.
    out = _node("\n".join([
        "var BUILDING_SEL = null;",
        "var CALLS = [];",
        'function render(){ CALLS.push("render"); }',
        _function(tmpl, "pickBuilding"),
        _function(tmpl, "closeBuildingPanel"),
        "function step(f){ CALLS = []; f(); return {sel: BUILDING_SEL, told: CALLS}; }",
    ]), "({opening: BUILDING_SEL,"
        "  first: step(function(){ pickBuilding('mill'); }),"
        "  second: step(function(){ pickBuilding('well'); }),"
        "  closed: step(function(){ closeBuildingPanel(); })})")

    assert out["opening"] is None, "something is being read before any site is pressed"
    assert out["first"]["sel"] == "mill", (
        "a press does not put that building in hand: %s" % out["first"])
    assert out["second"]["sel"] == "well", (
        "a second press does not replace the first, so two buildings would be being read at "
        "once: %s" % out["second"])
    assert out["closed"]["sel"] is None, (
        "closing the panel leaves the building selected, so its name keeps the underline that "
        "says it is being read: %s" % out["closed"])
    # AND THE BOARD IS TOLD, EVERY TIME, IN ONE WORD.
    #
    # THIS USED TO ASK FOR THE TWO DRAWINGS BY NAME and the press called them by hand. That was
    # one answer short: whether a one-action duty's second frame is SHOWN is also a fact about
    # which building is being read, and render() is where that is decided. So the press asks for
    # a repaint and the chain below is what holds the drawings to it.
    for key in ("first", "second", "closed"):
        assert out[key]["told"] == ["render"], (
            "%s tells %s rather than asking for one repaint" % (key, out[key]["told"]))
    paint = _code(_function(tmpl, "render"))
    for drawing in ("paintBuildingSites()", "paintBuildingPanel()"):
        assert drawing in paint, (
            "a repaint does not call %s, so a press on a site changes nothing a reader can "
            "see" % drawing)

@needs_node
def test_the_three_moments_a_hire_may_be_taken_in_are_the_engines_own(tmpl):
    """THE PAGE NAMES THEM BECAUSE ONLY THE PAGE KNOWS WHERE THE TURN STANDS.

    Nothing in a recording can say "the acolytes are up" -- that is a fact about the board being
    played, not about the game being recorded. So the three window names are written into the
    page, and the risk that creates is the one this guard exists for: a rename in
    pilgrim/rules/buildings.py would leave the page matching nothing at all, silently, and every
    building would simply stop having windows.

    ASKED AGAINST THE RECORDING AND NOT AGAINST THE ENGINE, deliberately. This lane runs without
    pilgrim importable; the recording is where the recorder wrote the engine's own list, and
    tests/test_hire_windows.py holds the recorder to the engine. Page to recording to engine,
    each link guarded by whichever lane can see both ends.

    AND THE ORDER IS LOAD-BEARING, which is why it is compared as a sequence. "Which is this
    building's LAST window" is the whole of the shimmer rule, and a list in another order
    answers it differently without failing anything else.

    Falsify: rename one of the three in the page; reorder them; read the names off the dict
    instead of the published order.
    """
    names = [_decl_tmpl("WINDOW_BEFORE_SOW"), _decl_tmpl("WINDOW_BEFORE_ACTION"),
             _decl_tmpl("WINDOW_END_OF_TURN")]
    names = [n.strip().strip('"').strip("'") for n in names]
    rec = json.loads((ROOT / "ui" / "board_v2" / "buildings" / "recordings"
                      / "building_state.json").read_text(encoding="utf-8"))
    assert names == rec["hire_window_names"], (
        "the page names the moments %s where the engine's recording names %s, so the page would "
        "match nothing and no building would have a window at all"
        % (names, rec["hire_window_names"]))

    # AND THE WINDOWS COVER THE CATALOGUE, which is what makes "its last window" always defined.
    everywhere = set()
    for name in rec["hire_window_names"]:
        everywhere |= set(rec["hire_windows"][name])
    cat = json.loads((ROOT / "configs" / "buildings.json").read_text(encoding="utf-8"))
    assert everywhere == {str(e["id"]) for e in cat["catalogue"]}, (
        "the windows do not cover the catalogue, so some building has no last moment and can "
        "never be urgent: %s" % sorted(everywhere ^ {str(e["id"]) for e in cat["catalogue"]}))

    # ---- WHERE THE TURN STANDS, RUN OVER THE STATES A TURN PASSES THROUGH.
    out = _node("\n".join([
        'var GEO = {livePhase: "action"};',
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: "sow", lifted: false, hand: [], slot: null, tithe: null};',
        'var TITHE_SLOT = "tithe";',
        "var WALK = {at: null};",
        "function sowNode(){ return null; }",
        "function askedIn(){ return null; }",
        "function declinableSkip(){ return false; }",
        "var WINDOW_BEFORE_SOW = %s;" % _decl(tmpl, "WINDOW_BEFORE_SOW"),
        "var WINDOW_BEFORE_ACTION = %s;" % _decl(tmpl, "WINDOW_BEFORE_ACTION"),
        "var WINDOW_END_OF_TURN = %s;" % _decl(tmpl, "WINDOW_END_OF_TURN"),
        _function(tmpl, "committable"),
        _function(tmpl, "sowDone"),
        _function(tmpl, "hireMoment"),
        "function at(st){ S.phase = st.phase || 'sow'; S.lifted = !!st.lifted;",
        "  S.hand = new Array(st.held || 0).fill('p1'); S.slot = st.slot || null;",
        "  S.tithe = st.tithe || null; return hireMoment(); }",
    ]), "({untouched: at({}),"
        "  holding: at({held: 2}),"
        "  lastDown: at({lifted: true}),"
        "  acting: at({phase: 'action', lifted: true}),"
        "  chosen: at({phase: 'action', lifted: true, slot: 'actionA'}),"
        "  titheHalfPicked: at({phase: 'action', lifted: true, slot: 'tithe'}),"
        "  titheWhole: at({phase: 'action', lifted: true, slot: 'tithe', tithe: 'stone'})})")

    assert out["untouched"] == "before_sow", (
        "before anything is lifted the turn is not at its first moment: %s" % out["untouched"])
    # THE SOW IS NOT A MOMENT, WHICH IS THE CORRECTION THIS RULE WAS BUILT ON. `before_sow` means
    # BEFORE the acolytes come up; from the first one lifted to the last one down there is no
    # window at all, and a null here is what keeps the hire press and the light off the board.
    assert out["holding"] is None, (
        "a hand in the air is reported as the moment %r, so a hire could be offered inside a "
        "sow" % out["holding"])
    assert out["lastDown"] == "before_action", (
        "the sow finished and the turn is at %r rather than the moment before the action"
        % out["lastDown"])
    assert out["acting"] == "before_action"
    assert out["chosen"] == "end_of_turn", (
        "a chosen duty does not put the turn at its end: %s" % out["chosen"])
    # AND HALF A TITHE IS NOT A CHOICE, which committable() already knows and this inherits
    # rather than restates: picking the box without picking the resource commits nothing.
    assert out["titheHalfPicked"] == "before_action", (
        "a tithe box with no resource in it ends the turn, so the last window would open on a "
        "choice that has not been made: %s" % out["titheHalfPicked"])
    assert out["titheWhole"] == "end_of_turn"


def test_a_hire_wears_your_colour_all_turn_and_the_light_is_not_about_money(tmpl, gen):
    """TWO FACTS, TWO PLACES, AND NEITHER HAS TO BE READ AGAINST THE OTHER.

    The engraving says who OWNS a building. The name says whether YOU hired it this turn. A
    building taken off an opponent therefore shows their hue in the picture and yours in the
    word, which no single channel could have said.

    AND IT HOLDS FOR THE WHOLE TURN. A hire is paid for once; that you hold it does not stop
    being true when the ability is spent, so the colour is keyed on the hire and on nothing
    else. Keying it on "can still be used" would take your own purchase away from you halfway
    through the turn you bought it for.

    THE LIGHT IS NOT ABOUT MONEY, which is a decision and is written here so it can be argued
    with. A window closing is a fact about the TURN. The hire press is already absent when the
    engine would refuse the price -- that is what says you cannot pay -- while the light says
    you are running out of time to. Brewery and Mint can swap a player into affording a hire
    inside the same moment, so a light that went out while they were briefly short would hide
    the one thing worth knowing.

    Falsify: key the colour on inEffectFor, or on windowPassed; light a building the viewer
    already holds; gate the light on `usable` or on hireableNow.
    """
    paint = _code(_function(tmpl, "paintBuildingSites"))
    assert "hiredThisTurn(b, S.seat)" in paint, (
        "the name's colour is not keyed on the hire, so it says something else:\n%s" % paint)
    assert "--hired-ink" in paint and "ENGRAVING_SWATCH" in paint, (
        "the hired name takes no colour from the engraving palette, so it is either the robes' "
        "hue or a fifth one nobody chose:\n%s" % paint)
    # NOT THE OTHER TWO. inEffectFor ends when a window closes and windowPassed is the window
    # itself; either would take the colour away mid-turn.
    assert "inEffectFor" not in paint, (
        "the sites read inEffectFor, so a hire stops being yours when its moment goes:\n%s"
        % paint)
    assert "heldBy(b, S.seat)" in paint, (
        "the light does not exclude what the viewer already holds, so it would mark a building "
        "they cannot hire as a last chance to hire it:\n%s" % paint)
    # AND THE LIGHT ASKS NEITHER THE PRICE NOR THE PRESS.
    for money in ("usable", "hireableNow"):
        assert money not in paint, (
            "the light consults `%s`, so a window closing goes unannounced whenever the player "
            "is briefly short of the price:\n%s" % (money, paint))

    # ---- AND THE RULE OF PRECEDENCE, READ OFF THE STYLESHEET. Same specificity, so the order
    # in the file IS the rule: not arrived cannot have been hired, and donated beats everything.
    style = tmpl.index("<style")
    where = [tmpl.index(sel, style) for sel in
             (".bsite.upcoming .bname", ".bsite.hired .bname", ".bsite.donated .bname")]
    assert where == sorted(where), (
        "the name's three colours are not in precedence order, so a donated building could wear "
        "a hire's colour or a hire could be overruled by a round it has already reached")
    assert "var(--hired-ink" in _rule(tmpl, ".bsite.hired .bname").get("color", ""), (
        "the hired name does not take the per-site property, so every seat's hire is one hue")

    # ---- AND THE PAGE IS HANDED THE WINDOWS AT ALL.
    stack = page_dressing.dress(gen, "Buildings", gen.building_stack())["made"]
    for key in ("hireWindowNames", "hireWindows"):
        assert key in stack, (
            "the generator does not hand the page `%s`, so no building has a window and nothing "
            "is ever a last chance: %s" % (key, sorted(stack)))
    assert stack["hireWindowNames"], "the moments arrive empty, so the order is unreadable"
    assert set(stack["hireWindows"]) == set(stack["hireWindowNames"]), (
        "the windows and the names disagree about which moments exist: %s against %s"
        % (sorted(stack["hireWindows"]), stack["hireWindowNames"]))


@needs_node
def test_the_light_is_the_last_moment_a_building_can_be_taken(tmpl):
    """A LIGHT ON EVERY BUILDING YOU COULD TAKE IS A LIGHT THAT SAYS "THIS BOARD HAS BUILDINGS".

    Eighteen of the twenty-four may be hired in the moment before the action. Lighting all of
    them would be decoration; what the player cannot see for themselves is TIME running out, so
    the light is the last moment a building can be taken and not merely a moment it can.

    GUILD IS THE CASE THAT PROVES IT. It may be hired at all three moments, so it is never
    urgent until the third -- and a rule that lit "whatever is takeable" would light it from the
    opening. Dormitory has one moment and is therefore urgent for the whole of it.

    AND NOTHING IS URGENT DURING THE SOW, because nothing may be taken during the sow at all.

    THE WINDOWS COME FROM THE RECORDING, so this asks the rule against the engine's real list
    rather than a hand-made one that could agree with a mistake.

    Falsify: light whatever is open rather than what is closing; use the first window instead of
    the last; light something during the sow; light a building the viewer already holds.
    """
    rec = json.loads((ROOT / "ui" / "board_v2" / "buildings" / "recordings"
                      / "building_state.json").read_text(encoding="utf-8"))
    out = _node("\n".join([
        'var GEO = {livePhase: "action"};',
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: "sow", lifted: false, hand: [], slot: null, tithe: null};',
        'var TITHE_SLOT = "tithe";',
        "var WALK = {at: null};",
        "function sowNode(){ return null; }",
        "function askedIn(){ return null; }",
        "function declinableSkip(){ return false; }",
        "var BUILDINGS = {hireWindowNames: %s, hireWindows: %s};"
        % (json.dumps(rec["hire_window_names"]), json.dumps(rec["hire_windows"])),
        "var WINDOW_BEFORE_SOW = %s;" % _decl(tmpl, "WINDOW_BEFORE_SOW"),
        "var WINDOW_BEFORE_ACTION = %s;" % _decl(tmpl, "WINDOW_BEFORE_ACTION"),
        "var WINDOW_END_OF_TURN = %s;" % _decl(tmpl, "WINDOW_END_OF_TURN"),
        _function(tmpl, "committable"),
        _function(tmpl, "sowDone"),
        _function(tmpl, "hireMoment"),
        _function(tmpl, "hireWindowsOf"),
        _function(tmpl, "windowOpenNow"),
        _function(tmpl, "lastChanceNow"),
        "var IDS = %s;" % json.dumps(sorted(
            set().union(*(set(v) for v in rec["hire_windows"].values())))),
        "function sweep(st){ S.phase = st.phase || 'sow'; S.lifted = !!st.lifted;",
        "  S.hand = new Array(st.held || 0).fill('p1'); S.slot = st.slot || null;",
        "  var lit = [], open = [];",
        "  IDS.forEach(function(id){ var b = {id: id};",
        "    if (lastChanceNow(b)) lit.push(id);",
        "    if (windowOpenNow(b)) open.push(id); });",
        "  return {lit: lit, open: open}; }",
    ]), "({opening: sweep({}),"
        "  sowing: sweep({held: 2}),"
        "  beforeAction: sweep({phase: 'action', lifted: true}),"
        "  endOfTurn: sweep({phase: 'action', lifted: true, slot: 'actionA'})})")

    names = rec["hire_window_names"]
    last_of = {}
    for b in sorted(set().union(*(set(v) for v in rec["hire_windows"].values()))):
        last_of[b] = [n for n in names if b in rec["hire_windows"][n]][-1]

    # ---- EVERY BUILDING IS URGENT IN EXACTLY ONE OF THE THREE, which is the claim that holds
    # the rule together: it has a last window, and only one.
    seen: dict = {}
    for moment, key in zip(names, ("opening", "beforeAction", "endOfTurn")):
        for b in out[key]["lit"]:
            seen.setdefault(b, []).append(moment)
    assert all(len(v) == 1 for v in seen.values()), (
        "some building is urgent at more than one moment: %s"
        % {k: v for k, v in seen.items() if len(v) > 1})
    assert set(seen) == set(last_of), (
        "%s are never urgent at any moment, so their window closes without being announced"
        % sorted(set(last_of) - set(seen)))

    # ---- AND IT IS THE LAST ONE AND NOT THE FIRST. Named buildings rather than a formula: a
    # loop recomputing "the last of its windows" would agree with the page's own mistake.
    assert "guild" in out["endOfTurn"]["lit"], (
        "Guild is not urgent at the end of the turn, which is its last moment")
    for earlier in ("opening", "beforeAction"):
        assert "guild" not in out[earlier]["lit"], (
            "Guild is urgent at %s, though it may still be taken later -- which is the "
            "difference between 'takeable' and 'last chance'" % earlier)
        assert "guild" in out[earlier]["open"], (
            "Guild is not even takeable at %s, so this case proves nothing" % earlier)
    assert "dormitory" in out["opening"]["lit"], (
        "Dormitory has one moment and is not urgent during it")
    assert "library" in out["endOfTurn"]["lit"] and "library" not in out["opening"]["lit"]

    # ---- AND NOTHING AT ALL DURING THE SOW.
    assert out["sowing"]["lit"] == [] and out["sowing"]["open"] == [], (
        "%d buildings are lit or open with acolytes in hand, though nothing may be hired from "
        "the first one lifted until the last one lands"
        % (len(out["sowing"]["lit"]) + len(out["sowing"]["open"])))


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
    # THE HIRE CLAUSE MOVED AND DID NOT GO. `heldBy` answers "is it theirs", which nothing in a
    # turn undoes, and this asks that question and then closes the window over it. The clause is
    # still asserted, at the address it now lives at.
    assert "heldBy(" in src, (
        "the predicate no longer asks whose building it is, so it is half the rule:\n%s" % src)
    assert "hiredBy" in _code(_function(tmpl, "heldBy")), (
        "whose-building-is-it has no hire clause, so a hire is not ownership anywhere")

    answers = _node("\n".join([
        'var GEO = {players: [{id: "p1"}, {id: "p2"}, {id: "p3"}, {id: "p4"}],',
        '           sowPhase: "sow", livePhase: "action"};',
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: "sow", lifted: false, slot: null, tithe: null};',
        'var TITHE_SLOT = "tithe";',
        'var BUILDINGS = {startOfTurn: ["dormitory"], endOfTurn: ["library"],',
        '                 routes: ["cloisters"]};',
        "var BUILDING_DONATED_IN_EFFECT = %s;" % _decl(tmpl, "BUILDING_DONATED_IN_EFFECT"),
        _function(tmpl, "seatIndexOf"),
        _function(tmpl, "committable"),
        _function(tmpl, "windowPassed"),
        _function(tmpl, "heldBy"),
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


def test_the_iron_is_substituted_into_the_stylesheet_and_dresses_nothing_yet(tmpl):
    """THE PACK IS STILL HERE AND NOTHING WEARS IT, WHICH IS WORTH SAYING OUT LOUD.

    This asked that `__ORBIT_CSS__` be substituted BELOW `.bcard`, because `.bcard.is-in-effect`
    is two classes against one and would have won from anywhere in the stylesheet -- a rule that
    holds by specificity is a rule that breaks the first time somebody writes a second two-class
    selector for a card. The pack's own README asks for the order instead, and the order was the
    honest way to get it.

    THERE IS NO `.bcard` ANY MORE. The stack of cards became two columns of engraved sites, and
    an in-effect building is now light walking inside its own name rather than iron turning on a
    card. So the ordering claim has nothing to order against and is retired here rather than
    quietly loosened: what is left is that the pack is inlined exactly once, inside the
    stylesheet, so the day a site wants an orbit it is already on the page.

    AND IT IS SUBSTITUTED, NOT LINKED. This page is one file. A `<link>` would point at a
    stylesheet nobody ships.

    Falsify: link the stylesheet instead of inlining it; substitute it twice; substitute it into
    the body, where its rules would not apply at all.
    """
    assert ".bcard{" not in tmpl, (
        "a card rule is back, so the pack it dresses has an order to keep again and this guard "
        "is the wrong shape for it")
    assert tmpl.count("__ORBIT_CSS__") == 1, "the stylesheet is substituted more than once"
    # INSIDE THE STYLESHEET. Anywhere else and the rules are text on the page.
    assert tmpl.index("<style") < tmpl.index("__ORBIT_CSS__") < tmpl.index("</style>"), (
        "the pack is substituted outside the stylesheet, so none of its rules apply")
    assert "<link" not in tmpl or "pilgrim-iron-orbit" not in tmpl.split("<link")[1][:200], (
        "the stylesheet is linked rather than inlined, and this page ships nothing beside it")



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
    assert "freeColumnWidth" in block, (
        "the readout no longer asks how wide the free column is, so the left edge cannot know "
        "about it")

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
        _function(tmpl, "freeColumnWidth"),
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
        # AND HOW FAR LEFT, WORKED OUT THE SAME WAY. A shift of -(free + 100) put the left
        # edge 100 past the stage only while the wheel opened at the module's own edge. It
        # opens at 220 now, between the two building columns, so that shift left it 120 INSIDE
        # the free column and the case that had to fail stopped being a case at all. Asking the
        # arrangement where it starts costs a line and survives the next move.
        "function leftEdge(){ return Math.min.apply(null, gridCells().map(",
        "  function(k){ return k.x; })); }",
        "function freeCol(){ return stageBox().w - GEO.canvas.width; }",
        "function toLeft(target){ return target - leftEdge(); }",
        "function clearance(){",
        "  var r = Math.max.apply(null, gridCells().map(",
        "    function(k){ return k.x + k.width; }));",
        "  return stageBox().w - (r + pastStack());",
        "}",
    ])
    (rest, into_column, past_column, past_stack, into_air, past_cards,
     push, room) = _node(
        prelude,
        "[over(0, 0), over(toLeft(-freeCol() + 100), 0), over(toLeft(-freeCol() - 100), 0), "
        "over(pastStack(), 0), over(0, -2), over(0, -20), pastStack(), clearance()]")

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
    start = tmpl.index("  var SPARE = freeColumnWidth();")
    end = tmpl.index("CELLS_OUTSIDE++;", start) + len("CELLS_OUTSIDE++;")
    check = tmpl[start:end]
    assert tmpl.count("  var SPARE = freeColumnWidth();") == 1, "the slice is no longer unique"
    assert "gridCells()" in check and "cellRect(c)" in check, (
        "the sliced check no longer runs over the cells drawGrid draws")

    def counted(grid, shift=0):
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
            # THE OVERHANG IS MADE HERE RATHER THAN BORROWED FROM A SLIDER. The page's own
            # cells, slid sideways: the predicate under test never learns the difference, and
            # the case stops depending on a layout that can take it away again -- which is
            # exactly what happened. Reassigning the declaration keeps the slice below calling
            # gridCells() the way drawGrid does.
            "var SHIFT = %d;" % shift,
            "var cellsOf = gridCells;",
            "gridCells = function(){ return cellsOf().map(function(k){",
            "  return {x: k.x + SHIFT, y: k.y, width: k.width, height: k.height,",
            "          hang: k.hang, key: k.key}; }); };",
            _function(tmpl, "cellRect"),
            # THE REAL STAGE, from the tool that owns the list, so the free column this test
            # turns on and off is the one the game is actually played in.
            "var CANVASES = %s;" % json.dumps(_canvas_check().canvases()),
            "var CANVAS_AT = -1;",
            _function(tmpl, "stageBox"),
        _function(tmpl, "freeColumnWidth"),
            _function(tmpl, "freeColumnWidth"),
            "var CELLS_OUTSIDE = 0;",
            "function count(){ CELLS_OUTSIDE = 0;\n" + check + "\n}); return CELLS_OUTSIDE; }",
        ]), "[count(), (CANVASES[0] = {w: GEO.canvas.width, h: GEO.canvas.height}, count())]")

    # AT THE SETTINGS THE BOARD OPENS ON, nothing may leave the game's canvas.
    wide, _ = counted(_grid_defaults())
    assert wide == 0, (
        "%d of the wheel's rectangles are drawn outside the game's canvas at the opening "
        "settings, which is not an overhang into the free column but ink off the table" % wide)

    # AND AN ARRANGEMENT THAT DOES OVERHANG MUST BE COUNTED ON A STAGE NO WIDER THAN THE MODULE,
    # which is the half that proves the predicate rather than the layout.
    #
    # THE OVERHANG IS SYNTHESISED, by sliding the board's own cells 400 left. It used to be
    # borrowed from the slider -- `cols` +60 reached 117 past the module's edge -- and that stopped
    # being available when the wheel moved right to sit between the two building columns: no
    # setting on the slider leaves the module any more, so a borrowed overhang would have been a
    # case with nothing in it. 400 is chosen against both edges at once: more than the 220 the
    # wheel now opens at, so it does leave the module, and far less than the 639 of free column,
    # so it is still on the stage. Both halves of that are asserted rather than trusted.
    out_wide, narrow = counted(_grid_defaults(), shift=-400)
    assert out_wide == 0, (
        "%d rectangles leave the game's canvas once the arrangement is slid 400 left, so the "
        "overhang this half relies on is already off the table and not in the free column"
        % out_wide)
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

    AND IT SWEEPS THE BOARD'S OWN PLATES AND NOT EVERY PLATE ON IT, which is a narrowing this
    guard had to learn. `.iplate` was cleared wherever it stood, and two of them stand inside
    something else now: the hire press's ground in the building panel, and the two frames the
    control column is built from. The column was swept away on the first slider nudge and took
    all three marks with it -- the same fault the held acolytes hit by wearing `.fig`. Every
    duty plate IS a direct child of the board, so `:scope >` takes nothing away from what this
    clears; it only stops it reaching into containers that keep their own.

    Falsify: append the plate to `cell`, sweep only `.dcell` in drawGrid, or drop the `:scope >`
    and start eating plates that belong to somebody else.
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
    for need in (".dcell", ":scope > .iplate", ".tmark", ".mmark"):
        assert need in swept, (
            "drawGrid does not sweep %s, which is not a child of the cells it does sweep -- so "
            "every slider event leaves one behind per duty: %s" % (need, sorted(swept)))
    # AND THE PLATE IT SWEEPS IS THE ONE IT MAKES. A bare `.iplate` here would reach into the
    # panel and the control column; a scoped one that did not match the duty plates would leave
    # nine orphans per slider event. Both halves are the same line, so both are asked.
    assert ".iplate" not in swept, (
        "the sweep clears every plate on the board again, including the two that belong to the "
        "building panel and the control column: %s" % sorted(swept))

    # AND THE OTHER CLASS-WIDE REACH FOR A PLATE IS SCOPED THE SAME WAY. markChosen() tags every
    # plate with `sel` and `locked` from a duty it reads off the element; a plate that belongs
    # to the control column or the building panel has no duty, is told it is not takeable, and
    # comes out locked. That is inert while neither frame holds a seal -- and `.iplate.sel`
    # PAINTS, so the day dutyChosen answered true for an absent duty, three controls would have
    # gone the selected plate's colour.
    chosen = _code(_function(tmpl, "markChosen"))
    assert '"#board > .iplate"' in chosen, (
        "markChosen reaches every plate on the board, including the ones that belong to the "
        "control column and the building panel:\n%s" % chosen)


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
        "var LIVE_DUMMIES = null;",
        "var DUMMY = %s;" % json.dumps(gen.dummy_seed()),
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, players: 4};",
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
            "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, merchant: null};",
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

    AND THE SWEEP ASKS TWO QUESTIONS NOW, WHICH IS NOT THE DRIFT THIS GUARDS AGAINST. The cell
    wears "this duty is chosen to ACT on" -- dutyChosen, which carries actionPhase(). The frames
    round its icons wear "these icons belong to THIS tile", which is true in every phase: the
    icons are drawn for whichever duty is being looked at, and pressing one brings its tile into
    view wherever the board is. They shared dutyChosen, so the ground under the icons went dark
    before setup, after the setup sow, before a sow and at end of turn while the icons standing
    on it were perfectly visible. Reported from the board.

    STILL ONE SWEEP AND STILL ONE HOME PER RULE, which is what this guard is for. What it counts
    is that each question is asked once and in here -- not that there is only one question.

    THE TAKE TITHE BOX IS LEFT OUT ON PURPOSE. It asks `S.slot === TITHE_SLOT` directly, which is
    not this rule and not a copy of it: it is the other side of the same choice, and the box has
    no duty to be chosen for.

    Falsify: sweep the cells or the frames anywhere but markChosen; ask about S.duty directly;
    let either caller stop calling it.
    """
    mark = _code(_function(tmpl, "markChosen"))
    assert mark.count("dutyChosen(") == 1 and mark.count("dutyLookedAt(") == 1, (
        "markChosen no longer asks each rule exactly once -- the cell's and the frames' -- so "
        "the two can drift or one can go unswept: %s" % mark)
    # THE BOARD'S OWN PLATES, WHICH IS A NARROWING AND NOT A LOOSENING. It read `#board .iplate`
    # and therefore reached into anything standing on the board that happened to hold a plate --
    # the hire press's ground in the building panel, and the two frames the control column is
    # built from. Both have no duty, so both were told they were not takeable and came out
    # locked. Every duty plate is a DIRECT child of the board, so scoping takes nothing away
    # from what this marks.
    assert '"#board > .iplate"' in mark, (
        "the chosen duty's frames are not swept, so the mark lives on the line again: %s" % mark)
    # THREE TOGGLES, TWO OF THEM MARKCHOSEN'S. The cell and the frames are the wheel's pair; the
    # third is the action row's card, which keeps the gold edge it has always had. Counted so a
    # fourth -- a second sweep of either -- has to be deliberate.
    body = _code(tmpl)
    assert body.count('classList.toggle("sel", dutyChosen(') == 2, (
        "what a CHOSEN duty wears is set in %d places rather than the two -- the wheel's cell "
        "and the action row's card"
        % body.count('classList.toggle("sel", dutyChosen('))
    assert body.count('classList.toggle("sel", dutyLookedAt(') == 1, (
        "what a LOOKED-AT duty wears is set in %d places rather than the one, which is the "
        "frames its icons stand in"
        % body.count('classList.toggle("sel", dutyLookedAt('))
    # AND THE TWO QUESTIONS ARE DIFFERENT QUESTIONS. One carries the phase and the other does
    # not; written the same way they would be one rule wearing two names.
    looked = _code(_function(tmpl, "dutyLookedAt"))
    assert "actionPhase" not in looked, (
        "the frames are back on the phase, so the ground under the icons goes dark in every "
        "phase but one while the icons standing on it stay visible:\n%s" % looked)
    assert "!!slug" in looked, (
        "an absent duty can match, and three plates on this board carry no duty at all -- the "
        "hire press's ground and the control column's two frames:\n%s" % looked)
    assert "actionPhase()" in _code(_function(tmpl, "dutyChosen")), (
        "dutyChosen has stopped asking the phase, so the wheel's rim says a duty is chosen to "
        "act on in phases where nothing may be")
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
    # THE BOARD'S OWN CHILDREN, which is where both of these live: the action plate and the
    # resource frame are created by drawGrid with no parent, so they hang off #board. Scoping
    # the sweep keeps both and stops it reaching plates that belong to something else -- the
    # hire press's ground, and the control column's two frames.
    assert 'querySelectorAll("#board > .iplate")' in mark, (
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


def test_the_hand_has_no_column_and_no_rectangle_of_its_own(geo, tmpl):
    """TWO THINGS WERE DRAWING IN ONE COLUMN, AND ONE OF THEM HAS MOVED OUT.

    The hand was put in the side column when that column held nothing: the City panel had gone
    into the middle of the wheel and the space was free. The building stack moved into the SAME
    column afterwards -- BUILDINGS_COL_X is SIDE_X and BUILDINGS_COL_W is SIDE_W -- and from
    then on a full hand was drawn over the cards. Measured on a twelve-card market with four in
    hand: the figures covered Indulgences by 50 and Library by 34, and the words sat across a
    card's name.

    IT WENT TO THE BUILDING FRAME NEXT, which was 324 wide against the column's 154 and free at
    exactly the moment the hand was full -- hiring is refused while you are holding people, so
    the one thing the frame had to say about a card was the one thing you could not act on.

    AND NOW IT HAS NO RECTANGLE AT ALL, which is the state this guard is for. The frame is a duty
    card again and the held acolytes ride the status line, inside the sentence that is already
    asking where they go: an inline run of figures and a count, laid out by the line rather than
    placed in a box. So there is no third home to publish and nothing to collide with -- what is
    left to hold is that neither of the first two can come back by accident.

    A RECTANGLE NOBODY DRAWS INTO IS A HOME WAITING TO BE FOUND AND USED, which is how the
    collision happened the first time.

    Falsify: publish a `hand` rect from geometry again; keep a drawHand(); place the held figures
    at coordinates instead of letting the line lay them out.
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

    # AND THE SECOND HOME IS GONE TOO, by the same test: the function that laid a hand out in
    # the frame's box is not on the page any more, so neither rectangle can be drawn into.
    assert "function drawHandHeld(" not in tmpl, (
        "the frame's hand is still in the page, so there are two places a hand can be drawn "
        "again")

    # AND THE LINE LAYS IT OUT, which is what having no rectangle means. No left, no top and no
    # box: a run of inline figures in the status line's own flow.
    held = _code(_function(tmpl, "paintHandOnStatus"))
    assert "statusText" in held, (
        "the hand is not put on the line that says what the turn is asking:\n%s" % held)
    for placed in ("left:", "top:", "GEO.hand", "SIDE_X", "f.width", "f.height"):
        assert placed not in held, (
            "the held figures are placed against `%s` rather than laid out by the line, which is "
            "a rectangle of their own by another name:\n%s" % (placed, held))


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
    # all. The frame used to ask it and a second function did the drawing; the hand rides the
    # status line now, so the claim is that the painter asks rather than works out -- and since
    # allocation's hand joined the line, what it asks is `handOnStatus`, which asks this.
    held = _code(_function(tmpl, "paintHandOnStatus"))
    chooser = _code(_function(tmpl, "handOnStatus"))
    assert "handOnStatus()" in held, (
        "the drawing works out for itself whether a hand is showing: %s" % held)
    assert "handShowing()" in chooser, (
        "nothing asks the sow's own question any more, so the hand and the question can "
        "disagree: %s" % chooser)
    for restated in ("S.phase", "WALK.rel", "S.lifted", "handShowing"):
        assert restated not in held, (
            "the drawing asks the showing question over again through %s, so the two can "
            "disagree about whether there is a hand at all:\n%s" % (restated, held))
    # AND AN EMPTY HAND IS STILL A HAND WHILE THE SOW IS ASKING, which `|| !S.hand.length` beside
    # the call quietly denied: it is one of handShowing's own three tests, copied out and
    # inverted, and it took the count away at the moment "none left" was the thing to say. The
    # count is what is left of the hand in that state, so the figures loop may read the length
    # and the gate may not.
    assert "if (handShowing()) return {held: S.hand.length" in chooser, (
        "the sow's gate is not the question alone, so the hand and the question can disagree "
        "about an empty hand mid-sow:\n%s" % chooser)

    # AND THE RUNNING ANSWER, over the states that surround a sow.
    out = _node("\n".join([
        'var GEO = {sowPhase: "sow"};',
        "var FIGSIZE = {fw: 52, fh: 62};",
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: \"sow\", hand: []};",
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


def test_the_hand_rides_the_status_line_at_one_height_in_the_seats_own_robe(tmpl, geo, gen):
    """THE HELD PEOPLE MOVED OUT OF A BOX AND ONTO THE LINE THAT ASKS THE QUESTION.

    They stood in the buildings frame, fitted to it: a scale between a ceiling of 1.7 and a
    floor of 1.0, frozen when the hand was lifted so the survivors did not grow on every
    placement, a line to stand on, a numeral for the ones that would not fit and the count in
    words underneath. All of that was the price of putting a variable number of figures in a box
    of fixed size, and the box is gone -- the frame it stood in is a duty card again and the
    buildings are two columns of engraved sites.

    SO THE RULE IS SIMPLER AND THE OLD ONE IS RETIRED RATHER THAN LOOSENED. One height, chosen
    against the status line's own leading; the width follows from the drawing's aspect; the count
    is said in words beside them. A fixed height cannot resize as the hand empties, so the whole
    freeze -- HAND_SCALE, the ceiling, the floor, handRow and handRowAt -- has nothing left to
    protect and is deleted. What IS still true is that the figures are the board's own people and
    wear the right seat's robe, and both of those were bugs here.

    TWO OF THEM, FOUND BY LOOKING. `.fig` is what drawFigures SWEEPS before it redraws, so a
    held acolyte wearing that class was silently removed on the next render while the line it
    stood on stayed -- the hand wears `.handfig` and repeats only the layout rules it needs. And
    hoodSvg is keyed by a COLOUR NAME while S.seat is a seat id, so asking it with the id fell
    through to the default and drew every seat's hand in the first seat's robe: the kind of wrong
    that looks right.

    Falsify: give the hand a second figure size; work the width out from anything but the
    drawing's aspect; draw it under `.fig`; hand hoodSvg a seat id again; bring the scale back.
    """
    # THE MACHINERY THE BOX NEEDED IS GONE, NOT LEFT LYING. A fitted scale with nothing to fit
    # is the kind of code a later reader believes.
    for dead in ("HAND_SCALE", "HAND_SCALE_MAX", "HAND_SCALE_MIN", "HAND_FOOT",
                 "HAND_MORE_SIZE", "handRow", "handRowAt", "drawHandHeld"):
        assert dead not in tmpl, (
            "`%s` is still on the page, and it fitted a hand to a frame the board no longer "
            "draws" % dead)
    # ASKED OF THE RULE AND NOT OF THE WORD, because the stylesheet says in a note where these
    # three went and why -- a note this would otherwise read as the thing it is warning about.
    for dead in (".hline", ".hcap", ".hmore"):
        assert (dead + "{") not in tmpl, (
            "`%s` still dresses the row of held figures that stood in the frame" % dead)

    held = _code(_function(tmpl, "paintHandOnStatus"))
    # ONE HEIGHT, AND THE WIDTH IS THE DRAWING'S OWN ANSWER. A second number here is a hand that
    # can disagree with the picture it is drawn from.
    assert "var fh = HAND_FIG_H" in held, (
        "the hand works its own height out instead of taking the one the line can carry:\n%s"
        % held)
    assert "fh / HOOD.h" in held, (
        "the width is a number of its own rather than the height against the figure's aspect, so "
        "a hand can be drawn at a shape the board never draws:\n%s" % held)
    assert float(_decl(tmpl, "HAND_FIG_H")) > 0

    # THE BOARD'S OWN FIGURE, UNDER A CLASS THE SWEEP DOES NOT TAKE.
    assert "hoodSvg(seatSwatchKey(S.seat))" in held, (
        "the hand is not drawn in the seat's own robe through the swatch key, so every seat gets "
        "the first one's:\n%s" % held)
    assert '"handfig"' in held and '"fig"' not in held, (
        "the held figures wear the class drawFigures sweeps, so they vanish on the next "
        "render:\n%s" % held)
    sweep = _code(_function(tmpl, "drawFigures"))
    assert '".fig, .ftag"' in sweep, (
        "the figure sweep no longer names what it clears, so what the hand must avoid wearing "
        "cannot be read off it:\n%s" % sweep)

    # AND THE SWATCH KEY, RUN AGAINST EVERY SEAT THE BOARD CAN SHOW. This is the bug, and a
    # spelling check would have passed while it was present.
    hood = _hood_of(gen)
    players = geo.as_dict()["players"]
    out = _node("\n".join([
        "var GEO = {players: %s};" % json.dumps(players),
        "var HOOD = {order: %s};" % json.dumps(list(hood["order"])),
        _function(tmpl, "seatIndexOf"),
        _function(tmpl, "seatSwatchKey"),
    ]), "({seats: %s.map(seatSwatchKey), stranger: seatSwatchKey('nobody')})"
        % json.dumps([p["id"] for p in players]))

    want = list(hood["order"])[:len(players)]
    assert out["seats"] == want, (
        "the seats are drawn in %s where the robes in order are %s" % (out["seats"], want))
    assert len(set(out["seats"])) == len(players), (
        "two seats share a robe, so two players' hands cannot be told apart: %s" % out["seats"])
    assert out["stranger"] == want[0], (
        "a seat the board does not know falls through to %r rather than the first robe"
        % out["stranger"])

    # AND THE CAPTION IS SAID IN WORDS, which is what replaced the overflow numeral: a row that
    # cannot overflow has nothing to count, and the number is useful anyway. The painter prints
    # whatever it is handed; which words those are belongs to the hand being drawn, so the sow's
    # "N left" is read off the chooser rather than out of the drawing.
    assert 'el("span", "handcount"' in held, (
        "the hand no longer says anything beside the figures, so a row of one reads as a "
        "picture:\n%s" % held)
    assert "count.textContent = hand.caption" in held, (
        "the drawing names the caption itself, so the two hands cannot say different "
        "things:\n%s" % held)
    assert '" left"' in _code(_function(tmpl, "handOnStatus")), (
        "the sow's hand no longer says how many are held")


@needs_node
def test_the_held_acolyte_rides_the_line_whichever_gesture_lifted_it(tmpl, geo):
    """RUN, NOT READ: what the status line is handed, for both ways an acolyte gets into the air.

    THE SOW'S PICK-UP AND ALLOCATION'S LIFT ARE ONE GESTURE. Allocation drew its own held acolyte
    in a dashed "In hand" box inside the player board, which put it a board's width from where the
    sow puts one -- two answers to "where does this board show what you are holding". The line
    above the duty tiles is the sow's answer and is now the only one.

    WHAT DIFFERS IS THE WORDS, AND ONLY THE WORDS. The sow holds a list and counts down to none,
    so it says how many are left; allocation holds exactly one, so there is nothing to count and
    only something to name -- and the sentence beside it already says to put it down. Hence one
    figure and `in hand`.

    AND AN ALLOCATION WITH EMPTY HANDS IS NOT A HAND. The question being open is not enough: with
    nobody in the air there is nothing to draw, and a figure drawn there would be an acolyte the
    board is not holding.

    Falsify: draw allocation's hand in the panel as well; draw one with empty hands; print the
    sow's count beside allocation's single figure; type the caption instead of reading it.
    """
    out = _node("\n".join([
        'var GEO = {lines: {allocInHand: %r}};' % geo.as_dict()["lines"]["allocInHand"],
        "var S = {hand: [], alloc: null};",
        "var SHOWING = false, QUESTION = null;",
        "function handShowing(){ return SHOWING; }",
        "function allocQuestion(){ return QUESTION; }",
        _function(tmpl, "handOnStatus"),
        "function ask(showing, held, question, alloc){"
        "  SHOWING = showing; S.hand = new Array(held).fill('p1');"
        "  QUESTION = question; S.alloc = alloc; return handOnStatus(); }",
    ]), "({sowTwo: ask(true, 2, null, null), sowNone: ask(true, 0, null, null),"
        " neither: ask(false, 0, null, null),"
        " allocHeld: ask(false, 0, {live: []}, {from: 'abbey'}),"
        " allocEmptyHanded: ask(false, 0, {live: []}, null),"
        " allocClosed: ask(false, 0, null, {from: 'abbey'})})")

    said = geo.as_dict()["lines"]["allocInHand"]
    assert out["sowTwo"] == {"held": 2, "caption": "2 left"}, out["sowTwo"]
    # AND NONE LEFT IS STILL A HAND, which is the state Cloisters puts the board in.
    assert out["sowNone"] == {"held": 0, "caption": "0 left"}, out["sowNone"]
    assert out["neither"] is None, out["neither"]
    assert out["allocHeld"] == {"held": 1, "caption": said}, out["allocHeld"]
    assert out["allocEmptyHanded"] is None, (
        "allocation draws a hand with nobody in the air: %s" % out["allocEmptyHanded"])
    assert out["allocClosed"] is None, (
        "an acolyte is drawn in hand after the question closed: %s" % out["allocClosed"])

    # AND THE WORDS COME FROM geometry, not from the page. Every other line on this board does.
    chooser = _code(_function(tmpl, "handOnStatus"))
    assert "GEO.lines.allocInHand" in chooser, (
        "allocation's caption is typed into the page beside the name geometry publishes:\n%s"
        % chooser)
    assert '"in hand"' not in chooser, (
        "the caption is written out here as well as published:\n%s" % chooser)

    # AND THE PANEL DRAWS NO HAND OF ITS OWN, which is the half of this that is a removal.
    panel = _code(_function(tmpl, "drawPlayerBoard"))
    assert "pm-hand" not in panel, (
        "the player board still draws its own in-hand box, so the board has two answers to what "
        "you are holding:\n%s" % panel)
    assert "pm-hand" not in tmpl, (
        "the in-hand box's styling outlived the box it dressed")
    assert "In hand" not in panel, (
        "the panel still carries the box's label")


@needs_node
def test_pressing_the_site_already_being_read_restarts_nothing(tmpl):
    """A PRESS THAT CHANGES NOTHING MUST COST NOTHING, AND THE REASON MOVED.

    `pickBuilding` used to return early when the pressed card was already chosen, and the early
    return was load-bearing: without it a press ran the repaint, every card in effect was handed
    a fresh element, and the light crossing each of their names jumped back to the start. The
    animation was restarted by the rebuild, so the only way to not restart it was to not repaint.

    THE REPAINT DOES NOT REBUILD ANY MORE, so the early return has nothing left to protect and is
    gone. A site is built once and `paintBuildingSites` only DRESSES it -- and it sets the sweep
    on a name solely when that name is not already sweeping. The light carries on across a
    repaint, which it has to: the phase changes without the layout changing, so the pass runs
    constantly and every run would otherwise be a stutter on every lit name at once.

    AND THAT IS WHY THIS IS ASKED OF THE PASS AND NOT OF THE PRESS. Guarding the early return
    would guard a workaround; the claim worth holding is the one the workaround existed for.

    SELECTION STILL ONLY REPLACES. Pressing the same site again leaves it selected rather than
    clearing it -- the panel has an × of its own for that, and two ways out of one box is one
    more than the board needs.

    Falsify: call setSweep unconditionally; rebuild the sites from the dressing pass; clear the
    selection when the pressed site is already selected.
    """
    sites = _code(_function(tmpl, "paintBuildingSites"))
    # IT DRESSES AND DOES NOT BUILD. A rebuild here is the restart coming back by another route.
    for builds in ("el(", "innerHTML", "appendChild"):
        assert builds not in sites, (
            "the dressing pass uses `%s`, so it builds rather than dresses and every run hands "
            "the lit names a new element:\n%s" % (builds, sites))

    # ---- AND THE SWEEP, RUN. The sites are faked because what is being asked is which of them
    # setSweep is called for -- not what any of it draws.
    out = _node("\n".join([
        'var BUILDINGS = {round: 8, rows: ['
        '  {id: "guild", liveRound: 4}, {id: "kogge", liveRound: 4},'
        '  {id: "well", liveRound: 9}]};',
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, seat: "p1"};',
        'var GRID = {word: null};',
        'var GEO = {buildings: {wordSize: 14}};',
        'var BUILDING_SEL = null;',
        'var LIT = {guild: true, kogge: true, well: false};',
        'var ENGRAVING_WAITING = "#65727D";',
        'var SWEPT = [];',
        'function px(n){ return n + "px"; }',
        'function engravingInk(){ return "#91AA6A"; }',
        # THE LIGHT IS DRIVEN DIRECTLY, because what is asked here is when setSweep is CALLED --
        # not which buildings deserve a light, which lastChanceNow has a guard of its own for.
        'function lastChanceNow(b){ return !!LIT[b.id]; }',
        'function heldBy(){ return false; }',
        'function hiredThisTurn(){ return false; }',
        # AND THE SENTENCE UNDER THE NAME IS STUBBED SILENT, because this pass is about the
        # light. siteWhen has guards of its own in test_the_line_under_the_name.py; what it
        # returns here would only decide which of two no-op branches writes the label.
        'function siteWhen(){ return ""; }',
        'function setSweep(one){ SWEPT.push(one.dataset.building); }',
        # A SITE WITH THE FOUR THINGS THE PASS TOUCHES: a name to class, a round to write, an
        # attribute to set and a property to hang the ink on.
        'function fakeSite(id){',
        '  var cls = {};',
        '  return {dataset: {building: id},',
        '          classList: {toggle: function(n, on){ cls[n] = !!on; },',
        '                      contains: function(n){ return !!cls[n]; }},',
        '          style: {setProperty: function(){}},',
        '          setAttribute: function(){},',
        '          querySelector: function(){ return {}; },',
        '          lit: function(){ return !!cls["last-chance"]; }};',
        '}',
        'var SITES = ["guild", "kogge", "well"].map(fakeSite);',
        'var board = {querySelectorAll: function(){ return SITES; }};',
        'var document = {documentElement: {style: {setProperty: function(){}}}};',
        _function(tmpl, "buildingWordSize"),
        _function(tmpl, "paintBuildingSites"),
        'function pass(){ SWEPT = []; paintBuildingSites();',
        '  return {swept: SWEPT, lit: SITES.map(function(o){ return o.lit(); })}; }',
    ]), "({first: pass(), again: pass(), third: pass(),"
        "  afterGoingOut: (LIT.guild = false, pass()),"
        "  afterComingBack: (LIT.guild = true, pass())})")

    assert out["first"]["swept"] == ["guild", "kogge"], (
        "the first pass does not start the light on the lit names: %s" % out["first"])
    assert out["first"]["lit"] == [True, True, False], (
        "the pass does not mark what is in effect: %s" % out["first"])
    # THE WHOLE POINT: the second and third passes change nothing, so they start nothing.
    for key in ("again", "third"):
        assert out[key]["swept"] == [], (
            "a repaint restarts the light on %s, so every lit name stutters whenever anything "
            "at all is repainted" % out[key]["swept"])
        assert out[key]["lit"] == [True, True, False], (
            "a repaint changed what is lit without anything changing: %s" % out[key])
    # AND A NAME THAT GOES OUT AND COMES BACK IS STARTED AGAIN, which is the other half: a pass
    # that never calls setSweep would also pass the test above.
    assert out["afterGoingOut"]["swept"] == [] and out["afterGoingOut"]["lit"][0] is False, (
        "a name going out either keeps its light or is swept on the way: %s"
        % out["afterGoingOut"])
    assert out["afterComingBack"]["swept"] == ["guild"], (
        "a name coming back into effect is not given its light again: %s"
        % out["afterComingBack"])

    # ---- AND THE SELECTION STILL ONLY REPLACES, which is where the early return used to live.
    sel = _node("\n".join([
        "var BUILDING_SEL = 'guild';",
        "function render(){}",
        _function(tmpl, "pickBuilding"),
    ]), "(function(){ pickBuilding('guild'); var same = BUILDING_SEL;"
        " pickBuilding('kogge'); return {same: same, other: BUILDING_SEL}; })()")
    assert sel["same"] == "guild", (
        "pressing the site already being read cleared it, and the panel's own x is the way out")
    assert sel["other"] == "kogge", "pressing another site did not replace the selection"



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
        # NO POSITION AND SO NO IMPLIED HIRE. The line's refusals are about what the ENGINE
        # refuses, which this guard holds; whether every remaining turn hires a card is a fact
        # about the offers, and with none standing `hireIsImplied` is false and the branch is
        # out of the way. Lifted rather than stubbed so it is the page's own answer that is
        # out of the way, and the implied wording has a guard of its own below.
        "function liveStillOffered(){ return []; }",
        _function(tmpl, "paysFor"),
        _function(tmpl, "hireIsImplied"),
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
    paint = _code(_function(tmpl, "paintBuildingPanel"))
    assert "b.usable" in paint, (
        "the panel paints its terms line without consulting `usable`, so a refusal can still "
        "arrive in the colour that means you may take it")
    match = re.search(r"color:\s*\(([^)]*)\)\s*\n?\s*\?\s*\"var\(--line\)\"", paint)
    assert match, "the gold branch of the terms colour is no longer a condition this can read"
    condition = match.group(1)
    assert "usable" in condition and "liveRound" in condition, (
        "the gold condition is %r, which does not weigh both whether it has arrived and whether "
        "the engine would allow it" % condition)


@needs_node
def test_a_hire_is_one_press_in_the_panel_and_is_drawn_only_where_it_may_be_taken(tmpl):
    """SELECT THE CARD, PRESS THE BUTTON ON IT. That is the whole transaction.

    IT USED TO ASK TWICE AND THE SECOND PRESS WAS PAYING FOR THE FIRST ONE'S AMBIGUITY. The hire
    mark stood in the control row with twelve cards beside it, so pressing it could only mean
    "the selected one" -- and the confirm was where you checked the board had the same card in
    mind as you did. The press moved into the frame, on the card it hires; it is in the PANEL
    now, which is that frame's words opened over the site that was pressed, under the two lines
    saying what the building does and what it costs. The thing you click IS the thing you are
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
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, seat: "p1", phase: "sow", hand: [], lifted: false, resolved: false,'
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
        # THE HIRE'S OWN WINDOWS, COPIED FROM pilgrim/rules/buildings.py FOR THESE SEVEN. Not
        # the three ability lists above: those stay for inEffectFor, and the whole point of the
        # move is that a hire answers to its own list. Guild has all three moments, Bank two,
        # Dormitory and Kogge only the first, Library only the last.
        'BUILDINGS.hireWindowNames = ["before_sow", "before_action", "end_of_turn"];',
        'BUILDINGS.hireWindows = {'
        '  before_sow: ["bank", "dormitory", "guild", "kogge"],'
        '  before_action: ["bank", "guild", "mint", "well"],'
        '  end_of_turn: ["guild", "library"]};',
        "var WINDOW_BEFORE_SOW = %s;" % _decl(tmpl, "WINDOW_BEFORE_SOW"),
        "var WINDOW_BEFORE_ACTION = %s;" % _decl(tmpl, "WINDOW_BEFORE_ACTION"),
        "var WINDOW_END_OF_TURN = %s;" % _decl(tmpl, "WINDOW_END_OF_TURN"),
        # sowDone() IS THE REAL ONE, with its sow-walk neighbours inert: with no node under the
        # walk it answers the only thing this guard asks of it, which is whether a hand is up.
        "var WALK = {at: null};",
        "function sowNode(){ return null; }",
        "function askedIn(){ return null; }",
        "function declinableSkip(){ return false; }",
        _function(tmpl, "sowDone"),
        _function(tmpl, "hireMoment"),
        _function(tmpl, "hireWindowsOf"),
        _function(tmpl, "windowOpenNow"),
        _function(tmpl, "heldBy"),
        "var HIRED = %s;" % _decl(tmpl, "HIRED"),
        "var BUILDING_DONATED_IN_EFFECT = %s;" % _decl(tmpl, "BUILDING_DONATED_IN_EFFECT"),
        _function(tmpl, "seatIndexOf"),
        _function(tmpl, "committable"),
        _function(tmpl, "windowPassed"),
        _function(tmpl, "inEffectFor"),
        "function paintBuildingSites(){}",
        "function paintBuildingPanel(){}",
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
    # AND GUILD MAY BE TAKEN AT THE END OF THE TURN, WHICH IS A CHANGE AND NOT A SLIP. The old
    # rule read the three ABILITY lists and refused a hire to anything not in the end-of-turn
    # one, so Guild -- which pilgrim/rules/buildings.py names in all three hire windows -- could
    # not be taken after a duty was chosen. The hire's own list says it can, and it is the list
    # the engine keeps.
    assert out["chosen"]["guild"] is True, (
        "Guild offers no press once an action is chosen, though its hire window names the end "
        "of the turn as one of its three")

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
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: "sow", lifted: false, slot: null, tithe: null};',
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


def test_the_sites_are_re_inked_every_render_and_not_only_when_built(tmpl):
    """A RULE NOBODY ASKS AGAIN IS A RULE THAT DOES NOT RUN, and this one was exactly that.

    `buildingInk` was taught that a window can close, its own guard passed, the sets arrived in
    the recording -- and the board stayed cream in every phase. `drawBuildings` sets a name's
    colour when it BUILDS the card, and `drawGrid` builds cards only when a rectangle moves. A
    phase closing a window moves nothing, so nothing was rebuilt and nothing re-inked.

    THE FIX IS THE SHAPE THE IRON ALREADY HAD. A painter existed because whose board this is
    changes without the layout changing; the ink changes the same way, so it is repainted beside
    it from the same place.

    AND THREE PAINTERS BECAME ONE, WHICH IS WHY THIS NAME MOVED. The stack had one for its
    names, one for the iron on its cards and one for which card wore its own border. A site is a
    single object that wears all of it -- the engraving's ink, the name's hue, the sweep and the
    pressed state -- so splitting the answer three ways would be three places to forget. The
    claim is unchanged: the region is re-asked every render and not only when a rectangle moves.

    This is a wiring test on purpose: the colour rule has a guard of its own above, and that
    guard passed throughout the bug.

    Falsify: drop the call from render(); set the ink only where the sites are built; repaint
    from drawGrid, which the phase does not run.
    """
    assert "function paintBuildingSites" in tmpl, (
        "there is no per-render repaint for the sites, so an ink rule can only take effect when "
        "a rectangle happens to move")
    rendered = _code(_function(tmpl, "render"))
    assert "paintBuildingSites()" in rendered, (
        "render() does not re-ink the sites, so a window closing leaves every name the colour it "
        "was built in:\n%s" % rendered)
    # AND THE INK IS SET THERE AND NOT WHERE THE SITES ARE BUILT, which is the place that cannot
    # answer a phase change.
    sites = _code(_function(tmpl, "paintBuildingSites"))
    assert "--engraving-ink" in sites and "last-chance" in sites, (
        "the per-render pass sets neither the engraving's ink nor the sweep, so what it repaints "
        "is not the thing that changes with the phase:\n%s" % sites)
    built = _code(_function(tmpl, "drawBuildings"))
    assert "--engraving-ink" not in built, (
        "the ink is written where a site is BUILT as well, which is a second answer that only "
        "agrees with the first until a phase moves")
    # AND NOT ONLY IN drawGrid, which is the place that cannot answer a phase change.
    grid = _code(_function(tmpl, "drawGrid"))
    assert "paintBuildingSites()" not in grid or "paintBuildingSites()" in rendered, (
        "the repaint lives only where the layout is rebuilt")


@needs_node
def test_the_engraving_is_one_cut_inked_by_whoever_owns_it(tmpl, gen):
    """ONE FILE PER BUILDING, SIX THINGS IT CAN SAY.

    A site's picture is a CSS mask with a background colour behind it, which is why there is one
    cut per building rather than one per state: market amber, four owners' hues, slate before it
    arrives and red once it is donated are one drawing and six fills. Six files would be six
    chances for one of them to be the wrong drawing, and the day an engraving is redrawn there
    would be six to replace.

    AND THE COLOUR FOLLOWS THE OWNER, NEVER THE HIRER. A building you have hired for the turn
    stays the colour of whoever owns it; what says you have it is the NAME going to your colour.
    Two facts in two places, so neither has to be read against the other -- and a hire that
    recoloured the engraving would claim you own it.

    THE ENGRAVING PALETTE IS ITS OWN, AND LIGHTER THAN THE ROBES. A robe is a solid figure a few
    hundred pixels tall and an engraving is a line drawing: the same hue that reads as a colour
    on a robe reads as a smudge at 90 x 58. So there are four engraving hues against the four
    robes, each no darker than the robe it answers to -- bone is already light enough and is the
    same in both, which is why this asks for "no darker" and then proves three of the four moved.

    Falsify: ink from the hirer; add a second file per state; use the robe colours; let an
    unowned or unarrived building take an owner's hue.
    """
    # ONE CUT, PAINTED THROUGH. The mask is the drawing and the colour is behind it.
    ink = _rule(tmpl, ".bink")
    assert "var(--engraving)" in (ink.get("mask", "") + ink.get("-webkit-mask", "")), (
        "the engraving is not painted as a mask, so one file cannot serve every state: %s" % ink)
    assert "var(--engraving-ink" in ink.get("background-color", ""), (
        "the colour behind the mask is not the per-site property, so the fill cannot follow an "
        "owner: %s" % ink)
    assert "<img" not in _code(_function(tmpl, "drawBuildings")), (
        "a site draws its engraving as an image, which takes a file per state and cannot be "
        "inked at all")

    # AND THE INK ITSELF, RUN OVER EVERY STATE A SITE CAN BE IN.
    hood = _hood_of(gen)
    out = _node("\n".join([
        "var HOOD = {order: %s};" % json.dumps(list(hood["order"])),
        "var ENGRAVING_SWATCH = %s;" % _decl(tmpl, "ENGRAVING_SWATCH"),
        "var ENGRAVING_OPEN = %s;" % _decl(tmpl, "ENGRAVING_OPEN"),
        _function(tmpl, "engravingInk"),
    ]), "({open: engravingInk({owner: null}),"
        "  absent: engravingInk({}),"
        "  owned: [0, 1, 2, 3].map(function(i){ return engravingInk({owner: i}); }),"
        "  hiredNotOwned: engravingInk({owner: null, hiredBy: 2}),"
        "  ownedAndHired: engravingInk({owner: 0, hiredBy: 2}),"
        "  stranger: engravingInk({owner: 9})})")

    swatch = json.loads(_decl(tmpl, "ENGRAVING_SWATCH").replace("'", '"')
                        .replace("sage:", '"sage":').replace("pewter:", '"pewter":')
                        .replace("plum:", '"plum":').replace("bone:", '"bone":'))
    want = [swatch[k] for k in hood["order"]]
    assert out["owned"] == want, (
        "the four seats ink as %s where the engraving palette in seat order is %s"
        % (out["owned"], want))
    assert len(set(out["owned"])) == 4, (
        "two seats ink an engraving the same colour: %s" % out["owned"])
    opening = out["open"]
    assert out["absent"] == opening, (
        "a row with no `owner` key at all inks as %r rather than the market's own amber"
        % out["absent"])
    assert out["stranger"] == opening, (
        "an owner the seat table does not have inks as %r rather than falling back to the "
        "market's amber" % out["stranger"])

    # THE HIRER IS NOT CONSULTED, WHICH IS THE CLAIM. Both halves: a hire does not colour an
    # unowned building, and it does not recolour one somebody else owns.
    assert out["hiredNotOwned"] == opening, (
        "hiring an unowned building inked it %r, which says you own it" % out["hiredNotOwned"])
    assert out["ownedAndHired"] == want[0], (
        "hiring somebody else's building repainted it %r instead of leaving it its owner's"
        % out["ownedAndHired"])
    assert "hiredBy" not in _code(_function(tmpl, "engravingInk")), (
        "the ink reads the hirer, so the engraving and the name would be saying the same thing "
        "twice and could disagree")

    # AND THE PALETTE IS LIGHTER THAN THE ROBES, MEASURED.
    robes = hood["swatch"]
    darker = [k for k in hood["order"] if _lum(_hex(swatch[k])) < _lum(_hex(robes[k]))]
    assert not darker, (
        "%s ink darker than the robe of the same name, so a line drawing is being given a hue "
        "chosen for a solid figure" % darker)
    lighter = [k for k in hood["order"] if _lum(_hex(swatch[k])) > _lum(_hex(robes[k]))]
    assert len(lighter) >= 3, (
        "only %s were lifted off the robes, so the engraving palette is the robes' with extra "
        "steps" % lighter)


def test_the_hire_press_stands_on_a_duty_plate_and_adds_nothing(tmpl, geo):
    """THE FRAME ROUND THE PRESS IS THE DUTY ICONS' FRAME, NOT A LOOKALIKE.

    A duty action's icons stand on a plate -- a border, a ground and a corner -- and the hire
    press asked for the same look. The press is ONE mark where a duty's plate holds two, so the
    frame is narrower; everything else about it has to be the duty plate's or the two will drift
    the first time either is retuned.

    SO IT CARRIES `.iplate` AND ADDS NOTHING. The class brings the border, the ground and the
    corner from the stylesheet, `.hplate` adds only the one thing a plate in a panel needs,
    which is to answer the pointer -- a duty's plate is scenery and this one holds the only
    control in the panel. The size is built from the two numbers a duty plate is built from, so
    a retuned seal or padding moves this with them.

    Falsify: give the press a border, a ground or a corner of its own; size it from a number
    typed here; let `.hplate` restate what `.iplate` already says.
    """
    drawn = _code(_function(tmpl, "drawHirePress"))
    assert '"iplate hplate"' in drawn, (
        "the press's ground is not a duty plate, so its border and corner are a second opinion "
        "about what a plate looks like:\n%s" % drawn)
    for own in ("borderWidth", "borderColor", "borderStyle", "background", "boxShadow"):
        assert own not in drawn, (
            "the press's ground sets its own `%s` rather than taking the plate's:\n%s"
            % (own, drawn))
    # THE SIZE AND THE CORNER ARE BOTH TAKEN. plateHeight() is what a duty plate is built from,
    # and the corner is set here because that is how every OTHER plate on this board gets it --
    # `.iplate` carries the border and the ground and leaves the radius to the drawing, so the
    # press setting it from GEO.ribbon.radius is following the duty plates rather than deciding.
    assert "plateHeight()" in drawn, (
        "the press's ground is sized from something other than a duty plate's own height, so a "
        "retuned seal leaves it behind:\n%s" % drawn)
    assert "GEO.ribbon.radius" in drawn, (
        "the corner is not the one every other plate wears:\n%s" % drawn)
    assert "GEO.marks.pad" in drawn, (
        "the mark is inset by a number of its own rather than by the padding every mark on this "
        "board keeps:\n%s" % drawn)

    # AND IT ASKS THE OFFERS AS WELL AS THE WINDOWS. `hireableNow` answers whether a hire is
    # POSSIBLE -- the card is live, the window is open, the engine does not refuse it -- and that
    # is a different question from whether any turn still on offer takes it. A press drawn on the
    # strength of the first alone leads to a board that refuses every turn; see the guard that
    # drives someOfferHires itself.
    assert "someOfferHires(b)" in drawn, (
        "the press is drawn without asking whether any turn on offer hires the card, so it can "
        "still be pressed into a dead end:\n%s" % drawn)

    # AND `.hplate` SAYS ONE THING. A second copy of what `.iplate` already declares is a copy
    # that stops agreeing with it.
    #
    # THE PAYMENT PRESSES JOINED THE SAME RULE rather than bringing one of their own, which is the
    # same claim: `.hirepay` needs the pointer the plate refuses and nothing else.
    rule = _rule(tmpl, ".binfo .hplate,.binfo .hirepress,.binfo .hirepay")
    assert rule == {"pointer-events": "auto"}, (
        "the press's plate restates the duty plate's own rules rather than adding only the "
        "pointer it needs: %s" % rule)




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
    property of the capture and not of the page. A recording is picked by the REACHES it covers
    rather than by the buildings it was recorded for: it is no longer recorded for any, and the
    reaches are what the engine attributed its kept turns to.

    Falsify: key the tree on `a.route` again; drop the extra tile from the walk; let a skip offer
    a tile the walk never reached.
    """
    looked = 0
    for rec in gen.sow_offers():
        if not any("cloisters" in (one["route_building"], one["secondary_building"])
                   for one in rec["reaches"]):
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
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, seat: 0, hand: [], occupancy: {}, offers: {},'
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
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, seat: 0, hand: [], occupancy: {north: [0, 1, 0], south: [1], east: []}};',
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
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, seat: 0, hand: [], occupancy: {}, offers: {}, phase: GEO.sowPhase,'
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


# =================================================================================================
# TAXATION'S TWO QUESTIONS.

#: The tile Taxation stands on in these harnesses, and the sow that reaches it.
_TAX_POS = {"taxation": 2, "produce": 3, "allocation": 4, "construct": 5}
_TAX_ORIGIN = 1
_TAX_ROUTE = [2]


def _tax_offer(step1, step2, origin=_TAX_ORIGIN, route=None, duty=2, resolution="taxation"):
    """One FullTurnAction as /actions.json spells it, with Taxation's two answers on it."""
    route = _TAX_ROUTE if route is None else route
    return {
        "type": "FullTurnAction",
        "decision_id": "turn:%s:%s:duty:%s:%s:%s:%s"
                       % (origin, "-".join(str(r) for r in route), duty, resolution,
                          step1 or "-", ",".join(step2)),
        "fields": {"origin": origin, "route": list(route), "selected_duty": duty,
                   "resolution": resolution, "taxation_step1_resource": step1,
                   "taxation_step2_resources": list(step2), "ordination_steps": [],
                   "tithe_resource": None},
    }


def _tax_offers(step2s, order):
    """Every Taxation turn for one sow: all three step-I resources against each step-II combination.

    MEASURED, NOT INVENTED. Step I is a free choice of all three in all 51 groups of Taxation
    offers in the corpus, and step II is a combination with repeats of exactly the duty value
    drawn from whatever other tiles pay -- so the product below is the shape the engine offers.
    Both halves are pinned by tests/test_duty_value_readings.py, so a rules change that took one
    of them away would fail there rather than quietly here.
    """
    return [_tax_offer(one, combo) for combo in step2s for one in order]



# WHAT RAISED A DUTY VALUE, NAMED FROM THE GAME'S OWN FILES. The page turns the id the engine
# publishes into a name through the two tables it already carries -- the building catalogue and
# the Special Activity wording -- so a harness that spelled "Infirmary" for itself would be the
# one place on this board where that name is not the game's.
def _dv_catalogue() -> dict:
    cards = json.loads((ROOT / "configs" / "buildings.json").read_text())["catalogue"]
    return {one["id"]: {"name": one["name"]} for one in cards}


def _dv_activities() -> dict:
    # TWO OF THE FOUR SOURCES ARE NOT BUILDINGS AT ALL -- the Alms House and the Road Engineer are
    # Special Activities -- which is the whole reason the page looks in both tables. Read from the
    # file the generator reads, because a hand-written pair here named one of them and left the
    # other looking unnameable, and the end-to-end check printed "DV 2 + 2" to prove it.
    said = json.loads((ROOT / "ui" / "board_v2" / "duty_text.json").read_text())["activities"]
    return {key: {"name": one["name"]} for key, one in said.items() if one.get("name")}


def _dv_tables() -> str:
    return "var CATALOGUE = %s;\nvar ACTIVITIES = %s;" % (
        json.dumps(_dv_catalogue()), json.dumps(_dv_activities()))

def _tax_prelude(tmpl, geo, offers, extra=()):
    g = geo.as_dict()
    tithe = _tithe_token()
    return "\n".join([
        "var GEO = %s;" % json.dumps({"duties": g["duties"], "players": g["players"],
                                      "livePhase": g["livePhase"], "sowPhase": g["sowPhase"],
                                      "lines": g["lines"]}),
        "var TITHE = %s;" % json.dumps(tithe),
        'var TITHE_SLOT = "tithe";',
        "var POS = %s;" % json.dumps(_TAX_POS),
        "function sowPos(slug){ return POS[slug] === undefined ? -1 : POS[slug]; }",
        # THE BOX NAMES ITS ENGINE ACTION, which is the only thing a press is matched on.
        'var DUTIES = {taxation: {actionA: {name: "Taxation", engineAction: "taxation",'
        ' engineStep: null}},'
        ' produce: {actionA: {name: "Produce Wheat", engineAction: "produce_wheat",'
        ' engineStep: null}}};',
        "function dutyOf(slug){ return DUTIES[slug]; }",
        # A TITHE IS TAKEABLE EVERYWHERE HERE, so a greyed counter can only be Taxation's doing.
        "function canTitheAt(){ return true; }",
        "var SERVED = true, drawn = 0, sounded = 0;",
        "function render(){ drawn++; } function sfx(){ sounded++; } function sfxWake(){}",
        "var TAX = null, TAX_ASKING = null;",
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, duty: "taxation", slot: "actionA", tithe: null, tax1: null, tax2: []};',
        'var WALK = {at: null, leaf: "%s"};' % "/".join(
            [str(_TAX_ORIGIN)] + [str(r) for r in _TAX_ROUTE]),
        "var LEGAL = {action: %s};" % json.dumps([_offered(one) for one in offers]),
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "liveTurnOffers"),
        _function(tmpl, "sowKey"),
        _walk_quiet(tmpl),
        _function(tmpl, "chosenResolution"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        _alloc_quiet(tmpl),
        _function(tmpl, "liveTurnMade"),
        _function(tmpl, "taxQuestion"),
        _function(tmpl, "taxReading"),
        _function(tmpl, "taxStep1Open"),
        _function(tmpl, "taxStep2Open"),
        _function(tmpl, "taxStillAsking"),
        _function(tmpl, "taxAllows"),
        _function(tmpl, "taxPressable"),
        # THE PRESSES PLAY THE RESOURCE'S OWN SOUND NOW, so they ask resourceCue which cue that
        # is. Lifted rather than stubbed: it is the page's own three lines and a stub here could
        # answer a question the board answers differently, which this file has been bitten by.
        _function(tmpl, "resourceCue"),
        _function(tmpl, "taxTake1"),
        _function(tmpl, "taxTake2"),
        _function(tmpl, "taxMarkState"),
        _alms_absent(tmpl),
        _dv_tables(),
        _function(tmpl, "dvSourceName"),
        _function(tmpl, "dvText"),
        _function(tmpl, "taxLine"),
        "var LIVE_TURN = liveTurnOffers();",
        _walk_tree_from_the_offers(),
        # THE READING THE SERVER WOULD HAVE SENT, keyed off the question itself so the harness
        # cannot disagree with the page about what a reading is about.
        "function reading(value, silver, pays, raised, source){"
        " TAX = {at: taxQuestion().at, value: value,"
        # THE RAISED VALUE DEFAULTS TO THE READ ONE, which is what the engine answers for every
        # duty nothing raises -- and the harness must not be able to leave it undefined, because
        # an undefined denominator is exactly the fault the published value was added to end.
        " effective: value + (raised || 0),"
        " bonus: raised ? {amount: raised, source: source || null} : null,"
        " silver: silver, pays: pays}; }",
    ] + list(extra))


@needs_node
def test_taxations_two_answers_narrow_the_turns_like_every_other(tmpl, geo):
    """RUN, NOT READ: a whole Taxation turn answered a press at a time.

    THE OFFERS ARE THE ANSWER SHEET. Every Taxation turn the engine offers carries the resource
    step I takes and the exact combination step II takes, so the board removes the turns a press
    rules out and the confirm lights when one is left. Nothing in the page works out what is legal
    -- which is the whole reason Taxation could be built at all without a second rules engine.

    AND STEP II IS A MULTISET, NOT A SET. Two stone is a legal combination, so pressing the same
    counter twice has to be allowed and "stone" already taken must not rule out "stone" again.
    A containment test over a set would narrow to nothing at the second press.

    Falsify: match step II exactly instead of as a part; drop either filter; use indexOf on the
    whole list so repeats collapse.
    """
    order = _tithe_token()["order"]
    offers = _tax_offers([("stone", "stone"), ("stone", "silver"), ("silver", "silver")], order)
    # AND A TURN ON ANOTHER TILE, so a filter that leaked would be measured rather than assumed.
    offers.append(_tax_offer(None, [], duty=3, resolution="produce_wheat"))
    pre = _tax_prelude(tmpl, geo, offers)

    def ask(js):
        return _node(pre, "(function(){ %s })()" % js)

    start = ask("reading(2, 0, {produce: ['stone'], allocation: ['silver']});"
                " var q = taxQuestion();"
                " return {want: q.want, live: q.live.length, step1: taxStep1Open(),"
                "         step2: taxStep2Open(), made: liveTurnMade(),"
                "         asking: taxStillAsking()};")
    assert start["live"] == 9, (
        "the board read %r Taxation turns; nine were offered and the tenth is another tile's"
        % start["live"])
    assert start["want"] == 2, "step II asks for %r resources, and the offers take two" % start[
        "want"]
    assert start["step1"] is True and start["step2"] is False, (
        "step II is open before step I has been answered: %s" % start)
    assert start["made"] is None, "a turn was made before anything was pressed"
    assert start["asking"] is True, "the board does not know step I is still open"
    # AND STEP I CAN NEVER BE THE STEP THAT LETS A PRESS THROUGH, because it offers all three
    # resources in every group in the corpus -- so three turns always remain while it is open.
    # That is why `taxStillAsking` naming step I is a statement of the rule rather than today's
    # protection, and this is the measurement that makes it so.
    while_open = ask("reading(2, 0, {produce: ['stone'], allocation: ['silver']});"
                     " var out = [], i;"
                     " for (i = 0; i < TITHE.order.length; i++){"
                     "   S.tax1 = null; S.tax2 = [];"
                     "   out.push(taxQuestion().live.length); }"
                     " return out;")
    assert min(while_open) >= 3, (
        "fewer than three turns remain while step I is open, so a confirm could light over an "
        "unanswered step I: %s" % while_open)

    step1 = ask("reading(2, 0, {produce: ['stone'], allocation: ['silver']});"
                " var took = taxTake1('wheat');"
                " return {took: took, tax1: S.tax1, live: taxQuestion().live.length,"
                "         step1: taxStep1Open(), step2: taxStep2Open(),"
                "         made: liveTurnMade()};")
    assert step1["took"] is True and step1["tax1"] == "wheat", (
        "step I did not take the press: %s" % step1)
    assert step1["live"] == 3, (
        "naming wheat for step I left %r turns, and three of the nine take wheat" % step1["live"])
    assert step1["step1"] is False and step1["step2"] is True, (
        "the board is not asking step II once step I is answered: %s" % step1)
    assert step1["made"] is None, "a turn was made with step II still open"

    # ---- THE SAME RESOURCE TWICE, which is what a multiset means.
    twice = ask("reading(2, 0, {produce: ['stone'], allocation: ['silver']});"
                " taxTake1('wheat');"
                " var first = taxTake2('produce', 'stone');"
                " var mid = {took: first, tax2: S.tax2.slice(),"
                "            live: taxQuestion().live.length, made: liveTurnMade()};"
                " var again = taxTake2('produce', 'stone');"
                " return {mid: mid, again: again, tax2: S.tax2.slice(),"
                "         made: !!liveTurnMade(), id: (liveTurnMade() || {}).id};")
    assert twice["mid"]["took"] is True and twice["mid"]["tax2"] == ["stone"], (
        "the first step II press did not land: %s" % twice["mid"])
    assert twice["mid"]["live"] == 2, (
        "one stone left %r turns, and two of the three still take a stone"
        % twice["mid"]["live"])
    assert twice["mid"]["made"] is None, "a turn was made with one of two resources chosen"
    assert twice["again"] is True, (
        "a second stone was refused, so two stone cannot be taken at all: %s" % twice)
    assert twice["tax2"] == ["stone", "stone"], (
        "the second press did not go down beside the first: %s" % twice["tax2"])
    assert twice["made"] is True, (
        "every answer is in and the turn is still not one of the engine's: %s" % twice)
    assert "stone,stone" in twice["id"], (
        "the turn left is not the one that takes two stone: %r" % twice["id"])

    # ---- AND TWO DIFFERENT RESOURCES, from the two different tiles paying them.
    mixed = ask("reading(2, 0, {produce: ['stone'], allocation: ['silver']});"
                " taxTake1('wheat'); taxTake2('produce', 'stone');"
                " var second = taxTake2('allocation', 'silver');"
                " return {took: second, tax2: S.tax2.slice(),"
                "         id: (liveTurnMade() || {}).id};")
    assert mixed["took"] is True and mixed["tax2"] == ["stone", "silver"], (
        "a resource from the second paying tile was refused: %s" % mixed)
    assert mixed["id"] and "stone,silver" in mixed["id"], (
        "the turn left is not the one taking a stone and a silver: %r" % mixed["id"])

    # ---- AND THE LINE NAMES ITS STEP AND COUNTS TO IT, through all three of its states.
    #
    # (0/2) THEN (1/2) THEN (2/2), and the last is the one the count exists to reach: it is what
    # says the question is answered, so the line goes on speaking after the press that fills it
    # rather than handing the board back to "Select a Duty Action".
    lines = geo.as_dict()["lines"]
    dv2 = lines["dutyValue"].replace("%s", "2")
    said = ask("reading(2, 0, {produce: ['stone'], allocation: ['silver']});"
               " var naught = taxLine(); taxTake1('wheat');"
               " var first = taxLine(); taxTake2('produce', 'stone');"
               " var second = taxLine(); taxTake2('allocation', 'silver');"
               " return {naught: naught, first: first, second: second, third: taxLine(),"
               "         made: !!liveTurnMade()};")
    assert said["naught"] == "Taxation (%s) \u2014 %s" % (dv2, lines["taxStep1"]), (
        "the line does not ask step I by name: %r" % said["naught"])
    assert said["first"] == "Taxation (%s) \u2014 %s (0/2)" % (dv2, lines["taxStep2"]), (
        "the line does not ask step II with none taken: %r" % said["first"])
    assert said["second"] == "Taxation (%s) \u2014 %s (1/2)" % (dv2, lines["taxStep2"]), (
        "the line does not count up as resources are pressed: %r" % said["second"])
    assert said["third"] == "Taxation (%s) \u2014 %s (2/2)" % (dv2, lines["taxStep2"]), (
        "the line stops speaking at the press that answers it, so nothing says the count was "
        "reached: %r" % said["third"])
    assert said["made"] is True, "the turn is not made with every answer in"


@needs_node
def test_only_the_engine_says_which_tile_is_paying(tmpl, geo):
    """RUN, NOT READ: the same resource on a paying tile and on one that is not.

    THE BOARD MUST NOT COMPARE ACOLYTES. Which other tiles unlock a step II resource is a
    majority comparison made after the sow -- the engine's, and it has a read-only route of its
    own. Two tiles can carry the same resource with a majority on only one of them, so a board
    that decided pressability from the resource alone would offer a stone the turn cannot take
    and then be refused by the server.

    AND EVERYTHING THAT CANNOT ANSWER IS GREYED. This board greys nothing else -- a counter on a
    tile you do not stand on is telling you what the tile carries, not waiting to become
    pressable -- and step II is the other case: every counter is either an answer to the question
    in front of you or it is not.

    Falsify: drop the `pays` test from taxPressable; grey by resource rather than by tile; leave
    the counters ungreyed while a question is open.
    """
    order = _tithe_token()["order"]
    offers = _tax_offers([("stone", "stone"), ("stone", "silver"), ("silver", "silver")], order)
    # THE SPREAD IS ASKED HERE TOO, because greying a tile and standing its three up are the same
    # question twice -- and they were out of step once already, the swap arriving a step before
    # the press it is about.
    pre = _tax_prelude(tmpl, geo, offers,
                       extra=["function titheAt(){ return 'stone'; }",
                              _function(tmpl, "markSpreadAt")])

    got = _node(pre, "(function(){"
                     " reading(2, 0, {produce: ['stone']});"
                     " var one = {payer: taxMarkState('produce', 'stone', false),"
                     "            other: taxMarkState('construct', 'stone', false),"
                     "            spread: markSpreadAt('produce'),"
                     "            own: taxMarkState('taxation', 'wheat', true)};"
                     " taxTake1('wheat');"
                     " var before = {paying: taxMarkState('produce', 'stone', false),"
                     "               notPaying: taxMarkState('construct', 'stone', false),"
                     "               wild: taxMarkState('produce', TITHE.wild, false),"
                     "               own: taxMarkState('taxation', 'wheat', true),"
                     "               unchosen: taxMarkState('taxation', 'stone', true),"
                     "               allows: taxAllows('stone'),"
                     "               refused: taxTake2('construct', 'stone'),"
                     "               tax2: S.tax2.slice()};"
                     " taxTake2('produce', 'stone');"
                     " return {paying: before.paying, notPaying: before.notPaying,"
                     "         wild: before.wild, own: before.own,"
                     "         unchosen: before.unchosen, allows: before.allows,"
                     "         refused: before.refused, tax2: before.tax2,"
                     "         litPayer: taxMarkState('produce', 'stone', false).lit,"
                     "         litOther: taxMarkState('construct', 'stone', false).lit,"
                     "         one: one};"
                     " })()")
    assert got["paying"] == {"press": True, "lit": False, "dim": False}, (
        "the tile the engine says is paying cannot be pressed: %s" % got["paying"])
    assert got["notPaying"] == {"press": False, "lit": False, "dim": True}, (
        "a stone on a tile paying nothing is pressable or ungreyed: %s" % got["notPaying"])
    assert got["wild"]["press"] is False, (
        "the cornucopia itself is offered as a resource, and it is not one anybody gains: %s"
        % got["wild"])
    # AND ALL THREE OF STEP I'S OWN GO GREY TOGETHER once it is answered, the pressed one with
    # the rest: none of them can be pressed again, and one bright pick among two greyed ones
    # would read as the only one still available.
    assert got["own"] == {"press": False, "lit": False, "dim": True}, (
        "the resource step I took is still lit or pressable once step II is open: %s"
        % got["own"])
    assert got["unchosen"] == {"press": False, "lit": False, "dim": True}, (
        "a resource step I did not take is not greyed with the one it did: %s" % got["unchosen"])
    assert got["allows"] is True, (
        "the offers no longer allow a stone at all, so this measures nothing: %s" % got)
    assert got["refused"] is False and got["tax2"] == [], (
        "a press on a tile paying nothing went down anyway: %s" % got)
    # AND A RESOURCE IS SHOWN AS TAKEN WHERE IT WAS TAKEN FROM, which is the same question again.
    # Two tiles carry a stone here; lighting the one that paid nothing would credit it for a
    # resource it did not give, and the player would read the board as owing them four.
    assert got["litPayer"] is True, (
        "the stone that was taken is not lit on the tile that paid it: %s" % got)
    assert got["litOther"] is False, (
        "a stone on a tile paying nothing is lit as though it had been taken: %s" % got)

    # ---- AND THE GREY POINTS AT WHATEVER MAY BE PRESSED, IN BOTH STEPS.
    #
    # ONE RULE AND NOT TWO. While step I is the question, Taxation's own three are the only live
    # things on the board and every counter round them is greyed -- so the grey points at the
    # three rather than merely darkening the board. Step II greys the three and lights the tiles
    # paying you instead. A board that greyed nothing during step I left seven counters looking
    # pressable while the only presses on offer were somewhere else entirely.
    one = got["one"]
    assert one["own"] == {"press": True, "lit": False, "dim": False}, (
        "step I's own three are not what is pressable while step I is the question: %s" % one)
    assert one["payer"] == {"press": False, "lit": False, "dim": True}, (
        "the tile that pays step II is pressable or ungreyed while step I is the question, so "
        "it is offering a press that would be refused: %s" % one)
    assert one["other"] == {"press": False, "lit": False, "dim": True}, (
        "a counter that answers nothing is ungreyed while a question is open: %s" % one)
    assert one["spread"] is False, (
        "a paying cornucopia stands its three up before step II is asked, so the swap answers a "
        "question nobody has reached: %s" % one)


@needs_node
def test_the_count_comes_from_the_offers_and_never_from_the_duty_value(tmpl, geo):
    """RUN, NOT READ: a duty value of two that pays no bonus at all.

    MEASURED ACROSS THE CORPUS: of the 51 groups of Taxation offers, 38 take NOTHING in step II,
    and 17 of those 38 have a duty value of two. A tile paying no bonus is the common case and
    not a corner -- the duty value says what the tile is worth, and what step II takes is
    whatever the other tiles are paying.

    SO A LINE THAT PRINTED THE DUTY VALUE TWICE WOULD PROMISE RESOURCES THAT ARE NOT ON OFFER,
    and a counter reading "(0/2)" would wait for two presses that can never be made: step II is
    not a question here at all, and the turn is complete the moment step I is answered.

    AND THE LINE STAYS ON STEP I THERE RATHER THAN FALLING SILENT, which is the half of this that
    changed. It used to go quiet once step I was answered on a tile paying nothing -- no question
    left, so nothing said -- and what filled the gap was the board's generic "Select a Duty Action
    where your Acolytes stand", printed over a turn that had already chosen one, with the confirm
    lit beside it. Reported from use. A line names the action you are standing in, and having
    finished answering it is not the same as not being in it.

    WHAT DID NOT CHANGE IS THE COUNTER. Step I's text carries none, so staying on it says the
    duty value and the step and promises nothing: the "(0/2)" this test was written against is
    still impossible, and is still what step II's text alone would print.

    Falsify: take the count from the reading's duty value; open step II when nothing is paid; go
    silent once step I is answered; print a counter on step I.
    """
    order = _tithe_token()["order"]
    pre = _tax_prelude(tmpl, geo, _tax_offers([()], order))

    got = _node(pre, "(function(){"
                     " reading(2, 0, {});"
                     " var before = {want: taxQuestion().want, dv: taxReading().value,"
                     "               line: taxLine(), step2: taxStep2Open()};"
                     " taxTake1('wheat');"
                     " return {before: before, step2: taxStep2Open(), line: taxLine(),"
                     "         made: !!liveTurnMade()};"
                     " })()")
    assert got["before"]["dv"] == 2, "the reading no longer says the duty value is two"
    assert got["before"]["want"] == 0, (
        "step II is asking for %r resources where the offers take none" % got["before"]["want"])
    assert got["before"]["step2"] is False, "step II is open before step I is even answered"
    assert got["step2"] is False, (
        "step II opened on a tile paying nothing, so the board waits for a press that cannot "
        "be made")
    assert got["made"] is True, (
        "the turn is not complete once step I is answered, and there is nothing else to answer")
    after = got["line"]
    assert after is not None, (
        "the line fell silent once step I was answered, so the generic duty-action prompt comes "
        "back over a turn that has already chosen one")
    assert after == got["before"]["line"], (
        "the line moved off step I when there was no step II to move to: %r became %r"
        % (got["before"]["line"], after))
    assert geo.as_dict()["lines"]["taxStep2"] not in after, (
        "the line went to step II on a tile that pays nothing: %r" % after)
    assert "/" not in after, (
        "the line prints a counter where there is nothing to count, so it waits for presses "
        "nobody can make: %r" % after)
    # AND THE LINE NAMES THE DUTY VALUE WHILE STEP I IS OPEN, which is the number's own job.
    said = got["before"]["line"]
    assert geo.as_dict()["lines"]["dutyValue"].replace("%s", "2") in said, (
        "the line does not name the duty value: %r" % said)
    assert geo.as_dict()["lines"]["taxStep1"] in said, (
        "the line does not ask step I's question: %r" % said)
    assert said.endswith(geo.as_dict()["lines"]["taxStep1"]), (
        "step I's question is not the last thing the line says: %r" % said)


@needs_node
def test_a_step_with_one_answer_is_still_asked(tmpl, geo):
    """RUN, NOT READ: one paying resource and a duty value of two, pressed twice.

    THE SOW DRAWS THIS LINE AT WHETHER ANYTHING MOVES, and so does this. A forced SKIP is taken
    for the player on the way through -- "a question with one answer is a click that teaches
    nothing" -- and in the same breath the walk says "AND ONLY THE SKIP. A forced route step is
    not taken for you: that is the step where the hand visibly empties, which is most of what
    there is to watch." A lone skip lost its own auto-take for the same reason, once the
    candidate was one that lifts an acolyte off the board.

    TAKING A RESOURCE MOVES SOMETHING, so it stays a press even where the board could answer it:
    the press is where a player learns which tile paid them. Measured: of the 13 groups that pay
    anything at all, 6 offer a single combination, so this is the commonest shape step II has.

    AND THE GREYING IS WHAT MAKES THAT PRESS FINDABLE -- one bright counter on one tile, with
    every other counter on the board stood down.

    Falsify: take a forced step for the player; leave the single answer ungreyed among the rest;
    let the step close before it has been pressed.
    """
    order = _tithe_token()["order"]
    pre = _tax_prelude(tmpl, geo, _tax_offers([("stone", "stone")], order))

    forced = _node(pre, "(function(){"
                        " reading(2, 0, {produce: ['stone']});"
                        " taxTake1('wheat');"
                        " var opened = {tax2: S.tax2.slice(), step2: taxStep2Open(),"
                        "               made: !!liveTurnMade(), line: taxLine(),"
                        "               only: taxMarkState('produce', 'stone', false),"
                        "               other: taxMarkState('construct', 'stone', false),"
                        "               asking: taxStillAsking()};"
                        " var first = taxTake2('produce', 'stone');"
                        " var second = taxTake2('produce', 'stone');"
                        " return {opened: opened, first: first, second: second,"
                        "         tax2: S.tax2.slice(), step2: taxStep2Open(),"
                        "         made: !!liveTurnMade(), line: taxLine()};"
                        " })()")
    opened = forced["opened"]
    assert opened["tax2"] == [] and opened["step2"] is True, (
        "the only resource on offer was taken for the player instead of asked: %s" % opened)
    # THE ENGINE HAS ONE TURN LEFT HERE AND THE BOARD IS STILL ASKING, which is the pair that
    # used to be the same fact. Only one combination is on offer, so answering step I narrows
    # the turns to one -- and a confirm that read "is there one turn left" lit over a step II
    # nobody had pressed, which would have sent resources the player never chose.
    assert opened["made"] is True, (
        "this position no longer narrows to one turn at step I, so the guard below measures "
        "nothing: %s" % opened)
    assert opened["asking"] is True, (
        "the board does not know it is still asking step II: %s" % opened)
    # THE CONFIRM'S OWN HALF OF THIS IS HELD BY test_the_press_sends_the_turn_and_then_ends_it,
    # which drives confirmable() and advancePhase() with everything they read.
    assert opened["line"] == "Taxation (%s) \u2014 %s (0/2)" % (
        geo.as_dict()["lines"]["dutyValue"].replace("%s", "2"),
        geo.as_dict()["lines"]["taxStep2"]), (
        "the line does not ask for the two it is owed: %r" % opened["line"])
    assert opened["only"] == {"press": True, "lit": False, "dim": False}, (
        "the single resource on offer is not what may be pressed: %s" % opened["only"])
    assert opened["other"] == {"press": False, "lit": False, "dim": True}, (
        "the grey does not point at the single press on offer: %s" % opened["other"])
    assert forced["first"] is True and forced["second"] is True, (
        "the same counter could not be pressed twice for two of one resource: %s" % forced)
    assert forced["tax2"] == ["stone", "stone"], (
        "two presses on one counter did not take two of its resource: %s" % forced["tax2"])
    assert forced["step2"] is False and forced["made"] is True, (
        "the step is still open with both resources pressed: %s" % forced)

    # AND A STEP WITH TWO ANSWERS IS NO DIFFERENT, which is the point: there is one rule now.
    asked = _node(_tax_prelude(tmpl, geo, _tax_offers(
        [("stone", "stone"), ("stone", "silver"), ("silver", "silver")], order)),
        "(function(){"
        " reading(2, 0, {produce: ['stone'], allocation: ['silver']});"
        " taxTake1('wheat');"
        " return {tax2: S.tax2.slice(), step2: taxStep2Open()};"
        " })()")
    assert asked["tax2"] == [] and asked["step2"] is True, (
        "a step with two answers answered itself: %s" % asked)


@needs_node
def test_the_duty_value_is_not_read_until_the_sow_is_settled(tmpl, geo):
    """RUN, NOT READ: two routes onto one tile, and no question until one is walked.

    A DUTY VALUE BELONGS TO A SOW AND NOT TO A TILE. Two routes can leave different numbers of
    acolytes standing on the same tile and read different strengths, so there is no reading to
    ask for while both are still on offer -- and asking about either one would name a number that
    belongs to a turn the player has not chosen.

    IT IS ALSO WHAT MAKES ANY ONE OFFER SAFE TO ASK ABOUT. Once every remaining turn agrees about
    where the acolytes went, they would all get the same answer, so the board quotes the first.

    Falsify: answer the question while the routes still differ; key the reading by a decision id,
    which changes as step I narrows and would refetch the same answer.
    """
    order = _tithe_token()["order"]
    offers = _tax_offers([("stone", "stone")], order)
    offers += [_tax_offer(one, ("stone", "stone"), route=[2, 3]) for one in order]
    pre = _tax_prelude(tmpl, geo, offers, extra=['WALK = {at: "1", leaf: null};'])

    got = _node(pre, "(function(){"
                     " var open = taxQuestion();"
                     " WALK.leaf = '1/2';"
                     " var settled = taxQuestion();"
                     " var before = {at: settled.at, id: settled.id};"
                     " taxTake1(TITHE.order[TITHE.order.length - 1]);"
                     " var after = taxQuestion();"
                     " return {open: open, at: before.at, id: before.id,"
                     "         after: after.at, afterId: after.id,"
                     "         live: settled.live.length};"
                     " })()")
    assert got["open"] is None, (
        "the board asked for a duty value while two sows were still on offer: %s" % got["open"])
    assert got["live"] == 3, (
        "walking the sow left %r turns, and three of the six end at that tile" % got["live"])
    # THE FIRST OFFER REALLY DOES MOVE, which is what makes the test above worth making. A
    # harness where it happened to stay put would pass whatever the page keyed the reading to.
    assert got["id"] != got["afterId"], (
        "the first offer left is the same one before and after step I, so this measures "
        "nothing: %r" % got["id"])
    assert got["at"] == got["after"], (
        "the reading is keyed to something step I changes, so answering step I would fetch the "
        "same duty value again: %r then %r" % (got["at"], got["after"]))


@needs_node
def test_a_paying_cornucopia_shows_its_three_and_an_unpaying_one_does_not(tmpl, geo):
    """RUN, NOT READ: the spread, for both of the reasons it has.

    A CORNUCOPIA IS NOT A RESOURCE ANYBODY GAINS. tithe.py's wildcard resolves to wheat, stone or
    silver and never to itself, so a tile paying step II with a cornucopia on it has to show the
    three behind it -- and a board that left the cornucopia standing would be offering a resource
    that does not exist.

    AND WHILE TAXATION IS ASKING, THE SPREAD FOLLOWS WHO IS PAYING AND NOT WHAT IS SELECTED. A
    tithe is not being chosen then. The two reasons live in one function so neither can quietly
    answer for the other.

    Falsify: spread by the selection while a question is open; spread every tile; keep the
    tithe's reason while Taxation is asking.
    """
    order = _tithe_token()["order"]
    pre = _tax_prelude(tmpl, geo, _tax_offers(
        [("stone", "stone"), ("stone", "silver"), ("silver", "silver")], order),
        extra=["function titheAt(slug){ return slug === 'give_alms' ? TITHE.wild : 'stone'; }",
               _function(tmpl, "markSpreadAt")])

    asking = _node(pre, "(function(){"
                        " reading(2, 0, {produce: ['stone'], allocation: ['silver']});"
                        " var before = markSpreadAt('produce');"
                        " taxTake1('wheat');"
                        " return {payer: markSpreadAt('produce'),"
                        "         other: markSpreadAt('construct'),"
                        "         chosen: markSpreadAt('taxation'),"
                        "         beforeStepTwo: before};"
                        " })()")
    assert asking["payer"] is True, (
        "a tile paying step II does not show the resources it is paying: %s" % asking)
    assert asking["other"] is False, (
        "a tile paying nothing spreads anyway: %s" % asking)
    assert asking["chosen"] is False, (
        "the tile whose action was chosen spreads, so the selection is still answering while "
        "Taxation is asking: %s" % asking)
    # AND NOT ONE STEP EARLIER. The swap is what says "these are the three you may press", so it
    # arrives with the press that may be made and not with the one before it.
    assert asking["beforeStepTwo"] is False, (
        "a paying cornucopia spreads while step I is still the question: %s" % asking)

    # ---- AND IT STAYS SPREAD ON A TILE THAT PAID, after the step has closed.
    #
    # The lit resource is the only thing on the board that says what step II took, and a
    # cornucopia standing back up in front of it would hide it. A tile that was ASKED and gave
    # nothing stands its own face back up, because there is nothing of its to show.
    after = _node(pre, "(function(){"
                       " reading(2, 0, {produce: ['stone'], allocation: ['silver']});"
                       " taxTake1('wheat');"
                       " taxTake2('produce', 'stone'); taxTake2('produce', 'stone');"
                       " return {open2: taxStep2Open(), tax2: S.tax2.slice(),"
                       "         gave: markSpreadAt('produce'),"
                       "         gaveNothing: markSpreadAt('allocation')};"
                       " })()")
    assert after["open2"] is False and after["tax2"] == ["stone", "stone"], (
        "the step did not close on two stone, so this measures nothing: %s" % after)
    assert after["gave"] is True, (
        "the tile that paid stands its cornucopia back up, hiding the resource it gave: %s"
        % after)
    assert after["gaveNothing"] is False, (
        "a tile that was asked and paid nothing is still spread: %s" % after)

    # AND WITH NO QUESTION OPEN THE TITHE'S OWN REASON IS BACK, unchanged.
    tithe = _node(pre, "(function(){"
                       " S.slot = TITHE_SLOT; S.duty = 'give_alms';"
                       " return {wild: markSpreadAt('give_alms'),"
                       "         plain: markSpreadAt('produce')};"
                       " })()")
    assert tithe["wild"] is True and tithe["plain"] is False, (
        "the wildcard's own spread no longer works where no Taxation question is open: %s"
        % tithe)


@needs_node
def test_the_line_speaks_for_taxation_even_once_the_turn_is_made(tmpl, geo):
    """RUN, NOT READ: the phase line, over a turn the engine would take.

    THE COUNT EXISTS TO REACH (2/2), and a turn with every answer in IS one of the engine's -- so
    a line asked only for a turn that is NOT yet one of them falls silent at the press that
    answers it, and hands the board back to "Select a Duty Action where your Acolytes stand".
    That is the shape of the bug that cost a whole round once already: the end-of-turn send was
    written below the phase branching and the sow branch answered the press instead.

    SO IT IS ASKED BEFORE THAT GATE and the gate keeps the fallback for duty actions that still
    cannot be completed.

    Falsify: move the call below the `!liveTurnMade()` gate; drop it; let it answer for a board
    with no action chosen.
    """
    g = geo.as_dict()
    pre = "\n".join([
        # PHASES EMPTY AND NOTHING BETWEEN, so the tail of the function has somewhere to land:
        # the last case here presses on with no action chosen, which falls through everything.
        "var GEO = %s;" % json.dumps({"lines": g["lines"], "sowPhase": g["sowPhase"],
                                      "livePhase": g["livePhase"], "phases": [],
                                      "players": g["players"]}),
        'var TITHE_SLOT = "tithe";',
        "var BETWEEN = null;",
        'var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: GEO.livePhase, duty: "taxation", slot: "actionA", tithe: null,'
        ' lifted: true, resolved: false};',
        "var WALK = {at: null, leaf: null, why: \"\"};",
        "var LIVE_TURN = [{id: 'one'}], LIVE_END = null, SETUP_SOW = null, MADE = {id: 'one'};",
        "function liveTurnMade(){ return MADE; }",
        "function setupSowMade(){ return null; }",
        "function chosenResolution(){ return {resolution: 'taxation', step: null}; }",
        "function taxLine(){ return 'TAXATION SAID THIS'; }",
        "function askedIn(){ return null; } function sowNode(){ return {}; }",
        "function sowLine(){ return 'a walk'; } function titheName(x){ return x; }",
        "function anythingHireable(){ return false; } function endTurnLine(){ return ''; }",
        _still_to_choose_quiet(tmpl),
        _function(tmpl, "phaseLine"),
        _alloc_absent(tmpl),
    ])

    def ask(js):
        return _node(pre, "(function(){ %s })()" % js)

    assert ask("return phaseLine();") == "TAXATION SAID THIS", (
        "the line does not speak for Taxation over a turn the engine would take")
    assert ask("MADE = null; return phaseLine();") == "TAXATION SAID THIS", (
        "the line does not speak for Taxation over a turn still being assembled")
    # AND THE FALLBACK IS STILL THERE for the duty actions that cannot be completed.
    assert ask("MADE = null; taxLine = function(){ return null; };"
               " return phaseLine();") == g["lines"]["turnStillOpen"], (
        "a half-answered turn with no questions of its own lost its line")
    # AND NOTHING IS SAID FOR A BOARD WITH NO ACTION CHOSEN, which is the sow's own question.
    assert ask("S.slot = null; MADE = null;"
               " return phaseLine();") != "TAXATION SAID THIS", (
        "the line speaks for a duty action nobody has chosen")


def test_the_duty_value_is_asked_for_once_and_not_from_render(tmpl):
    """THE FETCH BELONGS TO THE PRESS, because render() only sets classes.

    Every cue on this board is a function of the state and render() is where classes are set from
    it -- it runs on every slider nudge and on every redraw of a board nobody has touched. A fetch
    in there would ask the server for a duty value because somebody moved a rectangle.

    AND IT IS GUARDED AGAINST ASKING TWICE. One reading is held and one request is in the air, so
    a redraw between the press and the answer cannot start a second.

    AND TWO DUTIES WANT THE READING NOW. Taxation needs the number its step II count is out of
    and Allocation needs the number its move count is out of, so the three sites that choose an
    action ask in one word -- `dutyAsk` -- and that word is held to calling both. A site asking
    only one of them would leave the other's count without a number, which is a line that reads
    "(1/undefined)" rather than a board that fails.

    Falsify: call either asker from render; drop either guard from either asker; ask a route
    other than the duty one; have a press ask only one duty; drop one from dutyAsk.
    """
    for fn, held, asking in (("taxAsk", "TAX", "TAX_ASKING"),
                             ("allocAsk", "ALLOC", "ALLOC_ASKING")):
        body = _code(_function(tmpl, fn))
        assert "/duty.json?decision_id=" in body, (
            "%s no longer asks the server for the reading:\n%s" % (fn, body))
        assert "%s.at === q.at" % held in body and "%s === q.at" % asking in body, (
            "%s is not guarded against being made twice:\n%s" % (fn, body))
        assert "encodeURIComponent" in body, (
            "%s puts the decision id into a query string unescaped, and the ids carry ':' and "
            "',':\n%s" % (fn, body))
    render = _code(_function(tmpl, "render"))
    for fn in ("taxAsk", "allocAsk", "dutyActionChosen"):
        assert fn not in render, (
            "render() asks the server for a duty value through %s, so a slider nudge fetches "
            "one:\n%s" % (fn, render))
    for fn in ("lookAtDuty", "select", "pickAction"):
        assert "dutyActionChosen();" in _code(_function(tmpl, fn)), (
            "%s can choose a duty action without the reading ever being asked for" % fn)
    # AND THE ONE WORD REACHES BOTH. Three sites calling it is worth nothing if it asks for one.
    #
    # AND IT REBUILDS THE PANEL, which is the other half of choosing an action: whether the
    # acolytes may be moved is a fact about WHICH action is chosen, and the panel is built from
    # it. Without that the spaces never learn the question has opened -- the line asks for a move
    # over an Abbey that takes no press, which is how it was found.
    fan = _code(_function(tmpl, "dutyActionChosen"))
    for does in ("taxAsk()", "allocAsk()", "drawPlayerBoard()"):
        assert does in fan, (
            "dutyActionChosen does not call %s, so choosing an action leaves that undone:\n%s"
            % (does, fan))


@needs_node
def test_the_wheel_is_measured_from_the_plates_that_are_on_it(tmpl):
    """RUN, NOT READ: a hidden plate among the wheel's own.

    THE BUILDING COLUMNS ARE PLACED OFF MEASURED EDGES, because three sliders move the
    rectangles and a number worked out from geometry would line up at the opening settings and
    nowhere else. The edges come from the board's own `.dcell` and `.iplate` children.

    AND A PLATE THAT IS NOT DISPLAYED HAS NO EDGES. `offsetLeft` answers 0 for one, which is not
    a left edge -- it is the absence of one. Taxation's own frame is laid out on every rebuild
    and shown only while its first step is being asked, so counting it while hidden measured the
    wheel as starting at the canvas edge and moved BOTH columns with it: the first column landed
    under the player's own panel, at game start, before anything had been pressed. Reported from
    a screenshot of exactly that.

    Falsify: count a plate with no box; take the left edge from the first plate rather than the
    smallest; answer a finite edge when nothing is displayed.
    """
    plate = "function p(x, w){ return {offsetLeft: x, offsetWidth: w}; }"
    got = _node("\n".join([plate, _function(tmpl, "wheelEdges")]),
                "(function(){"
                " var on = [p(100, 100), p(300, 100), p(500, 100)];"
                " var hidden = p(0, 0);"
                " var plain = wheelEdges(on);"
                " var shuffled = wheelEdges([on[2], on[0], on[1]]);"
                " var withHidden = wheelEdges([hidden].concat(on).concat([hidden]));"
                " var none = wheelEdges([hidden, hidden]);"
                " return {plain: plain, withHidden: withHidden,"
                "         shuffled: shuffled,"
                "         noneFinite: isFinite(none.left) || isFinite(none.right)};"
                " })()")

    assert got["plain"] == {"left": 100, "right": 600}, (
        "the wheel's own plates are no longer measured from their outermost edges: %s"
        % got["plain"])
    # AND THEY ARE THE OUTERMOST AND NOT THE FIRST, which the order above cannot tell apart:
    # the plates are built face by face round a ring, so the one drawn first is not the one on
    # the left at every slider setting.
    assert got["shuffled"] == got["plain"], (
        "the edges follow the order the plates were built in rather than where they are: %s "
        "against %s" % (got["shuffled"], got["plain"]))
    assert got["withHidden"] == got["plain"], (
        "a plate with no box moved the wheel's edges, which is what put the first building "
        "column under the player's panel: %s against %s" % (got["withHidden"], got["plain"]))
    assert got["noneFinite"] is False, (
        "edges were answered for a wheel with nothing displayed on it, so the caller's "
        "`isFinite` gate cannot refuse to draw: %s" % got)


def test_taxations_frame_and_its_three_are_built_standing_down(tmpl):
    """They are laid out on every rebuild and shown only when step I is asked.

    THE SAME RULE THE CORNUCOPIA'S THREE FOLLOW, and for the same reason: drawGrid runs after
    render() at boot and on every slider event, so anything created without `away` is on the
    board until something else happens to re-render it.

    AND THE FRAME IS WHY THE MEASUREMENT ABOVE MATTERS. It is a direct `.iplate` child of the
    board -- which is exactly what drawBuildings measures the wheel from -- so it being hidden at
    rest is not a detail of appearance, it is the state the edges are read in.

    Falsify: build either of them showing; drop `iplate` from the frame, which would take its
    ground and its border with it.
    """
    grid = _code(_function(tmpl, "drawGrid"))
    assert '"iplate tframe taxframe away"' in grid, (
        "Taxation's frame is not built standing down, so it flashes on every rebuild -- and is "
        "measured as part of the wheel while it does:\n%s"
        % grid[max(0, grid.find("taxframe") - 400):grid.find("taxframe") + 400])
    assert '"tmark pick taxpick away"' in grid, (
        "Taxation's three are built showing, so they flash on every rebuild")


def test_the_confirm_is_greyed_rather_than_taken_away(tmpl):
    """A control that disappears teaches nothing about why it is not there.

    IT USED TO GO. `display:none` was inherited from the three Confirm buttons this column
    replaced, each drawn only while its own slot was selected -- so a board with nothing chosen
    looked like a board with no confirm on it, and the press a player was waiting for was not
    there to be waited for.

    GREYED THE WAY EVERYTHING ELSE UNAVAILABLE ON THIS BOARD IS. `.tmark.dim` takes the ink down
    and the colour out of a resource that cannot answer the question in front of you; this says
    the same thing the same way, so the board has one language for "not now" rather than two.

    AND THE POINTER STILL CANNOT FIND IT, which was the whole reason the rule used `display`
    rather than `visibility`: a dark square that answers the pointer is a press that is not
    there. `pointer-events:none` keeps that and keeps the control.

    Falsify: hide it again; leave it pressable; let it brighten under the pointer.
    """
    said = re.search(r"\n\.mark\.off\{([^}]*)\}", _tmpl_text())
    assert said, "the commit mark has no rule for having nothing to confirm"
    rule = said.group(1).replace(" ", "")
    assert "display:none" not in rule, (
        "the confirm is taken away rather than greyed, so nothing says why it is not pressable: "
        "%r" % rule)
    assert "filter:" in rule, "the greyed confirm is not actually greyed: %r" % rule
    # AND THE POINTER IS TAKEN BACK AT THE REACH IT WAS GIVEN AT. `#controls .mark` hands the
    # column its presses, and an id beats two classes -- so a bare `.mark.off` rule loses to it
    # and the greyed control goes on answering the pointer. It computed to `auto` on the built
    # page until the off rule answered at the same reach, which no amount of reading the rule in
    # isolation would have shown.
    assert re.search(r"#controls\s+\.mark\.off\{[^}]*pointer-events:none", _tmpl_text()), (
        "the greyed confirm answers the pointer, because the rule that takes it away is "
        "outranked by `#controls .mark`")
    # AND IT IS STILL DRAWN FROM THE ONE CONDITION, which is the half that must not drift.
    assert re.search(r'toggle\("off", !confirmable\(\)\)', _code(_function(tmpl, "render"))), (
        "the confirm is no longer drawn from whether this phase may be left")


@needs_node
def test_a_served_restart_asks_the_game_rather_than_its_own_snapshot(tmpl):
    """RUN, NOT READ: the restart, over a game and over a recording.

    `TURN_OPENED` is taken when the SOW PHASE opens. Over a recording that is the top of a turn,
    because the page IS the game there. Over a served one it is whenever the page last happened
    to be in Sowing -- so the restart put all five acolytes back in the City under a board still
    reading Round 1, with the seats before this one un-sown. Reported as exactly that.

    AND THE POSITION ALONE WAS THE ANSWER FOR HALF A TURN. A turn is TWO decisions -- the whole
    turn, then the end of it -- so between them the action has been SENT, and re-reading there
    lands on the position the board is already drawing. The mark was live, lit, and did nothing,
    which is how it was reported. So the game is asked to take the turn back FIRST, and the
    re-read is what it already was; where nothing of the turn has been sent the server keeps every
    decision, which is why there is no phase test on this side.

    Falsify: restore the snapshot over a served game; ask the game over a recording; read the
    position while a decision is in flight; read it back without asking for the turn first.
    """
    pre = "\n".join([
        "var SERVED = false, SENDING = false, TURN_OPENED = null;",
        "var did = [];",
        # A SYNCHRONOUS THENABLE, because what is being checked is ORDER and not timing: which
        # of the two things the restart does happens first, and whether the other one happens at
        # all. A real promise would defer both past the end of this expression.
        "var TOLD = true;",
        # AND IT RECORDS THE DOOR AS IT FINDS IT, so "holds it while it runs" is something this
        # can fail on rather than something the comment above it asserts.
        "function tellTheGame(path, said){ did.push('told:' + path + ':sending=' + SENDING);"
        " return {then: function(f){ if (TOLD) f({}); return this; },"
        "         catch: function(f){ if (!TOLD) f(new Error('the game refused')); return this; }}; }",
        "function sowStopRun(){ did.push('stopped'); }",
        "function restoreTurn(s){ did.push('restored:' + s); return true; }",
        "function drawGrid(){ did.push('grid'); } function sowDraw(){ did.push('sow'); }",
        "function becomeTheGame(){ did.push('became'); }",
        "function drawPhases(){ did.push('phases'); } function draw(){ did.push('draw'); }",
        "function drawCanvas(){ did.push('canvas'); } function note(t){ did.push('note:' + t); }",
        "var FOUND = true;",
        "function findTheGame(then){ did.push('asked'); then(FOUND); }",
        _function(tmpl, "restartTurn"),
        _function(tmpl, "restartFromTheGame"),
    ])

    def ask(js):
        return _node(pre, "(function(){ %s })()" % js)

    served = ask("SERVED = true; TURN_OPENED = 'a stale snapshot';"
                 " var out = restartTurn(); return {out: out, did: did};")
    assert served["out"] is True, "the restart refused over a served game: %s" % served
    assert "asked" in served["did"], (
        "the restart did not read the position back: %s" % served["did"])
    assert not [d for d in served["did"] if d.startswith("restored")], (
        "the restart put a page snapshot back over a served game, which is how a board reading "
        "Round 1 lost every seat's opening sow: %s" % served["did"])
    assert served["did"].index("stopped") < served["did"].index("asked"), (
        "the walk was still running while the position was read, so a tick can land on the "
        "board after it has been put back: %s" % served["did"])
    # ---- AND THE TURN IS TAKEN BACK BEFORE THE POSITION IS READ, which is the whole of the fix.
    assert "told:/restart:sending=true" in served["did"], (
        "the restart read the position without asking the game to take the turn back with the "
        "door held, which is the press that did nothing at the end of every turn: %s"
        % served["did"])
    assert (served["did"].index("told:/restart:sending=true")
            < served["did"].index("asked")), (
        "the position was read before the turn was taken back, so the board drew the position it "
        "was already drawing: %s" % served["did"])
    assert served["did"].count("told:/restart:sending=true") == 1, (
        "the turn was taken back more than once in one press, which walks past the top of this "
        "turn and into the one before it: %s" % served["did"])

    # ---- AND A RECORDING IS STILL PUT BACK FROM THE SNAPSHOT, which is all it has.
    recorded = ask("SERVED = false; TURN_OPENED = 'the turn as it opened';"
                   " var out = restartTurn(); return {out: out, did: did};")
    assert recorded["out"] is True and "restored:the turn as it opened" in recorded["did"], (
        "a board with no game behind it no longer restores its own snapshot: %s" % recorded)
    assert "asked" not in recorded["did"], (
        "a board with no game behind it asked a server that is not there: %s" % recorded["did"])
    assert not [d for d in recorded["did"] if d.startswith("told:")], (
        "a board with no game behind it asked one to take a turn back: %s" % recorded["did"])

    # ---- NOTHING TO GO BACK TO IS NOT A FAILURE.
    empty = ask("SERVED = false; TURN_OPENED = null;"
                " var out = restartTurn(); return {out: out, did: did};")
    assert empty["out"] is False and empty["did"] == [], (
        "a restart with no snapshot and no game did something: %s" % empty)

    # ---- AND NOT WHILE A DECISION IS IN FLIGHT.
    sending = ask("SERVED = true; SENDING = true;"
                  " var out = restartTurn(); return {out: out, did: did};")
    assert sending["out"] is False and sending["did"] == [], (
        "the restart read the position while a decision was still in flight, so it would draw "
        "the position that decision has already moved: %s" % sending)

    # ---- AND A GAME THAT HAS GONE SAYS SO RATHER THAN DRAWING.
    gone = ask("SERVED = true; FOUND = false;"
               " var out = restartTurn(); return {out: out, did: did};")
    assert [d for d in gone["did"] if d.startswith("note:")], (
        "a restart against a game that is no longer there said nothing: %s" % gone["did"])
    assert "became" not in gone["did"], (
        "the board redrew itself from a game it could not read: %s" % gone["did"])

    # ---- AND A REFUSED TAKE-BACK IS SAID OUT LOUD AND DRAWS NOTHING.
    refused = ask("SERVED = true; TOLD = false;"
                  " var out = restartTurn(); return {out: out, did: did, sending: SENDING};")
    assert [d for d in refused["did"] if d.startswith("note:")], (
        "a restart the game refused said nothing, so it looks like a press that never "
        "registered: %s" % refused["did"])
    assert "asked" not in refused["did"], (
        "the board read a position back from a take-back that was refused: %s" % refused["did"])
    # AND THE DOOR IS LET GO OF AGAIN. A restart holds it while it runs, for the reason a decision
    # does; one that kept hold of it after a refusal would leave the board unable to press
    # anything at all.
    assert refused["sending"] is False, (
        "a refused restart left the board thinking a decision was still in flight")
    done = ask("SERVED = true; var out = restartTurn(); return {sending: SENDING, out: out};")
    assert done["sending"] is False, (
        "a finished restart left the board thinking a decision was still in flight")


def test_the_restart_clears_nothing_a_new_position_does_not(tmpl):
    """The restart holds no opinion about what a turn starts as.

    takeThePosition() puts the hand down, the slot back, the walk at its root and every resource
    an action was holding, because that is what arriving at a position means. A restart that
    cleared one more thing than that would be a third opinion about the top of a turn -- and the
    two that already exist, the snapshot and the position, have disagreed once already.

    Falsify: reset state inside the restart; reach for TURN_OPENED on a served board.
    """
    body = _code(_function(tmpl, "restartFromTheGame"))
    assert "findTheGame" in body, (
        "the served restart no longer reads the position back:\n%s" % body)
    assert "TURN_OPENED" not in body, (
        "the served restart reaches for the page's own snapshot:\n%s" % body)
    for field in ("S.hand", "S.slot", "S.lifted", "putResourcesDown", "setWalk"):
        assert field not in body, (
            "the served restart puts %s back itself, which takeThePosition already does -- two "
            "answers to what a turn starts as:\n%s" % (field, body))


@needs_node
def test_naming_a_resource_plays_that_resources_own_sound(tmpl):
    """RUN, NOT READ: the press that says WHICH resource makes that resource's sound.

    THE CUE IS THE RESOURCE'S NAME, and the build's cue slots are the tithe keys, so there is no
    mapping that could be wrong. That is exactly why this has to be driven: a press that played
    `sfx("select")` compiles, builds, ships, and sounds like the board did before the three clips
    existed. Nothing fails. Nothing says anything.

    AND THE CORNUCOPIA IS THE ONE PRESS HERE THAT STAYS A CLICK. It names nothing -- it opens the
    three that replace it -- so it is a selection like any other and should sound like one. A
    board that played a resource there would be naming a resource the player has not chosen.

    THE KEY IS ALSO STILL THE KEY, which is the half a sound change could quietly break: the
    press had to start reading `el.dataset.tithe` one line earlier to have something to play, and
    a read in the wrong place leaves the cue undefined or the selection unset. Both halves are
    returned from the same press.

    Taxation's two presses are the guard below. This is the tithe counter's own.

    Falsify: play a literal cue at the press; invert resourceCue's test, so the wildcard gets a
    resource cue and a resource gets the click; move the key's read back under the sound.
    """
    tithe = _tithe_token()
    pre = "\n".join([
        "var TITHE = %s;" % json.dumps(tithe),
        'var TITHE_SLOT = "tithe";',
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, duty: null, slot: null, tithe: null};",
        "var CUES = [];",
        "function sfx(c){ CUES.push(c); } function sfxWake(){} function render(){}",
        # NO TAXATION QUESTION IS OPEN, so the press takes the tithe route this guard is about.
        "function taxQuestion(){ return null; }",
        "function canTitheAt(){ return true; }",
        # AND A DUTY PRESS WOULD BE VISIBLE RATHER THAN SILENT. titheAtTile falls through to
        # lookAtDuty where a tithe cannot be taken; a stub that did nothing would read as "played
        # no cue", which is what half of this guard is asserting.
        'function lookAtDuty(){ CUES.push("LOOKED AT THE DUTY INSTEAD"); }',
        _function(tmpl, "resourceCue"),
        _function(tmpl, "titheAtTile"),
        "function press(key){",
        "  CUES = []; S.tithe = undefined;",
        "  titheAtTile({stopPropagation: function(){},",
        '               currentTarget: {dataset: {duty: "produce", tithe: key}}});',
        "  return {cues: CUES, tithe: S.tithe};",
        "}",
    ])
    every = list(tithe["order"]) + [tithe["wild"]]
    got = _node(pre, "{%s}" % ", ".join(
        "%s: press(%s)" % (json.dumps(k), json.dumps(k)) for k in every))

    for key in tithe["order"]:
        assert got[key]["cues"] == [key], (
            "pressing the %s counter played %s, so naming a resource does not sound like that "
            "resource" % (key, got[key]["cues"]))
        assert got[key]["tithe"] == key, (
            "pressing the %s counter left S.tithe as %r, so the sound was read out of the press "
            "and the selection was not" % (key, got[key]["tithe"]))
    wild = tithe["wild"]
    assert got[wild]["cues"] == ["select"], (
        "pressing the cornucopia played %s; it names no resource and should still click"
        % got[wild]["cues"])
    assert got[wild]["tithe"] is None, (
        "pressing the cornucopia set S.tithe to %r, so it answered the question it exists to ask"
        % got[wild]["tithe"])


@needs_node
def test_taxations_two_steps_play_what_they_take(tmpl, geo):
    """RUN, NOT READ: both of Taxation's presses make the sound of the resource they take.

    THESE ARE THE OTHER TWO PLACES A RESOURCE IS NAMED, and they are the reason option (a) is
    one change rather than a sequence: a Taxation turn that gains three resources makes three
    sounds because the player makes three presses, each one as they make it. Nothing has to be
    queued, spaced or played in order, because the order is the player's.

    A REFUSED PRESS IS STILL SILENT. The greying is what says why, and it says it before the
    press. A cue on a press that changed nothing would be the board answering a question the
    player did not get to ask.

    Falsify: play a literal cue at either press; sound a press that was refused.
    """
    order = list(_tithe_token()["order"])
    wheat, stone, silver = order[0], order[1], order[2]
    offers = _tax_offers([[stone, silver]], order)
    pre = _tax_prelude(tmpl, geo, offers, extra=[
        "var CUES = [];",
        # THE PRELUDE'S OWN `sfx` ONLY COUNTS. This one keeps the cue, which is the whole
        # question here, and a later declaration in the same scope is what wins.
        "function sfx(c){ CUES.push(c); }",
    ])
    got = _node(pre, (
        "(function(){"
        " reading(2, 0, {produce: [%(stone)s], allocation: [%(silver)s]});"
        " CUES = []; var ok1 = taxTake1(%(wheat)s); var one = CUES.slice();"
        " CUES = []; var ok2 = taxTake2(\"produce\", %(stone)s); var two = CUES.slice();"
        " CUES = []; var ok3 = taxTake2(\"allocation\", %(silver)s); var three = CUES.slice();"
        " CUES = []; var ok4 = taxTake2(\"produce\", %(stone)s);"
        " return {one: one, two: two, three: three, took: [ok1, ok2, ok3],"
        "         refused: ok4, afterRefusal: CUES};"
        " })()") % {"wheat": json.dumps(wheat), "stone": json.dumps(stone),
                    "silver": json.dumps(silver)})

    assert got["took"] == [True, True, True], (
        "the three presses did not all land: %s" % got["took"])
    assert got["one"] == [wheat], (
        "step I took %s and played %s" % (wheat, got["one"]))
    assert got["two"] == [stone], (
        "step II took %s and played %s" % (stone, got["two"]))
    assert got["three"] == [silver], (
        "step II took %s and played %s" % (silver, got["three"]))
    assert got["refused"] is False and got["afterRefusal"] == [], (
        "a press with nothing left to answer returned %r and played %s"
        % (got["refused"], got["afterRefusal"]))


@needs_node
def test_the_confirm_sounds_like_what_the_press_actually_does(tmpl, gen):
    """RUN, NOT READ: every branch of the press driven, and the cue held against the act.

    ONE CONTROL, FIVE THINGS IT CAN DO, and it played `confirm` for all of them -- so refusing a
    skip the sow offered, or playing a whole turn, sounded exactly like finishing one. Only two
    of the five ANSWER anything: the setup sow, which is the one sow whose end is a decision the
    engine is waiting on, and the end of a turn. The rest are choices being made and sound like
    choices.

    THE CUE IS A READING OF advancePhase'S OWN BRANCHES, so the two can drift -- and the drift
    would be silent, because a cue that names the wrong gesture still plays. This is what stops
    it: each case says both what the cue was AND what the press went on to do, so a branch that
    moves, or a condition that changes, breaks the pairing rather than the sound alone.

    THE CUE IS READ BEFORE THE PRESS, which is also how the page does it: advancePhase sends a
    decision and the state it was read from is gone afterwards.

    Falsify: play a literal cue at the mark; answer a sow refusal or a whole turn with `confirm`;
    answer a setup sow or an end of turn with `select`; sound a press that does nothing.
    """
    geo = gen.G.as_dict()
    pre = "\n".join([
        "var GEO = %s;" % json.dumps({"sowPhase": geo["sowPhase"], "livePhase": geo["livePhase"],
                                      "lines": geo["lines"]}),
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: GEO.livePhase, hand: [], lifted: true, resolved: false,"
        " slot: 'actionA', tithe: null, duty: null};",
        "var WALK = {at: null};",
        "var LIVE_TURN = null, LIVE_END = null, MADE = null, SETUP_SOW = null;",
        # THE FOUR ANSWERS THE BRANCHES TURN ON, each a variable so one case can set it.
        "var MADE_SETUP = null, REFUSABLE = false, FINISHED = false, COMMITTABLE = false;",
        "function setupSowMade(){ return MADE_SETUP; }",
        "function liveTurnMade(){ return MADE; }",
        "function sowRefusable(){ return REFUSABLE; }",
        "function sowFinishedItself(){ return FINISHED; }",
        "function committable(){ return COMMITTABLE; }",
        "var CHOSEN = {resolution: 'produce_wheat', step: null};",
        "function chosenResolution(){ return CHOSEN; }",
        "var ASKING = false;",
        "function taxStillAsking(){ return ASKING; }",
        # WHAT THE PRESS DID, recorded rather than inferred.
        "var DID = [];",
        "function sendDecision(kind, id){ DID.push('sent:' + id); }",
        "function sowDraw(){ DID.push('redrew'); }",
        "function crossToAction(){ DID.push('crossed'); return true; }",
        "function endTurn(){ DID.push('ended'); return true; }",
        "function commitTurn(){ DID.push('committed'); return true; }",
        "function declineReturn(){ return false; } function declineSkip(){}",
        _function(tmpl, "confirmable"),
        _alloc_absent(tmpl),
        _function(tmpl, "confirmCue"),
        _function(tmpl, "advancePhase"),
    ])

    # name, the state it is driven in, the cue it should play, what the press should then do
    CASES = [
        ("a press with nothing to confirm",
         "", None, []),
        ("the end of a turn, served",
         "LIVE_END = {id: 'end_turn'};", "confirm", ["sent:end_turn"]),
        ("a setup sow",
         "S.phase = GEO.sowPhase; SETUP_SOW = {}; MADE_SETUP = {id: 'setup_sow'};",
         "confirm", ["sent:setup_sow"]),
        # THE SETUP OFFER IS LEFT STANDING IN FRONT OF THE SOWS THAT ARE NOT SETUP SOWS, which
        # is what gives `SETUP_SOW &&` something to refuse. Both functions carry that clause; with
        # only `MADE_SETUP` to go on, a mutant that dropped it from one of them walked straight
        # through, because nothing in the harness could tell the two spellings apart. The state is
        # not one the board reaches -- setupSowMade() answers out of SETUP_SOW's own offers -- and
        # that is beside the point: what is being held here is that the cue and the act read the
        # same condition, which is a property of the code and not of a position.
        ("a question the sow offered, refused",
         "S.phase = GEO.sowPhase; REFUSABLE = true; MADE_SETUP = {id: 'setup_sow'};",
         "select", ["redrew"]),
        ("a refusal that ends the sow",
         "S.phase = GEO.sowPhase; REFUSABLE = true; FINISHED = true;"
         " MADE_SETUP = {id: 'setup_sow'};", "select", ["crossed"]),
        ("a whole turn, served",
         "LIVE_TURN = [{id: 'whole_turn'}]; MADE = {id: 'whole_turn'};",
         "select", ["sent:whole_turn"]),
        ("the end of a turn, over a recording",
         "S.resolved = true;", "confirm", ["ended"]),
        ("a turn committed over a recording",
         "COMMITTABLE = true;", "select", ["committed"]),
        # AND THE SOW BRANCH COMES FIRST, which no other case could show: both answer `select`,
        # so only the ACT tells the two orders apart. A board in the sow phase with a turn
        # already made refuses the sow's question rather than playing the turn.
        ("a sow still asking while a turn is made",
         "S.phase = GEO.sowPhase; REFUSABLE = true;"
         " LIVE_TURN = [{id: 'whole_turn'}]; MADE = {id: 'whole_turn'};", "select", ["redrew"]),
        # AND THE ORDER MATTERS WHERE THE TWO BRANCHES WOULD DISAGREE, which is the only place it
        # can be seen. Where a sow is merely refusing something both branches answer `select`, so
        # swapping them changes nothing; a setup sow answers `confirm`, so with a turn made as
        # well the two orders give different cues over the same act. Held for the same reason as
        # the case above: the cue reads advancePhase's branches IN ITS ORDER, and that is a
        # property of the code rather than of a position the board reaches.
        ("a setup sow with a turn made behind it",
         "S.phase = GEO.sowPhase; SETUP_SOW = {}; MADE_SETUP = {id: 'setup_sow'};"
         " LIVE_TURN = [{id: 'whole_turn'}]; MADE = {id: 'whole_turn'};",
         "confirm", ["sent:setup_sow"]),
    ]
    # EVERY CASE STARTS FROM THE SAME BOARD. They run in one scope, so without this the second
    # case's LIVE_END was still set in the third and the setup sow sent an end of turn -- which
    # the act half of this guard caught, and which is the reason it checks the act at all.
    reset = ("LIVE_END = null; LIVE_TURN = null; MADE = null; SETUP_SOW = null;"
             " MADE_SETUP = null; REFUSABLE = false; FINISHED = false; COMMITTABLE = false;"
             " ASKING = false; CHOSEN = {resolution: 'produce_wheat', step: null};"
             " S.phase = GEO.livePhase; S.resolved = false; S.hand = []; WALK.at = null;"
             " DID = [];")
    got = _node(pre, "[%s]" % ", ".join(
        "(function(){ %s var cue = confirmCue(); advancePhase(); return {cue: cue, did: DID}; })()"
        % (reset + " " + setup) for _n, setup, _c, _d in CASES))

    for (name, _setup, cue, did), saw in zip(CASES, got):
        assert saw["did"] == did, (
            "%s: the press did %s and this guard was written against %s, so the branch has "
            "moved and the cue below is being checked against the wrong act"
            % (name, saw["did"], did))
        assert saw["cue"] == cue, (
            "%s: the press did %s and played %r; it should play %r"
            % (name, saw["did"], saw["cue"], cue))

    # AND THE RULE SAID AS ACTS RATHER THAN AS CASES, which is the form it was asked for in: a
    # setup sow and the end of a turn answer, everything else chooses. The end of a turn has two
    # spellings because a served board sends it and a recording ends it itself, and they are one
    # gesture -- which is why this is a set of acts and not a count of states.
    answered = sorted({a for _n, _s, c, d in CASES if c == "confirm" for a in d})
    chosen = sorted({a for _n, _s, c, d in CASES if c == "select" for a in d})
    assert answered == ["ended", "sent:end_turn", "sent:setup_sow"], (
        "the confirm cue answers %s, which is not the setup sow and the end of a turn" % answered)
    assert chosen == ["committed", "crossed", "redrew", "sent:whole_turn"], (
        "the select cue answers %s, which is not every press that merely chooses" % chosen)

    # AND THE MARK ASKS FOR IT RATHER THAN NAMING ONE. The eight cases drive confirmCue and
    # advancePhase; a press that went back to naming its own cue would pass every one of them
    # and say nothing, because the function it stopped calling still answers correctly.
    code = _code(tmpl)
    press = re.search(
        r'if \(name === COMMIT\) e\.addEventListener\("click", function\(\)\{(.*?)\}\);',
        code, re.S)
    assert press, "the commit mark no longer takes its click here"
    assert "sfx(confirmCue())" in press.group(1), (
        "the commit press does not ask which cue it plays:\n%s" % press.group(1))
    assert 'sfx("confirm")' not in code, (
        "something still plays the confirm cue by name, so a press that merely chooses can be "
        "made to sound like one that answers")


# ---- ALLOCATION: ARRANGING ACOLYTES RATHER THAN COMPOSING A PATH ----------------------------
#
# THE SPACES ARE THE FIXTURE'S, NOT THE TREE'S, and that is deliberate. The board never writes an
# activity id -- the recording carries them and the panel draws what it is given -- so a harness
# that read the real six would be pinning the tree's names into a test of the board's arithmetic.
# The one guard that cares which names exist asks the generator for them.
_ALLOC_START = {"abbey": 2, "fields": 1, "engraver": 0, "vestry": 0, "stone_mason": 0}
_ALLOC_ORIGIN = 1
_ALLOC_ROUTE = [2]


def _alloc_offer(moves, duty=4):
    """One allocation turn the engine is offering, spelled the way `fields` spells it."""
    return {"type": "FullTurnAction",
            "decision_id": "turn:alloc:" + ("+".join("%s>%s" % m for m in moves) or "none"),
            "fields": {"origin": _ALLOC_ORIGIN, "route": list(_ALLOC_ROUTE),
                       "selected_duty": duty, "resolution": "allocation",
                       "allocation_moves": [{"source": s, "destination": d} for s, d in moves],
                       "ordination_steps": [], "tithe_resource": None}}


# THE OFFERS, CHOSEN SO EVERY ANSWER BELOW CAN BE WORKED OUT BY HAND.
#
# ONE OF THEM IS THE SAME ARRANGEMENT AS A LONGER SPELLING AND ONLY THE SHORT ONE IS HERE, which
# is what the engine does: `fields > engraver` is also "abbey to engraver, then fields to abbey",
# and the enumerator keeps the shortest. A duty value of two is what makes the three-move
# arrangement below unreachable, which is the limit the board must obey without naming it.
_ALLOC_OFFERS = [
    _alloc_offer([("abbey", "engraver")]),
    _alloc_offer([("fields", "abbey")]),
    _alloc_offer([("fields", "engraver")]),
    _alloc_offer([("abbey", "engraver"), ("abbey", "vestry")]),
    _alloc_offer([("abbey", "engraver"), ("fields", "vestry")]),
]


def _alloc_prelude(tmpl, geo, offers=None):
    g = geo.as_dict()
    acts = [k for k in _ALLOC_START if k != "abbey"]
    return "\n".join([
        "var GEO = %s;" % json.dumps({"duties": g["duties"], "players": g["players"],
                                      "livePhase": g["livePhase"], "sowPhase": g["sowPhase"],
                                      "lines": g["lines"]}),
        "var TITHE = %s;" % json.dumps(_tithe_token()),
        'var TITHE_SLOT = "tithe";',
        "var POS = %s;" % json.dumps({"allocation": 4}),
        "function sowPos(slug){ return POS[slug] === undefined ? -1 : POS[slug]; }",
        'var DUTIES = {allocation: {actionA: {name: "Allocation",'
        ' engineAction: "allocation", engineStep: null}}};',
        "function dutyOf(slug){ return DUTIES[slug]; }",
        "function canTitheAt(){ return true; }",
        "var SERVED = true, drawn = 0, panels = 0;",
        "function render(){ drawn++; } function drawPlayerBoard(){ panels++; }",
        "var CUES = [];",
        "function sfx(c){ CUES.push(c); } function sfxWake(){}",
        # WHERE THE ACOLYTES STAND BEFORE THE TURN MOVES ANY, on the seat that is playing.
        "var SEATS = {actingSeat: 0, seats: [{seat: 0, acting: true, abbey: %d,"
        " activities: %s}]};" % (
            _ALLOC_START["abbey"],
            json.dumps([{"id": k, "acolytes": _ALLOC_START[k]} for k in acts])),
        "var ALLOC = null, ALLOC_ASKING = null, TAX = null, TAX_ASKING = null;",
        'var S = {duty: "allocation", slot: "actionA", tithe: null, tax1: null, tax2: [],'
        " alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, phase: GEO.livePhase, hand: [], resolved: false};",
        # AND WHAT confirmable READS BESIDES ALLOCATION, so the gate itself can be asked here
        # and not only the question behind it. Held at the values that leave allocation the one
        # thing standing between the board and the press.
        "var LIVE_END = null, SETUP_SOW = null;",
        "function sowRefusable(){ return false; }",
        "function setupSowMade(){ return null; }",
        "function committable(){ return false; }",
        "function taxStillAsking(){ return false; }",
        'var WALK = {at: null, leaf: "%s"};' % "/".join(
            [str(_ALLOC_ORIGIN)] + [str(r) for r in _ALLOC_ROUTE]),
        "var LEGAL = {action: %s};" % json.dumps(
            [_offered(one) for one in (_ALLOC_OFFERS if offers is None else offers)]),
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "liveTurnOffers"),
        _function(tmpl, "sowKey"),
        _walk_quiet(tmpl),
        _function(tmpl, "chosenResolution"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        _function(tmpl, "liveTurnMade"),
        'var ABBEY = "abbey";',
        _function(tmpl, "allocTrim"),
        _function(tmpl, "allocSame"),
        _function(tmpl, "allocPlus"),
        _function(tmpl, "allocMoved"),
        _function(tmpl, "allocAny"),
        _function(tmpl, "allocSeat"),
        _function(tmpl, "allocStart"),
        _function(tmpl, "allocShows"),
        _function(tmpl, "allocQuestion"),
        _function(tmpl, "allocReading"),
        _function(tmpl, "allocWith"),
        _function(tmpl, "allocAllows"),
        _function(tmpl, "allocLiftable"),
        _function(tmpl, "allocStillAsking"),
        _function(tmpl, "allocTake"),
        _function(tmpl, "allocPut"),
        _function(tmpl, "allocPress"),
        _function(tmpl, "allocDraw"),
        _function(tmpl, "allocSpaceState"),
        _function(tmpl, "allocCost"),
        _alms_absent(tmpl),
        _dv_tables(),
        _function(tmpl, "dvSourceName"),
        _function(tmpl, "dvText"),
        _function(tmpl, "allocLine"),
        _function(tmpl, "putResourcesDown"),
        _function(tmpl, "confirmable"),
        "var LIVE_TURN = liveTurnOffers();",
        _walk_tree_from_the_offers(),
        "function reading(value, silver, raised, source){"
        " ALLOC = {at: allocQuestion().at, value: value,"
        " effective: value + (raised || 0),"
        " bonus: raised ? {amount: raised, source: source || null} : null,"
        " silver: silver}; }",
        "function net(){ return S.allocNet; }",
    ])


@needs_node
def test_an_arrangement_is_where_the_acolytes_ended_up(tmpl, geo):
    """RUN, NOT READ: the arithmetic the whole of Allocation rests on.

    THE ENGINE THROWS THE PATH AWAY. `allocation_outcome` records how many acolytes each space
    gained or lost and DROPS any space that ends level, so a move out and back is not a cheaper
    turn -- it is no turn at all. The board has to agree with that exactly, because it looks its
    turn up by the arrangement: a net that recorded a level space as a zero would compare unequal
    to the engine's own spelling of the same thing, and the board would stop recognising the turn
    it was holding.

    AND ORDER CANNOT MATTER, which is the other half: two sequences that move the same acolytes
    to the same places in a different order are one arrangement.

    Falsify: keep the zeroes; compare one way round only; count moves instead of destinations.
    """
    pre = "\n".join([
        _alloc_prelude(tmpl, geo),
        # THE BOARD'S RUNNING TOTAL, ONE DRAG AT A TIME, which is what `allocPlus` is for. This
        # used to drive `allocNetOf`, the page's own netting-up of an offer's moves; that went
        # with the raw fields in step 5c, because an offer carries the engine's own outcome now.
        # The arithmetic being asked about is the same and it is the half that remains: what the
        # presses so far come to.
        "function dragged(moves){"
        " var net = {}, i;"
        " for (i = 0; i < moves.length; i++){"
        "   net = allocPlus(net, moves[i].destination, 1);"
        "   net = allocPlus(net, moves[i].source, -1);"
        " } return net; }",
    ])
    got = _node(pre, "{"
        # A DETOUR CANCELS ENTIRELY, which is the engine's own example.
        ' there_and_back: dragged([{source: "abbey", destination: "fields"},'
        '                          {source: "fields", destination: "abbey"}]),'
        # AND THE SAME ARRANGEMENT REACHED TWO WAYS IS ONE ARRANGEMENT.
        ' long_way: dragged([{source: "abbey", destination: "engraver"},'
        '                    {source: "fields", destination: "abbey"}]),'
        ' short_way: dragged([{source: "fields", destination: "engraver"}]),'
        ' order_a: dragged([{source: "abbey", destination: "engraver"},'
        '                   {source: "fields", destination: "vestry"}]),'
        ' order_b: dragged([{source: "fields", destination: "vestry"},'
        '                   {source: "abbey", destination: "engraver"}]),'
        ' two_from_one: dragged([{source: "abbey", destination: "engraver"},'
        '                        {source: "abbey", destination: "vestry"}]),'
        ' same: allocSame({engraver: 1, fields: -1}, {fields: -1, engraver: 1}),'
        ' absent_is_not_zero: allocSame({engraver: 1}, {engraver: 1, fields: 0}),'
        ' missing_key: allocSame({engraver: 1}, {engraver: 1, fields: -1}),'
        ' other_way: allocSame({engraver: 1, fields: -1}, {engraver: 1})'
        "}")

    assert got["there_and_back"] == {}, (
        "a move out and back is recorded as %s; the engine drops every space that ends level, so "
        "it is not a turn at all" % got["there_and_back"])
    assert got["long_way"] == got["short_way"] == {"engraver": 1, "fields": -1}, (
        "two spellings of one arrangement came to %s and %s"
        % (got["long_way"], got["short_way"]))
    assert got["order_a"] == got["order_b"], (
        "the order of the moves changed the arrangement: %s against %s"
        % (got["order_a"], got["order_b"]))
    assert got["two_from_one"] == {"abbey": -2, "engraver": 1, "vestry": 1}, (
        "two acolytes out of the Abbey came to %s" % got["two_from_one"])
    assert got["same"] is True, "one arrangement written in two orders compared unequal"
    # A SPACE AT ZERO AND A SPACE ABSENT ARE THE SAME SPACE, which is what the trim is for.
    assert got["absent_is_not_zero"] is True, (
        "a space recorded as zero compared unequal to the same space left out, so the board "
        "would not recognise the engine's own spelling")
    assert got["missing_key"] is False and got["other_way"] is False, (
        "two different arrangements compared equal, asked one way round or the other: %s"
        % [got["missing_key"], got["other_way"]])


@needs_node
def test_a_press_lifts_an_acolyte_and_the_next_one_puts_it_down(tmpl, geo):
    """RUN, NOT READ: the sow's own gesture, in the spaces the acolytes actually stand in.

    TWO PRESSES AND NOT ONE, because a move has a source and a destination and nothing on this
    board asks two questions in one press. The hand between them is state the player can see and
    abandon -- which is also what makes a drag the same machine with the pointer held down,
    rather than a second one.

    THE SOURCE LEAVES AT ONCE. The acolyte is out of its space the moment it is lifted, so the
    panel shows it gone and the arrangement is short by one until it lands. A net read mid-press
    is therefore not an arrangement at all, which is why the narrowing waits for the hand.

    AND THE TWO CUES ARE THE SOW'S. `lift` is what picking acolytes up already sounds like and
    `place` is one landing; neither is new and neither is the select click.

    Falsify: put an acolyte down without lifting one; leave the source where it was; play one cue
    for both halves; let a second lift happen while one is in the air.
    """
    pre = _alloc_prelude(tmpl, geo)
    got = _node(pre, "(function(){"
        " var out = {};"
        " out.beforeAnything = {held: S.alloc, net: net(), moved: allocMoved(),"
        "                       abbey: allocShows(ABBEY), fields: allocShows('fields')};"
        " CUES = []; out.liftEmpty = allocLiftable('stone_mason');"
        " out.tookEmpty = allocTake('stone_mason'); out.afterEmpty = CUES.slice();"
        " CUES = []; out.took = allocTake(ABBEY); out.lifted = CUES.slice();"
        " out.holding = {held: S.alloc, net: net(), abbey: allocShows(ABBEY)};"
        " out.secondLift = allocTake('fields');"
        " CUES = []; out.put = allocPut('engraver'); out.placed = CUES.slice();"
        " out.after = {held: S.alloc, net: net(), moved: allocMoved(),"
        "              abbey: allocShows(ABBEY), engraver: allocShows('engraver')};"
        " out.panels = panels;"
        " return out; })()")

    assert got["beforeAnything"] == {"held": None, "net": {}, "moved": False,
                                     "abbey": 2, "fields": 1}, (
        "the turn does not open on the position the engine holds: %s" % got["beforeAnything"])
    assert got["liftEmpty"] is False and got["tookEmpty"] is False and got["afterEmpty"] == [], (
        "an acolyte was lifted out of an empty space, or the press made a sound: %s"
        % [got["liftEmpty"], got["tookEmpty"], got["afterEmpty"]])
    assert got["took"] is True and got["lifted"] == ["lift"], (
        "lifting from the Abbey returned %r and played %s" % (got["took"], got["lifted"]))
    assert got["holding"] == {"held": {"from": "abbey"}, "net": {"abbey": -1}, "abbey": 1}, (
        "the acolyte did not leave the Abbey when it was lifted: %s" % got["holding"])
    assert got["secondLift"] is False, (
        "a second acolyte was lifted while one was already in the air")
    assert got["put"] is True and got["placed"] == ["place"], (
        "putting it on the Engraver returned %r and played %s" % (got["put"], got["placed"]))
    assert got["after"] == {"held": None, "net": {"abbey": -1, "engraver": 1},
                            "moved": True, "abbey": 1, "engraver": 1}, (
        "the arrangement after one move is %s" % got["after"])
    # AND THE PANEL WAS BUILT AGAIN, because a space with one fewer acolyte has one fewer figure,
    # which is structure and not a class -- render() alone would have left the figures where they
    # were while the line and the confirm moved on.
    assert got["panels"] >= 2, (
        "the panel was rebuilt %d times across two presses, so the figures did not move"
        % got["panels"])


@needs_node
def test_only_an_arrangement_the_engine_offers_may_be_reached(tmpl, geo):
    """RUN, NOT READ: what a space will take, asked of the offers and of nothing else.

    NO RULE IS NAMED HERE AND NONE MAY BE. Capacity, the Chapter House's one second placement,
    the duty value -- the board knows none of them. What it knows is that every arrangement
    reachable within the duty value is one of the engine's offers, because the enumerator keeps
    every depth from one upward, and that nothing else is. So "may I put this here" is "would the
    result be an arrangement somebody is offering".

    THE DUTY VALUE FALLS OUT OF THAT WITHOUT BEING COUNTED. Two moves in, with a third acolyte in
    the air, every space but the one it came from goes grey -- not because the board counted to
    two, but because no offer spells a three-move arrangement.

    AND THE WAY BACK IS ALWAYS OPEN, in two shapes: the space it came from, and the arrangement
    the turn opened in. Neither is one of the offers. The first is the same arrangement the player
    was already in; the second is no turn at all, and it was reachable by undoing the first move
    long before this guard made it reachable by undoing the last.

    THE OFFERS ARE HAND-BUILT, so some single moves a real engine would offer are missing from
    them -- which is the point: the board obeys what it is given rather than what it could work
    out, and a withheld arrangement has to read as refused.

    Falsify: allow a put the offers do not reach; refuse the space it came from; refuse the empty
    arrangement; count moves against the duty value here.
    """
    pre = _alloc_prelude(tmpl, geo)
    got = _node(pre, "(function(){"
        " var out = {}, look = function(){"
        "   return {abbey: allocAllows(ABBEY), engraver: allocAllows('engraver'),"
        "           vestry: allocAllows('vestry'), stone: allocAllows('stone_mason'),"
        "           fields: allocAllows('fields')}; };"
        " out.nothingHeld = look();"
        " allocTake(ABBEY); out.holdingFirst = look();"
        " allocPut('engraver');"
        " out.oneIn = {made: !!liveTurnMade(), cost: allocCost()};"
        " allocTake(ABBEY); out.holdingSecond = look();"
        " allocPut('vestry');"
        " out.twoIn = {made: !!liveTurnMade(), cost: allocCost(), net: net()};"
        # THE ABBEY IS EMPTY BY NOW, which is a different refusal and worth seeing: both its
        # acolytes are out, so there is nobody to lift rather than nowhere to put one.
        " out.abbeyEmptied = {shows: allocShows(ABBEY), liftable: allocLiftable(ABBEY),"
        "                     took: allocTake(ABBEY)};"
        " allocTake('fields'); out.holdingThird = look();"
        " allocPut('fields');"
        # ---- AND THE WAY BACK, undone from the far end rather than the near one.
        " allocTake('vestry'); out.undoing = look(); allocPut(ABBEY);"
        " allocTake('engraver'); out.lastUndo = look(); allocPut(ABBEY);"
        " out.backToStart = {net: net(), moved: allocMoved(), cost: allocCost()};"
        " return out; })()")

    assert got["nothingHeld"] == {"abbey": False, "engraver": False, "vestry": False,
                                  "stone": False, "fields": False}, (
        "a space will take an acolyte with none in the air: %s" % got["nothingHeld"])
    assert got["holdingFirst"] == {"abbey": True, "engraver": True, "vestry": False,
                                   "stone": False, "fields": False}, (
        "with one lifted out of the Abbey the spaces answer %s; only the Engraver is offered, "
        "and the Abbey because it is where it came from" % got["holdingFirst"])
    assert got["oneIn"] == {"made": True, "cost": 1}, (
        "one move in, the board has not narrowed to a turn: %s" % got["oneIn"])
    assert got["holdingSecond"] == {"abbey": True, "engraver": False, "vestry": True,
                                    "stone": False, "fields": False}, (
        "with a second lifted the spaces answer %s" % got["holdingSecond"])
    assert got["twoIn"]["made"] is True and got["twoIn"]["cost"] == 2, (
        "two moves in, the board reads %s" % got["twoIn"])
    # THE DUTY VALUE, WITHOUT THE BOARD EVER COUNTING TO IT.
    assert got["abbeyEmptied"] == {"shows": 0, "liftable": False, "took": False}, (
        "the Abbey has given up both its acolytes and still offers one: %s"
        % got["abbeyEmptied"])
    # THE DUTY VALUE, WITHOUT THE BOARD EVER COUNTING TO IT, and this is the case that shows what
    # that really means. A third acolyte is in the air, out of a space that still had one. Two of
    # the five spaces will take it: the one it came from, and the Abbey -- because the Abbey
    # lands the whole arrangement on a DIFFERENT two-move turn the engine offers, one acolyte out
    # of the Abbey and one from the Fields to the Vestry. The three that would need a third move
    # are refused. A board counting its presses would have refused all five, and it would have
    # been wrong: what the arrangement costs is the length of the engine's own spelling of it,
    # which is not the number of times anybody pressed anything.
    assert got["holdingThird"] == {"abbey": True, "engraver": False, "vestry": False,
                                   "stone": False, "fields": True}, (
        "a third acolyte in the air may be put somewhere that needs a third move, so the board "
        "is offering a turn past the duty value: %s" % got["holdingThird"])
    assert got["undoing"]["abbey"] is True, (
        "undoing the second move is refused, so the player is stuck with it: %s" % got["undoing"])
    assert got["lastUndo"]["abbey"] is True, (
        "undoing the LAST move is refused -- no offer carries the arrangement the turn opened "
        "in, and that is the one a player gets back to: %s" % got["lastUndo"])
    assert got["backToStart"] == {"net": {}, "moved": False, "cost": 0}, (
        "putting everything back did not return the turn to where it opened: %s"
        % got["backToStart"])


@needs_node
def test_the_confirm_and_the_line_wait_for_the_hand_and_for_a_move(tmpl, geo):
    """RUN, NOT READ: the two states Allocation is still asking in, and what the line says in each.

    NOT STEP II'S COUNT. Taxation had to be filled exactly and said so by reaching (2/2);
    Allocation may use fewer moves than the duty value -- the engine takes between one and the
    duty value -- so there is no full state to reach and no count to complete. What it refuses is
    an arrangement that moves nobody, which is the turn as it opened, and an acolyte in the air.

    AND THE COUNT COMES BACK DOWN. A detour is not a cheaper turn, it is no turn, so a player who
    undoes everything is told so by the same number that counted up.

    THE HAND IS NAMED BEFORE THE COUNT, because while one is in the air the arrangement the count
    would be about does not exist yet.

    Falsify: light the confirm over a hand that is holding; light it over an arrangement that
    moves nobody; count presses rather than the arrangement's cost; take the count from the hand's
    net; speak the count while holding.
    """
    pre = _alloc_prelude(tmpl, geo)
    got = _node(pre, "(function(){"
        " var out = {};"
        " out.unread = allocLine();"
        " reading(2, 0);"
        " out.opened = {asking: allocStillAsking(), press: confirmable(), line: allocLine()};"
        " allocTake(ABBEY);"
        " out.holding = {asking: allocStillAsking(), press: confirmable(), line: allocLine()};"
        " allocPut('engraver');"
        " out.oneIn = {asking: allocStillAsking(), press: confirmable(), line: allocLine()};"
        " allocTake(ABBEY); allocPut('vestry');"
        " out.twoIn = {asking: allocStillAsking(), line: allocLine()};"
        " allocTake('vestry'); allocPut(ABBEY);"
        " allocTake('engraver'); allocPut(ABBEY);"
        " out.undone = {asking: allocStillAsking(), press: confirmable(), line: allocLine(), net: net()};"
        " return out; })()")

    name = "Allocation"
    assert got["unread"] == name + " — " + geo.as_dict()["lines"]["dutyValueReading"], (
        "before the reading arrives the line says %r, so the press looks as though it missed"
        % got["unread"])
    assert got["opened"] == {"asking": True, "press": False,
                             "line": name + " (DV 2) — move an Acolyte (0/2)"}, (
        "a turn that has moved nobody reads %s" % got["opened"])
    assert got["holding"] == {"asking": True, "press": False,
                              "line": name + " (DV 2) — put the Acolyte down"}, (
        "with an acolyte in the air the board reads %s" % got["holding"])
    assert got["oneIn"] == {"asking": False, "press": True,
                            "line": name + " (DV 2) — move an Acolyte (1/2)"}, (
        "one move in the board reads %s" % got["oneIn"])
    assert got["twoIn"] == {"asking": False,
                            "line": name + " (DV 2) — move an Acolyte (2/2)"}, (
        "two moves in the board reads %s" % got["twoIn"])
    # ---- AND A GROUP WITH ONE OFFER IN IT, which is the case that tells the count apart from
    # the narrowing. With only one allocation turn legal, the board has narrowed to it before
    # anybody has moved anything -- so a count read straight off the turn on offer would say
    # (1/2) over a board in the arrangement it opened in, and the press would be lit over a turn
    # nobody had chosen. The count has to ask the ARRANGEMENT first and the turn second.
    lone = _node(_alloc_prelude(tmpl, geo, offers=[
        _alloc_offer([("abbey", "engraver")])]), "(function(){"
        " reading(2, 0);"
        " var out = {opened: {made: !!liveTurnMade(), cost: allocCost(),"
        "                     press: confirmable(), line: allocLine()}};"
        " allocTake(ABBEY); allocPut('engraver');"
        " out.moved = {cost: allocCost(), press: confirmable(), line: allocLine()};"
        " return out; })()")
    assert lone["opened"] == {"made": True, "cost": 0, "press": False,
                             "line": name + " (DV 2) — move an Acolyte (0/2)"}, (
        "with one turn on offer the board reads %s before anything has moved; it has narrowed to "
        "that turn, which is not the same as the player having arranged it" % lone["opened"])
    assert lone["moved"] == {"cost": 1, "press": True,
                            "line": name + " (DV 2) — move an Acolyte (1/2)"}, (
        "the one turn on offer, once arranged, reads %s" % lone["moved"])

    # ---- AND THE TURN THAT MOVES NOBODY, WHICH THE ENGINE OFFERS AND THE BOARD DOES NOT.
    #
    # A two-move allocation out and back has an empty arrangement, and the engine admits it -- 29
    # of the 1,709 allocation offers in the scenario corpus are one. "Take Allocation and move
    # nobody" is not a thing a player may do, so this press is never there. The group is narrowed
    # to that single offer here so the refusal can be seen on its own: with more offers beside it
    # the confirm would be dark for the ordinary reason, that the board has not narrowed to one
    # turn, and this clause would be doing nothing visible.
    nobody = _node(_alloc_prelude(tmpl, geo, offers=[
        _alloc_offer([("abbey", "fields"), ("fields", "abbey")])]), "(function(){"
        " reading(2, 0);"
        " var out = {opened: {made: !!liveTurnMade(), cost: allocCost(),"
        "                     press: confirmable(), asking: allocStillAsking()}};"
        # AND IT IS NOT REACHABLE BY ARRANGING EITHER: lift one, put it back, and the board is in
        # exactly the arrangement that offer spells -- and still will not send it.
        " allocTake(ABBEY); allocPut(ABBEY);"
        " out.andBack = {net: S.allocNet, made: !!liveTurnMade(), cost: allocCost(),"
        "                press: confirmable()};"
        " return out; })()")
    assert nobody["opened"] == {"made": True, "cost": 0, "press": False, "asking": True}, (
        "the board has narrowed to the turn that moves nobody and offers the press: %s"
        % nobody["opened"])
    assert nobody["andBack"] == {"net": {}, "made": True, "cost": 0, "press": False}, (
        "lifting an acolyte and putting it back reached the arrangement that offer spells and "
        "the press came with it: %s" % nobody["andBack"])

    assert got["undone"] == {"asking": True, "press": False, "net": {},
                             "line": name + " (DV 2) — move an Acolyte (0/2)"}, (
        "a turn undone back to where it opened reads %s -- a detour is not a cheaper turn, it is "
        "no turn" % got["undone"])


@needs_node
def test_a_raised_duty_value_is_printed_as_arithmetic_and_counted_against(tmpl, geo):
    """RUN, NOT READ: the line over a turn whose duty value something raised.

    FOUR RESOLUTIONS RAISE THEIR OWN DUTY VALUE and the raised one is what the branch enforces,
    so it is what the count beneath the line has to be read against. 411 allocation offers in the
    scenario corpus take more moves than their unraised value -- every one of them from an
    Infirmary the seat owns or hires -- and this line used to read the unraised one, which spells
    "(2/1)": a board telling a player they have spent two of their one move.

    BOTH NUMBERS AND NOT THE TOTAL. "DV 3" over a tile with a 2 printed on it reads as a board
    that cannot add up. "DV 1 + 1 (Infirmary)" is arithmetic the player can check against the
    tile in front of them and against their own panel, which is why the source is named too.

    Falsify: count against the unraised value; print the total alone; drop the source; print the
    bare id; put the silver before the raise.
    """
    raised = _node(_alloc_prelude(tmpl, geo), "(function(){"
        " var out = {};"
        " reading(1, 0, 1, 'infirmary');"
        " out.opened = allocLine();"
        " allocTake(ABBEY); allocPut('engraver');"
        " out.oneIn = allocLine();"
        " allocTake(ABBEY); allocPut('vestry');"
        " out.twoIn = {line: allocLine(), press: confirmable()};"
        # AND THE SAME READING WITH A MINORITY'S SILVER TO PAY, which is a different sentence
        # again: the silver is for the tile and has nothing to do with what raised the value, so
        # it stays at the end rather than cutting in between.
        " reading(1, 1, 1, 'infirmary');"
        " out.paying = allocLine();"
        # AND THE ONE THAT IS NOT A BUILDING. The Alms House raises its duty value as a Special
        # Activity, so it is named from the other of the two tables the page carries -- and Give
        # Alms is the turn the raise matters most to, because what it raises is how much a player
        # may give away.
        " reading(2, 0, 1, 'alms_house');"
        " out.activity = allocLine();"
        # AND THE OTHER OF THE TWO, so neither is named by luck of being the one spelled out.
        " reading(2, 0, 2, 'road_engineer');"
        " out.engineer = allocLine();"
        # AND A SOURCE THIS BOARD HAS NO WORDING FOR, which a served game can raise one from.
        " reading(1, 0, 1, 'an_activity_added_after_this_page_was_built');"
        " out.unnamed = allocLine();"
        " return out; })()")

    name = "Allocation"
    assert raised["opened"] == name + " (DV 1 + 1 (Infirmary)) — move an Acolyte (0/2)", (
        "the raised line reads %r" % raised["opened"])
    assert raised["oneIn"] == name + " (DV 1 + 1 (Infirmary)) — move an Acolyte (1/2)"
    # THE MOVE THE RAISE PAID FOR, which is the whole point of publishing it: without the raise
    # this is the press that reads "(2/1)".
    assert raised["twoIn"] == {
        "line": name + " (DV 1 + 1 (Infirmary)) — move an Acolyte (2/2)", "press": True}, (
        "the move the Infirmary paid for reads %s" % raised["twoIn"])
    # THE LAST TWO READINGS ARRIVE OVER THE ARRANGEMENT ALREADY MADE, so the count stays at
    # (2/2): a reading replaces what the board was told about the duty value and never where the
    # acolytes are standing.
    assert raised["paying"] == name + " (DV 1 + 1 (Infirmary), 1 silver) — move an Acolyte (2/2)", (
        "with a minority's silver to pay the line reads %r" % raised["paying"])
    # AND THE DENOMINATOR FOLLOWS THE READING AND NOT THE PRESSES: this one reads 2 + 1, so the
    # same two moves now stand against three.
    assert raised["activity"] == name + " (DV 2 + 1 (Alms House)) — move an Acolyte (2/3)", (
        "a raise from a Special Activity reads %r, so the page looked in one table and not two"
        % raised["activity"])
    assert raised["engineer"] == name + " (DV 2 + 2 (Road Engineer)) — move an Acolyte (2/4)", (
        "the Road Engineer's raise reads %r -- and it raises by two, so a page that assumed every "
        "bonus is +1 fails here as well" % raised["engineer"])
    assert raised["unnamed"] == name + " (DV 1 + 1) — move an Acolyte (2/2)", (
        "a raise this board cannot name reads %r; the number is still true" % raised["unnamed"])
    # AND THE NAME IS THE GAME'S OWN. The id the engine publishes never reaches the line.
    assert "infirmary" not in raised["opened"], (
        "the line prints the engine's id rather than what the building is called: %r"
        % raised["opened"])


# ---- GIVE ALMS' PAYMENT -----------------------------------------------------------------------
#
# A REAL GROUP AND NOT A TIDY ONE. These six are the payments the engine offers in
# scenarios/give_alms_hire_mill_market_wheat3_001.json: a seat holding one silver and three wheat
# against a ceiling of three. Every mix it can afford up to that ceiling is on offer and nothing
# else is -- which held in all 176 Give Alms groups in the corpus -- so the awkward parts are
# here rather than invented: silver runs out after one, wheat after three, and the ceiling binds
# before either of them does.
_ALMS_ORIGIN = 1
_ALMS_ROUTE = (2,)
_ALMS_PAYMENTS = ((0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2))


def _alms_offer(silver, wheat):
    return {"type": "FullTurnAction",
            "decision_id": "turn:alms:s%d:w%d" % (silver, wheat),
            "fields": {"origin": _ALMS_ORIGIN, "route": list(_ALMS_ROUTE), "selected_duty": 4,
                       "resolution": "give_alms_paid", "alms_payment_silver": silver,
                       "alms_payment_wheat": wheat, "ordination_steps": [],
                       "allocation_moves": [], "tithe_resource": None}}


def _alms_prelude(tmpl, geo, offers=None):
    g = geo.as_dict()
    return "\n".join([
        "var GEO = %s;" % json.dumps({"duties": g["duties"], "players": g["players"],
                                      "livePhase": g["livePhase"], "sowPhase": g["sowPhase"],
                                      "lines": g["lines"]}),
        "var TITHE = %s;" % json.dumps(_tithe_token()),
        'var TITHE_SLOT = "tithe";',
        "var POS = %s;" % json.dumps({"give_alms": 4}),
        "function sowPos(slug){ return POS[slug] === undefined ? -1 : POS[slug]; }",
        'var DUTIES = {give_alms: {actionA: {name: "Alms",'
        ' engineAction: "give_alms_paid", engineStep: null}}};',
        "function dutyOf(slug){ return DUTIES[slug]; }",
        "function canTitheAt(){ return true; }",
        "var SERVED = true, drawn = 0, panels = 0;",
        "function render(){ drawn++; } function drawPlayerBoard(){ panels++; }",
        "var CUES = [];",
        "function sfx(c){ CUES.push(c); } function sfxWake(){}",
        _function(tmpl, "resourceCue"),
        # ALLOCATION IS QUIET HERE, pinned at the one answer this prelude implies: its own
        # question is never Give Alms', and liveStillOffered asks both.
        "var ALLOC = null, ALLOC_ASKING = null;",
        "function allocQuestion(){ return null; }",
        "function allocStillAsking(){ return false; }",
        _function(tmpl, "allocTrim"),
        _function(tmpl, "allocSame"),
        _function(tmpl, "allocMoved"),
        _function(tmpl, "allocAny"),
        'var S = {duty: "give_alms", slot: "actionA", tithe: null, tax1: null, tax2: [],'
        " alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0},"
        " phase: GEO.livePhase, hand: [], resolved: false};",
        "var LIVE_END = null, SETUP_SOW = null;",
        "function sowRefusable(){ return false; }",
        "function setupSowMade(){ return null; }",
        "function committable(){ return false; }",
        "function taxStillAsking(){ return false; }",
        'var WALK = {at: null, leaf: "%s"};' % "/".join(
            [str(_ALMS_ORIGIN)] + [str(r) for r in _ALMS_ROUTE]),
        "var LEGAL = {action: %s};" % json.dumps([
            _offered(one) for one in
            ([_alms_offer(s, w) for s, w in _ALMS_PAYMENTS] if offers is None else offers)]),
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "liveTurnOffers"),
        _function(tmpl, "sowKey"),
        _walk_quiet(tmpl),
        _function(tmpl, "chosenResolution"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        _function(tmpl, "liveTurnMade"),
        _alms_quiet(tmpl),
        _function(tmpl, "almsPress"),
        _dv_tables(),
        _function(tmpl, "dvSourceName"),
        _function(tmpl, "dvText"),
        _function(tmpl, "putResourcesDown"),
        _function(tmpl, "confirmable"),
        "var LIVE_TURN = liveTurnOffers();",
        _walk_tree_from_the_offers(),
        "function reading(value, silver, raised, source){"
        " ALMS = {at: almsQuestion().at, value: value,"
        " effective: value + (raised || 0),"
        " bonus: raised ? {amount: raised, source: source || null} : null,"
        " silver: silver}; }",
        "function paid(){ return S.alms; }",
    ])


@needs_node
def test_a_payment_is_pressed_one_stock_at_a_time_and_compared_whole(tmpl, geo):
    """RUN, NOT READ: a whole Give Alms payment answered a press at a time.

    THE PAIR IS THE ANSWER AND IT IS MATCHED WHOLE. The engine offers one turn per mix it would
    accept, so the board narrows to one rather than adding two numbers up -- and a part-payment
    is itself a complete legal payment, which is what makes the confirm light on the first press
    rather than at the ceiling.

    AND EVERY PAYMENT IS REACHABLE ONE PRESS AT A TIME. Measured over the corpus: none of the 315
    payments in the 176 groups needs a step through a mix the engine does not offer, because the
    offers are every affordable mix up to the ceiling. So pressing towards one never passes
    through a refusal.

    Falsify: light the confirm before anything is paid; keep it lit while no offer matches; let a
    press past what the group will take; count the presses rather than the pair.
    """
    pre = _alms_prelude(tmpl, geo)
    got = _node(pre, "(function(){"
        " var out = {};"
        " reading(3, 0);"
        " out.open = {asking: almsStillAsking(), press: confirmable(), line: almsLine(),"
        "             ceiling: almsCeiling()};"
        " out.pressedWheat = almsPress('wheat');"
        " out.oneIn = {asking: almsStillAsking(), press: confirmable(), line: almsLine(),"
        "              paid: paid()};"
        " almsPress('wheat');"
        " out.twoIn = {press: confirmable(), line: almsLine()};"
        " almsPress('silver');"
        " out.full = {press: confirmable(), line: almsLine(), paid: paid()};"
        # AND NOTHING MORE GOES IN. The ceiling is reached, so no offer wants another of either.
        " out.refusedWheat = almsPress('wheat');"
        " out.refusedSilver = almsPress('silver');"
        " out.after = {line: almsLine(), paid: paid()};"
        " out.cues = CUES;"
        " return out; })()")

    name = "Alms"
    assert got["open"] == {"asking": True, "press": False, "ceiling": 3,
                           "line": name + " (DV 3) \u2014 spend up to 3 (0/3)"}, (
        "an unpaid payment reads %s" % got["open"])
    assert got["pressedWheat"] is True
    assert got["oneIn"] == {"asking": False, "press": True, "paid": {"silver": 0, "wheat": 1},
                            "line": name + " (DV 3) \u2014 1 wheat (1/3)"}, (
        "one wheat in, the board reads %s -- a part-payment is a legal payment, so the confirm "
        "belongs here" % got["oneIn"])
    assert got["twoIn"] == {"press": True, "line": name + " (DV 3) \u2014 2 wheat (2/3)"}
    assert got["full"] == {"press": True, "paid": {"silver": 1, "wheat": 2},
                           "line": name + " (DV 3) \u2014 2 wheat, 1 silver (3/3)"}, (
        "the whole payment reads %s" % got["full"])
    # AND THE CEILING IS A WALL. Both presses are refused and nothing is taken.
    assert (got["refusedWheat"], got["refusedSilver"]) == (False, False)
    assert got["after"]["paid"] == {"silver": 1, "wheat": 2}, (
        "a refused press changed the payment: %s" % got["after"])
    assert got["after"]["line"] == got["full"]["line"]
    # AND EACH PRESS PLAYED ITS OWN STOCK, which is what taxation's two steps already do.
    assert got["cues"] == ["wheat", "wheat", "silver"], (
        "the presses played %s" % got["cues"])


@needs_node
def test_a_stock_is_boxed_only_while_something_on_offer_wants_more(tmpl, geo):
    """RUN, NOT READ: which stocks the panel offers, and when they go.

    THE BOX IS DRAWN OFF THE OFFERS AND NEVER OFF THE PANEL, which is the whole reason this
    board can show one at all. What a payment may draw on is settled after the sow and after any
    hire -- a Mill hired this turn produces the wheat it then pays with -- while the figures on
    the player board are the position before that. Measured: the two differ in 60 of the 176
    groups, and in 5 the panel shows FEWER than the payment will take, one reading nought wheat
    against a payment of two.

    SO ONE TEST DOES THE WORK OF THREE. A stock no offer spends is never boxed, so a seat holding
    none needs no rule of its own; and at the ceiling nothing wants more of anything, so every box
    goes at once without that being written down either.

    Falsify: box a stock the group never takes; keep silver boxed past the one it will accept;
    keep anything boxed once the ceiling is reached; box Piety or Stone.
    """
    pre = _alms_prelude(tmpl, geo)
    got = _node(pre, "(function(){"
        " var look = function(){ return {wheat: almsWantsMore('wheat'),"
        "                                silver: almsWantsMore('silver'),"
        "                                stone: almsWantsMore('stone'),"
        "                                piety: almsWantsMore('piety')}; };"
        " var out = {open: look()};"
        " almsPress('silver');"
        " out.silverSpent = look();"
        " almsPress('wheat'); almsPress('wheat');"
        " out.atCeiling = look();"
        " return out; })()")

    assert got["open"] == {"wheat": True, "silver": True, "stone": False, "piety": False}, (
        "the panel opens with %s boxed" % got["open"])
    # THE GROUP TAKES AT MOST ONE SILVER, so the second is not on offer though the ceiling is not
    # reached -- and the box goes without anything being said about holdings.
    assert got["silverSpent"] == {"wheat": True, "silver": False,
                                  "stone": False, "piety": False}, (
        "after the one silver this group takes, the panel reads %s" % got["silverSpent"])
    assert got["atCeiling"] == {"wheat": False, "silver": False,
                                "stone": False, "piety": False}, (
        "at the ceiling the panel still offers %s" % got["atCeiling"])


@needs_node
def test_the_count_is_what_the_offers_will_take_and_not_the_duty_value(tmpl, geo):
    """RUN, NOT READ: the number the payment is counted against.

    THE CEILING IS THE DUTY VALUE OR WHAT THE SEAT CAN AFFORD, WHICHEVER IS SMALLER. Measured
    across the corpus they agree in 154 of the 176 positions and the ceiling is lower in 22,
    where the turn's own hire spends the silver before Give Alms resolves. "Spend up to 4" over a
    tile that will take three is the board promising what the engine refuses.

    Falsify: count against the duty value; count against the raised one; drop the raise from the
    name beside it.
    """
    pre = _alms_prelude(tmpl, geo)
    got = _node(pre, "(function(){"
        " var out = {};"
        " reading(4, 0);"
        " out.belowTheValue = {line: almsLine(), ceiling: almsCeiling()};"
        " reading(2, 0, 1, 'alms_house');"
        " out.raised = almsLine();"
        " reading(3, 1);"
        " out.paying = almsLine();"
        " return out; })()")

    name = "Alms"
    assert got["belowTheValue"] == {
        "ceiling": 3, "line": name + " (DV 4) \u2014 spend up to 3 (0/3)"}, (
        "a seat that cannot afford the whole duty value reads %s" % got["belowTheValue"])
    # AND THE RAISE IS NAMED WHERE THERE IS ONE, through the same composer the other two lines
    # use -- the Alms House is the source that raises THIS duty, and it is a Special Activity.
    assert got["raised"] == name + " (DV 2 + 1 (Alms House)) \u2014 spend up to 3 (0/3)", (
        "the raised line reads %r" % got["raised"])
    assert got["paying"] == name + " (DV 3, 1 silver) \u2014 spend up to 3 (0/3)", (
        "a minority's fee reads %r" % got["paying"])


@needs_node
def test_choosing_another_action_puts_the_payment_down(tmpl, geo):
    """RUN, NOT READ: a payment belongs to the duty action that asked for it.

    Falsify: carry the payment across to another action, which would send a turn spending stocks
    nobody chose to spend on a question nobody asked.
    """
    pre = _alms_prelude(tmpl, geo)
    got = _node(pre, "(function(){"
        " reading(3, 0);"
        " almsPress('wheat'); almsPress('silver');"
        " var before = {silver: S.alms.silver, wheat: S.alms.wheat};"
        " putResourcesDown();"
        " return {before: before, after: {silver: S.alms.silver, wheat: S.alms.wheat}}; })()")

    assert got["before"] == {"silver": 1, "wheat": 1}
    assert got["after"] == {"silver": 0, "wheat": 0}, (
        "the payment survived the action being put down: %s" % got["after"])


def test_the_panel_arranges_only_on_the_seat_that_is_playing(tmpl, gen):
    """Whose acolytes these are, asked once and answered from the state.

    LOOKING AT AN OPPONENT'S BOARD IS A NORMAL THING TO DO HERE -- the panel says so in its own
    subtitle, "looking, X is playing" -- so two things must not happen on one. It must take no
    press, because those are not your acolytes to move; and it must not DRAW the arrangement,
    because an arrangement read against somebody else's counts is a picture of a position nobody
    is in.

    ONE FLAG ANSWERS BOTH, which is why it is worth a guard: the figures, the greying and the
    handler all hang off it, so a panel that drew the arrangement and refused the press, or took
    the press and drew the engine's position, is one word away either time.

    AND THE SPACES ARE NEVER NAMED IN THE PAGE. The six activities come from the recording and
    the board draws what it is given -- the same promise the tithe resources keep. A page with
    `"engraver"` in it would be a second list to keep in step with the game's.

    Falsify: arrange on the viewed seat rather than the acting one; drop either half of the flag;
    write an activity id into the page; read the arrangement from the seat being looked at.
    """
    body = _code(_function(tmpl, "drawPlayerBoard"))
    assert "seat.acting && allocQuestion()" in body, (
        "the panel does not ask whether this is the seat that is playing AND whether its "
        "Allocation is the question:\n%s" % body)
    for reader in ("allocShows(", "allocSpaceState(", "allocClick"):
        assert reader in body, (
            "the panel does not use %s, so the arrangement is drawn or pressed some other "
            "way:\n%s" % (reader, body))
    # THE ARRANGEMENT IS READ OFF THE ACTING SEAT and never off the one being looked at.
    start = _code(_function(tmpl, "allocSeat"))
    assert ".acting" in start and "viewedSeat" not in start, (
        "the position an arrangement is measured against is not the acting seat's:\n%s" % start)
    # AND THE SPACES THEMSELVES ARE THE GAME'S, not the page's.
    ids = list(gen.seat_tables()["special_activity_ids"])
    assert len(ids) >= 5, "the game names only %s special activities" % len(ids)
    code = _code(tmpl)
    for one in ids:
        assert '"%s"' % one not in code, (
            "the page writes the activity name %r out instead of reading it from the "
            "recording" % one)


@needs_node
def test_choosing_another_action_puts_the_acolytes_back(tmpl, geo):
    """An arrangement belongs to the duty action that asked for it, exactly as a resource does.

    AND THE HAND GOES DOWN WITH IT. An acolyte left in the air would be held over a question
    nobody is asking -- and worse, `allocNet` would still be short by one, so the board would be
    drawing a position with an acolyte missing from it.

    TWO PLACES TAKE IT AWAY AND THEY ARE NOT THE SAME EVENT. putResourcesDown is the press that
    chooses another action; reconcileAllocation is everything else that can end the question --
    a change of seat, the tile ceasing to be yours, the position moving on. One is a choice, the
    other is the board noticing.

    Falsify: leave the arrangement standing when another action is chosen; put the net down and
    leave the hand up; reconcile on the seat rather than on the question.
    """
    down = _code(_function(tmpl, "putResourcesDown"))
    for field in ("S.alloc = null", "S.allocNet = {}"):
        assert field in down, (
            "choosing another action leaves %s where it was:\n%s" % (field, down))
    rec = _code(_function(tmpl, "reconcileAllocation"))
    assert "allocQuestion()" in rec, (
        "the arrangement is reconciled against something other than the question:\n%s" % rec)
    for field in ("S.alloc = null", "S.allocNet = {}"):
        assert field in rec, ("reconcileAllocation leaves %s standing:\n%s" % (field, rec))
    assert "reconcileAllocation()" in _code(_function(tmpl, "reconcile")), (
        "nothing calls reconcileAllocation, so an arrangement outlives its question")

    # AND IT REALLY DOES PUT THEM BACK, run rather than read.
    pre = _alloc_prelude(tmpl, geo)
    got = _node(pre, "(function(){"
        " allocTake(ABBEY);"
        " var held = {held: S.alloc, net: net()};"
        " putResourcesDown();"
        " return {held: held, after: {held: S.alloc, net: net(), moved: allocMoved(),"
        "                             abbey: allocShows(ABBEY)}}; })()")
    assert got["held"] == {"held": {"from": "abbey"}, "net": {"abbey": -1}}, (
        "the harness did not reach a held acolyte: %s" % got["held"])
    assert got["after"] == {"held": None, "net": {}, "moved": False, "abbey": 2}, (
        "choosing another action left the acolytes arranged: %s" % got["after"])


def test_a_building_card_is_painted_after_the_frames_are_cleared(tmpl):
    """A card has to outlive a repaint, and the order inside render() is the whole of whether it does.

    render() CLEARS EACH ACTION FRAME AND REDRAWS ITS PICTURE -- `art.innerHTML = ""` -- and the
    building's words are a child of that frame. So painting the panel BEFORE that loop paints it
    and then throws it away in the same pass: an open card survived only until the next press
    anywhere on the board, because every press repaints. Nothing failed and nothing was said.

    MEASURED RATHER THAN REASONED: pick a building, call render(), and the panel was gone -- no
    `.binfo` anywhere on the board, with the selection still set. That is the state this pins.

    THE ORDER IS THE CLAIM, so the order is what is asserted. Both calls are in one function and
    a guard that only checked they were both present would have passed throughout the bug.

    Falsify: move the panel's paint back above the loop; clear a frame after the panel is in it.
    """
    paint = _code(_function(tmpl, "render"))
    clears = paint.find('art.innerHTML = ""')
    panel = paint.find("paintBuildingPanel()")
    assert clears >= 0, "render() no longer clears the action frames, so this guard is stale"
    assert panel >= 0, "render() does not paint the building's words at all"
    assert clears < panel, (
        "render() paints the building's words at %d and clears the frames at %d, so the card is "
        "built and then thrown away in the same pass" % (panel, clears))
    # AND ONLY ONCE. Two paints with the clear between them would pass the test above and still
    # leave the first one wasted.
    assert paint.count("paintBuildingPanel()") == 1, (
        "render() paints the building's words %d times" % paint.count("paintBuildingPanel()"))


@needs_node
def test_a_one_action_duty_lends_its_second_frame_to_a_building(tmpl):
    """Taxation and Allocation have one action each, and a building in the right column answers
    into the frame that is not there.

    A SITE'S WORDS GO IN THE FRAME ON ITS OWN SIDE, which is drawBuildings' rule and a good one:
    a press never crosses the wheel to answer itself. The right column answers into `actionB`,
    and on a one-action duty that frame is hidden outright -- `display: none`. So the card was
    built, placed and INVISIBLE: measured on the board as computed display none and a box 0 wide,
    with the panel present in the tree the whole time. Reported from the board.

    LENT RATHER THAN MOVED. Putting the words in the left frame would be the press crossing the
    wheel, and it would cover the one action the duty does have. The frame comes back for exactly
    as long as it holds the card -- the × and any other press take it away again, because what is
    shown is a function of what is being read rather than a thing anybody toggles.

    AND IT LENDS NO PLACEHOLDER WITH IT. That frame's own answer when it has no action is "no
    second action", and a card standing on top of that sentence would read as though the building
    were the missing action.

    AND A LENT FRAME IS NOT AN ACTION. It was hidden and so unreachable; now a press on the
    margin around the card can arrive at select(), which must not name a slot the duty does not
    have -- that would leave S.slot set over a turn chosenResolution() cannot read.

    Falsify: hide the frame while it holds a card; lend it when it has an action of its own or
    when the card belongs on the other side; draw the placeholder under the card; let select()
    take a slot the duty has not got.
    """
    # WHICH FRAME HAS NO ACTION BEHIND IT IS READ FROM THE COUNT, and that is the half this was
    # first written the wrong way round. A one-action duty still carries an actionB OBJECT --
    # measured on the board, taxation's is an object with no art and no name -- so `!info[slot]`
    # is FALSE for a frame with nothing behind it and the lending never fired. The fixture below
    # agreed with the mistake, because it had been written from the same wrong idea of the
    # record's shape, so the guard passed while the board did not. It is faithful now.
    spare = _code(_function(tmpl, "slotSpare"))
    assert "info.actions === 1" in spare, (
        "a spare frame is not found by the action count:\n%s" % spare)
    assert "info[slot]" not in spare, (
        "a spare frame is found by asking whether the record is there, and a one-action duty "
        "carries an actionB record anyway:\n%s" % spare)
    art = _code(_function(tmpl, "render"))
    assert 'var spare = slotSpare(slot), lent = spare && buildingPanelSlot() === slot;' in art, (
        "a frame does not work out whether it is being lent to a building:\n%s" % art)
    assert 'art.style.display = (spare && !lent) ? "none" : "";' in art, (
        "the second frame is hidden without asking whether it is holding a card:\n%s" % art)
    assert "} else if (!lent){" in art, (
        "the placeholder is drawn under a lent card, so the building reads as the missing action")
    # THE SIDE IS ASKED IN ONE PLACE, which is what stops the frame that is shown and the frame
    # the words go into disagreeing.
    panel = _code(_function(tmpl, "paintBuildingPanel"))
    assert "buildingPanelSlot()" in panel and "dataset.side" not in panel, (
        "the panel works out its own side instead of asking, so two answers can drift:\n%s"
        % panel)

    # ---- RUN: which frame the words belong in, and select()'s refusal.
    out = _node("\n".join([
        'var SIDES = {chapel: "actionA", cloisters: "actionB"};',
        'var board = {querySelector: function(q){',
        '  var id = /data-building="([^"]+)"/.exec(q)[1];',
        '  return SIDES[id] ? {dataset: {side: SIDES[id]}} : null; }};',
        "var BUILDING_SEL = null;",
        _function(tmpl, "buildingPanelSlot"),
        # ---- and select(), with everything it reads held still
        # THE RECORD AS THE BUILD REALLY MAKES IT: a one-action duty carries an actionB object
        # all the same, which is exactly what defeated the first version of this.
        'var DUTIES = {taxation: {actionA: {name: "Taxation"}, actionB: {}, actions: 1},'
        ' clerical: {actionA: {name: "Devotion"}, actionB: {name: "Silversmith"}, actions: 2}};',
        "function dutyOf(slug){ return DUTIES[slug]; }",
        _function(tmpl, "slotSpare"),
        "function takeable(){ return true; }",
        "function sfx(){} function sfxWake(){} function render(){}",
        "function putResourcesDown(){} function dutyActionChosen(){}",
        'var S = {duty: "taxation", slot: null};',
        _function(tmpl, "select"),
        "function tryslot(duty, slot){ S.duty = duty; S.slot = null; BUILDING_SEL = 'cloisters';"
        "  select(slot); return {slot: S.slot, sel: BUILDING_SEL}; }",
    ]), "({"
        " none: buildingPanelSlot(),"
        " left: (BUILDING_SEL = 'chapel', buildingPanelSlot()),"
        " right: (BUILDING_SEL = 'cloisters', buildingPanelSlot()),"
        " gone: (BUILDING_SEL = 'nosuch', buildingPanelSlot()),"
        " lentPress: tryslot('taxation', 'actionB'),"
        " ownPress: tryslot('taxation', 'actionA'),"
        " twoPress: tryslot('clerical', 'actionB')})")

    assert out["none"] is None, "a frame is lent while nothing is being read: %r" % out["none"]
    assert out["left"] == "actionA" and out["right"] == "actionB", (
        "a building's words do not go in the frame on its own side: %s"
        % [out["left"], out["right"]])
    assert out["gone"] is None, (
        "a selection with no site on the board still names a frame: %r" % out["gone"])
    # THE LENT FRAME REFUSES THE PRESS, and leaves the card being read rather than closing it:
    # a press that names nothing should change nothing at all.
    assert out["lentPress"] == {"slot": None, "sel": "cloisters"}, (
        "pressing a lent frame named a slot the duty has not got, or took the card away: %s"
        % out["lentPress"])
    assert out["ownPress"] == {"slot": "actionA", "sel": None}, (
        "the one action the duty does have cannot be chosen: %s" % out["ownPress"])
    assert out["twoPress"] == {"slot": "actionB", "sel": None}, (
        "a duty with two actions can no longer choose its second: %s" % out["twoPress"])


# ---- THE RECORDED TREES, DRIVEN AGAINST THE PAGE'S OWN FILTER -------------------------------
#
# WHAT FINDING 8 WAS ABOUT. Every other harness in this file builds its tree from offers it
# invented, which is honest about what those tests measure and useless for the one thing finding
# 1 got wrong: whether the page can stand on an id a RECORDER produced. "1" and "1/2" are ids a
# person typed; "0/3/1|0" and "r2:0/1" are not, and those are the shapes that broke it.

SOW_RECORDINGS = sorted((ROOT / "ui" / "board_v2" / "sow" / "recordings").glob("*.json"))


def _filter_only_the_walk(tmpl: str, recording: dict) -> str:
    """The page's filter with every answer but the walk left unanswered.

    ONE CLAUSE AT A TIME. `liveStillOffered` compares the tile, the resolution, taxation's two,
    an arrangement and a payment as well -- all of which stay quiet while nothing is pressed, so
    what this measures is the walk clause and nothing else.

    THE OFFERS ARE THE TREE'S OWN IDS, because a recording carries ids and not fields. The walk
    clause reads `t.id` alone, so an offer here is an id and the defaults every other clause
    ignores.
    """
    every = sorted({one for node in recording["nodes"].values() for one in node.get("ids", ())})
    return "\n".join([
        "var SOW = %s;" % json.dumps({"nodes": recording["nodes"]}),
        "var WALK = {at: null, leaf: null};",
        "var S = {alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, duty: null,"
        " slot: null, tithe: null, tax1: null, tax2: []};",
        "var TITHE_SLOT = \"tithe\";",
        "function dutyOf(){ return {}; }",
        "function sowPos(){ return -1; }",
        "function allocMoved(){ return false; }",
        "function allocSame(){ return true; }",
        "function almsPaid(){ return false; }",
        "function almsSame(){ return true; }",
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "forgetIdsUnder"),
        _function(tmpl, "idsEndingAt"),
        _function(tmpl, "idsUnder"),
        "var IDS_UNDER = {};",
        _function(tmpl, "chosenResolution"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        "var LIVE_TURN = %s;" % json.dumps([
            {"id": one, "origin": 0, "route": [], "duty": -1, "resolution": None,
             "steps": [], "tithe": None, "tax1": None, "tax2": [],
             "allocNet": {}, "allocCost": 0, "alms": {"silver": 0, "wheat": 0},
             # THE WALK IS THE ONLY ROW THIS ASKS ABOUT, so the rest of the sheet is empty: with
             # nothing pressed every other row reads "not answered yet" and narrows nothing.
             "answers": {}}
            for one in every
        ]),
    ])


@needs_node
@pytest.mark.parametrize("path", SOW_RECORDINGS, ids=lambda p: p.stem)
def test_a_recorded_tree_hands_the_filter_exactly_the_ids_it_names(tmpl, path):
    """Falsified by the page standing on a recorded node and keeping the wrong turns.

    AT EVERY NODE OF EVERY RECORDED TREE, which is what the hand-typed ids of finding 8 could
    never reach. The page used to work out which turns a walk had reached by splitting the node
    id on "/" and calling Number on each part; a Cloisters leaf ends in "|<tile>" and a Dormitory
    recording's ids start with "r2:", so the parse returned null and the route filter was skipped
    entirely -- null at 80 of 80, 36 of 36 and 10 of 10 leaves of these very files. Every test in
    this harness passed throughout, because none of them had ever handed it one of these ids.

    TWO CLAIMS, ONE PER STATE OF A WALK. Standing on a node with a question still to ask, the
    turns on offer are every turn below it. Standing on the node a walk ENDED at, they are the
    turns that end there. Both are read off the tree and held against it.
    """
    recording = json.loads(path.read_text(encoding="utf-8"))
    nodes = recording["nodes"]
    pre = _filter_only_the_walk(tmpl, recording)

    def under(node_id):
        """Every id at or below a node, worked out here rather than asked of the page."""
        found, stack = set(), [node_id]
        while stack:
            here = stack.pop()
            node = nodes.get(here)
            if node is None:
                continue
            found.update(node.get("ids", ()))
            stack.extend(node.get("next", {}).values())
            if node.get("skip"):
                stack.append(node["skip"])
        return found

    asked = _node(pre, "(function(){ var out = {}, keys = Object.keys(SOW.nodes), i, at;"
                       " for (i = 0; i < keys.length; i++){"
                       "   at = keys[i];"
                       "   WALK.leaf = null; WALK.at = at;"
                       "   out[at] = {walking: liveStillOffered().map(function(o){ return o.id; })};"
                       "   WALK.at = null; WALK.leaf = at;"
                       "   out[at].finished = liveStillOffered().map(function(o){ return o.id; });"
                       " } return out; })()")

    assert len(asked) == len(nodes) and asked, (
        "the page was asked about %d of this tree's %d nodes" % (len(asked), len(nodes))
    )
    walked_somewhere = ended_somewhere = 0
    for at, got in asked.items():
        assert set(got["walking"]) == under(at), (
            "standing on %r the page kept %d turns and the tree holds %d below it"
            % (at, len(got["walking"]), len(under(at)))
        )
        # A WALK CANNOT HAVE ENDED BEFORE IT BEGAN, so the root is asked the first question only.
        # Everywhere else, finishing on a node is the turns that node names.
        if at != "":
            assert set(got["finished"]) == set(nodes[at].get("ids", ())), (
                "finishing at %r the page kept %d turns and the node names %d"
                % (at, len(got["finished"]), len(nodes[at].get("ids", ())))
            )
        walked_somewhere += bool(got["walking"])
        ended_somewhere += bool(got["finished"])
    assert walked_somewhere and ended_somewhere, (
        "no node of %s offered anything, so this measured nothing: %d walking, %d ending"
        % (path.stem, walked_somewhere, ended_somewhere)
    )


@needs_node
def test_a_declined_question_is_a_way_down_the_tree_and_a_new_tree_forgets_the_old(tmpl):
    """Falsified by a walk that loses the turns under a question it declined, or answers for the
    tree before it.

    TWO RULES THE RECORDED TREES CANNOT WITNESS, which is why they are put here by hand.

    A DECLINED QUESTION IS A WAY DOWN. A node that may be refused carries `skip` as well as
    `next` -- the Dormitory offer declined, the acolyte left standing -- and the turns under it
    are as much on offer as the ones under `next`. In the committed recordings the only `skip` is
    on the root, where the page narrows nothing anyway, so dropping it from the traversal changes
    none of them.

    AND A CACHE BELONGS TO ONE TREE. Node ids repeat between trees -- "0/1" means something in
    each -- so an answer kept from the tree before would be about another board. A test that sets
    one tree per run can never see it.
    """
    first = {
        "": {"decision": "relocation", "lit": [], "ids": [], "next": {"2": "r2:"}, "skip": "r-:"},
        "0": {"decision": "route", "lit": [], "ids": ["stays"], "next": {"9": "0/9"},
              "skip": "0|declined"},
        "0/9": {"decision": "selected_duty", "lit": [], "ids": ["walked_on"], "next": {}},
        "0|declined": {"decision": "selected_duty", "lit": [], "ids": ["declined"], "next": {}},
    }
    second = {
        "0": {"decision": "selected_duty", "lit": [], "ids": ["another_board"], "next": {}},
    }
    pre = "\n".join([
        "var SOW = {nodes: %s};" % json.dumps(first),
        "var WALK = {at: null, leaf: null};",
        _function(tmpl, "forgetIdsUnder"),
        _function(tmpl, "idsEndingAt"),
        _function(tmpl, "idsUnder"),
        "var IDS_UNDER = {};",
    ])
    got = _node(pre, "(function(){"
                     " var out = {under: Object.keys(idsUnder(\"0\")).sort()};"
                     " SOW = {nodes: %s};"
                     " out.stale = Object.keys(idsUnder(\"0\")).sort();"
                     " forgetIdsUnder();"
                     " out.fresh = Object.keys(idsUnder(\"0\")).sort();"
                     " return out; })()" % json.dumps(second))

    assert got["under"] == ["declined", "stays", "walked_on"], (
        "standing on a question that may be declined, the page kept %s -- the turns under the "
        "declined branch are on offer too" % got["under"]
    )
    assert got["stale"] == got["under"], (
        "this harness did not reach the cache, so the next claim measures nothing: %s" % got
    )
    assert got["fresh"] == ["another_board"], (
        "after the tree was replaced the page still answered for the old one: %s" % got["fresh"]
    )


@needs_node
def test_an_unbuilt_box_answers_nothing_whatever_was_pressed_before(tmpl):
    """Falsified by a stale answer narrowing on behalf of a picture the engine cannot play.

    A BOX THE ENGINE HAS NO ACTION FOR IS NOT AN ANSWER. The board draws pictures for duties it
    does not implement yet; pressing one chooses nothing, so the questions that follow from a
    resolution are unanswered while it is showing.

    NO SEQUENCE OF PRESSES CAN REACH THIS, which is why the state is handed over directly.
    `putResourcesDown` empties the tithe, taxation's two, the arrangement and the payment on
    every change of box, so a stale answer cannot survive a press onto an unbuilt picture. The
    rule is kept because of what an unbuilt box means, and a rule the controls cannot reach is
    exactly the kind that rots unguarded.
    """
    offers = [
        {"id": "takes stone", "answers": {"tile": 4, "resolution": "build_roads",
                                          "ordination": [], "tithe": None, "tax_i": "stone",
                                          "tax_ii": [], "allocation": [], "alms": [0, 0]}},
        {"id": "takes wheat", "answers": {"tile": 4, "resolution": "build_roads",
                                          "ordination": [], "tithe": None, "tax_i": "wheat",
                                          "tax_ii": [], "allocation": [], "alms": [0, 0]}},
        {"id": "another tile", "answers": {"tile": 5, "resolution": "build_roads",
                                           "ordination": [], "tithe": None, "tax_i": "stone",
                                           "tax_ii": [], "allocation": [], "alms": [0, 0]}},
    ]
    pre = "\n".join([
        "var WALK = {at: null, leaf: null}, SOW = {nodes: {}}, IDS_UNDER = {};",
        'var S = {duty: 4, slot: "actionA", tithe: null, tax1: "stone", tax2: [],'
        " alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}};",
        "var SAID = {unbuilt: true};",
        "function sowPos(x){ return x; }",
        "function chosenResolution(){ return SAID; }",
        "function allocMoved(){ return false; } function almsPaid(){ return false; }",
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "forgetIdsUnder"),
        _function(tmpl, "idsEndingAt"),
        _function(tmpl, "idsUnder"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        "var LIVE_TURN = %s;" % json.dumps(offers),
    ])
    got = _node(pre, "(function(){"
                     " var out = {unbuilt: liveStillOffered().map(function(t){ return t.id; })};"
                     ' SAID = {resolution: "build_roads", step: null, tithe: null};'
                     " out.built = liveStillOffered().map(function(t){ return t.id; });"
                     " return out; })()")

    assert got["unbuilt"] == ["takes stone", "takes wheat"], (
        "an unbuilt box let a resource pressed for another action narrow the turns: %s"
        % got["unbuilt"]
    )
    assert got["built"] == ["takes stone"], (
        "the same state with a box the engine can play did not narrow, so the test above passes "
        "for the wrong reason: %s" % got["built"]
    )


@needs_node
def test_the_line_names_the_questions_that_are_still_open(tmpl):
    """Falsified by "something in this turn is still to be chosen" and no more.

    A PLAYER WHO HAS PRESSED EVERYTHING THIS BOARD OFFERS AND STILL HAS A DARK CONFIRM was told
    that something was missing and never which something -- and the something was often a
    question this board has no control for at all, so looking harder could not have found it.
    That sentence is the fallback now.

    THE LABEL IS THE SERVER'S AND THE MARKING IS THE BOARD'S. A question's name is a fact about
    the game, published beside the answers; which questions have a row here is the only part of
    this the page knows, and the ones without a row are named as not on this board yet.

    A QUESTION IS OPEN WHILE THE OFFERS LEFT DISAGREE ABOUT IT, so answering one closes it and
    the sentence shortens -- which is what the second half of this drives.
    """
    offers = [
        {"id": "wheat with a hire", "answers": {"tile": 4, "resolution": "produce_wheat",
                                                "ordination": [], "tithe": None, "tax_i": None,
                                                "tax_ii": [], "allocation": [], "alms": [0, 0],
                                                "hire": "well"}},
        {"id": "wheat alone", "answers": {"tile": 4, "resolution": "produce_wheat",
                                          "ordination": [], "tithe": None, "tax_i": None,
                                          "tax_ii": [], "allocation": [], "alms": [0, 0],
                                          "hire": None}},
        {"id": "a tithe", "answers": {"tile": 4, "resolution": "tithe",
                                      "ordination": [], "tithe": "wheat", "tax_i": None,
                                      "tax_ii": [], "allocation": [], "alms": [0, 0],
                                      "hire": None}},
    ]
    pre = "\n".join([
        "var QUESTIONS = %s;" % json.dumps({
            "resolution": {"label": "which duty action", "can_be_none": False, "match": "exact"},
            "hire": {"label": "which building is hired", "can_be_none": True, "match": "exact"},
        }),
        "var GEO = {lines: %s};" % json.dumps({
            "turnStillOpenNaming": "Still to choose: %s",
            "turnStillOpenNotHere": "%s (not on this board yet)",
        }),
        "var LIVE = %s;" % json.dumps(offers),
        "var KEEP = null;",
        "function liveStillOffered(){"
        " return KEEP === null ? LIVE : LIVE.filter(function(t){"
        "   return t.answers.resolution === KEEP; }); }",
        'var ASKS = [{q: "resolution"}];',
        _function(tmpl, "questionsStillOpen"),
        _function(tmpl, "stillToChoose"),
        _function(tmpl, "sowKey"),
    ])
    got = _node(pre, "(function(){"
                     " var out = {open: questionsStillOpen(), line: stillToChoose()};"
                     ' KEEP = "produce_wheat";'
                     " out.narrowed = questionsStillOpen().map(function(o){ return o.q; });"
                     " out.narrowedLine = stillToChoose();"
                     ' KEEP = "tithe";'
                     " out.alone = stillToChoose();"
                     ' KEEP = "nothing the engine offers";'
                     " out.none = stillToChoose();"
                     " out.twoTiles = [sowKey({tile: 4, walk: {paths: [[1, 2]], given_up: null}}),"
                     "                 sowKey({tile: 5, walk: {paths: [[1, 2]], given_up: null}})];"
                     " return out; })()")

    assert [one["q"] for one in got["open"]] == ["resolution", "hire"], (
        "the open questions were %s" % got["open"]
    )
    assert got["line"] == (
        "Still to choose: which duty action, which building is hired (not on this board yet)"
    ), got["line"]

    # ---- AND ANSWERING ONE CLOSES IT, which is what makes the sentence worth reading.
    assert got["narrowed"] == ["hire"], got["narrowed"]
    assert got["narrowedLine"] == (
        "Still to choose: which building is hired (not on this board yet)"
    ), got["narrowedLine"]

    # ---- AND ONE OFFER LEFT HAS NOTHING OPEN, so the line says nothing and the confirm speaks.
    assert got["alone"] is None, got["alone"]

    # ---- AND NO OFFER LEFT SAYS NOTHING RATHER THAN THROWING, which is the state a board reaches
    # when the answers given match no turn the engine makes. It is the dark confirm this whole
    # plan is about, and the line falling over would leave the player with no sentence at all.
    assert got["none"] is None, got["none"]

    # ---- AND THE KEY A READING IS HELD UNDER NAMES THE TILE AS WELL AS THE WALK. Two tiles can
    # be reached by one walk and read different duty values; a key that named only the walk would
    # show one tile's number against the other's action.
    assert got["twoTiles"][0] != got["twoTiles"][1], (
        "two tiles reached by the same walk share a reading key: %s" % (got["twoTiles"],)
    )


def _hire_offer(ident, hire=None, payment=(), tile=4, resolution="produce_wheat"):
    """One offer as /actions.json sends it, spelled down to the two answers step 6 carries."""
    return {"id": ident,
            "answers": {"walk": {"paths": [[0, 1]], "given_up": None},
                        "tile": tile, "resolution": resolution, "ordination": [],
                        "tithe": None, "tax_i": None, "tax_ii": [], "allocation": [],
                        "alms": [0, 0], "hire": hire,
                        "payment": [list(one) for one in payment]}}


@needs_node
def test_what_pays_for_a_hire_is_asked_only_where_the_offers_disagree(tmpl):
    """Falsified by a control that offers a resource no turn would take, or asks nothing at all.

    THE RESOURCES ARE THE OFFERS' OWN. Which resources a wildcard hire will accept is
    affordability -- a rule, read off a stock this board does not hold -- so the turns on offer
    are asked and their answers are the buttons. A board that listed the three resources would be
    offering one the engine refuses.

    AND A SETTLED PRICE IS NOT A QUESTION. Where every turn left pays the same resource there is
    nothing to choose; the terms line already names the price, and a single button that can only
    be pressed one way is the board asking the player to agree with it.

    AND THE BUTTONS DO NOT VANISH ON THEIR OWN PRESS. They are measured under every OTHER answer,
    so the one that was pressed stays lit beside the two that were not -- the cornucopia's own
    behaviour on a tile that has paid, and the only record this board keeps of what was paid.

    Falsify: measure under the payment's own answer, which collapses the three to one on the first
    press; drop the two-or-more test, which puts a button under a settled price; take the
    resources from TITHE.order rather than from the offers.
    """
    offers = [
        _hire_offer("well in silver", hire="well", payment=[("well", "silver")]),
        _hire_offer("well in stone", hire="well", payment=[("well", "stone")]),
        _hire_offer("mill in wheat", hire="mill", payment=[("mill", "wheat")]),
    ]
    pre = "\n".join([
        'var TITHE = {order: ["wheat", "stone", "silver"], wild: "cornucopia"};',
        "var WALK = {at: null, leaf: null}, SOW = {nodes: {}}, IDS_UNDER = {};",
        'var S = {duty: 4, slot: "actionA", tithe: null, tax1: null, tax2: [],'
        " alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, hire: null, pay: {}};",
        'var SAID = {resolution: "produce_wheat", step: null, tithe: null};',
        "function sowPos(x){ return x; }",
        "function chosenResolution(){ return SAID; }",
        "function allocMoved(){ return false; } function almsPaid(){ return false; }",
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "forgetIdsUnder"),
        _function(tmpl, "idsEndingAt"),
        _function(tmpl, "idsUnder"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        _function(tmpl, "hirePaymentAsk"),
        _function(tmpl, "payForHire"),
        "function paintBuildingPanel(){} function setStatus(){}",
        "var LIVE_TURN = %s;" % json.dumps(offers),
    ])
    got = _node(pre, """(function(){
      var out = {};
      S.hire = null; S.pay = {};
      out.unpressed = hirePaymentAsk("well");
      out.mill = hirePaymentAsk("mill");
      S.hire = "well";
      out.hired = hirePaymentAsk("well");
      payForHire("well", "stone");
      out.afterPress = hirePaymentAsk("well");
      out.kept = liveStillOffered().map(function(t){ return t.id; });
      return out;
    })()""")

    # THE WELL IS PAID TWO WAYS AND THE QUESTION NAMES BOTH, in the board's own resource order
    # rather than in the order the offers happened to arrive.
    assert got["hired"] == ["stone", "silver"], (
        "the question about what pays for the Well offers %s rather than the two resources the "
        "turns on offer name" % (got["hired"],)
    )
    # AND THE MILL'S PRICE IS SETTLED, so nothing is asked about it.
    assert got["mill"] is None, (
        "a building only ever paid for one way is still asked about: %s" % (got["mill"],)
    )
    # AND THE PRESS DOES NOT TAKE THE QUESTION WITH IT.
    assert got["afterPress"] == ["stone", "silver"], (
        "pressing stone collapsed the question to %s, so the board no longer shows what was "
        "paid" % (got["afterPress"],)
    )
    # AND IT NARROWED, which is the point of pressing it at all.
    assert got["kept"] == ["well in stone"], (
        "paying the Well in stone left %s" % (got["kept"],)
    )


@needs_node
def test_a_payment_pressed_on_one_card_leaves_the_other_hire_open(tmpl):
    """Falsified by comparing the payment whole, which a turn paying for two hires cannot be.

    A TURN MAY PAY FOR TWO AND THEY ARE PRESSED ONE CARD AT A TIME. The Cloisters is hired by
    WALKING and the Well by pressing, and both fall due in the same turn -- so a half-answered
    payment is a prefix of the answer and not a different answer, exactly as taxation's step II
    is. Compared whole, naming the Cloisters' silver alone would match no turn at all and the
    board would refuse every one of them before the second card was reached.

    EVERY TURN HERE HIRES THE WELL, which is what leaves the payment as the only open question:
    the hire row would otherwise read the silence as "no building" and decline it, by the rule
    that has a guard of its own. Two buildings, two resources each, and the four turns they make.

    Falsify: compare the lists whole; require the same length; match only the first pair.
    """
    offers = [
        _hire_offer("silver and stone", hire="well",
                    payment=[("cloisters", "silver"), ("well", "stone")]),
        _hire_offer("silver and wheat", hire="well",
                    payment=[("cloisters", "silver"), ("well", "wheat")]),
        _hire_offer("stone and stone", hire="well",
                    payment=[("cloisters", "stone"), ("well", "stone")]),
        _hire_offer("stone and wheat", hire="well",
                    payment=[("cloisters", "stone"), ("well", "wheat")]),
    ]
    pre = "\n".join([
        'var TITHE = {order: ["wheat", "stone", "silver"], wild: "cornucopia"};',
        "var WALK = {at: null, leaf: null}, SOW = {nodes: {}}, IDS_UNDER = {};",
        'var S = {duty: 4, slot: "actionA", tithe: null, tax1: null, tax2: [],'
        " alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, hire: null, pay: {}};",
        'var SAID = {resolution: "produce_wheat", step: null, tithe: null};',
        "function sowPos(x){ return x; }",
        "function chosenResolution(){ return SAID; }",
        "function allocMoved(){ return false; } function almsPaid(){ return false; }",
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "forgetIdsUnder"),
        _function(tmpl, "idsEndingAt"),
        _function(tmpl, "idsUnder"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        "var LIVE_TURN = %s;" % json.dumps(offers),
    ])
    got = _node(pre, """(function(){
      var out = {};
      S.hire = "well"; S.pay = {};
      out.neither = liveStillOffered().map(function(t){ return t.id; });
      S.pay.cloisters = "silver";
      out.cloistersOnly = liveStillOffered().map(function(t){ return t.id; });
      S.pay.well = "wheat";
      out.bothNamed = liveStillOffered().map(function(t){ return t.id; });
      return out;
    })()""")

    assert len(got["neither"]) == 4, (
        "the hire alone already narrowed, so this harness is not measuring the payment: %s"
        % (got["neither"],)
    )
    assert sorted(got["cloistersOnly"]) == ["silver and stone", "silver and wheat"], (
        "naming the Cloisters' silver kept %s, so a turn whose second hire is still unanswered "
        "was refused for an answer nobody has given yet" % (got["cloistersOnly"],)
    )
    assert got["bothNamed"] == ["silver and wheat"], (
        "naming both payments left %s" % (got["bothNamed"],)
    )


@needs_node
def test_a_hire_every_remaining_turn_makes_is_said_and_not_offered(tmpl, geo):
    """Falsified by a price printed beside a press that is not there.

    THE LIVE-QUESTION RULE'S FIRST CLAUSE, SAID ON A CARD. Where every turn still on offer hires
    a building the hire has stopped being a choice -- it is carried through the sow, or a route
    demands it -- and the board owes the player that sentence rather than an offer it has already
    taken on their behalf. 155 groups in the corpus reach that state.

    AND THE PRICE STAYS, because the player is paying it. What changes is the verb.

    Falsify: keep "Hire:" whatever the offers say; drop the price from the implied line; ask the
    engine's `usable` instead of the offers, which cannot tell a hire that is possible from one
    that is unavoidable.
    """
    said = _node("\n".join([
        "var GEO = {lines: {hireImplied: %s}, players: []};"
        % json.dumps(geo.as_dict()["lines"]["hireImplied"]),
        'var TITHE = {wild: "cornucopia"};',
        "var BUILDINGS = {round: 8};",
        "var BUILDING_REASON_USED = %s;" % _decl(tmpl, "BUILDING_REASON_USED"),
        "var BUILDING_REASON_IN_EFFECT = %s;" % _decl(tmpl, "BUILDING_REASON_IN_EFFECT"),
        "var BUILDING_REASON_NO_MERCHANT_RESOURCE = %s;"
        % _decl(tmpl, "BUILDING_REASON_NO_MERCHANT_RESOURCE"),
        'function buildingPayee(b){ return "to the bank"; }',
        "var LIVE = [];",
        "function liveStillOffered(){ return LIVE; }",
        _function(tmpl, "paysFor"),
        _function(tmpl, "hireIsImplied"),
        _function(tmpl, "buildingTerms"),
        "var CARD = {sourceType: 'live_market_hire', usable: true, liveRound: 1,"
        "            hireResource: 'silver', hireCost: 1, id: 'well'};",
    ]), """(function(){
      var out = {};
      LIVE = [{id: "a", answers: {hire: "well", payment: [["well", "silver"]]}},
              {id: "b", answers: {hire: "well", payment: [["well", "silver"]]}}];
      out.everyTurn = buildingTerms(CARD);
      // AND A ROUTE HIRE NOBODY PRESSED, which is the case the engine's own reason cannot carry:
      // the Cloisters is paid for and `hire` names no building at all.
      LIVE = [{id: "a", answers: {hire: null, payment: [["well", "silver"]]}}];
      out.walkedInto = buildingTerms(CARD);
      // AND A TURN THAT DOES WITHOUT IT, which makes the hire a question again.
      LIVE = [{id: "a", answers: {hire: "well", payment: [["well", "silver"]]}},
              {id: "b", answers: {hire: null, payment: []}}];
      out.stillAChoice = buildingTerms(CARD);
      LIVE = [];
      out.noPosition = buildingTerms(CARD);
      return out;
    })()""")

    assert said["everyTurn"] == "In use this turn — 1 silver to the bank", said["everyTurn"]
    assert said["walkedInto"] == said["everyTurn"], (
        "a hire the walk carried, which no press could have taken, is still offered as a press: "
        "%r" % said["walkedInto"]
    )
    assert said["stillAChoice"] == "Hire: 1 silver to the bank", (
        "a hire a turn on offer does without stopped reading as an offer: %r"
        % said["stillAChoice"]
    )
    assert said["noPosition"] == "Hire: 1 silver to the bank", (
        "with no turns on offer at all the card claims a hire is already in use: %r"
        % said["noPosition"]
    )


@needs_node
def test_the_hire_press_is_an_answer_and_redo_turn_takes_it_back(tmpl):
    """Falsified by a hire that repaints the card and narrows nothing, which is what it used to be.

    `HIRED` WAS A RECORD OF A REPAINT AND NOT AN ANSWER. It remembers the seat each row carried so
    redo turn is free, and the filter could not read it -- so a player who pressed Hire and one
    who did not were offered the same turns, and the press was the only control on this board that
    changed nothing but a colour.

    AND PUTTING THE TURN BACK PUTS BOTH ANSWERS BACK, because a hire the board no longer shows
    that the filter still holds would narrow a turn by a press that has been taken back.

    Falsify: leave `S.hire` unset in the press; clear only the rows and not the answers.
    """
    got = _node("\n".join([
        "var S = {seat: 'p1', hire: null, pay: {}};",
        "var HIRED = {};",
        "var BUILDINGS = {rows: [{id: 'well', hiredBy: null}, {id: 'mill', hiredBy: 2}]};",
        "function seatIndexOf(){ return 0; }",
        "function paintBuildingSites(){} function paintBuildingPanel(){} function setStatus(){}",
        _function(tmpl, "takeHireOf"),
        _function(tmpl, "clearHires"),
    ]), """(function(){
      var out = {};
      takeHireOf("well");
      S.pay.well = "stone";
      out.answered = S.hire;
      out.painted = BUILDINGS.rows[0].hiredBy;
      clearHires();
      out.afterRedo = S.hire;
      out.payAfterRedo = Object.keys(S.pay).length;
      out.rowAfterRedo = BUILDINGS.rows[0].hiredBy;
      return out;
    })()""")

    assert got["answered"] == "well", (
        "pressing Hire repainted the card and recorded no answer, so the filter cannot see it"
    )
    assert got["painted"] == 0, "the press stopped marking the card it answers for"
    assert got["afterRedo"] is None and got["payAfterRedo"] == 0, (
        "redo turn left the hire and its payment in the filter: %r" % (got,)
    )
    assert got["rowAfterRedo"] is None, "redo turn stopped putting the card back"


def test_the_payment_presses_stand_where_the_hire_press_stands(tmpl):
    """Falsified by a second opinion about how a plate is sized or how three drawings share it.

    THE SPACING IS THE COUNTERS' OWN. `titheTrio` is what lays a cornucopia's three out on a tile;
    this is the same question in a smaller frame, and a second spelling of it here would drift the
    day that arithmetic is retuned.

    AND THE PLATE IS A DUTY PLATE, exactly as the hire press's is -- its height, its corner and
    its padding all read from the same three places, so the one guard above and this one are
    making the same claim about two controls.

    AND THEY ARE DRAWN ONLY WHERE THE QUESTION IS LIVE, which is `hirePaymentAsk` answering: the
    function that decides is the one the filter reads, not a test of its own.
    """
    drawn = _code(_function(tmpl, "drawHirePayPresses"))
    assert "hirePaymentAsk(b.id)" in drawn, (
        "the presses are drawn from something other than the live question:\n%s" % drawn)
    assert "if (!want) return;" in drawn, (
        "the presses are drawn even where nothing is being asked:\n%s" % drawn)
    assert "titheTrio(" in drawn, (
        "the three are laid out by arithmetic of their own rather than by the one the counters "
        "use:\n%s" % drawn)
    assert "plateHeight()" in drawn, (
        "the ground is sized from something other than a duty plate's own height:\n%s" % drawn)
    assert "GEO.ribbon.radius" in drawn, (
        "the corner is not the one every other plate wears:\n%s" % drawn)
    assert 'IMAGES["tithe:" + r]' in drawn, (
        "the resource drawings are not the board's own:\n%s" % drawn)
    # AND THE ONE PRESSED WEARS THE CLASS THAT KEEPS IT BRIGHT, which is the only record of what
    # was paid once the question has been answered.
    assert 'S.pay[b.id] === r' in drawn and 'classList.add("on")' in drawn, (
        "the pressed resource is not marked, so the card forgets what the hire was paid "
        "with:\n%s" % drawn)
    rule = _rule(tmpl, ".mark.on")
    assert rule == {"filter": "brightness(1.12)"}, (
        "the pressed mark is lit by something other than the brightness every other chosen mark "
        "on this board wears: %s" % rule
    )


@needs_node
def test_a_hire_no_turn_on_offer_takes_is_not_pressable(tmpl):
    """Falsified by a press that leads nowhere, which is what carrying the hire would have made.

    A HIRE IS PRESSED BEFORE THE BOX AND NOT AFTER IT, so a player can pay for a building and then
    reach for a picture no hired turn reaches. The hire windows cannot see that -- they say WHEN a
    hire may be taken -- and the engine's reason cannot either, because the card really is
    available. Only the offers know, and in 51 walks of the corpus a box narrows which hires any
    turn still holds; the Tithe is the usual one, because nobody hires an Infirmary to take a
    tithe. Carried without this, the press would have led to a board that refused every turn.

    AND IT IS MEASURED WITHOUT THE HIRE'S OWN ANSWER. Under it, an unpressed hire has already
    narrowed to the turns that hire nothing and every card would read as unhireable.

    Falsify: measure under every answer, which withdraws every press; return true always, which is
    the dead end; return false with no position, which empties the board before it has offers.
    """
    offers = [
        _hire_offer("a tithe", hire=None, resolution="tithe"),
        _hire_offer("wheat with a well", hire="well", payment=[("well", "silver")]),
    ]
    got = _node("\n".join([
        'var TITHE = {order: ["wheat", "stone", "silver"], wild: "cornucopia"};',
        "var WALK = {at: null, leaf: null}, SOW = {nodes: {}}, IDS_UNDER = {};",
        'var S = {duty: 4, slot: "actionA", tithe: null, tax1: null, tax2: [],'
        " alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, hire: null, pay: {}};",
        'var SAID = {resolution: "produce_wheat", step: null, tithe: null};',
        "function sowPos(x){ return x; }",
        "function chosenResolution(){ return SAID; }",
        "function allocMoved(){ return false; } function almsPaid(){ return false; }",
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "forgetIdsUnder"),
        _function(tmpl, "idsEndingAt"),
        _function(tmpl, "idsUnder"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        _function(tmpl, "someOfferHires"),
        "var LIVE_TURN = %s;" % json.dumps(offers),
    ]), """(function(){
      var out = {};
      out.underTheWheatBox = someOfferHires({id: "well"});
      out.aBuildingNobodyHires = someOfferHires({id: "mill"});
      // AND THE TITHE, WHICH NO HIRED TURN REACHES. This is the state the press has to be absent
      // in: the card is available, its window is open, and there is nothing to press it for.
      SAID = {resolution: "tithe", step: null, tithe: null};
      out.underTheTithe = someOfferHires({id: "well"});
      LIVE_TURN = null;
      out.noPosition = someOfferHires({id: "well"});
      return out;
    })()""")

    assert got["underTheWheatBox"] is True, (
        "a hire a turn on offer takes is not pressable, so the turn cannot be reached"
    )
    assert got["aBuildingNobodyHires"] is False, (
        "a building no turn on offer hires is still pressable"
    )
    assert got["underTheTithe"] is False, (
        "pressing the Tithe left the Well pressable, so a player can still reach a board that "
        "refuses every turn"
    )
    assert got["noPosition"] is True, (
        "with no offers at all the board withdraws every hire press"
    )


@needs_node
def test_a_payment_the_chosen_action_cannot_use_is_put_down(tmpl):
    """Falsified by a payment held over a picture no turn paying it reaches.

    THE SAME FAULT FROM THE OTHER SIDE, and it needs a different answer. A hire press that leads
    nowhere can simply be absent; a payment ALREADY PRESSED when the box changes is a press that
    has been made, and the board has to put it down -- exactly as `putResourcesDown` puts down a
    tithe, and `reconcileTaxation` puts down step I when the question goes.

    ASKED OF THE OFFERS AND NOT OF THE BOX, so there is no list of actions anywhere in it: a press
    stays while some turn still on offer holds it.

    Falsify: keep every press; clear the whole of `S.pay` on any change, which would put down a
    payment the new box still wants.
    """
    offers = [
        _hire_offer("wheat paying stone", hire="well", payment=[("well", "stone")]),
        _hire_offer("wheat paying silver", hire="well", payment=[("well", "silver")]),
        _hire_offer("a tithe", hire=None, resolution="tithe"),
        _hire_offer("stone paying stone", hire="well", resolution="produce_stone",
                    payment=[("well", "stone")]),
    ]
    got = _node("\n".join([
        'var TITHE = {order: ["wheat", "stone", "silver"], wild: "cornucopia"};',
        "var WALK = {at: null, leaf: null}, SOW = {nodes: {}}, IDS_UNDER = {};",
        'var S = {duty: 4, slot: "actionA", tithe: null, tax1: null, tax2: [],'
        " alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}, hire: null, pay: {}};",
        'var SAID = {resolution: "produce_wheat", step: null, tithe: null};',
        "function sowPos(x){ return x; }",
        "function chosenResolution(){ return SAID; }",
        "function allocMoved(){ return false; } function almsPaid(){ return false; }",
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "forgetIdsUnder"),
        _function(tmpl, "idsEndingAt"),
        _function(tmpl, "idsUnder"),
        _the_table(tmpl),
        _function(tmpl, "liveStillOffered"),
        _function(tmpl, "reconcileHire"),
        "var LIVE_TURN = %s;" % json.dumps(offers),
    ]), """(function(){
      var out = {};
      S.hire = "well"; S.pay = {well: "silver"};
      reconcileHire();
      out.stillWanted = S.pay.well || null;
      // ANOTHER BOX THAT STILL PAYS IN STONE BUT NEVER IN SILVER.
      SAID = {resolution: "produce_stone", step: null, tithe: null};
      reconcileHire();
      out.afterTheOtherBox = S.pay.well || null;
      // AND ONE THAT PAYS IN STONE, WHICH IS KEPT.
      S.pay = {well: "stone"};
      reconcileHire();
      out.stoneKept = S.pay.well || null;
      return out;
    })()""")

    assert got["stillWanted"] == "silver", (
        "a payment the chosen action still wants was put down anyway: %r" % (got,)
    )
    assert got["afterTheOtherBox"] is None, (
        "a payment no turn on offer holds any more is still held, so the board refuses every "
        "turn: %r" % (got,)
    )
    assert got["stoneKept"] == "stone", (
        "the board put down a payment the chosen action does want: %r" % (got,)
    )
