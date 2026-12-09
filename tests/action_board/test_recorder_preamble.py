"""The preamble the three recorders share, and the drift it is there to stop.

RUN, NOT READ. The other guard in this lane that touches a recorder reads its source text, because
a recorder imports the engine and the engine wants 3.12 while this lane runs on whatever the
laptop has. ui/board_v2/recorders.py imports nothing but the standard library precisely so that
the part worth checking -- what --scenario and --out mean -- can be called here instead of
pattern-matched. Everything below calls it.

WHAT WENT WRONG, SO THE GUARDS HAVE SOMETHING TO BE ABOUT. Three recorders were written with the
same preamble and it came apart in two places: --scenario took a bare name under
scenarios/playtest in two of them and a name OR a path in the third, which meant two of the three
could not be pointed at a three- or four-seat position at all; and --out resolved against the
recordings folder in one and against the working directory in the other two, which put a recording
at the repository root where nothing reads from.

AND THE LAST TEST IS THE ONE THAT MATTERS IN A YEAR. The rest pin today's behaviour; that one
looks at the recorders on disk and fails if a new one, or an old one, resolves a path by itself
again. Extracting the preamble does not stop a fourth copy appearing -- noticing does.
"""

from __future__ import annotations

import importlib.util
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BOARD = ROOT / "ui" / "board_v2"
MODULE = BOARD / "recorders.py"


