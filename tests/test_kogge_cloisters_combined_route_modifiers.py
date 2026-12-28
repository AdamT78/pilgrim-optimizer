from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest

from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import FullTurnAction, action_summary
from pilgrim.model.enums import EventType, PlayerId, TurnResolutionType
from pilgrim.rules import transition as transition_module
from pilgrim.rules.sow_routes import (
    cloisters_actual_placements_after_omission,
    combined_kogge_cloisters_route_variants,
    is_legal_route_with_kogge_and_cloisters_skip,
    kogge_cloisters_candidate_placements,
    route_requires_kogge,
    valid_cloisters_omissions,
)
from pilgrim.rules.transition import (
    TransitionValidationError,
    apply_action,
    legal_actions,
    turn_steps,
)

SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"
EXPECTED_MOVED_ACTION_DELTAS = {
    # EVERY DELTA HERE CAME DOWN WHEN THE SOW KEPT ONE SPELLING PER SET OF PLACEMENTS, and only
    # the five that carry a Cloisters omission moved: 57 to 50 twice, 58 to 51 twice, and 319 to
    # 214. The gap narrows because the combined mode was the heavier spelling-maker of the two
    # representations, so it loses more offers than the current one does.
    "kogge_cloisters_hire_both_market_001.json": 50,
    "kogge_cloisters_hire_both_opponent_001.json": 50,
    "kogge_cloisters_hire_kogge_own_cloisters_001.json": 51,
    # 319 while every order of a kept route was offered, and 214 now. It was 319 since the no-op
    # arrangement was withdrawn, and the one THAT cost came off the LEGACY side alone: measured,
    # legacy 395 -> 394 while current stayed at 75, because the combined mode offers a route
    # spelling this one does not and that spelling carried the out-and-back.
    "kogge_cloisters_insufficient_for_two_hires_001.json": 214,
    "kogge_cloisters_own_kogge_hire_cloisters_001.json": 51,
    "movement_2p.json": 44,
    "kogge_and_cloisters_2p.json": 140,
    "kogge_cloisters_own_own_skip_city_001.json": 39,
    "kogge_cloisters_own_own_skip_duty_001.json": 39,
}
# Pulpit's six opening step positions (the new hand-play position included) are intentionally out
# of this Kogge+Cloisters action-only comparison, leaving 286 step-free positions.
MIN_ROUTE_STEP_FREE_POSITIONS = 286


def _events_of_type(events, event_type: EventType):
    return [event for event in events if event.event_type is event_type]


def _combined_actions(path: str):
    scenario = load_scenario(path)
    actions = legal_actions(scenario.state, scenario.config)
    combined = [
        action
        for action in actions
        if action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id == "cloisters"
    ]
    return scenario, actions, combined


def _first_action(actions, predicate):
    return next(action for action in actions if predicate(action))


def _combined_candidate_walk_for_action(action, board) -> tuple[int, ...]:
    """The unique candidate walk (before Cloisters omission) represented by this combined action."""
    assert action.sow_route_omitted_location is not None
    matches: set[tuple[int, ...]] = set()
    for candidate_route in kogge_cloisters_candidate_placements(
        origin=action.origin,
        picked_up=len(action.route),
        board=board,
    ):
        for omitted_index, candidate_location in valid_cloisters_omissions(
            origin=action.origin,
            candidate_placements=candidate_route,
            board=board,
        ):
            if candidate_location != action.sow_route_omitted_location:
                continue
            if (
                cloisters_actual_placements_after_omission(
                    candidate_route,
                    omitted_index=omitted_index,
                )
                == tuple(action.route)
            ):
                matches.add(candidate_route)
    assert len(matches) == 1, (
        "combined action should map to one candidate walk "
        f"(origin={action.origin}, route={action.route}, omitted={action.sow_route_omitted_location})"
    )
    return next(iter(matches))


