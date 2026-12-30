"""Perform a press list against a served page, and say what the board did about it.

WHICH ELEMENT CARRIES A GESTURE LIVES HERE AND NOWHERE ELSE. `pressing` says "sow at 2" and this
says which element that is; the day the board draws a duty action somewhere else, one function
in this file changes and the rest of the tool does not know it happened.

A PRESS IS MADE THE WAY THE PAGE'S OWN HANDLER TAKES IT. The marks sit on plates that refuse the
pointer, so a pointer click lands on the plate and is reported as intercepted; the handler is on
the mark. Clicking the element itself is what a person's press reaches -- the same event, the
same handler -- and the alternative is a tool that fails on the board's own layout.

AND NOTHING IS ASSUMED ABOUT WHAT A PRESS DID. Every answer comes back off the page afterwards:
which turn the board has narrowed to, what the line says, what it threw. The board is being
asked, not trusted.
"""

from __future__ import annotations

#: What the page is asked after a turn is pressed, in one read so the answers are from one
#: moment. `liveTurnMade` is the board's own "one turn left": it is what lights the confirm.
AFTER_THE_PRESSES = """() => ({
  made: (typeof liveTurnMade === 'function' && liveTurnMade()) ?
        (liveTurnMade().id || null) : null,
  left: (typeof liveStillOffered === 'function') ? liveStillOffered().length : null,
  line: (typeof statusLine === 'function') ? statusLine() : null,
  note: (document.getElementById('note') || {}).textContent || "",
  open: (typeof questionsStillOpen === 'function')
        ? questionsStillOpen().map(function(q){ return q.q || q; }) : []
})"""

