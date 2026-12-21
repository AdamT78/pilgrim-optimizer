"""The two moments a building's effect can belong to, and who is able to break the rule.

Dormitory and Inquisition act at the START of a turn and the window shuts when the acolytes are
picked up for the sow. Library acts at the END, after a duty action is selected or a tithe taken.
Those are the cards' own words and they are rules.

WHY THE ENGINE NEEDS NO GUARD FOR THEM, and why the sets are exported anyway. A turn is atomic:
`apply_turn_step` for the step, `apply_action` for the whole turn. There is no engine state in
which the acolytes are up and the turn is unresolved, so `resolution_committed` is only ever asked
about *before the turn* and *after it* and cannot give a wrong answer. A PREVIEW has that middle
state -- that is what a preview is for -- so the board is the only place the rule can be broken,
and these sets exist so that it breaks it with the engine's list rather than a copy.
"""

from __future__ import annotations

import pathlib

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.rules.buildings import (
    END_OF_TURN_BUILDING_IDS,
    SINGLE_ACT_BUILDING_IDS,
    START_OF_TURN_BUILDING_IDS,
)
from pilgrim.rules.building_windows import building_ability_windows
from pilgrim.rules.transition import (
    _WAGON_YARD_SUPPORTED_TARGET_BUILDINGS,
    apply_turn_step,
    turn_steps,
)


def test_the_two_sets_are_disjoint_and_name_real_buildings() -> None:
    """Falsify: put a building in both; name one the catalogue does not have."""
    assert START_OF_TURN_BUILDING_IDS == frozenset({"dormitory", "inquisition"})
    assert END_OF_TURN_BUILDING_IDS == frozenset({"library"})
    assert not (START_OF_TURN_BUILDING_IDS & END_OF_TURN_BUILDING_IDS)

    scenario = load_scenario("scenarios/playtest/dormitory_2p.json")
    catalogue = {building.id for building in scenario.config.buildings.catalogue}
    assert (START_OF_TURN_BUILDING_IDS | END_OF_TURN_BUILDING_IDS) <= catalogue


def test_every_single_act_the_corpus_offers_is_named_in_the_set() -> None:
    """The set says which cards are taken whole; the enumeration says which ones are.

    A STEP IS A SINGLE ACT WHEN IT ASKS NO DIRECTION AND NO AMOUNT. An activation asks nothing
    further at all; a relocation asks only WHERE, which is answered on the board. A trade asks
    which way and how much, and has a row of presses to answer in -- so the Grain Store, the
    Stone Yard, Indulgences and the Brewery are steps and are not acts.

    WHY THE SET CANNOT SIMPLY BE THE ENUMERATION. `turn_steps` answers about a POSITION, and the
    question this set is asked is put by a card whose window has passed -- the Dormitory after
    the acolytes are up -- which is exactly when the enumeration has nothing to offer. So the set
    is written down, and this reads every step in the corpus to keep it honest.

    Falsify: drop a building from the set; put a trade in it; let a new single-act building into
    the engine without naming it.
    """
    import dataclasses

    acted: set[str] = set()
    traded: set[str] = set()
    read = 0
    for path in sorted(pathlib.Path("scenarios").glob("*.json")):
        try:
            scenario = load_scenario(str(path))
            offered = tuple(turn_steps(scenario.state, scenario.config))
        except Exception:                                                 # pragma: no cover
            # A SCENARIO THIS CANNOT OPEN IS COUNTED AS UNREAD, so the totals below cannot
            # quietly shrink into agreement with whatever the set happens to say.
            continue
        read += 1
        for step in offered:
            names = {f.name for f in dataclasses.fields(step)}
            if "direction" in names or "amount" in names:
                traded.add(step.building_id)
            else:
                acted.add(step.building_id)

    assert read > 100, f"only {read} scenarios were read, so this guard proves little"
    assert acted, "the corpus offered no single act at all, so nothing was measured"
    assert acted <= SINGLE_ACT_BUILDING_IDS, (
        "the engine offers a single act for %s, which the set does not name"
        % sorted(acted - SINGLE_ACT_BUILDING_IDS)
    )
    assert not (traded & SINGLE_ACT_BUILDING_IDS), (
        "%s trades and is named as an act" % sorted(traded & SINGLE_ACT_BUILDING_IDS)
    )
    # ---- AND THE SET MAY NAME A CARD THE CORPUS NEVER REACHES, which is the point of it being a
    # set, and each one needs its own reason.
    #
    # LIBRARY acts only once a resolution is committed and no scenario here stands there.
    #
    # THE WAGON YARD IS A DIFFERENT CASE AND THE MORE INTERESTING ONE. It is in the set because its
    # own effect is taken in the card's corner, which is what the set is for -- and it appears in
    # no enumeration because that effect is not a step at all: it is a free hire, carried on the
    # turn it pays for. It cannot be hired either, since paying for the building whose effect is
    # not paying was a move nobody should make. So the corner is the only way to it, and the
    # corpus has nothing to show.
    assert SINGLE_ACT_BUILDING_IDS - acted == frozenset({"library", "wagon_yard"}), (
        "the set names %s beyond what the corpus offers; each one needs a reason"
        % sorted(SINGLE_ACT_BUILDING_IDS - acted)
    )


