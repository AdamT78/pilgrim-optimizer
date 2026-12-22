from pilgrim.cli import main
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction
from pilgrim.rules.transition import legal_actions


def _wagon_action_index(path: str, *, target: str, source: str) -> int:
    scenario = load_scenario(path)
    for index, action in enumerate(legal_actions(scenario.state, scenario.config), start=1):
        if not isinstance(action, FullTurnAction):
            continue
        if (
            action.free_hire_enabler_building_id == "wagon_yard"
            and action.free_hire_target_building_id == target
            and action.free_hire_target_building_source == source
        ):
            return index
    raise AssertionError(f"No Wagon Yard action for {target} from {source} in {path}.")


def test_cli_wagon_yard_no_longer_prints_retired_conversion_effects(capsys) -> None:
    for path in (
        "scenarios/wagon_yard_active_free_hire_market_brewery_001.json",
        "scenarios/wagon_yard_active_free_hire_opponent_brewery_001.json",
    ):
        assert main(["legal-actions", path]) == 0
        output = capsys.readouterr().out
        assert "to sell 1 wheat for 2 silver" not in output


def test_cli_blocked_wagon_sources_do_not_print_wagon_modifier_lines(capsys) -> None:
    for path in (
        "scenarios/wagon_yard_market_not_hireable_001.json",
        "scenarios/wagon_yard_opponent_not_hireable_001.json",
        "scenarios/wagon_yard_donated_no_modifier_001.json",
        "scenarios/wagon_yard_not_live_no_modifier_001.json",
        "scenarios/wagon_yard_no_live_target_no_modifier_001.json",
        "scenarios/wagon_yard_cannot_target_self_001.json",
    ):
        assert main(["legal-actions", path]) == 0
        output = capsys.readouterr().out
        assert "use building: wagon_yard to hire" not in output


def test_cli_legal_actions_name_the_free_hire_the_action_carries(capsys) -> None:
    """A FREE HIRE SHOWS ON THE TURN ONLY WHEN THE TURN IS WHAT CARRIES IT.

    The Kogge is hired for the sow, so the action names it. The Guild is hired on a committed
    step, so no action mentions it at all -- which is a change: the Guild's free hire used to be
    written onto the turn by a borrowed-state enumeration, in parallel with the step that
    actually hires and activates it.

    Falsify: put the borrowed-state enumeration back and the Guild reappears on every turn.
    """
    kogge_path = "scenarios/wagon_yard_active_free_hire_market_kogge_001.json"
    assert main(["legal-actions", kogge_path]) == 0
    kogge_output = capsys.readouterr().out
    assert "use building: wagon_yard to hire kogge from market for free" in kogge_output

    guild_path = "scenarios/wagon_yard_active_free_hire_market_guild_001.json"
    assert main(["legal-actions", guild_path]) == 0
    guild_output = capsys.readouterr().out
    assert "use building: wagon_yard to hire guild" not in guild_output

    opponent_path = "scenarios/wagon_yard_active_free_hire_opponent_customs_house_001.json"
    assert main(["legal-actions", opponent_path]) == 0
    opponent_output = capsys.readouterr().out
    assert "use building: wagon_yard to hire customs_house from player_two for free" not in opponent_output
    assert "use building: customs_house" not in opponent_output


def test_cli_apply_market_free_hire_shows_free_event_and_order(capsys) -> None:
    path = "scenarios/wagon_yard_active_free_hire_market_kogge_001.json"
    index = _wagon_action_index(path, target="kogge", source="market")
    assert main(["apply", path, "--action-index", str(index), "--verbose"]) == 0
    output = capsys.readouterr().out
    assert "BUILDING_HIRED: player_one hired Kogge from market for free with Wagon Yard" in output
    assert "paid wheat 1 to bank" not in output


def test_cli_legal_actions_do_not_fold_opponent_customs_house_hire_into_an_action(capsys) -> None:
    path = "scenarios/wagon_yard_active_free_hire_opponent_customs_house_001.json"
    assert main(["legal-actions", path]) == 0
    output = capsys.readouterr().out
    assert "use building: wagon_yard to hire customs_house from player_two for free" not in output


def test_cli_wagon_yard_merchant_taxation_override_keeps_customs_house_out_of_actions(capsys) -> None:
    path = "scenarios/wagon_yard_active_free_hire_market_customs_house_001.json"
    assert main(["legal-actions", path]) == 0
    legal_output = capsys.readouterr().out
    assert "use building: wagon_yard to hire customs_house from market for free" not in legal_output
