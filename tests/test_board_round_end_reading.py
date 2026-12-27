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
    GAME_END_STEPS,
    ASKED_BY, BONUS_PLAYERS, DORMANT, OPENING, PARTS, PAUSES, ROUND_END, SEASON_END_EVENTS,
    SETUP_PARTS, SETUP_STEPS, STEPS, capture_round_end)
from pilgrim.rules.round_end import CONFESSION_BOX_PIETY_BONUS
from pilgrim.rules.round_end import ROUND_END_SEQUENCE
from pilgrim.io.scenarios import load_scenario
from pilgrim.io.transcript import KIND_ACTION, Session
from pilgrim.model.enums import EventType, RoundEndStep, TurnPhase
from pilgrim.rules.transition import apply_action, legal_actions
from pilgrim.setup.generator import generate_setup_scenario


class _Timing:
    """What a position says about where it stands in the game's calendar.

    HERE BECAUSE A RECORD IS TITLED WITH THE ROUND IT IS ABOUT and not the one the position
    stands in: the reading publishes the closing round and its season, and the season is the
    position's own except on the record that closed one.
    """

    def __init__(self, round_number: int = 7, season_number: int = 2):
        self.round_number = round_number
        self.season_number = season_number


class _Groups:
    """What a position says about its neutral groups, which at this depth is how many there are."""

    def __init__(self, total_count: int):
        self.total_count = total_count


class _AtPhase:
    """A stand-in position, and the list of questions this reading asks one.

    IT ASKED ONE, THEN TWO, AND NOW FIVE, and each time this class is what said so. The reading
    was the phase alone; publishing the engine's nine parts added whether the table has neutral
    groups; telling the opening apart from a round boundary added the setup pair and, with it,
    who begins and how many seats have sown. Every one of those arrived as this file failing to
    construct a position, which is exactly what it is for.

    THE DEFAULT IS A GAME IN PROGRESS -- setup done, nobody still to sow -- because that is what
    every guard about a round end is about. The opening is asked for by name.

    Falsify: make capture_round_end read a fifth thing off the state, and this stops the file
    dead rather than passing by luck.
    """

    def __init__(self, phase, neutrals: int = 6, *, opening: bool = False,
                 sown: tuple = (), seats: int = 2, start_player=None, active=None,
                 boxes_used: tuple = (), timing=None, over: bool = False):
        self.phase = phase
        # AND WHETHER THE GAME IS OVER, WHICH IS THE SIXTH THING THIS READING ASKS. The last
        # sequence a game runs pauses nowhere -- the ship comes home after the final round, so
        # there is no start player to name -- and the phase alone cannot tell that from an
        # ordinary turn. False here because every guard in this file but one is about a game
        # still being played.
        self.game_over = over
        self.timing = _Timing() if timing is None else timing
        self.dummy_acolytes = _Groups(neutrals)
        # WHO HAS BOUGHT THE BOX'S PIETY SO FAR, which the position knows only while the boxes
        # are still being asked. See _bonus_seats.
        self.start_player_confession_used = boxes_used
        self.setup_sow_required = opening
        self.setup_sow_complete = not opening
        self.setup_sow_completed_by = sown
        self.player_count = seats
        self.start_player = start_player
        self.active_player = active


def test_the_five_steps_are_the_rulebooks_own():
    """Falsified by publishing the engine's nine, or by renumbering the book's five."""
    assert STEPS == ("Excess", "Ship", "Season End", "Merchant", "Start Player")
    # AND THE LAST SEQUENCE OF ALL IS THE SAME BOOK MINUS WHAT A NEXT ROUND NEEDS. The merchant
    # travels to a round that will not be played and the start player is named for it, so the
    # game ending takes their place rather than standing after them.
    assert GAME_END_STEPS == ("Excess", "Ship", "Season End", "Game End")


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
    # WHAT THE NUMBER MEANS, SAID ONCE, because the number is the whole of the join: the page
    # hangs the walk under the block whose own number matches, so a movement filed under 3 while
    # the book's third step is something else would put the walk in the wrong block of the panel.
    assert STEPS[2] == "Season End", (
        "the book's third step is %r, and the neutral walk is filed under 3 below" % STEPS[2])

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


