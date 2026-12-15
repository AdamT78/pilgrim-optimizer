"""What the board is told about a round end, and when it is told nothing.

THE PANEL IS ON THE BOARD WHETHER OR NOT A ROUND IS ENDING, because the space is reserved for it:
a panel that appeared and vanished would move the seat table and the player board twice a round.
So "nothing is running" is a reading the page asks for at every position, and these guards hold
both halves of that -- the dormant answer and the live one.
"""

from __future__ import annotations

import json
import pathlib
import re
import random

from pilgrim.io.board.round_end import (
    ASKED_BY, DORMANT, PARTS, PAUSES, STEPS, capture_round_end)
from pilgrim.rules.round_end import ROUND_END_SEQUENCE
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import TurnPhase
from pilgrim.rules.transition import apply_action, legal_actions
from pilgrim.setup.generator import generate_setup_scenario


class _Groups:
    """What a position says about its neutral groups, which at this depth is how many there are."""

    def __init__(self, total_count: int):
        self.total_count = total_count


class _AtPhase:
    """A stand-in position, because this reading asks a position exactly two questions.

    IT ASKED ONE UNTIL THE PANEL LEARNED ITS PARTS. The reading was the phase and nothing else;
    publishing the engine's nine parts under the book's five added a second -- whether this table
    has neutral groups at all, which is what decides whether Season End carries their line or
    leaves it out. Both are named here, and the default is a two-player table's six.

    Falsify: make capture_round_end read a third thing off the state, and this stops the file
    dead rather than passing by luck. It already has once, which is how the parts arrived.
    """

    def __init__(self, phase, neutrals: int = 6):
        self.phase = phase
        self.dummy_acolytes = _Groups(neutrals)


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


def _round_ends(tmp_path, players, seed):
    """Every position a round end can be read at, over one deterministic game.

    DRIVEN WITH THE EVENTS OF THE DECISION THAT MADE IT, because that is what the board is handed:
    `Session.last_events` carries exactly this, and a reading taken without them would be a
    reading of a position rather than of what a press did.
    """
    state, config = _a_game(tmp_path, players)
    rng = random.Random(seed)
    for _ in range(400):
        if state.game_over:
            break
        actions = legal_actions(state, config)
        if not actions:
            break
        result = apply_action(state, rng.choice(actions), config)
        yield result.state, result.events
        state = result.state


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


# ---- THE ENGINE'S NINE, UNDER THE BOOK'S FIVE --------------------------------------------------


def _parts_of(block: dict, name: str) -> list[dict]:
    for step in block["steps"]:
        if step["name"] == name:
            return step["parts"]
    raise AssertionError("the reading has no step called %r" % name)


def _by_key(block: dict) -> dict:
    return {part["key"]: part for step in block["steps"] for part in step["parts"]}


def test_every_step_the_engine_takes_has_a_home_under_the_rulebooks_five():
    """The nine are all published, each under exactly one of the book's steps, in the engine's
    order.

    THE PANEL IS THE BOOK'S AND THE GAME IS THE ENGINE'S, and this is the only place the two are
    joined. A part with no home is a thing the game does that the panel cannot say; a part under
    two homes is one event drawn twice; and a part out of order is a round end read in an order
    the engine did not resolve it in -- which is the one question a panel like this exists to
    answer, and the one nobody would notice being wrong.

    AND WHICH BLOCK EACH ONE BELONGS TO IS WRITTEN OUT HERE, which is the one place in this file
    that deliberately restates what the code says. The pairing is not derivable from anything --
    it is the rulebook's, read against the engine's sequence -- so the rulebook has to be written
    down somewhere a guard can hold the code to, and this is that somewhere. Checking only that
    every block is used and every step is published leaves the actual filing free: the neutral
    acolytes could move to Merchant and nothing would notice.

    Falsify: drop a step from the mapping; file one under a second block; reorder them.
    """
    assert [(step.value, under) for step, under, _says in PARTS] == [
        ("excess_cap", "Excess"),
        ("round_advance", "Ship"),
        ("alms_season_end", "Season End"),
        ("dummy_season_move", "Season End"),
        ("merchant_advance", "Merchant"),
        ("trade_route_income", "Merchant"),
        ("confession_boxes", "Start Player"),
        ("first_player_marker", "Start Player"),
        ("start_player_selection", "Start Player"),
    ], "the engine's steps are not filed under the book's five as the book files them"

    mapped = [step for step, _under, _says in PARTS]
    assert mapped == [spec.step for spec in ROUND_END_SEQUENCE], (
        "the parts are not the engine's sequence, in its order: %r" % [s.value for s in mapped])
    assert len(set(mapped)) == len(mapped), "a step is published twice"
    homes = {under for _step, under, _says in PARTS}
    assert homes <= set(STEPS), "a part is filed under %r, which the book does not number" % (
        homes - set(STEPS))
    assert homes == set(STEPS), "the book numbers %r and nothing resolves under it" % (
        set(STEPS) - homes)


