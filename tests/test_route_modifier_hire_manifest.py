from __future__ import annotations

import json

import pytest

from tools.audits import route_modifier_hire_manifest as manifest


def test_manifest_matches_the_committed_scope_snapshot() -> None:
    assert manifest.output_path().read_text(encoding="utf-8") == manifest.generate_manifest()


def test_manifest_covers_the_full_corpus_and_reviewed_initial_hire_boundary() -> None:
    rows = manifest.collect_capture_snapshot_rows()
    target_rows = tuple(row for row in rows if row.offered_building_ids)

    # 344 to 346 with the two Confession Box scenarios for the round end's flat price.
    # 349 to 352 with the three row-four scenarios: a stocked Abbey, an empty one, and rows
    # 4 and 6 in one move. Each walks the manifest like any other scenario; none hires a route
    # modifier, so only the count moves.
    assert len(rows) == 352
    assert {row.scenario_path for row in target_rows} < set(manifest.SCOPED_SCENARIO_PATHS)
    # 14, TWO FEWER SINCE THE WAGON YARD LEFT EVERY HIRE WINDOW. Two of the sixteen were its own
    # hire offered from a market and from an opponent; paying for the building whose effect is not
    # paying was a move nobody should make, so it is not offered. See NOT_HIRED_AT_ALL.
    #
    # AND BACK TO 16 WHEN THE FREE HIRE BECAME ANY LIVE BUILDING: the two positions written for
    # that change each put target buildings on the market, so each is a row here.
    #
    # AND 19 WHEN A PAID BANK HIRE BECAME A COMMITTED STEP. Three positions hold a Bank on a
    # market and offered no target hire step at all while the only way to reach that Bank was an
    # action that hired it and spent it in one breath. The step is the row.
    #
    # AND 22 WITH THE THREE POSITIONS WRITTEN FOR THE BANK'S SILVER that put a target building
    # on a market: a Scriptorium and a Customs House to be hired with it, and a rival's Bank to
    # be hired before them.
    assert len(target_rows) == 22
    assert not {
        building_id
        for row in target_rows
        for building_id in row.offered_building_ids
    } & set(manifest.ROUTE_HIRE_BUILDING_IDS)
    assert target_rows[-1].scenario_path == (
        "scenarios/wagon_yard_hire_opponent_free_hire_market_scriptorium_001.json")
    # NAMED RATHER THAN INDEXED, because the rows are in path order and the positions written
    # for the Bank's silver sort ahead of this one.
    construct = next(
        row
        for row in target_rows
        if row.scenario_path == "scenarios/bank_hire_market_construct_substitution_001.json"
    )
    # 43, two more than before: this scenario has a Well and a Quarry on the market, so Produce
    # Wheat and Produce Stone are each offered declined as well as hired.
    #
    # AND 31 ONCE THE BANK'S OWN HIRE LEFT THE ROOT: twelve of those forty-three were Constructs
    # this seat can only afford with the substitution, and they stand behind the Bank's step now.
    assert construct.legal_actions_count == 31
    # AND FOUR STEPS WHERE THERE WERE FIVE, for the same reason: the fifth was the Wagon Yard's
    # own hire standing in this position's market. Back to five with the Bank's.
    assert construct.turn_steps_count == 5


def test_manifest_walk_records_only_the_reviewed_later_target_hire_window() -> None:
    payload = json.loads(manifest.output_path().read_text(encoding="utf-8"))
    rows = payload["scenarios"]

    # 344 to 346 with the two Confession Box scenarios for the round end's flat price.
    assert len(rows) == 352
    assert any(row["reachable_committed_step_scan"]["states_examined"] > 1 for row in rows)
    observed = {
        row["scenario"]: row["reachable_committed_step_scan"]["additional_target_hire_windows"]
        for row in rows
        if row["reachable_committed_step_scan"]["additional_target_hire_windows"]
    }
    # ---- AND THERE IS NO LATER WINDOW LEFT TO RECORD.
    #
    # IT HELD EXACTLY ONE AND THE WAGON YARD WAS IT. The record said that in
    # `bank_hire_market_construct_substitution_001` a Bank hire step appears only AFTER the Wagon
    # Yard's own hire step is taken -- a second hire window reachable through a committed step,
    # which is the thing this manifest was written to find. The Wagon Yard cannot be hired any
    # more, so that walk has nothing to walk through and the set is empty.
    #
    # EMPTY IS STILL AN ANSWER AND IS ASSERTED AS ONE. The scan runs over all 344 scenarios and
    # examines more than one state in some of them -- the line above says so -- so this is "the
    # scan looked and found none", not "the scan stopped running".
    assert observed == {}


