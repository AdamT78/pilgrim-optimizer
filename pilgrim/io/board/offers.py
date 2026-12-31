"""What one offered turn ANSWERS, in the board's own terms.

THE BOARD NARROWS AND NEVER BUILDS. It filters the turns the engine offers by what the player has
said, and the confirm lights when one is left. That works only while the things a player can say
tell every pair of offers apart -- and nothing stated which things those were, so nothing could
check it. A field could be added to `FullTurnAction`, start separating turns, and no test would
fail: the only symptom is a confirm that stays dark in a position nobody plays.

SO THE ANSWERS ARE WRITTEN DOWN HERE, and every field of the action is in exactly one of two
tables. `ANSWERS` are the things a player can say. `ATTRIBUTED` are the things that follow from an
answer and are never asked -- which building carried a route is attributed to the walk, and where
a building was hired from is attributed to the building, because it stands in one place. The two
tables together are held against `dataclasses.fields` by
`tests/test_board_offer_sheet.py`, so a thirty-sixth field fails on the day it arrives.

THE WALK IS THE PLAYER'S AND NOT THE ACTION'S. `route` is what the sow KEPT; under the Cloisters a
player walks one placement further and gives one up. So the walk answer is every candidate path
that ends in this action's route with this action's omission, recovered through the engine's own
`sow_routes` helpers rather than by parsing an id. A board that compared its walk against `route`
would match nothing at all -- see finding 1 of
`docs/architecture/board_engine_seam_review_and_plan.md`.

NOTHING READS THIS YET. It is step 1 of that document: the guard arrives before the behaviour, so
the measurements the plan rests on become tests before anything is built on them.
"""

from __future__ import annotations

import dataclasses
from typing import Any

from pilgrim.model.actions import (
    BuildingConversionStep,
    BuildingRelocationStep,
    FullTurnAction,
    action_id,
)
from pilgrim.model.enums import EventType
from pilgrim.rules.special_activities import allocation_outcome
from pilgrim.rules.sow_routes import walks_reaching
from pilgrim.rules.transition import (
    conversion_step_trade,
    relocation_step_move,
    roads_in_construct_plan,
    turn_step_id,
)

# WHAT A PLAYER CAN SAY, and which fields of the action each thing accounts for.
ANSWERS: dict[str, tuple[str, ...]] = {
    "walk": ("origin", "route", "sow_route_omitted_location"),
    "tile": ("selected_duty",),
    "resolution": ("resolution",),
    "ordination": ("ordination_steps",),
    "tithe": ("tithe_resource",),
    "tax_i": ("taxation_step1_resource",),
    "tax_ii": ("taxation_step2_resources",),
    "allocation": ("allocation_moves",),
    "alms": ("alms_payment_silver", "alms_payment_wheat"),
    "donated_building": ("donate_building_id",),
    # AND CONSTRUCT IS TWO ANSWERS AND NOT ONE, which the pair hid. Which building is put up and
    # how many roads are laid are asked by different controls -- a card, and a press that adds a
    # road -- and the engine already keeps them in two fields. One answer per field, so each can
    # be matched on its own.
    "built": ("construct_building_id",),
    "roads": ("construct_plan",),
    "hire": ("hired_building_id",),
    "payment": ("hire_payments",),
    "bank": (
        "bank_payment_building_id",
        "bank_payment_replaced_resource",
        "bank_payment_silver_amount",
    ),
    "scriptorium": ("effective_acolyte_building_id",),
    "customs_house": ("taxation_majority_building_id",),
    "wagon_yard": ("free_hire_enabler_building_id", "free_hire_target_building_id"),
}

