# What to build next on board v2 — and why buildings are not it yet

Written at the end of a discussion about adding buildings to the board. The conclusion was that
buildings are the wrong next thing, not because they are hard but because the board has nothing
to draw them from, and building them against invented data means building them twice.

**Rules of this file.** It is a suggestion from a conversation and not an approved plan; where
something is a recommendation rather than a finding, it says so. Facts about the engine and the
board are stated with the file they were read from, so a reader can check them rather than
trusting the prose. It does not restate what `buildings_brief.md` already covers.

---

## 1. Where the board stands

**Board v2 has no connection to the engine.** `--serve` is a static file server so the ambient
beds can be read over http; the page's only `fetch` is for those beds. There is no endpoint, no
post, and no import. Every position it draws is either baked into the page at build time or
replayed from a recording that `ui/board_v2/sow/capture_sow_offers.py` computed earlier and wrote
to JSON. The live-engine UI is the other one: `tools/play_server.py` imports `legal_actions`,
`apply_action` and `turn_steps`.

**That is deliberate and the reason is good.** The generator imports only the standard library and
its own three modules, which is what lets the board be built on whatever Python is on the machine:
the engine requires 3.12 and a 3.10 machine can still build the board. So engine state reaches the
board **as data at runtime, never as an import** — a capture script runs on the engine side and
writes JSON the generator bakes in. `sow-marking.md` sets this out in its own words and it should
not be changed; what follows works with it rather than around it.

---

## 2. What that costs today

`sow-marking.md` already carries the seam as a table — every fact the board draws, where it lands
in the page's state, and a "today" column. Four rows of that column say the page makes the fact up:

- **the deal** — who stands where is a fixture in the generator, not a game
- **the dummies** — `dummy_seed()` is a second implementation of `pilgrim/rules/dummy.py`, written
  at build time because the generator may not import the engine
- **the Merchant's round** — the step is honest and tested, but there are no turns, so a control
  beside the reset stands in for the round end that should advance it
- **the tithe ring** — which counter sits on which tile is baked per tile, so the Take Tithe box
  never asks where the wagon is

None of those is a bug. Each is a seam that has not been built.

---

## 3. Why buildings would make it worse

Buildings would add a fifth invented seam, and a larger one: which twelve are in this game, their
levels, their arrival rounds, who owns each, and which are spent this turn. Player boards would
add a sixth, with each player's resources and piety.

**And the recording approach does not scale to them.** Kogge and Cloisters needed ten recordings to
cover two scenarios, because a reach is the *set* of route buildings a player holds and each subset
is its own tree. Twelve buildings, each reachable from three sources — owned, the market, another
player — do not enumerate that way. A recording-driven board can carry a few hand-picked building
configurations and never the general case.

There is a second reason, and it is measurable. The board is one self-contained file: every
picture it can show is inlined at build time. A game draws twelve buildings from a catalogue of
24, and which twelve is a fact about a particular game — the generator runs before any game
exists. So a page built generically has to carry all 24 pictures, and a page built from a captured
position carries 12. The built page is 5.33 MB today with 4.22 MB of inlined images, and a
building picture is a duty action card's asset, which averages 103 KB: 12 of them add 1.27 MB and
24 add 2.53 MB. Building buildings against a generic page means shipping twelve pictures that
will never be shown, which costs about as much again as all fourteen duty cards together.

There is a third reason, smaller but concrete. Hiring is gated on affordability, and
affordability is a player's resource pool, which is exactly the state the board does not have. So
the hire half of the buildings design cannot be built at all until a position arrives, and the
reference half would have to be rebuilt the day it does.

---

## 4. The order this suggests

### a. A position capture — the sibling of the sow capture

A script on the engine side that writes one **position** as JSON, the way
`capture_sow_offers.py` writes one recording: who stands where, who is in hand, the Merchant's
tile, the dummies, the tithe ring, how many are at the table — and the new things, which are each
player's resources and piety, and the twelve buildings with their levels, arrival rounds, owners
and the turn's `used_buildings` set.

The shape is proven and the template is in `ui/board_v2/sow/`. Doing this first closes the four
seams in section 2 at the same time as it opens the new ones correctly, and it is the one piece
of work that every other item here is waiting on.

### b. Player boards

Drawn from that file. They are the most visible step, and two other things need them:

- **buildings' ownership colours** have nothing true to point at until seats own things
- **round end** puts two real decisions to players, and the player boards are their answer
  surface — `start_player_confession`, where each player who can reach a Confession Box answers
  for themselves in turn order, and `start_player_selection`, where the marker holder names who
  begins the next round. The old play view already solved that surface: it lights the boards that
  may be named, a wash on the seat that is acting and an outline on every seat that may be chosen,
  and the answer it emits is a seat. Worth copying rather than reinventing (`docs/rules/RoundEnd.md`,
  "How the decision is put to a player").

They also settle a layout question the buildings brief had to work around: the spare column beside
the board module is the player boards', which is why buildings were routed into the action row.

### c. Buildings

By then most of `buildings_brief.md` is a drawing job rather than a question about where state
comes from.

---

## 5. One thing that can be done at any time

**Make the action row one region whose panes come from its content.** It needs no data at all. On
its own it fixes the two duties that have one action and currently leave half the row empty, and
it is the groundwork the buildings view needs when it arrives. See `buildings_brief.md` section 3.

---

## 6. A correction to the buildings brief, pending

Sections 6 and 7 of `buildings_brief.md` are known to be wrong and have not been rewritten yet.
They have hires accumulating in a Beginning of Turn phase with the confirm paying for the set.
The engine has no hire phase: a building use is a **bonus action**, each hire is attached to the
thing it enables and carries its own source, and `FullTurnAction` names them one at a time —
`sow_route_building_id`, `bank_payment_building_id`, `effective_acolyte_building_id`,
`taxation_majority_building_id`, `free_hire_enabler_building_id` — each with a `_source` beside
it. A Bank hire cannot be committed in advance at all, because the resource it replaces does not
exist until the payment happens.

The replacement is that the buildings view is a reference and a ledger rather than a shop: which
twelve, what each does, whose each one is, and which are spent this turn, with the commitments
happening in the surfaces that already exist for them. Anyone reading the brief before that
rewrite lands should read this section first.

---

## 7. Not covered by any of the above

**The board can only draw a turn, and a game is more than turns.** `TurnPhase` has five members
and only `SOW` and `DUTY` are inside a normal turn. The other three — `SETUP_SOW`,
`START_PLAYER_CONFESSION`, `START_PLAYER_SELECTION` — happen outside anybody's turn, and the board
has no representation for any of them. A generated game **opens** in `start_player_selection` and
answering it moves to `setup_sow`, so the first two things a player ever presses in a new game are
both things this board cannot draw.

**Round end is mostly a report rather than an interaction.** Of its fifteen events, eleven are
automatic — the excess cap, the Ship advance, the round advance, the Alms block, the Merchant
advance, trade-route income. One of them is already the most animated thing on the board, since
`MERCHANT_ADVANCE` is the wagon leaving and arriving, and the Merchant's new tile sets the hire
resource for the next round, which the board already lights. So round end is partly drawn and
simply not labelled as such.

**The phase track shows the inner clock only.** Four marks for one player's turn, where the engine
counts two phases and two windows. The outer clock — the round, and the season, which ends when the
Ship reaches a pilgrimage site on its 26-step path rather than on a fixed round count — has nowhere
to live yet. That is where Round N and the Season End markers from the earlier design belong, and
it is still open in `buildings_brief.md` section 11.
