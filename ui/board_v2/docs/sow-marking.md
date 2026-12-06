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
| where the sow may continue, which tile it stepped over, and who may come home before it starts | `S.offers` | the pulse on the bottom edge | the recorded walk, from the `duty_sow_offers*.json` the picker names |
| which acolyte a start-of-turn building moves, and where to | the recording's `moves` | the lift, and the one place the hand may put down | the recorded walk |
| which decision is being asked | the recording's `decision` | the status line | the recorded walk |
| which duty and slot are chosen | `S.duty`, `S.slot`, `S.tithe` | the chosen rim, the lit action, the confirm | the page, from clicks |
| where the Merchant stands | `S.merchant` | the wagon on that tile, and the warm ground under the counter it provides | opens where the rules open it; a control walks it one tile clockwise |
| how many are at the table | `S.players` | how many columns a tile stands | a control |
| which phase | `S.phase` | which film, and whether a hand is drawn at all | a control |

Four things the page currently makes up that the engine will own, listed because each is a seam
that does not exist yet rather than a thing that works:

- **the deal** — `S.occupancy` is seeded from a fixture in the generator, not from a game;
- **the dummies** — `dummy_seed()` re-implements `pilgrim/rules/dummy.py` at build time, because
  the generator may not import the engine (see below). Two copies of one rule, deliberately, and
  the generator refuses to build if its own seed stacks them;
- **the merchant** — `MERCHANT_AT` is the rules' opening tile, baked, and the board's own copy
  walks from there. What is missing is not the step but the ROUND: `pilgrim/rules/merchant.py`
  advances it at every round end, v2 has no turns, so the control beside reset stands in for the
  round and says so in its title. The step itself is not invented — the engine derives the next
  tile from the board graph, and the page derives it from the angles the wheel is drawn at, which
  is the same ring (`test_the_merchant_walks_the_ring_the_wheel_is_drawn_on`). What the Merchant
  PROVIDES — the tithe counter on the tile it occupies — still reaches nothing: the counters are
  baked per tile and the Take Tithe box does not ask where the wagon is;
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
- A recording covers one reach AND one start-of-turn step, and is named by the pair:
  `test_the_recordings_are_found_and_named_by_what_they_cover`. The reach alone stopped being
  enough when Dormitory arrived — a return happens before the sow and uses no route building, so
  two different questions were both called "plain".
- Every decision a recording may name is listed in the recorder and nothing else may be written:
  `test_the_recorder_names_every_decision_it_writes`. That list sat unused for a while, which is
  how `omit` came to be recorded without ever appearing in a list of what a recording may say.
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
| the bottom edge breathing to gold | the turn is asking about this tile | `.dcell.offer`, `offersFrom` | `test_the_pulse_lights_the_questions_the_sow_asks_and_nothing_else`, `test_a_tile_on_offer_pulses_whatever_else_is_true_of_it` |
| both icon frames washed, warmer ground | this duty is chosen | `dutyChosen`, `markChosen`, `.iplate.sel` | `test_what_a_chosen_duty_wears_is_marked_in_one_place`, `test_both_frames_of_the_chosen_duty_are_lit_and_they_know_whose_they_are` |
| the resource frame washed warm | the Merchant stands here, and this is the counter it provides | `.iplate.trade` | `test_the_merchants_tile_is_lit_on_the_resource_and_nowhere_else` |
| *(nothing on the wheel)* | the pointer is on this tile — the light is the whole of the answer, since the status line stopped describing what is under the pointer | `lightFace` | `test_hover_left_the_wheel_and_the_card_kept_it` |
| an icon at brightness 1.12 | this is the action or resource you picked | `render` | `test_the_tithe_box_and_the_chosen_resource_are_lit_from_the_state` |
| the two cards in charcoal | none of your Acolytes stand on this duty, so you are looking at it and cannot take it | `standsOn`, `.art.locked` | `test_a_duty_you_cannot_take_can_still_be_looked_at`, `test_the_card_holds_three_pictures_and_shows_one_of_them` |
| figures on a line in the building frame, titled "In Hand" | these are the people you are holding | `drawHandHeld` | `test_the_hand_stands_in_the_building_frame_and_the_column_is_gone`, `test_what_is_held_is_scaled_from_the_boards_figure_and_the_size_is_frozen`, `test_the_hand_is_drawn_while_somebody_is_in_it_and_never_otherwise` |

