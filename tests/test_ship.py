import json
from pathlib import Path

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.config import ShipConfig
from pilgrim.model.enums import EventType, TurnResolutionType
from pilgrim.rules.ship import advance_ship_position
from pilgrim.rules.transition import legal_actions
from tests.round_end_helpers import apply_declining_confession


def test_ship_config_loads_expected_defaults() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    ship = scenario.config.ship
    assert ship.path_length == 26
    assert ship.start_position == 0
    assert ship.advance_per_round == 1
    # AND IT NAMES NO PILGRIMAGE SITES, which it used to: six positions on the loop against the
    # four a dealt game has. Where the sites fall is rolled at setup and lives on the state as
    # `pilgrimage_rounds`, which is what the season end reads.
    assert not [field for field in ship.__slots__ if "pilgrimage" in field], (
        "the ship's path names pilgrimage sites again, which is a second home for where they are: "
        "%s" % list(ship.__slots__)
    )


def test_ship_advances_and_wraps_by_one_per_round() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    ship = scenario.config.ship
    assert advance_ship_position(0, ship) == 1
    assert advance_ship_position(25, ship) == 0


@pytest.mark.parametrize(
    ("scenario_path", "expected_position", "expected_rounds"),
    (
        ("scenarios/dummy_season_move_001.json", 2, 2),
        ("scenarios/season_end_alms_001.json", 2, 2),
        ("scenarios/playtest/conversions_2p.json", 1, 1),
    ),
)
def test_ship_fixture_position_matches_its_completed_rounds(
    scenario_path: str,
    expected_position: int,
    expected_rounds: int,
) -> None:
    """Fixtures retain the round-marker position that their complete-round count reached."""
    initial_state = json.loads(Path(scenario_path).read_text(encoding="utf-8"))["initial_state"]
    scenario = load_scenario(scenario_path)

    assert (
        int(initial_state["ship_position"]),
        int(initial_state["completed_rounds"]),
    ) == (expected_position, expected_rounds)
    assert (scenario.state.ship_position, scenario.state.completed_rounds) == (
        expected_position,
        expected_rounds,
    )
    assert scenario.state.ship_position == (
        scenario.config.ship.start_position
        + scenario.state.completed_rounds * scenario.config.ship.advance_per_round
    ) % scenario.config.ship.path_length


def test_the_ship_marker_says_where_it_is_and_not_what_it_landed_on() -> None:
    """Falsified by the path naming pilgrimage sites again, in the config or in the event.

    WHERE THE SITES ARE HAS ONE HOME, and it is the deal: `state.pilgrimage_rounds`, rolled at
    setup. `configs/ship.json` used to name six positions on the twenty-six-hex loop as the sites
    -- 4, 8, 13, 17, 21 and 0 -- against the four a game is dealt, and two helpers answered "is the
    marker at a site?" from them. Nothing rules-bearing read the answer; the `SHIP_ADVANCE` log
    line and the CLI's state dump did, and on the printed deal both announced a pilgrimage site at
    the ends of rounds 4, 8, 13, 17, 21 and 26 while the seasons scored at the ends of 6, 13, 19
    and 26.

    Falsify: put the positions back in the config; answer the question from the ship's path again;
    publish the flags on the ship event.
    """
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    raw = json.loads(Path("configs/ship.json").read_text(encoding="utf-8"))

    assert not [key for key in raw if "pilgrimage" in key], (
        "configs/ship.json names pilgrimage sites on the marker's path again: %s" % sorted(raw)
    )
    assert not [name for name in dir(scenario.config.ship) if "pilgrimage" in name or "nw" in name]

    ship_source = Path("pilgrim/rules/ship.py").read_text(encoding="utf-8")
    assert "def is_pilgrimage_site" not in ship_source
    assert "def is_nw_pilgrimage_site" not in ship_source

    # ---- AND THE EVENT SAYS WHERE THE MARKER WENT AND NOTHING MORE, driven rather than read: the
    # two flags were published on every round end, and a reader of the log took them for the sites.
    ending = load_scenario("scenarios/round_end_final_pilgrimage_alms_before_game_end_001.json")
    action = next(
        candidate
        for candidate in legal_actions(ending.state, ending.config)
        if candidate.resolution is TurnResolutionType.TITHE
    )
    result = apply_declining_confession(ending.state, action, ending.config)
    advance = next(
        event for event in result.events if event.event_type is EventType.SHIP_ADVANCE
    )

    assert set(dict(advance.details)) == {"from_position", "to_position", "completed_rounds"}, (
        "the ship advance carries %s; where the sites are is the deal's to say"
        % sorted(dict(advance.details))
    )
    # AND THE SEASON END BESIDE IT NAMES THE SITE IT SCORED, which is the same fact told truly.
    season = next(
        event for event in result.events if event.event_type is EventType.ALMS_SEASON_END
    )
    assert "season_site" in dict(season.details)


def test_a_ship_config_still_refuses_a_start_off_its_own_path() -> None:
    """The two checks that are about the path itself, which is all this config is now."""
    with pytest.raises(ValueError):
        ShipConfig(path_length=26, start_position=26, advance_per_round=1)
    with pytest.raises(ValueError):
        ShipConfig(path_length=0, start_position=0, advance_per_round=1)
    with pytest.raises(ValueError):
        ShipConfig(path_length=26, start_position=0, advance_per_round=0)
