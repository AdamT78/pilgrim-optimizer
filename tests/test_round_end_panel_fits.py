"""The round end's panel is cut to the Alms table and cannot grow, so the record has to fit.

WHY A BROWSER AND NOT A NODE RUN. Everything else about this panel is arithmetic that can be
driven without a layout -- which part is drawn, what it says, which block it lands in. Whether the
five blocks FIT is not: the record is a two-column flow inside a box 247 tall, and only a browser
knows how deep a block of two lines in Georgia at 15px actually is.

AND SPILLING IS THE FAILURE, NOT OVERFLOWING. A multicol that runs out of room does not clip and
does not scroll: it opens a THIRD column, off the right edge of the panel, and what is left of the
record is simply not on the board. Nothing throws, nothing logs, and the panel looks like a layout
bug rather than a full one. The width is the honest test -- see `spills` below.

THE STATES DRIVEN HERE ARE THE FULLEST A ROUND END HAS. A season end is the only round that gives
Season End two lines instead of none; the cap speaks on top of it; and the two pauses put a
question in the last block. The combination of all of them is the deepest the record ever gets,
and it is the one nobody plays often enough to find by looking.
"""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
BUILD = REPO / "ui" / "board_v2" / "action_board" / "generate_action_board_v2.py"
PAGE = REPO / "ui" / "board_v2" / "action_board" / "generated" / "action_board_v2.html"
FEED = REPO / "pilgrim" / "io" / "board" / "round_end.py"


def _walks_under() -> int:
    """Which of the book's steps the engine files a neutral walk under, read from the engine.

    READ AND NOT WRITTEN DOWN. What this file needs is the value the page will really be handed;
    a literal here would be a second opinion about it, and a second opinion is how the walk came
    to be filed under a number and matched against a heading with every guard green. The number's
    meaning is pinned against played games in tests/test_board_round_end_reading.py.

    SOURCE TEXT RATHER THAN AN IMPORT, because this file is also driven against a page served
    outside the tree, where the engine is not importable and a stub would be the same second
    opinion wearing the engine's name.
    """
    filed = re.search(r"MOVES = \{\s*EventType\.DUMMY_ACOLYTE_MOVE: \((\d+),",
                      FEED.read_text(encoding="utf-8"))
    assert filed, "the engine no longer files the neutral walk under a numbered step"
    return int(filed.group(1))


def _part(key: str, spoke: bool, **extra) -> dict:
    part = {"key": key, "status": "inert" if key == "trade_route_income" else "runs",
            "spoke": spoke, "absent": False, "asking": False, "who": None, "placed": False,
            "discs": None}
    part.update(extra)
    return part


def _reading(*, season: bool, excess: bool, neutrals: bool, box_asks: bool,
             box_spoke: bool = False) -> dict:
    """A live reading in the shape pilgrim/io/board/round_end.py publishes.

    BUILT HERE RATHER THAN PLAYED FOR. The fullest state wants a season end, the cap and a pause
    at once, and no seed reaches all three to order -- the point of this file is the deepest
    record the panel can be handed, not a game that happens to produce it. What the engine really
    publishes is held against this shape in tests/test_board_round_end_reading.py.
    """
    # THE BOX RESOLVING AND THE MARKER BEING AWARDED ARE NOT ALTERNATIVES, which is what this
    # line says on its own. They are a SEQUENCE and they land in the same block: the Box answers,
    # the marker is awarded, and who begins is still to choose -- three lines and a row of
    # buttons where every case in this file drew two lines. `box_spoke` is how a case asks for
    # the state a played round actually reaches, and it is the one that spilled.
    marker = not box_asks
    return {
        "live": True, "waiting": "player", "moves": [],
        "asking": "Confession Box" if box_asks else "Start player",
        "steps": [
            {"n": 1, "name": "Excess", "state": "done", "word": "Resolved",
             "parts": [_part("excess_cap", excess)]},
            {"n": 2, "name": "Ship", "state": "done", "word": "Resolved",
             "parts": [_part("round_advance", True)]},
            {"n": 3, "name": "Season End", "state": "done", "word": "Resolved",
             "parts": [_part("alms_season_end", season, placed=season,
                             discs=[3, 2, 4, 1] if season else None,
                             who="player_two" if season else None),
                       _part("dummy_season_move", season and neutrals, absent=not neutrals)]},
            {"n": 4, "name": "Merchant", "state": "done", "word": "Resolved",
             "parts": [_part("merchant_advance", True), _part("trade_route_income", False)]},
            {"n": 5, "name": "Start Player", "state": "live", "word": "Decision",
             "parts": [_part("confession_boxes", box_spoke, asking=box_asks),
                       _part("first_player_marker", marker),
                       _part("start_player_selection", False, asking=marker)]},
        ],
    }


# EVERY COMBINATION THAT CHANGES THE RECORD'S DEPTH, named by what it is.
CASES = [
    ("an ordinary round", dict(season=False, excess=False, neutrals=True, box_asks=False)),
    ("the cap took something", dict(season=False, excess=True, neutrals=True, box_asks=False)),
    ("a season end", dict(season=True, excess=False, neutrals=True, box_asks=False)),
    ("a season end and the cap", dict(season=True, excess=True, neutrals=True, box_asks=False)),
    ("a full table", dict(season=True, excess=True, neutrals=False, box_asks=False)),
    ("the Box is asking", dict(season=True, excess=True, neutrals=True, box_asks=True)),
]

MEASURE = """(reading) => {
  S.players = 2;
  ROUND_END_SAID = reading;
  ROUND_END = roundEndFrom(reading);
  draw();
  drawCanvas();
  const rec = document.getElementById("roundrec");
  if (!rec) { return {missing: true}; }
  const top = rec.getBoundingClientRect().top;
  let deepest = 0;
  Array.prototype.forEach.call(rec.children, (block) => {
    const bottom = block.getBoundingClientRect().bottom - top;
    if (bottom > deepest) { deepest = bottom; }
  });
  return {
    blocks: rec.children.length,
    // AN OVERFLOWING MULTICOL SPILLS SIDEWAYS, so width is what says it did not fit.
    spills: rec.scrollWidth > rec.clientWidth + 1,
    free: Math.round(rec.clientHeight - deepest),
    text: rec.innerText
  };
}"""


