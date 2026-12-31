"""The board's server, driven over real HTTP.

IT IS ASKED THE WAY A BOARD WILL ASK IT -- a socket, a route, a JSON body -- rather than by
calling its methods, because the routes are the thing being added and a test that skips them
proves the methods. The server is bound on port 0 so these can run anywhere and at once.

WHAT IS NOT BEING TESTED HERE IS THE ENGINE. Every number served comes from pilgrim/io/board/ and
every decision from pilgrim/io/transcript.py, both of which have guards of their own. What these
hold is the shell: that a game can be started and resumed, that a position is served as the
payloads the board draws, that a decision is taken and written down, and that a press chosen from
a board which has since moved is refused rather than applied.
"""

from __future__ import annotations

import json
import pathlib
import re
import threading
import urllib.error
import urllib.parse
import urllib.request

import pytest

from pilgrim.io.board import capture_buildings, capture_round_end, capture_seats
from pilgrim.io.board.offers import ANSWERS, QUESTIONS, answers_for
from pilgrim.io.transcript import _plain
from pilgrim.model.actions import FullTurnAction, action_id
from tools.board_server import recording, serve

# THE TEMPLATE AND NOT THE BUILT PAGE, because the built one is generated and a checkout that has
# not run the builder would skip the seam exactly when it matters -- after an edit.
PAGE_SOURCE = (pathlib.Path(__file__).resolve().parents[1]
               / "ui" / "board_v2" / "action_board" / "action_board_v2.html.tmpl")
