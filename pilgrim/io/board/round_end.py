"""The round end as the board reads it: which of the rulebook's five steps the game stands in.

THE RULEBOOK'S FIVE AND NOT THE ENGINE'S NINE. `ROUND_END_SEQUENCE` holds nine steps because the
engine does nine things; the rulebook numbers five, and the panel is drawn from the rulebook so a
player who learned the game from the book is already fluent in it. Everything the engine does that
the book does not number resolves inside the step it belongs to -- the neutral acolytes inside
Season End, the Trade Routes inside Merchant, the Confession Box and the marker inside Start
Player -- and none of it is named here.

AND A STEP SAYS THAT IT HAS RESOLVED AND NOT WHAT IT DID. What it did is the log's to tell. That
is what keeps this reading identical at two seats and at four: a round where four seats returned
resources and one where nobody did produce the same five lines.

WHERE THE GAME CAN BE STANDING, WHICH IS ONE PLACE. The engine applies a round end inside a single
action and pauses exactly twice, both of them inside Start Player: the Confession Box, in the turn
order the round was played in, and the choice of who begins the next round. So by the time a page
can ask, the first four steps have run -- there is no moment the board can observe with the
Merchant half-resolved. Pacing the sequence step by step is a different piece of work and wants
the engine to publish the burst as it applies it; this reading is what the panel can be told today.
"""

from pilgrim.model.enums import TurnPhase

# THE RULEBOOK'S OWN STEPS, in its own order and with its own numbers.
STEPS = ("Excess", "Ship", "Season End", "Merchant", "Start Player")

# THE TWO PAUSES, AND WHAT EACH ONE IS ASKING. Both are inside the last step, which is why the
# panel never has to say that two steps are live at once.
PAUSES = {
    TurnPhase.START_PLAYER_CONFESSION: "Confession Box",
    TurnPhase.START_PLAYER_SELECTION: "Start player",
}

RESOLVED, LIVE, AHEAD = "done", "live", "ahead"

# THE READING FOR A BOARD WITH NO ROUND END RUNNING, named rather than restated. The build needs
# to say it too -- the recordings it reads are regions of a position in the middle of a round, so
# there is no recorded round end to project and inventing one would put a sequence on the page
# that no game produced -- and two statements of one shape is how a field goes missing from one
# of them.
DORMANT = {"live": False, "waiting": None, "asking": None, "steps": []}


def _step(index: int, name: str, live_at: int) -> dict:
    """One line of the panel: its number, its name and how far the sequence has got past it."""
    if index < live_at:
        return {"n": index + 1, "name": name, "state": RESOLVED, "word": "Resolved"}
    if index == live_at:
        return {"n": index + 1, "name": name, "state": LIVE, "word": "Decision"}
    return {"n": index + 1, "name": name, "state": AHEAD, "word": "Pending"}


def capture_round_end(state, config) -> dict:
    """What the round end's panel draws, or that there is nothing for it to draw.

    `live` false is the ordinary state of the board: a round is being played and the panel
    carries the season clock instead. It is a reading and not a refusal because the panel is
    always on screen -- the space is reserved either way -- so "no round end" is an answer the
    page asks for every time it takes a position, not an error it recovers from.
    """
    asking = PAUSES.get(state.phase)
    if asking is None:
        return dict(DORMANT)
    live_at = len(STEPS) - 1
    return {
        "live": True,
        # THE ONE THING THE PANEL HAS TO KNOW ABOUT A LIVE STEP: whether it is resolving or
        # waiting on somebody. Both pauses wait on a player; nothing else pauses at all.
        "waiting": "player",
        "asking": asking,
        "steps": [_step(i, name, live_at) for i, name in enumerate(STEPS)],
    }
