# Marking the duty wheel — what the board says, and what the engine must tell it

This file was working notes written while deciding not to put permanent arrows on the wheel. The
board has since been built: `ui/board_v2/action_board/` draws every state described here, and a
recorded sow walks through them end to end. So this is now two things — a contract for whoever
wires the engine, and a record of the findings that are still live.

**Rules of this file.** It does not restate anything the code states: no numbers, no colours, no
arithmetic. Where a claim is held by a test, the test is named, so a reader can check the claim is
still true rather than trusting the prose. Where something is an opinion or still open, it says so.

Everything below is about `ui/board_v2`. The older `ui/render/` is a separate layer and section 6
says where it stands.

---

## 1. The seam — what the engine has to supply

The board never asks a question about the rules. It is handed a description of the position and
draws it, and it sends back which tile was clicked. Every mark on the wheel is a function of the
state in this table and nothing else.

| fact | lands in | what it draws | today |
|---|---|---|---|
| who stands where, by seat and position | `S.occupancy` | the figures, the piles and their overflow tags, both films, which tithe counters may be pressed | a demo deal baked at build time |
| who is in hand, and whose they are | `S.hand` | the held figures beside the City, and the films going out | set by lifting; empty at load |
| where the sow may continue, and which tile it stepped over | `S.offers` | the pulse on the bottom edge | the recorded walk, from the `duty_sow_offers*.json` the picker names |
| which decision is being asked | the recording's `decision` | the status line | the recorded walk |
| which duty and slot are chosen | `S.duty`, `S.slot`, `S.tithe` | the chosen rim, the lit action, the confirm | the page, from clicks |
| how many are at the table | `S.players` | how many columns a tile stands | a control |
| which phase | `S.phase` | which film, and whether a hand is drawn at all | a control |

Four things the page currently makes up that the engine will own, listed because each is a seam
that does not exist yet rather than a thing that works:

- **the deal** — `S.occupancy` is seeded from a fixture in the generator, not from a game;
- **the dummies** — `dummy_seed()` re-implements `pilgrim/rules/dummy.py` at build time, because
  the generator may not import the engine (see below). Two copies of one rule, deliberately, and
  the generator refuses to build if its own seed stacks them;
- **the merchant** — `MERCHANT_AT` is the rules' opening tile, baked; it advances one tile per
  round in `pilgrim/rules/merchant.py` and nothing here advances it;
- **the tithe ring** — which counter sits on which tile is baked by the generator.

### Why it is data at runtime and never an import

`ui/board_v2/action_board/generate_action_board_v2.py` imports only the standard library and its
own three modules. That is what lets the board be built on the Python that happens to be on the
machine: `pyproject.toml` requires 3.12 or newer for the engine, and a 3.10 machine can build this
board today. The day the generator imports anything under `pilgrim/`, that stops being true and the
failure arrives as a syntax error in somebody else's file.

So the seam is a file or a request, not an import. `duty_sow_offers.json` is the working example:
`ui/board_v2/sow/capture_sow_offers.py` records, for one real position, which positions are lit at every
point of a sow, which decision is being asked, and where each click leads. The page holds a node id
and looks things up.

- The walk contains no rule: `test_the_walk_decides_nothing_and_only_looks_things_up`.
- Every path in a recording must leave the hand empty and conserve people, and the duties it
  offers at the end must be where that seat then stands: `test_every_path_through_every_recording_empties_the_hand`.
- A recording that walks off the end of itself is refused at build time:
  `test_the_build_refuses_a_recording_it_cannot_walk`.

**A recording cannot tell that the engine has changed.** Nothing in the build or the page can
either. Re-record when the offers move; the file says so in its own note.

## 2. What the page must never be told to work out

These are the things that leak first, because each one is two lines of obvious code:

- which tiles may be lifted from;
- how far a fistful travels, or how many steps a route has;
- which way a route may bend, or what the next position is;
- whether a step is legal;
- the Cloisters omission (see section 5 — steps and acolytes are not the same count);
- whether a duty may be activated.

The board's own guard against the first four is that the walk reads `lit` and follows `next` and
contains no ring arithmetic at all.

---

## 3. What each mark means, and where its rule lives

