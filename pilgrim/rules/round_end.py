"""Round-end phase helpers for excess, trade-route income, and start player."""

from __future__ import annotations

from dataclasses import dataclass, replace

from pilgrim.model.config import GameConfig
from pilgrim.model.enums import EventType, PlayerId, RoundEndStep, TurnPhase
from pilgrim.model.events import GameEvent, make_event_details
from pilgrim.model.resources import Resources
from pilgrim.model.state import GameState
from pilgrim.rules.buildings import (
    BuildingAbilitySource,
    apply_building_hire_payment,
    building_ability_source,
    building_live_round,
)
from pilgrim.rules.merchant import CORNUCOPIA_COUNTER, trade_route_income_resource
from pilgrim.rules.validation import TransitionValidationError

EXCESS_RESOURCE_CAP = 6
_BUILDING_CONFESSION_BOX = "confession_box"
#: How much piety a Confession Box lends for the marker, and nothing else. It is public because
#: the board has to print it: a seat that used one shows "(+2)" beside its piety while the marker
#: is being decided, and a 2 written on the page would be the rules' number spelled a second time
#: somewhere nothing checks.
CONFESSION_BOX_PIETY_BONUS = 2


def apply_excess_resource_caps(
    state: GameState,
    *,
    actor: PlayerId,
    action_id: str,
) -> tuple[GameState, tuple[GameEvent, ...]]:
    """Cap stone and wheat to 6 for each player at round end."""
    updated_state = state
    events: list[GameEvent] = []

    for player_id in _real_players(state):
        player_state = updated_state.player_state(player_id)
        resource_updates = _resource_cap_updates(player_state.resources)
        if not resource_updates:
            continue

        stone_after = (
            resource_updates["stone"][1]
            if "stone" in resource_updates
            else player_state.resources.stone
        )
        wheat_after = (
            resource_updates["wheat"][1]
            if "wheat" in resource_updates
            else player_state.resources.wheat
        )
        new_resources = Resources(
            stone=stone_after,
            silver=player_state.resources.silver,
            wheat=wheat_after,
        )
        updated_state = updated_state.with_player_state(
            player_id,
            replace(player_state, resources=new_resources),
        )
        details: dict[str, str | int | bool] = {"player": player_id.name.lower()}
        if "stone" in resource_updates:
            stone_before, stone_after = resource_updates["stone"]
            details["stone_before"] = stone_before
            details["stone_after"] = stone_after
        if "wheat" in resource_updates:
            wheat_before, wheat_after = resource_updates["wheat"]
            details["wheat_before"] = wheat_before
            details["wheat_after"] = wheat_after
        events.append(
            GameEvent(
                event_type=EventType.EXCESS_RESOURCE_CAP,
                actor=actor,
                action_id=action_id,
                details=make_event_details(**details),
            )
        )
    return updated_state, tuple(events)


