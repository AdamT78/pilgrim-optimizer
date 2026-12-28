# Board and engine seam: review results and implementation plan

Reviewed on 12 December 2026 at commit `14342a0`, in answer to `_probe/review_prompt.md`. Revised
four times the same day, through three rounds of comments in `_probe/review_reply.md`,
`_probe/review_reply_2.md` and `_probe/review_reply_3.md`; the last section lists what changed
each time.

Nothing in the plan has been implemented. The measurement scripts are saved in
`_probe/seam_measurements/`, which git ignores.

## Verdict

Keep the flat enumeration of whole turns, and keep "narrowing, not building". Change what the
board narrows.

Today the page narrows the engine's raw fields with the hand-written clauses of
`liveStillOffered`, and joins the sow tree to the offer list by parsing a node id. Nothing states
which answers the board can give, so nothing can check that those answers tell every pair of
offers apart.

The recommendation is one projection in `pilgrim/io/board/` that gives each offered turn its
answers in the board's own terms, with decision ids on the sow tree's leaves. The page then keeps
one table of questions and one generic match, and the invariant has something to be stated on.

## Terms used here

- **Offer**: one `FullTurnAction` from `legal_actions`, with its decision id.
- **Answer set**: everything a player can tell the board about a turn: where they walked, which
  tile, which action, and so on.
- **Ambiguous answer set**: one that still names more than one offer, so the confirm stays dark.
- **Board coordinates**: the sow as the player walks it. Under Cloisters that is the candidate
  path plus the tile given up, which is not the `route` the action keeps.
- **Second spelling**: an offer that differs from another only in the order of its kept `route`
  and reaches the same position.
- **Top-level corpus**: the 318 files in `scenarios/`, holding 5,336 offers.
- **Whole corpus**: those plus the nine in `scenarios/playtest/`, 327 positions and 7,952 offers.
- **Played games**: seven seeded random games from dealt setups at two, three and four players,
  317 positions and 79,641 offers.
- **Live question**: one that the offers still standing disagree about. Only a live question is
  asked.

## Findings

### 1. The route filter switches itself off, and a parser fix would not repair it

`walkedSoFar` splits the node id on `/` and calls `Number()` on each part. A Cloisters leaf ends
in `|<tile>` and a Dormitory recording starts with `r2:`, so it returns null and the whole route
block of `liveStillOffered` is skipped.

| Check | Result |
|---|---|
| Page's own function over the recorded trees | null at 80 of 80, 36 of 36 and 10 of 10 leaves (default, Cloisters loop, Dormitory) |
| Four random 2-player games (seeds 1111, 808, 7, 42) | 32 of 152 turns had barred leaves; in 31 of them every leaf was barred |
| Parser patched to drop the stage and the bar | no offer survives at 80 of 80, 36 of 36 and 19 of 19 leaves (`kogge_and_cloisters_2p`, `cloisters_loop_2p`, `movement_2p`) |

The last row is the important one. The id holds the candidate path the player walked, which is
one placement longer than the `route` the action keeps. Comparing the two can never match, so
parsing better turns "does not narrow" into "filters everything away".

`sow.py` already says "The page never parses it". `walkedSoFar` is the only place that does.

**CLOSED BY STEP 4.** `walkedSoFar` is gone. Every node of a tree carries the ids of the offers
whose walk ends there, and the page reads that list: `idsUnder` while the walk is still being
walked, `idsEndingAt` once it has finished. Measured over the same recordings as the table above:
0 of 80, 0 of 36 and 0 of 10 leaves bar everything, against all of them before.

### 2. The hire is asked but not carried, and what pays for it is never asked

`takeHireOf` only repaints the card. `HIRED` appears in no clause of `liveStillOffered`.

Against the overview's 841 ambiguous sets (top-level corpus, ordination matched by its full step
tuple):

| Carried | Sets settled |
|---|---|
| Which building was pressed (`hired_building_id`) | 28 (3%) |
| What the hire is paid with (`hire_payments`) | 344 (41%) |
| Both | 344 (41%) |

The building the board already marks is worth 3%. The 41% is entirely the payment resource, and
no control asks it. So this is a dressing, a clause and a new control.

### 3. The measurement, in board coordinates

The overview's 3,652 sets and 841 ambiguous key on `(origin, route)`, which the board cannot
express under Cloisters. They also match ordination by its full step tuple, where the page's
clause matches by step kind only. Matching as the page does gives 3,639 and 844 over the same 318
scenarios. The corpus is the same in both; only the key differs.

The table is over the top-level corpus, with the walk taken as the player walks it and ordination
matched as the page does. The last column is the same count once the engine keeps one spelling
per sow, which is step 3 of the plan.

| What the board carries | Answer sets | Ambiguous today | Ambiguous after step 3 |
|---|---|---|---|
| Walk joined to offers, nothing else | 4,646 | 480 | 405 |
| + which buildings are hired | 4,747 | 479 | 410 |
| + what each hire is paid with | 5,067 | 205 | 119 |
| + ordination count, donated building, construct answers | 5,203 | 133 | 43 |
| + Bank, Wagon Yard, Scriptorium, Customs House | 5,246 | 90 | 0 |

The 90 left today cannot be asked away. See finding 6.

