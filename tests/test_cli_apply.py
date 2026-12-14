import json
from pathlib import Path

from pilgrim.cli import main
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import action_summary
from pilgrim.model.enums import TurnResolutionType
from pilgrim.rules.transition import legal_actions
from pilgrim.setup.generator import generate_setup_scenario


def _generated_sow_state_with_start_player_unknown(tmp_path: Path) -> Path:
    generated = generate_setup_scenario(player_count=2, seed=99)
    root = Path.cwd().resolve()
    for field in (
        "board_file",
        "duties_file",
        "piety_file",
        "alms_file",
        "timing_file",
        "merchant_file",
        "ship_file",
        "buildings_file",
    ):
        generated[field] = str((root / str(generated[field])).resolve())  # type: ignore[index]
    initial_state = generated["initial_state"]  # type: ignore[index]
    initial_state["phase"] = "sow"
    initial_state["active_player"] = "player_one"
    initial_state["start_player_id"] = None
    initial_state["setup"] = {
        "setup_sow_required": False,
        "setup_sow_complete": True,
        "setup_sow_completed_by": [],
    }
    path = tmp_path / "start_player_unknown.json"
    path.write_text(json.dumps(generated, indent=2) + "\n", encoding="utf-8")
    return path


def test_cli_apply_selects_action_by_one_based_index(capsys) -> None:
    scenario = load_scenario("scenarios/alms_sandbox_001.json")
    first_action = legal_actions(scenario.state, scenario.config)[0]
    first_action_summary = action_summary(first_action, scenario.config)

    exit_code = main(
        [
            "apply",
            "scenarios/alms_sandbox_001.json",
            "--action-index",
            "1",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Apply result for scenario 'alms_sandbox_001'" in output
    assert "Selected action 1:" in output
    assert first_action_summary in output
    assert "State updated successfully." in output
    assert "Next active player: player_one" in output


def test_cli_apply_invalid_action_index_returns_clear_error(capsys) -> None:
    scenario = load_scenario("scenarios/alms_sandbox_001.json")
    action_count = len(legal_actions(scenario.state, scenario.config))
    exit_code = main(
        [
            "apply",
            "scenarios/alms_sandbox_001.json",
            "--action-index",
            "99",
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 2
    assert f"Invalid action index 99. Scenario has {action_count} legal actions." in captured.err


def test_cli_apply_zero_index_is_invalid_for_one_based_indexing(capsys) -> None:
    scenario = load_scenario("scenarios/alms_sandbox_001.json")
    action_count = len(legal_actions(scenario.state, scenario.config))
    exit_code = main(
        [
            "apply",
            "scenarios/alms_sandbox_001.json",
            "--action-index",
            "0",
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 2
    assert f"Invalid action index 0. Scenario has {action_count} legal actions." in captured.err


def test_cli_apply_verbose_says_when_start_player_is_not_chosen_yet(
    tmp_path: Path,
    capsys,
) -> None:
    path = _generated_sow_state_with_start_player_unknown(tmp_path)
    exit_code = main(["apply", str(path), "--action-index", "1", "--verbose"])
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "State after action:" in output
    assert "Start player: not chosen yet" in output


def test_cli_apply_verbose_names_start_player_when_set(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/alms_sandbox_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Start player: player_one" in output


def test_cli_apply_verbose_can_show_alms_events(capsys) -> None:
    scenario = load_scenario("scenarios/alms_sandbox_001.json")
    actions = legal_actions(scenario.state, scenario.config)
    give_alms_index = next(
        index
        for index, action in enumerate(actions, start=1)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    )

    exit_code = main(
        [
            "apply",
            "scenarios/alms_sandbox_001.json",
            "--action-index",
            str(give_alms_index),
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Apply result for scenario 'alms_sandbox_001'" in output
    assert f"Selected action {give_alms_index}:" in output
    assert "action: give_alms_paid" in output
    assert "Events:" in output
    assert "ALMS_PAYMENT:" in output
    assert "ALMS_PROGRESS:" in output
    assert "MERCHANT_ADVANCE:" not in output
    assert "SHIP_ADVANCE:" not in output
    assert "State after action:" in output
    assert "Timing:" in output
    assert "Absolute turn:" in output
    assert "Round:" in output
    assert "Season:" in output
    assert "Turn in round:" in output
    assert "Start player:" in output
    assert "Game over:" in output
    assert "Ship:" in output
    # AND WHERE THE SITES FALL, WHICH IS THE DEAL'S AND NOT THE SHIP PATH'S. Two lines here read
    # six positions named on the marker's path as the pilgrimage sites, against the four a dealt
    # game has, and said "At pilgrimage site: true" at rounds no season ever scored at.
    assert "Pilgrimage site rounds:" in output
    assert "At pilgrimage site:" not in output
    assert "Merchant:" in output
    assert "Dummy acolytes:" in output
    assert "Position:" in output
    assert "Resource:" in output
    assert "Root-player evaluation after action:" in output
    assert "Root-player evaluation breakdown:" not in output
    assert "Total sandbox evaluation:" in output


def test_cli_apply_round_end_pilgrimage_scenario_waits_for_end_turn(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/alms_season_end_unique_leader_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "DUTY_RESOLUTION:" in output
    assert "DUMMY_ACOLYTE_MOVE:" not in output
    assert "INVARIANT_CHECK:" in output
    assert "passed for all players" in output
    assert "player_one=2" in output
    assert "player_two=2" in output
    for deferred in (
        "ROUND_ADVANCE:",
        "ALMS_SEASON_END:",
        "ALMS_SEASON_REWARD:",
        "ALMS_RESET:",
        "MERCHANT_ADVANCE:",
        "CONFESSION_BOX_PHASE:",
        "TURN_ADVANCE:",
    ):
        assert deferred not in output
    assert "Next active player: player_two" in output
    assert "Resource: none" in output


def test_cli_apply_dummy_season_move_scenario_no_longer_shows_dummy_events(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/dummy_season_move_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Apply result for scenario 'dummy_season_move_001'" in output
    assert "DUMMY_ACOLYTE_MOVE:" not in output


def test_cli_apply_game_end_scenario_opens_end_turn_window(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/game_end_nw_site_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Apply result for scenario 'game_end_nw_site_001'" in output
    assert "GAME_END:" not in output
    assert "SHIP_ADVANCE:" not in output
    assert "ALMS_SEASON_REWARD:" not in output
    assert "ALMS_RESET:" not in output
    assert "DUMMY_ACOLYTE_MOVE:" not in output
    assert "MERCHANT_ADVANCE:" not in output
    assert "TURN_ADVANCE:" not in output
    assert "State after action:" in output
    assert "Next active player: player_two" in output
    assert "Game over: false" in output


def test_cli_apply_round_end_excess_scenario_waits_for_end_turn(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/round_end_excess_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "DUTY_RESOLUTION:" in output
    for deferred in (
        "EXCESS_RESOURCE_CAP:",
        "SHIP_ADVANCE:",
        "ROUND_ADVANCE:",
        "MERCHANT_ADVANCE:",
        "CONFESSION_BOX_PHASE:",
        "TURN_ADVANCE:",
    ):
        assert deferred not in output


def test_cli_apply_allocation_verbose_shows_player_board_sections(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/allocation_abbey_to_special_activity_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Apply result for scenario 'allocation_abbey_to_special_activity_001'" in output
    assert "action: allocation" in output
    assert "moves: abbey -> fields" in output
    assert "ALLOCATION: player_one moved 1 acolyte abbey -> fields" in output
    assert "target: city" not in output
    assert "Village:" in output
    assert "Abbey:" in output
    assert "Special Activities: 1" in output
    assert "Special Activities: none" not in output
    assert "Special Activities: fields" in output
    assert "Total: 10" in output


def test_cli_apply_allocation_with_occupied_special_activities_counts_them_in_total(capsys) -> None:
    """The occupied activities are counted in the workforce total and named beside it.

    THE TURN IS FOUND, NOT COUNTED TO. This used to pass `--action-index 1` and read six occupied
    activities back, because the first action on offer was an allocation that moved nobody -- out
    and straight back -- which the engine no longer offers. An index into a generated list means
    nothing once the list is regenerated, which is the engine's own rule about action ids, so this
    now looks up the turn it wants and asks for that one's place in the list.
    """
    scenario = load_scenario("scenarios/allocation_all_special_occupied_001.json")
    wanted = [
        index
        for index, action in enumerate(legal_actions(scenario.state, scenario.config), start=1)
        if getattr(action, "resolution", None) is TurnResolutionType.ALLOCATION
        and tuple((move.source, move.destination) for move in action.allocation_moves)
        == (("fields", "abbey"),)
    ]
    assert len(wanted) == 1, f"fields -> abbey is offered {len(wanted)} times, not once"

    exit_code = main(
        [
            "apply",
            "scenarios/allocation_all_special_occupied_001.json",
            "--action-index",
            str(wanted[0]),
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    # FIVE, BECAUSE THE TURN BRINGS ONE HOME. The Abbey starts empty here so every allocation on
    # offer empties an activity; six was only ever readable from the turn that moved nobody.
    assert "Special Activities: 5" in output
    assert (
        "Special Activities: road_engineer, stone_mason, alms_house, engraver, vestry"
    ) in output
    assert "grain, road_engineer" not in output
    assert "Total: 16" in output
    assert "player_one=16" in output


def test_cli_apply_allocation_multi_move_reports_allocation_move_sequence(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/allocation_multi_move_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "action: allocation | moves:" in output
    assert "target: city" not in output
    first_index = output.index("ALLOCATION: player_one moved 1 acolyte abbey -> fields")
    second_index = output.index("ALLOCATION: player_one moved 1 acolyte abbey -> road_engineer")
    assert second_index > first_index


def test_cli_apply_alms_house_bonus_event_is_visible(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/special_activity_alms_house_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "SPECIAL_ACTIVITY_BONUS:" in output
    assert "alms_house applied to give_alms" in output
    assert "effective duty value 2" in output
    assert "paid extra" not in output
    assert "Special Activities: 1" in output


def test_cli_apply_fields_bonus_does_not_raise_effective_duty_value(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/produce_special_activity_fields_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "DUTY_RESOLUTION:" in output
    assert "duty value 2" in output
    assert "effective duty value 3" not in output
    assert "SPECIAL_ACTIVITY_BONUS: fields added wheat +1 to produce_wheat" in output
    assert "RESOURCE_DELTA: player_one wheat +3" in output


def test_cli_apply_stone_mason_bonus_does_not_raise_effective_duty_value(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/produce_special_activity_stone_mason_001.json",
            "--action-index",
            "2",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "DUTY_RESOLUTION:" in output
    assert "duty value 2" in output
    assert "effective duty value 3" not in output
    assert "SPECIAL_ACTIVITY_BONUS: stone_mason added stone +1 to produce_stone" in output
    assert "RESOURCE_DELTA: player_one stone +3" in output


def test_cli_apply_well_building_bonus_event_is_visible(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/produce_wheat_well_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "BUILDING_BONUS: well added wheat +1 to produce_wheat" in output
    assert "RESOURCE_DELTA: player_one wheat +3" in output


def test_cli_apply_well_and_fields_bonus_events_both_visible(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/produce_wheat_fields_and_well_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "SPECIAL_ACTIVITY_BONUS: fields added wheat +1 to produce_wheat" in output
    assert "BUILDING_BONUS: well added wheat +1 to produce_wheat" in output
    assert "RESOURCE_DELTA: player_one wheat +4" in output
    assert "effective duty value 4" not in output


def test_cli_apply_clerical_devotion_vestry_and_chapel_uses_bonus_events_not_effective_dv(
    capsys,
) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/clerical_devotion_vestry_and_chapel_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert (
        "DUTY_RESOLUTION: selected north (clerical); relation majority; duty value 2; silver cost 0; "
        "action clerical_devotion"
    ) in output
    assert "SPECIAL_ACTIVITY_BONUS: vestry added piety +1 to clerical_devotion" in output
    assert "BUILDING_BONUS: chapel added piety +1 to clerical_devotion" in output
    assert "PIETY_DELTA: player_one piety 0 -> 4" in output
    assert "effective duty value 4" not in output


def test_cli_apply_clerical_silversmith_mint_bonus_does_not_show_effective_dv(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/clerical_silversmith_mint_001.json",
            "--action-index",
            "2",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert (
        "DUTY_RESOLUTION: selected north (clerical); relation majority; duty value 2; silver cost 0; "
        "action clerical_silversmith"
    ) in output
    assert "BUILDING_BONUS: mint added silver +1 to clerical_silversmith" in output
    assert "RESOURCE_DELTA: player_one silver +3" in output
    assert "effective duty value" not in output


def test_cli_apply_donate_building_verbose_shows_donation_events_and_slot_state(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/give_alms_donate_building_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "action: give_alms_donate_building | building: confession_box" in output
    assert "BUILDING_DONATION: player_one donated Confession Box; donation_vp=2" in output
    assert "ALMS_PROGRESS: player_one row 0 -> 1" in output
    assert "ALMS_PAYMENT:" not in output
    assert "Active buildings: none" in output
    assert "Donated buildings: Confession Box" in output
    assert "Used slots: 1/6" in output


def test_cli_apply_majority_donate_building_forfeits_second_give_alms(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/give_alms_donate_building_majority_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "action: give_alms_donate_building | building: bank" in output
    assert "DUTY_RESOLUTION: selected south (give_alms); relation majority; duty value 2" in output
    assert "BUILDING_DONATION: player_one donated Bank; donation_vp=6" in output
    assert "ALMS_PROGRESS: player_one row 0 -> 1" in output
    assert "ALMS_PAYMENT:" not in output


def test_cli_apply_ordination_multi_step_reports_steps_and_events(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/ordination_ordain_then_mission_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "action: ordination | steps: ordain; mission" in output
    assert (
        "DUTY_RESOLUTION: selected south_west (ordination); relation majority; duty value 2"
    ) in output
    assert "ORDINATION: player_one ordained 1 serf village -> abbey; paid wheat=1" in output
    assert "ORDINATION: player_one sent 1 acolyte abbey -> city; paid wheat=1" in output


def test_cli_apply_taxation_verbose_shows_no_bonus_path(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/taxation_no_other_majority_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "action: taxation | take: stone" in output
    assert (
        "DUTY_RESOLUTION: selected north_west (taxation); relation majority; duty value 2"
    ) in output
    assert "TAXATION: player_one took step 1 resource stone" in output
    assert "TAXATION: player_one had no other majority duty tiles; no bonus resources" in output
    assert "RESOURCE_DELTA: player_one stone +1" in output
    assert "SPECIAL_ACTIVITY_BONUS:" not in output


def test_cli_apply_taxation_verbose_shows_bonus_resources(capsys) -> None:
    exit_code = main(
        [
            "apply",
            "scenarios/taxation_majority_bonus_001.json",
            "--action-index",
            "1",
            "--verbose",
        ]
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "action: taxation | take: stone; bonus: stone, stone" in output
    assert "TAXATION: player_one took step 1 resource stone" in output
    assert (
        "TAXATION: player_one took bonus resources stone, stone from other majority duty tiles"
    ) in output
    assert "RESOURCE_DELTA: player_one stone +3" in output
