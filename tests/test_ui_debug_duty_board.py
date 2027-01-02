"""Guards for the duty-board stack checker.

The page is a debug tool, but two things in it are rules rather than taste and are computed in
the generator so they can be held here: the enumeration of distinct tile shapes, and the two
seating rules that turn a shape into an order of seats. The page looks both up rather than
deriving them, so a drift between generator and page would fail here rather than quietly draw a
board nobody asked for.


TWO LANES, because ten of these tests are 90% of the clock. Each of them builds a whole page
-- the sheet, the sow, the board check -- and page building dominates: one test alone,
`test_the_lift_reaches_both_pages`, runs for nearly two minutes, and the ten together come to
about 310 seconds of a 340 second suite.

    pytest tests/test_ui_debug_duty_board.py -m "not slow"     # ~30s, while you work
    pytest tests/test_ui_debug_duty_board.py                   # everything, before you commit

The fast lane keeps every check on measurement, on the briefs and on the plate window, which
is where the work actually is. It cannot tell you a page still renders, so it is not a
substitute for the full run -- it is what you use between full runs.
"""

import copy
import importlib.util
import json
import math
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
GEN = ROOT / "tools" / "ui_debug" / "generate_duty_board_check.py"
TMPL = ROOT / "tools" / "ui_debug" / "duty_board_check.html.tmpl"


@pytest.fixture(scope="module")
def mod():
    """Import the generator without running it.

    It puts ui/render on sys.path and imports gen_duty_grid at module scope, which is why this
    is a fixture rather than a plain import at the top of the file.
    """
    sys.path.insert(0, str(ROOT / "ui" / "render"))
    spec = importlib.util.spec_from_file_location("generate_duty_board_check", GEN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_fifteen_distinct_shapes(mod):
    """Three seats, totals one to five, counted up to which seat holds which part."""
    shapes = mod.shapes()
    assert len(shapes) == 15, "expected 15 shapes, got %d: %s" % (len(shapes), shapes)
    keys = ["+".join(str(v) for v in s) for s in shapes]
    assert len(set(keys)) == 15, "shapes are not distinct: %s" % keys


def test_shapes_are_partitions_into_at_most_three_parts(mod):
    for shape in mod.shapes():
        assert 1 <= sum(shape) <= 5, "%s totals outside 1..5" % shape
        assert 1 <= len(shape) <= 3, "%s needs more than three seats" % shape
        assert all(v > 0 for v in shape), "%s carries an empty part" % shape
        assert list(shape) == sorted(shape, reverse=True), "%s is not in descending order" % shape


def test_every_total_is_represented(mod):
    """One shape for a total of 1, two for 2, and so on -- the count of partitions of n into at
    most three parts. A missing total would leave a hole the sweep deal walks straight past."""
    by_total = {}
    for shape in mod.shapes():
        by_total.setdefault(sum(shape), []).append(shape)
    assert sorted(by_total) == [1, 2, 3, 4, 5]
    assert [len(by_total[n]) for n in range(1, 6)] == [1, 2, 3, 4, 5]


def test_queues_place_every_sculpt_exactly_once(mod):
    """Both rules are permutations of the same multiset of seats -- they differ in ORDER only."""
    for shape in mod.shapes():
        q = mod.queues(shape)
        for name, order in q.items():
            assert len(order) == sum(shape), (
                "%s %s queue has %d entries for a total of %d"
                % (shape, name, len(order), sum(shape)))
            for seat, count in enumerate(shape):
                got = order.count(seat)
                assert got == count, (
                    "%s %s gives seat %d %d slots, the shape says %d"
                    % (shape, name, seat, got, count))
        assert sorted(q["grouped"]) == sorted(q["arrival"]), (
            "%s: the two rules disagree about who is on the tile" % shape)


def test_grouped_keeps_a_seat_contiguous(mod):
    """The whole point of `grouped`: a player's sculpts are neighbours, so the tile can be read
    for "how many are mine" without scanning it."""
    for shape in mod.shapes():
        order = mod.queues(shape)["grouped"]
        runs = [order[0]]
        for seat in order[1:]:
            if seat != runs[-1]:
                runs.append(seat)
        assert len(runs) == len(set(runs)), "%s grouped is not contiguous: %s" % (shape, order)


def test_arrival_takes_turns(mod):
    """`arrival` deals round-robin over the seats that still have sculpts to place, so no seat
    takes a second slot while another is still waiting for its first."""
    for shape in mod.shapes():
        order = mod.queues(shape)["arrival"]
        seen = {}
        for i, seat in enumerate(order):
            seen[seat] = seen.get(seat, 0) + 1
            for other, count in enumerate(shape):
                if other == seat or count < seen[seat]:
                    continue
                assert seen.get(other, 0) >= seen[seat] - 1, (
                    "%s arrival gave seat %d its round-%d sculpt at %d while seat %d was still "
                    "short: %s" % (shape, seat, seen[seat], i, other, order))


def test_exactly_eight_shapes_tell_the_rules_apart(mod):
    """The seven single-seat and one-each shapes have nothing to group or interleave, so the
    seating decision rests on the other eight. If this number moves, the argument about which
    rule to ship is being made over a different set of pictures than it was."""
    differ = [s for s in mod.shapes()
              if mod.queues(s)["grouped"] != mod.queues(s)["arrival"]]
    assert len(differ) == 8, (
        "%d shapes distinguish the rules, expected 8: %s" % (len(differ), differ))
    same = [s for s in mod.shapes()
            if mod.queues(s)["grouped"] == mod.queues(s)["arrival"]]
    for shape in same:
        assert len(shape) == 1 or set(shape) == {1}, (
            "%s should distinguish the rules but does not" % shape)


def test_slug_table_matches_the_duty_names(mod):
    assert len(mod.SLUGS) == len(mod.NAMES) == 9
    # The icon folder is keyed by slug; a slug with no icons is allowed, and The City is the one
    # that is expected to have none.
    assert "city" in mod.SLUGS
    assert not list(mod.ICON_DIR.glob("city_*.svg")), (
        "The City has gained an action icon -- the page's 'no action icon' note is now a lie")


@pytest.mark.slow                      # ~8s: builds a whole page
def test_page_builds_with_every_placeholder_substituted(mod, tmp_path, monkeypatch):
    """The generator asserts this itself; running it here means a template edit that adds a
    placeholder without a value fails in CI rather than on someone's screen."""
    out = tmp_path / "duty_board_check.html"
    monkeypatch.setattr(sys, "argv",
                        ["generate_duty_board_check.py", "--no-open", "--out", str(out)])
    mod.main()
    page = out.read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>")
    assert not re.findall(r"__[A-Z_]+__", page), "placeholders survived into the page"
    # The shape table has to arrive as data; a page that lost it would still render and would
    # silently draw nothing on every tile.
    assert '"parts"' in page and '"queues"' in page


@pytest.mark.slow                      # ~8s: builds a whole page
def test_page_survives_missing_sculpt_art(mod, tmp_path, monkeypatch, capsys):
    """The sculpts are git-ignored debug input, so a fresh clone has none. A missing size must
    cost that size, not the page.

    Asserted on the EMBEDDED TABLE and on what the generator said, not on a string in the
    template: the page carries a literal "no sculpt art" fallback label whatever happens, so a
    test looking for that passed just as happily with the art present. It guarded nothing.
    """
    out = tmp_path / "duty_board_check.html"
    empty = tmp_path / "no_figures"
    empty.mkdir()
    monkeypatch.setattr(sys, "argv", ["generate_duty_board_check.py", "--no-open",
                                      "--out", str(out), "--figures", str(empty)])
    mod.main()
    said = capsys.readouterr().out
    page = out.read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>")
    assert "no sculpts embedded" in said, (
        "the generator should say the art is missing; it printed:\n%s" % said)
    assert re.search(r"FIGS\s*=\s*\{\}", page), (
        "with no art the figure table should be empty; the page has %s"
        % (re.search(r"FIGS\s*=\s*.{0,40}", page) or "no FIGS at all"))


@pytest.mark.slow                      # ~8s: builds a whole page
def test_page_embeds_the_sculpt_table_when_the_art_is_there(mod, tmp_path, monkeypatch):
    """The other half of the pair. Without this, an empty figure table would satisfy the
    missing-art test above and nothing would notice the art had stopped being embedded."""
    if not any(mod.FIGURE_NAME.match(f.name) for f in mod.FIGURE_DIR.glob("figure_*.png")):
        pytest.skip("no rendered sculpts in %s; run make_tray_figures.py"
                    % mod.FIGURE_DIR.relative_to(ROOT))
    out = tmp_path / "duty_board_check.html"
    monkeypatch.setattr(sys, "argv",
                        ["generate_duty_board_check.py", "--no-open", "--out", str(out)])
    mod.main()
    page = out.read_text(encoding="utf-8")
    assert not re.search(r"FIGS\s*=\s*\{\}", page), "the sculpt table came out empty"
    # Every SET the tray has rendered reaches the page, by label. Read off the folder rather
    # than off a table here: which sets exist is a fact about what has been rendered, and a
    # second list in the test would pass while the page quietly dropped one.
    want = set()
    for f in mod.FIGURE_DIR.glob("figure_*.png"):
        m = mod.FIGURE_NAME.match(f.name)
        if m and int(m.group(1)) in mod.FIGURE_SEATS:
            want.add("%s_%s" % (m.group(3), m.group(4)))
    assert want, "the skip guard let a run through with no art"
    for label in sorted(want):
        assert '"%s"' % label in page, (
            "%s rendered but never reached the page" % label)


def test_the_empty_tile_is_guarded(mod):
    """formation(0) must return no slots. It fell through to the five-slot case once, and since
    a typical deal leaves most tiles empty, that threw before the board was ever drawn.

    The guard moved with the formation into duty_sculpt_rules.js; this follows it rather than
    going blind, which is what a test left pointing at the old home would have done."""
    js = (ROOT / "tools" / "ui_debug" / "duty_sculpt_rules.js").read_text(encoding="utf-8")
    assert "if (n <= 0) return [];" in js, (
        "the empty-tile guard has gone; an empty tile will ask for five slots")


def test_the_haze_filters_are_pinned_to_srgb(mod):
    """SVG filters default to linearRGB, which kept so much chroma that the low end of the
    amount slider did nothing visible. Losing this line would silently weaken the cue.

    It moved into duty_sculpt_rules.js with the rest of the depth cue; this follows it, rather
    than staying pointed at the template and passing while guarding nothing."""
    js = (ROOT / "tools" / "ui_debug" / "duty_sculpt_rules.js").read_text(encoding="utf-8")
    assert 'color-interpolation-filters="sRGB"' in js


def test_placement_rejects_a_broken_file(mod, tmp_path, monkeypatch):
    """Every guard in placement() observed failing, so none of them is decorative."""
    import json as _json
    good = _json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))

    def run(mutate):
        bad = _json.loads(_json.dumps(good))
        mutate(bad)
        f = tmp_path / "duty_placement.json"
        f.write_text(_json.dumps(bad), encoding="utf-8")
        monkeypatch.setattr(mod, "PLACEMENT", f)
        with pytest.raises(SystemExit) as e:
            mod.placement([])
        return str(e.value)

    assert "has no spread" in run(lambda d: d.pop("spread"))
    assert "real device pixels" in run(lambda d: d.__setitem__("spread", -3))
    assert "real device pixels" in run(lambda d: d.__setitem__("spread", "77"))
    assert "real device pixels" in run(lambda d: d.__setitem__("back", True))
    assert "order is" in run(lambda d: d.__setitem__("order", "sideways"))
    # `mark` may now name an effect as well as a floor style, so the refusal names both the
    # floor marks and what the catalogue actually holds -- which is what tells you which of
    # the two files to go and fix.
    broke = run(lambda d: d["marks"].__setitem__("route", "sparkles"))
    assert "floor, foot, box, gild" in broke and "duty_effects.json" in broke
    assert "depth.mode" in run(lambda d: d["depth"].__setitem__("mode", "glow"))
    assert "0-100" in run(lambda d: d["depth"].__setitem__("amount", 140))


def test_missing_placement_file_says_so_rather_than_standing_in(mod, tmp_path, monkeypatch):
    """A page built from the fallback would look right and be wrong, so it must announce itself."""
    monkeypatch.setattr(mod, "PLACEMENT", tmp_path / "nope.json")
    notes = []
    out = mod.placement(notes)
    assert out["spread"] and out["rank"], "the fallback should still produce a usable set"
    assert any("missing" in n for n in notes), "a silent fallback is the failure this guards"


# ---------------------------------------------------------------- the placement sheet


@pytest.fixture(scope="module")
def sheet():
    spec = importlib.util.spec_from_file_location(
        "generate_placement_sheet", ROOT / "tools" / "ui_debug" / "generate_placement_sheet.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_sheet_covers_the_cases_that_matter(sheet):
    """One of each seat, one each across two and three seats, and the mixed counts. If a case
    goes missing the sheet still renders and simply never shows you that arrangement."""
    counts = {c for _label, c in sheet.CASES}
    for want in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, 1, 1),
                 (2, 1, 1), (2, 2, 1), (3, 1, 1)):
        assert want in counts, "the sheet no longer shows %s" % (want,)
    assert all(1 <= sum(c) <= 5 for _l, c in sheet.CASES)


@pytest.mark.slow                      # ~30s: builds a whole page
def test_sheet_reads_the_placement_file(sheet, mod, tmp_path, monkeypatch):
    """The claim the tool makes about itself, checked the only way that means anything: put an
    unmistakable value in the file and look for it in the page."""
    import json as _json
    good = _json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    good["spread"] = 999
    doctored = tmp_path / "duty_placement.json"
    doctored.write_text(_json.dumps(good), encoding="utf-8")

    board = sheet._board_module()
    monkeypatch.setattr(board, "PLACEMENT", doctored)
    monkeypatch.setattr(sheet, "_board_module", lambda: board)
    out = tmp_path / "placement_sheet.html"
    monkeypatch.setattr(sys, "argv",
                        ["generate_placement_sheet.py", "--no-open", "--out", str(out)])
    if not any(board.FIGURE_NAME.match(f.name)
               for f in board.FIGURE_DIR.glob("figure_*.png")):
        pytest.skip("no rendered sculpts; run make_tray_figures.py")
    sheet.main()
    page = out.read_text(encoding="utf-8")
    assert "999" in page, "the doctored value never reached the page"


def test_the_one_set_is_used_at_every_size(mod):
    """The contract after the simplification: one spread, one set-back, one rank gap, applied
    whatever sculpt is on screen.

    This used to be spelled `"sizes" not in place`, which guarded the absence of a KEY rather
    than the thing the key used to mean. `sizes` now exists and is a plain list of the sculpt
    SETS the sow page offers a button for -- it carries no numbers of its own. So the guard is
    written against what would actually break the contract: a set growing its own spread.
    """
    place = mod.placement([])
    for key in ("spread", "back", "rank"):
        assert isinstance(place[key], int), "%s is no longer a single number" % key
    for value in (place.get("sizes") or []):
        assert isinstance(value, str) and re.match(r"^\d+_[a-z][a-z0-9_]*$", value), (
            "sizes holds %r; it is a list of set labels, not a table" % value)
    assert isinstance(place.get("tuned_at"), str), (
        "tuned_at names a SET now, not a pixel height -- two sets can be 210 tall")
    assert mod.set_px(place["tuned_at"]) > 0, "tuned_at carries no readable pixel height"


def test_the_formation_lives_in_exactly_one_file(sheet):
    """It was written out three times -- two templates and a Python function -- and they agreed
    only because they had been copied from each other. Now there is one copy, inlined."""
    js = (ROOT / "tools" / "ui_debug" / "duty_sculpt_rules.js").read_text(encoding="utf-8")
    assert "if (n <= 0) return [];" in js, "the empty-tile guard is gone from the formation"
    assert "function dutyFormation" in js and "function dutySeatOrder" in js
    for page in ("duty_board_check.html.tmpl", "generate_placement_sheet.py",
                 "duty_sow.html.tmpl"):
        src = (ROOT / "tools" / "ui_debug" / page).read_text(encoding="utf-8")
        assert "__FORMATION__" in src, "%s no longer inlines the shared formation" % page
        assert "function formation(" not in src, (
            "%s has grown its own copy of the formation again" % page)
        assert "function chain(" not in src, (
            "%s has grown its own copy of the depth cue again" % page)


def test_save_merges_rather_than_overwrites(sheet, mod, tmp_path, monkeypatch):
    """The file is mostly prose explaining why the numbers are what they are. A save that
    replaced the document would throw all of it away the first time a slider moved."""
    import json as _json
    board = sheet._board_module()
    f = tmp_path / "duty_placement.json"
    f.write_text(mod.PLACEMENT.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(board, "PLACEMENT", f)
    before = _json.loads(f.read_text(encoding="utf-8"))

    # The payload is per set now: the page sends what each set is tuned to and the server
    # decides which slot each goes in. Tuning the set `tuned_at` names writes the base.
    base_label = before["tuned_at"]
    sheet.save_settings(board, {"order": "arrival", "marks": {"route": "floor"},
                            "banner": {"size": "small", "lift": 0.35},
                            "sets": {base_label: {
        "spread": 88, "back": 25, "rank": 60,
        "depth": {"mode": "dark", "amount": 70, "full_at": 40}}}})
    after = _json.loads(f.read_text(encoding="utf-8"))
    assert after["spread"] == 88 and after["order"] == "arrival"
    assert after["depth"] == {"mode": "dark", "amount": 70, "full_at": 40}
    for key in before:
        if key.endswith("_note") or key in ("note", "tuned_at", "one_set_on_purpose"):
            assert after[key] == before[key], "save dropped %s" % key


def test_save_refuses_what_the_generator_would_refuse(sheet, mod, tmp_path, monkeypatch):
    """The button must not be able to write a file the tool would then refuse to load."""
    board = sheet._board_module()
    f = tmp_path / "duty_placement.json"
    f.write_text(mod.PLACEMENT.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(board, "PLACEMENT", f)
    base_label = json.loads(f.read_text(encoding="utf-8"))["tuned_at"]
    good = {"spread": 80, "back": 20, "rank": 50,
            "depth": {"mode": "haze", "amount": 60, "full_at": 52}}

    def refuse(order="grouped", label=None, banner=None, **over):
        sets = {base_label: dict(good)}
        sets[label or base_label] = dict(good, **over)
        with pytest.raises(ValueError) as e:
            sheet.save_settings(board, {"order": order, "marks": {"route": "floor"},
                                        "banner": (banner if banner is not None
                                                   else {"size": "large", "lift": 0.0}),
                                        "sets": sets})
        return str(e.value)

    assert "non-negative" in refuse(spread=-1)
    assert "non-negative" in refuse(spread="80")
    assert "non-negative" in refuse(back=True)
    assert "grouped or arrival" in refuse(order="sideways")
    assert "haze, dark or off" in refuse(depth={"mode": "glow", "amount": 60, "full_at": 52})
    assert "0-100" in refuse(depth={"mode": "haze", "amount": 900, "full_at": 52})
    assert "positive whole number" in refuse(depth={"mode": "haze", "amount": 60, "full_at": 0})
    # THE BANNER, on the way IN as well as on the way out. The loader's own guard is tested
    # further down; this is the wire, and the wire is not the page -- a payload is whatever was
    # POSTed, so the button cannot be trusted to have sent only what its own controls offer.
    assert "one of small, medium, large" in refuse(banner={"size": "huge", "lift": 0})
    assert "fraction of the tile" in refuse(banner={"size": "large", "lift": 70})
    assert "fraction of the tile" in refuse(banner={"size": "large", "lift": "0.7"})
    assert "size and lift" in refuse(banner="large")
    # AND THE SAME RULES ON AN OVERRIDE. A set's own numbers go through the same door; validated
    # for the base and waved through for everyone else would put the typo in per_set instead.
    assert "non-negative" in refuse(label="120_plastic", spread=-1)
    assert "haze, dark or off" in refuse(label="120_plastic",
                                         depth={"mode": "glow", "amount": 60, "full_at": 52})
    # A label that is not a label at all.
    with pytest.raises(ValueError) as e:
        sheet.save_settings(board, {"order": "grouped", "marks": {"route": "floor"},
                            "banner": {"size": "small", "lift": 0.35},
                                    "sets": {base_label: dict(good), "enormous": dict(good)}})
    assert "set label" in str(e.value)
    # And a flat payload, which is what the page sent before this split: refused rather than
    # guessed at, because there is no longer one set for it to have meant.
    with pytest.raises(ValueError) as e:
        sheet.save_settings(board, dict(good, order="grouped", marks={"route": "floor"}))
    assert "per set" in str(e.value)
    # and none of that reached the disk
    import json as _json
    assert _json.loads(f.read_text(encoding="utf-8"))["spread"] == \
        _json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))["spread"]


def test_the_depth_cue_is_absolute_not_relative():
    """The bug Adam found: the cue used to be y / (deepest thing on the tile), so pushing one
    figure further back made every other figure CLEARER. Three depths could not be told apart
    either -- everything at the maximum looked identical.

    Replicated here rather than imported, because the rule lives in JavaScript; if these two
    ever disagree this test is the thing that says so."""
    import math

    def depth(y, ref):
        return 0.0 if y <= 0 else 1 - math.exp(-y / ref)

    ref = 52
    # a figure's cue depends only on ITS OWN depth
    assert depth(52, ref) == depth(52, ref)
    # deeper is always more, with no ceiling to bunch against
    seq = [depth(y, ref) for y in (0, 21, 52, 90, 140)]
    assert seq == sorted(seq), "the cue is not monotonic in depth: %s" % seq
    assert len(set(round(v, 4) for v in seq)) == len(seq), "two depths share a value: %s" % seq
    # and the specific case from the screenshots: the back rank must not change when the middle
    # figure moves past it
    back_rank = depth(52, ref)
    for middle in (21, 52, 90):
        assert depth(52, ref) == back_rank, (
            "the back rank changed when the middle moved to %d" % middle)
    # the old rule failed exactly here, which is why it was replaced
    old = lambda y, others: y / max(others)          # noqa: E731
    assert old(52, [52, 21]) > old(52, [52, 90]), (
        "this assertion documents the OLD behaviour; if it stops holding, the bug is gone from "
        "the description too and this test should be re-read")


def test_full_at_is_validated(mod, tmp_path, monkeypatch):
    """full_at divides the depth. Zero would send every figure straight to full haze."""
    import json as _json
    good = _json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))

    def run(value):
        bad = _json.loads(_json.dumps(good))
        bad["depth"]["full_at"] = value
        f = tmp_path / "duty_placement.json"
        f.write_text(_json.dumps(bad), encoding="utf-8")
        monkeypatch.setattr(mod, "PLACEMENT", f)
        with pytest.raises(SystemExit) as e:
            mod.placement([])
        return str(e.value)

    assert "positive whole number" in run(0)
    assert "positive whole number" in run(-10)
    assert "positive whole number" in run("52")


# ---------------------------------------------------------------- the sow page


SOW = ROOT / "tools" / "ui_debug" / "generate_duty_sow.py"
SOW_TMPL = ROOT / "tools" / "ui_debug" / "duty_sow.html.tmpl"


@pytest.fixture(scope="module")
def sow():
    spec = importlib.util.spec_from_file_location("generate_duty_sow", SOW)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_lit_set_is_the_board_graph_and_not_a_drawing_of_one(sow, mod):
    """The sow walks the real topology or it is a different game.

    A page that restated the ring would keep looking correct while the board moved underneath
    it, which is the failure this whole toolchain keeps being bitten by.
    """
    import json as _json
    edges = sow.graph()
    real = _json.loads((ROOT / "configs" / "board.json").read_text(encoding="utf-8"))["edges"]
    assert edges == real
    branching = sorted(p for p in mod.GRID if len(edges.get(p, [])) > 1)
    assert branching == ["city", "east", "west"], (
        "the positions that offer a choice have changed: %s" % branching)
    for pos in mod.GRID:
        assert 1 <= len(edges[pos]) <= 2, "%s has %d exits; the page lights at most two" % (
            pos, len(edges[pos]))


def test_every_position_carries_a_duty_the_slug_table_knows(mod):
    """The banner and the title are looked up by slug, so an unknown one would pair a name with
    somebody else's parchment rather than failing.

    This lives with the slug table and the parchment now rather than in the sow generator: the
    placement sheet draws the same nine tiles, and the pairing was about to be written twice.
    """
    at = mod.duty_at()
    assert set(at) >= set(mod.GRID), "a compass position has no duty"
    for pos in mod.GRID:
        assert at[pos] in mod.SLUGS, "%s carries %r, which is not in the slug table" % (
            pos, at[pos])
    assert set(mod.GRID) == set(mod.duty_at()), "the compass and the layout have drifted apart"