| mark | says | rule lives in | held by |
|---|---|---|---|
| the film, sow clip | your people are here, so you may lift from here | `markStanding` | `test_the_city_is_lit_in_sowing_and_in_no_other_phase` |
| the film, action clip | your people are here, so you may activate this duty | `markStanding`, `FILM_STEMS` | same |
| no film at all | a sow is under way, so that question is answered | `markStanding` | `test_the_films_are_down_for_the_whole_sow_and_not_just_a_full_hand` |
| the bottom edge breathing to gold | the sow is asking about this tile | `.dcell.offer`, `offersFrom` | `test_the_pulse_lights_the_questions_the_sow_asks_and_nothing_else` |
| the bottom edge steady gold, warmer ground | this duty is chosen | `dutyChosen` | `test_both_places_that_draw_the_rim_ask_the_one_rule` |
| the edges in `--edge-lit` | the pointer is on this tile | `.dcell.lit`, `lightFace` | `test_the_action_row_wears_the_wheels_three_states` |
| an icon at brightness 1.12 | this is the action or resource you picked | `render` | `test_the_tithe_box_and_the_chosen_resource_are_lit_from_the_state` |
| figures on a line beside the City, under "in hand" | these are the people you are holding | `drawHand` | `test_the_hand_is_a_column_beside_the_board_and_takes_its_rows_from_the_city` |

Three properties of that set are worth stating because they are easy to break one at a time:

**The pulse means one thing: the sow is asking about this tile.** A recording asks about tiles at
two of its decisions — where the next acolyte goes, and which tile the route stepped over — and
the board draws exactly those two. The other two it lights are already drawn: the films say where
you may lift from, and the end of a sow is Action Selection's question. A mark that means four
things is a mark you have to work out, and the first thing anyone asked of the version that lit
everything was why the tiles they were standing on were blinking.

**The bottom edge is the state channel.** It is the line the acolytes stand on, which is why the
bare view keeps it when it drops the other three. Hover, chosen and offered all live there; the
pulse stands down under the first two, because a running animation outranks every normal
declaration in the cascade (`test_a_tile_on_offer_stands_down_while_it_is_pointed_at_or_chosen`).

**Colour is spoken for.** Four seats plus the dummies' grey; gold means the game is pointing at
this tile. A new state should look for a different channel — a different shape, place or motion —
before it reaches for a hue.

**And one thing is said with a sound rather than a mark.** An acolyte landing plays `place`, the
same cue whether you clicked it or the board took the step for you — the cue belongs to the event,
and a placement that was silent one way and audible the other would read as a bug in one of them.
Lifting a fistful and naming the tile a route stepped over are you choosing, and keep `select`.
The page asks for cues by name and never learns which clip answered. `place` has no clip in set 3
— whose tick, select and confirm are all cut from one track — so it borrows set 1's `tile.ogg`,
named as a file in `CUE_BORROWS` and announced at every build. Borrowing the select instead would
make an acolyte landing sound exactly like pressing something, which is what a cue of its own is
for; a guard holds the two apart.

---

## 4. The three questions a sow asks, and how the board tells them apart

| | (a) lift from | (b) sow onward | (c) activate |
|---|---|---|---|
| question | which shape do I pick up from? | which way does the sow continue? | which duty do I resolve? |
| which shapes | active seat has ≥1 acolyte | the legal next steps | active seat has ≥1 acolyte |
| how many | up to 8 | 2 normally, up to 4 under Kogge | up to 8 |
| the board says it with | the sow film | the pulse | the action film |

**(a) and (c) are the same set, and that used to be the hard part of this document.** Both are
"where does this seat stand", seconds apart in one turn, asking opposite questions. The board
answers it with the phase: two different films, and a status line that always states the question.
The old worry that the two would be indistinguishable does not arise.

**The walk hands over between (b) and (c) rather than drawing (c) itself.** On every path the
recording contains, the duties offered at the end are exactly where the seat then stands, less the
City — so when the hand empties, the sow ends, the phase returns to Action Selection and the
ordinary board asks the last question. That equivalence is asserted, not assumed
(`test_every_path_through_every_recording_empties_the_hand`), and it is what makes the handover
honest rather than merely convenient.

---

## 5. Connectivity is a property of the shapes, not the tiles

Duty tiles shuffle at setup. The shapes do not move, and routes run over shapes, so nothing about
routing or marking needs to know which duty sits where. `configs/board.json` is the single source
of truth: eight ring steps clockwise and four City spokes, twelve directed edges. Do not write them
down a second time.

**Kogge** makes the City spokes passable both ways (`_board_with_kogge_city_spokes`), so the City
offers four onward shapes rather than two. Any mark or prompt built around "pick one of two" is
wrong there. The board is safe on this by construction: the lit set is a set, so four is the same
shape of thing as two.

**Cloisters** generates routes of length N+1 and then omits one placement
(`cloisters_candidate_placements`, `valid_cloisters_omissions`), and the board walks it. What the
page walks is the ACTUAL route, so one acolyte still lands per click and the hand still empties —
the assumption that worried this note turns out to survive. What is new is the question at the end:
`sow_route_omitted_location` rides on the action beside `origin` and `route`, so the recorder
projects it as a fourth decision the same way as the other three.

