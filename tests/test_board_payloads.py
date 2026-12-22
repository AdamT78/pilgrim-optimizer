"""The payloads the board draws, and the recordings on disk that claim to be them.

THE PROJECTIONS ARE PURE FUNCTIONS OF A POSITION, which is the property that lets a file on disk
and a live game be handed the same thing. They were inside the recorder scripts under ui/board_v2/
and a command line was the only caller; they are pilgrim/io/board/ now, and a session is the
second caller.

AND THAT MAKES A GUARD POSSIBLE THAT COULD NOT BE WRITTEN BEFORE. Every committed recording names
the scenario it was taken from. If the projection is a function of the position, then projecting
that scenario again must give back exactly what is on disk -- so a recording that has gone stale
is a failing test rather than a board quietly drawing last month's answer.

IT IS NOT HYPOTHETICAL. The sow recording went stale exactly this way: it was made before
`route_secondary_building` was published and carried on being read for weeks, one field short, and
it was noticed by accident while something else was being re-recorded. The sow projection has not
moved yet, so this guard cannot cover it; the two that have moved are covered from today.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from pilgrim.io.board import (
    capture_buildings,
    capture_duty,
    capture_seats,
    capture_sow,
)
from pilgrim.io.board.refusal import CannotProject
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction, action_id
from pilgrim.rules.sow_routes import walks_reaching
from pilgrim.rules.transition import (
    BuildingRelocationStep,
    apply_turn_step,
    legal_actions,
    turn_steps,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
BOARD = ROOT / "ui" / "board_v2"
SCENARIOS = ROOT / "scenarios"

# WHICH FOLDER HOLDS WHICH PAYLOAD, and the projection that answers for it. Found on disk rather
# than listed file by file, so a recording added next week is covered without anybody remembering
# to add it here.
SOURCES = (
    (BOARD / "buildings" / "recordings", capture_buildings),
    (BOARD / "players" / "recordings", capture_seats),
    (BOARD / "sow" / "recordings", capture_sow),
)

# THE SOW IS THE ONE PROJECTION WITH ARGUMENTS: which relocation was asked alongside the sow.
# Every recording carries the ones it was made with, so the guard reads them back rather than
# being configured. THE REACH IS NOT AMONG THEM ANY MORE -- a tree covers every reach its
# position offers, because the engine attributes a reach to a walk and never asks for one -- and
# a flag returning here would be the filter returning with it.
SOW_FLAGS = {
    "start_turn_building": "start_turn_building",
    "end_turn_building": "end_turn_building",
}


def _scenario_path(stem: str) -> pathlib.Path:
    """Where a recording's named scenario lives -- playtest first, then the rest."""
    for candidate in (SCENARIOS / "playtest" / ("%s.json" % stem), SCENARIOS / ("%s.json" % stem)):
        if candidate.is_file():
            return candidate
    raise AssertionError("no scenario named %r under %s" % (stem, SCENARIOS))


def _recordings():
    found = []
    for folder, project in SOURCES:
        for path in sorted(folder.glob("*.json")):
            found.append(pytest.param(path, project, id=path.name))
    assert found, "no recordings found under %s" % BOARD
    return found


