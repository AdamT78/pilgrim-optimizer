"""A building that moves an acolyte is hired in one step and moves them in another.

THE DESIGNER'S QUESTION, 1 JANUARY 2027, about the last three hires not paid at the press: "is
there a good reason why these buildings do not follow our new standard when payment for hire is
deduced?" There was not. The Dormitory, the Inquisition and the Library are used through a
relocation step, and from a hired source that one step paid the fee and named the place -- so at
a board the fee waited for the place, and the question could be put down in between for nothing.

SO THE HIRE IS A STEP OF ITS OWN, for a reader that asks, and the move follows from a building
in hand. What that means is held here the way `tests/test_a_trade_is_hired_and_then_made.py`
holds it for the four that trade: the moves a seat is offered after the hire are the moves it
would be offered if it OWNED the building and held what the fee left, and the two steps together
reach what the one step reached.

THE HIRE IS OFFERED WHERE IT LEAVES SOMEBODY TO MOVE AND NOWHERE ELSE, which is what a
relocation from a hired source has always been offered on, and at the end of the turn the move
belongs to: before the turn is resolved for the Dormitory and the Inquisition, after it for the
Library.

THE POSITIONS ARE MADE, by the audit's own maker, on the Bank's full board.
"""

from __future__ import annotations

import itertools

import pytest

from pilgrim.io.board import capture_buildings
from pilgrim.model.actions import (
    BuildingActivationStep,
    BuildingRelocationStep,
    EndTurnAction,
    FullTurnAction,
    action_id,
)
from pilgrim.rules.buildings import (
    EFFECT_AT_END_OF_TURN_BUILDING_IDS,
    EFFECT_AT_START_OF_TURN_BUILDING_IDS,
    RELOCATION_BUILDING_IDS,
    SINGLE_ACT_BUILDING_IDS,
    BuildingAbilityReason,
    building_ability_in_turn,
)
from pilgrim.rules.transition import (
    TransitionValidationError,
    apply_action,
    apply_turn_step,
    legal_actions,
    turn_step_id,
    turn_steps,
)
from tools.audits import offered_against_accepted as audit

#: THE MERCHANT'S TILE FOR EACH RESOURCE on the Bank's full board, and the one that names none.
MERCHANT_ON = {"wheat": 1, "silver": 2, "stone": 3, None: 8}
CITY, GIVE_ALMS = 0, 5


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return audit.folder_for_positions(
        tmp_path_factory.mktemp("a_relocation_is_hired_and_then_made"))


def _at(folder, *, holds=(), market=(), opponent=(), stock=(0, 0, 0), merchant="wheat",
        city=1, on_a_tile=1, resolved=False):
    """A seat on the Bank's full board: what it holds, what is live, what it has -- stone,
    silver, wheat -- and where its acolytes stand. `resolved` takes a whole turn first, which is
    the only board a Library is asked on; the turn is one that leaves the City as it was."""
    scenario = audit.position(folder, audit.Case(
        holds=tuple(holds), market=tuple(market), opponent_holds=tuple(opponent),
        stock=tuple(stock), merchant=MERCHANT_ON[merchant], acolytes_at=GIVE_ALMS, acolytes=1))
    state, config = scenario.state, scenario.config
    me = state.active_player
    vector = [0] * len(state.player_vector(me))
    vector[CITY], vector[GIVE_ALMS] = city, max(on_a_tile, 1 if resolved else 0)
    state = state.with_player_vector(me, tuple(vector))
    if resolved:
        # A TITHE TAKEN FROM WHERE THE ACOLYTE LANDS, SOWN OFF THE TILE: the City is not lifted,
        # so it holds after the turn exactly what it held before, and nobody is sent home.
        turns = sorted(
            (turn for turn in legal_actions(state, config)
             if isinstance(turn, FullTurnAction)
             and ":sow:%d:" % GIVE_ALMS in action_id(turn) and ":action:tithe:" in action_id(turn)),
            key=action_id)
        assert turns, "the made position offers no tithe sown off the tile"
        state = apply_action(state, turns[0], config).state
        assert state.player_vector(me)[CITY] == city, state.player_vector(me)
    return state, config