def _legacy_combined_kogge_cloisters_route_options_without_kogge_requirement(
    state,
    config,
    *,
    origin: int,
    picked_up: int,
):
    if picked_up <= 0:
        return ()
    kogge_source = transition_module.building_ability_source(
        state,
        config,
        acting_player=state.active_player,
        building_key=transition_module._ROUTE_BUILDING_KOGGE,
    )
    if not kogge_source.usable or (
        kogge_source.source_type != "own_active" and not transition_module._is_hired_source(kogge_source)
    ):
        return ()

    cloisters_source = transition_module.building_ability_source(
        state,
        config,
        acting_player=state.active_player,
        building_key=transition_module._ROUTE_BUILDING_CLOISTERS,
    )
    if not cloisters_source.usable or (
        cloisters_source.source_type != "own_active"
        and not transition_module._is_hired_source(cloisters_source)
    ):
        return ()

    return tuple(
        transition_module._SowRouteOption(
            route=variant.route,
            state=state,
            building_id=transition_module._ROUTE_BUILDING_KOGGE,
            source=kogge_hire,
            secondary_building_id=transition_module._ROUTE_BUILDING_CLOISTERS,
            secondary_source=cloisters_hire,
            omitted_location=variant.omitted_location,
        )
        for kogge_hire in transition_module._hire_payment_source_variants(
            kogge_source, state.player_state(state.active_player)
        )
        for cloisters_hire in transition_module._hire_payment_source_variants(
            cloisters_source, state.player_state(state.active_player)
        )
        for variant in combined_kogge_cloisters_route_variants(
            origin=origin,
            picked_up=picked_up,
            board=config.board,
        )
    )


@contextmanager
def _legacy_combined_mode():
    original = transition_module._legal_combined_kogge_cloisters_route_options
    transition_module._legal_combined_kogge_cloisters_route_options = (
        _legacy_combined_kogge_cloisters_route_options_without_kogge_requirement
    )
    try:
        yield
    finally:
        transition_module._legal_combined_kogge_cloisters_route_options = original


def test_combined_helper_routes_include_kogge_augmented_city_spokes_and_are_deduped() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_own_own_skip_duty_001.json")
    board = scenario.config.board
    city = board.index_for_name("city")
    east = board.index_for_name("east")
    west = board.index_for_name("west")

    variants = combined_kogge_cloisters_route_variants(
        origin=city,
        picked_up=2,
        board=board,
    )

    assert variants
    first_steps = {variant.route[0] for variant in variants}
    assert east in first_steps
    assert west in first_steps
    assert len(variants) == len({(variant.route, variant.omitted_location) for variant in variants})


def test_combined_helper_allows_city_omission_when_city_is_in_candidate() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_own_own_skip_city_001.json")
    board = scenario.config.board
    city = board.index_for_name("city")

    variants = combined_kogge_cloisters_route_variants(
        origin=city,
        picked_up=2,
        board=board,
    )

    assert any(variant.omitted_location == city for variant in variants)


def test_non_city_origin_can_generate_kogge_cloisters_combined_variants() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_own_own_skip_duty_001.json")
    board = scenario.config.board
    north = board.index_for_name("north")
    city = board.index_for_name("city")

    variants = combined_kogge_cloisters_route_variants(
        origin=north,
        picked_up=2,
        board=board,
    )
    assert variants
    assert any(variant.route and variant.route[0] == city for variant in variants)


def test_combined_helper_validates_kogge_and_cloisters_legality() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_own_own_skip_duty_001.json")
    board = scenario.config.board
    city = board.index_for_name("city")
    east = board.index_for_name("east")
    south = board.index_for_name("south")
    south_east = board.index_for_name("south_east")

    assert is_legal_route_with_kogge_and_cloisters_skip(
        origin=city,
        route=(east, south),
        board=board,
        omitted_location=south_east,
    )
    assert not is_legal_route_with_kogge_and_cloisters_skip(
        origin=city,
        route=(east, south),
        board=board,
        omitted_location=999,
    )


def test_legal_generation_own_own_includes_combined_plus_single_modifiers() -> None:
    scenario, actions, combined_actions = _combined_actions(
        "scenarios/kogge_cloisters_own_own_skip_duty_001.json"
    )

    assert combined_actions
    assert all(action.origin == scenario.config.board.index_for_name("city") for action in combined_actions)
    assert any(
        action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id is None
        for action in actions
    )
    assert any(action.sow_route_building_id == "cloisters" for action in actions)
    assert any(action.sow_route_building_id is None for action in actions)


