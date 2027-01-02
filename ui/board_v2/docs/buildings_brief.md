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

**Status.** The arrangement this file described through its first three versions — twelve cards
in a column down the right edge, with a detail frame as a third card in the duty row — was built,
shipped, and has been replaced. Sections 3 to 8 and 11 now describe what is on the board:
**two columns of six engraved sites flanking the wheel**, with a building's words opening over
the duty frame on its own side when a site is pressed.

Built and shipped: the two columns and the sites of sections 3 and 4, the panel of section 5
(without its art), the press-to-read of section 6, the hire windows of section 7, the corners of
section 8, the centred wheel of section 9, and the statuses of section 11.

Not built, and both are section 13's: **the 24 building pictures**, which do not exist — the
panel is words on black — and the player boards. The engravings on the sites are **placeholders**
and are recorded as such.

**Last caught up December 2026**, when a served game had been behind the board for some time and
four of this file's claims had quietly gone wrong: the hire windows' counts, the press that used
to vanish rather than grey, the four buildings said to be unhireable, and section 10's title. A
held card now carries a **bolt** where its own effect is an act — the Guild moving the Merchant,
an acolyte changing place — and the three cards that move an acolyte ask WHERE on the wheel.
**Section 14 is what is built and not right, and what is built and not yet played**, and it is
meant to be emptied rather than kept.

Where a section was replaced, the old reasoning is summarised rather than kept at length; where it
was merely overtaken by the engine learning something, the original is left standing with a note
on top. The wrong turns are still the point of this file.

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

**They went down the right-hand edge of the board**, in a column, with a detail frame above them
in the duty cards' row — and that is the fourth place that was wrong, though it took shipping it
to find out. One column of twelve put the market in a list down one side of a board whose subject
is in the middle, and a permanent third frame cost 324 of the duty row to stand empty of anything
you had asked for most of the time.

**They flank the wheel, six and six**, and a building's words open over a duty picture only while
you are reading them. The constraint that decided everything is unchanged and was never
threatened: the wheel never moves, the cards never move, and nothing is hidden to show a building.

---

## 3. The home, measured — two columns, not one

**Replaced.** Sections 3 to 8 described a column of twelve cards down the right-hand edge with a
detail frame beside the duty cards. That arrangement was built and shipped and is gone. What
follows describes what is on the board now; the reasoning that survived the move is kept, and the
parts that were only true of the column are not.

All numbers are board units. The board module is 1400 × 1200 inside a 2039 × 1200 game canvas
with the module right-aligned, so there are 639 spare on the left.

**The twelve stand in two columns of six, flanking the duty wheel.** The left column runs 60 to
188, the right 1256 to 1384; both start at y 330 and the rows are 48 apart. A site is 128 × 98
and the engraving inside it is 90 × 58.

**Neither column is placed from geometry.** Three sliders move the wheel, so `drawBuildings`
measures the wheel's own drawn edges and sets each column one site plus `GAP_WIDE` outside them.
The grid that results is what everything else in that corner lines up against, including the
controls.

**The wheel moved right to make room.** `ROW_X` is 220 now and is derived backwards: the
right-hand column is placed one gap inside the canvas, the wheel's area is measured back from it,
and the duty row follows. That is why the top-left of the canvas is empty board, and section 8
says what went there.

**The spare 639 is the player boards' and is no longer only theirs.** The wordmark occupied its
top-left 248 × 80 when this was written, and was taken off the board on 1 January 2027. Where the player boards go is still not settled; section 13 still leaves
them homeless, and the name is one more thing they will have to be placed around.

---

## 4. What a site is

A site is **an engraving over a name**, and nothing else. It is not a plate: the twelve stopped
being cards when they stopped being a list.

**The engraving is one file per building painted through a CSS mask**, with the colour behind it.
That is what lets a single cut say six different things — the market's smoked amber, each of the
four owners' hues, and the slate of a building that has not arrived — instead of six files that
could drift apart. The ink follows the **owner** and never the hirer, which is the division
section 11 turns on. Held by
`test_the_engraving_is_one_cut_inked_by_whoever_owns_it`.

The engraving palette is its own and is no darker than the robes — three of the four are lighter
and bone is the same, being light enough already. A robe is a solid figure a few hundred pixels
tall, and the same hue on a line drawing at 90 × 58 reads as a smudge.

**The name carries everything that is about the turn**, which section 11 sets out. Under it, in
the slot that the layout reserves for every site whether or not it has one, sits the go-live round
— "Round 15" — drawn only while the building has not arrived.

### The building images are placeholders

**Every one of the 24 engravings is a stand-in and is recorded as one.** They were extracted from
a page of flat silhouettes supplied for this board; `attribution.json` carries
`"placeholder": "YES"` on all 24 and the filenames end `_v01`, so a drawn replacement supersedes
one by being filed and nothing in the generator changes. They are good enough to judge the layout
and they are not the artwork.

---

## 5. What the panel is — and what is not settled about it

**The frame is gone.** There is no third card in the duty row. Pressing a site opens that
building's words **over the duty frame on its own side** — left column into card A, right into
card B — so the picture goes behind the words for as long as you are reading, and comes back when
you close them.

That is a straight trade against section 5's old argument. A permanent third frame cost 324 of
the row and stood empty of anything you had asked for most of the time; a panel costs a duty
picture only while you are reading, and the duty pictures are the one thing on this board that is
always there to come back to.

The panel is opaque, not a veil: at 93% a nun read through the build cost. The hire press sits in
its bottom-right corner on a duty plate, beside the price it pays — see section 12.

**Laid out again on 2 January 2027 — see entry 14 in section 14.** The card now fills the round
panel (607 × 306) rather than a duty frame: the name at the top, the sentence at the round
panel's own line size above a thin rule, and a foot of two rows — what the hire costs or how the
card stands, over what it costs to build. The paragraphs below are the record of how it stood
before that and of what was then open.

### How the information is laid out here is NOT settled

**This is the open part of the design and should be read as provisional.** What a building's words
should say, in what order, and how much of the panel they should take, has not been decided — only
that they open where they now open. The current arrangement is the shortest thing that could carry
the four facts the engine already has, and it should be expected to change.

Section 5's old budget arithmetic — 162 for a picture, 56 for the worst effect string, a footer
line — was for a 324-wide frame that no longer exists. The panel is a whole duty card, 494 × 247,
so the constraint that forced those numbers is gone and the question is open again rather than
answered differently.

### The building pictures still have to be made

**No building has a picture filed yet.** The card is words on its own dark ground until one is.
**The slot is built** (2 January 2027): a picture filed as
`ui/board_v2/buildings/pictures/building_<id>_picture_v01.webp`, with an attribution entry,
stands behind that building's card, cropped to the panel with `cover` and shaded by the
stylesheet under the name and under the sentence and foot. The panel is 607 × 306, so a picture
of about two to one — 1214 × 612 for a 2x screen — loses nothing to the crop. A newer version
supersedes an older one by being filed. **24 images need generating**, one per building in the
catalogue; a Mill has been drawn as a test and is not filed.

What section 5 got right about those pictures still stands and is worth keeping: they are
**scenes, not object portraits**. Silversmith is a man bringing a hammer down on a coin die, not a
picture of an anvil. A Quarry drawn as an isolated building on black will read as a different game
beside the duty cards. A Quarry is men splitting stone, a Mint is a counting table, a Dormitory is
cots in the dark. The `duty_art_lab/prompts/panels/*.md` convention is where those prompts belong,
one per building with `produces:` naming the file.

Whether they need a charcoal twin the way the duty panels do is open, and depends on what the
panel ends up saying — which is the unsettled part above.

---

## 6. Choosing: nothing until you press

**Nothing is being read until a site is pressed.** The old rule — each turn opens on the most
recently arrived building — existed because the frame was never empty and had to show something.
There is no frame to fill now, so there is nothing for the board to choose on your behalf, and
`newestLive()` and `selectedBuilding()` went with it.

A press holds until you press another or close the panel with its ×. Pressing the one already
open changes nothing you can see. **Reading is not taking**: a press grants nothing and costs
nothing, which is why a building that arrives in fifteen rounds may be read like any other — the
whole point of having the catalogue on screen is deciding whether Scriptorium is worth waiting
for. Held by `test_nothing_is_read_until_a_building_is_pressed_and_a_press_holds`.

**Which site you are reading is said by its name being underlined**, at one weight in the name's
own colour, the same mark hover uses. The old answer — the selected card's frame taking the colour
of its own name, so that gold could keep meaning "you may choose this" — solved a problem that
went away with the frame.

What survives unchanged from the first version is why click-to-hire is wrong: you cannot read what
a building does until it is open, so a press that hired immediately would mean paying before
reading.

---

## 7. Windows: when a building may be hired

Section 7 used to record what the engine had, which was three ID sets describing when an
**ability** may be taken: start-of-turn, end-of-turn, and the route buildings that shape a sow.
Those are still there and still do that job.

**A hire is a different question and now has its own list.**
`pilgrim/rules/buildings.py` names, per building, which of the turn's three moments it may be
hired in — `before_sow`, `before_action`, `end_of_turn` — and the list covers all 24 in both
directions (`tests/test_hire_windows.py`).

The two lists come apart on exactly the buildings that make the distinction worth drawing. **Kogge
and Cloisters shape where the acolytes go, so their effect runs through the sow — but a hire is
refused from the first acolyte lifted, so the moment to take them into service is before the sow
begins.** One list cannot answer both without being wrong about one of them.

The board reads the hire list for the hire and the ability lists for everything else. `before_sow`
means **before** the acolytes come up; from the first one lifted to the last one down there is no
hire moment at all, and `hireMoment()` answers null there.

How many buildings are open at each moment: **10 before the sow, 17 after it, 3 at the end of
the turn.** The Guild and the Bank are in all three. (It read 9 and 4 until the lists were read
again in December 2026, and 11/18/3 until the Wagon Yard left every window -- it frees a hire, so
hiring it was paying for the thing that means not paying. See `NOT_HIRED_AT_ALL`. The end-of-turn
count went back to 3 when the Bank joined that window: what the Bank does is pay for other hires,
and the hires it may pay for are in all three moments, so stopping short of the last one left the
Guild's and the Library's fees as the only two no silver could reach. The numbers here are held
against `HIRE_WINDOW_BUILDING_IDS` by a test rather than remembered.)

---

## 8. The board's four corners

The column of marks under the City is gone with the rest of the old arrangement. What the corners
carry now:

- **The three controls** — map, redo turn, confirm — stand in a column to the right of the second
  duty card, on the right-hand building column's own axis, level with the cards' top. Map has a
  frame to itself and redo and confirm share a second: the map is a *view of the board*, the other
  two are *things you do to a turn*, and one frame around each kind is the only thing on this
  board that separates looking from acting. The frames carry `.iplate`, so their border, ground
  and corner are the duty plates' own.
- **The round** sits top right on the status line, in the status line's own type and in gold. It
  is left-aligned on the control column's axis so that its first letter stays put as the number
  grows. The gold is still worth questioning for the reason section 8 gave: gold has meant "you
  may choose this" everywhere else, and a round counter is the least interactive thing on screen.
- **The season's footnote** sits under the controls: how many rounds this season has left, 0
  meaning this one. It is small and grey rather than a second gold line. The number is the
  **ship's**, walked by the recorder with the engine's own two ship functions — `timing.json`'s
  `rounds_per_season` is the legacy cadence and would have been wrong by two at the recording's
  own position.
- **The wordmark** (no longer drawn on this board since 1 January 2027; this is how it stood)
  is in the top-left corner of the canvas, 80 tall, inset by the same margin the
  right-hand column keeps from the other edge. Not the module's corner — the module's left edge is
  639 inside the canvas, and a name there sits in the middle of the table.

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
*area* still answers to the row and takes geometry's published `GRID_W`, while the *centre*
is the gap between the cards. Size reader and centre are two things now.

**What replaced the crop is a count, not a smaller wheel.** `drawGrid` tallies anything it places
outside the **canvas** — not the module, since the free column beside it is fair ground — and the
readout says so, which is louder than a crop and names the fault. The readout's own "past the
limit" figure was re-aimed at the same time: it used to measure all four edges against the wheel's
area, which was right only while the area was also the line the crop ran on. Each edge now answers
to what actually stops it — left to the canvas's free column, right to the area that ends one gap
short of the right-hand column, bottom to the area's margin, and top to the duty cards' own
foot. That last
one mattered independently of the centring: the area begins a margin below the cards and the wheel
already uses 25 of that air at rest, because the bottom is pinned and whatever will not fit comes
off the top, so measured the old way the board called itself past the margin and held the readout
amber in its own resting state. At the opening settings the wheel's top now clears the card row by
2.7 pixels.

Centring also frees width on the right, which is where the duty-bonus seals of section 4 would go.

---

## 10. An owned building needs no control — except where its effect is an act

**Half replaced, and the half that went was the title.** What follows is still true of most of the
catalogue and is false of five cards, which is the change of December 2026.

Using a building you own costs nothing, and for most of them its effect is not something you
press: it changes what is possible. **The board already draws this and has for some time.** Kogge
and Cloisters are owned buildings, and the sow offers their routes — a reach is the set of
buildings the player holds, and the recordings carry that set.

**But some effects are acts, and an act needs a press.** The Guild moves the Merchant one duty
tile; the Pulpit moves a workforce; Dormitory, Inquisition and Library move one acolyte. Those are
things that HAPPEN when you take them, and they happen to a player who owns the building exactly
as they happen to one who hires it — the engine offers them as a committed step from
`own_active`. Until that step could be sent there was no way to use a Guild you owned at all.

So the corner of a held card carries a **bolt**: its own effect, taken now. Which cards carry one
is `SINGLE_ACT_BUILDING_IDS` in `pilgrim/rules/buildings.py`, published to the page as
`single_act_buildings` and asked by `singleActCard`; whether it is live is whether the position
offers the step, which is the same question the hire mark asks. It keeps its slot and greys when
the step is not on offer, because a corner that empties itself cannot say "not now" —
`test_a_building_whose_hire_is_a_step_is_taken_on_the_mark`.

**The bolt is not the hire mark wearing another cut.** A player who does not hold the building
presses Hire and the same step goes, paid for; a player who holds it presses the bolt and it goes
for nothing. One decision, two prices, and the board draws the price in the icon.

Section 14 records the four cards where this is drawn and cannot work.

What the board cannot do today is say *which* building is making an offer. The sow lights more
tiles and the player is left to know why. The two columns are where that becomes legible, and it
needs no new mechanism: the building is on screen with its engraving in its owner's hue while its
effect is widening the sow. Making the connection explicit — tying a lit tile to the site that
earned it — is still not built and is not needed for the above to read.

There are special cases here. They are deferred deliberately and should not drive the shape of
any of the above.

---

## 11. The statuses a site carries

**Replaced.** This section used to specify a light down the left of a card meaning *in effect for
you* — owned or hired — and then recorded that it had shipped as blackened iron on the whole
plate instead. Both are gone with the cards. What follows is what a site says now.

### Five things, four channels

| what it says | how |
|---|---|
| who owns it | the **engraving's** colour — market amber, the owner's hue, or slate before it arrives |
| whether it has arrived | the name grey, with the round printed under it |
| **you hired it this turn** | the **name** in your own seat colour, for the whole turn |
| **this is your last chance to hire it** | light walking through the letters of the name |
| it has been donated | the name red, which outranks everything |

Ownership and hiring are deliberately **two facts in two places**. A building taken off an
opponent shows their hue in the picture and yours in the word, which no single channel could have
said.

### The light changed meaning, and that is the substance of this section

It used to mean *in effect for you* — you own it or you hired it. That is the one thing on this
board the player already knows, because they did it. **What they cannot see is time running out.**

So the light moved to the buildings they do **not** hold, at the moment it is now or not at all:
a building is lit when the turn is standing in the **last** of that building's own hire windows.
Guild may be taken at all three moments, so it says nothing until the end of the turn; Dormitory
has one and is urgent for the whole of it. Lighting whatever happened to be takeable would be
eighteen names shimmering at once before the action, which is a light that means "this board has
buildings". Held by `test_the_light_is_the_last_moment_a_building_can_be_taken`.

**Nothing is lit during the sow**, because nothing may be hired during the sow.

### It is not about money, which is a decision worth arguing with

A window closing is a fact about the **turn**, not about the purse. The hire press says the
engine would refuse the price by going **grey** — it used to be absent, and section 14 records why
that changed — while the light says you are running out of time to pay it. Brewery and Mint can swap a player into affording a hire
inside the same moment, so a light that went dark while they were briefly short would hide the one
thing worth knowing.

The board's gold rule is not breached: gold means "you may choose this" and the light is cream,
not gold.

### Seat colour, not gold — kept, and now on the word

The old argument stands and has moved channels. Gold means "you may choose this"; a building you
hold is not a choice, it is a condition, which is the same reasoning that kept gold off the phase
marker. **A hire wears your own seat colour on the name**, in the lighter engraving palette rather
than the robes', because a word at 17.5px needs the lighter of the two for the same reason a line
drawing does.