def test_the_record_holds_across_the_answers_inside_one_round_end():
    """The panel draws the whole sequence, and a sequence is more than one decision.

    THE CONFESSION BOX IS ASKED OF EVERY SEAT THAT CAN REACH ONE, in turn, and each answer is a
    press that comes back with the same round end a step further on. Read from that one answer's
    events, the record said the cap had not spoken, the Ship had not moved and the Merchant had
    stayed where he was -- four of its five steps going quiet, and then filling in again when the
    next seat answered. Reported from play.

    THE READING IS A FUNCTION OF A POSITION AND SOME EVENTS and is right either way; what was
    wrong was which events it was handed. So this is driven BOTH ways over the same pauses, and
    the second of them is the board as it shipped.

    Falsify: hand it the last press; hand it the whole game; clear the sequence at the wrong
    moment, which shows up as the record going quiet one pause early or never going quiet at all.
    """
    session = Session.start(player_count=3, seed=2, deterministic=False)
    rng = random.Random(2 * 13 + 1)
    for _ in range(3000):
        offers = session.legal()[KIND_ACTION]
        if not offers:
            break
        session.decide(KIND_ACTION, rng.choice(offers)["decision_id"])
        if session.state.phase is TurnPhase.START_PLAYER_CONFESSION:
            break
    assert session.state.phase is TurnPhase.START_PLAYER_CONFESSION, (
        "the game did not reach a Confession Box, so this guard is measuring nothing")

    held, forgotten, pauses = [], [], 0
    while session.state.phase in PAUSES:
        pauses += 1
        whole = capture_round_end(session.state, None, session.round_end_events())
        press = capture_round_end(session.state, None, session.last_events())
        held.append({part["key"] for step in whole["steps"]
                     for part in step["parts"] if part["spoke"]})
        forgotten.append({part["key"] for step in press["steps"]
                          for part in step["parts"] if part["spoke"]})
        offers = session.legal()[KIND_ACTION]
        if not offers:
            break
        session.decide(KIND_ACTION, offers[0]["decision_id"])

    assert pauses >= 3, "the round end stopped %d times, which is not enough to tell" % pauses
    # ---- WHAT THE FIRST PRESS DID IS STILL IN THE RECORD AT EVERY LATER PAUSE.
    ran = held[0]
    assert ran, "the press that ran the round end reports nothing happening"
    for n, spoke in enumerate(held[1:], start=1):
        assert ran <= spoke, (
            "pause %d has lost %s from the record" % (n, sorted(ran - spoke)))
    # ---- AND THE RECORD ONLY EVER GROWS. Not strictly at every pause: two seats declining the
    # Box are two answers under one part, so the second says the same as the first and the parts
    # are what the panel draws.
    assert all(held[n - 1] <= held[n] for n in range(1, len(held))), (
        "the record shrank across the pauses: %s" % [sorted(s) for s in held])
    assert held[0] < held[-1], (
        "nothing was added over the whole sequence, so the answers are reaching no part: %s"
        % [sorted(s) for s in held])
    # ---- AND THE BOARD AS IT SHIPPED IS THE OTHER LIST, which forgets it between presses.
    assert not (ran <= forgotten[1]), (
        "the last press alone still carries the first one's work, so the two sources cannot be "
        "told apart here and this guard proves nothing")


def test_the_feed_says_whether_a_figure_reached_the_alms_table(tmp_path):
    """A season end names a winner every time and places a figure only sometimes.

    THE POSITION CANNOT BE ASKED. It holds a table with the figure standing on it, exactly as it
    holds the Merchant on the tile he arrived at -- so the board drew the figure the instant the
    press came back and the record took another second and a half to reach the step that put it
    there. The board holds it off the table until the step is told, and to do that it has to know
    whether a figure is coming at all: held back on a season end that placed nobody, it would
    never arrive.

    TWO EVENTS AND TWO FACTS. `ALMS_SEASON_END` names the seat that leads the table and
    `ALMS_SEASON_REWARD` says whether an acolyte was moved onto it -- the abbey can be empty and
    the table can be full. This publishes the second and leaves the seat to `who`.

    Falsify: publish the winner as the placement; publish it on every step; publish it on a round
    end with no season in it.
    """
    placed, bare = 0, 0
    for players in (2, 3):
        for state, events in _round_ends(tmp_path, players, 5):
            block = capture_round_end(state, None, events)
            # AND THE OPENING IS NOT A ROUND END. It is live and it has blocks, and its blocks are
            # the setup's own two -- no season, no Alms table, nothing to place.
            if not block["live"] or block["kind"] != ROUND_END:
                continue
            parts = {part["key"]: part for step in block["steps"] for part in step["parts"]}
            # THE ENGINE'S OWN ANSWER, read off the events rather than off the reading beside it.
            moved = [dict(event.details).get("moved") for event in events
                     if event.event_type is EventType.ALMS_SEASON_REWARD]
            assert parts["alms_season_end"]["placed"] == bool(moved and moved[0]), (
                "the feed says placed=%r and the engine moved %r"
                % (parts["alms_season_end"]["placed"], moved))
            # AND NOBODY ELSE PLACES ANYTHING, so nobody else claims to.
            claims = [key for key, part in parts.items() if part["placed"]]
            assert claims in ([], ["alms_season_end"]), "%r also claims a placement" % claims
            if parts["alms_season_end"]["placed"]:
                placed += 1
                # AND IT NAMES THE SEAT, because the board has to know whose figure to hold back.
                assert parts["alms_season_end"]["who"], (
                    "a figure was placed and the feed names no seat for it")
            else:
                bare += 1
    # BOTH ANSWERS HAPPEN IN ORDINARY PLAY, which is what makes this worth publishing: a round end
    # with no season in it is most of them, and the seasons are four.
    assert placed >= 2 and bare >= 4, (
        "%d round ends placed a figure and %d did not, which is not both answers" % (placed, bare))

    # ---- AND A SEASON END THAT NAMED A WINNER AND MOVED NOBODY SAYS SO, which the played games
    # above may not reach: the abbey is empty or the table is full, and the engine says `moved`
    # false over an `ALMS_SEASON_END` that spoke perfectly normally. Driven rather than waited for,
    # because the difference between "a seat won" and "a figure arrived" is the whole field.
    at = _AtPhase(TurnPhase.START_PLAYER_SELECTION)
    won = _Said(EventType.ALMS_SEASON_END, winner="player_two", winning_piety=3)
    for moved, wanted in ((True, True), (False, False)):
        gave = _Said(EventType.ALMS_SEASON_REWARD, winner="player_two", moved=moved)
        said = {part["key"]: part
                for step in capture_round_end(at, None, (won, gave))["steps"]
                for part in step["parts"]}
        assert said["alms_season_end"]["placed"] is wanted, (
            "the engine moved=%r and the feed says placed=%r"
            % (moved, said["alms_season_end"]["placed"]))
        # AND THE SEAT IS NAMED EITHER WAY, because who leads the table is the other question.
        assert said["alms_season_end"]["who"] == "player_two"


