"""One spelling per sow, and every walk that reaches it.

SOWING DROPS ONE ACOLYTE AT EACH STEP, so a route is a walk but its outcome is the set of
placements it visits. `0->1` and `1->0` leave the board identically, and both were offered: 962
pairs of offers in the two corpora differed in nothing else, and 72,517 of the 108,626 turns at
the 3-player position of finding 7. No gesture can separate them, because there is nothing to
separate -- the acolytes land in the same places either way.

SO THE ENGINE KEEPS ONE, AND THE PLAYER KEEPS EVERY WALK. Those are two different claims and
both are held here. The offer list has one spelling per set of placements; `walks_reaching` maps
that one offer back to every walk that lands on it, so a player who clicks the tiles in another
order still arrives at an offer rather than at a dead end.

AND A GAME RECORDED BEFORE THIS NAMES AN ID NOBODY IS OFFERED ANY MORE. It is translated on read
and the file is never rewritten: the stored decision stays as written, the token does not move,
and the only evidence is what the session reports. The translation is exact -- same fields, only
the route's order free, and exactly one match -- which is sound because the two reach the same
position, and that is the last claim below.

See `docs/architecture/board_engine_seam_review_and_plan.md`, finding 6 and step 3.
"""

from __future__ import annotations

import collections
import dataclasses

import pytest

import pilgrim.rules.sow_routes as sow_routes
import pilgrim.rules.transition as transition
from pilgrim.io.scenarios import load_scenario
from pilgrim.io.transcript import (
    KIND_ACTION,
    Decision,
    Session,
    _plain,
    _under_the_older_spelling,
    position_at,
)
from pilgrim.model.actions import EndTurnAction, FullTurnAction, action_id
from pilgrim.rules.sow_routes import (
    cloisters_candidate_placements,
    cloisters_route_variants,
    combined_kogge_cloisters_route_variants,
    kogge_cloisters_candidate_placements,
    kogge_sow_routes,
    normal_sow_routes,
    route_requires_kogge,
    valid_cloisters_omissions,
    walks_reaching,
)
from pilgrim.rules.sow_routes import (
    cloisters_actual_placements_after_omission as after_omission,
)
from pilgrim.rules.transition import apply_action, legal_actions

A_BOARD = "scenarios/deep_round_eighteen_seed_seven_two_player_001.json"

# HOW FAR THE GENERATORS ARE SWEPT. Six is one past the deepest pick-up either corpus reaches,
# which is five. The counts below are of the whole sweep, so they move if the board graph changes
# -- which is the point of asserting them rather than a floor.
PICKED_UP = range(1, 7)


@pytest.fixture(scope="module")
def board():
    return load_scenario(A_BOARD).config.board


def _by_outcome(variants):
    groups = collections.defaultdict(list)
    for one in variants:
        groups[(tuple(sorted(one.route)), one.omitted_location)].append(one.route)
    return groups


def test_the_offered_route_variants_hold_one_spelling_of_each_outcome(board) -> None:
    """Falsified by two offers that differ only in the order of the route they kept.

    EXHAUSTIVELY OVER THE BOARD, which no position can do: these are every origin and every
    pick-up the generators answer for, so a graph change that opened a new cycle would fail here
    rather than waiting for a position to be played that happens to show it.
    """
    for origin in range(len(board.positions)):
        for picked_up in PICKED_UP:
            for name, generator in (
                ("cloisters", cloisters_route_variants),
                ("kogge and cloisters", combined_kogge_cloisters_route_variants),
            ):
                variants = generator(origin=origin, picked_up=picked_up, board=board)
                spelled_twice = {
                    key: orders
                    for key, orders in _by_outcome(variants).items()
                    if len(set(orders)) > 1
                }
                assert not spelled_twice, (
                    "%s offers one outcome under two spellings from %d with %d picked up: %s"
                    % (name, origin, picked_up, dict(list(spelled_twice.items())[:2]))
                )


