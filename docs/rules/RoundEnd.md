# Round End (v5.8 Sandbox Scope)

## Implemented scope

The sandbox now executes an explicit round-end phase pipeline after the last player turn in a round.

Normal-round cadence:

- each real player acts once per round
- round length equals real player count (`2..4`)
- round-end pipeline runs only after the last real player turn.
- the Ship marker is the round marker in engine terms (`SHIP_ADVANCE`).

Setup-sow exception:

- `setup_sow` actions do not run this round-end pipeline.
- setup rotation remains `next incomplete setup player` until setup completes.

Implemented now:

- Excess resource cap (`stone` and `wheat` capped at 6 for each player)
- Round increment at round end (`ROUND_ADVANCE`)

  THE SHIP AND THE ROUND ARE ONE STEP, NOT TWO. The engine advances a Ship marker and then
  advances the round, and they are the same event told twice: in the physical game and in the
  previous UI the ship marker IS how the table keeps track of which round it is. There is no map
  for it to be on yet, so what it carries is the round number and nothing else. Counted as one
  step -- round advance -- and if a ship marker is later put on the map, it moves at round end.
- Season-end pilgrimage check from metadata rounds with Alms leader scoring
- Abstract Ship marker movement on a 26-step path
- Game-end trigger when the Ship returns to the pilgrimage site the game was set up on, which is
  the fourth season end and the end of round `max_rounds`
- Merchant movement once per round (not once per turn)
- Trade-route income after round-end Merchant movement
- Confession Box temporary piety, decided by each player for themselves in its own phase, before
  the marker is awarded
- First Player marker awarded on highest effective piety, ties walking clockwise from the
  current `start_player`

  WHICH IS WHAT THE RULES CALL "THE CURRENT HOLDER". The rule reads: *if more than one
  player shares the highest piety, the start player marker moves clockwise away from the
  current holder to the first tied player, who then decides who will be start player for the
  next round.* The marker sits with whoever begins the round, so "the current holder" is the
  seat the round was played from -- `state.start_player`, which is what the tie-break walks
  from, and `state.first_player_marker`, which is the same seat.

  THE FIELD USED TO MEAN SOMETHING ELSE and the two names were not the same seat: the
  marker was written to whoever WON the comparison, so a player who won it and then named
  somebody else kept it through a round they did not begin. That was the wrong rule --
  winning the choice and going first are different things, and only the second is what the
  marker is for. The award now names a decider and moves nothing; the selection places the
  marker on the player who was named.

  A CONSEQUENCE WORTH STATING: the current holder never wins a tie-break. The walk starts at
  the seat after them and reaches them last, so whenever two or more are tied somebody else
  is always found first.
- Start-player selection as a real decision by the marker holder, in its own phase

Not happening, in two different ways. `ROUND_END_SEQUENCE` in `pilgrim/rules/round_end.py` is
where this lives now, step by step and in order; what follows is the same thing in prose.

- **Unwired** -- dummy-acolyte season-end movement. `move_dummy_acolytes_end_of_season` is
  written and has its own tests, and nothing in the round end calls it, so no played game has
  ever moved a neutral group. What is missing is one call. Where inside the season-end block it
  belongs is the part that is genuinely undecided.
- **Inert** -- trade-route income. The step runs every round and pays nobody: a trade route is
  built on the map, and `resolve_trade_route_income` says so itself -- every `trade_routes_count`
  is 0 until map tile placement lands. The cornucopia case is the visible edge of it, a
  per-player choice deliberately not built for a step with no income to choose about. What is
  missing is a part of the game.
- Spatial board geometry and map-space calculations, which is the part of the game above and is
  not a round-end step.

## Round-end event order

For non-round-ending turns, the timing tail is minimal:

1. `TURN_ADVANCE`
2. `INVARIANT_CHECK`

For round-ending turns, event order is:

1. `EXCESS_RESOURCE_CAP` (emitted per player only when stone/wheat were actually capped)
2. `SHIP_ADVANCE`
3. on the last round only: `ALMS_SEASON_END`, `ALMS_SEASON_REWARD`, `ALMS_RESET`,
   `DUMMY_ACOLYTE_MOVE` (one per group), `GAME_END` -- and the pipeline stops there, so nothing
   below this line runs. The arrival back on the starting site IS the fourth season end; see
   "Game end, on the ship's return".
