# Buildings on the board — where they go, and how they are chosen

Working notes from deciding how the twelve buildings reach the screen. Nothing below is built
yet; this is the design as it stands after talking it through, written down before any of it is
drawn so that the reasons survive the drawing.

**Rules of this file.** It does not restate what the code already states: constants are named
rather than copied, so a number here is one that is part of an argument rather than part of the
layout. Where a claim is already held by a test, the test is named. Where something is an opinion,
or still open, or was got wrong first, it says so — the wrong turns are kept because two of them
were only found by following them.

---

## 1. What the UI has to carry

Twelve buildings are drawn at setup, four of each level, out of a catalogue of 24 that holds eight at each level. They arrive one at
a time as the rounds pass, so which twelve and when are facts about the game being played rather
than about the board.

A building in the market can be **hired** — one resource, and you have its effect for the turn —
or **built**, with the Construct Building duty action, after which the owner has the effect for
nothing and keeps it. A building somebody else owns can still be hired, and the payment goes to
that player rather than to the bank. A turn may hire more than one.

The hire cost is one resource of the type the Merchant's tile provides, and the Merchant moves, so
the cost changes from round to round. **The board already shows this**: the Merchant's tile lights
on its own tithe resource and nowhere else
(`test_the_merchants_tile_is_lit_on_the_resource_and_nowhere_else`). That has a consequence worth
stating early — the price is a fact about the round, not about the building, so the twelve do not
each need a price on them. You choose in one part of the board while the thing it costs is lit in
another, and neither has to repeat the other.

---

## 2. Where they go, and the two places that were wrong

**Not on the player boards.** A building can be hired from the player who owns it, so putting each
one with its owner scatters the thing you are shopping from across the whole screen. There is a
second reason, which is the stronger one: a building that moves when it is built changes position
at exactly the moment it becomes interesting to everybody else, and a player who has learned where
the Mint sits has to find it again the first time somebody builds it.

**Not in the spare column either**, which was the first proposal here and is wrong. The game's
canvas leaves room beside the board module, and twelve cells would fit it comfortably — but that
room is the player boards', and the two cannot both have it.

**They go in the action row**, the region that holds the two duty action cards. It is the board's
largest reading surface, it is already where the board shows you the detail of whatever you have
selected, and during Beginning of Turn — the phase that asks about buildings — it is showing a
duty action that nobody is choosing. The two views swap in that one box. Everything else on the
board stays put, which matters: the wheel keeps the Merchant's lit resource visible while you are
choosing what to spend it on.

---

## 3. One region, divided by what it shows

The region is one rectangle in geometry and the panes inside it come from the content.

For the cards view the split into two is not arbitrary — it is the duty's own structure, two
actions and a card each, with the second card hidden on a duty that has one. That stays. The
buildings view divides the same box differently: a strip of twelve along the top and the detail of
whichever is selected underneath. A grid of twelve cut in half by the cards' gutter would be a
division in a place where nothing divides.


### How big the pieces are

The action row is six of the ribbon's columns. A slice is 154 and a tile gap is 16, a card is
three slices and two gaps, and the row is two cards and a gap — which is also six slices and five
gaps. Every number below falls out of that, so none of it is a new constant.

**The grid is the arrangement, and it is four columns rather than three.** Three columns of 154
fit a card exactly, which is where this started — but the twelve are four per level, and three
columns split each level across two rows, so the grouping the whole layout rests on stops being
visible. Four columns fit a card too: (494 − 48) / 4 is 111.5, and three rows in 247 with two
gaps is 71.67, which is one row per level. A cell 111 wide still carries the longest name in the
catalogue — Confession Box wants about 98px at the caption's 14px Georgia.

**A row of twelve was drawn and rejected.** Twelve cells and eleven gaps across the row give 69
at the board's own gap of 16, or 80 if the gap drops to 4. Neither carries a name at any size
this board already uses, so the mockup had to set them at 9px, roughly half the caption, and
Indulgences truncated anyway. The detail pane underneath came out 1004 by 147, which is a
letterbox rather than a picture shape. The row is closer to the track this design came from and
that is the whole of what it has going for it.

