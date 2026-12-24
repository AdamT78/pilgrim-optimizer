"""Enum types shared across engine modules."""

from __future__ import annotations

from enum import Enum, IntEnum

CANONICAL_POSITION_NAMES: tuple[str, ...] = (
    "city",
    "north",
    "north_east",
    "east",
    "south_east",
    "south",
    "south_west",
    "west",
    "north_west",
)


def position_name(position_id: int, positions: tuple[str, ...] | None = None) -> str:
    """Return the canonical readable name for a position index."""
    if positions is not None and 0 <= position_id < len(positions):
        return positions[position_id]
    if 0 <= position_id < len(CANONICAL_POSITION_NAMES):
        return CANONICAL_POSITION_NAMES[position_id]
    return f"position_{position_id}"


class PlayerId(IntEnum):
    """Stable player ordering for tuple-indexed state containers."""

    PLAYER_ONE = 0
    PLAYER_TWO = 1
    PLAYER_THREE = 2
    PLAYER_FOUR = 3

    def opponent(self) -> PlayerId:
        """Return the opposing player in a two-player sandbox."""
        if self is PlayerId.PLAYER_ONE:
            return PlayerId.PLAYER_TWO
        if self is PlayerId.PLAYER_TWO:
            return PlayerId.PLAYER_ONE
        raise ValueError("opponent() is only defined for two-player states.")

    @classmethod
    def from_string(cls, value: str) -> PlayerId:
        mapping = {
            "player_one": cls.PLAYER_ONE,
            "player_two": cls.PLAYER_TWO,
            "player_three": cls.PLAYER_THREE,
            "player_four": cls.PLAYER_FOUR,
            "1": cls.PLAYER_ONE,
            "2": cls.PLAYER_TWO,
            "3": cls.PLAYER_THREE,
            "4": cls.PLAYER_FOUR,
        }
        try:
            return mapping[value]
        except KeyError as exc:
            raise ValueError(f"Unknown player identifier: {value}") from exc


class TurnPhase(Enum):
    """Top-level turn phase for the Mancala sandbox."""

    SETUP_SOW = "setup_sow"
    # Each player who can reach a Confession Box says, in turn order, whether they will spend on
    # two piety they do not keep. Like setup sow this is N decisions rather than one: the box is
    # each owner's to spend, and it is asked BEFORE the marker because what it buys is the marker.
    START_PLAYER_CONFESSION = "start_player_confession"
    # One player acts outside the run of normal turns: whoever holds the First Player marker says
    # who begins the next round. A phase rather than a step inside a turn, because the player who
    # answers is not the player whose turn just ended and may not be either of them.
    START_PLAYER_SELECTION = "start_player_selection"
    SOW = "sow"
    DUTY = "duty"

    @classmethod
    def from_string(cls, value: str) -> TurnPhase:
        try:
            return cls(value)
        except ValueError as exc:
            raise ValueError(f"Unknown turn phase: {value}") from exc


class RoundEndStep(Enum):
    """The round end, named step by step, including the steps that do not exist yet.

    THE ROUND END IS A LIST AND WAS ONLY EVER A RUN OF CODE. `_resolve_round_end_phases` walks
    seven numbered comments; `docs/rules/RoundEnd.md` describes fifteen ordered events; and the
    steps the rules call for that nobody has built are in neither, except as two lines under a
    "Deferred" heading in the document. A step that exists only in prose is a step nothing can
    check, nothing can report, and nothing trips over when it is skipped.

    SO EVERY STEP IS NAMED HERE, implemented or not, and `ROUND_END_SEQUENCE` in
    pilgrim/rules/round_end.py says which is which and in what order they run.

    THE SHIP IS NOT A STEP OF ITS OWN. The engine advances a Ship marker and then advances the
    round, which is one event told twice: in the physical game the ship marker IS how the table
    keeps track of which round it is. The position is still kept, because the season ends and
    the game ends are read off it, but what it means is the round number -- so it is named once,
    as ROUND_ADVANCE. If a ship marker is later put on the map, it moves at round end.

    TWO OF THESE STOP AND WAIT, and the rest run start to finish inside one action: the
    Confession Boxes ask each player who can reach one, and the start-player selection asks
    whoever won the marker. See ROUND_END_SEQUENCE, which says which.
    """

    EXCESS_CAP = "excess_cap"
    ROUND_ADVANCE = "round_advance"
    ALMS_SEASON_END = "alms_season_end"
    # The two neutral groups move at a season end and nothing moves them. Placed beside the Alms
    # scoring it belongs with rather than at the end where unbuilt things collect, and the
    # position within the season-end block is the part that is NOT established -- see its entry
    # in ROUND_END_SEQUENCE, which says so rather than implying a decision nobody made.
    DUMMY_SEASON_MOVE = "dummy_season_move"
    MERCHANT_ADVANCE = "merchant_advance"
    TRADE_ROUTE_INCOME = "trade_route_income"
    CONFESSION_BOXES = "confession_boxes"
    FIRST_PLAYER_MARKER = "first_player_marker"
    START_PLAYER_SELECTION = "start_player_selection"

    @classmethod
    def from_string(cls, value: str) -> RoundEndStep:
        try:
            return cls(value)
        except ValueError as exc:
            raise ValueError(f"Unknown round-end step: {value}") from exc


