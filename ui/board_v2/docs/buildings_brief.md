# Buildings on the board — where they go, and how they are chosen

Working notes from deciding how the twelve buildings reach the screen. The first version of this
file was written before anything was drawn. This one is written after a day of mockups on the
real built page, judged at true game size, so the numbers below are measured rather than proposed
and several of the arguments in the first version are recorded here as wrong.

**Rules of this file.** It does not restate what the code already states: constants are named
rather than copied, so a number here is one that is part of an argument rather than part of the
layout. Where a claim is already held by a test, the test is named. Where something is an opinion,
or still open, or was got wrong first, it says so — the wrong turns are kept because most of them
were only found by following them.

**Status.** Nothing in this file is in the generator yet. Every measurement comes from mock pages
built by injecting a script before `</html>` of a built board; those pages are not in the repo.

---

## 1. What the UI has to carry

Twelve buildings are drawn at setup, four of each level, out of a catalogue of 24 that holds eight
at each level. They arrive one at a time as the rounds pass, so which twelve and when are facts
about the game being played rather than about the board. **Every building has a round at which it
becomes active**; none of the twelve is live from the first round.

A building in the market can be **hired** — one resource, and you have its effect for the turn —
or **built**, with the Construct Building duty action, after which the owner has the effect for
nothing and keeps it. A building somebody else owns can still be hired, and the payment goes to
that player rather than to the bank.

The hire cost is one resource of the type the Merchant's tile provides, and the Merchant moves, so
the cost changes from round to round. **The board already shows this**: the Merchant's tile lights
on its own tithe resource and nowhere else
(`test_the_merchants_tile_is_lit_on_the_resource_and_nowhere_else`). That has a consequence worth
stating early, and it survived every redesign below — the price is a fact about the round, not
about the building, so the twelve do not each need a price on them. It also means affordability is
one fact about the whole column rather than twelve facts about cards: if you cannot pay, you
cannot pay for any of them.

---

## 2. Where they go, and the three places that were wrong

**Not on the player boards.** A building can be hired from the player who owns it, so putting each
one with its owner scatters the thing you are shopping from across the whole screen. There is a
second reason, which is the stronger one: a building that moves when it is built changes position
at exactly the moment it becomes interesting to everybody else, and a player who has learned where
the Mint sits has to find it again the first time somebody builds it.

**Not in the action row.** This was the first version's answer and it is wrong. The two duty
action cards are 494 × 247 each, 1004 across with their gap, and the argument was that during
Beginning of Turn they show a duty nobody is choosing, so the space is idle. Idle is not the same
as sufficient. Twelve buildings and their detail do not fit 1004 × 247 without miniature icons and
invented marks, and five successive mockups of that region failed for the same reason each time:
everything had to shrink until nothing could be read. The wrong turn is kept because it took five
attempts to stop taking it.

**Not a whole-board mode either.** The next attempt gave the twelve the entire canvas and was
refused in one sentence: the duty wheel must be visible at all times. That is the constraint that
decided everything after it.

**They go down the right-hand edge of the board**, in a column, with a detail frame above them in
the duty cards' row. The wheel never moves, the cards never move, and nothing on the board is
hidden to show a building.

---

## 3. The home, measured

All numbers are board units; the board module is 1400 × 1200 inside a 2039 × 1200 game canvas with
the board right-aligned, so there are 639 spare on the left. At a 1512-wide window the stage scale
is 0.742, which is the number that decides whether anything is legible.

**The frame** sits in the cards' row as a third card. Its left edge is 16 past card B's right
edge, which is the same gap the two cards have between them, and its top and height are the
cards': y 55, height 247. Its right edge is 1372, which is the column's right edge. Width 324.
Its outline, radius and background are read off card A at paint time rather than copied, so it
cannot drift from the cards it sits beside.

**The column** is 134 wide and 810 tall at canvas x 1877. Its last card's bottom is aligned to the
bottom of the lowest duty icon plate on the board, found by measurement at paint time, not to a
number. Twelve cards, 62 tall, 6 apart — every gap the same, which an earlier version got wrong by
building the column as three per-level grids and leaving the level gaps at zero.