# AND WHAT FOLLOWS FROM AN ANSWER RATHER THAN BEING ASKED. The reason is kept beside each because
# an attribution nobody can argue with is an attribution nobody checks: the test holds every one
# of these against the corpus, and a building offered from two sources in one position fails it.
ATTRIBUTED: dict[str, tuple[str, str]] = {
    "sow_route_building_id": ("walk", "the walk names which building carried it"),
    "sow_route_secondary_building_id": ("walk", "the walk names which building carried it"),
    "sow_route_building_source": ("sow_route_building_id", "a building stands in one place"),
    "sow_route_secondary_building_source": (
        "sow_route_secondary_building_id",
        "a building stands in one place",
    ),
    "hired_building_source": ("hired_building_id", "a building stands in one place"),
    "bank_payment_building_source": (
        "bank_payment_building_id",
        "a building stands in one place",
    ),
    "effective_acolyte_building_source": (
        "effective_acolyte_building_id",
        "a building stands in one place",
    ),
    "taxation_majority_building_source": (
        "taxation_majority_building_id",
        "a building stands in one place",
    ),
    "free_hire_target_building_source": (
        "free_hire_target_building_id",
        "a building stands in one place",
    ),
    "action_type": ("resolution", "every full turn carries the same one"),
}

# HOW EACH ANSWER IS ASKED AND MATCHED, which is the parameter half of the live-question rule.
#
# A QUESTION IS ASKED ONLY WHILE THE OFFERS STILL STANDING DISAGREE ABOUT IT. Where they all
# agree there is nothing to ask and the board says what is in use; where they disagree, an answer
# that may be "none" stands for "none" when unpressed only if "none" is among the live values.
# The logic lives in the page -- these are the parameters it reads.
#
# `whole` MEANS THE ANSWER IS COMPARED ENTIRE AND HAS NO PARTIAL. An allocation arrangement and a
# Give Alms payment are each matched against an offer complete: a half-built one matches nothing,
# which is true rather than a limitation -- it is not a turn the engine offers.
QUESTIONS: dict[str, dict[str, Any]] = {
    "walk": {"label": "where the acolytes were sown", "can_be_none": False, "match": "exact"},
    "tile": {"label": "which duty tile", "can_be_none": False, "match": "exact"},
    "resolution": {"label": "which duty action", "can_be_none": False, "match": "exact"},
    "ordination": {"label": "which moves, and how many", "can_be_none": True, "match": "whole"},
    "tithe": {"label": "which tithe resource", "can_be_none": True, "match": "exact"},
    "tax_i": {"label": "which resource to take", "can_be_none": True, "match": "exact"},
    "tax_ii": {"label": "which resources the paying tiles give", "can_be_none": True,
               "match": "whole"},
    "allocation": {"label": "where the acolytes end up", "can_be_none": True, "match": "whole"},
    "alms": {"label": "what is given away", "can_be_none": True, "match": "whole"},
    "donated_building": {"label": "which building is donated", "can_be_none": True,
                         "match": "exact"},
    "built": {"label": "which building is put up", "can_be_none": True, "match": "exact"},
    # THE COUNT AND NOT THE PHRASE. `construct_plan` is a sentence the engine composes -- "road",
    # or "road + road_engineer_extra_road" where the Road Engineer has bought another -- and what
    # a player says is how many. See `roads_in_construct_plan`, which is the engine reading its
    # own sentence rather than the board learning to.
    "roads": {"label": "how many roads", "can_be_none": True, "match": "exact"},
    "hire": {"label": "which building is hired", "can_be_none": True, "match": "exact"},
    "payment": {"label": "what each hire is paid with", "can_be_none": True, "match": "whole"},
    "bank": {"label": "what the Bank pays in place of", "can_be_none": True, "match": "whole"},
    "scriptorium": {"label": "which building stands in for an acolyte", "can_be_none": True,
                    "match": "exact"},
    "customs_house": {"label": "which building carries the majority", "can_be_none": True,
                      "match": "exact"},
    "wagon_yard": {"label": "which free hire is taken", "can_be_none": True, "match": "whole"},
}


def sown_walks(action: FullTurnAction, board) -> tuple[tuple[int, ...], ...]:
    """Every path the player could have walked that ends in this action's placements.

    THE ENGINE'S OWN ANSWER, which is what keeps this from becoming a second opinion about where
    a sow may go. Since step 3 it is also the inverse of the one spelling an offer keeps: the
    offer holds one order of its placements and `walks_reaching` returns every walk that lands
    on them, so a player clicking the tiles in another order still arrives here.
    """
    return tuple(
        (action.origin,) + tuple(placements)
        for placements in walks_reaching(
            origin=action.origin,
            route=tuple(action.route or ()),
            omitted_location=action.sow_route_omitted_location,
            board=board,
            with_kogge="kogge" in {
                action.sow_route_building_id, action.sow_route_secondary_building_id
            },
        )
    )


