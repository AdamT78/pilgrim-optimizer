"""The duty value behind one offered turn, as the board is handed it.

WHAT THE BOARD CANNOT WORK OUT AND WHAT IT ALREADY HAS. Each Taxation turn the engine offers
spells its own step-I resource and its own step-II combination, so the board narrows the offers it
was given rather than composing any. The duty value is the exception: it is a comparison of
acolytes made after the sow, it decides both the "DV 2" in the line and the "(0/2)" counted under
it, and no amount of reading the offers produces it.
"""

from __future__ import annotations

import json

import pytest

from pilgrim.io.board import CannotProject, capture_duty
from pilgrim.io.scenarios import load_scenario
from pilgrim.io.transcript import Session
from pilgrim.model.actions import FullTurnAction, action_id
from pilgrim.model.enums import TurnResolutionType
from pilgrim.rules.transition import legal_actions

_THREE_BONUS_TYPES = "scenarios/taxation_three_bonus_types_001.json"


def _offer_id(scenario, *, resolution: TurnResolutionType, predicate=lambda action: True) -> str:
    action = next(
        candidate
        for candidate in legal_actions(scenario.state, scenario.config)
        if isinstance(candidate, FullTurnAction)
        and candidate.resolution is resolution
        and predicate(candidate)
    )
    return action_id(action)


def test_a_taxation_offer_carries_its_duty_value_and_the_tiles_that_pay_for_it() -> None:
    """Falsified by answering with the duty value alone, which the step-II line cannot use.

    The player is owed two bonus resources and the board has to say which they may be AND light
    the tiles paying them, because a resource the player cannot see a reason for reads as a bug.
    The engine settles the comparison; these are its already-decided counts, not a sentence.
    """
    scenario = load_scenario(_THREE_BONUS_TYPES)
    wanted = _offer_id(
        scenario,
        resolution=TurnResolutionType.TAXATION,
        predicate=lambda action: bool(action.taxation_step2_resources)
        and action.effective_acolyte_building_id is None
        and action.taxation_majority_building_id is None,
    )

    payload = capture_duty(scenario.state, scenario.config, decision_id=wanted)

    assert payload["decision_id"] == wanted
    assert (
        payload["duty_position"],
        payload["duty_category"],
        payload["strength"],
        payload["duty_value"],
        payload["silver_cost"],
    ) == (1, "taxation", "majority", 2, 0)
    assert payload["majority_unlocks"] == [
        {
            "duty_position": 6,
            "duty_category": "ordination",
            "resources": ["silver"],
            "reason": "real_count",
            "player_acolytes": 1,
            "effective_player_acolytes": 1,
            "competing_acolytes": 0,
        },
        {
            "duty_position": 7,
            "duty_category": "allocation",
            "resources": ["stone"],
            "reason": "real_count",
            "player_acolytes": 1,
            "effective_player_acolytes": 1,
            "competing_acolytes": 0,
        },
        {
            "duty_position": 8,
            "duty_category": "produce",
            "resources": ["wheat"],
            "reason": "real_count",
            "player_acolytes": 1,
            "effective_player_acolytes": 1,
            "competing_acolytes": 0,
        },
    ]


def test_only_taxation_is_asked_which_other_tiles_pay() -> None:
    """Falsified by serving an empty list on every other duty.

    "No tile pays" and "no tile was asked" are different sentences, and a board handed the first
    one would have to decide for itself which duties the question belongs to -- which is the kind
    of rule the board is not allowed to hold.
    """
    scenario = load_scenario(_THREE_BONUS_TYPES)
    taxation = capture_duty(
        scenario.state,
        scenario.config,
        decision_id=_offer_id(scenario, resolution=TurnResolutionType.TAXATION),
    )
    assert "majority_unlocks" in taxation

    for resolution in (TurnResolutionType.PRODUCE_WHEAT, TurnResolutionType.PRODUCE_STONE):
        other = capture_duty(
            scenario.state,
            scenario.config,
            decision_id=_offer_id(scenario, resolution=resolution),
        )
        assert "majority_unlocks" not in other, (
            "%s was answered a question only Taxation asks" % resolution.value
        )
        # AND IT IS STILL A WHOLE READING. The tile Produce is taken on here is one of the three
        # paying Taxation's step II, so a reading that fell silent on everything but Taxation
        # would be hiding the duty value of a turn the player can take instead.
        assert (
            other["duty_position"],
            other["duty_category"],
            other["strength"],
            other["duty_value"],
            other["silver_cost"],
        ) == (8, "produce", "majority", 2, 0)


def test_the_payload_is_plain_and_carries_no_engine_objects() -> None:
    """Falsified by handing the board a `DutyStrength` or a tuple it has to interpret.

    Every projection under pilgrim/io/board/ returns the plain dictionary one region is drawn
    from. Serialising it is the cheapest honest test of that, and the strength is spelled out
    because an enum would reach the page as whatever json chose to make of it.
    """
    scenario = load_scenario(_THREE_BONUS_TYPES)
    payload = capture_duty(
        scenario.state,
        scenario.config,
        decision_id=_offer_id(scenario, resolution=TurnResolutionType.TAXATION),
    )

    assert json.loads(json.dumps(payload)) == payload
    assert payload["strength"] == "majority"


def test_a_tithe_is_refused_rather_than_answered_with_a_nought() -> None:
    """Falsified by answering 0, which the line would print as "Tithe (DV 0)".

    A tithe takes the counter drawn on its tile and never consults a strength. The board asks
    about every offer it has narrowed to, tithes among them, so the refusal is the answer.
    """
    scenario = load_scenario(_THREE_BONUS_TYPES)
    wanted = _offer_id(scenario, resolution=TurnResolutionType.TITHE)

    with pytest.raises(CannotProject) as refused:
        capture_duty(scenario.state, scenario.config, decision_id=wanted)
    assert "settles no duty value" in str(refused.value)
    assert wanted in str(refused.value), "the refusal does not say which turn was asked about"


def test_an_id_this_position_does_not_offer_is_refused_by_name() -> None:
    """Falsified by reading whichever turn happens to sit in its place.

    THE ID IS RE-DERIVED AND NEVER TRUSTED, the way the transcript re-derives every id it
    replays. An id chosen from a board the game has since moved on from names no turn here, and
    answering about a different one would tell a player the duty value of a move they did not
    pick.
    """
    session = Session.start(player_count=2, seed=1234)
    for _ in range(8):
        offered = [
            one for one in session.legal()["action"] if one["type"] == "FullTurnAction"
        ]
        if offered:
            break
        session.decide("action", session.legal()["action"][0]["decision_id"])
    assert offered, "the game ran out of actions before a whole turn was offered"
    stale = offered[0]["decision_id"]
    assert capture_duty(session.state, session.config, decision_id=stale)["decision_id"] == stale

    session.decide("action", stale)

    for wanted in (stale, "nonsense"):
        with pytest.raises(CannotProject) as refused:
            capture_duty(session.state, session.config, decision_id=wanted)
        assert "no turn offered here" in str(refused.value)
        assert wanted in str(refused.value)
