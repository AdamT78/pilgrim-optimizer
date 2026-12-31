"""Guards for which acolyte the v2 board stands on its tiles, and how it is recoloured.

WHY THESE. The board can now be built with either of two figures, and everything that can go
wrong between them goes wrong QUIETLY. A drawn acolyte whose layers are missing falls back to the
hood, deliberately, so a board with no figures is not the failure mode -- a board with the WRONG
figure is, and it looks entirely normal. A shadow that stopped following the seat would give four
players the same green shade, which reads as a slightly muddy palette rather than as a bug. A
layer re-cut from a reshaped master would letterbox every figure by a pixel or two. None of these
raises, none of them logs, and none of them is visible without putting two builds side by side.

WHAT IS NOT HERE. How a figure is SIZED and where its feet go are the grid's business and are
guarded in test_action_board_v2_grid.py against whichever figure is configured; both publish the
same numbers, so those guards do not care which is drawn. This file covers the choosing and the
recolouring, which is what is new.
"""
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOL = ROOT / "ui" / "board_v2" / "action_board"
TMPL = TOOL / "action_board_v2.html.tmpl"
ACOLYTES = ROOT / "ui" / "board_v2" / "tokens" / "acolytes"


def _load(name: str, where: pathlib.Path = TOOL):
    spec = importlib.util.spec_from_file_location("_abv2a_" + name, where / (name + ".py"))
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


def _function(text: str, name: str) -> str:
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


def _code(text: str) -> str:
    """The same JavaScript with its whole-line `//` comments dropped.

    The sibling suite has tripped on its own prose four times; the comments in this board's
    figure block name `data:` and the mask properties while explaining why they are where they
    are, so every guard below that asks whether a form appears asks about the CODE.
    """
    return "\n".join(ln for ln in text.split("\n") if not ln.strip().startswith("//"))


@pytest.fixture(scope="module")
def gen():
    return _load("generate_action_board_v2")


@pytest.fixture(scope="module")
def friar():
    return _load("friar")


@pytest.fixture(scope="module")
def hood():
    return _load("hood")


@pytest.fixture(scope="module")
def tmpl():
    return TMPL.read_text(encoding="utf-8")


def test_the_board_builds_whichever_figure_it_is_asked_for(gen, monkeypatch):
    """Both settings produce a board, and each produces the figure it was asked for.

    THE FALLBACK IS WHY THIS IS NOT OBVIOUS. A missing drawing is deliberately not fatal -- the
    board draws the hood and says so in the build line -- so "it built" proves nothing about
    which figure came out. The page's own figure object is what is read, because that is what
    the page branches on when it draws one.
    """
    seen = {}
    for choice in ("hood", "friar"):
        monkeypatch.setattr(gen, "ACOLYTE", choice)
        page, notes = gen.build()
        m = re.search(r"^var HOOD = (\{.*?\});\s*$", page, re.M)
        assert m, "the built page has no figure object to read"
        seen[choice] = json.loads(m.group(1))
    assert seen["hood"]["kind"] == "hood"
    assert seen["friar"]["kind"] == "friar", (
        "asked for the drawn acolyte and got %r. If its layers are missing the generator says "
        "so in its notes and falls back on purpose -- run tools/duty_art/split_acolyte.py "
        "--write and record the three files -- but a tree that HAS them should never land here."
        % seen["friar"]["kind"])


def test_a_figure_states_everything_the_grid_measures_it_by(gen, monkeypatch):
    """Both figures answer the same questions, so nothing downstream has to ask which it is.

    THIS IS THE CONTRACT THAT LETS THE REST OF THE BOARD IGNORE THE CHOICE. drawFigures sizes a
    figure, stacks a pile and places feet entirely out of these numbers. A figure that published
    only some of them would not fail here -- it would fail in the grid, as a row of acolytes
    0 pixels wide, which is a long way from the cause.
    """
    need = {"kind", "h", "swatch", "order", "step", "lean", "gap"}
    for choice in ("hood", "friar"):
        monkeypatch.setattr(gen, "ACOLYTE", choice)
        page, _ = gen.build()
        fig = json.loads(re.search(r"^var HOOD = (\{.*?\});\s*$", page, re.M).group(1))
        missing = sorted(need - set(fig))
        assert not missing, "the %s figure publishes no %s" % (choice, ", ".join(missing))
        assert fig["h"] > 0 and fig["swatch"] and fig["order"]