def resolve_trade_route_income(
    state: GameState,
    *,
    config: GameConfig,
    actor: PlayerId,
    action_id: str,
) -> tuple[GameState, tuple[GameEvent, ...]]:
    """Apply post-merchant trade-route income in the Merchant's current resource."""
    resource = trade_route_income_resource(state, config)
    if resource is None:
        return state, ()

    if resource == CORNUCOPIA_COUNTER:
        # A cornucopia here would need each player to choose what their routes pay in, and that
        # choice deliberately does not exist: every trade_routes_count is 0 until map tile
        # placement lands, so there is nothing to choose about and no income to pay. Adding a
        # per-player round-end prompt now would be a phase built for no one. When trade routes
        # arrive, this is where the choice goes.
        #
        # Hiring makes the same choice and does have it, because hiring happens on a turn where
        # one player is acting and can be asked. This is round end, where every player would have
        # to answer at once.
        return state, (
            GameEvent(
                event_type=EventType.TRADE_ROUTE_INCOME_SKIPPED,
                actor=actor,
                action_id=action_id,
                details=make_event_details(reason="cornucopia_income_choice_not_implemented"),
            ),
        )

    next_state = state
    events: list[GameEvent] = []
    for player_id in _real_players(state):
        player_state = next_state.player_state(player_id)
        trade_routes_count = player_state.trade_routes_count
        if trade_routes_count <= 0:
            continue
        if resource == "wheat":
            next_resources = player_state.resources.add(wheat=trade_routes_count)
        elif resource == "silver":
            next_resources = player_state.resources.add(silver=trade_routes_count)
        elif resource == "stone":
            next_resources = player_state.resources.add(stone=trade_routes_count)
        else:
            raise ValueError(f"Unknown trade-route income resource: {resource}.")
        next_state = next_state.with_player_state(
            player_id,
            replace(player_state, resources=next_resources),
        )
        events.append(
            GameEvent(
                event_type=EventType.TRADE_ROUTE_INCOME,
                actor=actor,
                action_id=action_id,
                details=make_event_details(
                    player=player_id.name.lower(),
                    resource=resource,
                    amount=trade_routes_count,
                    trade_routes=trade_routes_count,
                ),
            )
        )
    return next_state, tuple(events)


#: A step the pipeline runs and which changes the game.
RUNS = "runs"
#: A step the pipeline runs that can change nothing yet, because its input is always empty until
#: a part of the game nobody has built arrives. The code is right and does nothing.
INERT = "inert"
#: A step whose rule IS written, and which the pipeline never calls. Not the same as unbuilt, and
#: worth telling apart: what is missing is one line, not a rule. No step is this today -- the
#: neutral groups' season move was, for as long as it took somebody to read the table against the
#: rulebook and ask -- and the word stays because the distinction is what the table is for.
UNWIRED = "unwired"
_STATUSES = (RUNS, INERT, UNWIRED)


@dataclass(frozen=True)
class RoundEndStepSpec:
    """One step of the round end: what it is, whether it happens, and whether it stops.

    `status` IS THREE THINGS AND NOT TWO, which a boolean hid. A step can be doing its job; it
    can be running and incapable of changing anything, because what it reads is always empty
    until a deferred part of the game lands; or its rule can be written and nothing can call it.
    Those are three different pieces of work for whoever picks this up, and "built: False" said
    the same word to the last two.

    `waiting_on` is required of anything that is not RUNS. A step that is not doing its job and
    does not say why is the shape of thing somebody deletes as dead code.

    `pauses` says the step hands the table back and waits for an answer. Only two do, and
    everything else in a round end runs start to finish inside the action that triggered it.
    """

    step: RoundEndStep
    status: str
    pauses: bool
    says: str
    waiting_on: str = ""

    def __post_init__(self) -> None:
        if self.status not in _STATUSES:
            raise ValueError(f"{self.step.value} has status {self.status!r}, not one of "
                             f"{', '.join(_STATUSES)}")
        if self.status != RUNS and not self.waiting_on:
            raise ValueError(f"{self.step.value} is {self.status} and does not say what for")
        if self.status != RUNS and self.pauses:
            raise ValueError(f"{self.step.value} is {self.status} and claims to pause, which is "
                             "a promise about behaviour nothing makes good on")


