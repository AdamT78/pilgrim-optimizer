"""What the turn player presses for a given turn, which is the half of it that needs no browser.

THE TOOL IS A GUARD AND IS GUARDED. A player that quietly pressed the wrong thing would report
faults that are its own, and a board changed underneath it would be reported as working -- both
of which are worse than having no tool, because they cost trust in the only check that plays a
turn. So the part that decides WHAT to press is pure, and this is where it is held.

WHAT IS NOT HERE: which element carries a gesture, and whether the press landed. Those need a
page and a browser, and they are exercised by running the tool -- see tools/turn_player.
"""

from __future__ import annotations

import pytest

from tools.turn_player import driving
from tools.turn_player.pressing import Unplayable, presses_for


class _Board:
    """A board that answers scripted questions and writes down what was pressed.

    NOT A BROWSER AND NOT PRETENDING TO BE. Which element carries a gesture needs a page, and
    that is exercised by running the tool. What is held here is the ORDER the presses go in --
    that a sow still asking for a figure is answered before the press that is not one of its own
    -- which is orchestration and needs no page at all.

    `waiting` IS WHAT THE BOARD SAYS TO PRESS, each time it is asked: a position, or None.
    """

    def __init__(self, waiting: list) -> None:
        self.waiting = list(waiting)
        self.pressed: list[str] = []
        self.trouble: dict[str, str] = {}

    def evaluate(self, script, arg=None):
        if script is driving.EXTRA_FIGURE_TO_PRESS:
            return self.waiting.pop(0) if self.waiting else None
        if script is driving.MID_TURN:
            return {"phase": "sow", "line": None}
        for kind, how in driving.WHERE.items():
            if script is how:
                self.pressed.append(kind)
                return self.trouble.get(kind)
        raise AssertionError("the board was asked something this harness has no answer for")

    def wait_for_timeout(self, _ms):
        return None


def _offer(ident="a turn", **answers):
    """One offer in the shape the wire sends, with the fields a turn always carries."""
    said = {"walk": {"paths": [[0, 1]], "given_up": None}, "tile": 4,
            "resolution": "produce_wheat", "ordination": [], "tithe": None,
            "tax_i": None, "tax_ii": [], "allocation": [], "alms": [0, 0],
            "hire": None, "payment": [], "donated_building": None, "built": None,
            "roads": None, "bank": [None, None, None, None], "scriptorium": None,
            "customs_house": None, "wagon_yard": [None, None]}
    said.update(answers)
    return {"decision_id": ident, "answers": said}


def test_a_cloisters_sow_gives_its_extra_figure_back_before_the_press_that_is_not_its_own() -> None:
    """A seat holding the Cloisters has one figure too many down at the end of its sow, and a
    person who wants a turn that skips nothing picks that figure back up.

    IT WAS REPORTED AS THE BOARD MAKING A TURN NOBODY ASKED FOR. The player pressed the duty
    action instead, the board read it as a step of the walk -- a running walk owns the board,
    whatever the phase strip says -- and the turn walked off into a Cloisters sow. The board was
    right and the gesture was missing.

    THE GESTURE WAS A CONFIRM AND IS A PRESS ON A TILE. Ruled 30 December 2026: the Cloisters
    sows one further and one figure comes back, with no confirm in it.

    Falsify: press on without it; give a figure back before a press of the sow's own, which
    would end the walk halfway; press a tile where the board names none, which would be a step
    nobody took.
    """
    board = _Board(waiting=[2])
    said = driving.play(board, [{"press": "sow", "at": 0}, {"press": "sow", "at": 1},
                                {"press": "action", "tile": 4, "resolution": "produce_wheat"}],
                        beat=0)

    assert board.pressed == ["sow", "sow", "sow", "action"], (
        "the extra figure was not given back before the duty was pressed: %s" % (board.pressed,))
    assert [one["press"].get("ends") for one in said["pressed"]] == [None, None, "sow", None], (
        "giving the figure back is not reported as its own press: %s" % (said["pressed"],))
    assert said["pressed"][2]["press"]["walked"] == [2], said["pressed"][2]
    assert said["trouble"] is None and said["stopped_at"] is None, (
        "ending the sow was reported as a fault: %s" % (said,))


