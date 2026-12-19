from __future__ import annotations

from dataclasses import replace

from pilgrim.io.board.seats import capture_seats
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.enums import EventType, PlayerId, TurnPhase, TurnResolutionType
from pilgrim.model.resources import Resources
from pilgrim.model.state import GameState, PlayerState
from pilgrim.model.workforce import Workforce
from pilgrim.rules.ordination import (
    ORDINATION_ABBEY_EMPTY,
    ORDINATION_MISSION,
    ORDINATION_NO_WHEAT,
    ORDINATION_ORDAIN,
    ORDINATION_STEP_TYPES,
    ORDINATION_VILLAGE_EMPTY,
    legal_ordination_steps,
    ordination_step_refusal,
)
from pilgrim.rules.transition import apply_action, legal_actions


def test_ordination_legal_actions_include_ordain_when_village_and_wheat_available() -> None:
    scenario = load_scenario("scenarios/ordination_ordain_001.json")
    actions = legal_actions(scenario.state, scenario.config)
    ordination_actions = [
        action for action in actions if action.resolution is TurnResolutionType.ORDINATION
    ]

    assert len(ordination_actions) == 1
    assert ordination_actions[0].ordination_steps == ("ordain",)
    assert any(action.resolution is TurnResolutionType.TITHE for action in actions)


def test_ordination_legal_actions_include_mission_when_abbey_and_wheat_available() -> None:
    scenario = load_scenario("scenarios/ordination_mission_001.json")
    actions = legal_actions(scenario.state, scenario.config)
    ordination_actions = [
        action for action in actions if action.resolution is TurnResolutionType.ORDINATION
    ]

    assert len(ordination_actions) == 1
    assert ordination_actions[0].ordination_steps == ("mission",)


def test_ordination_legal_actions_allow_ordain_then_mission_with_duty_value_two() -> None:
    scenario = load_scenario("scenarios/ordination_ordain_then_mission_001.json")
    actions = legal_actions(scenario.state, scenario.config)
    ordination_actions = [
        action for action in actions if action.resolution is TurnResolutionType.ORDINATION
    ]
    step_sequences = {action.ordination_steps for action in ordination_actions}

    assert ordination_actions
    assert ordination_actions[0].ordination_steps == ("ordain", "mission")
    assert ("ordain",) in step_sequences
    assert ("ordain", "mission") in step_sequences
    assert ("mission",) not in step_sequences
    assert all(len(action.ordination_steps) <= 2 for action in ordination_actions)


def test_ordination_two_step_actions_require_two_wheat() -> None:
    scenario = load_scenario("scenarios/ordination_ordain_then_mission_001.json")
    player_one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    reduced_wheat_state = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        replace(
            player_one,
            resources=Resources(
                stone=player_one.resources.stone,
                silver=player_one.resources.silver,
                wheat=1,
            ),
        ),
    )
    actions = legal_actions(reduced_wheat_state, scenario.config)
    ordination_actions = [
        action for action in actions if action.resolution is TurnResolutionType.ORDINATION
    ]

    assert ordination_actions
    assert all(len(action.ordination_steps) == 1 for action in ordination_actions)
    assert all(action.ordination_steps != ("ordain", "mission") for action in ordination_actions)


def test_ordination_legal_actions_generate_none_when_wheat_is_zero() -> None:
    scenario = load_scenario("scenarios/ordination_insufficient_wheat_001.json")
    actions = legal_actions(scenario.state, scenario.config)

    assert not any(action.resolution is TurnResolutionType.ORDINATION for action in actions)
    assert any(action.resolution is TurnResolutionType.TITHE for action in actions)


def _seat(*, wheat: int, village: int, abbey: int) -> PlayerState:
    """One seat's stocks and people, with nothing else about it that these rules read."""
    scenario = load_scenario("scenarios/ordination_ordain_then_mission_001.json")
    had = scenario.state.player_state(PlayerId.PLAYER_ONE)
    return replace(
        had,
        resources=Resources(stone=had.resources.stone, silver=had.resources.silver, wheat=wheat),
        workforce=replace(had.workforce, village=village, abbey=abbey),
    )


def test_a_step_that_cannot_be_taken_says_which_lack_stopped_it() -> None:
    """The board greys a picture and has to say why; the reason is the engine's to give.

    THE WHEAT STOPS BOTH AND IS NAMED FIRST. A seat that cannot afford either step is not told
    its Village is empty -- that would point at the wrong lack, and the Village may be full.
    """
    assert ordination_step_refusal(_seat(wheat=2, village=1, abbey=1), ORDINATION_ORDAIN) is None
    assert ordination_step_refusal(_seat(wheat=2, village=1, abbey=1), ORDINATION_MISSION) is None

    no_wheat = _seat(wheat=0, village=4, abbey=4)
    assert ordination_step_refusal(no_wheat, ORDINATION_ORDAIN) == ORDINATION_NO_WHEAT
    assert ordination_step_refusal(no_wheat, ORDINATION_MISSION) == ORDINATION_NO_WHEAT

    empty_village = _seat(wheat=2, village=0, abbey=3)
    assert ordination_step_refusal(empty_village, ORDINATION_ORDAIN) == ORDINATION_VILLAGE_EMPTY
    assert ordination_step_refusal(empty_village, ORDINATION_MISSION) is None

    empty_abbey = _seat(wheat=2, village=3, abbey=0)
    assert ordination_step_refusal(empty_abbey, ORDINATION_MISSION) == ORDINATION_ABBEY_EMPTY
    assert ordination_step_refusal(empty_abbey, ORDINATION_ORDAIN) is None


