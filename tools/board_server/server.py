"""JSON over HTTP in front of a Session. No page, no rules, no decision model.

STANDARD LIBRARY ONLY, like the server before it: pyproject declares `dependencies = []` and a
framework for the routes listed below would be the first one. It said six, and there were twelve
by the time anybody read it again: a count restated in prose beside the list it counts is a second
home for the same fact, and the list is the one that gets maintained. So the number is gone rather
than corrected, and a guard now holds the list itself against the routes the handler answers.

    POST /start          {player_count, seed?, deterministic?}, {transcript} or {position}
    GET  /positions.json the positions the board can be opened at, each with what it is for
    GET  /              the board itself, so its payloads are same-origin
    GET  /index.html    the same board, because that is the other name a browser asks for it by
    GET  /setup         the page a game is started from, and where / sends you without one
    GET  /state.json     the engine's own view of the position
    GET  /buildings.json the building column's payload
    GET  /seats.json     every seat's numbers
    GET  /round_end.json where the round end stands, and what the last decision moved
    GET  /moved.json     what the last decision moved that a player owns
    GET  /sow.json       the offer tree for this turn: every route, and every reach
    GET  /actions.json   everything that may be decided here, each with an id, and a token
    GET  /duty.json      the duty strength and value one offered turn would settle on
    GET  /standing.json  why each tile this sow leaves you on is open to you, or is not
    POST /decide         {kind, decision_id, token?}               -- take one
    POST /record         {kind, ...}   what the board did, into this game's recording
    GET  /recordings.json  the games on disk, newest last, each with what is in it
    POST /review         {name}        watch one of them instead of playing
    GET  /review.json    where the watching stands, and what was marked in it
    POST /seek           {by} or {to}  move the watching to another decision
    POST /restart        {}                                        -- this turn, taken back
    POST /relaunch       {}             this process, replaced by a fresh one on the same port
    GET  /transcript.json the whole game as a setup and a list: the save file

AND EVERY SERVED GAME IS WRITTEN DOWN AS IT IS PLAYED, into recordings/played/ -- one JSON Lines
file holding the setup and every decision, stamped with the commit and the configs it was played
under. Always, because the faults worth catching are the ones nobody expected and a recorder you
have to switch on is never running on the turn that matters. It cannot refuse a turn: see
recording.py, where a pen that fails stops the recording rather than raising into the game.

ONE GAME IN MEMORY, AND THAT IS NO LONGER THE SAME LIMITATION IT WAS. The old server said losing
the process lost the position, and it did. Here the position is a cache of the transcript, so
/transcript.json is a save and POST /start takes one back. What a restart loses is a game nobody
saved, which is a different sentence.

THE TOKEN IS HOW A STALE PRESS IS REFUSED. A client reads the actions, somebody else moves, and
the press that arrives was chosen from a board that no longer exists. Quoting the token the list
was read with is the only honest way to say so -- and it is optional, because a single local
player pressing buttons on one page does not need protecting from themselves.
"""

from __future__ import annotations

import json
import os
import pathlib
import random
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from pilgrim.io.board import (
    CannotProject,
    capture_buildings,
    capture_duty,
    capture_standing,
    alms_rows_that_paid,
    capture_offers,
    oblate_in_progress,
    capture_step_moves,
    capture_step_trades,
    capture_round_end,
    capture_seats,
    capture_sow,
)
from pilgrim.io.board.moved import sown_moves
from pilgrim.io.transcript import (
    KIND_ACTION,
    KIND_TURN_STEP,
    KINDS,
    ROLE_HUMAN,
    ROLES,
    Session,
    Transcript,
)
from pilgrim.io.view import view_payload
from pilgrim.setup.generator import SUPPORTED_PLAYER_COUNTS
from tools.board_server import positions

from . import recording
from .recording import Recording

#: The built board. Named here rather than passed in: there is one board_v2 and a server
#: that could be pointed at any page would be a way to serve a board the payloads are not
#: about.
PAGE = (pathlib.Path(__file__).resolve().parents[2]
        / "ui" / "board_v2" / "action_board" / "generated" / "action_board_v2.html")
#: And the page a game is started from, which is where a board with no game behind it goes.
SETUP_PAGE = (pathlib.Path(__file__).resolve().parents[2]
              / "ui" / "board_v2" / "setup" / "generated" / "setup.html")


class NoGame(Exception):
    """Asked about a game before one exists."""


class Refused(Exception):
    """The submission was understood and is not allowed."""


ROOT = pathlib.Path(__file__).resolve().parents[2]


