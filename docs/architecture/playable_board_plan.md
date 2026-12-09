# Steering the game from the board

**Status: a plan, not a record.** Everything here is intended and nothing here is built. Sections
get struck through as they land, the way section 13 of the buildings brief does, because the
reasoning that chose between two options is worth keeping beside the one that was chosen.

The board under `ui/board_v2/` draws a position it is handed. It cannot start a game, cannot take
a decision, and cannot show a second position without somebody running a script. This is the plan
for closing that, and for closing it in the shape the later requirements need rather than the
shape that is quickest now.

## 1. The spine

**A game is a setup and an ordered list of decisions. Everything else is derived.**

    state      = replay(setup, decisions[:i])
    payloads   = project(state)
    save file  = {setup, decisions}

That is one sentence and it is the whole architecture. Each of the four things this is being built
for falls out of it rather than being designed for separately:

*Playback* is `project(replay(setup, decisions[:i]))` for increasing `i`. The board needs no
playback mode, because a replayed position and a live one are the same thing to it.

*Saving* is the setup and the list. It is small, diffable, readable, and it does not go stale when
the engine's internal records change shape, because it stores decisions rather than positions.

*Playing over the internet* works because a server stops **holding** a game and starts **appending
a decision to a log**. Restarts, reconnects and many concurrent games stop being features and
become consequences.

*Reading a search's line as a human* works because what a search produces IS a decision list. Feed
it to the same replayer and the same board draws it, with the sow and the selected action already
in the payloads the board reads.

**The invariant that has to hold, and a guard that says so.** `replay(setup, decisions)` must equal
the position those decisions were taken from. Nothing else in this document is safe if that is not
true, so it is checked after *every* applied decision rather than at the end of a game: play a
turn, replay the save from scratch, compare the records. A plan that rests on determinism and does
not test it is resting on a hope.

## 2. What already exists, which is most of it

This was the surprise, and it changes the size of the work. Taking the four starting goals in
turn:

**The engine is deterministic after setup.** Every use of `random` in `pilgrim/` is in
`pilgrim/setup/generator.py`, seeded by `random.Random(seed)`. Nothing in `pilgrim/rules/` touches
it. So the spine above is available rather than aspirational.

**Player counts and deterministic setup.** `SUPPORTED_PLAYER_COUNTS` is `(2, 3, 4)` and
`generate_setup_scenario` takes a seed, so "random or deterministic" is already the difference
between a seed somebody chose and one they did not.

**Neutral workers.** `seed_dummy_groups(player_count)` in `pilgrim/rules/dummy.py` seeds a north
and a south group -- three each at two players, two each at three, none at four -- and the
generator already writes them into the position it produces. Nothing needs building for goal 3.

**The First Player marker, and the fact that it decides who decides rather than who starts.**
The generated setup opens with `first_player_marker: player_one` and `phase:
start_player_selection`. `award_first_player_marker` in `pilgrim/rules/round_end.py` is explicit
that it "decides who DECIDES, and stops there": it never writes `start_player`, because who begins
is the marker holder's to say and they may say anyone. `legal_actions` offers
`StartPlayerSelectionAction(chosen_start_player)` in that phase, one field, one decision. So goal
2 is an action the engine already offers -- what is missing is a board that can press it.

**A play API with the right seam.** `tools/play_server.py` serves `GET /state.json`, `GET
/actions.json` and accepts `POST /action`, `/turn-step`, `/reset-turn`, `/start`, `/new-game`.
Every legal action arrives with an id that is deliberately **not** a list index --
`actions_document`'s own docstring says a menu index "means nothing once the list is regenerated"
-- alongside the action's fields as plain data, and a token for the state it was read from. That
id is exactly what a decision list needs to store, and it was designed for durability before
anyone asked it to be durable.

**The projections are already pure functions.** `capture()` in the buildings and seats recorders
and `offers()` in the sow recorder take `(state, config, engine)` and return a dict. The scripts
around them only choose a scenario and write a file. That is why connecting the board to a live
engine is plumbing rather than a rewrite.

## 3. What is missing

Four things, and they are narrower than "make the board playable" sounds.

**Decisions are not data.** The server's `log_lines` and `log_blocks` are prose for a player to
read. Nothing records what was decided in a form anything can replay.

**There is no replay.** No function takes a setup and a list and returns a position.

**The projections live under `ui/`,** so only the three command-line scripts can reach them. A
server, a replayer and an eventual search reviewer all need them and none of those is the board.

**The server holds one game in memory.** Its docstring says so and says saving was deliberately
left unargued, because "a local process for looking at a board does not need to have that argued
out yet". The requirements above are precisely the thing that changes that.

## 4. Decisions taken

**The projections move to `pilgrim/io/`,** beside `view_payload`, which exists for exactly this: a
projection of engine state into a plain dict. The three recorder scripts become thin command-line
wrappers that import it and write a file. The alternatives were leaving them under `ui/` and
letting `tools/` import from there -- a dependency direction nothing in the tree has today -- or
having the server write the three recordings to a temporary directory on every change, which
cannot do playback at an index and turns a file somebody made deliberately into a side effect.

**A decision is recorded as its action id and its fields, not as an index and not as a position.**
The id is the durable part and the fields are the audit trail; storing a position instead would
tie every save to the engine's current record shape.

