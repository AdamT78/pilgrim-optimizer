"""The offer sheet: what a player can say, held against what the engine offers.

THE BOARD NARROWS AND NEVER BUILDS, which works only while the things a player can say tell every
pair of offers apart. Nothing stated what those things were, so nothing could check it: a field
could be added to `FullTurnAction`, start separating turns, and no test would fail. The only
symptom was a confirm that stayed dark in a position nobody played.

THESE ARE THE PARTS OF THAT INVARIANT, from
`docs/architecture/board_engine_seam_review_and_plan.md`. Exhaustiveness: every field is claimed
by one answer or named as attributed. Separation: offers that share every answer are the ones no
press can tell apart, and they reach the same position. Reachability: every offer has a walk to
it, every question that may go unpressed has "none" among its live values, and the groups with no
"none" are the ones that must hire, named rather than left to be discovered.

WHAT EACH TEST CAN AND CANNOT WITNESS IS PINNED BESIDE IT, because a guard that hides its own
reach is worse than no guard: it reads as coverage. Three limits were measured rather than
assumed. Six of the seven attributed sources never take two values in one position, so the claim
that a building keeps one source is vacuously true for them. The count of offers no press can
separate does not move when the hire or the Customs House majority is dropped from the sheet
altogether, so those two answers are guarded elsewhere. And it does not move for either
normalisation the sheet performs, which is why those have a guard of their own. Each of these is
asserted as a count, so a claim that stops being exercised fails here instead of going quiet.
"""

from __future__ import annotations

import collections
import dataclasses
import glob

import pytest

from pilgrim.io.board.offers import (
    capture_step_moves,
    ANSWERS,
    ATTRIBUTED,
    QUESTIONS,
    answers_for,
    capture_offers,
    every_field_is_accounted_for,
)
from pilgrim.io.scenarios import load_scenario
from pilgrim.model.actions import AllocationMove, FullTurnAction, action_id
from pilgrim.model.enums import TurnResolutionType
from pilgrim.rules.transition import legal_actions

# THE FOUR BUILDINGS #501 FREED. Each raises the yield of one duty action, and each used to be
# offered only with its hire -- so the action could not be taken without it. They are named here
# because the guard below asserts none of them is in a group that must hire.
DUTY_BONUS_BUILDINGS = ("well", "quarry", "chapel", "mint")


def _whole_turns(actions):
    return [action for action in actions if isinstance(action, FullTurnAction)]


def _sheets(corpus):
    """Every offered whole turn in a corpus, as (path, scenario, board, actions)."""
    return [
        (str(path), scenario, scenario.config.board, _whole_turns(actions))
        for path, scenario, actions in corpus
    ]


def _grouped_by_everything_but_the_hire(board, actions):
    """Offers gathered by every answer except which building is hired and what it is paid.

    THE HIRE IS THE ONE ANSWER THE BOARD DOES NOT YET CARRY, which is why it is held out: these
    are the groups a player has narrowed as far as the board can take them, with the hire still
    to settle.

    AND THE WAGON YARD'S ANSWER IS PART OF THE HIRE, so it is held out with it. The sheet reports
    a free hire twice -- once as `hire`, naming the building, and once as `wagon_yard`, naming
    what settled it -- and holding out only the first put a free hire and the plain turn beside it
    into different groups. Each free hire then looked like a group with nothing left to ask, which
    is the shape of "this turn cannot be taken without hiring" and is the opposite of what a free
    hire is: one more thing on offer beside the turn that declines it.
    """
    groups = collections.defaultdict(set)
    for action in actions:
        sheet = answers_for(action, board)
        rest = tuple(
            sorted(
                (name, repr(value))
                for name, value in sheet.items()
                if name not in ("hire", "payment", "wagon_yard")
            )
        )
        # THE SHEET'S OWN ANSWER AND NOT THE FIELD BESIDE IT. Read straight off the action this
        # would still pass with the sheet no longer reporting the hire at all, which is the one
        # thing these two guards exist to notice.
        groups[rest].add(sheet["hire"])
    return groups


