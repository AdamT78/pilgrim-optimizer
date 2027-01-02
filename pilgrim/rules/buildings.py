"""Building catalogue, market, and player-board slot helpers."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

from pilgrim.model.buildings import (
    BUILDING_LEVELS,
    BuildingDefinition,
    BuildingsConfig,
    PlayerBoardSlots,
    buildings_config_from_dict,
)
from pilgrim.model.config import GameConfig
from pilgrim.model.enums import EventType, PlayerId
from pilgrim.model.resources import Resources
from pilgrim.model.state import GameState, PlayerState
from pilgrim.rules.merchant import (
    CORNUCOPIA_COUNTER,
    CORNUCOPIA_HIRE_RESOURCES,
    current_merchant_resource,
)
from pilgrim.rules.validation import TransitionValidationError

_EXPECTED_DONATION_VP_BY_LEVEL: dict[int, int] = {
    1: 2,
    2: 4,
    3: 6,
}
MIN_BUILDING_LIVE_ROUND = 2
MAX_BUILDING_LIVE_ROUND = 26
DEFAULT_BUILDING_LIVE_ROUND = MIN_BUILDING_LIVE_ROUND
_HIRE_COST = 1

# THE IDS THE TURN-SPENDING QUESTION NEEDS, KEPT WHERE THAT QUESTION IS ANSWERED.
# These used to live in `transition.py` and be imported from there by their private names,
# which made the board's own view of a building reach into the module that moves pieces.
# `transition.py` now imports them from here instead; its own spellings are aliases.
ROUTE_BUILDING_KOGGE = "kogge"
ROUTE_BUILDING_CLOISTERS = "cloisters"
ROUTE_BUILDING_IDS: tuple[str, str] = (ROUTE_BUILDING_KOGGE, ROUTE_BUILDING_CLOISTERS)
BUILDING_SCRIPTORIUM = "scriptorium"
BUILDING_CUSTOMS_HOUSE = "customs_house"
BUILDING_BANK = "bank"
BUILDING_WAGON_YARD = "wagon_yard"
BUILDING_GUILD = "guild"
BUILDING_PULPIT = "pulpit"
HIRED_MODIFIER_BUILDING_IDS: tuple[str, str, str, str] = (
    BUILDING_SCRIPTORIUM,
    BUILDING_CUSTOMS_HOUSE,
    BUILDING_BANK,
    BUILDING_WAGON_YARD,
)

# WHOSE EFFECT BELONGS TO A MOMENT RATHER THAN TO THE WHOLE TURN.
#
# Dormitory and Inquisition act "at the start of a player's turn" and the window closes the
# instant the acolytes are picked up for the sow; Library acts "at the end of a player's turn",
# after a duty action is selected or a tithe taken. The cards say so and these are the rule.
#
# THE ENGINE CANNOT BREAK THESE AND SO DOES NOT GUARD THEM BEYOND `resolution_committed`. A turn
# is atomic -- the step, then the whole turn -- so there is no engine state where the acolytes are
# up and the turn is unresolved. A PREVIEW has that state, which is why these sets are exported:
# the board invents the middle of a turn and is therefore the only place the rule can be broken.
# See ui/board_v2/docs/buildings_brief.md section 12.
EFFECT_AT_START_OF_TURN_BUILDING_IDS: frozenset[str] = frozenset({"dormitory", "inquisition"})

# WHOSE HIRE IS TAKEN FOR THE WORK THE REST OF THE TURN WILL PUT IT TO.
#
# THE TWO THAT CARRY A SOW AND THE SEVEN THAT RIDE ON A DUTY ACTION. Hired in a step of their
# own, paid there and then, and from that step until the action is resolved they are in hand:
# nothing is used up by the hire, and what the turn does with the building is still to come.
# So a row describing one says "in effect" and not "used" -- see `building_ability_in_turn`.
#
# THE TRANSITION DERIVES ITS OWN COPY from the two lists that say which buildings a sow and an
# action may put to work, and tests/test_a_hire_is_a_step_of_its_own.py holds the two together.
HIRED_FOR_THE_TURN_BUILDING_IDS: frozenset[str] = frozenset(
    {
        ROUTE_BUILDING_KOGGE,
        ROUTE_BUILDING_CLOISTERS,
        "well",
        "quarry",
        "mint",
        "chapel",
        "infirmary",
        "chapter_house",
        "mill",
    }
)
EFFECT_AT_END_OF_TURN_BUILDING_IDS: frozenset[str] = frozenset({"library"})

# WHOSE EFFECT IS NOT TAKEN AT ALL, BECAUSE IT HAPPENS TO YOU.
#
# A PASSIVE BUILDING HAS NO ACT AND SO NO PRESS. The Scriptorium counts an extra acolyte on the
# duty tiles its owner occupies and the Customs House carries the Taxation majority; neither is
# a thing the owner does, and neither is a thing they may decline -- see the passive swap in
# `_legal_full_turn_actions_for_state`, which withdraws the turn that goes without them.
#
# THE HIRE IS STILL AN ACT, which is why these two stay in the set below. A player who does not
# hold one may hire it, and that hire is taken whole in one press like any other -- so the
# enumeration offers a step for them and the corpus guard over that set is satisfied by it. What
# does NOT exist anywhere in the corpus is an own_active step for either: measured, every step
# the corpus offers for these two is sourced from the market or from another player's board.
#
# SO THE OWNER'S CORNER IS EMPTY. The bolt means "your building, pressed now", and there is
# nothing to press. It wore one anyway, greyed and permanent, because the set below is what the
# corner reads and the hire put them in it. Reported from the board, twice.
PASSIVE_EFFECT_BUILDING_IDS: frozenset[str] = frozenset(
    {
        BUILDING_SCRIPTORIUM,
        BUILDING_CUSTOMS_HOUSE,
    }
)

# WHOSE EFFECT IS A PAYMENT, AND SO IS MADE WHERE PAYMENTS ARE.
#
# THE BANK'S HOLDER PRESSES NOTHING ON THE CARD. Silver in the place of a resource is a way of
# paying, and a board answers every payment on the player's own stocks -- so the card has no act
# of its own to take, as a passive building has none, and for a different reason: the effect is
# chosen, an amount at a time, where the cost is owed. Ruled 27 December 2026.
#
# THE HIRE IS STILL AN ACT, for the reason given above. A seat that does not hold the Bank hires
# it in one press, so it stays in the set below.
COUNTER_PAID_BUILDING_IDS: frozenset[str] = frozenset({BUILDING_BANK})

# WHOSE EFFECT IS ONE ACT RATHER THAN A TRADE.
#
# A SINGLE ACT IS TAKEN WHOLE AND ASKS NOTHING FURTHER ABOUT ITSELF. The Merchant moves on a
# tile; an ability is hired for the rest of the turn; an acolyte changes place. A TRADE asks two
# more questions before it means anything -- which way, and how much -- so the Grain Store, the
# Stone Yard, Indulgences and the Brewery are steps as well and are not in this set.
#
# WHY THE DISTINCTION IS WORTH A NAME. Both arrive as committed steps and the engine treats them
# alike; what differs is how much of the step the player still has to say. A trade needs a row of
# presses to say it in; an act needs one press, and the card's own corner is where the board puts
# it. A relocation sits here with the acts because its one further question is WHERE, which is
# answered on the board itself rather than in a row of buttons.
#
# IT IS A LIST AND IT IS GUARDED AGAINST THE ENUMERATION. `turn_steps` decides what a position
# offers and could be asked instead, but only ABOUT A POSITION -- and the question here is asked
# of a card whose window has passed, which is exactly when the enumeration offers nothing. A set
# is how a card says "this is mine to take" when nothing is on offer to prove it. See
# tests/test_window_buildings.py, which reads every step the corpus enumerates and fails if one
# of them names a building this set has left out.
SINGLE_ACT_BUILDING_IDS: frozenset[str] = frozenset(
    {
        BUILDING_GUILD,
        BUILDING_PULPIT,
        *HIRED_MODIFIER_BUILDING_IDS,
        *EFFECT_AT_START_OF_TURN_BUILDING_IDS,
        *EFFECT_AT_END_OF_TURN_BUILDING_IDS,
    }
)

# AND THE FOUR WHOSE EFFECT IS A TRADE, NAMED BECAUSE THEY ARE THE REST OF THAT DISTINCTION.
#
# A TRADE IS MADE ONCE A TURN, AND ITS HIRE IS PAID BEFORE IT IS MADE. The Grain Store, the Stone
# Yard and Indulgences buy or sell at one for one, any amount and either way; the Brewery sells
# one wheat for two silver and asks nothing. Their hire used to travel inside the trade -- one
# step that paid the fee and converted -- which made them the last buildings whose fee was not
# paid at the press that took them. Ruled 30 December 2026: the fee is paid at the press, for
# these as for every other, and the trade follows from a building then in hand.
#
# A SET FOR THE SAME REASON THE ACTS ARE ONE: a card says "this is mine to trade with" when
# nothing is on offer to prove it -- an owner's Grain Store with nothing to sell and no silver
# still carries its bolt, grey.
TRADE_BUILDING_IDS: frozenset[str] = frozenset(
    {"brewery", "grain_store", "indulgences", "stone_yard"}
)

# AND THE THREE WHOSE EFFECT IS ONE ACOLYTE MOVED, WHICH ASKS A PLACE.
#
# THE LAST THREE WHOSE FEE WAS NOT PAID AT THE PRESS THAT TOOK THEM. A Dormitory, an Inquisition
# and a Library are used through a relocation step, and from a hired source that one step paid
# the fee and moved the acolyte -- so at a board the fee waited on the place being named, and
# the question could be put down in between for nothing. Ruled 1 January 2027, for these as for
# the four that trade: the hire is a step of its own, and the move follows from a building then
# in hand. "Is there a good reason why these buildings do not follow our new standard?" There
# was not; it was how the step had been built.
RELOCATION_BUILDING_IDS: frozenset[str] = (
    EFFECT_AT_START_OF_TURN_BUILDING_IDS | EFFECT_AT_END_OF_TURN_BUILDING_IDS
)

# BOTH KINDS, FOR THE ONE QUESTION THEY SHARE: a building hired in a step and not yet put to the
# work that spends it is in hand, and is neither "already used" nor still for hire.
HIRED_BEFORE_ITS_WORK_BUILDING_IDS: frozenset[str] = TRADE_BUILDING_IDS | RELOCATION_BUILDING_IDS

# A PERMITTER'S EFFECT IS A PERMISSION, NOT AN ACT. Using one does not spend it: it widens what
# the rest of the turn may do, so a second look must find it still in effect rather than already
# used. That is the whole difference between the two reasons this file can now give.
#
# THE WAGON YARD IS THE EXCEPTION AND THE REASON THIS SET IS A SUBTRACTION. Its effect is a
# single free hire -- an act, spent when taken -- so it belongs in the modifier list for the
# transition's sake and out of this one.
WAGON_YARD_ONE_SHOT_FREE_HIRE_BUILDING_ID = BUILDING_WAGON_YARD
PERMITTER_BUILDING_IDS: frozenset[str] = frozenset(
    (*ROUTE_BUILDING_IDS, *HIRED_MODIFIER_BUILDING_IDS)
) - {WAGON_YARD_ONE_SHOT_FREE_HIRE_BUILDING_ID}


# WHEN A HIRE IS STILL WORTH MAKING, WHICH IS NOT WHETHER IT IS LEGAL.
#
# NOTHING HERE CHANGES A RULE. The engine decides what may be hired and when; these sets say
# which moment of a turn a hire would still reach something you are about to do. A player can
# pay for the Kogge after the sow is over and the engine will take the money -- the routes it
# would have opened are simply behind them. This is the board's answer to "if you are going to
# take this, now is the moment", and it is wrong only in the sense that a reminder can be.
#
# AND IT IS HAND-KEPT RATHER THAN DERIVED, WHICH IS WORTH BEING HONEST ABOUT. The obvious source
# is `building_ability_windows()`, and it IS the source wherever it has an opinion -- Dormitory
# and Inquisition at the beginning, Library at the end, Guild at both ends, Pulpit before the
# commit. But it answers by asking `turn_steps` what each window offers, and the two kinds that
# matter most here are not turn steps at all: the route buildings act through the sow action, and
# the permitters alter what a later action costs. Neither appears in any window's enumeration, so
# the projection falls through to the position's own answer and reports them open throughout --
# which is not the engine claiming the Kogge still helps after the sow, but the engine not being
# asked. A list is the honest way to say what nothing computes.
#
# THE THREE MOMENTS ARE THE BOARD'S, NOT THE ENGINE'S. A turn is atomic to the engine: there is
# no state in which the acolytes are up and the turn is unresolved. The board invents that middle
# -- see EFFECT_AT_START_OF_TURN_BUILDING_IDS above, exported for the same reason -- so these windows are
# named for what a player has done rather than for a state the rules hold.
HIRE_WINDOW_BEFORE_SOW = "before_sow"
HIRE_WINDOW_BEFORE_ACTION = "before_action"
HIRE_WINDOW_END_OF_TURN = "end_of_turn"
HIRE_WINDOW_NAMES: tuple[str, str, str] = (
    HIRE_WINDOW_BEFORE_SOW,
    HIRE_WINDOW_BEFORE_ACTION,
    HIRE_WINDOW_END_OF_TURN,
)

# THREE MEMBERSHIPS WERE RECORDED HERE AS CONDITIONAL-BUT-UNCONDITIONAL, PENDING THE BOARD. The
# board exists now, the question was asked again, and two of the three are closed against the
# condition rather than for it.
#
# INDULGENCES AND THE STONE YARD ARE NOT CONDITIONAL, AND THE DRAFT CONDITION WAS BACKWARDS. It
# read "only when the hire price is silver and there is something to spend it on" -- so, only
# when the purse holds silver. Both buildings trade in BOTH directions: Indulgences buys or sells
# piety for a silver each, the Stone Yard buys or sells stone. A player with no silver and three
# stone has the best reason in the game to want the Stone Yard, and the condition would have
# taken it off the board exactly there. Measured rather than argued: across scenarios/, the Stone
# Yard is live with an empty purse in 5 positions and all 5 hold stone to sell, and Indulgences
# in 2 which hold piety -- 7 of 7, three of them named stone_yard_*_sell_stone_001 and two
# indulgences_*_sell_piety_001, fixtures written for the trade the condition would have hidden.
#
# AND THE BOARD HAD ALREADY SETTLED THE PRINCIPLE. A window closing is a fact about the TURN and
# not about the purse -- the hire press is simply absent when the price would be refused, which
# is what says you cannot pay, while the window says you are running out of time to. See section
# 11 of ui/board_v2/docs/buildings_brief.md. A condition on holding silver is an affordability
# gate wearing a window's clothes.
#
# THE WAGON YARD'S IS A DIFFERENT SHAPE AND IS STILL OPEN. It frees a hire, so its claim on the
# last moment turns on whether anything can be hired there at all -- a fact about the board, not
# about the purse, which is why section 11 does not dispose of it. What stops it being settled is
# evidence: it is live in 23 positions across scenarios/ and 19 of those deal two buildings, so
# the 22 that have nothing to free are mostly a fixture being small. Of the 117 positions that
# deal a full board it is live in 2. The corpus is unit-test fixtures, and this one wants
# positions from play.
#
# AND THE WHEAT TRADES WERE MISSING THE FIRST MOMENT, which is the same question answered twice
# differently. The Stone Yard buys or sells stone and Indulgences piety, and both are open before
# the sow; the Grain Store buys or sells wheat and the Brewery sells it, and both were open only
# after it. Nothing distinguishes them: a trade is worth having before the acolytes go up for the
# same reason in all four cases, which is that what the turn is about to cost is not yet known.
# Found by reading the cards against the sets rather than by anything failing.
#
# WHAT HAS CHANGED SINCE IT WAS FIRST LEFT OPEN is the cost of leaving it. The note used to say
# an unconditional membership "only ever offers a reminder that turns out not to help". That was
# true while a window was a shimmer. The line under a building's name now answers "when can I
# have this?" in words, so at the end of a turn a Wagon Yard with nothing to free says nothing at
# all -- which on that line means "take it now".
HIRE_WINDOW_BUILDING_IDS: dict[str, frozenset[str]] = {
    HIRE_WINDOW_BEFORE_SOW: frozenset({
        "bank",
        "brewery",
        "cloisters",
        "dormitory",
        "grain_store",
        "guild",
        "indulgences",
        "inquisition",
        "kogge",
        "stone_yard",
    }),
    HIRE_WINDOW_BEFORE_ACTION: frozenset({
        "bank",
        "brewery",
        "chapel",
        "chapter_house",
        "customs_house",
        "grain_store",
        "guild",
        "indulgences",
        "infirmary",
        "mill",
        "mint",
        "pulpit",
        "quarry",
        "reliquary",
        "scriptorium",
        "stone_yard",
        "well",
    }),
    HIRE_WINDOW_END_OF_TURN: frozenset({
        # THE BANK IS IN ALL THREE WINDOWS because what it does is pay for other hires, and the
        # hires it may pay for are in all three. It used to stop before the end of turn, which
        # left the Guild's and the Library's end-of-turn fees as the only two a seat could not
        # reach with silver -- not a rule anyone wrote, just the edge of a list.
        "bank",
        "guild",
        "library",
    }),
}

# AND THE ONE BUILDING THAT IS NOT HIRED IN A TURN AT ALL.
#
# THE CONFESSION BOX IS TAKEN IN THE ROUND END'S OWN SEQUENCE, in the pause where each seat is
# asked whether to use one -- after the last turn of the round, with nobody's turn running. It sat
# in the end-of-turn window beside the Guild and the Library, which was a true answer to "when can
# a hire of this still be reached" only if the moments of a turn were the only moments there are.
#
# THE BOARD HAD BEEN PAPERING OVER IT. Its line printed "End of round" from a map of one building
# written on the page -- the page holding an opinion about the rules, which is the arrangement
# this set exists to avoid. The fact lives here now and the page reads it.
#
# A SET RATHER THAN AN ABSENCE, because the two are not the same claim. A building in no window
# and in no set here is a building whose hire the board would quietly never explain; that is the
# mistake `every building can be hired in some window` was written to catch, and it still catches
# it. This says "hired, and not in a turn", which is an answer.
HIRED_OUTSIDE_A_TURN: frozenset[str] = frozenset({"confession_box"})

# AND THE ONE BUILDING THAT IS NOT HIRED AT ALL.
#
# THE WAGON YARD FREES A HIRE, so hiring it was always a move nobody should make: you paid for the
# building whose effect is not paying for a building, and whatever you then took for nothing you
# could have paid for directly at the same price. Technically legal, never right, and in a search
# it is worse than that -- a hired Wagon Yard multiplies with every target it could then free, so
# the branches behind a decision that is never correct are paid for at every node.
#
# SO IT IS NOT OFFERED, and that is a rule about the building rather than about a window: it is in
# none of the three, and saying so by absence would trip the guard that every building's hire is
# explainable somewhere -- which is the guard that caught the Confession Box. This is the third
# answer that guard needs. The Wagon Yard is still BUILT and still DONATED like any other; what it
# cannot be is hired.
#
# AND ITS OWNER LOSES NOTHING, because the ability was never about being hired. See
# `_legal_wagon_yard_free_hire_options`: the owner takes one building for nothing, once a round,
# in any window of their turn -- and at the end of the round the Confession Box, which is the one
# hire that happens outside a turn at all.
NOT_HIRED_AT_ALL: frozenset[str] = frozenset({"wagon_yard"})


def hire_windows_for(building_id: str) -> tuple[str, ...]:
    """Which of the turn's three moments a hire of this building would still reach.

    In the turn's own order, so "the last one" is the last element rather than something the
    caller has to sort for.
    """
    return tuple(
        name for name in HIRE_WINDOW_NAMES if building_id in HIRE_WINDOW_BUILDING_IDS[name]
    )


class BuildingAbilityReason(StrEnum):
    """The complete engine vocabulary for an unavailable or completed building ability."""

    NOT_LIVE = "not_live"
    NOT_SELECTED = "not_selected"
    DONATED = "donated"
    NOT_HIRED_AT_ALL = "not_hired_at_all"
    INSUFFICIENT_RESOURCE = "insufficient_resource"
    MERCHANT_RESOURCE_NONE = "merchant_resource_none"
    END_OF_TURN_NOT_REACHED = "end_of_turn_not_reached"
    BEGINNING_OF_TURN_PASSED = "beginning_of_turn_passed"
    MID_SOW = "mid_sow"
    ALREADY_USED = "already_used"
    EFFECT_APPLIES_FOR_REST_OF_TURN = "effect_applies_for_rest_of_turn"


BUILDING_ABILITY_REASONS: frozenset[BuildingAbilityReason] = frozenset(BuildingAbilityReason)


@dataclass(frozen=True, slots=True)
class BuildingAbilitySource:
    """Resolved source for one building ability lookup."""

    building_key: str
    source_type: str
    owner: str | None = None
    hire_resource: str | None = None
    hire_cost: int = 0
    payable_to: str | None = None
    usable: bool = False
    reason: str = ""
    # True when `hire_resource` is a resource the payer PICKED, rather than the one the Merchant
    # named. Only the cornucopia creates that choice, and only enumeration can settle it -- looking
    # the source up again later finds the wildcard, not the pick. So a source carrying this must
    # have the pick written onto the action, or applying it will find the wildcard and fail. Every
    # consumer of a hire source gets to see this rather than having to remember the cornucopia
    # exists, which is what went wrong the three times it has gone wrong.
    hire_resource_chosen: bool = False
    # THE BUILDING WHOSE EFFECT PAYS THIS HIRE, or none when the payer pays it themselves.
    #
    # Only the Wagon Yard ever sets it, and only once in a turn: its whole effect is one hire for
    # no fee, so a source carrying this name is a hire that costs nothing and spends the Wagon
    # Yard in place of a resource. Every consumer of a hire source gets to see that rather than
    # having to know which buildings the free hire was once hand-listed for -- that list is what
    # this field replaced, and it was wrong about four of the nine it named.
    free_hire_enabler: str | None = None
    # THE BUILDING WHOSE SILVER STANDS IN FOR THIS HIRE'S FEE, or none when the fee is paid in the
    # resource the Merchant named.
    #
    # ONLY THE BANK EVER SETS IT, AND IT IS NOT THE SAME THING AS `free_hire_enabler`. The Wagon
    # Yard pays a fee nobody then owes; the Bank changes which coin the fee is owed in, and the
    # fee is still owed and still paid. So a source carrying this name has `hire_resource` reading
    # silver where the Merchant's counter says wheat or stone, and `hire_cost` unchanged -- which
    # is what every reader of a hire's price should see, because that is what the payer will
    # actually hand over.
    #
    # ONE PER TURN, which is the card's "one transaction". Where that is enforced is
    # `_the_banks_transaction_is_spent`, read off the turn's own hire events rather than stored.
    bank_hire_enabler: str | None = None


@dataclass(frozen=True, slots=True)
class BuildingHirePayment:
    """Concrete payment route for one building hire source."""

    building_key: str
    payer: str
    payee: str
    resource: str | None
    amount: int


@dataclass(frozen=True, slots=True)
class BuildingHireTurnContext:
    """Per-turn hired-building tracker (same building at most once per turn)."""

    hired_buildings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        normalized = tuple(normalize_hire_building_key(key) for key in self.hired_buildings)
        if len(set(normalized)) != len(normalized):
            raise ValueError("hired_buildings cannot contain duplicates in one turn.")
        if normalized != self.hired_buildings:
            object.__setattr__(self, "hired_buildings", normalized)


def load_building_config(raw: Mapping[str, Any]) -> BuildingsConfig:
    """Parse and validate building catalogue config from raw JSON data."""
    config = buildings_config_from_dict(raw)
    validate_building_catalogue(config)
    return config


def building_by_id(config: BuildingsConfig, building_id: str) -> BuildingDefinition:
    """Return one building definition by stable id."""
    return config.definition_by_id(building_id)


def buildings_by_level(config: BuildingsConfig, level: int) -> tuple[BuildingDefinition, ...]:
    """Return all catalogue entries matching one level."""
    return config.definitions_by_level(level)


def validate_building_catalogue(config: BuildingsConfig) -> None:
    """Validate catalogue size, level distribution, costs, VP, and identifiers."""
    setup = config.setup
    catalogue = config.catalogue
    if setup.buildings_per_game != 12:
        raise TransitionValidationError("Building setup must specify buildings_per_game=12.")

    expected_draw_per_level = {1: 4, 2: 4, 3: 4}
    expected_pool_per_level = {1: 8, 2: 8, 3: 8}

    if len(catalogue) != 24:
        raise TransitionValidationError("Building catalogue must contain exactly 24 entries.")

    ids = [building.id for building in catalogue]
    names = [building.name for building in catalogue]
    if len(set(ids)) != len(ids):
        raise TransitionValidationError("Building catalogue contains duplicate ids.")
    if len(set(names)) != len(names):
        raise TransitionValidationError("Building catalogue contains duplicate names.")

    for level in BUILDING_LEVELS:
        draw_count = setup.draw_count(level)
        pool_size = setup.pool_size(level)
        if draw_count != expected_draw_per_level[level]:
            raise TransitionValidationError(
                f"Building setup draw_per_level[{level}] must be {expected_draw_per_level[level]}."
            )
        if pool_size != expected_pool_per_level[level]:
            raise TransitionValidationError(
                "Building setup pool_size_per_level["
                f"{level}] must be {expected_pool_per_level[level]}."
            )
        definitions = buildings_by_level(config, level)
        if len(definitions) != pool_size:
            raise TransitionValidationError(
                f"Building catalogue must contain exactly {pool_size} buildings at level {level}."
            )

    if config.player_board.building_and_cardinal_slot_limit != 6:
        raise TransitionValidationError(
            "Building player_board building_and_cardinal_slot_limit must be 6."
        )

    for building in catalogue:
        if building.level not in BUILDING_LEVELS:
            raise TransitionValidationError(
                f"Building {building.id} has invalid level {building.level}."
            )
        if building_stone_cost(building) != building.level:
            raise TransitionValidationError(
                f"Building {building.id} stone_cost must equal level ({building.level})."
            )
        expected_vp = _EXPECTED_DONATION_VP_BY_LEVEL[building.level]
        if building_donation_vp(building) != expected_vp:
            raise TransitionValidationError(
                f"Building {building.id} donation_vp must be {expected_vp}."
            )
        if building.effect_status not in {"deferred", "implemented"}:
            raise TransitionValidationError(
                f"Building {building.id} effect_status must be deferred or implemented."
            )


def default_building_market(config: BuildingsConfig) -> tuple[str, ...]:
    """Return deterministic fallback market: first draw_count ids per level."""
    market: list[str] = []
    for level in BUILDING_LEVELS:
        level_buildings = buildings_by_level(config, level)
        market.extend(building.id for building in level_buildings[: config.setup.draw_count(level)])
    validate_building_market(tuple(market), config)
    return tuple(market)


def validate_building_market(market: tuple[str, ...], config: BuildingsConfig) -> None:
    """Validate runtime building market composition."""
    if len(market) > config.setup.buildings_per_game:
        raise TransitionValidationError(
            f"Building market cannot exceed {config.setup.buildings_per_game} buildings."
        )
    if len(set(market)) != len(market):
        raise TransitionValidationError("Building market cannot contain duplicate building ids.")

    level_counts: Counter[int] = Counter()
    for building_id in market:
        definition = building_by_id(config, building_id)
        level_counts[definition.level] += 1

    for level in BUILDING_LEVELS:
        expected = config.setup.draw_count(level)
        actual = level_counts[level]
        if actual > expected:
            raise TransitionValidationError(
                f"Building market may contain at most {expected} level-{level} buildings."
            )


def building_stone_cost(building: BuildingDefinition) -> int:
    """Return stone cost for one building definition."""
    return building.stone_cost


def building_donation_vp(building: BuildingDefinition) -> int:
    """Return donation VP for one building definition."""
    return building.donation_vp


def donate_active_building(
    player_state: PlayerState,
    *,
    building_id: str,
    config: GameConfig,
) -> tuple[PlayerState, BuildingDefinition]:
    """Move one active building to donated and add its donation VP."""
    slots = player_state.player_board_slots
    if building_id in slots.donated_buildings:
        raise ValueError(f"Building '{building_id}' is already donated.")
    if building_id not in slots.active_buildings:
        raise ValueError(f"Building '{building_id}' is not in active_buildings.")

    definition = building_by_id(config.buildings, building_id)
    remaining_active = tuple(
        current_building_id
        for current_building_id in slots.active_buildings
        if current_building_id != building_id
    )
    if len(remaining_active) != len(slots.active_buildings) - 1:
        raise ValueError(f"Building '{building_id}' must appear exactly once in active_buildings.")

    updated_slots = PlayerBoardSlots(
        active_buildings=remaining_active,
        donated_buildings=(*slots.donated_buildings, building_id),
        cardinal_favor_tiles=slots.cardinal_favor_tiles,
    )
    updated_player_state = replace(
        player_state,
        victory_points=player_state.victory_points + definition.donation_vp,
        player_board_slots=updated_slots,
    )
    return updated_player_state, definition


def construct_building_from_market(
    player_state: PlayerState,
    *,
    building_id: str,
    building_market: tuple[str, ...],
    config: GameConfig,
) -> tuple[PlayerState, tuple[str, ...], BuildingDefinition]:
    """Construct one market building and move it to active_buildings."""
    if building_id not in building_market:
        raise ValueError(f"Building '{building_id}' is not available in building_market.")
    if building_id in player_state.player_board_slots.active_buildings:
        raise ValueError(f"Building '{building_id}' is already active on this player board.")
    if building_id in player_state.player_board_slots.donated_buildings:
        raise ValueError(f"Building '{building_id}' is already donated on this player board.")
    if not has_available_player_board_slot(player_state, config):
        raise ValueError("No available player-board slot for constructing a building.")

    definition = building_by_id(config.buildings, building_id)
    stone_cost = building_stone_cost(definition)
    resources_after_cost = player_state.resources.add(stone=-stone_cost)
    if resources_after_cost.stone < 0:
        raise ValueError(f"Insufficient stone to construct '{building_id}': need {stone_cost}.")

    updated_slots = PlayerBoardSlots(
        active_buildings=(*player_state.player_board_slots.active_buildings, building_id),
        donated_buildings=player_state.player_board_slots.donated_buildings,
        cardinal_favor_tiles=player_state.player_board_slots.cardinal_favor_tiles,
    )
    updated_player_state = replace(
        player_state,
        resources=resources_after_cost,
        player_board_slots=updated_slots,
    )
    updated_market = _remove_first_occurrence(building_market, building_id)
    return updated_player_state, updated_market, definition


def player_has_active_building(player_state: PlayerState, building_id: str) -> bool:
    """Return True when one building is currently active on the player board."""
    return building_id in player_state.player_board_slots.active_buildings


def produce_wheat_well_bonus(player_state: PlayerState) -> int:
    """Well adds +1 wheat to produce_wheat when active."""
    return 1 if player_has_active_building(player_state, "well") else 0


def produce_stone_quarry_bonus(player_state: PlayerState) -> int:
    """Quarry adds +1 stone to produce_stone when active."""
    return 1 if player_has_active_building(player_state, "quarry") else 0


def clerical_silversmith_mint_bonus(player_state: PlayerState) -> int:
    """Mint adds +1 silver to clerical_silversmith when active."""
    return 1 if player_has_active_building(player_state, "mint") else 0


def clerical_devotion_chapel_bonus(player_state: PlayerState) -> int:
    """Chapel adds +1 piety to clerical_devotion when active."""
    return 1 if player_has_active_building(player_state, "chapel") else 0


def allocation_infirmary_duty_value_bonus(player_state: PlayerState) -> int:
    """Infirmary adds +1 effective duty value to allocation when active."""
    return 1 if player_has_active_building(player_state, "infirmary") else 0


def player_has_active_chapter_house(player_state: PlayerState) -> bool:
    """Return True when Chapter House is currently active on this player board."""
    return player_has_active_building(player_state, "chapter_house")


def ordination_infirmary_duty_value_bonus(
    player_state: PlayerState,
    *,
    extra_step_wheat_paid: bool,
) -> int:
    """Infirmary adds +1 effective duty value to ordination when an extra paid step is used."""
    if not extra_step_wheat_paid:
        return 0
    return 1 if player_has_active_building(player_state, "infirmary") else 0


def mill_wheat_waiver(required_wheat: int) -> int:
    """Return Mill wheat waiver amount for one action wheat requirement."""
    if required_wheat < 0:
        raise ValueError("required_wheat cannot be negative.")
    return min(2, required_wheat)


def mill_actual_wheat_cost(required_wheat: int) -> int:
    """Return wheat actually spent after applying Mill waiver."""
    if required_wheat < 0:
        raise ValueError("required_wheat cannot be negative.")
    return max(0, required_wheat - 2)


def used_player_board_slots(player_state: PlayerState) -> int:
    """Return number of occupied shared board slots."""
    slots = player_state.player_board_slots
    return len(slots.active_buildings) + len(slots.donated_buildings) + slots.cardinal_favor_tiles


def available_player_board_slots(player_state: PlayerState, config: GameConfig) -> int:
    """Return remaining shared board slots."""
    limit = config.buildings.player_board.building_and_cardinal_slot_limit
    return limit - used_player_board_slots(player_state)


def has_available_player_board_slot(player_state: PlayerState, config: GameConfig) -> bool:
    """Return True when one or more board slots remain."""
    return available_player_board_slots(player_state, config) > 0


def validate_player_board_slots(
    slots: PlayerBoardSlots,
    config: BuildingsConfig,
) -> None:
    """Validate one player's board slot occupancy against catalogue and capacity."""
    if slots.cardinal_favor_tiles < 0:
        raise TransitionValidationError("cardinal_favor_tiles cannot be negative.")

    _ensure_unique_ids(slots.active_buildings, label="active_buildings")
    _ensure_unique_ids(slots.donated_buildings, label="donated_buildings")

    overlap = set(slots.active_buildings).intersection(slots.donated_buildings)
    if overlap:
        raise TransitionValidationError(
            "Building id cannot be both active and donated on same player board: "
            f"{sorted(overlap)}."
        )

    for building_id in (*slots.active_buildings, *slots.donated_buildings):
        building_by_id(config, building_id)

    used_slots = (
        len(slots.active_buildings) + len(slots.donated_buildings) + slots.cardinal_favor_tiles
    )
    limit = config.player_board.building_and_cardinal_slot_limit
    if used_slots > limit:
        raise TransitionValidationError(
            f"Player board slots exceed limit {limit}: used {used_slots}."
        )


