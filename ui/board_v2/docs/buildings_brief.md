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

**Status.** Most of this file is now in the generator, which is a change from the first version
and from the second. Built and shipped: the home and the measured card of sections 3 and 4, the
word frame of section 5 (without its art), the one-at-a-time choosing of section 6, the centred
wheel of section 9, and the in-effect mark of section 11 — though that last was built differently
from the way this file specifies it, which section 11 now records.

Not built: the building art and its ground, deferred until the art exists; the player boards,
which section 13 still leaves homeless.

Measurements from before the build came from mock pages injected before `</html>` of a built
board, and those pages are not in the repo. Measurements added since come from the real page.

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

- **The name's colour** is liveness. Live is the board's own `--ink`, `#e2d7bc`, which is what
  the build actually ships: `BUILDING_LIVE` is `var(--ink)`, so the column cannot drift from the
  rest of the board's lettering. (An earlier draft of this file said `#f8e8c8`, the duty icons'
  ink sampled from the `seal:ordination:actionA` asset. That was the mock's value and it did not
  survive into the generator; the sampled ink is close enough that the difference was invisible in
  a crop, which is how it went unnoticed.) Not-yet-live is a neutral `#8a8a8a`. Donated is
  `#b5503f`, which **is** invented — the board's custom properties contain no red at all, and this
  is the one value on screen with no provenance.
- **A 3px left edge in the seat colour** is ownership, from `hood.SEAT_SWATCH`. No edge means the
  market.
- **The card's own frame, in the name's colour**, is the current selection — gold when live, grey
  when waiting, red when donated. A faint gold wash was the mock's answer and is superseded by
  section 6: once a card that has not arrived can be selected, a gold mark on it would make gold
  mean two things.
- **The round it goes live**, at the foot of the card, smaller and in the name's own colour —
  **only on cards that are not live yet**. Present means waiting; absent means arrived. The field
  is gated on the **round**, not on the colour — an earlier draft of this file said the opposite.
  The colour acquires other causes, the sow greys almost everything mid-sow, and a field derived
  from a presentation value breaks the first time that value means a second thing.

"Yours and free to use right now" is therefore not a fifth mark: it is your seat edge plus the live
colour. "Someone else's and spent" is their edge plus grey. Each new mark would multiply against
all of these, which is the argument for stopping at four — with one sanctioned exception, the
in-effect light of section 11, which carries the one state these four cannot reach.

**The one thing worth adding** is the duty-bonus seals and their `+1`. They pass the test the rest
fail: you need all of them visible at once, while your eye is on the wheel, to decide which duty to
take, and selecting one building at a time is exactly what destroys that comparison. Only three of
twelve carry one, so they are sparse. They were not in the mock column because the width was not
there before the wheel moved; the wheel has since moved and shipped, so that reason has expired
and the seals are a decision rather than a blocker. Note that they are the one place a symbol is
still proposed anywhere in this region — the frame of section 5 is words throughout.

Level, category, effect text, hire cost and build cost are all deliberately absent. Each is either
constant across the twelve, derivable, or read after you have already chosen — and anything you
only want after choosing belongs in the frame.

---

## 5. What the frame is

**The frame is the record of the decision, not a mirror of the pointer.** It shows the building
you have selected, not the one you are hovering. That was a deliberate choice over the obvious
alternative: a hover readout makes the frame twitch at every mouse move and shows nothing when the
pointer is anywhere else, whereas a selection is a thing you are in the middle of doing.

Its title is the selected building's name, set in the cards' own `.nm` element, so the frame,
DEVOTION and SILVERSMITH read as a row of three.

**It is never empty.** An earlier version fell back to the word "Buildings" with the body saying
what to press, which had the awkward consequence that from the first click onward the region lost
its own name on screen. Instead: *each turn opens on the most recently arrived building.* Because
the column is sorted by arrival round and then by name, that is simply the lowest live card in the
stack — and at game start only one building is live and it is also the top card, so "the first
building" and "the most recently arrived" are the same rule and there is no special case for the
opening turn. Within a turn the selection follows the player's clicks; it resets at the turn
boundary, not at a phase boundary.

The rule earns its place rather than merely filling a hole. It changes only when a building
arrives, so it holds still for several rounds at a stretch and then, on the round one shows up,
every player's turn opens on the new thing. That is an announcement for nothing.

### The three registers, measured

The frame is 324 × 247, beside two action cards that are 494 × 247 each.

The text needs far less of that than it looks. All 24 effect strings were measured in Georgia at
the frame's inner width of 304, with the resource tokens already replaced by words: the shortest
is 40 characters, the median 82, the longest Mill at 142, and at 12px/1.55 the worst case is
**three lines — 56px**. Eight of the 24 fit on one line. So the prose wants about 60 of the 247
and the picture can have the rest.

That makes the image 324 × 162, which is exactly 2:1 — the ratio the two action cards beside it
use and the ratio `duty_art_lab/prompts/panels/*.md` already composes to, so the frame reads as
the third card in the row rather than as a panel that wandered in.