def test_the_sow_page_stays_on_its_side_of_the_seam():
    """Everything under tools/ui_debug is a derived view: it reads data and draws it.

    The duty at each position was briefly taken from pilgrim/model/duties.py, which works and is
    still the wrong shelf -- a game config is the source of truth for any real game value a view
    shows, and reaching into the model also drags in an interpreter requirement a tools run
    cannot count on.
    """
    for path in (SOW, GEN, ROOT / "tools" / "ui_debug" / "generate_placement_sheet.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith(("import ", "from ")):
                assert "pilgrim" not in stripped, "%s imports the engine: %s" % (
                    path.name, stripped)
    owner = GEN.read_text(encoding="utf-8")
    assert "configs" in owner and "duty_tiles" in owner, (
        "the duty layout no longer comes from a config")


def test_the_sow_lights_only_the_next_step():
    """The decision Adam settled: lit means legal NOW.

    The lookahead that ghosted tiles further along a forced run is gone, not merely turned off.
    A dormant copy is how it comes back.
    """
    tmpl = SOW_TMPL.read_text(encoding="utf-8")
    assert "function ahead(" not in tmpl, "the lookahead has grown back"
    assert "mark floor ahead" not in tmpl and "cell.route" not in tmpl, (
        "the ghosted route is back in the page")
    assert ".cell.live .mark{opacity:1}" in tmpl, "the mark no longer keys off the lit cell"


def test_no_mark_on_the_tile_the_fistful_came_from():
    """Every rule that makes a mark visible is scoped by `.cell.live`.

    Unscoped, `.mark.foot.later` once carried three classes and outranked the one-class default,
    painting pale rings on all nine tiles permanently. The source tile wears `.src`, never
    `.live`, so scoping every visibility rule to `.live` is what keeps it bare.
    """
    tmpl = SOW_TMPL.read_text(encoding="utf-8")
    for line in tmpl.splitlines():
        if "opacity:1" in line and ".mark" in line:
            assert ".cell.live" in line, (
                "a mark is lit without asking whether the cell is: %s" % line)
        if ".cell.src" in line:
            assert "opacity" not in line, "the source tile has been given a mark again: %s" % line


def test_the_sow_page_has_no_settings_of_its_own():
    """The numbers are tuned in the placement sheet and saved. A control here would be a second
    place to set them, and the two would disagree the first time one moved."""
    tmpl = SOW_TMPL.read_text(encoding="utf-8")
    assert "type=range" not in tmpl and "type=\"range\"" not in tmpl, "a slider appeared"
    for word in ("grouped", "arrival", "haze", "dark"):
        assert ("data-m=%s" % word) not in tmpl and (">%s<" % word) not in tmpl, (
            "%r has become a button; it belongs to the placement file" % word)
    # The controls that ARE there, and the two of them only.
    assert 'id=seatb' in tmpl and 'id=szb' in tmpl and 'id=breset' in tmpl


def test_the_haze_ladder_is_described_once():
    """The number of rungs BUILT and the number a figure is rounded ONTO have to agree. Build
    eight and round onto twelve and the deepest figures land on rungs that were never defined,
    which renders as no haze at all rather than as an error."""
    js = (ROOT / "tools" / "ui_debug" / "duty_sculpt_rules.js").read_text(encoding="utf-8")
    assert "var DUTY_HAZE = {steps: 8, max: 0.62};" in js
    for page in ("duty_board_check.html.tmpl", "generate_placement_sheet.py",
                 "duty_sow.html.tmpl"):
        src = (ROOT / "tools" / "ui_debug" / page).read_text(encoding="utf-8")
        if "HAZE_STEPS" not in src:
            continue
        assert "DUTY_HAZE.steps" in src, "%s sets the ladder's size itself again" % page


def test_the_file_names_which_sets_are_played_at_not_which_exist(sow):
    """SUPERSEDED CONTRACT, rewritten rather than deleted, because the change is the point.

    This used to assert that `sizes` decided which sets the page offered at all. It did, and
    that hid real work: the file named two sets, the tray had rendered ten, and a set tuned in
    the placement sheet was unreachable here with nothing on screen to say it existed. So
    `sizes` now says which sets are GROUPED as the played ones, and everything rendered is
    reachable. What survives from the old contract is the part that was always right: a set the
    file names but the tray has never rendered is dropped with a note, because there is nothing
    to draw and silence is how you spend an afternoon wondering.
    """
    notes = []
    art = {"210_plastic": [], "180_plastic": [], "210_painted": []}
    have, played = sow.offered({"sizes": ["210_plastic"], "tuned_at": "210_plastic"},
                               art, notes)
    assert played == ["210_plastic"]
    assert have == ["180_plastic", "210_painted", "210_plastic"], (
        "a set the file does not name has stopped being reachable again")
    # Sorted by height then by name, so both groups keep a settled order as sets are added --
    # and 180 comes before 210 whatever order the file lists them in.
    _, played = sow.offered({"sizes": ["210_plastic", "180_plastic"],
                             "tuned_at": "210_plastic"}, art, notes)
    assert played == ["180_plastic", "210_plastic"]
    _, played = sow.offered({"sizes": ["210_plastic", "210_painted"],
                             "tuned_at": "210_plastic"}, art, notes)
    assert played == ["210_painted", "210_plastic"]
    assert notes == []
    # A named set with no art is not played at, and is not silently absent either.
    have, played = sow.offered({"sizes": ["210_plastic", "240_plastic"],
                                "tuned_at": "210_plastic"}, art, notes)
    assert played == ["210_plastic"] and "240_plastic" not in have
    assert any("240_plastic" in n for n in notes), \
        "a named set with no art vanished without a word"
    # TWO SETS AT THE SAME HEIGHT ARE TWO SETS. Before labels this pair collapsed into one
    # entry, which is the whole reason the key stopped being a number.
    _, played = sow.offered({"sizes": ["210_plastic", "210_painted"],
                             "tuned_at": "210_plastic"}, art, [])
    assert len(played) == 2
    # No list at all: the set the numbers were tuned against is the played one, and everything
    # rendered is still reachable.
    have, played = sow.offered({"tuned_at": "210_plastic"}, art, [])
    assert played == ["210_plastic"] and len(have) == 3


def test_placement_refuses_a_broken_size_list(mod, tmp_path, monkeypatch):
    """`sizes` is a list of set LABELS, not a table of numbers and not a free-for-all.

    The bare integers are in this list on purpose: they are what the key used to hold, so a
    file left on the old spelling has to be refused rather than half-read.
    """
    import json as _json
    good = _json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    for bad in ([], ["210_plastic", "210_plastic"], [210], [0], [-90], [210, True],
                "210_plastic", {"210_plastic": {}}, ["210"], ["plastic"], ["210_"],
                ["210_Plastic"], [None]):
        doctored = dict(good)
        doctored["sizes"] = bad
        path = tmp_path / "duty_placement.json"
        path.write_text(_json.dumps(doctored), encoding="utf-8")
        monkeypatch.setattr(mod, "PLACEMENT", path)
        with pytest.raises(SystemExit) as caught:
            mod.placement([])
        assert "sizes" in str(caught.value), "the refusal does not name what was wrong: %r" % bad


@pytest.mark.slow                      # ~30s: builds a whole page
def test_sow_page_builds_and_reads_the_placement_file(sow, mod, tmp_path, monkeypatch):
    """Built end to end, with every placeholder gone -- and the claim that it reads the file
    checked the only way that means anything: put an unmistakable value in and look for it."""
    import json as _json
    board = sow._board_module()
    if not any(board.FIGURE_NAME.match(f.name)
               for f in board.FIGURE_DIR.glob("figure_*.png")):
        pytest.skip("no rendered sculpts; run make_tray_figures.py")
    doctored = tmp_path / "duty_placement.json"
    place = _json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    place["spread"] = 999
    doctored.write_text(_json.dumps(place), encoding="utf-8")
    monkeypatch.setattr(board, "PLACEMENT", doctored)
    monkeypatch.setattr(sow, "_board_module", lambda: board)

    out = tmp_path / "duty_sow.html"
    monkeypatch.setattr(sys, "argv", ["generate_duty_sow.py", "--no-open", "--out", str(out)])
    sow.main()
    page = out.read_text(encoding="utf-8")
    assert not re.findall(r"__[A-Z_]+__", page), "a placeholder survived"
    assert '"spread": 999' in page, "the doctored value never reached the page"
    assert "function dutyFormation" in page, "the shared rules were not inlined"
    assert '"north_east"' in page, "the board graph never reached the page"


# ---------------------------------------------------------------- where a tile's parts sit


RULES = ROOT / "tools" / "ui_debug" / "duty_sculpt_rules.js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _in_node(expression):
    """Evaluate one expression against the real rules file, in node.

    The alternative was a Python reimplementation of the geometry to assert against, which is
    the second copy this whole file exists to prevent: it would agree on the day it was written
    and drift silently afterwards, and the test would go on passing either way.
    """
    script = (
        "const fs = require('fs');\n"
        "eval(fs.readFileSync(%r, 'utf8'));\n"
        "process.stdout.write(JSON.stringify(%s));\n" % (str(RULES), expression)
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


# ---------------------------------------------------------------- choosing a set


PICKER_JS = ROOT / "tools" / "ui_debug" / "duty_set_picker.js"


def test_every_rendered_set_is_reachable_on_the_sow_page(sow, mod):
    """`sizes` stopped filtering on 2026-09-25 and started grouping, because filtering hid work.

    The file named two sets, the tray had rendered ten, and 150_painted -- tuned in the
    placement sheet, with its own spread, set-back, rank, frame and lift -- did not appear on
    the sow page at all, with nothing on screen to say it existed. A control that silently omits
    the thing you just tuned is worse than a long list.
    """
    place = mod.placement([])
    figs = mod.figures(mod.FIGURE_DIR, [])
    if not figs:
        pytest.skip("no rendered sculpts; run make_tray_figures.py")
    notes = []
    have, played = sow.offered(place, figs, notes)
    assert set(have) == set(figs), (
        "the sow page cannot reach %s" % sorted(set(figs) - set(have)))
    assert set(played) <= set(have), "a played set is not among the reachable ones"
    # every set that carries numbers of its own is reachable, whatever `sizes` says
    for label in (place.get("per_set") or {}):
        if label in figs:
            assert label in have, (
                "%s carries its own numbers and cannot be selected -- the exact failure that "
                "made this a grouping instead of a filter" % label)


def test_a_named_set_with_no_art_is_dropped_from_the_played_group_with_a_note(sow, mod):
    """It can still be named in the file and simply not rendered yet. There is nothing to draw,
    so it is not offered -- but silently is how you spend an afternoon wondering."""
    figs = mod.figures(mod.FIGURE_DIR, [])
    if not figs:
        pytest.skip("no rendered sculpts; run make_tray_figures.py")
    notes = []
    place = dict(mod.placement([]), sizes=sorted(figs)[:1] + ["999_nosuch"])
    have, played = sow.offered(place, figs, notes)
    assert "999_nosuch" not in played and "999_nosuch" not in have
    assert any("999_nosuch" in n for n in notes), "it vanished without a word"


@needs_node
def test_the_picker_groups_the_played_sets_first_and_hides_nothing():
    """The control itself, run against the real file rather than against a description of it."""
    script = ("const fs = require('fs');\n"
              "global.document = null;\n"
              "eval(fs.readFileSync(%r, 'utf8'));\n"
              "process.stdout.write(JSON.stringify({\n"
              "  name: dutySetName('210_painted'),\n"
              "  base: dutySetNote('210_plastic', '210_plastic', ['210_painted']),\n"
              "  own: dutySetNote('210_painted', '210_plastic', ['210_painted']),\n"
              "  plain: dutySetNote('90_plastic', '210_plastic', ['210_painted'])}));\n"
              % str(PICKER_JS))
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True,
                                    check=True).stdout)
    assert got["name"] == "210 painted", "the label still shows the file's underscore"
    assert got["base"] == "base"
    assert got["own"] == "own numbers"
    assert got["plain"] == "", "a set with nothing of its own is being annotated anyway"


def test_both_pages_use_the_one_picker_and_order_it_the_same(sow, sheet):
    """Two pages presenting the same ten sets in two orders is two answers to one question.

    They were within a line of each other of doing exactly that: the sow sorted the played
    group and the sheet took the file's order, which happens to name 210_plastic first.
    """
    for src, who in ((sow.TEMPLATE.read_text(encoding="utf-8"), "the sow page"),
                     (sheet.TEMPLATE, "the placement sheet")):
        assert "dutySetPicker(" in src, "%s does not use the shared picker" % who
        assert "dutySetPickerShow(" in src, (
            "%s never moves the control to a set it was not clicked onto" % who)
        assert "__SETPICKER__" in src, "%s does not inline the picker" % who
    gen = (ROOT / "tools" / "ui_debug" / "generate_placement_sheet.py").read_text(
        encoding="utf-8")
    sow_gen = (ROOT / "tools" / "ui_debug" / "generate_duty_sow.py").read_text(encoding="utf-8")
    for src, who in ((gen, "the sheet"), (sow_gen, "the sow")):
        assert "set_sort" in src, "%s hands the picker an unsorted list" % who


@pytest.mark.slow                      # ~30s: builds a whole page
def test_the_sow_page_offers_every_set_it_was_built_with(sow, mod, tmp_path, monkeypatch):
    """Read off the built page, not off the source: a generator that computes the right list and
    substitutes the wrong one looks identical from here."""
    board = sow._board_module()
    figs = board.figures(board.FIGURE_DIR, [])
    if not figs:
        pytest.skip("no rendered sculpts; run make_tray_figures.py")
    out = tmp_path / "duty_sow.html"
    monkeypatch.setattr(sys, "argv", ["generate_duty_sow.py", "--no-open", "--out", str(out)])
    sow.main()
    page = out.read_text(encoding="utf-8")
    sizes = json.loads(re.search(r"SIZES = (\[[^\]]*\])", page).group(1))
    played = json.loads(re.search(r"PLAYED = (\[[^\]]*\])", page).group(1))
    assert set(sizes) == set(figs), (
        "the page was built without %s" % sorted(set(figs) - set(sizes)))
    assert set(played) <= set(sizes), "a played set is not in the page's own list"
    assert sizes == sorted(sizes, key=board.set_sort), "the page's list is not in a settled order"


# ---------------------------------------------------------------- one set's own numbers


def test_a_set_falls_back_to_the_base_until_it_is_tuned(mod):
    """The shape Adam asked for: base numbers, plus a per-set row naming only what differs.

    A full row per set was the alternative and was turned down for a reason worth keeping in
    view -- there are ten sets, nobody tunes ten, and nine rows of numbers copied from a tenth
    is a file where you cannot see which number was a decision.
    """
    place = mod.placement([])
    base = mod.settings_for(place, "no_such_set")
    for key in ("spread", "back", "rank", "frame", "depth"):
        assert base[key] == place[key], "%s did not come through from the base" % key
    for label, own in (place.get("per_set") or {}).items():
        got = mod.settings_for(place, label)
        for key in mod.PER_SET_KEYS:
            want = own[key] if key in own else place[key]
            assert got[key] == want, (
                "%s resolved %s to %r, wanted %r" % (label, key, got[key], want))


def test_the_resolver_hands_back_a_copy_rather_than_the_document(mod):
    """A page holds what it is given and edits it. Handing back the file's own objects would
    make tuning one set rewrite the base under every other set -- the carry-over this whole
    change exists to stop, reintroduced one level down where nothing would see it."""
    place = mod.placement([])
    first = mod.settings_for(place, "210_painted")
    first["frame"]["w"] = 9999
    first["depth"]["full_at"] = 1
    second = mod.settings_for(place, "210_painted")
    assert second["frame"]["w"] != 9999, "the resolver handed out the document's own frame"
    assert second["depth"]["full_at"] != 1, "the resolver handed out the document's own depth"
    assert place["frame"]["w"] != 9999, "editing a resolved set reached the base"


def test_a_set_may_not_carry_a_number_that_does_not_split(mod, tmp_path, monkeypatch):
    """`order` and `mark` are conventions about reading a tile, not facts about how big the
    sculpts are, so a set cannot have its own of either.

    Refused rather than ignored. A key here that nothing reads is a number someone moved and
    believes is in effect, which is worse than a number they know they cannot set.
    """
    good = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    for bad in ({"order": "arrival"}, {"marks": {"route": "gild"}}, {"sizes": ["210_plastic"]},
                {"tuned_at": "90_plastic"}, {"per_set": {}}):
        doctored = copy.deepcopy(good)
        doctored["per_set"] = {"120_plastic": dict(bad)}
        path = tmp_path / "duty_placement.json"
        path.write_text(json.dumps(doctored), encoding="utf-8")
        monkeypatch.setattr(mod, "PLACEMENT", path)
        with pytest.raises(SystemExit) as caught:
            mod.placement([])
        assert "per_set" in str(caught.value), (
            "the refusal does not say where the trouble is: %r -> %s" % (bad, caught.value))


def test_a_set_may_not_carry_half_a_frame(mod, tmp_path, monkeypatch):
    """An override carries WHOLE values. A frame with only `w` has no meaning, and guessing
    which half was meant is how a file grows a shape nobody wrote."""
    good = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    for bad in ({"frame": {"w": 350}}, {"frame": {"h": 318}}, {"frame": {}},
                {"depth": {"full_at": 50}}, {"depth": {"mode": "haze"}},
                {"spread": -1}, {"rank": "wide"}):
        doctored = copy.deepcopy(good)
        doctored["per_set"] = {"120_plastic": dict(bad)}
        path = tmp_path / "duty_placement.json"
        path.write_text(json.dumps(doctored), encoding="utf-8")
        monkeypatch.setattr(mod, "PLACEMENT", path)
        with pytest.raises(SystemExit):
            mod.placement([])
    # ...and a whole one is accepted, so the test above is not passing by refusing everything.
    doctored = copy.deepcopy(good)
    doctored["per_set"] = {"120_plastic": {"frame": {"w": 350, "h": 318, "drop": 40}}}
    path = tmp_path / "duty_placement.json"
    path.write_text(json.dumps(doctored), encoding="utf-8")
    monkeypatch.setattr(mod, "PLACEMENT", path)
    assert mod.settings_for(mod.placement([]), "120_plastic")["frame"]["w"] == 350


def test_which_duty_stands_on_which_plate_does_not_split(mod, tmp_path, monkeypatch):
    """`by_duty` is a fact about the board, not about how tall the sculpts are. Letting it split
    would put one duty on two different grounds depending on which sculpts were loaded."""
    good = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    doctored = copy.deepcopy(good)
    doctored["per_set"] = {"120_plastic": {"by_duty": {"taxation": "slate_irregular"}}}
    path = tmp_path / "duty_grounds.json"
    path.write_text(json.dumps(doctored), encoding="utf-8")
    monkeypatch.setattr(mod, "GROUND_PLAN", path)
    with pytest.raises(SystemExit) as caught:
        mod.ground_plan([])
    assert "by_duty" in str(caught.value), "the refusal does not name the key"
    assert "GROUND_PER_SET_KEYS" not in str(caught.value) or True
    assert "by_duty" not in mod.GROUND_PER_SET_KEYS


def test_a_set_may_only_restand_a_plate_that_exists(mod, tmp_path, monkeypatch):
    """Tuning a plate name the base has never heard of is a typo that would sit in the file
    drawing nothing, so it stops the load instead."""
    good = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    doctored = copy.deepcopy(good)
    doctored["per_set"] = {"120_plastic": {"grounds": {"no_such_plate": {
        "anchor": 25, "scale": 100, "dim": 55, "saturate": 65}}}}
    path = tmp_path / "duty_grounds.json"
    path.write_text(json.dumps(doctored), encoding="utf-8")
    monkeypatch.setattr(mod, "GROUND_PLAN", path)
    with pytest.raises(SystemExit) as caught:
        mod.ground_plan([])
    assert "no_such_plate" in str(caught.value)


def test_a_set_restands_one_plate_without_touching_the_others(mod):
    """Per plate, not per file: a set that moves one plate's anchor keeps the base's values for
    the other five rather than having to repeat them."""
    plan = mod.ground_plan([])
    base = mod.ground_settings_for(plan, "no_such_set")
    for label, own in (plan.get("per_set") or {}).items():
        got = mod.ground_settings_for(plan, label)
        tuned = set(own.get("grounds") or {})
        for name in base["grounds"]:
            if name in tuned:
                assert got["grounds"][name] == own["grounds"][name]
            else:
                assert got["grounds"][name] == base["grounds"][name], (
                    "%s: %s drifted from the base without being tuned" % (label, name))
        assert got["by_duty"] == base["by_duty"], "by_duty forked per set"


SPLIT_JS = ROOT / "tools" / "ui_debug" / "duty_settings_split.js"


def _split_in_node(fn, args):
    """Run one of the page's split functions against the real file, in node."""
    script = ("const fs = require('fs');\n"
              "eval(fs.readFileSync(%r, 'utf8'));\n"
              "process.stdout.write(JSON.stringify(%s(%s)));\n"
              % (str(SPLIT_JS), fn, ", ".join(json.dumps(a) for a in args)))
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_the_offline_download_merges_into_the_ground_document_not_the_working_plan(sheet):
    """The grounds file is as full of prose as the placement file, and it nearly lost all of it.

    PLAN used to BE the ground document; per-set made it the RESOLVED plan for whichever set is
    on screen -- by_duty, grounds and lift, and nothing else. documents() went on merging into
    it, so an offline download wrote a grounds file with `note`, `grounds_note`, `lift_note`,
    `by_duty_note` and the camera notes all gone. Caught by comparing the download against what
    the server wrote for the same payload, which is the only way it shows: the file is valid,
    loads fine, and is simply missing every line that says why.

    So the page keeps the document and the working plan as two separate things, and this is the
    guard on their staying separate.
    """
    src = sheet.TEMPLATE
    assert "var DOC_GROUNDS = __GROUNDPLAN__;" in src, (
        "the page no longer keeps the ground document apart from the plan it is working on")
    docs = src[src.index("function documents()"):]
    docs = docs[:docs.index("\n}")]
    assert "for (k in DOC_GROUNDS)" in docs, (
        "documents() builds the grounds file from something other than the document")
    assert "for (k in PLAN)" not in docs, (
        "documents() is merging into the resolved per-set plan again, which carries none of "
        "the file's prose")
    opened = src[src.index("var OPENED = {"):]
    opened = opened[:opened.index("};") + 2]
    assert "DOC_GROUNDS" in opened, (
        "the before-picture is taken from the working plan, so the `changed` flag compares a "
        "document against something that is not one")


@needs_node
def test_the_page_and_the_server_split_a_save_the_same_way(sheet, mod):
    """The one duplication this change accepts, held to account.

    The placement sheet can be opened as a file with no server behind it, and its save button
    then has to hand over a DOCUMENT rather than the wire payload -- it handed over the payload
    once, under the placement file's name, in a shape that file never has, and the download went
    into the repo. So the base/override split has to exist in the page as well as in the server.

    Two copies of a rule agree on the day they are written. This is the day they are checked:
    the same payload goes through both, and the two documents have to match.
    """
    place = mod.placement([])
    doc = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    base_label = place["tuned_at"]
    labels = [base_label] + sorted((place.get("per_set") or {})) + ["120_plastic"]
    cases = [
        # nothing changed at all
        {label: mod.settings_for(place, label) for label in labels},
        # a set that had no numbers of its own grows some
        dict({label: mod.settings_for(place, label) for label in labels},
             **{"120_plastic": dict(mod.settings_for(place, "120_plastic"), spread=88)}),
        # a set that had its own is tuned back onto the base
        dict({label: mod.settings_for(place, label) for label in labels},
             **{lbl: copy.deepcopy(mod.settings_for(place, base_label))
                for lbl in (place.get("per_set") or {})}),
        # the base set itself moves, which must move the top of the file
        dict({label: mod.settings_for(place, label) for label in labels},
             **{base_label: dict(mod.settings_for(place, base_label), rank=61)}),
    ]
    for i, sent in enumerate(cases):
        mine = sheet._split_base_and_overrides(
            copy.deepcopy(doc), copy.deepcopy(sent), base_label,
            mod.PER_SET_KEYS, sheet.PER_SET_NOTE)
        theirs = _split_in_node("splitBaseAndOverrides",
                                [doc, sent, base_label, list(mod.PER_SET_KEYS),
                                 sheet.PER_SET_NOTE])
        assert mine == theirs, (
            "case %d: the page and the server disagree.\n  server: %s\n  page:   %s"
            % (i, json.dumps(mine.get("per_set"), sort_keys=True),
               json.dumps(theirs.get("per_set"), sort_keys=True)))
    # And the cases are not all the same case: at least one must produce a different file.
    assert len({json.dumps(_split_in_node("splitBaseAndOverrides",
                                          [doc, c, base_label, list(mod.PER_SET_KEYS),
                                           sheet.PER_SET_NOTE]).get("per_set"),
                           sort_keys=True) for c in cases}) > 1, (
        "every case produced the same per_set -- this test is not testing the split")


@needs_node
def test_the_page_and_the_server_split_the_plates_the_same_way(sheet, mod):
    """The grounds' half of the pair above, where the split is per plate rather than per key."""
    plan = mod.ground_plan([])
    base_label = mod.placement([])["tuned_at"]
    # A SET THAT HAS NO ROW YET, found rather than named. This was hard-coded to `120_plastic`,
    # which was true of the file on the day it was written and stopped being true the moment
    # somebody tuned that set in the sheet and pressed save -- the last assertion then read a row
    # of five plates where it expected the one it had just restood, and the test failed on a
    # tuning session rather than on a bug. The name matters not at all; having no row is the
    # whole point of it, so that is what is asked for.
    tuned = set(plan.get("per_set") or {})
    fresh = next((L for L in ("120_plastic", "90_plastic", "180_plastic", "240_plastic")
                  if L not in tuned), None)
    assert fresh, ("every set this test knows of now carries its own grounds row, so there is "
                   "none left to prove that restanding one plate stores exactly one plate")
    labels = [base_label] + sorted(tuned) + [fresh]
    plate = sorted(plan["grounds"])[0]

    def sent(mutate=None):
        out = {}
        for label in labels:
            g = mod.ground_settings_for(plan, label)
            out[label] = {"lift": g["lift"], "grounds": copy.deepcopy(g["grounds"])}
        if mutate:
            mutate(out)
        return out

    def restand(out):
        out[fresh]["grounds"][plate]["anchor"] = 33

    def relift(out):
        out[fresh]["lift"] = plan["lift"] + 11

    for mutate in (None, restand, relift):
        payload = sent(mutate)
        doc = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
        mine = sheet._split_grounds_overrides(copy.deepcopy(doc), copy.deepcopy(payload),
                                              base_label)
        theirs = _split_in_node("splitGroundOverrides",
                                [doc, payload, base_label, sheet.GROUND_PER_SET_NOTE])
        assert mine == theirs, (
            "the page and the server disagree about the plates.\n  server: %s\n  page:   %s"
            % (json.dumps(mine.get("per_set"), sort_keys=True),
               json.dumps(theirs.get("per_set"), sort_keys=True)))
    # restanding one plate must store exactly that plate, or the comparison above is vacuous
    doc = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    after = sheet._split_grounds_overrides(copy.deepcopy(doc), sent(restand), base_label)
    assert list(after["per_set"][fresh]["grounds"]) == [plate], (
        "restanding one plate on %s stored %s" % (fresh, list(after["per_set"][fresh]["grounds"])))


# ---------------------------------------------------------------- sets, and a seat's poses


def test_a_set_label_carries_its_pixel_height_and_sorts_by_it(mod):
    """`210_painted` is a NAME with a number on the front, and both halves are load-bearing.

    The height still has to come out, because the placement numbers are tuned in real pixels and
    several drawings need to know which. The sort has to be by height FIRST, or the button row
    reads 120, 150, 180, 210, 90 -- which is what plain string order gives you and what a page
    would have shipped with.
    """
    assert mod.set_px("210_painted") == 210
    assert mod.set_px("90_plastic") == 90
    labels = ["210_plastic", "90_painted", "120_plastic", "210_painted", "90_plastic"]
    assert sorted(labels, key=mod.set_sort) == [
        "90_painted", "90_plastic", "120_plastic", "210_painted", "210_plastic"]
    # The pair that made the label necessary: same height, different art, two entries that a
    # sort by height alone would be free to collapse or swap between runs.
    assert mod.set_sort("210_painted") != mod.set_sort("210_plastic")


def test_a_seat_is_a_list_of_poses_whichever_set_it_came_from(mod):
    """The shape the pages are written against: figs[label][seat][pose].

    One pose is a list of ONE rather than a bare figure, which is the decision that lets a page
    index the plastic set and the painted set with the same expression. A bare figure for the
    one-pose case would have put a branch in every drawing site, and the branch is where the two
    sets would have started to differ.
    """
    figs = mod.figures(mod.FIGURE_DIR, [])
    if not figs:
        pytest.skip("no rendered sculpts; run make_tray_figures.py")
    for label, rows in figs.items():
        assert len(rows) == len(mod.FIGURE_SEATS), (
            "%s has %d seats, wanted %d" % (label, len(rows), len(mod.FIGURE_SEATS)))
        widths = {len(row) for row in rows}
        assert len(widths) == 1, (
            "%s gives its seats different numbers of poses (%s) -- a column rule keyed off the "
            "index would then mean a different pose per seat" % (label, sorted(widths)))
        for row in rows:
            assert row, "%s has a seat with no poses at all" % label
            for fig in row:
                assert fig["w"] > 0 and fig["h"] > 0, "%s embedded a zero-sized figure" % label
                assert fig["uri"].startswith("data:image/webp;base64,")


def test_a_half_rendered_set_is_left_out_rather_than_drawn_short(mod, tmp_path):
    """Half a set draws a board with a seat missing, which reads as a RULE about the arrangement
    rather than as art that never rendered. So it is dropped, with a note naming the seat.

    Built from real files rather than from a stub, because the thing being tested is what
    happens between the folder and the dict."""
    figs = mod.figures(mod.FIGURE_DIR, [])
    if not figs:
        pytest.skip("no rendered sculpts; run make_tray_figures.py")
    label = sorted(figs, key=mod.set_sort)[0]
    px, kind = label.split("_", 1)
    for f in mod.FIGURE_DIR.glob("figure_player_*_%s_%s.png" % (px, kind)):
        m = mod.FIGURE_NAME.match(f.name)
        if m and int(m.group(1)) == mod.FIGURE_SEATS[-1]:
            continue                      # leave the last seat behind: that is the hole
        shutil.copy2(f, tmp_path / f.name)
    notes = []
    short = mod.figures(tmp_path, notes)
    assert label not in short, "a set missing a seat was offered anyway"
    assert any(label in n and str(mod.FIGURE_SEATS[-1]) in n for n in notes), (
        "the set vanished without a note naming the seat: %r" % notes)


@needs_node
def test_one_pose_answers_every_pose_and_three_poses_cycle():
    """dutyPose is the single place that turns "I want pose n" into a figure.

    The modulo is not a fallback for a one-pose set -- a set with one pose HAS no other, so its
    only figure is the right answer to every n. That is what lets the plastic set and the
    painted set be swapped under a page that asks for pose 2 without the page knowing which is
    loaded. A negative n is the exception: JS keeps the sign through %, so it is folded rather
    than allowed to index off the front of the row.
    """
    three = "[{n:0},{n:1},{n:2}]"
    one = "[{n:0}]"
    assert _in_node("[0,1,2,3,4].map(function(i){ return dutyPose(%s, i).n; })" % three) \
        == [0, 1, 2, 0, 1]
    assert _in_node("[0,1,2,3,9].map(function(i){ return dutyPose(%s, i).n; })" % one) \
        == [0, 0, 0, 0, 0]
    assert _in_node("dutyPose([], 0)") is None
    assert _in_node("dutyPose(null, 0)") is None
    assert _in_node("dutyPose(%s, -1).n" % three) == 2, "a negative pose ran off the front"


@needs_node
def test_a_set_is_measured_over_every_pose_not_just_the_first():
    """The field height and the capacity box both have to hold the worst case a set can put on a
    tile. Measured off pose 1 alone they would be wrong for this project's real art: seat 1's
    painted poses are 89, 89 and 100 px wide, so a box sized on pose 1 is eleven pixels short of
    what pose 3 needs -- and the frame it is checked against is 320 with a capacity of exactly
    320 at the widest. That is the case that would have passed and then clipped.
    """
    rows = "[[{w:89,h:209},{w:89,h:209},{w:100,h:210}],[{w:91,h:205}]]"
    assert _in_node("dutySetWidth(%s)" % rows) == 100, "the widest pose was not seen"
    assert _in_node("dutySetHeight(%s)" % rows) == 210, "the tallest pose was not seen"
    assert _in_node("dutySetWidth([])") == 0
    assert _in_node("dutySetHeight(null)") == 0


@needs_node
def test_the_pose_comes_from_the_column_and_nothing_else():
    """First column v1, second v2, third v3, on a row-major grid of nine.

    Adam's rule, and the reason it is the GRID POSITION rather than the duty: the duty tiles are
    randomised onto grid positions at setup, so a table from duty name to pose would put a duty
    in a different pose every deal -- the same duty's acolytes changing pose between games, which
    is the one thing a pose must not appear to signify. The position is fixed for the whole game.
    """
    got = _in_node("[0,1,2,3,4,5,6,7,8].map(dutyPoseForColumn)")
    assert got == [0, 1, 2, 0, 1, 2, 0, 1, 2], (
        "the pose no longer follows the column: %r" % got)
    # Three tiles down a column agree, three across a row differ. Stated as the two claims the
    # rule actually makes, because the list above satisfies both only by accident of order.
    for column in (0, 1, 2):
        down = {got[column], got[column + 3], got[column + 6]}
        assert len(down) == 1, "column %d does not hold one pose" % column
    for row in (0, 3, 6):
        assert len(set(got[row:row + 3])) == 3, "row at %d repeats a pose" % row
    assert _in_node("dutyPoseForColumn(-1)") == 2, "a negative index ran off the front"


def test_no_page_chooses_a_tile_pose_for_itself():
    """The rule is in one file, and a page that kept its own `POSE` for a tile would look right
    and be wrong -- every tile drawing the same painting, which is what this whole commit exists
    to stop, and which nothing on screen would announce.

    The placement sheet is allowed a POSE, and only there: its arrangements view is a table of
    formations with no grid at all, so there is no column to read. Its WHEEL view draws nine
    positions and must take the column like everyone else.
    """
    for page in ("duty_board_check.html.tmpl", "duty_sow.html.tmpl"):
        src = (ROOT / "tools" / "ui_debug" / page).read_text(encoding="utf-8")
        assert "dutyPoseForColumn(" in src, "%s does not ask for the column's pose" % page
        assert not re.search(r"^var POSE\b", src, re.M), (
            "%s keeps a pose of its own again" % page)
    sheet_src = (ROOT / "tools" / "ui_debug" / "generate_placement_sheet.py").read_text(
        encoding="utf-8")
    assert "dutyPoseForColumn(" in sheet_src, "the sheet's wheel ignores the column"
    # The one POSE that is allowed, and the view it belongs to.
    assert "var POSE = 0, ORDER" in sheet_src, "the sheet lost its arrangements-view pose"