def test_the_shadow_is_each_seat_s_own_colour_with_the_light_taken_out(friar, hood):
    """Not a fixed second palette: a plum acolyte has plum shadows.

    THE FAILURE THIS CATCHES IS A QUIET ONE. Tint only the lit robe, or give every seat the
    master's own dark green, and the board still draws four acolytes in four colours -- each
    with a green shadow on it. It reads as a muddy palette rather than as a bug, and it is the
    single most likely way for this to be got wrong, because the shadow is the one colour that
    has to be computed rather than looked up.
    """
    import colorsys

    shades = {k: friar.shade_of(v) for k, v in hood.SEAT_SWATCH.items()}
    assert len(set(shades.values())) == len(shades), (
        "two seats share a shadow: %s. The shadow has to be derived from the seat's own colour, "
        "or the players stop being told apart in exactly the places the figure is darkest."
        % shades)
    for seat, base in hood.SEAT_SWATCH.items():
        def hls(c):
            return colorsys.rgb_to_hls(*[int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)])
        bh, bl, _ = hls(base)
        sh, sl, _ = hls(shades[seat])
        assert sl < bl, "%s's shadow (%s) is not darker than %s" % (seat, shades[seat], base)
        # THE HUE IS THE PART THAT MATTERS and it must not drift: a shadow is the same cloth
        # with less light on it. Wrapping is allowed for, because hue is a circle and bone sits
        # near the join.
        drift = min(abs(sh - bh), 1 - abs(sh - bh))
        assert drift < 0.06, ("%s's shadow is hue %.3f against the robe's %.3f -- a shadow that "
                              "changes colour is a second swatch, not a shadow" % (seat, sh, bh))


def test_the_layers_on_disk_are_the_shape_the_module_publishes(friar):
    """FRIAR_H is a number in a file and the layers are pictures; they have to agree.

    IF THEY DRIFT, EVERY FIGURE LETTERBOXES. The board sizes a figure's box from this number and
    stretches the layers to fill it, so a master re-cut at a different aspect does not fail --
    it squashes all forty-two acolytes by however much the two disagree, which is invisible
    until it is a pixel or two and then looks like bad drawing rather than bad arithmetic.
    """
    Image = pytest.importorskip("PIL.Image", reason="Pillow is not installed")
    sizes = {}
    for layer in friar.LAYERS:
        found = sorted(ACOLYTES.glob("%s_%s_v*.webp" % (friar.STEM, layer)))
        assert found, ("no %s layer under %s -- run tools/duty_art/split_acolyte.py --write"
                       % (layer, ACOLYTES))
        sizes[layer] = Image.open(found[-1]).size
    assert len(set(sizes.values())) == 1, (
        "the three layers are different sizes (%s). They are cut from one master in one pass and "
        "are stacked on top of each other, so any difference is a file that did not come from "
        "this master." % sizes)
    w, h = next(iter(sizes.values()))
    assert abs((h / w) - friar.FRIAR_H) < 0.002, (
        "the layers are %d x %d, an aspect of %.4f, and friar.FRIAR_H says %.4f. Re-cutting a "
        "reshaped master means moving that number too -- nothing downstream re-measures the "
        "picture." % (w, h, h / w, friar.FRIAR_H))


def test_a_figure_s_markup_carries_no_picture_of_its_own(tmpl):
    """The masks are stylesheet, once, not markup repeated per figure.

    FORTY-TWO FIGURES IS WHAT MAKES THIS WORTH A GUARD. A mask-image is a data URI of about
    twenty kilobytes; set in each figure's own style attribute the page would carry it forty-two
    times and still look exactly right, which is how a megabyte goes missing without anybody
    seeing a symptom. The overlay is an <img> and points at one string, which is the same
    bargain made the other way round.
    """
    draw = _code(_function(tmpl, "friarLayers"))
    assert "data:" not in draw, (
        "friarLayers writes a data URI into every figure it draws. The two masks belong in the "
        "two custom properties the stylesheet sets once; only the overlay is a src, and it is "
        "one string the markup points at.")
    assert "mask-image" not in draw, (
        "friarLayers sets a mask on the figure itself. That is the stylesheet's job -- see the "
        "--robe-mask and --shade-mask rules -- or it is written once per figure.")
    style = tmpl[:tmpl.index("</style>")]
    for prop in ("--robe-mask", "--shade-mask"):
        assert prop in style, "the stylesheet never reads %s, so a mask would have to be set " \
                              "per figure" % prop