def test_kogge_and_cloisters_construct_skip_clerical_allocation_tithe_has_one_action() -> None:
    scenario = load_scenario("scenarios/playtest/kogge_and_cloisters_2p.json")
    board = scenario.config.board
    construct = board.index_for_name("south_east")
    build_roads = board.index_for_name("south")
    clerical = board.index_for_name("south_west")
    allocation = board.index_for_name("west")
    matching = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.origin == construct
        and tuple(action.route) == (build_roads, allocation)
        and action.sow_route_omitted_location == clerical
        and action.selected_duty == allocation
        and action.resolution is TurnResolutionType.TITHE
    ]

    assert len(matching) == 1
    action = matching[0]
    assert action.sow_route_building_id == "cloisters"
    assert action.sow_route_secondary_building_id is None
    assert action.sow_route_building_source == "own_active"


def test_combined_kogge_cloisters_actions_require_kogge_candidate_walk_across_corpus_and_playtests(
    corpus_actions, playtest_actions
) -> None:
    checked = 0
    offenders: list[tuple[str, tuple[int, ...], tuple[int, ...], int]] = []
    for scenario_path, scenario, actions in (*corpus_actions, *playtest_actions):
        board = scenario.config.board
        for action in actions:
            if not isinstance(action, FullTurnAction):
                continue
            if not (
                action.sow_route_building_id == "kogge"
                and action.sow_route_secondary_building_id == "cloisters"
            ):
                continue
            checked += 1
            candidate_walk = _combined_candidate_walk_for_action(action, board)
            if not route_requires_kogge(
                origin=action.origin,
                route=candidate_walk,
                board=board,
            ):
                offenders.append(
                    (
                        scenario_path.name,
                        tuple(action.route),
                        candidate_walk,
                        action.sow_route_omitted_location,
                    )
                )

    assert checked > 0
    assert not offenders, f"combined Kogge+Cloisters actions with non-Kogge walks: {offenders[:10]}"


