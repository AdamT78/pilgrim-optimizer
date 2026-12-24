"""The single space above the Alms track, which the board calls "1st".

WHAT MAKES IT DIFFERENT FROM A ROW. Every row of the track holds any number of discs, and at
season end the rows are compared: highest position, then piety, then turn order. This space holds
ONE disc, and standing on it ends the comparison -- that player has the season's alms outcome
whatever anybody else's position or piety. So it is two rules, not one: a capacity, and a
resolution that stops asking.

AND THE WAY IT WOULD HAVE FAILED SILENTLY. Every comparison in _determine_alms_leader runs each
position through clamp_alms_position, and the track ends at max_position -- so a disc on the
space above clamps down onto the last row and is compared like any other. The season would have
been decided on piety, by a rule that no longer applied, with nothing anywhere saying so. That is
what test_reaching_first_place_settles_the_season_rather_than_winning_a_comparison is for, and
why its sample gives the loser more piety.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from pilgrim.io.event_text import format_event_for_players
from pilgrim.model.config import AlmsConfig
from pilgrim.model.enums import EventType, PlayerId
from pilgrim.io.scenarios import load_scenario
from pilgrim.rules.alms import (
    alms_first_place_holder,
    alms_position_ceiling,
    clamp_alms_position,
    crossed_alms_thresholds,
    move_alms_position,
    resolve_alms_season_end,
)

SCENARIO = "scenarios/mancala_sandbox_001.json"


def _loaded():
    scenario = load_scenario(SCENARIO)
    return scenario.state, scenario.config.alms


def _at(state, **positions):
    """Put named seats on named Alms rows, and give each a piety if asked."""
    for seat, value in positions.items():
        player = PlayerId(int(seat.lstrip("s")))
        if isinstance(value, tuple):
            position, piety = value
        else:
            position, piety = value, state.player_state(player).piety
        state = state.with_player_state(
            player,
            replace(state.player_state(player), alms_position=position, piety=piety),
        )
    return state


def test_the_space_sits_directly_above_the_track_and_nowhere_else() -> None:
    """IT IS NOT A FREE CHOICE, so a config that puts it anywhere else is refused rather than
    drawn. The board has one space above row 6; a config naming row 9 would describe a track with
    a gap in it, and every ceiling in the rules would then be two numbers apart for no reason.

    Falsify: accept any position above the track; accept one inside it; default it to the track's
    own last row, which would make reaching it indistinguishable from topping out.
    """
    _state, config = _loaded()
    assert config.first_place_position == config.max_position + 1

    for wrong in (config.max_position, config.max_position + 2, 0):
        with pytest.raises(ValueError, match="first_place_position"):
            AlmsConfig(
                max_position=config.max_position,
                threshold_rewards=config.threshold_rewards,
                optional_threshold_rows=config.optional_threshold_rows,
                alms_table_scoring=config.alms_table_scoring,
                first_place_position=wrong,
            )


def test_an_empty_space_is_reachable_and_an_occupied_one_is_not() -> None:
    """THE CAPACITY, WHICH IS THE FIRST OF THE TWO RULES.

    Movement is "advance by what you paid, capped" -- so the cap is where the rule lives. While
    the space is empty the cap is the space; while somebody is on it, everybody else is held to
    the track's last row and cannot be moved past it by any payment.

    Falsify: cap everybody at the track; cap everybody at the space; let a second disc on.
    """
    state, config = _loaded()
    one, two = PlayerId(0), PlayerId(1)

    # ---- EMPTY: the ceiling is the space, and enough movement reaches it.
    empty = _at(state, s0=3, s1=0)
    assert alms_first_place_holder(empty, config) is None
    assert alms_position_ceiling(empty, one, config) == config.first_place_position, (
        "the space is empty and the ceiling is %d, which is the track's last row"
        % alms_position_ceiling(empty, one, config))
    ceiling = alms_position_ceiling(empty, one, config)
    assert move_alms_position(3, 4, config, ceiling=ceiling) == config.first_place_position
    assert move_alms_position(3, 99, config, ceiling=ceiling) == config.first_place_position, (
        "overshooting the space should stop on it rather than pass it")

    # ---- OCCUPIED: everybody else stops on the track's last row.
    taken = _at(state, s0=config.first_place_position, s1=2)
    assert alms_first_place_holder(taken, config) == one
    assert alms_position_ceiling(taken, two, config) == config.max_position, (
        "seat one holds the space and seat two is offered row %d"
        % alms_position_ceiling(taken, two, config))
    assert move_alms_position(
        2, 99, config, ceiling=alms_position_ceiling(taken, two, config)) == config.max_position

    # ---- AND THE HOLDER KEEPS IT rather than being pushed off by their own movement.
    assert alms_position_ceiling(taken, one, config) == config.first_place_position, (
        "the holder is offered row %d, so their own movement would push them off the space "
        "they are standing on" % alms_position_ceiling(taken, one, config))
    assert move_alms_position(
        config.first_place_position, 1, config,
        ceiling=alms_position_ceiling(taken, one, config)) == config.first_place_position


def test_without_a_ceiling_nothing_can_be_moved_onto_the_space() -> None:
    """THE DEFAULT IS THE TRACK, which is why every existing caller is untouched by this change.

    clamp_alms_position and move_alms_position are used in places that have one player's state
    and no view of the table. Those places cannot answer "is the space free", so the answer they
    get is the conservative one: the track. A default that reached the space would have put discs
    on it from code that never considered it.

    Falsify: default the ceiling to the space; ignore the ceiling when it is given.
    """
    _state, config = _loaded()
    assert move_alms_position(5, 9, config) == config.max_position, (
        "with no ceiling given, movement reached row %d" % move_alms_position(5, 9, config))
    assert clamp_alms_position(99, config) == config.max_position, (
        "with no ceiling given, clamping reached row %d" % clamp_alms_position(99, config))
    assert clamp_alms_position(99, config, ceiling=config.first_place_position) == (
        config.first_place_position)
    assert clamp_alms_position(-4, config, ceiling=config.first_place_position) == 0


def test_reaching_first_place_settles_the_season_rather_than_winning_a_comparison() -> None:
    """THE SECOND RULE, AND THE ONE THAT WOULD HAVE FAILED QUIETLY.

    Seat one stands on the space. Seat two stands on the track's last row AND has more piety --
    which is the arrangement that tells a correct resolution from the plausible wrong one: clamp
    seat one's position down onto the last row, as every comparison in this module does, and the
    two are level on position, and seat two wins on piety. Nothing would have reported an error;
    the wrong player would simply have taken the season.

    AND THE EVENT SAYS WHICH IT WAS. `tie_break` names how the leader was decided, and reaching
    the space is one of its values rather than a tie that was broken -- and the position it
    reports is the space, not the row it would have clamped to.

    Falsify: compare clamped positions; break the tie on piety; report the clamped position;
    call it highest_alms_position.
    """
    state, config = _loaded()
    one, two = PlayerId(0), PlayerId(1)
    arranged = _at(
        state,
        s0=(config.first_place_position, 1),
        s1=(config.max_position, 9),
    )
    assert arranged.player_state(two).piety > arranged.player_state(one).piety, (
        "the sample no longer gives the loser more piety, so a piety tie-break would pass")

    result = resolve_alms_season_end(arranged, config, actor=one, round_number=5)
    assert result.winner == one, (
        "seat %d took the season from the player standing on 1st" % int(result.winner))

    ended = dict(
        next(e for e in result.events if e.event_type is EventType.ALMS_SEASON_END).details)
    assert ended["tie_break"] == "reached_first_place", (
        "the season was decided by %r" % ended["tie_break"])
    assert ended["winning_alms_position"] == config.first_place_position, (
        "the winning position is reported as %r, which is the row it would have clamped to"
        % ended["winning_alms_position"])

    # ---- AND THE SPACE IS EMPTY AGAIN AFTERWARDS, because every position resets to 0.
    assert alms_first_place_holder(result.state, config) is None
    assert all(result.state.player_state(PlayerId(seat)).alms_position == 0
               for seat in range(result.state.player_count))


def test_the_space_still_decides_it_when_the_holder_is_behind_on_everything_else() -> None:
    """SAID AGAIN FROM THE OTHER SIDE, because "highest position wins" is the rule this replaces
    and a resolution that kept it would pass the test above by accident if the holder happened to
    be first in turn order too. Here the holder is the LAST seat, with the least piety.

    Falsify: fall through to turn order; prefer the start player; prefer seat zero.
    """
    state, config = _loaded()
    last = PlayerId(state.player_count - 1)
    assert int(last) != 0, "this scenario has one seat, so the claim below is empty"

    arranged = state
    for seat in range(state.player_count):
        player = PlayerId(seat)
        arranged = arranged.with_player_state(
            player,
            replace(
                arranged.player_state(player),
                alms_position=(config.first_place_position if player == last
                               else config.max_position),
                piety=(0 if player == last else 9),
            ),
        )

    result = resolve_alms_season_end(arranged, config, actor=PlayerId(0), round_number=5)
    assert result.winner == last, (
        "the last seat stands on 1st and seat %d took the season" % int(result.winner))


def test_two_discs_on_the_space_is_a_broken_invariant_and_not_a_tie() -> None:
    """ONE DISC FITS. Two players on it is not a close finish to be resolved -- it is a state
    that the capacity rule should have made unreachable, and resolving it would hide the bug that
    produced it. So it is raised, named, and loud.

    Falsify: pick the first of them; pick on piety; return None and fall through to the track.
    """
    state, config = _loaded()
    both = _at(state, s0=config.first_place_position, s1=config.first_place_position)

    with pytest.raises(ValueError, match="one disc"):
        alms_first_place_holder(both, config)
    with pytest.raises(ValueError, match="one disc"):
        resolve_alms_season_end(both, config, actor=PlayerId(0), round_number=5)


def test_the_row_six_reward_still_fires_on_the_way_through_to_the_space() -> None:
    """THE TRACK'S LAST REWARD IS CROSSED, NOT SKIPPED. Rows 2, 4 and 6 give something when
    passed, and a disc going from 3 to the space passes 6 on the way. A ceiling that moved the
    rules for the last row would quietly cost a player their reward.

    Falsify: treat the space as a threshold row; stop counting crossings at max_position; count
    the space itself as a crossing.
    """
    _state, config = _loaded()
    crossed = crossed_alms_thresholds(3, config.first_place_position, config)
    assert 6 in crossed, (
        "a disc moving from row 3 to 1st did not cross row 6: %s" % (crossed,))
    assert config.first_place_position not in crossed, (
        "the space is being treated as a threshold row, and it gives nothing")


def test_the_player_facing_log_calls_it_1st_and_not_row_seven() -> None:
    """WHAT THE SPACE IS CALLED IS THE WHOLE OF WHAT IT MEANS, and "row 7" says none of it.

    format_event_for_players is handed the config, so it asks configs/alms.json which row the
    space is rather than being told by the event. The first attempt put a flag on the event,
    which was a second owner of a fact the config already states.

    Falsify: print the number; compare the row to a literal 7; name the space in the wording for
    every arrival.
    """
    from pilgrim.model.events import GameEvent, make_event_details

    config = load_scenario(SCENARIO).config
    arrived = GameEvent(
        event_type=EventType.ALMS_PROGRESS,
        actor=PlayerId(0),
        action_id="test",
        details=make_event_details(old_row=3, new_row=config.alms.first_place_position),
    )
    on_track = GameEvent(
        event_type=EventType.ALMS_PROGRESS,
        actor=PlayerId(0),
        action_id="test",
        details=make_event_details(old_row=3, new_row=config.alms.max_position),
    )
    assert format_event_for_players(arrived, config).endswith("from row 3 to 1st."), (
        "arriving on the space reads %r" % format_event_for_players(arrived, config))
    assert format_event_for_players(on_track, config).endswith("from row 3 to row 6."), (
        "the track's last row reads %r" % format_event_for_players(on_track, config))
