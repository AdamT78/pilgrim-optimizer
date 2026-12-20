"""One offer, turned into the presses that would make it. No page, no browser, no rules.

THE ENGINE ALREADY SAYS WHAT A TURN IS MADE OF. Every offer the board reads arrives as the
ANSWERS a player gives to reach it -- the sow's route, the tile it acts on, the resolution, an
ordination's steps, which building is named -- which is the same list the board narrows by. So
the presses are DERIVED from the offer rather than written out duty by duty, and a duty action
added to the game is pressable here on the day its answer appears on the wire.

WHAT A PRESS IS. A dict naming the gesture and what it is about, never a selector: `{"press":
"sow", "at": 2}` and not `#dcell-produce`. Which element carries a gesture is the page's
business and changes with the page; `driving` is where that knowledge lives, in one place, and
this half can be read and tested by anybody with no browser anywhere near them.

AND AN ANSWER THIS CANNOT PRESS REFUSES THE WHOLE TURN. `Unplayable` is raised naming the
answer, and the sweep counts those and prints them -- which is the list of what to teach it
next. The alternative is a player that quietly leaves part of a turn unanswered, confirms
nothing, and reports a board that cannot be used.
"""

from __future__ import annotations


class Unplayable(Exception):
    """This offer carries an answer the player cannot press yet. The message names it."""


#: The answers a turn can carry that this player knows nothing about. Named here so the refusal
#: below reads as a list of what is left to do rather than as a catch-all.
NOT_YET = (
    ("hire", "a hire"),
    ("payment", "a hire payment"),
    ("bank", "the Bank's silver"),
    ("scriptorium", "the Scriptorium"),
    ("customs_house", "the Customs House"),
    ("wagon_yard", "the Wagon Yard"),
)


def _carried(answers: dict, key: str) -> bool:
    """Whether an answer is actually there, in the shapes the wire uses for absence.

    THREE SPELLINGS OF NOTHING. A field is null, or an empty list, or -- where the answer is
    several fields at once -- a list of nulls. The sheet publishes all three and they mean the
    same thing: this turn does not do that.
    """
    said = answers.get(key)
    if said is None:
        return False
    if isinstance(said, (list, tuple)):
        return any(part is not None for part in said)
    return True


