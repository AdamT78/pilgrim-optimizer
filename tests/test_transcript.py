"""A game is a setup and the decisions taken from it, and this is the guard on that sentence.

THE INVARIANT IS THE WHOLE FILE. `position_at(transcript)` must equal the position those decisions
were taken from -- after EVERY decision, not at the end of a game. Saving, playback, play over a
network and reading a search's line as a human all rest on it, so a single comparison at the end
would be the weakest possible check on the strongest possible claim.

AND IT IS CHECKED AGAINST A GAME, NOT A FIXTURE. The transcript is built by playing: ask the
session what is legal, pick one with a seeded policy, take it. That exercises the engine's own
ordering, both kinds of input and the phases a real game passes through, which a hand-written list
of decisions would quietly avoid.
"""

from __future__ import annotations

import json
import random

import pytest

from pilgrim.io.logs import state_to_record
from pilgrim.io.transcript import (
    KIND_ACTION,
    KIND_TURN_STEP,
    ROLE_BOT,
    Decision,
    Session,
    Setup,
    Transcript,
    position_at,
)

# A SEED THAT REACHES A COMMITTED BUILDING STEP EARLY. Measured rather than hoped: across the
# seeds tried, most games do not offer one until round 10 or later, because a step needs a
# building owned and usable. This one offers its first at decision 13, which keeps the guard on
# the second kind of input inside a test that finishes quickly.
SEED_THAT_REACHES_A_TURN_STEP = 404


def _play(session: Session, count: int, *, policy: int = 3) -> list[str]:
    """Take `count` decisions with a seeded policy, preferring steps so both kinds appear."""
    rng = random.Random(policy)
    taken = []
    for _ in range(count):
        legal = session.legal()
        pool = [(KIND_TURN_STEP, o) for o in legal[KIND_TURN_STEP]]
        pool += [(KIND_ACTION, o) for o in legal[KIND_ACTION]]
        if not pool:
            break
        # A COMMITTED STEP IS TAKEN WHEN ONE IS OFFERED, so the second kind of input is actually
        # reached. Left to chance it is not: a step needs a building owned and usable, and most
        # games do not offer one for ten rounds.
        steps = [p for p in pool if p[0] == KIND_TURN_STEP]
        kind, option = steps[0] if steps else rng.choice(pool)
        session.decide(kind, option["decision_id"])
        taken.append(kind)
    return taken


def test_a_transcript_replays_to_the_position_it_came_from(tmp_path):
    """Falsified by any hidden input the transcript does not record.

    THE CLAIM IS CHECKED AFTER EVERY DECISION and not once at the end. A game that diverges at
    decision four and converges again by decision forty would pass the weaker test, and the thing
    being guarded -- that the position is a function of the setup and the list -- would be false
    the whole way through.
    """
    session = Session.start(player_count=2, seed=SEED_THAT_REACHES_A_TURN_STEP)
    for number in range(1, 26):
        legal = session.legal()
        pool = [(KIND_TURN_STEP, o) for o in legal[KIND_TURN_STEP]]
        pool += [(KIND_ACTION, o) for o in legal[KIND_ACTION]]
        if not pool:
            break
        kind, option = pool[0]
        session.decide(kind, option["decision_id"])
        rebuilt = position_at(session.transcript)
        assert state_to_record(rebuilt) == state_to_record(session.state), (
            "the transcript stops describing the game at decision %d (%s %s)"
            % (number, kind, option["decision_id"]))


def test_both_kinds_of_input_reach_the_same_list_in_the_order_they_happened():
    """Falsified by keeping actions and committed steps in two lists.

    A turn can interleave them -- a hire or a relocation first, the action after -- and the order
    is the one thing that cannot be recovered afterwards. So the guard insists a real game
    produces both kinds here, because a list that has only ever held one kind has not been asked
    the question.
    """
    session = Session.start(player_count=2, seed=SEED_THAT_REACHES_A_TURN_STEP)
    taken = _play(session, 30)
    recorded = [d.kind for d in session.transcript.decisions]
    assert KIND_ACTION in recorded, "no action was ever taken"
    assert KIND_TURN_STEP in recorded, (
        "no committed building step was taken, so the second kind is untested here")
    # AND AGAINST AN INDEPENDENT RECORD OF WHAT WAS DONE, not against itself: `taken` is what the
    # policy chose, in order, built without looking at the transcript.
    assert recorded == taken, (
        "the list holds the kinds in a different order from the one they were decided in")


def test_an_id_that_is_not_legal_here_is_refused_by_name():
    """Falsified by trusting a quoted id, or by applying a serialized action unchecked.

    THE IDS ARE RE-DERIVED AND NEVER TRUSTED, which is what makes a transcript unable to describe
    a move the rules do not allow -- not when it was written and not years later. A rule that
    moved under an old transcript has to fail here, loudly, rather than produce a position nobody
    ever played.
    """
    session = Session.start(player_count=2, seed=1234)
    with pytest.raises(LookupError) as refused:
        session.decide(KIND_ACTION, "start_player_selection:nobody")
    assert "start_player_selection:nobody" in str(refused.value)


def test_a_decision_that_has_gone_stale_names_where_it_went_stale():
    """Falsified by raising the bare lookup error, which says nothing about which decision.

    A transcript that no longer replays is a bug report, and the useful half of it is WHICH
    decision stopped working and how far in. The bare message names an id; this one names the
    decision's number, its kind, and what the engine offers instead.
    """
    session = Session.start(player_count=2, seed=1234)
    _play(session, 3)
    broken = Transcript(
        setup=session.transcript.setup,
        decisions=session.transcript.decisions[:1]
        + (Decision(kind=KIND_ACTION, decision_id="not_a_real_action", seat="player_one"),),
    )
    with pytest.raises(LookupError) as refused:
        position_at(broken)
    said = str(refused.value)
    assert "decision 2 of 2" in said, said
    assert "not_a_real_action" in said, said


