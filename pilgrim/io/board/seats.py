"""Every seat's own numbers, projected from a position.

MOVED OUT OF THE RECORDER for the reason the buildings payload was: a command-line script was the
only thing that could ask for it, and a served game needs the same answer without writing a file
first. See pilgrim/io/board/buildings.py.
"""

from __future__ import annotations

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.resources import Resources
from pilgrim.model.special_activities import (
    MAX_SPECIAL_ACTIVITY_ACOLYTES,
    SPECIAL_ACTIVITY_IDS,
)
from pilgrim.rules.buildings import (
    BUILDING_BANK,
    available_player_board_slots,
    used_player_board_slots,
)
from pilgrim.model.enums import TurnResolutionType
from pilgrim.rules.duty_enhancements import enhancements_by_source
from pilgrim.rules.ordination import ORDINATION_STEP_TYPES, ordination_step_refusal
from pilgrim.rules.round_end import EXCESS_RESOURCE_CAP, _resource_cap_updates
from pilgrim.rules.scoring import score_all_players
from pilgrim.rules.special_activities import special_activity_capacity
from pilgrim.rules.transition import _bank_source_available_this_turn, duty_action_refusal


class Engine:
    """The handful of engine names this recorder uses, so one import feeds every call."""

    __slots__ = ("load", "scores", "activity_ids", "activity_max", "resources",
                 "resource_cap", "resource_cap_updates", "slots_used", "slots_free",
                 "activity_capacity", "boosts_by_source", "ord_steps", "ord_refusal",
                 "bank", "bank_in_hand", "duty_actions", "duty_refusal")

    def __init__(self, **named):
        for key, value in named.items():
            setattr(self, key, value)


def _engine() -> Engine:
    """Import the engine, or say plainly why it could not be."""
    return Engine(
        load=load_scenario,
        scores=score_all_players,
        activity_ids=tuple(SPECIAL_ACTIVITY_IDS),
        activity_max=int(MAX_SPECIAL_ACTIVITY_ACOLYTES),
        resources=Resources,
        resource_cap=int(EXCESS_RESOURCE_CAP),
        resource_cap_updates=_resource_cap_updates,
        slots_used=used_player_board_slots,
        slots_free=available_player_board_slots,
        activity_capacity=special_activity_capacity,
        boosts_by_source=enhancements_by_source,
        ord_steps=tuple(ORDINATION_STEP_TYPES),
        ord_refusal=ordination_step_refusal,
        bank=BUILDING_BANK,
        bank_in_hand=_bank_source_available_this_turn,
        duty_actions=tuple(TurnResolutionType),
        duty_refusal=duty_action_refusal,
    )


def _silver_that_could_stand_in(state, config, player, eng: Engine) -> int:
    """How much silver a Bank could pay in wheat's place for this seat, which is none without one.

    THE SEAT TO ACT IS ASKED OF THE TURN, AND EVERY OTHER SEAT OF ITS OWN BOARD. A Bank the acting
    seat hired this turn is in hand and one whose transaction is spent is not, and only the engine
    knows either -- so that seat's answer is `_bank_source_available_this_turn`, the question the
    enumeration asks before it offers an ordination paid in silver. Nobody else has a turn to ask
    about, so a seat that is not acting has a Bank where it holds one.
    """
    player_state = state.player_state(player)
    if player == state.active_player:
        in_hand = eng.bank_in_hand(state, config) is not None
    else:
        in_hand = eng.bank in player_state.player_board_slots.active_buildings
    return int(player_state.resources.silver) if in_hand else 0


def _resource_caps(eng: Engine) -> dict:
    """Which resources the round end caps, and at what, asked of the rule rather than listed.

    round_end.py's cap is a function with no set to read -- it tests stone and wheat by name and
    says nothing about silver -- so the question is put to it the only way that cannot go stale:
    a purse one over the cap in every resource, and whatever comes back changed is capped.

    NULL MEANS UNCAPPED AND NOT UNKNOWN. The player board writes "(<=6)" beside wheat and stone
    and the infinity sign beside silver, and that difference is a rule rather than a layout
    choice, so it travels as one.
    """
    over = eng.resource_cap + 1
    probed = eng.resource_cap_updates(eng.resources(stone=over, silver=over, wheat=over))
    return {
        name: (int(probed[name][1]) if name in probed else None)
        for name in ("wheat", "stone", "silver")
    }


