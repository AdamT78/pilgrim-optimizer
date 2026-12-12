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

It narrows. The offers carry every answer a turn needs as fields on one value, so each press
removes the turns it rules out and the confirm lights when one is left. Nothing in the page works
out what is legal: a tile that lights, a resource that may be pressed and a turn that may be sent
are all read off the engine's own list. Measured at the first real turn of a two-player game at
seed 1111: eighty whole turns offered, narrowing to one by the time the sow, the tile and the
duty's own answers have been pressed.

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
payment may draw on is settled after the sow and after any hire — a Mill hired this turn produces
the wheat it then pays with — while the figures on the player board are the position before all of
that. They differ from what the offers take in **60 of the 176** Give Alms positions, and in
**five** the panel shows *fewer* than the payment will accept, one reading nought wheat against a
payment of two. A board deducting its own figures would have counted that seat past zero. It is
the same trap the duty-value bonus had and takes the same answer: ask the engine.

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

## What narrowing cannot reach yet

The board's whole method is narrowing: it filters the engine's offers by what has been answered
and the confirm lights when one is left. That has a measurable limit, and it is worth stating
plainly because it looks like a bug from the outside — the confirm stays dark over a board where
every question the player can see has been answered.

`liveStillOffered` narrows on the sow route, the duty tile, the resolution, the tithe resource,
taxation's two answers, the allocation arrangement and the Give Alms payment. It narrows on
nothing else. So two turns that agree on all of those and differ in **which building was hired**,
**how that hire was paid for**, **which route building the sow used**, **which location the route
omitted**, or **how the Bank substituted a resource** both survive the filter, and the press would
have to pick between them.

Measured across the scenario corpus there are 3,652 distinct answer-sets the board can reach, and
**841 of them — 23 per cent — still name more than one turn**. The causes, counted by what the
remaining turns differ in, are led by `sow_route_omitted_location` alone at 182; then
`hire_payments` together with the route building's id and source and the omitted location at 132;
`hire_payments` alone at 99; and the omitted location with the secondary route building at 85. By
resolution the weight sits where the turns are: allocation 287, tithe 224, taxation 54, the two
produce actions 47 each, Build Roads 45, Give Alms 41 and its donate-building sibling 35.

Give Alms is worth reading as the before-and-after, because it is the most recent answer added.
Before the payment narrowed anything, the board could reach 3,513 answer-sets of which 887 were
ambiguous, and 87 of its own 176 Give Alms sets — **very nearly half** — named more than one turn.
Afterwards it reaches 3,652 sets of which 841 are ambiguous, and 41 of 315 Give Alms sets, or 13
per cent. Each answer the board learns to ask splits the sets finer and leaves fewer of them
holding two turns; none of them makes anything worse.

The consequence a player meets is specific. In `give_alms_hire_mill_market_wheat3_001` a seat may
legally give one wheat, but two turns offer that payment and differ only in which building the
turn hires — so the confirm is dark at (1/3) and (2/3) and lights at (3/3), where three wheat
happens to be offered by exactly one turn. The payment is answered; the hire behind it is not
carried.

**That distinction is the whole of it, and it is easy to state backwards.** The hire is not a
question the board fails to ask. `takeHireOf` writes the viewer's seat into the row's `hiredBy`,
the card takes the player's colour, and the terms line stops offering a price — the player says
"hire the Mill" and the board shows that they said it. What does not happen is the answer reaching
the filter: `liveStillOffered` has thirteen clauses, covering the route, the duty, the resolution,
ordination's step kind, the tithe, Taxation's two answers, the allocation arrangement and the Give
Alms payment, and `HIRED` appears in none of them. So the board asks, paints the answer, and then
throws it away when deciding which of the engine's turns are still live.

That is the same shape the payment had before it was carried: the offers held
`alms_payment_silver` all along and nothing dressed it onto them. The work is a dressing and a
clause, not a new control.

Measured against the same 841, by what each missing clause would resolve: carrying the **hire**
the board already marks — which building, from whom, and how it was paid for — leaves 497, so it
settles 41 per cent on its own. Carrying the **sow's route buildings and its omitted location**
leaves 319, or 62 per cent. The **Bank's substitution** leaves 815 and is worth 3 per cent. The
two that matter taken together leave **83 of 841**, which is ninety per cent of the dark confirms;
all three leave 47.

So the order is the hire and the route together, and the question to settle before either is
whether the route's omission and its route buildings are also already answered on the board and
merely not carried. If they are, ninety per cent of this is one coherent change rather than two.

## Hand-written scenarios

There are two corpora, both written by hand as JSON.

`scenarios/*.json` is the rule corpus: three hundred and eighteen small positions, each named after the
thing it pins — `cloisters_active_skip_duty_tile_001`, `wagon_yard_cannot_target_self_001`,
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

Until then: the hand-written corpus is the right tool and its limitation should be stated rather
than designed around. A board bug that only appears in one scenario deserves the question "is this
position reachable?" before the question "where is the bug?".

## Things that are easy to get wrong here

Collected from being wrong about them, mostly in this repository's own history.

**The sow recordings hold whole turns, not sows.** The filenames say `duty_sow_offers_*`. The tree
runs from a start-of-turn relocation through origin, route, any omission, the selected duty, and an
end-of-turn relocation. A building effect that appears to be performed by the board — the Dormitory
return, for instance — is a node in that tree, which is why "the board performs no building
effects" is false and was asserted anyway.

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
Before printing an engine number in a line, ask what the line is for.

**One test fails only in the development VM.**
`test_setup_session_facts_stay_out_of_scenarios_and_view_payloads` fails when the checkout path
contains `/sessions/`, which it does there. It is not a regression.

## Related documents

`docs/architecture/overview.md` for layering, the decision boundary and the two
decision-generation paths. `search_and_pruning_model.md` for what exact search implements and the
pruning categories. `player_choice_model.md` for the inventory of real player choices.
`design_principles.md` for the rules the code is held to. `ui/board_v2/docs/sow-marking.md` for
what the board's marks mean. `ui/board_v2/docs/buildings_brief.md` for the buildings themselves.
`playable_board_plan.md` for how the board stops reading recorded positions and starts steering
the game, and the place the save format, playback and internet play are argued out. It was written
as a plan and is now partly a record: the transcript, the server, the live sow and the live turn
described above are built, and the sections of that document covering them should be read as
history rather than intent.