def test_a_part_names_the_events_it_would_speak_with():
    """Every part is published with at least one event type, so none can be silent by omission.

    A PART WITH NO EVENTS NEVER SPEAKS AND NOTHING SAYS SO. It would draw as a step that did
    nothing, every round, in every game -- indistinguishable from a step that genuinely did
    nothing, which is the shape of silence this board refuses everywhere else.

    Falsify: publish a part with an empty tuple of events.
    """
    for step, under, says in PARTS:
        assert says, "%s is filed under %s and can never speak" % (step.value, under)


def test_a_part_speaks_only_when_the_engine_says_it_did(tmp_path):
    """Measured over a whole game rather than asserted about one position.

    WHAT THE PANEL IS FOR IS THE DIFFERENCE BETWEEN ROUNDS. The round advance, the Merchant and
    the marker speak at every round end; the cap speaks only when somebody was over it; a season
    end speaks four times a game. A reading that answered the same every round would draw a panel
    that is always right and never informative, and nothing about one position can catch it.

    Falsify: report every part as having spoken; report none; read the events of some other
    decision.
    """
    seen = {}
    rounds = 0
    for state, events in _round_ends(tmp_path, players=2, seed=7):
        block = capture_round_end(state, None, events)
        if not block["live"]:
            continue
        rounds += 1
        for key, part in _by_key(block).items():
            seen.setdefault(key, []).append(part["spoke"])

    assert rounds >= 8, "only %d round ends were reached, which is too few to measure" % rounds
    always = {key for key, said in seen.items() if all(said)}
    never = {key for key, said in seen.items() if not any(said)}
    sometimes = set(seen) - always - never

    assert {"round_advance", "merchant_advance", "first_player_marker"} <= always, (
        "a step that runs every round end was read as silent in one: always=%r" % sorted(always))
    assert "trade_route_income" in never, (
        "the Trade Routes paid somebody before the map was built")
    assert {"alms_season_end", "dummy_season_move"} <= sometimes, (
        "a season end reads the same as every other round: sometimes=%r" % sorted(sometimes))


def test_the_neutral_groups_leave_the_panel_only_where_the_table_has_none():
    """Absent at four players, and present at two and three, read off the position.

    AT FOUR SEATS NOTHING STANDS IN FOR AN EMPTY CHAIR, so the step has no movement to make and
    the panel leaves its line out rather than printing that nothing happened -- nothing COULD
    happen. At two and three the line is there and silent on an ordinary round, which is a
    different sentence and has to look like one.

    THIS GUARD HAS CAUGHT THE FAULT IT IS FOR. The test was written
    `getattr(groups, "total", None) or ()` against a field called `total_count`, so every table
    at every seat count reported no neutral groups and the step vanished from the panel at two
    players as well as at four. A default had turned a wrong field name into a plausible answer.

    Falsify: branch on player_count instead of the position; drop the default back in; mark the
    step absent at every table.
    """
    for phase in PAUSES:
        empty = _by_key(capture_round_end(_AtPhase(phase, neutrals=0), None))
        seated = _by_key(capture_round_end(_AtPhase(phase, neutrals=6), None))
        assert empty["dummy_season_move"]["absent"], (
            "a table with no neutral acolytes still draws their line")
        assert not seated["dummy_season_move"]["absent"], (
            "a table WITH neutral acolytes does not draw their line")
        # AND NOTHING ELSE IS EVER ABSENT. Only one part can be missing from a table.
        gone = [key for key, part in empty.items() if part["absent"]]
        assert gone == ["dummy_season_move"], "%r left the panel as well" % gone