def validate_building_state(state: GameState, config: GameConfig) -> None:
    """Validate market + per-player slot occupancy against building config."""
    validate_building_catalogue(config.buildings)
    validate_building_market(state.building_market, config.buildings)
    for player_id in _real_players(state):
        validate_player_board_slots(
            state.player_state(player_id).player_board_slots,
            config.buildings,
        )
    _validate_unique_building_locations(state)
    validate_building_availability(state, config)


def validate_building_availability(state: GameState, config: GameConfig) -> None:
    """Validate live-round timeline metadata for selected buildings."""
    availability_keys = [building_id for building_id, _round_number in state.building_availability]
    if len(set(availability_keys)) != len(availability_keys):
        raise TransitionValidationError(
            "building_availability cannot contain duplicate building ids."
        )

    selected_building_ids = set(state.building_market)
    for player_id in _real_players(state):
        slots = state.player_state(player_id).player_board_slots
        selected_building_ids.update(slots.active_buildings)
        selected_building_ids.update(slots.donated_buildings)

    availability_map = _building_availability_map(state)
    for building_id, live_round in state.building_availability:
        try:
            building_by_id(config.buildings, building_id)
        except ValueError as exc:
            raise TransitionValidationError(str(exc)) from exc
        if not isinstance(live_round, int) or isinstance(live_round, bool):
            raise TransitionValidationError(
                "building_availability live rounds must be integer values."
            )
        if live_round < MIN_BUILDING_LIVE_ROUND or live_round > MAX_BUILDING_LIVE_ROUND:
            raise TransitionValidationError(
                "building_availability live rounds must be between "
                f"{MIN_BUILDING_LIVE_ROUND} and {MAX_BUILDING_LIVE_ROUND}."
            )
        if building_id not in selected_building_ids:
            raise TransitionValidationError(
                "building_availability key must reference a selected building in game state: "
                f"{building_id}."
            )

    for building_id in state.building_market:
        if building_id not in availability_map:
            raise TransitionValidationError(
                f"building_market entry missing building_availability round: {building_id}."
            )


