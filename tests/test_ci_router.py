"""Guards on the CI router: the lane conditions in .github/workflows/tests.yml.

THE ROUTER IS CODE, AND IT WAS THE ONLY CODE HERE WITHOUT A TEST. It decides which lanes a change
wakes, and it does it with three shell pipelines whose path lists have to agree with each other.
They stopped agreeing the day tests/icon_lab/ arrived: the directory was added to the lab lane's
trigger and not to the engine lane's exclusion, so every icon-lab change -- the most frequent kind
this tree gets -- ran the full engine suite to prove nothing about a tree the engine cannot
import. Nothing failed, which is why it survived. A router that routes everything to everything is
correct and useless, so the cost of its bugs is minutes rather than red, and minutes do not show
up in a test report unless something looks for them.

AND THE SECOND BUG COST SOMETHING WORSE THAN MINUTES. The engine lane excuses everything under
ui/, on the reasoning that pilgrim/ imports nothing from ui/ and so nothing in there can reach the
engine. True, and the wrong direction: three scripts under ui/board_v2/ import the ENGINE, and the
tests written to guard them are engine-lane tests because they load the engine to check what
crosses the seam. So a change to a recorder ran everything except the only tests in the tree that
look at it -- which is what happened to the pull request that rewrote all three at once. The
recorders are dragged back into the engine lane by name now, and the guards at the bottom of this
file are what keep a fourth one from being written outside that name.
"""

from __future__ import annotations

import pathlib
import re

import pytest

WORKFLOW = pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows" / "tests.yml"


def _conditions(output: str) -> list:
    """Every grep in the `if` that sets `output`, in the order the shell asks them.

    IT WAS ONE GREP PER LANE AND IT IS NOT ANY MORE. The engine lane now asks two questions
    joined by `||` -- is anything outside the design tree changed, OR is one of the recorders --
    so a reader that anchored on the `echo` being the next line after the grep found nothing at
    all and took three guards down with it. This walks the whole condition instead, which is what
    it should always have done: how many greps a lane needs is the router's business.
    """
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    want = 'echo "%s=true"' % output
    blocks = []
    for i, line in enumerate(lines):
        if not line.strip().startswith(want):
            continue
        # WALK BACK TO THE `if` THAT GUARDS IT rather than assuming it is the line above. The
        # engine's condition spans two lines now, and matching forward from an `if` found the
        # WRONG one -- the first in the file, which is "not a pull request, run everything".
        j = i - 1
        while j >= 0 and not lines[j].strip().startswith("if "):
            j -= 1
        assert j >= 0, "%s is set by no `if` at all" % want
        blocks.append("\n".join(lines[j:i]))
    assert blocks, "no condition in the workflow sets %s=true" % output
    # AND THE ONE THAT ASKS ABOUT PATHS IS THE ONE THESE GUARDS ARE ABOUT. The other sets every
    # lane because this is not a pull request, which is a rule about the event and not a router.
    routing = [b for b in blocks if "grep" in b]
    assert len(routing) == 1, (
        "%d conditions set %s=true by looking at the changed paths; the guards read one"
        % (len(routing), output))
    # `-q` IS OPTIONAL AND THAT IS NOT A DETAIL. The UI lane's first grep has no -q, because it
    # feeds a pipeline rather than a test -- and a reader that insisted on -q saw only the half
    # of that condition which EXCLUDES, decided the lane kept nothing at all, and reported every
    # path under ui/ as waking nothing.
    found = re.findall(r"grep -q?(v?)E '([^']+)'", routing[0])
    assert found, "the condition that sets %s=true asks no grep" % output
    return [{"invert": bool(flag), "pattern": pattern} for flag, pattern in found]


def _alts_of(pattern: str) -> str:
    """`^(a|b|c)` as the alternation `a|b|c`, which is what the path guards below compare."""
    m = re.match(r"\^\((?P<alts>[^)]+(?:\)[^)]*)*)\)$", pattern)
    assert m, "this pattern is not one anchored alternation: %r" % pattern
    return m.group("alts")


def _alternatives(pattern: str) -> list[str]:
    return [a for a in pattern.split("|") if a]


def _sample(alt: str) -> str:
    """A path the alternative `alt` is meant to match, as the shell would see it.

    THE ALTERNATIVES ARE REGEX, NOT PATHS. They carry escapes and anchors -- `\\.github/` and
    `tests/test_ci_router\\.py$` -- and an earlier version of this built its sample by stripping a
    trailing `$` and gluing on an "x", which turned the first into `\\.github/x`: a path with a
    literal backslash in it, matching nothing, so the test reported two correctly-excused paths as
    missing. The sample has to be a path, so the escapes come out and the anchor decides whether
    the pattern names a file or a directory.
    """
    s = alt.replace("\\.", ".").lstrip("^")
    if s.endswith("$"):
        return s[:-1]                      # anchored: the pattern names one exact file
    return s + ("x" if s.endswith("/") else "/x")


