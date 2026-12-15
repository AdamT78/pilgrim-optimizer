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
from pilgrim.model.enums import EventType, TurnPhase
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


def test_a_session_keeps_what_the_last_decision_did():
    """A position says where the game stands; only the transition says what moved.

    The board draws the neutral acolytes walking from tile to tile, and it must not work that
    out by comparing two positions -- that would be the board deciding something the engine
    already decided. The engine states every movement as an event, so the session keeps the
    last decision's events for whatever is drawing.

    AND ONLY THE LAST. This is a cache of a position, not of a game; the whole game's events
    belong to the transcript if anything ever wants them.

    Falsify: drop the events on the floor, as this did before; keep them from an older decision,
    which would have the board drawing a movement that has already been drawn.
    """
    session = Session.start(player_count=2, seed=1234)
    assert session.last_events() == (), "a game nobody has played yet has moved something"

    taken = 0
    for _ in range(12):
        legal = session.legal()
        pool = [(KIND_ACTION, o) for o in legal[KIND_ACTION]]
        if not pool:
            break
        decision_id = pool[0][1]["decision_id"]
        session.decide(KIND_ACTION, decision_id)
        events = session.last_events()
        assert events, "a decision that changed the position reported moving nothing"
        # EVERY EVENT NAMES THE DECISION IT CAME FROM, which is what tells this decision's
        # events from the one before it even when the two moved the same kinds of thing.
        assert {event.action_id for event in events} == {decision_id}, (
            "the session is holding another decision's events: %s against %r"
            % (sorted({event.action_id for event in events}), decision_id))
        taken += 1

    assert taken > 1, "the game did not get far enough to tell one decision from another"


# A THREE-PLAYER GAME WHOSE FIRST ROUND END STOPS AT A CONFESSION BOX, three times over, and
# reaches it in seventeen decisions. The rulebook's fixed timeline never deals a Box -- measured,
# 0 of 120 games -- so a sequence with more than one pause in it has to be played for.
SEED_THAT_REACHES_A_CONFESSION_BOX = 2


def _to_a_round_end(session: Session, limit: int = 3000) -> None:
    """Play on until the position stops inside a round end."""
    rng = random.Random(SEED_THAT_REACHES_A_CONFESSION_BOX * 13 + 1)
    for _ in range(limit):
        offers = session.legal()[KIND_ACTION]
        if not offers:
            return
        session.decide(KIND_ACTION, rng.choice(offers)["decision_id"])
        if session.state.phase is TurnPhase.START_PLAYER_CONFESSION:
            return