def _validate_unique_building_locations(state: GameState) -> None:
    """Ensure one building tile occupies exactly one runtime location."""
    building_locations: dict[str, list[str]] = {}
    for building_id in state.building_market:
        building_locations.setdefault(building_id, []).append("building_market")

    for player_id in _real_players(state):
        player_slots = state.player_state(player_id).player_board_slots
        player_label = _player_label(player_id)
        for building_id in player_slots.active_buildings:
            building_locations.setdefault(building_id, []).append(
                f"active_buildings:{player_label}"
            )
        for building_id in player_slots.donated_buildings:
            building_locations.setdefault(building_id, []).append(
                f"donated_buildings:{player_label}"
            )

    for building_id, locations in sorted(building_locations.items()):
        if len(locations) > 1:
            locations_text = ", ".join(locations)
            raise TransitionValidationError(
                "Building id cannot appear in multiple locations simultaneously: "
                f"{building_id} in {locations_text}."
            )


def building_ability_source(
    state: GameState,
    config: GameConfig,
    *,
    acting_player: PlayerId,
    building_key: str,
) -> BuildingAbilitySource:
    """Resolve how one player may access one building ability right now."""
    donated_owner = _donated_owner(state, building_key)
    if donated_owner is not None:
        return BuildingAbilitySource(
            building_key=building_key,
            source_type="unavailable",
            owner=donated_owner,
            usable=False,
            reason=BuildingAbilityReason.DONATED,
        )

    player_state = state.player_state(acting_player)
    if building_key in player_state.player_board_slots.active_buildings:
        return BuildingAbilitySource(
            building_key=building_key,
            source_type="own_active",
            owner=_player_label(acting_player),
            hire_resource=None,
            hire_cost=0,
            payable_to=None,
            usable=True,
        )

    opponent_owner = _opponent_active_owner(
        state,
        acting_player=acting_player,
        building_key=building_key,
    )
    if opponent_owner is not None:
        if building_key in NOT_HIRED_AT_ALL:
            return _never_hired_source(building_key, owner=opponent_owner)
        return _hired_source(
            state,
            config,
            acting_player=acting_player,
            building_key=building_key,
            source_type="opponent_active_hire",
            owner=opponent_owner,
            payable_to=opponent_owner,
        )

    if building_key in state.building_market:
        if not is_building_live(state, building_key):
            return BuildingAbilitySource(
                building_key=building_key,
                source_type="unavailable",
                hire_cost=_HIRE_COST,
                payable_to="bank",
                usable=False,
                reason=BuildingAbilityReason.NOT_LIVE,
            )
        if building_key in NOT_HIRED_AT_ALL:
            return _never_hired_source(building_key, owner=None)
        return _hired_source(
            state,
            config,
            acting_player=acting_player,
            building_key=building_key,
            source_type="live_market_hire",
            owner=None,
            payable_to="bank",
        )

    return BuildingAbilitySource(
        building_key=building_key,
        source_type="unavailable",
        usable=False,
        reason=BuildingAbilityReason.NOT_SELECTED,
    )