def test_the_feed_says_where_the_alms_discs_stood(tmp_path):
    """The other half of a season end, and not the half that places a figure.

    A SEASON END CLEARS THE TRACK EVERY TIME AND PLACES A FIGURE ONLY SOMETIMES, so these are two
    facts about one step and neither implies the other -- an empty abbey clears the track and puts
    nothing down. Held back on the wrong one of the two, the discs would never come back.

    SPLIT HERE RATHER THAN ON THE PAGE. The event carries the rows joined, a detail value being a
    string, an int or a bool; a page handed the string would own a format it did not choose.

    Falsify: publish the string; publish it on every step; pair it with the placement; publish it
    on a round end with no season in it.
    """
    seen, cleared = 0, 0
    for players in (2, 3):
        for state, events in _round_ends(tmp_path, players, 3):
            block = capture_round_end(state, None, events)
            if not block["live"] or block["kind"] != ROUND_END:
                continue
            seen += 1
            parts = {part["key"]: part for step in block["steps"] for part in step["parts"]}
            said = [dict(event.details).get("from_positions") for event in events
                    if event.event_type is EventType.ALMS_RESET]
            if not said:
                assert parts["alms_season_end"]["discs"] is None, (
                    "no season end cleared the track and the feed says the discs stood on %r"
                    % parts["alms_season_end"]["discs"])
                continue
            cleared += 1
            # ONE ROW PER SEAT, AS NUMBERS, IN SEAT ORDER.
            assert parts["alms_season_end"]["discs"] == [
                int(one) for one in str(said[0]).split(",")], (
                "the feed says %r where the engine cleared %r"
                % (parts["alms_season_end"]["discs"], said[0]))
            assert len(parts["alms_season_end"]["discs"]) == players, (
                "%d rows for a table of %d" % (len(parts["alms_season_end"]["discs"]), players))
            # AND NOBODY ELSE CLEARS ANYTHING.
            claims = [key for key, part in parts.items() if part["discs"]]
            assert claims == ["alms_season_end"], "%r also claims to have cleared the track" % claims
    assert seen >= 6 and cleared >= 2, (
        "%d live round ends and %d of them cleared the track, which is not both answers"
        % (seen, cleared))

    # ---- AND THE TRACK IS CLEARED BY A SEASON END THAT PLACED NOBODY, which the played games may
    # not reach. The two are published apart because a board holding the discs on the placement
    # would hold them for the rest of the game on a season end with an empty abbey.
    at = _AtPhase(TurnPhase.START_PLAYER_SELECTION)
    won = _Said(EventType.ALMS_SEASON_END, winner="player_two", winning_piety=3)
    gave = _Said(EventType.ALMS_SEASON_REWARD, winner="player_two", moved=False)
    wiped = _Said(EventType.ALMS_RESET, reset_to=0, from_positions="2, 5, 0")
    said = {part["key"]: part
            for step in capture_round_end(at, None, (won, gave, wiped))["steps"]
            for part in step["parts"]}
    assert said["alms_season_end"]["placed"] is False, "the fixture no longer places nobody"
    assert said["alms_season_end"]["discs"] == [2, 5, 0], (
        "a season end that placed nobody still cleared the track, and the feed says %r"
        % said["alms_season_end"]["discs"])


