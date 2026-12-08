"""What the three recorders in this tree were each doing their own way.

THREE SCRIPTS HERE IMPORT THE ENGINE -- the buildings, the seats and the sow offers -- and each
begins the same way: put the repository on `sys.path`, import what it needs, say something useful
if the Python it is running under cannot read the engine at all, then turn a `--scenario` and an
optional `--out` into two paths. That preamble was written three times.

AND IT HAD ALREADY COME APART, WHICH IS WHY IT IS HERE AND NOT LEFT ALONE. Three copies that
agree are a tidiness question and this tree's habit is to leave those be; three that have drifted
are a correctness one, and these had drifted twice:

  * `--scenario` took a bare name under scenarios/playtest in two of them and a name OR a path in
    the third. Every scenario under playtest has two seats, so the two that take only a name
    cannot be pointed at a three- or four-seat position at all -- which is not a hypothetical,
    it is what stopped the building stack being looked at beside a four-seat column.
  * `--out` resolved against the recordings folder in one and against the working directory in
    the other two, which is how a stray recording ended up at the repository root.

So the three behave the same way now, and the way they behave is the best of what the three had:
the sow recorder's habit of listing what IS there when a name misses, and the seat recorder's
path handling.

NOT A FACADE FOR THE ENGINE. Each recorder keeps its own `Engine` and its own import list,
because what each needs is genuinely different and a union of the three would be a class whose
fields are mostly unused by every caller. What is shared is the part that is the same.
"""

from __future__ import annotations

import contextlib
import pathlib
import sys

# The message every one of them gave, with the clause that was wrong in all three taken out:
# each said it was "the only thing here that needs" the engine, and there are three of them.
_NEEDS_312 = (
    "the engine will not import under Python %d.%d -- it needs 3.12 or newer. The recorders are "
    "the only things in ui/board_v2 that need it, which is why they are separate scripts run "
    "when the state changes rather than part of the page build: %s"
)


@contextlib.contextmanager
def engine_on_path(root: pathlib.Path):
    """Import the engine inside this, or say plainly why it could not be.

    A CONTEXT MANAGER RATHER THAN A FUNCTION THAT RETURNS IT, so each recorder's import list stays
    where a reader of that recorder can see it. What they need differs enough that handing back
    one object would mean a class whose fields are mostly unused by every caller -- and the list
    of names a recorder reaches for is a useful thing to be able to read in one place.

    THE PYTHON IS THE POINT. These run under whatever the laptop has while the engine needs 3.12,
    so a SyntaxError here is not a bug in the engine; it is the wrong interpreter, and saying so
    is the difference between a one-line fix and an afternoon.

    AND ONLY A SyntaxError. A ModuleNotFoundError goes straight up, because that one means the
    root is wrong -- `HERE.parents[2]` has had the wrong depth twice in this tree -- and the name
    of the module that could not be found is the fastest way to see it. Wrapping it in a message
    about Python versions would hide the one clue.

    THE ROOT STAYS ON sys.path AFTER THE BLOCK, which the name does not suggest and is on purpose:
    an engine module that imports something of its own on first call would not find it otherwise.
    What the block scopes is the error handling, not the path.
    """
    sys.path.insert(0, str(root))
    try:
        yield
    except SyntaxError as bad:
        raise SystemExit(_NEEDS_312 % (sys.version_info[0], sys.version_info[1], bad)) from bad


def scenario_path(name: str, *, default_dir: pathlib.Path, root: pathlib.Path) -> pathlib.Path:
    """Where `--scenario` points: a bare name under `default_dir`, or a path to anywhere.

    A BARE NAME MEANS THE DEFAULT FOLDER, which is where the board's own recordings come from and
    what every one of these was written to take. ANYTHING WITH A DIRECTORY IN IT is read from the
    repository root instead -- because every scenario under scenarios/playtest has two seats, and
    the positions with three or four, or with a board whose slots are full, live elsewhere in
    scenarios/. Without this the only way to look at one is to copy it into playtest, which makes
    a second copy of a fixture to answer a question about the first.

    AND A MISS LISTS WHAT IS THERE. Only for a bare name: a wrong path is a typo the reader can
    see, where a wrong name is usually a half-remembered one, and the fix is in the list.

    THE ABSOLUTE BRANCH BELOW IS REDUNDANT AND STAYS. `root / "/tmp/x.json"` already returns
    /tmp/x.json, because pathlib drops the left side when the right is absolute -- so deleting
    the branch changes nothing and no test moves, which is exactly why it is written down here.
    The branch says what happens to an absolute path instead of leaving it to a quirk of the
    operator, and a reader who finds it dead and removes it has not broken anything.
    """
    text = name if name.endswith(".json") else name + ".json"
    path = pathlib.Path(text)
    if path.is_absolute():
        pass
    elif path.parent.parts:
        path = root / path
    else:
        path = default_dir / text
        if not path.is_file():
            have = sorted(p.stem for p in default_dir.glob("*.json"))
            raise SystemExit(
                "%s is not a scenario -- %s holds %s"
                % (path, default_dir, ", ".join(have) if have else "nothing"))
    if not path.is_file():
        raise SystemExit(
            "no scenario at %s. A bare name is looked for under %s; anything with a directory in "
            "it is read from the repository root." % (path, default_dir))
    return path


def out_path(value: str | None, *, default: pathlib.Path) -> pathlib.Path:
    """Where `--out` writes: anything relative lands beside the default, not in the shell's cwd.

    ONE RULE AND NOT TWO, which is the opposite of `scenario_path` above and deliberately so.
    A scenario has to be reachable from anywhere in the tree, because the positions with three
    and four seats live outside scenarios/playtest; an output has one sensible home and naming a
    subfolder of it is the only reason to write a separator here. So relative means relative to
    recordings/ however it is spelled, and only an absolute path escapes.

    THE SPLIT THIS DOES NOT HAVE IS THE BUG IT IS AVOIDING. Resolving a name against recordings/
    but a path against the working directory would read as consistent with the scenario rule and
    would quietly put `--out sub/x.json` back where the shell happens to be -- which is how a
    recording ended up at the repository root, somewhere nothing reads from.
    """
    if value is None:
        return default
    chosen = pathlib.Path(value)
    return chosen if chosen.is_absolute() else default.parent / chosen