def test_an_end_of_turn_building_is_offered_only_once_the_resolution_is_committed() -> None:
    """THE HALF OF THE RULE THE ENGINE DOES KEEP, because committing the resolution is a thing it
    can see. Library is offered in the end window and in no other.

    Falsify: offer Library at the beginning; offer it during the sow.
    """
    scenario = load_scenario("scenarios/library_active_city_to_duty_001.json")
    windows = building_ability_windows(
        scenario.state, scenario.config, acting_player=scenario.state.active_player
    )
    offered = {
        name: {a.building_key for a in window.abilities if a.usable and a.reason is None}
        for name, window in windows.items()
    }
    for building_id in END_OF_TURN_BUILDING_IDS:
        assert building_id in offered["end"], f"{building_id} is not offered at the end of a turn"
        assert building_id not in offered["beginning"]
        assert building_id not in offered["sow"]


def test_a_start_of_turn_step_is_refused_once_the_resolution_is_committed() -> None:
    """THE OTHER HALF, as far as the engine can take it. It cannot refuse a step taken after the
    acolytes are up, because that is not a state it has -- but it does refuse one after the turn
    has resolved, and the error says which buildings it is talking about.

    Falsify: drop the `resolution_committed` check; let a start-of-turn step through afterwards.
    """
    import dataclasses

    scenario = load_scenario("scenarios/playtest/dormitory_2p.json")
    state, config = scenario.state, scenario.config
    step = next(
        s for s in turn_steps(state, config)
        if getattr(s, "building_id", None) in START_OF_TURN_BUILDING_IDS
    )
    committed = dataclasses.replace(
        state,
        turn_progress=dataclasses.replace(state.turn_progress, resolution_committed=True),
    )
    with pytest.raises(Exception) as caught:
        apply_turn_step(committed, config, step)
    assert "before resolution" in str(caught.value)


@pytest.mark.parametrize(
    "building_id", sorted(START_OF_TURN_BUILDING_IDS | END_OF_TURN_BUILDING_IDS)
)
def test_widening_the_wagon_yard_has_to_bring_the_window_with_it(building_id: str) -> None:
    """A REVIEW TRIPWIRE, not a rule. The rule is that a window belongs to the building whose
    effect it is, whatever paid for the hire -- the Wagon Yard's free hire does not widen a
    window any more than a wheat does.

    THE RULE CANNOT BE EXERCISED TODAY, which is the only reason this is shaped like an
    exclusion. `_WAGON_YARD_SUPPORTED_TARGET_BUILDINGS` holds nine of the catalogue's
    twenty-four and none of the window buildings is among them, so there is no way to ask the
    engine what a free-hired Dormitory does after the acolytes are up. The absence is a
    limitation, NOT the rule, and it should not be mistaken for one: the card says "hire any
    live building for no fee", so the set is expected to widen.

    WHEN IT DOES, THIS FAILS ON PURPOSE. Whoever widens it has to decide where the window is
    enforced for a free hire, and write the test this one is standing in for. Failing here is the
    intended outcome of a correct change, which is why the message says what to do rather than
    what went wrong.

    Falsify: nothing -- this guards a decision, not a behaviour. It is the same idiom as the
    `_REVIEWED_` tuples in tools/play_server.py.
    """
    if building_id in _WAGON_YARD_SUPPORTED_TARGET_BUILDINGS:
        pytest.fail(
            f"the Wagon Yard can now free-hire {building_id}, whose effect belongs to one moment "
            "of a turn. That is a fine change and this test is not objecting to it -- but the "
            "window has to be enforced on the target rather than on what paid for it, and a test "
            "that exercises it has to replace this one."
        )


def test_no_scenario_offers_a_start_of_turn_step_after_its_turn_resolved() -> None:
    """THE CORPUS AGREES WITH THE RULE, swept rather than argued. If any position offers one of
    these steps with the resolution already committed, the claim above is wrong somewhere.

    Falsify: weaken the gate to a warning; gate on the phase instead of the resolution.
    """
    offending = []
    for path in sorted(pathlib.Path("scenarios").glob("*.json"))[:120]:
        try:
            scenario = load_scenario(str(path))
        except Exception:
            continue
        state = scenario.state
        if not state.turn_progress.resolution_committed:
            continue
        for step in turn_steps(state, scenario.config):
            if getattr(step, "building_id", None) in START_OF_TURN_BUILDING_IDS:
                offending.append((path.name, step.building_id))
    assert not offending, f"start-of-turn steps offered after the resolution: {offending}"
