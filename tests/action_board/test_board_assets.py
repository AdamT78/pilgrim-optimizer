"""Guards for ui/board_v2/action_board.

There are few of them on purpose. This tool is deliberately small and most of what it does is
visible the moment you open it; what is NOT visible is the handful of rules it is built on, and
those are what erode. Each test below names the failure it exists to catch and how to falsify it.
"""
import ast
import base64
import hashlib
import importlib.util
import json
import math
import pathlib
import re
import shutil
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOL = ROOT / "ui" / "board_v2" / "action_board"
TMPL = TOOL / "action_board_v2.html.tmpl"
TEXT = ROOT / "ui" / "board_v2" / "duty_text.json"


def _load(name: str):
    spec = importlib.util.spec_from_file_location("_ab_" + name, TOOL / (name + ".py"))
    if spec is None or spec.loader is None:                       # pragma: no cover
        pytest.skip("cannot import %s" % name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    sys.path.insert(0, str(TOOL))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(TOOL))
    return mod


def decls_for(page: str, sel: str) -> str:
    """Every declaration the page makes for one exact selector, comments stripped, joined.

    EVERY RULE WITH THE SELECTOR, NOT THE FIRST ONE FOUND, and that distinction has bitten. A
    selector gets written more than once when its parts arrive for different reasons -- .seal
    .filled is written twice, once to take the old ground away and once to light it, each with
    its own paragraph. The cascade reads all of them; a guard that reads the first one passes or
    fails on where a line happened to be typed.
    """
    css = re.sub(r"/\*.*?\*/", " ", page, flags=re.S)
    found = re.findall(re.escape(sel) + r"\{([^}]*)\}", css)
    assert found, "%s has no rule" % sel
    return ";".join(found)


@pytest.fixture(scope="module")
def geo():
    return _load("geometry")


@pytest.fixture(scope="module")
def gen():
    return _load("board_assets")


# =================================================================================================
# THE SPACING RULE
#
# The board has exactly two distances in it: GAP everywhere, and GAP_WIDE in the one place where
# the distance is carrying a meaning -- between the controls that belong to this turn and the ones
# that are always there. A third value would make that distinction say nothing.
#
# This is the test I most wanted. A spacing rule is not enforced by anybody noticing; it goes one
# box at a time, each change defensible on its own, and by the time it looks wrong there is no
# single commit to point at.

def test_every_gap_on_the_board_is_sixteen_or_thirty_two(geo):
    """Falsified by nudging any box by a pixel: geometry.gaps() names which gap went wrong."""
    assert geo.check() == [], "\n".join(geo.check())
    assert set(geo.gaps().values()) <= {geo.GAP, geo.GAP_WIDE}, geo.gaps()