def _steps(state, config, building):
    """What a board is offered for one building, which is the list a player takes a hire from."""
    return [step for step in turn_steps(state, config, hires_for_the_turn=True)
            if getattr(step, "building_id", None) == building]


def _hires(state, config, building):
    return [step for step in _steps(state, config, building)
            if isinstance(step, BuildingActivationStep)]


def _moves(state, config, building):
    return [step for step in _steps(state, config, building)
            if isinstance(step, BuildingRelocationStep)]


def _left(state):
    """What a step leaves that a player can see: every seat's board and stock, and what is spent."""
    return (state.players, state.merchant_board_position,
            state.turn_progress.used_buildings, state.turn_progress.hired_buildings)


def _hands(folder):
    """Each of the three live on the market, over what a seat can pay with, what else is in its
    hand -- nothing, a Bank, a Wagon Yard -- and whether anybody stands where the move needs."""
    for building in sorted(RELOCATION_BUILDING_IDS):
        resolved = building in EFFECT_AT_END_OF_TURN_BUILDING_IDS
        for holds in ((), ("bank",), ("wagon_yard",)):
            for merchant in ("wheat", "silver", "stone", None):
                for stock in itertools.product((0, 1, 3), repeat=3):
                    for city, on_a_tile in ((1, 1), (0, 1), (1, 0)):
                        if resolved and not on_a_tile:
                            continue
                        state, config = _at(folder, holds=holds, market=(building,),
                                            stock=stock, merchant=merchant, city=city,
                                            on_a_tile=on_a_tile, resolved=resolved)
                        label = "%s | holds %s | merchant on %s | %d/%d/%d | city %d tile %d" % (
                            building, "+".join(holds) or "-", merchant, *stock, city, on_a_tile)
                        yield building, state, config, label


def test_the_three_are_the_start_of_turn_pair_and_the_library() -> None:
    """Falsified by a fourth building that moves an acolyte and is hired the old way."""
    assert RELOCATION_BUILDING_IDS == {"dormitory", "inquisition", "library"}
    assert RELOCATION_BUILDING_IDS == (
        EFFECT_AT_START_OF_TURN_BUILDING_IDS | EFFECT_AT_END_OF_TURN_BUILDING_IDS)
    assert RELOCATION_BUILDING_IDS <= SINGLE_ACT_BUILDING_IDS


def test_the_hire_is_offered_to_a_board_and_not_to_a_reader_of_whole_turns(folder) -> None:
    """Falsified by a search being offered the hire twice, or a board not at all.

    A RELOCATION FROM A HIRED SOURCE STILL SPELLS THE HIRE, fee and place in one step, for every
    recording and every player written against it. The hire on its own is offered beside it
    where a reader asks for the hires a turn can also spell -- which a board does.
    """
    state, config = _at(folder, market=("inquisition",), stock=(0, 2, 2))
    plain = [step for step in turn_steps(state, config)
             if getattr(step, "building_id", None) == "inquisition"]
    assert len(plain) == 8 and all(isinstance(step, BuildingRelocationStep) for step in plain), (
        plain)
    asked = _steps(state, config, "inquisition")
    assert [turn_step_id(step) for step in asked if step not in plain] == [
        "turn_step:building_activation:inquisition:from:market:pay:wheat"], (
        "a board is offered %s beyond what a reader of whole turns is"
        % [turn_step_id(step) for step in asked if step not in plain])
    assert [step for step in asked if step in plain] == plain, (
        "asking for the hires took a relocation off the list a recording is replayed against")


