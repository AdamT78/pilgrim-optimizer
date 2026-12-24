"""Row 4 of the Alms table is the player's to decline, and it is asked before the Acolyte moves.

The rulebook's three threshold rewards are not forced. Two of them are always worth taking -- a
serf out of the Village costs nothing -- so only row 4, which takes an Acolyte out of the Abbey and
puts it in the City, is ever worth refusing, and only row 4 is put to the player.

Every claim here is measured from the engine rather than described.
"""

from __future__ import annotations

import pytest

from pilgrim.io.board import alms_rows_that_paid, oblate_in_progress  # noqa: F401  (import guard: board stays loadable)
from pilgrim.io.event_text import format_event_for_players
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import AlmsThresholdStep, EndTurnAction, FullTurnAction
from pilgrim.model.enums import EventType, TurnResolutionType
from pilgrim.rules.transition import (
    TransitionValidationError,
    apply_action,
    apply_turn_step,
    legal_actions,
    turn_steps,
    unanswered_alms_rows,
)

STOCKED = "scenarios/give_alms_row_four_abbey_stocked_001.json"
EMPTY_ABBEY = "scenarios/give_alms_row_four_abbey_empty_001.json"
FOUR_AND_SIX = "scenarios/give_alms_row_four_and_six_001.json"
TWO_AND_FOUR = "scenarios/give_alms_threshold_rewards_two_crossings_001.json"


def _biggest_alms_turn(path: str):
    """The paid Give Alms turn that moves the disc furthest, which is the one these pin."""
    scenario = load_scenario(path)
    alms = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    ]
    assert alms, "no paid Give Alms turn on offer in %s" % path
    action = max(alms, key=lambda a: a.alms_payment_silver + a.alms_payment_wheat)
    return scenario, apply_action(scenario.state, action, scenario.config)


def _rows(events, event_type: EventType) -> list[int]:
    return [
        int(dict(event.details)["threshold"])
        for event in events
        if event.event_type is event_type
    ]


def test_only_row_four_is_the_players_to_decline() -> None:
    """Which rows are optional is a config fact, so the engine never spells a 4."""
    config = load_scenario(STOCKED).config.alms
    assert config.optional_threshold_rows == (4,)
    assert config.row_is_the_players_to_decline(4) is True
    assert config.row_is_the_players_to_decline(2) is False
    assert config.row_is_the_players_to_decline(6) is False
    # AND EVERY OPTIONAL ROW IS ONE THE REWARD TABLE KNOWS, or the question would have no effect
    # to offer. Held by the config itself; asserted here so the table cannot drift silently.
    for row in config.optional_threshold_rows:
        assert config.threshold_reward_for_row(row) is not None


def test_the_disc_lands_on_row_four_and_the_acolyte_has_not_moved() -> None:
    scenario, result = _biggest_alms_turn(STOCKED)
    seat = scenario.state.active_player
    before = scenario.state.players[seat].workforce
    after = result.state.players[seat].workforce

    assert result.state.players[seat].alms_position == 4
    assert _rows(result.events, EventType.ALMS_THRESHOLD_PENDING) == [4]
    assert _rows(result.events, EventType.ALMS_THRESHOLD_REWARD) == []
    # The Acolyte is still in the Abbey. That is the whole of what "before it moves" means.
    assert after.abbey == before.abbey
    assert unanswered_alms_rows(result.state) == (4,)


def test_the_question_is_the_only_thing_offered_and_the_turn_cannot_be_ended() -> None:
    scenario, result = _biggest_alms_turn(STOCKED)
    offered = turn_steps(result.state, scenario.config)

    assert {(step.threshold, step.take) for step in offered} == {(4, True), (4, False)}
    assert all(isinstance(step, AlmsThresholdStep) for step in offered)
    # Nothing else: no conversion, no activation, no relocation.
    assert len(offered) == 2
    # And no way past it.
    assert legal_actions(result.state, scenario.config) == ()


def test_taking_it_moves_the_acolyte_and_declining_leaves_them() -> None:
    scenario, result = _biggest_alms_turn(STOCKED)
    seat = scenario.state.active_player
    before = result.state.players[seat].workforce

    taken = apply_turn_step(
        result.state, scenario.config, AlmsThresholdStep(threshold=4, take=True)
    )
    moved = taken.players[seat].workforce
    assert moved.abbey == before.abbey - 1
    assert moved.mancala[0] == before.mancala[0] + 1

    declined = apply_turn_step(
        result.state, scenario.config, AlmsThresholdStep(threshold=4, take=False)
    )
    stayed = declined.players[seat].workforce
    assert stayed.abbey == before.abbey
    assert stayed.mancala[0] == before.mancala[0]

    # EITHER ANSWER CLOSES THE QUESTION AND RELEASES THE TURN.
    for answered in (taken, declined):
        assert unanswered_alms_rows(answered) == ()
        assert legal_actions(answered, scenario.config) == (EndTurnAction(),)


def test_declining_is_a_press_and_not_a_silence() -> None:
    """Without an event of its own, a declined row would read as unanswered forever."""
    scenario, result = _biggest_alms_turn(STOCKED)
    declined = apply_turn_step(
        result.state, scenario.config, AlmsThresholdStep(threshold=4, take=False)
    )
    events = [
        event
        for event in declined.turn_progress.events
        if event.event_type is EventType.ALMS_THRESHOLD_DECLINED
    ]
    assert len(events) == 1
    details = dict(events[0].details)
    assert details["threshold"] == 4
    assert details["reward"] == "abbey_to_city"
    said = format_event_for_players(events[0], scenario.config)
    assert said is not None and "Abbey" in said