**Two single lines sit on the picture, and the prose sits under it.** The name goes top left,
exactly as the action cards carry theirs, and one status line bottom left; both use the board's
three-shadow stack. This follows from a rule the board already committed to — the dark goes on the
letters, not over the picture, which is why a scrim was refused. That rule survives one overlaid
line, as the name proves, but not three lines of prose, which would need a scrim and bring back
the thing that was refused. So the prose gets a clean register below the image and the picture
keeps its full height.

The budget is tight and should be stated honestly: 162 for the image, 6 of padding, 56 of effect
at its worst, 4, a 15px footer line and 6 of padding is 249 against 247. Two over. The image comes
down to 160 — two pixels off the picture is cheaper than losing a register.

### What it carries

**The effect text**, from `configs/buildings.json`, with `{stone}`, `{wheat}` and `{silver}`
replaced by the words. The catalogue is already written in the vocabulary this board wants —
Mint's reads "Generates +1 silver when Clerical Duty and Silversmith is selected", naming the duty
and the action card next to it. **No symbols and no icons anywhere in this frame**: a resource is
its name.

**One status line**, which is the only thing here that changes per player and per turn, and which
the engine already computes. `BuildingAbilitySource` carries owner, usable, reason, hire resource,
hire cost and payee, so the line reads "Yours — free to use", "Hire: 2 wheat to Player 2", "Hire:
2 wheat to the market", "Already used this turn", "Arrives in round 15", "Donated by Player 2".
This is the frame's strongest claim on the space: a grey card says a building is unavailable, and
only the frame can say why.

**One quiet footer line**: "2 stone to build · 4 points if donated".

### What it leaves out, and one reason worth recording

The name is the title and is not repeated. The category is dropped — there are four of them across
24 buildings, and for a third of the catalogue the whole effect is one line, so a shelf label buys
nothing the sentence does not already say with more detail.

**The level is dropped because it is not a third fact.** Across all 24 buildings, without
exception, the stone cost equals the level and the donation points equal twice the level. Level,
build cost and donation value are one number wearing three hats, and printing all three is
printing the same fact three times. What survives are the two that are in the player's own units.

### The picture has two states

**Colour and charcoal, and nothing else.** The switch is `source.usable` straight from the engine:
true draws the colour panel, false draws the charcoal twin. Charcoal therefore covers both a
building that has not arrived and one that is live but out of reach this turn, and donated needs
no special case at all because `DONATED` already sets `usable` false.

This divides the labour cleanly. **The picture answers "can I act on this right now" and the
status line answers "why not".** Two different questions, neither competing with the other.

The duty cards carry three pictures — colour when chosen, Cold Slate when reachable and unchosen,
Charcoal when out of reach — and buildings deliberately take only two of the three. The frame
shows one picture at a time, so unlike a wheel of nine tiles there is nothing beside it to compare
a third grade against, and a third state would be one more thing to learn for no gain.

Both greys are separate images, not a CSS filter: the colour original is transformed by a script
in the repo, `tools/duty_art/pilgrim_slate_batch.py` at gamma 0.88 and
`tools/duty_art/pilgrim_charcoal_batch.py` at gamma 0.84, and
`tests/layout_lab/test_board_v2_attribution.py` re-runs the script on every pair and compares
pixels against the colour file named in `derivedFrom`, so a twin touched by hand fails rather than
drifting. For the buildings that means the art job is **24 colour panels and nothing else by
hand** — one archival prompt file each under the `duty_art_lab/prompts/panels/` convention with
`produces:` naming the PNG — then one batch run. 48 files.

Two pieces of plumbing are new. The buildings need a root in `assetDirs`, and the generator needs
its own bundler keyed by building id, because `bundled_cold_art` and `bundled_charcoal_art` both
walk `duty_actions/<duty>/<slot>/`. `charcoal/` is already in `nonSlotFolders`, which is what stops
the twin quietly becoming the card art.

### The pictures are scenes, not object portraits

The duty art lab already answers this. Silversmith is a man bringing a hammer down on a coin die,
not a picture of an anvil: a wide 2:1 composition, painted engraving, near-monochrome sepia and
ash, with the forge as the only warm light. A Quarry drawn as an isolated building on black will
read as a different game sitting next to it. A Quarry is men splitting stone, a Mint is a counting
table, a Dormitory is cots in the dark.

The cost is worth saying before committing: 24 buildings is three times the eight duty panels.

---

## 6. Choosing: one at a time — a reversal

**One building is selected at a time, and a selection can only be replaced.** Pressing another
replaces it; pressing the same one does nothing.

**The clearing half was dropped by decision**, and the sentence here used to promise it: "pressing
the same one clears it". The code never did that — `pickBuilding` returns early when the pressed
card is already selected — and the code is right. Clearing had nowhere to go, because
`selectedBuilding()` falls back to the newest live building whenever `BUILDING_SEL` is null, so
the frame always shows something and "cleared" could only have meant "showing a different
building" rather than "showing nothing". A selection that cannot be taken back costs the player
nothing here: the frame is a reading surface, not a commitment, and pressing any other card is the
whole of undo.