@pytest.fixture(scope="module")
def built_page(tmp_path_factory):
    """The board page, built once. It is an 8 MB page; building it per case would dominate."""
    if not BUILD.is_file():
        pytest.skip("the action board generator is not in this checkout")
    done = subprocess.run([sys.executable, str(BUILD)], capture_output=True, text=True,
                          cwd=str(REPO), env={**os.environ, "PYTHONPATH": str(REPO)})
    if done.returncode != 0:
        pytest.fail("the board page failed to build:\n%s" % done.stderr.strip()[-2000:])
    assert PAGE.is_file(), "the generator reported success and wrote no page"
    return PAGE


@pytest.fixture(scope="module")
def panel(built_page):
    sync_api = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as trouble:                       # noqa: BLE001 -- no browser installed
            pytest.skip("chromium is not available: %s" % trouble)
        page = browser.new_page(viewport={"width": 2039, "height": 1200})
        page.goto(built_page.as_uri())
        page.wait_for_timeout(1500)
        yield page
        browser.close()


def _measured(panel, **flags) -> dict:
    return panel.evaluate(MEASURE, _reading(**flags))


def test_the_record_fits_in_every_state_a_round_end_has(panel):
    """No state of the panel pushes the record into a third column.

    Falsify: deepen a block -- a second line on the Merchant, a third on Start Player; take the
    `column-fill: auto` off so the browser balances and reflows; give the panel a smaller height
    than the Alms table's.
    """
    for name, flags in CASES:
        got = _measured(panel, **flags)
        assert not got.get("missing"), "the panel drew no record at all"
        assert not got["spills"], (
            "%s pushes the record off the panel; what is drawn is %r" % (name, got["text"]))
        assert got["blocks"] == 5, (
            "%s drew %d blocks, and all five steps keep one" % (name, got["blocks"]))
        assert got["free"] >= 0, "%s overruns the record by %dpx" % (name, -got["free"])


def test_the_fullest_round_end_still_leaves_the_panel_room(panel):
    """And it fits with room to spare, so the next line added is not the one that breaks it.

    A RECORD THAT FITS BY A PIXEL IS A RECORD THAT DOES NOT FIT. Georgia is not the only face
    this could render in -- a viewer without it falls back to Times, which sets wider -- and a
    panel that passes here and spills on somebody's machine is the failure this file exists to
    stop. Twenty pixels is a line's worth of margin, which is the honest unit.

    Falsify: fill the record to the brim and call it fitting.
    """
    deepest = min(_measured(panel, **flags)["free"] for _name, flags in CASES)
    assert deepest >= 20, (
        "the fullest round end leaves %dpx, which is less than a line of slack" % deepest)


def test_a_step_with_nothing_to_say_still_keeps_its_block(panel):
    """All five blocks, always, so the columns never reflow mid-sequence.

    A step that vanished when it did nothing would move every block after it between one round
    and the next -- the two columns would re-split, and the eye reads that as the panel
    rearranging itself rather than as the game moving on.

    Falsify: draw only the steps that spoke.
    """
    quiet = _measured(panel, season=False, excess=False, neutrals=True, box_asks=False)
    full = _measured(panel, season=True, excess=True, neutrals=True, box_asks=False)
    assert quiet["blocks"] == full["blocks"] == 5
    assert "SEASON END" in quiet["text"].upper(), (
        "a season end that did not happen left the panel: %r" % quiet["text"])
    assert "No Pilgrimage site reached" in quiet["text"], (
        "a quiet step says nothing at all rather than saying it was quiet")


def test_the_neutral_groups_line_is_the_only_one_a_table_can_lose(panel):
    """At four seats the groups have no line; everything else is drawn at every table.

    AND THE LINE IS GONE BECAUSE THE STEP NEVER SPOKE, not because the panel took it out. At a
    full table the engine moves no neutral acolyte, so the part is silent and silence draws
    nothing -- the feed's `absent` says the same thing a second way and the drawing does not read
    it. What this holds is the outcome: one line leaves and no other does.

    Falsify: draw the line at a table with no neutral acolytes; drop a different line instead.
    """
    seated = _measured(panel, season=True, excess=True, neutrals=True, box_asks=False)
    full_table = _measured(panel, season=True, excess=True, neutrals=False, box_asks=False)
    assert "Neutral acolytes move" in seated["text"]
    assert "Neutral acolytes move" not in full_table["text"], (
        "a table with no neutral acolytes still draws their line")
    lost = set(_lines(seated)) - set(_lines(full_table))
    assert lost == {"Neutral acolytes move"}, "%r left the panel as well" % (lost,)


def test_a_step_that_is_still_asking_prints_the_question_and_not_a_result(panel):
    """The live block carries its question; it does not report the answer it is waiting for.

    THE TWO PAUSES ARE DIFFERENT QUESTIONS and the parts behind them have different results. A
    panel that printed "Start player named" while it was still asking who begins would be
    answering, which is the one thing a record must not do.

    THE START PLAYER HAS NO QUESTION LINE OF ITS OWN ANY MORE, because its seat line is the
    question -- see test_the_start_player_is_asked_once_and_not_twice. What is held here is the
    half that matters either way: neither pause reports the answer it is waiting for.

    Falsify: draw an asking part as a landed result; print both; print neither.
    """
    box = _measured(panel, season=True, excess=True, neutrals=True, box_asks=True)
    start = _measured(panel, season=True, excess=True, neutrals=True, box_asks=False)
    assert "Use the Confession Box?" in box["text"]
    assert "Confession Box resolved" not in box["text"], (
        "the panel reports the Box as resolved while it is asking about it")
    assert "Start player named" not in start["text"], (
        "the panel names a start player while it is asking who it is")
    # AND THE MARKER IS AWARDED BEFORE ONE IS ASKED FOR AND NOT BEFORE THE OTHER.
    assert "First player marker awarded" in start["text"]
    assert "First player marker awarded" not in box["text"], (
        "the marker is drawn as awarded at the pause that comes before it")


def test_the_panel_names_a_seat_the_way_the_seat_table_does(panel):
    """"Player 2", which is the board's own label, not a second spelling of a seat.

    THE FEED HANDS OVER THE ENGINE'S OWN WINNER -- `player_two` -- and the board has one table
    that turns a seat into a name. A panel with its own would call the same player something the
    seat table beside it does not, which is a disagreement the player sees and nothing reports.

    Falsify: print the engine's id; invent a second spelling; print the line with no seat at all.
    """
    season = _measured(panel, season=True, excess=False, neutrals=True, box_asks=False)
    labels = panel.evaluate("() => GEO.players.map(p => p.label)")
    assert "%s leads the Alms table" % labels[1] in season["text"], (
        "the Alms leader is named %r" % season["text"])
    assert "player_two" not in season["text"], "the engine's own id reached the panel"


