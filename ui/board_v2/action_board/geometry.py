"""Every number the action board is drawn from, in one place, so the game can import them later.

THIS MODULE IS THE REASON THE TOOL IS NOT A LAB. The layout lab exists to find these numbers and
it has a control for each one; this file is what the search settled on. Nothing here is
adjustable at run time, and that is the feature -- a board whose geometry can be nudged is a
board nobody can write a game against.

IT IS A MODULE RATHER THAN CONSTANTS IN THE TEMPLATE, and that is the whole point of its
existing. When the playable board is built it needs the same 590 x 295, the same 16, the same
177. Numbers that live only inside an HTML template get retyped, and a retyped number is a
number that will differ. One module, imported by the tool now and by whatever draws the real
board later.

ONE SPACING, AND ONE EXCEPTION THAT MEANS SOMETHING. Everything on this board is GAP apart.
GAP_WIDE -- exactly twice it -- is used in one place only: between the controls on the right
that belong to this turn and the ones that are always available. The distance is carrying the
meaning, so a third value would make it carry nothing. `check()` enforces that there are only
two, and tests/action_board/test_board_assets.py runs it. That rule erodes one box at a time if
nothing is watching.

THE GEOMETRY IS OURS; THE WHEEL'S SHAPE IS NOT. WHEEL_RATIO comes from the asset's own viewBox,
read at import, because the asset is the authority on its own foreshortening and a number copied
out of it here would silently stop matching the day it is re-exported.
"""
from __future__ import annotations

import pathlib
import re
from math import ceil

HERE = pathlib.Path(__file__).resolve().parent
BOARD = HERE.parent

# THE WHEEL DRAWING IS BORROWED BY PATH, not copied and not imported. See the fork note in
# board_assets.py: the wheel is being redesigned, so this tool owns its own copy of the
# logic -- but the 59 KB of SVG is an asset, and an asset read from a path couples nothing. When
# the redesign lands, this path changes and nothing else does.
WHEEL_ASSET = BOARD / "assets" / "duty_wheel_v2.svg"

CANVAS_W, CANVAS_H = 1400, 1200

# The one spacing, and the one deliberate exception.
GAP = 16
GAP_WIDE = 2 * GAP

# The board's working column: the status bar's own edges, which everything else aligns to.
X0 = 28
WORK_W = CANVAS_W - 2 * X0                      # 1344

# ONE INSET, THE WAY THERE IS ONE GAP. GAP is the distance BETWEEN two boxes; this is the distance
# from a box's own edge to what is printed or placed inside it, and X0 is a third thing again --
# the board's outer margin. `gaps()` lists none of these, because none of them is a gap.
#
# It exists because two labels of the same kind had drifted: the duty's name sat 14 from the top of
# its tile and the action's name 6 from the top of its card, and nothing anywhere said they were
# meant to agree. One value, used by both, so the question cannot come back.
INSET = 6

# EVERY BORDERED BOX ON THIS BOARD IS A BORDER-BOX WITH A ONE-PIXEL RULE, so its stated width and
# height are its OUTER size while a child positioned at `left: 6px` sits 6px from the border's
# INNER edge. Measuring a child against the outer size is a two-pixel lean, and it had happened in
# three separate places -- the duty tile, the City's grid and the Tithe's column -- each found by
# measuring the rendered page rather than by reading the code, because the arithmetic looks
# symmetrical either way. `inner()` is the one way to ask, so there is nothing left to get wrong.
BORDER = 1


def inner(width: int, height: int) -> tuple:
    """A bordered box's usable size: what its children are actually positioned within."""
    return width - 2 * BORDER, height - 2 * BORDER

# ---- the upper text box ----------------------------------------------------------------------
# It holds the phase's instruction, and that is the whole of what it is for. It was written
# expecting the hovered action's wording to arrive here as well; the opposite happened --
# the descriptions it did carry have gone, so the one sentence a player needs while they
# are deciding is not displaced by anything they point at. See setStatus on the page.
#
# THE BOX IS DECLARED AND THE TYPE IS NOT DERIVED FROM IT, which is the thing to understand before
# changing either. STATUS["height"] is what the tiles hang off -- RIBBON_Y is its foot plus a GAP
# -- so growing the BOX moves the whole board down. Growing the TYPE moves nothing: it eats the
# air inside the box, and past a certain size it is simply clipped, silently.
#
# SO THE FIT IS A GUARD RATHER THAN A DERIVATION. check() holds the line against the box. Deriving
# the box from the type instead would mean a font tweak quietly relaying the board, which is the
# same fault RIBBON_H is declared to avoid: a thing that outgrows its container should be refused,
# not accommodated.
STATUS = {"x": X0, "y": 10, "width": WORK_W, "height": 29}
STATUS_SIZE = 18

# HOW TALL A LINE OF IT IS, as a multiple of the size. NOT MEASURED HERE, and that is worth being
# honest about: Georgia is a Mac font and is not installed in the Linux container this tree is
# usually built in, where it falls back to the default serif and reports 1.06 -- a number that
# would pass a guard the real font fails. document.fonts.check("16px Georgia") answers TRUE on
# that fallback, so it cannot be used to tell the difference either.
#
# 1.19 IS THIS FILE'S OWN EARLIER MEASUREMENT, taken on a Mac with the real font: the note here
# used to read "at 16 the type needs 19px of line (15 ascent, 4 descent)", and 19/16 is 1.1875.
# Rounded UP, because the only direction that costs anything is underestimating.
STATUS_LH = 1.19
STATUS_LINE = ceil(STATUS_SIZE * STATUS_LH)      # 22 at 18, inside a box of 29

# AND THE PAGE IS GIVEN THIS LINE RATHER THAN LEFT TO INHERIT ONE, which is the correction that
# made the number above mean anything. body sets `font:13px/1.4`, and a UNITLESS line-height is
# inherited as the ratio, not as the computed px -- so the status line was being laid out at
# 18 * 1.4 = 25.2, while this file was asserting it needed 22. Measured on the built page.
#
# THE GUARD WAS THEREFORE CHECKING THE WRONG NUMBER, and generously: at size 21 it would have
# computed 25 against a box of 29 and passed, while the page actually asked for 29.4 and clipped.
# drawStatus() now sets lineHeight from this, so what the browser lays out and what check() holds
# against the box are one number.

# ---- the eight duty tiles ---------------------------------------------------------------------
# A SLICE IS NOT A TILE, AND THEY USED TO BE THE SAME NUMBER. The ribbon divides the working width
# into eight columns -- that division is derived, not chosen: eight columns and seven gaps have to
# fill WORK_W exactly, so a column is whatever is left, (1344 - 7*16) / 8 = 154. (The layout lab's
# 159 came from a 10px gap, which is the one place the board had a third spacing in it.)
#
# FOR A LONG TIME THE TILE FILLED ITS COLUMN and one name, TILE_W, answered for both facts. The
# tile is now a small box hugging its two marks, 74 wide, and the column it stands in is still
# 154 -- so the two have come apart and each needs its own name. Everything that spaces the eight
# reads SLICE_W; everything that draws one tile reads TILE_W.
RIBBON_Y = STATUS["y"] + STATUS["height"] + GAP   # 55, derived so the rule cannot drift
TILE_GAP = GAP
# HOW MANY TILES, as a name rather than as an 8 and a 7 in the same expression. DUTIES is the real
# owner of this count and is declared far below -- it has to be, it carries the wording -- so the
# number lived here as a literal, which was tolerable while only this line used it. The controls
# column is placed off the LAST tile, so a second expression now depends on it. check() holds the
# two together.
TILES = 8
SLICE_W = (WORK_W - (TILES - 1) * TILE_GAP) // TILES          # 154, one duty's column
TILE_PITCH = SLICE_W + TILE_GAP                               # 170

# ONE LINE FOR EVERY SMALL-CAPS LABEL ON THE BOARD, AND IT IS SET RATHER THAN GUESSED. This was
# the tile name's own number, TILE_NAME_SIZE * 1.25, against a CSS rule that named no line-height
# at all -- so the browser used Georgia's own and drew a 15px line where the arithmetic said 16. A
# number this file states and the page does not obey is worse than no number: everything measured
# from it is quietly out.
#
# THE TILE NAME HAS GONE AND THIS HAS NOT. The duty names are off the board -- the tile is the two
# marks and the box round them -- so TILE_NAME_SIZE, TILE_NAME_TOP and TILE_NAME_BOTTOM are
# deleted. The LINE is still read by the City's label and by the action caption, which is why it
# outlives the thing it was named for and is renamed for what it actually is.
LABEL_LH = 1.2

# ---- the seals in the tile ---------------------------------------------------------------------
# THE TWO MARKS STACK IN A COLUMN, centred, each one inset from whatever is above it: the duty's
# name, the first mark, the second, the tile's lower edge, at SEAL_INSET every time. Where a mark
# sits does not depend on how many the tile holds, so Taxation and Allocation -- one action each --
# put their single mark where the first of two goes, and all eight first marks stand on one line.
#
# IT WAS A DIAGONAL, AND THAT IS WHAT MADE 78 THE CEILING. Side by side, two seals and a gap
# needed 2*78 + 16 = 172 inside a tile 154 wide, so a row did not fit; on the diagonal the pair
# overlapped at one corner and both discs stayed whole. At 100 it runs out: the centres come 43.1
# apart against discs meeting at 90.6, an overlap of 47.5, one mark lying across the other. A
# diagonal buys its separation out of the tile's WIDTH, and width is the one thing a taller ribbon
# cannot give you -- which is why the arrangement had to change rather than the number.
#
# WHAT HAS TO CLEAR IS THE DISCS, NOT THE BOXES, and that outlived the diagonal. Each mark fills
# SOLID_FRACTION of its square, so boxes that look comfortably apart can still have their drawn
# discs touching: the first arrangement had centres 70.0 apart against a sum of radii of 70.7 --
# seven tenths of a pixel of overlap -- while the box arithmetic reported "corner overlap 18 x 42"
# and looked fine. In a column the centres are SEAL + SEAL_INSET apart and check() asserts the
# same thing it always did, now of a different arrangement.
#
# THE RIBBON'S HEIGHT IS WHAT BUYS IT, and the wheel is what pays. A column of two at 100 wants
# RIBBON_H of 242 against the 152 it had; nothing below the ribbon shrinks, because ART_Y derives
# from RIBBON_H and the rest of the board follows down, so the wheel -- whose height is whatever
# the canvas has left -- gives up all 90 pixels and narrows by about twice that.
# icon_lab/generate_tile_column.py is the page that decided it and prices any other height.
SEAL = 50
SEAL_INSET = INSET

# NO FRAME ROUND A MARK ANY MORE, and SEAL_BORDER has gone with it. It was a 2 in the stylesheet,
# then a constant here once the controls column was sized off it; now the marks are cut-outs drawn
# straight on the tile and nothing measures an edge that is not drawn. A control and a tile mark
# are therefore the same number again -- see MARK below, which is SEAL rather than SEAL less a
# frame it no longer has.

# ---- the tile itself ---------------------------------------------------------------------------
# THE TILE IS NOW EXACTLY ITS TWO MARKS AND THE AIR ROUND THEM. It used to be the whole column --
# 154 x 186, a duty name across the top and the pair floating under it in a good deal of space.
# The name is off the board and the box has closed up round what is left, which is the one thing
# a tile has ever actually been for: saying which two marks belong together.
#
# THE MARKS DO NOT MOVE. That is the constraint this is built to satisfy, and it is why the box is
# derived from the mark rather than the mark re-placed inside a box: every emblem on the ribbon
# stands on the same board pixel it stood on before, and the only visible change is the frame
# drawn round it. check() asserts it against the slice.
#
# THE PAD IS 12, measured off the example rather than chosen: the card in it is 150 wide round an
# icon square of about 99, which is a margin of 25.5, and 25.5/99 of a 50px mark is 12.9. 12 is
# that, in the board's own units -- twice the inset the two marks keep between themselves.
TILE_PAD = 2 * SEAL_INSET                                     # 12
TILE_W = SEAL + 2 * TILE_PAD                                  # 74
TILE_H = 2 * SEAL + SEAL_INSET + 2 * TILE_PAD                 # 130
TILE_INNER_W, TILE_INNER_H = inner(TILE_W, TILE_H)            # 72 x 128

# THE CORNERS ARE ROUNDED HARDER THAN THE OLD TILE'S, AND IN PROPORTION. The old box used a flat
# 4px at 154 wide, which is 0.026 of it -- barely a softening, right for a panel. The example is
# 18px on a card 150 wide, 0.12, which is a different shape of object: a chip, not a panel. Held
# as the fraction so the corner follows the box if the box ever changes.
TILE_RADIUS_FRAC = 0.12
TILE_RADIUS = round(TILE_W * TILE_RADIUS_FRAC)                # 9

# THE RIBBON IS NOT AS TALL AS THE TILE IT HOLDS, and that is a deliberate loosening of a rule
# this file otherwise keeps. The height used to be derived so the tile was exactly snug round its
# two marks at one inset everywhere; a mark of 50 makes that derivation 142, which would take 44
# off the band and move the whole board up. The marks were asked to get smaller, not the board.
#
# SO THE HEIGHT IS DECLARED AND THE TILE FLOATS IN IT, and with the tile down to 130 there are now
# 56 of band it does not use -- which is the landscape behind it, showing. The cost is that two
# numbers have to be kept agreeing by hand where one used to answer for both, and check() is what
# does the keeping: it refuses a tile that does not fit the band, and reports the air left over so
# that a height nobody intended cannot sit here unnoticed.
#
# AND THE AIR BELOW THE TILE IS THE AIR BESIDE IT, which is what sets this number. A tile is
# centred in its 154-wide column, so it keeps TILE_IN_SLICE -- 40 -- clear on each side, and the
# first tile therefore stands 40 in from where the picture starts. The band gives it the same 40
# under its foot, so the margin you see at the left end of the ribbon is the margin you see below
# it. The band is TILE_H + TILE_IN_SLICE.
#
# IT WAS THE AIR ABOVE INSTEAD, briefly: 55 under the tiles to match the 55 above them, which
# made the picture 240 and the tiles exactly centred in it. The side margin is the better match
# because it is the one a player sees against the same object -- the gap at the first tile's left
# shoulder and the gap under its foot are both the tile's own clearance, where the distance to
# the top of the picture is the status bar's business.
#
# STILL DECLARED, NOT DERIVED, AND THAT IS THE WHOLE POINT. Writing it as TILE_H + TILE_IN_SLICE
# is the obvious move and it is wrong: both of those come from the MARK, so the band would too,
# and then so would the road, the picture, the cards, the wheel and the City -- the --icons flag
# would stop being a lever on the marks and become one on the whole board. The reason the height
# is declared has never been that nobody worked out the expression; it is that the ribbon must
# not grow to fit a bigger mark, it must overflow and be refused. check() holds this to
# TILE_H + TILE_IN_SLICE, so the two cannot drift apart silently -- they are just not wired.
RIBBON_H = 170                                   # 55 above the tile, 130 of tile, 40 below

# THE TILE SITS AT THE TOP OF THE BAND, which is one small margin under the status line and is
# not a number of its own. RIBBON_Y is already "one gap below the status bar's foot" -- derived,
# so the rule cannot drift -- and the margin asked for is that gap. Hanging the tile anywhere
# else would be inventing a second distance up here.
#
# IT HUNG 39 LOWER UNTIL NOW, and that 39 was held rather than chosen: it was what kept every
# mark on the board pixel it had occupied before the frame shrank round it, so that putting a box
# round the marks did not also move them. The marks have now been asked to move up, which retires
# the number and the reason together.
#
# WHICH LEAVES THE AIR AT THE FOOT, all 56 of it, and that is not a margin of anything: the band
# has no drawn bottom edge, because the backdrop runs from the top of the canvas straight down
# through the road. The only edge the eye has up here is the status line above the tiles.
TILE_Y = RIBBON_Y

# THE ROAD. A strip the full width of the working area, between the ribbon and the action cards,
# reserved for the Merchant -- which rides the eight duty tiles and advances one clockwise at each
# round end, so it travels along the row rather than around anything. Nothing is drawn in it yet.
#
# IT IS INSIDE THE BAND NOW, NOT A ROW OF ITS OWN BELOW IT. The strip used to sit between the
# ribbon and the cards with a gap either side, 104 tall, and the picture had to stretch over both
# to put painted ground under the Merchant. The picture now ends one tile-air below the tiles, so
# there is no room under the band for a strip -- and no need for one: the band's own lower half
# IS the ground he walks on. The road is the part of the valley below the tiles.
#
# WHICH TAKES A ROW OUT OF THE BOARD'S VERTICAL STACK. It was ribbon, gap, road, gap, cards; it
# is ribbon, gap, cards. The 120 that frees goes to the wheel.
ROAD_Y = TILE_Y + TILE_H                         # 185, the tiles' own foot
ROAD_H = (RIBBON_Y + RIBBON_H) - ROAD_Y          # 55, down to the foot of the band
ROAD_X = X0
ROAD_W = WORK_W
ROAD = {"x": ROAD_X, "y": ROAD_Y, "width": ROAD_W, "height": ROAD_H}

# THE BACKDROP IS THE RIBBON AND THE ROAD TOGETHER, and it is derived from both rather than given
# a height of its own. It runs from the top of the tiles to the foot of the strip -- a valley the
# eight tiles stand in front of and the Merchant's road runs along the bottom of.
#
# IT IS THE ONE RECT ON THIS BOARD THAT IS MEANT TO BE COVERED. Everything else here is placed so
# that nothing overlaps it; this is placed BEHIND two things that do, which is why its height is
# the distance between two other objects and can never be typed. Shorten the ribbon or widen the
# strip and the picture follows without anybody remembering to resize it.
#
# THE ARTWORK'S OWN ROAD USED TO HAVE TO LAND ON THE TOP OF THE STRIP, and that rule has gone --
# not relaxed because it was inconvenient, but because the strip stopped being a surface. It is
# where the Merchant is TOLD to walk; the picture behind him is scenery. The arithmetic says the
# same: the strip is 104 tall now rather than 64, so it wants 34% of the rect below the horizon
# and the old master had 8.8% of its height below its own. No crop of that file could satisfy the
# old rule, and stretching one to fit distorted the whole valley by 26% to do it.
#
# IT STARTS AT THE TOP OF THE CANVAS NOW, NOT AT THE TOP OF THE TILES. The picture used to begin
# where the ribbon begins, which left 55px of black above it with the status line floating in the
# middle of that -- a caption on a black strip above a picture, rather than a caption on the
# picture. Reaching y = 0 makes the valley the board's own ground rather than a panel inside it.
#
# WHICH PUTS THE STATUS LINE OVER THE SKY, and that is the one thing this costs. The band it sits
# in is a flat mist at luminance 144 and the type is cream: 2.2:1, against the 4.5 ordinary text
# wants. The page answers it with a shadow on the glyphs rather than a plate behind them -- a
# plate would be the black strip again, in the one place the picture was extended to remove it.
# AND IT ENDS AT THE FOOT OF THE BAND, which is one tile-air below the tiles. It used to run on
# past them to the foot of the road strip, 361 deep, because the strip was a separate row with
# painted ground to stand on. The strip is inside the band now, so the picture is the band: the
# tiles with equal valley above and below them, and nothing else.
BACKDROP_Y = 0
BACKDROP_H = RIBBON_Y + RIBBON_H - BACKDROP_Y    # 240
BACKDROP = {"x": X0, "y": BACKDROP_Y, "width": WORK_W, "height": BACKDROP_H}

# HOW MUCH OF THE PICTURE IS GROUND, as the fraction of its height at which it goes dark and
# stays dark. Measured off the file, not chosen. Published so the page and the records agree
# about it, and so a replacement has a number to be read against by eye rather than nothing.
#
# THE RULE CHANGED WITH THE PICTURE, AND THE OLD ONE WAS MEASURING NOISE. It was "the sharpest
# darkening in the lower half", which works on a frame with a HORIZON -- the old valley had one
# and the rule found it at 0.871. This picture has none: it is a continuous fall from mist at 146
# to mud at 43, with no edge anywhere, so the sharpest darkening in its lower half is a fifteen-
# row band of wet earth at 0.958 and the number would have said the ground begins almost at the
# bottom of a frame that is ground for most of its height.
#
# SO BOTH ARE MEASURED THE SAME WAY and the three can be compared: the first row from which the
# picture is within a tenth of its own foreground darkness and never returns above it. v02 gives
# 0.921, v03 0.554, and this one 0.656. The README asked a replacement for "a third of the height
# below the horizon" and everything since v02 has had it.
BACKDROP_GROUND = 0.548   # recorded, no longer enforced