The first version of this file said the opposite, in a whole section: selections accumulate, press
to add, press again to drop, and the confirm pays for the set. That was written from an earlier
statement that a turn may hire more than one building, and it is now reversed by decision.

The reversal left one thing unresolved, and it has since been measured rather than argued.
**A turn can hire two buildings.** Sweeping the committed turns the corpus offers: 1,637 hire
nothing, 333 hire one, and 4 hire two — Cloisters and Well together, in
`bank_hire_market_construct_substitution_001`. So the branch this paragraph used to leave open is
settled on the side that needs the extra state: a hire has to be committed before the next can be
selected, and the buildings already hired this turn need a signal of their own.

**That signal exists now.** The recording carries `hired_by`, a seat or null, derived in the
engine from the turn's own `BUILDING_HIRED` events, and section 11's mark reads it. So section 4's
four channels did need a fifth, and the fifth is not a channel on the card's bar at all — it is
the whole plate, which is what section 11 ended up being.

The other half of the old paragraph still holds: because more than one hire is possible, the
separate rule that *one building can only be hired once per turn* is not redundant and is doing
real work. The engine enforces it, and `tests/test_building_ability_in_turn.py` holds it.

What survives from the first version is the reason click-to-hire is wrong: you cannot read what a
building does until it is selected, because the effect lives in the frame, so a press that hired
immediately would mean paying before reading.

**Grey cards are selectable, and that changes what selection means.** The mock made a card that is
not live unclickable. Section 5's rule makes the frame the only place a building's effect can be
read, so a stack of twelve with ten of them unreadable defeats the point — reading ahead, deciding
whether Scriptorium is worth waiting for, is exactly what the column is for, and the status line
already has the sentence for it. So selection becomes *what I am reading about* rather than *what
I may use*.

That costs something and it has to be paid. Gold on this board means "you may choose this". A gold
frame on a card that arrives in round 15 would be gold saying two things at once. **So the
selected card's frame takes the colour of its own name** — gold when live, grey when waiting, red
when donated. Selection then reads as selection everywhere and gold keeps its one meaning. This is
a return: frames coloured by the card's own state were tried in the mockups, then replaced by
all-gold frames, then dropped altogether. It comes back for a different reason than it left.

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

**It costs 27 pixels, and that is now a decision rather than a mock trick.** The wheel is 1114
wide, so centring it on 530 puts its left edge at -27 — past the board module's left edge, where
`#board` used to crop. Of the three options once open — move the cards right, widen the module, or
draw the wheel partly in the free column — the third was taken: the overspill lands in the 639
spare, which a player reads as board, and cropping it would hide the thing the centring is for.

**The wheel moved without shrinking, and the two had to be separated to manage it.** Ending the
wheel's area on the second card would make the symmetry true by construction and would also cut
the wheel from 1174 to 1004, which at the opening slider settings leaves a duty rectangle 211 wide
where two icon plates need 213 — a third of a pixel from the board having no icons at all. So the
*area* still answers to the row and ends one gap short of the building stack, while the *centre*
is the gap between the cards. Size reader and centre are two things now.

**What replaced the crop is a count, not a smaller wheel.** `drawGrid` tallies anything it places
outside the **canvas** — not the module, since the free column beside it is fair ground — and the
readout says so, which is louder than a crop and names the fault. The readout's own "past the
limit" figure was re-aimed at the same time: it used to measure all four edges against the wheel's
area, which was right only while the area was also the line the crop ran on. Each edge now answers
to what actually stops it — left to the canvas's free column, right to the area that ends one gap
short of the stack, bottom to the area's margin, and top to the duty cards' own foot. That last
one mattered independently of the centring: the area begins a margin below the cards and the wheel
already uses 25 of that air at rest, because the bottom is pinned and whatever will not fit comes
off the top, so measured the old way the board called itself past the margin and held the readout
amber in its own resting state. At the opening settings the wheel's top now clears the card row by
2.7 pixels.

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

**Built, and the drawing is settled.** What it means and how it behaves are below and were built
as written. How it is drawn was open when this section was first set down, and the answer that
arrived — a blackened-iron surface on the whole plate — **supersedes the three decisions below
about colour, placement and motion**. It was judged on the real board and kept.

Those three decisions are left standing unedited, and what replaced them is recorded at the end
of the section. The thing worth keeping is not the specification but the distance between it and
what survived contact with the page; a reader who only finds the winner learns nothing about why
the other was wanted.

### What "in effect" means

A building is **in effect** for a player when that player owns it, or has hired it this turn. In
effect does not mean used, and it does not mean usable at this instant: it means the building's
effect is available to that player, widening what they may do. It is a condition, not an action,
and it is what makes section 10's complaint answerable — the sow lights more tiles and the player
is left to know why, and the in-effect cards are the answer to "why do I have that route?".