Three properties of that set are worth stating because they are easy to break one at a time:

**The line means one thing: the turn is asking about this tile.** It used to mean three — under
the pointer, chosen, and on offer — and the third of those is an ANIMATION, which outranks every
normal declaration in the cascade. So the pulse had to be written to stand down under the other
two, and the standing down was the bug rather than the fix. Measured on the board: with a Dormitory
return being asked and the chosen duty among the two tiles the engine offered, the board drew ONE
pulse, because the other sat at flat `--line` — the colour the pulse breathes towards, so it read
as a tile frozen at the top of its cycle. Pointing at an offered tile stopped its pulse too. The
board was under-reporting the engine in a state anybody could reach, since it opens with a duty
chosen.

So the many-at-once state kept the channel. Offers arrive several at a time, are transient, and
have to be scannable across nine rectangles; the line is also the only thing `bare` keeps. Chosen
is one tile and persists, and you already know which one you pressed, so it moved into the two icon
frames — BOTH of them, because a chosen duty offers its action and its tithe, and lighting one
would state half of it. Hover left the wheel altogether.

**The pulse means one thing: the turn is asking about this tile.** A recording asks about tiles at
three of its decisions — who may come home before the sow, where the next acolyte goes, and which
tile the route stepped over — and the board draws exactly those three. The other two it lights are
already drawn: the films say where you may lift from, and the end of a sow is Action Selection's
question. A mark that means four things is a mark you have to work out, and the first thing anyone
asked of the version that lit everything was why the tiles they were standing on were blinking.

The return is the one node that lights two different sets in turn: the tiles somebody may come home
from, and then — once one is answered and an acolyte is in the air — the single place the engine's
step says they land. Never both at once; the first set is a question and the second is where the
hand must put down.

**The bottom edge is the state channel, and it has one tenant.** It is the line the acolytes stand
on, which is why the bare view keeps it when it drops the other three. Hover, chosen and offered
all lived there and the pulse stood down under the first two, because a running animation outranks
every normal declaration in the cascade — so the two quiet states won the line and the loud one
lost it, which is backwards. Both of them have moved
(`test_a_tile_on_offer_pulses_whatever_else_is_true_of_it`).

**Colour is spoken for.** Four seats plus the dummies' grey; gold means the game is pointing at
this tile. A new state should look for a different channel — a different shape, place or motion —
before it reaches for a hue.

**And a frame's ground has four values, which is not the same thing as a channel meaning four
things.** Plain, the Merchant's tile, the chosen duty's frames, and the tile that is both: one
meaning per value, with the combination named and tuned rather than left to whichever rule the
cascade reached last. What holds them together is a rule about the edge rather than about any of
the colours. Measured at 4×, every frame's border is `rgb(42,39,33)` and nothing changes it; what
the Merchant's first wash changed was the POLARITY — its fill came out at luminance 47.2 against
the edge's 39.2, so a line that is lighter than its panel everywhere else became darker than it
there, and the frame read as a different kind of object. The fills all sit under their edge now,
and they make a ladder: plain 17.3, Merchant 23.2, both 28.7, chosen 31.3
(`test_the_four_frame_grounds_are_a_ladder_and_keep_their_edge`).

**A running walk takes the clicks it asked for and leaves the rest.** It used to take all nine:
a walk asks about two or three tiles and the other six were inert, so with the Dormitory recording
up -- which opens on a duty you are not standing on -- no other duty's pictures could be reached
without putting the walk down. `sowClick` says whether it took the click now, and a tile that is
not part of the question becomes a look at that duty instead
(`test_a_walk_takes_the_clicks_it_asked_for_and_leaves_the_rest`). A lit tile is still the walk's
and cannot be browsed out from under it.

**Looking at a duty and taking it came apart.** Pressing a tile moved both at once, so a duty
with none of your Acolytes on it refused the press -- and the two cards show `S.duty` and nothing
else moves them, which meant that duty's pictures could not be seen for the whole turn. With a
real position on the board that is five or six of the eight. The press now moves what you are
LOOKING at, which is what `S.duty` has always meant -- `reconcileDuty` keeps it across a change of
seat and clears only the slot, and says so in as many words -- while `select()` and `pickAction()`
still refuse to TAKE a duty you are not standing on.

