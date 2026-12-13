from __future__ import annotations

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import EventType, PlayerId, TurnResolutionType
from pilgrim.rules.alms import score_alms_table
from pilgrim.rules.transition import legal_actions
from tests.round_end_helpers import apply_declining_confession


def test_unique_leader_reward_and_reset_continue_for_non_final_season() -> None:
    scenario = load_scenario("scenarios/alms_season_end_unique_leader_001.json")
    result = apply_declining_confession(scenario.state, _tithe_action(scenario), scenario.config)

    player_one = result.state.player_state(PlayerId.PLAYER_ONE)
    player_two = result.state.player_state(PlayerId.PLAYER_TWO)
    assert result.state.timing.round_number == 10
    assert result.state.timing.season_number == 2
    assert player_one.workforce.abbey == 0
    assert player_one.workforce.committed.alms_table == 1
    assert player_two.workforce.committed.alms_table == 0
    assert player_one.alms_position == 0
    assert player_two.alms_position == 0

    event_types = {event.event_type for event in result.events}
    assert EventType.ALMS_SEASON_END in event_types
    assert EventType.ALMS_SEASON_REWARD in event_types
    assert EventType.ALMS_RESET in event_types
    assert EventType.MERCHANT_ADVANCE in event_types
    assert EventType.START_PLAYER_MARKER in event_types
    assert EventType.TURN_ADVANCE in event_types
    assert EventType.GAME_END not in event_types

    reward_event = next(
        event for event in result.events if event.event_type is EventType.ALMS_SEASON_REWARD
    )
    reward_details = dict(reward_event.details)
    assert reward_details["alms_table_acolytes"] == 1
    assert reward_details["end_game_vp"] == 5


def test_no_abbey_forfeits_reward_but_still_resets_markers() -> None:
    scenario = load_scenario("scenarios/alms_season_end_no_abbey_forfeit_001.json")
    result = apply_declining_confession(scenario.state, _tithe_action(scenario), scenario.config)

    player_one = result.state.player_state(PlayerId.PLAYER_ONE)
    assert player_one.workforce.committed.alms_table == 0
    assert player_one.workforce.abbey == 0
    assert player_one.alms_position == 0
    assert result.state.player_state(PlayerId.PLAYER_TWO).alms_position == 0

    reward_event = next(
        event for event in result.events if event.event_type is EventType.ALMS_SEASON_REWARD
    )
    reward_details = dict(reward_event.details)
    assert reward_details["winner"] == "player_one"
    assert reward_details["moved"] is False
    assert reward_details["forfeited"] is True


def test_alms_table_vp_scoring_lookup_matches_rule_table() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    config = scenario.config.alms
    assert score_alms_table(1, config) == 5
    assert score_alms_table(2, config) == 11
    assert score_alms_table(3, config) == 18
    assert score_alms_table(4, config) == 26


def test_tie_break_by_higher_piety() -> None:
    scenario = load_scenario("scenarios/alms_season_end_tie_piety_break_001.json")
    result = apply_declining_confession(scenario.state, _tithe_action(scenario), scenario.config)

    season_end_event = next(
        event for event in result.events if event.event_type is EventType.ALMS_SEASON_END
    )
    details = dict(season_end_event.details)
    assert details["winner"] == "player_two"
    assert details["tie_break"] == "higher_piety"


def test_tie_break_by_turn_order_from_current_start_player() -> None:
    scenario = load_scenario("scenarios/alms_season_end_tie_turn_order_break_001.json")
    result = apply_declining_confession(scenario.state, _tithe_action(scenario), scenario.config)

    season_end_event = next(
        event for event in result.events if event.event_type is EventType.ALMS_SEASON_END
    )
    details = dict(season_end_event.details)
    assert details["winner"] == "player_one"
    assert details["tie_break"] == "turn_order"


def test_no_trigger_without_pilgrimage_round_metadata() -> None:
    scenario = load_scenario("scenarios/alms_season_end_no_metadata_no_trigger_001.json")
    result = apply_declining_confession(scenario.state, _tithe_action(scenario), scenario.config)
    event_types = {event.event_type for event in result.events}

    assert EventType.ALMS_SEASON_END not in event_types
    assert EventType.ALMS_SEASON_REWARD not in event_types
    assert EventType.ALMS_RESET not in event_types
    assert EventType.MERCHANT_ADVANCE in event_types
    assert EventType.START_PLAYER_MARKER in event_types


def test_the_fourth_season_scores_and_the_game_runs_on() -> None:
    """Falsified by a game that stops at the fourth pilgrimage site.

    THE FOURTH SITE IS NOT THE END OF THE TRACK. This used to assert the opposite -- that the
    fourth season end also ended the game, with none of the continuation steps after it -- and
    that is what cut every game short: the sites are dealt around a 26-hex loop and the fourth of
    them falls wherever the roll puts it, round 23 in this scenario. The rounds after it are
    rounds like any other.

    SO THE SEASON SCORES AND THE TURN CARRIES ON. The game ends when the rounds run out, which is
    the ship's return to the site it started on; `test_the_game_ends_when_the_rounds_run_out`
    below is that claim.
    """
    scenario = load_scenario("scenarios/alms_season_end_fourth_season_game_end_001.json")
    result = apply_declining_confession(scenario.state, _tithe_action(scenario), scenario.config)
    event_types = {event.event_type for event in result.events}

    assert EventType.ROUND_ADVANCE in event_types
    assert EventType.ALMS_SEASON_END in event_types
    assert EventType.ALMS_SEASON_REWARD in event_types
    assert EventType.ALMS_RESET in event_types
    assert EventType.GAME_END not in event_types, (
        "the fourth season end stopped the game, which is what cut every game short of 26 rounds"
    )
    # AND THE CONTINUATION STEPS RUN, because there is a next round to continue into.
    assert EventType.MERCHANT_ADVANCE in event_types
    assert EventType.START_PLAYER_MARKER in event_types
    assert EventType.TURN_ADVANCE in event_types
    assert result.state.game_over is False
    assert result.state.timing.season_number == 4


