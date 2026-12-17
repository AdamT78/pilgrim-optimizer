"""What the board says and shows while a round end is being told, driven through the real page.

TWO FAULTS WITH ONE CAUSE, both reported from play. The panel titled round 1's record "Round 2",
and a building arriving in round 2 turned live on the stack the instant the press came back --
seconds before the panel announced it, under a record of the round before it. Both because the
board drew the round it had been HANDED over a record of the round that had just closed: a round
end is asked about after the engine has advanced.

DRIVEN RATHER THAN READ. That the page calls `shownRound` is a thing the source can be asked.
What the title says while a record is up, whether the arriving building is still grey under it,
and whether both move on together when the question is answered are not -- so the server is real,
the page is real, the presses are real, and the answers are read off the board.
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
SEED = 606

# WHAT THE BOARD SAYS ABOUT THE ROUND IT IS DRAWING, asked of the page rather than worked out
# here: `shownRound` is the one place that answers it and these guards are about what it answers.
SHOWS = """() => ({
  title: (document.querySelector('#roundpanel .rptitle')||{}).textContent || null,
  record: !!document.querySelector('#roundpanel .rpblock'),
  shownRound: shownRound(),
  shownSeason: shownSeason(),
  positionRound: BUILDINGS && BUILDINGS.round,
  recordRound: ROUND_END && ROUND_END.round,
  newLive: (function(){ var b = newLiveBuilding(); return b ? b.id : null; })(),
  upcoming: [...document.querySelectorAll('.bsite.upcoming')].map(e => e.dataset.building),
  arrived: (function(){
    var out = {}, rows = (BUILDINGS && BUILDINGS.rows) || [];
    rows.forEach(function(r){ out[r.id] = arrivedYet(r); });
    return out;
  })()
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
def board(tmp_path, monkeypatch):
    """A served game and a real browser on it, recording into a folder of its own."""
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
    _ask(base, "/start", {"player_count": PLAYERS, "seed": SEED, "deterministic": True})

    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as trouble:                       # noqa: BLE001 -- no browser installed
            server.shutdown()
            pytest.skip("chromium is not available: %s" % trouble)
        page = browser.new_page(viewport={"width": 2039, "height": 1200})
        thrown: list = []
        page.on("pageerror", lambda problem: thrown.append(str(problem).split("\n")[0]))
        yield page, base, thrown
        browser.close()
    server.shutdown()
    server.server_close()


def _press(page, base):
    """One turn taken on the board itself, which is the path both faults were on."""
    offers = _ask(base, "/actions.json")["action"]
    assert offers, "the position offers no turn to press"
    page.evaluate("(id) => sendDecision('action', id)", offers[0]["decision_id"])
    page.wait_for_timeout(500)


def _hurry_to_round(base, wanted):
    """Turns taken through the server alone, to get a long game to the round worth watching."""
    for _ in range(400):
        if int(_ask(base, "/buildings.json")["round"]) >= wanted:
            return True
        offers = _ask(base, "/actions.json")["action"]
        if not offers:
            return False
        _ask(base, "/decide", {"kind": "action", "decision_id": offers[0]["decision_id"]})
    return False


def _to_the_record(page, base, round_number):
    """Press on the board until the record of that round is the one being drawn."""
    for _ in range(30):
        said = _ask(base, "/round_end.json")
        if said.get("kind") == "round_end" and said.get("round") == round_number:
            return True
        _press(page, base)
    return False


def test_the_record_is_titled_with_the_round_that_ended(board):
    """And the building arriving with the next round is still grey underneath it.

    THE ANNOUNCEMENT AND THE COLOUR AGREE NOW. The panel says a building is arriving; the stack
    turns it live when the record is done and that round actually starts. They used to contradict
    each other by about eight seconds, in the direction that makes the announcement pointless.

    Falsify: title from the position; turn the arriving building live on the press; leave it grey
    after the answer, which would make every arrival a round late.
    """
    page, base, thrown = board
    page.goto(base + "/")
    page.wait_for_timeout(1600)
    assert _to_the_record(page, base, 2), "the game never reached the end of round 2"

    said = page.evaluate(SHOWS)
    assert said["record"], "no record is being drawn, so there is nothing to title"
    # ---- THE TWO NUMBERS DIFFER, which is what makes the rest of this worth asserting.
    assert said["positionRound"] == 3 and said["shownRound"] == 2, (
        "the position stands in round %r and the board is showing round %r"
        % (said["positionRound"], said["shownRound"]))
    assert said["title"] == "Round 2 \u00b7 Spring", (
        "the record of round 2 is titled %r" % said["title"])
    # ---- AND THE BUILDING THE PANEL IS ANNOUNCING HAS NOT ARRIVED ON THE STACK.
    arriving = said["newLive"]
    assert arriving, "the panel announces no new live building at the end of round 2"
    assert said["arrived"][arriving] is False, (
        "%s is live on the stack while the record announcing it is still being told" % arriving)
    assert arriving in said["upcoming"], (
        "%s is not drawn as waiting, so nothing on the stack says it has yet to arrive"
        % arriving)

    # ---- THE QUESTION ANSWERED, AND BOTH MOVE ON TOGETHER.
    _press(page, base)
    page.wait_for_timeout(700)
    after = page.evaluate(SHOWS)
    assert after["title"] == "Round 3 \u00b7 Spring", (
        "the board went on to round 3 and is titled %r" % after["title"])
    assert after["arrived"][arriving] is True, (
        "%s is still grey in the round it arrives in" % arriving)
    assert arriving not in after["upcoming"], (
        "%s is still drawn as waiting in the round it arrives in" % arriving)
    assert not thrown, "the board threw while a round ended: %s" % thrown[:2]


def test_the_record_that_closes_a_season_keeps_that_season(board):
    """Round 6's end reads "Round 6 - Spring" and not "Round 7 - Summer".

    THE SHARPEST CASE, because a season end advances the season inside the very sequence the panel
    is drawing: the record was titled with the season that had not started yet, over a picture of
    the season that had just ended.

    Falsify: title from the position's season; step every record's season back, which is wrong in
    the five rounds out of six that close no season.
    """
    page, base, thrown = board
    # THE FIRST FIVE ROUNDS TAKEN THROUGH THE SERVER, because what is being measured is one press
    # and the board does not need to have watched the rest of the game to draw it.
    assert _hurry_to_round(base, 6), "the game never reached round 6"
    page.goto(base + "/")
    page.wait_for_timeout(1600)
    assert _to_the_record(page, base, 6), "the game never reached the end of round 6"

    said = page.evaluate(SHOWS)
    assert said["record"], "no record is being drawn at the end of round 6"
    assert (said["positionRound"], said["shownRound"]) == (7, 6), (
        "the position stands in round %r and the board is showing round %r"
        % (said["positionRound"], said["shownRound"]))
    assert said["shownSeason"] == 1, (
        "the record that closed Spring is being drawn as season %r" % said["shownSeason"])
    assert said["title"] == "Round 6 \u00b7 Spring", (
        "the record that closed Spring is titled %r" % said["title"])
    assert not thrown, "the board threw while a season ended: %s" % thrown[:2]
