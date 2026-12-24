import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import (
    AlmsThresholdStep,
    EndTurnAction,
    FullTurnAction,
    action_summary,
)
from pilgrim.model.enums import EventType, PlayerId, TurnPhase, TurnResolutionType
from pilgrim.model.resources import Resources
from pilgrim.model.state import GameState, PlayerState
from pilgrim.model.workforce import CommittedAcolytes, Workforce
from pilgrim.rules.alms import (
    apply_alms_threshold_reward,
    crossed_alms_thresholds,
    move_alms_position,
    resolve_alms_season_end,
    score_alms_table,
)
from pilgrim.rules.transition import (
    apply_action,
    apply_turn_step,
    legal_actions,
    turn_steps,
    unanswered_alms_rows,
)
from pilgrim.rules.validation import TransitionValidationError
from pilgrim.search.evaluation import evaluate_state


def test_alms_table_scoring_lookup() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    alms_config = scenario.config.alms
    assert score_alms_table(0, alms_config) == 0
    assert score_alms_table(1, alms_config) == 5
    assert score_alms_table(2, alms_config) == 11
    assert score_alms_table(3, alms_config) == 18
    assert score_alms_table(4, alms_config) == 26


def test_alms_position_movement_caps_at_six() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    alms_config = scenario.config.alms
    assert move_alms_position(5, 1, alms_config) == 6
    assert move_alms_position(5, 2, alms_config) == 6
    assert move_alms_position(6, 1, alms_config) == 6


@pytest.mark.parametrize(
    ("old_position", "new_position", "expected"),
    [
        (1, 2, (2,)),
        (1, 3, (2,)),
        (3, 5, (4,)),
        (5, 6, (6,)),
        (0, 6, (2, 4, 6)),
    ],
)
def test_crossed_threshold_rows(
    old_position: int,
    new_position: int,
    expected: tuple[int, ...],
) -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    crossed = crossed_alms_thresholds(old_position, new_position, scenario.config.alms)
    assert crossed == expected


def test_threshold_row_two_moves_village_to_abbey_when_available() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    player = PlayerState(
        workforce=Workforce(mancala=(1, 0, 0, 0, 0, 0, 0, 0, 0), village=1, abbey=0),
    )
    updated, outcome = apply_alms_threshold_reward(player, 2, scenario.config.alms)
    assert updated.workforce.village == 0
    assert updated.workforce.abbey == 1
    assert updated.workforce.total == player.workforce.total
    assert outcome.moved is True


def test_threshold_row_four_moves_abbey_to_city_when_available() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    player = PlayerState(
        workforce=Workforce(mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0), village=0, abbey=1),
    )
    updated, outcome = apply_alms_threshold_reward(player, 4, scenario.config.alms)
    assert updated.workforce.abbey == 0
    assert updated.workforce.mancala[0] == 1
    assert updated.workforce.total == player.workforce.total
    assert outcome.moved is True


def test_threshold_row_six_moves_village_to_city_when_available() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    player = PlayerState(
        workforce=Workforce(mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0), village=1, abbey=0),
    )
    updated, outcome = apply_alms_threshold_reward(player, 6, scenario.config.alms)
    assert updated.workforce.village == 0
    assert updated.workforce.mancala[0] == 1
    assert updated.workforce.total == player.workforce.total
    assert outcome.moved is True


def test_threshold_reward_no_source_pool_keeps_workforce_non_negative() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    player = PlayerState(
        workforce=Workforce(mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0), village=0, abbey=0),
    )
    updated, outcome = apply_alms_threshold_reward(player, 2, scenario.config.alms)
    assert updated == player
    assert updated.workforce.total == player.workforce.total
    assert outcome.moved is False
    assert "no village serf available" in outcome.description


