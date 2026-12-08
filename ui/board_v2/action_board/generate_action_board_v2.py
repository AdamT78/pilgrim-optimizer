#!/usr/bin/env python3
"""The action board with the duty wheel replaced by nine rectangles, and three sliders to shape them.

    python3 ui/board_v2/action_board/generate_action_board_v2.py --open
    python3 ui/board_v2/action_board/generate_action_board_v2.py --serve --open

WHAT THIS IS, AND WHY IT IS A SEPARATE FILE

v1's docstring says the board has no sliders, no drag handles, no inspector and no zoom, and that
this is not an omission to be filled in later: "a board whose geometry can be nudged is a board
nobody can write a game against, and every reasonable request to `just add a control for` is how
the lab reached 3,840 lines." That is still right, and it is exactly why this is a FORK rather
than two flags on assets. v1 keeps its promise. This page breaks it on purpose, for one question.

THE QUESTION: can the duty wheel be eight rectangles and a middle?

The wheel is a drawing with eight compass faces, and the eight duties stand on them. Here they
stand on eight 2:1 rectangles in a ring instead, with a ninth in the centre. Three sliders are
the only numbers the arrangement has -- the gap between rectangles, how far the four edge
rectangles push outward, and the size of a rectangle as a percentage of what fits.

WHAT IS DIFFERENT, AND NOTHING ELSE IS

  * the wheel is not drawn, and its 59 KB of borrowed SVG is not inlined
  * the whole top band is gone -- the backdrop picture, the eight ribbon tiles and the road
    under them -- and the backdrop is not bundled either, so the page carries no copy of it
  * each duty's icons sit in the top right of its own rectangle, in a row, on a plate that is
    the ribbon tile's own ground; on the ribbon they stacked, because a 74-wide tile had no
    room to do anything else
  * the card row, the Take Tithe box and the three control marks are LIFTED to just under the
    title, into the room the band left, and the title is white because it is no longer sitting
    on a pale valley
  * the control marks keep the board's own margin on the right, which they did not before
  * the City panel is not drawn (geometry.py still publishes it -- see the template's note)
  * the bar grows three sliders and a checkbox, OUTSIDE the 1400 x 1200 canvas
  * the acolytes stand inside their duty's rectangle rather than ringing a circle, and are
    sized to the room the icon plate leaves them

THE GRID IS NOT PINNED TO ANY PUBLISHED RECT, INCLUDING GEO.wheel, WHICH IT NO LONGER READS.
It is centred at draw time in the room the lifted card row leaves -- bounded by the board's own
margin on all four sides, that margin read off the cards rather than typed. Today that is
1344 x 842 against the wheel's 1174 x 622. Change the margin, the card row or the canvas and the
grid follows; there is no 1174, 622, 28 or 1400 anywhere in the template.

EVERYTHING THAT FEEDS THE PAGE IS v1'S, IMPORTED RATHER THAN COPIED

The art walk, the attribution gate that refuses to ship a picture with no record, the seals, the
cues, the beds, the controls, the duty text and the server all come from board_assets by
import. Those are not design and they are not meant to diverge: a v2 that quietly stopped gating
art on the record would be a bug wearing a version number. What IS forked is the template,
because that is the design, and the design is the whole point.

WHAT THIS FORK DOES NOT HAVE: tests. tests/action_board names board_assets and
action_board.html.tmpl explicitly, 4,400 lines of them, and none of it reaches this file.
"""
from __future__ import annotations

import argparse
import base64
import json
import pathlib
import re
import sys
import webbrowser

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import board_assets as assets      # noqa: E402  (after the path insert, deliberately)
import hood                                 # noqa: E402  board_v2's own copy of the figure
import friar                                # noqa: E402  and the drawn alternative to it
import geometry as G                        # noqa: E402

# THE CUES THIS BOARD ASKS FOR, which is v1's two and one more.
#
# `place` is an acolyte landing and `lift` is a fistful being picked up off a misted tile.
# v1 has no sow and plays neither, so they are named here rather than in the shared set: a
# board asks for what it plays, and a clip riding along in a page that never sounds it is
# weight nobody can account for later.
#
# THEY ARE THE TWO HALVES OF THE SOW AND THEY SOUND DIFFERENT. Lifting used to be `select` --
# the same press as choosing a duty action -- so the one gesture that empties a tile into your
# hand sounded exactly like a decision about a card. The sow now says lift, land, or choose,
# and only the third is still `select`.
CUE_SLOTS = assets.CUE_SLOTS + ("place", "lift", "wagon_leaves", "wagon_arrives")

TMPL = HERE / "action_board_v2.html.tmpl"
OUT = HERE / "generated" / "action_board_v2.html"

# WHERE THE BUILDINGS COME FROM, which is two files and deliberately not one.
#
# THE STATE is a recording, made by ui/board_v2/buildings/capture_building_state.py against a
# scenario, for the same reason the sow is a recording: this board has no engine and cannot be
# given one -- the generator imports the standard library and its own three modules so it builds
# on whatever Python a laptop has, and the engine needs 3.12. Every value in it is the engine's
# own, so when the board can one day be told the state live, the source changes and the page
# does not.
#
# THE WORDS are the game's config, read here rather than carried in the recording. Wording on
# this board comes from data and from ONE place; a recording that also carried the names would
# be a second place for them to drift, and the drift would be silent because both would look
# right on their own.
REPO = HERE.parents[2]
BUILDINGS_DIR = HERE.parent / "buildings" / "recordings"
BUILDINGS_REC = BUILDINGS_DIR / "building_state.json"
BUILDINGS_CATALOGUE = REPO / "configs" / "buildings.json"
# AND THE SEATS, WHICH ARE A SECOND RECORDING AND NOT A SECOND SOURCE. Same discipline as the
# buildings: one script with the engine writes it, this build reads it, and the WORDS come from
# the game's data rather than riding along in the recording -- the six Special Activity names
# are in duty_text.json beside the duty wording, which is the only place wording lives.
PLAYERS_DIR = HERE.parent / "players" / "recordings"
SEATS_REC = PLAYERS_DIR / "player_state.json"
# NO BANNER CONSTANTS. The nine parchments and the face that lettered them are off this
# board: a rectangle carries no name at all now. THE FILES STAY WHERE THEY ARE --
# duty_actions/banners/*.webp and fonts/PirataOne-Regular.ttf, still recorded in
# attribution.json and still held by tests/action_board/test_action_board_v2_banners.py --
# because they may come back, and a resource that is deleted and re-fetched comes back as a
# different file with a different provenance. Nothing in this build reads them.

# WHERE THE SLIDERS START, AND THE ONLY PLACE THEY ARE WRITTEN DOWN. The template reads them out
# of __GRID__ rather than carrying them in the markup, so changing a default is changing this
# dict and nothing else. They are in BOARD pixels, like every other number this tool passes.
# `height` OPENS ABOVE 100. 100 is the 2:1 rectangle this fork exists to look at and the slider
# only goes up from there; it grows the boxes UPWARD, so the line the acolytes stand on does not
# move when it is dragged.
# `bare` OPENS ON. It hides three edges of every rectangle and their ground, leaving the bottom
# line the acolytes stand on. It opened OFF while it was a way of LOOKING at a framed board;
# the frameless arrangement is now the one being judged, so that is what the page opens on and
# the frame is what you switch back to.
# NO `centre`. The City was a ninth rectangle you could switch off while it stood for nothing;
# it is where the City panel went and it holds people, so it is part of the wheel now and there
# is nothing to switch.
# `fig` OPENS AT 100, which is the size the board works out for itself. The other sliders
# move the RECTANGLES and the acolytes follow, because a figure is sized to fit the row it
# stands in; this one is the only way to ask for people of a different size in rectangles that
# have not moved. It scales what the caps allowed rather than replacing them, so 100 is exactly
# today's board and the caps still do the work of fitting four across and a pile down.
# `apart` IS AN ADJUSTMENT, not a setting -- hundredths of a figure's width added to whatever
# spacing the figure itself asks for. That is why one number here is right for either acolyte:
# the hood wants 0.24 of a width between neighbours and the drawn one wants 0, and this is the
# same amount added to each. A slider holding the spacing OUTRIGHT would have to open at a
# different number per figure, which is a default that depends on another default.
#
# THESE SIX WERE SET BY EYE, TOGETHER, and that is the only way they could be. Each one changes
# what the others look like: the gap and the edge both eat the room the rectangles divide, the
# size decides how much of what is left they take, and the two figure sliders work inside
# whatever that leaves. There is no order in which they can be chosen one at a time, so they
# were dragged until the board looked right and the positions read off.
# `cols` IS A PULL, like `apart` and for the same reason. It is board pixels
# taken off the distance between the middle column of tiles and each outer one, so one number
# moves both: the left column right by it and the right column left by it, and the wheel stays
# centred on the middle column whatever it is set to. Negative brings them in, positive pushes
# them out. It does NOT resize anything -- `gap` already does that, by eating the room the
# three columns divide -- which is what makes the two worth having separately.
# `word` IS A SIZE AND NOT A PERCENTAGE, which makes it the odd one here and deliberately so.
# Every other slider scales something the board decided; this one picks a type size, because
# the thing being judged is whether small type is readable on the screen in front of you --
# and that is not a proportion of anything the board knows. None means "whatever geometry
# says", so the slider is an override and the geometry stays the single source.
GRID_DEFAULTS = {"gap": 120, "disp": 60, "size": 100, "height": 140, "fig": 100,
                 "cols": -85, "icon": 105, "merch": 100, "bare": True, "word": None}

# WHICH DUTY THE MERCHANT STANDS ON WHEN THE PAGE OPENS.
#
# The Merchant rides the eight duty tiles, starts on Taxation and advances one clockwise at each
# round end; see pilgrim/rules/merchant.py. This is a layout page and keeps no turn, so the
# opening position is the game's own and --merchant moves it for a look. None puts the Merchant
# nowhere, which no state of the game has -- it is here so the board can be seen without it.
MERCHANT_AT = "taxation"

# WHAT AN OPEN DUTY TILE WEARS, AND WHEN EACH ONE STARTS WEARING IT.
#
# A twelve-second loop of warm smoke rising off the line the Acolytes stand on, drawn on black so
# the page can screen it over the rectangle. One file; the eight tiles play it from eight
# different places so the wheel does not pulse in unison.
#
# THE STAGGER IS A RULE, NOT A TABLE. Starting at zero and alternating +1 and +2 seconds round
# the ring gives 0, 1, 3, 4, 6, 7, 9, 10 -- and the eighth step lands back on twelve, so the
# arrangement closes the loop exactly and repeats forever without two tiles ever coinciding.
# Written out as eight numbers that would be a coincidence nobody could check; written as the
# rule, `check_open_loop` below can fail the build when the clip and the stagger disagree.
OPEN_DIR = assets.BOARD / "effects"
# THE IRON THE IN-EFFECT CARDS WEAR, and the stylesheet that plays it. Both delivered together
# and kept together: the sheet is meaningless without the keyframes that step through it, and
# the keyframes name the sheet's own grid, so replacing one means replacing the other.
ORBIT_SHEET = OPEN_DIR / "pilgrim-iron-orbit.webp"
ORBIT_CSS = OPEN_DIR / "pilgrim-iron-orbit.css"
# WHAT THE STYLESHEET SAYS WHERE ITS PICTURE IS. It ships expecting to be served beside the
# webp; this board serves nothing, so the one url in it is replaced by the inlined sheet.
ORBIT_URL = 'url("pilgrim-iron-orbit.webp")'
# THE SHEET'S OWN GRID, as its README states it and as the keyframes step through it.
ORBIT_COLS, ORBIT_ROWS = 12, 16
OPEN_STEPS = (1, 2)

# ONE FILM PER PHASE, OVER THE SAME SET OF TILES. The tiles a seat's Acolytes stand on are
# marked in Action Selection and in Sowing both, because the two phases ask different things of
# one set: there it is where you may ACT, here it is where your people are STANDING before you
# move them. The set is `standsOn` either way and the FILM is what says which question is being
# asked, so the clips differ on purpose -- the Sowing one is a smoulder against the other's
# billow, measurably rather than by eye, and the record for each says by how much.
#
# KEYED BY THE PHASE KEY geometry.py PUBLISHES, so a phase with no film here simply has none and
# the page draws nothing; `ready` is in that position today.
#
# `duty_open_smoke` IS NOT A TYPO FOR `duty_action_smoke`. It was named when there was one clip
# and no phase to key it by, and renaming a file in this tree orphans its sha256 and its record.
# The map is the right place to absorb that rather than a rename that costs provenance.
FILM_STEMS = {"action": "duty_open_smoke", "sow": "duty_sow_smoke"}

# AND WHICH PHASES LIGHT THE CITY, WHICH IS NOT THE SAME SET OF PLACES AS THE RING.
#
# The two films looked at first like one set under two clips. They are not. Action Selection
# marks the tiles whose ACTIONS you may take, and the City has none -- it is not a duty, takes no
# pointer and carries no icons. Sowing marks where your people ARE, and the City is full of them:
# it is the middle of the wheel and the thing acolytes walk out of. So the set is "where this
# seat stands" in both, and what differs is WHERE that question is asked.
#
# NAMED RATHER THAN DERIVED, because it cannot be derived from anything else here. Nothing in the
# geometry says a phase is about standing rather than acting; that IS the fact, so it is written
# down once and travels as data like the rest.
FILM_CITY = ("sow",)
CITY_SLUG = "city"

# WHICH ACOLYTE THE BOARD STANDS ON ITS TILES. "hood" is the parametric outline this board grew
# up with -- one shape, one fill, a seat's colour free for the asking. "friar" is the drawn one,
# which arrives as three layers because a drawing cannot be recoloured by setting an attribute:
# two masks the page fills with the seat's colour and that colour darkened, and an overlay
# carrying the ink and the tan, which are the drawing's own.
#
# A CONSTANT RATHER THAN A CONTROL ON THE PAGE. The sliders move what the board SHOWS; this
# changes what it is built out of, and bundling both figures so one could be switched off would
# put a hundred kilobytes of acolyte into every build to save a rebuild.
#
# AND IT FALLS BACK RATHER THAN FAILING. A tree with no acolyte layers in it still has a board,
# so a missing drawing draws the hood and says so in the build line -- the same bargain the
# artwork, the sounds and the films are all built on.
ACOLYTE = "friar"
ACOLYTE_DIR = assets.BOARD / "tokens" / "acolytes"
# TWICE THE WIDEST A FIGURE IS EVER DRAWN, which is the usual bargain and is worth stating here
# because a figure is SMALL. The board gives one 36 pixels at the opening settings and 60 at the
# widest the sliders go, so 192 is better than three times the worst case on an ordinary screen
# and costs 85 KB for the set -- against inlining the masters, which would be 1.8 MB to draw
# something the size of a thumbnail.
ACOLYTE_PX = 192


