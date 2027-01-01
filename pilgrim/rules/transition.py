"""State transitions and legal action generation for Ruleset A."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from itertools import combinations_with_replacement

from pilgrim.model.actions import (
    AllocationMove,
    AlmsThresholdStep,
    BuildingActivationStep,
    BuildingConversionStep,
    BuildingRelocationStep,
    EndTurnAction,
    FullTurnAction,
    GameAction,
    OblateAction,
    SetupSowAction,
    StartPlayerConfessionBoxAction,
    StartPlayerSelectionAction,
    TurnStep,
    action_id,
    readable_route,
)
from pilgrim.model.config import GameConfig
from pilgrim.model.enums import DutyStrength, EventType, PlayerId, TurnPhase, TurnResolutionType
from pilgrim.model.events import GameEvent, make_event_details
from pilgrim.model.special_activities import SPECIAL_ACTIVITY_IDS
from pilgrim.model.state import GameState, PlayerState, TurnProgress
from pilgrim.rules.alms import (
    AlmsPayment,
    alms_position_ceiling,
    apply_alms_threshold_reward,
    resolve_alms_season_end,
    resolve_donate_building_alms,
    resolve_give_alms,
)
from pilgrim.rules.shortage import (
    apply_oblate,
    seat_is_short,
)
from pilgrim.rules.buildings import (
    EFFECT_AT_END_OF_TURN_BUILDING_IDS as _EFFECT_AT_END_OF_TURN_BUILDING_IDS,
    EFFECT_AT_START_OF_TURN_BUILDING_IDS,
    BUILDING_BANK as _BUILDING_BANK,
    BUILDING_CUSTOMS_HOUSE as _BUILDING_CUSTOMS_HOUSE,
    BUILDING_GUILD as _BUILDING_GUILD,
    BUILDING_PULPIT as _BUILDING_PULPIT,
    BUILDING_SCRIPTORIUM as _BUILDING_SCRIPTORIUM,
    BUILDING_WAGON_YARD as _BUILDING_WAGON_YARD,
    HIRE_WINDOW_BUILDING_IDS,
    HIRE_WINDOW_END_OF_TURN,
    HIRED_MODIFIER_BUILDING_IDS as _HIRED_MODIFIER_BUILDING_IDS,
    NOT_HIRED_AT_ALL as _NOT_HIRED_AT_ALL,
    RELOCATION_BUILDING_IDS as _RELOCATION_BUILDING_IDS,
    ROUTE_BUILDING_CLOISTERS as _ROUTE_BUILDING_CLOISTERS,
    ROUTE_BUILDING_KOGGE as _ROUTE_BUILDING_KOGGE,
    TRADE_BUILDING_IDS as _TRADE_BUILDING_IDS,
    BuildingAbilitySource,
    BuildingHirePayment,
    BuildingHireTurnContext,
    apply_building_hire_payment,
    building_ability_source,
    building_live_round,
    can_hire_building_this_turn,
    construct_building_from_market,
    donate_active_building,
    has_available_player_board_slot,
    is_building_live,
    mill_actual_wheat_cost,
    record_hired_building_this_turn,
    used_player_board_slots,
    validate_building_state,
    validate_hire_sequence_for_turn,
)
from pilgrim.rules.dummy import move_dummy_acolytes_end_of_season
from pilgrim.rules.duties import (
    DUTY_NO_BUILDING_TO_DONATE,
    DUTY_NO_FREE_SLOT,
    DUTY_NOBODY_TO_RELOCATE,
    DUTY_NOT_ENOUGH_STONE,
    DUTY_NOTHING_IN_MARKET,
    DUTY_NOTHING_TO_GIVE,
    DUTY_OUTNUMBERED_LEAVES_TOO_LITTLE,
    DUTY_OUTNUMBERED_NO_SILVER,
    DUTY_VALUE_TOO_LOW,
    action_options_for_duty_category,
    apply_duty_effect,
    apply_produce_resolution,
    duty_strength,
    duty_value_and_silver_cost,
    effect_for_resolution,
)
from pilgrim.rules.mancala import generate_routes, occupied_positions, sow_vector
from pilgrim.rules.merchant import (
    CORNUCOPIA_COUNTER,
    CORNUCOPIA_HIRE_RESOURCES,
    advance_merchant_position,
    current_merchant_duty,
    current_merchant_resource,
    merchant_position_name,
)
from pilgrim.rules.ordination import (
    ORDINATION_ABBEY_EMPTY,
    ORDINATION_DUTY_VALUE_SPENT,
    ORDINATION_MISSION,
    ORDINATION_NO_WHEAT,
    ORDINATION_ORDAIN,
    ORDINATION_STEP_TYPES,
    ORDINATION_VILLAGE_EMPTY,
    ORDINATION_WHEAT_SPENT,
    apply_ordination_step,
    legal_ordination_step_sequences,
)
from pilgrim.rules.piety import score_piety
from pilgrim.rules.round_end import (
    apply_excess_resource_caps,
    apply_start_player_confession_box,
    apply_start_player_selection,
    award_first_player_marker,
    begin_start_player_confession,
    choosable_start_players,
    confession_box_source_for,
    resolve_trade_route_income,
    start_player_confession_order,
)
from pilgrim.rules.ship import advance_ship_position
from pilgrim.rules.sow_routes import (
    cloisters_actual_placements_after_omission,
    cloisters_route_variants,
    combined_kogge_cloisters_route_variants,
    kogge_cloisters_candidate_placements,
    kogge_sow_routes,
    normal_sow_routes,
    one_spelling_per_outcome,
    valid_cloisters_omissions,
)
from pilgrim.rules.sow_routes import (
    is_legal_route_with_cloisters_skip as _is_legal_route_with_cloisters_skip,
)
from pilgrim.rules.sow_routes import (
    is_legal_route_with_kogge_and_cloisters_skip as _is_legal_route_with_kogge_and_cloisters_skip,
)
from pilgrim.rules.sow_routes import (
    route_requires_kogge as _route_requires_kogge_for_origin_route,
)
from pilgrim.rules.sow_routes import (
    sow_vector_with_optional_city_kogge as _sow_vector_with_optional_city_kogge,
)
from pilgrim.rules.special_activities import (
    AllocationOutcome,
    allocation_outcome,
    alms_house_duty_value_bonus_capacity,
    apply_allocation_move_with_capacity,
    clerical_devotion_bonus,
    clerical_silversmith_bonus,
    legal_allocation_moves,
    produce_stone_mason_bonus,
    produce_wheat_fields_bonus,
    road_engineer_construct_extra_roads_bonus,
    road_engineer_duty_value_bonus_hook,
    special_activity_capacity,
    special_activity_count,
)
from pilgrim.rules.timing import (
    advance_timing,
    resolve_round_end,
    resolve_season_end,
)
from pilgrim.rules.tithe import (
    TITHE_GAIN,
    TITHE_RESOURCES,
    tithe_resources_for_position,
)
from pilgrim.rules.payment import BANK_REPLACED_RESOURCES, Price, price, ways_to_pay
from pilgrim.rules.validation import (
    TransitionValidationError,
    ensure_acolyte_conservation,
    ensure_affordable_minority,
    ensure_dummy_acolyte_conservation,
    ensure_non_negative_resources,
    ensure_phase,
    ensure_route_length_matches,
    ensure_selected_duty_has_acolyte,
    ensure_valid_dummy_state,
    ensure_valid_setup_state,
    ensure_valid_special_activities_state,
    ensure_valid_start_player_confession_state,
    ensure_valid_timing,
)


@dataclass(frozen=True, slots=True)
class TransitionResult:
    """Transition output containing next state and event records."""

    state: GameState
    events: tuple[GameEvent, ...]


@dataclass(frozen=True, slots=True)
class TaxationMajorityUnlock:
    """One other Duty tile that makes a Taxation step-II resource available.

    The relation values are the engine's settled post-sowing counts.  The server may turn them
    into an explanation, but must not re-run the majority comparison to make one.
    """

    duty_position: int
    duty_category: str
    resources: tuple[str, ...]
    majority_reason: str
    player_acolytes: int
    effective_player_acolytes: int
    competing_acolytes: int


@dataclass(frozen=True, slots=True)
class DutyValueReading:
    """The duty strength and value one offered turn settles on before its resolution runs.

    Duty value follows from strength alone -- 2 on a majority, 1 on a parity, 1 and a silver on a
    minority -- and strength is read after the sow.  The screen may name these numbers, but must
    not re-derive them from acolyte counts: the engine owns the comparison.

    AND THE COUNTS THE COMPARISON WAS MADE FROM, BECAUSE ONE OF THEM IS NOT ON THE BOARD.  A
    Scriptorium owner's occupied tile counts one higher than the acolytes standing on it, and
    that acolyte is not a piece -- the engine adds it to a number and puts nothing down.  A
    screen reading the pieces therefore cannot tell a tile the building raised from one it did
    not, and a player with the building cannot see what it is doing for them.  So the settled
    counts are published beside the strength: what is standing there, what it counted as, and
    what the best of the others counted as.  The names are the ones
    `TaxationMajorityUnlock` already uses for the same three facts about a different tile.

    THEY ARE FOR DRAWING AND NOT FOR DECIDING.  `effective_player_acolytes` against
    `competing_acolytes` is NOT the strength: Taxation asks the Customs House first and a
    majority can be the building's with the counts unchanged.  The strength is the strength,
    and these are what it was read from.
    """

    duty_position: int
    duty_category: str
    strength: DutyStrength
    duty_value: int
    silver_cost: int
    player_acolytes: int
    effective_player_acolytes: int
    competing_acolytes: int


@dataclass(frozen=True, slots=True)
class _SowRouteOption:
    """One legal sow-route option with optional route-modifier metadata."""

    route: tuple[int, ...]
    # Enumeration spends a route hire only in this private branch state.  The action it produces
    # still records the source and payment and does not move stock until Confirm applies it.
    state: GameState
    building_id: str | None = None
    source: BuildingAbilitySource | None = None
    secondary_building_id: str | None = None
    secondary_source: BuildingAbilitySource | None = None
    omitted_location: int | None = None


@dataclass(frozen=True, slots=True)
class _ResolvedCloistersRoute:
    """Validated Cloisters sow-route modifier directive from one action."""

    source: BuildingAbilitySource
    omitted_location: int


@dataclass(frozen=True, slots=True)
class _BuildingConversionOption:
    """Pre-sow conversion variant for one legal building conversion use."""

    state: GameState
    building_id: str
    source: BuildingAbilitySource
    direction: str
    amount: int
    bank_replaced_resource: str | None = None


@dataclass(frozen=True, slots=True)
class _ResolvedGrainStoreConversion:
    """Validated pre-sow building conversion directive from one action."""

    building_id: str
    source: BuildingAbilitySource
    direction: str
    amount: int
    bank_replaced_resource: str | None = None


@dataclass(frozen=True, slots=True)
class _OrdinationHand:
    """One hand an ordination may be taken from: the position its hire left, and what is in it.

    AN ORDINATION IS PAID FROM WHAT THE SEAT HOLDS ONCE ITS HIRE IS PAID. There are three hands to
    ask about: the seat as it stands, the seat that hired the Infirmary on this turn, and the seat
    that hired the Mill -- and a hire may be settled several ways, by its fee, by the Wagon Yard
    or in the Bank's silver, so the two hired hands are one each per way.

    IT USED TO BE A SEED WITH A STOCK AND NO POSITION BEHIND IT, and that is where four faults
    lived. The hire, the Wagon Yard and the Bank were put together by hand: the Bank was asked
    about the position before the hire, so a fee paid in its silver left it free to pay the duty
    as well; a hire the Wagon Yard had freed was refused the Bank by name; and only the seat that
    hired nothing had its silver counted towards the steps it could reach. A hand carries the
    state the hire left, and everything that follows is asked of that -- which is what a
    committed step has always done.

    `spans` is which lengths this hand may be asked for: the plain one up to the duty value, and
    the Infirmary's extra step beyond it. A hired Infirmary buys nothing but that extra step, so
    its hand carries the bonus span alone.
    """

    state: GameState
    mill: bool
    spans: tuple[int, ...]
    hired_building_id: str | None = None
    hired: BuildingAbilitySource | None = None


@dataclass(frozen=True, slots=True)
class _HirePaymentOption:
    """One way of paying for one hire: the resource, and the source resolved to expect it.

    On a plain Merchant resource there is one option; on the cornucopia there is one option per
    affordable resource the payer may choose between.

    `source` is the hire source with `hire_resource` resolved to `resource`, so affordability
    checks and payment keep reading it the way they already do.

    A HIRE THE WAGON YARD SETTLES AND ONE PAID IN THE BANK'S SILVER ARE NOT OPTIONS HERE. They are
    two more of the states `_hire_payment_states` hands back, each with what it spent recorded.
    """

    resource: str | None
    source: BuildingAbilitySource
    chosen: bool = False


@dataclass(frozen=True, slots=True)
class _ResolvedBankPayment:
    """Validated Bank payment substitution directive from one action."""

    building_id: str
    source: BuildingAbilitySource
    replaced_resource: str
    silver_amount: int


@dataclass(frozen=True, slots=True)
class _ScriptoriumEffectiveAcolyteOption:
    """Pre-sow state plus relation-context metadata for one Scriptorium use."""

    state: GameState
    building_id: str
    source: BuildingAbilitySource


@dataclass(frozen=True, slots=True)
class _ResolvedScriptoriumEffectiveAcolyte:
    """Validated pre-sow Scriptorium effective-acolyte modifier directive."""

    building_id: str
    source: BuildingAbilitySource


@dataclass(frozen=True, slots=True)
class _CustomsHouseTaxationOption:
    """Pre-sow state plus Taxation-majority context for one Customs House use."""

    state: GameState
    building_id: str
    source: BuildingAbilitySource


@dataclass(frozen=True, slots=True)
class _ResolvedCustomsHouseTaxation:
    """Validated pre-sow Customs House Taxation-majority override directive."""

    building_id: str
    source: BuildingAbilitySource


@dataclass(frozen=True, slots=True)
class _ResolvedWagonYardFreeHire:
    """Validated Wagon Yard free-hire directive for one target building/source."""

    enabler_building_id: str
    target_building_id: str
    target_source: str


@dataclass(frozen=True, slots=True)
class _ResolvedEndTurnRelocation:
    """Validated end-turn Library relocation directive from one committed step."""

    building_id: str
    source: BuildingAbilitySource
    from_position: int
    to_position: int | None
    to_pool: str


@dataclass(frozen=True, slots=True)
class _DutyRelationModifierContext:
    """Per-action context for virtual duty-relation count modifiers."""

    acting_player: PlayerId
    uses_scriptorium: bool = False
    uses_customs_house: bool = False


_TAXATION_RESOURCE_TYPES: tuple[str, ...] = ("stone", "silver", "wheat")
_CONSTRUCT_PLAN_ROAD = "road"
_CONSTRUCT_PLAN_EXTRA_ROAD = "road_engineer_extra_road"
_CONSTRUCT_ROAD_SCAFFOLD_TEXT = "construct road part requires spatial road system"
_LIBRARY_ABBEY_TARGET = "abbey"
_BUILDING_GRAIN_STORE = "grain_store"
_GRAIN_STORE_BUY_WHEAT = "buy_wheat"
_GRAIN_STORE_SELL_WHEAT = "sell_wheat"
_BUILDING_INDULGENCES = "indulgences"
_INDULGENCES_BUY_PIETY = "buy_piety"
_INDULGENCES_SELL_PIETY = "sell_piety"
_BUILDING_STONE_YARD = "stone_yard"
_STONE_YARD_BUY_STONE = "buy_stone"
_STONE_YARD_SELL_STONE = "sell_stone"
_BUILDING_BREWERY = "brewery"
_BREWERY_SELL_WHEAT_FOR_SILVER = "sell_wheat_for_silver"
_BANK_REPLACED_RESOURCES: tuple[str, ...] = BANK_REPLACED_RESOURCES
_BANK_PAYMENT_SUBSTITUTION = "payment_substitution"
_RESOURCE_SILVER = "silver"
_RESOURCE_WHEAT = "wheat"
_RESOURCE_STONE = "stone"
# WHAT EACH BUILDING SELLS, AND WHAT ONE OF IT FETCHES IN SILVER. The Bank may hand over silver
# in the goods' place -- see `_sale_paid_in_the_banks_silver` -- and whether that is a trade at
# all is read off the second number. Indulgences is not here: selling piety spends piety and
# costs nothing, and the Bank pays what the game requires.
_SALE_BY_BUILDING: dict[str, tuple[str, str, int]] = {
    _BUILDING_GRAIN_STORE: (_GRAIN_STORE_SELL_WHEAT, _RESOURCE_WHEAT, 1),
    _BUILDING_STONE_YARD: (_STONE_YARD_SELL_STONE, _RESOURCE_STONE, 1),
    _BUILDING_BREWERY: (_BREWERY_SELL_WHEAT_FOR_SILVER, _RESOURCE_WHEAT, 2),
}
# The action id an enumeration-only hire event carries. A turn that is being enumerated has
# no committed step to name, and the only reader is `_the_banks_transaction_is_spent`, which
# asks what the turn has spent rather than which action spent it.
_ENUMERATION_HIRE_ACTION_ID = "enumeration:hire"
_BUILDING_CONFESSION_BOX = "confession_box"
CONFESSION_BOX_PIETY_BONUS = 2
_SIMPLE_BONUS_BUILDING_BY_ACTION: dict[TurnResolutionType, str] = {
    TurnResolutionType.PRODUCE_WHEAT: "well",
    TurnResolutionType.PRODUCE_STONE: "quarry",
    TurnResolutionType.CLERICAL_SILVERSMITH: "mint",
    TurnResolutionType.CLERICAL_DEVOTION: "chapel",
}
_HIRED_BUILDINGS_BY_ACTION: dict[TurnResolutionType, frozenset[str]] = {
    TurnResolutionType.PRODUCE_WHEAT: frozenset({"well"}),
    TurnResolutionType.PRODUCE_STONE: frozenset({"quarry"}),
    TurnResolutionType.CLERICAL_SILVERSMITH: frozenset({"mint"}),
    TurnResolutionType.CLERICAL_DEVOTION: frozenset({"chapel"}),
    TurnResolutionType.ALLOCATION: frozenset({"infirmary", "chapter_house"}),
    TurnResolutionType.GIVE_ALMS_PAID: frozenset({"mill"}),
    TurnResolutionType.ORDINATION: frozenset({"infirmary", "mill"}),
}

# THE BUILDINGS A TURN PUTS TO WORK WITHOUT A STEP OF THEIR OWN: the two that carry a sow and the
# seven that ride on a duty action. Read off the two lists that already say so.
#
# THESE WERE THE ONLY HIRES NOT PAID FOR WHEN THEY WERE MADE. A Guild, a conversion, a relocation
# and a modifier are all committed steps, so their fee leaves the seat's hand the moment the hire
# is taken. These nine were fields of the full turn, paid when the whole turn was sent -- at
# whatever the Merchant named by then, which is how a Kogge taken before a Guild came to be
# charged the price the Guild had moved him to. The designer's ruling, 28 December 2026: "you
# must pay for hire immediately, no delayed payment possible."
#
# SO EACH OF THEM IS ALSO A STEP NOW: see `_legal_hire_for_the_turn_steps`. The fields stay, for
# every recording and every player that spells a turn with them; a hire taken as a step simply
# leaves nothing for the fields to hire.
_BUILDINGS_HIRED_FOR_THE_TURN: frozenset[str] = frozenset(
    (_ROUTE_BUILDING_KOGGE, _ROUTE_BUILDING_CLOISTERS)
) | frozenset().union(*_HIRED_BUILDINGS_BY_ACTION.values())


def legal_actions(state: GameState, config: GameConfig) -> tuple[GameAction, ...]:
    """Generate deterministic full-turn actions for current phase."""
    if state.game_over:
        return ()
    if state.phase is TurnPhase.SETUP_SOW:
        return _legal_setup_sow_actions(state, config)
    if state.phase is TurnPhase.START_PLAYER_CONFESSION:
        return _legal_start_player_confession_actions(state, config)
    if state.phase is TurnPhase.START_PLAYER_SELECTION:
        return _legal_start_player_selection_actions(state)
    if state.phase is not TurnPhase.SOW:
        return ()
    if state.turn_progress.resolution_committed:
        # THE TURN CANNOT BE ENDED OVER AN UNANSWERED QUESTION. The Alms row is the player's to
        # decline, and declining is a press rather than a silence, so confirming the turn must not
        # be the way out of it -- see `unanswered_alms_rows`.
        if unanswered_alms_rows(state):
            return ()
        return (EndTurnAction(),)
    if seat_is_short(state.players[state.active_player]):
        return (OblateAction(),)
    return _legal_full_turn_actions(state, config)


def taxation_majority_unlocks_for_action(
    state: GameState,
    config: GameConfig,
    action: FullTurnAction,
) -> tuple[TaxationMajorityUnlock, ...]:
    """Explain the occupied other duties that unlock one Taxation step-II choice.

    This is the read-only counterpart of Taxation resolution.  It follows the same pre-sowing
    modifier and sowing path as application, then returns the already-decided majority facts for
    the server to describe.  It deliberately returns data rather than a sentence: the engine owns
    the comparison, while the server owns player-facing words.
    """
    if action.resolution is not TurnResolutionType.TAXATION:
        raise ValueError("Taxation majority explanations require a Taxation action.")

    sown = _sown_reading_for_action(state, config, action)
    return _taxation_majority_unlocks(
        sown.state_after_sow,
        config,
        player=sown.player,
        sowed_vector=sown.sowed_vector,
        selected_duty=action.selected_duty,
        relation_context=sown.relation_context,
    )


def duty_value_for_action(
    state: GameState,
    config: GameConfig,
    action: FullTurnAction,
) -> DutyValueReading:
    """Read the duty strength and value one offered turn would settle on.

    This is the read-only counterpart of the duty-value block inside resolution, and it shares
    that block rather than restating it: both reach the numbers through `_duty_value_reading`
    after the same pre-sowing modifier walk.  Strength is a property of the sow and not of the
    tile, so there is no answer before an origin and a route are known -- which is why this takes
    a whole action rather than a duty position.

    The reading stops where resolution starts.  Give Alms, Build Roads, ordination and allocation
    each raise their effective duty value inside their own branch, from a building hire or from
    the action's own step count, so those additions belong to the resolution that makes them and
    are deliberately absent here.
    """
    if action.resolution is TurnResolutionType.TITHE:
        raise ValueError("A tithe takes its counter without settling a duty value.")

    sown = _sown_reading_for_action(state, config, action)
    return _duty_value_reading(
        sown.state_after_sow,
        config,
        player=sown.player,
        selected_duty=action.selected_duty,
        resolution=action.resolution,
        sowed_vector=sown.sowed_vector,
        relation_context=sown.relation_context,
    )


def unanswered_alms_rows(state: GameState) -> tuple[int, ...]:
    """Which crossed Alms rows are still waiting on the player, read off the turn's own events.

    DERIVED AND NOT STORED, for the reason `TurnProgress.hired_buildings` gives at length. The
    resolution leaves an ALMS_THRESHOLD_PENDING behind for each row it held back, and the answer
    -- an ALMS_THRESHOLD_REWARD or an ALMS_THRESHOLD_DECLINED for the same row -- joins it in the
    same record. A row is outstanding while the first stands without the second, and the whole
    thing empties with the turn for free.

    IT IS ALSO WHY DECLINING NEEDED AN EVENT OF ITS OWN. Without one there would be nothing to
    pair the pending event with, so a declined row would read as unanswered forever and the turn
    could never be ended -- which is the same hole the Confession Box's declined event fills, for
    the same reason.
    """
    pending: list[int] = []
    answered: set[int] = set()
    for event in state.turn_progress.events:
        details = dict(event.details)
        row = int(details.get("threshold", -1))
        if event.event_type is EventType.ALMS_THRESHOLD_PENDING:
            pending.append(row)
        elif event.event_type in (
            EventType.ALMS_THRESHOLD_REWARD,
            EventType.ALMS_THRESHOLD_DECLINED,
        ):
            answered.add(row)
    return tuple(row for row in pending if row not in answered)


def turn_was_an_oblate(state: GameState) -> bool:
    """Was the turn in progress an Oblate? Read off the turn's own events, never stored.

    AN OBLATE ENDS THE TURN, and this is what makes that true for everything a turn can still
    offer. `turn_steps` is the single door to conversions, the Guild, the Pulpit, the modifier
    hires and both relocations, so one question at the top of it shuts all of them -- rather than
    the Library alone, which is the special case it would be tempting to write.

    DERIVED RATHER THAN STORED, for the reason `TurnProgress.hired_buildings` gives at length: a
    field beside `resolution_committed` would have to be set at every place a turn commits, and
    the next one added would be the one that forgot. The event is already in the turn's record and
    it empties with the turn for free.
    """
    return any(
        event.event_type is EventType.ACOLYTE_SHORTAGE for event in state.turn_progress.events
    )


def turn_steps(
    state: GameState,
    config: GameConfig,
    *,
    hires_for_the_turn: bool = False,
) -> tuple[TurnStep, ...]:
    """Return the committed building steps legal in the current state.

    Conversion options are derived from the same building ability and payment rules used by the
    action generator. The state carries the per-turn used-building set, so a building disappears
    after its first committed use while the other buildings remain available.

    AND, WHERE IT IS ASKED FOR, THE HIRES A WHOLE TURN CAN ALSO SPELL. The Kogge, the Cloisters
    and the seven buildings that ride on a duty action are hired two ways: as a field of the
    full turn, which is how a search or a recording takes them, and as a step of their own,
    paid when it is taken, which is how a player at a board does. A reader that enumerates whole
    turns has those hires already and is not offered them twice; a reader that plays press by
    press asks for them here. Both are accepted by `apply_turn_step` whoever asked.

    AND THE HIRE OF A BUILDING THAT TRADES, FOR THE SAME READER AND THE SAME REASON. A conversion
    from a hired source is one step that pays the fee and trades; asked for here, the hire is
    offered on its own as well, and the trade then comes from a building in hand. See
    `_legal_trade_building_hire_steps`.

    AND THE HIRE OF A BUILDING THAT MOVES AN ACOLYTE, LIKEWISE. A relocation from a hired source
    is one step that pays the fee and names the place; asked for here, the hire is offered on
    its own, and the move then comes from a building in hand. See
    `_legal_relocation_building_hire_steps`.
    """
    if state.game_over or state.phase is not TurnPhase.SOW:
        return ()
    if turn_was_an_oblate(state):
        return ()

    # A CROSSED ALMS ROW IS ASKED THE MOMENT THE DISC LANDS ON IT, AND IT IS ALL THAT IS ASKED.
    # The disc moves inside the duty action, so this is the player's very next decision -- and
    # while it stands, nothing else is offered and End Turn is withheld. A question that can be
    # walked away from, by using a building or by confirming the turn, is not being asked.
    outstanding = unanswered_alms_rows(state)
    if outstanding:
        return tuple(
            AlmsThresholdStep(threshold=row, take=take)
            for row in outstanding
            for take in (True, False)
        )

    options = _legal_building_conversion_options(state, config)
    conversions = tuple(
        BuildingConversionStep(
            building_id=option.building_id,
            source=_own_or_hired_building_source_label(option.source),
            direction=option.direction,
            amount=option.amount,
            hire_payment=_building_source_hire_payment(option.source),
            bank_replaced_resource=option.bank_replaced_resource,
        )
        for option in options
    )
    guild_steps = tuple(
        BuildingActivationStep(
            building_id=_BUILDING_GUILD,
            source=_own_or_hired_building_source_label(source),
            hire_payment=_building_source_hire_payment(source),
        )
        for source, _state_after_hire in _legal_guild_activation_sources(state, config)
    )
    pulpit_steps = _legal_pulpit_workforce_move_steps(state, config)
    modifier_hires = _legal_modifier_building_hire_steps(state, config)
    trade_hires = _legal_trade_building_hire_steps(state, config) if hires_for_the_turn else ()
    relocation_hires = (
        _legal_relocation_building_hire_steps(state, config) if hires_for_the_turn else ()
    )
    hires_for_the_turn = (
        _legal_hire_for_the_turn_steps(state, config) if hires_for_the_turn else ()
    )
    relocations = (
        _legal_library_relocation_steps(state, config)
        if state.turn_progress.resolution_committed
        else _legal_start_turn_relocation_steps(state, config)
    )
    candidates = (
        *conversions,
        *guild_steps,
        *pulpit_steps,
        *modifier_hires,
        *hires_for_the_turn,
        *trade_hires,
        *relocation_hires,
        *relocations,
    )
    used = state.turn_progress.used_buildings
    return tuple(step for step in candidates if step.building_id not in used)


def full_turn_actions(state: GameState, config: GameConfig) -> Iterator[GameAction]:
    """Lazily compose each reachable conversion-step sequence with legal full-turn actions."""

    visited: set[GameState] = set()
    yielded: set[GameAction] = set()

    def walk(current: GameState) -> Iterator[GameAction]:
        if current.turn_progress.resolution_committed:
            end_turn = EndTurnAction()
            if end_turn not in yielded:
                yielded.add(end_turn)
                yield end_turn
            return
        if current in visited:
            return
        visited.add(current)
        for action in legal_actions(current, config):
            if action in yielded:
                continue
            yielded.add(action)
            yield action
        for step in turn_steps(current, config):
            yield from walk(apply_turn_step(current, config, step))

    yield from walk(state)


def _legal_building_conversion_options(
    state: GameState,
    config: GameConfig,
) -> tuple[_BuildingConversionOption, ...]:
    """Collect the engine's per-building conversion derivations in their stable order."""
    generators = (
        _legal_grain_store_conversion_options,
        _legal_indulgences_conversion_options,
        _legal_stone_yard_conversion_options,
        _legal_brewery_conversion_options,
    )
    return tuple(option for generator in generators for option in generator(state, config))


def _apply_alms_threshold_step(
    state: GameState,
    config: GameConfig,
    step: AlmsThresholdStep,
) -> GameState:
    """Answer a crossed Alms row the player was asked about.

    BOTH ANSWERS LEAVE AN EVENT, which is what lets the question close. Taking it records the
    reward the way an automatic row always has; declining records a declined event, so the pending
    event has a partner and the row stops being outstanding. A row answered twice is refused,
    because the second press would be answering a question nobody is asking.

    THE AVAILABILITY IS RE-ASKED AT THE MOMENT IT IS APPLIED rather than trusted from when the
    question was put. `apply_alms_threshold_reward` has always made that test on its way past, so
    a row whose Acolyte somehow left the Abbey between the asking and the answering records "no
    abbey acolyte available" and moves nobody, instead of conjuring one.
    """
    if step.threshold not in unanswered_alms_rows(state):
        raise TransitionValidationError(
            f"Alms row {step.threshold} is not waiting on an answer this turn."
        )

    player = state.active_player
    player_state = state.players[player]
    events = list(state.turn_progress.events)
    reward_key = config.alms.threshold_reward_for_row(step.threshold) or ""

    if step.take:
        updated_player, outcome = apply_alms_threshold_reward(
            player_state, step.threshold, config.alms
        )
        events.append(
            GameEvent(
                event_type=EventType.ALMS_THRESHOLD_REWARD,
                actor=player,
                action_id=turn_step_id(step),
                details=make_event_details(
                    threshold=outcome.threshold,
                    reward=outcome.reward_key,
                    moved=outcome.moved,
                    description=outcome.description,
                ),
            )
        )
    else:
        updated_player = player_state
        events.append(
            GameEvent(
                event_type=EventType.ALMS_THRESHOLD_DECLINED,
                actor=player,
                action_id=turn_step_id(step),
                details=make_event_details(
                    threshold=step.threshold,
                    reward=reward_key,
                ),
            )
        )

    updated_state = state.with_player_state(player, updated_player)
    updated_state = replace(
        updated_state,
        turn_progress=replace(updated_state.turn_progress, events=tuple(events)),
    )
    _validate_transition_state(state, updated_state, config)
    return updated_state


def apply_turn_step(
    state: GameState,
    config: GameConfig,
    step: TurnStep,
) -> GameState:
    """Apply one committed building step without mutating the input state."""
    if state.game_over:
        raise TransitionValidationError("Cannot apply turn step: game is already over.")
    ensure_phase(state, expected=TurnPhase.SOW, action_name="Turn step")
    if isinstance(step, AlmsThresholdStep):
        return _apply_alms_threshold_step(state, config, step)
    if isinstance(step, BuildingActivationStep):
        return _apply_building_activation_step(state, config, step)
    if isinstance(step, BuildingRelocationStep):
        return _apply_building_relocation_step(state, config, step)
    if not isinstance(step, BuildingConversionStep):
        raise TypeError(f"Unsupported turn step type: {type(step)!r}")
    if step.building_id in state.turn_progress.used_buildings:
        raise TransitionValidationError(f"Building already used this turn: {step.building_id}.")

    conversion = _resolved_conversion_for_step(state, config, step)
    player = state.active_player
    next_state = state
    events = list(state.turn_progress.events)
    if conversion.source.free_hire_enabler is not None:
        events.append(
            _wagon_yard_free_hire_event(
                actor=player,
                action_id=turn_step_id(step),
                target_building_id=step.building_id,
                target_source=_hired_building_source_label(conversion.source),
                config=config,
            )
        )
    elif _is_hired_source(conversion.source):
        try:
            next_state, payment = apply_building_hire_payment(
                next_state,
                acting_player=player,
                source=conversion.source,
            )
        except ValueError as exc:
            raise TransitionValidationError(str(exc)) from exc
        events.append(
            _building_hired_event(
                source=conversion.source,
                payment=payment,
                actor=player,
                action_id=turn_step_id(step),
                config=config,
            )
        )
    transition_action_id = turn_step_id(step)
    if conversion.bank_replaced_resource is not None:
        # THE GOODS ARE PAID IN THE BANK'S SILVER AND THE SALE IS STILL THE SALE. Asked of the
        # position WITH THIS STEP'S OWN HIRE WRITTEN INTO IT, because a fee settled in the
        # Bank's silver has spent the one transaction this would be -- and that hire is so far
        # only in the list being built here. Asked of the state alone, one step paid its fee
        # and its wheat out of one Bank; the offers never spelled that step and the audit that
        # holds the two together found it accepted.
        banked_state = _sale_paid_in_the_banks_silver(
            replace(
                next_state,
                turn_progress=replace(next_state.turn_progress, events=tuple(events)),
            ),
            config,
            building_id=conversion.building_id,
            direction=conversion.direction,
            amount=conversion.amount,
            replaced_resource=conversion.bank_replaced_resource,
        )
        if banked_state is None:
            raise TransitionValidationError(
                f"The Bank cannot pay the {conversion.bank_replaced_resource} of this "
                f"{conversion.building_id} sale in silver."
            )
        silver_before = next_state.player_state(player).resources.silver
        conversion_delta = (
            0,
            banked_state.player_state(player).resources.silver - silver_before,
            0,
            0,
        )
        next_state = banked_state
        events.append(
            _bank_payment_bonus_event(
                actor=player,
                action_id=transition_action_id,
                replaced_resource=conversion.bank_replaced_resource,
                silver_amount=conversion.amount,
                paid_for=conversion.building_id,
            )
        )
    else:
        try:
            next_state, conversion_delta = _apply_grain_store_conversion_to_state(
                next_state,
                player=player,
                config=config,
                conversion=conversion,
            )
        except ValueError as exc:
            raise TransitionValidationError(str(exc)) from exc
    events.append(
        _grain_store_conversion_bonus_event(
            actor=player,
            action_id=transition_action_id,
            conversion=conversion,
        )
    )
    events.append(
        GameEvent(
            event_type=EventType.RESOURCE_DELTA,
            actor=player,
            action_id=transition_action_id,
            details=make_event_details(
                **(
                    {
                        "stone": conversion_delta[0],
                        "silver": conversion_delta[1],
                        "wheat": conversion_delta[2],
                    }
                    | ({"piety": conversion_delta[3]} if conversion_delta[3] != 0 else {})
                )
            ),
        )
    )
    progress = replace(
        next_state.turn_progress,
        used_buildings=next_state.turn_progress.used_buildings | _buildings_spent_by_step(step),
        # Conversion outcomes commute, so the state value must not remember which independent
        # conversion was committed first. Keep each step's events together, but canonicalise the
        # groups by their stable step id before storing them.
        events=tuple(sorted(events, key=lambda event: event.action_id)),
    )
    return replace(next_state, turn_progress=progress)


def _apply_building_activation_step(
    state: GameState,
    config: GameConfig,
    step: BuildingActivationStep,
) -> GameState:
    if step.building_id in state.turn_progress.used_buildings:
        raise TransitionValidationError(f"Building already used this turn: {step.building_id}.")
    if step.building_id not in (
        _BUILDING_GUILD,
        _BUILDING_PULPIT,
        *_HIRED_MODIFIER_BUILDING_IDS,
        *_BUILDINGS_HIRED_FOR_THE_TURN,
        *_TRADE_BUILDING_IDS,
        *_RELOCATION_BUILDING_IDS,
    ):
        raise TransitionValidationError(
            f"Unsupported parameterless building activation: {step.building_id}."
        )
    if step.building_id in _RELOCATION_BUILDING_IDS and (
        state.turn_progress.resolution_committed
        != (step.building_id in _EFFECT_AT_END_OF_TURN_BUILDING_IDS)
    ):
        # A HIRE AT THE END OF THE TURN ITS MOVE BELONGS TO, AND AT NO OTHER. The Dormitory and
        # the Inquisition move an acolyte before the turn is resolved and the Library after it;
        # a fee taken at the other end would pay for a move the turn can no longer make.
        raise TransitionValidationError(
            f"{step.building_id.title()} cannot be hired at this end of the turn."
        )
    if (
        step.building_id
        in (_BUILDING_PULPIT, *_HIRED_MODIFIER_BUILDING_IDS, *_BUILDINGS_HIRED_FOR_THE_TURN)
        and state.turn_progress.resolution_committed
        and step.building_id not in HIRE_WINDOW_BUILDING_IDS[HIRE_WINDOW_END_OF_TURN]
    ):
        # EXCEPT THE ONES THE END-OF-TURN WINDOW NAMES, which today is the Bank alone. A
        # modifier that boosts a duty action is meaningless once that action is resolved, and
        # that is what this refusal is for. The Bank boosts nothing: it pays, and a fee can be
        # owed after the action -- the Guild's and the Library's are. Refusing its hire here
        # would have made its own window a thing the engine printed and did not honour.
        raise TransitionValidationError(
            "Modifier-building hires are only available before resolution."
        )

    player = state.active_player
    source = _source_this_turn(
        state,
        config,
        acting_player=player,
        building_key=step.building_id,
    )
    source = _step_source_with_free_hire_honoured(state, config, step, source)
    free_with_wagon_yard = source.free_hire_enabler is not None
    if not free_with_wagon_yard and (
        not source.usable
        or (source.source_type != "own_active" and not _is_hired_source(source))
    ):
        raise TransitionValidationError(f"{step.building_id.title()} is unavailable in current state.")
    if (
        step.building_id
        in (
            *_HIRED_MODIFIER_BUILDING_IDS,
            *_BUILDINGS_HIRED_FOR_THE_TURN,
            *_TRADE_BUILDING_IDS,
            *_RELOCATION_BUILDING_IDS,
        )
        and not _is_hired_source(source)
    ):
        raise TransitionValidationError(
            f"{step.building_id.title()} activation hires require a hired building source."
        )
    expected_source = _own_or_hired_building_source_label(source)
    if step.source != expected_source:
        raise TransitionValidationError(
            f"{step.building_id.title()} activation source does not match resolved source: "
            f"expected {expected_source}."
        )

    next_state = state
    events = list(state.turn_progress.events)
    transition_action_id = turn_step_id(step)
    if free_with_wagon_yard:
        events.append(
            _wagon_yard_free_hire_event(
                actor=player,
                action_id=transition_action_id,
                target_building_id=step.building_id,
                target_source=_hired_building_source_label(source),
                config=config,
            )
        )
    elif _is_hired_source(source):
        if step.hire_payment not in CORNUCOPIA_HIRE_RESOURCES:
            raise TransitionValidationError(
                f"{step.building_id.title()} hire payment must name a concrete resource."
            )
        if source.hire_resource == CORNUCOPIA_COUNTER:
            source = replace(source, hire_resource=step.hire_payment, hire_resource_chosen=True)
        elif source.hire_resource != step.hire_payment:
            raise TransitionValidationError(
                f"{step.building_id.title()} hire payment does not match the Merchant's current counter."
            )
        try:
            next_state, payment = apply_building_hire_payment(
                next_state,
                acting_player=player,
                source=source,
            )
        except ValueError as exc:
            raise TransitionValidationError(str(exc)) from exc
        events.append(
            _building_hired_event(
                source=source,
                payment=payment,
                actor=player,
                action_id=transition_action_id,
                config=config,
            )
        )
    elif step.hire_payment is not None:
        raise TransitionValidationError(
            f"Own-active {step.building_id.title()} does not take a hire payment."
        )

    if step.building_id in _TRADE_BUILDING_IDS:
        # HIRED, AND NOT USED: the trade is still to be made, and `used_buildings` is where a
        # conversion says it has been. So this hire writes only what else it spent -- the Wagon
        # Yard, when that settled it -- and the building is in hand by the hire's own event;
        # see `_hired_by_a_step_this_turn`.
        hired = replace(
            next_state,
            turn_progress=replace(
                next_state.turn_progress,
                used_buildings=next_state.turn_progress.used_buildings
                | (_buildings_spent_by_step(step) - {step.building_id}),
                events=tuple(sorted(events, key=lambda event: event.action_id)),
            ),
        )
        # AND A HIRE THAT LEAVES NOTHING TO TRADE IS NOT ONE THE ENGINE TAKES. A conversion from
        # a hired source has only ever been offered where something could be converted once the
        # fee was paid; the hire on its own keeps that, so paying for a Brewery with the last
        # wheat is refused here as it was never offered there.
        if not _TRADE_OPTIONS_BY_BUILDING[step.building_id](hired, config):
            raise TransitionValidationError(
                f"{step.building_id.title()} would have nothing to trade once its hire is paid."
            )
        return hired

    if step.building_id in _RELOCATION_BUILDING_IDS:
        # HIRED, AND NOT USED, as a building that trades is: the move is still to be made, and
        # `used_buildings` is where a relocation says it has been. The building is in hand by
        # the hire's own event; see `_hired_by_a_step_this_turn`.
        hired = replace(
            next_state,
            turn_progress=replace(
                next_state.turn_progress,
                used_buildings=next_state.turn_progress.used_buildings
                | (_buildings_spent_by_step(step) - {step.building_id}),
                events=tuple(sorted(events, key=lambda event: event.action_id)),
            ),
        )
        # AND A HIRE THAT LEAVES NOBODY TO MOVE IS NOT ONE THE ENGINE TAKES. A relocation from a
        # hired source has only ever been offered where an acolyte could be moved once the fee
        # was paid -- somebody on a duty tile for the Dormitory, somebody in the City for the
        # other two -- and the hire on its own keeps that.
        if not _RELOCATIONS_BY_BUILDING[step.building_id](hired, config):
            raise TransitionValidationError(
                f"{step.building_id.title()} would have nobody to move once its hire is paid."
            )
        return hired

    if step.building_id in (*_HIRED_MODIFIER_BUILDING_IDS, *_BUILDINGS_HIRED_FOR_THE_TURN):
        return replace(
            next_state,
            turn_progress=replace(
                next_state.turn_progress,
                used_buildings=next_state.turn_progress.used_buildings | _buildings_spent_by_step(step),
                events=tuple(sorted(events, key=lambda event: event.action_id)),
            ),
        )

    if step.building_id == _BUILDING_PULPIT:
        try:
            next_state, workforce_event = _apply_pulpit_workforce_move_to_state(
                next_state,
                actor=player,
                action_id=transition_action_id,
            )
        except ValueError as exc:
            raise TransitionValidationError(str(exc)) from exc
        events.append(
            _pulpit_workforce_bonus_event(
                actor=player,
                action_id=transition_action_id,
            )
        )
        events.append(workforce_event)
        return replace(
            next_state,
            turn_progress=replace(
                next_state.turn_progress,
                used_buildings=next_state.turn_progress.used_buildings | _buildings_spent_by_step(step),
                events=tuple(sorted(events, key=lambda event: event.action_id)),
            ),
        )

    events.append(_guild_merchant_bonus_event(actor=player, action_id=transition_action_id))
    next_state, merchant_event = _apply_guild_merchant_advance_to_state(
        next_state,
        actor=player,
        action_id=transition_action_id,
        config=config,
    )
    events.append(merchant_event)
    return replace(
        next_state,
        turn_progress=replace(
            next_state.turn_progress,
            used_buildings=next_state.turn_progress.used_buildings | _buildings_spent_by_step(step),
            events=tuple(sorted(events, key=lambda event: event.action_id)),
        ),
    )


def _apply_building_relocation_step(
    state: GameState,
    config: GameConfig,
    step: BuildingRelocationStep,
) -> GameState:
    if step.building_id == "library":
        return _apply_library_relocation_step(state, config, step)
    if state.turn_progress.resolution_committed:
        raise TransitionValidationError(
            "Dormitory and Inquisition relocation steps are only available before resolution."
        )
    if step.building_id in state.turn_progress.used_buildings:
        raise TransitionValidationError(f"Building already used this turn: {step.building_id}.")
    if step.building_id not in EFFECT_AT_START_OF_TURN_BUILDING_IDS:
        raise TransitionValidationError(
            f"Unsupported building relocation step: {step.building_id}."
        )
    if not isinstance(step.selected_position, int):
        raise TransitionValidationError(
            "Dormitory and Inquisition relocation targets must be positions."
        )

    player = state.active_player
    source = _activatable_building_source(state, config, building_key=step.building_id)
    if source is None:
        raise TransitionValidationError(
            f"{step.building_id.title()} is unavailable in current state."
        )
    source = _step_source_with_free_hire_honoured(state, config, step, source)
    expected_source = _own_or_hired_building_source_label(source)
    if step.source != expected_source:
        raise TransitionValidationError(
            f"{step.building_id.title()} relocation source does not match resolved source: "
            f"expected {expected_source}."
        )

    transition_action_id = turn_step_id(step)
    next_state = state
    events = list(state.turn_progress.events)
    if source.free_hire_enabler is not None:
        events.append(
            _wagon_yard_free_hire_event(
                actor=player,
                action_id=transition_action_id,
                target_building_id=step.building_id,
                target_source=_hired_building_source_label(source),
                config=config,
            )
        )
    elif _is_hired_source(source):
        if step.hire_payment not in CORNUCOPIA_HIRE_RESOURCES:
            raise TransitionValidationError(
                f"{step.building_id.title()} hire payment must name a concrete resource."
            )
        if source.hire_resource == CORNUCOPIA_COUNTER:
            source = replace(source, hire_resource=step.hire_payment, hire_resource_chosen=True)
        elif source.hire_resource != step.hire_payment:
            raise TransitionValidationError(
                f"{step.building_id.title()} hire payment does not match the Merchant's current counter."
            )
        try:
            next_state, payment = apply_building_hire_payment(
                next_state,
                acting_player=player,
                source=source,
            )
        except ValueError as exc:
            raise TransitionValidationError(str(exc)) from exc
        events.append(
            _building_hired_event(
                source=source,
                payment=payment,
                actor=player,
                action_id=transition_action_id,
                config=config,
            )
        )
    elif step.hire_payment is not None:
        raise TransitionValidationError(
            f"Own-active {step.building_id.title()} does not take a hire payment."
        )

    city_position = config.board.index_for_name("city")
    duty_positions = set(config.duty_positions())
    player_vector = next_state.player_vector(player)
    if step.selected_position not in duty_positions:
        raise TransitionValidationError(
            f"{step.building_id.title()} relocation target must be a Duty position."
        )
    if step.building_id == "dormitory":
        from_position, to_position = step.selected_position, city_position
        if player_vector[from_position] <= 0:
            raise TransitionValidationError(
                "Dormitory relocation source must contain at least one acting-player acolyte."
            )
    else:
        from_position, to_position = city_position, step.selected_position
        if player_vector[from_position] <= 0:
            raise TransitionValidationError(
                "Inquisition relocation requires at least one acting-player acolyte in City."
            )
    try:
        relocated_vector = _relocate_one_acolyte_in_mancala_vector(
            player_vector,
            from_position=from_position,
            to_position=to_position,
        )
    except ValueError as exc:
        raise TransitionValidationError(str(exc)) from exc
    next_state = next_state.with_player_vector(player, relocated_vector)
    events.append(
        _start_turn_building_bonus_event(
            actor=player,
            action_id=transition_action_id,
            building_id=step.building_id,
            from_position=from_position,
            to_position=to_position,
            config=config,
        )
    )
    events.append(
        _start_turn_relocation_event(
            actor=player,
            action_id=transition_action_id,
            building_id=step.building_id,
            from_position=from_position,
            to_position=to_position,
            config=config,
        )
    )
    return replace(
        next_state,
        turn_progress=replace(
            next_state.turn_progress,
            used_buildings=next_state.turn_progress.used_buildings | _buildings_spent_by_step(step),
            events=tuple(sorted(events, key=lambda event: event.action_id)),
        ),
    )


def _apply_library_relocation_step(
    state: GameState,
    config: GameConfig,
    step: BuildingRelocationStep,
) -> GameState:
    if not state.turn_progress.resolution_committed:
        raise TransitionValidationError(
            "Library relocation steps are only available after resolution."
        )
    if step.building_id in state.turn_progress.used_buildings:
        raise TransitionValidationError(f"Building already used this turn: {step.building_id}.")

    player = state.active_player
    source = _activatable_building_source(state, config, building_key="library")
    if source is None:
        raise TransitionValidationError("Library is unavailable in the End of Turn window.")
    source = _step_source_with_free_hire_honoured(state, config, step, source)
    expected_source = _own_or_hired_building_source_label(source)
    if step.source != expected_source:
        raise TransitionValidationError(
            f"Library relocation source does not match resolved source: expected {expected_source}."
        )

    transition_action_id = turn_step_id(step)
    next_state = state
    events = list(state.turn_progress.events)
    if source.free_hire_enabler is not None:
        events.append(
            _wagon_yard_free_hire_event(
                actor=player,
                action_id=transition_action_id,
                target_building_id=step.building_id,
                target_source=_hired_building_source_label(source),
                config=config,
            )
        )
    elif _is_hired_source(source):
        if step.hire_payment not in CORNUCOPIA_HIRE_RESOURCES:
            raise TransitionValidationError("Library hire payment must name a concrete resource.")
        if source.hire_resource == CORNUCOPIA_COUNTER:
            source = replace(source, hire_resource=step.hire_payment, hire_resource_chosen=True)
        elif source.hire_resource != step.hire_payment:
            raise TransitionValidationError(
                "Library hire payment does not match the Merchant's current counter."
            )
        try:
            next_state, payment = apply_building_hire_payment(
                next_state,
                acting_player=player,
                source=source,
            )
        except ValueError as exc:
            raise TransitionValidationError(str(exc)) from exc
        events.append(
            _building_hired_event(
                source=source,
                payment=payment,
                actor=player,
                action_id=transition_action_id,
                config=config,
            )
        )
    elif step.hire_payment is not None:
        raise TransitionValidationError("Own-active Library does not take a hire payment.")

    city_position = config.board.index_for_name("city")
    selected_position = step.selected_position
    if isinstance(selected_position, str):
        selected = selected_position.strip().lower().replace("-", "_").replace(" ", "_")
        if selected != _LIBRARY_ABBEY_TARGET:
            raise TransitionValidationError(
                "Library relocation target must be Abbey or a non-city Duty tile."
            )
        to_position = None
        to_pool = _LIBRARY_ABBEY_TARGET
    elif (
        isinstance(selected_position, int)
        and not isinstance(selected_position, bool)
        and selected_position in set(config.duty_positions())
        and selected_position != city_position
    ):
        to_position = selected_position
        to_pool = config.board.positions[selected_position]
    else:
        raise TransitionValidationError(
            "Library relocation target must be Abbey or a non-city Duty tile."
        )

    if next_state.player_vector(player)[city_position] <= 0:
        raise TransitionValidationError(
            "Library relocation requires at least one acting-player acolyte in City."
        )
    relocation = _ResolvedEndTurnRelocation(
        building_id="library",
        source=source,
        from_position=city_position,
        to_position=to_position,
        to_pool=to_pool,
    )
    next_state = _apply_end_turn_relocation_to_state(
        next_state,
        player=player,
        relocation=relocation,
    )
    events.append(
        _end_turn_building_bonus_event(
            actor=player,
            action_id=transition_action_id,
            relocation=relocation,
        )
    )
    events.append(
        _end_turn_relocation_event(
            actor=player,
            action_id=transition_action_id,
            relocation=relocation,
            config=config,
        )
    )
    return replace(
        next_state,
        turn_progress=replace(
            next_state.turn_progress,
            used_buildings=next_state.turn_progress.used_buildings | _buildings_spent_by_step(step),
            events=tuple(sorted(events, key=lambda event: event.action_id)),
        ),
    )


#: THE CITY'S OWN INDEX IN THE MANCALA, which is where every count of acolytes begins. The eight
#: duty tiles follow it, so a space is its index and the City is the zero.
MANCALA_CITY = 0
#: AND THE ONE SPACE THAT IS NOT AN INDEX. Library may send an acolyte to the Abbey, which the
#: workforce holds in a field of its own rather than in the ring.
SPACE_ABBEY = "abbey"


def relocation_step_move(
    state: GameState,
    config: GameConfig,
    step: BuildingRelocationStep,
) -> tuple[int | str, int | str]:
    """Which space a relocation takes an acolyte from, and which space it puts them on.

    APPLIED RATHER THAN RULED ON. Dormitory brings one home from the tile it names; Inquisition
    and Library send one out of the City to the tile they name -- and the step itself carries
    only `selected_position`, which is the ANSWER and not the move. Reading the direction off the
    building would be the rule written a second time, in a place that is not where it is kept.
    So the step is applied and the two spaces are the ones that changed, which is the engine
    answering a question about itself.

    IT IS THE ACTING PLAYER'S WORKFORCE AND NOBODY ELSE'S. A relocation moves one of your own,
    and a diff over the table would be counting the whole position.

    RAISES RATHER THAN GUESSING. One space gives an acolyte up and one receives them; a step that
    moved none, or two, is not a relocation this can describe, and a quiet (0, 0) would be drawn
    as an acolyte stepping out of the City on every board that asked.
    """
    who = state.active_player
    before = state.player_state(who).workforce
    after = apply_turn_step(state, config, step).player_state(who).workforce

    spaces: list[tuple[int | str, int, int]] = [
        (index, before.mancala[index], after.mancala[index])
        for index in range(len(before.mancala))
    ]
    spaces.append((SPACE_ABBEY, before.abbey, after.abbey))

    gave = [space for space, was, now in spaces if now < was]
    took = [space for space, was, now in spaces if now > was]
    if len(gave) != 1 or len(took) != 1:
        raise TransitionValidationError(
            f"{turn_step_id(step)} moves {len(gave)} acolytes out and {len(took)} in, "
            "which is not a relocation the board can draw."
        )
    return gave[0], took[0]


def conversion_step_trade(
    state: GameState,
    config: GameConfig,
    step: BuildingConversionStep,
) -> dict[str, object]:
    """What a conversion hands over and what it brings in, with the Bank's part named.

    APPLIED RATHER THAN RULED ON, for `relocation_step_move`'s reason. A step carries a direction
    -- `buy_wheat`, `sell_stone`, `sell_wheat_for_silver` -- and what that name costs and pays
    is the engine's rule, kept where the step is applied. A board that read the stocks off the
    name would be keeping the Brewery's two-for-one in a second place. So the step is taken and
    the trade is what its own record says moved.

    THE HIRE'S FEE IS NOT PART OF IT. A conversion from a hired source pays the fee first and
    records it on the hire; the delta read here is the conversion's own.

    AND WHERE THE BANK'S SILVER STOOD IN FOR THE GOODS, the goods never moved and the delta alone
    would read as silver appearing from nowhere. The Bank's event says what was handed over, so
    the trade is silver given and the sale's whole price received, with `bank` naming the stock
    the silver stood in for.
    """
    mine = turn_step_id(step)
    events = [
        event
        for event in apply_turn_step(state, config, step).turn_progress.events
        if event.action_id == mine
    ]
    moved = {
        str(resource): int(amount)
        for event in events
        if event.event_type is EventType.RESOURCE_DELTA
        for resource, amount in dict(event.details).items()
        if int(amount)
    }
    banked = [
        dict(event.details)
        for event in events
        if event.event_type is EventType.BUILDING_BONUS
        and dict(event.details).get("action") == _BANK_PAYMENT_SUBSTITUTION
    ]
    if banked:
        paid = int(banked[0]["silver_amount"])
        gives = {_RESOURCE_SILVER: paid}
        gets = {_RESOURCE_SILVER: moved.get(_RESOURCE_SILVER, 0) + paid}
    else:
        gives = {resource: -amount for resource, amount in moved.items() if amount < 0}
        gets = {resource: amount for resource, amount in moved.items() if amount > 0}
    if len(gives) != 1 or len(gets) != 1:
        raise TransitionValidationError(
            f"{mine} hands over {sorted(gives)} for {sorted(gets)}, "
            "which is not a trade the board can draw."
        )
    ((given, given_amount),) = gives.items()
    ((got, got_amount),) = gets.items()
    return {
        "gives": {"resource": given, "amount": given_amount},
        "gets": {"resource": got, "amount": got_amount},
        "bank": str(banked[0]["replaced_resource"]) if banked else None,
    }


def turn_step_id(step: TurnStep) -> str:
    if isinstance(step, AlmsThresholdStep):
        return f"turn_step:alms_threshold:{step.threshold}:{'take' if step.take else 'decline'}"
    if isinstance(step, BuildingActivationStep):
        payment = f":pay:{step.hire_payment}" if step.hire_payment is not None else ""
        return f"turn_step:building_activation:{step.building_id}:from:{step.source}{payment}"
    if isinstance(step, BuildingRelocationStep):
        payment = f":pay:{step.hire_payment}" if step.hire_payment is not None else ""
        return (
            f"turn_step:building_relocation:{step.building_id}:from:{step.source}"
            f":selected:{step.selected_position}{payment}"
        )
    payment = f":pay:{step.hire_payment}" if step.hire_payment is not None else ""
    # AND A SALE THE BANK PAID FOR SAYS SO LAST, so every id written before the Bank could pay
    # one is still the id of the step it named.
    banked = (
        f":bank:{step.bank_replaced_resource}" if step.bank_replaced_resource is not None else ""
    )
    return (
        f"turn_step:building_conversion:{step.building_id}:from:{step.source}"
        f":direction:{step.direction}:amount:{step.amount}{payment}{banked}"
    )


def apply_action(state: GameState, action: GameAction, config: GameConfig) -> TransitionResult:
    """Apply one full-turn action with invariant checks."""
    return _settle_acolyte_shortage(_applied_action(state, action, config), config)


def _applied_action(
    state: GameState, action: GameAction, config: GameConfig
) -> TransitionResult:
    if isinstance(action, SetupSowAction):
        return _apply_setup_sow_action(state, action, config)
    if isinstance(action, StartPlayerConfessionBoxAction):
        return _apply_start_player_confession_action(state, action, config)
    if isinstance(action, StartPlayerSelectionAction):
        return _apply_start_player_selection_action(state, action, config)
    if isinstance(action, EndTurnAction):
        return _apply_end_turn_action(state, action, config)
    if isinstance(action, OblateAction):
        return _apply_oblate_action(state, action, config)
    if isinstance(action, FullTurnAction):
        return _apply_full_turn_action(state, action, config)
    raise TypeError(f"Unsupported action type: {type(action)!r}")


def _settle_acolyte_shortage(
    result: TransitionResult, config: GameConfig
) -> TransitionResult:
    """Oblate a seat that has just been handed a turn it cannot sow.

    THE RULE IS COMPULSORY, so it is not offered. "They must Oblate" names no decision: the seat
    chooses neither whether to do it nor which of the two movements it is, so making the player
    submit an OblateAction asked them to confirm an answer they did not give. A seat that cannot
    sow should find its turn already spent and the end of it waiting, which is what this does.

    AND IT IS SETTLED HERE BECAUSE HERE IS THE ONE FUNNEL. A turn is handed over in at least three
    places -- the ordinary advance in `pilgrim.rules.timing`, the round end's First Player marker,
    and the start-player selection that follows it -- and settling it at each would be the shape of
    bug `TurnProgress.hired_buildings` warns about, where the next boundary added is the one that
    forgets. Every one of them returns through `apply_action`, so asking once, here, covers the
    boundaries that exist and the ones that do not yet.

    A TURN THAT HAS JUST BEGUN IS A BLANK `TurnProgress`, which is the engine's own existing answer
    to "where did this turn start" -- see `_untouched_turn` in `pilgrim.io.transcript`. So this
    cannot fire twice on one turn: the Oblate it applies leaves its own event behind, and a turn
    carrying an event is no longer blank.

    A LOADED POSITION IS NOT HANDED A TURN BY ANYTHING, so a scenario written with a short seat
    mid-turn never passes through here, and `legal_actions` still answers it with the OblateAction
    -- which is the same rule through the same `apply_oblate`, entered by the only door such a
    position has. Nothing reachable by play uses that door, and nothing in the game loses acolytes
    yet, so today every shortage is of that kind.
    """
    state = result.state
    if state.game_over or state.phase is not TurnPhase.SOW:
        return result
    if state.turn_progress != TurnProgress():
        return result
    if not seat_is_short(state.players[state.active_player]):
        return result

    oblated = _apply_oblate_action(state, OblateAction(), config)
    return TransitionResult(
        state=oblated.state,
        events=tuple(result.events) + tuple(oblated.events),
    )


def _legal_start_player_confession_actions(
    state: GameState,
    config: GameConfig,
) -> tuple[GameAction, ...]:
    """Two actions for the player being waited on: spend on the box, or do not.

    Always exactly two, never one. A player who could only decline is not asked at all -- the phase
    walks past them -- so reaching this function at all means there is a real box within reach and
    a real choice about it. Returning a lone decline would present a question with one answer.
    """
    player = state.active_player
    source = confession_box_source_for(state, config, player=player)
    if source is None:
        return ()
    return (
        StartPlayerConfessionBoxAction(use=False),
        StartPlayerConfessionBoxAction(
            use=True,
            source=_confession_box_source_label_for_ability_source(source),
        ),
    )


def _legal_start_player_selection_actions(state: GameState) -> tuple[GameAction, ...]:
    """One action per player the marker holder may name, which is every player.

    The holder is `state.active_player`, so nothing here needs to be told who is choosing, and a
    submission cannot name a different chooser than the state agrees with.
    """
    return tuple(
        StartPlayerSelectionAction(chosen_start_player=player_id)
        for player_id in choosable_start_players(state)
    )


def _phase_after_start_player_selection(state: GameState) -> TurnPhase:
    """What the table does once somebody has begun: sow, or set up first if it never has.

    The same decision opens the game and closes every round, so the phase it hands to is read off
    the state rather than written into two places that could come to disagree.
    """
    if state.setup_sow_required and not state.setup_sow_complete:
        return TurnPhase.SETUP_SOW
    return TurnPhase.SOW


def _apply_start_player_confession_action(
    state: GameState,
    action: StartPlayerConfessionBoxAction,
    config: GameConfig,
) -> TransitionResult:
    if state.phase is not TurnPhase.START_PLAYER_CONFESSION:
        raise TransitionValidationError(
            "Confession Box decisions are only legal while a player is being waited on; "
            f"phase is {state.phase.value}."
        )
    transition_action_id = action_id(action)
    next_state, events, someone_still_to_answer = apply_start_player_confession_box(
        state,
        config=config,
        use=action.use,
        source_label=action.source,
        actor=state.active_player,
        action_id=transition_action_id,
    )
    if not someone_still_to_answer:
        next_state, marker_events, _ = award_first_player_marker(
            next_state,
            config=config,
            actor=state.active_player,
            action_id=transition_action_id,
        )
        events = (*events, *marker_events)
    ensure_valid_timing(next_state)
    ensure_valid_setup_state(next_state)
    ensure_valid_start_player_confession_state(next_state)
    return TransitionResult(state=next_state, events=tuple(events))


def _apply_start_player_selection_action(
    state: GameState,
    action: StartPlayerSelectionAction,
    config: GameConfig,
) -> TransitionResult:
    if state.phase is not TurnPhase.START_PLAYER_SELECTION:
        raise TransitionValidationError(
            "Start player selection is only legal while the marker holder is being waited on; "
            f"phase is {state.phase.value}."
        )
    next_state, events = apply_start_player_selection(
        state,
        chosen_start_player=action.chosen_start_player,
        actor=state.active_player,
        action_id=action_id(action),
        next_phase=_phase_after_start_player_selection(state),
    )
    # Nothing was gained, spent or moved, so the conservation checks a turn runs have nothing to
    # say here. What CAN go wrong is handing the table to a seat that may not have it, which is
    # what the setup and timing checks are about.
    ensure_valid_timing(next_state)
    ensure_valid_setup_state(next_state)
    ensure_valid_start_player_confession_state(next_state)
    return TransitionResult(state=next_state, events=tuple(events))


def _legal_setup_sow_actions(state: GameState, config: GameConfig) -> tuple[GameAction, ...]:
    if not state.setup_sow_required or state.setup_sow_complete:
        return ()
    city_position = 0
    player_vector = state.player_vector(state.active_player)
    picked_up = player_vector[city_position]
    if picked_up <= 0:
        return ()
    return tuple(
        SetupSowAction(origin=city_position, route=route)
        for route in generate_routes(city_position, picked_up, config.board)
    )


class _ActionAccumulator:
    """The action sequence being generated, with an index so de-dup costs no linear scan.

    Generation used to de-dup by writing `if action not in actions` against a plain list. That is
    O(n) per check and so O(n^2) over a position, which is invisible at the couple of hundred
    actions the committed scenarios offer and fatal beyond that. The round-eighteen fixture in
    scenarios/ offers forty thousand, and took a hundred and seventy seconds making 1.4 billion
    comparisons to find its twenty-eight thousand duplicates.

    Those duplicates are real, which is worth saying because the checks look redundant when every
    scenario in front of you is shallow. They are not: the same action arrives by several routes
    once buildings are live, and dropping the checks would change what the engine emits.

    The list remains the emitted sequence and its ORDER is the contract -- a saved search depends
    on it. The counts are only an index of what the list already holds, so `add_if_new` admits and
    rejects exactly what the linear scan admitted and rejected. That substitution is sound because
    every action dataclass is frozen with a generated `__hash__` built from the same fields as its
    `__eq__`, so equal actions hash equal and a lookup cannot disagree with a scan.

    WHY COUNTS AND NOT A SET. The list is not append-only: `__setitem__` rewrites a stretch of it
    in place, to fold route and conversion fields into actions already added. A set cannot answer
    membership after a removal -- it does not know whether the action being written over was the
    only copy -- so it would start disagreeing with the scan it is standing in for. Counting
    occurrences mirrors the list exactly, and every operation stays O(1).

    `append` exists because roughly a third of the call sites never de-duped at all, and turning
    them into de-duping ones would be a behaviour change smuggled in under a performance fix. They
    still go through here rather than touching the list directly, because a member the index did
    not record would make some later `add_if_new` admit a duplicate the old scan would have caught.
    """

    __slots__ = ("_actions", "_counts")

    def __init__(self) -> None:
        self._actions: list[GameAction] = []
        self._counts: Counter[GameAction] = Counter()

    def append(self, action: GameAction) -> None:
        """Add unconditionally, for the sites that never checked for duplicates."""
        self._actions.append(action)
        self._counts[action] += 1

    def extend(self, actions: Iterable[GameAction]) -> None:
        """Add several unconditionally, in the order given."""
        for action in actions:
            self.append(action)

    def add_if_new(self, action: GameAction) -> None:
        """Add unless an equal action is already present."""
        if self._counts[action]:
            return
        self.append(action)

    def as_tuple(self) -> tuple[GameAction, ...]:
        """The generated sequence, in generation order."""
        return tuple(self._actions)

    def __len__(self) -> int:
        return len(self._actions)

    def __getitem__(self, index: int) -> GameAction:
        return self._actions[index]

    def __setitem__(self, index: int, action: GameAction) -> None:
        """Rewrite one entry in place, keeping the index in step with it."""
        previous = self._actions[index]
        if previous == action:
            return
        remaining = self._counts[previous] - 1
        if remaining:
            self._counts[previous] = remaining
        else:
            del self._counts[previous]
        self._actions[index] = action
        self._counts[action] += 1


def _legal_full_turn_actions(
    state: GameState,
    config: GameConfig,
    *,
    allow_bank_modifier: bool = True,
) -> tuple[GameAction, ...]:
    """Every turn on offer, enumerated ONCE with the passive buildings already counted.

    A PASSIVE BUILDING IS A FACT ABOUT THE POSITION AND NOT A VARIANT OF A TURN. The Scriptorium
    and the Customs House used to be a second and a third pass over the same turns: the plain
    ones were enumerated, then enumerated again with the building counted, and the second lot
    replaced the first where the two could be matched up. That is the shape of a choice, kept
    from the days when these were one, and it had the three faults a choice-shaped answer to a
    fact has:

    - A PASS COULD ONLY CARRY WHAT IT WAS WRITTEN TO REACH. Each one refused any turn that
      already named another building, so a Scriptorium was not counted on a Kogge or a Cloisters
      walk, and a turn paid with the Bank lost it -- a seat holding both dropped from a majority
      to parity by pressing the Bank.
    - THE BUILDINGS COULD NOT BE HELD TOGETHER. Each pass ran with the other switched off, so a
      seat holding both was carried by one and not the other on the very turn both apply to.
    - AND THE TURN WITHOUT THE BUILDING HAD TO BE HUNTED DOWN AFTERWARDS, first by equality and
      then by a key, because a building that changes the duty value changes the turn's shape and
      the weaker twin survived the swap.

    SO IT IS SAID BEFORE THE TURNS ARE MADE. Whether the seat holds a live Scriptorium or
    Customs House -- owned, or hired by a step already taken -- is asked once, the turns are
    enumerated with those counts, and each turn a building acts on is stamped with its name so
    that applying it resolves at the strength it was offered at. There is no second pass, so
    there is no twin, so there is nothing to drop: a turn exists once, with everything the seat
    holds already in it.

    THE BANK IS THE ONE SWITCH LEFT, AND IT IS FOR READING THE ENGINE RATHER THAN PLAYING IT. A
    Bank payment IS a choice -- silver or the resource -- so its turns stand beside the ones
    without it, and a guard that wants to know what the Bank added asks for the same position
    with it off. Nothing that plays a game passes it.
    """
    scriptorium_options = _legal_scriptorium_effective_acolyte_options(state, config)
    customs_house_options = _legal_customs_house_taxation_options(state, config)
    actions = _ActionAccumulator()
    for action in _legal_full_turn_actions_for_state(
        state,
        config,
        allow_bank_modifier=allow_bank_modifier,
        uses_scriptorium_effective_counts=bool(scriptorium_options),
        uses_customs_house_taxation_override=bool(customs_house_options),
    ):
        if isinstance(action, FullTurnAction):
            if scriptorium_options and _scriptorium_can_affect_action(action):
                action = _with_scriptorium_effective_acolyte_fields(
                    action,
                    option=scriptorium_options[0],
                )
            if customs_house_options and _customs_house_can_affect_action(action):
                action = _with_customs_house_taxation_fields(
                    action,
                    option=customs_house_options[0],
                )
        actions.add_if_new(action)
    return actions.as_tuple()


def _legal_full_turn_actions_for_state(
    state: GameState,
    config: GameConfig,
    *,
    allow_bank_modifier: bool,
    uses_scriptorium_effective_counts: bool,
    uses_customs_house_taxation_override: bool,
) -> tuple[GameAction, ...]:
    player_vector = state.player_vector(state.active_player)
    duty_relation_context = _DutyRelationModifierContext(
        acting_player=state.active_player,
        uses_scriptorium=uses_scriptorium_effective_counts,
        uses_customs_house=uses_customs_house_taxation_override,
    )
    actions = _ActionAccumulator()

    for origin in occupied_positions(player_vector):
        picked_up = player_vector[origin]
        for route_option in _legal_sow_routes_for_origin(
            state,
            config,
            origin=origin,
            picked_up=picked_up,
        ):
            route = route_option.route
            route_state = route_option.state

            uses_kogge = (
                route_option.building_id == _ROUTE_BUILDING_KOGGE
                or route_option.secondary_building_id == _ROUTE_BUILDING_KOGGE
            )
            uses_cloisters = (
                route_option.building_id == _ROUTE_BUILDING_CLOISTERS
                or route_option.secondary_building_id == _ROUTE_BUILDING_CLOISTERS
            )
            sowed_vector = _sow_vector_with_optional_city_kogge(
                player_vector,
                origin=origin,
                route=route,
                board=config.board,
                allows_kogge_city_spokes=uses_kogge,
                cloisters_omitted_location=(
                    route_option.omitted_location if uses_cloisters else None
                ),
                cloisters_with_kogge=uses_kogge and uses_cloisters,
            )
            # AND `route_state` ALREADY SAYS WHETHER THE FREE HIRE IS LEFT. A hire the Wagon
            # Yard settles hands back a state with it spent -- see `_hire_payment_states` -- so
            # the duty action's own hires, enumerated against this state below, are offered free
            # only when the sow did not take it.
            state_for_turn = route_state
            player_state = state_for_turn.player_state(state.active_player)
            player_resources = player_state.resources
            # AND THE BANK IS OFFERED WHATEVER THE WALK WAS. A flag here used to switch it off
            # for a sow that needed the Kogge or the Cloisters, which is no rule anybody wrote:
            # how the acolytes moved is not a fact about how the turn is paid. Ruled 27 December
            # 2026. `state_for_turn` is the state the route's own hire left behind, so a route
            # building hired in the Bank's silver has already spent the one transaction and
            # `_bank_source_available_this_turn` answers nothing more against it.

            for duty_position in config.duty_positions():
                if sowed_vector[duty_position] <= 0:
                    continue
                actions_before_duty = len(actions)
                duty_category = config.duty_category_for_position(duty_position)
                strength = _duty_strength_for_position(
                    state,
                    config,
                    player=state.active_player,
                    duty_position=duty_position,
                    sowed_vector=sowed_vector,
                    relation_context=duty_relation_context,
                )
                if duty_category == "taxation":
                    strength = _taxation_duty_strength_for_position(
                        state,
                        config,
                        player=state.active_player,
                        duty_position=duty_position,
                        sowed_vector=sowed_vector,
                        relation_context=duty_relation_context,
                    )
                _duty_value, silver_cost = duty_value_and_silver_cost(strength)
                category_actions = action_options_for_duty_category(duty_category)
                if player_resources.silver < silver_cost:
                    category_actions = ()
                if TurnResolutionType.GIVE_ALMS_PAID in category_actions:
                    strength = _duty_strength_for_position(
                        state,
                        config,
                        player=state.active_player,
                        duty_position=duty_position,
                        sowed_vector=sowed_vector,
                        relation_context=duty_relation_context,
                    )
                    duty_value, silver_cost = duty_value_and_silver_cost(strength)
                    available_silver = player_resources.silver - silver_cost
                    if available_silver >= 0:
                        alms_house_bonus_capacity = alms_house_duty_value_bonus_capacity(
                            player_state
                        )
                        effective_alms_value = duty_value + alms_house_bonus_capacity
                        for payment in _alms_payment_options(
                            duty_value=effective_alms_value,
                            available_silver=effective_alms_value,
                            available_wheat=effective_alms_value,
                        ):
                            required_silver = silver_cost + payment.silver
                            required_wheat = payment.wheat
                            base_action = FullTurnAction(
                                origin=origin,
                                route=route,
                                selected_duty=duty_position,
                                resolution=TurnResolutionType.GIVE_ALMS_PAID,
                                alms_payment_silver=payment.silver,
                                alms_payment_wheat=payment.wheat,
                            )

                            if _can_afford_resolution_costs(
                                player_state,
                                required_silver=required_silver,
                                required_wheat=required_wheat,
                            ):
                                actions.add_if_new(base_action)

                            if required_wheat <= 0:
                                continue

                            # AND A MILL ALREADY STANDING MAKES NO PAYMENT LEGAL THAT WAS NOT.
                            #
                            # THE MILL WAIVES THE SPENDING AND NOT THE HOLDING. The card says the
                            # duties "do not expend wheat if the player holds up to 2 wheat", and
                            # a third "must be held and spent" -- so the wheat is shown and kept
                            # rather than conjured, and what a seat may GIVE is what it holds.
                            # The check above is that question, and an own-active Mill had a
                            # branch of its own here asking it against the REDUCED cost: a seat
                            # holding no wheat at all was offered two wheat of alms, which it
                            # then gave away without ever having it.
                            #
                            # SO THE BRANCH IS GONE RATHER THAN CORRECTED, because corrected it
                            # asks exactly what the check above asks and adds the same action a
                            # second time.
                            for hired, after_hire in _action_hire_states(
                                state_for_turn,
                                config,
                                building_key="mill",
                            ):
                                # AND A MILL HIRED THIS TURN IS THE SAME RULE WITH A PRICE
                                # ON IT: the wheat given is held, and the hire is paid first
                                # -- so the question is asked of what the hire has left.
                                if not _can_afford_resolution_costs(
                                    after_hire.player_state(state.active_player),
                                    required_silver=required_silver,
                                    required_wheat=required_wheat,
                                ):
                                    continue
                                actions.add_if_new(
                                    _with_action_hire(base_action, building_id="mill", source=hired)
                                )
                        if TurnResolutionType.GIVE_ALMS_DONATE_BUILDING in category_actions:
                            for building_id in _legal_give_alms_donation_buildings(
                                player_state,
                                config,
                            ):
                                actions.append(
                                    FullTurnAction(
                                        origin=origin,
                                        route=route,
                                        selected_duty=duty_position,
                                        resolution=TurnResolutionType.GIVE_ALMS_DONATE_BUILDING,
                                        donate_building_id=building_id,
                                    )
                                )
                elif TurnResolutionType.ALLOCATION in category_actions:
                    strength = _duty_strength_for_position(
                        state,
                        config,
                        player=state.active_player,
                        duty_position=duty_position,
                        sowed_vector=sowed_vector,
                        relation_context=duty_relation_context,
                    )
                    duty_value, silver_cost = duty_value_and_silver_cost(strength)
                    infirmary_source = _source_this_turn(
                        state_for_turn,
                        config,
                        acting_player=state.active_player,
                        building_key="infirmary",
                    )
                    chapter_house_source = _source_this_turn(
                        state_for_turn,
                        config,
                        acting_player=state.active_player,
                        building_key="chapter_house",
                    )
                    owns_active_infirmary = (
                        infirmary_source.source_type == "own_active" and infirmary_source.usable
                    )
                    owns_active_chapter_house = (
                        chapter_house_source.source_type == "own_active"
                        and chapter_house_source.usable
                    )
                    def append_allocation_hire_variant(
                        hired: BuildingAbilitySource | None,
                        after_hire: GameState,
                        *,
                        hire_building_id: str | None,
                        player_state: PlayerState = player_state,
                        silver_cost: int = silver_cost,
                        owns_active_infirmary: bool = owns_active_infirmary,
                        owns_active_chapter_house: bool = owns_active_chapter_house,
                        duty_value: int = duty_value,
                        origin: int = origin,
                        route: tuple[int, ...] = route,
                        duty_position: int = duty_position,
                    ) -> None:
                        """Add one Allocation branch after settling its one possible hire.

                        THE TILE'S SILVER IS ASKED OF WHAT THE HIRE HAS LEFT. The moves are
                        still walked from the seat as it stood: a hire changes what it holds
                        and not where its people are.
                        """
                        if not _can_afford_resolution_costs(
                            after_hire.player_state(state.active_player),
                            required_silver=silver_cost,
                        ):
                            return
                        uses_infirmary = owns_active_infirmary or hire_building_id == "infirmary"
                        uses_chapter_house = (
                            owns_active_chapter_house or hire_building_id == "chapter_house"
                        )
                        capacity = special_activity_capacity(
                            chapter_house_active=uses_chapter_house
                        )
                        min_moves = duty_value + 1 if hire_building_id == "infirmary" else 1
                        for move_sequence in _allocation_move_sequences(
                            player_state,
                            max_moves=duty_value + int(uses_infirmary),
                            special_activity_capacity=capacity,
                            min_moves=min_moves,
                            requires_second_acolyte_placement=hire_building_id == "chapter_house",
                        ):
                            action = FullTurnAction(
                                origin=origin,
                                route=route,
                                selected_duty=duty_position,
                                resolution=TurnResolutionType.ALLOCATION,
                                allocation_moves=move_sequence,
                            )
                            if hired is not None:
                                action = _with_action_hire(
                                    action, building_id=hire_building_id, source=hired
                                )
                            actions.append(action)

                    append_allocation_hire_variant(None, state_for_turn, hire_building_id=None)
                    for hire_building_id in ("infirmary", "chapter_house"):
                        for hired, after_hire in _action_hire_states(
                            state_for_turn,
                            config,
                            building_key=hire_building_id,
                        ):
                            append_allocation_hire_variant(
                                hired, after_hire, hire_building_id=hire_building_id
                            )
                elif TurnResolutionType.CONSTRUCT_ROAD_DEFERRED in category_actions:
                    strength = _duty_strength_for_position(
                        state,
                        config,
                        player=state.active_player,
                        duty_position=duty_position,
                        sowed_vector=sowed_vector,
                        relation_context=duty_relation_context,
                    )
                    duty_value, silver_cost = duty_value_and_silver_cost(strength)
                    road_engineer_extra_roads = road_engineer_construct_extra_roads_bonus(
                        player_state
                    )
                    if player_resources.silver >= silver_cost:
                        the_bank = (
                            _bank_source_available_this_turn(state_for_turn, config)
                            if allow_bank_modifier
                            else None
                        )

                        def in_the_banks_silver(
                            building_id: str,
                            the_bank: BuildingAbilitySource | None = the_bank,
                            player_resources=player_resources,
                            silver_cost: int = silver_cost,
                        ) -> tuple[Price, ...]:
                            """The prices at which the Bank's silver buys this building's stone."""
                            if the_bank is None:
                                return ()
                            return tuple(
                                cost
                                for cost in ways_to_pay(
                                    player_resources,
                                    stone=config.buildings.definition_by_id(building_id).stone_cost,
                                    tile_silver=silver_cost,
                                    bank=True,
                                )
                                if cost.bank_resource is not None
                            )

                        constructible_building_ids = _constructible_building_ids(
                            state=state_for_turn,
                            player_state=player_state,
                            config=config,
                            building_market=state_for_turn.building_market,
                        )
                        construct_candidate_ids = _construct_market_candidate_building_ids(
                            state=state_for_turn,
                            player_state=player_state,
                            config=config,
                            building_market=state_for_turn.building_market,
                        )
                        for building_id in constructible_building_ids:
                            construct_action = FullTurnAction(
                                origin=origin,
                                route=route,
                                selected_duty=duty_position,
                                resolution=TurnResolutionType.CONSTRUCT_BUILDING,
                                construct_building_id=building_id,
                            )
                            actions.append(construct_action)
                        for building_id in construct_candidate_ids:
                            construct_action = FullTurnAction(
                                origin=origin,
                                route=route,
                                selected_duty=duty_position,
                                resolution=TurnResolutionType.CONSTRUCT_BUILDING,
                                construct_building_id=building_id,
                            )
                            for cost in in_the_banks_silver(building_id):
                                actions.add_if_new(
                                    _with_the_banks_payment(construct_action, cost, bank=the_bank)
                                )
                        for construct_plan in _construct_road_only_plans(
                            duty_value=duty_value,
                            road_engineer_extra_roads=road_engineer_extra_roads,
                        ):
                            actions.append(
                                FullTurnAction(
                                    origin=origin,
                                    route=route,
                                    selected_duty=duty_position,
                                    resolution=TurnResolutionType.CONSTRUCT_ROAD_DEFERRED,
                                    construct_plan=construct_plan,
                                )
                            )
                        for construct_plan in _construct_building_plus_road_plans(
                            duty_value=duty_value,
                            road_engineer_extra_roads=road_engineer_extra_roads,
                        ):
                            for building_id in constructible_building_ids:
                                construct_building_and_road_action = FullTurnAction(
                                    origin=origin,
                                    route=route,
                                    selected_duty=duty_position,
                                    resolution=(
                                        TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED
                                    ),
                                    construct_plan=construct_plan,
                                    construct_building_id=building_id,
                                )
                                actions.append(construct_building_and_road_action)
                            for building_id in construct_candidate_ids:
                                construct_building_and_road_action = FullTurnAction(
                                    origin=origin,
                                    route=route,
                                    selected_duty=duty_position,
                                    resolution=(
                                        TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED
                                    ),
                                    construct_plan=construct_plan,
                                    construct_building_id=building_id,
                                )
                                for cost in in_the_banks_silver(building_id):
                                    actions.add_if_new(
                                        _with_the_banks_payment(
                                            construct_building_and_road_action,
                                            cost,
                                            bank=the_bank,
                                        )
                                    )
                elif TurnResolutionType.ORDINATION in category_actions:
                    strength = _duty_strength_for_position(
                        state,
                        config,
                        player=state.active_player,
                        duty_position=duty_position,
                        sowed_vector=sowed_vector,
                        relation_context=duty_relation_context,
                    )
                    duty_value, silver_cost = duty_value_and_silver_cost(strength)
                    available_silver = player_resources.silver - silver_cost
                    if available_silver < 0:
                        continue

                    infirmary_source = _source_this_turn(
                        state_for_turn,
                        config,
                        acting_player=state.active_player,
                        building_key="infirmary",
                    )
                    mill_source = _source_this_turn(
                        state_for_turn,
                        config,
                        acting_player=state.active_player,
                        building_key="mill",
                    )

                    owns_active_infirmary = (
                        infirmary_source.source_type == "own_active" and infirmary_source.usable
                    )
                    owns_active_mill = (
                        mill_source.source_type == "own_active" and mill_source.usable
                    )
                    # THE SPANS ARE THE SAME TWO EVERYWHERE THE INFIRMARY IS OWNED: the plain
                    # lengths up to the duty value, and the one step beyond it the Infirmary buys.
                    spans = (duty_value,) + ((duty_value + 1,) if owns_active_infirmary else ())

                    # THE HANDS, EACH WITH THE POSITION ITS HIRE LEFT. See `_OrdinationHand`. A
                    # hired Infirmary buys the extra step and nothing else, so its hand carries
                    # the bonus span alone; a Mill hired this turn waives this turn's wheat.
                    hands = [
                        _OrdinationHand(state=state_for_turn, mill=owns_active_mill, spans=spans)
                    ]
                    for hired, after_hire in _action_hire_states(
                        state_for_turn, config, building_key="infirmary"
                    ):
                        hands.append(
                            _OrdinationHand(
                                state=after_hire,
                                mill=owns_active_mill,
                                spans=(duty_value + 1,),
                                hired_building_id="infirmary",
                                hired=hired,
                            )
                        )
                    for hired, after_hire in _action_hire_states(
                        state_for_turn, config, building_key="mill"
                    ):
                        hands.append(
                            _OrdinationHand(
                                state=after_hire,
                                mill=True,
                                spans=spans,
                                hired_building_id="mill",
                                hired=hired,
                            )
                        )

                    for hand in hands:
                        seat_in_hand = hand.state.player_state(state.active_player)
                        held = seat_in_hand.resources
                        hired_mill = hand.hired_building_id == "mill"
                        # ONE TRANSACTION, AND THE HAND SAYS WHETHER IT IS SPENT. A fee paid in
                        # the Bank's silver is in the hand's state, so the Bank is not asked
                        # again for the steps.
                        the_bank = (
                            _bank_source_available_this_turn(hand.state, config)
                            if allow_bank_modifier
                            else None
                        )
                        # A STEP COSTS A WHEAT AND THE WALK STOPS WHERE THE WHEAT DOES. The Mill
                        # waives the spending and not the holding, so with a Mill or without one
                        # the sequences are walked as far as the wheat the hand holds -- and then
                        # once more as far as its silver would carry them, where a Bank is in
                        # hand, for the sequences only the Bank can reach. Two walks and not
                        # one so that the turns come in the order they always have.
                        reaches = [held.wheat]
                        if the_bank is not None and held.silver > 0:
                            reaches.append(held.wheat + held.silver)
                        for reach in reaches:
                            walker = _player_state_with_wheat_delta(
                                seat_in_hand, wheat_delta=reach - held.wheat
                            )
                            if walker is None:
                                continue
                            for max_steps in hand.spans:
                                for step_sequence in legal_ordination_step_sequences(
                                    walker,
                                    max_steps=max_steps,
                                ):
                                    # THE BONUS SPAN IS ONLY THE STEP BEYOND THE DUTY VALUE. It
                                    # is walked to one more than the plain span and so holds
                                    # every shorter sequence as well, which the plain span has
                                    # already offered.
                                    if max_steps > duty_value and len(step_sequence) <= duty_value:
                                        continue
                                    if reach > held.wheat and len(step_sequence) <= held.wheat:
                                        continue
                                    for cost in ways_to_pay(
                                        held,
                                        wheat=len(step_sequence),
                                        tile_silver=silver_cost,
                                        mill=hand.mill,
                                        bank=the_bank is not None,
                                    ):
                                        # A MILL IS HIRED FOR WHAT IT WAIVES. Where the Bank has
                                        # bought every wheat there is nothing left to show, and
                                        # a turn read back refuses the hire for the same reason.
                                        if hired_mill and not cost.waived_wheat:
                                            continue
                                        action = FullTurnAction(
                                            origin=origin,
                                            route=route,
                                            selected_duty=duty_position,
                                            resolution=TurnResolutionType.ORDINATION,
                                            ordination_steps=step_sequence,
                                        )
                                        if hand.hired is not None:
                                            action = _with_action_hire(
                                                action,
                                                building_id=hand.hired_building_id,
                                                source=hand.hired,
                                            )
                                        actions.add_if_new(
                                            _with_the_banks_payment(action, cost, bank=the_bank)
                                        )
                elif TurnResolutionType.TAXATION in category_actions:
                    strength = _taxation_duty_strength_for_position(
                        state,
                        config,
                        player=state.active_player,
                        duty_position=duty_position,
                        sowed_vector=sowed_vector,
                        relation_context=duty_relation_context,
                    )
                    duty_value, silver_cost = duty_value_and_silver_cost(strength)
                    available_silver = player_resources.silver - silver_cost
                    if available_silver < 0:
                        continue
                    bonus_resource_types = _taxation_bonus_resource_types(
                        state,
                        config,
                        player=state.active_player,
                        sowed_vector=sowed_vector,
                        selected_duty=duty_position,
                        relation_context=duty_relation_context,
                    )
                    for step_1_resource in _TAXATION_RESOURCE_TYPES:
                        for step_2_resources in _taxation_bonus_resource_choices(
                            bonus_resource_types,
                            duty_value=duty_value,
                        ):
                            actions.append(
                                FullTurnAction(
                                    origin=origin,
                                    route=route,
                                    selected_duty=duty_position,
                                    resolution=TurnResolutionType.TAXATION,
                                    taxation_step1_resource=step_1_resource,
                                    taxation_step2_resources=step_2_resources,
                                )
                            )
                else:
                    for category_action in category_actions:
                        actions.extend(
                            _legal_action_variants_for_resolution(
                                state=state_for_turn,
                                config=config,
                                origin=origin,
                                route=route,
                                selected_duty=duty_position,
                                resolution=category_action,
                                silver_cost=silver_cost,
                            )
                        )
                for tithe_resource in tithe_resources_for_position(config, duty_position):
                    actions.append(
                        FullTurnAction(
                            origin=origin,
                            route=route,
                            selected_duty=duty_position,
                            resolution=TurnResolutionType.TITHE,
                            tithe_resource=tithe_resource,
                        )
                    )
                # AND NO SECOND SPELLING OF A HIRE PAID IN SILVER. The Bank's substitution on a
                # hire fee is recorded where every other hire payment is recorded, in
                # `hire_payments`, and is offered beside the Merchant's resource by
                # `_hire_payment_states`. There used to be a second pass here
                # that wrapped the same hire in `bank_payment_*` fields instead, which reached
                # seven buildings -- the seven whose hire an action happens to carry -- and left
                # the other fifteen unable to be paid for in silver at all. The fields that
                # remain are the Bank's other use: a duty's own costs.
                if route_option.building_id is not None:
                    for index in range(actions_before_duty, len(actions)):
                        action = actions[index]
                        if not isinstance(action, FullTurnAction):
                            continue
                        action = _with_route_option_fields(
                            action,
                            option=route_option,
                        )
                        actions[index] = action
    return actions.as_tuple()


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


def _confession_box_source_is_live_for_start_player_phase(
    state: GameState,
    source: BuildingAbilitySource,
) -> bool:
    if source.source_type not in {"own_active", "opponent_active_hire"}:
        return True
    live_round = building_live_round(state, _BUILDING_CONFESSION_BOX)
    if live_round is None:
        return True
    return is_building_live(state, _BUILDING_CONFESSION_BOX)


def _apply_setup_sow_action(
    state: GameState,
    action: SetupSowAction,
    config: GameConfig,
) -> TransitionResult:
    if state.game_over:
        raise TransitionValidationError("Cannot apply action: game is already over.")
    ensure_phase(state, expected=TurnPhase.SETUP_SOW, action_name="Setup sow action")
    if not state.setup_sow_required or state.setup_sow_complete:
        raise TransitionValidationError("Setup sow action is not legal in current setup state.")
    if action.origin != 0:
        raise TransitionValidationError("Setup sow origin must be city.")

    player = state.active_player
    if player in set(state.setup_sow_completed_by):
        raise TransitionValidationError("Active player already completed setup sow.")

    player_vector = state.player_vector(player)
    picked_up = player_vector[action.origin]
    if picked_up <= 0:
        raise TransitionValidationError("Setup sow requires at least one city acolyte.")
    ensure_route_length_matches(picked_up=picked_up, route_length=len(action.route))

    try:
        sowed_vector = sow_vector(player_vector, action.origin, action.route, config.board)
    except ValueError as exc:
        raise TransitionValidationError(str(exc)) from exc

    transition_action_id = action_id(action)
    route_numbers = "->".join(str(position) for position in action.route)
    route_names = readable_route(action.origin, action.route, positions=config.board.positions)
    events: list[GameEvent] = [
        GameEvent(
            event_type=EventType.SETUP_SOWING,
            actor=player,
            action_id=transition_action_id,
            details=make_event_details(
                source=action.origin,
                picked_up=picked_up,
                route=route_numbers,
                route_names=route_names,
            ),
        )
    ]

    state_after_sow = state.with_player_vector(player, sowed_vector)
    completed_by = (*state.setup_sow_completed_by, player)
    events.append(
        GameEvent(
            event_type=EventType.SETUP_SOW_COMPLETE,
            actor=player,
            action_id=transition_action_id,
            details=make_event_details(player=_player_label(player)),
        )
    )

    next_player = _next_incomplete_setup_player(
        state_after_sow,
        current_player=player,
        completed_by=completed_by,
    )
    if next_player is None:
        chosen_start_player = _require_start_player_for_setup_completion(state)
        next_state = replace(
            state_after_sow,
            setup_sow_complete=True,
            setup_sow_completed_by=tuple(completed_by),
            phase=TurnPhase.SOW,
            active_player=chosen_start_player,
        )
        events.append(
            GameEvent(
                event_type=EventType.SETUP_COMPLETE,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    start_player=_player_label(chosen_start_player),
                ),
            )
        )
    else:
        next_state = replace(
            state_after_sow,
            setup_sow_complete=False,
            setup_sow_completed_by=tuple(completed_by),
            phase=TurnPhase.SETUP_SOW,
            active_player=next_player,
        )
        events.append(
            GameEvent(
                event_type=EventType.SETUP_PLAYER_ADVANCE,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    from_player=_player_label(player),
                    to_player=_player_label(next_player),
                ),
            )
        )

    ensure_non_negative_resources(next_state)
    validate_building_state(next_state, config)
    ensure_valid_timing(next_state)
    ensure_valid_dummy_state(next_state)
    ensure_valid_special_activities_state(next_state)
    ensure_valid_setup_state(next_state)
    ensure_valid_start_player_confession_state(next_state)
    ensure_acolyte_conservation(state, next_state)
    ensure_dummy_acolyte_conservation(state, next_state)
    events.append(
        GameEvent(
            event_type=EventType.INVARIANT_CHECK,
            actor=player,
            action_id=transition_action_id,
            details=make_event_details(
                name="post_setup_sow",
                acolytes_conserved=True,
                serfs_non_negative=True,
                invariant_scope="all_players",
                **_invariant_workforce_details(next_state),
                dummy_north_group_total=next_state.dummy_acolytes.north_total,
                dummy_south_group_total=next_state.dummy_acolytes.south_total,
                dummy_total=next_state.dummy_total,
            ),
        )
    )
    return TransitionResult(state=next_state, events=tuple(events))


def _apply_full_turn_action(
    state: GameState,
    action: FullTurnAction,
    config: GameConfig,
) -> TransitionResult:
    if state.game_over:
        raise TransitionValidationError("Cannot apply action: game is already over.")
    ensure_phase(state, expected=TurnPhase.SOW, action_name="Full turn action")

    player = state.active_player
    turn_start_resources = state.player_state(player).resources
    resolution_resource_delta_baseline = turn_start_resources
    transition_action_id = action_id(action)
    state_for_sow = state
    duty_relation_context = _DutyRelationModifierContext(acting_player=player)
    pre_sowing_events: list[GameEvent] = list(state.turn_progress.events)

    wagon_yard_free_hire = _resolved_wagon_yard_free_hire_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )
    _validate_the_banks_hires_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )
    if wagon_yard_free_hire is not None:
        pre_sowing_events.append(
            _wagon_yard_free_hire_event(
                actor=player,
                action_id=transition_action_id,
                target_building_id=wagon_yard_free_hire.target_building_id,
                target_source=wagon_yard_free_hire.target_source,
                config=config,
            )
        )

    cloisters_route = _resolved_cloisters_route_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )
    kogge_source = _resolved_kogge_source_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )
    route_hires = tuple(
        source
        for source in (
            kogge_source,
            cloisters_route.source if cloisters_route is not None else None,
        )
        if source is not None and _is_hired_source(source)
    )
    # A FREE HIRE IS STILL A HIRE, so the building counts as used for the rest of the turn; what
    # it is not is paid for, so it is kept out of the loop that settles the fees.
    route_hired_buildings = frozenset(source.building_key for source in route_hires)
    route_hired_sources = tuple(
        source for source in route_hires if source.free_hire_enabler is None
    )
    for route_hire_source in route_hired_sources:
        try:
            state_for_sow, hire_payment = apply_building_hire_payment(
                state_for_sow,
                acting_player=player,
                source=route_hire_source,
            )
        except ValueError as exc:
            raise TransitionValidationError(str(exc)) from exc
        pre_sowing_events.append(
            _building_hired_event(
                source=route_hire_source,
                payment=hire_payment,
                actor=player,
                action_id=transition_action_id,
                config=config,
            )
        )
    if kogge_source is not None:
        pre_sowing_events.append(
            _kogge_route_bonus_event(
                actor=player,
                action_id=transition_action_id,
                route=action.route,
                config=config,
            )
        )
    if cloisters_route is not None:
        pre_sowing_events.append(
            _cloisters_route_bonus_event(
                actor=player,
                action_id=transition_action_id,
                omitted_location=cloisters_route.omitted_location,
                config=config,
            )
        )
    scriptorium_effective_acolyte = _resolved_scriptorium_effective_acolyte_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )
    if scriptorium_effective_acolyte is not None:
        pre_sowing_events.append(
            _scriptorium_effective_acolyte_bonus_event(
                actor=player,
                action_id=transition_action_id,
            )
        )
        duty_relation_context = replace(
            duty_relation_context,
            uses_scriptorium=True,
        )

    customs_house_taxation = _resolved_customs_house_taxation_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )
    if customs_house_taxation is not None:
        pre_sowing_events.append(
            _customs_house_taxation_bonus_event(
                actor=player,
                action_id=transition_action_id,
            )
        )
        duty_relation_context = replace(
            duty_relation_context,
            uses_customs_house=True,
        )

    bank_payment = _resolved_bank_payment_for_action(
        state=state,
        config=config,
        player=player,
        action=action,
    )
    if bank_payment is not None:
        pre_sowing_events.append(
            _bank_payment_bonus_event(
                actor=player,
                action_id=transition_action_id,
                replaced_resource=bank_payment.replaced_resource,
                silver_amount=bank_payment.silver_amount,
            )
        )

    player_vector = state_for_sow.player_vector(player)
    picked_up = player_vector[action.origin]
    if picked_up <= 0:
        raise TransitionValidationError("Sowing source must be occupied.")
    ensure_route_length_matches(picked_up=picked_up, route_length=len(action.route))

    try:
        sowed_vector = _sow_vector_with_optional_city_kogge(
            player_vector,
            origin=action.origin,
            route=action.route,
            board=config.board,
            allows_kogge_city_spokes=kogge_source is not None and kogge_source.usable,
            cloisters_omitted_location=(
                cloisters_route.omitted_location if cloisters_route is not None else None
            ),
            cloisters_with_kogge=(kogge_source is not None and cloisters_route is not None),
        )
    except ValueError as exc:
        raise TransitionValidationError(str(exc)) from exc

    state_after_sow = state_for_sow.with_player_vector(player, sowed_vector)
    ensure_selected_duty_has_acolyte(
        state_after_sow,
        player=player,
        duty_position=action.selected_duty,
    )

    sowing_details = {
        "source": action.origin,
        "picked_up": picked_up,
        "route": "->".join(str(position) for position in action.route),
    }
    if cloisters_route is not None:
        sowing_details["skipped"] = cloisters_route.omitted_location
        sowing_details["route_modifier"] = _ROUTE_BUILDING_CLOISTERS

    events: list[GameEvent] = [
        *pre_sowing_events,
        GameEvent(
            event_type=EventType.SOWING,
            actor=player,
            action_id=transition_action_id,
            details=make_event_details(**sowing_details),
        ),
    ]

    if action.resolution is TurnResolutionType.TITHE:
        duty_category = config.duty_category_for_position(action.selected_duty)
        # Pay what the ACTION says, and do not read the counter here for any purpose. On a
        # cornucopia the tile answers "any of three", so re-deriving would meet the wildcard a
        # second time and have to guess -- which is how the Merchant hire choice was thrown away
        # once already. An action naming wheat moves wheat even if the tile beneath it changed.
        if action.tithe_resource is None:
            raise TransitionValidationError(
                "A tithe must name the resource it gains; enumeration settles it."
            )
        if action.tithe_resource not in TITHE_RESOURCES:
            message = f"Unknown tithe resource {action.tithe_resource!r}."
            raise TransitionValidationError(message)
        player_state = state_after_sow.player_state(player)
        updated_state = state_after_sow.with_player_state(
            player,
            replace(
                player_state,
                resources=player_state.resources.add(**{action.tithe_resource: TITHE_GAIN}),
            ),
        )
        events.append(
            GameEvent(
                event_type=EventType.DUTY_RESOLUTION,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    duty_position=action.selected_duty,
                    duty_category=duty_category,
                    mode="tithe",
                    tithe_resource=action.tithe_resource,
                    recall=False,
                ),
            )
        )
        events.append(
            GameEvent(
                event_type=EventType.RESOURCE_DELTA,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    stone=TITHE_GAIN if action.tithe_resource == "stone" else 0,
                    silver=TITHE_GAIN if action.tithe_resource == "silver" else 0,
                    wheat=TITHE_GAIN if action.tithe_resource == "wheat" else 0,
                ),
            )
        )
    else:
        duty_category = config.duty_category_for_position(action.selected_duty)
        allowed_resolutions = action_options_for_duty_category(duty_category)
        if action.resolution not in allowed_resolutions:
            message = (
                f"Selected action {action.resolution.value} does not match "
                f"duty category {duty_category}."
            )
            raise TransitionValidationError(message)

        duty_reading = _duty_value_reading(
            state,
            config,
            player=player,
            selected_duty=action.selected_duty,
            resolution=action.resolution,
            sowed_vector=sowed_vector,
            relation_context=duty_relation_context,
        )
        strength = duty_reading.strength
        duty_value = duty_reading.duty_value
        silver_cost = duty_reading.silver_cost
        available_silver = state_after_sow.player_state(player).resources.silver
        ensure_affordable_minority(available_silver=available_silver, silver_cost=silver_cost)
        special_bonus_events: list[GameEvent] = []
        building_bonus_events: list[GameEvent] = []
        building_hired_events: list[GameEvent] = []
        construct_events: list[GameEvent] = []
        effective_duty_value = duty_value
        alms_house_bonus = 0
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID:
            alms_house_bonus = alms_house_duty_value_bonus_capacity(
                state_after_sow.player_state(player)
            )
            effective_duty_value += alms_house_bonus
        give_alms_resolution = None
        donate_building_alms_resolution = None
        alms_payment_actual_silver: int | None = None
        alms_payment_actual_wheat: int | None = None
        duty_deferred_event: GameEvent | None = None
        updated_building_market = state_after_sow.building_market
        state_after_resolution: GameState | None = None

        def _priced(*, stone: int = 0, wheat: int = 0) -> Price:
            """What this duty costs, with the tile's silver and the turn's Bank payment taken.

            THE ARITHMETIC IS `pilgrim.rules.payment`'S. Each duty that has a cost of its own used
            to subtract the Bank's silver and ask the Mill in its own lines; they name what the
            duty owes here and read what leaves the seat off the answer.
            """
            try:
                return price(
                    stone=stone,
                    wheat=wheat,
                    tile_silver=silver_cost,
                    bank_resource=None if bank_payment is None else bank_payment.replaced_resource,
                    bank_silver=0 if bank_payment is None else bank_payment.silver_amount,
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc

        if action.resolution is not TurnResolutionType.GIVE_ALMS_PAID and (
            action.alms_payment_silver != 0 or action.alms_payment_wheat != 0
        ):
            raise TransitionValidationError(
                "Only Give Alms actions may include Alms payment fields."
            )
        if (
            action.resolution is not TurnResolutionType.GIVE_ALMS_DONATE_BUILDING
            and action.donate_building_id is not None
        ):
            raise TransitionValidationError(
                "Only give_alms_donate_building actions may include donate_building_id."
            )
        if action.resolution is not TurnResolutionType.ORDINATION and action.ordination_steps:
            raise TransitionValidationError("Only ordination actions may include ordination_steps.")
        if action.resolution is not TurnResolutionType.TAXATION and (
            action.taxation_step1_resource is not None or action.taxation_step2_resources
        ):
            raise TransitionValidationError(
                "Only taxation actions may include taxation_step1_resource/taxation_step2_resources."
            )
        if action.resolution is not TurnResolutionType.ALLOCATION and action.allocation_moves:
            raise TransitionValidationError("Only Allocation actions may set allocation_moves.")
        if (
            action.resolution
            not in (
                TurnResolutionType.CONSTRUCT_ROAD_DEFERRED,
                TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED,
            )
            and action.construct_plan is not None
        ):
            raise TransitionValidationError(
                "Only Construct road-plan actions may include construct_plan."
            )
        if (
            action.resolution
            not in (
                TurnResolutionType.CONSTRUCT_BUILDING,
                TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED,
            )
            and action.construct_building_id is not None
        ):
            raise TransitionValidationError(
                "Only Construct building actions may include construct_building_id."
            )
        has_route_building_id = action.sow_route_building_id is not None
        has_secondary_route_building_id = action.sow_route_secondary_building_id is not None
        if action.sow_route_building_source is not None and not has_route_building_id:
            raise TransitionValidationError(
                "sow_route_building_source requires sow_route_building_id."
            )
        if (
            action.sow_route_secondary_building_source is not None
            and not has_secondary_route_building_id
        ):
            raise TransitionValidationError(
                "sow_route_secondary_building_source requires sow_route_secondary_building_id."
            )
        if has_secondary_route_building_id and not has_route_building_id:
            raise TransitionValidationError(
                "Secondary sow-route fields require primary sow-route building fields."
            )
        if action.sow_route_building_id is not None and action.sow_route_building_id not in (
            _ROUTE_BUILDING_KOGGE,
            _ROUTE_BUILDING_CLOISTERS,
        ):
            raise TransitionValidationError(
                "Only Kogge and Cloisters are supported for sow_route_building fields."
            )
        if (
            action.sow_route_secondary_building_id is not None
            and action.sow_route_secondary_building_id
            not in (_ROUTE_BUILDING_KOGGE, _ROUTE_BUILDING_CLOISTERS)
        ):
            raise TransitionValidationError(
                "Only Kogge and Cloisters are supported for secondary sow-route fields."
            )
        if (
            action.sow_route_building_id is not None
            and action.sow_route_secondary_building_id == action.sow_route_building_id
        ):
            raise TransitionValidationError(
                "sow-route primary and secondary building ids cannot be the same."
            )
        has_cloisters_route_modifier = (
            action.sow_route_building_id == _ROUTE_BUILDING_CLOISTERS
            or action.sow_route_secondary_building_id == _ROUTE_BUILDING_CLOISTERS
        )
        if not has_cloisters_route_modifier and action.sow_route_omitted_location is not None:
            raise TransitionValidationError(
                "sow_route_omitted_location requires a Cloisters sow-route modifier."
            )
        if has_cloisters_route_modifier and action.sow_route_omitted_location is None:
            raise TransitionValidationError(
                "Cloisters sow-route actions must set sow_route_omitted_location."
            )
        if action.sow_route_secondary_building_id is not None and not (
            action.sow_route_building_id == _ROUTE_BUILDING_KOGGE
            and action.sow_route_secondary_building_id == _ROUTE_BUILDING_CLOISTERS
        ):
            raise TransitionValidationError(
                "Combined sow-route actions must use primary Kogge and secondary Cloisters fields."
            )
        if (
            action.sow_route_building_id == _ROUTE_BUILDING_KOGGE
            and action.sow_route_omitted_location is not None
            and action.sow_route_secondary_building_id != _ROUTE_BUILDING_CLOISTERS
        ):
            raise TransitionValidationError("Kogge actions may not set sow_route_omitted_location.")
        has_bank_payment_modifier = action.bank_payment_building_id is not None
        if not has_bank_payment_modifier and any(
            field is not None
            for field in (
                action.bank_payment_building_source,
                action.bank_payment_replaced_resource,
                action.bank_payment_silver_amount,
            )
        ):
            raise TransitionValidationError(
                "Bank payment fields require bank_payment_building_id."
            )
        if has_bank_payment_modifier:
            if action.bank_payment_building_id != _BUILDING_BANK:
                raise TransitionValidationError(
                    "Only Bank is supported for bank_payment_building fields."
                )
            if action.bank_payment_replaced_resource not in _BANK_REPLACED_RESOURCES:
                replaced_text = ", ".join(_BANK_REPLACED_RESOURCES)
                raise TransitionValidationError(
                    f"Bank replaced resource must be one of: {replaced_text}."
                )
            amount = action.bank_payment_silver_amount
            if amount is None or amount <= 0:
                raise TransitionValidationError(
                    "Bank silver substitution amount must be at least 1."
                )
            if action.resolution not in (
                TurnResolutionType.ORDINATION,
                TurnResolutionType.CONSTRUCT_BUILDING,
                TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED,
            ):
                raise TransitionValidationError(
                    "Bank payment substitution is only supported for Ordination and Construct building actions."
                )
            # AND IT MAY BE PAID ON ANY WALK. This used to refuse a turn that also named the
            # Kogge or the Cloisters, as "deferred" -- one of six pairings the validator turned
            # away because the enumeration had been built one building at a time. Five of them
            # were pairs a seat can really hold, and none of the five was a rule: how the
            # acolytes moved, what they count as and who carries the majority are separate facts
            # from how the turn is paid. Ruled 27 December 2026; see `_legal_full_turn_actions`.
        has_scriptorium_effective_modifier = action.effective_acolyte_building_id is not None
        if (
            not has_scriptorium_effective_modifier
            and action.effective_acolyte_building_source is not None
        ):
            raise TransitionValidationError(
                "effective_acolyte_building_source requires effective_acolyte_building_id."
            )
        if has_scriptorium_effective_modifier:
            if action.effective_acolyte_building_id != _BUILDING_SCRIPTORIUM:
                raise TransitionValidationError(
                    "Only Scriptorium is supported for effective_acolyte_building fields."
                )
            if (
                action.effective_acolyte_building_source is not None
                and action.effective_acolyte_building_source != "own_active"
            ):
                raise TransitionValidationError(
                    "effective_acolyte_building_source may only name an own-active Scriptorium."
                )
        has_customs_house_taxation_modifier = action.taxation_majority_building_id is not None
        if (
            not has_customs_house_taxation_modifier
            and action.taxation_majority_building_source is not None
        ):
            raise TransitionValidationError(
                "taxation_majority_building_source requires taxation_majority_building_id."
            )
        if has_customs_house_taxation_modifier:
            if action.taxation_majority_building_id != _BUILDING_CUSTOMS_HOUSE:
                raise TransitionValidationError(
                    "Only Customs House is supported for taxation_majority_building fields."
                )
            if (
                action.taxation_majority_building_source is not None
                and action.taxation_majority_building_source != "own_active"
            ):
                raise TransitionValidationError(
                    "taxation_majority_building_source may only name an own-active Customs House."
                )
            if action.resolution is not TurnResolutionType.TAXATION:
                raise TransitionValidationError(
                    "Customs House Taxation modifier can only be used with taxation actions."
                )
            # AND THE BANK CANNOT MEET IT, WHICH IS WHY NOTHING HERE SAYS SO. The sixth pairing
            # the validator used to name was the Bank beside the Customs House. The Bank pays an
            # Ordination or a Construct and this building carries a Taxation -- the two checks on
            # the resolution above already make one turn holding both impossible.
        free_hire_fields = (
            action.free_hire_enabler_building_id,
            action.free_hire_target_building_id,
            action.free_hire_target_building_source,
        )
        free_hire_field_count = sum(field is not None for field in free_hire_fields)
        if free_hire_field_count not in (0, len(free_hire_fields)):
            raise TransitionValidationError(
                "free_hire_enabler_building_id, free_hire_target_building_id, and free_hire_target_building_source must be set together."
            )
        has_wagon_yard_free_hire_modifier = free_hire_field_count == len(free_hire_fields)
        if has_wagon_yard_free_hire_modifier:
            if action.free_hire_enabler_building_id != _BUILDING_WAGON_YARD:
                raise TransitionValidationError(
                    "Only Wagon Yard is supported for free_hire_enabler_building_id."
                )
            target_building_id = action.free_hire_target_building_id
            target_source = action.free_hire_target_building_source
            assert target_building_id is not None
            assert target_source is not None
            if target_building_id == _BUILDING_WAGON_YARD:
                raise TransitionValidationError("Wagon Yard cannot free its own hire.")
            if target_source in ("own_active", _player_label(player)):
                raise TransitionValidationError(
                    "Wagon Yard free-hire target source cannot be own active building."
                )
            opponent_labels = {_player_label(opponent) for opponent in _opponents(state, player)}
            if target_source != "market" and target_source not in opponent_labels:
                raise TransitionValidationError(
                    "Wagon Yard free-hire target source must be market or an opponent id."
                )
            if _wagon_yard_source_available_this_turn(state, config) is None:
                raise TransitionValidationError("Wagon Yard is unavailable in current state.")
            legal_target_sources = set(
                _wagon_yard_target_sources_for_building(
                    state,
                    config,
                    target_building_id=target_building_id,
                )
            )
            if target_source not in legal_target_sources:
                raise TransitionValidationError(
                    "Wagon Yard free-hire target source is unavailable in current state."
                )
            if (
                _action_hired_building_source_label(action, building_id=target_building_id)
                != target_source
            ):
                raise TransitionValidationError(
                    "Wagon Yard free-hire target must be the building this action hires, "
                    "from that source."
                )
            if target_building_id in dict(action.hire_payments):
                raise TransitionValidationError(
                    "Wagon Yard free-hire target cannot also record a hire payment."
                )
        hire_context = BuildingHireTurnContext()
        if (action.hired_building_id is None) != (action.hired_building_source is None):
            raise TransitionValidationError(
                "hired_building_id and hired_building_source must be set together."
            )
        if action.hired_building_id is not None:
            allowed_hire_buildings = _HIRED_BUILDINGS_BY_ACTION.get(action.resolution)
            if allowed_hire_buildings is None:
                raise TransitionValidationError("This action cannot include hired building fields.")
            if action.hired_building_id not in allowed_hire_buildings:
                expected_buildings = ", ".join(sorted(allowed_hire_buildings))
                raise TransitionValidationError(
                    "hired_building_id does not match action resolution expected building(s): "
                    f"{expected_buildings}."
                )
            if not can_hire_building_this_turn(
                hire_context,
                building_key=action.hired_building_id,
            ):
                raise TransitionValidationError(
                    "Same building cannot be hired more than once in one turn."
                )
            try:
                hire_context = record_hired_building_this_turn(
                    hire_context,
                    building_key=action.hired_building_id,
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc
        action_building_hires = _action_building_hire_ids(action)
        if len(action_building_hires) > 1:
            listed = ", ".join(action_building_hires)
            raise TransitionValidationError(
                "An action may hire at most one action building for its resolution; "
                f"got {listed}."
            )
        for building_id in _route_hired_building_ids(action):
            if not can_hire_building_this_turn(hire_context, building_key=building_id):
                raise TransitionValidationError(
                    "Same building cannot be hired more than once in one turn."
                )
            try:
                hire_context = record_hired_building_this_turn(
                    hire_context,
                    building_key=building_id,
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc
        if _action_declares_hire_for_building(action, _BUILDING_BANK):
            if not can_hire_building_this_turn(hire_context, building_key=_BUILDING_BANK):
                raise TransitionValidationError(
                    "Same building cannot be hired more than once in one turn."
                )
            try:
                hire_context = record_hired_building_this_turn(
                    hire_context,
                    building_key=_BUILDING_BANK,
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc
        if not validate_hire_sequence_for_turn(hire_context.hired_buildings):
            raise TransitionValidationError(
                "Same building cannot be hired more than once in one turn."
            )
        _validate_hire_payments_for_action(
            action,
            hired_buildings=hire_context.hired_buildings,
        )

        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID:
            required_mill_wheat = action.alms_payment_wheat
            mill_source = _resolved_mill_source_for_action(
                state=state_after_sow,
                config=config,
                player=player,
                action=action,
                required_wheat=required_mill_wheat,
                silver_cost=silver_cost,
                additional_silver_cost=action.alms_payment_silver,
                bank_payment=bank_payment,
            )
            # THE GIFT IS PRICED AS A DUTY'S WHEAT IS, for the one thing they share: a Mill waives
            # the spending of up to two wheat the seat holds. The Bank has no part in alms.
            alms_cost = price(wheat=required_mill_wheat, mill=mill_source is not None)
            mill_waiver = alms_cost.waived_wheat
            mill_actual_wheat_spent = alms_cost.wheat
            alms_payment_actual_silver = action.alms_payment_silver
            alms_payment_actual_wheat = action.alms_payment_wheat
            if mill_waiver:
                credited_wheat_waiver = min(action.alms_payment_wheat, mill_waiver)
                alms_payment_actual_wheat = action.alms_payment_wheat - credited_wheat_waiver
            state_for_give_alms = state_after_sow
            if mill_source is not None and _is_hired_source(mill_source):
                state_for_give_alms, hire_event = _settled_action_hire(
                    state_for_give_alms,
                    acting_player=player,
                    source=mill_source,
                    bank_payment=bank_payment,
                    action_id=transition_action_id,
                    config=config,
                )
                building_hired_events.append(hire_event)
            give_alms_player_state = state_for_give_alms.player_state(player)
            _refuse_a_mill_waiver_the_seat_cannot_hold(
                give_alms_player_state,
                alms_cost,
                what="Give Alms",
            )
            if mill_waiver:
                give_alms_player_state = replace(
                    give_alms_player_state,
                    resources=give_alms_player_state.resources.add(wheat=mill_waiver),
                )
            try:
                give_alms_resolution = resolve_give_alms(
                    give_alms_player_state,
                    duty_value=effective_duty_value,
                    payment=AlmsPayment(
                        silver=action.alms_payment_silver,
                        wheat=action.alms_payment_wheat,
                    ),
                    minority_silver_cost=silver_cost,
                    config=config.alms,
                    # HOW FAR UP THE TRACK THIS PLAYER MAY GO, WHICH IS A QUESTION ABOUT THE
                    # TABLE. The "1st" space above the last row holds one disc, so whether it is
                    # on offer depends on whether anybody is standing there -- and the resolver
                    # is handed one player's state and could not tell.
                    ceiling=alms_position_ceiling(state_for_give_alms, player, config.alms),
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc
            new_player_state = give_alms_resolution.player_state
            if alms_house_bonus:
                special_bonus_events.append(
                    GameEvent(
                        event_type=EventType.SPECIAL_ACTIVITY_BONUS,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            activity="alms_house",
                            action=action.resolution.value,
                            duty_value_bonus=alms_house_bonus,
                        ),
                    )
                )
            if mill_waiver:
                building_bonus_events.append(
                    GameEvent(
                        event_type=EventType.BUILDING_BONUS,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            building="mill",
                            action=action.resolution.value,
                            wheat_waived=mill_waiver,
                            required_wheat=required_mill_wheat,
                            actual_wheat_spent=mill_actual_wheat_spent,
                        ),
                    )
                )
            state_after_resolution = state_for_give_alms.with_player_state(player, new_player_state)
            resource_delta = _resource_delta_between(
                resolution_resource_delta_baseline,
                new_player_state.resources,
            )
            old_piety_position = state_after_sow.player_state(player).piety
            new_piety_position = state_after_sow.player_state(player).piety
        elif action.resolution is TurnResolutionType.GIVE_ALMS_DONATE_BUILDING:
            if not action.donate_building_id:
                raise TransitionValidationError(
                    "give_alms_donate_building action requires donate_building_id."
                )

            try:
                donated_player_state, donated_building = donate_active_building(
                    state_after_sow.player_state(player),
                    building_id=action.donate_building_id,
                    config=config,
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc

            if silver_cost:
                resources_after_silver_cost = donated_player_state.resources.add(
                    silver=-silver_cost
                )
                if resources_after_silver_cost.silver < 0:
                    raise TransitionValidationError(
                        "Donate building minority silver cost would overdraw silver."
                    )
                donated_player_state = replace(
                    donated_player_state,
                    resources=resources_after_silver_cost,
                )

            try:
                donate_building_alms_resolution = resolve_donate_building_alms(
                    donated_player_state,
                    config=config.alms,
                    # See the Give Alms call above: the final space is on offer only while it
                    # is empty, and that is not a fact one player's state carries.
                    ceiling=alms_position_ceiling(state_after_sow, player, config.alms),
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc

            new_player_state = donate_building_alms_resolution.player_state
            resource_delta = (0, -silver_cost, 0)
            old_piety_position = state_after_sow.player_state(player).piety
            new_piety_position = state_after_sow.player_state(player).piety
            special_bonus_events.append(
                GameEvent(
                    event_type=EventType.BUILDING_DONATION,
                    actor=player,
                    action_id=transition_action_id,
                    details=make_event_details(
                        building_id=donated_building.id,
                        building_name=donated_building.name,
                        donation_vp=donated_building.donation_vp,
                    ),
                )
            )
        elif action.resolution is TurnResolutionType.BUILD_ROADS_DEFERRED:
            # THE RESOLUTION NAMES ITSELF, rather than a literal that happened to match the
            # one in the hook and nothing else. Both said "build_roads" while this branch is
            # BUILD_ROADS_DEFERRED and the registry record says so too.
            road_engineer_bonus = road_engineer_duty_value_bonus_hook(
                state_after_sow.player_state(player),
                action_key=action.resolution.value,
            )
            effective_duty_value += road_engineer_bonus
            if road_engineer_bonus:
                special_bonus_events.append(
                    GameEvent(
                        event_type=EventType.SPECIAL_ACTIVITY_BONUS,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            activity="road_engineer",
                            action=action.resolution.value,
                            duty_value_bonus=road_engineer_bonus,
                        ),
                    )
                )

            new_player_state = state_after_sow.player_state(player)
            if silver_cost:
                new_resources = new_player_state.resources.add(silver=-silver_cost)
                if new_resources.silver < 0:
                    raise TransitionValidationError(
                        "Build Roads minority silver cost would overdraw silver."
                    )
                new_player_state = replace(new_player_state, resources=new_resources)

            resource_delta = (0, -silver_cost, 0)
            old_piety_position = state_after_sow.player_state(player).piety
            new_piety_position = state_after_sow.player_state(player).piety
            duty_deferred_event = GameEvent(
                event_type=EventType.DUTY_DEFERRED,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    duty_category="build_roads",
                    scaffold=(
                        "build_roads requires spatial road/shrine system; options are "
                        "build road/bridge/ford/shrine, upgrade road/bridge, "
                        "demolish road/bridge"
                    ),
                    effective_duty_value=effective_duty_value,
                    spent=False,
                ),
            )
        elif action.resolution is TurnResolutionType.CONSTRUCT_ROAD_DEFERRED:
            if not action.construct_plan:
                raise TransitionValidationError("Construct action requires construct_plan.")
            road_engineer_extra_roads = road_engineer_construct_extra_roads_bonus(
                state_after_sow.player_state(player),
            )
            allowed_construct_plans = _construct_road_only_plans(
                duty_value=duty_value,
                road_engineer_extra_roads=road_engineer_extra_roads,
            )
            if action.construct_plan not in allowed_construct_plans:
                raise TransitionValidationError(
                    "Illegal construct road plan for current duty value/special-activity state."
                )

            new_player_state = state_after_sow.player_state(player)
            if silver_cost:
                new_resources = new_player_state.resources.add(silver=-silver_cost)
                if new_resources.silver < 0:
                    raise TransitionValidationError(
                        "Construct minority silver cost would overdraw silver."
                    )
                new_player_state = replace(new_player_state, resources=new_resources)

            construct_extra_roads = _construct_plan_extra_road_count(action.construct_plan)
            if construct_extra_roads:
                bonus_details = {
                    "activity": "road_engineer",
                    "action": action.resolution.value,
                    "construct_extra_roads": construct_extra_roads,
                    "reason": "road included in plan",
                }
                if construct_extra_roads == 1:
                    bonus_details["construct_extra_road"] = True
                special_bonus_events.append(
                    GameEvent(
                        event_type=EventType.SPECIAL_ACTIVITY_BONUS,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(**bonus_details),
                    )
                )

            resource_delta = (0, -silver_cost, 0)
            old_piety_position = state_after_sow.player_state(player).piety
            new_piety_position = state_after_sow.player_state(player).piety
            duty_deferred_event = GameEvent(
                event_type=EventType.DUTY_DEFERRED,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    duty_category="construct",
                    scaffold=(
                        f"{_CONSTRUCT_ROAD_SCAFFOLD_TEXT}; requested plan: {action.construct_plan}"
                    ),
                ),
            )
        elif action.resolution is TurnResolutionType.CONSTRUCT_BUILDING:
            if not action.construct_building_id:
                raise TransitionValidationError(
                    "construct_building action requires construct_building_id."
                )
            if not is_building_live(state_after_sow, action.construct_building_id):
                live_round = building_live_round(state_after_sow, action.construct_building_id)
                raise TransitionValidationError(
                    "construct_building action requires a live market building: "
                    f"{action.construct_building_id} "
                    f"(round {state_after_sow.round_number}; live round {live_round})."
                )
            try:
                construct_definition = config.buildings.definition_by_id(
                    action.construct_building_id
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc
            stone_cost = construct_definition.stone_cost
            cost = _priced(stone=stone_cost)

            new_player_state = state_after_sow.player_state(player)
            if not _can_afford_resolution_costs(
                new_player_state,
                required_stone=cost.stone,
                required_silver=cost.silver,
            ):
                raise TransitionValidationError(
                    "Construct costs are not affordable for this action."
                )
            # THE BUILDING IS TAKEN FROM THE MARKET AT THE STONE ON ITS CARD, so the stone the
            # Bank bought is handed to the seat first and the silver that bought it is taken.
            if cost.bought("stone"):
                new_player_state = replace(
                    new_player_state,
                    resources=new_player_state.resources.add(stone=cost.bought("stone")),
                )
            if cost.silver:
                new_resources = new_player_state.resources.add(silver=-cost.silver)
                if new_resources.silver < 0:
                    raise TransitionValidationError(
                        "Construct minority silver cost would overdraw silver."
                    )
                new_player_state = replace(new_player_state, resources=new_resources)

            try:
                (
                    new_player_state,
                    updated_building_market,
                    constructed_building,
                ) = construct_building_from_market(
                    new_player_state,
                    building_id=action.construct_building_id,
                    building_market=updated_building_market,
                    config=config,
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc

            resource_delta = (-cost.stone, -cost.silver, 0)
            old_piety_position = state_after_sow.player_state(player).piety
            new_piety_position = state_after_sow.player_state(player).piety
            construct_events.append(
                GameEvent(
                    event_type=EventType.BUILDING_CONSTRUCTED,
                    actor=player,
                    action_id=transition_action_id,
                    details=make_event_details(
                        building_id=constructed_building.id,
                        building_name=constructed_building.name,
                        level=constructed_building.level,
                        stone_cost=stone_cost,
                        source="market",
                        active_buildings_count=len(
                            new_player_state.player_board_slots.active_buildings
                        ),
                        used_slots=used_player_board_slots(new_player_state),
                        slot_limit=config.buildings.player_board.building_and_cardinal_slot_limit,
                    ),
                )
            )
        elif action.resolution is TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED:
            if not action.construct_building_id:
                raise TransitionValidationError(
                    "construct_building_and_road_deferred requires construct_building_id."
                )
            if not is_building_live(state_after_sow, action.construct_building_id):
                live_round = building_live_round(state_after_sow, action.construct_building_id)
                raise TransitionValidationError(
                    "construct_building_and_road_deferred requires a live market building: "
                    f"{action.construct_building_id} "
                    f"(round {state_after_sow.round_number}; live round {live_round})."
                )
            if not action.construct_plan:
                raise TransitionValidationError(
                    "construct_building_and_road_deferred requires construct_plan."
                )
            if duty_value < 2:
                raise TransitionValidationError(
                    "construct_building_and_road_deferred requires duty value >= 2."
                )
            try:
                construct_definition = config.buildings.definition_by_id(
                    action.construct_building_id
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc
            stone_cost = construct_definition.stone_cost
            cost = _priced(stone=stone_cost)

            road_engineer_extra_roads = road_engineer_construct_extra_roads_bonus(
                state_after_sow.player_state(player),
            )
            allowed_construct_plans = _construct_building_plus_road_plans(
                duty_value=duty_value,
                road_engineer_extra_roads=road_engineer_extra_roads,
            )
            if action.construct_plan not in allowed_construct_plans:
                raise TransitionValidationError(
                    "Illegal construct road plan for building+road action."
                )

            new_player_state = state_after_sow.player_state(player)
            if not _can_afford_resolution_costs(
                new_player_state,
                required_stone=cost.stone,
                required_silver=cost.silver,
            ):
                raise TransitionValidationError(
                    "Construct costs are not affordable for this action."
                )
            # THE BUILDING IS TAKEN FROM THE MARKET AT THE STONE ON ITS CARD, so the stone the
            # Bank bought is handed to the seat first and the silver that bought it is taken.
            if cost.bought("stone"):
                new_player_state = replace(
                    new_player_state,
                    resources=new_player_state.resources.add(stone=cost.bought("stone")),
                )
            if cost.silver:
                new_resources = new_player_state.resources.add(silver=-cost.silver)
                if new_resources.silver < 0:
                    raise TransitionValidationError(
                        "Construct minority silver cost would overdraw silver."
                    )
                new_player_state = replace(new_player_state, resources=new_resources)

            try:
                (
                    new_player_state,
                    updated_building_market,
                    constructed_building,
                ) = construct_building_from_market(
                    new_player_state,
                    building_id=action.construct_building_id,
                    building_market=updated_building_market,
                    config=config,
                )
            except ValueError as exc:
                raise TransitionValidationError(str(exc)) from exc

            construct_extra_roads = _construct_plan_extra_road_count(action.construct_plan)
            if construct_extra_roads:
                bonus_details = {
                    "activity": "road_engineer",
                    "action": action.resolution.value,
                    "construct_extra_roads": construct_extra_roads,
                    "reason": "road included in plan",
                }
                if construct_extra_roads == 1:
                    bonus_details["construct_extra_road"] = True
                special_bonus_events.append(
                    GameEvent(
                        event_type=EventType.SPECIAL_ACTIVITY_BONUS,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(**bonus_details),
                    )
                )

            resource_delta = (-cost.stone, -cost.silver, 0)
            old_piety_position = state_after_sow.player_state(player).piety
            new_piety_position = state_after_sow.player_state(player).piety
            construct_events.append(
                GameEvent(
                    event_type=EventType.BUILDING_CONSTRUCTED,
                    actor=player,
                    action_id=transition_action_id,
                    details=make_event_details(
                        building_id=constructed_building.id,
                        building_name=constructed_building.name,
                        level=constructed_building.level,
                        stone_cost=stone_cost,
                        source="market",
                        active_buildings_count=len(
                            new_player_state.player_board_slots.active_buildings
                        ),
                        used_slots=used_player_board_slots(new_player_state),
                        slot_limit=config.buildings.player_board.building_and_cardinal_slot_limit,
                    ),
                )
            )
            duty_deferred_event = GameEvent(
                event_type=EventType.DUTY_DEFERRED,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    duty_category="construct",
                    scaffold=(
                        f"{_CONSTRUCT_ROAD_SCAFFOLD_TEXT}; requested plan: {action.construct_plan}"
                    ),
                ),
            )
        elif action.resolution is TurnResolutionType.ORDINATION:
            if not action.ordination_steps:
                raise TransitionValidationError(
                    "Ordination action must include at least 1 ordination step."
                )
            required_mill_wheat = len(action.ordination_steps)
            # THE BANK IS APPLIED BEFORE THE MILL, AND THE ORDER IS THE RULE RATHER THAN A DETAIL.
            #
            # IT USED TO BE THE OTHER WAY, AND THAT PUNISHED A SEAT FOR OWNING A MILL. The Mill
            # waived two wheat off the price and the Bank was only allowed to buy what the Mill
            # left, so a seat with an empty granary could not reach an Ordination the SAME SEAT
            # WITHOUT A MILL could have funded entirely in silver: the waiver it could not use
            # carried a holding requirement, and holding is the one thing silver cannot buy.
            # A building must never make a player worse off, so the Bank goes first.
            #
            # SO THE SENTENCE IS: the Bank's silver stands in for wheat the seat cannot show, the
            # Mill then discounts what remains, and the seat holds whatever the Bank did not buy.
            # Each wheat held saves a silver, and a seat holding none pays the ordinary price --
            # which is exactly what it would pay with no Mill at all.
            #
            # NOTHING THE OLD ORDER ACCEPTED MOVES, because the Bank could only ever buy what the
            # Mill left -- so at least two wheat were always still shown, so the waiver was always
            # the full two, and the arithmetic lands in the same place. What appears is the range
            # the old order could not express: the Bank buying into the waiver itself.
            #
            # THE ORDER ITSELF IS IN `pilgrim.rules.payment` NOW. What is left here is the reason
            # for two goes at one price: whether a Mill is in this turn at all depends on what is
            # still shown once the Bank has paid, so the duty is priced without one, the Mill is
            # resolved against that, and the same price is then read with it.
            cost = _priced(wheat=required_mill_wheat)
            bank_wheat_credit = cost.bought("wheat")
            # AND THE MILL IS ASKED ABOUT THE WHEAT THAT IS ACTUALLY SHOWN, so a Bank that covers
            # the whole cost leaves the Mill with nothing to do -- which also stops a seat hiring
            # a Mill that would waive nothing.
            mill_source = _resolved_mill_source_for_action(
                state=state_after_sow,
                config=config,
                player=player,
                action=action,
                required_wheat=cost.shown_wheat,
                silver_cost=silver_cost,
                bank_payment=bank_payment,
            )
            cost = cost.with_mill(mill_source is not None)
            mill_waiver = cost.waived_wheat
            ordination_source = _resolved_infirmary_source_for_action(
                state=state_after_sow,
                config=config,
                player=player,
                action=action,
                duty_value=duty_value,
                silver_cost=silver_cost,
                # THE WHEAT THIS TURN ACTUALLY SPENDS, which is after both the Bank and the
                # Mill: a seat whose silver covers the cost does not need the grain as well.
                ordination_wheat_cost=cost.wheat,
                mode="ordination",
                bank_payment=bank_payment,
            )
            ordination_cap_bonus = 1 if ordination_source is not None else 0
            max_ordination_steps = duty_value + ordination_cap_bonus
            if len(action.ordination_steps) > max_ordination_steps:
                raise TransitionValidationError(
                    "Ordination action includes more steps than effective duty value allows."
                )
            ordination_bonus = 1 if len(action.ordination_steps) > duty_value else 0
            if ordination_bonus:
                effective_duty_value += ordination_bonus
                building_bonus_events.append(
                    GameEvent(
                        event_type=EventType.BUILDING_BONUS,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            building="infirmary",
                            action=action.resolution.value,
                            duty_value_bonus=ordination_bonus,
                            extra_wheat_cost_paid=True,
                        ),
                    )
                )
            if mill_waiver:
                building_bonus_events.append(
                    GameEvent(
                        event_type=EventType.BUILDING_BONUS,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            building="mill",
                            action=action.resolution.value,
                            wheat_waived=mill_waiver,
                            required_wheat=required_mill_wheat,
                            # WHAT THE TURN ACTUALLY SPENT IN WHEAT, after the Bank's share and
                            # the Mill's waiver both. `required_wheat` stays the number the duty
                            # named, so the event still reads as "it asked for n, waived w, and
                            # this much grain actually left".
                            actual_wheat_spent=cost.wheat,
                        ),
                    )
                )

            state_for_ordination = state_after_sow
            new_player_state = state_for_ordination.player_state(player)
            hired_ordination_source = None
            if ordination_source is not None and _is_hired_source(ordination_source):
                hired_ordination_source = ordination_source
            elif mill_source is not None and _is_hired_source(mill_source):
                hired_ordination_source = mill_source
            if hired_ordination_source is not None:
                state_for_ordination, hire_event = _settled_action_hire(
                    state_for_ordination,
                    acting_player=player,
                    source=hired_ordination_source,
                    bank_payment=bank_payment,
                    action_id=transition_action_id,
                    config=config,
                )
                new_player_state = state_for_ordination.player_state(player)
                building_hired_events.append(hire_event)
            if not _can_afford_resolution_costs(
                new_player_state,
                required_silver=cost.silver,
                required_wheat=cost.wheat,
            ):
                raise TransitionValidationError(
                    "Ordination costs are not affordable for this action."
                )
            _refuse_a_mill_waiver_the_seat_cannot_hold(
                new_player_state,
                cost,
                what="Ordination",
            )
            if mill_waiver or bank_wheat_credit:
                new_player_state = replace(
                    new_player_state,
                    resources=new_player_state.resources.add(
                        wheat=(mill_waiver + bank_wheat_credit)
                    ),
                )
            remaining_no_wheat_steps = mill_waiver + bank_wheat_credit
            remaining_bank_paid_steps = bank_wheat_credit
            for step in action.ordination_steps:
                wheat_paid = 0 if remaining_no_wheat_steps > 0 else 1
                bank_silver_paid = 0
                if wheat_paid == 0 and remaining_bank_paid_steps > 0:
                    bank_silver_paid = 1
                try:
                    new_player_state = apply_ordination_step(new_player_state, step)
                except ValueError as exc:
                    raise TransitionValidationError(str(exc)) from exc
                if remaining_no_wheat_steps > 0:
                    remaining_no_wheat_steps -= 1
                if bank_silver_paid:
                    remaining_bank_paid_steps -= 1
                if step == ORDINATION_ORDAIN:
                    ordain_details = {
                        "step": ORDINATION_ORDAIN,
                        "from_pool": "village",
                        "to_pool": "abbey",
                        "unit": "serf",
                        "amount": 1,
                        "wheat_paid": wheat_paid,
                    }
                    if bank_silver_paid:
                        ordain_details["bank_silver_paid"] = bank_silver_paid
                    special_bonus_events.append(
                        GameEvent(
                            event_type=EventType.ORDINATION,
                            actor=player,
                            action_id=transition_action_id,
                            details=make_event_details(**ordain_details),
                        )
                    )
                elif step == ORDINATION_MISSION:
                    mission_details = {
                        "step": ORDINATION_MISSION,
                        "from_pool": "abbey",
                        "to_pool": "city",
                        "unit": "acolyte",
                        "amount": 1,
                        "wheat_paid": wheat_paid,
                    }
                    if bank_silver_paid:
                        mission_details["bank_silver_paid"] = bank_silver_paid
                    special_bonus_events.append(
                        GameEvent(
                            event_type=EventType.ORDINATION,
                            actor=player,
                            action_id=transition_action_id,
                            details=make_event_details(**mission_details),
                        )
                    )
                else:
                    raise TransitionValidationError(f"Unknown ordination step: {step}")

            if cost.silver:
                new_resources = new_player_state.resources.add(silver=-cost.silver)
                if new_resources.silver < 0:
                    raise TransitionValidationError(
                        "Ordination minority silver cost would overdraw silver."
                    )
                new_player_state = replace(new_player_state, resources=new_resources)

            state_after_resolution = state_for_ordination.with_player_state(
                player, new_player_state
            )
            resource_delta = _resource_delta_between(
                resolution_resource_delta_baseline,
                new_player_state.resources,
            )
            old_piety_position = state_after_sow.player_state(player).piety
            new_piety_position = state_after_sow.player_state(player).piety
        elif action.resolution is TurnResolutionType.TAXATION:
            step_1_resource = action.taxation_step1_resource
            if step_1_resource not in _TAXATION_RESOURCE_TYPES:
                raise TransitionValidationError(
                    "Taxation action requires taxation_step1_resource in: "
                    + ", ".join(_TAXATION_RESOURCE_TYPES)
                    + "."
                )

            bonus_resource_types = _taxation_bonus_resource_types(
                state,
                config,
                player=player,
                sowed_vector=sowed_vector,
                selected_duty=action.selected_duty,
                relation_context=duty_relation_context,
            )
            legal_step_2_choices = _taxation_bonus_resource_choices(
                bonus_resource_types,
                duty_value=effective_duty_value,
            )
            step_2_resources = tuple(action.taxation_step2_resources)
            if step_2_resources not in legal_step_2_choices:
                raise TransitionValidationError(
                    "Illegal taxation_step2_resources for current majority tiles and duty value."
                )

            stone_delta = 0
            silver_delta = -silver_cost
            wheat_delta = 0

            for resource in (step_1_resource, *step_2_resources):
                if resource == "stone":
                    stone_delta += 1
                elif resource == "silver":
                    silver_delta += 1
                elif resource == "wheat":
                    wheat_delta += 1
                else:
                    raise TransitionValidationError(f"Unknown taxation resource: {resource}")

            new_player_state = state_after_sow.player_state(player)
            new_resources = new_player_state.resources.add(
                stone=stone_delta,
                silver=silver_delta,
                wheat=wheat_delta,
            )
            if new_resources.stone < 0 or new_resources.silver < 0 or new_resources.wheat < 0:
                raise TransitionValidationError(
                    "Taxation resource update cannot overdraw resources."
                )
            new_player_state = replace(new_player_state, resources=new_resources)

            special_bonus_events.append(
                GameEvent(
                    event_type=EventType.TAXATION,
                    actor=player,
                    action_id=transition_action_id,
                    details=make_event_details(
                        step="step_1",
                        resource=step_1_resource,
                    ),
                )
            )
            if step_2_resources:
                special_bonus_events.append(
                    GameEvent(
                        event_type=EventType.TAXATION,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            step="step_2",
                            resources=",".join(step_2_resources),
                            no_bonus=False,
                        ),
                    )
                )
            else:
                special_bonus_events.append(
                    GameEvent(
                        event_type=EventType.TAXATION,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            step="step_2",
                            resources="",
                            no_bonus=True,
                        ),
                    )
                )

            resource_delta = (stone_delta, silver_delta, wheat_delta)
            old_piety_position = state_after_sow.player_state(player).piety
            new_piety_position = state_after_sow.player_state(player).piety
        elif action.resolution is TurnResolutionType.ALLOCATION:
            allocation_source = _resolved_infirmary_source_for_action(
                state=state_after_sow,
                config=config,
                player=player,
                action=action,
                duty_value=duty_value,
                silver_cost=silver_cost,
                mode="allocation",
                bank_payment=bank_payment,
            )
            chapter_house_source = _resolved_chapter_house_source_for_allocation(
                state=state_after_sow,
                config=config,
                player=player,
                action=action,
                silver_cost=silver_cost,
                bank_payment=bank_payment,
            )
            allocation_hire_source = next(
                (
                    source
                    for source in (allocation_source, chapter_house_source)
                    if source is not None and _is_hired_source(source)
                ),
                None,
            )
            if not _can_afford_resolution_costs(
                state_after_sow.player_state(player),
                required_silver=silver_cost,
                hired_source=allocation_hire_source,
            ):
                raise TransitionValidationError(
                    "Allocation hires plus duty costs are not affordable for this action."
                )
            chapter_house_active = chapter_house_source is not None
            allocation_special_activity_capacity = special_activity_capacity(
                chapter_house_active=chapter_house_active
            )
            allocation_bonus = 1 if allocation_source is not None else 0
            if allocation_bonus:
                effective_duty_value += allocation_bonus
                building_bonus_events.append(
                    GameEvent(
                        event_type=EventType.BUILDING_BONUS,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            building="infirmary",
                            action=action.resolution.value,
                            duty_value_bonus=allocation_bonus,
                        ),
                    )
                )
            if not action.allocation_moves:
                raise TransitionValidationError(
                    "Allocation action must include at least 1 allocation move."
                )
            if len(action.allocation_moves) > effective_duty_value:
                raise TransitionValidationError(
                    "Allocation action includes more moves than effective duty value allows."
                )

            state_for_allocation = state_after_sow
            new_player_state = state_for_allocation.player_state(player)
            if allocation_hire_source is not None:
                state_for_allocation, hire_event = _settled_action_hire(
                    state_for_allocation,
                    acting_player=player,
                    source=allocation_hire_source,
                    bank_payment=bank_payment,
                    action_id=transition_action_id,
                    config=config,
                )
                new_player_state = state_for_allocation.player_state(player)
                building_hired_events.append(hire_event)
            second_acolyte_placements = 0
            second_acolyte_destinations: list[str] = []
            for move in action.allocation_moves:
                destination_activity: str | None = None
                destination_count_before = 0
                if move.destination in SPECIAL_ACTIVITY_IDS:
                    destination_activity = move.destination
                    destination_count_before = special_activity_count(
                        new_player_state,
                        destination_activity,
                    )
                try:
                    new_player_state = apply_allocation_move_with_capacity(
                        new_player_state,
                        move,
                        capacity=allocation_special_activity_capacity,
                    )
                except ValueError as exc:
                    raise TransitionValidationError(str(exc)) from exc
                second_acolyte_placement = (
                    destination_activity is not None
                    and destination_count_before == 1
                    and special_activity_count(new_player_state, destination_activity) == 2
                )
                if second_acolyte_placement:
                    second_acolyte_placements += 1
                    if second_acolyte_placements > 1:
                        raise TransitionValidationError(
                            "Allocation may place a second acolyte on at most one special activity "
                            "per action."
                        )
                    if destination_activity is not None:
                        second_acolyte_destinations.append(destination_activity)
                special_bonus_events.append(
                    GameEvent(
                        event_type=EventType.ALLOCATION,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            from_pool=move.source,
                            to_pool=move.destination,
                            amount=1,
                        ),
                    )
                )

            if chapter_house_active:
                for destination_activity in second_acolyte_destinations:
                    # Chapter House bonus lines are for second acolytes that are still standing on
                    # their activity at action end, not for transient placements undone later in
                    # the same allocation.
                    if special_activity_count(new_player_state, destination_activity) != 2:
                        continue
                    building_bonus_events.append(
                        GameEvent(
                            event_type=EventType.BUILDING_BONUS,
                            actor=player,
                            action_id=transition_action_id,
                            details=make_event_details(
                                building="chapter_house",
                                action=action.resolution.value,
                                activity=destination_activity,
                                capacity=allocation_special_activity_capacity,
                                second_acolyte=True,
                            ),
                        )
                    )

            if silver_cost:
                new_resources = new_player_state.resources.add(silver=-silver_cost)
                if new_resources.silver < 0:
                    raise TransitionValidationError(
                        "Allocation minority silver cost would overdraw silver."
                    )
                new_player_state = replace(new_player_state, resources=new_resources)

            state_after_resolution = state_for_allocation.with_player_state(
                player, new_player_state
            )
            resource_delta = _resource_delta_between(
                resolution_resource_delta_baseline,
                new_player_state.resources,
            )
            old_piety_position = state_after_sow.player_state(player).piety
            new_piety_position = state_after_sow.player_state(player).piety
        else:
            if action.resolution in (
                TurnResolutionType.PRODUCE_WHEAT,
                TurnResolutionType.PRODUCE_STONE,
            ):
                produce_resource_bonus = 0
                selected_simple_source: BuildingAbilitySource | None = None
                if action.resolution is TurnResolutionType.PRODUCE_WHEAT:
                    wheat_bonus = produce_wheat_fields_bonus(state_after_sow.player_state(player))
                    selected_simple_source = _resolved_simple_bonus_source_for_action(
                        state=state_after_sow,
                        config=config,
                        player=player,
                        action=action,
                        building_key="well",
                        bank_payment=bank_payment,
                    )
                    well_bonus = 1 if selected_simple_source is not None else 0
                    produce_resource_bonus = wheat_bonus + well_bonus
                    total_wheat_gain = duty_value + produce_resource_bonus
                    combined_wheat_sources = ",".join(
                        source
                        for source, amount in (("fields", wheat_bonus), ("well", well_bonus))
                        if amount > 0
                    )
                    combined_wheat_amounts = ",".join(
                        str(amount) for amount in (wheat_bonus, well_bonus) if amount > 0
                    )
                    if wheat_bonus:
                        # The special-activity event carries the combined player sentence when both
                        # modifiers apply, so one gain is spoken once with both clauses.
                        fields_details: dict[str, int | str | bool] = {
                            "activity": "fields",
                            "action": action.resolution.value,
                            "wheat_bonus": wheat_bonus,
                            "base_amount": duty_value,
                            "total_amount": total_wheat_gain,
                        }
                        if well_bonus:
                            fields_details["player_bonus_sources"] = combined_wheat_sources
                            fields_details["player_bonus_amounts"] = combined_wheat_amounts
                        special_bonus_events.append(
                            GameEvent(
                                event_type=EventType.SPECIAL_ACTIVITY_BONUS,
                                actor=player,
                                action_id=transition_action_id,
                                details=make_event_details(**fields_details),
                            )
                        )
                    if selected_simple_source is not None:
                        well_details: dict[str, int | str | bool] = {
                            "building": "well",
                            "action": action.resolution.value,
                            "wheat_bonus": 1,
                            "base_amount": duty_value,
                            "total_amount": total_wheat_gain,
                        }
                        if wheat_bonus:
                            well_details["player_line_suppressed"] = True
                        building_bonus_events.append(
                            GameEvent(
                                event_type=EventType.BUILDING_BONUS,
                                actor=player,
                                action_id=transition_action_id,
                                details=make_event_details(**well_details),
                            )
                        )
                else:
                    stone_bonus = produce_stone_mason_bonus(state_after_sow.player_state(player))
                    selected_simple_source = _resolved_simple_bonus_source_for_action(
                        state=state_after_sow,
                        config=config,
                        player=player,
                        action=action,
                        building_key="quarry",
                        bank_payment=bank_payment,
                    )
                    quarry_bonus = 1 if selected_simple_source is not None else 0
                    produce_resource_bonus = stone_bonus + quarry_bonus
                    total_stone_gain = duty_value + produce_resource_bonus
                    combined_stone_sources = ",".join(
                        source
                        for source, amount in (
                            ("stone_mason", stone_bonus),
                            ("quarry", quarry_bonus),
                        )
                        if amount > 0
                    )
                    combined_stone_amounts = ",".join(
                        str(amount) for amount in (stone_bonus, quarry_bonus) if amount > 0
                    )
                    if stone_bonus:
                        stone_mason_details: dict[str, int | str | bool] = {
                            "activity": "stone_mason",
                            "action": action.resolution.value,
                            "stone_bonus": stone_bonus,
                            "base_amount": duty_value,
                            "total_amount": total_stone_gain,
                        }
                        if quarry_bonus:
                            stone_mason_details["player_bonus_sources"] = combined_stone_sources
                            stone_mason_details["player_bonus_amounts"] = combined_stone_amounts
                        special_bonus_events.append(
                            GameEvent(
                                event_type=EventType.SPECIAL_ACTIVITY_BONUS,
                                actor=player,
                                action_id=transition_action_id,
                                details=make_event_details(**stone_mason_details),
                            )
                        )
                    if selected_simple_source is not None:
                        quarry_details: dict[str, int | str | bool] = {
                            "building": "quarry",
                            "action": action.resolution.value,
                            "stone_bonus": 1,
                            "base_amount": duty_value,
                            "total_amount": total_stone_gain,
                        }
                        if stone_bonus:
                            quarry_details["player_line_suppressed"] = True
                        building_bonus_events.append(
                            GameEvent(
                                event_type=EventType.BUILDING_BONUS,
                                actor=player,
                                action_id=transition_action_id,
                                details=make_event_details(**quarry_details),
                            )
                        )
                # THE FEE IS PAID WHEN THE BUILDING IS HIRED, BEFORE THE ACTION. Ruled 28 December
                # 2026: no payment is delayed. The hire used to be settled after the duty had
                # paid out, so a seat with no wheat could hire the Well and pay its fee out of
                # the wheat the Well had just helped produce -- accepted, and never offered,
                # because the list of offers has always asked the stock as it stands.
                state_for_produce = state_after_sow
                if selected_simple_source is not None and _is_hired_source(selected_simple_source):
                    state_for_produce, hire_event = _settled_action_hire(
                        state_for_produce,
                        acting_player=player,
                        source=selected_simple_source,
                        bank_payment=bank_payment,
                        action_id=transition_action_id,
                        config=config,
                    )
                    building_hired_events.append(hire_event)
                try:
                    new_player_state, _produce_resource_delta = apply_produce_resolution(
                        state_for_produce.player_state(player),
                        resolution=action.resolution,
                        duty_value=duty_value + produce_resource_bonus,
                        silver_cost=silver_cost,
                    )
                except ValueError as exc:
                    raise TransitionValidationError(str(exc)) from exc
                old_piety_position = state_after_sow.player_state(player).piety
                new_piety_position = state_after_sow.player_state(player).piety
                state_after_resolution = state_for_produce.with_player_state(
                    player, new_player_state
                )
                resource_delta = _resource_delta_between(
                    resolution_resource_delta_baseline,
                    new_player_state.resources,
                )
            else:
                clerical_output_bonus = 0
                selected_simple_source = None
                if action.resolution is TurnResolutionType.CLERICAL_SILVERSMITH:
                    # BOTH SOURCES ARE SETTLED BEFORE EITHER IS PUBLISHED, which is how the
                    # produce branch does it and for the same reason: each event states what the
                    # action PAYS IN ALL, and the Engraver's event cannot say that while the
                    # Mint's bonus is still unknown. The order the two are published in is
                    # unchanged -- one event each, into the two lists they always went into.
                    engraver_bonus = clerical_silversmith_bonus(
                        state_after_sow.player_state(player)
                    )
                    selected_simple_source = _resolved_simple_bonus_source_for_action(
                        state=state_after_sow,
                        config=config,
                        player=player,
                        action=action,
                        building_key="mint",
                        bank_payment=bank_payment,
                    )
                    mint_bonus = 1 if selected_simple_source is not None else 0
                    clerical_output_bonus += engraver_bonus + mint_bonus
                    total_silver_gain = duty_value + engraver_bonus + mint_bonus
                    if engraver_bonus:
                        special_bonus_events.append(
                            GameEvent(
                                event_type=EventType.SPECIAL_ACTIVITY_BONUS,
                                actor=player,
                                action_id=transition_action_id,
                                details=make_event_details(
                                    activity="engraver",
                                    action=action.resolution.value,
                                    silver_bonus=engraver_bonus,
                                    base_amount=duty_value,
                                    total_amount=total_silver_gain,
                                ),
                            )
                        )
                    if mint_bonus:
                        building_bonus_events.append(
                            GameEvent(
                                event_type=EventType.BUILDING_BONUS,
                                actor=player,
                                action_id=transition_action_id,
                                details=make_event_details(
                                    building="mint",
                                    action=action.resolution.value,
                                    silver_bonus=mint_bonus,
                                    base_amount=duty_value,
                                    total_amount=total_silver_gain,
                                ),
                            )
                        )
                elif action.resolution is TurnResolutionType.CLERICAL_DEVOTION:
                    bonus = clerical_devotion_bonus(state_after_sow.player_state(player))
                    clerical_output_bonus += bonus
                    if bonus:
                        special_bonus_events.append(
                            GameEvent(
                                event_type=EventType.SPECIAL_ACTIVITY_BONUS,
                                actor=player,
                                action_id=transition_action_id,
                                details=make_event_details(
                                    activity="vestry",
                                    action=action.resolution.value,
                                    piety_bonus=bonus,
                                ),
                            )
                        )
                    selected_simple_source = _resolved_simple_bonus_source_for_action(
                        state=state_after_sow,
                        config=config,
                        player=player,
                        action=action,
                        building_key="chapel",
                        bank_payment=bank_payment,
                    )
                    if selected_simple_source is not None:
                        clerical_output_bonus += 1
                        building_bonus_events.append(
                            GameEvent(
                                event_type=EventType.BUILDING_BONUS,
                                actor=player,
                                action_id=transition_action_id,
                                details=make_event_details(
                                    building="chapel",
                                    action=action.resolution.value,
                                    piety_bonus=1,
                                ),
                            )
                        )
                # AND THE SAME FOR THE MINT AND THE CHAPEL: hired, and paid for, before the duty.
                state_for_clerical = state_after_sow
                if selected_simple_source is not None and _is_hired_source(selected_simple_source):
                    state_for_clerical, hire_event = _settled_action_hire(
                        state_for_clerical,
                        acting_player=player,
                        source=selected_simple_source,
                        bank_payment=bank_payment,
                        action_id=transition_action_id,
                        config=config,
                    )
                    building_hired_events.append(hire_event)
                try:
                    (
                        new_player_state,
                        resource_delta,
                        old_piety_position,
                        new_piety_position,
                    ) = apply_duty_effect(
                        state_for_clerical.player_state(player),
                        effect=effect_for_resolution(action.resolution),
                        duty_value=duty_value + clerical_output_bonus,
                        silver_cost=silver_cost,
                        piety_config=config.piety,
                    )
                except ValueError as exc:
                    raise TransitionValidationError(str(exc)) from exc
                state_after_resolution = state_for_clerical.with_player_state(
                    player, new_player_state
                )
                resource_delta = _resource_delta_between(
                    resolution_resource_delta_baseline,
                    new_player_state.resources,
                )

        if state_after_resolution is None:
            state_after_resolution = state_after_sow.with_player_state(player, new_player_state)
        new_player_state = state_after_resolution.player_state(player)
        post_effect_vector = new_player_state.workforce.mancala
        recalled = post_effect_vector[action.selected_duty]
        recalled_vector = list(post_effect_vector)
        recalled_vector[0] += recalled
        recalled_vector[action.selected_duty] = 0

        updated_state = state_after_resolution
        updated_state = updated_state.with_player_vector(player, tuple(recalled_vector))
        updated_state = updated_state.with_building_market(updated_building_market)

        piety_position_delta = new_piety_position - old_piety_position
        old_piety_vp = score_piety(old_piety_position, config.piety)
        new_piety_vp = score_piety(new_piety_position, config.piety)
        piety_vp_delta = new_piety_vp - old_piety_vp

        events.append(
            GameEvent(
                event_type=EventType.DUTY_RESOLUTION,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    duty_position=action.selected_duty,
                    duty_category=duty_category,
                    strength=strength.value,
                    duty_value=duty_value,
                    effective_duty_value=effective_duty_value,
                    silver_cost=silver_cost,
                    effect=action.resolution.value,
                ),
            )
        )
        duty_value_building_bonus_events = [
            event for event in building_bonus_events if _is_duty_value_building_bonus_event(event)
        ]
        allocation_capacity_building_bonus_events = [
            event
            for event in building_bonus_events
            if _is_allocation_capacity_building_bonus_event(event)
        ]
        output_building_bonus_events = [
            event
            for event in building_bonus_events
            if (
                not _is_duty_value_building_bonus_event(event)
                and not _is_allocation_capacity_building_bonus_event(event)
            )
        ]
        events.extend(building_hired_events)
        events.extend(duty_value_building_bonus_events)
        events.extend(allocation_capacity_building_bonus_events)
        events.extend(output_building_bonus_events)
        events.extend(special_bonus_events)
        if duty_deferred_event is not None and not construct_events:
            events.append(duty_deferred_event)
        events.append(
            GameEvent(
                event_type=EventType.RESOURCE_DELTA,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    stone=resource_delta[0],
                    silver=resource_delta[1],
                    wheat=resource_delta[2],
                ),
            )
        )
        events.extend(construct_events)
        if duty_deferred_event is not None and construct_events:
            events.append(duty_deferred_event)

        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID:
            if give_alms_resolution is None:
                raise TransitionValidationError("Missing Give Alms resolution payload.")
            alms_payment_details = {
                "silver": action.alms_payment_silver,
                "wheat": action.alms_payment_wheat,
                "minority_silver_cost": silver_cost,
            }
            if (
                alms_payment_actual_silver is not None
                and alms_payment_actual_wheat is not None
                and (
                    alms_payment_actual_silver != action.alms_payment_silver
                    or alms_payment_actual_wheat != action.alms_payment_wheat
                )
            ):
                alms_payment_details.update(
                    {
                        "credited_silver": action.alms_payment_silver,
                        "credited_wheat": action.alms_payment_wheat,
                        "actual_paid_silver": alms_payment_actual_silver,
                        "actual_paid_wheat": alms_payment_actual_wheat,
                    }
                )
            events.append(
                GameEvent(
                    event_type=EventType.ALMS_PAYMENT,
                    actor=player,
                    action_id=transition_action_id,
                    details=make_event_details(**alms_payment_details),
                )
            )
            events.append(
                GameEvent(
                    event_type=EventType.ALMS_PROGRESS,
                    actor=player,
                    action_id=transition_action_id,
                    details=make_event_details(
                        old_row=give_alms_resolution.old_position,
                        new_row=give_alms_resolution.new_position,
                    ),
                )
            )
            # IN THE ORDER THE ROWS WERE CROSSED, questions among rewards. A move crossing 4
            # and then 6 asks about 4 before 6 pays out, and the log says so.
            for outcome in give_alms_resolution.threshold_outcomes:
                if outcome.pending:
                    events.append(
                        GameEvent(
                            event_type=EventType.ALMS_THRESHOLD_PENDING,
                            actor=player,
                            action_id=transition_action_id,
                            details=make_event_details(
                                threshold=outcome.threshold,
                                reward=outcome.reward_key,
                            ),
                        )
                    )
                    continue
                events.append(
                    GameEvent(
                        event_type=EventType.ALMS_THRESHOLD_REWARD,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            threshold=outcome.threshold,
                            reward=outcome.reward_key,
                            moved=outcome.moved,
                            description=outcome.description,
                        ),
                    )
                )
        elif action.resolution is TurnResolutionType.GIVE_ALMS_DONATE_BUILDING:
            if donate_building_alms_resolution is None:
                raise TransitionValidationError(
                    "Missing give_alms_donate_building Alms resolution payload."
                )
            events.append(
                GameEvent(
                    event_type=EventType.ALMS_PROGRESS,
                    actor=player,
                    action_id=transition_action_id,
                    details=make_event_details(
                        old_row=donate_building_alms_resolution.old_position,
                        new_row=donate_building_alms_resolution.new_position,
                    ),
                )
            )
            # IN THE ORDER THE ROWS WERE CROSSED, questions among rewards. A move crossing 4
            # and then 6 asks about 4 before 6 pays out, and the log says so.
            for outcome in donate_building_alms_resolution.threshold_outcomes:
                if outcome.pending:
                    events.append(
                        GameEvent(
                            event_type=EventType.ALMS_THRESHOLD_PENDING,
                            actor=player,
                            action_id=transition_action_id,
                            details=make_event_details(
                                threshold=outcome.threshold,
                                reward=outcome.reward_key,
                            ),
                        )
                    )
                    continue
                events.append(
                    GameEvent(
                        event_type=EventType.ALMS_THRESHOLD_REWARD,
                        actor=player,
                        action_id=transition_action_id,
                        details=make_event_details(
                            threshold=outcome.threshold,
                            reward=outcome.reward_key,
                            moved=outcome.moved,
                            description=outcome.description,
                        ),
                    )
                )
        elif piety_position_delta != 0:
            events.append(
                GameEvent(
                    event_type=EventType.PIETY_DELTA,
                    actor=player,
                    action_id=transition_action_id,
                    details=make_event_details(
                        amount_gained=piety_position_delta,
                        old_piety_position=old_piety_position,
                        new_piety_position=new_piety_position,
                        old_piety_vp=old_piety_vp,
                        new_piety_vp=new_piety_vp,
                        piety_vp_delta=piety_vp_delta,
                    ),
                )
            )

        events.append(
            GameEvent(
                event_type=EventType.ACOLYTE_RECALL,
                actor=player,
                action_id=transition_action_id,
                details=make_event_details(
                    duty_position=action.selected_duty,
                    recalled=recalled,
                ),
            )
        )

    hired_buildings = route_hired_buildings
    if wagon_yard_free_hire is not None:
        # AND THE WAGON YARD IS SPENT BY IT. See `_buildings_spent_by_step` for the same record on
        # the committed-step side: one free hire is the whole effect, and the turn has to say it
        # is gone.
        hired_buildings = hired_buildings | {_BUILDING_WAGON_YARD}
    if hired_buildings:
        updated_state = replace(
            updated_state,
            turn_progress=replace(
                updated_state.turn_progress,
                used_buildings=updated_state.turn_progress.used_buildings | hired_buildings,
            ),
        )

    if not updated_state.game_over:
        _validate_transition_state(state, updated_state, config)
        events.append(
            _post_transition_invariant_event(
                actor=player,
                action_id=transition_action_id,
                state=updated_state,
                name="post_resolution",
            )
        )
        window_progress = replace(
            updated_state.turn_progress,
            events=tuple(events),
            resolution_committed=True,
        )
        return TransitionResult(
            state=replace(updated_state, turn_progress=window_progress),
            events=tuple(events),
        )

    return _complete_turn_after_resolution(
        updated_state,
        config,
        actor=player,
        action_id=transition_action_id,
        events=events,
        conservation_before=state,
    )


def _apply_oblate_action(
    state: GameState,
    action: OblateAction,
    config: GameConfig,
) -> TransitionResult:
    """Apply the forced turn of a seat that cannot sow.

    NOTHING IS SOWN AND NO DUTY IS RESOLVED, because the Oblate replaces the turn rather than
    standing in for its move. No duty value is taken and nothing is collected.

    THE RESOLUTION IS COMMITTED AND THE PRESS IS LEFT. Committing is what ends the turn in the
    sense the rulebook means -- `turn_steps` then offers nothing, so nothing may be used or hired
    -- while `legal_actions` already answers a committed resolution with End Turn, so the seat
    still confirms. That press costs no code here; it is the one the engine already offers.
    """
    player = state.active_player
    player_state = state.players[player]
    if state.phase is not TurnPhase.SOW:
        raise TransitionValidationError("Oblate is only legal during a sow phase.")
    if state.turn_progress.resolution_committed:
        raise TransitionValidationError("Oblate cannot follow a committed resolution.")
    if not seat_is_short(player_state):
        raise TransitionValidationError(
            "Oblate is only legal for a seat with no acolytes in the City or on a Duty."
        )

    oblate_action_id = action_id(action)
    updated_player, outcome = apply_oblate(player_state)
    updated_state = state.with_player_state(player, updated_player)

    events = [
        GameEvent(
            event_type=EventType.ACOLYTE_SHORTAGE,
            actor=player,
            action_id=oblate_action_id,
            details=make_event_details(
                outcome=outcome,
                abbey_before=player_state.workforce.abbey,
                village_before=player_state.workforce.village,
            ),
        )
    ]
    _validate_transition_state(state, updated_state, config)
    events.append(
        _post_transition_invariant_event(
            actor=player,
            action_id=oblate_action_id,
            state=updated_state,
            name="post_oblate",
        )
    )
    window_progress = replace(
        updated_state.turn_progress,
        events=tuple(events),
        resolution_committed=True,
    )
    return TransitionResult(
        state=replace(updated_state, turn_progress=window_progress),
        events=tuple(events),
    )


def _apply_end_turn_action(
    state: GameState,
    action: EndTurnAction,
    config: GameConfig,
) -> TransitionResult:
    if state.game_over:
        raise TransitionValidationError("Cannot apply action: game is already over.")
    ensure_phase(state, expected=TurnPhase.SOW, action_name="End turn action")
    if not state.turn_progress.resolution_committed:
        raise TransitionValidationError(
            "End turn action is only legal after a resolution has been committed."
        )
    return _complete_turn_after_resolution(
        state,
        config,
        actor=state.active_player,
        action_id=action_id(action),
        events=[],
        conservation_before=state,
    )


def _validate_transition_state(
    before_state: GameState,
    next_state: GameState,
    config: GameConfig,
) -> None:
    ensure_non_negative_resources(next_state)
    validate_building_state(next_state, config)
    ensure_valid_timing(next_state)
    ensure_valid_dummy_state(next_state)
    ensure_valid_special_activities_state(next_state)
    ensure_valid_setup_state(next_state)
    ensure_valid_start_player_confession_state(next_state)
    ensure_acolyte_conservation(before_state, next_state)
    ensure_dummy_acolyte_conservation(before_state, next_state)


def _post_transition_invariant_event(
    *,
    actor: PlayerId,
    action_id: str,
    state: GameState,
    name: str,
) -> GameEvent:
    return GameEvent(
        event_type=EventType.INVARIANT_CHECK,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            name=name,
            acolytes_conserved=True,
            serfs_non_negative=True,
            invariant_scope="all_players",
            **_invariant_workforce_details(state),
            dummy_north_group_total=state.dummy_acolytes.north_total,
            dummy_south_group_total=state.dummy_acolytes.south_total,
            dummy_total=state.dummy_total,
        ),
    )


def _complete_turn_after_resolution(
    state: GameState,
    config: GameConfig,
    *,
    actor: PlayerId,
    action_id: str,
    events: list[GameEvent],
    conservation_before: GameState,
) -> TransitionResult:
    """Pass a resolved turn, including round/season effects, from either turn path."""
    try:
        timing_result = advance_timing(
            state,
            config.timing,
            action_id=action_id,
        )
    except ValueError as exc:
        raise TransitionValidationError(str(exc)) from exc

    next_state = timing_result.state
    if timing_result.round_ended:
        completed_round_number = timing_result.completed_round_number
        if completed_round_number is None:
            completed_round_number = next_state.timing.round_number
        next_state, round_end_events = _resolve_round_end_phases(
            next_state,
            config,
            actor=actor,
            action_id=action_id,
            completed_round_number=completed_round_number,
        )
        events.extend(round_end_events)
        if not next_state.game_over:
            events.append(
                _turn_advance_event(
                    actor=actor,
                    action_id=action_id,
                    from_player=actor,
                    to_player=next_state.active_player,
                )
            )
    else:
        events.extend(timing_result.events)

    _validate_transition_state(conservation_before, next_state, config)
    events.append(
        _post_transition_invariant_event(
            actor=actor,
            action_id=action_id,
            state=next_state,
            name="post_turn",
        )
    )
    return TransitionResult(state=next_state, events=tuple(events))


def _resolve_round_end_phases(
    state: GameState,
    config: GameConfig,
    *,
    actor: PlayerId,
    action_id: str,
    completed_round_number: int,
) -> tuple[GameState, tuple[GameEvent, ...]]:
    events: list[GameEvent] = []
    next_state = state

    # RoundEndStep.EXCESS_CAP
    next_state, excess_events = apply_excess_resource_caps(
        next_state,
        actor=actor,
        action_id=action_id,
    )
    events.extend(excess_events)

    # RoundEndStep.ROUND_ADVANCE -- first half.
    #
    # THE SHIP IS HOW THE ROUND IS COUNTED, not a step beside the round. Its position is
    # kept because the season ends and both game ends are read off it, and advancing it is
    # the same event as advancing the round -- told twice in the engine and once at a real
    # table, where the marker IS the round counter. The two halves stay apart in code only
    # because a game end can land between them.
    from_ship = next_state.ship_position
    to_ship = advance_ship_position(from_ship, config.ship)
    next_state = next_state.with_ship_position(to_ship)
    next_state = next_state.with_completed_rounds(next_state.completed_rounds + 1)
    # AND IT SAYS WHERE THE MARKER WENT AND NOT WHAT IT LANDED ON. Two flags here read six
    # positions named in `configs/ship.json` as the pilgrimage sites, against the four a dealt game
    # has: on the printed deal they fired at the ends of rounds 4, 8, 13, 17, 21 and 26 while the
    # seasons scored at the ends of 6, 13, 19 and 26. The season end names the site it scored, in
    # the event just below this one.
    events.append(
        GameEvent(
            event_type=EventType.SHIP_ADVANCE,
            actor=actor,
            action_id=action_id,
            details=make_event_details(
                from_position=from_ship,
                to_position=to_ship,
                completed_rounds=next_state.completed_rounds,
            ),
        )
    )

    # AND THE ROUND JUST FINISHED MAY HAVE BEEN THE LAST ONE THERE IS.
    #
    # THE SHIP COMES BACK TO THE SITE IT WAS SET UP ON, AND THAT IS THE FOURTH SEASON END. A game
    # is `max_rounds` rounds and the ship is how they are counted: it stands on the first hex in
    # round 1 and moves one hex per round, so after the last round it has gone all the way round
    # and arrived back where it started. A season ends when a round MOVES the ship onto a site --
    # which never happens to the starting one during play, because the game is set up on it -- so
    # this arrival is the one season end the engine never reached, and the fourth of the four.
    #
    # IT USED TO END AT THE FOURTH SITE INSTEAD, wherever the roll had put that: round 20 on the
    # printed deal and round 21 at seed 1, five or six rounds short. Three seasons scored and the
    # fourth never did.
    #
    # AND THE SCORING COMES AFTER THE LAST ROUND'S TURNS, because the arrival is what ends the
    # round rather than what opens it. Nothing follows it: there is no next round to advance to,
    # no merchant to move and no start player to name.
    if completed_round_number >= config.timing.max_rounds:
        # RoundEndStep.ALMS_SEASON_END, for the fourth and last time.
        alms_result = resolve_alms_season_end(
            next_state,
            config.alms,
            actor=actor,
            action_id=action_id,
            round_number=completed_round_number,
            season_site_index=_starting_site_index(next_state),
        )
        next_state = alms_result.state
        events.extend(alms_result.events)
        # RoundEndStep.DUMMY_SEASON_MOVE, at the fourth season end as at the other three. The
        # groups are part of the season end and the sequence carves out no exception for the last
        # one, so the board a finished game is read from is the one the rules leave on the table.
        next_state, dummy_events = move_dummy_acolytes_end_of_season(
            next_state,
            actor=actor,
            action_id=action_id,
        )
        events.extend(dummy_events)
        # AND THE SEASON IS NOT ADVANCED PAST THE LAST ONE. `resolve_season_end` means "move into
        # the next season", and there is no fifth: the fourth has just been scored and the game is
        # over. Called here it left every finished game reading `season_number = 5`.
        next_state = next_state.with_game_over(True)
        events.append(
            GameEvent(
                event_type=EventType.GAME_END,
                actor=actor,
                action_id=action_id,
                details=make_event_details(
                    reason=(
                        "the ship returned to the Pilgrimage Site it started on after "
                        f"{config.timing.max_rounds} rounds"
                    )
                ),
            )
        )
        return next_state, tuple(events)

    # AND THERE IS NO SECOND READING OF THE SHIP'S RETURN. Two more blocks here used to end the
    # game on it, by counting the ship's own steps against `configs/ship.json`'s path length rather
    # than the rounds against `max_rounds`, and one of them had to be skipped when the next round
    # was a pilgrimage round so that the season could score before the game stopped. The return is
    # now read once, above, where it scores and ends the game together.

    # RoundEndStep.ROUND_ADVANCE -- second half, and the one the players see.
    next_state = resolve_round_end(next_state, config.timing)
    events.append(
        GameEvent(
            event_type=EventType.ROUND_ADVANCE,
            actor=actor,
            action_id=action_id,
            details=make_event_details(
                from_round=completed_round_number,
                to_round=next_state.timing.round_number,
            ),
        )
    )

    # RoundEndStep.ALMS_SEASON_END, and RoundEndStep.DUMMY_SEASON_MOVE after it.
    season_site_index = _pilgrimage_site_index_for_round(next_state)
    if season_site_index is not None:
        alms_result = resolve_alms_season_end(
            next_state,
            config.alms,
            actor=actor,
            action_id=action_id,
            round_number=next_state.timing.round_number,
            season_site_index=season_site_index,
        )
        next_state = alms_result.state
        events.extend(alms_result.events)
        # RoundEndStep.DUMMY_SEASON_MOVE.
        #
        # THE REARMOST OF EACH GROUP LEAPS ITS OWN FILE and lands on the next tile that group does
        # not already hold. It asks nothing about anybody else: not the other group, and not the
        # players' own acolytes, who are what the neutral groups are on the wheel to contest.
        #
        # SO THE WHOLE MARCH FOLLOWS FROM THE TABLE SIZE. Three per group at two players and two
        # at three, seeded clockwise from north and south, each group advancing one tile a season
        # -- the same four moves in every game of that size, which is what pins them in
        # tests/test_dummy.py.
        #
        # MEASURED BEFORE IT WAS WIRED, over sixteen whole games: 128 season moves, none of which
        # landed on the other group, and 75 of which landed on a tile where real acolytes stood.
        # Read as "unoccupied by anybody" the move would have had nowhere to go at all in 34 of
        # the 128, which is the reading this one is not.
        next_state, dummy_events = move_dummy_acolytes_end_of_season(
            next_state,
            actor=actor,
            action_id=action_id,
        )
        events.extend(dummy_events)
        next_state = resolve_season_end(next_state, config.timing)
        # AND THE SEASON THAT ENDS HERE DOES NOT END THE GAME, which it used to.
        #
        # THE FOURTH SITE IS NOT THE END OF THE TRACK. A game ran until the season-end of the
        # fourth pilgrimage site and stopped, wherever on the board that site had fallen -- round
        # 20 on the printed deal and round 21 at seed 1, five or six rounds short of the 26 a game
        # holds. The sites are dealt around a loop of 26 hexes and the last of them is the one the
        # ship starts on, reached again on the ship's own twenty-sixth move; the rounds after the
        # third site are rounds like any other.
        #
        # SO THE GAME ENDS WHEN THE ROUNDS RUN OUT, below, and this block only scores.

    # RoundEndStep.MERCHANT_ADVANCE
    if config.merchant.advance_at_round_end:
        from_duty = current_merchant_duty(next_state, config)
        next_merchant_position = advance_merchant_position(
            next_state.merchant_board_position,
            config,
        )
        next_state = next_state.with_merchant_board_position(next_merchant_position)
        to_duty = current_merchant_duty(next_state, config)
        current_resource = current_merchant_resource(next_state, config)
        events.append(
            _merchant_advance_event(
                actor=actor,
                action_id=action_id,
                from_duty=from_duty,
                to_duty=to_duty,
                to_position=merchant_position_name(next_merchant_position, config),
                current_resource=current_resource,
            )
        )

    # RoundEndStep.TRADE_ROUTE_INCOME
    next_state, trade_route_income_events = resolve_trade_route_income(
        next_state,
        config=config,
        actor=actor,
        action_id=action_id,
    )
    events.extend(trade_route_income_events)

    # RoundEndStep.CONFESSION_BOXES, then RoundEndStep.FIRST_PLAYER_MARKER, and the turn ends
    # in RoundEndStep.START_PLAYER_SELECTION. These are the only steps that stop and wait --
    # ROUND_END_SEQUENCE says which, and everything above runs start to finish right here.
    #
    # Nothing here needs to be resumable, which is why this pauses cheaply: steps 1 to 6 finish
    # before the first question is asked, so no half-run pipeline is ever left standing. What IS
    # carried across the pauses is the cursor -- who has yet to answer, and who has bought the two
    # piety -- and that lives on the state beside the setup-sow cursor it is modelled on.
    #
    # The boxes come before the marker because what they buy is the marker. Awarding it first and
    # asking afterwards would be asking players to pay for a decision already made.
    confessing_state = begin_start_player_confession(next_state, config=config)
    if confessing_state is not None:
        events.append(
            GameEvent(
                event_type=EventType.CONFESSION_BOX_PHASE,
                actor=actor,
                action_id=action_id,
                details=make_event_details(
                    first_player=confessing_state.active_player.name.lower(),
                    turn_order=",".join(
                        player.name.lower() for player in start_player_confession_order(next_state)
                    ),
                ),
            )
        )
        return confessing_state, tuple(events)

    next_state, marker_events, _ = award_first_player_marker(
        next_state,
        config=config,
        actor=actor,
        action_id=action_id,
    )
    events.extend(marker_events)
    return next_state, tuple(events)


def _pilgrimage_site_index_for_round(state: GameState) -> int | None:
    return _pilgrimage_site_index_for_round_number(state, state.timing.round_number)


def _pilgrimage_site_index_for_round_number(state: GameState, round_number: int) -> int | None:
    if not state.pilgrimage_rounds:
        return None
    for index, pilgrimage_round in enumerate(state.pilgrimage_rounds, start=1):
        if round_number == pilgrimage_round:
            return index
    return None


def _starting_site_index(state: GameState) -> int:
    """Which of the four sites the game was set up on, which is the one scored on the return.

    IT IS THE FIRST IN SITE ORDER, which is the map's -- NW, NE, SE, SW -- and the NW site is the
    one the rounds are normalised against. A game with no pilgrimage metadata has no sites to
    number and the season end is scored against the first all the same, which is what every other
    reader of this list does with an empty one.
    """
    return 1



def _turn_advance_event(
    *,
    actor: PlayerId,
    action_id: str,
    from_player: PlayerId,
    to_player: PlayerId,
) -> GameEvent:
    return GameEvent(
        event_type=EventType.TURN_ADVANCE,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            from_player=from_player.name.lower(),
            to_player=to_player.name.lower(),
        ),
    )


def _player_label(player: PlayerId) -> str:
    return player.name.lower()


def _next_incomplete_setup_player(
    state: GameState,
    *,
    current_player: PlayerId,
    completed_by: tuple[PlayerId, ...],
) -> PlayerId | None:
    turn_order = tuple(PlayerId(index) for index in range(state.player_count))
    completed_set = set(completed_by)
    if set(turn_order).issubset(completed_set):
        return None
    current_index = turn_order.index(current_player)
    for offset in range(1, len(turn_order) + 1):
        candidate = turn_order[(current_index + offset) % len(turn_order)]
        if candidate not in completed_set:
            return candidate
    return None


def _require_start_player_for_setup_completion(state: GameState) -> PlayerId:
    """Setup sow cannot finish into normal play until somebody has been chosen to begin."""
    if state.start_player is None:
        raise TransitionValidationError(
            "Setup sow cannot complete before a start player has been chosen."
        )
    return state.start_player


def _legal_start_turn_relocation_steps(
    state: GameState,
    config: GameConfig,
) -> tuple[BuildingRelocationStep, ...]:
    return (
        *_legal_dormitory_relocation_steps(state, config),
        *_legal_inquisition_relocation_steps(state, config),
    )


def _legal_modifier_building_hire_steps(
    state: GameState,
    config: GameConfig,
) -> tuple[BuildingActivationStep, ...]:
    """Return the paid hires that make a modifier usable this turn."""
    after_resolution = state.turn_progress.resolution_committed
    steps: list[BuildingActivationStep] = []
    for building_id in _HIRED_MODIFIER_BUILDING_IDS:
        if after_resolution and building_id not in HIRE_WINDOW_BUILDING_IDS[
            HIRE_WINDOW_END_OF_TURN
        ]:
            # SEE `_apply_building_activation_step`: a modifier that boosts a duty action has
            # nothing to boost once that action is resolved, and only the Bank -- which pays
            # rather than boosts -- is named in the end-of-turn window.
            continue
        # AND THE WAGON YARD IS NOT AMONG THEM ANY MORE, though it is in the modifier list: its
        # effect is a free hire, so paying to hire it is paying for the thing that means not
        # paying, and whatever it then frees could have been paid for directly at the same price.
        # See NOT_HIRED_AT_ALL. Its own effect reaches a turn through `_hire_payment_states`,
        # which offers a hire it settles beside the hires the player pays for, and needs no step
        # of its own.
        if building_id in _NOT_HIRED_AT_ALL:
            continue
        source = _activatable_building_source(state, config, building_key=building_id)
        if source is None or not _is_hired_source(source):
            continue
        for hire_source, _state_after_hire in _hire_payment_states(state, config, source):
            # AND A PAID BANK HIRE IS A STEP LIKE ANY OTHER AGAIN. It was kept off this list
            # while the only thing a hired Bank could pay for was the duty costs on the action
            # that hired it, where offering it as a step as well would have been the same hire
            # twice. Now that its silver can settle any hire fee, including the fees of the
            # buildings a turn hires BEFORE its action, the step is the only way a seat that
            # does not own a Bank can reach one in time -- and it is the one way, because the
            # action no longer hires a Bank of its own.
            steps.append(
                BuildingActivationStep(
                    building_id=building_id,
                    source=_hired_building_source_label(hire_source),
                    hire_payment=_building_source_hire_payment(hire_source),
                )
            )
    return tuple(steps)


def _legal_hire_for_the_turn_steps(
    state: GameState,
    config: GameConfig,
) -> tuple[BuildingActivationStep, ...]:
    """The hires of a building the rest of the turn will put to work, each paid as it is taken.

    ONE STEP FOR EACH WAY OF SETTLING THE FEE, from the one place that knows them:
    `_hire_payment_states` hands back the Merchant's resource, the Bank's silver and the hire the
    Wagon Yard settles, and drops whichever the seat cannot meet.

    BEFORE THE DUTY ACTION AND NOT AFTER IT. Every one of these does its work in the sow or in the
    action, so a hire taken once the action is resolved would be a fee paid for nothing the turn
    can still do -- the same reason a modifier's hire stops there.

    AND ONLY A HIRE. A seat that holds the building has nothing to take and nothing to pay, so
    there is no step for it, which is what keeps these out of the owner's corner on a board.
    """
    if state.turn_progress.resolution_committed:
        return ()
    steps: list[BuildingActivationStep] = []
    for building_id in sorted(_BUILDINGS_HIRED_FOR_THE_TURN):
        source = _activatable_building_source(state, config, building_key=building_id)
        if source is None or not _is_hired_source(source):
            continue
        for hire_source, _state_after_hire in _hire_payment_states(state, config, source):
            steps.append(
                BuildingActivationStep(
                    building_id=building_id,
                    source=_hired_building_source_label(hire_source),
                    hire_payment=_building_source_hire_payment(hire_source),
                )
            )
    return tuple(steps)


def _hired_by_a_step_this_turn(
    state: GameState,
    *,
    acting_player: PlayerId,
    building_key: str,
) -> bool:
    """Whether the seat taking its turn has already hired this building, and paid, in a step.

    READ OFF `used_buildings`, WHERE EVERY MODIFIER'S HIRE HAS ALWAYS BEEN READ: its own name there
    means "paid for, and therefore mine for the rest of the turn". Nothing else writes one of
    these nine there while the turn is still open -- a full turn folds its route hires in only as
    it commits -- which is why the question stops at the resolution.
    """
    if acting_player != state.active_player:
        return False
    if building_key in _TRADE_BUILDING_IDS or building_key in _RELOCATION_BUILDING_IDS:
        # AND A BUILDING THAT TRADES IS IN HAND FROM ITS HIRE. `used_buildings` cannot be asked:
        # for these four a name there means the trade has been made. The hire's own event says
        # it was hired, on either side of the duty action -- a trade may be made after it as
        # well as before. What ends it is the trade, and that is `used_buildings`' to say where
        # a step is offered or taken; nothing here has to say it a second time.
        #
        # AND THE THREE THAT MOVE AN ACOLYTE ARE IN HAND THE SAME WAY, for the same reason: a
        # name in `used_buildings` means the move has been made. Which end of the turn the move
        # belongs to is the relocation's own to refuse, and it does.
        return building_key in state.turn_progress.hired_buildings
    return (
        building_key in _BUILDINGS_HIRED_FOR_THE_TURN
        and not state.turn_progress.resolution_committed
        and building_key in state.turn_progress.used_buildings
    )


def _source_this_turn(
    state: GameState,
    config: GameConfig,
    *,
    acting_player: PlayerId,
    building_key: str,
) -> BuildingAbilitySource:
    """How a player may reach a building's ability, counting a hire this turn has already paid for.

    A BUILDING HIRED IN A STEP IS IN HAND UNTIL THE TURN ENDS. The fee is paid and the hire is
    recorded, so everything that asks about it afterwards -- every enumerator and every check --
    is told what it is told of a building the seat holds: usable, nothing to pay, nothing to
    name. One answer in one place, so the sow, the duty action and the two of them together need
    no case of their own for it, and a turn after the hire is spelled exactly as its owner's is.

    WHY NOT IN `building_ability_source` ITSELF. That one answers about a position and is read by
    boards, recorders and the round end, which describe a hire rather than use it; see
    `building_ability_in_turn` for the same division from the other side.
    """
    source = building_ability_source(
        state,
        config,
        acting_player=acting_player,
        building_key=building_key,
    )
    if not _hired_by_a_step_this_turn(
        state, acting_player=acting_player, building_key=building_key
    ):
        return source
    return BuildingAbilitySource(
        building_key=building_key,
        source_type="own_active",
        owner=_player_label(acting_player),
        usable=True,
    )


def _legal_dormitory_relocation_steps(
    state: GameState,
    config: GameConfig,
) -> tuple[BuildingRelocationStep, ...]:
    source = _activatable_building_source(state, config, building_key="dormitory")
    if source is None:
        return ()
    return tuple(
        BuildingRelocationStep(
            building_id="dormitory",
            source=_own_or_hired_building_source_label(hire_source),
            selected_position=duty_position,
            hire_payment=_building_source_hire_payment(hire_source),
        )
        for hire_source, state_after_hire in _hire_payment_states(state, config, source)
        for duty_position in config.duty_positions()
        if state_after_hire.player_vector(state.active_player)[duty_position] > 0
    )


def _legal_inquisition_relocation_steps(
    state: GameState,
    config: GameConfig,
) -> tuple[BuildingRelocationStep, ...]:
    source = _activatable_building_source(state, config, building_key="inquisition")
    if source is None:
        return ()
    city_position = config.board.index_for_name("city")
    return tuple(
        BuildingRelocationStep(
            building_id="inquisition",
            source=_own_or_hired_building_source_label(hire_source),
            selected_position=duty_position,
            hire_payment=_building_source_hire_payment(hire_source),
        )
        for hire_source, state_after_hire in _hire_payment_states(state, config, source)
        if state_after_hire.player_vector(state.active_player)[city_position] > 0
        for duty_position in config.duty_positions()
    )


def _legal_relocation_building_hire_steps(
    state: GameState,
    config: GameConfig,
) -> tuple[BuildingActivationStep, ...]:
    """The hire of a building that moves an acolyte, as a step of its own, paid when it is taken.

    ONE STEP FOR EACH WAY OF SETTLING THE FEE THAT LEAVES SOMEBODY TO MOVE, exactly as a building
    that trades is hired: the ways come from `_hire_payment_states`, and which of them leave a
    move is asked by taking the hire and looking, through the function that applies it, so the
    offer and the refusal cannot come apart.

    AT THE END OF THE TURN THE MOVE BELONGS TO. The Dormitory and the Inquisition before the
    turn is resolved, the Library after it -- and that too is the applying function's to say,
    so all three are asked and the ones at the wrong end are turned away there.

    AND ONLY A HIRE. A seat that holds the building, or has hired it this turn, has nothing to
    take and nothing to pay; it is turned away by the function that applies one.
    """
    steps: list[BuildingActivationStep] = []
    for building_id in sorted(_RELOCATION_BUILDING_IDS):
        source = _activatable_building_source(state, config, building_key=building_id)
        if source is None:
            continue
        for hire_source, _state_after_hire in _hire_payment_states(state, config, source):
            step = BuildingActivationStep(
                building_id=building_id,
                source=_hired_building_source_label(hire_source),
                hire_payment=_building_source_hire_payment(hire_source),
            )
            try:
                _apply_building_activation_step(state, config, step)
            except TransitionValidationError:
                continue
            steps.append(step)
    return tuple(steps)


def _library_end_turn_targets(config: GameConfig) -> tuple[int | str, ...]:
    return (*config.duty_positions(), _LIBRARY_ABBEY_TARGET)


def _legal_library_relocation_steps(
    state: GameState,
    config: GameConfig,
) -> tuple[BuildingRelocationStep, ...]:
    source = _activatable_building_source(state, config, building_key="library")
    if source is None:
        return ()
    city_position = config.board.index_for_name("city")
    return tuple(
        BuildingRelocationStep(
            building_id="library",
            source=_own_or_hired_building_source_label(hire_source),
            selected_position=target,
            hire_payment=_building_source_hire_payment(hire_source),
        )
        for hire_source, state_after_hire in _hire_payment_states(state, config, source)
        if state_after_hire.player_vector(state.active_player)[city_position] > 0
        for target in _library_end_turn_targets(config)
    )


# EACH RELOCATING BUILDING'S OWN MOVES, BY NAME, for the one place that asks "could this building
# move anybody from here": the hire that must leave somebody to move.
_RELOCATIONS_BY_BUILDING: dict[
    str, Callable[[GameState, GameConfig], tuple[BuildingRelocationStep, ...]]
] = {
    "dormitory": _legal_dormitory_relocation_steps,
    "inquisition": _legal_inquisition_relocation_steps,
    "library": _legal_library_relocation_steps,
}


def _relocate_one_acolyte_in_mancala_vector(
    vector: tuple[int, ...],
    *,
    from_position: int,
    to_position: int,
) -> tuple[int, ...]:
    if from_position < 0 or from_position >= len(vector):
        raise ValueError(f"Invalid from_position: {from_position}")
    if to_position < 0 or to_position >= len(vector):
        raise ValueError(f"Invalid to_position: {to_position}")
    if vector[from_position] <= 0:
        raise ValueError("Cannot relocate acolyte from an empty mancala position.")

    updated = list(vector)
    updated[from_position] -= 1
    updated[to_position] += 1
    return tuple(updated)


def _legal_sow_routes_for_origin(
    state: GameState,
    config: GameConfig,
    *,
    origin: int,
    picked_up: int,
) -> tuple[_SowRouteOption, ...]:
    routes: list[_SowRouteOption] = []
    if picked_up <= 0:
        return ()

    for kogge_source, state_after_kogge_hire in _route_building_source_variants(
        state,
        config,
        building_id=_ROUTE_BUILDING_KOGGE,
    ):
        # ONE SPELLING PER SET OF PLACEMENTS, here as well as in the Cloisters variants. Kogge
        # opens the City spokes both ways, which puts cycles in the graph: 624 of the 1,612 walks
        # it allows on this board are a second order of placements already walked. The Cloisters
        # variants are deduped by `route_variant_key`; a Kogge-only sow has no variant, because
        # the kept route IS the walk, so it is deduped here.
        routes.extend(
            _SowRouteOption(
                route=route,
                state=state_after_kogge_hire,
                building_id=_ROUTE_BUILDING_KOGGE,
                source=kogge_source,
            )
            for route in one_spelling_per_outcome(
                route
                for route in kogge_sow_routes(
                    origin=origin,
                    picked_up=picked_up,
                    board=config.board,
                )
                if _route_requires_kogge_for_origin_route(
                    origin=origin,
                    route=route,
                    board=config.board,
                )
            )
        )

    # AND A PLAIN SOW TOO, THOUGH NO COMMITTED SCENARIO SHOWS IT. Up to six acolytes a plain
    # walk's placements determine its order on this board -- the ring runs one way and the spokes
    # run inward -- which is why the corpus shows second spellings only under the Cloisters. From
    # seven the ring comes back on itself and they appear: 1 at seven, 8 at eight, 20 at nine.
    # A stack that large is a late-game position, which is where finding 6 found groups with no
    # tile given up at all.
    routes.extend(
        _SowRouteOption(route=route, state=state)
        for route in one_spelling_per_outcome(
            normal_sow_routes(
                origin=origin,
                picked_up=picked_up,
                board=config.board,
            )
        )
    )
    routes.extend(
        _legal_cloisters_route_options(
            state,
            config,
            origin=origin,
            picked_up=picked_up,
        )
    )
    routes.extend(
        _legal_combined_kogge_cloisters_route_options(
            state,
            config,
            origin=origin,
            picked_up=picked_up,
        )
    )
    return tuple(routes)


def _route_building_source_variants(
    state: GameState,
    config: GameConfig,
    *,
    building_id: str,
) -> tuple[tuple[BuildingAbilitySource, GameState], ...]:
    """Return action-carried route sources with the stock each candidate has left to spend."""
    source = _activatable_building_source(state, config, building_key=building_id)
    if source is None:
        return ()
    if source.source_type == "own_active":
        return ((source, state),)
    return _hire_payment_states(state, config, source)


def _modifier_building_source_available_this_turn(
    state: GameState,
    config: GameConfig,
    *,
    building_id: str,
) -> BuildingAbilitySource | None:
    """Resolve a modifier that is owned now or was explicitly hired this turn."""
    source = _source_this_turn(
        state,
        config,
        acting_player=state.active_player,
        building_key=building_id,
    )
    if source.usable and source.source_type == "own_active":
        return source
    if building_id in state.turn_progress.used_buildings and (
        _is_hired_source(source)
        or (
            source.reason in {"insufficient_resource", "merchant_resource_none"}
            and source.payable_to is not None
        )
    ):
        # The completed activation paid the source before the action space was generated. The
        # post-payment ability lookup may now call it unaffordable, but it remains available for
        # the rest of this turn precisely because that activation was committed.
        return replace(
            source,
            source_type=(
                "live_market_hire" if source.payable_to == "bank" else "opponent_active_hire"
            ),
            usable=True,
            reason="",
        )
    return None


def _activation_is_free_with_wagon_yard(
    state: GameState,
    config: GameConfig,
    *,
    building_id: str,
    source: BuildingAbilitySource,
) -> bool:
    """Whether the Wagon Yard would settle this building's hire instead of the player.

    ANY LIVE BUILDING, WHICH IS WHAT THE CARD SAYS. There used to be a list of nine buildings
    here and the answer was no for everything outside it. The list was both too small -- it never
    named the routes, the conversions or the relocations, all of which are hired the ordinary way
    -- and wrong about four of the nine it did name, which it listed as supported while no action
    could ever carry them. The question now is the one an ordinary hire asks: is this building
    reachable as a hire at all, counting a refusal that is only about price. Which buildings
    satisfy that is the eligibility `building_ability_source` already answers, and this function
    does not second-guess it.

    A REFUSAL ABOUT PRICE STILL COUNTS, because paying nothing is the whole effect. A refusal
    about anything else -- donated, not live, already yours, nobody holding it -- is a refusal the
    Wagon Yard cannot lift, and `payable_to` being set is how a price refusal says so.
    """
    if building_id == _BUILDING_WAGON_YARD:
        # IT CANNOT FREE ITS OWN HIRE, and since piece one it cannot be hired at all. See
        # NOT_HIRED_AT_ALL.
        return False
    return (
        (
            _is_hired_source(source)
            or (
                source.reason in {"insufficient_resource", "merchant_resource_none"}
                and source.payable_to is not None
            )
        )
        and _wagon_yard_source_available_this_turn(state, config) is not None
    )


def _source_restored_as_hireable(source: BuildingAbilitySource) -> BuildingAbilitySource:
    """The same source with a price refusal lifted, so it reads as the hire it would have been.

    It says nothing about who pays. A source restored this way still enumerates its paid variants
    -- which will be dropped for want of the resource -- and it is `_hire_payment_states` that
    adds the one variant the Wagon Yard settles.
    """
    if _is_hired_source(source):
        return source
    return replace(
        source,
        source_type=("live_market_hire" if source.payable_to == "bank" else "opponent_active_hire"),
        usable=True,
        reason="",
    )


def _source_hired_for_free_wagon_yard(source: BuildingAbilitySource) -> BuildingAbilitySource:
    """The source as the Wagon Yard's free hire leaves it: hireable, costing nothing, and marked.

    THE PRICE GOES AS WELL AS THE REFUSAL. Everything that reads a hire's cost reads
    `hire_resource` and `hire_cost` -- what a turn can still afford, how much wheat an Ordination
    has left -- and a free hire that kept the Merchant's price would have those readers subtract a
    payment nobody makes. There is no resource to name, which is the same thing
    `free_hire_enabler` says in the other direction.
    """
    return replace(
        _source_restored_as_hireable(source),
        hire_resource=None,
        hire_cost=0,
        hire_resource_chosen=False,
        free_hire_enabler=_BUILDING_WAGON_YARD,
    )


def _source_hired_with_the_banks_silver(source: BuildingAbilitySource) -> BuildingAbilitySource:
    """The source as the Bank's silver leaves it: the same hire, the same price, a different coin.

    THE PRICE STAYS, WHICH IS THE WHOLE DIFFERENCE FROM THE WAGON YARD. A freed hire drops its
    cost because nobody pays it; a substituted hire is paid in full, so `hire_cost` is untouched
    and only `hire_resource` moves. Everything that reads a hire's price -- what a turn can still
    afford, how much wheat an Ordination has left -- then reads the true one, and reads it
    against the stock the payer will actually spend from.

    THE PICK IS MARKED because it is one. `hire_resource_chosen` already means "a resource the
    payer picked rather than the one the Merchant named", which is exactly what this is; the
    cornucopia was simply the first thing to create such a pick, not the only thing that can.
    """
    return replace(
        _source_restored_as_hireable(source),
        hire_resource=_RESOURCE_SILVER,
        hire_resource_chosen=True,
        bank_hire_enabler=_BUILDING_BANK,
    )


def _the_banks_transaction_is_spent(state: GameState) -> bool:
    """Whether this turn has already spent the Bank's one substitution, on a hire or on a cost.

    DERIVED FROM THE TURN'S OWN EVENTS, not stored beside them. `used_buildings` cannot answer
    this: for every other modifier a name in that set means "paid for, and therefore mine for the
    rest of the turn", and the Bank is no exception -- a Bank hired as a step has to stay usable
    afterwards or the hire bought nothing. So membership there says the Bank is in hand, which is
    a different question from whether its one transaction is still to come.

    WHAT A SPENT SUBSTITUTION DOES HAVE IS THE HIRE EVENT, which `_building_hired_event` stamps
    with the enabler whenever the fee was paid in the Bank's silver. Reading it off the events is
    the same lesson `TurnProgress.hired_buildings` records: the stored field would have had to be
    maintained at every hire path, and the next one added would have been the one that forgot.

    AND A COST IT PAID LEAVES ITS OWN EVENT, WHICH IS READ HERE TOO. A duty's cost or a sale's
    goods settled in the Bank's silver is recorded as the Bank's payment, not on a hire. Only
    the hire was asked about, so a turn could pay an Ordination's wheat in silver and then a
    Guild's fee in silver after it -- two transactions out of one Bank, found on
    31 December 2026 while the Brewery's sale was being added as a third thing it can pay.
    """
    return any(
        (
            event.event_type is EventType.BUILDING_HIRED
            and dict(event.details).get("enabler_building") == _BUILDING_BANK
        )
        or (
            event.event_type is EventType.BUILDING_BONUS
            and dict(event.details).get("building") == _BUILDING_BANK
            and dict(event.details).get("action") == _BANK_PAYMENT_SUBSTITUTION
        )
        for event in state.turn_progress.events
    )


def _bank_source_available_this_turn(
    state: GameState,
    config: GameConfig,
) -> BuildingAbilitySource | None:
    """The Bank this turn may still spend a substitution from, or none."""
    if _the_banks_transaction_is_spent(state):
        return None
    return _modifier_building_source_available_this_turn(
        state,
        config,
        building_id=_BUILDING_BANK,
    )


def _fee_the_banks_silver_could_replace(
    source: BuildingAbilitySource,
    *,
    building_id: str | None = None,
) -> bool:
    """Whether this fee is one silver could stand in for, asking only about the fee.

    IT IS THE SHAPE OF THE FEE AND NOT THE STATE OF THE TURN, which is why it is asked on its own.
    The offer also has to know whether a Bank is in hand and unspent; reading an action back has
    already been told that by `_validate_the_banks_hires_for_action` and must not ask again,
    because by then the hire it is reading has been paid and the Bank it was paid from may read
    as spent. Both still have to agree about which fees are replaceable at all, and this is where
    that agreement lives.
    """
    key = building_id if building_id is not None else source.building_key
    if key == _BUILDING_BANK:
        # It cannot pay to hire itself: the substitution it would spend is the one the hire is
        # meant to bring.
        return False
    if source.hire_resource not in _BANK_REPLACED_RESOURCES:
        # Which is also how `piety` stays out of it: a hire fee is never owed in piety, so the
        # card's "including Piety" bites on duty costs and never here. A fee already owed in
        # silver has nothing to replace, and a cornucopia fee already offers silver among the
        # resources the payer may pick.
        return False
    return source.hire_cost > 0


def _the_banks_silver_pays_this_hire(
    state: GameState,
    config: GameConfig,
    *,
    building_id: str,
    source: BuildingAbilitySource,
) -> bool:
    """Whether the Bank's silver may stand in for this hire's fee.

    EVERY HIRE, WHICH IS WHAT THE CARD SAYS -- silver instead of any single resource, for one
    transaction, and a hire fee is a transaction. The question is therefore the one an ordinary
    hire asks, the same question `_activation_is_free_with_wagon_yard` asks for the other
    enabler: is this building reachable as a hire at all, counting a refusal that is only about
    price. A seat holding no wheat and three silver is exactly the case the substitution is for,
    so the refusal it lifts is the one that says `insufficient_resource`.

    THERE ARE THREE FEES IT CANNOT TOUCH, and each is a fact about the fee rather than a list of
    buildings. A fee already owed in silver has nothing to replace. A cornucopia fee already
    offers silver among the resources the payer may pick. And the Bank cannot pay to hire itself,
    because the substitution it would spend is the one the hire is meant to bring.

    THERE USED TO BE A FOURTH, AND IT WAS A JUDGEMENT AND NOT A FACT ABOUT THE FEE. A Bank hired
    at the market for a wheat was not let pay a wheat fee, because the seat that did that has
    handed over the wheat and a silver where the wheat alone would have done. True, and by then
    the Bank is hired: what the seat may do with it is asked of the position as it stands. A
    payment that is legal and unwise is the search's to leave, not the rules' to refuse -- ruled
    28 December 2026, and see section 7 of docs/architecture/search_and_pruning_model.md.
    """
    if not _fee_the_banks_silver_could_replace(source, building_id=building_id):
        return False
    return (
        (
            _is_hired_source(source)
            or (
                source.reason in {"insufficient_resource", "merchant_resource_none"}
                and source.payable_to is not None
            )
        )
        and _bank_source_available_this_turn(state, config) is not None
    )


def _state_with_the_banks_hire_recorded(
    state: GameState,
    config: GameConfig,
    *,
    source: BuildingAbilitySource,
    payment: BuildingHirePayment,
) -> GameState:
    """Record a hire the Bank's silver paid for, so the next question knows it is spent.

    ONE TRANSACTION PER TURN HAS TO HOLD ACROSS THE WHOLE OF A TURN rather than inside each
    enumerator, for the same reason one free hire does: a turn asks for its hires in several
    places -- the sow's two routes, then the duty action's own -- and each asks whether the
    substitution is still to be had. Spending it has to be visible to the next question, or the
    sow spends it and the duty action spends it again and the turn pays two fees in silver out of
    one Bank.

    IT IS WRITTEN AS THE EVENT THE APPLIED TURN WILL WRITE, built by the same builder, because
    `_the_banks_transaction_is_spent` reads the events and a second way of saying it would be a
    second home for the fact. A paid hire already hands back the state its payment left; this is
    the rest of that state.
    """
    if source.bank_hire_enabler is None:
        return state
    return replace(
        state,
        turn_progress=replace(
            state.turn_progress,
            events=state.turn_progress.events
            + (
                _building_hired_event(
                    source=source,
                    payment=payment,
                    actor=state.active_player,
                    action_id=_ENUMERATION_HIRE_ACTION_ID,
                    config=config,
                ),
            ),
        ),
    )

def _legal_cloisters_route_options(
    state: GameState,
    config: GameConfig,
    *,
    origin: int,
    picked_up: int,
) -> tuple[_SowRouteOption, ...]:
    if picked_up <= 0:
        return ()

    return tuple(
        _SowRouteOption(
            route=variant.route,
            state=state_after_cloisters_hire,
            building_id=_ROUTE_BUILDING_CLOISTERS,
            source=cloisters_source,
            omitted_location=variant.omitted_location,
        )
        for cloisters_source, state_after_cloisters_hire in _route_building_source_variants(
            state,
            config,
            building_id=_ROUTE_BUILDING_CLOISTERS,
        )
        for variant in cloisters_route_variants(
            origin=origin,
            picked_up=picked_up,
            board=config.board,
        )
    )


def _legal_combined_kogge_cloisters_route_options(
    state: GameState,
    config: GameConfig,
    *,
    origin: int,
    picked_up: int,
) -> tuple[_SowRouteOption, ...]:
    if picked_up <= 0:
        return ()

    return tuple(
        _SowRouteOption(
            route=variant.route,
            state=state_after_cloisters_hire,
            building_id=_ROUTE_BUILDING_KOGGE,
            source=kogge_source,
            secondary_building_id=_ROUTE_BUILDING_CLOISTERS,
            secondary_source=cloisters_source,
            omitted_location=variant.omitted_location,
        )
        for kogge_source, state_after_kogge_hire in _route_building_source_variants(
            state,
            config,
            building_id=_ROUTE_BUILDING_KOGGE,
        )
        for cloisters_source, state_after_cloisters_hire in _route_building_source_variants(
            state_after_kogge_hire,
            config,
            building_id=_ROUTE_BUILDING_CLOISTERS,
        )
        for variant in combined_kogge_cloisters_route_variants(
            origin=origin,
            picked_up=picked_up,
            board=config.board,
        )
        if _combined_kogge_cloisters_variant_requires_kogge(
            origin=origin,
            route=variant.route,
            omitted_location=variant.omitted_location,
            board=config.board,
        )
    )


def _combined_kogge_cloisters_variant_requires_kogge(
    *,
    origin: int,
    route: tuple[int, ...],
    omitted_location: int | None,
    board,
) -> bool:
    """Whether this combined variant's candidate walk necessarily includes a Kogge-reversed spoke.

    The action stores Cloisters as the actual placements plus omitted location, but Kogge legality
    is about the candidate walk before omission. Reconstruct that walk and apply the same
    route_requires_kogge rule the Kogge-only path already uses.
    """
    if omitted_location is None:
        return False
    for candidate_route in kogge_cloisters_candidate_placements(
        origin=origin,
        picked_up=len(route),
        board=board,
    ):
        if not _route_requires_kogge_for_origin_route(
            origin=origin,
            route=candidate_route,
            board=board,
        ):
            continue
        for omitted_index, candidate_location in valid_cloisters_omissions(
            origin=origin,
            candidate_placements=candidate_route,
            board=board,
        ):
            if candidate_location != omitted_location:
                continue
            if (
                cloisters_actual_placements_after_omission(
                    candidate_route,
                    omitted_index=omitted_index,
                )
                == route
            ):
                return True
    return False


def _with_kogge_route_fields(
    action: FullTurnAction,
    *,
    source: BuildingAbilitySource,
) -> FullTurnAction:
    if source.source_type == "own_active" or _is_hired_source(source):
        action = replace(
            action,
            sow_route_building_id="kogge",
            sow_route_building_source=_own_or_hired_building_source_label(source),
        )
        return _with_hire_payment_for_source(action, source=source)
    raise ValueError("Kogge route source must be own-active or hired.")


def _with_cloisters_route_fields(
    action: FullTurnAction,
    *,
    source: BuildingAbilitySource,
    omitted_location: int,
) -> FullTurnAction:
    if source.source_type == "own_active" or _is_hired_source(source):
        action = replace(
            action,
            sow_route_building_id=_ROUTE_BUILDING_CLOISTERS,
            sow_route_building_source=_own_or_hired_building_source_label(source),
            sow_route_omitted_location=omitted_location,
        )
        return _with_hire_payment_for_source(action, source=source)
    raise ValueError("Cloisters route source must be own-active or hired.")


def _with_secondary_cloisters_route_fields(
    action: FullTurnAction,
    *,
    source: BuildingAbilitySource,
    omitted_location: int,
) -> FullTurnAction:
    if source.source_type == "own_active" or _is_hired_source(source):
        action = replace(
            action,
            sow_route_secondary_building_id=_ROUTE_BUILDING_CLOISTERS,
            sow_route_secondary_building_source=_own_or_hired_building_source_label(source),
            sow_route_omitted_location=omitted_location,
        )
        return _with_hire_payment_for_source(action, source=source)
    raise ValueError("Cloisters secondary route source must be own-active or hired.")


def _with_route_option_fields(
    action: FullTurnAction,
    *,
    option: _SowRouteOption,
) -> FullTurnAction:
    updated = action
    if option.building_id == _ROUTE_BUILDING_KOGGE:
        if option.source is None:
            raise ValueError("Kogge route option missing source.")
        updated = _with_kogge_route_fields(
            updated,
            source=option.source,
        )
    elif option.building_id == _ROUTE_BUILDING_CLOISTERS:
        if option.source is None:
            raise ValueError("Cloisters route option missing source.")
        omitted_location = option.omitted_location
        if omitted_location is None:
            raise ValueError("Cloisters route option missing omitted location.")
        updated = _with_cloisters_route_fields(
            updated,
            source=option.source,
            omitted_location=omitted_location,
        )

    if option.secondary_building_id is None:
        return updated

    if option.secondary_building_id != _ROUTE_BUILDING_CLOISTERS:
        raise ValueError(
            "Only Cloisters is supported as secondary sow-route modifier in this milestone."
        )
    if option.secondary_source is None:
        raise ValueError("Secondary Cloisters route option missing source.")
    omitted_location = option.omitted_location
    if omitted_location is None:
        raise ValueError("Secondary Cloisters route option missing omitted location.")
    return _with_secondary_cloisters_route_fields(
        updated,
        source=option.secondary_source,
        omitted_location=omitted_location,
    )


def _legal_grain_store_conversion_options(
    state: GameState,
    config: GameConfig,
) -> tuple[_BuildingConversionOption, ...]:
    source = _activatable_building_source(state, config, building_key=_BUILDING_GRAIN_STORE)
    if source is None:
        return ()

    options: list[_BuildingConversionOption] = []
    for hire_source, state_after_hire in _hire_payment_states(state, config, source):
        player_state = state_after_hire.player_state(state.active_player)
        resources = player_state.resources

        for amount in range(1, resources.wheat + 1):
            converted_state = state_after_hire.with_player_state(
                state.active_player,
                replace(
                    player_state,
                    resources=resources.add(wheat=-amount, silver=amount),
                ),
            )
            options.append(
                _BuildingConversionOption(
                    state=converted_state,
                    building_id=_BUILDING_GRAIN_STORE,
                    source=hire_source,
                    direction=_GRAIN_STORE_SELL_WHEAT,
                    amount=amount,
                )
            )

        for amount in range(1, resources.silver + 1):
            converted_state = state_after_hire.with_player_state(
                state.active_player,
                replace(
                    player_state,
                    resources=resources.add(silver=-amount, wheat=amount),
                ),
            )
            options.append(
                _BuildingConversionOption(
                    state=converted_state,
                    building_id=_BUILDING_GRAIN_STORE,
                    source=hire_source,
                    direction=_GRAIN_STORE_BUY_WHEAT,
                    amount=amount,
                )
            )

        options.extend(
            _sales_paid_in_the_banks_silver(
                state_after_hire,
                config,
                building_id=_BUILDING_GRAIN_STORE,
                source=hire_source,
                amounts=range(1, resources.silver + 1),
            )
        )

    return tuple(options)


def _legal_indulgences_conversion_options(
    state: GameState,
    config: GameConfig,
) -> tuple[_BuildingConversionOption, ...]:
    source = _activatable_building_source(state, config, building_key=_BUILDING_INDULGENCES)
    if source is None:
        return ()

    options: list[_BuildingConversionOption] = []
    for hire_source, state_after_hire in _hire_payment_states(state, config, source):
        player_state = state_after_hire.player_state(state.active_player)
        resources = player_state.resources
        piety_position = player_state.piety
        piety_space = max(0, config.piety.max_position - piety_position)

        for amount in range(1, piety_position + 1):
            converted_state = state_after_hire.with_player_state(
                state.active_player,
                replace(
                    player_state,
                    piety=piety_position - amount,
                    resources=resources.add(silver=amount),
                ),
            )
            options.append(
                _BuildingConversionOption(
                    state=converted_state,
                    building_id=_BUILDING_INDULGENCES,
                    source=hire_source,
                    direction=_INDULGENCES_SELL_PIETY,
                    amount=amount,
                )
            )

        max_buy_amount = min(resources.silver, piety_space)
        for amount in range(1, max_buy_amount + 1):
            converted_state = state_after_hire.with_player_state(
                state.active_player,
                replace(
                    player_state,
                    piety=piety_position + amount,
                    resources=resources.add(silver=-amount),
                ),
            )
            options.append(
                _BuildingConversionOption(
                    state=converted_state,
                    building_id=_BUILDING_INDULGENCES,
                    source=hire_source,
                    direction=_INDULGENCES_BUY_PIETY,
                    amount=amount,
                )
            )

    return tuple(options)


def _legal_stone_yard_conversion_options(
    state: GameState,
    config: GameConfig,
) -> tuple[_BuildingConversionOption, ...]:
    source = _activatable_building_source(state, config, building_key=_BUILDING_STONE_YARD)
    if source is None:
        return ()

    options: list[_BuildingConversionOption] = []
    for hire_source, state_after_hire in _hire_payment_states(state, config, source):
        player_state = state_after_hire.player_state(state.active_player)
        resources = player_state.resources

        for amount in range(1, resources.stone + 1):
            converted_state = state_after_hire.with_player_state(
                state.active_player,
                replace(
                    player_state,
                    resources=resources.add(stone=-amount, silver=amount),
                ),
            )
            options.append(
                _BuildingConversionOption(
                    state=converted_state,
                    building_id=_BUILDING_STONE_YARD,
                    source=hire_source,
                    direction=_STONE_YARD_SELL_STONE,
                    amount=amount,
                )
            )

        for amount in range(1, resources.silver + 1):
            converted_state = state_after_hire.with_player_state(
                state.active_player,
                replace(
                    player_state,
                    resources=resources.add(silver=-amount, stone=amount),
                ),
            )
            options.append(
                _BuildingConversionOption(
                    state=converted_state,
                    building_id=_BUILDING_STONE_YARD,
                    source=hire_source,
                    direction=_STONE_YARD_BUY_STONE,
                    amount=amount,
                )
            )

        options.extend(
            _sales_paid_in_the_banks_silver(
                state_after_hire,
                config,
                building_id=_BUILDING_STONE_YARD,
                source=hire_source,
                amounts=range(1, resources.silver + 1),
            )
        )

    return tuple(options)


def _legal_brewery_conversion_options(
    state: GameState,
    config: GameConfig,
) -> tuple[_BuildingConversionOption, ...]:
    source = _activatable_building_source(state, config, building_key=_BUILDING_BREWERY)
    if source is None:
        return ()

    options: list[_BuildingConversionOption] = []
    for hire_source, state_after_hire in _hire_payment_states(state, config, source):
        player_state = state_after_hire.player_state(state.active_player)
        resources = player_state.resources
        if resources.wheat >= 1:
            converted_state = state_after_hire.with_player_state(
                state.active_player,
                replace(
                    player_state,
                    resources=resources.add(wheat=-1, silver=2),
                ),
            )
            options.append(
                _BuildingConversionOption(
                    state=converted_state,
                    building_id=_BUILDING_BREWERY,
                    source=hire_source,
                    direction=_BREWERY_SELL_WHEAT_FOR_SILVER,
                    amount=1,
                )
            )

        # AND THE WHEAT MAY BE THE BANK'S SILVER, wheat in hand or not: one silver for the wheat
        # and two back for the sale. A seat with no wheat at all can make it, which is the case
        # the substitution is for.
        options.extend(
            _sales_paid_in_the_banks_silver(
                state_after_hire,
                config,
                building_id=_BUILDING_BREWERY,
                source=hire_source,
                amounts=(1,),
            )
        )

    return tuple(options)


def _sale_paid_in_the_banks_silver(
    state: GameState,
    config: GameConfig,
    *,
    building_id: str,
    direction: str,
    amount: int,
    replaced_resource: str,
) -> GameState | None:
    """The position a sale leaves when the Bank's silver is handed over for the goods, or none.

    THE CARD SAYS SILVER INSTEAD OF ANY SINGLE RESOURCE FOR ONE TRANSACTION, and a sale is a
    transaction: the goods are what it takes, and the Bank's silver may be given in their place.
    Agreed 23 December 2026, built 31 December 2026.

    A SALE THAT COMES TO NOTHING IS NOT OFFERED, AND THAT IS THE WHOLE OF THE SORTING. Three of
    the four buildings trade at one for one, so silver handed over for the goods comes straight
    back as the silver the sale pays: the seat stands where it stood, with a building used and
    the Bank spent for it. That is the turn that did not trade, spelled a second way, and a turn
    spelled twice is refused -- the rule that already refuses a Give Alms paid this way. The
    Brewery pays two for one, so its sale is a silver gained and is offered. Nothing here names
    it: the rate is asked, and a rate changed later opens or closes its own building.

    ONE TRANSACTION A TURN, asked of the position the sale is made from. A fee already paid in
    the Bank's silver has spent it; so has a duty's cost.
    """
    sale = _SALE_BY_BUILDING.get(building_id)
    if sale is None or (direction, replaced_resource) != sale[:2]:
        return None
    silver_gained = sale[2] * amount
    if silver_gained == amount:
        return None
    if _bank_source_available_this_turn(state, config) is None:
        return None
    player = state.active_player
    player_state = state.player_state(player)
    if player_state.resources.silver < amount:
        return None
    return state.with_player_state(
        player,
        replace(
            player_state,
            resources=player_state.resources.add(silver=silver_gained - amount),
        ),
    )


def _sales_paid_in_the_banks_silver(
    state_after_hire: GameState,
    config: GameConfig,
    *,
    building_id: str,
    source: BuildingAbilitySource,
    amounts: Iterable[int],
) -> tuple[_BuildingConversionOption, ...]:
    """Each amount of a building's sale the Bank's silver could pay the goods of, as an option."""
    direction, replaced_resource, _silver_each = _SALE_BY_BUILDING[building_id]
    options: list[_BuildingConversionOption] = []
    for amount in amounts:
        banked_state = _sale_paid_in_the_banks_silver(
            state_after_hire,
            config,
            building_id=building_id,
            direction=direction,
            amount=amount,
            replaced_resource=replaced_resource,
        )
        if banked_state is None:
            continue
        options.append(
            _BuildingConversionOption(
                state=banked_state,
                building_id=building_id,
                source=source,
                direction=direction,
                amount=amount,
                bank_replaced_resource=replaced_resource,
            )
        )
    return tuple(options)


# EACH TRADING BUILDING'S OWN OPTIONS, BY NAME, for the two places that ask "could this building
# trade from here": the hire that must leave something to trade, and the step that takes it.
_TRADE_OPTIONS_BY_BUILDING: dict[
    str, Callable[[GameState, GameConfig], tuple[_BuildingConversionOption, ...]]
] = {
    _BUILDING_GRAIN_STORE: _legal_grain_store_conversion_options,
    _BUILDING_INDULGENCES: _legal_indulgences_conversion_options,
    _BUILDING_STONE_YARD: _legal_stone_yard_conversion_options,
    _BUILDING_BREWERY: _legal_brewery_conversion_options,
}


def _legal_trade_building_hire_steps(
    state: GameState,
    config: GameConfig,
) -> tuple[BuildingActivationStep, ...]:
    """The hire of a building that trades, as a step of its own, paid when it is taken.

    ONE STEP FOR EACH WAY OF SETTLING THE FEE THAT LEAVES SOMETHING TO TRADE. The ways come from
    `_hire_payment_states`, as every hire's do; which of them leave a trade is asked by taking
    the hire and looking, through the same function that applies it, so the offer and the
    refusal cannot come apart.

    BEFORE THE DUTY ACTION OR AFTER IT, unlike the hires that boost one: a trade is worth making
    at either end of a turn, and a conversion has always been offered at both.

    AND ONLY A HIRE. A seat that holds the building, or has hired it this turn, has nothing to
    take and nothing to pay.
    """
    steps: list[BuildingActivationStep] = []
    for building_id in sorted(_TRADE_BUILDING_IDS):
        source = _activatable_building_source(state, config, building_key=building_id)
        if source is None:
            continue
        # A BUILDING IN HAND COMES THROUGH HERE TOO AND IS TURNED AWAY BELOW, with every other
        # step that is not a hire: asked of the function that applies one, which refuses an
        # activation from a source that is not hired.
        for hire_source, _state_after_hire in _hire_payment_states(state, config, source):
            step = BuildingActivationStep(
                building_id=building_id,
                source=_hired_building_source_label(hire_source),
                hire_payment=_building_source_hire_payment(hire_source),
            )
            try:
                _apply_building_activation_step(state, config, step)
            except TransitionValidationError:
                continue
            steps.append(step)
    return tuple(steps)


def _legal_hire_payment_options(
    *,
    source: BuildingAbilitySource,
    player_state: PlayerState | None = None,
) -> tuple[_HirePaymentOption, ...]:
    """Enumerate the ways one hire may be paid for.

    Usually one: the Merchant offers a single resource and the payer takes it or cannot afford it.
    On the cornucopia it is one per resource the payer can actually afford, because the wildcard
    lets them choose. If they can afford none, there are no options and the hire is unavailable,
    which is the same answer Taxation gives for a different reason.

    Only affordable resources are listed. Offering a variant that cannot be paid would be a legal
    action that immediately fails.

    Free sources are not hires and are not enumerated here; Wagon Yard's free hire pays nothing,
    so it has no payment resource to choose and stays outside this entirely.
    """
    if not _is_hired_source(source) or not source.usable:
        return ()
    if source.hire_resource is None or source.hire_cost <= 0:
        return ()
    if source.hire_resource != CORNUCOPIA_COUNTER:
        return (_HirePaymentOption(resource=source.hire_resource, source=source),)

    if player_state is None:
        raise TransitionValidationError(
            "A wildcard hire cannot be enumerated without the payer's stock; the affordable "
            "resources are what the choice is drawn from."
        )
    return tuple(
        _HirePaymentOption(
            resource=candidate,
            source=replace(source, hire_resource=candidate, hire_resource_chosen=True),
            chosen=True,
        )
        for candidate in CORNUCOPIA_HIRE_RESOURCES
        if _resource_amount_of(player_state, candidate) >= source.hire_cost
    )


def _resource_amount_of(player_state: PlayerState, resource: str) -> int:
    resources = player_state.resources
    if resource == "stone":
        return resources.stone
    if resource == "silver":
        return resources.silver
    if resource == "wheat":
        return resources.wheat
    if resource == "piety":
        return resources.piety
    raise TransitionValidationError(f"Unknown hire payment resource: {resource}.")


def _hire_source_for_action(
    source: BuildingAbilitySource,
    action: FullTurnAction,
) -> BuildingAbilitySource:
    """Resolve one hire source to the resource this action recorded for that building.

    OR TO NO RESOURCE AT ALL, when the action says the Wagon Yard settled this hire. A free hire
    is still a hire -- the building comes from the market or from another player's board and is
    labelled as such -- so the only thing it does not have is a payment, and demanding one of it
    is the mistake this branch exists to stop.
    """
    if action.free_hire_target_building_id == source.building_key and (
        _is_hired_source(source) or source.payable_to is not None
    ):
        # ASKED BEFORE `usable`, because a price refusal is exactly what the free hire lifts and
        # the source still carries it here. `payable_to` is what makes a refusal a price refusal;
        # whether the Wagon Yard was free to lift it has already been settled by
        # `_resolved_wagon_yard_free_hire_for_action`, which reads the position rather than the
        # action alone.
        if source.building_key in dict(action.hire_payments):
            raise TransitionValidationError(
                f"{source.building_key} is named as the free hire and cannot also be paid for."
            )
        return _source_hired_for_free_wagon_yard(source)
    if dict(action.hire_payments).get(source.building_key) == _RESOURCE_SILVER and (
        _is_hired_source(source) or source.payable_to is not None
    ) and _fee_the_banks_silver_could_replace(source):
        # OR SILVER WHERE THE COUNTER SAYS WHEAT, which is the Bank saying so and needs no field
        # of its own. A fee is owed in the resource the Merchant named; silver recorded against
        # one of those fees is a substitution, and there is only one building that makes one.
        #
        # ASKED BEFORE `_is_hired_source`, for the reason the free hire is: the refusal this
        # lifts is a refusal about price, and a source carrying one does not read as a hire yet.
        # `payable_to` being set is how a refusal says it is about price.
        #
        # Whether this turn had a Bank, and had not already spent it, is settled by
        # `_validate_the_banks_hires_for_action`, which reads the position rather than the
        # action alone -- the same division of labour the free hire uses.
        return _source_hired_with_the_banks_silver(source)
    if not _is_hired_source(source):
        return source
    payments = dict(action.hire_payments)
    chosen = payments.get(source.building_key)
    if chosen is None:
        if _action_declares_hire_for_building(action, source.building_key):
            raise TransitionValidationError(
                f"Missing hire payment for {source.building_key}; action must record one per hire."
            )
        return source
    if chosen not in CORNUCOPIA_HIRE_RESOURCES:
        raise TransitionValidationError(
            "hire_payments values must be one of "
            f"{', '.join(CORNUCOPIA_HIRE_RESOURCES)}; got {chosen!r} for {source.building_key}."
        )
    if source.hire_resource == CORNUCOPIA_COUNTER:
        return replace(source, hire_resource=chosen, hire_resource_chosen=True)
    if source.hire_resource != chosen:
        raise TransitionValidationError(
            f"hire_payments recorded {source.building_key}={chosen}, "
            f"but the resolved source requires {source.hire_resource}."
        )
    return source


def _state_with_the_free_hire_spent(
    state: GameState,
    *sources: BuildingAbilitySource | None,
) -> GameState:
    """Record the Wagon Yard as used when one of these sources is the hire it settled.

    ONE FREE HIRE PER TURN HAS TO HOLD ACROSS THE WHOLE OF A TURN rather than inside each
    enumerator. A turn asks for its hires in several places -- the sow's two routes, then the duty
    action's own -- and each of them asks whether the free hire is still to be had. Taking it has
    to be visible to the next question, or the sow takes it and the duty action takes it again and
    the action that comes out names two free hires, which `_with_hire_payment_for_source` refuses
    by raising rather than shipping.

    SO A FREE HIRE'S STATE IS A STATE WITH IT SPENT. A paid hire hands back the state its payment
    left; this is the same courtesy for the hire that pays nothing, and it is what makes the
    chained enumerations -- Kogge then Cloisters, sow then duty -- ask the right question second.
    It is written where the committed steps write it, in `used_buildings`, so
    `_wagon_yard_source_available_this_turn` stays the only thing that has to know what it means.
    """
    if not any(
        source is not None and source.free_hire_enabler is not None for source in sources
    ):
        return state
    return replace(
        state,
        turn_progress=replace(
            state.turn_progress,
            used_buildings=state.turn_progress.used_buildings | {_BUILDING_WAGON_YARD},
        ),
    )


def hire_payment_resources(
    state: GameState,
    config: GameConfig,
    *,
    building_key: str,
) -> tuple[str, ...]:
    """Every resource that may settle this building's hire fee from this position.

    THE BOARD HAS TO ASK RATHER THAN WORK IT OUT. A hire fee used to have one answer -- the
    resource the Merchant named -- and a page could read it off the source. It can now have two,
    because a Bank in hand lets silver stand in, and which of the two a player is being offered
    is a rules question: whether a Bank is there, whether its one transaction is still unspent,
    whether this fee is one silver may replace at all. A page that worked that out would be a
    second copy of those three rules, and the first of them to change is the one it would get
    wrong.

    The Merchant's own resource comes first, and the cornucopia's choices come in its place.
    """
    source = _source_this_turn(
        state,
        config,
        acting_player=state.active_player,
        building_key=building_key,
    )
    resources: list[str] = [
        option.resource
        for option in _legal_hire_payment_options(
            source=source,
            player_state=state.player_state(state.active_player),
        )
        if option.resource is not None
    ]
    if _the_banks_silver_pays_this_hire(
        state,
        config,
        building_id=building_key,
        source=source,
    ) and _RESOURCE_SILVER not in resources:
        resources.append(_RESOURCE_SILVER)
    return tuple(resources)


def hire_freed_by(
    state: GameState,
    config: GameConfig,
    *,
    building_key: str,
) -> str | None:
    """The building whose effect would settle this hire for nothing from this position, if any.

    THE BOARD HAS TO ASK THIS TOO, AND FOR THE REASON IT ASKS `hire_payment_resources`. A hire the
    seat cannot pay for is refused on price, and a Wagon Yard in hand with its one free hire
    unspent lifts exactly that refusal -- the enumeration offers the hire at no fee. A page that
    read the refusal alone drew a hire that cannot be made over a turn the engine was offering;
    one that worked the rest out would be a second copy of whether a Wagon Yard is held, whether
    it is spent, and which refusals it may lift.

    It answers for the position, as its neighbour does: which building, and not whether the turn
    has already hired it.
    """
    source = _source_this_turn(
        state,
        config,
        acting_player=state.active_player,
        building_key=building_key,
    )
    if _activation_is_free_with_wagon_yard(
        state,
        config,
        building_id=building_key,
        source=source,
    ):
        return _BUILDING_WAGON_YARD
    return None


def _hire_payment_source_variants(
    source: BuildingAbilitySource,
    player_state: PlayerState | None = None,
) -> tuple[BuildingAbilitySource, ...]:
    """The sources an ability should be enumerated against, one per way of paying for it.

    A free source is returned unchanged -- there is nothing to pay, so nothing to choose. A hired
    source becomes one resolved source per payment option, which is one today and may be three
    once the Merchant offers a wildcard. Enumerators that already own an option type call this and
    keep their own shape rather than growing a hire branch of their own.
    """
    if not _is_hired_source(source):
        return (source,)
    return tuple(
        option.source
        for option in _legal_hire_payment_options(source=source, player_state=player_state)
    )


def _hire_payment_states(
    state: GameState,
    config: GameConfig,
    source: BuildingAbilitySource,
    *,
    free_hire: bool = True,
) -> tuple[tuple[BuildingAbilitySource, GameState], ...]:
    """Pair each way of paying for an ability with the state left after paying it.

    A free source pays nothing and yields the state untouched. A hired source yields one pair per
    payment option, dropping any the player cannot actually settle. Enumerators that need to see
    the post-payment stock -- the conversions, which offer amounts out of it -- read it from here
    rather than each repeating the hire-payment prologue.

    AND THE WAGON YARD IS ONE MORE WAY OF PAYING, which is why it is answered here and nowhere
    else. Its free hire used to be written into each enumerator that knew about it, by a branch
    that returned the free step INSTEAD of the paid ones -- so a seat holding both silver and a
    Wagon Yard could not pay for one building and free-hire another; the paid move had stopped
    being offered. A hire settled by the Wagon Yard is a payment option beside the others, and a
    player picks among them like any other. Taking it spends the Wagon Yard: see
    `_buildings_spent_by_step`.
    """
    pairs: list[tuple[BuildingAbilitySource, GameState]] = []
    if free_hire and source.free_hire_enabler is None and _activation_is_free_with_wagon_yard(
        state,
        config,
        building_id=source.building_key,
        source=source,
    ):
        free_source = _source_hired_for_free_wagon_yard(source)
        pairs.append((free_source, _state_with_the_free_hire_spent(state, free_source)))
    if source.bank_hire_enabler is None and _the_banks_silver_pays_this_hire(
        state,
        config,
        building_id=source.building_key,
        source=source,
    ):
        # AND THE BANK IS ONE MORE WAY OF PAYING, beside the Merchant's resource and beside the
        # hire the Wagon Yard settles. It is a payment and not an exemption, so it goes through
        # the same `apply_building_hire_payment` as every other fee and is dropped the same way
        # when the silver is not there.
        bank_source = _source_hired_with_the_banks_silver(source)
        try:
            bank_paid_state, bank_payment = apply_building_hire_payment(
                state,
                acting_player=state.active_player,
                source=bank_source,
            )
        except ValueError:
            pass
        else:
            pairs.append(
                (
                    bank_source,
                    _state_with_the_banks_hire_recorded(
                        bank_paid_state,
                        config,
                        source=bank_source,
                        payment=bank_payment,
                    ),
                )
            )
    for hire_source in _hire_payment_source_variants(
        source,
        state.player_state(state.active_player),
    ):
        if not _is_hired_source(hire_source):
            pairs.append((hire_source, state))
            continue
        try:
            paid_state, _hire_payment = apply_building_hire_payment(
                state,
                acting_player=state.active_player,
                source=hire_source,
            )
        except ValueError:
            continue
        pairs.append((hire_source, paid_state))
    return tuple(pairs)


def _action_hire_states(
    state: GameState,
    config: GameConfig,
    *,
    building_key: str,
) -> tuple[tuple[BuildingAbilitySource, GameState], ...]:
    """The ways a duty action may hire this building, each with the position its fee leaves.

    THE SAME SHAPE A COMMITTED STEP HAS ALWAYS HAD. `_hire_payment_states` pairs each way of
    settling a hire -- the Merchant's resource, the Wagon Yard's free hire, the Bank's silver --
    with the state after it: the stock that is left, the Wagon Yard spent, the Bank's transaction
    recorded. Whatever the action then costs is asked of that state, so every pair of buildings
    comes free and none has to be written.

    THE HIRES AN ACTION CARRIES USED TO BE OPTIONS WITH NO STATE BEHIND THEM, weighed against the
    duty's cost by hand in each duty. That is where a fee and a duty were both paid in the Bank's
    silver, and where a hire the Wagon Yard freed could not pay with the Bank at all. Measured by
    tools/audits/offered_against_accepted.py; ruled 27 and 28 December 2026.

    Nothing is handed back for a building the seat holds, or one that cannot be hired here:
    `_hire_payment_states` passes those through as they are, and they are not hires.
    """
    source = _source_this_turn(
        state,
        config,
        acting_player=state.active_player,
        building_key=building_key,
    )
    return tuple(
        (hired, after_hire)
        for hired, after_hire in _hire_payment_states(state, config, source)
        if _is_hired_source(hired)
    )


def _with_action_hire(
    action: FullTurnAction,
    *,
    building_id: str | None,
    source: BuildingAbilitySource,
) -> FullTurnAction:
    """Write the building an action hires, and how the hire was settled, onto the action."""
    return _with_hire_payment_for_source(
        replace(
            action,
            hired_building_id=building_id,
            hired_building_source=_hired_building_source_label(source),
        ),
        source=source,
    )


def _with_the_banks_payment(
    action: FullTurnAction,
    cost: Price,
    *,
    bank: BuildingAbilitySource | None,
) -> FullTurnAction:
    """Write the Bank's share of a price onto the action, where it has one.

    A BANK HIRED BY A STEP IS NAMED BY NO SOURCE HERE, because the step named it; an owned one
    says so. Those are the two a duty's cost may be paid from.
    """
    if cost.bank_resource is None or bank is None:
        return action
    return replace(
        action,
        bank_payment_building_id=_BUILDING_BANK,
        bank_payment_building_source=(
            "own_active" if bank.source_type == "own_active" else None
        ),
        bank_payment_replaced_resource=cost.bank_resource,
        bank_payment_silver_amount=cost.bank_silver,
    )


def _with_hire_payment_for_source(
    action: FullTurnAction,
    *,
    source: BuildingAbilitySource,
) -> FullTurnAction:
    if not _is_hired_source(source):
        return action
    if source.free_hire_enabler is not None:
        # A HIRE WITH NO PAYMENT TO RECORD, so what the action records instead is which hire it
        # was and what settled it. The three fields are the action's whole account of the Wagon
        # Yard, and validation reads them back against the same eligibility that offered them.
        previous = action.free_hire_target_building_id
        if previous is not None and previous != source.building_key:
            raise ValueError(
                "Action names two free hires in one turn "
                f"({previous} and {source.building_key}); the Wagon Yard settles one."
            )
        return replace(
            action,
            free_hire_enabler_building_id=source.free_hire_enabler,
            free_hire_target_building_id=source.building_key,
            free_hire_target_building_source=_hired_building_source_label(source),
        )
    resource = source.hire_resource
    if resource is None or resource == CORNUCOPIA_COUNTER:
        raise ValueError(
            f"Hire source for {source.building_key} is not resolved to a concrete payment resource."
        )
    if resource not in CORNUCOPIA_HIRE_RESOURCES:
        allowed = ", ".join(CORNUCOPIA_HIRE_RESOURCES)
        raise ValueError(
            f"Hire source for {source.building_key} has unsupported resource {resource!r}; "
            f"expected one of {allowed}."
        )
    current = dict(action.hire_payments)
    previous = current.get(source.building_key)
    if previous is not None and previous != resource:
        raise ValueError(
            "Action names two different payments for one hired building "
            f"({source.building_key}: {previous} and {resource})."
        )
    current[source.building_key] = resource
    canonical = tuple(sorted(current.items()))
    return replace(action, hire_payments=canonical)


def _action_hire_fields(action: FullTurnAction) -> tuple[tuple[str | None, str | None], ...]:
    """Every (building, source) pair an action can use to name a hire of its own."""
    return (
        (action.hired_building_id, action.hired_building_source),
        (action.sow_route_building_id, action.sow_route_building_source),
        (action.sow_route_secondary_building_id, action.sow_route_secondary_building_source),
        (action.effective_acolyte_building_id, action.effective_acolyte_building_source),
        (action.taxation_majority_building_id, action.taxation_majority_building_source),
        (action.bank_payment_building_id, action.bank_payment_building_source),
    )


def _action_hired_building_source_label(
    action: FullTurnAction,
    *,
    building_id: str,
) -> str | None:
    """The source this action names for one hired building, or none if it names no hire of it."""
    for candidate_id, source_label in _action_hire_fields(action):
        if candidate_id != building_id:
            continue
        if source_label is None or source_label == "own_active":
            return None
        return source_label
    return None


def _declared_hired_buildings(action: FullTurnAction) -> tuple[str, ...]:
    """Building ids this action says are hired (source set and not own_active)."""
    return tuple(
        building_id
        for building_id, source_label in _action_hire_fields(action)
        if building_id is not None and source_label is not None and source_label != "own_active"
    )


def _action_building_hire_ids(action: FullTurnAction) -> tuple[str, ...]:
    """Action-building hires named by owners or payments, separate from route and Bank hires."""
    action_buildings = _HIRED_BUILDINGS_BY_ACTION.get(action.resolution, frozenset())
    named = {action.hired_building_id} & action_buildings
    named.update(
        building_id
        for building_id, _resource in action.hire_payments
        if building_id in action_buildings
    )
    return tuple(sorted(named))


def _route_hired_building_ids(action: FullTurnAction) -> tuple[str, ...]:
    """Route buildings this action hires exactly where it consumes their movement permission."""
    candidates = (
        (action.sow_route_building_id, action.sow_route_building_source),
        (action.sow_route_secondary_building_id, action.sow_route_secondary_building_source),
    )
    return tuple(
        building_id
        for building_id, source_label in candidates
        if building_id is not None and source_label is not None and source_label != "own_active"
    )


def _action_declares_hire_for_building(action: FullTurnAction, building_key: str) -> bool:
    return building_key in _declared_hired_buildings(action)


def _validate_hire_payments_for_action(
    action: FullTurnAction,
    *,
    hired_buildings: tuple[str, ...],
) -> None:
    """One payment per hire the action names, and none for the hire the Wagon Yard settled.

    THE FREE HIRE IS THE ONE EXEMPTION and it is a narrow one: the action names the target and
    the source, and `_resolved_wagon_yard_free_hire_for_action` has already checked that the
    position allowed it. Everything else the action calls a hire still has to say what it paid.
    """
    hired_buildings = tuple(
        building_id
        for building_id in hired_buildings
        if building_id != action.free_hire_target_building_id
    )
    entries = action.hire_payments
    if tuple(sorted(entries)) != entries:
        raise TransitionValidationError("hire_payments must be sorted by building id.")
    seen: set[str] = set()
    for pair in entries:
        if not isinstance(pair, tuple) or len(pair) != 2:
            raise TransitionValidationError(
                "hire_payments must be a tuple of (building_id, resource) pairs."
            )
        building_id, resource = pair
        if not isinstance(building_id, str) or not building_id:
            raise TransitionValidationError("hire_payments building ids must be non-empty strings.")
        if building_id in seen:
            raise TransitionValidationError(
                "hire_payments cannot repeat a building id; one hire payment key is one building."
            )
        if resource not in CORNUCOPIA_HIRE_RESOURCES:
            allowed = ", ".join(CORNUCOPIA_HIRE_RESOURCES)
            raise TransitionValidationError(
                f"hire_payments resource for {building_id} must be one of {allowed}; got {resource!r}."
            )
        seen.add(building_id)

    duplicates = sorted(
        building for building, count in Counter(hired_buildings).items() if count > 1
    )
    if duplicates:
        listed = ", ".join(duplicates)
        raise TransitionValidationError(
            "Action names the same hired building in multiple slots, which is ambiguous for "
            f"hire_payments: {listed}."
        )

    hired_set = set(hired_buildings)
    missing = sorted(hired_set - seen)
    extras = sorted(seen - hired_set)
    if missing or extras:
        messages: list[str] = []
        if missing:
            messages.append("missing payments for " + ", ".join(missing))
        if extras:
            messages.append("payments for non-hired buildings " + ", ".join(extras))
        message = "hire_payments must match hired sources exactly: " + "; ".join(messages) + "."
        raise TransitionValidationError(message)


def _legal_guild_activation_sources(
    state: GameState,
    config: GameConfig,
) -> tuple[tuple[BuildingAbilitySource, GameState], ...]:
    """The source and payment state for each currently legal Guild activation."""
    source = _activatable_building_source(state, config, building_key=_BUILDING_GUILD)
    if source is None:
        return ()
    return _hire_payment_states(state, config, source)


def _legal_scriptorium_effective_acolyte_options(
    state: GameState,
    config: GameConfig,
) -> tuple[_ScriptoriumEffectiveAcolyteOption, ...]:
    source = _modifier_building_source_available_this_turn(
        state,
        config,
        building_id=_BUILDING_SCRIPTORIUM,
    )
    if source is None:
        return ()

    return (
        _ScriptoriumEffectiveAcolyteOption(
            state=state,
            building_id=_BUILDING_SCRIPTORIUM,
            source=source,
        ),
    )


def _legal_customs_house_taxation_options(
    state: GameState,
    config: GameConfig,
) -> tuple[_CustomsHouseTaxationOption, ...]:
    source = _modifier_building_source_available_this_turn(
        state,
        config,
        building_id=_BUILDING_CUSTOMS_HOUSE,
    )
    if source is None:
        return ()

    return (
        _CustomsHouseTaxationOption(
            state=state,
            building_id=_BUILDING_CUSTOMS_HOUSE,
            source=source,
        ),
    )


def _legal_pulpit_workforce_move_steps(
    state: GameState,
    config: GameConfig,
) -> tuple[BuildingActivationStep, ...]:
    """Return Pulpit's pre-sow activation steps, including every settled hire payment."""
    if state.turn_progress.resolution_committed:
        return ()

    source = _activatable_building_source(state, config, building_key=_BUILDING_PULPIT)
    if source is None:
        return ()

    steps: list[BuildingActivationStep] = []
    for hire_source, state_after_hire in _hire_payment_states(state, config, source):
        player_state = state_after_hire.player_state(state.active_player)
        if player_state.workforce.village < 1:
            continue
        steps.append(
            BuildingActivationStep(
                building_id=_BUILDING_PULPIT,
                source=_own_or_hired_building_source_label(hire_source),
                hire_payment=_building_source_hire_payment(hire_source),
            )
        )

    return tuple(steps)


def _wagon_yard_source_available_this_turn(
    state: GameState,
    config: GameConfig,
) -> BuildingAbilitySource | None:
    if _BUILDING_WAGON_YARD in state.turn_progress.used_buildings:
        # AND IT IS SPENT. See `_buildings_spent_by_step`: one free hire is the whole effect, so
        # the turn that has taken it has none left. The membership means the opposite here to what
        # it means for every other modifier, which is the price of the Wagon Yard not being a
        # permitter.
        return None
    return _modifier_building_source_available_this_turn(
        state,
        config,
        building_id=_BUILDING_WAGON_YARD,
    )


def _wagon_yard_target_sources_for_building(
    state: GameState,
    config: GameConfig,
    *,
    target_building_id: str,
) -> tuple[str, ...]:
    if target_building_id == _BUILDING_WAGON_YARD:
        return ()

    player_slots = state.player_state(state.active_player).player_board_slots
    if (
        target_building_id in player_slots.active_buildings
        or target_building_id in player_slots.donated_buildings
    ):
        return ()
    if any(
        target_building_id in state.player_state(candidate).player_board_slots.donated_buildings
        for candidate in (PlayerId(index) for index in range(state.player_count))
    ):
        return ()

    sources: list[str] = []
    if target_building_id in state.building_market and is_building_live(state, target_building_id):
        sources.append("market")

    for opponent in _opponents(state, state.active_player):
        opponent_slots = state.player_state(opponent).player_board_slots
        if target_building_id not in opponent_slots.active_buildings:
            continue
        if building_live_round(state, target_building_id) is not None and not is_building_live(
            state, target_building_id
        ):
            continue
        sources.append(_player_label(opponent))
    return tuple(sources)


def _scriptorium_can_affect_action(action: FullTurnAction) -> bool:
    """Return True when Scriptorium can change this action's outcome."""
    return action.resolution not in (
        TurnResolutionType.TITHE,
        TurnResolutionType.GIVE_ALMS_DONATE_BUILDING,
    )


def _customs_house_can_affect_action(action: FullTurnAction) -> bool:
    """Return True when Customs House can change this action's outcome."""
    return action.resolution is TurnResolutionType.TAXATION


def _with_scriptorium_effective_acolyte_fields(
    action: FullTurnAction,
    *,
    option: _ScriptoriumEffectiveAcolyteOption,
) -> FullTurnAction:
    source_label = (
        "own_active"
        if option.source.source_type == "own_active"
        else None
    )
    updated = replace(
        action,
        effective_acolyte_building_id=option.building_id,
        effective_acolyte_building_source=source_label,
    )
    return updated


def _with_customs_house_taxation_fields(
    action: FullTurnAction,
    *,
    option: _CustomsHouseTaxationOption,
) -> FullTurnAction:
    source_label = (
        "own_active"
        if option.source.source_type == "own_active"
        else None
    )
    updated = replace(
        action,
        taxation_majority_building_id=option.building_id,
        taxation_majority_building_source=source_label,
    )
    return updated


def _legal_action_variants_for_resolution(
    *,
    state: GameState,
    config: GameConfig,
    origin: int,
    route: tuple[int, ...],
    selected_duty: int,
    resolution: TurnResolutionType,
    silver_cost: int = 0,
) -> tuple[FullTurnAction, ...]:
    """Return deterministic action variants for one duty-resolution option.

    THE TILE'S SILVER IS PAID OUT OF WHAT THE HIRE LEAVES, which is why `silver_cost` has to come
    in here. A fee is paid when the building is hired and the duty after, so a seat holding one
    silver, hiring in silver and taking a duty that costs one has nothing left to pay the tile
    with. Each way of settling the hire comes with the position it leaves -- its fee, the Wagon
    Yard's free hire or the Bank's silver -- and the tile's silver is asked of that.
    """
    plain = FullTurnAction(
        origin=origin,
        route=route,
        selected_duty=selected_duty,
        resolution=resolution,
    )
    building_key = _SIMPLE_BONUS_BUILDING_BY_ACTION.get(resolution)
    if building_key is None:
        return (plain,)
    return (plain,) + tuple(
        _with_action_hire(plain, building_id=building_key, source=hired)
        for hired, after_hire in _action_hire_states(state, config, building_key=building_key)
        if after_hire.player_state(state.active_player).resources.silver >= silver_cost
    )


def _apply_end_turn_relocation_to_state(
    state: GameState,
    *,
    player: PlayerId,
    relocation: _ResolvedEndTurnRelocation,
) -> GameState:
    player_state = state.player_state(player)
    player_vector = player_state.workforce.mancala
    if player_vector[relocation.from_position] <= 0:
        raise TransitionValidationError(
            "Library relocation requires at least one acting-player acolyte in City."
        )

    if relocation.to_pool == _LIBRARY_ABBEY_TARGET:
        updated_vector = list(player_vector)
        updated_vector[relocation.from_position] -= 1
        updated_workforce = replace(
            player_state.workforce,
            mancala=tuple(updated_vector),
            abbey=player_state.workforce.abbey + 1,
        )
        updated_player_state = replace(player_state, workforce=updated_workforce)
        return state.with_player_state(player, updated_player_state)

    to_position = relocation.to_position
    if to_position is None:
        raise TransitionValidationError("Library Duty target position is missing.")
    relocated_vector = _relocate_one_acolyte_in_mancala_vector(
        player_vector,
        from_position=relocation.from_position,
        to_position=to_position,
    )
    return state.with_player_vector(player, relocated_vector)


def _route_requires_kogge(action: FullTurnAction, config: GameConfig) -> bool:
    return _route_requires_kogge_for_origin_route(
        origin=action.origin,
        route=action.route,
        board=config.board,
    )


def _action_has_route_building(action: FullTurnAction, building_id: str) -> bool:
    return (
        action.sow_route_building_id == building_id
        or action.sow_route_secondary_building_id == building_id
    )


def _action_route_building_source_label(
    action: FullTurnAction,
    *,
    building_id: str,
) -> str | None:
    if action.sow_route_building_id == building_id:
        return action.sow_route_building_source
    if action.sow_route_secondary_building_id == building_id:
        return action.sow_route_secondary_building_source
    return None


def _resolved_scriptorium_effective_acolyte_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
) -> _ResolvedScriptoriumEffectiveAcolyte | None:
    building_id = action.effective_acolyte_building_id
    source_label = action.effective_acolyte_building_source
    if building_id is None:
        if source_label is not None:
            raise TransitionValidationError(
                "effective_acolyte_building_source requires effective_acolyte_building_id."
            )
        return None

    if building_id != _BUILDING_SCRIPTORIUM:
        raise TransitionValidationError(
            "Only Scriptorium is supported for effective_acolyte_building fields."
        )

    source = _modifier_building_source_available_this_turn(
        state,
        config,
        building_id=_BUILDING_SCRIPTORIUM,
    )
    if source is None:
        raise TransitionValidationError("Scriptorium is unavailable in current state.")
    if source.source_type == "own_active":
        if source_label != "own_active":
            raise TransitionValidationError(
                "Own-active Scriptorium modifier must set source=own_active."
            )
    elif _is_hired_source(source):
        if source_label is not None:
            raise TransitionValidationError(
                "Hired Scriptorium modifier must be enabled by its committed hire step, not action fields."
            )
    else:
        raise TransitionValidationError("Scriptorium is unavailable in current state.")

    return _ResolvedScriptoriumEffectiveAcolyte(
        building_id=_BUILDING_SCRIPTORIUM,
        source=source,
    )


def _resolved_customs_house_taxation_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
) -> _ResolvedCustomsHouseTaxation | None:
    building_id = action.taxation_majority_building_id
    source_label = action.taxation_majority_building_source
    if building_id is None:
        if source_label is not None:
            raise TransitionValidationError(
                "taxation_majority_building_source requires taxation_majority_building_id."
            )
        return None

    if action.resolution is not TurnResolutionType.TAXATION:
        raise TransitionValidationError(
            "Customs House Taxation modifier can only be used with taxation actions."
        )

    if building_id != _BUILDING_CUSTOMS_HOUSE:
        raise TransitionValidationError(
            "Only Customs House is supported for taxation_majority_building fields."
        )

    source = _modifier_building_source_available_this_turn(
        state,
        config,
        building_id=_BUILDING_CUSTOMS_HOUSE,
    )
    if source is None:
        raise TransitionValidationError("Customs House is unavailable in current state.")
    if source.source_type == "own_active":
        if source_label != "own_active":
            raise TransitionValidationError(
                "Own-active Customs House Taxation modifier must set source=own_active."
            )
    elif _is_hired_source(source):
        if source_label is not None:
            raise TransitionValidationError(
                "Hired Customs House modifier must be enabled by its committed hire step, not action fields."
            )
    else:
        raise TransitionValidationError("Customs House is unavailable in current state.")

    return _ResolvedCustomsHouseTaxation(
        building_id=_BUILDING_CUSTOMS_HOUSE,
        source=source,
    )


def _resolved_bank_payment_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
) -> _ResolvedBankPayment | None:
    building_id = action.bank_payment_building_id
    source_label = action.bank_payment_building_source
    replaced_resource = action.bank_payment_replaced_resource
    silver_amount = action.bank_payment_silver_amount
    if building_id is None:
        if any(
            field is not None
            for field in (source_label, replaced_resource, silver_amount)
        ):
            raise TransitionValidationError(
                "Bank payment fields require bank_payment_building_id."
            )
        return None
    if replaced_resource is None or silver_amount is None:
        raise TransitionValidationError(
            "Bank payment building, replaced resource, and silver amount must be set together."
        )

    if building_id != _BUILDING_BANK:
        raise TransitionValidationError("Only Bank is supported for bank_payment_building fields.")
    if replaced_resource not in _BANK_REPLACED_RESOURCES:
        replaced_text = ", ".join(_BANK_REPLACED_RESOURCES)
        raise TransitionValidationError(f"Bank replaced resource must be one of: {replaced_text}.")
    if silver_amount <= 0:
        raise TransitionValidationError("Bank silver substitution amount must be at least 1.")
    if action.resolution not in (
        TurnResolutionType.ORDINATION,
        TurnResolutionType.CONSTRUCT_BUILDING,
        TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED,
    ):
        # A DUTY'S OWN COSTS, WHICH IS ALL THESE FIELDS ARE FOR NOW. A hire fee paid in the
        # Bank's silver is recorded in `hire_payments` like every other hire payment and read
        # back by `_validate_the_banks_hires_for_action`.
        raise TransitionValidationError(
            "Bank payment substitution is only supported for Ordination and Construct building actions."
        )
    if any(resource == _RESOURCE_SILVER for _building, resource in action.hire_payments):
        _validate_the_banks_hires_for_action(
            state=state,
            config=config,
            player=player,
            action=action,
        )

    # ONE TRANSACTION, AND A COMMITTED STEP MAY ALREADY HAVE SPENT IT. The list of offers has
    # always asked this -- `_bank_source_available_this_turn` -- and a turn read back did not: a
    # step could pay a fee in the Bank's silver and the action then pay its duty in it too, as
    # long as nobody offered it. The same question is asked here now.
    if _the_banks_transaction_is_spent(state):
        raise TransitionValidationError(
            "The Bank has paid a hire's fee this turn and cannot pay a duty's cost as well; "
            "the Bank settles one transaction a turn."
        )

    # AND THE BANK IS THE SEAT'S OWN OR ONE A STEP HAS ALREADY HIRED. An action used to be able to
    # hire a Bank itself, by naming where it stood and what it paid for it. That was the only way
    # in before the hire became a committed step and it has not been offered since; it was still
    # accepted, a second spelling of the same turn. `_modifier_building_source_available_this_turn`
    # answers for exactly the two that are left.
    source = _modifier_building_source_available_this_turn(
        state,
        config,
        building_id=_BUILDING_BANK,
    )
    if source is None:
        raise TransitionValidationError(
            "No Bank is in hand: a Bank that is not the seat's own is hired by a step of its "
            "own, before the turn it pays for."
        )
    if source.source_type == "own_active":
        if source_label != "own_active":
            raise TransitionValidationError(
                "Own-active Bank payment substitution must set source=own_active."
            )
    elif source_label is not None:
        # THE STEP THAT HIRED IT NAMED WHERE IT STOOD AND PAID FOR IT. A payment that names the
        # place again is asking to hire it again.
        raise TransitionValidationError(
            "A Bank hired by a step is named by no source on the action it pays for."
        )

    return _ResolvedBankPayment(
        building_id=_BUILDING_BANK,
        source=source,
        replaced_resource=replaced_resource,
        silver_amount=silver_amount,
    )


def _settled_action_hire(
    state: GameState,
    *,
    acting_player: PlayerId,
    source: BuildingAbilitySource,
    bank_payment: _ResolvedBankPayment | None,
    action_id: str,
    config: GameConfig,
) -> tuple[GameState, GameEvent]:
    """Settle one hire a turn carries, by payment or by the Wagon Yard, and say which it was.

    THE FIVE PLACES A TURN PAYS FOR A HIRE ALL ASKED THE SAME TWO QUESTIONS and neither of them
    was "did anybody actually pay". A source the Wagon Yard settled has no cost and no resource,
    so the payment it was handed to died in `apply_building_hire_payment` with "missing
    cost/resource details" -- a turn that enumerated perfectly well and then refused to apply.
    """
    if source.free_hire_enabler is not None:
        return state, _wagon_yard_free_hire_event(
            actor=acting_player,
            action_id=action_id,
            target_building_id=source.building_key,
            target_source=_hired_building_source_label(source),
            config=config,
        )
    paid_state, payment = _apply_hire_payment_with_bank_substitution(
        state,
        acting_player=acting_player,
        source=source,
        bank_payment=bank_payment,
    )
    return paid_state, _building_hired_event(
        source=source,
        payment=payment,
        actor=acting_player,
        action_id=action_id,
        config=config,
    )


def _apply_hire_payment_with_bank_substitution(
    state: GameState,
    *,
    acting_player: PlayerId,
    source: BuildingAbilitySource,
    bank_payment: _ResolvedBankPayment | None,
) -> tuple[GameState, BuildingHirePayment]:
    """Settle one resolution-level hire, replacing its full resource cost when Bank targets it."""
    try:
        return apply_building_hire_payment(
            state,
            acting_player=acting_player,
            source=source,
        )
    except ValueError as exc:
        raise TransitionValidationError(str(exc)) from exc


def _validate_the_banks_hires_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
) -> tuple[str, ...]:
    """Check every hire this action paid for in the Bank's silver, and return which they were.

    THE ACTION SAYS IT BY WHAT IT PAID. A fee is owed in the resource the Merchant named, so
    silver recorded in `hire_payments` against a fee owed in wheat or stone is a substitution,
    and the Bank is the only building that makes one. There is no separate field to keep in step
    with the payment, which is the whole reason this reads the way it does.

    AND THE POSITION SAYS WHETHER IT WAS ALLOWED. `_hire_source_for_action` takes the recorded
    silver at face value because by the time it runs the fee may already have been paid out of
    the stock it would have had to check. This runs first, against the state the turn began in,
    and is the only thing that asks whether a Bank was in hand at all.

    ONE TRANSACTION, COUNTED ACROSS BOTH THINGS THE BANK CAN DO. A turn may replace a hire fee or
    a duty cost, not one of each and not two of either: the card gives one transaction and the
    two shapes are two uses of it, not two allowances.
    """
    paid_in_silver = tuple(
        building_id
        for building_id, resource in action.hire_payments
        if resource == _RESOURCE_SILVER
    )
    substituted: list[str] = []
    for building_id in paid_in_silver:
        source = _source_this_turn(
            state,
            config,
            acting_player=player,
            building_key=building_id,
        )
        if _fee_the_banks_silver_could_replace(source, building_id=building_id):
            substituted.append(building_id)
    if not substituted:
        return ()
    if len(substituted) > 1:
        listed = ", ".join(sorted(substituted))
        raise TransitionValidationError(
            "Action pays two hire fees in the Bank's silver "
            f"({listed}); the Bank settles one transaction a turn."
        )
    if action.bank_payment_building_id is not None:
        raise TransitionValidationError(
            f"Action pays {substituted[0]}'s hire in the Bank's silver and also names a Bank "
            "payment for its own costs; the Bank settles one transaction a turn."
        )
    if _bank_source_available_this_turn(state, config) is None:
        raise TransitionValidationError("Bank is unavailable in current state.")
    return tuple(substituted)


def _resolved_wagon_yard_free_hire_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
) -> _ResolvedWagonYardFreeHire | None:
    fields = (
        action.free_hire_enabler_building_id,
        action.free_hire_target_building_id,
        action.free_hire_target_building_source,
    )
    field_count = sum(field is not None for field in fields)
    if field_count == 0:
        return None
    if field_count != len(fields):
        raise TransitionValidationError(
            "free_hire_enabler_building_id, free_hire_target_building_id, and free_hire_target_building_source must be set together."
        )

    enabler_building_id = action.free_hire_enabler_building_id
    target_building_id = action.free_hire_target_building_id
    target_source = action.free_hire_target_building_source
    assert enabler_building_id is not None
    assert target_building_id is not None
    assert target_source is not None

    if enabler_building_id != _BUILDING_WAGON_YARD:
        raise TransitionValidationError(
            "Only Wagon Yard is supported for free_hire_enabler_building_id."
        )
    if target_building_id == _BUILDING_WAGON_YARD:
        raise TransitionValidationError("Wagon Yard cannot free its own hire.")
    if target_source in ("own_active", _player_label(player)):
        raise TransitionValidationError(
            "Wagon Yard free-hire target source cannot be own active building."
        )
    if _wagon_yard_source_available_this_turn(state, config) is None:
        raise TransitionValidationError("Wagon Yard is unavailable in current state.")

    legal_sources = set(
        _wagon_yard_target_sources_for_building(
            state,
            config,
            target_building_id=target_building_id,
        )
    )
    if target_source not in legal_sources:
        raise TransitionValidationError(
            "Wagon Yard free-hire target source is unavailable in current state."
        )
    # AND THE ACTION HAS TO BE USING WHAT IT FREED, which it says by naming the building as one of
    # its hires, from that same source, with nothing recorded against it in `hire_payments`. There
    # used to be a per-building table here saying which effects an action could carry; the action
    # says it itself, and saying it twice is how the table came to be wrong about four buildings.
    if _action_hired_building_source_label(action, building_id=target_building_id) != target_source:
        raise TransitionValidationError(
            "Wagon Yard free-hire target must be the building this action hires, from that source."
        )
    if target_building_id in dict(action.hire_payments):
        raise TransitionValidationError(
            "Wagon Yard free-hire target cannot also record a hire payment."
        )
    return _ResolvedWagonYardFreeHire(
        enabler_building_id=_BUILDING_WAGON_YARD,
        target_building_id=target_building_id,
        target_source=target_source,
    )


def _resolved_conversion_for_step(
    state: GameState,
    config: GameConfig,
    step: BuildingConversionStep,
) -> _ResolvedGrainStoreConversion:
    valid_directions = {
        _BUILDING_GRAIN_STORE: (_GRAIN_STORE_BUY_WHEAT, _GRAIN_STORE_SELL_WHEAT),
        _BUILDING_INDULGENCES: (_INDULGENCES_BUY_PIETY, _INDULGENCES_SELL_PIETY),
        _BUILDING_STONE_YARD: (_STONE_YARD_BUY_STONE, _STONE_YARD_SELL_STONE),
        _BUILDING_BREWERY: (_BREWERY_SELL_WHEAT_FOR_SILVER,),
    }
    directions = valid_directions.get(step.building_id)
    if directions is None:
        raise TransitionValidationError(
            f"Unsupported building conversion step: {step.building_id}."
        )
    if step.direction not in directions:
        raise TransitionValidationError(
            f"Invalid {step.building_id} conversion direction: {step.direction}."
        )
    if step.amount <= 0 or (step.building_id == _BUILDING_BREWERY and step.amount != 1):
        raise TransitionValidationError(
            f"Invalid {step.building_id} conversion amount: {step.amount}."
        )

    source = _source_this_turn(
        state,
        config,
        acting_player=state.active_player,
        building_key=step.building_id,
    )
    source = _step_source_with_free_hire_honoured(state, config, step, source)
    # A hire the Wagon Yard settles names no resource, so there is no payment to check against
    # the Merchant's counter and none to refuse an own-active source for.
    if source.free_hire_enabler is None and _is_hired_source(source):
        if source.hire_resource == CORNUCOPIA_COUNTER:
            if step.hire_payment not in CORNUCOPIA_HIRE_RESOURCES:
                raise TransitionValidationError(
                    f"Turn step must choose a hire payment for {step.building_id}."
                )
            source = replace(
                source,
                hire_resource=step.hire_payment,
                hire_resource_chosen=True,
            )
        elif step.hire_payment is not None and step.hire_payment != source.hire_resource:
            raise TransitionValidationError(
                f"Turn step hire payment does not match {step.building_id} source."
            )
    elif source.free_hire_enabler is None and step.hire_payment is not None:
        raise TransitionValidationError("Own-active conversion steps cannot name a hire payment.")

    if not source.usable:
        raise TransitionValidationError(f"{step.building_id} is unavailable in current state.")
    expected_source = _hired_building_source_label(source)
    if step.source != expected_source:
        raise TransitionValidationError(
            f"{step.building_id} conversion source does not match resolved source: "
            f"expected {expected_source}."
        )
    return _ResolvedGrainStoreConversion(
        building_id=step.building_id,
        source=source,
        direction=step.direction,
        amount=step.amount,
        bank_replaced_resource=step.bank_replaced_resource,
    )


def _resolved_cloisters_route_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
) -> _ResolvedCloistersRoute | None:
    has_cloisters_building = _action_has_route_building(action, _ROUTE_BUILDING_CLOISTERS)
    has_omitted_location = action.sow_route_omitted_location is not None
    if not has_cloisters_building:
        if has_omitted_location:
            raise TransitionValidationError(
                "sow_route_omitted_location requires a Cloisters sow-route modifier."
            )
        return None

    source_label = _action_route_building_source_label(
        action,
        building_id=_ROUTE_BUILDING_CLOISTERS,
    )
    omitted_location = action.sow_route_omitted_location
    if omitted_location is None:
        raise TransitionValidationError("Cloisters actions must set sow_route_omitted_location.")

    source = _source_this_turn(
        state,
        config,
        acting_player=player,
        building_key=_ROUTE_BUILDING_CLOISTERS,
    )
    source = _hire_source_for_action(source, action)
    if not source.usable:
        raise TransitionValidationError("Cloisters is unavailable in current state.")

    expected_source_label = _own_or_hired_building_source_label(source)
    if source_label != expected_source_label:
        raise TransitionValidationError(
            "Cloisters route source does not match the action's available building source: "
            f"expected {expected_source_label}."
        )

    action_uses_kogge = _action_has_route_building(action, _ROUTE_BUILDING_KOGGE)
    if action_uses_kogge:
        if not _is_legal_route_with_kogge_and_cloisters_skip(
            origin=action.origin,
            route=action.route,
            board=config.board,
            omitted_location=omitted_location,
        ):
            raise TransitionValidationError(
                "Cloisters action route/skip fields do not form a legal Kogge candidate route."
            )
    elif not _is_legal_route_with_cloisters_skip(
        origin=action.origin,
        route=action.route,
        board=config.board,
        omitted_location=omitted_location,
    ):
        raise TransitionValidationError(
            "Cloisters action route/skip fields do not form a legal candidate route."
        )

    return _ResolvedCloistersRoute(
        source=source,
        omitted_location=omitted_location,
    )


def _resolved_kogge_source_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
) -> BuildingAbilitySource | None:
    action_has_kogge_fields = _action_has_route_building(action, _ROUTE_BUILDING_KOGGE)
    route_uses_kogge = _route_requires_kogge(action, config)
    if (
        not route_uses_kogge
        and action_has_kogge_fields
        and _action_has_route_building(action, _ROUTE_BUILDING_CLOISTERS)
        and action.sow_route_omitted_location is not None
    ):
        route_uses_kogge = _is_legal_route_with_kogge_and_cloisters_skip(
            origin=action.origin,
            route=action.route,
            board=config.board,
            omitted_location=action.sow_route_omitted_location,
        )
    if not route_uses_kogge:
        if action_has_kogge_fields:
            raise TransitionValidationError(
                "Kogge sow-route fields are only legal when route uses Kogge-reversed City spokes."
            )
        return None

    source = _source_this_turn(
        state,
        config,
        acting_player=player,
        building_key=_ROUTE_BUILDING_KOGGE,
    )
    source = _hire_source_for_action(source, action)
    if not source.usable:
        raise TransitionValidationError(
            "Route requires Kogge-reversed City spokes, but Kogge is unavailable."
        )
    source_label = _action_route_building_source_label(
        action,
        building_id=_ROUTE_BUILDING_KOGGE,
    )
    if not action_has_kogge_fields:
        raise TransitionValidationError("Kogge route must include its sow-route building id.")
    expected_source_label = _own_or_hired_building_source_label(source)
    if source_label != expected_source_label:
        raise TransitionValidationError(
            "Kogge route source does not match the action's available building source: "
            f"expected {expected_source_label}."
        )
    return source


def _resolved_simple_bonus_source_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
    building_key: str,
    bank_payment: _ResolvedBankPayment | None = None,
) -> BuildingAbilitySource | None:
    """Resolve and validate simple building-bonus source against action hire fields."""
    source = _source_this_turn(
        state,
        config,
        acting_player=player,
        building_key=building_key,
    )
    source = _hire_source_for_action(source, action)
    action_has_hire_fields = action.hired_building_id is not None

    if source.source_type == "own_active" and source.usable:
        if action_has_hire_fields:
            raise TransitionValidationError(
                f"{building_key} is own-active; action must not include hired building fields."
            )
        return source

    if source.source_type in ("live_market_hire", "opponent_active_hire") and source.usable:
        expected_source_label = _hired_building_source_label(source)
        # A HIRE THAT MAY BE MADE IS NOT A HIRE THAT MUST BE. This used to refuse the action
        # outright, which is the same rule the enumerator held: a Well on the market made the
        # hired Produce Wheat the only one there was. These four add to an action rather than
        # enabling it, so declining is a turn -- and the source is answered as absent, which is
        # what every caller already reads as "no bonus".
        if not action_has_hire_fields:
            return None
        if action.hired_building_id != building_key:
            raise TransitionValidationError(
                f"Action hired_building_id must be {building_key} for this resolution."
            )
        if action.hired_building_source != expected_source_label:
            raise TransitionValidationError(
                "Action hired_building_source does not match resolved source: "
                f"expected {expected_source_label}."
            )
        return source

    if action_has_hire_fields:
        raise TransitionValidationError(f"{building_key} is not hire-usable in current state.")
    return None


def _resolved_infirmary_source_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
    duty_value: int,
    silver_cost: int,
    ordination_wheat_cost: int = 0,
    mode: str,
    bank_payment: _ResolvedBankPayment | None = None,
) -> BuildingAbilitySource | None:
    """Resolve/validate Infirmary source for allocation or ordination actions."""
    source = _source_this_turn(
        state,
        config,
        acting_player=player,
        building_key="infirmary",
    )
    source = _hire_source_for_action(source, action)
    action_hires_infirmary = action.hired_building_id == "infirmary"
    uses_infirmary_bonus = False
    if mode == "allocation":
        uses_infirmary_bonus = True
        if action_hires_infirmary:
            uses_infirmary_bonus = len(action.allocation_moves) > duty_value
    elif mode == "ordination":
        uses_infirmary_bonus = len(action.ordination_steps) > duty_value
    else:
        raise TransitionValidationError(f"Unknown infirmary action mode: {mode}.")

    if source.source_type == "own_active" and source.usable:
        if action_hires_infirmary:
            raise TransitionValidationError(
                "Infirmary is own-active; action must not include hired building fields."
            )
        return source if uses_infirmary_bonus else None

    if _is_hired_source(source) and source.usable:
        if not action_hires_infirmary:
            return None
        expected_source_label = _hired_building_source_label(source)
        if action.hired_building_source != expected_source_label:
            raise TransitionValidationError(
                "Action hired_building_source does not match resolved source: "
                f"expected {expected_source_label}."
            )
        if not uses_infirmary_bonus:
            raise TransitionValidationError(
                "Infirmary hire fields are only legal when action uses the extra Infirmary bonus."
            )
        required_wheat = ordination_wheat_cost if mode == "ordination" else 0
        affordability_source = source
        if not _can_afford_resolution_costs(
            state.player_state(player),
            required_silver=silver_cost,
            required_wheat=required_wheat,
            hired_source=affordability_source,
        ):
            raise TransitionValidationError(
                "Infirmary hire plus duty costs are not affordable for this action."
            )
        return source

    if action_hires_infirmary:
        raise TransitionValidationError("Infirmary is not hire-usable in current state.")
    return None


def _resolved_chapter_house_source_for_allocation(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
    silver_cost: int,
    bank_payment: _ResolvedBankPayment | None = None,
) -> BuildingAbilitySource | None:
    """Resolve Chapter House for one Allocation, requiring a hired source to raise capacity."""
    source = _source_this_turn(
        state,
        config,
        acting_player=player,
        building_key="chapter_house",
    )
    source = _hire_source_for_action(source, action)
    action_hires_chapter_house = action.hired_building_id == "chapter_house"

    if source.source_type == "own_active" and source.usable:
        if action_hires_chapter_house:
            raise TransitionValidationError(
                "Chapter House is own-active; action must not include its hire fields."
            )
        return source

    if _is_hired_source(source) and source.usable:
        if not action_hires_chapter_house:
            return None
        expected_source_label = _hired_building_source_label(source)
        if action.hired_building_source != expected_source_label:
            raise TransitionValidationError(
                "Chapter House hire source does not match resolved source: "
                f"expected {expected_source_label}."
            )
        if not _allocation_sequence_uses_chapter_house(
            player_state=state.player_state(player),
            moves=action.allocation_moves,
        ):
            raise TransitionValidationError(
                "Chapter House hire fields are only legal when Allocation places a second acolyte "
                "on a Special Activity."
            )
        affordability_source = source
        if not _can_afford_resolution_costs(
            state.player_state(player),
            required_silver=silver_cost,
            hired_source=affordability_source,
        ):
            raise TransitionValidationError(
                "Chapter House hire plus duty costs are not affordable for this action."
            )
        return source

    if action_hires_chapter_house:
        raise TransitionValidationError("Chapter House is not hire-usable in current state.")
    return None


def _hired_building_source_label(source: BuildingAbilitySource) -> str:
    if source.source_type == "live_market_hire":
        return "market"
    if source.source_type == "opponent_active_hire":
        return source.owner or "unknown"
    return source.source_type


def _own_or_hired_building_source_label(source: BuildingAbilitySource) -> str:
    """The serialized label for an own-active or hired building source."""
    if source.source_type == "own_active":
        return "own_active"
    return _hired_building_source_label(source)


def _is_hired_source(source: BuildingAbilitySource) -> bool:
    return source.source_type in ("live_market_hire", "opponent_active_hire")


def _step_hire_is_freed_by_wagon_yard(step: TurnStep) -> bool:
    """Whether this committed step's hire was settled by the Wagon Yard rather than paid for.

    A hired source always costs something unless a building's effect settles it, and the only
    building that settles one is the Wagon Yard. So a step that names a hired source and carries
    no hire payment is its free hire, written down. This reads the step rather than resolving the
    source again, because by the time a step is applied the payment has already been decided and
    the ability lookup would answer about the state after it.
    """
    return step.source != "own_active" and step.hire_payment is None


def _step_source_with_free_hire_honoured(
    state: GameState,
    config: GameConfig,
    step: TurnStep,
    source: BuildingAbilitySource,
) -> BuildingAbilitySource:
    """The step's resolved source, marked with whatever settled its fee -- free hire or silver.

    THE STEP IS ASKED, NOT THE STATE. Free and paid are both legal for the same building in the
    same position now -- a seat with silver and an unspent Wagon Yard may pay for one hire and
    free another -- so which one a step means can only come from the step. It says free by naming
    a hired source and no payment; `_step_hire_is_freed_by_wagon_yard` is that reading. The state
    is still asked whether the free hire was available, which is what makes the claim legal.

    AND IT SAYS SILVER THE SAME WAY, by recording a payment in a coin the Merchant did not name.
    Only the Bank makes that possible, so the step needs no field to say which building did it;
    the state is asked whether a Bank was in hand and unspent, exactly as it is asked about the
    Wagon Yard. Honouring it here rather than at each of the four places a step's payment is
    checked is what keeps those four asking one question.
    """
    if _step_hire_is_freed_by_wagon_yard(step):
        if not _activation_is_free_with_wagon_yard(
            state,
            config,
            building_id=step.building_id,
            source=source,
        ):
            # IT USED TO BE CHARGED THE ORDINARY FEE AND TAKEN. A step that named no payment
            # where no Wagon Yard could settle it paid in the Merchant's resource all the same,
            # and `_buildings_spent_by_step` -- which reads the step and not the state -- then
            # wrote a Wagon Yard the seat did not hold into the turn's used buildings. Never
            # offered; a second spelling of the paid step, with a false record after it.
            raise TransitionValidationError(
                f"Turn step names no payment for {step.building_id}, and no Wagon Yard is in "
                "hand to settle its hire."
            )
        return _source_hired_for_free_wagon_yard(source)
    if step.hire_payment == _RESOURCE_SILVER and _the_banks_silver_pays_this_hire(
        state,
        config,
        building_id=step.building_id,
        source=source,
    ):
        return _source_hired_with_the_banks_silver(source)
    return source


def _buildings_spent_by_step(step: TurnStep) -> frozenset[str]:
    """The buildings a committed step uses up: its own, and the Wagon Yard when that paid for it.

    ONE FREE HIRE, AND TAKING IT SPENDS THE WAGON YARD. It is not a permitter -- see
    PERMITTER_BUILDING_IDS, which subtracts it by name -- so the turn that takes its hire has
    nothing left to take, and the record of the turn has to say so. Every other modifier reads its
    own name in `used_buildings` as "paid for, and therefore mine for the rest of the turn"; this
    one reads it as "used up", which is why `_wagon_yard_source_available_this_turn` checks for it
    before anything else.
    """
    if _step_hire_is_freed_by_wagon_yard(step):
        return frozenset({step.building_id, _BUILDING_WAGON_YARD})
    return frozenset({step.building_id})


def _building_source_hire_payment(source: BuildingAbilitySource) -> str | None:
    """The resource paid to hire a source, or none when nothing is paid for it.

    Nothing is paid for an own-active source, and nothing is paid for a hire another building's
    effect settles -- see `BuildingAbilitySource.free_hire_enabler`. A step or action built from
    such a source therefore carries a hired source label and no hire payment, which is how a free
    hire has always been written down and is what validation reconstructs.
    """
    if source.free_hire_enabler is not None:
        return None
    return source.hire_resource if _is_hired_source(source) else None


def _activatable_building_source(
    state: GameState, config: GameConfig, *, building_key: str
) -> BuildingAbilitySource | None:
    """The active player's own or hired source for a building whose ability they may use now.

    “Activatable” excludes neither-own-nor-hired sources, and unavailable ones except where a
    building the player already has would lift the refusal -- a fee the Wagon Yard's free hire
    would settle, or one the Bank's silver would pay, is not a reason the ability cannot be used.
    It still does not cover the separate hired-only or in-turn route-source predicates.
    """
    source = _source_this_turn(
        state,
        config,
        acting_player=state.active_player,
        building_key=building_key,
    )
    if source.usable and (source.source_type == "own_active" or _is_hired_source(source)):
        return source
    if _activation_is_free_with_wagon_yard(
        state,
        config,
        building_id=building_key,
        source=source,
    ):
        # A PRICE IS NOT A REASON WHEN THE WAGON YARD IS PAYING. The building is hireable; only
        # the fee stood in the way, and that is the one refusal its owner can lift. The source
        # goes back to reading as a hire so every enumerator below asks the same questions of it
        # as of any other, and `_hire_payment_states` is where the free variant is added.
        return _source_restored_as_hireable(source)
    if _the_banks_silver_pays_this_hire(
        state,
        config,
        building_id=building_key,
        source=source,
    ):
        # NOR WHEN THE BANK IS PAYING IT IN SILVER. Same refusal, same lifting, a different
        # second coin: the seat holds no wheat but holds the silver the Bank lets it spend
        # instead. `_hire_payment_states` adds that variant beside the others.
        return _source_restored_as_hireable(source)
    return None


def _resolved_mill_source_for_action(
    *,
    state: GameState,
    config: GameConfig,
    player: PlayerId,
    action: FullTurnAction,
    required_wheat: int,
    silver_cost: int,
    additional_silver_cost: int = 0,
    additional_wheat_cost: int = 0,
    bank_payment: _ResolvedBankPayment | None = None,
) -> BuildingAbilitySource | None:
    """Resolve/validate Mill source for Give Alms paid or Ordination actions."""
    source = _source_this_turn(
        state,
        config,
        acting_player=player,
        building_key="mill",
    )
    source = _hire_source_for_action(source, action)
    action_hires_mill = action.hired_building_id == "mill"
    if required_wheat < 0:
        raise TransitionValidationError("Mill required wheat cannot be negative.")
    uses_mill_bonus = required_wheat > 0
    mill_wheat_cost = mill_actual_wheat_cost(required_wheat)

    if source.source_type == "own_active" and source.usable:
        if action_hires_mill:
            raise TransitionValidationError(
                "Mill is own-active; action must not include hired Mill fields."
            )
        return source if uses_mill_bonus else None

    if _is_hired_source(source) and source.usable:
        if not action_hires_mill:
            return None
        expected_source_label = _hired_building_source_label(source)
        if action.hired_building_source != expected_source_label:
            raise TransitionValidationError(
                "Action hired_building_source does not match resolved Mill source: "
                f"expected {expected_source_label}."
            )
        if not uses_mill_bonus:
            raise TransitionValidationError(
                "Mill hire fields are only legal when wheat cost is present."
            )
        affordability_source = source
        if not _can_afford_resolution_costs(
            state.player_state(player),
            required_silver=silver_cost + additional_silver_cost,
            required_wheat=mill_wheat_cost + additional_wheat_cost,
            hired_source=affordability_source,
        ):
            raise TransitionValidationError(
                "Mill hire plus duty costs are not affordable for this action."
            )
        return source

    if action_hires_mill:
        raise TransitionValidationError("Mill is not hire-usable in current state.")
    return None


def _can_afford_resolution_costs(
    player_state,
    *,
    required_stone: int = 0,
    required_silver: int = 0,
    required_wheat: int = 0,
    required_piety: int = 0,
    hired_source: BuildingAbilitySource | None = None,
) -> bool:
    """Return True when total resolution costs are jointly affordable."""
    required_stone = max(0, required_stone)
    required_silver = max(0, required_silver)
    required_wheat = max(0, required_wheat)
    required_piety = max(0, required_piety)

    if (
        hired_source is not None
        and _is_hired_source(hired_source)
        # A HIRE THE WAGON YARD SETTLES ADDS NOTHING TO THE JOINT COST. It names no resource, and
        # the check below reads a missing resource as "this hire cannot be paid for" -- true of a
        # hire the payer settles and exactly wrong for one they do not.
        and hired_source.free_hire_enabler is None
    ):
        if not hired_source.usable:
            return False
        if hired_source.hire_resource is None or hired_source.hire_cost <= 0:
            return False
        if hired_source.hire_resource == "stone":
            required_stone += hired_source.hire_cost
        elif hired_source.hire_resource == "silver":
            required_silver += hired_source.hire_cost
        elif hired_source.hire_resource == "wheat":
            required_wheat += hired_source.hire_cost
        elif hired_source.hire_resource == "piety":
            required_piety += hired_source.hire_cost
        else:
            return False

    resources = player_state.resources
    return (
        resources.stone >= required_stone
        and resources.silver >= required_silver
        and resources.wheat >= required_wheat
        and player_state.piety >= required_piety
    )


def _merchant_advance_event(
    *,
    actor: PlayerId,
    action_id: str,
    from_duty: str,
    to_duty: str,
    to_position: str,
    current_resource: str | None,
    cause: str | None = None,
) -> GameEvent:
    # The duty names alone do not tell a player where to look or what a hire will now cost, so
    # the tile it moved to and the counter standing on it travel with the event.
    details: dict[str, str] = {
        "from_duty": from_duty,
        "to_duty": to_duty,
        "to_position": to_position,
        "current_resource": current_resource if current_resource is not None else "none",
    }
    if cause is not None:
        details["cause"] = cause
    return GameEvent(
        event_type=EventType.MERCHANT_ADVANCE,
        actor=actor,
        action_id=action_id,
        details=make_event_details(**details),
    )


def _apply_guild_merchant_advance_to_state(
    state: GameState,
    *,
    actor: PlayerId,
    action_id: str,
    config: GameConfig,
) -> tuple[GameState, GameEvent]:
    from_duty = current_merchant_duty(state, config)
    next_merchant_position = advance_merchant_position(
        state.merchant_board_position,
        config,
    )
    next_state = state.with_merchant_board_position(next_merchant_position)
    to_duty = current_merchant_duty(next_state, config)
    current_resource = current_merchant_resource(next_state, config)
    event = _merchant_advance_event(
        actor=actor,
        action_id=action_id,
        from_duty=from_duty,
        to_duty=to_duty,
        to_position=merchant_position_name(next_merchant_position, config),
        current_resource=current_resource,
        cause="guild",
    )
    return next_state, event


def _apply_pulpit_workforce_move_to_state(
    state: GameState,
    *,
    actor: PlayerId,
    action_id: str,
) -> tuple[GameState, GameEvent]:
    player_state = state.player_state(actor)
    workforce = player_state.workforce
    if workforce.village < 1:
        raise ValueError("Pulpit free move requires at least 1 serf in Village after hire payment.")
    moved_workforce = replace(
        workforce,
        village=workforce.village - 1,
        abbey=workforce.abbey + 1,
    )
    next_state = state.with_player_state(
        actor,
        replace(player_state, workforce=moved_workforce),
    )
    workforce_event = GameEvent(
        event_type=EventType.WORKFORCE_MOVE,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            amount=1,
            unit="serf",
            from_pool="village",
            to_pool="abbey",
            wheat_paid=0,
            building=_BUILDING_PULPIT,
            player_line_suppressed=True,
        ),
    )
    return next_state, workforce_event


def _building_hired_event(
    *,
    source: BuildingAbilitySource,
    payment: BuildingHirePayment,
    actor: PlayerId,
    action_id: str,
    config: GameConfig,
) -> GameEvent:
    building_name = config.buildings.name_for_id(source.building_key)
    return GameEvent(
        event_type=EventType.BUILDING_HIRED,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building_id=source.building_key,
            building_name=building_name,
            source=_hired_building_source_label(source),
            payee=payment.payee,
            resource=payment.resource or "none",
            amount=payment.amount,
            # AND WHO MADE THAT COIN POSSIBLE, when the fee was owed in one resource and paid in
            # another. The Wagon Yard's free hire stamps the same key from its own builder, so a
            # reader asking "did another building settle this hire, and which" asks one question
            # of both. It is also where `_the_banks_transaction_is_spent` reads the Bank's one
            # transaction from.
            **(
                {"enabler_building": source.bank_hire_enabler}
                if source.bank_hire_enabler is not None
                else {}
            ),
        ),
    )


def _wagon_yard_free_hire_event(
    *,
    actor: PlayerId,
    action_id: str,
    target_building_id: str,
    target_source: str,
    config: GameConfig,
) -> GameEvent:
    building_name = config.buildings.name_for_id(target_building_id)
    return GameEvent(
        event_type=EventType.BUILDING_HIRED,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building_id=target_building_id,
            building_name=building_name,
            source=target_source,
            payee="none",
            resource="none",
            amount=0,
            free_with_wagon_yard=True,
            enabler_building=_BUILDING_WAGON_YARD,
        ),
    )


def _kogge_route_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
    route: tuple[int, ...],
    config: GameConfig,
) -> GameEvent:
    city_position = config.board.index_for_name("city")
    if not route:
        raise ValueError("Kogge route bonus event requires a non-empty route.")
    route_label = readable_route(city_position, (route[0],), positions=config.board.positions)
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building="kogge",
            action="sowing",
            enabled_route=route_label,
        ),
    )


def _cloisters_route_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
    omitted_location: int,
    config: GameConfig,
) -> GameEvent:
    omitted_name = config.board.positions[omitted_location]
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=_ROUTE_BUILDING_CLOISTERS,
            action="sowing",
            skipped_location=omitted_name,
        ),
    )


def _apply_grain_store_conversion_to_state(
    state: GameState,
    *,
    player: PlayerId,
    config: GameConfig,
    conversion: _ResolvedGrainStoreConversion,
) -> tuple[GameState, tuple[int, int, int, int]]:
    player_state = state.player_state(player)
    resources = player_state.resources
    piety_position = player_state.piety
    amount = conversion.amount
    if conversion.building_id == _BUILDING_BREWERY and amount != 1:
        raise ValueError("Brewery conversion amount must be exactly 1.")
    if amount <= 0:
        if conversion.building_id == _BUILDING_GRAIN_STORE:
            raise ValueError("Grain Store conversion amount must be at least 1.")
        if conversion.building_id == _BUILDING_INDULGENCES:
            raise ValueError("Indulgences conversion amount must be at least 1.")
        if conversion.building_id == _BUILDING_BREWERY:
            raise ValueError("Brewery conversion amount must be exactly 1.")
        raise ValueError("Stone Yard conversion amount must be at least 1.")

    if conversion.building_id == _BUILDING_GRAIN_STORE:
        if conversion.direction == _GRAIN_STORE_SELL_WHEAT:
            if resources.wheat < amount:
                raise ValueError(
                    "Grain Store sell conversion requires enough wheat after hire payment."
                )
            next_player_state = replace(
                player_state,
                resources=resources.add(wheat=-amount, silver=amount),
            )
            delta = (0, amount, -amount, 0)
        elif conversion.direction == _GRAIN_STORE_BUY_WHEAT:
            if resources.silver < amount:
                raise ValueError(
                    "Grain Store buy conversion requires enough silver after hire payment."
                )
            next_player_state = replace(
                player_state,
                resources=resources.add(silver=-amount, wheat=amount),
            )
            delta = (0, -amount, amount, 0)
        else:
            raise ValueError("Grain Store conversion direction must be buy_wheat or sell_wheat.")
    elif conversion.building_id == _BUILDING_INDULGENCES:
        if conversion.direction == _INDULGENCES_SELL_PIETY:
            if piety_position < amount:
                raise ValueError(
                    "Indulgences sell conversion requires enough piety after hire payment."
                )
            next_player_state = replace(
                player_state,
                piety=piety_position - amount,
                resources=resources.add(silver=amount),
            )
            delta = (0, amount, 0, -amount)
        elif conversion.direction == _INDULGENCES_BUY_PIETY:
            if resources.silver < amount:
                raise ValueError(
                    "Indulgences buy conversion requires enough silver after hire payment."
                )
            if piety_position + amount > config.piety.max_position:
                raise ValueError("Indulgences buy conversion exceeds piety track maximum.")
            next_player_state = replace(
                player_state,
                piety=piety_position + amount,
                resources=resources.add(silver=-amount),
            )
            delta = (0, -amount, 0, amount)
        else:
            raise ValueError("Indulgences conversion direction must be buy_piety or sell_piety.")
    elif conversion.building_id == _BUILDING_STONE_YARD:
        if conversion.direction == _STONE_YARD_SELL_STONE:
            if resources.stone < amount:
                raise ValueError(
                    "Stone Yard sell conversion requires enough stone after hire payment."
                )
            next_player_state = replace(
                player_state,
                resources=resources.add(stone=-amount, silver=amount),
            )
            delta = (-amount, amount, 0, 0)
        elif conversion.direction == _STONE_YARD_BUY_STONE:
            if resources.silver < amount:
                raise ValueError(
                    "Stone Yard buy conversion requires enough silver after hire payment."
                )
            next_player_state = replace(
                player_state,
                resources=resources.add(silver=-amount, stone=amount),
            )
            delta = (amount, -amount, 0, 0)
        else:
            raise ValueError("Stone Yard conversion direction must be buy_stone or sell_stone.")
    elif conversion.building_id == _BUILDING_BREWERY:
        if conversion.direction != _BREWERY_SELL_WHEAT_FOR_SILVER:
            raise ValueError("Brewery conversion direction must be sell_wheat_for_silver.")
        if resources.wheat < 1:
            raise ValueError("Brewery conversion requires at least 1 wheat after hire payment.")
        next_player_state = replace(
            player_state,
            resources=resources.add(wheat=-1, silver=2),
        )
        delta = (0, 2, -1, 0)
    else:
        raise ValueError(
            "Only Grain Store, Indulgences, Stone Yard, and Brewery are supported for building conversions."
        )

    next_state = state.with_player_state(
        player,
        next_player_state,
    )
    return next_state, delta


def _grain_store_conversion_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
    conversion: _ResolvedGrainStoreConversion,
) -> GameEvent:
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=conversion.building_id,
            action="conversion",
            conversion_direction=conversion.direction,
            amount=conversion.amount,
        ),
    )


def _bank_payment_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
    replaced_resource: str,
    silver_amount: int,
    paid_for: str | None = None,
) -> GameEvent:
    """The Bank's silver handed over in a resource's place, for a duty's cost or a sale's goods.

    `paid_for` NAMES THE BUILDING WHOSE SALE IT PAID and is absent for a duty's own cost, which
    is how every such event was written before a sale could be paid this way. A reader working
    out what a duty cost -- `pilgrim/io/board/duty.py` -- must not count a Brewery's wheat among
    it, and the turn's events hold both.
    """
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=_BUILDING_BANK,
            action=_BANK_PAYMENT_SUBSTITUTION,
            replaced_resource=replaced_resource,
            silver_amount=silver_amount,
            **({"paid_for": paid_for} if paid_for is not None else {}),
        ),
    )


def _guild_merchant_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
) -> GameEvent:
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=_BUILDING_GUILD,
            action="merchant_advance",
            steps=1,
            direction="clockwise",
        ),
    )


def _scriptorium_effective_acolyte_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
) -> GameEvent:
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=_BUILDING_SCRIPTORIUM,
            action="effective_acolyte_bonus",
            duty_relation_bonus=1,
            virtual_only=True,
        ),
    )


def _customs_house_taxation_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
) -> GameEvent:
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=_BUILDING_CUSTOMS_HOUSE,
            action="taxation_majority_override",
            duty_scope="occupied_duty_tiles",
            virtual_only=True,
        ),
    )


def _pulpit_workforce_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
) -> GameEvent:
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=_BUILDING_PULPIT,
            action="workforce_move",
            amount=1,
            from_pool="village",
            to_pool="abbey",
            wheat_paid=0,
        ),
    )


def _start_turn_building_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
    building_id: str,
    from_position: int,
    to_position: int,
    config: GameConfig,
) -> GameEvent:
    from_name = config.board.positions[from_position]
    to_name = config.board.positions[to_position]
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=building_id,
            action="start_turn_relocation",
            start_turn_from=from_name,
            start_turn_to=to_name,
        ),
    )


def _start_turn_relocation_event(
    *,
    actor: PlayerId,
    action_id: str,
    building_id: str,
    from_position: int,
    to_position: int,
    config: GameConfig,
) -> GameEvent:
    building_name = config.buildings.name_for_id(building_id)
    return GameEvent(
        event_type=EventType.START_TURN_RELOCATION,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=building_id,
            building_name=building_name,
            from_position=from_position,
            to_position=to_position,
            amount=1,
            player_line_suppressed=True,
        ),
    )


def _end_turn_building_bonus_event(
    *,
    actor: PlayerId,
    action_id: str,
    relocation: _ResolvedEndTurnRelocation,
) -> GameEvent:
    return GameEvent(
        event_type=EventType.BUILDING_BONUS,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=relocation.building_id,
            action="end_turn_relocation",
            end_turn_from="city",
            end_turn_to=relocation.to_pool,
        ),
    )


def _end_turn_relocation_event(
    *,
    actor: PlayerId,
    action_id: str,
    relocation: _ResolvedEndTurnRelocation,
    config: GameConfig,
) -> GameEvent:
    building_name = config.buildings.name_for_id(relocation.building_id)
    return GameEvent(
        event_type=EventType.END_TURN_RELOCATION,
        actor=actor,
        action_id=action_id,
        details=make_event_details(
            building=relocation.building_id,
            building_name=building_name,
            from_pool="city",
            to_pool=relocation.to_pool,
            amount=1,
            player_line_suppressed=True,
        ),
    )


def _refresh_resource_delta_event(
    events: list[GameEvent],
    *,
    actor: PlayerId,
    action_id: str,
    before_resources,
    after_resources,
) -> None:
    for index in range(len(events) - 1, -1, -1):
        event = events[index]
        if (
            event.event_type is EventType.RESOURCE_DELTA
            and event.actor is actor
            and event.action_id == action_id
        ):
            delta = _resource_delta_between(before_resources, after_resources)
            events[index] = GameEvent(
                event_type=EventType.RESOURCE_DELTA,
                actor=actor,
                action_id=action_id,
                details=make_event_details(
                    stone=delta[0],
                    silver=delta[1],
                    wheat=delta[2],
                ),
            )
            return


def _resource_delta_between(before, after) -> tuple[int, int, int]:
    return (
        after.stone - before.stone,
        after.silver - before.silver,
        after.wheat - before.wheat,
    )


def _refuse_a_mill_waiver_the_seat_cannot_hold(
    player_state,
    cost: Price,
    *,
    what: str,
) -> None:
    """The Mill waives the SPENDING and not the HOLDING, and this is where that is enforced.

    THE CARD SAYS THE WHEAT IS HELD. "Alms and Ordination Duties do not expend wheat if the player
    holds up to 2 wheat. A 3rd wheat must be held and spent if a 3rd action is taken." So the seat
    shows the wheat and keeps it; what the Mill saves is the spending of it.

    IT USED TO BE SPENDABLE OUT OF THIN AIR. Both branches credit the waiver to the purse before
    the payment, which is a neat way to write "not expended" and says nothing about what was
    there to begin with -- so a seat holding no wheat at all gave two wheat of alms, and a seat
    holding none took two ordination steps. The offers are no longer made; this is the rule
    itself, so a hand-made action or a replayed transcript meets the same answer.

    AND THE BANK'S SHARE IS NOT HELD, because the Bank really does pay: it replaces wheat with
    silver one for one, so the wheat it covers is never the seat's to show.
    """
    if cost.waived_wheat <= 0:
        return
    held_required = cost.shown_wheat
    if player_state.resources.wheat < held_required:
        raise TransitionValidationError(
            "%s names %d wheat with a Mill, and the seat holds %d: the Mill waives spending it, "
            "not holding it." % (what, held_required, player_state.resources.wheat)
        )


def _player_state_with_wheat_delta(player_state, *, wheat_delta: int):
    resources = player_state.resources.add(wheat=wheat_delta)
    if resources.wheat < 0:
        return None
    return replace(player_state, resources=resources)


def _construct_road_only_plans(
    *,
    duty_value: int,
    road_engineer_extra_roads: int,
) -> tuple[str, ...]:
    if duty_value <= 0:
        return ()

    max_extra_roads = max(0, road_engineer_extra_roads)
    return _construct_road_plans(max_extra_roads=max_extra_roads)


def _construct_building_plus_road_plans(
    *,
    duty_value: int,
    road_engineer_extra_roads: int,
) -> tuple[str, ...]:
    if duty_value < 2:
        return ()

    max_extra_roads = max(0, road_engineer_extra_roads)
    return _construct_road_plans(max_extra_roads=max_extra_roads)


def _construct_road_plans(*, max_extra_roads: int) -> tuple[str, ...]:
    plans: list[str] = []
    for extra_roads in range(max_extra_roads, -1, -1):
        plans.append(_construct_plan_with_extra_roads(extra_roads))
    return tuple(plans)


def _construct_plan_with_extra_roads(extra_roads: int) -> str:
    if extra_roads < 0:
        raise ValueError("extra_roads cannot be negative.")
    parts = [_CONSTRUCT_PLAN_ROAD]
    parts.extend(_CONSTRUCT_PLAN_EXTRA_ROAD for _ in range(extra_roads))
    return " + ".join(parts)


def _construct_plan_extra_road_count(plan: str) -> int:
    return sum(
        1
        for part in (piece.strip() for piece in plan.split("+"))
        if part == _CONSTRUCT_PLAN_EXTRA_ROAD
    )


def roads_in_construct_plan(plan: str | None) -> int | None:
    """How many roads a construct plan lays, or None where it lays none.

    THE ENGINE READS ITS OWN SENTENCE. The plan is a phrase the engine composes -- "road", or
    "road + road_engineer_extra_road" once the Road Engineer has bought another -- and a board
    that counted the pluses itself would be a second parser for a string with one author. That is
    finding 1 of the seam review in miniature: the page used to read node ids the same way.

    PUBLIC BECAUSE THE PROJECTION ASKS IT. `pilgrim/io/board/offers.py` publishes the count as the
    answer a player gives, so the number crosses the seam rather than the phrase.
    """
    if plan is None:
        return None
    return 1 + _construct_plan_extra_road_count(plan)


def _is_duty_value_building_bonus_event(event: GameEvent) -> bool:
    if event.event_type is not EventType.BUILDING_BONUS:
        return False
    return "duty_value_bonus" in dict(event.details)


def _is_allocation_capacity_building_bonus_event(event: GameEvent) -> bool:
    if event.event_type is not EventType.BUILDING_BONUS:
        return False
    details = dict(event.details)
    return (
        details.get("building") == "chapter_house"
        and details.get("action") == TurnResolutionType.ALLOCATION.value
        and details.get("second_acolyte") is True
    )


def _constructible_building_ids(
    *,
    state: GameState,
    player_state,
    config: GameConfig,
    building_market: tuple[str, ...],
) -> tuple[str, ...]:
    if not has_available_player_board_slot(player_state, config):
        return ()

    owned_buildings = set(player_state.player_board_slots.active_buildings).union(
        player_state.player_board_slots.donated_buildings
    )
    affordable_buildings: list[str] = []
    for building_id in building_market:
        if building_id in owned_buildings:
            continue
        try:
            definition = config.buildings.definition_by_id(building_id)
        except ValueError:
            continue
        if not is_building_live(state, building_id):
            continue
        if player_state.resources.stone >= definition.stone_cost:
            affordable_buildings.append(building_id)
    return tuple(affordable_buildings)


def _construct_market_candidate_building_ids(
    *,
    state: GameState,
    player_state,
    config: GameConfig,
    building_market: tuple[str, ...],
) -> tuple[str, ...]:
    if not has_available_player_board_slot(player_state, config):
        return ()

    owned_buildings = set(player_state.player_board_slots.active_buildings).union(
        player_state.player_board_slots.donated_buildings
    )
    candidate_buildings: list[str] = []
    for building_id in building_market:
        if building_id in owned_buildings:
            continue
        try:
            _definition = config.buildings.definition_by_id(building_id)
        except ValueError:
            continue
        if not is_building_live(state, building_id):
            continue
        candidate_buildings.append(building_id)
    return tuple(candidate_buildings)


def _opponents(state: GameState, player: PlayerId) -> tuple[PlayerId, ...]:
    return tuple(
        candidate
        for candidate in (PlayerId(index) for index in range(state.player_count))
        if candidate != player
    )


def _competing_counts(
    state: GameState,
    *,
    player: PlayerId,
    duty_position: int,
) -> tuple[int, ...]:
    opponent_counts = [
        state.player_vector(opponent_id)[duty_position] for opponent_id in _opponents(state, player)
    ]
    opponent_counts.append(state.dummy_at_position(duty_position))
    return tuple(opponent_counts)


def _effective_player_acolytes_for_duty_position(
    *,
    base_count: int,
    duty_position: int,
    relation_context: _DutyRelationModifierContext,
    config: GameConfig,
) -> int:
    if not relation_context.uses_scriptorium:
        return base_count
    if base_count <= 0:
        return base_count
    if duty_position not in config.duty_positions():
        return base_count
    return base_count + 1


def a_scriptorium_is_in_play(state: GameState, config: GameConfig) -> bool:
    """Whether the acting seat has a Scriptorium to count with on this turn.

    WHETHER, AND NOT WHERE, WHICH THIS GOT WRONG THE FIRST TIME. It used to answer with a
    vector: what every tile counts as, read off `state.acolytes`. That is where the acolytes
    stand BEFORE the sow, and the rule is "add one to the acolyte total on all Duty tiles that
    player occupies" -- occupies after sowing, which is when duty values are read. So the
    answer was a picture from one moment too early: the board walked its figures, the vector
    still named the tiles they had left, and every ghost disappeared the moment a player sowed.
    Reported from a played game as exactly that.

    WHERE IS THE BOARD'S AND IT IS NOT A RULE. The board walks those figures; it knows which
    tiles they are on because it put them there, and which of its tiles are duties rather than
    the City is its own layout. What it cannot know is whether this seat holds a live building
    -- owned, or hired by a step already taken -- which is a rule, and is this.

    THE SAME SHAPE AS THE CUSTOMS HOUSE, for the same reason, after the same mistake.
    """
    return _modifier_building_source_available_this_turn(
        state,
        config,
        building_id=_BUILDING_SCRIPTORIUM,
    ) is not None


def _duty_strength_for_position(
    state: GameState,
    config: GameConfig,
    *,
    player: PlayerId,
    duty_position: int,
    sowed_vector: tuple[int, ...],
    relation_context: _DutyRelationModifierContext,
) -> DutyStrength:
    player_count = _effective_player_acolytes_for_duty_position(
        base_count=sowed_vector[duty_position],
        duty_position=duty_position,
        relation_context=relation_context,
        config=config,
    )
    opponent_counts = _competing_counts(
        state,
        player=player,
        duty_position=duty_position,
    )
    return duty_strength(player_count, opponent_counts)


def _has_customs_house_taxation_majority(
    *,
    player: PlayerId,
    duty_position: int,
    sowed_vector: tuple[int, ...],
    relation_context: _DutyRelationModifierContext,
    config: GameConfig,
) -> bool:
    if not relation_context.uses_customs_house:
        return False
    if player != relation_context.acting_player:
        return False
    if duty_position not in config.duty_positions():
        return False
    return sowed_vector[duty_position] > 0


def a_customs_house_is_in_play(state: GameState, config: GameConfig) -> bool:
    """Whether the acting seat has a Customs House to use on this turn.

    WHETHER, AND NOT WHERE. The first version of this answered which tiles the building would
    carry, and it was wrong in a way only the board showed: it read the seat's acolytes from
    the state, which is where they stand BEFORE the sow, while the building acts on where the
    sow leaves them. By the time a player has chosen Taxation they have already walked, and in
    both written Customs House positions the seat is not even standing on the Taxation tile
    until it does. A list of tiles computed here is a list from one moment earlier.

    WHERE IS THE BOARD'S, AND IT IS NOT A RULE. The board is drawing those figures; it knows
    which tiles they are on because it put them there, and the City is a place rather than a
    duty in its own layout. What it cannot know is whether this seat holds a live building --
    owned, or hired by a step already taken -- which is a rule and is this.

    AND IT IS NOT CONDITIONED ON TAXATION, because the choice has not been made when this is
    asked. The building acts on Taxation alone, and the press that settles that is the board's
    own half-made turn.
    """
    return _modifier_building_source_available_this_turn(
        state,
        config,
        building_id=_BUILDING_CUSTOMS_HOUSE,
    ) is not None


def _taxation_duty_strength_for_position(
    state: GameState,
    config: GameConfig,
    *,
    player: PlayerId,
    duty_position: int,
    sowed_vector: tuple[int, ...],
    relation_context: _DutyRelationModifierContext,
) -> DutyStrength:
    if _has_customs_house_taxation_majority(
        player=player,
        duty_position=duty_position,
        sowed_vector=sowed_vector,
        relation_context=relation_context,
        config=config,
    ):
        return DutyStrength.MAJORITY
    return _duty_strength_for_position(
        state,
        config,
        player=player,
        duty_position=duty_position,
        sowed_vector=sowed_vector,
        relation_context=relation_context,
    )


@dataclass(frozen=True, slots=True)
class _SownReading:
    """One action's pre-sowing modifiers, resolved, with the vector its sow would leave."""

    player: PlayerId
    state_after_sow: GameState
    sowed_vector: tuple[int, ...]
    relation_context: _DutyRelationModifierContext


def _sown_reading_for_action(
    state: GameState,
    config: GameConfig,
    action: FullTurnAction,
) -> _SownReading:
    """Walk one action's pre-sowing modifiers and sow it, applying nothing else.

    Every read-only explanation of a duty needs the post-sowing picture, and each must reach it
    the way application does -- the Wagon Yard, the Cloisters, the Kogge, the Scriptorium and the
    Customs House all change either the route or the comparison that follows it.  One walk, so
    two explanations cannot drift apart from each other or from resolution.
    """
    player = state.active_player
    state_for_sow = state
    relation_context = _DutyRelationModifierContext(acting_player=player)
    # Read for its refusals alone: a free hire changes nothing about the sow itself now that the
    # freed building is hired rather than borrowed, but an action claiming one it may not have is
    # as wrong here as at resolution, and this walk exists to answer with the same mouth.
    _resolved_wagon_yard_free_hire_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )
    _validate_the_banks_hires_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )

    cloisters_route = _resolved_cloisters_route_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )
    kogge_source = _resolved_kogge_source_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    )
    if _resolved_scriptorium_effective_acolyte_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    ) is not None:
        relation_context = replace(relation_context, uses_scriptorium=True)
    if _resolved_customs_house_taxation_for_action(
        state=state_for_sow,
        config=config,
        player=player,
        action=action,
    ) is not None:
        relation_context = replace(relation_context, uses_customs_house=True)

    player_vector = state_for_sow.player_vector(player)
    sowed_vector = _sow_vector_with_optional_city_kogge(
        player_vector,
        origin=action.origin,
        route=action.route,
        board=config.board,
        allows_kogge_city_spokes=kogge_source is not None and kogge_source.usable,
        cloisters_omitted_location=(
            cloisters_route.omitted_location if cloisters_route is not None else None
        ),
        cloisters_with_kogge=kogge_source is not None and cloisters_route is not None,
    )
    state_after_sow = state_for_sow.with_player_vector(player, sowed_vector)
    return _SownReading(
        player=player,
        state_after_sow=state_after_sow,
        sowed_vector=sowed_vector,
        relation_context=relation_context,
    )


def standing_after_sow(
    state: GameState,
    config: GameConfig,
    action: FullTurnAction,
) -> dict[int, dict[str, object]]:
    """What the acting player would owe on every duty tile their sow leaves them standing on.

    THE READ-ONLY ANSWER TO "WHY CAN I NOT ACT HERE".  `duty_value_for_action` answers for one
    turn, and a turn that is not offered has no id to ask it with -- which is exactly the case
    a player needs explained.  A seat in MINORITY owes one silver to act, and a seat holding
    none is refused by `ensure_affordable_minority`; the engine simply stops offering those
    turns, so the board sees an absence and cannot say what caused it.  This says what caused
    it, from the same reading resolution uses.

    THE SOW COMES FROM A REAL OFFERED TURN AND IS NOT SYNTHESISED HERE.  Strength is a property
    of the sow rather than of the tile -- see `duty_value_for_action` -- and the pre-sowing
    modifier walk is where the Wagon Yard, the Cloisters and the Kogge change the route that
    settles it.  So the caller hands in a turn the engine IS offering, its sow is walked once by
    the same helper resolution walks, and only the duty and the resolution vary from tile to
    tile.  Nothing about the sow is invented to answer a question about a tile.

    EVERY RESOLUTION THE TILE CARRIES, AND NOT ONE STANDING FOR THE REST.  Taxation reads its
    strength through the Customs House helper while every other duty compares acolytes
    directly, so a single resolution per tile would be a guess on the one tile where it differs.

    Keyed by board position, carrying the strength, the duty value and the silver cost per
    resolution.  Tiles the player's sow leaves empty are absent rather than present and zeroed:
    a tile you do not stand on is not a refusal, and the board must not read one there.

    AND THE PASSIVE BUILDINGS COME FROM THE POSITION, NOT FROM THE TURN IT WAS ASKED THROUGH.
    The turn supplies the sow and nothing else, and the commonest one handed in is a tithe --
    which names neither building, because neither acts on a tithe. Read off the turn's own
    fields, a Customs House owner outnumbered on Taxation was told it could not act there, and
    so was a Scriptorium owner one acolyte short, on every sow that left them standing on a
    second tile: the board printed "take a Tithe" over a duty the engine was offering. Whether
    the seat holds a live one is a fact about the position, the same fact
    `_legal_full_turn_actions` enumerates with, and it is asked here the same way.
    """
    sown = _sown_reading_for_action(state, config, action)
    relation_context = replace(
        sown.relation_context,
        uses_scriptorium=a_scriptorium_is_in_play(state, config),
        uses_customs_house=a_customs_house_is_in_play(state, config),
    )
    the_bank_is_in_hand = (
        _bank_source_available_this_turn(sown.state_after_sow, config) is not None
    )
    out: dict[int, dict[str, object]] = {}
    for position in config.duty_positions():
        if sown.sowed_vector[position] <= 0:
            continue
        category = config.duty_category_for_position(position)
        readings: dict[str, dict[str, object]] = {}
        for resolution in action_options_for_duty_category(category):
            reading = _duty_value_reading(
                sown.state_after_sow,
                config,
                player=sown.player,
                selected_duty=position,
                resolution=resolution,
                sowed_vector=sown.sowed_vector,
                relation_context=relation_context,
            )
            readings[resolution.value] = {
                "strength": reading.strength.value,
                "duty_value": reading.duty_value,
                "silver_cost": reading.silver_cost,
                # AND WHY IT IS CLOSED, WHERE IT IS, which is the half of the question this
                # reading was written for and answered for one cause only. See
                # `duty_action_refusal`.
                "refusal": duty_action_refusal(
                    sown.state_after_sow,
                    config,
                    player=sown.player,
                    resolution=resolution,
                    silver_owed=reading.silver_cost,
                    duty_value=reading.duty_value,
                    bank_in_hand=the_bank_is_in_hand,
                ),
            }
            if resolution is TurnResolutionType.ORDINATION:
                readings[resolution.value]["steps"] = ordination_further_step_refusals(
                    sown.state_after_sow,
                    config,
                    player=sown.player,
                    duty_value=reading.duty_value,
                    silver_owed=reading.silver_cost,
                    bank_in_hand=the_bank_is_in_hand,
                )
        if readings:
            out[position] = {
                "duty_category": category,
                "standing": sown.sowed_vector[position],
                "resolutions": readings,
            }
    return out


def duty_action_refusal(
    state: GameState,
    config: GameConfig,
    *,
    player: PlayerId,
    resolution: TurnResolutionType,
    silver_owed: int = 0,
    duty_value: int | None = None,
    bank_in_hand: bool = False,
) -> str | None:
    """Why this seat may not take this duty action, by name, or None where nothing named stops it.

    THE ANSWER TO "WHY NOT", AND NEVER TO "WHETHER". Which duty actions a seat may take is what
    the enumeration offers, and a board draws that list. What the list cannot carry is the
    cause of an absence -- nobody to relocate, no building to give, no stone -- and a board left
    to guess said "Allocation is not something this turn can do", which is the absence read
    back. So this is asked only of an action that is not offered, and tests/ holds the two to
    one another across every saved position: an action with a name here is not on offer, and
    one that is not on offer has a name.

    `silver_owed` IS THE TILE'S COST AND IS NOUGHT BEFORE THERE IS A TILE. A seat outnumbered
    where it stands owes a silver to act there, so the same seat can be refused on one tile and
    not on the next. Asked with nought it is a fact about what the seat holds, true wherever
    its sow ends, which is what a board may grey before the sow.

    AND THE COST IS NAMED WHEN THE COST IS THE CAUSE. A seat with no silver is outnumbered and
    cannot pay; a seat whose one silver was going to be its alms, or the Bank's stand-in for a
    wheat, can pay and then has nothing left to act with. Told "nothing to give" while it looks
    at a silver, it would be told something untrue -- so where the action is open at no cost and
    closed at this one, the cost is what is named.

    `bank_in_hand` IS TOLD TO IT because only the caller knows whose turn it is asking about:
    the seat to act has a Bank where the turn has one in hand, and nobody else has a turn. See
    `_silver_that_could_stand_in` in pilgrim/io/board/seats.py.
    """
    if resolution is TurnResolutionType.TITHE:
        return None
    player_state = state.player_state(player)
    if player_state.resources.silver < silver_owed:
        return DUTY_OUTNUMBERED_NO_SILVER
    named = _duty_action_refusal_at(
        state,
        config,
        player_state=player_state,
        resolution=resolution,
        tile_silver=silver_owed,
        duty_value=duty_value,
        bank_in_hand=bank_in_hand,
    )
    if named is None or silver_owed <= 0:
        return named
    at_no_cost = _duty_action_refusal_at(
        state,
        config,
        player_state=player_state,
        resolution=resolution,
        tile_silver=0,
        duty_value=duty_value,
        bank_in_hand=bank_in_hand,
    )
    return DUTY_OUTNUMBERED_LEAVES_TOO_LITTLE if at_no_cost is None else named


def _duty_action_refusal_at(
    state: GameState,
    config: GameConfig,
    *,
    player_state: PlayerState,
    resolution: TurnResolutionType,
    tile_silver: int,
    duty_value: int | None,
    bank_in_hand: bool,
) -> str | None:
    """The cause, with the tile's silver already known to be payable.

    EACH BRANCH ASKS WHAT THE ENUMERATION ASKS, OF THE SAME HELPERS: the allocation moves, the
    buildings that may be donated, the market's candidates and `ways_to_pay`. Nothing is
    restated that one of those already decides.
    """
    held = player_state.resources
    if resolution is TurnResolutionType.ORDINATION:
        steps = _ordination_step_refusals(
            player_state, taken=(0, 0), ceiling=1, tile_silver=tile_silver,
            bank_in_hand=bank_in_hand,
        )
        if any(named is None for named in steps.values()):
            return None
        return steps[ORDINATION_ORDAIN]
    if resolution is TurnResolutionType.ALLOCATION:
        # ONE ACOLYTE ANYWHERE IS A MOVE: out of the Abbey onto a space, or off a space back
        # into it. So the only way to have none is to have nobody, which is the name.
        moves = legal_allocation_moves(
            player_state, capacity=special_activity_capacity(chapter_house_active=False)
        )
        return None if moves else DUTY_NOBODY_TO_RELOCATE
    if resolution is TurnResolutionType.GIVE_ALMS_PAID:
        # THE SMALLEST GIFT IS ONE, IN EITHER COIN, on top of what the tile takes.
        one_silver = _can_afford_resolution_costs(player_state, required_silver=tile_silver + 1)
        one_wheat = _can_afford_resolution_costs(player_state, required_wheat=1)
        return None if one_silver or one_wheat else DUTY_NOTHING_TO_GIVE
    if resolution is TurnResolutionType.GIVE_ALMS_DONATE_BUILDING:
        if not _legal_give_alms_donation_buildings(player_state, config):
            return DUTY_NO_BUILDING_TO_DONATE
        return None
    if resolution in (
        TurnResolutionType.CONSTRUCT_BUILDING,
        TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED,
    ):
        if (
            resolution is TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED
            and duty_value is not None
            and duty_value < 2
        ):
            return DUTY_VALUE_TOO_LOW
        if not has_available_player_board_slot(player_state, config):
            return DUTY_NO_FREE_SLOT
        candidates = _construct_market_candidate_building_ids(
            state=state,
            player_state=player_state,
            config=config,
            building_market=state.building_market,
        )
        if not candidates:
            return DUTY_NOTHING_IN_MARKET
        if not any(
            ways_to_pay(
                held,
                stone=config.buildings.definition_by_id(building_id).stone_cost,
                tile_silver=tile_silver,
                bank=bank_in_hand,
            )
            for building_id in candidates
        ):
            return DUTY_NOT_ENOUGH_STONE
        return None
    return None


def _ordination_step_refusals(
    player_state: PlayerState,
    *,
    taken: tuple[int, int],
    ceiling: int,
    tile_silver: int,
    bank_in_hand: bool,
) -> dict[str, str | None]:
    """Why each step cannot be taken NEXT, after `taken` ordains and missions, or None where it can.

    THE ORDER IS THE ORDER THE CAUSES BITE IN. The tile's silver stops everything. The duty value
    is a ceiling on the count and stops any step; the wheat stops any step too, and is named
    before the people for the reason `ordination_step_refusal` gives -- naming an empty Village
    to a seat that could not pay to ordain out of a full one points at the wrong lack. Only then
    is the step's own lack asked.

    THE WHEAT IS ASKED OF THE PRICE, WHICH IS WHERE THE ENUMERATION SETTLES IT. `ways_to_pay`
    weighs the wheat the steps name against the wheat the seat holds, the silver a Bank in hand
    may put in its place and the silver the tile takes, all at once. A MILL IS NOT ASKED ABOUT,
    because it cannot change the answer: it waives the spending and not the holding -- see
    `Price.shown_wheat` -- so a step a seat can pay for with one it can pay for without.

    AND WHAT WENT ON AN EARLIER STEP IS "SPENT", NOT "NONE". A seat that paid its only wheat for
    an Ordain and presses Mission had wheat, and is told it went.

    AND THE TILE'S SILVER IS NAMED WHERE IT IS THE CAUSE, for the reason `duty_action_refusal`
    gives: a seat that cannot pay to stand here is outnumbered and not short of wheat, and a
    seat whose silver was the Bank's stand-in for the wheat had the means until the tile took
    it.
    """
    ordains, missions = taken
    many = ordains + missions
    held = player_state.resources

    def payable(silver_owed: int) -> bool:
        return bool(
            ways_to_pay(held, wheat=many + 1, tile_silver=silver_owed, bank=bank_in_hand)
        )

    village = player_state.workforce.village - ordains
    abbey = player_state.workforce.abbey + ordains - missions
    out: dict[str, str | None] = {}
    for step in ORDINATION_STEP_TYPES:
        if held.silver < tile_silver:
            out[step] = DUTY_OUTNUMBERED_NO_SILVER
        elif many + 1 > ceiling:
            out[step] = ORDINATION_DUTY_VALUE_SPENT
        elif not payable(tile_silver):
            if tile_silver > 0 and payable(0):
                out[step] = DUTY_OUTNUMBERED_LEAVES_TOO_LITTLE
            else:
                out[step] = ORDINATION_WHEAT_SPENT if many else ORDINATION_NO_WHEAT
        elif step == ORDINATION_ORDAIN and village <= 0:
            out[step] = ORDINATION_VILLAGE_EMPTY
        elif step == ORDINATION_MISSION and abbey <= 0:
            out[step] = ORDINATION_ABBEY_EMPTY
        else:
            out[step] = None
    return out


def ordination_further_step_refusals(
    state: GameState,
    config: GameConfig,
    *,
    player: PlayerId,
    duty_value: int,
    silver_owed: int,
    bank_in_hand: bool,
) -> list[dict[str, object]]:
    """For every count of steps an ordination here could hold, why each further step is closed.

    AN ORDINATION IS PRESSED A STEP AT A TIME AND THE BOARD GREYS WHAT CANNOT FOLLOW. Whether a
    step can follow is the offers' answer -- some turn still standing holds one more of it. Why
    it cannot is not in them: the duty value is used up, or the wheat is, or the step before
    emptied the Abbey. One row per count of ordains and missions taken, because the order they
    were pressed in changes nothing a count does not say -- see `ordination_outcome`.

    THE CEILING IS READ OFF THE TURN, as the enumeration reads it: an Infirmary in hand is one
    more step, whether the seat owns the building or hired it by a step already taken.

    THE FIRST ROW IS THE ONE BEFORE ANYTHING IS TAKEN, so a board standing on the tile reads
    the tile's own answer there and not the seat's from before the sow.
    """
    player_state = state.player_state(player)
    infirmary = _source_this_turn(
        state, config, acting_player=player, building_key="infirmary"
    )
    ceiling = duty_value + int(infirmary.source_type == "own_active" and infirmary.usable)
    rows: list[dict[str, object]] = []
    for ordains in range(ceiling + 1):
        for missions in range(ceiling + 1 - ordains):
            rows.append(
                {
                    ORDINATION_ORDAIN: ordains,
                    ORDINATION_MISSION: missions,
                    "next": _ordination_step_refusals(
                        player_state,
                        taken=(ordains, missions),
                        ceiling=ceiling,
                        tile_silver=silver_owed,
                        bank_in_hand=bank_in_hand,
                    ),
                }
            )
    return rows


def _duty_value_reading(
    state: GameState,
    config: GameConfig,
    *,
    player: PlayerId,
    selected_duty: int,
    resolution: TurnResolutionType,
    sowed_vector: tuple[int, ...],
    relation_context: _DutyRelationModifierContext,
) -> DutyValueReading:
    """Settle the strength and duty value a resolution reads before entering its own branch.

    Taxation asks the Customs House question first, so it reads strength through its own helper;
    every other duty compares acolytes directly.  The state supplies the opponents and the dummy
    while `sowed_vector` supplies the acting player, so a state from either side of the sow
    answers alike -- sowing moves nobody else.
    """
    if resolution is TurnResolutionType.TAXATION:
        strength = _taxation_duty_strength_for_position(
            state,
            config,
            player=player,
            duty_position=selected_duty,
            sowed_vector=sowed_vector,
            relation_context=relation_context,
        )
    else:
        strength = _duty_strength_for_position(
            state,
            config,
            player=player,
            duty_position=selected_duty,
            sowed_vector=sowed_vector,
            relation_context=relation_context,
        )
    duty_value, silver_cost = duty_value_and_silver_cost(strength)
    # AND THE COUNTS THE STRENGTH WAS READ FROM, through the same helper the comparison used.
    # Asking it again rather than adding one here keeps the rule about which tiles the
    # Scriptorium raises -- occupied ones, and only duty positions -- in its one home.
    player_acolytes = sowed_vector[selected_duty]
    effective_player_acolytes = _effective_player_acolytes_for_duty_position(
        base_count=player_acolytes,
        duty_position=selected_duty,
        relation_context=relation_context,
        config=config,
    )
    return DutyValueReading(
        duty_position=selected_duty,
        duty_category=config.duty_category_for_position(selected_duty),
        strength=strength,
        duty_value=duty_value,
        player_acolytes=player_acolytes,
        effective_player_acolytes=effective_player_acolytes,
        competing_acolytes=max(
            _competing_counts(state, player=player, duty_position=selected_duty)
        ),
        silver_cost=silver_cost,
    )


def _invariant_workforce_details(state: GameState) -> dict[str, int]:
    details: dict[str, int] = {}
    total = 0
    for player_id in (PlayerId(index) for index in range(state.player_count)):
        workforce_total = state.total_acolytes(player_id)
        details[f"total_workforce_{_player_label(player_id)}"] = workforce_total
        total += workforce_total
    details["total_workforce_all_players"] = total
    return details


def _alms_payment_options(
    *,
    duty_value: int,
    available_silver: int,
    available_wheat: int,
) -> tuple[AlmsPayment, ...]:
    """Return every legal silver/wheat split for each payment total from 1 up to duty_value."""
    if duty_value <= 0:
        return ()
    options: list[AlmsPayment] = []
    for total in range(duty_value, 0, -1):
        for silver in range(total, -1, -1):
            wheat = total - silver
            if silver <= available_silver and wheat <= available_wheat:
                options.append(AlmsPayment(silver=silver, wheat=wheat))
    return tuple(options)


def _legal_give_alms_donation_buildings(
    player_state,
    config: GameConfig,
) -> tuple[str, ...]:
    legal_buildings: list[str] = []
    donated_buildings = set(player_state.player_board_slots.donated_buildings)
    for building_id in player_state.player_board_slots.active_buildings:
        if building_id in donated_buildings:
            continue
        try:
            config.buildings.definition_by_id(building_id)
        except ValueError:
            continue
        legal_buildings.append(building_id)
    return tuple(legal_buildings)


def _taxation_bonus_resource_types(
    state: GameState,
    config: GameConfig,
    *,
    player: PlayerId,
    sowed_vector: tuple[int, ...],
    selected_duty: int,
    relation_context: _DutyRelationModifierContext,
) -> tuple[str, ...]:
    unlocked_resources = {
        resource
        for unlock in _taxation_majority_unlocks(
            state,
            config,
            player=player,
            sowed_vector=sowed_vector,
            selected_duty=selected_duty,
            relation_context=relation_context,
        )
        for resource in unlock.resources
    }
    return tuple(
        resource for resource in _TAXATION_RESOURCE_TYPES if resource in unlocked_resources
    )


def _taxation_majority_unlocks(
    state: GameState,
    config: GameConfig,
    *,
    player: PlayerId,
    sowed_vector: tuple[int, ...],
    selected_duty: int,
    relation_context: _DutyRelationModifierContext,
) -> tuple[TaxationMajorityUnlock, ...]:
    """Return every other majority duty that unlocks a Taxation resource.

    Taxation choice generation and the play-server explanation read this same result.  Keeping the
    reason beside the resource prevents the screen from having to reproduce a modifier-sensitive
    majority comparison just to explain an offer it already received.
    """
    unlocks: list[TaxationMajorityUnlock] = []
    for duty_position in config.duty_positions():
        if duty_position == selected_duty:
            continue
        duty_category = config.duty_category_for_position(duty_position)
        if duty_category == "taxation":
            continue
        strength = _taxation_duty_strength_for_position(
            state,
            config,
            player=player,
            duty_position=duty_position,
            sowed_vector=sowed_vector,
            relation_context=relation_context,
        )
        if strength is not DutyStrength.MAJORITY:
            continue
        resource = config.tithe_counters.resource_for_board_index(duty_position)
        if resource == "cornucopia":
            resources = _TAXATION_RESOURCE_TYPES
        elif resource in _TAXATION_RESOURCE_TYPES:
            resources = (resource,)
        else:
            continue

        player_acolytes = sowed_vector[duty_position]
        effective_player_acolytes = _effective_player_acolytes_for_duty_position(
            base_count=player_acolytes,
            duty_position=duty_position,
            relation_context=relation_context,
            config=config,
        )
        competing_acolytes = max(
            _competing_counts(
                state,
                player=player,
                duty_position=duty_position,
            )
        )
        unmodified_strength = duty_strength(
            player_acolytes,
            _competing_counts(
                state,
                player=player,
                duty_position=duty_position,
            ),
        )
        if relation_context.uses_customs_house:
            majority_reason = "customs_house"
        elif unmodified_strength is DutyStrength.MAJORITY:
            majority_reason = "real_count"
        else:
            majority_reason = "scriptorium"

        unlocks.append(
            TaxationMajorityUnlock(
                duty_position=duty_position,
                duty_category=duty_category,
                resources=resources,
                majority_reason=majority_reason,
                player_acolytes=player_acolytes,
                effective_player_acolytes=effective_player_acolytes,
                competing_acolytes=competing_acolytes,
            )
        )
    return tuple(unlocks)


def _taxation_bonus_resource_choices(
    bonus_resource_types: tuple[str, ...],
    *,
    duty_value: int,
) -> tuple[tuple[str, ...], ...]:
    if duty_value <= 0:
        return ()
    if not bonus_resource_types:
        return ((),)
    return tuple(
        tuple(choice) for choice in combinations_with_replacement(bonus_resource_types, duty_value)
    )


def _is_allocation_second_acolyte_placement(
    player_state: PlayerState,
    move: AllocationMove,
) -> bool:
    """Whether this move is the one that raises one activity from one acolyte to two."""
    if move.destination not in SPECIAL_ACTIVITY_IDS:
        return False
    return special_activity_count(player_state, move.destination) == 1


def _allocation_sequence_uses_chapter_house(
    player_state: PlayerState,
    moves: tuple[AllocationMove, ...],
) -> bool:
    """Return whether this sequence spends Chapter House capacity on a second acolyte."""
    current_player_state = player_state
    for move in moves:
        is_second_placement = _is_allocation_second_acolyte_placement(current_player_state, move)
        current_player_state = apply_allocation_move_with_capacity(
            current_player_state,
            move,
            capacity=2,
        )
        if is_second_placement:
            return True
    return False


def _allocation_move_sequences(
    player_state,
    *,
    max_moves: int,
    special_activity_capacity: int,
    min_moves: int = 1,
    requires_second_acolyte_placement: bool = False,
) -> tuple[tuple[AllocationMove, ...], ...]:
    """Generate one legal allocation move sequence per distinct outcome, between the move bounds.

    This used to walk depth first and emit every legal SPELLING. Because allocation moves are free
    and reversible, the spellings vastly outnumber the positions they reach: at the round-eighteen
    fixture allocation was thirty-six thousand of the forty thousand moves on offer, and two thirds
    of those were another way of writing one already there. A duty value of two offers seventy-two
    ways of doing twenty-two things there, and a duty value of three eight hundred and fifty-eight
    ways of doing forty-two.

    So the walk is breadth first and remembers outcomes rather than paths, dropping a branch where
    it is found rather than generating everything and collapsing afterwards. Reaching an outcome
    again at the same depth adds nothing, because the position after it is the same position with
    the same moves left, so its continuations are already queued.

    Breadth first is what makes the surviving spelling the SHORTEST, which matters more here than
    it does for ordination: a detour that returns an acolyte where it started cancels out of the
    outcome but not out of the length, so the shortest spelling is the one that says plainly what
    the move does. Where several share that length, the survivor is whichever the walk reached
    first: parents in the order the previous level recorded them, then the order
    `legal_allocation_moves` returns. Nothing is constructed -- a shorter route may LOOK obviously
    legal without being so, and that is the enumerator's call rather than ours, so every sequence
    handed back is one this walk found legal move by move.

    WHY `min_moves`, AND WHY THE MEMO CARRIES THE DEPTH. Hiring the Infirmary buys one extra move,
    and the caller that does so wants only sequences that actually use it -- a hire that changes
    nothing is not worth offering. Length is therefore read as well as outcome, so it is not enough
    to keep each outcome once at its shortest: an outcome reachable in two moves must ALSO be
    offered as a three-move sequence to that caller, or hiring the Infirmary to reach it stops
    being a move the engine will admit. Keying the memo on outcome and depth together keeps every
    length an outcome is reachable at, and `min_moves` then picks the shortest at or above the
    length the caller needs.

    CHAPTER HOUSE'S PER-ALLOCATION LIMIT. One allocation may place a second acolyte on at most one
    special activity. That legality depends on ORDER, while the answer this function keeps is an
    order-independent outcome vector. So the check must happen during the walk, before dedup, and
    it must be existential: an outcome survives when some legal ordering reaches it.

    That order-dependence also means the frontier has to remember whether the one allowed
    second-acolyte placement has already been used. Two paths can reach the same outcome and depth
    but still differ in what they may do next, so those two frontier states are not equivalent.
    """
    if max_moves <= 0:
        return ()

    # Keyed on depth as well as outcome, so every length an outcome is reachable at survives.
    # A hired Chapter House needs a path that spent its second slot, which may be a different
    # spelling of the same outcome from the ordinary branch's shortest representative.
    # Filled level by level, so iterating it later walks the depths in ascending order.
    by_outcome_and_depth: dict[
        tuple[AllocationOutcome, int],
        tuple[AllocationMove, ...],
    ] = {}
    frontier: list[tuple[PlayerState, tuple[AllocationMove, ...], int]] = [(player_state, (), 0)]

    for depth in range(1, max_moves + 1):
        next_frontier: list[tuple[PlayerState, tuple[AllocationMove, ...], int]] = []
        # Depth-local dedup for continuation: same outcome with different second-placement usage
        # must both survive, because they can have different legal continuations.
        next_frontier_keys: set[tuple[AllocationOutcome, int]] = set()
        for current_player_state, current_path, used_second_placements in frontier:
            for move in legal_allocation_moves(
                current_player_state,
                capacity=special_activity_capacity,
            ):
                next_second_placements = used_second_placements + int(
                    _is_allocation_second_acolyte_placement(current_player_state, move)
                )
                if next_second_placements > 1:
                    continue
                try:
                    next_state = apply_allocation_move_with_capacity(
                        current_player_state,
                        move,
                        capacity=special_activity_capacity,
                    )
                except ValueError:
                    continue
                next_path = (*current_path, move)
                next_outcome = allocation_outcome(next_path)
                key = (next_outcome, depth)
                # AND AN ARRANGEMENT THAT MOVES NOBODY IS NOT A TURN ANYBODY CAN TAKE. A
                # sequence that returns every acolyte where it found it nets to the empty
                # outcome, and this offered it: 29 of what were then 1,709 scenario-corpus
                # allocation offers, leaving 1,680. Every one of the 29 was two moves long --
                # out, and straight back -- and fifteen of them paid to hire the Infirmary in
                # order to do it, which the note above already calls a hire not worth offering.
                #
                # DROPPED FROM WHAT IS OFFERED, NOT FROM THE WALK. The detour stays on the
                # frontier below, and the honest reason is that it is not worth removing rather
                # than that removing it would break something. Measured: pruning it from the
                # frontier too changes nothing any test in this repo can see, because a detour
                # can be moved to the END of a path -- [out, back, X] and [X, out, back] spell
                # one outcome at one length, and only the second survives such a prune. So the
                # change is kept at the one place it is definitely about: what gets offered.
                #
                # AND IT STRANDS NOBODY. The empty outcome needs at least two moves, so any
                # position offering it also offers the one-move arrangement that is its first
                # half. Measured over the corpus: no scenario where it was the only allocation
                # turn, and none where it was the only legal action at all.
                if next_outcome and (
                    not requires_second_acolyte_placement or next_second_placements
                ):
                    by_outcome_and_depth.setdefault(key, next_path)
                frontier_key = (next_outcome, next_second_placements)
                if frontier_key in next_frontier_keys:
                    continue
                next_frontier_keys.add(frontier_key)
                next_frontier.append((next_state, next_path, next_second_placements))
        frontier = next_frontier

    shortest_by_outcome: dict[AllocationOutcome, tuple[AllocationMove, ...]] = {}
    for (outcome, depth), path in by_outcome_and_depth.items():
        if depth < min_moves or outcome in shortest_by_outcome:
            continue
        shortest_by_outcome[outcome] = path

    # Longest first, as this has always emitted them. The sort is stable, so sequences of one
    # length keep the order the walk found them in.
    return tuple(sorted(shortest_by_outcome.values(), key=len, reverse=True))
