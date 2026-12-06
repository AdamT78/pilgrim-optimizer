"""The board's frame names engine reasons, and this is the only lane that can check it.

WHY THE GUARD LIVES HERE AND NOT BESIDE THE OTHER BOARD TESTS. `tests/action_board/` runs under
whatever Python the laptop has, with `--noconftest`, and cannot import the engine -- that is the
whole reason the capture tool is a separate script. So the template can spell a reason any way it
likes and nothing over there would notice. This lane has the engine, so it reads the template as
text and holds the two together from the engine's side.
"""

from __future__ import annotations

import pathlib
import re

from pilgrim.rules.buildings import BUILDING_ABILITY_REASONS, BuildingAbilityReason

TEMPLATE = (
    pathlib.Path(__file__).resolve().parents[1]
    / "ui"
    / "board_v2"
    / "action_board"
    / "action_board_v2.html.tmpl"
)

# The frame answers to these three by name. The rest it answers to by shape -- a donated building
# has no terms, one that has not arrived counts down, and an unaffordable hire keeps its price and
# loses its gold -- so they are deliberately not listed here.
NAMED_IN_THE_FRAME = {
    "BUILDING_REASON_USED": BuildingAbilityReason.ALREADY_USED,
    "BUILDING_REASON_IN_EFFECT": BuildingAbilityReason.EFFECT_APPLIES_FOR_REST_OF_TURN,
    "BUILDING_REASON_NO_MERCHANT_RESOURCE": BuildingAbilityReason.MERCHANT_RESOURCE_NONE,
}


def _declared(name: str) -> str:
    """Read `var NAME = "value";` from the template, the way the board's own guards read one."""
    match = re.search(r'^var %s = "([^"]*)";$' % re.escape(name), TEMPLATE.read_text(), re.M)
    assert match, f"the template no longer declares {name} on a line of its own"
    return match.group(1)


def test_every_reason_the_frame_names_is_a_reason_the_engine_emits() -> None:
    """A STRING THAT IS NOT A REASON IS A BRANCH THAT NEVER RUNS, and it would look like working
    code forever: the frame would simply fall through to the hire line, which is the exact bug
    this naming was introduced to fix.

    Falsify: misspell one of the three; point one at a reason the enum does not declare; delete a
    member from BuildingAbilityReason without changing the page.
    """
    for name, reason in NAMED_IN_THE_FRAME.items():
        value = _declared(name)
        assert value == reason.value, (
            f"{name} is {value!r} and the engine's {reason.name} is {reason.value!r}"
        )
        assert value in {member.value for member in BUILDING_ABILITY_REASONS}


def test_the_frame_does_not_name_a_reason_the_recorder_never_sends() -> None:
    """THE THREE WINDOW REASONS BELONG TO A PROJECTION THIS COLUMN CANNOT DRAW. MID_SOW,
    END_OF_TURN_NOT_REACHED and BEGINNING_OF_TURN_PASSED describe three turn windows at once and
    `building_ability_windows()` answers them; `capture_building_state.py` records the position
    only, so a branch for one of them in the frame would be dead code that reads as live.

    Falsify: add a MID_SOW branch to the frame without teaching the recorder to send it.
    """
    source = TEMPLATE.read_text()
    window_only = (
        BuildingAbilityReason.MID_SOW,
        BuildingAbilityReason.END_OF_TURN_NOT_REACHED,
        BuildingAbilityReason.BEGINNING_OF_TURN_PASSED,
    )
    for reason in window_only:
        assert reason.value not in source, (
            f"the board names {reason.name}, which the recorder never sends it"
        )
