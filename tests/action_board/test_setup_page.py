"""The page a game is started from.

A PAGE OF ITS OWN, which is a decision with a cost: two artifacts that have to go on looking like
one board. What stops that drifting is that the colours are not copied -- the build lifts the
board's own `:root` block -- and these guards are mostly about that seam, because it is the one
that fails quietly. A wrong colour does not throw.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parents[1]
ROOT = HERE.parent
SETUP = ROOT / "ui" / "board_v2" / "setup"
BOARD_TMPL = ROOT / "ui" / "board_v2" / "action_board" / "action_board_v2.html.tmpl"
ENGINE_SETUP = ROOT / "pilgrim" / "setup" / "generator.py"


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location("_setup_" + name, path)
    if spec is None or spec.loader is None:                       # pragma: no cover
        pytest.skip("cannot import %s" % path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(path.parent))
    return mod


@pytest.fixture(scope="module")
def gen():
    return _load(SETUP / "generate_setup_page.py", "page")


@pytest.fixture(scope="module")
def page(gen):
    return gen.build()


def test_the_colours_are_the_board_s_own_and_not_a_copy_of_them(gen, page):
    """Falsified by a second palette, which matches by eye on the day it is written.

    TWO PAGES, ONE BOARD. A setup sheet with its own `--ink` would be right once and then drift
    the first time somebody tuned a grey on the board -- and nothing would throw, because a
    wrong colour renders perfectly. So the block is lifted whole from the board's template at
    build time, and this asks that what came out is what is over there, character for character.

    WHOLE RATHER THAN THE FIVE IT USES. A list of the tokens this page draws with would be a
    list to keep in step with a stylesheet nobody edits with this file open.
    """
    src = BOARD_TMPL.read_text(encoding="utf-8")
    at = src.index(":root{")
    theirs = src[at:src.index("\n}", at) + 2]
    assert theirs in page, (
        "the setup page does not carry the board's :root block, so its colours are a copy and "
        "the two pages will part company the next time one of them is tuned")
    assert gen.board_tokens() == theirs
    # AND IT DECLARES NO COLOUR OF ITS OWN. A hex literal in the sheet's own rules is exactly the
    # second palette this arrangement exists to prevent -- except for the few the board has no
    # name for, which are named here so that adding a sixth is a decision rather than a habit.
    after = page[page.index("\n}", page.index(":root{")):]
    allowed = {"#1b1915", "#232019", "#2c281f", "#121110", "#b5503f", "#fff"}
    found = set(re.findall(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b", after))
    assert found <= allowed, (
        "the setup sheet writes colours the board has no name for: %s" % sorted(found - allowed))


def test_the_tables_offered_are_the_ones_the_rules_support(gen, page):
    """Falsified by a page offering five players, or by one that stops offering four.

    SUPPORTED_PLAYER_COUNTS is a fact about the rules and the engine owns it. Read as text rather
    than imported, for the reason the sow's vocabulary is: this lane runs on whatever Python a
    laptop has while the engine wants 3.12.
    """
    src = ENGINE_SETUP.read_text(encoding="utf-8")
    found = re.search(r"SUPPORTED_PLAYER_COUNTS[^=]*=\s*\(([^)]*)\)", src)
    assert found, "the engine no longer declares SUPPORTED_PLAYER_COUNTS"
    engine = [int(n) for n in re.findall(r"\d+", found.group(1))]
    assert gen.player_counts() == engine, (
        "the page offers %s and the rules support %s" % (gen.player_counts(), engine))
    said = re.search(r"var COUNTS = (\[[^\]]*\]);", page)
    assert said, "the built page does not carry the counts at all"
    assert json.loads(said.group(1)) == engine


def test_nothing_is_published_with_a_token_still_in_it(gen, page):
    """Falsified by a page that renders and lies, which is the quietest failure a template has."""
    left = re.findall(r"__[A-Z_]+__", page)
    assert not left, "the built page still carries %s" % sorted(set(left))
    assert page.lstrip().startswith("<!doctype html>"), page[:60]


def test_both_deals_are_named_and_the_printed_one_says_which_rounds(gen):
    """Falsified by a choice with nothing to choose between.

    The two options are a sentence apart: one is different every time and one is the timeline
    the rulebook prints. A page that offered them without saying so would be asking for a
    decision it had given nobody the means to make.

    AND THE ROUNDS ARE IN IT, because "as printed" means nothing to somebody who has not got the
    book open -- and because naming them here is checkable against the engine, below.
    """
    assert set(gen.NOTES) == {"rolled", "printed"}, sorted(gen.NOTES)
    for key, said in gen.NOTES.items():
        assert said.strip() == said and len(said) > 40, "%s says too little: %r" % (key, said)
    printed = gen.NOTES["printed"]
    for round_number in ("1", "7", "14", "20"):
        assert round_number in printed, (
            "the printed deal's note does not name round %s, and the engine deals a site in it"
            % round_number)


def test_the_rounds_the_page_promises_are_the_rounds_the_engine_deals(gen):
    """Falsified by a page describing a timeline the engine does not produce.

    The note is the only place a player is told what "as printed" will give them, and it is
    prose -- so it is the easiest thing here to leave behind when the deal changes. The rolls
    that produce the schedule live in the engine; this reads them and does the arithmetic the
    engine does, rather than trusting either copy.
    """
    timeline = (ROOT / "pilgrim" / "setup" / "timeline.py").read_text(encoding="utf-8")
    offsets = dict(re.findall(r'^\s+"(nw|ne|se|sw)":\s*(\d+),', timeline, re.M))
    assert len(offsets) == 4, "the pilgrimage offsets are not where this reads them: %s" % offsets
    # FOUR EQUAL ROLLS, which is what the deterministic schedule is; the rounds are normalised
    # against the NW roll, so the schedule is each offset plus one.
    rounds = sorted(int(value) + 1 for value in offsets.values())
    printed = gen.NOTES["printed"]
    for round_number in rounds:
        assert str(round_number) in printed, (
            "the engine deals a pilgrimage site in round %d and the page's note does not say so: "
            "%r" % (round_number, printed))


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_seed_that_is_not_a_number_never_leaves_the_page(gen, page):
    """Falsified by sending it and letting the server explain.

    The server would refuse `twelve` in a sentence about JSON, which is true and is not an
    answer to what the player meant. An empty box is a real choice -- nobody picked one -- and
    everything else that is not a whole number is a typo, told apart here where the difference
    is known.
    """
    at = page.index("function seedOrNull(")
    body = page[at:page.index("\n}", at) + 2]
    script = "\n".join([
        "var typed = '';",
        "var document = {getElementById: function(){ return {value: typed}; }};",
        body,
        "var out = [];",
        "['', '  ', '77', '0', 'twelve', '7.5', '-1', '12a'].forEach(function(raw){",
        "  typed = raw;",
        "  var got = seedOrNull();",
        "  out.push([raw, got === null ? 'nobody picked' : got === undefined ? 'refused' : got]);",
        "});",
        "process.stdout.write(JSON.stringify(out));",
    ])
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr.strip()
    got = dict((row[0], row[1]) for row in json.loads(done.stdout))
    assert got[""] == "nobody picked" and got["  "] == "nobody picked", got
    assert got["77"] == 77 and got["0"] == 0, got
    for typo in ("twelve", "7.5", "-1", "12a"):
        assert got[typo] == "refused", "%r was sent to the server rather than refused: %r" % (
            typo, got[typo])


def test_the_board_offers_the_way_back_and_only_when_there_is_one():
    """Falsified by a control that goes nowhere, or by no control at all.

    A BOARD WITH NO GAME IS SENT TO /setup BY THE SERVER, and once a game exists there was no way
    back except typing the address -- a hole in the setup page rather than a missing feature of
    the board. So THE SESSION gains a press.

    HIDDEN UNTIL THERE IS A SERVER BEHIND THE PAGE, which is the half worth guarding. The same
    file is opened off disk, where /setup is nowhere at all, and a control that offers a journey
    ending in a 404 is worse than one that is not there. It starts hidden in the markup and is
    shown by the same branch that puts the lab pickers away.

    AND IT NAVIGATES RATHER THAN FETCHES. Asking the server to forget this game from here would
    be a second way to end one; a game ends when another is started, which is the one place that
    decision is taken.
    """
    tmpl = BOARD_TMPL.read_text(encoding="utf-8")
    assert re.search(r"<div class=btns id=rowNew hidden>", tmpl), (
        "the way back is not in the pane, or does not start hidden -- a file opened off disk "
        "would offer a press that goes nowhere")
    assert 'id=bNew' in tmpl, "there is no control to press"

    # becomeTheGame IS WHERE A SERVED BOARD IS MADE, and it runs again after every decision --
    # so the way back survives a round ending rather than being shown once at startup.
    at = tmpl.index("function becomeTheGame(){")
    served = tmpl[at:tmpl.index("\n}", tmpl.index("fillSeats();", at))]
    assert "rowNew" in served, (
        "nothing reveals the way back when a game is found, so it stays hidden on the one page "
        "that has somewhere to go:\n%s" % served)

    at = tmpl.index('var fresh = document.getElementById("bNew");')
    wiring = tmpl[at:at + 400]
    assert 'window.location.href = "/setup"' in wiring, (
        "the press does not go to the setup page: %s" % wiring[:200])
    assert "fetch(" not in wiring, (
        "the press asks the server something, and leaving a game is a navigation -- a second way "
        "to end a game is a second place that decision is taken")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_seat_is_named_by_the_field_the_engine_answers_with():
    """Falsified by matching on the decision's id, which is a spelling and not an answer.

    `start_player_selection:player_two` is readable and is still a spelling -- it would survive a
    rename of the action and stop matching, silently, leaving every row unpressable with nothing
    saying why. `chosen_start_player` is the engine's own answer to "which chair", and the board
    counts chairs that way everywhere else.

    AND A DECISION OF ANOTHER KIND IS NOT ONE OF THESE. The legal list holds whatever may be
    decided here; a row that matched the first action with a seat-shaped field in it would send
    something else entirely the day two kinds are offered at once.
    """
    tmpl = BOARD_TMPL.read_text(encoding="utf-8")
    at = tmpl.index("function startPlayerChoice(")
    body = tmpl[at:tmpl.index("\n}", at) + 2]
    offered = {"token": "a1b2", "action": [
        {"decision_id": "start_player_selection:player_one", "type": "StartPlayerSelectionAction",
         "fields": {"chosen_start_player": 0}},
        {"decision_id": "start_player_selection:player_three",
         "type": "StartPlayerSelectionAction", "fields": {"chosen_start_player": 2}},
        {"decision_id": "sow:0:1->2", "type": "FullTurnAction",
         "fields": {"chosen_start_player": 1}},
    ]}
    script = "\n".join([
        "var LEGAL = %s;" % json.dumps(offered),
        body,
        "var out = [0, 1, 2, 3].map(function(seat){",
        "  var got = startPlayerChoice(seat);",
        "  return got ? got.decision_id : null;",
        "});",
        "LEGAL = null;",
        "out.push(startPlayerChoice(0));",
        "process.stdout.write(JSON.stringify(out));",
    ])
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr.strip()
    got = json.loads(done.stdout)
    assert got[0] == "start_player_selection:player_one", got
    assert got[2] == "start_player_selection:player_three", got
    assert got[1] is None, (
        "seat two was matched to a FullTurnAction that happens to carry the field, so a board "
        "would send a sow when asked for a start player: %r" % got[1])
    assert got[3] is None, "a seat nobody offered was matched to something"
    assert got[4] is None, "with nothing legal read yet, a row still thinks it can send"


def test_a_seat_row_has_one_weight_and_changes_a_view():
    """Falsified by a row that sends a decision, which is a different gesture wearing the same
    clothes.

    IT USED TO SEND ONE. While the engine waited on `start_player_selection`, pressing a seat
    NAMED the player who begins -- a decision that goes to the engine and cannot be taken back --
    where every other moment the same press only decided whose board was drawn. One gesture, one
    place, two very different weights. The arrangement needed a lit edge and a changing title to
    say which one was live, and needing those was the tell.

    THE ROUND END'S PANEL ASKS THAT QUESTION NOW, with a button a seat, where the question is
    actually being put. So the answer has one home and this table has one job.

    AND THE WARNINGS WENT WITH THE WEIGHT. `.st-choose` lit the heavy press and the title said
    what it would do; a rule nothing applies and a sentence nothing prints are not harmless
    leftovers, they are the sheet saying something untrue about the board.

    Falsify: send a decision from a row; bring back the lit edge; make the title depend on the
    phase again.
    """
    tmpl = BOARD_TMPL.read_text(encoding="utf-8")
    at = tmpl.index("function drawSeatTable(")
    wiring = tmpl[at:tmpl.index("\nfunction ", at + 10)]
    assert "sendDecision" not in wiring, (
        "a seat row still sends a decision:\n%s" % "\n".join(
            line for line in wiring.split("\n") if "sendDecision" in line))
    assert "startPlayerChoice" not in wiring, (
        "the seat table still matches the start-player offer it no longer sends")
    assert "draw this seat's board" in wiring, "a row no longer says what pressing it does"
    assert "as the player who begins the round" not in tmpl, (
        "the sheet still offers to name a start player from a seat row")
    import re as _re
    assert not _re.search(r"(?m)^[^/\n]*\.st-choose[^\n]*\{", tmpl), (
        "the lit edge for a sending row is still a rule in the sheet")


def test_a_press_carries_the_token_and_redraws_from_what_comes_back():
    """Falsified by sending without one, or by redrawing from the position pressed FROM.

    THE TOKEN IS THE POINT. A decision is taken from a position, and between the board being
    drawn and the press being made the game may have moved -- another player acting, a new game
    started in another tab. The server compares it and refuses a stale one in words, which beats
    applying a choice to a game it was never about.

    AND THE BOARD ASKS AGAIN RATHER THAN GUESSING. The press knows which seat was named; it does
    not know that naming them ended the round-end, moved the phase and handed the turn to
    somebody else. Only the server knows that.

    A REFUSAL IS SHOWN. The commonest one is the stale token, and a board that quietly did
    nothing would look exactly like a board that had not registered the click.

    AND THE POST ITSELF IS READ IN THE ONE PLACE THAT MAKES IT. There are two things to say to the
    game now -- take this decision, and take this turn back -- so the fetch, the method and the
    unwrapping of a refusal live in `tellTheGame` and the press names the route and the token. A
    second copy of that unwrapping is a second chance to swallow the sentence that says what went
    wrong, which is the failure these last two assertions are about.
    """
    tmpl = BOARD_TMPL.read_text(encoding="utf-8")

    def _body(name):
        at = tmpl.index("function %s(" % name)
        return tmpl[at:tmpl.index("\n}\n", at)]

    body = _body("sendDecision")
    told = _body("tellTheGame")
    assert "token: LEGAL && LEGAL.token" in body, (
        "the press does not carry the position it was taken from:\n%s" % body[:400])
    assert '"/decide"' in body, body[:300]
    assert 'method: "POST"' in told and "fetch(" in told, (
        "the one place that speaks to the game does not post:\n%s" % told[:300])
    assert "answer.ok" in told and "body.error" in told, (
        "a refusal arrives as a status nobody can read rather than as the server's own "
        "words:\n%s" % told)
    assert 'method: "POST"' not in body and "fetch(" not in body, (
        "the press makes its own request beside tellTheGame, so there are two places a refusal "
        "can be swallowed:\n%s" % body)
    assert "findTheGame(" in body, (
        "the board does not ask for the position the decision produced, so it would redraw the "
        "one it pressed from")
    assert "note(String(trouble" in body, (
        "a refusal is swallowed, so a stale press looks like a click that never registered")
    # AND ONE PRESS AT A TIME. Two clicks before the first answer would send the same decision
    # twice, and the second would be refused on a token the board had already replaced.
    assert "if (SENDING) return;" in body, (
        "nothing stops a second press while the first is in flight")


def test_a_builder_takes_its_own_last_output_down_before_it_runs():
    """Falsified by a second round line, a second logo, and art frames that go black.

    `el` APPENDS, ALWAYS. For most of this board's life that was simply true: drawStatus,
    drawArt, drawMarks, drawRound and drawLogo were called once, at the bottom of the file, and
    nothing ever called them again. They are builders, not redraws, and nothing said so because
    nothing needed to.

    THEN THE BOARD STARTED SENDING DECISIONS. A decision produces a new position and the board
    has to draw it, which means running those five again -- and simply calling them appended a
    SECOND round line, a second season note, a second control stack, a second logo and a second
    pair of art frames over the first. The art went black because the new frames were empty and
    sat on top of the old; the round and the season note appeared twice at two different places,
    because the free column had been re-measured between the two.

    REPORTED FROM THE BOARD, not caught here. The drive that was supposed to prove the press
    worked took a screenshot CLIPPED to the seat table, so it saw three rows change and missed a
    wrecked board six inches to the right.

    AND THE SWEEP IS BY WHAT THE BUILDER ITSELF NAMES. Clearing `board.innerHTML` would take the
    grid and the figures down too, which other functions own and no one asked to redraw.

    drawRound IS NOT IN THE LIST BECAUSE IT IS NOT ON THE BOARD. It built `#roundline`, the gold
    "Round: 14" on the status line, and the round panel's title says which round it is now. The
    history above is left as it happened: the doubling this guard exists for is what a second
    round line looked like.
    """
    tmpl = BOARD_TMPL.read_text(encoding="utf-8")
    owns = {
        "drawStatus": ["#status"],
        "drawArt": [".art"],
        "drawMarks": ["#controls"],
        "drawRoundPanel": ["#roundpanel"],
        "drawLogo": ["#logo"],
    }
    for name, selectors in owns.items():
        at = tmpl.index("function %s(" % name)
        head = tmpl[at:at + 240]
        assert "unbuild(" in head, (
            "%s appends without taking its last output down, so drawing a second position "
            "doubles what it makes:\n%s" % (name, head[:200]))
        for selector in selectors:
            assert selector in head, (
                "%s does not sweep %s, which it puts on the board" % (name, selector))

    # AND NOBODY SWEEPS THE WHOLE BOARD, which would take down what these do not own.
    at = tmpl.index("function unbuild(")
    body = tmpl[at:tmpl.index("\n}", at)]
    assert "innerHTML" not in body, (
        "the sweep empties its container rather than removing what was named:\n%s" % body)
    assert "querySelectorAll" in body, body[:200]

    # AND THE REDRAW AFTER A DECISION DOES WHAT THE FIRST DRAW DOES. drawCanvas sizes the stage
    # round the board and ends in fit(); leaving it out is why the duplicate round line landed
    # at a different x from the original rather than on top of it.
    #
    # ASKED OF THE ONE FUNCTION BOTH ROADS GO THROUGH. Two things now reach a position the board
    # was not at -- a decision sent, and a recording stepped -- and they drew it with the same
    # four calls in two places until the block was lifted. The guard follows it: a decision has
    # to reach `drawTheNewPosition`, and that is where the order is checked.
    at = tmpl.index("function sendDecision(")
    send = tmpl[at:tmpl.index("\n}\n", at)]
    assert "drawTheNewPosition();" in send, (
        "a decision does not draw the position it reached:\n%s" % send[:400])
    at = tmpl.index("function drawTheNewPosition(")
    send = tmpl[at:tmpl.index("\n}\n", at)]
    for call in ("drawPhases();", "draw();", "drawCanvas();"):
        assert call in send, (
            "a new position does not %s, so the board it draws is not the board the page opens "
            "with:\n%s" % (call[:-2], send))