def test_manifest_records_capture_coverage_and_limitations() -> None:
    payload = json.loads(manifest.output_path().read_text(encoding="utf-8"))
    movement = next(
        row
        for row in payload["scenarios"]
        if row["scenario"] == "scenarios/playtest/movement_2p.json"
    )

    assert payload["corpus_scenario_count"] == 352
    assert payload["capture_scenario_counts"] == {"legal_actions": 352, "turn_steps": 352}
    assert movement["capture_files"] == {
        "legal_actions": "movement_2p.txt",
        "turn_steps": "movement_2p.txt",
    }
    assert any("initial position only" in limitation for limitation in payload["limitations"])
    assert any("exact changed IDs" in limitation for limitation in payload["limitations"])


@pytest.mark.parametrize("capture", manifest.CAPTURE_NAMES)
def test_capture_file_change_helper_accepts_exact_manifest_set(capture: str) -> None:
    manifest.assert_capture_file_changes_match_manifest(
        manifest.expected_capture_files()[capture],
        capture=capture,
    )


def test_capture_file_change_helper_rejects_a_file_outside_manifest() -> None:
    changed = set(manifest.expected_capture_files()[manifest.LEGAL_ACTIONS_CAPTURE])
    changed.add("produce_wheat_001.txt")

    with pytest.raises(AssertionError, match="Unexpected changed files: produce_wheat_001.txt"):
        manifest.assert_capture_file_changes_match_manifest(
            changed,
            capture=manifest.LEGAL_ACTIONS_CAPTURE,
        )


def test_capture_file_change_helper_rejects_a_missing_manifest_file() -> None:
    changed = set(manifest.expected_capture_files()[manifest.TURN_STEPS_CAPTURE])
    changed.remove("bank_hire_market_ordination_001.txt")

    with pytest.raises(
        AssertionError,
        match="Expected files without a change: bank_hire_market_ordination_001.txt",
    ):
        manifest.assert_capture_file_changes_match_manifest(
            changed,
            capture=manifest.TURN_STEPS_CAPTURE,
        )


@pytest.mark.parametrize(
    ("capture", "expected_count"),
    (
        (manifest.LEGAL_ACTIONS_CAPTURE, 13),
        (manifest.TURN_STEPS_CAPTURE, 13),
    ),
)
def test_route_hire_capture_subset_is_exactly_the_reviewed_kogge_cloisters_boundary(
    capture: str, expected_count: int
) -> None:
    changed = manifest.expected_capture_files(manifest.ROUTE_HIRE_STEP_GROUP)[capture]

    assert len(changed) == expected_count
    assert manifest.manifest_expected_capture_files(
        capture, group=manifest.ROUTE_HIRE_STEP_GROUP
    ) == changed
    manifest.assert_capture_file_changes_match_manifest(
        changed,
        capture=capture,
        group=manifest.ROUTE_HIRE_STEP_GROUP,
    )


def test_route_hire_capture_subset_rejects_a_sow_carried_file_outside_its_boundary() -> None:
    changed = set(manifest.expected_capture_files(manifest.ROUTE_HIRE_STEP_GROUP)[
        manifest.LEGAL_ACTIONS_CAPTURE
    ])
    changed.add("allocation_hire_infirmary_market_001.txt")

    with pytest.raises(AssertionError, match="Unexpected changed files"):
        manifest.assert_capture_file_changes_match_manifest(
            changed,
            capture=manifest.LEGAL_ACTIONS_CAPTURE,
            group=manifest.ROUTE_HIRE_STEP_GROUP,
        )