def test_where_the_walks_themselves_come_back_on_their_own_placements(board) -> None:
    """Falsified by the measurements that say which sows need one spelling, and when.

    THE GENERATORS STILL RETURN EVERY WALK and must: `walks_reaching` is built on them, and a
    wheel asks for the walk a tile at a time. So what is counted here is how much of their output
    is a second order of placements already walked -- which is how much the OFFER lists had to
    collapse, and where.

    A PLAIN WALK'S PLACEMENTS DETERMINE ITS ORDER UP TO SIX ACOLYTES. The ring runs one way and
    the spokes run inward, so there is exactly one way to visit a given set of tiles -- which is
    why the committed corpus, whose deepest sow is five, shows second spellings only under the
    Cloisters. FROM SEVEN THE RING COMES BACK ON ITSELF: 1, then 8, then 20. A stack that large
    belongs to a late-game position, and finding 6 found its groups with no tile given up there.

    THE KOGGE OPENS THE CITY SPOKES BOTH WAYS from the first acolyte, because that puts cycles in
    the graph: 624 of the 1,612 walks it allows up to six are a second order, and 13,082 of the
    17,708 that actually REQUIRE the Kogge up to nine. That last number is the one that says
    plainly why the offers are deduped at all, because the corpus witnesses none of it: its
    Kogge-only sows happen to have one order each.

    EVERY NUMBER HERE IS THE REASON FOR A LINE OF CODE, which is why they are asserted rather
    than bounded. A sow that starts collapsing where it did not before needs somebody to look.
    """
    shallow = {}
    for name, generator in (("plain", normal_sow_routes), ("kogge", kogge_sow_routes)):
        walks = spellings = 0
        for origin in range(len(board.positions)):
            for picked_up in PICKED_UP:
                routes = generator(origin=origin, picked_up=picked_up, board=board)
                walks += len(routes)
                by_placements = collections.Counter(tuple(sorted(one)) for one in routes)
                spellings += sum(count - 1 for count in by_placements.values())
        shallow[name] = (walks, spellings)
    assert shallow == {"plain": (158, 0), "kogge": (1612, 624)}, shallow

    deeper = {}
    for picked_up in (7, 8, 9):
        walks = spellings = 0
        for origin in range(len(board.positions)):
            routes = normal_sow_routes(origin=origin, picked_up=picked_up, board=board)
            walks += len(routes)
            by_placements = collections.Counter(tuple(sorted(one)) for one in routes)
            spellings += sum(count - 1 for count in by_placements.values())
        deeper[picked_up] = (walks, spellings)
    assert deeper == {7: (60, 1), 8: (78, 8), 9: (108, 20)}, deeper

    required = duplicated = 0
    for origin in range(len(board.positions)):
        for picked_up in range(1, 10):
            routes = [
                one
                for one in kogge_sow_routes(origin=origin, picked_up=picked_up, board=board)
                if route_requires_kogge(origin=origin, route=one, board=board)
            ]
            required += len(routes)
            by_placements = collections.Counter(tuple(sorted(one)) for one in routes)
            duplicated += sum(count - 1 for count in by_placements.values())
    assert (required, duplicated) == (17708, 13082), (required, duplicated)