class DutyStrength(Enum):
    """Relative control level at a duty position."""

    MAJORITY = "majority"
    PARITY = "parity"
    MINORITY = "minority"


class DutyEffect(Enum):
    """Placeholder duty effects implemented in Ruleset A."""

    PRODUCE = "produce"
    CLERICAL_DEVOTION = "clerical_devotion"
    CLERICAL_SILVERSMITH = "clerical_silversmith"
    GIVE_ALMS = "give_alms"
    ALLOCATION = "allocation"


class TurnResolutionType(Enum):
    """Simplified full-turn action choices for the sandbox."""

    PRODUCE_WHEAT = "produce_wheat"
    PRODUCE_STONE = "produce_stone"
    BUILD_ROADS_DEFERRED = "build_roads_deferred"
    CONSTRUCT_BUILDING = "construct_building"
    CONSTRUCT_BUILDING_AND_ROAD_DEFERRED = "construct_building_and_road_deferred"
    CONSTRUCT_ROAD_DEFERRED = "construct_road_deferred"
    CLERICAL_DEVOTION = "clerical_devotion"
    CLERICAL_SILVERSMITH = "clerical_silversmith"
    GIVE_ALMS_PAID = "give_alms_paid"
    GIVE_ALMS_DONATE_BUILDING = "give_alms_donate_building"
    ORDINATION = "ordination"
    TAXATION = "taxation"
    ALLOCATION = "allocation"
    TITHE = "tithe"

    # Backward-compatible aliases for prior canonical names.
    CONSTRUCT_DEFERRED = "construct_road_deferred"
    GIVE_ALMS = "give_alms_paid"
    DONATE_BUILDING = "give_alms_donate_building"

    @classmethod
    def _missing_(cls, value: object) -> TurnResolutionType | None:
        """Support loading legacy action-name strings from older fixtures/logs."""
        if not isinstance(value, str):
            return None
        legacy_map = {
            "construct_deferred": cls.CONSTRUCT_ROAD_DEFERRED.value,
            "give_alms": cls.GIVE_ALMS_PAID.value,
            "donate_building": cls.GIVE_ALMS_DONATE_BUILDING.value,
        }
        mapped = legacy_map.get(value)
        if mapped is None:
            return None
        return cls(mapped)


class ActionType(Enum):
    """Action categories used for stable action IDs and logging."""

    SETUP_SOW = "setup_sow"
    START_PLAYER_CONFESSION = "start_player_confession"
    START_PLAYER_SELECTION = "start_player_selection"
    FULL_TURN = "full_turn"
    END_TURN = "end_turn"
    OBLATE = "oblate"
    SOW = "sow"
    RESOLVE_DUTY = "resolve_duty"
    TITHE = "tithe"