def _lines(measured: dict) -> list[str]:
    return [line.strip() for line in measured["text"].split("\n") if line.strip()]


# THE OFFERS AND THE BOX'S ROW, which is what an answer is worded from. Stubbed at the two
# boundaries the page reads them across, so the question here stays "does it fit".
_ASKING = """([reading, seat, offers]) => {
  S.players = 4;
  BETWEEN = {phase: "x", line: null, seat: seat};
  LEGAL = {action: offers, questions: {}};
  BUILDINGS.rows = (BUILDINGS.rows || []).filter(r => r.id !== "confession_box").concat([
    {id: "confession_box", hireCost: 1, hireResource: "silver", payableTo: "bank",
     payableToSeat: null, usable: true, sourceType: "live_market_hire"}]);
  ROUND_END_SAID = reading;
  ROUND_END = roundEndFrom(reading);
  draw();
  drawCanvas();
  const rec = document.getElementById("roundrec");
  const box = document.getElementById("roundpanel").getBoundingClientRect();
  const rr = rec.getBoundingClientRect();
  // OUTSIDE THE PANEL, AND NOT MERELY DEEP.
  //
  // A multicol that overflows puts the next block in a column that is not there, and a block at
  // the TOP of column three has a small bottom -- so a depth measurement reads it as fitting
  // with room to spare. `scrollWidth` did not see it either. This is what a played game saw:
  // the only button it had, 244px to the right of the panel, with every guard here green.
  let outside = [], deepest = 0;
  Array.prototype.forEach.call(rec.children, (block) => {
    const at = block.getBoundingClientRect();
    if (at.right > box.right + 1 || at.bottom > box.bottom + 1 || at.left < box.left - 1) {
      outside.push((block.querySelector(".rpbhead") || {}).textContent || "?");
    }
    deepest = Math.max(deepest, Math.round(at.bottom - rr.top));
  });
  return {spills: outside.length > 0 || rec.scrollWidth > rec.clientWidth + 1,
          outside: outside,
          free: Math.round(rec.clientHeight - deepest),
          buttons: Array.prototype.map.call(rec.querySelectorAll(".rpasks button"),
                                            b => b.textContent),
          text: rec.innerText};
}"""


def _box_offers():
    return [{"type": "StartPlayerConfessionBoxAction", "decision_id": "d",
             "fields": {"use": False, "source": None}},
            {"type": "StartPlayerConfessionBoxAction", "decision_id": "m",
             "fields": {"use": True, "source": "market"}}]


def _seat_offers(seats=4):
    return [{"type": "StartPlayerSelectionAction", "decision_id": "sp:%d" % i,
             "fields": {"chosen_start_player": i}} for i in range(seats)]


def test_a_question_and_its_answers_fit_in_the_block_that_asks_them(panel):
    """The two pauses, with their buttons, at the fullest round end there is.

    THIS IS WHERE THE PANEL IS DEEPEST. A season end gives Season End two lines, the cap speaks
    on top of it, and the live block carries a seat line, a question and a row of answers -- four
    at a full table, because the start player may be any chair. If anything in this panel pushes
    the record into a third column it is this.

    IT ALREADY HAS ONCE. The start-player block printed its seat line AND its question -- "Player
    2 decides who starts the next round" over "Who begins the next round?", one thing said twice
    -- and the second of them cost a line the block did not have. The question went; the seat
    line was always the better half.

    Falsify: give the live block another line; put the question back beside the seat line; widen
    a button label past its column.
    """
    for name, flags, seat, offers, asking in (
            ("the Box, four seats", dict(season=True, excess=True, neutrals=True, box_asks=True),
             1, _box_offers(), "Use the Confession Box?"),
            ("the start player, four seats",
             dict(season=True, excess=True, neutrals=True, box_asks=False),
             1, _seat_offers(), None),
            # AND THE DEEPEST THERE IS, WHICH A PLAYED GAME MADE AND THIS FILE DID NOT.
            #
            # The Box ANSWERED and then the marker was awarded and then the seat was asked --
            # three lines in the live block, over a season end, with four buttons under them.
            # Reported from a game that sat stuck with that block in a third column, off the
            # side of the board, every case here green.
            ("the Box answered, then the start player, four seats",
             dict(season=True, excess=True, neutrals=True, box_asks=False, box_spoke=True),
             1, _seat_offers(), None),
            ("the same at two seats, where the groups walk",
             dict(season=True, excess=True, neutrals=True, box_asks=False, box_spoke=True),
             1, _seat_offers(2), None)):
        got = panel.evaluate(_ASKING, [_reading(**flags), seat, offers])
        assert not got["spills"], (
            "%s pushes %s off the panel; what is drawn is %r"
            % (name, ", ".join(got["outside"]) or "the record", got["text"]))
        assert got["buttons"], "%s drew a question with no way to answer it" % name
        # AND WITH THE FILE'S OWN MARGIN, which is a line's worth. A record that fits by a pixel
        # is a record that does not fit: Georgia is not the only face this can render in.
        assert got["free"] >= 20, (
            "%s fits with %dpx to spare, which is less than a line" % (name, got["free"]))
        if asking:
            assert asking in got["text"], "%s lost its question" % name


def test_the_start_player_is_asked_once_and_not_twice(panel):
    """The seat line carries the question, so no second line repeats it.

    Falsify: print the question beside the seat line again.
    """
    got = panel.evaluate(_ASKING, [
        _reading(season=True, excess=True, neutrals=True, box_asks=False), 1, _seat_offers()])
    assert "decides who starts the next round" in got["text"]
    assert "Who begins the next round?" not in got["text"], (
        "the start player is asked twice over: %r" % got["text"])


