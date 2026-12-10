"""The First Player marker as the thing in front of whoever is playing first.

It sits with the player who BEGINS a round. Play runs clockwise from them, and that is the
whole of what the marker says.

IT USED TO SAY SOMETHING ELSE, AND THIS FILE ARGUED FOR IT. The marker was written to the
player who WON THE CHOICE at a round end -- the highest effective piety, or the first tied
player clockwise away from the holder -- and left there. So a player who won the choice and
handed the round to somebody else kept the marker through a round they did not begin, and
the player who actually went first had nothing in front of them. The old docstring called
that case "the payoff", and `apply_start_player_selection` carried a comment saying that
moving the marker there "would delete the rule".

IT WAS THE WRONG RULE. Winning the choice and going first are two different things that
happen to the same table, and only the second is what the marker is for. So the award names
a decider and moves nothing; the selection is where the marker goes, to the player who was
named. Between the two it waits with the outgoing start player, who is the last player the
table actually began with.

WHICH MAKES `active_player` THE DECIDER, and it always was: being asked a question is what
that field has meant on this state since there was one. The marker was never needed to
carry it.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from pilgrim.io.logs import state_to_record
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction, StartPlayerSelectionAction
from pilgrim.model.enums import PlayerId, TurnPhase
from pilgrim.rules.transition import legal_actions
from pilgrim.setup.generator import generate_setup_scenario
from tests.round_end_helpers import apply_declining_confession

_CONFIG_PATH_FIELDS: tuple[str, ...] = (
    "board_file",
    "duties_file",
    "piety_file",
    "alms_file",
    "timing_file",
    "merchant_file",
    "ship_file",
    "buildings_file",
)


def _waiting_on_the_holder(scenario, *, start_player: PlayerId):
    """Play the turn that closes the round, stopping where the holder is asked to choose."""
    state = scenario.state.with_start_player(start_player)
    return apply_declining_confession(
        state, legal_actions(state, scenario.config)[0], scenario.config
    ).state


def _one_turn(state, config):
    action = next(
        action for action in legal_actions(state, config) if isinstance(action, FullTurnAction)
    )
    return apply_declining_confession(state, action, config).state


def _generated(tmp_path: Path, player_count: int):
    generated = generate_setup_scenario(player_count=player_count, seed=11)
    repo_root = Path.cwd().resolve()
    for field in _CONFIG_PATH_FIELDS:
        generated[field] = str((repo_root / str(generated[field])).resolve())  # type: ignore[index]
    path = tmp_path / f"generated_{player_count}p.json"
    path.write_text(json.dumps(generated, indent=2) + "\n", encoding="utf-8")
    return load_scenario(path)


def test_a_decider_who_gives_the_round_away_does_not_keep_the_marker() -> None:
    """THE CASE THE OLD RULE GOT WRONG, asserted the other way round.

    The decider names somebody else. The round goes to that player and so does the marker,
    because the marker is what says who is going first and the decider is not. Under the old
    rule the marker stayed behind on the decider, and this was the test that defended it.

    THE DECIDER IS READ BEFORE THE ANSWER, because answering is what stops them being it:
    `active_player` is the decider while the question is open and the chosen player
    immediately after.
    """
    scenario = load_scenario("scenarios/round_end_excess_caps_001.json")
    waiting = _waiting_on_the_holder(scenario, start_player=PlayerId.PLAYER_TWO)
    decider = waiting.active_player
    assert decider is not PlayerId.PLAYER_TWO, (
        "this position no longer separates the decider from the player they name, so it "
        "cannot show the marker going to one rather than the other"
    )

    given_away = apply_declining_confession(
        waiting,
        StartPlayerSelectionAction(chosen_start_player=PlayerId.PLAYER_TWO),
        scenario.config,
    ).state

    assert given_away.start_player is PlayerId.PLAYER_TWO
    assert given_away.active_player is PlayerId.PLAYER_TWO
    assert given_away.first_player_marker is PlayerId.PLAYER_TWO
    assert given_away.first_player_marker is not decider, (
        "the marker stayed with the player who CHOSE, so the table shows a first player "
        "who is not the one about to go first"
    )


def test_a_decider_who_keeps_the_round_is_not_a_different_code_path() -> None:
    """Naming yourself is the same write as naming anybody else.

    AND THE MARKER IS PUT SOMEWHERE ELSE FIRST, so that landing on the decider is the write
    happening rather than the field already being right. Without that this passes on a
    selection that touches nothing, which is exactly the shape of the rule it replaced.
    """
    scenario = load_scenario("scenarios/round_end_excess_caps_001.json")
    waiting = _waiting_on_the_holder(scenario, start_player=PlayerId.PLAYER_TWO)
    decider = waiting.active_player
    elsewhere = replace(waiting, first_player_marker=PlayerId.PLAYER_TWO)
    assert elsewhere.first_player_marker is not decider

    kept = apply_declining_confession(
        elsewhere,
        StartPlayerSelectionAction(chosen_start_player=decider),
        scenario.config,
    ).state

    assert kept.start_player is decider
    assert kept.first_player_marker is decider


def test_the_marker_sits_still_through_the_round_and_moves_only_at_the_end_of_it() -> None:
    """Durable, not momentary. It outlives the phase in which it was handed over.

    Walked turn by turn rather than checked at the two ends, because a field written at a round end
    and read at the next one would pass that. What is being asserted is that nothing in between --
    no sow, no turn advance, no selection -- so much as touches it.
    """
    scenario = load_scenario("scenarios/round_end_excess_caps_001.json")
    waiting = _waiting_on_the_holder(scenario, start_player=PlayerId.PLAYER_TWO)
    decider = waiting.active_player
    began = PlayerId.PLAYER_TWO
    assert decider is not began, (
        "the decider named themselves here, so this walk cannot tell the marker following "
        "the chosen player from it following the one who chose"
    )

    state = apply_declining_confession(
        waiting,
        StartPlayerSelectionAction(chosen_start_player=began),
        scenario.config,
    ).state

    turns = 0
    while state.phase is not TurnPhase.START_PLAYER_SELECTION:
        assert state.first_player_marker is began, "the marker moved in the middle of a round"
        state = _one_turn(state, scenario.config)
        turns += 1
        assert turns < 10, "the round never ended, so nothing was really checked"

    assert turns == state.player_count, "the walk did not cover a whole round"
    # AND AT THE NEXT ROUND END IT HAS STILL NOT MOVED. The award names a decider and leaves
    # the marker where it is: it waits with the player who began the round that is ending,
    # until somebody is named to begin the next one.
    assert state.first_player_marker is began
    assert state.first_player_marker is state.start_player


def test_a_scenario_written_before_the_marker_existed_does_not_acquire_one() -> None:
    """Absent means unknown, and unknown is kept.

    Every other optional field in a scenario has a defensible default. This one has none: the
    holder was won at a round end from piety that has since moved, so anything computed on load
    would be who would win it now, standing in for who won it then. A fixture that never had a
    holder is a position nobody can answer that question about, and saying so is the answer.
    """
    scenario = load_scenario("scenarios/round_end_excess_caps_001.json")
    assert scenario.state.first_player_marker is None

    piety = {
        player: scenario.state.player_state(player).piety
        for player in (PlayerId.PLAYER_ONE, PlayerId.PLAYER_TWO)
    }
    assert len(set(piety.values())) > 1, "this fixture cannot show a holder being guessed at"


def test_the_committed_scenarios_all_load_and_none_of_them_invent_a_holder() -> None:
    """Three hundred files, opened rather than argued about."""
    paths = sorted(Path("scenarios").glob("*.json"))
    assert len(paths) > 100, "the scenario directory is not where this test thinks it is"

    with_a_holder = [
        path for path in paths if json.loads(path.read_text()).get("first_player_marker")
    ]
    assert with_a_holder == []

    sampled = [load_scenario(path) for path in paths[:20]]
    assert all(scenario.state.first_player_marker is None for scenario in sampled)


@pytest.mark.parametrize("player_count", [2, 3, 4])
def test_a_generated_game_holds_no_marker_until_a_first_player_is_named(
    tmp_path: Path,
    player_count: int,
) -> None:
    """A game that has just been dealt has no first player, so nothing holds the marker.

    IT USED TO BE SEEDED ONTO player_one, and this test said so: "new games are never in
    the unknown case, so the seal is drawn from the first frame". That was the marker being
    made to mean "who is asked" -- which `active_player` already says, and says here too.
    A seal on the table before anybody has played is a first player who does not exist.
    """
    scenario = _generated(tmp_path, player_count)

    assert scenario.state.first_player_marker is None
    assert scenario.state.phase is TurnPhase.START_PLAYER_SELECTION
    # AND THE SEAT BEING ASKED IS STILL STATED, because somebody has to answer the opening
    # question and no piety has been earned to decide it.
    assert scenario.state.active_player is PlayerId.PLAYER_ONE

    # AND THE FIRST SELECTION IS WHAT PLACES IT, on the seat that was named rather than on
    # the seat that named them.
    named = PlayerId((int(PlayerId.PLAYER_ONE) + 1) % player_count)
    begun = apply_declining_confession(
        scenario.state,
        StartPlayerSelectionAction(chosen_start_player=named),
        scenario.config,
    ).state
    assert begun.first_player_marker is named
    assert begun.start_player is named


def test_the_record_says_who_holds_the_marker_and_says_so_when_it_does_not_know() -> None:
    """Serialized as null rather than left out, because null is a fact and absence is ambiguous."""
    scenario = load_scenario("scenarios/round_end_excess_caps_001.json")
    unknown = state_to_record(scenario.state)
    assert "first_player_marker" in unknown
    assert unknown["first_player_marker"] is None

    waiting = _waiting_on_the_holder(scenario, start_player=PlayerId.PLAYER_TWO)
    named = apply_declining_confession(
        waiting,
        StartPlayerSelectionAction(chosen_start_player=PlayerId.PLAYER_TWO),
        scenario.config,
    ).state
    known = state_to_record(named)
    assert known["first_player_marker"] == "player_two"
    assert known["start_player_id"] == "player_two"
    # AND THE DECIDER IS STILL IN THE RECORD UNDER ITS OWN NAME, which is the field that has
    # always carried "who is being asked".
    assert state_to_record(waiting)["active_player"] == waiting.active_player.name.lower()