def test_the_hand_check_still_runs_as_a_script():
    """`python geometry.py` prints the gaps and the complaints, and it can break while every
    other test passes.

    THIS IS A REAL FAULT, CAUGHT BY HAND AND NOT BY ANYTHING HERE. A helper that the module body
    does not call -- token_slots(), as it happens -- ended up BELOW the `if __name__` block while
    the Tithe was being tightened. Every import of the module went on working, because check()
    only reaches that helper when it is called and by then the whole file has executed. Run as a
    script, the block fires partway down the file and the name is not bound yet: the gaps print,
    and then it dies on a NameError in the middle of the output.

    Nothing else here can see it. Every other guard imports geometry, which is the one way of
    loading it that cannot fail this way -- so the hand check, which is how these numbers are
    actually read, is the only consumer with no test and the only one that broke.

    Falsified by moving any def below the `if __name__` block.
    """
    import subprocess
    r = subprocess.run([sys.executable, TOOL / "geometry.py"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, "python geometry.py exits %d:\n%s" % (r.returncode, r.stderr[-800:])
    # AND IT PRINTED THE CHECK, not just the gaps. A script that died after the gaps table exits
    # non-zero, which the line above catches; one that silently stopped CALLING check() would not.
    assert "sound" in r.stdout or "  " in r.stdout.split("\n\n")[-1], (
        "the hand check printed no verdict:\n%s" % r.stdout[-400:])


def test_the_gaps_are_named_rather_than_counted(geo):
    """A set of values alone would pass on a board where two things OVERLAPPED by -16.

    So gaps() returns a mapping and every entry is positive. Falsified by moving the City above
    Hire Building, which leaves the set {16, 32} intact and the board nonsense.
    """
    for name, v in geo.gaps().items():
        assert v > 0, "%s is %d, so those two overlap" % (name, v)


def test_the_card_is_exactly_two_to_one(geo):
    """The masters are generated at 2:1, so `fit: cover` must have nothing to crop.

    Every earlier shape clipped something -- the 375 x 184 slot took 1.9% of the height, a
    600 x 320 box took 6.25% of the width. Falsified by changing ART_W or ART_H alone.
    """
    assert geo.ART_W / geo.ART_H == pytest.approx(2.0, abs=1e-9)
    # THE ROW NO LONGER STARTS ON THE RIBBON'S FIRST COLUMN, AND THAT IS A DELIBERATE LOSS.
    #
    # It did, and the alignment was the one vertical a player's eye could hold: the card's left
    # edge and where the ribbon begins were one x. Six buildings stand to the left of the first
    # card now, so the row has to make room for them -- and what replaces the alignment is an
    # arrangement symmetrical about the wheel, which geometry's own check() holds.
    #
    # WHAT IS STILL TRUE IS THAT THE ROW IS ONE THING. The first card is at the row's left edge
    # and the row is as wide as two cards and a gap, wherever it stands; those were the parts of
    # the old claim that survive the move, so they are what is asserted.
    assert geo.art_slots()["actionA"]["x"] == geo.ROW_X, "the first card is not at the row's left"
    assert geo.ROW_X > geo.X0, (
        "the card row opens at %d, on or left of the module's margin -- there is a building "
        "column before it and it has nowhere to stand" % geo.ROW_X)
    # AND THE ROOM IT MADE IS EXACTLY WHAT A COLUMN AND A WIDE GAP COME TO, which is the claim
    # the move was for. A row that drifted right would leave the left column floating.
    assert geo.ROW_X - geo.GAP_WIDE - geo.SITE_W >= 0, (
        "the left-hand building column starts at %d, off the canvas"
        % (geo.ROW_X - geo.GAP_WIDE - geo.SITE_W))
    assert geo.ROW_X + 2 * geo.ART_W + geo.ART_GAP + geo.GAP_WIDE + geo.SITE_W \
        == geo.CANVAS_W - geo.GAP, (
        "the right-hand building column does not end one gap inside the canvas")
    assert geo.ART_W == 3 * geo.SLICE_W + 2 * geo.TILE_GAP, (
        "a card is %d wide, which is not three of the ribbon's columns" % geo.ART_W)
    # AND IT STILL ENDS IN THE CONTROLS COLUMN -- the eighth tile's mark, carried down. Both ends
    # of the row now land on a tile: Clerical's left edge and Allocation's mark.
    assert geo.ROW_END == geo.MARKS_X + geo.MARKS_W, (
        "the row ends at %d and the controls column at %d"
        % (geo.ROW_END, geo.MARKS_X + geo.MARKS_W))
    # THE ROW IS NO LONGER PACKED, AND THAT IS THE CHANGE. It used to be cards, gap, cards, gap,
    # Tithe, gap, marks with nothing over, so the Tithe was whatever the others did not want.
    # Pulling the row left by 77 while the column stayed on Allocation's mark opened real air
    # between the Tithe and the controls, and the Tithe is now DECLARED rather than derived.
    #
    # SO THE ASSERTION IS THAT THE SLACK IS THERE, not that the parts sum to the whole: a sum that
    # balanced would mean either the Tithe had silently grown into the air or the column had been
    # dragged off its tile. check() owns how much slack is enough; this owns that it exists.
    packed = geo.ART_W * 2 + 2 * geo.ART_GAP + geo.TITHE_W + geo.GAP + geo.MARKS_W
    assert packed < geo.ROW_W, (
        "the row is packed edge to edge again (%d in a row of %d), so either the Tithe took the "
        "air or the column left the eighth tile" % (packed, geo.ROW_W))
    assert geo.TITHE_X + geo.TITHE_W < geo.MARKS_X - geo.GAP, (
        "the Tithe ends at %d and the column starts at %d, which is a gap rather than the space "
        "the row was moved to open" % (geo.TITHE_X + geo.TITHE_W, geo.MARKS_X))
    # AND IT STOPS SHORT OF THE MARGIN, which is the visible price and the thing somebody will be
    # tempted to "fix" by stretching the Tithe into it. The strip is the tile's own right margin
    # round its mark, carried down -- not a round number, and not nothing.
    assert geo.ROW_END < geo.X0 + geo.WORK_W, (
        "the row reaches the working edge again, so the column is back on the margin")
    # THE CARDS ARE STILL EXACTLY THREE TILES. ART_H is half ART_W and the wheel takes what the
    # cards leave, so paying for anything on this row by shaving a few pixels off each card -- the
    # cheap way, and the one that looks harmless in a diff -- would shorten the cards, shorten the
    # row and move the wheel.
    assert geo.ART_W == 3 * geo.SLICE_W + 2 * geo.TILE_GAP, (
        "a card is %d wide and three columns are %d -- the row was paid for out of the cards"
        % (geo.ART_W, 3 * geo.SLICE_W + 2 * geo.TILE_GAP))
    assert geo.TITHE_W < geo.TILE_PITCH, (
        "the Tithe is %d and a tile and a gap is %d, so nothing was tightened"
        % (geo.TITHE_W, geo.TILE_PITCH))
    # AND THE CARD IS MEASURED OFF THE RIBBON, which is what makes its edges land on column
    # edges. On COLUMNS, not on drawn tiles: three tiles and two gaps is 254 now, and the card is
    # three of the units the ribbon is divided into, which is what it always was.
    assert geo.ART_W == 3 * geo.SLICE_W + 2 * geo.TILE_GAP, (
        "a card is %d wide, which is not three of the ribbon's columns and their two gaps"
        % geo.ART_W)


def test_every_card_on_disk_is_exactly_two_to_one(gen, geo):
    """The test above says the SLOT is 2:1. This says the pictures put in it are.

    WRITTEN BECAUSE A CARD AT THE WRONG RATIO WAS REFUSED BY HAND AND NOTHING WOULD HAVE
    STOPPED IT. On 2026-10-20 a Clerical v05 was offered at 1672 x 941, ratio 1.7768, where
    every card in this tree is 1774 x 887. It was measured and declined by a person; no script
    looked at it, and the next one might arrive when nobody is measuring.

    AND THE RECORDS WERE WRONG ABOUT WHAT WOULD HAVE HAPPENED TO IT, which is the part worth
    keeping. They said, for as long as they had mentioned it, that an off-ratio card would begin
    CROPPING -- the reassuring failure, where you lose an edge and see that you have. It would
    not crop. `bundled_art()` calls `_inline()` with an explicit size and `_inline()` does
    `im.resize((ART_W * 2, ART_H * 2))`: a plain resize, no crop, no aspect preservation. That
    v05 would have been SQUASHED 11.2% vertically at build time, and the template's
    `object-fit: cover` would then have seen a 2:1 image in a 2:1 box and done nothing at all.
    A squash has no edge to notice. It just makes everyone slightly too tall.

    THE RULE NEEDS NO TOLERANCE AND SO INVENTS NONE. An integer raster is exactly 2:1 when its
    width is twice its height and at no other size, so the check is `w == 2 * h` rather than a
    ratio compared against a threshold somebody would have to justify. ART_RATIO is asserted
    against 2.0 next door, so the two halves cannot drift apart.

    IT WALKS WHAT THE BOARD DRAWS, NOT A LIST KEPT HERE. The slot folders come from the
    generator's own `non_slot_folders()`, so seals, icons, cutouts and masters are excluded by
    the same call that excludes them from the page -- a new kind of square picture filed under a
    duty folder cannot quietly become a card this test then fails on.

    Falsified by filing a card at any size whose width is not twice its height.
    """
    from PIL import Image

    rec = json.loads(gen.ATTRIB_FILE.read_text(encoding="utf-8"))["files"]
    skip = set(gen.non_slot_folders())
    wrong, checked = [], 0
    for path, e in sorted(rec.items()):
        if not path.startswith("duty_actions/"):
            continue
        rel = path[len("duty_actions/"):]
        parts = rel.split("/")
        if len(parts) < 3 or set(parts[:-1]) & skip:
            continue
        if gen.slot_of(rel, e) not in ("left", "right"):
            continue
        if e.get("state", "present") != "present":
            continue
        f = gen.ART_DIR / rel
        if not f.is_file():
            continue          # a recorded file that is gone is another test's fault to report
        w, h = Image.open(f).size
        checked += 1
        if w != 2 * h:
            wrong.append("%s is %d x %d, ratio %.4f, so the board would squash it %.1f%% "
                         "vertically and nothing would look cropped"
                         % (path, w, h, w / h, 100 * abs((w / h) / geo.ART_RATIO - 1)))
    assert checked, "no card art was found, so this is not testing anything"
    assert not wrong, "\n".join(wrong)


def test_the_wheel_takes_its_shape_from_the_asset_and_not_from_here(geo):
    """The drawing is borrowed by path; a ratio copied into this tree would stop matching it.

    Falsified by hard-coding WHEEL_RATIO: this reads the asset's own viewBox and compares.
    """
    if not geo.WHEEL_ASSET.is_file():
        pytest.skip("the wheel asset is not in this tree")
    m = re.search(r'viewBox\s*=\s*"\s*[-\d.]+\s+[-\d.]+\s+([-\d.]+)\s+([-\d.]+)\s*"',
                  geo.WHEEL_ASSET.read_text(encoding="utf-8"))
    assert m, "the asset has no viewBox"
    assert geo.WHEEL_RATIO == pytest.approx(float(m.group(2)) / float(m.group(1)))
    assert geo.WHEEL_H == pytest.approx(geo.WHEEL_W * geo.WHEEL_RATIO, abs=1.0)


def test_every_duty_stands_on_a_face_the_drawing_actually_has(geo):
    """face_of() is arithmetic rather than a list, but the drawing still has to agree.

    Falsified by renaming a path in the SVG, or by moving a duty off a 45 degree multiple.
    """
    if not geo.WHEEL_ASSET.is_file():
        pytest.skip("the wheel asset is not in this tree")
    svg = geo.WHEEL_ASSET.read_text(encoding="utf-8")
    seen = set()
    for slug, _name, deg in geo.DUTIES:
        face = geo.face_of(deg)
        assert 'id="%s"' % face in svg, "%s stands on %r, which the drawing has no path for" % (
            slug, face)
        assert face not in seen, "two duties stand on %r" % face
        seen.add(face)


# =================================================================================================
# THE SAVE'S TWO PATHS
#
# Served, the button POSTs and the generator writes the files. Opened as a file it can only
# download. They must write the same keys into the same document -- the placement sheet learned
# this the hard way, when its offline path wrote the wire payload under the name of the placement
# file, a shape that file never has.

def test_the_v2_board_has_no_way_to_write_into_the_repository(gen):
    """The board replaces no pictures and posts no saves, and this records that it is deliberate.

    THIS GUARD USED TO HOLD THE OPPOSITE. It checked that the v2 page took its key lists from
    the build rather than typing them -- a real rule while the page had a save button, and a
    rule about nothing the moment the button went. A guard whose subject has been removed is
    not loosened or left passing on an empty string; it is replaced by the rule that is true
    now, so the removal is a thing the suite states rather than a thing it stopped mentioning.

    PICTURE REPLACEMENT WAS A LAB AFFORDANCE ON A BOARD THAT IS THE GAME. Clicking a slot opened
    a file picker, a file dropped on one replaced it, and `save` posted the originals to the
    development server, which filed and recorded them. It is gone at the request of the person
    whose board it is. If it comes back it should come back somewhere that is not the board, and
    this is what will say so.

    THE MACHINERY IT POSTED TO IS STILL HERE AND IS STILL GUARDED. board_assets keeps SAVE_KEYS,
    MANIFEST_KEYS, IMAGE_KEYS and save(), with the tests below them unchanged: they are shared
    module code, they still describe themselves correctly, and nothing on this board calls them
    any more. That is worth knowing and is not this guard's business to tidy away.

    Falsify: put a file input, a drop handler, a save post or the key-list slot back on the page.
    """
    page = TMPL.read_text(encoding="utf-8")
    # THE TWO BUTTONS BY NAME AS WELL AS THE MACHINERY BEHIND THEM. A mutation putting them back
    # in the pane passed everything: the pane's roll call asks whether each control it NAMES is
    # there, which is the right question for a list of what must exist and says nothing about a
    # control that should not. A button with no handler is exactly what creeps back.
    for gone in ("__SAVEKEYS__", "pickFile", "wireDrop", "takeFile", "doSave", "PENDING",
                 "S.editing", "body.editing", "id=bEdit", "id=bSave"):
        assert gone not in page, (
            "%r is back on the board, so picture replacement has returned to the page that is "
            "the game" % gone)
    assert 'type = "file"' not in page and 'inp.type' not in page, (
        "the board opens a file picker again")
    assert "/save" not in page, "the board posts saves again"
    # AND THE SHARED MACHINERY IS UNTOUCHED, which the guards below this one still cover.
    assert gen.MANIFEST_KEYS and gen.IMAGE_KEYS and gen.SAVE_KEYS, (
        "board_assets lost the save key lists, which are shared module code and were not this "
        "removal's to take")


def test_a_save_refuses_a_key_the_manifest_has_no_room_for(gen, tmp_path, monkeypatch):
    """Silently dropping an unknown key is how a page comes to think it saved something.

    Falsified by making save() ignore extras instead of raising.
    """
    monkeypatch.setattr(gen, "MANIFEST", tmp_path / "action_board.json")
    with pytest.raises(ValueError):
        gen.save({"manifest": {"art": {}, "nonsense": 1}})
    with pytest.raises(ValueError):
        gen.save({"wire": {}})
    gen.save({"manifest": {"art": {"clerical/actionA": "x.png"}}})
    written = json.loads((tmp_path / "action_board.json").read_text(encoding="utf-8"))
    assert written["art"] == {"clerical/actionA": "x.png"}
    # Checked on the DATA, not on the raw text: the manifest's own note explains why bytes are
    # not in it, so a substring search finds the explanation and calls it the fault.
    assert set(written) <= ({"note", "version"} | set(gen.MANIFEST_KEYS)), sorted(written)
    assert "bytes" not in json.dumps({k: v for k, v in written.items() if k != "note"})


def test_the_manifest_names_files_and_never_carries_them(gen, tmp_path, monkeypatch):
    """PATHS, NOT BYTES. A manifest with pictures in it is megabytes nobody can read a diff of,
    and it is the reason the layout lab's export is 12.8 MB. Falsified by adding a bytes field."""
    monkeypatch.setattr(gen, "MANIFEST", tmp_path / "m.json")
    gen.save({"manifest": {"art": {"clerical/actionA": "clerical_gain_piety_left_v03.png"}}})
    raw = (tmp_path / "m.json").read_text(encoding="utf-8")
    assert "data:image" not in raw and "base64" not in raw
    assert len(raw) < 4096, "a manifest of one entry came to %d bytes" % len(raw)


def test_a_replaced_picture_never_overwrites_the_one_it_replaces(gen, tmp_path):
    """NOTHING IS OVERWRITTEN -- this tool has no undo, and not overwriting IS the undo.

    Falsified by having next_version() return a fixed name.
    """
    (tmp_path / "clerical_gain_piety_left_v03.png").write_bytes(b"old")
    nxt = gen.next_version(tmp_path, "clerical_gain_piety_left")
    assert nxt.name == "clerical_gain_piety_left_v04.png"
    assert not nxt.exists()
    assert gen.next_version(tmp_path, "nothing_here").name == "nothing_here_v01.png"


# =================================================================================================
# THE BUILD

def test_the_build_refuses_a_template_with_a_hole_left_in_it(monkeypatch, tmp_path):
    """A token left in the page is not an error the browser reports -- it renders `__IMAGES__`
    as text inside a script and the page simply does not work, with nothing pointing at the
    build. So the build is what fails. Falsified by removing the check.

    ASKED OF THE BUILD THAT STILL MAKES A PAGE. Both builds carried this check and only the
    older one was guarded; that one has gone with its board, and the check it was holding is
    the same line in the build that remains."""
    board = _load("generate_action_board_v2")
    broken = tmp_path / "t.tmpl"
    broken.write_text(TMPL.read_text(encoding="utf-8") + "\n<!-- __NOT_FILLED__ -->\n",
                      encoding="utf-8")
    monkeypatch.setattr(board, "TMPL", broken)
    with pytest.raises(SystemExit) as e:
        board.build()
    assert "__NOT_FILLED__" in str(e.value)


def test_the_page_restates_no_geometry(gen):
    """EVERY NUMBER COMES FROM geometry.py. A pixel typed into the template is a number that
    will differ from the module's the first time one of them moves, and the playable board will
    import the module rather than the page -- so the page is the copy that goes quietly wrong.

    Falsified by writing any of the board's own figures into the template.
    """
    # COMMENTS ARE PROSE, not geometry -- the notes in the template quite reasonably mention
    # "590 x 295" while explaining why the originals must not be posted. Strip them first, so
    # this is a test about the code rather than about the writing.
    page = TMPL.read_text(encoding="utf-8")
    page = re.sub(r"/\*.*?\*/", " ", page, flags=re.S)
    page = re.sub(r"<!--.*?-->", " ", page, flags=re.S)
    page = re.sub(r"(?m)^\s*//.*$", " ", page)
    geo = _load("geometry")
    # MARKS_X AND ROAD_Y STAND WHERE CONFIRM_Y USED TO. The confirm row is gone, and a banned set
    # that quietly shrank when one of its members was deleted would be a guard getting weaker as
    # the board changes -- so the two objects that replaced it are named here instead.
    banned = {geo.CANVAS_W, geo.CANVAS_H, geo.ART_W, geo.ART_H, geo.ART_Y, geo.ROAD_Y,
              geo.MARKS_X, geo.SIDE_X, geo.SIDE_W, geo.WHEEL_Y, geo.TILE_W, geo.RIBBON_Y}
    found = set(int(n) for n in re.findall(r"(?<![\w.#-])(\d{3,4})(?![\w.%])", page))
    overlap = sorted(found & banned)
    assert not overlap, ("the template has %s written into it, and those are geometry.py's"
                         % ", ".join(str(n) for n in overlap))


def test_every_folder_under_a_duty_is_either_an_action_or_declared_not_to_be(gen):
    """A new folder beside a duty's actions silently becomes one of them.

    WHAT HAPPENED. `cutouts/` was added to hold the icons with their painted field knocked out --
    deliberately not on the board, since markFolders still lists only seals and icons. But the
    card art is found by walking every folder under a duty and skipping the ones nonSlotFolders
    names, and `cutouts` was not in that list. The cutouts carry `slot: left` and `slot: right`,
    so they qualified as card art; the walk takes the last match in sorted order; and `cutouts`
    sorts after `action_a`, `build_road` and `construct_building`. Five cards -- Taxation, both
    Build Roads, both Construct -- quietly drew a 68px emblem stretched across 590 x 295. The
    other five survived only because their folder names happen to sort after the letter c.

    THE LISTS ANSWER DIFFERENT QUESTIONS, which is the trap. markFolders is where a tile's MARK
    may come from; nonSlotFolders is which folders are not an ACTION. A folder can need to be in
    the second without being in the first, and that is exactly the case that was missed.

    So this derives the invariant instead of restating a list: every directory that exists under
    a duty is either one of that duty's action folders, or declared not to be one. Falsified by
    adding any folder under a duty without telling nonSlotFolders about it.
    """
    import json
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json").read_text(encoding="utf-8"))
    slot_folders = rec["slotFolders"]
    skip = set(gen.non_slot_folders())
    art_dir = ROOT / "ui" / "board_v2" / "duty_actions"

    stray = []
    for duty_dir in sorted(p for p in art_dir.iterdir() if p.is_dir()):
        mine = set((slot_folders.get(duty_dir.name) or {}).values())
        for sub in sorted(p for p in duty_dir.iterdir() if p.is_dir()):
            if sub.name in mine or sub.name in skip:
                continue
            stray.append("%s/%s" % (duty_dir.name, sub.name))
    assert not stray, (
        "these folders are under a duty and are neither one of its actions nor in "
        "nonSlotFolders, so the card walk will take them for artwork: %s" % sorted(set(stray)))


def test_a_card_is_drawn_from_its_own_slots_folder(gen):
    """The direct statement of what went wrong, asserted on the result rather than the rule.

    attribution.json's slotFolders says which folder holds each action's pictures. Whatever the
    walk does, the file it ends up inlining for a slot has to have come out of that folder --
    which is the one thing the five broken cards were not doing, while every list involved still
    looked correct on its own.

    Falsified by any folder that shadows a slot's own, whatever the reason.
    """
    import json
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json").read_text(encoding="utf-8"))
    slot_folders = rec["slotFolders"]
    _art, by_duty, _notes = gen.bundled_art()
    assert by_duty, "no card art was bundled at all"

    wrong = []
    for duty, slots in sorted(by_duty.items()):
        for slot, (_key, filename) in sorted(slots.items()):
            want = (slot_folders.get(duty) or {}).get(slot)
            if want is None:
                wrong.append("%s %s has art and no folder recorded for it" % (duty, slot))
                continue
            if not (ROOT / "ui" / "board_v2" / "duty_actions" / duty / want / filename).is_file():
                wrong.append("%s %s drew %s, which is not in %s/" % (duty, slot, filename, want))
    assert not wrong, "\n".join(wrong)


def test_every_cutout_still_comes_out_of_the_icon_it_says_it_came_from():
    """The committed cutouts are derived files, so the derivation has to still produce them.

    A derived file in a repository is a claim: run this script on that input and you get these
    bytes. Nothing was checking it. Change a threshold, change the cream, hand-edit one in an
    image editor, or regenerate against a newer icon, and the files and their records would drift
    apart silently -- and because the board does not draw them yet (markFolders lists seals and
    icons only), nothing would look wrong for as long as they sit unused. The day they are
    switched on is the worst possible day to find out.

    PIXELS, NOT BYTES, and deliberately. The obvious guard is a sha256 of a re-encode, and it
    would fail the first time CI's libwebp differed from the machine that wrote the file -- a red
    build that means nothing. What is actually being claimed survives the encoder: the alpha
    channel is carried losslessly by WebP, so it must match exactly, and the colour is a flat
    cream by construction, so it must be that cream everywhere the alpha shows anything.

    Falsified by changing LO, HI or CREAM in the script, or by editing any cutout.
    """
    import importlib.util
    import numpy as np
    from PIL import Image

    spec = importlib.util.spec_from_file_location(
        "_knockout", ROOT / "tools" / "duty_art" / "knockout_icons.py")
    knock = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = knock
    spec.loader.exec_module(knock)

    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json").read_text(encoding="utf-8"))
    files = rec["files"]
    art = ROOT / "ui" / "board_v2" / "duty_actions"
    cutouts = sorted(art.glob("*/cutouts/*.webp"))
    assert cutouts, "there are no cutouts in this tree at all"

    for f in cutouts:
        rel = "duty_actions/%s" % f.relative_to(art).as_posix()
        assert rel in files, "%s has no attribution entry" % rel
        entry = files[rel]
        src = f.parent.parent / "icons" / entry["derivedFrom"]
        assert src.is_file(), "%s says it came from %s, which is not there" % (rel, src.name)

        made = knock.knockout(src)
        have = Image.open(f).convert("RGBA")
        assert made.size == have.size, "%s is %s and the derivation gives %s" % (
            f.name, have.size, made.size)

        a, b = np.asarray(made), np.asarray(have)
        # ALPHA EXACTLY, EVERYWHERE. It is the whole content of a cutout -- the emblem is a shape
        # cut in the alpha channel and the colour is a constant -- and lossless WebP carries it
        # bit for bit, so there is nothing to be approximate about.
        assert np.array_equal(a[:, :, 3], b[:, :, 3]), (
            "%s no longer has the alpha the knockout produces from %s" % (f.name, src.name))

        # AND THE COLOUR EXACTLY, WHERE ANY OF IT SHOWS. Not under the fully clear pixels: the
        # encoder drops their colour whatever `exact` is asked for, so the file comes back with
        # 246 where 248 was written in regions nothing draws. Asserting the whole array failed on
        # precisely those pixels, which is a true difference about a thing that cannot be seen.
        #
        # THIS HALF IS STRICT BECAUSE THE FILES ARE LOSSLESS, and they are lossless because the
        # loose version of this guard caught the reason: at quality 90 the cream was written 236
        # and read back 235, so "one flat colour" was not true of what was stored.
        shown = b[:, :, 3] > 0
        assert shown.any(), "%s is entirely transparent" % f.name
        assert np.array_equal(a[:, :, :3][shown], b[:, :, :3][shown]), (
            "%s is no longer the colour the knockout paints" % f.name)
        for i, want in enumerate(knock.CREAM):
            assert (b[:, :, i][shown] == want).all(), (
                "%s is not the flat cream the derivation paints" % f.name)


def test_a_cutouts_record_quotes_the_numbers_the_script_actually_uses():
    """Fourteen records restate the thresholds in prose; the script owns them.

    `modifications` says "alpha ramped from luminance 30 to 180" and names the cream, because a
    record that only said "knocked out" would describe nothing anyone could repeat. But that makes
    the record a second copy of three constants, and the copy cannot answer back: change LO in the
    script and fourteen entries quietly describe a derivation that no longer happened.

    Falsified by editing either side alone.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_knockout2", ROOT / "tools" / "duty_art" / "knockout_icons.py")
    knock = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = knock
    spec.loader.exec_module(knock)

    said_ramp = "luminance %d to %d" % (int(knock.LO), int(knock.HI))
    said_cream = "rgb(%d, %d, %d)" % knock.CREAM

    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json").read_text(encoding="utf-8"))
    checked = 0
    for rel, entry in rec["files"].items():
        if "/cutouts/" not in rel:
            continue
        checked += 1
        mod = entry.get("modifications", "")
        assert said_ramp in mod, "%s does not quote the script's ramp (%s)" % (rel, said_ramp)
        assert said_cream in mod, "%s does not quote the script's cream (%s)" % (rel, said_cream)
    assert checked, "no cutout records to check"


def test_the_cutter_will_not_climb_over_art_it_did_not_make():
    """THE ONE THING THAT COULD SILENTLY PUT THE OLD ICONS BACK ON THE BOARD.

    Three of this board's trees are picked by VERSION rather than by folder -- the three
    controls through bundled_controls() and the four tithe resources through bundled_tithe(),
    both taking the highest vNN. For those, filing a cut IS the switch, which is exactly what
    makes them unsafe for a drawing that arrives READY TO USE.

    THE FAILURE HAS THREE STEPS AND NONE OF THEM ERRORS. A flat emblem on transparency has no
    painted field, so cut_by_version never chooses it as the source; it is simply the newest
    file. It is also not the cut of anything, so the "already this exact cut" comparison does
    not fire. So the next --write cuts the OLD v01 drawing again and files it one version ABOVE
    the new art, that version wins, and the board goes back to the picture that was replaced.
    Nothing is reported, because every rule involved is working as written.

    IT WAS LIVE FOR A FORTNIGHT. The four tithe resources were replaced on 2026-11-28 with
    drawings that needed no cutting, filed as v04 in the cutter's own folder; from that commit
    a dry run offered resource_*_icon_v05 for all four, cut from the v01 drawings.

    SO THE RECORD IS ASKED, in the word it already has: `archive: "self"` means a file that is
    its own untouched original -- the same meaning generate_icon_sizer.origin_of gives it. This
    drives the real cut_by_version against a tree built here and checks that it leaves it alone,
    rather than reading the source for the word.

    Falsify: drop the archive test from cut_by_version, or ask it of the source rather than of
    the newest version.
    """
    import importlib.util
    import numpy as np
    from PIL import Image

    spec = importlib.util.spec_from_file_location(
        "_knockout3", ROOT / "tools" / "duty_art" / "knockout_icons.py")
    knock = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = knock
    spec.loader.exec_module(knock)

    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        # v01: a DRAWING -- light emblem on a painted dark field, which is what the cutter cuts.
        a = np.zeros((64, 64, 4), dtype=np.uint8)
        a[:, :, :3] = 20
        a[:, :, 3] = 255
        a[20:44, 20:44, :3] = 245
        Image.fromarray(a, "RGBA").save(folder / "control_zz_icon_v01.webp", "WEBP", lossless=True)
        # v02: the ready-made art -- flat cream on transparency, no field to take off.
        b = np.zeros((64, 64, 4), dtype=np.uint8)
        b[18:46, 18:46] = (248, 236, 201, 255)
        Image.fromarray(b, "RGBA").save(folder / "control_zz_icon_v02.webp", "WEBP", lossless=True)

        found = {"zz": [(1, folder / "control_zz_icon_v01.webp"),
                        (2, folder / "control_zz_icon_v02.webp")]}
        rel = "controls/icons/%s"
        drawn = {rel % "control_zz_icon_v01.webp": {"licence": "x"}}

        # WITHOUT THE WORD, the cutter climbs: v03 is offered over the ready-made v02.
        knock.cut_by_version(found, folder, "control_%s_icon_v%02d", rel,
                             dict(drawn), False, np)
        offered = folder / "control_zz_icon_v03.webp"
        knock.cut_by_version(found, folder, "control_%s_icon_v%02d", rel,
                             dict(drawn), True, np)
        assert offered.is_file(), (
            "the cutter did not climb over an unmarked ready-made file, so this test is not "
            "exercising the case it exists for")
        offered.unlink()

        # WITH IT, the newest version is left alone.
        guarded = dict(drawn)
        guarded[rel % "control_zz_icon_v02.webp"] = {"licence": "x", "archive": "self"}
        knock.cut_by_version(found, folder, "control_%s_icon_v%02d", rel, guarded, True, np)
        assert not offered.exists(), (
            "the cutter filed %s over a file recorded as its own original" % offered.name)


def test_every_version_picked_tree_whose_newest_is_ready_made_says_so():
    """AND THE WORD IS ACTUALLY ON THE FILES THAT NEED IT, which the guard above cannot say.

    That one proves the cutter obeys `archive: "self"`. This one proves the seven trees the
    board actually picks by version are wearing it -- the three controls and the four tithe
    resources -- because a rule nothing invokes protects nothing.

    READ AS "IS THE NEWEST A CUT?", not as a list of names. A tree whose newest version is a
    knockout output is safe without the word, because the byte comparison catches it; a tree
    whose newest version has no painted field AND is not that cut is the unsafe shape, and that
    is what is asked. So a fourth resource or a fourth control inherits the check.

    AND A THIRD SAFE SHAPE, which the first icon kept as a master rather than drawn into the tree
    brought with it: a cut whose original lives in masters/, outside the versions. The danger
    being guarded is `--write` filing a cut of a drawing ABOVE the newest and the board going
    back to it, and that needs a drawing IN the tree to cut from. A tree holding no drawn version
    at all has nothing for it to file -- but only if the cut really is of a kept master, so the
    record has to name one and the named file has to be there. Without that pair this branch
    would be "trust any flat emblem", which is the hole the whole guard exists to close.

    Falsify: file a flat emblem as the newest version of one of these trees with neither the word
    nor a master; name a master that is not on disk; drop the no-drawn-version condition so a
    tree WITH a drawing to be re-cut from slips through on a master record.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_knockout4", ROOT / "tools" / "duty_art" / "knockout_icons.py")
    knock = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = knock
    spec.loader.exec_module(knock)

    files = json.loads(
        (ROOT / "ui" / "board_v2" / "attribution.json").read_text(encoding="utf-8"))["files"]
    checked = 0
    for found, rel_fmt in ((knock.all_controls(), "controls/icons/%s"),
                           (knock.all_resources(), "tokens/resources/icons/%s")):
        assert found, "a tree the board picks by version has gone missing from the cutter"
        for key, versions in sorted(found.items()):
            newest = versions[-1][1]
            if knock.field_fraction(newest) >= knock.HAS_A_FIELD:
                continue                       # still a drawing; it is the source, not at risk
            entry = files.get(rel_fmt % newest.name, {})
            if entry.get("archive") == "self":
                checked += 1
                continue
            drawn = [f for v, f in versions if knock.field_fraction(f) >= knock.HAS_A_FIELD]
            # NOTHING IN THE TREE TO RE-CUT FROM, and a master outside it that this is the cut
            # of. Both halves are load-bearing: no drawn version means --write has nothing to
            # file above this, and the master record is what makes "this is a cut, not a stray
            # flat emblem" a checkable claim rather than an assumption.
            kept = entry.get("master")
            if not drawn and kept and (newest.parent / "masters" / kept).is_file():
                checked += 1
                continue
            # The remaining safe case: it IS the cut of the drawing below it, byte for byte.
            assert drawn, (
                "%s has no drawn version at all, and its newest is neither recorded "
                "`archive: \"self\"` nor a cut of a master kept in masters/ -- so nothing says "
                "where it came from" % key)
            blob = knock.encoded(knock.knockout(drawn[-1], knock.LO, knock.HI))
            assert newest.read_bytes() == blob, (
                "%s is the newest of a version-picked tree, has no field to cut, and is not the "
                "cut of %s -- so the next --write will file a cut of that drawing above it and "
                "the board will go back to it. It needs `archive: \"self\"`."
                % (newest.name, drawn[-1].name))
    assert checked >= 7, (
        "only %d version-picked trees are recorded as their own originals or as the cut of a "
        "kept master; the three controls and the four resources were expected" % checked)


def test_every_building_in_the_catalogue_is_engraved_once_and_losslessly(gen):
    """ONE CUT PER BUILDING, AND THE WHOLE CATALOGUE RATHER THAN THE DEAL.

    The board draws whichever twelve a recording dealt and which twelve that is changes with the
    scenario, so the bundle is the catalogue: a recording that deals a building nobody has drawn
    yet gets a site with no picture rather than a missing site. Which means the thing to count is
    the catalogue, and the thing to refuse is a second cut of the same building -- two files for
    one site is a picture that changes when somebody renames a version.

    LOSSLESS, AND THAT IS NOT A PREFERENCE. The whole drawing is in the alpha channel: the site
    paints it as a CSS mask and fills it with the owner's colour, so what a lossy pass frays is
    every edge the colour is painted through. One file per building serves every state for the
    same reason -- market amber, four owners' hues, slate before it arrives and red when it is
    donated are one cut and six fills, not six cuts.

    Falsify: drop a building's cut; file two for one building; save one lossy; bundle at a size
    chosen here rather than at the size it was filed.
    """
    # THE CATALOGUE FROM THE CONFIG AND NOT FROM THE ENGINE. This lane runs without the engine
    # on purpose -- it is the board's own tests -- and configs/buildings.json is where the
    # catalogue is written down, which is the same file the engine loads it from.
    cat = json.loads((ROOT / "configs" / "buildings.json").read_text(encoding="utf-8"))
    want = {str(e["id"]) for e in cat["catalogue"]}
    assert len(want) == 24, "the catalogue is %d buildings, not 24" % len(want)

    folder = ROOT / "ui" / "board_v2" / "buildings" / "engravings"
    assert folder.is_dir(), "there is no engravings folder, so every site draws an empty box"
    by_id: dict = {}
    for f in sorted(folder.iterdir()):
        if not f.is_file() or not f.name.startswith("building_"):
            continue
        key = f.name[len("building_"):f.name.index("_engraving_v")]
        by_id.setdefault(key, []).append(f.name)

    missing = sorted(want - set(by_id))
    assert not missing, (
        "%d of the catalogue have no engraving, so their sites draw a name over nothing: %s"
        % (len(missing), missing))
    stray = sorted(set(by_id) - want)
    assert not stray, (
        "%s are engraved and are not buildings in the catalogue, so a site is being drawn for "
        "something the game does not deal" % stray)
    twice = {k: v for k, v in by_id.items() if len(v) > 1}
    assert not twice, (
        "a building has more than one cut on disk, so which one a site draws depends on how the "
        "versions sort: %s" % twice)

    # AND THE BUNDLE CARRIES ALL OF THEM, by the key the stylesheet asks for.
    out, notes = gen.bundled_engravings()
    assert set(out) == {"engraving:%s" % k for k in want}, (
        "the bundle is %s against a catalogue of %d; notes: %s"
        % (sorted(out), len(want), notes))

    # LOSSLESS, ASKED OF THE BYTES THAT REACH THE PAGE and not of the call that made them. A
    # `lossless` flag that stopped being passed would leave this assertion reading the argument
    # it no longer has.
    from PIL import Image
    import io as _io
    worst = []
    for key, url in sorted(out.items()):
        head, b64 = str(url).split(",", 1)
        assert "image/webp" in head, "%s is inlined as %r" % (key, head[:40])
        raw = base64.b64decode(b64)
        im = Image.open(_io.BytesIO(raw))
        assert im.mode in ("RGBA", "LA"), (
            "%s carries no alpha channel, and the alpha IS the drawing: %s" % (key, im.mode))
        # THE CUT IS INLINED AT THE SIZE IT WAS FILED. Resizing here is the one place the
        # drawing could be distorted, because a site's box and the cut's own 3:2 differ.
        on_disk = Image.open(folder / ("building_%s_engraving_v01.webp"
                                       % key.split(":", 1)[1]))
        if im.size != on_disk.size:
            worst.append((key, im.size, on_disk.size))
    assert not worst, (
        "the bundle resized cuts that should have been inlined as filed: %s" % worst)


def test_the_record_gates_the_art(gen, tmp_path, monkeypatch):
    """A picture with no attribution entry is left out and NAMED, never guessed into place.

    That is the rule this tree runs on -- it does not ship a picture nobody can say where it
    came from -- and it is also what lets the twelve empty slots be filled without this tool.
    Falsified by falling back to the filename when the record is missing.
    """
    art = tmp_path / "duty_actions" / "clerical" / "gain_piety"
    art.mkdir(parents=True)
    from PIL import Image
    Image.new("RGB", (40, 20), (9, 9, 9)).save(art / "clerical_gain_piety_left_v09.png")
    monkeypatch.setattr(gen, "ART_DIR", tmp_path / "duty_actions")
    monkeypatch.setattr(gen, "ATTRIB_FILE", tmp_path / "attribution.json")
    images, by_duty, notes = gen.bundled_art()
    assert by_duty == {}, "an unrecorded picture was placed anyway"
    assert any("no slot recorded" in n for n in notes), notes


# =================================================================================================
# HOVER
#
# This one is a scar. Hover was an enter/leave pair on each element and it had a hole on exactly
# one path -- tile, then its seal, then back to the same tile -- which left the board with nothing
# hovered while the pointer was still sitting on the tile. mouseenter and mouseleave deliberately
# do not fire between a parent and its own child, so going into the seal never left the tile, and
# coming back out of it fired the seal's leave with no matching enter behind it.
#
# The fix was not to patch that path. It was to stop keeping hover state in a history of arrivals
# and departures, because the same hole exists in every other nesting -- a caption inside a card,
# anything ever put inside a tile. mouseover bubbles and fires on every crossing, so the state is
# recomputed from where the pointer is.

def test_no_duty_calls_both_of_its_actions_the_same_thing(gen):
    """Two actions with one name is a hole, not a style, and it cost real time.

    Construct's pair were both called "Construct" for as long as nothing had to tell them apart.
    Then two icons arrived named for them and the wording could not say which was which: the slot
    had to be worked out from attribution.json's `slotFolders` instead, and a wrong guess there
    would have put the mason's building on the road action with nothing to notice it. The board
    draws these names side by side on the two action cards, so a duty with one name twice is also
    a board that cannot be read.

    Falsified by giving any duty's two actions the same name again.
    """
    text = gen.duty_text()
    same = []
    for slug, said in sorted(text.items()):
        names = [said[s]["name"] for s in ("actionA", "actionB")
                 if said.get(s) and said[s].get("name")]
        if len(names) == 2 and names[0].strip().lower() == names[1].strip().lower():
            same.append("%s calls both of its actions %r" % (slug, names[0]))
    assert not same, "\n".join(same)


def test_the_map_covers_every_action_the_wording_says_exists(gen):
    """attribution.json's `slotFolders` and duty_text.json have to agree about the board.

    They did not: the tree carried taxation/action_b and allocation/special_activity, left over
    from before the wording existed, so three duties had more folders than actions. Falsified by
    adding an action to duty_text.json without giving it a folder, or the other way round.
    """
    import json as _json
    doc = _json.loads(gen.ATTRIB_FILE.read_text(encoding="utf-8"))
    folders = doc.get("slotFolders")
    assert folders, "attribution.json has no slotFolders"
    text = gen.duty_text()
    for slug, _name, _deg in _load("geometry").DUTIES:
        want = [s for s in ("actionA", "actionB") if text[slug].get(s) is not None]
        assert sorted(folders.get(slug, {})) == sorted(want), (
            "%s has folders for %s and wording for %s"
            % (slug, sorted(folders.get(slug, {})), sorted(want)))
        for slot, name in folders[slug].items():
            assert (gen.ART_DIR / slug / name).is_dir(), (
                "%s %s is mapped to %s/%s, which does not exist" % (slug, slot, slug, name))


def test_the_map_is_what_answers_a_slot_that_has_no_picture_yet(gen):
    """Twelve of the fourteen slots are empty, so the map is the only thing that can answer.

    Falsified by deleting an entry: the save then refuses rather than guessing, which the next
    test covers.
    """
    assert gen.slot_folder("produce", "actionA") == "gain_wheat"
    assert gen.slot_folder("give_alms", "actionB") == "donate_building"
    # and where a picture HAS landed, the file's own record agrees with the map
    assert gen.slot_folder("clerical", "actionA") == "gain_piety"
    assert gen.slot_folder("ordination", "actionB") == "send_on_mission"


def test_a_slot_with_no_record_is_asked_which_folder_rather_than_guessed(gen, tmp_path,
                                                                        monkeypatch):
    """This tree already has a folder for every slot, and the names are not derivable.

    Clerical's actionA is `gain_piety` and its actionB `gain_coins`; Produce's actionA is
    `gain_wheat` and its actionB `gain_stone`. Neither alphabetical nor the action's own name
    gives that, so a guess puts a second folder beside the empty one the tree already made.
    Falsified by inventing a name from the action's title, which is what this did first.
    """
    art = tmp_path / "duty_actions" / "produce"
    (art / "gain_wheat").mkdir(parents=True)
    (art / "gain_stone").mkdir()
    (art / "masters").mkdir()
    monkeypatch.setattr(gen, "ART_DIR", tmp_path / "duty_actions")
    monkeypatch.setattr(gen, "ATTRIB_FILE", tmp_path / "attribution.json")
    assert gen.empty_folders("produce") == ["gain_stone", "gain_wheat"]
    img = {"kind": "art", "duty": "produce", "slot": "actionA", "filename": "w.png",
           "bytes": "data:image/png;base64,aGk="}
    with pytest.raises(ValueError) as e:
        gen.save({"images": [img]})
    assert "gain_wheat" in str(e.value) and "gain_stone" in str(e.value), str(e.value)
    gen.save({"images": [dict(img, folder="gain_wheat")]})
    assert (art / "gain_wheat" / "produce_gain_wheat_left_v01.png").is_file()
    assert not (art / "produce_wheat").exists(), "a folder was invented anyway"


# =================================================================================================
# THE SEALS IN THE TILE
#
# Two marks do not fit side by side in a tile 154 wide, so they stack: centred, each one inset
# from whatever is above it, and the ribbon's height is what buys the room. It was a diagonal,
# which took its separation from the tile's WIDTH and so could not go past 78 -- at 100 the pair
# overlapped by 47.5px and no ribbon height could have helped. Every one of these numbers derives
# from the others, and a mark nudged by hand would break the derivation silently: the picture
# would still draw, just in the wrong place, on eight tiles at once.

def test_two_seals_do_not_fit_in_a_row_which_is_why_they_are_a_column(geo):
    """The reason for the column, asserted rather than left in a comment.

    It was a diagonal, which bought its separation out of the tile's WIDTH and so had a ceiling
    the ribbon could not raise: at SEAL 100 the pair overlapped by 47.5px. A column buys it out of
    the ribbon's HEIGHT, which is a number that can be moved.

    THE ORIGINAL FALSIFICATION HAS NOW FIRED, AND THE REASON HAS MOVED RATHER THAN GONE. This read
    "falsified by shrinking SEAL until a row fits across the tile -- at which point this test says
    so and the marks should go back in a row, because stacking would then be costing ribbon height
    for nothing". The mark is 50 now: 2 x 50 + 16 is 116 against 140 of room, so a row DOES fit,
    and the test said so.

    What it was guarding was the COST, not the arrangement: a column was worth having only while
    the ribbon's height was being spent to get it. It is not being spent. RIBBON_H is held at 186
    -- a deliberate choice, so the tiles did not change height when the marks shrank -- and a
    stacked pair needs only SNUG_RIBBON_H. The column is drawn in height the tile already has.
    So stacking now costs nothing and the original argument has no force either way.

    FALSIFIED NOW BY TAKING THAT SPARE AWAY: shrink RIBBON_H to what a stacked pair actually needs
    and the column starts costing height again, with a row sitting there that fits. Then this test
    fails and the question is live once more. Whether a row LOOKS better in a tile this tall is a
    judgement and is not asserted here -- nothing in the drawings can settle it.
    """
    fits = 2 * geo.SEAL + geo.GAP <= geo.TILE_INNER_W - 2 * geo.SEAL_INSET
    assert not fits or geo.RIBBON_H > geo.SNUG_RIBBON_H, (
        "a row of two marks fits across the tile (%d of %d) AND the ribbon is down to the %d a "
        "column needs, so the column is now buying its height out of the tile for nothing"
        % (2 * geo.SEAL + geo.GAP, geo.TILE_INNER_W - 2 * geo.SEAL_INSET, geo.SNUG_RIBBON_H))
    a, b = geo.seal_slots(2)
    assert b["x"] == a["x"], "the two marks are not in one column"
    assert b["y"] == a["y"] + geo.SEAL + geo.SEAL_INSET, (
        "the second mark is not one inset below the first")


def test_a_seal_stays_inside_the_tile_drawn_round_it(geo):
    """Falsified by raising SEAL or shrinking the tile: check() names which seal left the box.

    IT USED TO SAY "AND CLEAR OF THE DUTY NAME", and the name is what has gone. The tile had a
    line of type across the top and a mark had to start below where it ended; the tile is the
    pair and the air round it now, so the only thing a mark has to be clear of is the box's own
    edge -- which is TILE_PAD away by construction and asserted anyway, because construction is
    two expressions agreeing and not one fact.
    """
    assert geo.check() == [], "\n".join(geo.check())
    for n in (1, 2):
        for s in geo.seal_slots(n):
            assert s["y"] >= geo.SEAL_INSET
            assert 0 <= s["x"] and s["x"] + s["size"] <= geo.TILE_INNER_W
            assert s["y"] + s["size"] <= geo.TILE_INNER_H


def test_a_one_action_duty_gets_one_centred_seal_and_not_an_empty_slot(geo):
    """Taxation and Allocation have one action each and duty_text.json is what says so.

    A second slot left empty beside the first is a hole nobody can fill. Falsified by returning
    two positions for n == 1.
    """
    one = geo.seal_slots(1)
    assert len(one) == 1
    left = one[0]["x"]
    right = geo.TILE_INNER_W - left - geo.SEAL
    assert abs(left - right) <= 1, (
        "the single seal leaves %d one side and %d the other" % (left, right))


def test_the_top_seal_clears_the_name_as_far_as_the_lower_one_clears_the_edge(geo):
    """The pair sat high and lopsided: flush under the line of type, with a margin below it.

    Falsified by starting the top seal at TILE_NAME_BOTTOM again, which is where it began.
    MEASURED INSIDE THE BORDER, because that is where a child of the tile is placed -- the tile
    is a border-box and TILE_W and RIBBON_H are its outer size.

    EQUAL AIR, NOT ONE INSET. It WAS one inset top and bottom, and that was the same claim while
    the tile was exactly as tall as the pair asked for: nothing was left over, so centring the
    pair and hanging it from the name put it in the same place. The tile keeps its height now and
    the mark is 50, so there are 56 spare -- and the two rules have come apart. Hanging gives all
    56 to the bottom; this asserts the half-and-half. What it must never be is NO air, which is
    where it began.
    """
    a, b = geo.seal_slots(2)
    above = a["y"]
    below = geo.TILE_INNER_H - (b["y"] + geo.SEAL)
    assert above == below, "%d above the top seal and %d below the lower one" % (above, below)
    assert above >= geo.SEAL_INSET, (
        "%d above the top seal, which is tighter than the tile's own inset of %d"
        % (above, geo.SEAL_INSET))
    # AND IT IS THE ROOM THAT SAYS HOW MUCH, not a number typed here. Asked of the tile the same
    # way seal_slots() asks it, so a change to the tile's height or the mark's size moves both.
    room = geo.TILE_INNER_H
    assert above == (room - (2 * geo.SEAL + geo.SEAL_INSET)) // 2, (
        "the pair is not centred in the %d of room the tile gives it" % room)
    # ACROSS, THEY ARE CENTRED, NOT INSET. On the diagonal one mark was pushed to each side and the
    # side margin WAS the inset; in a column both sit in the middle of the tile and what is left at
    # the sides is whatever the tile is wider than the mark. Equal is the claim, not equal to six.
    left = a["x"]
    right = geo.TILE_INNER_W - (b["x"] + geo.SEAL)
    assert left == right, "%d one side and %d the other" % (left, right)
    assert left == (geo.TILE_INNER_W - geo.SEAL) // 2, "the marks are not centred in the tile"


# =================================================================================================
# ONE SOLID FRACTION, AND WHY IT IS A TEST RATHER THAN A README
#
# Three sets of discs have now arrived at three different sizes inside their own squares: the
# coins at 0.906, 0.847 and 0.802, the grey resource seals at 0.919, 0.915 and 0.875, the red
# action seals at 0.939 and 0.959. Each set was corrected by hand and each correction was written
# down in prose, and prose is not what the next set will be measured against. A seal and a coin
# are meant to be interchangeable in one slot at one size; nothing in the drawings enforces that.

def gen_suffixes():
    """The extensions this tree's images may carry, from the one place that says so."""
    return _load("board_assets").image_suffixes()


def _solid_fraction(path):
    from PIL import Image
    import numpy as np
    a = np.array(Image.open(path).convert("RGBA"))[:, :, 3]
    rows = np.where(a.max(axis=1) > 8)[0]
    cols = np.where(a.max(axis=0) > 8)[0]
    if not len(rows) or not len(cols):
        return 0.0
    w, _h = Image.open(path).size
    return max(rows[-1] - rows[0] + 1, cols[-1] - cols[0] + 1) / w


def _marks():
    """Every seal and token the board can draw, split into the two kinds it now has.

    A DISC brings its own ground and fills 0.906 of its square. A PLATE is an emblem drawn on
    transparency, which brings no ground and is trimmed to fill its square outright.

    WHICH A FILE IS COMES FROM THE RECORD, read through the generator's own `ground_of`, so the
    split here and the ground the board draws can never disagree about one picture. It is not
    read off the pixels, and the two tests below are why it must not be: they measure the
    silhouette, and a split that measured the silhouette too would be agreeing with itself.
    """
    gen = _load("board_assets")
    board = ROOT / "ui" / "board_v2"
    rec = json.loads((board / "attribution.json").read_text(encoding="utf-8")).get("files", {})
    want = set(gen_suffixes())
    # EVERY MARK FOLDER, ASKED FOR BY NAME. This used to glob `duty_actions/*/seals/*`, and the
    # day the two cut-outs moved into `icons/` it quietly matched nothing -- so the plate test
    # below found no plates and skipped, passing a run in which nothing was measured. A test that
    # can go quiet when the tree moves underneath it is worse than no test.
    folders = gen.mark_folders()
    files = sorted(p for p in board.glob("tokens/resources/*") if p.suffix.lower() in want)
    for sub_dir in folders:
        files += sorted(p for p in board.glob("duty_actions/*/%s/*" % sub_dir)
                        if p.parent.name == sub_dir and p.suffix.lower() in want)
    files.sort()
    discs, plates = [], []
    for p in files:
        rel = p.relative_to(board).as_posix()
        side = plates if gen.ground_of(rel, rec.get(rel, {})) == "board" else discs
        side.append(p)
    return discs, plates


def test_every_disc_the_board_draws_fills_the_same_fraction_of_its_square(geo):
    """Falsified by dropping in a new seal or coin straight from the generator.

    MASTERS ARE EXCLUDED ON PURPOSE. They are the untouched originals, kept so each correction
    stays reversible, so a master that measured 0.906 would mean the correction was never made.

    PLATES ARE EXCLUDED TOO, and that exclusion is the newer thing. 0.906 is a fact about a wax
    disc: it leaves a margin so a round drawing does not touch the edges of a square slot. An
    emblem on transparency has no disc and no margin to leave -- it is trimmed to its own mark and
    fills the square, and holding it to 0.906 would be holding it to somebody else's shape. The
    test below keeps it honest instead.
    """
    pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    discs, _plates = _marks()
    if not discs:
        pytest.skip("this tree has no discs in it")
    board = ROOT / "ui" / "board_v2"
    bad = []
    for p in discs:
        f = _solid_fraction(p)
        if abs(f - geo.SOLID_FRACTION) > geo.SOLID_TOLERANCE:
            bad.append("%s is %.3f of its square and the board's discs are %.3f"
                       % (p.relative_to(board).as_posix(), f, geo.SOLID_FRACTION))
    assert not bad, "\n".join(bad)


def test_no_mark_on_a_tile_is_given_a_ground(gen):
    """The rule this replaces, and why it went.

    A mark recorded `ground: board` is a cut-out: it carries no ground of its own, so the board
    used to paint one behind it -- and that is why the old guard here required such a mark to fill
    at least 0.98 of its square. A plate behind a trimmed drawing shows as a dark rectangle with
    the emblem floating inside it, which is worse than no plate at all.

    THE PLATE IS NOT PAINTED ANY MORE. The marks are cut-outs on a tile that is glass over a
    landscape, and a ground behind one would be the only square left on it. So the requirement
    that a cut-out fill its square goes too -- it existed only to make the plate safe -- and in
    its place this asserts the thing that now has to stay true: nothing paints a ground.

    THE RECORD STILL SAYS WHICH IS WHICH, and that is deliberate. `ground` is a fact about the
    artwork, not about today's styling; the rule is kept and emptied so there is one place to put
    a ground back if a mark ever needs one.

    Falsified by giving .seal.plate a colour again.
    """
    page = TMPL.read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", " ", page, flags=re.S)
    m = re.search(r"\.seal\.plate\{([^}]*)\}", css)
    assert m, ".seal.plate is gone entirely -- the record's `ground` now reaches nothing"
    body = m.group(1).replace(" ", "")
    assert "background:none" in body or "background:transparent" in body, (
        "a mark is being given a ground again: %s" % m.group(1).strip())
    assert "var(--plate)" not in body, (
        "the plate colour is back behind the marks: %s" % m.group(1).strip())
    # AND THE RECORDS STILL CARRY THE WORD, so the distinction survives the styling change.
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json").read_text(encoding="utf-8"))
    grounds = {e.get("ground") for k, e in rec["files"].items() if "/cutouts/" in k}
    assert grounds == {"board"}, (
        "the cut-outs no longer record what ground they need: %s" % sorted(grounds))


def test_the_mark_the_board_draws_is_the_one_the_record_points_at(gen):
    """Falsified by sorting filenames, or by comparing versions across folders.

    TWO RULES, NOT ONE, and getting that wrong has now cost two builds. Inside one folder a name
    sorts the way a version does, so `sorted(...)[-1]` was right for as long as every mark lived
    in `seals`; `..._icon_v04` sorts before `..._seal_v03` on the letter i, so that broke first.
    The fix -- highest version anywhere -- then broke the other way, because a version counts up
    inside one lineage and means nothing across two: a new icon at v01 lost to a wax disc at v02
    on eleven slots at once. What decides is the ORDER of markFolders, last wins; the version only
    settles ties inside one folder.
    """
    rec = json.loads(gen.ATTRIB_FILE.read_text(encoding="utf-8"))["files"]
    order = {name: i for i, name in enumerate(gen.mark_folders())}
    best = {}
    for path, e in rec.items():
        if not path.startswith("duty_actions/"):
            continue
        rel = path[len("duty_actions/"):]
        parts = rel.split("/")
        if len(parts) < 3 or parts[1] not in order or "masters" in parts:
            continue
        side = gen.slot_of(rel, e)
        if side not in ("left", "right"):
            continue
        key = (parts[0], {"left": "actionA", "right": "actionB"}[side])
        rank = (order[parts[1]], gen.version_of(pathlib.Path(parts[-1])))
        if key not in best or rank > best[key][0]:
            best[key] = (rank, parts[-1])

    _images, by_duty, _notes = gen.bundled_seals()
    drawn = {(slug, slot): w[1] for slug, slots in by_duty.items() for slot, w in slots.items()}
    assert drawn, "the board bundled no marks at all"
    wrong = ["%s %s: the board draws %s and the record points at %s"
             % (d, s, drawn[(d, s)], best[(d, s)][1])
             for (d, s) in drawn if (d, s) in best and drawn[(d, s)] != best[(d, s)][1]]
    assert not wrong, "\n".join(wrong)


def test_a_newer_kind_of_mark_beats_an_older_one_whatever_the_numbers_say(gen, tmp_path,
                                                                          monkeypatch):
    """A version counts up inside one lineage and means nothing across two.

    This is the bug that shipped for one build. The rule was "highest version wins", which is
    right inside `seals` and nonsense between `seals` and `icons`: a brand new icon arrives at
    v01 and loses to a wax disc on its second generation. Eleven slots went on drawing seals with
    their icons filed right beside them, and the board looked entirely normal.

    Falsified by comparing versions across folders again, or by reversing the precedence. The
    order in attribution.json's `markFolders` is what decides, last wins, and the version only
    settles ties inside one folder.
    """
    art = tmp_path / "duty_actions"
    for duty in ("clerical", "produce"):
        (art / duty / "seals").mkdir(parents=True)
        (art / duty / "icons").mkdir(parents=True)
    # An old seal on its SECOND version against a new icon on its FIRST.
    (art / "clerical" / "seals" / "clerical_actionA_seal_v02.png").write_bytes(b"x")
    (art / "clerical" / "icons" / "clerical_actionA_icon_v01.png").write_bytes(b"x")
    # And a slot with no icon at all, which must stay on its seal.
    (art / "produce" / "seals" / "produce_actionA_seal_v03.png").write_bytes(b"x")
    attrib = tmp_path / "attribution.json"
    attrib.write_text(json.dumps({
        "markFolders": ["seals", "icons"],
        "nonSlotFolders": ["masters", "seals", "icons"],
        "imageSuffixes": [".png", ".webp"],
        "files": {
            "duty_actions/clerical/seals/clerical_actionA_seal_v02.png": {"slot": "left"},
            "duty_actions/clerical/icons/clerical_actionA_icon_v01.png": {"slot": "left",
                                                                         "ground": "board"},
            "duty_actions/produce/seals/produce_actionA_seal_v03.png": {"slot": "left"},
        }}), encoding="utf-8")
    monkeypatch.setattr(gen, "ART_DIR", art)
    monkeypatch.setattr(gen, "ATTRIB_FILE", attrib)
    monkeypatch.setattr(gen, "_inline", lambda *a, **k: "data:,")

    _images, by_duty, _notes = gen.bundled_seals()
    assert by_duty["clerical"]["actionA"][1] == "clerical_actionA_icon_v01.png", \
        "the board drew %s" % by_duty["clerical"]["actionA"][1]
    assert by_duty["clerical"]["actionA"][2] == "board", "and it drew it with no ground"
    assert by_duty["produce"]["actionA"][1] == "produce_actionA_seal_v03.png", \
        "a slot with no icon must keep its seal"
    # A save for that slot follows the same precedence, so it lands beside the mark in play.
    assert gen.mark_subdir("clerical", "actionA") == "icons"
    assert gen.mark_subdir("produce", "actionA") == "seals"


def test_a_slot_that_has_an_icon_is_drawn_with_the_icon(gen):
    """What the precedence is FOR, asserted as the outcome rather than as the mechanism.

    The test above derives its expectation from markFolders, so it moves whenever that list
    moves -- reverse the list and it still passes while the board quietly goes back to wax. This
    one says the thing the list exists to achieve, with the ladder written out HERE rather than
    read off the list: where a slot has more than one kind filed, this is the one the board draws.

    THE LADDER MOVED ONE RUNG, ON PURPOSE, WHICH IS WHAT THIS TEST IS FOR. It used to end at the
    icon; it then ended at the cutout -- the same emblem with its painted black field taken off,
    so it sits on whatever is behind it instead of carrying a square of its own. Fourteen fields
    were fourteen different shapes, which read as fourteen accidents rather than one set.

    IT MOVED AGAIN ON 2026-11-28 AND NOW ENDS AT THE MARK. A cutout is a SCRIPT'S best guess at
    where a drawing stops: knockout_icons.py ramps a dark field out by luminance, which works and
    leaves the ink carrying whatever the drawing happened to have at that edge. The marks did not
    go through it -- they were drawn flat cream on transparency and filed unaltered -- so the
    emblem is the artist's edge rather than a threshold's. That is a better picture for the same
    slot, which is the only reason a rung is ever added.

    So when the direction changes again, THIS is the line you edit, deliberately, rather than
    finding out on the board that a folder sorted later than you expected.
    """
    rec = json.loads(gen.ATTRIB_FILE.read_text(encoding="utf-8"))["files"]
    kinds = {}
    for path, e in rec.items():
        if not path.startswith("duty_actions/"):
            continue
        parts = path[len("duty_actions/"):].split("/")
        if len(parts) < 3 or "masters" in parts:
            continue
        if gen.slot_of(path[len("duty_actions/"):], e) not in ("left", "right"):
            continue
        side = gen.slot_of(path[len("duty_actions/"):], e)
        kinds.setdefault((parts[0], {"left": "actionA", "right": "actionB"}[side]),
                         set()).add(parts[1])

    # THE LADDER, BEST LAST, AND THE INFIX THE FILENAME CARRIES FOR EACH RUNG. Written here and
    # nowhere else in this test, so changing the direction is one line.
    LADDER = (("seals", "_seal_"), ("icons", "_icon_"), ("cutouts", "_cutout_"),
              ("marks", "_mark_"))

    _images, by_duty, _notes = gen.bundled_seals()
    wrong = []
    tested = 0
    for (duty, slot), have in sorted(kinds.items()):
        rungs = [r for r in LADDER if r[0] in have]
        if len(rungs) < 2:
            continue                      # nothing filed to choose between, so nothing to claim
        tested += 1
        folder, infix = rungs[-1]
        drawn = by_duty.get(duty, {}).get(slot)
        if not drawn or infix not in drawn[1]:
            wrong.append("%s %s has a %s filed and the board draws %s"
                         % (duty, slot, folder.rstrip("s"), drawn[1] if drawn else "nothing"))
    assert tested, "no slot has two kinds filed, so this is not yet testing anything"
    assert not wrong, "\n".join(wrong)


def test_a_ground_the_record_does_not_know_stops_the_build(gen):
    """A mistyped ground is the one failure that would not announce itself.

    `own` and `board` are the two answers. Anything else -- `Board`, `none`, `transparent` --
    would quietly fall back to `own` under a plain `.get`, and the only symptom would be an
    emblem floating on the tile with nothing behind it, which is a thing you have to notice by
    eye. Falsified by giving `ground_of` a default instead of a refusal.
    """
    assert gen.ground_of("a file", {}) == "own", "an unrecorded mark carries its own ground"
    assert gen.ground_of("a file", {"ground": "board"}) == "board"
    with pytest.raises(SystemExit) as e:
        gen.ground_of("duty_actions/x/seals/y.png", {"ground": "Board"})
    assert "duty_actions/x/seals/y.png" in str(e.value), "the refusal does not name the file"


def test_the_record_gates_the_seal_the_same_way_it_gates_the_art(gen, tmp_path, monkeypatch):
    """Falsified by walking the seals folder and trusting the filename."""
    from PIL import Image
    d = tmp_path / "duty_actions" / "clerical" / gen.MARK_SUBDIR
    d.mkdir(parents=True)
    Image.new("RGBA", (40, 40), (9, 9, 9, 255)).save(d / "clerical_actionA_seal_v01.png")
    monkeypatch.setattr(gen, "ART_DIR", tmp_path / "duty_actions")
    monkeypatch.setattr(gen, "ATTRIB_FILE", tmp_path / "attribution.json")
    images, by_duty, notes = gen.bundled_seals()
    assert by_duty == {}, "an unrecorded seal was drawn anyway"
    assert any("no slot recorded" in n for n in notes), notes


def test_a_seal_is_never_mistaken_for_the_card_art(gen, tmp_path, monkeypatch):
    """The seals live under the duty's own folder, which bundled_art walks recursively.

    Without the skip, a seal recorded as `left` would be inlined as the left CARD -- a 78px wax
    seal stretched across 590 x 295. Falsified by removing the mark-folder skip in bundled_art.
    """
    from PIL import Image
    duty = tmp_path / "duty_actions" / "clerical"
    (duty / gen.MARK_SUBDIR).mkdir(parents=True)
    Image.new("RGBA", (40, 40), (9, 9, 9, 255)).save(
        duty / gen.MARK_SUBDIR / "clerical_actionA_seal_v01.png")
    attrib = tmp_path / "attribution.json"
    attrib.write_text(json.dumps({"files": {
        "duty_actions/clerical/%s/clerical_actionA_seal_v01.png" % gen.MARK_SUBDIR:
            {"slot": "left"}}}), encoding="utf-8")
    monkeypatch.setattr(gen, "ART_DIR", tmp_path / "duty_actions")
    monkeypatch.setattr(gen, "ATTRIB_FILE", attrib)
    _images, by_duty, _notes = gen.bundled_art()
    assert by_duty == {}, "a seal was built in as card art"
    _si, seal_by_duty, _sn = gen.bundled_seals()
    assert seal_by_duty["clerical"]["actionA"][0] == "seal:clerical:actionA"


def test_a_tile_that_drifts_off_the_status_line_is_refused(monkeypatch):
    """The one margin you can see up here, driven directly because nothing else can drive it.

    The picture reaches the top of the canvas, so there is no black edge above the ribbon any
    more and no panel edge below it: the gap between the status line and the tops of the eight
    tiles is the only distance on this part of the board the eye has anything to measure against.

    AND IT IS TRUE BY CONSTRUCTION, WHICH IS WHY THIS EXISTS. TILE_Y is RIBBON_Y and RIBBON_Y is
    the status bar's foot plus GAP, so the complaint cannot fire for any value the module
    produces -- the same dead-looking branch as the tile's two centrings, and dead for the same
    good reason. It stops being dead the moment somebody hangs the tiles at a number of their
    own, which is exactly what they did hang at until this turn.
    """
    g = _load("geometry")
    assert g.check() == [], "the default board is not sound, so this test proves nothing"
    monkeypatch.setattr(g, "TILE_Y", g.RIBBON_Y + 39)
    bad = g.check()
    assert any("under the status line" in line for line in bad), (
        "the tiles hang 39 below where the gap puts them and check() did not say so: %s" % bad)


def test_a_backdrop_that_does_not_reach_both_its_ends_is_refused(monkeypatch):
    """check()'s two complaints about the picture, driven directly because nothing else can.

    BOTH BRANCHES ARE UNREACHABLE THROUGH THE MODULE'S OWN NUMBERS. BACKDROP's y is the literal 0
    and its height is the distance from there to the foot of the road, so the rect is right by
    construction and disabling either condition changes no result anywhere -- which a mutation
    run duly found, twice. That is the same shape as the tile's two centrings: a guard looks like
    dead code exactly when the thing it guards is derived, and it stops being dead the moment
    somebody types a number over the derivation.

    AND THEY ARE TWO COMPLAINTS BECAUSE THEY CATCH TWO FAULTS. A picture that starts late leaves
    the status line back on black -- the thing extending it was for -- and one that ends early
    leaves a seam under the last tile. Either alone would be satisfied by the other's failure.
    """
    g = _load("geometry")
    assert g.check() == [], "the default board is not sound, so this test proves nothing"

    # STARTING AT THE TILES AGAIN, which is where it used to start and is the regression.
    monkeypatch.setitem(g.BACKDROP, "y", g.RIBBON_Y)
    monkeypatch.setitem(g.BACKDROP, "height", g.BACKDROP["height"] - g.RIBBON_Y)
    bad = g.check()
    assert any("the canvas top" in line for line in bad), (
        "the picture starts below the top of the canvas and check() did not say so: %s" % bad)
    monkeypatch.undo()

    # AND TOO SHORT TO COVER WHAT STANDS ON IT. Reaching y 0 is not the same claim: a picture
    # that starts at the top and stops above the ribbon satisfies the first half of the line
    # above and leaves the eight tiles standing on black.
    g = _load("geometry")
    monkeypatch.setitem(g.BACKDROP, "height", g.RIBBON_Y + g.RIBBON_H - 1)
    bad = g.check()
    assert any("the ribbon it stands behind" in line for line in bad), (
        "the picture stops short of the ribbon's foot and check() did not say so: %s" % bad)


def test_the_status_type_fits_its_box_and_moves_nothing_when_it_grows(monkeypatch):
    """Two halves of one arrangement: the type is free to change, and it is not free to overflow.

    THE BOX AND THE TYPE ARE BOTH DECLARED, with no arithmetic between them, which is deliberate
    and is why this test exists. STATUS["height"] is what the whole board hangs off -- RIBBON_Y
    is its foot plus a GAP -- so deriving the box from the font would let a type tweak quietly
    relay the ribbon, the picture, the cards and the wheel. Keeping them separate means a bigger
    font costs nothing downstream, and the price of that is that nothing stops it being clipped
    except a guard.

    AND THE CLIPPING IS SILENT, which is what makes it worth a test rather than a comment.
    #status is a single nowrap line with overflow:hidden, so an oversized font does not wrap,
    push or throw -- the descenders are shaved and the board renders as though nothing is wrong.

    WEIGHT IS NOT PART OF IT. A line box comes from the family's ascent and descent, which bold
    does not change, so the guard has one number and not one per weight.

    Falsified by raising the font past its box, by shrinking the box under its font, or by
    deriving one from the other so that changing the type moves the board.
    """
    g = _load("geometry")
    assert g.check() == [], "the default board is not sound, so this test proves nothing"
    assert g.STATUS_LINE <= g.STATUS["height"]

    # THE SIZE MOVES NOTHING, AND THIS IS READ OFF THE SOURCE RATHER THAN DRIVEN.
    #
    # THE OBVIOUS VERSION OF THIS TEST CANNOT FAIL, which a mutation run proved: snapshot every
    # number, set g.STATUS_SIZE = 22 on an imported module, and compare. The module is a flat
    # script -- STATUS["height"] was computed the moment it was imported -- so assigning the
    # font afterwards re-evaluates nothing and the snapshot always matches. Deriving the box
    # from the type passed that test untouched.
    #
    # SO THE QUESTION IS ASKED OF THE SYNTAX: does the expression that sets the box's height
    # mention the type at all? That is the whole of "the box is declared", and it is the only
    # form of the question a linear module can actually answer.
    src = (ROOT / "ui/board_v2/action_board/geometry.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    typenames = {"STATUS_SIZE", "STATUS_LH", "STATUS_LINE"}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == "STATUS" for t in node.targets):
            continue
        used = {n.id for n in ast.walk(node.value) if isinstance(n, ast.Name)}
        assert not (used & typenames), (
            "the status BOX is computed from %s, so changing the font now moves RIBBON_Y and "
            "everything under it -- the box is meant to be declared"
            % sorted(used & typenames))
        break
    else:
        raise AssertionError("no assignment to STATUS found, so this checked nothing")

    # THE FONT OUTGROWING THE BOX IS REFUSED. 25 is the first size that does not fit: 25 * 1.19
    # rounds up to 30 in a box of 29, and 24 fits with nothing to spare.
    g3 = _load("geometry")
    monkeypatch.setattr(g3, "STATUS_SIZE", 25)
    monkeypatch.setattr(g3, "STATUS_LINE", math.ceil(25 * g3.STATUS_LH))
    bad = g3.check()
    assert any("the type is clipped" in line for line in bad), (
        "a 25px status line in a 29px box was accepted: %s" % bad)

    # AND THE BOX SHRINKING UNDER THE FONT IS THE SAME FAULT FROM THE OTHER END, which a guard
    # written as "the font is at most N" would miss entirely.
    g4 = _load("geometry")
    monkeypatch.setattr(g4, "STATUS", dict(g4.STATUS, height=g4.STATUS_LINE - 1))
    assert any("the type is clipped" in line for line in g4.check()), (
        "the box was shrunk under its own type and check() did not say so: %s" % g4.check())


def test_the_status_line_has_one_owner_for_its_size_and_one_for_its_weight():
    """The size is geometry's because it has a constraint; the weight is the stylesheet's.

    THE SPLIT IS THE POINT. A size in the CSS would be a second answer to a number check() holds
    against the box, and the two would part company the first time one was edited. A weight in
    geometry.py would be a style fact in a file about space, with nothing to constrain it.

    Falsified by hard-coding a font-size on #status, or by the page ceasing to read the size out
    of the manifest.
    """
    page = TMPL.read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", " ", page, flags=re.S)
    rule = decls_for(page, "#status")

    assert re.search(r"font-weight:\s*(bold|[5-9]00)", rule), (
        "the status line states no weight of its own: %s" % rule.strip())
    assert not re.search(r"font-size:\s*\d", rule), (
        "the status line hard-codes a font-size, which geometry already owns and check() holds "
        "against the box: %s" % rule.strip())

    # AND THE PAGE TAKES THE SIZE FROM THE MANIFEST, which is the other end of the same fact.
    draw = page.split("function drawStatus(")[1].split("\n}")[0]
    assert "s.size" in draw, "drawStatus() no longer reads the size out of geometry: %s" % draw
    geo = _load("geometry")
    assert geo.as_dict()["status"]["size"] == geo.STATUS_SIZE
    assert css.count("font-family:Georgia") >= 1

    # AND THE LINE HEIGHT IS SET RATHER THAN INHERITED, which is not tidiness -- it is the
    # difference between check() measuring the box against a number the browser uses and against
    # a number nobody uses.
    #
    # THE BUG IT CLOSES, because it is not obvious from the code: body carries `font:13px/1.4`,
    # and a UNITLESS line-height inherits as the RATIO. So #status laid out at 1.4 x its own
    # size -- 25.2px at 18 -- while geometry asserted 22. Both numbers were defensible and only
    # one was real. Caught by measuring the built page, not by reading either file.
    assert "lineHeight" in draw, (
        "drawStatus() does not set a line height, so the box inherits body's 1.4 ratio and lays "
        "out taller than the line check() holds against STATUS['height']: %s" % draw)
    assert "s.line" in draw, (
        "the line height is set from something other than geometry's own STATUS_LINE: %s" % draw)
    assert geo.as_dict()["status"]["line"] == geo.STATUS_LINE
    assert not re.search(r"line-height", decls_for(page, "#status")), (
        "#status states a line-height in CSS as well, which is the second owner this just "
        "removed")


def test_every_cue_the_page_plays_has_a_sound_and_a_level():
    """A cue with no gain is silent; a cue with no file is silent. Both read as a broken board.

    THE PAGE NAMES CUES, NOT FILES -- it asks for `select` and `confirm`, and the generator
    decides which clip answers. That indirection is worth having and it is exactly what lets a cue
    go missing quietly: adding `sfx("warning")` somewhere compiles, builds, ships and does nothing
    at all. So the call sites are read back out of the template and checked.

    THE FILE HALF USED TO ASSUME THE ANSWER. It resolved `sfx/<cue>.ogg` -- true only while the
    cues happened to be two files at the root named after themselves, which is the one thing the
    indirection exists to stop anyone relying on. It walks CUE_SET now, so moving the board to
    another set is a one-line change here and not a rewrite.

    Falsified by playing a cue that SFX_GAIN does not price, or by naming a set whose clips are
    not on disk.
    """
    page = TMPL.read_text(encoding="utf-8")
    code = re.sub(r"(?m)^\s*//.*$", "", page)
    cues = set(re.findall(r'\bsfx\("([a-z_]+)"\)', code))
    assert cues, "nothing plays a sound at all"
    priced = re.search(r"var SFX_GAIN = \{([^}]*)\}", code).group(1)
    gains = dict(re.findall(r"(\w+):\s*([0-9.]+)", priced))
    missing = sorted(c for c in cues if c not in gains)
    assert not missing, (
        "these cues are played but have no gain, so they play at nothing: %s" % missing)
    # AND EVERY GAIN IS A LEVEL, not a multiplier. Above 1 the clip clips, and these were cut at
    # their natural peak precisely so the numbers here mean what they say.
    for c, g in gains.items():
        assert 0 < float(g) <= 1, "%s plays at %s, which is not a level" % (c, g)

    # THE CLIP BEHIND EACH CUE HAS TO EXIST, and the generator is asked rather than imitated.
    # THE SLOTS ARE THE BOARD'S, AND THIS BOARD HAS THREE. The cue list belongs to whichever
    # build ships the page: v1 named two and v2 adds `place`, the sound of an acolyte landing.
    # Read from the build that makes the page this guard just read, which is the only pairing
    # that means anything now there is one board.
    gen = _load("board_assets")
    board = _load("generate_action_board_v2")
    assert set(gains) == set(board.CUE_SLOTS), (
        "the page prices %s and the build bundles %s, so one of them is silent or unpriced"
        % (sorted(gains), sorted(board.CUE_SLOTS)))
    bundled, _notes = gen.bundled_sfx(board.CUE_SLOTS)
    for slot in board.CUE_SLOTS:
        f = gen.cue_file(slot)
        # OR A CLIP THE BUILD NAMES, WHICH TAKES PRECEDENCE OVER THE SET. The three resource cues
        # are chosen files out of the tree rather than takes in CUE_SET, so cue_file has nothing
        # to find and that is the arrangement rather than a gap. Asked in the same order
        # bundled_sfx asks, so this guard cannot pass a board that resolves the slot differently
        # from the build that ships it.
        if slot in gen.CUE_FILES:
            f = gen.SFX_DIR / gen.CUE_FILES[slot]
        # OR A CLIP ON LOAN, WHICH IS A STATE THE BUILD ALREADY NAMES. `place` has no take in
        # set3 yet and plays another cue's file until it does; the build says so out loud in its
        # notes. What must never happen is a cue that resolves to nothing, which is the line
        # below: silence with no clip and no loan behind it.
        if f is None and slot in gen.CUE_BORROWS:
            f = gen.SFX_DIR / gen.CUE_BORROWS[slot]
        assert f is not None and f.is_file(), (
            "the board plays %s from set %r and there is no %s_%s_sfx_vNN.ogg under sfx/general/ "
            "and no loan recorded for it" % (slot, gen.CUE_SET, gen.CUE_SET, slot))
        # A CUE IS A LIST OF VOICES, and a cue with one clip is a list of one rather than a
        # second shape. The page would otherwise have to ask which it had been handed.
        voices = bundled.get(slot)
        assert isinstance(voices, list) and voices, (
            "%s resolves to %s and the page did not get it" % (slot, f.name))
        for v in voices:
            assert v["src"].startswith("data:audio/ogg;base64,"), (
                "%s carries a voice that is not an inlined clip: %r" % (slot, v["src"][:40]))
            assert 0 < v["trim"] <= 1, (
                "%s carries a voice at %s, which is a push rather than a hold-back" % (slot, v))

    # AND THE VERSION IS RESOLVED, NOT FROZEN. Naming a file here is the fault the bench already
    # hit: file a v02 and the board goes on playing v01 with nothing saying so.
    assert not re.search(r'"(?:set\d+_)?[a-z_]+_sfx_v\d+\.ogg"',
                         (TOOL / "board_assets.py").read_text(encoding="utf-8")), (
        "a cue filename with a version in it is written into the generator, which freezes that "
        "slot at whatever take existed the day it was typed")


def test_a_cue_may_have_several_voices_and_a_version_is_not_one_of_them():
    """Two axes in one filename, and mixing them up breaks the other.

    `vNN` MEANS "A BETTER TAKE OF THIS" and the highest wins, which is the resolution the bench
    and the board have always shared: a v02 that nobody plays is the fault that rule exists to
    end. A VOICE means "another clip that is also this cue", and they all play. So filing three
    placements as v01, v02, v03 would have left two of them silent, which is why they are a
    separate part of the name and resolved separately -- the highest version OF EACH VOICE.

    AND A CUE WITH ONE CLIP IS A LIST OF ONE. Not a special case, not a second shape: an unvoiced
    file is a voice whose name is empty, so select and confirm travel the same road as place.

    Falsify: resolve voices by version; drop the version resolution inside a voice; return a bare
    path for a single-clip cue.
    """
    gen = _load("board_assets")
    voices = gen.cue_voices("place")
    assert len(voices) > 1, (
        "the placement cue is back to one clip, so an acolyte lands the same way every time")
    names = [p.name for p in voices]
    assert names == sorted(names), "the voices do not come back in a settled order: %s" % names
    for p in voices:
        assert p.is_file() and p.suffix == ".ogg", p

    # AND EACH NAME CARRIES BOTH AXES, which is what a reader has to be able to see at a glance.
    for p in voices:
        rest = p.stem[len(gen.CUE_SET) + len("_place"):]
        assert re.match(r"^_[a-z]_sfx_v\d+$", rest), (
            "%s does not name a voice and a version separately" % p.name)

    # A SINGLE-CLIP CUE IS A LIST OF ONE, and the first of a list is what cue_file answers with.
    one = gen.cue_voices("select")
    assert len(one) == 1, "select has grown voices without anything saying so: %s" % one
    assert gen.cue_file("select") == one[0]
    assert gen.cue_file("place") == voices[0]

    # AND A CUE WITH NO CLIP AT ALL IS AN EMPTY LIST AND NOT A CRASH.
    assert gen.cue_voices("no_such_cue_exists") == []


def test_the_voices_of_one_cue_are_held_back_to_match_each_other():
    """Three takes of ONE gesture must not differ in loudness. Two different cues may.

    THAT IS THE WHOLE DISTINCTION. The set keeps the levels it was recorded at on purpose: how
    loud a select is against a confirm is information, and normalising threw it away the first
    time anyone tried. Voices are the opposite case -- the same event, so a difference between
    them is not information but a fault, and these three fell 7.4 dB apart.

    HELD BACK, NEVER PUSHED. The reference is the voice that asks for the most lift, which is the
    quietest, so every trim is at or below unity and no voice can be added to a cue in a way that
    makes it clip. A cue is therefore as loud as its quietest voice, which is the price.

    AND THE LEVEL IS READ, NOT RE-MEASURED. `gainDb` is already in each record, written by
    sfx_levels.py and re-derived by test_every_sound_carries_a_measured_playback_trim, so this
    asks the record rather than opening a decoder the Mac does not have.

    Falsify: reference the loudest voice; push a voice above unity; trim a cue by something other
    than its own siblings; silently invent a level for an unmeasured clip.
    """
    gen = _load("board_assets")
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json")
                     .read_text(encoding="utf-8"))["files"]
    voices = gen.cue_voices("place")
    trims, notes = gen.voice_trims(voices)
    assert not notes, "the voices are not all measured, so they play untrimmed: %s" % notes
    assert len(trims) == len(voices)
    assert max(trims) == 1.0, (
        "no voice plays at full, so the cue is quieter than any clip in it: %s" % trims)
    assert all(0 < t <= 1 for t in trims), "a voice is pushed rather than held back: %s" % trims

    # THE ONE AT FULL IS THE QUIETEST, which is the voice asking for the most lift.
    levels = [rec["sfx/general/" + p.name]["gainDb"] for p in voices]
    assert trims[levels.index(max(levels))] == 1.0, (
        "the voice at full is not the quietest one, so the others are being pushed up to it")

    # AND THE HELD-BACK ONES LAND WHERE THE RECORD SAYS. A voice 5.7 dB louder than the
    # reference plays at 10 ** (-5.7 / 20); asked of the arithmetic, not of a typed number.
    for p, t, lvl in zip(voices, trims, levels):
        want = round(10 ** ((lvl - max(levels)) / 20), 4)
        assert t == want, "%s plays at %s and its record asks for %s" % (p.name, t, want)

    # A LONE VOICE IS NEVER TRIMMED, whatever its own level is: there is nothing to match.
    alone, said = gen.voice_trims(gen.cue_voices("select"))
    assert alone == [1.0] and not said, (
        "a cue with one clip is being trimmed against itself: %s %s" % (alone, said))

    # AND AN UNMEASURED CLIP IS SAID OUT LOUD RATHER THAN GUESSED AT.
    missing, said = gen.voice_trims([gen.SFX_DIR / "general" / "no_such_clip_sfx_v01.ogg"])
    assert missing == [1.0] and said, "an unmeasured voice is given a level out of nowhere"


def test_a_sound_in_the_tree_says_where_it_came_from():
    """The same rule the pictures live under, applied to the one asset class that escaped it.

    THE GAP THIS WAS WRITTEN FOR IS NOW CLOSED, and the note is kept because the closing is the
    interesting part. attribution.json's walk reads assetDirs and a suffix set, and for as long
    as the board had sound it listed neither sfx/ nor .ogg -- so tile.ogg and confirm.ogg sat
    unrecorded for months, not by decision but because the guard could not see them. Both halves
    are fixed: assetDirs names sfx/, ASSET_SUFFIXES names the audio extensions, and every clip
    now carries a full record like every picture.

    SO WHY KEEP THIS ONE. Because the record and the README answer different questions. The
    record says what licence a file carries and what its sha256 is; the README says what the clip
    IS, how it was cut, and which of those decisions were got wrong first -- the normalising, the
    3 dB-hot mono sum, the pointless fade-in. A reader reaching for a sound wants the second.
    Falsified by dropping a clip into sfx/ and saying nothing about it.
    """
    sfx = ROOT / "ui" / "board_v2" / "sfx"
    if not sfx.is_dir():
        pytest.skip("no sfx/ in this tree")
    readme = (sfx / "README.md")
    assert readme.is_file(), "there are sounds in the tree and no record of where they came from"
    said = readme.read_text(encoding="utf-8")
    # NOT _to_delete/ OR ANYTHING UNDER IT. A folder of things on their way out is not an asset.
    clips = [p for p in sorted(sfx.rglob("*.ogg")) if "_to_delete" not in p.parts]
    assert clips, "sfx/ holds no sounds"
    for p in clips:
        assert p.name in said, (
            "%s is in the tree and is not named in sfx/README.md, so nothing says what it is or "
            "what licence it carries" % p.name)
    assert "CC0" in said or "licence" in said.lower() or "license" in said.lower(), (
        "sfx/README.md records no licence for any of it")


def test_every_sound_keeps_the_verbatim_name_it_was_downloaded_as():
    """The handle on re-fetching a sound, now that nothing in the tree holds the sound itself.

    THIS GUARD IS THE PRICE OF DELETING sfx/masters/. While the masters were committed, the
    question "what was this cut from" had a physical answer sitting next to the cut. They were
    removed on the grounds that an audio master is a third-party DOWNLOAD rather than model
    output, and a download can be fetched again -- which is true exactly as long as the name you
    would type into the search box is written down somewhere.

    IT WAS NOT, AND THE PROSE HAD ALREADY DRIFTED. `source` is free text and three of the six had
    quietly stopped being the filename: both Pixabay entries had lost the `freesound_community-`
    prefix that actually finds them, and the two Sonniss entries had been reflowed from
    `METLMvmt_  Tinkering Antique Lock_344 Audio_Antique Small Metals.wav` into prose of the form
    "..., 344 Audio - Antique Small Metals pack", which is lossy -- "344 Audio - Antiques - Books"
    gives a reader no way to tell where the creator's name ends and the pack's begins, and the
    pack FOLDER turns out to be called "Antique Books" while the file says "Antiques - Books".

    SO THE FIX IS A FIELD, NOT BETTER PROSE. `source` goes on saying where a thing came from in
    words; `originalFilename` holds the exact string and is not allowed to paraphrase. A
    paraphrase is what the last one was, and it read as a filename right up until someone tried
    to use it as one.

    Falsified by adding a clip whose record names no original, or by "tidying" one of these into
    a description.
    """
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json")
                     .read_text(encoding="utf-8"))["files"]
    sfx = {k: v for k, v in rec.items() if k.startswith("sfx/")}
    assert sfx, "no sound is on the provenance record at all"

    AUDIO = (".wav", ".mp3", ".ogg", ".flac", ".aif", ".aiff", ".m4a")
    missing, unnamed = [], []
    for key, entry in sorted(sfx.items()):
        name = entry.get("originalFilename")
        if not name:
            missing.append(key)
        elif not name.lower().endswith(AUDIO):
            unnamed.append("%s -> %r" % (key, name))

    assert not missing, (
        "%d sound record(s) do not say what file they were downloaded as: %s.\n"
        "sfx/masters/ was deleted on the understanding that every source can be fetched again. "
        "That only holds while the name is written down, so give each one an `originalFilename` "
        "with the exact filename, extension included, and an `originalPath` saying which bundle "
        "or site it sits in." % (len(missing), ", ".join(missing)))

    assert not unnamed, (
        "%d `originalFilename` value(s) are not filenames -- they have no audio extension, which "
        "is what a description looks like: %s.\n"
        "This field is the literal name as downloaded. Put the prose in `source`."
        % (len(unnamed), "; ".join(unnamed)))