@pytest.fixture(scope="module")
def router() -> dict:
    assert WORKFLOW.is_file(), "the workflow is not at %s" % WORKFLOW
    engine = _conditions("engine")
    lab = _conditions("lab")
    excused = [c for c in engine if c["invert"]]
    forced = [c for c in engine if not c["invert"]]
    assert len(excused) == 1, (
        "the engine lane asks %d exclusions; the guards below read one" % len(excused))
    assert len(lab) == 1 and not lab[0]["invert"], "the lab lane is one plain pattern"
    return {
        # THE EXCLUSION, which is what "excused from the engine lane" means everywhere below.
        "engine": _alts_of(excused[0]["pattern"]),
        # AND WHAT IS DRAGGED BACK IN REGARDLESS. Not an alternation of directories like the
        # others -- it names two file shapes -- so it is kept whole and matched as a regex.
        "engine_force": forced[0]["pattern"] if forced else None,
        "lab": _alts_of(lab[0]["pattern"]),
        # THE UI LANE IS A PIPELINE AND NOT ONE PATTERN: what it keeps, then what it carves back
        # out. The carve-out is read rather than written down here because it is the thing most
        # likely to grow, and a sample under it is the only way the orphan guard below can see a
        # directory that was excused from the engine and then excluded from the lane that was
        # supposed to catch it.
        "ui_keep": [c["pattern"] for c in _conditions("ui") if not c["invert"]],
        "ui_carve": [c["pattern"] for c in _conditions("ui") if c["invert"]],
    }


def test_a_path_that_wakes_the_lab_lane_does_not_also_wake_the_engine(router):
    """Falsified by adding a design-only directory to one list and not the other.

    This is the bug the router shipped with. The engine condition is an EXCLUSION -- the engine
    runs unless every changed path matches it -- so a design directory missing from it wakes the
    full suite, silently and for ever, and the only symptom is the clock.
    """
    missed = []
    for alt in _alternatives(router["lab"]):
        if not re.match("^(%s)" % router["engine"], _sample(alt)):
            missed.append(alt)
    assert not missed, (
        "these wake the lab lane and are not excused from the engine lane, so every change to "
        "them runs the whole engine suite for nothing: %s" % ", ".join(missed))


def test_every_lab_directory_under_tests_is_known_to_the_router(router):
    """Falsified by creating tests/<something>_lab/ and not telling the workflow about it.

    A new lab directory that nobody routes is worse than one routed wrongly: its guards do not run
    at all on a change that only touches them, because the lab lane never wakes. The directories
    are on disk, so the test can look rather than be told.
    """
    here = pathlib.Path(__file__).resolve().parent
    labs = sorted(d.name for d in here.iterdir()
                  if d.is_dir() and not d.name.startswith(("_", ".")))
    unrouted = [d for d in labs
                if not re.match("^(%s)" % router["lab"], "tests/%s/x" % d)]
    # AND THE ROUTER'S OWN GUARD HAS TO BE IN A LANE THAT RUNS IT. .github/ stopped waking the
    # engine on the strength of this file existing; if nothing runs it, that trade was a loss.
    assert re.match("^(%s)" % router["lab"], "tests/test_ci_router.py"), (
        "this test does not wake the lab lane, so a router change runs nothing that checks it")
    lane = WORKFLOW.read_text(encoding="utf-8")
    assert "tests/test_ci_router.py" in lane.split("run: pytest tests/action_board/")[1][:200], (
        "the lab lane does not run tests/test_ci_router.py")
    assert not unrouted, (
        "these test directories exist and no lane wakes for them: %s" % ", ".join(unrouted))


# A PATH THAT STOPS TRIGGERING SOMETHING HAS TO START TRIGGERING SOMETHING ELSE. The workflow
# states this rule in as many words and nothing enforced it, which is how .github/ could have been
# excused from the engine lane and left waking nothing at all -- a router you can edit with no
# lane running. The two recorded exceptions are below, with their reasons.
NOTHING_TO_RUN = {
    # CI checks out a clean tree, where an ignore rule has nothing to ignore.
    "\\.gitignore$": "an ignore rule cannot change what any test does",
    # Prose. No test reads it.
    "docs/": "documentation, which no test loads",
}


def _wakes_ui(router: dict, path: str) -> bool:
    """The UI lane's condition is a pipeline, not one pattern: what it keeps minus what it carves.

    READ OUT OF THE WORKFLOW AND NOT TYPED HERE. It used to be two literal prefixes in this
    function, which made it a second copy of the router rather than a reader of it -- and a guard
    that carries its own copy of the thing it checks agrees with itself for ever.
    """
    return (any(re.match(k, path) for k in router["ui_keep"])
            and not any(re.match(c, path) for c in router["ui_carve"]))


