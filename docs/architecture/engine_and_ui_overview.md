# Engine and UI Overview

## What this document is for

This is the bridge between two bodies of code that look like they disagree and do not. The
engine under `pilgrim/` was built to be searched. The board under `ui/board_v2/` was built to be
understood by a person holding wooden acolytes. They represent the same game in shapes that have
almost nothing in common, and nearly every confusion about this repository — including several
of mine, listed at the end — comes from reading one of them with the other's assumptions.

It complements rather than replaces `docs/architecture/overview.md` (layering and the decision
boundary), `search_and_pruning_model.md` (what search does and why it prunes) and
`player_choice_model.md` (the inventory of choices a player actually makes). Where this document
and those disagree, they are the authority on their own subject and this one is stale.

**The join between the two has been rebuilt since most of this document was written.** How it used
to work, what was wrong with it and what it is now are under "How the board narrows: the seam,
before and after". Read that before reading the repository's history, because the old shape is what
most of the comments and test names in the page are written against.

## How the engine represents a game state

A state is an immutable value. `GameState` and `PlayerState` in `pilgrim/model/state.py` are
frozen, slotted dataclasses, as are the pieces they hold: `Resources`, `Workforce` (the mancala
ring and what is committed off it), `TimingState`, `SpecialActivities`, `PlayerBoardSlots`. A
move does not mutate anything; it builds a new state with `dataclasses.replace`. Constructors
refuse impossible values in `__post_init__`, and `pilgrim/rules/validation.py` carries the
cross-cutting invariants — acolyte conservation, non-negative resources, a well-formed mancala, a
coherent merchant and round-end state.

Decisions are generated in bulk rather than asked one at a time. `legal_actions()` returns
whole-turn objects: a `FullTurnAction` carries the origin the acolytes were lifted from, the route
they walked, which duty tile was selected, how it was resolved, and any resolution-specific
choices, all as fields on one value. A turn that uses a route building carries that too, which is
why Cloisters lives on the action as `sow_route_building_id` plus
`sow_route_omitted_location` rather than as a separate step. Building decisions whose timing
changes what comes later — conversions, activations, paid route hires — are the second path,
`turn_steps()` and `apply_turn_step()`, because a later action set has to be generated from the
altered state. The overview document's table is the authority on which belongs where.

This shape exists because it is the shape a search wants. Enumerate the successors of a position,
apply each to get a new immutable value, score it, throw it away. Immutability means a branch can
be abandoned without undo logic; flattening a turn into one action means the branching factor is
paid once per turn instead of once per sub-decision; and pruning can drop whole families of
actions that provably cannot change the outcome. The result is a representation with no notion of
"where the player is in their turn" at all. There is one flag, `resolution_committed`, and
otherwise a turn either has happened or has not.

One recent addition to that model is worth naming because it is two rules and not one. The Alms
track runs 0 to `max_position`, and `configs/alms.json` now also carries `first_place_position`,
the single space above it that the board calls "1st". It holds **one disc** — a capacity, enforced
by `alms_position_ceiling`, which is a question about the whole table and so cannot be answered by
a resolver handed one player's state — and standing on it **settles the season** rather than
winning a comparison, which `_determine_alms_leader` checks before any position is clamped. That
ordering is the whole of it: every comparison in that function runs positions through
`clamp_alms_position`, and the track ends at `max_position`, so a disc on the space above would
otherwise be clamped onto the last row and compared like any other.

That last point is worth stating plainly because the board used to contradict it. **The engine has
no phases.** The four phases the board once drew, and the two it draws now, are a presentation of
three moments in a turn — an acolyte has been lifted, the resolution is committed, the turn is
over — and not a thing the engine tracks.

## Why that shape does not suit a UI

A player does not choose a turn. They pick up a fistful of acolytes, see which tiles light,
put one down, see which tiles light next. The engine can answer "here are the 753 whole turns you
could play from here"; it cannot answer "I have lifted at Allocation and placed one on Ordination,
now what?" without being asked a different question.

It could be made to. The projection the board needs is a filter: take every legal whole turn, keep
the ones whose decisions so far match what the player has done, and report the distinct next
decisions those turns offer. That is a cheap operation and it is exactly what the board uses.

There are two ways to run it, and the board now does both. Running it **in the page** would mean
shipping the engine with it, and the engine needs Python 3.12 while the board is a single HTML
file — so for a position read off disk the filter is run ahead of time and its answers are
recorded. Running it **beside** the page costs nothing of the sort: a small server holds one live
game and answers the same questions over HTTP, and the page filters the engine's actual offers
instead of a recorded tree. The recordings are the lab path and still the only way to look at a
position nobody is playing; a served game is the one being played.

## The filtered path

The projections live in `pilgrim/io/board/` — `sow.py`, `buildings.py`, `seats.py`, `duty.py` and
the refusal they share. Each takes a state and a config and returns the plain dictionary one
region of the board is drawn from: no engine objects, nothing the page has to interpret, nothing
it could have worked out for itself. They were inside the recorder scripts under `ui/board_v2/`
for as long as a command line was the only caller; the scripts are one caller of them now and a
served game is the second, which is the property that lets a file on disk and a live game be
handed the same answer.

`capture_sow` walks the engine's own `legal_actions()` for one position and returns a tree of
nodes, which `ui/board_v2/sow/capture_sow_offers.py` writes to JSON. A node's id **is** the decisions taken to reach it: a stage,
then the origin and each placement joined by `/`, then any omission after a bar. A node's `lit`
list is the distinct next values the matching turns offer, which is a projection of
`legal_actions()` and not a rule — the file's own header says no rule about the board is written
anywhere in it or in the page that reads it. `next` maps each answer to the node it leads to.
Three optional keys carry the ways out the engine itself allows: `skip` (the leaf the smaller sow
would have ended at, which is what makes an optional step declinable), `decline` (a refusal that
ends the turn rather than moving within it) and `when` (which end of the turn a relocation belongs
to).

The recordings are **one reach each**. A whole turn may sow plainly, or with Kogge, or with
Cloisters, or with both, and those reach different tiles; unioning them into one lit set draws a
sow two tiles longer than the acolytes can walk. So the capture keeps only turns whose sow uses
the building the recording is about, counts the turns it left out, and writes that count into the
file. The build then folds every *smaller* reach back in, because holding a building never
obliges you to use it — the Kogge recording must still offer the plain routes, and where the plain
sow is already finished the bigger one's extra step gains a `skip` so it can be declined.

Three other recordings exist and are easy to conflate. `capture_building_state.py` records the
twelve building cards and their ownership, loaded with `--buildings`; `capture_player_state.py`
records every seat's own numbers for the three tables in the column, loaded with `--seats`; the
sow recordings hold the turn tree, chosen in the page's own dropdown. They are separate files,
usually of separate positions, and nothing on screen says so.

A third projection, `pilgrim/io/view.py`'s `view_payload`, is the read-only state the other tools
draw from. It is a view, not a decision source.

### The three tables in the column

The room to the left of the board's module holds the Alms table, the seat table and one player
board, and all three are drawn from `capture_player_state.py`'s recording by exactly the rule
above: the engine decides, the page draws.

In the free column the order from the top is the round panel, the player board, and the seat
table under the board. The board starts on one line at every table; the seat table hangs from the
board's foot (`seatTableTop`) and the board puts it back there every time it is redrawn. The game's
name is no longer drawn on this board; the setup page still draws it.

What crosses that seam is every seat's village and abbey, the three resources, piety, trade
routes, the named slot contents with the engine's own used and free counts, the six
special-activity counts, the alms position, how many alms spaces the seat holds, and
`score_breakdown()`'s categories with its total.

What deliberately does **not** cross is as load-bearing, because a fact gets exactly one home:

* The nine mancala positions are the duty wheel's — eight duties and the City, each drawing four
  seat columns from the wheel's own capture. A copy on a player board would be a second place to
  disagree about where a player's acolytes are standing, and the wheel is the one being looked at.
* Four of the five committed pools — roads, shrines, market ports, pilgrimage sites — are the
  map's, drawn where they were committed. `committed.alms_table` is the exception and belongs to
  the column, because the Alms table is one of these three tables and that count is what stands
  on it.
* `PlayerState.victory_points` is a field no rule increments. A seat table printing it would show
  zero all game and look like a working scoreboard. The Points column is
  `score_breakdown().implemented_total`, published with the engine's own list of the four
  categories not in it yet — a total without that list reads as a score when it is a subtotal.

The ceilings the tables draw boxes around are asked for rather than typed, and the difference
between a rule and a drawing decision is published as such. Two acolytes to a special-activity
space, six slots counted by `used_player_board_slots` so a donated building keeps the one it took,
twelve piety and six alms positions are rules. The abbey and the village have **no ceiling at
all** — `Workforce` refuses a negative count and nothing else — so the recording publishes `null`
for both and the drawing reaches for the wheel's own overflow chip rather than inheriting a
number from whoever drew it first. Which resources the round end caps is measured rather than
listed: the recorder hands `round_end.py`'s own cap function a purse over the cap in every
resource and publishes whichever come back changed, so a later cap on silver would travel on its
own.

Two things about slots are worth stating because the drawing got them wrong first. Constructing
takes a slot and **hiring takes none** — the engine tracks hires in `BuildingHireTurnContext`,
which carries a tuple of ids and no player state at all. And a building that is not in
`state.building_availability` has no row in the stack, so the player board names the ones its own
seat holds. That absence is the whole of what is known about them: the first version of this
called them "starting buildings the market never offered", which is a history the recording does
not carry and which setup contradicts — `generator.py` gives every player `active_buildings: []`,
so nobody starts with a building at all.

### Why this is a filter and not a second implementation

The board holds no rules. Every tile that lights, every question that is asked and every way out
of one is a value read from a recording that the engine produced. The useful test, when reviewing a
change to the page, is: **could this answer come out differently without re-recording?** If yes, a
rule has leaked into the UI and the change is wrong however well it behaves. The page is allowed
to decide how a question looks, in what order two things are drawn, and which of the engine's own
words it shows; it is not allowed to decide what is legal.

Filtering is not parallel logic for the same reason a database index is not a second copy of the
schema. It answers a narrower question with the same authority behind it. The failure mode to
watch for is subtler than a duplicated rule: it is the page *inferring* an answer the recording did
not give. Working out which node to jump to, completing a question with one answer, or assuming
that an empty hand means a finished sow are all the page deciding a rule, even when they happen to
be right.

### What the filtering costs

A recorded lit set means nothing over any position other than the one it was recorded against. Two
consequences follow and both have bitten.

Without a recording loaded, the page has nothing to refuse with. Sowing by hand it will let you
put an acolyte somewhere no legal turn goes, because the only completion a by-hand sow has is an
empty hand.

And the walk is fragile in one specific way: changing the recording in the dropdown calls
`stopRecordedSow()` and silently kills whatever walk was running. The dropdown alone also loads
nothing — the button beside it is what starts a walk. Both of these have been reported as
buildings "not working".

## Steering a live game

A game is a setup and an ordered list of decisions, and everything else is derived.
`pilgrim/io/transcript.py` is that sentence as code: `position_at` replays a transcript to any
index, a save is the transcript itself, a playback is the same projection at another index, and a
line a search chose is a list of the same shape. It records the engine's **input** rather than its
output, which is the distinction worth keeping — `write_replay_log` stores a snapshot and the
events a turn produced, and replaying events re-applies effects and goes stale the moment a rule
changes. Replaying decisions asks the engine again, and so is still right afterwards or fails
loudly where the rule moved underneath it. The ids are re-derived and never trusted: each decision
quotes one, and replay asks what is legal *here* and matches against that, so a transcript cannot
describe a move the engine would not offer.

`tools/board_server/` puts JSON over HTTP in front of one `Session`: standard library only, no
page, no rules and no decision model of its own. `POST /start` begins a game from a player count
and a seed or takes a transcript back; `/state.json`, `/buildings.json`, `/seats.json` and
`/sow.json` are the projections above; `/actions.json` is everything that may be decided here,
each with an id and a token; `POST /decide` takes one; `POST /restart` takes the turn in progress
back; `/transcript.json` is the save. The token is how a stale press is refused — a client reads
the actions, somebody else moves, and the press that arrives was chosen from a board that no
longer exists. `POST /restart` carries no token, and that is not an oversight: a token refuses a
decision *chosen* from a position the game has moved on from, and a restart names no choice.

### What the page does with that

It narrows. Each offered turn arrives as the **answers** a player gives to reach it, so each press
removes the turns it rules out and the confirm lights when one is left. Nothing in the page works
out what is legal: a tile that lights, a resource that may be pressed and a turn that may be sent
are all read off the engine's own list. Measured at the first real turn of a two-player game at
seed 1111: eighty whole turns offered, narrowing to one by the time the sow, the tile and the
duty's own answers have been pressed.

The answers, the one table the board narrows them through, and what that replaced are described
under "How the board narrows" below. Everything in this section predates that work and is still
true of it: the offers, the token, the two decisions a turn is made of and the restart are
unchanged.

Three things about that are worth stating because every one of them has been got wrong here.

**A turn is two decisions.** The engine's `sow` phase is a WHOLE TURN — a `FullTurnAction` carries
the sow, the tile resolved and what the duty does, and the engine stays in `sow` until all of it
arrives as one decision. Afterwards the same seat is still active with exactly one thing on offer,
`EndTurnAction`. So the press that plays a turn and the press that ends it are different presses,
and the board is still standing in whatever phase it was in when it sent the first.

**Starting a turn again means asking the game to take it back.** The restart mark used to
re-read the position, on the reasoning that nothing had been sent — which is true while a turn is
being assembled and false the moment it has been. Between the two decisions a turn is made of, the
whole-turn action is already in the transcript, so the position the board re-read was the one it
was already drawing: the mark could be pressed, was not greyed, and did nothing at all. A
committed building step is the same story one beat earlier, sent when it is taken and left
standing by a re-read.

`Session.turn_began_at` is the answer, and it is read off the engine's own `turn_progress` rather
than off the shape of the list: blank on entry to a turn, collecting the buildings a committed
step used and the events they raised, carrying `resolution_committed` from the moment the
whole-turn action lands, wiped at the end of the turn. So the last position at which it was blank
is where the turn in progress began. It is asked as one comparison against a blank `TurnProgress`
and not as a list of that type's fields — written out as three clauses, each one could be deleted
without any test failing, because the fields move together.

`POST /restart` truncates the transcript to that count and replays it. Undo is truncation, which
is the one place this list is not append-only, and it is a replay rather than a reversal: the
position is a cache of the transcript, so the way back to a shorter transcript is the way to any
transcript. Where nothing of the turn has been sent the count is the length of the list, the
truncation keeps every decision and the press is the re-read it always was — so there is no phase
test on either side and the control behaves the same everywhere. It cannot reach another seat:
everything it drops was decided inside the turn in progress, and a turn belongs to one player.
Before the first turn the progress is blank at every position, so a restart pressed during the
opening takes nothing back rather than reaching into the completed setup sow of a seat that has
already finished one.

**The engine has no phases, so a served board may not move its own.** The phases the board draws
are a presentation of moments in a turn. Over a recording the page may cross between them on its
own, because there it IS the game. Over a served game the engine leaves a phase when a decision
reaches it, so a page that crossed by itself would be drawing a position the engine is not in.
`boardMayMoveThePhase()` is that rule, and it is the whole of it.

### Explanations are pay-per-use

Some things a player needs to be told are not fields on an offer. A duty value is the clearest
case: it follows from strength, strength is a comparison of acolytes made **after** the sow, and
no field of an action carries it.

The tempting place to put it is `legal_actions()`, beside each turn. That is the wrong place, and
the reason is the shape the engine was built for. Enumeration is what a search spends its time in;
hanging a derived number on every offer makes it heavier for the caller that cares least, and a
search never reads it at all. So an explanation is a separate read-only helper, taking one action
and returning data rather than a sentence: `taxation_majority_unlocks_for_action` says which other
tiles unlock a Taxation resource and why, and `duty_value_for_action` returns the strength, duty
value and silver cost one offered turn would settle on. Both share resolution's own code rather
than restating it, and both walk the pre-sowing modifiers the same way — the Wagon Yard, the
Cloisters, the Kogge, the Scriptorium and the Customs House each change either the route or the
comparison that follows it.

`pilgrim/io/board/duty.py` joins the two into the board's dictionary and `/duty.json?decision_id=`
answers for one offered turn, which the page asks once when it has narrowed to a tile and an
action. Nothing derived enters a decision: the transcript records only what was chosen, so two
turns cannot differ by a number the engine worked out.

That reading publishes two numbers and not one, and the second is worth the paragraph. **Four of
the game's resolutions raise their own duty value inside their own branch** — the Infirmary buys
allocation a move and ordination a step, the Road Engineer pays for more road, the Alms House
lets a seat give more away — and `duty_value_for_action` deliberately stops short of all four,
because the reading stops where resolution starts. The base is all that function can honestly
give.

The line above the tiles counts against the raised one, though. **411 allocation offers in the
corpus take more moves than their unraised duty value**, every one of them from an Infirmary the
seat owns or hires, and the line printed the unraised one: "Allocation (DV 1) — move an Acolyte
(2/1)", a board telling a player they have spent two of their one move.

So the projection asks the turn rather than restating the four branches: `capture_duty` applies
the offered turn in a sandbox and reads `effective_duty_value` off the turn's own
`duty_resolution` event, with the amount and its source off the bonus event beside it. That is
`position_at`'s rule wearing different clothes — ask the engine again rather than remember what it
would answer — and it costs 2.4ms on a payload the board reads once per narrowed turn rather than
once per offer. A copy of the arithmetic in `pilgrim/io/board/` would be a fifth opinion that
drifts, and `duty_enhancements.py` already lists entries marked unimplemented, so a fifth source
is coming. Measured over the corpus: 3,890 readings, 539 carrying a raise, from three sources —
the Infirmary 443, the Alms House 92 and the Road Engineer 4, the last of which raises by **two**,
so nothing may assume a bonus is one.

The board prints both numbers and names what raised it: "DV 2 + 1 (Infirmary)". The total alone
over a tile drawn with a 2 on it reads as a board that cannot add up, while the arithmetic is
something a player can check against the tile in front of them. Three lines print a duty value and
all three compose it in one place, through the two tables the page already carries — two of the
four sources are buildings and two are Special Activities.

### What a turn pays, and what it costs

The duty value was the only number on the line, and it is not the number the player is owed.
`duty_enhancements.py` lists **sixteen** entries. **Four** raise an effective duty value and the
board printed those. The other **twelve** change what an action pays or costs, and the board said
nothing about any of them: a seat with a Fields and a Well took Produce Wheat under a line reading
"Produce Wheat (DV 2)" and received four wheat. Ten of the twelve are yields; the other **two** are
both the Mill's, one on Give Alms and one on ordination, and they waive the *spending* of up to two
wheat — so what they change is what the turn COSTS.

**Three shapes, and they stay different.** A raise changes how many things you may do, so it goes
inside the duty value. A yield changes what the one action pays, so the duty value is left alone
and the amount is stated after it. A price is a clause after the question, because the two duties a
price touches are the two where the player chooses the amount:

    Allocation    (DV 1 + 1 (Infirmary)) — move an Acolyte (2/2)
    Produce Wheat (DV 2) — 4 wheat (+1 Fields, +1 Well)
    Ordination    — Ordain, Ordain, Mission (3/3) · costs 1 wheat (2 waived, Mill)