The cards say which it is: a third picture under the other two. Charcoal is out of reach, Cold
Slate is reachable and unchosen, colour is chosen, and a locked card does not warm under the
pointer, because the click that would finish the warming is refused.

**All three of a tile's choices ask one rule, and the cards draw it.** `takeable()` is standing
AND eligibility, and the two actions, the tithe and the charcoal layer all go through it. They did
not: a tithe asked both halves while an action asked eligibility alone, so in Beginning of Turn a
charcoal card could be pressed — its frame went gold, the commit mark came up — for a duty with
none of your Acolytes on it. That is the disagreement
`test_everything_a_tile_offers_asks_one_rule` exists to prevent, arriving from the side it had not
been watching. The frame and the cursor go quiet with the picture, because two of the three things
a card says were answering a question the third had already refused.

**The card asks standing rather than eligibility, and the difference is two phases.** `eligible()`
opens with "outside Action Selection every duty is open", which is right for refusals and for the
films; asked by the card it made the charcoal layer invisible everywhere but Action Selection —
the Dormitory recording opens in Beginning of Turn, and there a duty with none of your Acolytes on it
came up Cold Slate and warmed under the pointer. The card agrees with the mist instead, which
marks standing in every phase from the same walk of the same occupancy. In Action Selection the
two questions have the same answer, which is why this was invisible until a recording that opens
somewhere else was walked. All three are the same
drawing graded per-pixel from luminance by a vendored script, so they stack exactly; the
attribution guards re-run both scripts over every pair rather than taking the claim on trust.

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

### And one asked before any of them

Dormitory returns one acolyte from a Duty action to the City **at the start of a turn**, before the
sow. The board asks it in Beginning of Turn, whose line reads "Hire and/or use Buildings" — so the
question arrived with a heading already written for it
(`test_every_recording_opens_at_the_beginning_of_a_turn`). That line used to read "Pick up Acolytes
or Hire Buildings", which was written when the beginning of a turn and the sow were one place:
picking people up belongs to Sowing now, and a scenario with no start-of-turn offer was being told
to do the next phase's job.

| | (0) bring one home |
|---|---|
| question | which of your people comes back to the City? |
| which shapes | active seat has ≥1 acolyte on a Duty action |
| how many | up to 8, plus declining |
| the board says it with | the pulse, in Beginning of Turn, with no film under it |

**It is one answer drawn as two beats.** The engine applies the step in one commit, so the
recording has one node for it and no state in between. The page lifts the acolyte into the hand and
puts them down where the step says, because every other figure on this board moves through the hand
and a return that teleported somebody would be the only motion here with no middle. The walk
advances on the tile you answered, not on where they landed — the landing is the City on every path
and branches nowhere (`test_a_return_is_one_answer_the_board_draws_as_two_beats`).

**The landing is paced like a forced step, so it is never stranded.** With the automatic sow on it
is taken half a second later with the placement cue; with it off the City is the one lit tile and
you put them down yourself. There is no setting in which an acolyte is left in the air with nothing
to click — which is what the City's own click had to be widened for, reported from the board rather
than reasoned out (`test_the_city_takes_the_click_that_lands_a_return`).

**Declining is a branch of the recording and not an escape from it.** You may leave your people
where they are, which is not a rule written in the page: it is that `legal_actions` on the state
with nothing committed still offers whole turns. That is why the recording carries a `skip`, why a
step the engine made mandatory would arrive without one, and why pressing *Sowing* walks into the
board where nobody moved rather than putting the recording down
(`test_declining_a_return_takes_the_engines_own_branch`).

**The walk hands over between (b) and (c) rather than drawing (c) itself.** On every path the
recording contains, the duties offered at the end are exactly where the seat then stands, less the
City — so when the hand empties, the sow ends, the phase returns to Action Selection and the
ordinary board asks the last question. That equivalence is asserted, not assumed
(`test_every_path_through_every_recording_empties_the_hand`), and it is what makes the handover
honest rather than merely convenient.

---

### And one asked after all of them

