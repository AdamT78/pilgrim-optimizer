"""The timeline the rulebook prints, offered beside the one the dice give.

WHAT "DETERMINISTIC" MEANS HERE is the thing to hold on to: the schedule, and nothing else. Which
twelve buildings are dealt and in which rounds they and the pilgrimage sites arrive. The duty
tiles, the counters on them and everything else the seed decides are still the seed's -- a game
is deterministic in the sense a player means it, not in the sense a test does.
"""
from __future__ import annotations

import pathlib

import pytest

from pilgrim.io.transcript import Setup, Transcript
from pilgrim.setup.generator import SUPPORTED_PLAYER_COUNTS, generate_setup_scenario

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: The rulebook's sixteen rows, as buildings against the round they become available in.
PRINTED = {
    "chapel": 3, "well": 4, "quarry": 5, "mint": 6,
    "stone_yard": 9, "grain_store": 10, "cloisters": 11, "indulgences": 12,
    "mill": 16, "pulpit": 17, "kogge": 18, "wagon_yard": 19,
}
#: And its four pilgrimage sites.
SITES = {"site_1": 1, "site_2": 7, "site_3": 14, "site_4": 20}


def _dig(blob, key):
    """The generated scenario nests its metadata; this finds one key wherever it was put."""
    if isinstance(blob, dict):
        if key in blob:
            return blob[key]
        for value in blob.values():
            found = _dig(value, key)
            if found is not None:
                return found
    return None


def _live_rounds(scenario) -> dict[str, int]:
    grouped = _dig(scenario, "building_live_rounds") or {}
    flat: dict[str, int] = {}
    for rows in grouped.values():
        if isinstance(rows, dict):
            flat.update(rows)
    return flat


@pytest.mark.parametrize("seed", [0, 77, 1234, 2 ** 31 - 1])
@pytest.mark.parametrize("player_count", SUPPORTED_PLAYER_COUNTS)
def test_the_printed_timeline_is_dealt_whatever_the_seed(seed, player_count):
    """Falsified by a seed that changes the deal, which is the whole of what the flag promises.

    ASKED AT FOUR SEEDS AND EVERY TABLE SIZE, because "deterministic" is a claim about all of
    them. One seed would prove the deal happens; it would not prove the seed is not reaching it.
    """
    scenario = generate_setup_scenario(
        player_count=player_count, seed=seed, deterministic=True)
    assert _live_rounds(scenario) == PRINTED, (
        "seed %d at %d players deals a timeline that is not the printed one: %s"
        % (seed, player_count, _live_rounds(scenario)))
    assert _dig(scenario, "pilgrimage_rounds") == SITES, (
        "the pilgrimage sites do not fall where the rulebook prints them: %s"
        % _dig(scenario, "pilgrimage_rounds"))


def test_the_schedule_is_four_equal_rolls_rather_than_four_written_rounds():
    """Falsified by spelling the rounds out, which is a second copy of the offsets table.

    THE ROUNDS ARE NORMALISED AGAINST THE NW ROLL -- `pilgrimage_rounds_from_rolls` subtracts it
    from all four -- so what survives is each roll's difference from NW, and the printed schedule
    is every difference at zero. Writing 1 / 7 / 14 / 20 into the constant instead would agree
    with `_PILGRIMAGE_OFFSETS` right up until somebody changed one of them, and then two tables
    would disagree with nothing saying which was right.

    SO THE CONSTANT IS ROLLS AND THE GUARD IS ROUNDS. The test above pins what comes out; this
    one pins that it came out rather than being typed in.
    """
    from pilgrim.setup.timeline import (
        DETERMINISTIC_PILGRIMAGE_ROLLS,
        PILGRIMAGE_ROLL_KEYS,
        pilgrimage_rounds_from_rolls,
    )
    rolls = DETERMINISTIC_PILGRIMAGE_ROLLS
    assert set(rolls) == set(PILGRIMAGE_ROLL_KEYS), "a corner is missing a roll: %s" % rolls
    assert len(set(rolls.values())) == 1, (
        "the printed schedule is four EQUAL rolls and these differ: %s" % rolls)
    # AND THE VALUE ITSELF DOES NOT MATTER, which is worth measuring rather than asserting.
    for value in (1, 3, 6):
        assert pilgrimage_rounds_from_rolls(
            {key: value for key in PILGRIMAGE_ROLL_KEYS}) == SITES, (
            "four rolls of %d do not give the printed rounds, so the schedule is not 'the dice "
            "came out level' after all" % value)


def test_the_seed_still_decides_everything_the_timeline_is_not():
    """Falsified by a flag that fixes the whole setup, which is not what was asked for.

    Two deterministic games at different seeds are the same twelve buildings in the same rounds
    and a different wheel. A flag that froze the duty tiles too would make every deterministic
    game the same game, and there would be nothing left for the seed beside it to mean.
    """
    one = generate_setup_scenario(player_count=2, seed=1234, deterministic=True)
    two = generate_setup_scenario(player_count=2, seed=77, deterministic=True)
    assert _live_rounds(one) == _live_rounds(two) == PRINTED
    assert one["duty_tiles"] != two["duty_tiles"], (
        "two deterministic games at different seeds have the same duty wheel, so the seed has "
        "stopped meaning anything")


