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


def _offered_turn(state, config, decision_id: str) -> FullTurnAction:
    for action in legal_actions(state, config):
        if isinstance(action, FullTurnAction) and action_id(action) == decision_id:
            return action
    raise CannotProject("no turn offered here is %r" % decision_id)