def test_a_sound_slot_draws_the_highest_version_and_a_hardcoded_one_is_refused(tmp_path):
    """Filing a v02 has to be the switch, the way it already is for a control.

    THE BENCH DID NOT DO THIS AND NOBODY KNEW. It resolved every slot by writing the literal
    `_sfx_v01.ogg`, in three places. Everywhere else in the tree a new cut is `_v02` rather than
    a rewrite of `_v01` -- a file whose sha256 is recorded cannot be replaced in place without
    the record describing bytes that are gone -- and `bundled_controls()` takes the highest vNN
    for that reason. Sound was the exception, so the first time a second take was filed the page
    went on drawing the first one and showed no sign of it. There is no error to see: a
    hardcoded v01 that exists resolves perfectly well.

    BOTH HALVES ARE CHECKED, because either alone is passable and wrong. The function must pick
    the highest version off a real directory, AND the module must not contain the literal that
    was the bug -- a caller that goes back to spelling `_sfx_v01.ogg` would make the function
    correct and unused.

    Falsified by resolving a slot to a fixed version, or by comparing versions as strings, where
    v10 sorts below v9.
    """
    gen = ROOT / "ui" / "board_v2" / "sfx_lab" / "generate_sound_bench.py"
    if not gen.is_file():
        pytest.skip("no sound bench in this tree")
    spec = importlib.util.spec_from_file_location("_sfxgen", gen)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # v9 IS UNPADDED ON PURPOSE AND IS THE WHOLE POINT OF THIS FIXTURE. The tree writes v01, v02,
    # and across two zero-padded digits a string comparison gives the right answer by accident:
    # "10" > "02" is lexically true because '1' > '0'. So a set of v01/v02/v10 does NOT catch a
    # string comparison, which an earlier version of this test asserted that it did. Widths have
    # to differ for the bug to show -- "9" > "10" lexically, 9 < 10 numerically.
    for name in ("alpha_sfx_v01.ogg", "alpha_sfx_v02.ogg", "alpha_sfx_v9.ogg",
                 "alpha_sfx_v10.ogg", "beta_sfx_v03.ogg", "alpha_sfx_vXX.ogg", "alpha.ogg"):
        (tmp_path / name).write_bytes(b"")

    got = mod.newest_version(tmp_path, "alpha")
    assert got is not None and got.name == "alpha_sfx_v10.ogg", (
        "the slot resolved to %r; v10 is the highest version present and is what should be "
        "drawn. Comparing the version as a STRING is the likely cause: '9' > '10' lexically, so "
        "a ninth take would outrank a tenth." % (got.name if got else None))
    assert mod.newest_version(tmp_path, "beta").name == "beta_sfx_v03.ogg"
    assert mod.newest_version(tmp_path, "gamma") is None, (
        "a slot with no clip at all must resolve to None, not to a guess")

    src = gen.read_text(encoding="utf-8")
    body = re.sub(r'""".*?"""', "", src, flags=re.S)
    body = re.sub(r"#.*", "", body)
    stuck = re.findall(r'["\'][^"\']*_sfx_v0*1\.ogg[^"\']*["\']', body)
    assert not stuck, (
        "the module still spells a fixed version somewhere outside a docstring: %s.\n"
        "That is the bug this test exists for -- it resolves fine, draws the wrong take, and "
        "says nothing. Resolve slots through newest_version()." % stuck)


