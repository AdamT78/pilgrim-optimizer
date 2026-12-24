"""Alms track helpers for movement, rewards, and season-end resolution."""

from __future__ import annotations

from dataclasses import dataclass, replace

from pilgrim.model.config import AlmsConfig
from pilgrim.model.enums import EventType, PlayerId
from pilgrim.model.events import GameEvent, make_event_details
from pilgrim.model.resources import Resources
from pilgrim.model.state import GameState, PlayerState
from pilgrim.model.workforce import CommittedAcolytes


@dataclass(frozen=True, slots=True)
class AlmsPayment:
    """Resource payment used when resolving a Give Alms action."""

    silver: int = 0
    wheat: int = 0

    def __post_init__(self) -> None:
        if self.silver < 0 or self.wheat < 0:
            raise ValueError("Alms payment values cannot be negative.")

    @property
    def total(self) -> int:
        return self.silver + self.wheat


@dataclass(frozen=True, slots=True)
class AlmsThresholdOutcome:
    """Outcome for one crossed Alms threshold row.

    A ROW PUT TO THE PLAYER IS ONE OF THESE TOO, with `pending` set and `moved` false, so that the
    rows of one movement stay in the order they were crossed. Kept as separate lists first, and the
    log read row 6's reward before row 4's question in a move that crossed 4 and then 6 -- which is
    the wrong story about the same turn.
    """

    threshold: int
    reward_key: str
    moved: bool
    description: str
    pending: bool = False


@dataclass(frozen=True, slots=True)
class GiveAlmsResolution:
    """Resolved Give Alms payload used by transition logic."""

    player_state: PlayerState
    resource_delta: tuple[int, int, int]
    old_position: int
    new_position: int
    threshold_outcomes: tuple[AlmsThresholdOutcome, ...]
    # THE ROWS STILL TO BE ANSWERED, which is not the same as the rows that did nothing. A row
    # here has somebody to move and the player has not yet said whether to move them.
    pending_rows: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class DonateBuildingAlmsResolution:
    """Resolved Alms movement payload for give_alms_donate_building."""

    player_state: PlayerState
    old_position: int
    new_position: int
    threshold_outcomes: tuple[AlmsThresholdOutcome, ...]
    pending_rows: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class AlmsSeasonEndResult:
    """Result of season-end Alms reward and track reset."""

    state: GameState
    winner: PlayerId
    moved_to_alms_table: bool
    events: tuple[GameEvent, ...]


@dataclass(frozen=True, slots=True)
class _AlmsLeaderSelection:
    winner: PlayerId
    tie_break: str
    winning_alms_position: int
    winning_piety: int


def clamp_alms_position(position: int, config: AlmsConfig, *, ceiling: int | None = None) -> int:
    """Clamp an Alms row to the configured track range, or to a ceiling given for this move.

    THE CEILING IS NOT THE TRACK'S. The track ends at max_position and every row on it holds any
    number of discs; the "1st" space above it holds one, and whether a particular player may
    reach it depends on whether anybody is already standing there. That is a question about the
    whole table rather than about one player, so it is answered by alms_position_ceiling, which
    has the state, and handed in here.

    WITH NO CEILING THIS IS WHAT IT ALWAYS WAS, which is why every existing caller is unchanged:
    the default is the track, and a player who is not being offered the final space cannot be
    moved onto it by arithmetic.
    """
    limit = config.max_position if ceiling is None else int(ceiling)
    if position < 0:
        return 0
    return min(position, limit)


def move_alms_position(
    old_position: int,
    amount: int,
    config: AlmsConfig,
    *,
    ceiling: int | None = None,
) -> int:
    """Advance Alms by amount, capped by the track's last row or by a ceiling for this move."""
    if amount < 0:
        raise ValueError("Alms movement amount cannot be negative.")
    return clamp_alms_position(old_position + amount, config, ceiling=ceiling)


def alms_first_place_holder(state: GameState, config: AlmsConfig) -> PlayerId | None:
    """Who stands on the "1st" space, or None while it is empty.

    ONE DISC AT MOST, WHICH IS THE WHOLE POINT OF THE SPACE, so two players standing there is
    not a tie to be broken but a broken invariant, and it is raised rather than resolved. A
    season end that quietly picked one of them would be the bug this function exists to prevent.
    """
    standing = tuple(
        PlayerId(index)
        for index in range(state.player_count)
        if state.player_state(PlayerId(index)).alms_position >= config.first_place_position
    )
    if len(standing) > 1:
        raise ValueError(
            "The Alms track's first-place space holds one disc, and %d players are on it: %s"
            % (len(standing), ", ".join(player.name.lower() for player in standing))
        )
    return standing[0] if standing else None