### What it adds that the four channels cannot

Owned-by-you is already carried: your seat edge next to a live name. The state the column could
not express when this was written is **hired this turn** — a hired building has no seat edge and
no state of its own, yet it works for you until the turn ends. That case is what the mark mostly
earns its place on.

**It can express it now, and that took engine work rather than drawing.** A turn used to fold its
hires into `used_buildings`, so afterwards the engine knew a building had been used and no longer
knew that somebody had paid to borrow it. `TurnProgress.hired_buildings` derives the hires from
the turn's own `BUILDING_HIRED` events, the recorder writes `hired_by` as a seat, and `inEffectFor`
reads it. Before that the field existed in the page and was null in every recording, so the hire
clause of the rule had never once been exercised with real data.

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

### How it is drawn: two refusals, then rendered art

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

**That is what happened, and the cost estimate was right.** The mark that shipped is a rendered
sprite sheet, `effects/pilgrim-iron-orbit.webp`: 3696 × 1984, 192 frames of 308 × 124 at twice the
card, 1256 KB inlined, an eight-second loop at 24 fps. Two keyframe tracks run together — one
varies the card's pose by a fraction of a degree, the other steps the sheet's background position.

### What replaced the three decisions above

None of the three survived, and all three went the same way: towards a material rather than a
light. That was a deliberate choice made by looking at the built page, not a drift.

**It is the whole plate, not a light down the left edge.** `.bcard.is-in-effect` replaces the
card's background with blackened iron. The light is in the surface rather than beside the card,
so "where it sits" stopped being a question — there is nowhere for it to sit, because the card
*is* the thing that is lit.

**It is iron, not seat colour.** The argument above for seat colour was that gold means "you may
choose this" and a condition is not a choice, and that argument is untouched — but the mark no
longer answers *whose*. A hired card and an owned card now look the same while they are lit, and
only the seat bar underneath distinguishes them. That is the cost of the change and it is not
obviously worth paying; it is the first thing to look at if the mark ever reads as noise.

**It moves continuously, against "still or nearly still".** The energy was supposed to live in the
moment a building enters effect. Instead the orbit runs the whole time a card is lit. What keeps
twelve lit cards from reading as one object is that each enters the loop at a frame of its own:
`orbitPhase` hashes the building id, and collisions resolve by stepping a coprime stride of 79
through the 192 frames, so no two cards in a stack share a pose. Without that they synchronise and
the column breathes as a single panel, which is exactly the permanent distraction this section
warned about.

The warning still stands even though it was overruled: a standing condition at the edge of vision
is how a board acquires a distraction, and whether this one has done so can only be told by
playing with it. It has been looked at on the real board and kept, so the question is now about
hours of play rather than about the first impression.

### The light is load-bearing, because charcoal says two things

Section 5 settles the frame's picture on two states, switched by `source.usable`. One state breaks
the neatness of that, and it is the one this section is about: `EFFECT_APPLIES_FOR_REST_OF_TURN`,
for a permitter whose effect keeps permitting after it has been used. Its player-facing text is
already written and is literally "In effect for the rest of this turn.", and the v1 play view
greys that tile.

**The engine returns it now.** When this paragraph was written, `tools/play_server.py` derived
that reason itself, from its own `_PERMITTER_BUILDING_IDS` — so the board could not have it
without running a server script, and five of `BuildingAbilityReason`'s ten members were declared
by the engine and produced only by a tool. `PERMITTER_BUILDING_IDS` now lives in
`pilgrim/rules/buildings.py` beside the reason it names, `building_ability_in_turn()` answers for
the position and `building_ability_windows()` for the three turn windows, and the play server
imports both instead of deciding anything. `tests/test_building_ability_windows.py` holds the
claim that the engine emits every reason it declares.

Under the settled rule such a building goes charcoal, so the one state most worth lighting is
drawn in the colour the board uses for "you cannot have this". **The rule stands anyway, because
it is true**: a permitter in the middle of its turn genuinely cannot be acted on again.

What that does is sharpen this section's job rather than muddy it. Charcoal then means two things
— you cannot have this, and it is already working for you — and **the in-effect light is the only
thing that separates them**. That is a stronger brief for whoever designs it than "mark the ones
that are on", and it should be given to them in those words.

---

## 12. What can be built today, and what has to wait

Hiring needs to know what the player holds, because that is what decides which cards are live.
**This board has no resource state at all** — the sow is driven by recorded offers and the board
has never had to know what anybody is carrying.

So the first version is the view and not the transaction: the column, the four channels, the
frame, and the phase rule about when a selection means anything. Nothing hireable yet. That is the
same order the placement cue was built in — named, carried, and silent for a while before it had
anything behind it.

**~~One state the board cannot see at all today.~~** It can now, and the fix was the one this
paragraph predicted. It used to read: `building_ability_source` never returns
`EFFECT_APPLIES_FOR_REST_OF_TURN`, `tools/play_server.py` derives it from its own list of
permitters, and the capture tool reads the engine only — so the distinction was invisible here
until either the engine took the rule over or the capture tool derived it a second time. It
called the second option a rule in two places and the first one right, while noting it was an
engine change and not this board's to make.

