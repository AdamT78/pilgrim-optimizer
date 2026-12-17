"""Every served game is written down as it is played, and the file is the save.

WHY THIS IS NOT A LOG. The transcript -- a setup and the decisions taken from it -- is already
the truth of a game: the position the board draws is a cache rebuilt from it, which is why
taking a turn back is a truncation and a replay. What it had never been is written to disk. So
this is not a record kept beside the game; it is the game, kept.

AND THE ONE RULE IT HAS IS THAT IT CHANGES NOTHING. A full disk, an unwritable folder, a path
that is not one -- none of them is a reason a player cannot take their turn. The guard below
plays the same game twice, once recorded and once not, and compares what the engine was left
holding.
"""

from __future__ import annotations

import json
import pathlib
import threading
import urllib.error
import urllib.request

import pytest

from tools.board_server import recording
from tools.board_server.server import serve


def _ask(base: str, path: str, body=None):
    request = urllib.request.Request(
        base + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as got:
        return json.load(got)


class _Served:
    """A server on a port of its own, playing into a folder of its own."""

    def __init__(self, folder: pathlib.Path, monkeypatch) -> None:
        monkeypatch.setattr(recording, "PLAYED", folder)
        self.server = serve(0)
        self.base = "http://127.0.0.1:%d" % self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def ask(self, path, body=None):
        return _ask(self.base, path, body)

    def play(self, turns: int) -> int:
        taken = 0
        for _ in range(turns):
            offers = self.ask("/actions.json")["action"]
            if not offers:
                break
            self.ask("/decide", {"kind": "action", "decision_id": offers[0]["decision_id"]})
            taken += 1
        return taken

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture()
def served(tmp_path, monkeypatch):
    made = _Served(tmp_path / "played", monkeypatch)
    yield made
    made.close()


def test_a_served_game_writes_itself_down_and_says_what_it_was_played_under(served, tmp_path):
    """The file, its name, and the stamp that makes it replayable by somebody who was not there.

    THE NAME CARRIES WHAT REGENERATES THE GAME. Date first so a folder sorts into the order it
    was played; the seats and the seed after it, because those two rebuild the setup -- a
    filename says whether a game can be made again from scratch or only replayed from its list.

    AND THE STAMP IS THE HALF THAT IS EASY TO FORGET. A recording is replayed days and merges
    later. Without the commit it was made against and a digest of the configs the engine read,
    replaying it after a rule has moved quietly produces a DIFFERENT game, and the reader chases
    a fault nobody caused.

    Falsify: write no file; name it without the seed; drop the stamp; leave the scenario out, so
    the file can only be read on the machine that wrote it.
    """
    served.ask("/start", {"player_count": 2, "seed": 4242, "deterministic": True})
    served.play(4)

    files = sorted((tmp_path / "played").glob("*.jsonl"))
    assert len(files) == 1, "a played game left %d recordings" % len(files)
    name = files[0].name
    assert "2p" in name and "seed4242" in name, (
        "the name does not say what would regenerate the game: %r" % name)
    assert name[:4].isdigit() and name[4] == "-", (
        "the name does not start with the date, so a folder of them will not sort: %r" % name)

    said = recording.read(files[0])
    setup = said["setup"]
    assert setup, "the recording has no setup line, so nothing can be replayed from it"
    assert setup["format"] == recording.FORMAT, "the file does not say what shape it is"
    assert setup["player_count"] == 2 and setup["seed"] == 4242
    assert setup["scenario"], (
        "the setup carries no scenario, so this file can only be read where it was written")
    assert setup["rules"]["configs"], "the recording does not say which rules it was played under"
    # ---- AND EVERY DECISION, IN THE ORDER IT WAS TAKEN, with who took it.
    assert len(said["decisions"]) == 4, (
        "four turns were taken and %d were written down" % len(said["decisions"]))
    assert [line["n"] for line in said["decisions"]] == [0, 1, 2, 3], (
        "the decisions are not numbered in the order they were taken: %s"
        % [line["n"] for line in said["decisions"]])
    for line in said["decisions"]:
        assert line["seat"] and line["role"], "a decision does not say who took it: %s" % line
        assert isinstance(line["ms"], int), "a decision has no clock on it: %s" % line


def test_the_recording_is_the_save_file(served, tmp_path):
    """A recording read back and handed to /start is the same game.

    THE FILE IS BOTH, which is why there is one of them. The decisions are the transcript, in the
    order they were taken, so the save is recoverable by keeping the setup and the decisions and
    skipping everything else -- including kinds of line that do not exist yet.

    Falsify: write the decisions in another order; drop the fields; make the save a second file
    that can disagree with this one.
    """
    served.ask("/start", {"player_count": 2, "seed": 99, "deterministic": True})
    served.play(5)
    was = served.ask("/state.json")["state"]

    path = sorted((tmp_path / "played").glob("*.jsonl"))[0]
    again = recording.as_transcript(recording.read(path))
    served.ask("/start", {"transcript": again})
    now = served.ask("/state.json")["state"]

    assert now["phase"] == was["phase"], (
        "replaying the recording reached phase %r and the game it recorded was at %r"
        % (now["phase"], was["phase"]))
    assert json.dumps(now, sort_keys=True) == json.dumps(was, sort_keys=True), (
        "the position replayed from the recording is not the position it was taken from")


def test_a_turn_taken_back_is_readable_as_taken_back():
    """The file is appended to and never rewritten, so a restart is a line and not an erasure.

    A READER THAT IGNORED IT WOULD REPLAY A TURN THE PLAYER TOOK BACK -- the one way a recording
    could lie about a game it wrote down faithfully. The decisions stay in the file; the event
    after them says how many were kept.

    Falsify: drop the event; apply it to the wrong decisions; honour a count that is not one.
    """
    def line(n):
        return {"line": "decision", "n": n, "kind": "action", "decision_id": "d%d" % n,
                "seat": "player_one", "role": "human", "fields": {}}

    said = {"setup": {"player_count": 2, "seed": 1, "scenario": {"x": 1}},
            "lines": [line(0), line(1), line(2),
                      {"line": "event", "kind": "turn_taken_back", "kept": 1},
                      line(1)]}
    kept = recording.as_transcript(said)["decisions"]
    assert [one["decision_id"] for one in kept] == ["d0", "d1"], (
        "a taken-back turn was replayed anyway: %s" % [one["decision_id"] for one in kept])

    # ---- AND A COUNT THAT MAKES NO SENSE IS IGNORED. Negative rather than too large, because
    # too large is a slice that does nothing and would pass whatever this guarded.
    said["lines"] = [line(0), line(1), {"line": "event", "kind": "turn_taken_back", "kept": -1}]
    assert len(recording.as_transcript(said)["decisions"]) == 2, (
        "a negative count took a decision back that was never taken back")
    said["lines"] = [line(0), {"line": "event", "kind": "turn_taken_back", "kept": "most"}]
    assert len(recording.as_transcript(said)["decisions"]) == 1, (
        "a count that is not a number was honoured anyway")


def test_recording_changes_nothing_about_the_game(tmp_path, monkeypatch):
    """The same game, played twice, with the recorder on and then off.

    THIS IS THE ONE WAY THE FEATURE COULD COST SOMETHING REAL. Everything else it does is write
    to a file nobody is waiting on; what must never happen is a game that goes differently
    because somebody was watching it.

    Falsify: let the recorder touch the session; raise out of a write; record before the engine
    has taken the decision rather than after.
    """
    def played(folder, how_many):
        monkeypatch.setattr(recording, "PLAYED", folder)
        made = _Served(folder, monkeypatch)
        try:
            made.ask("/start", {"player_count": 2, "seed": 7, "deterministic": True})
            made.play(how_many)
            return (made.ask("/transcript.json"), made.ask("/state.json")["state"])
        finally:
            made.close()

    with_it = played(tmp_path / "on", 6)
    # THE RECORDER OFF IS A FOLDER IT CANNOT WRITE TO, which is the honest way to turn it off:
    # the same code runs and every line is dropped.
    (tmp_path / "off").write_text("not a folder", encoding="utf-8")
    without = played(tmp_path / "off", 6)

    assert json.dumps(with_it[0], sort_keys=True) == json.dumps(without[0], sort_keys=True), (
        "the game recorded is not the game that would have been played")
    assert json.dumps(with_it[1], sort_keys=True) == json.dumps(without[1], sort_keys=True), (
        "the position differs between a recorded game and an unrecorded one")
    assert not (tmp_path / "off").is_dir(), "the unwritable folder was written to after all"


def test_a_recorder_that_cannot_write_stops_and_says_why(tmp_path, monkeypatch):
    """A disk that is full is not a reason a player cannot take their turn.

    Falsify: raise from the pen; go on trying after a failure; stop recording and say nothing.
    """
    (tmp_path / "wall").write_text("not a folder", encoding="utf-8")
    made = recording.Recording.begin(_Setup(), folder=tmp_path / "wall")
    assert made.path is None, "a recording was opened inside a file"
    assert made.trouble and "wall" in made.trouble, (
        "the recorder does not say why it is not recording: %r" % made.trouble)
    # ---- AND IT GOES ON BEING A RECORDER, so nothing upstream needs a test before every line.
    made.decision(0, _Decision())
    made.event("anything", said="at all")

    # ---- AND A PEN THAT FAILS AFTER THE FILE IS OPEN IS THE CASE THAT MATTERS. Opening is done
    # once, where a failure is easy to see; writing happens on every decision, and that is where
    # a full disk actually arrives -- in the middle of somebody's turn.
    good = recording.Recording.begin(_Setup(), folder=tmp_path / "fine")
    assert good.path is not None, "a recording could not be opened in a folder that is writable"
    opened = good.path
    opened.unlink()
    opened.mkdir()
    good.decision(0, _Decision())
    assert good.path is None, "the recorder went on writing after the pen failed"
    assert good.trouble and "stopped" in good.trouble, (
        "a recording that stopped does not say so: %r" % good.trouble)
    good.decision(1, _Decision())


class _Setup:
    player_count = 2
    seed = 5
    deterministic = False
    scenario: dict = {}


class _Decision:
    kind = "action"
    decision_id = "x"
    seat = "player_one"
    role = "human"
    fields: dict = {}


def test_the_oldest_recordings_go_and_a_renamed_one_stays(tmp_path):
    """Always on means they accumulate, so the folder keeps the most recent and drops the rest.

    AND ONLY WHAT THIS MODULE WROTE. Renaming a recording is how you keep it: a name that is not
    one the recorder could have written is never a candidate, so a game worth keeping survives
    any number of games after it.

    Falsify: prune by age rather than by name; take the newest; delete a file somebody renamed.
    """
    folder = tmp_path / "played"
    folder.mkdir()
    # NAMES THAT SORT STRICTLY, so which ones went can be asserted rather than how many.
    made = [folder / ("2026-%02d-%02d_120000_2p_seed%d.jsonl"
                      % (1 + n // 28, 1 + n % 28, n))
            for n in range(recording.KEEP + 3)]
    for path in made:
        path.write_text("{}\n", encoding="utf-8")
    # AND A NAME THAT MATCHES THE GLOB WITHOUT BEING ONE OF OURS, which is the whole of what
    # keeping a recording means: rename it. A test whose kept file did not match the glob would
    # pass with the name check deleted.
    kept_by_hand = folder / "the-chapel-game_seed1234.jsonl"
    kept_by_hand.write_text("{}\n", encoding="utf-8")

    gone = recording._prune(folder)
    left = sorted(path.name for path in folder.glob("*") if path.is_file())
    assert [path.name for path in gone] == [path.name for path in made[:3]], (
        "pruning removed %s and should have removed the three oldest"
        % [path.name for path in gone])
    assert made[-1].name in left, "pruning took the newest recording"
    assert kept_by_hand.name in left, "a recording renamed to keep it was deleted"
    assert len([name for name in left if name != kept_by_hand.name]) == recording.KEEP, (
        "the folder kept %s" % left)


def test_a_line_the_reader_does_not_know_is_skipped(tmp_path):
    """Including the half-written one a process that died mid-write leaves behind.

    THAT IS THE PRICE OF NOT CLOSING THE FILE, and it is the right price: a crash costs the last
    line rather than the game. A kind nobody has written a reader for yet is skipped by the same
    rule, which is what lets a line be added without every reader being changed.

    Falsify: raise on a torn line; stop reading at one; drop the lines after it.
    """
    path = tmp_path / "torn.jsonl"
    path.write_text(
        json.dumps({"line": "setup", "format": 1, "player_count": 2, "seed": 3,
                    "scenario": {"a": 1}}) + "\n"
        + json.dumps({"line": "decision", "n": 0, "kind": "action", "decision_id": "d0",
                      "seat": "player_one", "role": "human", "fields": {}}) + "\n"
        + json.dumps({"line": "something_from_the_future", "n": 1}) + "\n"
        # TORN IN THE MIDDLE AND NOT AT THE END. A half-written last line is what a crash
        # leaves, and it is also the one position where skipping a line and stopping at it are
        # the same thing -- so the guard would hold whether or not the reader went on.
        + '{"line": "decision", "n": 1, "decis' + "\n"
        + json.dumps({"line": "decision", "n": 2, "kind": "action", "decision_id": "d1",
                      "seat": "player_two", "role": "human", "fields": {}}) + "\n"
        + '{"line": "decision", "n": 3, "half',
        encoding="utf-8")

    said = recording.read(path)
    assert said["torn"] == 2, "half-written lines were read as %d torn lines" % said["torn"]
    assert len(said["decisions"]) == 2, (
        "reading stopped at the line it did not understand: %d decisions" % len(said["decisions"]))
    assert said["setup"]["seed"] == 3, "the setup was lost"


def test_the_board_reports_what_it_did_and_the_server_anchors_it(served, tmp_path):
    """A line from the board, into the game's own recording, pinned to where the game stood.

    THE HALF A TRANSCRIPT CANNOT HOLD. It says what the engine was told; it has no idea what was
    pressed, what the board was showing, or what the board believed it was sending. Every fault
    worth chasing lately has lived in the gap between those two, and a recording made only of
    decisions is one side of that gap.

    AND THE ANCHOR IS THE SERVER'S TO PUT ON. "Between decision 13 and 14" is what makes a board
    event readable beside the game, and the page would have to keep a count of its own to send
    it -- a second opinion about something the server already knows.

    Falsify: take a line with no kind; drop the anchor; let a report change the position.
    """
    served.ask("/start", {"player_count": 2, "seed": 11, "deterministic": True})
    served.play(2)
    was = served.ask("/state.json")["state"]

    said = served.ask("/record", {"kind": "pressed", "control": "hire", "building": "chapel"})
    assert said["recorded"] is True, "the board's line was not written: %s" % said
    served.ask("/record", {"kind": "marked", "text": "the Chapel did not take"})

    assert served.ask("/state.json")["state"] == was, (
        "reporting what the board did moved the game")

    path = sorted((tmp_path / "played").glob("*.jsonl"))[0]
    events = recording.read(path)["events"]
    assert [one["kind"] for one in events] == ["pressed", "marked"], (
        "the board's lines are %s" % [one["kind"] for one in events])
    for one in events:
        assert one["after"] == 2, (
            "a board event is anchored at %r and the game had taken 2 decisions" % one["after"])
        assert isinstance(one["ms"], int), "a board event has no clock on it: %s" % one
    assert events[0]["building"] == "chapel", "the line lost what it was about: %s" % events[0]


def test_a_line_with_no_kind_is_refused(served):
    """A kind is what a program finds a line by, and a line nobody can find is one nobody reads.

    Falsify: accept a line with no kind; accept an empty one; raise instead of refusing.
    """
    served.ask("/start", {"player_count": 2, "seed": 12, "deterministic": True})
    for body in ({}, {"kind": ""}, {"kind": "   ", "text": "something"}):
        with pytest.raises(urllib.error.HTTPError) as refused:
            served.ask("/record", body)
        assert refused.value.code == 400, (
            "a line with no kind was answered %d" % refused.value.code)


def test_a_recording_stops_rather_than_filling_a_disk(tmp_path):
    """The board's reports are a stream the server does not control.

    A PAGE IN A LOOP WOULD OTHERWISE FILL A DISK QUIETLY. The cap is far above a long game -- a
    twenty-six round four-player game is a few thousand lines -- so reaching it means something
    is wrong, which is why it stops and says so rather than rolling the file over and hiding it.

    Falsify: count no lines; roll over silently; stop without saying why.
    """
    made = recording.Recording.begin(_Setup(), folder=tmp_path / "capped")
    assert made.path is not None
    made.lines = recording.MOST - 1
    made.event("one_more")
    assert made.path is not None, "the recorder stopped a line early"
    made.event("over_the_edge")
    assert made.path is None, "the recorder went on past the cap"
    assert made.trouble and str(recording.MOST) in made.trouble, (
        "a recording that stopped at the cap does not say so: %r" % made.trouble)
