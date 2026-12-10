"""Guards for the duty value one offered turn would settle on."""

from __future__ import annotations

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction
from pilgrim.model.enums import EventType, TurnResolutionType
from pilgrim.rules.transition import apply_action, duty_value_for_action, legal_actions

_RESOLUTION_SCENARIOS = (
    "scenarios/allocation_all_special_occupied_001.json",
    "scenarios/build_roads_minority_cost_001.json",
    "scenarios/bank_active_construct_minority_substitution_001.json",
    "scenarios/clerical_devotion_chapel_001.json",
    "scenarios/bank_active_give_alms_hire_mill_market_wheat3_001.json",
    "scenarios/bank_active_ordination_full_substitution_001.json",
    "scenarios/bank_hire_market_construct_substitution_001.json",
    "scenarios/taxation_three_bonus_types_001.json",
    "scenarios/deep_round_eighteen_seed_seven_two_player_001.json",
)

# Every duty category, and each of the three strengths, including both minorities and the silver
# they cost.  Pinned so the sweep above cannot quietly stop reaching one of them.
_EXPECTED_COVERAGE = frozenset(
    {
        ("allocation", "majority", 2, 0),
        ("allocation", "parity", 1, 0),
        ("build_roads", "minority", 1, 1),
        ("build_roads", "parity", 1, 0),
        ("clerical", "majority", 2, 0),
        ("clerical", "parity", 1, 0),
        ("construct", "minority", 1, 1),
        ("give_alms", "majority", 2, 0),
        ("give_alms", "parity", 1, 0),
        ("ordination", "majority", 2, 0),
        ("produce", "majority", 2, 0),
        ("produce", "parity", 1, 0),
        ("taxation", "majority", 2, 0),
        ("taxation", "parity", 1, 0),
    }
)


def _offered_full_turns(path: str, *, with_tithes: bool = False):
    scenario = load_scenario(path)
    offered = tuple(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and (with_tithes or action.resolution is not TurnResolutionType.TITHE)
    )
    return scenario, offered


def _one_per_duty_and_resolution(
    actions: tuple[FullTurnAction, ...],
) -> tuple[FullTurnAction, ...]:
    chosen: dict[tuple[int, TurnResolutionType], FullTurnAction] = {}
    for action in actions:
        chosen.setdefault((action.selected_duty, action.resolution), action)
    return tuple(chosen.values())


def _unmodified_offers(
    scenario,
    *,
    resolution: TurnResolutionType,
    selected_duty: int,
) -> tuple[FullTurnAction, ...]:
    return tuple(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is resolution
        and action.selected_duty == selected_duty
        and action.taxation_majority_building_id is None
        and action.effective_acolyte_building_id is None
    )


def _recorded_duty_resolution(scenario, action: FullTurnAction) -> dict[str, object]:
    result = apply_action(scenario.state, action, scenario.config)
    event = next(
        event for event in result.events if event.event_type is EventType.DUTY_RESOLUTION
    )
    return dict(event.details)


def _read(scenario, action: FullTurnAction) -> tuple[int, str, str, int, int]:
    reading = duty_value_for_action(scenario.state, scenario.config, action)
    return (
        reading.duty_position,
        reading.duty_category,
        reading.strength.value,
        reading.duty_value,
        reading.silver_cost,
    )


def test_the_reading_says_what_resolution_itself_records() -> None:
    """The reading is resolution's own answer, obtained without applying anything.

    Resolution writes the strength, the duty value and the silver cost into the duty-resolution
    event it emits, so that event is the only authority worth checking against.  Comparing the
    two for every offered turn of these scenarios is what stops the explanation drifting into a
    second rules engine.
    """
    covered: set[tuple[str, str, int, int]] = set()
    checked = 0
    for path in _RESOLUTION_SCENARIOS:
        scenario, offered = _offered_full_turns(path)
        for action in _one_per_duty_and_resolution(offered):
            reading = _read(scenario, action)
            recorded = _recorded_duty_resolution(scenario, action)
            assert reading == (
                recorded["duty_position"],
                recorded["duty_category"],
                recorded["strength"],
                recorded["duty_value"],
                recorded["silver_cost"],
            ), f"{path} disagrees with resolution for {action.resolution.value}"
            covered.add((reading[1], reading[2], reading[3], reading[4]))
            checked += 1

    assert checked == 26
    assert covered == _EXPECTED_COVERAGE