**The detail pane is the other card, and the picture fills it.** 494 by 247 drawn, the ratio of 2
that `ART_RATIO` states, inlined at 988 by 494 exactly as the fourteen duty cards are — so a
building picture is not a new asset size, it is the size the pipeline already builds. The effect
text sits on a scrim over the bottom of the picture. The descriptions run 44 to 148 characters
with a median of 81, and at the pane's full width that is two lines usually and three at worst,
so the scrim is shallow. **Whoever draws these should keep the subject in the upper two thirds**,
because the bottom of every one of them will be curtained.

The alternative was drawn and put aside: a square 247 picture with a text column of 231 beside
it, which reads a little better — a sentence on ground beats a sentence over artwork, and the
column leaves room for a hire line naming the price and who it pays. It was not taken because it
makes a building picture a new asset shape, where the scrim keeps it a shape this tree already
produces.

**What that weighs, measured rather than guessed.** The built page is 5.33 MB and 4.22 MB of it
is inlined images; the fourteen duty action cards average 103 KB each. Twelve building pictures
at that size add 1.27 MB and twenty-four add 2.53 MB. Which of those two it is depends on
something outside this document: the market is twelve drawn from a catalogue of 24, a page built
without knowing the market has to carry all 24, and a page built from a captured position carries
12. See `what_to_build_next.md` section 3.

**A cell carries no picture.** At 111 by 72 there is room for a category emblem, a name, an owner
mark and an arrival round, and that is all. The emblem is a mark, and the sizes marks are drawn
and inlined at are in the inlining note.

**The height does not change between views.** The wheel sits below the action row with a little
air above it; letting the buildings view borrow that air would make the wheel appear to move when
you swap, which is the one thing a view switch must not do.

A side effect worth taking: once panes come from the content, a duty with one action can use the
whole width instead of leaving the right-hand card empty, which is what happens today for the two
duties that have one action each. That is a separate change and should be made as one.

---

## 4. The strip

**Twelve cells, fixed from the first round to the last, grouped by level**, because level is the
one property a building never changes. This is the duty wheel's own rule applied to buildings: the
tiles never move and everything that changes is said in colour on top of them.

A building that has not arrived is drawn dim and carries the round it arrives in. That number is
the only thing worth knowing about it then, and it stops being worth anything the moment the
building is out — so the cell's content changes rather than the number living there forever.

Once out, the cell shows what the building is. In the market it is plain. Owned, it takes the
owner's seat colour, from the same table the figures and the phase marker read, so the colour
means the same thing everywhere on the board. **That mark is not decoration**: when you hire from
another player the money goes to them, so the colour is telling you what the hire pays for and
who it pays.

There is a fourth state, and it is temporary: a building you have chosen to hire this turn. It
has to be visible, because a turn may hire several and must not pay twice for the same one, and
it clears when the turn does.

**Season End and the round number are not building facts** and should leave this display. They are
calendar facts, and the top of the canvas already answers "where are we in the turn" with the
phase track. Where exactly they go is still open — see section 11.

---

## 5. What kind of building it is

**They are already classified.** `configs/buildings.json` carries a `category` on every one of
the 24 catalogue entries beside its description, level and cost, and
`tests/test_building_tooltips.py` asserts both the set of four and how many fall in each — so
the taxonomy is pinned rather than drifting, and it has been readable somewhere for a while,
since the old play view shows it in a building tooltip.

Duty Bonus nine, Utility six, Movement five, Conversion four.

**Category and level are not independent axes**, which decides how the strip is ordered.
Conversion is entirely level 2. Movement never appears at level 1. Duty Bonus appears at levels
1 and 3 and skips 2 altogether. Only Utility spans all three. So grouping by level — which
section 4 wants anyway, because level is the one property a building never changes — already
half-sorts by category at no cost, and grouping by category instead would fight the
stable-position rule rather than adding to it. The mixing happens in the level 2 row, which
draws its four from a pool of four Conversion, three Movement and one Utility.