def test_every_field_of_a_turn_is_an_answer_or_is_attributed() -> None:
    """Falsified by a thirty-sixth field, on the day it arrives.

    THIS IS THE WHOLE POINT OF THE SHEET. A field that separates two offers and belongs to no
    answer is a question the board cannot ask, and the only thing that happens is a dark confirm
    somewhere nobody looks. Here it is a failing test instead.
    """
    claimed_twice, unaccounted = every_field_is_accounted_for()
    assert not claimed_twice, "a field is claimed by two answers: %s" % sorted(claimed_twice)
    assert not unaccounted, (
        "a field of FullTurnAction is in neither table, or a table names one that does not "
        "exist: %s" % sorted(unaccounted)
    )
    assert set(QUESTIONS) == set(ANSWERS), (
        "every answer needs its question's parameters, and nothing else may have them: %s"
        % sorted(set(QUESTIONS).symmetric_difference(ANSWERS))
    )
    assert len(dataclasses.fields(FullTurnAction)) == sum(
        len(fields) for fields in ANSWERS.values()
    ) + len(ATTRIBUTED)


def test_an_attributed_source_stands_or_falls_with_the_building_it_describes(
    corpus_actions, playtest_actions
) -> None:
    """Falsified by a source attributed to the wrong building, or to no building at all.

    EVERY `_source` FIELD IS ATTRIBUTED TO ITS BUILDING, on the grounds that a building stands in
    one place: the market, or an opponent who owns it. Two things are held against the corpus.

    FIRST, A SOURCE EXISTS EXACTLY WHEN ITS BUILDING DOES. This is what catches a source
    attributed to the wrong building -- pairing the sow's primary source with the secondary
    building leaves 2,557 offers where one is set and the other is not.

    SECOND, ONE BUILDING KEEPS ONE SOURCE WITHIN ONE POSITION, which is the claim that makes the
    attribution an attribution. AND IT IS ALMOST UNWITNESSED: only the sow's primary source ever
    takes two values in a single position, in four positions of the whole corpus. The other six
    are vacuously true here, so the count is pinned -- if a second source starts to vary, this
    fails and somebody decides whether it is still an attribution or has become an answer.
    """
    pairs = [
        (field, follows_from)
        for field, (follows_from, _why) in ATTRIBUTED.items()
        if field.endswith("_source") and follows_from.endswith("_id")
    ]
    assert len(pairs) == 7, "the attributed sources changed; this guard's counts are stale"

    unpaired = []
    disagreements = []
    varying = collections.Counter()
    witnessed = collections.Counter()
    for path, _scenario, board, actions in _sheets(corpus_actions) + _sheets(playtest_actions):
        for field, building_field in pairs:
            seen = collections.defaultdict(set)
            for action in actions:
                building = getattr(action, building_field)
                source = getattr(action, field)
                if (building is None) != (source is None):
                    unpaired.append((path, field, building_field, str(building), str(source)))
                if building is None:
                    continue
                seen[building].add(source)
            witnessed[field] += len(seen)
            if len({source for sources in seen.values() for source in sources}) > 1:
                varying[field] += 1
            for building, sources in seen.items():
                if len(sources) > 1:
                    disagreements.append((path, field, building, sorted(map(str, sources))))

    assert not unpaired, (
        "a source is set without its building or a building without its source, so the two are "
        "not describing one thing: %s" % unpaired[:5]
    )
    assert not disagreements, (
        "a building is offered from two sources in one position, so its source is an answer and "
        "not an attribution: %s" % disagreements[:5]
    )
    unexercised = sorted(field for field, _ in pairs if not witnessed[field])
    assert not unexercised, (
        "an attributed source appears nowhere in the corpus, so nothing above was checked for "
        "it: %s" % unexercised
    )
    assert dict(varying) == {"sow_route_building_source": 4}, (
        "which attributed sources the corpus can actually witness has changed: %s" % dict(varying)
    )


