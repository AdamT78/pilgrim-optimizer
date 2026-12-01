# The Merchant leaving a tile

What a press of **merchant ▸** does now, and why it is built the way it is.

## What was asked for

A wagon that drives off the tile it is on, is out of sight by the time it crosses the line
the acolytes stand on, and is simply *there* on the next duty a moment later — with the
first part of the pull reading as a loaded wagon being started by a team rather than a
picture being slid sideways.

## Why it is not a video

The drawing arrived first as a 3-second mp4: 1322 × 628, h264 `yuv420p`, 48 fps, on a flat
RGB(32,32,29) field. Three things were wrong with using it.

It has no alpha, and the board's existing trick for alpha-less video does not rescue it.
The two smoke films composite with `mix-blend-mode: lighten` against `--film-black`
(#040608), which works because smoke is pure additive light: any clip pixel at or below the
board's ground *is* the ground. (32,32,29) is brighter than #040608 in all three channels,
so that field would survive as a warm grey rectangle over the wheel. Re-grounding the clip
to #040608 only half-fixes it — `lighten` can never paint darker than the board, so the
wagon's shadowed underside and dark outlines would drop out and it would read as floating
with a glowing rim. That trick is for smoke, not for a solid painted object.

The travel was baked in. The Merchant rides a ring of eight tiles, so the direction changes
four times round it; a clip that drives left-to-right is correct for one departure in eight.
Only the page knows where the next tile is.

And the timing was wrong for the board — 0.83 s of the three seconds is the wagon sitting
perfectly still before anything happens.

## What it is instead

Three still drawings and some arithmetic.

ChatGPT was asked to split the wagon into layers and returned a Blender package containing
the bed with its wheels removed, one wheel, and the pivots. The split was checked rather
than believed: the layers composited at those pivots rebuild the marker to a worst channel
difference of 2 of 255 across 310 of 1,572,516 pixels, and give the same answer whether the
wheels go under the bed or over it. `bundled_merchant_layers()` re-runs that comparison at
build time, against the files that actually ship, and refuses the whole animation if it
fails. Blender was never run and is not needed; the package's own README notes the script
was syntax-checked and never executed.

The wheel turned out to be exactly four-fold symmetric — rotated 90°, 180° or 270° it is
bit-identical to itself, and at 30° it is not — so a seamless roll closes on a quarter turn.

## The invariant that makes it work

The departure is an **acceleration**, integrated once into distance, and the wheels are
turned by that distance over their own radius. Nothing about the wheel angle refers to time,
to the duration, or to the frame rate.

That is the whole reason the duration, the easing and the shape of the curve are all free to
change without anybody re-checking the wheels. A tween over distance can be made to look
like anything; what it cannot do is tell a drawn wheel how far the wagon has come, so a
wheel over a tweened body either slips or has to be matched to it by hand, frame by frame.

The curve has four beats, and they are a loaded wagon rather than a choice of easing: the
traces come taut and it settles back a fraction; the load breaks away; it very nearly stalls
again; then the team finds its stride. As shipped the speed falls to 0.80 of what it had
reached during that stall. Take the middle two beats out and what is left is an ease-in,
which reads as a box on ice — which is what the first version was.

The bed leans by the **acceleration**, not by the speed, about the point midway between the
axles, while the wheels stay flat on the ground. Leaning by speed puts the deepest lean at
the end, when the wagon is flat out, which is what coasting looks like rather than what
starting looks like. The wheels can stay flat only because they are the bed's siblings
rather than its children — which is the one thing the split drawing buys that nothing else
could.

## The clipping

Nothing was added for it. `.dcell` is already `overflow:hidden` — it has to be, or a wagon
taller than its tile smears over the board — so the wagon goes out of view at the tile's own
edge, which is the line the acolytes stand on and the line the smoke stands on. A second
clip would have been a second answer to a question the cell had already answered.

The departing wagon is built from the resting one's own `left`, `bottom`, `width` and
`height`, read back off the element `drawGrid` placed, rather than worked out again from
`merchantTileBox`. Two calculations for one position agree right up until one of them
changes, and the moment they disagree is the moment anybody is looking.

## Judgements that are open

**Two seconds.** `MERCHANT_LEAVE_MS` is 2000. It is the only thing on this board that takes
time, deliberately: every other control answers in the frame it was pressed because every
other control shows you a state you asked for, and this one is the board doing something on
its own.

**The lean**, at 2.2°, and `MERCHANT_HAZE` unchanged at 0.26, so the moving wagon is exactly
as present as the resting one.

## He always leaves to the right

The first version read the step round the ring and sent him the way it pointed, mirroring
the drawing for the leftward half — East, South East, South and South West. It was
defensible and it was wrong to watch. The Merchant is one recurring character doing one
recurring thing, and facing a different way depending on which tile he happens to be
standing on made eight departures out of what should read as the same departure every time.
Leaving is leaving. There is now no heading in the code at all, and a guard requires its
absence as much as it requires the distance.

## The blink, which was never the departure

Pressing **merchant ▸** made the whole board flash, worst across the mist. It turned out to
have nothing to do with the animation: `drawGrid()` sweeps the nine cells and builds them
again, and that destroyed and recreated all seventeen `<video>` elements. A freshly made
video carrying a 95 KB data URI starts at `readyState` 0 and takes a few hundred
milliseconds to reach 4, so for that moment every marked tile had a video with nothing to
paint. Measured on the board: 4 before a bare `drawGrid()`, **0 on all seventeen** straight
after it, 4 again about 400 ms later.

It had therefore been happening on every slider drag and every seat change since the films
were added — the departure only moved it to the end of a two-second animation, where the eye
already is.

A video removed from the document keeps its decoded state as long as something still holds
it; checked rather than assumed, by detaching and re-appending one and watching `readyState`
never leave 4 and `currentTime` not move. So `buildFilms` keeps a registry keyed by the id
each element already carries, and a rebuild re-parents what it has instead of making more.
After the fix the same measurement reads 4, 4, 4, with the same element objects surviving
the rebuild. It does come back paused, which is `markStanding`'s job and exactly the case
its own note already described.

## A note on the drawing

`merchant_marker_master_v07.png` is no longer one flat colour. v06's master laid 737,649 of
its 742,453 opaque pixels down as exactly #CC9033; v07 carries 2,313 distinct colours
clustered around (201,132,43), with its alpha dithered across 252–254. That is a lossy round
trip somewhere in the editing rather than a redrawing. Nothing downstream cares at 26%
opacity and 96 pixels wide — but it costs 400 KB against 20 KB in the cut, because a flat
colour behind a hard edge is what lossless coding is best at. A regenerated flat version
would be a straight improvement and is wanted by nothing.