def test_the_reading_follows_the_sow_and_not_the_tile() -> None:
    """Two offers for one tile, differing only in the sow, read different duty values.

    Strength is settled once the acolytes have landed, so no duty value belongs to a tile on its
    own.  Both offers below take Taxation at position 2 -- the player is already standing there
    -- and the one whose route drops another acolyte on it reads a majority while the one that
    passes it by reads a parity.
    """
    scenario, _ = _offered_full_turns(
        "scenarios/deep_round_eighteen_seed_seven_two_player_001.json"
    )
    offers = _unmodified_offers(
        scenario,
        resolution=TurnResolutionType.TAXATION,
        selected_duty=2,
    )
    sows_the_tile = next(
        action for action in offers if action.origin == 0 and action.route == (2,)
    )
    passes_it_by = next(
        action for action in offers if action.origin == 0 and action.route == (1,)
    )

    assert _read(scenario, sows_the_tile) == (2, "taxation", "majority", 2, 0)
    assert _read(scenario, passes_it_by) == (2, "taxation", "parity", 1, 0)


def test_the_customs_house_lifts_the_taxation_reading_to_a_majority() -> None:
    """Taxation asks the Customs House question, and the reading asks it the same way.

    The two offers are the same sow onto the same tile; only one of them spends the Customs
    House.  A reading that compared acolytes directly, as the other duties do, would call both a
    parity and tell the player they were owed one resource instead of two.
    """
    scenario, _ = _offered_full_turns(
        "scenarios/customs_house_active_taxation_majority_001.json"
    )
    taxation = tuple(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is TurnResolutionType.TAXATION
        and action.selected_duty == 1
    )
    with_house = next(
        action for action in taxation if action.taxation_majority_building_id == "customs_house"
    )
    without_house = next(
        action for action in taxation if action.taxation_majority_building_id is None
    )

    assert _read(scenario, with_house) == (1, "taxation", "majority", 2, 0)
    assert _read(scenario, without_house) == (1, "taxation", "parity", 1, 0)


def test_the_scriptorium_lifts_the_reading_to_a_majority() -> None:
    """The reading walks the pre-sowing modifiers, so a lent acolyte counts in the comparison.

    The Scriptorium makes one acolyte count twice where the player already stands.  Both offers
    sow the same route onto the same tile and differ only in spending it.
    """
    scenario, _ = _offered_full_turns(
        "scenarios/scriptorium_taxation_majority_other_tiles_001.json"
    )
    taxation = tuple(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
        and action.resolution is TurnResolutionType.TAXATION
        and action.selected_duty == 1
    )
    with_scriptorium = next(
        action for action in taxation if action.effective_acolyte_building_id == "scriptorium"
    )
    without_scriptorium = next(
        action for action in taxation if action.effective_acolyte_building_id is None
    )

    assert _read(scenario, with_scriptorium) == (1, "taxation", "majority", 2, 0)
    assert _read(scenario, without_scriptorium) == (1, "taxation", "parity", 1, 0)


def test_the_reading_walks_the_route_modifiers_resolution_walks() -> None:
    """Every offer in a scenario that hires both route modifiers reads what resolution records.

    A Kogge spoke and a Cloisters omission change where the acolytes land, and so change the
    comparison that follows them.  The walk is the one place that knows this, and these are the
    only offers in the corpus that exercise it, so all of them are read and then applied rather
    than a sample.
    """
    scenario, offered = _offered_full_turns("scenarios/kogge_cloisters_hire_both_market_001.json")
    spellings: set[tuple[str | None, str | None, bool]] = set()
    for action in offered:
        spellings.add(
            (
                action.sow_route_building_id,
                action.sow_route_secondary_building_id,
                action.sow_route_omitted_location is not None,
            )
        )
        recorded = _recorded_duty_resolution(scenario, action)
        assert _read(scenario, action) == (
            recorded["duty_position"],
            recorded["duty_category"],
            recorded["strength"],
            recorded["duty_value"],
            recorded["silver_cost"],
        ), f"{action.sow_route_building_id} route disagrees with resolution"

    assert len(offered) == 250
    assert spellings == {
        ("cloisters", None, True),
        ("kogge", "cloisters", True),
        ("kogge", None, False),
        (None, None, False),
    }


def test_a_minority_reading_carries_the_silver_it_costs() -> None:
    """A minority still earns a duty value of one, and the silver beside it is the price."""
    scenario, offered = _offered_full_turns("scenarios/build_roads_minority_cost_001.json")
    action = next(
        candidate
        for candidate in offered
        if candidate.resolution is TurnResolutionType.BUILD_ROADS_DEFERRED
    )

    assert _read(scenario, action) == (3, "build_roads", "minority", 1, 1)


def test_a_tithe_has_no_duty_value_to_read() -> None:
    """A tithe takes the counter drawn on the tile, and never consults a duty value.

    Resolution has no strength to settle on that path, so the reading refuses rather than
    inventing one -- the board asks for every offer it has narrowed to, tithes among them.
    """
    scenario, offered = _offered_full_turns(
        "scenarios/build_roads_minority_cost_001.json",
        with_tithes=True,
    )
    tithe = next(
        action for action in offered if action.resolution is TurnResolutionType.TITHE
    )

    with pytest.raises(ValueError, match="without settling a duty value"):
        duty_value_for_action(scenario.state, scenario.config, tithe)