Three things about that decision are worth knowing before touching it. The stepped-over tile **never
received an acolyte** — zero overlap with the placed set across every `omit` node in the recording —
so a prompt about removing one would point at the wrong thing. It is **mostly forced**: 34 of the 37
in `cloisters_loop_2p`, where the route already settles what was hopped, and the page takes those
without asking. And when it is a real choice it **changes nothing on the board**: the actual route
is fixed by then, so both answers leave the acolytes in the same places. It reaches
`sowing_details["skipped"]`, which is event text, and the route validation. The page asks anyway
rather than answering for you, because a consequence-free guess is still the page deciding a rule.

**The reach is per recording, and nothing is hired.** The playtest scenarios OWN their route buildings
— `sow_route_building_source` reads `own_active` and `hired_building_id` is None on every legal turn
of all four. So a recording covers one reach because a page cannot ask which building a sow is
using, not because anything is being hired.

**Do not offer the next step from `board.neighbors()` alone.** With modifiers in play a step can be
legal by connectivity and appear in no legal complete route. Keep the prefix walked so far and
offer the next elements of the routes still matching it — which is what a recording already is, one
position at a time.

---

## 6. Turning an engine position into a square

The recording names ring positions. board_v2 turns one into a tile through the `face` that
`geometry.py` publishes on every duty, and back again the same way, so the route is the shape a sow
actually makes on the wheel rather than the same eight duties visited in a scrambled order
(`test_the_recording_is_read_by_ring_position_and_not_by_duty`). There is no second table.

`ui/render/` — the older layer — still has no representation of board position at all. The note
that used to be here proposed a `CELL` tuple for it, verified against the arrow code before that
was deleted. If that layer is ever wired, derive its edges from `configs/board.json` rather than
writing them down again.

### The duty-arrangement disagreement, and what it does not affect

Four places in the repo answer "which duty sits at which position" and give four different answers
(`gen_duty_grid`, `pilgrim/model/duties.py`, `duty_wheel_layout.json`, `gen_board.py`). That is not
a bug — tiles shuffle, so there is no canonical arrangement and all four are declared fixtures. It
has no bearing on (a) or (b), which are pure position. It bears on (c), where "activate this duty"
has to resolve the duty whose picture is showing.

Separately: `configs/duties.json` — the one the rules load — has eight entries over a different
vocabulary (`produce` ×4, `clerical_devotion`, `clerical_silversmith` ×2, `give_alms`), not the
nine of `DUTY_NAMES`. Possibly a sandbox config. Unresolved.

---

## 7. What exists, and what does not

**Exists.** Every mark in section 3, guarded. Two recordings — the plain sow and Cloisters — found
by the build rather than listed, named by the reach they cover, and chosen from a picker that loads
nothing until the walk button is pressed. The steps that have one answer taken automatically, one
every half second, each with an acolyte landing and a cue. The hand, including its overflow tag, drawn at the
board's own figure and standing on the City's line. Lifting and putting down, which move people
between two lists and contain no rule. The recorded walk, with a control that starts and stops it
and a reset that puts the board back exactly as it opened. The refusal to light anything the
recording did not offer.

**Does not exist.** A footfall of its own for `place` — it borrows set 1's click, and the build
says so every time it runs. Any live connection to the engine. A Kogge recording — it needs nothing new from
the page, since a four-way branch is a wider lit set and Kogge asks for no omission, but it has not
been recorded. More than one position per reach; each recording carries the deal and the seat it was
taken against, and pressing *recorded sow* loads them. Any mark for "where the sow is right now",
beyond the hand being non-empty. Undo of a single step; the reset is all-or-nothing. Player boards,
and everything else a turn needs around the wheel.

**Gone, deliberately.** Permanent arrows, and the by-hand offer toggle that briefly stood in for
the engine. The arrows were drawn between adjacent squares, which is correct and nearly
information-free: six of the nine shapes have exactly one successor, and everything a player can
decide happens at three. Marking those three when they matter carries more than eight arrows did.

---

## 8. Open questions

1. **Kogge.** Nothing in the page should need to change — no omission, and a four-way branch is a
   wider lit set — which is exactly the kind of claim that wants testing rather than believing.
2. **Where the sow is right now.** With no arrows, a still board does not say which shape the sow
   is standing on. The hand says one is in progress; nothing says from where. Marking the current
   shape distinctly, for the whole sow, is the cheap answer — it would need a channel that is not
   the pulse, the films or the two edge states.
3. **Several recordings.** One position proves the seam; a handful would cover the branch shapes,
   Kogge's four-way and an overflowing hand. Where would they live, and how are they chosen?
4. **The pace.** Half a second between automatic placements is a first guess, held as a constant
   rather than a slider. A long forced run is several seconds in which the board is busy and you
   are not, which is what the off switch beside it is for.
5. **Touch.** Hover carries one of the five marks. Nothing here works out what replaces it.
6. `configs/duties.json`'s eight entries over a different effect vocabulary.