WHERE = {
    # THE CITY IS A CELL LIKE ANY OTHER WHILE PEOPLE ARE BEING SOWN, which is the one thing it
    # does that a duty tile does -- see the City's own click handler.
    "sow": """(at) => {
        const slug = sowSlug(at);
        const cell = document.getElementById('dcell-' + slug);
        if (!cell) return 'no cell for position ' + at + ' (' + slug + ')';
        cell.click();
        return null;
    }""",
    # THE BOX WHOSE ENGINE ACTION IS THE ONE BEING PLAYED, asked of the generator's own boxes
    # rather than written down here: which slot a duty action sits in is the deal's business.
    "action": """(said) => {
        const slug = sowSlug(said.tile), boxes = dutyOf(slug) || {};
        const slots = ['actionA', 'actionB'].filter(s =>
            boxes[s] && boxes[s].engineAction === said.resolution
            && (!said.step || boxes[s].engineStep === said.step));
        if (!slots.length) {
            // AND A DUTY THE BOARD HAS NOT WIRED YET IS NOT A FAULT, it is a thing not built.
            // The tile draws its pictures and the boxes carry no engine action at all; the
            // board says so itself when one is pressed. Named apart so a sweep reports "the
            // engine offers this and the board cannot take it" as the list it is.
            // AND TWO DIFFERENT PIECES OF NEWS. A tile whose boxes carry no engine action at
            // all is a duty nobody has wired yet; a tile whose boxes are all wired and none
            // of them is this action is a turn the engine offers that the board has no
            // control for. The first is a plan, the second is a gap.
            const unbuilt = ['actionA', 'actionB'].some(s => boxes[s] && !boxes[s].engineAction);
            return (unbuilt ? 'unbuilt: ' : 'no control: ')
                   + 'no box on ' + slug + ' for ' + said.resolution
                   + (said.step ? '/' + said.step : '');
        }
        const el = document.querySelector('[data-duty="' + slug + '"][data-slot="' + slots[0] + '"]');
        if (!el) return 'the ' + slug + ' tile draws no ' + slots[0] + ' mark';
        el.click();
        return null;
    }""",
    "tithe": """(said) => {
        const slug = sowSlug(said.tile);
        const el = document.querySelector('[data-duty="' + slug + '"][data-tithe="'
                                          + said.resource + '"]');
        if (!el) return 'the ' + slug + ' tile draws no ' + said.resource + ' counter';
        el.click();
        return null;
    }""",
    "building": """(id) => {
        const el = document.querySelector('.bsite[data-building="' + id + '"]');
        if (!el) return 'the stack draws no ' + id;
        el.click();
        return null;
    }""",
    # STEP I IS ANSWERED ON TAXATION'S OWN THREE, which carry the step they answer for so a
    # press can tell them from the cornucopia's three on the same tile.
    "tax1": """(said) => {
        const slug = sowSlug(said.tile);
        const el = document.querySelector('[data-duty="' + slug + '"][data-tax-step="1"]'
                                          + '[data-tithe="' + said.resource + '"]');
        if (!el) return 'the ' + slug + ' tile draws no step I ' + said.resource;
        el.click();
        return null;
    }""",
    # AND STEP II ON WHICHEVER TILE IS PAYING, WHICH THE BOARD DECIDES AND THIS READS. Asking
    # for the first counter the board has made pressable is the one way to take a resource
    # without a second opinion here about which tiles unlock it.
    "tax2": """(said) => {
        const all = [...document.querySelectorAll('.tmark.takeable[data-tithe="'
                                                  + said.resource + '"]')]
            .filter(m => !m.classList.contains('taxpick'));
        if (!all.length) return 'no tile is offering ' + said.resource + ' for step II';
        all[0].click();
        return null;
    }""",
    # AND AN ACOLYTE LIFTED OR PUT DOWN, which is one gesture on one space: the panel decides
    # which of the two a press is by whether anybody is already in the air.
    "alloc": """(said) => {
        const el = document.querySelector('#mine [data-space="' + said.space + '"]');
        if (!el) return 'the player board draws no ' + said.space + ' space';
        el.click();
        return null;
    }""",
    # AND A UNIT OF AN ALMS PAYMENT, on the counter the panel boxes while the question is open.
    "pay_alms": """(said) => {
        const el = document.querySelector('#mine .pm-pay[data-alms="' + said.resource + '"]');
        if (!el) return 'the player board offers no ' + said.resource + ' to give';
        el.click();
        return null;
    }""",
    # THE CARD, WHICH IS WHERE A HIRE IS PRESSED. Opening it is a press of its own: the hire
    # mark used to stand on the board and had no way to say which building it meant.
    "card": """(id) => {
        const el = document.querySelector('.bsite[data-building="' + id + '"]');
        if (!el) return 'the stack draws no ' + id;
        el.click();
        return null;
    }""",
    # AND THE HIRE ITSELF, ON THE CARD THAT IS OPEN. A greyed press takes no handler at all --
    # that is the board's rule, not an accident -- so a mark wearing `off` is a window that has
    # not opened and is reported as "not yet", which `play` defers rather than failing on.
    "hire": """(id) => {
        const card = document.querySelector('#roundpanel .binfo');
        const title = card ? (card.querySelector('.bititle') || {}).textContent : null;
        const mark = card ? card.querySelector('.mark.hirepress') : null;
        if (!mark) return 'not yet: no hire press on the open card (' + title + ')';
        if (mark.classList.contains('off'))
            return 'not yet: the hire press on ' + title + ' is greyed';
        mark.click();
        return null;
    }""",
    # AND WHAT PAYS FOR IT, ON THE SEAT'S OWN COUNTERS -- but only where the board is asking.
    # A hire whose price names one resource has nothing to choose, and the offer carries the
    # pair regardless, so a press here would be looking for a control that was never drawn.
    "pay_hire": """(said) => {
        if (typeof hirePayAsk === 'function' && !hirePayAsk()) return null;
        const el = document.querySelector('#mine .pm-pay[data-hire-pay="' + said.resource + '"]');
        if (!el) return 'not yet: no ' + said.resource + ' offered for the hire';
        el.click();
        return null;
    }""",
    "confirm": """() => {
        const el = document.querySelector('[data-mark="commit"]');
        if (!el) return 'the board draws no confirm';
        el.click();
        return null;
    }""",
}
WHERE["step"] = WHERE["action"]
WHERE["road"] = WHERE["action"]