def test_everything_excused_from_the_engine_still_wakes_a_lane(router):
    """Falsified by excusing a path from the engine lane and not giving it one of its own.

    This is the half of the rule that was never checked. The engine condition is an EXCLUSION, so
    adding a path to it is subtraction: the lane stops running for that path and, unless some
    other condition names it, NOTHING does. A router you can edit with no lane running is worse
    than a router that runs everything, because the first failure is silent and the second is
    only slow.
    """
    orphans = []
    for alt in _alternatives(router["engine"]):
        if alt in NOTHING_TO_RUN:
            continue
        sample = _sample(alt)
        if _wakes_ui(router, sample) or re.match("^(%s)" % router["lab"], sample):
            continue
        orphans.append(alt)
    # AND THE CARVE-OUTS INSIDE THEM, which is where this guard could not see. `ui/` is excused
    # from the engine lane and the UI lane then excludes ui/board_v2/ from itself, so board_v2 is
    # excused twice over and the lab lane is the only thing left holding it. Sampling `ui/x` says
    # nothing about that: the sample passes through the UI lane and the subdirectory that does
    # not is never asked about. Deleting board_v2 from the lab trigger used to leave every guard
    # here green with nothing running for the tree this repository changes most.
    for carve in router["ui_carve"]:
        sample = _sample(carve)
        if re.match("^(%s)" % router["lab"], sample):
            continue
        orphans.append(carve)
    assert not orphans, (
        "these are excused from the engine lane and wake no other lane, so a change to them runs "
        "nothing at all: %s" % ", ".join(orphans))


# ------------------------------------------------------- the one path under ui/ that is not design

BOARD = pathlib.Path(__file__).resolve().parents[1] / "ui" / "board_v2"


def _recorders() -> list:
    """Every script under ui/board_v2/ that imports the engine, found on disk.

    FOUND AND NOT LISTED, because the failure this is about is a new one being written. Three
    filenames typed into a test are three filenames a fourth recorder is not among, and the
    router would excuse it in silence exactly as it excused the first three.
    """
    found = sorted(BOARD.glob("*/capture_*.py")) + sorted(BOARD.glob("recorders.py"))
    assert len(found) >= 4, "expected the recorders and their shared preamble, found %s" % (
        [p.name for p in found])
    return found


def _rel(path: pathlib.Path) -> str:
    return path.relative_to(BOARD.parents[1]).as_posix()


def test_every_recorder_wakes_the_engine_lane_that_guards_it(router):
    """Falsified by writing a recorder the force pattern does not name.

    THIS IS THE BUG THE PATTERN EXISTS FOR. tests/test_capture_building_state.py and
    tests/test_capture_player_state.py load the engine, so they can only run in the engine lane
    -- and the engine lane excused all of ui/. A recorder changed on its own therefore ran the
    lab lane's guards, which read the recorders as text, and nothing that runs them.
    """
    forced = router["engine_force"]
    assert forced, "nothing is dragged back into the engine lane, so the recorders are excused"
    missed = [_rel(p) for p in _recorders() if not re.match(forced, _rel(p))]
    assert not missed, (
        "these import the engine and the engine lane does not wake for them, so the tests that "
        "guard them do not run when they change: %s" % ", ".join(missed))


def test_the_rest_of_board_v2_still_skips_the_engine_suite(router):
    """Falsified by widening the pattern to the directory, which gives back the fourteen minutes.

    The exception is worth having only while it stays an exception. board_v2 is the tree whose
    changes are most frequent and least able to reach the engine -- a template, a geometry
    module, a recording -- and the whole point of the lab lane is that those do not pay for the
    engine suite.
    """
    forced = router["engine_force"]
    design = [
        "ui/board_v2/action_board/action_board_v2.html.tmpl",
        "ui/board_v2/action_board/geometry.py",
        "ui/board_v2/action_board/generate_action_board_v2.py",
        "ui/board_v2/buildings/recordings/building_state.json",
        "ui/board_v2/README.md",
    ]
    dragged = [path for path in design if re.match(forced, path)]
    assert not dragged, (
        "these are design-only and the engine lane now wakes for them: %s" % ", ".join(dragged))
    for path in design:
        assert re.match("^(%s)" % router["engine"], path), (
            "%s is not excused from the engine lane at all" % path)


def test_the_recorders_guards_are_in_the_lane_that_wakes_for_them(router):
    """Falsified by moving those guards into a lab directory, where the engine cannot be imported.

    THE TWO ENDS HAVE TO MEET. Dragging the recorders into the engine lane buys nothing if the
    tests that guard them have meanwhile moved somewhere the engine lane does not run -- and they
    cannot move into the lab lane anyway, because that lane's whole promise is that it runs on
    whatever Python a laptop has while the engine needs 3.12.
    """
    here = pathlib.Path(__file__).resolve().parent
    guards = sorted(p for p in here.glob("test_capture_*.py"))
    assert guards, "nothing under tests/ guards the recorders by name any more"
    for guard in guards:
        path = "tests/%s" % guard.name
        assert not re.match("^(%s)" % router["lab"], path), (
            "%s wakes the lab lane, which cannot import the engine" % path)
        assert not re.match("^(%s)" % router["engine"], path), (
            "%s is excused from the engine lane, which is the only lane that can run it" % path)
