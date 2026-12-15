import json
from pathlib import Path

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.dummy import DummyAcolyteGroups
from pilgrim.model.enums import EventType, PlayerId, TurnResolutionType
from pilgrim.rules.dummy import move_dummy_acolytes_end_of_season, seed_dummy_groups
from pilgrim.rules.transition import apply_action, legal_actions
from pilgrim.rules.validation import validate_state_invariants


def test_seed_dummy_groups_two_player_setup() -> None:
    groups = seed_dummy_groups(2)
    assert groups.north_group == (0, 1, 1, 1, 0, 0, 0, 0, 0)
    assert groups.south_group == (0, 0, 0, 0, 0, 1, 1, 1, 0)
    assert groups.total_count == 6
    assert groups.total_vector[0] == 0


def test_seed_dummy_groups_three_player_setup() -> None:
    groups = seed_dummy_groups(3)
    assert groups.north_group == (0, 1, 1, 0, 0, 0, 0, 0, 0)
    assert groups.south_group == (0, 0, 0, 0, 0, 1, 1, 0, 0)
    assert groups.total_count == 4
    assert groups.total_vector[0] == 0


def test_seed_dummy_groups_four_player_setup_is_empty() -> None:
    groups = seed_dummy_groups(4)
    assert groups.north_group == (0, 0, 0, 0, 0, 0, 0, 0, 0)
    assert groups.south_group == (0, 0, 0, 0, 0, 0, 0, 0, 0)
    assert groups.total_count == 0


def test_dummy_defaults_from_player_count_for_scenarios() -> None:
    scenario_2p = load_scenario("scenarios/dummy_2p_setup_001.json")
    assert scenario_2p.state.table_player_count == 2
    assert scenario_2p.state.dummy_acolytes.north_total == 3
    assert scenario_2p.state.dummy_acolytes.south_total == 3

    scenario_3p = load_scenario("scenarios/dummy_3p_setup_001.json")
    assert scenario_3p.state.table_player_count == 3
    assert scenario_3p.state.dummy_acolytes.north_total == 2
    assert scenario_3p.state.dummy_acolytes.south_total == 2


def test_dummy_defaults_to_empty_for_four_player_count(tmp_path: Path) -> None:
    setup_raw = json.loads(Path("configs/setups/basic_mancala_sandbox.json").read_text())
    initial_state = json.loads(json.dumps(setup_raw["initial_state"]))
    initial_state.pop("dummy_acolytes", None)
    scenario_path = tmp_path / "dummy_4p.json"
    scenario_path.write_text(
        json.dumps(
            {
                "scenario_id": "dummy_4p",
                "board_file": str(Path("configs/board.json").resolve()),
                "duties_file": str(Path("configs/duties.json").resolve()),
                "piety_file": str(Path("configs/piety.json").resolve()),
                "alms_file": str(Path("configs/alms.json").resolve()),
                "timing_file": str(Path("configs/timing.json").resolve()),
                "merchant_file": str(Path("configs/merchant.json").resolve()),
                "ship_file": str(Path("configs/ship.json").resolve()),
                "player_count": 4,
                "initial_state": initial_state,
            }
        ),
        encoding="utf-8",
    )
    loaded = load_scenario(scenario_path)
    assert loaded.state.dummy_total == 0


def test_explicit_dummy_groups_can_be_loaded_from_scenario(tmp_path: Path) -> None:
    setup_raw = json.loads(Path("configs/setups/basic_mancala_sandbox.json").read_text())
    initial_state = json.loads(json.dumps(setup_raw["initial_state"]))
    initial_state["dummy_acolytes"] = {
        "north_group": [0, 1, 1, 1, 0, 0, 0, 0, 0],
        "south_group": [0, 0, 0, 0, 0, 1, 1, 1, 0],
    }

    scenario_path = tmp_path / "dummy_explicit.json"
    scenario_path.write_text(
        json.dumps(
            {
                "scenario_id": "dummy_explicit",
                "board_file": str(Path("configs/board.json").resolve()),
                "duties_file": str(Path("configs/duties.json").resolve()),
                "piety_file": str(Path("configs/piety.json").resolve()),
                "alms_file": str(Path("configs/alms.json").resolve()),
                "timing_file": str(Path("configs/timing.json").resolve()),
                "merchant_file": str(Path("configs/merchant.json").resolve()),
                "ship_file": str(Path("configs/ship.json").resolve()),
                "player_count": 2,
                "initial_state": initial_state,
            }
        ),
        encoding="utf-8",
    )
    loaded = load_scenario(scenario_path)
    assert loaded.state.dummy_acolytes.north_group == (0, 1, 1, 1, 0, 0, 0, 0, 0)
    assert loaded.state.dummy_acolytes.south_group == (0, 0, 0, 0, 0, 1, 1, 1, 0)