def test_the_route_building_follows_from_the_walk(corpus_actions, playtest_actions) -> None:
    """Falsified by two offers that differ only in which building carried the route.

    `sow_route_building_id` IS ATTRIBUTED TO THE WALK. If two offers agreed on every answer and
    differed only here, the player would have to be asked which building carried them -- and a
    reach is never asked of a player, the engine attributes one to a walk.
    """
    offenders = []
    for path, _scenario, board, actions in _sheets(corpus_actions) + _sheets(playtest_actions):
        groups = collections.defaultdict(set)
        for action in actions:
            groups[repr(answers_for(action, board))].add(
                (action.sow_route_building_id, action.sow_route_secondary_building_id)
            )
        for _key, carried in groups.items():
            if len(carried) > 1:
                offenders.append((path, sorted(map(str, carried))))
    assert not offenders, (
        "offers share every answer and differ in which building carried the route: %s"
        % offenders[:5]
    )


def test_no_two_offers_share_every_answer(corpus_actions, playtest_actions) -> None:
    """Falsified by an offer the board could narrow to but never choose between.

    THIS IS THE WHOLE INVARIANT, and since step 3 it is an absolute rather than a count. It used
    to be 212 groups: two offers reaching the same position by the same walk, differing only in
    the order of the route they kept. That was an engine fact rather than a board one, and the
    engine now keeps one spelling per set of placements, so there is nothing left to separate.

    THE EVIDENCE THAT MADE THE 212 ACCEPTABLE LIVES IN `tests/test_one_spelling_per_sow.py` --
    every offer the engine stopped spelling twice has a surviving twin that reaches the same
    position. It is not lost with the count it justified.

    IT DOES NOT COVER THE TWO NORMALISATIONS the sheet performs -- reading step II as a multiset
    and an allocation as its outcome. Neither ever separated two offers here, which is why they
    have their own guard below.

    AND TWO ANSWERS IT CANNOT WITNESS, measured rather than assumed: dropping the hire or the
    Customs House majority from the sheet entirely left the old count untouched. The hire never
    separates two offers on its own -- what separates them is `hire_payments`, which is why
    carrying the hired building alone settles twenty-eight of eight hundred and forty-one
    ambiguous answer-sets and carrying the payment settles two in five. The two guards below
    group on the hire explicitly and do notice.
    """
    sharing = [
        (path, ids)
        for path, _scenario, board, actions in _sheets(corpus_actions) + _sheets(playtest_actions)
        for ids in capture_offers(actions, board)["inseparable"]
    ]
    assert not sharing, (
        "offers share every answer, so no press can tell them apart: %s" % sharing[:3]
    )


def test_two_spellings_of_one_answer_are_one_answer(corpus_actions) -> None:
    """Falsified by a board that matches the player's presses only in the engine's own order.

    THE PLAYER PRESSES IN ANY ORDER AND THE ENGINE WRITES CANONICALLY. Thirty-three offers in the
    corpus carry a step II the engine did not leave sorted, and twelve allocation outcomes are
    reached by more than one path -- abbey to fields directly, or abbey to the Road Engineer and
    on to fields. An answer read literally would match one spelling and silently refuse the other.

    THIS IS NOT ABOUT SEPARATION, which is why it is here and not in the pin above. Both offers
    of such a pair differ in something else as well, so the count of inseparable groups never
    moves. What moves is whether the player's own pressing matches the offer at all.
    """
    board = corpus_actions[0][1].config.board

    def one_turn(**fields):
        """The smallest whole turn that will hold the field under test.

        THE FOUR REQUIRED FIELDS ARE SCENERY HERE and are the same in every turn below, so the
        only thing that differs between two of them is the answer being compared. The board is
        real because the walk answer is asked of the engine: which orders of a set of placements
        can be walked is a question about the graph, and a board of None cannot answer it.
        """
        return FullTurnAction(
            origin=0,
            route=(1,),
            selected_duty=1,
            resolution=TurnResolutionType.TAXATION,
            **fields,
        )

    stone_then_silver = answers_for(
        one_turn(taxation_step2_resources=("stone", "silver")), board
    )
    silver_then_stone = answers_for(
        one_turn(taxation_step2_resources=("silver", "stone")), board
    )
    assert stone_then_silver["tax_ii"] == silver_then_stone["tax_ii"] == ("silver", "stone"), (
        "step II is a multiset and the player presses it in any order"
    )

    direct = answers_for(
        one_turn(
            allocation_moves=(AllocationMove(source="abbey", destination="fields"),)
        ),
        board,
    )
    roundabout = answers_for(
        one_turn(
            allocation_moves=(
                AllocationMove(source="abbey", destination="road_engineer"),
                AllocationMove(source="road_engineer", destination="fields"),
            )
        ),
        board,
    )
    assert direct["allocation"] == roundabout["allocation"], (
        "an allocation is where the acolytes end up and not the order they were dragged"
    )

    out_and_back = answers_for(
        one_turn(
            allocation_moves=(
                AllocationMove(source="abbey", destination="fields"),
                AllocationMove(source="fields", destination="abbey"),
            )
        ),
        board,
    )
    nothing = answers_for(one_turn(), board)
    assert out_and_back["allocation"] == nothing["allocation"] == (), (
        "a move out and back is no allocation at all, so it must match the offer that moves "
        "nothing"
    )