**It is a mark and not a colour.** The cell already carries two facts in colour: whether you may
take it, which is the lit-or-charcoal the whole board runs on, and whose it is, which is a seat
colour and is the one thing on the cell that costs money, since it says who the hire pays. A
third colour system on a cell this size has to take room from one of those two, and the one that
would lose is ownership. The board has also been strict that a colour means one thing — gold
means you may choose this, which is why the phase marker was refused it — and four category
colours would be four more claims on a palette kept deliberately thin.

Tinting the artwork has the same problem one layer down. The cards already use colour to say
availability, with hot, cold and ineligible treatments and charcoal for out of reach, so a
category tint would be arguing with the treatment that says whether you can have the thing.

So: a small monochrome emblem per category, in the board's own ink, in a fixed place on every
cell, with the cells inside a level row ordered by category so the four form runs. Four emblems
is a fifth small-icon vocabulary on a board that already has control marks, duty seals and the
three tithe resources, so it is not a new kind of object. And the case for carrying it at all is
the strip's smallness: at that size a cell can show a name and nothing else, a name tells a new
player nothing, and "three Movement buildings are out and two of them are mine" is readable
without selecting anything.

**Two things fell out of the catalogue while it was open.** The descriptions are written with
`{wheat}`, `{silver}` and `{stone}` tokens — eleven of the 24 carry at least one — and those are
the three resources the board already draws, so the detail pane can render an effect with the
real icons inline, from data, with no wording written anywhere new. And Reliquary's
`effect_status` is `deferred` where every other entry is `implemented`, so a market that draws it
holds a building the engine does not yet honour. The board should say so rather than offer a hire
that does nothing, and that is a cell state nobody has designed.

---

## 6. Choosing: selections accumulate, the confirm pays

Press a cell and it joins the set you are hiring. Press it again and it leaves. The confirm pays
for all of them at once.

Click-to-hire was considered and is wrong three times over. It would be the only thing on this
board that spends a resource on a single press with nothing between the press and the payment.
You cannot read what a building does until you have selected it, because the effect appears in the
detail pane, so a press that hired immediately would mean paying before reading. And Redo Phase
exists to take a phase back in one press; with each hire its own commitment it would have to
unwind a sequence instead.

An earlier version of this design had hiring as an action on the Hire mark — select, press Hire,
select, press Hire again — on the grounds that several hires per turn could not go through one
confirm. That was wrong: a set can. Accumulating keeps every commitment on the confirm, which is
the rule the rest of the board runs on, and it lets you see the whole bill before any of it is
paid.

It also gives the phase table's `confirm` sentences a job. They are published and guarded and
displayed nowhere at present; "Confirm" on its own cannot tell hiring two buildings for two Stone
from leaving the phase having hired none.

---

## 7. Which phase is asking

**A building selection means something in the phase that is asking for one**, and nowhere else.
This is the rule the sow already runs on, and it is held for duty actions by
`test_a_duty_action_is_choosable_only_in_the_phase_that_asks_for_one`.

Beginning of Turn asks which to hire. Action Selection asks which to build, but only once
Construct Building is the action being taken — building is a duty action, so the choice of which
building belongs to it. Everywhere else the view is reference: you may look, and nothing you press
there can be committed by anything.

So the strip lights three different sets at three different moments. Hiring lights what you can
afford, including other players' buildings, since that is where the money goes. Building lights
the market only, because you cannot construct something somebody already owns. Otherwise nothing
lights at all.

**The hazard this guards against**, and it is the kind that ships quietly: a player opens the
buildings view during Sowing to look something up, selects one to read its effect, confirms the
sow, and has hired a building. The safe statement is that the confirm of a phase cannot see a
selection the phase did not ask for.