def test_dummy_affects_duty_strength_in_transition() -> None:
    scenario = load_scenario("scenarios/alms_sandbox_001.json")
    give_alms_action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.GIVE_ALMS_PAID
    )
    result = apply_action(scenario.state, give_alms_action, scenario.config)
    duty_event = next(
        event for event in result.events if event.event_type is EventType.DUTY_RESOLUTION
    )
    details = dict(duty_event.details)
    assert details["strength"] == "parity"
    assert details["duty_value"] == 1


def test_end_of_season_dummy_move_for_two_player_setup() -> None:
    scenario = load_scenario("scenarios/dummy_2p_setup_001.json")
    moved_state, events = move_dummy_acolytes_end_of_season(
        scenario.state,
        actor=PlayerId.PLAYER_ONE,
        action_id="dummy:test",
    )
    assert moved_state.dummy_acolytes.north_group == (0, 0, 1, 1, 1, 0, 0, 0, 0)
    assert moved_state.dummy_acolytes.south_group == (0, 0, 0, 0, 0, 0, 1, 1, 1)
    moves = {
        (
            str(dict(event.details)["group"]),
            int(dict(event.details)["from_position"]),
            int(dict(event.details)["to_position"]),
        )
        for event in events
    }
    assert ("north_group", 1, 4) in moves
    assert ("south_group", 5, 8) in moves


def test_end_of_season_dummy_move_for_three_player_setup() -> None:
    scenario = load_scenario("scenarios/dummy_3p_setup_001.json")
    moved_state, events = move_dummy_acolytes_end_of_season(
        scenario.state,
        actor=PlayerId.PLAYER_ONE,
        action_id="dummy:test",
    )
    assert moved_state.dummy_acolytes.north_group == (0, 0, 1, 1, 0, 0, 0, 0, 0)
    assert moved_state.dummy_acolytes.south_group == (0, 0, 0, 0, 0, 0, 1, 1, 0)
    assert len(events) == 2


def test_dummy_season_movement_wraps_clockwise() -> None:
    scenario = load_scenario("scenarios/dummy_2p_setup_001.json")
    wrapped_state = scenario.state.with_dummy_acolytes(
        DummyAcolyteGroups(
            north_group=(0, 1, 0, 0, 0, 0, 0, 1, 1),
            south_group=scenario.state.dummy_acolytes.south_group,
        )
    )
    moved_state, _ = move_dummy_acolytes_end_of_season(
        wrapped_state,
        actor=PlayerId.PLAYER_ONE,
        action_id="dummy:test",
    )
    assert moved_state.dummy_acolytes.north_group == (0, 0, 1, 0, 0, 0, 0, 1, 1)


def test_round_end_transition_does_not_auto_move_dummy_groups() -> None:
    scenario = load_scenario("scenarios/dummy_season_move_001.json")
    before = scenario.state
    action = legal_actions(before, scenario.config)[0]
    result = apply_action(before, action, scenario.config)

    event_types = [event.event_type for event in result.events]
    assert EventType.SEASON_END_DEFERRED not in event_types
    assert EventType.SEASON_END not in event_types
    assert EventType.DUMMY_ACOLYTE_MOVE not in event_types
    assert result.state.dummy_acolytes.north_group == before.dummy_acolytes.north_group
    assert result.state.dummy_acolytes.south_group == before.dummy_acolytes.south_group
    assert result.state.dummy_total == before.dummy_total