def test_nothing_without_a_licence_reaches_the_board(gen):
    """`provenance-pending` is a promise to come back, and this is what stops it being a hole.

    A FILE WITH NO LICENCE ON RECORD CAN STILL BE USEFUL -- the Taxation stems arrived as work
    in progress, with the project owner saying plainly that the provenance would follow -- and
    the alternative to letting them in was either keeping them out of the tree, where they
    cannot be heard, or writing a plausible licence, which is the one thing this whole file
    exists to prevent. So they carry `provenance-pending`, which attribution.json's licence
    table states is not a licence.

    THE WORD "PENDING" IS DOING REAL WORK AND THIS TEST IS WHY. A placeholder nobody checks is
    just a wrong value with a nicer name: it ships, and six months later the record still says
    pending and the board still plays the file. Two things are asserted. Nothing carrying the
    key may be inlined by the board, which is where a sound becomes something shipped rather
    than something auditioned. And the pending set is PRINTED on every run even when the test
    passes, so it stays in front of whoever reads the output.

    THE KEY IS ALLOWED TO OUTLIVE ITS RECORDS and the definition checks are conditional for
    that reason. The first three to use it -- Taxation's stems -- were resolved to CC0 within
    hours of being filed, which is the placeholder working rather than the concept being
    unnecessary: it made the gap visible instead of fillable with a plausible value, and more
    stems are expected before their provenance is. A test that demanded the key exist would
    stop anyone retiring it; one that demanded it not exist would stop anyone keeping it ready.

    AND IT ASKS EVERY BUNDLER, WHICH IT DID NOT. This said "nothing carrying the key may be
    inlined by the board" and then hashed the output of `bundled_sfx()` alone, so it was a
    sounds-only gate wearing a whole-tree sentence. The twenty-four building engravings arrived
    under the key on 2026-12-07 and would have shipped straight through it; they are
    `openai-generated` now, which is why closing the hole costs nothing today and is exactly why
    it is worth closing today rather than the next time something is pending.

    THE BUNDLERS ARE FOUND RATHER THAN LISTED. A list is a thing to forget: `bundled_engravings`
    would have had to be added to it by whoever wrote it, which is the same person who did not
    add it to the three-line check above. Every `bundled_*` on the module is called and every
    data URL in what comes back is hashed, so a bundler added tomorrow is covered the day it
    exists.

    Falsified by bundling a pending file, by narrowing this back to one bundler, or by inventing
    a licence to make it go away.
    """
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json")
                     .read_text(encoding="utf-8"))
    pending = sorted(k for k, v in rec["files"].items()
                     if v.get("licence") == "provenance-pending")
    if pending:
        assert "provenance-pending" in rec["licences"], (
            "records use `provenance-pending` but the licence table does not define it, so "
            "nothing says what the key means")
        said = rec["licences"]["provenance-pending"].get("name", "")
        assert "NOT A LICENCE" in said, (
            "the `provenance-pending` entry must say it is not a licence; it currently reads %r"
            % said[:80])

    # BY CONTENT, NOT BY NAME. The first version of this grepped the generator's source for
    # each pending filename, and a mutation walked straight through it: `bundled_sfx()` builds
    # its paths as "%s.ogg" % cue, so the string `tile.ogg` never appears and a pending file
    # bundled that way would have passed. What matters is whether the BYTES reach the page, so
    # that is what is compared -- immune to how the filename is spelt or assembled.
    bundlers = sorted(n for n in dir(gen)
                      if n.startswith("bundled_") and callable(getattr(gen, n)))
    assert len(bundlers) >= 5, (
        "only %s look like bundlers, so this is checking a fraction of what reaches the page"
        % bundlers)

    inlined = set()
    tally: dict = {}

    def harvest(value, into):
        """Every data URL anywhere in what a bundler hands back, however it is nested."""
        if isinstance(value, str):
            if not value.startswith("data:"):
                return
            into.append(value)
            try:
                inlined.add(hashlib.sha256(
                    base64.b64decode(value.split(",", 1)[-1])).hexdigest())
            except Exception:                                      # pragma: no cover
                pass
        elif isinstance(value, dict):
            for v in value.values():
                harvest(v, into)
        elif isinstance(value, (list, tuple, set)):
            for v in value:
                harvest(v, into)

    for name in bundlers:
        found: list = []
        harvest(getattr(gen, name)(), found)
        tally[name] = len(found)

    # A COUNT IS NOT PROOF, SO THIS NAMES A FILE. `bundled_beds` inlines nothing -- the ambient
    # beds are read over http -- so "every bundler contributes" is not the claim either. What
    # says the walk reaches images is that an image's own bytes are in the set: narrow this back
    # to sounds and the hash below goes missing.
    cut = (ROOT / "ui" / "board_v2" / "buildings" / "engravings"
           / "building_mill_engraving_v01.webp")
    assert cut.is_file(), "the file this check is anchored on is not there any more"
    assert hashlib.sha256(cut.read_bytes()).hexdigest() in inlined, (
        "an engraving's bytes reach the page and this check cannot see them, so it is a "
        "sounds-only gate again; harvested %s" % tally)
    assert sum(1 for n in tally.values() if n) >= 4, (
        "only %s of the bundlers yielded anything, so most of what ships is unchecked" % tally)
    tree = ROOT / "ui" / "board_v2"
    leaked = [k for k in pending
              if (tree / k).is_file()
              and hashlib.sha256((tree / k).read_bytes()).hexdigest() in inlined]
    assert not leaked, (
        "%d file(s) with no licence on record are inlined into the board: %s.\n"
        "A pending record may be auditioned on the bench and may not ship."
        % (len(leaked), ", ".join(leaked)))

    for key in pending:
        entry = rec["files"][key]
        for field in ("creator", "originalPath"):
            assert entry.get(field), "%s is pending but its %s is missing entirely; say \"not " \
                                     "yet supplied\" rather than leaving the field out" % (key, field)
    if pending:
        print("\n%d sound(s) still carry no licence and must be resolved before release:\n  %s"
              % (len(pending), "\n  ".join(pending)))


def test_no_sound_claims_a_licence_its_own_source_contradicts():
    """A licence is a claim about what may ship, so the entry must not argue with itself.

    WRITTEN BECAUSE ONE DID, FOR WEEKS. Ordain's record named creator "344 Audio" under the
    Sonniss bundle licence while its own `source` field described "a generated scissor sound" --
    and the generated reading was the true one. The file is scissor_1.mp3, which sits loose in
    the downloads folder outside any pack, and carries none of the
    CATEGORY_Description_Creator_Pack naming every real Sonniss source here has. It is ElevenLabs
    output, whose commercial use is tier-dependent, so the wrong licence was not a filing error:
    it asserted a royalty-free grant over a file that did not have one.

    WHAT THIS CAN AND CANNOT CHECK. It cannot know where a file really came from. It can refuse
    the specific shape that hid this one -- a record whose licence says bundle and whose source
    says generated, or the reverse -- which is the contradiction that was sitting in plain sight
    and that nobody read as a contradiction.

    IT NOW READS THE WHOLE RECORD, NOT TWO FIELDS OF IT. The first version scanned `source` and
    `originalFilename`, which is where Ordain's contradiction happened to sit. `modifications`
    is where a cut is actually described and was never read, so a clip could have said it was
    generated there, under a royalty-free licence, and passed.

    AND IT HAS ONE EXEMPTION, WHICH IS THE INTERESTING PART. The Allocation bed was assembled by
    a script ChatGPT wrote, from two CC0 recordings; no audio in it is model output. Under the
    old rule the only way to file it cleanly was to not mention that, which is exactly backwards
    for a provenance file -- and attribution.json's own licence table already provides for it,
    saying a `design` note records how decisions were reached and is not a rights claim. So
    `design` is exempt. To stop the exemption being a place to put things, a bought-licence
    record that names an assistant in `design` must also assert `generatedContent: "none"`. The
    claim then exists as a field rather than as a sentence, and it is wrong in a way somebody
    can catch by listening.

    Falsified by filing a clip under one origin and describing it as another, by moving a
    generation note from `source` into `modifications`, or by naming an assistant in `design`
    without the assertion.
    """
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json")
                     .read_text(encoding="utf-8"))["files"]
    GENERATED = re.compile(r"\bgenerat(ed|ive)\b|\bai[- ]generated\b|elevenlabs|chatgpt|openai",
                           re.I)
    BOUGHT = ("sonniss-gameaudiogdc", "pixabay", "cc0")

    def prose(entry, skip=("licence", "design")):
        """Every string in the record except the licence key itself and `design`.

        The first version read `source` and `originalFilename` only, which was the pair the
        Ordain mix-up sat in. Two fields is too few: `modifications` is where a cut is actually
        described, and a record could say "generated" there under a royalty-free licence and
        pass. `licence` is skipped because "elevenlabs-generated" is the field's own value and
        matching it would make every such record argue with itself.
        """
        out = []
        for field, value in entry.items():
            if field in skip:
                continue
            if isinstance(value, str):
                out.append(value)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        out.extend(v for v in item.values() if isinstance(v, str))
                    elif isinstance(item, str):
                        out.append(item)
        return " ".join(out)

    clashes = []
    for key, entry in sorted(rec.items()):
        if not key.startswith("sfx/"):
            continue
        licence = entry.get("licence", "")
        said = prose(entry)
        if licence in BOUGHT and GENERATED.search(said):
            clashes.append("%s: licence %r but its own prose calls it generated -- %r"
                           % (key, licence, GENERATED.search(said).group(0)))
        if "generated" in licence and not GENERATED.search(said):
            clashes.append("%s: licence %r but nothing in its prose says it was generated"
                           % (key, licence))
        # `design` IS EXEMPT, AND THE EXEMPTION IS NOT FREE. attribution.json's own licence
        # table says a `design` note records "how the decisions were reached, not a rights
        # claim", so naming an assistant there has to stay possible -- the Allocation bed was
        # assembled by a script ChatGPT wrote, out of two CC0 recordings, and hiding that to
        # satisfy a regex would be the opposite of what this file is for. But an exempt field
        # is a hole unless something is said out loud, so a bought-licence record that names an
        # assistant in `design` must also assert `generatedContent: "none"`, which is a claim a
        # reader can check against the audio rather than a sentence they have to parse.
        if licence in BOUGHT and GENERATED.search(str(entry.get("design", ""))):
            if entry.get("generatedContent") != "none":
                clashes.append(
                    "%s: licence %r and `design` names an assistant, so the record must assert "
                    "generatedContent 'none' -- it says %r"
                    % (key, licence, entry.get("generatedContent")))

    assert not clashes, (
        "%d sound record(s) name a licence their own source contradicts:\n  %s"
        % (len(clashes), "\n  ".join(clashes)))


def test_no_sound_record_credits_two_creators_at_once():
    """`creator` names who made the file. One file has one, so a field naming two is wrong twice.

    WRITTEN BECAUSE THREE RECORDS CARRIED "344 Audio / InMotionAudio" FOR MONTHS. They are three
    different masters by two different people -- the Velcro rip is InMotionAudio's, the lock and
    the books are 344 Audio's -- and the slashed string was a leftover from a pass that described
    all three together in one sitting. It is not an ambiguity that was honestly recorded: each
    record's own `originalPath` names the pack folder, and the pack folder names the creator, so
    the right answer was sitting in the next field the whole time.

    THE DAMAGE IS THE SAME SHAPE AS ORDAIN'S, which is why this is worth a guard rather than a
    quiet fix. Ordain sat under the wrong creator because nobody re-read a field that looked
    plausible. A slashed pair looks even more plausible -- it reads as careful hedging -- while
    being strictly less true than either name alone. Hedging belongs in `source`, where Chapel's
    genuinely disputed credit is written out in prose; it does not belong in the field other
    things key off.

    WHAT THIS CANNOT CHECK is whether a single name is the RIGHT one. It refuses the shape that
    cannot be right under any reading, which is two names in a field defined to hold one.

    THE SEPARATOR SET IS WIDER THAN IT LOOKS AND WAS WIDENED BY A MUTATION. The first version
    required whitespace on both sides, which caught "A / B" and "A and B" and let "A, B" straight
    through -- a comma is written tight against the name before it. Six mutations were refused and
    the seventh passed, which is the only reason the gap was found rather than shipped.

    Falsified by putting "A / B", "A and B" or "A, B" back in any creator field.
    """
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json")
                     .read_text(encoding="utf-8"))["files"]
    doubled = ["%s: creator %r" % (k, v.get("creator", ""))
               for k, v in sorted(rec.items())
               if k.startswith("sfx/") and re.search(r"(\s+(/|&|\+|\band\b)|,)\s+",
                                                    str(v.get("creator", "")))]
    assert not doubled, (
        "%d sound record(s) name more than one creator; one file has one creator, and "
        "originalPath's pack folder says which:\n  %s" % (len(doubled), "\n  ".join(doubled)))


def test_a_sonniss_record_agrees_with_its_own_path_about_which_bundle_it_came_from():
    """Two fields state the bundle. They are written by hand, months apart, so they can disagree.

    `originalPath` carries it as a directory -- `Sonniss.com-GDC2023-GameAudioBundle3of14/...` --
    and `licenceNote` carries it as prose, "GameAudioGDC 2023 bundle, archive 3 of 14". The path
    is the fact, copied from disk; the note is a sentence somebody typed. When a batch of clips
    is filed in one sitting the note gets pasted from the previous record, which is exactly how a
    wrong year or a wrong archive number arrives.

    IT IS A LIVE RISK AND NOT A HYPOTHETICAL. The bundles differ in size -- 2026 ships five
    archives, 2024 nine, 2023 fourteen -- so "archive 3 of 14" pasted onto a 2026 clip names an
    archive that does not exist, and the licence grant is per bundle. The README already records
    one stale year that reached this tree by the same route.

    THE FIVE OLDEST SONNISS NOTES OMITTED THE ARCHIVE ENTIRELY, saying only "GameAudioGDC 2026
    bundle", which is why this asserts on the year unconditionally and on the archive only where
    the note offers one. They were normalised when this test was written; the clause stays
    conditional so that the test is about agreement rather than about phrasing.

    A MIRROR PATH MAY STATE A RANGE RATHER THAN A YEAR, which is the third branch below. One
    mirror files the 2021, 2022 and 2023 bundles under a single folder called "Sonniss.com - GDC
    2021-2023 - Game Audio Bundle", so the path constrains the year to three candidates and
    cannot pick one. The year for the clip that arrived that way came from the bundle's own
    tracklist, which ships inside the archives and is headed with the year; the test checks that
    the note's year falls inside the path's span, so a pasted 2016 still fails while a path that
    genuinely cannot say more than "one of these three" is not forced to lie. The alternative --
    writing the other mirror's spelling, which the second branch already accepts -- would have
    passed this test by recording a download that did not happen.

    Falsified by editing either field's year, or an archive number the note states.
    """
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json")
                     .read_text(encoding="utf-8"))["files"]
    bad = []
    for key, entry in sorted(rec.items()):
        if not key.startswith("sfx/") or entry.get("licence") != "sonniss-gameaudiogdc":
            continue
        raw = str(entry.get("originalPath", ""))
        path = re.search(r"GDC(\d{4})-GameAudioBundle(\d+)of(\d+)", raw)
        if not path:
            # AN INDIVIDUAL FILE OFF A MIRROR IS NOT AN ARCHIVE, and refusing it would force an
            # archive number nobody could check. Both ambient beds came from the your.org
            # mirror's `individual/` tree, which is flattened by publisher: the file genuinely
            # never travelled in one of the numbered parts, and writing "archive 3 of 14" on it
            # would be inventing a history to satisfy a regex. The year is still a fact and is
            # still checked; only the archive clause is allowed to be absent.
            loose = re.search(r"sonniss(\d{4})/", raw)
            if loose:
                note = str(entry.get("licenceNote", ""))
                year = re.search(r"GameAudioGDC (\d{4})", note)
                if not year:
                    bad.append("%s: licenceNote states no bundle year" % key)
                elif year.group(1) != loose.group(1):
                    bad.append("%s: path says GDC %s, licenceNote says %s"
                               % (key, loose.group(1), year.group(1)))
                elif re.search(r"archive \d+ of \d+", note):
                    bad.append("%s: came from the mirror as an individual file, so its "
                               "licenceNote must not claim an archive number" % key)
                continue
            # A SECOND MIRROR FILES THREE BUNDLES UNDER ONE FOLDER, so its path states a RANGE
            # where the clause above expects a year: "Sonniss.com - GDC 2021-2023 - Game Audio
            # Bundle/RYK-Sounds - Footstep". A range cannot date a file, and the temptation is to
            # write the your.org spelling instead so the regex above passes -- which would be
            # recording a download that never happened, for the convenience of a test. The year
            # is a fact and comes from elsewhere: every GDC 2023 archive ships the bundle's own
            # tracklist, headed "GAME AUDIO BUNDLE 2023 - TRACKLIST", and it lists the file. So
            # the path is allowed to constrain the year rather than state it, and the note's year
            # has to fall inside the span. Pasting 2016 or 2026 onto one of these still fails,
            # which is what this test is for. SINCE 2026-10-17 THE NOTE MAY ALSO RESTATE THE
            # SPAN, for the case where the tracklist is not to be had -- see the comment at that
            # branch. Both forms are checked; neither may be wider than the path.
            span = re.search(r"GDC\s*(\d{4})-(\d{4})", raw)
            if span:
                note = str(entry.get("licenceNote", ""))
                lo, hi = int(span.group(1)), int(span.group(2))
                # A NOTE MAY NOW RESTATE THE SPAN INSTEAD OF PICKING A YEAR, and that is a
                # widening made on purpose rather than a hole. The clause below used to demand a
                # single year, on the reasoning that the bundle's own tracklist supplies it. For
                # the file that reasoning was written about it did. For `Dramatic Cat - Horse
                # Carriage - Draft Horse` it did not: the mirror's folder carries a Readme and a
                # `Game Audio GDC Bundle 2021-2023 (Part 7) Filelist.xlsx` and no tracklist, and
                # the pack's year could not be established from anything to hand. The choice was
                # between writing a year nobody had checked and writing the truth, which is that
                # the mirror combines three bundles. A GUESS THAT SATISFIES A TEST IS WORSE THAN
                # A SPAN THAT IS TRUE -- this file is a record of what is known, and a confident
                # wrong year is the exact fault the per-archive clause above exists to catch.
                # THE SPAN HAS TO BE THE PATH'S OWN. Writing a wider one would launder an
                # unknown into a licence claim, so `2020-2023` on a `2021-2023` path still fails.
                # ORDER MATTERS HERE: the single-year pattern matches the first half of
                # "2021-2023", so the span has to be looked for first or a span would be read as
                # a claim of its opening year and checked against itself.
                noted_span = re.search(r"GameAudioGDC (\d{4})-(\d{4})", note)
                if noted_span:
                    if (int(noted_span.group(1)), int(noted_span.group(2))) != (lo, hi):
                        bad.append("%s: path spans GDC %d-%d, licenceNote claims the span "
                                   "%s-%s, which is not the same span"
                                   % (key, lo, hi, noted_span.group(1), noted_span.group(2)))
                else:
                    year = re.search(r"GameAudioGDC (\d{4})", note)
                    if not year:
                        bad.append("%s: licenceNote states neither a bundle year nor the "
                                   "path's span" % key)
                    elif not lo <= int(year.group(1)) <= hi:
                        bad.append("%s: path spans GDC %d-%d, licenceNote says %s, which is "
                                   "outside it" % (key, lo, hi, year.group(1)))
                if re.search(r"archive \d+ of \d+", note):
                    bad.append("%s: came from the mirror as an individual file, so its "
                               "licenceNote must not claim an archive number" % key)
                continue
            # A FOURTH PATH SHAPE, and the mirror that spells a single year in words. The
            # same gamesounds.xyz mirror that files 2021-2023 together keeps the older
            # bundles one year to a folder: "Sonniss.com - GDC 2020 - Game Audio Bundle/
            # Glitchedtones - Pub Foley". That states its year as plainly as the your.org
            # form does and matched NONE of the three clauses above -- the span pattern
            # needs `2021-2023` with no spaces around the hyphen, so `GDC 2020 - Game` slid
            # past it into the catch-all and was rejected outright. The fix is a clause and
            # not a looser span regex: widening the span pattern to tolerate spaces would
            # make it read `2020 - Game` as a span from 2020 to nothing.
            one = re.search(r"GDC\s*(\d{4})\s*-\s*Game\s*Audio\s*Bundle", raw)
            if one:
                note = str(entry.get("licenceNote", ""))
                year = re.search(r"GameAudioGDC (\d{4})", note)
                if not year:
                    bad.append("%s: licenceNote states no bundle year" % key)
                elif year.group(1) != one.group(1):
                    bad.append("%s: path says GDC %s, licenceNote says %s"
                               % (key, one.group(1), year.group(1)))
                if re.search(r"archive \d+ of \d+", note):
                    bad.append("%s: came from the mirror as an individual file, so its "
                               "licenceNote must not claim an archive number" % key)
                continue
            bad.append("%s: licence is sonniss but originalPath names no bundle -- %r"
                       % (key, entry.get("originalPath", "")))
            continue
        note = str(entry.get("licenceNote", ""))
        year = re.search(r"GameAudioGDC (\d{4})", note)
        if not year:
            bad.append("%s: licenceNote states no bundle year" % key)
        elif year.group(1) != path.group(1):
            bad.append("%s: path says GDC %s, licenceNote says %s"
                       % (key, path.group(1), year.group(1)))
        arc = re.search(r"archive (\d+) of (\d+)", note)
        if arc and arc.groups() != path.groups()[1:]:
            bad.append("%s: path says archive %s of %s, licenceNote says %s of %s"
                       % (key, path.group(2), path.group(3), arc.group(1), arc.group(2)))
    assert not bad, (
        "%d Sonniss record(s) disagree with their own originalPath about the bundle:\n  %s"
        % (len(bad), "\n  ".join(bad)))


