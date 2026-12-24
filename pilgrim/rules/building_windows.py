"""Building availability projected onto the three windows of a turn.

WHY THIS IS A SEPARATE QUESTION FROM `building_ability_in_turn`, AND A SEPARATE MODULE.
That function answers for the position as it stands. A play view has to show all three windows
of a turn at once -- what may be done at the beginning, what the sow allows while it is still
being chosen, and what is left at the end -- and two of those are not the current position. The
answer is built by constructing the hypothetical state for each window and asking the engine's
own step enumerator what it offers there, which is a projection rather than a reading.

AND THE SOW IS THE REASON A PAGE CANNOT DO THIS FOR ITSELF. A sow is held in browser preview
state until Confirm, so its availability has to travel alongside the other two windows; a page
that inferred the restriction from its local cursor would be holding a second copy of a turn
rule. This module exists so that the copy is the engine's.

IT LIVES BESIDE `buildings.py` RATHER THAN INSIDE IT because the projection needs `turn_steps`,
and `transition.py` imports `buildings.py`. Putting it there would close the cycle.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from pilgrim.model.config import GameConfig
from pilgrim.model.enums import PlayerId
from pilgrim.model.state import GameState
from pilgrim.rules.buildings import (
    PERMITTER_BUILDING_IDS,
    BuildingAbilityReason,
    BuildingAbilitySource,
    building_ability_in_turn,
)
from pilgrim.rules.transition import turn_steps

# The windows, in the order a turn passes through them.
BUILDING_ABILITY_WINDOW_NAMES: tuple[str, str, str] = ("beginning", "sow", "end")

# A reason already settled by the position does not become a window reason. A building that is
# not live, not selected, or donated is unavailable in every window for the same reason, and
# saying MID_SOW over the top of that would replace the true answer with a weaker one.
_POSITION_REASONS: frozenset[BuildingAbilityReason] = frozenset(
    {
        BuildingAbilityReason.NOT_LIVE,
        BuildingAbilityReason.NOT_SELECTED,
        BuildingAbilityReason.DONATED,
    }
)

_WINDOW_REASONS: dict[str, BuildingAbilityReason] = {
    "beginning": BuildingAbilityReason.END_OF_TURN_NOT_REACHED,
    "end": BuildingAbilityReason.BEGINNING_OF_TURN_PASSED,
}

_OPPOSITE_WINDOW: dict[str, str] = {"beginning": "end", "end": "beginning"}


@dataclass(frozen=True, slots=True)
class BuildingAbilityWindow:
    """What one named window of a turn offers, and whether it offers turn steps at all."""

    name: str
    turn_steps_offered: bool
    abilities: tuple[BuildingAbilitySource, ...]


def _sow_window(
    sources: tuple[BuildingAbilitySource, ...],
) -> tuple[BuildingAbilitySource, ...]:
    """Close the activations a sow in progress holds shut, and leave the permissions open.

    A PERMITTER IS NOT AN ACTIVATION TO FIRE AT ONE INSTANT. Its effect is already live across
    the whole turn, the sow included, where it can still alter an action's payment -- so it is
    not something the sow interrupts.
    """
    return tuple(
        source
        if source.reason in _POSITION_REASONS or source.building_key in PERMITTER_BUILDING_IDS
        else replace(source, usable=False, reason=BuildingAbilityReason.MID_SOW)
        for source in sources
    )


def _state_for_window(state: GameState, window_name: str) -> GameState:
    """The hypothetical state whose turn steps are the ones this window offers."""
    return replace(
        state,
        turn_progress=replace(
            state.turn_progress,
            resolution_committed=window_name == "end",
        ),
    )


def building_ability_windows(
    state: GameState,
    config: GameConfig,
    *,
    acting_player: PlayerId,
) -> dict[str, BuildingAbilityWindow]:
    """Project every building's availability onto the beginning, the sow, and the end of a turn.

    The step windows are answered by `turn_steps` on the hypothetical state for each window, so
    the authority for "may this be done now" stays the enumerator that will actually be asked to
    do it. Where a window offers a building the position lookup could not price -- some step
    enumerators know a free activation -- the enumerated step wins for that window.
    """
    sources = tuple(
        building_ability_in_turn(
            state,
            config,
            acting_player=acting_player,
            building_key=building.id,
        )
        for building in config.buildings.catalogue
    )

    offered = {
        # WHICH BUILDINGS A WINDOW OFFERS, and not every step it offers. Since a crossed Alms row
        # became the player's to decline, `turn_steps` can answer with a step that is not about a
        # building at all -- it is the Alms table asking a question -- so the buildings are picked
        # out by having an id rather than by assuming every step carries one.
        window_name: {
            step.building_id
            for step in turn_steps(_state_for_window(state, window_name), config)
            if hasattr(step, "building_id")
        }
        for window_name in _WINDOW_REASONS
    }

    def entries(window_name: str) -> tuple[BuildingAbilitySource, ...]:
        projected = []
        for source in sources:
            if source.building_key in offered[window_name]:
                projected.append(replace(source, usable=True, reason=None))
            elif source.building_key in offered[_OPPOSITE_WINDOW[window_name]]:
                projected.append(
                    replace(
                        source,
                        usable=False,
                        reason=_WINDOW_REASONS[window_name],
                    )
                )
            else:
                projected.append(source)
        return tuple(projected)

    return {
        "beginning": BuildingAbilityWindow(
            name="beginning", turn_steps_offered=True, abilities=entries("beginning")
        ),
        # THE SOW OFFERS NO TURN STEPS OF ITS OWN, which is why it is not enumerated: it is the
        # one window whose content is a restriction on the others rather than a list.
        "sow": BuildingAbilityWindow(
            name="sow", turn_steps_offered=False, abilities=_sow_window(sources)
        ),
        "end": BuildingAbilityWindow(
            name="end", turn_steps_offered=True, abilities=entries("end")
        ),
    }