**The row height of 62 is the duty icon plate's height**, taken from a live `.iplate`. That is the
single most load-bearing measurement in the design: it is what makes a building card the same size
as a thing the board already asks you to look at.

**The spare 639 is no longer the player boards' alone.** The first version refused the spare column
on the grounds that the player boards need it. That is still true and is now a live collision:
the buildings take the right edge of the *board*, not the spare column, so the two no longer
compete — but the frame and the column together occupy the top and right of the board, and where
the player boards go is not settled.

---

## 4. What a card is

A card is a duty plate. Its fill, border and corner radius are read from a live `.iplate` when the
column paints, so the twelve are the board's own furniture rather than a lookalike. An earlier
version framed each card in the duty cards' edge colour instead; filling them was better, because
an outline reads as a hole and a filled plate reads as an object.

A card carries its building's **name** and nothing else by default. The name is set in the duty
cards' own title style — uppercase, tracked, the same family and weight — at 13 rather than 14, so
the column and the cards read as one system. At the stage scale that renders near 9.6px, which is
small for tracked capitals and wants checking on glass rather than in a crop.

Four channels carry state, and they compose, which is why there is so little else on a card:

- **The name's colour** is liveness. Live is `#f8e8c8`, which is not a chosen value: it is the
  duty icons' own ink, sampled from the `seal:ordination:actionA` asset. Not-yet-live is a neutral
  `#8a8a8a`. Donated is `#b5503f`, which **is** invented — the board's custom properties contain no
  red at all, and this is the one value on screen with no provenance.
- **A 3px left edge in the seat colour** is ownership, from `hood.SEAT_SWATCH`. No edge means the
  market.
- **A faint gold wash** is the current selection.
- **The round it goes live**, at the foot of the card, smaller and in the name's own colour —
  **only on cards that are not live yet**. Present means waiting; absent means arrived. The field
  is gated on the colour so the two cannot drift apart.

"Yours and free to use right now" is therefore not a fifth mark: it is your seat edge plus the live
colour. "Someone else's and spent" is their edge plus grey. Each new mark would multiply against
all of these, which is the argument for stopping at four — with one sanctioned exception, the
in-effect light of section 11, which carries the one state these four cannot reach.

**The one thing worth adding** is the duty-bonus seals and their `+1`. They pass the test the rest
fail: you need all of them visible at once, while your eye is on the wheel, to decide which duty to
take, and selecting one building at a time is exactly what destroys that comparison. Only three of
twelve carry one, so they are sparse. They are not in the mock column because the width was not
there before the wheel moved; see section 9.

Level, category, effect text, hire cost and build cost are all deliberately absent. Each is either
constant across the twelve, derivable, or read after you have already chosen — and anything you
only want after choosing belongs in the frame.

---

## 5. What the frame is

**The frame is the record of the decision, not a mirror of the pointer.** It shows the building
you have selected, not the one you are hovering. That was a deliberate choice over the obvious
alternative: a hover readout makes the frame twitch at every mouse move and shows nothing when the
pointer is anywhere else, whereas a selection is a thing you are in the middle of doing.

Its title is the selected building's name, set in the cards' own `.nm` element, so BUILDINGS,
DEVOTION and SILVERSMITH read as a row of three. With nothing selected the title falls back to
"Buildings" and the body says what to press. One consequence to be aware of: from the first click
onward the word "Buildings" never reappears, so the region loses its own name on screen.

The body is the duty seals and their amount, the effect text in full, and one status line at the
foot — whose it is and what the hire costs you. Descriptions run 44 to 148 characters, median 81;
at this width the median is one line and the worst case, Mill, is three.

**There is no building art yet.** The frame is 324 × 247, which is 240 × 183 on screen, and it is
the only place on this board with room for a picture. If art exists it goes here.

---

## 6. Choosing: one at a time — a reversal

**One building is selected at a time.** Pressing another replaces it; pressing the same one clears
it.

The first version of this file said the opposite, in a whole section: selections accumulate, press
to add, press again to drop, and the confirm pays for the set. That was written from an earlier
statement that a turn may hire more than one building, and it is now reversed by decision.

