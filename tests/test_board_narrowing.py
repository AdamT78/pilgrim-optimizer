"""The board's own filter, driven over every offer the engine makes.

THE PAGE NARROWS AND NEVER BUILDS. It reads what each offered turn ANSWERS -- published by
`pilgrim/io/board/offers.py` -- and keeps the turns that still match what the player has said.
Since step 5b that is a loop over one table of questions rather than a clause per question
threaded into one function, and this is that table held against the engine's own offers.

THE PAGE'S OWN CODE AND NOT A COPY OF IT. The rows, the matchers and the loop are lifted out of
`action_board_v2.html.tmpl` and run in node. A test that spelled the matching again would agree
with itself and say nothing about the board.

WHY NOT IN tests/action_board/. That lane runs without the engine on purpose -- see
`tests/action_board/test_recorder_preamble.py` -- and what is being asked here is how the filter
behaves over real positions, which needs `legal_actions`. The lane there drives the same filter
against recorded trees and invented offers; this one drives it against every offer in both
corpora.
"""

from __future__ import annotations

import glob
import json
import pathlib
import shutil
import subprocess
import tempfile

import pytest

from pilgrim.io.board import capture_answers
from pilgrim.io.board.offers import QUESTIONS
from pilgrim.io.scenarios import load_scenario

ROOT = pathlib.Path(__file__).resolve().parents[1]
TMPL = ROOT / "ui" / "board_v2" / "action_board" / "action_board_v2.html.tmpl"

CORPORA = sorted(glob.glob("scenarios/*.json")) + sorted(glob.glob("scenarios/playtest/*.json"))

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

# THE NINE QUESTIONS THIS BOARD HAS A CONTROL FOR. The other eight are published and named by the
# status line as not askable here yet; steps 6 to 8 of the plan give them controls.
ASKED_HERE = (
    "walk", "tile", "resolution", "ordination", "tithe", "tax_i", "tax_ii", "allocation", "alms",
)

# AND WHICH OF THEM ARE MATCHED BY EQUALITY, which is what makes the claim below non-circular: a
# survivor must agree on every one of these, compared here rather than by the matcher under test.
# `tax_ii` is not among them because it accumulates -- a turn taking two stone is still on offer
# after one stone has been pressed -- and `walk` is not because it is matched through the tree.
MATCHED_EXACTLY = ("tile", "resolution", "tithe", "tax_i", "allocation", "alms")


def _function(text: str, name: str) -> str:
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
                break
        j += 1
    return text[i:j + 1]


def _table(text: str, name: str) -> str:
    """One whole `var NAME = [...];`, by matching its brackets."""
    head = "var %s = [" % name
    assert text.count(head) == 1, "%s is declared %d times" % (name, text.count(head))
    i = text.index(head)
    j = text.index("[", i)
    depth = 0
    while True:
        if text[j] == "[":
            depth += 1
        elif text[j] == "]":
            depth -= 1
            if depth == 0:
                break
        j += 1
    return text[i:j + 2]


def _prelude(tmpl: str) -> str:
    """The page's filter, with the state a player's presses would have put it in.

    WHAT IS STUBBED IS THE BOARD AND NOT THE FILTER. `sowPos` and `dutyOf` turn a tile's slug into
    a position and a pressed box into an engine action; here the presses are given directly as the
    answers of the offer being driven towards, so those two are the identity and the resolution is
    handed over ready-made. Everything that decides which turns survive is the page's own.

    THE PRESSES ARE PUT IN AS THE PAGE WOULD HOLD THEM, not as the answers are published: a tile
    as a position, an ordination as the KIND of step its box draws, an arrangement as the net the
    board builds a press at a time, a payment as the pair of counters. Turning one into the other
    is what a control does, and it is this harness's job rather than the filter's.
    """
    return "\n".join([
        "var S = {duty: null, slot: null, tithe: null, tax1: null, tax2: [],",
        "         alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}};",
        "var WALK = {at: null, leaf: null};",
        "var SOW = {nodes: {}};",
        "var IDS_UNDER = {};",
        "var LIVE_TURN = null;",
        "var SAID = null;",
        # THE TILE AND THE BOX, HANDED OVER READY-MADE. See the note above.
        "function sowPos(x){ return x; }",
        "function chosenResolution(){ return SAID; }",
        "function allocMoved(){ for (var k in S.allocNet) if (S.allocNet[k]) return true;"
        " return false; }",
        "function almsPaid(){ return S.alms.silver + S.alms.wheat > 0; }",
        _function(tmpl, "taxHoldsAll"),
        _function(tmpl, "forgetIdsUnder"),
        _function(tmpl, "idsEndingAt"),
        _function(tmpl, "idsUnder"),
        _function(tmpl, "answeredResolution"),
        _function(tmpl, "allocSamePairs"),
        _table(tmpl, "ASKS"),
        _function(tmpl, "liveStillOffered"),
        # ONE OFFER'S ANSWERS PUT IN AS PRESSES, and the filter asked what is left.
        """
        function pressTowards(one){
          var a = one.answers;
          S.duty = a.tile; S.slot = "actionA";
          SAID = {resolution: a.resolution,
                  step: a.ordination.length ? a.ordination[0] : null,
                  tithe: a.tithe};
          S.tax1 = a.tax_i;
          S.tax2 = a.tax_ii.slice();
          S.allocNet = {};
          for (var i = 0; i < a.allocation.length; i++)
            S.allocNet[a.allocation[i][0]] = a.allocation[i][1];
          S.alms = {silver: a.alms[0], wheat: a.alms[1]};
          return liveStillOffered().map(function(t){ return t.id; });
        }
        """,
    ])


