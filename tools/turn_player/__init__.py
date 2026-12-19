"""Play a turn through the board the way a player does: by pressing.

WHY THIS EXISTS. Every other guard in this repository asks the page a question and reads the
answer. That catches a great deal and it cannot catch the two faults that cost the most this
week: a control that is never reachable, and a question the board asks with nothing on screen
to answer it. Both need a turn to be PLAYED -- sown tile by tile, the duty pressed, the answer
given, the turn confirmed -- and until now the only thing that could do that was a person.

WHAT IT IS MADE OF. Three parts, and the first of them is why the other two are small:

  * `pressing` turns one offer into the presses that would make it. The engine publishes each
    turn as the ANSWERS a player gives to reach it -- the sow's route, the tile, the resolution,
    an ordination's steps, which building -- so the presses are derived from that and not
    scripted per duty. It is pure: no browser, no page, and so it is guarded like any other
    rule in here.
  * `finding` walks the engine's own offers until a position matches what is being looked for,
    and hands back the transcript. A search over legal moves can only ever land somewhere the
    game really reaches.
  * `driving` performs the presses against a served page and says what happened.

WHAT IT IS FOR, IN THE ORDER THE VALUE ARRIVES: reaching a state no harness could reach, so a
duty action can be seen working at all; playing a great many turns and reporting where the board
and the engine disagree; and a handful of turns played before a release, so "Construct still
works" stops being a thing only a person can say.

A BROWSER IS THE ONE THING IT NEEDS and the one thing it cannot assume. The entry point says so
plainly and stops; the pure half runs anywhere.
"""
