"""The building column's payload, projected from a position.

MOVED OUT OF THE RECORDER SO MORE THAN A SCRIPT CAN ASK FOR IT. It was
ui/board_v2/buildings/capture_building_state.py and nothing but that command line could reach it,
which was fine while the board drew a file somebody had written and is not once a server has to
hand the same payload to a live game. The recorder is one caller of this now, and the one that
writes it to disk; a session is another.

AND IT IS STILL A PROJECTION AND NOT A SECOND RULES ENGINE. Every number here exists in the engine
already, and the useful test is unchanged: could this answer come out differently without
re-recording?
"""

from __future__ import annotations

from pilgrim.io.board.refusal import CannotProject

from pilgrim.io.scenarios import load_scenario
from pilgrim.rules.buildings import (
    EFFECT_AT_END_OF_TURN_BUILDING_IDS,
    NOT_HIRED_AT_ALL,
    HIRE_WINDOW_BUILDING_IDS,
    HIRE_WINDOW_NAMES,
    HIRED_OUTSIDE_A_TURN,
    ROUTE_BUILDING_IDS,
    PASSIVE_EFFECT_BUILDING_IDS,
    SINGLE_ACT_BUILDING_IDS,
    EFFECT_AT_START_OF_TURN_BUILDING_IDS,
    BuildingAbilityReason,
    building_ability_in_turn,
)
# WHICH ROUND ENDS A SEASON, ASKED OF THE ENGINE RATHER THAN WORKED OUT HERE. See
# _rounds_to_season_end for why this and not config.rounds_per_season, and not the
# ship's configured sites either. Private in the engine because the transition asks it
# of itself; borrowed rather than copied because the comparison has exactly one home,
# and a copy here is how the other two season rules came to disagree with this one.
from pilgrim.rules.transition import (
    _pilgrimage_site_index_for_round_number,
    hire_freed_by,
    hire_payment_resources,
)


class Engine:
    """The handful of engine names this recorder uses, so one import feeds every call."""

    __slots__ = ("load", "source", "start_of_turn_effect", "end_of_turn_effect",
                 "route", "single_act", "passive_effect",
                 "hire_window_names", "hire_windows", "hired_outside_a_turn",
                 "not_hired_at_all",
                 "season_site_index", "payable_with", "unaffordable",
                 "freed_by", "refused_on_price")

    def __init__(self, **named):
        for key, value in named.items():
            setattr(self, key, value)


def _engine() -> Engine:
    """Import the engine, or say plainly why it could not be."""
    return Engine(
        load=load_scenario,
        source=building_ability_in_turn,
        start_of_turn_effect=frozenset(EFFECT_AT_START_OF_TURN_BUILDING_IDS),
        end_of_turn_effect=frozenset(EFFECT_AT_END_OF_TURN_BUILDING_IDS),
        route=frozenset(ROUTE_BUILDING_IDS),
        single_act=frozenset(SINGLE_ACT_BUILDING_IDS),
        passive_effect=frozenset(PASSIVE_EFFECT_BUILDING_IDS),
        hire_window_names=tuple(HIRE_WINDOW_NAMES),
        hire_windows={name: frozenset(ids) for name, ids in HIRE_WINDOW_BUILDING_IDS.items()},
        hired_outside_a_turn=frozenset(HIRED_OUTSIDE_A_TURN),
        not_hired_at_all=frozenset(NOT_HIRED_AT_ALL),
        season_site_index=_pilgrimage_site_index_for_round_number,
        payable_with=hire_payment_resources,
        unaffordable=str(BuildingAbilityReason.INSUFFICIENT_RESOURCE.value),
        freed_by=hire_freed_by,
        # THE TWO REFUSALS THAT ARE ABOUT THE PRICE AND NOTHING ELSE: the Merchant's resource is
        # not in the seat, or the Merchant names none. A free hire lifts both, and no other.
        refused_on_price=frozenset({
            str(BuildingAbilityReason.INSUFFICIENT_RESOURCE.value),
            str(BuildingAbilityReason.MERCHANT_RESOURCE_NONE.value),
        }),
    )


