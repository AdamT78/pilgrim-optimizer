"""What a sow moved, which is the difference between two positions and not a fact about one.

A GAME WATCHED BACK USED TO SHOW NO SOWING. In play the sow's animation IS the clicking -- a
tile pressed places one acolyte, sounds its cue and redraws -- so nothing had ever replayed one,
because in play nobody needed it. A review has nobody clicking: the engine applies the whole sow
as a single decision and the board drew the result with the travel missing, under a transport
button whose own words are "draw the sow and the round end as they happened". Reported from a
watched game.

THE ENGINE ALREADY SAID IT. These guards exist to keep that true: the sow has stated its source
and its route since the event was written, for the log line, and the projection reads that
rather than teaching the engine to say it twice. The risk being guarded is not that the data
goes missing -- it is that the one spelling of a route changes for the log's sake and silently
stops a drawing.
"""

from __future__ import annotations

import pathlib

import pytest

from pilgrim.io.board.moved import ACOLYTE, SOWS, sown_moves
from pilgrim.io.event_text import parse_route
from pilgrim.io.transcript import Session, Transcript
from pilgrim.model.enums import EventType

RECORDINGS = pathlib.Path(__file__).resolve().parents[1] / "recordings" / "played"


class _Event:
    """The two fields the projection reads, and nothing it does not."""

    def __init__(self, event_type, actor, details):
        self.event_type = event_type
        self.actor = actor
        self.details = details


def test_a_sow_is_one_movement_an_acolyte_all_from_the_tile_it_lifted_them_from():
    """Falsified by a sow drawn as one journey, or as journeys between its route's own tiles.

    A MANCALA SOW LIFTS THE WHOLE PILE AND PUTS ONE FIGURE DOWN PER TILE. Every acolyte starts
    where the pile was; none of them starts where the one before it landed. Drawn the second way
    the figures would chase each other round the ring instead of fanning out from one tile, which
    is the wrong picture of the only move this game makes every turn.
    """
    moves = sown_moves([_Event(EventType.SOWING, 1,
                               {"source": 7, "picked_up": 3, "route": "8->0->1"})])
    assert [m["from"] for m in moves] == [7, 7, 7], (
        "the acolytes do not all leave the tile the pile was lifted from: %s" % moves)
    assert [m["to"] for m in moves] == [8, 0, 1], (
        "the landings are not the route, in the route's order: %s" % moves)
    assert {m["what"] for m in moves} == {ACOLYTE}, moves
    assert {m["seat"] for m in moves} == {1}, (
        "a movement is attributed to a seat other than the actor's: %s" % moves)


def test_two_acolytes_landing_on_one_tile_are_two_movements():
    """Falsified by de-duplicating the route, which loses a figure that really moved."""
    moves = sown_moves([_Event(EventType.SOWING, 0,
                               {"source": 2, "picked_up": 3, "route": "3->3->4"})])
    assert len(moves) == 3, "a route that revisits a tile lost a movement: %s" % moves
    assert [m["to"] for m in moves] == [3, 3, 4], moves


def test_the_setup_sow_is_read_the_same_way_as_the_turn_s():
    """Falsified by a projection that knows only one of the two sows.

    THEY ARE THE SAME MOVE and they state themselves in the same two details. A player watching
    a game back from its beginning sees the setup sow first, so a projection that covered only
    the turn's would leave the opening of every recording still frozen.
    """
    assert set(SOWS) == {EventType.SOWING, EventType.SETUP_SOWING}, SOWS
    moves = sown_moves([_Event(EventType.SETUP_SOWING, 2,
                               {"source": 0, "picked_up": 2, "route": "5->6"})])
    assert [(m["from"], m["to"], m["seat"]) for m in moves] == [(0, 5, 2), (0, 6, 2)], moves


def test_an_event_that_is_not_a_sow_moves_nobody():
    """Falsified by a projection that reads any event carrying a source."""
    assert sown_moves([_Event(EventType.SETUP_SOW_COMPLETE, 0, {"source": 4, "route": "5"})]) == []
    assert sown_moves([]) == []
    assert sown_moves(None) == []


def test_a_sow_with_no_route_is_not_drawn_as_an_empty_gesture():
    """Falsified by emitting a movement with nowhere to go, which the board would try to walk."""
    assert sown_moves([_Event(EventType.SOWING, 0, {"source": 3, "route": ""})]) == []
    assert sown_moves([_Event(EventType.SOWING, 0, {"picked_up": 2, "route": "4->5"})]) == []