def test_a_pile_zigzags_evenly_from_the_ground_up(gen, tmpl):
    """Every step up a stack is the same size, including the first one.

    THE FIRST STEP USED TO BE HALF THE OTHERS. The jog alternated a figure LEFT or RIGHT of its
    column -- minus a lean, plus a lean, minus a lean -- and the figure standing on the line was
    exempted at zero, because a seat's feet must not move when its count changes. That exemption
    is right and the arithmetic it caused was not: the offsets ran 0, +lean, -lean, +lean, so
    the first step was one lean and every step above it was two. A stack that is supposed to
    zigzag evenly did not, and it was reported as the bottom pair looking misaligned against a
    row that looked fine from the second figure up.

    THE FEET ARE STILL CHECKED, because the fix must not buy evenness with the thing the
    exemption was protecting. The figure on the line sits on its column exactly, whatever the
    depth.

    IT RUNS THE TEMPLATE'S OWN EXPRESSION rather than restating it, so any rule that is even and
    leaves the ground row alone will pass -- which is correct. What is being guarded is the
    shape of the stack, not one way of writing it.

    Falsify: exempt any row from the jog, or make the offsets alternate about the column again.
    """
    page, _ = gen.build()
    fig = json.loads(re.search(r"^var HOOD = (\{.*?\});\s*$", page, re.M).group(1))
    body = _function(tmpl, "drawFigures")
    m = re.search(r"var side = (.+?);", body)
    assert m, "drawFigures no longer computes a `side` for each figure in a pile"
    expr = m.group(1)

    def sides(n):
        script = ("var lean = %r, out = [];\n"
                  "for (var up = 0; up < %d; up++){ var side = %s; out.push(side); }\n"
                  "process.stdout.write(JSON.stringify(out));\n" % (fig["lean"], n, expr))
        done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
        return json.loads(done.stdout)

    for n in range(1, 7):
        s = sides(n)
        assert s[0] == 0, (
            "in a pile %d deep the figure on the line is offset by %g. Its feet have to stay on "
            "the column, or a seat's foot moves sideways when it gains an acolyte and the row "
            "of feet the eye compares heights against stops being a row." % (n, s[0]))
        steps = [abs(round(s[i + 1] - s[i], 9)) for i in range(len(s) - 1)]
        assert len(set(steps)) <= 1, (
            "a pile %d deep steps by %s. The steps have to be equal or the stack reads as "
            "misaligned at whichever end is the odd one out -- which is how this was found: the "
            "first step was half the rest and the bottom two figures looked wrong against a "
            "stack that looked right above them."
            % (n, ", ".join("%g" % v for v in steps)))
    assert sides(2)[1] != 0, (
        "nothing is nudged at all, so a pile is one smeared silhouette rather than several "
        "people. An even jog of nothing is even and is not a jog.")
    # AND THE PILE STAYS OVER ITS COLUMN. Even steps alone do not say that: a staircase --
    # `up * lean` -- steps evenly, leaves the ground row alone, and walks the top of a four-deep
    # pile three leans off the column it belongs to, which leans the whole stack. That passed an
    # earlier version of this test, which is how the clause got here.
    worst = max(abs(v) for v in sides(6))
    assert worst <= abs(fig["lean"]) + 1e-9, (
        "a figure is nudged %g from its column against a lean of %g. The jog is meant to break a "
        "stack up, not to carry it sideways -- past one lean the pile stops standing over the "
        "feet it is built on." % (worst, fig["lean"]))