def test_no_walk_stopped_being_walkable(board) -> None:
    """Falsified by a wheel that cannot reach an offer a player could have walked to.

    THIS IS THE HALF OF THE CHANGE THAT COULD BREAK A GAME. Dropping a spelling is only safe
    while the walks that produced it still lead somewhere: a player clicks tiles in an order, and
    if the order they clicked was the retired spelling's, the wheel must still arrive at the
    surviving offer.

    SO IT IS COMPLETENESS AND NOT SOUNDNESS. Checking that every walk `walks_reaching` returns
    does leave the right placements would pass on a function that returned one walk and dropped
    the rest -- which is the bug. Every walk the generators allow is gathered here first, grouped
    by the outcome it leaves, and the surviving spelling must report that whole group.
    """
    checked = 0
    for origin in range(len(board.positions)):
        for picked_up in PICKED_UP:
            for with_kogge, candidates, generator in (
                (False, cloisters_candidate_placements, cloisters_route_variants),
                (
                    True,
                    kogge_cloisters_candidate_placements,
                    combined_kogge_cloisters_route_variants,
                ),
            ):
                # EVERY WALK THE ENGINE ALLOWS, AND WHAT EACH ONE LEAVES. This is the question
                # `walks_reaching` answers in reverse, built here from the generators it is built
                # on so the two cannot agree by sharing a mistake.
                walks_by_outcome: dict[tuple, set[tuple[int, ...]]] = collections.defaultdict(set)
                for walk in candidates(origin=origin, picked_up=picked_up, board=board):
                    for index, location in valid_cloisters_omissions(
                        origin=origin, candidate_placements=walk, board=board
                    ):
                        kept = after_omission(walk, omitted_index=index)
                        walks_by_outcome[(tuple(sorted(kept)), location)].add(walk)

                for one in generator(origin=origin, picked_up=picked_up, board=board):
                    outcome = (tuple(sorted(one.route)), one.omitted_location)
                    reached = set(
                        walks_reaching(
                            origin=origin,
                            route=one.route,
                            omitted_location=one.omitted_location,
                            board=board,
                            with_kogge=with_kogge,
                        )
                    )
                    assert reached == walks_by_outcome[outcome], (
                        "the walks reaching %r from %d are not the walks that leave it: "
                        "missing %s, invented %s"
                        % (
                            one.route,
                            origin,
                            sorted(walks_by_outcome[outcome] - reached)[:3],
                            sorted(reached - walks_by_outcome[outcome])[:3],
                        )
                    )
                    checked += 1
    assert checked > 600, "too few outcomes were checked to mean anything: %d" % checked


def test_a_plain_sow_reports_every_order_of_its_placements_too(board) -> None:
    """Falsified by a plain offer that only answers for the walk it was spelled with.

    THE PLAIN BRANCH IS THE ONE THE CORPUS CANNOT REACH. Up to six acolytes a plain walk's
    placements determine its order, so every set has exactly one walk and a matcher reading the
    order looks right. From seven the ring comes back on itself and the two part company: the
    offer keeps one order, and a player who walked the other must still arrive at it.

    SWEPT TO NINE FOR THAT REASON, and the Kogge board too, where the City spokes make second
    orders from the first acolyte.
    """
    checked = thicker = 0
    for with_kogge, generator in ((False, normal_sow_routes), (True, kogge_sow_routes)):
        for origin in range(len(board.positions)):
            for picked_up in range(1, 10):
                walks = generator(origin=origin, picked_up=picked_up, board=board)
                by_placements: dict[tuple, set[tuple[int, ...]]] = collections.defaultdict(set)
                for walk in walks:
                    by_placements[tuple(sorted(walk))].add(walk)
                for placements, every in by_placements.items():
                    reported = set(
                        walks_reaching(
                            origin=origin,
                            route=sorted(placements),
                            omitted_location=None,
                            board=board,
                            with_kogge=with_kogge,
                        )
                    )
                    assert reported == every, (
                        "the walks reaching %r from %d are not every order of it: missing %s, "
                        "invented %s"
                        % (
                            placements,
                            origin,
                            sorted(every - reported)[:3],
                            sorted(reported - every)[:3],
                        )
                    )
                    checked += 1
                    thicker += len(every) > 1
    assert thicker > 100, (
        "no set of placements had two orders, so this swept nothing it was written for: %d of %d"
        % (thicker, checked)
    )