def _never_hired_source(building_key: str, *, owner: str | None) -> BuildingAbilitySource:
    """What a seat that does not hold it is told about a building that is never hired.

    THE RULE WAS IN ONE PLACE AND THE DESCRIPTION IN ANOTHER, AND THEY DISAGREED. The transition
    has skipped every building in `NOT_HIRED_AT_ALL` since that set was made, so no turn and no
    step hires a Wagon Yard. This lookup knew nothing of it: it answered a Wagon Yard on the
    market, or in another seat's hand, as it answers any building -- a hire at the Merchant's
    price, usable where the seat could pay. So a board or a view drawn from the lookup quoted a
    price for a hire the game never offers. The board found it: a card reading "Hire: 1 wheat"
    in gold over a hire mark that no moment would light.

    UNAVAILABLE, WITH A REASON OF ITS OWN, AND NO PRICE. Not `insufficient_resource` and not
    `merchant_resource_none`: those are refusals about price, which the Wagon Yard's free hire
    lifts for other buildings and which a later round or a fuller purse would lift here. This
    one is about the building and nothing lifts it, so it names no resource, no cost and no
    payee -- there is no fee to describe.

    THE SEAT THAT HOLDS IT IS NOT ASKED THIS. `own_active` is answered before either branch that
    reaches here, and a building that has not arrived says so first: "not live yet" is the
    truer thing to say of a card nobody can use at all.
    """
    return BuildingAbilitySource(
        building_key=building_key,
        source_type="unavailable",
        owner=owner,
        usable=False,
        reason=BuildingAbilityReason.NOT_HIRED_AT_ALL,
    )


