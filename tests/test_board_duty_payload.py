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
from pilgrim.model.enums import EventType, TurnResolutionType
from pilgrim.rules.transition import apply_action, legal_actions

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


# THE OFFER THAT SPENDS THE RAISE, PICKED BY WHAT IT SPENDS. A seat holding an Infirmary is still
# offered the shorter turns, and the duty value a short turn reads is the same raised one -- but
# naming the long turn is what makes each row legible as the case it is.
_LONG = {
    TurnResolutionType.ALLOCATION: lambda action: len(action.allocation_moves or ()) == 2,
    TurnResolutionType.ORDINATION: lambda action: len(action.ordination_steps or ()) == 2,
    TurnResolutionType.GIVE_ALMS_PAID: lambda action: (action.alms_payment_silver or 0)
    + (action.alms_payment_wheat or 0)
    == 3,
    TurnResolutionType.BUILD_ROADS_DEFERRED: lambda action: True,
}

_RAISED = (
    # scenario, resolution, duty value, effective, raise, source
    (
        "scenarios/allocation_chapter_house_two_second_targets_001.json",
        TurnResolutionType.ALLOCATION,
        1,
        2,
        1,
        "infirmary",
    ),
    (
        "scenarios/ordination_hire_infirmary_market_extra_step_001.json",
        TurnResolutionType.ORDINATION,
        1,
        2,
        1,
        "infirmary",
    ),
    (
        "scenarios/bank_active_give_alms_hire_mill_market_wheat3_001.json",
        TurnResolutionType.GIVE_ALMS_PAID,
        2,
        3,
        1,
        "alms_house",
    ),
    (
        "scenarios/build_roads_chapter_house_two_road_engineers_001.json",
        TurnResolutionType.BUILD_ROADS_DEFERRED,
        2,
        4,
        2,
        "road_engineer",
    ),
)


@pytest.mark.parametrize(
    ("scenario_path", "resolution", "duty_value", "effective", "raised", "source"),
    _RAISED,
    ids=[one[5] + "_" + one[1].value for one in _RAISED],
)
def test_the_reading_says_what_the_duty_value_will_actually_be_and_what_raised_it(
    scenario_path: str,
    resolution: TurnResolutionType,
    duty_value: int,
    effective: int,
    raised: int,
    source: str,
) -> None:
    """Falsified by publishing the base alone, which makes the line contradict the turn.

    FOUR OF THE GAME'S RESOLUTIONS RAISE THEIR OWN DUTY VALUE, each inside its own branch and
    from a different table: the Infirmary hands allocation a third move and ordination a third
    step, the Road Engineer pays for more road, and the Alms House lets a seat give more away. A
    line reading "Allocation (DV 1)" above a turn that moves two acolytes, or "spend up to 2"
    over a tile that will take three, is the board calling the engine a liar -- so the reading
    carries the value the branch will enforce AND the name to print beside it.

    The Road Engineer case raises by two, so an answer that assumed every bonus is +1 fails here.
    """
    scenario = load_scenario(scenario_path)
    wanted = _offer_id(scenario, resolution=resolution, predicate=_LONG[resolution])

    payload = capture_duty(scenario.state, scenario.config, decision_id=wanted)

    assert payload["duty_value"] == duty_value, "the base reading moved"
    assert payload["effective_duty_value"] == effective
    assert payload["duty_value_bonus"] == {"amount": raised, "source": source}
    # AND THE TWO NUMBERS ARE BOTH KEPT. The line prints "DV 2 + 1 (Infirmary)" rather than a
    # bare 3, so losing either one of them would cost the player the arithmetic they are owed.
    assert payload["effective_duty_value"] - payload["duty_value"] == raised


def test_a_duty_value_nothing_raised_says_so_rather_than_going_quiet() -> None:
    """Falsified by omitting the two keys when there is no bonus, or by serving a 0 raise.

    A BOARD CANNOT TELL "NOTHING RAISED IT" FROM "NOBODY ANSWERED" if the keys simply vanish, and
    would have to fall back on the base -- which is right by luck here and wrong the moment a
    reading goes missing for another reason. The effective value is always published, and the
    absent raise is spelled `None` so the line prints "DV 2" with nothing after it.
    """
    scenario = load_scenario(_THREE_BONUS_TYPES)
    payload = capture_duty(
        scenario.state,
        scenario.config,
        decision_id=_offer_id(scenario, resolution=TurnResolutionType.TAXATION),
    )

    assert payload["duty_value"] == 2
    assert payload["effective_duty_value"] == 2
    assert payload["duty_value_bonus"] is None
    assert json.loads(json.dumps(payload)) == payload, "the absent raise does not survive json"