@pytest.mark.slow
def test_the_offers_from_one_origin_hold_one_spelling_each(board) -> None:
    """Falsified by removing the deduplication the corpus cannot witness.

    THE CORPUS WITNESSES THE CLOISTERS AND NOTHING ELSE. Its Kogge-only sows happen to have one
    order of placements each, and its deepest sow is five acolytes, so neither the Kogge-only nor
    the plain deduplication in `_legal_sow_routes_for_origin` fails a single committed scenario
    when taken out. Both are still doing work -- 13,082 of 17,708 Kogge routes and 20 of 108
    plain walks at nine acolytes -- so they are held here instead, where the question can be put
    directly.

    PICKED UP IS AN ARGUMENT AND NOT A READING OF THE BOARD, which is what makes this possible:
    the route options are generated from an origin and a count, so a stack of nine can be asked
    about in a position that holds three.

    IN THE SLOW LANE, because asking for nine acolytes from every origin generates a quarter of a
    million route options and takes most of a minute. It is the price of covering the two sows the
    corpus cannot witness at all.
    """
    scenario = load_scenario("scenarios/playtest/kogge_and_cloisters_2p.json")
    spelled_twice = []
    counted = 0
    for origin in range(len(board.positions)):
        for picked_up in range(1, 10):
            options = transition._legal_sow_routes_for_origin(
                scenario.state, scenario.config, origin=origin, picked_up=picked_up
            )
            seen: dict[tuple, tuple[int, ...]] = {}
            for option in options:
                counted += 1
                key = (
                    tuple(sorted(option.route)),
                    option.omitted_location,
                    option.building_id,
                    option.source,
                    option.secondary_building_id,
                    option.secondary_source,
                )
                if key in seen and seen[key] != option.route:
                    spelled_twice.append((origin, picked_up, seen[key], option.route))
                seen.setdefault(key, option.route)
    assert not spelled_twice, (
        "%d sow options offer one set of placements under two orders: %s"
        % (len(spelled_twice), spelled_twice[:5])
    )
    assert counted > 10_000, "too few options were generated to mean anything: %d" % counted

def _without_the_dedupe(monkeypatch) -> None:
    """Put the engine back to spelling every order, so the removals can be named.

    THE COUNTERFACTUAL IS THE ONLY WAY TO NAME THEM. "Every removed offer has a surviving twin"
    is a claim about offers that no longer exist, so they have to be generated -- and rebuilding
    them by permuting the survivors' routes is not the same thing: two of the 964 permutations
    the board allows were never offered, because that order of them does not require the Kogge
    and so is a Cloisters turn rather than a Kogge one. The engine's own list before the dedupe
    is exact; a reconstruction is close.
    """
    monkeypatch.setattr(
        sow_routes,
        "route_variant_key",
        lambda variant: (variant.route, variant.omitted_location),
    )
    monkeypatch.setattr(transition, "one_spelling_per_outcome", tuple)


def _offers(scenario):
    return [
        one
        for one in legal_actions(scenario.state, scenario.config)
        if isinstance(one, FullTurnAction)
    ]