Library moves one acolyte **out of** the City once the turn is resolved — to a Duty action, or back
to the Abbey. It is the mirror of the Dormitory question and the engine says so in one line:
`turn_steps` offers a start-of-turn relocation while `resolution_committed` is false and an
end-of-turn one once it is true, so the two are the two sides of one flag. The board gained a
fourth phase, *End of Turn*, for the far side of it, and *Ready / City* became *Beginning of Turn*
in the same change — the key stayed `ready`, because the page compares against keys in a dozen
places and only the label is anybody's business.

| | (d) send one out |
|---|---|
| question | which Duty action does one of your City acolytes go to? |
| which shapes | all eight, always — the targets come from the config, not from the board |
| how many | 8 drawn, plus the Abbey recorded and not drawn, plus declining |
| the board says it with | the pulse, in End of Turn, with no film under it |

**What you took decides whether it is asked at all.** Taking a Duty action sends the acting acolyte
home to the City, so there is always somebody to send out again; taking the Tithe leaves them
standing, so a sow that lifted the City leaves nobody. Measured on `library_2p`: six of its eleven
chosen tiles disagree between the two. Collapsing them would either offer a move with nobody to
move or hide one the engine allows, so the recording is keyed by the tile **and** by what was taken
there — which asks the player for nothing new, because Action Selection already distinguishes them
(`test_what_follows_a_turn_is_asked_of_the_tile_and_of_what_was_taken`).

**The board has to catch up with the turn before it can ask.** This is the whole difference between
the two ends. A return is asked before anything has happened, so the page's position and the
engine's are the same position. By the end of a turn the engine has resolved it — and resolving is
what puts somebody back in the City. The page draws the board after the *sow* and models nothing
about resolving it, so asked against its own picture the City was empty and the lift found nobody.
That is not a bug that was reasoned about; it is what the board did, and the fix is one measurement
rather than a rule: the node carries the seat's row as the engine left it, and the page sets its
figures to that before asking — the same thing `startRecordedSow` already does with the opening row
(`test_the_end_of_turn_move_is_two_beats_that_conserve_everybody`).

**The Abbey is recorded and not drawn.** It is a pool on the player board this board does not have,
so it is in `moves`, because what the engine offers is a fact about the engine, and out of `lit`,
because `lit` is what may be lit. `undrawable` names it, which is what tells "a target I am
choosing not to draw" apart from "a target the recording forgot" — the same split `selected_duty`
has had since the sow page refused to draw it. It also made the recorder measure a move it could
not measure before: the acolyte leaves the board's nine without arriving at any of them, so one
number goes down and no number goes up, and the Abbey's own count is what confirms where they went
(`test_the_abbey_is_recorded_and_the_board_does_not_draw_it`).

**The chip can reach the phase before the walk can reach the question**, which is the one place
this is harder to read than a return. A Dormitory question is the recording's root, so it is up
the moment you load it; a Library question is past a whole sow and a confirmed action. Pressing
*End of Turn* early used to leave the heading saying one thing and the line underneath still
quoting the sow — so the status line now answers for the phase the board says it is in, and a
walk answers only where its own question is asked (`askedIn`). When the question is still ahead
the line says so rather than describing a move you cannot make
(`test_the_line_answers_for_the_phase_the_board_says_it_is_in`).

**The end-of-turn question is reached by confirming, and the browse that showed it is gone.**
This was the asymmetry that made Library hard to find, and it was reported as broken twice before
it was believed. A Dormitory return is the recording's *first* node, so loading it puts the
question straight on the board; Library's is the *last* thing in a turn, reachable only by walking
a sow, choosing a duty and confirming. Pressing the phase chip used to borrow a recorded question
so the phase had something to show — a blank board under a heading cannot be told apart from a
broken one. The chips are a readout now: the confirm is the only way between phases, so there is
no gesture to show a question nobody reached, and `showEndTurn()` went with it rather than
staying as code nothing calls. What the board shows instead is your own turn's question, asked of
the engine, with the reason said out loud when there is none
(`test_the_end_of_turn_question_is_reached_by_confirming_and_not_by_browsing`, and
`test_a_confirmed_turn_that_asks_nothing_still_says_what_happened` for the silent case).

**A confirmed turn that asks nothing still says what happened.** Walk from the City, take the
Tithe on the tile already selected, confirm — and the engine offers no step, because the sow
emptied the City and a Tithe brings nobody home. The board used to do nothing at all for that:
no phase change, no tiles, no sentence. Correct and silent cannot be told apart from broken, and
it was reported as broken. The turn now ends either way; what differs is whether there is a
question in it, and the line carries the reason — read off the leaf, which knows that this tile
would have asked after its action (`test_a_confirmed_turn_that_asks_nothing_still_says_what_happened`).