**The first two rows moved when the hire became declinable** (#501): 394 to 405, and 393 to 410.
The second row now RISES. Each of the 51 new offers is a turn that declines a hire, and carrying
which building is hired cannot tell it from its hired twin -- the twin names a building and it
names none, but they share every other answer only once the payment is carried too. So step 6a
alone makes the count worse and step 6b is what repays it; the two should land together rather
than as separable pull requests. The rows below are unaffected, and the zero still holds.

**The second row is keyed on the buildings a turn PAYS FOR, which is not the answer the board
carries.** The sheet publishes the hire as `hired_building_id` -- the building the player pressed
-- and under that key the same row is **409** rather than 410. Both reach 119 once the payment is
carried, and both make 6a alone worse, so nothing about the argument changes; step 6 measures the
409 because that is the one a player meets.

After step 3 the last row is zero in every source measured. So the separation invariant can be
stated as an absolute: no two offers share a complete answer set.

| After step 3, carrying | Top-level corpus | Playtest corpus | Played games |
|---|---|---|---|
| Walk joined to offers, nothing else | 405 | 75 | 10,983 |
| + which buildings are hired | 410 | 75 | 9,544 |
| + what each hire is paid with | 119 | 75 | 1,708 |
| + ordination count, donated building, construct answers | 43 | 0 | 0 |
| + Bank, Wagon Yard, Scriptorium, Customs House | 0 | 0 | 0 |

The weights differ by source:

- In played games the payment settles 71% of the ambiguous sets, and about 70% in the top-level
  corpus.
- In the playtest corpus the hire settles nothing. Those nine positions are written by hand, own
  their buildings and hire none.
- Carrying the smaller answers before the hire would leave 338, 0 and 10,352.

Played games are random play, and the three- and four-player ones stop at the turn limit.

### 4. Turns no press can reach

264 of the 5,336 offers in the top-level corpus survive no sequence of presses:

- 220 are `build_roads_deferred`, which `duty_text.json` already declares as not built.
- 24 are `construct_building_and_road_deferred`. No box names that resolution.
- 20 are ordinations that mix `ordain` and `mission` steps. Each box matches one kind only.

A count of ambiguous sets cannot see these. A further 14 groups differ only in ordination step
count, which nothing asks.

### 5. Committed steps are never sent

The built board calls `sendDecision` four times, always with `"action"`, and never reads
`LEGAL.turn_step`. **Closed by step 8.** In the whole corpus 65 of 327 positions offer 239 committed steps. In the four
random games above, 57 of 152 turns offered at least one.

### 6. Second spellings (an engine finding)

Two offers can share the same walk and the same tile given up, and differ only in the order of
`route` (`0->1` and `1->0`). No gesture can separate them.

| Where | Offers | Second spellings |
|---|---|---|
| Whole corpus | 7,952 | 962 (12%), all under Cloisters |
| The 3-player position of finding 7 | 108,626 | 72,517 (67%), in 24,616 groups |

- Every corpus group reaches the identical position after `end_turn`. So did all 150 groups
  sampled from the large position.
- In the large position 1,398 of the groups have no tile given up, so this is not only a
  Cloisters matter. The corpus does not show that.
- **Where the sow that is not a Cloisters sow comes from, measured in step 3.** A plain walk's
  placements determine its order up to six acolytes -- the ring runs one way and the spokes run
  inward -- and from seven the ring comes back on itself: 1 second spelling at seven, 8 at eight,
  20 at nine. The corpus's deepest sow is five, which is why it shows none of them. The Kogge
  opens the City spokes both ways from the first acolyte, so it has cycles throughout: 624 of the
  1,612 walks it allows up to six, and 13,082 of the 17,708 that actually require it up to nine.
- **The large position cannot be reached again.** It was found by playing a 3-player game at seed
  1 until an enumeration passed 20,000 offers; that game now stops at the 52-turn limit first
  (see "Found in passing"), so the 108,626 and 72,517 above stand as the measurement that
  motivated the step rather than one step 3 could reproduce. At scale instead: the deepest
  2-player position reachable today offers 17,094 turns and loses 5,052 of them, 30%.
- One spelling each leaves 4,706 of the 5,336 top-level offers, and 36,109 of the 108,626.
- 90 of the groups are what remains at the bottom of the table in finding 3.

This is the allocation story again ("858 ways of doing 42 things") and it costs search as much as
the board.

### 7. Size at late-game positions

Measured on the committed code, at round 18 of games reached by seeded random play on the printed
timeline:

| Position | Offers | `/actions.json` | `legal_actions` | `/sow.json` |
|---|---|---|---|---|
| 2 players, seed 1 | 7,796 | 13 MB | 0.25 s | 0.9 s |
| 3 players, seed 1 | 108,626 | 192 MB | 6.0 s | not finished after 30 s |

One decision also enumerates four times today: once for each payload and twice inside `/decide`.

The sow tree is slow because it recomputes every action's candidate paths at every node. Over the
whole corpus it takes 5.8 s against 0.2 s for the enumeration itself.

Dressing every offer is bounded, as long as each distinct sow's walks are worked out once. At the
108,626-offer position it adds 1.2 s to the enumeration (1,206 distinct sows). Worked out once per
offer it took 30 s. Sent as answers, that position is 44 MB raw and 1.0 MB gzipped.

Narrowing in the page is not a cost. The page's own `liveStillOffered`, run under node over 36,109
synthetic offers that all agree on sow, tile and resolution, takes about 1 ms per press. That
figure is the reviewer's, from `_probe/review_reply_3.md`.

### 8. The filter's tests use ids typed by hand

The harness in `tests/action_board/test_action_board_v2_grid.py` sets `WALK.at = "1"` and
`WALK.leaf = "1/2"`. It never feeds the filter an id that `node_id` produced, which is why
finding 1 passed every test.

**CLOSED BY STEP 4.** `test_a_recorded_tree_hands_the_filter_exactly_the_ids_it_names` drives the
page's own filter against every node of every committed recording -- ids a recorder produced,
including the `|<tile>` and `r2:` shapes that broke the parser -- and holds both states of a walk
against the tree. The harnesses whose subject is something else build their tree from the offers
they invented rather than typing a node id, so none of them can go green on a filter that cannot
read a real one.

## Answers to the four questions

**1. Is filtering by field equality the right coupling?** No, but the alternative is not a
different engine.

- *Field equality in the page (today).* Cheapest per answer. The page must know the engine's
  schema and coordinates, and completeness cannot be stated.
- *Answers dressed at the seam (recommended).* One place owns the mapping, the page is generic,
  answers are order-free, and it works from a recording.
- *Partial action sent to the server.* Needs the same vocabulary, adds a round trip per press,
  and gives the server a decision model. Worth it only for narrowing by the walk, if positions
  stay as large as finding 7 after step 3.
- *Question-at-a-time engine.* No. It makes half-turns describable, which `route_hire_design.md`
  already retreated from, and it loses canonicalisation across questions.

**2. What invariant, enforced where?** Three parts:

- *Separation.* No two offers share a complete answer set. Until step 3, offers that do must
  reach the same position.
- *Reachability.* Every offer can be reached by answering only the questions that are live when
  they are asked, or is on a named not-drawn list.
- *Exhaustiveness.* Every `FullTurnAction` field is claimed by one answer or named as attributed.

Enforce it in the builder at runtime, by publishing the groups no answer can separate. Back it
with a fast-lane test over the corpus. The old `tools/play_server.py` had this guard as
`_residue_fields`; it is worth bringing back without that file's question ordering.

**3. Is the node id a mistake?** The string is fine as an opaque key. Parsing it is the mistake. A
structured position would have parsed and still compared a candidate path with a kept route. Put
decision ids on each leaf instead.

**4. Does pay-per-use still hold?** Yes, for `legal_actions`. It does not argue against dressing
at the seam, where `Session.legal()` already makes a pass that search never runs. The rule to
write down: what follows from the action and static config may ride on an offer; what needs the
state after the sow stays pay-per-use.

## Recommended design

Each offer carries its answers, built once on the server from the action and the engine's own
helpers (`allocation_outcome`, the Cloisters candidate functions `sow.py` already uses):

```json
{
  "token": "...",
  "questions": [{"name": "hire", "label": "which building is hired", "can_be_none": true,
                 "match": "exact"}],
  "offers": [
    {"id": "turn:sow:...", "answers": {"tile": 5, "resolution": "give_alms_paid",
     "alms": [0, 1], "hire": "mill", "payment": {"mill": "wheat"}}}
  ],
  "inseparable": [["turn:sow:...", "turn:sow:..."]]
}
```

Every node of the sow tree lists the offers whose walk ends there -- not only the leaves, for the
reason step 4 records:

```json
{"decision": "selected_duty", "lit": [3, 5], "ids": ["turn:sow:...", "turn:sow:..."], "next": {}}
```

The page keeps one table: each question, where its answer is read from, and how it matches. Each
control lights from the offers that survive every other answer, which is `ignoreWholeAnswer` made
general. A row can also say "not answered yet", because an untouched Give Alms pair or an
untouched allocation matches no offer.

### Which questions are asked

A question is asked only while it is live, which means the offers still standing disagree about
it. This is one rule for every answer, stated once:

- **Where they all agree, nothing is asked.** The answer is implied in that position, the way a
  route building is. If it is a hire, the board says the building is in use and what it costs.
- **Where they disagree, the question is asked.** For an answer that can be "none", such as a
  hire or a Bank payment, leaving it unpressed stands for "none" only where "none" is among the
  live values. Otherwise it has to be pressed.
- **It must not be an equality filter.** Treating an unpressed hire as "no building" would filter
  every offer away wherever each remaining offer hires the same building. In the top-level
  corpus that is 155 groups. In the 99 groups where offers disagree about hiring, all 99 include
  not hiring, so the default is safe there.

Those two counts group offers by every answer except the hire and its payment, with one spelling
per sow, which is the key the rule itself uses. By origin, kept route, tile given up, tile and
resolution they are now 0 and 50; without the tile given up, 0 and 40.

**Those last two were 34 and 16, and 25 and 15, before the hire became declinable** (#501). The
Well, Quarry, Chapel and Mint were offered only with their hire, so under the simpler keys every
such group had no way to decline; the engine now offers the plain action beside the hired one and
there are none. The rule is unchanged and still necessary -- 155 groups under its own key still
have no "none" among their live values, because a hire carried through a sow or demanded by a
route leaves none -- but the worked example that motivated it has gone, and the four Duty Bonus
buildings are no longer where to look for it.

The split in the two tables below is static: it says what can ever be a question. Whether a
question is live depends on the player's other answers, so the page works that out.

The rule is written once. Its parameters are in the sheet's question table on the server: which
answers can be "none", and how each one matches. The page reads them from the payload and the
tests read the same module. Its logic exists only in the page's filter. The tests state
properties of that filter and do not narrow anything themselves.

### Who works out what

- **The server** publishes each offer's answers, a label for each question, and `inseparable`:
  groups of offers that share every answer, which no press can ever separate. It should be empty
  after step 3.
- **The page** works out which questions are live: those that still differ among the offers left
  after the player's answers. That is a comparison of published values, so it stays inside
  "filter and reveal". The status line names those questions with the server's labels: as still
  to answer where the page has a row for them, and as not askable on this board yet where it
  does not.

### Which fields are answers and which are attributed

Every `FullTurnAction` field is in exactly one of these two tables. Step 1 publishes them and
holds them against `dataclasses.fields`.

| Answer | Fields |
|---|---|
| walk | `origin`, `route`, `sow_route_omitted_location` |
| tile | `selected_duty` |
| resolution | `resolution` |
| ordination | `ordination_steps` |
| tithe | `tithe_resource` |
| tax I | `taxation_step1_resource` |
| tax II | `taxation_step2_resources` |
| allocation | `allocation_moves` |
| alms | `alms_payment_silver`, `alms_payment_wheat` |
| donated building | `donate_building_id` |
| construct | `construct_plan`, `construct_building_id` |
| hire | `hired_building_id` |
| payment | `hire_payments` |
| Bank | `bank_payment_building_id`, `bank_payment_replaced_resource`, `bank_payment_silver_amount`, `bank_payment_hired_building_id` |
| Scriptorium | `effective_acolyte_building_id` |
| Customs House | `taxation_majority_building_id` |
| Wagon Yard | `free_hire_enabler_building_id`, `free_hire_target_building_id` |

That is 25 fields in 18 answers -- 17 until step 7b split what is built from how many roads are
laid, which are asked by different controls and were one answer only because the engine keeps them
beside each other. The other 10 are attributed: they follow from an answer and are
never asked.

| Attributed field | Follows from | Evidence over the whole corpus |
|---|---|---|
| `sow_route_building_id`, `sow_route_secondary_building_id` | the walk | no two offers differ only in these |
| `sow_route_building_source`, `sow_route_secondary_building_source` | the building, which stands in one place in a position | one source per building in all 34 and all 8 cases |
| `hired_building_source` | the same | all 27 cases |
| `bank_payment_building_source` | the same | all 9 cases |
| `effective_acolyte_building_source` | the same | both cases |
| `taxation_majority_building_source` | the same | both cases |
| `free_hire_target_building_source` | the same | the one case |
| `action_type` | constant | not applicable |

**The source rows rest on almost nothing, which step 1 measured.** "One source per building in
all 34 cases" counts buildings, not evidence: the claim only bites where a source takes two
values in ONE position, and across both corpora that happens for `sow_route_building_source`
alone, in 4 positions. The other six are vacuously true, so any attribution would pass them --
including a wrong one.

So the step 1 test rests on a second claim that does bite: **a source is set exactly when its
building is set.** Pairing the sow's primary source with the secondary building leaves 2,557
offers where one is set and the other is not, and pairing the hired building's source with the
donated building leaves 660. The determination claim is kept as well, as a regression trap, and
the test pins which of the seven the corpus can witness so the trap cannot go quiet.

## Implementation plan

Ten steps, numbered 0 to 9, each its own pull request with its own guard. Only step 3 changes
what the engine offers, and step 9 is independent of the rest.

### Step 0. Save the measurements (done)

- `_probe/seam_measurements/` holds the 26 scripts behind this document, a README, and the output
  each one printed when re-run from that folder.
- Step 1 turns the corpus ones into tests.

### Step 1. Guard first, no behaviour change

- **Change:** add `pilgrim/io/board/offers.py`, which dresses each offer with its answers and
  publishes the two tables above and the question table with each answer's parameters. Nothing
  reads it yet.
- **Guard:** new `tests/test_board_offer_sheet.py`.
  - Every `FullTurnAction` field is in exactly one of the two tables.
  - Each attributed field follows from its answer, over the whole corpus.
  - Offers that share every answer are pinned at today's 212 groups over the whole corpus: 90
    top-level and 122 playtest. After step 3 the guard asserts zero, not a number.
  - In the slow lane, each such group reaches the same position, and the played games are a
    third source.
  - Wherever offers disagree about an answer that can be "none", "none" is among the values. It
    is in all 99 such groups for the hire.
  - The groups where every remaining offer hires the same building are kept as named cases for
    step 5. There are 155, and since #501 none of them is one of the four Duty Bonus buildings:
    each is a hire carried through a sow or demanded by a route, where there is genuinely no
    "none" to offer.
- **Effect:** adding a 36th field fails a test the day it arrives.
- **Built and merged.** The pin, the 99 and the 155 all reproduced. Four things this plan did not
  say, the first three of them limits of the guard it asked for:
  - **The pin cannot witness two of the seventeen answers.** Dropping the hire from the sheet
    entirely, or the Customs House majority, leaves the 212 untouched -- the hire never separates
    two offers on its own, because what separates them is the payment. The two hire guards group
    on it explicitly instead. The other fifteen answers each fail the pin when removed.
  - **Nor either normalisation.** The sheet reads step II as a multiset and an allocation as its
    outcome, and neither moves the 212, because no two offers differ only in those. They are
    load-bearing for matching a player's presses rather than for separating offers, so they have
    a guard of their own. See step 5.
  - **The played games are a far better source than the corpus.** Three games played out reach
    1,152 groups where the hire is live against the corpus's 99, and 2,032 that must hire against
    155 -- and name the same three buildings. A game cut off at two dozen decisions reaches
    neither: the first omission in seed 1234 is decision 54.
  - **The 155 are the Infirmary (143), the Mill (10) and the Chapter House (2).** In each the hire
    is the turn: an acolyte moved there, a payment waived, a second acolyte.

### Step 2. One enumeration per position

- **Change:** `Session` in `pilgrim/io/transcript.py` keeps the legal list for the position it is
  in. `/actions.json`, `/sow.json` and `/decide` share it.
- **Guard:** a test that counts enumerations across one decision.
- **Effect:** four enumerations per decision become one.
- **Built.** Four became one, as measured. One enumeration is 13 ms at 694 offers and
  20 ms at the deep fixture's 744.
  - **The two kinds are kept apart**, so a replay pays only for the kind each decision needs. A
    replay walks every decision of the game, and `restart_turn` walks the turn again.
  - **The wheel projects nothing in an ordinary position.** `/sow.json` enumerates the root once
    and recurses only where an acolyte comes home before the sow, which is 4 positions in the two
    corpora. So the tree uses the caller's list for the root and only the root, and those 4 are
    where that scoping is guarded.
  - **`BoardServer` gained a `sow()` method** so the handler stays routes and nothing else, and
    so a counted press goes through the server's own wiring rather than a copy of it.
  - **The dropping is guarded in both directions**, which is worth more than the saving: a list
    held one decision too long is the server answering for a board that has gone. The committed
    steps needed a position of their own for that -- the sow positions offer none on either side
    of a press, so nothing there could tell a stale list from a fresh one.

### Step 3. Engine: one spelling per sow (finding 6)

- **Change:** the generator keeps one kept-route order per sow outcome: same origin, same
  placements, same tile given up, everything else equal. The engine exposes every walk that ends
  in the surviving spelling, and `sow.py` asks for those instead of matching route tuples, so no
  walk stops being walkable. This is pruning category 5 in `search_and_pruning_model.md`.
- **Old transcripts are translated on read and never rewritten.** Where
  `pilgrim/io/transcript.py` matches a stored decision against the engine's offers, an id that is
  no longer offered is resolved to the one offered turn that equals the stored `fields` in
  everything but `route` order. It is exact, because the two reach the same position. The
  allocation prune could not do this, because its removed turn had no equivalent.
  - The stored decision stays as written, so `/transcript.json` returns the file as saved. The
    token is a digest of the transcript, so it does not move.
  - A decision with no stored fields is refused, as today.
  - The file is not marked. The replay reports which decisions were read under the older
    spelling, so the server can say so.
- **Guard:**
  - Capture tripwires before and after, with the diff reviewed.
  - Every removed offer has a surviving twin that reaches the same position.
  - A transcript recorded before the change replays to the same position, and its token is
    unchanged.
- **Also regenerated:** the captures and the `docs/audits` snapshots.
- **Effect:** 630 of the 5,336 top-level offers go, and the 108,626-offer position falls to
  36,109. The step 1 pin drops from 212 to zero, and from then on the guard asserts zero over
  both corpora and the played games.
- **What that means for the step 1 guard, as built.** Three assertions move, and the third is a
  loss that has to be made good:
  - the pin is a dict, `{"top-level": 90, "playtest": 122}`, and becomes zero on both;
  - `test_the_sheet_holds_over_games_that_were_actually_played` does not check inseparability
    today, so step 3 adds it there -- that is the "and the played games" above;
  - `test_offers_the_sheet_cannot_separate_reach_the_same_position` has nothing left to compare
    once the count is zero, and its `compared == 90` would be a guard of an empty loop. It is the
    evidence that made the 212 acceptable, so it is not simply deleted: the same property moves
    to this step's own guard, that every removed offer has a surviving twin reaching the same
    position, and the step 1 test keeps only the assertion that there are none.
- **Why here:** it needs step 1 first, because step 1's same-position check is its proof. It
  comes before the page work so the payload in step 5 is designed against the smaller lists.
- **Built.** 962 offers went, 630 top-level and 332 playtest: 5,387 to 4,757 and 2,616 to 2,284.
  The step 1 pin is zero over both corpora and over played games.
  - **The wheel draws exactly what it drew before.** The five recorded sow trees differ in one
    line each -- `turns_recorded` -- and not in a single node, lit tile or reach. Two of the five
    changed at all. And the play server's own candidate builder had ALREADY collapsed the same
    spellings: 870 offers in the Cloisters loop position produced 801 candidates before this
    change and 801 after, so the engine was carrying 69 turns that nothing downstream wanted.
  - **The capture tripwire says the same.** Across all 327 scenarios: 962 ids removed, none
    added, and the surviving ids keep their order in every one, so a saved search sees deletions
    and nothing else.
  - **One spelling is kept in three places and not one.** `route_variant_key` covers the
    Cloisters and the combined Kogge+Cloisters variants; a Kogge-only sow has no variant to
    dedupe, because its kept route IS its walk, and a plain sow from seven acolytes has the same
    problem. Both are deduped where the offers are built. NEITHER IS WITNESSED BY THE CORPORA --
    their Kogge-only sows have one order each and their deepest sow is five -- so both are
    guarded against the route options directly, swept to nine acolytes from every origin.
  - **`walks_reaching` is the inverse and is held to completeness, not soundness.** Every walk
    the generators allow is gathered and grouped by what it leaves, and the surviving spelling
    must report that whole group. Checking only that the walks it returns are valid would pass on
    a function that returned one and dropped the rest, which is the bug that would strand a
    player mid-wheel.
  - **The translation on read refuses four ways**: an id matching nothing, no stored fields, a
    field differing outside the route, and two offers both matching. The last two cannot be
    witnessed through a replay -- a set of placements never identifies one offer, the shallowest
    here is shared by 45 turns, so an ignored field is caught by the ambiguity check instead --
    so both are put to the function directly, and the ambiguity one with the engine put back to
    offering every spelling.

### Step 4. Join the walk by id (finding 1)

- **Change:** `sow.py` works out the walks once per position, builds the tree over every offer
  including hiring ones, and lists decision ids on each leaf. The page deletes `walkedSoFar` and
  keeps the offers under the node it stands on. The five recorded trees are re-recorded.
- **Guard:** at every leaf of the nine playtest trees, the page's filter keeps exactly that leaf's
  ids. This replaces the hand-typed ids of finding 8.
- **Effect:** 394 ambiguous sets of 4,646, and the route clause can no longer switch itself off.
- **Checked already:** in the 23 corpus positions with a resolution-level hire, the tree's walks
  and lit tiles are identical with and without the hiring turns.
- **Built.** 405 ambiguous answer sets of 4,646 with the walk joined and nothing else, which is
  the figure this step was predicted at.
  - **The ids go on every node and not only on the leaves.** An offer's walk does not always end
    at a leaf: where a plain sow finishes on the tiles a Cloisters sow walks over, the node is an
    `omit` question for the Cloisters turns and the plain turns end there with the question still
    to come. On leaves alone the ids covered 684 of the Cloisters loop position's 801 offers, and
    the page would have lost the other 117 at the moment it narrowed.
  - **A walk in progress and a finished walk are two different answers**, which the tree makes
    plain: the turns below a node are what may still be reached, and a node's own ids are what
    ends there. The old prefix match had the same rule in its last line.
  - **A declined question is a way down the tree.** `skip` is followed as well as `next`, or a
    walk standing on a declinable question would drop every turn that declines it. No committed
    recording witnesses this -- their only `skip` is on a root, where the page narrows nothing --
    so it is guarded by hand.
  - **The recordings changed in nothing but their ids.** Every node, lit tile, reach and count is
    byte-identical; what the wheel draws did not move.
  - **The hiring turns are in and nothing else moved**: over the 23 positions, 441 turns went from
    left out to named, and not one node, lit tile or reach changed.
  - **The walks are worked out once per sow**, which took the 318 trees of the two corpora from
    6.1 seconds to 2.9 against 0.2 for the enumerations they are built from. Guarded by counting
    the questions put to the engine rather than by timing them.

### Step 5. The page narrows the answers through one table, in three pieces

- **5a.** `/actions.json` carries each offer's answers beside its raw fields. Nothing reads them.
  They are added in the route's projection, and `Session.legal()` is not changed.
  - **Built.** The route decorates each whole turn with `answers_for`, and publishes the question
    table and `inseparable` beside them. A decision that is not a whole turn carries no answers at
    all rather than an empty set, since the two would read differently to a page that narrowed on
    them -- and the position the main guard walks to offers nothing else, so that claim has a test
    of its own at the opening of a game.
  - **The wire grows by a third while both are carried**: 773 KB to 1,017 KB at 587 offers. 5c
    takes the raw fields off and is where the saving is.
- **5b.** `liveStillOffered` becomes a loop over the table and reads the answers. The clause
  filter stays in the page for this one pull request, as the thing to compare against.
  - **Built.** Nine rows, one per question this board has a control for; the other eight are
    published and named as not askable here yet. The two filters are driven side by side over
    every offer in both corpora, answer by answer in the order a player gives them, and keep the
    same turns at every step.
  - **The match mode is the board's and not the sheet's.** Step II accumulates, because a
    taxation gain is taken a resource at a time and taken in full; an arrangement and a payment
    are compared whole; an ordination is matched by the KIND of step its box draws, because how
    many is a question this board does not ask yet. The sheet's own `match` field describes the
    answer and not the control.
  - **Driving the filter towards each offer found finding 4's third class**, measured by the page
    rather than counted on paper: an ordination mixing kinds is dropped by its own answers,
    because each box names one kind. Over both corpora that is 35 turns, beside 255
    `build_roads_deferred` and 68 `construct_building_and_road_deferred` whose resolutions no box
    names at all. All three are pinned.
  - **The unbuilt box's rule cannot be reached through the controls**, because `putResourcesDown`
    empties every answer that follows from a resolution on each change of box. It is kept anyway
    -- it is about what an unbuilt picture MEANS -- and held by handing the filter that state
    directly.
- **5c.** The raw fields leave `/actions.json`, in the board's projection. `Session.legal()`
  keeps them: it fills each decision's stored `fields`, which step 3's translation reads. The
  tests that change are the ones on that route in `tests/test_board_server.py`. The clause
  filter, the dressing in `liveTurnOffers` and `allocNetOf` go. The status line names the
  questions that still differ.
  - **Built.** A whole turn is sent as its answers, its cost and nothing else. `liveTurnOffers`
    hands on `{id, answers, allocCost}`; `answersFromFields`, `allocPairsOf`, `allocNetOf` and
    `liveStillOfferedByClause` are gone, and with them the last place the page read a field and
    decided what it meant.
  - **The saving, measured through the server's own shaping rather than a sketch of it**
    (`_probe/seam_measurements/wire_sizes_after_5c.py`, which weighs one position in all three
    shapes). At a 753-offer position the payload goes 1.22 MB before 5a, 1.79 MB while both were
    carried, and 0.72 MB now -- 18, 29 and 13 KB gzipped. At a 10,760-offer position, 18.28,
    26.74 and 11.20 MB -- 268, 445 and 186 KB gzipped. **The fields were 58% and 60% of the raw
    payload.** The plan's earlier estimate of 13.0 MB falling to 2.9 MB was measured against a
    hand-built sheet dumped without indentation; the 2.9 MB was never the payload a browser would
    have been sent.
  - **What is left is mostly whitespace.** The indent the route has always used is 37% of the
    remaining 11.20 MB; unindented it is 7.09 MB. Reported, not changed -- it is a question about
    the route's serialisation and not about the seam.
  - **`allocation_cost` is published because it does not follow from the answer.** An arrangement
    says where the acolytes ended up; what it cost in moves is a separate fact, and **100 of the
    corpus's 2,196 arrangements spend more moves than their outcome lifts** -- an acolyte dragged
    out and back, or routed through the Road Engineer. The page needs the cost to charge the turn
    and cannot recover it from the answer.
  - **Two spellings of one sow are one key.** The three question functions compared origin and
    route field by field; they now compare `sowKey(answers)`, the tile and the walk together. The
    tile belongs in the key because two tiles can be reached by one walk and read different duty
    values -- a key naming only the walk would show one tile's number against the other's action.
  - **A position with no offer left says nothing rather than falling over.** That is the dark
    confirm this plan exists to explain, and the status line is the only thing on screen that
    could say why; it is held by a guard of its own.
- **Guard for 5b and 5c**, driven from leaves the server built and never from typed ids:
  - For every offer in the whole corpus, giving the filter that offer's own answers keeps exactly
    the offers that share them.
  - Driving the page's own filter under node towards each offer in turn: every question it asks
    removes at least one offer, the walk ends on that offer alone, and the confirm lights then and
    not before. The 155 named cases of step 1 are among them -- the Infirmary, the Mill and the
    Chapter House, where the board says the building is in use rather than asking.
  - **Two answers must be normalised before they are compared, and the guard above cannot catch
    it.** Held in 5b by pressing a two-resource gain backwards and by dragging an acolyte out and
    back. Feeding the filter an offer's own answers back passes whether or not the page
    normalises, because the spelling it is given is the spelling it holds. So, separately: a step
    II pressed in any order matches the offer, and an allocation moved out and back matches the
    offer that moves nothing. 33 offers in the corpus carry a step II the engine did not leave
    sorted, and 12 allocation outcomes are reached by more than one path -- abbey to fields
    directly, or abbey to the Road Engineer and on to fields. Read literally, the page would
    refuse a player who pressed the second spelling of a turn that is on offer.
- **Speed is not a concern.** See finding 7. The side-by-side comparison in 5b is there for
  behaviour.
  - In 5b, the clause filter and the table filter keep the same ids after each answer. In 5c that
    comparison goes with the clause filter it compared against; what remains is the table's own
    guard, that an offer's answers keep exactly the offers sharing them.
- **Give Alms (#499):** it becomes one row compared whole, like allocation. Nothing needs
  unpicking.
- **Effect:** no dark confirm without a reason. At the 7,796-offer position the payload falls
  from 13.0 MB to 2.9 MB before compression.

### Step 6. Hire (finding 2), in two parts

- **6a.** Carry the pressed building as a live question, by the rule in the design section, and
  never as an equality filter. Where every offer hires the same building, the board says it is in
  use and what it costs. Alone this only splits off the no-hire turn (394 to 393).
- **6b.** Add a payment control when the remaining offers disagree on what pays for a hire
  (393 to 119).
- **Why before step 7:** in played games the payment settles 71% of the ambiguous sets, and the
  smaller answers 6% if they are carried first. The playtest corpus says the opposite only
  because nothing is hired in it.
- **Built, as one pull request.** The hire is a row with the live-question rule in it and the
  payment is a row that accumulates; the presses are a card's Hire mark and, where the offers
  disagree, the resources they name standing in the same plate.
  - **The rung down is 409 and not 410.** The table above keys that row on the buildings a turn
    PAYS FOR; `hired_building_id` is what the sheet publishes as the hire and what the board now
    carries, and under it the corpus goes 405, 409, 119. Either key reaches the same 119, and
    either way 6a alone makes the board worse, which is why the two landed together.
  - **The payment is keyed by building because a turn may pay for two**, and because **1,683 of
    the 1,882 turns that pay for a hire pay for a building nobody pressed** -- 1,441 of them for
    nothing else. The Cloisters and the Kogge are hired by WALKING, so an answer hung off the
    press would have missed most of the payments there are. A turn pays for at most two.
  - **So it accumulates, like taxation's step II.** The cards are pressed one at a time and a
    half-answered payment is a prefix of the answer. The sheet still calls the answer `whole`,
    which describes the answer and not the control, exactly as 5b found for the ordination.
  - **What a wildcard will take comes off the offers.** The choice exists only where the Merchant
    shows the Cornucopia, and which resources are affordable is a rule read against a stock this
    board does not hold -- so the buttons are the resources the turns still standing name, and
    where they name only one nothing is asked.
  - **Carrying the hire opened a dead end, and it is closed from both sides.** A hire is pressed
    BEFORE a picture, so a player could pay for a building and then choose a box no hired turn
    reaches: **in 51 walks of the corpus a box narrows which hires and payments any turn still
    holds**, the Tithe most often, because nobody hires an Infirmary to take a tithe. The press
    is now absent where no turn on offer takes the card, and a payment already pressed is put
    down by `reconcileHire` -- the fifth member of the `reconcile` family, each of which exists
    because an answer outlived the question. A guard pins that every member is called.
  - **Measured through the board's own filter**, with the walk unanswered so it is a floor:
    1,874 of 4,757 offers settled to one before, 1,951 with the hire, **1,994 with both**.
  - **The wording where nothing is asked.** Where every turn left hires the same building the
    card says it is in use and still prints the price. That covers the hire a route demands,
    which the engine's own reason cannot carry: `hired_building_id` names no building there.

### Step 7. The smaller answers, by weight

- Donated building, construct answers and ordination count (119 to 43, and all 75 in the
  playtest corpus). This also makes the 44 unreachable turns of finding 4 reachable.
- Bank, Wagon Yard, Scriptorium and Customs House (43 to 0) -- in fact the first three reach zero
  and the Customs House settles nothing at all; see 7c.
- **In three pull requests, because the first bullet is two unrelated controls.** 7a is the
  ordination; 7b is the donated building and what is built; 7c is the four buildings. Each only
  narrows further, so unlike step 6 they do not have to land together. **Measured before any of
  them was written**, by grouping the corpus on what the board carries after step 6 and asking
  which remaining answer would separate what is left: donated building 41 groups, Bank 37,
  construct 21, ordination 15, Scriptorium 4, Wagon Yard 3, Customs House 2.
- **7c. Built: the last four questions, and the ambiguity is gone.**
  - **Three of the four are a yes and nothing more.** The Scriptorium stands an acolyte in, the
    Customs House carries a taxation majority, the Wagon Yard takes a free hire; each is used or
    it is not, and what it then does is the engine's. One press on the card answers it, and the
    row compares the SHAPE of the answer rather than spelling what the engine put in the field.
  - **The Bank is a yes and two more things.** It is live in 8 groups of offers: 6 turn on whether
    it pays at all, one on how much silver, and one on which of the turn's two hires the silver
    covers. So the first press pays a silver, another press pays another where a turn still takes
    it, and the covered hire is named on its own card. **The resource it replaces is never asked**
    -- it never separates two turns in a group, and where the Bank covers a hire it is that hire's
    own resource in all 35 cases.
  - **The silence rule became a table.** Five questions now have a silence that can mean "not
    used", and each is measured among the turns the player's own PRESSES leave standing. Measured
    under one another they would each be reading the live values under the other four's reading of
    the live values, which is a loop with no bottom -- step 6 said so as a note when the hire was
    the only one, and it stopped being a note the moment there were five.
  - **The Customs House settles nothing, which this plan did not say.** It is live in two groups
    and in both the turns are already told apart by what taxation's step II takes. **Three of the
    four reach zero and the fourth is carried anyway**: the invariant is that every answer is
    askable, not that every answer happens to be the last difference in this corpus. 43 becomes 7
    with the Bank, 0 with the Bank, the Scriptorium and the Wagon Yard, and 0 with all four.
  - **And `payWithTheBank` was carrying a branch that said nothing**, found by a mutation that
    changed no behaviour: at nought silver the only way no turn wants more is that no turn uses
    the Bank at all, and then the press should pay nothing rather than one. The branch is gone.
    (So is the function, since: the Bank is pressed on the player's own counters and is a count
    rather than a silence -- "The Bank: what is left, in order" in
    `ui/board_v2/docs/buildings_brief.md`, step 3.)
  - **Every question the sheet publishes now has a row.** The status line's "not on this board
    yet" is still written and has nothing left to say about a whole turn.
- **7b. Built: a card is named, and a road is laid by pressing the box again.**
  - **Construct was two answers and not one.** Which building is put up and how many roads are laid
    are asked by different controls, and the engine already keeps them in two fields; the sheet
    split them, so each is matched on its own. 17 answers became 18 over the same 25 fields.
  - **The roads cross the seam as a number.** `construct_plan` is a phrase the engine composes --
    "road", or "road + road_engineer_extra_road" where the Road Engineer bought another -- and a
    board counting the pluses would be a second parser for a string with one author, which is
    finding 1 in miniature. `roads_in_construct_plan` is the engine reading its own sentence and
    the projection publishes the count.
  - **Donating a building and putting one up share one field**, because **they are never asked at
    once**: each belongs to a resolution and a turn has one. Measured over both corpora, 46 groups
    disagree about which is donated and 56 about which is built, and **not one group disagrees
    about both**. The box that is chosen says which question the field answers.
  - **The cards on offer are the offers' own**, measured without the question's own answer so that
    naming one does not take the others off the board -- the payment presses' rule, and the
    cornucopia's before them.
  - **A road press is the ordination press one answer over.** Choosing Construct Road lays one,
    because every road plan in the corpora lays at least one; pressing again lays another, and a
    road no plan still on offer lays is refused.
  - **And asking the two press questions after writing the state was a real fault**, found by a
    mutation that should have been caught and was not: `roadPressOf` compared the press with
    `S.duty` AFTER `S.duty` had been overwritten, so it answered yes to every first press --
    choosing Construct Road from another action laid a road, took the accumulating branch, and
    never put the other action's tithe and arrangement down. Both questions are asked before
    anything is written now, and a guard drives that arrival.
  - **Measured one answer at a time**, from 105 after 7a: the donated building alone reaches 64,
    what is built 92, the roads 102, **and the three together 43 -- with the playtest corpus at
    zero**, which is where the plan said this bullet would land.
- **7a. Built: an ordination is pressed one step at a time.**
  - **The two boxes on that tile are STEPS and not actions.** Ordain and Mission both resolve to
    `ordination` and differ only in `engineStep`, so a turn is a sequence of them -- and the
    engine offers one ordain, two ordains, one mission, two missions, ordain with mission, and
    ordain twice with a mission. The board matched on the KIND its box drew, so two ordains and
    three were one answer and "some of each" was no answer at all.
  - **A press adds a step**, as a counter press adds to taxation's step II, and pressing the other
    box adds one of the other kind rather than starting again. Both routes into an action --
    the picture and the mark -- now write that through one function, `takeTheBox`, which is the
    fault the note in `pickAction` records happening once already.
  - **The order is not an answer.** The engine spells every mixed ordination ordains-first and
    offers no other spelling of the same multiset, measured over both corpora; so the steps are
    compared as a multiset and the two kinds may be pressed either way round.
  - **This closes finding 4's third class.** 35 turns the board could not reach are reachable,
    and the guard that used to exempt them from the filter's "keeps its own turn" claim now
    includes them. **119 sets of offers become 105, and the playtest corpus 75 becomes 45.**
  - **And it opened a dead end, closed the same way step 6's was.** Pressing Ordain a third time
    where the longest turn takes two would leave every question answered and nothing matching, so
    a step no turn still on offer takes is refused rather than added. That is the second step in a
    row to need this; see the tenth revision.
  - **The line names the steps rather than counting them**, because two ordains and an ordain with
    a mission are different turns. It asks the server for nothing: the ceiling is the length of
    the longest turn still on offer, so an Infirmary buying a third step moves the number by
    changing which turns are offered.

### Step 8. Committed steps (finding 5)

The board reads and sends `turn_step` decisions. This is a separate piece of work that the step 5
table makes possible, because answers can be re-applied after a step is sent.

- **Built.** `LEGAL.turn_step` has been in every payload since the server was written and nothing
  on the page looked at it. Over five seeded two-player games, **123 of the positions offering a
  committed step** could not have one sent from this board.
- **A step is narrowed and not built**, by the same rule the turns are, over a list of its own:
  which card, which direction, how much, and what pays to hire it. The send lights when one step
  is left, which is the turn's own rule read again for a smaller list.
- **What a step asks, measured over played games:** the cards that offer one are the Grain Store,
  the Stone Yard, Indulgences, the Pulpit and the Wagon Yard; the directions are the six buy/sell
  pairs and the Brewery's; **a card is never offered from two sources at once**, so the source
  follows from the card and is not asked; **the amounts run from one without a gap**, so they are
  pressed up; and the hire payment takes two or three values on a market card, which is the
  cornucopia's question one object over.
- **The turn survives a committed step and nothing else**, which is the claim this step waited for
  the one table to make. The re-read after every send clears what the last turn said -- rightly,
  since a seat once opened its turn holding the previous seat's lift -- but a conversion at the
  Grain Store moves the position and leaves the player standing in the same turn. Clearing there
  would be the board taking a turn back because somebody sold a wheat. **An answer is a thing a
  player said, so it is simply applied again to the turns the new position offers.**
- **And the half-built step goes even then**, because it has been sent and the engine takes one use
  of a building per turn.
- **The direction words are published and read through one key**, since the direction is the
  engine's own and the page must not spell seven of them. The lab lane holds that the page reads
  them that way; an engine-lane guard holds that every direction the engine can offer has a word,
  which is the half the lab lane cannot see.

### Step 9. The line says what an action pays, not only what it is worth

Independent of steps 1 to 8, and of the seam: it needs only the duty reading, which already
exists.

**Built so far, in three parts.** Produce (#518): `capture_duty` publishes a `payout` beside the
effective duty value, read off the projection it already takes, and the line states
"Produce Wheat (DV 2) -- 4 wheat (+1 Fields, +1 Well)". Devotion and Silversmith (#519), where the
Piety track's top is the one thing that makes a yield different from a stock: what the marker did
is asked of `piety_delta`, and where the promises came to more than the move the line names the
ceiling instead of listing sources it cannot honour. The Chapter House's second acolyte needs
nothing of its own -- every special activity pays one per acolyte, so the placement it buys
arrives as "+2 Fields" against the activity's own name -- and is pinned as one claim rather than
two.

The Mill (#523), which is the one entry of the sixteen that is a PRICE rather than a raise or a
yield: it waives the spending of up to two wheat on Give Alms and on ordination, so the reading
publishes `cost` beside `payout` and the two lines that ask a question of their own carry a clause
saying what the answer costs -- "Ordain, Ordain, Mission (3/3) · costs 1 wheat (2 waived, Mill)".
The clause arrives with the answer and not before: a turn the engine has not been narrowed to has
no price to state, which is the payout line's own rule.

**Left:** the Road Engineer's extra deferred road. The live-question clause below is dropped; see
there for why.

- **The problem.** Four of the sixteen entries in `duty_enhancements.py` raise the effective duty
  value, and the board now prints those as "DV 2 + 1 (Infirmary)". The other twelve change what
  an action PAYS OUT or costs, and the board says nothing about any of them. So a seat with an
  active Well takes Produce Wheat under a line reading "Produce Wheat (DV 1)" and receives two
  wheat. The number on screen is not the number the player is owed, which is the trap
  `engine_and_ui_overview.md` names in its own closing section.

- **The two sentences are different shapes, and must stay different.** A duty-value raise changes
  how many things you may do, and belongs inside the DV. A yield raise changes what the one
  action pays, so the DV is left alone and the bonus goes on the payout side:

      Allocation   (DV 1 + 1 (Infirmary)) -- move an Acolyte (2/2)
      Produce Wheat (DV 2) -- 4 wheat (+1 Fields, +1 Well)

  Produce is the clearest case because it asks nothing: the seat always takes the maximum, which
  is the effective duty value plus the bonuses. Its line states an outcome rather than a question,
  and never gates the confirm.

- **Measured over the top-level corpus**, across 427 produce groups sharing a sow, a tile and a
  hire: the amount received is the effective duty value plus +0 in 360 groups, +1 in 64 and +2 in
  3. The three are two different sentences and the wording must tell them apart --
  `produce_wheat_fields_and_well_001` is one acolyte on Fields and an active Well, which reads
  "+1 Fields, +1 Well", while `produce_fields_chapter_house_two_acolytes_001` is Fields alone with
  a second acolyte the Chapter House allowed, whose bonus scales, and reads "+2 Fields".

- **No engine work.** Applying the turn already emits it. In the first of those two scenarios:

      building_bonus         building=well   wheat_bonus=1 base_amount=2 total_amount=4
                             player_bonus_amounts='1,1' player_bonus_sources='fields,well'
      special_activity_bonus activity=fields wheat_bonus=1 base_amount=2 total_amount=4

  So the reading can carry the payout the way it carries the raise: apply the offered turn in a
  sandbox and report what the turn said. `player_bonus_sources` is already the list to print, and
  `player_line_suppressed` on the Well's event says something already decides which event speaks
  for the player -- the board should follow that rather than invent an order of its own.

- **Scope beyond produce.** The same twelve cover Devotion and Silversmith (+1 piety, +1 silver,
  each from both a building and a Special Activity), the Chapter House's second acolyte, the Road
  Engineer's extra deferred road, and the Mill, which WAIVES up to two wheat of a cost rather than
  adding a yield.

  THE MILL IS A THIRD SENTENCE AND IS BUILT AS ONE. It touches Give Alms and ordination, where the
  player chooses the amount, so the payment is already on the line and the clause states what that
  payment costs rather than restating it: the seat must HOLD everything it names -- the card's own
  "a 3rd wheat must be held and spent", which #522 made the engine enforce -- and spends only what
  the Mill has not waived. Asked directly before any wording was settled, and the answer was
  "costs 1 wheat (2 waived, Mill)" over the two alternatives, and that the clause should speak only
  once the choice is made rather than while it is open.

- **While a question that changes the payout is live. DROPPED, and not built.** The line was to
  state what the confirm would send now and also name what the live question would add and what it
  cost:

      Unpressed:  Produce Wheat (DV 2) -- 3 wheat (+1 Fields). Well for hire: +1 wheat for 1 silver.
      Pressed:    Produce Wheat (DV 2) -- 4 wheat (+1 Fields, +1 Well)

  THE CARD ALREADY SAYS IT, which is the reason this is not being written. Pressing Hire turns the
  building's card the seat's colour and the price is shown on the card that charges it, so the
  second sentence would advertise, beside the action, a thing the board states where the decision
  is actually made. Asked for directly: "I don't think it is necessary to write that any building
  was hired... I see I have hired well as the text becomes my player colour and cost for hire is
  deduced, is that not enough?"

  AND THE LINE ALREADY ANSWERS THE QUESTION IT IS FOR. What the player needs is the amount the
  turn they are now holding will pay, and that is what it states: press Hire and it reads "4 wheat
  (+1 Fields, +1 Well)"; press it back off through Redo turn and it reads "3 wheat (+1 Fields)".
  The press is how the player learns what the Well buys, and nothing was spent to find out.

  AND THE LINE NEVER SAYS A BUILDING WAS HIRED, by the same decision: an owned Well and a hired
  Well both read "+1 Well". What the line is for is what the turn pays, and who owns the building
  is not part of that sentence.

- **Guard.** For every produce offer in the corpus, the amount the line states equals the
  resource delta of applying it; and the named sources are exactly the ones the turn's own events
  report.

  AS BUILT, THE DELTA IS COMPARED WITH THE TURN'S OWN PRICES ADDED BACK. A Well that costs one
  wheat and pays one wheat back nets to nothing, and the line speaks for the ACTION rather than for
  the whole turn -- so the hire payments in that stock are added to the delta before the two are
  compared. 99 of 834 payout offers in the corpus pay a hire in the very stock the action pays,
  most of them the sow's own Kogge and Cloisters, which have nothing to do with the payout at all.

  AND PIETY IS COMPARED WITH THE MARKER AND NOT WITH A SUM. The track stops at twelve, so what a
  Devotion turn pays is what `piety_delta` says the marker did; the promises can come to more, and
  `capped` is what says so.

## Decisions needed

None are open.

**The withheld plain action was a bug and is fixed** (#501). The Well, Quarry, Chapel and Mint add
to an action rather than enabling it, so `legal_actions` now offers the plain turn beside the
hired one, as allocation always did for the Infirmary. 18 of those forced hires were paid in a
resource the action does not produce, so the player lost stock to a decision never offered. The
repository's own audit vocabulary agrees: 15 hire frontiers that classified as "enabling" now
classify as "improving".

Two earlier questions are answered. "No hire pressed" means "hire nothing" only where not hiring
is among the live offers. Saved transcripts are translated on read in step 3.

## Will this hold for a four-player game online?

Yes for the part this plan covers, which is how one seat picks a turn. An online game also needs
server work the plan does not include, and one thing blocks any four-player game today.

### Why the design holds

- **Latency.** Every press is narrowed in the browser. The network is used once to read a
  position and once to send a decision id with its token, so the sow never waits on the server.
- **Authority.** The decision is still an id that the engine matches against its own offers,
  which is what section 8 of `playable_board_plan.md` asks for.
- **Four seats.** There is no hidden information, so one position serves every seat. Only the
  acting seat needs the tree and the offers.
- **Size on the wire.** Workable once the offers are sent as answers and compressed. At the
  7,796-offer position of finding 7:

| Payload | Raw | Gzipped |
|---|---|---|
| `/actions.json` as served today (sent uncompressed) | 13.0 MB | 186 KB |
| The same offers as answers (step 5) | 2.9 MB | 72 KB |

The 108,626-offer position is 1.0 MB gzipped as answers, before step 3 shrinks it. Step 2 stops
four clients each causing an enumeration.

### What it needs beyond this plan

- **Seat identity.** `/decide` does not know who is asking, so any client holding the token can
  play the acting seat. `/restart` takes no token at all.
- **One decision at a time.** Requests run on threads and nothing locks the session, so the token
  check and the apply are not atomic. The cache in step 2 needs the same lock.
- **Telling the other three boards.** A board re-reads the position only after its own send, so
  the other seats need polling or a push.
- **Hosting.** The server holds one game in memory and binds to localhost.
- **Watching a turn.** Because narrowing is local, the other seats see a turn arrive whole. The
  answers from step 1 are what a remote board would animate. Several walks can end in the same
  turn, so an id does not say which was walked; the acting board should send its leaf id
  alongside, for display only.

### The blocker today

A four-player game cannot get past round 14. It is the turn limit described under "Found in
passing": the 52nd turn is the last one the engine accepts. Over the board's server the refused
End Turn is not caught by `/decide`, so the client gets a closed connection and no reply.
Reproduced over HTTP at 4 players, seed 7, decision 123 of seeded random play.

## How the numbers were measured

The scripts are in `_probe/seam_measurements/`. Its README lists each one, what it measures and
where this document uses it, and `recorded/` holds what each printed.

- Python 3.13, calling `legal_actions` on the corpus. Scope and key are stated with each table.
- Answer sets group offers by the fields named in each table row. The walk is recovered with the
  same engine functions `sow.py` uses.
- "Same position" means equal `GameState` after applying the offer and then `EndTurnAction`.
- Page behaviour comes from running the template's own `walkedSoFar` under node.
- Random games use `Session.start` and `random.Random(seed).choice` over `legal_actions`, so a
  change in generation order changes the game that is played.
- Played games are the seven listed in `recorded/ambiguity_one_spelling_by_source.txt`. They are
  random play, and the three- and four-player ones stop at the turn limit.
- Timings are from the sandbox on this machine, one run each.
- **`ambiguity_board_coordinates_one_spelling.py` was corrected in step 4.** It recovered each
  offer's walks locally, matching the kept route exactly -- right while the engine spelled every
  order, and wrong once it kept one: a surviving offer is reachable by every walk that lands on
  its placements. Undercounting the walks overcounted the ambiguity, at 393 against the true 405.
  It asks `walks_reaching` now.
- **Steps 1 and 2's numbers are from the committed guards, not from `_probe/`.** They are asserted
  in `tests/test_board_offer_sheet.py` and `tests/test_one_enumeration_per_position.py`, so they
  are re-measured on every run rather than recorded once. Where a number there is a floor rather
  than a pin, the test says which and why.
- Played-game figures for step 1 are three games at two players, seeds 1234, 404 and 7, played to
  the end -- about a hundred decisions each -- taking a committed step whenever one is offered.
- Wire sizes are `json.dumps` of the payload, raw and through gzip at level 6.
- The four-player blocker was sent as real requests to `tools.board_server`.

## Found in passing, not part of this plan

These are engine facts at commit `14342a0`. A fix for the first two was written and then removed
at your request, so none of this is applied. Each deserves its own ticket.

- **Games end early.** Every generated game ends when the ship reaches pilgrimage site 4. That is
  19 completed rounds on the printed timeline (sites at rounds 1, 7, 14, 20) and 16 to 22 rounds
  across 12 rolled seeds. The intended length is 26 rounds. The current rule is the "Fourth-season
  game end" in `docs/rules/RoundEnd.md`.
- **Three and four players stop sooner still.** A round is every player taking one turn. The
  engine also counts individual turns and refuses any turn after the 52nd
  (`max_absolute_turns` in `configs/timing.json`). 52 turns is 26 rounds for two players, but
  only 17 full rounds for three and 13 for four. End Turn is offered and then refused.
- **A Quarry hire is offered and then refused.** `produce_stone` hiring the Quarry from the market
  for silver is offered to a seat with one silver and fails with "Resources cannot be negative".
  Seen under seeded random play at 3 players seed 3 (decision 91) and 4 players seed 11
  (decision 59).
- **A hire that cannot be declined -- FIXED in #501.** `_legal_action_variants_for_resolution`
  returned only the hiring versions of Produce Wheat, Produce Stone, Devotion and Silversmith when
  the Well, Quarry, Chapel or Mint could be hired. The plain action was not offered: across those
  four resolutions, 0 of 800 groups in the top-level corpus offered both. `overview.md` says a
  hire "must remain an explicit decision". It now offers the plain turn beside the hired one, and
  step 1's guard holds it: of the 155 groups that must hire, not one is a Duty Bonus building,
  over the corpus and over played games. The refused Quarry hire above came out of the same
  function and is not fixed.

The turn limit and the Quarry hire are the same class of fault as the rest of this document: the
engine offers a turn that cannot be taken. One guard covers the class: seeded random games at two, three and four
players in which every offered action must apply. `turn_limit_in_the_engine.py` and
`quarry_hire_refused.py` are that guard in script form.

## What changed in each revision

### First revision

- **Step 0 added.** The measurement scripts are saved and re-run.
- **One spelling per sow moved up**, from step 7 to step 3. It is no longer described as a
  Cloisters matter, and it gained a transcript migration.
- **The table step split in three** (now step 5), with a guard driven from server-built leaves.
- **`undecided` became two things:** `inseparable` from the server, and the questions that still
  differ, worked out by the page.
- **Attributed fields listed**, with the evidence for each.
- **Scope and key stated with each table.** The 3,639 and 844 against 3,652 and 841 is the
  ordination key, not the corpus.
- **Finding 2 restated** with the 28, 344 and 344 split.
- **Finding 3 gained a column** for the counts after step 3.
- **Dressing cost at scale measured** and added to finding 7.

### Second revision

- **The live-question rule added** to the design, in place of a default answer for the hire.
- **The zero stated as an absolute**, over the top-level corpus, the playtest corpus and seven
  played games. Step 1 pins 212 over the whole corpus until step 3 and asserts zero after it.
- **Reachability restated** as answering only live questions, with a reference walk in step 1
  that the page's filter must reproduce in step 5.
- **Step order kept**, with the played-game weights that support it.
- **A fourth item found in passing:** a hire that cannot be declined.

### Third revision

- **Step 9 added:** the line says what an action pays. Yield bonuses are a different sentence from
  duty-value raises -- "Produce Wheat (DV 2) -- 4 wheat (+1 Fields, +1 Well)" -- and the board
  currently says nothing about the twelve entries that are not duty-value raises. Measured, and
  shown to need no engine work.

### Fourteenth revision

Written after step 8 was built, which is the last of the seam work.

- **The board can now take every decision the engine offers it.** Whole turns since step 5, every
  answer in one since step 7c, and committed steps since this one. Finding 5 is closed.
- **One rule had to be loosened rather than added**, and it is the only such change in nine steps:
  "every position is a new question, so nothing is carried into it" was written for a seat opening
  its turn holding the last seat's lift, and it was right about positions reached by a turn. A
  committed step reaches a new position inside the same turn, so the rule needed the exception
  rather than the board needing a second store of answers.
- **A step's questions needed no new vocabulary.** Narrowing a list by what has been pressed,
  measuring each question's values without its own answer, pressing a count up while the offers
  still take one: all three were already written for the turn, and the step's filter is the fourth
  thing to use them.
- **What is left of this document is step 9**, which was never about the seam, and finding 4's two
  remaining classes of unreachable turn, which wait on the map.

### Thirteenth revision

Written after step 7c was built, which closes steps 5 to 7.

- **No two offers the engine makes share a complete answer set, and the board can now ask for every
  answer in it.** That was the separation invariant this review opened with; it is held by a guard
  over both corpora rather than by argument.
- **A rule that was a note in one row is a table in five.** Whether a silence is an answer has to
  be judged against what was actually pressed, because judging it against the other silences is
  circular. Written once, it covers the hire, the Bank and the three one-word abilities.
- **One of the four buildings settles nothing**, which the plan assumed in listing them together.
  It is carried for the invariant and not for the count, and the difference is now recorded.
- **A second branch that said nothing, found the same way as 7b's fault.** Two mutation sweeps in
  a row have now found dead code by changing it and watching nothing happen. **A mutation that
  changes no behaviour is a finding about the code, not a gap in the guards.**
- **What is left of this plan is step 8** -- the board reading and sending committed steps -- and
  step 9, which was never about the seam. Finding 4's two remaining classes of unreachable turn
  both wait on the map rather than on anything here.

### Twelfth revision

Written after step 7b was built.

- **The pattern the eleventh revision named caught a fault, and the mutation sweep found it.** Both
  press questions were being asked after the state they compare against had been overwritten, so
  the road press answered yes to every first press. Nothing in the suite noticed; a mutation that
  removed the road seed passed, and chasing why passed found it. **A mutation that survives is
  worth reading before it is worth re-aiming.**
- **An answer can be two answers.** `construct` held the building and the plan because the engine
  keeps them side by side, not because a player says them together. Splitting it is what let each
  be matched exactly rather than whole.
- **A phrase the engine composes should not cross the seam.** The road plan is a sentence with one
  author; the count crosses instead, read by the engine's own function. Worth looking for the same
  shape in what step 7c carries -- the Bank's substitution is the candidate.
- **Four questions are left without a control**: the Bank, the Wagon Yard, the Scriptorium and the
  Customs House. They are 43 sets in the top-level corpus and none at all in the playtest one.

### Eleventh revision

Written after step 7a was built.

- **The dead end is a pattern and not an incident.** Step 6 opened one and step 7a opened another,
  both in the same shape: an answer the board can now give, pressed into a state no offer holds.
  Both are closed by refusing the press rather than by mending the state afterwards, which is the
  rule to carry into 7b and 7c -- **a new control should be read for what it can say that no turn
  on offer says.**
- **The ordination's "count" was the wrong name for it.** The plan asked for the step COUNT; what
  the turns actually differ by is the sequence, and a count could not tell two ordains from an
  ordain and a mission. Carrying the steps gives the count away for nothing and reaches finding
  4's third class as well.
- **`ANSWERS["construct"]` listed its two fields in the wrong order** -- `(plan, building)` where
  the wire carries `(building, plan)`. Only the names are read, so nothing behaved wrongly, but a
  measurement written from that table read a construct plan of "well". Corrected.

### Tenth revision

Written after step 6 was built.

- **Nothing in the engine changed, and nothing on the wire did either.** The hire and its payment
  were already published as answers by step 5a; step 6 is two rows in the page's table and two
  controls. That is what the seam was for, and it is the first step that shows it.
- **The hire's rung is 409, not 410.** The plan's table keyed it on the buildings a turn pays for;
  the board carries `hired_building_id`. The argument is unchanged -- 6a alone still makes the
  board worse and 6b still repays it -- and the table now says which key is which.
- **Most hire payments are for buildings nobody pressed**, which the plan had not noticed: 1,683
  of 1,882, and 1,441 of those for nothing else. The Cloisters and the Kogge are hired by walking.
  So the payment is keyed by building, and "the hire" and "what pays for a hire" are not two
  halves of one answer.
- **Carrying an answer can open a dead end as well as close one.** A hire is pressed before a
  picture, and in 51 walks a picture narrows which hires any turn still holds -- so the press had
  to be withdrawn where no turn takes the card, and a payment already made had to be put down.
  Neither was in the plan. **Every step after this one should be read for the same question**: an
  answer given early that a later press can contradict needs a way back that is not redo turn.
- **`reconcile` is now five.** Each member was written because an answer outlived its question,
  and the fifth was found by measuring rather than by playing. A guard pins that every member is
  called, so the sixth cannot be written and then forgotten.

### Ninth revision

Written after step 5 was built, in its three pieces.

- **The saving is 58%, not the four fifths this plan estimated.** The estimate weighed a
  hand-built answer sheet with no indentation against an indented payload; measured in one shape
  each through the route's own code, 26.74 MB becomes 11.20 MB at a 10,760-offer position. The
  prediction of 2.9 MB was never a payload a browser would have been sent.
- **37% of what remains is the indent**, which is a question about the route and not the seam.
  Recorded under step 5c and otherwise left alone.
- **One fact did not follow from the answers and had to be published beside them.** An
  arrangement says where the acolytes ended; what it cost in moves does not follow, because 100
  of 2,196 arrangements spend more moves than their outcome lifts. Every other field the page was
  reading turned out to be derivable or to be a rule that belonged in the sheet.
- **The filter found finding 4's third class on its own.** An ordination mixing kinds is dropped
  by its own answers; the first guard written for 5b asserted every offer survives its own
  answers and failed on exactly those 35 turns. That was the engine answering the plan's open
  question, not a broken harness.
- **Two of step 5's guards hold claims the corpora cannot witness** -- a key that forgets its
  tile, and a position with no offer left -- and both are held by handing the page that state
  directly rather than by walking a game into it.

### Eighth revision

Written after step 4 was built.

- **Findings 1 and 8 are closed.** The page no longer parses node ids; every node carries the ids
  of the offers whose walk ends there, and the filter is driven against every node of every
  committed recording.
- **The ids belong on every node, not only on the leaves**, because a plain sow ends at the omit
  question a Cloisters sow asks there. Leaves alone would have lost 117 of 801 offers in one
  position.
- **405 ambiguous of 4,646**, as predicted -- once the measurement script was corrected: it had
  been recovering walks by exact route order since step 3 and reporting 393.
- **The hiring turns are in the tree** and changed nothing else, as the step said they would.

### Seventh revision

Written after step 3 was built, from what its guards measured.

- **The second spellings are 962 and they are gone**, with the step 1 pin at zero. The wheel is
  unchanged: the recorded trees differ only in their turn counts, and the play server had already
  been collapsing the same spellings on its own.
- **Finding 6's "not only a Cloisters matter" is now explained**: a plain sow collapses from seven
  acolytes, the Kogge from one. Both are deduped and neither is witnessed by the corpora, so both
  are guarded against the route options directly.
- **The large position cannot be reached again**, because the 3-player game stops at the turn
  limit first. Its 108,626 and 72,517 are recorded as the motivating measurement; the deepest
  position reachable today loses 30% of its offers.
- **Step 3's guard carries the same-position claim** that step 1's pin used to justify, over all
  962 rather than the 212 that shared every answer.

### Sixth revision

Written after steps 1 and 2 were built and merged, from what their guards measured.

- **Six of the seven attributed sources are never witnessed** by the claim the evidence table
  made. The step 1 test rests on a source being set exactly when its building is, which does
  bite, and pins what the corpus can witness so the weaker claim cannot go quiet.
- **Two of the seventeen answers are invisible to the pin**, and so are both normalisations the
  sheet performs. The hire is guarded by the two tests that group on it; the normalisations get a
  guard of their own, and **step 5 gains a clause** for them, because feeding the filter an
  offer's own spelling cannot catch a page that compares literally.
- **Step 5's "189 named cases" was pre-#501** and is 155, which is what step 1 already said.
- **Step 3 now says which three assertions of the step 1 guard move**, and that the same-position
  evidence moves into step 3's own twin guard rather than being deleted with the count it
  guarded.
- **Played games are the stronger source**: 1,152 live-hire groups against the corpus's 99, 2,032
  that must hire against 155. A game cut off early reaches neither.
- **Step 2 is recorded as built**: four enumerations became one, the wheel projects nothing in an
  ordinary position, and the dropping of a held list is guarded in both directions.
- **"A hire that cannot be declined" is marked fixed**, since #501 is what fixed it.

### Fifth revision

- **The hire is declinable** (#501), so the four Duty Bonus buildings no longer withhold the plain
  action. The design section's worked example moved from 34 and 16 to 0 and 50, finding 3's first
  two rows from 394 and 393 to 405 and 410, and step 9's caveat is gone because its example is now
  reachable.
- **Step 6a and 6b should land together.** Carrying the hire alone now raises the ambiguous count
  rather than lowering it, because a declined turn and its hired twin part only on the payment.
- **"Decisions needed" is empty.** The withheld plain action was the last open question and was
  answered as a bug.

### Fourth revision

- **The live-question rule is written once.** Its parameters are in the sheet's question table and
  its logic only in the page. Step 1 lost its reference walk, and step 5 tests properties of the
  page's own filter.
- **Old transcripts are translated on read**, not rewritten, and the file is not marked.
- **Step 9 says what the line prints while a question is live.**
- **Step 5c is pinned to the board's projection.** `Session.legal()` is untouched.
- **The hire groups cite their key:** 189 and 65 under every other answer.
- **Filter cost recorded** in finding 7, as measured in the third reply.
- **Header and step count corrected** for step 9.
