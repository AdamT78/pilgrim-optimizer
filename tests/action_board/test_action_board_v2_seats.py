"""What crosses the seam from the seat recording to the three tables, and what it refuses.

THE SAME SEAM AS THE BUILDINGS, FOR THE SAME REASON. A script with the engine records every
seat's own numbers; this build reads the recording; the page draws what it is handed. So the Alms
table, the seat table and the player board are a projection of the engine's decisions, never a
second place that decides them.

WHAT IS GUARDED HERE IS THE REFUSAL AS MUCH AS THE CARRYING. Everything seat_tables() rejects is
a state that draws beautifully and says something false: five seats in a table drawn for four, an
Alms disc off the end of the track, two discs on a space that holds one, more acolytes on the
Alms table than it has spaces. None of those raises anything on the page, and a board is believed.

AND THE WORDING IS NOT IN THE RECORDING. The six Special Activity names live in duty_text.json
beside the duty wording, read through board_assets like every other string on this board. The
recording carries the engine's ids and their ORDER -- which is the row the boxes are drawn in --
and the wording is looked up against exactly those, so a space renamed upstream fails the build
instead of putting a name under the wrong box.
"""
import copy
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parents[1]
ROOT = HERE.parent
TOOL = ROOT / "ui" / "board_v2" / "action_board"

# THE DRESSING RUNS ON THE PAGE NOW, so a guard asking what the column draws asks the page. See
# page_dressing: the join between a payload and the catalogue has one spelling and it is
# JavaScript, because a served game is dealt after this build has finished.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import page_dressing                                            # noqa: E402
TMPL = TOOL / "action_board_v2.html.tmpl"


def _load(name: str, where: pathlib.Path = TOOL):
    spec = importlib.util.spec_from_file_location("_abv2s_" + name, where / (name + ".py"))
    if spec is None or spec.loader is None:                       # pragma: no cover
        pytest.skip("cannot import %s" % name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    sys.path.insert(0, str(where))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(where))
    return mod


@pytest.fixture(scope="module")
def gen():
    return _load("generate_action_board_v2")


@pytest.fixture(scope="module")
def geo_dict(gen):
    return _load("geometry").as_dict()


@pytest.fixture(scope="module")
def tables(gen):
    return page_dressing.dress(gen, "Seats", gen.seat_tables())["made"]


@pytest.fixture(scope="module")
def recording(gen):
    return json.loads(gen.SEATS_REC.read_text(encoding="utf-8"))


def _with(gen, tmp_path, monkeypatch, mutate):
    """seat_tables() against a recording with one thing changed."""
    rec = json.loads(gen.SEATS_REC.read_text(encoding="utf-8"))
    mutate(rec)
    path = tmp_path / "player_state.json"
    path.write_text(json.dumps(rec), encoding="utf-8")
    monkeypatch.setattr(gen, "SEATS_REC", path)
    return gen.seat_tables


def test_every_seat_crosses_in_seat_order_with_one_of_them_acting(tables, recording):
    """THE COLUMN DRAWS ONE BOARD LARGE AND THE OTHERS AS A ROW, so which seat is acting decides
    which board is drawn -- and the seat table draws a column each, in order.

    Falsify: drop a seat; sort them by name; flag every seat as acting; flag none.
    """
    assert [row["seat"] for row in tables["seats"]] == list(range(recording["player_count"]))
    acting = [row["seat"] for row in tables["seats"] if row["acting"]]
    assert acting == [tables["actingSeat"]], (
        "the acting seat is %r and the flagged seats are %s" % (tables["actingSeat"], acting))
    assert tables["scenario"] == recording["scenario"]
    assert tables["round"] == recording["round"]


def test_the_six_activities_are_a_row_in_the_engine_s_order_with_their_names(tables, recording):
    """THE ORDER IS THE ROW, AND A LIST IS THE ONLY SHAPE THAT CARRIES IT.

    Handing the page an object keyed by id would ask it to re-impose an order it was already
    given, which is the one thing here that can go wrong without looking wrong: six names under
    six boxes, all present, all misplaced.

    AND THE NAMES ARE ATTACHED HERE rather than in the recording, because wording has one home.

    Falsify: publish an object; sort the ids; read the names out of the recording; attach the
    name of whichever id happens to come first.
    """
    ids = list(recording["special_activity_ids"])
    for row in tables["seats"]:
        assert isinstance(row["activities"], list), (
            "seat %d's boxes arrive as a %s, which carries no order for the page to draw in"
            % (row["seat"], type(row["activities"]).__name__))
        assert [cell["id"] for cell in row["activities"]] == ids, (
            "seat %d's boxes arrive as %s and the engine's row is %s"
            % (row["seat"], [c["id"] for c in row["activities"]], ids))
        for cell in row["activities"]:
            assert cell["name"] and not any(ch.isdigit() for ch in cell["name"])
            assert isinstance(cell["acolytes"], int)
        counts = {c["id"]: c["acolytes"] for c in row["activities"]}
        recorded = recording["seats"][row["seat"]]["special_activities"]
        assert counts == {k: int(v) for k, v in recorded.items()}

    # ---- AND THE NAMES ARE NOT IN THE RECORDING AT ALL, which is what makes duty_text.json the
    # only place they can be edited.
    assert "Fields" not in json.dumps(recording), (
        "the recording has grown the display names, and there are two places to edit them now")


def test_every_ceiling_crosses_including_the_two_that_are_null(tables, recording):
    """A TABLE THAT GUESSED A CEILING WOULD DRAW A BOX THE ENGINE DOES NOT KEEP TO.

    And two of them are null on purpose: nothing caps the abbey or the village, so the drawing
    has to reach for the wheel's overflow chip rather than inherit a five from whoever drew it
    first. A MISSING key reads as an oversight where a null reads as the answer, so the null has
    to arrive.

    Falsify: drop the nulls; replace them with zero, which a page reads as "none allowed"; lose
    the "1st" space, which is the row the Alms table's top is drawn from.
    """
    limits = tables["limits"]
    assert limits["slots"] == recording["limits"]["slots"]
    assert limits["piety"] == recording["limits"]["piety"]
    assert limits["almsPosition"] == recording["limits"]["alms_position"]
    assert limits["almsFirstPlace"] == recording["limits"]["alms_first_place"]
    assert limits["almsFirstPlace"] == limits["almsPosition"] + 1
    assert limits["almsSpaces"] == recording["limits"]["alms_spaces"]
    assert limits["resources"] == recording["limits"]["resources"]
    assert limits["resources"]["silver"] is None, (
        "silver is capped at %r, and the player board writes an infinity sign beside it"
        % limits["resources"]["silver"])

    for pool in ("abbey", "village"):
        assert pool in limits, "%s is absent rather than null" % pool
        assert limits[pool] is None, (
            "%s is published with a ceiling of %r and no rule sets one" % (pool, limits[pool]))

    # ---- AND A SPACE HOLDS ONE ACOLYTE, OR TWO UNDER A CHAPTER HOUSE, which is two numbers.
    assert limits["activityAcolytes"]["base"] < limits["activityAcolytes"]["max"]


def test_the_boosts_and_the_deferred_categories_travel_whole(tables, recording):
    """THE THREAD FROM A PLAYER BOARD TO THE DUTY WHEEL, and the admission that the seat table's
    total is a subtotal. Both are the engine's own lists and both are drawn from, so neither may
    be trimmed on the way through.

    Falsify: publish the boosts without their status, which is the difference between a band
    drawn and a band withheld; drop the deferred list, which turns a subtotal into a score.
    """
    assert tables["activityBoosts"] == recording["special_activity_boosts"]
    for entries in tables["activityBoosts"].values():
        for entry in entries:
            assert {"duty", "action_key", "effect", "status"} <= set(entry)
    assert tables["deferredScoring"] == recording["deferred_scoring_categories"]
    assert tables["deferredScoring"], "an empty deferred list would make the total the score"
    assert tables["almsTableScoring"] == recording["alms_table_scoring"]
    assert tables["almsThresholds"] == {
        str(k): str(v) for k, v in recording["alms_thresholds"].items()}