**All eight pulse, and they pulse in turn.** The targets are config-derived, so the answer here is
always "anywhere" — which is a true thing to see and not noise. But eight is double the widest the
pulse had ever been (a route lights one or two, at most four), and on one clock the whole wheel
flashed together. Each tile now lags by where it sits, read off the clock angle it is drawn at, so
the pulse travels the ring the sow already moves over
(`test_the_pulse_travels_round_the_wheel_rather_than_flashing_at_once`).

**And a duty action is choosable only in the phase that asks for one.** "Outside Action Selection
every duty is open" was never a claim about the game — it was the honest state of phases that were
labels with nothing behind them. One by one they stopped being labels: Beginning of Turn asks a
Dormitory return, Sowing walks a recorded sow, End of Turn sends somebody out, and none of those
questions is "which duty do you act on". So the rule collapsed to `actionPhase() && standsOn(...)`.
In the other three the cards wear their charcoal picture, they do not warm under the pointer,
neither they nor the Tithe can be chosen, the gold comes off the chosen duty's frames — which
would otherwise say "chosen" over pictures saying "out of reach". It is one
line, because `takeable()` is the single predicate all four readers already ask
(`test_a_duty_action_is_choosable_only_in_the_phase_that_asks_for_one`). The tiles themselves
still answer: a return, a sow step and a Library move are different questions on the same tiles.

The phases are not symmetrical in *why* — before Action Selection the choice has not been offered,
after it the choice has been made — and that is worth remembering even though the answer is now
the same in both directions.

**And the clause that said why has gone, with the rest of the hover's voice.** The status line used
to describe whatever the pointer was over and append "no Acolytes present" where that was the
reason; it carries the phase's instruction now and nothing else, so a tile out of reach answers in
colour alone — charcoal pictures, no warming under the pointer, a press that does nothing. What a
duty action does, and why it cannot be taken, are going onto the duty action images, where they sit
beside the thing they are about rather than a board's width above it
(`test_the_status_line_says_what_to_do_and_the_pointer_cannot_move_it`).

**Declining is the engine's answer here too.** `legal_actions` on the resolved state returns exactly
one thing, an `EndTurnAction` — so refusing is a branch and not an escape, and the recording carries
it as `decline`. It is not spelled `skip`, because the two have different shapes: a skip names the
node to continue into, and declining the end of a turn names none, since what ends is the turn. The
gesture is the phase chip after the question, which the page reads off the phase order rather than
naming — *Sowing* for a return, and, wrapping, *Beginning of Turn* for this one.

---

### A turn is four phases, and the confirm crosses every boundary

The board used to carry you: the sow ended and you were in Action Selection, a return landed and
you were in Sowing. Nothing was wrong with where you ended up, but no boundary was ever crossed on
purpose — and a phase nobody enters deliberately is a phase nobody can be offered a second attempt
at. Every boundary is a press now, and every recording opens at the beginning of a turn rather than
wherever its first node happens to sit.

| phase | what you do there | the press |
|---|---|---|
| Beginning of Turn | bring one home with Dormitory, or don't | always offered |
| Sowing | walk the sow | offered once the walk is out and the hand is empty |
| Action Selection | choose an action, or a Tithe and its resource | offered once something is chosen |
| End of Turn | send one out with Library, or don't | always offered |

**The two outer phases are always ready**, because taking either building's offer is optional and
there is nothing to wait for. The two in the middle have something to finish. The marks are
absolutely positioned, so a hidden confirm moves nothing beside it — which is what will keep a
per-phase redo icon still when it arrives.

**And a turn is one thing a copy can be taken of**, which is what a phase you can restart needs.
Where a recording has got to used to be five loose globals — the node being asked, the tile a
return was answered from, the leaf, whether the question was reached or demonstrated, and why the
engine asked nothing — written by nine functions, four of which each carried their own list of what
to put back. The lists did not agree, and they were right not to: `commitTurn` keeps the leaf on
purpose, because what the engine offers after a turn depends on the path the sow took, while
`stopRecordedSow` kept the leaf and the shown question only by not mentioning them. Nothing said
which of those was a decision. They are one object now, and `setWalk` sets all of it: anything a
caller does not name goes back to nothing, so a site that keeps something has to say which thing,
and that is where the reason goes.