def alms_position_ceiling(state: GameState, player: PlayerId, config: AlmsConfig) -> int:
    """How far up the track this player may be moved right now.

    THE TRACK'S LAST ROW, OR ONE HIGHER WHILE THE "1st" SPACE IS FREE. A player already standing
    there keeps it -- movement that would take them past the top leaves them where they are
    rather than pushing them off -- and anybody else is held to the track below.
    """
    holder = alms_first_place_holder(state, config)
    if holder is None or holder == player:
        return config.first_place_position
    return config.max_position


def crossed_alms_thresholds(
    old_position: int,
    new_position: int,
    config: AlmsConfig,
) -> tuple[int, ...]:
    """Return threshold rows crossed during Alms movement."""
    if new_position < old_position:
        raise ValueError("Alms position cannot move backward in Give Alms.")
    crossed = [
        threshold
        for threshold, _ in config.threshold_rewards
        if old_position < threshold <= new_position
    ]
    return tuple(crossed)


def score_alms_table(acolytes_on_alms_table: int, config: AlmsConfig) -> int:
    """Return VP from committed Alms-table acolytes."""
    if acolytes_on_alms_table < 0:
        raise ValueError("Alms table acolytes cannot be negative.")
    return config.score(acolytes_on_alms_table)


_REWARD_NEEDS = {
    "village_to_abbey": "village",
    "abbey_to_city": "abbey",
    "village_to_city": "village",
}


def alms_threshold_reward_is_available(
    player: PlayerState,
    threshold: int,
    config: AlmsConfig,
) -> bool:
    """Is there anybody for this row's reward to move?

    ASKED IN ONE PLACE AND ANSWERED IN ONE PLACE. `apply_alms_threshold_reward` has always made
    this test on its way past -- a crossed row with an empty Village records "no village serf
    available" and moves nobody -- and now the question has a second caller, because a row the
    player may decline is only WORTH asking about when there is somebody to decline moving. Two
    copies of "is the Abbey empty" is how the two come to disagree.

    IT IS READ AT THE MOMENT OF ASKING AND NOT AT THE START OF THE TURN, which is the whole reason
    it takes a player state rather than a turn. Rows are crossed in ascending order, so a move that
    crosses rows 2 and 4 together fires row 2 first and lands a serf in the Abbey -- and that serf
    is then exactly what row 4 would carry on to the City. Judged from the Abbey as it stood before
    the turn, row 4 would look empty and the question would never be put.
    """
    reward_key = config.threshold_reward_for_row(threshold)
    if reward_key is None:
        return False
    needs = _REWARD_NEEDS.get(reward_key)
    if needs is None:
        raise ValueError(f"Unknown Alms threshold reward: {reward_key}")
    return getattr(player.workforce, needs) > 0


def apply_crossed_alms_thresholds(
    player: PlayerState,
    old_position: int,
    new_position: int,
    config: AlmsConfig,
) -> tuple[PlayerState, tuple[AlmsThresholdOutcome, ...], tuple[int, ...]]:
    """Fire every crossed row in ascending order, holding back the ones the player may decline.

    IN ORDER, AND THE ORDER IS LOAD-BEARING. A move crossing rows 2 and 4 fires row 2 first, which
    lands a serf in the Abbey -- and that serf is then what row 4 would carry on to the City. So
    whether row 4 is a question at all is decided HERE, with the player state as row 2 left it,
    and not from a list worked out before the move. Written the other way round first, and the
    question would never have been put in the ten corpus turns that cross both.

    A ROW WITH NOBODY TO MOVE IS NOT A QUESTION. It is a row that did nothing, and it is recorded
    as one in `threshold_outcomes` exactly as it always was -- "crossed row 4; no abbey acolyte
    available". Twenty of the corpus's twenty-five row-4 crossings are that, so asking about them
    would be putting a question with one answer to a player twenty times out of twenty-five.

    Returns the player, the rows that took effect, and the rows still to be answered.
    """
    outcomes: list[AlmsThresholdOutcome] = []
    pending: list[int] = []
    for threshold in crossed_alms_thresholds(old_position, new_position, config):
        if config.row_is_the_players_to_decline(threshold) and (
            alms_threshold_reward_is_available(player, threshold, config)
        ):
            pending.append(threshold)
            outcomes.append(
                AlmsThresholdOutcome(
                    threshold=threshold,
                    reward_key=config.threshold_reward_for_row(threshold) or "",
                    moved=False,
                    description=f"reached row {threshold}; waiting on the player",
                    pending=True,
                )
            )
            continue
        player, outcome = apply_alms_threshold_reward(player, threshold, config)
        outcomes.append(outcome)
    return player, tuple(outcomes), tuple(pending)


