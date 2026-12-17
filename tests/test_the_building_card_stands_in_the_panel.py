"""A building's words, driven through the real page, in the place they now stand.

THEY USED TO STAND IN THE DUTY FRAME ON THE SITE'S OWN SIDE. That took a rule about which frame
a site answers in, a lending arrangement for the two duties whose second frame is hidden, and two
places on the board where a card could appear. All of it went when the words moved into the round
panel -- so what is left to prove is that they arrive there, that the panel's head becomes the
building's name, and that the way back puts the round straight back.

AND THE BOX IS CHECKED HERE BECAUSE IT CANNOT BE CHECKED ANYWHERE ELSE. The word-size check
measures every building in the catalogue against the box a card gets, and a probe measuring some
other box is a number that describes nothing. It has to be the LAYOUT box: the board scales to
fit the window, so the panel's bounding rectangle reads 521 x 212 where its layout box is
607 x 247, and the words are laid out in the second of those.
"""

from __future__ import annotations

import json
import pathlib
import threading
import urllib.request

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
PAGE = REPO / "ui" / "board_v2" / "action_board" / "generated" / "action_board_v2.html"
CARD = "chapel"

SHOWS = """() => {
  const card = document.querySelector('#roundpanel .binfo');
  const box = card ? card.getBoundingClientRect() : null;
  const said = panelBox();
  return {
    showing: panelShowing(),
    inThePanel: !!card,
    inAFrame: !!document.querySelector('.art .binfo'),
    // THE FIT PROBE WEARS THE CARD'S OWN CLASS ON PURPOSE -- that is what makes it measure what
    // the card measures -- and it is parked off-screen on the body, so it is not a second card.
    anywhereElse: document.querySelectorAll('.binfo:not(#wordprobe)').length - (card ? 1 : 0),
    probeIsAPanel: !!document.querySelector('#wordprobe.binfo'),
    title: card ? (card.querySelector('.bititle') || {}).textContent : null,
    closes: card ? !!card.querySelector('.biclose') : null,
    roundTitle: (document.querySelector('#roundpanel .rptitle') || {}).textContent || null,
    facts: !!document.querySelector('#roundpanel .rpstand'),
    drawn: card ? [card.offsetWidth, card.offsetHeight] : null,
    onScreen: box ? [Math.round(box.width), Math.round(box.height)] : null,
    measured: [said.width, said.height],
    note: (document.getElementById('note') || {}).textContent || "",
    spills: card ? [...card.querySelectorAll('*')].map(e => {
      const k = e.getBoundingClientRect(), r = card.getBoundingClientRect();
      return [e.className, Math.round(k.bottom - r.bottom), Math.round(k.right - r.right)];
    }).filter(one => one[1] > 0 || one[2] > 0) : [],
    // AND WHERE THE CORNER PRESS SITS, which is placed from the box this guard is about: the
    // panel is 113 wider than the frame the card used to stand in, and nothing else would say
    // so -- a press laid out for the frame still fits, it just is not in the corner any more.
    corner: card ? [...card.children]
      .filter(e => /plate|press/.test(e.className))
      .map(e => Math.round(card.getBoundingClientRect().right - e.getBoundingClientRect().right))
      : []
  };
}"""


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
    _ask(base, "/start", {"player_count": 2, "seed": 606, "deterministic": True})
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
        page.wait_for_timeout(1700)
        yield page, base, thrown
        browser.close()
    server.shutdown()
    server.server_close()


def test_a_press_puts_the_card_in_the_panel_and_the_x_puts_the_round_back(board):
    """One place for a building's words, and one way out of it.

    THE PANEL'S HEAD BECOMES THE BUILDING'S NAME, because what is on screen is one object: a
    panel carrying a round's title over a building's words would be two titles in a box 247 tall.
    The round is named by the seat table and the board meanwhile, and comes back with the x.

    Falsify: leave the card in a duty frame; draw it twice; keep the round's title over it; lose
    the way out; leave the panel empty after closing.
    """
    page, base, thrown = board
    before = page.evaluate(SHOWS)
    assert not before["inThePanel"], "a card is up before anything was pressed"

    page.click('.bsite[data-building="%s"]' % CARD)
    page.wait_for_timeout(500)
    open_ = page.evaluate(SHOWS)
    assert open_["showing"] == "card", "the panel is showing %r" % open_["showing"]
    assert open_["inThePanel"], "the press did not put the words in the round panel"
    assert not open_["inAFrame"], "the words are still being drawn into a duty frame"
    assert open_["anywhereElse"] == 0, (
        "%d further cards stand elsewhere on the board" % open_["anywhereElse"])
    assert open_["probeIsAPanel"], (
        "the word-fit probe is no longer a card, so the count above is counting nothing and the "
        "fit is being measured in some other shape")
    assert open_["title"] == "Chapel", "the card is titled %r" % open_["title"]
    assert open_["roundTitle"] is None, (
        "the round is still titled %r over the card" % open_["roundTitle"])
    assert open_["closes"], "the card has no way out"

    page.click("#roundpanel .biclose")
    page.wait_for_timeout(400)
    shut = page.evaluate(SHOWS)
    assert not shut["inThePanel"], "the x left the card standing"
    assert shut["roundTitle"] or shut["showing"] == "opening", (
        "the panel came back empty: %s" % shut)
    assert not thrown, "the board threw while a card was read: %s" % thrown[:2]