def test_a_step_is_legal_exactly_when_there_is_nothing_to_say_against_it() -> None:
    """One rule, read two ways, held together here rather than hoped about in two docstrings.

    `legal_ordination_steps` is WRITTEN from the refusal, so this cannot fail while that stays
    true -- which is the point: the day somebody answers "whether" somewhere else, this is what
    notices. Every combination of the three stocks that matters is walked, including the ones no
    scenario in the corpus holds.
    """
    for wheat in (0, 1, 2):
        for village in (0, 1, 2):
            for abbey in (0, 1, 2):
                seat = _seat(wheat=wheat, village=village, abbey=abbey)
                legal = legal_ordination_steps(seat)
                for step in ORDINATION_STEP_TYPES:
                    refused = ordination_step_refusal(seat, step)
                    assert (refused is None) == (step in legal), (
                        "%s is %s and its refusal is %r at wheat=%d village=%d abbey=%d"
                        % (step, "legal" if step in legal else "refused", refused,
                           wheat, village, abbey))
                assert legal == tuple(
                    step for step in ORDINATION_STEP_TYPES if step in legal
                ), "the legal steps came back out of the table's own order: %s" % (legal,)


def test_a_refusal_is_asked_only_of_a_step_this_game_has() -> None:
    """A typo gets an answer or an error, and an answer would be a silent grey picture."""
    try:
        ordination_step_refusal(_seat(wheat=2, village=2, abbey=2), "pray")
    except ValueError:
        return
    raise AssertionError("an unknown step was given a refusal rather than refused outright")


def test_the_board_payload_carries_the_lack_for_every_seat() -> None:
    """The board greys a picture from this, so the payload has to say it for whoever is drawn.

    EVERY SEAT AND NOT THE ACTING ONE ALONE, as every other number in that payload is: the panel
    draws whichever seat is being looked at, and the picker can be moved.

    AND IT IS THE RULE'S OWN ANSWER AND NOT A COPY. Asked here of both ends for every seat, so
    a projection that started deciding this for itself is caught by the one thing that would
    not notice otherwise -- the board, which only ever sees the payload.
    """
    scenario = load_scenario("scenarios/ordination_ordain_then_mission_001.json")
    payload = capture_seats(scenario.state, scenario.config)

    assert payload["seats"], "the payload carries no seats at all"
    for row in payload["seats"]:
        player_state = scenario.state.player_state(PlayerId(row["seat"]))
        said = row["ordination"]
        assert set(said) == set(ORDINATION_STEP_TYPES), (
            "seat %d is answered for %s and the game has %s"
            % (row["seat"], sorted(said), sorted(ORDINATION_STEP_TYPES)))
        for step in ORDINATION_STEP_TYPES:
            assert said[step] == ordination_step_refusal(player_state, step), (
                "seat %d's %s reads %r in the payload and %r in the rule"
                % (row["seat"], step, said[step],
                   ordination_step_refusal(player_state, step)))


def test_the_payload_names_an_empty_abbey_for_the_seat_that_has_one() -> None:
    """And it is not all nulls, which is the way the guard above could pass saying nothing."""
    scenario = load_scenario("scenarios/ordination_ordain_then_mission_001.json")
    emptied = scenario.state.with_player_state(
        PlayerId.PLAYER_ONE,
        _seat(wheat=2, village=1, abbey=0),
    )
    row = capture_seats(emptied, scenario.config)["seats"][0]

    assert row["ordination"]["mission"] == ORDINATION_ABBEY_EMPTY, (
        "a seat with nobody in the Abbey is not told so: %r" % (row["ordination"],))
    assert row["ordination"]["ordain"] is None, (
        "the step that seat CAN take came back refused: %r" % (row["ordination"],))


def test_apply_ordination_ordain_updates_village_abbey_wheat_and_recall() -> None:
    scenario = load_scenario("scenarios/ordination_ordain_001.json")
    before_total = scenario.state.total_acolytes(PlayerId.PLAYER_ONE)
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_action(scenario.state, action, scenario.config)
    after_player = result.state.player_state(PlayerId.PLAYER_ONE)
    ordination_events = [event for event in result.events if event.event_type is EventType.ORDINATION]

    assert action.resolution is TurnResolutionType.ORDINATION
    assert action.ordination_steps == ("ordain",)
    assert after_player.workforce.village == 0
    assert after_player.workforce.abbey == 1
    assert after_player.resources.wheat == 0
    assert result.state.player_vector(PlayerId.PLAYER_ONE)[6] == 0
    assert after_player.workforce.mancala[0] == 1
    assert len(ordination_events) == 1
    assert dict(ordination_events[0].details)["step"] == "ordain"
    assert before_total == result.state.total_acolytes(PlayerId.PLAYER_ONE)