def test_a_session_keeps_what_the_whole_round_end_did():
    """A round end is several decisions and all of its work is in the first.

    THE ENGINE RESOLVES THE WHOLE SEQUENCE INSIDE THE ACTION THAT TRIGGERS IT and then stops to
    ask: the Confession Box of every seat that can reach one, in turn, and then who begins the
    next round. So every decision after the first carries only its own answer, and anything
    handed the LAST decision's events at the second pause is told that the cap did not speak, the
    Ship did not move and the Merchant stayed where he was. All of it happened. It shipped: the
    board's panel redrew at the second pause with four of its five steps silent.

    AND IT EMPTIES THE MOMENT THE POSITION LEAVES THE SEQUENCE, which is what keeps it from
    becoming a second transcript.

    Falsify: keep only the last decision's events; keep them after the sequence ends; accumulate
    through the turns as well, which would hand a round end the whole game.
    """
    session = Session.start(player_count=3, seed=SEED_THAT_REACHES_A_CONFESSION_BOX,
                            deterministic=False)
    assert session.round_end_events() == (), "a game nobody has played is inside a round end"

    _to_a_round_end(session)
    assert session.state.phase is TurnPhase.START_PLAYER_CONFESSION, (
        "the game did not reach a Confession Box, so this guard is measuring nothing")

    # ---- THE PRESS THAT RAN IT. Everything the round end did belongs to this one decision.
    ran = session.round_end_events()
    assert ran == session.last_events(), (
        "the first decision of a round end holds nothing but its own events")
    kinds = {event.event_type for event in ran}
    assert EventType.ROUND_ADVANCE in kinds, (
        "the decision that ran the round end did not advance the round: %s"
        % sorted(k.value for k in kinds))

    # ---- AND EVERY ANSWER AFTER IT KEEPS WHAT CAME BEFORE.
    pauses = 0
    while session.state.phase in (TurnPhase.START_PLAYER_CONFESSION,
                                  TurnPhase.START_PLAYER_SELECTION):
        offers = session.legal()[KIND_ACTION]
        if not offers:
            break
        before = session.round_end_events()
        session.decide(KIND_ACTION, offers[0]["decision_id"])
        pauses += 1
        if session.state.phase not in (TurnPhase.START_PLAYER_CONFESSION,
                                       TurnPhase.START_PLAYER_SELECTION):
            break
        assert session.round_end_events()[: len(before)] == before, (
            "an answer inside a round end threw away what the sequence had already done")
        assert len(session.round_end_events()) > len(before), (
            "an answer inside a round end added nothing, so nothing is being kept")
        assert EventType.ROUND_ADVANCE in {
            event.event_type for event in session.round_end_events()}, (
            "the Ship's own event has gone from a sequence that is still running")
    assert pauses >= 2, "only %d answer was taken inside the round end" % pauses

    # ---- AND IT EMPTIES ONCE THE GAME IS BACK IN A TURN.
    assert session.state.phase not in (TurnPhase.START_PLAYER_CONFESSION,
                                       TurnPhase.START_PLAYER_SELECTION)
    assert session.round_end_events() == (), (
        "the round end is over and the session still holds %d of its events"
        % len(session.round_end_events()))

    # ---- AND A TURN TAKEN AFTERWARDS DOES NOT START FILLING IT AGAIN.
    offers = session.legal()[KIND_ACTION]
    if offers:
        session.decide(KIND_ACTION, offers[0]["decision_id"])
        if session.state.phase not in (TurnPhase.START_PLAYER_CONFESSION,
                                       TurnPhase.START_PLAYER_SELECTION):
            assert session.round_end_events() == (), (
                "an ordinary turn is being collected as part of a round end")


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


