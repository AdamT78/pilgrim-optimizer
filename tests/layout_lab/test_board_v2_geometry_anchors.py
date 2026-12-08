"""Where the building stack starts, which anything standing beside it has to agree with.

THE NUMBER THAT COULD NOT BE READ. The site grid is `align-content: center`, so the first row's
top is the browser's answer to a centring, and reading it meant measuring a rendered page after
layout -- asynchronously, with a resize listener, which is a measurement and not a relationship.
Two of the three inputs to that centring lived in the template's own JS, as a local
`BUILDING_ROUND_DROP = 20` and a `3 * GEO.gap`, so geometry.py could not have computed it even
in principle.

Both now come from geometry, the template reads them, and `building_site_y(count)` states the
answer. These guards hold the two sides of that together: the closed form against the same
arithmetic worked independently here, and the template against owning any of it again.

MEASURED ONCE, AGAINST THE REAL PAGE, AND RECORDED HERE RATHER THAN RE-RUN: on today's board with
twelve buildings, Chromium puts the card row's foot at 302, the grid at 330, its box 850 deep and
the first site at 341, which is what building_site_y(12) returns. This lane has no browser in it
on purpose -- see test_board_v2_canvas_check.py's note -- so what it can hold is that the two
sides of the arithmetic agree, which is the drift that would otherwise go unnoticed.
"""
import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GEOMETRY = ROOT / "ui" / "board_v2" / "action_board" / "geometry.py"
TMPL = ROOT / "ui" / "board_v2" / "action_board" / "action_board_v2.html.tmpl"