def answers_for(action: FullTurnAction, board) -> dict[str, Any]:
    """One offered turn as the things a player says to reach it."""
    return {
        "walk": {
            "paths": sown_walks(action, board),
            "given_up": action.sow_route_omitted_location,
        },
        "tile": action.selected_duty,
        "resolution": action.resolution.value,
        "ordination": tuple(
            step.value if hasattr(step, "value") else step
            for step in (action.ordination_steps or ())
        ),
        "tithe": action.tithe_resource,
        "tax_i": action.taxation_step1_resource,
        # SORTED, BECAUSE IT IS A MULTISET. The engine writes step II canonically and the player
        # may press the same resources in any order; two spellings of one answer are one answer.
        "tax_ii": tuple(sorted(action.taxation_step2_resources or ())),
        # THE OUTCOME AND NEVER THE PATH, which is the engine's own rule: `allocation_outcome`
        # drops any space that ends level, so a move out and back is no turn at all.
        "allocation": allocation_outcome(tuple(action.allocation_moves or ())),
        "alms": (action.alms_payment_silver, action.alms_payment_wheat),
        "donated_building": action.donate_building_id,
        "built": action.construct_building_id,
        "roads": roads_in_construct_plan(action.construct_plan),
        "hire": action.hired_building_id,
        "payment": tuple(action.hire_payments or ()),
        "bank": (
            action.bank_payment_building_id,
            action.bank_payment_replaced_resource,
            action.bank_payment_silver_amount,
        ),
        "scriptorium": action.effective_acolyte_building_id,
        "customs_house": action.taxation_majority_building_id,
        "wagon_yard": (
            action.free_hire_enabler_building_id,
            action.free_hire_target_building_id,
        ),
    }


def oblate_in_progress(state) -> str | None:
    """Which Oblate spent the turn in progress, or None if one did not.

    THE TURN ARRIVES ALREADY SPENT, so the board has nothing to infer it from. An acolyte shortage
    is settled the moment a seat is handed a turn it cannot sow: no action was pressed, no sow was
    walked, and the only record that it happened at all is the engine's ACOLYTE_SHORTAGE event. A
    board that guessed from an empty sow and a committed resolution would be reading tea leaves --
    and would say the same thing about a turn that was spent some other way.

    THE OUTCOME IS THE ENGINE'S WORD AND NOT A SECOND OPINION. Which of the three movements the
    rule chose depends on the abbey, and the board does not get to work that out: it is in the
    event because `apply_oblate` put it there.
    """
    for event in state.turn_progress.events:
        if event.event_type is EventType.ACOLYTE_SHORTAGE:
            return str(dict(event.details).get("outcome") or "") or None
    return None


def alms_rows_that_paid(state) -> tuple[tuple[int, str], ...]:
    """Which crossed Alms rows took their effect without being asked about, and what each did.

    THE PLAYER DID NOT PRESS THESE, which is the whole reason they need saying. A row the player
    answers is a row they already know about -- they pressed it. Rows 2 and 6 are taken by the
    rule, so a serf leaves the Village and appears somewhere else with nothing on screen to say
    why, and the board can only tell them if it knows it happened.

    A ROW THAT MOVED NOBODY IS NOT NEWS. Crossing a row with an empty Village changes nothing, and
    a sentence about it would be reporting a non-event; the log records it either way.

    AND AUTOMATIC MEANS "NEVER PENDING", not "not row 4". Which rows the player answers is a
    config fact -- see `optional_threshold_rows` -- so this asks whether THIS turn held the row
    back rather than comparing against a number the engine does not spell.
    """
    asked = {
        int(dict(event.details).get("threshold", -1))
        for event in state.turn_progress.events
        if event.event_type is EventType.ALMS_THRESHOLD_PENDING
    }
    paid = []
    for event in state.turn_progress.events:
        if event.event_type is not EventType.ALMS_THRESHOLD_REWARD:
            continue
        details = dict(event.details)
        row = int(details.get("threshold", -1))
        if row in asked or not details.get("moved"):
            continue
        paid.append((row, str(details.get("reward") or "")))
    return tuple(paid)