#: THE ROUND END, IN ORDER, AS DATA. What walks it today is `_resolve_round_end_phases` in
#: pilgrim/rules/transition.py, which names each of these at the step that does it; a guard holds
#: the two together, so a step added here and not there is a failure rather than a silence.
#:
#: ORDER IS THE POINT OF THE TABLE. A list of steps nobody can put in sequence answers none of the
#: questions anybody asks of a round end -- does the Merchant move before the income it pays, does
#: a season end score before the marker -- and those are exactly the questions that got written
#: into a document and then drifted from the code.
ROUND_END_SEQUENCE: tuple[RoundEndStepSpec, ...] = (
    RoundEndStepSpec(
        RoundEndStep.EXCESS_CAP, status=RUNS, pauses=False,
        says="stone and wheat above six are reduced to six, for every real player"),
    RoundEndStepSpec(
        RoundEndStep.ROUND_ADVANCE, status=RUNS, pauses=False,
        says="the round number goes up, which the Ship marker's position is how we count"),
    RoundEndStepSpec(
        RoundEndStep.ALMS_SEASON_END, status=RUNS, pauses=False,
        says="on a pilgrimage round, the Alms leader scores and every marker returns to row 0"),
    RoundEndStepSpec(
        RoundEndStep.DUMMY_SEASON_MOVE, status=RUNS, pauses=False,
        says="the two neutral groups move at a season end: the rearmost acolyte of each group "
             "leaps its own file and lands on the next tile that group does not hold, asking "
             "nothing about the other group or about the players' own acolytes"),
    RoundEndStepSpec(
        RoundEndStep.MERCHANT_ADVANCE, status=RUNS, pauses=False,
        says="the Merchant moves one tile clockwise, once a round and not once a turn"),
    RoundEndStepSpec(
        RoundEndStep.TRADE_ROUTE_INCOME, status=INERT, pauses=False,
        says="every player with trade routes takes the Merchant's new resource, which is why "
             "this follows the move rather than preceding it",
        waiting_on="the map. A trade route is built on it, and resolve_trade_route_income says "
                   "so itself -- every trade_routes_count is 0 until map tile placement lands, "
                   "so the step runs every round and pays nobody. The cornucopia case is the "
                   "visible edge of it: paying in a wildcard would need a per-player choice at "
                   "round end, and that choice is deliberately not built for a step with no "
                   "income to choose about"),
    RoundEndStepSpec(
        RoundEndStep.CONFESSION_BOXES, status=RUNS, pauses=True,
        says="each player who can reach a Confession Box decides whether to spend on two piety "
             "they do not keep, in the turn order the round was played in"),
    RoundEndStepSpec(
        RoundEndStep.FIRST_PLAYER_MARKER, status=RUNS, pauses=False,
        says="the marker goes to the highest effective piety; a tie walks clockwise from the "
             "seat the round was played from, which is where the marker sits on the table"),
    RoundEndStepSpec(
        RoundEndStep.START_PLAYER_SELECTION, status=RUNS, pauses=True,
        says="whoever won the marker names who begins the next round, and may name anyone"),
)


def round_end_step(step: RoundEndStep) -> RoundEndStepSpec:
    """One step's entry, by name. Raises rather than returning None: every member has one."""
    for spec in ROUND_END_SEQUENCE:
        if spec.step is step:
            return spec
    raise KeyError(f"{step} is not in ROUND_END_SEQUENCE")


def start_player_confession_order(state: GameState) -> tuple[PlayerId, ...]:
    """Turn order for the Confession Box phase: clockwise from the round's OWN start player.

    "Turn order" has two readings once a round end is underway, and they name different seats. The
    one meant here is the order the round that just finished was PLAYED in -- clockwise from
    `state.start_player`, which at this moment still names the seat that round began from, because
    nothing has chosen a new one yet and nothing may until the marker is awarded.

    The other reading -- clockwise from whoever begins the round to come -- is not available and
    could not be: the boxes are asked BEFORE the marker, and who begins next is decided after it by
    a player the boxes are still choosing. Ordering by it would need the answer to the question the
    phase exists to ask.
    """
    current_start = _require_start_player(
        state,
        context="Confession Box turn order requires the round's chosen start player.",
    )
    return tuple(
        PlayerId((int(current_start) + offset) % state.player_count)
        for offset in range(state.player_count)
    )