@pytest.mark.parametrize("path,project", _recordings())
def test_every_recording_is_what_the_projection_says_today(path, project):
    """Falsified by a recording that was right when it was written and is not any more.

    THE SCENARIO IS READ OFF THE RECORDING, not configured here, so this asks each file the only
    question worth asking of it: is this still what that position projects to? A field added to
    the payload, a rule changed underneath it, a number that moved -- each shows up here as the
    file disagreeing with the code, and the fix is to re-record rather than to edit the file.

    AND THE SCENARIO NAME IS THE ONE FIELD THE PROJECTION LEAVES EMPTY. It publishes the key and
    sets it to null, and the command line fills it in after projecting -- because a payload is
    about a position, while the name of the file it came from is about the recording. That is
    checked here too: a projection that started naming the scenario itself would make the field
    mean two things.
    """
    recorded = json.loads(path.read_text(encoding="utf-8"))
    stem = recorded.get("scenario")
    assert stem, "%s does not say which scenario it was taken from" % path.name
    scenario = load_scenario(str(_scenario_path(stem)))

    # THE SOW IS THE ONE PROJECTION WITH ARGUMENTS, and the recording carries the ones it was
    # made with. Read back out of the file rather than configured here: a recording whose flags
    # were lost could not be checked at all, which is a good reason for them to be in it.
    chosen = {argument: recorded.get(key) for key, argument in SOW_FLAGS.items()
              if key in recorded}
    fresh = project(scenario.state, scenario.config, **chosen)
    # ABSENT OR EMPTY, BOTH OF WHICH MEAN "THE COMMAND LINE FILLS IT". The buildings and seats
    # payloads publish the key and leave it null so the shape never changes; the sow payload does
    # not publish it at all. What matters either way is that the projection does not NAME the
    # scenario, because a payload is about a position and the file it came from is not.
    assert fresh.get("scenario") is None, (
        "the projection names the scenario itself (%r), so the field means two things"
        % fresh.get("scenario"))
    fresh["scenario"] = stem
    assert recorded == fresh, (
        "%s was taken from %s and no longer matches what that position projects to -- re-record "
        "it with the script in its folder rather than editing the file" % (path.name, stem))


def test_a_projection_takes_a_position_and_nothing_else():
    """Falsified by a projection that needs a facade handed to it, or a file, or a path.

    THIS IS THE PROPERTY THE SERVER NEEDS and the reason the move happened. Each of these takes
    the two things a position is and returns a dictionary; anything else in the signature is a
    caller it cannot have.
    """
    import inspect

    for project in (capture_buildings, capture_seats):
        names = list(inspect.signature(project).parameters)
        assert names == ["state", "config"], (
            "%s takes %s; a served game has a state and a config and nothing else"
            % (project.__name__, names))

    # AND THE TWO THAT ASK SOMETHING ELSE STILL BEGIN THE SAME WAY. The sow is told which
    # relocation was asked around it and the duty reading is told which turn it is about -- real
    # questions, both of them -- but a position is still the first thing either one takes, which
    # is what lets the server hand all four the same two arguments.
    for project in (capture_duty, capture_sow):
        names = list(inspect.signature(project).parameters)
        assert names[:2] == ["state", "config"], (
            "%s takes %s; a position is the first thing a projection is handed"
            % (project.__name__, names))


def test_the_projections_import_without_a_board_in_the_room():
    """Falsified by pilgrim/ reaching back into ui/, which would make the engine need the board.

    The dependency runs one way. The board reads what the engine projects; the engine has never
    heard of the board, and a payload module that imported from ui/ would quietly reverse that.
    """
    import ast

    for module in ("pilgrim.io.board.buildings", "pilgrim.io.board.seats",
                   "pilgrim.io.board.duty"):
        source = pathlib.Path(
            ROOT, *module.split(".")).with_suffix(".py").read_text(encoding="utf-8")
        # IMPORTS AND NOT PROSE. The docstrings here say where these came FROM, which is worth
        # keeping and would fail a search for the word.
        reached = []
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("ui"):
                reached.append(node.module)
            if isinstance(node, ast.Import):
                reached += [n.name for n in node.names if n.name.startswith("ui")]
        assert not reached, "%s imports from the board tree: %s" % (module, reached)


# THE COMMAND LINES THEMSELVES, which the guards above do not touch.
RECORDERS = (
    (BOARD / "buildings" / "capture_building_state.py", capture_buildings),
    (BOARD / "players" / "capture_player_state.py", capture_seats),
    (BOARD / "sow" / "capture_sow_offers.py", capture_sow),
)


@pytest.mark.parametrize("script,project", [
    pytest.param(script, project, id=script.name) for script, project in RECORDERS])