The engine change was made. `PERMITTER_BUILDING_IDS` and `building_ability_in_turn()` live in
`pilgrim/rules/buildings.py`, the capture tool asks that instead of the bare position lookup, and
the board sees the state. Worth keeping as written, because the reasoning picked the right one of
two options before either had been tried.

Three things it needs from the start. The names and the effect text come from
`configs/buildings.json`, the way every other piece of wording on this board comes from data and
not from the page; the catalogue is pinned by `tests/test_building_tooltips.py`. A card needs its
building's arrival round, which is a fact about the setup and so comes from the scenario rather
than from geometry. And the frame and the column both take their type and their plate from live
elements at paint time, which in the generator means they are siblings of the cards and the plates
rather than copies of their CSS — the mock has to carry computed values across by hand and that
is the one piece of it that should not survive into the build.

### Hiring is four mechanisms, and in three of them it is not a gesture

This was written assuming the transaction stage would need a verb — press Hire, choose a
building, pay. Driving the engine says otherwise. Every building that can be hired reaches a turn
in exactly one of four ways, and they partition the catalogue cleanly:

| how it reaches a turn | the field | buildings |
| --- | --- | --- |
| its own turn step | `BuildingActivationStep`, `BuildingRelocationStep` | brewery, customs_house, dormitory, grain_store, guild, indulgences, inquisition, wagon_yard |
| a field on the duty action | `hired_building_id` | chapel, chapter_house, infirmary, mill, mint, quarry, well |
| a field on the sow | `sow_route_building_id`, and a secondary | cloisters, kogge |
| a field on the taxation | `taxation_majority_building_id` | customs_house |

Four of the catalogue — pulpit, reliquary, scriptorium, stone_yard — appear in none of them and
are not hireable at all today.

**Only the first of the four is something a player DOES.** In the other three the hire is an
attribute of a choice already being made: which route, which duty action, which taxation. You do
not hire Kogge and then take a route — choosing a route that only exists because Kogge is
reachable IS the hire, and the engine prices it on the action. Ten of the seventeen hireable
buildings work that way.

**This was first read as "the hire mark has no job", and that was wrong.** The reasoning slid
from *hiring is an attribute of the action* — true, and a fact about how the engine encodes a
turn — to *hiring is not a gesture*, which is a claim about the player and does not follow. A
person deciding to hire Kogge is plainly making a decision, and making it before they choose a
route. The encoding does not get to set the order a player decides things in. It only requires
that at Confirm, every decision has resolved into one action.

### The hire mark is a filter, and that is the whole transaction stage

`legal_actions` returns complete, terminal, fully-specified turns, because that is what a search
wants to enumerate. An interface wants the opposite: the interior nodes of the same tree,
disclosed one at a time. Those are two shapes over one set of rules, and the tree is recovered by
filtering the list. Measured on `kogge_cloisters_hire_both_opponent_001`:

```
343 actions        press Hire -> the position names Kogge and Cloisters
-> 293   hire Kogge           8 duties still open, Cloisters still available
-> 264   and Cloisters        28 distinct routes still open
->  17   pick Produce Wheat   10 routes
->   1   pick a route         Confirm
```

Nothing is invented at any step. **A choice is offerable exactly when the filtered set is
non-empty**, so a player can never be walked into a position the engine would refuse, and the
filter is set intersection, so it works in whatever order the choices are made — building first,
or duty first, as the player prefers.

So the mark keeps the verb it looks like it has. Pressing Hire does not commit anything: it
narrows, the way choosing a duty narrows, and redo phase backs out of it. That is the
provisionality the sow already has, and the player's mental model — *I hired Kogge, so I can do
more* — is exactly what the rules say happens.

**HIRING IS EXPLICIT, AND THAT IS THE POINT OF THE PRESS.** Until the player hires Kogge its
routes do not exist for them: the sow draws the plain ones only. In
`kogge_hire_opponent_city_to_west_001` the plain sow offers routes `(1,)` and `(5,)` and hiring
Kogge offers `(3,)` and `(7,)` — disjoint, so the press reveals two routes that were not there a
moment before. A board that instead let a player pick a Kogge route and charged them for it
afterwards would be hiring on their behalf, which is the rule above about opting in, broken from
the other direction.

**And nothing is spent by looking.** The hire is provisional until Confirm, so a player may hire
Kogge, read the two routes it opens, decide against them and un-hire. "Decide to pay before you
see what it buys" is therefore not the cost it sounds like, and it is why explicit hiring needs no
preview mechanism bolted on beside it.

**And the scale is not a problem.** Across 160 scenarios the median position offers five legal
actions and the worst found offers 715; thinned to the fields a menu filters on, that worst case
is 85 KB of JSON, against the 1256 KB sprite sheet this board already inlines. There is no need
for an engine that answers partial choices, because filtering answers them for nothing.