def test_the_game_ends_when_the_rounds_run_out() -> None:
    """Falsified by a game that runs past its last round, or stops before it.

    A GAME IS 26 ROUNDS AT EVERY PLAYER COUNT, and the ship is how they are counted: the last
    round is the one whose move brings it back to the site it was set up on. Played out at two,
    three and four players, every seed reaches that round and stops there -- 52, 78 and 104 turns.

    IT USED TO STOP AT THE FOURTH SITE, wherever that fell: 19 or 20 rounds on most seeds, and at
    three and four players it did not reach an ending at all, because the turn cap was a stored 52
    and End Turn was refused after 17 rounds and 13.

    AND A REFUSED ACTION IS STEPPED AROUND RATHER THAN SWALLOWED. The engine still offers a hire
    the acting seat cannot afford -- `produce_stone` taking the Quarry for a silver the seat does
    not have -- and it is a separate fault with its own measurement script. This guard is about
    how long a game is, so it drops a refused offer and plays another; a position where EVERY
    offer is refused fails here rather than passing quietly.
    """
    import random

    from pilgrim.io.transcript import Session
    from pilgrim.rules.validation import TransitionValidationError

    for player_count in (2, 3, 4):
        session = Session.start(player_count=player_count, seed=4242, deterministic=True)
        rng = random.Random(player_count)
        for _ in range(400):
            legal = session.legal()
            choices = [("action", one["decision_id"]) for one in legal["action"]]
            choices += [("turn_step", one["decision_id"]) for one in legal["turn_step"]]
            if not choices:
                break
            rng.shuffle(choices)
            for kind, which in choices:
                try:
                    session.decide(kind, which)
                except (TransitionValidationError, ValueError):
                    continue
                break
            else:
                raise AssertionError(
                    "every one of the %d offers at round %d was refused"
                    % (len(choices), session.state.timing.round_number)
                )
        assert session.state.game_over, (
            "a %d-player game did not end: it stopped at round %d"
            % (player_count, session.state.timing.round_number)
        )
        assert session.state.timing.round_number == 26, (
            "a %d-player game ended at round %d rather than 26"
            % (player_count, session.state.timing.round_number)
        )
        assert session.state.timing.absolute_turn == 26 * player_count, (
            "a %d-player game played %d turns rather than %d"
            % (player_count, session.state.timing.absolute_turn, 26 * player_count)
        )


def test_every_season_end_takes_the_same_path_now() -> None:
    """Falsified by a fourth season end that behaves unlike the three before it.

    THERE USED TO BE TWO PATHS. A season end that was not the fourth ran the alms block and then
    the continuation steps; the fourth ran the alms block and then GAME_END, with no continuation
    at all. That second path is gone, because the fourth site is not the end of the track: the
    game ends when the rounds run out, a round later or six, and that end carries no alms events
    because the season it would score was scored when the round opened.

    SO THE TWO SCENARIOS BELOW NOW ASSERT THE SAME ORDER, which is the point.
    """
    normal = load_scenario("scenarios/alms_season_end_unique_leader_001.json")
    normal_result = apply_declining_confession(normal.state, _tithe_action(normal), normal.config)
    assert (
        _event_index(normal_result.events, EventType.ROUND_ADVANCE)
        < _event_index(normal_result.events, EventType.ALMS_SEASON_END)
        < _event_index(normal_result.events, EventType.ALMS_SEASON_REWARD)
        < _event_index(normal_result.events, EventType.ALMS_RESET)
        < _event_index(normal_result.events, EventType.MERCHANT_ADVANCE)
        < _event_index(normal_result.events, EventType.TURN_ADVANCE)
        < _event_index(normal_result.events, EventType.START_PLAYER_MARKER)
    )

    final = load_scenario("scenarios/alms_season_end_fourth_season_game_end_001.json")
    final_result = apply_declining_confession(final.state, _tithe_action(final), final.config)
    assert (
        _event_index(final_result.events, EventType.ROUND_ADVANCE)
        < _event_index(final_result.events, EventType.ALMS_SEASON_END)
        < _event_index(final_result.events, EventType.ALMS_SEASON_REWARD)
        < _event_index(final_result.events, EventType.ALMS_RESET)
        < _event_index(final_result.events, EventType.MERCHANT_ADVANCE)
        < _event_index(final_result.events, EventType.TURN_ADVANCE)
        < _event_index(final_result.events, EventType.START_PLAYER_MARKER)
    )
    assert EventType.GAME_END not in {one.event_type for one in final_result.events}, (
        "the fourth season end still ends the game, which is what cut every game short"
    )


def _tithe_action(scenario):
    return next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.TITHE
    )


def _event_index(events, event_type: EventType) -> int:
    for index, event in enumerate(events):
        if event.event_type is event_type:
            return index
    raise AssertionError(f"Missing event type: {event_type}")