def relaunch(server, port: int, *, after: float = 0.4) -> dict:
    """Replace this process with a fresh one on the same port, once the answer is away.

    WHY A BOARD CAN ASK FOR THIS AT ALL. The page can be rebuilt and reloaded from the board;
    the SERVER cannot -- a change to this file needs the process restarting, which meant leaving
    the board, finding the terminal it was started in, stopping it and typing the command again.
    The board knows how it was started better than a person remembers.

    THE ANSWER GOES FIRST AND THE EXEC WAITS FOR IT. Replacing the process image closes the
    socket the reply is travelling on, so exec'ing inside the handler hands the browser a dropped
    connection and no way to tell "restarting" from "fell over". The handler returns, the reply
    is flushed, and a moment later this happens on a thread of its own.

    THE EXEC IS NOT THE THREAD'S TO DO. A thread here may end serve_forever and nothing more.
    The exec belongs to the main thread, because the interpreter waits for that one and kills
    daemon threads on its way out: shutdown() releases the main thread, and if it reaches the
    end of main() before this thread reaches execv, the process exits 0 and the board never
    comes back. Measured: the guard below that drives a real relaunch, failing one run in three
    with the replaced process gone and its return code 0 -- a restart button that stops the
    board instead of restarting it.

    AND IT IS AN EXEC AND NOT A FORK. The new process IS this one -- same pid, same terminal,
    same place the output goes -- so whoever started it still has it in the foreground and
    Ctrl-C still stops it. A child would have orphaned itself from the only window that can
    stop it.

    THE COMMAND IS SPELLED OUT RATHER THAN TAKEN FROM argv. `python -m tools.board_server` is
    how this is started and `sys.argv[0]` under -m is a path to __main__.py, which re-running
    directly would import differently. The port is passed on so the board comes back where the
    browser is already looking.
    """
    server.relaunch_onto = int(port)

    def go():
        time.sleep(after)
        # ENDING serve_forever IS THE WHOLE OF IT. The main thread picks the rest up from the
        # port written down above, so there is nothing here left to lose when this thread dies.
        server.shutdown()

    threading.Thread(target=go, daemon=True).start()
    return {"relaunching": True, "port": int(port)}


def finish_the_relaunch(server) -> None:
    """Replace this process, if `/relaunch` asked for it, now that serve_forever has returned.

    THIS RUNS ON THE MAIN THREAD AND THAT IS THE POINT. The process image is replaced by
    whichever thread the interpreter will still be running when the moment comes, and the only
    one it waits for is this one.

    THE LISTENING SOCKET IS ALREADY SHUT BY NOW. main() closes it before calling this, so the
    port is the kernel's to hand back rather than this process's to hold, and the fresh one is
    not racing a socket its predecessor still owns.

    A SERVER THAT WAS NOT ASKED IS LEFT ALONE. Ctrl-C ends serve_forever too, and the written
    down port is how this tells the two apart: no port, no relaunch, the process just stops.
    """
    port = getattr(server, "relaunch_onto", None)
    if port is None:
        return
    os.chdir(str(ROOT))
    os.execv(sys.executable,
             [sys.executable, "-m", "tools.board_server", "--port", str(port)])


def _the_position(key: str):
    """One of the written-down positions, or a refusal naming the list.

    THE TRANSLATION IS HERE AND NOT IN positions.py, which has no business knowing what an
    HTTP status is. Asking for a position nobody wrote down is understood-and-not-allowed,
    the same as any other bad submission, and it answers with the keys that do exist.
    """
    try:
        return positions.the(key)
    except positions.Unknown as no:
        raise Refused(str(no)) from no


