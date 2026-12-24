"""One enumeration per position, counted.

A POSITION'S LEGAL LIST WAS ASKED FOR FOUR TIMES TO MAKE ONE MOVE. The page reads /actions.json,
then /sow.json to draw the wheel, then posts /decide -- and the decision matched the id against a
fresh enumeration and then looked the fields up against another one. Four lists, all of one
position, which cannot have moved between them because the token says so and the server refuses
the press if it has.

IT IS NOT A CACHE OF THE GAME BUT OF ONE POSITION. That distinction is the whole risk here: a
list kept one decision too long is the server answering for a board that has gone, and it would
show up as a press being refused as illegal, or worse, accepted as something else. So the count
is pinned below AND the dropping is guarded, in both directions.

ONE ENUMERATION IS THIRTEEN MILLISECONDS at 694 offers and gets worse: the heaviest position in
the corpus offers 108,626 turns. Three of the four were thrown away.
"""

from __future__ import annotations

import collections
import random

import pytest

import pilgrim.io.board.sow as sow_module
import pilgrim.io.transcript as transcript_module
from pilgrim.io.board import capture_sow
from pilgrim.io.board.refusal import CannotProject
from pilgrim.io.scenarios import load_scenario
from pilgrim.io.transcript import KIND_ACTION, KIND_TURN_STEP, Session
from pilgrim.rules.transition import BuildingRelocationStep, legal_actions, turn_steps
from tools.board_server.server import BoardServer

# A SEED THAT REACHES A SOW WITH A TREE, so the three calls a press makes are all exercised. The
# opening position of most games refuses /sow.json outright: every turn it offers buys a building
# first, which the board asks with the hire press and not on the wheel.
SEED_THAT_REACHES_A_SOW = 1234

# AND THE ONE THAT REACHES A COMMITTED STEP, which is the same seed `tests/test_transcript.py`
# uses and for the same reason: a step needs a building owned and usable, and taking the first
# option on every list does not get there.
SEED_THAT_REACHES_A_TURN_STEP = 404

# AND THE FOUR POSITIONS THAT OFFER AN UNPAID RELOCATION. The tree projects a state of its own
# for those -- the acolyte comes home first -- and that state is one the caller has never seen.
# These four are every such position in either corpus, so they are not a sample.
RELOCATIONS = (
    "scenarios/dormitory_active_return_duty_to_city_001.json",
    "scenarios/inquisition_active_city_to_duty_001.json",
    "scenarios/playtest/dormitory_2p.json",
    "scenarios/playtest/movement_2p.json",
)


class Counted:
    """Every enumeration the engine is asked for, by caller and by whose position it was."""

    def __init__(self, monkeypatch) -> None:
        self.calls: collections.Counter = collections.Counter()
        self.position = None
        for name in ("legal_actions", "turn_steps"):
            self._count(monkeypatch, transcript_module, name, "session", setattr_on=None)
            self._count(monkeypatch, sow_module._ENGINE, name, "sow", setattr_on=True)

    def _count(self, monkeypatch, holder, name, label, setattr_on) -> None:
        original = getattr(holder, name)

        def counted(state, config, *rest, **named):
            self.calls[(label, name, "here" if state is self.position else "projected")] += 1
            return original(state, config, *rest, **named)

        monkeypatch.setattr(holder, name, counted)

    def here(self, name: str) -> int:
        return sum(
            count for (_label, which, whose), count in self.calls.items()
            if which == name and whose == "here"
        )

    def projected(self, name: str) -> int:
        return sum(
            count for (_label, which, whose), count in self.calls.items()
            if which == name and whose == "projected"
        )