def test_a_row_with_nobody_to_move_is_not_a_question() -> None:
    """Twenty of the corpus's twenty-five row-four crossings are this: a row that did nothing."""
    scenario, result = _biggest_alms_turn(EMPTY_ABBEY)
    seat = scenario.state.active_player

    assert result.state.players[seat].alms_position == 4
    assert _rows(result.events, EventType.ALMS_THRESHOLD_PENDING) == []
    assert _rows(result.events, EventType.ALMS_THRESHOLD_REWARD) == [4]
    reward = next(
        event for event in result.events if event.event_type is EventType.ALMS_THRESHOLD_REWARD
    )
    assert dict(reward.details)["moved"] is False
    assert unanswered_alms_rows(result.state) == ()
    assert legal_actions(result.state, scenario.config) == (EndTurnAction(),)


def test_row_two_fills_the_abbey_that_row_four_would_empty() -> None:
    """The chain, and why availability is judged at the moment of asking.

    A move crossing rows 2 and 4 fires row 2 first, which lifts a serf into the Abbey -- and that
    serf is then exactly what row 4 would carry on to the City. Judged from the Abbey as the turn
    found it, this question would never be put.
    """
    scenario, result = _biggest_alms_turn(TWO_AND_FOUR)
    seat = scenario.state.active_player
    before = scenario.state.players[seat].workforce
    after = result.state.players[seat].workforce

    assert _rows(result.events, EventType.ALMS_THRESHOLD_REWARD) == [2]
    assert _rows(result.events, EventType.ALMS_THRESHOLD_PENDING) == [4]
    assert after.village == before.village - 1
    assert after.abbey == before.abbey + 1
    assert unanswered_alms_rows(result.state) == (4,)


def test_a_question_is_asked_before_a_later_row_pays_out() -> None:
    """Rows 4 and 6 in one move: the log says 4 was reached before 6 paid, because it was."""
    scenario, result = _biggest_alms_turn(FOUR_AND_SIX)
    alms_events = [
        event.event_type
        for event in result.events
        if event.event_type
        in (EventType.ALMS_THRESHOLD_PENDING, EventType.ALMS_THRESHOLD_REWARD)
    ]
    assert alms_events == [
        EventType.ALMS_THRESHOLD_PENDING,
        EventType.ALMS_THRESHOLD_REWARD,
    ]
    assert _rows(result.events, EventType.ALMS_THRESHOLD_PENDING) == [4]
    assert _rows(result.events, EventType.ALMS_THRESHOLD_REWARD) == [6]
    assert unanswered_alms_rows(result.state) == (4,)


def test_a_row_nobody_asked_about_cannot_be_answered() -> None:
    scenario, result = _biggest_alms_turn(STOCKED)
    with pytest.raises(TransitionValidationError, match="not waiting on an answer"):
        apply_turn_step(result.state, scenario.config, AlmsThresholdStep(threshold=2, take=True))

    answered = apply_turn_step(
        result.state, scenario.config, AlmsThresholdStep(threshold=4, take=True)
    )
    with pytest.raises(TransitionValidationError, match="not waiting on an answer"):
        apply_turn_step(answered, scenario.config, AlmsThresholdStep(threshold=4, take=False))


def test_a_turn_with_no_alms_row_asks_nothing() -> None:
    """The question must not appear on turns that never touched the table."""
    scenario = load_scenario(STOCKED)
    assert unanswered_alms_rows(scenario.state) == ()
    other = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is not TurnResolutionType.GIVE_ALMS_PAID
    )
    after = apply_action(scenario.state, other, scenario.config).state
    assert unanswered_alms_rows(after) == ()
    assert legal_actions(after, scenario.config) == (EndTurnAction(),)


def test_only_the_rows_nobody_was_asked_about_are_reported_as_paid() -> None:
    """What the board is told happened without a press, and what it is not told.

    A ROW THE PLAYER ANSWERS IS NOT NEWS -- they pressed it -- and a row that moved nobody is not
    news either, because nothing happened. Both are dropped here rather than on the page, so the
    board never has to decide what counts.

    Falsify: report a row that was asked about; report one that moved nobody.
    """
    # ---- ROWS 2 AND 4 TOGETHER: row 2 paid by itself, row 4 is waiting on the player.
    scenario, result = _biggest_alms_turn(TWO_AND_FOUR)
    assert alms_rows_that_paid(result.state) == ((2, "village_to_abbey"),)

    # AND IT STAYS THAT WAY ONCE ROW 4 IS ANSWERED. Taking it moves an Acolyte, and that is still
    # not news: the press was the telling.
    taken = apply_turn_step(
        result.state, scenario.config, AlmsThresholdStep(threshold=4, take=True)
    )
    assert alms_rows_that_paid(taken) == ((2, "village_to_abbey"),)

    # ---- ROWS 4 AND 6: row 6 paid, row 4 asked, so only row 6 is reported.
    _scenario, result = _biggest_alms_turn(FOUR_AND_SIX)
    assert alms_rows_that_paid(result.state) == ((6, "village_to_city"),)

    # ---- AND A ROW THAT CROSSED WITH NOBODY TO MOVE IS NOT REPORTED. Row 4 fires here with an
    # empty Abbey, records that it moved nobody, and has nothing to say.
    _scenario, result = _biggest_alms_turn(EMPTY_ABBEY)
    assert alms_rows_that_paid(result.state) == ()

    # ---- AND A TURN THAT CROSSED NOTHING REPORTS NOTHING.
    assert alms_rows_that_paid(load_scenario(STOCKED).state) == ()