@pytest.mark.parametrize(
    ("what", "mutate", "says"),
    [
        ("a seat count the tables have no room for",
         lambda r: r["seats"].append(copy.deepcopy(r["seats"][0])) or r["seats"].append(
             copy.deepcopy(r["seats"][0])) or r["seats"].append(copy.deepcopy(r["seats"][0])),
         "two to four"),
        ("one seat, which is not a game",
         lambda r: r.__setitem__("seats", r["seats"][:1]), "two to four"),
        ("the seats out of order",
         lambda r: r["seats"].reverse(), "seat order"),
        ("a disc above the \"1st\" space",
         lambda r: r["seats"][0].__setitem__("alms_position",
                                             r["limits"]["alms_first_place"] + 1),
         "track runs"),
        ("two discs on a space that holds one",
         lambda r: [row.__setitem__("alms_position", r["limits"]["alms_first_place"])
                    for row in r["seats"]],
         "holds one disc"),
        ("more acolytes than the table has spaces",
         lambda r: r["seats"][0].__setitem__("alms_table_acolytes",
                                             r["limits"]["alms_spaces"] + 1),
         "spaces"),
        ("a recording from before the limits block",
         lambda r: r["limits"].pop("alms_first_place"), "among its limits"),
        ("a recording from before the seats",
         lambda r: r.pop("seats"), "predates the fields"),
        ("an activity the wording does not name",
         lambda r: r["special_activity_ids"].append("almoner"), "no name for"),
        ("wording the engine's list does not name",
         lambda r: r["special_activity_ids"].remove("vestry"), "which the engine"),
    ],
)
def test_it_refuses_a_recording_the_tables_cannot_draw(gen, tmp_path, monkeypatch,
                                                       what, mutate, says):
    """EVERY ONE OF THESE DRAWS BEAUTIFULLY AND SAYS SOMETHING FALSE.

    That is the whole argument for refusing at build time: the page has no way to notice a fifth
    seat it has no column for, a disc past the end of a track, or two discs on a space that holds
    one. It would draw them, and a board is believed.

    AND THE MESSAGE NAMES THE FILE AND THE FAULT, because the person who sees it is usually
    re-recording and wants to know which of the two to fix.

    Falsify: clamp instead of refusing; truncate the seat list; drop the disc; pass a recording
    with a missing block straight through to a KeyError, which says where it broke and not what
    is wrong.
    """
    call = _with(gen, tmp_path, monkeypatch, mutate)
    with pytest.raises(SystemExit) as raised:
        call()
    assert says in str(raised.value), (
        "%s was refused with %r, which does not name the fault" % (what, str(raised.value)))


