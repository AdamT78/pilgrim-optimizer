"""What a decision MOVED, beside the projection of where it left the game.

A POSITION CANNOT SAY THIS. Where an acolyte stands is a fact about a position; which acolyte
walked from which tile to which is the difference between two of them, and only the transition
knows. `round_end.moves_from` already makes this argument for the neutral groups; this is the
same projection for the figures a player moves, and the two are deliberately the same shape so
the board can walk either with one routine.

WHY IT WAS WANTED. A game watched back used to show no sowing at all. In play the sow's
animation IS the player's clicking -- each tile pressed places one acolyte, plays its cue and
redraws -- so there was never a routine that replays a sow, because in play nobody needed one.
A review has nobody clicking, the engine applies the whole sow as a single decision, and the
board drew the result with the travel missing. The transport's own button promised otherwise:
"draw the sow and the round end as they happened".

NOTHING NEW IS EMITTED FOR THIS. The sow already states its source and its route -- it has
since the event was written, for the log line -- so this reads what the engine already says
rather than teaching it to say something twice. The route's one spelling is read back through
`event_text.parse_route`, the same parser the log uses, because two readers of one spelling is
how a separator changed for a log line silently stops a drawing.

AND IT IS THE SOW ALONE, FOR NOW. The duty action moves figures too, and most of those
movements the engine does not yet narrate in a form anything could draw: recall says a duty
position and a count rather than which figure left it, and the workforce events speak in pools
-- village, abbey, city -- not board positions. Teaching the transition to say those is its own
piece of work, and this module is where it will land. `sown_moves` is named for what it covers
so that the day it is joined, neither has to pretend to be the other.
"""
from __future__ import annotations

from pilgrim.io.event_text import parse_route
from pilgrim.model.enums import EventType

#: The two ways a pile is picked up and put down one tile at a time. Both state their source and
#: their route in the same two details, which is why one reader serves them.
SOWS = (EventType.SOWING, EventType.SETUP_SOWING)

#: WHAT THE BOARD CALLS THE FIGURE THAT MOVED. The neutral groups are "neutral" in the round
#: end's projection; a player's own figure is this. The board picks a colour from the seat, so
#: the word only has to tell the two kinds apart.
ACOLYTE = "acolyte"


def sown_moves(events) -> list[dict]:
    """Every acolyte a sow put down, in the order the engine put them down.

    ONE MOVEMENT AN ACOLYTE, ALL FROM THE SAME TILE. A mancala sow lifts the whole pile at the
    source and drops one figure on each tile of the route in turn, so the i-th movement is
    "source to route[i]" and the route's own order is the engine's order. Nothing has to be
    diffed and nothing has to be guessed.

    THE SEAT IS THE ACTOR, AND IT IS ALREADY AN INDEX. `state.players[int(player_id)]` is how
    the engine itself looks a player up, so `int(actor)` is the seat the board numbers its
    figures by rather than a mapping invented here.

    A ROUTE THAT REVISITS A TILE IS NOT A SPECIAL CASE. Two acolytes landing on one tile are two
    movements with the same destination, which is what happened and what should be drawn.

    AND A SOW THAT MOVED NOBODY PRODUCES NOTHING, not an empty gesture. A source with no route
    is not a sow the board should animate; it is a decision that did something else.
    """
    moves: list[dict] = []
    for event in events or ():
        if event.event_type not in SOWS:
            continue
        detail = dict(event.details)
        source = detail.get("source")
        if source is None:
            continue
        route = parse_route(str(detail.get("route", "")))
        for landing in route:
            moves.append({
                "what": ACOLYTE,
                "seat": int(event.actor),
                "from": int(source),
                "to": int(landing),
            })
    return moves