def capture(state, config, eng: Engine) -> dict:
    """Every seat's own numbers, in seat order, with the ceilings the tables draw around them."""
    scores = eng.scores(state, config)
    seats = []
    for seat, (player, score) in enumerate(scores.items()):
        player_state = state.player_state(player)
        workforce = player_state.workforce
        slots = player_state.player_board_slots
        seats.append(
            {
                "seat": int(seat),
                "acting": player == state.active_player,
                # THE MARKER RIDES THE SEAT AND NOT THE TABLE'S HEADER, which is how Dune
                # Imperium's panels carry it and the reason it is a per-seat flag here.
                "first_player": state.first_player_marker == player,
                "village": int(workforce.village),
                "abbey": int(workforce.abbey),
                "resources": {
                    "wheat": int(player_state.resources.wheat),
                    "stone": int(player_state.resources.stone),
                    "silver": int(player_state.resources.silver),
                },
                "piety": int(player_state.piety),
                "trade_routes": int(player_state.trade_routes_count),
                # THE SLOTS ARE NAMED AND NOT JUST COUNTED, because the six frames below the
                # alms table draw the buildings themselves and a count cannot say which.
                #
                # AND THE COUNT IS THE ENGINE'S OWN, not this file adding three numbers.
                # used_player_board_slots counts active buildings, DONATED buildings and
                # cardinal favour tiles alike -- a donated building keeps its slot -- and
                # available_player_board_slots is what it has left against the limit. Summing
                # them here would be a second slot rule, and the page would offer a seventh
                # slot the engine refuses.
                "slots": {
                    "active": [str(building_id) for building_id in slots.active_buildings],
                    "donated": [str(building_id) for building_id in slots.donated_buildings],
                    "cardinal_favor_tiles": int(slots.cardinal_favor_tiles),
                    "used": int(eng.slots_used(player_state)),
                    "free": int(eng.slots_free(player_state, config)),
                },
                # IN THE ENGINE'S OWN ORDER, read off SPECIAL_ACTIVITY_IDS rather than sorted,
                # because the six boxes sit in a row on the board in that order and sorting them
                # alphabetically would quietly reorder the board.
                "special_activities": {
                    activity_id: int(player_state.special_activities.count_for(activity_id))
                    for activity_id in eng.activity_ids
                },
                # WHY AN ORDINATION STEP IS OUT OF REACH, OR NOTHING WHERE IT IS NOT.
                #
                # THE BOARD GREYS THE PICTURE AND HAS TO SAY WHAT IS MISSING. Which steps are
                # legal is already in the offers, and "no turn here does one" is all the offers
                # can say -- an empty Village, an empty Abbey and an empty purse are three
                # different answers to "why not", and the engine is the only thing that knows
                # which. Named, not worded: the sentence a player reads is the board's, as a
                # building's refusal reasons already are.
                #
                # IT IS ABOUT THE POSITION AND NOT ABOUT A TURN IN PROGRESS. What this turn has
                # already spent -- a duty value, the wheat for the step before -- narrows the
                # offers, and the board reads that from the turns still standing. This says what
                # the seat could not do before it began.
                #
                # EVERY SEAT AND NOT ONLY THE ACTING ONE, as every other number here is: the
                # panel draws whichever seat is being looked at, and a payload that answered for
                # one of them would be right until somebody changed the picker.
                #
                # AND A BANK IN HAND IS TOLD TO IT, because "no wheat" is not what stops a seat
                # whose silver may stand in for it. See `_silver_that_could_stand_in`.
                "ordination": {
                    step: eng.ord_refusal(
                        player_state,
                        step,
                        stand_in=_silver_that_could_stand_in(state, config, player, eng),
                    )
                    for step in eng.ord_steps
                },
                # AND EVERY OTHER DUTY ACTION THE SEAT'S OWN HOLDINGS CLOSE, by the same kind
                # of name. An Allocation with nobody to relocate, a donation with no building,
                # a building with no slot to stand in: true wherever the sow ends, so the board
                # may grey them before it starts -- as it has always greyed the two steps
                # above -- and say why when one is pressed.
                #
                # ASKED AT NO COST, because a cost belongs to a tile and no tile is chosen yet.
                # What a seat owes for being outnumbered where it stands is the standing
                # reading's to say, once there is somewhere it stands: see
                # `standing_after_sow`.
                #
                # ONLY THE CLOSED ONES ARE WRITTEN, so an action missing here is open as far as
                # the seat's holdings go and not unknown.
                "duty_actions": {
                    resolution.value: named
                    for resolution in eng.duty_actions
                    for named in (
                        eng.duty_refusal(
                            state,
                            config,
                            player=player,
                            resolution=resolution,
                            bank_in_hand=_silver_that_could_stand_in(
                                state, config, player, eng
                            ) > 0,
                        ),
                    )
                    if named is not None
                },
                "alms_position": int(player_state.alms_position),
                # HOW MANY OF THE SHARED SPACES THIS SEAT HOLDS. One per season, placed from the
                # winner's abbey at each season end.
                "alms_table_acolytes": int(workforce.committed.alms_table),
                # THE POINTS COLUMN, AND THE ENGINE'S OWN ADMISSION OF WHAT IS NOT IN IT. A
                # total printed without the second half reads as a score when it is a subtotal.
                "score": {
                    "acolytes": int(score.acolytes_vp),
                    "piety": int(score.piety_vp),
                    "alms_table": int(score.alms_vp),
                    "donated_buildings": int(score.donated_buildings_vp),
                    "resources": int(score.resources_vp),
                    "implemented_total": int(score.implemented_total),
                },
            }
        )

    first_score = next(iter(scores.values()))
    return {
        "scenario": None,                       # filled by main(), which is the only thing that
        "round": int(state.timing.round_number),  # knows what it was asked to load
        "season": int(state.timing.season_number),
        "acting_seat": int(state.active_player),
        "first_player_seat": (
            None if state.first_player_marker is None else int(state.first_player_marker)
        ),
        "player_count": int(state.player_count),
        "special_activity_ids": list(eng.activity_ids),
        # EVERY CEILING THE THREE TABLES DRAW A BOX AROUND, IN ONE PLACE, with null where there
        # is no rule. See the module docstring: the abbey's null is the load-bearing entry.
        "limits": {
            # ONE ACOLYTE TO A SPACE, OR TWO WHILE A CHAPTER HOUSE IS ACTIVE, which is two
            # different numbers and was published here as one. The box is sized by `max`
            # because a second acolyte can arrive; what may ordinarily stand there is `base`.
            # Both come from special_activity_capacity, asked once each way, so neither is a
            # constant typed beside a rule that could move.
            #
            # AND WHETHER A CHAPTER HOUSE IS ACTIVE IS NOT A STATE THIS CAN READ. The engine
            # decides it inside a turn, from the source of the action being taken, and holds
            # nothing afterwards -- the same reason the hire windows travel as lists. So the
            # page is given both capacities and says "two with Chapter House" rather than
            # being told which applies.
            "special_activity_acolytes": {
                "base": int(eng.activity_capacity(chapter_house_active=False)),
                "with_chapter_house": int(eng.activity_capacity(chapter_house_active=True)),
                "max": eng.activity_max,
            },
            "slots": int(config.buildings.player_board.building_and_cardinal_slot_limit),
            "piety": int(config.piety.max_position),
            "alms_position": int(config.alms.max_position),
            # AND THE SPACE ABOVE THE TRACK, which the board draws as "1st" and which the engine
            # now has: one disc fits, and standing on it settles the season rather than being
            # compared on position. It is published beside max_position rather than folded into
            # it because the track's rows and this space are not the same kind of thing -- a row
            # holds any number of discs and is compared, and this one is neither.
            "alms_first_place": int(config.alms.first_place_position),
            # alms_table_scoring IS INDEXED BY ACOLYTE COUNT, so the last index is the number
            # of spaces on the table and the last VALUE is what holding all of them is worth.
            # Taking the max of the values instead reads 26, which is the score and not a count
            # -- and it did, the first time this was written.
            "alms_spaces": len(config.alms.alms_table_scoring) - 1,
            "resources": _resource_caps(eng),
            "abbey": None,
            "village": None,
        },
        # WHICH DUTY ACTION EACH SPACE STRENGTHENS, AND WHETHER THAT IS LIVE YET, read off the
        # engine's own registry rather than paired up here. duty_enhancements.py carries one
        # record per boost with the duty, the action key, an `effect` string already written --
        # "+1 piety" -- and a `status`, and it is declarative precisely so that something other
        # than the rules hooks can be told the shape of them.
        #
        # THIS IS THE THREAD FROM A PLAYER BOARD TO THE DUTY WHEEL, and the reason the band on a
        # duty tile is a drawing question rather than a data one: five of the six spaces carry an
        # `implemented` boost, and Road Engineer's two records are `implemented_scaffolded`
        # because road building is not run yet. A page can draw the live ones and say nothing
        # about the scaffolded one without either fact being typed anywhere.
        #
        # ONE SPACE CAN BOOST MORE THAN ONE ACTION, so this is a list per space and not a field.
        #
        # AND THE source_type FILTER IS DEFENSIVE, NOT LOAD-BEARING. enhancements_by_source keys
        # on the source's id, and no building shares an id with a special-activity space, so
        # dropping the filter changes nothing today -- a mutation proved exactly that. It stays
        # because the registry holds building boosts beside these and the two id spaces are not
        # the same namespace, and it is recorded as a no-op so nobody removes it believing it
        # does something.
        "special_activity_boosts": {
            activity_id: [
                {
                    "duty": str(boost.duty),
                    "action_key": str(boost.action_key),
                    "effect": str(boost.effect),
                    "status": str(boost.status),
                }
                for boost in eng.boosts_by_source(activity_id)
                if boost.source_type == "special_activity"
            ]
            for activity_id in eng.activity_ids
        },
        # WHAT A FILLED SPACE IS WORTH, INDEXED BY HOW MANY A SEAT HOLDS -- 0, 5, 11, 18, 26 --
        # so the table can say what the season is being played for rather than only who won it.
        "alms_table_scoring": [int(score) for score in config.alms.alms_table_scoring],
        # AND THE THREE MARKED ROWS, which are the small arrows on the track at 2, 4 and 6. The
        # reward keys are the engine's; the wording for them is the page's and lives in
        # duty_text.json beside the duty names, not here.
        "alms_thresholds": {
            str(int(row)): str(reward) for row, reward in config.alms.threshold_rewards
        },
        "deferred_scoring_categories": list(first_score.deferred_categories),
        "seats": seats,
    }


_ENGINE = _engine()


def capture_seats(state, config) -> dict:
    """The payload the board draws, projected from a position."""
    return capture(state, config, _ENGINE)