def presses_for(offer: dict) -> list[dict]:
    """The presses that make this offer, in the order a player would make them.

    THE SOW COMES FIRST BECAUSE THE BOARD INSISTS ON IT. Until the last acolyte lands there is
    no action to choose: the duty tiles take the click as a step on a route, which is the sow's
    own first refusal. So the route is walked, and crossing into Action is the board's answer to
    the last press rather than a press of its own.

    AND THE CONFIRM IS LAST AND IS ALWAYS THERE. A turn is one decision and the board sends it
    at the confirm; a press list without one describes a turn nobody takes.
    """
    answers = offer.get("answers") or {}
    # NOT EVERY DECISION IS A TURN. A round end asks its own questions -- who begins, whether a
    # Confession Box is used -- and End of Turn is a decision with no answers at all. They are
    # refused here by their shape rather than by a list of ids, and the caller winds the game on.
    if not answers:
        raise Unplayable("not a turn: %s" % offer.get("decision_id", "an unnamed decision"))
    for key, said in NOT_YET:
        if _carried(answers, key):
            raise Unplayable("this turn carries %s, which the player cannot press yet" % said)

    out: list[dict] = []
    out.extend(_sow(answers))
    tile = answers.get("tile")
    if tile is None:
        raise Unplayable("this turn acts on no tile, so there is no duty action to press")
    resolution = answers.get("resolution")
    if not resolution:
        raise Unplayable("this turn names no resolution")

    if resolution == "tithe":
        out.append({"press": "tithe", "tile": tile, "resource": answers.get("tithe")})
    elif resolution == "ordination":
        steps = list(answers.get("ordination") or ())
        if not steps:
            raise Unplayable("an ordination with no steps is a turn nobody can press")
        for step in steps:
            out.append({"press": "step", "tile": tile, "resolution": resolution, "step": step})
    else:
        out.append({"press": "action", "tile": tile, "resolution": resolution})

    # TAXATION'S TWO STEPS, IN THE ORDER IT ASKS THEM. Step I is answered on the Taxation tile's
    # own three; step II on the counters of the tiles that pay, and WHICH tile pays for a given
    # resource is the board's answer rather than this one's -- see the press's own search.
    if answers.get("tax_i"):
        out.append({"press": "tax1", "tile": tile, "resource": answers["tax_i"]})
    for key in (answers.get("tax_ii") or ()):
        out.append({"press": "tax2", "resource": key})

    # AND WHAT GIVE ALMS PAYS, which is pressed on the seat's own counters -- the same gesture
    # as a wildcard hire's payment and for the same reason: paying is answered where the stocks
    # are drawn. The offer carries the pair as [silver, wheat] and each unit is its own press.
    alms = answers.get("alms") or (0, 0)
    for resource, many in (("silver", alms[0]), ("wheat", alms[1])):
        for _ in range(int(many or 0)):
            out.append({"press": "pay_alms", "resource": resource})

    # AND AN ARRANGEMENT, WHICH IS TWO PRESSES PER ACOLYTE: one to lift and one to put down. The
    # offer carries the NET movement per space, so the lifts are the spaces that lost somebody
    # and the drops are the spaces that gained one, paired off in that order.
    out.extend(_allocation(answers.get("allocation") or ()))

    # AND THE ANSWERS THAT HANG OFF THE ACTION, each pressed where the board asks for it: a
    # building in the stack, another road on the box that lays them.
    for key in ("built", "donated_building"):
        if answers.get(key):
            out.append({"press": "building", "id": answers[key]})
    roads = answers.get("roads") or 0
    for _ in range(int(roads)):
        out.append({"press": "road", "tile": tile, "resolution": resolution})

    out.append({"press": "confirm"})
    return out


def _sow(answers: dict) -> list[dict]:
    """The route, as presses on the positions it passes through.

    ONE PATH AND NOT SEVERAL. A walk publishes every path that reaches the offer, and a turn
    with two of them is one the board cannot be driven to without choosing between them -- which
    is a choice the offer does not record. Refused rather than guessed at.

    AND A SOW GIVEN UP ON IS NOT A ROUTE. `given_up` is the acolyte left standing where it was;
    there is a press for it on the board and none of the turns this player has met carry one.
    """
    walk = answers.get("walk") or {}
    if walk.get("given_up"):
        raise Unplayable("this turn gives a sow up part way, which the player cannot press yet")
    paths = walk.get("paths") or []
    if not paths:
        raise Unplayable("this turn carries no sow route")
    if len(paths) > 1:
        raise Unplayable("this turn is reached by %d routes and the offer does not say which "
                         "one it was walked by" % len(paths))
    return [{"press": "sow", "at": int(at)} for at in paths[0]]


def _allocation(pairs) -> list[dict]:
    """The lifts and the drops that add up to this net arrangement.

    PAIRED OFF AND NOT ORDERED. The offer says a space is one down and another one up; which
    acolyte went where is not a fact the game holds, and the board takes them in any order --
    so the lifts are spent against the drops in the order the engine listed them, which is
    stable and is all the stability this needs.

    AND A NET THAT DOES NOT BALANCE IS NOT AN ARRANGEMENT THIS CAN PRESS. Every acolyte lifted
    is put down somewhere; a list that gains more than it loses describes a board with people
    appearing on it, and guessing where they came from is exactly the kind of invention this
    tool must not do.
    """
    lifts, drops = [], []
    for space, count in pairs:
        if count < 0:
            lifts.extend([space] * (-int(count)))
        elif count > 0:
            drops.extend([space] * int(count))
    if not lifts and not drops:
        return []
    if len(lifts) != len(drops):
        raise Unplayable("this turn moves %d acolytes out of their spaces and %d into others"
                         % (len(lifts), len(drops)))
    out = []
    for lift, drop in zip(lifts, drops):
        out.append({"press": "alloc", "space": lift})
        out.append({"press": "alloc", "space": drop})
    return out
