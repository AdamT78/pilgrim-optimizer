"""Config models loaded from JSON files."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from pilgrim.model.buildings import BuildingsConfig, buildings_config_from_dict
from pilgrim.model.duties import (
    DUTY_POSITIONS,
    DutyTilesLayout,
    default_duty_tiles,
    duty_tiles_layout_from_mapping,
)
from pilgrim.model.enums import DutyEffect

TITHE_COUNTER_RESOURCE_TYPES: tuple[str, ...] = (
    "stone",
    "silver",
    "wheat",
    "cornucopia",
)
_DEFAULT_TITHE_COUNTER_BY_POSITION: tuple[tuple[str, str], ...] = (
    ("north", "wheat"),
    ("north_east", "silver"),
    ("east", "stone"),
    ("south_east", "silver"),
    ("south", "wheat"),
    ("south_west", "stone"),
    ("west", "silver"),
    ("north_west", "wheat"),
)


@dataclass(frozen=True, slots=True)
class BoardConfig:
    """Mancala position names and directed movement graph."""

    positions: tuple[str, ...]
    edges: tuple[tuple[int, ...], ...]

    def __post_init__(self) -> None:
        if len(self.positions) != len(self.edges):
            raise ValueError("Board edges must match position count.")

    def index_for_name(self, position_name: str) -> int:
        try:
            return self.positions.index(position_name)
        except ValueError as exc:
            raise ValueError(f"Unknown position name: {position_name}") from exc

    def neighbors(self, position: int) -> tuple[int, ...]:
        return self.edges[position]


@dataclass(frozen=True, slots=True)
class DutyDefinition:
    """Config-driven duty behaviour placeholder -- and still a placeholder, as of this writing.

    Built from `configs/duties.json`, which the loader requires. Nothing reads it: the only
    consumer is `GameConfig.duty_for_position()` below, and that is called nowhere in the tree.
    Rewriting every `effect` in that file changes no legal action in any scenario.

    WHAT ACTUALLY SETS THE WHEEL IS `duty_tiles`, which assigns one of the eight duty categories
    to each board position and which a generated game fills with all eight. `duty_category_for_
    position()` reads that, not this. Kept rather than removed because the loader requires
    `duties_file` and every setup record names it; removing it is a change to the scenario
    format rather than a tidy-up.
    """

    key: str
    position: int
    effect: DutyEffect


@dataclass(frozen=True, slots=True)
class PietyConfig:
    """Piety track bounds and VP scoring lookup."""

    max_position: int
    score_by_position: tuple[int, ...]

    def __post_init__(self) -> None:
        if self.max_position < 0:
            raise ValueError("Piety max_position cannot be negative.")
        if len(self.score_by_position) != self.max_position + 1:
            raise ValueError("Piety score_by_position length must equal max_position + 1.")

    def clamp(self, position: int) -> int:
        if position < 0:
            return 0
        if position > self.max_position:
            return self.max_position
        return position

    def score(self, position: int) -> int:
        return self.score_by_position[self.clamp(position)]


@dataclass(frozen=True, slots=True)
class AlmsConfig:
    """Alms track bounds, threshold rewards, and Alms-table scoring."""

    max_position: int
    threshold_rewards: tuple[tuple[int, str], ...]
    # WHICH CROSSED ROWS THE PLAYER MAY DECLINE, which is a rules fact and not a number the
    # engine should spell. The rulebook's three rewards are not forced, and two of them are
    # always worth taking, so only row 4 -- an Acolyte out of the Abbey and into the City -- is
    # ever worth refusing and only row 4 is asked. Named here so that a second optional row is a
    # config line rather than a branch, and so the engine never contains a literal 4.
    optional_threshold_rows: tuple[int, ...]
    alms_table_scoring: tuple[int, ...]
    # THE SINGLE SPACE ABOVE THE TRACK, which is "1st" on the board. It is not row 7 of the
    # track: the track's rows hold any number of discs and are compared against each other at
    # season end, and this one holds ONE disc and ends the comparison. See
    # pilgrim/rules/alms.py, which is where that difference is enforced -- a player may only
    # advance onto it while it is empty, and whoever stands on it has won the season outright.
    first_place_position: int

    def __post_init__(self) -> None:
        if self.max_position < 0:
            raise ValueError("Alms max_position cannot be negative.")
        if self.first_place_position != self.max_position + 1:
            raise ValueError(
                "Alms first_place_position must be the row directly above the track "
                f"({self.max_position + 1}), not {self.first_place_position}."
            )
        if not self.alms_table_scoring:
            raise ValueError("Alms table scoring cannot be empty.")
        rows = [row for row, _ in self.threshold_rewards]
        if rows != sorted(rows):
            raise ValueError("Alms threshold rows must be sorted ascending.")
        if len(set(rows)) != len(rows):
            raise ValueError("Alms threshold rows must be unique.")
        if any(row < 0 or row > self.max_position for row in rows):
            raise ValueError("Alms threshold rows must be within alms track bounds.")
        optional = list(self.optional_threshold_rows)
        if optional != sorted(optional):
            raise ValueError("Alms optional threshold rows must be sorted ascending.")
        if len(set(optional)) != len(optional):
            raise ValueError("Alms optional threshold rows must be unique.")
        missing = [row for row in optional if row not in rows]
        if missing:
            raise ValueError(
                "Alms optional threshold rows must each have a reward: "
                f"{missing} not in {rows}."
            )

    def clamp(self, position: int) -> int:
        if position < 0:
            return 0
        if position > self.max_position:
            return self.max_position
        return position

    def row_is_the_players_to_decline(self, row: int) -> bool:
        """Is the reward on this row offered to the player rather than simply taken?"""
        return row in self.optional_threshold_rows

    def threshold_reward_for_row(self, row: int) -> str | None:
        for threshold_row, reward_key in self.threshold_rewards:
            if threshold_row == row:
                return reward_key
        return None

    def score(self, acolytes_on_table: int) -> int:
        if acolytes_on_table <= 0:
            return self.alms_table_scoring[0]
        max_index = len(self.alms_table_scoring) - 1
        return self.alms_table_scoring[min(acolytes_on_table, max_index)]


@dataclass(frozen=True, slots=True)
class TitheCountersConfig:
    """Duty-position counters used by Taxation step II (incl. cornucopia wildcard)."""

    counters_by_position: tuple[tuple[str, str | None], ...]
    board_indices_by_position: tuple[int, ...]

    def __post_init__(self) -> None:
        if len(self.counters_by_position) != len(DUTY_POSITIONS):
            raise ValueError("Tithe counters must provide all 8 duty positions.")
        if len(self.board_indices_by_position) != len(DUTY_POSITIONS):
            raise ValueError("Tithe counter board index vector must match duty positions length.")

    def resource_for_position_name(self, position_name: str) -> str | None:
        for name, resource in self.counters_by_position:
            if name == position_name:
                return resource
        raise ValueError(f"Unknown tithe-counter duty position: {position_name}")

    def resource_for_board_index(self, board_position: int) -> str | None:
        try:
            duty_index = self.board_indices_by_position.index(board_position)
        except ValueError as exc:
            raise ValueError(f"Board position {board_position} is not a duty tile.") from exc
        return self.counters_by_position[duty_index][1]

    def mapping(self) -> dict[str, str | None]:
        return dict(self.counters_by_position)


@dataclass(frozen=True, slots=True)
class TimingConfig:
    """Simplified timing cadence for rounds/seasons in sandbox mode."""

    players_per_round: int
    rounds_per_season: int
    max_rounds: int

    def __post_init__(self) -> None:
        if self.players_per_round < 1:
            raise ValueError("players_per_round must be at least 1.")
        if self.rounds_per_season < 1:
            raise ValueError("rounds_per_season must be at least 1.")
        if self.max_rounds < 1:
            raise ValueError("max_rounds must be at least 1.")

    def max_absolute_turns(self, player_count: int) -> int:
        """How many turns a whole game holds at this many players.

        DERIVED AND NOT STORED. It was a number in `configs/timing.json`, 52, which is 26 rounds of
        two players -- so a three-player game was refused its End Turn after 17 rounds and a
        four-player game after 13, and twelve of thirteen seeded four-player games never reached an
        ending at all. A round is every player taking one turn, so the count of turns in a game is
        not a fact about the game: it is the count of ROUNDS, which is, multiplied by the players
        at the table.

        SO GAME LENGTH HAS ONE HOME. `max_rounds` says how long a game is and this follows from it;
        two numbers that had to agree could only disagree, and did.
        """
        if player_count < 1:
            raise ValueError("player_count must be at least 1.")
        return self.max_rounds * player_count


@dataclass(frozen=True, slots=True)
class MerchantConfig:
    """When the Merchant moves. Where it moves and what it sells are read off the board.

    `path` and `resource_by_duty` used to live here: a fixed six-step route with its own
    duty->resource map, both of which predated tithe counters and ignored the per-game duty
    arrangement. They are gone rather than left behind to be believed, because a reader finding
    them would reasonably conclude the Merchant still walks them.
    """

    advance_at_round_end: bool

    def resource_at(self, position: int) -> str | None:
        return self.resource_for_duty(self.duty_at(position))


@dataclass(frozen=True, slots=True)
class ShipConfig:
    """The round marker's path: how many hexes it has, where it starts, and how far it steps.

    IT SAYS NOTHING ABOUT WHERE THE PILGRIMAGE SITES ARE, and used to. Two fields here named six
    positions on the twenty-six-hex loop -- 4, 8, 13, 17, 21 and 0 -- as "the pilgrimage sites",
    against the FOUR a dealt game actually has. Where the sites fall is rolled at setup and lands
    on `state.pilgrimage_rounds`, which is what the season end is triggered from; these six were an
    earlier, abstract model of the same thing and nothing rules-bearing ever read them.

    WHAT THEY DID READ THEM WAS TWO HUMAN-READABLE DUMPS, and both were wrong. On the printed deal
    the flags said "at a pilgrimage site" at the ends of rounds 4, 8, 13, 17, 21 and 26 while the
    seasons actually scored at the ends of rounds 6, 13, 19 and 26 -- two of the six agreeing by
    coincidence. A reader of the log had no way to tell.

    SO WHERE THE SITES ARE HAS ONE HOME AGAIN. The season end names the site it scored, in the
    event beside this one, which is the same fact told truthfully.
    """

    path_length: int
    start_position: int
    advance_per_round: int

    def __post_init__(self) -> None:
        if self.path_length < 1:
            raise ValueError("Ship path_length must be at least 1.")
        if self.advance_per_round < 1:
            raise ValueError("Ship advance_per_round must be at least 1.")
        if not (0 <= self.start_position < self.path_length):
            raise ValueError("Ship start_position must be within [0, path_length).")

    def wrap(self, position: int) -> int:
        return position % self.path_length

    def advance(self, position: int) -> int:
        return self.wrap(position + self.advance_per_round)


@dataclass(frozen=True, slots=True)
class GameConfig:
    """Ruleset configuration bundle for scenario execution."""

    board: BoardConfig
    duties: tuple[DutyDefinition, ...]
    piety: PietyConfig
    alms: AlmsConfig
    timing: TimingConfig
    merchant: MerchantConfig
    ship: ShipConfig
    buildings: BuildingsConfig
    duty_tiles: DutyTilesLayout
    tithe_counters: TitheCountersConfig

    def duty_for_position(self, position: int) -> DutyDefinition | None:
        for duty in self.duties:
            if duty.position == position:
                return duty
        return None

    def duty_positions(self) -> tuple[int, ...]:
        return self.duty_tiles.board_duty_positions()

    def duty_category_for_position(self, position: int) -> str:
        return self.duty_tiles.category_for_board_index(position)

    def board_position_for_duty_category(self, duty_category: str) -> int:
        return self.duty_tiles.board_index_for_category(duty_category)

    def position_name_for_duty_category(self, duty_category: str) -> str:
        return self.duty_tiles.position_name_for_category(duty_category)

    def duty_tiles_mapping(self) -> dict[str, str]:
        return self.duty_tiles.mapping()

    def tithe_counters_mapping(self) -> dict[str, str | None]:
        return self.tithe_counters.mapping()


def board_from_dict(raw: Mapping[str, Any]) -> BoardConfig:
    positions = tuple(str(name) for name in raw["positions"])
    edges_by_name = raw["edges"]
    if not isinstance(edges_by_name, Mapping):
        raise ValueError("Board 'edges' must be an object.")

    index_lookup = {name: idx for idx, name in enumerate(positions)}
    edges: list[tuple[int, ...]] = []
    for name in positions:
        raw_neighbors = edges_by_name.get(name, [])
        if not isinstance(raw_neighbors, list):
            raise ValueError(f"Neighbors for {name} must be a list.")
        neighbors = tuple(index_lookup[str(neighbor)] for neighbor in raw_neighbors)
        edges.append(neighbors)
    return BoardConfig(positions=positions, edges=tuple(edges))


def duties_from_dict(raw: Mapping[str, Any], board: BoardConfig) -> tuple[DutyDefinition, ...]:
    raw_duties = raw["duties"]
    if not isinstance(raw_duties, list):
        raise ValueError("Duty config must contain a 'duties' list.")

    duties: list[DutyDefinition] = []
    for raw_duty in raw_duties:
        position_name = str(raw_duty["position"])
        duties.append(
            DutyDefinition(
                key=str(raw_duty["key"]),
                position=board.index_for_name(position_name),
                effect=DutyEffect(str(raw_duty["effect"])),
            )
        )
    duties.sort(key=lambda duty: duty.position)
    return tuple(duties)


def piety_from_dict(raw: Mapping[str, Any]) -> PietyConfig:
    max_position = int(raw["max_position"])
    score_map = raw["score_by_position"]
    if not isinstance(score_map, Mapping):
        raise ValueError("Piety score_by_position must be an object.")

    score_by_position = tuple(int(score_map[str(index)]) for index in range(max_position + 1))
    return PietyConfig(max_position=max_position, score_by_position=score_by_position)


def alms_from_dict(raw: Mapping[str, Any]) -> AlmsConfig:
    max_position = int(raw["max_position"])

    threshold_rewards_raw = raw["threshold_rewards"]
    if not isinstance(threshold_rewards_raw, Mapping):
        raise ValueError("Alms threshold_rewards must be an object.")
    threshold_rewards = tuple(
        sorted((int(row), str(reward_key)) for row, reward_key in threshold_rewards_raw.items())
    )

    alms_table_scoring_raw = raw["alms_table_scoring"]
    if not isinstance(alms_table_scoring_raw, Mapping):
        raise ValueError("Alms alms_table_scoring must be an object.")
    score_rows = sorted(int(key) for key in alms_table_scoring_raw)
    if not score_rows or score_rows[0] != 0:
        raise ValueError("Alms table scoring must include row 0.")
    max_score_row = score_rows[-1]
    alms_table_scoring = tuple(
        int(alms_table_scoring_raw[str(index)]) for index in range(max_score_row + 1)
    )

    optional_rows_raw = raw.get("optional_threshold_rows", ())
    if isinstance(optional_rows_raw, Mapping) or isinstance(optional_rows_raw, str):
        raise ValueError("Alms optional_threshold_rows must be a list of rows.")
    optional_threshold_rows = tuple(sorted(int(row) for row in optional_rows_raw))

    return AlmsConfig(
        max_position=max_position,
        threshold_rewards=threshold_rewards,
        optional_threshold_rows=optional_threshold_rows,
        alms_table_scoring=alms_table_scoring,
        # DERIVED WHEN ABSENT rather than refused, because it is not a free choice: the space
        # sits directly above the last row of the track and nowhere else, so a config that does
        # not mention it is not under-specified.
        first_place_position=int(raw.get("first_place_position", max_position + 1)),
    )


def game_config_from_dict(
    *,
    board_raw: Mapping[str, Any],
    duties_raw: Mapping[str, Any],
    piety_raw: Mapping[str, Any],
    alms_raw: Mapping[str, Any],
    timing_raw: Mapping[str, Any],
    merchant_raw: Mapping[str, Any],
    ship_raw: Mapping[str, Any],
    buildings_raw: Mapping[str, Any],
    duty_tiles_raw: Mapping[str, Any] | None = None,
    tithe_counters_raw: Mapping[str, Any] | None = None,
) -> GameConfig:
    board = board_from_dict(board_raw)
    duties = duties_from_dict(duties_raw, board)
    piety = piety_from_dict(piety_raw)
    alms = alms_from_dict(alms_raw)
    timing = timing_from_dict(timing_raw)
    merchant = merchant_from_dict(merchant_raw)
    ship = ship_from_dict(ship_raw)
    buildings = buildings_from_dict(buildings_raw)
    duty_tiles_mapping = (
        {str(position): str(category) for position, category in duty_tiles_raw.items()}
        if duty_tiles_raw is not None
        else default_duty_tiles()
    )
    duty_tiles = duty_tiles_layout_from_mapping(
        duty_tiles_mapping,
        board_positions=board.positions,
    )
    tithe_counters = tithe_counters_from_dict(
        tithe_counters_raw,
        duty_tiles_mapping=duty_tiles_mapping,
        board_positions=board.positions,
    )
    return GameConfig(
        board=board,
        duties=duties,
        piety=piety,
        alms=alms,
        timing=timing,
        merchant=merchant,
        ship=ship,
        buildings=buildings,
        duty_tiles=duty_tiles,
        tithe_counters=tithe_counters,
    )


def timing_from_dict(raw: Mapping[str, Any]) -> TimingConfig:
    """Parse sandbox timing configuration."""
    return TimingConfig(
        players_per_round=int(raw["players_per_round"]),
        rounds_per_season=int(raw["rounds_per_season"]),
        max_rounds=int(raw["max_rounds"]),
    )


def merchant_from_dict(raw: Mapping[str, Any]) -> MerchantConfig:
    """Parse Merchant timing config, refusing the retired path fields."""
    for retired in ("path", "resource_by_duty"):
        if retired in raw:
            raise ValueError(
                f"Merchant config carries `{retired}`, which described the retired six-step "
                "path. The Merchant now rides the eight duty tiles clockwise and provides the "
                "tithe counter on the tile it occupies; remove the field."
            )

    return MerchantConfig(
        advance_at_round_end=bool(
            raw.get("advance_at_round_end", raw.get("advance_after_full_turn", True))
        ),
    )


def ship_from_dict(raw: Mapping[str, Any]) -> ShipConfig:
    """Parse the round marker's path for round-end sequencing."""
    return ShipConfig(
        path_length=int(raw["path_length"]),
        start_position=int(raw["start_position"]),
        advance_per_round=int(raw.get("advance_per_round", 1)),
    )