# WHICH FIELD ANSWERS WHICH SUPERLATIVE. `measured` carries all three numbers in prose, so the
# claim and its evidence live in the same string and are still parsed apart -- the claim is a
# sentence somebody wrote, the number is a reading.
_RANKED = {"quietest": ("peak", +1), "loudest": ("peak", -1),
           "darkest": ("centroid", +1), "brightest": ("centroid", -1),
           "longest": ("ms", -1), "shortest": ("ms", +1)}
_SCOPED = re.compile(r"\b(in|of|across) the (set|tree)\b", re.I)
# "quietest in the tree" is a peak claim; "quietest in the tree by integrated loudness"
# is not. On a bed the two rank differently and the sentence has to say which it means.
_BY_LOUDNESS = re.compile(r"\bLUFS\b|\bintegrated\b", re.I)
# A SENTENCE MAY NAME A CATEGORY AND STILL SAY "in the set", and then it is ranking inside that
# category: "the longest duty action in the set" is not a claim about the tithe cues. The folder
# IS the category, so the comparison narrows to it rather than the test having to be switched off.
_FAMILY = ((r"\bduty action", "sfx/duty_actions/"), (r"\bbuilding", "sfx/buildings/"),
           (r"\btithe", "sfx/tithe/"), (r"\bmisc\b", "sfx/misc/"),
           (r"\binterface cue|\bgeneral set", "sfx/general/"))
# "THE SIXTH QUIETEST IN THE TREE" IS NOT A CLAIM TO BE THE QUIETEST, and before this the
# guard read it as one and refused a true sentence. That is the worse failure of the two: a
# check that rejects accurate prose teaches people to write round it, and the way round it
# here is to drop the scope -- which is the exact habit this test exists to break. An ordinal
# makes the claim MORE checkable, not less: "sixth quietest" says precisely five clips beat
# it, so the test asserts the count rather than skipping the sentence.
_ORDINAL = {"second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
            "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11,
            "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15,
            "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19,
            "twentieth": 20}
# IT STOPPED AT TENTH AND A TRUE SENTENCE WAS REFUSED FOR IT. On 2026-10-17 Produce Stone
# added thirteen beds in one delivery and pushed gallows_rope to thirteenth quietest; the
# corrected record said so, the guard had no word for 13, read the claim as a bid for first
# place and failed it. A guard that only counts to ten quietly converts an honest rank into
# a superlative, which is the opposite of its job.
#
# AND THEN IT STOPPED AT TWENTIETH, WHICH WAS WORSE. On 2026-10-18 Allocation's fifteen pushed
# the same bed to TWENTY-SECOND. This table has no compound, so `.get("twenty-second", 1)`
# fell through to its default and the guard reported the record as "claims 2-" -- it did not
# fail to parse, it parsed WRONGLY and then described a claim nobody had made. A lookup whose
# miss means "first place" cannot tell absence from ignorance. `_spelled()` further down had
# already learned the hyphen rule for exactly this reason; _ordinal_of() now shares it.


# WORDS THAT LOOK LIKE A RANK BUT THIS GUARD CANNOT READ. A sentence saying "the thirtieth
# quietest" must stop the suite rather than be read as first place; a sentence saying "the
# only quietest" is ordinary prose and must not. The difference cannot be guessed, so the
# shapes that count as an attempted rank are listed.
_ORDINAL_SHAPED = frozenset(
    ["twenty-first", "twenty-second", "twenty-third", "twenty-fourth", "twenty-fifth",
     "twenty-sixth", "twenty-seventh", "twenty-eighth", "twenty-ninth", "thirtieth",
     "fortieth", "fiftieth", "sixtieth", "seventieth", "eightieth", "ninetieth",
     "hundredth"]
    + ["%s-%s" % (t, u) for t in ("thirty", "forty", "fifty", "sixty", "seventy")
       for u in ("first", "second", "third", "fourth", "fifth", "sixth", "seventh",
                 "eighth", "ninth")])


def _ordinal_of(word: str):
    """twenty-second -> 22. None when the word is not an ordinal at all.

    RETURNS None RATHER THAN A DEFAULT, so the caller has to decide what an unparseable word
    means instead of silently being handed 1.
    """
    parts = word.lower().split("-")
    if len(parts) == 1:
        return _ORDINAL.get(parts[0])
    if len(parts) == 2 and parts[0] in _NUMBER_WORDS and _NUMBER_WORDS[parts[0]] >= 20:
        # "FIRST" IS NOT IN _ORDINAL AND THAT IS DELIBERATE: alone it is the superlative
        # itself, which needs no ordinal. As the tail of a compound it is an ordinary 1, and
        # leaving it out made "thirty-first" unreadable -- found by the test below, not by a
        # record, because no record has yet had to say it.
        tail = 1 if parts[1] == "first" else _ORDINAL.get(parts[1])
        if tail is not None and tail < 10:
            return _NUMBER_WORDS[parts[0]] + tail
    return None


def _claimed_place(sentence: str, word: str, key: str = "?") -> int:
    """Which place a superlative sentence is claiming. No ordinal means first.

    EXTRACTED SO THE REFUSAL BRANCH CAN BE REACHED. Inline, the "this is an ordinal I cannot
    read" path was dead: no record in the tree says "thirtieth", so deleting the branch changed
    nothing and a mutation of it survived. provenance.py's normalise() and the bench's
    newest_version() were pulled out for the same reason -- a rule that only runs when the
    corpus happens to contain the right sentence is a rule nobody is checking.
    """
    m = re.search(r"\b([\w-]+)\s+%s\b" % word, sentence, re.I)
    if not m:
        return 1
    got = _ordinal_of(m.group(1))
    if got is not None:
        return got
    # AN ORDINAL THIS GUARD CANNOT READ IS NOT FIRST PLACE. The old code defaulted to 1 and so
    # turned "twenty-second" into a claim on the top spot, then failed the record for making it.
    if m.group(1).lower() in _ORDINAL_SHAPED:
        raise AssertionError(
            "%s writes the rank as %r, which this guard cannot read, so the claim cannot be "
            "checked. Teach _ordinal_of() the word rather than rewording the record."
            % (key, m.group(1)))
    return 1


def _bare_counts(text: str):
    """Every "<number> ambient files|tracks" in a document that claims to be the count NOW.

    EXTRACTED FOR THE SAME REASON as _claimed_place: once the two historical sentences were
    marked, no document exercised the live branch any more, so removing the history exemption
    altogether changed no outcome and the mutation survived. Returns (word, value) pairs.
    """
    out = []
    for historical, said in re.findall(
            r"\b(then\s+)?([A-Za-z]+(?:-[A-Za-z]+)?)\s+ambient\s+(?:files|tracks)\b",
            text, re.IGNORECASE):
        got = _spelled(said)
        if got is None or historical:
            continue
        out.append((said, got))
    return out

def _sound_readings(rec):
    """peak dB, integrated LUFS, spectral centroid and length, out of each record's `measured`."""
    out = {}
    for key, entry in rec.items():
        if not key.startswith("sfx/") or entry.get("state") != "present":
            continue
        said = entry.get("measured", "") or ""
        got = {}
        for name, pat in (("peak", r"peak (-?[\d.]+) *dB"),
                          ("integrated", r"integrated (-?[\d.]+) *LUFS"),
                          ("centroid", r"[Cc]entroid (\d+) *Hz"),
                          ("ms", r"^(\d+) *ms")):
            m = re.search(pat, said)
            if m:
                got[name] = float(m.group(1))
        out[key] = got
    return out


def test_no_sound_claims_a_rank_in_the_set_that_the_set_contradicts():
    """"The quietest clip in the set" is a claim about every OTHER file, so adding one breaks it.

    THIS BUG HAS LANDED THREE TIMES AND NEVER ONCE AS A TYPO. Scriptorium was the quietest clip
    until Devotion arrived; Devotion was the darkest until Chapel arrived; Devotion was the
    quietest again until Quarry arrived, and Quarry's own record never mentioned taking the title
    because the person filing it was looking at Quarry. Every one of those sentences was true when
    written and was falsified by a file landing somewhere else in the tree. Nothing re-reads the
    old record at that moment -- that is the whole shape of the fault.

    IT IS THE SAME FAULT AS THE README'S STALE "GDC 2026", and that one was written off as
    uncatchable because it was a claim about scope. This kind is not: a superlative scoped to the
    set is checkable against the set, since `measured` already carries the number that decides it
    on every record. The readings parsed here -- peak, integrated loudness, centroid, length --
    are the ones the prose makes rank claims about.

    "QUIETEST" MEANS TWO DIFFERENT NUMBERS AND THE BEDS MADE THAT MATTER. For a 400 ms cue, peak
    and loudness rank the same files in nearly the same order and either will do. For a 35 s bed
    they come apart completely: `ox_cart_stones` has the lowest integrated figure in the tree at
    -55.15 LUFS and sits 5 dB ABOVE `donate_building` on peak, because one is a handful of stones
    in silence and the other is continuous wind. This test read peak only, so it called a true
    sentence false. It now reads the sentence: one that names LUFS or integrated loudness is
    ranked on that, anything else on peak. WRITE WHICH READING YOU MEAN -- on a bed the bare word
    is ambiguous, and the ambiguity is the whole of the 5 dB.

    THE TRIGGER IS DELIBERATELY NARROW. It fires only on a sentence that says "in the set", "in
    the tree" or "of the set", because the records are full of superlatives scoped to something
    smaller and all of them are fine: Quarry's "the loudest of them" means of its own eight
    stones, Chapel's "the quietest sample run before the swell" means within the clip, and
    Inquisition's "brightest of the metallic cues" names the three cues it is ranking against.
    Those are claims about material the record itself bounds, and widening this to catch them
    would make it fire on sentences that cannot go stale.

    A SENTENCE THAT NAMES A CATEGORY IS RANKED INSIDE IT. "The longest duty action in the set"
    tripped the first version of this, correctly by the letter and wrongly in substance -- it is
    true, and set2's two-second select that beat it is an interface cue. The folder is the
    category, so naming one narrows the comparison instead of disabling the check, and the claim
    stays guarded against the next duty action rather than being rewritten to dodge a test.

    WHAT IT CANNOT CHECK, AND THIS IS A REAL HOLE: a rank claim that omits the scope phrase. The
    trigger needs "in the set", "in the tree" or "of the set" in the sentence, so a bare "the
    quietest building cue" slips past. That is not hypothetical either -- rewriting Scriptorium's
    stale sentence to dodge this test produced exactly such a claim, false on the day it was
    written, and only a mutation run caught it. The trigger stays narrow because widening it
    fires on the many superlatives correctly scoped to a clip's own contents, but a rank sentence
    that avoids naming its scope avoids this check and should be written with the scope in it.

    IT ALSO CANNOT CHECK a rank claim made in sfx/README.md, which has the same disease and no
    field to read. Three of the stale sentences fixed on the day this was written were there.

    NOR CAN IT CHECK A CLAIM SCOPED TO ONE AMBIENT FOLDER, and that gap grew teeth on
    2026-10-17. `_SCOPED` only fires on "in the set" or "in the tree", so "the quietest bed in
    Build Shrine" is never examined -- true or false. The folder names are not in `_FAMILY`
    either, and adding them is not free: those patterns are tried in order against sentences
    that already pass `_SCOPED`, so a cue record saying "the longest duty action in the set"
    while mentioning Taxation could be re-scoped to an ambient folder it has nothing to do
    with. The deliberate consequence is that a per-folder superlative is unguarded prose, and
    the records now carry several. Widening `_SCOPED` to catch them would fire on the many
    superlatives correctly scoped to a clip's own contents, which is the failure this test's
    narrowness exists to avoid -- so the fix is a scope FIELD on the claim rather than a
    cleverer regex, and until then per-folder ranks are checked by hand or not at all.

    Falsified by writing a true superlative and then filing a clip that beats it.
    """
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json")
                     .read_text(encoding="utf-8"))["files"]
    reading = _sound_readings(rec)
    wrong = []
    for key, entry in sorted(rec.items()):
        if key not in reading:
            continue
        blob = " ".join(str(entry.get(f, "")) for f in ("measured", "modifications", "role"))
        for sentence in re.split(r"(?<=[.;])\s+", blob):
            if not _SCOPED.search(sentence):
                continue
            for word, (metric, sign) in _RANKED.items():
                if not re.search(r"\b%s\b" % word, sentence, re.I):
                    continue
                # LOUD AND QUIET ARE A PEAK CLAIM UNLESS THE SENTENCE SAYS OTHERWISE.
                if metric == "peak" and _BY_LOUDNESS.search(sentence):
                    metric = "integrated"
                mine = reading[key].get(metric)
                if mine is None:
                    wrong.append("%s: claims %r but its own record states no %s"
                                 % (key, word, metric))
                    continue
                within = ""
                for pat, folder in _FAMILY:
                    if re.search(pat, sentence, re.I):
                        within = folder
                        break
                # A CLAIM IS SCOPED TO ITS OWN CLASS. Every rank in this tree was written
                # when every clip was a cue; ambient beds are a second class, measured
                # differently and heard differently, and "the quietest in the set" was never
                # a claim about a 35 s bed. Filing the first two beds made Quarry's record
                # look false on a comparison nobody had meant to make.
                kind = rec[key].get("kind", "cue")
                beaten = [(o, r[metric]) for o, r in reading.items()
                          if o != key and metric in r and o.startswith(within)
                          and rec.get(o, {}).get("kind", "cue") == kind
                          and (r[metric] < mine if sign > 0 else r[metric] > mine)]
                # An ordinal immediately before the word sets which place is being claimed;
                # with none, the claim is first place and `want` is zero clips above it.
                place = _claimed_place(sentence, word, key)
                want = place - 1
                if len(beaten) != want:
                    nth = "" if place == 1 else " %s-" % place
                    if beaten:
                        o, val = sorted(beaten, key=lambda kv: kv[1] * sign)[0]
                        wrong.append(
                            "%s: claims%s %r %s with %d clip(s) above it, but %d beat it "
                            "(%s is %s at %s against its %s)"
                            % (key, nth, word, metric, want, len(beaten), o, word, val, mine))
                    else:
                        wrong.append(
                            "%s: claims%s %r %s with %d clip(s) above it, but nothing beats it"
                            % (key, nth, word, metric, want))
    assert not wrong, (
        "%d rank claim(s) scoped to the whole set are no longer true -- a later clip beat them "
        "and nobody re-read the older record:\n  %s" % (len(wrong), "\n  ".join(sorted(set(wrong)))))


def test_a_sound_record_describes_the_file_that_is_actually_there():
    """`measured` opens with a length and a peak. They should describe the bytes beside them.

    THE POINT IS NOT PRECISION, IT IS IDENTITY. A record is the only thing saying what a clip is;
    if it drifts far enough from the file it stops describing it at all, and the way that happens
    is a re-cut landing on disk while the entry keeps the old numbers. This refuses a record whose
    figures belong to a different take.

    THE TOLERANCES ARE WIDE ON PURPOSE AND EACH ONE IS A MEASUREMENT FACT, not slack. Three of
    them were found by running this check and getting four false alarms before it was written:

    DECODE AT THE FILE'S OWN RATE. Resampling an Ogg to a common rate before measuring moves the
    peak, and not slightly: Inquisition is 96 kHz, and read at 48 it measures -5.61 dB against
    its true -3.66, because the resampler discards the content that was making the peak. The
    first version of this check resampled everything to 48 kHz and reported Inquisition as 1.95 dB
    out. The record was right and the check was wrong.

    FLOAT AND int16 DISAGREE BY UP TO ~0.3 dB. Vorbis decodes to float and overshoots on sharp
    transients -- already recorded in Construct Building's entry -- so a float read of Taxation,
    mechanism_one_cycle or Scriptorium comes back 0.30 dB above the int16 read their records were
    taken from. Neither is wrong; they are different questions.

    VORBIS PADS, AND OLD ENTRIES STATE THE SOURCE SPAN. The encoder returns a few milliseconds
    more than it was given, so the older records read about 3 ms short, and two of them -- Silver
    v02 and the Wheat tithe -- state the span that was cut rather than the length that decodes,
    putting them 18 and 11 ms out. Newer entries state the decoded length. Both conventions are in
    the tree and neither is being rewritten.

    So the bar is 0.5 dB and 25 ms: loose enough that every convention in use passes, tight enough
    that a record pointing at the wrong take cannot.

    Falsified by editing a length or peak in attribution.json beyond those margins.
    """
    import subprocess

    root = ROOT / "ui" / "board_v2"
    rec = json.loads((root / "attribution.json").read_text(encoding="utf-8"))["files"]

    def native(path):
        """The clip at its own sample rate, decoded to float -- see the docstring for why both."""
        info = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels",
             "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout.strip()
        rate, chans = (int(x) for x in info.split(",")[:2])
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path),
                              "-f", "f32le", "-acodec", "pcm_f32le", "-"],
                             capture_output=True).stdout
        samples = np.frombuffer(raw, dtype=np.float32).astype(float)
        if chans > 1:
            # THE PEAK BELONGS TO THE LOUDER CHANNEL, NOT TO A FOLD. Folding first reads the
            # first stereo bed 0.7 dB low and the second 2.0 dB low, because a fold averages
            # away whatever is only on one side. sfx_levels.py takes true peak the same way.
            samples = samples.reshape(-1, chans)
            return samples.reshape(-1, chans), rate, samples.shape[0]
        return samples, rate, samples.size

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        pytest.skip("ffmpeg/ffprobe not on PATH; this check needs a decoder")

    off = []
    for key, entry in sorted(rec.items()):
        if not key.startswith("sfx/") or entry.get("state") != "present":
            continue
        if not key.endswith(".ogg"):
            continue
        said = entry.get("measured", "") or ""
        want_ms = re.match(r"(\d+) *ms", said)
        want_pk = re.search(r"peak (-?[\d.]+) *dB", said)
        if not (want_ms or want_pk):
            continue
        a, rate, frames = native(root / key)
        if a.size == 0:
            off.append("%s: decoded to nothing" % key)
            continue
        got_ms = round(1000 * frames / rate)
        got_pk = 20 * math.log10(max(float(np.abs(a).max()), 1e-12))
        if want_ms and abs(int(want_ms.group(1)) - got_ms) > 25:
            off.append("%s: record says %s ms, the file is %d"
                       % (key, want_ms.group(1), got_ms))
        if want_pk and abs(float(want_pk.group(1)) - got_pk) > 0.5:
            off.append("%s: record says peak %s dB, the file is %.2f"
                       % (key, want_pk.group(1), got_pk))

    assert not off, (
        "%d record(s) state figures that do not describe the file beside them:\n  %s"
        % (len(off), "\n  ".join(off)))


def test_every_sound_carries_a_measured_playback_trim():
    """`gainDb` is how loud the board plays a clip, and it must exist and must be measured.

    THE SET WAS LEVELLED BY PEAK FOR A YEAR AND PEAK IS NOT LOUDNESS. misc/rock_dropping peaks
    at -4.0 dBFS, an ordinary-looking level, and is the third quietest thing in the tree at
    -32.1 LUFS: it is a sparse transient, so the peak is the impact and the ear hears the air.
    Chapel and Silversmith share a tile and their records called them 16.1 dB apart by peak;
    by loudness they are 26.1. Across the set, 31.9 dB of loudness was hiding inside 17.1 dB
    of peak.

    SO THE LEVEL LIVES IN A FIELD. sfx_lab/sfx_levels.py measures the loudest 200 ms of
    K-weighted energy and writes the trim that brings each clip to -24 LUFS, clamped so true
    peak cannot pass -1 dBTP. The audio is never touched, which is what keeps every file
    verifiable against its master -- the check that has caught three filing errors.

    THE FIRST HALF OF THIS TEST NEEDS NO DECODER and is the half that will actually fire: a
    clip filed without being measured is the easy mistake, and the bench already prints a NOTE
    for one. The second half re-measures and is skipped where ffmpeg is absent, which includes
    the Mac this repo is usually edited on.

    Falsified by filing a clip without running sfx_levels.py, or by hand-editing a gainDb.
    """
    rec = json.loads((ROOT / "ui" / "board_v2" / "attribution.json")
                     .read_text(encoding="utf-8"))["files"]
    sounds = [k for k, v in sorted(rec.items())
              if k.startswith("sfx/") and v.get("state") == "present" and k.endswith(".ogg")]
    missing = [k for k in sounds if not isinstance(rec[k].get("gainDb"), (int, float))]
    assert not missing, (
        "%d sound(s) have no measured gainDb; run ui/board_v2/sfx_lab/sfx_levels.py:\n  %s"
        % (len(missing), "\n  ".join(missing)))

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        pytest.skip("ffmpeg/ffprobe not on PATH; the re-measurement half needs a decoder")

    spec = importlib.util.spec_from_file_location(
        "sfx_levels", ROOT / "ui" / "board_v2" / "sfx_lab" / "sfx_levels.py")
    levels = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(levels)

    drifted = []
    for key in sounds:
        kind = rec[key].get("kind", "cue")
        got = float(rec[key]["gainDb"])
        prof = levels.profile(ROOT / "ui" / "board_v2" / key, kind)
        if kind == "bed":
            # NOTHING TO RE-DERIVE. A bed's level is a judgement -- a target was tried and
            # falsified, because at equal measured loudness a bed with voices in it sits
            # forward of one without, and no loudness measure scores that. What is still
            # checkable is the one rule that is not taste: it must not clip.
            over = levels.ceiling_breach(prof, got)
            if over:
                drifted.append("%s: authored %+.1f dB puts true peak %+.2f dB over the ceiling"
                               % (key, got, over))
            continue
        want = levels.gain_for(prof)
        if abs(want - got) > 0.5:
            drifted.append("%s: record says %+.1f dB, re-measures %+.1f" % (key, got, want))
    assert not drifted, (
        "%d gainDb value(s) no longer match the audio they describe:\n  %s"
        % (len(drifted), "\n  ".join(drifted)))


def test_a_label_sits_the_same_distance_from_the_top_of_whatever_box_it_is_in(geo):
    """The duty's name in its tile and the action's name on its card are the same kind of thing.

    They were 14 and 6, and nothing anywhere said they were meant to agree, so they didn't --
    which showed as the ribbon's titles floating lower than the captions beside them. Falsified
    by typing a number into either one instead of taking INSET.

    THE DUTY'S NAME IS NO LONGER ONE OF THEM. It was the first half of this pair, and the pair is
    what the test is named for; the names are off the board, so TILE_NAME_TOP is gone and the
    claim narrows to the boxes that still print a label. What the tile contributes instead is its
    MARKS: the air round them is the same inset, twice, which is the same kind of claim about the
    same number and is why this is still one test.
    """
    assert geo.CAP_PAD_Y == geo.INSET
    assert geo.TITHE_LABEL_TOP == geo.INSET - geo.BORDER, (
        "the Tithe's label is no longer the caption's inset, measured inside its border")
    assert geo.SEAL_INSET == geo.INSET, "the seals use a margin of their own again"
    assert geo.TILE_PAD == 2 * geo.SEAL_INSET, (
        "the air round a tile's marks is %d and the marks keep %d between themselves, so the "
        "tile has a margin of its own again" % (geo.TILE_PAD, geo.SEAL_INSET))


def test_the_two_wax_discs_clear_each_other_and_not_merely_their_boxes(geo):
    """A disc is SOLID_FRACTION of its square, so the boxes are not what has to clear.

    The first diagonal passed every box test with its centres 70.0 apart against a sum of radii
    of 70.7 -- the two discs touching, by seven tenths of a pixel, while the arithmetic read
    "corner overlap 18 x 42". Falsified by widening SEAL or by putting SEAL_INSET back up.

    A FLOOR, NOT A VERDICT. The bounding disc is the widest the art ever gets and these seals are
    scalloped, so the drawn rims clear by more than this says. How much daylight looks right is
    not a thing a test can know; that it is more than none is.
    """
    a, b = geo.seal_slots(2)
    dx, dy = b["x"] - a["x"], b["y"] - a["y"]
    centres = (dx * dx + dy * dy) ** 0.5
    touch = geo.SOLID_FRACTION * geo.SEAL
    assert centres - touch >= geo.DISC_CLEARANCE, (
        "the discs clear each other by %.1f and this board wants %d"
        % (centres - touch, geo.DISC_CLEARANCE))
    assert geo.DISC_CLEARANCE >= 0, "a negative floor would permit the fault it exists to catch"


# =================================================================================================
# THE TITHE COLUMN
#
# Three seals and a label in one fixed box. The seals grew from 64 to 78 because a seal is a seal
# whatever it stands for, and at 78 the old spacing no longer fits: three of them plus two GAPs
# plus the label's band comes to 298 in a box of 295. So the gap is a REMAINDER rather than a
# choice, and these are what stop the label being pushed quietly out of the bottom.

# test_a_tithe_seal_is_a_duty_mark_unless_the_box_will_not_take_one IS GONE WITH THE DISCS, and
# the reasoning deserves to outlive them because it is the best worked example in this file of a
# derived size earning its keep.
#
# THE CLAIM WAS: a Tithe resource is the duty mark's size, and the ONLY thing that may make it
# smaller is the box it has to fit in. A figure of its own would have passed "TOKEN <= SEAL" and
# failed here. Three of them stood in a column whose height is ART_H -- a number chosen for the
# artwork, not for them -- so at a mark of 72 the box bound at 66, and at a mark of 50 it did not
# bind at all. The test therefore asked for the binding case DELIBERATELY rather than reading it
# off the board, because a guard that only exercises whichever term happens to bind today stops
# covering the other one the day the board moves.
#
# AND THE HEIGHT TERM WAS THE ONE THAT HAD BEEN WRONG. token_cap()'s width term divided by two,
# left from a side-by-side arrangement, and agreed with the right answer by luck until the Tithe
# narrowed to 120 -- at which point the discs silently went from 66 to 50. A mutation run later
# walked straight through the first replacement for this guard, which asserted the cap was under
# the WIDTH limit: dividing the height by two gives 99, still under the width's 106, while three
# tokens needed 309 in a box of 211. What finally held it was measuring the COLUMN -- three of
# them and their insets against the room -- which is the question the function exists to answer.