---

## 8. The view switch

`hire` already exists as a mark in the controls column and does nothing — it has been there since
the column was built, with Map, as one of the two marks that are deliberately not the confirm.
Since hiring is accumulation and the confirm does the paying, that mark is free to be the view
switch, which is what its name already points at. It wants renaming in `duty_text.json`, because
"Hire Building" reads as an action and the mark means "show me the buildings".

**No sixth mark is needed.** If one is ever wanted anyway, there is a free slot: the long column
sets the rhythm and produces three lines, and the short column stands on two of them, so the third
line in the second column is empty. Adding a name to the columns and an index to the rows puts a
mark there and moves nothing else. But it is the wrong column — geometry says in as many words
that the split carries the distinction between the turn being played and the turn being taken
back, and a view switch is neither. Growing the first column to four works by construction, since
everything derives from it, at the cost of re-rhythming both columns and moving the confirm, which
is the one mark whose position people learn.

**The view is one piece of state with three inputs**, and they want to live in one function. The
phase sets the default: Beginning of Turn opens on buildings, the other three on the cards. The
mark toggles, and the toggle survives for as long as you stay in that phase. Pressing a duty tile
forces the cards, because a tile press is an unambiguous request to see that duty's actions. A
phase change throws the override away, so you never arrive somewhere looking at the wrong thing
because of something you pressed two phases ago.

**The mark carries no on-state.** What tells you which view you are in is the view, which is a
quarter of the board. Lighting the mark to mean "currently showing" would collide with the one
thing gold means here, which is that you may choose this — the same argument that kept gold off
the phase marker.

---

## 9. An owned building needs no control at all

Using a building you own costs nothing, and its effect is not something you press: it changes what
is possible. **The board already draws this and has for some time.** Kogge and Cloisters are owned
buildings, and the sow offers their routes — a reach is the set of buildings the player holds, and
the recordings carry that set.

What the board cannot do today is say *which* building is making an offer. The sow lights more
tiles and the player is left to know why. The strip is where that becomes legible, and it needs no
new mechanism to do it: the building is on screen, in its owner's colour, while its effect is
widening the sow.

There are special cases here. They are deferred deliberately and should not drive the shape of
any of the above.

---

## 10. What can be built today, and what has to wait

Hiring needs to know what the player holds, because that is what decides which cells light. **This
board has no resource state at all** — the sow is driven by recorded offers and the board has
never had to know what anybody is carrying.

So the first version is the view and not the transaction: the strip, the four states, the detail
pane, the swap, and the phase rule about when a selection means anything. Nothing hireable yet.
That is the same order the placement cue was built in — named, carried, and silent for a while
before it had anything behind it.

Two things it does need from the start. The names and the effect text come from
`configs/buildings.json`, the way every other piece of wording on this board comes from data and
not from the page. And a cell needs to know its building's level and arrival round, which are
facts about the setup and so come from the scenario rather than from geometry.

---

## 11. Still open

**Where the calendar goes.** Round number and Season End leave the buildings display in section 4
and nothing yet says where they land. The phase track is the obvious neighbour, since it already
answers the same question at a smaller scale, but that is a suggestion and not a decision.

**Whether building art exists.** There are building *sounds* in the tree, one per building. Whether
there are pictures decides whether the detail pane has one in it, or is a name and its effect in
text. Not checked.

**What a deferred effect looks like on a cell.** Section 5 found that one catalogue entry is
`deferred`, so a market can hold a building that does nothing yet. Offering it as a hire would
take a resource for no effect; saying nothing would be worse.

**The four category emblems do not exist.** Section 5 asks for one per category and there is no
art for them. The build already draws a placeholder and says so when a cut is missing, so this
is not a blocker, but somebody has to draw four things.

**The special cases around owned buildings**, which section 9 defers.

**Whether the one-action duty takes the full width** once panes come from content, which section 3
raises and does not settle.