def test_the_hire_and_then_the_move_reach_what_the_one_step_reached(folder) -> None:
    """Falsified by a fee that differs, a place lost or gained, or a board the two disagree on.

    OVER EVERY MADE HAND. For each way the fee can be settled the hire is offered exactly where
    the one step is; taken, it leaves the building hired and unused and the fee paid; the moves
    then on offer are a holder's -- no fee, no source but the seat's own -- to exactly the places
    the one step could name; and each of them leaves the board the one step left.
    """
    hands = hires = moves = 0
    for building, state, config, label in _hands(folder):
        hands += 1
        together = _moves(state, config, building)
        alone = _hires(state, config, building)
        assert {(step.source, step.hire_payment) for step in alone} == {
            (step.source, step.hire_payment) for step in together}, (
            "%s: the hire alone is offered for %s and the hire with its move for %s" % (
                label, sorted(turn_step_id(step) for step in alone),
                sorted({(step.source, step.hire_payment) for step in together}, key=str)))
        assert len(alone) == len({turn_step_id(step) for step in alone}), label
        for hire in alone:
            hires += 1
            hired = apply_turn_step(state, config, hire)
            assert building in hired.turn_progress.hired_buildings, label
            assert building not in hired.turn_progress.used_buildings, (
                "%s: the hire alone marked the building used, and it has moved nobody" % label)
            assert hired.player_vector(hired.active_player) == state.player_vector(
                state.active_player), "%s: the hire alone moved somebody" % label
            assert not _hires(hired, config, building), (
                "%s: a building already hired is offered for hire again" % label)
            after = _moves(hired, config, building)
            assert after and all(step.source == "own_active" and step.hire_payment is None
                                 for step in after), (
                "%s: after the hire the moves are %s" % (
                    label, [turn_step_id(step) for step in after]))
            paired = {step.selected_position: step for step in together
                      if (step.source, step.hire_payment) == (hire.source, hire.hire_payment)}
            assert {step.selected_position for step in after} == set(paired), (
                "%s: the places after the hire are %s and the one step named %s" % (
                    label, sorted(str(step.selected_position) for step in after),
                    sorted(str(place) for place in paired)))
            for move in after:
                moves += 1
                two = apply_turn_step(hired, config, move)
                one = apply_turn_step(state, config, paired[move.selected_position])
                assert _left(two) == _left(one), (
                    "%s: %s then %s leaves a different board from %s" % (
                        label, turn_step_id(hire), turn_step_id(move),
                        turn_step_id(paired[move.selected_position])))
                assert not _steps(two, config, building), label
    # AND IT LOOKED AT SOMETHING, of every kind: a guard that stopped looking would pass.
    assert (hands, hires, moves) == (2592, 1557, 8505), (hands, hires, moves)


def test_a_hire_that_leaves_nobody_to_move_is_neither_offered_nor_taken(folder) -> None:
    """Falsified by a fee paid for a move that cannot be made.

    AN INQUISITION WITH NOBODY IN THE CITY AND A DORMITORY WITH NOBODY ON A TILE. The one step
    was never offered there, and the hire alone is not -- and sent anyway it is refused, by the
    same function that refused to offer it.
    """
    for building, city, on_a_tile in (("inquisition", 0, 1), ("dormitory", 1, 0)):
        state, config = _at(folder, market=(building,), stock=(0, 2, 2),
                            city=city, on_a_tile=on_a_tile)
        assert not _steps(state, config, building), (building, _steps(state, config, building))
        hire = BuildingActivationStep(building_id=building, source="market", hire_payment="wheat")
        with pytest.raises(TransitionValidationError, match="nobody to move"):
            apply_turn_step(state, config, hire)
    # AND WITH SOMEBODY THERE THE SAME STEP IS TAKEN, so the refusal above is about who stands
    # where and not about the step.
    state, config = _at(folder, market=("inquisition",), stock=(0, 2, 2))
    apply_turn_step(state, config, BuildingActivationStep(
        building_id="inquisition", source="market", hire_payment="wheat"))


