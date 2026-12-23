"""The ACOLYTE SHORTAGE rule and the Oblate that answers it.

"If, at the start of a player's turn, they have no acolytes in the city or on Duties and therefore
cannot execute the move element of their turn, they must 'Oblate'. Either, move 1 acolyte from the
abbey to the city, or, if the abbey is empty, move 1 serf from the village to the abbey, paying no
grain. This ends their turn."

Every claim below is measured from the engine rather than described.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import (
    EndTurnAction,
    FullTurnAction,
    OblateAction,
    action_summary,
    action_summary_for_players,
)
from pilgrim.model.enums import EventType
from pilgrim.io.board import oblate_in_progress
from pilgrim.io.event_text import format_event_for_players
from pilgrim.rules.shortage import (
    CITY_POSITION,
    OBLATE_MISSION,
    OBLATE_NOBODY,
    OBLATE_ORDAIN,
    oblate_outcome,
    seat_is_short,
)
from pilgrim.rules.transition import (
    TransitionValidationError,
    apply_action,
    legal_actions,
    turn_steps,
    turn_was_an_oblate,
)

SHORT_SCENARIO = "scenarios/scoring_resources_001.json"
STOCKED_SCENARIO = "scenarios/scriptorium_active_majority_selected_duty_001.json"
# The six that offer anything at all to a seat with nobody in the City or on a Duty, measured by
# holding each of the 24 in turn. The player board holds six, which is exactly these six.
BUILDINGS_THAT_ACT_IN_A_SHORTAGE = (
    "brewery",
    "grain_store",
    "guild",
    "indulgences",
    "pulpit",
    "stone_yard",
)


def _seat(abbey: int, village: int, *, wheat: int | None = None, buildings: tuple[str, ...] = ()):
    """A seat with nobody in the City or on a Duty, and the abbey/village stock asked for."""
    scenario = load_scenario(SHORT_SCENARIO)
    seat = scenario.state.active_player
    player_state = scenario.state.players[seat]
    resources = player_state.resources
    if wheat is not None:
        resources = replace(resources, wheat=wheat)
    updated = replace(
        player_state,
        resources=resources,
        workforce=replace(player_state.workforce, abbey=abbey, village=village),
        player_board_slots=replace(
            player_state.player_board_slots, active_buildings=frozenset(buildings)
        ),
    )
    return scenario, scenario.state.with_player_state(seat, updated), seat


def _workforce(state, seat):
    workforce = state.players[seat].workforce
    return workforce.mancala_total, workforce.abbey, workforce.village


def test_a_seat_with_nobody_in_the_city_or_on_a_duty_is_short_and_a_stocked_one_is_not() -> None:
    _scenario, state, seat = _seat(abbey=3, village=3)
    assert seat_is_short(state.players[seat]) is True

    stocked = load_scenario(STOCKED_SCENARIO)
    assert stocked.state.players[stocked.state.active_player].workforce.mancala_total > 0
    assert seat_is_short(stocked.state.players[stocked.state.active_player]) is False


def test_committed_acolytes_do_not_answer_the_shortage() -> None:
    """A seat with acolytes at the alms table still cannot sow, so it is still short."""
    scenario, state, seat = _seat(abbey=0, village=0)
    player_state = state.players[seat]
    committed = replace(player_state.workforce.committed, alms_table=4)
    state = state.with_player_state(
        seat, replace(player_state, workforce=replace(player_state.workforce, committed=committed))
    )
    assert state.players[seat].workforce.committed_total == 4
    assert seat_is_short(state.players[seat]) is True
    assert [type(action).__name__ for action in legal_actions(state, scenario.config)] == [
        "OblateAction"
    ]


def test_a_short_seat_is_offered_the_oblate_and_nothing_else() -> None:
    for abbey, village in ((1, 0), (0, 1), (0, 0), (2, 2)):
        scenario, state, _seat_id = _seat(abbey=abbey, village=village)
        offers = legal_actions(state, scenario.config)
        assert len(offers) == 1, (abbey, village, offers)
        assert isinstance(offers[0], OblateAction)
        assert not any(isinstance(action, FullTurnAction) for action in offers)
        assert not any(isinstance(action, EndTurnAction) for action in offers)


def test_an_acolyte_in_the_abbey_goes_to_the_city_and_the_village_is_not_touched() -> None:
    """To THE CITY, which is position 0 -- a total on the mancala does not say where."""
    scenario, state, seat = _seat(abbey=2, village=2)
    assert oblate_outcome(state.players[seat]) == OBLATE_MISSION
    result = apply_action(state, OblateAction(), scenario.config)
    assert _workforce(result.state, seat) == (1, 1, 2)
    mancala = result.state.players[seat].workforce.mancala
    assert mancala[CITY_POSITION] == 1
    assert sum(mancala[CITY_POSITION + 1 :]) == 0, "the acolyte landed on a Duty, not the City"


def test_an_empty_abbey_takes_a_serf_as_far_as_the_abbey_and_no_further() -> None:
    """The serf lands in the ABBEY. The seat is still short, which is the two-turn recovery."""
    scenario, state, seat = _seat(abbey=0, village=2)
    assert oblate_outcome(state.players[seat]) == OBLATE_ORDAIN
    result = apply_action(state, OblateAction(), scenario.config)
    assert _workforce(result.state, seat) == (0, 1, 1)
    assert seat_is_short(result.state.players[seat]) is True


def test_an_empty_abbey_costs_two_turns_played_through_a_real_round() -> None:
    """Not asserted from the rule -- played, so that the second turn is a real second turn.

    THE RULE IS COUNTED, NOT THE PRESS, and the two are no longer the same thing. This position is
    loaded mid-turn with a short seat, so its first Oblate comes through the action door -- the
    only door a constructed position has. The second comes through the funnel, applied the moment
    the seat is handed its next turn, with nothing pressed. Both are the same rule through the same
    `apply_oblate`, so what this counts is ACOLYTE_SHORTAGE events: two of them, for the same seat,
    on two different turns.
    """
    scenario, state, seat = _seat(abbey=0, village=1)
    oblate_turns = []
    for _step in range(40):
        if state.game_over:
            break
        offers = legal_actions(state, scenario.config)
        assert offers, "a position with nothing on offer"
        result = apply_action(state, offers[0], scenario.config)
        for event in result.events:
            if event.event_type is EventType.ACOLYTE_SHORTAGE and event.actor is seat:
                oblate_turns.append(result.state.timing.absolute_turn)
        state = result.state
        if state.players[seat].workforce.mancala_total > 0:
            break
    assert len(oblate_turns) == 2, oblate_turns
    assert oblate_turns[0] != oblate_turns[1], "both Oblates landed inside one turn"
    assert _workforce(state, seat) == (1, 0, 0)
    assert state.players[seat].workforce.mancala[CITY_POSITION] == 1


def test_a_seat_handed_a_turn_it_cannot_sow_finds_the_turn_already_spent() -> None:
    """The rule is compulsory, so it is not offered: no Oblate is ever pressed in played order.

    The seat here ends a turn and is handed the next one short. It should arrive at the end of that
    turn, not at the start of it, with the movement already in the record.
    """
    # An empty abbey AND village, so the seat is still short when its next turn arrives -- with a
    # stocked abbey the first Oblate would fix the shortage and this would pass by never testing
    # the funnel at all.
    scenario, state, seat = _seat(abbey=0, village=0)
    state = apply_action(state, OblateAction(), scenario.config).state
    pressed = []
    state = apply_action(state, EndTurnAction(), scenario.config).state
    while not state.game_over and state.active_player is not seat:
        action = legal_actions(state, scenario.config)[0]
        pressed.append(type(action).__name__)
        state = apply_action(state, action, scenario.config).state

    assert state.active_player is seat
    assert seat_is_short(state.players[seat]) is True
    # Arrived at the END of the turn rather than the start of it, with nothing pressed to get here.
    assert turn_was_an_oblate(state) is True
    assert state.turn_progress.resolution_committed is True
    assert turn_steps(state, scenario.config) == ()
    assert [type(action).__name__ for action in legal_actions(state, scenario.config)] == [
        "EndTurnAction"
    ]
    assert "OblateAction" not in pressed


def test_nobody_to_oblate_with_moves_nobody_and_still_offers_the_press() -> None:
    """The branch the rulebook does not give. The turn is skipped; it is not a dead end."""
    scenario, state, seat = _seat(abbey=0, village=0)
    assert oblate_outcome(state.players[seat]) == OBLATE_NOBODY
    before = _workforce(state, seat)
    result = apply_action(state, OblateAction(), scenario.config)
    assert _workforce(result.state, seat) == before
    assert [type(action).__name__ for action in legal_actions(result.state, scenario.config)] == [
        "EndTurnAction"
    ]


def test_the_oblate_is_free_and_a_seat_with_no_wheat_can_still_make_it() -> None:
    """"Paying no grain" is the clause that matters: an ordination step refuses at zero wheat."""
    for abbey, village, expected in (
        (1, 0, OBLATE_MISSION),
        (0, 1, OBLATE_ORDAIN),
    ):
        scenario, state, seat = _seat(abbey=abbey, village=village, wheat=0)
        assert state.players[seat].resources.wheat == 0
        assert oblate_outcome(state.players[seat]) == expected
        result = apply_action(state, OblateAction(), scenario.config)
        assert result.state.players[seat].resources.wheat == 0
        assert result.state.players[seat].resources == state.players[seat].resources


def test_the_turn_still_waits_for_the_confirm_press() -> None:
    scenario, state, _seat_id = _seat(abbey=1, village=0)
    result = apply_action(state, OblateAction(), scenario.config)
    assert result.state.turn_progress.resolution_committed is True
    offers = legal_actions(result.state, scenario.config)
    assert [type(action).__name__ for action in offers] == ["EndTurnAction"]
    apply_action(result.state, offers[0], scenario.config)


def test_an_oblate_shuts_the_end_of_turn_window_for_every_building() -> None:
    """The rule ends the turn, so nothing may be used or hired after it -- not the Library alone.

    Held here are the six buildings that offer a short seat anything BEFORE the Oblate, found by
    holding each of the twenty-four in turn: the four conversions, the Guild and the Pulpit. If one
    of them could still act after the Oblate, the turn would not have ended.
    """
    for abbey, village in ((1, 0), (0, 1), (0, 0)):
        scenario, state, _seat_id = _seat(
            abbey=abbey, village=village, buildings=BUILDINGS_THAT_ACT_IN_A_SHORTAGE
        )
        result = apply_action(state, OblateAction(), scenario.config)
        assert turn_was_an_oblate(result.state) is True
        assert turn_steps(result.state, scenario.config) == ()


def test_a_turn_that_was_not_an_oblate_is_not_read_as_one() -> None:
    scenario = load_scenario(STOCKED_SCENARIO)
    assert turn_was_an_oblate(scenario.state) is False
    action = next(
        action
        for action in legal_actions(scenario.state, scenario.config)
        if isinstance(action, FullTurnAction)
    )
    after = apply_action(scenario.state, action, scenario.config).state
    assert turn_was_an_oblate(after) is False


def test_a_start_of_turn_building_cannot_rescue_a_shortage() -> None:
    """Pinned rather than left as a happy accident.

    The Dormitory brings an acolyte back from a Duty and a short seat has none on Duties; the
    Inquisition sends one out of the City and a short seat has none in the City. So neither can
    fire, and there is no ordering question between them and the Oblate.
    """
    for held in (("dormitory",), ("inquisition",), ("dormitory", "inquisition")):
        for abbey, village in ((1, 0), (0, 1), (0, 0), (2, 2)):
            scenario, state, _seat_id = _seat(abbey=abbey, village=village, buildings=held)
            assert turn_steps(state, scenario.config) == (), (held, abbey, village)


def test_the_oblate_is_refused_where_it_is_not_the_rule() -> None:
    stocked = load_scenario(STOCKED_SCENARIO)
    with pytest.raises(TransitionValidationError, match="no acolytes in the City or on a Duty"):
        apply_action(stocked.state, OblateAction(), stocked.config)

    scenario, state, _seat_id = _seat(abbey=1, village=0)
    committed = apply_action(state, OblateAction(), scenario.config).state
    with pytest.raises(TransitionValidationError, match="committed resolution"):
        apply_action(committed, OblateAction(), scenario.config)


def test_the_event_says_which_of_the_three_it_was_and_the_action_does_not() -> None:
    scenario, _state, _seat_id = _seat(abbey=1, village=0)
    # Neither voice names the movement, because the action does not carry it: the rule reads the
    # outcome off the abbey when it is applied, so a sentence built from the action alone would
    # have to guess. The movement is said by the event below.
    assert action_summary(OblateAction(), scenario.config) == "Oblate"
    spoken = action_summary_for_players(
        OblateAction(), scenario.config, actor=scenario.state.active_player
    )
    assert "oblated" in spoken
    assert "Abbey" not in spoken and "Village" not in spoken

    said = {}
    for abbey, village, outcome in (
        (1, 0, OBLATE_MISSION),
        (0, 1, OBLATE_ORDAIN),
        (0, 0, OBLATE_NOBODY),
    ):
        scenario, state, _seat_id = _seat(abbey=abbey, village=village)
        result = apply_action(state, OblateAction(), scenario.config)
        event = next(
            event
            for event in result.events
            if event.event_type is EventType.ACOLYTE_SHORTAGE
        )
        assert dict(event.details)["outcome"] == outcome
        sentence = format_event_for_players(event, scenario.config)
        assert sentence is not None
        said[outcome] = sentence

    assert "Abbey to the City" in said[OBLATE_MISSION]
    assert "Village to the Abbey" in said[OBLATE_ORDAIN]
    assert "skipped" in said[OBLATE_NOBODY]
    assert len(set(said.values())) == 3


def test_the_board_is_told_which_oblate_spent_the_turn() -> None:
    """The page cannot work it out: which movement the rule chose depends on the abbey."""
    for abbey, village, outcome in (
        (1, 0, OBLATE_MISSION),
        (0, 1, OBLATE_ORDAIN),
        (0, 0, OBLATE_NOBODY),
    ):
        scenario, state, _seat_id = _seat(abbey=abbey, village=village)
        assert oblate_in_progress(state) is None, "an unspent turn reports an Oblate"
        after = apply_action(state, OblateAction(), scenario.config).state
        assert oblate_in_progress(after) == outcome

    stocked = load_scenario(STOCKED_SCENARIO)
    assert oblate_in_progress(stocked.state) is None