def configure(seal: int) -> None:
    """Set the mark size at launch and recompute the two numbers that hang off it.

    THE ONLY SUPPORTED OVERRIDE, and it exists so a size can be tried without editing this file
    and remembering to put it back. Everything else here stays typed where it is: this is not a
    settings system, it is one lever with one caller.

    EVERYTHING ON THE MARK'S OWN CHAIN IS REASSIGNED, and the chain is longer than it looks.
    Everything that reads SEAL through seal_slots() or as_dict() looks it up when it is called and
    needs nothing done to it; everything that is a module-level EXPRESSION over SEAL is frozen at
    import and has to be asked again here. A test parses this file for that second set and
    requires every one of them to appear below, because a typed list of what a lever moves is a
    list of what somebody remembered.

    WHAT THIS DOES NOT DO IS MOVE THE RIBBON. RIBBON_H is declared, not derived; a larger mark
    does not grow the band to fit, it overflows it. That is deliberate -- the ribbon's height is
    paid for by the wheel, and pricing it is icon_lab/generate_tile_column.py's job, not a flag's.
    check() is what refuses the overflow, so call it after this and believe what it says.

    IT DOES MOVE THE TILE, which is new, and it is the same fault twice over. The controls column
    is Allocation's mark carried down, so a flag that changed SEAL and left MARKS_X alone left the
    column standing where the OLD mark had been -- check()'s strip guard then said the strip was
    52 where the tile's margin was 41, and the right answer looked like a broken board. The tile
    is now derived from the mark too (it is the mark plus TILE_PAD), so the same thing would have
    happened to all eight boxes.
    """
    global SEAL
    global TILE_W, TILE_H, TILE_INNER_W, TILE_INNER_H, TILE_RADIUS, TILE_IN_SLICE
    global MARK, MARK_AIR, MARKS_W, MARKS_X, ROW_END, ROW_W, CONTROL_BOX
    global ROAD_Y, ROAD_H, ROAD
    global BUILDINGS_ROW_H, BUILDINGS_MAX_ROWS
    if seal < 1:
        raise SystemExit("a mark of %d px is not a size" % seal)
    SEAL = seal
    TILE_W = SEAL + 2 * TILE_PAD
    TILE_H = 2 * SEAL + SEAL_INSET + 2 * TILE_PAD
    TILE_INNER_W, TILE_INNER_H = inner(TILE_W, TILE_H)
    TILE_RADIUS = round(TILE_W * TILE_RADIUS_FRAC)
    TILE_IN_SLICE = (SLICE_W - TILE_W) // 2
    MARK = SEAL
    MARK_AIR = SEAL_INSET
    MARKS_W = MARK
    # AND THE BOX ROUND IT, which the typed list did not have and the AST-derived guard found on
    # its first run after the box was added -- a bigger mark would have grown the three emblems
    # and left their grounds at 62, which renders as artwork overflowing its own panel.
    CONTROL_BOX = MARK + 2 * CONTROL_PAD
    MARKS_X = tile_x(TILES - 1) + BORDER + seal_slots(1)[0]["x"]
    ROW_END = MARKS_X + MARKS_W
    ROW_W = ROW_END - X0
    # AND THE ROAD, WHICH IS NEW AND IS THE BAND'S DOING. The strip is the part of the valley
    # below the tiles, so a taller tile eats into it; at a mark big enough it goes to nothing and
    # then negative, and check()'s band guard is what refuses that rather than this.
    ROAD_Y = TILE_Y + TILE_H
    ROAD_H = (RIBBON_Y + RIBBON_H) - ROAD_Y
    ROAD = {"x": ROAD_X, "y": ROAD_Y, "width": ROAD_W, "height": ROAD_H}
    # AND THE BUILDING CARDS, which are the control box's height on purpose -- a card is a duty
    # plate so that the stack reads as the board's own furniture. That makes them part of the
    # mark's chain, and the AST guard found them the first time this ran: a bigger mark would
    # have grown the plates and left the cards at 62, and the stack's ceiling with them.
    BUILDINGS_ROW_H = CONTROL_BOX
    BUILDINGS_MAX_ROWS = (BUILDINGS_ROOM + BUILDINGS_ROW_GAP) // (
        BUILDINGS_ROW_H + BUILDINGS_ROW_GAP
    )

# EVERY DISC ON THIS BOARD FILLS THIS MUCH OF ITS OWN SQUARE, and the number lives here rather
# than in a README because it has now been got wrong three times: the three coins, then the three
# grey resource seals, then the two red action seals, each set arriving with its discs at a
# different fraction and each one reading as a layout fault rather than a difference in the
# drawings. A seal and a coin are meant to be interchangeable in one slot at one size, and nothing
# in the drawings enforces that -- so it is asserted, by tests/action_board, against the files.
SOLID_FRACTION = 0.906
SOLID_TOLERANCE = 0.004

# THE FLOOR, NOT THE VERDICT. A seal's bounding disc is the widest its art ever gets, and these
# seals are not circles -- the wax is scalloped and lopsided, so the widest point of one is not
# the point facing the other. Measured against the real alpha masks at the real placement, the
# rims clear each other by 4.85px where this conservative figure says 2.1. So it is held at zero:
# it catches the fault that actually happened, which was the two bounding discs INTERSECTING at
# -0.7 while the box arithmetic read "corner overlap 18 x 42" and sounded roomy. How much daylight
# looks right is not a thing this file can know, and a threshold invented here would be a metric
# posing as a judge.
DISC_CLEARANCE = 0

# ---- the two action cards ----------------------------------------------------------------------
# 590 x 295 IS EXACTLY 2:1, and that is worth more than the nineteen pixels it costs against a
# taller box. The masters are generated at 2:1, so `fit: cover` crops nothing at all -- what the
# generator drew is what the card shows, end to end. Every earlier shape clipped something: the
# 375 x 184 slot took 1.9% of the height, and a 600 x 320 box took 6.25% of the width.
# ONE GAP UNDER THE PICTURE, which is what it has always been -- but the picture is shorter, so
# the row comes up 121 with it. It used to be measured off the road strip, which was the lowest
# thing above it; the strip is inside the band now and the picture's own foot is the edge the
# cards stand clear of.
ART_Y = BACKDROP_Y + BACKDROP_H + GAP            # 256

# THE CARDS ARE MEASURED OFF THE RIBBON'S GRID, NOT TYPED. The right-hand column is ONE DUTY TILE
# wide and sits under Allocation, so everything in it -- Take Tithe, Show Map, Hire Building, the
# City -- is the width of the tile above it. The two cards then fill what is left, which is the
# first seven tiles split in two: card two's right edge lands on Ordination's right edge, and the
# gap it leaves before the column is the board's own GAP rather than a remainder.
#
# IT USED TO RUN THE OTHER WAY. ART_W was 590, typed, and SIDE_W was whatever the canvas had left
# over -- 132, which matched no tile and lined up with nothing. Every edge on this row now stands
# on a tile edge above it.
# EACH CARD IS THREE DUTY TILES WIDE, counted off the ribbon above it: three tiles and the two
# gaps between them. Card one then covers Clerical, Taxation and Produce and ends on Produce's
# right edge; card two covers Build Roads, Construct and Give Alms and starts on Build Roads'
# left edge. The ribbon is 3 + 3 + 2, and every vertical edge on this row stands on a tile edge.
ART_W = 3 * SLICE_W + 2 * TILE_GAP               # 494, three of the ribbon's columns
# AND 2:1 IS BACK, which is the whole reason to prefer this width. The masters are generated at
# 2:1, so at 494 x 247 `fit: cover` crops nothing -- what the generator drew is what the card
# shows, end to end. The earlier 579 x 205 was 2.82:1 and threw away 30% of every illustration.
ART_H = ART_W // 2                               # 247, exactly half

# Show Map, Hire Building and the City stay one tile wide, under Allocation. THEY NO LONGER LINE
# UP WITH THE TITHE, and that is the cost of centring the row: the Tithe moved with the cards to
# TITHE_X and this column stayed on the board's right margin, so the two are 93 apart. It is the
# one visible seam in this arrangement and it is deliberate -- a row aligned to the ribbon and a
# column aligned to the margin cannot both be had.
SIDE_W = SLICE_W
SIDE_X = X0 + WORK_W - SIDE_W

ART_GAP = GAP

# THE WIDTH THE WHEEL IS SIZED IN, WHICH IS NOT WHERE IT STANDS.
#
# gridArea() takes this and the row's x; gridCells() fits three 2:1 rectangles inside it and the
# three sliders work from there. It used to be READ off an object -- the row ran to the building
# stack, the rightmost thing standing in it -- which was the right way to do it while something
# stood there. Six and six flank the wheel now and nothing is on that line, so reading it off an
# object would mean reading it off a margin pretending to be one.
#
# SO IT IS THE WIDTH IT ALREADY WAS, KEPT ON PURPOSE AND SAID SO. Sizing the wheel to the new
# right-hand column instead would take the area from 1174 to 1020 and the arrangement with it --
# a thirteen percent smaller wheel, out of a change that was meant to move it rather than shrink
# it. The expression is the old one, preserved: the stack's own left edge, one gap short of it,
# measured from the module's margin.
GRID_W = (SIDE_X - GAP) - X0                     # 1174, the width the wheel has always had

# AND THE STATUS LINE IS AS WIDE AS THE TWO CARDS IT STANDS OVER, which is not how it started.
# It spanned WORK_W -- the whole module less its margins -- so a long line ran out over the
# controls column, which belongs to nothing the line says, and a short one floated in the middle
# of a width nothing else on the board uses. The cards are what it sits above and what it is
# read against, so they are what it follows.
#
# WRITTEN HERE RATHER THAN AT STATUS ABOVE, because ART_W is measured here and STATUS is declared
# a long way up: a number typed twice is one that disagrees the first time either moves. If the
# cards ever change width the line changes with them.
STATUS["width"] = 2 * ART_W + ART_GAP

# THE CARD ROW STARTS ON THE FIRST TILE'S LEFT EDGE. It began at that tile's CENTRE for a while,
# so the row read as hung beneath the eight rather than butted against them -- and the price was
# that nothing on the board shared a vertical line with anything else. The cards line up with the
# ribbon now: Clerical's left edge and Devotion's left edge are the same x, which is the one
# alignment a player's eye can actually use.
#
# THE CONTROLS DO NOT COME WITH IT. They sit on Allocation's mark, because that is what they are
# made of; so pulling the row 77 to the left opens a gap between the Tithe and the column rather
# than dragging the column off the tile it belongs to.
# AND IT NO LONGER STARTS ON THE BOARD'S MARGIN, BECAUSE SOMETHING STANDS TO ITS LEFT NOW.
#
# The twelve buildings were a column down the right and the row began where the module began.
# Six and six flank the wheel instead, so the left column needs a site's width and a wide gap
# before the first card -- and the whole block, status line, cards and wheel together, moves
# right to make it. NOTHING ABOUT THE BLOCK'S OWN SIZE CHANGES: it is the same two cards the same
# distance apart, standing further over.
#
# ANCHORED ON THE RIGHT AND NOT ON THE LEFT, which is what makes the two gaps equal without
# either being typed. The right column ends one GAP inside the canvas; a wide gap before it is
# the wheel's right edge; the block is as wide as it ever was; and ROW_X is what is left. The
# left margin that falls out of that is 60 against the right's 16, which is asymmetric and is
# the consequence of pinning the stack to the canvas rather than to the module.
SITE_W = 128                                     # a building site, wide enough for the longest
SITE_H = 98                                      # name under a 90 x 58 engraving
# THE TWO COLUMNS' OWN x, NAMED RATHER THAN RE-DERIVED. check() worked each of these out inline
# three times over, in three slightly different arrangements of the same four names, which is
# how a reader ends up proving the arithmetic instead of reading the claim.
BUILDING_LEFT_X = 0                              # filled below, once ROW_X exists
BUILDING_RIGHT_X = 0
ENGRAVING_W = 90
ENGRAVING_H = 58
ROW_X = (CANVAS_W - GAP - SITE_W - GAP_WIDE) - (2 * ART_W + ART_GAP)   # 220
BUILDING_LEFT_X = ROW_X - GAP_WIDE - SITE_W      # 60, one wide gap left of the wheel
BUILDING_RIGHT_X = CANVAS_W - GAP - SITE_W       # 1256, one gap inside the canvas

# NO WORDMARK STANDS ON THIS BOARD ANY MORE. It was parked at the foot of the free column, under
# the player board, and it was taken off when the seat table moved there: the column holds the
# panel, the player board and the table, and what is left under them is air. The setup page
# still draws the game's name and keeps its own record of where the drawing came from.

# AND THE LINE MOVES WITH THE CARDS IT STANDS OVER, for the reason its width follows them: it is
# read against the two pictures, not against the module.
STATUS["x"] = ROW_X

# AND THE ROW NOW ENDS WITH A MARK, not with the Tithe. The three standing controls -- Show Map,
# Hire Building and the commit -- are a column of marks, and the row reads cards, Tithe, controls.
# The Tithe takes what is left of it.
#
# WHERE THE COLUMN ENDS IS WHERE THE ROW ENDS, and the column is placed by the eighth tile rather
# than by the board's margin -- see MARKS_X below for why. So this cannot be stated until the
# column has been, and ROW_END is published down there with it.
# MOVED UP FROM BELOW THE ROW. It used to sit with the rest of the tile's drawing, which was
# fine while nothing outside the tile asked where a mark goes. The controls column is placed
# off Allocation's mark, and a module-level expression cannot call a function declared after
# it -- so the choice was to inline the centring here and let two expressions drift, or to put
# the one that owns it in front. This is the one that owns it.
def seal_slots(n: int) -> list:
    """Where a duty's seals sit INSIDE its tile, for a duty with n actions.

    RELATIVE TO THE TILE, not the board, because the tile is what moves. Eight tiles have eight
    different x, and a seal position written in board coordinates would be eight facts where one
    will do.

    A one-action duty gets ONE seal where the FIRST of two would go -- not centred in the space,
    and not the first of two with an empty slot beside it.
    An empty slot is a hole nobody can fill, and Taxation and Allocation genuinely have one action
    each; `duty_text.json` is what says so.

    THE PAIR IS CENTRED IN THE TILE, which has been three different claims as the tile changed
    shape. It hung from the duty's name at one inset while the tile was exactly as tall as the
    pair asked for: one inset everywhere, nothing left over, nothing to centre. Then the mark
    shrank and the tile kept its height, leaving 56 spare, and hanging would have put all 56 below
    the lower mark -- a pair sitting high in a box that looks nudged. So it was centred in the
    room UNDER THE NAME.

    THERE IS NO NAME NOW AND NO ROOM UNDER IT: the tile is the two marks and TILE_PAD, so the
    room is the whole inner box and the centring comes out at exactly TILE_PAD on every side. The
    rule did not change, its input did -- which is the point of having written it as a centring
    rather than as an inset.
    """
    room = TILE_INNER_H
    pair = 2 * SEAL + SEAL_INSET
    top = (room - pair) // 2
    x = (TILE_INNER_W - SEAL) // 2
    # EVERY FIRST MARK ON THE SAME LINE, WHATEVER THE TILE HOLDS. A single mark used to be centred
    # in the space it had, which put Taxation's and Allocation's half a mark lower than the top
    # mark of every tile beside them -- and on a ribbon of eight that reads as two tiles done
    # wrong rather than as two tiles that are different. One mark goes where the FIRST of two
    # goes, so where a mark sits stops depending on how many the tile has.
    #
    # WHICH LEAVES TAXATION AND ALLOCATION BOTTOM-HEAVY, and that is now visible in a way it was
    # not: their box is drawn round a pair that is half empty, so the frame hugs nothing at the
    # foot. It is still the right trade -- eight boxes of one height with their first marks on one
    # line beats two boxes that are shorter than the rest -- but it is a trade, not a free lunch.
    if n == 1:
        return [{"x": x, "y": top, "size": SEAL}]
    if n == 2:
        return [{"x": x, "y": top, "size": SEAL},
                {"x": x, "y": top + SEAL + SEAL_INSET, "size": SEAL}]
    raise SystemExit("a duty with %d actions has no seal arrangement here" % n)


# HOISTED FOR THE SAME REASON seal_slots() IS, and it is the other half of the same answer. The
# controls column is placed off Allocation's MARK, and a mark's board position is now two steps
# from the pitch rather than one: the slice, then the tile centred in the slice, then the mark
# centred in the tile. tiles() wants this and so does MARKS_X, which is declared above tiles() --
# so either the expression is written twice and allowed to drift, or the thing that owns it goes
# in front of both. This is the thing that owns it.
TILE_IN_SLICE = (SLICE_W - TILE_W) // 2          # 40, the air each side of a tile in its column


def tile_x(i: int) -> int:
    """Where the i-th duty's tile opens, in board coordinates.

    CENTRED IN ITS COLUMN, which is what keeps every mark on the pixel it already occupied. The
    mark was centred in a tile that filled the column; the tile is 74 now and centred in that
    same column, and the mark is centred in the tile -- so two centrings compose to the one the
    board had before, and nothing on the ribbon moves sideways. check() asserts it rather than
    leaving it to this comment.
    """
    return X0 + i * TILE_PITCH + TILE_IN_SLICE


# ---- the controls column ----------------------------------------------------------------------
# THREE MARKS AT THE END OF THE ACTION ROW: Show Map, Hire Building, and the commit.
#
# THE COLUMN IS THE EIGHTH TILE'S MARK, CARRIED DOWN. Not "near" it and not centred under it by a
# number worked out here -- the same box, to the pixel: Allocation's artwork sits at 1261..1329
# inside its frame, and so do these. That single fact gives the column its x, its width and the
# row's right edge, and it is why there is no margin arithmetic in this section at all.
#
# IT USED TO BE FLUSH WITH THE WORKING EDGE, 41px to the right of this, and the two right edges
# lining up made it look deliberate from a distance while no two emblems on the board shared an
# axis. Nothing else here is justified to the margin -- the cards hang off tile centres -- so the
# column was the one object relating to the page rather than to the board.
#
# WHAT IT COSTS: 43px at the right of the action row with nothing in it, and the Tithe down to 120
# from 159, since the Tithe is what the row has left after the cards and this. Both are real and
# neither is hidden: the strip has no owner until something lands in it.
# WHICH MARK BEGINS THE PHASE AGAIN, named because two rules turn on it: the press it answers
# and the cue it plays.
#
# `redo_phase` AND NOT `redo`, because what it redoes is the part of the answer. A mark that
# restarts the whole turn is a different control with a different copy of the board behind it,
# and the day it is drawn the two have to be told apart in a filename, in duty_text.json and in
# this tuple -- by which time `redo` would be one of them and nobody would remember which.
# THE GLYPH THE SINGLE UNDO WEARS. There were two cuts, a plain arrow for the turn and an
# arrow with a swirl round it for the phase; with one control left it keeps the swirled one.
REDO_ICON = "redo_phase"
# AND THE COLUMN, IN THE ORDER IT IS DRAWN.
#
# THERE WERE TWO OF THESE FOR AS LONG AS THERE WERE TWO BOARDS. v1 stacked its marks from the
# titles' line with the commit pinned at the row's foot -- 229px of span against the 248 four
# boxes need -- so it could not hold the restart, and this file carried its three alongside v2's
# four. Every change to the column then had to answer "which list?", which is a question about a
# page that no longer exists. One board, one list.
#
# THE RESTART SITS ABOVE THE COMMIT, which keeps the foot of the column because it is the mark
# that ends a turn.
REDO_TURN_MARK = "redo_turn"

# THE BLOCK IS TWO COLUMNS NOW, AND EACH OF THEM IS STILL A LIST.
#
# THREE THINGS YOU DO AND TWO THINGS YOU UNDO. The map, the hiring and the confirm are the turn
# being played; the two restarts are the turn being taken back. Stacked as one list of five that
# distinction was carried by nothing but the order, which is the weakest way to say anything --
# and the alternative that was tried first, a restart sitting BESIDE another mark inside one
# column, cost more than it looked: a column that holds a row somewhere in it is no longer a
# list, and "the gaps are equal, measured by the ink" stops being one sentence.
#
# TWO LISTS KEEPS THAT SENTENCE. It is said twice instead of once.
# AND THEN THEY LEFT THE CORNER ALTOGETHER. Two columns in the top right were an arrangement
# the board had room for while nothing else wanted that corner; the buildings want it, and the
# question "where do five marks go" turned out to have a better answer than "where they were".
#
# ONE ROW, UNDER THE CITY. The City is the one cell on the wheel with dead space beneath it, it
# is the middle of the board, and a row centred on it reads as the board's own controls rather
# than as a panel parked at an edge. The order is the turn's: hire and the map are the two that
# stand apart from a turn, then the two restarts, then the confirm last -- which is where a
# confirm belongs in a row that is read left to right.
#
# AND IT IS A ROW AND NOT A PLATE. A duty plate means a thing with state; these are verbs. The
# arrangement they had wore a panel because a column of three needed one to read as a group;
# five on one line, centred under a cell, do not -- and a panel there would read as a thirteenth
# duty and lie about the hit target, which is the whole plate for a duty and the glyph here.
# IT WAS FIVE AND IT IS THREE. Hiring left this row for the building frame, where the card
# being hired is the one on screen and its price is printed two lines above the press -- a mark
# here had to answer "which card?" and the frame answers it by construction. And the second
# restart went with the phase it restarted: with two phases and one of them crossed by the last
# acolyte landing rather than by a press, "again from the top of this phase" and "again from the
# top of this turn" had stopped being different enough to be two controls.
MARKS_ROW = ("map", REDO_TURN_MARK, "commit")

# WHICH LINES THE SHORT COLUMN STANDS ON, by index into the long one.
#
# ONE RHYTHM AND NOT TWO. If each column divided the row by its own count, three marks would be
# spaced 9.7 apart and two marks 52.5 -- measured, not guessed -- and the short column would
# float with five times the air of the one beside it. Nothing would line up with anything and
# the block would read as two unrelated panels. So the LONG column sets the lines and the short
# one stands on two of them; the gaps stay equal and stay measured by the ink, in both columns,
# because they are the same gaps.

# AND THE FLAT ORDER, which is what everything that does not care about columns walks: the
# generator bundling a cut per mark, the guards, the page's own hover. Derived rather than typed,
# so a mark added to a column cannot be missed by the half of the code that reads a list.
MARKS_ORDER = MARKS_ROW

# WHICH MARK WEARS WHICH CUT, WHERE THE TWO DIFFER. One entry, and it is the single undo: there
# were two arrows filed, a plain one for the turn and one with a swirl round it for the phase,
# and the control that is left keeps the swirled one.
MARK_ICON = {REDO_TURN_MARK: REDO_ICON}

# AND EVERY CUT THE BOARD NEEDS FILED, WHICH IS NO LONGER ONE PER MARK. Hiring is pressed in the
# building frame rather than in the row, so its cut is still wanted with no mark to hang it on;
# and the undo wears a cut named after a mark that has gone. Asked here so board_assets has one
# list to walk rather than a rule of its own about which names are marks.
# AND THE MARK A HOLDER PRESSES INSTEAD OF THE HIRE, which is in no row either: a building
# already yours is not one to buy, so its corner carries "use" where a stranger's carries
# "hire". The Guild is what it was added for.
ICON_KEYS = tuple(dict.fromkeys([MARK_ICON.get(m, m) for m in MARKS_ORDER]
                                + ["hire", "use"]))

# AND EVERY CONTROL THE BOARD HAS WORDS FOR, which is a third list and not a fourth copy. A mark
# is titled by its own name even where it wears another's cut, and the frame's press is titled
# though it is in no row -- so the wording covers the marks AND the cuts, and duty_text.json is
# held to having a name for each.
CONTROL_NAMES = tuple(dict.fromkeys(tuple(MARKS_ORDER) + ICON_KEYS))