**And it holds for the whole turn, even after the ability is spent.** A hire is paid for once;
that you hold it does not stop being true when you have used it. Keying the colour on "can still
be used" would take the player's own purchase away from them halfway through the turn they bought
it for.

### Motion

The old note still applies and is why the light is cut the way it is. This is a standing condition
at the edge of vision, and that is how a board acquires a permanent distraction. The light is a
narrow slanted band of cream clipped to a second copy of the word and walked across it, so the
amber underneath never changes colour — the name is **lit**, not recoloured — and the duration is
set from the name's measured width in three bands rather than from its letter count, so Mill and
Chapter House travel at the same speed rather than in the same time.

Under `prefers-reduced-motion` the band stops and the name takes a dotted underline instead.

### What came off with the cards

**"In effect now" is no longer drawn.** It survives as words — the panel's terms line still prints
the engine's own "In effect for the rest of this turn" and "Used this turn" — but it has no
channel of its own, and the reasoning is the one above: it is the state the player already knows.

The grey that meant *not available to you* is also no longer on a site. A name greys only when the
building has not arrived, and that case prints its round underneath, so there is no ambiguity
between *not yet* and *no longer*. **There is currently no mark for "that moment has gone"**, and
whether there should be is open — see section 13.

---

## 12. What can be built today, and what has to wait

**~~Hiring needs to know what the player holds, and this board has no resource state at all.~~**
Overtaken. It was true while the board drew recorded sows and nothing else: there was no game
behind it, so the first version was the view and not the transaction — the column, the four
channels, the frame, and the phase rule about when a selection means anything, with nothing
hireable. That is the same order the placement cue was built in, named and carried and silent for
a while before it had anything behind it.

**A served game is behind it now.** `tools/board_server` holds a session, the page reads a
position and sends decisions back, and what the acting seat is carrying arrives with it
(`acting_resources`). Hiring is a press that reaches the engine, and the paragraphs below about
which gesture it is are the ones that survived; the ones about not having a game are kept only
because the order they predicted is the order it was built in.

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
than from geometry. And anything that wants to look like the board's own furniture takes
it from the board rather than copying its CSS — which in the generator means wearing the class.
The sites gave this up when they stopped being plates; what still does it is the two control
frames and the hire press's ground, which carry `.iplate` and add nothing, so the duty plates'
border, ground and corner cannot drift from them.

### Hiring is four mechanisms, and in three of them it is not a gesture

This was written assuming the transaction stage would need a verb — press Hire, choose a
building, pay. Driving the engine says otherwise. Every building that can be hired reaches a turn
in exactly one of four ways, and they partition the catalogue cleanly:

**The table below was wrong by five buildings and is replaced.** It said pulpit, reliquary,
scriptorium and stone_yard reached a turn in no way at all; three of those four do, and the Bank
and the Library were missing from the step row. The engine learned them and the table did not.
What follows is measured over the 320 positions in `scenarios/` by walking `legal_actions` for
the three turn fields and `turn_steps` for the steps, with each position also asked once with its
resolution committed so the end-of-turn window is included. The step row is split, because which
KIND of step a card uses is the whole of what decides how the board asks for it.

| how it reaches a turn | the field | buildings |
| --- | --- | --- |
| a step that asks nothing further | `BuildingActivationStep` | bank, customs_house, guild, pulpit, scriptorium |
| a step that asks **where** | `BuildingRelocationStep` | dormitory, inquisition, library |
| a step that asks **which way and how much** | `BuildingConversionStep` | brewery, grain_store, indulgences, stone_yard |
| a field on the duty action | `hired_building_id` | chapel, chapter_house, infirmary, mill, mint, quarry, well |
| a field on the sow | `sow_route_building_id`, and a secondary | cloisters, kogge |
| a field on the taxation | `taxation_majority_building_id` | customs_house |
| the enabler of a free hire | `free_hire_enabler_building_id` | wagon_yard |

**AND THE NINE IN THE TWO "FIELD" ROWS ARE STEPS AS WELL, since 29 December 2026, for a reader
that asks for them.** The table is what a reader of whole turns is offered and is still measured
that way. A board asks `turn_steps(..., hires_for_the_turn=True)` and takes each of the nine as
a `BuildingActivationStep`, paid when it is pressed; see item 7 of "The Bank: what is left, in
order".

Since late December 2026 the last row reaches **any live building**, by the eligibility an
ordinary hire already uses: live, not donated, not already yours, on the market or on another
player's board, and a refusal about price is no refusal at all when the Wagon Yard is paying. It
replaced a hand-kept list of nine, which was both too small — it never named a route, a trade or a
relocation, all of which are hired the ordinary way — and wrong about four of the nine it did
name, listed as supported while no turn could carry them. A hire the Wagon Yard settles now
arrives **wherever that building's hire arrives**: on the step for the Guild, the Pulpit, the
three modifiers, the four trades and the three relocations, and on the turn's own hire fields for
the two sow routes and the seven a duty action carries. It is offered **beside** the paid hires
rather than in place of them, and taking it spends the Wagon Yard for the rest of the turn — which
is one turn, which is one round.

**IT REACHES ALL TWENTY-TWO AND A TEST SAYS WHICH.** The widening came in two halves and the
first one looked complete: hires are settled in two shapes — a state per payment for the steps and
the sow, and a list of payment OPTIONS for the seven a turn carries on `hired_building_id` — and
only the first was asked, so the Well, the Quarry, the Mint, the Chapel, the Mill, the Infirmary
and the Chapter House were still left out while every guard that named a building passed. The
guard that now holds this reads the catalogue instead of naming buildings: it takes the hireable
set from `HIRE_WINDOW_BUILDING_IDS`, subtracts what the catalogue calls deferred, and fails on a
building a turn can hire and the Wagon Yard cannot.

**AND ONE FREE HIRE IS ONE PER TURN AND NOT ONE PER QUESTION.** A turn asks for hires in several
places — the sow's two routes, then the duty action's own — so a hire the Wagon Yard settles hands
back a state with it spent, the same courtesy a paid hire does with its payment. Without that the
sow takes it and the duty action takes it again.

Three cards appear in more than one row. The Bank is both a step and a payment on a turn; the
Customs House is a step and a field on the taxation; Kogge and Cloisters are the sow's and are
also paid for on the action that carries them.

**AND THE WAGON YARD IS IN A ROW OF ITS OWN BECAUSE IT IS NOT HIRED AT ALL.** It was a step like
the other three modifiers until December 2026, when hiring it stopped being offered: its effect is
that a hire costs nothing, so paying to hire it was paying for the thing that means not paying,
and whatever it then freed could have been paid for directly at the same price. `NOT_HIRED_AT_ALL`
is the rule. What reaches a turn now is its OWNER's free hire, which is not a hire of the Wagon
Yard but the reason something else was not paid for -- and that is a different kind of row.

**THE REASON IT WENT IS THE TREE SEARCH, AND IT COST NO STRATEGY TO SAY SO.** Every hire costs one
of whatever the Merchant's counter shows -- `_HIRE_COST` is 1 and the price is not per building --
so paying one for the Wagon Yard and then freeing a hire of X leaves a seat holding X and one
less, which is where hiring X directly would have left it. The option was the long spelling of the
short one, and a search spends visits on both. Over the 339-scenario corpus four positions offered
the hire; `legal_actions` did not move, because it was only ever a committed step, and what went
was what the step opened: 38 legal actions and 3 further steps behind the four, one of them a
58-turn walk. A step is a branch, so what is saved is a subtree per position rather than four
moves. `docs/architecture/search_and_pruning_model.md` carries it as the second example under
dominance pruning, including the one line where the dominance is not total: a market hire pays the
bank and a hire from another player pays that player, so taking the Wagon Yard from the market to
free-hire a rival's building denied that rival their fee at no extra cost. The board is not
affected either way -- it never drew a press for it.

**Two of the catalogue reach a turn in no way at all, and each for its own reason.** The
Confession Box is hired in the round end's own sequence rather than in anybody's turn —
`HIRED_OUTSIDE_A_TURN`, and the card draws no mark for exactly that reason. The **Reliquary** is
the one entry whose `effect_status` is `deferred`: nothing in the engine takes it, so nothing in
the board can offer it. See section 13.

**The first three rows are what the player DOES, and the board asks each of them differently.** A
step that asks nothing is pressed in the card's corner and sent. A step that asks *where* is
pressed in the corner and then answered on the wheel — section 14 has what is untested about that.
A step that asks *which way and how much* is a trade, and is answered on the player's own
counters -- it kept a row of buttons under the card until 31 December 2026; see entry 11 in
section 14.

**Only the steps are something a player DOES.** In the last three rows the hire is an attribute
of a choice already being made: which route, which duty action, which taxation. You do not hire
Kogge and then take a route — choosing a route that only exists because Kogge is reachable IS the
hire, and the engine prices it on the action.

**This was first read as "the hire mark has no job", and that was wrong.** The reasoning slid
from *hiring is an attribute of the action* — true, and a fact about how the engine encodes a
turn — to *hiring is not a gesture*, which is a claim about the player and does not follow. A
person deciding to hire Kogge is plainly making a decision, and making it before they choose a
route. The encoding does not get to set the order a player decides things in. It only requires
that at Confirm, every decision has resolved into one action.

### The hire mark is a filter, and that is the whole transaction stage

**There is no hire mark any more, and the argument below is unaffected.** The press moved out of
the control row and into the panel, on the card it hires, under the price it pays — so it no
longer has to answer "which building?" and the confirm that used to answer it for you is gone
with it. One press takes the hire; redo turn is the way back. What follows is about what the
press *does* to the set of legal actions, and that is unchanged: substitute "the press in the
panel" for "the Hire mark" throughout.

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

**Superseded by section 7.** This section worked out the moments by inspection, because at the
time nothing in the engine named them. `pilgrim/rules/buildings.py` names them now, per building,
and the board reads that list — so where the two disagree, section 7 is what the board does. The
reasoning below is kept because it is how the list was arrived at.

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

The Bank does two separate things and they are written down in two separate places.

**A hire fee paid in its silver is an ordinary hire payment.** A fee is owed in the resource the
Merchant named, so `hire_payments` reading `guild: silver` where the counter says wheat is the
Bank paying it, and nothing else can make that true. There is no field saying so, for the same
reason there is no field saying which of two wheats was spent:

```
holds stone 0 / silver 2 / wheat 2, owns the Bank
  hire Infirmary for 1 wheat                        -> silver 2 / wheat 1
  hire Infirmary, Bank swaps the wheat for 1 silver -> silver 1 / wheat 2
```

Same allocation, same hire, same outcome. **This is the only mechanism on the board that offers
one action at two prices**, and the board cannot choose well between them, because whether wheat
or silver is dearer depends entirely on what the player intends next. So it is not folded into the
price as "1 silver (via Bank)" — that would hide a decision. Both answers hang under one question,
"The Bank lets you pay in coins instead of wheat. Choose how to pay.", and the page asks the
engine (`hire_payment_resources`) whether there are two answers rather than working it out.

**A duty's own costs are what `bank_payment_building_id` is for**, and that is all it is for now.
It used to carry hire fees as well, through a `bank_payment_hired_building_id` naming the hire it
covered — which reached the seven buildings whose hire an action happens to carry and left the
other fifteen, every hire that arrives as a committed step, unable to be paid for in silver at
all. One fact, two homes, and the second one was the smaller.

**One transaction a turn, counted across both.** A turn may replace a hire fee or a duty cost,
not one of each: the card gives one transaction and these are two uses of it. The engine reads
what has been spent off the turn's own hire events rather than storing it.

**Hiring the Bank is a committed step, in all three windows.** A seat that does not own one needs
it in hand before a fee is owed, and the earliest fees are owed before the sow. One way in, so
there is one spelling of a turn that uses it. A Bank hired from the market in the round's own
resource is not offered as a payer, because every hire that round costs that same resource: the
turn would hand it over either way and hand over a silver on top.

**WHAT IT DOES NOT COVER, AND WHY EACH IS DELIBERATE.** The card says "instead of any single
resource (including Piety) for one transaction", and three kinds of transaction do not offer it.

*The four conversions, which ARE transactions and are in scope.* **Agreed 23 December 2026 and
built 31 December 2026 — entry 11 in section 14 has what was pressed.** The Grain Store, the
Stone Yard, Indulgences and the Brewery are called Conversion by the catalogue, and that is a
category name rather than a rules claim: buying and selling are transactions, so the Bank's card
covers them.

WHAT THAT ACTUALLY CHANGES IS ONE BUILDING, measured over both corpora. Three of the four trade at
an even rate — one stone, one wheat or one piety for one silver each way — so paying the goods in
silver cancels against the silver received and the seat ends on the position it started from:

    sell 1 stone       give 1 stone,  receive 1 silver     1 stone fewer, 1 silver more
    with the Bank      give 1 silver, receive 1 silver     exactly where it started

THE BREWERY IS THE EXCEPTION BECAUSE ITS RATE IS THE ONLY UNEVEN ONE: a single wheat for TWO
silver. The Bank pays the wheat with one silver and the sale pays two, so the seat is a silver
ahead — every turn, for as long as both buildings stand. It is not free: it spends the Bank's one
transaction, so it is what a seat does on a turn where the Bank has nothing better to pay for.
**A silver a turn from Bank and Brewery together is intended.**

AND THE SORTING IS THE RULE WE ALREADY HAVE, not a list of which buildings qualify. A substitution
that lands on a position another turn already reaches is the same turn spelled twice -- which is
what refuses Give Alms, and refuses the three even conversions for the same reason and in the same
words. The Brewery is not refused because it is not a duplicate. Nothing names it, so a rate
changed later opens or closes itself.

*Piety.* The correction above has a correction of its own. This said nothing in the game costs
piety; it was then changed to say that SELLING piety at the Indulgences is a piety cost, on the
strength of a measurement that piety leaves the seat. That measurement was true and the conclusion
was wrong: a conversion gives goods, it does not pay a cost, and the Bank pays what the game
REQUIRES. Selling piety SPENDS piety and COSTS nothing. So the original statement stands — no cost
in the game is owed in piety — and the card's "including Piety" clause has nowhere to bite until
the map arrives.

What is still deferred is a piety cost worth replacing — building shrines and connecting roads to
a pilgrimage site, both of which want the map. `_BANK_REPLACED_RESOURCES` keeps the name as the
place that work will land, and until then no duty action passes a piety cost.

*The Confession Box, which is a rule and not a gap.* The card reads as though the Bank reaches
it and the engine does not: the round end pays for the Box through `apply_building_hire_payment`
with no substitution in the path, and the Wagon Yard's free hire does not reach it either. As of
23 December 2026 that is the rule rather than an omission. It is the only hire fee in the game that
silver cannot settle -- every fee taken inside a turn can. Section 14 has the reasoning and what the
rule costs.

*Give Alms, where the gap is one wheat wide.* A Give Alms payment's wheat is not reachable either,
and it is worth stating why it nearly does not matter. Alms already takes wheat or silver, so
substituting silver for the wheat given is the gift in silver the engine already offers — the same
sentence as the trades above. It differs only under a Mill, which waives the SPENDING of up to two
wheat and does not waive silver: a three-wheat gift then costs one wheat, and that one is the only
thing the Bank could buy. Measured over both corpora, 189 alms offers spend wheat and 5 of them
have a Mill in effect. So the gap is those five.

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

Struck-through items were open and are answered; they are kept because the answer is only legible
beside the question.

**How the panel says what a building does.** The biggest open question in this file. Section 5
settles *where* a building's words appear and nothing about what they should say, in what order,
or how much of a 494 × 247 card they should take. The present arrangement is the shortest thing
that carries the four facts the engine already has, and should be expected to change.

**The 24 building pictures.** None exists. The panel is words on black, and the intent is that a
building shows its own art in the frame the way a duty does. Section 5 keeps what the old brief
got right about their direction — scenes, not object portraits — and leaves the size, the grades
and the pipeline open, because the frame that fixed those numbers is gone.

**The engravings are placeholders.** All 24 are recorded as such. Replacing one is filing a
better cut at the same name with a higher version; nothing in the generator changes.

**~~No mark for a window that has gone.~~** Answered, and the objection was answered first,
because it turned out to be right and to be right about one answer only.

The proposal was the line under the name: one question — *when can I have this?* — answered
"Round 15", or "After the sow", or "Not this turn", or nothing when it is open now. The objection
was that at the end of a turn twenty of the twenty-four would print the same sentence, which a
colour tolerates and a word does not.

**Measured before anything was built**, over the 117 positions in `scenarios/` that deal a full
board. The objection understates it as a proportion and overstates the population: a game deals
twelve, not twenty-four, and at the end of a turn **10 to 12 of those 12** print "Not this turn"
together once the buildings have arrived — 11.5 of 12 on average at round 13. But the shape is
not constant. At round 1 all twelve print twelve *different* rounds and nothing ties at all;
round 9 averages 6 of 12. And the other three answers never go near it: before the sow the
largest group is 7 of 12 and before the action 4 of 12, both usually 1.