# AND A FIGURE ON THE ALMS TABLE FOR THE SEAT THE SEASON END NAMES. `_reading` names player_two,
# the second chair, so the count set below is the second row's; the recording behind the page
# carries Alms counts of its own, which is why the others are cleared rather than trusted.
_TELL = """([reading, seat]) => {
  S.players = 3;
  SEATS.seats.forEach(function(row){ row.almsTable = 0; });
  SEATS.seats[1].almsTable = 1;
  LIVE_FACES = [null, "north", "north_east", "east", "south_east", "south", "south_west",
                "west", "north_west"];
  LIVE_DUMMIES = {north_east: 1, south_east: 1, east: 1, south_west: 1, west: 1, north_west: 1};
  BETWEEN = {phase: "x", line: null, seat: seat};
  LEGAL = {action: [], questions: {}};
  ROUND_END_SAID = reading;
  ROUND_END = roundEndFrom(reading);
  draw();
  drawCanvas();
  narrateRoundEnd();
  return true;
}"""

_SEEN = """() => {
  const rec = document.getElementById("roundrec");
  return {told: ROUND_END_TOLD,
          blocks: rec.querySelectorAll(".rpblock").length,
          shown: rec.querySelectorAll(".rpblock:not(.untold)").length,
          skip: !!document.querySelector(".rpskip"),
          walkers: document.querySelectorAll(".walkfig").length,
          merchant: S.merchant,
          almsOn: document.querySelectorAll("#alms .am-space.am-on").length,
          // WHICH ROW EACH DISC STANDS ON, read off the track rather than off the state: the
          // row's own number is printed beside it, so this is what a player can see.
          discRows: Array.prototype.map.call(
            document.querySelectorAll("#alms .am-trk .am-step"),
            (row) => [row.querySelector(".am-i").textContent,
                      row.querySelectorAll(".am-disc").length]).filter((r) => r[1] > 0),
          spills: rec.scrollWidth > rec.clientWidth + 1};
}"""


def _beat(panel) -> int:
    """The telling's beat, asked of the page.

    WRITTEN HERE IT WOULD BE A SECOND COPY OF A TEMPO THAT HAS CHANGED TWICE. These guards are
    about the ORDER things happen in, not about how long a beat is, so the one number they wait
    on comes from the page -- and `test_a_round_end_is_told_a_step_at_a_time_and_a_beat_apart`
    is where the tempo itself is pinned.
    """
    return int(panel.evaluate("() => ROUND_END_BEAT"))


def _telling(season=True, excess=True):
    """A live round end with everything to show, and the movements to show it with.

    THE STEP A MOVEMENT NAMES IS TAKEN FROM THE ENGINE AND NOT WRITTEN DOWN HERE. This mock used
    to say `"step": "Season End"`, which the engine has never published -- it names the book's
    number -- and the page agreed with the mock rather than with the engine, so the groups stood
    still through every telling with these guards green. See MOVES in pilgrim/io/board/round_end.py.
    """
    reading = _reading(season=season, excess=excess, neutrals=True, box_asks=True)
    reading["moves"] = [
        {"step": _walks_under(), "what": "neutral", "group": "north_group", "from": 2, "to": 4},
        {"step": _walks_under(), "what": "neutral", "group": "south_group", "from": 6, "to": 8},
    ]
    for step in reading["steps"]:
        for part in step["parts"]:
            part.setdefault("from", None)
            if part["key"] == "merchant_advance":
                part["from"] = "produce"
    return reading


def test_a_round_end_is_told_one_step_at_a_time(panel):
    """The blocks arrive in the book's order, and all five are laid out from the first frame.

    THE RECORD IS TWO COLUMNS FILLED IN ORDER, so a block that APPEARS would re-split them --
    everything after it jumping to the other column, which reads as the panel rearranging itself
    rather than as a round end being told. All five are present throughout and hidden until told.

    Falsify: render only what has been told; hide with display:none; tell them out of order.
    """
    panel.evaluate(_TELL, [_telling(), 1])
    first = panel.evaluate(_SEEN)
    assert first["told"] == 1, "the telling began at %r" % first["told"]
    assert first["blocks"] == 5, "only %d blocks are laid out while telling" % first["blocks"]
    assert first["shown"] == 1
    assert not first["spills"], "the record spills while it is being told"

    panel.wait_for_timeout(_beat(panel) + 300)
    second = panel.evaluate(_SEEN)
    assert second["told"] == 2 and second["shown"] == 2, (
        "a beat later the telling is at %r" % second["told"])
    assert second["blocks"] == 5


def test_the_way_past_a_telling_exists_only_while_there_is_telling_left(panel):
    """A control that sat there on a board doing nothing would be a question about what it skips.

    Falsify: draw it when nothing is being told; keep it after the last step.
    """
    panel.evaluate(_TELL, [_telling(), 1])
    assert panel.evaluate(_SEEN)["skip"], "nothing offers a way past the telling"
    panel.click(".rpskip")
    panel.wait_for_timeout(300)
    done = panel.evaluate(_SEEN)
    assert not done["skip"], "the way past outlives the telling"
    assert done["shown"] == 5, "skipping left %d of five steps told" % done["shown"]


def test_skipping_lands_everything_where_the_position_already_put_it(panel):
    """Not a cancel. The engine did all of it before the board was handed anything.

    A WALK LEFT MID-STRIDE IS A FIGURE BETWEEN TWO TILES, which is not a position the rules have,
    and a wagon left mid-roll is a Merchant on a tile he has left. Both finish rather than stop.

    Falsify: leave a walker on the board; leave the Merchant where the telling had put him back
    to; let a pending arrival move him on after the skip.
    """
    panel.evaluate(_TELL, [_telling(), 1])
    # MID-WALK IS WAITED FOR AND NOT WORKED OUT. Season End holds the record for as long as the
    # groups take to cross, so when the first figure lifts is not a multiple of the beat.
    panel.wait_for_function("() => document.querySelectorAll('.walkfig').length === 1",
                            timeout=20000)
    assert panel.evaluate(_SEEN)["walkers"] == 1, "nothing was walking to interrupt"
    panel.keyboard.press("Escape")
    panel.wait_for_timeout(400)
    after = panel.evaluate(_SEEN)
    assert after["walkers"] == 0, "a figure was left standing between two tiles"
    assert after["shown"] == 5
    settled = panel.evaluate("() => ({merchant: S.merchant, position: MERCHANT_NOW, "
                             "figs: document.querySelectorAll('#board .fig').length})")
    assert settled["merchant"] == settled["position"], (
        "the Merchant was left on %r where the position says %r"
        % (settled["merchant"], settled["position"]))
    # AND NOTHING MOVES AFTERWARDS. A pending arrival that fired would walk him one tile on from
    # a position nobody pressed for.
    panel.wait_for_timeout(3500)
    later = panel.evaluate("() => ({merchant: S.merchant, "
                           "walkers: document.querySelectorAll('.walkfig').length, "
                           "told: ROUND_END_TOLD})")
    assert later["merchant"] == settled["position"], "the Merchant moved on after the skip"
    assert later["walkers"] == 0 and later["told"] == 5


