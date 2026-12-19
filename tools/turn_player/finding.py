"""Walk the engine's own offers until a position matches what is being looked for.

A SEARCH OVER LEGAL MOVES AND NOTHING ELSE. Every step of the walk is one of the turns the
engine offered, so wherever it stops is a position the game really reaches -- which is the whole
difference between this and a scenario written by hand to produce an interesting board. A
scenario can hold a state no sequence of turns arrives at; this cannot.

AND IT IS A RANDOM WALK WITH A SEED, so a position found once can be found again. The seed of
the GAME and the seed of the WALK are two different numbers and both are reported: the first
decides which buildings arrive and what the wheel holds, the second decides which of the offered
turns was taken at each step.
"""

from __future__ import annotations

import json
import random
import re
import threading
import urllib.request
from collections.abc import Callable


class Session:
    """One game, served over HTTP, asked and answered the way the page asks and answers it.

    THROUGH THE SERVER AND NOT THROUGH THE ENGINE. The page reads these payloads and no others,
    so a walk that reached into the engine could land on a position the page could never have
    been handed -- and the payloads are exactly what the board is being tested against.
    """

    def __init__(self, serve) -> None:
        self._server = serve(0)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        host, port = self._server.server_address[:2]
        self.base = "http://%s:%d" % (host, port)

    def ask(self, path: str, body: dict | None = None) -> dict:
        request = urllib.request.Request(
            self.base + path,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request) as got:
            return json.load(got)

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    # ---- the three things a walk does -------------------------------------------------------

    def start(self, *, players: int = 2, seed: int = 1111) -> dict:
        return self.ask("/start", {"player_count": players, "seed": seed, "deterministic": True})

    def resume(self, transcript: dict) -> dict:
        return self.ask("/start", {"transcript": transcript})

    def offers(self) -> list[dict]:
        return self.ask("/actions.json").get("action") or []

    def decide(self, decision_id: str) -> dict:
        return self.ask("/decide", {"kind": "action", "decision_id": decision_id})


def matching(pattern: str) -> Callable[[dict, Session], dict | None]:
    """Stop where some offer's id matches, and say which one it was."""
    found = re.compile(pattern)
    def look(offers, session):           # noqa: ARG001 -- the shape every predicate has
        for offer in offers:
            if found.search(offer["decision_id"]):
                return offer
        return None
    return look


def walk_to(session: Session, look, *, players: int = 2, seed: int = 1111,
            walk_seed: int = 0, steps: int = 80) -> dict | None:
    """Play random legal turns until `look` finds what it wants, or the walk runs out.

    THE PREDICATE IS GIVEN THE OFFERS AND THE SESSION, so it can ask about the position as well
    as about the turns -- "a seat with nothing in its Abbey" is a question for /seats.json and
    "a construct turn" is a question for the offers, and both are worth searching for.
    """
    session.start(players=players, seed=seed)
    rng = random.Random(walk_seed)
    for taken in range(steps):
        offers = session.offers()
        if not offers:
            return None
        hit = look(offers, session)
        if hit is not None:
            return {"seed": seed, "players": players, "walk_seed": walk_seed,
                    "decisions": taken, "offer": hit,
                    "transcript": session.ask("/transcript.json")}
        session.decide(rng.choice(offers)["decision_id"])
    return None


def hunt(session: Session, look, *, players: int = 2, seeds=(1111, 606, 4242, 99, 7, 2026),
         walks: int = 3, steps: int = 80) -> dict | None:
    """The same walk over several games and several walks, which is how a hunt usually ends.

    GAMES FIRST AND WALKS SECOND, because the thing being looked for is usually gated on what
    the game DEALT -- a building that never arrives cannot be constructed in any walk of it.
    """
    for seed in seeds:
        for walk_seed in range(walks):
            found = walk_to(session, look, players=players, seed=seed,
                            walk_seed=walk_seed, steps=steps)
            if found is not None:
                return found
    return None