def test_the_seat_is_the_acting_player_and_not_an_argument():
    """Falsified by letting a caller name the seat.

    A transcript that records a chooser the position does not agree with is a transcript that
    cannot be checked -- and the engine already knows who is acting, which is the same reasoning
    StartPlayerSelectionAction gives for carrying no player of its own.
    """
    session = Session.start(player_count=2, seed=1234)
    _play(session, 12)
    # CHECKED AGAINST THE POSITION EACH DECISION WAS TAKEN FROM, rebuilt independently. Asserting
    # it once on the first decision proves nothing: a fresh game opens with player one acting, so
    # a seat hardcoded to player one would pass. Every decision, against the active player of the
    # position the ones before it produced.
    seats = []
    for index, decision in enumerate(session.transcript.decisions):
        acting = position_at(session.transcript, index).active_player.name.lower()
        assert decision.seat == acting, (
            "decision %d says seat %r and was taken from a position where %r was acting"
            % (index + 1, decision.seat, acting))
        seats.append(decision.seat)
    assert len(set(seats)) > 1, (
        "only %r ever acted, so a hardcoded seat would pass this" % seats[0])


def test_a_decision_says_who_held_the_seat():
    """Falsified by dropping the role, which costs nothing now and a migration later."""
    session = Session.start(player_count=2, seed=1234)
    legal = session.legal()[KIND_ACTION]
    decision = session.decide(KIND_ACTION, legal[0]["decision_id"], role=ROLE_BOT)
    assert decision.role == ROLE_BOT
    assert session.transcript.decisions[-1].role == ROLE_BOT


def test_a_kind_or_a_role_that_is_not_one_of_the_named_ones_is_refused():
    """Falsified by accepting any string, which is how a third kind arrives unannounced."""
    with pytest.raises(ValueError):
        Decision(kind="whatever", decision_id="x", seat="player_one")
    with pytest.raises(ValueError):
        Decision(kind=KIND_ACTION, decision_id="x", seat="player_one", role="wizard")


def test_the_setup_stores_the_seed_and_the_position_it_grew_into():
    """Falsified by storing only one of them.

    The seed alone breaks every old save the day the generator changes, quietly, by replaying into
    a different game. The position alone is durable and says nothing about where it came from.
    Both, and a guard that asks whether they still agree.
    """
    session = Session.start(player_count=3, seed=99)
    setup = session.transcript.setup
    assert setup.player_count == 3 and setup.seed == 99
    assert setup.scenario, "no generated position was kept"
    assert setup.regenerates(), "the seed does not reproduce the position stored beside it"


def test_generator_drift_is_a_loud_failure_and_not_a_quiet_one():
    """Falsified by dropping regenerates(), which is the only thing watching for drift.

    This is what the second copy buys. If the generator ever produces something else for a seed,
    replay still works -- it starts from the stored position -- and this says so out loud instead
    of leaving two games that disagree about what seed 99 means.
    """
    session = Session.start(player_count=2, seed=99)
    moved = Setup(
        player_count=2,
        seed=99,
        scenario=dict(session.transcript.setup.scenario) | {"scenario_id": "something else"},
    )
    assert not moved.regenerates()


def test_a_transcript_is_json_and_comes_back_the_same():
    """Falsified by anything in it that needs an encoder, which a save file cannot have."""
    session = Session.start(player_count=2, seed=1234)
    _play(session, 6)
    text = json.dumps(session.transcript.to_json())
    back = Transcript.from_json(json.loads(text))
    assert back == session.transcript
    assert state_to_record(position_at(back)) == state_to_record(session.state)


def test_an_index_gives_the_position_after_exactly_that_many_decisions():
    """Falsified by an off-by-one, which playback would show as a board one move ahead."""
    session = Session.start(player_count=2, seed=1234)
    seen = [state_to_record(position_at(session.transcript, 0))]
    for _ in range(5):
        legal = session.legal()[KIND_ACTION]
        session.decide(KIND_ACTION, legal[0]["decision_id"])
        seen.append(state_to_record(session.state))
    for index, record in enumerate(seen):
        assert state_to_record(position_at(session.transcript, index)) == record, (
            "position_at(%d) is not the position after %d decisions" % (index, index))


def test_undo_is_truncation_and_lands_on_the_position_that_was_there():
    """Falsified by treating the list as append-only, which leaves no way back.

    The old server's reset-turn is this with a count that walks back to the start of a turn. What
    playback cannot see is a move that was taken back, because it is not in the list -- which is a
    property worth stating rather than discovering.
    """
    session = Session.start(player_count=2, seed=1234)
    _play(session, 4)
    before = state_to_record(position_at(session.transcript, 2))
    shorter = session.transcript.truncated_to(2)
    assert len(shorter.decisions) == 2
    assert state_to_record(position_at(shorter)) == before
    with pytest.raises(ValueError):
        session.transcript.truncated_to(99)


def test_a_session_resumed_from_a_transcript_stands_where_it_left_off():
    """Falsified by a session that only works when it played the game itself.

    This is the shape a server needs: the position is a cache and the transcript is the truth, so
    a process that lost the cache rebuilds it and a process that lost the transcript has lost the
    game.
    """
    session = Session.start(player_count=2, seed=1234)
    _play(session, 7)
    resumed = Session(session.transcript)
    assert state_to_record(resumed.state) == state_to_record(session.state)
    assert resumed.legal() == session.legal()