@pytest.mark.corpus_pin
@pytest.mark.parametrize(
    "glob_pattern,before,after",
    # 5400/4770 to 5455/4825 when the Wagon Yard's free hire became any live building: 55 more
    # offers before the second spellings are dropped and the same 55 after, because a free hire is
    # not a second spelling of a paid one -- it is a different turn with a different cost.
    #
    # 5528/4898 to 5532/4902 with the two Confession Box scenarios for the round end's flat
    # price: four more offers before the second spellings are dropped and the same four after,
    # because neither scenario turns on a sow at all.
    #
    # AND 5532/4902 TO 5547/4917 with the three Ordination scenarios for the
    # Bank-before-Mill order: fifteen more offers before the second spellings are dropped
    # and the same fifteen after, because paying in silver is a different turn and not a
    # second spelling of paying in wheat.
    #
    # AND 5547/4917 TO 5567/4937 with the three row-four scenarios -- a stocked Abbey, an empty
    # one, and rows 4 and 6 in one move. Twenty more offers before the second spellings are
    # dropped and the same twenty after, because which Alms rows a turn crosses is not a spelling
    # of a sow: the question those scenarios exist for is a committed step, taken after the turn
    # the sow belongs to has already been chosen.
    # AND 5567/4937 TO 5563/4933 when the Scriptorium and the Customs House became passive: the
    # four declined twins left the corpus, and the playtest corpus holds neither building so its
    # pair does not move.
    # AND 5563/4933 TO 5557/4927 when the Customs House finished becoming passive: the six
    # Taxation turns without the majority, three in each of the two Customs House positions,
    # which the passive swap could not reach because the majority gives the turn a second step
    # and so the carried turn was never equal to the one it replaced. Both figures move by the
    # same six -- every one of them was a distinct spelling already.
    # AND 5557/4927 TO 5554/4924 WHEN THE TURNS WERE ENUMERATED ONCE. The Scriptorium had the Customs House's
    # leak and nobody had seen it: `scriptorium_taxation_majority_other_tiles_001` offered its
    # three Taxation turns without the extra acolyte beside the nine with it. A passive building
    # is counted before the turns are made now, so the weaker turn is never made. Both figures
    # move by the same three, and the playtest corpus holds no Scriptorium.
    [("scenarios/*.json", 5554, 4924), ("scenarios/playtest/*.json", 2616, 2284)],
)
def test_the_offer_lists_lose_the_second_spellings_and_nothing_else(
    monkeypatch, glob_pattern: str, before: int, after: int
) -> None:
    """Falsified by removing an offer that was not a second spelling, or by keeping one.

    THE SET DIFFERENCE AND NOT THE COUNT. A change that dropped 630 offers and added 630 others
    would pass on arithmetic alone, so every removed offer is checked to have a survivor with its
    placements, and every surviving offer is checked to have been offered before.
    """
    import glob

    paths = sorted(glob.glob(glob_pattern))
    counted_before = counted_after = 0
    for path in paths:
        scenario = load_scenario(path)
        with pytest.MonkeyPatch.context() as patched:
            _without_the_dedupe(patched)
            was = _offers(load_scenario(path))
        now = _offers(scenario)
        counted_before += len(was)
        counted_after += len(now)

        kept = {action_id(one): one for one in now}
        was_by_id = {action_id(one): one for one in was}
        assert set(kept) <= set(was_by_id), (
            "the dedupe invented an offer at %s: %s"
            % (path, sorted(set(kept) - set(was_by_id))[:3])
        )
        for one_id, one in was_by_id.items():
            if one_id in kept:
                continue
            twin = [
                other
                for other in now
                if tuple(sorted(other.route)) == tuple(sorted(one.route))
                and dataclasses.replace(other, route=one.route) == one
            ]
            assert len(twin) == 1, (
                "a removed offer at %s has %d survivors with its placements: %r"
                % (path, len(twin), one.route)
            )
    assert (counted_before, counted_after) == (before, after), (
        (counted_before, counted_after)
    )


@pytest.mark.slow
def test_every_offer_the_engine_stopped_spelling_reaches_the_same_position(monkeypatch) -> None:
    """Falsified by a removed offer that was not the same turn after all.

    THIS IS WHAT MAKES THE WHOLE STEP SOUND, and it is the claim the step 1 guard used to carry:
    the 212 groups it pinned were acceptable precisely because whichever of them the board sent,
    the game arrived in the same place. The count is gone, so the claim lives here -- over all
    962, not over the 212 that happened to share every answer.

    THE POSITION AFTER THE TURN AND AFTER ENDING IT, because a turn that leaves the same board
    but a different turn progress is not the same turn.
    """
    import glob

    compared = 0
    for path in sorted(glob.glob("scenarios/*.json")) + sorted(
        glob.glob("scenarios/playtest/*.json")
    ):
        scenario = load_scenario(path)
        with pytest.MonkeyPatch.context() as patched:
            _without_the_dedupe(patched)
            was = _offers(load_scenario(path))
        now = _offers(scenario)
        kept = {action_id(one) for one in now}
        by_placements = collections.defaultdict(list)
        for one in now:
            by_placements[tuple(sorted(one.route))].append(one)

        for gone in was:
            if action_id(gone) in kept:
                continue
            twins = [
                other
                for other in by_placements[tuple(sorted(gone.route))]
                if dataclasses.replace(other, route=gone.route) == gone
            ]
            assert len(twins) == 1
            landed = set()
            for one in (gone, twins[0]):
                taken = apply_action(scenario.state, one, scenario.config)
                ended = apply_action(taken.state, EndTurnAction(), scenario.config)
                landed.add(repr(ended.state))
            assert len(landed) == 1, (
                "a removed spelling reaches a different position at %s: %r against %r"
                % (path, gone.route, twins[0].route)
            )
            compared += 1
    assert compared == 962, "the removed offers are no longer 962: %d" % compared