def test_the_engines_own_word_for_a_step_that_is_not_built_is_published():
    """`inert` reaches the page, so the panel can say "not yet" rather than "nothing happened".

    THE TRADE ROUTES RUN EVERY ROUND AND PAY NOBODY, because a trade route is built on a map that
    does not exist yet. Drawn as an ordinary silence that is a part of the game quietly missing
    from the board; published as the engine's own status it is a line the panel can dim and mean
    it.

    Falsify: infer the status from a step that never speaks; publish the board's word for it
    instead of the engine's.
    """
    block = capture_round_end(_AtPhase(next(iter(PAUSES))), None)
    parts = _by_key(block)
    assert parts["trade_route_income"]["status"] == "inert"
    running = {spec.step.value for spec in ROUND_END_SEQUENCE if spec.status == "runs"}
    for key, part in parts.items():
        assert (part["status"] == "runs") == (key in running), (
            "%s is published as %r and the engine calls it otherwise" % (key, part["status"]))


def test_the_part_being_asked_is_the_one_the_pause_stands_in():
    """Exactly one part is asking, and it is the part the phase names.

    BOTH PAUSES ARE INSIDE START PLAYER and they are different questions: the Confession Box is
    asked before the marker is awarded, and who begins is asked after. A panel that put the
    question in the wrong block would ask about the Box under a step that has already resolved.

    Falsify: mark the block rather than the part; mark both; mark the step the other pause names.
    """
    # THE TWO PAIRS, WRITTEN OUT, for the reason the filing is: a guard that walks ASKED_BY and
    # checks each answer against ASKED_BY swaps with it and can never fail. The Box is asked
    # BEFORE the marker and who begins is asked AFTER it, so getting these the wrong way round
    # puts a live question under a step that has already resolved.
    assert {phase.value: step.value for phase, step in ASKED_BY.items()} == {
        "start_player_confession": "confession_boxes",
        "start_player_selection": "start_player_selection",
    }, "the pauses do not stand in the parts they are asking about"
    # AND THEY ARE THE TWO THE ENGINE ITSELF STOPS AT, which is not this file's opinion.
    assert set(ASKED_BY.values()) == {spec.step for spec in ROUND_END_SEQUENCE if spec.pauses}, (
        "a pause stands in a step the engine does not stop at")

    for phase, step in ASKED_BY.items():
        block = capture_round_end(_AtPhase(phase), None)
        asking = [key for key, part in _by_key(block).items() if part["asking"]]
        assert asking == [step.value], (
            "%s is asking %r rather than %s" % (phase, asking, step.value))
        # AND IT IS INSIDE THE BLOCK THE PANEL STANDS LIVE IN, which is the last one.
        assert any(part["asking"] for part in _parts_of(block, "Start Player")), (
            "the question is not inside the step the panel is standing in")


TEMPLATE = (pathlib.Path(__file__).resolve().parents[1]
            / "ui" / "board_v2" / "action_board" / "action_board_v2.html.tmpl")


def _page_wording() -> set[str]:
    """The parts the board has English for, read out of the page's own table."""
    text = TEMPLATE.read_text(encoding="utf-8")
    start = text.index("var ROUND_END_SAYS = {")
    body = text[start:text.index("\n};", start)]
    return set(re.findall(r"^ {2}(\w+):", body, re.M))


def test_the_board_has_words_for_every_part_the_engine_publishes():
    """The feed says which parts spoke; the page says what to call them. Neither side may drift.

    THIS IS THE ONE GUARD THAT SEES BOTH SIDES OF THE SEAM. The lab lane that holds the page is
    deliberately engine-free -- it imports nothing from pilgrim -- so nothing over there can know
    the engine has nine steps, and nothing in the projection can know what the board calls them.
    Here they are both reachable, and a part published with no wording would draw as a step that
    did nothing: silent, every round, in every game.

    THE PAGE REPORTS IT AT RUNTIME TOO, on the note line, because a served game can meet a step
    this page has never been built against. This catches it before anybody has to read a note.

    Falsify: add a step to ROUND_END_SEQUENCE and file it in PARTS without wording it; word a
    part the engine does not publish.
    """
    published = {step.value for step, _under, _says in PARTS}
    worded = _page_wording()
    assert worded, "the page no longer carries a wording table for the round end"
    assert published - worded == set(), (
        "the engine publishes %r and the board has no words for it" % sorted(published - worded))
    assert worded - published == set(), (
        "the board has words for %r, which no round end publishes" % sorted(worded - published))