4. `ROUND_ADVANCE`
5. `ALMS_SEASON_END` (only when the new round matches optional pilgrimage-round metadata)
6. `ALMS_SEASON_REWARD` (move/forfeit outcome)
7. `ALMS_RESET` (all Alms markers to row 0)
8. `DUMMY_ACOLYTE_MOVE` (one per group, at a season end only; none at four players, which seeds
   no neutral groups)
9. `MERCHANT_ADVANCE`
10. `TRADE_ROUTE_INCOME` (one event per gaining player; emitted only when Merchant resource exists and trade route count is positive)
11. `CONFESSION_BOX_PHASE` (only when at least one player can reach a Confession Box)
12. `START_PLAYER_TIE_BREAK` (only when the marker is awarded here, and only on a tie)
13. `START_PLAYER_MARKER` (only when the marker is awarded here)
14. `TURN_ADVANCE` (to whoever acts next; skipped when the game is over, because there is nobody
    to pass to)
15. `INVARIANT_CHECK`

The round-ending turn stops at whichever of the boxes or the marker comes first.

If anybody can reach a Confession Box it stops in phase `start_player_confession`, with
`active_player` set to the first player owed a question, and steps 12 to 13 do not happen on this
action at all: each answer is its own action, emitting `BUILDING_HIRED` and `CONFESSION_BOX_BONUS`
for a use or `CONFESSION_BOX_DECLINED` for a refusal, and the last of them awards the marker.

If nobody can, the phase does not happen and the marker is awarded here, as it always was. Either
way the turn ends in phase `start_player_selection` sooner or later, with `active_player` set to
the marker holder, and `START_PLAYER_SELECTION` is emitted separately by that player's own action.

Guild interaction (v5.3):

- Guild Merchant movement is separate from round-end Merchant movement.
- When Guild is used during a turn, its `MERCHANT_ADVANCE` is emitted in the pre-sowing
  building-modifier window with `cause=guild`.
- If that same turn is also round-ending, round-end still performs its normal single
  Merchant advance later in this sequence.
- Trade-route income then uses the Merchant resource after that round-end Merchant advance.
- Result: a round-ending Guild turn can emit two Merchant advances total:
  - one pre-sowing from Guild
  - one in round-end step 9

## Excess cap

At round end, each real player is checked:

- `stone > 6` is reduced to `6`
- `wheat > 6` is reduced to `6`
- `silver` is unchanged in this milestone

Example event:

`EXCESS_RESOURCE_CAP: player_one stone 8 -> 6; wheat 9 -> 6`

Trade-route income phase interaction:

- excess cap remains the first round-end phase
- no second excess cap runs after trade-route income
- trade-route income can therefore move stone/wheat above 6 until the next round-end cap

## Start-player Confession Box

A phase of its own, `start_player_confession`, run after the round-end pipeline and before the
marker is awarded. It is `N` individual decisions, each made by the player it belongs to, in the
same shape as the setup sow.

- **turn order** means clockwise from the `start_player` the round was PLAYED from, which is the
  order that round was played in. It cannot mean clockwise from whoever begins the round to come:
  that is decided after the marker, by a player these boxes are still choosing.
- **who is asked** is only the players with something to decide -- an active Confession Box of
  their own, or an affordable hire (`opponent_active_hire`, then `live_market_hire`). A player
  with no option is skipped rather than shown one answer, and if nobody has one the phase does not
  happen at all.
- **affordability is re-read at each question**, because an earlier hire in the same phase can
  take the last of the resource off a later player.
- **hired uses pay** the current Merchant resource (`1`) to bank or owner at the moment of the
  answer, not banked until the marker.
- **each use grants** temporary `+2` effective piety, for this marker award and nothing else.

There is no pruning, and there cannot be. The old rule kept only the combinations that changed who
receives the marker, which was computable only because one action carried every player's answer at
once. A player deciding for themselves cannot be measured against an outcome that turns on players
who have not decided yet.

A Confession Box cannot change who is chosen as next `start_player` either way: the marker holder
chooses freely and may name anyone, so every combination leads to the same set of possible start
players and differs only in who picks between them.

Temporary piety notes:

- effective piety can exceed the piety-track cap
- real piety and piety-track VP are unchanged
- no temporary piety state persists into later rounds

## Trade-route income

Round-end trade-route income resolves immediately after `MERCHANT_ADVANCE`:

- each real player gains `trade_routes_count` of the Merchant's current resource
- if Merchant resource is `none` (for example Taxation), no trade-route income is emitted
- if `trade_routes_count` is `0`, that player receives no income event
- this milestone uses scalar `trade_routes_count` on `PlayerState`; spatial route creation remains
  deferred