def test_give_alms_transition_pays_advances_rewards_and_recalls() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    before = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                resources=Resources(stone=0, silver=2, wheat=1),
                workforce=Workforce(
                    mancala=(3, 0, 0, 0, 0, 0, 0, 0, 0),
                    village=1,
                    abbey=0,
                ),
            ),
            PlayerState(
                resources=Resources(stone=0, silver=0, wheat=0),
                workforce=Workforce(mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
        ),
        turn=0,
    )
    action = FullTurnAction(
        origin=0,
        route=(5, 6, 7),
        selected_duty=5,
        resolution=TurnResolutionType.GIVE_ALMS_PAID,
        alms_payment_silver=1,
        alms_payment_wheat=1,
    )
    result = apply_action(before, action, scenario.config)
    after_player = result.state.player_state(PlayerId.PLAYER_ONE)

    assert after_player.resources.silver == 1
    assert after_player.resources.wheat == 0
    assert after_player.alms_position == 2
    assert after_player.workforce.village == 0
    assert after_player.workforce.abbey == 1
    assert result.state.player_vector(PlayerId.PLAYER_ONE)[5] == 0
    assert result.state.player_vector(PlayerId.PLAYER_ONE)[0] == 1
    assert before.total_acolytes(PlayerId.PLAYER_ONE) == result.state.total_acolytes(
        PlayerId.PLAYER_ONE
    )
    event_types = {event.event_type for event in result.events}
    assert EventType.ALMS_PAYMENT in event_types
    assert EventType.ALMS_PROGRESS in event_types
    assert EventType.ALMS_THRESHOLD_REWARD in event_types
    assert EventType.ACOLYTE_RECALL in event_types
    assert EventType.PIETY_DELTA not in event_types


def test_scenario_payment_crossing_rows_two_and_four_asks_before_the_second() -> None:
    """Row 2 takes effect; row 4 is put to the player, and taking it reaches where this landed.

    THIS IS THE CHAIN, WHICH IS WHY THE SCENARIO IS KEPT. Row 2 lifts a serf from the Village into
    the Abbey, and row 4 would carry that same serf on to the City -- so the question has to be
    asked from the Abbey as row 2 left it, not as the turn found it. Before row 4 became the
    player's to decline this read as one movement of two rewards; it is now a movement, a question,
    and an answer, and the end state below is what the old assertion pinned.
    """
    scenario = load_scenario("scenarios/give_alms_threshold_rewards_two_crossings_001.json")
    action = next(
        candidate
        for candidate in legal_actions(scenario.state, scenario.config)
        if candidate.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and candidate.alms_payment_silver + candidate.alms_payment_wheat == 4
    )
    before = scenario.state.player_state(PlayerId.PLAYER_ONE)
    result = apply_action(scenario.state, action, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE)

    progress = dict(
        next(event for event in result.events if event.event_type is EventType.ALMS_PROGRESS).details
    )
    crossed = crossed_alms_thresholds(
        progress["old_row"], progress["new_row"], scenario.config.alms
    )
    reward_events = [
        event for event in result.events if event.event_type is EventType.ALMS_THRESHOLD_REWARD
    ]
    reward_details = [dict(event.details) for event in reward_events]

    assert len(crossed) == 2
    assert list(crossed) == [2, 4]

    # ROW 2 TOOK EFFECT ON ITS OWN, because it is not the player's to decline.
    assert [details["threshold"] for details in reward_details] == [2]
    assert reward_details[0]["reward"] == scenario.config.alms.threshold_reward_for_row(2)
    assert reward_details[0]["moved"] is True

    # AND ROW 4 IS WAITING, with the serf row 2 lifted standing in the Abbey for it.
    pending = [
        dict(event.details)
        for event in result.events
        if event.event_type is EventType.ALMS_THRESHOLD_PENDING
    ]
    assert [details["threshold"] for details in pending] == [4]
    assert after.workforce.village == before.workforce.village - 1
    assert after.workforce.abbey == before.workforce.abbey + 1
    assert after.workforce.mancala[0] == before.workforce.mancala[0]
    assert unanswered_alms_rows(result.state) == (4,)

    # NOTHING ELSE IS ON OFFER WHILE IT WAITS, and the turn cannot be ended over it.
    offered = turn_steps(result.state, scenario.config)
    assert {(step.threshold, step.take) for step in offered} == {(4, True), (4, False)}
    assert legal_actions(result.state, scenario.config) == ()

    # TAKING IT REACHES WHERE THIS TEST USED TO LAND: the serf carries on to the City.
    taken = apply_turn_step(
        result.state, scenario.config, AlmsThresholdStep(threshold=4, take=True)
    ).player_state(PlayerId.PLAYER_ONE)
    assert taken.workforce.village == before.workforce.village - 1
    assert taken.workforce.abbey == before.workforce.abbey
    assert taken.workforce.mancala[0] == before.workforce.mancala[0] + 1

    # AND DECLINING LEAVES THEM IN THE ABBEY, which is the whole point of asking.
    declined_state = apply_turn_step(
        result.state, scenario.config, AlmsThresholdStep(threshold=4, take=False)
    )
    declined = declined_state.player_state(PlayerId.PLAYER_ONE)
    assert declined.workforce.abbey == before.workforce.abbey + 1
    assert declined.workforce.mancala[0] == before.workforce.mancala[0]
    assert unanswered_alms_rows(declined_state) == ()
    assert legal_actions(declined_state, scenario.config) == (EndTurnAction(),)