def test_the_ghost_stands_above_the_pile_and_follows_the_figures_that_draw_it(tmpl):
    """Falsified by the ghost being placed from anywhere but the figures standing here.

    THE ENGINE SAYS WHETHER AND THE DRAWING SAYS WHERE. `S.scriptorium` is the one fact the
    board cannot work out -- whether the acting seat has a live building to count with -- and
    everything else about the ghost is settled right here, inside a column that already holds
    this seat's figures. "The duty tiles the player occupies" is then answered by being in
    this column at all, and it stays answered while the figures walk.

    IT USED TO BE DRAWN FROM A RAISED-TILE VECTOR instead, and that vector was read off the
    acolytes in the record, which is where they stood BEFORE the sow. The ghosts sat on the
    tiles the player had just left -- and then drew nothing, because an emptied tile has no
    column. They vanished for exactly the turn in which the building counts.

    AND IT STANDS WHERE THE NEXT PIECE WOULD. Depth is what a pile says, so the ghost has to
    join the pile rather than sit beside it: it starts at `shown` and steps by the same `step`
    and the same one-sided jog as the figures below it.

    AND NOT ON A PILE THAT IS BEING COUNTED INSTEAD OF DRAWN. Above `fits` a tag has taken the
    top figure's place; a ghost there would stand on the number standing in for the pieces, and
    the tag counts pieces, which the ghost is not.
    """
    body = _function(tmpl, "drawFigures")

    # READ OFF THE GHOST'S OWN DECISION AND NOT THE WHOLE FUNCTION. `slug !== CITY_SLOT` is
    # also what keeps the Customs House out of the City a few lines above, so looking for it
    # anywhere in the body found the other building's test and guarded nothing -- which a
    # mutation that let the ghost into the City proved by passing.
    #
    # AND THE DECISION HAS A NAME NOW. It is `ghostedHere`, asked with this column's tile and
    # this column's seat, because a second building reads the same answer: a tile the Customs
    # House is carrying is not ghosted. What it answers is run below, in the page's own code;
    # this is that the drawing asks it and nothing else.
    decides = re.search(r"var ghostly = ([^;]*);", body)
    assert decides, "nothing decides whether a column is ghosted at all:\n%s" % body
    assert decides.group(1) == "ghostedHere(slug, col.who) ? 1 : 0", (
        "the column is not ghosted by the one question that knows the rule: %s"
        % decides.group(1))
    decides = _code(_function(tmpl, "ghostedHere"))

    assert "S.scriptorium" in decides, (
        "the building is not read from the dressing, so the board is deciding for itself "
        "whether the seat has one: %s" % decides
    )
    assert "who === S.seat" in decides, (
        "the ghost is not tied to the acting seat's own figures, so another seat's pile is "
        "raised by this seat's building: %s" % decides
    )
    assert "slug !== CITY_SLOT" in decides, (
        "the City is ghosted, and the City is not a duty tile: %s" % decides
    )
    # AND NOT FROM A VECTOR AGAIN. A board reading raised tiles from the payload is reading
    # them from before the sow, which is the bug this replaced.
    assert "S.ghosts" not in body, (
        "the ghost is placed from a raised-tile vector again:\n%s" % body
    )
    drawn = re.search(r'el\("div", "fig ghost"', body)
    assert drawn, "no ghost figure is drawn at all"
    assert re.search(r"var gu = shown \+ g;", body), (
        "the ghost does not start where the drawn pieces stop, so it is not in the pile"
    )
    assert re.search(r"top: px\(foot - fh - gu \* step\)", body), (
        "the ghost does not step up the pile the way the pieces do"
    )
    assert re.search(r"\(gu % 2\) \? lean : 0", body), (
        "the ghost does not take the same one-sided jog as the pieces, so the column bends"
    )
    assert re.search(r"ghostly > 0 && !tag", body), (
        "a counted pile is ghosted anyway, so the ghost stands on the tag"
    )
    assert re.search(r"Math\.min\(ghostly, fits - shown\)", body), (
        "the ghost is drawn past what the rectangle holds"
    )

    # AND IT IS PAINTED BEFORE THE PIECES, WHICH IS WHAT THE EYE ACTUALLY READS.
    #
    # THIS WAS WRONG ONCE AND NOTHING ABOVE CAUGHT IT. The ghost was appended after the loop,
    # so it was painted over everybody: a figure standing at the BACK of the pile drawn on top
    # of the piece in front of it, which no pile does. Every other assertion in this test
    # passed -- the class, the slot, the step, the jog were all right -- because where a figure
    # is and what covers it are different questions, and only the second one is about depth.
    #
    # ORDER IN THE SOURCE IS THE ORDER ON SCREEN. The figures are absolutely positioned
    # siblings with no stacking context between them, so the later one wins; the pieces walk
    # DOWN from the top for that reason, and the ghost stands above them all, so it goes first.
    ghost_at = body.index('el("div", "fig ghost"')
    pieces_at = body.index("for (var i = 0; i < shown; i++)")
    assert ghost_at < pieces_at, (
        "the ghost is drawn after the pieces, so a figure at the back of the pile is painted "
        "over the one standing in front of it"
    )
    assert re.search(r"for \(var g = ghosted - 1; g >= 0; g--\)", body), (
        "the ghosts are not drawn highest first, so a nearer ghost is painted behind a "
        "further one"
    )

    # AND THE RIM IS THE DRAWING AND NOT A FLOURISH ON IT. Without one the figure is a dull
    # green shape that reads as an acolyte standing in shadow -- reported as exactly that, and
    # the thing the rim was added to answer. Dropping it leaves every assertion above true.
    assert re.search(r"\.fig\.ghost\{filter:drop-shadow\(", tmpl), (
        "the ghost has lost its rim, so it reads as an acolyte in shadow again"
    )
    assert re.search(r"\.fig\.ghost > \.robe,\.fig\.ghost > \.shade\{opacity:", tmpl), (
        "the ghost's robe is at full strength, so it is drawn as a piece"
    )


