"""The duty value behind one offered turn, as the board is handed it.

WHAT THE BOARD CANNOT WORK OUT AND WHAT IT ALREADY HAS. Each Taxation turn the engine offers
spells its own step-I resource and its own step-II combination, so the board narrows the offers it
was given rather than composing any. The duty value is the exception: it is a comparison of
acolytes made after the sow, it decides both the "DV 2" in the line and the "(0/2)" counted under
it, and no amount of reading the offers produces it.
"""

from __future__ import annotations

import dataclasses
import glob
import json

import pytest

from pilgrim.io.board import CannotProject, capture_duty
from pilgrim.io.scenarios import load_scenario
from pilgrim.io.transcript import Session
from pilgrim.model.actions import FullTurnAction, action_id
from pilgrim.model.enums import EventType, PlayerId, TurnResolutionType
from pilgrim.rules.transition import apply_action, legal_actions

_THREE_BONUS_TYPES = "scenarios/taxation_three_bonus_types_001.json"


def _offer_id(scenario, *, resolution: TurnResolutionType, predicate=lambda action: True,
              state=None) -> str:
    action = next(
        candidate
        for candidate in legal_actions(
            scenario.state if state is None else state, scenario.config
        )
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

    TAXATION PAYS IN WHATEVER ITS TILES UNLOCK, which is not one stock and is not a payout.
    Produce, Devotion and Silversmith are the three that are, and the Mill's waiver is published
    beside them as a cost rather than as a payout with a minus sign. A key saying zero here would
    be this module answering a question nobody has put, which is the rule `majority_unlocks`
    already follows.
    """
    scenario = load_scenario(_THREE_BONUS_TYPES)
    payload = capture_duty(
        scenario.state,
        scenario.config,
        decision_id=_offer_id(scenario, resolution=TurnResolutionType.TAXATION),
    )

    assert "payout" not in payload


@pytest.mark.corpus_pin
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
            # AND THE NAMES ARE THE ONES THAT CLAIMED A BONUS IN THIS STOCK, which is not the
            # same as the names the turn mentions. Kogge and Cloisters publish a bonus event for
            # the WALK they changed and the Scriptorium for an acolyte it stood in; a reading that
            # let those through would name buildings that paid nothing, at nought each.
            named = {
                value
                for event in taken.events
                for details in (dict(event.details),)
                if ("%s_bonus" % resource) in details or "player_bonus_sources" in details
                for value in (
                    str(details.get("player_bonus_sources", "")).split(",")
                    + [details.get("building"), details.get("activity")]
                )
                if value
            }
            for one in payout["extras"]:
                assert one["source"] in named, (
                    "%s names %r, which paid it nothing"
                    % (action_id(action), one["source"])
                )
                assert int(one["amount"]) > 0, (
                    "%s names %r as adding nothing at all"
                    % (action_id(action), one["source"])
                )
            checked += 1
    # A FLOOR AND NOT A COUNT, so a corpus that gains a scenario does not fail here while a
    # corpus that stops offering produce at all does. 510 produce turns are offered today.
    assert checked > 500, "only %d produce turns were walked; the corpus has shrunk" % checked


_AT_THE_TOP = "scenarios/clerical_devotion_vestry_and_chapel_001.json"


def _standing_on(scenario, piety: int):
    """The same position with the acting seat's Piety marker moved up the track."""
    one = scenario.state.player_state(PlayerId.PLAYER_ONE)
    return scenario.state.with_player_state(
        PlayerId.PLAYER_ONE, dataclasses.replace(one, piety=piety)
    )


def test_a_devotion_offer_says_what_it_pays_in_piety() -> None:
    """Falsified by stating the duty value where the Chapel and the Vestry add to it.

    DEVOTION IS THE SAME SENTENCE AS PRODUCE IN A DIFFERENT STOCK. The Chapel is a building and
    the Vestry a special activity; a player reading "+1 Chapel, +1 Vestry" does not care which of
    the game's two tables each name came out of, and both are published the same way.
    """
    scenario = load_scenario(_AT_THE_TOP)
    wanted = _offer_id(scenario, resolution=TurnResolutionType.CLERICAL_DEVOTION)
    payout = capture_duty(scenario.state, scenario.config, decision_id=wanted)["payout"]

    assert payout["resource"] == "piety"
    assert payout["base_amount"] == 2
    assert payout["total_amount"] == 4
    assert payout["capped"] is False
    assert sorted(payout["extras"], key=lambda one: one["source"]) == [
        {"source": "chapel", "amount": 1},
        {"source": "vestry", "amount": 1},
    ]


@pytest.mark.parametrize(
    "standing_on,moves",
    [(0, 4), (8, 4), (9, 3), (10, 2), (11, 1), (12, 0)],
)
def test_the_piety_track_stops_the_move_and_the_reading_says_the_payment(
    standing_on: int, moves: int
) -> None:
    """Falsified by publishing the sum of what the sources promise as what the turn pays.

    THE TRACK STOPS AT TWELVE. A seat standing on eleven with a Chapel and a Vestry is owed two
    and one and one, and its marker moves one. The promises are still made -- both events claim
    their bonus -- so a reading that added them up would publish four, and the line would print a
    number the confirm does not pay. That is the old silence replaced by a new wrong number.

    AND THE MOVE IS ASKED OF THE MOVE. `piety_delta` carries what the marker actually did, with
    the positions either side of it; a seat already at the top publishes no such event, which is
    nought moved. Nothing here works the ceiling out a second time -- `configs/piety.json` can
    move the top of the track and this reading follows it without being told.

    Falsify: publish base plus bonuses; clamp with a ceiling spelled here; report nought as
    unknown at the top of the track; leave `capped` false where the promises exceeded the move.
    """
    scenario = load_scenario(_AT_THE_TOP)
    state = _standing_on(scenario, standing_on)
    wanted = _offer_id(
        scenario, resolution=TurnResolutionType.CLERICAL_DEVOTION, state=state
    )
    payout = capture_duty(state, scenario.config, decision_id=wanted)["payout"]
    taken = apply_action(
        state,
        next(
            action
            for action in legal_actions(state, scenario.config)
            if isinstance(action, FullTurnAction) and action_id(action) == wanted
        ),
        scenario.config,
    )

    moved = (
        taken.state.player_state(PlayerId.PLAYER_ONE).piety
        - state.player_state(PlayerId.PLAYER_ONE).piety
    )
    assert moved == moves, "the fixture no longer stands where this case is about"
    assert payout["total_amount"] == moved, (
        "standing on %d the reading publishes %d and the marker moves %d"
        % (standing_on, payout["total_amount"], moved)
    )
    promised = payout["base_amount"] + sum(int(one["amount"]) for one in payout["extras"])
    assert promised == 4, "both sources still promise their bonus whatever the track does"
    assert payout["capped"] is (moved < promised), (
        "standing on %d the reading says capped=%s against a move of %d out of %d"
        % (standing_on, payout["capped"], moved, promised)
    )


def test_a_silversmith_offer_says_what_it_pays_in_silver() -> None:
    """Falsified by a total that counts one of the two sources.

    SILVER IS A STOCK AND HAS NO TOP, so this is produce's sentence exactly. Both sources are
    settled before either event is published, because each event states what the action pays IN
    ALL and the Engraver's cannot say that while the Mint's bonus is unknown.
    """
    scenario = load_scenario("scenarios/clerical_silversmith_engraver_and_mint_001.json")
    wanted = _offer_id(scenario, resolution=TurnResolutionType.CLERICAL_SILVERSMITH)
    payout = capture_duty(scenario.state, scenario.config, decision_id=wanted)["payout"]

    assert payout["resource"] == "silver"
    assert payout["base_amount"] == 2
    assert payout["total_amount"] == 4
    assert payout["capped"] is False
    assert sorted(payout["extras"], key=lambda one: one["source"]) == [
        {"source": "engraver", "amount": 1},
        {"source": "mint", "amount": 1},
    ]


def _clerical_offers_of(actions):
    return [
        action
        for action in actions
        if isinstance(action, FullTurnAction)
        and action.resolution
        in (TurnResolutionType.CLERICAL_DEVOTION, TurnResolutionType.CLERICAL_SILVERSMITH)
    ]


@pytest.mark.corpus_pin
def test_what_a_clerical_turn_pays_is_the_turn_s_own(corpus_actions) -> None:
    """Falsified by a published total the seat does not receive.

    HELD AGAINST THE STOCK AND THE MARKER THEMSELVES, over every clerical turn the corpus offers.
    Silver is a stock, so the turn's own prices come off it and have to be added back: the hire
    paid in silver, and the silver a minority pays for its own tile. Piety is a position, and what
    the marker did is the whole of what the turn paid.

    AND THE PARTS ARE CHECKED TO ADD UP ONLY WHERE THE TRACK TOOK THE WHOLE MOVE, because that is
    exactly what `capped` reports: at the top of the track the promises come to more than the
    payment, and saying otherwise is the fault this guard exists for.
    """
    checked = 0
    for _path, scenario, actions in corpus_actions:
        for action in _clerical_offers_of(actions):
            payload = capture_duty(
                scenario.state, scenario.config, decision_id=action_id(action)
            )
            payout = payload["payout"]
            taken = apply_action(scenario.state, action, scenario.config)
            player = scenario.state.active_player
            before = scenario.state.player_state(player)
            after = taken.state.player_state(player)

            if payout["resource"] == "piety":
                paid = after.piety - before.piety
            else:
                paid = (
                    after.resources.silver
                    - before.resources.silver
                    + _hire_paid_in(taken, "silver")
                    + payload["silver_cost"]
                )
            assert payout["total_amount"] == paid, (
                "%s publishes %d and pays %d"
                % (action_id(action), payout["total_amount"], paid)
            )
            promised = payout["base_amount"] + sum(
                int(one["amount"]) for one in payout["extras"]
            )
            assert payout["capped"] is (paid < promised), (
                "%s says capped=%s against a payment of %d out of %d"
                % (action_id(action), payout["capped"], paid, promised)
            )
            if not payout["capped"]:
                assert payout["total_amount"] == promised, (
                    "the printed sentence does not add up to the printed total"
                )
            for one in payout["extras"]:
                assert int(one["amount"]) > 0, (
                    "%s names %r as adding nothing at all"
                    % (action_id(action), one["source"])
                )
            checked += 1
    # A FLOOR AND NOT A COUNT, for the reason the produce walk gives. 318 clerical turns are
    # offered today.
    assert checked > 300, "only %d clerical turns were walked; the corpus has shrunk" % checked


@pytest.mark.parametrize(
    "scenario_path,resolution,source,resource",
    [
        (
            "scenarios/produce_fields_chapter_house_two_acolytes_001.json",
            TurnResolutionType.PRODUCE_WHEAT,
            "fields",
            "wheat",
        ),
        (
            "scenarios/clerical_vestry_chapter_house_two_acolytes_001.json",
            TurnResolutionType.CLERICAL_DEVOTION,
            "vestry",
            "piety",
        ),
    ],
)
def test_a_second_acolyte_doubles_one_claim_rather_than_making_two(
    scenario_path: str, resolution: TurnResolutionType, source: str, resource: str
) -> None:
    """Falsified by publishing a scaled bonus as one claim per acolyte.

    THE CHAPTER HOUSE PAYS NOTHING AND BUYS A PLACEMENT. Every special activity adds one per
    acolyte -- `special_activity_count` is the whole rule -- so a second acolyte in the Fields
    makes that one bonus two. The Chapter House is what let the acolyte stand there, and the
    payout arrives against the ACTIVITY's name because the activity is what pays it.

    SO IT IS ONE CLAIM WITH ONE AMOUNT. Two extras of one each would read "+1 Fields, +1 Fields"
    on the line, and every other guard here would pass: the total still adds up and both names are
    ones the turn reported. This is the one assertion that would catch it.

    Falsify: publish one extra per acolyte; publish the count of acolytes as the amount of a
    bonus the activity did not pay; name the Chapter House as a source of the yield.
    """
    scenario = load_scenario(scenario_path)
    wanted = _offer_id(scenario, resolution=resolution)
    payout = capture_duty(scenario.state, scenario.config, decision_id=wanted)["payout"]

    assert payout["resource"] == resource
    assert payout["extras"] == [{"source": source, "amount": 2}], (
        "a second acolyte in the %s is published as %s" % (source, payout["extras"])
    )
    assert payout["total_amount"] == payout["base_amount"] + 2
    assert all(one["source"] != "chapter_house" for one in payout["extras"]), (
        "the Chapter House is named as paying something; it bought the placement, and the "
        "activity pays"
    )


# ---- WHAT A TURN COSTS, WHICH ON ONE BUILDING IS NOT WHAT THE PLAYER CHOSE -------------------


def _waiver_offers_of(actions):
    """Every turn whose own duty names a stock: the two the Mill reaches and the two the Bank adds."""
    return [
        action
        for action in actions
        if isinstance(action, FullTurnAction)
        and action.resolution
        in (
            TurnResolutionType.ORDINATION,
            TurnResolutionType.GIVE_ALMS_PAID,
            TurnResolutionType.CONSTRUCT_BUILDING,
            TurnResolutionType.CONSTRUCT_BUILDING_AND_ROAD_DEFERRED,
        )
    ]


@pytest.mark.parametrize(
    ("scenario_path", "resolution", "predicate", "stated", "waived", "spent"),
    (
        (
            "scenarios/ordination_mill_active_three_steps_one_wheat_001.json",
            TurnResolutionType.ORDINATION,
            lambda action: len(action.ordination_steps) == 3,
            3,
            2,
            1,
        ),
        (
            "scenarios/ordination_mill_active_two_steps_free_001.json",
            TurnResolutionType.ORDINATION,
            lambda action: len(action.ordination_steps) == 2,
            2,
            2,
            0,
        ),
        (
            "scenarios/give_alms_mill_active_wheat3_spend1_001.json",
            TurnResolutionType.GIVE_ALMS_PAID,
            lambda action: action.alms_payment_wheat == 3 and action.alms_payment_silver == 0,
            3,
            2,
            1,
        ),
        (
            "scenarios/ordination_hire_mill_market_three_steps_001.json",
            TurnResolutionType.ORDINATION,
            lambda action: len(action.ordination_steps) == 3
            and action.hired_building_id == "mill",
            3,
            2,
            1,
        ),
    ),
)
def test_a_turn_a_mill_waived_says_what_it_names_and_what_it_actually_spends(
    scenario_path: str,
    resolution: TurnResolutionType,
    predicate,
    stated: int,
    waived: int,
    spent: int,
) -> None:
    """Falsified by a line that states the payment the player chose as though it were the price.

    A WAIVER IS NEITHER A RAISE NOR A YIELD. Four of the sixteen duty enhancements raise a duty
    value and twelve change what an action pays or costs; ten of the twelve are yields and the
    other two are the Mill's, which waive the SPENDING of up to two wheat on Give Alms and on
    ordination -- so what changed there is what the turn costs. A seat with a Mill ordains three
    times and spends one wheat, and nothing on the board said so.

    ALL THREE FIGURES ARE PUBLISHED, because each answers a question the others cannot. The seat
    must HOLD what the turn names -- the card's "a 3rd wheat must be held and spent" -- so three
    is the number the count beside the line is read against; one is what leaves the store; and two
    is what the Mill is doing, which is the only reason the first two differ.

    Falsify: publish the spending alone; publish what was named as though it were spent; name no
    source; publish a waiver on a turn the Mill did not touch.
    """
    scenario = load_scenario(scenario_path)
    wanted = _offer_id(scenario, resolution=resolution, predicate=predicate)
    cost = capture_duty(scenario.state, scenario.config, decision_id=wanted)["cost"]

    assert cost == {
        "resource": "wheat",
        "stated": stated,
        # NOTHING HERE IS BOUGHT WITH SILVER: none of these four seats holds a Bank, which is
        # the ordinary case. Both keys are still published so the line always adds up the same
        # way, and so the clause has something to go quiet about rather than a missing field.
        "bought_with_silver": 0,
        "bought_source": None,
        "waived": waived,
        "spent": spent,
        "source": "mill",
    }


@pytest.mark.parametrize(
    ("scenario_path", "resolution", "predicate", "expected"),
    (
        # ONE WHEAT AND ONE SILVER FOR TWO ORDINATIONS, which is the turn the card is bought for.
        (
            "scenarios/bank_active_ordination_substitution_001.json",
            TurnResolutionType.ORDINATION,
            lambda action: action.ordination_steps == ("ordain", "ordain")
            and action.bank_payment_silver_amount == 1,
            {"resource": "wheat", "stated": 2, "bought_with_silver": 1, "spent": 1},
        ),
        # AND A SEAT WITH NO WHEAT AT ALL, where every step is silver and no grain moves.
        (
            "scenarios/ordination_bank_no_mill_empty_granary_001.json",
            TurnResolutionType.ORDINATION,
            lambda action: len(action.ordination_steps) == 3
            and action.bank_payment_silver_amount == 3,
            {"resource": "wheat", "stated": 3, "bought_with_silver": 3, "spent": 0},
        ),
        # AND STONE, WHICH THE READING DID NOT COUNT AT ALL: a building's price paid in silver.
        (
            "scenarios/bank_active_construct_minority_substitution_001.json",
            TurnResolutionType.CONSTRUCT_BUILDING,
            lambda action: action.construct_building_id == "well"
            and action.bank_payment_silver_amount == 1,
            {"resource": "stone", "stated": 1, "bought_with_silver": 1, "spent": 0},
        ),
    ),
)
def test_a_turn_the_bank_paid_says_what_it_named_and_what_the_silver_bought(
    scenario_path: str,
    resolution: TurnResolutionType,
    predicate,
    expected: dict,
) -> None:
    """Falsified by a turn that pays in silver and publishes no cost, which was 28 in 29.

    THE READING ANSWERED ONLY FROM INSIDE THE LOOP THAT FOUND THE MILL'S WAIVER, and counted the
    Bank's wheat alone. So a turn the Bank paid for with no Mill in it had no reading -- which
    is most of what the Bank does -- and no Construct had one whoever paid. The board printed
    nothing about silver over an ordination that spent it, and the building's stone price over a
    Construct that kept the stone.

    NOTHING IS WAIVED AND NOTHING WAIVED IT, and both keys are still published, for the reason
    the Mill's reading publishes the Bank's two: the line adds up the same way every time, and
    a clause has something to go quiet about rather than a missing field.

    Falsify: answer only where a Mill waived; count wheat and not stone; publish the silver as
    though it were waived; publish what was named as though it were spent.
    """
    scenario = load_scenario(scenario_path)
    wanted = _offer_id(scenario, resolution=resolution, predicate=predicate)
    cost = capture_duty(scenario.state, scenario.config, decision_id=wanted)["cost"]

    assert cost == {
        **expected,
        "bought_source": "bank",
        "waived": 0,
        "source": None,
    }


def test_a_construct_nobody_paid_in_silver_is_not_answered_with_a_nought() -> None:
    """Falsified by a cost key on every Construct, which reads as "nothing was bought".

    A BUILDING PAID FOR IN STONE COSTS WHAT ITS CARD SAYS, and the line already prints that.
    The reading is for the turn where something came between the price and the payment; on
    every other turn it stays absent, which is `test_a_turn_nothing_waived_...`'s rule and the
    reason the two could not be merged into "always publish, sometimes zero".
    """
    scenario = load_scenario("scenarios/bank_hire_market_construct_substitution_001.json")
    payload = capture_duty(
        scenario.state,
        scenario.config,
        decision_id=_offer_id(scenario, resolution=TurnResolutionType.CONSTRUCT_BUILDING),
    )

    assert "cost" not in payload


def test_a_turn_nothing_waived_is_not_answered_with_a_nought() -> None:
    """Falsified by a cost key on every turn, which reads as "nothing was waived".

    THE MILL IS THE ONLY WAIVER IN THE GAME, so most ordinations and most alms pay what they
    name. A key saying nought there would be this module answering a question nobody put -- the
    rule `majority_unlocks` and `payout` both follow -- and the board would have to tell "no
    waiver applied" apart from "no waiver was asked about" on its own.
    """
    scenario = load_scenario("scenarios/ordination_hire_mill_merchant_none_001.json")
    payload = capture_duty(
        scenario.state,
        scenario.config,
        decision_id=_offer_id(scenario, resolution=TurnResolutionType.ORDINATION),
    )

    assert "cost" not in payload
    assert "payout" not in payload, (
        "an ordination publishes a payout; it pays no stock, and the waiver is a cost"
    )


@pytest.mark.corpus_pin
def test_what_a_turn_costs_is_the_turn_s_own_and_leaves_the_store(corpus_actions) -> None:
    """Falsified by a published price the seat does not actually pay.

    HELD AGAINST THE STORE ITSELF, over every ordination, every paid alms and every Construct
    the corpus offers. The turn's own hire comes out of the same stock where the Merchant prices
    it there -- the Mill hired for a wheat is a price and not a waiver -- so it is read off the
    turn's `building_hired` events and added back before the two are compared, exactly as
    `_hire_paid_in` does it for a payout.

    AND THE ARITHMETIC THE LINE PRINTS IS CHECKED SEPARATELY FROM THE STORE, which is
    `test_what_a_produce_turn_pays_is_the_turn_s_own_and_adds_up`'s rule: a reading that summed
    its own parts would add up perfectly while the player paid something else.

    AND A READING IS THERE EXACTLY WHERE SOMETHING CAME BETWEEN THE PRICE AND THE PAYMENT. The
    turn's own fields say whether the Bank paid and its own events say whether a Mill waived,
    and the reading is asked of every turn whether or not it is expected -- a reading on a turn
    nothing touched is as wrong as none on a turn the Bank paid.

    THE COUNTS ARE PINNED so that a corpus which stops offering these fails here rather than
    passing an empty loop.
    """
    counts: dict[tuple[str, str], int] = {}
    for _path, scenario, actions in corpus_actions:
        for action in _waiver_offers_of(actions):
            payload = capture_duty(
                scenario.state, scenario.config, decision_id=action_id(action)
            )
            cost = payload.get("cost")
            taken = apply_action(scenario.state, action, scenario.config)
            paid_with_the_bank = action.bank_payment_building_id is not None
            a_mill_waived = any(
                "wheat_waived" in dict(event.details)
                for event in taken.events
                if event.event_type is EventType.BUILDING_BONUS
            )
            assert (cost is not None) == (paid_with_the_bank or a_mill_waived), (
                "%s %s a cost reading; the Bank %s and a Mill %s"
                % (
                    action_id(action),
                    "carries" if cost is not None else "carries no",
                    "paid" if paid_with_the_bank else "did not pay",
                    "waived" if a_mill_waived else "did not waive",
                )
            )
            if cost is None:
                continue
            what = "both" if paid_with_the_bank and a_mill_waived else (
                "bank" if paid_with_the_bank else "mill")
            key = (action.resolution.value, what)
            counts[key] = counts.get(key, 0) + 1

            player = scenario.state.active_player
            stock = cost["resource"]
            before = getattr(scenario.state.player_state(player).resources, stock)
            after = getattr(taken.state.player_state(player).resources, stock)
            paid = before - after - _hire_paid_in(taken, stock)

            assert cost["spent"] == paid, (
                "%s publishes a price of %d %s and the store falls by %d"
                % (action_id(action), cost["spent"], stock, paid)
            )
            # NAMED, LESS WHAT THE BANK BOUGHT, LESS WHAT THE MILL WAIVED, IS THE SPEND. The
            # middle term used to be missing, which held until a seat could own both buildings:
            # the Bank is applied first, so its silver stands in for wheat the seat cannot show
            # and the Mill waives whatever is still shown.
            assert (
                cost["spent"] + cost["waived"] + cost["bought_with_silver"] == cost["stated"]
            ), (
                "%s names %d, the Bank buys %d, the Mill waives %d and %d is spent, which do "
                "not add up"
                % (
                    action_id(action),
                    cost["stated"],
                    cost["bought_with_silver"],
                    cost["waived"],
                    cost["spent"],
                )
            )
            # AND EACH SHARE IS ITS OWN BUILDING'S. The Bank's is the amount the turn itself
            # names; the Mill's is up to the first two of what is still shown.
            if paid_with_the_bank:
                assert cost["bought_with_silver"] == action.bank_payment_silver_amount
                assert cost["resource"] == action.bank_payment_replaced_resource
                assert cost["bought_source"] == "bank"
            else:
                assert (cost["bought_with_silver"], cost["bought_source"]) == (0, None)
            if a_mill_waived:
                assert cost["waived"] == min(
                    cost["stated"] - cost["bought_with_silver"], 2
                ), (
                    "%s waives %d of the %d still shown, and the Mill waives up to the first two"
                    % (
                        action_id(action),
                        cost["waived"],
                        cost["stated"] - cost["bought_with_silver"],
                    )
                )
                assert cost["source"] == "mill"
            else:
                assert (cost["waived"], cost["source"]) == (0, None)

    # 37 TO 38, THE EXTRA ONE BEING A MILL NOBODY PAID FOR:
    # `wagon_yard_active_free_hire_market_mill_alms_001` holds one wheat and gives it in alms,
    # which the Mill waives -- and the Mill is on the market at a price the seat cannot meet, so
    # that turn exists only because the Wagon Yard settles the hire.
    # AND 38 TO 42 WITH THE THREE ORDINATION SCENARIOS written for the Bank-before-Mill order:
    # four more waived turns, all of them ordinations, from the seat that shows two wheat and
    # lets the Bank buy the move the Mill does not cover.
    #
    # AND 42 TO 65 WHEN THE BANK'S TURNS GOT A READING OF THEIR OWN. The 42 are still there --
    # 24 alms and 18 ordinations a Mill waived, one of the 18 paid into by the Bank as well --
    # and beside them are the 19 ordinations and 4 Constructs the Bank paid with no Mill in the
    # turn, which published nothing until `_cost` stopped answering only from inside the loop
    # that found the waiver.
    assert counts == {
        ("give_alms_paid", "mill"): 24,
        ("ordination", "mill"): 17,
        ("ordination", "both"): 1,
        ("ordination", "bank"): 19,
        ("construct_building", "bank"): 4,
    }, "the corpus offers these turns with a cost reading: %s" % (counts,)


def test_a_buildings_yield_is_one_and_an_activitys_scales_with_its_acolytes() -> None:
    """What the engine SENDS as a payout bonus, which the line only prints.

    THE BOARD ADDS NOTHING UP. `payText` prints the extras it is handed and the total it is told,
    so a table of sentences can be entirely right about the wording and say nothing about the
    arithmetic: if a building's yield ever scaled, every one of those rows would still pass while
    the board told a player they were owed six wheat for one Well.

    SO THE CLAIM IS MADE HERE, where the amounts come from. A SPECIAL ACTIVITY PAYS ONE PER
    ACOLYTE -- the Chapter House's whole effect is letting a second one stand there, to a maximum
    of two -- and A BUILDING PAYS ONCE however many people are standing. That is the difference
    the line draws as "+2 Fields, +1 Well", and it is the engine's to keep.

    MEASURED OVER THE CORPUS rather than argued: 490 of 1,774 readings carry a payout, and the
    extras in them are the Well, Chapel, Mint and Quarry at one apiece, with Fields and the Vestry
    at two where a second acolyte stands. The counts are asserted as a floor, so a corpus that
    stopped witnessing the scaled case fails here instead of going quiet.

    Falsify: scale a building's yield; let an activity pay three; send a source the registry does
    not name.
    """
    from pilgrim.rules.duty_enhancements import all_duty_enhancements

    kind = {one.source_key: one.source_type for one in all_duty_enhancements()}
    buildings: dict[str, set[int]] = {}
    activities: dict[str, set[int]] = {}
    readings = scaled = 0
    for path in sorted(glob.glob("scenarios/*.json")):
        try:
            scenario = load_scenario(path)
            actions = [one for one in legal_actions(scenario.state, scenario.config)
                       if isinstance(one, FullTurnAction)]
        except Exception:                                                 # pragma: no cover
            continue
        for action in actions[:30]:
            try:
                said = capture_duty(scenario.state, scenario.config,
                                    decision_id=action_id(action))
            except Exception:                                             # pragma: no cover
                continue
            payout = said.get("payout")
            if not payout:
                continue
            readings += 1
            for extra in payout.get("extras", ()) or ():
                source, amount = extra.get("source"), int(extra.get("amount"))
                assert source in kind, (
                    "%s pays into a line and is in no enhancement the engine registers" % source)
                (activities if kind[source] == "special_activity" else buildings).setdefault(
                    source, set()).add(amount)
                if kind[source] == "special_activity" and amount > 1:
                    scaled += 1

    assert readings > 100, "only %d readings carried a payout, so this proves little" % readings
    # ---- A BUILDING PAYS ONCE.
    assert buildings, "the corpus witnesses no building's yield at all"
    for source, amounts in sorted(buildings.items()):
        assert amounts == {1}, (
            "%s is a building and pays %s, so a second acolyte scaled something that stands "
            "still" % (source, sorted(amounts)))
    # ---- AND AN ACTIVITY PAYS PER ACOLYTE, UP TO TWO.
    assert activities, "the corpus witnesses no activity's yield at all"
    for source, amounts in sorted(activities.items()):
        assert amounts <= {1, 2}, (
            "%s pays %s, and the Chapter House's second acolyte is the only scaling there is"
            % (source, sorted(amounts)))
    assert scaled, (
        "no activity in the corpus pays for a second acolyte, so the claim that one scales is "
        "not exercised at all")


def test_an_offer_says_what_stood_on_its_tile_and_what_the_building_counted_it_as() -> None:
    """Falsified by handing the board a strength it has no way to explain.

    THE BOARD DRAWS PIECES AND THE SCRIPTORIUM PUTS NONE DOWN. On the position below the acting
    seat has one acolyte on the Clerical tile and so does the opposition, and the turn settles a
    MAJORITY. Drawn from the pieces alone that reads as a bug -- one against one, and a majority
    -- so the payload says what the engine counted: one standing, two counted, one against it.

    AND THE SAME THREE KEYS ON A BOARD WITHOUT THE BUILDING, where they agree. They are on every
    offer and not only on raised ones, because a key that appeared when a building was in play
    would have the board reading the building out of the key's own absence -- and "they are the
    same" is a different answer from "nobody said".
    """
    raised = load_scenario("scenarios/scriptorium_active_majority_selected_duty_001.json")
    wanted = _offer_id(raised, resolution=TurnResolutionType.CLERICAL_DEVOTION)
    payload = capture_duty(raised.state, raised.config, decision_id=wanted)
    assert (
        payload["player_acolytes"],
        payload["effective_player_acolytes"],
        payload["competing_acolytes"],
        payload["strength"],
    ) == (1, 2, 1, "majority"), payload

    plain = load_scenario("scenarios/clerical_devotion_chapel_001.json")
    unraised = _offer_id(plain, resolution=TurnResolutionType.CLERICAL_DEVOTION)
    said = capture_duty(plain.state, plain.config, decision_id=unraised)
    assert said["player_acolytes"] == said["effective_player_acolytes"], (
        "a board with no Scriptorium counted a tile higher than it stands: %s" % said
    )

    for scenario in (raised, plain):
        for action in legal_actions(scenario.state, scenario.config):
            if not isinstance(action, FullTurnAction):
                continue
            if action.resolution is TurnResolutionType.TITHE:
                continue
            every = capture_duty(
                scenario.state, scenario.config, decision_id=action_id(action)
            )
            assert {
                "player_acolytes",
                "effective_player_acolytes",
                "competing_acolytes",
            } <= set(every), "an offer was handed no counts at all: %s" % every