# A MARK HERE IS A TILE'S MARK, FULL STOP. It was SEAL less the frame, back when a tile's mark
# wore one and a control did not, so that the same emblem came out the same size in both places.
# Neither wears a frame now, so the correction has nothing to correct and the two are one number.
MARK = SEAL                                      # 50
# AND THE AIR BETWEEN THEM IS THE TILE'S INSET, for the same reason. It was SEAL_INSET plus two
# frames, because that was the CLEAR space between two framed pictures; with no frames the clear
# space and the box gap are the same 6.
MARK_AIR = SEAL_INSET                            # 6
MARKS_W = MARK

# ---- and the box round each one ---------------------------------------------------------------
# THE THREE USED TO STAND ON NOTHING. Every other object in the action row has a ground -- the
# cards are pictures, the Tithe is a .panel -- and the controls were bare artwork on the canvas,
# which is black here because the backdrop ends at the foot of the ribbon, well above this row.
#
# IT IS THE TITHE'S PANEL AND NOT THE DUTY TILE'S PLATE, which was the other candidate and is
# wrong twice over. A tile is GLASS, 55% of --plate over the picture behind it; there is no
# picture behind this row, so the same treatment carried down is 55% of a dark colour over black
# and very nearly invisible. And a tile means "selectable, takes the gold rim when chosen" --
# Show Map and Hire Building are never chosen, so it would promise a state they cannot enter.
#
# THE PAD IS THE BOARD'S INSET, and it is what forced this into geometry rather than leaving it
# a CSS flourish. Two 6s round two marks is 12 of box where the column has 6 of air, so boxes
# drawn around the marks WHERE THEY STOOD would have overlapped by 6. The fix is to say what the
# column is a column of: it is three BOXES, MARK_AIR apart, each holding a mark. The marks move
# apart to suit the boxes rather than the boxes being squeezed to suit the marks.
CONTROL_PAD = INSET                              # 6
CONTROL_BOX = MARK + 2 * CONTROL_PAD             # 62
# NO MARKS_H. It was len(MARKS_ORDER) marks plus their air -- the height of one even stack -- and
# the column is not one stack any more. Keeping it would have left a constant that reads like the
# column's height and is not, which is the kind of fact that survives a refactor by being nearly
# right. mark_slots() knows where the three marks are; nothing else needs a total.

# ALLOCATION'S MARK, asked of the tile rather than retyped. seal_slots() places a mark inside its
# tile and the tile is placed on the pitch, so this is the one expression that survives the ribbon
# changing width, the seal changing size, or a ninth duty arriving.
MARKS_X = (tile_x(TILES - 1)                     # the eighth tile's left edge
           + BORDER + seal_slots(1)[0]["x"])     # its mark, inside the border
ROW_END = MARKS_X + MARKS_W                      # 1320
# AND ITS WIDTH IS MEASURED FROM WHERE ITS CONTENTS BEGIN, WHICH IS NO LONGER THE CARDS.
#
# This was the row's own span: the first card's left edge to the eighth tile's mark, holding
# cards, Tithe and controls. The cards have moved 192 right to make room for a building column
# and the other two have not -- so measured from the cards it reads 1100 for 1240 of contents,
# which is not a row that overflowed but a width taken from the wrong end. X0 is where the things
# still in it start.
ROW_W = ROW_END - X0                             # 1292

# THE TITHE IS DECLARED NOW, NOT WHAT THE ROW HAS LEFT. It was the remainder for as long as the
# row was packed edge to edge -- cards, gap, cards, gap, Tithe, gap, controls -- so its width was
# whatever the others did not want. The row is not packed any more: it starts at the first tile's
# LEFT EDGE rather than its centre, which pulls the cards and the Tithe 77 to the left, while the
# controls stay on Allocation's mark because that is what they are. The slack lands between the
# Tithe and the controls, where it is visible and intended, instead of silently resizing the
# Tithe. check() reports it rather than deriving it away.
#
# AND IT IS ONE DUTY'S COLUMN WIDE, which is where 154 comes from and why it is SLICE_W rather
# than a number. It was 120 while it held three resource discs in a stack and 120 was what the
# packed row had left; the discs are gone, so the only thing still asking for a width is the
# eye. One column of the ribbon is the width every other object on this board is built out of --
# the cards are three of them, the tile used to be one -- so the Tithe is one of them too.
TITHE_W = SLICE_W                                # 154
# AND IT HANGS OFF WHERE THE ROW USED TO BE, WHICH IS NOW A SEAM WORTH NAMING.
#
# This rect is not drawn on v2 -- the wildcard is answered on its own tile, and the note in the
# template says so at length -- and it is kept because another board draws the panel from this
# same file. It used to sit after the two cards, which was one statement while the cards opened
# on the module's margin.
#
# THE CARDS MOVED 192 RIGHT and this did not come with them. A box nothing here draws, dragged
# along by a row it is no longer part of, would have walked into the controls column -- and the
# slack guard below, which exists to keep those two apart, is what caught it. So the derivation
# says X0 rather than ROW_X: the same number it always was, now written as the margin it meant
# rather than as a row that has gone somewhere else.
TITHE_X = X0 + 2 * ART_W + 2 * ART_GAP           # 1048, where the row used to end
ART_RATIO = ART_W / ART_H                        # 2.0 exactly

# The action NAME is printed on the picture, top left. The effect line is NOT: it moved off the
# artwork into the top box, which halved the scrim count and gave the bottom of every picture
# back -- the corner the briefs now reserve for the close dark foreground element.
CAP_SIZE = 14
CAP_PAD_X, CAP_PAD_Y = 10, INSET
CAP_LH = 1.2
CAP_TEXT_H = round(CAP_SIZE * CAP_LH)             # 17, one line of caption
CAP_H = round(CAP_PAD_Y * 2 + CAP_SIZE * CAP_LH)  # 29, the band the line sits in

# WHERE THE TITLES' FEET FALL, AS A BOARD POSITION. Named because something outside this row now
# hangs off it -- the two standing controls line up on it -- and the alternative was that other
# object re-deriving ART_Y + BORDER + CAP_PAD_Y + CAP_TEXT_H for itself, which is the same
# arithmetic in two places and the usual way two things stop agreeing.
#
# THE TEXT'S FOOT, NOT THE BAND'S. CAP_H's 29 includes the padding under the line, so the band
# ends at 270 while the lettering stops at 265. The thing the eye lines up on is the lettering.
CAP_TEXT_FOOT = ART_Y + BORDER + CAP_PAD_Y + CAP_TEXT_H   # 265

# ---- the confirm row -----------------------------------------------------------------------------
# No box under the cards -- the button alone, right-aligned to the card it confirms, on the same
# THE CONFIRM ROW IS GONE. Three buttons, one of which showed at a time, reserving a band 48 tall
# plus a gap across the whole board for whichever one it was. It is one mark now, at the foot of
# the controls column, and the 64 px it held went to the road above the cards.
#
# CONFIRM_Y, CONFIRM_H, CONFIRM_SIZE and CONFIRM_PAD_X are gone with it, and confirm_for() with
# them. A button that is a mark has no type size and no padding: it has SEAL, like every other
# mark on this board.

# ---- the right-hand column -------------------------------------------------------------------
# SIDE_X and SIDE_W are set with the cards above, because the column is now what the cards are
# measured against rather than what is left after them.

TITHE = {"x": TITHE_X, "y": ART_Y, "width": TITHE_W, "height": ART_H}
# THE TITHE'S TITLE IS AN ACTION CAPTION, not a panel label. It sits at the top of its box on the
# same line as "Ordain" and "Silversmith", because taking the tithe is the third choice in that row
# and the three titles are one row of titles. Its size, its top inset and its line height are the
# art caption's and are not set here, so the row cannot fall out of line by somebody editing one of
# the three.
TITHE_LABEL_SIZE = CAP_SIZE
# ONE PIXEL HIGHER THAN THE CAPTION'S INSET, and that pixel is the panel's border. The action card
# has no border, so its caption at a 6 starts 6 below the top of the card; the Tithe is a bordered
# panel, so a child at a 6 starts 7 below the top of the box. Measured on the rendered page: the
# two titles came out 283.4 and 284.4. This is the fault test_a_bordered_box_measures_its_children
# _inside_its_border already names, met once more.
TITHE_LABEL_TOP = CAP_PAD_Y - BORDER
TITHE_LABEL_H = CAP_TEXT_H                               # 17, the caption's own line

# ---- the control column, which is v2's and is NOT the Tithe's ---------------------------------
# WHERE THE THREE CONTROL MARKS STAND NOW THAT v2 HAS NO TAKE TITHE BOX.
#
# v2 chooses the wildcard's resource on the tile that offers it, so the box has nothing left to
# draw and the column that was laid out against it needs a rect of its own. TITHE above is NOT
# deleted: v1 draws the box from the same file and is not having this layout -- which is the
# arrangement CITY already lives under, one object published for the board that still wants it.
#
# THE RIGHT EDGE IS THE ROW'S, NOT THE CANVAS'S. SIDE_X - GAP is where the action row has always
# stopped: it is what PLAY_W is measured to, and it is the edge the Tithe box happened to end on.
# So the column is not moving to a new place, it is joining the line the row already keeps -- and
# the duty grid, which lines its own right-hand end up with the rightmost thing in this row, goes
# on reading one number rather than a second one that agrees today.
#
# AND IT BEGINS UNDER THE CAPTIONS. The box was ART_H tall because it carried a LABEL; a column
# with no label wearing that height holds 22px of nothing where a word is not. So it starts where
# the captions' own room ends and takes what is left of the row, which is what the column was
# already doing by closing up against the box's last resource.
#
# READ OFF THE CAPTION, NOT OFF THE TITHE'S LABEL. They are the same 22 today because the box's
# title IS an action caption -- but one of the two is about to stop being drawn here, and a
# column measured from a label v2 does not print is a column measured from nothing.
CONTROLS_W = SLICE_W                                     # 154, one column of the ribbon
CONTROLS_X = SIDE_X - GAP - CONTROLS_W                   # 1048
CONTROLS_TOP = (CAP_PAD_Y - BORDER) + CAP_TEXT_H         # 22, the caption's room
CONTROLS = {"x": CONTROLS_X, "y": ART_Y + CONTROLS_TOP,
            "width": CONTROLS_W, "height": ART_H - CONTROLS_TOP}

# THE THREE RESOURCES ARE OFF THE BOARD, AND SO IS EVERYTHING THAT PLACED THEM. TOKEN,
# TOKEN_SPREAD, TOKEN_ORDER, token_cap() and token_slots() are all deleted, with their guards.
# The Tithe is a labelled box now and what goes in it is an open question.
#
# WHAT WENT WITH THEM IS WORTH NAMING, because it was the hardest-won arithmetic in this file and
# somebody will want it back if the discs return. token_cap() answered "how big may a Tithe
# resource be", and the answer was NOT simply the mark's size: three of them in a column had to
# fit the box's HEIGHT, which is ART_H, a number chosen for the artwork rather than for them. Its
# width term spent a long time dividing by two -- left over from a side-by-side arrangement -- and
# agreed with the right answer by luck until the Tithe narrowed to 120, at which point the discs
# silently went from 66 to 50. That is the shape of fault that argues for deriving a size instead
# of typing one, and git has the function if it is ever needed again.
#
# TITHE_INNER_W_PRE WENT TOO. It existed only because token_cap() needed the box's inner width
# before TITHE_INNER_W could be stated, which is a cycle the discs created and nothing else wants.

# THE GAP IS WHAT IS LEFT, which is the only honest way round. It was the rule that kept a column
# of three discs and a label inside a box that could not hold both at their stated sizes: lay the
# fixed parts out and let the gap take the remainder, rather than picking a gap and hoping, which
# is how the label gets quietly pushed out of the box. Nothing is laid out in here any more, so
# the box's inner size is all that is left of it.
TITHE_INNER_W, TITHE_INNER_H = inner(TITHE_W, ART_H)         # 152 x 245

# ---- the buildings: a frame in the card row and a column down the side ------------------------
# WHERE THE TWELVE GO, AND WHY IT IS HERE AND NOT IN THE ACTION ROW. The first design put them
# in the two duty cards' box on the grounds that Beginning of Turn shows a duty nobody is
# choosing, so the space is idle. Idle is not the same as sufficient: twelve buildings and their
# detail do not fit 1004 x 247 without miniature icons, and five mockups failed the same way
# each time. The constraint that settled it is that the duty wheel must be visible at all times,
# which leaves the right-hand end of the board and nothing else.
#
# NOTHING NEW IS TYPED HERE. The frame begins where the row's last box has always begun -- the
# same x the Tithe box and the control column were both laid out from -- and ends on the working
# column's right edge, which is the line every object on this board is measured to. The column
# under it is one ribbon slice wide, standing where the side column stands, so the duty grid
# goes on ending at SIDE_X - GAP and does not move because the buildings arrived.
BUILDINGS_X = TITHE_X                                    # 1048, the row's last box
BUILDINGS_W = (X0 + WORK_W) - BUILDINGS_X                # 324, out to the working column's edge
BUILDINGS = {"x": BUILDINGS_X, "y": ART_Y,
             "width": BUILDINGS_W, "height": ART_H}

# THE COLUMN IS A SLICE, not a width chosen for the longest name. A name is set in the cards'
# own caption face and this file cannot measure a font, so a width picked to fit "Indulgences"
# would be a number that is right until the face changes and wrong silently afterwards. One
# ribbon column is a width the board already keeps, it is wider than the longest name needs at
# the size below, and it puts the stack's right edge on the same line as the frame's.
BUILDINGS_COL_W = SIDE_W                                 # 154
# NO BUILDINGS_COL_X. It was X0 + WORK_W - BUILDINGS_COL_W, which is SIDE_X by another route,
# and its only reader was the key this file stopped publishing -- see as_dict. The column it
# named has not existed since the stack became six and six flanking the wheel.

# A CARD IS A DUTY PLATE'S HEIGHT. That is the single load-bearing measurement in the stack: it
# makes a building the same size as a thing the board already asks you to look at, and it is why
# the column reads as furniture rather than as a list beside a game. CONTROL_BOX is that height
# -- a mark plus its padding -- and it is taken rather than restated so the two cannot drift.
BUILDINGS_ROW_H = CONTROL_BOX                            # 62
BUILDINGS_ROW_GAP = INSET                                # 6, the air the marks keep

# NO BUILDINGS_NAME_SIZE. It was the cards' caption one size down -- 13 against 14 -- and it was
# published and read by nobody: the stack's names are sized by the stylesheet, which is where a
# size that only CSS uses belongs. The note it carried, that the frame and the stack should read
# as one system, is worth keeping and is the reason .bsite takes the caption's own face.

# AND ONE SIZE FOR EVERY OTHER WORD IN THIS REGION, which is a reduction of three numbers to
# one. The card's go-live round, the frame's effect, its terms and its build cost were 11, 12,
# 11 and 11 -- four values that nothing distinguished except that they had been arrived at
# separately. They are the same KIND of thing, small type under a name, and they are now the
# same size; what tells them apart is colour, which already carries meaning here, rather than a
# pixel nobody can see.
#
# IT IS THE ONE NUMBER THE LAB CAN DRAG, because it is the one that depends on the screen
# rather than on the board: small type that is right on a large monitor is unreadable on a
# laptop, and that is a judgement nobody can make from the geometry.
#
# SO IT IS CHOSEN AND NOT DERIVED, which makes it the odd number in this block. It began as
# NAME_SIZE - 1 and was read on a laptop, where it was too small; 14 is what was settled on at
# the slider. It is also the largest size at which all twelve effects still fit the frame --
# at 15 two of them are cut off and the readout says so -- so this is the top of its range
# rather than a point in the middle of one.
#
# THAT WAS THE FRAME. Since 2 January 2027 a card's sentence is set at the round panel's own
# line size, which the stylesheet states, and what takes this number on a card is the two rows
# at its foot. The readout still counts a card that would run past the panel.
#
# AND IT IS NOW LARGER THAN THE NAME ABOVE IT, which is worth saying out loud rather than
# leaving to be noticed. A card's name is 13 and its go-live round is 14. The name still reads
# as the larger of the two because it is uppercase and tracked, and the round is a dimmer
# grey -- but the numbers no longer agree with the hierarchy, and if that ever looks wrong the
# answer is to raise the name rather than to lower this.
BUILDINGS_WORD_SIZE = 14
# AND WHERE A CARD'S PRESS STANDS, WHICH IS ON THE ROUND PANEL'S OWN MARGINS. A card fills that
# panel, so its name begins where the round's does and its press ends where the panel's words
# end: 22 in from the side and 10 up from the foot, which is the padding `.rpanel` keeps. They
# were the caption's insets, 10 and 6, from the days a card stood in a duty frame -- and the
# press then hung outside the column the card's own words were set in.
#
# STATED HERE BECAUSE THE PAGE PLACES THE PRESS BY ARITHMETIC, and held to the stylesheet by
# test_a_card_keeps_the_round_panels_margins: the panel's padding is CSS and this is a copy of
# it, so the two are compared rather than trusted.
BUILDINGS_PAD_X = 22
BUILDINGS_PAD_Y = 10

# WHAT THE FRAME HOLDS, IN THREE BLOCKS UNDER ITS NAME.
#
# NO COLUMN FOR THE WORDS, AND NO AIR BETWEEN THE BLOCKS.
#
# THERE WERE SEVEN NUMBERS HERE: a 150 column measured against every effect string in
# configs/buildings.json, a leading, two wider columns for the labels, and the three spacings
# that stacked the effect, the terms and the build cost down the buildings frame at absolute
# tops. They were the right seven for a frame whose three blocks this file placed.
#
# THE WORDS ARE A PANEL NOW and the browser lays them out: `.binfo` is a flex column with its
# own padding and one gap, opened over the site that was pressed, and every one of the seven
# stopped describing anything the day it arrived. The measurement that checked whether the
# longest effect would be cut off used to add them up; it measures a probe wearing the panel's
# own class instead, so the padding and the gaps come from the stylesheet that draws the real
# thing and there is nothing here for it to read.

# HOW MANY CARDS THE SIDE CAN HOLD, which is a ceiling and not a wish. The stack's foot is pinned
# at draw time to the lowest duty plate on the board -- a number this file cannot know, because
# three sliders decide where the wheel sits -- so what is stated here is the room between the
# frame's foot and the canvas, which is the most the stack can ever have. A game that drew more
# buildings than this would have to lose the row height or the frame, and a stack that silently
# dropped the overflow would be the worst of the three.
#
# AND IT IS MEASURED FROM THE LIFTED ROW, NOT FROM ART_Y. The page draws the card row at the top
# of the board rather than where this file puts it -- the duty wheel took the middle, so the two
# pictures were lifted to sit under the status line -- and the lift is the one number in that
# arrangement that lives in the template instead of here. It is a subtraction, not a choice:
# the row's foot is one gap under the status bar's. Stating it here means the stack's ceiling is
# measured against where the frame is DRAWN, and the template has somewhere to read the lift from
# instead of recomputing it beside a 16 of its own.
ART_LIFT = ART_Y - (STATUS["y"] + STATUS["height"] + GAP)    # 186
ART_Y_LIFTED = ART_Y - ART_LIFT                              # 55, one gap under the status bar
# WHERE THE CARD ROW ACTUALLY ENDS, NAMED. ART_Y is the unlifted design position and is still
# what the tithe, the controls and the buildings frame are placed from; the row the player sees
# is drawn at ART_Y_LIFTED, so its foot is 302 and not 488. That difference has cost a reader
# the wrong number at least once -- an anchor for anything standing beside the row has to be
# this one, and naming it is cheaper than remembering which of the two to use.
ART_FOOT_LIFTED = ART_Y_LIFTED + ART_H                       # 302
BUILDINGS_ROOM = CANVAS_H - (ART_Y_LIFTED + ART_H + GAP) - GAP

# ---- THE SITE GRID, WHOSE VERTICAL PLACEMENT IS GEOMETRY AND WHOSE HORIZONTAL IS NOT ---------
#
# drawBuildings measures the wheel's rendered cells for `left` and `right`, because three
# sliders decide where those land -- so the columns' x cannot come from here and does not. The
# grid's TOP, its HEIGHT and its ROW RHYTHM are another matter: they are arithmetic on names
# this file already owns, and they were arithmetic in the template's JS on two constants the
# template owned by itself. Both are published now, so the closed form below and the drawing
# read the same numbers.
BUILDING_GRID_Y = ART_FOOT_LIFTED + X0                       # 330, the row's foot and a margin
# THE OPENING ROUND HANGS BELOW A SITE rather than inside it, so every site is the same height
# whether it has one or not -- which means the box the grid centres is one line short of what a
# column occupies. Given back here, or the bottom row's round sits on the canvas edge. (This
# was BUILDING_ROUND_DROP in action_board_v2.html.tmpl, where the closed form below could not
# see it.)
BUILDING_ROUND_DROP = 20
# AND THE RHYTHM, WHICH IS NOT ONE OF THE BOARD'S TWO GAPS AND SO IS NOT IN gaps(). A site
# carries a name under a picture and the next one's picture must not read as part of it; three
# gaps is what that came to. check() asserts it is a whole multiple of GAP rather than demanding
# it be GAP or GAP_WIDE, which is what gaps() demands of everything in it.
BUILDING_ROW_GAP = 3 * GAP                                   # 48


