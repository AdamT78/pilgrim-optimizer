"""What one offered turn would settle on its duty tile, projected without taking it.

THE DUTY VALUE IS THE ONE NUMBER THE BOARD CANNOT WORK OUT FOR ITSELF. Everything else a duty
action needs is already in the offers: each Taxation turn spells its own step-I resource and its
own step-II combination, so the board narrows the list it was handed and never composes one. But
the line above the pictures reads "Taxation (DV 2)" and then counts "(0/2)", and that 2 is a
comparison of acolytes made after the sow -- which is the engine's to make and nobody else's.

AND IT IS ASKED FOR ONE DECISION RATHER THAN HUNG ON EVERY OFFER. A single opening position
offers 83 turns and a search walks far more, so a number the search never reads has no business
being computed for each one. The board asks once, when it has narrowed to a tile and an action.
"""

from __future__ import annotations

from pilgrim.io.board.refusal import CannotProject
from pilgrim.model.actions import FullTurnAction, action_id
from pilgrim.model.enums import TurnResolutionType
from pilgrim.rules.transition import (
    apply_action,
    duty_value_for_action,
    legal_actions,
    taxation_majority_unlocks_for_action,
)


def capture_duty(state, config, *, decision_id: str) -> dict:
    """The duty strength and value behind one offered turn, projected from a position.

    The id is the one `/actions.json` gave for that turn, and it is matched against what the
    engine offers HERE rather than trusted -- an id chosen from a board the game has since moved
    on from names no turn in this position, and that is a refusal rather than a reading of
    whichever turn happens to sit in its place.
    """
    action = _offered_turn(state, config, decision_id)
    if action.resolution is TurnResolutionType.TITHE:
        raise CannotProject(
            "%s takes the counter drawn on its tile and settles no duty value" % decision_id
        )
    reading = duty_value_for_action(state, config, action)
    payload = {
        "decision_id": decision_id,
        "duty_position": reading.duty_position,
        "duty_category": reading.duty_category,
        "strength": reading.strength.value,
        "duty_value": reading.duty_value,
        "silver_cost": reading.silver_cost,
    }
    payload.update(_effective_duty_value(state, config, action, reading.duty_value))
    if action.resolution is TurnResolutionType.TAXATION:
        # ONLY TAXATION ASKS WHICH OTHER TILES PAY, so only Taxation is answered. On every other
        # duty the key would be answering a question nobody put, and an empty list would read as
        # "no tile pays" -- which is not the same sentence as "no tile was asked".
        payload["majority_unlocks"] = [
            {
                "duty_position": unlock.duty_position,
                "duty_category": unlock.duty_category,
                "resources": list(unlock.resources),
                "reason": unlock.majority_reason,
                "player_acolytes": unlock.player_acolytes,
                "effective_player_acolytes": unlock.effective_player_acolytes,
                "competing_acolytes": unlock.competing_acolytes,
            }
            for unlock in taxation_majority_unlocks_for_action(state, config, action)
        ]
    return payload


def _effective_duty_value(state, config, action: FullTurnAction, base: int) -> dict:
    """What the duty value will actually be, and what raised it, asked of the turn itself.

    THE READING STOPS WHERE RESOLUTION STARTS, and that is written into
    `duty_value_for_action`: Give Alms, Build Roads, ordination and allocation each raise their
    effective duty value inside their own branch, from a special activity, a building a seat
    already owns, or one the action hires. So the base is all that function can honestly give.

    BUT THE LINE ABOVE THE BOARD COUNTS AGAINST THE EFFECTIVE ONE. "Allocation (DV 1)" over a turn
    that takes two moves is a board contradicting itself -- 411 allocation offers in the scenario
    corpus take more moves than the base duty value, every one of them from an Infirmary the seat
    owns or hires -- and a player cannot be told to spend "up to 2" on a tile that will accept
    four.

    SO IT IS ASKED AND NOT RESTATED. The four branches that raise it are rules, and a copy of them
    here would be a fifth opinion that drifts the first time a fifth source is added -- and
    `duty_enhancements.py` already lists entries marked unimplemented and deferred, so a fifth is
    coming. Applying the turn produces a `duty_resolution` event carrying the effective value and
    a bonus event carrying the amount and its source, so the projection takes the turn in a
    sandbox and reports what the engine said. That is `position_at`'s own rule wearing different
    clothes: ask the engine again rather than remember what it would answer.

    NOTHING IS TAKEN BY ASKING. `apply_action` returns a new state and leaves the caller's alone,
    so this projects without taking exactly as the rest of this module does. Measured at 2.4ms a
    reading, against a payload the board asks for once per narrowed turn rather than per offer --
    see this module's own note on why the duty value is not hung on every action.
    """
    try:
        taken = apply_action(state, action, config)
    except Exception:                                                     # pragma: no cover
        # A TURN THAT WILL NOT APPLY HAS NO EFFECTIVE VALUE TO REPORT, and the base is still true.
        # It cannot happen for a turn `legal_actions` just offered, which is the only kind that
        # reaches here; the guard is against that stopping being so without anybody noticing.
        return {"effective_duty_value": base, "duty_value_bonus": None}

    effective, raises = base, []
    for event in taken.events:
        details = dict(event.details)
        if "effective_duty_value" in details:
            effective = int(details["effective_duty_value"])
        if int(details.get("duty_value_bonus") or 0):
            # THE SOURCE IS WHICHEVER KIND RAISED IT. The Infirmary and the Road Engineer name a
            # building; the Alms House raises it from a special activity and names an activity
            # instead. Both reach the line as one word, because a player reading "+1 (Infirmary)"
            # does not care which of the game's two tables that name came out of.
            raises.append(details.get("building") or details.get("activity"))

    # THE AMOUNT IS THE SUBTRACTION AND NOT A SUM OF THE EVENTS. The effective value is the
    # number the branch actually enforced, so the difference is the raise by definition, and it
    # stays right even if a future source raises it by two or forgets to publish its own event.
    amount = effective - base
    return {
        "effective_duty_value": effective,
        # ONE RAISE NAMES ITS SOURCE; ANYTHING ELSE REPORTS THE NUMBER ALONE. No turn in the
        # scenario corpus has two sources raise one duty value -- each resolution reads exactly
        # one of the four -- and a line that printed the first of two would be lying rather than
        # merely terse. So the source is published only when there is no doubt which it was, and
        # the board's "+1" without a parenthesis is the honest fallback.
        "duty_value_bonus": (
            None
            if amount <= 0
            else {"amount": amount, "source": raises[0] if len(raises) == 1 else None}
        ),
    }

def _offered_turn(state, config, decision_id: str) -> FullTurnAction:
    for action in legal_actions(state, config):
        if isinstance(action, FullTurnAction) and action_id(action) == decision_id:
            return action
    raise CannotProject("no turn offered here is %r" % decision_id)
