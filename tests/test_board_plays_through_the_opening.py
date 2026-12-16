"""The board is driven through a real game's opening, against a real server, and must not throw.

WHY A SERVER AND A BROWSER. Every other guard on this page hands it a payload and asks what it
drew. That finds what a drawing says and cannot find what a DRAW does: a page that throws halfway
stops silently, leaving whatever the pass had already cleared cleared and whatever it had not yet
placed unplaced. Reported twice, as two separate faults -- "the duty action frames render as
black" and "the icons are moved to the left" -- and they were one exception.

AND THE OPENING IS WHERE IT BIT. The setup panel is a round-end reading like any other, so every
game tells one before its first turn; the press that finishes the setup is the press that takes
that reading away. So the shortest game that reaches the fault is the one every game starts with.

WHAT IT ASSERTS IS NEGATIVE AND THAT IS THE POINT. Nothing threw, the frames still hold their
pictures, the control column and the round panel are still where they were placed, and the board
is not reporting that a draw fell over. A board that half-draws passes
every guard that asks it a question about what it drew.
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import threading
import urllib.request

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
BUILD = REPO / "ui" / "board_v2" / "action_board" / "generate_action_board_v2.py"
PAGE = REPO / "ui" / "board_v2" / "action_board" / "generated" / "action_board_v2.html"

# A GAME WHOSE OPENING IS THE SAME EVERY TIME. Deterministic, so the decisions taken below are the
# decisions taken on any machine; two seats, because the opening is one setup sow per seat and two
# is the shortest one there is.
PLAYERS = 2
SEED = 1234


@pytest.fixture(scope="module")
def built_page():
    if not BUILD.is_file():
        pytest.skip("the action board generator is not in this checkout")
    done = subprocess.run([sys.executable, str(BUILD)], capture_output=True, text=True,
                          cwd=".", env={**os.environ, "PYTHONPATH": str(REPO)})
    if done.returncode != 0:
        pytest.fail("the board page failed to build:\n%s" % done.stderr.strip()[-2000:])
    assert PAGE.is_file(), "the generator reported success and wrote no page"
    return PAGE


@pytest.fixture(scope="module")
def board(built_page):
    """A served game and a browser looking at it."""
    sync_api = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")
    from tools.board_server import serve

    server = serve(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:%d" % server.server_address[1]

    def speak(path, body=None):
        request = urllib.request.Request(
            base + path,
            data=None if body is None else json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as got:
            return json.load(got)

    speak("/start", {"player_count": PLAYERS, "seed": SEED, "deterministic": True})
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as trouble:                       # noqa: BLE001 -- no browser installed
            server.shutdown()
            pytest.skip("chromium is not available: %s" % trouble)
        page = browser.new_page(viewport={"width": 2039, "height": 1200})
        thrown: list = []
        page.on("pageerror", lambda e: thrown.append(str(e)))
        page.goto(base + "/", wait_until="load")
        page.wait_for_timeout(2500)
        yield page, speak, thrown
        browser.close()
    server.shutdown()


# WHAT A HALF-DRAWN BOARD LOOKS LIKE, in the three places the one exception showed.
_DREW = """() => {
  const where = (id) => { const n = document.getElementById(id); if (!n) return null;
    const r = n.getBoundingClientRect(); return Math.round(r.x); };
  const frame = (slot) => { const a = document.getElementById("art-" + slot);
    return a ? a.children.length : null; };
  const said = document.getElementById("note");
  return {controls: where("controls"), panel: where("roundpanel"),
          A: frame("actionA"), B: frame("actionB"),
          // AND WHAT THE BOARD SAYS ABOUT ITSELF. A draw that falls over now reports it here,
          // so a half-drawn board can be caught by reading rather than only by catching a throw
          // -- which matters on the press path, where the throw is an unhandled rejection.
          trouble: said ? (said.textContent || "").split("\u00b7")
                            .filter((part) => part.indexOf("stopped drawing") >= 0) : []};
}"""


def test_the_board_draws_every_press_of_the_opening(board):
    """Played by pressing, which is the path a player takes and the only one that reaches this.

    A RELOAD BETWEEN DECISIONS DOES NOT FIND IT. Every draw then starts from a fresh page with
    nothing left over, and what broke was precisely something left over: a count of told steps
    outliving the reading it counted. Measured both ways -- reloading passes, pressing throws.

    Falsify: leave the telling behind when a reading goes; throw anywhere else in a draw.
    """
    page, speak, thrown = board
    first = page.evaluate(_DREW)
    assert not thrown, "the first draw threw: %s" % thrown[:2]
    assert first["A"] and first["B"], (
        "the two action frames are empty on the first draw: %s" % first)
    assert first["controls"] is not None and first["controls"] > 0, (
        "the control column was never placed: %s" % first)
    assert first["panel"] is not None, "the round panel was never placed: %s" % first
    assert not first["trouble"], "the first draw reported %s" % first["trouble"]

    seen = 0
    for _ in range(8):
        offers = speak("/actions.json")["action"]
        if not offers:
            break
        taken = offers[0]["decision_id"]
        page.evaluate("(id) => sendDecision('action', id)", taken)
        page.wait_for_timeout(1200)
        seen += 1
        now = page.evaluate(_DREW)
        assert not thrown, (
            "the board threw on press %d (%s): %s" % (seen, taken, thrown[:2]))
        # ---- AND THE THREE THINGS THAT WENT WITH THE THROW.
        assert now["A"] and now["B"], (
            "press %d (%s) left the action frames empty: %s" % (seen, taken, now))
        assert now["controls"] == first["controls"], (
            "press %d (%s) moved the control column from %s to %s"
            % (seen, taken, first["controls"], now["controls"]))
        # ---- THE ROUND PANEL, WHICH IS WHAT STANDS WHERE THE ROUND LINE DID. This read
        # `where("roundline")` until the round moved into the panel's own title, and from that
        # day it compared null with null on every press: a guard measuring an element nothing
        # builds is a guard that cannot fail. The panel is placed the same late way and is the
        # thing a half-draw leaves behind.
        assert now["panel"] is not None and now["panel"] == first["panel"], (
            "press %d (%s) moved the round panel from %s to %s"
            % (seen, taken, first["panel"], now["panel"]))
        # ---- AND THE BOARD ITSELF SAYS NOTHING FELL OVER. The original fault reached the page
        # as an unhandled rejection on exactly this path; the note line is where that lands now,
        # so this asks the board rather than only watching for a throw that may not surface.
        assert not now["trouble"], (
            "press %d (%s) left the board reporting %s" % (seen, taken, now["trouble"]))
        if speak("/state.json")["state"]["phase"] == "sow" and seen >= PLAYERS + 1:
            break

    # ---- AND IT GOT PAST THE OPENING, which is where the fault was. Who begins, then one setup
    # sow per seat: a run that stopped short of that would assert nothing about any of this.
    assert seen >= PLAYERS + 1, (
        "only %d presses were taken, which does not finish a %d-seat opening" % (seen, PLAYERS))