### What the engine decides, and what this board decides

The engine is the only thing that decides what is legal and what it costs. That is not a
preference, it is the bug in section 5's frame written as a rule: the terms line computed
availability from `sourceType` when the engine had already concluded it, and was wrong for 42
rows of the corpus.

The engine does NOT decide the order or the grouping of the choices. The flat list is a search
artefact, and factoring it into Hire, then duty, then route, is presentation. One sentence keeps
both honest: **every path this board offers is backed by at least one real action, and Confirm
submits a real action.** Under that rule the board may present any tree it likes and still cannot
invent legality.

The arrangement to avoid is the mirror image — the board CONSTRUCTING an action from its own
model and asking the engine to validate it. It sounds equivalent and is not: a board that can
construct has opinions about what is constructible, and those opinions are a second copy of the
rules. Filtering holds no opinions.

Two costs come with this and should be expected rather than discovered. The board can only make
distinctions the engine makes, so the declined skip below is in the data whether or not it is
wanted as a choice. And because the enumeration is built for completeness rather than legibility,
groups of actions a player would call one decision have to be projected into one — the engine's
own allocation code hit this first and solved it with a canonical vector, its docstring being
about one decision offering "eight hundred and fifty-eight ways of doing sixty-four things". That
projection is where this board's bugs will live. It is presentation work, so getting it wrong
looks wrong, which is a great deal better than being quietly wrong about a rule.

### When hiring is offered: four moments, two of which the engine can see

A turn has four moments where hiring matters, and they do not correspond to four phases. Two of
them are the opening and closing of phases that already exist:

```
SOW phase    (start) BEGINNING OF TURN -- before the acolytes are picked up.
                     Route buildings, Dormitory, Inquisition.
             acolytes picked up, the sow is drawn -- NO hiring
ACTION       a duty action is selected, or a tithe taken
             (end)   END OF TURN -- the line reads "Confirm end of turn".
                     Library acts here: press a duty tile for its target, or hire it first.
             confirm
```

A third moment sits between the sow and the duty action, for the buildings that alter a duty's
effect. It is there out of convenience rather than necessity — everything available in it was
available earlier — and it exists because a player who did not see a line before the sow should
not have to redo the turn to take it.

**The engine can see one of these boundaries and not the others.** `TurnProgress` carries three
fields — `used_buildings`, `events`, `resolution_committed` — and the last is the only mid-turn
state there is. It cannot be otherwise: a sow and its duty are chosen in ONE atomic action,
carrying `origin`, `route`, `selected_duty` and `resolution` together, held in browser preview
until Confirm. So from the engine's side:

| the moment | what the engine calls it |
| --- | --- |
| before the acolytes are picked up | resolution not committed |
| during the sow | resolution not committed |
| after the sow, before the duty action | resolution not committed |
| after the duty action, before confirm | **resolution committed** — the `end` window |

**End of turn maps exactly, and needs nothing.** Selecting a duty action or taking a tithe commits
the resolution, which is the engine's `end`. Library is offered only there and nowhere else, as a
`BuildingRelocationStep` carrying a target position — nine of them in
`library_active_city_to_duty_001`, one per destination. So "press a duty tile for the effect" is
the shape the engine already has, and it is the same shape as Dormitory's two acolyte positions.

**The beginning-of-turn boundary is a RULE, and the board is the only place it can be broken.**
Dormitory does nothing once the acolytes have been picked up for the sow: the window for that
effect closed at that moment. So "draft a sow, then return an acolyte" is not a clumsy order, it
is not a play.

**The engine cannot break it, because it cannot reach the state.** A turn is atomic — the step
first, through `apply_turn_step`, then the whole turn through `apply_action` — so there is no
moment in engine terms where the acolytes are up and the turn is unresolved. `resolution_committed`
looks like a loose gate and is not, because the only states it is ever asked about are *before the
turn* and *after it*.

**The board invents that middle state, so the board has to keep the rule there.** A preview exists
precisely so a player can see a sow before committing it, and the instant it exists there is a
position the engine has no opinion about — acolytes up, nothing applied. Offering Dormitory in it
would offer a play that does not exist.

This is NOT the second-copy-of-the-rules problem that section 5's frame bug is the cost of. That
bug was this board deciding something the engine had already decided and getting it wrong. Here
the engine has decided nothing, because the question cannot be put to it. The board is not holding
a duplicate; it is holding the only copy, for the one state that is its own invention.

**What goes wrong if it does not.** Measured on `dormitory_2p`: a player drafts origin 2, route
`(3,)`, duty 3, Produce Wheat — one of 46 legal turns — and then returns the acolyte at position
2. Their draft is not refused, it is absent: 46 turns become 30, the origins fall from `{0, 2, 4}`
to `{0, 4}`, and origin 2 is gone because the sow picks acolytes UP from a duty tile and that one
has walked back to the City. Only 2 of the 46 survive. So a board that allows this is not merely
permitting a poor play, it is deleting the player's work to do it.