def _a_position_with_a_tree():
    """A game played until /sow.json has something to draw, returned as its transcript.

    THE TRANSCRIPT AND NOT THE SESSION, because the counting has to start cold: a session that
    walked here has already enumerated this position, and the point is to count the enumerations
    one press makes from nothing.
    """
    session = Session.start(player_count=2, seed=SEED_THAT_REACHES_A_SOW)
    for _ in range(60):
        legal = session.legal()
        try:
            capture_sow(session.state, session.config)
        except CannotProject:
            pass
        else:
            return session.transcript
        pool = legal[KIND_TURN_STEP] or legal[KIND_ACTION]
        if not pool:
            break
        session.decide(
            KIND_TURN_STEP if legal[KIND_TURN_STEP] else KIND_ACTION, pool[0]["decision_id"]
        )
    raise AssertionError("no position in this game offered a sow tree, so nothing was counted")


def _a_transcript_with_both_kinds(limit: int = 60, policy: int = 3):
    """A game played far enough to contain both an action and a committed step.

    A COMMITTED STEP IS TAKEN WHENEVER ONE IS OFFERED, and otherwise the choice is seeded rather
    than the first on the list -- which is how `tests/test_transcript.py` reaches one, and taking
    the first option on every list never does.
    """
    rng = random.Random(policy)
    session = Session.start(player_count=2, seed=SEED_THAT_REACHES_A_TURN_STEP)
    for _ in range(limit):
        legal = session.legal()
        steps = legal[KIND_TURN_STEP]
        pool = steps or legal[KIND_ACTION]
        if not pool:
            break
        chosen = pool[0] if steps else rng.choice(pool)
        session.decide(KIND_TURN_STEP if steps else KIND_ACTION, chosen["decision_id"])
    return session.transcript


class Standing:
    """The server's own three answers, without a socket.

    THE SERVER AND NOT A COPY OF IT. The point of the count is what the BOARD actually asks for,
    so `sow` below is `BoardServer.sow` itself, called on this stand-in: a counted press here
    goes through the server's own wiring rather than a second copy of it that could be right
    while the server is wrong.

    WHICH MEANS THIS HAS TO CARRY WHATEVER THAT METHOD READS. It used to read the game through
    `game()` and nothing else, and this said so; then `sow` learnt to refuse a game being
    watched and the stand-in had no `watching` to answer with, so two counts failed with an
    AttributeError on a change that had nothing to do with counting. Caught by CI, which runs
    the whole fast lane where the work had only run the files it thought were involved.

    A STAND-IN THAT IS NOT WATCHING ANYTHING, which is the case these guards are about: they
    count enumerations while a game is being PLAYED. If `sow` grows a third thing to read, this
    is where it goes -- and the failure will say so as plainly as this one did.

    WITHOUT BINDING A SOCKET, which is the only reason this is a stand-in and not a BoardServer:
    that class is an HTTP server and starting one to count a function call would make this test
    about the network. `tests/test_board_server.py` presses over HTTP and is where the routes
    themselves are held.
    """

    def __init__(self, transcript) -> None:
        self.session = Session(transcript)
        self.watching = None

    def actions(self) -> dict:
        return {"token": self.session.transcript.token(), **self.session.legal()}

    def sow(self, **chosen) -> dict:
        return BoardServer.sow(self, **chosen)

    def decide(self, kind: str, decision_id: str) -> None:
        self.session.decide(kind, decision_id)

    def game(self):
        return self.session


def _press(standing, counted):
    """The three calls the board makes to take one decision, in the order it makes them."""
    counted.position = standing.session.state
    actions = standing.actions()
    standing.sow()
    kind = KIND_ACTION if actions[KIND_ACTION] else KIND_TURN_STEP
    standing.decide(kind, actions[kind][0]["decision_id"])
    return actions


def test_one_press_enumerates_this_position_once(monkeypatch) -> None:
    """Falsified by any of the three calls asking the engine for a list it was handed.

    ONE, AND NOT ZERO. A test that only said "fewer than before" would pass on a session that
    never enumerated at all, which is a different bug with the same arithmetic.
    """
    transcript = _a_position_with_a_tree()
    counted = Counted(monkeypatch)
    _press(Standing(transcript), counted)

    assert counted.here("legal_actions") == 1, (
        "the actions of one position were enumerated %d times to make one press: %s"
        % (counted.here("legal_actions"), dict(counted.calls))
    )
    assert counted.here("turn_steps") == 1, (
        "the committed steps of one position were enumerated %d times to make one press: %s"
        % (counted.here("turn_steps"), dict(counted.calls))
    )