The board's own state is copied the same way. The opening snapshot used to list eleven of `S`'s
keys in source, under a comment claiming it took whatever was there; it was complete, and would
have stopped being complete the day a twelfth arrived, with the symptom appearing in whatever
restored it rather than in the new field. `snapTurn` reads `S` instead, bar one short list of what
is not part of a turn — edit mode, which belongs to the lab — and carries the walk with it, because
a restore that put the board back and left a walk standing would hand you an opening position with
the engine still mid-sow across it. Reset is one moment that wants that copy and the start of a
phase is another (`test_a_turn_is_one_thing_a_copy_can_be_taken_of`,
`test_the_board_can_always_be_put_back_the_way_it_opened`, which sends a key the page's source
never names through the round trip).

**And the restart is what the boundary was for.** A phase nobody enters on purpose is a phase
nobody can be offered a second attempt at; now that each one is entered by a press, each one can be
begun again. The restart mark sits directly above the confirm — the two are one gesture's opposites,
and the confirm keeps the foot of the column because it is the mark that ends a turn — and it puts
the board back to the state the phase opened in: the sow unwalked, the action unchosen, the
building's offer untaken. It restarts the phase and goes no further: the turn before it is not
undone, and pressing it does not also advance.

What it restores is `snapTurn`, the copy the reset already uses, taken at a different moment. The
copy is armed in `sowDraw` rather than by each transition remembering to take one — every
transition ends in a redraw because nothing appears otherwise, so a new way into a phase cannot
forget it, which is the mistake this file has made twice before. It is cleared outright where the
board is *replaced* rather than moved on: loading a recording and pressing reset both land at the
beginning of a turn, frequently the phase already on screen, so the phase alone cannot notice them
(`test_the_one_restart_is_always_there_and_wears_geometrys_own_name`, which loads one recording over another to
check exactly that, and drives all four phases of every recording). The mark is never hidden, unlike
the confirm: restarting a phase nobody has touched costs nothing, and a control that came and went
would be a second thing to read in a column whose job is to be read at a glance.

**Declining is this press too.** Press it at the beginning having used the return and the walk is
already down its branch; press it having taken nothing and it takes the branch the recording kept
for exactly that. So the phase chips went back to being navigation: pressing *Sowing* used to BE
declining, which made one control half a way of moving around the board and half an answer
(`test_a_turn_is_two_phases_and_the_last_acolyte_crosses_the_first_boundary`).

**Whose click it is asks where the question belongs, not whether a walk is running.** "A running
walk owns the board" was safe for as long as the walk put the board in the phase its question was
asked in — there was only one question going, so any click during a walk was that question's.
Opening every recording at the beginning of a turn broke that on purpose: load Library and the walk
sits at the sow's first question while the board is at the beginning of the turn, where that
question is not asked, and clicking an Acolyte lifted a fistful as though you were sowing, into a
hand this phase does not draw — the figures left the tile and appeared nowhere at all.
`sowAsksHere()` compares the phase a question belongs to (`askedIn`: a relocation by its `when`,
anything else the sow) against the phase the board says it is in. A Dormitory return is asked at the
beginning of a turn and still answers there; a sow node is not, and the press falls through to
looking at that duty, which is what a press means when nothing is being asked of the tile. The City,
the duty tiles and the pointer that says the City is pressable all read that one predicate, so none
of them can invite a click another one refuses
(`test_a_click_reaches_the_walk_only_where_the_walk_is_asking`,
`test_the_city_takes_the_click_that_lands_a_return`). With no walk at all it is the sow phase and
nothing else, which is the by-hand sow.

**And a walk that is over is not a walk that was never there.** The recorded sow puts itself down
at its leaf — `WALK.at` goes back to null while the phase waits for the confirm — and for that gap
"no walk" was read as "sow this by hand": pressing a duty you still stood on lifted somebody into
the hand with every offer already gone, so there was no tile that would take them, and the full hand
withdrew the confirm as well. The turn could not be finished and Reset was the only way out. The
hand-worked sow is therefore what happens when no recording has sown this turn, which `WALK.leaf`
answers — it is the walk's address, set at the leaf and cleared when the turn ends
(`test_a_finished_sow_cannot_be_started_again_by_hand`). Holding the walk open at its leaf would
have prevented the lift too, and would have taken away the boundary the confirm exists to cross.

