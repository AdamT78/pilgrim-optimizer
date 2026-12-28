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
        # AND TWO MORE OF EACH WITH THE CONFESSION BOX SCENARIOS written for the round end's
        # flat price: 344 to 346 and 335 to 337. Both are top-level positions, so both readings
        # move together again.
        # AND THREE MORE OF EACH WITH THE ORDINATION SCENARIOS for the Bank-before-Mill
        # order: 346 to 349 and 337 to 340. All three are top-level positions.
        # 349 to 352 with the three row-four scenarios: a stocked Abbey, an empty
        # one, and rows 4 and 6 in one move. None hires a modifier, so the scope
        # below is unmoved and only what the walk covers grew.
        "corpus_scenario_count": 352,
        # AND `legal_actions` DOES NOT MOVE WITH THE OTHER TWO, which reads like a typo and is
        # not one. It counts the TOP-LEVEL corpus and not the playtest boards: scenarios/ holds
        # 318 files beside scenarios/playtest/'s 9, which is the 327 the other two count. So
        # adding a playtest board moves the corpus and the turn-steps capture and leaves this
        # one alone -- which is also how the two readings of 318 were told apart, since "318 of
        # 326 have a legal-actions capture" fits the old numbers just as well and predicts 319
        # here. It predicted wrongly.
        #
        # AND SEVEN MORE OF EACH WHEN THE FREE HIRE BECAME ANY LIVE BUILDING: 320 to 327 and 329
        # to 336. Those are the seven top-level positions written to witness the widened rule, so
        # both readings move together this time.
        "capture_scenario_counts": {"legal_actions": 343, "turn_steps": 352},
        "buildings": {
            "bank": {
                # AND THE QUESTION THIS AUDIT WAS OPENED TO ASK HAS BEEN ANSWERED THE OTHER WAY.
                # Its subject is what would happen if an inline hire-and-use replaced a
                # standalone step; the Bank was the one building that had both, with a single
                # standalone position and an inline form beside it. The inline form is gone and
                # the step is the only way in, so `inline_hire_and_use_exists` is now False here
                # as it already was for the other two, and the Bank's one position became eight
                # -- every corpus position holding a Bank it can pay for.
                "standalone_step_scenarios": 9,
                "after_commit": {
                    # AND 85 TO 110 WHEN A BANK HIRED IN A COIN WAS LET PAY IN THAT COIN. Twenty
                    # five more turns behind the step, every one a route building's fee in the
                    # Bank's silver where the Bank was hired at the market in the resource the
                    # fee is owed in. That was refused as never worth doing, which is a
                    # judgement about a turn and not a rule about a payment: ruled 28 December
                    # 2026. They fall among the turns that do not use the effect because this
                    # audit reads the effect off a duty's own cost, and a fee is a hire payment.
                    "full_turn_action_count": 110,
                    "uses_effect_count": 24,
                    "does_not_use_effect_count": 86,
                },
                "inline_hire_and_use_exists": False,
                "removal_safe": False,
                "only_through_effect_actions": 24,
                "frontiers": {
                    "classification": "improving",
                    "frontier_count": 9,
                    "opt_out_frontier_count": 9,
                    "no_opt_out_frontier_count": 0,
                    "declining_full_turn_action_count": 108,
                },
            },
            "scriptorium": {
                # FIVE TO EIGHT POSITIONS, and every figure below grew with them. The Scriptorium
                # is hired on a committed step, and a position whose only hire of it was
                # unaffordable now offers that hire for free -- three of the corpus's positions
                # are in that case, and each brings its own turns and its own frontier.
                # AND EIGHT TO TWELVE WITH THE FIVE POSITIONS WRITTEN FOR THE BANK'S SILVER:
                # four of them put a Scriptorium or a Customs House on the market to be hired
                # with it, so each is a standalone step of its own here.
                "standalone_step_scenarios": 12,
                "after_commit": {
                    # AND 70 TO 46 WHEN THE SCRIPTORIUM BECAME PASSIVE, all of it out of the
                    # turns that do not use the effect: 43 to 19. Twenty-four of them were the
                    # declined twin of a turn beside them and the engine no longer writes a
                    # twin. What USES the effect does not move, which is the point -- the
                    # building does exactly what it did, to exactly as many turns.
                    #
                    # AND THREE CROSS OVER WHEN THE BUILDINGS STAND TOGETHER: 27 to 30 that use
                    # the effect and 19 to 16 that do not, with the 46 unmoved. They are one
                    # position's three turns paid with the Bank -- a Scriptorium hired for wheat
                    # by a seat that holds a Bank -- which were enumerated in a pass that ran
                    # with the Scriptorium switched off. The same three turns, counted now.
                    "full_turn_action_count": 46,
                    "uses_effect_count": 30,
                    "does_not_use_effect_count": 16,
                },
                "inline_hire_and_use_exists": False,
                "removal_safe": False,
                "only_through_effect_actions": 30,
                "frontiers": {
                    "classification": "improving",
                    "frontier_count": 12,
                    "opt_out_frontier_count": 12,
                    "no_opt_out_frontier_count": 0,
                    "declining_full_turn_action_count": 52,
                },
            },
            "customs_house": {
                # EIGHT TO ELEVEN POSITIONS, for the same reason as the Scriptorium above.
                "standalone_step_scenarios": 13,
                "after_commit": {
                    # TWO MORE TURNS THAT DO NOT USE THE EFFECT, 141 to 143 and 105 to 107, and
                    # the 36 that do is unchanged. They are the Produce turns that decline a
                    # hire, which the enumerator withheld while the building was on the market.
                    #
                    # AND 143 TO 152, 107 TO 116, with the 36 still unchanged: the three new
                    # positions reach the Customs House's hire for free and none of their turns
                    # uses its effect.
                    #
                    # AND 165 TO 153, 129 TO 117, WITH THE 36 STILL UNCHANGED, when the Customs
                    # House finished becoming passive. The twelve that went are the Taxation
                    # turns without the majority -- three in each of the two positions, counted
                    # once for the building owned and once for it hired -- which survived the
                    # passive swap because the majority gives the turn a second step and so the
                    # carried turn was never equal to the one it replaced. Every one of them
                    # was a turn that did NOT use the effect, which is why the 36 that do is
                    # the one figure here that could not have moved.
                    "full_turn_action_count": 153,
                    "uses_effect_count": 36,
                    "does_not_use_effect_count": 117,
                },
                "inline_hire_and_use_exists": False,
                "removal_safe": False,
                "only_through_effect_actions": 36,
                "frontiers": {
                    "classification": "improving",
                    "frontier_count": 13,
                    "opt_out_frontier_count": 13,
                    "no_opt_out_frontier_count": 0,
                    "declining_full_turn_action_count": 178,
                },
            },
        },
        # 9/13/13 to 11/15/19: the free hire reaches more positions, so replacing the standalone
        # step would touch more captures and remove more steps.
        #
        # AND 11/15/19 TO 15/18/26 WITH THE BANK'S SEVEN NEW STANDALONE POSITIONS, which are the
        # same seven: a hypothetical that would replace every standalone step has more to replace
        # now that the Bank's hire is one.
        "capture_impact": {"legal_actions": 17, "turn_steps": 21, "removed_steps": 33},
    }
