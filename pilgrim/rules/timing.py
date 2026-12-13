"""Round/season timing helpers for post-turn progression."""

from __future__ import annotations

from dataclasses import dataclass, replace

from pilgrim.model.config import TimingConfig
from pilgrim.model.enums import EventType, PlayerId, TurnPhase
from pilgrim.model.events import GameEvent, make_event_details
from pilgrim.model.state import GameState, TurnProgress
from pilgrim.model.timing import TimingState


@dataclass(frozen=True, slots=True)
class TimingAdvanceResult:
    """Result of advancing timing after one full player turn."""

    state: GameState
    events: tuple[GameEvent, ...]
    round_ended: bool
    season_ended: bool
    completed_round_number: int | None
    completed_season_number: int | None


def advance_active_player(state: GameState, config: TimingConfig) -> PlayerId:
    """Advance to the next player in deterministic player order."""
    _ensure_timing_config_compatible(state, config)
    next_index = (int(state.active_player) + 1) % state.player_count
    return PlayerId(next_index)


def is_round_end(
    timing: TimingState,
    config: TimingConfig,
    *,
    players_per_round: int | None = None,
) -> bool:
    """Return true when the current turn will complete the round."""
    expected_players = config.players_per_round if players_per_round is None else players_per_round
    return timing.turn_in_round + 1 >= expected_players


def is_round_end_for_state(state: GameState, config: TimingConfig) -> bool:
    """Return true when the current turn will complete the round for this state."""
    return is_round_end(state.timing, config, players_per_round=state.player_count)


def is_season_end(timing: TimingState, config: TimingConfig) -> bool:
    """Legacy round-cadence season check (ship-triggered seasons are authoritative)."""
    if not is_round_end(timing, config):
        return False
    return timing.round_number % config.rounds_per_season == 0


def resolve_round_end(state: GameState, config: TimingConfig) -> GameState:
    """Advance to the next round and reset turn index within round."""
    _ensure_timing_config_compatible(state, config)
    next_round = state.timing.round_number + 1
    if next_round > config.max_rounds:
        raise ValueError(f"Round exceeds max_rounds={config.max_rounds}.")
    return replace(
        state,
        timing=replace(
            state.timing,
            round_number=next_round,
            turn_in_round=0,
        ),
    )


def resolve_season_end(state: GameState, config: TimingConfig) -> GameState:
    """Advance to the next season after season-end effects resolve."""
    _ensure_timing_config_compatible(state, config)
    return replace(
        state,
        timing=replace(state.timing, season_number=state.timing.season_number + 1),
    )


def advance_timing(
    state: GameState,
    config: TimingConfig,
    *,
    action_id: str,
) -> TimingAdvanceResult:
    """
    Advance active player and timing after one full player turn.

    Event order emitted here:
    - TURN_ADVANCE (always)
    - ROUND_END (when round closes)
    """
    _ensure_timing_config_compatible(state, config)
    actor = state.active_player
    next_player = advance_active_player(state, config)
    round_ended = is_round_end(
        state.timing,
        config,
        players_per_round=state.player_count,
    )
    season_ended = False
    completed_round_number: int | None = None
    completed_season_number: int | None = None

    base_timing = replace(
        state.timing,
        absolute_turn=state.timing.absolute_turn + 1,
    )
    # HOW MANY TURNS A GAME HOLDS IS ASKED OF THE TABLE, because a round is every player taking
    # one: the same 26 rounds are 52 turns at two players and 104 at four. Read from a stored 52 it
    # refused a three-player game its End Turn after 17 rounds and a four-player game after 13.
    allowed = config.max_absolute_turns(state.player_count)
    if base_timing.absolute_turn > allowed:
        raise ValueError(
            f"Absolute turn exceeds max_absolute_turns={allowed} "
            f"({config.max_rounds} rounds at {state.player_count} players)."
        )

    # On a round-ending turn "next in order" is not who plays next and never was: the round end
    # awards the First Player marker, and the holder says who begins. So the seat is left where it
    # is and the round end moves it, rather than being written here and thrown away there.
    updated_state = replace(
        state,
        active_player=state.active_player if round_ended else next_player,
        phase=TurnPhase.SOW,
        timing=base_timing,
        turn_progress=TurnProgress(),
    )
    if round_ended:
        completed_round_number = state.timing.round_number
        updated_state = replace(
            updated_state,
            timing=replace(
                updated_state.timing,
                turn_in_round=0,
            ),
        )
    else:
        updated_state = replace(
            updated_state,
            timing=replace(
                updated_state.timing,
                turn_in_round=state.timing.turn_in_round + 1,
            ),
        )

    events: list[GameEvent] = [
        GameEvent(
            event_type=EventType.TURN_ADVANCE,
            actor=actor,
            action_id=action_id,
            details=make_event_details(
                from_player=actor.name.lower(),
                to_player=next_player.name.lower(),
            ),
        )
    ]
    if round_ended and completed_round_number is not None:
        events.append(
            GameEvent(
                event_type=EventType.ROUND_END,
                actor=actor,
                action_id=action_id,
                details=make_event_details(round=completed_round_number),
            )
        )

    return TimingAdvanceResult(
        state=updated_state,
        events=tuple(events),
        round_ended=round_ended,
        season_ended=season_ended,
        completed_round_number=completed_round_number,
        completed_season_number=completed_season_number,
    )


def _ensure_timing_config_compatible(state: GameState, config: TimingConfig) -> None:
    if state.player_count < 2 or state.player_count > 4:
        raise ValueError(
            "Real player count must be between 2 and 4 for timing progression."
        )
