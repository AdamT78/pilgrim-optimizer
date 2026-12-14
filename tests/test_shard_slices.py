"""Guards on `--shard`, the option that spreads one long file over several CI runners.

The browser click guards each drive a real Chromium at about five seconds a check, so the file is
run as four slices at once. What has to hold is that the slices are a partition: every check in
exactly one of them, none in two, and none left behind. These guards drive real collections and
compare them against the whole file, because an option that quietly narrows nothing collects the
same list four times and looks green.
"""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "tests.yml"
SHARDED_FILE = "tests/test_play_view_clicks.py"
NODE_ID = re.compile(r"^(tests/\S+::\S+)$", re.M)


def _job(name: str) -> str:
    """One job out of the workflow, from its own name to the next job's."""
    found = re.search(
        r"^  %s:\n(?:.*\n)*?(?=^  \S|\Z)" % re.escape(name), WORKFLOW.read_text(), re.M
    )
    assert found, "the workflow has no job called %s" % name
    return found.group(0)


def _browser_lane() -> str:
    """The sharded browser job: the four runners that drive the guards."""
    return _job("browser-shards")


def _shard_count() -> int:
    """How many runners the workflow deals the sharded file out to."""
    listed = re.search(r"^\s+shard: \[([^\]]*)\]$", _browser_lane(), re.M)
    assert listed, "the browser lane names no shard matrix"
    return len([piece for piece in listed.group(1).split(",") if piece.strip()])


def _collect(shard: str | None) -> tuple[str, ...]:
    """Collect the sharded file, whole or as one slice, in a pytest of its own."""
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--collect-only", "-q"]
    if shard is not None:
        command += ["--shard", shard]
    command.append(SHARDED_FILE)
    finished = subprocess.run(command, cwd=REPO, capture_output=True, text=True)
    assert finished.returncode == 0, "collecting %s failed:\n%s" % (shard, finished.stdout[-2000:])
    return tuple(NODE_ID.findall(finished.stdout))


def test_the_shards_cover_every_browser_guard_exactly_once():
    """Falsified by any off-by-one in the slice, and by an option that narrows nothing.

    A `<` where the hook has `==`, a shard counted from 0, or a `--shard` that is accepted and
    ignored each break one of the three statements below.
    """
    total = _shard_count()
    whole = _collect(None)
    assert len(whole) > total, "the sharded file holds fewer guards than there are shards"
    slices = {index: _collect("%d/%d" % (index, total)) for index in range(1, total + 1)}

    seen: list[str] = []
    for index, mine in slices.items():
        assert mine, "shard %d of %d collected nothing" % (index, total)
        assert len(mine) < len(whole), (
            "shard %d of %d collected the whole file, so --shard narrowed nothing" % (index, total)
        )
        seen.extend(mine)

    assert sorted(seen) == sorted(whole), "the shards are not the file: %d against %d" % (
        len(seen), len(whole),
    )
    assert len(set(seen)) == len(seen), "a guard was collected by more than one shard"


def test_the_shards_are_the_same_length_to_within_one_guard():
    """Falsified by a block size rounded up, which leaves the last shard short or empty.

    It does not pin round robin against even contiguous blocks; both are partitions and both are
    even. What it pins is that no shard carries the remainder of the division on its own.
    """
    total = _shard_count()
    lengths = [len(_collect("%d/%d" % (index, total))) for index in range(1, total + 1)]
    assert max(lengths) - min(lengths) <= 1, "the shards are uneven: %s" % lengths


@pytest.mark.parametrize("asked", ["0/4", "5/4", "1/0", "two", "1-4", "4"])
def test_a_shard_that_cannot_be_a_slice_is_refused(asked):
    """Falsified by accepting a shard that is not a slice, which would run nothing and pass.

    Exit code 4 is pytest's usage error, so dropping the range check (which collects nothing and
    reports success) and dropping the parse (which crashes the run) both fail here.
    """
    finished = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--collect-only", "-q",
         "--shard", asked, SHARDED_FILE],
        cwd=REPO, capture_output=True, text=True,
    )
    assert finished.returncode == 4, (
        "--shard %s should be refused as a usage error, not accepted and not crashed: pytest "
        "exited %d\n%s" % (asked, finished.returncode, finished.stdout[-800:])
    )


def test_the_workflow_takes_its_denominator_from_its_matrix():
    """Falsified by writing the shard count twice -- in the matrix and in the pytest command.

    `strategy.job-total` is the matrix's own length, so the list is the only place the count
    lives and a fifth runner cannot be added without the slices following.
    """
    lane = _browser_lane()
    listed = re.search(r"^\s+shard: \[([^\]]*)\]$", lane, re.M)
    assert listed
    named = [int(piece) for piece in listed.group(1).split(",") if piece.strip()]
    assert named == list(range(1, len(named) + 1)), (
        "the shard matrix has to be 1..n, counting from 1, not %s" % named
    )
    assert "--shard ${{ matrix.shard }}/${{ strategy.job-total }} %s" % SHARDED_FILE in lane, (
        "the browser lane does not take its slice from the matrix"
    )


def test_the_lane_still_reports_one_verdict_beside_its_shards():
    """Falsified by removing the gate, so four checks appear and the lane's own name vanishes."""
    gate = _job("browser")
    assert "needs: browser-shards" in gate, "the browser gate waits on nothing"
    assert "if: always()" in gate, "the browser gate is skipped when a shard fails"
    assert "needs.browser-shards.result" in gate, "the browser gate does not read the shards"
    assert "exit 1" in gate, "the browser gate cannot fail"
