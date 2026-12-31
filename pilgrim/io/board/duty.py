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
from pilgrim.model.enums import EventType, TurnResolutionType
from pilgrim.rules.duties import payout_resource_for_resolution
from pilgrim.rules.transition import (
    apply_action,
    duty_value_for_action,
    legal_actions,
    standing_after_sow,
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
        # AND THE COUNTS THE STRENGTH WAS READ FROM, WHICH THE BOARD CANNOT SEE FOR ITSELF. The
        # Scriptorium's extra acolyte is a number and not a piece, so a board drawing the pieces
        # draws a tile of one beside a tile of one and the building's work is invisible. These
        # are published on every turn rather than only where they differ: "they are the same"
        # and "nobody said" are different answers, and a key that came and went would have the
        # board inferring the building from the key's own absence.
        "player_acolytes": reading.player_acolytes,
        "effective_player_acolytes": reading.effective_player_acolytes,
        "competing_acolytes": reading.competing_acolytes,
    }
    # ONE PROJECTION, AND EVERY READING THAT NEEDS THE TURN TAKEN READS OFF IT. Taking the turn
    # is the expensive part of this module at 2.4ms; the effective duty value and what the turn
    # pays are two questions about the same taken turn, so it is taken once.
    taken = _projected(state, config, action)
    payload.update(_effective_duty_value(taken, reading.duty_value))
    payout = _payout(taken, action, payload["effective_duty_value"])
    if payout is not None:
        # WHAT THE TURN PAYS IS PUBLISHED WHERE THERE IS AN ANSWER AND NOWHERE ELSE, which is the
        # rule `majority_unlocks` below follows: a key on a turn whose payout nobody has worked
        # out yet would read as "it pays nothing" rather than "it was not asked".
        payload["payout"] = payout
    cost = _cost(taken)
    if cost is not None:
        # AND WHAT IT COSTS, WHERE THAT IS NOT SIMPLY WHAT THE TURN NAMES: a Mill waived some of
        # it, or the Bank's silver bought some. Published under the same rule: a turn nothing
        # came between carries no key at all, because "nothing was waived" and "no waiver was
        # asked about" are different answers.
        payload["cost"] = cost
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


def _effective_duty_value(taken, base: int) -> dict:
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
    if taken is None:                                                     # pragma: no cover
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

def _projected(state, config, action: FullTurnAction):
    """The turn taken in a sandbox, or None where taking it fails.

    THE CALLER'S STATE IS NOT TOUCHED. `apply_action` returns a new one, which is what lets this
    module read a turn by taking it without the player having taken it.
    """
    try:
        return apply_action(state, action, config)
    except Exception:                                                     # pragma: no cover
        return None


