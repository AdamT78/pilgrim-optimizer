# The turn player

Plays a turn through the board the way a person does: by pressing.

Every other guard in this repository asks the page a question and reads the answer. That catches
a great deal, and it cannot catch the two faults that have cost the most: a control that is
never reachable, and a question the board asks with nothing on screen to answer it. Both need a
turn to be *played* — sown tile by tile, the duty pressed, the answer given, the turn confirmed.

## Running it

A browser is the one thing it needs and cannot provide for itself. The entry point says so and
stops; the half that decides what to press runs anywhere and is tested without one
(`tests/test_the_turn_player.py`).

Walk to a position whose offer matches, and play that turn:

    python3 -m tools.turn_player find --want "action:construct_building" --play

Play a great many turns and report what disagreed:

    python3 -m tools.turn_player sweep --seeds 1111 606 4242 --turns 25 --out /tmp/sweep.json

`find --out somewhere.jsonl` saves the position it reached, which can be loaded in a browser and
looked at by hand — which is usually the next thing worth doing.

## What it is made of

`pressing` turns one offer into the presses that would make it. The engine publishes each turn
as the **answers** a player gives to reach it, so the presses are derived from that rather than
scripted duty by duty. It is pure: no page, no browser, no rules.

`finding` walks the engine's own offers until a position matches what is being looked for. A
search over legal moves can only land somewhere the game really reaches.

`driving` performs the presses against a served page. Which element carries a gesture lives
here and nowhere else.

`watching` says what counts as a disagreement. Every kind it reports was a real fault first.

## What it reports

| kind | what it means |
| --- | --- |
| `press_missed` | a press found no element — the board moved under the tool, or a control vanished |
| `not_wired` | the duty's boxes carry no engine action: nobody has wired it yet |
| `no_control` | the duty is wired and none of its boxes is this action, so the engine offers a turn the board cannot express |
| `not_narrowed` | every answer was pressed and the board still holds several turns: the dark confirm, from the inside |
| `narrowed_elsewhere` | the board made a different turn out of the presses |
| `not_sent` / `sent_elsewhere` | what the engine recorded is not what was pressed |
| `line_waiting` | the status line is left waiting on a reading that is not coming |
| `question_unmarked` | the board asks you to choose among several things and marks none of them |
| `threw` | the page threw |

## What it cannot press yet

A hire, and therefore a hire payment; the Bank's silver; the Scriptorium, the Customs House and
the Wagon Yard. Each refuses its whole turn by name rather than being half-played, and the sweep
prints the refusals — which is the list of what to teach it next.

A hire is the one with a wrinkle worth writing down: *when* it may be pressed is a window
(before the sow, before the action, at the end of the turn) that the offer does not carry, so
pressing one means reading the board's own windows rather than the turn's answers.
