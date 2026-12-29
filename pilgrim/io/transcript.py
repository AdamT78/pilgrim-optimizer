"""A game as a setup and the decisions taken from it, in the order they were taken.

ONE SENTENCE IS THE WHOLE IDEA: a game is a setup and an ordered list of decisions, and everything
else is derived. The position after any number of them is `position_at`; a save is the transcript
itself; a playback is the same projection at a different index; and a line a search chose is a
list of this shape, so a human can read it on the board that plays the game.

NOT `write_replay_log`, WHICH IS A DIFFERENT THING WITH A SIMILAR NAME. That writes a state
snapshot and the events a turn produced -- the engine's OUTPUT, a record of what happened. This is
the engine's INPUT: what was chosen. The distinction is the point rather than a nicety. Replaying
events re-applies effects and goes stale the moment a rule changes; replaying decisions asks the
engine again and is still right afterwards, or fails loudly where the rule moved under it.

WHY IT IS SAFE TO BUILD ON. Every use of `random` in this package is in `pilgrim/setup/generator`,
seeded; nothing in `pilgrim/rules/` touches it. So a position IS a function of its setup and its
decisions, and `test_a_transcript_replays_to_the_position_it_came_from` holds that after EVERY
decision rather than at the end of a game, because a spine resting on determinism and not testing
it is resting on a hope.
"""

from __future__ import annotations

import dataclasses
import enum
import hashlib
import json
import pathlib
import tempfile
from dataclasses import dataclass, field
from typing import Any

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import GameAction, action_id
from pilgrim.model.enums import TurnPhase
from pilgrim.model.state import GameState, TurnProgress
from pilgrim.rules.transition import (
    apply_action,
    apply_turn_step,
    legal_actions,
    turn_step_id,
    turn_steps,
)
from pilgrim.setup.generator import generate_setup_scenario

# THE TWO KINDS OF INPUT A TURN TAKES, AND WHY THEY SHARE ONE LIST.
#
# The engine is asked two different questions by two different functions: `apply_action` takes the
# turn's action and `apply_turn_step` takes a committed building step -- a relocation, a hire --
# and a turn can interleave them, a hire first and the action after. Two lists would have to be
# zipped back together in the right order to replay, and the order is the only thing that cannot
# be recovered afterwards. So: one list in the order things happened, each entry saying which kind
# it is, and replay is a fold rather than a merge.
KIND_ACTION = "action"
KIND_TURN_STEP = "turn_step"
KINDS = (KIND_ACTION, KIND_TURN_STEP)

# WHO MAY HOLD A SEAT. Taken from the vocabulary the old play server already used rather than
# invented here, because a transcript that calls them something else makes two names for one idea.
ROLE_HUMAN = "human"
ROLE_BOT = "bot"
ROLES = (ROLE_HUMAN, ROLE_BOT)


@dataclass(frozen=True, slots=True)
class Setup:
    """Where a game started, said twice on purpose.

    BOTH THE SEED AND THE POSITION IT GREW INTO. The seed alone is small and regenerable and would
    have broken every old save the day `generate_setup_scenario` changed -- quietly, by replaying
    into a different game. The generated scenario alone is durable and says nothing about where it
    came from. Keeping both costs a few kilobytes and buys a guard: replay starts from the stored
    `scenario`, and `regenerates()` asks whether the seed still produces it, so generator drift is
    a loud failure instead of a corrupted history.

    THE SEED IS ALSO THE PLAYER'S. It is chosen beside the player count when a game is started,
    which makes it something somebody picked rather than an implementation detail, and something
    they will want to see again.
    """

    player_count: int
    seed: int
    scenario: dict[str, Any]
    #: Whether the timeline is the one the rulebook prints rather than the one the dice gave.
    #: Part of the setup and not a detail of it: a save that lost this would regenerate into a
    #: different game at the same seed, which is the exact failure `regenerates` exists to catch.
    deterministic: bool = False

    def regenerates(self) -> bool:
        """Does the seed still produce the position stored beside it?"""
        return generate_setup_scenario(
            player_count=self.player_count,
            seed=self.seed,
            deterministic=self.deterministic,
        ) == self.scenario


