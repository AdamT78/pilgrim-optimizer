"""The positions the board can be opened at, written down one at a time.

NOT THE SCENARIO FOLDER, AND THAT IS THE WHOLE POINT. scenarios/ holds hundreds of fixtures the
engine is tested against, and nearly all of them are about a rule applied inside a turn -- "a
free hire may sit beside a paid one" is a question for the rules and there is nothing to see.
Offering all of them to somebody looking for something to LOOK AT is a great many doors to the
wrong rooms, so this list is short, hand-written, and grows one entry at a time, each added
because somebody wanted to see that thing drawn.

AND THE PRESS COUNT IS A JUDGEMENT ABOUT WHAT THE POSITION IS FOR, WHICH IS EASY TO GET
BACKWARDS. "A season ends" was written at two presses, which put the board past the round end
with every step already resolved -- the one thing the entry exists to show had happened before
you arrived. It stands one press in instead: the last turn of the season taken, End Turn
waiting, so pressing it runs the sequence in front of you. A position meant for watching
something happen must stop BEFORE it happens, and a position meant for looking at something
drawn must stop after.

A POSITION IS A STARTING PLACE AND A NUMBER OF PRESSES. The starting place is a scenario by name
or a file of our own; the presses are how many offered turns to take before handing the board
over, and they are written here rather than worked out, because what a position is FOR is a
human judgement. Two of the entries below land on a question the board asks and the rest open
where they stand: a position meant for looking at a building would be ruined by pressing past
the turn that shows it.

AND A RULE FIXTURE IS NOT A BOARD, WHICH COST THREE ENTRIES. The scenarios named for a
building put that building on a player's board and then EMPTY THE MARKET -- `building_market:
[]` -- so the rule under test stands alone with nothing else in the way. Perfectly right for
the engine, and a position no game can reach: a real board always has twelve buildings in the
market. Opened on the board it read as three separate faults at once -- no building stack at
all, the map and turn controls sitting where the stack should have started because that is
what they are placed against, and the player board saying "Also held: Scriptorium" because
that line is for a building owned and NOT in the stack. One missing market, three symptoms,
and the board honestly drawing a position that cannot happen. The three entries carry their
own files now: the same fixture with the market put back, less the building the player holds
-- which the engine refuses to have in both places at once, and rightly.

NOT `replays/` EITHER, WHICH IS A DIFFERENT THING WEARING A SIMILAR NAME. That folder is
gitignored scratch -- saved transcripts somebody cut by hand to start from, read by no code
here. These are committed, named, and listed on the setup sheet. A saved transcript is the
obvious third source for an entry below, and nothing supports it yet because the eight written
down did not need it: a position pinned from a real game would be the reason to add it.

AND THE POSITION TRAVELS INSIDE THE SAVE. A scenario names its setup by path, which is why one
cannot be written into a transcript as it stands -- the path means nothing to a reader holding
only the file. `opened` resolves that path once, here, and hands back a scenario with the setup
merged into it and the path dropped. What comes out is the shape a transcript already carries,
so recording, resuming and taking a turn back need to know nothing about any of this, and a
recording of a game opened this way still replays when the scenario on disk has moved on.
"""

from __future__ import annotations

import pathlib
from typing import Any

from pilgrim.io import scenarios

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCENARIOS = ROOT / "scenarios"
POSITIONS = ROOT / "positions"


# THE GAME BEING OVER IS SOMEWHERE TO LAND. Spelt once so a guard and an entry cannot disagree
# about how it is written down.
OVER = "the game is over"


class Unknown(ValueError):
    """Asked for a position that is not on the list."""


class Position:
    """One entry: where to start, how far to press, and what it is for."""

    def __init__(self, key: str, title: str, note: str, *,
                 scenario: str | None = None, file: str | None = None,
                 presses: int = 0, lands_on: str | None = None,
                 shows: str | None = None, alms_row: int | None = None) -> None:
        if (scenario is None) == (file is None):
            raise ValueError("a position starts from a scenario or from a file, not both")
        self.key = key
        self.title = title
        self.note = note
        self.scenario = scenario
        self.file = file
        self.presses = int(presses)
        # WHAT IT SHOULD LAND ON, SO A GUARD CAN SAY SO. None means it opens where it stands
        # and presses nothing; OVER means it presses until the game is over and there is
        # nothing left to offer, which is a landing like any other and the one the end of game
        # view will be built against.
        self.lands_on = lands_on
        # WHAT THE NOTE PROMISES, IN A FORM A GUARD CAN READ. The notes are the feature and
        # they are also prose, which drifts: "somebody owns a Bank and it is their turn" was
        # true the day it was written and nothing was holding it to the position. `shows` is
        # the building the player to act must hold; `alms_row` is the row a disc must rest on.
        self.shows = shows
        self.alms_row = alms_row

    @property
    def path(self) -> pathlib.Path:
        if self.scenario is not None:
            return SCENARIOS / ("%s.json" % self.scenario)
        return POSITIONS / str(self.file)

    def described(self) -> dict:
        return {"key": self.key, "title": self.title, "note": self.note,
                "presses": self.presses, "lands_on": self.lands_on,
                "from": self.scenario or self.file}