def test_a_figure_with_two_places_to_go_is_put_down_and_then_given_back() -> None:
    """Where the Cloisters' figure has more than one place to go the board does not put it down,
    so the player does -- and then picks it up, which is two presses the board names one at a
    time.

    Falsify: stop after the first; go on pressing while the board still names a tile.
    """
    board = _Board(waiting=[4, 4, 4])
    said = driving.play(board, [{"press": "action", "tile": 4, "resolution": "produce_wheat"}],
                        beat=0)

    assert board.pressed == ["sow", "sow", "action"], (
        "the figure was not put down and then given back: %s" % (board.pressed,))
    assert said["pressed"][0]["press"]["walked"] == [4, 4], said["pressed"][0]


def test_a_sow_that_asks_for_no_figure_is_left_alone() -> None:
    """The board crosses by itself wherever nobody can carry the sow further, and a tile pressed
    there would be a step of a sow that is over."""
    board = _Board(waiting=[None, None])
    driving.play(board, [{"press": "sow", "at": 0},
                         {"press": "action", "tile": 4, "resolution": "produce_wheat"},
                         {"press": "confirm"}], beat=0)

    assert board.pressed == ["sow", "action", "confirm"], (
        "a sow that asked for nothing was pressed on anyway: %s" % (board.pressed,))


def test_a_figure_that_cannot_be_given_back_stops_the_turn_where_it_stands() -> None:
    """The board named a tile and then had nothing there to press, which is a fault about the
    board and not something to walk past."""
    board = _Board(waiting=[2, 2])
    board.trouble["sow"] = "no cell for position 2 (east)"
    said = driving.play(board, [{"press": "action", "tile": 4, "resolution": "produce_wheat"}],
                        beat=0)

    assert "action" not in board.pressed, (
        "the turn was pressed on over a sow it could not get out of: %s" % (board.pressed,))
    assert set(board.pressed) == {"sow"}, (
        "something other than the one press was made: %s" % (board.pressed,))
    assert said["trouble"] == "no cell for position 2 (east)", (
        "a press that found nothing was not reported: %s" % (said,))
    assert said["stopped_at"]["walked"] == [2], (
        "the board was asked for another tile after a press that found nothing: %s"
        % (said["stopped_at"],))


def test_a_turn_is_sown_before_it_is_acted_on_and_confirmed_last() -> None:
    """The board insists on both: a tile takes the click as a route step until the sow is done,
    and a turn is one decision that the board sends at the confirm."""
    said = presses_for(_offer(walk={"paths": [[0, 5, 6]], "given_up": None}))

    assert [one["press"] for one in said] == ["sow", "sow", "sow", "action", "confirm"]
    assert [one["at"] for one in said[:3]] == [0, 5, 6]
    assert said[3] == {"press": "action", "tile": 4, "resolution": "produce_wheat"}


def test_a_tithe_is_pressed_on_the_counter_and_not_as_an_action() -> None:
    said = presses_for(_offer(resolution="tithe", tithe="stone"))

    assert said[-2] == {"press": "tithe", "tile": 4, "resource": "stone"}
    assert not any(one["press"] == "action" for one in said)


def test_an_ordination_is_one_press_per_step_in_the_order_the_offer_lists_them() -> None:
    """Two ordains and an ordain with a mission are different turns, so the steps are pressed
    one at a time rather than the action being chosen once."""
    said = presses_for(_offer(resolution="ordination", ordination=["ordain", "mission"]))

    assert [one.get("step") for one in said if one["press"] == "step"] == ["ordain", "mission"]
    assert not any(one["press"] == "action" for one in said)