def _payout(taken, action: FullTurnAction, effective_duty_value: int) -> dict | None:
    """What the turn pays the seat, and what each named source added to it.

    THE NUMBER ON SCREEN WAS NOT THE NUMBER THE PLAYER WAS OWED. Four of the sixteen entries in
    `duty_enhancements.py` raise an effective duty value and the board prints those, as
    "DV 2 + 1 (Infirmary)". The other twelve change what an action PAYS OUT, and the board said
    nothing about any of them: a seat with Fields and a Well took Produce Wheat under a line
    reading "Produce Wheat (DV 2)" and received four wheat.

    A RAISE AND A YIELD ARE DIFFERENT SENTENCES AND STAY DIFFERENT. A raise changes how many
    things you may do and belongs inside the DV; a yield changes what the one action pays, so the
    DV is left alone and the bonus goes on the payout side.

    THE AMOUNTS ARE THE TURN'S OWN AND ARE NOT ADDED UP HERE. Applying the turn emits a bonus
    event per source carrying `base_amount`, `total_amount` and the bonus itself, and where two
    sources apply, one event may carry both names in `player_bonus_sources` with the other marked
    `player_line_suppressed` -- the engine saying which event speaks for the player. So the total
    is read from the event rather than summed from the parts, and the two are checked against
    each other by the guard rather than by arithmetic here.

    AND PIETY IS A POSITION, NOT A STOCK, WHICH THE TRACK'S TOP MAKES A DIFFERENT QUESTION. The
    track stops at twelve, so a seat standing on eleven with a Chapel and a Vestry is owed four
    and moves one. The sum of the promises is not the payment, and no reading here works the cap
    out a second time: the move is asked of the engine's own `piety_delta`, which is what the
    marker actually did, and `capped` says the promises came to more than that.

    PRODUCE, DEVOTION AND SILVERSMITH ARE THE PAYOUTS, AND THE MILL IS NOT ONE OF THEM. It waives
    the spending of a cost rather than adding a yield, so it is `_cost` beside this and not a
    negative entry here. The Chapter House's second acolyte needs nothing of its own -- every
    special activity pays one per acolyte, so the placement it buys arrives as "+2 Fields" against
    the activity's own name -- which leaves the Road Engineer's extra road as the one entry of the
    sixteen that nothing here answers.
    """
    resource = payout_resource_for_resolution(action.resolution)
    if resource is None or taken is None:
        return None

    bonus_key = "%s_bonus" % resource
    extras: list[dict[str, object]] = []
    stated_total: int | None = None
    for event in taken.events:
        if event.event_type not in (EventType.BUILDING_BONUS, EventType.SPECIAL_ACTIVITY_BONUS):
            continue
        details = dict(event.details)
        named = details.get("player_bonus_sources")
        # AND THE SAME EVENT TYPE CARRIES THINGS THAT ARE NOT PAYOUTS AT ALL. Kogge and Cloisters
        # publish a BUILDING_BONUS for the WALK they changed, 408 of them over the corpus against
        # 79 payouts, and the Scriptorium publishes one for an acolyte it stood in. An event that
        # names no bonus in the stock this action pays is one of those.
        if bonus_key not in details and named is None:
            continue
        if "total_amount" in details:
            stated_total = int(details["total_amount"])
        if details.get("player_line_suppressed"):
            # ONE EVENT SPEAKS FOR THE PLAYER WHERE TWO SOURCES APPLY, and the engine marks which.
            continue
        amounts = details.get("player_bonus_amounts")
        if named is not None and amounts is not None:
            extras.extend(
                {"source": source, "amount": int(amount)}
                for source, amount in zip(
                    str(named).split(","), str(amounts).split(","), strict=True
                )
            )
            continue
        # AND THE SELECTOR ABOVE IS WHAT KEEPS THE WALK'S EVENTS OUT, rather than a second test
        # on the amount here. Both were written and either alone is inert -- an event about the
        # walk carries no bonus in this stock, so it is already gone -- which is a guard that
        # looks like it is protecting something and is not. One of them does the work.
        source = details.get("building") or details.get("activity")
        if source is not None:
            extras.append({"source": str(source), "amount": int(details.get(bonus_key, 0))})

    if resource == "piety":
        total = _piety_moved(taken)
    elif stated_total is None:
        # A TURN NOTHING ADDED TO PAYS WHAT THE TILE IS WORTH, and publishes no bonus event to
        # say so.
        total = effective_duty_value
    else:
        total = stated_total

    promised = effective_duty_value + sum(int(one["amount"]) for one in extras)
    return {
        "resource": resource,
        "base_amount": effective_duty_value,
        "total_amount": total,
        "extras": extras,
        # AND WHETHER THE PROMISES CAME TO MORE THAN THE PAYMENT, which on the Piety track they
        # can. The board states the payment either way and names the ceiling rather than guessing
        # which of two absorbed bonuses was the one that bought nothing.
        "capped": total < promised,
    }


