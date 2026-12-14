from __future__ import annotations

import json

import pytest

from tools.audits import modifier_hire_change_audit as audit


def test_manifest_matches_the_committed_modifier_hire_measurement() -> None:
    assert audit.output_path().read_text(encoding="utf-8") == audit.generate_manifest()


@pytest.mark.corpus_pin
def test_manifest_records_the_reviewed_modifier_hire_scope() -> None:
    payload = json.loads(audit.output_path().read_text(encoding="utf-8"))
    buildings = {building["building_id"]: building for building in payload["buildings"]}
    capture_impact = payload["predicted_capture_impact_if_inline_hire_and_use_replaces_the_step"]
    actual = {
        "corpus_scenario_count": payload["corpus_scenario_count"],
        "capture_scenario_counts": payload["capture_scenario_counts"],
        "buildings": {
            building_id: {
                "standalone_step_scenarios": building["standalone_hire_step"]["scenario_count"],
                "after_commit": building["after_committing_totals"],
                "inline_hire_and_use_exists": building["inline_hire_and_use"]["exists"],
                "removal_safe": building["standalone_step_removal_safety"][
                    "safe_without_first_adding_inline_actions"
                ],
                "only_through_effect_actions": building["standalone_step_removal_safety"][
                    "only_through_step_effect_action_count"
                ],
                "frontiers": building["same_frontier_opt_out"],
            }
            for building_id, building in buildings.items()
        },
        "capture_impact": {
            "legal_actions": capture_impact["legal_actions"]["predicted_changed_file_count"],
            "turn_steps": capture_impact["turn_steps"]["predicted_changed_file_count"],
            "removed_steps": capture_impact["turn_steps"][
                "removed_standalone_activation_step_count"
            ],
        },
    }

    assert actual == {
        "corpus_scenario_count": 329,
        # AND `legal_actions` DOES NOT MOVE WITH THE OTHER TWO, which reads like a typo and is
        # not one. It counts the TOP-LEVEL corpus and not the playtest boards: scenarios/ holds
        # 318 files beside scenarios/playtest/'s 9, which is the 327 the other two count. So
        # adding a playtest board moves the corpus and the turn-steps capture and leaves this
        # one alone -- which is also how the two readings of 318 were told apart, since "318 of
        # 326 have a legal-actions capture" fits the old numbers just as well and predicts 319
        # here. It predicted wrongly.
        "capture_scenario_counts": {"legal_actions": 320, "turn_steps": 329},
        "buildings": {
            "bank": {
                "standalone_step_scenarios": 1,
                "after_commit": {
                    "full_turn_action_count": 4,
                    "uses_effect_count": 3,
                    "does_not_use_effect_count": 1,
                },
                "inline_hire_and_use_exists": True,
                "removal_safe": False,
                "only_through_effect_actions": 3,
                "frontiers": {
                    "classification": "improving",
                    "frontier_count": 1,
                    "opt_out_frontier_count": 1,
                    "no_opt_out_frontier_count": 0,
                    "declining_full_turn_action_count": 1,
                },
            },
            "scriptorium": {
                "standalone_step_scenarios": 5,
                "after_commit": {
                    "full_turn_action_count": 25,
                    "uses_effect_count": 10,
                    "does_not_use_effect_count": 15,
                },
                "inline_hire_and_use_exists": False,
                "removal_safe": False,
                "only_through_effect_actions": 10,
                "frontiers": {
                    "classification": "improving",
                    "frontier_count": 5,
                    "opt_out_frontier_count": 5,
                    "no_opt_out_frontier_count": 0,
                    "declining_full_turn_action_count": 15,
                },
            },
            "customs_house": {
                "standalone_step_scenarios": 8,
                "after_commit": {
                    # TWO MORE TURNS THAT DO NOT USE THE EFFECT, 141 to 143 and 105 to 107, and
                    # the 36 that do is unchanged. They are the Produce turns that decline a
                    # hire, which the enumerator withheld while the building was on the market.
                    "full_turn_action_count": 143,
                    "uses_effect_count": 36,
                    "does_not_use_effect_count": 107,
                },
                "inline_hire_and_use_exists": False,
                "removal_safe": False,
                "only_through_effect_actions": 36,
                "frontiers": {
                    "classification": "improving",
                    "frontier_count": 8,
                    "opt_out_frontier_count": 8,
                    "no_opt_out_frontier_count": 0,
                    "declining_full_turn_action_count": 167,
                },
            },
        },
        "capture_impact": {"legal_actions": 9, "turn_steps": 13, "removed_steps": 13},
    }