def confession_box_source_for(
    state: GameState,
    config: GameConfig,
    *,
    player: PlayerId,
) -> BuildingAbilitySource | None:
    """How this player could reach a Confession Box right now, or None if they cannot.

    None is the answer that keeps a player out of the phase entirely. It covers all of: the box is
    not in this game, it is donated, nobody has it live yet, and -- the one that changes as the
    phase runs -- they cannot afford the hire, because an earlier player in the same phase may have
    just spent the resource on hiring it themselves.
    """
    source = building_ability_source(
        state,
        config,
        acting_player=player,
        building_key=_BUILDING_CONFESSION_BOX,
    )
    if not source.usable:
        return None
    if not _confession_box_source_is_live_for_start_player_phase(state, source):
        return None
    if source.source_type == "own_active":
        return source
    try:
        apply_building_hire_payment(state, acting_player=player, source=source)
    except ValueError:
        return None
    return source


def begin_start_player_confession(
    state: GameState,
    *,
    config: GameConfig,
) -> GameState | None:
    """Hand the table to the first player with a box to decide about, or say there is nobody.

    None means the phase does not happen: not one player at the table can reach a Confession Box,
    so there is nothing to ask and nothing an answer could change. The caller awards the marker
    directly, which is what every round did before this phase existed.
    """
    pending = start_player_confession_order(state)
    return _advance_start_player_confession(
        state.with_start_player_confession_progress(pending=pending, used=()),
        config=config,
    )


def _advance_start_player_confession(
    state: GameState,
    *,
    config: GameConfig,
) -> GameState | None:
    """Walk the pending list to the next player who actually has something to decide.

    Players with no reachable box are skipped rather than asked and shown one option, and they are
    skipped HERE rather than when the phase begins, because affordability moves during the phase:
    a hire paid by an earlier player can take the last coin off a later one, and asking somebody
    to choose between declining and declining is not a decision.
    """
    pending = state.start_player_confession_pending
    for index, player in enumerate(pending):
        if confession_box_source_for(state, config, player=player) is None:
            continue
        return replace(
            state,
            phase=TurnPhase.START_PLAYER_CONFESSION,
            active_player=player,
            start_player_confession_pending=pending[index:],
        )
    return None


