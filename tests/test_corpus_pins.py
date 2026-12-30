"""The guards that hold a figure measured over the committed corpus, named in one place.

A CHANGE IN WHAT THE ENGINE OFFERS LANDS ON ALL OF THEM AT ONCE. The corpus is 320 hand-written
positions and several guards count something across the whole of it -- how many turns it offers,
how many of them hire, how many groups must hire, how many pay a yield. A rule change moves those
counts together, and each has to be re-measured and written back by hand, which is the right
design: the figure lives beside the guard that explains what it witnesses, and a central table of
numbers would be a list of facts with nothing saying what any of them means.

WHAT WAS MISSING WAS THE LIST, NOT A TABLE. Finding them meant running a test lane, reading the
first failure, fixing it, running again -- six round trips for one rule change, each of which
printed one number. They now carry a marker, so one command runs exactly them and reports every
figure that moved in a single pass:

    python3 -B -m pytest -p no:cacheprovider -m corpus_pin -q --no-header -rf -n 4

Every assertion they make prints the figure it measured beside the figure it expected, so that one
run is enough to write the new numbers back.

AND THE MARKS ARE PINNED HERE SO ONE CANNOT GO MISSING QUIETLY. A guard whose marker is dropped
stops being in the lane and nothing else would notice -- it still passes, and it still fails later
in whatever slice happens to contain it, which is the loop this is meant to end. What this cannot
witness is a NEW corpus-wide figure added without a marker; completeness is by convention, and the
convention is written beside the command in README.md.
"""

from __future__ import annotations

import ast
import pathlib

TESTS = pathlib.Path(__file__).resolve().parent

# WHICH GUARDS CARRY ONE, AS `file::function`. The names say what each figure is about; the figures
# themselves stay in the guards.
MARKED = {
    "test_board_duty_payload.py::test_what_a_produce_turn_pays_is_the_turn_s_own_and_adds_up",
    "test_board_duty_payload.py::test_what_a_clerical_turn_pays_is_the_turn_s_own",
    "test_board_duty_payload.py::test_what_a_turn_costs_is_the_turn_s_own_and_leaves_the_store",
    "test_board_narrowing.py::test_the_turns_no_press_can_reach_are_the_two_classes_a_box_would_answer",
    "test_board_narrowing.py::test_the_hire_and_its_payment_are_what_settle_the_last_ambiguity",
    "test_board_narrowing.py::test_the_steps_of_an_ordination_separate_the_turns_the_kind_could_not",
    "test_board_narrowing.py::test_a_turn_the_board_holds_walks_only_with_a_building_the_seat_has_in_hand",
    "test_board_narrowing.py::test_the_cloisters_figure_given_back_is_a_plain_sow_said_twice",
    "test_board_offer_sheet.py::test_every_offer_has_a_walk_a_player_could_have_taken",
    "test_board_offer_sheet.py::test_a_question_that_may_be_answered_none_has_none_among_its_live_values",
    "test_board_offer_sheet.py::test_the_groups_that_must_hire_are_named_and_none_of_them_is_a_duty_bonus_building",
    "test_board_payloads.py::test_the_tree_holds_the_turns_that_hire_and_leaves_nothing_out",
    "test_duty_action_refusals.py::test_a_name_and_the_offers_never_disagree_over_any_saved_position",
    "test_kogge_cloisters_combined_route_modifiers.py::test_only_known_scenarios_move_with_expected_action_deltas",
    "test_modifier_hire_change_audit.py::test_manifest_records_the_reviewed_modifier_hire_scope",
    "test_offered_against_accepted.py::test_the_two_agree_over_the_saved_positions",
    "test_one_spelling_per_sow.py::test_the_offer_lists_lose_the_second_spellings_and_nothing_else",
    "test_play_server.py::test_corpus_hire_payments_are_immediate_exact_and_single_bank_use",
    "test_route_modifier_hire_manifest.py::test_sow_carried_hire_manifest_records_overlap_and_later_reachable_windows",
}


def _marked_in(path: pathlib.Path) -> set[str]:
    """Which functions in one file carry the marker, read from the source rather than imported.

    PARSED AND NOT IMPORTED, because importing every test module to ask about a decorator would
    load the whole corpus's fixtures to answer a question about text.
    """
    found = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if not isinstance(node, ast.FunctionDef):
            continue
        for decorator in node.decorator_list:
            # `@pytest.mark.corpus_pin`, which is an attribute chain and never a call.
            if (
                isinstance(decorator, ast.Attribute)
                and decorator.attr == "corpus_pin"
                and isinstance(decorator.value, ast.Attribute)
                and decorator.value.attr == "mark"
            ):
                found.add("%s::%s" % (path.name, node.name))
    return found


def test_every_corpus_pin_guard_is_marked_and_named_here() -> None:
    """Falsified by a marker dropped from a guard, or by this list naming one that is gone.

    THE LANE IS ONLY WORTH RUNNING IF IT IS WHOLE. A guard that loses its marker still passes, and
    still fails later in whatever slice contains it -- which is the six-round-trip loop the marker
    exists to end, so losing one quietly is exactly the failure to guard against.
    """
    found: set[str] = set()
    for path in sorted(TESTS.glob("test_*.py")):
        found |= _marked_in(path)

    assert found == MARKED, (
        "the corpus-pin lane has changed shape: %s are marked and not named here, and %s are "
        "named here and not marked" % (sorted(found - MARKED), sorted(MARKED - found))
    )


def test_the_marked_guards_all_name_the_corpus_they_measure() -> None:
    """Falsified by a marker on a guard that measures one position rather than the corpus.

    THE MARKER MEANS "THIS COUNTS SOMETHING OVER THE WHOLE CORPUS", and the ways a guard does that
    are the shared fixtures, a module's own list of the corpora, its own glob over the scenario
    folder, and the generated manifests two of them read back. A guard that does
    neither is measuring one position, where a figure is a fact about that fixture and not about
    what the engine offers -- and putting it in this lane would make the lane's report noisy
    rather than wrong, which is worse: nobody would read it.
    """
    wanted = ("corpus_actions", "playtest_actions", "scenarios/*.json", "SCENARIO_PATHS",
              "CORPORA", "output_path()", "glob")
    thin = []
    for named in sorted(MARKED):
        filename, function = named.split("::")
        text = (TESTS / filename).read_text(encoding="utf-8")
        at = text.index("def %s(" % function)
        body = text[at:at + 4000]
        if not any(one in body for one in wanted):
            thin.append(named)

    assert not thin, (
        "these carry the marker and read neither the corpus fixtures nor the scenario folder: %s"
        % thin
    )
