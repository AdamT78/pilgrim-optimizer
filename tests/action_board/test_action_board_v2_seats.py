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