def test_sow_carried_hire_group_matches_the_reviewed_initial_action_boundary() -> None:
    rows = manifest.collect_sow_carried_hire_snapshot_rows()
    action_counts = {
        building_id: sum(
            option.action_count
            for row in rows
            for option in row.options
            if option.building_id == building_id
        )
        for building_id in manifest.SOW_CARRIED_HIRE_BUILDING_IDS
    }

    assert tuple(row.scenario_path for row in rows) == manifest.SOW_CARRIED_HIRE_SCENARIO_PATHS
    # AND THREE MORE WHEN THE FREE HIRE REACHED THE DUTY-ACTION HIRES: the positions
    # written for it each put one of these buildings on the market, so each is in this
    # group -- chapel 2 to 3, infirmary 148 to 149, mill 26 to 27.
    assert len(rows) == 23
    # 148 SINCE THE NO-OP ARRANGEMENT WAS WITHDRAWN: six of the Infirmary hires across these 22
    # scenarios bought the extra move and then moved nobody. Every other building here is
    # unchanged, because only allocation had an arrangement that could be empty.
    assert action_counts == {
        "infirmary": 149,
        "chapter_house": 2,
        "mill": 27,
        "well": 17,
        "chapel": 3,
        "mint": 1,
        "quarry": 1,
    }


def test_sow_carried_hire_group_records_candidate_index_and_player_labels() -> None:
    rows = manifest.collect_sow_carried_hire_snapshot_rows()
    infirmary = next(
        row
        for row in rows
        if row.scenario_path == "scenarios/allocation_hire_infirmary_market_001.json"
    )
    well = next(
        row for row in rows if row.scenario_path == "scenarios/building_hire_live_market_001.json"
    )

    assert infirmary.options[0].candidate_hire_step_indices == (4,)
    assert infirmary.options[0].hire_option_labels == (
        "Hire Infirmary from market",
    )
    assert well.options[0].candidate_hire_step_indices == (6,)
    assert well.options[0].hire_option_labels == ("Hire Well from market",)


def test_sow_carried_hire_group_records_every_frontier_and_its_complete_options() -> None:
    rows = manifest.collect_sow_carried_hire_snapshot_rows()
    infirmary = next(
        row
        for row in rows
        if row.scenario_path == "scenarios/allocation_hire_infirmary_market_001.json"
    )
    well = next(
        row for row in rows if row.scenario_path == "scenarios/building_hire_live_market_001.json"
    )
    deep = next(
        row
        for row in rows
        if row.scenario_path == "scenarios/deep_round_eighteen_seed_seven_two_player_001.json"
    )

    assert infirmary.hire_frontiers[0].hire_kind == "improving"
    assert infirmary.hire_frontiers[0].offers_opt_out
    assert infirmary.hire_frontiers[0].complete_option_labels == (
        "Don't hire",
        "Hire Infirmary from market",
    )
    # AND THE WELL IS IMPROVING NOW, WHICH IS WHAT IT ALWAYS WAS. This manifest's own words for
    # the two kinds are the distinction `duty_enhancements.py` draws: the Infirmary is "+1
    # effective Duty Value" and the Well is "+1 wheat", so neither enables anything. The Well
    # read as enabling only because the enumerator withheld the plain Produce Wheat while a Well
    # was on the market -- there was no turn without it, so the hire looked like the price of
    # the action. It now offers the same opt-out the Infirmary always did.
    assert well.hire_frontiers[0].hire_kind == "improving"
    assert well.hire_frontiers[0].offers_opt_out
    assert well.hire_frontiers[0].complete_option_labels == (
        "Don't hire",
        "Hire Well from market",
    )
    assert len(deep.hire_frontiers) == 7
    assert sum(frontier.hire_kind == "enabling" for frontier in deep.hire_frontiers) == 0
    assert sum(frontier.hire_kind == "improving" for frontier in deep.hire_frontiers) == 7


def test_every_sow_carried_hire_scenario_has_a_complete_turn_without_a_hire() -> None:
    rows = manifest.collect_sow_carried_hire_snapshot_rows()
    scenarios_without_a_non_hire_turn = [
        row.scenario_path for row in rows if row.complete_turn_without_hire_count == 0
    ]

    assert not scenarios_without_a_non_hire_turn, (
        "Sow-carried hire scenarios without a complete turn that hires nothing: "
        f"{scenarios_without_a_non_hire_turn}"
    )