And it generalises past Dormitory. Inquisition moves an acolyte from the City to a Duty, which
ADDS origins rather than removing them, and Library does the same at the other end of the turn.
The rule is not that Dormitory is special: a step that moves acolytes and a sow that picks
acolytes up cannot be interleaved without one invalidating the other.

**So hiring and taking a step are different gestures and should not feel alike.** A hire narrows
the set of legal actions and is taken back by un-hiring. A step changes the engine state and
replaces the set, so backing out of one is redo phase. The filter model covers both — re-derive
from the new state — but the board should not let them wear the same clothes.

### What the status line carries

The board already has the rest of the grammar: select, then confirm, with the commit mark
appearing the moment something is chosen, and redo turn and redo phase beside it. The sow is held
in browser preview until Confirm. So what is missing is that **the status line carries what the
pending choice costs, and Confirm commits it**.

Four things the line has to be able to say, each found by asking the engine rather than by
guessing:

**It must be plural.** In `kogge_cloisters_hire_both_opponent_001`, 264 of 343 legal actions hire
TWO route buildings in one sow — Kogge and Cloisters, one wheat each. A line that can only say
"pay 1" cannot describe most of that position.

**It must name the buildings, not just the price.** The line is the only place a player learns
that Kogge and Cloisters are *why* that route is on offer. Section 11 argued the in-effect cards
answer "why do I have that route?"; this is where the answer is actually delivered.

**It must speak when nothing is owed.** The four payment shapes are both hired from a player, both
from the market, one owned and one hired, and both owned — and the last costs nothing. If the line
appears only when there is a bill, a player using an owned Kogge gets no sign that Kogge is what
opened the route, which is the same silence the card has.

**It must read the engine's resource, not the merchant's.** Measured across the corpus, the hire
resource equals what the merchant stands on in 98 of 98 offers, with no exceptions — so deriving
it from the merchant would work today. It should still be read from the recording's
`hire_resource`, because the equality is a fact about the current rules rather than a contract,
and a second place for a rule is what the permitter work was spent removing.

And Confirm's own enabled state comes from the engine. Whether a two-hire sow is affordable is not
a subtraction for the page to do: the engine answers it by offering the action or not.
`acting_resources` is in the recording so the line can SAY the arithmetic, not perform it. The
frame already made this mistake once — it offered hires the engine refused for 42 rows of the
corpus, because it read `sourceType` and never `usable`.

### Every spend is opted into, and no bad play is prevented

**The board never selects a paying variant on a player's behalf, and never refuses one either.**
Those are two halves of one rule and the second is as important as the first: it is not this
board's business to stop a player making a poor trade.

That turned out to be cheaper to honour than feared, because **hiring almost always changes what
the action does**. Comparing whole engine states rather than purses, the actions on offer are
genuinely different plays rather than one play at two prices, so there is no hidden variant for
the board to silently prefer.

**With exactly one exception, and it is worth knowing by name.** In
`bank_active_give_alms_hire_mill_market_wheat3_001` the acting player holds one silver and two
wheat, and `give_alms_paid` reaches an identical full state whether Mill is hired or not: Mill
waives the wheat an Alms Duty expends, and hiring Mill costs a wheat, so at that holding the
waiver and the fee cancel exactly. **The player pays a wheat to save a wheat.** One case in sixty
scenarios, legal, not a bug, and exactly the trap the rule above protects against — the defence is
that the line names the price before Confirm, and nothing else.

Two earlier candidates for the same claim did not survive checking, and are recorded because the
mistake is easy to repeat: Produce Wheat with Well against taking the Tithe, and a Cloisters route
against the same route declined, both tie on resources and differ elsewhere in the state. **A
"same outcome" test that compares purses and not acolytes will manufacture ties that are not
there.**

### The Bank is a currency, and it is the one real choice between two prices

`bank_payment_building_id` is not another hire. It is a substitution that names the hire it
covers, through `bank_payment_hired_building_id`, and the only thing it changes is which coin
leaves the player's hand:

```
holds stone 0 / silver 2 / wheat 2, owns the Bank
  hire Infirmary for 1 wheat                        -> silver 2 / wheat 1
  hire Infirmary, Bank swaps the wheat for 1 silver -> silver 1 / wheat 2
```

Same allocation, same hire, same outcome. **This is the only mechanism on the board that offers
one action at two prices**, and the board cannot choose well between them, because whether wheat
or silver is dearer depends entirely on what the player intends next. So it is not folded into the
price as "1 silver (via Bank)" — that would hide a decision. It reads as a second clause the
player opts into, after the hire has stated its own cost.

### One free choice that still changes what is drawn

For an OWNED route building the skip may be declined: the same route reaches the same state with
or without naming Cloisters, and it costs nothing either way. But taking it emits the committed
`BUILDING_BONUS`, which marks Cloisters spent for the turn — so its card goes charcoal and reads
as in effect, and declining leaves it looking untouched.