DUTY_SOURCE = (pathlib.Path(__file__).resolve().parents[1]
               / "pilgrim" / "io" / "board" / "duty.py")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Hands a 303 back instead of following it, so a redirect can be asserted ON."""

    def redirect_request(self, *args, **kwargs):
        return None


@pytest.fixture
def call(tmp_path, monkeypatch):
    """A running server, and one function that speaks to it.

    AND ITS GAMES ARE WRITTEN SOMEWHERE NOBODY IS KEEPING ANYTHING. Every served game is
    recorded as it is played, which is the point of the recorder and was not a thing this
    fixture thought about: it left the module constant alone, so each run of this file wrote its
    games into the repository's own `recordings/played/` -- beside the ones a person had played
    and meant to keep.

    IT WAS INVISIBLE UNTIL THERE WAS A WAY TO LOOK. Nothing listed the folder, so a few hundred
    files accumulated unseen; the moment the setup page grew a list of games to watch, the top
    of it was two dozen test games with no decisions in them, and a real game from that morning
    was twenty rows down. Reported as "where are the games I played from today".

    tmp_path, SO EACH TEST GETS ITS OWN. The pattern is test_watching_a_recording.py's, which
    has always done this.
    """
    monkeypatch.setattr(recording, "PLAYED", tmp_path / "played")
    server = serve(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:%d" % server.server_address[1]

    def speak(path, body=None, raw=False, location=False):
        """`raw` asks for the bytes as text; `location` asks where a redirect points.

        A REDIRECT IS AN ANSWER AND NOT A STEP ON THE WAY TO ONE. urllib follows a 303 by
        default, which would turn "a board with no game sends you to the setup page" into "a
        board with no game serves the setup page" -- a different claim, and one that would still
        pass if the redirect were replaced by quietly rendering the wrong page.
        """
        request = urllib.request.Request(
            base + path,
            data=None if body is None else json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="GET" if body is None else "POST")
        read = (lambda b: b.decode("utf-8")) if raw else json.loads
        opener = (urllib.request.build_opener(_NoRedirect) if location
                  else urllib.request.build_opener())
        try:
            with opener.open(request, timeout=10) as answer:
                if location:
                    return answer.status, answer.headers.get("Location")
                return answer.status, read(answer.read())
        except urllib.error.HTTPError as refused:
            if location:
                return refused.code, refused.headers.get("Location")
            seen = refused.read()
            # A REFUSAL IS ALWAYS JSON, even when what was asked for was not.
            return refused.code, json.loads(seen)

    speak.server = server
    try:
        yield speak
    finally:
        server.shutdown()
        server.server_close()


READS = ("/state.json", "/buildings.json", "/seats.json", "/sow.json",
         "/actions.json", "/duty.json", "/transcript.json", "/round_end.json")


def test_before_a_game_every_question_says_there_is_no_game(call):
    """Falsified by serving an empty board, which reads as a game with nothing on it.

    A 409 AND A SENTENCE, not a 200 with nulls in it. The board would draw the second one.
    """
    for route in READS:
        code, said = call(route)
        assert code == 409, "%s answered %d before a game existed" % (route, code)
        assert "no game" in said.get("error", ""), said
    # AND THE TWO POSTS TOO, which take a body and so cannot be walked with the reads above.
    for route in ("/decide", "/restart"):
        code, said = call(route, {"kind": "action", "decision_id": "x"})
        assert code == 409 and "no game" in said["error"], (route, code, said)


def test_a_game_starts_from_a_player_count_and_a_seed(call):
    """Falsified by ignoring either of the two things the setup page asks for."""
    code, said = call("/start", {"player_count": 3, "seed": 99})
    assert code == 200, said
    assert said["player_count"] == 3 and said["seed"] == 99
    assert said["phase"] == "start_player_selection"
    assert said["acting_seat"] == "player_one", (
        "a fresh game opens on the marker holder's decision")


def test_the_same_seed_twice_is_the_same_game(call):
    """Falsified by anything random left outside the seed."""
    first = call("/start", {"player_count": 2, "seed": 4242})[1]
    second = call("/start", {"player_count": 2, "seed": 4242})[1]
    assert first["token"] == second["token"]


def test_a_game_with_no_seed_still_has_one_and_says_which(call):
    """Falsified by treating "random" as "unknowable".

    Nobody picked it; that does not mean nobody may know it. The seed is in the transcript and in
    the answer, so a game worth playing again can be.
    """
    said = call("/start", {"player_count": 2})[1]
    assert isinstance(said["seed"], int)
    again = call("/start", {"player_count": 2, "seed": said["seed"]})[1]
    assert again["token"] == said["token"]


def test_a_player_count_the_rules_do_not_have_is_refused_by_name(call):
    """Falsified by starting a five-player game, or by failing without saying what is allowed."""
    code, said = call("/start", {"player_count": 7})
    assert code == 400
    assert "2, 3, 4" in said["error"] and "7" in said["error"], said


def test_what_is_served_is_what_the_projection_says(call):
    """Falsified by the server building a payload of its own.

    THE WHOLE POINT OF THE MOVE INTO pilgrim/io/board/ was that a file on disk and a live game are
    handed the same thing. A server that assembled its own would be a second answer to a question
    that already has one, and the board would have no way to tell which it was looking at.
    """
    call("/start", {"player_count": 2, "seed": 1234})
    session = call.server.session
    assert call("/buildings.json")[1] == capture_buildings(session.state, session.config)
    assert call("/seats.json")[1] == capture_seats(session.state, session.config)
    # AND THE ROUND END, WHICH ANSWERS EVEN WHEN THERE IS NOT ONE. The panel is on the board
    # either way, so "nothing is running" is a reading the page asks for and not a refusal.
    #
    # AND IT IS THE WHOLE SEQUENCE IT IS BUILT FROM, NOT THE LAST PRESS. A round end spans several
    # decisions and the engine does all the work in the first; handed `last_events`, the panel
    # went quiet at the second pause. The two are the same thing here -- no round end is running
    # -- which is why the difference is measured where it exists, in
    # tests/test_board_round_end_reading.py and tests/test_transcript.py, and named here.
    assert call("/round_end.json")[1] == capture_round_end(
        session.state, session.config, session.round_end_events())
    asked = (pathlib.Path(__file__).resolve().parents[1]
             / "tools" / "board_server" / "server.py").read_text(encoding="utf-8")
    assert "capture_round_end(\n                server.game().state, server.game().config, "\
           "server.game().round_end_events())" in asked, (
        "the route is answered from something other than the sequence the position stands in")


def test_the_actions_carry_both_kinds_and_the_token_they_were_read_with(call):
    """Falsified by serving a list a client cannot quote back from."""
    call("/start", {"player_count": 2, "seed": 1234})
    code, said = call("/actions.json")
    assert code == 200
    assert "action" in said and "turn_step" in said, said
    assert all("decision_id" in one for one in said["action"]), said["action"]
    # STABLE WHILE NOTHING MOVES, which is what makes it usable as the thing a press quotes.
    # That it CHANGES when something moves is held by the stale-press guard below.
    assert call("/actions.json")[1]["token"] == said["token"]


def test_the_document_says_whether_the_acolyte_shortage_spent_this_turn(call):
    """The board cannot infer an Oblate, so the document has to say it.

    A turn spent by the shortage rule has no action pressed and no sow walked, so every other
    field in this document is an absence -- and absences are also what a turn spent some other way
    looks like. `oblate` is the engine's own word for which of the three movements the rule chose.

    Falsified by dropping the key, or by serving it on a turn the rule did not spend.
    """
    call("/start", {"player_count": 2, "seed": 1234})
    code, said = call("/actions.json")
    assert code == 200
    assert "oblate" in said, "the document cannot say whether the shortage rule spent this turn"
    assert said["oblate"] is None, (
        "a fresh game reports an Oblate, so the field is not reading the turn's own events"
    )


def test_the_marker_holder_names_the_start_player_and_the_turn_moves(call):
    """The first decision in a game, end to end over HTTP.

    THE ENGINE ALREADY OFFERED THIS and nothing could press it. A fresh game opens with player one
    holding the marker and two legal actions -- name either seat -- and naming the other one hands
    them the turn.
    """
    call("/start", {"player_count": 2, "seed": 1234})
    actions = call("/actions.json")[1]
    chosen = next(a for a in actions["action"]
                  if a["decision_id"].endswith("player_two"))
    code, said = call("/decide", {"kind": "action", "decision_id": chosen["decision_id"],
                                  "token": actions["token"]})
    assert code == 200, said
    assert said["decisions"] == 1
    assert said["acting_seat"] == "player_two", (
        "the start player was named and did not get the turn")
    assert said["token"] != actions["token"], "the token did not move with the game"


def _walked_into_a_turn(call):
    """A position offering whole turns, walked to rather than counted to.

    A game opens on the start-player choice and then the setup sow, and neither offers a turn
    with a duty on the end of it. Walked, so this survives the opening changing shape.
    """
    call("/start", {"player_count": 2, "seed": 1234})
    for _ in range(8):
        offered = call("/actions.json")[1]["action"]
        # READ OFF THE ANSWERS AND NOT THE FIELDS, which left the wire in step 5c.
        turns = [one for one in offered if one["type"] == "FullTurnAction"
                 and one["answers"]["resolution"] != "tithe"]
        if turns:
            return turns
        assert offered, "the game ran out of actions before a whole turn was offered"
        call("/decide", {"kind": "action", "decision_id": offered[0]["decision_id"]})
    raise AssertionError("no whole turn was offered in the first eight decisions")


def test_the_duty_value_is_served_for_the_one_turn_it_was_asked_about(call):
    """Falsified by hanging the number on /actions.json, or by the server working it out.

    THIS IS THE ONE READ THAT TAKES AN ARGUMENT, because a duty value belongs to a turn and not
    to a position: strength is a comparison made after the sow. The opening position here offers
    seventy-seven whole turns and the board asks about the one a player narrowed to.
    """
    from pilgrim.io.board import capture_duty

    turns = _walked_into_a_turn(call)
    wanted = turns[0]["decision_id"]

    code, said = call("/duty.json?decision_id=%s" % urllib.parse.quote(wanted, safe=""))
    assert code == 200, said
    session = call.server.session
    assert said == capture_duty(session.state, session.config, decision_id=wanted), (
        "the server assembled an answer of its own")
    assert said["decision_id"] == wanted
    assert said["duty_value"] in (1, 2), said
    assert said["strength"] in ("majority", "parity", "minority"), said


def test_every_field_the_page_reads_off_a_duty_reading_is_one_the_engine_publishes(call):
    """Falsified by a page reading `said.effective_duty_value` from a payload that spells it
    otherwise, which is the one mistake across this seam nothing else here would catch.

    A MISSING FIELD IS `undefined` AND NOT AN ERROR. The page reads this payload in two places
    and puts its numbers straight into a sentence, so a key spelled wrongly on either side
    reaches the player as "DV undefined" or as a count against nothing -- and every guard on
    either side goes on passing, because the engine's tests fabricate no page and the page's
    tests fabricate the reading.

    THE AUTHORITY IS BOTH SPELLINGS AND THE WIRE KEEPS IT HONEST. A reading's fields are not all
    served at once -- `majority_unlocks` is Taxation's alone, and this position offers no Taxation
    turn at all -- so a union collected over the wire would call the page wrong for reading a
    field this walk happens not to reach. What the projection CAN publish is read off the
    projection, and everything the wire does serve must be in it, or the reading has grown a
    field by some route this guard cannot see.
    """
    turns = _walked_into_a_turn(call)
    served = set()
    for one in turns:
        code, said = call(
            "/duty.json?decision_id=%s" % urllib.parse.quote(one["decision_id"], safe=""))
        assert code == 200, said
        served |= set(said)

    # THE TWO WAYS THE PROJECTION PUTS A FIELD IN: the payload literal it returns, and the one
    # key Taxation adds to it afterwards. Narrow on purpose -- a sweep of every quoted word in
    # the file would pass a page reading `said.building`, which is a field of an event and not of
    # this reading.
    duty = DUTY_SOURCE.read_text(encoding="utf-8")
    publishes = set(re.findall(r'"([a-z_]+)":', duty)) | set(
        re.findall(r'payload\["([a-z_]+)"\]', duty))
    assert served <= publishes, (
        "the reading serves %s and pilgrim/io/board/duty.py does not spell it, so this guard is "
        "reading the wrong file" % sorted(served - publishes))

    # THE ONE PLACE THE PAGE READS ONE, AND NOT EVERY `said` ON THE BOARD. `said` is the name this
    # page gives whatever a call answered with, so a sweep of all of them would be asking the duty
    # reading about the sow's fields.
    #
    # AND THERE IS EXACTLY ONE NOW, which is the half of this guard that got easier. Four duty
    # questions each had an asker of their own and each translated the payload into the page's own
    # words; one asker does it for all four, so every server field name on this board is read in
    # one function and a misspelling on either side cannot hide in a second copy of it.
    page = PAGE_SOURCE.read_text(encoding="utf-8")
    assert page.count('askServer("/duty.json') == 1, (
        "the duty reading is fetched in %d places; it is meant to be asked for in one"
        % page.count('askServer("/duty.json'))
    at = page.index("function askReading(")
    body = page[at:page.index("\nfunction ", at + 1)]
    reads = set(re.findall(r"\bsaid\.([a-z_]+)\b", body))
    assert len(reads) >= 6, (
        "the duty reading's callback was not found, or it stopped reading the payload: %s"
        % sorted(reads))
    assert "effective_duty_value" in reads, (
        "the page does not read the raised duty value, so its line counts against the base")
    assert reads <= publishes, (
        "the page reads %s off a duty reading and the projection publishes %s"
        % (sorted(reads - publishes), sorted(publishes)))
    # AND NOTHING ELSE ON THE BOARD READS A SERVER FIELD NAME OFF ONE. The page's own words for
    # them -- `value`, `effective`, `bonus`, `silver`, `unlocks`, `pays`, `costs` -- are what every
    # line reads, so a field renamed by the engine lands in one place rather than five.
    elsewhere = set(re.findall(r"\bsaid\.(duty_value|effective_duty_value|duty_value_bonus"
                               r"|silver_cost|majority_unlocks|payout|cost)\b",
                               page.replace(body, "")))
    assert not elsewhere, (
        "the server's own field names are read outside the one asker: %s" % sorted(elsewhere))


def test_a_duty_value_asked_for_without_a_turn_is_refused_and_says_what_is_missing(call):
    """Falsified by answering about the first turn on the list, which nobody chose."""
    _walked_into_a_turn(call)
    code, said = call("/duty.json")
    assert code == 400, said
    assert "decision_id" in said["error"], said


def test_a_turn_this_position_does_not_offer_is_refused_rather_than_answered(call):
    """Falsified by a 500, and worse by a 200 about some other turn.

    A press chosen from a board the game has moved on from is already refused by the token. This
    is the same mistake made while only READING, where there is no token to quote -- so the id
    is matched against what the engine offers here and a miss is an answer.
    """
    turns = _walked_into_a_turn(call)
    stale = turns[0]["decision_id"]
    call("/decide", {"kind": "action", "decision_id": stale})

    code, said = call("/duty.json?decision_id=%s" % urllib.parse.quote(stale, safe=""))
    assert code == 409, said
    assert "no turn offered here" in said["error"], said


def test_a_press_chosen_from_a_board_that_has_moved_is_refused(call):
    """Falsified by applying it anyway, which is how a double-press takes two turns.

    AND THE TOKEN IS OPTIONAL, because one person pressing buttons on one page does not need
    protecting from themselves. It is for the second client and the second press.
    """
    call("/start", {"player_count": 2, "seed": 1234})
    actions = call("/actions.json")[1]
    stale = actions["token"]
    call("/decide", {"kind": "action", "decision_id": actions["action"][0]["decision_id"]})
    code, said = call("/decide", {"kind": "action",
                                  "decision_id": actions["action"][1]["decision_id"],
                                  "token": stale})
    assert code == 400 and "moved on" in said["error"], said


def test_a_decision_that_is_not_legal_here_is_refused_and_named(call):
    """Falsified by a 500, which tells a client nothing it can act on."""
    call("/start", {"player_count": 2, "seed": 1234})
    code, said = call("/decide", {"kind": "action", "decision_id": "nonsense"})
    assert code == 400 and "nonsense" in said["error"], said
    code, said = call("/decide", {"kind": "whatever", "decision_id": "x"})
    assert code == 400, said
    # AND IT SAYS WHAT A KIND MAY BE. Without the check the lookup still fails and still answers
    # 400 -- a KeyError is a LookupError -- so the only thing separating a refusal that helps
    # from one that does not is whether the allowed kinds are in the sentence.
    assert "action" in said["error"] and "turn_step" in said["error"], said


def test_the_transcript_is_the_save_and_start_takes_one_back(call):
    """Falsified by a server whose game dies with the process.

    THE OLD SERVER SAID LOSING THE PROCESS LOST THE POSITION, and it did. Here the position is a
    cache of the transcript, so what a restart loses is a game nobody saved.
    """
    call("/start", {"player_count": 2, "seed": 1234})
    actions = call("/actions.json")[1]
    call("/decide", {"kind": "action", "decision_id": actions["action"][1]["decision_id"]})
    moved = call("/transcript.json")[1]
    assert len(moved["decisions"]) == 1
    assert moved["setup"]["seed"] == 1234

    call("/start", {"player_count": 4, "seed": 7})          # some other game entirely
    assert call("/transcript.json")[1]["decisions"] == []
    back = call("/start", {"transcript": moved})[1]
    assert back["decisions"] == 1 and back["seed"] == 1234
    assert call("/transcript.json")[1] == moved


def test_a_turn_is_taken_back_over_the_wire_and_the_board_lands_where_it_began(call):
    """Falsified by a restart that only re-reads, which is the mark that did nothing.

    A TURN IS TWO DECISIONS. The board sends the whole turn at the confirm and the end of the turn
    at the next press, and in between it sits at the end of its turn with the action already in
    the list. A restart that answered "ask for the position again" was right for the half of a
    turn before the confirm and wrong after it: the position asked for is the one the board is
    already drawing, so the press was live, lit, and did nothing at all.

    AND NOTHING SENT IS ANSWERED AND NOT REFUSED, which is what lets the board press this in every
    phase without a test of its own for which one it is in.
    """
    turns = _walked_into_a_turn(call)
    opened = call("/transcript.json")[1]
    call("/decide", {"kind": "action", "decision_id": turns[0]["decision_id"]})
    sent = call("/transcript.json")[1]
    assert len(sent["decisions"]) == len(opened["decisions"]) + 1, (
        "the whole turn was not taken, so there is nothing here to take back")
    # ---- THE POSITION AT THE END OF A TURN IS NOT THE POSITION AT THE TOP OF ONE, which is the
    # fact the old restart's reasoning was missing.
    at_the_end = call("/state.json")[1]

    code, said = call("/restart", {})
    assert code == 200, "the restart was refused: %s" % said
    assert said["decisions"] == len(opened["decisions"]), (
        "the restart kept %d decisions where the turn began at %d"
        % (said["decisions"], len(opened["decisions"])))
    assert call("/transcript.json")[1] == opened, (
        "the game is not the game it was when the turn began")
    assert call("/state.json")[1] != at_the_end, (
        "the position did not move, so the restart did what the broken one did")
    # AND THE TURN IS OFFERED AGAIN, because being back at the top of a turn means being able to
    # take one. A board put back to a position with no turns in it would be a different failure
    # wearing this one's clothes.
    again = [one for one in call("/actions.json")[1]["action"]
             if one["type"] == "FullTurnAction"]
    assert any(one["decision_id"] == turns[0]["decision_id"] for one in again), (
        "the turn that was taken back is no longer offered, so the position is not the one the "
        "turn was chosen from")

    # ---- AND A SECOND PRESS TAKES NOTHING MORE, which is what makes a double press safe.
    twice = call("/restart", {})[1]
    assert twice["decisions"] == len(opened["decisions"]), (
        "pressing the restart twice took back a second turn, which belongs to the turn before "
        "this one and may belong to another seat")
    assert call("/transcript.json")[1] == opened



def test_a_relocations_move_reaches_the_page_beside_the_step(call, monkeypatch):
    """Falsified by projecting the move and never putting it in the payload.

    THE PROJECTION IS GUARDED WHERE IT LIVES -- see tests/test_board_offer_sheet.py, which holds
    every relocation in the corpus against what applying it actually does. This is the other half:
    that the shell MERGES it onto the step the page reads, keyed on the decision the move is
    about, and leaves every other step alone.

    THE PROJECTION IS STUBBED AND THAT IS THE POINT. A served game reaches a Dormitory after a
    great many turns and an Inquisition after more; driving one here would be a test about
    walking rather than about the payload. What the shell has to get right is the join, so the
    join is what is stubbed.
    """
    from tools.board_server import server as shell

    # ---- A POSITION THAT OFFERS A COMMITTED STEP, walked to rather than assumed. Seed 404 is the
    # one the transcript's own guards use for this; a game is played until a step is on offer.
    # ---- TWO OF THEM, because one step cannot witness a join from a spread: a move attached to
    # every step reads exactly like a move attached to the right one while only one is offered.
    call("/start", {"player_count": 2, "seed": 404})
    steps = []
    for _ in range(60):
        offered = call("/actions.json")[1]
        steps = offered["turn_step"]
        if len(steps) > 1:
            break
        pool = offered["action"]
        assert pool, "the game ran out of actions before two committed steps were offered"
        call("/decide", {"kind": "action", "decision_id": pool[0]["decision_id"]})
    assert len(steps) > 1, (
        "no position in this game offered two committed steps, so a spread would read as a join")

    # ---- A MOVE ABOUT A DECISION THIS POSITION DOES NOT OFFER CHANGES NOTHING.
    monkeypatch.setattr(shell, "capture_step_moves",
                        lambda *a, **k: {"turn_step:not:here": {"from": 0, "to": 3}})
    before = call("/actions.json")[1]
    assert all("moves" not in one for one in before["turn_step"]), (
        "a move was attached to a step it is not about: %s" % before["turn_step"])

    # ---- AND EACH MOVE ARRIVES ON ITS OWN STEP, AND ON NOTHING ELSE. Two of them, with different
    # ends: one move over two steps would otherwise read the same as two moves joined correctly.
    first = before["turn_step"][0]["decision_id"]
    second = before["turn_step"][1]["decision_id"]
    mine = {first: {"from": 0, "to": 5}, second: {"from": 3, "to": 0}}
    monkeypatch.setattr(shell, "capture_step_moves", lambda *a, **k: dict(mine))
    after = call("/actions.json")[1]
    carried = {one["decision_id"]: one.get("moves") for one in after["turn_step"]}
    assert carried[first] == mine[first] and carried[second] == mine[second], (
        "a move reached the wrong step, or none: %s" % {k: carried[k] for k in mine})
    assert [key for key, one in carried.items() if one is not None] == list(mine), (
        "a move was attached to a step it is not about: %s" % carried)


def test_a_conversions_trade_reaches_the_page_beside_the_step(call, monkeypatch):
    """Falsified by projecting the trade and never putting it in the payload.

    THE OTHER PROJECTION THE SHELL JOINS ONTO A STEP, and for the reason a relocation's move
    is: a conversion's direction is a name, and what it hands over and brings in is the
    building's rule. The projection is held where it lives --
    `tests/test_a_trade_is_hired_and_then_made.py` -- and this holds the join: keyed on the
    decision the trade is about, beside a move where a step has both, and on no other step.

    STUBBED, FOR THE MOVE'S REASON: what the shell has to get right is the join.
    """
    from tools.board_server import server as shell

    call("/start", {"player_count": 2, "seed": 404})
    steps = []
    for _ in range(60):
        offered = call("/actions.json")[1]
        steps = offered["turn_step"]
        if len(steps) > 1:
            break
        pool = offered["action"]
        assert pool, "the game ran out of actions before two committed steps were offered"
        call("/decide", {"kind": "action", "decision_id": pool[0]["decision_id"]})
    assert len(steps) > 1, (
        "no position in this game offered two committed steps, so a spread would read as a join")

    first = steps[0]["decision_id"]
    second = steps[1]["decision_id"]
    trade = {"gives": {"resource": "wheat", "amount": 1},
             "gets": {"resource": "silver", "amount": 2}, "bank": None}
    move = {"from": 0, "to": 5}
    monkeypatch.setattr(shell, "capture_step_trades",
                        lambda *a, **k: {first: trade, "turn_step:not:here": trade})
    monkeypatch.setattr(shell, "capture_step_moves", lambda *a, **k: {first: move})
    after = {one["decision_id"]: one for one in call("/actions.json")[1]["turn_step"]}
    assert after[first].get("trade") == trade and after[first].get("moves") == move, (
        "a step with a trade and a move carries %s" % {
            key: after[first].get(key) for key in ("trade", "moves")})
    assert "trade" not in after[second] and "moves" not in after[second], (
        "a trade was attached to a step it is not about: %s" % after[second])
    assert set(after) == {one["decision_id"] for one in steps}, (
        "the join added or dropped a step: %s" % sorted(after))


def test_a_route_that_does_not_exist_says_so(call):
    for route, body in (("/nope", None), ("/nope", {})):
        code, said = call(route, body)
        assert code == 404 and "/nope" in said["error"]


def test_the_server_holds_no_rules(call):
    """Falsified by the shell reaching for the rules directly.

    The engine answers what is legal, the transcript applies one, the projections draw it. A
    server importing pilgrim.rules would be a fourth place with an opinion, and the first thing it
    would do is disagree with one of the other three.
    """
    import ast

    source = pathlib.Path("tools/board_server/server.py").read_text(encoding="utf-8")
    reached = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("pilgrim.rules"):
            reached.append(node.module)
    assert not reached, "the server imports %s" % reached


def test_the_route_list_in_the_docstring_is_the_routes_the_handler_answers():
    """Falsified by adding a route and not saying so, and by counting them in prose.

    THE DOCSTRING IS THE ONLY DESCRIPTION OF THIS SHELL, and it is what anybody reads before they
    read the code. It said "a framework for six routes" while the handler answered twelve of them,
    which is what a number restated beside the list it counts always comes to: two homes for one
    fact, and only the list gets maintained. The number is gone and this holds the list instead.

    READ OFF THE HANDLER'S OWN COMPARISONS. Every route arrives as a string tested against `route`
    inside do_GET or do_POST, so the set of them is something the code can be asked for rather
    than something a person keeps in step by hand.
    """
    import ast

    source = pathlib.Path("tools/board_server/server.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    answered = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.FunctionDef) and node.name in ("do_GET", "do_POST")):
            continue
        for inner in ast.walk(node):
            if (isinstance(inner, ast.Constant) and isinstance(inner.value, str)
                    and inner.value.startswith("/")):
                answered.add(inner.value)
    assert answered, "no routes were found in the handler, so this guard holds nothing"

    documented = set()
    for line in (ast.get_docstring(tree) or "").splitlines():
        said = line.split()
        if len(said) >= 2 and said[0] in ("GET", "POST"):
            documented.add(said[1])
    assert answered == documented, (
        "the handler answers %s which the docstring does not list, and the docstring lists %s "
        "which the handler does not answer"
        % (sorted(answered - documented), sorted(documented - answered)))


def test_the_sow_tree_is_served_for_the_position_the_game_is_in(call):
    """Falsified by serving the committed recording, which is a different game entirely.

    THE TREE IS THE SAME SHAPE A RECORDING HAS -- nodes, a root, and what each one lights -- so
    the board walks a live game exactly as it walks a file. What changed is who builds it.
    """
    call("/start", {"player_count": 2, "seed": 1234})
    # WALKED INTO A REAL TURN FIRST. A game opens on the start-player choice and then the setup
    # sow, and neither is the turn this tree is about -- measured, the plain sow first answers at
    # the third decision. Walked rather than counted to, so the guard survives the opening
    # changing shape.
    for _ in range(8):
        code, sow = call("/sow.json")
        if code == 200:
            break
        offered = call("/actions.json")[1]["action"]
        assert offered, "the game ran out of actions before a sow was offered"
        call("/decide", {"kind": "action", "decision_id": offered[0]["decision_id"]})
    assert code == 200, sow
    assert sow["nodes"] and "root" in sow, sow
    # AND IT SAYS WHICH REACHES IT COVERS, which is the one thing a reader of the tree cannot
    # work out from the nodes: a node says which tiles were walked, never which building made
    # that walk legal. The plain sow is in every tree, because a building only ever adds.
    assert {"route_building": None, "secondary_building": None} in sow["reaches"], (
        "the served tree does not cover the plain sow: %s" % sow["reaches"])


def test_a_reach_no_legal_turn_uses_is_answered_rather_than_dropped(call):
    """Falsified by letting the refusal out of the handler, which closes the connection.

    THIS IS NOT A CORNER. Fourteen decisions into seed 404 every legal turn hires something, so
    neither the plain sow nor Kogge's has anything in it -- and before the refusal became an
    exception the request simply died, which a board cannot tell apart from the server being
    gone.
    """
    call("/start", {"player_count": 2, "seed": 404})
    for _ in range(14):
        offered = call("/actions.json")[1]["action"]
        if not offered:
            break
        call("/decide", {"kind": "action", "decision_id": offered[0]["decision_id"]})
    code, said = call("/sow.json")
    assert code == 409, said
    assert "no legal turn here sows" in said["error"], said


def test_the_reach_is_not_a_query_because_the_engine_attributes_it(call):
    """Falsified by reading a reach off the query again, which narrows the tree to one of them.

    IT LOOKED LIKE A QUESTION FOR A LONG TIME. Different reaches walk different distances, so a
    tree holding them all seemed bound to light tiles the acolytes cannot reach, and the caller
    was asked to say which one it wanted. Measured across all 327 positions and 7,981 legal turns
    in the corpus, no position offers two turns differing ONLY in which buildings their route
    used: the reach always arrives with another difference, chiefly the tile a Cloisters walk
    stepped over. So the reach is a consequence of the walk, the engine attributes it, and asking
    for one only threw turns away -- 989 of 1,044 on the board that owns both buildings.

    SO THE QUERY IS IGNORED AND THE TWO TREES ARE THE SAME TREE, byte for byte. That is the shape
    of this guard rather than a count of nodes, because a parameter quietly honoured again would
    serve a smaller tree that still looks perfectly well-formed.
    """
    call("/start", {"player_count": 2, "seed": 1234})
    for _ in range(8):
        if call("/sow.json")[0] == 200:
            break
        offered = call("/actions.json")[1]["action"]
        call("/decide", {"kind": "action", "decision_id": offered[0]["decision_id"]})
    code, plain = call("/sow.json")
    assert code == 200, plain
    asked_code, asked = call("/sow.json?route_building=kogge&secondary_building=cloisters")
    assert asked_code == 200, asked
    assert asked == plain, (
        "naming a reach in the query changed the tree, so the filter is back and most of the "
        "position's legal turns went with it: %d nodes asked for against %d served plain"
        % (len(asked.get("nodes") or {}), len(plain["nodes"])))
    # AND THE TREE COVERS MORE THAN ONE REACH WHERE THE POSITION OFFERS MORE THAN ONE, which is
    # what the parameter used to make impossible.
    assert plain["reaches"], "the served tree does not say which reaches it covers"


def test_the_board_is_served_from_the_same_origin_as_its_payloads(call):
    """Falsified by leaving the page off the server, which makes the probe unreachable.

    THE BOARD ASKS `/state.json` ONCE WHEN IT OPENS and draws a live position if something
    answers. From a file:// page that fetch fails before it leaves the machine, which is the
    static board and is the point -- but it also fails ACROSS ORIGINS, so a page loaded off disk
    and a server on a port can never meet however hard either tries. Serving the page is the
    whole of what puts them on one origin, and without it the live path is not merely untested,
    it is unreachable.

    THE BYTES ARE THE BUILT BOARD'S, asked for rather than assumed: the page carries the probe,
    so a server that answered with some other HTML would serve a board that never asks.
    """
    code, _ = call("/start", {"player_count": 2, "seed": 1234})
    assert code == 200
    code, body = call("/", raw=True)
    if code == 503:
        pytest.skip("the board has not been built in this checkout")
    assert code == 200, body
    assert body.lstrip().startswith("<!doctype html>"), body[:80]
    assert "askServer(\"/state.json\")" in body, (
        "the served page does not ask whether there is a game behind it, so serving it from the "
        "server buys nothing")


def test_an_unbuilt_board_says_where_the_builder_is(monkeypatch, call):
    """Falsified by serving nothing, which makes a blank tab the error message.

    The page is 7.8 MB of inlined art and this process has no business building it. What it can
    do is say which script does.

    A GAME IS STARTED FIRST, which is not scaffolding. `/` answers two different ways now: with
    no game it sends you to the setup page, and only once one exists does it try to serve a
    board -- so without a game this would be asking the redirect whether it mentions a builder.
    """
    assert call("/start", {"player_count": 2, "seed": 1234})[0] == 200
    import tools.board_server.server as mod
    monkeypatch.setattr(mod, "PAGE", mod.PAGE.with_name("no_such_board.html"))
    code, said = call("/")
    assert code == 503, said
    assert "ui/board_v2/" in said["error"], said


def test_a_board_with_no_game_is_sent_to_the_page_that_starts_one(call):
    """Falsified by drawing a board for a game that does not exist.

    A SERVER WAS ASKED FOR A BOARD AND HAS NOTHING TO PUT IN ONE. The page itself falls back to
    its recordings when its probe finds no game, which is right for a file opened off disk and
    wrong here -- a served board drawn from recordings is a board showing somebody else's game
    with nothing on screen saying so. The honest answer is the page that starts one.
    """
    code, where = call("/", raw=True, location=True)
    assert code == 303, "a board with no game behind it answered %s" % code
    assert where == "/setup", "it points at %r rather than the setup page" % where


def test_the_setup_page_is_served_and_says_where_its_builder_is(monkeypatch, call):
    """Falsified by a setup page nobody can reach, or a blank tab when it is not built."""
    code, body = call("/setup", raw=True)
    if code == 503:
        pytest.skip("the setup page has not been built in this checkout")
    assert code == 200, body
    assert body.lstrip().startswith("<!doctype html>"), body[:80]
    assert "Start new Game" in body, "the page served at /setup does not start a game"

    import tools.board_server.server as mod
    monkeypatch.setattr(mod, "SETUP_PAGE", mod.SETUP_PAGE.with_name("no_such_page.html"))
    code, said = call("/setup")
    assert code == 503, said
    assert "ui/board_v2/" in said["error"], said


def test_once_a_game_exists_the_board_is_what_is_served(call):
    """Falsified by a redirect that outlives the thing it was for.

    The setup page is where a board with no game goes, and the moment one exists it stops being
    the answer -- otherwise starting a game would leave you on the page that starts games.
    """
    assert call("/start", {"player_count": 2, "seed": 1234})[0] == 200
    code, body = call("/", raw=True)
    if code == 503:
        pytest.skip("the board has not been built in this checkout")
    assert code == 200, body
    assert "askServer(\"/state.json\")" in body, "that is not the board"


def test_a_game_started_as_printed_is_dealt_the_printed_timeline(call):
    """Falsified by a flag the route reads and does not pass on.

    The engine's own guards hold the deal to the rulebook; this asks the narrower question that
    only the server can answer -- that the choice a player makes on the setup page reaches it.
    """
    code, said = call("/start", {"player_count": 3, "deterministic": True})
    assert code == 200, said
    assert said["deterministic"] is True, "the answer does not say which deal it dealt: %s" % said
    code, stack = call("/buildings.json")
    assert code == 200, stack
    dealt = {row["id"]: row["live_round"]
             for row in stack["buildings"] if row["live_round"] is not None}
    assert dealt == {"chapel": 3, "well": 4, "quarry": 5, "mint": 6,
                     "stone_yard": 9, "grain_store": 10, "cloisters": 11, "indulgences": 12,
                     "mill": 16, "pulpit": 17, "kogge": 18, "wagon_yard": 19}, (
        "a game started as printed was dealt something else: %s" % dealt)


def test_each_offered_turn_carries_what_it_answers(call):
    """Falsified by a board that would have to work the answers out for itself.

    THE ANSWERS ARE THE SERVER'S AND THE NARROWING IS THE PAGE'S, which is the whole shape of the
    seam: what a turn answers is a fact about the game, and which questions are still live is a
    comparison of those facts. The page used to derive some of them -- the walk by parsing a node
    id, an allocation by netting the moves -- and every derivation was a second opinion about the
    rules living on the wrong side.

    NOTHING READS THIS YET. It is step 5a: the sheet arrives while the page still narrows by its
    own clauses, so the pull request that swaps them can hold the two against each other.

    THE SHEET ITSELF IS NOT RE-DERIVED HERE. `answers_for` is what the page will read, so that is
    what this compares against -- a test that spelled the answers out again would pass whenever
    the two spellings agreed and say nothing about either.
    """
    turns = _walked_into_a_turn(call)
    said = call("/actions.json")[1]
    session = call.server.session
    board = session.config.board

    offered = {
        action_id(one): one
        for one in session.offered_actions()
        if isinstance(one, FullTurnAction)
    }
    assert offered, "this position offers no whole turn, so nothing below is checked"
    assert turns, turns

    for entry in said["action"]:
        action = offered.get(entry["decision_id"])
        if action is None:
            # A DECISION THAT IS NOT A WHOLE TURN ANSWERS NOTHING, and says so by carrying no
            # answers at all rather than an empty set of them. ITS FIELDS STAY: it has no answers
            # and the board still has to draw it -- the setup sow walks its own offers by origin
            # and route.
            assert "answers" not in entry, entry
            assert "fields" in entry, entry
            continue
        assert entry["answers"] == _plain(answers_for(action, board)), (
            "the answers served for %s are not the ones the sheet gives" % entry["decision_id"]
        )
        # AND THE RAW FIELDS ARE GONE, which is step 5c. The board narrows by what a turn answers;
        # the fields were the page's to dress and interpret, and every interpretation was a rule
        # on the wrong side of the seam.
        assert "fields" not in entry, (
            "%s still carries the engine's own fields" % entry["decision_id"]
        )
        # AND THE ONE READING THAT IS NOT AN ANSWER rides with them: how many moves this turn's
        # arrangement spends, which the line counts against the duty value and which does not
        # follow from the answer.
        assert entry["allocation_cost"] == len(action.allocation_moves or ()), (
            "%s does not say how many moves its arrangement spends" % entry["decision_id"]
        )

    # AND THE QUESTIONS, WHICH THE PAGE MUST NOT SPELL A SECOND TIME. A label and whether an
    # answer may be "none" are facts about the game; the page reads them.
    assert said["questions"] == _plain(QUESTIONS), said["questions"]
    assert set(said["questions"]) == set(ANSWERS), (
        "a question is published that no answer belongs to, or the other way about"
    )
    for entry in said["action"]:
        if "answers" in entry:
            assert set(entry["answers"]) == set(ANSWERS), (
                "%s answers a different set of questions than the board is told about: %s"
                % (entry["decision_id"], sorted(set(entry["answers"]) ^ set(ANSWERS)))
            )

    # AND THE OFFERS NO PRESS CAN TELL APART, EMPTY SINCE THE ENGINE KEPT ONE SPELLING PER SOW.
    # Published rather than assumed: a board that left the confirm dark with nothing on screen
    # saying why is the one outcome worth naming.
    assert said["inseparable"] == [], said["inseparable"]


def test_a_decision_that_is_not_a_whole_turn_answers_nothing(call):
    """Falsified by naming an empty set of answers where there are none to give.

    THE OPENING OF A GAME IS NOT A TURN. It offers the start-player choice, and after a
    resolution is committed it offers the end of the turn -- neither of which answers any of the
    sheet's questions. ABSENT AND NOT EMPTY, because "this decision has no answers" and "this
    decision answered nothing" are different things, and a page reading an empty set would narrow
    on it.

    ITS OWN TEST, because the position the guard above walks to offers nothing but whole turns,
    so it could never have witnessed this.
    """
    call("/start", {"player_count": 2, "seed": 1234})
    said = call("/actions.json")[1]
    assert said["action"], said
    assert not any(one["type"] == "FullTurnAction" for one in said["action"]), (
        "the opening offers a whole turn, so this no longer measures what it was written for"
    )
    for one in said["action"]:
        assert "answers" not in one, (
            "%s is not a whole turn and carries answers anyway: %s" % (one["type"], one)
        )
        # AND IT KEEPS THE ENGINE'S FIELDS, which the whole turns gave up in step 5c. It has no
        # answers to narrow by and the board still has to draw it: the setup sow walks its own
        # offers by origin and route, and a start-player choice names a seat.
        assert "fields" in one, (
            "%s has no answers and lost its fields too, so nothing can draw it: %s"
            % (one["type"], one)
        )
    # AND THE QUESTIONS ARE STILL NAMED, because they are facts about the game and not about
    # whichever decision happens to be on offer.
    assert set(said["questions"]) == set(ANSWERS), said["questions"]


def test_moved_says_what_the_last_decision_sowed(call):
    """Falsified by a board that is told where the acolytes are and never that they travelled.

    A POSITION CANNOT SAY THIS. Where an acolyte stands is a fact about one position; which
    acolyte walked from which tile to which is the difference between two of them. The board
    needs the second to draw a sow being watched back, and until this route existed a game
    replayed through the transport showed no sowing at all -- the whole decision applied at once
    under a button whose own words are "draw the sow and the round end as they happened".

    THE LAST PRESS AND NOT THE SEQUENCE, which is the opposite of /round_end.json and the one
    way this is easy to get wrong. A round end spans several decisions and does its work in the
    first, so that route is handed the whole sequence; a sow is one decision doing its own work,
    and a sow never happens inside a round end. Handed `round_end_events` this route would
    answer with an empty list for every sow in the game and look, from the board, exactly like a
    game that did no sowing.

    Falsified by: reading the round end's events; answering only after a turn's sow and not the
    setup's; keeping a previous decision's movements once another decision has been taken.
    """
    call("/start", {"player_count": 2, "seed": 4242})

    code, said = call("/moved.json")
    assert code == 200, said
    assert said["moves"] == [], (
        "a game that has taken no decision claims something moved: %s" % said["moves"])

    # THE SETUP SOW IS A SOW, and it is the first thing any recording shows.
    sowed = None
    for _ in range(12):
        offered = call("/actions.json")[1].get("action") or []
        if not offered:
            break
        call("/decide", {"kind": "action", "decision_id": offered[0]["decision_id"]})
        moves = call("/moved.json")[1]["moves"]
        if moves:
            sowed = (offered[0]["decision_id"], moves)
            break

    assert sowed, "no decision in the opening of a game reported moving anybody"
    decision_id, moves = sowed
    assert all(one["what"] == "acolyte" for one in moves), moves
    assert len({one["from"] for one in moves}) == 1, (
        "%s fanned acolytes out of more than one tile: %s" % (decision_id, moves))
    assert all(isinstance(one["to"], int) and isinstance(one["seat"], int) for one in moves), moves

    # AND IT IS THE LAST DECISION'S, not a tally that grows. The next decision answers for
    # itself, which is what lets the board draw one step at a time while a recording plays.
    after = call("/actions.json")[1].get("action") or []
    if after:
        call("/decide", {"kind": "action", "decision_id": after[0]["decision_id"]})
        again = call("/moved.json")[1]["moves"]
        assert again != moves or len(again) == len(moves), again
        assert all(one["what"] == "acolyte" for one in again), again


def _played_folder():
    """Where this test's server is recording, which the fixture points at a scratch path."""
    from tools.board_server import recording as rec
    return pathlib.Path(rec.PLAYED)