def bundled_acolyte() -> tuple[dict, list]:
    """The drawn acolyte's three layers, inlined, or nothing and a reason.

    THE MASKS AND THE OVERLAY COME BACK TOGETHER OR NOT AT ALL. Two of three would draw a figure
    with a hole in it, which is worse than drawing the hood: a board that is visibly missing a
    layer looks like a bug in the page rather than a file that was never filed.
    """
    notes: list = []
    try:
        import PIL  # noqa: F401
    except ImportError:
        return {}, ["Pillow is not installed, so the drawn acolyte cannot be inlined"]
    if not ACOLYTE_DIR.is_dir():
        return {}, ["no tokens/acolytes/ at %s" % ACOLYTE_DIR]
    rec = {}
    if assets.ATTRIB_FILE.is_file():
        rec = json.loads(assets.ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = assets.image_suffixes()
    out = {}
    for layer in friar.LAYERS:
        found = sorted(f for f in ACOLYTE_DIR.glob("%s_%s_v*" % (friar.STEM, layer))
                       if f.is_file() and f.suffix.lower() in want)
        if not found:
            notes.append("no %s layer for the drawn acolyte" % layer)
            continue
        f = found[-1]
        rel = "tokens/acolytes/%s" % f.name
        if rel not in rec:
            notes.append("%s: no attribution entry, left out" % rel)
            continue
        out[layer] = assets._inline(f, (ACOLYTE_PX, round(ACOLYTE_PX * friar.FRIAR_H)), "PNG")
    if len(out) != len(friar.LAYERS):
        return {}, notes + ["the drawn acolyte is incomplete, so the board draws the hood"]
    return out, notes


# WHERE THE THREE RESOURCE CUTS LIVE, and the three keys the board asks for them by.
TITHE_DIR = assets.BOARD / "tokens" / "resources" / "icons"
# THE CORNUCOPIA IS IN THIS LIST AND IS NOT A RESOURCE. It is the WILDCARD -- the tile where the
# tithing player chooses which resource they take, as ui/concept/build_browser.py and
# tools/ui_debug/duty_wheel_layout.json's `Cornucopia (wild resource)` both have it. It is listed
# here because this list answers "which pictures does the board inline", and the board inlines
# four; it is NOT a claim that a duty handing you the choice is the same kind of offer as a duty
# handing you stone. The day that distinction has to be drawn, it is drawn in the drawing.
# THE WILDCARD, NAMED ONCE. It is in TITHE_KEYS because the board inlines its picture like the
# others, and it is named separately because the page has to know which of the four is the one
# that unions the rest in rather than being chosen itself.
TITHE_WILD = "cornucopia"
TITHE_KEYS = ("wheat", "stone", "silver", TITHE_WILD)

# WHICH TITHE RESOURCE SITS BESIDE EACH DUTY'S ICONS, read CLOCKWISE FROM NORTH.
#
# THE DEAL IS NOT INVENTED HERE ANY MORE, AND THE DAY THIS SAID IT WOULD BE HAS COME.
#
# V2_TITHE stood here: eight resources zipped against geometry's duty order, flagged as demo state
# to be deleted "the day setup deals them". Setup had already dealt them. pilgrim/setup/generator.py
# shuffles the eight duty categories onto the eight fixed positions and then deals a pool of exactly
# seven counters -- stone, stone, wheat, wheat, silver, silver, cornucopia -- onto the seven
# positions that are not Taxation's, and every scenario and every sow recording has carried the
# result all along under `duty_tiles`.
#
# AND IT WAS WRONG IN A WAY A BETTER GUESS WOULD NOT HAVE FIXED. The constant paired a resource
# with a DUTY. pilgrim/rules/merchant.py says what the Merchant provides is the counter on the
# tile it occupies, "not a property of the duty, of the tile" -- so the resource belongs to the
# POSITION and follows the tile, not the duty standing on it. Measured against the engine's deal,
# the board agreed on one of eight duty placements and half the counters, which is what a plausible
# invention looks like from the outside.

# ---- the dummy acolytes ------------------------------------------------------------------------
# WHO ELSE IS ON THE WHEEL WHEN THE TABLE IS SHORT, from pilgrim/rules/dummy.py.
#
# Two neutral groups, seeded one tile each clockwise from the north and south duties: three per
# group at two players, two at three, none at four. They never enter the City.
#
# RESTATED HERE RATHER THAN IMPORTED, for the reason V2_TITHE is. This page is a drawing lab and
# does not run the engine -- and the engine is written for 3.12 while this builds under whatever
# is to hand. The guard beside it holds the two statements together.
#
# AND THEY NEVER STACK, which is why ONE column is enough for both groups. Each group is seeded
# as a contiguous block and moves its rearmost to the first tile free FOR ITSELF, which for a
# contiguous block is always the one after its foremost -- so a group stays contiguous and
# advances a tile a season, both advance together, and the half-ring between them never closes.
# Simulated over forty seasons at both counts: the two never share a tile, and no tile ever
# holds more than one. dummy_seed() REFUSES to publish a seed that breaks either, and the
# movement is the engine's.
DUMMY_ANCHORS = (1, 5)                 # the north and south duty positions, 1-based
DUMMY_PER_GROUP = {2: 3, 3: 2, 4: 0}


def dummy_seed() -> dict:
    """Which duty tiles carry a dummy, per player count, BY FACE and not by duty.

    IT USED TO BE A VECTOR OVER THE DUTIES and that was the same bug the tithe ring had. The
    anchors are "one tile clockwise from the north and south duties" -- positions, named as
    positions in the comment above -- and it worked only because geometry's duty order happened
    to be clock order. Deal the duties onto the ring from the engine's own file and a vector over
    the duties makes the neutral groups FOLLOW A DUTY around the board instead of standing on
    their tiles. Keyed by face, where it belongs, so the deal cannot move them.

    Keyed by the count as a STRING, because this crosses into JSON and a JavaScript object has
    no integer keys -- a page reading DUMMY[4] against a table written with 4 would find
    nothing and draw nobody, silently.

    IT REFUSES RATHER THAN RETURNS A BAD SEED, which is the shape _duty_ring() already has one
    object over. The two things a drawing rests on are that both groups come out and that
    neither stacks: the whole case for ONE neutral column is that no tile ever carries two, and
    a seed that broke it would draw a pile of dummies nobody could account for. Checked where
    the value is made, so there is no second function anybody has to remember to call.
    """
    out = {}
    for count, per in sorted(DUMMY_PER_GROUP.items()):
        v = [0] * len(G.COMPASS)
        for anchor in DUMMY_ANCHORS:
            for k in range(per):
                v[(anchor - 1 + k) % len(G.COMPASS)] += 1
        if sum(v) != 2 * per:
            raise SystemExit("the %d-player seed puts %d dummies on the wheel, not two groups "
                             "of %d" % (count, sum(v), per))
        if max(v, default=0) > 1:
            raise SystemExit("the %d-player seed stacks dummies, which no column can draw: %s"
                             % (count, v))
        out[str(count)] = {f: v[i] for i, f in enumerate(G.COMPASS) if v[i]}
    return out

# TAXATION IS None AND THAT IS NOT "nothing" SPELLED DIFFERENTLY. A duty with no resource gets no
# FRAME either, which is a different drawing from an empty frame -- an empty frame says "a resource
# belongs here and is missing", and what is true of Taxation is that none belongs. `None` is the
# only value the template tests, so this is the one place the distinction is made.


def deal_of(rec: dict, where: str) -> dict:
    """One recording's deal: which duty stands on each face, and which counter the face carries.

    READ, NOT DERIVED. `duty_tiles` is written straight out of the engine's view payload by
    ui/board_v2/sow/capture_sow_offers.py, so this reshapes it into two lookups and checks that
    it is a deal the engine could have dealt -- it does not decide anything.

    WHAT IS CHECKED IS WHAT A DRAWING WOULD GET WRONG SILENTLY. A missing face leaves a tile with
    no duty on it; a duty named twice leaves another tile empty and no exception anywhere; a
    counter that is not one of the four has no picture and draws an empty frame, which on this
    board MEANS "a resource belongs here and is missing" rather than "none belongs". So each is
    refused by name here instead of arriving as a hole in the board.

    AND EXACTLY ONE FACE CARRIES NO COUNTER, WHICH IS TAXATION'S. The engine deals seven counters
    to the seven positions that are not Taxation's, so a deal with two empty tiles or with an
    empty tile that is not Taxation's did not come from a setup -- and the board would draw it
    without complaint, because a tile with no counter is a shape it already knows how to draw.
    """
    tiles = rec.get("duty_tiles")
    if not isinstance(tiles, list):
        raise SystemExit("%s has no duty_tiles, so nothing says which duty is on which tile. "
                         "Re-record it: an old recording predates the deal being written down."
                         % where)
    duty, tithe = {}, {}
    for t in tiles:
        face = t.get("position_name")
        if face not in G.COMPASS:
            raise SystemExit("%s puts a duty tile on %r, which is not one of the eight faces"
                             % (where, face))
        if face in duty:
            raise SystemExit("%s names the %s tile twice" % (where, face))
        if t.get("duty") not in {s for s, _n, _d in G.DUTIES}:
            raise SystemExit("%s puts %r on the %s tile, which is not one of this board's duties"
                             % (where, t.get("duty"), face))
        key = t.get("tithe")
        if key is not None and key not in TITHE_KEYS:
            raise SystemExit("%s puts %r on the %s tile, which is not one of %s"
                             % (where, key, face, ", ".join(TITHE_KEYS)))
        duty[face] = t["duty"]
        tithe[face] = key
    missing = [f for f in G.COMPASS if f not in duty]
    if missing:
        raise SystemExit("%s leaves %s with no duty tile" % (where, ", ".join(missing)))
    twice = sorted({s for s in duty.values() if list(duty.values()).count(s) > 1})
    if twice:
        raise SystemExit("%s deals %s to more than one tile, so another tile has none"
                         % (where, ", ".join(twice)))
    empty = [f for f in G.COMPASS if tithe[f] is None]
    if len(empty) != 1:
        raise SystemExit("%s leaves %d tiles without a tithe counter and a setup leaves exactly "
                         "one: %s" % (where, len(empty), ", ".join(empty) or "none"))
    if duty[empty[0]] != "taxation":
        raise SystemExit("%s leaves the %s tile without a counter and %s is standing on it; the "
                         "engine deals its seven counters to the seven tiles that are not "
                         "Taxation's" % (where, empty[0], duty[empty[0]]))
    return {"duty": duty, "tithe": tithe}


# WHERE A RESOURCE'S NAME COMES FROM, which is a file and not this one.
#
# THE BOARD'S OWN RULE, stated where the controls are drawn: the wording comes from data, like
# every other string the board prints -- a labels object typed into the tool is one file
# restating another. tools/ui_debug/duty_wheel_layout.json already names all four, and
# ui/render/gen_board.py already reads that file, so this is a second reader of an existing
# source rather than a new dependency.
#
# AND IT IS NOT FATAL. A missing file or a missing key falls back to the key with a capital on
# it and SAYS SO in the build notes -- the same bargain every other missing thing on this board
# strikes. A build that refused over a caption would be refusing the wrong thing.
WHEEL_LAYOUT = assets.ROOT / "tools" / "ui_debug" / "duty_wheel_layout.json"


def tithe_names() -> tuple[dict, list]:
    """What to call each resource on screen, read from the wheel layout."""
    notes: list = []
    out = {k: k.capitalize() for k in TITHE_KEYS}
    try:
        said = json.loads(WHEEL_LAYOUT.read_text(encoding="utf-8")).get("tithe_icons", {})
    except Exception as why:
        return out, ["%s is unreadable (%s), so the resources are named after their keys"
                     % (WHEEL_LAYOUT.name, why)]
    missing = []
    for key in TITHE_KEYS:
        label = (said.get(key) or {}).get("label")
        if label:
            out[key] = label
        else:
            missing.append(key)
    if missing:
        notes.append("no label in %s for %s, so %s named after the key"
                     % (WHEEL_LAYOUT.name, ", ".join(missing),
                        "it is" if len(missing) == 1 else "they are"))
    return out, notes


def bundled_tithe() -> tuple[dict, list]:
    """The three resource cuts, inlined at twice the size the board draws them.

    v1's bundled_controls() ONE ROOT OVER, and it is a separate function rather than a call
    because v1 has no tithe frame to bundle for: adding the resources to v1's bundler would put
    22 KB of picture into a page that draws none of it. What IS shared is everything that makes
    the rule a rule -- `_inline`, `image_suffixes`, the record, the newest-version walk -- so the
    two cannot disagree about what gating an image means.

    THE RECORD GATES THESE TOO. A cut with no attribution entry is left out and NAMED rather than
    guessed into a frame, which is the rule every other picture on this board is held to.

    NEWEST VERSION WINS: `resource_<key>_icon_vNN.webp`, highest NN, so replacing a resource is
    adding a file rather than overwriting one and orphaning its sha256.

    A MISSING RESOURCE IS SAID OUT LOUD AND THE BOARD STILL DRAWS. The frame appears with nothing
    in it, which is visibly unfinished -- unlike a frame silently not drawn, which is
    indistinguishable from Taxation, the one duty whose empty right-hand side is correct.
    """
    notes: list = []
    out: dict = {}
    if not TITHE_DIR.is_dir():
        return out, ["no tokens/resources/icons/ at %s, so the tithe frames draw empty"
                     % TITHE_DIR]
    rec = {}
    if assets.ATTRIB_FILE.is_file():
        rec = json.loads(assets.ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = assets.image_suffixes()
    for key in TITHE_KEYS:
        found = sorted(f for f in TITHE_DIR.glob("resource_%s_icon_v*" % key)
                       if f.is_file() and f.suffix.lower() in want)
        if not found:
            notes.append("no cut for the %s resource, so its frame draws empty" % key)
            continue
        f = found[-1]
        rel = "tokens/resources/icons/%s" % f.name
        if rel not in rec:
            notes.append("%s: no attribution entry, left out" % rel)
            continue
        out["tithe:%s" % key] = assets._inline(f, (G.MARK * 2, G.MARK * 2), "PNG")
    return out, notes


# WHERE THE MERCHANT LIVES, and the size it is carried at. A root of its own beside the acolytes
# and the resources, because it is a third kind of thing: not a figure a player owns and not a
# resource a tile hands out, but a marker standing on the line between them.
MERCHANT_DIR = assets.BOARD / "tokens" / "markers"
# TWICE THE WIDEST THE BOARD EVER DRAWS IT, WHICH THE TRADE SLIDER DECIDES AND NOT THE LINE. The
# marker stands a duty mark tall -- 50 -- so at the drawing's aspect it is about 34 wide, and the
# slider doubles that at its top end. 192 keeps better than two-to-one even there, and costs
# 40 KB against the 290 KB the filed cut weighs at full size.
MERCHANT_PX = 192


def bundled_cold_art() -> tuple[dict, list]:
    """The Cold Slate twin of each action picture, inlined beside it.

    TWO PICTURES, ONE STACK, AND NO THIRD STATE TO DRAW. The card shows the cold picture at rest
    and crossfades the colour one over it -- nothing on hover, part-way, full colour when chosen.
    The alternative was a filter on the single colour picture, and it was rejected on what the
    filter can reach: CSS has saturate, hue-rotate and brightness, and the grade this board wants
    is a luminance-to-palette lookup that none of them can express. A picture that cannot be
    described is a picture that has to be shipped.

    THEY CROSSFADE CLEANLY BECAUSE THE GRADE IS PER-PIXEL AND DEPENDS ONLY ON LUMINANCE. Nothing
    is resized, warped or regenerated between the two files, so every pixel of the cold one sits
    exactly over its colour original and the blend at any opacity is the blend of one picture
    with itself. tools/duty_art/pilgrim_slate_batch.py is the transform and the records under
    cold/ name it; a guard re-runs it on a pair rather than taking that on trust.

    `cold/` IS A NON-SLOT FOLDER, which is what keeps this honest. v1's bundled_art walks a duty
    deep and takes the LAST file per slot by path; `.../gain_coins/cold/..._cold_v01.png` sorts
    after `.../gain_coins/clerical_gain_coins_right_v07.png`, so without the skip the cold twin
    would quietly become the card art and the board would open grey. The folder is listed in
    attribution.json's nonSlotFolders, with the seals and the masters, for exactly that reason.

    A MISSING TWIN IS A NOTE, NOT A FAILURE, and it is the same rule every other picture here is
    held to. The board draws the colour card alone and says which action has no cold layer --
    because a card that silently never goes grey is indistinguishable from a card whose hover is
    broken, and those want different fixes.
    """
    return _twins("cold", "cold")


def _twins(folder_name: str, key_prefix: str) -> tuple[dict, list]:
    """The newest graded twin under one named folder of every action, keyed for the page.

    ONE WALK FOR BOTH GRADES. The Cold Slate layer and the Charcoal one differ in exactly two
    strings -- which folder they live in and what the page calls them -- and everything else about
    finding them is the same walk, the same attribution gate and the same inlining. Written twice
    it would be two walks to keep in step, and the second one would be the one that fell behind.
    """
    notes: list = []
    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        return {}, ["Pillow is not installed, so no %s layer is built in" % folder_name]
    if not assets.ART_DIR.is_dir():
        return {}, ["no duty_actions/ folder at %s, so no %s layer" % (assets.ART_DIR, folder_name)]
    rec = {}
    if assets.ATTRIB_FILE.is_file():
        rec = json.loads(assets.ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = set(assets.image_suffixes())
    side_to_slot = {"left": "actionA", "right": "actionB"}
    out: dict = {}
    for slug, _name, _deg in G.DUTIES:
        duty = assets.ART_DIR / slug
        if not duty.is_dir():
            continue
        for action in sorted(p for p in duty.iterdir() if p.is_dir()):
            folder = action / folder_name
            if not folder.is_dir():
                continue
            found = sorted(f for f in folder.iterdir()
                           if f.is_file() and f.suffix.lower() in want)
            if not found:
                continue
            f = found[-1]                       # sorted ascending, so _v02 beats _v01
            rel = f.relative_to(assets.BOARD).as_posix()
            if rel not in rec:
                notes.append("%s: no attribution entry, left out" % rel)
                continue
            side = rec[rel].get("slot")
            if side not in side_to_slot:
                side = "left" if "_left" in f.name else ("right" if "_right" in f.name else None)
            if side not in side_to_slot:
                notes.append("%s: no slot recorded, left out" % rel)
                continue
            out["%s:%s:%s" % (key_prefix, slug, side_to_slot[side])] = assets._inline(
                f, (G.ART_W * assets.ART_SCALE, G.ART_H * assets.ART_SCALE))
    return out, notes


def bundled_charcoal_art() -> tuple[dict, list]:
    """The Charcoal twin of each action picture: what a duty you may not take looks like.

    A THIRD PICTURE, AND THE REASON THERE ARE THREE. The card already held two -- Cold Slate at
    rest with the colour one crossfading over it -- and both of them describe a duty THIS SEAT MAY
    ACT ON. A tile with none of your people on it could not be selected at all, so its two
    pictures could not be looked at for the whole turn; that is what this layer is for. Charcoal
    is out of reach, Cold Slate is reachable and unchosen, colour is chosen.

    NEUTRAL RATHER THAN BLUE, WHICH IS THE WHOLE OF THE DISTINCTION. The Cold Slate grade runs
    luminance through a blue-grey palette; the charcoal grade runs it through that same palette
    collapsed to one neutral ramp -- the stops' own luminance -- at a slightly brighter gamma. So
    the two are the same curve with the colour taken out, which is what keeps them reading as one
    family of states rather than two unrelated treatments.

    THEY STACK EXACTLY, for the same reason the other pair does: the grade is per-pixel and
    depends only on luminance, so nothing is resized, warped or regenerated and every pixel sits
    over its colour original. tools/duty_art/pilgrim_charcoal_batch.py is the transform and the
    records under charcoal/ name it; a guard re-runs it on every pair rather than taking it on
    trust.

    `charcoal/` IS A NON-SLOT FOLDER, listed with `cold/` in attribution.json for the reason that
    list exists: v1's bundled_art walks a duty deep and takes the LAST file per slot by path, and
    `.../charcoal/..._charcoal_v01.png` sorts before the colour file rather than after it -- which
    is luck, not safety, and the next folder named after the letter z would not be so lucky.

    A MISSING TWIN IS A NOTE, NOT A FAILURE. The card falls back to the cold layer, which is the
    state it had before this existed.
    """
    return _twins("charcoal", "ineligible")


def widest_note(shapes: dict) -> list:
    """Say out loud when one drawing is costing every other one height.

    THE LINE SIZES ITS BAND FROM THE WIDEST DRAWING ON THE BOARD, which is right -- the slots are
    one width at one pitch, and sizing from anything narrower would squash whatever exceeded it.
    The cost is that it is a MAXIMUM over twenty-one icons, so a single wide outlier pulls all of
    them down and does it silently: nothing errors, nothing is clipped, every icon is simply
    smaller than the slider claims and there is no line anywhere saying why.

    THAT IS NOT HYPOTHETICAL. The fourteen marks delivered on 2026-11-28 were square to within
    2% except Construct Road, which came in at 1.556:1 -- a road receding across its frame rather
    than a centred emblem. The band fell from a possible 50 to 36.2 and every icon on the board
    lost 28% of its height, which was noticed by eye after the rebuild rather than read off the
    build. This note is what that cost.

    IT IS A NOTE AND NOT A FAILURE, because a wide drawing is a legitimate thing to want: the
    build says what it costs and the project owner decides. The threshold is 1.25 against the
    median, which is loose enough that a set drawn to one proportion never trips it.
    """
    if not shapes:
        return []
    marks = {k: v for k, v in shapes.items() if v}
    if len(marks) < 4:
        return []
    vals = sorted(marks.values())
    mid = vals[len(vals) // 2]
    key, wide = max(marks.items(), key=lambda kv: kv[1])
    if mid <= 0 or wide < mid * 1.25:
        return []
    return ["%s is %.3f:1 against the set's median %.3f, and the duty line sizes every icon from "
            "the widest one -- so this single drawing is holding all of them to %.0f%% of the "
            "height they could have. Narrow it or accept the cost."
            % (key, wide, mid, 100.0 * mid / wide)]


def bundled_merchant() -> tuple[dict, list]:
    """The merchant marker, inlined, with the aspect it was drawn at.

    THE SHAPE TRAVELS WITH THE PICTURE. The page places this marker by its WIDTH -- whatever the
    line between the frame and the resource can spare -- and works the height out from this
    number, so a redrawn merchant at another aspect would be stretched to a shape nobody drew.
    Measured off the file being inlined rather than written down, because a constant and a file
    are two places for one fact and only one of them gets updated.

    NO PICTURE IS NOT AN ERROR. The board draws the rest of the line and says so in the notes,
    which is the rule every other picture here is held to: a marker silently absent is
    indistinguishable from a marker the layout refused for want of room, and those are different
    states with different cures.
    """
    notes: list = []
    try:
        from PIL import Image
    except ImportError:
        return {"h": 1.0, "src": ""}, ["Pillow is not installed, so the merchant is left out"]
    if not MERCHANT_DIR.is_dir():
        return {"h": 1.0, "src": ""}, ["no tokens/markers/ at %s, so no merchant is drawn"
                                       % MERCHANT_DIR]
    rec = {}
    if assets.ATTRIB_FILE.is_file():
        rec = json.loads(assets.ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = assets.image_suffixes()
    found = sorted(f for f in MERCHANT_DIR.glob("merchant_marker_v*")
                   if f.is_file() and f.suffix.lower() in want)
    if not found:
        return {"h": 1.0, "src": ""}, ["no merchant marker under %s, so none is drawn"
                                       % MERCHANT_DIR]
    f = found[-1]
    rel = "tokens/markers/%s" % f.name
    if rel not in rec:
        return {"h": 1.0, "src": ""}, ["%s: no attribution entry, left out" % rel]
    with Image.open(f) as im:
        w, h = im.size
    aspect = h / w
    return ({"h": round(aspect, 4),
             "src": assets._inline(f, (MERCHANT_PX, round(MERCHANT_PX * aspect)), "PNG")}, notes)


# WHERE THE TWO WHEELS SIT IN THE TRIMMED MARKER'S OWN PIXELS, and the radius they turn on.
#
# IT IS A CONSTANT BESIDE A DRAWING, WHICH IS TWO PLACES FOR ONE FACT -- so this build does not
# trust it. bundled_merchant_layers() composes the shipped layers at these numbers and compares
# what comes out to the shipped marker. A redrawn wagon whose wheels moved therefore cannot
# quietly draw its axles somewhere the drawing does not have axles: it misses the comparison and
# the build says so. The alternative was finding the wheels in the picture at build time, which
# is a correlation search that answers confidently on a drawing with no wheels in it at all.
MERCHANT_PIVOTS = {"rear": (283, 811), "front": (776, 811), "radius": 201}

# HOW FAR THE RE-COMPOSED LAYERS MAY SIT FROM THE MARKER, per channel.
#
# NOT ZERO, AND NOT A SHRUG, AND THE GAP IT SITS IN WAS MEASURED RATHER THAN GUESSED. The layers
# and the marker came out of two passes of one renderer and differ by rounding: as filed, the
# worst channel over the visible image is 4. Every way of getting the wheels wrong that was tried
# -- moving them one, two or three pixels right, one pixel down, or drawing them two pixels wider
# -- lands at the full 255, because a spoke that has moved at all is amber where the marker is
# transparent. So anything from 4 to 254 separates the two cases exactly as well, and 16 is taken
# for the headroom: a re-encode that shifts rounding by a level or two must not turn the wagon off.
MERCHANT_COMPOSE_TOL = 16


def newest_recorded(prefix: str) -> tuple:
    """The highest-numbered marker file with that prefix that attribution.json knows about.

    THE FILE AND THE RECORD ARE ONE GATE AND NOT TWO. Every picture on this board is found by
    walking the tree and then refused unless it is filed, and a layer is no different: a drawing
    that arrived without provenance is a drawing nobody can say the licence of, and it is better
    to draw no wagon than to ship one of those.
    """
    import json as _json
    if not MERCHANT_DIR.is_dir():
        return None, "no tokens/markers/ at %s" % MERCHANT_DIR
    rec = {}
    if assets.ATTRIB_FILE.is_file():
        rec = _json.loads(assets.ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = assets.image_suffixes()
    found = sorted(f for f in MERCHANT_DIR.glob(prefix + "_v*")
                   if f.is_file() and f.suffix.lower() in want)
    if not found:
        return None, "no %s under %s" % (prefix, MERCHANT_DIR)
    f = found[-1]
    rel = "tokens/markers/%s" % f.name
    if rel not in rec:
        return None, "%s: no attribution entry" % rel
    return f, None


def bundled_canvases() -> tuple[list, list]:
    """The canvases the module has to sit inside, from the tool that owns the question.

    NOT COPIED, AND NOT COMPUTED HERE EITHER. ui/render/gen_game_view.py owns the canvas sizes
    and ui/board_v2/canvas_check/ owns which of them this project measures against; this asks the
    second, which asks the first. Three integers written down here would be three integers to
    keep in step with a page nobody opens every week.

    A MISSING TOOL IS A BOARD WITHOUT THE CHECK, NOT A BUILD THAT REFUSES. The canvas_check page
    is a measuring instrument and rightly will not write itself without its numbers; this is the
    board, and the check is one thing on it. The note says so out loud, which is the rule every
    other absent picture on this page is held to.
    """
    import importlib.util                              # noqa: PLC0415 - deliberately late
    f = assets.BOARD / "canvas_check" / "generate_canvas_check.py"
    if not f.is_file():
        return [], ["no canvas_check tool at %s, so the board carries no canvas check" % f]
    try:
        spec = importlib.util.spec_from_file_location("_canvas_check_tool", f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cans = mod.canvases()
    except BaseException as exc:                       # noqa: BLE001 - the message is the point
        return [], ["the canvas check tool cannot name its canvases (%s), so the board carries "
                    "no canvas check" % exc]
    if not cans:
        return [], ["the canvas check tool named no canvases, so the board carries none"]
    short = ", ".join("%d x %d" % (k["w"], k["h"]) for k in cans)
    # KEYS 2 AND UP, because the first canvas is the one the game is played on and needs no key
    # to reach -- it is where the board already stands. 1 was 1600 and has gone with it.
    return cans, ["the game is played on %d x %d; canvas check on keys 2-%d in full screen: %s"
                  % (cans[0]["w"], cans[0]["h"], len(cans) + 1, short)]


def bundled_merchant_layers() -> tuple[dict, list]:
    """The moving wagon -- its bed, one wheel, and where the wheels go -- or nothing at all.

    A WAGON THAT MOVES CANNOT BE ONE DRAWING. At rest the Merchant is a single picture and this
    board has drawn it that way since it left the line. Leaving a tile, two things happen at
    once that one picture cannot do: the wheels turn, and the bed leans back on its axles under
    the pull while those wheels stay flat on the ground. Both need the bed and the wheels to be
    separate drawings that the page can move against each other.

    ONE WHEEL, DRAWN TWICE. The two the drawing was split into were byte-identical, so the tree
    keeps one. It is trimmed to its own disc, which is what lets the page rotate it: a disc
    centred in its file turns about its axle wherever it is put, and a disc with a margin down
    one side turns about a point that is not its axle.

    EVERYTHING IS A FRACTION OF THE MARKER'S BOX. The page already knows how wide it is drawing
    the Merchant -- merchantTileBox works it out from the frame and the trade slider -- and
    nothing here may assume a size it has not been told. So the geometry leaves as proportions
    and the page multiplies by whatever box it ends up with, which is also what makes the trade
    slider move the wheels with the wagon instead of off it.

    NO LAYERS IS NOT AN ERROR, exactly as no merchant is not one. The board draws the resting
    marker and says in the notes that nothing will move; a departure with no drawings to do it
    with is a move that happens instantly, which is where this board was last week.
    """
    notes: list = []
    try:
        from PIL import Image
    except ImportError:
        return {}, ["Pillow is not installed, so the merchant cannot move"]
    marker, why0 = newest_recorded("merchant_marker")
    body, why1 = newest_recorded("merchant_wagon_body")
    wheel, why2 = newest_recorded("merchant_wagon_wheel")
    for why in (why0, why1, why2):
        if why:
            return {}, ["%s, so the merchant moves without turning a wheel" % why]

    with Image.open(marker) as im:
        mw, mh = im.size
        mk = im.convert("RGBA")
    with Image.open(body) as im:
        bw, bh = im.size
        bd = im.convert("RGBA")
    with Image.open(wheel) as im:
        ww, wh = im.size
        wl = im.convert("RGBA")

    r = MERCHANT_PIVOTS["radius"]
    if ww != wh or ww != 2 * r:
        return {}, ["%s is %d x %d and the pivots call it %d across, so the wheel would turn "
                    "about a point that is not its axle; no moving wagon is drawn"
                    % (wheel.name, ww, wh, 2 * r)]

    # THE PIVOTS, CHECKED AGAINST THE DRAWING THEY DESCRIBE. See MERCHANT_PIVOTS.
    comp = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
    for key in ("rear", "front"):
        cx, cy = MERCHANT_PIVOTS[key]
        comp.alpha_composite(wl, (cx - r, cy - r))
    comp.alpha_composite(bd)
    from PIL import ImageChops
    # COMPARED WHERE IT CAN BE SEEN, AND NOT CHANNEL BY CHANNEL OVER THE WHOLE CANVAS. These
    # files are encoded with exact=True, so the colour UNDER a transparent pixel is the master's
    # own and survives the round trip -- while a canvas made here has black under its transparent
    # pixels. A raw four-channel difference is therefore 255 everywhere the wagon ISN'T, which
    # says nothing at all about whether the wheels are where the pivots claim. So both are laid
    # over one opaque ground and compared there, and their alpha channels are compared on their
    # own: the first catches a wheel in the wrong place, the second catches a matte that changed
    # without changing a colour.
    ground = Image.new("RGBA", (mw, mh), (128, 128, 128, 255))
    seen = ImageChops.difference(Image.alpha_composite(ground, comp),
                                 Image.alpha_composite(ground, mk))
    worst = max([b.getextrema()[1] for b in seen.split()[:3]]
                + [ImageChops.difference(comp.getchannel("A"),
                                         mk.getchannel("A")).getextrema()[1]])
    if worst > MERCHANT_COMPOSE_TOL:
        return {}, ["%s and %s composed at MERCHANT_PIVOTS miss %s by %d levels, over a "
                    "tolerance of %d -- the layers and the marker are not the same drawing any "
                    "more, so no moving wagon is drawn"
                    % (body.name, wheel.name, marker.name, worst, MERCHANT_COMPOSE_TOL)]
    notes.append("merchant layers: %s + %s compose to %s within %d of %d levels"
                 % (body.name, wheel.name, marker.name, worst, MERCHANT_COMPOSE_TOL))

    side = round(MERCHANT_PX * 2 * r / mw)
    return ({"body": assets._inline(body, (MERCHANT_PX, round(MERCHANT_PX * bh / bw)), "PNG"),
             "wheel": assets._inline(wheel, (side, side), "PNG"),
             # the bed is flush with the marker's own left and top and exactly its width
             "bodyH": round(bh / mh, 6),
             "wheelW": round(2 * r / mw, 6), "wheelH": round(2 * r / mh, 6),
             "rearL": round((MERCHANT_PIVOTS["rear"][0] - r) / mw, 6),
             "frontL": round((MERCHANT_PIVOTS["front"][0] - r) / mw, 6),
             "wheelT": round((MERCHANT_PIVOTS["rear"][1] - r) / mh, 6),
             # and the radius, as a fraction of the box, because the page turns the wheels by
             # the distance travelled divided by it and must not be told that number twice
             "radius": round(r / mw, 6)}, notes)


# HOW MUCH OF A SLOT A TRIMMED ICON FILLS, and it is 1 rather than a margin of taste. The slot
# already carries `GEO.marks.pad` of ground on every side -- that is what the frame's padding is
# -- so an icon that stopped short of its own box would be keeping two margins, one of them
# invisible and unnameable.
INK_FILL = 1.0

# AND ONE MARK THAT HAD TO BE TOLD TO BE SMALLER, which is a judgement and is written down as one.
#
# Every control is fitted to the same square and the restart still read as the largest thing in
# the column: it is a closed ring that fills its box in every direction, where the map, the hire
# and the confirm are open drawings whose edges reach the box at a few points and leave air
# everywhere else. Same box, same measured fit, visibly bigger object. Ink coverage says the same
# thing from the other side -- the restart inks 39.7% of its box against the confirm's 23.2% --
# but coverage alone is not the rule either, because the map inks 40.4% and looks right.
#
# 0.88 BY EYE, AGAINST THE COLUMN RATHER THAN ALONE. The four marks were rendered together at the
# size the board draws them, at 1.00, 0.92, 0.88 and 0.82; at 0.88 the restart's ring and the
# confirm's ring below it read as the same circle. It is a per-drawing optical correction, so it
# belongs to the drawing rather than to the layout, and it is the only one -- a second entry here
# should make somebody ask whether the column's size is wrong instead.
OPTICAL = {"control:redo_phase": 0.88, "control:redo_turn": 0.88}


def fitted_to_ink(images: dict, box: int) -> tuple[dict, dict, list]:
    """The same pictures, cropped to what is drawn in them and fitted to a square box.

    WHY THE BOARD CANNOT JUST CENTRE THEM. Every icon on the duty line is drawn inside a square
    that is mostly empty -- the ink runs from 28 x 97 for the wheat stalk to 100 x 77 for the
    stone block in a 100 square -- and it is not centred IN that square either: give_alms B
    carries 3% of canvas above its drawing and 12% below. `object-fit: contain` then honours the
    canvas, not the drawing, so two icons side by side in identical 50-pixel boxes sit at
    different heights and read as different sizes. On a line four objects long that is the first
    thing the eye finds.

    SO THE CANVAS IS TAKEN OFF HERE, at build time, and the files on disk are untouched. The
    alternative is re-cutting fourteen assets to make a layout decision, which would mean
    fourteen new versions and fourteen new records saying nothing about provenance -- and the
    next board that wanted them framed differently would have to do it again.

    CROPPED AT ALPHA 8 for the reason the merchant marker is: a drawing generated on
    transparency carries a halo of almost-nothing pixels, sometimes to the canvas edge, and
    PIL's getbbox() counts every one of them. That mistake cost this board a marker that floated
    above its own line.

    AND THE ASPECT IS KEPT. The box is square and the ink is not, so the fit is by the longer
    side; what comes back is the drawing at its own shape, which the page then centres.
    """
    notes: list = []
    try:
        from PIL import Image
    except ImportError:                                           # pragma: no cover
        return images, {}, ["Pillow is not installed, so the icons keep their own canvas"]
    import base64
    import io

    import numpy as np

    out, shape = {}, {}
    for key, uri in images.items():
        if not isinstance(uri, str) or not uri.startswith("data:image/"):
            out[key] = uri
            continue
        im = Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))).convert("RGBA")
        ys, xs = np.where(np.asarray(im)[:, :, 3] > 8)
        if not len(xs):
            notes.append("%s has nothing drawn in it, so it is left as it is" % key)
            out[key] = uri
            continue
        ink = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
        side = max(ink.width, ink.height)
        w = max(1, round(box * INK_FILL * ink.width / side))
        h = max(1, round(box * INK_FILL * ink.height / side))
        buf = io.BytesIO()
        ink.resize((w, h), Image.LANCZOS).save(buf, "PNG", optimize=True)
        out[key] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        # AND THE SHAPE GOES WITH IT, because the board lays this line out by what is DRAWN. A
        # row of identical boxes with different drawings centred in them has even boxes and
        # uneven spaces, which is what the eye reads: a wide block of stone fills its box and
        # nearly touches its neighbour while a wheat stalk floats in the middle of its own with
        # air on both sides. The page spaces the drawings instead, so it needs each one's aspect
        # -- measured here, off the same crop, rather than guessed from the file.
        shape[key] = round(ink.width / ink.height, 4)
    return out, shape, notes


def open_offsets() -> dict:
    """Where in the loop each FACE starts, clockwise from north.

    The rule and its arithmetic in four lines: alternate the two steps round the ring. The total
    is what makes it a ring rather than a list -- see check_open_loop.

    BY FACE, FOR THE REASON dummy_seed() IS. This is a sweep round the ring and the sweep is a
    property of the ring: the smoke should open at north first whatever duty was dealt there.
    Keyed by duty it rode on geometry's duty order being clock order, and a dealt board would
    have sent the sweep round in whatever order the duties happened to land in -- visible as a
    stagger that no longer travels, which is the kind of fault nobody reports because the board
    still looks busy.
    """
    out, t = {}, 0
    for i, face in enumerate(G.COMPASS):
        out[face] = t
        t += OPEN_STEPS[i % len(OPEN_STEPS)]
    return out


def open_span() -> int:
    """What the eight steps add up to, which has to be the length of the clip."""
    return sum(OPEN_STEPS[i % len(OPEN_STEPS)] for i in range(len(G.COMPASS)))


def city_offset() -> int:
    """Where in the loop the City starts, which the ring cannot answer for.

    THE CITY IS NOT ON THE RING, so it has no clock angle and no place in the alternating walk
    that gives the eight duties theirs. It still needs an offset, and it must not be any of
    theirs: two tiles on the same frame is the one thing the stagger exists to prevent, and the
    City is the largest rectangle with the most figures in it, so a coincidence there is the most
    visible one available.

    THE SMALLEST SECOND THE RING LEAVES FREE. Alternating +1 and +2 uses 0, 1, 3, 4, 6, 7, 9 and
    10, and skips 2, 5, 8 and 11; the City takes the first of those. Derived rather than chosen,
    so changing OPEN_STEPS moves the City with the ring instead of silently landing it on top of
    a duty -- and if a future ring ever used every second, this says so rather than guessing.
    """
    used = set(open_offsets().values())
    for t in range(open_span()):
        if t not in used:
            return t
    raise SystemExit(
        "the ring uses every second of its %d s loop, so the City has nowhere to start that is "
        "not already a duty's. Either the loop is longer or OPEN_STEPS is wrong." % open_span())


def _mp4_seconds(path: pathlib.Path) -> float | None:
    """The duration an .mp4 declares, read out of its own header.

    WHY THIS IS HERE AND NOT TAKEN ON TRUST. The stagger divides a twelve-second loop, and a clip
    that is not twelve seconds turns that from an arrangement into a collision -- two tiles on the
    same frame, which is the one thing the stagger exists to prevent. The file is the only place
    that fact lives, so this asks it rather than believing a constant.

    `mvhd` inside `moov`, which is the one box every mp4 has and the only one needed: a 32-bit
    timescale and a duration in those units (64-bit in version 1). No decoder, no dependency, and
    a file this cannot parse returns None rather than guessing -- the caller says so out loud.
    """
    try:
        data = path.read_bytes()
    except OSError:
        return None

    def walk(buf: bytes, want: bytes):
        i = 0
        while i + 8 <= len(buf):
            size = int.from_bytes(buf[i:i + 4], "big")
            kind = buf[i + 4:i + 8]
            if size == 1:                      # 64-bit extended size
                size = int.from_bytes(buf[i + 8:i + 16], "big")
                body = buf[i + 16:i + size]
            else:
                body = buf[i + 8:i + size]
            if size < 8:
                return None
            if kind == want:
                return body
            if kind in (b"moov", b"trak", b"mdia"):
                got = walk(body, want)
                if got is not None:
                    return got
            i += size
        return None

    mvhd = walk(data, b"mvhd")
    if not mvhd or len(mvhd) < 4:
        return None
    version = mvhd[0]
    try:
        if version == 1:
            scale = int.from_bytes(mvhd[20:24], "big")
            dur = int.from_bytes(mvhd[24:32], "big")
        else:
            scale = int.from_bytes(mvhd[12:16], "big")
            dur = int.from_bytes(mvhd[16:20], "big")
    except (IndexError, ValueError):
        return None
    return dur / scale if scale else None


def bundled_films() -> tuple[dict, list]:
    """One clip per phase, with the stagger they all share.

    WAS bundled_open() AND BUNDLED ONE. It became a map the moment Sowing got a film of its own,
    and the shape changed rather than a second near-copy being written: two bundlers would be two
    places to forget the record gate, the length check or the no-re-encode rule, and all three
    are the point of this function rather than decoration on it.

    THE RECORD GATES EACH ONE, exactly as it gates every picture on this board: a clip with no
    attribution entry is left out and NAMED rather than shipped. A phase whose clip is refused
    simply has none, and the page draws nothing for it -- which is the same state `ready` is in
    by having no entry here at all.

    NEWEST VERSION WINS -- `<stem>_vNN.mp4`, highest NN -- so replacing an effect is adding a
    file beside the old one rather than overwriting it and orphaning its sha256.

    INLINED RATHER THAN SERVED, which is bundled_sfx's decision and for its reasons: the page is
    opened off disk and saved with a button, and an effect living in generated/ would be a second
    file to carry. The two together cost about 250 KB of a 3 MB page.

    AND NOTHING IS RE-ENCODED ON THE WAY IN. These are each file's own bytes, base64 and no more:
    the loops were authored at 48 fps and re-encoding is the one thing that would quietly cost it.
    """
    notes: list = []
    span = open_span()
    # THE CITY TRAVELS IN THE SAME TABLE the duties do, so the page asks for a start time by
    # slug and does not care which kind of place it is holding.
    offsets = dict(open_offsets())
    offsets[CITY_SLUG] = city_offset()
    out = {"loop": float(span), "offsets": offsets, "byPhase": {},
           "city": [p for p in FILM_CITY if p in FILM_STEMS]}

    if not OPEN_DIR.is_dir():
        return out, ["no effects/ at %s, so no tile is lit in any phase" % OPEN_DIR]

    rec = {}
    if assets.ATTRIB_FILE.is_file():
        rec = json.loads(assets.ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})

    for phase, stem in FILM_STEMS.items():
        found = sorted(f for f in OPEN_DIR.glob("%s_v*.mp4" % stem) if f.is_file())
        if not found:
            notes.append("no %s_vNN.mp4 in effects/, so nothing is lit in %s" % (stem, phase))
            continue
        f = found[-1]
        rel = "effects/%s" % f.name
        if rel not in rec:
            notes.append("%s: no attribution entry, left out" % rel)
            continue

        seconds = _mp4_seconds(f)
        if seconds is None:
            notes.append("%s: no duration in its header, so the %d s stagger is unchecked"
                         % (rel, span))
        elif abs(seconds - span) > 0.05:
            # NOT A WARNING. The stagger would put two tiles on the same frame, which is the
            # whole thing it exists to avoid, and a board that says so in a build note nobody
            # reads is a board that ships it. Every film is held to the same loop, because they
            # share one set of offsets and one clock: a clip of some other length would be in
            # step with the others for one cycle and adrift from then on.
            raise SystemExit(
                "%s is %.3f s and the stagger closes a %d s loop, so two duties would run in "
                "step. Either the clip or OPEN_STEPS is wrong." % (rel, seconds, span))
        else:
            # THE STAGGER IS PRINTED BY THE SUMMARY, not here. This says what each clip IS, which
            # the summary cannot: that a file was found, that its own header agrees with the loop
            # the stagger closes, and what it costs the page.
            notes.append("%s: %s, %.3f s, %d KB, inlined"
                         % (phase, rel, seconds, len(f.read_bytes()) // 1024))
        out["byPhase"][phase] = ("data:video/mp4;base64,"
                                 + base64.b64encode(f.read_bytes()).decode("ascii"))
    return out, notes



def bundled_orbit() -> tuple[str, list]:
    """The in-effect card's stylesheet, with its one picture inlined into it.

    A STYLESHEET RATHER THAN AN IMAGE, which is why this returns text and not a data URI. The
    effect is 192 frames of a shared sheet and 192 keyframes that step through it; the sheet
    alone draws nothing and the keyframes alone point at nothing. They were delivered together
    and they travel together.

    SHIPPED AS DELIVERED, EXCEPT FOR THE URL. The stylesheet expects to be served beside its
    webp. This board serves nothing -- it is one file, opened off disk and saved with a button,
    which is bundled_sfx's decision and the reason every other picture here is inlined too -- so
    the single `url(...)` is replaced by the sheet's own bytes and the rest is untouched. Not
    reformatted, not minified, not re-indented: a stylesheet this board edited is a stylesheet
    that has to be re-merged by hand the next time the pack is re-rendered.

    THE RECORD GATES THE SHEET, exactly as it gates every picture on this board: no attribution
    entry, no iron, and the build says so rather than shipping it.

    AND THE SUBSTITUTION IS CHECKED RATHER THAN ASSUMED. A replace that matched nothing would
    ship a stylesheet pointing at a file that is not there, and the failure is a card that stays
    its old colour -- indistinguishable from a card the board decided was not in effect, which
    is the one thing this effect exists to say.

    IT IS THE BIGGEST THING THE PAGE CARRIES. 1.23 MB of webp is about 1.7 MB of base64, where
    the two smoke clips together are 250 KB. That is said in the notes rather than hidden,
    because it is the kind of cost that is noticed as "the board got slow to open" months later.
    """
    notes: list = []
    if not ORBIT_CSS.is_file():
        return "", ["no %s, so no building card is drawn in effect" % ORBIT_CSS.name]
    if not ORBIT_SHEET.is_file():
        return "", ["no %s, so the in-effect stylesheet is left out" % ORBIT_SHEET.name]

    rel = "effects/%s" % ORBIT_SHEET.name
    rec = {}
    if assets.ATTRIB_FILE.is_file():
        rec = json.loads(assets.ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    if rel not in rec:
        return "", ["%s: no attribution entry, left out" % rel]

    css = ORBIT_CSS.read_text(encoding="utf-8")
    if css.count(ORBIT_URL) != 1:
        raise SystemExit(
            "%s names %s %d times and the board inlines it exactly once. A stylesheet whose "
            "picture is not substituted draws nothing and looks like a card that is not in "
            "effect." % (ORBIT_CSS.name, ORBIT_URL, css.count(ORBIT_URL)))

    raw = ORBIT_SHEET.read_bytes()
    # THE SHEET'S FRAME AGAINST THE CARD IT IS DRAWN ON. The keyframes position frames as
    # twelfths and sixteenths of the card's own box, so a sheet whose frame is a different
    # SHAPE from a card is stretched into it -- which does not fail, it just looks wrong, and
    # looking wrong is what gets lived with. Said here; pinned by the grid guard in
    # tests/action_board/test_action_board_v2_grid.py.
    try:
        from PIL import Image
        import io
        with Image.open(io.BytesIO(raw)) as im:
            sw, sh = im.size
    except Exception:                                     # pragma: no cover - Pillow is present
        sw = sh = 0
    if sw and sh:
        fw, fh = sw / ORBIT_COLS, sh / ORBIT_ROWS
        card = G.BUILDINGS_COL_W / G.BUILDINGS_ROW_H
        if abs(fw / fh - card) > 0.01:
            notes.append(
                "%s: a frame is %g x %g and a card is %d x %d, so the iron is stretched to fit"
                % (rel, fw, fh, G.BUILDINGS_COL_W, G.BUILDINGS_ROW_H))
        else:
            notes.append(
                "%s: %d x %d, %d frames of %g x %g at %gx the card, %d KB inlined"
                % (rel, sw, sh, ORBIT_COLS * ORBIT_ROWS, fw, fh,
                   fw / G.BUILDINGS_COL_W, len(raw) // 1024))

    uri = "data:image/webp;base64," + base64.b64encode(raw).decode("ascii")
    return css.replace(ORBIT_URL, "url(%s)" % uri), notes



# THE ENGINE'S OWN ANSWERS, RECORDED. tools/capture_sow_offers.py walks a real position and
# writes, for every point in a sow, which board positions are on offer and which decision is
# being asked, with a node id for where each click leads. Inlined here so the page can walk a
# sow without importing the engine -- which it must not do, and not only on principle: this
# generator runs on whatever Python the board is built with, and the engine wants 3.12 or newer.
#
# NO RULE ABOUT SOWING IS WRITTEN IN THAT FILE OR IN THE PAGE THAT READS IT. Its own note says
# so. The page holds a node id and looks things up.
#
# AND IT MUST BE RE-RECORDED WHEN THE ENGINE'S OFFERS CHANGE, because neither this build nor the
# page can tell that they have. That is the price of the seam being a file instead of an import.
# HERE is ui/board_v2/action_board, so its parent is the tree both this and the recorder live
# in. Counted once, here, rather than spelled out -- the last time a path like this was wrong
# by one level it resolved to a folder that simply does not exist and said so at build time,
# which is the good case.
SOW_DIR = HERE.parent / "sow" / "recordings"
SOW_GLOB = "duty_sow_offers*.json"
# WHAT THE FOLD DID, for the build to read out. A list rather than a return value because
# sow_offers() is called for the recordings in several places and only one of them is a build.
SOW_NOTES: list = []


def sow_label(rec: dict) -> str:
    """What a recording covers, in the buildings that make it different from the plain sow.

    IT WAS THE REACH ALONE AND THAT WAS NO LONGER ENOUGH. A Dormitory recording reaches exactly
    as far as the plain one -- its sow uses no route building at all -- so naming recordings by
    reach gave two of them the same name, and the refusal below would have thrown out a perfectly
    good recording as a duplicate of a different question. What tells them apart is the pair: how
    far the acolytes walk, and what was asked before they set off.

    NAMED FROM THE RECORDING, NOT THE FILENAME, which is the part of this anybody can change
    without meaning to.
    """
    # THE SECOND HALF OF A REACH IS PART OF WHAT MAKES THIS RECORDING DIFFERENT, so it is named
    # here with the rest. Kogge alone, Cloisters alone and the two together are three reaches and
    # the picker has to tell them apart -- "kogge" and "kogge + cloisters" rather than two
    # entries both reading "kogge", which is the duplicate the refusal below would have thrown
    # out as though one of them were a mistake.
    #
    # READ WITH .get, SO A MISSING KEY IS A REACH OF ONE. Every recording written before the
    # capture could name a secondary has no such key, and all of them are single reaches -- so
    # absent and null mean the same thing and nothing had to be recorded again.
    named = [rec[key] for key in
             ("route_building", "route_secondary_building",
              "start_turn_building", "end_turn_building") if rec.get(key)]
    return " + ".join(named) if named else "plain"


def position_of(rec: dict) -> tuple:
    """What board a recording was taken on, as one comparable thing.

    TWO RECORDINGS MERGE ONLY IF THEY ARE OF THE SAME POSITION, and that is not a formality: the
    cloisters recording is of `cloisters_loop_2p` and the plain one of `kogge_and_cloisters_2p`,
    with different acolytes on the tiles -- laid over each other their trees disagree about what
    three nodes are even asking. Same scenario, same seat, same figures, same deal, and the same
    steps asked before and after the sow, or they are two different boards.
    """
    return (rec["scenario"], rec["seat"],
            json.dumps(rec["acolytes"], sort_keys=True),
            json.dumps(rec.get("dummies"), sort_keys=True),
            json.dumps(rec.get("duty_tiles"), sort_keys=True),
            rec.get("start_turn_building"), rec.get("end_turn_building"))


def buildings_of(rec: dict) -> frozenset:
    """The buildings a recording's sow USES, as a set, because what folds into what is a question
    about sets and not about one name plus a spare.

    A REACH IS A SET AND NOT A LONGER NAME. Kogge, Cloisters and the two together are three
    reaches, and the third is not a bigger version of the second -- holding both buildings does
    not oblige you to use both, so what somebody holding both may do is the union over every
    subset of them.
    """
    return frozenset(b for b in (rec.get("route_building"),
                                 rec.get("route_secondary_building")) if b)


def subsets_of(names: frozenset) -> list:
    """Every subset of a reach, smallest first, because every one of them stays available."""
    out = [frozenset()]
    for name in sorted(names):
        out = out + [s | {name} for s in out]
    return sorted(out, key=lambda s: (len(s), sorted(s)))


def spell_reach(names: frozenset) -> str:
    """A subset of a reach, in the words the recordings and the capture already use."""
    return " + ".join(sorted(names)) if names else "plain"


def merge_into(rec: dict, base: dict, label: str) -> tuple:
    """Lay one tree over another of the same position, and REFUSE where the two disagree.

    Returns what it gained: how many nodes were copied in, and how many questions became
    declinable. Raises rather than choosing: where two trees of one position disagree -- a node
    asking a different thing, a step going somewhere else, a key committed differently -- the
    build stops and names the node, because silently preferring one would be this file inventing
    a rule about a game it does not referee.
    """
    if base["root"] != rec["root"] or base["positions"] != rec["positions"]:
        raise SystemExit("the %s and %s sows of %s do not start in the same place"
                         % (spell_reach(buildings_of(base)), label, rec["scenario"]))
    added = declinable = 0
    for nid, node in base["nodes"].items():
        mine = rec["nodes"].get(nid)
        if mine is None:
            rec["nodes"][nid] = json.loads(json.dumps(node))
            added += 1
            continue
        if mine["decision"] != node["decision"]:
            # ONE MISMATCH IS NOT A DISAGREEMENT BUT AN OFFER, and it is the whole of what
            # Cloisters does to the shape of a sow. Kogge only ever adds ROUTES on the shared
            # part of the tree, so its tree and the plain one ask the same question at every node
            # they share. Cloisters adds a STEP: where the smaller sow is finished and the hand
            # is empty, a Cloisters sow goes one tile further and then takes one acolyte back.
            # Both are the engine's own answers about one path, so asking only the longer one
            # takes away a legal way to have sown.
            #
            # IT USED TO BE A QUESTION RATHER THAN A STEP, when the tree was keyed on the route
            # the sow KEPT: the extra tile was never walked, only named afterwards, so the node
            # where the plain sow finished asked `omit`. Keyed on the candidate it asks `route`,
            # because the extra tile is now a placement the player makes. Both spellings are
            # folded the same way and both are still met -- a plain sow with more acolytes can
            # still run out at a node where a Cloisters one is choosing what to give up.
            #
            # SO THE NODE KEEPS THE QUESTION AND GAINS A WAY TO DECLINE IT: `skip`, which is the
            # key a relocation already carries for exactly this and which `refusable()` already
            # reads. The smaller sow's leaf is kept beside it under an id saying nothing was
            # omitted, because the two cannot share one -- an id IS the decisions taken to reach
            # it, and these are two different answers at the same point.
            pair = {node["decision"], mine["decision"]}
            if "selected_duty" in pair and pair & {"omit", "route"}:
                # IT GOES BOTH WAYS, because the fold is a union and a union has no order. At
                # `7/0` the plain sow is finished and the combined one asks which tile was
                # stepped over; at `0/1/2` the Cloisters sow asks and the tree it is being
                # folded into is already finished there -- the same fact, met from the other
                # side, because the plain sow was folded in first and left its leaf behind.
                # Reading only one direction made the second a flat refusal and the build
                # stopped on a recording that was perfectly good.
                #
                # SO WHICHEVER OF THE TWO CARRIES THE QUESTION IS WHAT THE NODE BECOMES, and the
                # finished sow moves beside it under an id saying nothing was omitted, with
                # `skip` pointing at it. The question is kept and made declinable either way,
                # which is the whole of the rule: using the extra step is never obligatory.
                question = node if node["decision"] != "selected_duty" else mine
                finished = mine if node["decision"] != "selected_duty" else node
                done = "%s|none" % nid
                there = rec["nodes"].get(done)
                if there is None:
                    rec["nodes"][done] = json.loads(json.dumps(finished))
                    declinable += 1
                elif there["decision"] != "selected_duty":
                    # WHAT IS STILL REFUSED is a node of another kind already sitting on that
                    # id, because writing over it would throw a recorded answer away.
                    raise SystemExit(
                        "the %s sow already has a %r called %r, so the %s sow's %s cannot be "
                        "kept beside its question"
                        % (label, there["decision"], done, spell_reach(buildings_of(base)), nid))
                else:
                    # AND TWO SMALLER SOWS CAN BOTH FINISH HERE. They each bring what they
                    # resolve -- finishing here is one outcome however little was used to reach
                    # it -- so the duties are unioned rather than one of them winning.
                    there["lit"] = sorted(set(there.get("lit") or [])
                                          | set(finished.get("lit") or []))
                if question is node:
                    rec["nodes"][nid] = json.loads(json.dumps(node))
                    mine = rec["nodes"][nid]
                mine["skip"] = done
                continue
            raise SystemExit("%s asks %r in the %s sow of %s and %r in the %s one, so the two "
                             "are not of the same board"
                             % (nid, node["decision"], spell_reach(buildings_of(base)),
                                rec["scenario"], mine["decision"], label))
        for key in ("skip", "when", "building", "took", "after", "moves", "end_turn"):
            if key in node and key in mine and node[key] != mine[key]:
                raise SystemExit("%s disagrees about %r between the %s sow of %s and the %s one"
                                 % (nid, key, spell_reach(buildings_of(base)), rec["scenario"],
                                    label))
            if key in node and key not in mine:
                mine[key] = json.loads(json.dumps(node[key]))
        for where, to in (node.get("next") or {}).items():
            was = (mine.get("next") or {}).get(where)
            if was is not None and was != to:
                raise SystemExit("%s on %r goes to %r in the %s sow of %s and to %r in the %s one"
                                 % (nid, where, to, spell_reach(buildings_of(base)),
                                    rec["scenario"], was, label))
            mine.setdefault("next", {})[where] = to
        mine["lit"] = sorted(set(mine.get("lit") or []) | set(node.get("lit") or []))
    return added, declinable


def fold_in_the_smaller_reaches(found: list) -> list:
    """Give every reach the routes of every SMALLER reach of its own position.

    BECAUSE A BUILDING ONLY EVER ADDS, and that is a statement about SETS. It began as "fold the
    plain sow in", which is the empty set and only the first of them; a reach of two buildings
    needs each building ALONE folded in as well, and the board shipped without that for a day.

    WHAT IT LOOKED LIKE. Lift from the City in kogge_and_cloisters_2p and every tile pulsed but
    North-East and South-West. Both are reachable -- North then North-East, South then South-West
    -- and both are Cloisters stepping over a PLAIN spoke, so they use Cloisters and not Kogge.
    The combined recording kept only turns using both buildings, so those turns were counted
    among the ones left out; the plain sow does not have them either; and folding the plain sow
    into the combined one could not invent them. The tree that holds them is the Cloisters sow OF
    THAT POSITION, which is a fourth recording.

    SO IT FOLDS EVERY SUBSET IT CAN FIND AND SAYS WHICH ONES IT CANNOT. A missing subset is not
    an error -- the recordings are captured one at a time and the board is useful before they all
    exist -- but it is exactly the shape of thing that reaches the board as a tile that will not
    pulse, so the note names the capture to run.

    AND THE POSITION IS WHAT MAKES TWO TREES COMPARABLE. The Cloisters recording on disk is of
    cloisters_loop_2p while the combined one is of kogge_and_cloisters_2p; laid over each other
    their trees disagree about what several nodes are even asking. Same scenario, seat, Acolytes,
    dummies and deal, and the same steps asked before and after the sow, or they are two boards.
    """
    by_pos, notes = {}, []
    for rec in found:
        by_pos.setdefault(position_of(rec), {})[buildings_of(rec)] = rec
    for rec in found:
        mine = buildings_of(rec)
        if not mine:
            continue
        label, here = sow_label(rec), by_pos[position_of(rec)]
        added = declinable = 0
        folded, missing = [], []
        for sub in subsets_of(mine):
            if sub == mine:
                continue
            base = here.get(sub)
            if base is None:
                missing.append(sub)
                continue
            was, got = merge_into(rec, base, label)
            added += was
            declinable += got
            folded.append(sub)
        if folded:
            notes.append("the %s sow also offers the %s routes of %s, because a building only "
                         "ever adds: %d nodes gained, %d in all%s"
                         % (label, " and ".join(spell_reach(s) for s in folded),
                            rec["scenario"], added, len(rec["nodes"]),
                            "" if not declinable else
                            ", and %d of its skips may be declined, because the smaller sow is "
                            "finished where they are asked" % declinable))
        for sub in missing:
            notes.append("the %s sow has no %s sow of %s to fold in, so it cannot offer %s -- "
                         "record it with capture_sow_offers.py --scenario %s%s"
                         % (label, spell_reach(sub), rec["scenario"],
                            "the routes that need no building at all" if not sub
                            else "what %s reaches without the rest" % spell_reach(sub),
                            rec["scenario"],
                            "" if not sub else
                            " --route-building " + " --secondary-building ".join(sorted(sub))))
    return notes


def sow_labels(found: list) -> None:
    """Name every recording for the picker, and tell two of one name apart by their scenario.

    THE NAME IS THE REACH, because that is what a reader picks by: the plain sow, Kogge, Kogge
    and Cloisters together. BUT TWO POSITIONS CAN HOLD THE SAME REACH. The Cloisters sow of
    cloisters_loop_2p and the Cloisters sow of kogge_and_cloisters_2p are both "cloisters" and
    are different boards -- and the second is the one the combined sow needs folded into it, so
    both have to exist. Where a name would be shown twice the scenario is added to BOTH of them,
    and nowhere else, so a picker of six entries reads exactly as it did.

    WRITTEN ONTO THE RECORDING RATHER THAN DERIVED TWICE. The page used to spell this itself and
    drifted from the build three times: a Dormitory recording read "plain", a Library one read
    "plain", and the second half of a reach went unnamed so two entries both read "kogge". Each
    was caught by a guard that runs both spellings over the real recordings, and each had already
    shipped. One spelling cannot drift from itself.
    """
    seen = {}
    for rec in found:
        seen[sow_label(rec)] = seen.get(sow_label(rec), 0) + 1
    for rec in found:
        name = sow_label(rec)
        # THE BOARD READS AS A BOARD. It was "cloisters \u00b7 kogge_and_cloisters_2p", and a
        # scenario named after the buildings it owns made that entry look like the reach that
        # uses both -- so it was chosen instead of "kogge + cloisters", twice by two readers, and
        # reported as the Kogge routes having gone missing. They had not: that entry is the
        # Cloisters reach and offers exactly what Cloisters reaches. A dot between two names
        # leaves the reader to guess which is which, and these two names are made of the same
        # words.
        rec["label"] = name if seen[name] == 1 else "%s (on %s)" % (name, rec["scenario"])


# THE RESOURCE TOKENS THE CATALOGUE WRITES, AND THE WORDS THIS BOARD SAYS INSTEAD.
#
# ONE PLACE, AND IT IS THIS ONE. configs/buildings.json is read by the play view, the tooltips
# and the setup generator as well as by this board, and it writes `{wheat}` because those
# readers draw a picture for it. The buildings frame has no symbols in it by decision, so the
# substitution happens where the catalogue is read rather than in the page -- which keeps the
# page free of a table of resource names it would otherwise have to keep in step.
#
# AND THE CATALOGUE KEEPS ITS TOKENS, WHICH WAS TRIED THE OTHER WAY AND REVERSED. They were
# taken out on the reasoning that this frame says resources in words and the braces were noise;
# tests/test_play_view_clicks.py then failed, and the assertion it failed on is the reason to
# keep them. `{stone}` in a building's text becomes a glyph in the play view's tooltip drawn by
# the SAME renderer the player board uses for a stone the player is holding, and the test holds
# the two against each other element for element. The token is not formatting -- it is what
# couples a building's words to the mark on the board.
#
# SO THE TWO SURFACES DISAGREE ON PURPOSE and this function is where they are reconciled: the
# catalogue carries the token, the play view draws the mark, and this board spells the word.
#
# AND THERE IS NO TABLE OF WORDS HERE, which was the first attempt and was wrong. A map from
# `wheat` to "wheat" is a second place for the board's resource names to live, and this file
# already has a guard against exactly that -- resources are READ on this board, never placed.
# The token carries its own word between the braces, so taking the braces off is the whole
# substitution and there is nothing left to keep in step.
#
# AN UNKNOWN TOKEN STOPS THE BUILD rather than being stripped to a bare word. The keys come
# from the wheel's own layout, so a token outside them means the catalogue and this board have
# come apart about what a resource is -- and a frame that quietly printed the key would hide
# that until somebody read a card closely.


def _in_words(description: str) -> str:
    """`{wheat}` -> `wheat`. Any other token stops the build."""
    def word(found):
        key = found.group(1)
        if key not in TITHE_KEYS:
            raise SystemExit(
                "configs/buildings.json writes {%s} and this board knows %s. Either the "
                "catalogue has a resource the wheel does not, or the wheel's layout has been "
                "renamed under it." % (key, ", ".join(TITHE_KEYS)))
        return key
    return re.sub(r"\{(\w+)\}", word, description)


# WHICH CHAIR THE ENGINE MEANS BY `player_two`.
#
# A TRANSLATION AT THE SEAM, AND IT IS IN THE WRONG PLACE ON PURPOSE. The engine names a payee
# with its own seat key; the board names seats by index, because the picker, the swatches and
# standsOn() all do. Somebody has to convert, and the three candidates are the recorder, this
# generator and the page. The RECORDER is the right home -- it is the one script that imports
# the engine and could ask it rather than parse it -- and putting it there means re-recording
# every scenario before the frame can name a payee at all. So it sits here, where it is one
# function with a test, until the recorder next changes for another reason.
#
# AN UNEXPECTED SPELLING IS A None AND NOT A GUESS. The page prints the raw key when this
# returns nothing, which is ugly and visible, where a wrong seat would be neither.
_SEAT_ORDINALS = ("one", "two", "three", "four")


def _payee_seat(payable_to) -> int | None:
    """`player_two` -> 1. The bank, nothing, or any other shape -> None."""
    if not isinstance(payable_to, str):
        return None
    if not payable_to.startswith("player_"):
        return None
    tail = payable_to[len("player_"):]
    return _SEAT_ORDINALS.index(tail) if tail in _SEAT_ORDINALS else None


def building_stack() -> dict:
    """The market timeline as the stack draws it, named from the catalogue and checked for fit.

    WHAT IS DRAWN IS WHAT THE GAME'S AVAILABILITY TABLE HOLDS. A recording carries every
    building the engine knows about for that game, and `live_round` is what
    `state.building_availability` says for it: a round number, or nothing at all when the
    building is not in that table. The stack draws the ones with a round, because a round is
    what it counts down to.

    AND THE REST ARE NOT "STARTING BUILDINGS", WHICH IS WHAT THIS NOTE USED TO CALL THEM. It
    said "the ones without, which a player simply has -- starting buildings that the market
    never offered", and that was a guess written before anything needed it to be true.
    pilgrim/setup/generator.py gives every player `active_buildings: []`, so nobody starts with
    one: a building is acquired by hiring or constructing it and no other way.

    WHAT IS TRUE IS NARROWER AND IS ALL THE BOARD MAY SAY -- the building is not in this game's
    availability table, so there is no row to draw it in. WHY it is not there is not a question
    the recording answers. In conversions_2p, stone_yard and grain_store are in neither
    availability nor the market and sit only on seat zero's board, while indulgences is owned by
    seat one AND in availability at round 10, which is a building its owner holds eight rounds
    before the market offers it. Those are properties of a hand-built fixture rather than of a
    rule, and a board explaining them would be explaining the scenario file.

    AND IT REFUSES AN OVERFLOW RATHER THAN TRUNCATING ONE. The side can hold geometry's
    BUILDINGS_MAX_ROWS cards between the frame's foot and the canvas. A game that dealt more
    than that has to lose the row height or the frame, and a stack that quietly dropped the
    remainder would be the one outcome with nothing on screen saying so.
    """
    if not BUILDINGS_REC.exists():
        raise SystemExit(
            "no building state at %s, so the stack would have nothing to draw. Record one with "
            "ui/board_v2/buildings/capture_building_state.py --scenario <name>, which needs "
            "Python 3.12 because it imports the engine." % BUILDINGS_REC)
    rec = json.loads(BUILDINGS_REC.read_text(encoding="utf-8"))
    for key in ("scenario", "round", "season", "acting_seat", "buildings"):
        if key not in rec:
            raise SystemExit(
                "%s has no %r, so it predates the fields the stack reads. Re-record it."
                % (BUILDINGS_REC.name, key))

    cat = json.loads(BUILDINGS_CATALOGUE.read_text(encoding="utf-8"))["catalogue"]
    named = {entry["id"]: entry for entry in cat}

    rows = []
    # AND THE ONES THE STACK CANNOT DRAW, NAMED RATHER THAN DROPPED. Without this a building
    # with no live round appears nowhere on the board at all: not in the stack, which has no row
    # for it, and not on the player board, which knows its id and has no way to turn one into a
    # name. The catalogue is already open two lines down, which is the only place a name may be
    # read.
    #
    # NAMED, AND NOT EXPLAINED. See the note above: absence from the availability table is the
    # whole of what is known about these, so the board says only that the seat holds them and
    # the stack has no card for them.
    off_stack = {}
    for row in rec["buildings"]:
        if row["live_round"] is None:
            entry = named.get(row["id"])
            if entry is not None:
                off_stack[row["id"]] = entry["name"]
            continue
        entry = named.get(row["id"])
        if entry is None:
            raise SystemExit(
                "%s names %r and configs/buildings.json does not, so the recording and the "
                "catalogue are out of step. Re-record against the current config."
                % (BUILDINGS_REC.name, row["id"]))
        rows.append({
            "id": row["id"],
            "name": entry["name"],
            # WHAT IT DOES, IN WORDS AND NOT IN TOKENS. The catalogue writes `{wheat}` because
            # the play view draws a picture for it; this frame has no symbols in it at all, by
            # decision -- see the brief's section 5 -- so the tokens are spelled out here, where
            # the catalogue is already being read, rather than in the page.
            "text": _in_words(entry["description"]),
            # AND WHAT IT COSTS TO PUT UP. The level is not carried with it: across all 24 the
            # stone cost IS the level, so the two are one number and the one in the player's own
            # units is the one worth drawing.
            "stone": int(entry["stone_cost"]),
            "level": entry["level"],
            "liveRound": row["live_round"],
            "owner": row["owner"],
            # WHO HIRED IT THIS TURN, which is a seat now and was null in every recording
            # until the engine could derive it. `in effect` is owned OR hired-this-turn, and the
            # second half used to be unrecoverable: a turn folded its hires into `used_buildings`
            # and the engine afterwards knew a building had been USED without knowing somebody
            # had paid to borrow it. `TurnProgress.hired_buildings` reads the turn's own
            # BUILDING_HIRED events, so this line now carries the answer it was left here for.
            "hiredBy": row.get("hired_by"),
            "donated": bool(row["donated"]),
            "usable": bool(row["usable"]),
            "reason": row["reason"],
            "sourceType": row["source_type"],
            "hireCost": row["hire_cost"],
            "hireResource": row["hire_resource"],
            "payableTo": row["payable_to"],
            # AND WHICH CHAIR THAT IS, when it is a chair at all; see _payee_seat.
            "payableToSeat": _payee_seat(row["payable_to"]),
        })

    # SORTED BY ARRIVAL, which is the one order that makes the stack readable. The states it
    # draws split on whether a building has arrived, so an unsorted list scatters the countdowns
    # through the live ones and the column reads as noise; in arrival order it reads as what it
    # is -- what you can act on, above what you are waiting for, in the order it will come.
    rows.sort(key=lambda r: (r["liveRound"], r["name"]))

    if len(rows) > G.BUILDINGS_MAX_ROWS:
        raise SystemExit(
            "%s deals %d buildings into the market and the side holds %d between the frame's "
            "foot and the canvas. The stack will not truncate itself: either the card height or "
            "the frame has to give." % (BUILDINGS_REC.name, len(rows), G.BUILDINGS_MAX_ROWS))

    return {"scenario": rec["scenario"], "round": rec["round"], "season": rec["season"],
            "actingSeat": rec["acting_seat"], "rows": rows,
            # THE BUILDINGS WITH NO ROW IN THE STACK, AS id -> NAME. Nothing but a player board
            # can draw these, and it needs the name rather than the id -- `stone_yard` is not
            # what the building is called.
            "offStack": off_stack,
            # THE THREE MOMENTS, CARRIED RATHER THAN KNOWN. A building whose effect belongs to
            # one moment of a turn stops being eligible when that moment passes, and the page
            # has to grey it -- but which buildings those are is the engine's to say. An older
            # recording has none of these keys, so each defaults to empty and nothing greys,
            # which is the behaviour this board had before the fields existed.
            #
            # IT WAS TWO AND THAT WAS NOT ENOUGH. The start and the end of a turn were written
            # first because they are printed on the cards; the sow was missed because nothing
            # prints it. Kogge and Cloisters shape where acolytes may GO, so their moment ends
            # when the last one is put down -- and with only two lists they stayed live through
            # the action phase, offering a route decision that was already over.
            "startOfTurn": rec.get("start_of_turn_buildings") or [],
            "endOfTurn": rec.get("end_of_turn_buildings") or [],
            "routes": rec.get("route_buildings") or [],
            # AND THE HIRE'S OWN WINDOWS, WHICH ARE A DIFFERENT QUESTION FROM THE THREE ABOVE.
            #
            # THE THREE LISTS SAY WHEN AN ABILITY MAY BE TAKEN. These say when a BUILDING MAY BE
            # HIRED, and the two come apart on exactly the buildings that make the distinction
            # worth drawing: Kogge and Cloisters shape where the acolytes go, so their effect
            # runs THROUGH the sow -- but a hire is refused from the first acolyte lifted, so
            # the moment to take them into service is before the sow begins. One list cannot
            # answer both without being wrong about one of them.
            #
            # PER BUILDING AND NOT PER CLASS, which is the other half. The three lists above are
            # classes a building belongs to; this is a list of moments each building has, and a
            # building may have more than one -- Guild has all three, Bank has two. "Which is
            # its LAST moment" is a question only the per-building form can answer, and that is
            # what the board needs to say "this is your last chance".
            #
            # NAMES AS WELL AS SETS, because the ORDER is load-bearing and a dict is not ordered
            # by anything the page can trust. An older recording has neither key, and then the
            # page has no windows to read and says nothing about a last chance -- which is the
            # behaviour this board had before the fields existed.
            "hireWindowNames": rec.get("hire_window_names") or [],
            "hireWindows": rec.get("hire_windows") or {},
            # AND HOW MANY MORE ROUNDS THIS SEASON HAS, WHICH IS THE DRAWN ROUNDS' ANSWER.
            #
            # NOT WORKED OUT HERE AND NOT WORKED OUT ON THE PAGE. The season ends when the round
            # reaches one of the four rounds rolled at setup, which live in the state and differ
            # from game to game, so there is no cadence to divide by and no config to read. The
            # one place that may ask is the recorder, which has the engine; see
            # _rounds_to_season_end, which also says why this is neither the round cadence nor
            # the ship's configured sites, both of which answer confidently and wrongly.
            #
            # None RATHER THAN ZERO WHEN A RECORDING PREDATES THE FIELD, because zero is a real
            # answer meaning "this round". A board handed nothing says nothing.
            "roundsToSeasonEnd": rec.get("rounds_to_season_end")}


def seat_tables() -> dict:
    """Every seat's own numbers, as the three tables beside the board draw them.

    THE SAME SEAM AS THE BUILDINGS AND FOR THE SAME REASON. One script with the engine records
    it, this build reads the recording, and the page draws what it is handed -- so the tables
    are a projection of the engine's decisions and never a second place that decides them. The
    recorder's own docstring says which facts deliberately do NOT cross: the nine mancala
    positions are the duty wheel's and four of the five committed pools are the map's.

    AND THE WORDS COME FROM THE GAME'S DATA, NOT FROM THE RECORDING. The six Special Activity
    names are in duty_text.json beside the duty wording, read through board_assets like every
    other string on this board. The recording carries the engine's ids and their ORDER, which is
    the row they are drawn in; the wording is looked up against exactly those ids, so a space
    renamed in the engine fails the build rather than drawing a name under the wrong box.

    IT REFUSES RATHER THAN DRAWING SOMETHING PLAUSIBLE. Every check below is a thing the page
    cannot notice: a seat count the tables have no room for, an Alms disc off the end of the
    track, more acolytes on the Alms table than it has spaces. Each of those draws beautifully
    and says something false.
    """
    if not SEATS_REC.exists():
        raise SystemExit(
            "no seat state at %s, so the three tables would have nothing to draw. Record one "
            "with ui/board_v2/players/capture_player_state.py --scenario <name>, which needs "
            "Python 3.12 because it imports the engine." % SEATS_REC)
    rec = json.loads(SEATS_REC.read_text(encoding="utf-8"))
    for key in ("scenario", "round", "season", "acting_seat", "player_count", "limits",
                "special_activity_ids", "special_activity_boosts", "alms_table_scoring",
                "alms_thresholds", "deferred_scoring_categories", "seats"):
        if key not in rec:
            raise SystemExit(
                "%s has no %r, so it predates the fields the tables read. Re-record it."
                % (SEATS_REC.name, key))

    limits = rec["limits"]
    for key in ("slots", "piety", "alms_position", "alms_first_place", "alms_spaces",
                "special_activity_acolytes", "resources"):
        if key not in limits:
            raise SystemExit(
                "%s publishes no %r among its limits, and a table that guessed one would draw a "
                "box the engine does not keep to." % (SEATS_REC.name, key))

    # ---- THE SEATS THE TABLES HAVE ROOM FOR. Two to four is what the game is; the seat table
    # draws a column each and the Alms track a disc each per row.
    seats = rec["seats"]
    if not 2 <= len(seats) <= 4:
        raise SystemExit(
            "%s holds %d seats and the tables are drawn for two to four."
            % (SEATS_REC.name, len(seats)))
    if [row["seat"] for row in seats] != list(range(len(seats))):
        raise SystemExit(
            "%s does not hold the seats in seat order: %s"
            % (SEATS_REC.name, [row["seat"] for row in seats]))
    first_place = int(limits["alms_first_place"])
    for row in seats:
        if not 0 <= int(row["alms_position"]) <= first_place:
            raise SystemExit(
                "%s puts seat %d on Alms row %d, and the track runs 0 to %d with the last the "
                "\"1st\" space." % (SEATS_REC.name, row["seat"], row["alms_position"],
                                    first_place))
    # ---- ONE DISC FITS ON "1st", which is a rule and not a drawing convenience: the engine
    # raises on two, so a recording holding two is from before the rule or from a broken state.
    on_first = [row["seat"] for row in seats
                if int(row["alms_position"]) == first_place]
    if len(on_first) > 1:
        raise SystemExit(
            "%s puts seats %s on the Alms table's \"1st\" space, which holds one disc."
            % (SEATS_REC.name, ", ".join(str(s) for s in on_first)))
    held = sum(int(row["alms_table_acolytes"]) for row in seats)
    if held > int(limits["alms_spaces"]):
        raise SystemExit(
            "%s holds %d acolytes on an Alms table with %d spaces."
            % (SEATS_REC.name, held, limits["alms_spaces"]))

    ids = list(rec["special_activity_ids"])
    wording = assets.activity_text(ids)

    def seat(row: dict) -> dict:
        return {
            "seat": int(row["seat"]),
            "acting": bool(row["acting"]),
            "firstPlayer": bool(row["first_player"]),
            "village": int(row["village"]),
            "abbey": int(row["abbey"]),
            "resources": dict(row["resources"]),
            "piety": int(row["piety"]),
            "tradeRoutes": int(row["trade_routes"]),
            "slots": {"active": list(row["slots"]["active"]),
                      "donated": list(row["slots"]["donated"]),
                      "favours": int(row["slots"]["cardinal_favor_tiles"]),
                      "used": int(row["slots"]["used"]),
                      "free": int(row["slots"]["free"])},
            # IN THE ENGINE'S ORDER, AS A LIST AND NOT AN OBJECT. The six boxes are a row, and a
            # row is a list; handing the page an object would ask it to re-impose the order it
            # was given, which is the one thing that can go wrong here without looking wrong.
            "activities": [{"id": key, "name": wording[key]["name"],
                            "shortLabel": wording[key]["shortLabel"],
                            "acolytes": int(row["special_activities"][key])}
                           for key in ids],
            "almsPosition": int(row["alms_position"]),
            "almsTable": int(row["alms_table_acolytes"]),
            "score": dict(row["score"]),
        }

    return {
        "scenario": rec["scenario"],
        "round": int(rec["round"]),
        "season": int(rec["season"]),
        "actingSeat": int(rec["acting_seat"]),
        "firstPlayerSeat": rec["first_player_seat"],
        "limits": {"slots": int(limits["slots"]),
                   "piety": int(limits["piety"]),
                   "almsPosition": int(limits["alms_position"]),
                   "almsFirstPlace": first_place,
                   "almsSpaces": int(limits["alms_spaces"]),
                   "activityAcolytes": dict(limits["special_activity_acolytes"]),
                   "resources": dict(limits["resources"]),
                   # NULL AND NOT ABSENT. The abbey has no ceiling in the engine at all, and a
                   # missing key reads as an oversight where a null reads as the answer.
                   "abbey": limits["abbey"],
                   "village": limits["village"]},
        "almsTableScoring": list(rec["alms_table_scoring"]),
        "almsThresholds": {str(k): str(v) for k, v in rec["alms_thresholds"].items()},
        "activityBoosts": rec["special_activity_boosts"],
        "deferredScoring": list(rec["deferred_scoring_categories"]),
        "seats": [seat(row) for row in seats],
    }


def sow_offers() -> list:
    """Every recorded sow in the metadata folder, checked for the shape the page walks.

    FOUND RATHER THAN LISTED, so adding a reach is recording a file and nothing else. The name
    a reader picks from comes out of the recording's own `route_building`, not off the filename,
    because a filename is the one part of this anybody can change without meaning to.
    """
    found = sorted(SOW_DIR.glob(SOW_GLOB))
    if not found:
        raise SystemExit(
            "no recorded sow in %s matching %s, so the board would offer a walk it cannot take. "
            "Record one with ui/board_v2/sow/capture_sow_offers.py." % (SOW_DIR, SOW_GLOB))
    out = []
    for path in found:
        d = json.loads(path.read_text(encoding="utf-8"))
        for key in ("positions", "nodes", "root", "acolytes", "seat", "route_building",
                    "start_turn_building", "end_turn_building", "duty_tiles"):
            if key not in d:
                raise SystemExit(
                    "%s has no %r, so the page could not walk it. Re-record it: an old recording "
                    "predates the reach being named." % (path.name, key))
        if d["root"] not in d["nodes"]:
            raise SystemExit(
                "%s has a root %r that is not one of its nodes, so the walk would start nowhere"
                % (path.name, d["root"]))
        # EVERY `next` HAS TO LAND SOMEWHERE. A node id that is not in the file is a walk that
        # stops mid-sow with the hand full and nothing lit, which looks exactly like the page
        # being broken.
        for nid, node in d["nodes"].items():
            for choice, to in (node.get("next") or {}).items():
                if to not in d["nodes"]:
                    raise SystemExit("%s sends %r on %r to %r, which it does not contain"
                                     % (path.name, nid, choice, to))
            # AND SO DOES THE REFUSAL. Declining a start-of-turn step is a branch like any
            # other -- the board you sow across is the one nothing was committed on -- so a
            # `skip` that leads nowhere is the same broken walk as a `next` that does.
            if "skip" in node and node["skip"] not in d["nodes"]:
                raise SystemExit("%s lets %r be declined into %r, which it does not contain"
                                 % (path.name, nid, node["skip"]))
            # AND A LEAF MAY NOW CARRY THE QUESTION THAT FOLLOWS IT. `end_turn` is keyed by the
            # tile that was chosen and then by what was taken there, because the engine's answer
            # depends on both: a Duty action sends the acting acolyte home and a Tithe does not,
            # so one of the two can leave nobody in the City to send out.
            for duty, kinds in (node.get("end_turn") or {}).items():
                if node["decision"] != "selected_duty":
                    raise SystemExit(
                        "%s hangs an end-of-turn question on %r, which asks %r rather than which "
                        "duty is resolved" % (path.name, nid, node["decision"]))
                if int(duty) not in node["lit"]:
                    raise SystemExit(
                        "%s asks an end-of-turn question after %s at %r, a tile it never offered"
                        % (path.name, duty, nid))
                for kind, to in kinds.items():
                    if kind not in ("action", "tithe"):
                        raise SystemExit(
                            "%s hangs an end-of-turn question on having taken %r at %r, which is "
                            "neither an action nor a tithe" % (path.name, kind, nid))
                    if to not in d["nodes"]:
                        raise SystemExit("%s sends %r after %s/%s to %r, which it does not contain"
                                         % (path.name, nid, duty, kind, to))
                    after = d["nodes"][to]
                    if after["decision"] != "relocation" or after.get("when") != "end_turn":
                        raise SystemExit(
                            "%s answers %s/%s at %r with a node asking %r when %r, and only an "
                            "end-of-turn relocation belongs there"
                            % (path.name, duty, kind, nid, after["decision"], after.get("when")))
                    if after.get("took") != kind:
                        raise SystemExit(
                            "%s reaches %r by taking %r and that node says %r was taken"
                            % (path.name, to, kind, after.get("took")))
            if node["decision"] != "relocation":
                continue
            # A RETURN HAS TO SAY WHAT IT MOVES. The page draws the lift and the landing from
            # `moves`, so an option without one would light a tile and then have nowhere to put
            # the acolyte it picked up.
            moves = node.get("moves") or {}
            for pos in node["lit"]:
                move = moves.get(str(pos))
                if not move or "from" not in move or "to" not in move:
                    raise SystemExit(
                        "%s offers %r at %s without saying who moves where, so the page could "
                        "not draw it" % (path.name, nid, pos))
            # AND IT HAS TO SAY WHEN IT IS ASKED, because the two ends of a turn are drawn under
            # different headings and the page is not allowed to infer which from where the node
            # sits. One name, checked here, rather than a guess in the page.
            when = node.get("when")
            if when not in ("start_turn", "end_turn"):
                raise SystemExit(
                    "%s has a relocation at %r asked %r, and a relocation is asked either at the "
                    "start of a turn or at the end of one" % (path.name, nid, when))
            if when == "end_turn":
                # A TARGET THE PAGE IS NOT DRAWING IS DECLARED, NOT MISSING. Library may send
                # somebody to the Abbey, which is a pool this board does not draw -- so it is in
                # `moves` and not in `lit`, and `undrawable` is what tells those two apart from a
                # move the recording simply forgot.
                named = {str(p) for p in node["lit"]} | set(node.get("undrawable") or ())
                if set(moves) != named:
                    raise SystemExit(
                        "%s moves %s at %r but draws %s and declares %s undrawable, so one of "
                        "them is unaccounted for"
                        % (path.name, sorted(moves), nid, sorted(node["lit"]),
                           sorted(node.get("undrawable") or ())))
                if node.get("took") not in ("action", "tithe"):
                    raise SystemExit(
                        "%s has an end-of-turn relocation at %r that does not say what was taken "
                        "to reach it" % (path.name, nid))
                if node.get("next"):
                    raise SystemExit(
                        "%s leads on from the end-of-turn relocation at %r, and what follows the "
                        "end of a turn is the next turn" % (path.name, nid))
                continue
            # AND EVERY ANSWER LEADS TO A SOW. The page leaves Beginning of Turn the moment a return is
            # answered or declined, because a return is the question asked before a sow and the
            # branch it leads to IS that sow. A branch that asked something else would be drawn
            # under the wrong heading, and the page says the phase rather than reading it.
            for answer, to in list((node.get("next") or {}).items()) + \
                    ([("declining", node["skip"])] if "skip" in node else []):
                asks = d["nodes"][to]["decision"]
                if asks != "origin":
                    raise SystemExit(
                        "%s answers %r by %s into a node asking %r rather than for an origin, "
                        "so the board would leave Beginning of Turn for something that is not a sow"
                        % (path.name, nid, answer, asks))
        out.append(d)
    # THE PLAIN SOW FIRST, because it is the one the board opens able to walk and the one with
    # nothing to explain. The rest follow in the order the folder gives them.
    out.sort(key=lambda d: (sow_label(d) != "plain", sow_label(d)))
    # AND THE NAME THE PICKER WILL SHOW IS SETTLED HERE, scenario and all, because the refusal
    # below is about what a reader would SEE. Two recordings of one reach on different boards are
    # told apart by their scenario and are not a collision; two of one reach on ONE board are the
    # same question recorded twice and still are.
    sow_labels(out)
    labels = [d["label"] for d in out]
    if len(set(labels)) != len(labels):
        raise SystemExit(
            "two recordings cover the same thing (%s), so the picker would show one name twice "
            "and the second would be unreachable" % ", ".join(sorted(labels)))
    # AND EVERY REACH GAINS THE PLAIN ROUTES OF ITS OWN POSITION, after each recording has been
    # checked on its own and before any of them is handed to the page. After the duplicate check
    # too, because folding does not change what a recording is called. The notes come back
    # through SOW_NOTES rather than being returned, because every caller of this wants the
    # recordings and only the build wants to read about them.
    SOW_NOTES[:] = fold_in_the_smaller_reaches(out)
    return out


def build() -> tuple[str, list]:
    """v1's build(), with the wheel's drawing swapped for the grid's two numbers.

    The duty dict is assembled exactly as v1 assembles it -- by calling v1's own helpers -- so
    the two pages cannot disagree about what a duty is. If v1 learns a new field, this gets it.
    """
    if not TMPL.is_file():
        raise SystemExit("the v2 template is not at %s" % TMPL)

    art, by_duty, notes = assets.bundled_art()
    seals, seal_by_duty, snotes = assets.bundled_seals()
    sfx, xnotes = assets.bundled_sfx(CUE_SLOTS)
    beds, dnotes = assets.bundled_beds()
    controls, cnotes = assets.bundled_controls()
    # THE BUILDING ENGRAVINGS, WHICH ARE NOT FITTED TO THEIR INK LIKE THE MARKS ARE. A mark is
    # trimmed so a row of them reads as one set at one size; an engraving is a mask contained in
    # its own box by the stylesheet, and trimming it would make a wide building and a tall one
    # the same height, which is the opposite of what the drawings are for.
    engravings, enotes = assets.bundled_engravings()
    wordmark, wnotes = assets.bundled_logo()
    figure, figure_vars = hood.as_dict(), ""
    if ACOLYTE == "friar":
        layers, anotes = bundled_acolyte()
        notes += anotes
        if layers:
            figure = friar.as_dict(layers["over"])
            figure_vars = (':root{--robe-mask:url("%s");--shade-mask:url("%s")}'
                           % (layers["robe"], layers["shade"]))
    elif ACOLYTE != "hood":
        raise SystemExit("ACOLYTE is %r, which is neither 'hood' nor 'friar'" % ACOLYTE)

    tithe, tnotes = bundled_tithe()
    # THE DUTY LINE'S OWN ICONS, TRIMMED TO WHAT IS DRAWN IN THEM. The marks and the resource
    # share a line and are read against each other, so they are framed by one rule.
    seals, sshape, inotes1 = fitted_to_ink(seals, G.MARK * 2)
    tithe, tshape, inotes2 = fitted_to_ink(tithe, G.MARK * 2)
    # AND THE COLUMN'S MARKS BY THE SAME RULE, which they used to be exempt from. The note here
    # read "the controls in the column are not on that line and keep their own canvas", and that
    # was true while the column was three identical boxes evenly spaced: what the eye reads then
    # is the boxes. Spacing the column by what is DRAWN in each mark makes the canvas matter --
    # the map's drawing is 94% of its square's height and the confirm's is 99%, so a column even
    # by box is a column whose top gap is 3 pixels wider than its bottom one. Trimmed here, the
    # box and the ink are the same rectangle and `shapes` carries each one's aspect for the page
    # to lay out from.
    controls, cshape, inotes3 = fitted_to_ink(controls, G.MARK * 2)
    shapes = {**sshape, **tshape, **cshape}
    tnotes += inotes1 + inotes2 + inotes3
    tnotes += widest_note(shapes)
    merchant, mnotes = bundled_merchant()
    mlayers, mlnotes = bundled_merchant_layers()
    canvases, cvnotes = bundled_canvases()
    mnotes += cvnotes
    mnotes += mlnotes
    cold, kinotes = bundled_cold_art()
    orbit_css, orbitnotes = bundled_orbit()
    charcoal, chnotes = bundled_charcoal_art()
    kinotes += chnotes
    names, nnotes = tithe_names()
    films, fnotes = bundled_films()
    notes += (snotes + xnotes + dnotes + cnotes + tnotes + nnotes + fnotes + mnotes
              + enotes + wnotes)
    notes += kinotes + orbitnotes

    # THE BACKDROP IS NOT BUNDLED, because v2 does not draw it. It was the valley the ribbon of
    # eight tiles stood on, and the ribbon is gone. Carrying the picture anyway would leave 22 KB
    # of data URI in the page for an element that no longer exists, and would make "the image is
    # removed" true only of the drawing. bundled_backdrop() is not called at all, so a missing
    # or unrecorded backdrop cannot fail this build -- which is right here and would not be in assets.

    text = assets.duty_text()
    duties = {}
    for slug, name, _deg in G.DUTIES:
        said = text[slug]
        # NO `clock` AND NO `tithe` ON A DUTY ANY MORE. Both were properties of where the duty
        # STOOD, and where it stands is dealt per game: the page reads them off the deal, by
        # face. `clock` was written here and never read even before that, which is how a second
        # copy of a fact survives -- geometry published the same number beside it.
        entry = {"name": name,
                 "actions": 1 if said.get("actionB") is None else 2}
        for slot in G.ACTIONS:
            s = said.get(slot) or {"name": None, "shortLabel": ""}
            a = by_duty.get(slug, {}).get(slot)
            w = seal_by_duty.get(slug, {}).get(slot)
            entry[slot] = {"name": s["name"], "shortLabel": s["shortLabel"],
                           "byStrength": s.get("byStrength"),
                           "art": a[0] if a else None, "artFile": a[1] if a else None,
                           "seal": w[0] if w else None, "sealFile": w[1] if w else None,
                           "sealGround": w[2] if w else None}
        duties[slug] = entry

    page = TMPL.read_text(encoding="utf-8")
    fill = {
        "__GEOMETRY__": json.dumps(G.as_dict()),
        "__DUTIES__": json.dumps(duties),
        "__CONTROLS__": json.dumps(assets.control_text()),
        "__IMAGES__": json.dumps({**art, **cold, **charcoal, **seals, **controls, **tithe,
                                  **engravings, **wordmark}),
        "__SFX__": json.dumps(sfx),
        "__BEDS__": json.dumps(beds),
        # NO __WHEEL_SVG__. The drawing is not inlined and geometry.WHEEL_ASSET is not read, so
        # the asset could go missing without this build noticing -- which is correct here and
        # would not be in assets.
        "__GRID__": json.dumps(GRID_DEFAULTS),
        # THE MERCHANT AND THE SHAPE OF IT. One picture for all eight duties, inlined once and
        # pointed at eight times, with the aspect measured off that file -- see
        # bundled_merchant() for why the shape is not a constant in the template.
        "__MERCHANT__": json.dumps(merchant),
        # AND THE SAME WAGON TAKEN APART, for the half second it is moving. See
        # bundled_merchant_layers(): the bed and one wheel, with every measurement a fraction of
        # whatever box the page ends up drawing the Merchant in. Empty when the layers are not
        # there, which the page reads as "move him instantly".
        "__MERCHANT_LAYERS__": json.dumps(mlayers),
        # THE CANVASES THE MODULE HAS TO FIT INSIDE. Empty when the tool that owns them could
        # not be read, which the page reads as "there is no canvas check".
        "__CANVASES__": json.dumps(canvases),
        # WHICH DUTY THE MERCHANT IS STANDING ON, as a slug.
        #
        # TAXATION IS THE GAME'S OWN OPENING -- pilgrim/rules/merchant.py starts it there and
        # advances it one tile clockwise at every round end -- and Taxation carries no tithe
        # counter, so the board opens with a wagon and nothing lit anywhere. That is the state
        # the rules describe and the one most likely to be got wrong, so it is the one the page
        # opens in. --merchant puts it on any other duty to look at.
        "__MERCHANT_AT__": json.dumps(MERCHANT_AT),
        "__DUMMY__": json.dumps(dummy_seed()),
        # THE TWELVE, AND WHICH ROUND THE BOARD IS STANDING IN. See building_stack().
        "__BUILDINGS__": json.dumps(building_stack()),
        "__SEATS__": json.dumps(seat_tables()),
        # AND WHAT A CARD WEARS WHILE IT IS IN EFFECT. A whole stylesheet rather than a picture;
        # see bundled_orbit(). Empty when the pack is absent or unrecorded, which leaves every
        # card its plate and is said in the notes.
        "__ORBIT_CSS__": orbit_css,
        # THE RECORDED SOW. See sow_offers().
        "__SOW__": json.dumps(sow_offers()),
        # THE SHAPE OF EVERY DRAWING ON THE DUTY LINE, keyed as the images are. The page sizes
        # each one to one common ink height and spaces them by the widths that come out, so this
        # is the one thing it cannot work out for itself: the pictures arrive as data URIs and
        # their proportions are not knowable until they are decoded.
        "__SHAPES__": json.dumps(shapes),
        "__OPTICAL__": json.dumps(OPTICAL),
        # WHICH RESOURCES THERE ARE AND WHICH IS WILD. The page lists a player's pool in this
        # ORDER so the box reads the same way every time, and unions the whole order in when a
        # figure stands on the wild one. Both are facts about the tree, which is what this tool
        # walks -- restated in the template they would be a second list to keep in step.
        "__TITHE__": json.dumps({"order": [k for k in TITHE_KEYS if k != TITHE_WILD],
                                 "wild": TITHE_WILD, "names": names}),
        # WHAT A MARKED TILE WEARS IN EACH PHASE, the length of the loop they share, and one
        # start offset per duty. The offsets are arithmetic here rather than a list in the
        # template for the reason every other fact on this board travels as data: a second copy
        # is a second thing to keep in step, and this one would be eight numbers that look
        # arbitrary wherever they are read.
        "__FILMS__": json.dumps(films),
        # WHICHEVER ACOLYTE WAS ASKED FOR, under the name the page has always read it by. The
        # two answer the same shape -- proportions, seat colours, how a pile stacks -- and say
        # which they are in `kind`, so the page branches once at the point of drawing one and
        # nowhere else.
        "__HOOD__": json.dumps(figure),
        # THE TWO MASKS ARE STYLESHEET, NOT MARKUP. A mask-image is a data URI and there are
        # forty-two figures on a full board; set per figure it would be the same twenty kilobytes
        # forty-two times, so they are two custom properties set once and the rule reads them.
        # Empty when the hood is drawn, which costs an empty line in the stylesheet.
        "__FIGURE_VARS__": figure_vars,
        "__BUILD__": json.dumps({"version": assets.BUILD_VERSION + "+v2", "notes": notes}),
    }
    # AND A TOKEN WRITTEN TWICE IS THE SAME HOLE FROM THE OTHER SIDE. The check below catches a
    # token left IN the page; this catches one substituted somewhere nobody meant it to be, which
    # is not hypothetical: a comment in the stylesheet named the film bundle's own token while
    # explaining what had replaced the gradient, and the replace below duly wrote 130 KB of base64
    # video into a CSS comment. The page still worked, which is what makes it worth failing on -- it cost a
    # quarter of a megabyte and showed up as nothing but a bigger number in the build line.
    twice = sorted(t for t in fill if page.count(t) > 1)
    if twice:
        raise SystemExit(
            "the v2 template names %s more than once, so the fill would write the value into "
            "every one of them. A token in prose is still a token; say it another way."
            % ", ".join(twice))
    for token, value in fill.items():
        page = page.replace(token, value)

    # A TOKEN LEFT IN THE PAGE IS A HOLE NOBODY WOULD SEE -- v1's rule, and it earns its keep
    # twice over on a fork, where the template and the fill are edited apart from each other.
    left = sorted(set(re.findall(r"__[A-Z_]+__", page)))
    if left:
        raise SystemExit("the v2 template still has %s in it, so the build is incomplete"
                         % ", ".join(left))
    return page, notes


def main() -> None:
    global MERCHANT_AT, BUILDINGS_REC, SEATS_REC
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--open", action="store_true", help="open the page when it is built")
    ap.add_argument("--buildings", metavar="FILE", default=None,
                    help="building state recording to draw (default %s). Record one with "
                         "ui/board_v2/buildings/capture_building_state.py"
                         % BUILDINGS_REC.name)
    # THE SEATS, FOR THE SAME REASON THE BUILDINGS HAVE ONE. Every scenario under
    # scenarios/playtest has two seats, and the three tables in the column are drawn for two to
    # four -- so looking at three and four means pointing the build at a recording made from a
    # position that has them.
    ap.add_argument("--seats", metavar="FILE", default=None,
                    help="seat state recording to draw (default %s). Record one with "
                         "ui/board_v2/players/capture_player_state.py" % SEATS_REC.name)
    ap.add_argument("--serve", nargs="?", type=int, const=8778, default=None, metavar="PORT",
                    help="serve the page on localhost so the ambient beds are read out of the "
                         "repository as they play (default port %(const)s, one above v1's, so "
                         "both can be up at once); opened as a file the board is silent under "
                         "the duty actions, because the beds are 16 MB nobody wants inlined")
    ap.add_argument("--gap", type=int, metavar="PX",
                    help="the gap the sliders open at instead of %d" % GRID_DEFAULTS["gap"])
    ap.add_argument("--disp", type=int, metavar="PX",
                    help="the edge displacement the sliders open at instead of %d"
                         % GRID_DEFAULTS["disp"])
    ap.add_argument("--size", type=int, metavar="PCT",
                    help="the rectangle size the sliders open at, as a percentage of what fits, "
                         "instead of %d" % GRID_DEFAULTS["size"])
    ap.add_argument("--merchant", metavar="DUTY",
                    help="which duty the Merchant stands on instead of %s, or `nowhere` to "
                         "leave it off the board; the game starts it on Taxation, which carries "
                         "no tithe counter, so the page opens with a wagon and nothing lit"
                         % MERCHANT_AT)
    a = ap.parse_args()

    # SET BEFORE build() READS THEM. These are openings, not geometry: the page can be dragged to
    # any value either way, and nothing downstream is measured against them.
    if a.merchant is not None:
        want = None if a.merchant == "nowhere" else a.merchant
        known = {slug for slug, _, _ in G.DUTIES}
        if want is not None and want not in known:
            raise SystemExit("--merchant %s is not a duty; the eight are %s"
                             % (want, ", ".join(sorted(known))))
        MERCHANT_AT = want
    if a.buildings is not None:
        BUILDINGS_REC = pathlib.Path(a.buildings)
    if a.seats is not None:
        chosen = pathlib.Path(a.seats)
        SEATS_REC = chosen if chosen.is_absolute() or chosen.parent.parts else (
            PLAYERS_DIR / chosen)
    if a.gap is not None:
        GRID_DEFAULTS["gap"] = a.gap
    if a.disp is not None:
        GRID_DEFAULTS["disp"] = a.disp
    if a.size is not None:
        GRID_DEFAULTS["size"] = a.size

    page, notes = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print("  wrote %s  (%d KB)" % (OUT, len(page.encode("utf-8")) // 1024))
    # WHAT THE PAGE WILL ACTUALLY DO, worked out the same way the template works it out. The
    # grid is no longer laid into GEO.wheel: v2 fits it to the room the lifted card row leaves,
    # from the first action card's left edge to the TAKE TITHE box's right edge -- the row above
    # it, end to end. Printing the wheel's rect here would be printing a number the page does
    # not use.
    #
    # THIS IS A SECOND COPY OF gridArea() AND IT HAS ALREADY DRIFTED ONCE. The template's version
    # is the one that draws; this one only prints. When the span stopped being margin-to-margin
    # the template was changed and this was not, so the build cheerfully announced 1344 while the
    # page drew 1174 -- a wrong number in the one place somebody checks instead of measuring.
    # `test_the_build_summary_agrees_with_the_page` now runs both and compares them.
    d = G.as_dict()
    # AND IT HAS DRIFTED AGAIN, which is the third entry in this note and the argument for the
    # guard that caught it. The span was margin-to-margin, then the Tithe box's right edge, then
    # the control column's, then the building stack's -- and it is the SECOND CARD's now, so the
    # wheel is symmetrical about the gap between the two pictures it is a choice about. This copy
    # said 1174 while the page drew 1004 until the guard ran.
    # AND A FOURTH TIME, WHICH IS WHAT THE GUARD IS FOR. The far end was the stack's own edge
    # until the stack became two columns flanking the wheel and nothing stood on that line; the
    # vertical margin was the CARD's x until the row moved right and the card stopped standing on
    # the board's margin. Both are read from the names geometry publishes now -- gridW and x0 --
    # so this copy can only drift by being edited, not by the board moving under it.
    card = d["slots"]["actionA"]
    m = d["x0"]
    lift = d["art"]["y"] - (d["status"]["y"] + d["status"]["height"] + 16)
    top = (card["y"] - lift) + card["height"] + m
    print("  the duty grid is fitted to %d x %d at (%d, %d), margin %d, read at draw time"
          % (d["gridW"], d["canvas"]["height"] - top - m, card["x"], top, m))
    # WHO IS ON THE WHEEL AT EACH TABLE SIZE, read out for the same reason the ring is: eight
    # neutral placeholders are the kind of thing that goes unlooked-at, and a seed one tile out
    # is invisible on the page and obvious in a line of names.
    for count, v in sorted(dummy_seed().items()):
        where = [f for f in G.COMPASS if v.get(f)]
        print("  %s players: %d acolyte columns, dummies on %s"
              % (count, int(count) + (1 if int(count) < 4 else 0),
                 ", ".join(where) if where else "no tile"))
    print("  sliders open at gap %d, edge %d, size %d%%, height %d%%, folk %d%%, "
          "cols %+d, icons %d%%, trade %d%%, bare %s"
          % (GRID_DEFAULTS["gap"], GRID_DEFAULTS["disp"], GRID_DEFAULTS["size"],
             GRID_DEFAULTS["height"], GRID_DEFAULTS["fig"],
             GRID_DEFAULTS["cols"], GRID_DEFAULTS["icon"], GRID_DEFAULTS["merch"],
             "on" if GRID_DEFAULTS["bare"] else "off"))
    # WHAT WAS DEALT, IN THE ORDER IT WILL BE WALKED. Eight placeholders are the kind of thing
    # that goes unlooked-at for weeks, and the ring is the one property of them that is easy to
    # get wrong by one step -- so the build reads it out with the compass face beside each, which
    # is the form the mistake would be visible in.
    # THE DEAL, READ OUT BY FACE. It is the engine's now rather than this file's, and the one
    # thing a reader needs is to be able to check it against the scenario without opening either.
    sows = sow_offers()
    for n in SOW_NOTES:
        print("  note: %s" % n)
    for i, rec in enumerate(sows):
        d = deal_of(rec, "the %s recording" % sow_label(rec))
        print("  deal %s(%s): %s"
              % ("* " if i == 0 else "  ", sow_label(rec),
                 ", ".join("%s %s/%s" % (f, d["duty"][f], d["tithe"][f] or "-")
                           for f in G.COMPASS)))
    opening = deal_of(sows[0], "the opening recording")
    print("  the Merchant opens on %s, which is where %s dealt Taxation"
          % (next(f for f in G.COMPASS if opening["duty"][f] == "taxation"),
             sows[0].get("scenario", "the recording")))
    # AND THE STAGGER, IN THE SAME FORM AND FOR THE SAME REASON. Eight start times round a ring
    # are easy to get wrong by one step and impossible to see wrong in a page that is playing
    # them, so the build says what it dealt with the compass face beside each.
    off = open_offsets()
    print("  effects: %d s loop, %s, starting %s, city %ds in %s"
          % (open_span(),
             "/".join(sorted(FILM_STEMS)) or "none",
             ", ".join("%s %ds" % (f, off[f]) for f in G.COMPASS),
             city_offset(), "/".join(FILM_CITY) or "no phase"))
    for n in notes:
        print("  note: %s" % n)

    if a.serve is not None:
        assets.serve(OUT, a.serve, a.open)
    else:
        # THE BEDS ARE THE REASON TO SERVE NOW. They are referenced by relative path and read
        # out of sfx/ by the server rather than inlined, because 16 MB copied beside the page
        # would be 16 MB to keep in step. Opened as a file those paths resolve under generated/
        # and find nothing, so the duty actions play silent -- which looks like a broken board
        # rather than a missing server unless the build says so here.
        print("  NOT SERVED -- the ambient beds are read over http, so the duty actions will "
              "be silent. Add --serve to hear them.")
        if a.open:
            webbrowser.open(OUT.as_uri())


if __name__ == "__main__":
    main()
