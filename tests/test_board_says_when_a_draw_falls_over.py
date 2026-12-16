"""A redraw that throws leaves the board half-drawn, and the board has to say so.

WHY A BROWSER. What is under test is not whether a sentence is composed -- that is arithmetic a
node run could do -- but whether the page REPORTS an error it did not catch. That needs the
browser's own error dispatch: a listener on `error` and one on `unhandledrejection`, fired by a
throw that nothing in the page is holding. Neither exists outside a browser.

AND THE TWO ROADS ARE NOT THE SAME ROAD. A draw that falls over inside an event handler raises an
`error` event. The press path's draw runs inside a promise nobody holds -- findTheGame ends in
`.then(function(got){ takeThePosition(got); then(true); }, ...)` and the result is discarded -- so
a throw there is an unhandled REJECTION and no `error` event is ever dispatched. The first fault
of this kind travelled the second road, which is why one listener would not have caught it.

WATCHED AND NOT CAUGHT. The point of a listener is that the error goes on being an error: it still
reaches the console and still reaches anything driving the page, including the guard in
tests/test_board_plays_through_the_opening.py which presses through an opening and asserts that
nothing threw. A try/catch around the draw would have left that guard permanently green and blind.
Both halves are measured below: the board says so, AND the error still gets out.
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

# THE MESSAGE THE FIRST ONE ACTUALLY CARRIED, so what is driven here is the shape of a real fault
# and not a tidied-up stand-in. `ROUND_END_TOLD` outlived the reading it counted and drawRoundPanel
# asked a null for its steps.
REAL = "Cannot read properties of null (reading 'steps')"


@pytest.fixture(scope="module")
def built_page():
    """The board page, built once. It is an 8 MB page; building it per case would dominate."""
    if not BUILD.is_file():
        pytest.skip("the action board generator is not in this checkout")
    done = subprocess.run([sys.executable, str(BUILD)], capture_output=True, text=True,
                          cwd=str(REPO), env={**os.environ, "PYTHONPATH": str(REPO)})
    if done.returncode != 0:
        pytest.fail("the board page failed to build:\n%s" % done.stderr.strip()[-2000:])
    assert PAGE.is_file(), "the generator reported success and wrote no page"
    return PAGE


@pytest.fixture()
def board(built_page):
    """A fresh page per case, because what is being measured is what one failure leaves behind."""
    sync_api = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as trouble:                       # noqa: BLE001 -- no browser installed
            pytest.skip("chromium is not available: %s" % trouble)
        page = browser.new_page(viewport={"width": 2039, "height": 1200})
        got: list = []
        page.on("pageerror", lambda problem: got.append(str(problem).split("\n")[0]))
        page.goto(built_page.as_uri())
        page.wait_for_timeout(1500)
        page.escaped = got                                 # type: ignore[attr-defined]
        yield page
        browser.close()


def _note(board) -> str:
    return board.evaluate("() => document.getElementById('note').textContent") or ""


def _reported(board) -> list:
    return [part.strip() for part in _note(board).split("\u00b7")
            if "stopped drawing" in part]


def test_a_draw_that_throws_in_an_event_says_so_on_the_note_line(board):
    """The first road: a redraw called from a handler, falling over in the middle.

    THE SYMPTOMS ARE NEVER THE CAUSE, which is the whole reason this line exists. A redraw clears
    early and places late, so an exception in the middle leaves the duty frames emptied and the
    control column sitting where it was built -- reported, both of them, as two unrelated layout
    bugs. Nothing on the board said an error had happened at all.

    Falsify: drop the `error` listener; swallow the throw instead of watching it; write the report
    somewhere the page clears on the next draw.
    """
    assert not _reported(board), "the board reports trouble before anything has gone wrong"
    before = _note(board)
    assert before, "the note line is empty, so this case cannot show trouble reaching a used line"

    board.evaluate("""(said) => { setTimeout(function(){ throw new TypeError(said); }, 0); }""",
                   REAL)
    board.wait_for_timeout(400)

    said = _reported(board)
    assert len(said) == 1, "a draw fell over and the note line says %r" % _note(board)
    assert REAL in said[0], "the report does not carry what went wrong: %r" % said[0]

    # ---- AND IT IS AT THE FRONT. A full board carries ten or eleven build notes -- which sounds
    # are named, what was inlined, how big the canvas is -- and the one sentence about what is
    # wrong NOW was being appended after all of them, where nobody was still reading.
    assert _note(board).startswith(said[0]), (
        "the trouble is reported behind the build's notes: %r" % _note(board)[:200])
    # ---- AND WHAT WAS ALREADY ON THE LINE IS STILL THERE, because a report that wiped the
    # build's own notes would be trading one silence for another.
    for carried in before.split("\u00b7"):
        assert carried.strip() in _note(board), (
            "reporting trouble dropped %r from the note line" % carried.strip())

    # ---- AND THE ERROR STILL GOT OUT, which is what separates watching from catching.
    assert any(REAL in escaped for escaped in board.escaped), (
        "the page swallowed the error, so anything driving this board sees a clean run: %s"
        % board.escaped)


def test_a_draw_that_throws_in_a_promise_nobody_holds_says_so_too(board):
    """The second road, which is the one the first real fault travelled.

    findTheGame ends in a `.then(...)` whose result is discarded, and the draw after a press runs
    inside it. A throw there never becomes an `error` event and never reaches sendDecision's own
    catch either -- the promise that catch waits on is settled by a `done()` the throw skipped --
    so the board went quiet AND stopped accepting presses, with nothing said anywhere.

    Falsify: drop the `unhandledrejection` listener; assume one listener covers both roads.
    """
    board.evaluate("""(said) => { Promise.resolve().then(function(){
        throw new TypeError(said); }); }""", REAL)
    board.wait_for_timeout(400)

    said = _reported(board)
    assert len(said) == 1, (
        "a draw inside an unheld promise fell over and the note line says %r" % _note(board))
    assert REAL in said[0], "the report does not carry what went wrong: %r" % said[0]
    assert any(REAL in escaped for escaped in board.escaped), (
        "the rejection was swallowed: %s" % board.escaped)


def test_the_same_failure_is_said_once_however_often_it_happens(board):
    """A draw that throws usually throws again, and the line has to stay readable.

    Falsify: push every occurrence; key the report on something that differs between two of them.
    """
    for _ in range(4):
        board.evaluate("""(said) => { setTimeout(function(){ throw new TypeError(said); }, 0); }""",
                       REAL)
        board.wait_for_timeout(200)
    said = _reported(board)
    assert len(said) == 1, (
        "four identical failures were reported %d times: %s" % (len(said), said))

    # ---- AND A DIFFERENT ONE IS STILL WORTH SAYING, which is the half a plain "report once"
    # would lose: the second fault is usually the one that explains the first.
    board.evaluate("""() => { setTimeout(function(){
        throw new TypeError("deal is not iterable"); }, 0); }""")
    board.wait_for_timeout(400)
    said = _reported(board)
    assert len(said) == 2, "a second, different failure was not reported: %s" % said