def test_the_tithe_is_one_duty_column_wide_and_holds_only_its_label(geo):
    """What is left of the Tithe once the three resources are off it, asserted so it stays left.

    THIS REPLACES test_three_tithe_seals_and_their_label_fit_the_box_they_are_in, and the thing
    it was guarding is worth recording. The three discs grew from 64 to 78 because a seal is a
    seal whatever it stands for, and at 78 three of them plus two gaps plus the label's band came
    to 298 in a box of 295 -- so the gap had to be a REMAINDER rather than a choice, laid out
    from the fixed parts, or the label got pushed quietly out of the bottom. That arithmetic has
    no subject now.

    WHAT REPLACES IT IS THE WIDTH, which is the half of the Tithe that is still a claim. The box
    was 120 because 120 was what a packed row had left after the cards and the controls; nothing
    inside it asks for a width any more, so it takes one duty's column -- the unit the cards are
    three of and the tile used to be one of. A number typed here instead would be the only
    unexplained width on the board.
    """
    assert geo.check() == [], "\n".join(geo.check())
    assert geo.TITHE_W == geo.SLICE_W, (
        "the Tithe is %d wide and a duty's column is %d" % (geo.TITHE_W, geo.SLICE_W))
    # AND NOTHING IS PLACED IN IT. The discs were handed to the page already positioned, which is
    # how a drawing stops inventing a layout -- and is also how a removed thing comes back: a
    # page given three rects is one line from drawing them.
    t = geo.as_dict()["tithe"]
    for gone in ("token", "order", "spread", "slots"):
        assert gone not in t, (
            "the Tithe still publishes %r, so the three resources can be drawn again by "
            "accident" % gone)
    # THE LABEL IS STILL HUNG FROM THE TOP AND STILL FITS. It is the only thing in the box, so
    # the only way it can be wrong is by not having room -- which it cannot fail at today and
    # could the moment somebody shortens the box to suit its new emptiness.
    assert geo.TITHE_LABEL_TOP + geo.TITHE_LABEL_H <= geo.TITHE_INNER_H, (
        "the label ends at %d in a box %d deep"
        % (geo.TITHE_LABEL_TOP + geo.TITHE_LABEL_H, geo.TITHE_INNER_H))


def test_a_bordered_box_measures_its_children_inside_its_border(geo):
    """THE FAULT THAT KEPT COMING BACK, and the only test here that would have caught it.

    A child at `left: 6px` sits 6px from the border's INNER edge, so a grid centred on the box's
    stated width leans by the border on each side -- two pixels. The arithmetic looks symmetrical
    either way, which is why every instance was found by measuring the rendered page instead: the
    duty tile's seals, the City's four pawns and the Tithe's column of three, in that order.

    So what is asserted is not that the margins come out equal -- they do either way, in the
    module's own coordinates -- but that each box's inner size is its outer size less its border.
    Falsified by writing SIDE_W or TILE_W where an inner width belongs.
    """
    assert geo.inner(100, 50) == (100 - 2 * geo.BORDER, 50 - 2 * geo.BORDER)
    for name, inner_wh, outer_wh in (
            # THE TILE'S OWN HEIGHT, NOT THE BAND'S. These were one number while the tile filled
            # its column top to bottom; the tile is 74 x 130 hanging inside a band of 186, so
            # reading RIBBON_H here would be measuring the box's children against a box that is
            # not the box -- which is this test's own fault, met from the other direction.
            ("the duty tile", (geo.TILE_INNER_W, geo.TILE_INNER_H), (geo.TILE_W, geo.TILE_H)),
            ("the City", (geo.CITY_INNER_W, geo.CITY_INNER_H), (geo.SIDE_W, geo.CITY_H)),
            ("the Tithe", (geo.TITHE_INNER_W, geo.TITHE_INNER_H),
             (geo.TITHE_W, geo.ART_H))):
        assert inner_wh == geo.inner(*outer_wh), (
            "%s works on %s inside a box of %s" % (name, inner_wh, outer_wh))


def test_the_city_grid_is_margined_evenly_inside_its_own_border(geo):
    """Falsified by giving the grid a spacing of its own instead of INSET."""
    assert geo.check() == [], "\n".join(geo.check())
    figs = geo.city_figures()
    assert len(figs) == len(geo.PLAYERS), "the grid and the player list disagree"
    # EVENLY MARGINED IS THE CLAIM, AND IT IS NOT "AT THE INSET". The figures are the acolyte's
    # own size now rather than whatever dividing the box up left over, so they no longer fill its
    # width and the side margins are the remainder. They still have to match each other -- that is
    # the two-pixel lean this test was written for -- but they are not six.
    left = figs[0]["x"]
    right = geo.CITY_INNER_W - (figs[1]["x"] + figs[1]["width"])
    assert left == right, "%d on the left and %d on the right" % (left, right)
    between = figs[1]["x"] - (figs[0]["x"] + figs[0]["width"])
    rows = figs[2]["y"] - (figs[0]["y"] + figs[0]["height"])
    foot = geo.CITY_INNER_H - (figs[-1]["y"] + figs[-1]["height"])
    assert between == rows == foot == geo.INSET, (
        "the City has %d between its columns, %d between its rows and %d at its foot"
        % (between, rows, foot))
    # AND A CITY FIGURE IS AN ACOLYTE. It was 67 x 130 against the pawn's own 50 x 120 -- the same
    # drawing stretched 23% wider in one of the two places it appears.
    assert (figs[0]["width"], figs[0]["height"]) == (geo.ACOLYTE_W, geo.ACOLYTE_H), (
        "a City figure is %d x %d and an acolyte on the wheel is %d x %d"
        % (figs[0]["width"], figs[0]["height"], geo.ACOLYTE_W, geo.ACOLYTE_H))


def test_take_tithe_sits_on_the_action_captions_line(geo):
    """The three choices on offer this turn carry one row of titles, so it must BE one row.

    Take Tithe used to be a panel label at the foot of its column, sized with the City's. It is
    now the third title in the action row, which is a different claim and a more fragile one: the
    row holds only while the Tithe's size, its top inset and its line height are the caption's
    rather than copies of them. Falsified by giving the Tithe a size, an inset or a line height
    of its own -- each of which puts the row visibly out of line.
    """
    assert geo.TITHE_LABEL_SIZE == geo.CAP_SIZE
    assert geo.TITHE_LABEL_TOP == geo.CAP_PAD_Y - geo.BORDER
    assert geo.TITHE_LABEL_H == round(geo.CAP_SIZE * geo.CAP_LH)

    d = geo.as_dict()
    tithe, art = d["tithe"], d["art"]
    assert tithe["labelSize"] == art["capSize"], "the titles are not the same size"
    # NOT EQUAL, AND THAT IS THE POINT. The card is unbordered and the panel is not, so a shared
    # inset would put the two titles one pixel apart; the Tithe gives that pixel back.
    assert tithe["labelTop"] == art["capPadY"] - geo.BORDER, (
        "the titles do not land on the same line once the panel's border is counted")
    assert tithe["lh"] == art["capLh"], "the titles are on different line heights"

    # The City is NOT part of that row and must not be dragged into it: it is a panel label on a
    # panel, below the fold, and it kept the 12 the Tithe gave up.
    assert geo.CITY_LABEL_SIZE == 12
    assert d["city"]["labelTop"] == geo.INSET


def test_the_folders_a_walk_must_skip_have_one_owner(gen):
    """`seals` was taught to this tool and not to the layout lab, which then drew a wax seal of
    78 pixels as Clerical's 590 x 295 action card.

    Three generators walk duty_actions/ and a fourth place -- tests/layout_lab -- has to permit
    exactly the same folders. Each carried its own copy of the word "masters", so the first time
    the list grew, three of the four were wrong. attribution.json owns it now.

    Falsified by hard-coding the list back into any of them, or by writing a seal somewhere the
    list does not name: the walk would then inline it as card art.
    """
    doc = json.loads(gen.ATTRIB_FILE.read_text(encoding="utf-8"))
    listed = doc.get("nonSlotFolders")
    assert listed, "attribution.json no longer says which folders are not actions"
    # EVERY MARK FOLDER, not just the one this tool falls back to. `icons` arrived beside
    # `seals` and the two lists are kept separately on purpose -- a non-slot folder need not hold
    # a mark -- so the containment is asserted rather than derived. Falsified by adding a mark
    # folder and forgetting that every walk now has to step over it, which would put a 78px icon
    # through bundled_art as a 590 x 295 card.
    missing = [f for f in gen.mark_folders() if f not in listed]
    assert not missing, (
        "marks live in %s and the walks are not told to skip them" % ", ".join(missing))
    assert gen.MARK_SUBDIR in gen.mark_folders(), "the fallback folder is not a mark folder"
    assert "masters" in listed, "the uncropped originals are not named as a non-slot folder"
    assert tuple(gen.non_slot_folders()) == tuple(listed), "the reader and the file disagree"
    # And no slot folder may share a name with one, or a duty's art would vanish.
    for duty, slots in doc["slotFolders"].items():
        clash = set(slots.values()) & set(listed)
        assert not clash, "%s has an action in %s, which every walk is told to skip" % (
            duty, ", ".join(sorted(clash)))


def test_a_seal_never_becomes_the_answer_to_where_a_slot_keeps_its_art(gen):
    """A seal is recorded as `left` or `right` under its duty, exactly like a picture is.

    So the scan that asks "where does this slot keep its art" found Give Alms' seal and answered
    "seals" -- and that answer is what the save uses to decide where to WRITE a 590 x 295 card.
    Every duty that got its seals before its artwork had the same hole. Falsified by removing the
    non-slot skip from slot_folder.
    """
    doc = json.loads(gen.ATTRIB_FILE.read_text(encoding="utf-8"))
    skip = set(gen.non_slot_folders())
    for duty, slots in doc["slotFolders"].items():
        for slot, folder in slots.items():
            got = gen.slot_folder(duty, slot)
            assert got not in skip, "%s %s says its art lives in %r" % (duty, slot, got)
            assert got == folder, "%s %s: the scan says %r and the map says %r" % (
                duty, slot, got, folder)


def test_every_walk_finds_an_image_whatever_it_is_encoded_as(gen):
    """The shipped prints are WebP and the masters are PNG, and the walks looked for "*.png".

    A walk that stops finding the art says nothing -- the board simply draws its placeholders, the
    Tithe column falls back to letters, and the note it prints says the files are MISSING while
    they sit right there. Falsified by narrowing any glob back to one extension.
    """
    want = gen.image_suffixes()
    assert ".png" in want and ".webp" in want, want
    doc = json.loads(gen.ATTRIB_FILE.read_text(encoding="utf-8"))
    assert tuple(doc["imageSuffixes"]) == tuple(want), "the reader and the file disagree"
    # EVERY RECORDED *PICTURE* IS ONE THIS TREE CAN OPEN. The record now also holds sounds, and
    # this guard had no idea: it read the whole files map and called every .ogg unreadable. The
    # suffix list it checks against is imageSuffixes, so audio was never in scope -- the fault was
    # testing the wrong population, not the wrong suffixes.
    AUDIO = {".ogg", ".mp3", ".wav", ".flac"}
    # AND NOW A FILM, FOR THE SECOND TIME AND THE SAME REASON. The paragraph above records this
    # guard calling every .ogg unreadable when sound joined the record; the open-duty loop is the
    # next kind of file to arrive and would have been called unreadable in its turn. The lesson
    # the comment above drew is the right one and is worth applying rather than re-learning: the
    # population this checks is PICTURES, and anything else recorded here is simply out of scope.
    VIDEO = {".mp4", ".webm", ".mov"}
    bad = [p for p in doc["files"]
           if pathlib.Path(p).suffix.lower() not in set(want) | {".svg"} | AUDIO | VIDEO]
    assert not bad, "recorded but unreadable: %s" % ", ".join(bad)


def test_the_masters_are_never_the_lossy_copy(gen):
    """A master is the archive and a lossy archive is not one.

    The prints are WebP at quality 90, which is invisible at the size the board draws and is not
    something to keep the only copy in. Falsified by re-encoding a master.
    """
    board = gen.ATTRIB_FILE.parent
    lossy = sorted(p.relative_to(board).as_posix()
                   for p in board.glob("duty_actions/*/seals/masters/*")
                   if p.suffix.lower() not in (".png",))
    lossy += sorted(p.relative_to(board).as_posix() for p in board.glob("tokens/masters/*")
                    if p.suffix.lower() not in (".png",))
    assert not lossy, "masters that are not PNG: %s" % ", ".join(lossy)


def test_a_single_mark_stands_on_the_same_line_as_everyone_elses_first(geo):
    """Falsified by centring the one-action tile's mark in the space under its name.

    Taxation and Allocation have one action each. Centring theirs put it half a mark below the
    top mark of every tile beside them, and on a ribbon of eight that reads as two tiles done
    wrong rather than as two tiles that are different. The column hangs from the name, so where a
    mark sits stops depending on how many the tile holds -- and this is the assertion that says
    so, because every other guard here is satisfied by a mark that is merely inside its tile.
    """
    one = geo.seal_slots(1)[0]
    first_of_two = geo.seal_slots(2)[0]
    assert one["y"] == first_of_two["y"], (
        "a single mark sits at y=%d and a first-of-two at y=%d" % (one["y"], first_of_two["y"]))
    assert one["x"] == first_of_two["x"], (
        "a single mark sits at x=%d and a first-of-two at x=%d" % (one["x"], first_of_two["x"]))


def test_each_control_draws_its_own_mark_and_says_so_when_it_cannot(geo, gen):
    """Three emblems that were one borrowed emblem, and a fallback that has to stay honest.

    WHAT THIS REPLACES. The column drew Allocation's mark three times while the real icons were
    being made. That was right -- an empty column looks finished and a wrong emblem does not --
    and it is exactly the kind of scaffolding that gets left in, because the board goes on
    rendering beautifully either way and nobody is told which of the three pictures is a stand-in.

    SO BOTH HALVES ARE ASSERTED: the cuts are bundled and drawn, AND the fallback is still there
    for a mark with no cut, AND a mark using it is drawn differently so you can see which.

    Falsified by hard-coding the three keys in the template, which would pass the drawing and lose
    the fallback; or by dropping the stand-in class, which loses nothing you can see until the day
    somebody ships a column with two real marks and one borrowed one.
    """
    page = TMPL.read_text(encoding="utf-8")
    body = page.split("function drawMarks()")[1].split("\nfunction ")[0]

    # EACH MARK ASKS FOR ITS OWN, BY ITS OWN NAME. Built from the loop variable rather than
    # listed, so a fourth control needs no edit here and cannot be half-wired.
    #
    # ON THE ASSIGNMENT, NOT ON THE WHOLE FUNCTION, and that distinction is the test. Written as
    # `"..." in body` this passed while the drawing was `var src = placeholder` -- because the
    # control key still appeared further down, in the line that marks a stand-in, and a substring
    # search cannot tell a value that is USED from one that is merely mentioned. Both halves of
    # the fallback have to be in the expression that actually decides the picture.
    m = re.search(r"var src = ([^;]+);", body)
    assert m, "drawMarks() no longer decides a src in one place"
    chooses = m.group(1)
    # THROUGH markIcon, WHICH IS WHERE THE ONE EXCEPTION LIVES. A mark wears the cut named after
    # it, except the single undo, which keeps the swirled arrow filed for the phase restart that
    # has gone. The lookup is still IMAGES-or-placeholder; what it is keyed on is asked in one
    # place rather than spelled at each of the three that need it.
    assert "IMAGES[markIcon(name)]" in chooses, (
        "a control does not draw its own art -- src is %r" % chooses)
    assert "placeholder" in chooses, (
        "a control with no cut yet would draw nothing at all -- src is %r" % chooses)
    assert re.search(r"var placeholder = IMAGES\[", body), "the placeholder is not looked up"

    # AND THE GENERATOR ACTUALLY BUNDLES THEM. The template could ask for a key nothing supplies
    # and the board would quietly draw three placeholders -- which is what it did before this.
    # EVERY MARK THE COLUMN DRAWS. A cut on disk that nothing bundles is the harder fault to
    # see: the column draws a placeholder over it and looks finished.
    images, notes = gen.bundled_controls()
    # EVERY CUT THE BOARD NEEDS, WHICH IS NO LONGER ONE PER MARK. Hiring is pressed in the
    # building frame and has no mark in the row to hang its cut on; the single undo wears a cut
    # named after the phase restart, which has gone. geometry.py owns that list, so this asks it
    # rather than keeping a rule of its own about which names are marks.
    for key in geo.ICON_KEYS:
        assert "control:%s" % key in images, (
            "the generator bundles no art for the %s cut: %s" % (key, notes))
    # AND EVERY MARK IN THE ROW HAS ONE TO WEAR, through the mapping where the two differ.
    for name in geo.MARKS_ORDER:
        assert "control:%s" % geo.MARK_ICON.get(name, name) in images, (
            "the %s mark has no cut to wear: %s" % (name, notes))
        assert images["control:%s" % geo.MARK_ICON.get(name, name)].startswith(
            "data:image/png;base64,"), name
    assert len(set(images.values())) == len(images), (
        "two controls are bundled with the same bytes, so one of them is the other's picture")

    # A STAND-IN IS MARKED AND LOOKS LIKE ONE.
    assert 'classList.toggle("stand-in"' in body, (
        "a control falling back to the placeholder is not marked, so the board cannot show "
        "which of its marks is still borrowed")
    assert ".mark.stand-in{" in page, (
        "the stand-in class has no rule, so marking it changes nothing a person can see")

    # THE WORDING IS duty_text.json'S. A `labels` object typed into the page is the fault that
    # file exists to end, and the icon lab reads the same three strings for its card titles.
    assert "CONTROLS[name]" in body, "the controls' names are not read from the shared wording"
    # ASKED OF THE CODE AND NOT OF THE PROSE. The names must not be typed into the DRAWING; the
    # comments around it discuss "Confirm" by name constantly, and a substring search over the
    # whole file cannot tell an explanation from an instruction.
    drawn = re.sub(r"(?m)^\s*//.*$", "", re.sub(r"/\*.*?\*/", "", page, flags=re.S))
    for typed in ('"Show Map"', '"Hire a building"', '"Confirm"'):
        assert typed not in drawn, (
            "%s is typed into the template again, so it can differ from duty_text.json" % typed)
    said = gen.control_text()
    # THE ORDER IS THE ROW'S, READ LEFT TO RIGHT: the one that stands apart from a turn, then
    # the one that takes a turn back, then the confirm. A confirm belongs at the end of a row
    # read the way a sentence is.
    #
    # AND IT IS THREE. Hiring left for the building frame, where the card being hired is the one
    # on screen -- a mark here had to answer "which card?" and the frame answers it by being the
    # card. The phase restart left with the phase: with two phases, one of them crossed by the
    # last acolyte landing rather than by a press, "again from the top of this phase" and "again
    # from the top of this turn" stopped being two different things.
    assert [said[k]["name"] for k in geo.MARKS_ORDER] == [
        "Show Map", "Start the turn again", "Confirm"]
    # AND THE WORDING FOR THE PRESS THAT LEFT THE ROW IS STILL THE SAME FILE'S, because the
    # frame reads it for the press's title exactly as the row did for a mark's.
    assert said["hire"]["name"] == "Hire a building", (
        "the frame's press has no wording in duty_text.json to read: %s" % sorted(said))


def test_an_unrecorded_control_is_left_out_and_named(gen, tmp_path, monkeypatch):
    """The record gates a control exactly as it gates every other picture on this board.

    Falsified by bundling whatever is in the folder, which survived the first pass of mutations
    here: an icon somebody dropped in and never recorded would be drawn, and the column would look
    finished with a picture nobody can say the provenance of. The board's own rule is that art
    without a record is left out and NAMED -- and a column of three is not an exception to it.
    """
    icons = tmp_path / "controls" / "icons"
    icons.mkdir(parents=True)
    from PIL import Image
    for key in ("map", "hire"):
        Image.new("RGBA", (40, 40), (9, 9, 9, 255)).save(icons / ("control_%s_icon_v01.webp" % key))
    attrib = tmp_path / "attribution.json"
    attrib.write_text(json.dumps({"imageSuffixes": [".png", ".webp"], "files": {
        "controls/icons/control_map_icon_v01.webp": {"slot": "control"}}}), encoding="utf-8")
    monkeypatch.setattr(gen, "CONTROL_DIR", icons)
    monkeypatch.setattr(gen, "ATTRIB_FILE", attrib)

    images, notes = gen.bundled_controls()
    assert list(images) == ["control:map"], images
    assert any("control_hire_icon_v01.webp" in n and "no attribution entry" in n
               for n in notes), notes
    # AND THE COMMIT, WHICH HAS NO FILE AT ALL, is reported rather than passed over in silence --
    # that is the difference between a mark that falls back and a mark nobody noticed was missing.
    assert any("commit" in n and "placeholder" in n for n in notes), notes


def test_a_control_without_wording_stops_the_build(gen, tmp_path, monkeypatch):
    """Falsified by falling back to the key, which is invisible on the board.

    The emblem is the same whether or not the mark has a name -- the name is the title and the
    alt text -- so a missing one shows up in a screen reader and a tooltip nobody checks, which
    is to say never. The build is the only place it can be noticed.
    """
    bad = tmp_path / "duty_text.json"
    full = json.loads(TEXT.read_text(encoding="utf-8"))
    full["controls"].pop("commit")
    bad.write_text(json.dumps(full), encoding="utf-8")
    monkeypatch.setattr(gen, "TEXT_FILE", bad)
    with pytest.raises(SystemExit) as e:
        gen.control_text()
    assert "commit" in str(e.value), "the refusal should name the mark that has no wording"


def test_a_mark_too_big_for_the_tile_is_refused_rather_than_drawn():
    """The ribbon does not grow to fit a bigger mark -- it overflows, and check() is what says so.

    This is the guard the --icons flag leans on instead of doing its own arithmetic, which is why
    it is asserted here rather than trusted. Falsified by making configure() grow RIBBON_H, or by
    check() forgetting the tile.

    THE THRESHOLD IS DERIVED, NOT TYPED. It used to be 110, a round number above a RIBBON_H of
    242. RIBBON_H is now computed from the mark it has to hold, so a typed 110 would have gone on
    passing while testing a size far further over the line than it claimed.

    AND THERE ARE TWO THRESHOLDS, WHICH IS WHAT WRITING IT THIS WAY FOUND. The mark stops keeping
    the tile's rhythm at 73 and does not actually leave the tile until 76, so for three sizes the
    board drew a tile that was visibly wrong and check() said nothing. Both are asserted, and
    separately, because a single "it complains" would be satisfied by either.
    """
    g = _load("geometry")
    assert g.check() == [], "the default board is not sound, so this test proves nothing"
    # THE TILE IS NO LONGER EXACTLY AS TALL AS WHAT IT HOLDS, and that is a decision rather than a
    # drift. This read `SEAL == fits` -- the default mark was the biggest the tile would take at
    # the tile's own rhythm, because RIBBON_H was derived from the mark. The mark went to 50 and
    # the tile KEPT its height, so there are 22 of headroom and the two numbers have come apart.
    #
    # WHAT IS ASSERTED INSTEAD IS THE DIRECTION, which is the half that matters to this test: the
    # board's mark must be one the tile takes. Equality would now fail on a deliberate choice;
    # dropping the line altogether would let the default drift over the thresholds below and
    # leave them measuring a board that was already broken.
    fits = (g.RIBBON_H - (g.TILE_Y - g.RIBBON_Y) - g.SEAL_INSET - 2 * g.TILE_PAD) // 2
    assert g.SEAL <= fits, (
        "the band holds a mark of %d and the board draws %d, so the default board is over the "
        "first threshold before this test starts" % (fits, g.SEAL))

    # ONE PIXEL OVER, AND THE BAND IS WHAT IT IS OVER. The complaint used to be about the TILE:
    # a mark could crowd its box and then leave it, two thresholds three pixels apart, and the
    # board was visibly wrong for the sizes in between while check() said nothing. Neither can
    # happen now -- the tile is DERIVED from the mark, so a mark can no more overflow its tile
    # than a hand can outgrow its glove. What it can still outgrow is the band the tile hangs in,
    # which is declared, and that is the one threshold left.
    g.configure(seal=fits + 1)
    bad = g.check()
    assert any("past the band" in line for line in bad), (
        "a %d px mark asks for a tile taller than the band and check() did not say so: %s"
        % (fits + 1, bad))

    # AND FAR OVER IT, which is the complaint the --icons flag quotes back. Asserted separately
    # from the pixel above because a guard that only fires at the boundary and a guard that only
    # fires far past it are different guards, and "it complains" would be satisfied by either.
    g.configure(seal=fits * 2)
    bad = g.check()
    assert any("past the band" in line for line in bad), (
        "a %d px mark is far past the band and check() did not notice: %s" % (fits * 2, bad))
    # THE TWO THRESHOLDS THAT WENT, recorded because losing a guard quietly is how the next one
    # gets lost. The second was "the mark spans the tile", and it has no case left to catch: the
    # tile grows with the mark, so seal_slots() keeps the pair inside its box at every size. The
    # guard is still in check() -- it costs nothing and it is the thing that would notice
    # seal_slots() and the tile's derivation disagreeing -- but nothing drives it from here.
    # NOT JUST "A LINE SAYING spans". The controls column has a complaint of its own at this size
    # and it says "spans" too, so a looser match reported the tile guard firing when it was the
    # column's -- which is the same fault this test's old version was written against, met from
    # the opposite side.
    assert not any("spans" in line and "inside a tile" in line for line in bad), (
        "a mark has left its own tile, which the tile being derived from it should make "
        "impossible: %s" % bad)


def test_a_pair_hung_from_the_name_instead_of_centred_is_refused(monkeypatch):
    """The other half of the tile's complaint, which no mark size can reach.

    check() minds two different things about the pair -- that it is centred in the room under the
    name, and that it keeps at least the tile's own inset at both ends -- and the test above walks
    the mark size up until the SECOND one fires. The first cannot be reached that way at all:
    seal_slots() centres the pair by construction, so every size it is asked for comes back
    centred, however tight. A mutation run is what found this: breaking the centring condition
    changed no result anywhere, because nothing was asking the question.

    SO THE DERIVATION IS BROKEN DIRECTLY. The placement is replaced with the rule it REPLACED --
    hang the pair one inset below the name and leave the remainder at the foot, which is what this
    did while the tile was exactly as tall as the pair asked for and is wrong now that it is not.
    That is the real regression this complaint guards, and it arrives by somebody editing
    seal_slots(), not by moving the one lever.
    """
    g = _load("geometry")
    assert g.check() == [], "the default board is not sound, so this test proves nothing"

    def hung(n):
        top = g.SEAL_INSET
        out = [{"x": (g.TILE_INNER_W - g.SEAL) // 2, "y": top, "size": g.SEAL}]
        if n == 2:
            out.append({"x": out[0]["x"], "y": top + g.SEAL + g.SEAL_INSET, "size": g.SEAL})
        return out

    monkeypatch.setattr(g, "seal_slots", hung)
    bad = g.check()
    assert any("not centred" in line for line in bad), (
        "the pair hangs from the name with all the spare height at the foot and check() did not "
        "say so: %s" % bad)
    # AND IT IS THE CENTRING THAT COMPLAINED, not the tightness -- the two were one condition and
    # one message until a mark of 73 showed the message naming the wrong fault. A pair hung from
    # the name is roomy at the top and merely lopsided.
    assert not any("tighter than" in line for line in bad), (
        "check() called a roomy pair tight, so the two complaints are back to one: %s" % bad)


def test_a_tile_hung_off_centre_in_its_column_is_refused(monkeypatch):
    """The other centring, and it is unreachable by the one lever for exactly the same reason.

    There are two centrings between the ribbon's pitch and a mark: the tile in its column, and
    the pair in the tile. Both are true by construction -- tile_x() and seal_slots() each divide
    the room in half -- so no mark size can make either fail, and check()'s complaints about them
    look like dead code until something breaks the derivation. A mutation run found this one
    exactly as it found the pair's: disabling the condition changed no result anywhere.

    WHAT THEY GUARD IS THE PAIR OF EXPRESSIONS AGREEING, not the arithmetic of either. tiles()
    places the box and MARKS_X places the controls off the same two divisions; if tile_x() stops
    centring, every mark on the ribbon slides 40 to the left while each box still looks
    correctly drawn, and the controls column goes with them.
    """
    g = _load("geometry")
    assert g.check() == [], "the default board is not sound, so this test proves nothing"
    monkeypatch.setattr(g, "tile_x", lambda i: g.X0 + i * g.TILE_PITCH)
    bad = g.check()
    assert any("from one side of its column" in line for line in bad), (
        "every tile is jammed against the left of its column and check() did not say so: %s"
        % bad)


def _seal_derived(src):
    """Every module-level constant whose value is an expression over SEAL, read off the source.

    WHY THIS IS PARSED RATHER THAN LISTED. The list it replaces was typed -- {"SEAL", "TOKEN",
    "TOKEN_SPREAD"} -- and a typed list of what a lever moves is a list of what somebody
    remembered. Six more constants came to hang off SEAL when the controls column was placed off
    Allocation's mark, configure() went on moving three of them, and the typed list PASSED: it
    was asserting the omission. The board it produced put the column where the old mark had been
    and check() reported a strip of 52 against a margin of 41, which reads as a broken board
    rather than as a flag that did half its job.

    TRANSITIVELY, AND THROUGH CALLS. MARKS_W is MARK is SEAL, so the chain has to be followed; and
    MARKS_X asks seal_slots() rather than naming SEAL at all, so a function that reads SEAL makes
    its callers derived too. Both were real cases here, not hypotheticals.
    """
    import ast
    tree = ast.parse(src)

    def names_in(node):
        return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}

    reads_seal = {f.name for f in tree.body
                  if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
                  and "SEAL" in names_in(f)}

    derived = {"SEAL"}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        touched = names_in(node.value)
        if not (touched & derived or touched & reads_seal):
            continue
        for t in node.targets:
            # TUPLE TARGETS TOO, which is how two of these slipped through. TILE_INNER_W and
            # TILE_INNER_H are assigned together off one call -- `A, B = inner(...)` -- so the
            # target is a Tuple and not a Name, and a walker that only looked at Names declared
            # them not derived while configure() dutifully moved them. The guard then failed for
            # configure() doing the right thing, which is the most expensive kind of wrong guard.
            for n in (t.elts if isinstance(t, ast.Tuple) else [t]):
                if isinstance(n, ast.Name) and n.id.isupper():
                    derived.add(n.id)
    return derived


def test_setting_the_mark_size_moves_everything_derived_from_it_and_nothing_else():
    """One lever, not a settings system -- but a lever that reaches everything on its own chain.

    Falsified in BOTH directions, which is the point: configure() touching a number that does not
    hang off the mark, and configure() leaving one that does.

    THE SIZE HAS TO BE ONE THEY ALL MOVE FOR. At 70 the Tithe's cap holds TOKEN at 66 where it
    already was, so a size that changed nothing but SEAL would satisfy a subset check and let
    configure() quietly stop moving the token at all. 40 moves every one of them.
    """
    g = _load("geometry")
    want = _seal_derived(pathlib.Path(g.__file__).read_text(encoding="utf-8"))
    assert len(want) > 1, "nothing was found to hang off the mark, so this is testing nothing"

    # DICTS AS WELL AS NUMBERS, which the chain made necessary. ROAD is a rect published as a
    # dict and it is now derived from the mark; a sweep that looked only at ints and floats could
    # not see it move, so the parsed chain named it and the comparison could never contain it --
    # the guard failed for a reason that was its own blind spot rather than configure()'s.
    def snap():
        return {k: (dict(v) if isinstance(v, dict) else v) for k, v in vars(g).items()
                if k.isupper() and isinstance(v, (int, float, dict, tuple))}
    before = snap()
    g.configure(seal=40)
    after = snap()
    moved = {k for k in before if before[k] != after[k]}
    assert moved == want, (
        "configure() moved %s and the mark's own chain is %s -- it left %s standing at the old "
        "size and moved %s that is not derived from the mark"
        % (sorted(moved), sorted(want), sorted(want - moved), sorted(moved - want)))


def test_setting_the_mark_size_to_the_size_it_already_is_changes_nothing():
    """configure() restates its derivations, so this is what holds the two copies together.

    EVERY LINE IN configure() IS A SECOND COPY of an expression the module body already has, and
    two copies of one expression is the shape of fault this file exists to prevent. They are kept
    rather than factored out because each one in the body carries the paragraph that explains it,
    and a function would take the number away from its reason.

    SO THE DUPLICATION IS ASSERTED INSTEAD OF AVOIDED. Setting the mark to the size it already is
    must leave the module byte for byte as it was: if configure()'s copy of MARKS_X ever says
    something different from the body's, this is where the two stop agreeing.
    """
    g = _load("geometry")
    def snap():
        return {k: (dict(v) if isinstance(v, dict) else v) for k, v in vars(g).items()
                if k.isupper() and isinstance(v, (int, float, dict, tuple))}
    before = snap()
    g.configure(seal=g.SEAL)
    after = snap()
    drifted = {k: (before[k], after[k]) for k in before if before[k] != after[k]}
    assert not drifted, (
        "configure() asked for the size the board already draws and changed %s, so its copy of "
        "one of these expressions disagrees with the module's" % drifted)
    assert g.check() == [], "\n".join(g.check())


_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}
# The list ran out at fifty on 2026-10-17, when Produce Stone arrived with thirteen beds in
# one delivery and took the tree to sixty-three. The guard did the right thing -- it refused
# a count it could not verify rather than passing it -- but a prose-count guard that stops
# working at a round number is a guard with an expiry date, so it reached ninety-nine.
#
# IT EXPIRED AGAIN ON 2026-10-23, and this time the round number was a hundred. Clerical
# actionB arrived with twelve beds replacing one and took the tree to 101. The failure was
# not a refusal: "a hundred and one files" put the word `one` immediately before `files`,
# so the pattern read it as 1 and reported that the README claimed one file where the tree
# held 101 -- a guard reporting the wrong number rather than declining to guess, which is
# worse than the behaviour it replaced. So both halves moved: the vocabulary understands a
# leading hundred, and the pattern reaches back over it instead of matching the last word.