The reversal leaves one thing unresolved and it should not be lost. If a turn can still hire more
than one building, then a hire has to be committed before the next can be selected, and the
buildings already hired this turn need a signal of their own on the card — the column has no state
for "hired" today. If instead only one hire per turn is possible, nothing is needed, but then the
separate rule that *one building can only be hired once per turn* becomes redundant. Which of
these holds decides whether section 4's four channels need a fifth.

What survives from the first version is the reason click-to-hire is wrong: you cannot read what a
building does until it is selected, because the effect lives in the frame, so a press that hired
immediately would mean paying before reading.

---

## 7. Windows: what the engine actually has

This section replaces the first version's "which phase is asking", which described a hire phase
that does not exist. Verified in the repo rather than recalled.

**There is no hire phase and no standalone hire action.** A hire rides on the step it enables.
`FullTurnAction` carries `hired_building_id`, `bank_payment_hired_building_id`,
`free_hire_enabler_building_id` and `hire_payments` — a tuple of building id and resource — and a
step carries `hire_text`. `BuildingConversionStep`, `BuildingActivationStep` and
`BuildingRelocationStep` each carry `building_id`, `source` and `hire_payment`.

**Hiring is free of the action economy but not free of cost.** `hire_payments` is a payment. The
existence of `free_hire_enabler_building_id` and `_WagonYardFreeHireOption` means a genuinely free
hire is a named exception rather than the rule.

**A building can be used once per turn, by anybody.** `turn_progress.used_buildings` is a
frozenset of ids cleared per turn, and `pilgrim/rules/transition.py` refuses with "Building
already used this turn: <id>." at four separate call sites. The check is on the step's
`building_id`, not on who is acting, so owning a building does not exempt it.

**"Window" is the engine's word, and it does not mean a turn.** `WINDOWS = ("beginning", "sow",
"end")` lives in `tools/capture_play_payload.py`, and `play_server.building_ability_windows_payload()`
builds them. A window is a moment *inside* a turn at which a building's ability may be offered.
There is a fourth, `setup`, used while the phase is `TurnPhase.SETUP_SOW`.

The mapping to the board's four phases is close but not one-to-one, and the difference matters.
`play_server` assigns the window per step: `setup` during setup sow, otherwise `end` once
`resolution_committed` is true, otherwise `beginning` for the first step and `sow` for every step
after it. So **Beginning of Turn and End of Turn are windows in the engine's own naming, while
Sowing and Action Selection both sit inside the single `sow` window** — a fully named action is
still a preview until Confirm commits its resolution, and Confirm is what flips you into `end`.
The board's four phases subdivide the sow window for the player's benefit; the engine does not
need to know about it.

**Mid-sow, almost nothing is usable.** `building_ability_windows_payload` rewrites every source to
`usable=False` with reason `MID_SOW`, except permitters, on the grounds that a permitter is not an
activation to fire at one instant — its effect is already live across the turn, including the sow
where it can alter an action's payment. The consequence for the column is that the twelve go
largely grey the moment the sow starts and come back at Confirm, so **the live colour changes
twice per turn rather than once per round**.

**The hazard the first version named still stands**: a player opens the buildings region during
Sowing to look something up, selects one to read its effect, confirms the sow, and has hired a
building. The safe statement is that the confirm of a phase cannot see a selection the phase did
not ask for. The windows above are where that rule is enforceable from data rather than from the
page.

---

## 8. The controls, and the view switch that is no longer needed

The first version gave the `hire` mark a job as a **view switch**, with a long argument about
defaults per phase, overrides, and whether a sixth mark was needed. **All of it is deleted.** The
column is always visible and there is no second view to switch to, so there is nothing to toggle.
That is the clearest gain from moving the buildings out of the action row.

The controls themselves moved while this was being worked out, and the arrangement is worth
recording because it is a change to the board rather than to the buildings:

- The two control columns in the top right are gone. All five marks — hire, map, redo turn, redo
  phase, confirm — sit in one row centred under the City, in the gap between the City and Build
  Roads, 32 clear above and below.
- **That row carries no plate.** A duty plate means a thing with state; these are verbs. Framing
  them made them read as a thirteenth duty and lied about the hit target, which is the whole
  plate for a duty and only the glyph here. The same reasoning is why the building cards *do*
  carry the plate: they are selectable things with state, so the resemblance tells the truth.
- The round counter sits top right on the status line, its box taken from `#statusText`'s own
  rect so it shares that line exactly, right-aligned to the frame's right edge. It is gold.
  **That is worth questioning**: gold on this board has meant "you may choose this" — it is why
  the phase marker was refused it — and a round counter is the least interactive thing on screen.