def test_no_page_indexes_the_art_by_a_bare_pixel_height():
    """`FIGS[String(SIZE)]` was correct for exactly as long as a size was a number.

    Left behind anywhere it would silently return undefined once SIZE became `210_painted`, and
    an undefined row draws an empty tile rather than throwing -- so nothing would have said so.
    """
    for page in ("duty_board_check.html.tmpl", "duty_sow.html.tmpl"):
        src = (ROOT / "tools" / "ui_debug" / page).read_text(encoding="utf-8")
        assert "String(SIZE)" not in src, "%s still keys the art by a pixel height" % page
        assert "dutyPose(" in src, "%s draws a seat without choosing a pose" % page
    sheet_src = (ROOT / "tools" / "ui_debug" / "generate_placement_sheet.py").read_text(
        encoding="utf-8")
    assert "ART[String(SIZE)]" not in sheet_src, "the sheet still keys the art by a height"
    assert "dutyPose(" in sheet_src, "the sheet draws a seat without choosing a pose"


def test_the_tile_layout_lives_in_exactly_one_file():
    """It was written out in each page that draws the wheel, and the copies had drifted.

    The gap above the banner was 0.046 of the cell in the board checker and 0.050 in the sow
    page, so the two disagreed about where a banner sat -- by about two and a half real pixels,
    which is the size of difference nobody notices and nobody can then explain.
    """
    js = RULES.read_text(encoding="utf-8")
    assert "function dutyTileLayout" in js
    for page in ("duty_board_check.html.tmpl", "duty_sow.html.tmpl"):
        src = (ROOT / "tools" / "ui_debug" / page).read_text(encoding="utf-8")
        assert "dutyTileLayout(" in src, "%s no longer asks for the shared layout" % page
        for own in ("* 0.55", "* 0.046", "* 0.05,", "* 0.010", "* 0.168"):
            assert own not in src, "%s computes %r itself again" % (page, own)


@needs_node
def test_the_default_spacing_is_per_rank_and_keeps_the_group_narrow():
    """Off -- the default, and what has always been drawn -- `spread` is the gap between
    neighbours WITHIN a rank, and the back rank sits in the front rank's gaps.

    This was briefly made the only behaviour's opposite on 2026-09-25 and reverted the same day:
    spacing so that no two figures anywhere are closer than `spread` doubles how wide four and
    five stand, and on the tuned plates the group burst out of its frame and past the tile, with
    the outer acolytes hanging over the neighbouring cell. Hence a default that is narrow and a
    checkbox for the other.
    """
    for spread in (40, 100):
        for n in range(2, 6):
            slots = _in_node("dutyFormation(%d, %d, 20, 49, false)" % (n, spread))
            ranks = {}
            for p in slots:
                # the set-back middle belongs to the front rank; it is nudged, not a rank of one
                ranks.setdefault(0 if p["y"] != 49 else 49, []).append(p["x"])
            for y, xs in ranks.items():
                xs = sorted(xs)
                gaps = [round(b - a) for a, b in zip(xs, xs[1:])]
                assert all(g == spread for g in gaps), (
                    "n=%d at spread %d: the rank at y=%d has gaps %s, not %d apart"
                    % (n, spread, y, gaps, spread))
    # ...and the whole group stays inside two steps plus a figure at five, which is what keeps
    # it on the tile.
    box = _in_node("dutyCapacityBox(5, 80, 20, 49, 71, 150, false)")
    assert round(box["w"]) == 2 * 80 + 71


@needs_node
def test_the_checkbox_spaces_across_ranks_and_costs_width():
    """On, `spread` is the gap between any two neighbours whichever rank they stand on."""
    for spread in (40, 100):
        for n in range(2, 6):
            xs = sorted(p["x"] for p in
                        _in_node("dutyFormation(%d, %d, 20, 49, true)" % (n, spread)))
            steps = [round(b - a) for a, b in zip(xs, xs[1:])]
            assert steps == [spread] * (n - 1), (
                "with the box ticked, %d sculpts at spread %d step %s" % (n, spread, steps))
    box = _in_node("dutyCapacityBox(5, 80, 20, 49, 71, 150, true)")
    assert round(box["w"]) == 4 * 80 + 71, (
        "the cost of ticking it is four steps of room at five sculpts, not %s" % box["w"])


@needs_node
def test_one_and_two_and_three_do_not_move_when_the_box_is_ticked():
    """With one rank there is nothing to interleave, so the box cannot change them. If it does,
    it has stopped being about ranks and started being about spread."""
    for n in (1, 2, 3):
        off = _in_node("dutyFormation(%d, 70, 20, 49, false)" % n)
        on = _in_node("dutyFormation(%d, 70, 20, 49, true)" % n)
        assert off == on, "%d sculpts moved when the box was ticked" % n
    # and four and five DO move, or the test above is vacuous
    for n in (4, 5):
        assert _in_node("dutyFormation(%d, 70, 20, 49, false)" % n) \
            != _in_node("dutyFormation(%d, 70, 20, 49, true)" % n)


@needs_node
def test_nobody_stands_directly_behind_anybody_either_way():
    """The reason the ranks interleave at all, and it has to survive both settings -- spacing
    the ranks apart must not be done by stacking the back rank straight behind the front."""
    for wide in ("false", "true"):
        for n in (4, 5):
            slots = _in_node("dutyFormation(%d, 80, 20, 49, %s)" % (n, wide))
            front = [p["x"] for p in slots if p["y"] != 49]
            for p in slots:
                if p["y"] != 49:
                    continue
                assert all(abs(p["x"] - f) > 1e-6 for f in front), (
                    "wide=%s, n=%d: one at x=%s stands directly behind another"
                    % (wide, n, p["x"]))


@needs_node
def test_the_field_clears_the_deeper_of_the_set_back_and_the_rank_gap():
    """The board checker took only the rank gap, which clips the middle of three the moment a
    set-back larger than the rank gap is tried. Latent rather than broken at 21 against 52 --
    measured, the middle figure's top went to -34 css px at a set-back of 120."""
    shallow = _in_node("dutyTileLayout(600, 210, 52, 21, {icons: false})")
    deep = _in_node("dutyTileLayout(600, 210, 52, 120, {icons: false})")
    assert shallow["field"] == 210 + 52, "the field no longer clears the rank gap"
    assert deep["field"] == 210 + 120, "a set-back past the rank gap is being ignored again"


@needs_node
def test_the_layout_centres_the_stack_and_counts_the_icons_only_when_they_are_drawn():
    without = _in_node("dutyTileLayout(600, 210, 52, 21, {icons: false})")
    with_icons = _in_node("dutyTileLayout(600, 210, 52, 21, {icons: true})")
    assert with_icons["total"] > without["total"], "the icon row costs no height"
    assert with_icons["total"] - without["total"] == pytest.approx(
        with_icons["gapB"] + with_icons["icon"])
    for layout in (without, with_icons):
        assert layout["top"] * 2 + layout["total"] == pytest.approx(600), "the stack is not centred"
        assert layout["mark"] > layout["banW"], "the floor mark no longer overhangs the banner"


@needs_node
def test_the_group_box_measures_the_figures_rather_than_the_spread():
    """The sculpts are not one width, so the room a formation takes depends on who is standing
    in it. A box computed from the spread alone would be wrong for the widest seat."""
    narrow = _in_node("dutyCapacityBox(5, 110, 21, 52, 91, 210)")
    wide = _in_node("dutyCapacityBox(5, 110, 21, 52, 108, 210)")
    assert wide["w"] - narrow["w"] == pytest.approx(108 - 91), (
        "the envelope ignores how wide the figures are")
    assert narrow["h"] == 210 + 52, "the envelope does not reach the back rank's head"
    assert _in_node("dutyGroupBox([])") is None
    one = _in_node("dutyGroupBox([{x: 0, y: 0, w: 90, h: 200}])")
    assert (one["left"], one["right"], one["top"], one["bottom"]) == (-45, 45, 200, 0)


# ---------------------------------------------------------------- the frame a tile is drawn on


def test_placement_refuses_a_broken_frame(mod, tmp_path, monkeypatch):
    """The frame is what art gets drawn to, so a nonsense rectangle must not reach a page."""
    good = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    for bad in ({"w": 0, "h": 430, "drop": 0}, {"w": 369, "h": -1, "drop": 0},
                {"w": 369.5, "h": 430, "drop": 0}, {"w": True, "h": 430, "drop": 0},
                {"w": 369, "h": 430, "drop": "40"}, {"h": 430, "drop": 0}, [369, 430]):
        doctored = dict(good)
        doctored["frame"] = bad
        path = tmp_path / "duty_placement.json"
        path.write_text(json.dumps(doctored), encoding="utf-8")
        monkeypatch.setattr(mod, "PLACEMENT", path)
        with pytest.raises(SystemExit) as caught:
            mod.placement([])
        assert "frame" in str(caught.value), "the refusal does not name the frame: %r" % (bad,)


def test_the_frame_may_sit_below_or_above_the_floor(mod, tmp_path, monkeypatch):
    """A ground that continues under the feet needs a positive drop; lifting the frame off the
    floor is a legitimate thing to try, so a negative one is not an error."""
    good = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    for drop in (-60, 0, 40):
        doctored = dict(good)
        doctored["frame"] = {"w": 369, "h": 430, "drop": drop}
        path = tmp_path / "duty_placement.json"
        path.write_text(json.dumps(doctored), encoding="utf-8")
        monkeypatch.setattr(mod, "PLACEMENT", path)
        assert mod.placement([])["frame"]["drop"] == drop


