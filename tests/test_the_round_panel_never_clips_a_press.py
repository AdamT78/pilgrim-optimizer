"""The round end panel cannot grow, so the question in it must always fit.

WHY A BROWSER AND NOT ARITHMETIC. Arithmetic is exactly what missed this. The gap between blocks
was measured once, by hand, against the deepest record anybody could name, and written down as a
constant that holds "with a pixel to spare". A pixel is not a margin across machines: the same
page at the same window size, Georgia a shade taller on macOS than in the browser the measuring
was done in, and the fifth block no longer fits. Only a browser laying out real type can say
whether a press is on screen, and only the fullest record it can be handed is worth asking about.

WHAT IT GUARDS, WHICH IS NARROWER THAN "THE PANEL LOOKS RIGHT". A round end's record is five
blocks and the last of them carries the question -- the seat being asked, and a button per
answer. Narration that runs long is a cosmetic loss. A button that is not on screen is a game
that cannot be continued, and that is what was reported: a board showing four steps of five with
nothing to press, twice, in games that are on disk.

AND A FULL TABLE, BECAUSE THAT IS THE CASE NOBODY MEASURED. "Who starts the next round" offers one
press per seat, so the row that is two buttons wide at two players is FOUR wide at four, and a
row that wraps costs the column twenty-seven pixels it has not got. The fullest record at the
fullest table is the only worst case worth holding.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
BUILD = REPO / "ui" / "board_v2" / "action_board" / "generate_action_board_v2.py"
PAGE = REPO / "ui" / "board_v2" / "action_board" / "generated" / "action_board_v2.html"

# THE DEEPEST RECORD THIS PANEL CAN BE HANDED, written out rather than hunted for in a game.
# A season end that capped, the Ship, the Merchant with his income, and a Start Player block
# holding a resolved Confession Box, the marker awarded, and the next question still to answer.
DEEPEST = {
    "live": True, "kind": "round_end", "round": 9, "season": 1,
    "steps": [
        {"n": 1, "name": "Excess", "state": "done", "word": "Resolved",
         "parts": [{"key": "excess_cap", "spoke": True, "who": None}]},
        {"n": 2, "name": "Ship", "state": "done", "word": "Resolved",
         "parts": [{"key": "round_advance", "spoke": True, "who": None}]},
        {"n": 3, "name": "Season End", "state": "done", "word": "Resolved",
         "parts": [{"key": "alms_season_end", "spoke": True, "who": "player_one"},
                   {"key": "dummy_season_move", "spoke": True, "who": None}]},
        {"n": 4, "name": "Merchant", "state": "done", "word": "Resolved",
         "parts": [{"key": "merchant_advance", "spoke": True, "who": None},
                   {"key": "trade_route_income", "spoke": True, "who": None}]},
        {"n": 5, "name": "Start Player", "state": "live", "word": "Asking",
         "parts": [{"key": "confession_boxes", "spoke": True, "who": None},
                   {"key": "first_player_marker", "spoke": True, "who": None},
                   {"key": "start_player_selection", "spoke": True, "asking": True,
                    "who": "player_four"}]},
    ],
}


@pytest.fixture(scope="module")
def built_page():
    """The board page, built once. It is an 8 MB page; building it per case would dominate."""
    if not BUILD.is_file():
        pytest.skip("the action board generator is not in this checkout")
    done = subprocess.run([sys.executable, str(BUILD)], capture_output=True, text=True,
                          cwd=str(REPO), env={**os.environ, "PYTHONPATH": str(REPO)})
    if done.returncode != 0:
        pytest.fail("the board page failed to build:\n%s" % done.stderr.strip()[-2000:])
    return PAGE


@pytest.fixture()
def board(built_page):
    sync_api = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as trouble:                       # noqa: BLE001 -- no browser installed
            pytest.skip("chromium is not available: %s" % trouble)
        page = browser.new_page(viewport={"width": 2039, "height": 1200})
        page.goto(built_page.as_uri())
        page.wait_for_timeout(1200)
        yield page
        browser.close()


def _draw(board, seats: int) -> dict:
    """Put the deepest record on the panel at this many seats, and measure what is on screen."""
    return board.evaluate(
        """([reading, seats]) => {
          // EACH SEAT HOLDS ITS STOCKS, AS A DRESSED SEAT DOES. Drawing the panel says the stocks
          // already on screen again, so a seat with none would be a table the board is never
          // handed -- and the measurement below is of the panel, whatever they hold.
          var nothing = {};
          TITHE.order.forEach(function(key){ nothing[key] = 0; });
          SEATS = {seats: []};
          for (var i = 0; i < seats; i++)
            SEATS.seats.push({id: 'player_' + ['one','two','three','four'][i], seat: i,
                              name: 'Player ' + (i + 1), acting: i === 0,
                              resources: nothing});
          // THE BUTTONS COME FROM THE OFFERS AND NOT FROM THE READING, which is the whole
          // point of this guard: a record drawn with no offers has no buttons in it, and a
          // measurement of a panel with nothing to press proves nothing about a press. One
          // offer per seat, which is what "who starts the next round" really is.
          LEGAL = {action: []};
          for (var s = 0; s < seats; s++)
            LEGAL.action.push({type: 'StartPlayerSelectionAction',
                               decision_id: 'start_player_selection:' + s,
                               fields: {chosen_start_player: s}});
          ROUND_END = reading;
          TELLING = null;
          drawRoundPanel();
          var panel = document.getElementById('roundpanel');
          var rec = document.getElementById('roundrec');
          if (!panel || !rec) return {drew: false};
          var pr = panel.getBoundingClientRect();
          var k = pr.height / panel.clientHeight || 1;
          var presses = [].slice.call(panel.querySelectorAll('.rpasks button'));
          var cols = [].slice.call(rec.querySelectorAll('.rpcol'));
          return {
            drew: true,
            columns: cols.length,
            perColumn: cols.map(function(c){ return c.querySelectorAll('.rpblock').length; }),
            blocks: panel.querySelectorAll('.rpblock').length,
            presses: presses.length,
            clipped: presses.filter(function(b){
              var r = b.getBoundingClientRect();
              return r.right > pr.right + 1 || r.bottom > pr.bottom + 1
                     || r.left < pr.left - 1 || r.top < pr.top - 1;
            }).map(function(b){ return b.textContent.trim(); }),
            deepestColumnSpare: Math.min.apply(null, cols.map(function(c){
              var inside = [].slice.call(c.querySelectorAll('.rpblock'));
              if (!inside.length) return c.clientHeight;
              var last = inside[inside.length - 1].getBoundingClientRect();
              return Math.round(c.clientHeight - (last.bottom - c.getBoundingClientRect().top) / k);
            }))
          };
        }""", [DEEPEST, seats])


@pytest.mark.parametrize("seats", [2, 3, 4])
def test_no_press_in_the_deepest_record_is_clipped_by_the_panel(board, seats):
    """Falsified by the reported freeze, at any table size.

    THE ROW GROWS WITH THE TABLE and the panel does not. Two buttons at two seats, four at four,
    and the four-button row wrapping is what takes the column past its height -- so this is
    asked at every size the game is played at rather than at the one that happened to be open.
    """
    got = _draw(board, seats)
    assert got["drew"], "the panel did not draw the deepest record at %d seats" % seats
    assert got["blocks"] == 5, "the record lost a block: %s" % got
    assert got["presses"] == seats, (
        "the question offers one press per seat and drew %d at %d seats, so this is not "
        "measuring the row that grows with the table: %s" % (got["presses"], seats, got))
    assert got["clipped"] == [], (
        "at %d seats the panel clips %s -- a press that is not on screen is a game that cannot "
        "be continued, which is the fault this guards" % (seats, got["clipped"]))


def test_the_record_is_two_built_columns_and_never_a_third(board):
    """Falsified by going back to CSS multicol, which opens a third column off the right edge.

    A THIRD COLUMN IS NOT A LAYOUT CHOICE, IT IS A DISAPPEARANCE. `columns:2` on a box that
    cannot grow does not stop at two: it flows the overflow sideways and `overflow:hidden` cuts
    it off, so the block is drawn, told, visible by every property the page can read, and
    nowhere a person can see. The split is built instead, three blocks then two, so the browser
    has nothing left to decide.
    """
    got = _draw(board, 4)
    assert got["columns"] == 2, "the record is not built from two columns: %s" % got
    assert got["perColumn"] == [3, 2], (
        "the split moved: steps 1 to 3 belong in the first column and 4 and 5 in the second, "
        "every round, so the panel does not rearrange itself as a record fills out -- got %s"
        % got["perColumn"])


def test_no_press_is_clipped_when_the_type_comes_out_taller_than_it_does_here(board):
    """Falsified by a margin that only holds on the machine the measuring was done on.

    THIS CASE EXISTS BECAUSE A GREEN SUITE ON LINUX IS WHAT LET THE BUG SHIP. The fault was
    never reproducible here: the same page, the same window size, and five blocks that fit --
    while on the reporter's Mac the fifth went over the edge, because Georgia renders a shade
    taller there and the layout had been measured to fit "with a pixel to spare". No amount of
    driving a Linux browser would have found that, and CI runs on Linux too.

    SO THE TYPE IS MADE TALLER ON PURPOSE. Swelling every line box in the record by 15% is a
    stand-in for somebody else's font metrics, and it is the one way this suite can ask whether
    the layout has room rather than whether it happens to fit on this machine. The real margin
    measured on the reporter's Mac was ten pixels; here it is forty-four, and the difference
    between those two numbers is roughly what this swell recreates.
    """
    got = board.evaluate(
        """([reading, seats, swell]) => {
          // EACH SEAT HOLDS ITS STOCKS, AS A DRESSED SEAT DOES. Drawing the panel says the stocks
          // already on screen again, so a seat with none would be a table the board is never
          // handed -- and the measurement below is of the panel, whatever they hold.
          var nothing = {};
          TITHE.order.forEach(function(key){ nothing[key] = 0; });
          SEATS = {seats: []};
          for (var i = 0; i < seats; i++)
            SEATS.seats.push({id: 'player_' + ['one','two','three','four'][i], seat: i,
                              name: 'Player ' + (i + 1), acting: i === 0,
                              resources: nothing});
          LEGAL = {action: []};
          for (var s = 0; s < seats; s++)
            LEGAL.action.push({type: 'StartPlayerSelectionAction',
                               decision_id: 'start_player_selection:' + s,
                               fields: {chosen_start_player: s}});
          ROUND_END = reading;
          TELLING = null;
          drawRoundPanel();
          var panel = document.getElementById('roundpanel');
          [].forEach.call(panel.querySelectorAll('.rpblock, .rpblock *'), function(e){
            var was = parseFloat(getComputedStyle(e).lineHeight);
            if (was) e.style.lineHeight = (was * swell) + 'px';
          });
          var pr = panel.getBoundingClientRect();
          var k = pr.height / panel.clientHeight || 1;
          var presses = [].slice.call(panel.querySelectorAll('.rpasks button'));
          var cols = [].slice.call(panel.querySelectorAll('.rpcol'));
          return {presses: presses.length,
                  clipped: presses.filter(function(b){
                    var r = b.getBoundingClientRect();
                    return r.right > pr.right + 1 || r.bottom > pr.bottom + 1;
                  }).map(function(b){ return b.textContent.trim(); }),
                  spare: cols.length ? Math.min.apply(null, cols.map(function(c){
                    var inside = [].slice.call(c.querySelectorAll('.rpblock'));
                    if (!inside.length) return c.clientHeight;
                    var last = inside[inside.length - 1].getBoundingClientRect();
                    return Math.round(c.clientHeight
                                      - (last.bottom - c.getBoundingClientRect().top) / k);
                  })) : -999};
        }""", [DEEPEST, 4, 1.25])
    assert got["presses"] == 4, "the swelled case drew %d presses, not four" % got["presses"]
    assert got["clipped"] == [], (
        "with the type a quarter taller the panel clips %s -- the layout fits this machine's "
        "fonts and not a margin, which is the fault that shipped" % got["clipped"])
    assert got["spare"] >= 0, (
        "with the type a quarter taller the deepest column overflows by %dpx. Nothing is cut "
        "off on this machine yet, which is exactly how this shipped last time: the margin is "
        "gone and only another machine's fonts would say so" % -got["spare"])