def _a_game_whose_next_sow_lost_a_spelling():
    """A played game, stopped where one offered turn is a spelling the dedupe retired.

    A PLAYED GAME AND NOT A SCENARIO, because a transcript's setup is a generated position and
    the thing under test is a FILE: it has to be one a player could have saved. The game is
    played until a position offers a turn whose second spelling the engine used to offer too --
    the Cloisters has to be in play for that, which is why this takes a few dozen decisions.
    """
    import random

    from pilgrim.io.transcript import KIND_TURN_STEP

    # SEEDED PLAY AND NOT THE FIRST OPTION ON EVERY LIST, which does not get here: the Cloisters
    # has to be hired and then sown with, and this game reaches that at its 129th decision.
    #
    # IT USED TO BE THE SIXTY-FIRST, and the walk is longer because the game is different: the
    # neutral groups move at a season end now, so this seeded game parts company with the old one
    # at its first season and takes a different route to the same kind of position. The number is
    # a property of one seeded walk and not of the rule -- what is pinned is that the walk finds
    # a witness, which is why the bound is generous rather than snug.
    rng = random.Random(3)
    session = Session.start(player_count=2, seed=1234)
    for _ in range(200):
        now = _offers(session)
        with pytest.MonkeyPatch.context() as patched:
            _without_the_dedupe(patched)
            was = _offers(session)
        kept = {action_id(one) for one in now}
        for gone in was:
            if action_id(gone) in kept:
                continue
            twin = [one for one in now if dataclasses.replace(one, route=gone.route) == gone]
            if len(twin) == 1:
                return session, gone, twin[0]
        legal = session.legal()
        steps = legal[KIND_TURN_STEP]
        pool = steps or legal[KIND_ACTION]
        if not pool:
            break
        chosen = pool[0] if steps else rng.choice(pool)
        session.decide(KIND_TURN_STEP if steps else KIND_ACTION, chosen["decision_id"])
    raise AssertionError("no position in this game offered a turn whose spelling was retired")


def _recorded(session, action, **overrides):
    """This game's transcript with one more decision on the end, naming `action`."""
    decision = Decision(
        kind=KIND_ACTION,
        decision_id=overrides.get("decision_id", action_id(action)),
        seat=session.state.active_player.name.lower(),
        fields=overrides.get("fields", _plain(dataclasses.asdict(action))),
    )
    return session.transcript.with_decision(decision)


def test_a_game_recorded_before_the_change_replays_to_the_same_position() -> None:
    """Falsified by a save that stops opening, or opens into a different game.

    THE ID IS RETIRED AND THE TURN IS NOT. A transcript names the spelling that was offered when
    it was written; the engine no longer offers that id, and refusing the file would be this
    change reaching back and spoiling somebody's record of a game they played.

    THE POSITION IS THE TEST AND NOT THE ID. The translated decision must land exactly where the
    surviving spelling lands, which is sound because the two are the same turn -- held over all
    962 above.
    """
    session, gone, twin = _a_game_whose_next_sow_lost_a_spelling()
    taken = len(session.transcript.decisions)

    older = Session(_recorded(session, gone))
    current = Session(_recorded(session, twin))
    assert repr(older.state) == repr(current.state), (
        "the retired spelling replays to a different position than the one that survived"
    )
    assert older.older_spellings == (taken,), (
        "the session did not report which decision it read under the older spelling: %s"
        % (older.older_spellings,)
    )
    assert current.older_spellings == (), (
        "a transcript naming the surviving spelling was reported as translated"
    )
    # AND `position_at` READS IT THE SAME WAY, because it is the same file and the same claim.
    assert repr(position_at(_recorded(session, gone))) == repr(current.state)