def test_each_recorder_still_runs_and_writes_what_the_projection_says(script, project, tmp_path):
    """Falsified by a script that imports a name the projection no longer has.

    THIS IS THE HALF THE OTHER GUARDS DO NOT COVER, and it is the half that broke. Moving the
    capture out of these scripts left the projection correct and every recording current, while
    the scripts themselves could have stopped working entirely -- nothing here ran them. Two
    guards in another file did, by loading the module and reaching for a function that had moved,
    and they reported it from three files away.

    SO THE SCRIPT IS RUN THE WAY A PERSON RUNS IT: a subprocess, a scenario name, an output path,
    and the file it writes compared against what the projection says for that position.
    """
    import subprocess
    import sys

    out = tmp_path / "recorded.json"
    done = subprocess.run(
        [sys.executable, str(script), "--scenario", "conversions_2p", "--out", str(out)],
        capture_output=True, text=True, cwd=str(ROOT),
        env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin", "HOME": str(tmp_path)})
    assert done.returncode == 0, (
        "%s exited %d\n%s\n%s" % (script.name, done.returncode, done.stdout, done.stderr))
    assert out.is_file(), "%s wrote nothing to the path it was given" % script.name

    written = json.loads(out.read_text(encoding="utf-8"))
    scenario = load_scenario(str(_scenario_path("conversions_2p")))
    fresh = project(scenario.state, scenario.config)
    fresh["scenario"] = "conversions_2p"
    assert written == fresh, (
        "%s writes something other than what the projection says for the same position"
        % script.name)


def test_a_projection_refuses_with_an_exception_and_never_with_an_exit():
    """Falsified by leaving a `raise SystemExit` in a payload module.

    THEY WERE ALL SystemExit, because a command line was the only caller and ending the process
    WAS the error report. A served game has exactly the same refusals and has to answer them: a
    projection that exits takes the request's thread with it, which is how asking for a reach no
    legal turn uses closed the connection without a word.

    THE SCRIPTS STILL EXIT, and that is right at a command line -- they catch this and raise it.
    What matters is that the choice belongs to the caller.
    """
    import ast

    for module in ("buildings", "seats", "sow", "duty", "refusal"):
        source = (ROOT / "pilgrim" / "io" / "board" / ("%s.py" % module)).read_text(
            encoding="utf-8")
        exits = [node.lineno for node in ast.walk(ast.parse(source))
                 if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)
                 and isinstance(node.exc.func, ast.Name) and node.exc.func.id == "SystemExit"]
        assert not exits, "pilgrim/io/board/%s.py exits at lines %s" % (module, exits)


def test_a_reach_no_legal_turn_uses_is_refused_and_says_so():
    """Falsified by returning an empty tree, which the board would draw as a turn with no moves.

    AND IT IS NOT A RARE CASE. Fourteen decisions into a two-player game at seed 404, every legal
    turn hires something -- so the plain sow has nothing in it and neither does Kogge's. A board
    that is going to be played on has to be told that, which is the whole reason this is a
    sentence rather than an empty dictionary.
    """
    from pilgrim.io.board import CannotProject, capture_sow
    from pilgrim.io.transcript import Session

    session = Session.start(player_count=2, seed=404)
    for _ in range(14):
        offered = session.legal()["action"]
        if not offered:
            break
        session.decide("action", offered[0]["decision_id"])

    with pytest.raises(CannotProject) as refused:
        capture_sow(session.state, session.config)
    assert "no legal turn here sows" in str(refused.value), refused.value


@pytest.mark.parametrize("script", [
    pytest.param(script, id=script.name) for script, _ in RECORDERS])