def test_the_measurement_itself_can_fail(panel):
    """The harness detects a record that does not fit, so the guards above are not vacuous.

    EVERY GUARD IN THIS FILE RESTS ON `spills`, and a `spills` that is always false would make the
    whole file pass against any panel at all. Squeeze the record to a fifth of its height and the
    same measurement has to report the overflow.

    AND IT IS SQUEEZED WITH `max-height` FOR A REASON THIS GUARD FOUND. Written `style.height`
    first, it changed nothing at all and reported a 40px record as fitting -- the record is a
    flex item at `flex: 1 1 auto`, so its height comes from the panel and an inline one is
    simply the basis the flex line then overrides. The self-check caught its own squeeze doing
    nothing, which is the whole reason it is here.

    Falsify: measure height, where a multicol overflows sideways; compare the wrong two numbers;
    squeeze with a property the layout ignores.
    """
    got = panel.evaluate("""() => {
      const rec = document.getElementById("roundrec");
      const was = rec.style.maxHeight;
      rec.style.maxHeight = "40px";
      const out = {spills: rec.scrollWidth > rec.clientWidth + 1,
                   width: rec.scrollWidth, room: rec.clientWidth,
                   squeezed: rec.clientHeight};
      rec.style.maxHeight = was;
      return out;
    }""")
    assert got["squeezed"] <= 40, (
        "the squeeze did not take: the record is still %dpx tall" % got["squeezed"])
    assert got["spills"], (
        "a record squeezed to 40px reported that it fitted: %dpx of content in %dpx of room"
        % (got["width"], got["room"]))


def test_nothing_a_step_put_on_the_board_is_there_before_the_step(panel):
    """Held back on the real page, measured by what is drawn rather than by what was decided.

    THE POSITION HOLDS THE END OF THE ROUND and the record takes eleven seconds to reach it, so
    every figure the round end moved is drawn before the line that explains it. Reported twice
    from play: the Merchant's arrival four blocks early, and the Alms figure a step and a half
    early.

    THE WAGON IS STOOD ON THE TILE HE SET OUT FROM before the first block, so there is nothing to
    snap back later; the Alms figure is off the table until its own step. Both come off the feed,
    which is why the mock above carries `from` and `placed`.

    Falsify: hold nothing back; stand the wagon back at the step that rolls it instead of before
    the first; release the figure a beat early or a beat late.
    """
    panel.evaluate(_TELL, [_telling(), 1])
    first = panel.evaluate(_SEEN)
    assert first["told"] == 1
    assert first["merchant"] == "produce", (
        "the wagon stands on %r at the first block, and the engine says he set out from produce"
        % first["merchant"])
    assert first["almsOn"] == 0, (
        "%d figures are on the Alms table at the first block, and the season end that placed one "
        "has not been told" % first["almsOn"])

    # ---- AND IT ARRIVES AFTER ITS OWN LINE, NOT WITH IT.
    panel.wait_for_function("() => ROUND_END_TOLD === 3", timeout=20000)
    with_line = panel.evaluate(_SEEN)
    assert with_line["almsOn"] == 0, (
        "the figure arrived with the line that explains it; half a beat later was asked for")
    panel.wait_for_timeout(int(panel.evaluate("() => ALMS_PLACE_MS")) + 400)
    down = panel.evaluate(_SEEN)
    assert down["told"] == 3, "the telling ran on to %r while the figure waited" % down["told"]
    assert down["almsOn"] == 1, (
        "half a beat after Season End the Alms table holds %d figures" % down["almsOn"])
    # ---- AND THE WAGON HAS NOT MOVED, because his block is two further on.
    assert down["merchant"] == "produce", (
        "the wagon left on %r, before the block that rolls him" % down["merchant"])


def test_the_wagon_rolls_from_where_he_stands_and_is_not_moved_to_get_there(panel):
    """One movement, drawn once, forwards.

    THE PUT-BACK USED TO HAPPEN AT THE STEP. The position has his arrival, so the board drew him
    there and the telling then set him to his departure four blocks later and rolled -- the move
    shown twice, the second time in reverse, which is what "it teleports, then animates" was.

    Falsify: put him back at the step; roll him from the arrival, which carries him one tile
    further than the game did.
    """
    panel.evaluate(_TELL, [_telling(), 1])
    standing = panel.evaluate(_SEEN)["merchant"]
    # THE WHOLE TELLING, SAMPLED, rather than a wait per step. Season End holds the record for as
    # long as the two groups take to walk, so where the beats fall is not a sum of the beat length
    # -- and a guard that worked that out would be a second copy of the telling's own arithmetic.
    seen = []
    for _ in range(80):
        seen.append(panel.evaluate(_SEEN))
        if seen[-1]["told"] == 5 and len(seen) > 2 and seen[-2]["told"] == 5:
            break
        panel.wait_for_timeout(400)

    early = [one["merchant"] for one in seen if one["told"] < 4]
    assert early and set(early) == {standing}, (
        "the wagon moved before the block that moves him: %s" % early)
    assert seen[-1]["told"] == 5, (
        "the telling did not finish inside the sampling, so this proves nothing")
    landed = seen[-1]["merchant"]
    assert landed != standing, (
        "his block was told and the wagon is still on %r" % landed)
    assert landed == panel.evaluate("() => nextClockwise('%s')" % standing), (
        "the wagon landed on %r, which is not one tile clockwise of %r" % (landed, standing))
    # AND IT MOVED ONCE. Two tiles is the put-back rolling him on from the arrival.
    assert len({one["merchant"] for one in seen}) == 2, (
        "the wagon stood on %s over one round end" % sorted({one["merchant"] for one in seen}))