@pytest.fixture(scope="module")
def geo():
    spec = importlib.util.spec_from_file_location("_geometry_anchors", GEOMETRY)
    module = importlib.util.module_from_spec(spec)
    sys.modules["_geometry_anchors"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def page():
    return TMPL.read_text(encoding="utf-8")


def test_the_card_row_s_drawn_foot_is_the_lifted_one(geo):
    """ART_Y IS NOT WHERE THE ROW IS DRAWN, and that has cost a reader the wrong number.

    The row is placed at ART_Y for the tithe, the controls and the buildings frame to measure
    from, and then drawn ART_LIFT higher. So its foot is ART_Y_LIFTED + ART_H -- 302 -- and
    ART_Y + ART_H is 488, which is a line on this board that nothing stands on.

    Falsify: name the unlifted foot; drop the lift; make them equal, which would mean the row is
    no longer lifted and every anchor below needs re-reading rather than silently shifting.
    """
    assert geo.ART_FOOT_LIFTED == geo.ART_Y_LIFTED + geo.ART_H
    assert geo.ART_LIFT > 0, (
        "the card row is no longer lifted, so ART_FOOT_LIFTED and ART_Y + ART_H are the same "
        "line and this guard no longer distinguishes them")
    assert geo.ART_FOOT_LIFTED < geo.ART_Y + geo.ART_H, (
        "the lifted foot (%d) is not above the unlifted one (%d)"
        % (geo.ART_FOOT_LIFTED, geo.ART_Y + geo.ART_H))


def test_the_first_site_is_half_the_slack_below_the_grid(geo):
    """THE CENTRING, WORKED OUT HERE RATHER THAN TAKEN FROM THE FUNCTION UNDER TEST.

    The grid declares rows of SITE_H with BUILDING_ROW_GAP between them inside a box of
    building_grid_height(), and centres them. So the first row begins half the leftover below the
    box's top, and `building_site_y` has to say exactly that for every count a recording can
    hold -- the two on disk hold six and twelve.

    Falsify: return the grid's own top; centre on the canvas instead of the box; forget the row
    gaps, which is the arithmetic that silently puts the stack 120 too low; round the half up.
    """
    for count in (2, 6, 11, 12):
        per_side = -(-count // 2)
        content = per_side * geo.SITE_H + (per_side - 1) * geo.BUILDING_ROW_GAP
        wanted = geo.BUILDING_GRID_Y + (geo.building_grid_height() - content) // 2
        assert geo.building_site_y(count) == wanted, (
            "%d buildings make %d rows of %d: the first should start at %d and it starts at %d"
            % (count, per_side, geo.SITE_H, wanted, geo.building_site_y(count)))

    assert geo.building_site_y(12) > geo.BUILDING_GRID_Y, (
        "twelve buildings fill the box exactly or overflow it, so the first row no longer sits "
        "below the grid's top and the centring is not being exercised")
    with pytest.raises(ValueError):
        geo.building_site_y(0)


def test_the_grid_stands_below_the_card_row_on_the_board_s_margin(geo):
    """THE ONE RELATIONSHIP THE STACK'S TOP IS, stated rather than re-derived. The grid begins a
    board margin below the drawn card row -- which is the pair gridArea uses, for the reason the
    template's own note gives: reading the vertical gap off the card's x put the grid 192 lower.

    Falsify: measure from the unlifted row; use GAP instead of the margin; anchor it to the
    backdrop, which is where it was before the row was lifted.
    """
    assert geo.BUILDING_GRID_Y == geo.ART_FOOT_LIFTED + geo.X0
    assert geo.building_grid_height() == (
        geo.CANVAS_H - geo.BUILDING_GRID_Y - geo.BUILDING_ROUND_DROP)


def test_the_page_owns_none_of_the_three_numbers_any_more(page, geo):
    """THE OTHER HALF, AND THE ONE THAT ROTS. A closed form in geometry and a copy of its inputs
    in the template is two owners, and the page would go on drawing beautifully while the
    function answered for a layout it no longer had.

    The template read a local `BUILDING_ROUND_DROP = 20` and a `3 * GEO.gap`, and worked the
    grid's top out on the spot. All three are published now and read from GEO.

    Falsify: leave either constant behind in the page; recompute the top there; publish the
    numbers and read them nowhere.
    """
    assert "BUILDING_ROUND_DROP" not in page, (
        "the page still carries its own round drop, so geometry's copy is the second one")
    assert "3 * GEO.gap" not in page, (
        "the page still works the building row gap out from GEO.gap rather than reading it")
    for expression in ("GEO.site.gridY", "GEO.site.roundDrop", "GEO.site.rowGap"):
        assert expression in page, (
            "the page does not read %s, so it is placing the grid from something else"
            % expression)

    published = geo.as_dict()["site"]
    assert published["gridY"] == geo.BUILDING_GRID_Y
    assert published["rowGap"] == geo.BUILDING_ROW_GAP
    assert published["roundDrop"] == geo.BUILDING_ROUND_DROP
    # AND NOT AS A RECT. The columns' x is measured off the rendered wheel, because three sliders
    # move it; an x and a y published together here would be a box this file does not own, and
    # test_every_rect_geometry_publishes_is_on_the_page would then ask the canvas check to draw
    # it.
    assert not ({"x", "y"} <= set(published)), (
        "the site block has become a rect, and the columns' x is not geometry's to state: %s"
        % sorted(published))


def test_the_row_rhythm_is_a_multiple_of_the_gap_and_stays_out_of_gaps(geo):
    """THREE GAPS, WHICH IS NOT ONE OF THE BOARD'S TWO. gaps() holds the distances that must be
    GAP or GAP_WIDE and check() enforces exactly that of everything in it -- so the site rhythm
    cannot go in there, and what is asserted instead is that it is a whole multiple.

    Falsify: add it to gaps(), which fails check() rather than this; set it to something that is
    not a multiple of the gap; set it to GAP, which is the value that makes the names under two
    pictures read as one block.
    """
    assert geo.BUILDING_ROW_GAP % geo.GAP == 0
    assert geo.BUILDING_ROW_GAP > geo.GAP_WIDE, (
        "the rhythm is now one of the board's own gaps, and belongs in gaps() if it is")
    assert "building rows" not in " ".join(geo.gaps()), (
        "the site rhythm has been added to gaps(), where check() will demand it be 16 or 32")
    assert geo.check() == [], "\n".join(geo.check())


def test_geometry_publishes_nothing_the_board_ignores(geo, page):
    """A NUMBER PUBLISHED AND READ BY NOBODY IS WORSE THAN NO NUMBER, which is this file's own
    long-standing complaint about itself -- "a rect nobody reads is a number that goes quietly
    wrong", said where the per-mark boxes were removed and again where the Tithe's token and
    slots were.

    Seven lived in the buildings block: colX, colW, rowH, rowGap, nameSize, maxRows and lift.
    The stack moved from one column down the right to six and six flanking the wheel, and the
    grid it is drawn in is placed by MEASURING the wheel's rendered cells -- so a reader asking
    what the stack is laid out from would have found seven plausible answers and no sign the
    page ignores all of them.

    THIS CHECKS THE BLOCK AND NOT THE WHOLE FILE, deliberately. Some of what as_dict publishes is
    read by the icon lab or the canvas check rather than by the board, and a sweep demanding
    every key appear in the template would fail on those and teach nobody anything.

    Falsify: publish one of them again; publish a new number the page does not read; delete a
    key the page does read, which the template's own use of it would catch first.
    """
    published = geo.as_dict()["buildings"]
    gone = {"colX", "colW", "rowH", "rowGap", "nameSize", "maxRows", "lift"}
    back = sorted(gone & set(published))
    assert not back, (
        "the buildings block publishes %s again, and the page reads none of them" % back)
    for key in published:
        if key in {"x", "y", "width", "height", "hire"}:
            continue                      # the rect itself, and the press, read as a whole
        assert "buildings.%s" % key in page or "B.%s" % key in page, (
            "geometry publishes buildings.%s and the page does not read it" % key)

    # ---- AND THE OTHER DIRECTION, WHICH IS THE HALF THAT BITES. A key removed from the publish
    # that the page still reads is `undefined` at the draw site -- no error, no console line, a
    # size of NaN somewhere downstream. A mutation that dropped wordSize survived the sweep
    # above, because that sweep can only look at what IS published.
    import re
    read = set(re.findall(r"GEO\.buildings\.(\w+)", page))
    read |= set(re.findall(r"\bB\.(\w+)", page[page.index("var B = GEO.buildings"):]
                           [:2000]))
    missing = sorted(k for k in read if k not in published)
    assert not missing, (
        "the page reads buildings.%s and geometry does not publish it, so the draw site gets "
        "undefined" % ", buildings.".join(missing))