def test_scenario_mid_table_payment_reaches_row_six_and_moves_village_serf() -> None:
    scenario = load_scenario("scenarios/give_alms_threshold_reward_row_six_001.json")
    action = next(
        candidate
        for candidate in legal_actions(scenario.state, scenario.config)
        if candidate.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and candidate.alms_payment_silver + candidate.alms_payment_wheat == 3
    )
    before = scenario.state.player_state(PlayerId.PLAYER_ONE)
    result = apply_action(scenario.state, action, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE)

    progress = dict(
        next(event for event in result.events if event.event_type is EventType.ALMS_PROGRESS).details
    )
    crossed = crossed_alms_thresholds(
        progress["old_row"], progress["new_row"], scenario.config.alms
    )
    reward_events = [
        event for event in result.events if event.event_type is EventType.ALMS_THRESHOLD_REWARD
    ]
    reward_details = [dict(event.details) for event in reward_events]
    unavailable = next(details for details in reward_details if not details["moved"])
    moved = next(details for details in reward_details if details["moved"])

    assert len(reward_events) == len(crossed) == 2
    assert [details["threshold"] for details in reward_details] == list(crossed)
    assert moved["reward"] == scenario.config.alms.threshold_reward_for_row(moved["threshold"])
    assert unavailable["moved"] is False
    assert "no abbey acolyte available" in unavailable["description"]
    assert after.workforce.village == before.workforce.village - 1
    assert after.workforce.abbey == before.workforce.abbey
    assert after.workforce.mancala[0] == before.workforce.mancala[0] + 1