def _the_two_buildings_on_the_figures(tmpl, cases: str):
    """Which tiles are dark and which are ghosted, asked of the page's own two questions.

    FIVE COLUMNS ARE ASKED EVERY TIME: this seat's on the Taxation tile, on another duty tile and
    in the City, and another seat's on the Taxation tile and on another duty tile. Each answers
    `dark`, `ghost`, `plain` -- or `dark+ghost`, which no column may ever be.

    THE TAXATION TILE IS NAMED BY THE HARNESS AND NOT CALLED "taxation", so a page that typed
    the duty's name instead of asking which tile carries it would not find it here.
    """
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    script = "\n".join([
        "var CITY_SLOT = 'city', TAX = 'the_tile_taxation_is_on', ANSWER = null;",
        "var S = {seat: 'p1', customsHouse: false, scriptorium: false};",
        "function taxationSlug(){ return TAX; }",
        "function answeredResolution(){ return ANSWER; }",
        _function(tmpl, "carriedHere"),
        _function(tmpl, "ghostedHere"),
        "function at(customs, script, answer){",
        "  S.customsHouse = customs; S.scriptorium = script;",
        "  ANSWER = answer ? {resolution: answer} : null;",
        "  var out = {};",
        "  [['tax', TAX, 'p1'], ['other', 'another_tile', 'p1'], ['city', CITY_SLOT, 'p1'],",
        "   ['theirsOnTax', TAX, 'p2'], ['theirsOther', 'another_tile', 'p2']]",
        "  .forEach(function(c){",
        "    var said = [];",
        "    if (carriedHere(c[1], c[2])) said.push('dark');",
        "    if (ghostedHere(c[1], c[2])) said.push('ghost');",
        "    out[c[0]] = said.join('+') || 'plain'; });",
        "  return out; }",
        "process.stdout.write(JSON.stringify(%s));" % cases,
    ])
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_a_customs_house_darkens_the_taxation_tile_from_the_start_and_the_rest_with_taxation(tmpl):
    """Falsified by a Taxation tile that shows nothing of the building until Taxation is pressed.

    THE BUILDING TOUCHES ONE DUTY AND SHOWED NOTHING UNTIL IT WAS CHOSEN. A seat holding a Customs
    House saw no sign of it while deciding where to sow, which is when the sign is worth having.
    Ruled 31 December 2026: this seat's figures on the Taxation tile are dark for as long as the
    building is in play, and its figures on every other duty tile follow when Taxation is the
    answer -- which is when the building hands over the majority on all of them.

    AND THE TAXATION TILE STAYS DARK WHATEVER IS CHOSEN. The darkness there says what the
    building does on that tile and not what the player picked.

    THE TERMS IT ALWAYS HAD STILL EARN THEIR PLACE: the building has to be the seat's to use,
    which is the engine's to say; the City is not a duty and is not reached; and an opponent's
    figures and the neutrals are drawn as they always are.

    Falsify: darken nothing until the press; darken every tile from the start; let the Taxation
    tile lighten when another duty is chosen; darken the City, or somebody else's figures, or
    a seat with no building.
    """
    got = _the_two_buildings_on_the_figures(tmpl, """({
      start: at(true, false, null), taxation: at(true, false, 'taxation'),
      another: at(true, false, 'produce_wheat'), tithe: at(true, false, 'tithe'),
      noBuilding: at(false, false, 'taxation')
    })""")

    plain = {"city": "plain", "theirsOnTax": "plain", "theirsOther": "plain"}
    # ---- FROM THE START: THE TAXATION TILE AND NOTHING ELSE.
    assert got["start"] == {"tax": "dark", "other": "plain", **plain}, (
        "before anything is chosen the Customs House is not shown on the Taxation tile alone: %s"
        % (got["start"],))
    # ---- WITH TAXATION THE ANSWER: EVERY DUTY TILE THIS SEAT STANDS ON, AND NOT THE CITY.
    assert got["taxation"] == {"tax": "dark", "other": "dark", **plain}, (
        "with Taxation chosen the building is not shown on every duty tile the seat stands on, "
        "or is shown somewhere it does not reach: %s" % (got["taxation"],))
    # ---- WITH ANOTHER DUTY OR A TITHE CHOSEN: THE TAXATION TILE STILL, AND STILL ALONE.
    for case in ("another", "tithe"):
        assert got[case] == {"tax": "dark", "other": "plain", **plain}, (
            "with something other than Taxation chosen the drawing changed: %s" % (got[case],))
    # ---- AND A SEAT WITH NO BUILDING IN PLAY IS DRAWN AS IT ALWAYS IS, Taxation or not.
    assert set(got["noBuilding"].values()) == {"plain"}, (
        "figures are darkened for a seat with no Customs House to use: %s" % (got["noBuilding"],))

    body = _function(tmpl, "drawFigures")
    assert re.search(r"var inPlay = carriedHere\(slug, col\.who\);", body), (
        "the pieces are not darkened by the one question that knows the rule")
    assert re.search(r'el\("div", "fig" \+ \(inPlay \? " carried" : ""\)', body), (
        "the pieces do not carry the mark the stylesheet dresses"
    )

    # AND THE ROBE IS WHAT MOVES, NOT THE WHOLE FIGURE. The face and hands are the drawing's
    # own ink and nobody's colour; taking those down too reads as bad light rather than as a
    # robe that has changed.
    assert re.search(r"\.fig\.carried > \.robe,\.fig\.carried > \.shade\{filter:brightness\(", tmpl), (
        "the carried robes are not darkened, so a Customs House turn looks like any other"
    )
    assert not re.search(r"\.fig\.carried\{filter:brightness\(", tmpl), (
        "the whole figure is darkened, face and hands included, which reads as bad lighting"
    )