def used_building_ability_reason(building_id: str) -> BuildingAbilityReason:
    """Say whether a building that has been used is spent, or still permitting."""
    if building_id in PERMITTER_BUILDING_IDS:
        return BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN
    return BuildingAbilityReason.ALREADY_USED


def route_buildings_used_by_committed_sow(state: GameState) -> frozenset[str]:
    """Read spent route effects from the event that records their use.

    Route buildings are chosen as fields of a FullTurnAction rather than as turn steps, so they
    intentionally never enter ``used_buildings``. The transition emits this building-bonus event
    only while applying that action, so a sow still held in a browser's preview has no event here
    and no spent route -- which is correct: nothing has been committed.

    Widening ``used_buildings`` to cover them instead would erase that distinction from the
    engine state, which is why this is a second source rather than a repair of the first.
    """
    return frozenset(
        building_id
        for event in state.turn_progress.events
        if event.event_type is EventType.BUILDING_BONUS
        and (details := dict(event.details)).get("action") == "sowing"
        and isinstance(building_id := details.get("building"), str)
        and building_id in ROUTE_BUILDING_IDS
    )


def buildings_with_spent_turn_abilities(state: GameState) -> frozenset[str]:
    """Name every building whose allowance this turn has already spent, by any of three routes.

    THREE, BECAUSE TWO WAS A BUG. `used_buildings` covers ordinary turn steps and
    `route_buildings_used_by_committed_sow` covers routes that travel on a sow. Neither covers an
    Allocation turn that hires Chapter House or Infirmary: that records BUILDING_HIRED and marks
    nothing used, because nothing about an allocation is a turn step.

    With only the first two, this reported such a building free to hire while the engine offered
    zero turn steps and zero legal actions for it -- a board drawn from that would have shown an
    offer the engine refuses. The union of all three is what keeps one game from having two
    answers, which is the only reason this function exists.
    """
    return frozenset(
        state.turn_progress.used_buildings
        | state.turn_progress.hired_buildings
        | route_buildings_used_by_committed_sow(state)
    )