def test_the_alms_track_is_cleared_after_the_figure_and_not_before_it(panel):
    """A season end's other movement, and the last of them.

    THE POSITION HAS THE TRACK AT ZERO. The clearing happens inside the same action, so a board
    that waited for the step and then reset the discs would be resetting a track that had read
    zero for the whole telling -- there is nothing on screen for the step to do. The rows come off
    the feed, which publishes them because only the transition knows them.

    AND THE ORDER WAS ASKED FOR: the figure lands, then half a second later the track clears.

    Falsify: clear it with the line; clear it with the figure; never clear it; draw the position's
    track throughout, which is the board as it was.
    """
    panel.evaluate(_TELL, [_telling(), 1])
    # WHAT THE TRACK SHOULD SHOW, WORKED OUT FROM THE SEATS THE PAGE ACTUALLY HAS. The recording
    # behind it seats its own number of players, and the claim is "each disc stands on the row the
    # feed named for its seat" -- not "on row three", which would be a fact about this mock.
    chairs = panel.evaluate("() => SEATS.seats.map((s) => s.seat)")
    named = _telling()["steps"][2]["parts"][0]["discs"]
    rows: dict = {}
    for seat in chairs:
        rows.setdefault(named[seat], 0)
        rows[named[seat]] += 1
    wanted = sorted(([str(row), n] for row, n in rows.items()), key=lambda r: -int(r[0]))

    standing = panel.evaluate(_SEEN)["discRows"]
    assert standing == wanted, (
        "the discs are not standing where the season end cleared them from: %s, and the feed named "
        "%s for seats %s" % (standing, named, chairs))

    panel.wait_for_function("() => ROUND_END_TOLD === 3", timeout=20000)
    assert panel.evaluate(_SEEN)["discRows"] == standing, (
        "the track cleared with the line that explains it")
    # ---- THE FIGURE FIRST.
    panel.wait_for_timeout(int(panel.evaluate("() => ALMS_PLACE_MS")) + 300)
    with_figure = panel.evaluate(_SEEN)
    assert with_figure["almsOn"] == 1, "the figure is not down yet, so the order proves nothing"
    assert with_figure["discRows"] == standing, (
        "the track cleared with the figure rather than after it: %s" % with_figure["discRows"])
    # ---- AND THEN THE TRACK, EVERY DISC ON THE FLOOR, which is what the position says.
    panel.wait_for_timeout(int(panel.evaluate("() => ALMS_CLEAR_MS")) + 400)
    after = panel.evaluate(_SEEN)
    assert after["discRows"] == [["0", len(chairs)]], (
        "half a second after the figure landed the track shows %s" % after["discRows"])
    assert after["almsOn"] == 1, "the figure left the table when the track cleared"



def _declared(page: str) -> dict:
    """What the stylesheet asks for the start player's line and cube, read off the page itself.

    READ AND NOT WRITTEN DOWN. A size typed into this file would agree with the rule on the day
    it was typed and go on agreeing after somebody changed the rule, which is exactly the kind of
    second opinion that let a collision ship twice.
    """
    # A SIZE MAY HAVE A HALF IN IT. The panel's lines are set at 17.5, which is the size of a
    # building's name in the stacks, and a pattern that read only whole pixels found no rule.
    line = re.search(r"\.rpfwho\{[^}]*font-size:([\d.]+)px", page)
    cube = re.search(r"\.rpfcube\{[^}]*width:([\d.]+)px", page)
    assert line and cube, "the start player's line and cube no longer have rules of their own"
    return {"line": float(line.group(1)), "cube": float(cube.group(1))}

_DORMANT = """(args) => {
  // A ROUND BEING PLAYED, which is the state the panel spends almost all of its time in.
  BUILDINGS.round = 14;
  BUILDINGS.season = 3;
  BUILDINGS.roundsToSeasonEnd = 2;
  BUILDINGS.lastSeason = false;
  // AND EXACTLY ONE BUILDING THAT WENT LIVE WITH IT, or none, which is the other case.
  BUILDINGS.rows.forEach((r, i) => { r.liveRound = (args.live && i === 0) ? 14 : 9; });
  ROUND_END_SAID = {live: false, kind: null, waiting: null, asking: null, steps: [], moves: []};
  ROUND_END = roundEndFrom(ROUND_END_SAID);
  ROUND_END_TOLD = null;
  drawRoundPanel();
  const at = (sel) => document.querySelector("#roundpanel " + sel);
  const box = (n) => { if (!n) return null; const r = n.getBoundingClientRect();
    return {text: n.textContent, h: Math.round(r.height), w: Math.round(r.width),
            left: Math.round(r.left),
            size: parseFloat(getComputedStyle(n).fontSize)}; };
  const cut = at(".rpcut .bink");
  return {
    title: box(at(".rptitle")),
    when: box(at(".rpwhen")),
    heads: [...document.querySelectorAll("#roundpanel .rpfhead")].map(n => n.textContent),
    who: box(at(".rpfwho")),
    cube: at(".rpfwho .rpfcube")
      ? parseFloat(getComputedStyle(at(".rpfwho .rpfcube")).width) : null,
    cut: box(cut),
    press: at(".rpcut") ? at(".rpcut").tagName : null,
    // WHERE THE DRAWING SITS INSIDE ITS BOX, which is not where the box sits. The mask is what
    // moves; the element is at the column's edge either way, so measuring the element alone
    // cannot see a drawing centred in it.
    maskAt: cut ? (getComputedStyle(cut).maskPosition
                   || getComputedStyle(cut).webkitMaskPosition) : null,
    stackMaskAt: document.querySelector(".bsite .bink")
      ? (getComputedStyle(document.querySelector(".bsite .bink")).maskPosition
         || getComputedStyle(document.querySelector(".bsite .bink")).webkitMaskPosition) : null,
    nil: box(at(".rpnil")),
    // THE STACK'S OWN ENGRAVING, MEASURED ON THIS PAGE. The board is scaled to the window it
    // opens in, so geometry's 90 x 58 is not what either of them is drawn at -- but whatever
    // that scale is, the two are drawn through it together, and that is the claim.
    wants: box(document.querySelector(".bsite .bink"))
  };
}"""