def press(page, said: dict, *, patience: int = 3000, beat: int = 150) -> str | None:
    """One press. None where it landed, a sentence where the element was not there to press.

    AND IT WAITS, WHICH IS WHAT A PERSON DOES. Some controls are drawn only once a reading has
    come back from the server -- what Give Alms will accept is the clearest case -- so a press
    sent the instant the one before it landed can arrive at a board that has not finished
    answering. Reported as "no counter to press" it reads as a missing control, which is a
    fault this tool would be inventing. So a press that finds nothing is tried again for a
    few seconds before it is believed.

    THE WAIT IS NOT A FIX FOR A SLOW BOARD. If a control genuinely never arrives this says so
    just as loudly, three seconds later.
    """
    kind = said.get("press")
    how = WHERE.get(kind)
    if how is None:
        return "no gesture for a %r press" % kind
    arg = {"sow": said.get("at"), "building": said.get("id"),
           "card": said.get("id"), "hire": said.get("id")}.get(kind, said)
    waited = 0
    while True:
        trouble = page.evaluate(how) if kind == "confirm" else page.evaluate(how, arg)
        if trouble is None or waited >= patience:
            return trouble
        # A DUTY THE BOARD HAS NOT WIRED IS NOT GOING TO ARRIVE, so waiting for it is three
        # seconds spent to say the same thing.
        if trouble.startswith("unbuilt: "):
            return trouble
        # AND A WINDOW THAT HAS NOT OPENED IS NOT A SLOW DRAW EITHER. A hire whose moment comes
        # later in the turn will not arrive by waiting here; `play` puts the press aside and
        # tries it again once the rest of the turn is pressed.
        if trouble.startswith("not yet: "):
            return trouble
        page.wait_for_timeout(beat)
        waited += beat


#: What the board is in the middle of, read after every press. Small on purpose: it is taken
#: a dozen times a turn and its whole job is to make a failure readable afterwards -- which
#: press was it on, and what had the board done by then.
MID_TURN = """() => ({
  phase: S.phase, duty: S.duty, slot: S.slot,
  hand: S.hand ? S.hand.length : null,
  walk: (typeof WALK !== 'undefined' && WALK) ? WALK.at : null,
  left: (typeof liveStillOffered === 'function') ? liveStillOffered().length : null,
  seat: S.seat, acting: (typeof SEATS !== 'undefined' && SEATS) ? SEATS.actingSeat : null,
  line: (typeof statusLine === 'function') ? statusLine() : null
})"""


#: WHICH TILE TO PRESS TO END A CLOISTERS SOW AS THE SOW IT WAS, which only the live board can
#: answer. A position, or null where there is nothing of the kind to press.
#:
#: A seat with the Cloisters in hand sows one tile further and then picks one figure back up --
#: ruled 30 December 2026, and no confirm is part of it. Where the extra figure has one place to
#: go the board puts it down; where it has two the player does, and any of them will serve a
#: turn that skips nothing. Then the figure to pick up is the one just put down, which the board
#: knows as the step back to where the plain sow ended. The offer carries none of this. It says
#: where the sow goes, not what the SEAT holds, and the offer is about the turn.
EXTRA_FIGURE_TO_PRESS = """() => {
  if (S.hand.length) return null;
  if (typeof WALK === 'undefined' || !WALK || WALK.at === null) return null;
  const node = sowNode(), lit = sowLit(node);
  if (node.decision === 'route') return lit.length ? lit[0] : null;
  if (node.decision !== 'omit') return null;
  for (const pos of lit) if (sowWithoutTheExtra(WALK.at, pos) !== null) return pos;
  return null;
}"""