class BoardServer(ThreadingHTTPServer):
    """One game, and the four ways to ask about it."""

    allow_reuse_address = True

    def __init__(self, address, handler):
        super().__init__(address, handler)
        self.session: Session | None = None
        # AND THE GAME IS WRITTEN DOWN AS IT IS PLAYED. Always, for a served game: the faults
        # worth catching are the ones nobody expected, and a recorder you have to switch on is
        # never running on the turn that matters. See recording.py -- it cannot refuse a turn
        # and a recorder that cannot write stops rather than raising.
        self.recording: Recording = Recording.off("no game has been started")
        #: The recording being watched, if one is. A review holds the whole transcript and the
        #: session holds however much of it has been played so far.
        self.watching: dict | None = None
        #: WHICH TRANSCRIPT THE SESSION IN HAND WAS BUILT FROM -- the `watching` dict for a
        #: recording, None for a game being played. The count of decisions alone cannot answer
        #: this and was asked to: see `_at`.
        self.session_of: dict | None = None

    # ---------------------------------------------------------------- starting

    def start_game(self, *, player_count: int, seed: int | None = None,
                   deterministic: bool = False) -> dict:
        if player_count not in SUPPORTED_PLAYER_COUNTS:
            raise Refused("player_count is one of %s, not %r"
                          % (", ".join(str(n) for n in SUPPORTED_PLAYER_COUNTS), player_count))
        # A SEED IS ALWAYS CHOSEN AND ALWAYS SAID BACK. "Random" means nobody picked it, not that
        # nobody knows it: the transcript stores it and the page shows it, so a game worth playing
        # again can be.
        chosen = random.randrange(0, 2 ** 31) if seed is None else int(seed)
        # AND A SEED IS STILL CHOSEN FOR A DETERMINISTIC GAME, which is not a contradiction: the
        # flag fixes the timeline the rulebook prints -- which buildings arrive and when -- and
        # the duty wheel under it is still the seed's.
        self.watching = None
        self.session = Session.start(player_count=player_count, seed=chosen,
                                     deterministic=bool(deterministic))
        self.session_of = None
        self.recording = Recording.begin(self.session.transcript.setup)
        return self.described()

    def resume_game(self, raw: dict) -> dict:
        self.watching = None
        self.session = Session(Transcript.from_json(raw))
        self.session_of = None
        # A RESUMED GAME GETS A FILE OF ITS OWN AND SAYS SO. It shares a prefix with whatever it
        # was resumed from, and a reader holding both should not have to work that out; the
        # decisions it arrives with are written down so the new file stands alone.
        self.recording = Recording.begin(self.session.transcript.setup, resumed=True)
        for index, decision in enumerate(self.session.transcript.decisions):
            self.recording.decision(index, decision)
        return self.described()

    def open_position(self, key: str) -> dict:
        """The board opened at one of the written-down positions, presses and all.

        THE PRESSES HAPPEN HERE AND NOT IN THE CLIENT, which is the whole difference between a
        position that lands on the Confession Box question and one that lands two turns short
        of it. The first build put the press count in the payload and left the taking of them
        to whoever was reading: the guards took them, passed, and the sheet did not -- so every
        position opened where its scenario stood and the three that are only interesting later
        opened at nothing. A number that describes what somebody else is expected to do is not
        a feature, it is a note.

        AND THEY GO THROUGH `decide`, so they are decisions like any other: written into the
        recording, counted by `turn_began_at`, and present in the save. A position opened and
        then resumed from its own transcript arrives in the same place, because the presses
        are IN the transcript rather than being replayed from this list a second time.
        """
        one = _the_position(key)
        said = self.resume_game(positions.opened(one.key))
        for taken in range(one.presses):
            offered = [(kind, offer["decision_id"])
                       for kind, listed in self.game().legal().items()
                       for offer in listed]
            if not offered:
                # NOTHING LEFT TO PRESS IS NOT A CRASH AND IS NOT SILENCE EITHER. A position
                # whose presses have stopped reaching what it was written for is a broken entry
                # on the list, and the board is where somebody will notice.
                raise Refused(
                    "the position %r asks for %d press(es) and the game ran out after %d"
                    % (one.key, one.presses, taken))
            kind, decision_id = offered[0]
            said = self.decide(kind=kind, decision_id=decision_id)
        return said

    def restart_turn(self) -> dict:
        """The same game with the turn in progress taken back.

        WHICH DECISIONS THOSE ARE IS THE SESSION'S ANSWER AND NOT THIS FILE'S. `turn_began_at`
        counts them as the game is replayed, from the engine's own turn progress; a server
        walking back over the list looking for ids that look like a turn's would be a second
        opinion about what a turn is made of, held by the one component here that has no rules in
        it.
        """
        session = self.game()
        kept = session.turn_began_at
        # NOTHING SENT IS NOT A FAILURE AND IS NOT A REBUILD EITHER. Through the whole of a turn
        # being assembled, and through the whole of the setup, the count is the length of the list
        # and there is nothing to take back -- so the position stands and the caller is told where
        # it stands. A client therefore needs no test for which phase it is in before pressing.
        if kept == len(session.transcript.decisions):
            return self.described()
        # AND IT IS A REPLAY, NOT A REVERSAL. The position is a cache of the transcript, so the
        # way back to a shorter transcript is the way to any transcript: play it again. There is
        # no undo in the rules and there must not be one here.
        self.session = Session(session.transcript.truncated_to(kept))
        self.session_of = None
        # AND THE RECORDING SAYS SO RATHER THAN BEING REWRITTEN. The file is appended to, so the
        # decisions that were taken back stay in it and this is what makes them readable as taken
        # back; `as_transcript` applies it. A recording that quietly dropped them would be the one
        # way this file could lie about a game it recorded faithfully.
        self.recording.event("turn_taken_back", kept=int(kept))
        return self.described()

    # ---------------------------------------------------------------- reading

    def game(self) -> Session:
        if self.session is None:
            raise NoGame("no game is loaded; POST /start first")
        return self.session

    def described(self) -> dict:
        """What a client wants the moment a game begins or resumes."""
        session = self.game()
        setup = session.transcript.setup
        return {
            "player_count": setup.player_count,
            "seed": setup.seed,
            # AND WHICH TIMELINE IT WAS DEALT FROM, so a page that offered the choice can say
            # which one it got rather than the player having to read the stack and work it out.
            "deterministic": setup.deterministic,
            "decisions": len(session.transcript.decisions),
            "token": session.transcript.token(),
            "phase": session.state.phase.value,
            "acting_seat": session.state.active_player.name.lower(),
        }

    def actions(self) -> dict:
        """Everything that may be decided here, and what each offered turn ANSWERS.

        THE ANSWERS ARE WHAT A WHOLE TURN IS SENT AS NOW. Steps 5a to 5c of
        `docs/architecture/board_engine_seam_review_and_plan.md` published the answers beside the
        fields, swapped the page's clause filter for the one table, and then took the fields away;
        the board narrows a turn by what it answers and has nothing left to interpret.

        AND THE QUESTIONS, WHICH ARE THE SERVER'S TO NAME. A question's label and whether its
        answer may be "none" are facts about the game, so they come from the sheet rather than
        being spelled a second time in the page. WHICH questions are live is the page's: that is
        a comparison of these published values, and it stays on the side of the seam that filters.

        AND `inseparable`, PUBLISHED RATHER THAN HIDDEN. These are the offers no press can tell
        apart; a board that simply left the confirm dark would be the one outcome with nothing on
        screen saying why. It has been empty in every position since the engine kept one spelling
        per sow (step 3), and the board should say so rather than assume it.

        `Session.legal()` IS UNTOUCHED. It fills each decision's stored `fields`, which the
        translation of an older transcript reads, and a projection for one page has no business
        changing what a game records.

        AND A GAME BEING WATCHED OFFERS NOTHING, BECAUSE NOTHING MAY BE DECIDED IN ONE. `decide`
        refuses while a review is open and always has; this route went on answering with every
        turn the position allowed -- a hundred and seventy-four of them at one measured step --
        and the board, which draws what it is offered, lit the tiles and let a viewer pick up
        acolytes and walk a sow over a game somebody else had already played. The refusal only
        arrived at the final press.

        REPORTED FROM A WATCHED GAME as "completely broken", and it was: the board was not wrong
        about anything it drew. It was told that a hundred and seventy-four things could be done
        and that none of them could, by two routes of one server, and it believed the first.

        SO THE ANSWER CHANGES HERE AND NOT ON THE BOARD. What may be decided in this position is
        the engine's question to answer, and while a recording is open the answer is "nothing".
        A board taught to ignore offers it had been given would be a second opinion about a rule
        this side of the seam already owns -- and the one that would still be wrong the next time
        something else asked.
        """
        session = self.game()
        if self.watching is not None:
            return {
                "token": session.transcript.token(),
                KIND_ACTION: [],
                KIND_TURN_STEP: [],
                "questions": [],
                "inseparable": [],
                # AND THE TWO READINGS OF THE POSITION STAY, because they are not offers. They
                # say what the game DID -- a turn spent by the shortage rule, the Alms rows that
                # paid without being asked -- and a recording being watched is exactly where
                # somebody wants to read them.
                "oblate": oblate_in_progress(session.state),
                "alms_paid": [
                    {"row": row, "reward": reward}
                    for row, reward in alms_rows_that_paid(session.state)
                ],
            }
        legal = session.legal()
        sheet = capture_offers(session.offered_actions(), session.config.board)
        moves = capture_step_moves(session.state, session.config, session.offered_steps())
        trades = capture_step_trades(session.state, session.config, session.offered_steps())
        dressed = {one["id"]: one for one in sheet["offers"]}
        return {
            "token": session.transcript.token(),
            # AND THE RAW FIELDS ARE GONE FROM A WHOLE TURN, which is step 5c. The board narrows
            # by what a turn answers; the fields were the page's to dress and interpret, and
            # every interpretation was a rule living on the wrong side of the seam. Measured at
            # two positions, they were 58% and 60% of the raw payload: 26.74 MB falls to 11.20 MB
            # at a 10,760-offer position, and 445 KB to 186 KB gzipped.
            #
            # A DECISION THAT IS NOT A WHOLE TURN KEEPS THEM, because it has no answers and the
            # board still has to draw it: the setup sow walks its own offers by origin and route.
            #
            # `Session.legal()` IS STILL UNTOUCHED. It fills each decision's stored `fields`,
            # which the translation of an older transcript reads.
            KIND_ACTION: [
                {key: value for key, value in one.items() if key != "fields"}
                | {"answers": dressed[one["decision_id"]]["answers"],
                   "allocation_cost": dressed[one["decision_id"]]["allocation_cost"]}
                if one["decision_id"] in dressed else dict(one)
                for one in legal[KIND_ACTION]
            ],
            # AND A RELOCATION CARRIES THE MOVE IT MAKES, projected like a whole turn's answers
            # and for the same reason: `selected_position` is the tile a player presses, and
            # which end of the move that is depends on the building. A board working it out from
            # the building's name would be keeping that rule in a second place.
            #
            # AND A CONVERSION CARRIES THE TRADE IT MAKES, for the same reason: `direction` is a
            # name, and what it costs and pays is the building's rule.
            KIND_TURN_STEP: [
                dict(
                    one,
                    **({"moves": moves[one["decision_id"]]}
                       if one["decision_id"] in moves else {}),
                    **({"trade": trades[one["decision_id"]]}
                       if one["decision_id"] in trades else {}),
                )
                for one in legal[KIND_TURN_STEP]
            ],
            "questions": sheet["questions"],
            "inseparable": sheet["inseparable"],
            # AND WHETHER THIS TURN WAS SPENT BY THE ACOLYTE SHORTAGE RULE, which nothing else in
            # this document can say. A turn settled by an Oblate has no action pressed and no sow
            # walked, so a board left to infer it would be guessing from absences.
            "oblate": oblate_in_progress(session.state),
            # AND WHAT THE ROWS NOBODY WAS ASKED ABOUT DID. A serf leaves the Village and appears
            # somewhere else; without this the board has nothing to say about why.
            "alms_paid": [
                {"row": row, "reward": reward}
                for row, reward in alms_rows_that_paid(session.state)
            ],
        }

    def sow(self, **chosen) -> dict:
        """The wheel the page draws, projected from the position this game is in.

        THE POSITION'S OWN LISTS COME FROM THE SESSION, WHICH ALREADY HAS THEM. The tree is
        projected from what is legal here, and the session enumerated that when the page read
        /actions.json a moment ago. Asking the engine again would be a second enumeration of a
        board the token says has not moved.

        AND THERE IS NO TREE TO WALK IN A GAME BEING WATCHED, for the reason /actions.json now
        offers nothing: a sow tree is a list of walks a player may take, and a viewer may take
        none of them. This refuses rather than answering empty because the board already copes
        with a refusal here -- a position that is not at a sow has no tree either -- where an
        empty tree would be a new shape for it to learn.
        """
        session = self.game()
        if self.watching is not None:
            raise CannotProject(
                "this is a recording being watched; there is no sow to walk in one")
        return capture_sow(
            session.state,
            session.config,
            offered_actions=session.offered_actions(),
            offered_steps=session.offered_steps(),
            **chosen,
        )

    def duty(self, decision_id: str) -> dict:
        """What one offered turn would settle on its duty tile, without taking it.

        A DUTY VALUE BELONGS TO A TURN AND NOT TO THE POSITION, because strength is read after
        the sow. So there is nothing here to answer without being told which turn is meant, and
        an unnamed one is a refusal rather than a reading of the first turn on the list.
        """
        session = self.game()
        if not decision_id:
            raise Refused("decision_id names the offered turn to read")
        return capture_duty(session.state, session.config, decision_id=decision_id)

    def standing(self, decision_id: str) -> dict:
        """Why each tile this sow leaves the seat standing on is open to it, or is not.

        THE SAME SHAPE AS `/duty.json` AND FOR THE SAME REASON. A reading is derived and most
        callers never want it, so it is asked for when a player has reached the question rather
        than hung on every offer. The id names the sow; see capture_standing.
        """
        session = self.game()
        if not decision_id:
            raise Refused("decision_id names an offered turn whose sow to read")
        return capture_standing(session.state, session.config, decision_id=decision_id)

    # ---------------------------------------------------------------- deciding

    # ---------------------------------------------------------------- watching

    def recordings(self) -> dict:
        """What is on disk to watch, newest last."""
        out = []
        for path in sorted(recording.PLAYED.glob("*.jsonl")):
            if not path.is_file():
                continue
            try:
                said = recording.read(path)
            except OSError:                                  # pragma: no cover -- gone meanwhile
                continue
            setup = said.get("setup") or {}
            out.append({
                "name": path.name,
                "player_count": setup.get("player_count"),
                "seed": setup.get("seed"),
                "decisions": len(said.get("decisions") or []),
                "marks": len([one for one in said.get("events") or ()
                              if one.get("kind") == "marked"]),
            })
        return {"recordings": out}

    def review(self, name: str) -> dict:
        """Watch a recording rather than play a game.

        WATCHING IS NOT TAKING OVER, and the two are kept apart on purpose. A review is
        read-only: `decide` refuses while one is open, because a decision sent into a recording
        would be a new game sharing a prefix with the one being watched, and a board that let
        that happen quietly would leave two games under one name. Starting a game is how you
        take over, and it says so by being a different press.

        AND IT IS NOT RECORDED. A review is not a game; a recorder running through one would
        write a file of somebody watching, with a setup it never played.
        """
        if "/" in name or "\\" in name or not name.endswith(".jsonl"):
            raise Refused("a recording is named by its file, like %r"
                          % "2026-12-17_143207_2p_seed4242.jsonl")
        path = recording.PLAYED / name
        if not path.is_file():
            raise Refused("there is no recording called %r" % name)
        said = recording.read(path)
        if not said.get("setup"):
            raise Refused("%s has no setup line, so there is no game in it to watch" % name)
        self.watching = {
            "name": name,
            "transcript": Transcript.from_json(recording.as_transcript(said)),
            "marks": [{"after": one.get("after"), "ms": one.get("ms"),
                       "text": one.get("text") or ""}
                      for one in said.get("events") or () if one.get("kind") == "marked"],
            # AND WHETHER THE RULES HAVE MOVED SINCE IT WAS PLAYED, said once here rather than
            # worked out again by everything that reads it. A recording replayed under other
            # rules becomes a different game, and the one honest thing to do is say so.
            "rules_moved": bool(
                (said["setup"].get("rules") or {}).get("configs")
                and (said["setup"]["rules"] or {}).get("configs") != recording._configs_digest()),
        }
        self.recording = Recording.off("this is a review, not a game")
        return self._at(0)

    def reviewing(self) -> dict:
        """Where the watching stands, and what was marked in the game being watched."""
        if self.watching is None:
            raise NoGame("nothing is being watched; POST /review first")
        return {
            "name": self.watching["name"],
            "at": len(self.game().transcript.decisions),
            "of": len(self.watching["transcript"].decisions),
            "marks": self.watching["marks"],
            "rules_moved": self.watching["rules_moved"],
        }

    def seek(self, *, to: int | None = None, by: int | None = None) -> dict:
        """One decision on, one back, or straight to a number.

        FORWARD BY ONE IS APPLIED AND EVERYTHING ELSE IS REPLAYED. The position is a cache of the
        transcript, so going anywhere is "play it again from the start" -- which is right and is
        also quadratic over a whole game watched a step at a time. A step forward is the move
        that happens hundreds of times, and it is the one move the engine can make from where it
        already stands.
        """
        if self.watching is None:
            raise NoGame("nothing is being watched; POST /review first")
        whole = self.watching["transcript"].decisions
        here = len(self.game().transcript.decisions)
        wanted = here + int(by) if by is not None else int(to if to is not None else here)
        wanted = max(0, min(len(whole), wanted))
        if wanted == here:
            return self._at(here)
        if wanted == here + 1:
            taken = whole[here]
            self.session.decide(taken.kind, taken.decision_id, role=taken.role)
            return self._at(wanted)
        return self._at(wanted)

    def _at(self, decisions: int) -> dict:
        """The position after so many of the watched game's decisions.

        THE SESSION IS REBUILT UNLESS IT IS ALREADY THIS RECORDING'S, AT THIS POINT. Replaying
        from the start is what going anywhere in a recording means, and the only thing worth
        skipping is a replay that would land exactly where the session already stands.

        IT USED TO ASK THE COUNT ALONE, and a count is not an identity. Opening a recording
        begins at decision nought -- and a game just started also stands at nought, so the
        session in hand was judged to be already right and the player's own game was kept. The
        board then drew that game, offered every turn in it and let a viewer sow, while the
        transport counted through a recording the session had never heard of; the first step
        tried to apply a decision from one game to the other and the seek threw. Reported as
        "selected recorded game, pressed play and nothing happens -- I am able to pick up
        acolytes and sow, completely broken", which is three symptoms of this one line.

        IT NEEDED A GAME TO EXIST FIRST, which is why it survived: a recording opened on a
        server that had never started one found no session and rebuilt correctly. The way in
        from the setup page is what made the other order the usual one.
        """
        whole = self.watching["transcript"]
        if (self.session is None
                or self.session_of is not self.watching
                or len(self.session.transcript.decisions) != decisions):
            self.session = Session(whole.truncated_to(decisions))
            self.session_of = self.watching
        said = self.described()
        said["watching"] = self.reviewing()
        return said

    def record(self, said: dict) -> dict:
        """One line from the board, into the game's own recording.

        THE BOARD'S SIDE IS THE HALF THE TRANSCRIPT CANNOT HOLD. A transcript says what the
        engine was told; it has no idea what was pressed, what the board was showing when it was
        pressed, or what the board believed it was sending. Every fault we have chased lately has
        lived in the gap between those two, and a recording made only of decisions cannot see it.

        NAMED AND NOT WORDED. A kind is a thing a program can count across five hundred generated
        games; a sentence is for whoever opens one file by hand. Both go in -- the kind decides,
        the sentence explains -- and the kind is required because a line nobody can find is a
        line nobody reads.

        AND IT TAKES NO TOKEN AND REFUSES NOTHING ELSE. This changes no position, so there is no
        board to have moved on; a report arriving late is still true of the moment it describes.
        """
        kind = str(said.get("kind") or "").strip()
        if not kind:
            raise Refused("kind names what happened; a line without one cannot be found again")
        fields = {key: value for key, value in said.items() if key != "kind"}
        # THE DECISIONS SO FAR, PUT ON EVERY LINE RATHER THAN ASKED FOR. It is what anchors a
        # board event to the game -- "between decision 13 and 14" -- and the page would have to
        # keep a count of its own to send it, which is a second opinion about something the
        # server already knows.
        if self.session is not None:
            fields.setdefault("after", len(self.session.transcript.decisions))
        self.recording.event(kind, **fields)
        return {"recorded": self.recording.path is not None,
                "trouble": self.recording.trouble}

    def decide(self, *, kind: str, decision_id: str, token: str | None = None,
               role: str = ROLE_HUMAN) -> dict:
        session = self.game()
        # A REVIEW IS READ-ONLY. A decision sent into a recording would be a new game sharing a
        # prefix with the one being watched, and a board that allowed it quietly would leave two
        # games under one name. Starting one is how you take over, and it is a different press.
        if self.watching is not None:
            raise Refused("this is a recording being watched; start a game to play")
        if kind not in KINDS:
            raise Refused("kind is %s, not %r" % (" or ".join(KINDS), kind))
        if role not in ROLES:
            raise Refused("role is %s, not %r" % (" or ".join(ROLES), role))
        if token is not None and token != session.transcript.token():
            raise Refused(
                "that was chosen from a position this game has moved on from -- read "
                "/actions.json again")
        try:
            session.decide(kind, decision_id, role=role)
        except LookupError as miss:
            raise Refused(str(miss)) from miss
        # AFTER THE ENGINE HAS TAKEN IT, so the file holds decisions that were made and not ones
        # that were merely sent. A refusal above leaves nothing behind, which is right: the game
        # did not move.
        taken = session.transcript.decisions
        self.recording.decision(len(taken) - 1, taken[-1])
        return self.described()