@pytest.mark.corpus_pin
def test_every_offer_has_a_walk_a_player_could_have_taken(
    corpus_actions, playtest_actions
) -> None:
    """Falsified by an offer the board could narrow to but nobody could reach.

    THE WALK IS THE PLAYER'S AND NOT THE ACTION'S. `route` is what the sow KEPT; under the
    Cloisters a player walks one placement further and gives one up, so an offer's walk has to be
    recovered rather than read. An offer with none is one the board can never narrow to by
    sowing, which is the shape of finding 1 of the plan.
    """
    missing = []
    checked = 0
    gave_something_up = 0
    for path, _scenario, board, actions in _sheets(corpus_actions) + _sheets(playtest_actions):
        for offer in capture_offers(actions, board)["offers"]:
            checked += 1
            if offer["answers"]["walk"]["given_up"] is not None:
                gave_something_up += 1
            if not offer["answers"]["walk"]["paths"]:
                missing.append((path, offer["id"]))
    assert not missing, "offers with no walk a player could take: %s" % missing[:5]
    # 7054 to 7109 when the Wagon Yard's free hire became any live building: more offers, the
    # same number of them giving a placement up, because the Cloisters recovery is untouched by
    # who paid for a hire.
    #
    # AND 7162 TO 7141 WHEN A PAID BANK HIRE BECAME A COMMITTED STEP. Twenty-one offers left the
    # root: each was an action that hired a Bank and spent its substitution in one breath, and
    # each is now one press further in, behind the step that pays for the Bank. The number
    # giving a placement up is unchanged, for the same reason as above -- the Cloisters recovery
    # does not care who paid for a hire or when. docs/audits/route_modifier_hire_manifest.json
    # is the committed record of those steps appearing.
    #
    # AND 7182 TO 7186 WITH THE TWO CONFESSION BOX SCENARIOS that pin the round end's hire as
    # a flat price no building changes. Four more offers, the same number giving a placement
    # up: the Cloisters recovery does not care what a round end charges.
    #
    # AND 7186 TO 7201 WITH THE THREE ORDINATION SCENARIOS for the Bank-before-Mill order.
    # Fifteen more offers, the same number giving a placement up: the Cloisters recovery
    # does not care how an Ordination's wheat was paid for.
    #
    # AND 7201 TO 7221 WITH THE THREE ROW-FOUR SCENARIOS, which are the three row-four scenarios (6 + 6 + 8): a stocked Abbey, an empty one, and rows 4 and 6 in one move. Twenty more offers and the
    # SAME number giving a placement up: the Cloisters recovery does not care which Alms rows a
    # turn crosses, and that the number did not move is the point of reading both.
    #
    # AND 7221 TO 7217 WHEN THE SCRIPTORIUM AND THE CUSTOMS HOUSE BECAME PASSIVE. Four offers
    # left the root and they are the four declines: each was the same turn as the offer beside
    # it, one effective acolyte or one Taxation majority short, and a player would never have
    # taken it. The number giving a placement up does not move, for the reason the figures above
    # did not move either -- the Cloisters recovery does not care what a duty tile counted.
    # AND 7217 TO 7211 WHEN THE CUSTOMS HOUSE FINISHED BECOMING PASSIVE. Six offers left the
    # root, three from each of the two Customs House positions: the Taxation turns without the
    # majority, which survived the passive swap because the majority gives the turn a second
    # step and so the carried turn was never equal to the one it replaced. The number giving a
    # placement up does not move -- the Cloisters recovery does not care who carried a duty.
    # AND 7211 TO 7208 WHEN THE TURNS WERE ENUMERATED ONCE. The Scriptorium had the Customs House's
    # leak and nobody had seen it: `scriptorium_taxation_majority_other_tiles_001` offered its
    # three Taxation turns without the extra acolyte beside the nine with it. A passive building
    # is counted before the turns are made now, so the weaker turn is never made.
    assert (checked, gave_something_up) == (7208, 3732), (
        "the corpus changed shape; this guard's reach over the Cloisters recovery is no longer "
        "what it was measured at: %s" % ((checked, gave_something_up),)
    )