def apply_start_player_confession_box(
    state: GameState,
    *,
    config: GameConfig,
    use: bool,
    source_label: str | None,
    actor: PlayerId,
    action_id: str,
) -> tuple[GameState, tuple[GameEvent, ...], bool]:
    """One player's answer, applied. The third value says whether anybody is still to be asked.

    A use is PAID FOR HERE rather than banked until the marker is counted. The player has decided
    and the resource has left them, and holding the payment back would let a later player in the
    same phase see money that is already spent -- which is exactly the affordability the skip above
    depends on being current.
    """
    source = confession_box_source_for(state, config, player=actor)
    if source is None:
        raise TransitionValidationError(
            f"Confession Box is unavailable for {actor.name.lower()} in current state."
        )

    events: list[GameEvent] = []
    next_state = state
    if use:
        expected_source = _confession_box_source_label_for_ability_source(source)
        if source_label != expected_source:
            raise TransitionValidationError(
                "Confession Box source selection is invalid for "
                f"{actor.name.lower()}: expected {expected_source}, got {source_label}."
            )
        if source.source_type != "own_active":
            try:
                next_state, hire_payment = apply_building_hire_payment(
                    next_state,
                    acting_player=actor,
                    source=source,
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc
            events.append(
                GameEvent(
                    event_type=EventType.BUILDING_HIRED,
                    actor=actor,
                    action_id=action_id,
                    details=make_event_details(
                        building_id=_BUILDING_CONFESSION_BOX,
                        building_name=config.buildings.name_for_id(_BUILDING_CONFESSION_BOX),
                        source=expected_source,
                        payee=hire_payment.payee,
                        resource=hire_payment.resource or "none",
                        amount=hire_payment.amount,
                    ),
                )
            )
        base_piety = next_state.player_state(actor).piety
        events.append(
            GameEvent(
                event_type=EventType.CONFESSION_BOX_BONUS,
                actor=actor,
                action_id=action_id,
                details=make_event_details(
                    player=actor.name.lower(),
                    source=expected_source,
                    base_piety=base_piety,
                    temporary_bonus=CONFESSION_BOX_PIETY_BONUS,
                    effective_piety=base_piety + CONFESSION_BOX_PIETY_BONUS,
                ),
            )
        )
        used = (*next_state.start_player_confession_used, actor)
    else:
        if source_label is not None:
            raise TransitionValidationError("Declining the Confession Box cannot name a source.")
        events.append(
            GameEvent(
                event_type=EventType.CONFESSION_BOX_DECLINED,
                actor=actor,
                action_id=action_id,
                details=make_event_details(player=actor.name.lower()),
            )
        )
        used = next_state.start_player_confession_used

    next_state = next_state.with_start_player_confession_progress(
        pending=next_state.start_player_confession_pending[1:],
        used=used,
    )
    advanced = _advance_start_player_confession(next_state, config=config)
    if advanced is None:
        return next_state, tuple(events), False
    return advanced, tuple(events), True


def award_first_player_marker(
    state: GameState,
    *,
    config: GameConfig,
    actor: PlayerId,
    action_id: str,
) -> tuple[GameState, tuple[GameEvent, ...], PlayerId]:
    """Give the First Player marker to the highest effective piety, and say who has it.

    This decides who DECIDES, and stops there. Who actually begins the next round is that player's
    to say, and they may say anyone, so nothing here may write `start_player`: doing so is what the
    placeholder did, and it is why the marker used to mean nothing.

    Effective piety is real piety plus two for each seat in `start_player_confession_used`, and
    those two are added HERE and stored nowhere. Real piety is not touched, at this round end or
    any later one -- the bonus exists for the length of this comparison and then is gone.

    Ties walk clockwise from the CURRENT start player, which is why this runs before anything sets
    a new one -- the seat the walk starts from is the one the round was played from.
    """
    players = _real_players(state)
    current_start = _require_start_player(
        state,
        context="First Player marker tie-break requires the round's chosen start player.",
    )
    bonus_players = set(state.start_player_confession_used)
    confession_bonus_players = tuple(player for player in players if player in bonus_players)
    events: list[GameEvent] = []

    def effective_piety(player_id: PlayerId) -> int:
        bonus = CONFESSION_BOX_PIETY_BONUS if player_id in bonus_players else 0
        return state.player_state(player_id).piety + bonus

    effective_piety_by_player = {player: effective_piety(player) for player in players}
    highest_effective_piety = max(effective_piety_by_player.values())
    tied = tuple(
        player for player in players if effective_piety_by_player[player] == highest_effective_piety
    )
    tie_break_applied = len(tied) > 1
    if not tie_break_applied:
        deciding_player = tied[0]
        runner_up_effective_piety = max(
            effective_piety_by_player[player]
            for player in players
            if player != deciding_player
        )
        runner_up_players = tuple(
            player
            for player in players
            if player != deciding_player
            and effective_piety_by_player[player] == runner_up_effective_piety
        )
    else:
        deciding_player = _clockwise_tie_break(
            tied_players=tied,
            current_start=current_start,
            player_count=state.player_count,
        )
        runner_up_effective_piety = highest_effective_piety
        runner_up_players = tuple(player for player in tied if player != deciding_player)
        events.append(
            GameEvent(
                event_type=EventType.START_PLAYER_TIE_BREAK,
                actor=actor,
                action_id=action_id,
                details=make_event_details(
                    tied_players=",".join(player.name.lower() for player in tied),
                    current_start_player=current_start.name.lower(),
                    deciding_player=deciding_player.name.lower(),
                    highest_effective_piety=highest_effective_piety,
                    confession_bonus_players=",".join(
                        player.name.lower() for player in confession_bonus_players
                    ),
                ),
            )
        )

    # Three writes, and only two of them are about right now. `first_player_marker` is the durable
    # one: it says who holds the marker for the round that follows, and nothing before the next
    # round end takes it off them. `active_player` says who acts, which at this instant is the same
    # player only because the thing being waited for is their choice.
    #
    # `start_player` is deliberately left alone: it still names the seat the round just played
    # from, which is what the next tie-break will walk from, and it is not replaced until somebody
    # chooses.
    #
    # The Confession Box tallies are cleared in the same breath they are last read. They were about
    # this award and no other, and the next round end builds its own.
    # WHO DECIDES IS NOT WHO HOLDS THE MARKER, and this used to write both.
    #
    # The marker belongs to the player who GOES FIRST: it is placed in front of whoever
    # begins the round, play runs clockwise from them, and that is the whole of what it
    # says. Winning the choice is a different thing that happens to the same table -- the
    # highest effective piety, or the first tied player clockwise away from the holder --
    # and the winner may well name somebody else, at which point they have chosen a first
    # player and are not one.
    #
    # SO THE MARKER DOES NOT MOVE HERE. It stays with the outgoing start player, who is the
    # last player to have actually gone first, until a new one is named -- and then it goes
    # to them, in apply_start_player_selection. `active_player` is what carries the decider,
    # which is what being asked a question has always meant on this state.
    next_state = replace(
        state,
        phase=TurnPhase.START_PLAYER_SELECTION,
        active_player=deciding_player,
        start_player_confession_pending=(),
        start_player_confession_used=(),
    )
    events.append(
        GameEvent(
            event_type=EventType.START_PLAYER_MARKER,
            actor=actor,
            action_id=action_id,
            details=make_event_details(
                highest_effective_piety=highest_effective_piety,
                deciding_player=deciding_player.name.lower(),
                current_start_player=current_start.name.lower(),
                tie_break_applied=tie_break_applied,
                runner_up_effective_piety=runner_up_effective_piety,
                runner_up_players=",".join(player.name.lower() for player in runner_up_players),
                confession_bonus_players=",".join(
                    player.name.lower() for player in confession_bonus_players
                ),
            ),
        )
    )
    return next_state, tuple(events), deciding_player


def choosable_start_players(state: GameState) -> tuple[PlayerId, ...]:
    """Everyone the marker holder may name, which is everyone.

    Including the holder. That is not an extra option bolted on beside the others -- it falls out
    of "may be anyone", and writing it as a case would be inventing a rule to then have to keep.
    """
    return _real_players(state)


def apply_start_player_selection(
    state: GameState,
    *,
    chosen_start_player: PlayerId,
    actor: PlayerId,
    action_id: str,
    next_phase: TurnPhase,
) -> tuple[GameState, tuple[GameEvent, ...]]:
    """Set who begins, hand the table to them, and put the marker in front of them.

    THREE WRITES, AND THEY AGREE HERE WITHOUT BEING ONE FACT. `start_player` is the seat the
    round is played from and the seat a future tie-break walks from; `active_player` is who
    moves now; `first_player_marker` is the thing on the table that says who went first.
    All three name the chosen player at this moment, and they come apart at different
    moments later in the round -- `active_player` on the very next turn, and the marker not
    until somebody else is named a round later.

    THE MARKER USED TO STAY BEHIND, AND THAT WAS THE WRONG RULE. It was written to the
    DECIDER at the award and left there, so a player who won the choice and handed the round
    to somebody else kept the marker through a round they did not begin -- and the player
    who actually went first had nothing in front of them. Reported from the board as the
    marker not moving to the player who was chosen.

    AND IT MOVES HERE RATHER THAN AT THE AWARD, so that it is never on a seat that has not
    gone first. Between the award and this call the old round is over and nobody has been
    named yet; the marker waits with the outgoing start player, who is the last player the
    table actually began with.
    """
    if chosen_start_player not in choosable_start_players(state):
        raise TransitionValidationError(
            f"Chosen start player is not a real player: {chosen_start_player!r}."
        )
    next_state = replace(
        state,
        start_player=chosen_start_player,
        active_player=chosen_start_player,
        first_player_marker=chosen_start_player,
        phase=next_phase,
    )
    return next_state, (
        GameEvent(
            event_type=EventType.START_PLAYER_SELECTION,
            actor=actor,
            action_id=action_id,
            # Two names and no flag saying whether they match. A `chose_self` boolean beside them
            # is the same fact a third time, and its only reader was a shorter wording for the
            # self-selection case -- the wording that made a self-selection and a dropped name
            # indistinguishable. Anyone who needs the answer compares the two names.
            details=make_event_details(
                deciding_player=actor.name.lower(),
                selected_start_player=chosen_start_player.name.lower(),
            ),
        ),
    )


def _resource_cap_updates(resources: Resources) -> dict[str, tuple[int, int]]:
    updates: dict[str, tuple[int, int]] = {}
    if resources.stone > EXCESS_RESOURCE_CAP:
        updates["stone"] = (resources.stone, EXCESS_RESOURCE_CAP)
    if resources.wheat > EXCESS_RESOURCE_CAP:
        updates["wheat"] = (resources.wheat, EXCESS_RESOURCE_CAP)
    return updates


def _real_players(state: GameState) -> tuple[PlayerId, ...]:
    return tuple(PlayerId(index) for index in range(state.player_count))


def _confession_box_source_label_for_ability_source(source: BuildingAbilitySource) -> str:
    if source.source_type == "own_active":
        return "own_active"
    if source.source_type == "live_market_hire":
        return "market"
    if source.source_type == "opponent_active_hire":
        if source.owner is None:
            raise TransitionValidationError(
                "Confession Box opponent-hire source is missing owner label."
            )
        return source.owner
    raise TransitionValidationError(
        f"Confession Box source cannot be used from {source.source_type}."
    )


def _round_the_confession_boxes_belong_to(state: GameState) -> int:
    """The round the Confession Box phase is part of: the one that has just been played.

    ROUND_ADVANCE sits ABOVE CONFESSION_BOXES in ROUND_END_SEQUENCE, so by the time the boxes are
    asked `state.round_number` already names the round to come. Asking liveness of that number
    hands the phase a building that has not arrived yet: a box live from round 3 was offered at
    the end of round 2, because the end of round 2 runs under round 3's clock.

    A round end belongs to the round it closes, and so do the buildings it may reach. That is the
    same rule the board draws by -- a building arriving next round stays grey until that round
    starts -- stated here for the one round-end step that asks a player about a building.

    The subtraction is the only way to say it: nothing in the position records which round just
    ended, and the phase is reached from two directions (the step that opens it and every answer
    that walks it on), so a number carried in from the caller would have to be carried twice.
    """
    return max(1, state.round_number - 1)


def _confession_box_source_is_live_for_start_player_phase(
    state: GameState,
    source: BuildingAbilitySource,
) -> bool:
    """Whether the box this source reaches was standing in the round that just ended.

    EVERY SOURCE IS ASKED, the market included. This used to let `live_market_hire` through
    unexamined on the grounds that `building_ability_source` had already refused a market building
    that was not live -- true, but it refused it against the round to come, which is exactly the
    round that is wrong here.
    """
    live_round = building_live_round(state, _BUILDING_CONFESSION_BOX)
    if live_round is None:
        return True
    return _round_the_confession_boxes_belong_to(state) >= live_round


def _clockwise_tie_break(
    *,
    tied_players: tuple[PlayerId, ...],
    current_start: PlayerId,
    player_count: int,
) -> PlayerId:
    candidate_order = tuple(
        PlayerId((int(current_start) + offset) % player_count)
        for offset in range(1, player_count + 1)
    )
    for player in candidate_order:
        if player in tied_players:
            return player
    raise ValueError("No tied player found during start-player tie-break.")


def _require_start_player(state: GameState, *, context: str) -> PlayerId:
    """The chosen start player, which some round-end steps cannot proceed without."""
    if state.start_player is None:
        raise TransitionValidationError(context)
    return state.start_player