def _watchable(call, name="guarded.jsonl"):
    """A recording of a real game, written where this test's server will find it."""
    import tools.board_server.recording as rec
    call("/start", {"player_count": 2, "seed": 4242})
    for _ in range(6):
        offered = call("/actions.json")[1].get("action") or []
        if not offered:
            break
        call("/decide", {"kind": "action", "decision_id": offered[0]["decision_id"]})
    written = sorted(rec.PLAYED.glob("*.jsonl"))
    assert written, "the server recorded no game to watch"
    return written[-1].name


def test_a_recording_opens_even_when_a_game_is_already_being_played(call):
    """Falsified by a review that keeps the game the player was in the middle of.

    THIS IS THE ORDINARY ORDER AND IT WAS THE BROKEN ONE. A server is started, a game exists,
    and then somebody asks to watch a recording -- which is what the setup page's second tab
    now makes a single press. What happened was that the review opened against the SESSION
    ALREADY IN HAND: `_at` rebuilt only when the decision count differed, a recording opens at
    nought, and a game just started also stands at nought, so the player's own game was judged
    already right and kept.

    THE TABLE SIZE IS WHAT TELLS THEM APART, and nothing softer does. Asking whether the seek
    succeeded is not enough: the opening decisions of one game are often legal in another, so a
    board showing the wrong game entirely will step through several of them without complaint.
    This watches a two-seat recording from inside a three-seat game and asks how many seats are
    on the board.

    Falsify: compare decision counts alone again; keep a session across two different
    recordings; let a started game leave `session_of` pointing at a recording.
    """
    name = _watchable(call)
    watched_seats = call("/recordings.json")[1]["recordings"]
    watched_seats = [one for one in watched_seats if one["name"] == name][0]["player_count"]

    # A GAME IN HAND, AT THE SAME NUMBER OF DECISIONS A REVIEW OPENS AT, AND A DIFFERENT SIZE.
    other = 3 if watched_seats != 3 else 2
    call("/start", {"player_count": other, "seed": 99})
    assert call("/actions.json")[1].get("action"), (
        "the fresh game offers nothing, so this guard proves nothing")
    assert len(call("/seats.json")[1]["seats"]) == other

    code, said = call("/review", {"name": name})
    assert code == 200, said
    assert said["watching"]["at"] == 0, (
        "the review did not open at the beginning: %s" % said["watching"])

    seats = len(call("/seats.json")[1]["seats"])
    assert seats == watched_seats, (
        "the board shows %d seats and the recording was played at %d, so the review opened "
        "against the game that was already in hand" % (seats, watched_seats))

    code, stepped = call("/seek", {"by": 1})
    assert code == 200, (
        "one step into a recording failed, which on the board is a play button that does "
        "nothing: %s" % stepped)
    assert stepped["watching"]["at"] == 1, (
        "one step forward moved %s decisions" % stepped["watching"]["at"])
    assert len(call("/seats.json")[1]["seats"]) == watched_seats