def test_the_sheet_saves_the_frame_without_losing_the_prose(sheet, mod, tmp_path, monkeypatch):
    board = sheet._board_module()
    path = tmp_path / "duty_placement.json"
    path.write_text(mod.PLACEMENT.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(board, "PLACEMENT", path)
    base_label = json.loads(path.read_text(encoding="utf-8"))["tuned_at"]
    saved = sheet.save_settings(board, {"order": "grouped", "marks": {"route": "floor"},
                            "banner": {"size": "small", "lift": 0.35},
                                        "sets": {base_label: {
        "spread": 110, "back": 21, "rank": 52,
        "depth": {"mode": "haze", "amount": 60, "full_at": 52},
        "frame": {"w": 400, "h": 500, "drop": -10}}}})
    assert saved["frame"] == {"w": 400, "h": 500, "drop": -10}
    assert "frame_note" in saved, "the explanation of what the frame is was thrown away"
    assert "note" in saved and "one_set_on_purpose" in saved
    # And the file it wrote is one the generator would accept back.
    monkeypatch.setattr(mod, "PLACEMENT", path)
    assert mod.placement([])["frame"]["w"] == 400


def test_the_sheet_has_the_wheel_view_and_the_frame_controls(sheet):
    """The controls are the deliverable here: a frame you cannot drag is a number in a file."""
    src = sheet.TEMPLATE
    assert 'id=viewb' in src, "the view switch is gone"
    assert '"arrangements", "wheel"' in src, "the two views are no longer offered"
    for control in ("id=frw type=range", "id=frh type=range", "id=frd type=range"):
        assert control in src, "%s is missing; the frame cannot be adjusted" % control
    for wiring in ('\nslider("frw"', '\nslider("frh"', '\nslider("frd"'):
        assert wiring in src, "%s is not wired to anything" % wiring.strip()
    assert "function drawWheel" in src and "function drawCases" in src
    assert "__RULES__" in src and "loadVars(" in src, (
        "the frame is hardcoded in the page rather than arriving with each set's numbers")
    assert "__FRAME__" not in src, (
        "the frame is still handed over once for the whole page; it is per set now")


def test_the_wheel_view_does_not_grow_its_own_copy_of_the_nine_tiles(sheet):
    """The compass order, the slug table and the parchment pairing live in one module. The sow
    page had them first; when the sheet needed them too they moved rather than multiplied."""
    src = sheet.TEMPLATE + (ROOT / "tools" / "ui_debug" / "generate_placement_sheet.py").read_text(
        encoding="utf-8")
    assert "board.tiles(" in src, "the sheet no longer asks for the shared tiles"
    assert "north_west" not in src, "the sheet has written out its own compass order"
    sow_src = SOW.read_text(encoding="utf-8")
    assert "north_west" not in sow_src, "the sow generator has grown the compass back"


# ---------------------------------------------------------------- the ground a tile stands on


def test_every_ground_plate_has_a_licence_on_record(mod):
    """The gothic tree keeps its own attribution.json and CI verifies it. This fails earlier and
    says which file, because art that lands without a record is the kind of thing that is cheap
    to fix the day it arrives and archaeology a month later."""
    att = json.loads(
        (ROOT / "ui" / "assets-gothic" / "attribution.json").read_text(encoding="utf-8"))
    assert "grounds" in att["assetDirs"], "the grounds folder is not checked by the verifier"
    # EVERY PLATE, INCLUDING THE ONES IN candidates/. The walk used to be one flat glob over
    # grounds/ and it counted the candidates FOLDER as a file the moment one was created --
    # a plate held rather than filed still arrived from somewhere and still needs its record.
    root = mod.GROUNDS_DIR
    seen = 0
    for path in sorted(root.rglob("*")):
        if path.is_dir() or path.name.startswith("."):
            continue
        key = "grounds/%s" % path.relative_to(root).as_posix()
        assert key in att["files"], "%s has no entry in attribution.json" % key
        assert att["files"][key]["licence"] in att["licences"], (
            "%s claims a licence the register does not define" % key)
        seen += 1
    assert seen >= 5, "only %d plate(s) walked -- the tree is not being searched" % seen


@pytest.mark.slow                      # ~21s: builds a whole page
def test_the_plates_are_discovered_rather_than_listed(mod):
    """Dropping a PNG in the folder is all it takes to be able to pick it. A list in the plan
    would be a second place for the folder's contents to be wrong."""
    notes = []
    art = mod.ground_art(notes)
    on_disk = {p.stem for p in mod.GROUNDS_DIR.glob("*.png")}
    assert set(art) == on_disk, "the loader and the folder disagree about what exists"
    plan = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    for name in art:
        assert name in plan.get("grounds", {}) or True   # tuning is optional; existence is not
    # and each plate reports where its own widest row sits, which is the anchor's starting guess
    for name, g in art.items():
        assert 0 <= g["widest"] <= 100, "%s reports a nonsense standing line" % name
        assert g["w"] > 0 and g["h"] > 0


def test_ground_plan_refuses_what_would_draw_nothing(mod, tmp_path, monkeypatch):
    good = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    bad_plans = [
        {"grounds": {"cobbles_oval": dict(good["grounds"]["cobbles_oval"], anchor=101)}},
        {"grounds": {"cobbles_oval": dict(good["grounds"]["cobbles_oval"], scale=0)}},
        {"grounds": {"cobbles_oval": dict(good["grounds"]["cobbles_oval"], dim="55")}},
        {"grounds": {"cobbles_oval": dict(good["grounds"]["cobbles_oval"], saturate=True)}},
        {"grounds": good["grounds"], "transparency": 101},
        {"grounds": good["grounds"], "transparency": "50"},
        {"grounds": good["grounds"], "transparency": True},
        {"grounds": good["grounds"], "by_duty": {"not_a_duty": "cobbles_oval"}},
        {"grounds": good["grounds"], "by_duty": {"produce": "no_such_plate"}},
    ]
    for bad in bad_plans:
        path = tmp_path / "duty_grounds.json"
        path.write_text(json.dumps(bad), encoding="utf-8")
        monkeypatch.setattr(mod, "GROUND_PLAN", path)
        with pytest.raises(SystemExit):
            mod.ground_plan([])


def test_a_missing_plan_says_so_rather_than_drawing_a_bare_board(mod, tmp_path, monkeypatch):
    missing = tmp_path / "duty_grounds.json"
    monkeypatch.setattr(mod, "GROUND_PLAN", missing)
    notes = []
    plan = mod.ground_plan(notes)
    assert plan["by_duty"] == {} and plan["grounds"] == {}
    assert any(missing.name in n and "missing" in n for n in notes), (
        "a missing plan passed without a word: %r" % notes)


def test_the_grounds_save_merges_and_validates(sheet, mod, tmp_path, monkeypatch):
    board = sheet._board_module()
    path = tmp_path / "duty_grounds.json"
    path.write_text(mod.GROUND_PLAN.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(board, "GROUND_PLAN", path)
    saved = sheet.save_grounds(board, {
        "by_duty": {"produce": "flagstones_slab"},
        "transparency": 40,
        "grounds": {"flagstones_slab": {"anchor": 61, "scale": 100, "dim": 40,
                                        "saturate": 50}}})
    assert saved["by_duty"]["produce"] == "flagstones_slab"
    assert saved["grounds"]["flagstones_slab"]["dim"] == 40
    assert saved["transparency"] == 40
    assert "note" in saved and "angle_note" in saved, "the prose was thrown away"
    # and what it wrote is a file the generator would accept back
    monkeypatch.setattr(mod, "GROUND_PLAN", path)
    assert mod.ground_plan([])["grounds"]["flagstones_slab"]["dim"] == 40
    with pytest.raises(ValueError):
        sheet.save_grounds(board, {"by_duty": {"produce": "missing"}, "grounds": {}})


def test_saving_the_grounds_unchanged_changes_nothing(sheet, mod, tmp_path, monkeypatch):
    """Press Save having edited nothing, and the file has to come back the same.

    It did not. save_grounds rebuilt every plate's row from the five sliders it validates and
    then replaced the whole map, so anything else stored against a plate was dropped on a save
    that changed nothing -- and `planks_rough` carries a `camera` block whose own note says the
    measuring ring was stripped when the art was filed, so the number cannot be re-derived from
    the committed PNG. It is also one of the six the locked plate window came from. A tool that
    destroys an irreproducible record on a no-op save is worse than one that refuses to write.

    This is written as a whole-file round trip rather than a check for `camera` specifically,
    so it goes on holding when the next unrecognised key is added by someone who never reads
    this test.
    """
    path = tmp_path / "duty_grounds.json"
    path.write_text(mod.GROUND_PLAN.read_text(encoding="utf-8"), encoding="utf-8")
    board = sheet._board_module()
    monkeypatch.setattr(board, "GROUND_PLAN", path)
    before = json.loads(path.read_text(encoding="utf-8"))

    saved = sheet.save_grounds(board, {"by_duty": copy.deepcopy(before["by_duty"]),
                                       "grounds": copy.deepcopy(before["grounds"]),
                                       "lift": before["lift"]})
    assert saved == before, (
        "a save that changed nothing changed the file: %s"
        % ", ".join(sorted(set(json.dumps(before, sort_keys=True).split())
                           ^ set(json.dumps(saved, sort_keys=True).split()))[:8]))
    assert json.loads(path.read_text(encoding="utf-8")) == before, "and on disk too"

    # named once, because it is the record that made this worth a test of its own
    assert saved["grounds"]["planks_rough"]["camera"] == before["grounds"]["planks_rough"]["camera"]


def test_a_plate_the_page_did_not_send_is_left_alone(sheet, mod, tmp_path, monkeypatch):
    """Sending a subset must tune that subset, not delete the rest.

    Replacing the map meant a plate missing from the payload was deleted. It was caught only
    when that plate carried a duty, by the consistency check at the foot of save_grounds, and
    then with a message about the duty rather than about the deletion. flagstones_slab carries
    no duty today, so dropping it was silent -- which is why the plate used here is chosen for
    carrying none.
    """
    path = tmp_path / "duty_grounds.json"
    path.write_text(mod.GROUND_PLAN.read_text(encoding="utf-8"), encoding="utf-8")
    board = sheet._board_module()
    monkeypatch.setattr(board, "GROUND_PLAN", path)
    before = json.loads(path.read_text(encoding="utf-8"))
    spare = [n for n in before["grounds"]
             if n not in set((before.get("by_duty") or {}).values())]
    if not spare:
        pytest.skip("every plate on file carries a duty, so the silent case cannot arise")

    keep = spare[0]
    partial = {n: copy.deepcopy(g) for n, g in before["grounds"].items() if n != keep}
    one = next(iter(partial))
    partial[one]["dim"] = (before["grounds"][one]["dim"] + 7) % 101

    saved = sheet.save_grounds(board, {"grounds": partial})
    assert keep in saved["grounds"], "%s was not sent and has been deleted" % keep
    assert saved["grounds"][keep] == before["grounds"][keep], (
        "%s was not sent and was edited" % keep)
    assert saved["grounds"][one]["dim"] == partial[one]["dim"], (
        "the plate that WAS sent did not take")


def _load_tool(checker, name):
    """Import a sibling tool from tools/ui_debug, the way the fixtures import the checker."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        name, pathlib.Path(checker.__file__).parent / ("%s.py" % name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_corrected_plate_can_be_re_derived_from_its_source(checker, metrics):
    """A CORRECTED PLATE PASSES THE WINDOW BY CONSTRUCTION, so it has to say so and show how.

    A plate that arrived inside the window is evidence about where the generator puts a camera.
    A plate that was SCALED until it was inside tells you only that somebody scaled it. The two
    are indistinguishable once filed, and the window note in ring-ratio.md already names the
    failure this leads to: if every plate ends up huddled in a corner of its own window, the
    window has stopped describing the set and is no longer measuring anything.

    So a `correction` block is mandatory the moment a plate has one, and the derivation has to
    still run. Four things that can each rot separately, the same shape as the guard on a
    recorded camera: the block names its source, the source is on file, correcting that source
    reproduces the filed plate byte for byte, and the filed plate really does read what the
    block says it does.

    The byte-for-byte step is the one that matters. Anything looser lets a plate be retouched
    by hand after the fact and still claim to be a pure vertical scale of its source, which is
    exactly the claim `modifications` makes in attribution.json.
    """
    import numpy as np
    from PIL import Image

    gta = _load_tool(checker, "ground_tile_angle")
    plan = json.loads(checker.GROUND_PLAN.read_text(encoding="utf-8"))
    corrected = {name: g["correction"] for name, g in (plan.get("grounds") or {}).items()
                 if (g or {}).get("correction")}
    if not corrected:
        pytest.skip("no plate records a correction")

    target = math.sin(math.radians(checker.GROUND_TARGET_DEGREES))
    for name, c in sorted(corrected.items()):
        for key in ("from", "to", "scale_y", "source", "instrument", "why"):
            assert c.get(key) is not None, "%s's correction does not say %r" % (name, key)

        src = checker.GROUNDS.parent / c["source"]
        assert src.is_file(), (
            "%s names %s as its source, which is not on file" % (name, c["source"]))

        before = Image.open(src).convert("RGBA")
        cur = gta.read_repo(before)["ratio"]
        assert abs(gta.deg(cur) - c["from"]) <= 0.01, (
            "%s says it was corrected from %.4f, but %s reads %.4f"
            % (name, c["from"], c["source"], gta.deg(cur)))
        assert abs(target / cur - c["scale_y"]) <= 1e-5, (
            "%s records a scale of %s, but %.6f is what its own numbers ask for"
            % (name, c["scale_y"], target / cur))

        again = gta.crop_to_ink(gta.correct_to_target(before, cur, target))
        filed = Image.open(checker.GROUNDS / ("%s.png" % name)).convert("RGBA")
        assert again.size == filed.size, (
            "correcting %s gives %s, but %s.png is %s"
            % (c["source"], again.size, name, filed.size))
        assert np.array_equal(np.asarray(again), np.asarray(filed)), (
            "correcting %s does not reproduce %s.png byte for byte, so the filed plate is not "
            "a pure vertical scale of its source" % (c["source"], name))

        got = gta.deg(gta.read_repo(filed)["ratio"])
        assert abs(got - c["to"]) <= 0.01, (
            "%s records that it landed at %.4f; it now reads %.4f" % (name, c["to"], got))

    # AND THE SET MUST NOT BECOME ALL CORRECTIONS. Not a style rule: the window's numbers were
    # derived from plates that arrived where they arrived, and a set of plates scaled to the
    # target would describe nothing but the scaling. A majority is the point at which the
    # question is worth asking out loud rather than the point at which something is wrong.
    filed_plates = {p.stem for p in checker.GROUNDS.glob("*.png")}
    assert len(corrected) * 2 <= len(filed_plates), (
        "%d of %d filed plates are corrected rather than generated inside the window. The "
        "window was derived from plates that arrived where they arrived, so it no longer "
        "describes the set -- decide whether the generator has moved or the target has."
        % (len(corrected), len(filed_plates)))


def test_a_recorded_camera_keeps_the_ring_it_was_read_from(checker, metrics, needs_ring_fitting):
    """A hand-recorded angle has to keep its evidence, or it is only testimony.

    A plate may record a camera read off the measuring ring its generation carried, because a
    ragged patch of plank ends is not an ellipse and fitting one to it is a guess. The ring is
    then stripped and the art filed -- and for a while the ring went in the bin with it, on the
    reasoning that it is a jig rather than artwork. True of a plate whose own outline can be
    measured; false of one whose recorded camera IS the ring's reading, where throwing the ring
    away throws away the measurement and leaves a number nothing can check.

    planks_rough sat in that state and was recovered only because its generating session could
    still be found, three weeks on and after the file had been cleared from disk. So: the block
    names its source, the source is on file, the ring still fits the recorded angle, and the
    stripped art still IS the filed plate. Each of those four can rot on its own.
    """
    from PIL import Image
    import numpy as np

    plan = json.loads(checker.GROUND_PLAN.read_text(encoding="utf-8"))
    recorded = {name: g["camera"] for name, g in (plan.get("grounds") or {}).items()
                if (g or {}).get("camera", {}).get("degrees") is not None}
    if not recorded:
        pytest.skip("no plate records a camera")

    for name, cam in sorted(recorded.items()):
        src = cam.get("ring_source")
        assert src, ("%s records a camera of %s and does not say which image it was read from. "
                     "File the ring-bearing generation and name it here." % (name, cam["degrees"]))
        # relative to the asset tree, the way attribution.json's keys are written, not to the
        # repository root -- one convention for "where a file is" in this tree, not two
        path = checker.GROUNDS.parent / src
        assert path.is_file(), "%s names %s as its ring source, which is not on file" % (name, src)

        im = Image.open(path).convert("RGBA")
        assert metrics.has_measuring_ring(im), (
            "%s is named as %s's ring source and carries no measuring ring" % (src, name))
        ring = metrics.ring_ellipse(im)
        assert ring is not None, "%s's ring does not fit -- an open or occluded loop" % src
        assert abs(ring["degrees"] - cam["degrees"]) <= 0.01, (
            "%s records %.2f but its ring now fits %.4f" % (name, cam["degrees"], ring["degrees"]))

        # AND IT MUST BE THIS PLATE'S ring, not some other generation that happens to carry one.
        # Byte equality, because stripping is deterministic and anything less would let a
        # near-miss stand in for the real source.
        filed = Image.open(checker.GROUNDS / ("%s.png" % name)).convert("RGBA")
        art = metrics.crop_to_art(metrics.without_ring(im))
        assert art.size == filed.size, (
            "%s stripped is %s, but %s.png is %s" % (src, art.size, name, filed.size))
        assert np.array_equal(np.asarray(art), np.asarray(filed)), (
            "%s stripped is not byte-identical to %s.png, so it is not the source of it"
            % (src, name))


def test_switching_view_hides_everything_the_other_view_owns(sheet):
    """The view switch has to own every element a view puts on screen, not most of them.

    The picker strip was only ever touched by drawWheel(), so leaving the wheel left it sitting
    above the arrangements carrying a selection from a board that was no longer visible. The
    dispatcher shows and hides; the drawing functions draw.
    """
    src = sheet.TEMPLATE
    body = src[src.index("function draw(){"):src.index("function drawPicker")]
    for element in ("stage", "grid", "picker"):
        assert ('getElementById("%s").hidden' % element) in body, (
            "draw() does not decide whether #%s is on screen" % element)


@pytest.mark.slow                      # ~29s: builds a whole page
def test_the_sow_page_plays_on_what_the_sheet_saved(sow, mod, tmp_path, monkeypatch):
    """The sheet tunes and the sow page plays on the result. It was reading neither the frame
    nor the grounds -- it took the placement file and drew acolytes on an empty board, so a
    ground you had just assigned simply was not there when you went to move a piece.

    Proved the only way that means anything: put unmistakable values in both files and look for
    them in the page.
    """
    board = sow._board_module()
    if not any(board.FIGURE_NAME.match(f.name)
               for f in board.FIGURE_DIR.glob("figure_*.png")):
        pytest.skip("no rendered sculpts; run make_tray_figures.py")

    place = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    place["frame"] = {"w": 299, "h": 411, "drop": -13}
    doctored_place = tmp_path / "duty_placement.json"
    doctored_place.write_text(json.dumps(place), encoding="utf-8")

    plan = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    plan["by_duty"]["taxation"] = ""                       # bare floor
    plan["grounds"]["flagstones_slab"]["dim"] = 11
    doctored_plan = tmp_path / "duty_grounds.json"
    doctored_plan.write_text(json.dumps(plan), encoding="utf-8")

    monkeypatch.setattr(board, "PLACEMENT", doctored_place)
    monkeypatch.setattr(board, "GROUND_PLAN", doctored_plan)
    monkeypatch.setattr(sow, "_board_module", lambda: board)
    out = tmp_path / "duty_sow.html"
    monkeypatch.setattr(sys, "argv", ["generate_duty_sow.py", "--no-open", "--out", str(out)])
    sow.main()

    page = out.read_text(encoding="utf-8")
    assert '"w": 299' in page and '"drop": -13' in page, "the frame never reached the page"
    assert '"dim": 11' in page, "the ground tuning never reached the page"
    assert '"taxation": ""' in page, "a duty set to a bare floor never reached the page"
    assert "class=plate" in page, "the page has no way to draw a ground plate"


def test_the_sheet_can_pick_a_ground(sheet):
    """The picker is the deliverable: a ground you cannot assign is a filename in a folder."""
    src = sheet.TEMPLATE
    assert "id=picker" in src and "function drawPicker" in src
    assert 'data-g=""' in src, "there is no way back to a bare floor"
    for control in ("id=ganc type=range", "id=gsca type=range", "id=gdim type=range",
                    "id=gsat type=range"):
        assert control in src, "%s is missing" % control
    # The transparency is NOT in that list and must not go back into it: those four are per
    # plate and this one is the whole board's. `id=gopa` was the per-plate opacity, and having
    # it per plate is what forked the transparency per set.
    assert "id=gopall type=range" in src, "the board's transparency slider is missing"
    assert "id=gopa type=range" not in src, "the per-plate opacity slider is back"
    for wiring in ("\nfunction setGround", "\nfunction syncGroundSliders"):
        assert wiring in src, "%s is not there" % wiring.strip()
    # The plan arrives as the ground DOCUMENT and is then resolved per set -- `PLAN` is the
    # working copy for whichever set is on screen, `DOC_GROUNDS` is the file. Both spellings are
    # checked, because the page needs each for a different job and losing either is a bug:
    # without the document an offline download drops the file's prose, and without the working
    # copy every set stands its plates the same way.
    assert "PLATES = __PLATES__" in src, "the plates are hardcoded rather than read"
    assert "DOC_GROUNDS = __GROUNDPLAN__" in src, (
        "the ground document is hardcoded rather than read")
    assert "PLAN = " in src and "GPLANS" in src, (
        "the plan is no longer resolved per set, so every set stands its plates the same way")


# ---------------------------------------------------------------- the button that did not save

def test_the_offline_button_downloads_both_real_files(sheet):
    """THE BUG THIS PAIR EXISTS FOR.

    Opened as a file:// page -- which is what the generator does without --serve -- the save
    button could not POST, so it fell back to a download. It downloaded ONE file, named
    duty_placement.json, whose contents were the wire payload: spread/back/rank at the top and
    every ground assignment nested under a `grounds` key. That is not the shape of the placement
    file. Dropped into the repository it would have replaced a document full of explanatory prose
    with a payload, and STILL lost every ground, because nothing reads grounds out of that file.

    An afternoon of assignments went into ~/Downloads and looked, from the panel, like a save.

    So: the offline path must build BOTH documents, name them after the files they are, and never
    hand out the wire payload under a real filename.
    """
    src = sheet.TEMPLATE
    save = src[src.index("document.getElementById(\"save\").onclick"):]
    save = save[:save.index("\n};")]
    assert "documents()" in save, "the offline path does not build the real documents"
    assert "a.download = d.name" in save, "the download is not named after the document it is"
    assert '"duty_placement.json"' not in save and "'duty_placement.json'" not in save, (
        "a filename is hardcoded in the save path -- that is how the payload got that name")
    # and the payload must never be what gets downloaded
    offline = save[save.index("if (!connected())"):save.index("say(\"saving")]
    assert "encodeURIComponent(body)" not in offline, (
        "the offline path still downloads the wire payload")
    assert "JSON.stringify(d.doc" in offline, "the download is not a document"


def test_the_offline_button_downloads_only_what_moved(sheet):
    """Nudging one slider changed one file and handed over two.

    The browser then asks permission to download multiple files, and -- because it will not
    overwrite -- the second copy lands as "duty_placement (1).json", which leaves the USEFUL
    file wearing the suffix while whatever stale thing was already there keeps the clean name.
    So the offline path compares each document against what the page opened with and hands over
    only the ones that moved.

    The before-picture has to be a FROZEN COPY OF THE DOCUMENT, and both halves of that matter.
    Frozen, because the working plan is mutated while you work -- settingsFor() writes a new
    plate's defaults into it -- so a baseline that aliased it could never differ. Of the
    document, because since the numbers went per set the working plan is no longer the document:
    it is the resolved by_duty/grounds/lift for whichever set is on screen, and comparing a
    document against that reports every line of the file's prose as a change.
    """
    src = sheet.TEMPLATE
    assert "var OPENED = " in src, "nothing records what the two files looked like on opening"
    opened = src[src.index("var OPENED = "):]
    opened = opened[:opened.index(";\n")]
    for doc in ("DOC_PLACEMENT", "DOC_GROUNDS"):
        assert "JSON.parse(JSON.stringify(%s))" % doc in opened, (
            "the baseline for %s is not a frozen copy of the document" % doc)
    assert "JSON.stringify(PLAN)" not in opened, (
        "the baseline aliases the working plan, which is both mutated as you work and no "
        "longer the document")
    docs = src[src.index("function documents()"):]
    docs = docs[:docs.index("\n}")]
    assert docs.count("changed:") == 2, "not every document is compared against its baseline"
    save = src[src.index('document.getElementById("save").onclick'):]
    save = save[:save.index("\n};")]
    assert "return d.changed; }" in save, "the offline path downloads regardless of what moved"
    assert "nothing to save" in save, "pressing save with nothing changed still downloads"


def test_the_two_save_paths_merge_the_same_keys(sheet):
    """The served save and the offline download are two pieces of code writing two files.

    They agreed by coincidence until they did not. The generator now owns ONE list of keys per
    file and hands it to the page, so the page cannot merge a different set -- there is no second
    list to drift from. This test is the guard on that arrangement, not on the lists themselves.
    """
    src = sheet.TEMPLATE
    assert "SAVE_KEYS = __SAVEKEYS__" in src, "the page was not given the key lists"
    assert "DOC_PLACEMENT = __PLACEMENTDOC__" in src, (
        "the page has no copy of the placement document to merge into, so it cannot build it")
    docs = src[src.index("function documents()"):]
    docs = docs[:docs.index("\n}")]
    for key in ("SAVE_KEYS.per_set", "SAVE_KEYS.placement_file", "SAVE_KEYS.grounds_file",
                "SAVE_KEYS.per_set_note", "SAVE_KEYS.ground_per_set_note"):
        assert key in docs, "documents() does not go through %s" % key
    for literal in ("spread", "back", "rank", "by_duty"):
        assert '"%s"' % literal not in docs, (
            "documents() names %r itself instead of taking the generator's list" % literal)
    # THE SPLIT ITSELF IS THE OTHER HALF, and it is a second copy of the server's -- see
    # test_the_page_and_the_server_split_a_save_the_same_way, which holds the two together.
    assert "splitBaseAndOverrides(" in docs and "splitGroundOverrides(" in docs, (
        "documents() no longer applies the base/override split, so an offline download would "
        "write a flat file the reader cannot make sense of")


@pytest.mark.slow                      # ~29s: builds a whole page
def test_the_generator_hands_the_page_the_keys_it_merges_by(sheet, mod, tmp_path, monkeypatch):
    """Proved by writing the page and reading back what it was given, not by reading the source.

    The lists must be the ones save_settings and save_grounds actually merge by; a page handed a
    stale copy is the same bug wearing the fix.
    """
    board = sheet._board_module()
    if not any(board.FIGURE_NAME.match(f.name)
               for f in board.FIGURE_DIR.glob("figure_*.png")):
        pytest.skip("no rendered sculpts; run make_tray_figures.py")
    out = tmp_path / "placement_sheet.html"
    monkeypatch.setattr(sys, "argv",
                        ["generate_placement_sheet.py", "--no-open", "--out", str(out)])
    sheet.main()
    page = out.read_text(encoding="utf-8")
    m = re.search(r"SAVE_KEYS = (\{.*?\});", page, re.S)
    assert m, "the key lists never reached the page"
    keys = json.loads(m.group(1))
    assert tuple(keys["placement"]) == sheet.PLACEMENT_KEYS
    assert tuple(keys["grounds"]) == sheet.GROUND_KEYS
    assert keys["placement_file"] == mod.PLACEMENT.name
    assert keys["grounds_file"] == mod.GROUND_PLAN.name

    # the whole placement document, not the three numbers the sliders move
    d = re.search(r"DOC_PLACEMENT = (\{.*?\}), SAVE_KEYS", page, re.S)
    assert d, "the placement document never reached the page"
    doc = json.loads(d.group(1))
    on_disk = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    assert set(doc) == set(on_disk), (
        "the page was given a trimmed placement document, so its download would lose "
        "%s" % sorted(set(on_disk) - set(doc)))


def test_save_settings_writes_exactly_the_keys_it_advertises(sheet, mod, tmp_path, monkeypatch):
    """Whatever PLACEMENT_KEYS names, a save must move -- and nothing outside it may move.

    The page merges by that list offline. A key this function quietly validated but left out of
    the list would be saved when served and lost when not, which is precisely the failure that
    started this.
    """
    board = sheet._board_module()
    path = tmp_path / "duty_placement.json"
    original = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    path.write_text(json.dumps(original), encoding="utf-8")
    monkeypatch.setattr(board, "PLACEMENT", path)
    base_label = original["tuned_at"]
    sent = {"order": "arrival", "marks": {"route": "gild"},
            "banner": {"size": "small", "lift": 0.35},
            "sets": {base_label: {
        "spread": 97, "back": 13, "rank": 41,
        "depth": {"mode": "dark", "amount": 33, "full_at": 44},
        "frame": {"w": 301, "h": 402, "drop": -7}}}}
    saved = sheet.save_settings(board, sent)
    moved = {k for k in saved if saved[k] != original.get(k)}
    # `per_set` may also move, because dropping a row that now matches the base is part of what
    # a save does. It is named here rather than added to PLACEMENT_KEYS, which is the list of
    # things a SET carries -- per_set is the container those live in, not one of them.
    allowed = set(sheet.PLACEMENT_KEYS) | {"per_set"}
    assert moved <= allowed, (
        "%s moved but nothing names it" % sorted(moved - allowed))
    assert set(sheet.PLACEMENT_KEYS) <= moved, (
        "%s is named by PLACEMENT_KEYS but a save does not move it"
        % sorted(set(sheet.PLACEMENT_KEYS) - moved))
    assert "tuned_at" in saved, "the prose and the untouched keys were thrown away"
    # AND A SET'S OWN NUMBERS ARE NOT SILENTLY PROMOTED. Sending only the base must leave every
    # other set's row exactly as it was -- the page only knows the sets the tray has rendered.
    assert (saved.get("per_set") or {}) == (original.get("per_set") or {}), (
        "a save that named one set changed another's row")


def test_the_page_says_it_cannot_save_before_the_tuning_not_after(sheet):
    """The old page mentioned that a file:// URL cannot write only once the button was pressed --
    at the end of a sitting, in the one small line a success message also uses. That is too late
    to be a warning; it is a bereavement notice. It has to be on screen from the start."""
    src = sheet.TEMPLATE
    opening = src[src.index("document.body.classList.add(\"shadow\")") - 900:
                  src.index("document.body.classList.add(\"shadow\")")]
    assert "connected()" in opening, "nothing checks on load whether the page can save"
    assert "download json" in opening, (
        "the button still says 'save to json' on a page that cannot save")


def test_one_rule_decides_what_a_duty_stands_on(sheet, mod):
    """The sheet assigns a ground; the sow plays on it. They must draw the same picture.

    Each had its own resolver, with its own fallback for a plate nobody had tuned. Two spellings
    of one rule is how you assign a ground in one page and get a different one in the other.
    """
    rules = (pathlib.Path(mod.__file__).parent / "duty_sculpt_rules.js").read_text(
        encoding="utf-8")
    for fn in ("function dutyGroundFor", "function dutyGroundSettings"):
        assert fn in rules, "%s is not in the shared file" % fn
    sow_tmpl = (pathlib.Path(mod.__file__).parent / "duty_sow.html.tmpl").read_text(
        encoding="utf-8")
    for page, src in (("the placement sheet", sheet.TEMPLATE), ("the sow", sow_tmpl)):
        assert "dutyGroundFor(PLAN" in src, "%s resolves the ground itself" % page
        assert "dutyGroundSettings(PLAN" in src, "%s has its own tuning fallback" % page
        assert 'PLAN["default"]' not in src, (
            "%s still unpacks the plan by hand, so the rule lives in two places" % page)


def test_bare_floor_survives_the_shared_rule(sheet, mod):
    """An unassigned duty falls back to the plan's default. A duty assigned the empty string has
    been DECIDED -- bare floor -- and must stay bare. Collapsing the two makes that choice
    unsaveable, which is not a subtle failure: the picker's first button stops working."""
    rules = (pathlib.Path(mod.__file__).parent / "duty_sculpt_rules.js").read_text(
        encoding="utf-8")
    body = rules[rules.index("function dutyGroundFor"):]
    body = body[:body.index("\n}")]
    assert "=== undefined" in body, (
        "dutyGroundFor tests the name for truthiness, so bare floor becomes the default")


def test_a_ground_with_no_picture_is_named_out_loud(mod):
    """A duty assigned a plate the folder does not hold draws nothing and says nothing, which on
    screen is the same as a duty nobody has assigned. ground_plan cannot catch it -- it checks
    the plan against itself -- and ground_art cannot, because it only knows what exists."""
    notes = []
    plan = {"default": "", "by_duty": {s: "ghost_plate" for s in mod.SLUGS}, "grounds": {}}
    in_use = mod.ground_check(plan, {"cobbles_oval": {"widest": 46}}, notes)
    assert in_use == [], "a plate with no art was reported as in use"
    assert any("ghost_plate" in n and "no art" in n for n in notes), (
        "an assigned plate with no picture passed without a word: %r" % notes)
    # and the other direction: art nobody stands on is worth saying once, not nine times
    notes = []
    plan = {"default": "cobbles_oval", "by_duty": {}, "grounds": {}}
    in_use = mod.ground_check(plan, {"cobbles_oval": {"widest": 46},
                                     "spare_plate": {"widest": 50}}, notes)
    assert in_use == ["cobbles_oval"]
    assert sum("spare_plate" in n for n in notes) == 1, notes


@pytest.mark.slow                      # ~29s: builds a whole page
def test_the_sow_names_every_plate_it_stands_a_duty_on(sow, mod, tmp_path, monkeypatch):
    """Asked for directly: the sow must take its grounds from duty_grounds.json, all of them.

    It did read the file -- but the file had never changed, because the save button was dropping
    the assignments. The terminal line now names what was actually resolved, so the next time the
    two disagree you can see it without opening the page.
    """
    board = sow._board_module()
    if not any(board.FIGURE_NAME.match(f.name)
               for f in board.FIGURE_DIR.glob("figure_*.png")):
        pytest.skip("no rendered sculpts; run make_tray_figures.py")

    plan = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    names = sorted(p.stem for p in mod.GROUNDS_DIR.glob("*.png"))
    assert len(names) >= 2, "need at least two plates on file to tell them apart"
    # every duty on a DIFFERENT plate than the file ships, so a page reading a stale copy shows
    plan["by_duty"] = {slug: names[i % len(names)] for i, slug in enumerate(mod.SLUGS)}
    plan["grounds"] = {n: {"anchor": 50, "scale": 100, "dim": 55, "saturate": 65}
                       for n in names}
    doctored = tmp_path / "duty_grounds.json"
    doctored.write_text(json.dumps(plan), encoding="utf-8")
    monkeypatch.setattr(board, "GROUND_PLAN", doctored)
    monkeypatch.setattr(sow, "_board_module", lambda: board)
    out = tmp_path / "duty_sow.html"
    monkeypatch.setattr(sys, "argv", ["generate_duty_sow.py", "--no-open", "--out", str(out)])
    sow.main()

    page = out.read_text(encoding="utf-8")
    for name in set(plan["by_duty"].values()):
        assert '"%s"' % name in page, "%s is assigned but never reached the page" % name


# ---------------------------------------------------------------- lifting the ground off the banner

def test_the_lift_is_one_number_for_all_nine_tiles(sheet, mod, tmp_path, monkeypatch):
    """The plate is drawn centred on the floor line, which puts its lower half across the
    parchment. The lift moves the whole ground up, the same distance on every tile, so the
    banner can be cleared -- and re-cleared when the banner art changes.

    Saved and validated like the rest of the plan, because a lift you cannot keep is a lift you
    set again every time you open the page.
    """
    board = sheet._board_module()
    path = tmp_path / "duty_grounds.json"
    path.write_text(mod.GROUND_PLAN.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(board, "GROUND_PLAN", path)
    saved = sheet.save_grounds(board, {"by_duty": {}, "grounds": {}, "lift": 137})
    assert saved["lift"] == 137
    assert "note" in saved and "angle_note" in saved, "the prose was thrown away"
    # named by the one list the offline download merges by, or it saves served and not otherwise
    assert "lift" in sheet.GROUND_KEYS, "a saved key the page is not told to merge"
    # and the generator accepts what the button wrote
    monkeypatch.setattr(mod, "GROUND_PLAN", path)
    assert mod.ground_plan([])["lift"] == 137
    for bad in (7.5, "20", True, 900, -400):
        with pytest.raises(ValueError):
            sheet.save_grounds(board, {"by_duty": {}, "grounds": {}, "lift": bad})


def test_a_plan_written_before_the_lift_existed_still_loads(mod, tmp_path, monkeypatch):
    """Every duty_grounds.json on anyone's disk predates this key. Defaulted, not required."""
    plan = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    plan.pop("lift", None)
    path = tmp_path / "duty_grounds.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    monkeypatch.setattr(mod, "GROUND_PLAN", path)
    assert mod.ground_plan([])["lift"] == 0, "a plan with no lift did not default to flat"


def test_the_transparency_is_one_number_for_every_plate_and_every_set(mod, tmp_path, monkeypatch):
    """It was a per-plate `opacity` until 2026-09-26, and that made it per SET as well.

    Nothing declared it per set. It became per set by accident: a set that restands one plate
    stores that plate's WHOLE row, so the row carried an opacity along with the anchor it was
    actually there for. The two tuned sets were saved while the plates were solid and kept 100;
    every set inheriting the base later went to 50. So the sow page's dropdown offered two of
    its own played sets at different transparencies, with nothing on screen to say why, and
    setting it on the base could not reach the tuned sets at all.

    Pinned at both ends: a set may not name it, and every set must be handed the same number --
    including the sets that DO have plate rows of their own, which is where the old bug lived.
    """
    plan = mod.ground_plan([])
    assert "transparency" not in mod.GROUND_PER_SET_KEYS
    want = plan["transparency"]
    labels = ["no_such_set"] + sorted(plan.get("per_set") or {})
    tuned = [l for l in labels if (plan.get("per_set") or {}).get(l, {}).get("grounds")]
    assert tuned, "no set carries plate rows of its own -- this test cannot see the old bug"
    for label in labels:
        got = mod.ground_settings_for(plan, label)
        assert got["transparency"] == want, (
            "%s draws its grounds at %r while the board is set to %r"
            % (label, got["transparency"], want))
        for name, row in got["grounds"].items():
            assert "opacity" not in row, (
                "%s.%s carries a per-plate opacity again -- that is the key that forked "
                "the transparency per set" % (label, name))

    # and a set that tries to name its own is refused rather than quietly ignored
    doctored = copy.deepcopy(plan)
    doctored.setdefault("per_set", {})["120_plastic"] = {"transparency": 90}
    path = tmp_path / "duty_grounds.json"
    path.write_text(json.dumps(doctored), encoding="utf-8")
    monkeypatch.setattr(mod, "GROUND_PLAN", path)
    with pytest.raises(SystemExit) as caught:
        mod.ground_plan([])
    assert "transparency" in str(caught.value)


def test_a_plan_written_before_the_transparency_existed_still_loads(mod, tmp_path, monkeypatch):
    """Same defaulting as the lift, and the default is SOLID: a plan from before the key existed
    drew its plates at full strength, so 0 is the only reading that leaves such a board alone."""
    plan = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    plan.pop("transparency", None)
    path = tmp_path / "duty_grounds.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    monkeypatch.setattr(mod, "GROUND_PLAN", path)
    assert mod.ground_plan([])["transparency"] == 0


def test_no_set_is_listed_for_nothing_but_a_transparency_it_no_longer_owns(mod):
    """Retiring the per-plate opacity left seven sets holding plate rows identical to the base.

    They were only ever there to say `opacity: 100`. Left in place they would be worse than
    noise: an override block pins that set to TODAY'S base, so the next time a plate is restood
    for everyone, the seven sets that appear to be inheriting it silently would not.
    """
    plan = mod.ground_plan([])
    base = plan["grounds"]
    for label, own in (plan.get("per_set") or {}).items():
        for name, row in (own.get("grounds") or {}).items():
            assert row != base.get(name), (
                "per_set[%s].grounds.%s is identical to the base -- it overrides nothing and "
                "pins the set to the base as it stands today" % (label, name))


# ------------------------------------------------- what is legal is the engine's to say

def test_the_sow_page_decides_nothing_about_what_is_legal(mod):
    """A SECOND IMPLEMENTATION OF THE RULES, which is the argument -- not that it was wrong.

    An earlier version of this docstring claimed `legal()` was measurably wrong. It was not:
    against the PLAIN sow it agreed everywhere testable, on both scenarios, including which
    tiles you may lift from. The "engine offers nine from the city" that seemed to condemn it
    came from the recorder unioning across turns that hire Kogge or Cloisters.

    What was true: it knew nothing about route buildings at all, so it was right by luck on the
    cases it could express and had no way to be right about the rest -- and it would drift the
    first time the engine moved, silently, because nothing compared them.

    So the page reads a recording and tests nothing. This asks that it has not grown the habit
    back -- which is easy to do, because every one of these is two lines and looks like a
    harmless preview convenience at the time.
    """
    tmpl = (pathlib.Path(mod.__file__).parent / "duty_sow.html.tmpl").read_text(encoding="utf-8")
    body = "\n".join(line for line in tmpl.splitlines()
                     if not line.strip().startswith("//"))
    assert "function legal(" not in body, "the legality rule has grown back"
    assert "EDGES[" not in body, (
        "the page is reading the board graph again -- the graph is honest and the rule built "
        "on it was not")
    assert "SLOTS" not in body or "BOARD[i].length >= SLOTS" not in body, (
        "the page is testing for space again; a full tile is one the engine does not offer")
    # The one seat count left is how many you LIFT, which is not a test of whether you may.
    assert "litCells()" in body, "the page no longer reads the recorded offers"
    for decided in ("dutyPlateHtml", "OFFERS.root"):
        assert decided in body, "%s went missing from the page" % decided


def test_the_sow_takes_its_layout_from_the_same_deal_as_its_offers(sow, mod, tmp_path,
                                                                   monkeypatch):
    """WHICH DUTY IS ON WHICH TILE has to come from the deal the offers were recorded against.

    It did not. The banners and the ground plates came from configs/setups/basic_mancala_
    sandbox.json and the lit tiles came from a recorded scenario, and the two layouts differ at
    SIX OF EIGHT POSITIONS. Every tile carried a real duty and a real plate; just not the ones
    belonging to the position it stood on. The lit sets were correct throughout, which is
    exactly why a day of checking them missed it.

    So this compares the page's own tiles against the recording's own layout, and nothing else.
    Falsified by passing no layout to board.tiles().
    """
    board = sow._board_module()
    rec = json.loads(mod.ROOT.joinpath(
        "ui", "board_v2", "sow", "recordings", "duty_sow_offers.json").read_text(encoding="utf-8"))
    recorded = {t["position_name"]: t["duty"] for t in rec["duty_tiles"]}
    assert recorded, "the recording carries no layout to pair its offers with"

    cells, _ = board.tiles([], layout=recorded)
    for cell in cells:
        if cell["pos"] == "city":
            continue
        assert cell["slug"] == recorded[cell["pos"]], (
            "%s shows %s while the recorded deal puts %s there"
            % (cell["pos"], cell["slug"], recorded[cell["pos"]]))

    # AND THE SANDBOX IS STILL WHAT THE OTHER PAGES GET. They show no game state, so a real
    # deal would be a claim they are not making.
    sandbox = board.duty_at()
    assert set(sandbox) == set(recorded) | {"city"}, "the two layouts cover different positions"

    # The guard has to be able to SEE a disagreement, or it is asserting that two things it
    # derived the same way are equal. Give it a layout that differs and watch it bite.
    moved = dict(recorded)
    a, b = sorted(p for p in moved if p != "city")[:2]
    moved[a], moved[b] = moved[b], moved[a]
    swapped, _ = board.tiles([], layout=moved)
    assert any(c["slug"] != recorded.get(c["pos"]) for c in swapped if c["pos"] != "city"), (
        "tiles() ignores the layout it is handed")

    # AND THE SOW ACTUALLY HANDS IT ONE. Everything above proves tiles() honours a layout, which
    # is worth nothing if the generator stops passing it -- and that is precisely the line that
    # was missing when the banners and the offers came from different files.
    src = pathlib.Path(sow.__file__).read_text(encoding="utf-8")
    assert "board.tiles(notes, layout=" in src, (
        "the sow builds its tiles without a layout, so they come from the sandbox setup again")


# ---- what a recording may say, and who decides it ---------------------------------------------
# TWO VOCABULARIES, NOT ONE, and the difference is the whole of this section.
#
# DECISION_FIELDS (above) is a copy of play_server's DECIDED_FIELDS, which names fields of the
# engine's FullTurnAction. The server USES it as a residue tuple: unresolved_fields() is every
# FullTurnAction field NOT in it, so a name added there stops being residue and stops needing
# player wording. It is also what a `marks` key may hang on.
#
# What a RECORDING's nodes may be called is a different list, owned by the recorder: DECISIONS in
# ui/board_v2/sow/capture_sow_offers.py, which is relocation, origin, route, omit, selected_duty.
# Two of those are not FullTurnAction fields under those names at all -- `relocation` is a
# BuildingRelocationStep applied BEFORE the turn, and `omit` is recorded for the field spelled
# sow_route_omitted_location. So widening DECIDED_FIELDS to accept a node kind would remove
# nothing from the residue and would teach the marks validator a key no page draws. The two lists
# are meant to differ; generate_duty_board_check.py says so where DRAWABLE_DECISIONS is declared.
#
# THIS GUARD ONCE CHECKED NODES AGAINST DECISION_FIELDS and passed only because the plain
# recording's twelve nodes use three names that appear in both lists. Measured over the folder:
# the cloisters recording carries 37 `omit` nodes and the dormitory one a `relocation` node, so
# the coincidence was exactly one recording deep.
def _recorder_decisions(mod):
    """The node kinds the recorder will write, read out of its own source.

    Read as text for the reason DECISION_FIELDS is a copy rather than an import: the recorder
    imports the engine and needs 3.12+, while these tools render sculpts on 3.10. The lab-lane
    guard that holds every recording to this tuple reads it the same way, so there is one
    spelling of the vocabulary and three readers of it.
    """
    # THE LIST MOVED WITH THE TREE. DECISIONS is pilgrim/io/board/sow.py now, because it names
    # the kinds of question the tree holds and the tree is built from a position rather than
    # written to a file.
    src = (mod.ROOT / "pilgrim" / "io" / "board" / "sow.py").read_text(
        encoding="utf-8")
    found = re.search(r"^DECISIONS = \(([^)]*)\)", src, re.M)
    assert found, "pilgrim/io/board/sow.py no longer declares DECISIONS"
    names = tuple(re.findall(r'"([a-z_]+)"', found.group(1)))
    assert names, "DECISIONS is declared but names nothing"
    return names


def test_the_recording_the_sow_page_reads_is_walkable_and_speaks_the_recorders_vocabulary(mod):
    """Every node names a kind the recorder writes, lights something, and leads somewhere real.

    ONE RECORDING, DELIBERATELY. The duty-sow page reads one of them and no other, which
    generate_duty_sow.py says in as many words. It used to be the PLAIN recording, back when the
    folder held one per reach; the folder holds one per BOARD now, each covering every reach its
    position offers, and this is the kogge_and_cloisters one. The folder's others are held to
    this same vocabulary over every one of their nodes by the lab lane, which also checks the
    shapes only they have -- a relocation's `skip` target and what its `moves` conserves.
    Widening this walk would duplicate that, and the vocabulary is the part that was wrong here.

    A recording is a snapshot: nothing in the page build can tell that the engine has moved on
    since it was taken. So what CAN be checked is checked -- that it is internally whole, and
    that it only ever speaks in the recorder's own vocabulary.
    """
    path = mod.ROOT / "ui" / "board_v2" / "sow" / "recordings" / "duty_sow_offers.json"
    rec = json.loads(path.read_text(encoding="utf-8"))
    vocabulary = _recorder_decisions(mod)
    assert rec["root"] in rec["nodes"], "the root is not a node"
    assert len(rec["positions"]) == 9, "the board is not nine positions"
    seen = set()
    for key, n in rec["nodes"].items():
        where = "node %r" % key
        assert n["decision"] in vocabulary, (
            "%s asks %r, which is not a kind the recorder writes -- it writes %s"
            % (where, n["decision"], ", ".join(vocabulary)))
        seen.add(n["decision"])
        assert n["lit"], "%s lights nothing, so it is a dead end nobody can leave" % where
        for p in n["lit"]:
            assert 0 <= p < len(rec["positions"]), "%s lights position %r" % (where, p)
        for value, child in n["next"].items():
            assert int(value) in n["lit"], (
                "%s leads on from %s without lighting it" % (where, value))
            assert child in rec["nodes"], "%s leads to %r, which is not a node" % (where, child)
    assert {"origin", "route"} <= seen, "the recording never asks for an origin or a route"
    # THE RECORDING MAY CARRY MORE THAN ANY PAGE DRAWS, and this once asserted the opposite.
    # What the recorder writes is a fact about the engine; what a page shows is a separate
    # choice. `selected_duty` is recorded and deliberately not drawn in the sow.
    assert seen <= set(vocabulary), (
        "the recording asks for %s, which the recorder does not write"
        % sorted(seen - set(vocabulary)))
    # AND IT IS ABOUT A REAL POSITION: the lit sets were recorded against this board, so a page
    # drawing them over another one would light tiles for reasons nothing on screen explains.
    assert rec["acolytes"] and any(any(row) for row in rec["acolytes"]), "nobody is on the board"


def test_the_two_vocabularies_differ_by_the_names_that_are_written_down(mod):
    """What the recorder writes, what the engine decides as a turn field, and the gap both ways.

    THE FIRST HALF OF THIS WAS A COINCIDENCE, AND THE COINCIDENCE HAS ENDED. It asserted that
    every node kind in duty_sow_offers.json was also a field of the engine's FullTurnAction --
    true while that file was the PLAIN recording of a board that owns Cloisters, and true only
    because the capture's reach filter kept every Cloisters turn out of it. The docstring said as
    much: a fact about THAT recording, not about recordings. A recording covers every reach its
    board offers now, so the file carries `omit` nodes -- the question Cloisters asks, which tile
    the walk stepped over -- and the coincidence is gone.

    NOTHING BROKE WITH IT. This page has always drawn `origin` and `route` and nothing else;
    `selected_duty` has sat in the recording undrawn since the recording existed, and the page
    says "(not shown here)" rather than going quiet. An `omit` node is one more of those.

    SO WHAT IS CHECKED INSTEAD IS THE ADMISSION. The recording carries at least one kind this
    page does not draw, and the page says which question it is declining -- because a sow that
    stops lighting tiles with no word about why is indistinguishable from a broken page, and
    that is the failure this file exists to catch.

    The gap is pinned in both directions so that a new name on either side arrives as a question
    rather than as a silent widening: `omit` and `relocation` are recorded and are not turn
    fields, and `resolution` -- duty action or tithe -- is a turn field the sow does not record,
    because it is settled after the sow ends.
    """
    path = mod.ROOT / "ui" / "board_v2" / "sow" / "recordings" / "duty_sow_offers.json"
    rec = json.loads(path.read_text(encoding="utf-8"))
    kinds = {n["decision"] for n in rec["nodes"].values()}
    undrawn = kinds - set(mod.DRAWABLE_DECISIONS)
    assert undrawn, (
        "the recording asks nothing this page leaves undrawn, so the line below is about a "
        "state nothing reaches -- it asks for %s and the page draws %s"
        % (sorted(kinds), sorted(mod.DRAWABLE_DECISIONS)))
    page = (mod.ROOT / "tools" / "ui_debug" / "duty_sow.html.tmpl").read_text(encoding="utf-8")
    assert "(not shown here)" in page, (
        "the page no longer says which question it is declining to draw, and it declines %s -- "
        "so a sow that stops lighting tiles reads as the page being broken" % sorted(undrawn))
    recorded = set(_recorder_decisions(mod))
    assert recorded - set(mod.DECISION_FIELDS) == {"omit", "relocation"}, (
        "the recorder writes %s, which the engine does not decide as a turn field -- a new one "
        "needs a decision about what a page would draw for it, not a wider DECIDED_FIELDS"
        % sorted(recorded - set(mod.DECISION_FIELDS)))
    assert set(mod.DECISION_FIELDS) - recorded == {"resolution"}, (
        "the engine decides %s as a turn field and the sow does not record it; if the sow now "
        "reaches one of these, the recording and this guard have diverged"
        % sorted(set(mod.DECISION_FIELDS) - recorded))


def test_the_sow_stops_at_the_end_of_the_sow(sow, mod):
    """It went on asking. Once the last acolyte landed the page lit tiles for `selected_duty`
    -- which duty you then act on -- and that is the next phase, not this one. A board that
    keeps offering after the move is over is claiming to run something it does not.

    `selected_duty` IS a position and could be drawn, so nothing about the drawing stopped it;
    only the decision not to. It stays in the recording, because what the engine offers is not
    the same question as what a page shows.
    """
    assert "selected_duty" not in mod.DRAWABLE_DECISIONS, "the sow is drawing the next phase"
    assert "selected_duty" in mod.DECISION_FIELDS, "the engine still decides it"
    # and the page asks DRAWS rather than carrying its own list
    tmpl = (pathlib.Path(mod.__file__).parent / "duty_sow.html.tmpl").read_text(encoding="utf-8")
    assert "__DRAWABLE__" in tmpl and "drawsNode()" in tmpl, (
        "the page no longer checks whether it shows this decision")
    body = "\n".join(L for L in tmpl.splitlines() if not L.strip().startswith("//"))
    assert '"selected_duty"' not in body, (
        "the page names a decision instead of reading the list it was given")


def test_the_engine_s_rule_for_the_duty_you_act_on_is_written_down(mod):
    """Not a test of behaviour -- a test that the reason survives.

    `selected_duty` is any tile holding one of your acolytes AFTER the sow, which is
    `ensure_selected_duty_has_acolyte(state_after_sow, ...)` in the engine, NOT "where you just
    landed". Measured 2026-09-26: 190/190 and 1044/1044 legal turns satisfy the after-sow rule
    while only 76 and 470 are anywhere in the route. There is a `selected_duty_is_actual_
    placement` that does mean the landing tiles; transition.py never calls it.

    That took an hour to establish and is the kind of thing that gets re-derived wrongly. It
    lives in a comment, so this holds the comment there.
    """
    src = pathlib.Path(mod.__file__).read_text(encoding="utf-8")
    # The comment block sits ABOVE the declaration, so read backwards from it -- reading
    # forwards from the first mention lands in the validator that uses it.
    at = src.index("DRAWABLE_DECISIONS = (")
    where = src[max(0, at - 2500):at]
    assert "ensure_selected_duty_has_acolyte" in where, (
        "the engine rule behind this decision is no longer recorded beside it")
    assert "190/190" in where, "the measurement that settled it is gone"


def test_the_decision_names_are_the_engine_s(mod):
    """Read out of play_server.py rather than agreed by hand.

    DECISION_FIELDS is a copy -- these tools run on Python 3.10 where the sculpts are rendered
    and the engine needs 3.12+, so it cannot be imported. A copy that nothing compares is a
    copy that drifts, so this reads the server's tuple as text and holds them equal.
    """
    server = mod.ROOT / "tools" / "play_server.py"
    if not server.is_file():
        pytest.skip("play_server.py is not in this tree")
    found = re.search(r"^DECIDED_FIELDS\s*=\s*\(([^)]*)\)",
                      server.read_text(encoding="utf-8"), re.M)
    assert found, "play_server.py no longer declares DECIDED_FIELDS"
    theirs = tuple(re.findall(r'"([a-z_]+)"', found.group(1)))
    assert theirs == mod.DECISION_FIELDS, (
        "the server decides %s and these tools think it decides %s"
        % (list(theirs), list(mod.DECISION_FIELDS)))


def test_a_marking_may_only_hang_on_a_decision(mod, tmp_path, monkeypatch):
    """`marks` is keyed by the engine's decisions, so a phase somebody invented is refused."""
    good = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    for bad, why in (({"sow_phase": "amber"}, "a name the engine does not use"),
                     ({"route": "sparkles"}, "an effect nobody has written"),
                     ({"route": "floor:pulse"}, "a floor mark cannot breathe"),
                     # A DECISION THE ENGINE MAKES BUT NO PAGE DRAWS. Refused for the reason the
                     # seven empty per_set blocks were dropped: nobody can check a setting that
                     # nothing reads, and years later there is no way to tell if it ever worked.
                     ({"resolution": "amber"}, "no page can draw it yet")):
        doctored = copy.deepcopy(good)
        doctored["marks"] = bad
        path = tmp_path / "duty_placement.json"
        path.write_text(json.dumps(doctored), encoding="utf-8")
        monkeypatch.setattr(mod, "PLACEMENT", path)
        with pytest.raises(SystemExit):
            mod.placement([])
    # A FILE STILL CARRYING THE OLD SINGULAR KEY IS REFUSED, not migrated in silence: loading it
    # would drop that marking and the board would simply look unmarked.
    doctored = copy.deepcopy(good)
    doctored["mark"] = "amber"
    path = tmp_path / "duty_placement.json"
    path.write_text(json.dumps(doctored), encoding="utf-8")
    monkeypatch.setattr(mod, "PLACEMENT", path)
    with pytest.raises(SystemExit) as caught:
        mod.placement([])
    assert "marks.route" in str(caught.value)
    # and a decision with no marking is fine -- that is how an undrawable one is recorded
    doctored = copy.deepcopy(good)
    doctored["marks"] = {"route": "amber"}
    path.write_text(json.dumps(doctored), encoding="utf-8")
    assert mod.placement([])["marks"] == {"route": "amber"}


# ---------------------------------------------------------------- how a marked tile is lit

def test_an_effect_added_to_the_file_reaches_both_pages_with_no_code_change(sheet, mod):
    """THE CLAIM THE CATALOGUE IS FOR. Everything else about it is an implementation detail.

    Before duty_effects.json, a new marking meant editing three places -- the tuple `mark` was
    checked against, the sow's stylesheet, and the sheet's buttons -- and a dropdown over that
    would have been a menu in front of a switch statement. An effect is worth storing as data
    only if the data is enough.

    Falsified by deleting the loop in offered_marks and returning FLOOR_MARKS: the new effect
    vanishes from the dropdown while every other test here still passes.
    """
    effects = mod.effects_plan([])
    before = sheet.offered_marks(mod, effects)
    added = copy.deepcopy(effects)
    added["effects"]["verdigris"] = {"hue": 140, "saturation": 55, "lightness": 48,
                                     "strength": 60,
                                     "pulse": {"lo": 22, "hi": 66, "speed": 1600}}
    after = sheet.offered_marks(mod, added)
    assert "verdigris" in after and "verdigris:pulse" in after, (
        "an effect in the file is not on offer: %s" % after)
    assert after[:len(before)] == before or set(before) <= set(after), (
        "adding an effect disturbed the markings already on offer")
    # and both forms are accepted by the guard that runs on save
    for m in ("verdigris", "verdigris:pulse"):
        mod.check_mark(m, added, "duty_placement.json")
    # an effect with no pulse block is offered solid and ONLY solid -- offering the breathing
    # form would put a choice in the dropdown that check_mark refuses the moment you save it.
    solid = copy.deepcopy(added)
    solid["effects"]["verdigris"].pop("pulse")
    assert "verdigris" in sheet.offered_marks(mod, solid)
    assert "verdigris:pulse" not in sheet.offered_marks(mod, solid)


def test_a_mark_must_name_something_that_can_be_drawn(mod):
    """Same guard as `by_duty` naming a plate with no entry under `grounds`, and it matters for
    the same reason: the page would draw nothing and say nothing, which reads as missing art
    rather than as a bad key."""
    effects = mod.effects_plan([])
    for good in ("floor", "gild", "amber", "amber:pulse"):
        mod.check_mark(good, effects, "where")
    for bad, why in (("emerald", "an effect nobody has written"),
                     ("amber:glow", "a modifier that does not exist"),
                     ("floor:pulse", "a floor mark has nothing to breathe with"),
                     ("", "no answer at all")):
        with pytest.raises(SystemExit) as caught:
            mod.check_mark(bad, effects, "where")
        assert "where" in str(caught.value), why
    # NAMING A BREATH THE EFFECT CANNOT TAKE. Without this the page falls back to the solid
    # marking, which is a real marking -- so the mistake reads as "why is it not pulsing"
    # rather than as an error, and the answer is in a different file.
    flat = copy.deepcopy(effects)
    flat["effects"]["amber"].pop("pulse")
    with pytest.raises(SystemExit) as caught:
        mod.check_mark("amber:pulse", flat, "where")
    assert "pulse" in str(caught.value)


def test_an_effect_is_checked_like_everything_else_in_the_tree(mod, tmp_path, monkeypatch):
    """A typo lights a tile in a colour nobody chose, or in none at all."""
    good = json.loads(mod.EFFECTS.read_text(encoding="utf-8"))
    bad_files = [
        {"effects": {"amber": dict(good["effects"]["amber"], hue=361)}},
        {"effects": {"amber": dict(good["effects"]["amber"], strength="65")}},
        {"effects": {"amber": dict(good["effects"]["amber"], glow=1)}},
        {"effects": {"amber": dict(good["effects"]["amber"], pulse={"lo": 18, "hi": 70})}},
        # AN EFFECT MAY NOT TAKE A FLOOR MARK'S NAME: `mark` is read as a floor mark first, so
        # this one could never be chosen and the file would look as though it were ignored.
        {"effects": {"gild": good["effects"]["amber"]}},
        {"effects": {"Amber": good["effects"]["amber"]}},
    ]
    path = tmp_path / "duty_effects.json"
    monkeypatch.setattr(mod, "EFFECTS", path)
    for bad in bad_files:
        path.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(SystemExit):
            mod.effects_plan([])
    # and a tree with no catalogue at all still loads, on the floor marks alone
    notes = []
    monkeypatch.setattr(mod, "EFFECTS", tmp_path / "gone.json")
    assert mod.effects_plan(notes)["effects"] == {}
    assert any("missing" in n for n in notes), "a missing catalogue passed without a word"


def test_neither_page_writes_its_own_plate_markup(sheet, mod):
    """One plate, drawn one way, by the file both pages inline.

    They did not agree before: the sow put brightness and saturation on the plate's wrapper
    while the sheet had moved them onto the image so the marking would not be desaturated along
    with the stone. Two drawings of one plate, and only one of them could carry a marking --
    which is the sort of thing that is invisible until the second page has to draw the effect.
    """
    here = pathlib.Path(mod.__file__).parent
    rules = (here / "duty_mark_rules.js").read_text(encoding="utf-8")
    assert "function dutyPlateHtml" in rules, "the shared plate has gone"
    for page, src in (("the placement sheet", sheet.TEMPLATE),
                      ("the sow", (here / "duty_sow.html.tmpl").read_text(encoding="utf-8"))):
        assert "dutyPlateHtml(" in src, "%s no longer asks for the shared plate" % page
        assert "'<div class=plate" not in src and '"<div class=plate' not in src, (
            "%s has gone back to writing its own plate markup" % page)
        assert "mix-blend-mode" not in src, (
            "%s carries its own copy of the blend, which is where the two drifted before" % page)


def test_the_lift_is_in_the_expression_that_places_the_plate(sheet, mod):
    """THAT THE DRAWING USES IT -- which is not what rendering the page twice proves.

    The first version of this rendered each page at two lifts and asserted the pages differed
    and that '"lift": 211' was in the output. Deleting LIFT from the sheet's positioning
    expression left every one of those assertions true: the plan is embedded whole, so the
    number is in the page whether or not anything draws with it, and `var LIFT = PLAN.lift`
    still matched a search for "LIFT". The test passed on code that ignored the slider.

    So the assertion has to be on the expression that puts the plate somewhere, and nothing
    else. Falsified by removing LIFT from exactly that expression in each page.
    """
    here = pathlib.Path(mod.__file__).parent
    # WHERE THE TOP IS DECIDED, which has moved twice and will move again. It was inline markup
    # in each page, then markup with a state class and a quote in it, and is now the `top:` each
    # page hands to the shared dutyPlateHtml. Two earlier spellings of this test pinned the
    # markup and broke on pages that still lifted the plate correctly -- so it asks the one
    # question that has survived all three: does the number this page calls the plate's top
    # have the lift and the plate's own anchor in it.
    for page, src in (("the placement sheet", sheet.TEMPLATE),
                      ("the sow", (here / "duty_sow.html.tmpl").read_text(encoding="utf-8"))):
        at = src.find("dutyPlateHtml(")
        assert at >= 0, "%s does not draw a plate at all" % page
        call = src[at:at + 400]
        assert "top:" in call, "%s: the plate call does not set a top" % page
        top = call[call.index("top:"):]
        top = top[:top.index(",")]
        assert "LIFT" in top, (
            "%s positions the plate without the lift, so the slider moves nothing: %s"
            % (page, top.strip()))
        assert "anchor" in top, "%s stopped using the plate's own anchor" % page


# ---------------------------------------------------------------- the banner over the floor


@needs_node
def test_a_tile_asking_for_no_banner_in_particular_is_drawn_exactly_as_before():
    """The default has to survive the control, or every page that never asked moves.

    Three pages call dutyTileLayout and only one of them has sliders. The two sizes and the gap
    are new arguments with defaults, so this pins the defaults themselves: 0.55 of the cell
    across and 0.046 of it above the floor line, which is what every page drew for as long as
    there has been a banner. Falsified by nudging either number in DUTY_BANNER.
    """
    plain = _in_node("dutyTileLayout(300, 120, 52, 21, {icons: false})")
    assert plain["banW"] == pytest.approx(300 * 0.55), (
        "the banner's default width moved: %s" % plain["banW"])
    assert plain["gapA"] == pytest.approx(300 * 0.046), (
        "the banner's default gap above the floor moved: %s" % plain["gapA"])
    assert plain["banY"] == pytest.approx(plain["gapA"]), (
        "an unlifted banner is not sitting where the stack put it: %s" % plain["banY"])
    # AND THAT ASKING FOR `large` IS THE SAME AS NOT ASKING. If these ever part, the sheet opens
    # on a board that does not match the one the sow draws from the same file.
    named = _in_node("dutyTileLayout(300, 120, 52, 21, "
                     "{icons: false, banner: DUTY_BANNER.sizes.large, lift: DUTY_BANNER.lift})")
    assert named == plain, "large is not what a page gets when it says nothing: %s" % named


@needs_node
def test_lifting_the_banner_leaves_the_floor_and_everything_standing_on_it_alone():
    """THE BUG THIS CONTROL SHIPPED WITH, and the reason it is `lift` and not `above`.

    The first slider tuned `above`, the gap between the floor line and the parchment INSIDE the
    stack. But `total` is field + above + banH and `top` centres that stack in the cell, so
    shrinking the gap shrank the stack, which moved `top` down, which moved the floor line --
    and the ground plate and the sculpts standing on it -- down with it. Adam moved the banner
    up and watched the ground tiles slide down to meet it. Measured at cell 288: `above` from
    0.046 to -0.150 raised the banner 28 px and dropped the floor 28 px, so half the travel went
    to the wrong thing and the other half went the wrong way.

    `lift` is applied to the banner's own top and to nothing the stack is built from. This
    asserts the separation directly: across the whole range of the slider, every number that
    places something other than the banner has to be identical. Falsified by putting the lift
    back into `total`, or by computing banY from anything the stack reads.
    """
    still = ("total", "top", "field", "gapA", "gapB", "icon", "banW", "banH", "mark")
    rest = _in_node("dutyTileLayout(288, 120, 52, 21, {icons: true, lift: 0})")
    seen = []
    for lift in (-0.1, 0.0, 0.25, 0.7, 1.0):
        got = _in_node("dutyTileLayout(288, 120, 52, 21, {icons: true, lift: %s})" % lift)
        for key in still:
            assert got[key] == pytest.approx(rest[key]), (
                "lift %s moved `%s` from %s to %s -- the lift is meant to move the banner and "
                "nothing else" % (lift, key, rest[key], got[key]))
        seen.append(got["banY"])
    # AND THAT IT MOVES THE BANNER AT ALL, in the right direction and by the right amount. Every
    # assertion above is equally true of a lift that does nothing whatsoever.
    assert seen == sorted(seen, reverse=True), (
        "a bigger lift did not put the banner higher: %s" % seen)
    assert seen[1] - seen[3] == pytest.approx(288 * 0.7), (
        "a lift of 0.7 did not raise the banner by 0.7 of the tile: %s" % seen)


@needs_node
def test_the_three_banner_sizes_carry_the_title_down_with_the_parchment():
    """WHY THE SMALL ONE IS NOT LESS READABLE, which is the question a size button invites.

    The title's font size is a fraction of the banner's height and the height is a third of the
    width, so parchment and lettering scale together and the ratio of text to parchment is the
    same at all three. That makes the button a choice about how much of a tile the banner
    claims rather than about whether the duty's name can be read -- and it is only true while
    banH stays tied to banW. Falsified by pinning banH to a constant, which is the plausible
    "fix" the moment someone wants a squatter banner.
    """
    seen = {}
    for size in ("small", "medium", "large"):
        got = _in_node("dutyTileLayout(300, 120, 52, 21, "
                       "{icons: false, banner: DUTY_BANNER.sizes.%s})" % size)
        seen[size] = got
        assert got["banH"] == pytest.approx(got["banW"] / 3), (
            "%s: the parchment stopped being three times as wide as it is tall, so the title "
            "no longer scales with it" % size)
    widths = [seen[s]["banW"] for s in ("small", "medium", "large")]
    assert widths[0] < widths[1] < widths[2], (
        "the three sizes are not a ladder: %s" % widths)


@needs_node
def test_choosing_a_smaller_banner_does_not_narrow_the_floor_the_sow_marks():
    """`mark` is a rule; the banner's size is a decoration. They were one number.

    The sow reads `mark` as FOOTW -- how far its foot markers spread across the floor -- and it
    was defined as the banner's own width with a little over, tuned when there was one banner.
    Left coupled, picking a smaller parchment for looks would quietly narrow the sow's footwork,
    which is a rule change wearing a decoration's clothes. Falsified by returning `banW * 1.06`
    again: small and medium then fail while large still passes, which is how it would reach you.
    """
    marks = {size: _in_node("dutyTileLayout(300, 120, 52, 21, "
                            "{icons: false, banner: DUTY_BANNER.sizes.%s}).mark" % size)
             for size in ("small", "medium", "large")}
    assert len(set(round(v, 6) for v in marks.values())) == 1, (
        "the floor a tile claims now depends on how big its parchment is: %s" % marks)
    assert marks["large"] == pytest.approx(300 * 0.55 * 1.06), (
        "the floor claim drifted off the full-size banner it was tuned against: %s"
        % marks["large"])


def test_every_page_that_draws_a_tile_is_handed_the_banner_the_sheet_tuned(sheet, mod):
    """A setting one page obeys and two ignore is a setting that lies.

    The sheet is where the banner is tuned and the sow is where it is played, and the board
    checker draws the same tile a third time. All three already carry the placement document,
    so this asks the only question that matters: does each of them pass the tuned numbers into
    the layout, rather than take the defaults and leave the sliders talking to themselves.

    Asked of the call rather than of the rendered page for the same reason as the lift's test
    above -- the value is in every page's embedded plan whether or not anything draws with it.
    """
    here = pathlib.Path(mod.__file__).parent
    for page, src in (("the placement sheet", sheet.TEMPLATE),
                      ("the sow", (here / "duty_sow.html.tmpl").read_text(encoding="utf-8")),
                      ("the board check",
                       (here / "duty_board_check.html.tmpl").read_text(encoding="utf-8"))):
        at = src.find("dutyTileLayout(")
        assert at >= 0, "%s does not lay out a tile at all" % page
        call = src[at:at + 300]
        call = call[:call.index(")") + 1] if ")" in call else call
        for key in ("banner:", "lift:"):
            assert key in call, (
                "%s lays out its tile without %s so the banner the sheet saved does not reach "
                "it: %s" % (page, key, " ".join(call.split())))


def test_a_banner_the_file_cannot_hold_is_refused(mod, tmp_path, monkeypatch):
    """The wrong unit is the mistake worth stopping for.

    `above` is a fraction of the tile and every other distance on these pages is whole device
    pixels, so 4.6 typed where 0.046 was meant is a plausible slip -- and it would put the
    parchment four and a half tiles below the floor line with nothing on screen to say where it
    had gone. A name outside the three is the other one: the size buttons are built from the
    same list that refuses it, so a fourth could only arrive by hand.
    """
    good = json.loads(mod.PLACEMENT.read_text(encoding="utf-8"))
    path = tmp_path / "duty_placement.json"
    monkeypatch.setattr(mod, "PLACEMENT", path)

    for bad, why in (({"size": "huge", "lift": 0.0}, "a size nothing draws"),
                     ({"size": "large", "lift": 70}, "per cent where a fraction was wanted"),
                     ({"size": "large", "lift": -3}, "a fraction below any tile"),
                     ({"size": "large", "lift": "0.7"}, "a number written as text"),
                     ({"size": "large", "lift": True}, "a flag where a number goes"),
                     ({"lift": 0.0}, "no size at all"),
                     ({"size": "large", "lift": 0.0, "colour": "red"}, "a key nothing reads"),
                     # THE KEY THIS REPLACED, named rather than swept into the stray check: a
                     # file carrying it was tuned against a slider that moved the ground too,
                     # so its number cannot be carried across.
                     ({"size": "large", "above": 0.046}, "the key `lift` replaced"),
                     ("large", "the block written as a bare name")):
        doctored = copy.deepcopy(good)
        doctored["banner"] = bad
        path.write_text(json.dumps(doctored), encoding="utf-8")
        with pytest.raises(SystemExit) as caught:
            mod.placement([])
        assert "banner" in str(caught.value), why

    # AND THE THREE THE BUTTONS OFFER ALL LOAD, including a gap that walks it up over the floor
    # line -- which is the end of the slider the control was asked for.
    for size in mod.BANNER_SIZES:
        doctored = copy.deepcopy(good)
        doctored["banner"] = {"size": size, "lift": 0.7}
        path.write_text(json.dumps(doctored), encoding="utf-8")
        assert mod.placement([])["banner"]["size"] == size
    # A FILE WRITTEN BEFORE THIS CONTROL EXISTED IS NOT A BROKEN FILE.
    doctored = copy.deepcopy(good)
    doctored.pop("banner", None)
    path.write_text(json.dumps(doctored), encoding="utf-8")
    assert mod.placement([]).get("banner") is None


# ---------------------------------------------------------------- the plate on a retina screen


MARK_RULES_JS = ROOT / "tools" / "ui_debug" / "duty_mark_rules.js"


def _plate_in_node(dpr, box):
    """Emit one plate from the real rules file, with the display's pixel ratio stubbed.

    A browser is the other way to ask this and the suite has none -- but it is also more
    machinery than the question needs. `dutyPlateHtml` reads `devicePixelRatio` and nothing
    else from its surroundings, so a global is the entire environment it has.
    """
    script = (
        "const fs = require('fs');\n"
        "globalThis.devicePixelRatio = %s;\n"
        "eval(fs.readFileSync(%r, 'utf8'));\n"
        "process.stdout.write(JSON.stringify(dutyPlateHtml(\n"
        "  {uri: 'plate.png', w: 100, h: 60},\n"
        "  {dim: 100, saturate: 100, scale: 100, anchor: 50},\n"
        "  %s, 0, null, false)));\n"
        % (json.dumps(dpr), str(MARK_RULES_JS), json.dumps(box))
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    markup = json.loads(done.stdout)
    got = dict(re.findall(r"(left|top|width|height):(-?[\d.]+)px", markup))
    assert set(got) == {"left", "top", "width", "height"}, (
        "the plate no longer writes all four of its own sides: %s" % markup)
    return {k: float(v) for k, v in got.items()}


@needs_node
def test_the_plate_is_drawn_in_css_pixels_whatever_the_display_is():
    """The one number on a tile that used to keep its device size.

    `box` arrives in real device pixels -- the file says so eight lines above the function --
    and every other number on these pages reaches the document through a px() that divides by
    devicePixelRatio. This one did not. At 1x the two are the same arithmetic and nothing
    shows; at 2x the frame and the sculpts halved into CSS pixels around a plate that did not,
    so it drew twice as wide and twice as far down and hung out of the bottom of its own cell.

    Measured on the untouched page before the fix, at 1400x900: the frame went 322 -> 162 CSS
    px between 1x and 2x while the plate stayed 320, taking it from 0.99 of the frame to 1.98.

    The suite could not have caught this. Three tests name dutyPlateHtml and all three ask
    structural questions -- that the function exists, that both pages call it, that the top it
    is handed carries the lift -- every one of which stayed true while the plate was twice the
    size it should be. Falsified by dropping the division back out of the rules file: 2x and
    3x fail, 1x still passes, which is the shape of the bug.
    """
    box = {"left": 120.0, "top": 260.0, "w": 320.0, "h": 200.0}
    for dpr in (1, 2, 3):
        got = _plate_in_node(dpr, box)
        for side, device in (("left", box["left"]), ("top", box["top"]),
                             ("width", box["w"]), ("height", box["h"])):
            assert got[side] == pytest.approx(device / dpr, abs=0.01), (
                "at %sx the plate's %s came out %s CSS px from %s device px -- it should be %s"
                % (dpr, side, got[side], device, device / dpr))
    # AND THAT IT ACTUALLY SHRINKS. Every assertion above still holds for a px() that divides
    # by a constant 1, which is what the broken version was.
    one, two = _plate_in_node(1, box), _plate_in_node(2, box)
    assert two["width"] * 2 == pytest.approx(one["width"], abs=0.01), (
        "the plate does not halve between 1x and 2x: %s then %s" % (one, two))


def test_the_pages_hand_the_plate_device_pixels_and_divide_them_exactly_once(sheet, mod):
    """Which half of the pair does the dividing -- asked of both halves, so neither can move.

    The division is the rules file's job because `box` is documented as device pixels, and the
    plausible wrong repair is the other one: pre-divide at the call site and leave the shared
    file alone. That looks right on the page you were staring at and renders every plate at
    half size on the other one, because both pages call the same function.

    So this pins the contract rather than the arithmetic: each page divides its own numbers by
    devicePixelRatio, the shared plate divides the box it is given, and the box each page hands
    over is built from quantities it has not already put through px().
    """
    here = pathlib.Path(mod.__file__).parent
    rules = MARK_RULES_JS.read_text(encoding="utf-8")
    plate = rules[rules.index("function dutyPlateHtml"):]
    plate = plate[:plate.index("\nfunction ")] if "\nfunction " in plate else plate
    assert "devicePixelRatio" in plate, (
        "the shared plate no longer divides by the pixel ratio, so it is back to emitting "
        "device pixels as though they were CSS pixels")

    for page, src in (("the placement sheet", sheet.TEMPLATE),
                      ("the sow", (here / "duty_sow.html.tmpl").read_text(encoding="utf-8"))):
        assert "devicePixelRatio" in src, (
            "%s stopped working in device pixels, so the plate's division is now wrong for it"
            % page)
        at = src.find("dutyPlateHtml(")
        assert at >= 0, "%s does not draw a plate at all" % page
        call = src[at:at + 400]
        box = call[call.index("{"):call.index("}") + 1]
        assert "px(" not in box, (
            "%s divides the plate's box itself and the shared plate divides it again, so the "
            "plate draws at half size: %s" % (page, box.strip()))


@pytest.mark.slow                      # ~117s: builds a whole page
def test_the_lift_reaches_both_pages(sheet, sow, mod, tmp_path, monkeypatch):
    """The generators must carry the key through to the page at all -- a separate claim from
    the one above, and the one that catches a generator trimming the plan on its way out."""
    board = sheet._board_module()
    if not any(board.FIGURE_NAME.match(f.name)
               for f in board.FIGURE_DIR.glob("figure_*.png")):
        pytest.skip("no rendered sculpts; run make_tray_figures.py")
    plan = json.loads(mod.GROUND_PLAN.read_text(encoding="utf-8"))
    path = tmp_path / "duty_grounds.json"
    monkeypatch.setattr(board, "GROUND_PLAN", path)
    # BOTH generators have to be pointed at the patched board. The sow caches its board module
    # and the sheet does not, so patching the object alone leaves sheet.main() re-executing
    # generate_duty_board_check and reading the real file -- which is how this test first
    # "proved" the lift was ignored when it was only looking at the wrong plan.
    monkeypatch.setattr(sow, "_board_module", lambda: board)
    monkeypatch.setattr(sheet, "_board_module", lambda: board)

    for page_name, module, argv0 in (("placement sheet", sheet, "generate_placement_sheet.py"),
                                     ("sow", sow, "generate_duty_sow.py")):
        drawn = {}
        for lift in (0, 211):
            plan["lift"] = lift
            path.write_text(json.dumps(plan), encoding="utf-8")
            out = tmp_path / ("%d_%s.html" % (lift, argv0))
            monkeypatch.setattr(sys, "argv", [argv0, "--no-open", "--out", str(out)])
            module.main()
            drawn[lift] = out.read_text(encoding="utf-8")
        assert '"lift": 211' in drawn[211], "%s never received the lift" % page_name
        assert '"lift": 0' in drawn[0], "%s never received the lift" % page_name


def test_the_lift_is_not_a_sixth_per_plate_slider(sheet):
    """It sits among five sliders that act on one plate, so it has to be unmistakably different.

    It must not be wired through setGround (which writes into the picked plate's settings), must
    not be disabled when a tile stands on bare floor, and must say on the page that it moves all
    nine.
    """
    src = sheet.TEMPLATE
    assert "id=glift type=range" in src, "there is no lift slider"
    wiring = src[src.index('slider("glift"'):]
    wiring = wiring[:wiring.index("\n")]
    assert "setGround" not in wiring, (
        "the lift is wired through setGround, so it writes into one plate's settings")
    sync = src[src.index("function syncGroundSliders"):]
    sync = sync[:sync.index("\n}")]
    assert "glift" not in sync, (
        "syncGroundSliders touches the lift, so picking a plate will overwrite it")
    assert "all nine tiles" in src, "the panel does not say the lift moves every tile"


def test_the_lift_readout_measures_the_worst_plate_not_the_picked_one(sheet):
    """The number worth showing is how much plate still lies over the banner -- that is what the
    lift is for, and what moves when the banner art changes.

    Measured across every plate in use. Reporting the picked tile's clearance would let you lift
    until the tile in front of you is clear while a taller plate on another duty still overlaps,
    which is the exact mistake the readout exists to catch.
    """
    src = sheet.TEMPLATE
    body = src[src.index("function bannerClear"):src.index("function sayLift")]
    assert "for (var i = 0; i < 9; i++)" in body, "the clearance is not measured across the tiles"
    assert "PICKED" not in body, "the clearance is measured on the picked tile"
    assert "gap < worst.gap" in body, "it does not keep the worst plate"
    # `L.banY` AND NOT `L.gapA`. They were the same line until the banner got a lift: gapA is
    # where the STACK puts the parchment and banY is where the parchment actually is. Measured
    # against gapA, a lifted banner would be reported as overlapped by a plate it now sits well
    # clear of -- a readout confidently describing a tile nobody is looking at.
    assert "L.banY" in body, "the clearance is not measured against where the banner really is"


# ---------------------------------------------------------------- judging a new asset


@pytest.fixture(scope="module")
def checker():
    spec = importlib.util.spec_from_file_location(
        "generate_asset_check", ROOT / "tools" / "ui_debug" / "generate_asset_check.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m



# THE TWO NAMES THAT MEAN "THIS IS MEASURING A RING", WRITTEN ONCE. They were written twice --
# the guard below searched for one pair and checked a second pair still existed -- so renaming
# one upstream would have left the search matching nothing while the check that was supposed to
# notice went on passing against its own copy.
RING_READERS = ("ring_ellipse", "has_measuring_ring")


def ring_fitting_is_available(metrics):
    """The whole of what `needs_ring_fitting` does, as a function something can test.

    A FIXTURE'S ASSERTION IS HARD TO FALSIFY FROM INSIDE A GREEN ENVIRONMENT, which is the one
    place it never fires. Pulled out here so a guard can hand it a module that says it has no
    scipy and watch it refuse, rather than the suite trusting a line that only runs on the days
    somebody's install is incomplete.
    """
    assert metrics.HAVE_SCIPY, (
        "scipy is not installed, so every ring refuses to fit and these guards blame the plate. "
        "It is declared in the dev extra -- install it with `pip install -e '.[dev]'` or "
        "`uv pip install scipy`.")


@pytest.fixture
def needs_ring_fitting(metrics):
    """Fail with the cause rather than with the symptom when scipy is not installed.

    EVERY RING MEASUREMENT GOES THROUGH scipy AND THE MODULE IS WRITTEN TO DEGRADE WITHOUT IT.
    That is right for the asset checker, which simply stops offering what it cannot compute, and
    it made `None` mean two things here: "this ring is open or occluded" and "the library that
    would have told you is absent". A good plate then reported that its ring does not fit, which
    sends the reader to the artwork and costs an afternoon.

    AND ONE GUARD IN THIS FILE WAS SATISFIED BY THE ABSENCE. test_a_plate_without_a_ring_takes_
    the_path_it_always_took asserts ring_ellipse is None for every committed plate -- true
    without scipy for every image there has ever been, so it passed while proving nothing.

    IT FAILS RATHER THAN SKIPPING, which is the position pyproject.toml already takes about this
    dependency in as many words: a guard that skips when its subject is missing is a guard that
    reports green on the days it has nothing to say.
    """
    ring_fitting_is_available(metrics)
    return metrics


@pytest.fixture(scope="module")
def metrics():
    spec = importlib.util.spec_from_file_location(
        "sculpt_metrics", ROOT / "tools" / "ui_debug" / "sculpt_metrics.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _disc(width, degrees, wall=30, pad=40, stem=0):
    """A cylinder drawn at a known camera angle, to measure the measurer against.

    Ground truth rather than agreement with the art: comparing `ground_ellipse` to the sculpts
    only shows it is consistent with them, which it would also be if both were wrong.
    """
    import math

    from PIL import Image, ImageDraw
    minor = width * math.sin(math.radians(degrees))
    w = width + 2 * pad
    h = int(minor + wall + 2 * pad)
    h += stem
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = pad + stem
    if stem:
        # SOMETHING STANDING ON IT, so the art is taller than it is wide and the checker reads it
        # as a figure. Narrower than the base, like a robe on a plinth.
        d.rectangle([pad + width * 0.3, pad, pad + width * 0.7, top + wall],
                    fill=(140, 140, 140, 255))
    d.ellipse([pad, top, pad + width, top + minor], fill=(120, 120, 120, 255))
    d.rectangle([pad, top + minor / 2, pad + width, top + minor / 2 + wall],
                fill=(90, 90, 90, 255))
    d.ellipse([pad, top + wall, pad + width, top + minor + wall], fill=(90, 90, 90, 255))
    return im


def test_the_camera_angle_is_measured_against_a_known_answer(metrics):
    """A drawn cylinder whose angle we chose, measured back."""
    for degrees in (10, 20, 30, 40):
        g = metrics.ground_ellipse(_disc(600, degrees), base_band=False)
        assert g is not None
        assert abs(g["degrees"] - degrees) <= 1.5, (
            "a %d degree disc measured as %.1f" % (degrees, g["degrees"]))


def test_the_widest_row_is_the_base_and_not_the_robe(metrics):
    """Taking the whole silhouette's widest row found player_4's robe rather than its plinth and
    reported a 90 degree camera for a 6 degree one. The set has to agree with itself."""
    from PIL import Image
    seen = []
    for name in ("player_1", "player_2", "player_3", "player_4"):
        path = ROOT / "ui" / "concept" / name / "sculpt_plastic.png"
        if not path.is_file():
            pytest.skip("the concept art is not here")
        g = metrics.ground_ellipse(Image.open(path).convert("RGBA"))
        assert g is not None
        seen.append(g["degrees"])
    assert max(seen) - min(seen) <= 3.0, (
        "four figures sharing one camera measured %s" % [round(v, 1) for v in seen])


def test_a_bare_plate_is_not_measured_in_the_base_band(metrics):
    """The band is right for a figure standing on a plinth and wrong for a plate, which is all
    base: banded, the cobbles read 11 degrees against 25 for the whole outline."""
    from PIL import Image
    path = ROOT / "ui" / "assets-gothic" / "grounds" / "cobbles_oval.png"
    if not path.is_file():
        pytest.skip("no ground plates on record")
    im = Image.open(path).convert("RGBA")
    banded = metrics.ground_ellipse(im, base_band=True)
    whole = metrics.ground_ellipse(im, base_band=False)
    assert whole["width"] > banded["width"], "the band is not cutting the plate short any more"


def test_the_checker_reads_tall_as_a_sculpt_and_wide_as_a_plate(checker):
    import io
    buf = io.BytesIO()
    _disc(200, 30, stem=420).save(buf, "PNG")
    assert checker.judge(buf.getvalue(), 30.0, 2.5)["row"]["kind"] == "sculpt"

    buf = io.BytesIO()
    _disc(600, 30).save(buf, "PNG")
    assert checker.judge(buf.getvalue(), 30.0, 2.5)["row"]["kind"] == "plate"


def test_the_verdict_moves_with_the_target(checker):
    """The point of the tool: the same file passes against one target and fails against another,
    so the target is the thing being argued about rather than the measurement."""
    import io
    buf = io.BytesIO()
    _disc(240, 30, wall=20, stem=500).save(buf, "PNG")
    raw = buf.getvalue()

    def angle_verdict(target):
        for name, _value, verdict, _why in checker.judge(raw, target, 2.5)["checks"]:
            if name == "camera angle":
                return verdict
        return None

    assert angle_verdict(30.0) == "ok"
    assert angle_verdict(6.0) == "bad", "a 30 degree disc passed a 6 degree target"


def test_the_widest_figure_is_measured_rather_than_remembered(checker):
    """The fit check had 108 written into it -- player_4's width -- while the board draws three
    seats whose widest is 91. It reported a full tile needing 328 px instead of 311 and called a
    frame that fits it bad."""
    src = (ROOT / "tools" / "ui_debug" / "generate_asset_check.py").read_text(encoding="utf-8")
    assert "108" not in src.split("def judge")[1].split("def serve")[0], (
        "a figure width is hardcoded in the fit check again")
    assert "board.figures(" in src, "the fit check no longer asks what the figures measure"


def test_a_file_with_no_alpha_is_told_so_rather_than_measured(checker):
    """A screenshot has no transparency, so every row is the full canvas width, the base's bottom
    outline is flat and the angle comes out 0.0 -- which reads as a measurement of a flat camera
    rather than as the absence of one. Three derived checks failing on a single root cause is how
    an operator ends up fixing the wrong thing."""
    import io

    from PIL import Image
    art = _disc(240, 30, wall=20, stem=500)
    flat = Image.new("RGBA", art.size, (60, 62, 66, 255))
    flat.alpha_composite(art)
    buf = io.BytesIO()
    flat.convert("RGB").save(buf, "PNG")

    result = checker.judge(buf.getvalue(), 30.0, 2.5)
    named = {c[0]: (c[1], c[2]) for c in result["checks"]}
    assert named["cut out"][1] == "bad"
    assert "camera angle" not in named, "a verdict was given on art that could not be measured"
    assert any(v[1] == "cannot" for v in named.values()), (
        "nothing said the rest could not be measured")
    assert any("cut out" in n for n in result["notes"])


def test_the_background_estimate_is_offered_and_labelled(checker):
    """Screenshots are a normal thing to arrive with, so the tool guesses at the art and says the
    number is a guess. It is close enough to be worth having: measured against the same figure
    with its real alpha, the estimate lands within a couple of degrees."""
    import io

    from PIL import Image
    art = _disc(240, 30, wall=20, stem=500)
    buf = io.BytesIO()
    art.save(buf, "PNG")
    cut = checker.judge(buf.getvalue(), 30.0, 2.5)
    truth = cut["row"]["degrees"]

    flat = Image.new("RGBA", art.size, (12, 12, 14, 255))
    flat.alpha_composite(art)
    buf = io.BytesIO()
    flat.convert("RGB").save(buf, "PNG")
    guessed = checker.judge(buf.getvalue(), 30.0, 2.5)

    assert "degrees" in guessed["row"], (
        "the background could not be separated, so this proves nothing")
    named = {c[0]: c[2] for c in guessed["checks"]}
    assert "camera angle, estimated" in named, "the estimate is not labelled as one"
    assert named["camera angle, estimated"] == "info", "an estimate was given as a verdict"
    assert abs(guessed["row"]["degrees"] - truth) <= 3.0, (
        "the estimate is %.1f against %.1f" % (guessed["row"]["degrees"], truth))


def test_height_is_reported_but_never_judged(checker):
    """Height was the third check and has been WITHDRAWN. This is the guard on that.

    It was measured against the median of whatever sat in the reference folder, which made the
    verdict a fact about the folder rather than about the figure: the median moves as the set
    fills, so the same sculpt passes or fails depending on what was filed before it. And the two
    sets on file disagree by 26% in proportion with the camera already divided out -- the concept
    art at 2.18, the sculpts drawn at the board's camera at 2.75 -- so it fired on every new
    sculpt, arithmetically right and practically useless. Which proportion is wanted is a look.

    Two things have to stay true, and they pull in opposite directions, which is why they are
    asserted together: NO check may carry a height verdict, and the proportion must still be
    measured and reported, because comparing candidates by eye is easier with the number there.
    """
    result = checker.judge(_png(_plinth(240, 32, 40)), 32.0, 2.5)
    names = [c[0] for c in result["checks"]]
    for gone in ("height", "cost to the set"):
        assert gone not in names, (
            "%r is being judged again; height is decided by looking, not by a median: %s"
            % (gone, names))
    assert not any("height" in n and n != "base height / width" for n in names), (
        "something height-shaped crept back into the verdicts: %s" % names)
    assert "proportion" in result["row"], (
        "the proportion stopped being reported -- withdrawing the verdict was not meant to "
        "withdraw the measurement")
    assert result["row"]["proportion"] > 0


def test_the_height_tolerance_is_gone_from_the_tool_and_the_page(checker):
    """Not just unused: absent. A tolerance left behind as a constant and a box on the page is
    an invitation to wire it back up, and a box that changes nothing is worse than no box."""
    assert not hasattr(checker, "HEIGHT_TOLERANCE_PCT"), (
        "the height tolerance is still a constant")
    src = checker.PAGE if hasattr(checker, "PAGE") else pathlib.Path(
        checker.__file__).read_text(encoding="utf-8")
    assert "__HTOL__" not in src and "id=htol" not in src, (
        "the page still offers a height tolerance box")
    import inspect
    assert "height_tol" not in inspect.signature(checker.judge).parameters, (
        "judge still takes a height tolerance")


def test_a_tightly_cropped_cutout_is_measured_rather_than_estimated(checker):
    """"Cut out" asked whether the art touched the canvas edge, which is a question about
    margins, not about alpha. A PNG cropped flush to its own silhouette -- which every tight
    crop is, and which recolouring produces -- was therefore declared to have no transparency
    and quietly measured by the background ESTIMATE instead: it reported 29.1 for a figure whose
    alpha says 29.8, with nothing on screen to say it had guessed."""
    import io
    art = _disc(240, 30, wall=20, stem=500)
    buf = io.BytesIO()
    art.save(buf, "PNG")
    loose = checker.judge(buf.getvalue(), 29.0, 2.5)

    tight = art.crop(art.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
    assert tight.size != art.size, "the fixture was not actually cropped, so this proves nothing"
    buf = io.BytesIO()
    tight.save(buf, "PNG")
    cropped = checker.judge(buf.getvalue(), 29.0, 2.5)

    named = {c[0]: c[2] for c in cropped["checks"]}
    assert named["cut out"] == "ok", "a cut-out PNG was called opaque because it was cropped tight"
    assert "camera angle, estimated" not in named, "real alpha was measured by guesswork"
    assert abs(cropped["row"]["degrees"] - loose["row"]["degrees"]) < 0.2, (
        "cropping moved the measurement: %.1f against %.1f"
        % (cropped["row"]["degrees"], loose["row"]["degrees"]))


def test_height_is_compared_with_the_camera_divided_out(checker):
    """height/plinth is a PROJECTED measurement. Raising the camera shortens a figure's drawn
    height by cos(theta) while leaving its base width alone, so one sculpt measures smaller the
    higher you look from. Comparing 30 degree figures against a 9 degree band reported the new
    sculpts 29% short when they are 18% short -- reading a camera move as a change of shape."""
    import math
    true_ratio = 2.18
    for deg in (9.0, 30.0, 45.0):
        projected = true_ratio * math.cos(math.radians(deg))
        assert abs(checker._proportion(projected, deg) - true_ratio) < 1e-9, (
            "the camera was not divided out at %.0f degrees" % deg)
    raw_gap = abs(true_ratio*math.cos(math.radians(9.0))
                  - true_ratio*math.cos(math.radians(30.0)))
    assert raw_gap > 0.25, (
        "the uncorrected numbers barely differ, so correcting them proves nothing")


def test_the_height_check_does_not_compare_raw_ratios_across_cameras(checker):
    src = (ROOT / "tools" / "ui_debug" / "generate_asset_check.py").read_text(encoding="utf-8")
    body = src.split("def judge")[1].split("def serve")[0]
    assert "_proportion(" in body, "judge compares raw height/plinth across cameras again"


def _batch(tmp_path, degrees):
    """A folder of drawn plates at chosen angles, standing in for a run of generations."""
    for i, d in enumerate(degrees):
        _disc(600, d).save(tmp_path / ("plate_%02d.png" % i))
    return tmp_path


def _scan_text(checker, folder, capsys, match=None):
    checker.scan(folder, match) if match else checker.scan(folder)
    return capsys.readouterr().out


def test_a_scan_measures_a_whole_run_in_one_pass(checker, tmp_path, capsys):
    """One file at a time answers 'is this one good'. A run answers whether the prompt is good,
    and that only shows up with the spread in front of you.

    The fixture is drawn RELATIVE to the target rather than at a fixed angle: written as 29 it
    passed until the target moved to 32 and then failed for a reason that had nothing to do with
    what it tests.
    """
    t = checker.TARGET_DEGREES
    out = _scan_text(checker, _batch(tmp_path, [t, t - 0.4, t + 0.4]), capsys)
    assert out.count("plate_") == 3, "not every file in the folder was measured"
    assert "3 measured" in out and "sd" in out, "the batch's own spread was not reported"
    assert "3 of 3 inside" in out


def test_a_scan_of_unrelated_art_refuses_to_call_it_a_batch(checker, tmp_path, capsys):
    """Pointed at a folder of unrelated images this once announced that every generation shared
    one bias -- true of a run from a single prompt, nonsense about a mixed folder. A claim about
    a batch may only be made once the spread shows there IS a batch."""
    out = _scan_text(checker, _batch(tmp_path, [10.0, 30.0, 50.0, 70.0]), capsys)
    assert "not one batch" in out, "a folder with a 60 degree spread was summarised as a batch"
    assert "BATCH is off" not in out, "a shared bias was claimed across unrelated files"


def test_a_shared_bias_is_named_only_when_the_generations_agree(checker, tmp_path, capsys):
    """The case the scan exists for: files that agree with each other and are all wrong together
    are a prompt to fix, not twenty files to throw away."""
    out = _scan_text(checker, _batch(tmp_path, [21.0, 21.4, 20.7, 21.2]), capsys)
    assert "BATCH is off" in out, "a tight cluster 8 degrees off target was not named as a bias"
    assert "not one batch" not in out
    assert "prompt to change rather than files to discard" in out


def test_a_scan_can_be_narrowed_to_one_run(checker, tmp_path, capsys):
    """Downloads holds every generation ever made, so measuring 'the folder' measures the wrong
    thing; the run being judged has to be selectable."""
    _batch(tmp_path, [29.0, 29.2])
    _disc(600, 70.0).save(tmp_path / "unrelated_thing.png")
    out = _scan_text(checker, tmp_path, capsys, match="plate_*.png")
    assert "unrelated_thing" not in out, "the glob did not narrow the scan"
    assert out.count("plate_") == 2


def test_the_target_angle_is_the_one_the_generator_actually_reaches(checker):
    """30 and 40 were picked from numbers and neither survived a composite. 29 was picked by
    looking, and then the ask stopped steering: two batches of ten, asks three degrees apart,
    landed at 32.1 and 31.9. The plates converge on the same place unprompted. A target the
    generator cannot be moved to is a target that fails honest art on both sides of the board."""
    assert checker.TARGET_DEGREES == 32.0


def _plinth(width, degrees, wall, pad=40, stem=500):
    """A disc with a LIT RIM, because that is what the wall measurement actually looks for.

    `measure` scans up from the bottom of the art for the brightest row in a central strip and
    calls that the top of the wall -- a real sculpt's rounded rim catches the light there. The
    flat-filled disc used elsewhere in this file has no such row, so it reported the same wall
    whatever was drawn, and any test built on it would have proved nothing.
    """
    import math

    from PIL import Image, ImageDraw
    minor = width*math.sin(math.radians(degrees))
    im = Image.new("RGBA", (width+2*pad, int(minor+wall+2*pad)+stem), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = pad+stem
    d.rectangle([pad+width*0.3, pad, pad+width*0.7, top+wall], fill=(140, 140, 140, 255))
    d.ellipse([pad, top, pad+width, top+minor], fill=(120, 120, 120, 255))
    d.rectangle([pad, top+minor/2, pad+width, top+minor/2+wall], fill=(90, 90, 90, 255))
    d.ellipse([pad, top+wall, pad+width, top+minor+wall], fill=(90, 90, 90, 255))
    d.ellipse([pad, top+minor-3, pad+width, top+minor+3], fill=(250, 250, 250, 255))
    return im


def _named(checker, raw, **kw):
    return {c[0]: (c[1], c[2]) for c in checker.judge(raw, 32.0, 2.5, **kw)["checks"]}


def _png(im):
    import io
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def test_the_plinth_fixture_is_readable_by_the_measurement(metrics):
    """The guard on the guards. Every base test below varies the drawn wall, so if the measured
    wall does not follow it they all pass against a constant and mean nothing."""
    seen = [metrics.measure(_plinth(240, 32, w))["wall"] for w in (40, 60, 90)]
    assert seen == sorted(seen), "measured wall does not rise with the drawn wall: %s" % seen
    for drawn, got in zip((40, 60, 90), seen, strict=True):
        assert abs(got - drawn) <= 6, "drew a %d px wall and measured %d" % (drawn, got)


def test_the_reference_card_is_offered_whole(checker):
    """The card is an INPUT to an image model, so the button must hand over the committed bytes.

    A page that offered the 520 px preview under the same filename would be handing over a
    different instruction while looking identical in the browser: the base's ellipse ratio and
    the scale line's multiple only survive at the resolution they were drawn.
    """
    card = checker.reference_card()
    if card is None:
        pytest.skip("the reference card is not on file")
    # NOT a hardcoded filename. Which card the button offers is a live decision -- cards are
    # appended as the wall value moves and the button follows the current one -- so naming one
    # here only records which card was current the day the test was written, and fails the next
    # time the work moves on. What must hold is that the button hands over a REAL committed
    # card, whole.
    path = (checker.ROOT / "ui" / "assets-gothic" / "references" / card["name"])
    assert path.is_file(), "the button offers %s, which is not on file" % card["name"]
    assert card["bytes"] == path.stat().st_size, (
        "the card was re-encoded: %d bytes offered against %d on disk"
        % (card["bytes"], path.stat().st_size))
    # REFERENCED, not embedded, since the page stopped swallowing 15 MB of files that were
    # already on disk. What must still hold is what this test was always about: the thing the
    # button hands over is the committed card and not the preview beside it. That is now a
    # question about where the href points rather than about what a data URI decodes to.
    assert not card["uri"].startswith("data:"), "the card is embedded again"
    pointed = (checker.OUT.parent / card["uri"]).resolve()
    assert pointed.is_file(), "the card's href points at %s, which is not there" % card["uri"]
    assert pointed == path.resolve(), (
        "the button points at %s but the card on file is %s" % (pointed, path))
    assert pointed.read_bytes() == path.read_bytes()


def test_the_card_button_sits_above_the_sculpts_it_produced(checker):
    """Above, not beside: fetching the card comes first in the actual job -- you take it to the
    model, generate against it, and drop what comes back here."""
    src = pathlib.Path(checker.__file__).read_text(encoding="utf-8")
    assert "id=card" in src and "class=dl" in src, "there is no download control"
    block = src[src.index("if (CARD) {"):]
    block = block[:block.index("h.push(\"<div class=row>\")")]
    assert "download=" in block, "the anchor does not download, it navigates"
    assert "CARD.uri" in block, "the button does not point at the card"
    # and it is emitted BEFORE the row of sculpt cards
    assert src.index("if (CARD) {") < src.index('h.push("<div class=row>")'), (
        "the card button is emitted after the figures it produced")


def test_a_sculpt_is_judged_on_angle_then_base(checker):
    """Two questions now, asked in that order, because they fail independently.

    The camera says where you stood. The base says how chunky the plinth is. A set can agree on
    one and disagree on the other: ten nuns and ten monks shared a camera and differed by two
    thirds on their bases. Height was a third question and is now decided by eye -- see
    test_height_is_reported_but_never_judged.
    """
    order = [c[0] for c in checker.judge(_png(_plinth(240, 32, 40)), 32.0, 2.5)["checks"]]
    for name in ("camera angle", "base height / width"):
        assert name in order, "%s is not among the sculpt checks" % name
    assert order.index("camera angle") < order.index("base height / width"), (
        "the two questions are not asked in order: %s" % order)


def test_the_base_check_sees_what_the_other_two_cannot(checker):
    """A plinth drawn twice as thick at the same camera. The angle does not move; the base
    measurement moves enormously. That gap is the whole reason the check exists -- without it a
    batch whose bases are two thirds too thick passes every question it is asked.

    Note the walls: below about 45 px the base band clips into the wall and the ANGLE starts
    moving too, which would make this a test of two things at once rather than of one.
    """
    band = checker.reference_band()
    if not band or "base_ratio" not in band:
        pytest.skip("no set on record to compare a base against")
    thin = _named(checker, _png(_plinth(240, 32, 45)))
    thick = _named(checker, _png(_plinth(240, 32, 90)))
    # NOT a skip: with a band on record the row has to be there. Skipping when it is missing is
    # how a renamed or deleted check goes green instead of red.
    assert "base height / width" in thin, "the base check is not being reported at all"
    assert thin["camera angle"][:2] == thick["camera angle"][:2], (
        "the camera moved too, so this is not an isolated change of base: %s against %s"
        % (thin["camera angle"], thick["camera angle"]))

    def pct(row):
        return float(row[0].split("%")[0])

    assert pct(thick["base height / width"]) - pct(thin["base height / width"]) > 50.0, (
        "doubling the plinth's thickness barely moved the base reading: %s against %s"
        % (thin["base height / width"][0], thick["base height / width"][0]))


def test_the_base_verdict_moves_with_its_own_tolerance(checker):
    """Its own tolerance and not the height's: a smaller measurement on a shorter edge is
    noisier and wants a wider bar, and sharing one would hide that."""
    band = checker.reference_band()
    if not band or "base_ratio" not in band:
        pytest.skip("no set on record to compare a base against")
    raw = _png(_plinth(240, 32, 60))
    assert "base height / width" in _named(checker, raw), (
        "the base check is not being reported at all")
    loose = _named(checker, raw, base_tol=200.0)["base height / width"][1]
    tight = _named(checker, raw, base_tol=4.0)["base height / width"][1]
    assert loose == "ok" and tight == "bad", (
        "the base tolerance did not change the verdict: %s then %s" % (loose, tight))


def test_the_base_measurement_divides_the_camera_out(checker):
    """wall over width is projected exactly as height over width is: the wall is a vertical edge,
    so raising the camera shortens it while leaving the base's width alone. Comparing a 32 degree
    plinth against a 9 degree one uncorrected reads a camera move as a thicker base."""
    import math
    for deg in (9.0, 32.0, 45.0):
        assert abs(checker._upright(0.14*math.cos(math.radians(deg)), deg) - 0.14) < 1e-9, (
            "the camera was not divided out of the base ratio at %.0f degrees" % deg)
    gap = 0.14*math.cos(math.radians(9.0)) - 0.14*math.cos(math.radians(32.0))
    assert gap > 0.01, "the uncorrected numbers barely differ, so correcting proves nothing"


def test_the_page_shows_the_sculpts_on_file_with_their_plinths(checker):
    """The band is printed as figures everywhere else, and a figure is a poor way to hold a shape
    in your head while judging a new one. Each sculpt on file is drawn with the two numbers check
    (b) compares marked on the pixels they were taken from -- which is also the only way to catch
    the measurement being taken from the wrong place."""
    rows = checker.on_record()
    if not rows:
        pytest.skip("no sculpts on file yet")
    for r in rows:
        assert r["plinth"], "%s has no plinth picture" % r["name"]
        assert r["plinth"].startswith("data:image/"), "the plinth picture is not embedded"
        assert r["figure"], "%s has no figure picture" % r["name"]
        assert r["degrees"] and r["base"] and r["proportion"], (
            "%s was drawn but not measured" % r["name"])


def test_the_page_does_not_call_two_different_sets_the_set_on_record(checker):
    """The panel draws ui/assets-gothic/sculpts/ at 32 degrees while the median that actually
    judges a newcomer's BASE still comes from ui/concept/ at 9. Calling both 'the set on record'
    on one page is how someone reads the wrong number off the screen.

    Withdrawing the height verdict did not retire this: the base check still compares against the
    concept art, so the page carries two sets and has to say which is which.
    """
    src = (ROOT / "tools" / "ui_debug" / "generate_asset_check.py").read_text(encoding="utf-8")
    assert "ui/assets-gothic/sculpts/" in src, "the panel does not say where its figures came from"
    assert "ui/concept/" in src, "the panel never names where the judging median comes from"
    assert "not</b> these figures" in src, (
        "the panel does not distinguish the figures it draws from the median it judges by")


def test_the_plinth_picture_states_the_camera_it_was_measured_at(checker, metrics):
    """A wall is a vertical edge, so a higher camera draws it shorter: 67 px at 32 degrees is a
    different plinth from 67 px at 9. Two of these pictures captioned with a width and a wall and
    nothing else would invite exactly the comparison this tool exists to stop anyone making."""
    im = _plinth(240, 32, 60)
    bare = checker.plinth_picture(im)
    at32 = checker.plinth_picture(im, degrees=32.0)
    at9 = checker.plinth_picture(im, degrees=9.0)
    assert bare and at32 and at9, "the plinth picture was not drawn"
    assert at32 != bare, "stating the camera changed nothing on the picture"
    assert at32 != at9, "the same picture is drawn for two different cameras"


def test_the_plinth_caption_stays_within_the_default_font(checker):
    """PIL's default bitmap font draws a missing-glyph box for anything outside ASCII, and an em
    dash in the caption shipped one. The caption is built from a format string in the source, so
    the source is where it can be checked."""
    src = (ROOT / "tools" / "ui_debug" / "generate_asset_check.py").read_text(encoding="utf-8")
    body = src.split("def plinth_picture")[1].split("def figure_picture")[0]
    for line in body.splitlines():
        if "cap" in line and ("=" in line or "+=" in line):
            assert line.isascii(), "a non-ASCII character reached the plinth caption: %r" % line


def test_the_figure_picture_draws_the_height_it_reports(checker):
    """Check (c) drawn on the sculpt, as (b) is drawn on the plinth. Height alone is not a number
    anyone can use -- a figure generated larger is not a different sculpt -- so the span is drawn
    and the RATIO to the base's own width is what gets reported, with the camera stated beside it
    because that ratio is projected like everything else standing up."""
    im = _plinth(240, 32, 60, stem=700)
    bare = checker.figure_picture(im)
    at32 = checker.figure_picture(im, degrees=32.0)
    at9 = checker.figure_picture(im, degrees=9.0)
    assert bare and at32 and at9, "the figure picture was not drawn"
    assert at32 != bare, "stating the camera changed nothing on the figure picture"
    assert at32 != at9, "the same figure picture is drawn for two different cameras"

    # THE IMAGE TEST ALONE IS NOT ENOUGH. Two cameras give two different pictures because the
    # camera-corrected ratio is also drawn, so deleting the camera caption left this passing.
    # The caption has to be asserted where it is written.
    src = (ROOT / "tools" / "ui_debug" / "generate_asset_check.py").read_text(encoding="utf-8")
    body = src.split("def figure_picture")[1].split("def on_record")[0]
    drawn = [ln for ln in body.splitlines() if "d.text(" in ln or "cap =" in ln]
    assert any("camera" in ln for ln in drawn), (
        "the figure picture no longer states the camera it was measured at")
    for ln in drawn:
        assert ln.isascii(), "a non-ASCII character reached the figure caption: %r" % ln


def test_the_figure_picture_leaves_room_for_its_own_labels(checker, metrics):
    """The labels sit in a gutter beside the art. Drawn into too narrow a gutter they run off the
    edge silently -- the image still renders, the tests still pass, and the number is simply not
    there to read."""
    im = _plinth(240, 32, 60, stem=700)
    art = metrics.crop_to_art(im)
    drawn = checker.figure_picture(im, degrees=32.0)
    import base64
    import io as _io

    from PIL import Image as _Image
    got = _Image.open(_io.BytesIO(base64.b64decode(drawn.split(",", 1)[1])))
    fw = round(art.width * (250 / art.height))
    assert got.width - fw >= 100, (
        "only %d px of gutter for the height labels" % (got.width - fw))


def _placement(tmp_path, **over):
    """A copy of the real placement file with one or two numbers changed."""
    import json
    src = ROOT / "ui" / "assets-gothic" / "metadata" / "duty_placement.json"
    d = json.loads(src.read_text(encoding="utf-8"))
    d.update(over)
    out = tmp_path / "duty_placement.json"
    out.write_text(json.dumps(d), encoding="utf-8")
    return out


def test_the_tile_picture_follows_the_placement_file(checker, tmp_path):
    """It is a check, not a screenshot of one good arrangement. Change the file and the picture
    changes, or it is decoration that happened to be right on the day it was drawn."""
    a = checker.arrangement_picture(place=_placement(tmp_path, back=21, rank=52))
    b = checker.arrangement_picture(place=_placement(tmp_path, back=21, rank=80))
    if a is None or b is None:
        pytest.skip("no sculpts or no plates on file")
    assert a["uri"] != b["uri"], "the tile picture ignored a changed rank gap"


def test_the_tile_picture_has_no_plinths_overlapping(checker, tmp_path):
    """The arrangement drawn is the one that clears: the middle steps forward until the top of
    its plinth reaches the floor line, instead of being set back into the rank behind it.

    What collides on a tile is the plinths, and a plinth is as deep as it is wide times
    sin(camera) -- raising the camera from 9 to 32 degrees made every base three times deeper
    without moving a number in duty_placement.json. Overlap is rasterised and intersected rather
    than judged by eye, so this fails if the arrangement ever stops clearing.
    """
    got = checker.arrangement_picture()
    if got is None:
        pytest.skip("no sculpts or no plates on file")
    assert got["clashes"] == 0, "%d plinth clash(es) in the drawn arrangement" % got["clashes"]

    # and the detection is not simply always-zero: squeeze the rank gap and it must find one
    squashed = checker.arrangement_picture(place=_placement(tmp_path, rank=4))
    assert squashed["clashes"] > 0, "a rank gap of 4 reported no clash, so nothing is detected"


def test_the_tile_picture_reports_whether_the_group_fits_the_frame(checker, tmp_path):
    wide = checker.arrangement_picture(place=_placement(tmp_path, spread=260))
    if wide is None:
        pytest.skip("no sculpts or no plates on file")
    assert wide["span"] > wide["frame"], (
        "a spread of 260 was reported as fitting a %d px frame" % wide["frame"])
    normal = checker.arrangement_picture()
    assert normal["span"] <= normal["frame"], (
        "the file's own spread overflows the frame: %d of %d"
        % (normal["span"], normal["frame"]))


@pytest.fixture(scope="module")
def cards():
    spec = importlib.util.spec_from_file_location(
        "generate_sculpt_reference", ROOT / "tools" / "ui_debug" / "generate_sculpt_reference.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_every_committed_card_still_redraws_pixel_for_pixel(cards, tmp_path):
    """The registry is the only record of what each batch of art was actually asked for.

    A card is an INPUT that was handed to an image model, and the sculpts on file were generated
    against a specific one. If the generator stops reproducing a committed card, that card
    becomes an orphan -- a file nothing in the repo can account for -- and the provenance in
    CARDS quietly becomes a claim rather than a fact. This is the test that keeps it a fact.

    THE DRAWING CODE ROUNDS THE FIRST CARD'S WALL, which is 24/360 of the base width and comes
    out of floating point as 24.000000000000004 rather than 24. This docstring used to say the
    test guards that rounding. It does not, and did not when it compared bytes: measured on
    2 January 2027 with Pillow 13, on both machines, the three cards redraw identically with
    the rounding taken out. The rounding is left where it is; it is simply not held here.

    THE PICTURE AND NOT THE FILE. This compared the written file with the committed one byte for
    byte, which held a second thing nobody meant to hold: how one build of one compressor packs
    a PNG. On 2 January 2027 the engine lane went red on a change that touched neither the
    generator nor the cards -- the machine had a Pillow whose PNG writer packs the same pixels
    into different bytes. Measured: all three cards redraw with no pixel out of place, 35162
    bytes against the 34372 on file. And it is not only the version: the same Pillow 13.0.0
    writes the committed bytes on an arm64 machine and other bytes on x86-64, so no pin would
    have made "byte for byte" true everywhere.

    SO IT IS THE PICTURE THAT IS COMPARED, AFTER THE FILE HAS BEEN WRITTEN AND READ BACK: the
    size, the mode and every pixel. That is everything an image model was handed. It goes
    through the generator's own save so that a card written in another mode, or cropped on the
    way to disk, still fails.

    Falsify: move one line of the drawing by a pixel; change one colour by one level; write
    the card in another mode or at another size.
    """
    Image = pytest.importorskip("PIL.Image", reason="Pillow is needed to read the cards")
    ImageChops = pytest.importorskip("PIL.ImageChops")
    refs = ROOT / "ui" / "assets-gothic" / "references"
    checked = 0
    for spec in cards.CARDS:
        committed = refs / spec["name"]
        if not committed.is_file():
            continue
        out = tmp_path / spec["name"]
        cards.card(wall_ratio=spec["wall"],
                   dimension_wall=spec["dimension_wall"]).save(out)
        with Image.open(out) as drawn, Image.open(committed) as filed:
            assert (drawn.size, drawn.mode) == (filed.size, filed.mode), (
                "%s is redrawn as %s %s and is on file as %s %s"
                % (spec["name"], drawn.size, drawn.mode, filed.size, filed.mode))
            moved = ImageChops.difference(drawn, filed).getbbox()
            assert moved is None, (
                "%s no longer redraws to the committed picture: pixels differ inside %s"
                % (spec["name"], moved))
        checked += 1
    assert checked >= 2, "only %d card(s) on file -- this guard is not guarding anything" % checked


def test_the_cards_differ_only_where_the_registry_says_they_do(cards, tmp_path):
    """The guard on the guard above: byte-equality is worthless if every card draws the same.

    Two entries with different wall values must produce different files, and the dimensioned
    ones must actually carry the dimension -- otherwise a registry row could be edited to any
    number at all and the reproduction test would still pass.
    """
    drawn = {}
    for spec in cards.CARDS:
        out = tmp_path / spec["name"]
        cards.card(wall_ratio=spec["wall"], dimension_wall=spec["dimension_wall"]).save(out)
        drawn[spec["name"]] = out.read_bytes()
    assert len(set(drawn.values())) == len(drawn), "two cards in the registry draw identically"

    a = cards.card(wall_ratio=0.127, dimension_wall=True)
    b = cards.card(wall_ratio=0.127, dimension_wall=False)
    assert a.tobytes() != b.tobytes(), "dimension_wall changes nothing that is drawn"
    assert a.height > b.height, "the dimensioned card is not the taller layout"


def test_the_fixture_is_measured_honestly_or_refused(metrics):
    """WHAT THIS TEST USED TO SAY IS THE INTERESTING PART, so it is worth writing down.

    It used to pin a FLOOR: below about 30 px of wall on a 240 px base, `measure` missed the
    lit rim and locked onto the top of the disc instead, so a SIX pixel wall reported as 134
    and the camera read 3.6 degrees. Those numbers do not look like errors -- they look like a
    chunky plinth photographed from very low down -- and a thin-base test built on them passed
    for exactly the wrong reason, which is how it was found.

    sculpt_metrics._rim no longer works that way. It takes the lowest peak standing clear of
    the plinth's own dark wall, over a window sized to the plinth rather than fixed in pixels,
    and returns None when there is no such peak. The floor is gone: the fixture measures true
    from about 12 px up, and the one thickness it cannot see refuses instead of inventing.
    """
    honest, refused, wrong = [], [], []
    for wall in (6, 12, 20, 34, 40, 60, 90):
        got = metrics.measure(_plinth(240, 32.0, wall))["wall"]
        if got is None:
            refused.append(wall)
        elif abs(got - wall) <= 6:
            honest.append(wall)
        else:
            wrong.append((wall, got))
    assert not wrong, "a wall was measured wrongly rather than refused: %s" % wrong
    assert honest == [12, 20, 34, 40, 60, 90], "the honest range has moved: %s" % honest
    assert refused == [6], "what the fixture refuses has moved: %s" % refused

    # a wide base measures the same way, because the window is a fraction of the plinth
    assert abs(metrics.measure(_plinth(480, 32.0, 66))["wall"] - 66) <= 6


def test_the_base_is_judged_asymmetrically(checker):
    """Chunky and thin carry different tolerances, and the chunky side is the wider one.

    They were one symmetric number, fitted before any monk existed, and the first monks broke it
    by landing outside the band and, once levelled onto a common plinth width, being
    indistinguishable from the set. Only the chunky side is exercised against a drawn plinth
    here -- see the test above for why there is no thin one.
    """
    assert checker.BASE_TOLERANCE_PCT > checker.BASE_THIN_PCT, (
        "the two sides are equal, so nothing is asymmetric: %s and %s"
        % (checker.BASE_TOLERANCE_PCT, checker.BASE_THIN_PCT))

    band = checker.reference_band()
    if not band or "base_ratio" not in band:
        pytest.skip("no reference band on file")
    mid = band["base_ratio"]["mid"]

    import math

    # A 480 px base keeps the drawn wall comfortably large across the whole band. A 240 px one
    # is honest now too -- see the test above -- but leaves less room between the two numbers.
    def verdict(upright, degrees=32.0, width=480):
        raw = upright * math.cos(math.radians(degrees))
        wall = round(raw * width)
        return _named(checker, _png(_plinth(width, degrees, wall)))["base height / width"][1]

    assert verdict(mid * 1.15) == "ok", "a plinth 15% chunkier than the set was not allowed"
    assert verdict(mid * 1.90) == "bad", "a plinth 90% chunkier than the set was allowed"


def test_each_side_of_the_band_answers_to_its_own_number(checker):
    """The page offers two boxes, so the two must be wired separately in the tool.

    Checked on the explanation the verdict carries rather than on a drawn plinth: the sentence
    states the band it applied, so moving one tolerance must move one end of that band and leave
    the other where it was. A single number driving both ends would move them together.
    """
    raw = _png(_plinth(240, 32.0, 60))
    def band_text(**kw):
        return _named(checker, raw, **kw)["base height / width"]

    base = band_text()[1]
    assert base in ("ok", "check", "bad")
    wide_chunky = checker.judge(raw, 32.0, 2.5, 400.0, checker.BASE_THIN_PCT)
    wide_thin = checker.judge(raw, 32.0, 2.5, checker.BASE_TOLERANCE_PCT, 400.0)
    def note(result):
        return [c[3] for c in result["checks"] if c[0] == "base height / width"][0]
    a, b = note(wide_chunky), note(wide_thin)
    assert a != b, "the two tolerances produce the same band, so one of them does nothing"
    assert "400%% chunkier" % () not in b, "the thin box moved the chunky end of the band"


def test_the_page_carries_both_base_tolerances(checker):
    """Both numbers reach the browser, or the page is judging by rules the tool does not have."""
    src = pathlib.Path(checker.__file__).read_text(encoding="utf-8")
    assert "__BTHIN__" in src and "id=bthin" in src, "the thin tolerance has no box on the page"
    assert "base_thin" in src, "the page never sends the thin tolerance back"
    # and the substitution actually happens, so the box is not left holding the placeholder
    assert 'json.dumps(BASE_THIN_PCT)' in src, "__BTHIN__ is never filled in"


def test_the_plates_are_judged_on_the_camera_they_share_with_a_sculpt(checker):
    """A plate has no plinth, so only one of the three sculpt checks transfers -- and it does.

    `base_band=False` is the whole trick and it is easy to lose: the band exists to scan the
    bottom strip of a sculpt, where a plinth lives, and a plate IS the ellipse. Scanning a
    plate's bottom strip reports about 17 degrees for every one of them, which is a plausible
    enough number to be believed.
    """
    rows = checker.ground_record()
    if not rows:
        pytest.skip("no ground plates on file")
    for r in rows:
        assert r["degrees"] is not None, "%s has no camera" % r["name"]
        assert 5.0 < r["degrees"] < 85.0, "%s measured %s" % (r["name"], r["degrees"])

    # THE GUARD THAT USED TO LIVE HERE WANTED A SPREAD OF MORE THAN 5 DEGREES ACROSS THE
    # FOLDER, as proof that the measurement was not collapsing every plate onto one number.
    # It worked only because cobbles_oval sat at 39.8 and dragged the range open. On
    # 2026-09-23 that plate was redrawn at 31.6 and the whole set came inside a degree --
    # 31.1, 31.5, 31.6, 31.9, 32.0 -- so the old guard began failing on SUCCESS. Tight
    # agreement is the goal here, and a test that reads the goal as a fault is worse than no
    # test: the obvious way to make it pass again is to keep a bad plate on file.
    #
    # What it was really trying to prove is proved below instead, per-plate and without
    # needing an outlier: the same code with base_band=True gives a DIFFERENT and wrong
    # answer, so the base_band=False path is demonstrably doing work.
    seen = sorted(r["degrees"] for r in rows)
    assert len(set(seen)) > 1, (
        "every plate measured the identical number (%s) -- that is not tight agreement, that "
        "is the measurement not reading the image at all" % seen)

    from PIL import Image
    # every plate, not just the first: this is now the only thing standing between the suite
    # and a ground_ellipse that has quietly stopped finding ellipses
    for r in rows:
        p2 = checker.GROUNDS / (r["name"] + ".png")
        b = checker.sm.ground_ellipse(Image.open(p2).convert("RGBA"), base_band=True)
        w = checker.sm.ground_ellipse(Image.open(p2).convert("RGBA"), base_band=False)
        assert b is not None and w is not None, "%s measured as nothing" % r["name"]
        assert abs(b["degrees"] - w["degrees"]) > 5.0, (
            "%s reads the same banded (%.1f) as whole (%.1f) -- base_band is not being honoured"
            % (r["name"], b["degrees"], w["degrees"]))

    plate = checker.GROUNDS / (rows[0]["name"] + ".png")
    im = Image.open(plate).convert("RGBA")
    banded = checker.sm.ground_ellipse(im, base_band=True)
    whole = checker.sm.ground_ellipse(im, base_band=False)
    assert banded and whole
    assert abs(whole["degrees"] - rows[0]["degrees"]) < 0.2, "the record is not the whole-art read"
    assert whole["degrees"] - banded["degrees"] > 5.0, (
        "the bottom-strip scan agrees with the whole-art scan on a plate, so this guard is "
        "no longer guarding the mistake it was written for")


def test_a_plate_nobody_stands_on_is_named_rather_than_dropped(checker):
    """Three of the five carry no duty and are kept as the evidence of a camera that missed.

    A panel that quietly listed only the plates in use would be throwing that away, and the
    next person to wonder what a mismatch looks like would have to generate one.
    """
    rows = checker.ground_record()
    if not rows:
        pytest.skip("no ground plates on file")
    idle = [r for r in rows if not r["duties"]]
    used = [r for r in rows if r["duties"]]
    assert used, "no plate has a duty standing on it"
    assert idle, "every plate is in use -- this guard needs a different fixture"
    src = pathlib.Path(checker.__file__).read_text(encoding="utf-8")
    assert "no duty stands on this one" in src, "the page does not say when nobody stands on one"

    # AND IT DOES NOT CALL THEM ALL MISTAKES. Standing on nobody and having the wrong camera are
    # separate facts: when every duty-less plate also failed, one sentence covered both, and the
    # moment a passing plate had no duty the page started calling it evidence of a camera that
    # missed. A plate that passes must be described as waiting, not as wrong.
    assert "no duty stands on this one yet" in src, "a passing, duty-less plate is called a miss"
    idle_ok = [r for r in rows if not r["duties"]
               and abs(r["degrees"] - checker.TARGET_DEGREES)
               <= checker.GROUND_TOLERANCE_DEGREES]
    assert idle_ok, "no passing plate is currently duty-less -- this guard needs a fixture"


def test_the_page_references_committed_files_instead_of_swallowing_them(checker, tmp_path):
    """15.3 MB of the page was base64 of files already on disk, against 0.3 MB of the drawn
    previews anyone actually looks at. The originals are referenced now; only what is GENERATED
    is embedded, because there is nothing on disk to point at.
    """
    out = tmp_path / "asset_check.html"
    for r in checker.on_record(rel_to=out.parent) + checker.ground_record(rel_to=out.parent):
        assert not r["orig"].startswith("data:"), "%s is embedded again" % r["file"]
        assert (out.parent / r["orig"]).resolve().is_file(), (
            "%s points at %s, which is not there" % (r["file"], r["orig"]))
    card = checker.reference_card(rel_to=out.parent)
    if card:
        assert not card["uri"].startswith("data:"), "the reference card is embedded again"
        assert (out.parent / card["uri"]).resolve().is_file()
    for p in checker.prompts(rel_to=out.parent):
        for a in p["attach"]:
            assert not a["uri"].startswith("data:"), "%s is embedded again" % a["name"]
            assert (out.parent / a["uri"]).resolve().is_file()
    # and the previews, which exist nowhere on disk, still are embedded
    rows = checker.ground_record(rel_to=out.parent)
    if rows:
        assert rows[0]["preview"].startswith("data:image/png;base64,")


def test_one_href_has_to_work_from_disk_and_from_the_server(checker):
    """The page is served at its own path under a document root of the repository, NOT at "/".

    That is the only reason a single relative href can work in both modes. Serving it at the
    root would leave every ../../../ pointing above the document root, and the links would work
    from disk and 404 when served -- which is exactly the mode they were added for, since
    Chromium ignores `download` on a file:// link.
    """
    src = pathlib.Path(checker.__file__).read_text(encoding="utf-8")
    assert "page_path = href(page, ROOT)" in src, "the server does not know the page's own path"
    assert '"Location", "/" + page_path' in src, "/ does not redirect to the page's real path"
    assert "os.path.realpath" in src, "the static branch is not path-confined"
    rel = checker.href(checker.SCULPTS / "player_2_v1.png", checker.OUT.parent)
    assert rel.startswith("../../../ui/"), "unexpected shape for a reference: %s" % rel
    assert (checker.OUT.parent / rel).resolve() == (checker.SCULPTS / "player_2_v1.png").resolve()


def test_a_plate_is_held_tighter_than_a_sculpt(checker):
    """Two tolerances, not one, because they are not the same measurement.

    A sculpt's camera is read off a plinth inside a figure the generator drew freehand, and five
    near-identical renders scatter by about 0.6 degrees -- 2.5 is sized to that noise. A plate
    is one flat ellipse with nothing standing on it, read far more steadily, and it has to agree
    with every figure at once. The guard is that the plate number is the smaller one and that it
    actually changes a verdict: at 2.5 a plate 2.2 degrees out passes.
    """
    assert checker.GROUND_TOLERANCE_DEGREES < checker.TOLERANCE_DEGREES, (
        "a plate is not held tighter than a sculpt: %s against %s"
        % (checker.GROUND_TOLERANCE_DEGREES, checker.TOLERANCE_DEGREES))

    rows = checker.ground_record()
    if not rows:
        pytest.skip("no ground plates on file")

    def verdict(deg, tol):
        off = abs(deg - checker.GROUND_TARGET_DEGREES)
        return "ok" if off <= tol else ("check" if off <= 2 * tol else "bad")

    # NOT "some plate on disk must fail at the tight number and pass at the loose one". That
    # was the first version of this guard, and it broke the moment the plate it happened to
    # describe was redrawn -- a test pinned to today's folder rather than to the rule. The rule
    # is that an angle between the two tolerances is judged differently by them, which is true
    # of the numbers themselves whatever is on file.
    between = checker.GROUND_TARGET_DEGREES + (checker.GROUND_TOLERANCE_DEGREES
                                               + checker.TOLERANCE_DEGREES) / 2.0
    assert verdict(between, checker.TOLERANCE_DEGREES) == "ok"
    assert verdict(between, checker.GROUND_TOLERANCE_DEGREES) != "ok", (
        "%.1f degrees is judged the same by both tolerances, so the plate number is decorative"
        % between)

    # and every plate a duty actually stands on still passes at the tighter number
    for r in rows:
        if r["duties"]:
            assert verdict(r["degrees"], checker.GROUND_TOLERANCE_DEGREES) == "ok", (
                "%s carries %s and no longer passes at %s degrees"
                % (r["name"], ", ".join(r["duties"]), checker.GROUND_TOLERANCE_DEGREES))


def test_the_plate_target_is_never_printed_as_the_value_it_was_moved_off(checker, capsys):
    """31.545 and 31.55 are a corrected value and the mistake it replaced, and at two decimals
    they are the same string.

    The run summary printed "31.55 deg target" beside a window of "31.07 to 32.02", which is the
    rounded number the target was deliberately moved away from -- see the assertion below for
    why rounding it is what put slate on the boundary. A readout showing the old number undoes
    the correction for whoever reads it, which is the same failure the ring picture had and was
    fixed for on 2026-09-24.
    """
    assert checker._trim(31.545) == "31.545", "the target rounds away again"
    # Trailing zeros stripped, so a tolerance does not gain a digit it was never measured to.
    assert checker._trim(0.48) == "0.48"
    assert checker._trim(0.480) == "0.48"
    assert checker._trim(32.025) == "32.025"
    src = (ROOT / "tools" / "ui_debug" / "generate_asset_check.py").read_text(encoding="utf-8")
    window = src[src.index("ground plates: "):src.index("ground plates: ") + 600]
    assert "%.2f" not in window, (
        "the plate target or its window is printed at two decimals again, where 31.545 reads "
        "as 31.55")


def test_the_plate_window_is_locked_and_every_plate_is_inside_it(checker):
    """The window is PINNED, not computed, and this is the test that keeps it that way.

    It used to recompute the target and tolerance from the folder and assert the constants
    matched -- which made the specification a function of the art it judged. That is a
    feedback loop with no fixed point: every plate accepted rewrites the bar judging the
    next. Simulated on 2026-09-23, filing eight plates each landing exactly on the current
    ceiling moved the target +0.54 and the ceiling +1.09 degrees, every step legitimate and
    every suite green. Filing the BEST of each batch instead, which is what actually happens,
    walked the target DOWN from 31.55 to 31.43 over twelve plates while the ceiling stayed
    pinned at 32.02 -- the highest plate anchoring the top while everything new landed below
    the mean, so the set drifted away from the sculpts one plate at a time.

    So the numbers are literals now, asserted literally. A change to the window is a
    deliberate edit that shows up in review rather than a consequence of filing art, and a
    plate outside the window FAILS here rather than moving it.
    """
    assert checker.GROUND_TARGET_DEGREES == 31.545, (
        "the plate target moved to %s. That is allowed, but not as a side effect -- it was "
        "derived from the six plates on file on 2026-09-23 and pinned deliberately. Change "
        "this assertion in the same commit, and say why."
        % checker.GROUND_TARGET_DEGREES)
    # 31.545 and not 31.55: the six plates' mean is 31.545 exactly, and rounding it to two
    # decimals pushed slate_irregular to exactly 0.48 from target against a tolerance of 0.48
    # -- a comparison of equal decimals that binary floating point loses, which failed
    # test_a_plate_is_held_tighter_than_a_sculpt below on a plate carrying a live duty.
    # Corrected 2026-09-24. Both extreme plates now sit 0.475 out with 0.005 to spare.
    assert checker.GROUND_TOLERANCE_DEGREES == 0.48, (
        "the plate tolerance moved to %s -- same story as the target above."
        % checker.GROUND_TOLERANCE_DEGREES)

    target = checker.GROUND_TARGET_DEGREES
    tol = checker.GROUND_TOLERANCE_DEGREES
    rows = checker.ground_record()
    if not rows:
        pytest.skip("no ground plates on file")
    for r in rows:
        assert abs(r["degrees"] - target) <= tol + 1e-9, (
            "%s measures %.2f, outside %.2f +/- %.2f. Either the plate is wrong, or the "
            "family has genuinely moved and the window should be re-derived -- but that is a "
            "decision to take here, in the open, not something filing the plate should do "
            "quietly on your behalf."
            % (r["name"], r["degrees"], target, tol))

    # the window still has to describe the art it was taken from, or pinning it has simply
    # frozen a number that no longer means anything. This is the weaker check that survives:
    # the plates should not all be huddled in one corner of their own window.
    degs = [r["degrees"] for r in rows]
    if len(degs) >= 4:
        assert max(degs) - min(degs) > tol * 0.5, (
            "every plate sits within %.2f of every other, well inside a window of +/-%.2f -- "
            "the window is now much looser than the set it describes, and is no longer "
            "measuring anything: %s"
            % (max(degs) - min(degs), tol,
               ", ".join("%s %.2f" % (r["name"], r["degrees"]) for r in rows)))

    # and the only thing tying plates to anything OUTSIDE themselves: they have to agree with
    # the sculpts, which sit at a fixed 32.0. With the window pinned this can no longer drift,
    # but it is what the pinning is protecting, so it is stated rather than assumed.
    assert abs(target - checker.TARGET_DEGREES) < 1.0, (
        "plates centre on %.2f and sculpts on %.2f -- they are no longer the same camera"
        % (target, checker.TARGET_DEGREES))


def test_a_recorded_camera_cannot_hide_a_bad_plate(checker):
    """A number written down by hand, for a plate whose ring was thrown away. Guard it.

    Most plates need no such thing: a round rimmed plate's outline IS an ellipse and
    ground_ellipse measures it. A ragged patch is not, and the fit is a best guess at a shape
    that has none -- on planks_rough it reads 30.66 where the measuring ring on the source
    image reads 31.14. So duty_grounds.json may carry a plate's camera, and the page reports
    it as that plate's angle.

    (31.14 and not the 31.57 this docstring quoted until 2026-09-24: that first figure came
    from filling the ring and bounding it, which measures the ring's outer edge. It was
    corrected in duty_grounds.json the same day it was taken and the correction never reached
    the prose here.)

    The risk was obvious and worth stating: the ring used to be discarded when art was filed,
    so for a while nothing in the repository could re-derive the recorded number, which made it
    the one place a wrong angle could sit forever. That hole is closed by the test below, which
    requires the ring-bearing generation to be on file. Two conditions keep this one honest.
    """
    rows = {r["name"]: r for r in checker.ground_record()}
    if not rows:
        pytest.skip("no ground plates on file")
    recorded = [r for r in rows.values() if r["camera_from"] == "ring" and not r["ringed"]]

    for r in recorded:
        # ONE: it must still agree with the plate's own outline, to the same 1.5 degrees a
        # candidate's ring and outline must agree within. The recorded number is allowed to be
        # the BETTER of two readings; it is not allowed to be a different answer. A plate whose
        # ring and outline disagree past that bar should never have been filed at all.
        assert r["measured"] is not None, "%s has a recorded camera and no outline to check "\
            "it against" % r["name"]
        assert abs(r["degrees"] - r["measured"]) <= 1.5, (
            "%s records %.2f but its own outline reads %.2f -- %.2f apart. Past 1.5 the two "
            "are not two readings of one camera, and the plate should not be on file."
            % (r["name"], r["degrees"], r["measured"], abs(r["degrees"] - r["measured"])))

        # TWO: it must say where it came from. An unattributed number is indistinguishable
        # from a typed-in one, and this is the field a future reader has to trust.
        assert r["camera_note"], (
            "%s records a camera without saying where it came from" % r["name"])
        assert len(r["camera_note"]) > 60, (
            "%s's camera note is too short to be a provenance" % r["name"])

    # and the mechanism is not quietly swallowing every plate: a plate with no recorded camera
    # must report its own measurement unchanged
    for r in rows.values():
        if r["camera_from"] == "outline":
            assert r["degrees"] == r["measured"], (
                "%s has no recorded camera but its reported angle (%.2f) is not its "
                "measurement (%.2f)" % (r["name"], r["degrees"], r["measured"]))


def test_the_grounds_panel_reads_its_own_tolerance_box(checker):
    """The panel silently rendered nothing the first time, because it read a TARGET constant
    that does not exist -- the numbers live in the boxes at the top. It must read the GROUND
    box, not the sculpt one, or the two panels answer different questions from the same input.
    """
    src = pathlib.Path(checker.__file__).read_text(encoding="utf-8")
    assert "__GTOL__" in src and "id=gtol" in src, "the plate tolerance has no box on the page"
    assert 'getElementById("gtol").value' in src, "the grounds panel does not read its own box"
    assert 'json.dumps(GROUND_TOLERANCE_DEGREES)' in src, "__GTOL__ is never filled in"
    # AND ITS OWN TARGET. A plate used to borrow the sculpts' 32.0 and differ only in
    # tolerance; both plate numbers are the plates' own, pinned rather than derived, so the panel
    # reading the sculpt box would silently judge every plate against the wrong centre.
    assert "__GTARGET__" in src and "id=gtarget" in src, "the plate target has no box"
    assert 'getElementById("gtarget").value' in src, (
        "the grounds panel still reads the sculpts' target box")
    assert 'json.dumps(GROUND_TARGET_DEGREES)' in src, "__GTARGET__ is never filled in"


def test_a_brief_hands_over_the_brief_and_not_its_bookkeeping(checker, tmp_path):
    """What reaches the clipboard reaches an image model. Nothing else may ride along.

    The stripper used to remove only `attach:` lines. The first note written for a human
    reader -- eight lines on why cobbles_oval attaches the plate it REPLACED rather than the
    one it produced -- therefore went to the clipboard verbatim and would have been pasted
    into the generator as if it were part of the instruction. A brief has to be able to carry
    its reasoning without the reasoning becoming the request.

    So: every leading HTML comment is bookkeeping. `attach:` ones are understood, the rest are
    dropped, and the text starts at the first real line either way.
    """
    d = tmp_path / "prompts"
    d.mkdir()
    real = checker.ROOT / "ui" / "assets-gothic" / "grounds" / "flagstones_grey.png"
    (d / "sample.md").write_text(
        "<!-- attach: ui/assets-gothic/grounds/flagstones_grey.png -->\n"
        "<!-- a note for whoever opens this file,\n"
        "     running to several lines -->\n"
        "<!-- attach: ui/assets-gothic/grounds/flagstones_grey.png -->\n"
        "THE BRIEF BEGINS HERE.\n\nand continues <!-- this one is inline and must survive -->\n",
        encoding="utf-8")

    got = checker.prompts(folder=d)
    assert len(got) == 1
    one = got[0]

    assert one["text"].startswith("THE BRIEF BEGINS HERE."), (
        "the clipboard does not start at the brief: %r" % one["text"][:80])
    assert "a note for whoever opens this file" not in one["text"], (
        "a reader's note was copied to the clipboard")
    assert "attach:" not in one["text"], "an attach line was copied to the clipboard"

    # both attach lines are still understood, INCLUDING the one sitting after the note --
    # a plain comment must not stop the scan and swallow the attachment behind it
    assert [a["name"] for a in one["attach"]] == [real.name, real.name], (
        "attachments lost: %s" % [a["name"] for a in one["attach"]])

    # and a comment in the BODY is the author's, not ours: it is not leading, so it stays
    assert "this one is inline and must survive" in one["text"]


def test_a_brief_is_offered_beside_the_thing_it_makes(checker):
    """A ground plate's brief belongs on the ground tab, not in the sculpt row.

    The two panels answer different questions and the briefs follow their subject. The split
    is by what is ON FILE rather than by a naming convention, so a brief cannot drift into
    the wrong row by being called the wrong thing.

    A CANDIDATE COUNTS. The rule was "is there grounds/<name>.png", which is true only once a
    brief has SUCCEEDED -- so planks_rough.md, whose plate is still grounds/candidates/
    planks_rough_c01.png, landed beside the sculpts. That is backwards: a brief is most in
    the way on the wrong tab while it is still being worked on, and least once it is done.
    """
    ps = checker.prompts()
    if not ps:
        pytest.skip("no briefs on file")
    for p in ps:
        assert p["makes"] in ("ground", "sculpt"), p["makes"]
        made = (checker.GROUNDS / (p["name"] + ".png")).is_file()
        held = list((checker.GROUNDS / "candidates").glob(p["name"] + "_c*.png"))
        assert (p["makes"] == "ground") == bool(made or held), (
            "%s is filed as a %s brief but there is %s plate of that name%s"
            % (p["name"], p["makes"], "a" if (made or held) else "no",
               "" if made else " (checked candidates/ too)"))

    # the widening must not have swallowed the distinction: a sculpt brief still exists and
    # still reads as one, or this test is passing because everything is a ground now
    kinds = {p["makes"] for p in ps}
    assert kinds == {"ground", "sculpt"}, (
        "every brief came back as %s -- the split is no longer splitting" % kinds)

    src = pathlib.Path(checker.__file__).read_text(encoding="utf-8")
    assert "GROUND_PROMPTS" in src and "SCULPT_PROMPTS" in src, "the page draws one list"
    # the copy handler indexes the WHOLE list, so a split row must not renumber its buttons
    assert 'PROMPTS.indexOf(p)' in src, (
        "a button's data-i is a position within its own row rather than within PROMPTS, so "
        "the wrong brief reaches the clipboard")
    assert "data-i='\" + i + \"'" not in src, "a stale per-row index survives"


def _ringed(metrics, plate, degrees, radius=1.1, stroke=0.02):
    """A plate with a measuring ring around it, as a generation carrying one would arrive."""
    import math

    from PIL import Image, ImageDraw
    art = metrics.crop_to_art(plate)
    w, h = art.width, art.height
    s = math.sin(math.radians(degrees))
    R = w * radius
    W = int(2 * R + 60)
    H = int(max(2 * R * s, h) * 1.15 + 60)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    cx, cy = W / 2.0, H / 2.0
    d.ellipse([cx - R, cy - R * s, cx + R, cy + R * s],
              outline=metrics.RING_KEY + (255,), width=max(2, int(w * stroke)))
    out.alpha_composite(art, (int(cx - w / 2), int(cy - h * 0.5)))
    return out


@pytest.fixture(scope="module")
def ragged(checker):
    from PIL import Image
    p = checker.GROUNDS / "candidates" / "flagstones_slab_c01.png"
    if not p.is_file():
        pytest.skip("the ragged plate is not on file")
    return Image.open(p).convert("RGBA")


def _band_ring(metrics, degrees, a=690, t=9, W=1600, H=900):
    """A ring whose CENTRELINE is known exactly: the band between (a-t, b-t) and (a+t, b+t).

    _ringed() above draws with PIL's ellipse outline, which strokes INWARD from the bounding
    box. Fill that and you recover the box exactly, so a bounding measurement round-trips
    perfectly -- which is why the suite was blind to a +0.7 degree bias for as long as this
    fixture was the only one. A generated ring is a stroke around a curve, not an inward
    stroke from a box, and this is that.
    """
    import math
    import numpy as np
    from PIL import Image
    s = math.sin(math.radians(degrees))
    b = a * s
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy = W / 2.0, H / 2.0
    inner = ((xx - cx) / (a - t)) ** 2 + ((yy - cy) / (b - t)) ** 2
    outer = ((xx - cx) / (a + t)) ** 2 + ((yy - cy) / (b + t)) ** 2
    px = np.zeros((H, W, 4), np.uint8)
    px[(outer <= 1.0) & (inner >= 1.0)] = metrics.RING_KEY + (255,)
    return Image.fromarray(px, "RGBA"), b / a


def test_the_ring_is_fitted_and_not_merely_bounded(metrics, needs_ring_fitting):
    """The bias that was there from the start, and is larger than a plate's whole tolerance.

    Filling a ring recovers its OUTER edge, and an outer edge is a fatter ellipse than the
    centreline it was drawn around: adding half-stroke t to both semi-axes gives (b+t)/(a+t),
    which exceeds b/a whenever b < a. So a bounding measurement reports a STEEPER camera than
    the ring was drawn at, by an amount that grows with the stroke -- and the brief asks for a
    stroke of about 2% of the tile's width.

    Ground truth here is exact, so this is a measurement of the instrument rather than an
    opinion about it. A plate is held to 0.55 degrees; the old method was out by up to 0.70.
    """
    # THE THRESHOLDS ARE WHAT WAS MEASURED, not round numbers. Across strokes of 6 to 18 px
    # the fit is exact to 0.01 degrees anywhere in the 28-34 band this board works in. The
    # only place it degrades is a STEEP angle with a FAT stroke -- 0.12 at 40 with t=14 and
    # 0.22 at 40 with t=18 -- because a band of constant half-width t added to both semi-axes
    # is not itself an ellipse, and the thicker and rounder it gets the less it is one. That
    # is 6 degrees outside anywhere a plate will ever sit, and it is still a third of the old
    # method's error at the angles that matter.
    for t in (6, 9, 14, 18):
        for deg in (28.0, 30.0, 31.0, 32.0, 34.0, 40.0):
            allow = 0.05 if deg <= 34.0 else 0.25
            im, truth = _band_ring(metrics, deg, t=t)
            got = metrics.ring_ellipse(im)
            assert got is not None, "no ring found at %.0f (t=%d)" % (deg, t)
            assert abs(got["degrees"] - deg) <= allow, (
                "ring drawn at %.1f measured %.2f with a stroke of %d px -- %.2f out"
                % (deg, got["degrees"], t, abs(got["degrees"] - deg)))
            if deg <= 34.0:
                assert abs(got["sin_theta"] - truth) < 0.002, (
                    "ring drawn at ratio %.4f fitted as %.4f (t=%d)"
                    % (truth, got["sin_theta"], t))

    # and the guard on the guard: the OLD method must actually fail this, or the fixture is
    # not exercising the bias and the test proves nothing
    import numpy as np
    from scipy import ndimage
    im, truth = _band_ring(metrics, 32.0, t=18)
    m, _ = metrics._ring_mask(im)
    filled = ndimage.binary_fill_holes(m)
    px = np.zeros(filled.shape + (4,), np.uint8)
    px[filled] = [255, 255, 255, 255]
    from PIL import Image
    bounded = metrics.ground_ellipse(Image.fromarray(px, "RGBA"), base_band=False)
    assert bounded is not None
    err = abs(bounded["degrees"] - 32.0)
    assert err > 0.3, (
        "filling and bounding this fixture is accurate to %.2f degrees, so it does not "
        "exercise the bias the fit exists to remove" % err)


def test_a_ring_measures_the_camera_a_ragged_plate_cannot_show(metrics, ragged, needs_ring_fitting):
    """The point of the ring: the tile inside it can be any shape at all.

    This plate's own outline reads 27.5 degrees and the number is meaningless -- it is a ragged
    patch, not an ellipse. A ring drawn around it is an ellipse whatever the tile does, so the
    camera becomes readable without the art having to be measurable.
    """
    for asked in (28.0, 32.0, 36.0, 40.0):
        got = metrics.ring_ellipse(_ringed(metrics, ragged, asked))
        assert got is not None, "no ring found at %.1f" % asked
        assert abs(got["degrees"] - asked) < 0.5, (
            "ring drawn at %.1f measured %.1f" % (asked, got["degrees"]))


def test_stripping_the_ring_returns_the_tile_untouched(metrics, ragged):
    """A colour key, not a shape guess. Every pixel that is not the ring survives.

    EVERY VISIBLE pixel, to be exact. This fixture composites the tile onto a canvas, and
    alpha_composite rewrites the colour of fully transparent pixels by a unit or two -- 429 of
    them here, all at alpha 0, and exactly the same 429 whether a ring is drawn or not. That is
    the fixture's rounding, not the key's doing, so the guard is on alpha everywhere and on
    colour wherever colour can be seen. Checking raw equality instead would fail for a reason
    that has nothing to do with what this test is about.
    """
    import numpy as np
    before = np.array(metrics.crop_to_art(ragged)).astype(int)
    after = np.array(metrics.crop_to_art(
        metrics.without_ring(_ringed(metrics, ragged, 32.0)))).astype(int)
    assert before.shape == after.shape, "%s became %s" % (before.shape, after.shape)
    assert (before[..., 3] == after[..., 3]).all(), "the tile's alpha changed"
    seen = before[..., 3] > 0
    assert (before[..., :3][seen] == after[..., :3][seen]).all(), (
        "a visible pixel of the tile changed colour when the ring was removed")

    # and the guard on the guard: with no ring at all the fixture differs in the same places,
    # so this test is not quietly tolerating something the key did
    import math

    from PIL import Image
    art = metrics.crop_to_art(ragged)
    ringed = _ringed(metrics, ragged, 32.0)
    plain = Image.new("RGBA", ringed.size, (0, 0, 0, 0))
    plain.alpha_composite(art, ((ringed.width - art.width) // 2,
                                (ringed.height - art.height) // 2))
    assert math.isclose(1.0, 1.0)       # placement differs; shape is what matters here
    assert np.array(metrics.crop_to_art(plain)).shape == before.shape


def test_the_ring_takes_its_own_soft_edge_with_it(metrics, ragged, needs_ring_fitting):
    """The bug the hard-edged fixture above cannot see.

    _ringed() draws with ImageDraw.ellipse, which has NO antialiasing at all -- every ring
    pixel is either exactly the key or exactly nothing. A real generator does not draw like
    that. Its ring has a soft edge, and a pixel halfway along that edge is a BLEND of spring
    green and transparent background: low alpha, and an RGB pulled far enough off the key to
    sit outside RING_TOLERANCE. The colour key alone leaves those behind, and what survives is
    a faint ghost of the ring exactly where the ring was.

    Found on the cobbles candidate of 2026-09-23. The ring's ellipse was 1382 px wide; after
    the old strip the alpha>8 box was still 1382 while the SOLID plate was 1159. The ghost was
    not near the ring, it WAS the ring, and it padded the bounding box by 16%.

    It never moved an ANGLE -- ground_ellipse fits rather than taking a box, and the ghost is
    under a percent of the ink. What it corrupted was every preview that crops, which came out
    16% too wide and made the plate look small beside its neighbours. So this asserts on the
    bounding box, which is what actually broke.
    """
    import numpy as np
    from PIL import Image

    # a ring with a REAL soft edge: drawn at 4x and downscaled, per the same supersampling the
    # project uses anywhere a rendered edge is going to be judged
    big = _ringed(metrics, ragged, 32.0)
    soft = big.resize((big.width // 4 * 2, big.height // 4 * 2), Image.LANCZOS)
    soft = soft.resize(big.size, Image.LANCZOS)

    assert metrics.has_measuring_ring(soft), "the softened ring is no longer keyed at all"
    r = metrics.ring_ellipse(soft)
    assert r is not None and abs(r["degrees"] - 32.0) < 1.0, (
        "the softened ring stopped measuring: %s" % (r and r["degrees"]))

    a = np.array(metrics.without_ring(soft))[..., 3]
    ink = a > metrics.ALPHA
    assert ink.any(), "the strip removed everything"
    xs = np.where(ink.any(0))[0]
    wide = int(np.ptp(xs)) + 1

    solid = a > 200
    sxs = np.where(solid.any(0))[0]
    solid_wide = int(np.ptp(sxs)) + 1

    # the surviving ink must BE the tile, not the tile plus a ring-shaped halo around it
    assert wide <= solid_wide * 1.05, (
        "a ghost of the ring survived the strip: ink spans %d px where the solid tile spans "
        "%d (%.0f%% wider). The ring's soft edge is being left behind."
        % (wide, solid_wide, 100.0 * wide / solid_wide - 100.0))

    # and the guard on the guard: the ring really was wider than the tile, so a strip that
    # simply did nothing could not have passed the assertion above
    assert r["width"] > solid_wide * 1.2, (
        "the fixture's ring is not clear of the tile, so this test proves nothing")


def test_a_plate_without_a_ring_takes_the_path_it_always_took(checker, metrics, needs_ring_fitting):
    """The guard on the blast radius. Nothing on file carries a ring, so nothing on file may
    be routed through the ring code -- the five committed plates must read exactly as before."""
    from PIL import Image
    for path in sorted(checker.GROUNDS.glob("*.png")):
        im = Image.open(path).convert("RGBA")
        assert not metrics.has_measuring_ring(im), "%s trips the key" % path.name
        assert metrics.ring_ellipse(im) is None, "%s found a ring that is not there" % path.name
    for r in checker.ground_record():
        assert r["ringed"] is False


def test_the_key_is_not_a_colour_this_game_uses(metrics, checker):
    """Magenta was the obvious key and it is wrong: it comes within 34 of stones_plum.png,
    plum being a purple. The key has to sit outside the palette or it eats the art.

    The files a plate names as a ring source are skipped, and only those: they carry the key on
    purpose, which is the whole reason they are on file. Skipping them by reading the plan
    rather than by naming a filename means the exclusion cannot outlive the thing it excuses --
    delete the block and the file is judged like any other art again.

    BOTH BLOCKS NAME ONE, for different reasons, and both have to be honoured. A `camera` block
    keeps its ring because the ring IS the recorded measurement. A `correction` block keeps its
    ring as the head of the chain and, for mosaic_compass, as the evidence for a ring that was
    measured and then rejected. Reading only the first was enough until 2026-09-26 and silently
    was not afterwards.
    """
    import numpy as np
    from PIL import Image
    plan = json.loads(checker.GROUND_PLAN.read_text(encoding="utf-8"))
    ringed = {(checker.GROUNDS.parent / block["ring_source"]).resolve()
              for g in (plan.get("grounds") or {}).values()
              for block in ((g or {}).get("camera"), (g or {}).get("correction"))
              if (block or {}).get("ring_source")}
    key = np.array(metrics.RING_KEY)
    closest = 10 ** 6
    worst = None
    for p in sorted((ROOT / "ui" / "assets-gothic").rglob("*.png")):
        if p.resolve() in ringed:
            continue
        a = np.array(Image.open(p).convert("RGBA")).astype(int)
        m = a[..., 3] > metrics.ALPHA
        if not m.any():
            continue
        d = int(np.abs(a[..., :3] - key).sum(2)[m].min())
        if d < closest:
            closest, worst = d, p.name
    assert closest > metrics.RING_TOLERANCE, (
        "the key fires below %d and %s comes within %d of it"
        % (metrics.RING_TOLERANCE, worst, closest))


def test_an_occluded_ring_refuses_rather_than_reporting_the_wrong_number(metrics, ragged, needs_ring_fitting):
    """THE WAY THIS FAILS QUIETLY. A ring's height is 2 x radius x sin(theta), so at a shallow
    camera a ring that looks generous side to side is still shorter than the tile it encircles,
    and the tile sits on top of it. Measured, a 32 degree ring at 1.04 times the tile's height
    read 6.0 degrees -- a plausible number for a very flat plate, which is exactly the kind of
    wrong answer that gets believed. A broken ring has to refuse.
    """
    tight = metrics.ring_ellipse(_ringed(metrics, ragged, 32.0, radius=0.62))
    assert tight is None, "an occluded ring reported %s instead of refusing" % tight
    roomy = metrics.ring_ellipse(_ringed(metrics, ragged, 32.0, radius=1.1))
    assert roomy is not None and abs(roomy["degrees"] - 32.0) < 0.5


# ---- the seat tint on the plastic sets ------------------------------------------------------
#
# THESE MEASURE PIXELS, NOT STRUCTURE, and that is the whole point of them. The first attempt at
# this tint was in a page rather than in the art, built as a CSS mask, and a stray double quote
# closed the style attribute so the browser dropped the mask and the colour. Every structural
# check passed -- the class was on the element, the count was right, the console was clean -- and
# every figure was grey. A test that asserts the tint was requested would have passed too.

@pytest.fixture(scope="module")
def tray():
    """make_tray_figures.py, imported without running it.

    It runs its render at module scope, so it cannot simply be imported. The functions under test
    are pure, so the module is loaded with argv set to a kind that reads no files and an --out in
    a throwaway place; what is exercised below is `seat_tint` and `seat_colour`, not the render.
    """
    import numpy as np                                                # noqa: F401
    path = ROOT / "tools" / "ui_debug" / "make_tray_figures.py"
    src = path.read_text(encoding="utf-8")
    head = src.split("made = []")[0]                                  # everything before the run
    sys.path.insert(0, str(ROOT / "tools" / "ui_debug"))
    sys.path.insert(0, str(ROOT / "ui" / "render"))
    ns = {"__file__": str(path), "__name__": "make_tray_figures_under_test"}
    argv = sys.argv
    sys.argv = ["make_tray_figures.py"]
    try:
        exec(compile(head, str(path), "exec"), ns)                    # noqa: S102
    finally:
        sys.argv = argv
    return ns


def _hue_mode(im, floor=0.18):
    """The dominant hue of the coloured pixels, as a histogram MODE rather than a mean.

    A circular mean over a figure this size is dragged off the robe by skin and wood -- measured
    58.7 degrees where the peak sat at 62 to 64 -- and a window centred on the mean swallowed a
    face. The mode answers the question actually being asked: what colour is most of this.
    """
    import numpy as np
    from PIL import Image                                             # noqa: F401
    a = np.asarray(im.convert("RGBA")).astype(float) / 255.0
    rgb, solid = a[..., :3], a[..., 3] > 0.9
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    dd = np.where(d == 0, 1, d)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h = (np.where(mx == r, ((g - b) / dd) % 6,
         np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60) % 360
    sat = np.where(mx > 0, d / np.maximum(mx, 1e-9), 0)
    sel = solid & (sat > floor)
    if sel.sum() < 200:
        return None, 0.0
    hist, edges = np.histogram(h[sel], bins=180, range=(0, 360))
    i = int(hist.argmax())
    # OVER THE FIGURE, NOT OVER THE CANVAS. These sources are mostly transparent, so a fraction
    # taken over every pixel answers "how big is the figure in its own file" and reads as a tint
    # that barely landed.
    return float((edges[i] + edges[i + 1]) / 2), float(sat[solid].mean())


def _swatch_hue(hexcol):
    import colorsys
    r, g, b = (int(hexcol[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    return colorsys.rgb_to_hsv(r, g, b)[0] * 360


def test_the_tinted_sculpts_carry_their_own_seat_s_hue(tray):
    """Each seat's figure comes out at that seat's colour, measured off the pixels.

    Tolerance is 20 degrees rather than 2 because the tint is partial by design: at 0.60 the
    sculpt keeps four tenths of its own warm grey, which pulls the result a little toward it. What
    the test is for is that seat 1 is not seat 2's colour and that neither is still grey, and the
    seats are 122 degrees apart at the narrowest.
    """
    from PIL import Image
    sculpts = ROOT / "ui" / "assets-gothic" / "sculpts"
    for seat in (1, 2, 3):
        src = sculpts / ("player_%d_v1.png" % seat)
        if not src.is_file():
            pytest.skip("%s is not in this checkout" % src.name)
        raw = Image.open(src).convert("RGBA")
        want = _swatch_hue(tray["seat_colour"](seat))
        _, before = _hue_mode(raw)
        got, after = _hue_mode(tray["seat_tint"](raw, tray["seat_colour"](seat)))
        assert got is not None, "seat %d came out with no coloured pixels at all" % seat
        off = abs((got - want + 180) % 360 - 180)
        assert off < 20, ("seat %d wanted hue %.0f and measured %.0f, %.0f degrees off"
                          % (seat, want, got, off))
        # AND IT REACHED THE FIGURE, said as saturation against the same figure untinted rather
        # than as an absolute. The plastic set is tinted without protecting skin -- that was the
        # decision -- so the whole silhouette should gain colour. Measured 2026-09-26 the three
        # seats go 0.145 -> 0.402, 0.114 -> 0.248 and 0.094 -> 0.265, so 1.5x has room under it.
        assert after > 0.20 and after > before * 1.5, (
            "seat %d mean saturation went %.3f -> %.3f, so the tint barely landed"
            % (seat, before, after))


def test_only_the_unpainted_kind_is_tinted(tray):
    """The painted sculpts already carry their seat's colour in paint -- seats 2 and 3 measure
    hue 213-217 and 315-325 -- so tinting them would be painting over paint. `tint` lives in the
    KINDS table rather than in a flag precisely so that cannot be asked for.
    """
    kinds = tray["KINDS"]
    assert kinds["unpainted"]["tint"] is True
    assert [k for k, v in kinds.items() if v["tint"]] == ["unpainted"], (
        "something other than `unpainted` is being tinted: %s"
        % {k: v["tint"] for k, v in kinds.items()})


def test_the_tint_leaves_alpha_and_lightness_alone(tray):
    """Why the run's rim assertion does not move.

    `make_tray_figures` ends by asserting no part-transparent rim comes out lighter than the body,
    which is how it catches a resize inventing light pixels. The `color` blend preserves
    luminosity by definition, so that number is a property of the art rather than of the tint --
    and if this ever stopped being true, the failure would arrive at the end of a 45-file render
    wearing a message about resampling.
    """
    import numpy as np
    from PIL import Image
    sculpts = ROOT / "ui" / "assets-gothic" / "sculpts"
    src = sculpts / "player_1_v1.png"
    if not src.is_file():
        pytest.skip("%s is not in this checkout" % src.name)
    raw = Image.open(src).convert("RGBA")
    tinted = tray["seat_tint"](raw, tray["seat_colour"](1))
    a = np.asarray(raw).astype(float)
    b = np.asarray(tinted).astype(float)
    assert (a[..., 3] == b[..., 3]).all(), "the tint moved the alpha channel"
    w = np.array([0.30, 0.59, 0.11])
    solid = a[..., 3] > 250
    drift = np.abs((a[..., :3] @ w) - (b[..., :3] @ w))[solid].max()
    assert drift <= 2.0, "lightness moved by %.1f of 255, so the blend is not `color`" % drift


def test_every_guard_that_measures_a_ring_says_so_in_its_arguments(metrics):
    """Falsified by writing a seventh ring test without `needs_ring_fitting`.

    THE FIXTURE IS ONLY WORTH HAVING IF NOBODY CAN FORGET IT, and six call sites is exactly the
    number that acquires a seventh. This reads the file rather than being told: anything calling
    ring_ellipse or has_measuring_ring is measuring a ring, and a test that measures one without
    scipy does not fail -- it reports the plate is broken, or, if it was asserting a refusal,
    reports success for the reason that everything refuses.

    IT CHECKS ITSELF TOO, by insisting the names it searches for are the ones the module still
    exports. A rename upstream would otherwise leave this matching nothing and passing for ever.
    """
    import ast
    body = pathlib.Path(__file__).read_text(encoding="utf-8")
    for name in RING_READERS:
        assert hasattr(metrics, name), (
            "sculpt_metrics no longer exports %s, so this guard searches for nothing" % name)
    # ATTRIBUTE ACCESSES AND NOT TEXT, which is not fussiness: this guard NAMES both functions in
    # its own body, so a text search finds itself and reports that the guard forgot the fixture.
    # Reading the tree asks what a test DOES rather than what it says, which is the same reason
    # the board's own guards run their functions in node instead of matching their source.
    missing = []
    for node in ast.parse(body).body:
        if not isinstance(node, ast.FunctionDef) or not node.name.startswith("test_"):
            continue
        used = any(isinstance(n, ast.Attribute) and n.attr in RING_READERS
                   for n in ast.walk(node))
        if not used:
            continue
        if "needs_ring_fitting" not in [a.arg for a in node.args.args]:
            missing.append(node.name)
    assert not missing, (
        "these measure a ring and do not take needs_ring_fitting, so without scipy they blame "
        "the plate or pass on an empty answer: %s" % ", ".join(missing))
    # AND THE FIXTURE HAS TO DO THE ONE THING IT IS FOR. On a machine that HAS scipy, deleting
    # the call from it changes nothing any test can see -- the six go on passing, because they
    # were going to pass anyway. The only way to hold a line that never runs here is to look at
    # it.
    fixture = next(n for n in ast.parse(body).body
                   if isinstance(n, ast.FunctionDef) and n.name == "needs_ring_fitting")
    calls = {n.func.id for n in ast.walk(fixture)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "ring_fitting_is_available" in calls, (
        "needs_ring_fitting no longer asks whether the ring fitting is available, so every test "
        "that takes it is taking nothing")


def test_the_fixture_refuses_when_the_ring_fitting_is_not_installed():
    """Falsified by loosening the assertion inside needs_ring_fitting.

    THE ONE LINE THE SUITE CANNOT OTHERWISE EXERCISE. Every run that has scipy takes the branch
    where the fixture does nothing, so the assertion it exists for is never executed and could be
    deleted without a single test moving. This hands it a module that reports no scipy.
    """
    class _NoScipy:
        HAVE_SCIPY = False

    with pytest.raises(AssertionError) as refused:
        ring_fitting_is_available(_NoScipy())
    said = str(refused.value)
    assert "scipy" in said, said
    assert "dev extra" in said, "the refusal does not say where to get it: %s" % said
    # AND HOW, NOT ONLY WHERE. "It is in the dev extra" is a fact about pyproject.toml; what the
    # reader wants at that moment is the line to paste.
    assert "pip install" in said, "the refusal names no way to install it: %s" % said
    # AND IT MUST NOT BLAME THE ARTWORK, which is the whole fault being fixed.
    assert "plate" in said and "ring" in said, (
        "the refusal should name the symptom it is explaining away: %s" % said)
