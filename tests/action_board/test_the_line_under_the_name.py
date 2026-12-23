"""The slot under a building's name, which answers one question: when can I have this?

IT USED TO ANSWER ONLY THE FIRST FORM. The line printed the go-live round and nothing else, so
the moment a building arrived it fell silent for the rest of the game -- and a building whose
last hire window had passed looked exactly like one whose window was still ahead. The panel's
title greys for both, through windowPassed, but the panel shows ONE building and the question is
asked of twelve.

AND THE INTERESTING PART IS WHERE IT STAYS SILENT. The brief proposed four sentences and objected
to its own proposal in the same breath: at the end of a turn nearly every building would print
the same one. That was measured before anything was built -- across the 117 positions in
scenarios/ that deal a full board, the end of a turn has 10 to 12 of the 12 sites printing "Not
this turn" together once the buildings have arrived, 11.5 of 12 on average at round 13, while the
same sentence before the action never passes 4 of 12 and is usually 1. So the sentence is kept
where it is news and dropped where it is wallpaper, and the status line says it once instead.

THE FUNCTIONS ARE RUN AND NOT READ. Source text can be fooled -- a string in a dead branch still
reads as a string, and a guard matching "Not this turn" cannot tell the branch that returns it
from the one that does not. So siteWhen and endTurnLine are lifted out of the template whole and
executed in node against a stub, exactly as the seat table's arithmetic is.
"""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess

import pytest

HERE = pathlib.Path(__file__).resolve().parents[1]
ROOT = HERE.parent
TOOL = ROOT / "ui" / "board_v2" / "action_board"
TMPL = TOOL / "action_board_v2.html.tmpl"
REC = ROOT / "ui" / "board_v2" / "buildings" / "recordings" / "building_state.json"


def _function(text, name):
    """One whole `function NAME(...){...}` from the template, by matching its braces."""
    head = "function %s(" % name
    assert text.count(head) == 1, "%s is declared %d times" % (name, text.count(head))
    i = text.index(head)
    j = text.index("{", i)
    depth = 0
    while True:
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
        j += 1


def _node(prelude, expression):
    if shutil.which("node") is None:                                  # pragma: no cover
        pytest.skip("node is not installed")
    script = "%s\nprocess.stdout.write(JSON.stringify(%s));\n" % (prelude, expression)
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def body():
    return TMPL.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def recording():
    return json.loads(REC.read_text(encoding="utf-8"))


# THE WORDS COME OUT OF geometry.py AND NOT OUT OF HERE, so a reworded sentence fails the guard
# that pins the set rather than silently passing everything that reads it.
LINES = {
    "siteWhenRound": "Round %s",
    "siteWhenAfterSow": "After the sow",
    "siteWhenEndOfTurn": "At end of turn",
    "siteWhenRoundEnd": "End of round",
    "siteWhenNotThisTurn": "Not this turn",
    "endTurn": "Confirm End of Turn",
    "endTurnHireLibrary": "Confirm End of Turn, or hire Library",
    "endTurnUseLibrary": "Confirm End of Turn, or send one out from the City",
    "endTurnNoHire": "Confirm End of Turn — nothing more to hire this turn",
}

# A BOARD SMALL ENOUGH TO ASK THE QUESTION OF, with one building per shape of answer. The window
# sets are the engine's own three names in the engine's own order, because "which is next" is the
# whole of what siteWhen computes and a dict in another order would answer a different question.
_STUB = """
var WINDOW_BEFORE_SOW = "before_sow";
var WINDOW_BEFORE_ACTION = "before_action";
var WINDOW_END_OF_TURN = "end_of_turn";
var GEO = {lines: __LINES__};
var BUILDINGS = {
  round: 5,
  hireWindowNames: ["before_sow", "before_action", "end_of_turn"],
  hireWindows: {
    before_sow: ["dormitory", "guild"],
    before_action: ["mill", "guild", "wagon_yard"],
    end_of_turn: ["library", "guild", "wagon_yard"]
  },
  hiredOutsideATurn: ["confession_box"]
};
var S = {seat: 0};
// AND NO RECORD UP, so the round being shown is the position's own. The two functions are the
// page's, not stubs: whether a building has arrived is measured against a round that moves, and
// a harness that answered that question itself would stop testing the one the board asks.
var ROUND_END = null;
__SHOWN_ROUND__
__ARRIVED_YET__
__HIRED_OUTSIDE__
var MOMENT = null;
var HELD = {};
function hireMoment(){ return MOMENT; }
function heldBy(b){ return !!HELD[b.id]; }
__HIRE_WINDOWS_OF__
__SITE_WHEN__
function ask(b, moment){ MOMENT = moment; return siteWhen(b); }
"""