def test_a_movement_names_a_block_the_panel_will_find(tmp_path):
    """The step is a reference, and this is the thing it has to refer to.

    THE PAGE HANGS A WALK UNDER THE BLOCK WHOSE OWN NUMBER MATCHES -- `_tellsTheWalks` in the
    board's template -- so a movement naming a step no block carries is a walk that never plays,
    over a panel reporting the step resolved. That is what shipped: the page compared the number
    against the block's heading instead, matched nothing at any step of any round end, and the
    neutral groups stood still through the whole telling.

    AND THE BLOCK IS FOUND BY WHAT IT CARRIES, not by its number. Saying the reference lands on
    block 3 says nothing if block 3 is not where the neutral move resolved; saying it lands on
    the block whose own parts include that move says the reference is right whatever the book is
    renumbered to.

    Falsify: file the movement under a step the book does not have; file it under a block that
    does not carry the neutral move; publish the heading instead of the number.
    """
    seen = 0
    for players in (2, 3):
        for state, events in _round_ends(tmp_path, players, 11):
            block = capture_round_end(state, None, events)
            if not (block["live"] and block["moves"]):
                continue
            seen += 1
            numbers = {step["n"] for step in block["steps"]}
            carries = [step["n"] for step in block["steps"]
                       if any(part["key"] == "dummy_season_move" and part["spoke"]
                              for part in step["parts"])]
            for move in block["moves"]:
                assert move["step"] in numbers, (
                    "a movement names step %r and the panel draws blocks %s"
                    % (move["step"], sorted(numbers)))
                assert [move["step"]] == carries, (
                    "the walk is filed under step %r and the neutral move resolved under %s"
                    % (move["step"], carries))
    # AND A LIVE ROUND END CARRYING MOVEMENTS IS THE ORDINARY CASE, not a rarity this had to hunt
    # for: the sequence pauses at the start player every round, with the season's walks behind it.
    assert seen >= 4, "only %d live round ends carried a movement to check" % seen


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
    deterministic two-seat game and every position either is one of the engine's own pauses, or
    is the opening, or is told there is no round end.

    THE OPENING IS THE THIRD ANSWER AND IT WAS NOT ALWAYS. It shares a phase with a round
    boundary, so until the reading could tell them apart every game's first position was read as
    a round end -- and this guard passed, because a round end is what it was looking for.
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
    seen = {ROUND_END: 0, OPENING: 0, None: 0}
    for _ in range(400):
        if state.game_over:
            break
        block = capture_round_end(state, config)
        opening = bool(state.setup_sow_required) and not bool(state.setup_sow_complete)
        expected = OPENING if opening else (ROUND_END if state.phase in PAUSES else None)
        assert block["kind"] == expected, (
            "%s was read as %r and is %r" % (state.phase, block["kind"], expected))
        assert block["live"] == (expected is not None), (
            "%s was read as live=%s" % (state.phase, block["live"]))
        seen[block["kind"]] += 1
        actions = legal_actions(state, config)
        if not actions:
            break
        state = apply_action(state, rng.choice(actions), config).state

    assert seen[ROUND_END], "the whole game never stood in a round end, so nothing was tested"
    assert seen[OPENING], "the game never passed through its own opening"
    assert seen[None], "the game was never read as an ordinary moment of a round"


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
    # THE OPENING'S TWO COUNT TOO. They are drawn by the same block and worded from the same
    # table, so a setup part with no English fails in exactly the way a round end's would.
    published = {step.value for step, _under, _says in PARTS} | set(SETUP_PARTS)
    worded = _page_wording()
    assert worded, "the page no longer carries a wording table for the round end"
    assert published - worded == set(), (
        "the engine publishes %r and the board has no words for it" % sorted(published - worded))
    assert worded - published == set(), (
        "the board has words for %r, which no round end publishes" % sorted(worded - published))


# ---- THE OPENING, WHICH IS NOT A ROUND END ------------------------------------------------------


class _Seat:
    """A seat, as the engine names one."""

    def __init__(self, name: str):
        self.name = name


def test_a_game_that_has_not_started_is_not_read_as_a_round_that_has_ended():
    """The first position of every game was reporting four resolved steps of a round end.

    A GAME OPENS AT `start_player_selection`, WHICH IS ALSO EVERY ROUND BOUNDARY. So the reading
    went live at the opening and said the cap, the Ship, a season end and the Merchant had
    resolved -- over a table where nothing had been played and no round existed to end. Nothing
    threw and nothing looked broken; the panel simply said it.

    THE PAIR IS WHAT TELLS THEM APART, and neither half can do it alone: a setup sow is required,
    and not every seat has taken one. That is true across both phases of the opening and false
    the moment a round is being played.

    Falsify: key the opening off the phase; off a null start player, which stops being true as
    soon as somebody is named with three sows still to come; read a round end at the opening.
    """
    opening = capture_round_end(
        _AtPhase(TurnPhase.START_PLAYER_SELECTION, opening=True, seats=4), None)
    assert opening["kind"] == OPENING, "a game's first position is read as %r" % opening["kind"]
    assert [step["name"] for step in opening["steps"]] == list(SETUP_STEPS)
    assert "Excess" not in [step["name"] for step in opening["steps"]], (
        "the opening reports steps of a round end")

    # AND THE SAME PHASE MID-GAME IS STILL A ROUND END, which is the other half of the claim.
    boundary = capture_round_end(_AtPhase(TurnPhase.START_PLAYER_SELECTION), None)
    assert boundary["kind"] == ROUND_END
    assert [step["name"] for step in boundary["steps"]] == list(STEPS)


def test_the_opening_carries_no_numerals_because_the_rulebook_numbers_nothing_there():
    """The book numbers the round end's five and numbers the opening's steps not at all.

    A "1" OVER THE ONLY STEP THERE IS WOULD BE A COUNT OF NOTHING. The panel's own title says
    which phase it is drawing; the numerals are the rulebook's and belong to the five.

    Falsify: number the opening's steps; drop the numbers off the round end's.
    """
    opening = capture_round_end(
        _AtPhase(TurnPhase.START_PLAYER_SELECTION, opening=True), None)
    assert [step["n"] for step in opening["steps"]] == [None, None]
    boundary = capture_round_end(_AtPhase(TurnPhase.START_PLAYER_SELECTION), None)
    assert [step["n"] for step in boundary["steps"]] == [1, 2, 3, 4, 5]


