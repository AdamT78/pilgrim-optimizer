from dataclasses import replace

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import EventType, PlayerId
from pilgrim.rules.timing import advance_timing, is_round_end
from pilgrim.rules.transition import legal_actions
from pilgrim.rules.validation import validate_state_invariants
from tests.round_end_helpers import apply_declining_confession


def _event_types(path: str) -> tuple[set[EventType], object]:
    scenario = load_scenario(path)
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_declining_confession(scenario.state, action, scenario.config)
    return {event.event_type for event in result.events}, result


def test_advance_timing_non_round_end_increments_turn_and_active_player() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    result = advance_timing(scenario.state, scenario.config.timing, action_id="timing:normal")
    assert result.state.timing.absolute_turn == scenario.state.timing.absolute_turn + 1
    assert result.state.timing.turn_in_round == 1
    assert result.state.active_player is PlayerId.PLAYER_TWO
    assert result.round_ended is False
    assert [event.event_type for event in result.events] == [EventType.TURN_ADVANCE]


def test_advance_timing_round_end_emits_round_end_without_round_advance() -> None:
    scenario = load_scenario("scenarios/round_end_excess_001.json")
    assert is_round_end(scenario.state.timing, scenario.config.timing) is True
    result = advance_timing(scenario.state, scenario.config.timing, action_id="timing:round_end")
    assert result.round_ended is True
    event_types = {event.event_type for event in result.events}
    assert EventType.TURN_ADVANCE in event_types
    assert EventType.ROUND_END in event_types
    assert EventType.ROUND_ADVANCE not in event_types
    assert result.state.timing.round_number == scenario.state.timing.round_number


def test_non_round_ending_turn_does_not_advance_merchant_or_ship() -> None:
    scenario = load_scenario("scenarios/alms_sandbox_001.json")
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_declining_confession(scenario.state, action, scenario.config)
    event_types = {event.event_type for event in result.events}
    assert EventType.TURN_ADVANCE in event_types
    assert EventType.MERCHANT_ADVANCE not in event_types
    assert EventType.SHIP_ADVANCE not in event_types
    assert result.state.merchant_board_position == scenario.state.merchant_board_position
    assert result.state.ship_position == scenario.state.ship_position


def test_round_end_emits_excess_ship_merchant_start_player_and_round_advance() -> None:
    event_types, result = _event_types("scenarios/round_end_excess_001.json")
    assert EventType.EXCESS_RESOURCE_CAP in event_types
    assert EventType.SHIP_ADVANCE in event_types
    assert EventType.MERCHANT_ADVANCE in event_types
    assert EventType.START_PLAYER_MARKER in event_types
    assert EventType.ROUND_ADVANCE in event_types
    assert EventType.ALMS_SEASON_END not in event_types
    assert EventType.SEASON_END not in event_types
    assert EventType.DUMMY_ACOLYTE_MOVE not in event_types
    assert result.state.ship_position == 2
    assert result.state.merchant_board_position == 1
    assert result.state.active_player is PlayerId.PLAYER_TWO
    assert result.state.timing.round_number == 3


def test_round_end_excess_caps_stone_and_wheat_only() -> None:
    scenario = load_scenario("scenarios/round_end_excess_001.json")
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_declining_confession(scenario.state, action, scenario.config)
    player_one = result.state.player_state(PlayerId.PLAYER_ONE)
    player_two = result.state.player_state(PlayerId.PLAYER_TWO)
    assert player_one.resources.stone == 6
    assert player_one.resources.wheat == 6
    assert player_one.resources.silver == 5
    assert player_two.resources.stone == 6
    assert player_two.resources.wheat == 4


def test_season_end_scoring_uses_incremented_round_with_metadata() -> None:
    event_types, result = _event_types("scenarios/alms_season_end_unique_leader_001.json")
    assert EventType.ROUND_ADVANCE in event_types
    assert EventType.ALMS_SEASON_END in event_types
    assert EventType.ALMS_SEASON_REWARD in event_types
    assert EventType.ALMS_RESET in event_types
    assert EventType.SEASON_END not in event_types
    assert EventType.SEASON_ADVANCE not in event_types
    assert result.state.timing.round_number == 10
    assert result.state.game_over is False