def apply_alms_threshold_reward(
    player: PlayerState,
    threshold: int,
    config: AlmsConfig,
) -> tuple[PlayerState, AlmsThresholdOutcome]:
    """Apply one configured threshold reward to one player state."""
    reward_key = config.threshold_reward_for_row(threshold)
    if reward_key is None:
        raise ValueError(f"No Alms threshold reward configured for row {threshold}.")

    workforce = player.workforce
    moved = False
    description: str

    if reward_key == "village_to_abbey":
        if workforce.village > 0:
            workforce = replace(
                workforce,
                village=workforce.village - 1,
                abbey=workforce.abbey + 1,
            )
            moved = True
            description = "crossed row 2; moved 1 worker village -> abbey"
        else:
            description = "crossed row 2; no village serf available"
    elif reward_key == "abbey_to_city":
        if workforce.abbey > 0:
            city_mancala = list(workforce.mancala)
            city_mancala[0] += 1
            workforce = replace(
                workforce,
                mancala=tuple(city_mancala),
                abbey=workforce.abbey - 1,
            )
            moved = True
            description = "crossed row 4; moved 1 acolyte abbey -> city"
        else:
            description = "crossed row 4; no abbey acolyte available"
    elif reward_key == "village_to_city":
        if workforce.village > 0:
            city_mancala = list(workforce.mancala)
            city_mancala[0] += 1
            workforce = replace(
                workforce,
                mancala=tuple(city_mancala),
                village=workforce.village - 1,
            )
            moved = True
            description = "crossed row 6; moved 1 worker village -> city"
        else:
            description = "crossed row 6; no village serf available"
    else:
        raise ValueError(f"Unknown Alms threshold reward: {reward_key}")

    return (
        replace(player, workforce=workforce),
        AlmsThresholdOutcome(
            threshold=threshold,
            reward_key=reward_key,
            moved=moved,
            description=description,
        ),
    )


def resolve_give_alms(
    player: PlayerState,
    *,
    duty_value: int,
    payment: AlmsPayment,
    minority_silver_cost: int,
    config: AlmsConfig,
    ceiling: int | None = None,
) -> GiveAlmsResolution:
    """Resolve Give Alms where duty value is a payment ceiling and movement tracks paid total."""
    if duty_value <= 0:
        raise ValueError("Give Alms requires a positive duty value.")
    if minority_silver_cost < 0:
        raise ValueError("Minority silver cost cannot be negative.")
    if payment.total <= 0:
        raise ValueError("Alms payment amount must be at least 1.")
    if payment.total > duty_value:
        raise ValueError("Alms payment amount cannot exceed duty value.")

    silver_after_cost = player.resources.silver - minority_silver_cost
    if silver_after_cost < payment.silver:
        raise ValueError("Insufficient silver for minority cost plus Alms payment.")
    if player.resources.wheat < payment.wheat:
        raise ValueError("Insufficient wheat for Alms payment.")

    old_position = clamp_alms_position(player.alms_position, config, ceiling=ceiling)
    new_position = move_alms_position(old_position, payment.total, config, ceiling=ceiling)
    total_silver_cost = minority_silver_cost + payment.silver

    resources = Resources(
        stone=player.resources.stone,
        silver=player.resources.silver - total_silver_cost,
        wheat=player.resources.wheat - payment.wheat,
    )
    updated_player = replace(
        player,
        resources=resources,
        alms_position=new_position,
    )

    updated_player, outcomes, pending_rows = apply_crossed_alms_thresholds(
        updated_player, old_position, new_position, config
    )

    return GiveAlmsResolution(
        player_state=updated_player,
        resource_delta=(0, -total_silver_cost, -payment.wheat),
        old_position=old_position,
        new_position=new_position,
        threshold_outcomes=outcomes,
        pending_rows=pending_rows,
    )