def test_the_opening_asks_who_begins_and_then_waits_on_the_sows():
    """Two phases, two different blocks live, and nothing claimed before it has happened.

    NOTHING IS SAID ABOUT WHO BEGINS WHILE IT IS STILL BEING ASKED, for the reason the round
    end's live block says nothing about the step it is standing on: a line naming a start player
    over a table still choosing one is the panel answering itself.

    AND A SETUP SOW IS NOT ANSWERED IN THE PANEL. It is taken on the wheel, so the sow block
    names the seat the table is waiting on and does not ask.

    Falsify: name a start player while the question is open; mark the sow as asking; leave the
    sow block live while the naming is.
    """
    naming = capture_round_end(
        _AtPhase(TurnPhase.START_PLAYER_SELECTION, opening=True, seats=4), None)
    first, second = naming["steps"]
    assert first["state"] == "live" and second["state"] == "ahead"
    assert first["parts"][0]["asking"] is True
    assert first["parts"][0]["who"] is None, "a start player is named while it is being asked"
    assert first["parts"][0]["spoke"] is False

    sowing = capture_round_end(
        _AtPhase(TurnPhase.SETUP_SOW, opening=True, seats=4, sown=(1, 2),
                 start_player=_Seat("PLAYER_THREE"), active=_Seat("PLAYER_FOUR")), None)
    first, second = sowing["steps"]
    assert first["state"] == "done" and second["state"] == "live"
    assert first["parts"][0]["who"] == "player_three", (
        "the named start player is %r" % first["parts"][0]["who"])
    assert second["parts"][0]["asking"] is False, "the panel claims to be taking a sow"
    assert second["parts"][0]["who"] == "player_four", "the sow does not say who it waits on"


def test_the_sows_counted_are_the_ones_the_engine_recorded():
    """How many seats have sown is the length of the engine's own list, and not a guess.

    THE POSITION CARRIES `setup_sow_completed_by`, the seats that have taken one. A projection
    that counted acolytes on the board, or subtracted phases, would be working out a thing the
    engine has already written down -- and would answer differently the first time a sow placed
    more than one.

    Falsify: count something else; report the seats as the count; swap the pair.
    """
    for sown, seats in ((0, 2), (1, 2), (0, 4), (3, 4)):
        block = capture_round_end(
            _AtPhase(TurnPhase.SETUP_SOW, opening=True, seats=seats,
                     sown=tuple(range(sown)), start_player=_Seat("PLAYER_ONE"),
                     active=_Seat("PLAYER_TWO")), None)
        part = block["steps"][1]["parts"][0]
        assert (part["done"], part["of"]) == (sown, seats), (
            "%d of %d seats sown reads as %r of %r" % (sown, seats, part["done"], part["of"]))


def test_every_reading_carries_the_same_fields_whichever_it_is():
    """Dormant, a round end and the opening are one shape, so the page reads one block.

    A FIELD THAT EXISTS ON ONE SIDE ONLY IS A FIELD THE PAGE READS AS UNDEFINED, and the build
    hands the page DORMANT directly -- it has no recorded round end to project -- so a key the
    dormant reading lacks is one the built board never sees.

    Falsify: add a field to one reading and not the others.
    """
    boundary = capture_round_end(_AtPhase(next(iter(PAUSES))), None)
    opening = capture_round_end(
        _AtPhase(TurnPhase.START_PLAYER_SELECTION, opening=True), None)
    assert set(DORMANT) == set(boundary) == set(opening), (
        "the three readings carry different fields: %r" % [
            sorted(set(DORMANT)), sorted(set(boundary)), sorted(set(opening))])


def test_the_opening_has_no_movements_to_draw():
    """A setup sow moves acolytes and never a neutral group, so there is never a walk.

    Falsify: carry a round end's movements into the opening.
    """
    opening = capture_round_end(
        _AtPhase(TurnPhase.SETUP_SOW, opening=True, start_player=_Seat("PLAYER_ONE"),
                 active=_Seat("PLAYER_TWO")), None)
    assert opening["moves"] == []


# ---- WHAT A CONFESSION BOX LENT, AND TO WHOM ----------------------------------------------------


class _Said:
    """One event, as the engine shapes one: a kind and a tuple of pairs."""

    def __init__(self, event_type, **details):
        self.event_type = event_type
        self.details = tuple(details.items())


def _marker(bonus_players: str):
    return _Said(EventType.START_PLAYER_MARKER, highest_effective_piety=6,
                 confession_bonus_players=bonus_players)


def _boosted(block: dict) -> dict:
    return {part["key"]: part.get("boosted") for step in block["steps"] for part in step["parts"]}


def test_the_seats_that_bought_the_boxs_piety_are_read_off_the_marker_that_used_them():
    """The comma-joined field becomes a list, and an empty one is nobody.

    AN EMPTY STRING SPLIT NAIVELY IS ONE SEAT CALLED "", which the board would then look up, fail
    to place, and draw a bonus beside nothing. The split drops the empties here, once.

    Falsify: split without dropping empties; read the field off another event; report the string.
    """
    at = _AtPhase(TurnPhase.START_PLAYER_SELECTION)
    two = _boosted(capture_round_end(at, None, (_marker("player_one,player_two"),)))
    assert two["first_player_marker"] == ["player_one", "player_two"]
    none = _boosted(capture_round_end(at, None, (_marker(""),)))
    assert none["first_player_marker"] == [], "an empty field became %r" % (
        none["first_player_marker"],)
    silent = _boosted(capture_round_end(at, None, ()))
    assert silent["first_player_marker"] == [], "a round end with no marker event lent piety"