@pytest.mark.corpus_pin
def test_only_known_scenarios_move_with_expected_action_deltas(corpus_actions, playtest_actions) -> None:
    all_actions = tuple(
        entry
        for entry in (*corpus_actions, *playtest_actions)
        if not any(
            step.building_id
            in {
                "kogge",
                "cloisters",
                "scriptorium",
                "customs_house",
                "bank",
                "wagon_yard",
                "pulpit",
            }
            for step in turn_steps(entry[1].state, entry[1].config)
        )
    )
    # Route hires are now action-carried, so their named openings deliberately join this comparison.
    # Keep the step-free population floor so unrelated committed modifiers remain visibly excluded.
    assert len(all_actions) >= MIN_ROUTE_STEP_FREE_POSITIONS

    current_counts: dict[str, int] = {}
    for scenario_path, _scenario, actions in all_actions:
        current_counts[scenario_path.name] = len(actions)

    with _legacy_combined_mode():
        legacy_counts: dict[str, int] = {}
        for scenario_path, scenario, _actions in all_actions:
            legacy_counts[scenario_path.name] = len(list(legal_actions(scenario.state, scenario.config)))

    moved = {
        name: legacy_counts[name] - current_counts[name]
        for name in current_counts
        if legacy_counts[name] != current_counts[name]
    }
    assert moved == EXPECTED_MOVED_ACTION_DELTAS
    # Chapter House adds 78 and the different-resource Bank fixture adds five actions to both
    # representations; neither moves a Kogge+Cloisters delta.
    #
    # AND BOTH SUMS MOVE WITH THE STEP-FREE CORPUS ITSELF, which is the fourth and quietest way
    # this repo pins the corpus: not a count of scenarios and not a list of their names, but a
    # total of their action counts. kogge_2p joined it and took the legacy sum from 8479 to
    # 8613 -- its own 134 legal actions, which is also what the hire manifest records for it and
    # what its two captures add up to, 54 plain plus 80 Kogge. The current sum moves by the same
    # 134 and not by some other number, because `moved` above is unchanged: a scenario whose
    # legacy and current counts differed would appear in it.
    #
    # AND BOTH SUMS CAME DOWN WHEN THE NO-OP ARRANGEMENT WAS WITHDRAWN: 8613 to 8583 and 7801 to
    # 7772. The current sum lost 29, which is exactly the number of out-and-back allocation offers
    # measured across the corpus; the legacy sum lost 30, the extra one being the combined-mode
    # route spelling that carried a thirtieth and is the one entry `moved` changed by above.
    #
    # AND BOTH ROSE BY 49 WHEN THE HIRE BECAME DECLINABLE, 8583 to 8632 and 7772 to 7821. The
    # Well, Quarry, Chapel and Mint add to an action rather than enabling it, so each is now
    # offered with its hire and without it; the corpus gains one plain turn per sow-route context
    # where one of the four is on the market. Both sums moved by the same 49 for the reason the
    # paragraph above gives: `moved` was unchanged, so no scenario's two representations differed.
    #
    # AND BOTH FELL WHEN THE SOW KEPT ONE SPELLING PER SET OF PLACEMENTS: 8632 to 7537 and 7821
    # to 6859. This is the one change here where the two sums move by DIFFERENT amounts, 1,095
    # against 962, and the two numbers check each other.
    #
    # THE CURRENT SIDE LOSES 962, which is every second spelling in the whole corpus -- the same
    # 962 the step 3 guard counts over scenarios/ and scenarios/playtest/ together. The step-free
    # population therefore holds all of them: a Cloisters sow needs no committed step, so no
    # position carrying one was excluded from this comparison.
    #
    # THE LEGACY SIDE LOSES 133 MORE, and `moved` above accounts for all of it: 7 + 7 + 7 + 7 +
    # 105 across the five deltas that changed. Those are the spellings the combined mode offers
    # and the current representation does not, so they were only ever on the legacy side to lose.
    #
    # AND BOTH ROSE BY 5 WHEN A FIXTURE JOINED THE CORPUS: 7537 to 7542 and 6859 to 6864.
    # `produce_wheat_hire_well_duty_cost_001` is the position where the duty's own silver leaves
    # nothing to hire the Well with; it offers five turns and no route building, so it adds the
    # same five to each side.
    #
    # AND BY FIVE AGAIN FOR `clerical_silversmith_engraver_and_mint_001`: 7542 to 7547 and 6864
    # to 6869. It is the position where both of Silversmith's sources pay at once, which is what
    # says the published total counts both.
    #
    # AND BY FIVE ONCE MORE WHEN THE MILL'S SEATS WERE GIVEN THE WHEAT THEY MUST HOLD: 7547 to
    # 7552 and 6869 to 6874. The waiver is about the spending and not the holding, so eight
    # fixtures that gave wheat they never had now carry it, and a seat holding more wheat has
    # more turns to be offered.
    #
    # AND BY SIX WHEN THE WAGON YARD LEFT EVERY HIRE WINDOW: 7552 to 7558 and 6874 to 6880. This
    # one rose for a reason worth reading twice, because a removal that ADDS turns looks wrong.
    # The population above is the positions that offer NO committed modifier step -- the filter a
    # few lines up names scriptorium, customs_house, bank, wagon_yard and pulpit -- so a position
    # whose only such step was the Wagon Yard's own hire was excluded from the comparison
    # entirely. That step is gone, so those positions join the population and bring their turns
    # with them: 308 positions now against 302, and the 21 still excluded are the ones offering
    # one of the other four. No position offers more turns than it did; six more positions are
    # being counted.
    #
    # AND BY FORTY-NINE WHEN THE FREE HIRE BECAME ANY LIVE BUILDING: 7558 to 7607 and 6880 to
    # 6929. A hire the Wagon Yard settles is offered beside the hires the player pays for rather
    # than in place of them, so a seat holding silver and an unspent Wagon Yard has both to
    # choose between where it used to have only the free one; and the free hire now reaches the
    # routes, the trades and the relocations, which the list of nine never named.
    #
    # AND BY FIFTY-THREE MORE WHEN THE SEVEN DUTY-ACTION HIRES JOINED IT: 7607 to 7660 and 6929
    # to 6982. The Well, the Quarry, the Mint, the Chapel, the Mill, the Infirmary and the
    # Chapter House are hired on the turn rather than before it, and that second shape had been
    # left out.
    #
    # AND FIFTEEN FEWER WHEN A PAID BANK HIRE BECAME A COMMITTED STEP: 7660 to 7645. Each of the
    # fifteen was an action that hired a Bank and spent its substitution in one breath; the hire
    # is one press earlier now and the turn stands behind it, so a count taken at the root no
    # longer sees it. Nothing a player can do was lost -- see the manifest, which records the
    # steps those turns moved behind. 7645 to 7666 with the five positions written for the
    # Bank's silver, which bring their own turns.
    # 7666 to 7670 with the two Confession Box scenarios written for the round end's flat
    # price, which bring four turns of their own.
    # 7670 to 7685 with the three Ordination scenarios for the Bank-before-Mill order.
    #
    # AND TWENTY MORE FOR THE ROW-FOUR QUESTION: 7688 to 7708, which is the three row-four scenarios (6 + 6 + 8 turns): a stocked Abbey, an empty one, and rows 4 and 6 in one move. No existing turn
    # changed -- the question is a committed STEP and End Turn being withheld over it is not a
    # turn either, so nothing a count at the root can see moved.
    #
    # AND THREE BEFORE THEM FOR THE OBLATE: 7685 to 7688, which is the arithmetic of the acolyte
    # shortage rule and nothing else. Four committed positions have a seat to move with nobody in
    # the City or on a Duty; one of those four is already game over and still offers nothing; the
    # other three now offer the Oblate, where before the engine offered them NOTHING AT ALL and a
    # count of turns saw an empty tuple. So the corpus gained no legal turn it did not have -- it
    # gained three turns the rules always had and the engine could not say. The three are
    # scoring_resources_001, scoring_donated_buildings_001 and
    # scriptorium_no_occupied_duty_no_modifier_001; each is a seat whose abbey and village are
    # empty too, so all three are the skipped-turn outcome.
    # AND FOUR FEWER WHEN THE SCRIPTORIUM AND THE CUSTOMS HOUSE BECAME PASSIVE: the four
    # declined twins left the corpus, each the same turn as the one beside it with one
    # effective acolyte or one Taxation majority missing.
    # 7704 TO 7698 WHEN THE CUSTOMS HOUSE FINISHED BECOMING PASSIVE: the six Taxation turns
    # without the majority, three in each of the two Customs House positions. The legacy
    # reading counts turns and those six are not turns any more.
    # 7698 TO 7695 WHEN THE TURNS WERE ENUMERATED ONCE. The Scriptorium had the Customs House's
    # leak and nobody had seen it: `scriptorium_taxation_majority_other_tiles_001` offered its
    # three Taxation turns without the extra acolyte beside the nine with it. A passive building
    # is counted before the turns are made now, so the weaker turn is never made.
    assert sum(legacy_counts.values()) == 7695, (
        "the corpus offers a different number of turns under the legacy reading: %d against 7695"
        % sum(legacy_counts.values())
    )
    # 6988 to 6992 with the same two scenarios, and by the same four turns: what they pin is a
    # price the round end charges, which no reading of a turn's offers can tell apart.
    # 6992 to 7007 with the three Ordination scenarios for the Bank-before-Mill order.
    # 7007 to 7010 for the Oblate, by the same three positions and the same arithmetic the legacy
    # count above records: three seats that could not sow and were offered nothing now have the
    # turn the rules always gave them.
    # 7010 to 7030 for the row-four question, by the three scenarios written for it.
    # AND FOUR FEWER WITH THE TWO PASSIVE BUILDINGS, for the reason given above.
    # 7026 TO 7020 FOR THE SAME SIX, under the reading the engine actually uses: the Taxation
    # turns the Customs House carries, which were on offer twice until it finished becoming
    # passive. Both readings move by six because neither has anything to say about which
    # building carried a duty.
    # AND 7020 TO 7017 FOR THE SCRIPTORIUM'S THREE, the same three under the other reading.
    assert sum(current_counts.values()) == 7017, (
        "the corpus offers a different number of turns: %d against 7017"
        % sum(current_counts.values())
    )


