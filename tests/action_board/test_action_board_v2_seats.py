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
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parents[1]
ROOT = HERE.parent
TOOL = ROOT / "ui" / "board_v2" / "action_board"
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
def tables(gen):
    return gen.seat_tables()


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

    Falsify: forget the token in the generator; spell it differently in the template; publish the
    object under another name.
    """
    page = TMPL.read_text(encoding="utf-8")
    assert "var SEATS = __SEATS__;" in page, (
        "the template does not receive the seats, so seat_tables() is built and dropped")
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


def test_the_seat_table_stands_on_its_foot_in_a_measured_column(page):
    """TWO HALVES, AND ONLY ONE OF THEM CAN BE GEOMETRY'S.

    The column is the room to the LEFT of the 1400-wide module, and how wide that is depends on
    which canvas the board was dropped into -- a build input geometry.py never sees. So the x and
    the width are measured here, the way the wordmark's already are, and the FOOT comes from
    geometry: the alms table's foot, which is the card row's.

    AND IT IS PLACED BY ITS FOOT AND NOT ITS TOP, because its height is its contents'. Two seats
    make a shorter table than four, and the line that has to hold is the bottom one -- "I want
    the lower edge of the seat table to be on the same horizontal line as the lower edge of the
    alms table".

    Falsify: place it by its top; type the inset or the foot; measure the foot off the alms
    table's rendered box, which is the same number by a longer route and a second owner.
    """
    body = _draw_seat_table(page)
    assert "GEO.column.footY" in body, "the foot is not geometry's"
    # THREE READINGS OF THE INSET: the refusal when the column is too narrow to hold anything,
    # the left edge, and the width. A page that typed 16 and 32 into the last two still reads it
    # once for the refusal, so counting is what tells those apart.
    assert body.count("GEO.column.inset") >= 3, (
        "the inset is read %d times, and the left edge and the width are two of the three -- "
        "one of them has been typed" % body.count("GEO.column.inset"))
    assert "bottom:" in body, "the table is placed by its top, so its foot moves with its height"
    assert "top:" not in body, "the table is placed by its top as well as its foot"
    for literal in ("302", "607", "16)", "639"):
        assert literal not in body, (
            "drawSeatTable contains the literal %s, and the column's numbers are either "
            "geometry's or measured" % literal)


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


def test_the_acting_row_is_lit_and_nothing_in_the_table_can_be_pressed(page):
    """THE PROTOTYPE'S ROWS COULD BE CLICKED to choose whose board was shown below. There is one
    board drawn and it is the acting seat's, so a row that could be pressed and changed nothing
    would be a control that lies -- worse than no control, because it invites a press.

    Falsify: put the click handler back; light every row; light none.
    """
    body = _draw_seat_table(page)
    assert "onclick" not in body and "addEventListener" not in body, (
        "the seat table has grown a control, and there is nothing for it to change")
    assert "st-acting" in body, "no row is lit, so the table does not say whose turn it is"
    assert "row.acting" in body, "the lit row is not the one the engine says is acting"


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