# ---- THE ALMS TABLE, WHICH STANDS IN THE BOARD'S OWN LEFT COLUMN -------------------------------
#
# EVERY ONE OF THESE FOUR NUMBERS IS A RELATIONSHIP AND NOT A MEASUREMENT, which is the whole
# reason the box is here rather than in the page. It is the LEFT BUILDING COLUMN widened by one
# gap on each side -- so it reads as the head of the stack below it, which is what it was asked
# for -- and it stands level with the card row at the top and at the foot.
#
# THE EXTRA WIDTH CAME OFF THE LEFT AND NOT THE RIGHT in the prototype, which is the same thing
# said in pixels: the right edge stays over the stack and the room for the acolytes is taken from
# the board's empty margin. Growing it symmetrically is what the arithmetic below does, and it
# lands on the same two edges, because one gap each side is what the margin had to give.
ALMS_X = BUILDING_LEFT_X - GAP                   # 44
ALMS_W = SITE_W + GAP_WIDE                       # 160, the column's width and a gap each side
ALMS_Y = ART_Y_LIFTED                            # 55, level with the drawn card row
ALMS_H = ART_H                                   # 247, so its foot is the card row's foot
# AN ACOLYTE ON THE TABLE IS SMALLER THAN ONE ON THE WHEEL, which was asked for in those words:
# "these can/must be somewhat smaller compared to the acolytes on the board". 46 against the
# wheel's own figures, which measure about 62. It is published here rather than typed in the page
# because the four spaces are sized to hold it -- see check(), which asserts the figure fits the
# space it is given.
#
# AND THE COMPARISON WITH THE WHEEL CANNOT BE MADE HERE. The wheel's figure height is PLATE_H,
# which the page MEASURES at render time across the duty cells -- three sliders move it -- so
# "smaller than one on the wheel" is a runtime fact and not an arithmetic one. There is nothing
# static to assert it against, which is worth saying so nobody adds a constant to assert it with.
ALMS_FIG_H = 46
# THE TRACK'S RHYTHM AND THE SPACES BESIDE IT. Seven rows of 24 with 2 between them, and the
# "1st" cap joining the same rhythm, so eight units tile as four acolyte boxes of two units
# each: (24 + 2) * 2 = 52. Boxes of 50 were tried first and every box edge landed halfway down
# a row, because the gaps had not been counted.
ALMS_ROW_H = 24
ALMS_ROW_GAP = 2
ALMS_SPACE_H = (ALMS_ROW_H + ALMS_ROW_GAP) * 2   # 52
# THE ROOM A ROW KEEPS FOR DISCS, AND HOW BIG ONE MAY BE IN IT.
#
# FOUR SEATS CAN SHARE A ROW, so the box is sized for four and keeps that width whatever the table
# turns out to be -- a row that narrowed with the table would move the arrow at its end from game
# to game. The page divides this between the seats actually at the table, which is why a disc is
# not a constant here: at four it is 12 and the box is full to the pixel, at two it is as tall as
# the row allows and the width is spare.
#
# AND THE ROW'S HEIGHT IS THE CEILING, LESS A MARGIN. A disc as tall as its row touches the row's
# border on both edges and reads as a bar; two pixels is what was asked for -- "only a very small
# margin" -- and it is a margin rather than a proportion so it does not grow with the disc.
ALMS_DISCS_W = 51
ALMS_DISC_GAP = 1
ALMS_DISC_MARGIN = 2
ALMS = {"x": ALMS_X, "y": ALMS_Y, "width": ALMS_W, "height": ALMS_H,
        "figH": ALMS_FIG_H, "rowH": ALMS_ROW_H, "rowGap": ALMS_ROW_GAP,
        "spaceH": ALMS_SPACE_H, "discsW": ALMS_DISCS_W, "discGap": ALMS_DISC_GAP,
        "discMargin": ALMS_DISC_MARGIN}

def building_grid_height() -> int:
    """The box the sites are centred in, which is the canvas below the grid less the round."""
    return CANVAS_H - BUILDING_GRID_Y - BUILDING_ROUND_DROP