def _spelled(word: str):
    """twenty-one -> 21. Returns None for anything that is not a number word.

    THE HYPHEN WAS NOT AN AFTERTHOUGHT, IT WAS A CAUGHT BUG. The first version of this guard
    matched [A-Za-z]+ and read "Twenty-one files" as the word "one", then reported that the
    README said one file where the tree holds 21. It failed loudly and for the right reason,
    which is the behaviour wanted, but it failed on a correct document -- so the vocabulary
    grew a compound rule rather than the prose being bent to fit the test.
    """
    word = " ".join(word.lower().split())
    for lead in ("a hundred", "one hundred"):
        if word == lead:
            return 100
        for joiner in (" and ", " "):
            if word.startswith(lead + joiner):
                tail = _spelled(word[len(lead) + len(joiner):])
                return None if tail is None or tail >= 100 else 100 + tail
    parts = word.split("-")
    if not all(p in _NUMBER_WORDS for p in parts):
        return None
    if len(parts) == 1:
        return _NUMBER_WORDS[parts[0]]
    if len(parts) == 2 and _NUMBER_WORDS[parts[0]] >= 20 and _NUMBER_WORDS[parts[1]] < 10:
        return _NUMBER_WORDS[parts[0]] + _NUMBER_WORDS[parts[1]]
    return None


def test_the_prose_count_of_beds_is_the_number_of_beds():
    """A count written out in words is a fact with nothing holding it to the tree.

    THIS GUARD EXISTS BECAUSE THE SAME MISTAKE HAPPENED TWICE IN ONE SITTING. `ambient_loop_note`
    opened "Status: ten files under six duty actions" while thirteen were filed, and its own
    Not-done list said "all five are filed" from back when there were five -- so six beds had
    arrived since anyone last read that line. Neither is wrong in a way a reader can catch: the
    sentence is fluent, the number is plausible, and nothing anywhere disagrees with it out loud.

    WHY THE COUNT AND NOT THE PROSE. Everything else in these notes is an argument, and an
    argument that goes stale reads as one -- it stops matching what the files do and a reader
    notices. A bare integer has no such tell. It is also the one thing in the documents that a
    machine can check, so it is the one thing that should not be left to attention.

    The generator prints the live number on every run and that is the figure to believe; this
    only asks the two documents that restate it to agree. Falsified by filing a bed and leaving
    either sentence alone.
    """
    board = ROOT / "ui" / "board_v2"
    ambient = board / "sfx" / "ambient"
    if not ambient.is_dir():
        pytest.skip("no sfx/ambient/ in this tree")
    beds = [p for p in sorted(ambient.rglob("*.ogg")) if "_to_delete" not in p.parts]
    folders = sorted({p.parent.name for p in beds})
    assert beds, "sfx/ambient/ holds no beds"

    # "<word> files under <word> duty actions", wherever either document says it.
    pattern = re.compile(
        r"\b((?:(?:a|one)\s+hundred(?:\s+and)?\s+)?[A-Za-z]+(?:-[A-Za-z]+)?)"
        r"\s+(?:ambient\s+)?(?:files|tracks)\s+under\s+"
        r"([A-Za-z]+(?:-[A-Za-z]+)?)\s+duty\s+actions\b",
        re.IGNORECASE)
    checked = 0
    for rel in ("sfx/README.md", "docs/ambient_loop_note.md"):
        doc = board / rel
        if not doc.is_file():
            continue
        text = doc.read_text(encoding="utf-8")
        for said_files, said_folders in pattern.findall(text):
            got_files = _spelled(said_files)
            got_folders = _spelled(said_folders)
            assert got_files is not None, (
                "%s writes the bed count as %r, which is not a number word this guard knows; "
                "spell it out so the count can be checked" % (rel, said_files))
            assert got_folders is not None, (
                "%s writes the folder count as %r, which is not a number word this guard knows"
                % (rel, said_folders))
            assert got_files == len(beds), (
                "%s says %s files under %s duty actions; sfx/ambient/ holds %d files in %d "
                "folders (%s)" % (rel, said_files, said_folders, len(beds), len(folders),
                                  ", ".join(folders)))
            assert got_folders == len(folders), (
                "%s says %s duty actions; sfx/ambient/ holds %d folders (%s)"
                % (rel, said_folders, len(folders), ", ".join(folders)))
            checked += 1
    assert checked >= 2, (
        "neither sfx/README.md nor docs/ambient_loop_note.md states a bed count in the form this "
        "guard reads, so the count has gone back to being unchecked prose (found %d)" % checked)

    # The levelling note counts them too, in its own phrasing: "<word> ambient files|tracks".
    # Same fact, third document, and it drifts for the same reason.
    #
    # "THE THEN SIXTY-THREE" IS HISTORY AND IS LEFT ALONE. These notes record measurements made
    # on the tree as it stood, and a sentence like "measured across the then sixty-three ambient
    # tracks" does not go stale -- it was true, it says when, and rewriting the number would make
    # it false. The guard could not tell that from a live claim and refused an honest sentence on
    # 2026-10-18, which is the same failure mode as an ordinal table that stops at twenty.
    #
    # THE EXEMPTION IS ONE WORD AND IT HAS TO BE WRITTEN ON PURPOSE. `then` immediately before
    # the number is visible in the prose and reads as history to a person; it cannot be arrived
    # at by leaving a sentence alone, which is the drift this guard exists to catch. It can of
    # course be abused by someone who wants the guard quiet -- but then the sentence is simply
    # false, and a false sentence about the past reads as one, which a bare stale integer does
    # not. That asymmetry is the whole reason this test is only pointed at counts.
    for rel in ("docs/sfx_levelling_note.md", "sfx/README.md", "docs/ambient_loop_note.md"):
        doc = board / rel
        if not doc.is_file():
            continue
        for said, got in _bare_counts(doc.read_text(encoding="utf-8")):
            assert got == len(beds), (
                "%s says %s ambient files; sfx/ambient/ holds %d. If the sentence is recording a "
                "past measurement rather than the tree now, write it as 'the then %s ambient "
                "files' so it reads as history." % (rel, said, len(beds), said))


def test_each_duty_action_with_beds_has_a_group_level_and_a_fresh_sum():
    """The second level, and the measurement beside it that goes stale without saying so.

    A BED'S `gainDb` IS ITS BALANCE AGAINST ITS NEIGHBOURS; an action's `groupDb` is where that
    whole action sits against the other actions. The two are kept apart because folding the
    second into the first gives the same sound once and then throws the structure away -- there
    is no action level left to revisit, only N numbers that happened to move together.

    SO THE ENTRY HAS TO EXIST FOR EVERY FOLDER. A folder with beds and no entry still plays, at
    a group level of zero, which is a silent default on a number somebody is supposed to have
    chosen. The generator reports it; this refuses it.

    AND `summedTruePeakDbtp` IS A RENDERED MEASUREMENT, which is the part that rots. It is the
    action's beds mixed at their trims and measured -- the only honest headroom figure, since
    adding the individual peaks reads 14 dB high on an eleven-track action -- and it stops being
    true the moment any trim in that action moves. `summedAtTrims` fingerprints the trims it was
    taken at, so this can tell a stale pair from a fresh one WITHOUT DECODING ANYTHING, which is
    what lets it live in a test suite that does not own ffmpeg.

    Falsified by moving a trim and leaving the sum alone, which is the ordinary way it breaks.
    """
    board = ROOT / "ui" / "board_v2"
    doc = json.loads((board / "attribution.json").read_text(encoding="utf-8"))
    files = doc.get("files", {})
    ambient = board / "sfx" / "ambient"
    if not ambient.is_dir():
        pytest.skip("no sfx/ambient/ in this tree")
    by_action = {}
    for p in sorted(ambient.rglob("*.ogg")):
        if "_to_delete" in p.parts:
            continue
        by_action.setdefault(p.parent.name, []).append("sfx/ambient/%s/%s"
                                                       % (p.parent.name, p.name))
    assert by_action, "sfx/ambient/ holds no beds"
    groups = doc.get("ambientGroups")
    assert groups is not None, (
        "sfx/ambient/ holds beds in %d folders and attribution.json has no `ambientGroups`, so "
        "every action's level is an unstated zero" % len(by_action))
    assert doc.get("ambientGroupsNote"), "`ambientGroups` carries numbers and no note saying what they are"

    for action, keys in sorted(by_action.items()):
        g = groups.get(action)
        assert g is not None, (
            "%s holds %d bed(s) and has no ambientGroups entry" % (action, len(keys)))
        assert isinstance(g.get("groupDb"), (int, float)), (
            "%s has no numeric groupDb" % action)
        assert g.get("tracks") == len(keys), (
            "%s: ambientGroups says %s tracks, the folder holds %d"
            % (action, g.get("tracks"), len(keys)))
        want = hashlib.sha256("|".join(
            "%s=%.2f" % (k.rsplit("/", 1)[1], float(files[k].get("gainDb") or 0.0))
            for k in sorted(keys)).encode()).hexdigest()[:16]
        assert g.get("summedAtTrims") == want, (
            "%s: summedTruePeakDbtp was measured at a different set of trims than the records "
            "now carry (%s vs %s). Rerun ui/board_v2/sfx_lab/sfx_levels.py --groups --write"
            % (action, g.get("summedAtTrims"), want))
        assert isinstance(g.get("summedTruePeakDbtp"), (int, float)), (
            "%s has a trim fingerprint and no measured sum beside it" % action)


# =================================================================================================
# THE BEDS REACHING THE PAGE. Everything above this line guards numbers and pictures; these guard
# the one thing in the tool that is fetched at run time rather than carried, which is also the one
# thing that can be wrong without the build saying a word.


def test_every_sounded_action_lists_beds_that_are_actually_on_disk():
    """A url in the manifest that names no file is a fetch that 404s into a silent quarry.

    THE BUILD CANNOT CATCH THIS BY ITSELF because it writes the urls from the directory listing,
    so it agrees with itself by construction. This asks the question the browser will ask.
    Falsified by adding a bed to the manifest that is not in the folder.
    """
    gen = _load("board_assets")
    beds, _notes = gen.bundled_beds()
    board = ROOT / "ui" / "board_v2"
    played = {k: v for k, v in beds.items() if not k.startswith("__")}
    assert played, "no duty action has a bed"
    for action, spec in sorted(played.items()):
        on_disk = sorted(p.name for p in (board / "sfx" / "ambient" / action).glob("*.ogg"))
        assert [b["name"] for b in spec["beds"]] == on_disk, (
            "%s: the manifest lists %s and the folder holds %s"
            % (action, [b["name"] for b in spec["beds"]], on_disk))
        for b in spec["beds"]:
            assert (board / b["url"]).is_file(), "%s names %s, which is not there" % (action, b["url"])


def test_a_bed_url_cannot_point_outside_the_sfx_folder():
    """The page fetches these, so a url is a request this repository will answer.

    Falsified by letting an absolute url or one with `..` into the manifest.
    """
    gen = _load("board_assets")
    beds, _notes = gen.bundled_beds()
    for action, spec in sorted((k, v) for k, v in beds.items() if not k.startswith("__")):
        for b in spec["beds"]:
            u = b["url"]
            assert u.startswith("sfx/ambient/"), "%s: %s does not start under sfx/ambient/" % (action, u)
            assert ".." not in u.split("/") and not u.startswith("/"), "%s: %s escapes" % (action, u)
            assert u.endswith(".ogg"), "%s: %s is not a bed" % (action, u)


def test_every_duty_action_either_has_beds_or_is_named_as_silent():
    """A slot missing from both lists is a slot nothing decided about.

    THE THREE SILENT ONES ARE A FACT, NOT AN OMISSION, and the page reads `__silent__` to know to
    fade the previous action out rather than leave it murmuring under an action that has no
    ambience of its own. Falsified by dropping a slot from `__silent__` while it still has no
    folder.
    """
    gen = _load("board_assets")
    beds, _notes = gen.bundled_beds()
    said = json.loads(TEXT.read_text(encoding="utf-8"))["duties"]
    slots = ["%s_%s" % (slug, slot) for slug, _n, _d in gen.G.DUTIES
             for slot in gen.G.ACTIONS if (said.get(slug) or {}).get(slot)]
    covered = set(beds.get("__silent__", [])) | {k for k in beds if not k.startswith("__")}
    assert set(slots) == covered, (
        "these duty action slots are in neither list: %s" % sorted(set(slots) ^ covered))
    for k in beds.get("__silent__", []):
        assert not (ROOT / "ui" / "board_v2" / "sfx" / "ambient" / k).is_dir(), (
            "%s is listed as silent and has a bed folder" % k)


def test_the_page_carries_both_levels_for_every_bed_it_will_play():
    """attribution.json owns the mix and the page has to have carried it, not defaulted it.

    THE NOTE IN attribution.json REQUIRES BOTH NUMBERS -- per-track gain, then one bus per action
    -- and a page that shipped with groupDb silently zero would play something nobody auditioned.
    Falsified by dropping groupDb from the manifest or reading it from somewhere else.
    """
    gen = _load("board_assets")
    beds, _notes = gen.bundled_beds()
    doc = json.loads((ROOT / "ui" / "board_v2" / "attribution.json").read_text(encoding="utf-8"))
    groups, files = doc["ambientGroups"], doc["files"]
    assert isinstance(doc.get("ambientMaster"), (int, float)), "attribution.json has no ambientMaster"
    assert doc.get("ambientMasterNote"), "ambientMaster carries a number and no note saying what it is"
    assert beds["__master__"] == doc["ambientMaster"]
    for action, spec in sorted((k, v) for k, v in beds.items() if not k.startswith("__")):
        assert spec["groupDb"] == groups[action]["groupDb"], (
            "%s: the page carries %s and attribution.json says %s"
            % (action, spec["groupDb"], groups[action]["groupDb"]))
        for b in spec["beds"]:
            assert b["gainDb"] == float(files[b["url"]].get("gainDb") or 0.0), (
                "%s: the page carries %s and the record says %s"
                % (b["url"], b["gainDb"], files[b["url"]].get("gainDb")))


def test_the_server_refuses_a_path_that_leaves_the_sfx_folder():
    """It binds to localhost, and that is a reason to be careful rather than a reason not to be.

    THE ENCODED FORM IS THE ONE THAT MATTERS: a client normalises `/sfx/../x` before it ever
    leaves, so the rule is only ever tested by `%2e%2e`, which arrives intact. Falsified by
    comparing the raw string instead of resolving, or by dropping the suffix check.
    """
    gen = _load("board_assets")
    board = ROOT / "ui" / "board_v2"
    good = "/sfx/ambient/produce_actionB/quarry_wind_sfx_v01.ogg"
    got = gen.served_sfx(good)
    assert got is not None and got == (board / good.lstrip("/")).resolve()
    for bad in ("/sfx/%2e%2e/attribution.json", "/sfx/../attribution.json",
                "/sfx/levels.json", "/sfx/ambient/../../attribution.json",
                "/sfx/ambient/produce_actionB/../../../duty_text.json"):
        assert gen.served_sfx(bad) is None, "%s was served" % bad


def test_every_bed_carries_the_true_length_its_loop_needs():
    """A loop pinned to the decoder's duration wraps through Vorbis padding every time.

    4 to 17 ms of it, reading -64.7 dB under a bed sitting at -33 -- once per loop, on every bed.
    sfx/README.md measured it and said the fix was `loopEnd` at the clip's TRUE length, which the
    decoder is the one thing that cannot report. ogg_seconds() reads it off the container's last
    granule instead, and this holds that read against two other answers.

    IT HELD IT AGAINST A DECODER FIRST, AND CI HAD NO DECODER. The first version called
    sfx_levels.load(), which shells out to ffprobe; it passed here, passed on the project owner's
    machine through the Linux VM, and died in CI with FileNotFoundError. generate_sound_bench.py's
    ogg_facts() carries that exact lesson in its docstring -- "NO ffprobe, AND THAT IS THE POINT"
    -- written after the same mistake in the same tree, and this test was written anyway. A test
    is a build dependency like any other.

    SO IT ASKS TWO THINGS THAT NEED NOTHING INSTALLED. ogg_facts() is a second reader of the same
    container written independently, in another module, with struct instead of int.from_bytes --
    so an offset or a signedness error shows up as a disagreement. And every bed's record already
    states the length a DECODER measured when the file was filed, which is the ground truth the
    ffprobe call was reaching for, written down months ago and free to read.

    Falsified by returning buf.duration, a sample count, or the rate of the wrong header.
    """
    gen = _load("board_assets")
    bench = ROOT / "ui" / "board_v2" / "sfx_lab" / "generate_sound_bench.py"
    spec_b = importlib.util.spec_from_file_location("_benchfacts", bench)
    facts_mod = importlib.util.module_from_spec(spec_b)
    spec_b.loader.exec_module(facts_mod)

    beds, _notes = gen.bundled_beds()
    board = ROOT / "ui" / "board_v2"
    files = json.loads((board / "attribution.json").read_text(encoding="utf-8"))["files"]
    checked = 0
    for action, spec in sorted((k, v) for k, v in beds.items() if not k.startswith("__")):
        for b in spec["beds"]:
            got = b.get("seconds")
            assert isinstance(got, float) and got > 0, (
                "%s carries no usable length: %r" % (b["url"], got))

            f = facts_mod.ogg_facts(board / b["url"])
            assert f["sr"], "%s: the bench's reader found no sample rate" % b["url"]
            theirs = f["samples"] / f["sr"]
            assert abs(got - theirs) < 1e-9, (
                "%s: ogg_seconds says %.9f s and ogg_facts says %.9f s, so one of the two "
                "readers has an offset wrong" % (b["url"], got, theirs))

            m = re.match(r"\s*(\d+)\s*ms", files[b["url"]].get("measured") or "")
            assert m, "%s: its record states no length, so there is nothing to check against" % b["url"]
            assert abs(got - int(m.group(1)) / 1000.0) < 5e-4, (
                "%s: the container says %.6f s and the record's decoded measurement says %s ms"
                % (b["url"], got, m.group(1)))
            checked += 1
    assert checked == 101, "expected 101 beds to check, checked %d" % checked


def test_a_last_page_that_ends_no_packet_is_refused_rather_than_read_as_huge(tmp_path):
    """Ogg writes a granule of -1 on a page where no packet finishes. It is legal and it is not
    a length.

    READ SIGNED IT IS -1, the length is refused, and the generator notes that the bed will loop
    on the decoder's padded duration -- a 17 ms flaw. Read UNSIGNED it is 18446744073709551615,
    which divided by 48000 is a loopEnd of twelve million years: the loop never comes round and
    the bed plays once. The failure modes are not close to each other.

    THIS EXISTS BECAUSE THE MUTATION SURVIVED. Flipping signed=True to signed=False changed
    nothing across any bed in the tree, because none of them happens to carry a negative
    granule -- so the corpus could not tell the two apart and the sign looked like decoration.
    A file that does carry one is four lines to make. Falsified by reading the granule unsigned,
    or by returning a length for a non-positive one.
    """
    gen = _load("board_assets")
    # ANY 35 s BED WILL DO AND NAMING ONE WAS A MISTAKE. This read
    # produce_actionB/quarry_wind_sfx_v01.ogg by name until 2026-10-18, when that bed was
    # superseded by v02 and left the tree -- and the test failed on a missing fixture rather
    # than on anything it exists to check. The fixture is a carrier for a granule, so it is
    # picked by the property it needs instead.
    beds = [p for p in sorted((ROOT / "ui" / "board_v2" / "sfx" / "ambient").rglob("*.ogg"))
            if "_to_delete" not in p.parts and gen.ogg_seconds(p) == 35.0]
    assert beds, "no 35 s bed in the tree to build the fixture from"
    real = beds[0]
    raw = bytearray(real.read_bytes())

    j = raw.rfind(b"OggS")
    raw[j + 6:j + 14] = b"\xff" * 8                      # granule -1, signed
    hacked = tmp_path / "no_packet_ends_here.ogg"
    hacked.write_bytes(bytes(raw))
    assert gen.ogg_seconds(hacked) is None, (
        "a granule of -1 was read as a length of %r" % (gen.ogg_seconds(hacked),))

    # AND THE BUILD SAYS SO RATHER THAN SHIPPING IT QUIETLY, which is the other half: a bed whose
    # length cannot be read still plays, on the padded duration, and the note is what tells you.
    src = (TOOL / "board_assets.py").read_text(encoding="utf-8")
    assert "could not read a length out of" in src, (
        "a bed with an unreadable length is bundled with no note saying its loop is unpinned")


def test_the_bench_takes_the_in_use_set_from_the_board_rather_than_its_own_copy():
    """The bench draws one set with an "in use" tag, and that tag is the only thing on the page
    saying which of these a player actually hears.

    IT WAS A LITERAL: `chosen: True` typed onto set 1. The board moved to set 3 on 2026-10-18 and
    the tag would have gone on pointing at set 1 -- not stale data but a stale ASSERTION, the
    kind that reads as authority. board_cue_set() reads the board's CUE_SET the same way
    board_gains() already reads its gains.

    AND A FAILED READ TAGS NOTHING. A bench that tags the wrong set is worse than one that tags
    none, so the fallback is no tag rather than a guess at which set it might be.

    Falsified by hardcoding `chosen` again, by defaulting the set name when the read fails, or by
    letting the board and the bench disagree about which slots are played.
    """
    bench = ROOT / "ui" / "board_v2" / "sfx_lab" / "generate_sound_bench.py"
    if not bench.is_file():
        pytest.skip("no sound bench in this tree")
    spec = importlib.util.spec_from_file_location("_benchgen", bench)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    gen = _load("board_assets")
    got_set, got_slots = mod.board_cue_set()
    assert got_set == gen.CUE_SET, (
        "the bench reads the board's set as %r and the board says %r" % (got_set, gen.CUE_SET))
    assert got_slots == tuple(gen.CUE_SLOTS), (
        "the bench reads the played slots as %s and the board plays %s"
        % (list(got_slots), list(gen.CUE_SLOTS)))

    src = bench.read_text(encoding="utf-8")
    assert not re.search(r'"chosen":\s*(True|False)', src), (
        "a set carries a hardcoded `chosen`, which is a second answer to a question the board "
        "already answers")
    assert "board_cue_set()" in src, "nothing in the bench asks the board which set is in use"

    # AND THE READ IS WHAT THE FLAG IS SET FROM. Calling board_cue_set() somewhere and then
    # deciding `chosen` another way passes everything above -- which is exactly what the mutation
    # `st["chosen"] = st["key"] == "set1"` did, and it survived the first version of this test.
    # The generated page is not tracked, so the assignment itself is the thing to hold.
    m = re.search(r'st\["chosen"\]\s*=\s*(.+)', src)
    assert m, "nothing assigns `chosen` to a set"
    assert "in_use" in m.group(1), (
        "`chosen` is assigned from %r, which does not come from the board" % m.group(1).strip())
    assert re.search(r"in_use,\s*in_use_slots\s*=\s*board_cue_set\(\)", src), (
        "`in_use` is not what board_cue_set() returned, so the tag is a literal wearing a "
        "derived name")


def test_the_bench_tags_no_set_when_it_cannot_read_the_board(tmp_path):
    """A bench that tags the WRONG set is worse than one that tags none.

    The tag is the only thing on the page saying which of these a player hears, so a fallback
    that guesses -- which a reasonable person writes, because board_gains() right above it has
    one -- would put an authoritative "in use" on a set nobody chose. Gains have a sensible
    default because a slider has to start somewhere; identity does not.

    THE HAPPY PATH CANNOT CATCH THIS, which is why this is its own test: the read succeeds in the
    real tree, so the fallback branch never runs and a guess sits there untested. Falsified by
    returning a set name when CUE_SET cannot be found.
    """
    bench = ROOT / "ui" / "board_v2" / "sfx_lab" / "generate_sound_bench.py"
    if not bench.is_file():
        pytest.skip("no sound bench in this tree")
    spec = importlib.util.spec_from_file_location("_benchfallback", bench)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    fake = tmp_path / "action_board"
    fake.mkdir()
    (fake / "board_assets.py").write_text(
        "# a generator that names no cue set\nSFX_DIR = None\n", encoding="utf-8")
    mod.BOARD = tmp_path
    assert mod.board_cue_set() == ("", ()), (
        "with no CUE_SET to read, the bench answered %r instead of tagging nothing"
        % (mod.board_cue_set(),))


