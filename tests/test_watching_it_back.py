"""Watching a recorded game back on the real board, driven through the real page.

THE RECORDER AND THE READER BOTH END HERE. A file of what happened is worth having only if a
person can WATCH it: step to the press that looked wrong, see the board as it stood then, and go
back a decision when the thing you were watching has already gone past.

DRIVEN RATHER THAN READ. Whether the page has a play button is a thing the source can be asked.
Whether pressing it moves the game, whether going back a step gives you back THE SAME BOARD, and
whether a press on a recording is refused are not; those are the claims, so the server is real,
the page is real, the buttons are clicked, and the answers are read off the board.

THE SAME BOARD IS THE POINT OF THE WHOLE THING. The position is a cache rebuilt from the
transcript, so a step back is "play it again from the start and stop one earlier" -- and if that
ever gave a different board from the one you just saw, every finding made while watching would be
a finding about the replay rather than about the game.
"""

from __future__ import annotations

import json
import pathlib
import threading
import urllib.request

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
PAGE = REPO / "ui" / "board_v2" / "action_board" / "generated" / "action_board_v2.html"
PLAYERS = 2
PRESSES = 6
MARKED_AFTER = 3

SHOWS = """() => ({
  hidden: document.getElementById('play').hidden,
  at: document.getElementById('pAt').textContent,
  run: document.getElementById('pRun').textContent,
  back: document.getElementById('pBack').disabled,
  step: document.getElementById('pStep').disabled,
  markShown: !document.getElementById('pMark').hidden,
  name: document.getElementById('pName').textContent,
  occupancy: JSON.stringify((typeof S !== 'undefined' && S.occupancy) || {}),
  note: document.getElementById('note').textContent
})"""