def _body(handler) -> dict:
    length = int(handler.headers.get("Content-Length", "0"))
    raw = handler.rfile.read(length) if length > 0 else b"{}"
    try:
        parsed = json.loads(raw or b"{}")
    except ValueError as bad:
        raise Refused("the body is not JSON: %s" % bad) from bad
    if not isinstance(parsed, dict):
        raise Refused("the body is a JSON object")
    return parsed


class BoardHandler(BaseHTTPRequestHandler):
    """Routes, and nothing else. Every answer below is a dict somebody else built."""

    def log_message(self, *args) -> None:        # noqa: D102 -- quiet by default
        pass

    def _send(self, code: int, payload: Any) -> None:
        body = json.dumps(payload, indent=1).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _answer(self, build) -> None:
        try:
            self._send(200, build())
        except NoGame as empty:
            self._send(409, {"error": str(empty)})
        except Refused as no:
            self._send(400, {"error": str(no)})
        except CannotProject as no:
            # A POSITION THAT CANNOT BE PROJECTED AS ASKED IS AN ANSWER, not a crash. Asking for
            # a reach no legal turn uses is the common one, and before this it closed the
            # connection without a word.
            self._send(409, {"error": str(no)})

    def do_GET(self) -> None:                    # noqa: N802 -- the base class's spelling
        route = self.path.split("?", 1)[0]
        server = self.server
        if route in ("/", "/index.html"):
            # NO GAME MEANS THE SETUP PAGE, and a redirect rather than the board drawing
            # something. A board with nothing behind it used to fall back to its recordings,
            # which is right for a file opened off disk and wrong here: a server was asked for a
            # board and has no game to put in one, and the honest answer is the page that starts
            # one.
            if server.session is None:
                self._redirect("/setup")
            else:
                self._page(PAGE, "the board")
        elif route == "/setup":
            self._page(SETUP_PAGE, "the setup page")
        elif route == "/positions.json":
            self._answer(lambda: positions.listed())
        elif route == "/recordings.json":
            self._answer(server.recordings)
        elif route == "/review.json":
            self._answer(server.reviewing)
        elif route == "/state.json":
            self._answer(lambda: view_payload(server.game().state, server.game().config))
        elif route == "/buildings.json":
            self._answer(lambda: capture_buildings(server.game().state, server.game().config))
        elif route == "/seats.json":
            self._answer(lambda: capture_seats(server.game().state, server.game().config))
        elif route == "/round_end.json":
            # ANSWERED EVEN WHEN THERE IS NO ROUND END, because the panel is on the board either
            # way -- the space is reserved for it -- so "nothing is running" is an answer the
            # page asks for every time it takes a position, not a refusal it recovers from.
            # THE WHOLE SEQUENCE AND NOT THE LAST PRESS. A round end spans several decisions --
            # the Confession Box of each seat that can reach one, then the start player -- and the
            # engine does all the work in the first of them. Handed `last_events` here, the panel
            # redrew at the second pause with the cap, the Ship, the season and the Merchant all
            # silent, because that one answer moved none of them. See Session.round_end_events.
            self._answer(lambda: capture_round_end(
                server.game().state, server.game().config, server.game().round_end_events()))
        elif route == "/moved.json":
            # THE LAST PRESS AND NOT THE SEQUENCE, which is the opposite of the line above and
            # for the reason given there. A round end spans several decisions and does its work
            # in the first; a sow is one decision that does its own work, so the events to read
            # are that decision's. Handed `round_end_events` this would answer with nothing for
            # every sow in the game, because a sow never happens inside a round end.
            #
            # ANSWERED EVEN WHEN NOTHING MOVED, for the reason /round_end.json is: the board asks
            # every time it takes a position, and an empty list is the answer most of the time.
            self._answer(lambda: {"moves": sown_moves(server.game().last_events())})
        elif route == "/sow.json":
            # THE REACH IS NOT A PARAMETER, BECAUSE IT WAS NEVER A QUESTION. It read as one:
            # different route buildings walk different distances, so a tree merging them looked
            # like a tree lighting tiles the acolytes cannot reach. Measured across all 327
            # positions in the corpus, no position offers two turns differing ONLY in which
            # buildings their route used -- the reach always arrives with another difference,
            # chiefly the tile a Cloisters walk stepped over. So the engine attributes a reach to
            # a walk and never asks for one, and the tree holds every reach the position offers.
            # WHAT A CALLER MAY STILL SAY IS WHICH RELOCATION WAS ASKED AROUND THE SOW, which is
            # a real question and asked of the player elsewhere in the turn.
            asked = urllib.parse.parse_qs(self.path.partition("?")[2])
            chosen = {name: asked[name][-1] for name in
                      ("start_turn_building", "end_turn_building") if name in asked}
            self._answer(lambda: server.sow(**chosen))
        elif route == "/actions.json":
            self._answer(server.actions)
        elif route == "/duty.json":
            # READ ONCE THE BOARD HAS NARROWED, AND NEVER HUNG ON THE OFFERS THEMSELVES. The
            # duty value is derived, so /actions.json would have carried it on all 83 turns of an
            # opening position for the sake of the one a player picks -- and a search walking the
            # same offers never reads it at all.
            asked = urllib.parse.parse_qs(self.path.partition("?")[2])
            wanted = asked.get("decision_id", [""])[-1]
            self._answer(lambda: server.duty(wanted))
        elif route == "/standing.json":
            # WHY A TILE IS CLOSED, WHICH ONLY THE SOW CAN SAY. Read once a sow is walked, on
            # the same terms as /duty.json above: derived, wanted by one caller at one moment,
            # and never worth hanging on the offers themselves.
            asked = urllib.parse.parse_qs(self.path.partition("?")[2])
            wanted = asked.get("decision_id", [""])[-1]
            self._answer(lambda: server.standing(wanted))
        elif route == "/transcript.json":
            self._answer(lambda: server.game().transcript.to_json())
        else:
            self._send(404, {"error": "no route %s" % route})

    def _redirect(self, where: str) -> None:
        """A plain 303, which is what a GET that should have been another GET deserves."""
        self.send_response(303)
        self.send_header("Location", where)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _page(self, which, called: str) -> None:
        """A built page, served from the same origin as the JSON it will go on to ask for.

        WHY THE SERVER HANDS OUT THE PAGE AT ALL. The board asks `/state.json` once when it opens
        and draws a live position if something answers. Opened from disk that fetch fails before
        it leaves the machine, which is the static board and is the point -- but it also fails
        across origins, so a page loaded from a file and a server running on a port would never
        meet. Serving the page is what puts them on the same origin.

        BUILT, NOT BUILDABLE FROM HERE. The page is 7.8 MB of inlined art and this process has no
        business building it; it says where the builder is instead of serving nothing and letting
        a blank tab be the error message.
        """
        if not which.is_file():
            self._send(503, {"error": "%s has not been built. Run the generator under "
                                      "ui/board_v2/, which writes %s" % (called, which.name)})
            return
        body = which.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        # NOTHING CACHED, because the board is rebuilt while somebody has it open and a stale one
        # draws a position the server is no longer in.
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:                   # noqa: N802
        route = self.path.split("?", 1)[0]
        server = self.server
        if route not in ("/start", "/decide", "/restart", "/relaunch", "/record", "/review",
                         "/seek"):
            self._send(404, {"error": "no route %s" % route})
            return
        try:
            body = _body(self)
        except Refused as no:
            self._send(400, {"error": str(no)})
            return
        if route == "/relaunch":
            # THE PORT THIS IS ANSWERING ON, asked of the socket rather than remembered, so a
            # board started on a port other than the default comes back on the one its browser
            # is already pointed at.
            self._answer(lambda: relaunch(self.server, self.server.server_address[1]))
            return
        if route == "/record":
            self._answer(lambda: server.record(body))
            return
        if route == "/review":
            self._answer(lambda: server.review(str(body.get("name", ""))))
            return
        if route == "/seek":
            self._answer(lambda: server.seek(
                to=body.get("to") if isinstance(body.get("to"), int) else None,
                by=body.get("by") if isinstance(body.get("by"), int) else None))
            return
        if route == "/restart":
            # NO TOKEN, AND THAT IS NOT AN OVERSIGHT. A token refuses a decision CHOSEN from a
            # position the game has moved on from, and this names no choice: "take back whatever
            # this turn has" is about the position the game is in when the press arrives, which
            # is the only position it could be about.
            self._answer(server.restart_turn)
        elif route == "/start":
            if "transcript" in body:
                self._answer(lambda: server.resume_game(body["transcript"]))
            elif "position" in body:
                self._answer(lambda: server.open_position(str(body["position"])))
            else:
                self._answer(lambda: server.start_game(
                    player_count=int(body.get("player_count", 0)),
                    deterministic=bool(body.get("deterministic", False)),
                    seed=body.get("seed")))
        else:
            self._answer(lambda: server.decide(
                kind=str(body.get("kind", "")),
                decision_id=str(body.get("decision_id", "")),
                token=body.get("token"),
                role=str(body.get("role", ROLE_HUMAN))))


def serve(port: int = 8779) -> BoardServer:
    """A server bound and ready; the caller decides whether to block on it."""
    return BoardServer(("127.0.0.1", port), BoardHandler)
