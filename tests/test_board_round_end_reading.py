"""What the board is told about a round end, and when it is told nothing.

THE PANEL IS ON THE BOARD WHETHER OR NOT A ROUND IS ENDING, because the space is reserved for it:
a panel that appeared and vanished would move the seat table and the player board twice a round.
So "nothing is running" is a reading the page asks for at every position, and these guards hold
both halves of that -- the dormant answer and the live one.
"""

from __future__ import annotations

import json
import pathlib
import random

from pilgrim.io.board.round_end import DORMANT, PAUSES, STEPS, capture_round_end
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import TurnPhase
from pilgrim.rules.transition import apply_action, legal_actions
from pilgrim.setup.generator import generate_setup_scenario


class _AtPhase:
    """A stand-in position, because this reading asks a position exactly one question.

    Falsify: make capture_round_end read anything else off the state, and this stops compiling
    rather than passing by luck.
    """

    def __init__(self, phase):
        self.phase = phase


def test_the_five_steps_are_the_rulebooks_own():
    """Falsified by publishing the engine's nine, or by renumbering the book's five."""
    assert STEPS == ("Excess", "Ship", "Season End", "Merchant", "Start Player")


def test_a_round_being_played_is_told_there_is_no_round_end():
    """Falsified by a reading that goes live outside the two pauses.

    Every phase but the two is an ordinary moment of a round, and the panel carries the season
    clock through all of them.
    """
    for phase in TurnPhase:
        block = capture_round_end(_AtPhase(phase), None)
        if phase in PAUSES:
            assert block["live"], "%s is a pause and was read as an ordinary moment" % phase
        else:
            assert not block["live"], "%s was read as a round end" % phase
            assert block == DORMANT, "%s answered something other than the dormant reading" % phase


def test_a_pause_resolves_the_first_four_and_stands_in_the_fifth():
    """Falsified by leaving a step pending, or by standing in any step but Start Player.

    The engine applies a round end inside one action and pauses only inside Start Player, so a
    board that could see Merchant pending would be a board seeing a moment that does not exist.
    """
    for phase, asking in PAUSES.items():
        block = capture_round_end(_AtPhase(phase), None)
        assert [step["name"] for step in block["steps"]] == list(STEPS)
        assert [step["n"] for step in block["steps"]] == [1, 2, 3, 4, 5]
        assert [step["state"] for step in block["steps"]] == ["done"] * 4 + ["live"]
        assert [step["word"] for step in block["steps"]] == ["Resolved"] * 4 + ["Decision"]
        assert block["waiting"] == "player", "a pause that waits on nobody is not a pause"
        assert block["asking"] == asking


def test_the_dormant_reading_and_a_live_one_carry_the_same_fields():
    """Falsified by a dormant answer missing a key, which the page would read as undefined.

    The build hands the page DORMANT directly -- it has no recorded round end to project -- so a
    field that exists only on the live side is a field the built board never sees.
    """
    live = capture_round_end(_AtPhase(next(iter(PAUSES))), None)
    assert set(DORMANT) == set(live)


def test_the_movements_are_the_engines_own_and_in_its_order(tmp_path):
    """What the board draws a walk from, and why it cannot be a diff.

    Where the neutral groups stand is a fact about a position; which figure walked from which
    tile to which is the difference between two positions, and only the transition knows it. So
    the movements come from the events the decision emitted, in the order the engine emitted
    them -- north before south, because that is the order the rule moves them in.

    Falsify: read the movements off two positions; publish them unordered; carry the group's
    whole before-and-after instead of the one figure that moved, which is the board being handed
    a picture to compare rather than a movement to draw.
    """
    seen = {}
    for players in (2, 3, 4):
        seen[players] = _moves_over_a_game(tmp_path, players)

    for players in (2, 3):
        rounds = seen[players]
        assert len(rounds) == 4, (
            "%d players: %d round ends moved something, and a game has four seasons"
            % (players, len(rounds)))
        for moves in rounds:
            assert [move["group"] for move in moves] == ["north_group", "south_group"], (
                "the two groups moved out of order, or one of them did not move: %s" % moves)
            for move in moves:
                assert move["step"] == 3, "a neutral walk was filed under step %d" % move["step"]
                assert move["what"] == "neutral"
                assert move["from"] != move["to"], "a figure walked to the tile it stood on"

    # ---- AND AT FOUR PLAYERS THERE ARE NO NEUTRAL GROUPS, so there is nothing to draw.
    assert seen[4] == [], (
        "a four-player game moved neutral acolytes, which that table does not have: %s" % seen[4])


def _moves_over_a_game(tmp_path, players):
    """Every round end's movements, in order, over one deterministic game."""
    state, config = _a_game(tmp_path, players)
    rng = random.Random(7)
    rounds = []
    for _ in range(400):
        if state.game_over:
            break
        actions = legal_actions(state, config)
        if not actions:
            break
        result = apply_action(state, rng.choice(actions), config)
        block = capture_round_end(result.state, config, result.events)
        if block["moves"]:
            rounds.append(block["moves"])
        state = result.state
    return rounds


def _a_game(tmp_path, players):
    """A deterministic game, loadable from outside the tree."""
    raw = generate_setup_scenario(players, 7, deterministic=True)
    # THE CONFIG PATHS ARE THE SCENARIO FILE'S OWN, so a game written outside the tree has to
    # carry them absolute or the load goes looking beside the temporary file.
    root = pathlib.Path.cwd().resolve()
    for field in ("board_file", "duties_file", "piety_file", "alms_file", "timing_file",
                  "merchant_file", "ship_file", "buildings_file"):
        raw[field] = str((root / str(raw[field])).resolve())
    path = tmp_path / ("game-%d.json" % players)
    path.write_text(json.dumps(raw), encoding="utf-8")
    scenario = load_scenario(path)
    return scenario.state, scenario.config


def test_a_whole_game_is_dormant_except_where_the_engine_pauses(tmp_path):
    """The same property, read off a real game rather than a stand-in.

    Falsified by a reading that depends on anything the engine does not pause for: drive the
    deterministic two-seat game and every position either is one of the engine's own pauses or
    is told there is no round end.
    """
    raw = generate_setup_scenario(2, 7, deterministic=True)
    # THE CONFIG PATHS ARE THE SCENARIO FILE'S OWN, so a game written outside the tree has to
    # carry them absolute or the load goes looking beside the temporary file.
    root = pathlib.Path.cwd().resolve()
    for field in ("board_file", "duties_file", "piety_file", "alms_file", "timing_file",
                  "merchant_file", "ship_file", "buildings_file"):
        raw[field] = str((root / str(raw[field])).resolve())
    path = tmp_path / "game.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    scenario = load_scenario(path)
    state, config = scenario.state, scenario.config

    rng = random.Random(7)
    seen_live = 0
    for _ in range(400):
        if state.game_over:
            break
        block = capture_round_end(state, config)
        assert block["live"] == (state.phase in PAUSES), (
            "%s was read as live=%s" % (state.phase, block["live"]))
        seen_live += bool(block["live"])
        actions = legal_actions(state, config)
        if not actions:
            break
        state = apply_action(state, rng.choice(actions), config).state

    assert seen_live, "the whole game never stood in a round end, so nothing was tested"