def _cost(taken) -> dict | None:
    """What the turn's own duty spends, where that is not simply what it names.

    A WAIVER IS A THIRD SENTENCE AND NOT A YIELD WITH A MINUS SIGN. Of the sixteen entries in
    `duty_enhancements.py`, four raise a duty value -- "how many things you may do" -- and twelve
    change what an action pays or costs. Ten of the twelve are yields; the other two are the
    Mill's, one on Give Alms and one on ordination, and they belong to neither sentence: they
    waive the spending of up to two wheat, so the thing that changed is what the turn COSTS, and
    the line states that after the question rather than inside the DV.

    AND THE BANK IS THE OTHER THING THAT COMES BETWEEN THE PRICE AND THE PAYMENT. Its silver
    stands in for wheat on an ordination and for stone on a Construct, so the turn names one
    amount and something else leaves the seat. This used to answer only from inside the loop
    that found the Mill's waiver, and to count the Bank's wheat alone: a turn the Bank paid for
    with no Mill in it had no reading at all, and neither did any Construct. Measured before the
    change, 28 of the 29 turns the corpora and positions pay with the Bank said nothing -- and
    the board printed the building's stone price over a turn that paid in silver.

    SO IT IS ONE READING, FOR EITHER BUILDING AND EITHER STOCK: what was named, what was waived
    and by what, what silver bought and by what, and what is spent. The four always add up --
    named, less what the Bank bought, less what the Mill waived, is the spend -- because the Bank
    is applied first, its silver standing in for what the seat cannot show, and the Mill then
    waives what is still shown.

    AND IT IS READ OFF THE TURN AND NOT WORKED OUT HERE, for `_payout`'s reason. Applying the
    turn emits every figure: the Mill's bonus event carries what was named, waived and spent; an
    ordination's own steps each say the wheat and the Bank's silver they took; a Construct says
    the stone its building is priced at; and the Bank's substitution says how much of which
    stock it replaced.

    A TURN NOTHING CAME BETWEEN CARRIES NO READING AT ALL, which is unchanged and is the rule
    `majority_unlocks` and `payout` follow: "nothing was waived" and "no waiver was asked
    about" are different answers, and what such a turn costs is what its own line already says.
    """
    if taken is None:                                                     # pragma: no cover
        # A TURN THAT WILL NOT APPLY HAS NOTHING TO REPORT, which `_effective_duty_value` guards
        # for the same reason: it cannot happen for a turn `legal_actions` just offered.
        return None
    bought = _bought_with_silver(taken)
    for event in taken.events:
        if event.event_type is not EventType.BUILDING_BONUS:
            continue
        details = dict(event.details)
        if "wheat_waived" not in details:
            continue
        # THE MILL IS THE ONLY WAIVER IN THE GAME AND IT WAIVES WHEAT, which is why the stock is
        # named here rather than looked up. A second waiver of another stock would publish its
        # own key and arrive as its own reading, exactly as a second payout stock does.
        return {
            "resource": "wheat",
            # WHAT THE BANK'S SILVER BOUGHT, so the three savings and the spend add up to what was
            # named. Zero for the seat that holds no Bank, which is almost every seat.
            "bought_with_silver": bought["amount"] if bought["resource"] == "wheat" else 0,
            "bought_source": bought["source"] if bought["resource"] == "wheat" else None,
            # WHAT THE TURN NAMED, WHICH THE SEAT MUST HOLD. The card says a third wheat "must be
            # held and spent", so the waiver is of the spending and not of the holding -- the
            # figure is in the payload because it is the one the count beside the line is read
            # against, and because a board that printed only the spending would say a three-wheat
            # gift cost one and never say three were needed.
            "stated": int(details["required_wheat"]),
            "waived": int(details["wheat_waived"]),
            "spent": int(details["actual_wheat_spent"]),
            # AND WHAT WAIVED IT, BY NAME, for `payout`'s reason: a saving a player cannot account
            # for reads as a bug, and a seat may hold several buildings that could plausibly be
            # the one.
            "source": details.get("building"),
        }
    if not bought["amount"]:
        return None
    # AND THE BANK WITH NO MILL IN THE TURN, which is most of what the Bank does. Nothing is
    # waived, so what is spent is what was named less what the silver bought.
    stated = _named_by_the_duty(taken, bought["resource"])
    if stated is None:                                                    # pragma: no cover
        # A SUBSTITUTION ON A TURN THAT NAMES NO AMOUNT OF THAT STOCK is not something the
        # engine offers; the validator admits the Bank on an Ordination and a Construct alone.
        return None
    return {
        "resource": bought["resource"],
        "bought_with_silver": bought["amount"],
        "bought_source": bought["source"],
        "stated": stated,
        "waived": 0,
        "spent": stated - bought["amount"],
        "source": None,
    }