**A sow worked by hand has no walk to ask**, so the only completion it has is an empty hand. That
means an empty hand reads as finished even before one begins — honest rather than clever, since
nothing recorded it and refusing would strand anybody sowing by hand. A full hand is the one state
that certainly is not finished, and that is what the press waits on.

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

**Dormitory is a different shape in the engine, and that is the whole of the work it needed.** Kogge
and Cloisters are FIELDS ON THE SOW — `sow_route_building_id`, `sow_route_omitted_location` — so a
turn that uses them is still one `FullTurnAction` and `legal_actions` offers it whole. Dormitory is a
`BuildingRelocationStep`: `turn_steps()` offers it, `apply_turn_step()` hands back a NEW STATE, and
`legal_actions` on that state offers a DIFFERENT SOW. In `dormitory_2p` the opening offers 46 whole
turns from three origins; take the return from north_east and it offers 30 from two, because an
acolyte that was standing on a duty is now in the City. So a recording of one is two stages, and
each branch is walked from its own state with its own node ids.

What the step MOVED is measured rather than assumed: the seat's acolyte row before and after
`apply_turn_step` differs by one leaving and one arriving, so `from` and `to` are read off the
engine's own two boards. Inquisition (City → Duty) and Library (City → Duty or Abbey) are the same
step type with the same field and move people the other way; recording one needs its name and no
new projection (`test_what_a_return_moves_is_measured_from_the_engines_two_boards`).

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

**Exists.** Every mark in section 3, guarded. Four recordings — the plain sow, Cloisters,
Dormitory and Library — found by the build rather than listed, named by what they cover, and chosen
from a picker that loads nothing until the walk button is pressed. The question before the sow,
asked in Beginning of Turn, and the one after the turn, asked in End of Turn once the commit is
pressed — each answered in two beats or declined with the phase chip after it. The steps that have one answer taken automatically, one
every half second, each with an acolyte landing and a cue. The hand, including its overflow tag, drawn at the
board's own figure and standing on the City's line. Lifting and putting down, which move people
between two lists and contain no rule. The recorded walk, with a control that starts and stops it
and a reset that puts the board back exactly as it opened. The refusal to light anything the
recording did not offer.

**Does not exist.** Any rule behind the Merchant's step: it walks because a button was pressed,
not because a round ended, and the counter it stands on is not yet the counter you may take. A
footfall of its own for `place` — it borrows set 1's click, and the build
says so every time it runs. Any live connection to the engine. The Abbey as a place on this board:
Library may send somebody there and the recording says so, but there is nowhere to draw them, so
the target is carried and not offered. Anything a committed turn does beyond moving acolytes — the
resources, the piety and the score are not modelled, and the commit's cue still stands in for all
of it. An Inquisition recording: it is the same `BuildingRelocationStep` the page already walks,
asked in the same phase as Dormitory. A Kogge recording — it needs nothing new from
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
   Partly answered: they live in `ui/board_v2/sow/recordings/`, the build finds them and the picker
   names them from the recording. Still open is more than one position per reach.
4. **A return where the choice is wider.** `dormitory_2p` offers two tiles and a refusal, which is
   enough to make the question real. A seat standing on six would say more about whether a pulse on
   six tiles in Beginning of Turn reads as a choice or as noise — and `movement_2p`, which owns Dormitory
   alongside Cloisters and a hireable Inquisition, would say what the phase looks like when more
   than one building is asking at once.
5. **The end of a turn.** Library relocates after the resolution, which is a phase this board does
   not have and the recorder does not reach: `turn_steps` offers it only once `resolution_committed`
   is set, and a recording stops at `selected_duty`.
6. **The pace.** Half a second between automatic placements is a first guess, held as a constant
   rather than a slider. A long forced run is several seconds in which the board is busy and you
   are not, which is what the off switch beside it is for.
7. **Touch.** Hover carries one of the five marks. Nothing here works out what replaces it.
8. `configs/duties.json`'s eight entries over a different effect vocabulary.
