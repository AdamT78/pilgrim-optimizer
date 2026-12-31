"""What the board draws, projected from a position.

ONE PACKAGE BECAUSE THEY ARE ONE KIND OF THING. Each of these takes a state and a config and
returns the plain dictionary one region of the board is drawn from -- no engine objects, nothing
the page has to interpret, and nothing it could have worked out for itself. They lived under
ui/board_v2/ as long as a command-line recorder was the only caller; a served game is the second.
"""

from pilgrim.io.board.buildings import capture_buildings
from pilgrim.io.board.duty import capture_duty, capture_standing
from pilgrim.io.board.seats import capture_seats
from pilgrim.io.board.offers import (
    alms_rows_that_paid,
    capture_answers,
    capture_offers,
    capture_step_moves,
    capture_step_trades,
    oblate_in_progress,
)
from pilgrim.io.board.round_end import capture_round_end
from pilgrim.io.board.sow import capture_sow
from pilgrim.io.board.refusal import CannotProject

__all__ = [
    "CannotProject",
    "capture_buildings",
    "capture_duty",
    "capture_standing",
    "capture_answers",
    "alms_rows_that_paid",
    "capture_offers",
    "oblate_in_progress",
    "capture_step_moves",
    "capture_step_trades",
    "capture_round_end",
    "capture_seats",
    "capture_sow",
]
