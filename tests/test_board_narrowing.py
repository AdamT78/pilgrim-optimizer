"""The board's own filter, driven over every offer the engine makes.

THE PAGE NARROWS AND NEVER BUILDS. It reads what each offered turn ANSWERS -- published by
`pilgrim/io/board/offers.py` -- and keeps the turns that still match what the player has said.
Since step 5b that is a loop over one table of questions rather than a clause per question
threaded into one function, and this is that table held against the engine's own offers.

THE PAGE'S OWN CODE AND NOT A COPY OF IT. The rows, the matchers and the loop are lifted out of
`action_board_v2.html.tmpl` and run in node. A test that spelled the matching again would agree
with itself and say nothing about the board.

THE CLAUSE FILTER IT REPLACED IS GONE, and the test that drove the two side by side with it. For
one pull request they ran together over every offer in both corpora and kept the same turns after
every answer; that was step 5b's guard and step 5c is where the clauses go.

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
import re
import shutil
import subprocess
import tempfile

import pytest

from pilgrim.io.board import capture_answers
from pilgrim.io.board.offers import QUESTIONS
from pilgrim.io.scenarios import load_scenario
from pilgrim.rules.buildings import ROUTE_BUILDING_IDS

ROOT = pathlib.Path(__file__).resolve().parents[1]
TMPL = ROOT / "ui" / "board_v2" / "action_board" / "action_board_v2.html.tmpl"

CORPORA = sorted(glob.glob("scenarios/*.json")) + sorted(glob.glob("scenarios/playtest/*.json"))

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

# EVERY QUESTION A TURN ON THIS BOARD STILL ANSWERS, which is fifteen of the sheet's eighteen.
ASKED_HERE = (
    "walk", "tile", "resolution", "ordination", "tithe", "tax_i", "tax_ii", "allocation", "alms",
    # AND THE BUILDING A BOX NAMES, AND THE ROADS A PLAN LAYS, which arrived in step 7b. The first
    # two are one field and two rows -- a card is named for a donation or for a construction and
    # never for both, because each belongs to a resolution and a turn has one.
    "donated_building", "built",
    # AND THREE BUILDINGS' OWN ABILITIES. Two are a yes and nothing more; the Bank is a count of
    # silver pressed on the counters.
    "scriptorium", "customs_house", "bank",
    "roads",
)

# AND THE THREE THE SHEET PUBLISHES THAT NO ROW ASKS, because no turn the board holds answers
# them: the building a turn hires, what pays for it, and the hire a Wagon Yard takes for nothing.
# A hire is a step of its own, paid when it is pressed -- ruled 28 December 2026 -- so a turn
# that says any of the three is refused where the offers are read. They had a row each until
# 30 December 2026, and each row matched every turn there was.
ANSWERED_AT_THE_DOOR = ("hire", "payment", "wagon_yard")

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
        "var S = {steps: [], named: null, named_roads: 0, used: {}, bankSilver: 0, duty: null, slot: null, tithe: null, tax1: null, tax2: [],",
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
        "var NOTHING_HIRED = %s;" % _decl(tmpl, "NOTHING_HIRED"),
        "var SILENCES = %s;" % _decl(tmpl, "SILENCES"),
        _function(tmpl, "firstOf"),
        _function(tmpl, "silenceAnswers"),
        _function(tmpl, "abilityTaken"),
        # NO CARD FREES A HIRE ON A BOARD WITH NO ROWS, so the presses below answer as they
        # always have. The door a board's offers come through is the page's own.
        "var BUILDINGS = {rows: []};",
        _function(tmpl, "freesAHire"),
        _function(tmpl, "hiresAsItGoes"),
        _function(tmpl, "namedUnder"),
        _table(tmpl, "ASKS"),
        _function(tmpl, "liveStillOffered"),
        _function(tmpl, "liveValuesOf"),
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
          // AND THE ORDINATION'S STEPS AS THE PRESSES THAT MADE THEM. Since step 7a the two
          // boxes on that tile are steps of one action, so the answer is the list and not the
          // kind -- pressed in the order the offer spells them, which the guard below then
          // presses backwards to show the order is not an answer.
          S.steps = a.ordination.slice();
          // AND THE BUILDING THE BOX NAMED, AND THE ROADS. One field answers both questions
          // because they are never asked at once; whichever the offer carries is the press.
          S.named = a.donated_building !== null ? a.donated_building : a.built;
          S.named_roads = a.roads || 0;
          // AND THE BUILDINGS WHOSE ABILITIES THE TURN TAKES, which are a press each, plus the
          // Bank's silver, pressed on the counters a coin at a time.
          S.used = {};
          if (a.scriptorium) S.used.scriptorium = true;
          if (a.customs_house) S.used.customs_house = true;
          S.bankSilver = (a.bank && a.bank[0]) ? a.bank[2] : 0;
          // AND NO HIRE IS PRESSED, because none is owed: a turn the board holds hires nothing,
          // and a hire made before it is a step the position already shows.
          return liveStillOffered().map(function(t){ return t.id; });
        }
        """,
    ])