**The log is written from the first played turn, not retrofitted.** The server applies decisions
in two places, so this is a few lines now and a migration later.

**The board reads its payloads over HTTP when served and falls back to the inlined constants when
opened as a file.** The static page is how the design work has been done all along and it keeps
working. A board that only runs against a server would cost that.

## 5. Milestone 1 -- a game you can start, and a round you can begin

The four starting goals. Each is listed with what it needs, which in three cases is nothing from
the engine.

**A setup page, and a way to reach it.** Player count and random-or-deterministic, with a "Start
new Game" control on the board that leads there. `play_server.py` already renders a setup page
with seat roles, a prefilled seed and the playtest positions; the work is a board_v2 page in the
board's own voice, posting to `/start`, plus the control that opens it.

**The marker holder names the start player by clicking a seat.** The seat table is already drawn,
already knows which seat holds the marker, and already picks rows -- row-picking was built for
choosing which player board to view. The new part is that in `start_player_selection` a click
submits `StartPlayerSelectionAction` instead of changing the view, and the board says which of the
two it is about to do. The engine offers the action; the board has never asked for it.

**Neutral workers at two and three players.** Already in the generated position. The board draws
the duty wheel from the position, so the work is confirming they are drawn and distinguishable --
the figure set already carries a `dummy` hood -- not computing them.

**The start player goes first, then clockwise.** The engine's own turn order. The board's job is
to say whose turn it is and to stop offering actions when it is not yours.

**Done when:** a board opened with no game shows the setup page; starting a two-player game at a
chosen seed opens a position with the marker on player one; clicking a seat sets the start player
and the board moves to that player's turn; and the same seed twice gives the same board.

## 6. Milestone 2 -- decisions as data

The save format and `replay`, with the invariant from section 1 as its acceptance test. Written
during milestone 1 rather than after it, for the reason in section 4.

**Done when:** a played game can be written to a file, replayed from scratch, and the resulting
position compares equal to the live one after every single decision -- not only at the end.

## 7. Milestone 3 -- playback

Given milestone 2 this is a viewer, not an engine change: a position at index `i`, the three
payloads projected from it, and controls to move `i`. The board draws it exactly as it draws a
live game, which is the test that the spine was worth having.

The one thing to decide here is what a decision looks like *as a thing to step through* -- a turn,
a phase, or a single action -- and that is a design question for the board rather than a
constraint from the engine.

## 8. Milestone 4 -- over the internet

This is where the shape chosen in section 1 pays, and where the honest difficulties are.

**The server must be authoritative.** A client that can apply actions can cheat, so the client
proposes a decision by id and the server applies it. The existing `/action` route with its
id-and-token design already works this way; nothing about it assumes localhost.

**State stops being an attribute of the process.** A game is its log. Many games, reconnects and
restarts follow.

**Replay cost grows with the game.** The fix is a cached position every N decisions. It is an
optimisation and it does not change the save format, so it waits until a game is long enough to
notice.

**Hidden information: there appears to be none,** and the plan assumes it. `view_payload` takes no
viewer and the state carries nothing marked secret, which is what makes one payload servable to
every seat. If any hidden state arrives later, the projection gains a viewer argument and the
guard becomes "a seat is served only what that seat may see".

Identity, lobbies and reconnection are real work and are deliberately not designed here.

## 9. Milestone 5 -- a search's line, read as a human

A search produces a sequence of decisions. If it emits them in the save format, the playback
viewer reads them with no new code, and the sow and the chosen action are already in the payloads
the board draws. See `search_and_pruning_model.md` and `player_choice_model.md`.

The open question is what a reader wants beside the line -- the alternatives considered, the
evaluation, the point at which the choice was close -- and that is a question to ask once a line
can be looked at at all.

## 10. Open questions

**Two boards.** `play_server.py` renders its own board page and board_v2 is a separate, designed
one. Whether board_v2 replaces it, or the plain one stays as a debugging view, is not decided
here. Replacing it would remove a large amount of HTML from a 5,000-line file; keeping it costs a
second thing to maintain.

**Where the setup page lives.** The server has one and the board will want its own. The same
question as above, one layer down.

**What `--serve` becomes.** The board's generator can already serve the static page so the ambient
audio loads over HTTP. A board served by the play server would get that for free, which may make
the flag redundant.

**Which positions the corpus still needs.** Two questions parked recently -- the Wagon Yard's
end-of-turn window and Reliquary's deferred effect -- were unmeasurable because `scenarios/` is
unit-test fixtures, and Reliquary is live in none of its 318 positions. A board that can be played
produces those positions as a by-product, which is a second reason to want one.

And it half-answers an older question. `engine_and_ui_overview.md` explains why there is no
scenario generator, and calls the **driver** -- play from a setup, pick a legal action, apply,
repeat -- "nearly free", with a seeded policy so a scenario can be regenerated rather than stored.
A decision list IS that driver's output, and the setup-plus-seed IS how it is regenerated. What
that section says is hard -- an acceptance predicate, a search that reaches the position, and
minimality afterwards -- stays exactly as hard. The spine does not write the generator; it removes
the part nobody was worried about and leaves the three that were.