**Nothing is composed on the board.** `capture_duty` already applies the offered turn in a sandbox
for the raised duty value; the payout and the price are two more questions about that same taken
turn, so it is taken once and the turn's own bonus events are read. A yield can come from a
building the seat owns, one it hires, or a special activity, and the Chapter House's scales with a
second acolyte — a board adding that up would be a second rules engine. The events already say who
speaks: where two sources apply, one carries both names in `player_bonus_sources` and the other is
marked `player_line_suppressed`.

**Each answer is published only where there is one.** A turn with no payout carries no `payout`
key and a turn nothing waived carries no `cost` key, because "it pays nothing" and "nobody has
worked out what it pays" are different sentences, and a board cannot tell them apart from a nought.
That is `majority_unlocks`' own rule, which only Taxation answers.

Four of them needed more than reading an event.

- **Piety is a position, not a stock.** The track stops at twelve, so a seat standing on eleven
  with a Chapel and a Vestry is owed four and moves one. The reading does not work the ceiling out
  a second time: the move is asked of the engine's own `piety_delta`, and where the promises came
  to more than the move the line names the ceiling — "1 piety, the track is full" — rather than
  listing sources it cannot honour. Naming which of two absorbed bonuses bought nothing would be a
  guess, because they were absorbed together.
- **The Chapter House needed nothing of its own.** Every special activity pays one per acolyte, so
  the second placement it buys arrives as "+2 Fields" against the activity's own name. It is pinned
  as *one* claim of two rather than two claims of one, which is the only assertion that would catch
  a line reading "+1 Fields, +1 Fields".
- **The Mill waives the spending and not the holding.** The card says a third wheat "must be held
  and spent", and the engine credited the waiver to the purse before the payment — which writes
  "not expended" correctly and asks nothing about what was there to begin with. A seat holding
  nothing at all was offered two wheat of alms and gave them away, and a seat holding none took
  two ordination steps. Measured now, **eleven offers in the corpus still name more wheat than the
  seat holds, and every one of them is a Bank substitution** — the Bank really does put a silver
  down in place of a wheat, so that wheat was never the seat's to show. The enumeration limits
  what a seat may name to what it holds; the rule refuses a waiver the seat cannot hold, so a
  hand-made action or a replayed transcript meets the same answer as the board; and the Bank's
  share is subtracted from what must be held, so a seat holding two wheat and a silver takes three
  ordination steps with a Bank standing and is refused them without one.
- **And the Bank's share is a hire payment like any other now.** A fee is owed in the resource
  the Merchant named, so `hire_payments` reading `guild: silver` where the counter says wheat is
  the Bank paying it and nothing else can make that true -- no second field, and no second place
  for the fact to drift. `bank_payment_*` is what a duty's OWN costs use, and that is all it is
  for; it used to carry hire fees too, which reached the seven buildings whose hire an action
  happens to carry and left the other fifteen unable to be paid for in silver at all. One
  transaction a turn, counted across both uses. The hire of the Bank itself is a committed step
  in all three windows, because the earliest fees are owed before the sow.
- **And its line states both numbers.** "3 wheat (3/3) · costs 1 wheat (2 waived, Mill)": the seat
  holds everything it gives and spends only what the Mill has not waived. The clause arrives with
  the answer and not before — two steps pressed with a third still on offer is a question still
  open, and a turn the board has not narrowed to has no price to state. Like the payout, the
  reading belongs to **one turn**, so the clause goes quiet the moment a press moves off the turn
  it was read for; keyed on the sow instead, it would be wrong by exactly the step the player just
  took, which is the one number here they would have no way of catching.

Measured: 427 produce groups sharing a sow, a tile and a hire, paying the effective duty value
plus nothing in 360, plus one in 64 and plus two in 3; 37 of the 464 ordination and paid-alms
offers carry a waiver, 23 alms and 14 ordinations. **One of the twelve is still unprinted**: the
Road Engineer's extra deferred road, where it is an open question whether the extra road belongs
inside the duty value rather than after it.

### Taxation, the first duty action that asks something of its own

It is worth reading as the worked example. Step I takes any resource and step II takes the duty
value again from whatever other tiles are paying — so the board asks two questions, narrows on the
answers, and needs exactly one number it cannot derive.

The measurement that shaped it: of the 51 groups of Taxation offers in the scenario corpus, step I
offers all three resources in every one, and **38 take nothing at all in step II** — 17 of those
with a duty value of two. A board counting "(0/2)" off the duty value would wait there for two
presses that cannot be made. The count comes from the offers; the duty value is named beside it
and read from the server. Both facts are pinned in `tests/test_duty_value_readings.py`, where they
are facts about the engine, so a rules change that took either away fails there rather than
quietly on the board.

### Allocation, where the engine throws the path away

Taxation's answers accumulate: each press narrows towards the turn it is heading for, and one
filtered list serves both the narrowing and the asking. Allocation is the other shape, and it is
worth reading because the difference changes what the board is allowed to record.

An allocation turn carries an ordered sequence of moves, each one acolyte from one space to
another. But `allocation_outcome` reduces a sequence to how many acolytes each space ended up
gaining or losing, **dropping any space that ends level** — so a move out and back is not a
cheaper turn, it is no turn at all — and the enumerator walks breadth first keeping one spelling
per outcome. Its own note records the scale: a duty value of three was "eight hundred and
fifty-eight ways of doing forty-two things", and at the round-eighteen fixture allocation was
thirty-six thousand of the forty thousand moves on offer.

**So the board records where the acolytes ended up and never the presses that got them there.**
`S.allocNet` is a delta per space against the position the turn opened in, trimmed the same way
the engine trims. A board that kept the move list would disagree with the engine the first time a
player changed their mind: at a duty value of one, lifting from the Abbey to the Fields and then
moving the Fields acolyte to the Engraver is ONE move the engine offers, and a board counting
gestures would refuse the second press.

That only works because the arrangement names one turn, which is measured rather than assumed.
Across the scenario corpus there are 1,680 allocation offers in 112 groups, and **625 of them
share a sow, a tile and an outcome** — every one told apart by the sow's own route answers, a hire
or a Bank payment, all of which are answered by their own gestures elsewhere. What matters is that
**no two differ only in their moves**, so once the rest of the turn is answered the arrangement is
a key. `tests/test_allocation_arrangements.py` pins that, as a fact about the engine.

The duty value then falls out without being counted. `allocAllows` asks only "would the result be
an arrangement somebody is offering" — and because the enumerator keeps every depth from one
upward, that *is* the limit. Two acolytes placed and a third in the air, every space that would
need a third move goes grey, and the board named no rule to do it.

The gesture is the sow's: one press lifts, the next puts down, with the `lift` and `place` cues
the sow already uses. A drag is the same state machine with the pointer held down, so nothing here
would be rewritten to add one — which is why the clicks came first.

**The engine no longer offers a turn that moves nobody.** It used to: a two-move allocation can
carry an acolyte out and straight back, and 29 of what were then 1,709 offers had an empty
arrangement, across 18 scenarios — fifteen of them after hiring the Infirmary to buy the extra
move they then declined to use. As a statement about a sequence that is honest; as a turn it is
"I take Allocation and move nobody", and the decision is that a player may not do that.

For a while the **board** held that line, which is the board knowing a rule — the one thing it is
not allowed to do — and a search reading `legal_actions` still saw a turn the press could not
reach. The rule has since moved to where it belongs. `_allocation_move_sequences` declines to
record an outcome that nets to nothing, so the walk no longer offers one; the detour is still
walked *through*, because a longer spelling of a real outcome can run along one. Where a turn's
offers would otherwise have been only the no-op, nothing is stranded: the empty arrangement needs
two moves, so the one-move arrangement that is its first half is always offered beside it, which
`tests/test_allocation_arrangements.py` measures over the whole corpus rather than argues.

What that cost, measured: 1,709 offers became 1,680, the 112 sow-and-tile groups stayed at 112 —
so no decision point disappeared, only spellings of nothing — the deep round-eighteen fixture went
from 715 legal actions to 704, and the corpus's Infirmary hire questions fell by fifteen. Two
suites that compare the walk against an exhaustive reconstruction had to mirror the withdrawal
into the reconstruction, for the same reason they already mirror the Chapter House's
per-allocation limit: they compare two generators of one rule set, and a baseline still offering
the no-op reports the withdrawal as a lost position.

**And from a search's point of view this is a dominance prune.** The no-op is not merely pointless,
it is *dominated*, and by an option sitting right beside it: on the same tile you may take the duty
action or take a tithe resource instead. Same sow, same tile, same duty resolution — one of them
gains you a resource and the other gains you nothing, so taking the tithe is strictly better than
taking Allocation and moving nobody. Measured over the corpus: all 29 no-op offers had a tithe
offer on the same sow and the same tile, in wheat, stone or silver, with none missing.

A dominated option cannot be the best one, so removing it cannot move the optimum, and the exact
search agrees rather than being taken on trust: across the 17 of those 18 scenarios a depth-two
search can enumerate, the best score and the chosen move are identical with and without the no-op
available. The eighteenth is the round-eighteen fixture, which opens on nine committed turn steps
and which the searcher declines by name rather than guessing at.

**A hire that returns what it cost is a different shape, and the rules keep it.** The Merchant
prices a hire in one stock and some buildings pay back in that same stock, so hiring the Well for a
wheat and then taking Produce Wheat leaves the seat's stores exactly where declining would have
left them — 13 of the corpus's 100 declinable hired offers do. That is not Allocation's dominance,
where a *different* action on the same tile was strictly better; here it is the same action with
the hire declined, which only ties. So it is not withdrawn from `legal_actions`: the board offers
it, a player may take it, the payment really does reach the bank or the owner, and whether the
trade is even is a fact about this round's Merchant counter. It is a prune for the tree search,
where identical children split a visit count, and it is written up as such in
`search_and_pruning_model.md` under redundant-action pruning.

The distinction worth keeping is where it lives. Dominance pruning is normally a *searcher's*
optimisation, justified by not changing the answer and invisible outside the search. This is a
**rules** decision, so it removes the turn for everyone who asks `legal_actions` — a bot, a
search, the board — and that is the point: the board was already refusing the turn, and a board
that refuses a legal turn is a board holding a rule. The pruning is a consequence of the rule
rather than a reason for it, and `search_and_pruning_model.md` carries it as the sixth pruning
category, where that distinction is the whole of the entry. It also means the one position the
prune costs is a real one: the
position where you take Allocation and nothing moves is no longer reachable, which
`test_no_position_stops_being_reachable` is right to notice and is exactly why its baseline has to
be told about the rule.

`allocStillAsking` keeps both its clauses, and they now agree with the engine instead of
correcting it. Mutation says both are still load-bearing: one refuses the confirm while an acolyte
is in the air, the other is what says the question has been answered at all.

Beyond that the server did not change for any of this, and the engine's publishing did not either.
`legal()` publishes each action's fields as `dataclasses.asdict`, so `allocation_moves` was already
there, and `duty_text.json` already gave Allocation its `engineAction`.

### The Wagon Yard is not for hire, which is the same argument with a different shape

Allocation's no-op was removed because another option on the same tile was strictly better.
Hiring the **Wagon Yard** is removed for the same kind of reason, and the reason is worth setting
down beside it because the two are not identical.

**Every hire in this game costs one of the same thing.** `_HIRE_COST` is 1 and the resource is
whatever the Merchant's counter shows this round, so the price is not per building: hiring the
Kogge, the Pulpit or the Grain Store all cost one of the counter. The Wagon Yard's effect is one
hire for no fee. So a seat that pays one to hire the Wagon Yard and then frees a hire of X ends
the turn holding X and one less — exactly where hiring X directly would have left it. The option
is the long spelling of the short one, and `NOT_HIRED_AT_ALL` is the rule that says so.

**What it costs a search, measured.** Over the 339-scenario corpus four positions offered the
hire, and `legal_actions` at the root did not move at all: the Wagon Yard's hire was only ever a
committed step. What went is what each step opened — 38 legal actions and 3 further steps behind
the four, one of them a 58-turn walk. That is the point of pruning a committed step rather than a
turn: a step is a branch, so the saving is a subtree per position rather than four moves. It is
small on this corpus and it is not meant to be large; it is meant to be free, and that is the
claim the next paragraph is careful about.

**It is not free in quite the way Allocation's was, and the exception is named rather than
rounded off.** A market hire pays the bank; a hire from another player pays that player. So a seat
that takes the Wagon Yard from the market for one and then free-hires a building held by a rival
denies that rival the one they would have been paid, at the same cost to itself. That is a denial
play rather than a gain, it reverses when the Wagon Yard is the rival's and the target the
market's, and nothing in the corpus reaches it — but it is a strategic choice the removal takes
away, and "pay the bank rather than a rival for the same building" is what it was. The judgement
is that this is thin against the branching, and that nothing of the Wagon Yard's own effect is
touched: an owner still frees one hire a round, now of any live building.

The pruning is a consequence of the rule rather than a reason for it, as with Allocation, and
`search_and_pruning_model.md` carries it as the second example under dominance pruning.

### What the Bank's silver does not cover, and why each case is deliberate

**WRITTEN BEFORE THE HIRE FEES WERE ANSWERED, and corrected here rather than deleted, because two
of its three claims were wrong and the wrongness is the useful part.** The section said the engine
honoured the card on "a Construct's stone, an Ordination's wheat, a Give Alms payment's wheat, and
a hired building's fee". Two of those four were not true. A Give Alms payment's wheat has never
been reachable -- `_resolved_bank_payment_for_action` names Ordination and the two Constructs and
refuses the rest, and no enumerator offers it for alms at all; what the corpus's three alms
substitutions actually paid was the MILL'S HIRE FEE on an alms turn, which is a different payment
that happened to ride the same action. And the hire fee reached seven buildings rather than all of
them, for the reason the next section gives.

So, as it stands: the card reads "{silver} can be used instead of any single resource (including
Piety) for one transaction", and the engine honours it on **a Construct's stone, an Ordination's
wheat, and every hire fee a turn can owe** -- the last recorded in `hire_payments` like any other
hire payment, not in the `bank_payment_*` fields, which are now a duty's own costs alone. Partial
substitution is enumerated on a duty cost, so "some or all of the grain" is a real choice: a
three-step Ordination may pay one wheat and two silver or any other split. A hire fee is replaced
whole, which costs nothing to enforce because every hire costs exactly one. One transaction a
turn, counted across both kinds, so a turn replaces a fee or a cost and not one of each.

Three kinds of transaction do not offer it, and they are not the same kind of absence.

**The four conversions are in scope.** BUILT 31 DECEMBER 2026 -- see "A trade is asked on the
counters" below: a sale's goods may be paid in the Bank's silver, which the engine offers for
the Brewery alone because it is the one trade the silver does not cancel against. What follows
is the decision as it was agreed on 23 December 2026, before any of it was built. "Conversion" is the catalogue's
category and not a rules claim — buying and selling are transactions, so the card covers them.

WHAT IT CHANGES IS ONE BUILDING. Three of the four trade one for one, so silver paid for the goods
cancels against the silver received and the seat ends where it began. The Brewery alone has an
uneven rate — one wheat for TWO silver — so the Bank's silver for the wheat leaves it a silver
ahead, every turn, at the cost of its one transaction. That is intended.

AND THE SORTING IS THE DUPLICATE RULE RATHER THAN A LIST. A substitution landing on a position
another turn already reaches is the same turn spelled twice; that refuses Give Alms today and
refuses the three even conversions in the same words, while the Brewery passes because it is not a
duplicate. Nothing names a building, so a rate changed later opens or closes itself.

WHAT IT COSTS TO BUILD is the thing this section used to call cheap, and it is not. A conversion is
a committed step and the substitution lives on the action, so the step has to be able to carry one
-- and "one transaction a turn" has to be counted across steps and actions rather than off the
action alone. That is a fact spanning a boundary it was not written for, which is the shape of
problem the Confession Box turned into.

**Piety, corrected twice and now back where it started.** This said nothing in the game costs
piety. It was then changed to say that SELLING piety at the Indulgences is a piety cost, on a
measurement that piety leaves the seat -- true, and the wrong conclusion. A conversion gives goods;
it does not pay a cost, and the Bank pays what the game REQUIRES. Selling piety SPENDS piety and
COSTS nothing. So the original stands: no cost in the game is owed in piety.

What is still deferred is a piety cost worth replacing: building shrines and connecting roads to a
pilgrimage site, both of which want the map. `_BANK_REPLACED_RESOURCES` keeps the name as the
place that work lands; until then `required_piety` is never passed by a duty action, and
`_resource_amount_of`'s piety branch is unreachable.

**The Confession Box takes the resource the Merchant names, and no building changes that.**
Every other hire fee in the game can be settled with the Bank's silver. This one cannot, the Wagon
Yard's free hire does not reach it either, and since 23 December 2026 that is a RULE rather than an
omission waiting to be closed. The Box is the one hire taken outside anybody's turn: the round end
pays for it through `apply_building_hire_payment` with no substitution in the path, and the two
abilities that change what a hire costs belong to a turn. `turn_progress` is rebuilt at the turn
boundary, so by the time the phase runs the seats that played earlier have had their records
overwritten by the turns that followed, and the last seat's went with its own boundary. Reaching the
Box would mean a round-scoped per-seat record of what is still unspent, a fourth moment in the
window lists, and a way for the board to tell a player mid-turn that spending the Bank now costs
them the Box. The decision is that the round end stays a flat price instead.

**What the rule costs is silence rather than a higher price.** `confession_box_source_for` returns
None for a seat that cannot afford the fee and the phase skips it, so a seat holding silver behind a
Bank is not charged more for the Box -- it is never asked at all. The Box is what buys the First
Player marker, so a seat rich in silver and holding none of the named resource is out of that
contest entirely. Both halves are pinned, by
`test_a_bank_full_of_silver_does_not_reach_the_round_ends_hire` and
`test_an_unused_wagon_yard_does_not_free_the_round_ends_hire`, so that neither reads later as a gap
worth closing.

### Give Alms, where the answer is a pair and the panel cannot be trusted

Taxation's answers accumulate and allocation's arrangement is compared whole. Give Alms is the
second of the whole kind, and it is worth reading for a different reason: it is the one question
where the obvious source of truth is the wrong one.

The engine offers **one whole turn per mix of silver and wheat it would accept**, so the board
narrows to one rather than adding two numbers up. A part-payment is itself a complete legal
payment — unlike taxation's step II, which accumulates towards a count the duty value fixes — so
the confirm lights on the first press rather than at the ceiling.

What may be pressed comes off the offers and never off the panel, and that one test does the work
of three. A stock is pressable while something still on the table takes more of it than has been
paid and still spends everything already handed over. A seat holding none of a stock is offered no
turn that spends it, so it is never boxed; at the ceiling nothing wants more of anything, so every
box goes at once. Neither is written down — both follow. The second half of that test is not
decoration: without it, in the group that takes one silver and three wheat, a silver and two wheat
left wheat pressable on the strength of an offer taking three wheat and no silver, which the
player had already walked past.