@dataclass(frozen=True, slots=True)
class Decision:
    """One thing somebody chose, named the way the engine names it.

    THE ID IS THE DURABLE PART and `fields` is the audit trail. `action_id` is readable and is
    deliberately not a position in a list -- a menu index means nothing once the list is
    regenerated -- so quoting it back survives the options being generated in another order. The
    fields are kept beside it because a transcript nobody can read is a transcript nobody checks.

    AND IT SAYS WHO. Nothing in the first milestone needs the seat and the role, and both are one
    field now and a migration later: a server deciding whose submission to accept needs them, and
    so does anyone reading a search's line who wants to know which decisions were a person's.
    """

    kind: str
    decision_id: str
    seat: str
    role: str = ROLE_HUMAN
    fields: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError("a decision is %s, not %r" % (" or ".join(KINDS), self.kind))
        if self.role not in ROLES:
            raise ValueError("a seat is held by %s, not %r" % (" or ".join(ROLES), self.role))


@dataclass(frozen=True, slots=True)
class Transcript:
    """A setup and the decisions taken from it. The whole of a saved game."""

    setup: Setup
    decisions: tuple[Decision, ...] = ()

    def with_decision(self, decision: Decision) -> Transcript:
        return dataclasses.replace(self, decisions=self.decisions + (decision,))

    def truncated_to(self, count: int) -> Transcript:
        """The same game with the last decisions taken back.

        UNDO IS TRUNCATION, which is the one place this list is not append-only. The old server's
        reset-turn is this with a count that walks back to the start of a turn. Playback has to
        know a game it is reading may have had moves taken back -- what it cannot see is a move
        that was taken back, because it is not here.
        """
        if not 0 <= count <= len(self.decisions):
            raise ValueError("cannot keep %d of %d decisions" % (count, len(self.decisions)))
        return dataclasses.replace(self, decisions=self.decisions[:count])

    def token(self) -> str:
        """A short name for exactly this game, as far as it has been played.

        FOR REJECTING A SUBMISSION THAT QUOTED A LIST THAT HAS SINCE MOVED. Two clients looking at
        the same board, or one that double-pressed, both send a decision read off a position that
        is no longer the position -- and the only honest way to refuse that is to name the state
        the list came from. A digest of the transcript rather than a count of it: two games of the
        same length are not the same game, and a count can be guessed.
        """
        encoded = json.dumps(self.to_json(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:16]

    def to_json(self) -> dict[str, Any]:
        return {
            "setup": {
                "player_count": self.setup.player_count,
                "seed": self.setup.seed,
                "deterministic": self.setup.deterministic,
                "scenario": self.setup.scenario,
            },
            "decisions": [
                {
                    "kind": d.kind,
                    "decision_id": d.decision_id,
                    "seat": d.seat,
                    "role": d.role,
                    "fields": d.fields,
                }
                for d in self.decisions
            ],
        }

    @classmethod
    def from_json(cls, raw: dict[str, Any]) -> Transcript:
        setup_raw = raw["setup"]
        return cls(
            setup=Setup(
                player_count=int(setup_raw["player_count"]),
                seed=int(setup_raw["seed"]),
                scenario=dict(setup_raw["scenario"]),
                # ABSENT MEANS THE DICE, because every save written before the rulebook's
                # timeline existed was rolled for. A missing key is an old file and not an
                # ambiguous one.
                deterministic=bool(setup_raw.get("deterministic", False)),
            ),
            decisions=tuple(
                Decision(
                    kind=str(d["kind"]),
                    decision_id=str(d["decision_id"]),
                    seat=str(d["seat"]),
                    role=str(d.get("role", ROLE_HUMAN)),
                    fields=dict(d.get("fields") or {}),
                )
                for d in raw.get("decisions") or ()
            ),
        )


def _plain(value: Any) -> Any:
    """JSON-able, and structured all the way down -- enums by value, tuples as lists."""
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    return value


# WHERE THE CONFIG FILES ARE, FOUND FROM THIS PACKAGE. The same way `_default_buildings_path`
# in scenarios.py finds them, and for the same reason: a scenario written to a temporary
# directory has no repository above it to resolve `configs/board.json` against.
_CONFIGS = pathlib.Path(__file__).resolve().parents[2]


def _loaded(setup: Setup, workspace: pathlib.Path):
    """The setup's scenario, as the engine's loader wants it.

    A FILE BECAUSE THE LOADER TAKES A PATH. `load_scenario` resolves the board, duty and config
    files against the scenario it was handed, so a dictionary has nowhere to resolve from.
    Written once per load rather than once per decision: replaying a hundred decisions writes one
    file, not a hundred. A `load_scenario_from_mapping` would remove even that and is the obvious
    next tidy-up; it is not done here because it changes the loader for everybody.

    AND THE COPY IS WHAT GETS THE ABSOLUTE PATHS, not the stored scenario. `setup.scenario` has to
    stay exactly what the generator produced, or `regenerates()` compares a rewritten dictionary
    against a fresh one and reports drift that is this function's doing.
    """
    raw = dict(setup.scenario)
    for key, value in list(raw.items()):
        if key.endswith("_file") and isinstance(value, str) and not pathlib.Path(value).is_absolute():
            raw[key] = str(_CONFIGS / value)
    path = workspace / "setup.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return load_scenario(str(path))


def _match(options, wanted_id: str, naming) -> Any:
    for option in options:
        if naming(option) == wanted_id:
            return option
    raise LookupError(
        "no option here is %r; the engine offers %s"
        % (wanted_id, ", ".join(sorted(naming(o) for o in options)) or "nothing")
    )


def _under_the_older_spelling(options, decision: Decision, naming) -> Any | None:
    """The one offer that is this decision's turn written with its route in another order.

    WHY A TRANSCRIPT CAN NAME A TURN NOBODY IS OFFERED ANY MORE. Sowing drops one acolyte per
    step, so `0->1` and `1->0` leave the board identically, and both used to be offered. The
    engine now keeps one spelling per set of placements (step 3 of the seam plan), which retires
    the id of the other -- and a game recorded before that names it.

    SO IT IS TRANSLATED ON READ AND THE FILE IS NEVER REWRITTEN. The stored decision stays as
    written, `/transcript.json` returns the file as saved, and the token is a digest of the
    transcript, so it does not move. A rewrite would edit somebody's record of what they did in
    order to make this version of the code comfortable.

    AND IT IS EXACT, NOT A GUESS. The stored `fields` must equal the offer in every field, with
    only the order of `route` free, and exactly one offer may match -- two would make this a
    choice, and there is nothing here qualified to make one. The two reach the same position,
    which is what makes the translation sound rather than convenient; `tests/
    test_one_spelling_per_sow.py` holds that over every offer the engine stopped spelling.

    A DECISION WITH NO STORED FIELDS IS REFUSED, as it always was. There is nothing to match on,
    and inventing one from the id would be this file deciding what a player meant.
    """
    stored = decision.fields
    if not stored or "route" not in stored:
        return None
    wanted = sorted(stored["route"] or ())
    found = None
    for option in options:
        plain = _plain(dataclasses.asdict(option))
        if "route" not in plain or sorted(plain["route"] or ()) != wanted:
            continue
        if {key: value for key, value in plain.items() if key != "route"} != {
            key: value for key, value in stored.items() if key != "route"
        }:
            continue
        if found is not None:
            return None
        found = option
    return found


def position_at(transcript: Transcript, index: int | None = None):
    """The position after the first `index` decisions, or after all of them.

    THE IDS ARE RE-DERIVED AND NEVER TRUSTED. Each decision quotes an id; this asks the engine for
    what is legal HERE and matches the id against it. A transcript therefore cannot describe a move
    the rules do not allow -- not when it was written and not years later -- and a rule that moved
    under an old transcript fails here, by name, rather than producing a position nobody ever
    played. That is the whole reason to store decisions rather than positions.
    """
    taken = transcript.decisions if index is None else transcript.decisions[:index]
    with tempfile.TemporaryDirectory(prefix="pilgrim-transcript-") as tmp:
        loaded = _loaded(transcript.setup, pathlib.Path(tmp))
        state, config = loaded.state, loaded.config
        for number, decision in enumerate(taken, start=1):
            try:
                if decision.kind == KIND_ACTION:
                    offered = legal_actions(state, config)
                    try:
                        action = _match(offered, decision.decision_id, action_id)
                    except LookupError:
                        # THE SAME TRANSLATION AS THE SESSION'S, because this is the same claim
                        # about the same file: the ids are re-derived and never trusted, and a
                        # retired spelling of a turn is still that turn.
                        action = _under_the_older_spelling(offered, decision, action_id)
                        if action is None:
                            raise
                    state = apply_action(state, action, config).state
                else:
                    step = _match(
                        turn_steps(state, config, hires_for_the_turn=True),
                        decision.decision_id,
                        turn_step_id,
                    )
                    state = apply_turn_step(state, config, step)
            except LookupError as miss:
                raise LookupError(
                    "decision %d of %d (%s %r) cannot be taken from the position the ones before "
                    "it produced: %s"
                    % (number, len(taken), decision.kind, decision.decision_id, miss)
                ) from miss
    return state


# AND WHETHER THE TURN IN PROGRESS HAS BEEN TOUCHED YET, which is the whole of what "start this
# turn again" needs to know.
#
# NOT READ OFF THE IDS. A turn is a committed building step or two, then the whole-turn action,
# then the end of the turn -- and spelling that out as "walk back over the ids that look like a
# turn's" would put the shape of a turn in a second place, to go stale the first time a turn grows
# another kind of decision. position_at says the rule above: the ids are re-derived and never
# trusted, and this is the same reason wearing different clothes.
#
# `turn_progress` IS ALREADY THE ANSWER AND IS THE ENGINE'S OWN. It is blank on entry to a turn,
# collects the buildings a committed step has used and the events they raised, carries
# `resolution_committed` from the moment the whole-turn action lands, and is wiped by the end of
# the turn. So the last position at which it was blank is where the turn in progress began.
#
# AND IT IS ASKED AS ONE COMPARISON AND NOT AS A LIST OF ITS FIELDS. Written out as "no
# resolution, no buildings used, no events", every clause was redundant: the fields move together,
# so mutation could delete any one of the three and nothing failed. A blank progress is the fact,
# `TurnProgress()` IS the blank one, and a fourth field added to it is covered by this line on the
# day it arrives rather than quietly left out of it.
#
# AND THE SETUP NEEDS NO CLAUSE OF ITS OWN, which is the part worth saying out loud. Before the
# first turn there is no turn, so this is true at every position there -- and a restart pressed
# during the opening therefore takes nothing back, rather than reaching into the setup sow of a
# seat that has already finished one.
# THE PHASES A ROUND END STANDS IN, which are the only phases a player answers in outside a
# turn. Named here rather than imported from the board's own reading: this file is what applies
# decisions, and a projection built on top of it must not be what tells it where a sequence ends.
_SEQUENCE_PHASES = frozenset(
    {TurnPhase.START_PLAYER_CONFESSION, TurnPhase.START_PLAYER_SELECTION}
)


def _untouched_turn(state: GameState) -> bool:
    return state.turn_progress == TurnProgress()


class Session:
    """A game being played: a transcript, and the position it has reached.

    IT HOLDS THE POSITION AS A CACHE AND NOT AS THE TRUTH. The truth is the transcript, which is
    why `position_at` exists beside this and why the guard compares the two after every decision.
    A process that lost the cache could rebuild it; a process that lost the transcript has lost
    the game.
    """

    def __init__(self, transcript: Transcript) -> None:
        self.transcript = transcript
        self._workspace = tempfile.TemporaryDirectory(prefix="pilgrim-session-")
        loaded = _loaded(transcript.setup, pathlib.Path(self._workspace.name))
        self.config = loaded.config
        self.state = loaded.state
        # AND WHAT THE LAST DECISION DID, WHICH IS THE ONE THING A POSITION CANNOT SAY.
        #
        # A position is where the game stands; a movement is the difference between two of them,
        # and the engine states every movement it makes as an event. The board draws the neutral
        # acolytes walking from tile to tile and must not work that out by diffing two positions
        # -- that is the board deciding something the engine already decided. So the last
        # decision's events are kept, and only the last: this is a cache of a position, and the
        # whole game's events belong to the transcript if anything ever wants them.
        self._last_events: tuple[Any, ...] = ()
        # AND WHAT THE ROUND END HAS DONE SO FAR, WHICH NO SINGLE DECISION HOLDS.
        #
        # THE SEQUENCE SPANS SEVERAL DECISIONS AND ALL THE WORK IS IN THE FIRST. The engine
        # resolves the whole round end inside the action that triggers it and then stops to ask --
        # the Confession Box of every seat that can reach one, in turn, and then who begins the
        # next round. So every decision after the first carries only its own answer, and anything
        # handed the LAST decision's events at the second pause is told that the cap did not
        # speak, the Ship did not move and the Merchant stayed where he was. All of it happened.
        #
        # IT IS NOT A SECOND TRANSCRIPT. The whole game's events belong to the transcript; this is
        # the events of the sequence the position is standing in, and it empties the moment the
        # position leaves it.
        self._round_end_events: tuple[Any, ...] = ()
        # AND THE TWO COUNTS A TURN TAKEN BACK NEEDS, kept as the game is replayed rather than
        # worked out afterwards from the list. See turn_began_at.
        self._taken = 0
        self._turn_began = 0
        # AND WHAT IS LEGAL WHERE IT STANDS, ASKED ONCE. See `offered_actions`.
        self._offered_actions: tuple[GameAction, ...] | None = None
        self._offered_steps: tuple[Any, ...] | None = None
        # AND WHICH DECISIONS WERE READ UNDER THE OLDER SPELLING, so a server can say so. The
        # file is not marked and nothing is rewritten, so this is the only place that knows.
        self._older_spellings: list[int] = []
        for decision in transcript.decisions:
            self._advance(decision)

    @classmethod
    def start(cls, *, player_count: int, seed: int, deterministic: bool = False) -> Session:
        """A new game, from the three things a player chooses."""
        scenario = generate_setup_scenario(
            player_count=player_count, seed=seed, deterministic=deterministic
        )
        return cls(Transcript(setup=Setup(player_count, seed, scenario, deterministic)))

    def last_events(self) -> tuple[Any, ...]:
        """What the last decision did, as the engine said it.

        Empty before any decision, and empty after a turn step, which commits part of a turn and
        moves nothing on the board that a round end would be drawing.
        """
        return self._last_events

    def round_end_events(self) -> tuple[Any, ...]:
        """Every event the round end the position stands in has emitted, in the engine's order.

        EMPTY WHENEVER THE POSITION IS NOT IN ONE, which is most of a game: a round end runs from
        the decision that triggers it to the decision that names the next round's first player,
        and outside that there is no sequence to describe.

        AND THE OPENING ANSWERS THE SAME WAY BY ITSELF. A game opens in the phase a round end
        pauses in and emits none of a round end's events there, so this fills with nothing and
        needs no case of its own.
        """
        return self._round_end_events

    def offered_actions(self) -> tuple[GameAction, ...]:
        """Every action legal in the position this session is in, enumerated once.

        ONE ENUMERATION PER POSITION. Reading the offers, projecting the sow tree and taking the
        decision each asked the engine again: four enumerations of one position to make one move,
        for a list that could not have changed between them. In a late position one enumeration
        is thirteen milliseconds, so three of them were thrown away per press.

        IT IS NOT A CACHE OF THE GAME BUT OF ONE POSITION, and `_advance` drops it -- the one
        place the position moves, which is the same one place that counts the decisions, for the
        same reason given there. A caller that had to remember to drop it is the shape of mistake
        this file has already made twice.
        """
        if self._offered_actions is None:
            self._offered_actions = tuple(legal_actions(self.state, self.config))
        return self._offered_actions

    def offered_steps(self) -> tuple[Any, ...]:
        """Every committed step legal in the position this session is in, enumerated once.

        KEPT APART FROM THE ACTIONS, so a replay that only ever matches actions never pays for
        the steps. It is a tenth of a millisecond against the actions' thirteen, but a replay
        walks every decision of the game and there is no reason to ask.
        """
        if self._offered_steps is None:
            # AND THE HIRES A WHOLE TURN CAN ALSO SPELL, because this is a board's list: a
            # player takes a hire on its card and pays there and then.
            self._offered_steps = tuple(
                turn_steps(self.state, self.config, hires_for_the_turn=True)
            )
        return self._offered_steps

    def legal(self) -> dict[str, list[dict[str, Any]]]:
        """Everything that may be decided here, each with the id to quote back."""
        return {
            KIND_ACTION: [
                {"decision_id": action_id(a), "type": type(a).__name__,
                 "fields": _plain(dataclasses.asdict(a))}
                for a in self.offered_actions()
            ],
            KIND_TURN_STEP: [
                {"decision_id": turn_step_id(s), "type": type(s).__name__,
                 "fields": _plain(dataclasses.asdict(s))}
                for s in self.offered_steps()
            ],
        }

    @property
    def turn_began_at(self) -> int:
        """How many decisions stood before the turn in progress began.

        FOR TAKING A TURN BACK, which is `truncated_to(turn_began_at)` and nothing besides. The
        board's restart mark means "put this turn back where it started", and until there was an
        engine behind the board that was a snapshot the page took of itself. Over a served game it
        has to be this instead: a whole turn is a decision that has been SENT, and a picture of
        the board before it was sent is not the same thing as the game not having had it.

        AND IT IS THE LENGTH OF THE LIST WHEN NOTHING OF THE TURN HAS BEEN SENT, so a caller
        needs no test of its own for that case: the truncation keeps everything, which is the
        honest answer to "take back the nothing I have done".

        AND IT NEVER REACHES ANOTHER SEAT. Everything after this count was decided inside the turn
        in progress, and a turn belongs to one player -- so taking it back cannot undo anybody
        else's decision, which is the one thing a restart must not be able to do.
        """
        return self._turn_began

    def decide(self, kind: str, decision_id: str, *, role: str = ROLE_HUMAN) -> Decision:
        """Take one decision: match it, apply it, and write it down.

        THE SEAT IS NOT AN ARGUMENT. It is the acting player, the way it is for every action the
        engine takes, and letting a caller name one would let a transcript record a chooser the
        position does not agree with.
        """
        seat = self.state.active_player.name.lower()
        decision = Decision(kind=kind, decision_id=decision_id, seat=seat, role=role,
                            fields=self._fields_of(kind, decision_id))
        self._advance(decision)
        self.transcript = self.transcript.with_decision(decision)
        return decision

    def _fields_of(self, kind: str, decision_id: str) -> dict[str, Any]:
        options = self.legal()[kind]
        for option in options:
            if option["decision_id"] == decision_id:
                return option["fields"]
        raise LookupError("nothing legal here is %r" % decision_id)

    @property
    def older_spellings(self) -> tuple[int, ...]:
        """Which decisions of this transcript were read under a retired route spelling.

        FOR SAYING SO AND NOT FOR FIXING IT. A game recorded before step 3 names sow ids the
        engine no longer offers; they are translated on read and the file stays as written, so
        the only evidence that it happened is here.
        """
        return tuple(self._older_spellings)

    def _advance(self, decision: Decision) -> None:
        if decision.kind == KIND_ACTION:
            try:
                action = _match(self.offered_actions(), decision.decision_id, action_id)
            except LookupError:
                action = _under_the_older_spelling(
                    self.offered_actions(), decision, action_id
                )
                if action is None:
                    raise
                self._older_spellings.append(self._taken)
            result = apply_action(self.state, action, self.config)
            self.state = result.state
            self._last_events = tuple(result.events)
        else:
            step = _match(self.offered_steps(), decision.decision_id, turn_step_id)
            self.state = apply_turn_step(self.state, self.config, step)
            self._last_events = ()
        # AND THE SEQUENCE KEEPS WHAT IT HAS DONE WHILE IT IS STILL STANDING IN ONE. See
        # `round_end_events`. Asked of the phase the decision landed in rather than of the events
        # it emitted: "is the game still inside the sequence" is what the question means, and a
        # decision in the middle of one emits nothing a test of the events could recognise.
        #
        # AND A FINISHED GAME IS STILL STANDING IN THE LAST ONE. The fourth season end is the
        # ship coming back to the site it was set up on after the final round, and nothing
        # follows it: no next round to advance to, no merchant to move, no start player to
        # name. So the game stops in whatever phase it was already in rather than pausing in
        # either of the two above, and asked by phase alone this threw the sequence away at
        # the moment it finished -- the board narrated the first three season ends and went
        # silent on the one that ends the game, with every event emitted and nothing kept.
        if self.state.phase in _SEQUENCE_PHASES or self.state.game_over:
            self._round_end_events = self._round_end_events + self._last_events
        else:
            self._round_end_events = ()
        # AND THE OFFERS GO WITH THE POSITION THEY BELONGED TO. A list kept past the move it was
        # read from would be this file answering for a board that has gone, which is the one
        # thing a cache of a position must never do.
        self._offered_actions = None
        self._offered_steps = None
        # AND THE COUNT IS KEPT HERE BECAUSE EVERY DECISION PASSES THROUGH HERE. The replay in
        # __init__ and the one decision decide() takes have nothing else in common, and a caller
        # that had to remember to count is the shape of mistake this file has already made twice.
        self._taken += 1
        if _untouched_turn(self.state):
            self._turn_began = self._taken