So the failure is one answer at one moment, and that is what was dropped. The line prints the
round, "After the sow", "At end of turn" and "Not this turn" — but at the end of a turn, where
the answer is true of nearly everything, the sites fall silent and the status line says it once:
`endTurnNoHire`, "Confirm End of Turn — nothing more to hire this turn". A fact about the moment
belongs on the line that describes the moment, not on twelve sites.

Two things left behind. The sentence is gated on nothing at all being hireable rather than on
Library, because the Guild and the Bank are in the end-of-turn hire window too — so in the
position where one of those IS on offer the line says the plain thing and the closed sites stay
silent with nothing saying why. And the line still names only Library among the three. Both are
smaller than what was there before, and neither is this question.

**THAT ROSTER WAS WRONG FOR A FORTNIGHT, IN TWO PLACES AT ONCE.** It read "Guild, Confession Box
and Wagon Yard", here and in the board's own comment at the gate, and of those three only the
Guild is still in that window: the Confession Box left it for the round end, which is not a turn,
the Wagon Yard stopped being hireable at all in #597, and the Bank arrived in #601 without being
named in either place. The COUNTS in this brief were held against the engine and stayed true
through all three changes; the NAMES beside them were held against nothing, so they drifted.
`test_the_brief_names_the_end_of_turn_window_the_way_the_engine_does` now holds them too.

**AND THE TWO SETS THIS SENTENCE SITS BETWEEN HAVE BEEN RENAMED**, because both were called "end
of turn" and they answer different questions. `EFFECT_AT_END_OF_TURN_BUILDING_IDS` is whose
EFFECT belongs to that moment, and it is Library alone — a rule off a card.
`HIRE_WINDOW_BUILDING_IDS["end_of_turn"]` is what may still be HIRED there, and it is the Bank,
the Guild and the Library — a hand-kept reminder. Reading one as the other is what produced the
roster above, so the names now say which is which.

**~~Conditional hire windows.~~** Revisited, and two of the three are answered against the
condition. The list in `pilgrim/rules/buildings.py` stays unconditional; the third is still open
and now has a reason it cannot be closed yet.

**Indulgences and the Stone Yard: closed, and the draft condition was backwards.** It read "only
when the hire price is silver and there is something to spend it on" — only when the purse holds
silver. Both buildings trade in *both* directions: Indulgences buys **or sells** piety for a
silver each, the Stone Yard buys or sells stone. A player holding no silver and three stone has
the best reason in the game to want the Stone Yard, and the condition would have taken it off the
board exactly there. Measured: across `scenarios/`, the Stone Yard is live with an empty purse in
5 positions and all 5 hold stone to sell; Indulgences in 2, which hold piety. Seven of seven —
and three of them are named `stone_yard_*_sell_stone_001` and two `indulgences_*_sell_piety_001`,
fixtures written for the trade the condition would have hidden.

That is also the second time this argument has been had. Section 11 settled that a window closing
is a fact about the **turn** and not about the purse: the hire press greys when the engine would
refuse the price, which is what says you cannot pay, while the light says you are running out of
time to. A condition on holding silver is an affordability gate wearing a window's
clothes, and it would have made the exception the rule was written against.

**The Wagon Yard: a different shape, and still open.** It frees a hire, so its claim on the last
moment turns on whether anything can be hired there at all — a fact about the board rather than
about the purse, which is why section 11 does not dispose of it. What stops it being settled is
evidence. (What its free hire REACHES is settled: any live building, by the ordinary hire's own
eligibility. See section 12. What is still open here is the last moment of a turn.) It is live in 23 positions across `scenarios/` and 19 of those deal two buildings, so
the 22 with nothing to free are mostly a fixture being small; of the 117 positions that deal a
full board it is live in **2**. Unlike the status-line question above, where every full deal
exercised the board, this corpus cannot answer it. It wants positions from play.

**And the cost of leaving it open has gone up**, which is the one thing that has changed. The
original note said an unconditional membership "only ever offers a reminder that turns out not to
help". True while a window was a shimmer. The line under a building's name now answers the
question in words, so at the end of a turn a Wagon Yard with nothing to free says nothing at all
— and on that line, nothing means *take it now*.

**~~How the in-effect light is drawn.~~** Overtaken rather than answered: the light no longer
means *in effect*. Section 11 records what replaced it and why. The iron sprite sheet it once
shipped as is still inlined on the page and is worn by nothing.

**~~Whether more than one building can be hired per turn.~~** Answered by measurement, in section
6's predecessor: a turn can hire two. Of the committed turns the corpus offers, 1,637 hire
nothing, 333 hire one and 4 hire two. The "hired this turn" state was needed, it exists as
`hired_by`, and the name wears the hirer's colour for the rest of the turn.

**~~Where Season End goes.~~** Answered: under the controls, as a quiet line saying how many
rounds the season has left. The number is the ship's, not the round counter's — see section 8.

**The red.** `#b5503f` is invented and is still the only value on the board with no provenance.

**The neutral grey.** `#8a8a8a` replaced the board's own warm `--dim` because at 13px on black the
warm grey read as a dull gold. It is now the only cool value on screen.

**What a deferred effect looks like.** One catalogue entry is `deferred`, so a market can hold a
building that does nothing yet. Offering it as a hire would take a resource for no effect; saying
nothing would be worse.

**Where the player boards go.** The free 639 to the left of the module is theirs, and the wordmark
now has its top-left 248 × 80. The wheel's overspill is in there as well.

**~~Whether a donated building is in effect for its owner.~~** Answered by the designer: no. A
donated building cannot be used by its owner or hired by anyone. `BUILDING_DONATED_IN_EFFECT` is
false, so nothing lights it, and the grid tests pin both the owned-and-donated and
hired-and-donated cases to that one constant.

**~~Dead geometry.~~** Done as its own change. The buildings-frame rect and the seven column
keys are gone from `geometry.py`, along with `BUILDINGS_COL_X` and `BUILDINGS_NAME_SIZE`. The
`rowH` and `rowGap` still published belong to the site grid and are read by `drawBuildings`.

---

## 14. Outstanding

Section 13 keeps the questions this file has argued with, answered and unanswered. This section is
shorter and more boring: **what is built and not right, and what is built and not yet played.** It
is written to be worked through and emptied.

### Open items, as they stand on 31 December 2026

**THE LIST, IN ONE PLACE.** The sections under it are the record: what was found, what was
ruled and what was built. This is what is left, and every line was pressed on the board or
measured in the engine on that day unless it says otherwise.

**Waiting on the designer**

- **The recorded sow's own relocation.** Before a relocation was a step it was a node in a
  recorded sow, and that path is still in the page, reached only by the `RECORDED SOW` button
  in the left panel. Remove it, or keep it as a tool -- see "The relocation questions" below.
- ~~**When a hired Dormitory, Inquisition or Library is paid for.**~~ Ruled and built on
  1 January 2027 -- entry 13 of the Bank's list. The fee leaves at the press of the hire mark,
  as every other hire's does.