def _hire_payable_with(state, config, building_id: str, source, eng: Engine) -> list[str]:
    """What the seat to act could settle this hire's fee in, from what it holds now.

    THE ROW SAYS WHETHER THE MERCHANT'S RESOURCE IS IN THE SEAT, AND THAT IS NOT THE QUESTION. A
    hire refused as `insufficient_resource` is refused on price alone, and a Bank in hand changes
    the price: silver stands in for the resource the Merchant named. The enumeration knows it and
    offers the hire; the row went on saying "unusable", so the board drew the hire mark grey over
    a step the engine was offering. Seen on a Guild and on a Well, each with no wheat, two silver
    and a Bank.

    THE ENGINE ANSWERS WHICH RESOURCES, AND THIS ASKS WHETHER THEY ARE HELD. Whether a Bank is in
    hand, whether its one transaction is unspent and whether this fee is one silver may replace
    are `hire_payment_resources`'s to say, and it says them without looking in the purse: a seat
    with a Bank and no silver is told "silver". So each answer is held against the stock here,
    which is the arithmetic the row already publishes beside it.

    EMPTY FOR A ROW THAT IS REFUSED FOR ANY OTHER REASON, AND THAT HAS TO BE SAID HERE. The
    function below is asked about the position and not about the turn, so a building already
    hired this turn, or already used, still reads to it as a hire with a price -- measured over
    the committed positions and one step on from each, 96 rows. The row knows: it is refused,
    and not on price.
    """
    if not source.usable and str(source.reason or "") != eng.unaffordable:
        return []
    held = state.player_state(state.active_player).resources
    return [
        str(resource)
        for resource in eng.payable_with(state, config, building_key=building_id)
        if int(getattr(held, str(resource), 0)) >= int(source.hire_cost)
    ]


def _hire_free_with(state, config, building_id: str, source, eng: Engine) -> str | None:
    """The building in the seat's hand that would take this hire for nothing, or None.

    THE ROW SAYS A HIRE THE SEAT CANNOT PAY FOR IS UNUSABLE, AND WITH A WAGON YARD IN HAND THAT IS
    NOT THE END OF IT. The enumeration offers the hire at no fee -- to a seat without the
    Merchant's resource, and where the Merchant names no resource at all -- and the board drew
    the row: a grey hire mark over a turn the engine was offering, and no way to reach it.

    NAMED, BECAUSE THE BOARD TAKES IT WITH THAT BUILDING'S OWN PRESS. The free hire is the Wagon
    Yard's effect and is taken by pressing the Wagon Yard's bolt; the row says which card that
    is rather than that some card exists.

    NONE FOR A ROW THAT IS REFUSED FOR ANY OTHER REASON, which is `_hire_payable_with`'s guard and
    is here for the same measured reason: the engine's answer is about the position, so a
    building already hired this turn still reads to it as one a Wagon Yard could free.
    """
    if not source.usable and str(source.reason or "") not in eng.refused_on_price:
        return None
    freed = eng.freed_by(state, config, building_key=building_id)
    return None if freed is None else str(freed)