def resolve_donate_building_alms(
    player: PlayerState,
    *,
    config: AlmsConfig,
    ceiling: int | None = None,
) -> DonateBuildingAlmsResolution:
    """Resolve deterministic +1 Alms movement for give_alms_donate_building."""
    old_position = clamp_alms_position(player.alms_position, config, ceiling=ceiling)
    new_position = move_alms_position(old_position, 1, config, ceiling=ceiling)
    updated_player = replace(player, alms_position=new_position)

    updated_player, outcomes, pending_rows = apply_crossed_alms_thresholds(
        updated_player, old_position, new_position, config
    )

    return DonateBuildingAlmsResolution(
        player_state=updated_player,
        old_position=old_position,
        new_position=new_position,
        threshold_outcomes=outcomes,
        pending_rows=pending_rows,
    )


def resolve_alms_season_end(
    state: GameState,
    config: AlmsConfig,
    *,
    actor: PlayerId | None = None,
    action_id: str = "alms:season_end",
    round_number: int | None = None,
    season_site_index: int | None = None,
) -> AlmsSeasonEndResult:
    """
    Resolve season-end Alms reward with deterministic tie-breakers.

    REACHING THE "1st" SPACE SETTLES THE SEASON AND IS NOT A TIE-BREAK. Only one disc fits
    there, so if anybody is standing on it there is nothing to compare: that player has the
    season's alms outcome, whatever anybody else's position or piety. `tie_break` names how the
    leader was decided rather than asserting that a tie occurred, and this is one of its values.

    Tie-break model for this milestone, applied only when the "1st" space is empty:
    1) highest Alms position
    2) highest piety position
    3) earliest in current turn order (start player first)
    """
    leader = _determine_alms_leader(state, config)
    winner = leader.winner
    event_actor = winner if actor is None else actor
    effective_round = state.round_number if round_number is None else round_number
    updated_state = state
    events: list[GameEvent] = []
    winner_state_before = updated_state.player_state(winner)

    moved_to_alms_table = False
    if winner_state_before.workforce.abbey > 0:
        committed = winner_state_before.workforce.committed
        workforce = replace(
            winner_state_before.workforce,
            abbey=winner_state_before.workforce.abbey - 1,
            committed=CommittedAcolytes(
                roads=committed.roads,
                shrines=committed.shrines,
                market_ports=committed.market_ports,
                pilgrimage_sites=committed.pilgrimage_sites,
                alms_table=committed.alms_table + 1,
            ),
        )
        updated_state = updated_state.with_player_state(
            winner,
            replace(winner_state_before, workforce=workforce),
        )
        moved_to_alms_table = True

    details: dict[str, str | int | bool] = {
        "winner": winner.name.lower(),
        "winning_alms_position": leader.winning_alms_position,
        "winning_piety": leader.winning_piety,
        "tie_break": leader.tie_break,
        "round": effective_round,
    }
    if season_site_index is not None:
        details["season_site"] = season_site_index
    events.append(
        GameEvent(
            event_type=EventType.ALMS_SEASON_END,
            actor=event_actor,
            action_id=action_id,
            details=make_event_details(**details),
        )
    )

    winner_state_after_reward = updated_state.player_state(winner)
    alms_table_after = winner_state_after_reward.workforce.committed.alms_table
    end_game_vp = score_alms_table(alms_table_after, config)
    reward_details: dict[str, str | int | bool] = {
        "winner": winner.name.lower(),
        "moved": moved_to_alms_table,
    }
    if moved_to_alms_table:
        reward_details.update(
            {
                "from_pool": "abbey",
                "to_pool": "alms_table",
                "alms_table_acolytes": alms_table_after,
                "end_game_vp": end_game_vp,
            }
        )
    else:
        reward_details["forfeited"] = True
        reward_details["reason"] = "no_abbey_acolyte"
    events.append(
        GameEvent(
            event_type=EventType.ALMS_SEASON_REWARD,
            actor=event_actor,
            action_id=action_id,
            details=make_event_details(**reward_details),
        )
    )

    # WHERE EVERY DISC STOOD BEFORE THIS, READ BEFORE THE CLEARING RATHER THAN AFTER IT.
    #
    # A POSITION CANNOT BE ASKED. The clearing is part of the same action as the season end, so a
    # board is handed a track already at zero and the row each seat stood on survives in no state
    # it can reach -- the same reason MERCHANT_ADVANCE names the tile he set out from. A board
    # retelling a round end has to hold the discs where they were until it reaches the step that
    # cleared them, and without this it would be inventing them.
    #
    # IN SEAT ORDER AND AS ONE STRING, because a detail value is a string, an int or a bool. The
    # same spelling DUMMY_ACOLYTE_MOVE's `before_positions` uses, for the same reason.
    stood_on = [
        updated_state.player_state(PlayerId(index)).alms_position
        for index in range(state.player_count)
    ]

    for player_id in (PlayerId(index) for index in range(state.player_count)):
        player_state = updated_state.player_state(player_id)
        if player_state.alms_position != 0:
            updated_state = updated_state.with_player_state(
                player_id,
                replace(player_state, alms_position=0),
            )

    events.append(
        GameEvent(
            event_type=EventType.ALMS_RESET,
            actor=event_actor,
            action_id=action_id,
            details=make_event_details(
                reset_to=0,
                from_positions=", ".join(str(one) for one in stood_on),
            ),
        )
    )

    return AlmsSeasonEndResult(
        state=updated_state,
        winner=winner,
        moved_to_alms_table=moved_to_alms_table,
        events=tuple(events),
    )