---

## 9. The wheel, centred

The wheel is centred on the two duty action cards, so the middle column of duty tiles is
symmetrical about the gap between the cards. The cards span 28 to 1032, centre 530; the gap runs
522 to 538, centre 530; the wheel's span now centres on 530.

**It costs 27 pixels.** The wheel is 1114 wide, so centring it on 530 puts its left edge at -27 —
past the board module's left edge, where the board was clipping the Allocation icon plate in half.
The mock turns the clipping off and the overspill lands in the 639 spare, which is why nothing is
cut. That is a mock trick and not a design. The real options are to move the two duty cards right
so their centre moves with the wheel, to widen the board module, or to decide deliberately that
the wheel is drawn partly in the free column.

Centring also frees width on the right, which is where the duty-bonus seals of section 4 would go.

---

## 10. An owned building needs no control at all

Using a building you own costs nothing, and its effect is not something you press: it changes what
is possible. **The board already draws this and has for some time.** Kogge and Cloisters are owned
buildings, and the sow offers their routes — a reach is the set of buildings the player holds, and
the recordings carry that set.

What the board cannot do today is say *which* building is making an offer. The sow lights more
tiles and the player is left to know why. The column is where that becomes legible, and it needs
no new mechanism: the building is on screen, in its owner's seat colour, while its effect is
widening the sow.

There are special cases here. They are deferred deliberately and should not drive the shape of
any of the above.

---

## 11. In effect: the light down the left of a card

**To be implemented.** What it means and how it behaves are settled below. How it is drawn is not.

### What "in effect" means

A building is **in effect** for a player when that player owns it, or has hired it this turn. In
effect does not mean used, and it does not mean usable at this instant: it means the building's
effect is available to that player, widening what they may do. It is a condition, not an action,
and it is what makes section 10's complaint answerable — the sow lights more tiles and the player
is left to know why, and the in-effect cards are the answer to "why do I have that route?".

### What it adds that the four channels cannot

Owned-by-you is already carried: your seat edge next to a live name. The state the column cannot
express today is **hired this turn** — a hired building has no seat edge and no state of its own,
yet it works for you until the turn ends. That case is what the mark mostly earns its place on.

It earns a second, smaller thing on the owned case: without it the player scans twelve bars for
their own seat colour, which is a cost paid every turn rather than once.

### Seat colour, not gold

Gold on this board means "you may choose this". A building in effect is not a choice, it is a
condition — the same argument that kept gold off the phase marker. The player's own seat colour
says "this is working for you", and it matches the mist the sow already draws where a player has
acolytes, which is where the instinct for reading this mark comes from.

### Where it sits, and why one mark covers both cases

Down the left of the card, outside it. On a building you own the light sits over the existing seat
bar and reads as that bar being lit. On a hired one it sits where no bar is and reads as
temporarily yours. One idea, two cases, no second vocabulary — and the bar underneath says which
of the two it is.

### Motion

This is a standing condition, running every turn, on several cards, at the edge of vision. That is
exactly how a board acquires a permanent distraction, and it is not the same thing as the sow
mist, which is transient and tied to a decision being made now. **The steady state should be
still or nearly still, and the energy belongs in the moment a building enters effect** — the
instant that actually carries news.

### The mid-sow combination

Section 7's `MID_SOW` rule makes almost everything unusable during the sow, so **grey plus lit is
a real state**: the card is switched off while something of yours is plainly still burning beside
it. That reads correctly, but it is the kind of combination that looks like a bug until it has
been seen, so it wants mocking as a state in its own right and not only in the clean case.