**The panel could not have answered it anyway**, and this is the part that generalises. What a
payment may draw on is settled after the sow and after any hire — a Mill hired for a wheat is paid
out of the same store the alms are given from — while the figures on the player board are the
position before all of that. They differ from what the offers take in **59 of the 174** Give Alms
groups in today's corpus. The panel used to show *fewer* than the payment would accept in five of
them, one reading nought wheat against a payment of two, and a board deducting its own figures
would have counted that seat past zero; those five were the Mill crediting its waiver to the purse
before the payment, which the engine no longer does. So the difference now always runs the other
way — the panel shows more than any offer will take — and a box drawn from it would offer a press
the engine refuses. It is the same trap the duty-value bonus had and takes the same answer: ask the
engine.

The previous board reached the same conclusion by the same route. `tools/ui_debug/play_view_turn.js`
asks its offered combinations whether any takes more of a stock than is selected, calls it
`needs_more`, and never consulted a seat's resources for this question at all.

Two measurements shaped the rest of it. The offer set is exactly "every mix you can afford, up to
the ceiling" in **all 176 groups**, which is why **none of the 315 payments** needs a step through
a mix the engine does not offer — pressing towards one never passes through a refusal. And the
ceiling is the duty value or what the seat can afford, whichever is smaller: the two agree in
**154 of 176** and the ceiling is lower in 22, where the turn's own hire spends the silver before
Give Alms resolves. "Spend up to 3" over a tile that will take two is the board promising what the
engine refuses, so the count comes off the offers.

On the panel the box is drawn round the whole resource column rather than round the icon, which is
not a style preference: silver is drawn 34px wide and wheat 18.7, so a frame hugging each made the
pair a comparison the artwork always loses. It is absolutely positioned inside the column, five
pixels proud at each end, over the 23px of clear panel above the icons and the 18.5 below the
labels — out of flow, so the panel is the height it was whether a payment is open or not. That
last point is the requirement, not a detail: a box in the flow would move SPECIAL ACTIVITIES and
the panel's own bottom edge twice a turn.

### What the panel would have to do to keep up — open, and not built

The panel shows the position before the turn, and everything a turn spends arrives at the confirm.
So a player who hired the Mill four presses ago is holding its price in their head while deciding
what the Mill then lets them do. The proposal is that the figures keep up with the presses. Nothing
below is decided; this section is here so the measurements do not have to be taken twice.

**The rule would be per STOCK and not per charge.** One sentence: *the panel states a stock where
every turn still standing leaves it in the same place, and says nothing about it where they
differ.* That is the board's existing live-question rule — a question is answered when the offers
still standing agree about it — asked per stock instead of per question.

**Per charge does not survive this game's rules.** A ledger of lines (*hire −1 wheat, alms −2
wheat*) is only honest if the lines sum to what leaves the seat, and three rules break the sum. The
Mill waives up to two wheat of an ordination or an alms payment, so three steps at a wheat each
plus a one-wheat hire is 4 on the ledger and 2 in the store. The Bank replaces a unit of stone,
wheat or piety with a silver, so a line already drawn in one stock has to move to another when a
later press covers it. And a hire is often paid in the very stock the action pays into — measured,
99 of 834 payout offers — so the ledger shows −1 wheat beside a +1 wheat for the same wheat. There
are three stocks and a piety track, and no limit on rules that charge: `duty_enhancements.py`
already carries entries marked unimplemented and deferred, and the Mill needed a third sentence
shape on the line because it charges rather than pays. Every new charging rule would want a ledger
line; none of them wants a new stock.

**Measured, by narrowing the real offers and applying each turn still standing.** Six positions,
press by press:

| position | what the panel can say |
|---|---|
| Produce Wheat, Well on the market | wheat settled at the first press and never moves — the hire costs the wheat the Well pays back, where a ledger would flash −1 and +1 |
| Ordination, Mill hired, three steps | silver settled at the first press; wheat open until the last, because the live turns take one, two or three steps |
| Give Alms with a Mill, three wheat | wheat settles at 3 → 2: given is not spent |
| Give Alms, Mill hired, Bank standing | neither stock can be stated until the Bank is answered — one live turn pays the hire in wheat, the other in silver |
| Round eighteen, allocation, 744 offers | wheat settled among 273 live turns; stone and silver open on an unanswered Cloisters hire |
| every hire group in the corpus | **19 of 25 settle the moment Hire is pressed**; 3 wait on a cornucopia Merchant and 3 on whether the Bank covers it |

**It cannot ride on the offer sheet.** A spend hung on every offer is a derived number on all 7,084
of them, which is what taking `/actions.json` from 26.74 MB to 11.20 MB was about, and a search
would carry it for a number it never reads. It is the pay-per-use reading — `capture_duty` already
applies the narrowed turn in a sandbox for the duty value, the payout and the Mill's price. What it
costs to ask, over 3,101 duty-action groups in both corpora: the median group holds **1** turn still
standing, the 90th percentile 5 (about 12 ms at 2.4 ms a turn), and five groups in the whole corpus
hold more than forty, the largest 123 at roughly 0.3 s. The common case is free; those five want a
cap — say nothing above *n* until more has been answered — rather than a redesign.

**Two rules it would have to be built under.** Nothing on the board may READ the pending figures:
the Give Alms payment box is drawn off the offers precisely because the panel is the wrong source,
and a panel showing a half-made turn is a more tempting wrong source rather than a less one. And
the panel says what leaves while the line says what arrives — the line already states the payout
with its sources named, and a panel that also showed the arrival would be two statements of one
fact.

**The open question.** When a stock is settled, does the panel simply read 2, or read 3 with a
pending −1 until the confirm? Nothing is actually spent until the turn is sent, and Redo turn takes
the whole thing back. Already-spent is quieter and claims something not yet true; pending is honest
and noisier. Undecided.

### The round panel — what it carries, what it takes, and what is still planned

