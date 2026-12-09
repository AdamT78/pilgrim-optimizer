"""The round end is a list of steps, and the list and the code that walks it agree.

WHY THERE IS A LIST AT ALL. The round end was seven numbered comments in one function and fifteen
ordered events in a document, and the steps the rules call for that nobody has built were in
neither -- except as two lines under a "Deferred" heading. A step that exists only in prose is a
step nothing can check, nothing can report, and nothing trips over when it is skipped.

WHAT THESE GUARD IS THE AGREEMENT. The sequence is data and the pipeline is code, and two
descriptions of one order are exactly the thing that drifts. So the pipeline names each step at
the line that does it, and these read both.
"""
from __future__ import annotations

import pathlib
import re

import pytest

from pilgrim.model.enums import RoundEndStep
from pilgrim.rules.round_end import (
    INERT,
    ROUND_END_SEQUENCE,
    RUNS,
    UNWIRED,
    round_end_step,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "pilgrim" / "rules" / "transition.py"
WALKER = "_resolve_round_end_phases"


def _walker() -> str:
    """The body of the function that walks the round end, by its braces -- or rather its dedent."""
    src = PIPELINE.read_text(encoding="utf-8")
    at = src.index("def %s(" % WALKER)
    rest = src[at:]
    end = rest.index("\ndef ", 1)
    return rest[:end]


def test_every_step_is_named_once_and_in_an_order():
    """Falsified by a member nobody sequenced, which is a step with no place in the round.

    A member of the enum that ROUND_END_SEQUENCE leaves out is a step that cannot be put before
    or after anything -- and "where in the round end does this happen" is the only question a
    list of steps exists to answer.
    """
    sequenced = [spec.step for spec in ROUND_END_SEQUENCE]
    assert len(sequenced) == len(set(sequenced)), (
        "a step is sequenced twice: %s" % [s.value for s in sequenced])
    assert set(sequenced) == set(RoundEndStep), (
        "the enum and the sequence name different steps: only in the enum %s, only in the "
        "sequence %s"
        % (sorted(s.value for s in set(RoundEndStep) - set(sequenced)),
           sorted(s.value for s in set(sequenced) - set(RoundEndStep))))
    for spec in ROUND_END_SEQUENCE:
        assert spec.says.strip() == spec.says and spec.says, (
            "%s says nothing about itself" % spec.step.value)
        assert round_end_step(spec.step) is spec


def test_the_steps_that_are_built_are_named_by_the_code_that_does_them():
    """Falsified by a step the sequence claims and the pipeline never mentions.

    THE LIST AND THE CODE ARE TWO DESCRIPTIONS OF ONE ORDER, which is the shape that drifts. The
    pipeline names each step at the line that does it, so a step added to the sequence and not to
    the code arrives here rather than in a reader's confusion a month later.

    A DEFERRED STEP IS NAMED TOO, but as the thing that is missing: the comment says where it
    belongs and that nothing does it. That is why `built` is read rather than assumed -- the two
    kinds of mention are different claims and are checked differently.
    """
    walked = _walker()
    for spec in ROUND_END_SEQUENCE:
        where = "RoundEndStep.%s" % spec.step.name
        assert where in walked, (
            "%s is in the sequence and %s never names it, so the list and the code have "
            "parted company" % (spec.step.value, WALKER))


def test_the_built_steps_are_named_in_the_order_they_are_sequenced():
    """Falsified by reordering the pipeline without reordering the list, or the other way about.

    ORDER IS THE WHOLE OF WHAT A ROUND END IS. Does the Merchant move before the income it pays?
    Does a season end score before the marker is awarded? A list that answers those differently
    from the code is worse than no list, because it will be believed.

    THE DEFERRED ONE IS LEFT OUT OF THIS COMPARISON and not out of the list. It is named in a
    comment attached to the block it belongs in, which fixes it in the order for a reader without
    there being a line of code at that point to measure.
    """
    walked = _walker()
    seen = [m for m in re.findall(r"RoundEndStep\.([A-Z_]+)", walked)]
    first_at = []
    for name in seen:
        if name not in first_at:
            first_at.append(name)
    want = [spec.step.name for spec in ROUND_END_SEQUENCE]
    want = [name for name in want if name in first_at]
    assert first_at == want, (
        "the pipeline names its steps in a different order from the sequence:\n  code %s\n  list "
        "%s" % (first_at, want))


def test_a_step_that_does_not_happen_says_which_kind_of_not_happening_it_is():
    """Falsified by calling two different pieces of work by one name.

    A BOOLEAN SAID THE SAME WORD TO TWO VERY DIFFERENT THINGS. The neutral groups' season move
    has a rule, written and tested, that nothing calls -- what is missing there is one line. The
    trade-route income runs every round and pays nobody, because a trade route is built on a map
    that does not exist -- what is missing there is a part of the game. Told apart, the first is
    an afternoon and the second is a milestone.

    AND EACH SAYS WHAT IT IS WAITING ON, which the spec refuses to be built without. A step that
    is not doing its job and does not say why is the shape of thing somebody deletes as dead
    code.
    """
    idle = [spec for spec in ROUND_END_SEQUENCE if spec.status != RUNS]
    assert idle, (
        "every round-end step is doing its job, which would be worth celebrating and is not "
        "what the engine says of itself -- check whether a step was dropped rather than finished")
    for spec in idle:
        assert spec.waiting_on, "%s does not say what it waits on" % spec.step.value
        assert not spec.pauses, (
            "%s does not happen and is marked as pausing, which is a promise about behaviour "
            "nothing makes good on" % spec.step.value)
    assert {spec.status for spec in idle} == {UNWIRED, INERT}, (
        "the two kinds of not-happening are no longer both represented: %s"
        % sorted({spec.status for spec in idle}))


def test_the_unwired_step_has_a_rule_and_no_caller():
    """Falsified in BOTH directions, which is the point of reading the tree rather than a flag.

    `unwired` is a claim about two files at once: the rule exists, and nothing in play calls it.
    If somebody writes the call, this fails and the status is wrong. If somebody deletes the rule
    as unused -- which is exactly what happens to a function whose only callers are its own tests
    -- this fails too, and the status is also wrong. Either way the table stops agreeing with the
    engine, which is the only thing it is for.
    """
    dummy = ROOT / "pilgrim" / "rules" / "dummy.py"
    pipeline = PIPELINE.read_text(encoding="utf-8")
    rule = "move_dummy_acolytes_end_of_season"
    assert "def %s(" % rule in dummy.read_text(encoding="utf-8"), (
        "the season move's rule is gone, so `unwired` is the wrong word for what is missing")
    assert rule not in pipeline, (
        "%s is called in the round end now, so the step is no longer unwired -- the neutral "
        "groups have started moving and the table still says they do not" % rule)


def test_the_inert_step_runs_and_the_engine_says_why_it_cannot_matter():
    """Falsified by a reason that lives only in this table.

    The trade-route income is not skipped and not stubbed: the pipeline calls it every round and
    it returns having paid nobody. What makes that correct rather than broken is a fact about the
    game -- no trade route can be built until the map lands -- and that fact is stated where the
    code is, not only here. Two statements of one reason is how one of them goes stale.
    """
    # THE TABLE IS CUT OUT BEFORE LOOKING, which a mutation is what taught. The first version
    # read the whole file, and ROUND_END_SEQUENCE quotes the engine's own sentence in its
    # `waiting_on` -- so rewriting the comment in the code left the guard green, satisfied by the
    # table it exists to check. A guard that can be answered by the thing under test is not one.
    said = (ROOT / "pilgrim" / "rules" / "round_end.py").read_text(encoding="utf-8")
    at = said.index("ROUND_END_SEQUENCE")
    to = said.index("def round_end_step(")
    outside = said[:at] + said[to:]
    assert "every trade_routes_count is 0 until map tile" in outside, (
        "the income's own code no longer says why it can pay nobody, so the only statement of "
        "it is the sequence table -- and a table is the first thing to go stale")
    assert "resolve_trade_route_income" in PIPELINE.read_text(encoding="utf-8"), (
        "the inert step is not called at all, which is `unwired` and not `inert`")


@pytest.mark.parametrize("step", [RoundEndStep.CONFESSION_BOXES,
                                  RoundEndStep.START_PLAYER_SELECTION])
def test_only_the_two_questions_stop_the_round_end(step):
    """Falsified by marking a step as pausing that runs straight through.

    Everything else in a round end happens inside the action that triggered it. These two hand
    the table back: the boxes ask each player who can reach one, and the selection asks whoever
    won the marker. Which they are is the fact the board needs to know what it may be waiting on.
    """
    assert round_end_step(step).pauses, "%s no longer stops and waits" % step.value
    others = [spec.step.value for spec in ROUND_END_SEQUENCE
              if spec.pauses and spec.step is not step]
    assert others == [other.value for other in (RoundEndStep.CONFESSION_BOXES,
                                                RoundEndStep.START_PLAYER_SELECTION)
                      if other is not step], (
        "something else in the round end claims to stop and wait: %s" % others)