def buildings_from_dict(raw: Mapping[str, Any]) -> BuildingsConfig:
    """Parse building catalogue + player-board slot config."""
    return buildings_config_from_dict(raw)


def tithe_counters_from_dict(
    raw: Mapping[str, Any] | None,
    *,
    duty_tiles_mapping: Mapping[str, str],
    board_positions: tuple[str, ...],
) -> TitheCountersConfig:
    """Parse scenario/setup tithe counters with deterministic fallback defaults."""
    taxation_positions = [
        position_name
        for position_name, duty_category in duty_tiles_mapping.items()
        if duty_category == "taxation"
    ]
    if len(taxation_positions) != 1:
        raise ValueError("Duty tile layout must contain exactly one taxation position.")
    taxation_position = taxation_positions[0]

    if raw is not None and not isinstance(raw, Mapping):
        raise ValueError("tithe_counters must be an object mapping duty positions to resources.")

    counters: dict[str, str | None] = dict(_DEFAULT_TITHE_COUNTER_BY_POSITION)
    counters[taxation_position] = None

    provided = raw if raw is not None else {}
    for position_name, resource_value in provided.items():
        position = str(position_name)
        if position == "city":
            raise ValueError("city cannot have a tithe counter.")
        if position not in DUTY_POSITIONS:
            raise ValueError(
                "Unknown tithe counter duty position: "
                f"{position}. Allowed: {', '.join(DUTY_POSITIONS)}."
            )
        if resource_value is None:
            counters[position] = None
            continue
        resource = str(resource_value)
        if resource not in TITHE_COUNTER_RESOURCE_TYPES:
            raise ValueError(
                "Invalid tithe counter resource for "
                f"{position}: {resource}. Allowed: "
                f"{', '.join(TITHE_COUNTER_RESOURCE_TYPES)}."
            )
        counters[position] = resource

    if counters[taxation_position] is not None:
        raise ValueError(
            f"Taxation duty tile '{taxation_position}' cannot have a non-null tithe counter."
        )

    board_indices: list[int] = []
    for position_name in DUTY_POSITIONS:
        try:
            board_indices.append(board_positions.index(position_name))
        except ValueError as exc:
            raise ValueError(
                f"Duty position '{position_name}' missing from board positions."
            ) from exc

    ordered_counters = tuple(
        (position_name, counters[position_name]) for position_name in DUTY_POSITIONS
    )
    return TitheCountersConfig(
        counters_by_position=ordered_counters,
        board_indices_by_position=tuple(board_indices),
    )