def test_the_first_road_comes_with_the_box_and_only_the_rest_are_pressed() -> None:
    """Pressing Construct Road lays one road, so a one-road turn needs no road press at all.

    THE BOARD SETS ITS COUNT TO 1 ON THE ACTION PRESS -- the line reads "roads laid (1/2)" before
    anything else is touched -- so a player that pressed the whole number laid one too many. A
    one-road turn came out as the Road Engineer's two, which is the board narrowing correctly and
    this tool walking past the turn it had asked for.

    Falsify: press the whole count; press none; press one on a turn that lays one.
    """
    one = presses_for(_offer(resolution="construct_road_deferred", roads=1))
    two = presses_for(_offer(resolution="construct_road_deferred", roads=2))
    three = presses_for(_offer(resolution="construct_road_deferred", roads=3))

    assert [p["press"] for p in one] == ["sow", "sow", "action", "confirm"], (
        "a turn that lays the one road the box lays was given a press of its own: %s" % (one,))
    assert [p["press"] for p in two].count("road") == 1, (
        "a two-road turn is not one press past the box: %s" % (two,))
    assert [p["press"] for p in three].count("road") == 2, (
        "the count past the box does not follow the turn: %s" % (three,))
    # ---- AND EACH ONE IS PRESSED WHERE THE BOX IS, which is the tile the action was taken on.
    assert all(p["tile"] == 4 and p["resolution"] == "construct_road_deferred"
               for p in two if p["press"] == "road"), (
        "a road was pressed somewhere other than the box that lays them: %s" % (two,))


def test_a_named_building_is_pressed_in_the_stack_after_the_action_that_asks_for_it() -> None:
    built = presses_for(_offer(resolution="construct_building", built="chapel"))
    given = presses_for(_offer(resolution="give_alms_donate_building", donated_building="mill"))

    assert built[-2] == {"press": "building", "id": "chapel"}
    assert built.index({"press": "building", "id": "chapel"}) > 1
    assert given[-2] == {"press": "building", "id": "mill"}


def test_taxation_answers_its_own_three_first_and_the_paying_tiles_after() -> None:
    """Step I is a resource on Taxation's own tile; step II is taken off whichever tiles pay,
    and WHICH tile pays is the board's answer rather than this one's -- so step II names only
    the resource."""
    said = presses_for(_offer(resolution="taxation", tax_i="stone",
                              tax_ii=["wheat", "wheat", "silver"]))

    kinds = [one["press"] for one in said]
    assert kinds == ["sow", "sow", "action", "tax1", "tax2", "tax2", "tax2", "confirm"]
    assert [one["resource"] for one in said if one["press"] == "tax2"] \
        == ["wheat", "wheat", "silver"]


def test_what_give_alms_pays_is_pressed_a_unit_at_a_time_on_the_seats_own_counters() -> None:
    """The same gesture as every other payment on this board: your stocks light and you press
    them. The offer carries the pair as [silver, wheat]."""
    said = presses_for(_offer(resolution="give_alms_paid", alms=[1, 2]))
    paid = [one["resource"] for one in said if one["press"] == "pay_alms"]

    assert paid == ["silver", "wheat", "wheat"], paid
    assert said[-1] == {"press": "confirm"}


def test_a_turn_that_gives_nothing_presses_no_counters() -> None:
    """[0, 0] is what nearly every turn in the game carries, and a player that read it as a
    payment would press a counter the board is not offering on every turn it plays."""
    said = presses_for(_offer(alms=[0, 0]))

    assert not any(one["press"] == "pay_alms" for one in said)


def test_an_arrangement_is_a_lift_and_a_drop_for_every_acolyte_moved() -> None:
    said = presses_for(_offer(resolution="allocation",
                              allocation=[["abbey", -2], ["fields", 1], ["vestry", 1]]))
    moves = [one["space"] for one in said if one["press"] == "alloc"]

    assert moves == ["abbey", "fields", "abbey", "vestry"], moves