- **Wording not yet approved.** Two refusals -- "No duty value left for another step" and
  "Outnumbered here, and not enough silver for the cost and the action" -- the five lines a
  trade is asked in (entry 11 of the Bank's list), and the end of a served turn: "Confirm End
  of Turn, or use a building", "..., or hire a building", "..., or use or hire a building".
- **The tests leave recordings behind.** A run of the suite writes two games of one line each
  into `recordings/played/`, where they show in the board's list of games to watch.

**Postponed by the designer**

- **The Customs House's darker acolyte is a temporary representation.** It is the ordinary
  figure with its robe at 66%, and is to be exchanged for a better-looking acolyte of its own.
- **A card says nothing about a hire moment that has gone, or has not come.** It prints its
  price over a grey mark. Waits for the building cards to be redesigned. Since 1 January 2027
  the round panel lists the turn's four steps while a round is played and marks the one the
  turn stands in, which says which moment it is but still not on the card.
- **A building paid for and not used** has no line saying so -- with one case closed on
  1 January 2027: the card of a hired Dormitory or Inquisition that the sow has shut read
  "Hired for this turn — free to use" over its grey bolt, and reads "Hired for this turn — not
  used". What is still postponed: nothing on the status line says so at the moment it
  happens; a Library hired and left alone ends with the turn unremarked; a building hired to
  boost a duty action that is then not taken reads "In effect for the rest of this turn"; and
  a hired trading building with nothing left to trade has not been pressed.
- **The 24 building pictures and their engravings** -- section 13.

**Built, and not right**

- **The Pulpit's two controls disagree about the first moment.** A held Pulpit's bolt is lit
  before the sow and works there; a Pulpit on the market cannot be hired until the sow is down,
  because its one published moment is before the action.
- **The cards that trade gild a moment early.** The published moments give the Brewery, the
  Grain Store, Indulgences and the Stone Yard no end of turn, and the engine offers all four
  there. The board follows the engine, so they can be hired -- but the last-chance light is
  read off the published list and shows before the action, when it is not the last chance.
- **Nothing is pressable on a turn the acolyte shortage spends** -- the section below.
- **Two sentences nothing reaches.** `nothingToDonate` and `nothingToBuild` are still
  published, for a box that can no longer be chosen with nothing to name.

**The engine and the tools**

- **The Bank at Give Alms under a Mill**, five offers wide, and piety, which waits on the map
  -- 6c of the Bank's list.
- **A Cloisters turn that skips nothing** is still offered by the engine. The board does not
  send it.
- **`docs/rules/Buildings.md` describes the four trades as part of a whole turn.** Since entry
  11 the hire is a step and the trade is a step.
- **The offered-against-accepted audit does not walk a hire taken as a step.** The four trades
  have a test of their own; the other hires do not.
- **The turn player hires the Cloisters and the Kogge by walking** -- the section below.

**Waiting on the map**

- Build Roads, which is not wired; the Reliquary, whose effect is deferred; and anything
  that costs piety.

**AND A NEW SAVED POSITION MOVES THREE COUNTS.** Every file under `positions/` is read by
`tests/test_duty_action_refusals.py`, by `tests/test_offered_against_accepted.py` (the slow
lane) and -- where it holds a Scriptorium or a Customs House --
`tests/test_the_buildings_stand_together.py`. Each pins what it read. The third was missed on
31 December 2026 and found by CI.

### No card can act on a turn the acolyte shortage spends

A seat with nobody in the City or on a Duty cannot sow, so the rule spends its turn before the board
is drawn -- see "A turn that cannot be taken" in the engine and UI overview. **Nothing is pressable
on such a turn**, from either end of it: the resolution arrives already committed, so `turn_steps`
answers with nothing, and that is one question at the top of it rather than a list of which cards to
exclude.

THE PULPIT IS WHY THIS IS WORTH SAYING OUT LOUD. Its card -- "Ordain one serf from the village and
move them to the abbey with no {wheat} cost" -- is word for word the empty-abbey Oblate, free. While
the Oblate was an action a seat submitted, a Pulpit holder could use the card first and then Oblate
that acolyte onward to the City, collapsing the rule's two-turn recovery into one. Measured over the
whole catalogue, six cards could act in a shortage before the rule was settled at the turn boundary:
the four conversions, the Guild, and the Pulpit. None can now.

AND THE TWO START-OF-TURN CARDS COULD NEVER HAVE HELPED ANYWAY, which was a happy accident and is
now pinned. The Dormitory brings an acolyte back from a Duty and a short seat has none on Duties;
the Inquisition sends one out of the City and a short seat has none in the City.

### The bolt is drawn on four cards where it can never light

A held card carries the bolt when its own effect is an act — section 10. Nine cards qualify, and
**five of them can be pressed by their holder: Guild, Pulpit, Dormitory, Inquisition, Library.**
The other four never can.

Measured over `scenarios/`, each position asked twice so the end-of-turn window is included:

| card | steps from `own_active` | steps from a hired source |
| --- | --- | --- |
| guild | 4 | 8 |
| pulpit | 3 | 3 |
| dormitory | 1 | 12 |
| inquisition | 8 | 32 |
| library | 18 | 45 |
| bank | **0** | 1 |
| customs_house | **0** | 8 |
| scriptorium | **0** | 5 |
| wagon_yard | **0** | 4 |

It is not a thin corpus. `_legal_modifier_building_hire_steps` labels every step it makes with
`_hired_building_source_label`, so those four can only ever be offered from the market or from
another player: **a holder's bolt on them is grey at the start of the game and stays grey for the
whole of it.** A promise the board cannot keep.

For three of them the grey is nearly honest. They are permitters — owning the Scriptorium means
its permission is already yours — so there is nothing for a press to do, and before the bolt
existed their holder saw a greyed hire mark instead. All that changed is which dead icon sits in
the corner.

**The Wagon Yard is the one that matters**, and it is the next thing to decide. Its effect is not
a permission but an act: one free hire, spent when taken.

Half of that is now answered. The engine offers the free hire for any live building and offers it
on the same step or the same turn field as the paid hire of that building, so there is a press for
each TARGET: a free Guild activation is a press on the Guild's card, a free Kogge is the sow that
walks the reversed spokes. What there is still no press for is the Wagon Yard's own card — its
bolt would mean "and now choose which of these to take for nothing", which is a question about
other cards rather than about itself, and the board has no gesture for that yet. Its owner's bolt
is therefore still grey, and a holder reading only its own card cannot tell that the free hire is
on offer at all.

So what is left here is one piece: **narrow the set to the cards whose holder can press** (read
from the engine rather than typed, the way `SINGLE_ACT_BUILDING_IDS` is guarded today), and decide
whether the Wagon Yard's card gets a bolt that opens a choice of targets or stays grey because
every target already has its own.

**TWO OF THE FOUR ARE ANSWERED, AND NOT IN THE WAY THIS SECTION EXPECTED.** The Scriptorium and
the Customs House are named passive in `PASSIVE_EFFECT_BUILDING_IDS`, published beside the
single-act set, and their holder's corner is now empty rather than carrying a dead mark -- a
permission is not an act, so there was nothing for a press to do and the corner says so by being
blank. The Bank is answered too, but by a different control: the corner's two plates were being
drawn on top of each other, and with the overlap settled the Bank's holder sees the live ability
press wearing the bolt. Measured again on main: the Bank still has **0** own_active steps, so the
mark that lights is the turn's question about the card rather than a step on it.

**AND THE BANK'S CORNER IS EMPTY TOO -- decided 27 December 2026, built 28 December.** Paying
with the Bank is done on the player's own counters, so its holder's card carries no mark and the
bolt's set is Guild, Pulpit, Dormitory, Inquisition, Library and the Wagon Yard. Which cards are
paid with there is `COUNTER_PAID_BUILDING_IDS`, carried to the page as `GEO.counterBuildings`
and asked by `paidOnCounters`; the holder's card reads "Yours -- press silver on your board to
pay with it". See step 3 in the Bank's own list below.

**AND THE WAGON YARD'S BOLT IS A SWITCH -- ruled 29 December 2026.** Not a choice of targets:
pressing it says "the next hire is free", and the target is then chosen on its own card like any
hire. Built for the hires a turn carries (6a); the Guild and the Dormitory are 6b in the Bank's
list below.

**SO NONE OF THE FOUR IS LEFT, AND THE HEADING IS HISTORY -- played 31 December 2026.** Every
building was put in a seat's hand in turn and its card opened before the sow, after it and at
the end of the turn. Ten held cards carry a bolt: Brewery, Grain Store, Indulgences, Stone
Yard, Guild, Dormitory, Inquisition, Library, Pulpit and the Wagon Yard. Each lights and acts
at a moment of its own. The Bank's, the Customs House's and the Scriptorium's corners are
empty, as ruled.

**WHAT WAS WRONG WITH THE BOLTS WAS THE OTHER WAY ROUND: TWO THAT STAYED LIT.** A held
Dormitory's and a held Inquisition's bolt were lit after the sow, on cards that say "at the
start of a turn", because a holder's bolt asked only whether the engine offers the step -- and
the engine is told nothing of a sow until the whole turn is sent. The Inquisition's then moved
an acolyte after the sow; the Dormitory's did nothing, its acolyte already walked off the tile
its step names. The same cards on the market were right, their hire marks greying with the
first acolyte lifted. A holder's bolt asks the same published moments now -- `closedByTheSow`
-- and no other held card is touched: the Pulpit, the Guild, the Library and the cards that
trade have a moment after the sow, and the Wagon Yard publishes none.

### The Scriptorium and the Customs House on the figures

Both are passive: no press, and what they do is drawn on the acolytes of the seat that has one
to use. **Ruled 31 December 2026, and built.**

| In play | Before Taxation is chosen | With Taxation chosen |
| --- | --- | --- |
| Scriptorium | a ghost on every duty tile the seat stands on | the same |
| Customs House | the seat's figures on the Taxation tile are dark | the seat's figures on every duty tile are dark |
| both | the Taxation tile dark and unghosted, a ghost on the others | every duty tile dark, and no ghost anywhere |

- **The Customs House shows before the press.** It darkened nothing until Taxation was chosen,
  so a seat holding one saw no sign of it while deciding where to sow. The Taxation tile is
  dark for as long as the building is in play, and stays dark whatever is then chosen: it
  says what the building does on that tile, not what the player picked.
- **A tile is dark or ghosted and never both.** A majority handed over outright is stronger
  than one acolyte more, so where the robes are dark the ghost has nothing left to say.
- **Never the City, and never another seat's figures.**

**THE ENGINE ALREADY RESOLVES THE PAIR THIS WAY**, measured on a made position with the seat
outnumbered on Taxation and on Produce and level on Give Alms. A Taxation gains at most one
resource with neither building, one with the Scriptorium, three with the Customs House and
three with both -- and with both it leaves exactly the positions the Customs House alone
leaves. Every other duty leaves exactly what the Scriptorium alone leaves.

The two questions are `carriedHere` and `ghostedHere`, asked by `drawFigures` for each
column; which tile carries Taxation is read off the boxes by `taxationSlug()`. The darker robe
is a placeholder -- `.fig.carried`, the robe at 66%.

**THE DARKER ACOLYTE IS A TEMPORARY REPRESENTATION.** It was chosen on the day as a stand-in,
and is to be exchanged for a better-looking acolyte: a figure of its own that says "this seat
holds the majority here" without reading as an acolyte standing in shadow. Nothing else in
this section waits on it -- which tiles wear it, and when, is settled above.

**A POSITION TO PRESS THE PAIR ON:** `A Scriptorium and a Customs House` in the board's list,
the seat outnumbered on Taxation and on Produce and level on Give Alms, with a guard on its
note.

### The Bank: what is left, in order

**REWRITTEN 27 DECEMBER 2026, AFTER THE BANK WAS DRIVEN END TO END.** The list that stood here was
written from the code and from one walk on one position. It called the hire fees finished and the
status line "the smallest of the seven". Neither survived being pressed. This is the plan that
replaced it, and three decisions taken with it.

**How it was measured.** Engine: every turn offered at the start of a turn over `scenarios/` and
`scenarios/playtest/` (352 positions) and `positions/` (9 more). Board: the generated action board
served by `tools/board_server`, by real clicks, each case taken to Confirm and the resources read
back afterwards. Positions the list did not have were made in a scratch copy and are not in this
tree.

**What stands.** The engine's Bank is right and is kept -- this is not a restart. It offers 29
turns that carry `bank_payment_*` (20 Ordination and 4 Construct Building in the two corpora, 5
more on `bank_on_a_full_board`), and in all 29 the silver that leaves is the Bank's amount plus the
tile's fee, and the wheat or stone that leaves is the cost less the Bank's amount less the Mill's
waiver. A Bank hired from the market or from another player arrives as a committed step and then
pays exactly as an owned one does. On the board, an ordination paid 1 wheat + 1 silver, the same
paid 2 silver, a Construct paid in silver, a hired Bank, and a hire fee paid in silver where the
seat also holds the Merchant's resource all commit correctly.

**What is wrong.** Ten things and one leftover. All but 9 and 10 were seen on the board.
**All ten are closed** -- see steps 1 to 4 below -- and are kept here so the numbers the steps
refer to still mean something.

| # | What happens | Where it comes from |
| --- | --- | --- |
| 1 | The line says nothing about cost on 28 of the 29 turns. Only a Mill and a Bank together print a clause | `_cost` in `pilgrim/io/board/duty.py` returns from inside the loop that finds the Mill's waiver, and counts wheat only |
| 2 | Construct states a false cost: Chapel with 1 stone and 3 silver, Bank pressed, reads `Chapel (cost: 1 stone)`; the turn pays 1 silver and keeps the stone | `COSTS` holds `ordination` and `give_alms_paid`; Construct is never asked |
| 3 | The Bank spends with nobody pressing it: Well with 0 stone and 2 silver reads `costs 1 silver`, and 2 silver leave | every turn left carries the Bank, so the board takes it as said |
| 4 | With no wheat, Ordain is refused -- `Ordain costs 1 wheat and you have none` -- pressed or not. The engine offers three such turns and none can be reached | `ordination_step_refusal` answers `no_wheat` without asking about a Bank |
| 5 | Confirm commits a step nobody pressed: Mill + Bank, Ordain and Mission pressed, line at `(2/3)`, and the turn taken is ordain, ordain, mission | `liveTurnMade` takes the one turn left standing whatever its steps |
| 6 | A further press on the card turns 1 wheat + 1 silver into 2 silver with no word on the line, and no press takes it back short of Redo turn | `payWithTheBank` counts presses |
| 7 | A hire is greyed where the seat lacks the Merchant's resource, Bank and silver in hand: Guild, 0 wheat, 2 silver. The engine offers the step paid in silver | the building's row says `insufficient_resource` |
| 8 | A fee paid in silver still reads `In use this turn -- 1 wheat to the bank` | the card's terms line names the Merchant's resource and not what was pressed |
| 9 | A seat holding the Bank and the Scriptorium loses the Scriptorium on every Bank turn: majority at DV 2 becomes parity at DV 1 | the Scriptorium's pass is enumerated with `allow_bank_modifier=False` |
| 10 | A turn that walks the Kogge's or the Cloisters' route is never offered the Bank (0 of 103 in a probe), and never carries the Scriptorium either (0 of 1,136) | each eligibility list refuses the other buildings' fields; the cause on the walks is not yet pinned to a line |

The leftover, **gone with step 3**: `bankCoversOnOffer`, `bankCoversAskOf`, `bankCovers` and
`S.bankFor` asked which hire the silver covers by reading a fourth value of `answers.bank`. The
offer sheet publishes three -- the fourth went when `bank_payment_hired_building_id` did -- so the
question was never live.

**Three decisions, 27 December 2026.**

- **The Bank is paid on the counters and nowhere else.** Wherever a turn owes wheat or stone and
  the Bank is in hand with its one transaction unspent, the silver counter is boxed beside the
  resource's. A press on silver moves one of what is owed onto silver; a press on the resource
  moves one back. No press is no Bank. Where the turn cannot be paid without it, Confirm stays
  grey and the line says so. It is the gesture Give Alms and a hire fee already use.
- **So the Bank's holder has no mark in the corner**, as the Scriptorium's and the Customs House's
  have none. A Bank in the market or on another player's board keeps its hire mark: hiring is still
  an act. The card says where the paying is done.
- **The Bank works on a Kogge or a Cloisters walk.** How the acolytes moved is not a fact about
  how the turn is paid.

**The work, in order.** Each is finished when it has been pressed on the board.

**1. The engine lets the buildings stand together. DONE, #653.** The Bank on a turn that
carries the Scriptorium; the Bank on a Kogge or a Cloisters walk; and the Scriptorium and the
Customs House on those walks. A passive building is asked about once and the turns are enumerated
once with it counted, so the two extra passes and the hunt for the weaker twin are gone, and with
them the Scriptorium's twin-offer leak. The standing reading takes the passive buildings from the
position too: the board had been printing "Outnumbered ... take a Tithe" over a duty the engine
offered. Rows 9, 10. **Not ruled then, and not changed:** a turn whose own action building -- a
Mill, an Infirmary -- the Wagon Yard hired free is not offered the Bank. Ruled since; see "Before
step 3" below.

**2. One reading of what a turn costs. DONE.** `_cost` rebuilt so that any turn reports what
was owed, what was waived and by what, what silver bought and by what, and what is spent -- wheat
and stone alike, with a Mill or without one -- read off the turn's own events, which already
carried every figure. `COSTS` gained `construct_building` and
`construct_building_and_road_deferred`, the Bank's press asks for the new turn's reading, and the
clause names the silver as an item of its own. Rows 1, 2. A turn nothing came between still
carries no reading: an ordination paid in its own wheat says nothing about cost, as before.

**BEFORE STEP 3: PAYING BECOMES ONE MECHANISM IN THE ENGINE. Decided 28 December 2026.** The
counters are built on the turns the engine offers, so the engine is put right first.

**Two rulings, 28 December 2026.** A seat may hire one building or several in a turn; each
building is used once; there is no limit to how many are used. And the Bank is a substitution
used once a turn: how the seat came to the tile, what it hired on the way and whether a hire was
free are not facts about how the turn is paid. There is no list of pairs that are not allowed.
That settles the sentence step 1 left open.

**What the map found.** The engine settles a hire in two shapes. Where the hire is its own
committed step -- eleven enumerators, all through `_hire_payment_states` -- the fee is paid
against the position as it stands and whatever follows reads the state that is left. The Bank's
one transaction and the Wagon Yard's one free hire are then spent facts, and every pair comes
free. Where the hire rides on the duty action -- six call sites, through
`_hire_payment_options_with_free_variant`: the Mill, the Infirmary, the Chapter House, the Well,
the Quarry, the Mint and the Chapel -- it is an option with no state behind it, and the hire, the
Wagon Yard and the Bank are put together by hand for each duty. Every fault below is in that
second shape, or in the validator that reads it back. This is still not a restart: the first
shape is the design, and the second is what has not been moved onto it.

**How it was measured.** `tools/audits/offered_against_accepted.py` builds every payment a turn
could name, applies it, and holds what the engine accepts against what it offers. It prices
nothing -- the engine's own apply is the judge. Run whole on 28 December 2026 over two made grids
(121,968 hands dealt onto `positions/bank_on_a_full_board.json`, 211,349 positions with the ones
a committed step leaves, 2,734,596 turns on offer) and over the saved positions (4,621 positions,
273,179 turns). Every difference fell into a kind below and none was left unnamed.

| # | The two halves part | Made grids | Saved positions |
| --- | --- | ---: | ---: |
| 1 | Not offered: a building hired free by the Wagon Yard, with the Bank paying the duty | 20,951 | 0 |
| 2 | Not offered: a building hired for its fee, with the Bank paying the duty -- offered only where the seat could have shown the wheat itself | 18,672 | 0 |
| 3 | Offered, and refused when taken: the fee and the duty both in the Bank's silver, which is two transactions | 3,532 | 0 |
| 4 | Not offered: a Bank hired at the market for a resource is never let pay that resource. 4,666 of these would have bought more than its fee; the rest are one for one | 16,675 | 136 |
| 5 | Accepted, never offered: the Bank again after a step spent its one transaction | 11,428 | 3 |
| 6 | Accepted, never offered: an action building's fee paid out of what the action itself earns | 320 | 342 |
| 7 | Accepted, never offered: a Bank hired on the action itself, the way in that the hire step replaced | 57,245 | 3,917 |
| 8 | Accepted, never offered: a step that names no payment where no Wagon Yard is held. It is charged the fee and marks a Wagon Yard used | 7,498 | 1,381 |

Rows 1 to 3 are in no saved position at all, which is why no test had met them. Rows 5 to 8
could not be reached from the board, which plays only what is offered. **All eight are closed**
-- rows 5 to 8 by C below and rows 1 to 4 by D -- and the figures are kept as what was found. Beside these the audit counts
45,411 payments in the grids that are accepted and left out on purpose, because a turn on offer
reaches the same result and costs no more of anything; that count is held too.

**One limit the audit cannot see.** A turn names one hired action building, in
`hired_building_id`, so a Mill and an Infirmary cannot both be hired for one Ordination, nor an
Infirmary and a Chapter House for one Allocation. The ruling allows both. It changes the turn's
record, which the offer sheet reads, and is its own piece of work after step 3.

**The work, in order.**

**A. The audit is in the lanes. DONE.** `tests/test_offered_against_accepted.py` holds a
position of its own for each fault, a slice of the grids in the ordinary lane, and a wider slice
and the saved positions in the slow one. They are pins to be moved: each step below re-measures
them, and the faults go to nought.

**B. One price. DONE.** `pilgrim/rules/payment.py` prices a duty: what it names, what the
Bank's silver bought, what the Mill waived, what must be shown and what leaves the seat, with the
Bank taken first. Reading a turn back asks it -- for an Ordination, for both Constructs and for
alms given under a Mill -- in place of the lines each carried, and the two sums the list of
offers still makes under their old names are the same sum underneath. It does not price a fee:
a fee is paid when the building is hired, and a duty is priced against what the hires have left.

Nothing changed, and that was measured three ways. Every turn on offer and every payment the
audit builds, over 4,347 positions -- 683,122 of them, 169,091 taken and 514,031 refused -- is
offered, taken or refused exactly as before, to the last event and to the wording of the refusal.
The audit run whole reads the figures in the table above, each one. And five of the lines the
board prints for a Bank or a Mill were pressed on it again and taken to Confirm: each reads as it
did and leaves the stock it did.

**C. What is never offered is refused. DONE.** Rows 5 to 8, each turned away beside the
spelling that is offered. A duty's cost in the Bank's silver after a step has spent the Bank. A
Bank named on the action in place of the step that hires it -- and with that the lines of a turn
that paid for one are gone. A step that names no payment where no Wagon Yard is held. And a fee
paid out of what the action earns, by a ruling of 28 December 2026: **a hire's fee is paid at the
moment of hiring, and no payment is delayed.** The Well's, the Quarry's, the Mint's and the
Chapel's hire is settled before the duty pays out now, and not after.

Row 6 was wider than the audit had counted. The saved positions held 122 more: turns that hired
two buildings in one coin and held one of it, the second fee coming out of the action's
earnings. The audit asked only whether the seat held the coin at all, so it read them as
reaching a result already on offer.

Nothing on offer moved. Over 4,347 positions every list of turns and every list of steps is the
list it was, 22,944 of them; 8,674 payments that were taken are refused; nothing that was
refused is taken; and nothing that is taken leaves a different position. The audit run whole has
no row 5 to 8 left and reads rows 1 to 4 as before.
`tests/test_what_is_never_offered_is_refused.py` holds each refusal and what it says. One guard
spelled a step the old way and was respelled: `tests/test_grain_store_conversion.py`.

**D. What is accepted is offered. DONE.** The six call sites are on the first shape. A hire
that rides on the duty action is settled first, against the position as it stands --
`_action_hire_states`, which is `_hire_payment_states` asked for an action -- and the duty is
then priced out of what is left by `ways_to_pay`, the one price asked for a stock. An Ordination
is walked from a hand, `_OrdinationHand`, which is the position its hire left. Rows 1 to 4.

The three refusals written by name are one test. A price is left out only where another the
same stock can pay spends no more of anything and less of something, which today is silver for
a wheat the Mill was going to waive out of grain the seat holds, and nothing else. The Bank's
refusal of its own coin is gone from fees and from duties alike: for more than its fee it was
wrong, and one for one it is a judgement about a turn and not a rule about a payment -- section
6 and 7 of `docs/architecture/search_and_pruning_model.md`.

**What moved, measured over 4,347 positions against the engine as it was.** 6,356 turns are
newly on offer and every one is a turn the old engine took, to the same result. 160 are no
longer offered and every one is a turn it refused. The turns that were offered before and still
are come in the order they came in and leave what they left. 392 steps are new, each a fee in
the Bank's silver owed in the coin the Bank was hired in, which the old engine refused on both
sides. **No saved position offers anything at the start of a turn that it did not offer
before**: all of it there is behind a step that hires a Bank at the market, 3,957 turns and 392
steps in the 361 saved positions. Most of those are not in the audit's table at all -- they are
a Kogge's or a Cloisters' fee paid that way, and every turn that walks the route with it.

The audit run whole, over the 211,349 made positions, finds none of the eight rows and nothing
without a name, and the turns on offer there went from 2,734,596 to 2,793,740. What it still
counts is what is left out on purpose, the Mill's wheat: 39,033 in the grids -- 32,903 that pay
more for a result already on offer and 6,130 that come to one -- and 71 in the saved positions.

**On the board.** Pressed on the generated action board served by `tools/board_server`, by real
clicks, each taken to Confirm and the stock read back.

| Position | Presses | The line | Confirm leaves |
| --- | --- | --- | --- |
| Wagon Yard and Bank held, Infirmary in the market, a tile at parity, 1 wheat and 2 silver | Wagon Yard's mark, Infirmary's hire mark, Bank's bolt once, Ordain, Ordain | `Ordination (DV 1 + 1 (Infirmary)) — Ordain, Ordain (2/2) · costs 1 wheat, 1 silver (Bank)` | no wheat, 1 silver; two ordained |
| Bank held, Infirmary in the market at a wheat fee, 1 wheat and 3 silver | Infirmary's hire mark, Bank's bolt twice, Ordain, Ordain | `Ordination (DV 1 + 1 (Infirmary)) — Ordain, Ordain (2/2) · costs 2 silver (Bank)` | no wheat, 1 silver; two ordained |
| Bank in the market at a wheat fee, 1 wheat and 2 silver | Bank's hire mark, the sow again, Ordain | Ordain does not take | **not reachable**: the wheat hired the Bank, and with none left the board refuses Ordain before it asks about a Bank. Row 4 of the first table, and step 3's |

Nine sequences that worked before read the same and leave the same stock. **Two things the
board did not do, both closed by step 3.** After the Infirmary's hire mark nothing was live
until the Bank's bolt had been pressed the right number of times, and the board said nothing
about why -- the press count the counters replaced. And the third row above could not be
reached at all.

**A CORRECTION TO WHAT STOOD HERE.** This said the free hire was taken only if the Wagon Yard's
mark was pressed before the Infirmary's. Pressed again on 28 December, the order never mattered:
Infirmary's mark, then the Wagon Yard's, then the bolt reached the same turn. What was true is
that the free hire is the Wagon Yard's mark and nothing else -- a seat that hires the Infirmary
and never presses the Wagon Yard has made the PAID hire, which takes the wheat and so needs the
Bank twice. With a bolt pressed once that left nothing live and nothing said, which read as an
ordering fault and was the press count again.

**3. The counters. DONE.** The Bank is the third entry in `PAYMENTS`, beside Give Alms and a
hire's fee. Where the turn owes wheat or stone and a Bank is in hand, silver is boxed on the
player's own board; a press moves one of what is owed onto silver -- `bankPress` -- and the stock
it stands in for is then boxed to move one back. The press count, the Bank's ability press, its
bolt and the leftover are gone. Rows 3 to 6:

- **Silver is never spent unpressed (row 3).** The Bank's row in `ASKS` is a count that
  accumulates and nought rules nothing out, so the turns that need the Bank stay standing while
  a turn is put together; `turnPressedInFull` then takes the turn whose Bank pays exactly what
  was moved. Nought moved is no Bank.
- **A seat with no wheat can ordain (row 4).** `ordination_step_refusal` takes `stand_in`, and
  the seats payload passes the silver of a seat with a Bank in hand -- asked of
  `_bank_source_available_this_turn` for the seat to act, so a Bank hired this turn counts and
  one whose transaction is spent does not.
- **Confirm sends what was pressed (row 5).** `liveTurnMade` no longer takes "the one turn
  left": it is `turnPressedInFull` of however many are left.
- **A press has a way back (row 6)**, which is the stock's own box.

**What the board says while a turn is short.** The cost clause ends with what is still unpaid,
read off the offers -- `bankShort`, the least silver any turn of exactly the pressed steps pays,
less what has been moved -- so a dark Confirm says what it is waiting for:

| Position | Presses | The line | Confirm |
| --- | --- | --- | --- |
| Wagon Yard and Bank held, Infirmary in the market, 1 wheat and 2 silver | Infirmary's hire mark, Ordain, Ordain | `Ordination (DV 1 + 1 (Infirmary)) — Ordain, Ordain (2/2) · 2 wheat short: press silver to pay it with the Bank` | grey |
| the same | then the Wagon Yard's bolt | `… · 1 wheat short: press silver to pay it with the Bank` | grey |
| the same | then silver on the player's board | `… · costs 1 wheat, 1 silver (Bank)` | lit; leaves no wheat, 1 silver |
| Bank held, Infirmary at a wheat fee, 1 wheat and 3 silver | Infirmary's hire mark, Ordain, Ordain, silver, silver | `… · costs 2 silver (Bank)` | lit; leaves no wheat, 1 silver |
| Bank in the market at a wheat fee, 1 wheat and 2 silver | Bank's hire mark, the sow again, Ordain | `Ordination (DV 2) — Ordain (1/2) · 1 wheat short: press silver to pay it with the Bank` | grey, then lit on silver; leaves no wheat, 1 silver |
| Bank held, no wheat, 2 silver | Ordain, silver | `Ordination (DV 2) — Ordain (1/2) · costs 1 silver (Bank)` | lit |
| Bank held, 1 wheat and 2 silver | Ordain | `Ordination (DV 2) — Ordain (1/2)` | lit, and silver is boxed; Confirm leaves the silver alone |
| Mill and Bank, 2 wheat | Ordain, Ordain, Mission, silver | `… Ordain, Ordain, Mission (3/3) · costs no wheat (2 waived, Mill), 1 silver (Bank)` | grey at `(3/3)` until silver is pressed |
| Chapel, no stone, a minority tile, 2 silver | Construct, Chapel | `Construct Building (DV 1) — Chapel (cost: 1 stone) · costs 1 silver · 1 stone short: press silver to pay it with the Bank` | grey, then `· costs 2 silver (1 tile, 1 Bank)` |

**And the count is out of more than it was.** It has always been out of the longest turn still
on offer, and the Bank's turns are on offer now where they used to be ruled out until the bolt
was pressed. So a seat with one wheat, a Bank and silver reads `Ordain (1/2)` where it read
`(1/1)`, and the Mill-and-Bank seat reads `(2/3)` where it read `(2/2)`: the second number
counts the steps silver would pay for. Sixteen sequences with no Bank press in them were
pressed before and after; those two lines are the only thing that moved.

**The two sentences are geometry's and are yours to reword**: `bankShort`, "· %s %s short: press
silver to pay it with the Bank", and `paidOnCounters`, the holder's card.

**What step 3 did not do.** A hire's FEE in the Bank's silver was step 4, below. And the Wagon
Yard's free hire is still its own bolt, pressed in any order -- which is the old list's item and
not the Bank's.

**A position for it.** "A Wagon Yard, an Infirmary and a Bank" is on the board server's list --
`positions/wagon_yard_infirmary_and_bank_on_a_full_board.json` -- so the three-building turn can
be pressed rather than described.

**4. The hire fee. DONE.** Rows 7 and 8, and the card of a hire nobody paid for.

- **The hire mark lights where the Bank's silver would pay (row 7).** The engine's row still says
  what it said -- `usable` false, `insufficient_resource` -- because the Merchant's resource is
  not in the seat. Beside it the payload now publishes `hire_payable_with`: what
  `hire_payment_resources` says may settle the fee, each held against the seat's stock, which
  that function does not look at. The page lights the mark by `canBeHad`, which is `usable` or a
  fee that can be paid in something.
- **The card names what is paid (row 8).** `hireFeeOf`: the press on the counters; then, for a
  hire taken, what every turn still standing says; then, before it is taken, the one way the
  seat could pay. Where none settles it the Merchant's resource stands as before.
- **And a hire the Wagon Yard took reads as one.** The turns still standing name the building the
  Wagon Yard freed, so the same reading says "no fee" there.

| Position | Presses | The card |
| --- | --- | --- |
| Bank held, Guild on the market, no wheat and 2 silver | open the Guild | `Hire: 1 silver to the bank (Bank)`, the mark lit; pressed, a silver leaves and the Merchant moves |
| Bank held, Well on the market, a minority tile, no wheat and 2 silver | Well's hire mark, Produce Wheat | `In use this turn — 1 silver to the bank (Bank)`; Confirm leaves 2 wheat and no silver |
| Bank held, Infirmary on the market, 2 wheat and 2 silver | Infirmary's hire mark | `In use this turn — 1 wheat to the bank`, wheat and silver boxed |
| the same | then silver | `In use this turn — 1 silver to the bank (Bank)` |
| Wagon Yard and Bank held, Infirmary on the market | Infirmary's hire mark, then the Wagon Yard's bolt | `In use this turn — 1 wheat to the bank`, then `In use this turn — no fee (Wagon Yard)` |
| no Bank, or a Bank and no silver | open the Guild | `Hire: 1 wheat to the bank`, the mark grey, as before |

**The two sentences are geometry's**: `feeBy`, "%s (%s)", and `feeFree`, "no fee (%s)". The
names in them are the catalogue's.

**WHAT THE STATUS LINE DOES NOT SAY, AND DID NOT BEFORE.** Its cost clause is the DUTY's cost.
A hire's fee is on the card of the building hired and nowhere on the line -- so the Well above
reads `Produce Wheat (DV 1) — 2 wheat (+1 Well) · costs 1 silver` over a turn that spends two,
one for the tile and one for the fee. That is true of every hire, whatever it is paid in, and
is the question "What the status line carries" in section 12 leaves open.

**FOUND ON THE WAY, AND NOT FIXED: THE SAME GREY MARK UNDER A WAGON YARD.** A seat with a Wagon
Yard and none of the Merchant's resource is offered the free hire by the engine and cannot take
it on the board: the row says `usable` false for the same reason, and nothing publishes that
the hire could be had for nothing. It is one more field beside `hire_payable_with`, and it
belongs with the Wagon Yard's own bolt in item 6, because lighting the mark alone leaves a
press that reaches nothing until the bolt is pressed too.

**AND `hire_payment_resources` ANSWERS FOR THE POSITION, NOT FOR THE PURSE OR THE TURN.** It
says "silver" for a seat with a Bank and no silver, and it goes on pricing a building the turn
has already hired or used -- 96 rows over the committed positions and one step on from each.
The board's payload holds each answer against the stock and against the row's own refusal; the
play view reads the function directly.

**5. The hire window before the sow. DONE.** Not the Bank's, and found on the way. On a served
board `hireMoment` answered nothing until the sow was finished: a walk arrives with the position
and stands on its first question, so `sowDone()` is false before anybody has lifted anything, and
the first of the three moments never opened. The Guild lit after the sow; the Dormitory, the
Inquisition, the Kogge and the Cloisters, whose only window is the first, could not be hired at
all. The guard on the three moments passed throughout because its harness holds no walk. Now
`S.lifted` is what says the sow has begun, a hand in the air is no moment whoever lifted it, and
a second guard loads a walk.

**THE KOGGE AND THE CLOISTERS ARE HIRED ON THEIR CARDS, LIKE EVERY OTHER BUILDING** -- the
designer's ruling of 27 December 2026, against a sentence of mine that said they are hired by
walking. Four things stood between the ruling and the board, and each was pressed:

- **The mark was grey over every turn that walks them.** It asked whether some turn names the
  building in `hire`, and a turn names there only the building taken for the action. A route
  building is in what the turn pays for, or -- taken for no fee -- in the Wagon Yard's answer.
  `turnHires` reads those two and not `hire` at all: a building a turn names is always paid for
  or freed as well, 489 offers of 489 over the corpora and the positions, and a guard in the
  engine's lane holds it.
- **One hire per turn was all the board could hold.** `S.hire` is the action's; `S.carriers`
  holds the route buildings beside it, so a Cloisters walked by and an Infirmary used is one turn
  with two fees. Each narrows its own way: the Infirmary against `hire` as before, the Cloisters
  by `turnHires`.
- **A Kogge hired and not walked by is put down**, by the rule a Well is under Produce Stone and
  in the same words on the note line. The price answered for it goes with it, and the payments
  are held against the turns left once the hires have settled -- read before, a Kogge going down
  took the Infirmary's answered price with it.
- **Without a Kogge, a Kogge's spokes are not lit.** The tree lights every tile some turn walks;
  an acolyte could be put down the far spoke by a seat with no Kogge and the board arrived at
  Action with no tile open and nothing to say. `sowLit` lights a step where some turn under it is
  one the seat could be walking, and the press and the forced step read the same list.

**AND WHAT WAS PRESSED ABOUT THE BUILDINGS ENDS WITH THE TURN, WHICH IT DID NOT.** Found on the
way and fixed here, because a hire pressed before the sow would have carried it further: only
Redo turn cleared a hire, the resource its fee was answered in and an ability taken, so the next
seat opened its turn with the last seat's Infirmary reading `In use this turn` and five turns
narrowed to one. A turn that ends forgets them; a committed step -- a Guild hired, a Dormitory's
acolyte brought home -- keeps them and repaints the rows that came back, which is what a Kogge
pressed before a Guild needed in order to still be a Kogge.

**AND A PRICE ANSWERED LAST LIGHTS THE CONFIRM.** Also found on the way, and on main for every
hire whose fee is a question: answer it after the action is chosen and the line read `Confirm`
over a mark that stayed grey and took no press. The press drew its two panels and did not sweep
the marks. A Kogge hired, a Tithe chosen and the fee then answered in silver could not be sent.

**PRESSED, AND NOT BUILT HERE.** All three are closed -- see 8 below.

- **The board takes the Cloisters' extra step for the player**, owned or hired. *Ruled to be
  the design, 30 December 2026: the Cloisters always sows one tile further.* What was wrong
  was the other half -- that the plain sow's own turns could not then be reached.
- **And the question that follows offers a confirm that answers nothing.** The line read `Pick
  up one of your Acolytes -- or confirm, the sow is complete`, and confirming left a figure too
  many on the board. *The confirm is gone.*
- **After the action is confirmed the board believes it is before the sow**, so a card whose
  window is the first shows a lit hire mark at `Confirm End of Turn`. *Pressed again on
  30 December 2026 and not reproduced:* the Guild's mark is lit there, which is its rule, and
  the Cloisters' and the Infirmary's are grey. A hire is a step now and the engine offers none
  of those once the action is taken.
- **A Kogge's spoke the Wagon Yard would free stayed lit without the Kogge pressed**, because the
  walk's rule asked what the turn pays for. Closed in 6a below.
- **A hire is put down when another action is chosen, and not when a Tithe is.** An Infirmary
  pressed and then the tile's Tithe leaves nothing on offer and `Something in this turn is still
  to be chosen`; Redo turn is the way out. On main. A route building is not caught by it: it goes
  down when the sow ends.

**5b. A hire's fee comes off the counters when it is settled. DONE.** The designer's ruling is
that a hire is paid for when it is taken, and a building pressed on its card is carried by the
turn and sent at the confirm -- so the card read `In use this turn -- 1 wheat to the bank` beside
a wheat counter that had not lost one, while a Guild, sent when it is taken, moved its counter at
once. The fee is now taken off what is SHOWN the moment the card says what it is, in the
player's own counters and in the table of seats, and a fee paid to another seat is shown in
their hand. It is read off the card's own line (`hireFeeOf`), so a price still being asked has
taken nothing until it is answered and a hire the Wagon Yard took for nothing takes nothing.
Nothing is spent by it: Redo turn puts the count back, and a turn that is sent arrives with the
fee taken and nothing left pressed to take it twice.

**PRESSED ON THE WAY, AND THE ENGINE'S.** A route building pressed before a Guild is paid for in
whatever the Merchant names AFTER the Guild has moved it: Kogge pressed at `1 wheat`, Guild
hired, and the Kogge's line and the counters change to `1 silver`. A hire carried by the turn
is paid when the turn is sent and not when it is pressed; paying it at the press would mean the
engine taking it as a step of its own, as it takes the Guild. Not built, and not on any list yet.

**6a. The Wagon Yard's free hire is taken with its bolt. DONE for a hire the turn carries.** The
designer's rule, 29 December 2026: the free hire is the Wagon Yard's own effect, taken by
pressing its bolt; no bolt pressed is no free hire and the hire is paid for; and a building that
is not hired is not used -- "if Kogge is not hired, players can obviously not utilize Kogge".

What the board did before, pressed on main in a sandbox copy:

| Position | Pressed | What happened |
| --- | --- | --- |
| Wagon Yard held, Infirmary on the market, the Merchant naming stone and none in hand | the Infirmary's hire mark | grey. The engine offers the hire for nothing and no press reaches it |
| the same | the Wagon Yard's bolt first | lit, and pressing it leaves no turn on offer |
| the same, the Merchant naming no resource | either | the same two |
| Wagon Yard held, Kogge on the market | nothing; walk the Kogge's route | the turn is sent with the Kogge hired free and the Wagon Yard spent |
| the same | the Kogge's hire mark, then the bolt | the counters are right and the card still reads `Hire: 1 wheat to the bank` |

And now:

| Position | Pressed | The card | The turn |
| --- | --- | --- | --- |
| Infirmary the seat cannot pay for | nothing | `Hire: 1 stone to the bank · or press the Wagon Yard's bolt to hire for nothing`, mark grey | the plain turn |
| the same | the Wagon Yard's bolt | `Hire: no fee (Wagon Yard)`, mark lit | |
| the same | then the Infirmary's hire mark | `In use this turn -- no fee (Wagon Yard)` | Ordain three times with nothing paid for the hire |
| the Merchant naming no resource | nothing | `The Merchant names no hire resource · or press the Wagon Yard's bolt to hire for nothing` | |
| Kogge on the market | nothing | `Hire: 1 wheat to the bank` | the Kogge's spokes are closed; a plain sow |
| the same | the bolt, the Kogge's hire mark, its route | `In use this turn -- no fee (Wagon Yard)` | the Kogge free, the wheat kept |
| the same | the Kogge's hire mark and no bolt | `In use this turn -- 1 wheat to the bank` | the Kogge paid for, the Wagon Yard unspent |
| the same | the bolt, and then a plain sow | | the note line says `Wagon Yard is not used: no turn still on offer can use it`, and the plain turn is sent |

How it is built, and what is whose:

- **Which card would take a hire for nothing is the engine's.** `hire_freed_by` in
  `pilgrim/rules/transition.py` asks the enumeration's own question
  (`_activation_is_free_with_wagon_yard`), and the row carries the answer as `hire_free_with`
  beside `hire_payable_with` -- on a row that can be hired or is refused on price, and on no
  other, because the engine's answer is about the position and a building already in use for the
  turn is the row's to know. `tests/test_the_wagon_yards_free_hire_on_the_row.py` holds the row
  against what the engine offers.
- **The page keeps the press and nothing else.** `freedNow(b)` is "the row names a card and that
  card's bolt is pressed"; `canBeHad` counts it; `hireFeeOf` reads it as no fee, after what the
  turns left say and before the price.
- **A hire still on offer is not "in use".** With the bolt pressed and one building it could
  free, every turn left hires that building, and the card said `In use this turn` over a lit
  hire mark. The line is an offer until the mark is pressed.
- **A route building freed is hired on its card like one paid for.** The walk's rule asked what
  a turn PAYS for, and a hire taken for nothing is in no payment; it asks `turnHires` now.
- **A bolt the turn has walked away from is put down and said**, by the hire's own rule
  (`putTheAbilitiesDown`, inside `reconcileHire` and ahead of the hires). After a committed step
  it goes without a word (`carryAbilities`), because there it was spent and not left behind.

**6b: the Guild and the Dormitory. DONE in 7b below.** Their hire is a step sent when it is
pressed, and the engine offers the free step beside the paid one. Pressed on main and unchanged
by 6a: with nothing in hand the Guild's hire mark AND the Wagon Yard's bolt are both grey, so
the free step cannot be taken at all; with wheat in hand the Guild's mark takes the FREE step
and spends the Wagon Yard unasked. By the rule above the first is bolt-then-mark and the second
is the paid step unless the bolt is pressed.

**AND ONE DEAD END 6a LEFT, closed in 7b: the bolt no longer narrows the turns.** The bolt pressed, and then an action chosen
that needs no hire while the building the bolt would free is still on offer: the line reads
`Something in this turn is still to be chosen` and Redo turn is the way out. The bolt is kept
because a turn can still use it; what is missing is the board saying that the hire is the thing
still to be chosen.

**6c. Unchanged from the old list.** The Brewery, the only conversion whose arithmetic the Bank
changes -- **built 31 December 2026, entry 11**; the three even conversions, right by
construction and not by a rule; Give Alms under a Mill, five offers wide; and piety, which
waits on the map.

**7. A hire is paid when it is pressed. Ruled 28 and 29 December 2026; 7a, 7b and 7c DONE.** The
designer's words: "you must pay for hire immediately, no delayed payment possible." Twelve
buildings already are -- the Guild, the Pulpit, the four conversions, the three relocations, and
the Bank, the Scriptorium and the Customs House are committed steps, sent and paid when taken.
Nine are not: the Kogge and the Cloisters, and the Well, the Quarry, the Mint, the Chapel, the
Infirmary, the Chapter House and the Mill. Their hire is a field of the whole turn, so the fee
leaves the hand at the confirm. 5b made the counters SHOW it at the press; the engine still
takes it later, at whatever the Merchant names by then -- which is the fault under "PRESSED ON
THE WAY" above.

Three things change for a player, each put to the designer and accepted on 29 December 2026:

- **The price is the one the Merchant names when the hire is pressed.** Merchant on wheat: a
  Kogge pressed costs 1 wheat, then and there. A Guild taken afterwards moves him to silver, and
  what is hired after that costs silver. The Kogge's fee does not change behind it.
- **A hire is not un-pressed on its own.** The mark is a decision and not a toggle; Redo turn
  takes the whole turn back, hires and their fees with it, as it does for the Guild today.
- **A building may be paid for and then not used, and the fee is spent.** "This is ok, we can
  later add a status text about this."

**THIS OVERTURNS TWO WRITTEN PRINCIPLES, KNOWINGLY.** `docs/architecture/design_principles.md`
says "Nothing is spent until the answer is complete" and "Buy a thing where it is consumed", and
`docs/architecture/route_hire_design.md` records the Kogge being moved OFF a committed step for
exactly the third point above. Those were written for the play view, which still plays that way.
Both documents now carry the ruling and its date at their head.

**7a. A committed step keeps the sow. DONE.** The part of 7 that is the board's alone, and a
fault on main whatever is decided about the nine. A step is sent when it is taken and the sow is
not sent until the confirm, so the position a Guild's hire handed back was one in which nobody
had moved: the board redrew from it, the acolytes went home, and the line went on naming the
action the player had chosen with no press that confirmed it. Pressed on main in a sandbox copy:

| Pressed | On main | Now |
| --- | --- | --- |
| sow to Ordination, then the Guild's hire mark | `Pick up your Acolytes`, both figures back where they began | `Select a Duty Action where your Acolytes stand`, both where they were sown |
| sow, Ordain, then the Guild's hire mark | `Ordination -- Ordain (1/1)` over an unsown board, Confirm grey | `Ordination (DV 2) -- Ordain (1/1)`, Confirm lit, and the turn is sent |
| the Guild's hire mark, then the sow | unchanged | unchanged |

How it is built: every step of a walk goes through `sowStep`, which writes the tile down
(`SOWN`). A position that arrives after a committed step is walked again from that list by
`keepTheSow`, each step asked of the NEW tree the way the press was, and the walk is put down
where the player had put it down. A tree that refuses a step is a sow the engine no longer
offers: the board stands where the position does and the note line says `The sow was put back:
this position no longer offers it`. The readings are asked afresh, which is what gives the line
its duty value back.

**7b. The nine are steps. DONE, engine and board together.**

In the engine:

- **Each of the nine is offered as a step of its own to a reader that asks**:
  `turn_steps(state, config, hires_for_the_turn=True)`. One step for each way of settling the
  fee -- the Merchant's resource, the Bank's silver, the hire the Wagon Yard settles -- from
  `_hire_payment_states`, the one place that knows them. Taken, it pays, records the hire and
  writes the building into `used_buildings`, exactly as a modifier's hire always has.
- **A building hired in a step is in hand until the action is resolved.** One seam,
  `_source_this_turn`, through which every lookup in the transition goes: it answers what is
  answered of a building the seat holds. So nothing is written per duty or per building, and
  the turns after the step are spelled exactly as an owner's are. Held as one comparison in
  `tests/test_a_hire_is_a_step_of_its_own.py`: for all nine, the hirer's turns are the owner's
  with the same stock, each leaving the same stock behind, less giving the building away.
- **A reader of whole turns is not offered them twice.** A search, the play view and every
  audit read `turn_steps(state, config)` as before and take the hire as a field of the full
  turn, which the engine still spells and still accepts. The asking is the board's door alone:
  the two places `pilgrim/io/transcript.py` reads a position's steps.
- **A row says "in effect" of one.** `HIRED_FOR_THE_TURN_BUILDING_IDS` in
  `pilgrim/rules/buildings.py`; "already used" would tell a player the Infirmary they have just
  paid for is spent.

On the board:

- **A turn that hires as it goes is not loaded** (`hiresAsItGoes`, where the offers are read).
  It is the one hire left that would be paid at the confirm.
- **The hire mark is lit by a step and sends it**, with the fee asked on the counters where it
  can be met more than one way -- the Guild's gesture, now every card's. The counters are the
  engine's own after it; nothing is shown ahead of being taken.
- **The Wagon Yard's bolt is a switch, and that closes 6b.** The free step stands only under
  the bolt and the paid ones only without it (`standsUnderTheBolt`), for a card taken on its
  mark and for a conversion alike. The bolt is lit where a hire can be had for nothing now or
  later in the turn, goes back when pressed again, and says nothing about the turn. The Guild
  and the Dormitory with nothing in hand are bolt, then mark; a Guild with wheat in hand is
  paid for unless the bolt is pressed.
- **A fee still being asked goes down with the card's moment.** Where a fee can be met more
  than one way the mark opens a question on the counters and the answer is what sends the step;
  left open, it could be answered after the moment had gone -- a Kogge hired with the acolytes
  in the air. It is no longer asked then, and the note line says `Kogge is not hired: its fee
  was not answered while it could be hired`.
- **The line's duty value is read off the longest ordination on offer**, which is the one that
  uses an Infirmary in hand. An owner's line had always read `Ordination (DV 2)` over a count of
  three; a hire used to hide it.

Pressed on the page built from this, on a sandbox copy of the board server:

| Pressed | The card, then the counters |
| --- | --- |
| sow to Ordination, the Infirmary's hire mark | `In effect for the rest of this turn`; wheat 4 to 3 at the press, and `Ordination (DV 2 + 1 (Infirmary))` |
| the same, then the tile's Tithe | the turn is sent; the wheat stays at 3 |
| the same, then Redo turn | the wheat is back at 4 and the acolytes where they began |
| the Kogge's hire mark, then the Guild's | wheat 3 to 2 to 1: the Kogge's fee does not move |
| the Guild's hire mark, then the Kogge's card | `Hire: 1 silver to the bank`, and silver is what it takes |
| Wagon Yard held, Guild on the market, nothing in hand | hint, bolt, `Hire: no fee (Wagon Yard)`, mark; both cards `Used this turn` |
| Wagon Yard held, Guild on the market, wheat in hand, no bolt | wheat 3 to 2, and the Wagon Yard unspent |
| Chapter House and Infirmary before the Allocation tile | both hired, `Allocation (DV 2 + 1 (Infirmary))` |

**7c. The hire a turn carried is out of the page. DONE, 30 December 2026. Nothing a player sees
changes.** After 7b no press reached the machinery of a hire carried by the turn, and it
answered only for turns the board no longer loads. It is gone:

- **The press that SAID a hire, and its paint.** `takeHireOf`, the `HIRED` record of what a
  press had painted over, and the carrying, clearing and putting down of it across a step, a
  Redo turn and a turn's end. What is left of the last is `forgetBuildingPresses`: the bolt
  pressed for a hire still to come, and the silver moved onto the Bank.
- **A hire every turn left makes.** `hireIsImplied`, `hireFeeOnOffer`, and the card line `In use
  this turn -- ...` with them. A card that has been hired is a row the engine describes; before
  that the line prices it by the bolt or by the one way the seat could pay, as it did.
- **The fee asked of the turns and kept by the turn.** `hirePaymentAsk`, `payForHire`, and the
  half of `hirePayAsk` that read them. The counters ask a hire's price when its mark is pressed
  and the answer sends the step; there is nowhere left to write one down.
- **The fee shown ahead of being taken (5b).** It was built for a hire paid at the confirm, and
  is taken out by the text that put it in. The counters are the engine's numbers again, and a
  hire moves them because it has been paid.
- **Three rows of the turn's table**, and `turnHires` and the rest that read for them: which
  building a turn hires, what pays for it, and the hire a Wagon Yard takes for nothing. A turn
  that says any of the three is refused where the offers are read, so each row matched every
  turn there was. `tests/test_board_narrowing.py` names the three as answered at the door and
  drives the door for each on its own.
- **The walk's question about what carries it**, `sowCarrierHeld`, and geometry's list of the
  two route buildings with it. It refused a Kogge or a Cloisters hired as the acolytes walked;
  no such turn is loaded. That it could not fail is measured and pinned, not argued:
  `test_a_turn_the_board_holds_walks_only_with_a_building_the_seat_has_in_hand`, over both
  corpora -- 3,236 route buildings walked by turns the board holds, every one already in the
  seat's hand, and 2,191 that would be taken from the market or another seat, every one
  refused. The sow's END still asks who holds the Cloisters, and its guards stand.
- **The `sent` line** the board writes beside each decision no longer says a hire or a
  payment. `tools/read_recordings.py` is untouched and still reads recordings that do.

**The guards, each on purpose.** Twenty-four came out with what they guarded -- three for the
fee shown ahead, ten for a hire pressed and carried, four for its price, two for the implied
hire, four for which turns hire what and what carries a sow, and the narrowing lane's corpus
pin on what a silence about the hire means. The others that touched it were kept and say what
is true now: the Cloisters' sow and the lit steps of a Kogge's are driven as one tree and the board a seat with
the building holds beside the board a seat without it holds; an ability left behind is driven
through the hires still to come and no longer through turns; the price on the counters is
driven from the mark's press. One is new, above. Two guards pin spellings that no longer
exist in the page only as things that must not come back.

**AND A POSITION, ASKED FOR.** `Open a position` -> `A Bank spent on a hire's fee`:
`positions/bank_spent_on_a_fee_on_a_full_board.json`. The seat owns a Bank and holds three
silver and no wheat; an Infirmary is on the market for one wheat. Pressed: the card reads
`Hire: 1 silver to the bank (Bank)`, its mark takes silver 3 to 2, and then `Ordain is not
something this turn can do` -- the Bank's one use went on the fee, and only the Tithe is left.
Left alone, the same seat ordains once: `Ordination (DV 1) -- Ordain (1/1) · costs 1 silver
(Bank)`. `tests/test_board_server.py` holds the position to both halves.

**AND WHAT THIS DOES NOT DO.** The whole turn that hires as it goes is still the engine's, for a
search and for the recordings; taking it out of `legal_actions` is a change to every corpus
figure in the tree and is not proposed here. A status text for a building paid for and not used
is the designer's to word.

**8. The Cloisters is one rule. DONE, 30 December 2026.** The designer's words: "with cloister
players sow the N acolytes + 1 and then choose and pick up one acolyte of the ones sown. A
player owning cloister would just pick up the acolyte from the latest placement (i.e., thereby
removing the extra +1)." And, asked whether a confirm is needed anywhere in it: no -- a sow
without the Cloisters has none, and Redo turn is the way back.

Three things were pressed on main and each was wrong:

- **Two ways for one building to work.** Where the extra figure had one place to go the board
  put it down unasked; where it had two it stopped and said `Use Cloisters, or confirm the sow`,
  and the confirm ended the sow as a plain one.
- **A confirm with a figure too many standing.** The pick-up read `-- or confirm, the sow is
  complete` beside a lit confirm, which went on to the action with N+1 figures on the board and
  left which one came off to the duty then chosen.
- **The last figure picked up was not a plain turn.** One acolyte on Construct, an owned
  Cloisters: pick the figure on Ordination back up, stand on Give Alms, press it -- `Alms is
  not something this turn can do`. The engine spells that press as a Cloisters turn of its own
  and offers fewer of them than the plain sow has.

Now:

1. **With the Cloisters in hand the sow goes one tile further.** Put down for the player where
   there is one place; where there are two the line reads `Cloisters — place the extra Acolyte`
   and the player chooses, like any step. No confirm.
2. **`Cloisters — take one Acolyte back from the path`**, with every sown figure lit and the
   confirm grey. The sow is not over, and no hire's moment has come, until one is picked up.
3. **An earlier figure skips its tile. The last one is the plain sow** -- the walk is put down
   where the plain sow ended and the turn sent is the plain one.

**What the last rests on, measured and pinned** in `tests/test_board_narrowing.py`: over both
corpora every Cloisters turn that gives back the tile it just stepped onto has a plain turn
beside it saying the same in every other answer, and wherever a Cloisters walk leaves a plain
sow's end the engine offers some turn that gives the extra tile back -- so the figure can
always be picked up again, and nothing is left out by sending the plain sow for it.

**In the page:** `declinableSkip` and `declineSkip` are gone, and `cloistersHeldNow` with them
-- the sow's end asks what is LIT, not who holds what, which is also right for a Cloisters
held and not usable. `sowWithoutTheExtra` is the one new function. The recorder writes a way
past only onto a relocation, so the confirm in Sowing is a relocation's and nothing else's.

**The turn player** ended a holder's sow with the confirm; it picks the extra figure back up
now, asked of the board which tile that is (`tools/turn_player/driving.py`).

**The two sentences were reworded on 30 December 2026**, and the hand beside them redrawn: see
entry 10 below. They read `Cloisters: put one more down where the sow may continue` and `Pick
up one Acolyte from the sown path` when this was built, and the table below quotes them as
they read now.

**Guards.** Three came out with the confirm they guarded -- the declinable skip, the turn
player's question about a waiting sow, and the Cloisters' sow as it was driven -- and one
stands where they stood, driving the rule end to end with the turn player's own question:
`test_the_cloisters_sows_one_tile_further_and_one_figure_comes_back`.

**Kogge and Cloisters in one sow** work together and are pressed below: the Kogge changes where
the sow may go, the Cloisters adds a figure at its end. **A position, asked for:** `Open a
position` -> `A Kogge and a Cloisters`, `positions/kogge_and_cloisters_on_a_full_board.json` --
both owned, two acolytes in the City.

| Pressed | What the board did |
| --- | --- |
| Cloisters owned, one acolyte on Construct: lift it | figures on Give Alms and Ordination, `Cloisters — take one Acolyte back from the path`, confirm grey |
| ...pick up Give Alms | the acolyte stands on Ordination; Ordain twice is on offer |
| ...pick up Ordination instead | the acolyte stands on Give Alms; `Alms (DV 2) -- spend up to 2 (0/2)` |
| ...press Confirm, or another tile, at the pick-up | nothing |
| Cloisters on the market, not hired | the sow ends itself on Give Alms, as it did |
| ...hired on its card first | wheat 3 to 2 at the press, then as an owner |
| Kogge and Cloisters owned, one in the City: Build Roads | `Cloisters — place the extra Acolyte`, with the City and Construct lit |
| ...Construct, then pick up Build Roads | the acolyte stands on Construct; its Tithe is taken and the turn sent |
| ...the City, then pick up the City | the plain Kogge turn on Build Roads |
| Both owned, two in the City: Build Roads, Construct | a figure on Give Alms as well; pick up Build Roads and Give Alms takes its alms |

**Reported, not changed.** The engine offers a Cloisters turn for a sow that skips nothing --
the building marked used, the board the same as the plain sow's. The board no longer sends
one. Whether the engine should offer it at all is the engine's question.

**9. A closed duty action says why. DONE, 30 December 2026.** Played from `A Bank spent on a
hire's fee`: a seat stood on Allocation with nobody in its Abbey and nobody on a Special
Activity. The line said `Allocation is not something this turn can do`, went on saying it
through the next player's sow, and the Infirmary's hire mark went grey when the tile was
pressed and lit again when another was. The designer: "almost 0 information value", and "very
confusing".

Four things were pressed on main and each was wrong:

- **Only two marks ever greyed.** The picture above went charcoal over any action the engine
  was not offering; the mark under the tile greyed for Ordain and Mission and for nothing else.
  A donation with no building, alms with nothing to give, a building with no stone and a tile
  the seat could not afford all kept a lit mark under a grey picture -- and Mission, the other
  way round, kept a picture in full colour over a grey mark.
- **The sentence was the absence read back.** Three causes had words, written on the page; the
  rest were `%s is not something this turn can do`. Ordination's own three sentences reached
  the line only while one of its two steps was still open.
- **Nothing put the sentence down.** One path cleared it -- a duty action being taken -- so it
  stood through every other press, a hire, a commit and the next seat's turn. Where the seat
  stood was kept the same way: a seat that had sold a wheat at the Brewery was still told it had
  no silver, over two pictures in colour.
- **Pressing Allocation chose it.** A duty with one action is chosen by standing on its tile,
  and that went on being true over an action the engine was not offering. The turn read as past
  its duty action, which is the moment a hire's mark goes grey.

Now, ruled a point at a time:

1. **A mark is grey wherever its picture is, and from the start of the turn where the cause is
   what the seat holds.** Nobody to relocate, no building to give, nothing to give, no stone:
   true wherever the sow ends, so the mark is grey before the sow, as an Ordain out of an empty
   Village always was. What a tile costs is known once the seat stands on it, and greys then.
2. **One voice.** The sentence names what is missing and stops -- no action's name in front, no
   advice behind. `take a Tithe` is not true on Taxation.
3. **It is said when a grey mark or its grey picture is pressed,** and put down by the next
   press anywhere and by a new position. Pressing a mark still only looks.
4. **The safety net stays, and nothing saved reaches it.** `%s is not something this turn can
   do` is kept for a cause nobody has named yet.

| The engine's name | What the player reads |
| --- | --- |
| `nobody_to_relocate` | No Acolyte in your Abbey or on a Special Activity to relocate |
| `village_empty` | No serf in your Village to ordain |
| `abbey_empty` | No Acolyte in your Abbey to send on a Mission |
| `no_wheat` | No wheat to pay for it |
| `wheat_spent` | No wheat left for another step |
| `duty_value_spent` | No duty value left for another step |
| `no_building_to_donate` | No building of your own to donate |
| `no_free_slot` | No free building slot on your board |
| `nothing_in_market` | No building in the market to construct |
| `not_enough_stone` | Not enough stone for any building in the market |
| `nothing_to_give` | No silver or wheat to give |
| `outnumbered_no_silver` | Outnumbered here, and no silver to pay the cost |
| `outnumbered_leaves_too_little` | Outnumbered here, and not enough silver for the cost and the action |

**Two of the thirteen were not put to the designer and are his to reword:**
`duty_value_spent`, which is the other thing a step under way can run out of, and
`outnumbered_leaves_too_little`, for a seat that can pay to stand and then has nothing left --
its one silver was going to be its alms, or the Bank's stand-in for a wheat or a stone. "No
silver or wheat to give" would be untrue of a seat looking at a silver.

**The engine names and the board words.** `duty_action_refusal` in `transition.py` gives the
name and decides nothing: WHETHER an action is open is what the enumeration offers, and the
board draws that. It is asked at no cost for what a seat holds -- `duty_actions` on each seat,
beside the `ordination` steps that were already there -- and at the tile's cost in
`standing_after_sow`, where an ordination also carries a row per count of steps taken, saying
why each further step is closed. On the page `boxClosure` is the one question the mark, the
picture and the sentence all ask, and `GEO.refusals` is the table the names are worded from.

**What holds the two together**, in `tests/test_duty_action_refusals.py`: over every saved
position and every sow the board stands in, an action with a name is not on offer and an action
not on offer has a name -- 2,168 actions and 682 ordination steps, pinned. The second half is
what keeps the safety net off the board. No saved position has a seat that cannot pay to stand,
so the two names a tile's cost gives are held on positions built in that file, each against
the engine's own offers for it.

**With buildings**, pressed on the board. A mark is grey for what the seat holds NOW, and lights
the moment a building changes that:

| Pressed | What the board did |
| --- | --- |
| No wheat, a Bank owned, on Ordination | both steps open from the start: the silver counts |
| No wheat, a Bank on the market | grey; hired on its card, both steps light |
| No wheat, a Grain Store: buy 1 wheat | grey, then both steps light |
| No stone, a Stone Yard: buy 1 stone | Construct Building grey, then lit |
| Outnumbered with no silver, a Brewery: sell 1 wheat | both actions grey, then lit, and the line is the phase's own again |
| No wheat, a Mill, hired or owned | stays grey: the Mill waives what a step costs and not the wheat a seat must hold |

**Reported, not changed.**

- `nameLine` still holds `you have no buildings to donate` and `there is nothing you can put
  up`, for a box chosen with nothing to name. No press reaches either now that a closed box is
  not chosen; they are left where they were and say the same thing in the older voice.
- ~~The Mill-before-Bank ruling under Outstanding below is not built.~~ Ruled again on
  31 December 2026 and closed with nothing to build -- see "The Mill and the Bank at
  Ordination" below. The rows ask `ways_to_pay`, as the enumeration does, and the guard above
  is what would say so if they came apart.
- The card of a building whose hire moment has passed still shows its price over a grey mark
  and does not say why. With Allocation no longer chosen by being looked at, the case it was
  reported from is gone; the card is its own step.

**10. Three things the board showed and did not say. DONE, 30 December 2026.** Asked for
together after a playtest; all three are the board's alone, and the engine is untouched.

**A closed duty's name is grey.** While nobody is choosing between a duty's actions its tile
shows the duty's name in their place -- lettered, or gilded -- and the name stayed in full
colour over actions whose marks would be grey. A seat sowed towards `Allocation` and learned
there was nobody to relocate once the name had turned back into a grey mark. The name is grey
now wherever EVERY action the duty carries is closed to the seat, by the marks' own question
(`boxClosure`) and in the marks' own grey; Taxation and Allocation carry one action, so theirs
is the whole answer. One open action keeps the name lit. **The Tithe beside it is not
touched** -- the tile is not closed, its duty is -- which is what makes a fully grey name
honest. `dutyShut` asks; `markDutyNames` marks the plate `shut`.

**A fee asked on the counters is said on the line.** A hire with more than one way to pay
frames the stocks it may be paid from. The line went on with the phase's instruction over
them and the card went on quoting the Merchant's price, so with a Bank in hand silver lit
beside a price that said wheat. Worded with the designer:

> Infirmary: 1 wheat, or 1 silver with your Bank — press one to pay

The Merchant's wildcard asks the same question with no Bank in it and is said in the same
voice -- `Infirmary: 1 wheat, 1 stone or 1 silver — press one to pay` -- where silver is the
Merchant's own offer and not the Bank's, wildcard and Bank together included. Said under a
press's refusal and over everything else; put down with the question. `hirePayLine`, and three
lines in `geometry.py`: `hirePayAsk`, `hirePayOr`, `hirePayWith`.

**The Cloisters' figure is in the hand, and the hand is not numbered.** The count beside the
sow read `2 left`, `1 left`, `0 left` -- of the seat's own figures -- so with a Cloisters it
said `0 left` beside an instruction to put one more down, and went on saying it while a figure
was taken back. Two rulings the same day: the figures ARE the count, so no number stands
beside them; and the figure the Cloisters adds is an acolyte like the rest. Now:

| The sow | The line | The hand |
| --- | --- | --- |
| lifted, two acolytes and a Cloisters | `Put one down where the sow may continue` | three figures, `in hand` |
| one down | the same | two figures, `in hand` |
| both of the seat's down, two places for the extra | `Cloisters — place the extra Acolyte` | one figure, `in hand` |
| the extra down | `Cloisters — take one Acolyte back from the path` | no hand |

Where the extra figure has one place it is still put down for the player, so the third row is
seen only at a fork. **Every hand says `in hand` and none is numbered** -- the sow's, a card's
lift (the Dormitory's `1 left`) and allocation's, which always did -- and a hand with nobody
in it is not drawn. **A first build drew the extra figure paler, in the Scriptorium's look,
and counted `3 to place`; both were ruled out before it was pushed:** the paler figure is for
one that counts and is never placed, and this one is placed. Whether a figure is still to
come is asked of the walk -- the sow is asking for a step, and some way on through the steps
still lit arrives at a figure being taken back -- so a Cloisters on the market and not hired
adds nobody. `sowExtraToCome`; the caption is `inHand` in `geometry.py`, which was
`allocInHand` while it was allocation's alone.

**Pressed** on the built page: Bank owned with the Infirmary and with the Chapel on the
market; Bank owned and no wheat (one way to pay, so nothing is asked and nothing said); the
wildcard with and without a Bank; a Merchant on stone with a Bank; a Cloisters owned, hired
from the market and left on the market; a Kogge and a Cloisters together; the names lettered
and gilded over a seat with nothing to give and nobody to relocate.

**11. A trade is asked on the counters, and its hire is paid at the press. DONE, 31 December
2026.** Four buildings had a row of buttons on their card -- `Use this building now`, a word
for each direction, `amount: 1`, the fee's resource, `Commit`. Found by going through all
twenty-four cards, owned and on the market, at three moments of a turn: the Brewery, the Grain
Store, Indulgences and the Stone Yard, and no others. They were the last payment not answered
on the player's own stocks, and the last hire whose fee was not paid when it was pressed: the
fee travelled inside the trade.

**Ruled, 30 December 2026.** The Brewery: "the conversion should just be performed when hire
building / bolt icon is pressed as there is no choice involved." The other three, which go
either way and to any amount: the corner opens the trade and the counters answer it. And the
fee: "If you want the fee paid at the press - yes, I want this to be the case."

| The card | The press in its corner | Then |
| --- | --- | --- |
| Brewery, yours | bolt | 1 wheat goes, 2 silver come. Nothing is asked. |
| Brewery, on the market | hire mark | the fee is paid, and the sale follows at once |
| Brewery, with a Bank and wheat | either | `Brewery: 1 wheat, or 1 silver with your Bank, for 2 silver — press one`, the two stocks framed; a press on one sends it |
| Brewery, with a Bank and no wheat | either | 1 silver goes, 2 come: a silver gained, and the Bank's one transaction |
| Grain Store, Stone Yard, Indulgences, yours | bolt | the two stocks it moves are framed: `Grain Store: 1 wheat for 1 silver, either way — press the one you want more of` |
| ...a press on Wheat | | `Grain Store: 1 silver for 1 wheat — Confirm`; again for two; a press on Silver steps back |
| ...Confirm | | the trade is made, and the card reads `Used this turn` |
| the same three, on the market | hire mark | the fee is paid -- on the counters where it can be paid two ways -- and the trade is asked as an owner's is. The card reads `Hired for this turn — free to use` |
| ...and nothing is then traded | | the building stays in hand; its bolt opens the trade again until the turn ends |

Where only one way is open the line names the stock to press: `Grain Store: 1 wheat for 1
silver — press Silver, once for each`. **The wording is five lines in `geometry.py` and yours
to reword:** `tradeEither`, `tradeOneWay`, `tradeMade`, `tradePressOne`, `tradeHired`.

**The Confirm is the trade's while a trade is asked.** The line says the trade and `Confirm`,
so that is what the press does, and with nothing pressed up it is dark -- even where the
turn's own end is waiting. A press anywhere else on the board puts the trade down and gives
the Confirm back; the building is still in hand.

**In the engine.**

- **The hire is a step of its own**, offered to a reader that asks for the hires a turn can
  also spell -- a board -- beside the older step that pays the fee and trades in one, which
  every recording is replayed against and a search still takes. `_legal_trade_building_hire_
  steps`. After it the building is in hand until its trade: `hired_buildings` says hired,
  `used_buildings` says traded, and a trade may be made on either side of the duty action.
- **It is offered where it leaves something to trade and nowhere else**, which is what the
  older step was always offered on. A Brewery paid for with the seat's last wheat is not a
  hire.
- **The Bank pays a sale's goods** -- `_sale_paid_in_the_banks_silver`. Asked of the rate and
  not of a list: silver for the goods and the same silver back is the turn that did not trade,
  spelled a second way, so the three that trade one for one offer nothing and the Brewery,
  which pays two, offers a silver. `bank_replaced_resource` on the step; `:bank:wheat` on its
  id, last, so every id written before it is unchanged.
- **A conversion says what it trades.** `conversion_step_trade` applies the step and reads
  what moved, so the board is told `1 wheat` for `2 silver` and keeps no word for a direction.

**Two faults found on the way, both the Bank spent twice in one turn.**

- *A duty's cost, and then a fee.* The Bank's spending was read off the hire it paid for and
  nothing else. An Ordination's wheat paid in silver leaves the Bank's own event, which was
  not read -- so a Guild's fee could be paid in the Bank's silver after it. Pressed in the
  engine on main. `_the_banks_transaction_is_spent` reads both now.
- *A fee and a sale in one step.* The first build accepted a Brewery step that paid its fee
  and its wheat out of one Bank, because the sale was asked of the state before that step's
  own hire was written into it. Never offered; found by `tests/test_offered_against_
  accepted.py`, which holds what the engine offers against what it accepts.

**Guards.** `tests/test_a_trade_is_hired_and_then_made.py` holds the engine over 1,620 made
hands: what a hire leaves is what an owner would be offered; the hire and the trade reach
what the one step reached; a hire not offered is refused. On the board, the row's guard is
rewritten to hold that it stays gone, and the trade has seven of its own.

**Reported, not changed.**

- `docs/rules/Buildings.md` still describes a conversion as one step taken before the sow.
  The engine has taken them at any point of a turn since they became steps.
- The audit in `tools/audits/offered_against_accepted.py` asks for the steps a reader of
  whole turns is offered, so it does not walk a hire taken as a step of its own -- these four
  or the nine before them. The new guard above does, for these four.

**12. A fee goes to the supply. DONE, 31 December 2026.** A card's terms read `Hire: 1 wheat
to the bank`, which was the engine's name for the payee and harmless until a building was
called the Bank: `Hire: 1 silver to the bank (Bank)` then named two things in four words. The
card says `to the supply` now -- `buildingPayee`, one line. **Every table above this entry
quotes the card as it read when it was pressed**, so `to the bank` in them is the record and
not the board. The game's own log sentence -- "hired Chapel from the market and paid 1 wheat to
the bank" -- is the play view's and is not changed here.

**13. The three that move an acolyte are paid at the press. DONE, 1 January 2027.** The
designer's question: "is there a good reason why these buildings do not follow our new standard
when payment for hire is deduced?" There was not. A Dormitory, an Inquisition and a Library
from a hired source were one step that paid the fee and named the place, so the board could
not pay until a place was pressed, and Cancel in between cost nothing -- the last three hires
on the board that a press of the mark did not pay for.

THE ENGINE OFFERS THE HIRE ALONE, as it does for the four that trade (entry 11), to a reader
that asks for the hires a turn can also spell. `_legal_relocation_building_hire_steps`: one
step for each way of settling the fee that leaves somebody to move, at the end of the turn
the move belongs to. Taken, the building is in hand -- `RELOCATION_BUILDING_IDS`, read off
the hire's own event as a trading building is -- and its moves are a holder's, with no fee.
The step that pays and moves in one is still offered and still accepted, for every recording
and every player written against it; over 2,592 made hands the two steps reach exactly what
the one step reached.

| Pressed | What the board does |
| --- | --- |
| the hire mark, one way to pay | the fee leaves; the card reads `Hired for this turn — free to use`; the question opens |
| the hire mark, two ways to pay | the counters are asked first, as for any hire; the answer pays and the question opens |
| the hire mark, the Wagon Yard's bolt pressed | `Hire: no fee (Wagon Yard)`; nothing leaves; the question opens |
| Cancel | the question closes, the building stays hired and its bolt asks again |
| Redo turn | the fee comes back |
| a hired Dormitory or Inquisition, and then the sow | the bolt greys: paid for and not used, which is allowed |

THE BOARD KEEPS NO LIST OF WHICH CARDS THESE ARE. A hire is taken on its own where the engine
offers it on its own (`takingStepsOn`); that a card will ask where is read off the steps that
pay and move, which are on offer beside the hire (`asksAPlaceOnceHeld`); and when the
position comes back the card is put on screen and asked (`goOnToTheMove`), as a trade is.

**14. The card is laid out again. DONE, 2 January 2027.** Worked out with the designer in
mock-ups at the panel's own 607 × 306 before anything was built. What a card says now:

- **The name**, bold, in the colour that says how the building stands, on the line the round's
  title stands on; the × beside it.
- **The sentence**, at the size the round panel's own sentences are set at (17.5 / 25), above a
  thin rule at the card's foot — on every card, so a picture arriving moves nothing.
- **Marks in the sentence.** A duty ACTION the sentence names wears that action's icon before
  its name; a resource the sentence COUNTS is the number and the resource's icon; a resource it
  only talks about, and a duty TILE ("the Taxation Duty"), stay words. The catalogue keeps
  writing `{wheat}` for a resource and plain words for an action; the generator makes the marks
  where it reads the catalogue (`_marked`) and the page draws them (`drawMarked`).
- **Five sentences reworded in `configs/buildings.json`**, so every reader of the catalogue has
  them: the Mill and the Infirmary name the actions ("Alms, Ordain and Mission") where they
  named tiles; the Infirmary "Gives +1 DV to …" and drops its wheat bracket; the Chapter House
  ends "Maximum 2 per Activity"; the Reliquary says "on Build Shrine"; the Customs House opens
  "When Taxation is activated".
- **The foot.** `Hire cost:` and then the resource's icon alone — the number went because it is
  always one, and "to the supply" went with it; a fee paid to a seat still says "to Player 2".
  Where the card is not for hire the row says how it stands instead, in the words it always
  used. `Build cost:` and then one stone for each one owed.
- **The Wagon Yard says "Cannot be hired"** to every seat but its holder, in grey, and carries
  no hire mark. The engine has said so in `not_hired_at_all` since the rule was made; the page
  did not read it, and the card quoted the Merchant's price in gold over a mark that no moment
  would light. **And the engine's own description was corrected with it.**
  `building_ability_source` described a Wagon Yard on the market, or in another seat's hand, as
  a hire at the Merchant's price -- only the transition knew it was never offered. It answers
  `unavailable` with the reason `not_hired_at_all` and no price now, so the board's row and the
  play view's sentence ("Cannot be hired.") say what the rule says. The page still asks the
  rule and not the row, because every recording written before this holds the old row.
- **The Confession Box's price says "(at end of round)"**, and its card has no hire mark, as
  before: it is hired by answering the round end's question.
- **The press** is the duty plate it always was, on the card's own margins now (22 in, 10 up).
- **A building's picture**, when one is filed — see section 5.

**Every table above this entry quotes the card as it read when it was pressed**, so
`Hire: 1 wheat to the supply` in them is the record and not the board.

**What the line says -- BUILT AS PROPOSED IN STEP 2, AND STILL YOURS TO REWORD.** Silver is an
item of its own in the cost clause, named with what spent it; the stock the duty names comes
first and the coin after. The wording is five entries in `geometry.py` -- `costItem`,
`costSilver`, `costSilverBy`, `costSilverSplit`, `costWaived` -- and changing one is a change to
that table and to the guards that quote it.

| Turn | Before | Now |
| --- | --- | --- |
| Ordain twice, 1 wheat + 1 silver | `Ordain, Ordain (2/2)` | `Ordain, Ordain (2/2) · costs 1 wheat, 1 silver (Bank)` |
| Ordain twice, all in silver | `Ordain, Ordain (2/2)` | `Ordain, Ordain (2/2) · costs 2 silver (Bank)` |
| Mill + Bank, three steps | `· costs no wheat (2 waived, Mill · 1 bought with silver, Bank)` | `· costs no wheat (2 waived, Mill), 1 silver (Bank)` |
| Mill on a minority tile | `· costs 1 silver, no wheat (1 waived, Mill)` | `· costs no wheat (1 waived, Mill), 1 silver` |
| Construct Chapel, the stone paid in silver | `Chapel (cost: 1 stone)` | `Chapel (cost: 1 stone) · costs 1 silver (Bank)` |
| Construct Cloisters, one of its two stone paid in silver | `Cloisters (cost: 2 stones)` | `Cloisters (cost: 2 stones) · costs 1 stone, 1 silver (Bank)` |
| Construct on a minority tile, no stone | `Chapel (cost: 1 stone) · costs 1 silver` | `Chapel (cost: 1 stone) · costs 2 silver (1 tile, 1 Bank)` |

**Step 4's line, built:** a hire fee paid in silver read `In use this turn -- 1 wheat to the
bank` on the card, and reads `In use this turn -- 1 silver to the bank (Bank)`.

**RULED AND CLOSED: THE MILL AND THE BANK AT ORDINATION.** The Mill frees a step for each wheat
held, up to two, and the Bank pays the steps the Mill does not cover. Ruled 31 December 2026,
and it is what the engine does -- see "The Mill and the Bank at Ordination" under Outstanding
below, which also records the ruling of the day before that this one reverses.

**NOT ON THIS LIST, AND DELIBERATELY.** The Confession Box is a rule and not a gap -- the round end
pays for it with no substitution in the path, and it is the only hire fee in the game silver cannot
settle.

### The Mill and the Bank at Ordination: ruled, and nothing to build

**Ruled 31 December 2026. CLOSED: the engine already does it, and nothing is changed.** The
rule, in the three sentences the designer agreed to:

1. **The Mill makes one Ordain free for each wheat the seat holds, up to two.** That wheat
   stays in the seat's hand.
2. **Every other Ordain is an ordinary paid one, at 1 wheat.** Wheat held for the Mill cannot
   also be the wheat that is paid.
3. **The Bank may pay those ordinary Ordains in silver, exactly as it would with no Mill.**
   Silver never counts as wheat held.

So the Bank only ever touches a payment and never the holding, and a Mill can only help: where
a seat holds no wheat the Mill does nothing, and the seat pays what a seat with no Mill pays.

**What it gives**, with four silver in hand, read off `ways_to_pay` in
`pilgrim/rules/payment.py` on 31 December 2026:

| Wheat held | One Ordain | Two Ordains | Three Ordains |
| --- | --- | --- | --- |
| 0 | 1 silver | 2 silver | 3 silver |
| 1 | free | 1 silver | 2 silver |
| 2 | free | free | 1 silver |
| 3 | free | free | 1 wheat, or 1 silver |

In every cell a Mill and a Bank together cost what a Bank alone costs, or less. A Mill alone
ordains once on one wheat, twice on two, and not at all on none.

**THE RULING OF 30 DECEMBER 2026 IS REVERSED, AND THIS IS WHY IT IS KEPT HERE.** The case put to
the designer the day before was a seat with a Mill and a Bank, one wheat and four silver,
ordaining twice. Read strictly, "the Mill is worked out first and leaves nothing to pay, so
the Bank has nothing to do. But you only hold 1 wheat and the Mill needs you to hold 2, so
read strictly you could Ordain only once." The ruling then: "it should work like this". Read
the same way with no wheat, that seat could not Ordain at all where a seat holding only a Bank
ordains for a silver -- and at one wheat the Bank alone ordains twice, for a wheat and a
silver, where the Mill and the Bank together would stop at once. The designer on
31 December 2026: "this should not be the case. At the same time, a requirement of holding
wheat is not the same as spending wheat, which is the utility of the bank, to change a
transaction to silver." Both halves stand in the three sentences above. **The answer of
30 December to whether silver may be HELD in place of wheat is unchanged: "no".**

**IT WAS DESCRIBED BADLY, AND THAT IS WHAT WAS RULED AGAINST.** The engine's order was written
here as "the Bank is applied first -- its silver stands in for the wheat a seat is short of",
which reads as silver being held as wheat. It never was: the silver pays for the Ordains the
Mill does not cover, and the Mill is asked only about wheat that is really in the hand.
`shown_wheat` before `waived_wheat` in `Price` is that order, and
`test_the_bank_is_taken_before_the_mill` in `tests/test_payment_price.py` holds it.

**Give Alms** paid in wheat is priced by the same sum, so the Mill's half of the rule is
already there. The Bank is not offered against it -- entry 6c of the Bank's list above.

### The relocation questions: played 31 December 2026, and the Library's could not be answered

Dormitory, Inquisition and Library ask *where* an acolyte goes. Until December 2026 the board
could not ask it at all -- with eight places on offer nothing narrowed the card's row to one
step, so the confirm never lit -- and then for a few days it answered without asking, sending
the first of the eight. It is asked on the wheel: the places light, one acolyte comes up, the
frame draws it in hand and a press on a place sends that place's step.

**This section used to say "all of that is held by tests and none of it has been played", and
that was the whole of the fault.** Played on a served board on 31 December 2026:

| Card | Held | Hired from the market |
| --- | --- | --- |
| Dormitory | works: the tiles holding the seat's acolytes light, one comes home | works, and the fee left with the step -- at the press of the mark since 1 January 2027 |
| Inquisition | works: one comes up out of the City, the eight tiles light, the tile pressed takes them | works, the same way |
| Library | **the question opened and nothing answered it** | **the hire mark never lit** |

**THE LIBRARY, AND THREE FAULTS UNDER ONE BUILDING.** All three were on the page and none in
the engine, which offered its nine steps throughout.

1. **No tile took the press.** A tile's press reached a card's question only through the
   sow's own, and the sow asks nothing once it has been walked -- so at the end of a turn,
   which is the only moment a Library asks, eight tiles lit and each one was read as a look.
   `pickDuty` hands an open question the press first now, wherever in the turn it is.
2. **The Abbey did not light.** It is the ninth answer and the only one off the wheel: a space
   in the acting seat's own column, lit from the same list the tiles are. The question redrew
   the wheel and never the column, so the line said "a Duty tile or your Abbey" over an Abbey
   that was dark and deaf. The column is drawn again when a question opens, is answered or is
   put down -- `drawTheAbbeysOffer`.
3. **A Library on the market could not be hired.** A taken turn comes back as a new position
   with nothing lifted and no slot chosen, and the hire's moment was read off exactly those:
   the board answered "before the sow" with only the end of the turn left to confirm. The
   Library's one window is the end of a turn. `hireMoment` answers the end of the turn for a
   turn the engine has taken (`LIVE_END`), and there the window IS what the engine offers --
   the published list names three buildings for that moment and the engine offers the four
   that trade as well. This is also the fault recorded under 5 above as "pressed again and not
   reproduced": the marks were grey for want of a step, and the moment was wrong all the same.

**AND THE LINE SAYS SO.** `Confirm End of Turn, or use a building` -- or hire, or either --
where it read `Confirm End of Turn` alone. The four sentences were already written and only a
turn resolved by hand read them.

**WHY THE TESTS PASSED.** The relocation's own guard stubs the wheel's dispatch and says so, and
the Abbey's checked that the lines exist in the page. Four guards run the page now: the tile's
dispatch on a board whose sow is walked, the column drawn at each of the three moments, the
moment and the window at the end of a served turn, and the line.

**A POSITION TO PRESS THEM ON:** `A Dormitory, an Inquisition and a Library` in the board's
list, with a guard on its note.

**AND THE TWO THAT WERE LEFT ARE PLAYED, the same day.** Two cards at once: with an
Inquisition's question open, a held Dormitory's bolt puts the first acolyte back and opens the
second question. And the Pulpit's bolt, which asks no tile: pressed, the Abbey gains an
acolyte and the card reads "Used this turn".

**A HELD BOLT IS SHUT BY THE SOW where its card acts at the start of a turn** -- the
Dormitory's and the Inquisition's, which stayed lit with the acolytes down. See "The bolt is
drawn on four cards" above, where the bolts are counted.

**THE OLD WAY IS STILL IN THE PAGE.** Before a relocation was a step it was a node in a
recorded sow: `relocStep`, `declineReturn`, `WALK.rel`, the `relocation` sentences in
`SOW_ASKS`, and `start_turn_building` / `end_turn_building` on `/sow.json`. A served board
never asks for those -- it reads `/sow.json` bare -- so that path is reached only by the
`RECORDED SOW` button in the left panel, which walks the recordings captured per scenario.
It is not dead and it is not how the game is played; whether it goes is the designer's call.

**THE WORDING IS THE DESIGNER'S.** The Library's sentence was approved as it stood: "One
Acolyte may leave the City for a Duty tile or your Abbey". The Dormitory's read "One Acolyte
may come home -- press the Duty tile they leave", which never said that home is the City;
ruled 31 December 2026, it is the Inquisition's sentence turned round: **"One Acolyte may
return to the City from a Duty tile"**. The recorded sow's own sentence for a return, which
only the `RECORDED SOW` button reaches, still reads "may come home".

### Build Roads is not wired

The duty action is on the wheel and the box lays its first road, but what a road is laid ON does
not exist yet: there is no map. Parked by the designer until the map is.

### The player hires the Cloisters and the Kogge by walking

Not a board item, and recorded here because the board is where the rule lives. **In the UI a hire
is explicit** — a building is taken on its card in one of the turn's three hire moments, and no
cost or bonus is implied during a sow or a duty-action selection. The turn player that mines for
bugs plays by the same rules, and on two cards it does not: the Cloisters and the Kogge are
reached by walking a route that only exists because they are. The audit counts the groups of
turns where the hire cannot be avoided: **cloisters 991 and kogge 638**, with infirmary 190,
bank 21, mill 3 and chapter_house 2 behind them, over 4,342 groups in 320 positions.
`docs/audits/explicit_hire_audit.json` holds the numbers and
`docs/architecture/engine_and_ui_overview.md` the table; closing it would make the recordings the
player mines worth more.

**THE BOARD ITSELF PRESSES BOTH CARDS NOW** -- step 5 of the Bank's list above. This item is the
player that mines, which still walks.

### A free hire the board does not name

**CLOSED, BY THE SENTENCE GOING.** `hire_text` was the wording of the row of step buttons under
a card, and that row was removed with entry 11 of the Bank's list: nothing in the page or the
payloads reads it now. A free hire is said on the card it frees -- "Hire: no fee (Wagon
Yard)" -- once the Wagon Yard's bolt is pressed. What follows is the record.

`hire_text` on a committed step states the hire the POSITION resolves, and a hire the Wagon Yard
settles has a different price from the one the position would charge. The sentence says "for free
with Wagon Yard" now rather than naming a fee that nobody pays — but only where the position
resolves a hire at all. Where it refuses one on price, which is the whole point of a free hire for
a seat holding nothing, `building_ability_source` answers with a refusal and the sentence is
EMPTY: the player is offered a free hire of the Grain Store and told nothing about where it comes
from. Restoring the source for the sentence means the board reconstructing an engine fact, so the
fix belongs on the engine's side of the seam, and it is not done.

### The Confession Box and the end of the round

The card is hired in the round end's own sequence and nothing in a turn reaches it. A rule
agreed earlier in December 2026 would have made that hire free for a Wagon Yard left unspent, and
would have let the Bank's silver pay it on the same once-a-round terms. **Both were reversed on
23 December 2026.** The round end takes the resource the Merchant names, at the ordinary price, and
no building changes that: the Confession Box is the only building hired or used at the end of a
round, and neither the Bank nor the Wagon Yard has any effect there.

**WHAT THE SIMPLER RULE BUYS.** Both abilities belong to a turn, and `turn_progress` is rebuilt at
the turn boundary, so by the time the round end asks, the evidence is gone -- the seats that played
earlier had their records overwritten by the turns that followed, and the last seat's went with its
own boundary. Reaching the Box would have meant a round-scoped per-seat record of what is still
unspent, a fourth moment in both window lists, and a line on the board telling a player mid-turn
that spending the Bank now gives up the Box. None of that is built, and none of it is needed.

**WHAT IT COSTS.** `confession_box_source_for` returns None for a seat that cannot pay, and the
phase skips that seat, so the price is not higher for a seat holding only silver -- it is never
asked. Since the Box is what buys the First Player marker, such a seat is out of the contest for the
marker. That is the trade, and it is deliberate rather than inherited: it is pinned by
`test_a_bank_full_of_silver_does_not_reach_the_round_ends_hire` and
`test_an_unused_wagon_yard_does_not_free_the_round_ends_hire` in
`tests/test_confession_box_start_player.py`, so a later reader finds a decision and not a gap.

### The Reliquary cannot be taken at all

Its `effect_status` is `deferred`, so no turn and no step reaches it, and its card greys in every
window of every game. That is the honest drawing of a deferred effect and it is also a card on the
board that does nothing, which section 13 raises as a question rather than a defect.