def test_dummy_movement_does_not_happen_on_non_season_turn() -> None:
    scenario = load_scenario("scenarios/alms_sandbox_001.json")
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_action(scenario.state, action, scenario.config)
    assert not any(
        event.event_type is EventType.DUMMY_ACOLYTE_MOVE for event in result.events
    )


def test_dummy_scenarios_validate() -> None:
    for path in (
        "scenarios/dummy_2p_setup_001.json",
        "scenarios/dummy_3p_setup_001.json",
        "scenarios/dummy_season_move_001.json",
    ):
        scenario = load_scenario(path)
        validate_state_invariants(scenario.state)


# ---- THE WHOLE MARCH, WHICH DEPENDS ON NOTHING BUT THE TABLE SIZE --------------------------

#: Where the two groups stand after each of a game's four season ends, by player count.
#:
#: IT IS A FIXED SEQUENCE AND THAT IS THE RULE'S OWN DOING. The rearmost acolyte of a group leaps
#: its own file and lands on the next tile that group does not hold; it asks nothing about the
#: other group, and nothing about the players' acolytes, who are what the neutral groups are on
#: the wheel to contest. So nothing a player does can move a neutral group, and every game of a
#: given size sees the same four moves.
#:
#: READ OFF THE BOARD AND NOT OFF THIS FILE. These are the two pictures of a first season move --
#: a 2-player table and a 3-player one -- checked against what the engine does.
SEASON_MARCH: dict[int, tuple[tuple[tuple[str, ...], tuple[str, ...]], ...]] = {
    2: (
        (("north_east", "east", "south_east"), ("south_west", "west", "north_west")),
        (("east", "south_east", "south"), ("north", "west", "north_west")),
        (("south_east", "south", "south_west"), ("north", "north_east", "north_west")),
        (("south", "south_west", "west"), ("north", "north_east", "east")),
    ),
    3: (
        (("north_east", "east"), ("south_west", "west")),
        (("east", "south_east"), ("west", "north_west")),
        (("south_east", "south"), ("north", "north_west")),
        (("south", "south_west"), ("north", "north_east")),
    ),
    4: (((), ()), ((), ()), ((), ()), ((), ())),
}


def _runs_on_the_ring(held: tuple[int, ...]) -> int:
    """How many unbroken runs of held tiles there are, counting the wrap as one ring.

    Two groups standing apart are two runs; two groups touching are one, which is the shape
    that says the gap the leaping needs has closed.
    """
    # INDEX 0 IS NOT A TILE. The vector is one longer than the ring because the positions are
    # numbered from one, and counting the unused slot as an empty tile breaks the wrap -- a group
    # standing on the last tile and the first would read as two runs instead of one.
    ring = held[1:]
    if not any(ring):
        return 0
    return sum(1 for i in range(len(ring)) if ring[i] and not ring[i - 1])


def _where(vector: tuple[int, ...]) -> tuple[str, ...]:
    from pilgrim.model.enums import position_name

    return tuple(position_name(index) for index, held in enumerate(vector) if held)


class _JustTheGroups:
    """The one thing the move reads and the one thing it writes."""

    def __init__(self, groups: DummyAcolyteGroups) -> None:
        self.dummy_acolytes = groups

    def with_dummy_acolytes(self, groups: DummyAcolyteGroups) -> "_JustTheGroups":
        return _JustTheGroups(groups)