def test_an_arrangement_that_does_not_balance_is_refused_rather_than_guessed_at() -> None:
    """People do not appear on a player board, so a net that gains more than it loses is not an
    arrangement this tool understands -- and inventing where they came from is the one thing it
    must never do."""
    with pytest.raises(Unplayable) as no:
        presses_for(_offer(resolution="allocation", allocation=[["abbey", -1], ["fields", 2]]))

    assert "1 acolytes out" in str(no.value) and "2 into" in str(no.value)


@pytest.mark.parametrize("answers,named", [
    ({"bank": ["well", "wheat", 1, "well"]}, "the Bank's silver"),
    ({"scriptorium": "scriptorium"}, "the Scriptorium"),
    ({"customs_house": "customs_house"}, "the Customs House"),
])
def test_an_answer_the_player_cannot_press_refuses_the_whole_turn_and_names_itself(
        answers, named) -> None:
    """A player that pressed what it understood and left the rest would confirm a turn nobody
    chose -- and report the board as broken for refusing it. The refusals are also the list of
    what to teach it next, which is why each one says what it was."""
    with pytest.raises(Unplayable) as no:
        presses_for(_offer(**answers))

    assert named in str(no.value)


def test_a_hire_opens_the_card_before_it_takes_the_building() -> None:
    """The hire press lives in the card, so the card has to be up: one gesture for a person,
    two here. It is placed between the sow and the action, which is where all but one of the
    three hire windows opens."""
    said = presses_for(_offer(hire="well"))
    kinds = [one["press"] for one in said]

    assert kinds == ["sow", "sow", "card", "hire", "action", "confirm"], kinds
    assert said[2] == {"press": "card", "id": "well"}
    assert said[3] == {"press": "hire", "id": "well"}


def test_what_pays_for_a_hire_is_pressed_after_the_building_is_taken() -> None:
    said = presses_for(_offer(hire="well", payment=[["well", "wheat"]]))

    assert said[4] == {"press": "pay_hire", "id": "well", "resource": "wheat"}
    assert [one["press"] for one in said[:4]] == ["sow", "sow", "card", "hire"]


def test_a_turn_that_hires_two_buildings_is_refused_rather_than_half_pressed() -> None:
    """The offers can pay for two in one turn -- a Kogge and a Cloisters -- and the board's own
    state holds one hire. Pressing the first and confirming would send a turn nobody chose."""
    with pytest.raises(Unplayable) as no:
        presses_for(_offer(hire="kogge",
                           payment=[["kogge", "wheat"], ["cloisters", "silver"]]))

    assert "kogge" in str(no.value) and "cloisters" in str(no.value)


def test_a_payment_for_a_building_the_turn_does_not_hire_is_refused() -> None:
    """Which is the same claim from the other end, and the shape a wire change would arrive in."""
    with pytest.raises(Unplayable) as no:
        presses_for(_offer(payment=[["well", "wheat"]]))

    assert "does not hire" in str(no.value)


def test_a_decision_that_is_not_a_turn_says_so_by_name() -> None:
    """End of Turn, a start player, a Confession Box: decisions with no answers at all. Refused
    by their shape rather than by a list of ids, so a decision added to the game is covered."""
    with pytest.raises(Unplayable) as no:
        presses_for({"decision_id": "end_turn", "answers": {}})

    assert "not a turn" in str(no.value) and "end_turn" in str(no.value)


def test_a_turn_reached_by_two_routes_is_refused_rather_than_walked_down_one() -> None:
    with pytest.raises(Unplayable) as no:
        presses_for(_offer(walk={"paths": [[0, 1], [0, 5]], "given_up": None}))

    assert "2 routes" in str(no.value)


def test_a_silence_is_not_an_answer_whichever_shape_the_wire_sends_it_in() -> None:
    """Null, an empty list, and a list of nulls all mean "this turn does not do that", and a
    player that read any of them as an answer would refuse every turn in the game."""
    said = presses_for(_offer())

    assert [one["press"] for one in said] == ["sow", "sow", "action", "confirm"]