# THE LIST. Add to it when you want to see something on the board that is hard to play to.
THE_POSITIONS: tuple[Position, ...] = (
    Position(
        "confession_box", "The Confession Box is offered",
        "A round end with the Box owned and active, so the question is asked and its clock "
        "runs. For the Decline and Use buttons, the clock, and what the panel does after.",
        file="confession_box_on_a_full_board.json", presses=2,
        lands_on="start_player_confession"),
    # THE FOUR SEASON ENDS, AND THERE ARE EXACTLY FOUR. A season ends when a round moves the
    # ship onto a Pilgrimage Site, and the fourth is the ship arriving back at the site the
    # game was set up on after the last round -- so the fourth season end IS the end of the
    # game, and the position that used to be called "the last round of a game" was this one
    # wearing another name. See the game-end branch in `transition` for the rule.
    #
    # ONE GAME, PLAYED FORWARD. All four are the same table at rounds 9, 14, 22 and 26, the
    # later three reached by playing the first one on rather than by editing a round number
    # into a state -- an alms track, a ship and a set of holdings that agree with each other
    # is the point of them, and hand-set timing agrees with nothing.
    Position(
        "season_end", "Season 1 is about to end",
        "The last turn of the last round of the first season, taken, with End Turn still to "
        "press. Press it and the whole round end runs in front of you, Season End included.",
        scenario="alms_season_end_unique_leader_001", presses=1,
        lands_on="end_turn"),
    Position(
        "season_two_end", "Season 2 is about to end",
        "The same game five rounds on, at the last turn of the second season with End Turn "
        "still to press. For a season end that is not the first one.",
        file="season_two_about_to_end.json", presses=1,
        lands_on="end_turn"),
    Position(
        "season_three_end", "Season 3 is about to end",
        "The same game again at the third season's last turn. The season after this one is "
        "the last, so this is the end that sets up the end of the game.",
        file="season_three_about_to_end.json", presses=1,
        lands_on="end_turn"),
    Position(
        "season_four_end", "Season 4 is about to end",
        "The last turn of the last round there is. Press End Turn and the ship comes back to "
        "the site it started on: the fourth season end and the end of the game in one "
        "sequence. For the end of game view, which is not built yet.",
        file="season_four_about_to_end.json", presses=1,
        lands_on="end_turn"),
    Position(
        "own_a_chapel", "A building you already own",
        "The seat to act owns a Chapel. It is the same full board as the three above, with the "
        "one difference that the building it holds is not one of the single-act cards -- so its "
        "corner is the one place a hire could still be asked for on a card nobody can hire.",
        file="chapel_on_a_full_board.json", shows="chapel"),
    Position(
        "scriptorium", "A Scriptorium, active",
        "Somebody owns a Scriptorium and it is their turn. For showing what the building does.",
        file="scriptorium_on_a_full_board.json", shows="scriptorium"),
    Position(
        "customs_house", "A Customs House, active",
        "Somebody owns a Customs House and it is their turn, with taxation in reach. For "
        "showing what the building does.",
        file="customs_house_on_a_full_board.json", shows="customs_house"),
    Position(
        "bank", "A Bank, active",
        "Somebody owns a Bank and it is their turn. For showing what the building does.",
        file="bank_on_a_full_board.json", shows="bank"),
    # THREE BUILDINGS IN ONE TURN, WHICH IS WHAT THIS ONE IS FOR. The Wagon Yard hires the
    # Infirmary for no fee, the Infirmary buys a second step, and the seat holds one wheat for
    # two -- so the second is paid in the Bank's silver, on the player's own counters. Asked for
    # on 28 December 2026 so that the turn could be pressed rather than described.
    Position(
        "wagon_yard_infirmary_bank", "A Wagon Yard, an Infirmary and a Bank",
        "The seat to act owns a Wagon Yard and a Bank, holds one wheat and two silver, and an "
        "Infirmary is on the market. Take the Infirmary for no fee with the Wagon Yard, Ordain "
        "twice, and pay the wheat you are short in silver on your own board.",
        file="wagon_yard_infirmary_and_bank_on_a_full_board.json", shows="wagon_yard"),
    # A BANK'S ONE TRANSACTION, SPENT WHERE THE PLAYER MAY NOT HAVE MEANT TO SPEND IT. The seat
    # holds no wheat, so the Infirmary's fee can only be met in the Bank's silver -- and a Bank
    # stands in once a turn. Hired, the Infirmary's extra Ordain has nothing left to pay for
    # it, or for the first one either. No bad play is prevented on this board; asked for on
    # 30 December 2026 so the trade could be pressed and judged.
    Position(
        "bank_spent_on_a_fee", "A Bank spent on a hire's fee",
        "The seat to act owns a Bank, holds three silver and no wheat, and an Infirmary is on "
        "the market for one wheat. Hire the Infirmary and its fee is paid in the Bank's silver "
        "-- the Bank's one use this turn -- so no Ordain can be paid for afterwards and only "
        "the Tithe is left. Leave the Infirmary alone and the Bank's silver pays for one Ordain.",
        file="bank_spent_on_a_fee_on_a_full_board.json", shows="bank"),
    # TWO BUILDINGS THAT BOTH CHANGE A SOW, IN ONE HAND. The Kogge changes where the sow may go
    # and the Cloisters adds a figure at the end and takes one back, so the two do not depend
    # on each other and the position is for seeing that they do not get in each other's way.
    # Asked for on 30 December 2026, with the Cloisters made one rule.
    Position(
        "kogge_and_cloisters", "A Kogge and a Cloisters",
        "The seat to act owns a Kogge and a Cloisters and has two acolytes in the City. The "
        "Kogge lights Build Roads and Allocation from the City as well as Produce and Give "
        "Alms. When the second acolyte is down the Cloisters puts one figure more a tile "
        "further, and you pick one up from the sown path: an earlier one to skip its tile, the "
        "last one for a turn that skips nothing.",
        file="kogge_and_cloisters_on_a_full_board.json", shows="kogge"),
    # THE THREE BUILDINGS THAT MOVE ONE ACOLYTE, IN ONE HAND. Two of them ask before the sow and
    # one after the turn is resolved, and the third is the reason this exists: played on
    # 31 December 2026, a Library could be asked its question on a served board and could not be
    # answered. Asked for the same day, so that all three could be pressed rather than described.
    Position(
        "dormitory_inquisition_library", "A Dormitory, an Inquisition and a Library",
        "The seat to act owns all three, with two acolytes in the City, one on Clerical and "
        "one on Give Alms. Before the sow, the Dormitory's bolt brings one home from either "
        "tile and the Inquisition's sends one out of the City to any Duty tile. Once your "
        "duty action or Tithe is confirmed, the Library's bolt sends one from the City to a "
        "Duty tile or to your Abbey. A sow out of the City followed by a Tithe leaves the "
        "City empty, and then the Library has nobody to send.",
        file="dormitory_inquisition_and_library_on_a_full_board.json", shows="dormitory"),
    # THE TWO PASSIVE BUILDINGS IN ONE HAND, WHERE BOTH WOULD CHANGE THE SAME TILE. The
    # Scriptorium adds one to the count on every duty tile the seat stands on and the Customs
    # House hands over the Taxation majority outright, so on a Taxation the second leaves the
    # first nothing to do -- and the board draws a tile dark or ghosted and never both. Asked
    # for on 31 December 2026, with that rule built, so the pair could be pressed.
    Position(
        "scriptorium_and_customs_house", "A Scriptorium and a Customs House",
        "The seat to act owns both, with one acolyte each on Produce, Give Alms, Allocation "
        "and Taxation. The other seat outnumbers it on Taxation and on Produce and is level "
        "on Give Alms. Its figure on Taxation is dark and the other three tiles carry a "
        "ghost. Choose Taxation and every one of its figures goes dark, the ghosts go, and "
        "Taxation takes three resources. Choose anything else and the ghosts stay where "
        "they were.",
        file="scriptorium_and_customs_house_on_a_full_board.json", shows="customs_house"),
    Position(
        "alms_four", "The Alms track at row 4",
        "A disc resting on row 4, the second of the three reward rows. For drawing the track "
        "with somebody that far up it.",
        scenario="alms_season_end_no_abbey_forfeit_001", alms_row=4),
    Position(
        "alms_six", "The Alms track at row 6",
        "A disc resting on row 6, the top of the track and its last reward row. No scenario "
        "reaches it, so this position is our own.",
        file="alms_track_at_six.json", alms_row=6),
)