@pytest.mark.corpus_pin
def test_a_question_that_may_be_answered_none_has_none_among_its_live_values(
    corpus_actions, playtest_actions
) -> None:
    """Falsified by a board whose unpressed default would filter every offer away.

    THE DEFAULT IS ONLY SAFE WHERE "NONE" IS ON OFFER. Leaving a hire unpressed stands for "hire
    nothing" -- but only where not hiring is among the turns still standing. So wherever the
    offers still standing disagree about the hire, declining has to be one of the things they
    disagree about.

    THE NINETY-NINE IS PINNED BECAUSE THE ABSENCE IS NOT WORTH MUCH ALONE. A sheet that put every
    offer in its own group would pass this and mean nothing; the count says the question is
    actually live somewhere.
    """
    without_none = []
    disagreeing = 0
    for path, _scenario, board, actions in _sheets(corpus_actions) + _sheets(playtest_actions):
        for _rest, hired in _grouped_by_everything_but_the_hire(board, actions).items():
            if len(hired) <= 1:
                continue
            disagreeing += 1
            if None not in hired:
                without_none.append((path, sorted(str(one) for one in hired)))
    assert not without_none, (
        "offers disagree about the hire and not hiring is not among them, so an unpressed hire "
        "has no safe default: %s" % without_none[:5]
    )
    # 104 to 106 when the seven duty-action hires joined the free hire: two more groups where
    # the hire is a live question, each from a position written to witness that change.
    assert disagreeing == 106, (
        "the hire is live in a different number of groups than measured: %d" % disagreeing
    )


