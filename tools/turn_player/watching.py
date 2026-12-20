"""What counts as the board and the engine disagreeing about a turn that was just played.

EVERY ONE OF THESE WAS A REAL FAULT FIRST. The shapes are not invented: a control that could not
be reached, a line left waiting on a reading that was never coming, a question asked with
nothing on screen to answer it, a press that moved nothing. Each was found by a person playing,
each cost an evening, and each is a whole family of faults rather than one.

A FINDING NAMES ITS KIND, so a sweep over hundreds of turns reports families and not incidents.
"""

from __future__ import annotations

#: The sentence the board puts up while it waits for a duty value. Read from geometry rather
#: than typed, so a reworded line does not quietly stop being looked for.
def waiting_wording(lines: dict) -> str:
    return lines["dutyValueReading"]


def findings_for(*, offer: dict, played: dict, after: dict, sent: dict,
                 thrown: list, lines: dict) -> list[dict]:
    """Everything wrong with one played turn, in the order a reader wants to hear it.

    THE PRESS THAT DID NOT LAND COMES FIRST, because everything after it is about a turn that
    was never finished and would otherwise report three faults for one.
    """
    out = []
    if played.get("trouble"):
        # A PRESS THAT FOUND NOTHING AND A DUTY NOBODY HAS WIRED ARE DIFFERENT NEWS. The first
        # says the board moved under this tool or a control vanished; the second says the engine
        # offers a turn the board has no control for yet, which is a list worth having and not a
        # fault to chase. The prefix is set where the gesture is looked for -- see driving.
        trouble = played["trouble"]
        kind = "press_missed"
        if trouble.startswith("unbuilt: "):
            kind = "not_wired"
        elif trouble.startswith("no control: "):
            kind = "no_control"
        out.append({"kind": kind,
                    "said": trouble.split(": ", 1)[-1] if ": " in trouble[:12] else trouble,
                    "press": played.get("stopped_at")})
        return out

    if thrown:
        out.append({"kind": "threw", "said": thrown[0]})

    # THE BOARD'S OWN "ONE TURN LEFT", WHICH IS WHAT LIGHTS THE CONFIRM. Every answer has been
    # pressed by now, so a board that still holds several turns is one whose filter did not
    # take one of them -- the dark confirm with nothing saying why, from the inside.
    made = after.get("made")
    if made is None:
        out.append({"kind": "not_narrowed",
                    "said": "every answer was pressed and the board still holds %s turns"
                            % after.get("left"),
                    "open": after.get("open")})
    elif made != offer["decision_id"]:
        out.append({"kind": "narrowed_elsewhere",
                    "said": "the board made %r out of the presses for %r"
                            % (made, offer["decision_id"])})

    # AND WHAT THE ENGINE WROTE DOWN, which is the only thing that settles what was played.
    if not sent.get("grew"):
        out.append({"kind": "not_sent",
                    "said": "the confirm was pressed and the game recorded no decision"})
    elif sent.get("last") != offer["decision_id"]:
        out.append({"kind": "sent_elsewhere",
                    "said": "the game recorded %r where the presses were for %r"
                            % (sent.get("last"), offer["decision_id"])})

    said = after.get("line") or ""
    if waiting_wording(lines) in said:
        out.append({"kind": "line_waiting", "said": "the line is left reading %r" % said})
    return out


#: Asked of a board mid-turn rather than after it: while a question offers several answers, at
#: least one of them has to be marked on screen. "Construct Building -- choose a building" over
#: twelve buildings drawn alike is the fault this is written from, and it was invisible to every
#: guard in the repository because nothing was WRONG -- something was missing.
A_QUESTION_WITH_NOTHING_MARKED = """() => {
  if (typeof openNameAsk !== 'function') return null;
  const q = openNameAsk();
  if (!q) return null;
  const onOffer = Object.keys(namedOnOffer(q));
  if (!onOffer.length) return null;
  const marked = [...document.querySelectorAll('.bsite')].filter(s =>
      s.style.getPropertyValue('--engraving-ink') === ENGRAVING_CHOOSE);
  return marked.length ? null
       : {ask: q, onOffer: onOffer.length,
          said: 'the board asks for a building, ' + onOffer.length
                + ' are on offer and none of them is marked'};
}"""
