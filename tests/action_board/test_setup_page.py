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

    served = tmpl[tmpl.index("findTheGame(function(served){"):]
    served = served[:served.index("\n});")]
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