def test_kogge_and_cloisters_playtest_keeps_spoke_using_kogge_route_counts() -> None:
    scenario = load_scenario("scenarios/playtest/kogge_and_cloisters_2p.json")
    board = scenario.config.board
    actions = list(legal_actions(scenario.state, scenario.config))
    kogge_only = [
        action
        for action in actions
        if action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id is None
    ]
    combined = [
        action
        for action in actions
        if action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id == "cloisters"
    ]

    # KOGGE ALONE IS UNTOUCHED BY THE ONE-SPELLING CHANGE AND THE COMBINED SOWS ARE NOT, 769 to
    # 506. A Kogge-only sow here has one order per set of placements already -- the City spokes it
    # opens make a second order possible on this board but not reachable from this position's
    # origins, which is why the corpus shows no Kogge-only second spelling at all. The combined
    # sows walk one placement further and give one up, and that is where the orders multiply.
    assert len(kogge_only) == 80
    assert len(combined) == 506
    assert all(
        route_requires_kogge(
            origin=action.origin,
            route=_combined_candidate_walk_for_action(action, board),
            board=board,
        )
        for action in combined
    )


def test_combined_summary_own_active_shows_parallel_modifier_wording() -> None:
    scenario, _actions, combined_actions = _combined_actions(
        "scenarios/kogge_cloisters_own_own_skip_duty_001.json"
    )
    board = scenario.config.board
    north_west = board.index_for_name("north_west")
    north = board.index_for_name("north")
    action = _first_action(
        combined_actions,
        lambda candidate: (
            candidate.sow_route_omitted_location == north_west
            and candidate.selected_duty == north
            and candidate.resolution is TurnResolutionType.PRODUCE_STONE
        ),
    )

    summary = action_summary(action, scenario.config)
    assert (
        summary
        == "Turn: sow city -> west -> north | use building: kogge | use building: cloisters to skip north_west | selected duty: north (produce) | action: produce_stone"
    )