def _prelude(body):
    return (_STUB
            .replace("__LINES__", json.dumps(LINES))
            .replace("__SHOWN_ROUND__", _function(body, "shownRound"))
            .replace("__ARRIVED_YET__", _function(body, "arrivedYet"))
            .replace("__HIRED_OUTSIDE__", _function(body, "hiredOutsideATurn"))
            .replace("__HIRE_WINDOWS_OF__", _function(body, "hireWindowsOf"))
            .replace("__SITE_WHEN__", _function(body, "siteWhen")))


def _ask(body, building, moment, held=None):
    pre = _prelude(body)
    if held:
        pre = pre.replace("var HELD = {};", "var HELD = %s;" % json.dumps(held))
    return _node(pre, "ask(%s, %s)" % (json.dumps(building), json.dumps(moment)))


def _live(bid, **more):
    one = {"id": bid, "liveRound": 3, "donated": False}
    one.update(more)
    return one


# ------------------------------------------------------- the round, and the four silences


@pytest.mark.parametrize("moment", [None, "before_sow", "before_action", "end_of_turn"])
def test_a_building_that_has_not_arrived_prints_its_round_at_every_moment(body, moment):
    """Falsified by gating the arrival line on the turn's moment.

    "Round 7" answers when a building reaches the BOARD, which is a fact about the game rather
    than about this turn -- the same reasoning that kept the countdown on the round rather than
    on the colour when the grey acquired its second cause. A sow under way does not make it
    untrue, and neither does the end of a turn.
    """
    assert _ask(body, _live("mill", liveRound=9), moment) == "Round 9"


def test_a_donated_building_says_nothing_because_red_already_said_it(body):
    """Falsified by answering the hire question for a building nobody can hire ever again.

    A donated building cannot be used by its owner or hired by anyone -- BUILDING_DONATED_IN_EFFECT
    is false -- so "Not this turn" would be a promise about next turn that is not kept.

    ASKED OF A BUILDING WHOSE WINDOW HAS GONE, which is the only place the clause does any work.
    Mill donated at the moment Mill is takeable comes back silent either way, because the window
    is open and the open-now branch answers first; it took Dormitory after the lift to tell a
    board that respects the red from one that does not.
    """
    assert _ask(body, _live("dormitory", donated=True), "before_action") == ""
    assert _ask(body, _live("library", donated=True), "before_sow") == ""


def test_a_building_already_yours_is_asked_nothing(body):
    """Falsified by printing a hire answer over something bought and paid for."""
    assert _ask(body, _live("mill"), "before_sow", held={"mill": True}) == ""


def test_a_sow_under_way_is_not_a_moment_and_gets_no_answer(body):
    """Falsified by answering out of a moment the turn is not standing in.

    hireMoment() returns null from the first acolyte lifted until the last one lands, because
    nothing may be hired during a sow. There is no "when" to give that is about now.
    """
    assert _ask(body, _live("mill"), None) == ""


def test_a_window_open_now_says_nothing_and_leaves_it_to_the_press(body):
    """Falsified by printing "Now", which the hire press standing there already says.

    AND NOT GATED ON WHETHER THE ENGINE WOULD ALLOW IT. The press is absent when the price is
    refused -- that is what says you cannot pay -- while this line answers WHEN, and the answer
    to when is still now. Gating it on affordability would put "Not this turn" under a building
    whose window is open, which is false.
    """
    assert _ask(body, _live("dormitory"), "before_sow") == ""
    assert _ask(body, _live("mill"), "before_action") == ""
    assert _ask(body, _live("library"), "end_of_turn") == ""


# ----------------------------------------------------------- the three sentences it does print


def test_the_next_moment_is_named_when_it_is_after_the_sow(body):
    """Falsified by naming the last window instead of the next one."""
    assert _ask(body, _live("mill"), "before_sow") == "After the sow"


def test_the_next_moment_is_named_when_it_is_the_end_of_the_turn(body):
    """Falsified by collapsing the two future answers into one sentence.

    Library can only be taken at the end of a turn, so at the start of one the honest answer is
    the end of the turn and not "after the sow" -- which would be a moment at which it still
    cannot be had.
    """
    assert _ask(body, _live("library"), "before_sow") == "At end of turn"
    assert _ask(body, _live("library"), "before_action") == "At end of turn"


def test_a_window_that_has_gone_says_so_before_the_action(body):
    """Falsified by dropping the sentence everywhere rather than where it is wallpaper.

    This is the half of the proposal that survives measurement: before the action, at most 4 of
    the 12 sites print this together and usually 1, so it is news. Dormitory's one window shuts
    the instant the acolytes come up.
    """
    assert _ask(body, _live("dormitory"), "before_action") == "Not this turn"
    assert _ask(body, _live("dormitory"), "end_of_turn") == ""


