"""The buildings brief's two engine tables, held against the engine.

THIS FILE EXISTS BECAUSE THE BRIEF WENT WRONG QUIETLY. `ui/board_v2/docs/buildings_brief.md`
carried a table saying four buildings reached a turn in no way at all; three of them had reached
one for months, and two more had joined the step row. Nothing failed, because nothing read it. A
document that describes the engine is a second copy of the engine, and the brief's own rule --
constants named rather than copied -- had been broken by its tables rather than by its prose.

WHAT IS GUARDED IS THE CLAIM AND NOT THE ARITHMETIC. Which mechanism reaches each building, and
which cards a holder can press, are facts about the engine and fail here the day they change. The
per-card counts in section 14 are a dated snapshot: they move when a scenario is added, which is
not a thing going wrong, so they are not asserted.
"""

from __future__ import annotations

import dataclasses
import pathlib
import re

from pilgrim.io.scenarios import load_scenario
from pilgrim.rules import legal_actions
from pilgrim.rules.buildings import (
    HIRE_WINDOW_BUILDING_IDS,
    HIRE_WINDOW_NAMES,
    SINGLE_ACT_BUILDING_IDS,
)
from pilgrim.rules.transition import turn_steps

BRIEF = pathlib.Path("ui/board_v2/docs/buildings_brief.md")
SCENARIOS = pathlib.Path("scenarios")


def _row(table_row_label: str) -> set[str]:
    """The buildings named in one row of a markdown table in the brief."""
    text = BRIEF.read_text(encoding="utf-8")
    found = re.search(r"^\| %s \|[^|]*\| ([^|]*) \|$" % re.escape(table_row_label),
                      text, re.M)
    assert found, "the brief has no table row %r any more" % table_row_label
    return {one.strip() for one in found.group(1).split(",") if one.strip()}


def _measured() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """How each building reaches a turn, and which sources its single-act steps come from."""
    ways: dict[str, set[str]] = {}
    sources: dict[str, set[str]] = {}
    read = 0
    for path in sorted(SCENARIOS.glob("*.json")):
        try:
            scenario = load_scenario(str(path))
            state, config = scenario.state, scenario.config
            actions = list(legal_actions(state, config))
        except Exception:                                                 # pragma: no cover
            continue
        read += 1
        # AND THE END-OF-TURN WINDOW TOO, which no scenario in the corpus stands in: Library acts
        # only once a resolution is committed, so without this it would read as unreachable.
        places = [state, dataclasses.replace(
            state,
            turn_progress=dataclasses.replace(state.turn_progress, resolution_committed=True))]
        for action in actions:
            for field, way in (("hired_building_id", "action"),
                               ("sow_route_building_id", "sow"),
                               ("route_secondary_building_id", "sow"),
                               ("taxation_majority_building_id", "taxation"),
                               # AND THE BUILDING WHOSE EFFECT IS THAT A HIRE COSTS NOTHING, which
                               # is the Wagon Yard and reaches a turn as none of the others: it is
                               # not hired, it is the reason something else was not paid for.
                               ("free_hire_enabler_building_id", "free_hire")):
                named = getattr(action, field, None)
                if named:
                    ways.setdefault(named, set()).add(way)
        for place in places:
            for step in turn_steps(place, config):
                names = {one.name for one in dataclasses.fields(step)}
                kind = ("conversion" if ("direction" in names or "amount" in names)
                        else "relocation" if "selected_position" in names else "activation")
                ways.setdefault(step.building_id, set()).add(kind)
                if kind != "conversion":
                    sources.setdefault(step.building_id, set()).add(step.source)
    assert read > 100, "only %d scenarios were read, so this guard proves little" % read
    return ways, sources


def test_the_briefs_table_of_mechanisms_is_the_engines() -> None:
    """Falsify: move a building between rows; add one to the engine and not to the table."""
    ways, _ = _measured()
    for label, way in (
        ("a step that asks nothing further", "activation"),
        ("a step that asks **where**", "relocation"),
        ("a step that asks **which way and how much**", "conversion"),
        ("a field on the duty action", "action"),
        ("a field on the sow", "sow"),
        ("a field on the taxation", "taxation"),
        ("the enabler of a free hire", "free_hire"),
    ):
        engine = {building for building, how in ways.items() if way in how}
        assert _row(label) == engine, (
            "the brief's %r row says %s and the engine says %s"
            % (label, sorted(_row(label)), sorted(engine)))


def test_the_brief_says_which_holders_can_press_the_bolt() -> None:
    """The four cards whose bolt can never light, which is section 14's first item.

    A HOLDER'S BOLT IS LIVE ONLY WHERE THE ENGINE OFFERS THE STEP FROM `own_active`. The four
    hired modifiers are labelled with a hired source wherever they are offered, so their holder's
    corner is grey for the whole of every game -- and the day one of them is offered from
    own_active, that stops being true and this says so.

    Falsify: move a card between the two lists; let the engine offer a modifier from own_active
    without the brief noticing.
    """
    _, sources = _measured()
    can = {building for building, where in sources.items() if "own_active" in where}
    # ---- AND EVERY CARD A HOLDER CAN PRESS CARRIES A BOLT TO PRESS. A card offered from
    # own_active and left out of the set would be an effect with no control at all, which is the
    # state the Guild was in before the bolt existed.
    assert can <= set(SINGLE_ACT_BUILDING_IDS), (
        "%s is offered to its holder and carries no bolt"
        % sorted(can - set(SINGLE_ACT_BUILDING_IDS)))
    cannot = set(SINGLE_ACT_BUILDING_IDS) - can
    assert can == {"guild", "pulpit", "dormitory", "inquisition", "library"}, (
        "which holders can press their own card has changed: %s" % sorted(can))
    assert cannot == {"bank", "customs_house", "scriptorium", "wagon_yard"}, (
        "which holders see a bolt that can never light has changed: %s" % sorted(cannot))

    text = BRIEF.read_text(encoding="utf-8")
    for building in cannot:
        assert re.search(r"^\| %s \| \*\*0\*\* \|" % building, text, re.M), (
            "%s cannot press its own bolt and the brief's table does not say so" % building)
    for building in can:
        assert re.search(r"^\| %s \| [1-9]" % building, text, re.M), (
            "%s can press its own bolt and the brief's table says it cannot" % building)


def test_the_brief_counts_the_hire_windows_the_way_the_engine_does() -> None:
    """Falsify: change a window's membership and leave the sentence; print the old numbers."""
    text = BRIEF.read_text(encoding="utf-8")
    said = re.search(r"\*\*(\d+) before the sow, (\d+) after it, (\d+) at the end of\s+the turn",
                     text)
    assert said, "the brief no longer says how many buildings each window holds"
    engine = tuple(len(HIRE_WINDOW_BUILDING_IDS[name]) for name in HIRE_WINDOW_NAMES)
    assert tuple(int(one) for one in said.groups()) == engine, (
        "the brief counts %s and the engine holds %s" % (said.groups(), engine))
