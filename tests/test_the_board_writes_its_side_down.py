"""What the board did, in the game's own recording, driven through the real page.

THE TRANSCRIPT IS ONE SIDE OF A GAP AND THIS IS THE OTHER. A transcript says what the engine was
told. It has no idea what was pressed, what the board was showing when it was pressed, or what
the board believed it was sending -- and the faults worth chasing live exactly there: a card lit
in a seat's colour and a price on the line, against a decision that hires nothing.

DRIVEN RATHER THAN READ. Whether the page CALLS a reporter is a thing the source can be asked;
whether a press on the real board reaches a file on disk is not, and that is the claim. The
server is real, the page is real, the key is pressed, and what comes back is read off the file.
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
PLAYERS = 2


def _ask(base, path, body=None):
    request = urllib.request.Request(
        base + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as got:
        return json.load(got)


@pytest.fixture(scope="module")
def built_page():
    if not BUILD.is_file():
        pytest.skip("the action board generator is not in this checkout")
    done = subprocess.run([sys.executable, str(BUILD)], capture_output=True, text=True,
                          cwd=str(REPO), env={**os.environ, "PYTHONPATH": str(REPO)})
    if done.returncode != 0:
        pytest.fail("the board page failed to build:\n%s" % done.stderr.strip()[-2000:])
    return PAGE


@pytest.fixture()
def board(built_page, tmp_path, monkeypatch):
    """A served game, a real browser on it, and a folder of its own to record into."""
    sync_api = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")
    from tools.board_server import recording
    from tools.board_server.server import serve

    folder = tmp_path / "played"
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
        page.wait_for_timeout(1500)
        yield page, base, folder, thrown, recording
        browser.close()
    server.shutdown()
    server.server_close()


def _only(folder: pathlib.Path):
    files = sorted(folder.glob("*.jsonl"))
    assert len(files) == 1, "the game left %d recordings" % len(files)
    return files[0]


def test_a_press_on_the_real_board_reaches_the_file(board):
    """Every turn sent, with what the board was showing beside what it sent.

    THE PAIR IS THE WHOLE DIAGNOSIS. A decision id alone says what the engine got; what the board
    was showing alone says what you were looking at. Neither one catches a board that lit a card
    in your colour and then sent a turn that hires nothing -- only the two on one line do, which
    is why they are written together on the press rather than reconstructed afterwards.

    Falsify: report nothing; report the decision without what was showing; report after the
    position has already changed, so the pair describes two different moments.
    """
    page, base, folder, thrown, recording = board
    for _ in range(3):
        offers = _ask(base, "/actions.json")["action"]
        if not offers:
            break
        page.evaluate("(id) => sendDecision('action', id)", offers[0]["decision_id"])
        page.wait_for_timeout(700)
    assert not thrown, "the board threw while being driven: %s" % thrown[:2]

    said = recording.read(_only(folder))
    sent = [one for one in said["events"] if one["kind"] == "sent"]
    assert len(sent) == 3, "three turns were pressed and %d were reported" % len(sent)
    for one in sent:
        assert one["decision_id"], "a sent line names no decision: %s" % one
        assert "showing" in one, "a sent line says what went and not what was on screen: %s" % one
        # THE DUTY, THE BOX AND THE TITHE. A hire used to be the fourth, while a turn carried
        # one; it is a step of its own now and is in the game's line, not the board's.
        for half in ("duty", "slot", "tithe"):
            assert half in one["showing"], (
                "the board did not say what it was showing for %r: %s" % (half, one["showing"]))
        assert isinstance(one["after"], int), "a sent line is not anchored to the game: %s" % one
    # ---- AND THE DECISIONS ARE IN THE FILE BESIDE THEM, which is what makes the two readable
    # together: the board's side annotates the game's rather than replacing it.
    assert len(said["decisions"]) >= 3, (
        "the game's own decisions are not in the file: %d" % len(said["decisions"]))


def test_marking_a_moment_through_the_key_and_the_box(board):
    """`m`, type, Return -- and the mark is in the file with where the game stood.

    A RECORDING IS WORTH MUCH MORE WITH THE SENTENCE PINNED TO THE MOVE than with the same
    sentence in a message somebody has to map back onto it.

    AND A BARE MARK IS THE CASE THAT MATTERS, which is why Return on an empty box files one:
    something has just gone wrong and you want it flagged before the moment slides.

    Falsify: swallow the key; leave the box open after Return; file a mark with no anchor; make
    an empty mark do nothing.
    """
    page, base, folder, thrown, recording = board
    offers = _ask(base, "/actions.json")["action"]
    page.evaluate("(id) => sendDecision('action', id)", offers[0]["decision_id"])
    page.wait_for_timeout(700)

    page.keyboard.press("m")
    page.wait_for_timeout(150)
    assert page.evaluate("() => !document.getElementById('mark').hidden"), (
        "pressing m did not open the box")
    assert page.evaluate("() => document.activeElement.id") == "markText", (
        "the box opened without the cursor in it, so the first letters would go to the board")
    page.keyboard.type("the Chapel did not take")
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    assert page.evaluate("() => document.getElementById('mark').hidden"), (
        "the box stayed open after the mark was filed")
    assert "marked" in page.evaluate("() => document.getElementById('note').textContent"), (
        "nothing said the mark had landed, which is the one failure this feature has")

    # ---- AND A BARE ONE, WHICH IS THE PRESS YOU MAKE WHEN THERE IS NO TIME TO WRITE.
    page.keyboard.press("m")
    page.wait_for_timeout(150)
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    assert not thrown, "the board threw while marking: %s" % thrown[:2]

    marks = [one for one in recording.read(_only(folder))["events"] if one["kind"] == "marked"]
    assert len(marks) == 2, "two marks were made and %d are in the file" % len(marks)
    assert marks[0]["text"] == "the Chapel did not take", (
        "the mark lost its words: %r" % marks[0]["text"])
    assert marks[1]["text"] == "", "a bare mark was not filed: %r" % marks[1]["text"]
    for one in marks:
        assert isinstance(one["after"], int), "a mark is not anchored to the game: %s" % one
        assert "said" in one, (
            "a mark does not carry what the line was saying, which is half of what it is for")


def test_escape_puts_the_box_away_without_marking(board):
    """A box opened by accident is closed without leaving a line behind.

    Falsify: file on Escape; leave the box open; let Escape reach the board behind it.
    """
    page, base, folder, thrown, recording = board
    page.keyboard.press("m")
    page.wait_for_timeout(150)
    page.keyboard.type("never mind")
    page.keyboard.press("Escape")
    page.wait_for_timeout(250)
    assert page.evaluate("() => document.getElementById('mark').hidden"), (
        "Escape did not put the box away")
    marks = [one for one in recording.read(_only(folder))["events"] if one["kind"] == "marked"]
    assert not marks, "Escape filed a mark anyway: %s" % marks