@pytest.mark.corpus_pin
def test_sow_carried_hire_manifest_records_overlap_and_later_reachable_windows() -> None:
    payload = json.loads(manifest.output_path().read_text(encoding="utf-8"))
    group = payload["sow_carried_hire_group"]
    later = {
        row["scenario"]: row["first_later_hire_window"]
        for row in group["later_reachable_scenarios"]
    }
    deep = next(
        row for row in payload["scenarios"] if row["scenario"].startswith("scenarios/deep_")
    )

    assert group["current_initial_affected_scenario_count"] == 23
    assert group["current_initial_action_counts_by_building"] == {
        "chapel": 3,
        "chapter_house": 2,
        "infirmary": 149,          # the same six, read back from the committed manifest
        "mill": 27,
        "mint": 1,
        "quarry": 1,
        "well": 17,
    }
    # AND NOTHING IS ENABLING ANY MORE. All fifteen frontiers that read as enabling were the
    # four Duty Bonus buildings, which withheld the plain action while they were on the market;
    # every hire in this corpus can now be declined, which is what "improving" means here.
    assert group["current_initial_hire_frontier_counts_by_kind"] == {
        "enabling": 0,
        "improving": 29,
    }
    assert group["current_initial_scenario_counts_by_hire_kind"] == {
        "enabling": 0,
        "improving": 23,
    }
    # THE TWO KOGGE SCENARIOS LEFT THIS GROUP WHEN THE MILL STOPPED WAIVING THE HOLDING. Each of
    # those seats held a single wheat and the Merchant priced its hire in wheat, so paying for the
    # Mill left nothing to give; the Mill no longer lets a seat name wheat it does not hold, so no
    # sow-carried hire stands there any more. They fell out of the overlap and out of the later
    # windows together, which is why the union was still 47: the group lost two and the overlap
    # lost the same two.
    #
    # AND 47 TO 49 WHEN THE FREE HIRE BECAME ANY LIVE BUILDING, which is the two new positions
    # joining the target group; the overlap is untouched because neither carries a sow hire.
    assert set(group["overlap_with_target_hire_step_group"]) == {
        "scenarios/deep_round_eighteen_seed_seven_two_player_001.json",
    }
    # 52 TO 53 WITH THE BANK'S OWN COMMITTED STEP, which `bank_hire_market_ordination_
    # different_resource_001` now offers and did not before, and to 56 with the three positions
    # written for the Bank's silver that put a target building on a market.
    assert group["union_with_target_hire_step_group_scenario_count"] == 56
    assert set(later) == {
        "scenarios/bank_hire_market_construct_substitution_001.json",
        "scenarios/deep_round_eighteen_seed_seven_two_player_001.json",
        "scenarios/stone_yard_buy_then_construct_001.json",
    }
    assert later["scenarios/stone_yard_buy_then_construct_001.json"][
        "new_since_initial_building_ids"
    ] == ["well", "quarry"]
    assert deep["capture_file_groups"] == {
        "legal_actions": ["target_hire_steps", "sow_carried_hires"],
        "turn_steps": ["target_hire_steps", "sow_carried_hires"],
    }


@pytest.mark.parametrize(
    ("group", "capture", "expected_count"),
    (
        (manifest.SOW_CARRIED_HIRE_GROUP, manifest.LEGAL_ACTIONS_CAPTURE, 23),
        (manifest.SOW_CARRIED_HIRE_GROUP, manifest.TURN_STEPS_CAPTURE, 23),
        # 52 TO 53 WITH THE BANK'S OWN COMMITTED STEP, and to 56 with the three positions
        # written for the Bank's silver that put a target building on a market.
        (manifest.UNION_HIRE_GROUP, manifest.LEGAL_ACTIONS_CAPTURE, 56),
        (manifest.UNION_HIRE_GROUP, manifest.TURN_STEPS_CAPTURE, 56),
    ),
)
def test_capture_file_change_helper_accepts_each_sow_scope_group(
    group: str,
    capture: str,
    expected_count: int,
) -> None:
    changed = manifest.expected_capture_files(group)[capture]

    assert len(changed) == expected_count
    manifest.assert_capture_file_changes_match_manifest(changed, capture=capture, group=group)


def test_capture_file_change_helper_rejects_target_only_diff_for_the_union_group() -> None:
    target_only = manifest.expected_capture_files(manifest.TARGET_HIRE_STEP_GROUP)[
        manifest.LEGAL_ACTIONS_CAPTURE
    ]

    with pytest.raises(AssertionError, match="Expected files without a change"):
        manifest.assert_capture_file_changes_match_manifest(
            target_only,
            capture=manifest.LEGAL_ACTIONS_CAPTURE,
            group=manifest.UNION_HIRE_GROUP,
        )