def building_ability_in_turn(
    state: GameState,
    config: GameConfig,
    *,
    acting_player: PlayerId,
    building_key: str,
) -> BuildingAbilitySource:
    """The ability as this turn now stands: reachable, and not already spent.

    THIS IS THE SECOND HALF OF A DELIBERATE PAIR, AND THE HALVES MUST NOT BE MERGED.
    `building_ability_source` answers only how a player may reach an ability, and says nothing
    about what the turn has spent. That silence is what the transition needs, because it calls
    that lookup twenty-seven times while computing the very step that will mark a building used.

    Folding this check into it was tried and the rules refused it: with the two joined, the wagon
    yard's free hire of the Bank can no longer enumerate the bank payment it is in the middle of
    granting, because the engine has begun reading back its own bookkeeping mid-turn
    (`tests/test_building_bank.py::test_wagon_yard_can_free_hire_bank_and_apply_substitution`,
    and `tests/test_building_ability_in_turn.py` keeps the two questions apart on purpose).

    So the turn's spending is layered on top, here, for the callers that describe a position
    rather than compute one: a board, a view payload, a recorder.

    THE SPENT CHECK COMES LAST AND OVERRIDES, which is how the play server has always done it.
    A lookup after a hire can report its source unaffordable because the committed step already
    paid the fee, so this cannot lean on `source.usable`.
    """
    source = building_ability_source(
        state, config, acting_player=acting_player, building_key=building_key
    )
    if building_key not in buildings_with_spent_turn_abilities(state):
        return source
    if (
        building_key in HIRED_BEFORE_ITS_WORK_BUILDING_IDS
        and building_key not in state.turn_progress.used_buildings
    ):
        # HIRED, AND ITS TRADE STILL TO MAKE. A building that trades is spent by its trade and
        # not by its hire -- the hire is a step of its own and the trade follows from a building
        # in hand. "Already used" here told a player the Grain Store they had just paid for was
        # spent, over a bolt lit to trade with it. Usable, and nothing more to pay: the lookup
        # above may call the fee unaffordable now that it has been paid.
        #
        # AND THE SAME FOR THE THREE THAT MOVE AN ACOLYTE, whose hire is a step of its own too:
        # spent by the move and not by the fee.
        return replace(source, usable=True, reason="")
    reason = used_building_ability_reason(building_key)
    if (
        building_key in HIRED_FOR_THE_TURN_BUILDING_IDS
        and not state.turn_progress.resolution_committed
    ):
        # HIRED IN A STEP AND NOT YET PUT TO WORK. The fee is paid and the duty action is still
        # to come, so the building is in hand for it; "already used" would tell a player the
        # Infirmary they have just paid for is spent. Before the action is resolved a step is
        # the only thing that can have spent one of these, so the turn being open says it.
        reason = BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN
    return replace(
        source,
        usable=False,
        reason=reason,
    )