def _recorders() -> dict:
    """The shared module, imported by path because ui/board_v2 is not a package."""
    assert MODULE.is_file(), "no shared preamble at %s" % MODULE
    spec = importlib.util.spec_from_file_location("_board_recorders", MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def rec():
    return _recorders()


# ---------------------------------------------------------------- scenario_path


def test_a_bare_name_means_the_default_folder(rec, tmp_path):
    """Falsified by resolving a bare name against the repository root or the cwd."""
    folder = tmp_path / "playtest"
    folder.mkdir()
    (folder / "conversions_2p.json").write_text("{}", encoding="utf-8")
    got = rec.scenario_path("conversions_2p", default_dir=folder, root=tmp_path)
    assert got == folder / "conversions_2p.json"


def test_a_bare_name_may_already_carry_its_extension(rec, tmp_path):
    """Falsified by gluing a second .json on, which is what naive concatenation does."""
    folder = tmp_path / "playtest"
    folder.mkdir()
    (folder / "kogge_2p.json").write_text("{}", encoding="utf-8")
    assert rec.scenario_path("kogge_2p.json", default_dir=folder,
                             root=tmp_path) == folder / "kogge_2p.json"


def test_a_name_with_a_directory_is_read_from_the_repository_root(rec, tmp_path):
    """Falsified by resolving every relative name under the default folder.

    THIS IS THE FIX, and the reason the module exists. Every scenario under scenarios/playtest has
    two seats; the three- and four-seat positions the seat table and the player board have to be
    seen at live elsewhere in scenarios/. Without this the only way to record one is to copy it
    into playtest, which makes a second copy of a fixture to answer a question about the first.
    """
    folder = tmp_path / "scenarios" / "playtest"
    folder.mkdir(parents=True)
    far = tmp_path / "scenarios" / "play_view_reference_4p_001.json"
    far.write_text("{}", encoding="utf-8")
    got = rec.scenario_path("scenarios/play_view_reference_4p_001.json",
                            default_dir=folder, root=tmp_path)
    assert got == far
    # and the extension is optional there too
    assert rec.scenario_path("scenarios/play_view_reference_4p_001",
                             default_dir=folder, root=tmp_path) == far


def test_an_absolute_path_is_taken_as_given(rec, tmp_path):
    """Pins the behaviour; cannot be falsified by removing the branch that implements it.

    `root / "/tmp/x.json"` is already /tmp/x.json -- pathlib drops the left side when the right
    is absolute -- so the explicit branch in scenario_path is belt-and-braces and deleting it
    leaves this green. Recorded rather than quietly tolerated: a surviving mutant is usually a
    missing assertion, and this one is an equivalent change.
    """
    folder = tmp_path / "playtest"
    folder.mkdir()
    far = tmp_path / "elsewhere.json"
    far.write_text("{}", encoding="utf-8")
    assert rec.scenario_path(str(far), default_dir=folder,
                             root=tmp_path / "not-the-root") == far


def test_a_bare_name_that_misses_lists_what_the_folder_holds(rec, tmp_path):
    """Falsified by raising the generic message for a name as well as for a path.

    A WRONG NAME IS USUALLY A HALF-REMEMBERED ONE and the fix is in the list, which is why the
    sow recorder grew this and why its version is the one all three use now. The names are the
    stems: a list of filenames would be a list of things --scenario does not take.
    """
    folder = tmp_path / "playtest"
    folder.mkdir()
    for name in ("conversions_2p", "kogge_2p", "pulpit_2p"):
        (folder / (name + ".json")).write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as bad:
        rec.scenario_path("conversions", default_dir=folder, root=tmp_path)
    said = str(bad.value)
    assert "conversions_2p, kogge_2p, pulpit_2p" in said, said
    assert ".json" not in said.split("holds")[1], (
        "the listing offers filenames, and --scenario takes names: %s" % said)


def test_an_empty_default_folder_says_so_rather_than_listing_nothing(rec, tmp_path):
    """Falsified by joining an empty list, which ends the sentence in mid-air."""
    folder = tmp_path / "playtest"
    folder.mkdir()
    with pytest.raises(SystemExit) as bad:
        rec.scenario_path("conversions_2p", default_dir=folder, root=tmp_path)
    assert "nothing" in str(bad.value), str(bad.value)


def test_a_path_that_misses_explains_both_rules(rec, tmp_path):
    """Falsified by listing the default folder's contents at someone who gave a path.

    A path that is wrong is a typo its author can see; what they cannot see is which of the two
    rules their argument fell under, and that is the thing the message says.
    """
    folder = tmp_path / "scenarios" / "playtest"
    folder.mkdir(parents=True)
    with pytest.raises(SystemExit) as bad:
        rec.scenario_path("scenarios/nonesuch.json", default_dir=folder, root=tmp_path)
    said = str(bad.value)
    assert "no scenario at" in said, said
    assert "bare name" in said and "directory" in said, said
    assert "holds" not in said, "a path got the bare-name listing: %s" % said


# -------------------------------------------------------------------- out_path


def test_no_out_means_the_recorder_own_default(rec, tmp_path):
    """Falsified by returning the folder, or the cwd, when nothing was asked for."""
    default = tmp_path / "recordings" / "player_state.json"
    assert rec.out_path(None, default=default) == default


def test_a_relative_out_lands_beside_the_default_and_not_in_the_cwd(rec, tmp_path):
    """Falsified by returning pathlib.Path(value), which is what two of the three used to do.

    THIS IS THE OTHER FIX. `--out probe.json` used to be written wherever the shell happened to
    be, and the first time one of these was asked for a second file it put a recording at the
    repository root -- somewhere nothing reads from and nothing would have noticed.
    """
    default = tmp_path / "recordings" / "player_state.json"
    assert rec.out_path("probe.json", default=default) == default.parent / "probe.json"


def test_a_relative_out_with_a_directory_also_lands_beside_the_default(rec, tmp_path):
    """Falsified by splitting out_path the way scenario_path is split.

    ONE RULE AND NOT TWO, deliberately unlike the scenario lookup above. A scenario has to be
    reachable from anywhere in the tree; an output has one home, and naming a separator is how
    someone asks for a subfolder of it. Treating `sub/x.json` as cwd-relative would read as
    consistent with the scenario rule and would quietly put the stray file back.
    """
    default = tmp_path / "recordings" / "player_state.json"
    assert rec.out_path("probe/x.json", default=default) == default.parent / "probe" / "x.json"
    assert rec.out_path("../x.json", default=default) == default.parent / ".." / "x.json"


def test_an_absolute_out_is_taken_as_given(rec, tmp_path):
    """Falsified by forcing everything under the recordings folder, which is a different bug."""
    default = tmp_path / "recordings" / "player_state.json"
    far = tmp_path / "somewhere" / "else.json"
    assert rec.out_path(str(far), default=default) == far


# -------------------------------------------------------------- engine_on_path


def test_the_root_goes_on_the_path_before_the_imports_run(rec, tmp_path):
    """Falsified by yielding without touching sys.path, which no engine import would survive."""
    before = list(sys.path)
    try:
        with rec.engine_on_path(tmp_path):
            assert str(tmp_path) == sys.path[0]
    finally:
        sys.path[:] = before


def test_a_syntax_error_becomes_a_message_about_the_python_version(rec, tmp_path):
    """Falsified by letting SyntaxError out, which names a line in the engine and not the cause.

    The engine needs 3.12 and these scripts run under whatever the laptop has, so a SyntaxError
    from `import pilgrim` is not a bug in the engine -- it is the wrong interpreter, and the
    difference between saying so and not is a one-line fix or an afternoon.
    """
    before = list(sys.path)
    try:
        with pytest.raises(SystemExit) as bad:
            with rec.engine_on_path(tmp_path):
                raise SyntaxError("invalid syntax")
        said = str(bad.value)
        assert "3.12 or newer" in said, said
        assert "%d.%d" % (sys.version_info[0], sys.version_info[1]) in said, said
    finally:
        sys.path[:] = before


def test_the_message_speaks_of_the_recorders_and_not_of_one(rec, tmp_path):
    """Falsified by keeping the old wording, which three separate files each asserted of itself.

    Each of the three said "this recorder is the only thing in ui/board_v2 that needs it". There
    are three of them, so at most one could have been right, and the day a second was written
    nobody went back to the first. One message cannot be about one script.
    """
    before = list(sys.path)
    try:
        with pytest.raises(SystemExit) as bad:
            with rec.engine_on_path(tmp_path):
                raise SyntaxError("invalid syntax")
        said = str(bad.value)
        assert "recorder is the only" not in said, said
        assert "recorders are" in said, said
    finally:
        sys.path[:] = before


def test_a_missing_module_is_not_dressed_up_as_a_version_problem(rec, tmp_path):
    """Falsified by catching Exception instead of SyntaxError.

    A ModuleNotFoundError means the root is wrong, and `HERE.parents[2]` has had the wrong depth
    twice in this tree. The name of the module that could not be found is the whole clue; a
    message about Python versions in its place sends the reader to install an interpreter they
    already have.
    """
    before = list(sys.path)
    try:
        with pytest.raises(ModuleNotFoundError):
            with rec.engine_on_path(tmp_path):
                raise ModuleNotFoundError("No module named 'pilgrim'")
    finally:
        sys.path[:] = before


# ------------------------------------------------------------- no second copy


def _recorder_files() -> list:
    """Every recorder in the tree, found on disk rather than listed here.

    FOUND AND NOT NAMED, because the failure this guards is a new one appearing. A list of three
    filenames in a test is a list that a fourth recorder is not on.
    """
    found = sorted(BOARD.glob("*/capture_*.py"))
    assert len(found) >= 3, "expected the three recorders under %s, found %s" % (
        BOARD, [str(p) for p in found])
    return found


def test_every_recorder_uses_the_shared_lookups(rec):
    """Falsified by a recorder that resolves --scenario or --out by itself again.

    THIS IS THE GUARD THE EXTRACTION NEEDS. Pulling the preamble into one place does not stop a
    copy coming back; what stops it is that a copy fails here. The shapes below are the exact
    two the three recorders had before: a scenario joined onto the default folder, and an --out
    handed straight to pathlib.
    """
    own_scenario = re.compile(r"SCENARIOS\s*/\s*\(?\s*[\"%]")
    own_out = re.compile(r"=\s*pathlib\.Path\(\s*args\.out\s*\)")
    offenders = []
    for path in _recorder_files():
        body = path.read_text(encoding="utf-8")
        # Comments are prose and may well quote the old shape while explaining it.
        code = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("#"))
        if "from recorders import" not in code:
            offenders.append("%s does not import the shared preamble" % path.name)
            continue
        if own_scenario.search(code):
            offenders.append("%s builds a scenario path itself" % path.name)
        if own_out.search(code):
            offenders.append("%s resolves --out itself" % path.name)
    assert not offenders, "; ".join(offenders)


def test_no_recorder_carries_its_own_copy_of_the_version_message(rec):
    """Falsified by leaving one behind, which is how the wording drifted in the first place."""
    offenders = [p.name for p in _recorder_files()
                 if "3.12 or newer" in p.read_text(encoding="utf-8")]
    assert not offenders, (
        "these still spell out the version message that recorders.py owns: %s"
        % ", ".join(offenders))


def test_the_shared_module_needs_nothing_but_the_standard_library(rec):
    """Falsified by importing the engine here, which would take the module out of this lane.

    The whole point of this file is that the preamble can be RUN rather than pattern-matched, and
    that holds only while the module imports on the Python this lane has.
    """
    body = MODULE.read_text(encoding="utf-8")
    code = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("#"))
    assert "pilgrim" not in code, (
        "recorders.py reaches for the engine, so this lane can no longer import it")