def test_a_tile_is_dark_or_ghosted_and_never_both(tmpl):
    """Falsified by a ghost standing behind figures the Customs House is carrying.

    A MAJORITY HANDED OVER OUTRIGHT IS STRONGER THAN ONE ACOLYTE MORE. Measured in the engine on
    31 December 2026: a Taxation with both buildings offers exactly what a Taxation with the
    Customs House alone offers, and every other duty exactly what the Scriptorium alone offers.
    So where the robes are dark the ghost has nothing left to say, and drawn there it says the
    two add up. With both in play the Taxation tile is dark and unghosted from the start, and
    once Taxation is chosen every ghost goes.

    AND A SCRIPTORIUM ALONE IS NOT TOUCHED. Its ghosts stand on every duty tile the seat
    occupies whatever is chosen, Taxation included, because nothing is carrying those tiles.

    Falsify: ghost a dark tile; drop the ghosts whenever Taxation is chosen, building or no;
    ghost the City; ghost another seat's pile; ghost a seat with no Scriptorium.
    """
    got = _the_two_buildings_on_the_figures(tmpl, """({
      bothStart: at(true, true, null), bothTaxation: at(true, true, 'taxation'),
      bothAnother: at(true, true, 'produce_wheat'),
      scriptStart: at(false, true, null), scriptTaxation: at(false, true, 'taxation'),
      customsTaxation: at(true, false, 'taxation'), neither: at(false, false, null)
    })""")

    plain = {"city": "plain", "theirsOnTax": "plain", "theirsOther": "plain"}
    for case, drawn in got.items():
        assert "dark+ghost" not in drawn.values(), (
            "%s: a tile is drawn dark and ghosted at once: %s" % (case, drawn))
    # ---- BOTH IN PLAY: the Taxation tile is the Customs House's from the start, the others
    # are the Scriptorium's until Taxation is chosen, and then they are all the Customs House's.
    assert got["bothStart"] == {"tax": "dark", "other": "ghost", **plain}, got["bothStart"]
    assert got["bothAnother"] == {"tax": "dark", "other": "ghost", **plain}, got["bothAnother"]
    assert got["bothTaxation"] == {"tax": "dark", "other": "dark", **plain}, (
        "with both buildings and Taxation chosen a ghost is still standing: %s"
        % (got["bothTaxation"],))
    # ---- A SCRIPTORIUM ALONE: every duty tile this seat stands on, chosen or not.
    for case in ("scriptStart", "scriptTaxation"):
        assert got[case] == {"tax": "ghost", "other": "ghost", **plain}, (
            "%s: a Scriptorium with no Customs House lost or gained a ghost: %s"
            % (case, got[case]))
    # ---- AND NO SCRIPTORIUM, NO GHOST, whatever the Customs House is doing.
    assert "ghost" not in got["customsTaxation"].values(), got["customsTaxation"]
    assert set(got["neither"].values()) == {"plain"}, got["neither"]