def test_a_game_being_watched_offers_nothing_that_playing_it_would_offer(call):
    """Falsified by a board that lights up over somebody else's finished game.

    `decide` HAS ALWAYS REFUSED DURING A REVIEW and /actions.json went on answering with every
    turn the position allowed -- a hundred and seventy-four of them at one measured step. The
    board draws what it is offered, so it lit the tiles and let a viewer pick up acolytes and
    walk a sow; the refusal arrived only at the final press.

    HELD AGAINST THE SAME POSITION PLAYED RATHER THAN WATCHED, which is the only way to ask
    this honestly. "A review offers nothing" is satisfied by a position that offers nothing to
    anybody, and most positions in a short recording are one or another kind of empty -- the
    first version of this guard passed happily with the fix taken back out. So the recording is
    walked twice, once by playing its own decisions and once by watching them, and the two
    answers are compared at every step.

    Falsify: offer the actions again; offer the turn steps; serve the sow tree; refuse the
    whole document instead, which the board cannot draw a position over; drop the readings that
    say what the game DID.
    """
    name = _watchable(call)
    whole = [json.loads(line) for line in
             (_played_folder() / name).read_text(encoding="utf-8").splitlines()]
    decisions = [one for one in whole if one.get("line") == "decision"]
    setup = [one for one in whole if one.get("line") == "setup"][0]

    # ---- PLAYED: the same decisions, taken for real, remembering what each position offered.
    call("/start", {"player_count": setup["player_count"], "seed": setup["seed"],
                    "deterministic": setup.get("deterministic", False)})
    playing = []
    for one in decisions:
        code, said = call("/decide", {"kind": one["kind"], "decision_id": one["decision_id"]})
        if code != 200:
            break
        acts = call("/actions.json")[1]
        playing.append({"action": len(acts["action"]), "turn_step": len(acts["turn_step"]),
                        "sow": call("/sow.json")[0],
                        "oblate": acts["oblate"], "alms_paid": acts["alms_paid"]})
    assert playing, "none of the recording's decisions could be played, so there is no pair"
    assert any(one["action"] or one["turn_step"] for one in playing), (
        "no position in this recording offers anything even when played, so a watched one "
        "offering nothing would prove nothing")
    assert any(one["sow"] == 200 for one in playing), (
        "no position in this recording serves a sow tree even when played, so a watched one "
        "refusing would prove nothing")

    # ---- WATCHED: the same walk, and nothing on offer at any step of it.
    call("/review", {"name": name})
    for i, was in enumerate(playing):
        call("/seek", {"by": 1})
        acts = call("/actions.json")[1]
        assert acts["action"] == [], (
            "step %d offers %d turns to take, where playing it offered %d"
            % (i, len(acts["action"]), was["action"]))
        assert acts["turn_step"] == [], acts["turn_step"]
        assert acts["questions"] == [] and acts["inseparable"] == [], acts
        code, said = call("/sow.json")
        assert code != 200, "step %d serves a sow tree to walk" % i
        assert "watched" in str(said.get("error", "")), (
            "step %d refuses the tree for some other reason than the review: %r"
            % (i, said.get("error")))
        # ---- AND THE READINGS ARE THE ONES PLAYING IT GAVE, because they are not offers.
        assert acts["oblate"] == was["oblate"], (
            "step %d reads the shortage rule as %r watched and %r played"
            % (i, acts["oblate"], was["oblate"]))
        assert acts["alms_paid"] == was["alms_paid"], (
            "step %d reads the Alms rows as %r watched and %r played"
            % (i, acts["alms_paid"], was["alms_paid"]))

    # ---- AND STARTING A GAME TAKES THE BOARD BACK.
    call("/start", {"player_count": 2, "seed": 404})
    assert call("/actions.json")[1]["action"], (
        "starting a game after watching one offers nothing, so the board is now dead")