def test_the_offers_are_dropped_when_the_position_moves(monkeypatch) -> None:
    """Falsified by a session answering for the board it was on before the press.

    THIS IS THE RISK THE CACHE CARRIES and it is worth more than the saving. A list held one
    decision too long would have the server offer turns from a position the game has left --
    refused as illegal if the player is lucky, and taken as something else if not. So the second
    press is counted too, and what it is offered is held against the engine directly.
    """
    transcript = _a_position_with_a_tree()
    counted = Counted(monkeypatch)
    standing = Standing(transcript)
    session = standing.session

    # COUNTED FROM BEFORE THE FIRST READ, so the enumeration this press pays for is one of the
    # two below and not one the replay already made.
    counted.position = session.state
    before = session.offered_actions()
    _press(standing, counted)

    counted.position = session.state
    after = session.offered_actions()
    assert counted.here("legal_actions") == 2, (
        "the position moved and was not enumerated again: %s" % dict(counted.calls)
    )
    assert after == tuple(legal_actions(session.state, session.config)), (
        "what the session offers after the press is not what the engine offers there"
    )
    assert after != before, (
        "the same list is offered before and after a decision, so a stale one cannot be told "
        "apart from a fresh one here and this guard proves nothing"
    )
    assert session.offered_steps() == tuple(turn_steps(session.state, session.config))


def test_a_replay_enumerates_each_position_once_and_only_for_the_kind_it_needs(
    monkeypatch,
) -> None:
    """Falsified by a replay paying for both kinds at every decision.

    A REPLAY IS THE LONGEST THING THIS FILE DOES: resuming a game walks every decision, and
    restarting a turn walks it again. Each decision needs the list of ITS kind to match the id,
    and nothing else, so keeping the two apart is the difference between one enumeration per
    decision and two.
    """
    transcript = _a_transcript_with_both_kinds()
    kinds = collections.Counter(one.kind for one in transcript.decisions)
    assert kinds[KIND_ACTION] and kinds[KIND_TURN_STEP], (
        "this transcript has only one kind of decision in it, so the claim that each pays only "
        "for its own kind is not witnessed: %s" % dict(kinds)
    )

    counted = Counted(monkeypatch)
    Session(transcript)
    assert counted.here("legal_actions") + counted.projected("legal_actions") == kinds[
        KIND_ACTION
    ], ("a replay of %d actions enumerated the actions %d times"
        % (kinds[KIND_ACTION], counted.projected("legal_actions")))
    assert counted.here("turn_steps") + counted.projected("turn_steps") == kinds[
        KIND_TURN_STEP
    ], ("a replay of %d committed steps enumerated the steps %d times"
        % (kinds[KIND_TURN_STEP], counted.projected("turn_steps")))


def test_the_committed_steps_are_dropped_too_where_taking_one_changes_them(monkeypatch) -> None:
    """Falsified by a hire or a relocation offered on a board that has moved.

    THE STEPS ARE THE CHEAP LIST AND THE DANGEROUS ONE. A tenth of a millisecond to enumerate,
    so nothing is saved by holding them -- but a step held past its position is an offer to move
    an acolyte that has already moved. The sow position above cannot witness this, because it
    offers no steps at all before or after; this one offers one and then none.
    """
    transcript = _a_transcript_with_both_kinds(limit=13)
    session = Session(transcript)
    counted = Counted(monkeypatch)
    counted.position = session.state

    before = session.offered_steps()
    assert before, "this position offers no committed step, so nothing below is witnessed"
    legal = session.legal()
    session.decide(KIND_TURN_STEP, legal[KIND_TURN_STEP][0]["decision_id"])

    counted.position = session.state
    after = session.offered_steps()
    assert after == tuple(turn_steps(session.state, session.config)), (
        "what the session offers as steps after the press is not what the engine offers there"
    )
    assert after != before, (
        "the steps are the same before and after, so a stale list cannot be told apart here"
    )
    assert counted.here("turn_steps") == 2, (
        "the steps were not enumerated once on each side of the press: %s" % dict(counted.calls)
    )