def release_the_sow(page, said: dict, *, beat: int = 450) -> dict | None:
    """End a Cloisters sow as the sow it was, before a press that is not one of the sow's own.

    IT WAS REPORTED AS THE BOARD MAKING A TURN NOBODY ASKED FOR. A seat holding the Cloisters
    reaches the end of its sow with the board still asking something of it, and this pressed the
    duty action -- which the board read as a step of the walk, because a running walk owns the
    board whatever phase the strip says.

    THE GESTURE IS THE PLAYER'S AND IT IS NOT A CONFIRM ANY MORE. The Cloisters puts one figure
    more down and one comes back; a person who wants a turn that skips nothing picks up the one
    just put down. So this presses what the board says to press, at most twice: the extra figure
    down where it has more than one place to go, and that same figure back up.

    AND EVERY TURN THAT GETS THIS FAR WANTS THE SOW ENDED THAT WAY. A sow that steps over a tile
    is a Cloisters sow, `given_up` says so, and `presses_for` refuses those outright -- so any
    turn being pressed here is one whose sow finishes where its own route finishes.

    ASKED OF THE BOARD AND NOT WORKED OUT, for the reason this whole tool exists: what the board
    is waiting for is the board's own answer, and a player holding a second opinion about it
    would be the thing it is here to catch.
    """
    if said.get("press") == "sow":
        return None
    pressed, trouble = [], None
    for _ in range(2):
        at = page.evaluate(EXTRA_FIGURE_TO_PRESS)
        if at is None:
            break
        pressed.append(at)
        trouble = press(page, {"press": "sow", "at": at})
        page.wait_for_timeout(beat)
        if trouble:
            break
    if not pressed:
        return None
    return {"press": {"press": "sow", "at": pressed[-1], "ends": "sow", "walked": pressed},
            "trouble": trouble, "board": page.evaluate(MID_TURN)}


def play(page, presses: list[dict], *, beat: int = 450) -> dict:
    """Make every press in order, pausing as a hand does, and report where it stopped.

    THE PAUSE IS NOT POLITENESS. The board asks the server for a reading after some presses and
    draws when it arrives; a press sent into that gap reaches a board that has not finished
    answering the one before. A person is slower than this.
    """
    done, deferred = [], []
    for said in list(presses):
        # AND A SOW STILL ASKING FOR A FIGURE IS ANSWERED FIRST. See release_the_sow: a Cloisters
        # sow is not over until one figure has come back, and until then every press belongs
        # to the walk.
        released = release_the_sow(page, said, beat=beat)
        if released is not None:
            done.append(released)
            if released["trouble"]:
                return {"pressed": done, "stopped_at": released["press"],
                        "trouble": released["trouble"]}
        trouble = press(page, said)
        # A PRESS WHOSE MOMENT HAS NOT COME GOES TO THE BACK OF THE TURN. A hire is taken in one
        # of three windows -- before the sow, before the action, at the end of the turn -- and
        # the offer does not say which, so the press is placed where most of them belong and
        # the one that belongs at the end waits there. Tried once more, after everything else:
        # a second refusal is a real one and is reported.
        if trouble and trouble.startswith("not yet: ") and said not in deferred:
            deferred.append(said)
            done.append({"press": said, "trouble": None, "deferred": True,
                         "board": page.evaluate(MID_TURN)})
            continue
        page.wait_for_timeout(beat)
        # AND WHAT THE BOARD HAD DONE BY THEN, kept for every press rather than for the one
        # that failed: a turn that ends up narrowing to nothing was usually lost several
        # presses earlier, and without this the report says only that it was.
        done.append({"press": said, "trouble": trouble, "board": page.evaluate(MID_TURN)})
        if trouble:
            return {"pressed": done, "stopped_at": said, "trouble": trouble}
    for said in deferred:
        trouble = press(page, said)
        page.wait_for_timeout(beat)
        done.append({"press": said, "trouble": trouble, "board": page.evaluate(MID_TURN)})
        if trouble:
            return {"pressed": done, "stopped_at": said,
                    "trouble": trouble.replace("not yet: ", "", 1)}
    return {"pressed": done, "stopped_at": None, "trouble": None}
