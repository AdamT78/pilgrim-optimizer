"""The round end as the board reads it: which of the rulebook's five steps the game stands in.

THE RULEBOOK'S FIVE AND NOT THE ENGINE'S NINE. `ROUND_END_SEQUENCE` holds nine steps because the
engine does nine things; the rulebook numbers five, and the panel is drawn from the rulebook so a
player who learned the game from the book is already fluent in it. Everything the engine does that
the book does not number resolves inside the step it belongs to -- the neutral acolytes inside
Season End, the Trade Routes inside Merchant, the Confession Box and the marker inside Start
Player -- and none of it is named here.

AND A STEP SAYS WHAT IT DID IN GENERIC WORDS, NOT WHAT THE FIGURES WERE. "The Merchant moves",
never which tile; "the neutral acolytes move", never from where. The detail is the log's to tell,
and keeping it there is what lets the panel read the same at two seats and at four.

SO WHAT THIS PUBLISHES IS WHICH PARTS SPOKE, AND THE PAGE SAYS WHAT TO CALL THEM. A round end does
nine things and most rounds only five of them do anything: whether the cap took anything, whether
a season ended, whether the groups moved, are facts only the engine's events can settle, and they
are settled here. The ENGLISH is the board's -- a wording table on the page -- because "Merchant
moves" is how this board talks and not a rule about the game.

WHERE THE GAME CAN BE STANDING, WHICH IS ONE PLACE. The engine applies a round end inside a single
action and pauses exactly twice, both of them inside Start Player: the Confession Box, in the turn
order the round was played in, and the choice of who begins the next round. So by the time a page
can ask, the first four steps have run -- there is no moment the board can observe with the
Merchant half-resolved. Pacing the sequence step by step is a different piece of work and wants
the engine to publish the burst as it applies it; this reading is what the panel can be told today.
"""

from pilgrim.model.enums import EventType, RoundEndStep, TurnPhase
from pilgrim.rules.round_end import round_end_step

# THE RULEBOOK'S OWN STEPS, in its own order and with its own numbers.
STEPS = ("Excess", "Ship", "Season End", "Merchant", "Start Player")

# THE TWO PAUSES, AND WHAT EACH ONE IS ASKING. Both are inside the last step, which is why the
# panel never has to say that two steps are live at once.
PAUSES = {
    TurnPhase.START_PLAYER_CONFESSION: "Confession Box",
    TurnPhase.START_PLAYER_SELECTION: "Start player",
}

RESOLVED, LIVE, AHEAD = "done", "live", "ahead"

# THE ENGINE'S NINE UNDER THE RULEBOOK'S FIVE, and the events each one states itself with.
#
# THIS IS THE WHOLE OF THE MAPPING AND IT IS WRITTEN DOWN ONCE. Every part belongs to exactly one
# of the book's steps -- the neutral groups under Season End, the Trade Routes under Merchant
# where the book puts them, the Confession Box, the marker and the choice under Start Player --
# and the order here is `ROUND_END_SEQUENCE`'s, so the panel's reading of a round end is the
# order the engine actually resolved it in.
#
# AND "SPOKE" IS AN EVENT AND NEVER A DIFFERENCE BETWEEN TWO POSITIONS. A projection that worked
# out whether the cap took anything by comparing resources before and after would be deciding
# something the engine already decided -- and it decides it in these events. Measured over whole
# games at two, three and four players: the round advance, the Merchant and the marker speak
# every round; a season end four times a game; the cap between nought and seventeen times; the
# Trade Routes never, which is what INERT means.
PARTS = (
    (RoundEndStep.EXCESS_CAP, "Excess",
     (EventType.EXCESS_RESOURCE_CAP,)),
    (RoundEndStep.ROUND_ADVANCE, "Ship",
     (EventType.ROUND_ADVANCE, EventType.SHIP_ADVANCE)),
    (RoundEndStep.ALMS_SEASON_END, "Season End",
     (EventType.ALMS_SEASON_END,)),
    (RoundEndStep.DUMMY_SEASON_MOVE, "Season End",
     (EventType.DUMMY_ACOLYTE_MOVE,)),
    (RoundEndStep.MERCHANT_ADVANCE, "Merchant",
     (EventType.MERCHANT_ADVANCE,)),
    (RoundEndStep.TRADE_ROUTE_INCOME, "Merchant",
     (EventType.TRADE_ROUTE_INCOME,)),
    (RoundEndStep.CONFESSION_BOXES, "Start Player",
     (EventType.CONFESSION_BOX_BONUS, EventType.CONFESSION_BOX_DECLINED)),
    (RoundEndStep.FIRST_PLAYER_MARKER, "Start Player",
     (EventType.START_PLAYER_MARKER,)),
    (RoundEndStep.START_PLAYER_SELECTION, "Start Player",
     (EventType.START_PLAYER_SELECTION,)),
)