def test_the_same_sentence_is_withheld_at_the_end_of_a_turn(body):
    """Falsified by printing it at every moment, which is the proposal the brief objected to.

    THIS IS THE MEASURED DECISION AND THE ONE WORTH BREAKING. At the end of a turn the answer is
    the same for nearly every building on the board -- 10 to 12 of 12 once they have arrived --
    and twelve sites printing one sentence is not twelve facts, it is one fact about the MOMENT
    printed twelve times. The moment says it once, on the status line, through endTurnNoHire.

    Both of these have a window that has gone by the end of a turn; neither says so.
    """
    assert _ask(body, _live("dormitory"), "end_of_turn") == ""
    assert _ask(body, _live("mill"), "end_of_turn") == ""


def test_the_next_window_is_named_and_not_the_last_one(body):
    """Falsified by reading the end of the window list instead of the first one past here.

    Wagon Yard can be taken before the action AND at the end of the turn. At the start of a turn
    the useful answer is the first of those -- "after the sow" is when the player can act on it,
    and naming the later moment would send them past the earlier one. The two are only
    distinguishable on a building with more than one window still ahead, which is why the stub
    has one.
    """
    assert _ask(body, _live("wagon_yard"), "before_sow") == "After the sow"
    assert _ask(body, _live("wagon_yard"), "before_action") == ""
    assert _ask(body, _live("wagon_yard"), "end_of_turn") == ""


def test_a_building_open_at_every_moment_never_prints_anything(body):
    """Falsified by answering "After the sow" for something takeable right now.

    Guild is in all three windows, which is why the shimmer says nothing about it until the end
    of a turn. The same reasoning applies here: there is no later moment worth naming while this
    one is open.
    """
    for moment in ("before_sow", "before_action", "end_of_turn"):
        assert _ask(body, _live("guild"), moment) == ""


# ------------------------------------------------------------------ and the line that says it once


_END_STUB = """
var GEO = {lines: __LINES__};
var BUILDINGS = {endOfTurnEffect: ["library"], hiredOutsideATurn: ["confession_box"]};
var S = {seat: 0};
var WALK = {at: null, why: __WHY__};
var LIB = {id: "library", name: "Library"};
function buildingById(id){ return id === "library" ? LIB : null; }
function inEffectFor(){ return __IN_EFFECT__; }
function hireableNow(){ return __HIREABLE__; }
function anythingHireable(){ return __ANYTHING__; }
__END_TURN_LINE__
"""


def _end(body, in_effect=False, hireable=False, anything=False, why=None):
    pre = (_END_STUB
           .replace("__LINES__", json.dumps(LINES))
           .replace("__WHY__", json.dumps(why))
           .replace("__IN_EFFECT__", json.dumps(in_effect))
           .replace("__HIREABLE__", json.dumps(hireable))
           .replace("__ANYTHING__", json.dumps(anything))
           .replace("__END_TURN_LINE__", _function(body, "endTurnLine")))
    return _node(pre, "endTurnLine()")


def test_the_status_line_says_it_once_when_nothing_at_all_can_be_hired(body):
    """Falsified by leaving the plain line there, which is the silence the sites now keep.

    The sites stop saying "Not this turn" at the end of a turn on the understanding that this
    line says it for the board. If this clause goes, the fact is said nowhere at all and the
    change has subtracted rather than moved.
    """
    assert _end(body) == LINES["endTurnNoHire"]


def test_it_does_not_claim_nothing_is_hireable_while_something_is(body):
    """Falsified by gating the fourth form on Library rather than on the whole board.

    Three buildings besides Library sit in the engine's end_of_turn window -- Guild, Confession
    Box and Wagon Yard -- so a line that asked only about Library would announce "nothing more to
    hire" in the position where one of those is on offer. That is why this could not simply be
    the else of the two Library clauses above it.
    """
    assert _end(body, anything=True) == LINES["endTurn"]


def test_librarys_own_two_forms_are_untouched(body):
    """Falsified by letting the new clause run before them.

    The fourth form is a fallback and not a replacement: a Library you hold gets the move, and a
    Library you can buy gets the price, exactly as before.

    AND THE POSITION THAT TELLS THEM APART IS A LIBRARY ALREADY YOURS. Holding it is not the same
    as being able to hire it, so a board where you own Library and nothing at all is on offer has
    nothing hireable AND something to do -- and a fourth form placed above these two would take
    the move away and say there was nothing left.
    """
    assert _end(body, in_effect=True, anything=False) == LINES["endTurnUseLibrary"]
    assert _end(body, in_effect=True, anything=True) == LINES["endTurnUseLibrary"]
    assert _end(body, hireable=True, anything=True) == LINES["endTurnHireLibrary"]


