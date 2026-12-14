"""Duty strength and placeholder duty-effect resolution."""

from __future__ import annotations

from collections.abc import Mapping

from pilgrim.model.config import PietyConfig
from pilgrim.model.duties import DUTY_CATEGORIES
from pilgrim.model.enums import DutyEffect, DutyStrength, TurnResolutionType
from pilgrim.model.state import PlayerState
from pilgrim.rules.piety import move_piety

_DUTY_CATEGORY_ACTIONS: Mapping[str, tuple[TurnResolutionType, ...]] = {
    "produce": (
        TurnResolutionType.PRODUCE_WHEAT,
        TurnResolutionType.PRODUCE_STONE,
    ),
    "clerical": (
        TurnResolutionType.CLERICAL_DEVOTION,
        TurnResolutionType.CLERICAL_SILVERSMITH,
    ),
    "give_alms": (
        TurnResolutionType.GIVE_ALMS_PAID,
        TurnResolutionType.GIVE_ALMS_DONATE_BUILDING,
    ),
    "allocation": (TurnResolutionType.ALLOCATION,),
    "build_roads": (TurnResolutionType.BUILD_ROADS_DEFERRED,),
    "construct": (
        TurnResolutionType.CONSTRUCT_BUILDING,
        TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED,
        TurnResolutionType.CONSTRUCT_ROAD_DEFERRED,
    ),
    "ordination": (TurnResolutionType.ORDINATION,),
    "taxation": (TurnResolutionType.TAXATION,),
}

_RESOLUTION_EFFECTS: Mapping[TurnResolutionType, DutyEffect] = {
    TurnResolutionType.CLERICAL_DEVOTION: DutyEffect.CLERICAL_DEVOTION,
    TurnResolutionType.CLERICAL_SILVERSMITH: DutyEffect.CLERICAL_SILVERSMITH,
}


def duty_strength(player_count: int, opponent_counts: tuple[int, ...]) -> DutyStrength:
    """Compute relative control of a duty against all opponents."""
    highest_opponent = max(opponent_counts, default=0)
    if player_count > highest_opponent:
        return DutyStrength.MAJORITY
    if player_count == highest_opponent:
        return DutyStrength.PARITY
    return DutyStrength.MINORITY


def duty_value_and_silver_cost(strength: DutyStrength) -> tuple[int, int]:
    """Return (duty_value, minority_silver_cost)."""
    if strength is DutyStrength.MAJORITY:
        return 2, 0
    if strength is DutyStrength.PARITY:
        return 1, 0
    return 1, 1


def action_options_for_duty_category(duty_category: str) -> tuple[TurnResolutionType, ...]:
    """Return currently available action options for one duty category."""
    if duty_category not in _DUTY_CATEGORY_ACTIONS:
        allowed = ", ".join(DUTY_CATEGORIES)
        raise ValueError(f"Unknown duty category '{duty_category}'. Allowed: {allowed}.")
    return _DUTY_CATEGORY_ACTIONS[duty_category]


def is_deferred_duty_category(duty_category: str) -> bool:
    """Return True when a duty category is valid but intentionally deferred."""
    return len(action_options_for_duty_category(duty_category)) == 0


def effect_for_resolution(resolution: TurnResolutionType) -> DutyEffect:
    """Map concrete duty action resolution to effect implementation helper."""
    try:
        return _RESOLUTION_EFFECTS[resolution]
    except KeyError as exc:
        raise ValueError(
            f"Resolution does not map to direct duty effect: {resolution.value}"
        ) from exc


_PAYOUT_RESOURCES: Mapping[TurnResolutionType, str] = {
    TurnResolutionType.PRODUCE_WHEAT: "wheat",
    TurnResolutionType.PRODUCE_STONE: "stone",
    TurnResolutionType.CLERICAL_DEVOTION: "piety",
    TurnResolutionType.CLERICAL_SILVERSMITH: "silver",
}