def _determine_alms_leader(state: GameState, config: AlmsConfig) -> _AlmsLeaderSelection:
    players = tuple(PlayerId(index) for index in range(state.player_count))
    # ---- THE "1st" SPACE FIRST, AND BEFORE ANY CLAMPING, WHICH IS WHY IT IS FIRST. Every
    # comparison below runs positions through clamp_alms_position, and the track ends at
    # max_position -- so a disc on the space above would be clamped down onto the last row and
    # compared like any other, which is exactly the silent wrong answer this short-circuit
    # exists to prevent.
    first_place = alms_first_place_holder(state, config)
    if first_place is not None:
        return _AlmsLeaderSelection(
            winner=first_place,
            tie_break="reached_first_place",
            winning_alms_position=state.player_state(first_place).alms_position,
            winning_piety=state.player_state(first_place).piety,
        )
    highest_alms = max(
        clamp_alms_position(state.player_state(player).alms_position, config) for player in players
    )
    alms_tied = tuple(
        player
        for player in players
        if clamp_alms_position(state.player_state(player).alms_position, config) == highest_alms
    )
    if len(alms_tied) == 1:
        winner = alms_tied[0]
        return _AlmsLeaderSelection(
            winner=winner,
            tie_break="highest_alms_position",
            winning_alms_position=highest_alms,
            winning_piety=state.player_state(winner).piety,
        )

    highest_piety = max(state.player_state(player).piety for player in alms_tied)
    piety_tied = tuple(
        player for player in alms_tied if state.player_state(player).piety == highest_piety
    )
    if len(piety_tied) == 1:
        winner = piety_tied[0]
        return _AlmsLeaderSelection(
            winner=winner,
            tie_break="higher_piety",
            winning_alms_position=highest_alms,
            winning_piety=highest_piety,
        )

    turn_order = _current_turn_order_from_start_player(
        start_player=_start_player_for_turn_order(state),
        player_count=state.player_count,
    )
    winner = next(player for player in turn_order if player in piety_tied)
    return _AlmsLeaderSelection(
        winner=winner,
        tie_break="turn_order",
        winning_alms_position=highest_alms,
        winning_piety=highest_piety,
    )


def _current_turn_order_from_start_player(
    *,
    start_player: PlayerId,
    player_count: int,
) -> tuple[PlayerId, ...]:
    return tuple(
        PlayerId((int(start_player) + offset) % player_count) for offset in range(player_count)
    )


def _start_player_for_turn_order(state: GameState) -> PlayerId:
    """The current round's start player, required for clockwise tie-breaks.

    This is not optional here: if nobody has chosen who began the round, there is no turn order to
    break a tie by. Raising is deliberate and better than guessing.
    """
    if state.start_player is None:
        raise ValueError("Alms season-end tie-break requires a chosen start player.")
    return state.start_player