def _ask(base, path, body=None):
    request = urllib.request.Request(
        base + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as got:
        return json.load(got)


@pytest.fixture()
def watched(tmp_path, monkeypatch):
    """A game played on the real board, then opened again as a recording to watch.

    PLAYED FIRST AND WATCHED SECOND, through the same server and the same page, because that is
    the journey: the file under the transport bar is one this board wrote minutes earlier, not a
    fixture built to suit the reader.
    """
    if not PAGE.is_file():
        pytest.skip("no built board page in this checkout")
    sync_api = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")
    from tools.board_server import recording
    from tools.board_server.server import serve

    folder = tmp_path / "played"
    folder.mkdir()
    monkeypatch.setattr(recording, "PLAYED", folder)
    server = serve(0)
    base = "http://127.0.0.1:%d" % server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    _ask(base, "/start", {"player_count": PLAYERS, "seed": 606, "deterministic": True})

    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as trouble:                       # noqa: BLE001 -- no browser installed
            server.shutdown()
            pytest.skip("chromium is not available: %s" % trouble)
        page = browser.new_page(viewport={"width": 2039, "height": 1200})
        thrown: list = []
        page.on("pageerror", lambda problem: thrown.append(str(problem).split("\n")[0]))
        page.goto(base + "/")
        page.wait_for_timeout(1600)

        live = page.evaluate(SHOWS)
        for taken in range(PRESSES):
            offers = _ask(base, "/actions.json")["action"]
            assert offers, "the game ran out of turns after %d presses" % taken
            page.evaluate("(id) => sendDecision('action', id)", offers[0]["decision_id"])
            page.wait_for_timeout(600)
            if taken + 1 == MARKED_AFTER:
                page.keyboard.press("m")
                page.wait_for_timeout(150)
                page.keyboard.type("the Chapel did not take")
                page.keyboard.press("Enter")
                page.wait_for_timeout(300)

        files = sorted(folder.glob("*.jsonl"))
        assert len(files) == 1, "the game left %d recordings" % len(files)

        def watch():
            """Open the recording this game just wrote, and come back to the board on it."""
            _ask(base, "/review", {"name": files[0].name})
            page.reload()
            page.wait_for_timeout(1800)
            return page.evaluate(SHOWS)

        yield page, base, files[0], live, watch, thrown
        browser.close()
    server.shutdown()
    server.server_close()


def _step(page, control, settle=900):
    page.click(control)
    page.wait_for_timeout(settle)
    return page.evaluate(SHOWS)


def test_the_bar_is_there_for_a_recording_and_nowhere_else(watched):
    """A game you are playing has no transport, and a recording says which one it is.

    THREE CONTROLS THAT DO NOTHING is what a transport bar over a live game would be, and the
    board has controls enough; the bar asks the server whether anything is being watched and
    stays away when the answer is no.

    AND IT NAMES THE FILE, because the whole use of this is "watch it and tell me what went
    wrong" -- a bar that said only `3 / 41` would leave the person naming the game from memory.

    Falsify: show the bar on a live game; hide it during a review; leave the readout or the name
    empty; let Back be pressable at the start.
    """
    page, base, path, live, watch, thrown = watched
    assert live["hidden"], "the transport was up over a game being played"

    said = watch()
    assert not said["hidden"], "the transport was not up over a recording being watched"
    assert said["at"] == "0 / %d" % PRESSES, (
        "a recording of %d decisions opened at %r" % (PRESSES, said["at"]))
    assert path.name in said["name"], (
        "the bar does not say which recording is up: %r" % said["name"])
    assert said["back"], "Back was pressable before the recording had started"
    assert said["run"] == "play", "the bar opened saying %r" % said["run"]
    assert not thrown, "the board threw while opening a recording: %s" % thrown[:2]


def test_a_step_moves_the_game_and_a_step_back_gives_the_same_board(watched):
    """Forward puts the next decision on the board; back gives back the board you just had.

    THE SECOND HALF IS THE ONE THAT CAN BREAK. Going forward by one is the move the engine can
    make from where it stands; everywhere else is a replay from the start, and a replay that
    landed somewhere else would make every finding a finding about the replay.

    Falsify: move the readout without moving the board; move the board without the readout; let
    back land on a different position from the one that number was before.
    """
    page, base, path, live, watch, thrown = watched
    watch()
    first = _step(page, "#pStep")
    second = _step(page, "#pStep")
    assert [first["at"], second["at"]] == ["1 / %d" % PRESSES, "2 / %d" % PRESSES], (
        "two steps read %r then %r" % (first["at"], second["at"]))
    assert not first["back"], "Back was still dead after a step had been taken"
    # ---- THE BOARD FOLLOWED, which is the half a readout cannot tell you.
    assert first["occupancy"] != second["occupancy"], (
        "the readout moved and the board did not: %s" % first["occupancy"][:200])

    back = _step(page, "#pBack")
    assert back["at"] == "1 / %d" % PRESSES, "a step back read %r" % back["at"]
    assert back["occupancy"] == first["occupancy"], (
        "stepping back to 1 gave a different board from the one 1 was:\n%s\n%s"
        % (first["occupancy"][:300], back["occupancy"][:300]))
    assert not thrown, "the board threw while being stepped: %s" % thrown[:2]


def test_the_next_mark_goes_to_the_moment_somebody_flagged(watched):
    """`next mark` seeks to the decision the mark was made after, and says what it said.

    THIS IS THE WHOLE LOOP CLOSING. The mark was typed into this board while the game was being
    played, written to the file beside the press, and is now a control that takes you to it --
    which is what makes "at decision 14, the Chapel didn't take" a thing somebody else can look
    at rather than a thing they have to take on trust.

    AND IT GOES AWAY WITH NOTHING LEFT TO GO TO, rather than sitting there doing nothing at the
    end of every recording.

    Falsify: seek somewhere else; lose the words; leave the button up past the last mark; offer
    a mark that is behind where you already are.
    """
    page, base, path, live, watch, thrown = watched
    said = watch()
    assert said["markShown"], "a recording with a mark in it did not offer the mark"

    went = _step(page, "#pMark", settle=1300)
    assert went["at"] == "%d / %d" % (MARKED_AFTER, PRESSES), (
        "the mark was made after decision %d and the board went to %r"
        % (MARKED_AFTER, went["at"]))
    assert "the Chapel did not take" in went["note"], (
        "arriving at the mark said %r" % went["note"])
    assert not went["markShown"], (
        "the button still offers a next mark with none left after decision %d" % MARKED_AFTER)
    assert not thrown, "the board threw while seeking to a mark: %s" % thrown[:2]


def test_play_runs_the_game_on_its_own_and_stops_at_the_end(watched):
    """Press play and the decisions land one after another; the end stops it.

    THE BEAT IS WHY THIS EXISTS. Watching a game back a click at a time is reading a transcript
    with extra steps; what you want is to let it run and watch for the moment something looks
    wrong, which means it must carry on without being asked and stop without being told.

    Falsify: take one step and sit there; carry on past the end; leave the button saying `play`
    while it is running, or `pause` once it has stopped.
    """
    page, base, path, live, watch, thrown = watched
    watch()
    page.click("#pRun")
    page.wait_for_timeout(400)
    assert page.evaluate(SHOWS)["run"] == "pause", (
        "the button still offered to play a recording that was already playing")

    page.wait_for_timeout(2600)
    moving = page.evaluate(SHOWS)
    assert moving["at"] not in ("0 / %d" % PRESSES, "1 / %d" % PRESSES), (
        "after two beats the recording stood at %r, so nothing is carrying on" % moving["at"])

    for _ in range(14):                                   # the rest of the game, beat by beat
        if page.evaluate(SHOWS)["at"] == "%d / %d" % (PRESSES, PRESSES):
            break
        page.wait_for_timeout(1000)
    end = page.evaluate(SHOWS)
    assert end["at"] == "%d / %d" % (PRESSES, PRESSES), (
        "the recording stopped early at %r" % end["at"])
    assert end["run"] == "play", "the bar still says %r at the end" % end["run"]
    assert end["step"], "Step was still pressable at the end of the recording"
    assert not thrown, "the board threw while playing a recording: %s" % thrown[:2]


def test_a_press_on_a_recording_is_refused_and_says_so(watched):
    """Watching is not taking over, and the board does not pretend otherwise.

    A DECISION SENT INTO A RECORDING would be a new game sharing a prefix with the one being
    watched, and two games under one name is the quiet kind of wrong. The server refuses it; what
    is tested here is that the refusal REACHES THE PERSON rather than being swallowed, and that
    the position does not move.

    Falsify: accept the press; refuse it silently; refuse it and leave the board somewhere else.
    """
    page, base, path, live, watch, thrown = watched
    watch()
    before = _step(page, "#pStep")
    offers = _ask(base, "/actions.json")["action"]
    assert offers, "the recording's position offers no turn, so there is nothing to press"
    page.evaluate("(id) => sendDecision('action', id)", offers[0]["decision_id"])
    page.wait_for_timeout(900)

    after = page.evaluate(SHOWS)
    assert after["at"] == before["at"], (
        "a press moved a recording from %r to %r" % (before["at"], after["at"]))
    assert after["occupancy"] == before["occupancy"], "a press changed the board being watched"
    assert "recording" in after["note"], (
        "the refusal did not reach the line: %r" % after["note"])