# WHICH PART NAMES A SEAT, AND WHICH FIELD OF ITS EVENT HOLDS ONE.
#
# EXACTLY ONE DOES, AND THAT IS THE DESIGN'S OWN EXCEPTION. A round end reads the same at every
# table -- that is what keeps the panel identical at two seats and at four -- except for who leads
# the Alms table at a season end, which with the neutral groups' movement is one of the two things
# a player cannot pick up off the board at a glance. Everything else is the log's.
#
# AND IT IS THE ENGINE'S WINNER, NOT A SEAT THE BOARD WORKED OUT. `ALMS_SEASON_END` carries the
# leader it scored, tie-break and all; a projection that re-read the alms positions to find the
# highest would be deciding a thing the engine has already decided, and deciding it by a rule it
# does not hold.
NAMES = {
    RoundEndStep.ALMS_SEASON_END: "winner",
}

# AND WHICH PART EACH PAUSE IS STANDING IN, beside the words the panel puts on it. Two tables and
# not one dictionary of pairs, because `asking` is what the panel prints and this is which block
# the question belongs inside -- the panel needs both and they are different kinds of thing.
ASKED_BY = {
    TurnPhase.START_PLAYER_CONFESSION: RoundEndStep.CONFESSION_BOXES,
    TurnPhase.START_PLAYER_SELECTION: RoundEndStep.START_PLAYER_SELECTION,
}

# WHICH OF THE RULEBOOK'S STEPS A MOVEMENT BELONGS TO, by the event the engine states it with.
# The board draws these; the panel names the step they happened under.
#
# ONE ENTRY AND NOT THREE. The Merchant's walk and the Alms acolyte's are movements this will
# carry too, and the shape below has room for them -- what it does not have is a diff. A board
# that worked a movement out from two positions would be deciding something the engine already
# decided, and the engine decides it in these events.
MOVES = {
    EventType.DUMMY_ACOLYTE_MOVE: (3, "neutral"),
}


def moves_from(events) -> list[dict]:
    """The movements a round end made, in the order the engine made them.

    A POSITION CANNOT SAY THIS. Where the neutral groups stand is a fact about a position; which
    figure walked from which tile to which is the difference between two of them, and only the
    transition knows. So this is a projection of what a decision DID, beside the projection of
    where it left the game.

    AND IT IS ONE FIGURE A TILE, which is what makes "from this tile to that one" enough for the
    board to draw: the two groups never share a tile and neither stacks on itself, guarded in
    tests/test_dummy.py. Without that the board would have to be told which group a figure
    belongs to before it could point at one.
    """
    moves = []
    for event in events or ():
        known = MOVES.get(event.event_type)
        if known is None:
            continue
        step, what = known
        detail = dict(event.details)
        moves.append({
            "step": step,
            "what": what,
            "group": detail.get("group"),
            "from": int(detail["from_position"]),
            "to": int(detail["to_position"]),
        })
    return moves

# THE READING FOR A BOARD WITH NO ROUND END RUNNING, named rather than restated. The build needs
# to say it too -- the recordings it reads are regions of a position in the middle of a round, so
# there is no recorded round end to project and inventing one would put a sequence on the page
# that no game produced -- and two statements of one shape is how a field goes missing from one
# of them.
DORMANT = {"live": False, "waiting": None, "asking": None, "steps": [], "moves": []}


def _no_neutral_groups(state) -> bool:
    """Whether this table has neutral groups at all.

    AT FOUR PLAYERS THERE ARE NONE. Every chair is taken, so nothing stands in for an empty one,
    and the step has no movement to make and no line to draw -- the panel leaves it out rather
    than printing that nothing happened, because nothing COULD happen.

    ASKED OF THE POSITION AND NOT OF A SEAT COUNT. The board already keys its neutral figures by
    this same vector, so a `player_count == 4` branch here would be a second way of asking one
    question, waiting to disagree with the first the day a variant seats four and keeps a group.

    AND ASKED STRAIGHT, WITH NO FALLBACK. This was written `getattr(state, "dummy_acolytes", None)`
    and then `getattr(groups, "total", None) or ()`, which looked careful and was the opposite:
    the field is `total_count`, so every table on every round came back with no neutral groups and
    the step was dropped from the panel at two players as well as at four. A default turned a
    wrong name into a plausible answer. Nothing here is optional -- a position always has its
    groups, even when they are empty -- so a missing field should raise and say so.
    """
    return state.dummy_acolytes.total_count == 0