class EventType(Enum):
    """Structured transition event categories."""

    SETUP_SOWING = "setup_sowing"
    SETUP_SOW_COMPLETE = "setup_sow_complete"
    SETUP_PLAYER_ADVANCE = "setup_player_advance"
    SETUP_COMPLETE = "setup_complete"
    START_TURN_RELOCATION = "start_turn_relocation"
    END_TURN_RELOCATION = "end_turn_relocation"
    SOWING = "sowing"
    DUTY_RESOLUTION = "duty_resolution"
    DUTY_DEFERRED = "duty_deferred"
    RESOURCE_DELTA = "resource_delta"
    PIETY_DELTA = "piety_delta"
    WORKFORCE_MOVE = "workforce_move"
    ACOLYTE_RECALL = "acolyte_recall"
    ORDINATION = "ordination"
    # An ACOLYTE SHORTAGE turn: the seat had nobody in the City or on a Duty, so it could
    # not sow and had to Oblate. Carries the outcome the rule determined -- mission, ordain
    # or none -- because the seat chooses nothing and the engine decides all three. Whether
    # a turn WAS an Oblate is read off this event rather than stored, the way
    # `hired_buildings` is read off BUILDING_HIRED, and for the same reason.
    ACOLYTE_SHORTAGE = "acolyte_shortage"
    TAXATION = "taxation"
    ALMS_PAYMENT = "alms_payment"
    BUILDING_DONATION = "building_donation"
    BUILDING_CONSTRUCTED = "building_constructed"
    BUILDING_HIRED = "building_hired"
    BUILDING_BONUS = "building_bonus"
    ALMS_PROGRESS = "alms_progress"
    ALMS_THRESHOLD_REWARD = "alms_threshold_reward"
    # A CROSSED ROW THE PLAYER HAS NOT ANSWERED YET. The rulebook's three threshold rewards are
    # not forced; two are always worth taking and row 4 -- an Acolyte out of the Abbey and into
    # the City -- is not, so row 4 is put to the player. This stands from the moment the disc
    # lands on the row until an ALMS_THRESHOLD_REWARD or ALMS_THRESHOLD_DECLINED for the same row
    # joins it, and while it stands the question is the only thing the turn offers.
    ALMS_THRESHOLD_PENDING = "alms_threshold_pending"
    # SAID BY A PLAYER WHO WAS ASKED AND SAID NO, for the reason CONFESSION_BOX_DECLINED gives:
    # without it, a player who left the Acolyte in the Abbey on purpose and a player who was
    # never asked read exactly alike in the log, and those are different games.
    ALMS_THRESHOLD_DECLINED = "alms_threshold_declined"
    ALMS_SEASON_END = "alms_season_end"
    ALMS_SEASON_REWARD = "alms_season_reward"
    ALMS_RESET = "alms_reset"
    ALLOCATION = "allocation"
    SPECIAL_ACTIVITY_BONUS = "special_activity_bonus"
    DUMMY_ACOLYTE_MOVE = "dummy_acolyte_move"
    MERCHANT_ADVANCE = "merchant_advance"
    CONFESSION_BOX_PHASE = "confession_box_phase"
    CONFESSION_BOX_BONUS = "confession_box_bonus"
    # Said by a player who was asked and said no. Worth an event of its own: without it a player
    # who declined and a player who was never asked read the same in the log, and those differ.
    CONFESSION_BOX_DECLINED = "confession_box_declined"
    EXCESS_RESOURCE_CAP = "excess_resource_cap"
    EXCESS_CHECK = "excess_check"
    EXCESS_DISCARD = "excess_discard"
    SHIP_ADVANCE = "ship_advance"
    TRADE_ROUTE_INCOME = "trade_route_income"
    TRADE_ROUTE_INCOME_SKIPPED = "trade_route_income_skipped"
    START_PLAYER_TIE_BREAK = "start_player_tie_break"
    # Who receives the marker, said when it is received. The selection that follows is a separate
    # event because it is a separate act by a player, and the table needs to be told who it is
    # waiting for before it waits rather than only once the waiting is over.
    START_PLAYER_MARKER = "start_player_marker"
    START_PLAYER_SELECTION = "start_player_selection"
    GAME_END = "game_end"
    TURN_ADVANCE = "turn_advance"
    ROUND_END = "round_end"
    ROUND_ADVANCE = "round_advance"
    SEASON_END_DEFERRED = "season_end_deferred"
    SEASON_END = "season_end"
    SEASON_ADVANCE = "season_advance"
    INVARIANT_CHECK = "invariant_check"