@pytest.mark.corpus_pin
def test_the_groups_that_must_hire_are_named_and_none_of_them_is_a_duty_bonus_building(
    corpus_actions, playtest_actions
) -> None:
    """Falsified by a duty action that cannot be taken without hiring a building for it.

    WHERE EVERY REMAINING OFFER HIRES THE SAME BUILDING THERE IS NOTHING TO ASK, and the board
    says the building is in use rather than offering a choice. That is sound for the Infirmary,
    the Mill and the Chapter House, which is what these groups are: an acolyte moved there, a
    payment waived, a second acolyte -- the hire IS the turn.

    IT WAS NOT SOUND FOR THE FOUR DUTY BONUS BUILDINGS, and this is the guard for #501. The Well,
    Quarry, Chapel and Mint each raise the YIELD of one duty action, and each used to be offered
    only with its hire: thirty-four groups where Produce Wheat, Produce Stone, Devotion or
    Silversmith could not be taken at all without paying for a building, in eighteen of them with
    a resource the action does not even produce. The engine now offers the plain turn beside the
    hired one, and the named buildings below are the proof -- not one of the four is among them.
    """
    forced = collections.Counter()
    for _path, _scenario, board, actions in _sheets(corpus_actions) + _sheets(playtest_actions):
        for _rest, hired in _grouped_by_everything_but_the_hire(board, actions).items():
            if len(hired) == 1 and None not in hired:
                forced[next(iter(hired))] += 1
    # 143 TO 144 FOR THE INFIRMARY, and it is the sound case rather than the one #501 removed:
    # in `wagon_yard_active_free_hire_market_infirmary_ordination_001` the Infirmary's extra step
    # IS the turn, so the two-step Ordination exists only where it is hired -- for nothing, as it
    # happens, which is the point of that position. The one-step Ordination beside it is its own
    # group and declines the hire.
    #
    # AND 149 TO 114 WHEN A HIRE FEE PAID IN THE BANK'S SILVER BECAME AN ORDINARY HIRE PAYMENT.
    # Not one group lost an answer: the Bank's substitution used to arrive in fields of its own,
    # so a hire paid in silver and the same hire paid in wheat were two groups where they are
    # now one, and both of them read as forced. The thirty-five that went are exactly the
    # corpus's inline substitutions -- thirty-one Infirmary, three Mill, one Chapter House --
    # which is the measurement that says this is a collapse of two spellings and not a loss of
    # a turn. The Mill leaves the list altogether because all three of its forced groups were
    # that second spelling.
    assert dict(forced) == {"infirmary": 113, "chapter_house": 1}, (
        "the groups that must hire have changed: %s" % dict(forced.most_common())
    )
    assert sum(forced.values()) == 114, (
        "the number of groups that must hire has moved: %d against 114"
        % sum(forced.values())
    )
    assert not [one for one in forced if one in DUTY_BONUS_BUILDINGS], (
        "a duty action can only be taken by paying for a building that raises its yield, which "
        "is what #501 removed: %s" % sorted(one for one in forced if one in DUTY_BONUS_BUILDINGS)
    )


@pytest.mark.slow
def test_the_sheet_holds_over_games_that_were_actually_played() -> None:
    """Falsified by a position the committed corpus does not reach.

    THE CORPUS IS WRITTEN AND THE SCENARIOS WERE CHOSEN, which makes it the wrong place to learn
    that a claim only holds where somebody thought to look. So the same checks are run over
    positions nobody picked: games played from a seeded setup, every position the play passes
    through.
    """
    from pilgrim.io.transcript import KIND_ACTION, KIND_TURN_STEP, Session

    positions = 0
    offers = 0
    hires = 0
    gave_something_up = 0
    disagreeing = 0
    forced: collections.Counter = collections.Counter()
    for seed in (1234, 404, 7):
        session = Session.start(player_count=2, seed=seed)
        # PLAYED OUT AND NOT SAMPLED. Cut off at two dozen decisions this reached neither a
        # building worth hiring nor a Cloisters walk -- the first omission in seed 1234 is
        # decision fifty-four -- so it witnessed none of what it is here to witness. A whole
        # game is a hundred-odd decisions and under a second.
        for _ in range(200):
            legal = session.legal()
            board = session.config.board
            actions = _whole_turns(legal_actions(session.state, session.config))
            if actions:
                positions += 1
                sheet = capture_offers(actions, board)
                offers += len(sheet["offers"])
                hires += sum(1 for one in actions if one.hired_building_id is not None)
                gave_something_up += sum(
                    1 for one in actions if one.sow_route_omitted_location is not None
                )
                assert not sheet["inseparable"], (
                    "a played game offers turns no press can tell apart: %s"
                    % sheet["inseparable"][:3]
                )
                for offer in sheet["offers"]:
                    assert offer["answers"]["walk"]["paths"], (
                        "a played game offered a turn with no walk a player could take: %s"
                        % offer["id"]
                    )
                for _rest, hired in _grouped_by_everything_but_the_hire(board, actions).items():
                    if len(hired) > 1:
                        disagreeing += 1
                        assert None in hired, (
                            "a played game disagrees about the hire with no way to decline: %s"
                            % sorted(str(one) for one in hired)
                        )
                    elif None not in hired:
                        forced[next(iter(hired))] += 1
            steps = legal[KIND_TURN_STEP]
            pool = steps or legal[KIND_ACTION]
            if not pool:
                break
            session.decide(KIND_TURN_STEP if steps else KIND_ACTION, pool[0]["decision_id"])
    # AND WHAT THEY ACTUALLY REACHED, because a floor is the only thing that keeps this from
    # passing on games that end in round one. Both witnesses are needed: a hire, so the question
    # with a default is live, and a given-up placement, so the Cloisters recovery is exercised.
    assert positions >= 100 and offers >= 10_000, (
        "the played games reached too little to be a third source: %d positions, %d offers"
        % (positions, offers)
    )
    assert hires and gave_something_up, (
        "the played games never offered a hire or never gave a placement up, so neither claim "
        "above was tested on them: %d hired, %d gave something up" % (hires, gave_something_up)
    )
    assert disagreeing and forced, (
        "the played games reached neither a live hire nor a group that must hire: %d, %s"
        % (disagreeing, dict(forced))
    )
    # AND THE BUILDINGS THE CORPUS NAMES, over a reach the corpus does not have: these games
    # pass through twenty times as many groups that must hire. Not one of the four Duty Bonus
    # buildings is among them, which is the claim of #501 held somewhere nobody chose.
    #
    # AND THE MILL IS NO LONGER AMONG THEM, which is what it means for its waiver to be about the
    # spending and not the holding: a seat that holds the wheat may always give it without the
    # Mill, so the Mill's turn stands beside a plain one rather than in place of it.
    assert set(forced) == {"infirmary", "chapter_house"}, (
        "a played game must hire a building the corpus never forced: %s" % dict(forced.most_common())
    )
    assert not [one for one in forced if one in DUTY_BONUS_BUILDINGS], (
        "a played game cannot take a duty action without paying for a building that raises its "
        "yield: %s" % sorted(one for one in forced if one in DUTY_BONUS_BUILDINGS)
    )