def test_the_turn_in_progress_is_the_one_a_restart_takes_back():
    """Falsified by reading the shape of a turn off the ids, and by walking past its top.

    THE BOARD'S RESTART MARK MEANS "PUT THIS TURN BACK WHERE IT STARTED". Over a recording the
    page can answer that from a snapshot of itself; over a game it cannot, because a whole turn is
    a decision that has been SENT -- and between the two decisions a turn is made of, the board
    sits at the end of its turn with that action already in the list. Re-reading the position
    there lands on the position the board is already drawing, which is a mark that can be pressed
    and does nothing. `turn_began_at` is the count that answers it and `truncated_to` is the rest.

    READ OFF `turn_progress` AND NOT OFF THE IDS. A turn is a committed building step or two, then
    the whole-turn action, then the end of it; spelling that out as a walk back over the ids that
    look like a turn's would put the shape of a turn in a second place, to go stale the first time
    a turn grows another kind of decision.

    AND IT IS THE LENGTH OF THE LIST WHENEVER NOTHING OF THE TURN HAS BEEN SENT -- the whole of
    the setup included, where there is no turn at all and the seats that have already sown must
    not be reached into.
    """
    session = Session.start(player_count=2, seed=SEED_THAT_REACHES_A_TURN_STEP)
    assert session.turn_began_at == 0, "a game nobody has played has a turn behind it"

    seen_untouched = seen_touched = 0
    # AND THE TWO WAYS A TURN GETS TOUCHED ARE COUNTED SEPARATELY, because they are two fields of
    # the progress and a predicate reading only one of them would pass everything below. A
    # committed building step fills `used_buildings`; the whole-turn action sets
    # `resolution_committed`. See SEED_THAT_REACHES_A_TURN_STEP.
    by_step = by_resolution = 0
    for _ in range(16):
        legal = session.legal()
        pool = [(KIND_TURN_STEP, o) for o in legal[KIND_TURN_STEP]]
        pool += [(KIND_ACTION, o) for o in legal[KIND_ACTION]]
        if not pool:
            break
        steps = [one for one in pool if one[0] == KIND_TURN_STEP]
        kind, option = steps[0] if steps else pool[0]
        session.decide(kind, option["decision_id"])

        taken = len(session.transcript.decisions)
        began = session.turn_began_at
        assert 0 <= began <= taken, (
            "%d decisions stand before a turn in a game of %d" % (began, taken))
        progress = session.state.turn_progress
        untouched = not (progress.resolution_committed or progress.used_buildings
                         or progress.events)
        # THE COUNT AND THE ENGINE'S OWN PROGRESS ARE ONE FACT. Nothing to take back is exactly
        # a turn nothing has been taken in, and the two drifting apart is the whole failure.
        assert (began == taken) is untouched, (
            "after %d decisions the count says %s and the turn progress says %s"
            % (taken, "nothing to take back" if began == taken else "a turn to take back",
               "untouched" if untouched else "touched"))
        # AND EVERYTHING IT WOULD DROP IS THE ACTING SEAT'S OWN, which is the one thing a restart
        # must not be able to get wrong: a turn belongs to one player, so taking it back cannot
        # undo anybody else's decision.
        asked = session.state.active_player.name.lower()
        for dropped in session.transcript.decisions[began:]:
            assert dropped.seat == asked, (
                "taking back the turn in progress would drop %s's %s while %s is being asked"
                % (dropped.seat, dropped.decision_id, asked))
        # AND A SESSION THAT REPLAYED THE LIST COUNTS THE SAME, which is not free: the count is
        # kept as decisions are applied, and the replay in __init__ and the one decision decide()
        # takes are two paths to that.
        assert Session(session.transcript).turn_began_at == began, (
            "a resumed game disagrees about where its turn began, after %d decisions" % taken)

        if untouched:
            seen_untouched += 1
        else:
            seen_touched += 1
            by_step += bool(progress.used_buildings)
            by_resolution += bool(progress.resolution_committed)
            # ---- AND THE TURN PUT BACK IS A TURN NOTHING HAS BEEN TAKEN IN.
            shorter = session.transcript.truncated_to(began)
            assert len(shorter.decisions) < taken, "the truncation kept the whole turn"
            back = position_at(shorter)
            assert not (back.turn_progress.resolution_committed
                        or back.turn_progress.used_buildings
                        or back.turn_progress.events), (
                "the turn was put back to a position with part of a turn already in it")
            assert back.active_player.name.lower() == asked, (
                "the turn was put back into somebody else's turn")

    assert seen_untouched and seen_touched, (
        "the walk only ever saw %d untouched and %d touched positions, so the two halves of this "
        "were not both reached" % (seen_untouched, seen_touched))
    assert by_step and by_resolution, (
        "a turn was seen touched by a committed step %d times and by a whole turn's resolution %d "
        "times, so one of the two fields that make a turn touched was never exercised"
        % (by_step, by_resolution))


def test_nothing_of_the_setup_is_taken_back_by_a_restart():
    """Falsified by a count that treats a finished setup sow as part of a turn.

    THIS IS THE CASE THAT WOULD REACH ANOTHER SEAT. During the opening every seat sows in turn and
    each sow is SENT, so a count walking back over "the decisions since the last end of turn"
    would, pressed by the second seat, take back the first seat's completed sow -- which no
    restart may do and which no phase test in the board would have caught.
    """
    session = Session.start(player_count=2, seed=1234)
    for _ in range(3):
        legal = session.legal()[KIND_ACTION]
        assert legal, "the opening ran out of actions"
        session.decide(KIND_ACTION, legal[0]["decision_id"])
        assert session.turn_began_at == len(session.transcript.decisions), (
            "a restart during the opening would take back %r"
            % [d.decision_id for d in
               session.transcript.decisions[session.turn_began_at:]])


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