def test_only_the_marker_can_say_who_bought_the_boxs_piety():
    """One part carries the list, because one step is where the bonus is spent.

    THE BOX'S OWN STEP CANNOT SAY IT. Each player answers on a decision of their own, so no
    single position's events hold more than the last one's -- the whole set survives in exactly
    one place, the event that awarded the marker using them.

    Falsify: file the list under the Confession Box; under every part; under none.
    """
    assert set(BONUS_PLAYERS) == {RoundEndStep.FIRST_PLAYER_MARKER}, (
        "the bonus list is filed under %r" % sorted(step.value for step in BONUS_PLAYERS))
    boosted = _boosted(capture_round_end(
        _AtPhase(TurnPhase.START_PLAYER_SELECTION), None, (_marker("player_one"),)))
    carried = [key for key, seats in boosted.items() if seats]
    assert carried == ["first_player_marker"], "%r also carried seats" % carried


def test_the_amount_lent_is_the_rules_number_and_not_a_second_copy_of_it():
    """Two is pilgrim/rules/round_end.py's, and the board prints what it is told.

    A 2 ON THE PAGE WOULD BE THE RULES' NUMBER SPELLED SOMEWHERE NOTHING CHECKS, and the day the
    Box lends three the board would go on saying two, confidently, for as long as nobody looked.

    AND COMPARING THE VALUE CANNOT CATCH THAT, which is why the source is read as well. A literal
    2 in the projection equals the constant today and equals it in this assertion too -- the
    guard and the fault agree, and the test passes. A mutation showed exactly that. What has to
    be held is where the number comes from.

    Falsify: write the number in the projection; drop it from the reading; compare only the value.
    """
    block = capture_round_end(_AtPhase(TurnPhase.START_PLAYER_SELECTION), None, (_marker(""),))
    for step in block["steps"]:
        for part in step["parts"]:
            assert part["bonus"] == CONFESSION_BOX_PIETY_BONUS, (
                "%s publishes a bonus of %r" % (part["key"], part["bonus"]))

    source = (pathlib.Path(__file__).resolve().parents[1]
              / "pilgrim" / "io" / "board" / "round_end.py").read_text(encoding="utf-8")
    assert "CONFESSION_BOX_PIETY_BONUS" in source, (
        "the projection no longer asks the rules what a Box lends")
    assert not re.search(r'"bonus":\s*\d', source), (
        "the projection publishes a bonus it wrote down itself")


def test_a_real_game_reaches_a_marker_awarded_on_a_box_and_says_so():
    """Measured, because the field this rests on is one the engine could rename in silence.

    THE POSITION HAS ALREADY FORGOTTEN BY THEN. `start_player_confession_used` is cleared by the
    very transition that creates the pause the board is standing in, so a projection that asked
    the position would report nobody at exactly the moment the question is asked. The event is
    the only place it survives, and this drives a game that proves the event carries it.

    Falsify: read the list off the position; off an event the pause does not carry.
    """
    seen = []
    for seed in (2, 8, 15):
        session = Session.start(player_count=2, seed=seed, deterministic=False)
        if "confession_box" not in {name for name, _ in session.state.building_availability}:
            continue
        rng = random.Random(seed)
        for _ in range(4000):
            actions = session.legal()[KIND_ACTION]
            if not actions:
                break
            session.decide(KIND_ACTION, rng.choice(actions)["decision_id"])
            block = capture_round_end(session.state, session.config, session.last_events())
            if not block["live"] or block["kind"] != ROUND_END:
                continue
            for seats in _boosted(block).values():
                if seats:
                    seen.append((seed, tuple(seats)))
                    break
            if seen:
                break
        if seen:
            break
    assert seen, (
        "no game reached a marker awarded on a Confession Box, so the field this rests on was "
        "never exercised")


def test_the_box_shows_beside_a_piety_as_soon_as_it_is_bought():
    """The position knows while the boxes are still being asked, and only then.

    THAT IS THE WINDOW A PLAYER IS LOOKING AT THE TABLE IN. They hire a Box and expect their
    piety to say so at once -- not when the marker lands, which at a full table is three
    questions later. Read only off the marker's event, the board showed nothing for the whole of
    the phase, and the phase is where the decision is being made.

    AND THE POSITION FORGETS AT THE AWARD, which is why the event is still the source from the
    selection pause on. Two places, two moments, and each is asked where it knows.

    Falsify: read only the event; read only the position; carry the position's answer past the
    award.
    """
    asking = capture_round_end(
        _AtPhase(TurnPhase.START_PLAYER_CONFESSION, boxes_used=(_Seat("PLAYER_TWO"),)), None)
    boxes = _boosted(asking)["confession_boxes"]
    assert boxes == ["player_two"], (
        "a seat that has bought the Box's piety reads as %r while the boxes are asked" % (boxes,))

    # AND THE MARKER'S PART IS SILENT UNTIL THERE IS A MARKER EVENT, so the two never double up.
    assert _boosted(asking)["first_player_marker"] == []

    # AT THE SELECTION PAUSE THE POSITION HAS FORGOTTEN AND THE EVENT HAS NOT.
    after = capture_round_end(
        _AtPhase(TurnPhase.START_PLAYER_SELECTION), None, (_marker("player_two"),))
    assert _boosted(after)["confession_boxes"] == []
    assert _boosted(after)["first_player_marker"] == ["player_two"]