def test_give_alms_transition_fails_when_payment_is_insufficient() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    state = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                resources=Resources(stone=0, silver=1, wheat=0),
                workforce=Workforce(mancala=(3, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
            PlayerState(
                resources=Resources(stone=0, silver=0, wheat=0),
                workforce=Workforce(mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
        ),
        turn=0,
    )
    action = FullTurnAction(
        origin=0,
        route=(5, 6, 7),
        selected_duty=5,
        resolution=TurnResolutionType.GIVE_ALMS_PAID,
        alms_payment_silver=2,
        alms_payment_wheat=0,
    )
    with pytest.raises(TransitionValidationError, match="Insufficient silver"):
        apply_action(state, action, scenario.config)


def test_give_alms_transition_refuses_zero_payment() -> None:
    """Give Alms paid requires at least one resource; zero payment is never legal."""
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    state = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                resources=Resources(stone=0, silver=2, wheat=1),
                workforce=Workforce(mancala=(3, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
            PlayerState(
                resources=Resources(stone=0, silver=0, wheat=0),
                workforce=Workforce(mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
        ),
        turn=0,
    )
    action = FullTurnAction(
        origin=0,
        route=(5, 6, 7),
        selected_duty=5,
        resolution=TurnResolutionType.GIVE_ALMS_PAID,
        alms_payment_silver=0,
        alms_payment_wheat=0,
    )
    with pytest.raises(TransitionValidationError, match="at least 1"):
        apply_action(state, action, scenario.config)


def test_give_alms_transition_refuses_payment_above_duty_ceiling() -> None:
    """Give Alms paid treats duty value as a ceiling and rejects totals above it."""
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    state = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                resources=Resources(stone=0, silver=3, wheat=1),
                workforce=Workforce(mancala=(3, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
            PlayerState(
                resources=Resources(stone=0, silver=0, wheat=0),
                workforce=Workforce(mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
        ),
        turn=0,
    )
    action = FullTurnAction(
        origin=0,
        route=(5, 6, 7),
        selected_duty=5,
        resolution=TurnResolutionType.GIVE_ALMS_PAID,
        alms_payment_silver=3,
        alms_payment_wheat=0,
    )
    with pytest.raises(TransitionValidationError, match="cannot exceed duty value"):
        apply_action(state, action, scenario.config)


def test_give_alms_applies_minority_silver_cost_in_addition_to_payment() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    state = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                resources=Resources(stone=0, silver=1, wheat=1),
                workforce=Workforce(mancala=(1, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
            PlayerState(
                resources=Resources(stone=0, silver=0, wheat=0),
                workforce=Workforce(mancala=(0, 0, 0, 0, 0, 2, 0, 0, 0)),
            ),
        ),
        turn=0,
    )
    action = FullTurnAction(
        origin=0,
        route=(5,),
        selected_duty=5,
        resolution=TurnResolutionType.GIVE_ALMS_PAID,
        alms_payment_silver=0,
        alms_payment_wheat=1,
    )
    result = apply_action(state, action, scenario.config)
    after_player = result.state.player_state(PlayerId.PLAYER_ONE)
    assert after_player.resources.silver == 0
    assert after_player.resources.wheat == 0
    alms_payment_event = next(
        event for event in result.events if event.event_type is EventType.ALMS_PAYMENT
    )
    details = dict(alms_payment_event.details)
    assert details["minority_silver_cost"] == 1


def test_season_end_highest_alms_wins_and_resets_track() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    before = GameState(
        active_player=PlayerId.PLAYER_TWO,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                piety=3,
                alms_position=4,
                workforce=Workforce(
                    mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0),
                    village=0,
                    abbey=1,
                    committed=CommittedAcolytes(alms_table=0),
                ),
            ),
            PlayerState(
                piety=5,
                alms_position=3,
                workforce=Workforce(
                    mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0),
                    village=0,
                    abbey=1,
                    committed=CommittedAcolytes(alms_table=0),
                ),
            ),
        ),
        turn=0,
    )
    result = resolve_alms_season_end(before, scenario.config.alms)
    assert result.winner is PlayerId.PLAYER_ONE
    assert result.moved_to_alms_table is True
    assert result.state.player_state(PlayerId.PLAYER_ONE).workforce.abbey == 0
    assert result.state.player_state(PlayerId.PLAYER_ONE).workforce.committed.alms_table == 1
    assert result.state.player_state(PlayerId.PLAYER_ONE).alms_position == 0
    assert result.state.player_state(PlayerId.PLAYER_TWO).alms_position == 0
    assert before.total_acolytes(PlayerId.PLAYER_ONE) == result.state.total_acolytes(
        PlayerId.PLAYER_ONE
    )
    assert before.total_acolytes(PlayerId.PLAYER_TWO) == result.state.total_acolytes(
        PlayerId.PLAYER_TWO
    )
    assert {event.event_type for event in result.events} == {
        EventType.ALMS_SEASON_END,
        EventType.ALMS_SEASON_REWARD,
        EventType.ALMS_RESET,
    }


def test_the_reset_names_the_rows_it_cleared() -> None:
    """Where every disc stood, read before the clearing and published by the event that did it.

    A POSITION CANNOT BE ASKED. The clearing happens inside the same action as the season end, so
    anything handed the result sees a track already at zero -- the row each seat stood on survives
    in no state it can reach. A board retelling a round end has to hold the discs where they were
    until it reaches the step that cleared them, and without this it would be inventing them. The
    same reason MERCHANT_ADVANCE names the tile he set out from.

    IN SEAT ORDER, JOINED, because an event detail is a string, an int or a bool. Which seat is
    which is the order itself, so the order is the load-bearing part and is compared as a sequence.

    Falsify: read the rows after the clearing; publish them for the winner alone; publish them in
    another order; publish the row the winner won from, which is a different fact and already has
    a field.
    """
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    # ROWS THAT ARE NOT EACH OTHER AND ARE NOT THE SEAT'S OWN NUMBER, so a sequence read off the
    # wrong end, or off the seats, cannot pass by coincidence.
    stood = (4, 1)
    before = GameState(
        active_player=PlayerId.PLAYER_TWO,
        phase=TurnPhase.SOW,
        players=tuple(
            PlayerState(
                piety=3 + seat,
                alms_position=row,
                workforce=Workforce(
                    mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0),
                    village=0,
                    abbey=1,
                    committed=CommittedAcolytes(alms_table=0),
                ),
            )
            for seat, row in enumerate(stood)
        ),
        turn=0,
    )
    result = resolve_alms_season_end(before, scenario.config.alms)
    reset = [e for e in result.events if e.event_type is EventType.ALMS_RESET]
    assert len(reset) == 1, "a season end cleared the track %d times" % len(reset)
    said = dict(reset[0].details)
    assert said["from_positions"] == "4, 1", (
        "the reset says the discs stood on %r and they stood on %s"
        % (said.get("from_positions"), list(stood)))
    # ---- AND IT IS READ BEFORE THE CLEARING. Every disc is at zero afterwards, so a reading taken
    # after it would say so -- which is the one wrong answer that looks entirely plausible.
    assert said["from_positions"] != "0, 0"
    for seat in range(len(stood)):
        assert result.state.player_state(PlayerId(seat)).alms_position == 0, (
            "the track was not cleared, so this guard is measuring nothing")
    # ---- AND IT IS NOT THE WINNER'S ROW UNDER ANOTHER NAME. That is published by the season end
    # itself and answers a different question: which row won, not where everybody stood.
    ended = dict([e for e in result.events if e.event_type is EventType.ALMS_SEASON_END][0].details)
    assert ended["winning_alms_position"] == max(stood), "the fixture no longer has one leader"
    assert str(ended["winning_alms_position"]) != said["from_positions"], (
        "the reset publishes the winning row rather than the rows it cleared")


def test_season_end_uses_piety_then_turn_order_for_tie_breaks() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    tie_by_alms_state = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(alms_position=2, piety=4, workforce=Workforce(mancala=(0,) * 9, abbey=1)),
            PlayerState(alms_position=2, piety=5, workforce=Workforce(mancala=(0,) * 9, abbey=1)),
        ),
        turn=0,
    )
    piety_tie_winner = resolve_alms_season_end(tie_by_alms_state, scenario.config.alms).winner
    assert piety_tie_winner is PlayerId.PLAYER_TWO

    full_tie_state = GameState(
        active_player=PlayerId.PLAYER_TWO,
        phase=TurnPhase.SOW,
        start_player=PlayerId.PLAYER_ONE,
        players=(
            PlayerState(alms_position=3, piety=5, workforce=Workforce(mancala=(0,) * 9, abbey=1)),
            PlayerState(alms_position=3, piety=5, workforce=Workforce(mancala=(0,) * 9, abbey=1)),
        ),
        turn=0,
    )
    turn_order_winner = resolve_alms_season_end(full_tie_state, scenario.config.alms).winner
    assert turn_order_winner is PlayerId.PLAYER_ONE

    holder_swapped = full_tie_state.with_start_player(PlayerId.PLAYER_TWO)
    swapped_winner = resolve_alms_season_end(holder_swapped, scenario.config.alms).winner
    assert swapped_winner is PlayerId.PLAYER_TWO