def test_a_bed_the_record_says_does_not_loop_is_carried_as_not_looping():
    """`loop: false` has been in attribution.json since before the board played anything.

    THE AMBIENT BENCH ALREADY READS IT -- a record only has to say `loop: false` and the bench
    comes up with that box unticked. The board ignored it and set every source to loop, so
    Mission's door, one door shutting in 36 seconds of silence, shut again every 36 seconds. The
    field was right, the bench was right, and the only thing that disagreed was the thing a
    player hears.

    ABSENT MEANS LOOPING, which is the same default the bench applies; a bed with no opinion is
    not an unanswered question. Falsified by defaulting to false, by hardcoding true, or by
    reading the flag off anything but the record.
    """
    gen = _load("board_assets")
    beds, _notes = gen.bundled_beds()
    files = json.loads((ROOT / "ui" / "board_v2" / "attribution.json").read_text(encoding="utf-8"))["files"]
    seen = 0
    for action, spec in sorted((k, v) for k, v in beds.items() if not k.startswith("__")):
        for b in spec["beds"]:
            assert "loop" in b, "%s carries no loop flag at all" % b["url"]
            want = bool(files[b["url"]].get("loop", True))
            assert b["loop"] is want, (
                "%s: the manifest says loop=%s and the record says %s"
                % (b["url"], b["loop"], files[b["url"]].get("loop", "absent (means true)")))
            seen += 0 if want else 1
    assert seen == sum(1 for k, v in files.items()
                       if k.startswith("sfx/ambient/") and v.get("state") == "present"
                       and v.get("loop") is False), (
        "the manifest carries %d non-looping beds and the records name a different number" % seen)
    assert seen, "no bed is marked non-looping, so this test is checking nothing"

    # THE DEFAULT, ASKED DIRECTLY. Every bed in the tree has a record, so the `loop` default
    # never runs in the loop above -- a mutation flipping it to False passed everything here.
    # A rule that cannot be reached cannot be checked, which is why loop_of() exists.
    assert gen.loop_of({}) is True, "a bed with nothing filed about it does not loop"
    assert gen.loop_of(None) is True, "a bed with no record at all does not loop"
    assert gen.loop_of({"loop": False}) is False, "`loop: false` is not honoured"
    assert gen.loop_of({"loop": True}) is True


def test_a_one_shot_never_gets_a_random_entry_point_whatever_the_setting_says():
    """A clip that does not loop has one pass, so entering partway does not vary it, it truncates it.

    THIS IS THE BUG, NOT A PRECAUTION. Every bed was started at `Math.random() * loopEnd`.
    door_close is one door at 2.997 s of 36; distant_rooster is a rooster at 1.975 s of 35. A
    uniform entry misses them 92% and 94% of the time, so the two tracks whose whole job was to
    sound at the start of a scene were the two least likely to sound at all.

    SO THE GUARD BELONGS AT THE SOURCE AND NOT IN THE SETTING. BED_START is a choice about
    looping beds; a one-shot has to start at 0 even when the board is set to "random", which is
    a property of the clip rather than of the board's mood. Falsified by dropping `s.loop` from
    the condition, or by reinstating an unconditional random offset.
    """
    page = TMPL.read_text(encoding="utf-8")
    body = re.sub(r"/\*.*?\*/", "", re.sub(r"^\s*//.*$", "", page, flags=re.M), flags=re.S)

    # THE SOURCE HAS TO BE TOLD, not just the manifest filled in. Carrying `loop` and then
    # setting every source to loop anyway is the bug with the data fixed.
    m = re.search(r"\bs\.loop\s*=\s*([^;]+);", body)
    assert m, "no bed source is told whether to loop"
    assert "b.loop" in m.group(1), (
        "a source's loop is set from %r rather than from the bed's own flag" % m.group(1).strip())

    m = re.search(r"\.start\(\s*at\s*,\s*([^;]+)\);", body)
    assert m, "no bed source is started with an explicit offset"
    offset = m.group(1)
    assert "Math.random" in offset, "the random entry is gone entirely rather than made a choice"
    # `s.loop` AND NOT THE SUBSTRING. `"s.loop" in offset` was true of `s.loopEnd`, which sits in
    # the random expression itself -- so dropping the guard left the assertion passing and the
    # one-shots back to being missed 9 times in 10. The word boundary is the whole fix.
    assert re.search(r"\bs\.loop\s*&&", offset), (
        "the entry point is chosen without asking whether the clip loops, so a one-shot can be "
        "entered partway and missed: %s" % offset.strip())
    assert re.search(r'BED_START\s*===?\s*"random"', offset), (
        "the entry point does not consult BED_START, so the setting does nothing: %s" % offset.strip())

    assert len(re.findall(r'var BED_START = ', body)) == 1, "BED_START is declared more than once"
    gen = _load("board_assets")
    assert gen.BED_START in ("start", "random"), (
        "BED_START is %r, which the page does not understand -- anything that is not \"random\" "
        "silently means \"start\"" % gen.BED_START)
    beds, _notes = gen.bundled_beds()
    assert beds["__start__"] == gen.BED_START, "the page did not get the setting"


def test_no_cue_record_claims_which_set_is_live():
    """A provenance record saying a clip is "in use" is a second home for CUE_SET.

    THIS HAS NOW GONE STALE TWICE IN ONE DAY. The bench carried `chosen: True` on set 1 and drew
    an "in use" tag from it; eleven records and five lines of sfx/README.md said the same thing
    in prose. The board moved to set 3 and every one of them was wrong -- not wrong data, wrong
    ASSERTIONS, which read as authority and are what somebody checks against.

    A RECORD DESCRIBES THE CLIP. How long it is, where it was cut, what it is licensed under --
    facts about the file, true for as long as the file exists. Which cue a player hears is a
    build setting that changes without touching a single byte of audio, and it has one home.

    Falsified by writing "in use", "not in use" or "the board plays" back into a cue's record.
    """
    doc = json.loads((ROOT / "ui" / "board_v2" / "attribution.json").read_text(encoding="utf-8"))
    claim = re.compile(r"in use|actually plays|the board plays|the one shipping", re.I)
    bad = []
    for path, e in sorted(doc["files"].items()):
        if not (path.startswith("sfx/general/") or path in ("sfx/tile.ogg", "sfx/confirm.ogg")):
            continue
        for field in ("role", "measured", "design", "licenceNote"):
            text = e.get(field) or ""
            for m in claim.finditer(text):
                bad.append("%s / %s: ...%s..."
                           % (path.split("/")[-1], field, text[max(0, m.start() - 45):m.end() + 45]))
    assert not bad, (
        "these cue records state which set is live, which CUE_SET already answers:\n  "
        + "\n  ".join(bad))


def test_the_rank_guard_refuses_an_ordinal_it_cannot_read():
    """An ordinal this guard does not know must stop the suite, not become first place.

    THIS IS HERE BECAUSE BOTH BRANCHES WERE DEAD AGAINST THE TREE. No record says "thirtieth",
    so the refusal never ran and a mutation deleting it survived; the table stopped at
    "twentieth", so "twenty-second" fell through its default and the guard reported a claim on
    first place that no record had made. A lookup whose miss means 1 cannot tell absence from
    ignorance, and a corpus that never contains the hard case cannot tell you that.

    Falsified by restoring the silent default, by unlearning the hyphen rule, or by dropping
    the shape list so an unknown ordinal passes as prose.
    """
    assert _ordinal_of("second") == 2
    assert _ordinal_of("thirteenth") == 13
    assert _ordinal_of("twentieth") == 20
    assert _ordinal_of("twenty-second") == 22, "the hyphen rule is gone"
    assert _ordinal_of("thirty-first") == 31
    assert _ordinal_of("quietest") is None, "an ordinary word is not an ordinal"
    assert _ordinal_of("only") is None

    assert _claimed_place("it is the quietest bed", "quietest") == 1
    assert _claimed_place("it is the TWENTY-SECOND quietest bed", "quietest") == 22
    assert _claimed_place("the only quietest reading here", "quietest") == 1, (
        "an ordinary word before the superlative must read as first place, not refuse")
    with pytest.raises(AssertionError) as e:
        _claimed_place("it is the thirtieth quietest bed", "quietest", "some_record")
    assert "thirtieth" in str(e.value) and "some_record" in str(e.value)


def test_the_count_guard_reads_a_dated_count_as_history_and_nothing_else():
    """"the then sixty-three ambient files" is a record of a measurement, not a stale claim.

    AND THE EXEMPTION MUST BE EXACTLY ONE WORD WIDE. Once the two historical sentences in the
    levelling note were marked, no document exercised the live branch any more -- so making the
    exemption unconditional changed no outcome and the mutation survived. The corpus stopped
    being able to tell the two apart, which is the same hole the ordinal had.

    Falsified by exempting every count, by exempting none, or by letting a word other than
    `then` turn the guard off.
    """
    assert _bare_counts("holds seventy-four ambient files today") == [("seventy-four", 74)]
    assert _bare_counts("across the then sixty-three ambient tracks") == [], (
        "a dated reading is being checked against the tree as if it were a claim about now")
    assert _bare_counts("of the ambient files, nine sat low") == [], "not a count at all"
    assert _bare_counts("the previously sixty-three ambient files") == [("sixty-three", 63)], (
        "a word other than `then` exempts a count, so the guard can be switched off by accident")
    both = _bare_counts("the then sixty-three ambient files; seventy-four ambient tracks now")
    assert both == [("seventy-four", 74)], both


def test_every_resource_the_board_can_name_has_a_clip_of_its_own():
    """Three resources, three clips, and the two lists that say so held against each other.

    CUE_FILES AND TITHE_KEYS ARE TWO LISTS OF THE SAME THING and they can drift. The drift is
    silent in the direction that matters: a fourth resource added to the tree with no entry in
    CUE_FILES simply makes no sound when a player names it, because `sfx` answers a cue it does
    not hold by playing nothing -- which is the right behaviour for a typo and the wrong one for
    a resource.

    THE WILDCARD IS NOT ONE OF THEM, for the reason the page gives: pressing the cornucopia names
    no resource, so there is no sound of gaining it and an entry here would be a clip that can
    never play.

    A SLOT IS NAMED OR BORROWED, NEVER BOTH. CUE_FILES is consulted first, so a slot in both
    lists has a loan recorded against it that can never be taken -- a line that reads like an
    arrangement and is dead.

    AND A NAMED CLIP IS NOT A SET CLIP. These are chosen files out of the tree; if one ever
    appeared under `general/<CUE_SET>_<slot>_sfx_vNN.ogg` as well, the build would pass it over
    and say so, and the two would be a question about which is the cue. None does.

    Falsify: add a resource without a sound; name the wildcard; borrow and name the same slot;
    point an entry at a file that is not there.
    """
    gen = _load("board_assets")
    board = _load("generate_action_board_v2")
    resources = set(board.TITHE_KEYS) - {board.TITHE_WILD}
    assert set(gen.CUE_FILES) == resources, (
        "the board can name %s and has a clip for %s, so one of them is silent or unplayable"
        % (sorted(resources), sorted(gen.CUE_FILES)))
    both = set(gen.CUE_FILES) & set(gen.CUE_BORROWS)
    assert not both, (
        "%s is both named and borrowed, and the named clip wins, so the loan is dead" % sorted(both))
    for cue, rel in gen.CUE_FILES.items():
        f = gen.SFX_DIR / rel
        assert f.is_file(), "%s is set to play %s and there is no such file" % (cue, f)
        assert gen.cue_voices(cue) == [], (
            "%s is named as %s and %s also has a take for it, so which one is the cue is now a "
            "question" % (cue, rel, gen.CUE_SET))
        # AND THE BOARD ACTUALLY ASKS FOR IT. A clip named here and left out of the slot list is
        # a file the page never receives.
        assert cue in board.CUE_SLOTS, (
            "%s has a clip and the board does not bundle it, so naming it is silent" % cue)


def test_the_four_seasons_are_named_once_for_the_files_and_the_page():
    """A season's picture is found by its name and drawn under a header that prints that name.

    TWO LISTS OF FOUR WORDS, AND THEY HAVE TO BE THE SAME FOUR. `board_assets.SEASONS` decides
    which filenames are looked for and what the bundled keys are called; the page's
    `SEASON_NAMES` decides what the panel's header says and which key it then asks for. Nothing
    in either file would notice if one of them said "Fall": the bundle would carry
    `season:autumn`, the page would ask for `season:fall`, and the panel would quietly stand on
    its own dark ground forever -- a feature that silently does nothing, which is the hardest
    kind to find.

    AND THE ORDER IS THE GAME'S. Spring opens and each season end turns it to the next, so the
    page indexes this list by the engine's season number: a list in another order would name
    round 14 Summer and paint it with the spring picture, both wrong and agreeing with each
    other.

    Falsify: rename a season on either side; reorder either list; add a fifth.
    """
    assets = _load("board_assets")
    page = TMPL.read_text(encoding="utf-8")
    found = re.search(r"var SEASON_NAMES = \[([^\]]*)\];", page)
    assert found, "the page no longer names the seasons in one list"
    said = [word.strip().strip('"').strip("'") for word in found.group(1).split(",")
            if word.strip()]
    assert [word.lower() for word in said] == list(assets.SEASONS), (
        "the page names the seasons %s and the bundler looks for %s, so a picture that is filed "
        "is never asked for" % (said, list(assets.SEASONS)))
    # AND THE KEY IS THE WORD, on both sides, rather than an index either of them could shift.
    ground = re.search(r'IMAGES\["season:" \+ ([a-zA-Z()]+)\.toLowerCase\(\)\]', page)
    assert ground, (
        "the page no longer looks its season picture up by the word it printed, so the two can "
        "drift apart without the page noticing")


def test_a_season_with_no_picture_filed_is_a_note_and_not_a_hole():
    """None of the four is required, and the board generates without any of them.

    THE PANEL WAS BUILT BEFORE THE ART EXISTS. It reads correctly on its own dark ground, and
    the pictures are something that will arrive one at a time; a bundler that insisted on four
    would mean no board could be generated until an artist delivered the last of them.

    AND WHAT IS MISSING IS NAMED. A season that quietly has no picture looks exactly like a
    season whose picture failed to inline, which is the difference the notes exist to carry.

    Falsify: raise on a missing folder; return silently; demand all four.
    """
    assets = _load("board_assets")
    out, notes = assets.bundled_seasons()
    assert isinstance(out, dict), "the bundler no longer answers with a bundle"
    for key in out:
        assert key.startswith("season:"), "a season bundled itself under %r" % key
        assert out[key].startswith("data:image/"), (
            "%s is not inlined, so the page would ask the filesystem for it" % key)
    missing = [word for word in assets.SEASONS if ("season:" + word) not in out]
    if missing:
        assert any(word in " ".join(notes) for word in missing), (
            "%s has no picture and the build said nothing about it: %s" % (missing, notes))


def test_a_building_with_no_picture_filed_is_a_note_and_not_a_hole():
    """None of the 24 is required, and the board generates without any of them.

    THE CARD WAS BUILT BEFORE THE ART EXISTS, on the seasons' own terms: it reads correctly on
    its own dark ground and the pictures will arrive one at a time. A bundler that insisted on
    them would mean no board could be generated until the last was delivered.

    AND THE BUILDING IS READ OFF THE FILE'S NAME, so the key the page asks for --
    `picture:<id>` -- is one the catalogue holds. A picture filed under a name no building has
    would be bundled and never asked for.

    Falsify: raise on a missing folder; return silently when nothing is bundled; bundle a
    picture under a key the catalogue does not hold.
    """
    assets = _load("board_assets")
    out, notes = assets.bundled_pictures()
    assert isinstance(out, dict), "the bundler no longer answers with a bundle"
    catalogue = {entry["id"] for entry in json.loads(
        (ROOT / "configs" / "buildings.json").read_text(encoding="utf-8"))["catalogue"]}
    for key in out:
        assert key.startswith("picture:") and key[len("picture:"):] in catalogue, (
            "a picture bundled itself as %r, which is no building's card" % key)
        assert out[key].startswith("data:image/"), (
            "%s is not inlined, so the page would ask the filesystem for it" % key)
    if not out:
        assert any("card keeps its own ground" in note for note in notes), (
            "no building has a picture and the build said nothing about it: %s" % notes)
    page = TMPL.read_text(encoding="utf-8")
    assert 'IMAGES["picture:" + b.id]' in page, (
        "the page no longer looks a card's picture up by the key it is bundled under")
    gen = (TOOL / "generate_action_board_v2.py").read_text(encoding="utf-8")
    assert "pictures, picnotes = assets.bundled_pictures()" in gen and "**pictures," in gen, (
        "the generator no longer hands the page the pictures it bundles")
    assert "+ picnotes" in gen, "what the bundler says about a missing picture is not printed"


def test_a_buildings_picture_is_found_by_its_name_and_gated_by_the_record(tmp_path):
    """Falsified by a picture bundled under a key the page never asks for.

    NO PICTURE IS FILED YET, so the test above can only say the bundler copes with none. This
    one files two versions of one building's picture and another building's with no record, in
    a folder of its own, and reads what the bundler makes of them.

    AND A FOLDER WITH NOTHING IN IT SAYS SO, which is not the same branch as no folder at all:
    the folder will exist from the day the first picture is filed and removed again.

    Falsify: key a picture by anything but `picture:<id>`; let an older version win; bundle a
    file the record does not name, or leave it out without saying so; say nothing about a
    folder that holds no picture.
    """
    Image = pytest.importorskip("PIL.Image", reason="Pillow is needed to write a picture")
    assets = _load("board_assets")
    folder = tmp_path / "buildings" / "pictures"
    folder.mkdir(parents=True)
    for name, ink in (("building_mill_picture_v01.webp", (200, 0, 0)),
                      ("building_mill_picture_v02.webp", (0, 200, 0)),
                      ("building_well_picture_v01.webp", (0, 0, 200)),
                      ("notes.txt", None)):
        if ink is None:
            (folder / name).write_text("not a picture", encoding="utf-8")
        else:
            Image.new("RGB", (400, 200), ink).save(folder / name)
    record = tmp_path / "attribution.json"
    record.write_text(json.dumps({"files": {
        "buildings/pictures/building_mill_picture_v01.webp": {},
        "buildings/pictures/building_mill_picture_v02.webp": {}}}), encoding="utf-8")
    real = (assets.PICTURE_DIR, assets.ATTRIB_FILE)
    assets.PICTURE_DIR, assets.ATTRIB_FILE = folder, record
    try:
        out, notes = assets.bundled_pictures()
        newest = assets._inline(folder / "building_mill_picture_v02.webp",
                                assets._season_size(folder / "building_mill_picture_v02.webp"),
                                "WEBP", {"quality": assets.SEASON_WEBP_Q})
        bare = tmp_path / "bare"
        bare.mkdir()
        assets.PICTURE_DIR = bare
        nothing, said = assets.bundled_pictures()
    finally:
        assets.PICTURE_DIR, assets.ATTRIB_FILE = real
    assert nothing == {} and any("card keeps its own ground" in note for note in said), (
        "a folder with no picture in it bundled %s and said %s" % (nothing, said))
    assert sorted(out) == ["picture:mill"], "the bundle is %s" % sorted(out)
    assert out["picture:mill"] == newest, "an older version of the Mill's picture won"
    assert any("building_well_picture_v01.webp" in note and "left out" in note
               for note in notes), (
        "a picture with no attribution entry was left out and not named: %s" % notes)


def test_the_season_stands_behind_the_panel_and_the_scrim_is_the_boards():
    """The picture is ground, and the words are legible because the board says so.

    A PICTURE DARK ENOUGH ON THE LEFT TODAY IS A PICTURE SOMEBODY REPAINTS TOMORROW. If the
    panel's text is readable only because the current spring painting happens to be dim where
    the headings fall, then the first repaint breaks the panel and nothing in this repository
    would catch it. So the darkening belongs to the stylesheet and the art is free to be
    whatever it is.

    AND NO GROUND AT ALL WHEN THERE IS NO PICTURE. The element is built behind a test for one,
    rather than built always and left empty: an empty .rpground would still paint its scrim over
    the panel's own ground, which is a panel that got darker the day the feature shipped and
    nobody could say why.

    Falsify: build the ground unconditionally; drop the scrim; let the picture paint over the
    words by leaving the panel's own children unlifted.
    """
    page = TMPL.read_text(encoding="utf-8")
    # THE HEAD IS WHERE THE GROUND IS BUILT. drawRoundPanel used to draw the whole panel; it
    # picks which of four drawings to use now, and the ground belongs to the one that also
    # carries the title and the corner.
    at = page.index("function drawPanelHead(")
    # THE WHOLE FUNCTION AND NOT A WINDOW OF IT. This read the first 2000 characters, which was
    # a measurement of where the line happened to sit rather than of whether it is there: a
    # paragraph added above it pushed the ground out of the window and failed this guard.
    depth, end = 0, at
    for end in range(page.index("{", at), len(page)):
        if page[end] == "{":
            depth += 1
        elif page[end] == "}":
            depth -= 1
            if depth == 0:
                break
    body = page[at:end + 1]
    assert "var ground = seasonGround();" in body and "if (ground)" in body, (
        "the panel's ground is not built behind a test for a picture:\n%s" % body[:600])
    ground = decls_for(page, ".rpground")
    assert "background-size:cover" in ground.replace(" ", ""), (
        "the picture is fitted rather than contained, so it letterboxes at most widths: %s"
        % ground)
    assert "position:absolute" in ground.replace(" ", "") and "inset:0" in ground.replace(" ", ""), (
        "the ground is not behind the whole panel: %s" % ground)
    scrim = decls_for(page, ".rpground::after")
    assert "linear-gradient" in scrim and "rgba(0,0,0" in scrim.replace(" ", ""), (
        "the panel's legibility is the painting's job rather than the board's: %s" % scrim)
    # AND THE PANEL'S OWN CHILDREN STAND OVER IT. Both are children of .rpanel, so without this
    # the ground paints over the header it was meant to sit behind.
    lifted = [sel for sel in (".rpanel > .rphead", ".rpanel > .rprest", ".rpanel > .rprec")
              if sel in page]
    assert len(lifted) == 3, (
        "the panel's own blocks are not lifted over the ground: %s" % lifted)


def test_no_two_rules_in_this_panel_answer_to_one_name():
    """A class in the round panel is ruled once, because a second rule under the same name wins.

    IT HAS HAPPENED TWICE AND BOTH TIMES IT SHIPPED. `.rpclock` was the season sentence until a
    countdown bar for the Confession Box took the same name, and the sentence became a two-pixel
    bar with its text clipped away. `.rpwho` and `.rpcube` were the record's "whose question it
    is" line until the start player arrived under the same two names, and the start player was
    drawn at the record's size in the record's grey. Same panel, same prefix, later rule, and
    nothing throws: the page sets the text, the browser draws it, and it is simply the wrong
    thing on screen.

    NEITHER WAS CAUGHT BY A GUARD ON THE THING ITSELF, which is why this one is structural. The
    browser guard on the dormant panel asked whether the line was tall enough to be text, and a
    line at 12px is. What catches a collision is looking for the collision.

    BARE CLASS SELECTORS ONLY. `.rpblock` and `.rpblock.quiet` are one rule and its state, which
    is the normal way to dress something; two rules both reading exactly `.rpNAME` are two
    authors who did not know about each other.

    Falsify: give any two things in this panel the same class name.
    """
    page = TMPL.read_text(encoding="utf-8")
    seen: dict = {}
    for found in re.finditer(r"(?m)^\.(rp[A-Za-z0-9]+)\s*\{", page):
        seen.setdefault(found.group(1), []).append(found.start())
    twice = {name: where for name, where in seen.items() if len(where) > 1}
    assert not twice, (
        "these panel classes are ruled more than once, and the later rule is what gets drawn: %s"
        % sorted(twice))
    # AND THE NAMES ARE REALLY IN USE, so this cannot pass by the prefix having been abandoned.
    assert len(seen) >= 12, (
        "only %d classes in this panel are ruled at all, so this guard is looking at the wrong "
        "prefix: %s" % (len(seen), sorted(seen)))


def test_the_two_cubes_in_the_free_column_stand_under_each_other():
    """The seat table's rows and the player board's header both begin with a seat's cube.

    THEY ARE THE SAME CUBE TO THE EYE and the column is read down, so one of them eight pixels
    to the left of the other reads as a mistake nobody can name. The two boxes are the same width
    at the same x and inset their contents by the same padding, so the only thing between the two
    cubes was the table's first-column inset -- a number the board's header had no share in.

    ASKED OF ONE VALUE RATHER THAN OF TWO THAT MATCH. Writing 8px in the second place would line
    them up today and come apart the first time either is retuned, which is the shape of fault
    this repository spends most of its guards on.

    Falsify: write the inset twice; give either box a padding of its own; indent one and not the
    other.
    """
    page = TMPL.read_text(encoding="utf-8")
    assert "--row-inset:" in page, "the row inset no longer has a home"
    for sel in ("#seats th.st-w", "#seats td.st-w", "#mine .pm-h"):
        said = decls_for(page, sel)
        assert "var(--row-inset)" in said, (
            "%s does not take the one inset, so the cubes line up only while two numbers "
            "happen to agree: %s" % (sel, said))
    # ---- AND THE BOXES THEMSELVES START IN THE SAME PLACE, which is the other half of standing
    # under each other: an inset is only shared if what it is measured from is.
    pads = {}
    for sel in ("#seats", "#mine"):
        found = re.search(r"padding:([^;]+)", decls_for(page, sel))
        assert found, "%s has no padding to read" % sel
        parts = found.group(1).split()
        assert len(parts) >= 2, "%s has no side padding to read: %r" % (sel, found.group(1))
        pads[sel] = parts[1]
    assert pads["#seats"] == pads["#mine"], (
        "the seat table insets its contents by %s and the player board by %s, so the two cubes "
        "cannot stand under each other whatever the row inset says"
        % (pads["#seats"], pads["#mine"]))


def test_the_panel_dresses_its_controls_once():
    """The way past the telling and the answers to a question are the same kind of thing.

    IT WAS A WORD AND NOT A CONTROL. The Skip was 11px of grey with a hairline under it, 26 by 12
    pixels, and it was reported as not working -- driven against a served game it does exactly
    what it says, so what was wrong was that it did not look like a thing you press and was hard
    to hit. The panel already had a button: the answers to the Confession Box's question.

    ONE RULE AND NOT TWO THAT MATCH. Dressing it separately to look the same would be two
    paragraphs to keep in step, which is the fault this file spends most of its guards on.

    AND THE ONE THING IT MAY SAY FOR ITSELF IS HOW TALL IT IS, because it stands in the header
    and the answers do not. The header is a fixed height so that the record under it never
    moves; an answer's seven pixels above and below would make the Skip taller than the row it
    sits in. So it states its own vertical room and nothing else -- the face, the size, the
    colour, the ground and the border are the shared rule's -- and it is still a target you can
    hit: the box it was reported at was twelve pixels high.

    Falsify: give the Skip a dress of its own; take it out of the shared rule; cut its box back
    down to a word.
    """
    page = TMPL.read_text(encoding="utf-8")
    shared = [line for line in page.split("\n") if line.startswith(".rpasks button")]
    assert shared, "the panel's answer buttons no longer have a rule"
    assert any(".rpskip" in line for line in shared), (
        "the Skip is not dressed by the rule that dresses the panel's answers: %s" % shared)
    # AND IT HAS NO SECOND DRESS OF ITS OWN BEYOND WHERE IT STANDS. A padding or a font here
    # would be the two paragraphs this is written to prevent.
    # ITS OWN RULE AND NOT THE SHARED ONE, which `.rpskip{` matches at either end of a selector
    # list. Anchored at the start of a line, this finds only the rule written for it alone.
    alone = re.findall(r"(?m)^\.rpskip\{([^}]*)\}", page)
    assert alone, "the Skip has no rule of its own saying where it stands"
    # AND ITS OWN RULE IS THE ONE THAT WINS, which is a question about ORDER. The two rules have
    # the same weight, so whichever is written later decides the padding and the line -- and
    # this one was first written above the shared rule, where it decided nothing: the Skip came
    # out an answer's height, across the header's line, with every assertion below this passing
    # on what the losing rule said.
    own_at = re.search(r"(?m)^\.rpskip\{", page).start()
    shared_at = max(page.index(line) for line in shared)
    assert own_at > shared_at, (
        "the Skip's own rule is written before the rule it shares with the answers, so the "
        "shared padding and line height win and the Skip is as tall as an answer")
    for worn in ("font-size", "font-family", "color", "border", "background"):
        assert worn not in " ".join(alone), (
            "the Skip writes its own %s, so it and the answers are two dresses: %s"
            % (worn, alone))
    # AND ITS BOX IS STILL A BOX. Its line, its own room above and below and the shared rule's
    # border come to at least twenty, which is the height the answers had when this was written
    # to make the Skip match them.
    line = re.search(r"line-height:(\d+)px", " ".join(alone))
    room = re.search(r"padding:(\d+)px (\d+)px", " ".join(alone))
    assert line and room, (
        "the Skip does not state its own height in pixels, so how tall it is depends on the "
        "face: %s" % alone)
    tall = int(line.group(1)) + 2 * int(room.group(1)) + 2
    assert tall >= 20, "the Skip's box is %dpx tall, which is a word and not a control" % tall
    assert int(room.group(2)) >= 6, (
        "the Skip has %spx either side of its word, which is not a target" % room.group(2))
    # AND TALLER THAN THE SENTENCE IT STANDS BESIDE, which is what a box is and a word is not.
    # tests/test_round_end_panel_fits.py asks the same of the rendered page, in a browser CI does
    # not have; this asks it of the two rules, which CI can read.
    beside = re.search(r"(?m)^\.rpwhen\{[^}]*?line-height:(\d+)px", page)
    assert beside and tall > int(beside.group(1)), (
        "the Skip's box is %dpx tall and the sentence beside it is %s, so it reads as a word "
        "with a border" % (tall, beside and beside.group(1)))
    head = re.search(r"(?m)^\.rphead\{[^}]*?height:(\d+)px", page)
    assert head and tall <= int(head.group(1)), (
        "the Skip is %dpx tall in a header of %s, so it pushes the record down when it arrives"
        % (tall, head and head.group(1)))