def test_the_file_is_not_rewritten_and_its_token_does_not_move() -> None:
    """Falsified by a read that edits the record it was given.

    THE TOKEN IS A DIGEST OF THE TRANSCRIPT, so a translation that touched the stored decision
    would move it -- and a client that quoted the old token would be told the game had moved on
    when nothing had happened but a file being opened.
    """
    session, gone, _twin = _a_game_whose_next_sow_lost_a_spelling()
    transcript = _recorded(session, gone)

    before, written = transcript.token(), transcript.to_json()
    reopened = Session(transcript)

    assert reopened.transcript.token() == before, "reading the file moved its token"
    assert reopened.transcript.to_json() == written, "reading the file rewrote it"
    assert reopened.transcript.decisions[-1].decision_id == action_id(gone), (
        "the stored decision was replaced with the spelling the engine now offers"
    )


def test_a_decision_that_is_not_the_same_turn_is_refused() -> None:
    """Falsified by a translation that guesses.

    THE ROUTE'S ORDER IS THE ONLY THING FREE. A stored decision differing anywhere else is a turn
    this engine does not offer, and resolving it to the nearest thing would turn a loud failure
    into a game nobody played.

    THE FOUR WAYS IT CAN GO WRONG are each refused: an id that matches nothing, no stored fields
    to match on, fields that differ somewhere other than the route, and -- the one that needs the
    engine put back the way it was -- two offers that both match.
    """
    session, gone, _twin = _a_game_whose_next_sow_lost_a_spelling()

    with pytest.raises(LookupError):
        Session(_recorded(session, gone, decision_id="nothing like an id", fields={}))

    # NO STORED FIELDS, PUT TO THE FUNCTION. Through a replay this would pass on a KeyError as
    # readily as on the refusal, because KeyError IS a LookupError -- so the claim is that the
    # function declines to translate, not merely that something was raised somewhere.
    assert _under_the_older_spelling(
        _offers(session),
        Decision(kind=KIND_ACTION, decision_id="retired", seat="player_one", fields={}),
        action_id,
    ) is None, "a stored decision with no fields was translated from its id alone"
    with pytest.raises(LookupError):
        Session(_recorded(session, gone, fields={}))

    # A FIELD THAT IS NOT THE ROUTE, PUT TO THE FUNCTION DIRECTLY, because no position can ask it.
    # A set of placements never identifies one offer -- the shallowest here is shared by 45 turns,
    # since one sow supports every duty and resolution it reaches -- so a translation that ignored
    # the other fields would always find several and be refused for being ambiguous instead. That
    # is a different guard passing for a different reason, and would leave this one proving
    # nothing. Handed a list of ONE offer, the question is only whether the fields are compared.
    alone = next(one for one in _offers(session) if one.sow_route_omitted_location is not None)
    elsewhere = dict(_plain(dataclasses.asdict(alone)))
    elsewhere["selected_duty"] = (elsewhere.get("selected_duty") or 0) + 1
    assert _under_the_older_spelling(
        [alone],
        Decision(kind=KIND_ACTION, decision_id="retired", seat="player_one", fields=elsewhere),
        action_id,
    ) is None, "a stored decision differing outside the route was translated anyway"
    # AND THE SAME ONE OFFER WITH ITS OWN FIELDS IS TRANSLATED, so the refusal above is the
    # comparison and not the list being too short to match anything.
    assert _under_the_older_spelling(
        [alone],
        Decision(
            kind=KIND_ACTION,
            decision_id="retired",
            seat="player_one",
            fields=_plain(dataclasses.asdict(alone)),
        ),
        action_id,
    ) is alone

    # AND TWO THAT BOTH MATCH, which cannot happen while the engine keeps one spelling -- so the
    # engine is put back to offering both, and the same stored decision must be refused rather
    # than resolved to whichever came first.
    with pytest.MonkeyPatch.context() as patched:
        _without_the_dedupe(patched)
        ambiguous = Session(session.transcript)
        both = [
            one for one in ambiguous.offered_actions()
            if isinstance(one, FullTurnAction)
            and dataclasses.replace(one, route=gone.route) == gone
        ]
        assert len(both) == 2, (
            "the counterfactual does not offer two spellings of this turn, so ambiguity is not "
            "witnessed here: %d" % len(both)
        )
        stored = dict(_plain(dataclasses.asdict(gone)))
        with pytest.raises(LookupError):
            Session(_recorded(session, gone, decision_id="retired", fields=stored))