def test_a_refusal_is_still_an_exit_at_the_command_line(script, tmp_path):
    """Falsified by letting the exception out of a script, which prints a traceback at a person.

    The projection raises so a server can answer; the script catches so a person gets a sentence
    and a non-zero exit. Both halves, or the move has taken something away.
    """
    import subprocess
    import sys

    source = script.read_text(encoding="utf-8")
    assert "except CannotProject" in source, (
        "%s does not catch the refusal, so a person gets a traceback" % script.name)
    done = subprocess.run(
        [sys.executable, str(script), "--scenario", "nonesuch-scenario"],
        capture_output=True, text=True, cwd=str(ROOT),
        env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin", "HOME": str(tmp_path)})
    assert done.returncode != 0 and "Traceback" not in done.stderr, done.stderr[-400:]


def _sow_recordings():
    paths = sorted((BOARD / "sow" / "recordings").glob("*.json"))
    assert paths, "no sow recordings found under %s" % (BOARD / "sow" / "recordings")
    return [pytest.param(one, id=one.stem) for one in paths]


@pytest.mark.parametrize("path", _sow_recordings())
def test_a_sow_tree_names_every_offer_it_recorded_and_invents_none(path: pathlib.Path) -> None:
    """Falsified by a tree whose ids are not the turns the engine offers there.

    THE IDS ARE THE WHOLE OF THE JOIN. Since step 4 the page does not work out which turns a walk
    has reached -- it reads the list the node carries -- so a tree naming the wrong ids is a board
    offering the wrong turns, and nothing downstream could tell. The recordings guard in
    tests/action_board/ drives the page against these trees and would agree with a tree that was
    wrong about the engine; this is the half that asks the engine.

    EVERY OFFER APPEARS AND NOTHING ELSE DOES. The union over the nodes is exactly the turns the
    engine offers in that position, less the ones the tree says it left out -- and each id sits at
    a node whose own path is a walk that offer could have taken.

    ONCE PER WALK AND NOT ONCE PER OFFER, which is why the union is compared and not the total: a
    turn reachable by two candidate paths is named at both of their nodes.
    """
    recording = json.loads(path.read_text(encoding="utf-8"))
    scenario = load_scenario(str(_scenario_path(recording["scenario"])))

    # THE POSITIONS THE TREE COVERS, WHICH IS NOT ALWAYS JUST THIS ONE. A tree asked about a
    # start-of-turn relocation projects a position per answer -- the acolyte home from here, from
    # there, or left standing -- and sows from each. So the turns it may name are the turns those
    # positions offer, gathered the way the recorder gathers them.
    positions = [scenario.state]
    if recording.get("start_turn_building") is not None:
        for step in turn_steps(scenario.state, scenario.config):
            if (
                isinstance(step, BuildingRelocationStep)
                and step.building_id == recording["start_turn_building"]
                and step.hire_payment is None
            ):
                positions.append(apply_turn_step(scenario.state, scenario.config, step))
    offered = {
        action_id(one): one
        for state in positions
        for one in legal_actions(state, scenario.config)
        if isinstance(one, FullTurnAction)
    }

    named = {one for node in recording["nodes"].values() for one in node.get("ids", ())}
    assert named <= set(offered), (
        "the tree names %d turns the engine does not offer here: %s"
        % (len(named - set(offered)), sorted(named - set(offered))[:2])
    )

    # A TREE WITH A STAGE PROJECTS POSITIONS OF ITS OWN -- an acolyte comes home before the sow --
    # so its offers are not this position's. The claim that every offer is named holds for a tree
    # that starts where the scenario does.
    staged = any(":" in key for key in recording["nodes"])
    if not staged:
        assert named == set(offered) or recording["turns_left_out"], (
            "the tree leaves %d of the engine's turns unnamed and says it left none out: %s"
            % (len(set(offered) - named), sorted(set(offered) - named)[:2])
        )

    # AND EACH ID SITS WHERE ITS OWN WALK ENDS. The node's path is the walk; an offer named at a
    # node it could not have walked to would be a board lighting tiles the acolytes never touched.
    for key, node in recording["nodes"].items():
        for one in node.get("ids", ()):
            action = offered[one]
            walked = key.split(":")[-1].split("|")[0]
            if not walked:
                continue
            path_here = tuple(int(step) for step in walked.split("/"))
            assert path_here[0] == action.origin, (
                "%s names a turn that lifts from %d" % (key, action.origin)
            )
            assert any(
                path_here[1:] == walk
                for walk in walks_reaching(
                    origin=action.origin,
                    route=action.route,
                    omitted_location=action.sow_route_omitted_location,
                    board=scenario.config.board,
                    with_kogge="kogge" in {
                        action.sow_route_building_id, action.sow_route_secondary_building_id
                    },
                )
            ), "%s names a turn whose walks do not end there: %s" % (key, one)


@pytest.mark.corpus_pin
def test_the_tree_holds_the_turns_that_hire_and_leaves_nothing_out() -> None:
    """Falsified by a wheel that cannot reach a turn because it buys a building.

    THE SOW IS THE SAME SOW WHETHER OR NOT THE TURN HIRES. These turns used to be left out of the
    tree, on the grounds that the hire is asked with the hire press rather than on the wheel --
    true, and beside the point: a leaf that does not name them cannot hand them to the page, and
    since step 4 the page filters on exactly what the leaf names. So a hiring turn left out of the
    tree is a turn the board can no longer reach at all.

    PUTTING THEM BACK CHANGED NOTHING ELSE, which is the measurement this pins: over the 23
    positions in the two corpora that offer a resolution-level hire, the 441 hiring turns are
    named and not one node, lit tile or reach moved.

    THE 23 AND THE 441 ARE ASSERTED because a corpus that stopped offering a hire would make this
    pass while measuring nothing at all.
    """
    positions = hiring = 0
    for path in sorted(SCENARIOS.glob("*.json")) + sorted((SCENARIOS / "playtest").glob("*.json")):
        scenario = load_scenario(str(path))
        hires = [
            one
            for one in legal_actions(scenario.state, scenario.config)
            if isinstance(one, FullTurnAction) and one.hired_building_id is not None
        ]
        if not hires:
            continue
        try:
            recording = capture_sow(scenario.state, scenario.config)
        except CannotProject:
            continue
        positions += 1
        hiring += len(hires)
        named = {one for node in recording["nodes"].values() for one in node.get("ids", ())}
        missing = [action_id(one) for one in hires if action_id(one) not in named]
        assert not missing, (
            "%s offers %d turns that hire and the tree names none of %d of them: %s"
            % (path.name, len(hires), len(missing), missing[:2])
        )
        assert recording["turns_left_out"] == 0, (
            "%s left %d turns out of the tree" % (path.name, recording["turns_left_out"])
        )
    # 21/439 to 24/442: three more positions whose tree holds a hiring turn, which are the three
    # written for the duty-action half of the free hire.
    assert (positions, hiring) == (24, 442), (positions, hiring)


def test_a_sow_is_asked_for_its_walks_once_and_not_once_per_offer(monkeypatch) -> None:
    """Falsified by the tree asking the engine the same question at every node it passes.

    SEVERAL HUNDRED OFFERS SHARE A HANDFUL OF SOWS -- every duty tile and every resolution the
    same walk reaches -- and the tree asks for an offer's walks at every node along it. Asked
    afresh each time, the 318 trees in the two corpora took 6.1 seconds against 0.2 for the
    enumerations they were built from. That is finding 8 of the seam plan.

    COUNTED RATHER THAN TIMED, because a timing test fails on a busy machine and passes on a fast
    one whatever the code does. The question is how many times the engine is asked, and the answer
    is once per distinct sow.
    """
    import pilgrim.io.board.sow as sow_module

    asked = []
    original = sow_module._ENGINE.walks_reaching

    def counted(**named):
        asked.append((named["origin"], tuple(named["route"]), named["omitted_location"]))
        return original(**named)

    monkeypatch.setattr(sow_module._ENGINE, "walks_reaching", counted)

    scenario = load_scenario(str(_scenario_path("cloisters_loop_2p")))
    offers = [
        one
        for one in legal_actions(scenario.state, scenario.config)
        if isinstance(one, FullTurnAction)
    ]
    capture_sow(scenario.state, scenario.config)

    sows = {
        (one.origin, tuple(one.route), one.sow_route_omitted_location)
        for one in offers
    }
    assert len(asked) == len(set(asked)), (
        "the engine was asked about the same sow twice: %d questions for %d sows"
        % (len(asked), len(set(asked)))
    )
    assert set(asked) <= sows and asked, (
        "the engine was asked about a sow this position does not offer"
    )
    assert len(offers) > 10 * len(asked), (
        "this position has too few offers per sow to show the saving: %d offers, %d sows"
        % (len(offers), len(asked))
    )