def _rounds_to_season_end(state, eng: Engine) -> int | None:
    """How many more rounds before the season ends, asked of the rounds drawn at setup.

    THREE THINGS IN THIS ENGINE CLAIM TO END A SEASON AND ONLY THE THIRD DOES. configs/timing.json
    carries `rounds_per_season: 3`, and pilgrim/rules/timing.py says in its own docstring what that
    is worth -- "Legacy round-cadence season check (ship-triggered seasons are authoritative)".
    configs/ship.json puts pilgrimage sites at 4, 8, 13, 17, 21 and 0 along a 26-step path, and
    transition.py used to end the game on a full loop of it. What actually ends a season is
    transition.py's step 4: four rounds are drawn at setup into state.pilgrimage_rounds, and when
    timing.round_number reaches one of them the season-end block resolves. The fourth of the four
    is the round the ship comes home on, which is also where the game ends. Four drawn rounds,
    four seasons, four spaces on the alms table.

    SO THE SHIP'S CONFIGURED SITES ARE A WRONG ANSWER THAT LOOKS LIKE THE RIGHT ONE, and looked
    like it here for as long as this recorder walked them. On conversions_2p the draw is 1, 5, 13,
    21 and the two agree up to round 5 -- at round 2, which is the round this recording is taken
    at, both say three -- and disagree at every round from 6 onward: at round 9 the ship says the
    season ends now while the draw has four rounds to run, and past round 21 the ship goes on
    counting a game the draw has already ended.

    ASKED, NOT RESTATED. The engine answers "does this round end a season", so the walk puts that
    question to each round in turn instead of comparing numbers here. The comparison has one home
    and this is not it.

    AND THE DRAWN ROUND IS WHERE THE NEXT SEASON BEGINS, NOT WHERE THIS ONE ENDS. The engine
    asks its question of the round it is moving INTO -- `completed_round_number + 1` in
    transition.py -- so a season resolves as the round BEFORE a drawn one finishes. This
    walked from step 0 and so answered with the drawn round itself, which was one too many
    everywhere and plain nonsense at round 1: site 1 is always round 1, for every roll, and
    the board announced "Season ends this round" over a game nobody had played a turn of.

    SITE 1 IS WHERE THE SHIP STARTS. `pilgrimage_rounds_from_rolls` normalises the four
    rolls against the NW one, so site_1 lands on round 1 whatever was rolled, and the
    engine can never fire it: the round being entered is `completed + 1` and completed is
    never zero. Four sites, four seasons -- the first marks the opening and the other three
    close one each, with the fourth ending the game.

    SO THE WALK STARTS AT THE NEXT ROUND AND ANSWERS ONE SHORT. With a draw of 1, 7, 14, 20:
    round 1 has five rounds to go, round 6 is the last of its season, round 7 opens the next
    with six to go, and round 19 closes the game's last.

    NONE MEANS NO SEASON IS COMING -- nothing was drawn, or the last drawn round is behind us and
    the game is over -- and the board says nothing rather than counting down to a date that will
    never arrive. ZERO MEANS THIS ROUND, which is what a board wants to say.
    """
    drawn = tuple(int(number) for number in state.pilgrimage_rounds)
    if not drawn:
        return None
    now = int(state.timing.round_number)
    # THE CAP ONLY BOUNDS THE WALK AND DOES NOT DECIDE ANYTHING. Past the last drawn round
    # there is no round left to find, so the loop would fall out to None at any length; what the
    # cap rules out is an unbounded walk looking for a fifth season, which four drawn rounds
    # make impossible. Widening it changes no answer, which is worth knowing before
    # anyone widens it in the belief that it does.
    for step in range(1, max(drawn) - now + 1):
        if eng.season_site_index(state, now + step) is not None:
            return step - 1
    return None


def _last_season(state, eng: Engine) -> bool:
    """Whether the season being played is the last one the game has.

    TWO DIFFERENT SILENCES WEAR THE SAME `None`. `_rounds_to_season_end` answers nothing both for
    a game whose last drawn round is behind it -- the final season, which runs to the end -- and
    for a scenario that drew no rounds at all, which has no seasons to speak of. The board has a
    sentence for the first and must stay quiet for the second, and from the number alone it
    cannot tell them apart. So the recorder answers the question the board is actually asking
    rather than leaving it to infer one from a null.

    ASKED OF THE SAME FUNCTION, NOT OF A SECOND COMPARISON. `now >= max(drawn)` would be a third
    thing in this engine claiming to know where a season ends, which is the fault
    `_rounds_to_season_end`'s docstring is mostly about. There is one home for that comparison
    and this reads its answer.
    """
    return bool(state.pilgrimage_rounds) and _rounds_to_season_end(state, eng) is None