def test_the_merchant_says_where_he_set_out_from():
    """The position has him on the tile he arrived at, so only the event knows the other end.

    A WAGON ANIMATED FROM WHERE HE NOW STANDS ROLLS HIM ONE TILE FURTHER than the game did. The
    engine resolves the round end inside one action, so the board is always handed the arrival;
    the departure survives in `MERCHANT_ADVANCE`'s `from_duty` and nowhere else it can reach.

    A DUTY AND NOT A POSITION, because that is what the page calls the tile he stands on. The
    neutral groups are named by ring position and the Merchant by duty: two vocabularies by
    appearance, one rule -- each is named the way the thing that moves is keyed.

    Falsify: publish the arrival; read the field off another event; name it by position.
    """
    at = _AtPhase(TurnPhase.START_PLAYER_SELECTION)
    said = _Said(EventType.MERCHANT_ADVANCE, from_duty="produce",
                 to_duty="construct", to_position="east")
    parts = {part["key"]: part for step in capture_round_end(at, None, (said,))["steps"]
             for part in step["parts"]}
    assert parts["merchant_advance"]["from"] == "produce", (
        "the Merchant set out from %r" % parts["merchant_advance"]["from"])
    # AND NOBODY ELSE TRAVELS, so nobody else carries one.
    travelled = [key for key, part in parts.items() if part["from"]]
    assert travelled == ["merchant_advance"], "%r also claims to have set out" % travelled
    # AND A ROUND END WITH NO MERCHANT EVENT CLAIMS NO DEPARTURE.
    quiet = {part["key"]: part for step in capture_round_end(at, None, ())["steps"]
             for part in step["parts"]}
    assert quiet["merchant_advance"]["from"] is None
    # NOR ONE WHOSE EVENT DOES NOT NAME IT, which is the case the absent one cannot reach: with
    # no events at all the lookup never runs, so a departure invented inside it would go unseen.
    nameless = _Said(EventType.MERCHANT_ADVANCE, to_duty="construct", to_position="east")
    unsaid = {part["key"]: part for step in capture_round_end(at, None, (nameless,))["steps"]
              for part in step["parts"]}
    assert unsaid["merchant_advance"]["from"] is None, (
        "a Merchant event that names no departure was read as %r"
        % unsaid["merchant_advance"]["from"])


def _records_over_a_game(players=2, seed=606, wanted=8):
    """Every live round-end reading of one deterministic game, with the position beside it.

    HANDED THE ROUND END'S OWN EVENTS, which is what the server hands it: a round end spans
    several decisions and the one that ran it is not the one being answered.
    """
    session = Session.start(player_count=players, seed=seed, deterministic=True)
    seen, last = [], None
    for _ in range(3000):
        if len(seen) >= wanted:
            break
        block = capture_round_end(session.state, None, session.round_end_events())
        if block["kind"] == ROUND_END:
            here = (block["round"], session.state.timing.round_number)
            if here != last:                       # one entry per round end, not per pause
                closed = any(event.event_type in SEASON_END_EVENTS
                             for event in session.round_end_events())
                seen.append({"record": block, "round": session.state.timing.round_number,
                             "season": session.state.timing.season_number, "closed": closed})
                last = here
        offers = session.legal()[KIND_ACTION]
        if not offers:
            break
        session.decide(KIND_ACTION, offers[0]["decision_id"])
    return seen


def test_a_record_names_the_round_that_ENDED_and_not_the_one_that_began():
    """The panel's title comes from this field, and the position is the wrong place to get it.

    A ROUND END IS ASKED ABOUT AFTER THE ENGINE HAS ADVANCED. At the Start Player question that
    closes round 1 the position already reads round 2 -- so a panel titling its record from the
    position called round 1's end "Round 2 - Spring", and every building arriving in round 2
    turned live on the stack while the record of round 1 was still being told. Reported from play.

    READ AND NOT SUBTRACTED. `ROUND_ADVANCE` carries both sides of the step, so the round that
    closed is a thing the engine says.

    Falsify: publish the position's round; publish the Ship's completed rounds, which is the same
    number by luck in an unbroken game and not in one resumed from a scenario; name nothing.
    """
    seen = _records_over_a_game()
    assert len(seen) >= 4, "only %d round ends were reached, which tells little" % len(seen)
    # ---- THE ROUNDS COME OUT IN ORDER AND START AT THE FIRST ONE.
    assert [one["record"]["round"] for one in seen] == list(range(1, len(seen) + 1)), (
        "the records name rounds %s" % [one["record"]["round"] for one in seen])
    # ---- AND EVERY ONE OF THEM IS A ROUND THE POSITION HAS ALREADY LEFT, which is the whole
    # point: if these two were ever equal the field would be worth nothing.
    for one in seen:
        assert one["record"]["round"] == one["round"] - 1, (
            "a record of round %r was read at a position standing in round %r"
            % (one["record"]["round"], one["round"]))