def test_a_test_run_writes_no_games_into_the_repository(call):
    """Falsified by a test suite that fills the list of games a person meant to keep.

    EVERY SERVED GAME IS RECORDED AS IT IS PLAYED, which is the point of the recorder, and this
    file's fixture serves a great many of them. The module constant pointed at the repository's
    own `recordings/played/` and nothing redirected it, so each run wrote its games in beside
    the ones somebody had played.

    IT WAS INVISIBLE UNTIL SOMETHING LISTED THE FOLDER. The moment the setup page grew a list
    of games to watch, the top of it -- newest first -- was two dozen test games with no
    decisions in them, and a real game from that morning was twenty rows down. Reported as
    "where are the games I played from today".

    SO THIS ASKS THE FIXTURE AND NOT THE FILESYSTEM. Counting files before and after would pass
    on a run that wrote and tidied up, and would be answering about whichever tests happened to
    run first.

    Falsify: drop the redirect from the fixture; point it somewhere inside the repository.
    """
    from tools.board_server import recording as rec

    call("/start", {"player_count": 2, "seed": 4242})
    where = pathlib.Path(rec.PLAYED).resolve()
    repo = pathlib.Path(__file__).resolve().parents[1]
    assert repo not in where.parents and where != repo / "recordings" / "played", (
        "a served test game is recorded into %s, which is inside the repository" % where)
    assert list(where.glob("*.jsonl")), (
        "the game this test started was not recorded anywhere, so the redirect may be pointing "
        "at a folder nothing writes to and this guard would pass on a broken recorder")


# --------------------------------------------------------- the positions worth opening at


def _offered(call):
    """Everything that may be pressed right now, whichever list the server files it under.

    /actions.json KEEPS THE KINDS APART and a caller that wants "what can I press" wants them
    together. Reading one key would quietly pass while the other held the offer that matters.
    """
    _, said = call("/actions.json")
    out = []
    for kind, listed in said.items():
        if isinstance(listed, list):
            for one in listed:
                if isinstance(one, dict) and "decision_id" in one:
                    out.append(dict(one, kind=one.get("kind", kind)))
    return out


def test_every_written_down_position_opens_and_is_a_save_with_nothing_left_to_look_up():
    """Falsified by a position naming a file that is gone, and by one carrying a dangling path.

    THE PATH IS THE WHOLE RISK. A scenario names its setup by a path resolved against the
    scenario's own location, so a scenario written into a transcript as it stands is a save
    that refers to a file the reader may not have -- and the failure arrives later, when
    somebody replays a recording on another machine, not here. Resolving it once and dropping
    it is what makes an opened position self-contained, and that is what this asks for.
    """
    from tools.board_server import positions

    assert positions.THE_POSITIONS, "the list is empty, so this guard holds nothing"
    for one in positions.THE_POSITIONS:
        assert one.path.is_file(), "%s names %s, which is not there" % (one.key, one.path)
        opened = positions.opened(one.key)
        scenario = opened["setup"]["scenario"]
        assert "setup_file" not in scenario, (
            "%s carries a setup_file, so its save refers to a path a reader may not have"
            % one.key)
        assert scenario.get("initial_state"), "%s opened without a position in it" % one.key
        assert opened["decisions"] == [], "%s opened part-played" % one.key


def test_a_position_opens_the_board_and_lands_where_its_note_says(call):
    """Falsified by a position whose presses no longer reach what it was written for.

    THE PRESSES ARE A HUMAN JUDGEMENT AND THAT IS EXACTLY WHY THEY NEED HOLDING. Nothing
    derives them; somebody counted them once, for a position that was interesting that day.
    A rules change that moves the Confession Box one press further off would leave the entry
    quietly opening somewhere else, and the list would still look right.
    """
    from tools.board_server import positions

    for one in positions.THE_POSITIONS:
        # NOTHING IS PRESSED HERE, AND THAT IS THE POINT. An earlier version of this guard took
        # the presses itself and then asked where it had arrived, which is a guard testing its
        # own loop: every position passed while the sheet opened each one at its scenario,
        # because the server was taking no presses at all. Opening is the whole claim.
        status, _ = call("/start", {"position": one.key})
        assert status == 200, "%s did not open: %s" % (one.key, status)
        offers = _offered(call)
        reached = {offer["decision_id"].split(":")[0] for offer in offers}
        if one.lands_on == positions.OVER:
            assert not offers, (
                "%s says the game is over after %d press(es) and it still offers %s"
                % (one.key, one.presses, sorted(reached)))
        elif one.lands_on is not None:
            assert one.lands_on in reached, (
                "%s says it lands on %s after %d press(es) and it reached %s"
                % (one.key, one.lands_on, one.presses, sorted(reached) or ["nothing"]))
        else:
            assert one.presses == 0, (
                "%s presses %d times and says nothing about where that lands"
                % (one.key, one.presses))
            assert offers, "%s opens where it stands and there is nothing to press" % one.key


def test_an_opened_position_is_an_ordinary_game_that_is_recorded_and_can_be_taken_back(call):
    """Falsified by opening a position being a look rather than a game.

    HALF THE POINT IS WHAT HAPPENS AFTER. A position you can look at and not press is a
    screenshot; the reason to open the Confession Box is to use it and watch what the board
    does next -- and if that misbehaves, the recording is the thing that gets sent back.
    """
    call("/start", {"position": "confession_box"})
    _, before = call("/transcript.json")
    assert before["setup"]["scenario"]["initial_state"], "the save carries no position"
    # THE PRESSES THE POSITION TOOK ARE IN THE SAVE, which is what makes resuming it land in
    # the same place rather than two turns short of it.
    was = len(before["decisions"])
    assert was == 2, "the Confession Box position should arrive two presses in, not %d" % was

    offers = _offered(call)
    assert offers, "the position opened with nothing to press"
    call("/decide", {"kind": offers[0]["kind"], "decision_id": offers[0]["decision_id"]})
    _, after = call("/transcript.json")
    assert len(after["decisions"]) == was + 1, "the press was not written down"

    # AND THE SAVE IS A SAVE: resuming it is accepted, which a dangling setup path would not
    # be, and it arrives where it was rather than at the scenario it was built from.
    status, _ = call("/start", {"transcript": before})
    assert status == 200, "the opened position could not be resumed from its own transcript"
    _, resumed = call("/transcript.json")
    assert len(resumed["decisions"]) == was, (
        "resuming the save landed %d presses in rather than %d"
        % (len(resumed["decisions"]), was))

    # A TURN TAKEN IN A POSITION CAN STILL BE TAKEN BACK, asked of a position that opens inside
    # a turn. It is NOT asked of the Confession Box above, because answering that question is
    # not a turn in progress -- `turn_began_at` counts it as settled and there is nothing to
    # put back. Asserting otherwise here would have been this guard inventing a rule.
    call("/start", {"position": "scriptorium"})
    offered = _offered(call)
    assert offered, "the scriptorium position opened with nothing to press"
    call("/decide", {"kind": offered[0]["kind"], "decision_id": offered[0]["decision_id"]})
    assert len(call("/transcript.json")[1]["decisions"]) == 1, "the turn was not written down"
    call("/restart", {})
    assert call("/transcript.json")[1]["decisions"] == [], "the turn was not taken back"