def _bought_with_silver(taken) -> dict:
    """How much of which stock the Bank's silver stood in for on this turn's own duty.

    READ FROM THE BANK'S OWN EVENT, because a seat may hold a Mill as well and the line has to
    add up. A hire fee paid in the Bank's silver is not this: it is recorded on the hire, and
    one turn has one transaction, so the two are never both here.

    AND WHAT BOUGHT IT IS CARRIED BY NAME. Only the Bank can do this today and the board still
    does not hard-code it, because the roster of what can is the engine's to say.
    """
    for event in taken.events:
        if event.event_type is not EventType.BUILDING_BONUS:
            continue
        details = dict(event.details)
        if details.get("action") != "payment_substitution":
            continue
        # AND NOT A SALE THE BANK PAID FOR EARLIER IN THE TURN. The turn's events hold every
        # step before the action, and a Brewery's wheat settled in silver is the Bank's event
        # too -- marked with the building it paid for. It is not this duty's cost.
        if details.get("paid_for"):
            continue
        return {
            "resource": details.get("replaced_resource"),
            "amount": int(details.get("silver_amount", 0) or 0),
            "source": details.get("building"),
        }
    return {"resource": None, "amount": 0, "source": None}


def _named_by_the_duty(taken, resource: str | None) -> int | None:
    """What the duty names in this stock before anything stands in for it, off its own events.

    AN ORDINATION NAMES ONE WHEAT A STEP, and each step is an event of its own, so the count of
    them is the price. A CONSTRUCT NAMES ITS BUILDING'S STONE, and says so when it puts the
    building up. Neither is looked up in a table here: a price read from the configuration would
    be this module's opinion of what the turn charged rather than the turn's.
    """
    if resource == "wheat":
        steps = [
            event for event in taken.events if event.event_type is EventType.ORDINATION
        ]
        return len(steps) or None
    if resource == "stone":
        for event in taken.events:
            if event.event_type is EventType.BUILDING_CONSTRUCTED:
                return int(dict(event.details)["stone_cost"])
    return None


def _piety_moved(taken) -> int:
    """How far the Piety marker actually went, asked of the move itself.

    THE TRACK HAS A TOP AND THE MOVE KNOWS IT. `piety_delta` is published by the engine with the
    positions either side of it; a turn that moves the marker nowhere -- a seat already at the
    top -- publishes no event at all, which is nought moved and not an unknown.
    """
    for event in taken.events:
        if event.event_type is EventType.PIETY_DELTA:
            return int(dict(event.details).get("amount_gained", 0))
    return 0


def capture_standing(state, config, *, decision_id: str) -> dict:
    """Why the tiles a sow leaves you standing on are open or closed, projected from a position.

    THE QUESTION THE OFFERS CANNOT ANSWER. A board draws what it is offered, so a duty action
    the engine withholds arrives as an absence with no reason attached -- and the commonest
    reason is one the player can do something about: a seat in MINORITY owes one silver to act
    where it stands, and a seat holding none is refused. Reported as duty actions that could not
    be selected, with nothing on screen saying why.

    ASKED THROUGH A TURN THE ENGINE IS OFFERING, because strength is read after the sow and
    there is no sow to read without one. The id names any offered turn the board has reached --
    a tithe will do, and usually is what is left -- and it supplies the sow alone; which tiles
    are reported and what each would cost is worked out per tile from there.

    THE SILVER IS PUBLISHED BESIDE THE COST so the two are read from one answer. The board could
    find the seat's silver on its own, and then "can this be paid" would be a comparison made in
    two places that could disagree.
    """
    action = _offered_turn(state, config, decision_id)
    tiles = standing_after_sow(state, config, action)
    return {
        "decision_id": decision_id,
        "silver": state.player_state(state.active_player).resources.silver,
        "tiles": {str(position): reading for position, reading in tiles.items()},
    }


def _offered_turn(state, config, decision_id: str) -> FullTurnAction:
    for action in legal_actions(state, config):
        if isinstance(action, FullTurnAction) and action_id(action) == decision_id:
            return action
    raise CannotProject("no turn offered here is %r" % decision_id)