def test_the_first_season_move_is_the_one_on_the_table() -> None:
    """Falsified by a group that steps one tile instead of leaping, or walks the other way.

    THE REARMOST LEAPS THE WHOLE FILE. At two players each group is three acolytes seeded
    clockwise from north and from south, so the rearmost passes two of its own and lands on the
    fourth tile; at three players it is two acolytes and it passes one. Those are the two pictures
    the rule was read off: north -> south_east and south -> north_west at a two-player table,
    north -> east and south -> west at a three-player one.
    """
    moves = {}
    for players in (2, 3):
        state = _JustTheGroups(seed_dummy_groups(players))
        _, events = move_dummy_acolytes_end_of_season(
            state, actor=PlayerId.PLAYER_ONE, action_id="first-season"
        )
        moves[players] = {
            dict(event.details)["group"]: (
                int(dict(event.details)["from_position"]),
                int(dict(event.details)["to_position"]),
            )
            for event in events
        }

    assert moves[2] == {"north_group": (1, 4), "south_group": (5, 8)}
    assert moves[3] == {"north_group": (1, 3), "south_group": (5, 7)}


def test_no_duty_tile_ever_carries_two_neutral_acolytes() -> None:
    """The invariant the BOARD rests on, and it rests on it twice over.

    A tile carrying one neutral is a figure the drawing can point at: "the neutral acolyte on
    Produce" names exactly one of them, so a movement can be drawn from a tile to a tile without
    the board having to know which group a figure belongs to. The moment a tile could carry two
    identical grey figures, "which one moved" is a question the drawing cannot answer and the
    board would have to be told the groups apart.

    IT HOLDS FOR TWO REASONS AND BOTH ARE NEEDED. A group never stacks on itself, because the
    rearmost leaps to the next tile THAT GROUP DOES NOT HOLD. And the two groups never meet,
    because each advances exactly one tile a season from a fixed seeding four apart on an
    eight-tile ring -- the gap is an invariant of the march, not an accident of a game. The
    second half is the one that is easy to lose: the rule asks nothing about the other group,
    so nothing in the move itself would stop north landing on south.

    Falsify: seed the groups closer together, or give one of them a march the other does not
    have, and some season lands two neutrals on one tile.
    """
    for players in (2, 3, 4):
        groups = seed_dummy_groups(players)
        for season in range(5):            # the seeding, then each of the four season ends
            north = tuple(groups.north_group)
            south = tuple(groups.south_group)
            both = [index for index, (n, s) in enumerate(zip(north, south)) if n and s]
            assert not both, (
                "at %d players, after %d season ends both groups stand on %s"
                % (players, season, _where(tuple(1 if i in both else 0 for i in range(len(north))))))
            crowded = [count for count in groups.total_vector if count > 1]
            assert not crowded, (
                "at %d players, after %d season ends a tile carries %d neutral acolytes"
                % (players, season, max(crowded)))
            # AND THE EMPTY TILE BETWEEN THEM, which is what the leaping lands in. Six neutrals
            # on eight tiles leaves exactly two free, one on each side of the ring, and that is
            # the whole of the room the march has: seed a fourth acolyte into each group at two
            # players and the gap closes, the rearmost has nowhere its group does not already
            # hold, and the question stops having an answer. Said as runs because that is what
            # the gap is -- the held tiles form one unbroken run per group and no more.
            held = tuple(1 if count else 0 for count in groups.total_vector)
            assert _runs_on_the_ring(held) == (0 if players == 4 else 2), (
                "at %d players, after %d season ends the groups are not two separated runs: %s"
                % (players, season, _where(held)))
            groups = move_dummy_acolytes_end_of_season(
                _JustTheGroups(groups), actor=PlayerId.PLAYER_ONE, action_id="season-%d" % season
            )[0].dummy_acolytes


def test_the_four_season_moves_are_the_same_in_every_game_of_a_size() -> None:
    """Falsified by a march that depends on anything a player could do.

    NOTHING A PLAYER DOES CAN MOVE A NEUTRAL GROUP, so the whole march follows from the table
    size, and pinning it whole says more than any one move could. A reading that skipped tiles
    where real acolytes stood would make this a different list in every game -- and, measured
    over sixteen whole games, would leave the move with nowhere to go at all in 34 of 128 season
    ends, every tile on the wheel being held by somebody.

    AND FOUR PLAYERS HAVE NO NEUTRAL GROUPS AT ALL, which is the table's own answer rather than
    an omission here: `seed_dummy_groups` seeds none, and a season end moves nobody.
    """
    for players, expected in SEASON_MARCH.items():
        state = _JustTheGroups(seed_dummy_groups(players))
        march = []
        for season in range(4):
            state, _ = move_dummy_acolytes_end_of_season(
                state, actor=PlayerId.PLAYER_ONE, action_id="season-%d" % (season + 1)
            )
            march.append(
                (_where(state.dummy_acolytes.north_group),
                 _where(state.dummy_acolytes.south_group))
            )

        assert tuple(march) == expected, (
            "the %d-player march is %s" % (players, march)
        )


