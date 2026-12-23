"""A turn can say which of its buildings were HIRED, which `used_buildings` cannot.

WHY THE TWO SETS ARE NOT THE SAME QUESTION. `used_buildings` answers "may this be used again",
and it has to take what it is given: a building used through a turn step must not be usable
twice. This answers whose options are wider because of a building -- the second half of "in
effect", beside ownership -- which is what a board needs to draw a player's own turn.

AND THE SETS DO NOT NEST, WHICH IS THE PART THAT SURPRISED. An allocation hire records the hire
and does not mark the building used. The first version of this file asserted a subset and the
assertion was wrong, not the engine; what is asserted here instead is that each set holds what
belongs to it and that neither is a copy of the other.
"""

from __future__ import annotations

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import EndTurnAction
from pilgrim.model.enums import EventType, TurnResolutionType
from pilgrim.rules.transition import apply_action, apply_turn_step, legal_actions, turn_steps

# A building the active player OWNS, used through a turn step. Nobody is paid and nothing is
# borrowed, so this is the case that tells the two sets apart.
OWNED = "scenarios/grain_store_active_sell_wheat_001.json"
# And a position where the same player may hire one they do not own.
HIRE = "scenarios/allocation_hire_infirmary_chapter_house_bank_001.json"


def _use_the_owned_building():
    scenario = load_scenario(OWNED)
    step = turn_steps(scenario.state, scenario.config)[0]
    return scenario, apply_turn_step(scenario.state, scenario.config, step)


def test_using_a_building_you_own_is_not_hiring_it() -> None:
    """THE WHOLE POINT, IN ONE SCENARIO. Grain Store is on the player's own board, so using it
    costs nobody anything and borrows nothing. `used_buildings` must take it, because it may not
    be used again this turn; the hired set must not, because nothing was hired.

    Falsify: derive the hired set from used_buildings; count any building event as a hire.
    """
    _scenario, after = _use_the_owned_building()
    assert after.turn_progress.used_buildings == frozenset({"grain_store"})
    assert after.turn_progress.hired_buildings == frozenset(), (
        "using a building the player owns was recorded as hiring it, so the two sets are one "
        "set wearing two names"
    )


def test_an_allocation_hire_is_recorded_although_it_marks_nothing_used() -> None:
    """THE CASE A STORED FIELD MISSED, AND THE REASON THIS IS DERIVED.

    The first attempt kept a set beside `used_buildings`, written where the full-turn transition
    folds its route and bank hires in. That covered those two and was empty here: `used_buildings`
    is written at seven places, hire events are built at a dozen, and the two do not line up. The
    one thing every hire does is emit BUILDING_HIRED, so that is what this reads.

    IT ALSO PINS THE ASYMMETRY RATHER THAN HIDING IT. This hire leaves `used_buildings` empty.
    Whether that is right -- whether Chapter House may be hired twice in one turn -- is a rules
    question, and this test states the behaviour so that changing it has to be deliberate.

    Falsify: read the hires from `used_buildings`; stop emitting BUILDING_HIRED; record the hire
    somewhere the turn does not keep.
    """
    scenario = load_scenario(HIRE)
    hires = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.resolution is TurnResolutionType.ALLOCATION
        and action.hired_building_id == "chapter_house"
    ]
    assert hires, "the hire scenario offers no chapter_house hire, so this proves nothing"

    applied = apply_action(scenario.state, hires[0], scenario.config)
    progress = applied.state.turn_progress

    assert progress.hired_buildings == frozenset({"chapter_house"})
    assert progress.used_buildings == frozenset(), (
        "an allocation hire now marks the building used; that may well be right, but it is a "
        "change of rule and this test is where it should be argued"
    )
    # THE HIRER IS THE ACTIVE PLAYER AND IS NOT RECORDED. A turn has one, so the set plus
    # `active_player` is the whole of "hired by whom"; a map from building to seat would be a
    # second place for the same fact to go stale.
    assert applied.state.active_player == scenario.state.active_player


def test_the_set_is_read_from_the_turn_s_own_events() -> None:
    """DERIVED, SO IT CANNOT DRIFT FROM THE EVENT THAT CAUSED IT.

    This is what buys correctness for hire paths that do not exist yet: a new one emits the same
    event through the same builder and appears here without anybody remembering to add it.

    Falsify: store the set instead; read it from the resolution's events rather than the turn's.
    """
    scenario = load_scenario(HIRE)
    action = next(
        a
        for a in legal_actions(scenario.state, scenario.config)
        if a.resolution is TurnResolutionType.ALLOCATION and a.hired_building_id == "chapter_house"
    )
    progress = apply_action(scenario.state, action, scenario.config).state.turn_progress
    from_events = frozenset(
        str(dict(event.details)["building_id"])
        for event in progress.events
        if event.event_type is EventType.BUILDING_HIRED
    )
    assert from_events, "the turn kept no hire event, so this proves nothing"
    assert progress.hired_buildings == from_events


def test_the_turn_boundary_empties_it() -> None:
    """IT EMPTIES FOR FREE, because the boundary builds a fresh TurnProgress rather than
    clearing one and the events go with it. Worth a test anyway: that is exactly the kind of
    thing that stays true until somebody writes a clearing branch and lists the fields by hand.

    Falsify: carry turn_progress across the boundary; keep the events and clear only the rest.

    WHAT IS EMPTIED IS THE TURN THAT ENDED, not the record of the turn that begins. A seat handed a
    turn it cannot sow has it spent by the acolyte shortage rule at once, and the fixtures here
    have placeholder second seats with no acolytes anywhere -- so the new turn's record may already
    hold that seat's own Oblate. Nothing of the turn that ended may survive, which is the claim,
    and it is made of the actor each event belongs to.
    """
    scenario, state = _use_the_owned_building()
    action = next(iter(legal_actions(state, scenario.config)))
    resolution = apply_action(state, action, scenario.config)
    acted = resolution.state.active_player
    ended = apply_action(resolution.state, EndTurnAction(), scenario.config)
    assert ended.state.turn_progress.used_buildings == frozenset()
    assert ended.state.turn_progress.hired_buildings == frozenset()
    carried = ended.state.turn_progress.events
    assert all(event.actor is not acted for event in carried), carried
    assert all(event.action_id == "oblate" for event in carried), carried


def test_nothing_new_is_serialised_and_a_scenario_still_round_trips() -> None:
    """A DERIVED SET NEEDS NO FIELD IN THE LOG AND NONE IN A SCENARIO, which is most of why it
    is derived. The events are already written and already read, so a state that round-trips
    keeps its hires without a line of io code knowing they exist.

    Falsify: add a hired_buildings key to the record and let the two disagree.
    """
    from pilgrim.io.logs import state_to_record

    scenario = load_scenario(HIRE)
    action = next(
        a
        for a in legal_actions(scenario.state, scenario.config)
        if a.resolution is TurnResolutionType.ALLOCATION and a.hired_building_id == "chapter_house"
    )
    state = apply_action(scenario.state, action, scenario.config).state
    record = state_to_record(state)
    assert "hired_buildings" not in record["turn_progress"], (
        "the log writes a derived set as if it were state, so the two can now disagree"
    )
    assert state.turn_progress.hired_buildings == frozenset({"chapter_house"})