def test_combined_summary_carries_both_route_hires_with_their_route_modifier_wording() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_hire_both_market_001.json")
    combined_actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id == "cloisters"
    ]
    board = scenario.config.board
    city = board.index_for_name("city")
    west = board.index_for_name("west")
    action = _first_action(
        combined_actions,
        lambda candidate: (
            candidate.sow_route_building_source == "market"
            and candidate.sow_route_secondary_building_source == "market"
            and candidate.sow_route_omitted_location == city
            and candidate.selected_duty == west
            and candidate.resolution is TurnResolutionType.ALLOCATION
            and any(move.destination == "stone_mason" for move in candidate.allocation_moves)
        ),
    )

    summary = action_summary(action, scenario.config)
    assert summary.startswith("Turn: sow city -> ")
    assert " | use building: kogge | use building: cloisters to skip city | " in summary
    assert "selected duty: west (allocation) | action: allocation | moves: abbey -> stone_mason" in summary
    assert "hire building: kogge from market" in summary
    assert "hire building: cloisters from market" in summary


def test_apply_own_own_combined_skip_duty_orders_kogge_then_cloisters_bonus_before_sowing() -> None:
    scenario, _actions, combined_actions = _combined_actions(
        "scenarios/kogge_cloisters_own_own_skip_duty_001.json"
    )
    board = scenario.config.board
    south_east = board.index_for_name("south_east")
    south = board.index_for_name("south")
    action = _first_action(
        combined_actions,
        lambda candidate: (
            candidate.sow_route_building_source == "own_active"
            and candidate.sow_route_secondary_building_source == "own_active"
            and candidate.sow_route_omitted_location == south_east
            and candidate.selected_duty == south
            and candidate.resolution is TurnResolutionType.TITHE
        ),
    )
    result = apply_action(scenario.state, action, scenario.config)

    bonus_events = _events_of_type(result.events, EventType.BUILDING_BONUS)
    kogge_bonus = _first_action(bonus_events, lambda event: dict(event.details).get("building") == "kogge")
    cloisters_bonus = _first_action(
        bonus_events,
        lambda event: dict(event.details).get("building") == "cloisters",
    )
    sowing_event = _events_of_type(result.events, EventType.SOWING)[0]
    sowing_details = dict(sowing_event.details)

    assert _events_of_type(result.events, EventType.BUILDING_HIRED) == []
    assert sowing_details["skipped"] == south_east
    assert result.events.index(kogge_bonus) < result.events.index(cloisters_bonus)
    assert result.events.index(cloisters_bonus) < result.events.index(sowing_event)