def test_the_route_is_read_back_through_the_parser_the_log_uses():
    """Falsified by a second parser of one spelling, which a log tidy-up would silently break.

    THE ROUTE IS STORED AS `5->6->7`, which is a spelling chosen for a line of text. Nothing
    stops that being tidied -- commas, or names instead of numbers -- and the day it is, a
    projection with its own split would quietly draw nothing while the log went on reading
    perfectly. So there is one parser, and this is the guard that says so.
    """
    assert parse_route("5->6->7") == (5, 6, 7)
    moves = sown_moves([_Event(EventType.SOWING, 0, {"source": 1, "route": "5->6->7"})])
    assert [m["to"] for m in moves] == list(parse_route("5->6->7"))


# ---------------------------------------------------------------- against a game that was played


def _recordings_on_disk():
    return [one for one in sorted(RECORDINGS.glob("*.jsonl")) if one.is_file()]


def _replayed(path):
    """Every decision of one recording, with what the projection said each of them moved.

    None WHEN THE RULES HAVE MOVED UNDER IT. A recording is a list of decisions and this
    checkout may no longer offer one of them -- the transport says as much on screen, "played
    under rules this checkout no longer has". That is a fact about the recording and not a
    failure of the projection, so such a file is passed over rather than failed on.
    """
    from tools.board_server import recording

    whole = Transcript.from_json(recording.as_transcript(recording.read(path)))
    session = Session(whole.truncated_to(0))
    out = []
    for taken in whole.decisions:
        try:
            session.decide(taken.kind, taken.decision_id, role=taken.role)
        except Exception:
            return None
        out.append((taken.decision_id, sown_moves(session.last_events())))
    return out


@pytest.mark.skipif(not _recordings_on_disk(), reason="no recording on disk to read")
def test_a_sow_in_a_real_recording_is_the_route_its_own_decision_names():
    """Falsified by a projection that is right about fixtures and wrong about played games.

    THE DECISION SAYS THE ROUTE TOO, in its id -- `turn:sow:7:8:...` and
    `setup_sow:sow:0:5->6->7->8->1`. That is an identifier and not a published fact, so nothing
    reads it in earnest; here it is exactly the independent witness this wants, because it was
    written by a different part of the engine than the event was. The two agreeing on a game
    somebody actually played is worth more than either agreeing with a fixture.

    AND IT KEEPS LOOKING UNTIL ONE REPLAYS. The first file on disk is sorted by name, not by
    whether this checkout can still play it -- and a guard that skipped on the first refusal
    would quietly check nothing for as long as one stale recording sorted first. It did exactly
    that when it was written.

    THEN IT READS ALL OF THEM, rather than stopping at the first that has a sow in it. Stopping
    was the second shape of the same mistake: the first file with a route in it held two
    decisions and ten acolytes, where the recordings on this disk hold fifty and two hundred
    between them. The floor below is what keeps that honest -- a day when most recordings have
    aged out should fail here rather than pass on whatever is left.
    """
    tried, checked, walked = 0, 0, 0
    for path in _recordings_on_disk():
        said = _replayed(path)
        if said is None:
            continue
        tried += 1
        for decision_id, moves in said:
            named = [piece for piece in str(decision_id).split(":") if "->" in piece]
            if not named:
                # A ONE-ACOLYTE SOW NAMES ITS LANDING WITHOUT AN ARROW, so the id cannot be read
                # as a route here. The arrowed ones are the witness; these are left to the
                # fixtures above, which cover a route of one.
                continue
            wanted = parse_route(named[0])
            assert [m["to"] for m in moves] == list(wanted), (
                "%s names the route %s and the projection drew %s"
                % (decision_id, wanted, [m["to"] for m in moves]))
            assert all(m["from"] == moves[0]["from"] for m in moves), (
                "%s fanned out from more than one tile: %s" % (decision_id, moves))
            checked += 1
            walked += len(moves)

    if not tried:
        pytest.skip("every recording on disk was played under rules this checkout has not")
    assert checked >= 20 and walked >= 80, (
        "only %d sowing decisions and %d acolytes were read across %d replayable recordings; "
        "this guard is measured against what the disk held when it was written (50 and 214) "
        "and has quietly thinned out" % (checked, walked, tried))
    assert walked >= checked, (checked, walked)