def test_the_page_receives_the_seats_as_json_and_not_as_a_token(gen, tables):
    """THE TOKEN HAS TO FILL. A template token left in the output is a page that renders and
    lies -- the board would open with `var SEATS = __SEATS__;` and die on the first read, which
    is at least loud; the quieter failure is a page built before the token existed.

    AND IT GOES THROUGH THE DRESSING ON ITS WAY IN. The recording is the engine's own spelling,
    and what the three tables read is `dressSeats` of it -- the same function a served game's
    payload goes through. A page handed the raw recording would find no `actingSeat` and no
    activity names on it and would draw empty boxes, which is the quietest failure of the three.

    Falsify: forget the token in the generator; spell it differently in the template; publish the
    object under another name; hand the raw payload to the page undressed.
    """
    page = TMPL.read_text(encoding="utf-8")
    assert "var SEATS = dressSeats(__SEATS__);" in page, (
        "the template does not receive the seats through the dressing, so either seat_tables() "
        "is built and dropped or the page is handed the engine's spelling to draw")
    assert '"__SEATS__"' in (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    # AND IT IS JSON-ABLE, which is the one property json.dumps in the generator needs.
    assert json.loads(json.dumps(tables))["seats"], "the payload does not survive a round trip"


# ---------------------------------------------------------------- the alms table's drawing


@pytest.fixture(scope="module")
def page():
    return TMPL.read_text(encoding="utf-8")


def _draw_alms(page):
    """The body of drawAlmsTable, sliced out of the shipped template."""
    start = page.index("function drawAlmsTable(){")
    end = page.index("function seatsOnAlmsRow(", start)
    return page[start:end]


def test_the_table_is_placed_from_geometry_and_measures_nothing(page):
    """THE ONE OBJECT ON THIS BOARD THAT DOES NOT HAVE TO BE FOUND.

    The building stack is placed by measuring the wheel's rendered cells, because three sliders
    move them. The alms table stands in the empty column to the left of the wheel, where nothing
    else is -- so its rect is geometry's and reading it off the page would be measuring something
    that cannot move.

    AND NO LITERAL EDGE. 44, 55, 160 and 247 are relationships in geometry.py -- the left
    building column widened a gap each side, level with the drawn card row -- and a copy of any
    of them here would go on drawing beautifully after the card row moved.

    Falsify: type any of the four numbers; read the rect off a rendered element; place it from
    the card row's own box, which is the same number by a longer route and still a second owner.
    """
    body = _draw_alms(page)
    assert "GEO.alms" in body, "the table is not placed from geometry's own rect"
    for literal in ("44", "55", "160", "247"):
        assert literal not in body, (
            "drawAlmsTable contains the literal %s; every edge of this box is a relationship "
            "geometry.py already states" % literal)
    assert "getBoundingClientRect" not in body, (
        "the table measures something, and there is nothing it needs to measure")


def test_the_track_s_length_and_its_top_row_come_from_the_engine(page):
    """SEVEN ROWS AND A SPACE ABOVE THEM IS configs/alms.json's ANSWER, NOT THE PAGE'S.

    `max_position` is 6 and the "1st" space is the row above it, which the engine now holds and
    the recording publishes as limits.almsFirstPlace. A page counting to six would draw the right
    track today and the wrong one the day the config changed -- and the "1st" row is the one that
    settles a season, so drawing it from a literal is drawing a rule from memory.

    Falsify: loop from 6; test `n === 7`; draw the cap unconditionally; take the space count from
    the number of seats rather than from the table.
    """
    body = _draw_alms(page)
    assert "L.almsPosition" in body, "the track's length is not the engine's"
    assert "L.almsFirstPlace" in body, "the \"1st\" space's row is not the engine's"
    assert "L.almsSpaces" in body, "the number of acolyte spaces is not the engine's"
    for literal in (" 6;", " 7;", "=== 6", "=== 7", "< 4;", "4; k"):
        assert literal not in body, (
            "drawAlmsTable contains %r, and the track's shape is the config's" % literal)


def test_the_figures_are_the_board_s_own_and_wear_the_class_that_survives(page):
    """`.fig` IS WHAT drawFigures SWEEPS. A figure wearing it is removed on the next render while
    the box it stood in stays -- which is how the hand lost its acolytes once already, and the
    note on `.handfig` in the stylesheet still says so.

    AND THE FIGURE IS THE BOARD'S, NOT A SECOND DRAWING. hoodSvg gives the same three layers a
    tile's acolyte is drawn from; the prototype of this table copied the mask rules because it
    could not reach the board's stylesheet, and a copy living in here would be two drawings of
    one person.

    Falsify: use `.fig`; inline the masks again; size the figure with a literal; take the width
    from anywhere but the drawing's own aspect.
    """
    body = page[page.index("function almsFigure("):page.index("function drawBuildings(")]
    assert "handfig" in body and '"fig"' not in body, (
        "the alms figures wear the class drawFigures sweeps")
    assert "hoodSvg(" in body, "the table draws its own acolyte instead of the board's"
    assert "GEO.alms.figH" in body, "the figure's height is not the published one"
    assert "HOOD.h" in body, (
        "the figure's width is not worked out from the drawing's aspect, so it is a second "
        "number that can disagree with the picture")


def test_every_class_it_adds_is_prefixed(page):
    """THE PROTOTYPE OF THIS TABLE WORE `.art` BY ACCIDENT and arrived with a lit frame around
    its figures. `art`, `nm`, `row`, `full`, `ph`, `sp`, `l`, `i` and `r` are all live on this
    board, and a bare one here is styled by somebody else's rule -- which looks like a drawing
    mistake and is a naming one.

    Falsify: add a bare class to the table; style a bare `.l`, `.i` or `.r` in its block.
    """
    body = _draw_alms(page) + page[page.index("function almsDisc("):
                                   page.index("function drawBuildings(")]
    import re
    classes = set()
    for call in re.findall(r'el\("[a-z]+",\s*("(?:[^"]*)"|null)', body):
        if call == "null":
            continue
        classes.update(call.strip('"').split())
    classes.discard("handfig")
    stray = sorted(c for c in classes if not c.startswith("am-"))
    assert not stray, "drawAlmsTable adds unprefixed classes: %s" % stray

    block = page[page.index("#alms{"):page.index(".bgrid{")]
    for bare in (" .l{", " .i{", " .r{", " .row{", " .art{"):
        assert bare not in block, (
            "the alms table's stylesheet styles a bare %r, which belongs to the board" % bare)


def test_the_render_draws_it(page):
    """A FUNCTION NOTHING CALLS IS A TABLE THAT NEVER APPEARS, and nothing says so.

    Falsify: define it and never call it; call it before the figures, which is harmless today and
    is not what the comment beside the call says.
    """
    assert "  drawAlmsTable();" in page, "the render does not draw the alms table"
    assert page.count("drawAlmsTable();") == 1, (
        "the table is drawn from more than one place, so two renders could disagree")
    # ---- AND IT IS CALLED WHERE THE OTHER TWO ARE, which is what the comment beside it claims.
    call = page.index("  drawAlmsTable();")
    assert page.index("  drawBuildings();") < call < page.index("  placeControlColumn();"), (
        "the call has moved out of the block that says what a render draws")


# ---------------------------------------------------------------- the seat table's drawing


def _draw_seat_table(page):
    start = page.index("function drawSeatTable(){")
    return page[start:page.index("function freeColumnWidth(){", start)]


def test_the_seat_table_hangs_under_the_player_board_in_a_measured_column(page):
    """TWO HALVES, AND ONLY ONE OF THEM CAN BE GEOMETRY'S.

    The column is the room to the LEFT of the 1400-wide module, and how wide that is depends on
    which canvas the board was dropped into -- a build input geometry.py never sees. So the x and
    the width are measured here, and the line the stack starts on comes from geometry.

    AND IT HANGS FROM THE PLAYER BOARD'S FOOT, WHICH IS THE SECOND REVERSAL. It began hung by its
    own foot from the alms table's line; then the round end's panel took that space and it was
    placed by its top, with the player board below it dropping as seats were added. The two have
    changed places: the board is read all turn and this is glanced at, so the board has the place
    nearer the panel and this is the one that hangs.

    Falsify: give it a line of its own again; type the inset or the anchor; read the board's
    rendered rect, which brings the viewport into a number that is not in it.
    """
    body = _draw_seat_table(page)
    assert "top: px(seatTableTop())" in body, (
        "the table's top is not the measured foot of the board above it:\n%s" % body)
    assert "GEO.column.stackY" not in body, (
        "the table stands on the stack's first line, which is the player board's now:\n%s" % body)
    assert "GEO.column.footY" not in body and "GEO.canvas.height" not in body, (
        "the table is hung by its foot, which the panel's arrival reversed:\n%s" % body)
    # THREE READINGS OF THE INSET: the refusal when the column is too narrow to hold anything,
    # the left edge, and the width. A page that typed 16 and 32 into the last two still reads it
    # once for the refusal, so counting is what tells those apart.
    assert body.count("GEO.column.inset") >= 3, (
        "the inset is read %d times, and the left edge and the width are two of the three -- "
        "one of them has been typed" % body.count("GEO.column.inset"))
    assert "bottom:" not in body, (
        "the table is hung by its foot again, so a table with more seats would grow up into "
        "the board it hangs from")
    where = _function(page, "seatTableTop")
    assert "GEO.column.stackY" in where and "offsetHeight" in where, (
        "the table's top is not the stack's start plus the board's own height:\n%s" % where)
    assert "GEO.column.stackGap" in where, (
        "the air under the board is typed rather than stated:\n%s" % where)
    assert "getBoundingClientRect" not in body and "getBoundingClientRect" not in where, (
        "the table reads a rendered rect, which brings the viewport into a board coordinate")
    for literal in ("302", "318", "377", "607", "16)", "639"):
        assert literal not in body and literal not in where, (
            "the seat table's placing contains the literal %s, and the column's numbers are "
            "either geometry's or measured" % literal)


def test_the_free_column_is_measured_in_one_place(page):
    """FOUR COPIES OF ONE MEASUREMENT IS FOUR CHANCES TO DISAGREE about where the canvas begins.

    The expression `stageBox().w - GEO.canvas.width` was written out four times before this: the
    wordmark's placement, the overflow counter's fair ground, the overhang report's left edge,
    and the two tables that stand in that column. They are one function now.

    Falsify: write the expression out again anywhere; give the helper a second definition.
    """
    assert page.count("stageBox().w - GEO.canvas.width") == 1, (
        "the free column is measured in %d places"
        % page.count("stageBox().w - GEO.canvas.width"))
    assert page.count("function freeColumnWidth(){") == 1
    assert page.count("freeColumnWidth()") >= 4, (
        "the helper has fewer readers than the expression had copies, so something still "
        "measures the column its own way")


def test_the_points_column_admits_what_is_not_in_it(page):
    """A COLUMN CALLED POINTS WITH NO NOTE READS AS A FINAL SCORE.

    score_breakdown implements five categories and names four it does not -- Pilgrim Trails,
    Pilgrimage Sites, Cardinal Favours, and road/shrine/market-port placement. A scoreboard that
    showed the total and said nothing would be stating a score that is a subtotal, which is the
    one thing a scoreboard must not do.

    Falsify: drop the title; build it from a list typed here rather than the engine's own.
    """
    body = _draw_seat_table(page)
    assert "SEATS.deferredScoring" in body, (
        "the Points column does not read the engine's list of what it has left out")
    assert "not counted yet" in body


def test_a_row_chooses_whose_board_is_drawn(page):
    """THIS TABLE WAS BUILT WITH NO CONTROL AT ALL, AND THAT WAS THE WRONG CALL.

    The argument was that a row which could be pressed and changed nothing would be a control
    that lies -- true while the player board could only ever draw the acting seat, and not true
    once it can draw any of them. The press changes something, so it earns its cursor: the lit
    row is the seat whose board is drawn, and pressing another draws theirs.

    AND ONLY TWO THINGS ARE REDRAWN. A full render would rebuild the wheel and every figure on
    it to move one highlight.

    Falsify: light the acting row rather than the viewed one, which stops the press showing; put
    the handler on the header row too; call render(), which redraws the board to move a
    highlight; leave the cursor off a row that answers.
    """
    body = _draw_seat_table(page)
    # ASKED WITH THE `=` ON IT. `"tr.onclick" in body` passes against `tr.onclickX`, which is a
    # handler nothing ever calls -- a mutation of exactly that shape survived the first version.
    import re
    assert re.search(r"\btr\.onclick\s*=", body), (
        "a row cannot be pressed, and the board below can draw any seat")
    # THROUGH THE ONE FUNCTION THAT TAKES A LOOK, and not by writing the field here. `lookAtSeat`
    # also remembers whose turn the look was taken during, which is what ends it when the turn
    # moves on -- see test_the_board_follows_the_turn_again_once_the_turn_moves. Written inline,
    # that memory was somewhere no guard could reach.
    assert "lookAtSeat(row.seat)" in body, "pressing a row does not choose that seat"
    assert "drawSeatTable();" in body and "drawPlayerBoard();" in body, (
        "the press does not redraw the two things that depend on it")
    assert "render()" not in body, (
        "the press redraws the whole board, wheel and all, to move one highlight")
    assert "st-viewed" in body and "row.seat === viewed" in body, (
        "the lit row is not the one whose board is drawn, so the press shows nothing")

    # ---- THE HEADER ROW IS NOT ONE OF THEM. It is built in the same loop's neighbourhood and
    # carries no class, which is what keeps the cursor and the handler off it.
    block = page[page.index("#seats{"):page.index("/* ---- the alms table")]
    assert "#seats .st-row{cursor:pointer}" in block, (
        "the rows that answer the pointer do not say so")
    assert "#seats tbody" not in block, (
        "the rows are selected through a tbody the DOM never inserted -- appendChild onto a "
        "<table> makes no implicit tbody, so the rule would match nothing")


def test_the_board_follows_the_turn_until_somebody_chooses(page):
    """NULL MEANS "WHOEVER IS ACTING" AND NOT A SEAT NUMBER.

    A default of 0 would open every recording on seat one's board even when another seat is
    acting, and a choice remembered as a number would survive into a recording that has no such
    seat -- a four-seat choice loaded against a two-seat game draws nothing at all.

    Falsify: default to seat zero; keep the choice when it names no seat; reset the choice on
    every redraw, which makes the press stick for one frame.
    """
    chooser = page[page.index("var VIEWED_SEAT = null;"):page.index("// THE SEAT TABLE,")]
    assert "VIEWED_SEAT == null) return SEATS.actingSeat" in chooser, (
        "the board does not follow the acting seat before a choice is made")
    assert "SEATS.seats[VIEWED_SEAT] ? VIEWED_SEAT : SEATS.actingSeat" in chooser, (
        "a choice that no longer names a seat is kept, and the board draws nothing")


def test_the_board_says_whether_you_are_looking_or_playing(page):
    """LOOKING AT AN OPPONENT'S BOARD IS A NORMAL THING TO DO and it must not read as though it
    were yours to play. The line says which it is and names who is actually playing, so the way
    back is obvious.

    AND THE HALF THAT IS NOT SAID IN WORDS. On the board that IS playing there is no line at
    all: the cube beside the name is lit and half again its size, which says it already, and a
    word repeating it is a second place to read one fact. The other half stays, because it is
    the half the cube cannot carry -- on somebody else's board the cube is their colour and
    unlit, which is a thing you have to already know how to read.

    Falsify: say "playing" whatever is drawn; put the word back beside the lit cube; drop the
    name of the seat that is; decide it from the viewed seat's own index rather than from what
    the engine says is acting.
    """
    body = _draw_player_board(page)
    assert "seat.acting" in body, (
        "the board decides what to say from something other than the engine's acting flag")
    assert "looking" in body, (
        "the board no longer says when it is being looked at rather than played")
    assert "SEATS.actingSeat" in body, (
        "the line does not name the seat that is actually playing")
    # ---- AND THE LINE IS BUILT ONLY WHERE IT IS NEEDED, rather than built always and filled
    # with one word or the other. An empty span beside the cube is still a span, and the next
    # person to reach for it finds a line that exists and says nothing.
    assert "if (!seat.acting){" in body, (
        "the board builds its line whatever is drawn:\n%s" % body)
    at_sub = body.index('el("span", "pm-sub"')
    at_if = body.index("if (!seat.acting){")
    assert at_if < at_sub, (
        "the line is built before the board asks whether it is wanted")
    assert '"\u00b7 playing"' not in body and "· playing" not in body, (
        "the word is back beside the lit cube, which already says it")


def test_every_class_the_seat_table_adds_is_prefixed(page):
    """`w`, `fp` and a bare `i` are all plausible names here and two of them are taken on this
    board. The alms table's prototype wore `.art` by accident and arrived with a lit frame round
    its figures; this is the same guard, asked of the stylesheet rather than of the JS, because
    the stylesheet is where a bare name does its damage.

    ASKED BOTH WAYS. Every class the table's own block defines is prefixed, and every class the
    function names is one the block defines -- so neither a bare selector nor a class with no
    rule behind it can pass.

    Falsify: style a bare `.w`; name a class in the JS that the block does not define; drop the
    prefix from one of them.
    """
    import re
    block = page[page.index("#seats{"):page.index("/* ---- the alms table")]
    defined = set(re.findall(r'\.([A-Za-z][\w-]*)', block))
    assert defined, "the seat table's stylesheet defines no classes at all"
    stray = sorted(c for c in defined if not c.startswith("st-"))
    assert not stray, (
        "the seat table's stylesheet styles unprefixed classes, which belong to the board: %s"
        % stray)

    body = _draw_seat_table(page)
    used = {m for m in re.findall(r'"(st-[\w-]+)"', body)}
    assert used, "drawSeatTable names no classes, so the block below is styling nothing"
    unknown = sorted(used - defined)
    assert not unknown, (
        "drawSeatTable names classes the stylesheet does not define: %s" % unknown)


# ---------------------------------------------------------------- the player board's drawing


def _draw_player_board(page):
    """Everything that draws the player board, however many functions that is today.

    IT USED TO BE ONE FUNCTION AND A SLICE OF THE FILE BETWEEN TWO NAMES. The column is four
    drawings now -- a head, the pools, the stores and the activities, picked between by
    drawPlayerBoard -- and a guard that cared about "what the player board draws" cared about
    all of them before the split as well. Named rather than sliced, so the next section to
    move out is one line here instead of eleven guards reading an index.
    """
    out = []
    for name in ("drawPlayerBoard", "drawBoardHead", "drawBoardPools", "drawBoardStores",
                 "drawBoardActivities", "allocCell"):
        at = page.index("function %s(" % name)
        depth, end = 0, at
        for end in range(page.index("{", at), len(page)):
            if page[end] == "{":
                depth += 1
            elif page[end] == "}":
                depth -= 1
                if depth == 0:
                    break
        out.append(page[at:end + 1])
    # AND THE PAYMENTS, which are a list beside the drawings rather than lines inside one.
    at = page.index("var PAYMENTS = [")
    out.append(page[at:page.index("];", at) + 2])
    return "\n".join(out)


def _pool_figures(page):
    start = page.index("function poolFigures(")
    return page[start:page.index("// THE SEAT TABLE,", start)]


def test_the_player_board_stands_on_the_line_under_the_panel(page):
    """THE BOARD HAS ONE LINE AT EVERY TABLE, and the seat table is what moves.

    IT USED TO STAND ON THE SEAT TABLE'S FOOT, measured, because the table stood above it and a
    four-seat table pushed it down. Before that it stood on the building stack's first site. It
    stands on the line geometry states now -- one gap under the panel -- and the table hangs
    from ITS foot, so the thing a player reads all turn does not move when a seat is added.

    AND IT PUTS THE TABLE BACK UNDER ITSELF EVERY TIME IT IS DRAWN. The board is redrawn far more
    often than the table -- a press on a store, a question a card opens -- and any of those can
    change its height. A board that left that to its callers would leave the table standing
    where the old board ended.

    Falsify: measure the table again to place the board; type 377; let a redraw of the board
    leave the table where it was.
    """
    body = _draw_player_board(page)
    assert "top: px(playerBoardTop())" in body, (
        "the board's top is not the one function that says where it is:\n%s" % body)
    assert "GEO.column.boardY" not in body, "the board still stands on the building stack"
    where = _function(page, "playerBoardTop")
    assert "GEO.column.stackY" in where, (
        "the board's top is not the line geometry states for the stack:\n%s" % where)
    assert "offsetHeight" not in where and "seats" not in where, (
        "the board is placed by measuring the seat table, which hangs from the board now -- "
        "each would be waiting on the other:\n%s" % where)
    assert "377" not in body and "377" not in where, "the anchor is typed into the page"
    assert "getBoundingClientRect" not in body and "getBoundingClientRect" not in where, (
        "the board reads a rendered rect, which brings the viewport into a board coordinate")

    stub = "\n".join([
        "var GEO = {column: {stackY: 377, stackGap: 16}};",
        "var BOARD = null, TABLE = null;",
        "var document = {getElementById: function(id){"
        "  return id === 'mine' ? BOARD : id === 'seats' ? TABLE : null; }};",
        "function px(v){ return v + 'px'; }",
        _function(page, "playerBoardTop"),
        _function(page, "seatTableTop"),
        _function(page, "placeSeatTable"),
        "function at(board, table){"
        "  BOARD = board === null ? null : {offsetHeight: board};"
        "  TABLE = table ? {style: {top: 'unplaced'}} : null;"
        "  placeSeatTable();"
        "  return {board: playerBoardTop(), table: seatTableTop(),"
        "          moved: TABLE ? TABLE.style.top : null}; }",
    ])
    got = _node(stub, "({short: at(357, true), tall: at(380, true), none: at(null, true),"
                      "  bare: at(357, false)})")
    assert got["short"]["board"] == got["tall"]["board"] == got["none"]["board"] == 377, (
        "the board's top moved with something: %s" % got)
    assert got["short"]["table"] == 377 + 357 + 16, (
        "the table is not one gap under a 357 board: %s" % got["short"])
    assert got["tall"]["table"] == 377 + 380 + 16, (
        "a taller board did not push the table down: %s" % got["tall"])
    assert got["none"]["table"] == 377, (
        "with no board drawn the table starts somewhere other than the stack's line: %s"
        % got["none"])
    assert got["short"]["moved"] == "750px" and got["tall"]["moved"] == "773px", (
        "placing did not move the table that was standing: %s" % got)
    assert got["bare"]["moved"] is None, "placing a table that is not there invented one"

    # AND THE BOARD CALLS IT, LAST, so the height it measures is the height that was just drawn.
    draw = _function(page, "drawPlayerBoard")
    assert draw.rstrip().rstrip("}").rstrip().endswith("placeSeatTable();"), (
        "drawPlayerBoard does not end by putting the seat table back under itself:\n%s"
        % draw[-300:])


def test_a_render_draws_the_board_before_the_table_that_hangs_from_it(page):
    """Falsified by a table placed against a board that has not been drawn yet.

    THE ORDER IS THE DEPENDENCY. The seat table's top is the board's foot, so wherever both are
    drawn the board goes first; drawn the other way round the table would be placed against
    whatever board was standing before -- the last seat looked at, or none.

    Falsify: swap the two calls in the render or in the row's own press.
    """
    for first, second in re.findall(r"(draw(?:PlayerBoard|SeatTable))\(\);\s*\n\s*"
                                    r"(draw(?:PlayerBoard|SeatTable))\(\);", page):
        assert (first, second) == ("drawPlayerBoard", "drawSeatTable"), (
            "the page draws %s and then %s, so the table is placed before the board it hangs "
            "from is there" % (first, second))
    assert len(re.findall(r"drawPlayerBoard\(\);\s*\n\s*drawSeatTable\(\);", page)) >= 2, (
        "the render and the seat row's press no longer both draw the pair together")


def _function(text, name):
    """One whole `function NAME(...){...}` from the template, by matching its braces."""
    head = "function %s(" % name
    assert text.count(head) == 1, "%s is declared %d times" % (name, text.count(head))
    i = text.index(head)
    j = text.index("{", i)
    depth = 0
    while True:
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
        j += 1


def _node(prelude, expression):
    if shutil.which("node") is None:                                  # pragma: no cover
        pytest.skip("node is not installed")
    script = "%s\nprocess.stdout.write(JSON.stringify(%s));\n" % (prelude, expression)
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


# A DOM SMALL ENOUGH TO RUN THE TWO FUNCTIONS WHOSE ANSWERS ARE ARITHMETIC. Both are read as
# text by the guards above, and text can be fooled: a chip left in a dead branch still reads as
# a chip, and `shown = count` still contains the words "count > room". So these two are RUN.
_STUB = """
var NODES = [];
function el(tag, cls, css, parent){
  var n = {tag: tag, cls: cls || "", style: {}, kids: [], text: ""};
  if (css) for (var k in css) n.style[k] = css[k];
  if (parent && parent.kids) parent.kids.push(n);
  NODES.push(n);
  Object.defineProperty(n, "textContent", {set: function(v){ this.text = String(v); },
                                           get: function(){ return this.text; }});
  Object.defineProperty(n, "innerHTML", {set: function(){}, get: function(){ return ""; }});
  return n;
}
function px(v){ return v + "px"; }
function hoodSvg(){ return ""; }
var HOOD = {h: 1.2037, step: 0.3, order: ["green", "blue", "rose", "gold"],
            swatch: {green: "#8fae6a"}};
function host(){ return {kids: [], style: {}}; }
function counts(h){
  var figs = h.kids.filter(function(n){ return n.cls === "handfig"; }).length;
  var tag = h.kids.filter(function(n){ return n.cls === "ftag"; })[0];
  return {figs: figs, tag: tag ? tag.text : null, width: h.style.width};
}
"""


def test_the_pool_draws_what_fits_and_chips_the_rest(page, geo_dict):
    """RUN, NOT READ. The guard below this one reads poolFigures as text, and text can be fooled:
    `shown = count` still contains the words "count > room", and a chip left in a branch nothing
    reaches still reads as a chip. A mutation of exactly that shape survived the text guard.

    THE RULE IS THE WHEEL'S. A pool draws what the box holds; past that, the last place becomes
    a `+N` chip standing in for itself and everything after it -- so the numbers on screen always
    add up to the count, which is the property a reader checks without thinking.

    Falsify: draw every figure and let the box overflow; drop the extras; count the chip as one
    of the figures it replaced; chip a pool that fits exactly.
    """
    out = _node(_STUB + "var GEO = %s;\n" % json.dumps(geo_dict)
                + _function(page, "poolFigures"),
                "[[0,5],[4,5],[5,5],[6,5],[12,5],[8,8]].map(function(q){"
                "  var h = host(); poolFigures(h, q[0], q[1], 'green');"
                "  return [q[0], q[1], counts(h)]; })")
    for count, room, got in out:
        shown = got["figs"]
        extra = int(got["tag"][1:]) if got["tag"] else 0
        assert shown + extra == count, (
            "a pool of %d in a box of %d draws %d and says +%d, which does not add up"
            % (count, room, shown, extra))
        assert shown <= room, (
            "a pool of %d draws %d figures in a box that holds %d" % (count, shown, room))
        if count <= room:
            assert got["tag"] is None, (
                "a pool of %d fits a box of %d and was chipped anyway" % (count, room))
        else:
            assert got["tag"] is not None, (
                "a pool of %d in a box of %d dropped %d figures silently"
                % (count, room, count - shown))

    # ---- AND THE BOX IS ONE WIDTH WHATEVER IT HOLDS, so a pool does not jump as people leave.
    widths = {q[1]: q[2]["width"] for q in out}
    assert len({w for r, w in widths.items() if r == 5}) == 1


def test_the_slot_pips_say_which_kind_holds_each_slot(page):
    """RUN, FOR THE SAME REASON. `if (false) return " pm-donated"` still reads as a page that
    knows about donated buildings, and that mutation survived the text guard.

    A DONATED BUILDING KEEPS ITS SLOT. Three fills against one limit: the engine counts active
    buildings, donated buildings and favour tiles alike, and a page that freed the donated ones
    would offer a seventh slot the engine refuses.

    Falsify: free the donated slots; drop the favour tiles; let the kinds overlap.
    """
    seat = {"slots": {"active": ["a", "b"], "donated": ["c"], "favours": 1}}
    out = _node(_STUB + _function(page, "slotKind"),
                "[0,1,2,3,4,5].map(function(k){ return slotKind(%s, k); })" % json.dumps(seat))
    # pm-built AND NOT pm-active, WHICH IS A RENAME WORTH THE CHANGE HERE. `active` is the
    # recording's field name -- player_board_slots.active_buildings -- and says nothing about
    # what put the building there. CONSTRUCTING is what takes the slot; hiring takes none.
    assert out == [" pm-built", " pm-built", " pm-donated", " pm-favour", "", ""], (
        "two constructed, one donated and one favour fill six slots as %s" % out)


def test_the_two_pools_have_no_ceiling_and_the_chip_carries_the_rest(page):
    """NOTHING IN THE ENGINE CAPS THE VILLAGE OR THE ABBEY. Workforce refuses a negative count
    and nothing else, and the recording publishes null for both -- so a box drawn to a fixed
    count is a layout's guess wearing a rule's clothes, and buildings that ordain serfs walk
    straight past it.

    THE BOX IS A WIDTH AND THE CHIP IS THE ANSWER BEYOND IT, which is the wheel's own answer to
    "there are more of these than fit" rather than a second one: the last place in the box
    becomes a `+N` in the seat's colour, exactly as drawFigures gives up its deepest row.

    Falsify: draw every figure and let the box overflow; drop the extras silently, which is the
    same picture with a different lie; use a chip of this table's own invention; count the chip
    as one of the figures it replaced.
    """
    body = _pool_figures(page)
    assert "GEO.column.poolFigures" in _draw_player_board(page), (
        "the pools are not drawn to the published widths")
    assert '"ftag"' in body, "the overflow is not the board's own chip"
    assert "count > room" in body, "nothing in the pool asks whether the figures fit"
    assert "count - shown" in body, (
        "the chip does not count the figures it stands in for, so a pool of twelve in a box of "
        "five would say +7 where the eye can see only four standing")
    # ---- AND THE WIDTH CARRIES THE BORDER AND THE PADDING, which is what border-box means.
    # Rounding the figure's width down and forgetting the border left the box short of what it
    # claims to hold, which is invisible: flex items overflow symmetrically.
    assert "HOOD.h" in body and "Math.ceil" in body, (
        "the box's width is not worked out from the figure's own width")


def test_the_resources_start_on_the_line_trade_routes_starts_on(page):
    """The four counters sit nine lower than the row they share, and the header gives the nine back.

    BOTH COLUMNS BEGIN AT THE TOP OF THE GRID ROW, which is why they did not line up. The side
    block's first row is 34 tall with 14/17.5 type centred in it, so its letters begin 9.2 below
    the row's top while an icon begins at the top exactly -- measured in the page rather than
    reasoned from the metrics, and nine closes it to within a third of a pixel.

    AND THE PANEL MAY NOT GROW FOR IT. A margin on the cells grows the grid row, and a grown row
    pushes SPECIAL ACTIVITIES and the panel's own bottom edge down with it. `.pm-acth` gives up
    exactly what the cells take, so the panel is the height it was. That the two numbers ADD to
    the 14 that margin used to be is the part a text can hold, and it is the part that breaks
    silently: tuning either number alone moves the panel and nothing says so.

    Falsify: drop the cells' margin; change either number without the other.
    """
    import re

    cells = re.search(r"#mine \.pm-r\{([^}]*)\}", page)
    assert cells, "the resource cell's own rule is gone"
    took = re.search(r"margin-top:(\d+)px", cells.group(1))
    assert took, (
        "the resource cells no longer drop to meet the Trade routes line:\n%s" % cells.group(1))

    header = re.search(r"#mine \.pm-acth\{[^}]*?margin:(\d+)px 0 (\d+)px", page, re.S)
    assert header, "the activities header's margin is no longer a plain three-value shorthand"

    taken, gave = int(took.group(1)), int(header.group(1))
    assert taken == 9, "the drop is %dpx, where the T begins 9.2 below the icon top" % taken
    assert taken + gave == 14, (
        "the cells take %dpx and the header gives back %dpx, so the panel moves by %dpx -- these "
        "two have to add to the 14 that margin was" % (taken, gave, taken + gave - 14))


def test_the_ceilings_beside_the_counters_are_the_engine_s(page):
    """WHICH RESOURCES ARE CAPPED IS A RULE AND THE PAGE STATES IT RATHER THAN DECIDING IT.

    round_end.py loses wheat and stone above six at round end and leaves silver alone. The
    recording publishes them, with null for the uncapped one -- so the infinity sign beside
    silver is a rule being stated.

    AND PIETY PRINTS NO CEILING, THOUGH configs/piety.json GIVES IT ONE. A store's "(<=6)" warns
    that the end of the round will TAKE the excess away; nothing takes piety off you for reaching
    its ceiling. Printed in the same place in the same form it said the same thing about a
    different rule, so it is omitted rather than given a second form.

    AND "NO CEILING CLAIMED" IS NOT "A CEILING OF NONE". `null` is the recording's answer for
    silver and prints the infinity sign; piety simply carries no entry. The page asks for
    `undefined` exactly and compares the rest with `=== null`, because `== null` would swallow
    the difference and print infinity beside piety.

    AND THE PROTOTYPE'S NOTE SAID THE OPPOSITE: "nothing in pilgrim/model/resources.py or in the
    configs caps wheat or stone ... these ceilings are the designer's and are not yet the
    engine's". That was true when it was written and had stopped being true by the time it was
    ported.

    Falsify: type the sixes; print nothing for silver; print a ceiling beside piety; read the
    caps off anything but the recording; compare with `== null` and give piety an infinity sign.
    """
    body = _draw_player_board(page)
    assert "L.resources.wheat" in body and "L.resources.stone" in body, (
        "the wheat and stone ceilings are not the engine's")
    assert "L.resources.silver" in body, "silver's uncapped answer is not the engine's"
    assert "L.piety" not in body, (
        "piety prints a ceiling again, which says a store's round-end rule about a number no "
        "round end touches")
    assert "\\u221e" in body, "nothing says silver is uncapped"
    assert "store[3] !== undefined" in body, (
        "the counters no longer tell a ceiling that was not given from one that is none")
    assert "store[3] === null" in body and "store[3] == null" not in body, (
        "the infinity test is loose, so a counter with no ceiling at all prints one")
    for literal in ("\u22646", "(<=6)", "<=6"):
        assert literal not in body, "a ceiling is typed into the page: %r" % literal


def test_the_slot_pips_are_three_kinds_against_one_limit(page):
    """A DONATED BUILDING KEEPS ITS SLOT, which is why there are three fills and not two. The
    engine counts active buildings, donated buildings and cardinal favour tiles alike against
    one limit, and a page that freed the donated ones would offer a seventh slot the engine
    refuses.

    Falsify: count only the active buildings; drop the favour tiles; take the limit from the
    page rather than the recording.
    """
    body = _draw_player_board(page) + page[page.index("function slotKind("):
                                           page.index("// A ROW OF FIGURES")]
    assert "L.slots" in body, "the number of pips is not the engine's limit"
    for kind in ("pm-built", "pm-donated", "pm-favour"):
        assert kind in body, "the pips do not distinguish %s" % kind
    assert "seat.slots.favours" in body, "the favour tiles do not take a slot"
    assert "6" not in _draw_player_board(page).split("L.slots")[0][-40:], (
        "the slot limit is typed beside the loop that reads it")


def test_one_board_is_drawn_and_it_opens_on_the_acting_seat(page):
    """SHOWING ALL FOUR WAS TRIED AND IS THE WRONG TRADE: three quarters of it is information
    about somebody else's engine that the seat table already summarises, and the repetition --
    not the space -- is what made it unreadable.

    ONE BOARD, AND WHOSE IS A CHOICE NOW. It was hard-wired to the acting seat, which is why the
    seat table had no control; the table chooses it and the board opens on the acting seat until
    it does. So what this asks is that there is still exactly ONE board, and that the seat it
    draws comes from viewedSeat() rather than from a number.

    Falsify: draw a board per seat; read SEATS.actingSeat directly again, which takes the choice
    away without removing the control that appears to make it.
    """
    body = _draw_player_board(page)
    assert "SEATS.seats[viewedSeat()]" in body, (
        "the drawn board is not the one the seat table chose")
    assert body.count('box.id = "mine"') == 1, "more than one board is drawn"


def test_a_disc_is_as_big_as_its_row_can_hold_at_every_table(page, geo_dict):
    """FOUR SEATS CAN SHARE ONE ROW, and the box they share is sized for exactly four.

    IT WAS ONE NUMBER FOR EVERY TABLE. Twelve is what four discs and three gaps fit in, and it was
    what two seats got as well -- two small discs and half an empty box. Asked for bigger, and the
    room is there: the box keeps its width whatever the table is, because a row that narrowed with
    the table would move the arrow at its end from game to game.

    SO THE SIZE IS A FACT ABOUT THE GAME. The box divided between the seats actually at the table,
    stopped at the row's height less the margin geometry names -- a disc taller than its row is
    clipped by it, and one exactly as tall touches the border top and bottom and reads as a bar.

    AND FOUR IS STILL THE TIGHT CASE, which is why it is checked to the pixel: at four the row is
    full and there is nothing left to see by eye.

    Falsify: fix the size again; let it exceed the row; let four overflow the box; let a fifth
    seat through the build.
    """
    R = geo_dict["alms"]
    sizes = _node(_function(page, "almsDiscSize") + "\nvar R = %s;" % json.dumps(R),
                  "([2, 3, 4].map(function(n){ return almsDiscSize(R, n); }))")
    for seats, disc in zip((2, 3, 4), sizes):
        assert disc >= 1, "a disc at %d seats comes out at %d" % (seats, disc)
        assert disc <= R["rowH"] - R["discMargin"] * 2, (
            "a disc at %d seats is %d in a row %d tall with a %d margin"
            % (seats, disc, R["rowH"], R["discMargin"]))
        wide = seats * disc + (seats - 1) * R["discGap"]
        assert wide <= R["discsW"], (
            "%d discs of %d with %dpx gaps come to %d in a box %d wide"
            % (seats, disc, R["discGap"], wide, R["discsW"]))
    # ---- A SMALLER TABLE GETS A BIGGER DISC, which is the whole of what was asked for.
    assert sizes[0] > sizes[2], (
        "two seats get %d and four get %d, so the room a small table has is still going unused"
        % (sizes[0], sizes[2]))
    # ---- AND AT FOUR THE BOX IS FULL TO THE PIXEL.
    assert 4 * sizes[2] + 3 * R["discGap"] == R["discsW"], (
        "four discs of %d leave %d of the box unused"
        % (sizes[2], R["discsW"] - (4 * sizes[2] + 3 * R["discGap"])))

    # ---- AND THE STYLESHEET TAKES ITS SIZE FROM THAT RATHER THAN FROM A NUMBER OF ITS OWN.
    block = page[page.index("/* ---- the alms table"):page.index(".bgrid{")]
    for rule, prop in ((".am-disc{", "var(--am-disc)"), (".am-discs{", "var(--am-discs-w)"),
                       (".am-dot{", "var(--am-disc)")):
        where = block.index(rule)
        said = block[where:block.index("}", where)]
        assert prop in said, "%s no longer takes its size from the board: %s" % (rule, said)

    # ---- AND THE BUILD WILL NOT HAND IT A FIFTH. The two halves of this are in different files
    # and neither is any use alone.
    gen_src = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    assert "2 <= len(seats) <= 4" in gen_src, (
        "the build no longer holds the seat count to four, so the row above can overflow")


def test_the_slot_pips_say_what_takes_a_slot_and_what_shape_it_is(page):
    """THREE THINGS TAKE A SLOT AND ONE OF THEM IS NOT A BUILDING.

    Constructing takes a slot -- buildings.py refuses with "No available player-board slot for
    constructing a building" -- and a DONATED building keeps the one it took. HIRING TAKES NONE:
    the engine tracks hires in BuildingHireTurnContext, which carries a tuple of ids and nothing
    else, so a hired building is a marked card in the stack and nothing on this board at all.

    AND THE FAVOUR IS A DISC. A constructed building and a donated one are both buildings, so
    both are squares and the colour says which; a cardinal favour is a different kind of thing in
    the same slot, so it takes a different shape rather than a third colour of the same one. The
    first port of this made all three squares and lost that.

    Falsify: draw the favour as a square; give the donated one the seat's colour, which hides the
    difference that costs a slot; reorder the kinds so a pip stops lining up with its name;
    count hires among them.
    """
    import re
    block = page[page.index("#mine .pm-pips{"):page.index("#mine .pm-r{")]
    radius = dict(re.findall(r"#mine \.pm-pip\.(pm-\w+)\{[^}]*border-radius:(\S+?)[;}]", block))
    base = re.search(r"#mine \.pm-pip\{[^}]*border-radius:(\S+?)[;}]", block)
    assert base, "the pip's own shape is no longer declared here"
    assert "pm-favour" in radius and radius["pm-favour"] != base.group(1), (
        "the cardinal favour is drawn in the pips' own shape, so nothing tells it from a "
        "building: %s against the base %s" % (radius.get("pm-favour"), base.group(1)))
    assert int(radius["pm-favour"].rstrip("px")) > 100, (
        "the favour's corner is %s, which is a rounded square and not a disc"
        % radius["pm-favour"])
    for kind in ("pm-built", "pm-donated"):
        assert kind not in radius or radius[kind] == base.group(1), (
            "%s is no longer the pips' own shape, so the two buildings read as two kinds of "
            "thing" % kind)

    fills = dict(re.findall(r"#mine \.pm-pip\.(pm-\w+)\{background:(\S+?)[;}]", block))
    assert fills.get("pm-built") == "var(--pm-seat)", (
        "a constructed building is not drawn in the seat's own colour: %r" % fills.get("pm-built"))
    assert fills.get("pm-donated") not in (None, "var(--pm-seat)"), (
        "a donated building is drawn in the seat's colour, so the slot it still holds looks "
        "like one the player can use")

    # ---- AND THE ORDER, which is the order the names under the pips are listed in.
    kinds = page[page.index("function slotKind("):page.index("// A ROW OF FIGURES")]
    assert kinds.index("pm-built") < kinds.index("pm-donated") < kinds.index("pm-favour"), (
        "the pips are filled in another order than the names beneath them are listed")
    assert "hired" not in kinds, "a hired building is being counted against a slot"


def test_the_village_is_not_drawn_in_the_seat_s_own_colour(page):
    """A SERF IS NOT AN ACOLYTE, AND THE BOARD MUST NOT SAY IT IS.

    The village holds serfs and the abbey holds this seat's acolytes; Ordination is what turns
    one into the other. Drawing both in the seat's robe would say a player with eight serfs and
    three acolytes has eleven acolytes -- a count the seat table, the wheel and the score all
    disagree with, and nothing on screen would show which was wrong.

    HOOD.dummy IS THE BOARD'S OWN NEUTRAL FIGURE and is reused rather than a fifth colour being
    invented. The two never share a frame -- the dummies stand on the wheel -- so there is
    nothing for the borrowed colour to be confused with.

    Falsify: draw the village in the seat's robe; draw the abbey in the neutral one, which is the
    same error pointing the other way; give the pools one colour between them.
    """
    body = _draw_player_board(page)
    village = body[body.index('["Village"'):body.index('["Abbey"')]
    abbey = body[body.index('["Abbey"'):body.index(".forEach(function(pool)")]
    assert "HOOD.dummy" in village, (
        "the village is drawn in a seat's colour, which says its serfs are acolytes")
    assert "HOOD.order[seat.seat]" in abbey, (
        "the abbey is not drawn in this seat's own colour")
    assert "HOOD.dummy" not in abbey, "the abbey is drawn in the neutral figure's colour"


def test_the_two_rows_of_six_are_one_grid(page):
    """THE COUNTERS STAND ON THE ACTIVITIES' COLUMNS, which is what makes Piety sit over Stone
    Mason and Silver over Vestry. Two rows each flexing to their own contents drift apart the
    moment a name wraps or a number gains a digit -- which is what they did.

    AND THE ABBEY HANGS ON THE RIGHT EDGE, which is Vestry's: the pools are spread to the
    panel's content box, so the last activity column and the abbey end on one line without
    either row knowing about the other.

    Falsify: flex either row; give the resources four columns of their own; left-align the
    pools, which puts the abbey wherever the village's width leaves it.
    """
    block = page[page.index("#mine{"):page.index("/* ---- the seat table")]

    def rule(selector):
        start = block.index(selector)
        return block[start:block.index("}", start)]

    for row in ("#mine .pm-res{", "#mine .pm-acts{"):
        assert "grid-template-columns:repeat(6,1fr)" in rule(row), (
            "%s is not on the six-column grid: %s" % (row, rule(row)))
    assert "grid-column:1 / span 2" in rule("#mine .pm-side{"), (
        "the two one-line facts do not take the columns the resources leave empty")
    pools = rule("#mine .pm-pools{")
    assert "justify-content:space-between" in pools and "width:100%" in pools, (
        "the pools are not spread to the panel, so the abbey does not end on Vestry's edge")
    assert "text-align:center" in rule("#mine .pm-lab{"), (
        "the pool labels are not centred over the frames they name")


def test_neither_one_line_fact_is_in_a_box(page):
    """A BOX DRAWN ABOUT ONE LINE OF TYPE READS AS A THING TO PRESS, and these are two facts in
    a row of facts -- the trade route count and the slot pips, standing in the columns the four
    resources leave empty. Nothing else on this panel frames a single line either.

    Falsify: frame either of them; give them a background, which is the same claim in a quieter
    form.
    """
    block = page[page.index("#mine{"):page.index("/* ---- the seat table")]
    for name in ("#mine .pm-rt{", "#mine .pm-side > div{"):
        start = block.index(name)
        body = block[start:block.index("}", start)]
        assert "border:" not in body and "background:" not in body, (
            "%s draws a frame or a fill round one line of type: %s" % (name, body))


def test_the_seat_swatches_are_off_the_panel_s_edge(page):
    """A SWATCH ON THE CONTENT EDGE READS AS THE START OF THE FRAME rather than the start of a
    row, and the eye loses which colour belongs to which name.

    THE HEADER MOVES WITH IT, so "Seat" and the swatches stay on one line -- insetting only the
    cells would leave the heading hanging to the left of its own column.

    Falsify: inset the cells and not the heading; move the swatch with a margin, which shifts the
    colour and leaves the name where it was.
    """
    block = page[page.index("#seats{"):page.index("/* ---- the alms table")]
    for selector in ("#seats th.st-w{", "#seats td.st-w{"):
        start = block.index(selector)
        rule = block[start:block.index("}", start)]
        assert "padding-left:" in rule, (
            "%s is not inset, so its swatch sits on the panel's edge: %s" % (selector, rule))
    th = block[block.index("#seats th.st-w{"):block.index("}", block.index("#seats th.st-w{"))]
    td = block[block.index("#seats td.st-w{"):block.index("}", block.index("#seats td.st-w{"))]
    import re
    def pad(rule_text):
        # The slice stops before the closing brace, so the last declaration has no terminator.
        found = re.search(r"padding-left:\s*([^;}]+)", rule_text)
        assert found, "no padding-left in %r" % rule_text
        return found.group(1).strip()
    assert pad(th) == pad(td), (
        "the heading is inset %s and the cells %s, so they are not on one line"
        % (pad(th), pad(td)))

# ---------------------------------------------------------------- the buildings no card shows


@pytest.fixture(scope="module")
def stack(gen):
    return page_dressing.dress(gen, "Buildings", gen.building_stack())["made"]


def test_the_stack_names_what_it_cannot_draw(stack, gen):
    """A BUILDING WITH NO LIVE ROUND HAS NO ROW, AND SO HAS NO NAME ANYWHERE.

    `live_round` is what `state.building_availability` says for a building: a round number, or
    nothing at all when it is not in that table. The stack draws the ones with a round. Without
    this the others appear NOWHERE -- not in the stack, which has no row for them, and not on
    the player board, which knows their ids and cannot turn one into a name.

    AND NOT BECAUSE THEY ARE "STARTING BUILDINGS". building_stack's note used to say so and it
    was a guess: setup gives every player `active_buildings: []`, so nobody starts with one.
    Absence from the availability table is the whole of what is known, which is why this guard
    asks only that the two lists agree and that the names are names.

    AS id -> NAME, because `stone_yard` is not what the building is called and the catalogue is
    the only place that knows.

    Falsify: drop them silently, which is where this started; publish the ids alone; publish
    every building, which would put one with a row in both lists and let a card be drawn twice.
    """
    import json as _json
    rec = _json.loads(gen.BUILDINGS_REC.read_text(encoding="utf-8"))
    dropped = {row["id"] for row in rec["buildings"] if row["live_round"] is None}
    assert stack["offStack"], (
        "this recording deals every building into the market, so nothing here is exercised")
    assert set(stack["offStack"]) == dropped, (
        "the stack drops %s and names %s"
        % (sorted(dropped), sorted(stack["offStack"])))
    drawn = {row["id"] for row in stack["rows"]}
    assert not (drawn & set(stack["offStack"])), (
        "a building is both dealt and never dealt: %s" % sorted(drawn & set(stack["offStack"])))
    for building_id, name in stack["offStack"].items():
        assert name and name != building_id, (
            "%s is published under its id rather than its name" % building_id)


def test_the_owner_s_board_names_them_and_only_its_own(page, stack, tables):
    """THE ONE PLACE THEY CAN BE DRAWN. A building in the availability table is a card in the
    column on the right, marked when its owner hires it. One that is not in it has no card
    anywhere, so the slot pip beside it is its only trace -- and a pip says how many, not which.

    ONLY ITS OWN, which is the half that could go wrong quietly: the list is every building the
    market never dealt, and a board that printed all of them would be naming the other seats'
    starting buildings on this seat's board.

    AND IN SLOT ORDER, so a name lines up with the pip that stands for it -- the active ones
    fill the pips first and the donated follow, which is the order slotKind colours them in.

    Falsify: print BUILDINGS.offStack whole; sort the names; print the ids; print nothing when
    the seat holds none, which is the only case that should be silent.
    """
    body = _draw_player_board(page)
    assert "BUILDINGS.offStack" in body, "the board has no names to draw these with"
    assert "seat.slots.active.concat(seat.slots.donated)" in body, (
        "the list is not this seat's own slots, in slot order")
    assert ".filter(" in body, (
        "the board does not narrow the list to what this seat holds, so it names the other "
        "seats' starting buildings too")
    # ---- AND WHAT IS PRINTED IS THE NAME. `offStack[id]` appears in the filter above as well,
    # so its mere presence proves nothing -- a mutation that printed the id survived exactly
    # that check. What is asserted is the assignment: the text put into the element.
    import re
    # SCOPED TO THE BLOCK THAT DRAWS THEM. Read of the whole function this first matched the
    # trade-route count, which is the other `el("b", ...)` on this board -- a guard that passes
    # or fails on something it was not asked about is worse than none.
    block = body[body.index("var unlisted ="):]
    printed = re.search(r'el\("b",[^)]*\)\.textContent = ([^;]+);', block)
    assert printed, "the names are no longer written where this reads them"
    assert printed.group(1).strip() == "offStack[id]", (
        "the board prints %s, and `stone_yard` is not what the building is called"
        % printed.group(1).strip())

    # ---- AND THE WORDING CLAIMS NOTHING THE RECORDING CANNOT SUPPORT. This read "Held, never
    # dealt", which asserted a history: that the market had never offered these. Absence from
    # the availability table does not mean that, and setup contradicts it -- nobody starts with
    # a building. The board may say the seat holds them and the stack has no card, and no more.
    assert "never dealt" not in body, (
        "the board claims these were never dealt, which is not what a missing live round means")
    assert "Also held" in body, "the board no longer says what these are"

    # ---- AND THE SAMPLE REALLY DOES EXERCISE IT: the acting seat holds both of the two with no
    # row in the stack, which is why this recording is the one the board is built from.
    acting = tables["seats"][tables["actingSeat"]]
    held = set(acting["slots"]["active"]) | set(acting["slots"]["donated"])
    assert held & set(stack["offStack"]), (
        "the acting seat holds none of the undealt buildings, so this guard proves nothing: "
        "%s against %s" % (sorted(held), sorted(stack["offStack"])))


def test_the_payment_box_is_drawn_off_the_offers_and_takes_no_room(page):
    """The box Give Alms puts round a stock, and the two things about it that can go wrong.

    IT IS DRAWN OFF WHAT THE ENGINE OFFERS AND NEVER OFF THE PANEL'S OWN FIGURES. What a payment
    may draw on is settled after the sow and after any hire -- a Mill hired for a wheat is paid out
    of the same store the alms are given from -- while the figures beside it are the position
    before all of that. Measured over the scenario corpus: the two differ in 59 of the 174 Give
    Alms groups, and in every one of them the panel shows MORE than any offer will take, so a box
    drawn from `seat.resources` would offer a press the engine refuses. It showed FEWER in five
    until the Mill stopped crediting its waiver to the purse before the payment, one reading
    nought wheat against a payment of two.

    AND IT TAKES NO ROOM, which is the other half. The panel is 23px of clear space above the
    icons and 18.5 below the labels, and the box stands 5 proud at each end -- but it stands
    there out of flow. A box in the flow would push SPECIAL ACTIVITIES and the panel's own bottom
    edge down the moment a payment opened, and put them back when it closed, so the player board
    would change height twice a turn.

    AND ONLY THE SEAT THAT IS PLAYING IS ASKED. An opponent's stocks are not what this turn
    spends, and their board takes no press -- the same rule the arrangement follows.

    Falsify: gate the box on the viewed seat; read the figures instead of the offers; let the box
    into the flow; drop either rule from the stylesheet.
    """
    import re
    board = _draw_player_board(page)

    # THE GATE MOVED INTO THE RULE. almsWantsMore asks whether this column is playing for
    # itself now, so the drawing asks one question instead of composing two -- and the rule is
    # safe for the press handler as well, which the drawing's version never was.
    # WALKED RATHER THAN BRANCHED ON: the alms payment and the hire are one gesture and are
    # listed together, so the box they share is built once.
    assert "PAYMENTS.forEach" in board and "pay.wants(key)" in board, (
        "the box is not drawn from what the offers still want")
    assert "seat.acting && almsQuestion()" not in board, (
        "the payment box composes the acting-seat rule again instead of asking it")
    # AND THE FIGURES ARE NOT WHAT DECIDES IT. The condition may not consult the seat's stocks,
    # which is the one source that is wrong for this question.
    condition = board[board.index("if (asked || !pay.wants(key))"):][:120]
    assert "seat.resources" not in condition and "store[1]" not in condition, (
        "the box is decided from the panel's own figures: %s" % condition)

    cell = re.search(r"#mine \.pm-pay\{([^}]*)\}", page)
    mark = re.search(r"#mine \.pm-paybox\{([^}]*)\}", page)
    assert cell and mark, "the payment box has no rule, so the class is set and nothing is drawn"
    assert "position:relative" in cell.group(1), (
        "the cell is not the box's containing block, so the box would be placed against the "
        "page: %s" % cell.group(1))
    assert "position:absolute" in mark.group(1), (
        "the payment box is in the flow, so the panel grows when a payment opens: %s"
        % mark.group(1))
    assert "pointer-events:none" in mark.group(1), (
        "the box takes the press itself rather than the column it is drawn round: %s"
        % mark.group(1))


def test_the_cube_of_whoever_is_playing_carries_the_mark(page):
    """Whose turn it is, said on the cube that already stands for that player.

    THE LIT ROW CANNOT SAY IT. `st-viewed` marks the seat whose board is drawn, and that follows
    the pointer -- press another seat to look at their board and the one thing saying who is
    actually playing goes with it. Reported from the board: after looking at somebody else there
    is no way to tell whose turn it is.

    SO THE CUBE CARRIES IT, which is where the first-player marker already lives and for the same
    reason: it belongs to a player rather than to the table. The two cannot be confused -- one is
    a 12px cream circle after the name, the other is the seat's own square before it.

    AND THE BOARD'S OWN CUBE CARRIES IT ONLY WHILE THAT BOARD IS THE ONE PLAYING. On somebody
    else's board the cube is THEIR colour, and lighting it would say they are playing while the
    line beside it says they are not.

    THE SIZE IS A TRANSFORM AND THE GLOW IS THE SEAT'S OWN COLOUR. A scaled cube grows about its
    centre, so the name beside it does not move; a width would reflow the row. The colour is read
    from the variable the cube is already painted from, so a fifth player needs nothing written
    here.

    Falsify: mark the viewed seat rather than the acting one; light another board's cube; grow
    the cube by its width; hard-code a colour; drop either rule.
    """
    import re
    table = _draw_seat_table(page)
    assert 'row.acting ? " st-acting" : ""' in table, (
        "the seat table does not mark the acting seat's cube:\n%s" % table)
    assert "viewedSeat" not in table.split('"st-swatch"')[-1][:200], (
        "the cube's mark is decided by which board is being looked at, which is the thing it "
        "exists to survive")

    board = _draw_player_board(page)
    assert 'seat.acting ? " pm-acting" : ""' in board, (
        "the player board's cube does not carry the mark, or carries it for the wrong seat")

    # ---- AND BOTH RULES, which have to be in the stylesheet or the class does nothing.
    for sel, var in (("#seats .st-swatch.st-acting", "--st-seat"),
                     ("#mine .pm-swatch.pm-acting", "--pm-seat")):
        m = re.search(re.escape(sel) + r"\{([^}]*)\}", page)
        assert m, "%s has no rule, so the mark is set and never drawn" % sel
        rule = m.group(1)
        assert "var(%s)" % var in rule, (
            "%s does not glow in the seat's own colour, so a fifth seat would need a new rule "
            "here: %s" % (sel, rule))
        assert re.search(r"#[0-9a-fA-F]{3,8}\b", rule) is None, (
            "%s hard-codes a colour: %s" % (sel, rule))
        assert "transform:scale(" in rule, (
            "%s does not scale the cube, so the mark is a glow alone: %s" % (sel, rule))
        assert "width:" not in rule and "height:" not in rule, (
            "%s grows the cube by its box rather than by a transform, which reflows the row "
            "beside it: %s" % (sel, rule))
        assert "animation" not in rule and "@keyframes" not in page.split(sel)[0][-400:], (
            "%s moves. Whose turn it is is a state, and this board took the lift off its ribbon "
            "on the grounds that motion cannot be mistaken for one: %s" % (sel, rule))