@pytest.mark.parametrize("path", RELOCATIONS)
def test_the_tree_still_enumerates_the_states_it_projects(monkeypatch, path: str) -> None:
    """Falsified by the root's list being used for a state the root's list knows nothing about.

    THE LIST SHARED IS THE ROOT'S AND ONLY THE ROOT'S. Where an acolyte comes home before the
    sow, the tree applies that step and sows from the state after it -- a position the caller has
    never seen and cannot have enumerated. Handing it the root's turns would draw a wheel of
    turns that are not on offer there, which is the one way this change could lie.
    """
    scenario = load_scenario(path)
    offered = tuple(legal_actions(scenario.state, scenario.config))
    steps = tuple(turn_steps(scenario.state, scenario.config))
    mine = [
        one for one in steps
        if isinstance(one, BuildingRelocationStep) and one.hire_payment is None
    ]
    assert mine, "%s offers no unpaid relocation, so no state is projected here" % path

    counted = Counted(monkeypatch)
    counted.position = scenario.state
    capture_sow(
        scenario.state,
        scenario.config,
        start_turn_building=mine[0].building_id,
        offered_actions=offered,
        offered_steps=steps,
    )
    assert counted.projected("legal_actions") >= 1, (
        "the state the tree projected was never enumerated, so it was drawn from the root's "
        "turns: %s" % dict(counted.calls)
    )


@pytest.mark.parametrize("path", RELOCATIONS)
def test_the_tree_is_the_same_whether_or_not_the_caller_shares_its_list(path: str) -> None:
    """Falsified by sharing the list changing a single node of the wheel."""
    scenario = load_scenario(path)
    asked = tuple(legal_actions(scenario.state, scenario.config))
    steps = tuple(turn_steps(scenario.state, scenario.config))
    for chosen in ({}, {"start_turn_building": next(
        one.building_id for one in steps
        if isinstance(one, BuildingRelocationStep) and one.hire_payment is None
    )}):
        try:
            asked_for = capture_sow(scenario.state, scenario.config, **chosen)
        except CannotProject:
            continue
        shared = capture_sow(
            scenario.state, scenario.config,
            offered_actions=asked, offered_steps=steps, **chosen
        )
        assert shared == asked_for, (
            "the tree differs when the caller shares the position's own list: %s %s"
            % (path, chosen)
        )


@pytest.mark.slow
def test_the_tree_is_the_same_over_every_position_in_the_corpus(
    corpus_actions, playtest_actions
) -> None:
    """Falsified anywhere in the corpus by sharing the list changing the wheel.

    318 POSITIONS IN THE TWO CORPORA DRAW A WHEEL and the payload must be identical in all of
    them. It covers the root and only the root: asked without a relocation, the tree sows from
    the position itself and projects nothing, so this would pass even on a tree that handed the
    root's turns to a state below it. The four named positions above are where that is caught,
    and they are every position in either corpus that offers an unpaid relocation.
    """
    checked = 0
    for _path, scenario, actions in list(corpus_actions) + list(playtest_actions):
        try:
            asked_for = capture_sow(scenario.state, scenario.config)
        except CannotProject:
            continue
        shared = capture_sow(
            scenario.state,
            scenario.config,
            offered_actions=tuple(actions),
            offered_steps=tuple(turn_steps(scenario.state, scenario.config)),
        )
        assert shared == asked_for, "the tree differs at %s" % _path
        checked += 1
    # 335 to 337 with the two Confession Box scenarios for the round end's flat price.
    # 337 to 340 with the three Ordination scenarios for the Bank-before-Mill order.
    # 340 to 343 with the three row-four scenarios: a stocked Abbey, an empty one, and rows 4 and
    # 6 in one move.
    assert checked == 343, "the positions that project a tree are no longer 343: %d" % checked
