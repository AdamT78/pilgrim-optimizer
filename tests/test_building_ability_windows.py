"""The three windows of a turn, and the reasons that belong to a window rather than a position.

WHAT THIS FILE IS GUARDING. A play view shows the whole turn at once: what may be done at its
beginning, what a sow still being chosen allows, and what is left at its end. Two of those three
are not the current position, so they are built by constructing the hypothetical state for each
window and asking `turn_steps` what it offers there. That projection used to live in
`tools/play_server.py`, which meant the three reasons it produced could not be had without
running a server script -- and that the engine declared three enum members it never emitted.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import TurnPhase
from pilgrim.rules.buildings import (
    BUILDING_ABILITY_REASONS,
    PERMITTER_BUILDING_IDS,
    BuildingAbilityReason,
    building_ability_in_turn,
)
from pilgrim.rules.building_windows import (
    BUILDING_ABILITY_WINDOW_NAMES,
    building_ability_windows,
)

# One scenario per window reason, each found by surveying the corpus rather than assumed.
OFFERED_AT_START_ONLY = (
    "scenarios/bank_hire_market_construct_substitution_001.json",
    "dormitory",
)
OFFERED_AT_END_ONLY = ("scenarios/library_active_city_to_abbey_001.json", "library")
HELD_BY_THE_SOW = (
    "scenarios/allocation_chapter_house_move_between_special_activities_001.json",
    "chapter_house",
)
# A position where four permitters are live and carry no settled reason of their own, so the
# sow's exemption for them is observable rather than masked by NOT_LIVE.
OPEN_PERMITTERS = "scenarios/alms_season_end_fourth_season_game_end_001.json"
# And one with a donated building, so DONATED's membership of the settled set is observable.
# NOT A PERMITTER, DELIBERATELY. A donated Cloisters is exempt from the sow twice over -- once
# for being donated and once for being a permitter -- so it cannot show DONATED carrying its own
# weight in the settled set. A donated Well is only ever exempt for the one reason.
DONATED_IN_PLACE = ("scenarios/building_hire_donated_001.json", "well")


def _windows(scenario_path: str):
    scenario = load_scenario(scenario_path)
    return scenario, building_ability_windows(
        scenario.state, scenario.config, acting_player=scenario.state.active_player
    )


def _reason(windows, window_name: str, building_id: str):
    return next(
        ability.reason
        for ability in windows[window_name].abilities
        if ability.building_key == building_id
    )


def test_the_three_windows_come_back_named_and_in_the_order_a_turn_passes_them() -> None:
    """AND ONLY THE SOW OFFERS NO STEPS, which is what makes it the odd one: its content is a
    restriction on the other two rather than a list of its own.

    Falsify: return the windows in another order; mark the sow as offering steps; drop a window.
    """
    _scenario, windows = _windows(OFFERED_AT_END_ONLY[0])

    assert tuple(windows) == BUILDING_ABILITY_WINDOW_NAMES == ("beginning", "sow", "end")
    assert [name for name, window in windows.items() if not window.turn_steps_offered] == ["sow"]
    assert all(window.name == name for name, window in windows.items())
    # Every window describes the whole catalogue, so a page never has to ask what is missing.
    sizes = {len(window.abilities) for window in windows.values()}
    assert sizes == {len(_scenario.config.buildings.catalogue)}


def test_a_building_the_end_of_the_turn_offers_is_refused_at_its_beginning() -> None:
    """THE WINDOW REASON, AND THE DIRECTION IT POINTS. The building is open at the end, so at the
    beginning the answer is not "no" but "not yet" -- which is a different sentence for a player.

    Falsify: swap the two window reasons; report the plain position reason in both windows; mark
    it unusable at the end as well.
    """
    scenario_path, building_id = OFFERED_AT_END_ONLY
    _scenario, windows = _windows(scenario_path)

    assert _reason(windows, "end", building_id) is None, (
        "the scenario no longer offers this building at the end of the turn"
    )
    assert _reason(windows, "beginning", building_id) is (
        BuildingAbilityReason.END_OF_TURN_NOT_REACHED
    )


def test_a_building_the_beginning_offers_is_refused_once_the_turn_has_moved_on() -> None:
    """THE OTHER DIRECTION, so that swapping the pair cannot pass.

    Falsify: swap the two window reasons; use one reason for both windows.
    """
    scenario_path, building_id = OFFERED_AT_START_ONLY
    _scenario, windows = _windows(scenario_path)

    assert _reason(windows, "beginning", building_id) is None, (
        "the scenario no longer offers this building at the beginning of the turn"
    )
    assert _reason(windows, "end", building_id) is (
        BuildingAbilityReason.BEGINNING_OF_TURN_PASSED
    )


def test_a_sow_in_progress_holds_an_activation_shut() -> None:
    """Falsify: leave the sow window as the plain position; use a window reason for the sow."""
    scenario_path, building_id = HELD_BY_THE_SOW
    _scenario, windows = _windows(scenario_path)

    assert _reason(windows, "sow", building_id) is BuildingAbilityReason.MID_SOW
    assert building_id not in PERMITTER_BUILDING_IDS, (
        "this sample is a permitter, so it cannot show that the sow closes an activation"
    )


def test_the_sow_leaves_every_permitter_open() -> None:
    """A PERMITTER IS NOT AN ACTIVATION TO FIRE AT ONE INSTANT. Its effect is live across the
    whole turn, the sow included, where it can still alter an action's payment -- so the sow is
    not something it is interrupted by.

    Falsify: close everything during the sow; exempt only the route buildings.
    """
    scenario, windows = _windows(OPEN_PERMITTERS)

    settled = {
        BuildingAbilityReason.NOT_LIVE,
        BuildingAbilityReason.NOT_SELECTED,
        BuildingAbilityReason.DONATED,
    }
    # THE SAMPLE HAS TO BE CHOSEN, NOT ASSUMED. A permitter that is merely not live is already
    # exempt for that reason, so it cannot show this exemption doing anything. These are the
    # permitters this position leaves open.
    open_permitters = {
        building.id
        for building in scenario.config.buildings.catalogue
        if building.id in PERMITTER_BUILDING_IDS
        and building_ability_in_turn(
            scenario.state,
            scenario.config,
            acting_player=scenario.state.active_player,
            building_key=building.id,
        ).reason
        not in settled
    }
    assert len(open_permitters) >= 2, (
        "this position leaves too few permitters open to show the exemption working: %s"
        % sorted(open_permitters)
    )

    held = {
        ability.building_key
        for ability in windows["sow"].abilities
        if ability.reason is BuildingAbilityReason.MID_SOW
    }
    assert held, "nothing is held by this sow, so the exemption proves nothing"
    assert held.isdisjoint(open_permitters), (
        "a permitter was closed by a sow it remains in effect through: %s"
        % sorted(held & open_permitters)
    )


@pytest.mark.parametrize(
    "scenario_path",
    [OFFERED_AT_END_ONLY[0], HELD_BY_THE_SOW[0], DONATED_IN_PLACE[0]],
)
def test_a_reason_the_position_already_settled_survives_every_window(scenario_path: str) -> None:
    """A SETTLED ANSWER MUST NOT BE OVERWRITTEN BY A WEAKER ONE. A building that is not live, not
    selected or donated is unavailable in every window for that same reason. Saying MID_SOW over
    the top of it would tell a player to wait for something that is never coming.

    Falsify: apply MID_SOW to every source; drop one member from the position-reason set.
    """
    scenario, windows = _windows(scenario_path)
    settled = {
        BuildingAbilityReason.NOT_LIVE,
        BuildingAbilityReason.NOT_SELECTED,
        BuildingAbilityReason.DONATED,
    }
    positions = {
        building.id: building_ability_in_turn(
            scenario.state,
            scenario.config,
            acting_player=scenario.state.active_player,
            building_key=building.id,
        ).reason
        for building in scenario.config.buildings.catalogue
    }
    assert settled & set(positions.values()), "no settled reason here, so this proves nothing"
    if scenario_path == DONATED_IN_PLACE[0]:
        assert positions[DONATED_IN_PLACE[1]] is BuildingAbilityReason.DONATED, (
            "the donated sample is no longer donated, so DONATED's place in the settled set "
            "is not being tested by anything"
        )

    for building_id, reason in positions.items():
        if reason in settled:
            assert _reason(windows, "sow", building_id) is reason, (
                f"{building_id} was {reason} in the position and the sow window replaced it"
            )


def test_the_windows_differ_only_in_whether_the_resolution_is_committed() -> None:
    """THE PROJECTION IS ONE FLAG WIDE, AND THAT IS THE POINT. The beginning and the end of a
    turn are the same position with `resolution_committed` false and true, so the enumerator --
    not this module -- decides what each window offers.

    Falsify: build the window states by changing the phase; change anything else about the state.
    """
    scenario = load_scenario(OFFERED_AT_END_ONLY[0])
    from pilgrim.rules.building_windows import _state_for_window

    beginning = _state_for_window(scenario.state, "beginning")
    end = _state_for_window(scenario.state, "end")

    assert beginning.turn_progress.resolution_committed is False
    assert end.turn_progress.resolution_committed is True
    assert beginning == replace(
        end,
        turn_progress=replace(end.turn_progress, resolution_committed=False),
    )
    assert beginning.phase == end.phase == scenario.state.phase

    # AND THE PHASE IS CHECKED FROM A STATE THAT IS NOT IN THE DEFAULT ONE. Every scenario file
    # in the corpus loads in SOW, so a projection that quietly set the phase to SOW would be
    # invisible to any sample taken from disk. This builds the one position the corpus cannot
    # supply and insists the phase travels through untouched.
    elsewhere = replace(scenario.state, phase=TurnPhase.DUTY)
    assert scenario.state.phase is not TurnPhase.DUTY, (
        "scenarios now load in DUTY, so this check no longer leaves the default behind"
    )
    for window_name in ("beginning", "end"):
        assert _state_for_window(elsewhere, window_name).phase is TurnPhase.DUTY, (
            "the window projection changed the turn phase, which is not its to change"
        )


def test_the_engine_now_emits_every_reason_it_declares() -> None:
    """THE CLAIM THIS WHOLE MOVE WAS FOR, CHECKED RATHER THAN ASSERTED IN A COMMENT.

    `BuildingAbilityReason` declares ten members. Before the move, five of them were produced
    only inside `tools/play_server.py`, so the enum was a promise the engine did not keep and a
    board could not rely on. This gathers what the engine alone produces, across the corpus
    positions that exercise each one, and insists nothing is left declared-but-never-emitted.

    Falsify: delete a branch that produces one reason; add an enum member nothing emits.
    """
    scenarios = (
        OFFERED_AT_END_ONLY[0],
        OFFERED_AT_START_ONLY[0],
        HELD_BY_THE_SOW[0],
        "scenarios/kogge_active_city_to_west_001.json",
        "scenarios/guild_active_move_merchant_001.json",
        "scenarios/cloisters_donated_no_modifier_001.json",
        "scenarios/cloisters_insufficient_resource_no_hire_001.json",
        "scenarios/cloisters_merchant_none_no_hire_001.json",
        "scenarios/cloisters_not_live_no_modifier_001.json",
        # A permitter used through a step, which is the only way to see the tenth reason.
        "scenarios/wagon_yard_active_free_hire_market_bank_ordination_001.json",
        "scenarios/scriptorium_hire_opponent_majority_selected_duty_001.json",
    )
    from pilgrim.rules.transition import apply_turn_step, turn_steps

    emitted: set[BuildingAbilityReason] = set()
    for scenario_path in scenarios:
        scenario = load_scenario(scenario_path)
        # EVERY available step, not just the first: the two spent reasons appear only after the
        # step that spends the building, and which step that is differs by scenario.
        states = [scenario.state] + [
            apply_turn_step(scenario.state, scenario.config, step)
            for step in turn_steps(scenario.state, scenario.config)
        ]
        for state in states:
            windows = building_ability_windows(
                state, scenario.config, acting_player=state.active_player
            )
            for window in windows.values():
                emitted.update(
                    ability.reason for ability in window.abilities if ability.reason
                )

    missing = BUILDING_ABILITY_REASONS - emitted
    assert not missing, (
        "the engine still declares reasons it never produces, which is what this move was for: %s"
        % sorted(reason.name for reason in missing)
    )