BY_KEY = {one.key: one for one in THE_POSITIONS}


def listed() -> dict:
    """Every position, in the order they are written above."""
    return {"positions": [one.described() for one in THE_POSITIONS]}


def the(key: str) -> Position:
    """The position written down under this key, or a refusal naming the ones that are.

    ONE PLACE ASKS WHETHER A KEY IS KNOWN. The server needs the entry (for its press count) and
    the transcript (to start from), and when each looked the key up for itself the list of what
    exists was written twice -- so a mutation that emptied one refusal left the other answering,
    and both guards passed.
    """
    one = BY_KEY.get(str(key))
    if one is None:
        raise Unknown("no position is written down under %r; the list holds %s"
                      % (key, ", ".join(sorted(BY_KEY))))
    if not one.path.is_file():
        raise Unknown("the position %r names %s, which is not there" % (one.key, one.path.name))
    return one


def opened(key: str) -> dict[str, Any]:
    """A transcript that starts the board at one position, ready for POST /start.

    THE SETUP IS MERGED IN AND THE PATH IS DROPPED, which is what makes the result a save
    rather than a reference to one. See this file's own docstring.
    """
    one = the(key)
    merged = scenarios.scenario_with_setup_merged(one.path)
    return {"setup": {"player_count": int(merged.get("player_count", 2)),
                      "seed": 1, "deterministic": True, "scenario": merged},
            "decisions": []}