def test_a_fixed_timeline_leaves_the_wheel_exactly_where_the_dice_would_have():
    """Falsified by drawing the wheel after the timeline is chosen.

    A DETERMINISTIC GAME AND A ROLLED ONE AT THE SAME SEED SHOULD DIFFER IN THE TIMELINE AND
    NOWHERE ELSE, and what makes that true is the ORDER: the duty tiles and their counters are
    dealt before the timeline is decided, so the branch cannot reach them.

    THIS GUARD USED TO CLAIM SOMETHING ELSE AND A MUTATION DISPROVED IT. The generator drew the
    shuffle and the rolls either way and discarded them when the timeline was fixed, with a
    comment about keeping the rng aligned; skipping them entirely changed nothing and broke no
    guard, because the wheel had already been dealt. The apparatus went and the real protection
    -- that nothing draws after the branch -- is asserted below, where it can fail.
    """
    fixed = generate_setup_scenario(player_count=2, seed=1234, deterministic=True)
    rolled = generate_setup_scenario(player_count=2, seed=1234)
    assert fixed["duty_tiles"] == rolled["duty_tiles"], (
        "the printed timeline moved the duty wheel, so something the flag decides is being "
        "drawn before the wheel is")
    assert _live_rounds(fixed) != _live_rounds(rolled) or _live_rounds(rolled) == PRINTED, (
        "seed 1234 happens to roll the printed timeline, so this comparison proves nothing -- "
        "pick another seed")


def test_nothing_is_drawn_from_the_seed_after_the_timeline_is_chosen():
    """Falsified by a draw added below the branch, which the comparison above cannot see.

    THE PROPERTY IS ABOUT ORDER AND SO IS THE GUARD. A new `rng` call placed after the
    deterministic branch would be made in a rolled game and skipped in a fixed one, and from
    then on the two would diverge in whatever it decided -- silently, because both games would
    still look entirely plausible and the duty wheel comparison above would still pass.

    READ AS TEXT, because what is being asked is where a line sits rather than what it computes.
    """
    src = (ROOT / "pilgrim" / "setup" / "generator.py").read_text(encoding="utf-8")
    at = src.index("def generate_setup_scenario(")
    body = src[at:src.index("\ndef ", at + 1)]
    branch = body.index("    if deterministic:")
    after = body[branch:]
    # The branch's own two draws are in its `else`; anything further down is the new one.
    tail = after[after.index("        pilgrimage_rolls = generate_pilgrimage_rolls(rng)"):]
    drawn = [line for line in tail.split("\n")
             if "rng" in line and not line.strip().startswith("#")]
    assert drawn == ["        pilgrimage_rolls = generate_pilgrimage_rolls(rng)"], (
        "something draws from the seed after the timeline is chosen, so a deterministic game "
        "and a rolled one at one seed now differ in more than the timeline:\n  %s"
        % "\n  ".join(drawn[1:]))


def test_the_save_carries_the_choice_and_a_flipped_one_does_not_regenerate():
    """Falsified by leaving the flag out of the save, which replays into a different game.

    `regenerates()` asks whether the seed still produces the position stored beside it, and that
    question has no answer unless the save says which timeline it was dealt from. A file that
    lost the flag would regenerate a rolled game from a deterministic save's seed, and the
    positions would differ in twelve buildings with nothing having gone visibly wrong.

    SO THE FLIP IS THE TEST. That the right flag regenerates is necessary and weak; that the
    wrong one does NOT is the claim worth having.
    """
    scenario = generate_setup_scenario(player_count=2, seed=1234, deterministic=True)
    setup = Setup(2, 1234, scenario, True)
    assert setup.regenerates(), "a deterministic setup does not regenerate from its own seed"
    flipped = Setup(2, 1234, scenario, False)
    assert not flipped.regenerates(), (
        "the same scenario regenerates with the flag off, so the flag is not reaching the "
        "generator and a save could lose it without anything noticing")

    said = Transcript(setup=setup).to_json()
    assert said["setup"]["deterministic"] is True, "the save does not carry the choice"
    assert Transcript.from_json(said).setup.deterministic is True, "it does not survive the trip"


def test_a_save_written_before_this_existed_reads_as_rolled():
    """Falsified by making an old file ambiguous rather than old.

    Every save written before the rulebook's timeline was offered was dealt from the dice, so a
    missing key has exactly one meaning. Defaulting the other way, or refusing the file, would
    both be worse answers to a question that is not actually open.
    """
    scenario = generate_setup_scenario(player_count=2, seed=1234)
    said = Transcript(setup=Setup(2, 1234, scenario)).to_json()
    del said["setup"]["deterministic"]
    back = Transcript.from_json(said)
    assert back.setup.deterministic is False
    assert back.setup.regenerates(), "an old save no longer regenerates from its own seed"