def building_site_y(count: int) -> int:
    """The top of the FIRST building site, for a recording holding `count` buildings.

    THE ONE NUMBER ANYTHING STANDING BESIDE THE STACK NEEDS, and the one that could not be read
    without a browser until now. The grid is `align-content: center` over rows of SITE_H with
    BUILDING_ROW_GAP between them, inside a box of building_grid_height() -- so the first row
    starts half the slack below the grid's own top. A panel aligned to the stack has to agree
    with that to the pixel, and asking the page for it means asking after layout, asynchronously,
    which is a measurement and not a relationship.

    A FUNCTION AND NOT A CONSTANT, because the row count is the recording's. Twelve buildings
    make six rows a side and six make three; the two recordings on disk hold exactly those.

    Falsifying it is easy and that is the point: the rendered first site is at 341 for twelve
    buildings on today's board, and tests/layout_lab/test_board_v2_geometry_anchors.py holds
    this to the same arithmetic the template performs.
    """
    if count < 1:
        raise ValueError("a grid of %d buildings has no first site" % count)
    per_side = -(-count // 2)                                # ceil, as drawBuildings does
    content = per_side * SITE_H + (per_side - 1) * BUILDING_ROW_GAP
    slack = building_grid_height() - content
    return BUILDING_GRID_Y + slack // 2


# ---- THE COLUMN BESIDE THE BOARD, WHICH THIS FILE CAN ONLY HALF DESCRIBE ----------------------
#
# The seat table and the player board stand in the canvas's free column -- the room to the LEFT
# of the 1400-wide module -- and how wide that column is depends on which canvas the board was
# dropped into, which is a build input this file never sees. The page works it out the only way
# it can be known, by subtracting the module from the stage -- see freeColumnWidth().
#
# SO WHAT IS PUBLISHED HERE IS THE HALF THAT IS A RELATIONSHIP: the inset from the column's own
# edges, which is the board's gap, and the line the first thing under the panel starts on.
#
# AND NO x OR width, DELIBERATELY. A rect here would be a box this file does not own and cannot
# check -- and test_every_rect_geometry_publishes_is_on_the_page would send the canvas check
# looking for it.
COLUMN_INSET = GAP

# THE ROUND END'S PANEL, AT THE HEAD OF THE FREE COLUMN.
#
# ITS TOP IS THE ALMS TABLE'S AND ITS FOOT NO LONGER IS. The two used to read as one band across
# the top of the board, 247 tall, and the panel's type was cut to fit that: four sizes of its
# own, none of them the board's, and a row of answers fifteen pixels high on the screen it was
# reported from. The panel now sets its words at the two sizes the building stacks use and its
# answers at a size a finger can find, and it is as tall as the fullest round end then needs.
#
# WHAT 306 HOLDS, so the next change can redo the sum rather than guess. Ten and ten of
# padding, a 27 header and 12 under it leave the record 247. Its deeper column is the right-hand
# one at a full table with a Confession Box resolved: the Merchant's heading and two lines (68),
# a gap (14), then Start Player's heading, two lines, the seat line, and one row of answers
# (136) -- 218, with a line to spare. The left column is three headings and four lines at a
# season end, 182.
#
# AND THE LINE TO SPARE IS NOT SLACK. tests/test_the_round_panel_never_clips_a_press.py swells
# every line box in the record by a quarter, as a stand-in for another machine's fonts, and the
# deepest record has to fit swollen; 303 is the least that does. The same sum is held without a
# browser by test_the_fullest_record_fits_the_panel_by_arithmetic, which is the one CI can run.
#
# AND NO x OR width, FOR THE REASON THE COLUMN STATES NONE. The free column is a build input, so
# this file cannot know where it begins or how wide it is; the page insets the panel by
# COLUMN_INSET on both sides, exactly as it already insets the table and the player board.
PANEL_Y = ALMS_Y                                 # 55, level with the drawn card row
PANEL_H = 306
PANEL = {"y": PANEL_Y, "height": PANEL_H}

# AND THE TWO BLOCKS BELOW IT HANG FROM THE PANEL, NOT FROM THE BOARD.
#
# THE PLAYER BOARD FIRST AND THE SEAT TABLE UNDER IT, which is the other way round from how
# they stood. The board is what a player reads all turn and the table is what they glance at,
# so the board has the place nearer the eye. It also stopped moving: it used to hang from the
# table's foot and dropped as seats were added, and it now starts on one line at every table.
#
# THE TABLE IS THE ONE THAT HANGS NOW, from the board's foot, and grows DOWNWARD into a column
# that has room for it -- at four seats it ends near 915 of 1200. So the file states where the
# stack starts and how much air goes between the two; the page measures the board's height, as
# it already measures the column's width.
COLUMN_STACK_Y = PANEL_Y + PANEL_H + GAP         # 377, one gap under the panel
COLUMN_STACK_GAP = GAP                           # and the same gap again under the player board

# HOW MANY FIGURES EACH POOL'S BOX IS DRAWN TO HOLD, WHICH IS NOT A CEILING. Nothing in the
# engine caps the village or the abbey -- Workforce refuses a negative count and nothing else,
# and the recording publishes null for both. These are how wide the two boxes are, and anything
# past them is carried by the wheel's own overflow chip rather than being dropped or crammed in.
#
# EIGHT AND FIVE FOR DIFFERENT REASONS. A game opens with eight serfs in the village and nothing
# ever adds to it, so eight is the most it will ever hold and the box is exact. The abbey's three
# grow as serfs are ordained and there is no number that is right, so five is a drawing decision
# and the chip is what makes it safe -- which is the whole reason the chip is here.
POOL_FIGURES = {"village": 8, "abbey": 5}
COLUMN = {"inset": COLUMN_INSET, "stackY": COLUMN_STACK_Y,
          "stackGap": COLUMN_STACK_GAP,
          "poolFigures": dict(POOL_FIGURES)}
BUILDINGS_MAX_ROWS = (BUILDINGS_ROOM + BUILDINGS_ROW_GAP) // (BUILDINGS_ROW_H + BUILDINGS_ROW_GAP)

# ---- the acolyte -----------------------------------------------------------------------------
# ITS SIZE IS DECIDED HERE, ABOVE THE CITY, BECAUSE THE CITY IS MEASURED FROM IT. A pawn in the
# City box and a pawn on the duty wheel are the same figure in two places, so there is one size
# and the City takes it rather than keeping a second one of its own.
ACOLYTE_H = 120
ACOLYTE_ASPECT = 0.42
ACOLYTE_W = round(ACOLYTE_H * ACOLYTE_ASPECT)                # 50

# The City sits on the wheel's baseline; the two standing options stack above it, GAP_WIDE apart,
# because they are a different kind of thing from the move being made this turn.
#
# CITY_H is derived from the figures and the label, so it is set below, once both are known.
# STANDING_H, STANDING_SIZE and STANDING_PAD_X are gone. Show Map and Hire Building were text
# buttons 48 tall in this column; they are marks now, in the controls column at the end of the
# action row, and a mark has SEAL and nothing else to say about its size.

# ---- the figures in the City ---------------------------------------------------------------------
# PLACEHOLDER NUMBERS, LIKE THE ACOLYTES BELOW, and in here for the same reason. Four pawns in a
# 2 x 2 grid is not how this box will end up working: the wheel's centre will stop holding
# acolytes, the City will show them instead, and where a figure stands will become a function of
# how many are standing there. These are today's numbers, they are expected to go, and they are
# written here rather than in the page so that when they go there is one place to change.
#
# WHAT THEY REPLACE WAS MEASURABLY WRONG, which is why this moved now rather than later. The grid
# was `(width - 24) / 2` with 8px margins typed into the template, and 132 is the OUTER width of a
# bordered box -- so the panel drew with a 9px margin on the left and 7px on the right, a two-pixel
# lean nothing was watching. Vertically it was four unrelated figures: 12 above the label, 9 under
# it, 10 between the rows and 23 at the foot, not one of them the board's own INSET or GAP. The
# City's label was 12px set 12 from the top while the Tithe's was 12px set 6 from the bottom: two
# panels of the same kind, side by side, disagreeing about their own margins.
#
# THE TITHE HAS SINCE LEFT. Its title moved to the top of its box to stand in the action captions'
# row and took their 14 with it, so this is no longer "the same label on the same kind of box" and
# no longer written as one: it is a panel label on a panel, and it keeps the 12 the two once shared.
CITY_LABEL_SIZE = 12
CITY_LABEL_H = round(CITY_LABEL_SIZE * LABEL_LH)

# AND THE BOX FITS ITS FIGURES, rather than being a typed 300 they were cut down to meet. Reading
# down: the border, the label at its inset, the two rows with one inset between them, one at the
# foot. It is DERIVED and not typed, so a figure that changes size takes the box with it.
CITY_H = (2 * BORDER + INSET + CITY_LABEL_H + INSET
          + 2 * ACOLYTE_H + INSET + INSET)
CITY_COLS, CITY_ROWS = 2, 2
CITY_INNER_W, CITY_INNER_H = inner(SIDE_W, CITY_H)       # 130 x 298
# ONE INSET HERE TOO -- between the figures, around them, and under the label. There is nothing
# about this box that wants a second spacing in it, and the four it had were how it went wrong.
# THE FIGURE IS THE ACOLYTE, AT THE ACOLYTE'S SIZE. It used to be whatever was left after the box
# was divided up -- 67 x 130, an aspect of 0.515 against the pawn's own 0.417, so the same drawing
# that stands on the wheel at 50 x 120 was stretched 23% wider in the City. One figure in two
# places was two different shapes, and it is the box that should give, not the pawn.
CITY_FIG_W, CITY_FIG_H = ACOLYTE_W, ACOLYTE_H
CITY_FIG_TOP = INSET + CITY_LABEL_H + INSET      # under the label, at the one inset
# CENTRED, NOT INSET. Figures of a fixed size no longer fill the box's width, so the grid sits in
# the middle of what it has; an INSET on the left with all the slack on the right would lean.
CITY_GRID_X = (CITY_INNER_W - (CITY_COLS * CITY_FIG_W + (CITY_COLS - 1) * INSET)) // 2


def city_figures() -> list:
    """Where the four pawns stand INSIDE the City panel, in player order.

    Inside its border, like everything else placed in a bordered box on this board -- which is the
    bug this replaced. Derived, so the row that was 23 from the foot and 9 from the label is now
    the same distance from both, and the two columns are the same distance from their own edges.
    """
    out = []
    for i in range(CITY_COLS * CITY_ROWS):
        col, row = i % CITY_COLS, i // CITY_COLS
        out.append({"x": CITY_GRID_X + col * (CITY_FIG_W + INSET),
                    "y": CITY_FIG_TOP + row * (CITY_FIG_H + INSET),
                    "width": CITY_FIG_W, "height": CITY_FIG_H})
    return out

# ---- the wheel ----------------------------------------------------------------------------------
# THE WHEEL'S ROOM IS EVERYTHING LEFT OF THE RIGHT-HAND COLUMN, not the width of the cards. It
# was the cards' width, which was the same thing while they reached the column; at three tiles
# each they stop well short of it, and a wheel centred under them was pushed 12px past the board's
# own margin -- outside the canvas's left inset, which check() caught.
PLAY_W = SIDE_X - GAP - X0                       # 1174


def _viewbox_ratio(text: str) -> float:
    """The asset's own height/width, from its viewBox.

    NOT its width/height attributes and not what a browser reports: a drawing exported for a
    board is typically responsive, and a browser asked for one of those answers 300 x 150 -- a
    ratio of 0.5, close enough to a real foreshortening to look right while being wrong.
    """
    m = re.search(r'\bviewBox\s*=\s*"\s*([-\d.eE]+)\s+([-\d.eE]+)\s+([-\d.eE]+)\s+([-\d.eE]+)\s*"',
                  text)
    if not m:
        raise SystemExit("the wheel asset has no viewBox, so its shape is not knowable")
    w, h = float(m.group(3)), float(m.group(4))
    if not (w > 0 and h > 0):
        raise SystemExit("the wheel asset's viewBox is %s x %s" % (w, h))
    return h / w


WHEEL_RATIO = _viewbox_ratio(WHEEL_ASSET.read_text(encoding="utf-8")) if WHEEL_ASSET.is_file() \
    else 529.9 / 1000.0

# THE WHEEL IS WIDTH-BOUND NOW, AND THAT IS A CHANGE OF WHICH CONSTRAINT BINDS. It used to take
# whatever vertical space the board had left -- height first, width from the asset's ratio -- and
# it came out 1027 in a column 1174 wide, 147 short of filling it. Taking a whole row out of the
# stack handed it another 121 of height, which it cannot use: at 665 tall it would be 1255 wide
# against a column of 1174, and check()'s play-column guard would refuse it.
#
# SO THE COLUMN SETS THE SIZE AND THE FOOT SETS THE POSITION. The wheel fills its column exactly,
# takes its height from the asset's own ratio, and stands one GAP off the canvas's foot like
# everything else on this board.
WHEEL_W = PLAY_W                                 # 1174, the column, filled
WHEEL_H = round(WHEEL_W * WHEEL_RATIO)           # 622
WHEEL_X = X0 + (PLAY_W - WHEEL_W) // 2           # 28, which is X0 now that it fills the column
WHEEL_Y = CANVAS_H - GAP - WHEEL_H               # 562

# WHAT YOU ARE HOLDING, IN THE COLUMN v2 LEFT EMPTY. The side column is where the City panel
# stood while the City was a panel. The City is the middle of the wheel now and nothing has been
# drawn in that column since, which makes it the right home for a hand: beside the board rather
# than on it, which is what "in hand" means.
#
# A COLUMN AND NOT A RECTANGLE, because only two of its four numbers belong here. How far down
# the page the hand sits, and how deep it is, are the CITY's -- the held figures stand on the
# same line the City's do, so the two read as one row of people in two states. The City's box is
# worked out at draw time against four sliders, so the page takes those two numbers from it and
# this says only where the column is and how wide.
#
# AND THE DEPTH COMES FREE WITH THEM. A hand holds what was lifted off one tile and the City
# holds more than any other rectangle; being the City's own height means the hand tags its
# overflow at exactly the moment the City would, with no number written down twice to drift.
# THE HAND HAS LEFT THIS COLUMN, AND THE COLUMN IS WHY.
#
# It was put here when the side column held nothing -- the City panel had moved into the middle
# of the wheel and the space was free. The building stack moved into the SAME column afterwards
# (BUILDINGS_COL_X is SIDE_X and BUILDINGS_COL_W is SIDE_W), and two things were drawing in one
# place: measured on a twelve-card market with four in hand, the figures covered Indulgences by
# 50 and Library by 34, with "in hand" printed across a card's name.
#
# THE HELD FIGURES STAND IN THE BUILDING FRAME NOW, which is 324 wide against this column's 154
# and is free exactly when the hand is full, because hiring is refused while you are holding
# people. Nothing is published here any more: a rectangle nobody draws into is a second home for
# the hand waiting to be found and used.

# AND THE SLACK FALLS ABOVE IT, between the cards and the wheel. The wheel can no longer absorb
# every pixel the layout frees, so what it cannot use lands here -- which is the one place on
# this part of the board where air reads as deliberate rather than as a mistake, since the cards
# and the wheel are different kinds of thing. gaps() leaves it out of the 16-or-32 rule for the
# same reason the Tithe-to-controls slack is left out, and check() holds it to GAP_WIDE or more.

CITY_Y = WHEEL_Y + WHEEL_H - CITY_H              # bottom-aligned with the wheel
# The two standing buttons that used to stack above the City have left for the controls column.
# The City keeps its place on the wheel's baseline and its derived height; the 160 px they held
# is empty for now, and is the room the City will need when the wheel's centre stops holding
# acolytes and this box starts showing them -- which is what the note above CITY_H already says.

CITY = {"x": SIDE_X, "y": CITY_Y, "width": SIDE_W, "height": CITY_H}

# ---- the acolytes on the wheel ------------------------------------------------------------------
# Re-implemented rather than imported, deliberately -- see the fork note in the generator. These
# are the lab's numbers as they stand today, and they are expected to diverge: the centre will
# stop holding acolytes, the City box will show them instead, and placement will become a
# function of how many figures occupy a space.
FIG_RX_FRAC, FIG_RY_FRAC = 0.385, 0.34

# NO COLOUR HERE. A seat's colour is the one its figures are drawn in, which is the population
# set's swatch -- see colourOf on the page. This table carried a second opinion for a while and it
# was wrong about the fourth seat: amber, where every acolyte of that seat is bone. Nothing noticed
# while nothing read it; four drawings then read it one at a time and all four were wrong.
PLAYERS = (
    {"id": "p1", "label": "Player 1"},
    {"id": "p2", "label": "Player 2"},
    {"id": "p3", "label": "Player 3"},
    {"id": "p4", "label": "Player 4"},
)
START_OCCUPANCY = {"clerical": 4, "allocation": 3, "build_roads": 2, "ordination": 1,
                   "give_alms": 4, "produce": 2, "taxation": 3, "construct": 1}
START_SEATS = {"clerical": ["p1", "p1", "p2", "p3"]}
START_CITY_COUNTS = {"p1": 7, "p2": 4, "p3": 2, "p4": 5}

DUTIES = (
    ("clerical",    "Clerical",    0),
    ("taxation",    "Taxation",    45),
    ("produce",     "Produce",     90),
    ("build_roads", "Build Roads", 135),
    ("construct",   "Construct",   180),
    ("give_alms",   "Give Alms",   225),
    ("ordination",  "Ordination",  270),
    ("allocation",  "Allocation",  315),
)
ACTIONS = ("actionA", "actionB")

# WHICH PATH IN THE DRAWING IS WHICH DUTY. The asset names its eight faces by compass point and
# the duties are placed by clock angle, so the mapping is arithmetic rather than a list to keep
# in step: 0 degrees is north and every 45 degrees clockwise is the next name.
COMPASS = ("north", "north_east", "east", "south_east",
           "south", "south_west", "west", "north_west")


def face_of(clock: int) -> str:
    """The id of the face a duty stands on, from its clock angle."""
    if clock % 45:
        raise SystemExit("a duty at %d degrees does not land on one of the eight faces" % clock)
    return COMPASS[(clock // 45) % 8]

# THE KEY IS NOT THE LABEL, and only one of them is anybody's business. The page compares
# S.phase against these keys in a dozen places and the recordings never mention them; the label
# is the only half a player reads. So "Ready / City" became "Beginning of Turn" -- which says
# WHEN rather than naming a place that is only one of the things you do there -- and the key
# stayed `ready`, because renaming it would touch every comparison and the constant below to buy
# a word nobody sees.
# AND WHAT CONFIRMING DOES IN EACH, which is the fourth thing a phase has to say now that a
# turn is walked rather than drifted through. A phase is a heading, a line saying what is being
# asked, and -- since the board stopped moving on by itself -- a sentence for the press that
# leaves it. Three tables for one idea is how two of them end up disagreeing, so they are one.
# A TURN IS TWO PHASES AND THREE FACTS, AND IT USED TO BE FOUR PHASES.
#
# THE FOUR WERE A STAND-IN FOR THE THREE. "Beginning of Turn" was never a phase a player sits
# in -- it is the turn before anybody has been picked up, which happens inside Sowing. "End of
# Turn" is not one either -- it is the turn after a duty action or a tithe has been chosen,
# which happens inside Action. Each was a whole screen, with its own confirm to press, standing
# for a moment that is really a fact about the turn so far.
#
# AND THE FACTS ARE WHAT THE WINDOWS WANTED ALL ALONG. Dormitory and Inquisition close on
# LIFTED, Kogge and Cloisters close on SOWN, everything else closes on CHOSEN and Library opens
# there. Three windows, three facts, one each -- which is why windowPassed never quite fitted the
# four phases it was written against and needed a list for each.
#
# THE ENGINE AGREES AND ALWAYS DID. It has no phases at all: `resolution_committed` is one flag,
# and turn_steps offers a start-of-turn relocation while it is false and an end-of-turn one once
# it is true. Two sides of one fact, drawn here as four rooms.
PHASES = (
    # SOWING OPENS THE TURN, and the things that used to belong to "Beginning of Turn" happen
    # here, before the first acolyte leaves a tile: a start-of-turn return, and hiring.
    #
    # AND ITS LINE NAMES BOTH HALVES, CONDITIONALLY. With nothing hireable it says only what is
    # left to do -- offering a hire that cannot be made is the board promising something it will
    # refuse, which is the bug the windows were written to stop.
    ("sow",    "Sowing",
     "Pick up Acolytes and Sow",
     ""),
    # AND ACTION CLOSES IT. There is no confirm out of Sowing: the last acolyte landing is what
    # crosses the board, because a press that can only mean "yes I have finished" at a moment the
    # board can already see is a press for nothing.
    ("action", "Action",
     "Select a Duty Action where your Acolytes stand, or take a Tithe",
     "Confirm \u2014 end the turn"),
)
LIVE_PHASE = "action"
# AND THE ONE THE HAND BELONGS TO, named here rather than typed into the page. The board asks
# "am I sowing" in several places, and copies of the string "sow" are copies to get wrong.
SOW_PHASE = "sow"

# AND THE TURN'S FOUR STEPS, NAMED FOR THE PANEL. The phases above are where the board's presses
# go; these are the moments the buildings go by, which a player has to know to tell why a card's
# bolt or hire mark has gone grey. The panel lists the four while a turn is played and marks the
# one the turn stands in -- see drawTurnSteps and turnStepNow on the page.
#
# EACH HIRE WINDOW BELONGS TO EXACTLY ONE STEP, WHICH IS WHY THERE ARE FOUR. Dormitory and
# Inquisition act at the beginning, and the Kogge and the Cloisters have to be hired there.
# While the Acolytes are being sown nothing can be hired at all. Once the last one is down,
# whatever boosts an action is hired before the action is selected. The Library acts at the
# end. There were three steps at first, with the sow and the selection as one, and that one
# step held both the stretch where no building can be hired and the stretch where most can.
#
# THE END BEGINS WHEN THE ACTION IS CONFIRMED, NOT WHEN IT IS PICKED. A Duty Action or a Tithe
# selected and not yet confirmed is still Action Selection; the end is the turn with its action
# taken and only its end left to confirm.
#
# EACH SENTENCE SAYS WHEN ITS STEP IS AND NOT WHAT MAY BE DONE IN IT. The status line already
# says what is being asked, and the line under a building's name already says when that
# building's moment is; a third account of either would be one more thing to disagree.
#
# THE KEYS ARE THE ORDER, AND check() HOLDS THEM. The page marks a step by its position.
TURN_STEPS = (
    ("beginning", "Beginning of turn", "Before the Acolytes are picked up"),
    ("sow", "Sow", "Pick up Acolytes and sow"),
    ("action_selection", "Action Selection", "Select a Duty Action or a Tithe"),
    ("end", "End of turn", "After the action is confirmed"),
)

# THE BOARD'S OWN STATUS WORDING, which is the phases above and the refusals below.
#
# NOT IN duty_text.json, AND THE LINE BETWEEN THE TWO IS WORTH STATING. That file holds what the
# game's things are CALLED -- a duty action's name and what it does, a control's name -- and it is
# read by both boards and by the icon lab, which label cards with it. These are the board's own
# chrome: sentences the status line says about the state it is in, which no card ever carries and
# nothing outside the status line reads. PHASES has held exactly that kind of string here since
# there were phases, so this sits beside it rather than starting a second home for one clause.
#
# AND EVERY ONE OF THEM IS SOMETHING THE BOARD SAYS ABOUT THE STATE IT IS IN, which is now the
# whole of the table. Three have gone with the hover: `noAcolytes` ("no Acolytes present") was a
# clause joined onto a duty's action labels, `titheResource` ("Tithe resource") was a label
# joined onto a resource's name, and the status line does not describe what the pointer is over
# any more. `noTithe` ("no Tithe to take") was read by nothing even before this change -- it
# belonged to the Take Tithe box's refusal and the box went a release ago.
#
# WHAT A DUTY ACTION DOES IS NOT CHROME AND IS NOT COMING BACK HERE. It lives in duty_text.json,
# where the cards and the icon lab read it, and it is going onto the duty action images. The one
# piece the hover carried that is neither an instruction nor a name -- WHY a tile cannot be
# pressed -- has no home on the board today, and belongs beside the tile rather than above it.
# WHY A DUTY ACTION IS GREY, WHICH THE ENGINE NAMES AND THIS WORDS.
#
# KEYED BY THE ENGINE'S OWN NAMES: pilgrim/rules/duties.py's DUTY_ACTION_REFUSALS and the two
# lists in pilgrim/rules/ordination.py. The board can see that no turn on offer takes an action;
# it cannot see which lack stopped it, and "nobody to relocate", "no building to give" and "no
# stone" are answers a player acts on differently. tests/ holds the two sets of names to one
# another, so a cause added to the engine without a sentence here is a failure there and not a
# player reading the safety net.
#
# ONE VOICE, RULED 30 DECEMBER 2026: the sentence names what is missing and stops. No action
# name in front of it -- it is said in answer to a press on that action's own grey picture --
# and no advice behind it: "take a Tithe" is not true on Taxation, which carries none, and
# naming a building that might help is a promise this line cannot check.
#
# TWO ARE THE TILE'S AND THE REST ARE THE SEAT'S. A seat outnumbered where it stands owes a
# silver to act there. The first sentence is for a seat with none; the second for a seat whose
# silver was going to be the action's own -- its alms, or a Bank's stand-in for a wheat -- and
# "no silver" would be untrue of a seat looking at one.
REFUSALS = {
    "outnumbered_no_silver": "Outnumbered here, and no silver to pay the cost",
    "outnumbered_leaves_too_little":
        "Outnumbered here, and not enough silver for the cost and the action",
    "nobody_to_relocate": "No Acolyte in your Abbey or on a Special Activity to relocate",
    "no_building_to_donate": "No building of your own to donate",
    "no_free_slot": "No free building slot on your board",
    "nothing_in_market": "No building in the market to construct",
    "not_enough_stone": "Not enough stone for any building in the market",
    "nothing_to_give": "No silver or wheat to give",
    "no_wheat": "No wheat to pay for it",
    "village_empty": "No serf in your Village to ordain",
    "abbey_empty": "No Acolyte in your Abbey to send on a Mission",
    # AND THE TWO FOR AN ORDINATION ALREADY UNDER WAY, where "no wheat" would be untrue of a
    # seat that has just paid one: what the steps already pressed have used up.
    "wheat_spent": "No wheat left for another step",
    "duty_value_spent": "No duty value left for another step",
}

LINES = {
    # "inHand" TITLED THE BUILDING FRAME ONCE, AND THE ONE BELOW IS NOT THAT LINE COME BACK. The
    # frame held the acolytes you had picked up; it went when the hand moved onto the status
    # line, and its title went with it because nothing read it. The `inHand` further down is the
    # caption beside the figures on that line.
    # THE SOW'S OPENING LINE, IN TWO FORMS. Hiring belongs to the start of a turn now that
    # "Beginning of Turn" is not a room of its own, so the line offers it -- but only when the
    # stack actually holds something this player may take. Offering a hire that will be refused
    # is the board promising what it cannot do, which is the whole fault the windows were
    # written against.
    # AND THE TWO THE CHIPS CANNOT NAME, which is a different kind of line from the rest of these.
    #
    # THE STRIP DESCRIBES A TURN -- sow, then act -- and the engine has two phases that are not
    # part of one. Naming the start player is the clearest: the engine says so where the phase is
    # declared, "a phase rather than a step inside a turn, because the player who answers is not
    # the player whose turn just ended and may not be either of them". So neither chip lights and
    # the line carries the question instead, which is the true thing to show -- no turn is
    # happening.
    #
    # WITHOUT THE NAME IN THEM, because which player is asked is a fact of the position and this
    # file has never known one. The page puts the chair in front of the phrase, the way the payee
    # line already does.
    "startPlayer": "choose who begins the round",
    "confession": "may spend two piety at the Confession Box",
    # AND THE ONE PRESS A SETUP SOW ENDS WITH, which is a sentence the sow phase has not
    # needed before. A turn's own sow crosses into Action when the last acolyte lands --
    # the board can see it is finished and a press that can only mean "yes, I have
    # finished" is a press for nothing. A SETUP sow ends somewhere the board cannot go on
    # its own: the engine has to be told, and the seat after this one is waiting on it.
    "setupSowConfirm": "Confirm the setup sow",
    # AND THE TURN THAT IS NOT YET ONE OF THE ENGINE'S. A whole turn arrives as a single
    # decision carrying the sow, the duty and whatever that duty needs besides -- so until
    # every one of those is answered, several of the engine's turns still match what has
    # been said and there is nothing to send. Without this the confirm simply sat dark and
    # the board gave no reason.
    "turnStillOpen": "Something in this turn is still to be chosen",
    # AND WHICH SOMETHING, BY NAME. The line above was the whole answer while the board could not
    # say which question was holding it up; since step 5c it names them, with the server's own
    # label for each, and says plainly where this board has no control for one yet.
    "turnStillOpenNaming": "Still to choose: %s",
    "turnStillOpenNotHere": "%s (not on this board yet)",
    # AND A HIRE NOBODY IS BEING ASKED ABOUT. Where every turn still on offer hires the same
    # building the hire has stopped being a question, and the live-question rule says so
    # plainly: nothing is asked and the answer is implied. The card has to say that, because
    # the alternative is a price printed beside a press that is not there -- the board asking
    # for a decision it has already made on the player's behalf. 155 groups in the corpus.
    # AND WHAT STANDS IN THAT LINE WHERE THE FEE WAS NOT THE MERCHANT'S RESOURCE. A fee the
    # Bank's silver paid names the Bank after it -- "1 silver to the supply (Bank)" -- and a hire
    # the Wagon Yard took for nothing says so, with the Wagon Yard's name. Both names are the
    # catalogue's and arrive in the %s.
    "feeBy": "%s (%s)",
    # AND WHAT THE LINE SAYS WHILE A FEE IS BEING ASKED ON THE COUNTERS. A hire with more than
    # one way to pay frames the stocks it may be paid from on the player's own board, and until
    # 30 December 2026 nothing said so: the line went on with the phase's instruction and the
    # card went on quoting the Merchant's price, over two counters that had quietly lit. The
    # sentence names the card, each price, and the gesture -- and says WHY silver is on offer
    # where it is the Bank's doing, because a counter lit for a resource the Merchant did not
    # name reads as a mistake otherwise. Ruled with the player, in these words:
    # "Infirmary: 1 wheat, or 1 silver with your Bank -- press one to pay".
    #
    # THREE PIECES AND NOT ONE SENTENCE, because the Merchant's wildcard asks the same question
    # with three prices and no Bank in it, and a seat can have both.
    "hirePayAsk": "%s: %s \u2014 press one to pay",
    "hirePayOr": "%s or %s",
    "hirePayWith": "%s, or %s with your %s",
    "feeFree": "no fee (%s)",
    # THE TWO LABELS AT A CARD'S FOOT. What follows each is drawn and not written: the hire's
    # resource as its own icon, once for each one owed, and the build as that many stones. Ruled
    # 2 January 2027, with the words "to the supply" dropped after a fee nobody at the table
    # receives -- a fee paid to a seat still names the seat.
    "hireCost": "Hire cost:",
    "buildCost": "Build cost:",
    # AND THE TWO CARDS WHOSE HIRE IS NOT AN ORDINARY ONE. The Wagon Yard is never hired -- see
    # NOT_HIRED_AT_ALL in pilgrim/rules/buildings.py -- so its foot says so where a price would
    # stand. The Confession Box is hired, at the price the Merchant names, but only in the round
    # end's own sequence, so its price says when.
    "cannotBeHired": "Cannot be hired",
    "hireAtRoundEnd": "%s (at end of round)",
    # AND WHERE TO PRESS, WHERE THAT IS THE ONLY WAY THE SEAT COULD HIRE IT. A card the seat cannot
    # pay for says its price and then says this: the free hire is taken with the Wagon Yard's own
    # bolt, and a grey mark beside a price reads as "no" where the answer is "press that first".
    "freeWithItsBolt": "%s · or press the %s’s bolt to hire for nothing",
    # AND WHAT AN ORDINATION HAS TAKEN SO FAR. The two boxes on that tile are STEPS of one
    # action, so the line has to say which have been pressed and how many more the turns still
    # on offer will take -- a bare count could not tell two ordains from an ordain and a
    # mission, which are different turns.
    "ordSteps": "%s",
    # AND WHAT IT ASKS BEFORE ANY OF THEM IS PRESSED, which the line had no words for at all: the
    # count read "(0/2)" with nothing in front of it, so the ordination was the one duty action
    # that named no verb. Every other one does -- step 1 chooses a resource, allocation moves an
    # Acolyte, alms spends up to two -- and the boxes' own names are what it chooses between, so
    # they are filled in from the duty rather than spelled a second time here.
    "ordChoose": "choose %s",
    # AND THE WORD BETWEEN THEM. The steps already pressed are joined with commas -- "Ordain,
    # Mission" -- and that is a list of what has been done; this is a choice between two things
    # and reads as one.
    "ordOr": "or",
    # AND WHAT A PRESS ON A CARD MEANS UNDER THE TWO BOXES THAT ASK FOR ONE. The mark is the
    # hire control's picture, because there is one gesture for "press this card"; what it does
    # is the box's, and the words are here so the tooltip and the line agree.
    "donateThis": "Donate this building",
    "buildThis": "Put this building up",
    # AND THE SENTENCE WHILE EITHER IS STILL OPEN, which names the question rather than counting
    # anything: there is one card to press and the count would always read (0/1) or (1/1).
    "nameABuilding": "choose a building",
    # AND WHAT IT COSTS ONCE ONE IS CHOSEN. The price is the engine's -- it is published per
    # building and the card prints the same number -- so this is a frame for it and not a rule.
    "namedBuildingCost": "%s (cost: %s)",
    "stoneOne": "1 stone",
    "stoneMany": "%s stones",
    # AND THE DONATION'S OWN, WHICH IS NOT A PRICE AT ALL. Giving a building away costs nothing
    # and is worth victory points at the end -- so a donation wearing the build's "cost: 1
    # stone" was wrong twice over, about what leaves the player and about what arrives. The
    # number is the catalogue's `donation_vp`, carried like the stone cost beside it.
    "donatedBuildingVp": "%s (for %s VP)",
    # AND WHY A PRESS NAMED NOTHING. The board lights what may be chosen, so this is the answer
    # to a press on something else; a press that quietly did nothing would read as one the board
    # had missed.
    "cannotBuild": "%s is not a building this turn can put up",
    "cannotDonate": "%s is not a building this turn can donate",
    # AND THE SENTENCE FOR A CLOSED DUTY ACTION THE ENGINE GAVE NO NAME TO. A SAFETY NET AND
    # NOT A LINE ANYBODY SHOULD READ: every cause the engine knows has a sentence of its own in
    # REFUSALS below, and tests/ walks every saved position to hold that no action there is
    # closed without one. It stays for the cause nobody has named yet, because the other two
    # things a board could do with one are to say nothing and to say something untrue. Ruled
    # 30 December 2026, after it was read from a game as "Allocation is not something this turn
    # can do" -- true, and of no use to the player it was said to.
    "ordainNotNow": "%s is not something this turn can do",
    # AND WHEN A DECISION WENT AND NOTHING CAME BACK. The board holds the door while one is
    # in flight; this is what it says when it stops waiting, so a game that would have
    # frozen in silence says what happened instead. See stillSending.
    "answerNeverCame": "That went to the server and nothing came back \u2014 try it again",
    "tellingStalled": "The round end stopped partway — here it is in full",
    "scoringToCome": "The game is over. Final scoring is not built yet.",
    # AND WHILE THE SERVER IS BEING REPLACED, because the gap is a second of nothing answering
    # and a board that said nothing through it would read as a board that had broken.
    "serverRestarting": "Restarting the server\u2026",
    "serverNeverCameBack": "The server did not come back \u2014 start it again from the terminal",
    # AND WHAT IT SAYS WHEN THERE IS NOTHING TO NAME. One sentence per question and not one for
    # both: a player with no buildings of their own and a player with nothing left worth putting
    # up are different facts about different piles, and a sentence written for the two would be
    # wrong about whichever it was not written for.
    "nothingToDonate": "you have no buildings to donate",
    # AND THE BUILD'S OWN, WHICH IT WENT WITHOUT FOR ONE RELEASE. Construct Building with nothing
    # it can put up left the line saying "reading the duty value" for the rest of the turn: the
    # reading is asked of a question that has no answers on offer, so none was ever coming and
    # the line waited for it anyway. Reported from a game.
    #
    # IT NAMES THE PILE AND NOT THE PURSE. Why nothing can go up -- none live, none affordable,
    # no slot left -- is the engine's weighing, and the board has only its answer: no turn on
    # offer names a building. So the sentence says that much and claims no reason for it.
    "nothingToBuild": "there is nothing you can put up",
    # AND WHAT THE BOARD SAYS WHEN IT PUTS A HIRE BACK DOWN. A hire is pressed before the action
    # is chosen as often as after it, and choosing the action can narrow every turn that hires
    # the building away -- at which point the board stops acting on the press, because a building
    # the turn cannot use must not be paid for. It used to do that in silence: the card went back
    # to its own colour, the price left the line, and nothing said why. %s is the building.
    # AND WHY A BUILDING'S CARD DID NOT OPEN, because the board does not swallow a press. The
    # card stands in the round panel now, and twice a round that panel is telling a round end --
    # a sequence in progress, which a card would have to interrupt and resume. A press that
    # quietly did nothing would read as a press the board had missed.
    #
    # THE OPENING IS NOT ONE OF THOSE and has no line here. Its panel says who begins and how far
    # the sows have got; nothing is in flight, so a card covers it and gives it straight back --
    # which matters, because the opening is exactly when a player wants to read the buildings.
    "cardDuringRoundEnd": "%s opens once this round end is answered",
    # AND THE SAME FOR A CARD'S OWN ABILITY, pressed and then left behind by the turn.
    "abilityPutDown": "%s is not used: no hire it could take for nothing is still open",
    # AND A HIRE WHOSE FEE WAS ASKED AND NOT ANSWERED before the card's moment went. Nothing was
    # taken; the mark asks again when it can be pressed again.
    "pricePutDown": "%s is not hired: its fee was not answered while it could be hired",
    # AND A SOW THE BOARD COULD NOT KEEP ACROSS A COMMITTED STEP, because the position that came
    # back no longer offers the walk. Said rather than left as acolytes that went home unasked.
    "sowPutBack": "The sow was put back: this position no longer offers it",
    "roadsLaid": "roads laid",
    # AND WHAT A PRESS ON A CARD'S OWN ABILITY MEANS. One wording for the three that are a yes and
    # nothing more, and for the Bank's silver, because the press is the same gesture; which card
    # it is on is what says what it does.
    "useThis": "Use this building this turn",
    # AND A TRADE, SAID ON THE LINE WHILE IT IS ASKED ON THE COUNTERS. The four buildings that
    # trade had a row of buttons on their card -- "Use this building now", a word for each
    # direction, an amount pressed up and "Commit" -- which was the last place on the board a
    # payment was not answered on the player's own stocks. Ruled 30 December 2026: the hire mark
    # or the bolt opens the trade, the counters answer it, and Confirm sends it.
    #
    # NO WORD FOR A DIRECTION ANY MORE. The engine names one `buy_wheat` and says what it hands
    # over and brings in; the line says those, so "1 wheat for 1 silver" needs nothing here but
    # its frame. See `conversion_step_trade`.
    #
    # WHERE THE TRADE GOES EITHER WAY AND NOTHING IS PRESSED YET: the rate, and the gesture.
    "tradeEither": "%s: %s for %s, either way \u2014 press the one you want more of",
    # AND WHERE ONLY ONE WAY IS OPEN -- no silver to buy with, or nothing to sell -- the one
    # counter that takes the press is named.
    "tradeOneWay": "%s: %s for %s \u2014 press %s, once for each",
    # AND ONCE SOMETHING IS PRESSED, THE TRADE AS IT STANDS and the control that sends it.
    "tradeMade": "%s: %s for %s \u2014 Confirm",
    # AND THE BREWERY'S, WHICH ASKS NOTHING UNLESS A BANK IS IN HAND: one wheat for two silver is
    # the whole of it, and it goes at the press. With a Bank the wheat may be a silver instead,
    # and that is asked the way a fee is -- the same two pieces, `hirePayOr` and `hirePayWith`,
    # with what the sale pays after them. Agreed with the player:
    # "Brewery: 1 wheat, or 1 silver with your Bank, for 2 silver -- press one".
    "tradePressOne": "%s: %s, for %s \u2014 press one",
    # AND WHAT THE CARD OF A TRADING BUILDING SAYS ONCE ITS HIRE IS PAID AND ITS TRADE NOT YET
    # MADE, in the place it quoted the fee. An owner's says "Yours -- free to use".
    "tradeHired": "Hired for this turn \u2014 free to use",
    # AND WHAT IT SAYS ONCE THE SOW HAS SHUT IT. A Dormitory or an Inquisition hired and then
    # left alone while the acolytes went up: the fee is paid, the bolt is grey, and "free to
    # use" over a grey bolt is the card contradicting itself. Ruled 1 January 2027.
    "hiredNotUsed": "Hired for this turn \u2014 not used",
    # WHAT THE BANK'S HOLDER READS ON ITS CARD, in the place every other card of theirs says
    # "free to use". The corner is empty -- the Bank is paid with on the player's own counters --
    # so the card says where.
    "paidOnCounters": "Yours \u2014 press silver on your board to pay with it",
    # AND WHAT A TURN STILL OWES, at the end of its line: how many, and of what. It is what a
    # dark confirm is waiting for where a seat is short of the stock a turn names and holds a
    # Bank, and it stands where the cost will stand once it is paid.
    "bankShort": "\u00b7 %s %s short: press silver to pay it with the Bank",
    # AND THE BOX THE ENGINE HAS NO ACTION FOR. Build Roads carries a null engineAction on
    # both of its boxes because the map is not implemented, so a turn resolving it cannot
    # be matched to anything the engine offered. Saying so beats a confirm that stays dark
    # with the same sentence a half-answered turn gets.
    "turnActionUnbuilt": "This duty action is not wired to the engine yet",
    # AND TAXATION'S TWO QUESTIONS, WHICH ARE THE FIRST A DUTY ACTION HAS ASKED OF ITS OWN.
    # Step I is always a free choice of all three resources, measured across every position
    # in the corpus: 51 groups of Taxation offers and all 51 name all three. Step II takes
    # the duty value again, but only from the resources other tiles are paying -- so it is a
    # question some of the time and silence the rest of it.
    # AND EACH STEP NAMES ITSELF, because there are two of them and they are answered in
    # different places -- the first in Taxation's own frame, the second on the tiles paying
    # for it. A line that said only "choose" left the player to work out which was which.
    "taxStep1": "step 1: Choose any resource",
    # AND THE NUMBER STEP II IS ASKING FOR, WHICH IS NOT ALWAYS THE DUTY VALUE. A duty value
    # of two with no other majority pays no bonus at all: 38 of the 51 groups ask for
    # nothing in step II, and 17 of those 38 have a duty value of two. So the count comes
    # from what the engine is offering and never from the duty value, which the line beside
    # it is still right to name.
    # AND THE COUNT IS APPENDED RATHER THAN SUBSTITUTED, because it is two numbers and one
    # of them is reached: (0/2), (1/2), (2/2), where the last is what says the question is
    # answered.
    "taxStep2": "step 2: Choose eligible resources",
    # AND THE DUTY VALUE ITSELF, which no offer carries: it is a comparison of acolytes made
    # after the sow, so the board reads it from the server for the turn it has narrowed to.
    "dutyValue": "DV %s",
    # AND WHAT RAISED IT, WHERE SOMETHING DID. Four of the game's resolutions raise their own
    # duty value: the Infirmary buys allocation a move and ordination a step, the Road Engineer
    # pays for more road, the Alms House lets a seat give more away. The raised number is the one
    # the branch enforces, so it is the one the count beneath the line has to be read against --
    # 411 allocation offers in the corpus take more moves than their unraised duty value, and a
    # line printing the unraised one reads "(2/1)".
    # BOTH NUMBERS ARE SHOWN AND NEVER THE TOTAL ALONE, because "DV 3" over a tile drawn with a 2
    # on it reads as a board that cannot add up, while "DV 2 + 1" is arithmetic the player can
    # check against the tile in front of them.
    # AND THE SOURCE IS NAMED, because a seat may hold three buildings that could each plausibly
    # be the one, and a bonus a player cannot account for reads as a bug.
    # AND IT IS THE WHOLE ARITHMETIC AND NOT A TAIL TO BE GLUED ON. "2 + 1 (Infirmary)" goes in
    # the number's own slot, so the spacing and the brackets are spelled here with every other
    # sentence this board says, rather than half here and half as a space in the page.
    "dutyValueBonus": "%s + %s (%s)",
    # AND WITHOUT THE NAME WHERE THIS BOARD HAS NO WORDING FOR WHAT RAISED IT. A served game can
    # raise a duty value from something added after this page was built. The number is still true
    # and is still printed; it is the parenthesis that goes.
    "dutyValueBonusUnnamed": "%s + %s",
    # AND THE MOMENT BEFORE THAT READING ARRIVES. One fetch, at a human-speed moment, but a
    # line that said nothing would leave the board looking as though the press had missed.
    "dutyValueReading": "reading the duty value",
    # AND WHAT THE TURN PAYS, WHICH IS NOT THE SAME NUMBER AS WHAT THE TILE IS WORTH.
    #
    # FOUR OF THE SIXTEEN DUTY ENHANCEMENTS RAISE A DUTY VALUE AND TWELVE CHANGE A PAYOUT, and
    # this board printed the four and said nothing about the twelve. A seat with Fields and a
    # Well took Produce Wheat under "Produce Wheat (DV 2)" and received four wheat: the number on
    # screen was not the number the player was owed.
    # A RAISE AND A YIELD ARE DIFFERENT SENTENCES. A raise changes how many things you may do, so
    # it goes inside the DV as "2 + 1 (Infirmary)"; a yield changes what the one action pays, so
    # the DV is left alone and the amount is stated after it.
    # AND PRODUCE STATES AN OUTCOME RATHER THAN ASKING A QUESTION, which is why it is the first
    # of the twelve to get a line: the seat always takes the maximum, so there is nothing here to
    # answer and the line never gates the confirm.
    "payoutPays": "%s %s",
    # AND EACH SOURCE IS NAMED WITH ITS OWN AMOUNT, because "+2" over a seat holding a Fields and
    # a hired Well is arithmetic the player cannot check: the two are different claims on the
    # same wheat, one that came with the board and one that was paid for this turn.
    "payoutExtra": "+%s %s",
    # AND WITHOUT THE NAME WHERE THIS BOARD HAS NO WORDING FOR THE SOURCE, which is
    # `dutyValueBonusUnnamed`'s rule: a served game can pay a bonus from something added after
    # this page was built, and the amount is still true.
    "payoutExtraUnnamed": "+%s",
    # AND NOUGHT IS SAID IN WORDS RATHER THAN AS A FIGURE. "0 piety" is a sum; "no piety" is what
    # a player would say about a turn that paid them nothing, and the Piety track's top is where
    # that happens.
    "payoutNone": "no %s",
    # AND WHERE THE TRACK WOULD NOT TAKE THE WHOLE MOVE, THE FIGURE IS WHAT THE MARKER DID.
    #
    # PIETY IS A POSITION AND NOT A STOCK. The track stops at twelve, so a seat standing on eleven
    # with a Chapel and a Vestry is owed two and one and one, and moves one. "4 piety (+1 Chapel,
    # +1 Vestry)" there would be a new wrong number in place of the old silence -- and the whole
    # of this line's reason for existing is that the figure is the one the confirm will pay.
    # AND THE SOURCES ARE NOT LISTED WHEN THE TRACK HAS SWALLOWED THEM, because when several are
    # absorbed together there is no honest way to say which one bought nothing. The ceiling is
    # named instead, which is the fact the player can act on: the marker is at the top.
    "payoutCapped": "%s, the track is full",
    # AND WHAT THE TURN COSTS, WHICH ON ONE BUILDING IS NOT THE PAYMENT THE PLAYER CHOSE.
    #
    # TWO OF THE TWELVE BELONG TO NEITHER SENTENCE ABOVE, and both are the Mill's. A duty-value
    # raise changes how many things you may do and a yield changes what the action pays; the Mill
    # waives the SPENDING of up to two wheat on Give Alms and on ordination, so what it changed is
    # what the turn costs. A seat with a Mill ordains three times and spends one wheat.
    # AND THE PAYMENT IS ALREADY ON THE LINE, which is why this is a clause and not a sentence of
    # its own: "Ordain, Ordain, Mission (3/3)" says what the turn names, and what follows says
    # what naming it costs.
    # AND THE MARK THAT JOINS THE CLAUSE TO THE QUESTION IS PART OF IT. The line already carries
    # commas inside both halves -- "Ordain, Ordain, Mission" and "2 waived, Mill" -- so a comma
    # here would read as one more item in a list. A middle dot separates two statements, and it is
    # a mark this board makes, so it is spelled here with every other one.
    # AND THE WHOLE CLAUSE IS ONE PREFIX AND A LIST, which is what made the tile's own price
    # able to join it. Until December 2026 money was in two places: the head carried "DV 2, 1
    # silver" -- the tile's price, printed inside the parenthesis that says what the tile is
    # WORTH -- and the clause carried the action's own spending. A line could hold both at once
    # and read as two statements about money with a duty value between them. The head answers
    # what this tile is worth to you; this answers what taking it will take.
    "costPrefix": "\u00b7 costs %s",
    # ONE ITEM OF IT: an amount and what it is in. A spend the Mill has left standing is one of
    # these and so is the silver, which is the point of there being an item at all.
    "costItem": "%s %s",
    # AND THE SILVER IS AN ITEM WITH THE RESOURCE WRITTEN IN. `duty_value_and_silver_cost`
    # returns two numbers and names neither, so what the second one is IN is the board's to say
    # -- it was said inside "DV %s, 1 silver" until the price left the head. ONE FIGURE WHATEVER
    # SPENT IT: the tile's price and the Bank's share are summed, because what a player counts
    # is what leaves the stock.
    "costSilver": "%s silver",
    # AND WHAT SPENT IT, WHERE THE BANK DID: "1 silver (Bank)". The tile's price alone goes
    # unlabelled, as it always has -- a minority's silver is the one every seat expects -- and
    # the Bank's is named for `costWaived`'s reason: a spend a player cannot account for reads
    # as a bug.
    "costSilverBy": "%s (%s)",
    # AND BOTH AT ONCE: "2 silver (1 tile, 1 Bank)". The sum first and its two causes after,
    # rather than two items for the player to add.
    "costSilverSplit": "%s (%s tile, %s %s)",
    # AND WITHOUT THE NAME, for `costWaivedUnnamed`'s reason: a served game can substitute from
    # something added after this page was built. The tile's share is still said, and the sum
    # is still the sum.
    "costSilverSplitUnnamed": "%s (%s tile, %s more)",
    # AND NOUGHT IS SAID IN WORDS, for payoutNone's reason: "costs 0 wheat" is a sum, and a turn
    # the Mill pays for entirely is the ordinary case rather than the strange one -- two steps or
    # two wheat of alms cost nothing at all.
    "costItemNone": "no %s",
    # AND WHAT WAS WAIVED, WITH THE NAME OF WHAT WAIVED IT. The saving is the whole reason the
    # price is not the payment, and a saving a player cannot account for reads as a bug -- which
    # is `payoutExtra`'s reason, and `dutyValueBonus`'s before it.
    "costWaived": "%s waived, %s",
    # AND WITHOUT THE NAME WHERE THIS BOARD HAS NO WORDING FOR WHAT WAIVED IT, which is
    # `payoutExtraUnnamed`'s rule: a served game can waive a cost from something added after this
    # page was built, and the figures are still true.
    "costWaivedUnnamed": "%s waived",
    # ALLOCATION ASKS FOR AN ARRANGEMENT AND NOT FOR A LIST OF MOVES, so its line counts what
    # the arrangement COSTS and never how many times the player has pressed. The engine throws
    # the path away and keeps where the acolytes ended up -- `allocation_outcome` drops any slot
    # that ends level, so a move out and back cancels entirely -- which means a detour costs
    # nothing and the count says so by going back down. MEASURED over the scenario corpus: 1,709
    # allocation offers in 112 groups, and no two of them differ only in their moves, so the
    # arrangement names exactly one of the engine's turns once the rest of the turn is answered.
    # AND THE COUNT IS APPENDED, like step II's, because it is two numbers and one is reached.
    "allocMove": "move an Acolyte",
    # AND THE HAND IS A STATE THE LINE HAS TO NAME. One press lifts and the next puts down, so
    # between them an acolyte is in the air -- and nothing else on this board says so.
    "allocHolding": "put the Acolyte down",
    # AND WHAT THE FIGURES BESIDE THE LINE ARE CALLED, WHOEVER LIFTED THEM. This was allocation's
    # alone -- `allocInHand` -- because allocation holds exactly one and had only something to
    # name, while the sow counted: "N left", typed into the page. With a Cloisters in hand that
    # read "0 left" beside an instruction to put one more down. Ruled 30 December 2026: the
    # figures ARE the count, and a number beside them says it twice. So the sow, a card's lift
    # and allocation all say this, nothing on the line counts, and a hand with nobody in it is
    # not drawn.
    "inHand": "in hand",
    # AND WHAT GIVE ALMS ASKS, WHICH IS A CEILING AND NOT A COUNT TO REACH. Allocation and
    # taxation's step II both ask for an exact number of things; a payment may be any size the
    # seat can afford up to the tile's, and stopping short is an answer rather than a half-
    # answered question. So the line says "up to" and the confirm lights on the first press.
    #
    # AND THE NUMBER IS WHAT THE OFFERS WILL TAKE, not the duty value: measured over the corpus
    # they agree in 154 of 176 positions and the offers take less in 22, where the turn's own
    # hire spends the silver first.
    "almsSpend": "spend up to %s",
    # WHAT IS ON OFFER, IN THE PLAYER'S TWO WORDS FOR IT, AT BOTH ENDS OF THE TURN.
    #
    # USE AND HIRE, AND NEVER WHO HOLDS WHAT. Hiring is one act whatever the building and the
    # stacks answer "which"; using is a different act per card and the cards answer it by being
    # live rather than grey. Ownership is a price, and a price belongs on the card -- a line that
    # said it needed one sentence per combination, which is how this one came to name Library
    # three times over and never mention the Bank at all.
    "sowOpen": "Pick up Acolytes and Sow",
    "sowOpenUse": "Pick up Acolytes and Sow, or use a building",
    "sowOpenHire": "Pick up Acolytes and Sow, or hire a building",
    "sowOpenUseOrHire": "Pick up Acolytes and Sow, or use or hire a building",
    # AND THE END OF A TURN, IN THREE. The turn is over once a duty action or a tithe has been
    # chosen; what is left is the confirm, and whatever Library can still do for you.
    #
    # THREE AND NOT TWO, because "or hire Library" is wrong for a player who already owns it --
    # there is nothing to buy, and the board would be offering a purchase it would refuse. What
    # they get is the move itself.
    #
    # THE WAY OUT OF A CARD'S OPEN QUESTION, which is the only pressable word this board's
    # status bar ever carries. A sow declines on the confirm; a card has no confirm while
    # its question is open, and the mark that opened it is a corner the player has to find.
    "cancelOpenQuestion": "Cancel",
    # AND THE ONE ALMS ROW THAT IS THE PLAYER'S TO DECLINE, asked the moment their disc lands on
    # it. The rulebook's three threshold rewards are not forced; two are always worth taking, so
    # only the row that takes an Acolyte OUT of the Abbey is ever worth refusing -- and the engine
    # decides which row that is, from configs/alms.json, so the number is substituted rather than
    # written here.
    #
    # IT IS A YES OR NO AND NOT A PLACEMENT, which is why it is answered in the bar rather than on
    # the board. The Library and the Inquisition ask WHICH TILE and are answered by pressing the
    # destination; this has one source and one destination and the player chooses neither, so a
    # board press would have to be on the Abbey -- the place the Acolyte LEAVES -- and would
    # invert the gesture those two teach. The Confession Box already asks a yes or no from the
    # status bar, and this joins it.
    # AND WHAT THE ROWS NOBODY WAS ASKED ABOUT DID, said on the confirm because they happen
    # without a press. A serf leaves the Village and appears somewhere else; the player chose
    # none of it and has only the pieces moving to go on.
    #
    # ON THE CONFIRM'S OWN LINE AND NOT IN A TOAST, which is the Oblate's slot and the same
    # reason: it stands until the turn is ended, so it cannot be missed by looking away. One
    # clause per reward the rule can take by itself; the row the player answers needs none,
    # because they pressed it.
    "endTurnAlmsToAbbey": "a serf came from your Village to your Abbey",
    "endTurnAlmsToCity": "a serf came from your Village to the City",
    "almsRowAsk": "Alms row %s reached — move an Acolyte to the City?",
    "almsRowTake": "Move",
    "almsRowLeave": "Leave them",
    "endTurn": "Confirm End of Turn",
    "endTurnUse": "Confirm End of Turn, or use a building",
    "endTurnHire": "Confirm End of Turn, or hire a building",
    "endTurnUseOrHire": "Confirm End of Turn, or use or hire a building",
    # AND THERE USED TO BE A FOURTH SAYING THE WINDOW WAS SHUT: "nothing more to hire this turn".
    #
    # IT WAS WRITTEN FOR A REAL MEASUREMENT. The line under a building's name answers "when can I
    # have this?", and at the end of a turn the answer is "not this turn" for very nearly
    # everything -- 10 to 12 of the 12 sites on a dealt board would print it together. A word
    # every site prints is wallpaper, so the sites fell silent and the moment said it once here.
    #
    # IT WENT WITH "HIRE" STOPPING BEING THE WHOLE STORY. The end of a turn offers trades,
    # activations and the Library's move as well, so a sentence denying only hiring was denying
    # the wrong thing -- and the cards go grey either way, so the board stops explaining the
    # silence rather than saying something untrue about it. Ruled on in December 2026. If it
    # reads as a shrug in play, the sentence to bring back is "nothing more to do this turn".
    # AND WHEN A TURN HAS BEEN CONFIRMED AND THE ENGINE STILL OFFERS NOTHING, which is a real
    # answer and not a failure. The board used to confirm the turn and do nothing visible at all:
    # no phase change, no tiles, no sentence. "Correct and silent" is indistinguishable from
    # broken, and it was reported as broken.
    "endTurnNobody": "no Acolyte is in the City to send out",
    # THE REASON, WHEN THE OTHER CHOICE WOULD HAVE ASKED. Taking a Duty action sends the acting
    # Acolyte home and the Tithe leaves them standing, which is the whole rule Library turns on
    # -- so when the same tile would have asked after its action, say that rather than leaving
    # the player to find it out by trying.
    "endTurnTitheKept": "the Tithe leaves your Acolyte standing, so none came home",
    # AND WHEN THE TURN WAS SPENT BEFORE THE PLAYER SAW IT, which is the acolyte shortage. A seat
    # with nobody in the City or on a Duty cannot sow, so the rule spends its turn for it -- "they
    # must Oblate" names no decision, so nothing is pressed and the board opens at the END of the
    # turn rather than the start. A turn that is simply gone reads as a dropped turn, so the line
    # has to say both what happened and that it was the rule rather than a fault.
    #
    # THREE, BECAUSE THE RULE HAS THREE OUTCOMES. An acolyte in the Abbey moves to the City; an
    # empty Abbey takes a serf from the Village instead, which is why an empty Abbey costs two
    # turns; and a seat with neither has its turn spent on nothing at all.
    #
    # ORIGINS NAMED RATHER THAN IMPLIED, ruled on in December 2026. The shorter forms -- "sent an
    # Acolyte to the City" -- lose nothing strictly, since a serf can only come from the Village
    # and an Acolyte can only reach the City from the Abbey on this turn, but the player is being
    # told why a turn vanished and the movement is the whole explanation.
    "endTurnOblateMission": "the Oblate sent an Acolyte from your Abbey to the City",
    "endTurnOblateOrdain": "the Oblate moved a serf from your Village to your Abbey",
    "endTurnOblateNobody": "the Oblate found nobody in your Abbey or Village",
    # AND WHEN THE QUESTION IS BEING SHOWN RATHER THAN REACHED. Pressing the phase is how
    # somebody looks at what a phase does -- it is how Dormitory is looked at, because a return
    # is the recording's first node and is simply there when you load it. Library's question is
    # the LAST thing in a turn, so pressing the phase found nothing and the board sat blank.
    # Rather than explain that, the board shows one of the questions the recording holds and
    # says which turn it belongs to.
    "endTurnShown": "shown for",
    # WHAT THE LINE UNDER A BUILDING'S NAME SAYS, IN FOUR FORMS AND A SILENCE.
    #
    # ONE QUESTION: when can I have this? The slot used to answer only the first form -- the round
    # a building arrives in -- and said nothing once it had, so a building whose last moment had
    # passed looked exactly like one whose moment was still ahead.
    #
    # AND THE SILENCE IS THE FIFTH ANSWER, not a gap where one is missing. A hire that is open NOW
    # is said by the press being there, a building that is already yours needs no answer, a
    # donated one says so in red, and at the end of a turn the closed windows are said once on the
    # status line, which no longer says it at all. Four sentences, four reasons to say
    # nothing, and one of them now says nothing twice over.
    #
    # SHORT ENOUGH FOR A 128px SITE AT --word-size, which is measured rather than hoped: the slot
    # is one line hanging below the site and the grid gives back exactly `roundDrop` for it, so a
    # sentence that wraps puts the bottom row's second line on the canvas edge. Held by
    # test_every_sentence_the_line_can_say_fits_one_line_in_a_site.
    "siteWhenRound": "Round %s",
    "siteWhenAfterSow": "After the sow",
    "siteWhenEndOfTurn": "At end of turn",
    # AND ONE BUILDING'S MOMENT IS NOT A MOMENT OF ANYBODY'S TURN. The Confession Box is reached
    # in the round end's own sequence -- pilgrim/rules/round_end.py's CONFESSION_BOXES step, after
    # the last turn of the round -- so "at end of turn" answers a question nobody asks of it. See
    # SITE_WHEN_INSTEAD on the page.
    "siteWhenRoundEnd": "End of round",
    "siteWhenNotThisTurn": "Not this turn",
}


def tiles() -> dict:
    """Where each duty's tile opens, in wheel order, so the ribbon's order IS the wheel's.

    IT IS NO LONGER THE COLUMN. The tile used to BE the slice -- full width, full band height --
    so this was the pitch and nothing else. It is a 74 x 130 box now, centred in its column and
    hanging 39 below the top of the band, and the column it stands in is not drawn at all.
    """
    return {slug: {"x": tile_x(i), "y": TILE_Y, "width": TILE_W, "height": TILE_H}
            for i, (slug, _n, _d) in enumerate(DUTIES)}



def art_slots() -> dict:
    """The two picture boxes. The confirm under each is derived, not stored -- one less thing
    to drag out of register, and one less number for a saved file to disagree about."""
    return {"actionA": {"x": ROW_X, "y": ART_Y, "width": ART_W, "height": ART_H},
            "actionB": {"x": ROW_X + ART_W + ART_GAP, "y": ART_Y,
                        "width": ART_W, "height": ART_H}}


# AND WHICH BUILDINGS ARE PAID WITH ON THE PLAYER'S OWN COUNTERS, which is the Bank. Its holder's
# corner carries no mark -- silver is pressed where every other payment is -- and the page needs
# the list to leave that corner empty.
#
# SPELLED HERE AND HELD TO THE ENGINE BY A GUARD, which is this file's standing bargain: it runs
# as a script with nothing but the standard library on the path -- `test_the_hand_check_still_runs
# _as_a_script` holds it to that -- so it cannot import `pilgrim.rules.buildings` to read
# COUNTER_PAID_BUILDING_IDS. `test_the_buildings_paid_with_on_the_counters_are_the_engines_own`
# reads that tuple out of the engine and fails here if the two ever differ.
COUNTER_BUILDINGS: tuple[str, ...] = ("bank",)

# AND WHICH BUILDINGS TRADE, which is the four whose corner opens a question on the player's own
# counters rather than taking an effect whole. The page needs the list for the reason it needs
# the acts': a holder's Grain Store with nothing to trade still carries its bolt, grey, and no
# step is on offer to say so.
#
# SPELLED HERE AND HELD TO THE ENGINE BY A GUARD, as the list above is and for its reason.
# `test_the_buildings_that_trade_are_the_engines_own` reads TRADE_BUILDING_IDS and fails here
# if the two differ.
TRADE_BUILDINGS: tuple[str, ...] = ("brewery", "grain_store", "indulgences", "stone_yard")


def as_dict() -> dict:
    """Everything the page needs, as one JSON-able object.

    The template reads this and nothing else, so there is no number typed twice between here and
    the drawing. A value missing from here cannot be used there.
    """
    return {
        "canvas": {"width": CANVAS_W, "height": CANVAS_H},
        "gap": GAP, "gapWide": GAP_WIDE, "x0": X0, "workW": WORK_W,
        "status": dict(STATUS, size=STATUS_SIZE, line=STATUS_LINE),
        "road": dict(ROAD),
        "backdrop": dict(BACKDROP, ground=BACKDROP_GROUND),
        # NO nameSize, nameTop OR nameLh. The duty names are off the board, and a size published
        # for text nobody prints is the kind of leftover that gets read by something later and
        # believed. The TILE'S OWN HEIGHT is published now, which the band's height used to
        # answer for; so is the corner, so the stylesheet has no radius of its own to disagree.
        "ribbon": {"y": RIBBON_Y, "height": RIBBON_H, "tileW": TILE_W, "tileH": TILE_H,
                   "tileY": TILE_Y, "tileGap": TILE_GAP, "sliceW": SLICE_W,
                   "pitch": TILE_PITCH, "radius": TILE_RADIUS, "pad": TILE_PAD,
                   # THE FRACTION AS WELL AS THE PIXEL, because the icon lab draws tiles at
                   # sizes this board does not: a 9 copied onto a tile of 120 is the corner
                   # of a different box. The board uses the pixel, the lab the fraction.
                   "radiusFrac": TILE_RADIUS_FRAC,
                   "innerW": TILE_INNER_W, "innerH": TILE_INNER_H,
                   "seal": SEAL, "sealInset": SEAL_INSET,
                   # So an empty slot is honest about the size of the seal that will fill it.
                   "solidFraction": SOLID_FRACTION,
                   # The page does not work the diagonal out; it is handed both arrangements.
                   "sealSlots": {"1": seal_slots(1), "2": seal_slots(2)}},
        "tiles": tiles(),
        "art": {"y": ART_Y, "width": ART_W, "height": ART_H, "gap": ART_GAP,
                "ratio": ART_RATIO, "capSize": CAP_SIZE, "capPadX": CAP_PAD_X,
                "capPadY": CAP_PAD_Y, "capLh": CAP_LH, "capH": CAP_H},
        "slots": art_slots(),
        # THE BUILDINGS, published as one object so the stack and the frame cannot be laid out
        # from two different readings of the same edge. `colX`/`colW` are the stack's; the frame
        # is the rest of the rect. `maxRows` is the ceiling, not a count -- what the stack draws
        # is whatever the recording holds, and the generator refuses a recording with more.
        # NO `size` HERE. It was published beside the rects and read by nobody -- the rects each
        # carry their own width and height, which is what a drawing needs, so the extra key was a
        # second statement of the same number waiting to disagree with it. That is the fault this
        # tree already has an open note about elsewhere (`--frame`, set by the icon picker and read
        # by no rule), and it is cheaper to not start a second one.
        # THE NAMES AND THE PAD, AND NO RECTS. The per-mark boxes published here were v1's
        # placement; v2 works its own out from the row and the drawings it holds, and a
        # rect nobody reads is a number that goes quietly wrong.
        # ONE LIST NOW, NOT THREE. `columns` and `rows` described an arrangement of two columns
        # standing on shared lines; the marks are a single row under the City and the row IS the
        # order, so saying it twice would be two lists to keep in step for no second reader.
        "marks": {"order": list(MARKS_ORDER), "row": list(MARKS_ROW), "pad": CONTROL_PAD,
                  "icon": dict(MARK_ICON)},
        "side": {"x": SIDE_X, "width": SIDE_W},
        # THE ALMS TABLE'S BOX. Published with the drawing and not before it -- a rect published
        # here that nothing draws is what test_every_rect_geometry_publishes_is_on_the_page
        # exists to catch, and it is why this arrived with the table rather than with the
        # anchors.
        "alms": dict(ALMS),
        # THE ROUND END'S PANEL, WITH NO x AND NO width. See PANEL: the free column is a build
        # input and the page insets the panel in it, exactly as it does the table below.
        "panel": dict(PANEL),
        # THE COLUMN'S TWO NUMBERS, AND NOT A RECT. See COLUMN: the width is the stage's less
        # the module's and the page measures it.
        "column": dict(COLUMN),
        # THE FOUR STEPS OF A TURN, IN THE ORDER THEY ARE PLAYED. See TURN_STEPS.
        "turnSteps": [{"key": key, "name": name, "line": line}
                      for key, name, line in TURN_STEPS],
        # THE BUILDINGS FRAME, PUBLISHED NOW THAT IT IS DRAWN. It goes in with the drawing and
        # not before it -- see the note where this used to say so.
        # AND WHERE THE HIRE PRESS STANDS IN THE FRAME, which is a mark like any other and so
        # is MARK rather than a size of its own -- one lever still moves every control on the
        # board. It sits in the bottom-right corner of the panel, inset by the panel's own
        # padding, under the words it belongs to: the price is printed there, so the press that
        # pays it stands beneath it.
        #
        # IN THE FRAME AND NOT IN THE MARK ROW, WHICH IS THE POINT. A mark in the row had to
        # answer "which card?" and the player has a column of twelve; the frame shows one card,
        # with what it does and what it costs printed above the press.
        # AND HOW BIG A BUILDING SITE IS, which is the one measurement the two columns need.
        # The engraving is drawn inside the site rather than being it: a site is sized by the
        # longest NAME it has to carry and the picture sits above the name, so the two numbers
        # are not one number scaled.
        # AND THE THREE NUMBERS THE GRID IS PLACED BY, which the template used to own: its top,
        # the round that hangs below the last row, and the rhythm between rows. The template read
        # `3 * GEO.gap` and a local `BUILDING_ROUND_DROP = 20`, so geometry could not state where
        # the first site lands -- which is the one thing anything standing beside the stack has
        # to agree with. NO x AND NO y PAIR TOGETHER HERE: the columns' x is measured off the
        # rendered wheel and does not belong to this file.
        "site": {"width": SITE_W, "height": SITE_H,
                 "inkWidth": ENGRAVING_W, "inkHeight": ENGRAVING_H,
                 "gridY": BUILDING_GRID_Y, "rowGap": BUILDING_ROW_GAP,
                 "roundDrop": BUILDING_ROUND_DROP},
        "gridW": GRID_W,
        # WHAT THE PAGE ACTUALLY READS, AND NOTHING ELSE. Seven more were published here --
        # colX, colW, rowH, rowGap, nameSize, maxRows and lift -- and not one of them was read
        # by the template, by a test or by any other tool. They are gone.
        #
        # THEY WERE NOT HARMLESS. The stack moved from one column down the right to six and six
        # flanking the wheel, and the grid it is drawn in is placed by MEASURING the wheel's
        # rendered cells, because three sliders move them -- so colX and colW were describing an
        # arrangement the board stopped using, rowH and rowGap a rhythm the site grid does not
        # keep, and lift a number the page works out for itself. A reader checking what the
        # stack is laid out from would have found seven plausible answers and no sign that the
        # page ignores all of them. That is the fault this file's own notes keep naming: "a rect
        # nobody reads is a number that goes quietly wrong".
        #
        # maxRows IS STILL A RULE AND STILL ENFORCED -- the generator refuses a recording with
        # more rows than BUILDINGS_MAX_ROWS -- but it is enforced where the recording is read,
        # not on the page, which never had anything to do with it.
        "buildings": dict(BUILDINGS, hire=MARK,
                          wordSize=BUILDINGS_WORD_SIZE,
                          padX=BUILDINGS_PAD_X, padY=BUILDINGS_PAD_Y,
                          ),
        # THE TITHE IS A LABEL AND A BOX. `token`, `order`, `spread` and `slots` are gone with the
        # three resource discs: a page handed the positions of things that are not drawn is a page
        # one line away from drawing them again.
        "tithe": dict(TITHE, labelSize=TITHE_LABEL_SIZE, labelH=TITHE_LABEL_H,
                      labelTop=TITHE_LABEL_TOP, lh=CAP_LH),
        # NO `controls` RECT ANY MORE. The marks stood in a box at the end of the action row and
        # do not any longer -- they are a row under the City, placed off a cell the sliders move,
        # which is not a rect this file can hold. CONTROLS stays declared above because v1 draws
        # from it; publishing it here would be handing the page a box nothing draws, which is the
        # exact fault test_every_rect_geometry_publishes_is_on_the_page exists to catch.
        "city": dict(CITY, labelSize=CITY_LABEL_SIZE, labelH=CITY_LABEL_H, labelTop=INSET,
                     lh=LABEL_LH, figures=city_figures()),
        "wheel": {"x": WHEEL_X, "y": WHEEL_Y, "width": WHEEL_W, "height": WHEEL_H,
                  "ratio": WHEEL_RATIO,
                  "figRx": round(WHEEL_W * FIG_RX_FRAC), "figRy": round(WHEEL_H * FIG_RY_FRAC)},
        "acolytes": {"height": ACOLYTE_H, "aspect": ACOLYTE_ASPECT},
        "players": [dict(p) for p in PLAYERS],
        "start": {"occupancy": dict(START_OCCUPANCY), "seats": dict(START_SEATS),
                  "city": dict(START_CITY_COUNTS)},
        "duties": [{"slug": s, "name": n, "clock": d, "face": face_of(d)}
                   for s, n, d in DUTIES],
        # THE RING, WITHOUT A DUTY ON IT. The eight faces and the angle each stands at is
        # geometry; WHICH DUTY stands on which face is the game's, dealt at setup and read off
        # the engine's own recording -- see bundled_deals() in generate_action_board_v2.py. The
        # `clock` on each duty above is the DEFAULT pairing: v1's ribbon is laid out from it and
        # v2 does not read it at all, which a guard holds.
        "faces": [{"face": f, "clock": i * 45} for i, f in enumerate(COMPASS)],
        "phases": [{"key": k, "label": lbl, "line": line, "confirm": done}
                   for k, lbl, line, done in PHASES],
        "livePhase": LIVE_PHASE,
        "sowPhase": SOW_PHASE,
        # AND WHICH ARE PAID WITH ON THE COUNTERS, carried the same way and for the same reason.
        "counterBuildings": list(COUNTER_BUILDINGS),
        "tradeBuildings": list(TRADE_BUILDINGS),
        "lines": dict(LINES),
        "refusals": dict(REFUSALS),
    }


def gaps() -> dict:
    """Every gap on the board, named, so a test can look at all of them at once.

    NAMED RATHER THAN COUNTED. A test that only checked "the set of gaps is {16, 32}" would pass
    on a board where two things overlapped by -16, and would not say which gap went wrong.
    """
    # THE COLUMNS, ASKED OF THE PITCH RATHER THAN OF THE TILES. This read the tiles' own x, which
    # was the same thing while a tile filled its column and is not any more -- see the loop below.
    order = [X0 + i * TILE_PITCH for i in range(len(DUTIES))]
    # The board's outer MARGIN is X0 and is not a gap -- check() asserts the column lands on it.
    g = {
        "status -> ribbon": RIBBON_Y - (STATUS["y"] + STATUS["height"]),
        # NO "ribbon -> road". The strip is INSIDE the band now -- it is the part of the valley
        # below the tiles -- so the distance between them is not a gap, it is zero by
        # construction, and measuring it reported -55 the moment the road moved up.
        "picture -> art": ART_Y - (BACKDROP["y"] + BACKDROP["height"]),
        "wheel -> canvas foot": CANVAS_H - (WHEEL_Y + WHEEL_H),
        # MEASURED FROM THE ROW, NOT THE MARGIN. These two read 93 the moment the row moved
        # off X0 and onto the first tile's centre -- the gaps had not changed at all, the
        # thing they were measured from had.
        "card A -> card B": art_slots()["actionB"]["x"] - (ROW_X + ART_W),
        # NO "cards -> tithe" ANY MORE, AND THE REASON IS THE WHOLE OF WHY THIS DICT IS NAMED.
        #
        # It was the distance from the second card to the Tithe box, and it was a real gap while
        # both stood in one row. The Tithe is not drawn on this board -- the wildcard is answered
        # on its own tile -- and the cards have moved 192 right to make room for the building
        # columns, so the two are no longer beside each other in any sense a player could see.
        # Measured anyway it reads -176, which is not a gap that has gone wrong: it is two
        # objects that were never in the same row being subtracted from each other.
        #
        # A GAP NOBODY CAN SEE IS NOT A GAP. That is the rule this dict was built on -- the note
        # above about SIDE_X says the same thing from the other side -- so the entry goes rather
        # than being excused.

        # AND THE TWO BUILDING COLUMNS, WHICH ARE WHAT STANDS BESIDE THE WHEEL NOW. Both ends,
        # because an arrangement symmetrical by construction is still worth measuring: the whole
        # point of the anchor is that these two are the same number.
        "left column -> wheel": ROW_X - ((ROW_X - GAP_WIDE - SITE_W) + SITE_W),
        "wheel -> right column": (CANVAS_W - GAP - SITE_W) - (ROW_X + 2 * ART_W + ART_GAP),
        # NO "cards -> wheel" EITHER, and that one is a loss rather than a tidy-up. It was 16 for
        # as long as the wheel took whatever height the board had left; the wheel fills its
        # COLUMN now and cannot grow past it, so what the layout frees and the wheel cannot use
        # falls in that space. check() holds it to GAP_WIDE or more and reports it, which is
        # exactly how the Tithe-to-controls slack is handled.


        # No "seal -> seal" here any more. The two seals OVERLAP by design, so the distance
        # between them is not a gap and holding it to GAP would have forced them back into a row
        # they do not fit in. check() asserts the overlap is a corner instead.
    }
    # THE COLUMNS, NOT THE DRAWN TILES, AND THE DIFFERENCE IS NEW. These were the same measurement
    # while a tile filled its column. The tile is 74 in a column of 154, so the air between two
    # drawn boxes is 96 -- and 96 is not a gap this board has, nor should it be: it is what is
    # left over from a box being smaller than its column, which is a consequence rather than a
    # spacing decision. What IS a spacing decision is the column, and the columns are 16 apart.
    #
    # REPORTING THE 96 INSTEAD would put a third distance in a board that has two, and the honest
    # fix would then be to call 96 a gap -- which would mean the eight boxes could be any width at
    # all and still satisfy the rule, since the leftover would simply be whatever it was. The
    # claim worth keeping is that the eight COLUMNS are evenly spaced at the board's own gap, and
    # check() separately asserts the box is centred in its column.
    for i in range(1, len(order)):
        g["column %d -> %d" % (i, i + 1)] = order[i] - (order[i - 1] + SLICE_W)
    return g


def check() -> list:
    """Everything this file asserts about itself. Returns the complaints; empty means sound."""
    bad = []
    # THE TWO MARGINS, ASSERTED AGAINST EACH OTHER. What stands in the free column is inset from
    # its edges by whatever the right-hand column of buildings is inset from the right -- so it
    # is checked as that rather than as "both are 16".
    right_margin = CANVAS_W - (CANVAS_W - GAP)
    for name, v in gaps().items():
        if v not in (GAP, GAP_WIDE):
            bad.append("%s is %d, and this board has only %d and %d in it"
                       % (name, v, GAP, GAP_WIDE))
    if abs(ART_RATIO - 2.0) > 1e-9:
        bad.append("the card is %.5f : 1, so a 2:1 master no longer lands in it uncropped"
                   % ART_RATIO)
    if SLICE_W * TILES + TILE_GAP * (TILES - 1) != WORK_W:
        bad.append("eight tiles and seven gaps come to %d, not the working width %d"
                   % (SLICE_W * TILES + TILE_GAP * (TILES - 1), WORK_W))
    if SIDE_X + SIDE_W != CANVAS_W - X0:
        bad.append("the column ends at %d and the status bar at %d"
                   % (SIDE_X + SIDE_W, CANVAS_W - X0))
    if CITY_Y + CITY_H != WHEEL_Y + WHEEL_H:
        bad.append("the City ends at %d and the wheel at %d, so they are not on one baseline"
                   % (CITY_Y + CITY_H, WHEEL_Y + WHEEL_H))
    # THE TITHE'S THREE RESOURCES HAD FOUR GUARDS HERE and all four are gone with them: the discs
    # centred in their box, the label clear of the first, the last clear of the foot, and the
    # discs clearing each other at SOLID_FRACTION. They were about an arrangement, and there is no
    # arrangement -- the box holds a label. The one thing still worth asserting about it is that
    # the label fits, which is below with the rest of the Tithe.
    #
    # THE LABEL IS ALL THAT IS IN THE BOX, so the only way it can be wrong is by not fitting the
    # width it has. It never could before -- the box was built round discs that were wider than
    # any word in it -- and at 154 it still cannot; but the box is now sized by the ribbon's
    # column rather than by its contents, so nothing except this would notice it narrowing.
    if TITHE_LABEL_H > TITHE_INNER_H:
        bad.append("the Take Tithe label is %d tall in a box %d deep"
                   % (TITHE_LABEL_H, TITHE_INNER_H))
    # THE ROW IS ANCHORED ON THE RIGHT NOW, AND THAT IS A DELIBERATE LOSS.
    #
    # It stood on the ribbon's first column, which was the claim the old layout made: the card's
    # left edge and the backdrop's own beginning were one x, and nothing else on the board gave
    # the eye a vertical to hold. The twelve buildings were a column down the right and the row
    # could afford to start on the module's margin.
    #
    # SIX AND SIX FLANK THE WHEEL NOW, so something stands to the left of the first card and the
    # row has to make room for it. What replaces the old alignment is an arrangement that is
    # symmetrical about the wheel rather than aligned to a margin: a site's width and a wide gap
    # on each side, with the right-hand column one GAP inside the canvas.
    #
    # SO WHAT IS CHECKED IS THE ARRANGEMENT AND NOT THE OLD LINE. Both gaps equal, the right
    # column inside the canvas, and the left margin whatever falls out of that -- which is 60
    # against the right's 16, and asymmetric, and is the price of pinning the stack to the canvas
    # rather than to the module. A guard that still asked for ROW_X == X0 would be asking this
    # layout to be the previous one.
    left_gap = ROW_X - BUILDING_LEFT_X - SITE_W
    right_gap = BUILDING_RIGHT_X - (ROW_X + 2 * ART_W + ART_GAP)
    if left_gap != right_gap:
        bad.append("the building columns stand %d from the wheel on the left and %d on the right"
                   % (left_gap, right_gap))
    if right_gap != GAP_WIDE:
        bad.append("the building columns stand %d from the wheel, which is not the board's wide "
                   "gap of %d" % (right_gap, GAP_WIDE))
    if BUILDING_RIGHT_X + SITE_W != CANVAS_W - GAP:
        bad.append("the right-hand building column ends at %d, not one gap inside the canvas"
                   % (BUILDING_RIGHT_X + SITE_W))
    if BUILDING_LEFT_X < 0:
        bad.append("the left-hand building column starts at %d, which is off the canvas"
                   % BUILDING_LEFT_X)
    # ---- AND THE STACK FITS THE BOX IT IS CENTRED IN, which is the claim building_site_y rests
    # on. Centring does not fail when the content is taller than the box -- it overflows
    # symmetrically and the first row's top goes ABOVE the grid, which reads as a stack that has
    # drifted up rather than as a stack that does not fit. So the slack is asserted, not assumed.
    full = 12                                    # what a game deals; the recordings hold 6 and 12
    per_side = -(-full // 2)
    content = per_side * SITE_H + (per_side - 1) * BUILDING_ROW_GAP
    if content > building_grid_height():
        bad.append("six building sites and their gaps come to %d in a box %d deep, so the stack "
                   "overflows upward out of the grid" % (content, building_grid_height()))
    if building_site_y(full) < BUILDING_GRID_Y:
        bad.append("the first building site sits at %d, above the grid's own top of %d"
                   % (building_site_y(full), BUILDING_GRID_Y))
    stack_foot = building_site_y(full) + content
    if stack_foot > CANVAS_H:
        bad.append("the building stack ends at %d on a canvas %d deep"
                   % (stack_foot, CANVAS_H))
    # ---- THE ALMS TABLE'S THREE EDGES, ASSERTED AGAINST WHAT THEY WERE ASKED TO MATCH rather
    # than against the numbers they came out as. Its foot on the card row's foot was the request
    # -- "the lower edge of the alms table should be on the same horizontal line as the lower
    # edge of the large frame on the right" -- and its width was "extend it to the left until the
    # acolytes show at full size", which came to one gap each side of the stack. A guard that
    # said 302 and 160 would pass on a board where the card row had moved.
    if ALMS["y"] + ALMS["height"] != ART_FOOT_LIFTED:
        bad.append("the alms table ends at %d and the card row at %d, so they are not on one "
                   "baseline" % (ALMS["y"] + ALMS["height"], ART_FOOT_LIFTED))
    if ALMS["y"] != ART_Y_LIFTED:
        bad.append("the alms table starts at %d and the card row at %d"
                   % (ALMS["y"], ART_Y_LIFTED))
    if ALMS["x"] + GAP != BUILDING_LEFT_X:
        bad.append("the alms table's left edge is %d from the building column's, not one gap"
                   % (BUILDING_LEFT_X - ALMS["x"]))
    if ALMS["x"] + ALMS["width"] - GAP != BUILDING_LEFT_X + SITE_W:
        bad.append("the alms table's right edge is %d from the building column's, not one gap"
                   % (ALMS["x"] + ALMS["width"] - (BUILDING_LEFT_X + SITE_W)))
    # ---- AND IT TOUCHES NEITHER NEIGHBOUR. The card row is to its right and the stack below it;
    # overlapping either draws on top of something and raises nothing.
    if ALMS["x"] + ALMS["width"] > ROW_X:
        bad.append("the alms table ends at %d and the card row starts at %d"
                   % (ALMS["x"] + ALMS["width"], ROW_X))
    if ALMS["y"] + ALMS["height"] > building_site_y(12):
        bad.append("the alms table ends at %d and the first building site starts at %d"
                   % (ALMS["y"] + ALMS["height"], building_site_y(12)))
    if ALMS["x"] < 0:
        bad.append("the alms table starts at %d, which is off the canvas" % ALMS["x"])
    # ---- AND THE PANEL STARTS WITH THE ALMS TABLE AND RUNS PAST IT. One line across the top of
    # the board; the foot is the panel's own, because what it holds is taller than a card.
    if PANEL["y"] != ALMS["y"]:
        bad.append("the panel starts at %d and the alms table at %d"
                   % (PANEL["y"], ALMS["y"]))
    if PANEL["height"] < ALMS["height"]:
        bad.append("the panel is %d tall, which is shorter than the %d it was cramped at"
                   % (PANEL["height"], ALMS["height"]))
    # ---- AND THE STACK STARTS UNDER THE PANEL, by one gap and not by a number of its own.
    if COLUMN["stackY"] != PANEL["y"] + PANEL["height"] + GAP:
        bad.append("the player board starts at %d and the panel ends at %d, one gap short of it"
                   % (COLUMN["stackY"], PANEL["y"] + PANEL["height"]))
    if COLUMN["stackGap"] < 1:
        bad.append("the seat table is given %d of air under the player board"
                   % COLUMN["stackGap"])
    for pool, count in POOL_FIGURES.items():
        if count < 1:
            bad.append("the %s box is drawn to hold %d figures" % (pool, count))
    if COLUMN["inset"] != right_margin:
        bad.append("the column insets its contents by %d where the buildings are %d from the "
                   "right, so the board's two sides are on two margins"
                   % (COLUMN["inset"], right_margin))
    # ---- AND A TURN HAS FOUR STEPS, EACH WITH A NAME AND A SENTENCE. The page marks one of them
    # by its place in this list, so a step added here without a fact to mark it by would be a
    # heading nothing ever reaches.
    if [key for key, _name, _line in TURN_STEPS] != ["beginning", "sow", "action_selection",
                                                     "end"]:
        bad.append("the turn's steps are %s, and the page marks them by position"
                   % [key for key, _name, _line in TURN_STEPS])
    for key, name, line in TURN_STEPS:
        if not name or not line:
            bad.append("the turn step %s has no name or no sentence under it" % key)
    # ---- AND THE FOUR SPACES ARE BUILT OUT OF THE TRACK'S OWN RHYTHM, which is what makes every
    # box edge land on a row edge instead of halfway down one.
    if ALMS_SPACE_H != 2 * (ALMS_ROW_H + ALMS_ROW_GAP):
        bad.append("an acolyte space is %d tall and two rows of the track come to %d"
                   % (ALMS_SPACE_H, 2 * (ALMS_ROW_H + ALMS_ROW_GAP)))
    if ALMS_FIG_H > ALMS_SPACE_H - 2:
        bad.append("an acolyte is %d tall in a space %d deep with a 1px border each side"
                   % (ALMS_FIG_H, ALMS_SPACE_H))
    # ---- AND A FULL TABLE'S FOUR DISCS FIT THE BOX THEY SHARE. The page sizes a disc by dividing
    # this room between the seats at the table, so four is the case where the arithmetic is tight
    # and the only one where it can come out wrong.
    _four = (ALMS_DISCS_W - 3 * ALMS_DISC_GAP) // 4
    if _four < 1:
        bad.append("four discs with %dpx gaps leave %d for each in a box %d wide"
                   % (ALMS_DISC_GAP, _four, ALMS_DISCS_W))
    if 4 * _four + 3 * ALMS_DISC_GAP > ALMS_DISCS_W:
        bad.append("four discs of %d with %dpx gaps come to %d in a box %d wide"
                   % (_four, ALMS_DISC_GAP, 4 * _four + 3 * ALMS_DISC_GAP, ALMS_DISCS_W))
    if ALMS_DISC_MARGIN * 2 >= ALMS_ROW_H:
        bad.append("a disc is given %d of margin in a row %d tall, which leaves nothing of it"
                   % (ALMS_DISC_MARGIN * 2, ALMS_ROW_H))

    if BUILDING_GRID_Y < ART_FOOT_LIFTED:
        bad.append("the building grid starts at %d, which is inside the card row that ends at %d"
                   % (BUILDING_GRID_Y, ART_FOOT_LIFTED))
    # THE RHYTHM IS A MULTIPLE OF THE BOARD'S GAP rather than one of its two gaps. gaps() holds
    # the distances that must be GAP or GAP_WIDE and this is not among them -- a site carries a
    # name under a picture, and three gaps is what keeping the next picture clear of it came to.
    if BUILDING_ROW_GAP % GAP:
        bad.append("the building rows stand %d apart, which is not a multiple of the board's "
                   "gap of %d" % (BUILDING_ROW_GAP, GAP))
    # AND EVERY TILE IS CENTRED IN ITS COLUMN, which is what keeps the marks where they were. Two
    # centrings compose -- tile in column, mark in tile -- and if either drifts the eight emblems
    # slide sideways while every box still looks correctly placed.
    t = tiles()
    for i, (slug, _n, _d) in enumerate(DUTIES):
        left = t[slug]["x"] - (X0 + i * TILE_PITCH)
        right = SLICE_W - TILE_W - left
        if abs(left - right) > 1:
            bad.append("%s's tile sits %d from one side of its column and %d from the other"
                       % (slug, left, right))
            break
    # AND THE TILE FITS THE BAND IT HANGS IN. The band's height is declared and the tile's is
    # derived, so the two can part company in either direction: a bigger mark overflows the band,
    # and a smaller one leaves air that nobody chose. The air is reported either way.
    below = RIBBON_H - (TILE_Y - RIBBON_Y) - TILE_H
    if below < 0:
        bad.append("the tile hangs %d into the band and is %d tall, which is %d past the band's "
                   "%d" % (TILE_Y - RIBBON_Y, TILE_H, -below, RIBBON_H))
    # AND IT HANGS ONE GAP UNDER THE STATUS LINE, not at a distance of its own. The margin above
    # the ribbon is the one edge visible up here now that the picture reaches the canvas top, so
    # it is the one distance on this part of the board that can look wrong.
    if TILE_Y - (STATUS["y"] + STATUS["height"]) != GAP:
        bad.append("the tiles sit %d under the status line and the board's gap is %d"
                   % (TILE_Y - (STATUS["y"] + STATUS["height"]), GAP))
    # THE STATUS LINE FITS ITS BOX, which nothing else checks and nothing visible reports. The
    # type's size and the box's height are two declared numbers with no arithmetic between them,
    # so the only thing standing between a larger font and a clipped one is this.
    #
    # IT IS THE FAILURE THAT LOOKS LIKE SUCCESS. Overflow here does not push anything, wrap, or
    # throw -- #status is one nowrap line with overflow:hidden, so the descenders are simply
    # shaved off and the board still renders. At 24 it fits with nothing to spare; at 25 the line
    # wants 30 in a box of 29 and the tails of the g and the y go.
    #
    # AND IT IS WEIGHT-INDEPENDENT ON PURPOSE. A line box comes from the family's own ascent and
    # descent, which bold does not change, so there is no second number for the bold the status
    # line is set in.
    if STATUS_LINE > STATUS["height"]:
        bad.append("the status line wants %d px of line at size %d and its box is %d high, so "
                   "the type is clipped" % (STATUS_LINE, STATUS_SIZE, STATUS["height"]))

    # AND THE SLACK IS WHERE IT WAS PUT. Pulling the row onto the tile's edge moved the cards and
    # the Tithe 77 left while the controls stayed on Allocation's mark, so the room they used to
    # share falls between the Tithe and the column. That is the intent; what would not be is the
    # gap drifting, or the Tithe growing back into it, so it is held to what it was accepted at.
    #
    # ASSERTED AS A FLOOR, NOT AS A NUMBER. It comes to 102 today, and writing 102 here would be a
    # guard that restates its own input: the slack IS the remainder, so an expression reproducing
    # it could only be the same arithmetic again and would agree with anything the row happened to
    # do. What can go wrong is the two colliding, or the space shrinking back to a gap and losing
    # the separation it was opened for. That is what this holds.
    slack = MARKS_X - (TITHE_X + TITHE_W)
    if slack < GAP_WIDE:
        bad.append("the Tithe leaves %d before the controls column, which is less than the %d "
                   "that makes them read as separate things rather than a row"
                   % (slack, GAP_WIDE))
    # AND THE RIGHT-HAND END IS ALLOCATION'S MARK, by the same rule as the left is Clerical's
    # centre. The row briefly ended at the working edge, while the controls column was pinned
    # there; both ends hang off the ribbon again now, which is what makes the row read as belonging
    # to the eight tiles rather than to the page it is printed on.
    if ROW_END != MARKS_X + MARKS_W:
        bad.append("the row ends at %d and the controls column at %d"
                   % (ROW_END, MARKS_X + MARKS_W))

    # The City: four figures in a grid, inside the panel's border, evenly margined.
    figs = city_figures()
    if len(figs) != CITY_COLS * CITY_ROWS or len(figs) != len(PLAYERS):
        bad.append("the City draws %d figures for %d players" % (len(figs), len(PLAYERS)))
    left = figs[0]["x"]
    right = CITY_INNER_W - (figs[CITY_COLS - 1]["x"] + CITY_FIG_W)
    foot = CITY_INNER_H - (figs[-1]["y"] + CITY_FIG_H)
    # EVENLY MARGINED IS THE CLAIM, AND IT IS NOT THE SAME AS "AT THE INSET". The figures are the
    # acolyte's size now, so they do not fill the box's width and the side margins are whatever is
    # left -- but they still have to match each other, which is the lean this guard exists to
    # catch. The foot is a margin the box's own height controls, so that one is the inset exactly.
    if abs(left - right) > 1:
        bad.append("the City grid sits %d from one side and %d from the other" % (left, right))
    if foot != INSET:
        bad.append("under the City grid is %d and the board's inset is %d" % (foot, INSET))
    if (CITY_FIG_W, CITY_FIG_H) != (ACOLYTE_W, ACOLYTE_H):
        bad.append("a City figure is %d x %d and an acolyte on the wheel is %d x %d"
                   % (CITY_FIG_W, CITY_FIG_H, ACOLYTE_W, ACOLYTE_H))
    if figs[0]["y"] - (INSET + CITY_LABEL_H) != INSET:
        bad.append("the City's figures start %d under its label, not %d"
                   % (figs[0]["y"] - (INSET + CITY_LABEL_H), INSET))
    if CITY_FIG_W < 1 or CITY_FIG_H < 1:
        bad.append("a City figure comes out %d x %d" % (CITY_FIG_W, CITY_FIG_H))
    # THE CONTROLS COLUMN STAYS INSIDE THE ACTION ROW, which replaces the old guard that Show Map
    # cleared the confirm row -- both of those objects have gone. The thing that would break it is
    # somebody raising SEAL.
    if len(DUTIES) != TILES:
        bad.append("the ribbon is built for %d tiles and there are %d duties"
                   % (TILES, len(DUTIES)))
    # NO RULE HERE ABOUT WHERE THE MARKS SIT, because this file no longer places them.
    #
    # It used to: a standing stack hung from the titles' line, the commit pinned at the row's
    # foot, and a declared gap between the two so the commit's arrival read as news. Those were
    # v1's column, checked here because v1 drew what this file published. v2 divides the row's
    # own height between however many marks it holds and places them itself -- see controlBox in
    # the template, and the guards that photograph the result -- so rules here would be about a
    # rect nothing draws, which is the fault this section exists to catch rather than commit.
    art_x = tile_x(TILES - 1) + BORDER + seal_slots(1)[0]["x"]
    if MARKS_X != art_x or MARKS_W != SEAL:
        bad.append("the controls column is %d..%d and Allocation's mark is %d..%d"
                   % (MARKS_X, MARKS_X + MARKS_W, art_x, art_x + SEAL))
    # THE STRIP IT LEAVES AT THE RIGHT IS DECLARED, not discovered. Pulling the column off the
    # margin left 52px of board with nothing in it, and a guard that said nothing would let that
    # grow unremarked. It is not an arbitrary 52, though, which is the point worth holding: it is
    # exactly the margin Allocation's mark leaves to the right of itself inside its COLUMN, carried
    # straight down. The column of controls is the eighth tile's artwork and the strip is that
    # tile's own right margin; one fact, stated twice.
    #
    # MEASURED TO THE COLUMN'S EDGE, NOT THE TILE'S, WHICH IS WHERE THE TILE SHRINKING SHOWED UP.
    # These were the same number while a tile filled its column; now the mark leaves 12 inside its
    # 74px box and 52 inside the 154px column it stands in, and 52 is what the strip is. Reading
    # the box would have called a correct board broken by 40 pixels.
    # BOTH REMAINDERS, WHICH ODD SIZES MADE VISIBLE. There are two floor divisions between the
    # column's right edge and the mark's -- the tile centred in the column, the mark centred in
    # the tile -- and each can drop a pixel on the right. Re-deriving the margin with its own
    # halving agreed at a mark of 50, where both divide evenly, and was one out at 59. So the
    # right margin is measured as what is actually left rather than worked out a second time.
    strip = (X0 + WORK_W) - ROW_END
    want = ((SLICE_W - TILE_W - TILE_IN_SLICE)       # right of the tile, inside the column
            + BORDER                                  # the tile's own edge
            + (TILE_INNER_W - SEAL - seal_slots(1)[0]["x"]))   # right of the mark, inside the tile
    if strip != want:
        bad.append("the strip right of the controls column is %d and the tile's own right margin "
                   "round its mark is %d" % (strip, want))
    if WHEEL_X < X0 or WHEEL_X + WHEEL_W > SIDE_X:
        bad.append("the wheel spans %d..%d and the play column is %d..%d"
                   % (WHEEL_X, WHEEL_X + WHEEL_W, X0, SIDE_X))
    # THE WHEEL FILLS ITS COLUMN, which is the claim that replaced "it takes what height is
    # left". It is the binding constraint now: a wheel narrower than its column means the board
    # freed height the wheel could have used and did not, and the line above would not notice.
    if WHEEL_W != PLAY_W:
        bad.append("the wheel is %d wide in a column of %d, so it is not taking the room it has"
                   % (WHEEL_W, PLAY_W))
    if WHEEL_H != round(WHEEL_W * WHEEL_RATIO):
        bad.append("the wheel is %d x %d against the asset's own %.4f, so it is distorted"
                   % (WHEEL_W, WHEEL_H, WHEEL_RATIO))
    # AND THE SLACK ABOVE IT IS DELIBERATE AND AT LEAST A WIDE GAP. This is the space the wheel
    # cannot use, and it is the one distance on the lower board that is not 16 or 32 -- the same
    # shape of exception as the Tithe-to-controls strip, and reported for the same reason.
    slack = WHEEL_Y - (ART_Y + ART_H)
    if slack < GAP_WIDE:
        bad.append("the wheel stands %d under the cards and the widest gap this board has is %d"
                   % (slack, GAP_WIDE))

    # THE BACKDROP REACHES THE TOP OF THE CANVAS AND THE FOOT OF THE STRIP, which is the one thing
    # about it that can go wrong silently: it sits behind everything up here, so a backdrop a few
    # pixels short shows as a seam rather than as anything that fails.
    #
    # ZERO AT THE TOP, NOT RIBBON_Y. It used to start where the tiles start, and the two ends were
    # the ribbon and the road; the top end is now the canvas itself, so the status line has the
    # picture behind it rather than a black strip. A 0 typed into an assertion is usually a smell,
    # and here it is the claim: there is nothing above this.
    #
    # AND THE BAND'S FOOT AT THE BOTTOM, not the road's. They were different edges while the road
    # was a row of its own below the ribbon; the road is inside the band now, so the picture ends
    # where the band ends -- one tile-air below the tiles.
    if BACKDROP["y"] != 0 or BACKDROP["y"] + BACKDROP["height"] != RIBBON_Y + RIBBON_H:
        bad.append("the backdrop spans %d..%d and the canvas top to the band's foot is 0..%d"
                   % (BACKDROP["y"], BACKDROP["y"] + BACKDROP["height"], RIBBON_Y + RIBBON_H))
    # THE AIR UNDER THE TILES IS THE AIR BESIDE THEM, which is what sets the band's height and is
    # the whole of why the picture is 225 rather than 361. The first tile stands TILE_IN_SLICE in
    # from the picture's left edge because it is centred in its column; the picture ends the same
    # distance below its foot, so the tile's clearance reads the same at the shoulder and at the
    # foot. Stated here because RIBBON_H is declared and this is the claim it was written for.
    below = (BACKDROP["y"] + BACKDROP["height"]) - (TILE_Y + TILE_H)
    beside = tiles()["clerical"]["x"] - BACKDROP["x"]
    if below != beside:
        bad.append("the picture leaves %d under the tiles and the first tile stands %d in from "
                   "its left edge" % (below, beside))
    # WHICH IS THE SAME CLAIM AS THIS ONE, stated against the band rather than the picture. A
    # mark size that grows the tile past what the band holds has to be refused rather than
    # quietly accommodated, so the two numbers are kept agreeing by a guard, not an expression.
    if RIBBON_H != TILE_H + TILE_IN_SLICE:
        bad.append("the band is %d and the tile with its own side clearance under it is %d"
                   % (RIBBON_H, TILE_H + TILE_IN_SLICE))
    # AND IT STILL COVERS BOTH THINGS THAT STAND ON IT, asserted separately because the line
    # above would be satisfied by a picture that reached the canvas top and stopped short of the
    # ribbon -- the two ends it was originally written for.
    if BACKDROP["y"] > RIBBON_Y or BACKDROP["y"] + BACKDROP["height"] < RIBBON_Y + RIBBON_H:
        bad.append("the backdrop spans %d..%d and the ribbon it stands behind is %d..%d"
                   % (BACKDROP["y"], BACKDROP["y"] + BACKDROP["height"],
                      RIBBON_Y, RIBBON_Y + RIBBON_H))
    # THE PAINTED ROAD NO LONGER HAS TO LAND ON THE STRIP, and the guard that held it there has
    # gone with the rule. The strip is where the Merchant is TOLD to walk and the picture is
    # scenery behind him -- that was the choice, and holding a painted horizon to a reserved band
    # was the other one. What is still worth asserting is that the picture reaches both ends of
    # what it stands behind, which the guard above does.

    # ---- the seals in the tile -----------------------------------------------------------------
    for n in (1, 2):
        for s in seal_slots(n):
            # INSIDE THE BORDER, not inside the outer box -- that is where a child is placed.
            if s["x"] < 0 or s["x"] + SEAL > TILE_INNER_W or s["y"] + SEAL > TILE_INNER_H:
                bad.append("a seal of a %d-action duty spans %d..%d x %d..%d inside a tile "
                           "%d x %d" % (n, s["x"], s["x"] + SEAL, s["y"], s["y"] + SEAL,
                                        TILE_INNER_W, TILE_INNER_H))
            if s["y"] < SEAL_INSET:
                bad.append("a seal of a %d-action duty leaves %d above it and %d below it "
                           "inside a tile"
                           % (n, s["y"], TILE_INNER_H - s["y"] - SEAL))

    # TWO FAULTS, AND THEY ARE REPORTED SEPARATELY BECAUSE THEY ARE DIFFERENT FAULTS. The pair has
    # to sit centred in the tile, and it has to keep at least the tile's own inset at both ends.
    # One condition covered both while the two were the same rule -- hanging from the duty's name
    # at one inset left nothing over, so centred and inset-everywhere described the same
    # placement. They came apart when the tile kept its height and the mark shrank.
    #
    # THE MESSAGE WAS SAYING THE WRONG THING, which is how this was found: at a mark of 73 the pair
    # is centred to the pixel and merely too TIGHT, and the one complaint announced that it was
    # "not centred in the room the tile gives it". A guard that misnames what is wrong sends the
    # next reader to the wrong number.
    #
    # BOTH ARE NOW TRUE BY CONSTRUCTION AND BOTH ARE STILL ASSERTED. The tile is derived from the
    # mark, so the air comes out at TILE_PAD whatever the mark is -- which is exactly the state in
    # which a guard looks redundant and is not: it is the only thing standing between the tile's
    # derivation and seal_slots(), two expressions that have to agree and have no other reason to.
    last = seal_slots(2)[-1]
    under = TILE_INNER_H - (last["y"] + SEAL)
    above = seal_slots(1)[0]["y"]
    if abs(above - under) > 1:
        bad.append("the pair sits %d above and %d below inside a tile, so it is not centred in "
                   "the room the tile gives it" % (above, under))
    if min(above, under) < SEAL_INSET:
        bad.append("the pair leaves %d above and %d below inside a tile, tighter "
                   "than the %d the marks keep between themselves"
                   % (above, under, SEAL_INSET))

    # THE DISCS HAVE TO CLEAR, NOT THE BOXES. Two boxes can overlap at a corner and still leave
    # the drawn discs apart, because each disc is only SOLID_FRACTION of its square -- so the box
    # arithmetic is not the thing to assert. The first arrangement passed every box test above
    # with its two wax discs touching.
    a, b = seal_slots(2)
    dx, dy = b["x"] - a["x"], b["y"] - a["y"]
    if dx != 0 or dy <= 0:
        bad.append("the second seal is offset by %d, %d, which is not a column" % (dx, dy))
    else:
        centres = float(dy)
        touch = SOLID_FRACTION * SEAL            # two radii
        if centres < touch + DISC_CLEARANCE:
            bad.append("the seals' centres are %.1f apart and their discs meet at %.1f, so the "
                       "two wax discs clear each other by %.1f and %d is the least this board "
                       "accepts" % (centres, touch, centres - touch, DISC_CLEARANCE))
    return bad


if __name__ == "__main__":                                   # pragma: no cover - a hand check
    for k, v in gaps().items():
        print("  %-24s %d" % (k, v))
    print()
    for line in check() or ["sound"]:
        print(" ", line)
