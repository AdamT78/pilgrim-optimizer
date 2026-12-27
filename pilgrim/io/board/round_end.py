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
from pilgrim.rules.round_end import CONFESSION_BOX_PIETY_BONUS, round_end_step

# THE RULEBOOK'S OWN STEPS, in its own order and with its own numbers.
STEPS = ("Excess", "Ship", "Season End", "Merchant", "Start Player")

# THE TWO PAUSES, AND WHAT EACH ONE IS ASKING. Both are inside the last step, which is why the
# panel never has to say that two steps are live at once.
PAUSES = {
    TurnPhase.START_PLAYER_CONFESSION: "Confession Box",
    TurnPhase.START_PLAYER_SELECTION: "Start player",
}

RESOLVED, LIVE, AHEAD = "done", "live", "ahead"

# WHICH OF THE TWO THINGS THIS PANEL IS DRAWING, because they share a phase and do not share a
# meaning. ROUND_END is a round that has just finished; OPENING is a game that has not started.
ROUND_END, OPENING, ENDING = "round_end", "setup", "game_end"

# THE OPENING'S OWN TWO STEPS. The rulebook numbers the round end's five and numbers nothing here,
# so these carry no numerals -- the panel's own title says which phase it is drawing and a "1"
# over the only step there is would be a count of nothing.
SETUP_STEPS = ("Start Player", "Setup Sow")

# AND THE LAST SEQUENCE OF ALL IS FOUR, NOT FIVE. The fourth season end is the ship coming
# home after the final round, so the two blocks a round boundary ends on have nothing to
# do: no merchant travels to a round that will not be played, and no start player is named
# for it. What follows the season end is the game ending, which is a block of its own.
GAME_END_STEPS = ("Excess", "Ship", "Season End", "Game End")

# AND THE PARTS UNDER THEM, named rather than spelled inline, so the one guard that holds the
# engine's parts against the board's wording can see the opening's two as well as the round end's
# nine. A key the page has no English for draws as a step that did nothing.
SETUP_PARTS = ("setup_start_player", "setup_sow")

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

# WHICH EVENTS SAY A SEASON CLOSED, taken from the table above rather than named a second time.
# Two of the engine's nine parts sit under the book's "Season End" and between them they are what
# a season closing looks like in the log: the Alms table scored and the neutral groups moved. A
# list written out here would be the same fact with two homes, disagreeing the day a part moves.
SEASON_END_EVENTS = frozenset(
    kind for _, name, kinds in PARTS if name == "Season End" for kind in kinds)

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

# AND WHICH PART CARRIES A LIST OF SEATS, which exactly one does and for one reason.
#
# THE MARKER GOES TO THE HIGHEST EFFECTIVE PIETY, which is real piety plus the Confession Box's
# two for anyone who spent on it. So a seat showing four can take the marker off a seat showing
# five, and the table gives no hint why -- the bonus is temporary and the piety column is real
# piety. The seats who bought it are the explanation, and the board prints them beside their
# piety for as long as the marker is being decided.
#
# READ OFF THE MARKER'S OWN EVENT AND NOT OFF THE POSITION. `start_player_confession_used` is
# cleared the instant the marker is awarded -- by the same transition that creates the pause the
# board is standing in -- so by the time a page can ask, the position no longer knows. The event
# that awarded it lists them, which is the only place the whole set survives: each player answered
# on a decision of their own, so no single position's events hold more than the last one's.
# AND WHERE THE MERCHANT SET OUT FROM, which only his own event knows.
#
# THE POSITION HAS HIM ON THE TILE HE ARRIVED AT. The engine resolves the whole round end inside
# one action, so by the time a board is handed anything the Merchant has already moved -- and a
# wagon animated from where he now stands would roll him one tile further than the game did. The
# event names both ends; this publishes the one the position cannot.
#
# A DUTY AND NOT A POSITION, because that is what the page calls the tile he is standing on. The
# neutral groups' movements are named by ring position and the Merchant's by duty, which looks
# like two vocabularies and is one: each is named the way the thing that moves is keyed.
# AND WHETHER A FIGURE REACHED THE ALMS TABLE, which the position cannot be asked either.
#
# THE WINNER AND THE FIGURE ARE TWO FACTS AND TWO EVENTS. A season end always names a seat that
# leads the table; it moves an acolyte onto it only when the abbey has one to give and the table
# has a space left, and `moved` is the engine's own word for whether it did. A board holding the
# figure back until the step is told has to know which of the two happened -- held back on a
# season end that placed nobody, the figure would never arrive.
#
# WHOSE FIGURE IT IS COMES FROM THE OTHER EVENT, because that is where the seat lives: `who` on
# this part already names the winner, and a second copy of the name beside this flag would be one
# more thing that can disagree with it.
PLACED_ON_THE_TABLE = {
    RoundEndStep.ALMS_SEASON_END: (EventType.ALMS_SEASON_REWARD, "moved"),
}