def _decl(text: str, name: str) -> str:
    """The right-hand side of a top-level `var NAME = ...;` in the template.

    Anchored on the declaration and it raises rather than defaulting, for the reason `_function`
    above gives: a harness that silently found nothing is the thing these guards exist to stop.
    """
    found = re.search(r"^var %s\s*=\s*(.*?);\s*$" % re.escape(name), text, re.M | re.S)
    assert found, "the template has no top-level `var %s =` to read" % name
    return found.group(1).strip()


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


def _hires_as_it_goes(said: dict) -> bool:
    """Whether a turn hires a building inside itself, said here and not by the page.

    A SECOND SPELLING ON PURPOSE. The page drops these turns where it reads its offers, and the
    guard below holds what it kept against this -- so a door that let one through, or shut on a
    turn that only USES a building in hand, is a disagreement between two readings of one sheet.
    """
    freed = said.get("wagon_yard") or []
    return said.get("hire") is not None or bool(said.get("payment")) or bool(freed and freed[0])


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

    # AND ONLY THE TURNS A BOARD LOADS. A hire is a committed step, paid when it is pressed --
    # ruled 28 December 2026 -- so a turn that hires as it goes is not one the board offers and
    # no press is owed towards it. The page's own door does the dropping; what it kept is held
    # against this file's reading of the same sheet.
    answers = {one["id"]: one["answers"] for one in offers
               if not _hires_as_it_goes(one["answers"])}
    if not answers:
        pytest.skip("%s offers no turn that hires nothing" % path)
    prelude = "\n".join([
        _prelude(TMPL.read_text(encoding="utf-8")),
        "LIVE_TURN = %s.filter(function(t){ return !hiresAsItGoes(t.answers); });" % json.dumps(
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

    assert set(kept) == set(answers), (
        "the board's door and this file disagree about which turns hire as they go: %s"
        % sorted(set(kept) ^ set(answers))[:3])
    for one, survivors in kept.items():
        # AND A TURN THAT MIXES ORDINATION KINDS IS NOW AMONG THEM, which it was not. This loop
        # used to EXEMPT those turns and assert the filter dropped them: a box named one kind and
        # the whole ordination had to be that kind, so "some of each" was a turn no sequence of
        # presses could reach -- one of the three classes finding 4 counts. Step 7a made the two
        # boxes STEPS of one action, a press adds one, and the answer is the list; so a mixed
        # ordination is reached by pressing one of each and there is nothing left to exempt.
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
    the sheet has never heard of is a control narrowing on nothing.

    AND A QUESTION WITH NO ROW IS ONE THE DOOR ANSWERS, which is the other half and is driven
    here: a turn that says anything to one of the three is refused by the page's own
    `hiresAsItGoes`, each on its own, and a turn that says nothing to all three is let in. A
    question that had neither a row nor the door would be an answer nothing on the board reads.

    Falsify: drop a clause from the door; give a fourth question no row.
    """
    tmpl = TMPL.read_text(encoding="utf-8")
    rows = _ask(
        "\n".join([
            "var WALK = {at: null, leaf: null}, S = {steps: []}, SOW = {nodes: {}}, IDS_UNDER = {};",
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
    # AND THE ONES WITHOUT A ROW ARE EXACTLY THE THREE THE DOOR ANSWERS.
    assert sorted(set(QUESTIONS) - set(rows)) == sorted(ANSWERED_AT_THE_DOOR), (
        sorted(set(QUESTIONS) - set(rows)))
    # ---- EACH OF THEM SHUTS THE DOOR ON ITS OWN, said in the engine's own values. One offer
    # that speaks to each is found in the corpus, and what it says is put alone onto a turn that
    # is otherwise silent -- so a clause that leaned on another to do its work is seen.
    silent, spoken = None, {}
    for path in CORPORA:
        scenario = load_scenario(path)
        for one in capture_answers(scenario.state, scenario.config)["offers"]:
            said = one["answers"]
            if not _hires_as_it_goes(said):
                silent = silent or said
            for q in ANSWERED_AT_THE_DOOR:
                if q not in spoken and _hires_as_it_goes({q: said[q]}):
                    spoken[q] = said[q]
        if silent and len(spoken) == len(ANSWERED_AT_THE_DOOR):
            break
    assert silent and sorted(spoken) == sorted(ANSWERED_AT_THE_DOOR), (
        "the corpus holds no turn that speaks to %s"
        % sorted(set(ANSWERED_AT_THE_DOOR) - set(spoken)))
    door = _ask(
        "\n".join([_function(tmpl, "firstOf"), _function(tmpl, "hiresAsItGoes")]),
        "(function(){ var silent = %s, spoken = %s, out = {silent: hiresAsItGoes(silent)}, q, one;"
        " for (q in spoken){ one = JSON.parse(JSON.stringify(silent)); one[q] = spoken[q];"
        "   out[q] = hiresAsItGoes(one); }"
        " return out; })()"
        % (json.dumps(silent, default=list), json.dumps(spoken, default=list)),
    )
    assert door["silent"] is False, "the door shut on a turn that hires nothing: %s" % silent
    for q in ANSWERED_AT_THE_DOOR:
        assert door[q] is True, (
            "a turn whose `%s` says %s came through the door, and no row asks it"
            % (q, spoken[q]))


@pytest.mark.corpus_pin
def test_the_turns_no_press_can_reach_are_the_two_classes_a_box_would_answer() -> None:
    """Falsified by a third class of turn the board cannot ask for, arriving unnoticed.

    ONE WAY A TURN CAN BE UNREACHABLE NOW, AND IT IS A MISSING BOX. `build_roads_deferred` is
    declared unbuilt in duty_text.json and `construct_building_and_road_deferred` is named by
    nothing at all, so no press can say either. Both wait on the map.

    THE THIRD CLASS IS GONE AND THAT IS STEP 7a. An ordination mixing kinds used to answer to no
    single press, because a box named one kind and the whole turn had to be that kind; the two
    boxes are STEPS of one action now, so "some of each" is pressed by pressing one of each. 35
    turns in the corpora moved from this count to the filter's survivors, and the guard above
    stopped exempting them.

    COUNTED FROM THE SHEET AND THE PAGE'S OWN TABLE OF BOXES, not from a list typed here: which
    resolutions have a box is duty_text.json's to say, and a box added next week moves these
    numbers rather than going unnoticed.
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
            if answers["resolution"] not in boxes and answers["resolution"] != "tithe":
                counted[answers["resolution"]] += 1
            # AND A MIXED ORDINATION IS COUNTED SEPARATELY SO THE ZERO IS WITNESSED. A guard that
            # simply stopped counting them would pass on a board that had gone back to refusing
            # them; this asserts they are still there to be reached.
            if len(set(answers["ordination"])) > 1:
                counted["ordinations that mix kinds, now reachable"] += 1

    # 255 to 258 and 7054 to 7109 when the Wagon Yard's free hire became any live building: the
    # Kogge is free-hireable now and the position written to witness that sows into a build_roads
    # tile. The mixed-kind ordinations are untouched, which is the point of counting them here.
    # 258 to 260 and 37 to 38 and 7109 to 7162 when the seven duty-action hires joined the free
    # hire: the positions written for it sow into build_roads tiles, and one of them is an
    # Ordination whose second step the free Infirmary buys.
    # AND AGAIN WHEN A PAID BANK HIRE BECAME A COMMITTED STEP. An action used to hire a Bank and
    # spend its substitution in one breath, so a turn and its silver-paid twin both stood at the
    # root; the hire is one press earlier now and the twin is behind it. A few came back with
    # the Bank's end-of-turn window, which lets a seat hire one after its duty action to pay a
    # fee that is still owed there. Three of the mixed-kind Ordinations were
    # that twin, which is why the witnessed count falls with the offers and the two road figures
    # do not move at all.
    assert dict(counted) == {
        "build_roads_deferred": 261,
        "construct_building_and_road_deferred": 68,
        # 37 to 43 with the three Ordination scenarios written for the Bank-before-Mill
        # order: a seat that can show no grain now buys its moves in silver, and six of
        # those turns mix kinds.
        "ordinations that mix kinds, now reachable": 43,
    }, dict(counted)
    # 7182 to 7186 with the two Confession Box scenarios that pin the round end taking the
    # Merchant's named resource and nothing else: four turns of their own, no change in kind.
    # 7186 to 7201 with the same three scenarios, which bring fifteen turns of their own.
    # 7201 to 7221 with the three row-four scenarios, which bring twenty.
    # AND 7221 TO 7217, AND EACH READING BELOW BY FOUR, WHEN THE SCRIPTORIUM AND THE CUSTOMS
    # HOUSE BECAME PASSIVE. Four duplicate turns left the corpus and they were the declines:
    # the same turn as the offer beside it, one effective acolyte or one Taxation majority
    # short. They were an ambiguous group under every reading that did not already ask about
    # the building, which is why the figures move together, exactly as the Guild's three did.
    #
    # AND 7217 TO 7211 WHEN THE CUSTOMS HOUSE FINISHED BECOMING PASSIVE. The swap above only
    # removed a twin it could find by equality, and the Taxation majority makes the duty value
    # two, which gives the turn a second step -- so the carried turn was a different object and
    # the three weaker turns in each of the two Customs House positions stayed on offer beside
    # it. Six, measured one position at a time: both now read nine carried and none plain.
    # Reported from the board, where choosing Taxation on a tile the building covers did
    # nothing at all.
    #
    # AND 7211 TO 7208 WHEN THE TURNS WERE ENUMERATED ONCE. The Scriptorium had the Customs House's
    # leak and nobody had seen it: `scriptorium_taxation_majority_other_tiles_001` offered its
    # three Taxation turns without the extra acolyte beside the nine with it. A passive building
    # is counted before the turns are made now, so the weaker turn is never made.
    assert offers == 7208, offers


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
                 named: null, named_roads: 0, used: {}, bankSilver: 0,
                 alloc: null, allocNet: {}, alms: {silver: 0, wheat: 0},
                 steps: a.ordination.slice()};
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


@pytest.mark.corpus_pin
def test_the_hire_and_its_payment_are_what_settle_the_last_ambiguity() -> None:
    """Falsified by either answer quietly ceasing to separate the turns it was carried for.

    THE LADDER, AND THE RUNG THAT GOES DOWN BEFORE IT GOES UP. Carrying the pressed hire makes the
    board WORSE -- 405 sets of offers no answer can tell apart become 409 -- because each turn
    that declines a hire now differs from its hired twin in the hire and in nothing else, and a
    twin pair is still a pair. What pays for the hire is what repays it, at 119. That is why 6a
    and 6b are one pull request and not two.

    AND THE KEY IS THE ANSWER THE BOARD CARRIES, which is not the one the plan's own table used.
    That table keyed on the buildings a turn PAYS FOR and reported 410; `hired_building_id` is
    what the sheet publishes as the hire, and under it the rung is 409. The payment settles both
    to the same 119.
    """
    counts = []
    for extra in (
        lambda one: (),
        lambda one: (json.dumps(one["answers"]["hire"]),),
        lambda one: (json.dumps(one["answers"]["hire"]), json.dumps(one["answers"]["payment"])),
    ):
        ambiguous = 0
        for path in sorted(glob.glob("scenarios/*.json")):
            scenario = load_scenario(path)
            held: dict = {}
            for one in capture_answers(scenario.state, scenario.config)["offers"]:
                a = one["answers"]
                rest = (
                    a["tile"], a["resolution"],
                    a["ordination"][0] if a["ordination"] and len(set(a["ordination"])) == 1
                    else ("mixed" if a["ordination"] else None),
                    a["tithe"], a["tax_i"], json.dumps(sorted(a["tax_ii"])),
                    json.dumps(a["allocation"]), json.dumps(a["alms"]),
                ) + extra(one)
                # ONE GROUP PER WALK AND NOT ONE PER OFFER. The board stands on a single node of
                # the wheel, so the turns it is choosing between are the turns reachable by THAT
                # walk; an offer reachable by several is a candidate under each of them.
                for path in a["walk"]["paths"]:
                    key = (json.dumps([path, a["walk"]["given_up"]]),) + rest
                    held.setdefault(key, set()).add(one["id"])
            ambiguous += sum(1 for ids in held.values() if len(ids) > 1)
        counts.append(ambiguous)
    # AND THE FIGURE MOVED WHEN THE WAGON YARD'S FREE HIRE BECAME ANY LIVE BUILDING: [407, 411,
    # 121] to [413, 417, 118]. The first two rose because a Wagon Yard owner is offered more turns
    # -- the free hire now stands beside the paid hires instead of replacing them. The third FELL
    # by three, which is the better half of the same change: the Guild's free hire used to be
    # written onto the turn as well as onto the step that hires it, and those duplicate turns were
    # three of the ambiguous groups this counted.
    # AND AGAIN WHEN A PAID BANK HIRE BECAME A COMMITTED STEP. An action used to hire a Bank and
    # spend its substitution in one breath, so a turn and its silver-paid twin both stood at the
    # root; the hire is one press earlier now and the twin is behind it. A few came back with
    # the Bank's end-of-turn window, which lets a seat hire one after its duty action to pay a
    # fee that is still owed there.
    # 414/416/81 to 420/422/87 with the three Ordination scenarios for the Bank-before-Mill
    # order: six more ordinations, each of which the hire and its payment still separate.
    # AND 7221 TO 7217, AND EACH READING BELOW BY FOUR, WHEN THE SCRIPTORIUM AND THE CUSTOMS
    # HOUSE BECAME PASSIVE. Four duplicate turns left the corpus and they were the declines:
    # the same turn as the offer beside it, one effective acolyte or one Taxation majority
    # short. They were an ambiguous group under every reading that did not already ask about
    # the building, which is why the figures move together, exactly as the Guild's three did.
    assert counts == [416, 418, 83], (
        "the ambiguity the two answers were carried for has moved: %s against [416, 418, 83]"
        % counts
    )


@pytest.mark.corpus_pin
def test_the_steps_of_an_ordination_separate_the_turns_the_kind_could_not() -> None:
    """Falsified by matching an ordination on the kind of its steps again.

    A BOX NAMED A KIND AND THE WHOLE TURN HAD TO BE THAT KIND, so two ordains and three ordains
    were one answer and "some of each" was no answer at all. The steps are a list now and the
    board presses them one at a time, so the count comes for free and the mixed turns come back.

    MEASURED BOTH WAYS OVER BOTH CORPORA: 119 sets of offers no answer separated becomes 105, and
    the playtest corpus 75 becomes 45 -- which is the half of step 7 the plan credits to the
    ordination count, here rather than in a key written on paper.
    """
    counts = []
    for pattern in ("scenarios/*.json", "scenarios/playtest/*.json"):
        for as_steps in (False, True):
            ambiguous = 0
            for path in sorted(glob.glob(pattern)):
                scenario = load_scenario(path)
                held: dict = {}
                for one in capture_answers(scenario.state, scenario.config)["offers"]:
                    a = one["answers"]
                    # THE TWO WAYS A BOARD CAN CARRY AN ORDINATION: the kind its box draws, which
                    # is what step 5b matched on, and the steps themselves as a multiset, which
                    # is what the row does now.
                    said = (json.dumps(sorted(a["ordination"])) if as_steps else
                            (a["ordination"][0]
                             if a["ordination"] and len(set(a["ordination"])) == 1
                             else ("mixed" if a["ordination"] else None)))
                    rest = (a["tile"], a["resolution"], said, a["tithe"], a["tax_i"],
                            json.dumps(sorted(a["tax_ii"])), json.dumps(a["allocation"]),
                            json.dumps(a["alms"]), json.dumps(a["hire"]),
                            json.dumps(sorted(map(tuple, a["payment"]))))
                    for walked in a["walk"]["paths"]:
                        key = (json.dumps(walked), a["walk"]["given_up"]) + rest
                        held.setdefault(key, set()).add(one["id"])
                ambiguous += sum(1 for ids in held.values() if len(ids) > 1)
            counts.append(ambiguous)
    # AND IT FELL BY THREE WHEN THE GUILD'S FREE HIRE STOPPED BEING WRITTEN TWICE: [121, 105, 75,
    # 45] to [118, 102, 75, 45]. Those three were a turn and its twin -- the same turn with the
    # Wagon Yard's free hire of the Guild stamped on it, which the committed step already carries.
    # AND AGAIN WHEN A PAID BANK HIRE BECAME A COMMITTED STEP. An action used to hire a Bank and
    # spend its substitution in one breath, so a turn and its silver-paid twin both stood at the
    # root; the hire is one press earlier now and the twin is behind it. A few came back with
    # the Bank's end-of-turn window, which lets a seat hire one after its duty action to pay a
    # fee that is still owed there.
    # 81 to 87 with the same three scenarios, and the other three figures do not move: what
    # the new turns add is ordinations, which is the first column alone.
    # AND 7221 TO 7217, AND EACH READING BELOW BY FOUR, WHEN THE SCRIPTORIUM AND THE CUSTOMS
    # HOUSE BECAME PASSIVE. Four duplicate turns left the corpus and they were the declines:
    # the same turn as the offer beside it, one effective acolyte or one Taxation majority
    # short. They were an ambiguous group under every reading that did not already ask about
    # the building, which is why the figures move together, exactly as the Guild's three did.
    assert counts == [83, 65, 75, 45], (
        "what the ordination's steps settle has moved: %s against [83, 65, 75, 45]" % counts
    )


def test_the_three_smaller_answers_settle_what_step_seven_said_they_would() -> None:
    """Falsified by any of the three quietly ceasing to separate the turns it was carried for.

    THE PLAN'S FIRST BULLET FOR STEP 7, measured one answer at a time rather than as a lump. Which
    building is given away is the heaviest in the top-level corpus and which is put up is the
    heaviest in the playtest one, because the two corpora hold different games; the roads are
    worth three sets and are carried because the count is a thing a player says, not because of
    what it settles.

    AND TOGETHER THEY REACH THE NUMBERS THE PLAN PREDICTED: 43 in the top-level corpus and none at
    all in the playtest one, which is where that bullet said it would land.
    """
    rows = []
    for pattern in ("scenarios/*.json", "scenarios/playtest/*.json"):
        for extra in ((), ("donated_building",), ("built",), ("roads",),
                      ("donated_building", "built", "roads")):
            ambiguous = 0
            for path in sorted(glob.glob(pattern)):
                scenario = load_scenario(path)
                held: dict = {}
                for one in capture_answers(scenario.state, scenario.config)["offers"]:
                    a = one["answers"]
                    key = [a["tile"], a["resolution"], json.dumps(sorted(a["ordination"])),
                           a["tithe"], a["tax_i"], json.dumps(sorted(a["tax_ii"])),
                           json.dumps(a["allocation"]), json.dumps(a["alms"]),
                           json.dumps(a["hire"]),
                           json.dumps(sorted(map(tuple, a["payment"])))]
                    key.extend(json.dumps(a[q]) for q in extra)
                    for walked in a["walk"]["paths"]:
                        held.setdefault(
                            (json.dumps(walked), a["walk"]["given_up"]) + tuple(key), set()
                        ).add(one["id"])
                ambiguous += sum(1 for ids in held.values() if len(ids) > 1)
            rows.append(ambiguous)
    # 105/64/92/102/43 to 102/61/89/99/40 when the Guild's free hire stopped being written onto
    # the turn as well as onto the step that hires it: three duplicate turns left the corpus, and
    # they were an ambiguous group under each of the first five readings.
    # AND AGAIN WHEN A PAID BANK HIRE BECAME A COMMITTED STEP. An action used to hire a Bank and
    # spend its substitution in one breath, so a turn and its silver-paid twin both stood at the
    # root; the hire is one press earlier now and the twin is behind it. A few came back with
    # the Bank's end-of-turn window, which lets a seat hire one after its duty action to pay a
    # fee that is still owed there.
    # AND 7221 TO 7217, AND EACH READING BELOW BY FOUR, WHEN THE SCRIPTORIUM AND THE CUSTOMS
    # HOUSE BECAME PASSIVE. Four duplicate turns left the corpus and they were the declines:
    # the same turn as the offer beside it, one effective acolyte or one Taxation majority
    # short. They were an ambiguous group under every reading that did not already ask about
    # the building, which is why the figures move together, exactly as the Guild's three did.
    assert rows == [65, 24, 53, 62, 4, 45, 40, 5, 45, 0], (
        "what the three smaller answers settle has moved: %s against "
        "[65, 24, 53, 62, 4, 45, 40, 5, 45, 0]" % rows
    )


def test_the_four_buildings_close_the_last_of_the_ambiguity() -> None:
    """Falsified by any of them ceasing to separate the turns it was carried for.

    THE LAST FOUR QUESTIONS, measured one at a time. The Bank carries 36 of the 43 sets left after
    step 7b; the Scriptorium carries 4 and the Wagon Yard 3.

    AND THE CUSTOMS HOUSE CARRIES NONE, which the plan did not say. It is live in two groups of
    offers and in both of them the turns are already told apart by what taxation's step II takes,
    so **three of the four reach zero and the fourth settles nothing at all**. It is carried
    anyway: the separation invariant is about every answer being askable, not about which ones
    happen to be the last difference in this corpus, and a board that left one question unaskable
    would be one engine change away from a dark confirm with no name for it.

    THE PLAYTEST CORPUS WAS ALREADY AT ZERO after 7b, so every number in it is a zero and the
    guard says so rather than leaving the corpus out.
    """
    rows = []
    for pattern in ("scenarios/*.json", "scenarios/playtest/*.json"):
        for extra in ((), ("bank",), ("scriptorium",), ("wagon_yard",), ("customs_house",),
                      ("bank", "scriptorium", "wagon_yard"),
                      ("bank", "scriptorium", "wagon_yard", "customs_house")):
            ambiguous = 0
            for path in sorted(glob.glob(pattern)):
                scenario = load_scenario(path)
                held: dict = {}
                for one in capture_answers(scenario.state, scenario.config)["offers"]:
                    a = one["answers"]
                    key = [a["tile"], a["resolution"], json.dumps(sorted(a["ordination"])),
                           a["tithe"], a["tax_i"], json.dumps(sorted(a["tax_ii"])),
                           json.dumps(a["allocation"]), json.dumps(a["alms"]),
                           json.dumps(a["hire"]), json.dumps(sorted(map(tuple, a["payment"]))),
                           json.dumps(a["donated_building"]), json.dumps(a["built"]),
                           json.dumps(a["roads"])]
                    key.extend(json.dumps(a[q]) for q in extra)
                    for walked in a["walk"]["paths"]:
                        held.setdefault(
                            (json.dumps(walked), a["walk"]["given_up"]) + tuple(key), set()
                        ).add(one["id"])
                ambiguous += sum(1 for ids in held.values() if len(ids) > 1)
            rows.append(ambiguous)
    # 43/7/39/40/43 to 40/4/36/40/40 when the Guild's free hire stopped being written onto the
    # turn as well as onto the step that hires it: the same three duplicate turns as above.
    # AND AGAIN WHEN A PAID BANK HIRE BECAME A COMMITTED STEP. An action used to hire a Bank and
    # spend its substitution in one breath, so a turn and its silver-paid twin both stood at the
    # root; the hire is one press earlier now and the twin is behind it. A few came back with
    # the Bank's end-of-turn window, which lets a seat hire one after its duty action to pay a
    # fee that is still owed there.
    # AND THE SCRIPTORIUM NOW SETTLES NOTHING, which is the passive change read from the other
    # end. The four sets it used to be the last difference in were its own declined twins, so
    # taking the twins away took the thing it separated: the base falls from eight to four and
    # the Bank closes the rest on its own. Both passive buildings are carried here for the same
    # reason the Customs House always was -- every answer must stay askable, whether or not this
    # corpus happens to need it.
    assert rows == [4, 0, 4, 4, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0], (
        "what the four buildings settle has moved: %s against "
        "[4, 0, 4, 4, 4, 0, 0] then seven zeroes" % rows
    )


def test_every_conversion_the_engine_offers_says_what_it_trades() -> None:
    """Falsified by a conversion the board is offered and cannot say on its line.

    THIS HELD THAT EVERY DIRECTION HAD A WORD, while the board said a conversion by its
    direction: `buy wheat`, on a button. The words went with the row of buttons. A trade is
    said now by what it hands over and what it brings in -- "1 wheat for 2 silver" -- and those
    are the engine's to say, a step at a time; see `conversion_step_trade`.

    SO WHAT IS HELD IS THAT IT CAN SAY THEM, for every conversion a played game offers: one
    stock handed over and one brought in. A conversion that moved two stocks, or none, is one
    the board would have no sentence for, and that is refused where the trade is read rather
    than drawn wrong.

    Falsify: add a conversion that takes two resources, which the line cannot say.
    """
    import random

    from pilgrim.io.board import capture_step_trades
    from pilgrim.io.transcript import Session

    seen: set = set()
    for seed in (1, 2, 3, 7, 11):
        session = Session.start(player_count=2, seed=seed, deterministic=True)
        rng = random.Random(seed)
        for _ in range(140):
            legal = session.legal()
            trades = capture_step_trades(session.state, session.config,
                                         session.offered_steps())
            for one in legal["turn_step"]:
                if "direction" not in one["fields"]:
                    assert one["decision_id"] not in trades, one["decision_id"]
                    continue
                trade = trades[one["decision_id"]]
                assert trade["gives"]["amount"] > 0 and trade["gets"]["amount"] > 0, trade
                seen.add((one["fields"]["direction"], trade["gives"]["resource"],
                          trade["gets"]["resource"]))
            choices = [("action", one["decision_id"]) for one in legal["action"]]
            choices += [("turn_step", one["decision_id"]) for one in legal["turn_step"]]
            if not choices:
                break
            kind, which = rng.choice(choices)
            session.decide(kind, which)

    assert seen, "no conversion was offered in five seeded games"
    assert {direction for direction, _gives, _gets in seen} == {
        direction for direction, _gives, _gets in seen
        if direction.split("_")[0] in ("buy", "sell")}, sorted(seen)
    for direction, gives, gets in sorted(seen):
        assert "silver" in (gives, gets), (
            "%s hands over %s for %s, and no trade on this board is made without silver"
            % (direction, gives, gets))


def test_a_building_a_turn_names_is_one_it_pays_for_or_one_that_was_freed() -> None:
    """Falsified by an offer that names a hired building and says it nowhere else.

    WHAT A TURN SAYS ABOUT A HIRE IT SAYS IN THREE PLACES, and the page's door reads all three.
    A route building is never named in `hire` -- the Kogge and the Cloisters carry the sow, and
    the turn says them in what it pays for or in the Wagon Yard's answer -- so the door could
    not have been `hire` alone. And a building that IS named is also paid for or freed, which is
    the engine's to keep and this lane's to watch.

    AND NO ROUTE BUILDING IS EVER NAMED, which is why a walk that hires one is known by its
    payment and by nothing else.
    """
    named = 0
    for path in CORPORA:
        scenario = load_scenario(path)
        for one in capture_answers(scenario.state, scenario.config)["offers"]:
            said = one["answers"]
            hired = said["hire"]
            if hired is None:
                continue
            named += 1
            assert hired not in ROUTE_BUILDING_IDS, (
                "%s names a route building as the action's hire: %s" % (path, one["id"]))
            paid = any(pay[0] == hired for pay in said["payment"])
            freed = bool(said["wagon_yard"] and said["wagon_yard"][0]
                         and said["wagon_yard"][1] == hired)
            assert paid or freed, (
                "%s hires %s and neither pays for it nor was given it free, so the board's "
                "hire mark would be grey over a turn that hires it: %s"
                % (path, hired, one["id"]))
    assert named, "no corpus offer names a hired building, so this measured nothing"


@pytest.mark.corpus_pin
def test_a_turn_the_board_holds_walks_only_with_a_building_the_seat_has_in_hand() -> None:
    """Falsified by a turn that comes through the door hiring what carries its sow.

    THE WALK ASKS NOTHING ABOUT WHAT CARRIES IT. Until 30 December 2026 the page refused a sow
    carried by a Kogge or a Cloisters the seat had not got, turn by turn and step by step -- a
    route building is hired on its card before the sow and never during one. That rule came out
    with the hire a turn carried, because the door had made it one that could not fail: a turn
    that hires as it walks pays for the building or is freed it, and either shuts the door.

    THIS IS WHAT THE REMOVAL RESTS ON, measured and not argued. Every turn the door lets in that
    walks a route building's way names the building as one in hand -- the seat's own, or hired
    by a step earlier this turn -- and every turn that would take one from the market or from
    another seat is on the other side.

    READ OFF THE TURN'S OWN NAME, which is the one place the engine says where a route building
    came from. Both counts are pinned so a name spelled another way next month is a failure here
    and not a guard that quietly stopped looking.

    Falsify: let a turn through the door on its payment alone; drop the Wagon Yard's clause.
    """
    import collections

    spelled = re.compile(r"(?:sow_route|secondary)_building:(\w+):(?:secondary_)?from:(\w+)")
    counted: collections.Counter = collections.Counter()
    for path in CORPORA:
        scenario = load_scenario(path)
        for one in capture_answers(scenario.state, scenario.config)["offers"]:
            held = not _hires_as_it_goes(one["answers"])
            sources = spelled.findall(one["id"])
            for building, source in sources:
                assert building in ROUTE_BUILDING_IDS, (
                    "%s walks with %s, which carries no sow" % (one["id"], building))
                if held:
                    assert source == "own_active", (
                        "%s: the board holds a turn that walks with a %s taken from %s as it "
                        "goes, and nothing on the page refuses it now: %s"
                        % (path, building, source, one["id"]))
                counted["held" if held else "refused", source == "own_active"] += 1
            if held and one["answers"]["walk"]["given_up"] is not None:
                assert any(building == "cloisters" for building, _ in sources), (
                    "%s: a turn the board holds leaves a tile out and names no Cloisters: %s"
                    % (path, one["id"]))
                counted["held and leaves a tile out"] += 1
    assert dict(counted) == {
        ("held", True): 3236,
        # AND THE ONES ON THE OTHER SIDE, so the door is seen to have something to refuse: a
        # route building taken from the market or another seat, and one already in hand walked
        # beside a second that is not.
        ("refused", False): 2191,
        ("refused", True): 455,
        "held and leaves a tile out": 2062,
    }, dict(counted)


@pytest.mark.corpus_pin
def test_the_cloisters_figure_given_back_is_a_plain_sow_said_twice() -> None:
    """Falsified by a Cloisters turn that skips nothing and has no plain turn beside it.

    THE CLOISTERS IS ONE RULE ON THE BOARD: the sow goes one tile further and one of the figures
    sown is picked up -- ruled 30 December 2026. An earlier figure skips its tile. The last one,
    the figure the Cloisters added, skips nothing, and the board sends the plain sow for it:
    the walk is put down where the plain sow ended.

    THE ENGINE SPELLS THAT PRESS AS A CLOISTERS TURN OF ITS OWN, and the board never sends one.
    That is only right while such a turn leaves nothing out -- while every turn that gives back
    the tile it just stepped onto has a plain turn beside it saying the same in every other
    answer. Pressed before this was built, it was a seat stood on Give Alms and refused the
    alms: the engine keeps the plain spelling alone for some actions.

    AND THE FIGURE CAN ALWAYS BE GIVEN BACK, which is the other half. The board lights the
    tiles the recorded tree lights, so "pick the last one up" is on offer only where the engine
    offers some turn that does. Wherever a Cloisters walk leaves the end of a plain sow, giving
    its extra tile back is among its turns.

    BOTH ARE THE ENGINE'S TO KEEP AND THIS LANE'S TO WATCH, over every turn the board holds.

    Falsify: count a turn that skips an earlier tile as one that gives the extra back; ask for a
    twin on the full route rather than the route without its last step.
    """
    import collections

    def rest(said):
        return json.dumps({q: said[q] for q in said if q != "walk"}, sort_keys=True, default=list)

    counted: collections.Counter = collections.Counter()
    for path in CORPORA:
        scenario = load_scenario(path)
        held = [one for one in capture_answers(scenario.state, scenario.config)["offers"]
                if not _hires_as_it_goes(one["answers"])]
        plain: dict = collections.defaultdict(set)
        given: dict = collections.defaultdict(set)
        for one in held:
            walk = one["answers"]["walk"]
            for route in walk["paths"]:
                if walk["given_up"] is None:
                    plain[tuple(route)].add(rest(one["answers"]))
                else:
                    given[tuple(route)].add(walk["given_up"])
        for one in held:
            walk = one["answers"]["walk"]
            if walk["given_up"] is None:
                continue
            back = [route for route in walk["paths"] if route[-1] == walk["given_up"]]
            if not back:
                counted["turns that skip an earlier tile"] += 1
                continue
            counted["turns that give the extra tile back"] += 1
            assert any(rest(one["answers"]) in plain.get(tuple(route[:-1]), ()) for route in back), (
                "%s: a Cloisters turn skips nothing and no plain turn says the same, so the "
                "board, sending the plain sow, would leave it out: %s" % (path, one["id"]))
        for route, tiles in given.items():
            if route[:-1] not in plain:
                counted["walks from a step no plain sow ends at"] += 1
                continue
            counted["walks from a plain sow's end"] += 1
            assert route[-1] in tiles, (
                "%s: the Cloisters walk %s leaves a plain sow's end and no turn gives its extra "
                "tile back, so the figure could not be picked up again" % (path, list(route)))
    assert dict(counted) == {
        "turns that skip an earlier tile": 1381,
        "turns that give the extra tile back": 681,
        "walks from a plain sow's end": 91,
        # AND FOUR WHERE THE EXTRA TILE IS THE ONLY WAY TO A TURN AT ALL: a sow whose own last
        # step is into the City, where no duty can be chosen. There is no plain sow to go back
        # to there, and the board follows the recorded step.
        "walks from a step no plain sow ends at": 4,
    }, dict(counted)