def test_apply_ordination_mission_updates_abbey_city_wheat_and_recall() -> None:
    scenario = load_scenario("scenarios/ordination_mission_001.json")
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_action(scenario.state, action, scenario.config)
    after_player = result.state.player_state(PlayerId.PLAYER_ONE)
    ordination_events = [event for event in result.events if event.event_type is EventType.ORDINATION]

    assert action.resolution is TurnResolutionType.ORDINATION
    assert action.ordination_steps == ("mission",)
    assert after_player.workforce.abbey == 0
    assert after_player.resources.wheat == 0
    assert after_player.workforce.mancala[0] == 2
    assert result.state.player_vector(PlayerId.PLAYER_ONE)[6] == 0
    assert len(ordination_events) == 1
    assert dict(ordination_events[0].details)["step"] == "mission"


def test_apply_ordination_ordain_then_mission_chains_newly_ordained_acolyte() -> None:
    scenario = load_scenario("scenarios/ordination_ordain_then_mission_001.json")
    before_total = scenario.state.total_acolytes(PlayerId.PLAYER_ONE)
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_action(scenario.state, action, scenario.config)
    after_player = result.state.player_state(PlayerId.PLAYER_ONE)
    ordination_steps = [
        dict(event.details)["step"]
        for event in result.events
        if event.event_type is EventType.ORDINATION
    ]

    assert action.resolution is TurnResolutionType.ORDINATION
    assert action.ordination_steps == ("ordain", "mission")
    assert ordination_steps == ["ordain", "mission"]
    assert after_player.workforce.village == 0
    assert after_player.workforce.abbey == 0
    assert after_player.resources.wheat == 0
    assert after_player.workforce.mancala[0] == 2
    assert result.state.player_vector(PlayerId.PLAYER_ONE)[6] == 0
    assert before_total == result.state.total_acolytes(PlayerId.PLAYER_ONE)


def test_apply_ordination_two_ordains_converts_two_serfs_to_abbey_acolytes() -> None:
    scenario = load_scenario("scenarios/ordination_two_ordains_001.json")
    action = legal_actions(scenario.state, scenario.config)[0]
    result = apply_action(scenario.state, action, scenario.config)
    after_player = result.state.player_state(PlayerId.PLAYER_ONE)
    ordination_steps = [
        dict(event.details)["step"]
        for event in result.events
        if event.event_type is EventType.ORDINATION
    ]

    assert action.resolution is TurnResolutionType.ORDINATION
    assert action.ordination_steps == ("ordain", "ordain")
    assert ordination_steps == ["ordain", "ordain"]
    assert after_player.workforce.village == 0
    assert after_player.workforce.abbey == 2
    assert after_player.resources.wheat == 0
    assert after_player.workforce.mancala[0] == 1


def test_apply_ordination_minority_applies_silver_cost() -> None:
    scenario = load_scenario("scenarios/mancala_sandbox_001.json")
    state = GameState(
        active_player=PlayerId.PLAYER_ONE,
        phase=TurnPhase.SOW,
        players=(
            PlayerState(
                resources=Resources(stone=0, silver=1, wheat=1),
                workforce=Workforce(
                    mancala=(0, 0, 0, 0, 0, 1, 0, 0, 0),
                    village=1,
                    abbey=0,
                ),
            ),
            PlayerState(
                resources=Resources(stone=0, silver=0, wheat=0),
                workforce=Workforce(
                    mancala=(0, 0, 0, 0, 0, 0, 2, 0, 0),
                    village=0,
                    abbey=0,
                ),
            ),
        ),
        table_player_count=4,
        turn=0,
    )
    action = next(
        candidate
        for candidate in legal_actions(state, scenario.config)
        if candidate.resolution is TurnResolutionType.ORDINATION
    )

    result = apply_action(state, action, scenario.config)
    after_player = result.state.player_state(PlayerId.PLAYER_ONE)
    duty_event = next(
        event for event in result.events if event.event_type is EventType.DUTY_RESOLUTION
    )
    resource_event = next(
        event for event in result.events if event.event_type is EventType.RESOURCE_DELTA
    )

    assert action.ordination_steps == ("ordain",)
    assert after_player.resources.silver == 0
    assert after_player.resources.wheat == 0
    assert dict(duty_event.details)["strength"] == "minority"
    assert dict(duty_event.details)["silver_cost"] == 1
    assert dict(resource_event.details)["silver"] == -1
    assert dict(resource_event.details)["wheat"] == -1
