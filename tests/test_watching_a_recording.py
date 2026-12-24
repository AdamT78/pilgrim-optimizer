"""A recording watched rather than played: step through it, and the game is the one that happened.

WATCHING IS NOT TAKING OVER. A review is read-only, because a decision sent into a recording
would be a new game sharing a prefix with the one being watched, and a board that allowed it
quietly would leave two games under one name. Starting a game is how you take over, and it says
so by being a different press.

AND THE STEP THAT IS APPLIED MUST EQUAL THE STEP THAT IS REPLAYED. The position is a cache of
the transcript, so going anywhere in a game is "play it again from the start" -- correct, and
also quadratic over a whole game watched a decision at a time. A step forward is the one move
the engine can make from where it already stands, so it is made that way; the guard below is
what says the shortcut and the long way reach the same board.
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


def _ask(base, path, body=None):
    request = urllib.request.Request(
        base + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as got:
        return json.load(got)


@pytest.fixture()
def served(tmp_path, monkeypatch):
    folder = tmp_path / "played"
    monkeypatch.setattr(recording, "PLAYED", folder)
    server = serve(0)
    base = "http://127.0.0.1:%d" % server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield base, folder
    server.shutdown()
    server.server_close()


def _play(base, turns=8, *, seed=808):
    _ask(base, "/start", {"player_count": 2, "seed": seed, "deterministic": True})
    taken = 0
    for _ in range(turns):
        offers = _ask(base, "/actions.json")["action"]
        if not offers:
            break
        _ask(base, "/decide", {"kind": "action", "decision_id": offers[0]["decision_id"]})
        taken += 1
    return taken


def _only(folder: pathlib.Path) -> str:
    files = sorted(path.name for path in folder.glob("*.jsonl"))
    assert files, "nothing was recorded to watch"
    return files[-1]


def test_a_recording_can_be_watched_from_the_beginning(served):
    """It opens at the start of the game, not at the end of it.

    Falsify: open at the position the recording ended on; lose how long the game is; offer a
    review of a file with no setup in it.
    """
    base, folder = served
    taken = _play(base)
    _ask(base, "/record", {"kind": "marked", "text": "look here"})
    name = _only(folder)

    said = _ask(base, "/review", {"name": name})
    assert said["watching"]["at"] == 0, (
        "the review opened at decision %d" % said["watching"]["at"])
    assert said["watching"]["of"] == taken, (
        "the review says the game is %d decisions and it was %d"
        % (said["watching"]["of"], taken))
    assert said["watching"]["name"] == name
    # ---- AND WHAT WAS MARKED COMES WITH IT, with the anchor that makes a mark worth having.
    marks = said["watching"]["marks"]
    assert len(marks) == 1 and marks[0]["text"] == "look here", "the marks are %s" % marks
    assert marks[0]["after"] == taken, (
        "the mark is anchored at %r and was made after %d decisions"
        % (marks[0]["after"], taken))


def test_stepping_through_reaches_the_game_that_was_played(served):
    """One decision at a time, to the end, and the board is the board the game ended on.

    Falsify: skip a decision; stop one short; step past the end into a game that is not there.
    """
    base, folder = served
    taken = _play(base)
    was = _ask(base, "/state.json")["state"]
    name = _only(folder)

    _ask(base, "/review", {"name": name})
    for step in range(taken):
        said = _ask(base, "/seek", {"by": 1})
        assert said["watching"]["at"] == step + 1, (
            "stepping from %d reached %d" % (step, said["watching"]["at"]))
    assert _ask(base, "/state.json")["state"] == was, (
        "stepping to the end reached a different board from the one the game ended on")
    # ---- AND THE END IS THE END. A step past it stays, rather than refusing or running on.
    said = _ask(base, "/seek", {"by": 1})
    assert said["watching"]["at"] == taken, (
        "a step past the end reached %d of %d" % (said["watching"]["at"], taken))


def test_the_applied_step_and_the_replayed_one_reach_the_same_board(served):
    """The shortcut that keeps watching a whole game from being quadratic.

    A STEP FORWARD IS APPLIED FROM WHERE THE ENGINE ALREADY STANDS; anything else is replayed
    from the beginning. Those are two different routes to one position, and nothing but a guard
    says they agree -- which is exactly the kind of pair this repository has been bitten by.

    Falsify: apply a step that the replay would not have taken; let the applied route drift from
    the replayed one; seek backwards without rebuilding.
    """
    base, folder = served
    taken = _play(base)
    name = _only(folder)

    _ask(base, "/review", {"name": name})
    walked = []
    for step in range(taken):
        said = _ask(base, "/seek", {"by": 1})
        # AND THE CURSOR REALLY MOVED, which is the half that keeps this from agreeing with
        # itself: two routes that both stand still are two routes that reach the same board.
        assert said["watching"]["at"] == step + 1, (
            "a step from %d reported %d" % (step, said["watching"]["at"]))
        walked.append(_ask(base, "/state.json")["state"])
    assert json.dumps(walked[0]) != json.dumps(walked[-1]), (
        "the board did not change across a whole game, so nothing here is being compared")

    sought = []
    for n in range(1, taken + 1):
        # STRAIGHT TO IT FROM WHEREVER, which is the replayed route: a seek of more than one is
        # a rebuild, and going back to 0 first makes every one of these a rebuild.
        back = _ask(base, "/seek", {"to": 0})
        assert back["watching"]["at"] == 0, (
            "a seek back to the beginning reported %d" % back["watching"]["at"])
        said = _ask(base, "/seek", {"to": n})
        assert said["watching"]["at"] == n, (
            "a seek to %d reported %d" % (n, said["watching"]["at"]))
        sought.append(_ask(base, "/state.json")["state"])

    for n, (one, other) in enumerate(zip(walked, sought), start=1):
        assert json.dumps(one, sort_keys=True) == json.dumps(other, sort_keys=True), (
            "at decision %d the applied step and the replayed one are different boards" % n)


def test_a_review_cannot_be_played(served):
    """Read-only, because a decision sent into a recording would be a second game under one name.

    IT USED TO TAKE A DECISION OFF /actions.json AND HAVE IT REFUSED, which proved the refusal
    and quietly recorded that the offers were there to take. They should never have been: the
    board draws what it is offered, so a hundred and seventy-four turns on a watched position
    is a board that lights its tiles and lets a viewer sow over somebody else's finished game.
    The offers are gone now and the premise went with them -- this said so itself, which is why
    it is rewritten here rather than relaxed.

    THE DECISION IS THE RECORDING'S OWN NEXT ONE, which is stronger than anything the offers
    could have given. It is the one decision certain to be legal in this position -- the game
    being watched took it from here -- so a refusal cannot be explained away as the decision
    having been a bad one.

    Falsify: offer the turns again; accept the recording's own next decision; let the refused
    decision move the cursor; refuse without saying why.
    """
    base, folder = served
    _play(base, 3)
    name = _only(folder)
    _ask(base, "/review", {"name": name})
    _ask(base, "/seek", {"by": 2})

    # ---- NOTHING IS ON OFFER, which is the half the board reads.
    offered = _ask(base, "/actions.json")
    assert offered["action"] == [], (
        "a position being watched offers %d turns to take" % len(offered["action"]))
    assert offered["turn_step"] == [], offered["turn_step"]

    # ---- AND THE ONE DECISION THAT IS CERTAINLY LEGAL HERE IS REFUSED ANYWAY.
    whole = json.loads((folder / name).read_text(encoding="utf-8").splitlines()[3])
    assert whole.get("line") == "decision", whole
    with pytest.raises(urllib.error.HTTPError) as refused:
        _ask(base, "/decide", {"kind": whole["kind"], "decision_id": whole["decision_id"]})
    assert refused.value.code == 400
    assert "watched" in json.load(refused.value)["error"], "the refusal does not say why"
    assert _ask(base, "/review.json")["at"] == 2, "the refused decision moved the watching"


def test_starting_a_game_ends_the_watching(served):
    """Taking over is a different press, and it leaves the review behind.

    Falsify: keep the review open under a new game; let a game be recorded into the watched
    recording's file.
    """
    base, folder = served
    _play(base, 3)
    name = _only(folder)
    _ask(base, "/review", {"name": name})
    before = sorted(path.name for path in folder.glob("*.jsonl"))

    # ---- WATCHING IS NOT RECORDED, because a review is not a game.
    assert sorted(path.name for path in folder.glob("*.jsonl")) == before, (
        "opening a review wrote a recording of somebody watching")

    _ask(base, "/start", {"player_count": 2, "seed": 2, "deterministic": True})
    with pytest.raises(urllib.error.HTTPError) as gone:
        _ask(base, "/review.json")
    assert gone.value.code == 409, "the review survived a game being started"
    assert len(list(folder.glob("*.jsonl"))) == len(before) + 1, (
        "the game that took over was not recorded")


def test_a_recording_is_named_by_its_file_and_nothing_else(served):
    """A name with a path in it is refused, and so is one that is not there.

    Falsify: take a name with a separator in it; take one that does not end in .jsonl; answer a
    missing file with something other than a refusal.
    """
    base, folder = served
    # A REAL RECORDING, OUTSIDE THE FOLDER. Without a file there for the name to reach, a
    # traversal and a typo are the same refusal and this guard would hold whether or not the
    # name was ever checked.
    _play(base, 2)
    folder.mkdir(parents=True, exist_ok=True)
    outside = folder.parent / "outside.jsonl"
    outside.write_text((folder / _only(folder)).read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(urllib.error.HTTPError) as traversed:
        _ask(base, "/review", {"name": "../outside.jsonl"})
    assert traversed.value.code == 400, "a name reaching outside the folder was taken"
    assert "named by its file" in json.load(traversed.value)["error"], (
        "a traversal was refused for the wrong reason, so the name was not checked")

    for bad in ("sub/dir.jsonl", "notarecording.txt", ""):
        with pytest.raises(urllib.error.HTTPError) as refused:
            _ask(base, "/review", {"name": bad})
        assert refused.value.code == 400, (
            "%r was answered %d" % (bad, refused.value.code))
    with pytest.raises(urllib.error.HTTPError) as missing:
        _ask(base, "/review", {"name": "2026-01-01_000000_2p_seed1.jsonl"})
    assert missing.value.code == 400


def test_the_recordings_on_disk_can_be_listed(served):
    """So something can offer a choice without reading every file itself.

    Falsify: list nothing; lose the count of decisions or of marks; list in no order.
    """
    base, folder = served
    _play(base, 3)
    _ask(base, "/record", {"kind": "marked", "text": "one"})
    _play(base, 2, seed=99)

    said = _ask(base, "/recordings.json")["recordings"]
    assert len(said) == 2, "the server lists %d recordings" % len(said)
    assert [one["name"] for one in said] == sorted(one["name"] for one in said), (
        "the recordings are not listed in the order they were played")
    assert said[0]["marks"] == 1 and said[1]["marks"] == 0, (
        "the marks are counted as %s" % [one["marks"] for one in said])
    assert said[0]["decisions"] == 3 and said[1]["decisions"] == 2, (
        "the decisions are counted as %s" % [one["decisions"] for one in said])