_PRODUCE_RESOLUTIONS = (
    TurnResolutionType.PRODUCE_WHEAT,
    TurnResolutionType.PRODUCE_STONE,
)


def payout_resource_for_resolution(resolution: TurnResolutionType) -> str | None:
    """What a resolution pays the seat, or None for one that pays no stock of its own.

    ASKED RATHER THAN RESTATED, because the board now says what a turn PAYS and not only what the
    tile is worth -- "Produce Wheat (DV 2) -- 4 wheat (+1 Fields, +1 Well)" -- and a second table
    of which action fills which stock is a second opinion that drifts.

    PIETY IS A POSITION AND NOT A STOCK, which is the one difference that matters here: the track
    stops at twelve, so what a Devotion turn pays is not the sum of what its sources promise. The
    name is still the stock's -- a player reads "4 piety" -- and what the marker actually did is
    asked of the move itself. See `_payout` in pilgrim/io/board/duty.py.
    """
    return _PAYOUT_RESOURCES.get(resolution)


def produce_resource_for_resolution(resolution: TurnResolutionType) -> str | None:
    """Which stock a produce resolution fills, or None for anything that is not one of the two."""
    if resolution not in _PRODUCE_RESOLUTIONS:
        return None
    return _PAYOUT_RESOURCES.get(resolution)


def apply_produce_resolution(
    player_state: PlayerState,
    *,
    resolution: TurnResolutionType,
    duty_value: int,
    silver_cost: int,
) -> tuple[PlayerState, tuple[int, int, int]]:
    """Apply produce_wheat or produce_stone resolution with minority silver cost."""
    resource = produce_resource_for_resolution(resolution)
    if resource is None:
        raise ValueError(f"Unsupported produce resolution: {resolution.value}")
    stone_delta = duty_value if resource == "stone" else 0
    wheat_delta = duty_value if resource == "wheat" else 0

    silver_delta = -silver_cost
    new_resources = player_state.resources.add(
        stone=stone_delta,
        silver=silver_delta,
        wheat=wheat_delta,
    )
    new_player_state = PlayerState(
        resources=new_resources,
        workforce=player_state.workforce,
        piety=player_state.piety,
        alms_position=player_state.alms_position,
        victory_points=player_state.victory_points,
        special_activities=player_state.special_activities,
        player_board_slots=player_state.player_board_slots,
    )
    return new_player_state, (stone_delta, silver_delta, wheat_delta)


def apply_duty_effect(
    player_state: PlayerState,
    *,
    effect: DutyEffect,
    duty_value: int,
    silver_cost: int,
    piety_config: PietyConfig,
) -> tuple[PlayerState, tuple[int, int, int], int, int]:
    """
    Apply a placeholder duty effect.

    Returns:
        (
            new_player_state,
            (stone_delta, silver_delta, wheat_delta),
            old_piety_position,
            new_piety_position,
        )
    """
    stone_delta = 0
    silver_delta = -silver_cost
    wheat_delta = 0
    old_piety_position = player_state.piety
    new_piety_position = old_piety_position

    if effect is DutyEffect.PRODUCE:
        wheat_delta = duty_value
    elif effect is DutyEffect.CLERICAL_DEVOTION:
        new_piety_position = move_piety(old_piety_position, duty_value, piety_config)
    elif effect is DutyEffect.CLERICAL_SILVERSMITH:
        silver_delta += duty_value

    new_resources = player_state.resources.add(
        stone=stone_delta,
        silver=silver_delta,
        wheat=wheat_delta,
    )
    new_player_state = PlayerState(
        resources=new_resources,
        workforce=player_state.workforce,
        piety=new_piety_position,
        alms_position=player_state.alms_position,
        victory_points=player_state.victory_points,
        special_activities=player_state.special_activities,
        player_board_slots=player_state.player_board_slots,
    )
    return (
        new_player_state,
        (stone_delta, silver_delta, wheat_delta),
        old_piety_position,
        new_piety_position,
    )