def test_the_ships_return_scores_the_last_season_and_ends_the_game() -> None:
    """Falsified by a game that ends on the return without scoring it.

    THE RETURN IS THE FOURTH SEASON END. The game is set up on a pilgrimage site, so no round ever
    MOVES the ship onto it -- until the last one, when the loop closes. Three seasons scored on
    the way round and this is the fourth, which is why it has to score here or not at all.

    IT USED TO END SILENTLY. This guard asserted the opposite -- `ALMS_SEASON_END not in` -- and
    that was the behaviour: the ship came home, the game stopped, and the season it had just
    completed was never scored. The fourth scoring came instead from whichever site happened to
    be dealt fourth, which also ended the game five or six rounds early.

    AND NOTHING FOLLOWS IT. There is no next round to advance into, no merchant to move and no
    start player to name.

    AND THE NEUTRAL GROUPS MOVE HERE AS AT ANY OTHER SEASON END. This guard asserted the opposite
    for as long as nothing moved them at all; a season end is a season end, and the sequence
    carves out no exception for the fourth, so the board a finished game is read from is the one
    the rules leave on the table.
    """
    scenario = load_scenario("scenarios/game_end_nw_site_001.json")
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_declining_confession(scenario.state, action, scenario.config)
    event_types = {event.event_type for event in result.events}
    assert EventType.SHIP_ADVANCE in event_types
    assert EventType.ALMS_SEASON_END in event_types, (
        "the ship came home and the season it completed was not scored"
    )
    assert EventType.ALMS_SEASON_REWARD in event_types
    assert EventType.ALMS_RESET in event_types
    assert EventType.GAME_END in event_types
    assert EventType.DUMMY_ACOLYTE_MOVE in event_types, (
        "the fourth season end moved no neutral group, and a season end is where they move"
    )
    assert EventType.MERCHANT_ADVANCE not in event_types
    assert EventType.TURN_ADVANCE not in event_types
    assert result.state.ship_position == 0
    assert result.state.game_over is True
    # AND IT IS SCORED AGAINST THE FIRST SITE, the one the game was set up on, because that is the
    # site the ship has arrived back at. The alms table draws its filled space from this number.
    season_end_event = next(
        event for event in result.events if event.event_type is EventType.ALMS_SEASON_END
    )
    assert dict(season_end_event.details)["season_site"] == 1
    # AND THE SEASON IS NOT ADVANCED PAST THE ONE JUST SCORED, because there is no next season to
    # move into. (This fixture carries its own season number; what is pinned is that it is left
    # where it was. A real game's count is held by the playthrough in
    # `tests/test_alms_season_end_scoring.py`.)
    assert result.state.timing.season_number == scenario.state.timing.season_number
    assert legal_actions(result.state, scenario.config) == ()


def test_the_turns_a_game_holds_are_counted_from_the_table() -> None:
    """Falsified by a turn allowance that does not scale with the players at the table.

    A ROUND IS EVERY PLAYER TAKING ONE TURN, so the same 26 rounds are 52 turns at two players and
    104 at four. The allowance was a stored 52 and nothing asked the table: a three-player game
    was refused its End Turn after 17 rounds and a four-player game after 13, and twelve of
    thirteen seeded four-player games never reached an ending at all.

    THE LAST ALLOWED TURN IS ALLOWED AND THE ONE AFTER IT IS NOT, which is the boundary the stored
    number got wrong rather than the shape of the check.

    Falsify: return a fixed 52; multiply by a fixed two; allow one turn past the last.
    """
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    timing_config = scenario.config.timing
    assert [timing_config.max_absolute_turns(count) for count in (1, 2, 3, 4)] == [
        timing_config.max_rounds * count for count in (1, 2, 3, 4)
    ]

    state = scenario.state
    allowance = timing_config.max_absolute_turns(state.player_count)
    last_turn = state.with_timing(replace(state.timing, absolute_turn=allowance - 1))
    assert (
        advance_timing(last_turn, timing_config, action_id="timing:last").state.timing.absolute_turn
        == allowance
    )

    past_the_last = state.with_timing(replace(state.timing, absolute_turn=allowance))
    with pytest.raises(ValueError, match="Absolute turn exceeds"):
        advance_timing(past_the_last, timing_config, action_id="timing:past_the_last")


def test_start_player_tie_break_chooses_clockwise_away_from_current_holder() -> None:
    scenario = load_scenario("scenarios/start_player_selection_001.json")
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_declining_confession(scenario.state, action, scenario.config)
    event_types = {event.event_type for event in result.events}
    assert EventType.START_PLAYER_TIE_BREAK in event_types
    assert EventType.START_PLAYER_MARKER in event_types
    assert result.state.active_player is PlayerId.PLAYER_TWO
    assert result.state.active_player is PlayerId.PLAYER_TWO


def test_scenarios_validate_with_round_end_state_fields() -> None:
    for path in (
        "scenarios/mancala_sandbox_001.json",
        "scenarios/alms_sandbox_001.json",
        "scenarios/season_end_alms_001.json",
        "scenarios/round_end_excess_001.json",
        "scenarios/round_end_excess_caps_001.json",
        "scenarios/alms_season_end_unique_leader_001.json",
        "scenarios/game_end_nw_site_001.json",
        "scenarios/start_player_selection_001.json",
    ):
        scenario = load_scenario(path)
        validate_state_invariants(scenario.state)