@pytest.mark.parametrize("scenario_path", [one[0] for one in _RAISED])
def test_the_effective_value_is_the_turn_s_own_and_not_a_second_opinion(scenario_path: str) -> None:
    """Falsified by composing the bonus in the projection instead of asking the turn for it.

    THE READING IS A PROJECTION AND NEVER A SECOND RULES ENGINE, which is the whole reason the
    duty value is published at all rather than derived on the page. A copy of the four branches'
    arithmetic living in pilgrim/io/board/ would be a fifth opinion that drifts the first time a
    fifth source is added -- and `duty_enhancements.py` already lists entries marked
    unimplemented, so a fifth is coming.

    So every offered turn in these scenarios is taken, and the reading is held against what the
    turn itself reported: the `duty_resolution` event's effective value, and the sum of whatever
    `building_bonus` and `special_activity` events claimed to raise it.
    """
    scenario = load_scenario(scenario_path)
    checked = 0
    for action in legal_actions(scenario.state, scenario.config):
        if not isinstance(action, FullTurnAction) or action.resolution is TurnResolutionType.TITHE:
            continue
        payload = capture_duty(
            scenario.state, scenario.config, decision_id=action_id(action)
        )
        taken = apply_action(scenario.state, action, scenario.config)
        details = [dict(event.details) for event in taken.events]
        resolution = next(
            one
            for one, event in zip(details, taken.events)
            if event.event_type is EventType.DUTY_RESOLUTION
        )

        assert payload["effective_duty_value"] == resolution["effective_duty_value"]
        assert payload["duty_value"] == resolution["duty_value"]
        raises = [int(one["duty_value_bonus"]) for one in details if "duty_value_bonus" in one]
        assert (payload["duty_value_bonus"] or {"amount": 0})["amount"] == sum(raises)
        # AND ONE RAISE NAMES ITS SOURCE. Two sources on one duty value would make the published
        # name a guess between them; no resolution reads more than one table, and this is where
        # that stops being true quietly.
        assert len(raises) <= 1, "two sources raised one duty value; the published name is a guess"
        if raises:
            named = payload["duty_value_bonus"]["source"]
            assert named is not None and named in (
                [one.get("building") for one in details] + [one.get("activity") for one in details]
            ), "the published source names nothing the turn reported"
        checked += 1
    assert checked, "no whole turn was offered, so nothing was held against the engine"


@pytest.mark.parametrize("scenario_path", [one[0] for one in _RAISED])
def test_no_offered_turn_outruns_the_effective_value_the_board_will_print(
    scenario_path: str,
) -> None:
    """Falsified by counting allocation's moves against the base, which prints "(2/1)".

    This is the contradiction the published value exists to end, and it is not hypothetical: 411
    allocation offers in the scenario corpus take more moves than their base duty value, every
    one of them from an Infirmary the seat owns or hires. The same holds for ordination's steps
    and for what Give Alms will accept, so each is counted against the value its own branch
    enforces.
    """
    scenario = load_scenario(scenario_path)
    for action in legal_actions(scenario.state, scenario.config):
        if not isinstance(action, FullTurnAction) or action.resolution is TurnResolutionType.TITHE:
            continue
        ceiling = capture_duty(
            scenario.state, scenario.config, decision_id=action_id(action)
        )["effective_duty_value"]
        spent = {
            TurnResolutionType.ALLOCATION: len(action.allocation_moves or ()),
            TurnResolutionType.ORDINATION: len(action.ordination_steps or ()),
            TurnResolutionType.GIVE_ALMS_PAID: (action.alms_payment_silver or 0)
            + (action.alms_payment_wheat or 0),
        }.get(action.resolution)
        if spent is None:
            continue
        assert spent <= ceiling, (
            "%s offers %d against a printed ceiling of %d"
            % (action.resolution.value, spent, ceiling)
        )


def _produce_offers_of(actions):
    return [
        action
        for action in actions
        if isinstance(action, FullTurnAction)
        and action.resolution
        in (TurnResolutionType.PRODUCE_WHEAT, TurnResolutionType.PRODUCE_STONE)
    ]