def test_the_roads_a_plan_lays_are_published_as_a_number() -> None:
    """Falsified by publishing the engine's phrase and leaving the board to read it.

    A CONSTRUCT PLAN IS A SENTENCE THE ENGINE COMPOSES -- "road", or "road + road_engineer_extra_
    road" once the Road Engineer has bought another. What a player says about it is HOW MANY, and
    a board that counted the pluses would be a second parser for a string with one author: that is
    finding 1 of the seam review in miniature, where the page read node ids the same way.

    SO THE NUMBER CROSSES THE SEAM AND THE PHRASE DOES NOT, counted by the engine's own reader.
    """
    from pilgrim.rules.transition import roads_in_construct_plan

    seen: set = set()
    for path in sorted(glob.glob("scenarios/*.json")):
        scenario = load_scenario(path)
        actions = [
            one for one in legal_actions(scenario.state, scenario.config)
            if isinstance(one, FullTurnAction)
        ]
        if not actions:
            continue
        sheet = capture_offers(actions, scenario.config.board)
        by_id = {action_id(one): one for one in actions}
        for offer in sheet["offers"]:
            said = offer["answers"]["roads"]
            plan = by_id[offer["id"]].construct_plan
            assert said is None or isinstance(said, int), (
                "the roads answer is published as %r, so the board would have to read the "
                "engine's own phrase" % (said,)
            )
            assert said == roads_in_construct_plan(plan), (
                "the published count and the engine's own reading of %r disagree: %r against %r"
                % (plan, said, roads_in_construct_plan(plan))
            )
            seen.add(said)
    # AND THE CORPUS WITNESSES MORE THAN ONE ANSWER, or this guard is measuring a constant.
    assert seen == {None, 1, 2, 3}, (
        "the corpus no longer offers plans of one, two and three roads beside turns that lay "
        "none: %s" % sorted(seen, key=str)
    )