def test_the_hire_is_taken_at_the_end_of_the_turn_its_move_belongs_to(folder) -> None:
    """Falsified by a Library hired before the turn it follows, or a Dormitory hired after it.

    A FEE TAKEN AT THE WRONG END WOULD PAY FOR A MOVE THE TURN CANNOT MAKE. Not offered there,
    and refused there if sent.
    """
    before, config = _at(folder, market=("dormitory", "inquisition", "library"), stock=(0, 3, 3))
    after, _ = _at(folder, market=("dormitory", "inquisition", "library"), stock=(0, 3, 3),
                   resolved=True)
    assert not before.turn_progress.resolution_committed
    assert after.turn_progress.resolution_committed

    def offered(state):
        return sorted({step.building_id for step in turn_steps(
            state, config, hires_for_the_turn=True) if isinstance(step, BuildingActivationStep)
            and step.building_id in RELOCATION_BUILDING_IDS})

    assert offered(before) == ["dormitory", "inquisition"], offered(before)
    assert offered(after) == ["library"], offered(after)
    for state, wrong in ((before, ("library",)), (after, ("dormitory", "inquisition"))):
        for building in wrong:
            with pytest.raises(TransitionValidationError, match="this end of the turn"):
                apply_turn_step(state, config, BuildingActivationStep(
                    building_id=building, source="market", hire_payment="wheat"))


def test_a_building_the_seat_holds_is_not_hired(folder) -> None:
    """Falsified by a holder offered, or charged, a hire of their own building."""
    state, config = _at(folder, holds=("inquisition",), stock=(0, 2, 2))
    assert not _hires(state, config, "inquisition")
    assert len(_moves(state, config, "inquisition")) == 8
    with pytest.raises(TransitionValidationError, match="hired building source"):
        apply_turn_step(state, config, BuildingActivationStep(
            building_id="inquisition", source="own_active", hire_payment=None))


def test_a_building_hired_and_not_yet_used_is_in_hand_and_says_so(folder) -> None:
    """Falsified by a Dormitory just paid for that reads as spent, or as still for hire.

    WHAT A BOARD DRAWS A CARD FROM. Between the hire and the move the building is usable with
    nothing more to pay, hired by this seat; once it has moved somebody it is used.
    """
    state, config = _at(folder, market=("dormitory",), stock=(0, 2, 2))
    me = state.active_player
    hired = apply_turn_step(state, config, _hires(state, config, "dormitory")[0])
    source = building_ability_in_turn(hired, config, acting_player=me, building_key="dormitory")
    assert source.usable and not source.reason, (source.usable, source.reason)
    (row,) = [row for row in capture_buildings(hired, config)["buildings"]
              if row["id"] == "dormitory"]
    assert row["hired_by"] == int(me) and row["usable"] and row["reason"] == "", row

    moved = apply_turn_step(hired, config, _moves(hired, config, "dormitory")[0])
    source = building_ability_in_turn(moved, config, acting_player=me, building_key="dormitory")
    assert not source.usable and source.reason == BuildingAbilityReason.ALREADY_USED, (
        source.usable, source.reason)


def test_a_hire_paid_for_and_not_used_still_leaves_the_turn_to_take(folder) -> None:
    """Falsified by a turn that cannot be taken, or ended, until the move is made.

    "YOU CAN PAY FOR A BUILDING AND THEN NOT USE IT - THIS IS OK." A Dormitory hired and left
    alone: every whole turn is still on offer. A Library hired and left alone: the turn can
    still be ended.
    """
    state, config = _at(folder, market=("dormitory",), stock=(0, 2, 2))
    hired = apply_turn_step(state, config, _hires(state, config, "dormitory")[0])
    assert any(isinstance(turn, FullTurnAction) for turn in legal_actions(hired, config)), (
        "a Dormitory hired and not used leaves no turn to take")

    state, config = _at(folder, market=("library",), stock=(0, 2, 2), resolved=True)
    hired = apply_turn_step(state, config, _hires(state, config, "library")[0])
    assert any(isinstance(turn, EndTurnAction) for turn in legal_actions(hired, config)), (
        "a Library hired and not used cannot have its turn ended")