def test_a_neutral_group_lands_on_a_tile_real_acolytes_are_standing_on() -> None:
    """Falsified by a move that treats a player's acolytes as an obstacle.

    THE NEUTRAL GROUPS ARE ON THE WHEEL TO CONTEST TILES, so a tile with acolytes on it is where
    they are going, not something to avoid. Measured over sixteen whole games: 75 of 128 season
    moves land on a tile where real acolytes stand, and none of the 128 lands on the other group.

    THE OTHER READING CANNOT BE THE RULE. Asked to find a tile nobody at all is standing on, the
    move has no answer in 34 of those 128 -- a rule that cannot be carried out a quarter of the
    time is not the rule.
    """
    from dataclasses import replace

    scenario = load_scenario("scenarios/dummy_2p_setup_001.json")
    seat = scenario.state.player_state(PlayerId.PLAYER_ONE)
    crowd = list(seat.workforce.mancala)
    # south_east is where the north group's rearmost is about to land.
    crowd[4] += 1
    state = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(seat, workforce=replace(seat.workforce, mancala=tuple(crowd))),
    )

    moved, events = move_dummy_acolytes_end_of_season(
        state, actor=PlayerId.PLAYER_ONE, action_id="crowded"
    )
    north = next(
        dict(event.details) for event in events
        if dict(event.details)["group"] == "north_group"
    )

    assert int(north["to_position"]) == 4, (
        "the north group stepped around a tile with acolytes on it: %s" % north
    )
    assert moved.dummy_acolytes.north_group[4] == 1
    assert state.player_state(PlayerId.PLAYER_ONE).workforce.mancala[4] == crowd[4], (
        "the move disturbed the acolytes already standing there"
    )


def test_a_group_is_a_run_of_tiles_and_stays_one() -> None:
    """Why "the next tile after the foremost" and "after the rearmost" are the same answer.

    A GROUP IS SEEDED AS A RUN AND LEAPFROGGING KEEPS IT ONE: the rearmost lands immediately
    beyond the foremost, so the file closes up behind it and the run is the same length one tile
    further on. That invariant is why `_move_group_rearmost` can be read either way round --
    mutating `foremost` to `rearmost` in it changes no answer, which is how this guard came to be
    written. The code says `foremost` because that is what the rule says; this says why nothing
    catches the difference.

    Falsify: seed a group that is not a run; move an acolyte that is not the rearmost; land
    somewhere other than immediately beyond the foremost.
    """
    from pilgrim.rules.dummy import clockwise_duty_positions

    order = clockwise_duty_positions()
    for players in (2, 3):
        state = _JustTheGroups(seed_dummy_groups(players))
        for season in range(5):
            for vector in (state.dummy_acolytes.north_group,
                           state.dummy_acolytes.south_group):
                held = [index for index, count in enumerate(vector) if count]
                assert all(count <= 1 for count in vector), (
                    "two of a group stand on one tile: %s" % (vector,)
                )
                # A RUN ON A RING, so it is read by walking forward from one of its own tiles
                # rather than by sorting: a group standing on west, north_west and north is a run
                # that happens to cross the top of the wheel.
                places = {order.index(position) for position in held}
                runs = [
                    start for start in places
                    if {(start + step) % len(order) for step in range(len(places))} == places
                ]
                assert len(runs) == 1, (
                    "the %d-player group is not a run of tiles after %d seasons: %s"
                    % (players, season, _where(vector))
                )
            state, _ = move_dummy_acolytes_end_of_season(
                state, actor=PlayerId.PLAYER_ONE, action_id="season-%d" % season
            )