def test_the_dormant_panel_carries_the_round_it_is_about(panel):
    """A round being played, and the facts the panel then stands on.

    IT WENT INVISIBLE ONCE AND NOBODY SAW. A rule for the Confession Box's countdown was added to
    this panel under `.rpclock`, which was the name the season sentence already had: same panel,
    same prefix, later rule, so the sentence became a two-pixel bar with its text clipped away.
    It shipped. Every other guard on this file drives a LIVE round end or an opening, and the one
    state that was broken is the one a board spends almost all of its time in.

    SO THIS DRIVES THE DORMANT PANEL AND MEASURES WHAT IT DREW, rather than asking whether the
    text was set: `textContent` was correct throughout, and the sentence was nowhere on screen.
    Everything below is a rectangle on a rendered page.

    Falsify: clip any of it; give it another rule's height; set text and never draw it; draw the
    engraving at a size of its own; let the block vanish on a round that brought no building.
    """
    got = panel.evaluate(_DORMANT, {"live": True})

    # ---- THE TITLE SAYS WHICH ROUND, AND WHICH SEASON THAT ROUND FALLS IN.
    assert got["title"] and got["title"]["text"] == "Round 14 \u00b7 Autumn", (
        "the panel's title reads %r" % (got["title"] and got["title"]["text"]))
    assert got["title"]["h"] >= 12 and got["title"]["w"] > 60, (
        "the title is drawn as %s, which is not a line of text" % got["title"])

    # ---- AND THE CORNER CARRIES THE SEASON'S CLOCK WHILE THE ROUND IS PLAYED.
    assert got["when"] and "Season ends" in got["when"]["text"], (
        "the corner reads %r" % (got["when"] and got["when"]["text"]))
    assert got["when"]["h"] >= 12, (
        "the season sentence is %dpx tall, which is not a line of text: %s"
        % (got["when"]["h"], got["when"]))
    assert got["when"]["size"] >= 11, (
        "the season sentence is set at %dpx" % got["when"]["size"])
    assert got["when"]["w"] > 40, (
        "the season sentence is %dpx wide, so it is clipped" % got["when"]["w"])

    # ---- AND THE TWO FACTS A ROUND IS DEALT WITH, UNDER THEIR OWN HEADINGS.
    assert got["heads"] == ["Start player", "New live building"], (
        "the panel's standing facts are %s" % got["heads"])
    assert got["who"] and "begins" in got["who"]["text"] and got["who"]["h"] >= 14, (
        "who begins is not drawn: %s" % got["who"])
    assert got["cube"], "the start player is named without the colour they play"

    # ---- AND IT IS DRAWN AT THE SIZE ITS OWN RULE ASKS FOR, which is a different question from
    # whether it is big enough to be text. These two were `.rpwho` and `.rpcube` for a while --
    # names the round end's record already had -- so the record's later rules won and the start
    # player was quietly drawn at 12px in the record's grey with a 9px cube. This guard read
    # `h >= 14` and a 12px line clears that, so it passed the whole time. Compared against what
    # the stylesheet says rather than against a number repeated here, because a number repeated
    # here is the same fault one level up.
    asked = _declared(PAGE.read_text(encoding="utf-8"))
    assert got["who"]["size"] == asked["line"], (
        "the start player line asks for %gpx and is drawn at %gpx, so a later rule under the "
        "same name is what reached the screen" % (asked["line"], got["who"]["size"]))
    assert got["cube"] == asked["cube"], (
        "the start player's cube asks for %gpx and is drawn at %gpx"
        % (asked["cube"], got["cube"]))

    # ---- AND THE ENGRAVING IS THE STACK'S, AT THE STACK'S SIZE, AND IT IS PRESSED.
    assert got["press"] == "BUTTON", (
        "the new live building is drawn as %r rather than as something you can press"
        % got["press"])
    assert got["wants"], "there is no engraving in the stack to measure this against"
    assert got["cut"] and (got["cut"]["w"], got["cut"]["h"]) == (got["wants"]["w"],
                                                                got["wants"]["h"]), (
        "the panel draws the engraving at %dx%d and the stack draws it at %dx%d"
        % (got["cut"]["w"], got["cut"]["h"], got["wants"]["w"], got["wants"]["h"]))
    # AND IT STANDS ON THE COLUMN'S OWN EDGE, with the line above it, rather than indented.
    #
    # BOTH HALVES, BECAUSE THE BOX IS NOT THE DRAWING. The element is at the margin whatever the
    # mask does -- a first version of this measured only the element and would have passed a
    # drawing centred in a box twice its width, which is exactly the indent being guarded
    # against. The stack centres its own because a site is a centred column; this one does not,
    # because this column is read from its left edge.
    assert abs(got["cut"]["left"] - got["who"]["left"]) <= 1, (
        "the engraving's box starts at %d and the line above it at %d, so the column has two "
        "margins" % (got["cut"]["left"], got["who"]["left"]))
    assert got["maskAt"] and got["maskAt"].split()[0] == "0%", (
        "the drawing is positioned %r inside its box, so a narrow building reads as an indent "
        "under a heading that starts at the margin" % got["maskAt"])
    assert got["stackMaskAt"] and got["stackMaskAt"].split()[0] == "50%", (
        "the stack has stopped centring its engravings (%r), so the panel's rule is no longer "
        "the exception it is written as" % got["stackMaskAt"])
    assert not got["nil"], "a round with a new building also says it has none"

    # ---- AND A ROUND THAT BROUGHT NOTHING KEEPS THE SPACE, so the heading above it does not
    # move between a round with a building and a round without one.
    bare = panel.evaluate(_DORMANT, {"live": False})
    assert bare["heads"] == ["Start player", "New live building"], (
        "the block disappears on a round that brought no building: %s" % bare["heads"])
    assert bare["nil"] and bare["nil"]["text"] == "None this round", (
        "a round with no new building says %r" % (bare["nil"] and bare["nil"]["text"]))
    assert bare["nil"]["h"] == got["cut"]["h"], (
        "the empty block is %dpx tall and the engraving is %dpx, so the column changes height "
        "with the deal" % (bare["nil"]["h"], got["cut"]["h"]))
    assert not bare["cut"], "a round with no new building draws an engraving anyway"