def test_a_position_nobody_wrote_down_is_refused_and_the_refusal_names_the_list(call):
    """Falsified by an unknown position crashing, and by a refusal that does not help.

    A TYPO IS THE COMMON CASE and the answer is the only place the keys are written down for
    somebody holding the wrong one.
    """
    from tools.board_server import positions

    status, said = call("/start", {"position": "no_such_position"})
    assert status == 400, "an unknown position should be a refusal, not %s" % status
    for key in positions.BY_KEY:
        assert key in said["error"], (
            "the refusal does not name %s, so it cannot be acted on" % key)


def test_the_positions_payload_says_what_each_one_is_for(call):
    """Falsified by a position with no note, and by the payload losing the press count.

    THE NOTE IS THE FEATURE. A key like `alms_six` means nothing to somebody opening the sheet
    for the first time, and the press count is the one surprise the list can spring: a row that
    takes two turns on your behalf and does not say so is a row that lands you somewhere else.
    """
    _, said = call("/positions.json")
    listed = said["positions"]
    assert listed, "no positions were served"
    for one in listed:
        assert one["title"].strip(), "%s has no title" % one["key"]
        assert len(one["note"].strip()) > 30, "%s has no note worth reading" % one["key"]
        assert isinstance(one["presses"], int) and one["presses"] >= 0, (
            "%s does not say how many presses it takes" % one["key"])


def test_a_position_that_promises_a_building_or_an_alms_row_is_holding_that_promise():
    """Falsified by a note that was true the day it was written.

    THE NOTES ARE THE FEATURE AND PROSE DRIFTS. "Somebody owns a Bank and it is their turn"
    is the only reason to pick that row, and nothing in a string holds a scenario to it: a
    rules change, or a scenario edited for the engine's own reasons, and the row goes on
    promising a Bank that is not there. `shows` and `alms_row` are the same claims in a form
    that can be asked of the position.

    AND THE PLAYER TO ACT IS THE ONE ASKED, not merely somebody at the table. A building on
    the opponent's board, drawn in a column nobody is looking at, is not what the note offers.
    """
    from pilgrim.io import scenarios
    from tools.board_server import positions

    asked = 0
    for one in positions.THE_POSITIONS:
        if one.shows is None and one.alms_row is None:
            continue
        loaded = scenarios.load_scenario(one.path)
        state = loaded.state
        if one.shows is not None:
            acting = state.players[int(state.active_player)]
            held = tuple(acting.player_board_slots.active_buildings or ())
            assert one.shows in held, (
                "%s says it shows a %s on the board of the player to act, who holds %s"
                % (one.key, one.shows, list(held) or "nothing"))
            asked += 1
        if one.alms_row is not None:
            rows = [player.alms_position for player in state.players]
            assert one.alms_row in rows, (
                "%s says a disc rests on row %d and the discs are on %s"
                % (one.key, one.alms_row, rows))
            asked += 1
    assert asked >= 5, "only %d promises were checked, so this guard holds almost nothing" % asked


# ------------------------------------------------------- replacing the server from the board
def test_relaunch_answers_first_and_leaves_the_exec_to_the_thread_that_will_live(monkeypatch):
    """Falsified by exec'ing inside the handler, and by exec'ing from the thread at all.

    THE ORDER IS HALF THE FEATURE. Replacing the process image closes the socket the reply is
    travelling on, so a relaunch that execs before answering is indistinguishable, from the
    page's side, from the server falling over -- and the page would have nothing to wait on.

    WHO EXECS IS THE OTHER HALF. This thread is a daemon and the interpreter does not wait for
    it. If it carries the exec, then shutdown() frees the main thread to run out of main() and
    kill it mid-flight, and the board exits 0 instead of coming back. So the thread ends
    serve_forever and writes nothing else down but the port, and `finish_the_relaunch` below
    does the rest from the main thread.

    DRIVEN AGAINST A STAND-IN SERVER, because the real one here is this pytest process: an exec
    would replace the test run with a board server and report nothing to anybody. That the real
    thing comes back is driven against a subprocess below, which is the only place it means
    anything.
    """
    import time as clock

    from tools.board_server import server as mod

    class Stub:
        def __init__(self):
            self.did = []

        def shutdown(self):
            self.did.append("shutdown")

        def server_close(self):
            self.did.append("closed")

    stub = Stub()
    ran: list = []
    monkeypatch.setattr(mod.os, "chdir", lambda where: ran.append(("chdir", str(where))))
    monkeypatch.setattr(mod.os, "execv", lambda exe, argv: ran.append((exe, list(argv))))

    said = mod.relaunch(stub, 8841, after=0.01)
    assert said == {"relaunching": True, "port": 8841}, said
    assert stub.did == [], "serve_forever was ended before the answer was away: %s" % stub.did
    assert stub.relaunch_onto == 8841, (
        "the port the board is waiting on was not written down where the main thread looks")

    for _ in range(100):
        if stub.did:
            break
        clock.sleep(0.02)

    assert stub.did == ["shutdown"], (
        "the thread did more than end serve_forever: %s" % stub.did)
    clock.sleep(0.1)
    assert ran == [], (
        "the exec happened on the daemon thread, which the interpreter will not wait for: %s"
        % ran)


def test_the_main_thread_finishes_the_relaunch_from_the_root_with_the_right_command(monkeypatch):
    """Falsified by coming back on a different port, and by exec'ing from the wrong directory.

    THE PORT IS PASSED ON. The browser is already pointed at one; a fresh process on the
    default would leave it knocking at an address nothing will ever answer.

    THE COMMAND IS SPELLED OUT RATHER THAN TAKEN FROM argv, because `sys.argv[0]` under -m is
    a path to __main__.py, which re-running directly would import differently.
    """
    from tools.board_server import server as mod

    class Stopped:
        relaunch_onto = 8841

    ran: list = []
    monkeypatch.setattr(mod.os, "chdir", lambda where: ran.append(("chdir", str(where))))
    monkeypatch.setattr(mod.os, "execv", lambda exe, argv: ran.append((exe, list(argv))))

    mod.finish_the_relaunch(Stopped())

    assert ran and ran[0] == ("chdir", str(mod.ROOT)), (
        "the exec did not happen from the repository root: %s" % ran)
    exe, argv = ran[-1]
    assert argv[:3] == [exe, "-m", "tools.board_server"], (
        "the command is not how this server is started: %s" % argv)
    assert argv[-2:] == ["--port", "8841"], (
        "the fresh process is not told which port to come back on: %s" % argv)


def test_a_server_that_was_never_asked_to_relaunch_just_stops(monkeypatch):
    """Falsified by Ctrl-C restarting the board instead of ending it.

    serve_forever returns for two reasons and only one of them is a relaunch. The written-down
    port is how the two are told apart, so a server nobody asked must exec nothing at all.
    """
    from tools.board_server import server as mod

    ran: list = []
    monkeypatch.setattr(mod.os, "chdir", lambda where: ran.append(("chdir", str(where))))
    monkeypatch.setattr(mod.os, "execv", lambda exe, argv: ran.append((exe, list(argv))))

    class NeverAsked:
        pass

    mod.finish_the_relaunch(NeverAsked())
    assert ran == [], "a server nobody asked to relaunch replaced itself anyway: %s" % ran


def test_the_server_shuts_its_socket_before_it_execs_and_execs_before_it_returns(monkeypatch):
    """Falsified by exec'ing while the listening socket is still open, and by never exec'ing.

    THE ORDER IS WHY THE FRESH PROCESS CAN HAVE THE PORT. Exec first and the address is still
    held by the image being replaced, so the board comes back to a port it has to fight for.

    AND THE EXEC HAS TO BE REACHED AT ALL. This is the whole of the bug it was written for: the
    exec used to sit on a daemon thread, main() ran past it, and the process that was supposed
    to come back exited 0 instead. Driven through main() because main() is where the order now
    lives, with a stand-in server so that nothing really replaces this test run.
    """
    import sys as system

    from tools.board_server import __main__ as entry
    from tools.board_server import server as mod

    order: list = []

    class Stub:
        server_address = ("127.0.0.1", 8841)
        relaunch_onto = 8841

        def serve_forever(self):
            order.append("served")

        def server_close(self):
            order.append("closed")

    monkeypatch.setattr(entry, "serve", lambda port: Stub())
    monkeypatch.setattr(mod.os, "chdir", lambda where: None)
    monkeypatch.setattr(mod.os, "execv", lambda exe, argv: order.append("exec"))
    monkeypatch.setattr(system, "argv", ["board", "--port", "8841"])

    assert entry.main() == 0
    assert order == ["served", "closed", "exec"], (
        "the socket and the exec did not happen in the one order that works: %s" % order)


def test_the_board_can_ask_for_a_relaunch_and_is_told_which_port_to_wait_for(call, monkeypatch):
    """Falsified by the route not reaching the relaunch, and by it answering nothing useful."""
    from tools.board_server import server as mod

    asked: list = []
    monkeypatch.setattr(mod, "relaunch",
                        lambda server, port, **rest: asked.append(port)
                        or {"relaunching": True, "port": port})
    code, said = call("/relaunch", {})
    assert code == 200, "a relaunch was refused: %s" % said
    assert said.get("relaunching") is True, said
    assert asked and asked[0] == said["port"], (
        "the route answered a port it did not ask to come back on: %s" % said)


def test_the_relaunch_route_is_posted_and_not_got(call):
    """Falsified by a server that replaces itself because something followed a link.

    A GET IS WHAT A BROWSER DOES ON ITS OWN -- a prefetch, a history entry, somebody opening
    the address bar -- and none of those is a person asking for the process to go away.
    """
    code, said = call("/relaunch")
    assert code == 404, "a GET of /relaunch was answered with %s: %s" % (code, said)


