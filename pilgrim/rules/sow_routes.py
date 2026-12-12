"""Pure helper utilities for sow-route generation and modifier validation."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Iterable

from pilgrim.model.config import BoardConfig
from pilgrim.rules.mancala import generate_routes


@dataclass(frozen=True, slots=True)
class SowRouteVariant:
    """One deterministic sow-route variant with optional omitted placement."""

    route: tuple[int, ...]
    omitted_location: int | None = None


def normal_sow_routes(
    *,
    origin: int,
    picked_up: int,
    board: BoardConfig,
) -> tuple[tuple[int, ...], ...]:
    """Return normal non-modified sow routes for one origin."""
    if picked_up <= 0:
        return ()
    return tuple(generate_routes(origin, picked_up, board))


@lru_cache(maxsize=32)
def _board_with_kogge_city_spokes(board: BoardConfig) -> BoardConfig:
    """Board graph with Kogge's City-spoke reversals applied.

    Kogge is a graph modifier, not a route-shape exception: while active, City spokes are passable
    both ways. Only those spokes change; ring direction stays as-is.
    """
    city = board.index_for_name("city")
    north = board.index_for_name("north")
    east = board.index_for_name("east")
    south = board.index_for_name("south")
    west = board.index_for_name("west")

    edges = [tuple(neighbors) for neighbors in board.edges]

    def add_edge(origin: int, destination: int) -> None:
        if destination in edges[origin]:
            return
        edges[origin] = (*edges[origin], destination)

    add_edge(city, east)
    add_edge(city, west)
    add_edge(north, city)
    add_edge(south, city)

    return BoardConfig(positions=board.positions, edges=tuple(edges))


def kogge_sow_routes(
    *,
    origin: int,
    picked_up: int,
    board: BoardConfig,
) -> tuple[tuple[int, ...], ...]:
    """Return Kogge-enabled routes for one origin on the Kogge-augmented graph."""
    if picked_up <= 0:
        return ()
    return tuple(generate_routes(origin, picked_up, _board_with_kogge_city_spokes(board)))


def cloisters_candidate_placements(
    *,
    origin: int,
    picked_up: int,
    board: BoardConfig,
) -> tuple[tuple[int, ...], ...]:
    """Return Cloisters candidate placement routes of length N+1."""
    if picked_up <= 0:
        return ()
    return tuple(generate_routes(origin, picked_up + 1, board))


def cloisters_candidate_omissions(
    *,
    origin: int,
    candidate_placements: tuple[int, ...],
) -> tuple[tuple[int, int], ...]:
    """Return omission candidates as (index, location)."""
    omissions: list[tuple[int, int]] = []
    for omitted_index, omitted_location in enumerate(candidate_placements):
        omissions.append((omitted_index, omitted_location))
    return tuple(omissions)


def valid_cloisters_omissions(
    *,
    origin: int,
    candidate_placements: tuple[int, ...],
    board: BoardConfig,
) -> tuple[tuple[int, int], ...]:
    """Return valid Cloisters omissions constrained to City or non-city Duty tiles."""
    allowed_locations = _allowed_cloisters_omission_locations(board)
    return tuple(
        (omitted_index, omitted_location)
        for omitted_index, omitted_location in cloisters_candidate_omissions(
            origin=origin,
            candidate_placements=candidate_placements,
        )
        if omitted_location in allowed_locations
    )


def cloisters_actual_placements_after_omission(
    candidate_placements: tuple[int, ...],
    *,
    omitted_index: int,
) -> tuple[int, ...]:
    """Return actual placements after omitting one candidate index."""
    if omitted_index < 0 or omitted_index >= len(candidate_placements):
        raise ValueError("Cloisters omitted index is out of bounds.")
    return (
        *candidate_placements[:omitted_index],
        *candidate_placements[omitted_index + 1 :],
    )


def selected_duty_is_actual_placement(
    actual_placements: tuple[int, ...],
    *,
    selected_duty: int,
) -> bool:
    """Return whether selected duty appears in actual placements."""
    return any(position == selected_duty for position in actual_placements)


def route_variant_key(variant: SowRouteVariant) -> tuple[tuple[int, ...], int | None]:
    """Return deterministic key for route-variant deduplication.

    THE PLACEMENTS AND NOT THEIR ORDER. Sowing drops one acolyte at each step, so a route is a
    walk but its OUTCOME is the multiset it visits: `0->1` and `1->0` leave the board in the same
    state, and both were offered. Nothing in the rules reads the order -- `sow_vector_from_route`
    increments each position and the only other reader is the line in the log.

    SO THE SECOND SPELLING WAS NOT A SECOND TURN. The whole corpus held 962 pairs of offers that
    differed in nothing else, and the 3-player position of finding 7 held 72,517 of 108,626. A
    board cannot ask which spelling a player meant, because there is nothing to ask about.

    WHAT IS STILL ASKED IS THE WALK, and it is not lost by keeping one spelling: `walks_reaching`
    returns every walk that ends in the surviving one, so a player clicking the tiles in the
    other order still arrives at an offer. See
    `docs/architecture/board_engine_seam_review_and_plan.md`, finding 6 and step 3.
    """
    return (tuple(sorted(variant.route)), variant.omitted_location)


def one_spelling_per_outcome(routes: Iterable[tuple[int, ...]]) -> tuple[tuple[int, ...], ...]:
    """One walk per set of placements, first seen kept.

    FOR THE WALKS THAT ARE OFFERED AS THEY STAND, which is the Kogge-only sow: the kept route is
    the walk itself, so there is no variant to dedupe and this does it. A plain sow needs none --
    on this board a plain sow's placements determine its order, which is why the committed corpus
    shows second spellings only under the Cloisters.

    NOT FOR THE CANDIDATE PLACEMENTS A WHEEL IS DRAWN FROM. `kogge_cloisters_candidate_placements`
    asks `kogge_sow_routes` for walks a player may click, and every one of those must stay: it is
    the OFFER that keeps one spelling, never the gesture.
    """
    kept: dict[tuple[int, ...], tuple[int, ...]] = {}
    for route in routes:
        kept.setdefault(tuple(sorted(route)), route)
    return tuple(kept.values())


def dedupe_sow_route_variants(
    variants: Iterable[SowRouteVariant],
) -> tuple[SowRouteVariant, ...]:
    """Dedupe equivalent route variants while preserving first-seen order."""
    deduped: dict[tuple[tuple[int, ...], int | None], SowRouteVariant] = {}
    for variant in variants:
        key = route_variant_key(variant)
        if key in deduped:
            continue
        deduped[key] = variant
    return tuple(deduped.values())


def cloisters_route_variants(
    *,
    origin: int,
    picked_up: int,
    board: BoardConfig,
) -> tuple[SowRouteVariant, ...]:
    """Return Cloisters actual routes with one omitted placement, deduped."""
    if picked_up <= 0:
        return ()
    variants: list[SowRouteVariant] = []
    for candidate_route in cloisters_candidate_placements(
        origin=origin,
        picked_up=picked_up,
        board=board,
    ):
        for omitted_index, omitted_location in cloisters_candidate_omissions(
            origin=origin,
            candidate_placements=candidate_route,
        ):
            variants.append(
                SowRouteVariant(
                    route=cloisters_actual_placements_after_omission(
                        candidate_route,
                        omitted_index=omitted_index,
                    ),
                    omitted_location=omitted_location,
                )
            )
    return dedupe_sow_route_variants(variants)


def kogge_cloisters_candidate_placements(
    *,
    origin: int,
    picked_up: int,
    board: BoardConfig,
) -> tuple[tuple[int, ...], ...]:
    """Return Kogge-enabled candidate placements of length N+1 for Cloisters omission."""
    if picked_up <= 0:
        return ()
    return kogge_sow_routes(
        origin=origin,
        picked_up=picked_up + 1,
        board=board,
    )


def combined_kogge_cloisters_route_variants(
    *,
    origin: int,
    picked_up: int,
    board: BoardConfig,
) -> tuple[SowRouteVariant, ...]:
    """Return combined Kogge+Cloisters actual routes with one omitted placement."""
    if picked_up <= 0:
        return ()
    allowed_locations = _allowed_cloisters_omission_locations(board)
    variants: list[SowRouteVariant] = []
    for candidate_route in kogge_cloisters_candidate_placements(
        origin=origin,
        picked_up=picked_up,
        board=board,
    ):
        for omitted_index, omitted_location in enumerate(candidate_route):
            if omitted_location not in allowed_locations:
                continue
            variants.append(
                SowRouteVariant(
                    route=cloisters_actual_placements_after_omission(
                        candidate_route,
                        omitted_index=omitted_index,
                    ),
                    omitted_location=omitted_location,
                )
            )
    return dedupe_sow_route_variants(variants)


def sow_vector_from_route(
    vector: tuple[int, ...],
    *,
    origin: int,
    route: tuple[int, ...],
) -> tuple[int, ...]:
    """Apply deterministic sowing by directly placing along one route."""
    if origin < 0 or origin >= len(vector):
        raise ValueError(f"Invalid source position: {origin}")
    picked_up = vector[origin]
    if picked_up <= 0:
        raise ValueError("Sowing source must contain at least one acolyte.")
    if len(route) != picked_up:
        raise ValueError("Route length must equal number of picked-up acolytes.")

    updated = list(vector)
    updated[origin] = 0
    for position in route:
        if position < 0 or position >= len(vector):
            raise ValueError(f"Invalid route position: {position}")
        updated[position] += 1
    return tuple(updated)


def walks_reaching(
    *,
    origin: int,
    route: tuple[int, ...],
    omitted_location: int | None,
    board: BoardConfig,
    with_kogge: bool = False,
) -> tuple[tuple[int, ...], ...]:
    """Every walk a player could take that ends in this offer's placements.

    THE OFFER KEEPS ONE SPELLING AND THE PLAYER KEEPS EVERY WALK. `route_variant_key` collapses
    the orders of one set of placements into a single offer; a wheel asks for the walk a tile at
    a time, so it has to be able to go from that one offer back to every walk that lands there.
    This is that direction, and it is the engine's answer rather than the page's: a board working
    out which walks reach an offer would be a second opinion about where a sow may go.

    A WALK IS ONE PLACEMENT LONGER THAN THE ROUTE UNDER THE CLOISTERS, because the player walks
    over a tile and gives it up. Without the Cloisters the walk IS the route, and the only
    question is which orders of it the board graph allows.

    The returned walks are placements and do not include `origin`.
    """
    wanted = tuple(sorted(route))
    if omitted_location is None:
        every = (
            kogge_sow_routes(origin=origin, picked_up=len(route), board=board)
            if with_kogge
            else normal_sow_routes(origin=origin, picked_up=len(route), board=board)
        )
        return tuple(walk for walk in every if tuple(sorted(walk)) == wanted)

    candidates = (
        kogge_cloisters_candidate_placements if with_kogge else cloisters_candidate_placements
    )
    found: list[tuple[int, ...]] = []
    for placements in candidates(origin=origin, picked_up=len(route), board=board):
        for omitted_index, location in valid_cloisters_omissions(
            origin=origin, candidate_placements=placements, board=board
        ):
            if location != omitted_location:
                continue
            kept = cloisters_actual_placements_after_omission(
                placements, omitted_index=omitted_index
            )
            if tuple(sorted(kept)) == wanted and placements not in found:
                found.append(placements)
    return tuple(found)


def sow_vector_with_optional_city_kogge(
    vector: tuple[int, ...],
    *,
    origin: int,
    route: tuple[int, ...],
    board: BoardConfig,
    allows_kogge_city_spokes: bool,
    cloisters_omitted_location: int | None = None,
    cloisters_with_kogge: bool = False,
) -> tuple[int, ...]:
    """Apply sowing while validating optional Kogge or Cloisters route semantics."""
    sowed_vector = sow_vector_from_route(
        vector,
        origin=origin,
        route=route,
    )
    picked_up = vector[origin]

    if cloisters_omitted_location is not None:
        if cloisters_with_kogge:
            if not is_legal_route_with_kogge_and_cloisters_skip(
                origin=origin,
                route=route,
                board=board,
                omitted_location=cloisters_omitted_location,
            ):
                raise ValueError("Route is not legal for combined Kogge+Cloisters modifier.")
        elif allows_kogge_city_spokes and route_requires_kogge(
            origin=origin,
            route=route,
            board=board,
        ):
            if not is_legal_route_with_kogge_and_cloisters_skip(
                origin=origin,
                route=route,
                board=board,
                omitted_location=cloisters_omitted_location,
            ):
                raise ValueError("Route is not legal for combined Kogge+Cloisters modifier.")
        elif not is_legal_route_with_cloisters_skip(
            origin=origin,
            route=route,
            board=board,
            omitted_location=cloisters_omitted_location,
        ):
            raise ValueError("Route is not legal for Cloisters skip-route modifier.")
        return sowed_vector

    if not is_legal_route_with_optional_city_kogge(
        origin,
        route,
        board=board,
        allows_kogge_city_spokes=allows_kogge_city_spokes,
    ):
        raise ValueError("Route is not legal for the board graph.")

    if len(route) != picked_up:
        raise ValueError("Route length must equal number of picked-up acolytes.")
    return sowed_vector


def is_legal_route_with_optional_city_kogge(
    origin: int,
    route: tuple[int, ...],
    *,
    board: BoardConfig,
    allows_kogge_city_spokes: bool,
) -> bool:
    """Validate route connectivity with optional Kogge-reversed City spokes."""
    route_board = _board_with_kogge_city_spokes(board) if allows_kogge_city_spokes else board
    current = origin
    for next_position in route:
        if next_position not in route_board.neighbors(current):
            return False
        current = next_position
    return True


def is_legal_route_with_cloisters_skip(
    *,
    origin: int,
    route: tuple[int, ...],
    board: BoardConfig,
    omitted_location: int,
) -> bool:
    """Validate that one omitted location can yield the provided actual route."""
    if omitted_location not in _allowed_cloisters_omission_locations(board):
        return False

    candidate_length = len(route) + 1
    for candidate_route in generate_routes(origin, candidate_length, board):
        for omitted_index, candidate_location in valid_cloisters_omissions(
            origin=origin,
            candidate_placements=candidate_route,
            board=board,
        ):
            if candidate_location != omitted_location:
                continue
            actual_route = cloisters_actual_placements_after_omission(
                candidate_route,
                omitted_index=omitted_index,
            )
            if actual_route == route:
                return True
    return False


def is_legal_route_with_kogge_and_cloisters_skip(
    *,
    origin: int,
    route: tuple[int, ...],
    board: BoardConfig,
    omitted_location: int,
) -> bool:
    """Validate combined Kogge+Cloisters candidate route with one Cloisters omission."""
    if omitted_location not in _allowed_cloisters_omission_locations(board):
        return False

    for candidate_route in kogge_cloisters_candidate_placements(
        origin=origin,
        picked_up=len(route),
        board=board,
    ):
        for omitted_index, candidate_location in valid_cloisters_omissions(
            origin=origin,
            candidate_placements=candidate_route,
            board=board,
        ):
            if candidate_location != omitted_location:
                continue
            actual_route = cloisters_actual_placements_after_omission(
                candidate_route,
                omitted_index=omitted_index,
            )
            if actual_route == route:
                return True
    return False


def route_requires_kogge(
    *,
    origin: int,
    route: tuple[int, ...],
    board: BoardConfig,
) -> bool:
    """Return whether route requires Kogge's reversed City spokes."""
    if not route:
        return False
    if is_legal_route_with_optional_city_kogge(
        origin,
        route,
        board=board,
        allows_kogge_city_spokes=False,
    ):
        return False
    return is_legal_route_with_optional_city_kogge(
        origin,
        route,
        board=board,
        allows_kogge_city_spokes=True,
    )


def _allowed_cloisters_omission_locations(board: BoardConfig) -> frozenset[int]:
    return frozenset(
        (
            board.index_for_name("city"),
            board.index_for_name("north"),
            board.index_for_name("north_east"),
            board.index_for_name("east"),
            board.index_for_name("south_east"),
            board.index_for_name("south"),
            board.index_for_name("south_west"),
            board.index_for_name("west"),
            board.index_for_name("north_west"),
        )
    )


__all__ = [
    "SowRouteVariant",
    "cloisters_actual_placements_after_omission",
    "cloisters_candidate_omissions",
    "cloisters_candidate_placements",
    "cloisters_route_variants",
    "combined_kogge_cloisters_route_variants",
    "dedupe_sow_route_variants",
    "is_legal_route_with_kogge_and_cloisters_skip",
    "is_legal_route_with_cloisters_skip",
    "is_legal_route_with_optional_city_kogge",
    "kogge_cloisters_candidate_placements",
    "kogge_sow_routes",
    "normal_sow_routes",
    "route_requires_kogge",
    "route_variant_key",
    "selected_duty_is_actual_placement",
    "sow_vector_from_route",
    "sow_vector_with_optional_city_kogge",
    "valid_cloisters_omissions",
]