def _hire_paid_in(taken, resource: str) -> int:
    """What this turn's hires took out of the same stock the action pays into.

    A PAYOUT AND A PRICE ARE DIFFERENT SENTENCES. The Well costs one wheat to hire and pays one
    wheat back, so a turn's net wheat is not what the action paid: `resource_delta` is the whole
    turn and the line speaks for the action. The hires are read off the turn's own
    `building_hired` events and added back before the two are compared.
    """
    return sum(
        int(dict(event.details).get("amount", 0))
        for event in taken.events
        if event.event_type is EventType.BUILDING_HIRED
        and dict(event.details).get("resource") == resource
    )


def test_a_produce_offer_says_what_it_pays_and_what_each_source_added() -> None:
    """Falsified by a line that states the duty value where the seat is owed more than it.

    THE NUMBER ON SCREEN WAS NOT THE NUMBER THE PLAYER WAS OWED. A seat with Fields and a Well
    took Produce Wheat under a line reading "Produce Wheat (DV 2)" and received four wheat. Four
    of the sixteen entries in `duty_enhancements.py` raise the duty value and the board prints
    those; the other twelve change what an action PAYS, and nothing said so.

    AND EACH SOURCE IS NAMED SEPARATELY, because "+2" over a seat that owns one Fields and hired
    one Well is arithmetic the player cannot check. The two are different claims on the same
    wheat -- one came with the board, one was paid for this turn.
    """
    scenario = load_scenario("scenarios/produce_wheat_fields_and_well_001.json")
    wanted = _offer_id(scenario, resolution=TurnResolutionType.PRODUCE_WHEAT)
    payout = capture_duty(scenario.state, scenario.config, decision_id=wanted)["payout"]

    assert payout["resource"] == "wheat"
    assert payout["base_amount"] == 2
    assert payout["total_amount"] == 4
    assert payout["extras"] == [
        {"source": "fields", "amount": 1},
        {"source": "well", "amount": 1},
    ]


def test_a_turn_that_pays_no_stock_is_not_answered_with_a_nought() -> None:
    """Falsified by publishing an empty payout on every other duty, which reads as "pays nothing".

    ONLY PRODUCE IS ANSWERED SO FAR. Devotion and Silversmith pay piety and silver, the Chapter
    House buys a second acolyte, the Road Engineer an extra road, and the Mill waives part of a
    cost rather than paying anything -- none of them is worked out here yet. A key saying zero
    would be this module answering a question nobody has put, which is the rule
    `majority_unlocks` already follows.
    """
    scenario = load_scenario(_THREE_BONUS_TYPES)
    payload = capture_duty(
        scenario.state,
        scenario.config,
        decision_id=_offer_id(scenario, resolution=TurnResolutionType.TAXATION),
    )

    assert "payout" not in payload


def test_what_a_produce_turn_pays_is_the_turn_s_own_and_adds_up(corpus_actions) -> None:
    """Falsified by a published total the turn does not pay, or a source the turn never named.

    THE TOTAL IS CHECKED AGAINST THE STOCK AND THE PARTS SEPARATELY, and they are two different
    falsifications. The stock says the player really received it; the parts say the sentence the
    board prints adds up to it. A projection that summed its own parts would satisfy the second
    while the player received something else.
    """
    checked = 0
    for _path, scenario, actions in corpus_actions:
        for action in _produce_offers_of(actions):
            payout = capture_duty(
                scenario.state, scenario.config, decision_id=action_id(action)
            )["payout"]
            taken = apply_action(scenario.state, action, scenario.config)
            resource = payout["resource"]
            player = scenario.state.active_player
            before = getattr(scenario.state.player_state(player).resources, resource)
            after = getattr(taken.state.player_state(player).resources, resource)

            paid = after - before + _hire_paid_in(taken, resource)
            assert payout["total_amount"] == paid, (
                "%s publishes %d and pays %d"
                % (action_id(action), payout["total_amount"], paid)
            )
            assert payout["total_amount"] == payout["base_amount"] + sum(
                int(one["amount"]) for one in payout["extras"]
            ), "the printed sentence does not add up to the printed total"
            named = {
                value
                for event in taken.events
                for details in (dict(event.details),)
                for value in (
                    str(details.get("player_bonus_sources", "")).split(",")
                    + [details.get("building"), details.get("activity")]
                )
                if value
            }
            for one in payout["extras"]:
                assert one["source"] in named, (
                    "%s names %r, which the turn never reported"
                    % (action_id(action), one["source"])
                )
            checked += 1
    # A FLOOR AND NOT A COUNT, so a corpus that gains a scenario does not fail here while a
    # corpus that stops offering produce at all does. 510 produce turns are offered today.
    assert checked > 500, "only %d produce turns were walked; the corpus has shrunk" % checked