def test_a_relocation_publishes_the_move_it_makes_and_not_just_the_tile_pressed() -> None:
    """Falsified by leaving the board to read a direction off the building's name.

    A RELOCATION CARRIES ONE ANSWER AND IT IS NOT THE MOVE. `selected_position` is the tile the
    player presses; which end of the move that tile is depends on the card. The Dormitory brings
    one home, so its tile is where an acolyte LEAVES; the Inquisition and the Library send one
    out of the City, so theirs is where one ARRIVES. A board that worked that out from the
    building id would be keeping the rule in a second place, and it would be wrong the first time
    a fourth card moved somebody.

    SO THE ENGINE ANSWERS BY APPLYING THE STEP, and this holds the published move against what the
    application actually did -- which is the same arithmetic, read a second way: the City is index
    nought of the ring, so a move out of it reads (0, tile) and a move home reads (tile, 0).

    WHAT IT WITNESSES. Both directions, over the corpus, and the Library's Abbey landing -- which
    is the one destination that is not a tile at all. The counts are asserted so that a direction
    quietly leaving the corpus fails here rather than going unmeasured.
    """
    import dataclasses

    from pilgrim.model.actions import BuildingRelocationStep
    from pilgrim.rules.transition import apply_turn_step, turn_step_id, turn_steps

    out_of_the_city = home_to_the_city = 0
    cards: set = set()
    for path in sorted(glob.glob("scenarios/*.json")):
        scenario = load_scenario(path)
        state, config = scenario.state, scenario.config
        # THE LIBRARY ACTS AFTER THE RESOLUTION IS COMMITTED, which no scenario in the corpus
        # stands at -- so its position is constructed here, the way the window guard constructs
        # the other half of the same rule. Without it the Abbey is never witnessed.
        for place in (state, dataclasses.replace(
                state,
                turn_progress=dataclasses.replace(state.turn_progress,
                                                  resolution_committed=True))):
            steps = tuple(turn_steps(place, config))
            moves = capture_step_moves(place, config, steps)
            for step in steps:
                if not isinstance(step, BuildingRelocationStep):
                    assert turn_step_id(step) not in moves, (
                        "%s is not a relocation and carries a move" % turn_step_id(step))
                    continue
                said = moves[turn_step_id(step)]
                who = place.active_player
                was = place.player_state(who).workforce
                now = apply_turn_step(place, config, step).player_state(who).workforce
                gave = [i for i in range(len(was.mancala)) if now.mancala[i] < was.mancala[i]]
                assert said["from"] == gave[0], (
                    "%s says it takes an acolyte from %r and the engine takes one from %r"
                    % (turn_step_id(step), said["from"], gave[0]))
                cards.add(step.building_id)
                if said["from"] == 0:
                    out_of_the_city += 1
                    # AND THE TILE PRESSED IS WHERE THEY LAND, for these two cards.
                    assert str(said["to"]) == str(step.selected_position), (
                        "%s lands somewhere other than the tile it names: %r"
                        % (turn_step_id(step), said["to"]))
                else:
                    home_to_the_city += 1
                    # AND FOR THE DORMITORY THE TILE PRESSED IS WHERE THEY LEAVE.
                    assert str(said["from"]) == str(step.selected_position), (
                        "%s lifts from somewhere other than the tile it names: %r"
                        % (turn_step_id(step), said["from"]))
                    assert said["to"] == 0, (
                        "%s brings an acolyte home to %r rather than the City"
                        % (turn_step_id(step), said["to"]))

    assert out_of_the_city and home_to_the_city, (
        "the corpus no longer witnesses both directions: %d out of the City, %d home"
        % (out_of_the_city, home_to_the_city))
    assert cards == {"dormitory", "inquisition", "library"}, (
        "the cards that move an acolyte are %s, which is not the three this is written about"
        % sorted(cards))
    # ---- AND THE ONE DESTINATION THAT IS NOT A TILE. Library may send an acolyte to the Abbey,
    # which the workforce holds in a field of its own rather than in the ring.
    abbey = []
    for path in sorted(glob.glob("scenarios/library_*.json")):
        scenario = load_scenario(path)
        place = dataclasses.replace(
            scenario.state,
            turn_progress=dataclasses.replace(scenario.state.turn_progress,
                                              resolution_committed=True))
        said = capture_step_moves(place, scenario.config,
                                  turn_steps(place, scenario.config))
        abbey.extend(one for one in said.values() if one["to"] == "abbey")
    assert abbey, "no Library step in the corpus lands in the Abbey, so that case is unwitnessed"
    assert all(one["from"] == 0 for one in abbey), (
        "an Abbey landing starts somewhere other than the City: %s" % abbey)