def _ask(prelude: str, expression: str):
    """One expression against the page's own code, in node.

    THROUGH A FILE WHEN THE SCRIPT IS LONG, because `node -e` takes the whole program as one
    argument and the operating system has a limit on it. A position's answer sheet passes that
    easily -- 800 offers is most of a megabyte -- and the failure is an OSError about an argument
    list rather than anything about the board.
    """
    script = "%s\nprocess.stdout.write(JSON.stringify(%s));\n" % (prelude, expression)
    if len(script) < 100_000:
        done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
        return json.loads(done.stdout)
    with tempfile.TemporaryDirectory(prefix="board-narrowing-") as where:
        path = pathlib.Path(where) / "run.js"
        path.write_text(script, encoding="utf-8")
        done = subprocess.run(["node", str(path)], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


@needs_node
@pytest.mark.parametrize("path", CORPORA, ids=lambda p: pathlib.Path(p).stem)
def test_one_offers_answers_keep_the_offers_that_match_them(path: str) -> None:
    """Falsified by a filter that loses the turn the player answered towards.

    THE TURN ITSELF MUST SURVIVE. Everything else about the filter is a matter of how far it
    narrows; this is the one thing that would be a bug in any position. A board that dropped the
    turn a player had pressed their way to would leave the confirm dark with every answer given --
    which is the fault the whole of this plan is about.

    AND EVERY SURVIVOR AGREES ON WHAT IS MATCHED BY EQUALITY, compared here and not by the matcher
    under test. The two that are not compared that way are named in MATCHED_EXACTLY's note: step
    II accumulates, and the walk is matched through the tree.

    THE WALK IS NOT ANSWERED HERE. It is answered by standing on a node of the wheel, which the
    lab lane drives against the recorded trees; with no node the row reads "not answered yet" and
    narrows nothing, so what this measures is the other eight.
    """
    scenario = load_scenario(path)
    sheet = capture_answers(scenario.state, scenario.config)
    offers = sheet["offers"]
    if not offers:
        pytest.skip("%s offers no whole turn" % path)

    answers = {one["id"]: one["answers"] for one in offers}
    prelude = "\n".join([
        _prelude(TMPL.read_text(encoding="utf-8")),
        "LIVE_TURN = %s;" % json.dumps(
            [{"id": one["id"], "answers": one["answers"]} for one in offers], default=list
        ),
    ])
    kept = _ask(
        prelude,
        "(function(){ var out = {}, i;"
        " for (i = 0; i < LIVE_TURN.length; i++)"
        "   out[LIVE_TURN[i].id] = pressTowards(LIVE_TURN[i]);"
        " return out; })()",
    )

    assert set(kept) == set(answers), "the filter was not driven towards every offer"
    for one, survivors in kept.items():
        if len(set(answers[one]["ordination"])) > 1:
            # A TURN NO PRESS CAN REACH, AND THE FILTER IS RIGHT TO DROP IT. An ordination that
            # mixes ordaining and missioning cannot be pressed for: each box names one kind, so
            # there is no sequence of presses whose answer is "some of each". Finding 4 of the
            # plan counts these; the test below pins how many, so this exception cannot quietly
            # grow to cover a turn that IS reachable.
            assert one not in survivors, (
                "%s mixes ordination kinds and the filter kept it anyway, so a press that names "
                "one kind is matching a turn that does both" % one
            )
            continue
        assert one in survivors, (
            "%s answered towards its own turn and the filter dropped it" % one
        )
        for other in survivors:
            for question in MATCHED_EXACTLY:
                assert answers[other][question] == answers[one][question], (
                    "%s survived answering towards %s and they disagree about %s"
                    % (other, one, question)
                )


@needs_node
def test_the_questions_the_board_can_ask_are_the_rows_it_has(path=None) -> None:
    """Falsified by a row for a question the server does not publish, or the other way about.

    THE TABLE IS THE ONE PLACE A QUESTION IS WRITTEN DOWN on the page, so a row naming a question
    the sheet has never heard of is a control narrowing on nothing. The eight without a row are
    the ones steps 6 to 8 give controls to, and the status line names them as not askable yet.
    """
    tmpl = TMPL.read_text(encoding="utf-8")
    rows = _ask(
        "\n".join([
            "var WALK = {at: null, leaf: null}, S = {}, SOW = {nodes: {}}, IDS_UNDER = {};",
            "function sowPos(){} function chosenResolution(){} function allocMoved(){}",
            "function almsPaid(){} function taxHoldsAll(){} function idsUnder(){}",
            "function idsEndingAt(){}",
            _function(tmpl, "answeredResolution"),
            _function(tmpl, "allocSamePairs"),
            _table(tmpl, "ASKS"),
        ]),
        "ASKS.map(function(row){ return row.q; })",
    )
    assert rows == list(ASKED_HERE), rows
    assert set(rows) <= set(QUESTIONS), (
        "the board has a row for a question nothing publishes: %s"
        % sorted(set(rows) - set(QUESTIONS))
    )
    assert sorted(set(QUESTIONS) - set(rows)) == [
        "bank", "construct", "customs_house", "donated_building", "hire", "payment",
        "scriptorium", "wagon_yard",
    ], sorted(set(QUESTIONS) - set(rows))


def test_the_turns_no_press_can_reach_are_the_three_classes_finding_four_names() -> None:
    """Falsified by a fourth class of turn the board cannot ask for, arriving unnoticed.

    THREE WAYS A TURN CAN BE UNREACHABLE and all three are the board's doing rather than the
    engine's:

      * ITS RESOLUTION HAS NO BOX. `build_roads_deferred` is declared unbuilt in duty_text.json
        and `construct_building_and_road_deferred` is named by nothing at all, so no press can
        say either.
      * ITS ORDINATION MIXES KINDS. Each box ordains or missions; a turn that does some of each
        answers to no single press, which the filter above demonstrates by dropping it.

    COUNTED FROM THE SHEET AND THE PAGE'S OWN TABLE OF BOXES, not from a list typed here: which
    resolutions have a box is duty_text.json's to say, and a box added next week moves these
    numbers rather than going unnoticed.

    STEP 7 REACHES THE ORDINATIONS, by asking how many steps; the other two need a box. Until
    then these are turns the engine offers and the board cannot send, which is worth a number
    rather than a shrug.
    """
    import collections

    boxes = set()

    def walk(value):
        if isinstance(value, dict):
            for key, inner in value.items():
                if key == "engineAction" and isinstance(inner, str):
                    boxes.add(inner)
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    walk(json.loads((ROOT / "ui" / "board_v2" / "duty_text.json").read_text(encoding="utf-8")))
    assert "produce_wheat" in boxes and "give_alms_paid" in boxes, (
        "duty_text.json was read for the wrong thing; these two have boxes"
    )

    counted: collections.Counter = collections.Counter()
    offers = 0
    for path in CORPORA:
        scenario = load_scenario(path)
        for one in capture_answers(scenario.state, scenario.config)["offers"]:
            answers = one["answers"]
            offers += 1
            if len(set(answers["ordination"])) > 1:
                counted["an ordination that mixes kinds"] += 1
            elif answers["resolution"] not in boxes and answers["resolution"] != "tithe":
                counted[answers["resolution"]] += 1

    assert dict(counted) == {
        "build_roads_deferred": 255,
        "construct_building_and_road_deferred": 68,
        "an ordination that mixes kinds": 35,
    }, dict(counted)
    assert offers == 7041, offers


def _dressed(answers: dict) -> dict:
    """The same offer in the shape the clause filter reads.

    THE HARNESS PRESENTS AND THE FILTERS NARROW. One filter reads what a turn answers and the
    other reads fields dressed by the page; both are handed the same facts here, so a difference
    between them is a difference in how they narrow and not in what they were told.
    """
    net = {space: delta for space, delta in answers["allocation"]}
    return {
        "duty": answers["tile"],
        "resolution": answers["resolution"],
        "steps": list(answers["ordination"]),
        "tithe": answers["tithe"],
        "tax1": answers["tax_i"],
        "tax2": list(answers["tax_ii"]),
        "allocNet": net,
        "allocCost": len(net),
        "alms": {"silver": answers["alms"][0], "wheat": answers["alms"][1]},
    }


@needs_node
@pytest.mark.parametrize("path", CORPORA, ids=lambda p: pathlib.Path(p).stem)
def test_the_table_and_the_clauses_keep_the_same_turns_after_every_answer(path: str) -> None:
    """Falsified by the table narrowing differently from the clauses it replaces.

    THE WHOLE POINT OF KEEPING BOTH FOR ONE PULL REQUEST. `liveStillOffered` is a loop over one
    table now; `liveStillOfferedByClause` is the eight clauses it replaced, written out one after
    another. They are driven side by side here over every offer in the position, answer by answer,
    and must keep the same ids at every step -- not merely at the end, because a filter that
    narrowed too far in the middle and recovered would leave controls dark for a press or two.

    ANSWER BY ANSWER AND IN THE ORDER A PLAYER GIVES THEM: the tile, then the box on it, then
    taxation's two a resource at a time, then an arrangement, then a payment. Step II is pressed
    one resource at a time on purpose -- it is the one answer that accumulates, so a filter that
    compared it whole would agree at the end and disagree in the middle.

    THE CLAUSE FILTER GOES IN 5C and this test with it.
    """
    scenario = load_scenario(path)
    offers = capture_answers(scenario.state, scenario.config)["offers"]
    if not offers:
        pytest.skip("%s offers no whole turn" % path)

    prelude = "\n".join([
        _prelude(TMPL.read_text(encoding="utf-8")),
        "function allocSame(a, b){ var k;"
        " for (k in a) if (a[k] !== (b[k] || 0)) return false;"
        " for (k in b) if (b[k] !== (a[k] || 0)) return false; return true; }",
        "function almsSame(a, b){ return a.silver === b.silver && a.wheat === b.wheat; }",
        _function(TMPL.read_text(encoding="utf-8"), "liveStillOfferedByClause"),
        "LIVE_TURN = %s;" % json.dumps(
            [
                dict(_dressed(one["answers"]), id=one["id"], answers=one["answers"])
                for one in offers
            ],
            default=list,
        ),
        # THE PRESSES, IN THE ORDER THEY HAPPEN, with both filters asked after each one.
        """
        function bothAfterEachAnswer(one){
          var a = one.answers, out = [], i;
          function both(){
            var byTable = liveStillOffered().map(function(t){ return t.id; }).sort();
            var byClause = liveStillOfferedByClause().map(function(t){ return t.id; }).sort();
            out.push([byTable, byClause]);
          }
          S = {duty: null, slot: null, tithe: null, tax1: null, tax2: [],
               alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}};
          SAID = null;
          both();
          S.duty = a.tile; S.slot = "actionA";
          SAID = {resolution: a.resolution,
                  step: a.ordination.length ? a.ordination[0] : null,
                  tithe: a.tithe};
          both();
          if (a.tax_i){ S.tax1 = a.tax_i; both(); }
          for (i = 0; i < a.tax_ii.length; i++){ S.tax2.push(a.tax_ii[i]); both(); }
          if (a.allocation.length){
            for (i = 0; i < a.allocation.length; i++)
              S.allocNet[a.allocation[i][0]] = a.allocation[i][1];
            both();
          }
          if (a.alms[0] || a.alms[1]){
            S.alms = {silver: a.alms[0], wheat: a.alms[1]};
            both();
          }
          return out;
        }
        """,
    ])

    disagreed = _ask(
        prelude,
        "(function(){ var out = [], i, j, steps;"
        " for (i = 0; i < LIVE_TURN.length; i++){"
        "   steps = bothAfterEachAnswer(LIVE_TURN[i]);"
        "   for (j = 0; j < steps.length; j++)"
        "     if (JSON.stringify(steps[j][0]) !== JSON.stringify(steps[j][1]))"
        "       out.push([LIVE_TURN[i].id, j, steps[j][0].length, steps[j][1].length]);"
        " } return out; })()",
    )
    assert not disagreed, (
        "the table and the clauses kept different turns at %d points, first: %s"
        % (len(disagreed), disagreed[:3])
    )


@needs_node
def test_a_press_in_another_order_reaches_the_same_turn() -> None:
    """Falsified by a board that refuses a player who pressed the same answer differently.

    TWO ANSWERS HAVE MORE THAN ONE SPELLING and the engine writes one of them. A taxation gain is
    a MULTISET -- the engine lists it sorted and a player presses the counters in whatever order
    they like -- and an arrangement is a NET, so a player who drags an acolyte out and back has
    arranged nothing. Read literally, the board would refuse both.

    THE SHEET NORMALISES BOTH and the page's own matchers are what this drives: step II by
    containment, an arrangement by its net. Neither is visible in a count of offers no press can
    separate -- no two offers differ only in those -- which is why they have a test of their own
    and why the plan carries a clause for them.
    """
    offers = None
    for path in CORPORA:
        scenario = load_scenario(path)
        found = [
            one
            for one in capture_answers(scenario.state, scenario.config)["offers"]
            # TWO DIFFERENT RESOURCES, because pressing two of the same backwards is the same
            # sequence and would measure nothing.
            if len(set(one["answers"]["tax_ii"])) > 1
        ]
        if found:
            offers = capture_answers(scenario.state, scenario.config)["offers"]
            wanted = found[0]
            break
    assert offers, "no corpus position offers a taxation gain of two resources"
    assert len(set(wanted["answers"]["tax_ii"])) > 1, (
        "the gain found takes the same resource twice, so pressing it backwards is the same "
        "sequence and this would measure nothing: %s" % (wanted["answers"]["tax_ii"],)
    )

    prelude = "\n".join([
        _prelude(TMPL.read_text(encoding="utf-8")),
        "LIVE_TURN = %s;" % json.dumps(
            [{"id": one["id"], "answers": one["answers"]} for one in offers], default=list
        ),
    ])
    got = _ask(
        prelude,
        """(function(){
          var one = LIVE_TURN.filter(function(t){ return t.id === %s; })[0], a = one.answers, i;
          function clean(){
            S = {duty: a.tile, slot: "actionA", tithe: a.tithe, tax1: a.tax_i, tax2: [],
                 alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0}};
            SAID = {resolution: a.resolution,
                    step: a.ordination.length ? a.ordination[0] : null, tithe: a.tithe};
          }
          var out = {gain: a.tax_ii};
          clean();
          for (i = 0; i < a.tax_ii.length; i++) S.tax2.push(a.tax_ii[i]);
          out.forwards = liveStillOffered().map(function(t){ return t.id; });
          clean();
          for (i = a.tax_ii.length - 1; i >= 0; i--) S.tax2.push(a.tax_ii[i]);
          out.backwards = liveStillOffered().map(function(t){ return t.id; });
          // AND AN ACOLYTE DRAGGED OUT AND BACK, which arranges nothing: the net the board holds
          // is empty, so the row reads "not answered yet" and the turn that moves nobody is
          // still on offer.
          clean();
          S.allocNet = {};
          S.allocNet.abbey = -1; S.allocNet.fields = 1;
          S.allocNet.abbey = 0; S.allocNet.fields = 0;
          out.outAndBack = liveStillOffered().length;
          clean();
          out.untouched = liveStillOffered().length;
          return out;
        })()""" % json.dumps(wanted["id"]),
    )

    assert got["forwards"] == got["backwards"], (
        "pressing %s backwards kept different turns: %d against %d"
        % (got["gain"], len(got["forwards"]), len(got["backwards"]))
    )
    assert wanted["id"] in got["forwards"], (
        "the turn the presses were aiming at is not among the ones kept"
    )
    assert got["outAndBack"] == got["untouched"] and got["untouched"] > 0, (
        "an acolyte dragged out and back narrowed the offers: %d against %d"
        % (got["outAndBack"], got["untouched"])
    )