The panel stands in the board's free column, level with the Alms table at the top and taller than
it (306 against the card row's 247), and `/round_end.json` feeds it. The reading has three states and one shape, so the page reads one
block whichever it is: a round that is being played is **dormant** and the panel carries that
round's standing facts; a round that has just ended is a **round end**; and a game that has not
started is the **opening**.

**Its title names the round, not the state, and that is what let the board stop saying which
round it is twice.** "Round 14 · Autumn" is true in every state the panel has, so the corner
opposite is free to say what the panel is *doing* with that round: the season's clock while the
round is played, "End of round" while the end is being told. The two never want the line at once.
Before this the title named the state and the round sat in the corner, while `drawRound` printed
the same number in gold on the status line and `placeControlColumn` placed both by hand against a
column that moves with three sliders. The status line's counter is gone with the function that
drew it, and so is a season footnote that nothing had built for a long time — a stylesheet rule,
a placement and a lookup for an element that was never there.

**And the round it names is the round the panel is ABOUT, which is not the round the position
stands in.** A round end is asked about *after* the engine has advanced: at the Start Player
question that closes round 1 the position already reads round 2, and at the one that closes round
6 it reads round 7 in the next season. Titled from the position, the panel called round 1's record
"Round 2 · Spring" and round 6's "Round 7 · Summer" — a record of Spring under the name of a
Summer that had not started. The reading publishes which round and which season the record belongs
to, read off the engine's own `ROUND_ADVANCE` and its season-end events rather than subtracted from
a number that means something else, and the page has one function — `shownRound` — that answers
"which round is the board showing". A reading that names no round, a game being played among them,
gets the position's own round from the same function.

**The same number colours the building stack, which is the half that was worth more.** Whether a
building has arrived is `arrivedYet`, and it measures against the round being shown. Before that it
was the position's round, spelled out in six places — the site's line, its ink, its terms, whether
it may be hired, the stack's waiting class and the panel's own colour — so a building arriving with
the next round turned live the instant the press came back, several seconds before the panel
announced it, under a record of the round before it. The announcement and the colour agree now: the
panel says a building is arriving, and the stack turns it live when the record is done and that
round actually begins. `newLiveBuilding` is the one place that still asks the position, on purpose,
because what it announces is what arrives with the round about to start.

**Telling the opening from a round boundary is not optional and not obvious.** A game opens at
`start_player_selection`, which is also every round boundary — so for as long as the panel
existed, it went live at the first position of every game and reported the cap, the Ship, a
season end and the Merchant as Resolved over a table where nothing had been played. Nothing threw.
The engine publishes the answer as a pair and the reading uses it: a setup sow is required, and
not every seat has taken one. That is true across both phases of the opening — the naming and the
sows — and neither half can say it alone. A null start player is true at the same moment and is a
different question: it stops being true the instant somebody is named, with three sows still to
come.

#### While a round is being played

Two facts, down the left, and nothing that changes while the round runs. **Who begins**, in words
and in that seat's own colour — the seat table marks the same seat with a dot in its own row, and
this says it where the round's other facts are. And **what went live with the round**, drawn as
the building stack's own mask at the size geometry gives the stack, so the picture in the panel
and the picture in the stack are recognisably one object. Pressing it opens that building's card
in the frame its site answers on; which side that is, is read off the site in the stack rather
than held here, so the panel has no opinion about it. No name under the engraving, because the
press is about to show one. A round that brought nothing says "None this round" and keeps the
space its picture would have taken, so the heading above does not move between a round with a
building and a round without one.

**There is no turn order block, and that is not an omission.** Play passes to the next seat and
wraps — `rules/timing.py` is the whole of the rule — so the order is the start player written the
long way: the same fact as the line above it. What a marked turn order would have added that
nothing else says is how far through the round play has got, which was not worth a block.

**The season's clock can be silent for two different reasons.** `rounds_to_season_end` is `None`
both for a game whose last drawn round is behind it — the final season, which runs to the end of
the game — and for a scenario that drew no rounds at all. The first is worth saying and the second
would be an invention, and from the number alone the page cannot tell them apart, so the recorder
answers it: `last_season` is computed from the same clock rather than from a second comparison of
round numbers, which is the fault `_rounds_to_season_end`'s own docstring is mostly about. The
header reads "The game ends this season" for one and says nothing for the other. A payload older
than the field says nothing either, which is why the reading carries it exactly as it arrived
instead of folding an absent field to null.

**And the panel is built for art it does not have.** One picture per season — spring, summer,
autumn, winter, the order the game plays them — is bundled if it is filed under
`ui/board_v2/seasons/`, newest version number winning and gated by the attribution record exactly
as every other cut is. None of the four is required: a season with nothing filed leaves the panel
the dark ground it has always had, and the build names the seasons that have no picture rather
than saying nothing. The darkening is the stylesheet's and not the painting's — a picture dark
enough on the left today is a picture somebody repaints tomorrow — so legibility cannot be lost
to a repaint. The four names are spelled in two places, the bundler and the page, and a guard
holds them together: nothing else would notice if one of them said "Fall", and the panel would
quietly stand on its own ground forever.

#### The record

A block per rulebook step, five of them, across two columns filled in order. A step is a block and
not a row because a step resolves more than one thing — the Merchant moves *and* the Trade Routes
pay, the Alms leader scores *and* the neutral groups walk — and a row with one state word on the
end cannot say which of them happened.

All five keep their block whatever happened, so the columns never reflow between rounds. A step
that spoke lists its results; one that did not says why it is quiet; one still ahead says "to
come", because a heading with nothing under it reads as a panel still loading. The quiet lines are
keyed by **which reading it is** as well as by the block's name: the opening has a Start Player
block too, and "No Confession Box within reach" under it would be a plausible sentence in entirely
the wrong place.

The opening draws two blocks and carries no numerals, because the rulebook numbers the round end's
five and numbers nothing there. Start Player asks and then says who begins; Setup Sow says how far
along it is — the length of the engine's own `setup_sow_completed_by` — and names the seat the
table is waiting on.

**And the status line above the cards goes quiet while that panel is up.** It used to name the
opening in front of the question — "Setup · Player 1 — choose who begins the round" — because the
words are otherwise the same at the opening and at every round boundary, and the only thing that
could tell them apart is a round number that reads 1 for the whole of the opening. The panel says
all of it now, including the buttons it is decided with, so the line was the same sentence a second
time in the one phase where the board already had somewhere to put it. It starts speaking when the
game does. The panel's title reads "Setup phase" over the same moment, which is what keeps the two
apart — and geometry's own word for it went with the round counter that used to print it, rather
than being left in the config for a page that no longer asks for it.

**The panel is a fixed height, so the record has to fit.** It was 247, the Alms table's height,
and its type was cut to fit that: four sizes of its own and answers fifteen pixels high on screen.
It is 306 now and is set at the two sizes the rest of the board reads in — 17.5 for what a player
reads, 14 for headings, the seat line and the answers. Three things keep the record inside it:

* **Every line has a stated height in pixels.** A line box left to the face differs between
  machines, which is how a record that fitted in the browser it was measured in went over the edge
  on macOS, twice. Stated, the record's depth is a sum.
* **A step keeps the room its fullest reading needs.** `drawRoundBlock` counts a step's parts into
  `--lines` and the block is never shorter than its heading and that many lines, so Season End
  saying two lines instead of one moves no heading under it. Steps 1 to 3 stand in the left column
  and 4 and 5 in the right, every round.
* **The seats' answers are four equal cells on one row**, in the right-hand column, so a full
  table does not wrap the row. The Confession Box's answers keep their own widths.

Two guards hold it. `tests/test_the_round_panel_never_clips_a_press.py` lays the deepest record
out in a browser and swells every line box by a quarter; CI has no browser, so it runs only where
one is installed. `test_the_fullest_record_fits_the_panel_by_arithmetic` does the same sum from the
stylesheet and runs everywhere. `tests/test_round_end_panel_fits.py` is the older browser file:
ten of its cases were already failing before the panel changed — they read page names that no
longer exist — and it is skipped in CI for the same reason, so nothing reports it.

**While a round is played the panel also lists the turn's four steps** — Beginning of turn, Sow,
Action Selection, End of turn — beside the round's standing facts, and marks the one the turn
stands in (`turnStepNow`, wording in `TURN_STEPS`). There are four so that each hire window
belongs to exactly one: the beginning, until the first Acolyte is lifted to sow (Dormitory,
Inquisition, Kogge, Cloisters, the trades); the sow, during which nothing can be hired; Action
Selection, from the last Acolyte put down, where whatever boosts an action is hired before the
action is selected; and the end, once the action is confirmed (Library, Guild). A Duty Action or a
Tithe selected and not yet confirmed is still Action Selection, and the hire marks of that step
have already closed at the selection. Until this stood there, a bolt or hire mark going grey was
the only sign a moment had passed.

The opening has two steps and gives each its own column, so Setup Sow stands beside Start Player
rather than under its answers.

#### Which parts spoke, and who says what they are called

The round end does nine things and the rulebook numbers five, so each of `ROUND_END_SEQUENCE`'s
nine steps is published under exactly one of the book's five, in the engine's own order, with the
event types it would state itself by — and whether it stated any of them at **this** round end.
Measured over whole games: the round advance, the Merchant and the marker speak every round; the
cap between nought and seventeen times a game; a season end four times; the Trade Routes never,
which is what `INERT` means.

Three things ride with them that the panel could not otherwise know. The engine's own `status`, so
the Trade Routes read as a part that is not built yet rather than a step that happened to do
nothing. Which part a pause is standing in, because the Confession Box is asked *before* the
marker is awarded and who begins is asked *after* it, and both are inside Start Player. And that
the neutral groups are absent at a full table, where nothing stands in for an empty chair.

**The English is the board's.** `pilgrim/rules/round_end.py` carries a rulebook sentence for every
step — "the Merchant moves one tile clockwise, once a round and not once a turn" — which is the
right wording for a document and four times too long for a panel 607 wide. So the feed says which
parts spoke and the page's own table says what to call them. A part the page has no wording for
goes to the note line rather than being dropped in silence, and
`test_the_board_has_words_for_every_part_the_engine_publishes` holds the two sides together: it is
the only guard that can see both, because the lab lane that owns the page imports nothing from
`pilgrim`.

Generic, with one exception the design names: who leads the Alms table at a season end is not
readable off the board at a glance, so the feed names that seat and the page prints it with the
label the seat table uses.

#### The panel takes the answer

The live block carries its question with a button for every answer the engine is offering. The
offers are read off `/actions.json` the way the seat table has matched its rows since before the
panel existed, and a hire's price off `/buildings.json` — nothing about either is worked out on
the page, which would be holding a second opinion about the cost. One button per answer rather
than a question that enumerates them, so a Box hireable two ways grows a button instead of needing
its sentence rewritten.

**The Confession Box could not be answered anywhere before this.** The page had a name for the
phase and no press, so a game that dealt a Box reached a position the board could not be continued
from. The three sources are the engine's three — `own_active`, `market`, or an opponent's id — and
the board words each and invents no fourth.

**The start player moved in with it, and the seat table gave the press up.** A seat row had two
very different weights depending on the phase: a view, or a decision that goes to the engine and
cannot be taken back. It needed a lit edge and a changing title to say which was live, and needing
those was the tell. A row is a view again.

Whose question it is rides on a line of its own in that seat's colour, because at a full table the
Box is asked of each player in turn and the block appears four times over with only the name
changed. The cube is how this board says "whose" everywhere else.

#### The piety a Confession Box lends

The marker goes to the highest **effective** piety, which is real piety plus two for anyone who
spent on a Box — so a seat showing four takes the marker off a seat showing five and the table
gives no hint why. It shows as `(+2)` in gold beside the number, in the parenthetical grammar the
resource caps already use, and only while the marker is being decided: the bonus settles one award
and the engine drops it at the award, so a `(+2)` standing through the round that follows would be
a number about nothing.

**Which seats bought it cannot be asked of the position.** `start_player_confession_used` is
cleared by the very transition that creates the pause the board is standing in, so by the time a
page can ask, the position no longer knows. The event that awarded the marker lists them in
`confession_bonus_players`, and that is the only place the whole set survives: each player answers
on a decision of their own, so no single position's events hold more than the last one's.

#### The neutral groups walk

`walkTheNeutrals` draws the movements of a season end: one figure at a time, in the order the
engine made them, each stepping round the ring past every tile it leaps over, landing with
`sfx("place")` — the sound an acolyte makes when it is sown. The path is the tiles themselves and
not a line between the two ends: the rearmost of a group leaps three tiles at two players, and
drawn straight that figure walks through the cathedral in the middle of the board, while an arc
about the centre misses the tiles too, because the eight are nothing like the same distance from
it: measured off the board, north's acolyte stands 200 from the middle, north west's 305, south
east's 506.

At the sow's own tempo: `SOW_STEP_MS` is half a second between acolytes and a figure crosses one
tile in that beat, so a season end runs at the rhythm a player's own sowing runs at rather than at
a second number beside it. Asked for less motion it gives the travel up and keeps the result, the
way a sow resolved at once does. The destination gives up its drawn figure for as long as the walk
carries it, so a tile never shows the two neutral acolytes the rules do not allow. It is kicked by
the press that sent the decision and by nothing else: the first draw and a restart are the board
arriving at a position rather than somebody moving something.

**Which block the walk hangs under is asked of the movement and not of the heading.** The engine
files each movement under one of the book's five steps by its NUMBER, and the page spent a week
comparing that number with the block's English — false at every step of every round end, so the
groups stood still through the whole telling while the panel reported them moved. Nothing threw.
Both guards on it passed, because each wrote its own movement to drive the page with and each
wrote the shape the page expected rather than the shape the engine publishes. The lesson is in the
pitfalls below.

#### Told a step at a time

The engine resolves the whole round end inside the action that triggers it, so the panel is not a
feed being followed: by the time the board is handed anything, every step has run and both figures
are standing on their destinations. The telling is a **retelling**, and everything in it is already
true.

The blocks are revealed in the book's order a beat and a half apart. All five are laid out from the
first frame and hidden until told, because the record is two columns filled in order and a block
that *appeared* would re-split them — everything after it jumping to the other column, which reads
as the panel rearranging itself rather than as a round end being told. The beat has been slowed
twice by eye: two seconds a step at first, because a step with nothing to show waited once in the
caller and once in the mover; one second once that was fixed; and a second and a half now, because
five lines of a record in five seconds is quicker than anyone reads a line they have not seen.

**Skipping costs nothing, because there is nothing in a retelling to cancel.** The way past sits in
the panel's header beside the round, with Escape as its key, and only while there is telling left —
a control on a board that is doing nothing is a question about what it skips. It takes the walk off
the board and lands the Merchant where the position already had him; his pending arrival then finds
him there and does nothing, which is why the landing sets the tile first.

A whole season end at three players runs about thirteen and a half seconds: the cap at 0.0, the
Ship at 1.6, Season End at 3.2 with the Alms figure down at 3.6 and the track clear at 4.2, the two
groups walking at 4.8 and 6.4, the Merchant's block at 9.2 with his wagon landing at 12.0, and the
start player's question at 13.6.

#### Nothing moves before the step that moved it

The position holds the end of the round and the record takes those thirteen seconds to reach it, so
everything the round end did is on the board before the line that explains it. Three things are
held back, and each needs something the position cannot say.

**The Merchant stands on the tile he set out from.** `MERCHANT_ADVANCE` names both ends and the
feed publishes the one the position cannot. Without that the board drew his arrival at once and the
telling snapped him backwards four blocks later to roll the wagon — the move shown twice, the
second time in reverse. He is stood back before the first block is told, so the step only rolls him
and the landing is the tile the position had all along.

**And the board had never asked where he was.** Every served position set the wagon to the layout
page's opening tile — Taxation, wherever Taxation happens to be dealt — while the state record had
carried his ring position since there was a record. A game whose deal put Taxation anywhere else
drew the Merchant on the wrong tile for the whole game. He is read off the position now and keyed
by duty, which is what every other drawing of him is keyed by.

**The Alms figure is off the table until its own step, and goes down half a second after it.** That
needs the feed to say whether a figure is coming at all, not just who won: a season end names a
winner every time and moves an acolyte only when the abbey has one to give and the table has room.
`ALMS_SEASON_REWARD` carries the engine's word for it. It lands with `sfx("place")`, the cue a sown
acolyte and the walk's own landing use, because the three are one thing happening.

**The track clears half a second behind the figure, and that one did need the engine.** Not because
of animation — a delay is still a thing drawn, and to hold the discs where they stood the board has
to know where they stood, which the position cannot say because the clearing happens inside the
same action. `ALMS_RESET` carried `reset_to` and nothing about where it reset *from*; it names the
row each seat stood on now, in seat order. The clearing is timed from the step rather than chained
to the figure, because a season end with an empty abbey clears the track and places nothing — a
chained clear would wait for a figure that is not coming.

#### One sequence, told once

A round end spans several decisions: the engine does all the work in the first, then stops to ask
the Confession Box of every seat that can reach one, and finally who begins the next round. Two
things follow, and both were found by playing.

**The reading is built from the whole sequence, not the last press.** Handed `last_events`, the
panel was told at the second pause that the cap had not spoken, the Ship had not moved and the
Merchant had stayed where he was — four of five blocks going quiet and filling in again as the next
seat answered. `Session.round_end_events` keeps every event since the position last stood outside
the start-player phases and empties the moment it leaves them. It is not a second transcript: the
whole game's events belong to the transcript, and this is the span the panel draws.

**And the board tells it once.** Each press comes back with the same round end one step further on,
so a board that told the sequence on every position wound the record back to the cap and walked the
neutral groups a second time over a board where they had already arrived. The round is what names a
telling — the Ship advances once, inside the sequence — so every pause of one round end reads the
same round and the next reads another.

#### The clock on the Box's question

Ten seconds, drawn as a line under the answers that runs out, and at zero the board presses the
Decline the engine is offering. The Box is the one question a round end asks of a seat that may
have nothing to think about, so a table waiting on somebody who decided ten seconds ago is what it
is for; who begins the next round is a real choice and carries no clock.

The press it makes is the same `decision_id` the button beside it carries, never one the page
assembled, so a position where declining is not on the table has no clock drawn at all. Two things
about it would have made it look right and be wrong: it starts when the block is actually told, not
when the board takes the position — the record lays out all five blocks from the first frame, so
the answers sit in the page for the whole of a thirteen-second telling — and its width is computed
from the moment it started rather than animated by a keyframe, because the panel is redrawn
whenever anything on the board renders and a keyframe would restart every time.

### Which hires are explicit, and for whom

Hiring is explicit in the UI: a building is taken on its card, in one of the turn's three hire
moments, and nothing else may take one. That is a design decision rather than a consequence of the
engine, because the engine takes a whole turn as one action and a hire is a field on it -- so the
board has to refuse the ways a turn can be reached that would make the hire on the player's behalf.

Two columns, because they are two different facts and they disagree almost everywhere they are
interesting. `is_explicit_hire` is the board's: whether a player must press Hire for this building
to be taken. `is_explicit_hire_player` is the turn player's: whether the tool under
`tools/turn_player/` can press that hire at all. The Bank was once "no" in both, for two unrelated
reasons; the first of them has gone and the second is now stale -- see below.

**AND THE SECOND COLUMN IS NOT ABOUT THE ENGINE.** The turn player mines for bugs by playing the way
a PERSON plays -- through the board, press by press, in the same windows and under the same rules,
of which explicit hiring is the clearest example. That is the whole point of it: a tool that reached
a turn by a shortcut the UI does not have would not be exercising the thing it is there to check,
and the faults it has found are nearly all gestures the board asks for and nobody had made.

A search is the opposite and should stay that way. It reads `legal_actions`, takes a whole turn as
ONE action -- the hire and the duty action simultaneous, which is the flattening the first half of
this document is about -- and never touches a press, a window or a card. So "the Scriptorium has no
press" is a statement about the UI path and nothing else: the engine offers those turns, a search
takes them, and a bot or a tree search is unaffected by every rule in this section. Neither column
says anything about what is legal; both say what has to be pressed, and only one of this
repository's readers presses anything.

| Building | is_explicit_hire | is_explicit_hire_player | Note |
| --- | --- | --- | --- |
| Chapel | **no** | yes | UI: unavoidable in 1 group |
| Chapter House | **no** | yes | UI: unavoidable in 1 group |
| Confession Box | yes | yes |  |
| Guild | yes | yes |  |
| Infirmary | yes | yes |  |
| Mint | yes | yes |  |
| Quarry | yes | yes |  |
| Well | yes | yes |  |
| Brewery | yes | yes |  |
| Cloisters | yes | **no** | player: hired by walking, not by a press |
| Dormitory | yes | yes |  |
| Grain Store | yes | yes |  |
| Indulgences | yes | yes |  |
| Library | yes | yes |  |
| Reliquary | yes | yes |  |
| Stone Yard | yes | yes |  |
| Bank | yes | **no** | player: the refusal is stale -- see below |
| Customs House | yes | **no** | player: the Customs House has no press |
| Inquisition | yes | yes |  |
| Kogge | yes | **no** | player: hired by walking, not by a press |
| Mill | **no** | yes | UI: unavoidable in 1 group |
| Pulpit | yes | yes |  |
| Scriptorium | yes | **no** | player: the Scriptorium has no press |
| Wagon Yard | yes | **no** | player: the Wagon Yard has no press |

**Both columns are generated, not written down.** `tools/audits/explicit_hire_audit.py` reads the
engine and writes `docs/audits/explicit_hire_audit.json`; re-run it with
`PYTHONPATH=. python3 tools/audits/explicit_hire_audit.py`. The counts are groups in the rule
corpus -- all 335 scenarios, 4,435 groups -- where every turn under everything a player has
answered hires or pays for the same building, which is the state in which making the move makes
the hire. They are not a measure of how often a player meets one: the Cloisters' figure is a
handful of scenarios enumerated many ways. The player column is read from the tool's own refusals -- `NOT_YET`
in `pressing.py` and the route pair -- rather than from a list kept here.

**Why a "no" in the first column is a no.** The Mill, the Chapter House and the Chapel are the
three the board still lets a turn hire without a press, because the engine offers no version of
those turns without the hire: the move the hire buys is the only move there is.

**AND THE BANK HAS LEFT THAT LIST**, from 21 groups to none. It was there because a turn could
hire a Bank inside the fields that recorded its substitution, so pressing the substitution made
the hire. The hire is a committed step now -- its own press, in all three windows -- and nothing
reaches a Bank without it. The Cloisters and the
Kogge were in that state and are refused now -- a sow carried by a building the seat has not got is
not a sow it is walking -- and the Infirmary was, until a duty value raised by a building nobody has
hired stopped counting.

**And why a "no" in the second is a no.** Four are answers the player has no press for at all, so it
refuses the whole turn by name: the Bank's silver, the Scriptorium, the Customs House and the Wagon
Yard. **THE BANK'S IS NOW STALE AND IS LEFT AS A FINDING RATHER THAN FIXED.** Its silver does have
a press: the hire fee is an ordinary hire payment and the substitution hangs under the same "choose
how to pay" question the owned Bank already used. Whether `pressing.py` can play those turns end to
end is a question for the turn player and not for this change, so the refusal stands until somebody
measures it. The other two are the route pair, hired by walking rather than by a press -- which is the gap
worth keeping in view, because those are the two turns the board is now strictest about and the two
nothing can exercise end to end.

**What the second column rests on.** The refusals are read from `pressing.py`, and the "yes" side is
measured where played games reach it -- Chapel, Mill, Mint, Quarry and Well all press through. The
rest follow the same code path, `_hire` having no per-building branch, which is an inference from
one function rather than twenty-four observations.

#### Where the Confession Box is hired, which is not in a turn

The board's three hire moments are a **turn's**: before the sow, after it and before the action,
and once the action is chosen. The Box is taken in the round end's own sequence, after the last
turn of the round, with nobody's turn running — so it is in none of them, and
`HIRED_OUTSIDE_A_TURN` says so. It sat in the end-of-turn window beside the Guild and the Library
for as long as the window existed, which is a true answer to "when can a hire of this still be
reached" only if the moments of a turn are the only moments there are; the board papered over it
with a map of one building written on the page.

A set rather than an absence, because "in no window" and "hired, and not in a turn" are different
claims — the first is what a building added to the catalogue and forgotten looks like, and the
guard that catches that is worth keeping. Nothing changes about what is legal: these sets are the
board's hint about when a hire is still worth making, and the engine holds no state for them.

And the card carries no hire press, because the panel is where its question is asked. Every other
card keeps its press and wears it grey where the hire cannot be made — the confirm's rule, which
this followed only after the fact that a press which is simply absent cannot say "not yet".

#### What is still planned

**The Merchant's wagon is waited on by a clock and not by its arrival.** The telling holds for the
wagon's own two numbers and continues; the intent was that the step resolve when the marker reaches
the next Duty tile, so a slow frame cannot leave the panel claiming a move that is still in flight.
Everything else the telling waits for resolves on the thing itself.

**The Alms figure appears rather than walking.** It was deferred deliberately and the step reads as
two things either way, but the walk from the abbey to the season's space is the movement the engine
already describes — `ALMS_SEASON_REWARD` carries `moved`, `from_pool: abbey`, `to_pool: alms_table`
and the running count, and with an empty abbey says `forfeited` with `reason: no_abbey_acolyte`.

A draw that throws used to be the third item here. It is done: the board watches for one and says
so on the note line. See the pitfalls below for what it took and why it is a watcher rather than a
catch.

## Recording a game, and watching one back

Every game the server deals is written down as it is played, and any of those files can be opened
again and watched a decision at a time. The two halves answer two different needs: **play, mark the
moments that looked wrong, and hand the file to somebody who can step straight to them**; and
**generate games in bulk and let a reader say which of them are worth opening at all**.

### What a file holds

One file per served game — `recordings/played/2026-12-17_143207_2p_seed4242.jsonl` — in JSON Lines,
so a game is written as it happens and can be read while it is still being played. `recordings/` is
gitignored. The folder keeps the newest fifty, and a game that passes fifty thousand lines stops
being written rather than filling a disk; the file up to that line is still a file worth having.

**The first line is the setup and the file stands alone on it.** A format version, the time, the
seat count, the seed, whether the timeline was the deterministic one, whether the game was resumed,
and the whole scenario. It also carries a digest of the rules the game was played under, which is
what lets a reader say *this was played under rules this checkout no longer has* instead of
replaying it into a different game and chasing a fault nobody caused.

**Two clocks on every line after it, because they answer different questions.** `n` says which
decision of the game this is — the one a person means by "at decision 14" — and `ms` says how long
after the game began it happened, which is the only way to tell a pause for thought from a press
that landed on the previous animation. Neither can be derived from the other.

**A recorder that cannot write does not refuse a turn.** One failure ends the recording and sets
its trouble; the game carries on. A disk filling up is not a reason to stop somebody's game, and
`Recording.off` is a real recorder that writes nothing, so nothing on the server branches on
whether a recording exists.

### The board's own side

A transcript says what the engine was *told*. It has no idea what was pressed, what the board was
showing when it was pressed, or what the board believed it was sending — and the faults worth
chasing live exactly there. So the board writes its own line beside the engine's: `pressed`, `sent`
(with what the board was showing — the duty, the slot, the tithe — beside the decision it sent),
`said` and `noted` for what reached the status and note lines, `ability_put_down`,
`price_put_down` and `sow_put_back` for a press or a walk the turn can no longer use, and
`draw_fell_over` for a draw that threw. A recording made before 30 December 2026 also says the
hire and the payments in `sent`, and writes `hire_put_down` for a hire the turn could no longer
use: a hire was carried by the turn then, and is a step of its own now. The reader still reads
both.

**The pair on one line is the whole diagnosis.** A decision id alone says what the engine got; what
the board was showing alone says what you were looking at. Neither catches a board that lit a card
in your colour and then sent a turn that hires nothing, which is why they are written together on
the press rather than reconstructed afterwards.

### Marking a moment

`m` opens a box, type, Return files it, Escape cancels. A mark carries the round, the seat, the
decision count it was made after, and what the status line was saying at the time, so
"at decision 14, the Chapel didn't take" is a thing somebody else can go and look at rather than
something they have to take on trust. Return on an empty box files a bare mark on purpose:
something has just gone wrong and you want it flagged before the moment slides, not a sentence
composed while the game waits.

### Reading a folder of them

`python3 tools/read_recordings.py [folder] [--quiet] [--strict]` walks a folder and says which
files are worth opening: marks first, because somebody chose to put them there, then the board's
own reports, then the ways a file itself cannot be trusted — half-written lines, a recording that
stopped early, and the rules stamp having moved. `--strict` answers non-zero when anything was
found, which is what makes generating games worth doing: nobody reads a report and everybody reads
a red build.

**Findings are found by name and never by matching prose.** The board writes a `kind` on every
event for exactly this reason: a reader going looking for "is not hired" inside a sentence would
stop finding them the day somebody improved the wording.

**And one finding is derived, which is the one worth having.** The board writes what it was
*showing* beside what it *sent*; the decision that follows carries the turn's own fields,
`hired_building_id` among them. A board showing a hire and a decision that does not carry it cannot
both be right — and neither side of that pair knows it alone, which is why nothing on the board can
report it and the reader can. The walk is done in file order, because the board writes its report
*before* the engine takes the decision: a turn the engine refused leaves a report with no decision
after it, which is the engine declining rather than the board lying and is not a finding, and a
press the player replaced with another is spent by the one that replaced it.

### Watching one back

The server can watch a recording instead of playing a game. `GET /recordings.json` lists what is on
disk, `POST /review` opens one, `GET /review.json` says where the watching stands and what was
marked in it, and `POST /seek` moves — `{"by": 1}`, `{"by": -1}` or `{"to": 14}`.

**Watching is not taking over, and the two are kept apart.** `decide` refuses while a review is
open, because a decision sent into a recording would be a new game sharing a prefix with the one
being watched, and a board that let that happen quietly would leave two games under one name.
Starting a game is how you take over, and it says so by being a different press. A review is also
not recorded: a recorder running through one would write a file of somebody watching, with a setup
it never played.

**The transcript is the truth and the position is a cache of it**, which is what makes a step back
possible at all: going anywhere is "play it again from the start and stop there". A step *forward*
is the one move the engine can make from where it already stands, and it is the move that happens
hundreds of times, so it is applied; everything else is replayed. If a replay ever landed on a
different board from the one that number had, every finding made while watching would be a finding
about the replay rather than about the game — so that is driven and compared rather than assumed.

**The page's transport sits above the board while a recording is open and nowhere else**: back,
play/pause, step, `3 / 41`, next mark, animations, and the file's name. A game being played has no
transport, because three controls that do nothing is not something this board needs more of. Play
takes one step at once and then keeps a two-second beat, so the press and the first move read as
one event — the same argument the sow's run-on makes about its own first acolyte — and the run ends
on the decision that ended it rather than on the beat after.

**Animations off is a switch on the question the board already asks.** Watching a game back is not
playing it, and a sequence that takes eight seconds is eight seconds out of a hundred. The switch
is folded into `lessMotion` beside the machine's own `prefers-reduced-motion` rather than tested
beside every caller: "should this move" had one home, and a second test is how the two come apart.
A record already being told lands at once when the switch goes off, by the Skip control's own
function, so there is no second way of finishing a telling.

### What this is not, and what is still open

It is **not a replacement for scenarios**. A recording is a game as it was played; a scenario is a
position chosen to demonstrate something, and the two are argued out under "Hand-written
scenarios" below.

**Nothing generates games yet.** The reader takes a folder and `recordings/generated/` is already
the name for one, but what fills it — random play, or search once there is any — is not built. That
is the other half of why the recorder exists.

## Playing a turn without a person

Every guard over the page asks it a question and reads the answer. That catches a great deal and
it cannot catch two things: a control that is never reachable, and a question the board asks with
nothing on screen to answer it. Both need a turn to be **played** — sown tile by tile, the duty
pressed, the answer given, the turn confirmed — and until `tools/turn_player/` that could only be
done by hand.

**The presses are derived from the offer.** Every turn arrives as the answers a player gives to
reach it, which is the same list the board narrows by, so one offer becomes a press list without
anything being scripted per duty: walk the route, press the box whose engine action matches, press
each ordination step, name the building, give each unit of an alms payment, confirm. That half is
pure and is tested like any other rule here; which element carries a gesture lives in one file
beside it.

**IT PLAYS AS A PERSON DOES, WHICH IS THE POINT.** Every press it makes is one the board asks a
player for, in the window the board asks it in -- so a hire is pressed on its card and never arrives
as a field on a turn. A search does not work that way and must not: it reads `legal_actions` and
takes a whole turn at once, with the hire and the duty action simultaneous. Both readers are right
for what they are, and the hire table under the round panel says which buildings each one can take.

**Getting anywhere is a search over legal moves.** `finding` walks the engine's own offers until a
position matches what is being looked for, so wherever it stops is a position the game reaches —
which is the difference between this and a scenario written to hold an interesting board. Seed
1111 reaches a Construct Building turn after fifteen decisions; that turn had never once been
played end to end before this existed.

**What it reports was a real fault first**: a press that found nothing, a duty the engine offers
and the board has no control for, every answer pressed with the board still holding several turns,
a turn made or recorded that is not the one pressed, a line left waiting on a reading that is not
coming, and a question asked with nothing marked to answer it. The last of those is the one worth
naming twice: "Construct Building — choose a building" over twelve buildings drawn alike was
invisible to every guard in this repository, because nothing was wrong. Something was missing.

**What it cannot press yet** is the Bank's silver, the three abilities that are a yes and nothing
more, a route hire — the Cloisters and the Kogge are hired by walking rather than by a press — and
the sow's own confirm, which is the gesture that ends a sow a seat may legitimately stop short of.
Each refuses its whole turn by name rather than being half-played, and a sweep prints the refusals,
which is the list of what to teach it next.

**The player can be wrong, and that is the failure it is least able to see.** Pressing Construct
Road lays one road: the board sets its count to 1 on that press and the line reads "roads laid
(1/2)" before anything else is touched. The player pressed the whole number on top, took a one-road
turn to (2/2), and the engine recorded the Road Engineer's two-road plan — reported as the board
making the wrong turn, when the board had narrowed correctly and the player had walked past the turn
it asked for. So what follows the action press is the roads AFTER the first. A tool that quietly
presses the wrong thing reports faults that are its own, which is worse than having no tool, because
it costs trust in the only check that plays a turn.

**A hire took the most thought**, because *when* a building may be taken is a window — before the
sow, before the action, at the end of the turn — and the offer does not carry it. The press is
placed where all but one of those windows opens and deferred to the end of the turn if its moment
has not come, which is also how a person plays it. Teaching it closed the single biggest gap: a
four-player sweep that skipped 173 turns for carrying a hire now skips none.

## Checking what the board SAYS, which nothing does yet

**PLANNED AND NOT BUILT.** This section is a plan, written down because the work was postponed
with the reasoning fresh. Everything below describes what should be built and why; the only parts
of it that exist today are named as existing. Pick it up from here.

### The subject

The line above the cards. It is the one piece of the board that explains itself in words -- what
duty action you are standing in, what it is worth, what is still to be pressed, how far the
counter has come, and what the turn will cost -- and it is composed from about a dozen different
authors depending on the position. `statusLine` chooses between them; `phaseLine` is where most of
them meet.

**THE SENTENCES WERE SETTLED WITH THE DESIGNER AND THE COUNTER ONES ARE WRITTEN DOWN AS TESTS.**
Four duty actions carry counters and their twenty-three states are asserted by
`test_the_taxation_line_says_which_step_it_is_on_and_how_far` and its three siblings in
`tests/action_board/test_action_board_v2_grid.py`. Drafting that table is what found two faults:
the ordination named no verb at all until a step was pressed -- "Ordination (DV 2) --  (0/2)",
with two spaces in the middle of it -- and money was printed in two places, the tile's own price
inside the head beside the duty value and the action's spending in a clause at the far end.

### What today's guards prove, and what they do not

Four kinds of check exist over this board, and none of them reads the line off the real page.

**Stubbed guards in node.** Most of what guards the line cuts a function out of the template as
text, pastes it into a Node script beside a hand-written reading, and compares the string that
comes back. That is what the twenty-three sentences above are. It checks the COMPOSER: given this
reading and these presses, the sentence reads so. It cannot see whether the reading ever arrives,
whether the sentence is drawn into the page, or whether the press that should produce it is
reachable. Every one of those guards stayed green through the ordination's missing verb, because
the composer was doing exactly what it was told.

**Engine guards over the corpus.** `tests/test_board_duty_payload.py` asks the engine what it
sends -- that a building's yield is one and a special activity's is one or two, measured across
320 scenarios. That is a claim about the game and it is the right place for it: the page adds
nothing up, so a table of sentences can be entirely right about the wording while the board tells
a player they are owed six wheat for one Well.

**The browser lane.** `tests/test_play_view_clicks.py` drives a real page in a real Chromium, with
`elementFromPoint` at the intended click centre, because `element.click()` bypasses hit-testing
and that is exactly how those bugs shipped green. It drives the OLDER play view, served by
`tools/play_server`, which takes a loaded scenario directly. Nothing of the kind exists for
board_v2.

**The turn player.** See the section above. It plays real turns on the real board_v2 page in a
browser, and it is the only thing here that does. It already reads the line: `setStatus` reports
every sentence it draws into the game's recording, and `watching` has one rule about it -- a line
left reading the waiting wording is a finding.

**So the gap is this**: nobody compares the line the real board draws against the sentence that
was agreed for that position.

### How the player module fits

`tools/turn_player/` has four parts and this work uses two of them.

**`driving` is the part that matters.** It is the one file that knows which element on the real
page carries which gesture, and it paces presses the way a hand does, because the board asks the
server for a reading after some presses and draws when it arrives. A UI test must press through
it rather than growing a second opinion about what to click -- that was the whole reason for
putting gestures in one place.

**`pressing` is the other.** It turns one offered turn into the presses that would make it,
derived from the engine's own answers rather than scripted duty by duty. That is how a row gets
from "a position where a seat has Fields and a Well" to "the line is showing": take the Produce
Wheat turn the position offers, ask `pressing` what to press, hand that to `driving`.

**`finding` is mostly not needed for this**, and that is worth being clear about because it is the
obvious thing to reach for. It walks the engine's offers until a position matches a pattern, which
is how you reach a position no fixture holds. For the status line the positions are already
written down as scenarios, so the board is stood directly on one and nothing is searched for.
`finding` stays the route for rows no scenario covers.

**`watching` does not fit the table, and thinking about why changed the plan.** It judges a played
turn and reports disagreements across hundreds of positions nobody wrote rows for, so it cannot
know what a line SHOULD say. But it can know what a line must never BE, and that half is more
valuable than the table: the line is never blank while a question is open, never carries a doubled
space, never prints a counter whose ceiling is nought, never leaves "reading the duty value"
standing after the reading has arrived. Those need no table at all and would have caught the
ordination's missing verb on the first sweep that reached an ordination.

### Standing the board on a position

**The board server can only start a game or resume a transcript today.** `tools/board_server`
holds a `Session`, and a Session is built either from a seed or from a stored transcript. There is
no way to say "open this position".

**A Session stands on a scenario file, and this was tried.** `Setup` carries a scenario dict, and
a `scenarios/*.json` file is nearly that dict already -- it needs its named `setup_file` deep
merged in (`_deep_merge`, which `load_scenario` uses for the same reason) and its config paths made
absolute, because the Session's loader resolves them from somewhere else. With those two things
done, `scenarios/produce_wheat_fields_and_well_001.json` comes up in the sow phase with Player One
acting and six turns offered. So the change is a `/start` that takes a scenario name: about fifteen
lines, plus a guard that a named scenario comes up in the position the file describes.

**The fixtures mostly exist.** There are 320 scenarios, written for the engine's own guards, and
they are the fixtures these tests need. Measured by asking the engine what reading each one
actually produces, batch 1 (below) has exactly four gaps: Produce Stone with the Stone Mason AND
the Quarry, Produce Stone with a second acolyte on the Stone Mason, Silversmith with a second
acolyte on the Engraver, and a payout the piety track cannot take. Each is a small edit to a
sibling file.

**AND A SCENARIO IS A POSITION ASSERTED INTO EXISTENCE.** See "Hand-written scenarios" below:
`load_scenario` validates the shape and never asks whether a sequence of legal turns could have
reached it. For a sentence that is acceptable -- what the line says about a position is a fact
about the drawing, not about how the game got there -- but it is the difference between this route
and `finding`, which stops only where the game really goes. A row that depends on the position
being REACHABLE, rather than merely drawable, belongs on a walk rather than on a fixture.

**A SCENARIO'S NAME IS NOT ITS CONTENT.** These files were written to exercise engine rules, so a
row often appears in a turn the filename does not advertise: the Infirmary's allocation raise shows
up in `allocation_chapter_house_two_second_targets_001`. A test must therefore name the scenario
AND the turn it presses, and a scenario written by hand for a row must be loaded and asked what it
offers before the row is written against it. That is how the four gaps above were found, and it is
what stops a fixture and a sentence drifting apart.

### The constraint that shapes all of it

**There is no browser on the development machine.** Playwright's Python package installs there,
but its browser download is blocked by the network and no system Chromium or Chrome is present. So
a real-browser test over board_v2 cannot be run while it is being written -- only CI's browser lane
can run it -- and writing a browser test nobody has watched pass is how the stubbed guards came to
be trusted in the first place.

**jsdom works there and was confirmed.** It loads the real built page, with its real DOM and real
handlers, and can be pointed at a real board server over http. That covers everything the stubs
miss: the reading arriving, the sentence being drawn into `#statusText` rather than returned by a
function, the counter filling because something was pressed, and the whole seam from engine to
server to page. What it cannot tell you is whether a control is visually reachable -- whether a
click lands on the element you think it does -- which is precisely what the browser lane and
`elementFromPoint` exist for.

### The plan, in order

1. **The board server opens a scenario.** Its own small change, with a guard that a named scenario
   comes up in the position the file describes. Nothing else is possible without it.
2. **One row, end to end, in jsdom.** The server on `produce_wheat_fields_and_well_001`, the real
   page loaded, the Produce Wheat turn pressed through `driving`, the sentence read out of the live
   DOM. One row, because every unknown is in the press sequence: whether the sow must be walked
   first, how the Produce tile is found when the wheel's deal is the seed's, and how long the
   reading takes to arrive. Once this runs, the rest are rows in a table.
3. **The invariants in the sweep.** The four above, in `watching`. They need no table, apply to
   every position a sweep reaches, and are the half most likely to find something nobody predicted.
4. **The rows, in batches.** On the scenarios that exist; the four missing fixtures written and
   verified against the engine when batch 1 reaches them.
5. **The same rows through a real browser in CI's lane**, written after jsdom has settled the press
   sequence, so that lane is a hit-testing check rather than a debugging exercise.

**AND THE STUBBED SENTENCES COME OUT AS THE UI ONES GO IN**, row for row. Two homes for one
sentence means the fast one stays green while the board breaks, which is the exact failure this
whole section is about. The engine-side yield guard and the registry check stay -- neither is a
claim about a string.

### The batches

Sixteen entries in `pilgrim/rules/duty_enhancements.py` change what a duty action does, and the
batches are grouped by where the change lands on the line rather than by building, because that is
what decides which part of the sentence is under test.

| batch | what it does to the line | sources |
| --- | --- | --- |
| 1 | adds to the payout: `3 wheat (+1 Well)` | Fields, Well, Stone Mason, Quarry, Vestry, Chapel, Engraver, Mint |
| 2 | raises the duty value in the head and the counter's denominator | Infirmary (allocation, ordination), Alms House (Give Alms), Road Engineer (Build Roads) |
| 3 | scales a batch-1 bonus, naming itself nowhere | Chapter House |
| 4 | changes the sentence without touching a number | Bank, Customs House, and the hire's own "In use this turn" line |

**Batch 1's sentences were drafted and asserted against the composer on a branch that was NOT
merged** -- `board/every-plus-one-source-on-the-line`, twenty-four rows of stubbed sentence tests
plus two guards. It was held back deliberately: the sentence rows are the thing this section
replaces, so merging them would have created the second home the plan is written to avoid.

**THE TWO GUARDS WORTH KEEPING WERE LIFTED OUT OF IT AND ARE ON MAIN.**
`test_a_buildings_yield_is_one_and_an_activitys_scales_with_its_acolytes` measures what the engine
sends across the corpus, and `test_the_lines_sources_are_the_engines_own_eight` holds
`_PAYING_ACTIONS` against the registry so a ninth source fails the day it arrives. **The rest of
that branch is what step 2 above should produce instead, read off the real page** -- so the
twenty-four sentences are not written down anywhere yet, and the table in this section plus the
four tests named at the top of it are where they are recorded until they are.

**Batch 2 carries two conditions worth their own rows**: the Infirmary's ordination raise applies
only when the wheat cost is paid, and the Alms House's ceiling is optional. **Batch 4 has no agreed
wording yet** and should not be asserted until it does.

### What is deliberately not here

The line is one of several things a UI test could read in the same run. Which tiles pulse, which
corner marks are live and which grey, and what the counters read are all in the same DOM at the
same moment -- and the hire-window check (does the board grey a card in exactly the windows
`HIRE_WINDOW_BUILDING_IDS` says it should?) comes almost free once the chain exists. It is not part
of this plan, and it is the obvious next thing to put through the same harness.

## When a sow is over, and who may end it

A sow ends when the hand is empty — except where it does not. The Cloisters lets a sow reach a tile
it puts nobody on by stepping **over** it, and that step is walked with the hand already empty. So
"nobody is left to put down" and "the sow is finished" are two facts rather than one, and the board
has to tell them apart at the exact moment the recording says another step is possible and the
position may say it is not.

**The recording is shared and the position is not.** The walk tree is built from recorded games and
keyed by the path walked to reach each node; the turns on offer come from the engine with the
position. Where a plain sow and a Cloisters sow pass through the same node, the tree says the sow
may continue and only the offers say who it may continue for. The board read the tree alone.

**Measured, that cost sixteen turns in two hundred.** A seat sowed its last Acolyte, the turn it
wanted was complete, and the line went on reading "Put one down where the sow may continue" with the
confirm dark. The next press a person would make — the duty action — was taken as that further step
instead. Nothing narrowed, the confirm did nothing, and the turn was lost. It hit produce, tithe,
taxation, allocation and construct alike, because the Cloisters step is reachable from almost
anywhere: at the position that was finally caught, **1,139 of the 1,286 turns on offer** were
Cloisters turns, in a game where nobody owned a Cloisters and nobody had hired one.

**The carrier is read off the walk, by the engine's own attribution.** A sow-route omission requires
a Cloisters modifier and a Cloisters route requires an omission — the transition refuses either
without the other — so `given_up` is the Cloisters' signature and no second field was added to find
it. This is the engine's `ATTRIBUTED` table saying out loud what the board then reads: "the walk
names which building carried it".

**And the hire that would pay for one happens before the sow.** The three hire moments of a turn are
before the sow, after it and before the action, and once the action is chosen; between the first
Acolyte lifted and the last one landing there is no moment at all, which `hireMoment()` says by
returning null. So a seat that began sowing without the Cloisters cannot come by one, and a board
holding that step open was holding open a step needing a building the seat had not got and could not
get.

**So the rule is in two halves, and both read facts the board already had.** The walk's own row in
the narrowing table drops a sow whose carrier is not the seat's — and drops nothing before an
Acolyte is lifted, because the hire is still to come. And the sow asks whether it ended on the step
it is standing on: where that step already finishes turns of its own and nobody here can carry it
further, it is over, and the crossing puts the walk **down** on that step. That second half is not
decoration. Moving the phase alone left a walk still running, and a walk left running owns the board
— the duty press went on being eaten from inside Action Selection.

**Who may end it is said by the node's own ids.** A step that already finishes turns is a step the
sow may end at, whether or not the build-time fold wrote a way past it, and the leaf the confirm
lands on is that node — as real an address as the one `skip` points at. Before this, a way past
existed only where the fold had written one, which it does onto the Cloisters step itself and never
onto the plain sow's own last step. So the seat that **could** continue had no way to stop: the
sentence "Use Cloisters, or confirm the sow" had been on this page since the step was wired and no
position could reach it.

**And only for the seat whose step the way onward is.** A seat without a Cloisters has nothing there
to decline — its sow is already over and the board crosses by itself — and an offer naming a
building it has not got would be the board asking which of two things it wants while holding only
one. A holder gets both, and the two paths that follow are the ones the rules describe: confirm, and
the sow ends where it stands; or step over a tile, and the pick-up question is asked — "Pick up one
of your Acolytes — or confirm, the sow is complete".

**A forced step is untouched.** A node no turn ends at is one the plain sow could not have stopped
at, so it stays compulsory. Both halves of that condition earn their place: without the ids the rule
walks past a forced step, and without the holding it takes the Cloisters' own step away from the
player who paid for it before sowing.

**What is still unproven.** No position in any sweep had a seat actually holding the Cloisters, so
the holder's side was driven by putting one in the acting seat's hands on the live page rather than
by playing a game that hired it. The engine-side path — hiring it in the before-sow window and then
walking with it — has not been played end to end, because the turn player cannot press a route hire
and cannot press the sow's own confirm. Those are the same piece of work, and until it is done a
sweep cannot reach a Cloisters holder's turn at all.

## A turn that cannot be taken: the acolyte shortage

> If, at the start of a player's turn, they have no acolytes in the city or on Duties and therefore
> cannot execute the move element of their turn, they must 'Oblate'. Either, move 1 acolyte from the
> abbey to the city, or, if the abbey is empty, move 1 serf from the village to the abbey, paying no
> grain. This ends their turn.

Until December 2026 the engine answered such a seat with an empty tuple. A reachability sweep over
the corpus found four positions where `legal_actions` offered nothing at all: one was game over and
correctly silent, and the other three were live seats the engine could not give a turn to. That
count is now one.

**The rule lives in `pilgrim/rules/shortage.py` and nowhere else.** `seat_is_short` is one number --
nothing anywhere on the nine mancala positions, which are the City and the eight Duty tiles, so the
rulebook's "no acolytes in the city or on Duties" needs no second reading. Committed acolytes do not
count and that is the rule rather than an oversight: a seat with four at the alms table still cannot
sow, so it IS short. `oblate_outcome` returns the one answer the rule settles on, and `apply_oblate`
performs it.

**It is the Ordination's two steps with the grain waived.** Ordain already moves a serf from the
village to the abbey; mission moves an acolyte from the abbey to the City; each costs a wheat. The
Oblate is those same two movements, chosen by the abbey rather than by the player, and free. The
"paying no grain" clause is the one that matters, because an ordination step refuses outright at
zero wheat and a seat in shortage is usually a seat with nothing.

### The seat chooses nothing, so nothing is offered

"Either ... or, if the abbey is empty" is a CONDITION AND NOT AN OFFER. An acolyte in the abbey must
be the one that moves, and only an empty abbey reaches the village. So the rule settles both halves
-- whether, and which -- and the first shape this was built in, an `OblateAction` the player
submitted, asked somebody to confirm an answer they had never given. It cost two presses for a turn
in which nothing was chosen.

**A seat that cannot sow now finds its turn already spent and the end of it waiting.** One press,
and it is the confirm. The press itself costs no code: `legal_actions` has always answered a
committed resolution with End Turn.

### Settled at the funnel, not at the boundaries

A turn is handed over in at least three places -- the ordinary advance in `pilgrim.rules.timing`,
the round end's First Player marker, and the start-player selection that follows it. Installing the
rule at each is the shape of bug `TurnProgress.hired_buildings` documents at length, where the next
boundary added is the one that forgets.

**Every one of them returns through `apply_action`, so the question is asked once, there.** A blank
`TurnProgress` and a seat that cannot sow is a turn that has just begun and cannot be taken. The
blank progress is the engine's own existing answer to "where did this turn start" -- see
`_untouched_turn` in `pilgrim.io.transcript` -- so no new fact was invented to carry it. And it
cannot fire twice on one turn, because the Oblate it applies leaves its own event behind and a turn
carrying an event is no longer blank.

### Two doors, and only one of them is reachable

A loaded position is handed a turn by nothing, so a scenario written with a short seat mid-turn
never passes the funnel. `legal_actions` still answers those with the `OblateAction`, through the
same `apply_oblate`. It is the only door such a position has, nothing reachable by play uses it, and
nothing in the game loses acolytes yet -- so **today every shortage is of that kind, and the rule is
unreachable through play.** It becomes live with the map, where actions can cost a seat its
acolytes.

### An empty abbey costs two turns

The serf lands in the ABBEY, not the City. So the seat still has nobody in the City or on a Duty and
is short again next turn -- when the abbey is no longer empty, so that turn moves the acolyte
onward. Two turns to recover from an empty abbey, one from a stocked one, and it is deliberate.

**The tempting bug is to be helpful and chain them into one**, which is why the guard plays a real
round rather than asserting the rule, and why a mutation that carries the serf all the way to the
City is one of the fourteen.

### Nobody to oblate with

The rulebook gives no branch for an empty abbey AND an empty village, because play is not expected
to reach it. The seat is skipped and still presses, so no position is ever left with nothing to
press. It is also, today, the ONLY shape the corpus contains: every one of the 222 seats with an
empty City and Duties has an empty abbey and village too.

### This ends their turn, and that is one line

Ending the turn means the resolution is committed and `turn_steps` then offers nothing. That is one
question at the top of `turn_steps` rather than a Library special case, so the conversions, the
Guild, the Pulpit, the modifier hires and both relocations go with it. `turn_was_an_oblate` reads
the answer off the turn's own event and stores nothing, for the reason given above.

**It also settles the Pulpit, which was briefly open.** The Pulpit's card is "Ordain one serf from
the village and move them to the abbey with no wheat cost" -- literally the empty-abbey Oblate, free
-- so while the Oblate was an action a seat could use the Pulpit first and then Oblate that acolyte
onward, turning the two-turn recovery into one. With the rule settled before the player can touch
anything, there is no window in which to do it.

### What the board is told

The board cannot infer an Oblate. A turn spent this way has no action pressed and no sow walked, and
absences are also what a turn spent some other way looks like. So `oblate_in_progress` reads the
outcome off the engine's `ACOLYTE_SHORTAGE` event, `/actions.json` carries it, and the page reads it
first in `endTurnWhyNot` -- before every test that starts from the leaf a walk reached, since an
Oblate turn has no sow in it at all.

The three sentences join the end-of-turn family, which is a generic press plus a reason clause, so
they do not repeat the press:

    the Oblate sent an Acolyte from your Abbey to the City    54
    the Oblate moved a serf from your Village to your Abbey   55
    the Oblate found nobody in your Abbey or Village          48

all inside the 57 characters of the longest line the board already publishes. The origins are named
rather than implied, ruled on in December 2026: the shorter forms lose nothing strictly, since a
serf can only come from the Village and an Acolyte can only reach the City from the Abbey on this
turn, but the player is being told why a turn vanished and the movement is the whole explanation.

### What it moved, and what that taught

Two turn-count pins rose by three -- the three previously-silent positions, and nothing else -- and
the route-modifier manifest moved the same three entries from zero offers to one. No legal turn
changed.

**Four guards elsewhere said "the next turn's record is blank" and meant "nothing of the turn that
ended survives".** Those were the same statement until this rule existed. The corpus is full of
placeholder second seats with no acolytes anywhere, so the rule spends their turns the moment they
arrive, and the new turn's record often holds that seat's own Oblate. Each is now asked of the actor
an event belongs to.

**And one CLI pin moved because a dead seat no longer stops the game.**
`taxation_merchant_resource_none_001` has such a seat, which previously had no legal action at all,
so a solved line stopped there and the Merchant never advanced -- the "none" that test checked was
partly an artefact of a game that could not continue. The claim was about the formatter, so it moved
to a scenario at the same Merchant position where both seats can play.

## An action that cannot be afforded: outnumbered with no silver

> A duty is read against the other seats on it. The strongest is worth two; a tie is worth one; a
> seat with fewer acolytes than the strongest is worth one AND pays a silver to act there.

`duty_strength` settles which of the three a seat is in and `duty_value_and_silver_cost` prices
it -- majority `(2, 0)`, parity `(1, 0)`, minority `(1, 1)`. `ensure_affordable_minority` refuses a
turn the seat cannot pay for, so the engine simply stops offering that tile's actions. **The tithe
branch sits outside that gate**, which matters for the wording: a seat priced out of a tile can
still take the counter drawn on it.

Reported from a game with a screenshot: a seat holding no silver, standing on tiles whose
pictures looked perfectly available and whose actions could not be taken, under a status line
that said only "Something in this turn is still to be chosen".

### Charcoal meant the wrong thing

The two large pictures under the wheel have a charcoal layer, and it meant *none of your Acolytes
are there*. Standing is **necessary and has never been sufficient**. A seat outnumbered on a tile
it is standing on owes a silver it may not hold; a resolution can also cost more than the seat
has. In both cases the engine offers those actions to somebody else and the cards went on glowing
in full colour over an action no press could reach -- the picture answering "are your people
there" while looking like it answers "may you take this".

**Every reason reaches the board the same way: no offered turn names this tile with this
resolution.** So `actionIsOffered` asks that one question and the card draws the absence, rather
than the board keeping a second copy of the rules that decide it. Per card and not per tile,
because the two are different actions and nothing says they must be refused together -- the
minority cost closes both at once, the next reason need not.

Narrowed by the sow and nothing after it. "May I act here" is asked of every tile at once, so
narrowing by the chosen tile would find every OTHER tile unoffered the moment one was framed.

**Found a case nobody had reported**, on a served board at Give Alms: the seat stood on the tile,
Alms was offered, Donate Building was not, and both cards glowed. That is the same bug from a
cause that has nothing to do with silver, which is the argument for asking the offers rather than
the rule.

### Saying why needs a reading that did not exist

The grey says *you cannot take this* and cannot say why, and the commonest why is one the player
can act on. Working it out on the board was not an option: strength is a comparison of acolytes
made after the sow, and a copy of `duty_strength` on the page is the copy that drifts.

**`duty_value_for_action` answers for one OFFERED turn, and a withheld turn has no id to ask it
with** -- which is exactly the case needing explanation. `capture_duty` refuses a tithe turn by
design, so there was nothing to borrow either.

`standing_after_sow` closes that. It takes a turn the engine **is** offering, walks that turn's
sow once through the same helper resolution walks, and then varies only the duty and the
resolution from tile to tile. Nothing about the sow is invented to answer a question about a
tile. It reports every resolution the tile carries, because Taxation reads its strength through
the Customs House helper where the others compare acolytes directly -- one resolution standing in
for the rest would be a guess on the one tile where it differs. Tiles the sow leaves empty are
absent rather than present and zeroed: a tile you do not stand on is not a refusal.

`/standing.json` carries it on `/duty.json`'s terms -- derived, wanted by one caller at one
moment, never worth hanging on the offers -- and the board asks once per sow rather than from
`render`. **The seat's silver is published beside the price** so "can this be paid" is one
comparison with one pair of numbers, instead of the board finding the purse itself and two
readings a beat apart disagreeing about a refusal on screen.

### What the line says

**Superseded on 30 December 2026 -- see "Every closed duty action is named" below.** The
reading this section describes is still what answers; the sentence, the moment it is said and
the function that said it are not. Kept because the reasoning about the reading stands.

> Outnumbered where your Acolytes stand, and no Silver to pay the cost — take a Tithe

It names the Tithe because that is what the tile still offers. It goes **under the press's own
refusal** -- that describes the gesture just made, this describes the tile being read -- and it
follows the framed duty, the way every other duty line does. It is said only when EVERY
resolution the tile carries is priced beyond the purse: a tile with one action still open is not
closed, and saying so over a live picture would be worse than the silence it replaces.

**A tile with none of this seat's Acolytes on it is not this.** It is not a refusal at all,
`/standing.json` does not report it, and its line is untouched.

### What it cost

Seven guards on the board and five on the engine seam -- four for the charcoal, eight for the
reason -- and twenty mutants against them across two probes, all dead.

Two of those mutants survived their first run and **both were holes in the new guards rather than
in the code**. One was a strength test no reachable position could tell apart from the purse test,
since only a minority is ever priced: it matters because *Outnumbered* is the word on the line and
only the strength makes it true, so the guard now feeds a parity resolution priced beyond the seat
and asserts the sentence is withheld. The other was a standing count that read 1 on every tile the
sweep reached, so a hard-wired 1 passed unseen; that sweep now walks every distinct sow rather than
the first offer.

### And then the press disagreed with the picture

Everything above is about the CARD. The press was left as it was, and that is the whole of the
next fault: **a charcoal card could still be pressed.** The seal lit, the slot was written, the
confirm stayed dark, and the board said two things at once about the same box -- refused in the
picture, accepted by the gesture.

There are two questions here and they are not the same size.

`takeable` asks about the TILE: are this seat's Acolytes here, and is it the phase in which
actions are chosen. `actionIsOffered` asks about the BOX: is the engine offering this tile with
this resolution. **Only the card was asking both.** The press asked the tile question alone, which
was the whole answer back when standing was the only way an action could close, and nothing made
it ask again once that stopped being true.

| asked by | what it asked | what it should ask |
| --- | --- | --- |
| the card's charcoal | the tile **and** the box | both -- it was right |
| the press (`pickAction`, `select`) | the tile | both |
| the cell and frame sweeps in `markChosen` | the tile | **the tile, and only the tile** |

The third row is not an oversight and must not be tidied into the others. Those sweeps grey the
ring tile and the frame under it, and they answer *are your people here* -- which is a fact about
the tile and is true or false for both of its actions at once. The two large pictures are the
per-box drawing. Greying a whole tile because one of its two actions is unoffered would say
something false about the other one.

`ordCanTake` had already written the rule this breaks, in its own comment, one fault earlier: **a
box that refuses and a box that looks refused can never be two different sets.** The ordination
work obeyed it for steps and left the sentence sitting over a board that did not obey it for
actions.

**`boxTakeable(duty, slot)` is the two questions asked once**, and the card and the press both
ask it by name rather than composing it. Standing is still asked first and is still the whole answer outside
Action Selection, where the engine offers no action anywhere and a rule that asked the offers
alone would charcoal every card the moment Acolytes were lifted.

#### The cache, which is the risk the change carries

`offeredActionKeys` walks every reachable turn. Measured across eight hunted positions the walk
reaches 34 turns out of 174 live offers and costs between 0.36 ms and 1.84 ms; at the blocked
position used for the UI checks it is 10 turns and 0.015 ms. Two cards ask the rule per frame, so
uncached that is up to about 4 ms of walking on a frame -- and `drawGrid` rebuilds every plate on
every slider event, so a drag pays it again on each one.

That is the smaller half of the reason. The first version of this passed the offers map in as an
argument, which is a caller remembering to hand the right thing to the right function -- **the
shape of fault the whole change exists to remove.** Keeping the walk in `offeredNow` is what let
the argument go, and it leaves the rule cheap enough that a future sweep can ask it without
anyone having to think about where the map comes from.

It is dropped whenever its answer could have moved: when the position is replaced, and when the
sow steps. The second is the one worth stating, because **stepping the sow changes which turns are
reachable while `LIVE_TURN` stays the very same array** -- a cache keyed on the position alone
would be stale and look fresh.

#### A refusal that says nothing is worse than one that selects

Three of the reasons already had words, and they reached the screen only because the press was
allowed through and the line then described what had been chosen. "Donate Building — you have no
buildings to donate" is a sentence about a slot that had been set. Refusing the press without
carrying the reason across would have traded a false selection for a **silent** one, and a control
that does nothing and says nothing is indistinguishable from a dead one.

So `boxRefusal` answers the second half in the same one place: the outnumbered reading first,
then the box's own words where they are true, then `%s is not something this turn can do`, which
names the action when nothing more specific is known. A refused press frames the tile, writes
nothing, lights nothing, and says why.

#### What it cost

Three existing guards pinned the old split spelling and were **rewritten to pin the shared rule
rather than loosened** -- the one that had asserted the card asks the offers now asserts that the
card does NOT reach past `boxTakeable` into one of its parts, which is the behaviour that came
apart. Two new guards: one for the cache, one for the wordings. Nine mutants, all dead.

Driven by clicking on the generated page, at a measured blocked position and across ten hunted
ones: every blocked box pressed, nothing selected anywhere, an ordinary tile still selects and
advances its line, and the donate wording intact where it was true. Read in the pixels.

### Every closed duty action is named

**30 December 2026.** Read from a game: a seat stood on Allocation with nobody to relocate, and
the line said `Allocation is not something this turn can do`. That sentence is the absence read
back to the player who has just found it, and it was what `boxRefusal` said for every cause but
three -- the three being a list written on the page.

**The seam moved, in the direction every other one has.** Which lack stopped an action is a
fact about the game, so the engine names it and the board words it, as a building's refusal
reasons are named on the wire and worded on the card:

- `duty_action_refusal(state, config, player=, resolution=, silver_owed=, duty_value=,
  bank_in_hand=)` returns a name from `DUTY_ACTION_REFUSALS` in `pilgrim/rules/duties.py`, or
  one of the three an ordination step has always had, or `None`. It asks what the enumeration
  asks, of the same helpers -- `legal_allocation_moves`, the donation list, the market's
  candidates, `ways_to_pay` -- and restates nothing one of those already decides.
- **It answers WHY and never WHETHER.** Whether an action is open is what `legal_actions`
  offers. A name is asked for only where an action is absent, and
  `tests/test_duty_action_refusals.py` holds the two to each other over every saved position:
  named if and only if not offered. That guard is what would notice the rule being changed in
  one place and not the other.
- **Twice, at two costs.** With `silver_owed=0` it is a fact about what the seat holds, true
  wherever the sow ends: `duty_actions` on each row of the seats payload, only the closed ones
  written. With the tile's cost it is the tile's answer: `refusal` on each resolution of
  `standing_after_sow`. A seat that cannot pay the cost is `outnumbered_no_silver` whatever
  else it lacks; one that can pay and then has too little left for the action is
  `outnumbered_leaves_too_little` -- found by asking again at no cost.
- **An ordination carries rows.** `steps` on its reading is one row per count of ordains and
  missions taken, each saying why either step cannot be the next: `duty_value_spent`,
  `wheat_spent`, or the people as the steps taken have left them. The first row is the answer
  before anything is pressed.

**On the page, one question.** `boxClosure(duty, slot)` returns `null` for an open box and the
engine's name for a closed one. Where the seat stands it is the offers that say closed, and the
tile's reading that says why; anywhere else, and before the sow, it is what the seat holds. The
mark under the tile, the picture above it and the sentence on the line all ask it, which is the
rule the ordination work stated -- a box that looks refused, a box that refuses and a box that
says why can never be three different sets -- kept for every duty. `closedSaid` words the name
through `GEO.refusals`; a name with no wording, and a closure with no name (`UNNAMED`), fall
back to the one sentence that is true of every refusal.

**And three things that were stale are put down.**

- *The refusal.* `PRESS_REFUSED` was cleared by one path, a duty action being taken.
  `putTheRefusalDown` is called by `takeThePosition` and by a click listener on the document's
  capture phase, which redraws the line alone.
- *Where the seat stands.* `STANDING` was the one reading `forgetTheReadings` did not forget. It
  is emptied there now, and counted (`STANDING_FOR`) so an answer already on its way does not
  land in the new position under the old one's key.
- *A choice nobody made.* `lookAtDuty` chose the one action of a one-action duty wherever the
  seat stood; it asks `boxTakeable` first. A turn that read as past its duty action with
  nothing chosen is what greyed every hire's mark.

**And the reading redraws the line alone.** `askStanding` called `render()` when its answer
landed, which takes down whatever card is being read -- and a building just hired says `In
effect for the rest of this turn` on its card until the next press. That went unseen while the
reading was fetched once and kept; asked again after every step, it wiped the card a beat
after each hire. Nothing but the line can change when a reading lands: whether a box is closed
is the offers' and the holdings' to say at once, and the engine guard holds the one place they
could differ -- an ordination's first row against what the seat was told before the sow.

**What it cost.** `outnumberedLine`, `outnumberedHere` and `ordLackSaid` are gone, and with them
five lines of wording. Two guards that pinned `if (!takeable(S.duty)) return;` by its spelling
were rewritten to hold the branch -- it comes first, costs nothing and ends in a return -- and
two that drove `outnumberedHere` were replaced by the closure's own.

### And three places the board showed something it did not say

**30 December 2026**, all three on the page and none in the engine.

- **A duty's name greys with its marks.** A tile shows the duty's name while nobody is choosing
  between its actions, and the name stood in full colour over actions that were closed.
  `dutyShut(slug)` asks `boxClosure` of every action the duty carries -- an ACTION, so a
  one-action duty's empty second frame cannot keep a name lit and a duty with nothing built
  cannot grey one -- and `markDutyNames` marks the plate `shut`. The grey is the marks' own
  filter, on the lettered name and the gilded one; the tithe's frame is skipped before the
  mark is made, as it is for the name.
- **A fee being asked is on the line.** `hirePayAsk()` already answered which stocks to frame;
  `hirePayLine()` words the same answer, and `phaseLine` says it under a press's refusal and
  over everything else. `feeIsTheBanks` decides whose doing the silver is, so the wildcard's
  silver is never called the Bank's. The wording is `hirePayAsk`, `hirePayOr` and
  `hirePayWith` in `geometry.py`.
- **The hand holds the Cloisters' figure and is not numbered.** `handOnStatus` returns
  `{held, caption}`: the seat's own figures and one more where `sowExtraToCome()` finds a
  figure being taken back somewhere ahead on the walk, under `GEO.lines.inHand` -- the caption
  allocation's hand always had, and now the only one. With nobody to show it returns null:
  the sow may still be asking (a figure is being taken back) and there is no hand to draw.
  Every figure is an ordinary one; the paler look stays the Scriptorium's. The Cloisters' two
  sentences in `SOW_ASKS` were reworded with it.

### A trade is asked on the counters

**31 December 2026.** The four buildings that trade -- `TRADE_BUILDING_IDS` in
`pilgrim/rules/buildings.py`, held to `GEO.tradeBuildings` by a guard -- had a row of buttons
on the card and their hire's fee inside the trade. Both are gone.

**The engine, three additions and one correction.**

- `turn_steps(..., hires_for_the_turn=True)` also offers the HIRE of a trading building as a
  `BuildingActivationStep`, one per way of paying that leaves something to trade. The older
  conversion from a hired source is still offered beside it and is what a recording replays.
  After the hire, `_hired_by_a_step_this_turn` answers yes -- read off `hired_buildings` and
  `used_buildings` together, because for these four a name in `used_buildings` means the trade
  is made -- so every conversion is then offered from `own_active` with nothing to pay.
- `BuildingConversionStep.bank_replaced_resource` names goods the Bank's silver was handed
  over for. `_sale_paid_in_the_banks_silver` decides it from the rate: a sale that comes to
  nothing is not offered.
- `conversion_step_trade(state, config, step)` returns `{gives, gets, bank}` by applying the
  step. `capture_step_trades` projects it and the server joins it onto the step as `trade`,
  beside `moves`.
- `_the_banks_transaction_is_spent` reads the Bank's own payment event as well as a hire it
  paid for. `building_ability_in_turn` no longer calls a trading building spent by its hire.

**The page.** `S.trade = {building, gets, amount}` beside `S.step`, which lost its direction
and amount. The corner takes a card on the market as it takes any other; `sendTheStep`
remembers that a trade follows, and `goOnToTheTrade` -- run where a decision's answer is
taken, after the position is drawn -- puts the card back on screen and opens it. For a card
in hand `takeStepOf` goes to `openTheTrade` directly.

- `tradeAsk()` is the question: of the card on screen, by the column that is playing, from
  the conversions a building IN HAND offers. `oneTrade` sorts the Brewery from the rest.
- One trade with one way to pay goes at once. One trade with two ways frames the stocks that
  could pay (`tradeWants`) and a press sends it. Many trades are pressed up: `tradeAfterPress`
  allows one more of the stock being gathered where some trade on offer brings in that many,
  and one back on the stock being handed over; `tradeToSend` is what the Confirm sends.
- `PAYMENTS` has a fourth entry, between the fee and the Bank. `tradeLine` is said under a
  fee and over a card's relocation; `confirmable`, `confirmCue` and `advancePhase` each ask
  about a trade first.
- A capture listener puts the trade down on a press anywhere but `TRADE_KEEPS`. A trade has
  no moment of the turn to pass, so nothing else would.

`drawStepPresses` and the six functions it used are removed, with their styling and their
ten lines of wording.

### The cards, played one at a time

**31 December 2026.** Every building was put in a seat's hand and its card pressed through a
turn on a served board. Five things came of it, all on the page and none in the engine; the
record of each is in `ui/board_v2/docs/buildings_brief.md`.

**A card's question is answered wherever in the turn it is asked.** The Library asks after the
turn is resolved, and a tile reached a card's question only through the sow's own click --
which asks nothing once the sow is walked. Its eight tiles lit and each press was read as a
look, so the building could not be used at all. `pickDuty` hands an open question (`MOVE`) the
press first. The Abbey is the ninth answer and the one place off the wheel: it lights in the
acting seat's column from `S.offers`, and the column is drawn again when a question opens, is
answered or is put down (`drawTheAbbeysOffer`), because `sowDraw()` draws the wheel alone.

**The end of a served turn is a moment of its own.** A taken turn comes back as a new position
with nothing lifted and no slot chosen, and `hireMoment()` read exactly those -- so with only
the end of the turn left to confirm the board answered "before the sow". `LIVE_END`, the
engine's own end-of-turn offer, says where the turn stands. And there the window IS what the
engine offers (`windowOpenNow`): before a turn is taken the engine offers every hire the turn
may still make and the board has to say which moment it is in; once it is taken, what is on
offer is what may be hired. The published moments name three buildings for the end of a turn
and the engine offers the four that trade as well -- a disagreement the board no longer sits
on, and one that is still open on the engine's side. The line there reads `Confirm End of
Turn, or use a building` (or hire, or either) when something is on offer.

**A held card's bolt asks the card's moments too.** A holder's bolt was lit for as long as the
engine offered its step, and the engine offers a start-of-turn step until the whole turn is
sent: it is told nothing of a sow the board is still walking. So a held Dormitory's and a held
Inquisition's bolt stayed lit with the acolytes down. `closedByTheSow` shuts a held card whose
last published moment is before the sow once `S.lifted` says the sow has begun; no other held
card is touched.

**The two passive buildings are drawn by two questions.** `carriedHere` darkens this seat's
figures on the Taxation tile for as long as a Customs House is in play, and on every duty tile
once Taxation is the answer. `ghostedHere` stands a Scriptorium's extra acolyte on every duty
tile the seat occupies that the Customs House is not carrying -- a tile is dark or ghosted and
never both. That is the engine's own resolution, measured: a Taxation with both buildings
leaves exactly what the Customs House alone leaves, and every other duty exactly what the
Scriptorium alone leaves. The darker robe is a temporary figure, to be exchanged for an
acolyte drawn for the purpose.

**And the last three hires are paid at the press -- 1 January 2027.** A Dormitory, an
Inquisition and a Library from a hired source were one step that paid the fee and named the
place, so at a board the fee waited on the place. The engine offers the hire alone as well
(`_legal_relocation_building_hire_steps`), exactly as it does for the four that trade, and the
building is then in hand with its moves a holder's. The board takes the hire on its own where
one stands on its own (`takingStepsOn`) and goes on to the question when the position comes
back (`goOnToTheMove`). The step that pays and moves in one is still offered and accepted, so
a recording replays as it was written.

**And three smaller ones.** A fee nobody at the table receives goes "to the supply", where
the card said "to the bank" beside a building called the Bank. The Dormitory's question reads
"One Acolyte may return to the City from a Duty tile". And the Mill and the Bank at an
Ordination were ruled again and needed nothing built: the Mill frees a step for each wheat
held, up to two, and the Bank pays the steps the Mill does not cover, which is `Price` in
`pilgrim/rules/payment.py` as it stood.

**The building card was laid out again on 2 January 2027.** It fills the round panel: the name
at the top, the building's sentence at the panel's own line size above a rule, and a foot of
two rows — `Hire cost:` with the resource's icon (or how the card stands), over `Build cost:`
with one stone for each one owed. A sentence carries marks: a duty action's icon before its
name and a resource's icon after the number that counts it. `configs/buildings.json` still
writes `{wheat}` for a resource and plain words for an action; `_marked` in the generator
decides which words are marks and `drawMarked` on the page draws them, so the page names no
resource. `fillBuildingCard` fills the card and the probe that measures whether any card would
overflow, so the two cannot come apart. A fee nobody at the table receives no longer names the
supply; the Wagon Yard's card says "Cannot be hired" (`notForHire`, read from the payload's
`not_hired_at_all`); the Confession Box's price says when. The engine's description of a Wagon
Yard the seat does not hold was corrected the same day: `building_ability_source` answers
`unavailable` with `BuildingAbilityReason.NOT_HIRED_AT_ALL` and no price, where it used to
describe a hire at the Merchant's price that the transition never offered. A picture filed under
`ui/board_v2/buildings/pictures/` stands behind its building's card (`bundled_pictures`), and a
card with none is laid out the same way on its own ground.

## How the board narrows: the seam, before and after

The board's whole method is narrowing — filter the engine's offers by what has been answered and
light the confirm when one is left. That method was right from the start and the way it was wired
was not. Nine steps of work rebuilt the join; this section is what it used to be, what was wrong
with it, and what it is now, because the old shape is still the thing most of this repository's
history is written against.

### How it worked before

`/actions.json` sent each offered turn as the engine's own **fields**: `origin`, `route`,
`selected_duty`, `resolution`, `hire_payments`, `allocation_moves`, thirty-five of them on one
value. The page took those fields and dressed them into something it could compare —
`answersFromFields`, `allocNetOf`, `allocPairsOf` — and then narrowed with `liveStillOffered`, a
chain of thirteen hand-written clauses, one per question, each carrying its own idea of what
counted as a match.

Around that chain, four more things were true:

- **The walk was matched by parsing node ids.** A node's id is the decisions taken to reach it, so
  the page took the id apart to work out which turns a walk had reached. An id it could not parse —
  a Cloisters leaf ending in `|<tile>`, a Dormitory stage starting `r2:` — made it skip the route
  filter altogether and keep every turn on the board.
- **The hire was painted and never carried.** `takeHireOf` wrote the viewer's seat into the row,
  the card took their colour, the terms line stopped offering a price — and `HIRED` appeared in no
  clause of the filter. The board asked, showed the answer, and threw it away.
- **Eight of the engine's questions had no row at all**: the hire, what pays for it, which building
  is donated, what is built, and the Bank, the Wagon Yard, the Scriptorium and the Customs House.
  A ninth had a row that matched too loosely — an ordination was matched by the KIND of step its
  box drew, so two ordains and three ordains were one answer.
- **`LEGAL.turn_step` was never read.** A committed building step — a conversion at the Grain
  Store, a workforce move at the Pulpit — could be offered and the board could not send it.

### What was wrong with it

The symptom a player met was **a dark confirm with nothing on screen saying why**. Every question
the board could ask had been answered and the turn still was not one of the engine's, because two
or more offers agreed on everything the board carried and differed in something it did not.
Measured over the scenario corpus at the time: 3,652 answer-sets the board could reach and **841 of
them, 23 per cent, naming more than one turn**.

Underneath that were four faults of shape rather than of behaviour.

**A fact had two homes.** Every dressing in the page was an interpretation of an engine field, and
every interpretation was a rule living on the wrong side of the seam. The page's idea of what an
arrangement *was* and the engine's `allocation_outcome` agreed right up until the day one of them
moved.

**A question cost a clause.** Adding one meant threading a fourteenth condition into a function
that already had thirteen, each with its own matching rule inline, and no one place that said what
the questions were.

**Some turns could not be separated by any gesture.** The engine offered two spellings of one sow —
`0->1` and `1->0` leave the board identically — so a pair of offers could differ in nothing a
player can do. 962 of them, across both corpora.

**And some could not be reached at all.** An ordination mixing `ordain` and `mission` steps matched
no press, because a box named one kind and the whole turn had to be that kind.

### How it works now

**The engine keeps one spelling per sow.** `one_spelling_per_outcome` keys a route variant on the
multiset of its placements rather than their order, and `walks_reaching` answers the inverse: every
walk that lands on a given set of placements. So a player clicking tiles in another order still
arrives at the offer the engine kept, and the 962 second spellings are gone.

**`pilgrim/io/board/offers.py` is the answer sheet.** It publishes, for each offered turn, the
things a player *says* to reach it: **18 answers over 25 fields**, with the other 10 fields
attributed — each named with the answer it follows from and the reason, held against the corpus by
a guard. Beside the answers it publishes the **questions**: a label and whether the answer may be
"none". A question's name is a fact about the game, so the page does not spell one.

**A whole turn arrives as its answers and nothing else.** The raw fields are gone from
`/actions.json`; what rides with the answers is one derived number, `allocation_cost`, because what
an arrangement cost in moves does not follow from where the acolytes ended up — 100 of the corpus's
2,196 arrangements spend more moves than their outcome lifts. `Session.legal()` is untouched and
still fills each decision's stored fields, which the translation of an older transcript reads.

**The board narrows by one table.** `ASKS` is eighteen rows: a question, where its answer is read
from, and how it is matched. The filter is a loop over that table and nothing else, so **a question
added to the board is a row**. Three match modes, each because the game says so: **exact**, for
most of them; **whole**, for the two compared entire, because an untouched arrangement and an
untouched payment each match no turn the engine makes and a row answering zero rather than nothing
would filter the question away before it was asked; and **accumulating**, for the answers held as a
multiset while they are pressed a piece at a time — taxation's step II, an ordination's steps and a
hire's payments. Two more are pressed up and then matched exactly, a construct's roads and the
Bank's silver, because the count is the whole answer rather than a prefix of one.

**The walk is matched through the tree by ids the engine put there.** Every node of a recorded tree
carries the ids of the offers whose walk ends there, so the page follows `next` and `skip` and
never reads an id's text.

**Every question has a control**, and where the offers still disagree about one the status line
names it. The live-question rule is written once: a question is asked while the offers still
standing disagree about it; where they agree nothing is asked and the answer is implied; and an
unpressed control stands for "none" only where not-doing-it is among the live values — measured
against the turns the player's own presses leave standing, because judging the five such questions
against each other is circular.

**Committed steps are read and sent**, narrowed by a table of their own, and **a turn survives one**:
a conversion moves the position and leaves the player standing in the same turn, so their answers
are applied again to whatever it now offers.

### What that solved, in numbers

| | before | after |
|---|---|---|
| offers no sequence of presses can separate (top-level corpus) | 405 | **0** |
| second spellings of one sow | 962 | 0 |
| turns no press can reach | 358 | 323, all waiting on the map |
| `/actions.json` at a 10,760-offer position | 26.74 MB | 11.20 MB |

The ladder down from 405 was measured rung by rung and is in
`board_engine_seam_review_and_plan.md`: the hire takes it to 409 — **up**, because a turn that
declines a hire and its hired twin differ in the hire and nothing else — then the hire's payment to
119, the ordination's steps to 105, the donated building, what is built and the roads to 43, and the
Bank, the Scriptorium and the Wagon Yard to zero. The Customs House settles nothing and is carried
anyway, because the invariant is that every answer is *askable*, not that every answer happens to be
the last difference in this corpus.

What remains unreachable is 255 `build_roads_deferred` and 68
`construct_building_and_road_deferred`, and both wait on the map rather than on anything at the
seam: no box names either resolution. The turn player reports the same two from the other end and
reports nothing else — a 200-turn sweep over eight seeds finds `not_wired` on Build Roads, because
both of its boxes carry no engine action at all, and `no_control` on the combined
construct-and-road, because no box names that resolution. Those two are the whole of the board's own
open list, and a sweep that printed anything else was printing something new.

### The rule that came out of it

**Carrying an answer can open a dead end as well as close one.** Four of the nine steps added a
control that could be pressed into a state no offer holds — a third ordination step where the
longest turn takes two, a payment for a hire the chosen box cannot use, a road past the longest
plan, a silver past the largest substitution. Each is closed the same way: **the press is refused
rather than the state mended afterwards**, and where a press has already been made and a later one
contradicts it, `reconcileHire` puts the earlier one down. Any new control should be read for what
it can say that no turn on offer says.

**And a published fact is about the position it was published for.** The engine publishes each
ordination step's refusal with the seat — no wheat, an empty village, an empty abbey — and the board
greyed the step and said which lack stopped it, which is right at the moment the turn opens and
wrong one press later. The rule says in so many words that a Mission may send out "an acolyte who
has been ordained from the village in the same turn", so an Abbey that was empty when the turn began
is not an answer about the turn. The board was refusing a press the engine was offering, and a turn
that ordained and then sent that same acolyte out came back as a plain ordain. The fix is the same
sentence as the sow's: **once a turn is under way the turns still standing are the authority**, and
the published fact answers only before an answer is given, which is the moment it was published for.
Anything the engine hands the board with a position should be read for whether it is a fact about
the position or a fact about the turn.

## Hand-written scenarios

There are two corpora, both written by hand as JSON.

`scenarios/*.json` is the rule corpus: three hundred and twenty small positions, each named after
the thing it pins — `cloisters_active_skip_duty_tile_001`, `wagon_yard_cannot_target_self_001`,
`taxation_parity_not_bonus_001`. Each exists so that one rule can be driven in isolation.

`scenarios/playtest/*.json` is the board's corpus, and it is small: nine positions, one per thing
the board needs to be able to show. `cloisters_loop_2p`, `kogge_and_cloisters_2p`, `dormitory_2p`,
`library_2p`, `movement_2p` and so on. A scenario owns its buildings — nothing is hired in the
recordings — which is why a building that is not in a scenario cannot be demonstrated at all, and
why "which scenario do I load to test this?" is a real question with a non-obvious answer.

`load_scenario()` validates them: the structure, the player count, the workforce shape, the
building state via `validate_building_state`. What it does **not** check is whether the position
could have arisen from play. A scenario is a state asserted into existence, not a state the engine
produced, so it can be internally consistent and still be somewhere no sequence of legal turns
reaches — resources that no income would have given you, a building live in a round where it would
not yet be, a board whose acolyte distribution implies a turn nobody could have taken.

This is the honest explanation for the inconsistencies that show up when playing with the board.
They are not usually engine bugs and not usually board bugs. They are the seams of a hand-built
position, and they appear most readily where two hand-built things are shown side by side: the
building card stack from one recording, the turn tree from another, each of a different game.

## Why there is no scenario generator, and what one would take

There is no generator. `setup_sow_generated_like_001.json` is named for the shape a generated
scenario would have, which is as close as the repository gets. Every scenario above was typed.

Writing one is not hard in outline — play the engine from a real setup and keep the positions you
want — but it is the details that have kept it from existing:

A **driver** that plays from setup to a given depth. This part is nearly free: `legal_actions()`,
pick one, `apply_action()`, repeat. It needs a seeded policy so that a scenario can be regenerated
rather than stored, and so that a bug found in one is reproducible.

An **acceptance predicate** expressive enough to say what a scenario is for. "A position where
Cloisters is live and owned by the seat to move, with at least two acolytes on one duty tile and a
legal sow that reaches the City" is the kind of thing the hand-written corpus encodes in its
filenames. Without a way to state that, a generator produces positions nobody asked for.

A **search strategy** for finding such a position, because rejection sampling from setup will not
reach most of them in reasonable time. This is the part that makes it a project rather than a
script: it wants either a guided walk that biases toward the predicate, or a solver over the
position's constraints, and the two have very different costs.

**Minimality**, because a position reached after eighteen rounds of real play carries eighteen
rounds of irrelevant state, and a scenario that fails is only useful if you can see why. The
hand-written ones are minimal because a person chose every number in them.

**Labelling and stability**, so that a regenerated corpus does not rename every file and so that a
scenario keeps meaning the same thing after a rules change — which is the point at which a
generator becomes a maintenance burden rather than a relief.

And a **reachability guard** worth having, which the generator would give almost for free: every
generated position is reachable by construction, so the corpus could be checked against the one
property the hand-written one cannot promise. That, rather than the saved typing, is the real
argument for building it.

### TO DO: a generated SWEEP, which is a far smaller thing than a generated CORPUS

**Agreed 23 December 2026, not started.** Everything above describes generating scenarios to KEEP,
and the hard parts -- predicate, search, minimality, labelling, stability -- are all costs of
keeping them. A sweep keeps nothing. It builds positions, asks three questions, prints what failed
and throws the positions away, so it needs none of those five.

THE THREE QUESTIONS ARE ALREADY WRITTEN, as the probes that found both freezes this month:

    1. does legal_actions offer an action that apply_action then refuses?
    2. does turn_steps offer a step that apply_turn_step then refuses?
    3. can the BOARD be built for the position -- _turn_candidates_and_auto_family_indexes?

And the third is the one that matters, because the engine being right and the page being able to
draw it are different questions. The page has raised twice on positions the engine was happy with.

WHY IT IS WORTH BUILDING IS A MEASUREMENT RATHER THAN A FEELING. Swept over the whole corpus on 23
December 2026, all three questions came back clean -- 7,231 actions, 278 steps, 1,424 turns taken a
ply deeper, 1,004 pages built, nothing refused and nothing crashed. Then the corpus was measured
against itself:

    buildings in the catalogue                24
    distinct pairs ever held by one seat      17 of 276 possible   6.2%
    seats holding two or more buildings       17 of 702
    never held by any seat in any scenario    reliquary

SEVENTEEN PAIRS OF TWO HUNDRED AND SEVENTY-SIX. Bank and Mill occur together twice in the corpus,
and that one pair produced two separate freezes -- the dead Ordination press and the page assertion
on a Mill-and-Bank payment -- neither of which was in a scenario, because both had to be hand-built
to be seen at all. So the clean sweep above is true and thin: it covers one interaction in sixteen,
and the bugs of this kind live where the corpus is empty.

WHAT TO BUILD: positions assembled directly rather than played into -- every building pair crossed
with a few purses and a few acolyte placements -- and the three questions run over each. A few
thousand positions, no files written, a failure printed as the position that produced it. It is a
script and an afternoon, not the project described above, and it would have caught both of this
month's freezes before either shipped.

WHEN: before the conversion-Bank work, not after, because putting a substitution on a step for the
first time widens exactly the space this sweep covers.

Until then: the hand-written corpus is the right tool and its limitation should be stated rather
than designed around. A board bug that only appears in one scenario deserves the question "is this
position reachable?" before the question "where is the bug?".

### TO DO: three things the turn player does not look at

**Agreed 24 December 2026, not started.** The turn player exists to catch the two faults no
assertion can -- a control that is never reachable, and a question asked with nothing on screen to
answer it -- and it does. What follows is not a complaint about it; it is the list of fault
families it structurally cannot see, written down on the day seven bugs were found and it caught
none of them.

THE EVIDENCE IS ONE SESSION. The ordination greys, the cornucopia hire, the hire mark on named
cards, the board not following the turn, the sow not drawn when a game is watched back, a review
that silently kept the live game, and a review that offered a hundred and seventy-four turns it
would then refuse. Every one was found by a person playing. Every lane was green throughout.

**1. IT HAS NEVER WATCHED.** It plays; nothing in this repository steps a recording. Two of the
worst faults of that session lived there, and both were invisible to every guard: opening a
recording while a game was in progress kept the game, and a position being watched went on
offering every turn in it. The cheap part is that a sweep ALREADY PRODUCES A RECORDING as a
by-product of playing, so the material is free. What it would ask of its own recording: that the
review opens against the right game rather than the one in hand -- the table size is what tells
them apart, and nothing softer does, because the opening decisions of one game are often legal in
another; that nothing is offered at any step; that one step forward moves one decision; and that
what the board draws moving matches what `/moved.json` says moved, which is a route with exactly
one consumer today.

**2. IT ASKS WHETHER ITS PRESS LANDED, NOT WHETHER THE BOARD AGREED IT WAS PRESSABLE.** The
ordination fault was a Mission icon greyed while the seat held the wheat for it: the engine
offering a turn the board refused to let anybody start. `no_control` fires when the duty's boxes
carry no action; this is the other shape, where the control exists and is dead. It is a family in
both directions -- an offer with no pressable control, and a pressable control with no offer
behind it -- and the player visits hundreds of positions where those two lists could simply be
compared. Today it finds out only when the one press it chose happens to fail.

**3. A PRESS THAT MOVED NOTHING IS NOT A FINDING.** `watching.py`'s own docstring names it as one
of the real faults the tool was built from -- "a press that moved nothing" -- and there is no kind
for it in the table. `press_missed` means no element was found, which is a different thing. The
cornucopia hire and the hire mark on a named card were both presses that found their element,
fired, and changed nothing.

WHAT THE RANKING WAS AND WHY. Watching first, because it is the only wholly unexercised half of
the board, the recordings are free, and it was proved that week that it can be completely broken
with every test passing. Then the offers-against-pressable comparison, because it is nearly free
at positions the sweep already visits. Then the press that moved nothing.

BELOW THOSE, AND ALREADY WRITTEN DOWN ELSEWHERE: the Bank's silver, the Scriptorium, the Customs
House and the Wagon Yard still cannot be pressed -- see `tools/turn_player/README.md` -- and the
generated sweep above is still the thing that would widen WHERE it plays rather than WHAT it
notices.

## Things that are easy to get wrong here

Collected from being wrong about them, mostly in this repository's own history.

**A turn with no action on offer is not always a bug, and was not always a rule.** Before the
acolyte shortage existed, a seat with nobody in the City or on a Duty got an empty tuple from
`legal_actions` and the board had nothing to draw. Three corpus positions were in that state and
nothing complained, because an empty tuple reads as "this fixture is not about turns". If a position
offers nothing now, the questions are whether the seat is short -- in which case the rule should have
spent its turn -- and whether the game is over, which is the one honest silence.

**Do not be helpful about the Oblate's two turns.** An empty abbey takes a serf as far as the abbey
and no further, so the seat is short again next turn and only then reaches the City. Chaining the
two into one turn is the obvious kindness and is wrong; it is pinned by a guard that plays a real
round, and by a mutation.

**A guard that says "the new turn's record is blank" is probably saying the wrong thing.** What
almost every such guard means is "nothing of the turn that ended survives", and those were the same
statement until a seat could arrive at a turn already spent. Four of them had to be rewritten on the
day the shortage rule landed. Ask it of the actor an event belongs to.

**The sow recordings hold whole turns, not sows.** The filenames say `duty_sow_offers_*`. The tree
runs from a start-of-turn relocation through origin, route, any omission, the selected duty, and an
end-of-turn relocation. A building effect that appears to be performed by the board — the Dormitory
return, for instance — is a node in that tree, which is why "the board performs no building
effects" is false and was asserted anyway.

**A predicate composed at the call site has already forked.** `takeable(d) && actionIsOffered(
keys, d, slot)` written out in the card is not the same thing as a named rule the card asks: the
day a second caller needs the answer, it writes the half it remembers. That is how a charcoal
picture came to be pressable, and how the ordination press came to overrule both the grey and the
refusal with a third opinion on a line nobody reads. If a fact decides what is drawn AND what a
press does, give it one name before the second caller exists.

**A lit set is meaningful only over its own position.** This is why a recording cannot be shown
over a board it was not made against, and why the sow page next door refuses in the same words.

**`askedIn()` answers Sowing for nearly everything.** It distinguishes only an end-of-turn
relocation. In particular `selected_duty` reads as a Sowing question although it is Action
Selection's, because the walk hands the board back when it reaches that node rather than waiting to
be told which phase it belongs to. Code that needs "is the sow still asking" has to name
`selected_duty` explicitly.

**A guard on a pure function proves the function and not that anything calls it.** This has been
the single most recurrent failure in this repository's tests: `drawHirePress` consulting
`hireableNow`, a click ever crossing the sow, the page reading `GEO.marks.icon` — each had a green
test of the underlying predicate and nothing checking the caller. Mutation-test the call site, not
just the arithmetic.

**A guard that writes the other side of a seam cannot see the seam come apart.** The worse form of
the above, and it has happened twice. The round end's movements name their step by the book's
number; both guards on the page's handling of them invented a movement of their own, wrote
`{"step": "Season End"}`, and so agreed with a page comparing a number against a heading. Every
mutation was killed inside a world the guards had built, and the neutral groups stood still in
every game. Where a guard needs the other side's data, read it from the other side — out of the
engine's source if the lane cannot import it — rather than writing down what it is expected to be.

**A walk left running owns the board, whatever phase the board says it is in.** Moving the phase is
not the same as ending the sow. A sow that finished but kept `WALK.at` left the board standing in
Action Selection with the recording still asking a question, and every press after it was read as
the next step of a sow that was over. Whatever ends a sow has to put the walk down — `declineSkip`
and the crossing both do, and the one that did not was the bug.

**Since 30 December 2026 the Cloisters has no confirm, and `declineSkip` is gone.** The designer
ruled it one rule: the sow goes one tile further, and then one of the figures sown is picked up
— the last one for a turn that skips nothing. So the seat that could continue always does, the
sentence "Use Cloisters, or confirm the sow" is no longer on the page, and what ends such a sow
is the pick-up: an earlier figure lands on the recorded leaf, the last one on the plain sow's own
end. The crossing still puts the walk down for a seat with nothing lit to continue onto. See
"The Cloisters is one rule" in `ui/board_v2/docs/buildings_brief.md`.

**A fact the engine publishes with a position is a fact about that position.** Each ordination
step's refusal, each seat's stocks, each lack: all true when the turn opens and none of them true
for the rest of it. Read one as an answer about the turn and the board will refuse a press the
engine is offering — which is what greyed Mission over an Abbey the same turn had just filled. Once
a turn is under way the turns still standing are the authority; the published fact answers before an
answer is given and not after.

**A condition scoped too widely strands the case it was not written for.** The first draft of "a sow
that cannot continue is over" said so of every remaining sow question, which walked past a forced
step — a node the plain sow could not have stopped at — and would have left whoever was standing in
one with nowhere to go. The node's own ids are what tell the two apart, and the guard that caught it
was the one already written for the forced case. A new rule about when something may be skipped
should be read against the thing that may not be.

**A draw that throws leaves a board whose symptoms are nowhere near its cause.** `render` and
`drawGrid` clear things early and place things late, so an exception in the middle leaves whatever
was cleared cleared and whatever was unplaced unplaced. One stale count inside `drawRoundPanel`
was reported as two unrelated faults, "the duty action frames render as black" and "the icons are
moved to the left": the frames are emptied early and refilled late, and `placeControlColumn` sets
the left of the control column on its very last line, so it kept the position it was built with.
Neither symptom pointed anywhere near the round panel, and finding it took a board server in a
sandbox and a page driven by pressing.

The board says so now, and the shape of the fix is the interesting part. **Two roads, two
listeners.** A draw called from a handler raises an `error` event. The press path's draw does not:
`findTheGame` ends in a `.then(function(got){ takeThePosition(got); then(true); }, ...)` whose
result nobody holds, so a throw inside the draw it runs is an unhandled *rejection* — it
dispatches no `error` event, and it never reaches `sendDecision`'s own catch either, because the
promise that catch waits on is settled by a `done()` the throw skipped. The first fault of this
kind travelled the second road, which is why one listener would have missed it.

**Watched and not caught**, which is the line between a report and a cover-up. A listener leaves
the error to go on being an error: it still reaches the console and still reaches anything driving
the page, including `tests/test_board_plays_through_the_opening.py`, which presses through an
opening and asserts that nothing threw. A try/catch around the draw would have left that guard
permanently green and blind — worse than no report at all. The report goes at the FRONT of the
note line, because a full board carries ten or eleven build notes and a sentence appended after
all of them is a sentence nobody reads; the same failure is said once, however many draws repeat
it, and a different one is still worth saying.

**State left over from a previous draw is invisible to a guard that hands the page a payload.**
The same fault: `ROUND_END_TOLD` is a count of told steps that outlived the reading it counted, so
`tellingRoundEnd()` answered yes over a null reading. Driven by handing the page fresh positions it
never happened, because a fresh page has nothing left over — it reproduces only by PRESSING, which
is what a player does. `tests/test_board_plays_through_the_opening.py` is the answer: it starts the
real server, opens the real page, plays the opening by pressing, and asserts that nothing threw,
that the frames still hold their pictures, that neither the control column nor the round panel has
moved, and that the board is not reporting a draw that fell over. That last one is new and is the
half that works on the press path, where the throw never surfaces as one. The round panel replaced
a reading of `#roundline` there: the round moved into the panel's title and from that day the
assertion compared null with null on every press, which is a guard that cannot fail. It is a negative test on purpose — a board that half-draws passes every guard that asks
it what it drew.

**The board's three hire moments are a turn's, and between turns there are none.** `hireMoment()`
works them out from what the player has done on the board, and a served position resets that — so
every position taken between turns answered "before the sow", the start of a turn that was not
running. Reported as the Dormitory shimmering during a round end: its one window is the start of a
turn, and the light means "this is the last moment to take it". It was also offering hires of three
buildings at a table where nobody had a turn. `BETWEEN` is the state that says so, and a sow in
progress has always had the same answer for the same reason: there is no moment to name.

**And the same reset hid the end of a turn.** A turn the engine has taken is a served position
too, so it also answered "before the sow" -- with the turn resolved and only its end to
confirm. A Library on the market, whose one moment that is, could not be hired on a served
board. `LIVE_END` is the state that says so. See "The cards, played one at a time".

**A guard that reads the page's text passes on a page that does not work.** The Library's
question had a guard for every part of it and could not be answered: one guard stubbed the
wheel's dispatch and said so, and another asserted that the lines lighting the Abbey were in
the page. Both were true. What a player does is press, so the guard that counts is one that
runs the page's own functions through the press -- and the check that counts after it is the
served board, pressed.

**A new saved position moves three counts, and one of them is easy to miss.** Every file under
`positions/` is read by `tests/test_duty_action_refusals.py`, by the slow lane's
`tests/test_offered_against_accepted.py`, and -- where the seat holds a Scriptorium or a
Customs House -- by `tests/test_the_buildings_stand_together.py`. Each pins what it read so
that a guard which stopped looking fails. Measure the new file on its own and the three moves
are exactly its own figures; run the whole fast lane before handing a position over, because
the third was found by CI.

**Two copies of the same arithmetic will disagree.** The hand's row geometry was spelled out once
in the drawing and once in its guard; a `Math.round` in one of them made five acolytes overflow a
row they fitted exactly. Extract it and let both read the same function.

**Comments age against renames.** The Cloisters tree was re-keyed from the route the sow *kept* to
the *candidate* it walked, which inverted the meaning of its `omit` nodes: the answer used to name
a tile nobody stood on and now takes an acolyte off the board. Comments and test docstrings
elsewhere may still describe the old shape. Where this matters the new text says what it used to
say, deliberately, so a reader can tell which version they are looking at.

**An engine capability is not a board capability, and vice versa.** Cloisters' "sow one extra tile
and remove one acolyte from the path" had been in `pilgrim/rules/sow_routes.py` with its own tests
all along; what was missing was a presentation of it. The reverse trap is assuming the engine must
have a rule because the board draws something.

**The page may offer fewer tiles than you expect, and be right.** At a Cloisters lift the pulsing
set is the omissions the engine allows, which can be a strict subset of the tiles you placed on —
from Allocation with one acolyte, extending into Taxation, only the City can give one back, because
the engine offers no sow that ends with an acolyte in the City. Before calling that a board bug,
ask the engine.

**A mutation that changes no behaviour is a finding about the code.** Twice in this work a
mutation was expected to fail a guard and did not, and both times the reason was not a gap in the
guards: `payWithTheBank` (gone since, with the press on the Bank's card) had a branch that could
not change an outcome, and `roadPressOf` was being
asked after the state it compares against had already been overwritten, so it answered yes to every
first press. Read a surviving mutation before re-aiming it.

**One turn left is not the same as every answer in.** The confirm asked whether the engine had
exactly one offer standing, which is true before anything has been pressed whenever the position
narrows that far on its own. Ten decisions into seed 808, sowing from 7 over 0 to 5 leaves one
turn — a Tithe — so the press would have taken a tithe and its resource that nobody chose. It is
the same mistake one level in, where answering Taxation's step I narrows to one offer while step
II is still being asked. The press asks both things now: one turn left, and nothing still open.

**A hidden element has no edges, and `offsetLeft` answers 0 for one.** The building columns are
placed from the measured left and right of the board's own `.dcell` and `.iplate` children,
because three sliders move the rectangles and a number from geometry would line up at the opening
settings and nowhere else. Taxation's resource frame is a direct `.iplate` child, laid out on every
rebuild and shown only while its first step is asked — and counted while hidden it dragged the
measured left edge to the canvas and took both columns with it, putting the first one under the
player's own panel at game start. Measurement skips what is not displayed; 0 is the absence of an
edge, not an edge.

**A number a rule computes is not the number the player is owed.** Taxation's duty value and the
count its second step asks for coincide most of the time and are different questions; see above.
The duty value and what the action pays are another such pair, and the duty value and what it
costs a third — a seat with a Fields and a Well took "Produce Wheat (DV 2)" and received four, and
a seat with a Mill gave three wheat of alms and spent one. Before printing an engine number in a
line, ask what the line is for.

**The rulebook's fixed timeline never deals a Confession Box.** `deterministic=True` picks the
timeline the book prints, and across forty seeds at two, three and four players — 120 games — not
one of them had a Confession Box in it. Turn the timeline off and it is dealt in about half. This
matters because every measurement and every saved replay in this repository defaults to the
deterministic game: a Box pause can look impossible, and it is not. Measured over ten ordinary
two-player games that dealt one, all ten paused at it, between 5 and 36 times a game. If you are
testing anything that touches the Confession Box, `replays/box_pause_*.json` stands at one.

**A game opens at the phase a round ends at.** Both are `start_player_selection`, so nothing that
branches on the phase alone can tell the opening from a round boundary. The pair that can is
`setup_sow_required` and `setup_sow_complete`; a null start player cannot, because it stops being
true the moment somebody is named with the setup sows still to come. The round end's panel said
four steps of a round end had resolved at the first position of every game until this was noticed.

**A round end is asked about after the engine has already advanced.** At the Start Player question
closing round 1 the position reads round 2, and at the one closing round 6 it reads round 7 in the
next season — so anything that draws a round end from the position's own round and season is
describing the round *after* the one it is drawing. It cost two faults at once: a record titled
"Round 2 · Spring" at the end of round 1, and every building arriving in round 2 turning live on
the stack while round 1's record was still being told. The round that closed is a thing the engine
says — `ROUND_ADVANCE` carries both sides of the step — and the season likewise, through the
season-end events; neither is "the position's number, less one".

**A number with six homes is a fix that lands in one of them.** The same comparison above was
written out in six places, and the question it answers turned out to be wrong in all six. Where a
page asks one question of several drawings, give it a function before the question changes, not
after.

**A temporary piety bonus is gone before the question it decides is asked.**
`start_player_confession_used` is cleared by the transition that awards the marker, which is the
same transition that creates the pause a board is standing in when it asks who begins. The
information survives only in the `START_PLAYER_MARKER` event's `confession_bonus_players`. A
projection that reaches for the state field reports nobody, confidently, at exactly the moment the
answer matters.

**One test fails only in the development VM.**
`test_setup_session_facts_stay_out_of_scenarios_and_view_payloads` fails when the checkout path
contains `/sessions/`, which it does there. It is not a regression.

## Related documents

`docs/architecture/overview.md` for layering, the decision boundary and the two
decision-generation paths. `search_and_pruning_model.md` for what exact search implements and the
pruning categories. `player_choice_model.md` for the inventory of real player choices.
`design_principles.md` for the rules the code is held to. `ui/board_v2/docs/sow-marking.md` for
what the board's marks mean. `ui/board_v2/docs/buildings_brief.md` for the buildings themselves.
`board_engine_seam_review_and_plan.md` for the review that found the dark confirm, the nine steps
that closed it and the measurements behind each -- the authority on everything under "How the board
narrows", and a record rather than a plan for steps 1 to 8.
`playable_board_plan.md` for how the board stops reading recorded positions and starts steering
the game, and the place the save format, playback and internet play are argued out. It was written
as a plan and is now partly a record: the transcript, the server, the live sow and the live turn
described above are built, and the sections of that document covering them should be read as
history rather than intent.