_HEADER = """(args) => {
  BUILDINGS.round = 14; BUILDINGS.season = 3; BUILDINGS.roundsToSeasonEnd = 3;
  BUILDINGS.lastSeason = false;
  if (args.telling){
    const said = args.reading;
    // THE OPENING IS THE STATE THE FAULT SHOWED IN, and it shows there because its title is
    // short: "Setup phase" beside a long season sentence leaves room for the sentence to drift
    // into the middle, where "Round 14 - Autumn" beside "End of round" does not.
    if (args.opening) said.kind = "setup";
    ROUND_END_SAID = said;
    ROUND_END = roundEndFrom(said);
    ROUND_END_TOLD = 1;
    ROUND_END_TOLD_FOR = BUILDINGS.round;
  } else {
    ROUND_END_SAID = {live: false, kind: null, waiting: null, asking: null, steps: [], moves: []};
    ROUND_END = roundEndFrom(ROUND_END_SAID);
    ROUND_END_TOLD = null;
  }
  drawRoundPanel();
  const p = document.getElementById("roundpanel"), pr = p.getBoundingClientRect();
  const at = (sel) => { const n = p.querySelector(sel); if (!n) return null;
    const r = n.getBoundingClientRect();
    return {left: Math.round(r.x - pr.x), right: Math.round(pr.right - r.right),
            w: Math.round(r.width), h: Math.round(r.height), tag: n.tagName,
            text: (n.textContent || "").trim()}; };
  return {width: Math.round(pr.width), when: at(".rpwhen"), skip: at(".rpskip"),
          title: at(".rptitle")};
}"""


def test_the_corner_keeps_its_place_whether_or_not_there_is_a_skip(panel):
    """The sentence in the header's corner does not move when the Skip control arrives.

    IT WAS REPORTED AS TEXT FLASHING IN THE MIDDLE OF THE PANEL. The header spreads what it holds
    across the panel's width, which is right for two things and wrong for three: a round being
    played has a title and a sentence, and the sentence sits hard against the right edge; the
    moment a telling starts there is a Skip as well, and spreading three across the width puts
    the SENTENCE in the middle. When the telling ends the Skip goes and the sentence jumps back.

    DURING THE OPENING IT HAPPENS ON EVERY PRESS, because the panel re-tells its two steps each
    time a seat sows -- about a second and a half of the sentence sitting in the middle of the
    panel, then a jump. That is what was seen and could not be caught by eye.

    Falsify: spread the row again; give the corner a width; put the Skip anywhere but beside it.
    """
    bare = panel.evaluate(_HEADER, {"telling": False})
    told = panel.evaluate(_HEADER, {"telling": True, "reading": _telling()})

    assert bare["skip"] is None, "a panel with nothing to tell carries a way past the telling"
    assert told["skip"] is not None, "a telling that is not finished offers no way past it"

    # ---- THE CORNER IS A CORNER IN BOTH STATES, which is the whole claim. Measured as the far
    # side of the panel's width rather than as a distance from the edge, because the two states
    # carry different sentences and a sentence's own length is not what this is about.
    for name, got in (("a round being played", bare), ("a round end being told", told)):
        assert got["when"]["left"] > got["width"] / 2, (
            "in %s the corner's sentence starts %dpx into a %dpx panel, which is not a corner"
            % (name, got["when"]["left"], got["width"]))
    # ---- AND THE TITLE KEEPS THE OTHER END. Measured as a half of the panel, like the corner
    # above it: the panel pads its contents, so the left edge of the title is the padding and
    # not zero, and a number for that padding here would be a second copy of the stylesheet's.
    for name, got in (("a round being played", bare), ("a round end being told", told)):
        assert got["title"]["left"] < got["width"] / 2, (
            "in %s the title starts %dpx into a %dpx panel" % (name, got["title"]["left"],
                                                               got["width"]))
        assert got["title"]["left"] + got["title"]["w"] < got["when"]["left"], (
            "in %s the title runs into the corner's sentence" % name)

    # ---- AND THE SKIP IS THE THING NEAREST THE EDGE, as near it as the title is to the other
    # one: the panel pads both sides by the same number, so the row's two ends should sit on it.
    assert told["skip"]["right"] < told["when"]["right"], (
        "the Skip is further from the edge than the sentence it stands beside: %s / %s"
        % (told["skip"], told["when"]))
    assert told["skip"]["right"] <= told["title"]["left"] + 2, (
        "the row's right end stops %dpx from the edge while its left end starts %dpx from the "
        "other, so the pair is not against the corner"
        % (told["skip"]["right"], told["title"]["left"]))

    # ---- AND THE SENTENCE IS PUSHED OVER RATHER THAN SPREAD, which is the fault itself. Spread
    # across the width, the gap before the sentence and the gap after it are the same; pushed by
    # its own margin, everything that is free is in front of it. Asked of an opening, whose
    # title is short enough for a spread row to leave the sentence well inside the panel.
    open_up = panel.evaluate(_HEADER, {"telling": True, "opening": True,
                                       "reading": _telling()})
    assert open_up["skip"], "the opening is not being told, so this proves nothing"
    before = open_up["when"]["left"] - (open_up["title"]["left"] + open_up["title"]["w"])
    after = open_up["skip"]["left"] - (open_up["when"]["left"] + open_up["when"]["w"])
    assert before > after * 3, (
        "the header is spreading its three: %dpx in front of the sentence and %dpx behind it, "
        "which is what puts it in the middle of the panel" % (before, after))


def test_the_way_past_the_telling_is_a_control_and_not_a_word(panel):
    """It was 26 by 12 pixels of grey with a hairline under it, and was reported as not working.

    DRIVEN AGAINST A SERVED GAME, SKIP DOES WHAT IT SAYS: played to a season end with a figure
    placed, the discs cleared and two neutral groups walking, a press on it leaves the board in
    exactly the state a full telling leaves it in -- same told count, same figures, same discs,
    same Merchant. So what was reported was not the logic. What was left is a control that did
    not look like one and was hard to hit.

    THE PANEL ALREADY HAS A BUTTON: the answers to the Confession Box's question. One dress for
    the panel's controls, and the box that comes with it is a target rather than a word.

    Falsify: dress it as text again; take its padding away; make it shorter than the line it
    stands beside.
    """
    told = panel.evaluate(_HEADER, {"telling": True, "reading": _telling()})
    skip = told["skip"]
    assert skip and skip["tag"] == "BUTTON", (
        "the way past the telling is a %r" % (skip and skip["tag"]))
    # ---- TALLER THAN THE SENTENCE BESIDE IT, which is what a box with padding is and a word is
    # not. Compared against the line it stands next to rather than against a number, because what
    # makes it read as a control is that it is not the same shape as the text.
    assert skip["h"] > told["when"]["h"], (
        "the control is %dpx tall and the sentence beside it is %dpx, so it is a word"
        % (skip["h"], told["when"]["h"]))
    # ---- AND WIDER THAN ITS OWN WORD, which is the other half of having a box.
    assert skip["w"] > len(skip["text"]) * 7, (
        "%r is %dpx wide, which is the word and no box round it" % (skip["text"], skip["w"]))