The two paths therefore differ in the only respect the board can see, and in nothing a player
would feel this turn. It is a real choice with no mechanical consequence, which is an awkward
thing to put in a status line. Left open in section 13 rather than answered here.

---

## 13. Still open

**~~How the in-effect light is drawn.~~** Answered: rendered art, a blackened-iron sprite sheet
on the whole plate. Section 11 records it, and records that it departs from that section's own
decisions on colour, placement and motion. What is newly open is whether the loss of *whose* —
iron says a card is in effect but not for whom — costs more than the material gains.

**~~Whether more than one building can be hired per turn.~~** Answered by measurement, in
section 6: a turn can hire two. Of the committed turns the corpus offers, 1,637 hire nothing, 333
hire one and 4 hire two. So the "hired this turn" state was needed, it exists as `hired_by`, and
the light can indeed be on several cards at once — which is why each card enters the loop at a
frame of its own.

**Whether building art gets made.** It is now specified rather than open in kind: section 5
settles the size, the ratio, the two grades, the pipeline and the direction, and the earlier worry
— that a drawing at 52 collapses into "building with a roof" — went away when the cards took names
instead of pictures. What is open is whether 24 panels get commissioned.

**The red.** `#b5503f` is invented and is the only value on the board with no provenance.

**~~Who owns `EFFECT_APPLIES_FOR_REST_OF_TURN`.~~** Answered: the engine.
`PERMITTER_BUILDING_IDS` and the reason sit together in `pilgrim/rules/buildings.py`, and the
play server imports them rather than keeping a second copy. All ten of
`BuildingAbilityReason`'s members now come from the engine.

**The neutral grey.** `#8a8a8a` replaced the board's own warm `--dim` because at 13px on black the
warm grey read as a dull gold. It is now the only cool value on screen.

**Where Season End goes.** The round counter found a home; Season End has not.

**What a deferred effect looks like on a card.** One catalogue entry is `deferred`, so a market can
hold a building that does nothing yet. Offering it as a hire would take a resource for no effect;
saying nothing would be worse.

**Where the player boards go**, now that the frame and the column have the top and right of the
board and the spare 639 has the wheel's overspill in it.

**~~Whether a donated building is in effect for its owner.~~** Answered by the designer: no. A
donated building cannot be used by its owner or hired by anyone. `BUILDING_DONATED_IN_EFFECT` is
false, so the light does not reach it, and the grid tests pin both the owned-and-donated and
hired-and-donated cases to that one constant.

**The special cases around owned buildings**, which section 10 defers.

**~~What the hire mark becomes, or whether it goes.~~** Answered in section 12, after the first
answer there was wrong: it is a filter over the legal actions, and pressing it narrows rather
than commits. What stays open is narrower and is a drawing question — the glyph has to read as
*narrow what I may do* rather than *buy something*, and those are not the same picture.

**How the choices are grouped once the filter runs.** Seventeen actions can remain after three
choices, differing in ways a player would call one decision. The engine groups nothing; the
projection is this board's, and section 12 says it is where the bugs will live. No rule for it
has been written.

**How a declined skip is presented.** Section 12's last paragraph: for an owned route building the
same route reaches the same state whether the building is named or not, at no cost, but naming it
marks the card spent. A choice that changes only what is drawn is not obviously a choice to put
in words.

**Whether one sow can hire from two different payees.** Not found in the corpus: in every
two-route sow both hires go to the same place, because the scenarios put both buildings in one
opponent's hands or both in the market. A position with Kogge on a player's board and Cloisters in
the market should produce one wheat to a player and one to the bank. The status line should
tolerate it rather than assume the single payee, and a scenario to settle it would be cheap.

**Five of the nine playtest scenarios model positions the rules forbid.** `cloisters_loop_2p`,
`cloisters_reach_2p`, `conversions_2p`, `kogge_2p` and `kogge_and_cloisters_2p` each put a
building on a player's board without putting it in the market timeline, so it is owned and has no
live round. A real game cannot reach that: a generated setup starts every board empty, the market
and the availability map are the same twelve, and a player comes to own a building only by hiring
or constructing it. Nothing breaks — the recorder keeps such a building and the stack correctly
draws only what the market dealt, so `conversions_2p` records fourteen and draws twelve — but it
means the column's appearance is being judged on positions no player will reach, and the
recorder's own note defends its union rule by citing one of them as though it were a real state.

Generating replacements is possible and has been tried: play forward from a generated setup with
`legal_actions` and `apply_action`, which is rules-correct by construction. The missing piece is
a writer. `state_to_record` is the log format, not the scenario format, and the two differ by one
type (`players` is a list in the log and an object keyed by player id in a scenario) and one key
the reader refuses. The reader has no key the writer lacks.

**Whether the iron's loss of *whose* matters.** Not a question about keeping the iron, which is
decided, but about what it does not say: an owned card and a hired card look identical while lit,
and only the seat bar beneath separates them. Worth watching in play, and cheap to answer later
if it reads as a gap, because the mark is per card already.
