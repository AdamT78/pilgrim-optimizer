"""The setup sheet, opened in a real browser at the size of a real window.

IT WAS REPORTED FROM THE LIST OF POSITIONS: "cant see the first entries in Open a position". The
sheet was centred in the window by a rule that centres whatever the sheet's height is, so a sheet
taller than the window had half of what did not fit ABOVE the top edge -- the wordmark, the tabs
and the first entries -- and a page does not scroll upward past its start. The list had grown to
fourteen positions, two of them added that week, and the same sheet holds the list of recorded
games, which grows with every game played.

DRIVEN RATHER THAN READ. Whether a stylesheet centres a box is a thing the source can be asked;
whether the first entry of the real list can be SEEN, in a window the size the report came from,
after pressing the tab the way a person presses it, is not -- and that is the claim. The server is
real, the page is the one it serves, the list is the one it sends, and the tab is clicked.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import threading

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
BUILD = REPO / "ui" / "board_v2" / "setup" / "generate_setup_page.py"

#: THE WINDOW THE REPORT CAME FROM, in the page's own pixels: a 2154 by 1712 screenshot at two
#: device pixels to one.
REPORTED = (1077, 856)

MEASURE = """() => {
  const box = (el) => { const r = el.getBoundingClientRect();
                        return {top: r.top, bottom: r.bottom, left: r.left, right: r.right}; };
  const rows = [...document.querySelectorAll('#positions .rec')];
  return {scrolled: window.scrollY, high: window.innerHeight, wide: window.innerWidth,
          sheet: box(document.getElementById('sheet')), body: box(document.body),
          mark: box(document.getElementById('mark')),
          tab: box(document.getElementById('tabopen')),
          rows: rows.length, first: rows.length ? box(rows[0]) : null,
          last: rows.length ? box(rows[rows.length - 1]) : null};
}"""


@pytest.fixture(scope="module")
def built_sheet():
    """The setup page, built the way the server expects to find it."""
    if not BUILD.is_file():
        pytest.skip("the setup page generator is not in this checkout")
    done = subprocess.run([sys.executable, str(BUILD)], capture_output=True, text=True,
                          cwd=str(REPO), env={**os.environ, "PYTHONPATH": str(REPO)})
    if done.returncode != 0:
        pytest.fail("the setup page failed to build:\n%s" % done.stderr.strip()[-2000:])


@pytest.fixture()
def sheet(built_sheet, tmp_path, monkeypatch):
    """A served setup page and a way to open it at a window of a given size."""
    sync_api = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")
    from tools.board_server import recording
    from tools.board_server.server import serve

    # NO GAMES ON DISK, so the list of recordings is the short one and what is measured under
    # the other two tabs is the sheet's own height and not a folder's.
    monkeypatch.setattr(recording, "PLAYED", tmp_path / "played")
    server = serve(0)
    base = "http://127.0.0.1:%d" % server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as trouble:                       # noqa: BLE001 -- no browser installed
            server.shutdown()
            pytest.skip("chromium is not available: %s" % trouble)

        def opened(wide: int, high: int, tab: str | None = None):
            page = browser.new_page(viewport={"width": wide, "height": high})
            page.goto(base + "/setup")
            page.wait_for_timeout(400)
            if tab:
                # CLICKED WHERE IT IS DRAWN, which is the gesture. A tab above the top of the
                # window cannot be clicked there at all, and that is part of what was wrong.
                at = page.evaluate(MEASURE)["tab"]
                page.mouse.click((at["left"] + at["right"]) / 2, (at["top"] + at["bottom"]) / 2)
                page.wait_for_function("document.querySelectorAll('#positions .rec').length > 0")
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(150)
            return page

        yield opened
        browser.close()
    server.shutdown()
    server.server_close()


def test_the_first_position_can_be_seen_in_the_window_it_was_reported_from(sheet):
    """Falsified by a sheet whose top is above the top of the window it is opened in.

    THE LIST IS THE REAL ONE AND THE WINDOW IS THE REPORTED ONE. Open a position, look at the top
    of the page: the wordmark, the tabs and the first entry are there. Scroll to the foot: the
    last entry is there too, with the sheet's own edge inside the window.

    AND THE SHEET HAS TO BE TALLER THAN THE WINDOW FOR THIS TO BE THE CASE AT ALL, which is said
    as a condition and not assumed: a list that shrank until it fitted would pass every line
    below without the rule that makes them true.

    Falsify: centre the sheet whatever its height; start it at the top with nothing under it to
    scroll to; let the foot of it run off the bottom of the page.
    """
    from tools.board_server import positions

    page = sheet(*REPORTED, tab="tabopen")
    seen = page.evaluate(MEASURE)

    assert seen["rows"] == len(positions.THE_POSITIONS), (
        "the sheet lists %d positions and the server holds %d"
        % (seen["rows"], len(positions.THE_POSITIONS)))
    assert seen["sheet"]["bottom"] - seen["sheet"]["top"] > seen["high"], (
        "the list fits in a %d-high window, so this is not the case that was reported: %s"
        % (seen["high"], seen["sheet"]))
    assert seen["scrolled"] == 0, "the page is not at its top: %s" % seen["scrolled"]
    assert seen["sheet"]["top"] > 0, (
        "the sheet starts %d above the top of the window, where nothing can scroll to, or "
        "hard against it" % -seen["sheet"]["top"])
    assert seen["mark"]["top"] >= 0 and seen["tab"]["top"] >= 0, (
        "the wordmark or the tabs are off the top of the window: %s, %s"
        % (seen["mark"], seen["tab"]))
    assert 0 <= seen["first"]["top"] and seen["first"]["bottom"] <= seen["high"], (
        "the first position is not in the window at the top of the page: %s" % seen["first"])

    # ---- AND THE FOOT OF IT IS REACHED BY SCROLLING, edge and all.
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(150)
    foot = page.evaluate(MEASURE)
    assert foot["scrolled"] > 0, "a sheet taller than the window does not scroll"
    # AND THE BODY HOLDS THE SHEET, MARGIN AND ALL, rather than letting it spill out of a box
    # the height of the window. This browser scrolls to the same place either way; not every
    # engine counts a container's own padding into what it scrolls, and a sheet that ends
    # flush with the bottom of the page in one of them is the same report from the other end.
    assert foot["body"]["bottom"] > foot["sheet"]["bottom"], (
        "the sheet runs out of the bottom of the body: body %s, sheet %s"
        % (foot["body"], foot["sheet"]))
    assert foot["last"]["bottom"] < foot["high"] and foot["sheet"]["bottom"] < foot["high"], (
        "the last position, or the sheet's own edge, cannot be scrolled clear of the bottom of "
        "the window: %s, %s" % (foot["last"], foot["sheet"]))


def test_a_sheet_that_fits_is_still_in_the_middle_of_the_window(sheet):
    """Falsified by a fix that pins the sheet to the top of every window.

    CENTRED WHERE THERE IS ROOM, which is what the sheet was drawn to be and is the half of the
    rule the report did not touch. Up and down, and side to side.

    Falsify: drop the centring; centre it across and not down.
    """
    seen = sheet(1400, 3600, tab="tabopen").evaluate(MEASURE)
    above, below = seen["sheet"]["top"], seen["high"] - seen["sheet"]["bottom"]
    assert above > 100 and abs(above - below) <= 2, (
        "a sheet with room to spare is not centred down the window: %d above, %d below"
        % (above, below))
    left, right = seen["sheet"]["left"], seen["wide"] - seen["sheet"]["right"]
    assert abs(left - right) <= 2, (
        "the sheet is not centred across the window: %d to the left, %d to the right"
        % (left, right))


def test_the_new_game_form_starts_inside_a_short_window_too(sheet):
    """Falsified by a rule that only the long list was given.

    THE FIRST TAB IS THE SHORTEST SHEET AND STILL TALLER THAN A SHORT WINDOW -- a browser with
    its developer tools open, a laptop in a split view. Nothing is clicked: this is the page as
    it opens.
    """
    seen = sheet(1077, 420).evaluate(MEASURE)
    assert seen["sheet"]["bottom"] - seen["sheet"]["top"] > seen["high"], (
        "the new game form fits in a %d-high window, so this measures nothing" % seen["high"])
    assert seen["sheet"]["top"] > 0 and seen["mark"]["top"] > 0, (
        "the new game form starts above the top of a short window: %s" % seen["sheet"])
