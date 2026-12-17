"""Every served game, written down as it is played.

ONE FILE PER GAME, AND IT IS BOTH THE SAVE AND THE REPORT. The transcript -- a setup and the
decisions taken from it -- is already the truth of a game; the position the board draws is a
cache rebuilt from it. What it has never been is written to disk: it lives in memory and is
served on request, so a game that went wrong is gone the moment the process is. This writes it
down, a line at a time, as it happens.

JSON LINES, BECAUSE THE FILE IS APPENDED TO AND NOT REWRITTEN. A crash costs the last line rather
than the game, `tail` is a reader, and a line can be added for something nobody has thought of
yet without the file's shape changing: every line says what KIND of line it is, and a reader that
does not know a kind skips it. The transcript is recoverable by keeping the setup and the
decisions, which is what makes this a save file as well as a record.

AND IT IS STAMPED WITH THE RULES IT WAS PLAYED UNDER. A recording is replayed days and merges
later, by somebody who was not there. Without the commit it was made against and a digest of the
configs the engine read, replaying it after a rule has changed quietly produces a DIFFERENT game
and the reader chases a fault nobody caused. The stamp does not stop that; it lets a reader say
so.

NOTHING HERE MAY CHANGE WHAT THE GAME DOES. That is the one rule this file has. A disk that is
full, a folder that cannot be written, a path that is suddenly a symlink to nowhere -- none of
them is a reason a player cannot take their turn, so every write is guarded and a recorder that
fails once stops recording and says why, rather than raising into the turn that triggered it.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import subprocess
from typing import Any

#: The shape of a file, so a reader written later can tell what it is holding. Bumped when a
#: line's meaning changes, never when a line is added: unknown kinds are skipped by design.
FORMAT = 1

ROOT = pathlib.Path(__file__).resolve().parents[2]
#: Where a game played at the board goes, and where a generated one goes. Two folders rather
#: than one because they are read for different reasons and kept for different lengths: yours
#: are a handful you may want for weeks, a generated batch is written and cleared together.
PLAYED = ROOT / "recordings" / "played"
GENERATED = ROOT / "recordings" / "generated"
#: The most lines one recording will hold. A board reporting what it does is a stream the server
#: does not control, and a page in a loop would otherwise fill a disk quietly. Far above a long
#: game -- a twenty-six round four-player game is a few thousand lines -- so reaching it means
#: something is wrong, which is why it stops and says so rather than rolling over.
MOST = 50000
#: How many of the generated names to keep in a folder. Only files matching the name this
#: module writes are ever removed, so anything renamed to keep it is kept.
KEEP = 50
_NAME = "%s_%dp_seed%d.jsonl"


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _stamped_name(at: datetime.datetime, player_count: int, seed: int) -> str:
    """`2026-12-17_143207_4p_seed1234.jsonl`.

    THE DATE FIRST, so a folder of them sorts into the order they were played. The seed and the
    player count after it, because those two regenerate the setup: a filename says whether a game
    can be rebuilt from scratch or only replayed from its decisions. Seconds and not minutes --
    two games inside one minute is a normal afternoon of testing.
    """
    return _NAME % (at.strftime("%Y-%m-%d_%H%M%S"), int(player_count), int(seed))


def _commit() -> str | None:
    """The checkout this was played on, or nothing if it is not one."""
    try:
        said = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):            # pragma: no cover -- no git here
        return None
    out = said.stdout.strip()
    return out or None


def _configs_digest() -> str | None:
    """One digest over the rules the engine reads, so a replay can say they have moved.

    THE FILES AND NOT THE FOLDER'S LISTING. A config added, removed or edited all change this;
    a file merely touched does not, because the bytes are what the engine reads.
    """
    folder = ROOT / "configs"
    if not folder.is_dir():
        return None
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*.json")):
        if not path.is_file():
            continue
        digest.update(str(path.relative_to(folder)).encode("utf-8"))
        digest.update(path.read_bytes())
    return "sha256:" + digest.hexdigest()


class Recording:
    """One game's file, appended to a line at a time.

    A RECORDER THAT CANNOT WRITE IS STILL A RECORDER. `trouble` says what went wrong and every
    later line is dropped; the caller has nothing to test for, because the alternative is a test
    before every write and one of them missing.
    """

    def __init__(self, path: pathlib.Path | None, *, trouble: str | None = None) -> None:
        self.path = path
        self.trouble = trouble
        self.lines = 0
        self._began = _now()

    # ---------------------------------------------------------------- opening

    @classmethod
    def off(cls, why: str = "recording is off") -> Recording:
        """A recorder that writes nothing, so the caller holds one object either way."""
        return cls(None, trouble=why)

    @classmethod
    def begin(cls, setup, *, folder: pathlib.Path | None = None,
              resumed: bool = False) -> Recording:
        # THE FOLDER IS LOOKED UP AND NOT DEFAULTED TO. A module constant written as a default
        # argument is read once, when the file is imported, so nothing can point this somewhere
        # else afterwards -- which a test must, and which anybody running two boards at once
        # would want to.
        folder = PLAYED if folder is None else folder
        at = _now()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / _stamped_name(at, setup.player_count, setup.seed)
            made = cls(path)
            made._began = at
            made._write({
                "line": "setup",
                "format": FORMAT,
                "at": at.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "player_count": int(setup.player_count),
                "seed": int(setup.seed),
                "deterministic": bool(setup.deterministic),
                # AND WHETHER THIS GAME STARTED FROM ANOTHER ONE'S RECORD, because a resumed
                # game shares a prefix with a game that already has a file of its own and a
                # reader comparing two files should not have to work that out.
                "resumed": bool(resumed),
                "rules": {"commit": _commit(), "configs": _configs_digest()},
                # THE WHOLE SCENARIO, so the file is self-contained. Somebody sent this to
                # somebody else to be replayed; a setup that named a file on the sender's disk
                # would be a recording only the sender can read.
                "scenario": dict(setup.scenario),
            })
            _prune(folder)
            return made
        except OSError as bad:
            return cls.off("could not start a recording in %s: %s" % (folder, bad))

    # ---------------------------------------------------------------- writing

    def decision(self, index: int, decision) -> None:
        """One thing somebody chose, in the order it was chosen."""
        self._write({
            "line": "decision",
            "n": int(index),
            "ms": self._ms(),
            "kind": decision.kind,
            "decision_id": decision.decision_id,
            "seat": decision.seat,
            "role": decision.role,
            "fields": decision.fields,
        })

    def event(self, kind: str, **said: Any) -> None:
        """Anything else worth a line: what the board did, and what somebody marked.

        NAMED AND NOT WORDED. These files are read by a program as often as by a person -- five
        hundred generated games are mined, not opened -- so the kind is the signal and any
        sentence beside it is context for whoever reads the one file by hand.
        """
        self._write(dict(said, line="event", kind=str(kind), ms=self._ms()))

    # ---------------------------------------------------------------- the pen

    def _ms(self) -> int:
        return int((_now() - self._began).total_seconds() * 1000)

    def _write(self, line: dict) -> None:
        if self.path is None:
            return
        if self.lines >= MOST:
            self.path = None
            self.trouble = "recording stopped at %d lines, which is more than a game has" % MOST
            return
        try:
            with self.path.open("a", encoding="utf-8") as pen:
                pen.write(json.dumps(line, sort_keys=True, separators=(",", ":")) + "\n")
            self.lines += 1
        except (OSError, TypeError, ValueError) as bad:
            # ONE FAILURE ENDS THE RECORDING AND NOTHING ELSE. A turn is not refused because a
            # disk is full, and a file half written is still a file worth having up to the line
            # that failed.
            self.path = None
            self.trouble = "recording stopped: %s" % bad


def _prune(folder: pathlib.Path, keep: int | None = None) -> list:
    """The oldest generated names, removed once there are more than `keep` of them.

    ONLY WHAT THIS MODULE WROTE. A file renamed to keep it no longer matches the name and is
    never a candidate, which is the whole of how a recording is kept: rename it.
    """
    keep = KEEP if keep is None else keep
    try:
        mine = sorted(path for path in folder.glob("*_seed*.jsonl")
                      if path.is_file() and _looks_generated(path.name))
    except OSError:                                          # pragma: no cover -- gone already
        return []
    gone = []
    for path in mine[:max(0, len(mine) - keep)]:
        try:
            path.unlink()
            gone.append(path)
        except OSError:                                      # pragma: no cover -- gone already
            continue
    return gone


def _looks_generated(name: str) -> bool:
    """Whether a name is one `_stamped_name` could have written."""
    head, _, tail = name.partition("_seed")
    if not tail.endswith(".jsonl") or not tail[:-len(".jsonl")].isdigit():
        return False
    date, _, rest = head.partition("_")
    clock, _, seats = rest.partition("_")
    return (len(date) == 10 and date[4] == "-" and date[7] == "-"
            and len(clock) == 6 and clock.isdigit()
            and seats.endswith("p") and seats[:-1].isdigit())


def read(path: pathlib.Path) -> dict:
    """A recording back as its setup, its decisions and its events.

    A LINE A READER DOES NOT KNOW IS SKIPPED, which is what lets a kind be added without every
    reader being updated. A line that is not JSON at all is skipped too and counted: the last
    line of a recording whose process died mid-write is exactly that, and losing it is the price
    of not having to close the file.
    """
    setup, lines, torn = None, [], 0
    with path.open("r", encoding="utf-8") as read_it:
        for raw in read_it:
            raw = raw.strip()
            if not raw:
                continue
            try:
                line = json.loads(raw)
            except ValueError:
                torn += 1
                continue
            if not isinstance(line, dict):
                torn += 1
                continue
            lines.append(line)
            if line.get("line") == "setup":
                setup = line
    return {
        "setup": setup,
        # IN THE ORDER THEY WERE WRITTEN, which is the only thing that makes a taken-back turn
        # readable: the decisions that were undone are still in the file, and what says so is an
        # event that comes after them.
        "lines": lines,
        "decisions": [line for line in lines if line.get("line") == "decision"],
        "events": [line for line in lines if line.get("line") == "event"],
        "torn": torn,
    }


def as_transcript(said: dict) -> dict:
    """The save file inside a recording, in the shape `POST /start` takes back.

    THE RECORDING IS THE SAVE, which is why this is four lines rather than a second file. The
    decisions are in the order they were taken because the file is appended to in that order.
    """
    setup = said.get("setup") or {}
    return {
        "setup": {
            "player_count": setup.get("player_count"),
            "seed": setup.get("seed"),
            "deterministic": setup.get("deterministic", False),
            "scenario": setup.get("scenario") or {},
        },
        "decisions": _taken(said),
    }


def _taken(said: dict) -> list:
    """The decisions that still stand, with the taken-back ones taken back.

    A RESTART IS NOT AN ERASURE. The file is appended to and never rewritten, so a turn put back
    leaves its decisions in it and an event after them saying how many were kept. A reader that
    ignored that would replay a turn the player took back -- the one way this file could lie
    about a game it recorded faithfully.
    """
    kept: list = []
    for line in said.get("lines") or ():
        if line.get("line") == "decision":
            kept.append({key: line[key]
                         for key in ("kind", "decision_id", "seat", "role", "fields")
                         if key in line})
        elif line.get("line") == "event" and line.get("kind") == "turn_taken_back":
            how_many = line.get("kept")
            if isinstance(how_many, int) and 0 <= how_many <= len(kept):
                kept = kept[:how_many]
    return kept