# ------------------------------------------------------------------------- what the page wires up


def test_the_slot_is_written_from_siteWhen_and_from_nothing_else(body):
    """Falsified by leaving the old `"Round " + b.liveRound` behind beside the new call.

    Two writers for one slot is two rules for one sentence, which is the shape every fact on this
    board has been collapsed out of.
    """
    i = body.index("function paintBuildingSites(")
    j = body.index("\nfunction ", i + 10)
    pass_body = body[i:j]
    assert ".bwhen" in pass_body, "the pass does not write the slot at all"
    assert "siteWhen(b)" in pass_body, "the pass does not ask siteWhen"
    assert '"Round " +' not in pass_body, "the old round is still typed into the pass"


def test_the_sentence_reaches_a_screen_reader(body):
    """Falsified by writing only the slot, which is aria-hidden.

    .bwhen carries aria-hidden so the button's name is not read twice over. That cost nothing
    while the slot held a go-live round nobody was told about; it costs an answer now, so the
    answer goes on the button's own label.
    """
    i = body.index("function paintBuildingSites(")
    j = body.index("\nfunction ", i + 10)
    pass_body = body[i:j]
    assert 'setAttribute("aria-label"' in pass_body, (
        "the site's label is not written, so the sentence is said to the eye only")


def test_every_sentence_the_line_can_say_is_one_that_was_measured(body):
    """Falsified by adding a fifth sentence without measuring it.

    THE SLOT HANGS BELOW THE SITE AND THE GRID GIVES BACK EXACTLY `roundDrop` FOR IT, and .bsite
    carries white-space:nowrap, so a sentence too wide does not wrap -- it runs out sideways into
    the site beside it. Measured in the page at --word-size 14px Georgia against a 128px site:
    "After the sow" 65.4, "At end of turn" 67.8, "End of round" 63.4, "Not this turn" 60.8,
    "Round 24" 47.1. All of them clear by half the site, and a new one has to be measured rather
    than assumed.

    MEASURED THROUGH THE STAGE AND DIVIDED BACK. The board is drawn scaled, so a .bsite's computed
    size is 17.5px and a span measured beside it comes out 1.25x these numbers -- which is how the
    four above were reproduced to the tenth before the fifth was added, and the check that the
    fifth was measured the same way.
    """
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("_abv2_geo", TOOL / "geometry.py")
    geo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = geo
    sys.path.insert(0, str(TOOL))
    try:
        spec.loader.exec_module(geo)
    finally:
        sys.path.remove(str(TOOL))
    said = {k: v for k, v in geo.LINES.items() if k.startswith("siteWhen")}
    assert said == {k: v for k, v in LINES.items() if k.startswith("siteWhen")}, (
        "the sentences under a name have changed and this guard carries the measurements: "
        "measure the new set in the page against GEO.site.width before repinning it")


def test_every_building_is_hired_in_a_window_or_outside_a_turn(body, recording):
    """Falsified by an engine that says nothing at all about when a building is hired.

    THE DAY CAME. This guard used to say "all 24 are in at least one of the three sets today, and
    the day one is not, 'Not this turn' would be printed under something that can never be hired
    at all, which is a different sentence". The Confession Box is that building: it is taken in
    the round end's own sequence and in no moment of a turn, and the different sentence is "End of
    round".

    SO THE CLAIM IS A PARTITION AND NOT A COVER. Every building is named by the windows or by the
    set of those hired outside a turn, and by exactly one of the two -- a building in both would
    have the board saying "at this moment of your turn" and "when nobody has a turn" under one
    name. What the original guard protected against is untouched: a building named by neither is
    still a card whose hire the line would never explain.
    """
    windows = recording.get("hire_windows") or {}
    assert windows, "the recording carries no hire windows"
    covered = set()
    for ids in windows.values():
        covered.update(ids)
    outside = set(recording.get("hired_outside_a_turn") or [])
    assert outside, (
        "the recording names nothing as hired outside a turn, and the Confession Box is")
    missing = sorted(b["id"] for b in recording["buildings"]
                     if b["id"] not in covered and b["id"] not in outside)
    assert not missing, (
        "these are on the board, in no hire window, and not named as hired outside a turn, so "
        "the line would say 'Not this turn' about something that can never be hired in one: %s"
        % ", ".join(missing))
    both = sorted(covered & outside)
    assert not both, (
        "%s is named as hired at a moment of a turn AND as hired outside one, and the line has "
        "to pick: %s" % ("one building" if len(both) == 1 else "these", ", ".join(both)))