def test_a_real_server_asked_to_relaunch_comes_back_on_the_same_port(tmp_path):
    """Falsified by the only thing that matters: a board that presses this and never comes back.

    A SUBPROCESS, BECAUSE THE EXEC IS THE FEATURE. Everything above drives the shape of the
    call; none of it would notice an exec that lands on a port nothing can bind, or a command
    that fails to import, or a socket this process never let go of. This starts the server the
    way a person starts it, presses the route the board presses, and waits.

    AND THE SAME PID, WHICH IS THE POINT OF AN EXEC OVER A FORK. The new process IS the old one,
    so whoever started it still has it in their terminal and Ctrl-C still stops it.
    """
    import os
    import signal
    import socket
    import subprocess
    import sys
    import time as clock

    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]

    root = pathlib.Path(__file__).resolve().parents[1]
    started = subprocess.Popen(
        [sys.executable, "-m", "tools.board_server", "--port", str(port)],
        cwd=str(root), env={**os.environ, "PYTHONPATH": str(root)},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def answering(within=15.0):
        end = clock.time() + within
        while clock.time() < end:
            if started.poll() is not None:
                return False
            try:
                urllib.request.urlopen("http://127.0.0.1:%d/recordings.json" % port, timeout=1)
                return True
            except Exception:                              # noqa: BLE001 -- not up yet
                clock.sleep(0.15)
        return False

    try:
        assert answering(), "the server never came up, so this guard holds nothing"
        was = started.pid
        urllib.request.urlopen(urllib.request.Request(
            "http://127.0.0.1:%d/start" % port,
            data=json.dumps({"player_count": 2, "seed": 5}).encode(),
            headers={"Content-Type": "application/json"}))
        urllib.request.urlopen("http://127.0.0.1:%d/transcript.json" % port)

        answer = json.loads(urllib.request.urlopen(urllib.request.Request(
            "http://127.0.0.1:%d/relaunch" % port, data=b"{}",
            headers={"Content-Type": "application/json"})).read())
        assert answer["port"] == port, answer

        clock.sleep(0.8)
        assert answering(), "the server was replaced and never came back on %d" % port
        assert started.poll() is None and started.pid == was, (
            "the relaunch forked instead of exec'ing, so the terminal that started this no "
            "longer holds it")
        with pytest.raises(urllib.error.HTTPError) as gone:
            urllib.request.urlopen("http://127.0.0.1:%d/transcript.json" % port)
        assert gone.value.code == 409, (
            "the game in memory survived a relaunch, so the process was not replaced")
    finally:
        try:
            os.kill(started.pid, signal.SIGTERM)
            started.wait(timeout=5)
        except Exception:                                  # noqa: BLE001 -- already gone
            pass


def test_the_season_end_position_stops_before_the_season_ends_and_then_ends_one(call):
    """Falsified by a position that opens past the thing it is named for.

    IT WAS WRITTEN AT TWO PRESSES AND AROUND THE WRONG SIDE OF ITS OWN SUBJECT. The board
    opened with the round end already resolved -- every step done, the season already turned --
    so the one thing the entry exists to show had happened before you got there. Reported as
    "this is not suitable to check if season end works", which it was not.

    SO THE CLAIM IS THE SEQUENCE AND NOT THE POSITION. It stands with the last turn of the
    season taken and End Turn still to press; pressing it has to produce a round end that
    carries a Season End step and leaves the game in the next season. All three are asked
    here, because any one of them going quietly false puts the entry back where it was.
    """
    call("/start", {"position": "season_end"})

    _, before = call("/state.json")
    season_before = before["state"]["timing"]["season_number"]
    _, standing = call("/round_end.json")
    assert not standing.get("live"), (
        "the position opens with the round end already running, so there is nothing left to "
        "watch happen: %s" % standing.get("asking"))

    offered = _offered(call)
    assert [one["decision_id"] for one in offered] == ["end_turn"], (
        "the position should stand on the last press of the season and nothing else, and it "
        "offers %s" % [one["decision_id"] for one in offered])

    call("/decide", {"kind": offered[0]["kind"], "decision_id": offered[0]["decision_id"]})

    _, ended = call("/round_end.json")
    assert ended.get("live"), "ending the turn did not start a round end: %s" % ended
    named = [step.get("name") for step in ended.get("steps") or []]
    assert "Season End" in named, (
        "the round end this position runs carries no Season End step, so it cannot show one: "
        "%s" % named)

    _, after = call("/state.json")
    assert after["state"]["timing"]["season_number"] == season_before + 1, (
        "the season did not turn: %s to %s"
        % (season_before, after["state"]["timing"]["season_number"]))


def test_every_position_hands_the_board_a_market_a_real_game_could_have(call):
    """Falsified by opening the board on an engine rule fixture dressed as a position.

    A RULE FIXTURE IS NOT A BOARD. The scenarios named for a building put that building on a
    player's board and then empty the market -- `building_market: []` -- so the rule under
    test stands alone. Right for the engine, impossible on a board: a real game always has
    twelve buildings in the market, less any that have been taken.

    AND IT READ AS THREE FAULTS RATHER THAN ONE MISSING THING. No building stack at all, the
    map and turn controls sitting where the stack should have started because that is what
    they are placed against, and the player board saying "Also held" because that line is for
    a building owned and not in the stack. Reported as "how is it possible that this scenario
    results in all these fundamental bugs" -- it was one scenario fact, three times over.

    ELEVEN AND NOT TWELVE IS FINE, because a building on somebody's board is not in the market
    and the engine refuses to have it in both. What is not fine is a board with no market.
    """
    from tools.board_server import positions

    for one in positions.THE_POSITIONS:
        call("/start", {"position": one.key})
        _, said = call("/state.json")
        market = said["state"].get("building_market") or []
        held = {building
                for seat in said["state"]["players"]
                for building in ((seat.get("player_board_slots") or {})
                                 .get("active_buildings") or ())}
        assert len(market) + len(held) >= 11, (
            "%s opens with %d buildings in the market and %d on boards; a game cannot be in "
            "that position, and the board draws no stack, puts the turn controls where the "
            "stack would have been, and reports every owned building as merely 'also held'"
            % (one.key, len(market), len(held)))


def test_the_three_building_position_offers_the_turn_it_was_written_for():
    """Falsified by a position whose note describes a turn the engine no longer offers there.

    THE NOTE NAMES A TURN, NOT A BUILDING. `shows` holds a position to a card on a board; this
    one promises more -- the Wagon Yard takes the Infirmary for no fee, the Infirmary buys a
    second Ordain, and the one wheat the seat holds pays for the first while the Bank's silver
    pays for the other. A rules change, or a stock edited for another reason, and the row would
    go on promising a turn that is not there.
    """
    from pilgrim.io import scenarios
    from pilgrim.model.actions import FullTurnAction
    from pilgrim.rules.transition import apply_action, legal_actions
    from tools.board_server import positions

    one = positions.the("wagon_yard_infirmary_bank")
    loaded = scenarios.load_scenario(one.path)
    state, config = loaded.state, loaded.config
    seat = state.player_state(state.active_player)
    assert (seat.resources.wheat, seat.resources.silver) == (1, 2), (
        "the note says one wheat and two silver and the seat holds %d and %d"
        % (seat.resources.wheat, seat.resources.silver))

    the_turn = [
        turn for turn in legal_actions(state, config)
        if isinstance(turn, FullTurnAction)
        and turn.ordination_steps == ("ordain", "ordain")
        and turn.hired_building_id == "infirmary"
        and turn.free_hire_enabler_building_id == "wagon_yard"
        and turn.bank_payment_silver_amount == 1
    ]
    assert len(the_turn) == 1, (
        "the turn the position was written for is offered %d times" % len(the_turn))
    after = apply_action(state, the_turn[0], config).state.player_state(state.active_player)
    assert (after.resources.wheat, after.resources.silver) == (0, 1), (
        "the turn leaves %d wheat and %d silver, and the note's arithmetic says none and one"
        % (after.resources.wheat, after.resources.silver))
    assert after.workforce.abbey == seat.workforce.abbey + 2, "two were not ordained"


def test_the_bank_spent_on_a_fee_position_is_the_trade_its_note_describes():
    """Falsified by a position whose note describes a trade the engine no longer makes there.

    THE NOTE NAMES TWO TURNS AND SAYS ONE SHUTS THE OTHER. With no wheat, the Infirmary's fee
    can only be met in the Bank's silver, and the Bank stands in once a turn: so the hire is
    one step, paid in silver, and after it no Ordination is offered at all -- while the same
    seat, leaving the Infirmary alone, ordains once on the Bank's silver. A rules change, or a
    stock edited for another reason, and the row would go on promising a lesson that is not
    there.

    THE HIRE IS A STEP OF ITS OWN, asked for the way the board asks: `hires_for_the_turn`.

    Falsify: give the seat a wheat, and the fee is paid in it and the Bank is still to spend;
    take the Bank away, and there is no hire to make; let the Bank stand in twice.
    """
    from pilgrim.io import scenarios
    from pilgrim.model.actions import BuildingActivationStep, FullTurnAction
    from pilgrim.rules.transition import apply_action, apply_turn_step, legal_actions, turn_steps
    from tools.board_server import positions

    one = positions.the("bank_spent_on_a_fee")
    loaded = scenarios.load_scenario(one.path)
    state, config = loaded.state, loaded.config
    seat = state.player_state(state.active_player)
    assert (seat.resources.wheat, seat.resources.silver) == (0, 3), (
        "the note says no wheat and three silver and the seat holds %d and %d"
        % (seat.resources.wheat, seat.resources.silver))

    def ordinations(position):
        return [turn for turn in legal_actions(position, config)
                if isinstance(turn, FullTurnAction) and turn.ordination_steps]

    # ---- LEFT ALONE: one Ordain, paid in the Bank's silver.
    plain = [turn for turn in ordinations(state) if turn.ordination_steps == ("ordain",)]
    assert len(plain) == 1 and plain[0].bank_payment_silver_amount == 1, (
        "without the Infirmary the seat is offered %s"
        % [(turn.ordination_steps, turn.bank_payment_silver_amount) for turn in plain])
    assert all(len(turn.ordination_steps) == 1 for turn in ordinations(state)), (
        "a second step is on offer with no Infirmary hired: %s"
        % sorted({turn.ordination_steps for turn in ordinations(state)}))
    after = apply_action(state, plain[0], config).state.player_state(state.active_player)
    assert (after.resources.silver, after.workforce.abbey) == (2, seat.workforce.abbey + 1), (
        "the plain Ordain leaves %d silver and %d in the Abbey"
        % (after.resources.silver, after.workforce.abbey))

    # ---- HIRED: one way to pay the fee, and it is the Bank's.
    hires = [step for step in turn_steps(state, config, hires_for_the_turn=True)
             if isinstance(step, BuildingActivationStep) and step.building_id == "infirmary"]
    assert [step.hire_payment for step in hires] == ["silver"], (
        "the Infirmary's fee can be met in %s" % [step.hire_payment for step in hires])
    hired = apply_turn_step(state, config, hires[0])
    held = hired.player_state(hired.active_player)
    assert (held.resources.wheat, held.resources.silver) == (0, 2), (
        "the fee left %d wheat and %d silver" % (held.resources.wheat, held.resources.silver))
    # ---- AND THE BANK IS SPENT. Two silver in hand and nothing to pay an Ordain with.
    assert ordinations(hired) == [], (
        "with the Bank spent on the fee the seat is still offered %s"
        % sorted({turn.ordination_steps for turn in ordinations(hired)}))
    assert any(isinstance(turn, FullTurnAction) for turn in legal_actions(hired, config)), (
        "the seat that hired the Infirmary has no turn left to take at all")


def test_the_kogge_and_cloisters_position_offers_the_sows_its_note_describes():
    """Falsified by a position whose note describes sows the engine no longer offers there.

    THE NOTE NAMES TWO BUILDINGS AND SAYS THEY WORK IN ONE SOW. So the turns on offer have to
    hold all four kinds: a plain sow, one only the Kogge carries, one only the Cloisters
    carries, and one that needs both -- a City spoke against the flow, and a tile stepped over
    on the way. A building edited off the board, or the acolytes moved out of the City, and
    the row would go on promising a pair that is not there.

    READ OFF THE TURNS' OWN NAMES, which is the one place the engine says what carried a sow.
    All four counts must be above nought, so a name spelled another way is a failure here and
    not a guard that stopped looking.

    Falsify: take either building off the seat's board; stand the acolytes on a duty tile.
    """
    import collections

    from pilgrim.io import scenarios
    from pilgrim.model.actions import FullTurnAction, action_id
    from pilgrim.rules.transition import legal_actions
    from tools.board_server import positions

    one = positions.the("kogge_and_cloisters")
    loaded = scenarios.load_scenario(one.path)
    state, config = loaded.state, loaded.config
    seat = state.player_state(state.active_player)
    assert seat.workforce.mancala[0] == 2 and sum(seat.workforce.mancala) == 2, (
        "the note says two acolytes in the City and the seat's stand at %s"
        % (seat.workforce.mancala,))

    carried: collections.Counter = collections.Counter()
    for turn in legal_actions(state, config):
        if not isinstance(turn, FullTurnAction):
            continue
        named = action_id(turn)
        kogge = ":sow_route_building:kogge:" in named
        cloisters = (":sow_route_building:cloisters:" in named
                     or ":secondary_building:cloisters:" in named)
        carried[kogge, cloisters] += 1
    for kogge, cloisters, said in ((False, False, "a plain sow"),
                                   (True, False, "a sow only the Kogge carries"),
                                   (False, True, "a sow only the Cloisters carries"),
                                   (True, True, "a sow that needs both")):
        assert carried[kogge, cloisters] > 0, (
            "the position offers no turn with %s: %s" % (said, dict(carried)))


def test_the_dormitory_inquisition_and_library_position_offers_what_its_note_describes():
    """Falsified by a position whose note describes moves the engine does not offer there.

    THE NOTE NAMES THREE BUILDINGS AND SAYS WHEN EACH ONE ASKS. So before the sow the Dormitory
    has to offer a return from each of the two tiles the note names and from nowhere else, and
    the Inquisition a move out of the City to every Duty tile; and after a turn the Library has
    to offer the eight tiles AND the Abbey, which is the answer that had no press.

    AND THE NOTE'S LAST SENTENCE IS A CLAIM TOO. A sow out of the City followed by a Tithe
    leaves nobody there to send, so those turns offer the Library nothing -- and every other
    turn offers all nine. Both halves are counted, so neither can go quiet.

    Falsify: take a building off the seat's board; empty the City; stand nobody on a tile.
    """
    from pilgrim.io import scenarios
    from pilgrim.model.actions import FullTurnAction, action_id
    from pilgrim.rules.transition import apply_action, legal_actions, turn_steps
    from tools.board_server import positions

    one = positions.the("dormitory_inquisition_library")
    loaded = scenarios.load_scenario(one.path)
    state, config = loaded.state, loaded.config
    seat = state.player_state(state.active_player)
    assert tuple(seat.workforce.mancala) == (2, 0, 1, 0, 0, 1, 0, 0, 0), (
        "the note says two in the City, one on Clerical and one on Give Alms, and the seat's "
        "stand at %s" % (seat.workforce.mancala,))

    def asked(position, building):
        return sorted(str(step.selected_position) for step in turn_steps(position, config)
                      if getattr(step, "building_id", None) == building)

    assert asked(state, "dormitory") == ["2", "5"], (
        "the Dormitory does not offer a return from Clerical and from Give Alms alone: %s"
        % (asked(state, "dormitory"),))
    assert asked(state, "inquisition") == [str(tile) for tile in range(1, 9)], (
        "the Inquisition does not offer every Duty tile: %s" % (asked(state, "inquisition"),))
    assert asked(state, "library") == [], (
        "the Library is offered before the turn it follows: %s" % (asked(state, "library"),))

    everywhere = [str(tile) for tile in range(1, 9)] + ["abbey"]
    sent, nobody = 0, 0
    for turn in legal_actions(state, config):
        if not isinstance(turn, FullTurnAction):
            continue
        landed = apply_action(state, turn, config).state
        mine = landed.player_state(state.active_player)
        # TWO THINGS TAKE THE QUESTION AWAY AND BOTH ARE READ OFF THE BOARD THE TURN LEAVES: an
        # empty City, and a Library given to the Alms table by the turn itself.
        emptied = mine.workforce.mancala[0] == 0
        given = "library" not in mine.player_board_slots.active_buildings
        after = asked(landed, "library")
        assert after == ([] if (emptied or given) else everywhere), (
            "after %s the Library offers %s" % (action_id(turn), after))
        sent, nobody = sent + (not (emptied or given)), nobody + emptied
    assert sent > 0 and nobody > 0, (
        "the position holds only one of the two kinds of turn its note describes: "
        "%d that leave somebody to send and %d that do not" % (sent, nobody))


def test_the_scriptorium_and_customs_house_position_stands_where_its_note_says():
    """Falsified by a position whose note describes a board the seat is not standing on.

    THE NOTE SAYS WHERE EVERYBODY STANDS AND WHAT A TAXATION THEN TAKES. One acolyte on each of
    four tiles, the other seat ahead on two of them and level on a third -- which is what makes
    the two buildings worth holding together: without them the seat is outnumbered where it
    wants to tax. And every Taxation on offer takes three resources, the most a Taxation can,
    because the Customs House hands over the majority on every tile the seat stands on.

    BOTH BUILDINGS HAVE TO BE THE SEAT'S TO USE, which is the engine's to say and is what the
    board reads to draw the dark robes and the ghosts at all.

    Falsify: take either building off the seat's board; move the seat off the Taxation tile;
    give the other seat fewer acolytes than the note says.
    """
    from pilgrim.io import scenarios
    from pilgrim.model.actions import FullTurnAction, action_id
    from pilgrim.model.enums import PlayerId
    from pilgrim.rules.transition import (
        a_customs_house_is_in_play,
        a_scriptorium_is_in_play,
        apply_action,
        legal_actions,
    )
    from tools.board_server import positions

    one = positions.the("scriptorium_and_customs_house")
    loaded = scenarios.load_scenario(one.path)
    state, config = loaded.state, loaded.config
    seat = state.active_player
    mine = tuple(state.player_vector(seat))
    produce, give_alms, allocation, taxation = 1, 5, 7, 8
    assert mine == (0, 1, 0, 0, 0, 1, 0, 1, 1), (
        "the note says one acolyte each on Produce, Give Alms, Allocation and Taxation, and "
        "the seat's stand at %s" % (mine,))
    theirs = [tuple(state.player_vector(PlayerId(index)))
              for index in range(state.player_count) if PlayerId(index) != seat]
    assert len(theirs) == 1, "the note speaks of one other seat and there are %d" % len(theirs)
    theirs = theirs[0]
    assert theirs[taxation] > mine[taxation] + 1, (
        "the other seat does not outnumber this one on Taxation even after a sow onto it: %s"
        % (theirs,))
    assert theirs[produce] > mine[produce] and theirs[give_alms] == mine[give_alms], (
        "the other seat is not ahead on Produce and level on Give Alms: %s" % (theirs,))
    assert theirs[allocation] == 0, theirs

    assert a_scriptorium_is_in_play(state, config), "the seat has no Scriptorium to count with"
    assert a_customs_house_is_in_play(state, config), "the seat has no Customs House to use"

    taken = set()
    before = state.player_state(seat).resources
    for turn in legal_actions(state, config):
        if not isinstance(turn, FullTurnAction) or ":action:taxation" not in action_id(turn):
            continue
        after = apply_action(state, turn, config).state.player_state(seat).resources
        taken.add((after.stone + after.silver + after.wheat)
                  - (before.stone + before.silver + before.wheat))
    assert taken == {3}, (
        "a Taxation here does not take three resources every way it can be taken: %s"
        % (sorted(taken),))


def test_a_position_that_shows_a_building_has_that_building_already_arrived(call):
    """Falsified by a board whose named building has not been dealt yet.

    OWNED IS NOT ACTIVE, AND THE WHOLE POINT OF THESE THREE ENTRIES IS ACTIVE. A building has
    a round it comes in on; until that round the stack draws it as still to come, and a player
    holding one that has not arrived is a position no game can be in. Reported in exactly
    those terms -- the board opened at round 1 with the Scriptorium arriving at round 13 --
    after a previous fix had restored the market and stopped there.

    THE FIXTURES CANNOT HELP WITH THIS. They put the building on a board at round 1 and empty
    the market, so there is no arrival round to be before or after. Giving them a market means
    giving them an arrival, and an arrival has to be in the past.

    AND NOTHING MAY ARRIVE BEFORE ROUND 2, which is the engine's own rule and the reason these
    positions stand at round 3 rather than at the round their fixture was written for.
    """
    from tools.board_server import positions

    asked = 0
    for one in positions.THE_POSITIONS:
        if one.shows is None:
            continue
        call("/start", {"position": one.key})
        _, state = call("/state.json")
        _, built = call("/buildings.json")
        standing = state["state"]["timing"]["round_number"]
        card = [one_card for one_card in built["buildings"]
                if one_card["id"] == one.shows]
        assert card, "%s shows %s and the stack has no card for it" % (one.key, one.shows)
        came = card[0].get("live_round")
        assert came is not None, (
            "%s shows %s and the stack does not say when it arrives, so it can never be "
            "drawn as built" % (one.key, one.shows))
        assert came <= standing, (
            "%s stands in round %d and its %s arrives in round %d -- the board draws it as a "
            "card still to come while a player already owns it, which is not a game"
            % (one.key, standing, one.shows, came))
        asked += 1
    assert asked >= 3, "only %d positions promise a building, so this holds almost nothing" % asked


SEASON_POSITIONS = (
    ("season_end", 1),
    ("season_two_end", 2),
    ("season_three_end", 3),
    ("season_four_end", 4),
)


@pytest.mark.parametrize("key,season", SEASON_POSITIONS)
def test_a_season_position_ends_the_season_it_is_named_after(call, key, season) -> None:
    """Falsified by a position that opens at the wrong season, or at none.

    THE NAME IS A CLAIM AND THIS IS WHERE IT IS KEPT. "Season 2 is about to end" is a promise
    about what one press does, and the guard above it only holds that the press is OFFERED --
    a position sitting at the wrong round lands on End Turn exactly as convincingly as one
    sitting at the right round. So this reads the season the board is in before the press.

    FOUR AND NOT THREE, WHICH IS THE RULE AND NOT A ROUND COUNT. A season ends when a round
    moves the ship onto a Pilgrimage Site, and the fourth is the ship arriving back at the
    site the game was set up on after the last round -- so the fourth season end is the end of
    the game, and these four are every season end a game has.
    """
    status, _ = call("/start", {"position": key})
    assert status == 200, "%s did not open: %s" % (key, status)
    _, state = call("/state.json")
    timing = state["state"]["timing"]
    assert timing["season_number"] == season, (
        "%s is named for season %d and the board opens in season %s"
        % (key, season, timing["season_number"])
    )
    assert timing["turn_in_round"] >= 1, (
        "%s opens before anybody has played this round, so End Turn is not the next press"
        % key
    )


def test_every_season_end_a_game_has_is_a_position_and_no_more_than_that() -> None:
    """Falsified by a fifth season position, and by one of the four quietly going away.

    THE GAME HAS FOUR SEASONS and the list says so exactly once. A fifth would be a position
    nobody can reach; a missing one is a season end with nowhere to look at it.
    """
    from tools.board_server import positions

    named = [one for one in positions.THE_POSITIONS if "is about to end" in one.title]
    assert [one.key for one in named] == [key for key, _ in SEASON_POSITIONS], (
        "the season positions are not the four this file knows about: %s"
        % [one.key for one in named]
    )
    assert [one.title for one in named] == [
        "Season %d is about to end" % season for _, season in SEASON_POSITIONS
    ], "a season position is not named for the season it opens in: %s" % [
        one.title for one in named
    ]


def test_the_board_is_handed_the_last_sequence_after_the_press_that_ends_the_game(call) -> None:
    """Falsified by the fourth season end running and the board being told nothing about it.

    THE SEQUENCE IS KEPT WHILE THE GAME IS STANDING IN ONE, and a finished game is standing in
    the last one. The keeping was asked by phase -- the two a round boundary pauses in -- and
    the ship coming home pauses in neither: nothing follows it, so the game stops in whatever
    phase it was already in. Every event of that season end was emitted and every one of them
    was dropped on the way to the panel.

    DRIVEN THROUGH THE SERVER BECAUSE THAT IS WHERE THE TWO HALVES MEET. The transcript keeps
    the events and the reading turns them into a panel; each half can be right while the pair
    hands the board an empty sequence, which is exactly what happened.
    """
    status, _ = call("/start", {"position": "season_four_end"})
    assert status == 200

    offered = [one["decision_id"] for one in _offered(call)]
    ending = [one for one in offered if one.startswith("end_turn")]
    assert ending, "the position does not offer the press that ends the game: %s" % offered
    call("/decide", {"kind": "action", "decision_id": ending[0]})

    _, reading = call("/round_end.json")
    assert reading["live"] is True, (
        "the game ended and the panel was told there was nothing to draw: %s" % reading
    )
    assert reading["kind"] == "game_end", reading["kind"]
    assert [step["name"] for step in reading["steps"]][-1] == "Game End", (
        "the last block of the game is not the game ending: %s"
        % [step["name"] for step in reading["steps"]]
    )
    assert reading["asking"] is None, "the end of a game is asking somebody something"