def _owner_and_donated(state) -> tuple[dict[str, int], set[str]]:
    """Who holds what, by seat index, and which of those have been given away.

    A donated building STAYS on its owner's board and still fills a slot, so it is both owned and
    donated at once. The two are recorded separately rather than as one enum for that reason:
    collapsing them would lose the owner of a donated building, which is the player the column
    has to name.
    """
    owner: dict[str, int] = {}
    donated: set[str] = set()
    for seat, player in enumerate(state.players):
        slots = getattr(player, "player_board_slots", None)
        if slots is None:
            continue
        for building_id in tuple(getattr(slots, "active_buildings", ()) or ()):
            owner[str(building_id)] = seat
        for building_id in tuple(getattr(slots, "donated_buildings", ()) or ()):
            owner[str(building_id)] = seat
            donated.add(str(building_id))
    return owner, donated


def capture(state, config, eng: Engine) -> dict:
    """Project the engine's building state onto the fields the column draws, and no others."""
    availability = {str(key): int(value) for key, value in state.building_availability}
    owner, donated = _owner_and_donated(state)
    acting = state.active_player
    market = tuple(str(building_id) for building_id in getattr(state, "building_market", ()) or ())
    used = {str(building_id) for building_id in state.turn_progress.used_buildings}
    # A TURN HAS ONE HIRER, so the set plus the acting seat is the whole of "hired by whom".
    # A map from building to seat would be a second place for the same fact to go stale.
    hired = {str(building_id) for building_id in state.turn_progress.hired_buildings}

    # The union, for the reason in the docstring: an owned building that has left the market
    # is still on somebody's board and still has to be drawn.
    ids = set(availability) | set(market) | set(owner) | set(donated)

    # AND EVERY ONE OF THEM HAS A MOMENT, CHECKED HERE RATHER THAN DISCOVERED ON THE BOARD.
    #
    # The window list is hand-kept, so the thing that goes wrong with it is a building added to
    # the catalogue and not added to a window -- which on the board is silence: a card that never
    # offers its hire and never says why. Caught at the recorder instead, where the fix is one
    # line in the set it belongs to.
    #
    # BOTH WAYS. A window naming a building this position has never heard of is the same mistake
    # read from the other end, and usually a rename.
    #
    # AND THERE IS A THIRD ANSWER, WHICH IS "NEVER". The Wagon Yard frees a hire, so hiring it was
    # paying for the thing that means not paying; it is in no window because it cannot be hired at
    # all, which is a fact about the building and not silence about it.
    windowed = (set().union(*eng.hire_windows.values())
                | set(eng.hired_outside_a_turn)
                | set(eng.not_hired_at_all))
    missing = sorted(ids - windowed)
    if missing:
        raise CannotProject(
            "%s stands in this position and no hire window names %s, and nothing says %s is "
            "hired outside a turn or never hired -- see HIRE_WINDOW_BUILDING_IDS, "
            "HIRED_OUTSIDE_A_TURN and NOT_HIRED_AT_ALL in pilgrim/rules/buildings.py, which "
            "between them have to name every building the board may draw"
            % (", ".join(missing), "it" if len(missing) == 1 else "them",
               "it" if len(missing) == 1 else "they"))
    # AND A BUILDING CANNOT BE BOTH, which would be the board asked to say two things under one
    # name: hired at this moment of your turn, and hired when nobody has a turn.
    windows_only = set().union(*eng.hire_windows.values())
    both = sorted(windows_only & (set(eng.hired_outside_a_turn) | set(eng.not_hired_at_all)))
    if both:
        raise CannotProject(
            "%s is named both as hired in a window of a turn and as hired outside one or never "
            "hired at all" % ", ".join(both))
    both = sorted(set(eng.hired_outside_a_turn) & set(eng.not_hired_at_all))
    if both:
        raise CannotProject(
            "%s is named both as hired outside a turn and as never hired" % ", ".join(both))
    catalogue = {str(entry.id) for entry in config.buildings.catalogue}
    stray = sorted(windowed - catalogue)
    if stray:
        raise CannotProject(
            "the hire windows name %s, which the building catalogue does not contain -- a "
            "renamed building leaves its old name behind in a window" % ", ".join(stray))

    rows = []
    for building_id in sorted(ids):
        # The engine answers "how may THIS player reach THIS building right now", which is the
        # question the column is asking on behalf of whoever is acting. Asking it per seat would
        # record four answers where the board can only ever draw one.
        source = eng.source(state, config, acting_player=acting, building_key=building_id)
        rows.append(
            {
                "id": building_id,
                "live_round": availability.get(building_id),
                "owner": owner.get(building_id),
                # THE SEAT THAT PAID TO BORROW IT, which is the acting one or nobody: see
                # `hired` above. This was null in every recording until the engine could derive
                # the turn's hires, and the page has been reading it the whole time.
                "hired_by": int(acting) if building_id in hired else None,
                "donated": building_id in donated,
                "in_market": building_id in market,
                "used_this_turn": building_id in used,
                "source_type": str(source.source_type),
                "usable": bool(source.usable),
                "reason": str(source.reason or ""),
                "hire_resource": (
                    None if source.hire_resource is None else str(source.hire_resource)
                ),
                "hire_cost": int(source.hire_cost),
                "payable_to": None if source.payable_to is None else str(source.payable_to),
                # AND WHAT THE FEE COULD ACTUALLY BE PAID IN, which is not always the resource
                # named above: a Bank in hand lets silver stand in. See `_hire_payable_with`.
                "hire_payable_with": _hire_payable_with(state, config, building_id, source, eng),
                # AND WHICH BUILDING IN THE SEAT'S HAND WOULD TAKE IT FOR NOTHING, which is the
                # other way a hire refused on price can still be made. See `_hire_free_with`.
                "hire_free_with": _hire_free_with(state, config, building_id, source, eng),
            }
        )

    return {
        "scenario": None,                       # filled by main(), which is the only thing that
        "round": int(state.timing.round_number),  # knows what it was asked to load
        "season": int(state.timing.season_number),
        "turn_in_round": int(state.timing.turn_in_round),
        "acting_seat": int(acting),
        # WHAT THE ACTING SEAT CAN ACTUALLY PAY WITH. The frame states a hire's price, and a
        # price the player cannot meet should not read the same as one they can. The engine
        # already refuses an unaffordable hire with INSUFFICIENT_RESOURCE, so this is not the
        # page's licence to decide affordability -- it is what the frame needs to SAY the
        # arithmetic the engine performed.
        "acting_resources": {
            "stone": int(state.player_state(acting).resources.stone),
            "silver": int(state.player_state(acting).resources.silver),
            "wheat": int(state.player_state(acting).resources.wheat),
        },
        # WHICH BUILDINGS BELONG TO A MOMENT RATHER THAN TO THE WHOLE TURN, from the engine's
        # own sets rather than a list typed here. Dormitory and Inquisition act at the start of
        # a turn and their window shuts when the acolytes are picked up; Library acts at the end.
        #
        # THE PAGE CANNOT DERIVE THESE AND MUST NOT GUESS THEM. The engine has no state for "the
        # acolytes are up" -- a turn is atomic -- so the only place that moment exists is the
        # board's own preview, which is exactly why the lists have to travel to it. See
        # ui/board_v2/docs/buildings_brief.md section 12.
        "start_of_turn_effect_buildings": sorted(eng.start_of_turn_effect),
        "end_of_turn_effect_buildings": sorted(eng.end_of_turn_effect),
        # AND THE THIRD MOMENT, WHICH IS THE SOW ITSELF. Kogge and Cloisters shape where
        # acolytes may go while they are being placed, so their window opens with the turn and
        # shuts when the sow does -- the engine says the same thing from the other side, by
        # counting a committed sow's route buildings among the turn's spent abilities.
        #
        # ROUTE_BUILDING_IDS AND NOT PERMITTER_BUILDING_IDS. The permitters include Customs
        # House, Scriptorium and the Bank, which are not about the sow at all; the two that are
        # is exactly what the engine's route set holds.
        "route_buildings": sorted(eng.route),
        # AND WHOSE EFFECT IS ONE ACT RATHER THAN A TRADE, which is a question about the CARD and
        # not about the position -- so it travels as a set like the three above. A card taken
        # whole is pressed in its own corner; a trade is answered in a row of buttons, and the
        # board has to know which it is drawing before the position offers either.
        #
        # IT IS NEEDED EXACTLY WHERE NOTHING IS ON OFFER. A Dormitory whose window has passed
        # offers no step at all, and the corner still has to say "this is yours to take, but not
        # now" rather than going empty -- which it cannot say from an enumeration that is empty
        # for both reasons at once. See SINGLE_ACT_BUILDING_IDS.
        "single_act_buildings": sorted(eng.single_act),
        # AND WHICH OF THEM THE OWNER CANNOT PRESS, because the effect is not taken: it
        # happens. The set above holds a card whose step is one act, and a passive building's
        # HIRE is exactly that -- so the two sets overlap, and the corner needs both to tell
        # "yours to take, not now" from "yours, and there is nothing to take".
        "passive_buildings": sorted(eng.passive_effect),
        # AND WHEN A HIRE IS STILL WORTH MAKING, which is the same kind of fact as the three
        # above and travels for the same reason: the moments it names are the board's -- before
        # the acolytes are up, after the sow and before the action, after the action is confirmed
        # -- and the engine holds no state for any of them. See HIRE_WINDOW_BUILDING_IDS, which
        # says at length why this is a list rather than a projection.
        #
        # IN THE TURN'S OWN ORDER, so a page reading "the last window this building has" takes
        # the last name rather than sorting three strings it would have to know the order of.
        "hire_window_names": list(eng.hire_window_names),
        "hire_windows": {name: sorted(eng.hire_windows[name]) for name in eng.hire_window_names},
        # AND THE ONE THAT IS NOT HIRED IN A TURN AT ALL. The Confession Box is taken in the round
        # end's own sequence, so it has no moment of a turn to name -- and the board has to say
        # something under its name, which is what this is for. It used to be a map of one building
        # written on the page: the page holding an opinion about the rules.
        "hired_outside_a_turn": sorted(eng.hired_outside_a_turn),
        # AND THE ONE THAT CANNOT BE HIRED AT ALL, which is the third answer to "when may this be
        # hired" and travels for the same reason as the other two: a card with no answer would be
        # a card whose corner the board could not explain. The Wagon Yard's own effect is a free
        # hire its owner takes; paying to hire the building that means not paying was a move
        # nobody should make, so it is not offered. See NOT_HIRED_AT_ALL.
        "not_hired_at_all": sorted(eng.not_hired_at_all),
        "player_count": len(state.players),
        # AND HOW LONG THIS SEASON HAS LEFT, IN ROUNDS. The board prints it under the controls;
        # see _rounds_to_season_end for why it is the rounds drawn at setup and neither the round
        # cadence nor the ship's configured sites. Null when nothing was drawn or the last drawn
        # round is past, and the board then says nothing.
        #
        # THE DRAW TRAVELS WITH THE ANSWER so a reader can check the arithmetic without loading
        # the scenario -- which is how the ship's answer went unchallenged, since the number it
        # produced was right at this recording's round and wrong four rounds later.
        "ship_position": int(state.ship_position),
        "pilgrimage_rounds": [int(number) for number in state.pilgrimage_rounds],
        # AND WHETHER THIS ROUND IS ITSELF A SEASON END, numbered 1 to 4 as the engine numbers
        # them, which is the season the alms table is about to settle. Null on every other round.
        "season_site_index": (
            None if (index := eng.season_site_index(state, int(state.timing.round_number))) is None
            else int(index)
        ),
        "rounds_to_season_end": _rounds_to_season_end(state, eng),
        # AND WHETHER THERE IS NO NEXT SEASON BECAUSE THIS IS THE LAST ONE, which is the other
        # thing the null above can mean. See _last_season: the board says "the game ends this
        # season" for this and nothing at all for a payload that simply drew no rounds.
        "last_season": _last_season(state, eng),
        "buildings": rows,
    }


_ENGINE = _engine()


def capture_buildings(state, config) -> dict:
    """The payload the board draws, projected from a position."""
    return capture(state, config, _ENGINE)