## Ship marker model

Ship config comes from `configs/ship.json`:

- `path_length`: abstract number of valid stopping spaces (26)
- `start_position`: initial NW position (0)
- `advance_per_round`: round-end step size (1)

It says nothing about where the pilgrimage sites are, and used to. Two fields named six positions
on the loop -- 4, 8, 13, 17, 21 and 0 -- against the FOUR a dealt game has: where the sites fall is
rolled at setup and lands on `pilgrimage_rounds`, which is what the season end is read from. The
six were an abstract model of the same thing and nothing rules-bearing read them; what did read
them was the `SHIP_ADVANCE` log line and the CLI's state dump, and on the printed deal both
announced a pilgrimage site at the ends of rounds 4, 8, 13, 17, 21 and 26 while the seasons scored
at the ends of 6, 13, 19 and 26.

The abstract path already excludes non-stopping spaces (for example circular Market Ports).

## Season end and game end

Round-end season checking is metadata-driven:

- if generated/setup metadata exposes pilgrimage rounds, and the **new** round number
  (after `ROUND_ADVANCE`) matches one of those rounds, season-end Alms logic runs.
- if metadata is missing, no season-end Alms scoring/reset events run.

Alms leader selection tie-break:

1. highest Alms marker position
2. highest piety among tied players
3. earliest in current turn order using current `start_player` as first in order

Neutral group movement at a season end:

- the rearmost acolyte of each group leaps its own file and lands on the next tile that group does
  not hold. It asks nothing about the other group, and nothing about the players' own acolytes,
  who are what the neutral groups are on the wheel to contest.
- so the march follows from the table size alone and is the same in every game of that size:
  three per group at two players, two at three, and none at four.
- measured over sixteen whole games before it was wired up: 128 season moves, 75 of them landing
  on a tile where real acolytes stood and none on the other group. Read as "a tile nobody is
  standing on", the move would have had nowhere to go in 34 of the 128.

Alms season-end reward:

- winning player moves 1 acolyte `abbey -> committed.alms_table` if available
- if no Abbey acolyte is available, reward is forfeited
- Alms table VP lookup:
  - `1 -> 5`
  - `2 -> 11`
  - `3 -> 18`
  - `4 -> 26`
- all players' `alms_position` reset to `0` after season-end resolution

Game end, on the ship's return:

- a game is `max_rounds` rounds, and the ship is how they are counted: it stands on the first hex
  in round 1 and moves one hex per round, so the round after the last brings it back to the
  pilgrimage site the game was set up on.
- that arrival is the FOURTH season end. A season ends when a round MOVES the Ship onto a site,
  which never happens to the starting one during play -- the game is set up on it -- so this is
  the one scoring that would otherwise be missed.
- so the last round ends with `ALMS_SEASON_END`, `ALMS_SEASON_REWARD` and `ALMS_RESET`, then
  `GAME_END`. The season counter is NOT advanced: there is no next season to move into.
- merchant/start-player continuation steps are skipped, because there is no next round.

There is no fourth-site game end:

- a game used to end at the season-end of whichever site was dealt fourth, wherever that fell on
  the track -- round 20 on the printed deal, round 21 at seed 1 -- so most games ran 16 to 22
  rounds instead of 26 and the fourth season was never scored.
- the sites are dealt around the loop and the rounds after the last of them are rounds like any
  other.

## First Player marker and start-player selection

The marker is the thing in front of whoever is playing first, and `start_player` is that same
seat. Who gets to CHOOSE the next one is a third thing, and it is `active_player` while the
question is open -- not the marker, which stays where it is until somebody is named.

At round end (if game not over):

1. ask each player who can reach a Confession Box, in turn order, and stop for each answer
2. compute effective piety = real piety + temporary Confession Box bonus (`+2` when used/hired)
3. find highest effective piety among real players
4. if unique highest effective piety: that player decides who begins the next round
5. if tie: the decision walks clockwise from the current `start_player`, starting at the seat
   after them, so the current holder is reached last and never wins a tie
6. emit `START_PLAYER_MARKER`, set `phase` to `start_player_selection` and `active_player` to
   the decider, and **stop**. Neither `start_player` nor `first_player_marker` is touched:
   both still name the seat this round was played from, which is what the next tie-break
   walks from.

The round-end pipeline pauses here. Nothing is skipped by pausing, because awarding the marker is
the last of the round-end steps.

Then, as a separate action by that player:

7. `legal_actions` offers one `StartPlayerSelectionAction` per real player, including the holder
8. applying it sets `start_player`, `active_player` and `first_player_marker` to the chosen
   player, emits `START_PLAYER_SELECTION`, and moves to `sow`

The holder choosing themselves is one of the ordinary options and is not special-cased.

### Where the marker lives

`GameState.first_player_marker` is the seat playing first, and it is durable: set when a start
player is named, it sits with that player through the whole round they begin -- past the next
round end, where the award moves nothing -- until the following selection names somebody else.
In particular `apply_start_player_selection` does **not** move it. A holder who names somebody else
keeps the marker while that other player begins the round, and that divergence is the rule -- it is
the only position in which the two values visibly differ, and the play view draws it as the seal
and the active-seat wash landing on different boards.

The field is **optional**, and `None` means *unknown* rather than *nobody*. The holder was won at a
round end from piety that has since moved, so it cannot be recomputed on load: the answer would be
who would win it now, standing in for who won it then. Scenario files written before the field
existed load with `None` and no seal is drawn. Generated games always carry it.

### How the decision is put to a player

The play view asks it by lighting the boards that may be named and taking whichever is pressed. The
step it emits says only that a **seat** is the answer, which is where the answer is given, and the
page routes on that; the field is never named to the browser. The set of lit boards is the distinct
players among the surviving candidates -- not the row of chairs, which happens to name the same
players today and would stop doing so the moment the rule narrowed.

Two boards are lit for two different reasons in this phase, and they must not be made one. The wash
marks the seat that is **acting**, which is the holder. The outline marks every seat that may be
**chosen**, which is everyone including the holder. Since a generated game opens in
`start_player_selection`, this is the first thing a player ever presses in a new game, and answering
it moves to `setup_sow` rather than to `sow`.

### What the two events read

```
START_PLAYER_MARKER: player_one takes the First Player marker on effective piety 4 and must
choose who begins the next round
START_PLAYER_SELECTION: player_one chose player_two to begin the next round
START_PLAYER_SELECTION: player_one chose player_one to begin the next round
```

`START_PLAYER_SELECTION` names **both** players every time, including when they are the same
player twice. It is the only line where the decider and the player they chose are visibly two
things, so it is the line that must never drop one. Shortened for the self-selection -- "player_one
chose to begin the next round" -- it reads exactly like a line that meant to name somebody and lost
them, and a reader would have to infer from an absent name which had happened. The event details
carry the two names and no `chose_self` flag: the flag said the same thing a third time, and its
only reader was the shorter wording.

### Opening a game

The same decision opens a game. Nobody has any piety yet, so no seat has earned the choice,
and nobody has played a turn, so no seat holds the marker -- a generated game writes none at
all. The question goes to the **first player board, which is red**, and red is `player_one`.
Generated scenarios open in phase `start_player_selection` with `active_player` set to that
seat, and it says who begins; the marker is placed on whoever is named. Because setup sow is sown in start-player order, this must be answered before any sowing:
applying the selection there moves to `setup_sow` rather than to `sow`.

The opening seat is **stated, not walked**. A tie-break walks clockwise from the current
`start_player`, and at game open there is no current start player -- the `start_player_id` a
generated file carries is a seed that the opening choice overwrites before any round ends, so
walking from it would derive who chooses from a value nobody chose. The two answers do agree today,
and `tests/test_opening_marker_seat.py` holds them to it.

Seat order is not player-id order, and this is a place it has bitten. `SEATED_PLAYERS` is
`(player_two, player_three, player_four, player_one)`: `player_one` is WHITE, at the far end of the
row. Reading "the first player board" as "the first player id" puts the marker on white, which is
what the code did until it was checked by colour. Assertions about this seat go through the board
colour, because a by-id assertion passes under both readings.

### Saved scenarios

No saved scenario can be mid-round-end under the old model, because that state was not
representable: the whole round end ran inside one `apply_action` and returned a position ready for
the next round. So there is nothing to migrate. Existing scenario files load unchanged, including
files that open in `setup_sow` with a `start_player_id` already set -- that is a legitimate saved
position in which the opening decision has already been made. A file naming a phase the code does
not know is rejected by `TurnPhase.from_string`, as before.

## Official score sheet

Round-end events update `GameState`, and official scoring is derived from that state when needed.

- There is no mutable running "current score" field in `GameState`.
- Use `python3 -m pilgrim.cli score <scenario>` for current/end-game score snapshots.
- Confession Box temporary start-player piety bonus is not persisted and is not counted in score.

See `docs/rules/Scoring.md` for implemented and deferred scoring categories.