def test_season_end_no_abbey_acolyte_does_not_add_alms_table_acolyte() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    before = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(alms_position=5, piety=1, workforce=Workforce(mancala=(0,) * 9, abbey=0)),
            PlayerState(alms_position=2, piety=1, workforce=Workforce(mancala=(0,) * 9, abbey=1)),
        ),
        turn=0,
    )
    result = resolve_alms_season_end(before, scenario.config.alms)
    assert result.winner is PlayerId.PLAYER_ONE
    assert result.moved_to_alms_table is False
    assert result.state.player_state(PlayerId.PLAYER_ONE).workforce.committed.alms_table == 0
    details = dict(result.events[1].details)
    assert details["moved"] is False


def test_evaluation_includes_alms_table_vp() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    state = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                resources=Resources(stone=1, silver=2, wheat=0),
                piety=5,
                alms_position=4,
                victory_points=3,
                workforce=Workforce(
                    mancala=(1, 0, 0, 0, 0, 0, 0, 0, 0),
                    committed=CommittedAcolytes(alms_table=2),
                ),
            ),
            PlayerState(workforce=Workforce(mancala=(1, 0, 0, 0, 0, 0, 0, 0, 0))),
        ),
        turn=0,
    )
    breakdown = evaluate_state(state, PlayerId.PLAYER_ONE, scenario.config)
    assert breakdown.alms_position == 4
    assert breakdown.alms_table_acolytes == 2
    assert breakdown.alms_table_vp == 11
    assert breakdown.total == 17


def test_legal_actions_include_give_alms_payment_when_available() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    actions = legal_actions(scenario.state, scenario.config)
    give_alms_actions = [
        action for action in actions if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    ]
    assert give_alms_actions
    summary = action_summary(give_alms_actions[0], scenario.config)
    assert "action: give_alms_paid" in summary
    assert "pay silver=" in summary
    assert "wheat=" in summary