Mocking it earned its keep immediately, in a way that had nothing to do with the light. The
go-live countdown of section 4 was gated on the name being grey; mid-sow greys everything, so five
cards began advertising rounds that had already passed. It is now gated on the arrival round
against the current round, which is what it should always have been. **The colour gate only worked
while grey meant exactly one thing**, and that is the general lesson: a field derived from a
presentation value breaks the first time that value acquires a second cause.

### How it is drawn is still open

Two CSS attempts were made and both were refused, and they are kept here because the second was
only reachable through the first.

The first was a soft radial bloom beside the card with its opacity breathing. That is a lamp
sitting next to a card rather than light, and pulsing opacity is the cheapest motion there is.

The second treated it as light on a surface: a hairline seam at the card's edge as the source,
brightest at its middle; a rake falling across the plate, composited in screen so it adds light
rather than painting colour; a directional, blurred spill outside with no circle in it; fine
fractal-noise grain over both, because a clean gradient is what reads as CSS; nothing blinking;
and an optional specular drifting down the seam over eleven seconds. Closer, and still not the
register wanted.

What CSS cannot reach is a light with physical size and true falloff, anything volumetric, and the
plate's own edge catching the light as a material. So **the next attempt is rendered art rather
than more CSS** — which, if it is a sprite or a short loop, has to be inlined like everything else
on this board and costs bytes per building state rather than per building.

---

## 12. What can be built today, and what has to wait

Hiring needs to know what the player holds, because that is what decides which cards are live.
**This board has no resource state at all** — the sow is driven by recorded offers and the board
has never had to know what anybody is carrying.

So the first version is the view and not the transaction: the column, the four channels, the
frame, and the phase rule about when a selection means anything. Nothing hireable yet. That is the
same order the placement cue was built in — named, carried, and silent for a while before it had
anything behind it.

Three things it needs from the start. The names and the effect text come from
`configs/buildings.json`, the way every other piece of wording on this board comes from data and
not from the page; the catalogue is pinned by `tests/test_building_tooltips.py`. A card needs its
building's arrival round, which is a fact about the setup and so comes from the scenario rather
than from geometry. And the frame and the column both take their type and their plate from live
elements at paint time, which in the generator means they are siblings of the cards and the plates
rather than copies of their CSS — the mock has to carry computed values across by hand and that
is the one piece of it that should not survive into the build.

---

## 13. Still open

**How the in-effect light is drawn.** Section 11 settles what it means and how it behaves and
leaves the rendering open; two CSS attempts were refused and rendered art is the next thing to
try.

**Whether more than one building can be hired per turn**, which section 6 leaves unresolved and
which decides whether a "hired this turn" state is needed on a card. Note that section 11 now
depends on the answer: in effect includes hired-this-turn, so if several hires are possible the
light may be on several cards at once.

**Whether building art exists.** There are building *sounds* in the tree, one per building.
Whether there are pictures decides what fills the frame's 324 × 247. If art is made, it wants
designing as a mark rather than a picture: at 52 a drawing reads as a silhouette, and a mill, a
chapel, a bank and a guild hall all collapse into "building with a roof" at that size.

**The red.** `#b5503f` is invented and is the only value on the board with no provenance.

**The 27 pixels** of section 9: cards right, board wider, or deliberate overspill.

**The neutral grey.** `#8a8a8a` replaced the board's own warm `--dim` because at 13px on black the
warm grey read as a dull gold. It is now the only cool value on screen.

**Where Season End goes.** The round counter found a home; Season End has not.

**What a deferred effect looks like on a card.** One catalogue entry is `deferred`, so a market can
hold a building that does nothing yet. Offering it as a hire would take a resource for no effect;
saying nothing would be worse.

**Where the player boards go**, now that the frame and the column have the top and right of the
board and the spare 639 has the wheel's overspill in it.

**Whether the twelve should be sorted by arrival round.** In the mock the five not-yet-live
buildings happen to be the last five, so the column splits cleanly into live above and waiting
below without a divider. If the real order is not sorted by arrival the countdowns scatter through
the column and read as noise rather than structure.

**The special cases around owned buildings**, which section 10 defers.