def _named_by(step, says, events) -> str | None:
    """The seat a part names, read off the event that names it, or None for the eight that do not.

    THE FIRST EVENT OF THE PART'S OWN KINDS THAT CARRIES THE FIELD. A round end emits its events
    in the order it resolved, and a step emits its own once -- so "the first" and "the only" are
    the same event here, and asking for the first is what keeps this honest if a step ever emits
    two.

    AND THE DETAILS ARE TURNED INTO A MAPPING BEFORE THEY ARE ASKED, which is not ceremony. They
    arrive as a tuple of pairs, so `field in event.details` compares a name against pairs, finds
    nothing, and reports that no event carried it -- true-looking, always false, and silent. The
    same shape of fault as a default over a misspelled field, caught the same way: by measuring a
    real game rather than by reading the line. `moves_from` above takes the dict for this reason.
    """
    field = NAMES.get(step)
    if field is None:
        return None
    for event in events:
        if event.event_type not in says:
            continue
        detail = dict(event.details)
        if field in detail:
            return str(detail[field])
    return None


def _parts_under(block: str, spoken: frozenset, state, asked: object, events) -> list[dict]:
    """The engine's parts belonging to one of the rulebook's steps, in the engine's order."""
    out = []
    for step, under, says in PARTS:
        if under != block:
            continue
        out.append({
            "key": step.value,
            # AND THE SEAT IT NAMES, WHERE IT NAMES ONE. Null for the eight that do not, so the
            # page reads one shape for every part rather than testing which kind it has.
            "who": _named_by(step, says, events or ()),
            # THE ENGINE'S OWN WORD FOR WHETHER THE STEP IS DOING ITS JOB. The Trade Routes are
            # INERT until the map lands -- the step runs every round and pays nobody -- and a
            # panel that drew that as an ordinary silence would be hiding a part of the game
            # that is not built yet. Published rather than inferred from a silent step, because
            # "did nothing this round" and "does nothing yet" are different sentences.
            "status": round_end_step(step).status,
            "spoke": any(kind in spoken for kind in says),
            # ONLY ONE PART CAN BE MISSING FROM A TABLE, and this is it.
            "absent": step is RoundEndStep.DUMMY_SEASON_MOVE and _no_neutral_groups(state),
            "asking": step is asked,
        })
    return out


def _step(index: int, name: str, live_at: int, parts: list[dict]) -> dict:
    """One block of the panel: its number, its name, how far the sequence has got past it, and
    the engine's own parts that resolved under it."""
    if index < live_at:
        said = {"state": RESOLVED, "word": "Resolved"}
    elif index == live_at:
        said = {"state": LIVE, "word": "Decision"}
    else:
        said = {"state": AHEAD, "word": "Pending"}
    return dict(said, n=index + 1, name=name, parts=parts)


def capture_round_end(state, config, events=()) -> dict:
    """What the round end's panel draws, or that there is nothing for it to draw.

    `live` false is the ordinary state of the board: a round is being played and the panel
    carries the season clock instead. It is a reading and not a refusal because the panel is
    always on screen -- the space is reserved either way -- so "no round end" is an answer the
    page asks for every time it takes a position, not an error it recovers from.
    """
    moves = moves_from(events)
    # WHAT THE ROUND END HAS SAID SO FAR, as a set of kinds. At the first pause the marker has
    # not been awarded and at the second it has, so the same reading taken twice in one round end
    # answers differently -- which is the point: a part speaks when the engine says it did.
    spoken = frozenset(event.event_type for event in events or ())
    asking = PAUSES.get(state.phase)
    if asking is None:
        # A ROUND END CAN BE OVER AND STILL HAVE MOVED SOMETHING. The engine runs the whole
        # sequence inside one action unless it has to ask, so the position the board is handed
        # is often past the end of it -- and the movements still have to be drawn.
        return dict(DORMANT, moves=moves)
    live_at = len(STEPS) - 1
    return {
        "live": True,
        # THE ONE THING THE PANEL HAS TO KNOW ABOUT A LIVE STEP: whether it is resolving or
        # waiting on somebody. Both pauses wait on a player; nothing else pauses at all.
        "waiting": "player",
        "asking": asking,
        "steps": [_step(i, name, live_at,
                        _parts_under(name, spoken, state, ASKED_BY.get(state.phase),
                                     events or ()))
                  for i, name in enumerate(STEPS)],
        "moves": moves,
    }