def available_building_ability_sources(
    state: GameState,
    config: GameConfig,
    *,
    acting_player: PlayerId,
    building_key: str,
) -> tuple[BuildingAbilitySource, ...]:
    """Return usable ability sources only for one building lookup."""
    source = building_ability_source(
        state,
        config,
        acting_player=acting_player,
        building_key=building_key,
    )
    if source.usable:
        return (source,)
    return ()


def can_use_building_ability(
    state: GameState,
    config: GameConfig,
    *,
    acting_player: PlayerId,
    building_key: str,
) -> bool:
    """Return True when building ability is usable under current source/cost rules."""
    source = building_ability_source(
        state,
        config,
        acting_player=acting_player,
        building_key=building_key,
    )
    return source.usable


def building_hire_cost(
    state: GameState,
    config: GameConfig,
    *,
    acting_player: PlayerId,
    building_key: str,
) -> tuple[str | None, int]:
    """Return (resource, cost) for one current ability-source resolution."""
    source = building_ability_source(
        state,
        config,
        acting_player=acting_player,
        building_key=building_key,
    )
    return source.hire_resource, source.hire_cost


def normalize_hire_building_key(building_key: str) -> str:
    """Normalize building ids used by turn-hire tracking helpers."""
    normalized = "_".join(building_key.strip().lower().replace("-", " ").replace("_", " ").split())
    if not normalized:
        raise ValueError("Building key cannot be empty for hire tracking.")
    return normalized


def can_hire_building_this_turn(
    context: BuildingHireTurnContext,
    *,
    building_key: str,
) -> bool:
    """Return True when this building has not yet been hired during the same turn."""
    normalized = normalize_hire_building_key(building_key)
    return normalized not in context.hired_buildings


def record_hired_building_this_turn(
    context: BuildingHireTurnContext,
    *,
    building_key: str,
) -> BuildingHireTurnContext:
    """Return updated immutable hire context after recording one building hire."""
    normalized = normalize_hire_building_key(building_key)
    if normalized in context.hired_buildings:
        raise ValueError(f"Building already hired this turn: {normalized}.")
    return BuildingHireTurnContext(
        hired_buildings=(*context.hired_buildings, normalized),
    )


def validate_hire_sequence_for_turn(building_keys: Sequence[str]) -> bool:
    """Return False when any normalized building appears more than once in a turn."""
    context = BuildingHireTurnContext()
    for building_key in building_keys:
        if not can_hire_building_this_turn(context, building_key=building_key):
            return False
        context = record_hired_building_this_turn(context, building_key=building_key)
    return True


def building_hire_payment(
    state: GameState,
    *,
    acting_player: PlayerId,
    source: BuildingAbilitySource,
) -> BuildingHirePayment:
    """Describe payment route for a resolved building-ability source."""
    # Validate player id against current state for deterministic callers.
    state.player_state(acting_player)
    payer = _player_label(acting_player)
    if source.source_type == "own_active":
        return BuildingHirePayment(
            building_key=source.building_key,
            payer=payer,
            payee="none",
            resource=None,
            amount=0,
        )
    if source.source_type not in ("live_market_hire", "opponent_active_hire"):
        raise ValueError("Building ability source cannot be hired.")
    if not source.usable:
        raise ValueError(
            f"Building ability source is not usable for hire payment: {source.reason or 'unavailable'}."
        )
    if source.hire_resource is None or source.hire_cost <= 0:
        raise ValueError("Building hire source is missing cost/resource details.")
    payee = source.payable_to or "bank"
    return BuildingHirePayment(
        building_key=source.building_key,
        payer=payer,
        payee=payee,
        resource=source.hire_resource,
        amount=source.hire_cost,
    )