def capture_offers(actions, board) -> dict[str, Any]:
    """The sheet: every offered turn with its answers, and the ones no press can separate."""
    offers = [
        {
            "id": action_id(action),
            "answers": answers_for(action, board),
            # AND HOW MANY MOVES ITS ARRANGEMENT SPENDS, WHICH IS NOT AN ANSWER. The board counts
            # it against the duty value -- "(1/2)" on the line -- and it is the engine's own
            # spelling of the arrangement rather than anything a player says.
            #
            # IT DOES NOT FOLLOW FROM THE ANSWER, which is why it is published rather than worked
            # out on the page. The answer is the OUTCOME, the spaces that ended up changed, and a
            # net of one acolyte can be reached by a two-move path where the direct move is not
            # open: 100 of the corpus's 2,196 arrangements spend more moves than their outcome
            # lifts. A page counting the lift would print the wrong number in every one of them.
            "allocation_cost": len(action.allocation_moves or ()),
        }
        for action in actions
        if isinstance(action, FullTurnAction)
    ]
    by_answer: dict[str, list[str]] = {}
    for offer in offers:
        by_answer.setdefault(repr(offer["answers"]), []).append(offer["id"])
    return {
        "questions": QUESTIONS,
        "offers": offers,
        # WHAT NO PRESS CAN TELL APART, PUBLISHED RATHER THAN HIDDEN. A board that simply left the
        # confirm dark would be the one outcome with nothing on screen saying why.
        "inseparable": [ids for ids in by_answer.values() if len(ids) > 1],
    }


def capture_step_moves(state, config, steps) -> dict[str, dict[str, Any]]:
    """Where each offered relocation takes an acolyte from, and where it puts them.

    THE ANSWER IS NOT THE MOVE, which is the whole reason this is projected rather than left to
    the page. A step carries `selected_position` -- the tile the player presses -- and which end
    of the move that is depends on the building: the Dormitory's tile gives an acolyte up, the
    Inquisition's and the Library's receive one. A board that read the direction off the building
    would be keeping that rule in a second place, and the engine already answers it by applying
    the step.

    KEYED ON THE DECISION ID, so the server merges it into the list it already has rather than
    rebuilding one. A position offering no relocation projects to an empty map, which is most of
    them.

    A STEP THAT IS NOT A RELOCATION IS NOT IN HERE AT ALL -- not with a null move -- so the key
    is present exactly where it means something.
    """
    return {
        turn_step_id(step): dict(zip(("from", "to"), relocation_step_move(state, config, step)))
        for step in steps
        if isinstance(step, BuildingRelocationStep)
    }


def capture_step_trades(state, config, steps) -> dict[str, dict[str, Any]]:
    """What each offered conversion hands over and what it brings in.

    THE DIRECTION IS NOT THE TRADE, for the reason a relocation's answer is not its move. A step
    says `sell_wheat_for_silver` and an amount; that it costs one wheat and pays two silver is
    the Brewery's rule, and with a Bank in hand the same step may cost a silver instead. The
    board frames the stocks a trade moves and says the trade on its line, so it is told which
    and how many rather than reading them off a name.

    KEYED ON THE DECISION ID and merged by the server, as the moves are. A step that is not a
    conversion is not in here at all.
    """
    return {
        turn_step_id(step): conversion_step_trade(state, config, step)
        for step in steps
        if isinstance(step, BuildingConversionStep)
    }


def capture_answers(state, config) -> dict[str, Any]:
    """The answer sheet for a position, as a projection like the board's others.

    THE SAME SHEET `capture_offers` BUILDS, from a state rather than from a list of offers. The
    server holds a Session and hands over the list it already enumerated, because enumerating a
    position twice to draw one page is the thing step 2 removed. A recorder has no session and no
    list, so it gets this.
    """
    from pilgrim.rules.transition import legal_actions

    return capture_offers(legal_actions(state, config), config.board)


def every_field_is_accounted_for() -> tuple[set[str], set[str]]:
    """The two tables against the action itself: what is claimed twice, and what is claimed not at all."""
    named = [field for fields in ANSWERS.values() for field in fields] + list(ATTRIBUTED)
    actual = {field.name for field in dataclasses.fields(FullTurnAction)}
    twice = {name for name in named if named.count(name) > 1}
    return twice, actual.symmetric_difference(named)
