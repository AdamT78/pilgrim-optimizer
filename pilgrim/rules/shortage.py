"""The ACOLYTE SHORTAGE rule, and the Oblate that answers it.

THE RULEBOOK, VERBATIM: "If, at the start of a player's turn, they have no acolytes in the city or
on Duties and therefore cannot execute the move element of their turn, they must 'Oblate'. Either,
move 1 acolyte from the abbey to the city, or, if the abbey is empty, move 1 serf from the village
to the abbey, paying no grain. This ends their turn."

THE SEAT CHOOSES NOTHING, which is the whole shape of this module. "Either ... or, if the abbey is
empty" is a condition and not an offer: a seat with an acolyte in the abbey must move that one, and
only an empty abbey reaches the village. So the engine settles the outcome and the board shows one
press. That is why `oblate_outcome` returns the answer rather than a list of answers.

AND IT IS THE ORDINATION'S TWO STEPS WITH THE GRAIN WAIVED. `pilgrim.rules.ordination` already
moves a serf from the village to the abbey (ordain) and an acolyte from the abbey to the City
(mission), each for one wheat. The Oblate is those same two movements, chosen by the abbey rather
than by the player, and free -- "paying no grain" is the clause that matters, because the ordination
step refuses outright at zero wheat and a seat in shortage is often a seat with nothing.

AN EMPTY ABBEY COSTS TWO TURNS, WHICH IS DELIBERATE. The village serf lands in the ABBEY, not the
City, so the seat still has nobody in the City or on a Duty and is in shortage again next turn --
when the abbey is no longer empty, so that turn moves the acolyte onward. Two turns to recover from
an empty abbey, one from a stocked one. The tempting bug is to be helpful and chain them.

NOBODY TO OBLATE WITH IS A TURN THAT MOVES NOBODY. The rulebook gives no branch for an empty abbey
AND an empty village, because play is not expected to reach it. The seat is skipped -- but it still
presses End Turn, like any other Oblate, because a turn that vanishes without a press reads as a
dropped turn rather than a skipped one.
"""

from __future__ import annotations

from dataclasses import replace

from pilgrim.model.state import PlayerState

OBLATE_MISSION = "mission"
OBLATE_ORDAIN = "ordain"
OBLATE_NOBODY = "none"

CITY_POSITION = 0


def seat_is_short(player_state: PlayerState) -> bool:
    """Is this seat unable to sow, because it has nobody in the City or on a Duty?

    THE NINE POSITIONS ARE THE CITY AND THE EIGHT DUTY TILES, so the rulebook's "no acolytes in
    the city or on Duties" is one number: nothing anywhere on the mancala.

    COMMITTED ACOLYTES DO NOT COUNT, and that is the rule rather than an oversight. A seat with
    four acolytes at the alms table, on roads or at shrines still cannot sow, because none of them
    is in the City or on a Duty -- so such a seat IS short and must Oblate.
    """
    return player_state.workforce.mancala_total == 0


def oblate_outcome(player_state: PlayerState) -> str:
    """Which of the three the rule settles on for this seat. The seat does not choose."""
    if player_state.workforce.abbey > 0:
        return OBLATE_MISSION
    if player_state.workforce.village > 0:
        return OBLATE_ORDAIN
    return OBLATE_NOBODY


def apply_oblate(player_state: PlayerState) -> tuple[PlayerState, str]:
    """Perform the Oblate the rule settles on, and say which it was.

    No resource changes hands in any of the three outcomes: the grain is waived.
    """
    outcome = oblate_outcome(player_state)
    workforce = player_state.workforce

    if outcome == OBLATE_MISSION:
        mancala = list(workforce.mancala)
        mancala[CITY_POSITION] += 1
        return (
            replace(
                player_state,
                workforce=replace(
                    workforce, abbey=workforce.abbey - 1, mancala=tuple(mancala)
                ),
            ),
            outcome,
        )

    if outcome == OBLATE_ORDAIN:
        return (
            replace(
                player_state,
                workforce=replace(
                    workforce, village=workforce.village - 1, abbey=workforce.abbey + 1
                ),
            ),
            outcome,
        )

    return player_state, outcome