def apply_building_hire_payment(
    state: GameState,
    *,
    acting_player: PlayerId,
    source: BuildingAbilitySource,
) -> tuple[GameState, BuildingHirePayment]:
    """Apply one hire payment transfer to state and return payment details."""
    payment = building_hire_payment(
        state,
        acting_player=acting_player,
        source=source,
    )
    if payment.amount <= 0 or payment.resource is None:
        return state, payment

    payer_state = state.player_state(acting_player)
    payer_resources = _apply_resource_delta(
        payer_state.resources,
        resource=payment.resource,
        delta=-payment.amount,
    )
    if _resource_amount(payer_resources, payment.resource) < 0:
        raise ValueError(
            f"Insufficient {payment.resource} for building hire payment by {payment.payer}."
        )
    next_state = state.with_player_state(
        acting_player,
        replace(payer_state, resources=payer_resources),
    )

    recipient_player_id = _player_id_from_label(payment.payee)
    if recipient_player_id is not None:
        recipient_state = next_state.player_state(recipient_player_id)
        recipient_resources = _apply_resource_delta(
            recipient_state.resources,
            resource=payment.resource,
            delta=payment.amount,
        )
        next_state = next_state.with_player_state(
            recipient_player_id,
            replace(recipient_state, resources=recipient_resources),
        )

    return next_state, payment


def building_live_round(state: GameState, building_key: str) -> int | None:
    """Return the configured live round for one building, if known."""
    return _building_availability_map(state).get(building_key)


def is_building_live(
    state: GameState,
    building_key: str,
    *,
    round_number: int | None = None,
) -> bool:
    """Return True when current/effective round is at or beyond building live round."""
    effective_round = state.round_number if round_number is None else round_number
    live_round = building_live_round(state, building_key)
    if live_round is None:
        return False
    return effective_round >= live_round


def live_buildings(state: GameState) -> tuple[str, ...]:
    """Return currently live building ids across the tracked availability map."""
    effective_round = state.round_number
    return tuple(
        sorted(
            building_id
            for building_id, live_round in _building_availability_map(state).items()
            if effective_round >= live_round
        )
    )


def future_buildings(state: GameState) -> tuple[tuple[str, int], ...]:
    """Return not-yet-live building ids with their configured live rounds."""
    effective_round = state.round_number
    entries = [
        (building_id, live_round)
        for building_id, live_round in _building_availability_map(state).items()
        if effective_round < live_round
    ]
    return tuple(sorted(entries, key=lambda item: (item[1], item[0])))


def building_names_for_ids(
    building_ids: Sequence[str],
    config: BuildingsConfig,
) -> tuple[str, ...]:
    """Map stable building ids to display names."""
    return tuple(building_by_id(config, building_id).name for building_id in building_ids)


def _ensure_unique_ids(values: tuple[str, ...], *, label: str) -> None:
    if len(set(values)) != len(values):
        raise TransitionValidationError(f"{label} cannot contain duplicate building ids.")


def _hired_source(
    state: GameState,
    config: GameConfig,
    *,
    acting_player: PlayerId,
    building_key: str,
    source_type: str,
    owner: str | None,
    payable_to: str,
) -> BuildingAbilitySource:
    hire_resource = current_merchant_resource(state, config)
    if hire_resource is None:
        return BuildingAbilitySource(
            building_key=building_key,
            source_type="unavailable",
            owner=owner,
            hire_resource=None,
            hire_cost=_HIRE_COST,
            payable_to=payable_to,
            usable=False,
            reason=BuildingAbilityReason.MERCHANT_RESOURCE_NONE,
        )

    acting_resources = state.player_state(acting_player).resources

    if hire_resource == CORNUCOPIA_COUNTER:
        # A wildcard is affordable if any one of the stocks it stands for is. Which one the payer
        # actually spends is settled later, when the action is built; the source stays wild so that
        # the choice is enumerated in one place rather than guessed at here.
        if not any(
            _resource_amount(acting_resources, candidate) >= _HIRE_COST
            for candidate in CORNUCOPIA_HIRE_RESOURCES
        ):
            return BuildingAbilitySource(
                building_key=building_key,
                source_type="unavailable",
                owner=owner,
                hire_resource=hire_resource,
                hire_cost=_HIRE_COST,
                payable_to=payable_to,
                usable=False,
                reason=BuildingAbilityReason.INSUFFICIENT_RESOURCE,
            )
        return BuildingAbilitySource(
            building_key=building_key,
            source_type=source_type,
            owner=owner,
            hire_resource=hire_resource,
            hire_cost=_HIRE_COST,
            payable_to=payable_to,
            usable=True,
            reason=None,
        )

    if _resource_amount(acting_resources, hire_resource) < _HIRE_COST:
        return BuildingAbilitySource(
            building_key=building_key,
            source_type="unavailable",
            owner=owner,
            hire_resource=hire_resource,
            hire_cost=_HIRE_COST,
            payable_to=payable_to,
            usable=False,
            reason=BuildingAbilityReason.INSUFFICIENT_RESOURCE,
        )

    return BuildingAbilitySource(
        building_key=building_key,
        source_type=source_type,
        owner=owner,
        hire_resource=hire_resource,
        hire_cost=_HIRE_COST,
        payable_to=payable_to,
        usable=True,
    )


def _opponent_active_owner(
    state: GameState,
    *,
    acting_player: PlayerId,
    building_key: str,
) -> str | None:
    for candidate in _real_players(state):
        if candidate is acting_player:
            continue
        candidate_slots = state.player_state(candidate).player_board_slots
        if building_key in candidate_slots.active_buildings:
            return _player_label(candidate)
    return None


def _donated_owner(state: GameState, building_key: str) -> str | None:
    for candidate in _real_players(state):
        candidate_slots = state.player_state(candidate).player_board_slots
        if building_key in candidate_slots.donated_buildings:
            return _player_label(candidate)
    return None


def _player_label(player_id: PlayerId) -> str:
    return player_id.name.lower()


def _player_id_from_label(label: str) -> PlayerId | None:
    try:
        return PlayerId.from_string(label)
    except ValueError:
        return None


def _resource_amount(resources: Resources, resource: str) -> int:
    if resource == "stone":
        return resources.stone
    if resource == "silver":
        return resources.silver
    if resource == "wheat":
        return resources.wheat
    raise ValueError(f"Unknown resource type for building hire: {resource}.")


def _apply_resource_delta(resources: Resources, *, resource: str, delta: int) -> Resources:
    if resource == "stone":
        return resources.add(stone=delta)
    if resource == "silver":
        return resources.add(silver=delta)
    if resource == "wheat":
        return resources.add(wheat=delta)
    raise ValueError(f"Unknown resource type for building hire: {resource}.")


def _building_availability_map(state: GameState) -> dict[str, int]:
    return {building_id: live_round for building_id, live_round in state.building_availability}


def _real_players(state: GameState) -> tuple[PlayerId, ...]:
    return tuple(PlayerId(index) for index in range(state.player_count))


def _remove_first_occurrence(values: tuple[str, ...], target: str) -> tuple[str, ...]:
    removed = False
    kept: list[str] = []
    for value in values:
        if value == target and not removed:
            removed = True
            continue
        kept.append(value)
    if not removed:
        raise ValueError(f"Cannot remove '{target}': value not found.")
    return tuple(kept)