def test_give_alms_payment_options_for_duty_value_one() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    state = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                resources=Resources(stone=0, silver=1, wheat=1),
                workforce=Workforce(mancala=(1, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
            PlayerState(
                resources=Resources(stone=0, silver=0, wheat=0),
                workforce=Workforce(mancala=(0, 0, 0, 0, 0, 1, 0, 0, 0)),
            ),
        ),
        turn=0,
    )
    options = [
        (action.alms_payment_silver, action.alms_payment_wheat)
        for action in legal_actions(state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    ]
    assert (1, 0) in options
    assert (0, 1) in options


def test_give_alms_payment_options_for_duty_value_two() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    state = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                resources=Resources(stone=0, silver=2, wheat=2),
                workforce=Workforce(mancala=(1, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
            PlayerState(
                resources=Resources(stone=0, silver=0, wheat=0),
                workforce=Workforce(mancala=(0, 0, 0, 0, 0, 0, 0, 0, 0)),
            ),
        ),
        turn=0,
    )
    options = [
        (action.alms_payment_silver, action.alms_payment_wheat)
        for action in legal_actions(state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    ]
    assert set(options) == {(2, 0), (1, 1), (0, 2), (1, 0), (0, 1)}
    assert len(options) == len(set(options))


@pytest.mark.parametrize("units_paid", (1, 2, 3, 4))
def test_give_alms_moves_one_row_per_unit_up_to_alms_house_ceiling(units_paid: int) -> None:
    scenario = load_scenario("scenarios/give_alms_chapter_house_two_alms_house_001.json")
    action = next(
        candidate
        for candidate in legal_actions(scenario.state, scenario.config)
        if candidate.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and candidate.alms_payment_silver + candidate.alms_payment_wheat == units_paid
    )

    result = apply_action(scenario.state, action, scenario.config)
    progress_details = dict(
        next(event for event in result.events if event.event_type is EventType.ALMS_PROGRESS).details
    )

    assert progress_details["new_row"] - progress_details["old_row"] == units_paid


def test_give_alms_majority_may_pay_below_ceiling_and_move_by_paid_total() -> None:
    """A majority payer may choose a smaller legal payment and advance one row per resource paid."""
    scenario = load_scenario("scenarios/give_alms_paid_001.json")
    before = scenario.state.player_state(PlayerId.PLAYER_ONE)
    legal = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    ]
    partial = next(
        action
        for action in legal
        if action.alms_payment_silver == 1 and action.alms_payment_wheat == 0
    )

    result = apply_action(scenario.state, partial, scenario.config)
    after = result.state.player_state(PlayerId.PLAYER_ONE)
    progress_details = dict(
        next(
            event for event in result.events if event.event_type is EventType.ALMS_PROGRESS
        ).details
    )

    assert after.resources.silver == before.resources.silver - 1
    assert after.resources.wheat == before.resources.wheat
    assert progress_details["new_row"] - progress_details["old_row"] == 1


def test_mill_waiver_applies_against_reduced_give_alms_payment() -> None:
    """Mill waiver is computed from the reduced wheat payment, not from the duty-value ceiling."""
    scenario = load_scenario("scenarios/give_alms_hire_mill_market_wheat3_001.json")
    action = next(
        candidate
        for candidate in legal_actions(scenario.state, scenario.config)
        if candidate.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and candidate.hired_building_id == "mill"
        and candidate.alms_payment_silver == 0
        and candidate.alms_payment_wheat == 1
    )

    result = apply_action(scenario.state, action, scenario.config)
    payment_details = dict(
        next(event for event in result.events if event.event_type is EventType.ALMS_PAYMENT).details
    )
    progress_details = dict(
        next(
            event for event in result.events if event.event_type is EventType.ALMS_PROGRESS
        ).details
    )

    assert payment_details["credited_wheat"] == 1
    assert payment_details["actual_paid_wheat"] == 0
    assert progress_details["new_row"] - progress_details["old_row"] == 1


def test_alms_house_raises_the_payment_ceiling_for_free() -> None:
    """Two Alms House acolytes add two rows of payment capacity without a surcharge."""
    scenario = load_scenario("scenarios/give_alms_chapter_house_two_alms_house_001.json")
    action = next(
        candidate
        for candidate in legal_actions(scenario.state, scenario.config)
        if candidate.resolution is TurnResolutionType.GIVE_ALMS_PAID
        and candidate.alms_payment_silver + candidate.alms_payment_wheat == 4
    )

    result = apply_action(scenario.state, action, scenario.config)
    progress_details = dict(
        next(
            event for event in result.events if event.event_type is EventType.ALMS_PROGRESS
        ).details
    )
    alms_house_bonus = dict(
        next(
            event
            for event in result.events
            if event.event_type is EventType.SPECIAL_ACTIVITY_BONUS
            and dict(event.details).get("activity") == "alms_house"
        ).details
    )

    assert alms_house_bonus["duty_value_bonus"] == 2
    assert progress_details["new_row"] - progress_details["old_row"] == 4