def test_apply_own_own_combined_can_skip_city_when_candidate_contains_city() -> None:
    scenario, _actions, combined_actions = _combined_actions(
        "scenarios/kogge_cloisters_own_own_skip_city_001.json"
    )
    board = scenario.config.board
    city = board.index_for_name("city")
    north = board.index_for_name("north")
    action = _first_action(
        combined_actions,
        lambda candidate: (
            candidate.sow_route_omitted_location == city
            and candidate.selected_duty == north
            and candidate.resolution is TurnResolutionType.TITHE
        ),
    )
    result = apply_action(scenario.state, action, scenario.config)
    sowing_details = dict(_events_of_type(result.events, EventType.SOWING)[0].details)

    assert sowing_details["skipped"] == city


def test_hired_kogge_own_cloisters_combined_generates_and_pays_once() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_hire_kogge_own_cloisters_001.json")
    combined_actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id == "cloisters"
    ]
    south_east = scenario.config.board.index_for_name("south_east")
    south = scenario.config.board.index_for_name("south")
    action = _first_action(
        combined_actions,
        lambda candidate: (
            candidate.sow_route_building_source == "market"
            and candidate.sow_route_secondary_building_source == "own_active"
            and candidate.sow_route_omitted_location == south_east
            and candidate.selected_duty == south
            and candidate.resolution is TurnResolutionType.TITHE
        ),
    )
    result = apply_action(scenario.state, action, scenario.config)
    hired_event = _events_of_type(result.events, EventType.BUILDING_HIRED)[0]
    hired_details = dict(hired_event.details)

    assert hired_details["building_id"] == "kogge"
    assert hired_details["source"] == "market"
    # The hires spend the wheat and the tithe on south hands one back: south carries a wheat
    # counter, and these route-modifier turns all resolve as tithes.
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 1


def test_own_kogge_hired_cloisters_combined_generates_and_pays_once() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_own_kogge_hire_cloisters_001.json")
    combined_actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id == "cloisters"
    ]
    south_east = scenario.config.board.index_for_name("south_east")
    south = scenario.config.board.index_for_name("south")
    action = _first_action(
        combined_actions,
        lambda candidate: (
            candidate.sow_route_building_source == "own_active"
            and candidate.sow_route_secondary_building_source == "market"
            and candidate.sow_route_omitted_location == south_east
            and candidate.selected_duty == south
            and candidate.resolution is TurnResolutionType.TITHE
        ),
    )
    result = apply_action(scenario.state, action, scenario.config)
    hired_event = _events_of_type(result.events, EventType.BUILDING_HIRED)[0]
    hired_details = dict(hired_event.details)

    assert hired_details["building_id"] == "cloisters"
    assert hired_details["source"] == "market"
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 1