def test_the_season_a_record_belongs_to_steps_back_only_where_one_closed():
    """A season end advances the season inside the sequence the panel is drawing.

    SO THE RECORD THAT CLOSED A SEASON IS THE ONE RECORD whose season is not the position's: round
    6's end read "Round 7 - Summer" where it should read "Round 6 - Spring". Every other record
    belongs to the season the position is still in.

    AND NOT WORKED OUT FROM THE ROUND NUMBER. Seasons are ship-triggered here, so there is no
    rounds-per-season sum that answers this -- see `is_season_end` in pilgrim/rules/timing.py,
    which says as much about its own cadence.

    Falsify: step back on every record; step back on none; count rounds into seasons.
    """
    seen = _records_over_a_game()
    closed = [one for one in seen if one["closed"]]
    ordinary = [one for one in seen if not one["closed"]]
    assert closed and ordinary, (
        "this game reached %d records that closed a season and %d that did not, so one half of "
        "the claim is untested" % (len(closed), len(ordinary)))
    for one in ordinary:
        assert one["record"]["season"] == one["season"], (
            "an ordinary round end in season %r was recorded as season %r"
            % (one["season"], one["record"]["season"]))
    for one in closed:
        assert one["record"]["season"] == one["season"] - 1, (
            "the record that closed season %r was recorded as season %r, which is the season "
            "that had not started yet" % (one["record"]["season"], one["season"]))


def test_a_board_with_no_round_end_names_no_round():
    """Dormant and the opening name neither a round nor a season.

    A `1` HERE WOULD BE A ROUND NOBODY PLAYED, and the page falls back to the position's own round
    when the reading names none -- which is right for a game being played, where the round the
    board is showing IS the round it stands in.

    Falsify: publish the position's round on a dormant reading; publish round 1 for the opening.
    """
    assert DORMANT["round"] is None and DORMANT["season"] is None, (
        "the dormant reading names a round: %r" % {k: DORMANT[k] for k in ("round", "season")})
    opening = capture_round_end(_AtPhase(TurnPhase.START_PLAYER_SELECTION, opening=True), None)
    assert opening["kind"] == OPENING
    assert opening["round"] is None and opening["season"] is None, (
        "the opening names a round: %r" % {k: opening[k] for k in ("round", "season")})


def test_what_says_a_season_closed_is_the_steps_own_events():
    """The season-end events are taken from the parts table, not listed again beside it.

    TWO OF THE ENGINE'S NINE PARTS SIT UNDER THE BOOK'S "SEASON END" and between them they are
    what a season closing looks like in the log. A list written out a second time is the same fact
    with two homes, disagreeing the day a part moves between steps.

    Falsify: hard-code the two event types; take the union of every part's events; take none.
    """
    assert SEASON_END_EVENTS == frozenset(
        kind for _, name, kinds in PARTS if name == "Season End" for kind in kinds)
    assert SEASON_END_EVENTS, "nothing is named as a season closing"
    # ---- AND IT IS NOT EVERY PART'S EVENTS, which would make every round end look like one.
    whole = frozenset(kind for _, _, kinds in PARTS for kind in kinds)
    assert SEASON_END_EVENTS < whole, (
        "every event in the round end counts as a season closing, so every record would step its "
        "season back")


def test_the_last_sequence_a_game_runs_ends_on_the_game_and_not_on_a_next_round() -> None:
    """Falsified by the panel going dark at the end of a game, and by it drawing a next round.

    THE ONE SEQUENCE THAT PAUSES NOWHERE. Both of a round boundary's pauses live under Start
    Player; the fourth season end is the ship coming home after the final round, so there is
    no start player to name and no pause to read the reading from. Keyed on the pause table
    alone -- which is what this did -- the season end that decides the game was the only one
    the panel never drew: it ran, in full, and the board said nothing.

    AND FOUR BLOCKS AND NOT FIVE. A merchant does not travel to a round nobody will play, so
    what follows the season end is the game ending.

    THE ROUND AND THE SEASON ARE THE POSITION'S OWN HERE, which is the opposite of every other
    record and for one reason: the engine stops where it stands rather than advancing past it.
    Taken as read from the other records, this one would be titled round nothing, season 3.
    """
    from pilgrim.io.board.round_end import ENDING, capture_round_end
    from pilgrim.io.scenarios import load_scenario
    from pilgrim.rules.transition import apply_action, legal_actions

    loaded = load_scenario("positions/season_four_about_to_end.json")
    state, config = loaded.state, loaded.config
    events: list = []
    while not state.game_over:
        actions = legal_actions(state, config)
        assert actions, "the game stopped before it ended"
        outcome = apply_action(state, actions[0], config)
        state, events = outcome.state, list(outcome.events)

    reading = capture_round_end(state, config, tuple(events))
    assert reading["live"] is True, "the panel went dark at the end of the game"
    assert reading["kind"] == ENDING, reading["kind"]
    assert [step["name"] for step in reading["steps"]] == [
        "Excess", "Ship", "Season End", "Game End",
    ], "the last sequence is not the four blocks it has: %s" % [
        step["name"] for step in reading["steps"]
    ]
    assert reading["steps"][-1]["state"] == "live", (
        "the game ending is not the block the sequence counts to"
    )
    assert reading["asking"] is None and reading["waiting"] is None, (
        "the end of a game is waiting on somebody: %s" % reading
    )
    assert (reading["round"], reading["season"]) == (
        state.timing.round_number, state.timing.season_number
    ), "the record is titled with a round or season the engine already left: %s" % reading