def test_the_box_the_card_gets_is_the_box_the_fit_is_measured_against(board):
    """`panelBox` answers the box a card is actually laid out in.

    EVERY PIXEL OF DIFFERENCE IS ROOM THE WORD-SIZE CHECK HANDS OUT FOR NOTHING, in the forgiving
    direction, which is the dangerous one: the slider would call a size fine and the build cost
    would be off the bottom of the card.

    AND THE LAYOUT BOX IS NOT WHAT YOU SEE. The board scales to fit the window, so this reads the
    card's own offsetWidth rather than its bounding rectangle -- the first attempt at this guard
    compared the two and "found" a padding bug that was the scale.

    Falsify: measure the frame a card used to stand in; measure the column without its insets;
    compare the scaled rectangle, which disagrees with the layout box on every window.
    """
    page, base, thrown = board
    page.click('.bsite[data-building="%s"]' % CARD)
    page.wait_for_timeout(500)
    said = page.evaluate(SHOWS)
    assert said["drawn"] == said["measured"], (
        "the card is drawn %r and the fit is measured against %r"
        % (said["drawn"], said["measured"]))
    # ---- AND IT IS NOT A DUTY FRAME, which is the box this used to be measured against and is
    # 113 narrower: a card that fitted a frame is not the question any more.
    frame = page.evaluate("() => [GEO.slots.actionA.width, GEO.slots.actionA.height]")
    assert said["measured"] != frame, (
        "the fit is still measured against a duty frame %r" % frame)
    # ---- AND THE SCALE IS REAL, which is what makes the layout box the one worth measuring.
    assert said["onScreen"] != said["drawn"], (
        "the board is not scaled on this window, so this guard cannot tell a layout box from a "
        "rectangle and proves less than it says: %s" % said)
    # ---- AND NOTHING THE CARD CARRIES HANGS OUT OF IT, down to the cut inside a press.
    #
    # ASKED OF EVERY DESCENDANT AND NOT OF THE CHILDREN. This read the children alone and passed
    # over a hire cut hanging 15px below its own plate: `.mark` centres its image rather than
    # stretching it, so `height:100%` fell back to the cut's own aspect and a 77 x 100 cut came
    # out 65 tall in a 50px press. The plate was inside the card and the picture in it was not.
    #
    # AND THE PRESSES ARE PLACED FROM THE BOX THIS GUARD IS ABOUT, which changed when the words
    # moved: one laid out for a duty frame would sit 113px left of the corner it belongs in.
    assert said["spills"] == [], (
        "the card's own children hang outside it: %s" % said["spills"])
    assert said["corner"], (
        "this card carries no corner press, so where one would be placed is untested here")
    assert max(said["corner"]) < 30, (
        "a press sits %r from the card's right edge, so it was laid out for a box this card "
        "does not have" % said["corner"])
    assert not thrown, "the board threw while the card was measured: %s" % thrown[:2]


def test_a_press_while_a_round_end_is_up_is_refused_out_loud(board):
    """The record keeps the panel, and the board says why rather than doing nothing.

    A ROUND END IS THE ONE THING HERE TOLD OVER TIME, so a card arriving on top would have to
    lose the telling or resume it later. A press that quietly opened nothing would look exactly
    like a press the board had missed, which is the one fault this can have -- so it reaches the
    note line, in geometry's own words.

    AND THE OPENING IS NOT ONE OF THOSE, which the test above shows by pressing during it: that
    panel has nothing in flight, so a card covers it and gives it straight back.

    Falsify: open the card over the record; swallow the refusal; refuse and say nothing; keep
    refusing after the round end is answered.
    """
    page, base, thrown = board
    for _ in range(40):
        if (_ask(base, "/round_end.json") or {}).get("kind") == "round_end":
            break
        offers = _ask(base, "/actions.json")["action"]
        assert offers, "the game ran out of turns before a round ended"
        page.evaluate("(id) => sendDecision('action', id)", offers[0]["decision_id"])
        page.wait_for_timeout(420)
    page.wait_for_timeout(400)
    assert page.evaluate(SHOWS)["showing"] == "record", "no round end was reached"

    page.click('.bsite[data-building="%s"]' % CARD)
    page.wait_for_timeout(400)
    said = page.evaluate(SHOWS)
    assert not said["inThePanel"], "a card opened over the record"
    assert said["roundTitle"], "the record lost its title to the press"
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_geo", REPO / "ui" / "board_v2" / "action_board" / "geometry.py")
    geo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(geo)
    assert said["note"].endswith(geo.LINES["cardDuringRoundEnd"].replace("%s", "Chapel")), (
        "the refusal did not reach the line in geometry's words: %r" % said["note"][-120:])
    assert not thrown, "the board threw while a press was refused: %s" % thrown[:2]