# AND WHERE THE ALMS DISCS STOOD BEFORE THE SEASON END CLEARED THEM.
#
# THE SAME SHAPE OF FACT AS THE MERCHANT'S DEPARTURE, and published for the same reason: the
# clearing happens inside the action, so the board is handed a track at zero and the row each seat
# stood on survives nowhere it can reach. A panel that reached the step and reset the discs then
# would be resetting something that had been at zero on screen for the whole telling.
#
# NOT PAIRED WITH THE FIGURE. A season end clears the track every time and puts a figure on the
# table only sometimes, so these are two facts about one step and neither implies the other.
CLEARED_FROM = {
    RoundEndStep.ALMS_SEASON_END: (EventType.ALMS_RESET, "from_positions"),
}

DEPARTED_FROM = {
    RoundEndStep.MERCHANT_ADVANCE: (EventType.MERCHANT_ADVANCE, "from_duty"),
}

BONUS_PLAYERS = {
    RoundEndStep.FIRST_PLAYER_MARKER: (EventType.START_PLAYER_MARKER, "confession_bonus_players"),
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
DORMANT = {"live": False, "kind": None, "waiting": None, "asking": None,
           "round": None, "season": None, "steps": [], "moves": []}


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


def _bonus_seats(step, events, state) -> list[str]:
    """The seats that bought the Confession Box's piety, or an empty list for the seven that
    cannot.

    TWO SOURCES, BECAUSE THE FACT LIVES IN TWO PLACES AT TWO MOMENTS. While the boxes are still
    being asked the position knows -- `start_player_confession_used` grows as each player answers
    -- and that is the window a player is actually looking at the table in: they hire a Box and
    expect their piety to say so at once. The field is then cleared by the transition that awards
    the marker, which is the same transition that creates the pause where the question "why did
    that seat win" gets asked, so from there the marker's own event is the only place the whole
    set survives.

    IT WAS ONLY EVER READ OFF THE EVENT, and the board showed nothing between a player hiring a
    Box and the marker landing -- which is most of the phase, and all of it at a table where
    several seats are asked in turn. Reported from the board.

    A COMMA-JOINED STRING IS WHAT THE ENGINE WRITES and a list is what a page can draw, so the
    splitting happens once and here. An empty field is no seats and not one seat called "".
    """
    if step is RoundEndStep.CONFESSION_BOXES:
        return [_seat(player) for player in (state.start_player_confession_used or ())]
    known = BONUS_PLAYERS.get(step)
    if known is None:
        return []
    kind, field = known
    for event in events:
        if event.event_type is not kind:
            continue
        said = str(dict(event.details).get(field) or "")
        return [seat for seat in said.split(",") if seat]
    return []


def _departed_from(step, events) -> str | None:
    """The tile a mover set out from, for the one step whose figure the position has already
    moved."""
    known = DEPARTED_FROM.get(step)
    if known is None:
        return None
    kind, field = known
    for event in events:
        if event.event_type is not kind:
            continue
        said = dict(event.details).get(field)
        return None if said is None else str(said)
    return None


def _placed_a_figure(step, events) -> bool:
    """Whether a season end put an acolyte on the Alms table, for the one step that can.

    FALSE RATHER THAN NULL ON THE EIGHT THAT CANNOT, because the page asks this of every part and
    a missing key reads as an oversight where a false reads as the answer -- the same rule `absent`
    and `asking` are published under.
    """
    known = PLACED_ON_THE_TABLE.get(step)
    if known is None:
        return False
    kind, field = known
    for event in events:
        if event.event_type is kind:
            return bool(dict(event.details).get(field))
    return False


def _cleared_from(step, events) -> list[int] | None:
    """The row each seat's disc stood on before a season end cleared the track, in seat order.

    NULL ON EVERY STEP BUT THE ONE, and on a round end with no season in it -- there is a
    difference between "the track was cleared from here" and "nothing cleared it", and a board
    holding discs back on the second would hold them for ever.

    A LIST, BECAUSE THE PAGE DRAWS ONE ROW PER SEAT. The event carries them joined, a detail value
    being a string, an int or a bool; the splitting belongs on this side of the seam rather than in
    a page that would then own a format it did not choose.
    """
    known = CLEARED_FROM.get(step)
    if known is None:
        return None
    kind, field = known
    for event in events:
        if event.event_type is not kind:
            continue
        said = dict(event.details).get(field)
        if said is None:
            return None
        return [int(one) for one in str(said).split(",") if one.strip() != ""]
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
            # AND THE SEATS THAT BOUGHT THE BOX'S PIETY, on the one part that can have any. The
            # amount is the rules' own number rather than a 2 written on the page.
            "bonus": CONFESSION_BOX_PIETY_BONUS,
            "boosted": _bonus_seats(step, events or (), state),
            # AND WHERE THE MERCHANT SET OUT FROM, null on the eight that do not travel.
            "from": _departed_from(step, events or ()),
            # AND WHETHER THIS STEP PUT A FIGURE ON THE ALMS TABLE, false on the eight that never
            # do. The board holds that figure off the table until the step is told.
            "placed": _placed_a_figure(step, events or ()),
            # AND WHERE THE ALMS DISCS STOOD BEFORE IT CLEARED THEM, null on the eight that clear
            # nothing. The board holds them there until the step is told.
            "discs": _cleared_from(step, events or ()),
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


def _opening(state) -> bool:
    """Whether this game has not started yet, which no phase can answer on its own.

    A GAME OPENS AT `start_player_selection`, THE SAME PHASE AS EVERY ROUND BOUNDARY, and then
    takes one setup sow per seat, which is a phase of its own. So the opening spans a phase with
    a question and a phase without one, and neither alone says which it is.

    THE ENGINE PUBLISHES THE ANSWER AS A PAIR and the pair is read rather than rebuilt: a setup
    sow is required and not every seat has taken one. A null start player is true at the same
    moment and is NOT this question -- it stops being true the instant somebody is named, with
    three setup sows still to come.

    UNTIL THIS EXISTED THE PANEL LIED AT EVERY GAME'S FIRST POSITION. The phase is a pause, so
    the reading went live and reported the cap, the Ship, a season end and the Merchant as
    Resolved over a table where nothing had been played. Nothing threw; it simply said so.
    """
    return bool(state.setup_sow_required) and not bool(state.setup_sow_complete)


def _seat(player) -> str | None:
    """A seat in the engine's own words, or None where there is no seat to name."""
    return None if player is None else str(player.name).lower()


def _setup_part(key: str, *, spoke: bool, asking: bool = False, who=None, **extra) -> dict:
    """One line of the opening, in the shape the round end's parts have.

    THE SAME SHAPE SO THE PANEL HAS ONE DRAWING. A block is a block: the page words a part by its
    key and knows nothing about which reading it came from, so the opening gets blocks and lines
    for free rather than a second renderer that would drift from the first.

    AND THE SOW'S TWO NUMBERS RIDE ON ITS OWN PART AND NOWHERE ELSE. Giving the round end's nine a
    null `done` and a null `of` apiece, so that every part has every field, would be nine
    placeholders for a thing only one of them can say.
    """
    return dict({"key": key, "status": "runs", "spoke": spoke, "absent": False,
                 "asking": asking, "who": who}, **extra)


def _setup_reading(state) -> dict:
    """The opening, as two blocks: who begins, and how far the setup sows have got."""
    naming = state.phase is TurnPhase.START_PLAYER_SELECTION
    sown = len(state.setup_sow_completed_by or ())
    steps = [
        # NOTHING IS SAID ABOUT WHO BEGINS WHILE IT IS STILL BEING ASKED. The block carries the
        # question and no result, for the reason the round end's live block does: a line naming
        # a start player over a table still choosing one would be the panel answering itself.
        #
        # AND `spoke` IS WHAT SAYS SO, NOT A BLANKED SEAT. This was written to blank `who` while
        # the question was open as well, which a mutation showed changed nothing twice over: the
        # position carries no start player at the opening until one is named, and the page draws
        # a part's line only when it has spoken. Two guards on one claim, neither reachable. The
        # seat is read straight, and `spoke` is the claim.
        {"n": None, "name": "Start Player",
         "state": LIVE if naming else RESOLVED,
         "word": "Decision" if naming else "Resolved",
         "parts": [_setup_part(SETUP_PARTS[0], spoke=not naming, asking=naming,
                               who=_seat(state.start_player))]},
        {"n": None, "name": "Setup Sow",
         "state": AHEAD if naming else LIVE,
         "word": "Pending" if naming else "Decision",
         # AND WHO IT IS WAITING FOR, which is the one thing a watcher wants off this block. A
         # setup sow is not answered in the panel -- it is taken on the wheel -- so the part is
         # not `asking`; it names the seat the table is waiting on and nothing more.
         "parts": [_setup_part(SETUP_PARTS[1], spoke=not naming,
                               who=None if naming else _seat(state.active_player),
                               done=sown, of=int(state.player_count))]},
    ]
    return {
        "live": True,
        "kind": OPENING,
        "waiting": "player",
        # THE OPENING ASKS THE SAME QUESTION A ROUND BOUNDARY DOES and then asks for sows, which
        # nothing pauses on -- a sow is taken on the wheel, not answered here.
        "asking": PAUSES.get(state.phase),
        # AND NO ROUND AND NO SEASON. A game that has not started is not a round that has ended;
        # the panel's own title says "Setup phase" and a 1 here would be a round nobody played.
        "round": None,
        "season": None,
        "steps": steps,
        # A SETUP SOW MOVES ACOLYTES AND NOT THE NEUTRAL GROUPS, so there is never a walk to draw.
        "moves": [],
    }


def _ending_reading(state, events, moves, spoken) -> dict:
    """The last sequence a game runs, which ends with the game rather than with a next round.

    FOUR BLOCKS AND NOT FIVE. The Merchant travels to a round that will not be played and the
    start player is named for the same one, so neither has anything to do here. What follows
    the season end is the game ending, and that is the block the panel counts to.

    AND IT PAUSES NOWHERE. Both of a round boundary's pauses live under Start Player, which is
    not here, so nothing is being asked and nobody is being waited on -- which is what lets the
    page tell a record from a question without being told which this is.

    THE ROUND AND THE SEASON ARE THE POSITION'S OWN, for the one reason that holds all through
    this sequence: the engine stopped where it stands rather than advancing past it. Every
    other record is about the value the engine has already left behind.
    """
    live_at = len(GAME_END_STEPS) - 1
    return {
        "live": True,
        "kind": ENDING,
        "waiting": None,
        "asking": None,
        "round": int(state.timing.round_number),
        "season": int(state.timing.season_number),
        "steps": [
            _step(i, name, live_at,
                  _parts_under(name, spoken, state, None, events or ()))
            for i, name in enumerate(GAME_END_STEPS)
        ],
        "moves": moves,
    }


def _round_that_ended(state, events) -> int | None:
    """Which round this record is about, in the engine's own words.

    NOT THE ROUND THE BOARD STANDS IN, which is the next one. A round end is asked about after
    the engine has advanced: at the Start Player question closing round 1 the position already
    reads round 2, so a panel that titled its record from the position called round 1's end
    "Round 2" -- and every building arriving in round 2 turned live on the stack while the record
    of round 1 was still being told.

    READ AND NOT SUBTRACTED. `ROUND_ADVANCE` carries both sides of the step it made, so the round
    that closed is a thing the engine says; working it out as "the position's round, less one"
    would be the board holding an opinion about what a round number means.
    """
    # AND THE LAST ROUND OF ALL ADVANCES INTO NOTHING, so there is no ROUND_ADVANCE to read.
    # The ship returning ends the round and the game together and the engine stops where it
    # stands -- so on that one record the position's own round IS the round that ended, which
    # is the opposite of every other record and for the same reason: what the engine did not
    # do. Read before the loop, because the loop would find nothing and answer None.
    if state.game_over:
        return int(state.timing.round_number)
    for event in events or ():
        if event.event_type is EventType.ROUND_ADVANCE:
            said = dict(event.details or ()).get("from_round")
            if isinstance(said, int):
                return int(said)
    return None


def _season_of_the_closing_round(state, events) -> int:
    """Which season the closing round belonged to.

    NOT A SUM OF ROUNDS. Seasons are ship-triggered here -- `is_season_end` in
    pilgrim/rules/timing.py says so of its own round cadence -- so the season of a given round is
    not arithmetic anybody may do; the position is the only thing that knows.

    AND THE POSITION'S OWN SEASON IS THE ANSWER EXCEPT ON THE RECORD THAT CLOSED ONE. A season
    end advances the season inside the same sequence the panel is drawing, so on that one record
    the position has already moved on and the record belongs to the season before it. Which
    records those are is not guessed: the engine's season-end events say so.
    """
    now = int(state.timing.season_number)
    # AND THE FOURTH SEASON IS NOT ADVANCED PAST, which is written into the engine's own
    # game-end branch: there is no fifth season to move into, so it stops at four. The record
    # of that season end therefore belongs to the season the position is already in, and
    # taking one off it -- right on every other record -- would title the end of the game
    # "Season 3".
    if state.game_over:
        return now
    closed = any(event.event_type in SEASON_END_EVENTS for event in events or ())
    return now - 1 if closed and now > 1 else now


def capture_round_end(state, config, events=()) -> dict:
    """What the round end's panel draws, or that there is nothing for it to draw.

    `live` false is the ordinary state of the board: a round is being played and the panel
    carries the season clock instead. It is a reading and not a refusal because the panel is
    always on screen -- the space is reserved either way -- so "no round end" is an answer the
    page asks for every time it takes a position, not an error it recovers from.
    """
    # THE OPENING FIRST, BECAUSE IT SHARES A PHASE WITH A ROUND BOUNDARY AND NOT ITS MEANING.
    # Asked before the pause table, so a game's first position is never read as a round that has
    # just finished.
    if _opening(state):
        return _setup_reading(state)
    moves = moves_from(events)
    # WHAT THE ROUND END HAS SAID SO FAR, as a set of kinds. At the first pause the marker has
    # not been awarded and at the second it has, so the same reading taken twice in one round end
    # answers differently -- which is the point: a part speaks when the engine says it did.
    spoken = frozenset(event.event_type for event in events or ())
    asking = PAUSES.get(state.phase)
    # AND THE LAST SEQUENCE OF ALL PAUSES NOWHERE, WHICH IS NOT THE SAME AS NOT HAPPENING. The
    # fourth season end is the ship returning to the site it started on after the final round;
    # nothing follows it, so there is no next round to advance to and nobody to ask about a
    # start player. Read by the pause table alone, the one season end that decides the game
    # was the only one the panel never drew -- it ran, in full, and the board said nothing.
    #
    # SO A FINISHED GAME WITH A SEQUENCE BEHIND IT IS LIVE AND ASKS NOTHING. `asking` stays
    # None, which is what the page already reads to tell a question from a record.
    if state.game_over and events:
        return _ending_reading(state, events, moves, spoken)
    if asking is None:
        # A ROUND END CAN BE OVER AND STILL HAVE MOVED SOMETHING. The engine runs the whole
        # sequence inside one action unless it has to ask, so the position the board is handed
        # is often past the end of it -- and the movements still have to be drawn.
        return dict(DORMANT, moves=moves)
    live_at = len(STEPS) - 1
    return {
        "live": True,
        "kind": ROUND_END,
        # THE ONE THING THE PANEL HAS TO KNOW ABOUT A LIVE STEP: whether it is resolving or
        # waiting on somebody. Both pauses wait on a player; nothing else pauses at all.
        # NOBODY IS WAITED ON ONCE THE GAME IS OVER. Both pauses wait on a player; the last
        # sequence waits on no one, because there is no decision left to take.
        "waiting": None if asking is None else "player",
        "asking": asking,
        # WHICH ROUND AND SEASON THE RECORD IS ABOUT, which is not where the position stands.
        "round": _round_that_ended(state, events or ()),
        "season": _season_of_the_closing_round(state, events or ()),
        "steps": [_step(i, name, live_at,
                        _parts_under(name, spoken, state, ASKED_BY.get(state.phase),
                                     events or ()))
                  for i, name in enumerate(STEPS)],
        "moves": moves,
    }
