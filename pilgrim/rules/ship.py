"""Abstract ship-marker helpers for round-end timing."""

from __future__ import annotations

from pilgrim.model.config import ShipConfig


def advance_ship_position(position: int, config: ShipConfig) -> int:
    """Advance ship marker once along configured abstract path.

    WHETHER THE MARKER HAS LANDED ON A PILGRIMAGE SITE IS NOT ASKED HERE ANY MORE. Two helpers
    answered it from six positions named in `configs/ship.json`, which was an abstract model of a
    board that is dealt four sites at setup; see ShipConfig for what they got wrong. The season end
    is triggered from the dealt rounds and names the site it scored.
    """
    return config.advance(position)