def test_hired_both_market_combined_emits_two_hires_before_bonuses_and_sowing() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_hire_both_market_001.json")
    combined_actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id == "cloisters"
    ]
    south_east = scenario.config.board.index_for_name("south_east")
    south = scenario.config.board.index_for_name("south")
    action = _first_action(
        combined_actions,
        lambda candidate: (
            candidate.sow_route_building_source == "market"
            and candidate.sow_route_secondary_building_source == "market"
            and candidate.sow_route_omitted_location == south_east
            and candidate.selected_duty == south
            and candidate.resolution is TurnResolutionType.TITHE
        ),
    )
    result = apply_action(scenario.state, action, scenario.config)

    hired_events = _events_of_type(result.events, EventType.BUILDING_HIRED)
    bonus_events = _events_of_type(result.events, EventType.BUILDING_BONUS)
    sowing_event = _events_of_type(result.events, EventType.SOWING)[0]
    kogge_bonus = _first_action(bonus_events, lambda event: dict(event.details).get("building") == "kogge")
    cloisters_bonus = _first_action(
        bonus_events,
        lambda event: dict(event.details).get("building") == "cloisters",
    )

    assert len(hired_events) == 2
    assert {dict(event.details)["building_id"] for event in hired_events} == {"kogge", "cloisters"}
    assert all(result.events.index(event) < result.events.index(kogge_bonus) for event in hired_events)
    assert result.events.index(kogge_bonus) < result.events.index(cloisters_bonus)
    assert result.events.index(cloisters_bonus) < result.events.index(sowing_event)
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 1


def test_hired_both_opponent_combined_pays_owner_twice() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_hire_both_opponent_001.json")
    combined_actions = [
        action
        for action in legal_actions(scenario.state, scenario.config)
        if action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id == "cloisters"
    ]
    south_east = scenario.config.board.index_for_name("south_east")
    south = scenario.config.board.index_for_name("south")
    action = _first_action(
        combined_actions,
        lambda candidate: (
            candidate.sow_route_building_source == "player_two"
            and candidate.sow_route_secondary_building_source == "player_two"
            and candidate.sow_route_omitted_location == south_east
            and candidate.selected_duty == south
            and candidate.resolution is TurnResolutionType.TITHE
        ),
    )
    result = apply_action(scenario.state, action, scenario.config)
    hired_events = _events_of_type(result.events, EventType.BUILDING_HIRED)

    assert len(hired_events) == 2
    assert all(dict(event.details)["payee"] == "player_two" for event in hired_events)
    assert result.state.player_state(PlayerId.PLAYER_ONE).resources.wheat == 1
    assert result.state.player_state(PlayerId.PLAYER_TWO).resources.wheat == 2


def test_insufficient_resources_blocks_two_hire_combined_but_single_hire_variants_remain() -> None:
    scenario = load_scenario("scenarios/kogge_cloisters_insufficient_for_two_hires_001.json")
    actions = legal_actions(scenario.state, scenario.config)
    combined_actions = [
        action
        for action in actions
        if action.sow_route_building_id == "kogge"
        and action.sow_route_secondary_building_id == "cloisters"
    ]

    assert combined_actions == []
    assert not any(step.building_id in {"kogge", "cloisters"} for step in turn_steps(scenario.state, scenario.config))
    assert any(
        action.sow_route_building_id == "kogge"
        and action.sow_route_building_source == "market"
        and action.sow_route_secondary_building_id is None
        for action in actions
    )


def test_merchant_none_blocks_hired_combined_and_hired_single_variants() -> None:
    _scenario, actions, combined_actions = _combined_actions(
        "scenarios/kogge_cloisters_merchant_none_blocks_hired_combo_001.json"
    )

    assert combined_actions == []
    assert not any(action.sow_route_building_id == "kogge" for action in actions)
    assert not any(action.sow_route_building_id == "cloisters" for action in actions)
    assert any(action.sow_route_building_id is None for action in actions)


def test_apply_rejects_combined_selected_duty_equal_to_omitted_without_remaining_placement() -> None:
    scenario, _actions, combined_actions = _combined_actions(
        "scenarios/kogge_cloisters_own_own_skip_duty_001.json"
    )
    south_east = scenario.config.board.index_for_name("south_east")
    action = _first_action(
        combined_actions,
        lambda candidate: (
            candidate.sow_route_omitted_location == south_east
            and candidate.selected_duty != south_east
        ),
    )
    invalid_action = replace(action, selected_duty=south_east)

    with pytest.raises(TransitionValidationError, match="Selected duty must contain"):
        apply_action(scenario.state, invalid_action, scenario.config)
