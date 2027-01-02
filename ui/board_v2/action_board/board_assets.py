#!/usr/bin/env python3
"""The board's assets: the pictures, the sounds, the wording and the record that gates them.

WHAT THIS IS. Every file the action board inlines comes through here. The art walk over
duty_actions/, the wax seals, the four tithe resources, the control marks, the cue clips and the
ambient beds; the duty and control wording out of duty_text.json; the save-and-record plumbing
the labs share, and the little server their save buttons write through. generate_action_board_v2
imports it as `assets` and so do the canvas check, the duty art lab, both sfx tools and
file_seals.

IT USED TO BUILD A PAGE, AND THAT IS WHERE THE NAME CAME FROM. This was
generate_action_board.py, the v1 action board: a 1,489-line template and five functions that
filled it. The v2 board replaced it and the two ran side by side for a release, with v2 importing
this one for every piece of data bundling -- which is how a page builder came to be the asset
library for the whole tree. v1 has been deleted; its template, its build, its command line and
the five functions that served only it went with it. What is left never belonged to that page,
so it is named for what it does.

WHAT DID NOT GO: wheel_svg() and recolour(), which look like v1's and are not. The canvas check
draws the real duty wheel by calling them here, which is a vendored asset being read like any
other, and the deletion found that out the hard way.

THE RECORD GATES THE ART, which is the rule worth stating twice. bundled_art() walks
duty_actions/ and takes the newest file for each duty and slot -- but only a file attribution.json
has an entry for. A file with no record is left out and NAMED on stderr rather than guessed into
place. This tree does not ship a picture nobody can say where it came from, and that means a slot
can be filled without any tool: drop the file in, add its record, re-run the build.
"""
from __future__ import annotations

import base64
import io
import json
import pathlib
import re
import sys
import urllib.parse
import webbrowser

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import geometry as G                                                    # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
BOARD = HERE.parent
ROOT = BOARD.parents[1]
TEXT_FILE = BOARD / "duty_text.json"
ATTRIB_FILE = BOARD / "attribution.json"
ART_DIR = BOARD / "duty_actions"
NAME_DIR = BOARD / "duty_names"
FONT_DIR = BOARD / "fonts"
SFX_DIR = BOARD / "sfx"
BACKDROP_DIR = BOARD / "backdrop"
CONTROL_DIR = BOARD / "controls" / "icons"
ENGRAVING_DIR = BOARD / "buildings" / "engravings"
PICTURE_DIR = BOARD / "buildings" / "pictures"
SEASON_DIR = BOARD / "seasons"
MANIFEST = BOARD / "metadata" / "action_board.json"

# A duty's marks live under its own folder, beside the pictures of its actions, because they are
# two drawings OF THE SAME ACTION and splitting them would make a slot's art and a slot's mark two
# things to keep in step. The fallback below is the tree as it stood when `seals` was the only kind
# of mark there was; what the tree actually has is attribution.json's business.
MARK_SUBDIR = "seals"

# WHICH OF THE BENCH'S GENERAL CUE SETS THE BOARD PLAYS, and which of its slots it uses. The sets
# live in sfx/general/ as `<set>_<slot>_sfx_vNN.ogg` and the bench auditions them whole, because
# what makes a set work is how its clips sit against each other rather than any one of them.
#
# NAMED, NOT SPELLED OUT. The bench learned this the hard way: writing a filename here freezes a
# slot at whatever version existed the day it was typed, so filing a v02 produces a file nobody
# reads. The stem is built from these two and resolved to the highest version on disk.
#
# AND THE BENCH READS THIS RATHER THAN KEEPING ITS OWN COPY. It draws an "in use" tag on one set,
# which was a hardcoded `chosen: True` sitting on set 1 — a second answer to a question this
# constant already answers, and one that would have gone on claiming set 1 was in use from the
# moment this line changed.
CUE_SET = "set3"
# NO HOVER, BY CHOICE AND NOT BY ABSENCE -- set 3 has a hover clip and the board does not play it.
# A cue on hover means the ribbon makes a noise while the pointer merely crosses it, and the
# board already answers a hover with light. Selecting and confirming are the two moments a player
# does something. The bed prefetch still rides on hover; that is a fetch, not a sound.
#
# AND THIS IS v1'S LIST, NOT THE SET'S. A board asks for the cues it plays; v2 asks for one
# more. bundled_sfx takes the list so that stays true in both directions -- a slot v1 never
# plays does not ride along in v1's page, and v2 does not have to inline a clip by hand.
CUE_SLOTS = ("select", "confirm")

# A SLOT MAY BORROW A CLIP WHILE IT WAITS FOR ITS OWN, and the lender is a FILE rather than
# another slot.
#
# `place` -- v2's, for an acolyte landing, which during an automatic sow is once every half
# second -- wants a footfall. Set 3 has no such clip: it has a tick, a select and a confirm,
# all cut from one track, and borrowing the select would make a placement sound exactly like
# pressing something, which is the thing a cue of its own exists to avoid.
#
# SO IT BORROWS SET 1'S, which is `sfx/tile.ogg` -- the Kenney click, 70 ms and dry, sitting
# at the root because set 1 predates the general/ layout. Chosen by ear at the bench and
# asked for by name: it is a different sound from anything set 3 plays, which is the whole
# point, and it is a placeholder for a footfall rather than a decision about one.
#
# AND IT STOPS BORROWING BY ITSELF. Drop a `<CUE_SET>_place_sfx_vNN.ogg` into sfx/general and
# cue_file finds it first, the borrow never runs, and nothing here needs editing. The build
# says which cues are borrowed every time it runs, so a loan cannot quietly become the
# arrangement. A path that is not there is refused rather than ignored, because a silent
# cue and a missing one look identical from the page.
CUE_BORROWS = {"place": "tile.ogg"}

# A SLOT WHOSE CLIP IS A NAMED FILE BY CHOICE, which is a different thing from the loan above and
# has to be said differently or the build would report a decision as a shortage.
#
# THE THREE RESOURCE CUES ARE THE CASE. Naming wheat, stone or silver is the one press on this
# board that says WHICH resource -- the tithe counter on a tile, and Taxation's two steps -- and
# the sound of it should be that resource rather than the generic select click. The clips were
# chosen at the sound bench by ear, by name, out of what the tree already holds. None of them is
# a set clip and none of them is waiting to become one: `cue_voices` would never find them, and a
# `set3_wheat_sfx_vNN.ogg` appearing later should NOT quietly take the cue over. So this is
# consulted FIRST and a set clip of the same name is passed over and said out loud, which is the
# opposite of CUE_BORROWS' arrangement: a borrow ends by itself the day the set can answer, and a
# choice does not.
#
# AND THE TWO FROM misc/ ARE PLAYED ON PURPOSE. misc/ is where this tree keeps a clip found before
# there was anywhere to put it; `tithe/stone_sfx_v01.ogg` and `tithe/silver_sfx_v02.ogg` hold the
# slots these two take over and stay on disk. That is a judgement about which sound suits the
# gesture and not a filing accident, so the records of all four say which is played and which is
# kept, and sfx/attribution.json is where that is recorded rather than here.
CUE_FILES = {
    "wheat": "tithe/wheat_sfx_v02.ogg",
    "stone": "misc/rock_dropping_sfx_v01.ogg",
    "silver": "misc/many_coins_sfx_v01.ogg",
}

# WHERE A BED'S PLAYBACK ENTERS ITS CLIP. "start" begins every bed at 0; "random" begins each at
# a random point in its own length.
#
# IT WAS "random" AND UNCONDITIONAL, AND THAT WAS WRONG IN A WAY WORTH WRITING DOWN. The reason
# for it was real -- started at 0 every time, Produce Stone's owl calls exactly 20.4 s after every
# selection and the quarry becomes a recording you have heard. But a bed is not always a texture.
# `door_close` is one door in 36 seconds of silence, at 2.997 s; `distant_rooster` is a rooster at
# 1.975 s. A uniform random entry misses those 92% and 94% of the time, so the two tracks whose
# whole job is to sound at the start of a scene were the two least likely to sound at all.
#
# A ONE-SHOT IGNORES THIS WHATEVER IT SAYS, and the page enforces that rather than trusting this
# constant to be set sensibly: a non-looping clip entered halfway is a clip you miss, which is not
# a variation on anything. The setting is only ever a choice about looping beds.
BED_START = "start"


def loop_of(entry: dict | None) -> bool:
    """Whether one bed loops, by its attribution record. ABSENT MEANS LOOPING.

    A FUNCTION FOR ONE `.get` BECAUSE THE DEFAULT IS THE WHOLE RULE. Written inline it was
    `loops.get(rel, True)` in one place and `e.get("loop", True)` in another, and a mutation
    flipping either to False survived every test -- not because the tests were weak but because
    every bed in the tree has a record, so the default never ran. A rule that cannot be reached
    cannot be checked; pulled out here it can be asked directly with nothing filed at all.
    """
    return bool((entry or {}).get("loop", True))


def mark_folders() -> tuple:
    """The folders a duty's tile mark may live in, per attribution.json.

    THERE USED TO BE ONE AND ITS NAME WAS TYPED IN BOTH TOOLS THAT READ THIS TREE. Then a mark arrived that was not
    a wax disc -- a cut-out icon, with no wax, no colour code and nothing to take -- and filing it
    under `seals` would have made the tree say a thing that is not true. It got `icons`, and the
    list of folders to look in went where the other shared facts about this tree already live,
    because the last time a folder name was learned by one tool and not the others the layout lab
    drew a 78px seal as a 590 x 295 action card.
    """
    try:
        got = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("markFolders")
    except Exception:
        got = None
    return tuple(got) if got else (MARK_SUBDIR,)


def non_slot_folders() -> tuple:
    """Folder names under a duty that are NOT one of its actions, per attribution.json.

    THE SKIP IS A SHARED FACT AND SO IS THE LIST ABOVE, and they are still two facts. A mark
    folder is one a mark lives in; a non-slot folder is one that is not an action, which also
    covers `masters`. Every mark folder has to be in here, and a test says so rather than this
    deriving it, because the day something is skipped that holds no mark, deriving breaks.
    Three tools walk this tree. Each carried its own copy of the word "masters", so when `seals`
    appeared only this one was taught about it -- and the layout lab went on to draw a wax
    seal of 78 pixels as Clerical`s 590 x 295 action card. The fallback is the tree as it
    stood before the key existed.
    """
    try:
        got = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("nonSlotFolders")
    except Exception:
        got = None
    return tuple(got) if got else ("masters",) + mark_folders()


def image_suffixes() -> tuple:
    """Extensions an image in this tree may carry, per attribution.json.

    The shipped prints are WebP and the masters are PNG, and three generators plus the tests
    all have to look for both. The list went into attribution.json for the same reason
    nonSlotFolders did: four copies of one fact is four chances to teach three of them.
    """
    try:
        got = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("imageSuffixes")
    except Exception:
        got = None
    return tuple(got) if got else (".png", ".webp")


def images_under(folder: pathlib.Path, deep: bool = True) -> list:
    """Every image under a folder, newest-last by name, whatever it is encoded as."""
    want = set(image_suffixes())
    found = folder.rglob("*") if deep else folder.glob("*")
    return sorted((f for f in found if f.suffix.lower() in want), key=lambda f: f.as_posix())

BUILD_VERSION = "0.1"

# A view, not the asset. Twice the card is 1180 x 590, which is retina on the board and about
# 58 KB a picture instead of 1.2 MB -- the whole page stays near a megabyte with all fourteen in
# it. The cutter, the manifest and the attribution record all still point at the full file.
ART_SCALE = 2
ART_JPEG_Q = 82

# =================================================================================================
# WHICH KEYS THE SAVE WRITES, AND INTO WHAT.
#
# Handed to the page as well as used here, because the button has two paths -- POST to this
# generator when it is serving, download when the page was opened as a file -- and they have to
# write the same keys into the same documents. The placement sheet learned this the hard way:
# its offline path once wrote the wire payload under the name of the placement file, a shape that
# file never has. tests/action_board/test_board_assets.py pins the two against this list.
MANIFEST_KEYS = ("art", "seals", "acolytes", "city", "selected")
# What one new picture carries when it is posted. The BYTES ARE THE ORIGINAL, never the
# downscaled copy the page is displaying -- see the note on imageFromFile in the template. A save
# that posted what it was showing would quietly replace 1120 x 560 masters with 590 x 295 JPEGs.
# WHAT THE PAGE MAY SEND, and separately what it must. `folder` is needed only for a slot that
# has never held a picture, and `brief` is what makes the record mean anything -- but a save
# without one should land and say so, not be refused.
IMAGE_KEYS = ("kind", "duty", "slot", "filename", "bytes", "folder", "brief")
IMAGE_REQUIRED = ("kind", "duty", "slot", "filename", "bytes")
SAVE_KEYS = {"manifest": list(MANIFEST_KEYS), "image": list(IMAGE_KEYS),
             "manifestFile": str(MANIFEST.relative_to(ROOT)) if ROOT in MANIFEST.parents
                             else "ui/board_v2/metadata/action_board.json"}

WHEEL_PALETTE = {
    "#efe3c8": "#3a3d45",   # face   -> the board's segment slate
    "#e8dcc0": "#23262b",   # centre -> its darker hub
    "#17130d": "#2b2e34",   # ground -> its base ellipse, hidden by default
}




def duty_text() -> dict:
    """What each action is called and what it does. One file owns this; nothing here restates it."""
    if not TEXT_FILE.is_file():
        raise SystemExit("duty_text.json is not at %s -- the board has nothing to print" % TEXT_FILE)
    d = json.loads(TEXT_FILE.read_text(encoding="utf-8"))["duties"]
    missing = [s for s, _n, _deg in G.DUTIES if s not in d]
    if missing:
        raise SystemExit("duty_text.json has no wording for %s" % ", ".join(missing))
    return d


def control_text() -> dict:
    """What every control the board presses is called. The same file owns this too.

    THE PAGE HAD THEM TYPED INTO IT -- a `labels` object in drawMarks(), "Show Map", "Hire
    Building", "Confirm" -- which was the exact fault duty_text.json exists to end, written out
    again for a new object. The icon lab needed the same strings for its card titles the moment
    the masters were filed, and two copies would have disagreed the first time a control was
    renamed. They are in duty_text.json's `controls` block now and both readers read it.

    AND IT IS NOT ONE PER MARK ANY MORE. Hiring is pressed in the building frame rather than in
    the control row, so its wording is still wanted with no mark to hang it on -- the frame
    reads it for the press's title exactly as the row reads a mark's. ICON_KEYS is the list of
    controls the board draws, marks and otherwise, and geometry.py owns it.

    REFUSES RATHER THAN FALLING BACK. A mark whose name is missing would draw with no title and
    nothing would say so -- the emblem is the same either way, so the loss is invisible on the
    board and only shows in a screen reader or a tooltip nobody checks.
    """
    if not TEXT_FILE.is_file():
        raise SystemExit("duty_text.json is not at %s -- the board has nothing to print" % TEXT_FILE)
    d = json.loads(TEXT_FILE.read_text(encoding="utf-8")).get("controls", {})
    missing = [k for k in G.CONTROL_NAMES if not (d.get(k) or {}).get("name")]
    if missing:
        raise SystemExit("duty_text.json's controls block has no name for %s"
                         % ", ".join(missing))
    return {k: {"name": d[k]["name"], "shortLabel": d[k].get("shortLabel", "")}
            for k in G.CONTROL_NAMES}


def activity_text(ids) -> dict:
    """What each of the six Special Activity spaces is called. The same file owns this too.

    THE KEYS ARE HANDED IN RATHER THAN LISTED HERE, which is the one difference from
    control_text. The controls are the board's own and geometry names them; the six spaces are
    the ENGINE's -- SPECIAL_ACTIVITY_IDS -- and their ORDER is the row they are drawn in, so a
    list typed here would be a second copy of something that can be renamed and reordered
    upstream. This module must not import the engine either: it is read in the lane that runs on
    whatever Python a laptop has. So the recording carries the ids, the caller passes them, and
    this answers with the wording for exactly those, in exactly that order.

    AND THE WORDING CARRIES NO MAGNITUDE. duty_enhancements.py already states each boost's
    effect -- "+1 piety" -- so a number here would be a second owner of it; see the
    `activitiesNote` in duty_text.json, which says so at length.

    REFUSES RATHER THAN FALLING BACK. A box with no name draws as an empty box and nothing says
    so, which is the same invisible loss control_text refuses for the same reason.
    """
    if not TEXT_FILE.is_file():
        raise SystemExit("duty_text.json is not at %s -- the board has nothing to print" % TEXT_FILE)
    d = json.loads(TEXT_FILE.read_text(encoding="utf-8")).get("activities", {})
    wanted = [str(key) for key in ids]
    if not wanted:
        raise SystemExit("no Special Activity ids were handed to activity_text, so the six "
                         "boxes would be drawn with no names at all")
    missing = [k for k in wanted if not (d.get(k) or {}).get("name")]
    if missing:
        raise SystemExit("duty_text.json's activities block has no name for %s"
                         % ", ".join(missing))
    spare = sorted(set(d) - set(wanted))
    if spare:
        raise SystemExit(
            "duty_text.json's activities block names %s, which the engine's own list does not "
            "-- a space has been renamed or removed upstream and the wording has not followed"
            % ", ".join(spare))
    return {k: {"name": d[k]["name"], "shortLabel": d[k].get("shortLabel", "")}
            for k in wanted}


def slot_of(rel: str, entry: dict) -> str | None:
    """Which slot a recorded file belongs in: left, right, master, or nothing.

    The same three routes the layout lab uses, in the same order -- an explicit `slot`, then
    `_left`/`_right` in the filename, the naming crop_duty_master.py left behind before it was
    retired -- the convention outlived the script and every card still follows it -- then the word LEFT or
    RIGHT in the record's prose, which is where the older entries say it. The folder cannot
    decide it: `gain_piety` is Clerical's actionA and `gain_coins` its actionB, which
    alphabetically is backwards.
    """
    slot = entry.get("slot")
    if slot in ("left", "right", "master"):
        return slot
    name = rel.rsplit("/", 1)[-1].lower()
    if "_left" in name:
        return "left"
    if "_right" in name:
        return "right"
    role = (entry.get("role", "") or "") + " " + (entry.get("notes", "") or "")
    if re.search(r"\bLEFT\b|left action", role):
        return "left"
    if re.search(r"\bRIGHT\b|right action", role):
        return "right"
    if "master" in role.lower():
        return "master"
    return None


def _inline(path: pathlib.Path, size: tuple | None, fmt: str = "JPEG",
            extra: dict | None = None) -> str:
    """`extra` is for a format whose default would damage the file.

    WEBP DEFAULTS TO LOSSY AT QUALITY 80, which is right for a photograph and wrong for a mask:
    the building engravings carry their whole drawing in the alpha channel, and a lossy pass
    there frays every edge the board then paints an owner's colour through.
    """
    from PIL import Image
    im = Image.open(path)
    im = im.convert("RGB") if fmt == "JPEG" else im.convert("RGBA")
    if size:
        im = im.resize(size, Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, fmt, **({"quality": ART_JPEG_Q, "optimize": True} if fmt == "JPEG"
                         else dict({"optimize": True}, **(extra or {}))))
    return "data:image/%s;base64,%s" % (fmt.lower() if fmt != "JPEG" else "jpeg",
                                        base64.b64encode(buf.getvalue()).decode("ascii"))


def bundled_art() -> tuple[dict, dict, list]:
    """The newest recorded picture for each duty and slot, inlined at twice the card.

    Missing Pillow or a missing tree is reported rather than fatal: this is still a board
    without pictures, and a page that quietly opened empty is the thing the notes exist to stop.
    """
    notes: list = []
    try:
        import PIL  # noqa: F401
    except ImportError:
        return {}, {}, ["Pillow is not installed, so no artwork is built in. "
                        "pip install pillow, then re-run."]
    if not ART_DIR.is_dir():
        return {}, {}, ["no duty_actions/ folder at %s, so no artwork is built in" % ART_DIR]

    placed: dict = {}
    if ATTRIB_FILE.is_file():
        rec = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
        for path, e in rec.items():
            if path.startswith("duty_actions/"):
                placed[path[len("duty_actions/"):]] = slot_of(path[len("duty_actions/"):], e)

    side_to_slot = {"left": "actionA", "right": "actionB"}
    skip = non_slot_folders()
    images: dict = {}
    by_duty: dict = {}
    for slug, _name, _deg in G.DUTIES:
        folder = ART_DIR / slug
        if not folder.is_dir():
            continue
        newest: dict = {}
        for f in images_under(folder):
            # The seals live under the same duty folder and are a different kind of picture, so
            # they are walked by bundled_seals and skipped here. Without this they would arrive
            # recorded as left and right and be inlined as card art -- a 78px wax seal stretched
            # across 590 x 295, which is a thing a test should not have to catch.
            if set(f.relative_to(folder).parts) & set(skip):
                continue
            rel = f.relative_to(ART_DIR).as_posix()
            side = placed.get(rel)
            if side is None and f.parent.name == "masters":
                side = "master"
            if side not in ("left", "right"):
                if side is None:
                    notes.append("%s: no slot recorded, left out" % rel)
                continue
            newest[side] = f                      # sorted ascending, so _v03 beats _v02
        for side, f in newest.items():
            key = "art:%s:%s" % (slug, side_to_slot[side])
            images[key] = _inline(f, (G.ART_W * ART_SCALE, G.ART_H * ART_SCALE))
            by_duty.setdefault(slug, {})[side_to_slot[side]] = [key, f.name]
    return images, by_duty, notes


def bundled_seals() -> tuple[dict, dict, list]:
    """The newest recorded wax seal for each duty and slot, inlined at twice its drawn size.

    THE RECORD GATES THE SEAL, exactly as it gates the card art: a PNG that nobody wrote down is
    a PNG nobody can say where it came from, and the board would rather draw its dashed
    placeholder than show one. `masters/` holds the untouched originals and is recorded as such,
    so the same test keeps them off the board.

    SAME VOCABULARY AS THE ART -- left and right, not actionA and actionB. One slot has one name
    in the records whichever kind of picture is being talked about, and `record()` already maps
    the page's actionA onto it.
    """
    notes: list = []
    try:
        import PIL  # noqa: F401
    except ImportError:
        return {}, {}, []                       # bundled_art has already said why
    if not ART_DIR.is_dir():
        return {}, {}, []

    placed: dict = {}
    grounds: dict = {}
    if ATTRIB_FILE.is_file():
        rec = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
        for path, e in rec.items():
            if path.startswith("duty_actions/"):
                rel = path[len("duty_actions/"):]
                placed[rel] = slot_of(rel, e)
                grounds[rel] = ground_of(path, e)

    side_to_slot = {"left": "actionA", "right": "actionB"}
    images: dict = {}
    by_duty: dict = {}
    for slug, _name, _deg in G.DUTIES:
        # THE LATER KIND WINS, AND THE HIGHER NUMBER WINS WITHIN A KIND. Two rules, because a
        # version counts up inside one lineage and nothing else.
        #
        # This was one rule and it was wrong twice. First it sorted filenames, which put
        # `..._icon_v04` before `..._seal_v03` on the letter i. Then it took the highest version
        # across every folder -- which is right inside `seals`, and nonsense between `seals` and
        # `icons`: a brand new icon arrives at v01 and loses to a wax disc on its second
        # generation, so eleven slots silently went on drawing seals with their icons sitting
        # right there. A seal's v02 and an icon's v01 are two unrelated counters.
        #
        # WHICH KIND WINS IS A CHOICE, not something the files can answer, so attribution.json's
        # `markFolders` is read in order and the last one that has a mark for a slot takes it.
        newest: dict = {}
        for sub_dir in mark_folders():
            here: dict = {}
            folder = ART_DIR / slug / sub_dir
            if not folder.is_dir():
                continue
            for f in images_under(folder):
                rel = f.relative_to(ART_DIR).as_posix()
                side = placed.get(rel)
                if side not in ("left", "right"):
                    if side is None:
                        notes.append("%s: no slot recorded, left out" % rel)
                    continue
                if side not in here or version_of(f) > version_of(here[side]):
                    here[side] = f
            newest.update(here)
        for side, f in newest.items():
            key = "seal:%s:%s" % (slug, side_to_slot[side])
            images[key] = _inline(f, (G.SEAL * 2, G.SEAL * 2), "PNG")
            rel = f.relative_to(ART_DIR).as_posix()
            by_duty.setdefault(slug, {})[side_to_slot[side]] = [
                key, f.name, grounds.get(rel, "own")]
    return images, by_duty, notes


GROUNDS = ("own", "board")


def ground_of(where: str, entry: dict) -> str:
    """Whose ground this mark is drawn on: its own, or the board's.

    A wax disc is a thing you could pick up. It carries its ground with it, and dropped on the
    tile it sits on the black like an object. An emblem cut out on transparency carries none, and
    the board has to put something behind it or it floats on nothing.

    WHICH IT IS CANNOT BE MEASURED OFF THE FILE, and the first version of this tried. It looked
    for a real alpha channel and called all forty-three marks cut-outs, because a round disc in a
    square file is a fifth clear at the corners. Asking harder does not help: of the two cut-outs
    the board now draws, one is opaque across 95% of its inner circle and the other across 56%,
    with every wax disc in the tree sitting between those two numbers. The silhouette does not
    know what the picture means.

    SO THE RECORD SAYS IT, in the same breath as it says which slot the seal is for, and `own` is
    the default because that is what every seal in the tree was until these two. An unknown value
    stops the build rather than defaulting: `Board` for `board` would mean a mark drawn on
    nothing, silently, and the only symptom would be a seal that looked wrong on the tile.
    """
    g = entry.get("ground", "own")
    if g not in GROUNDS:
        raise SystemExit("attribution.json gives %s a ground of %r, and a ground is %s"
                         % (where, g, " or ".join(GROUNDS)))
    return g


# bundled_tokens() IS GONE WITH THE THREE RESOURCES. It loaded each of wheat, stone and silver in
# BOTH treatments -- `seal_*`, a grey wax seal, and `token_*`, a coin -- because the board's rule
# is that a seal is something you can TAKE and its colour says which kind, so the Tithe drew
# seals while the coins stayed loaded as a one-line swap. Nothing in the Tithe is drawn now.
#
# tokens/resources/ IS UNTOUCHED ON DISK, and so is its README. The art is not the thing that was
# removed -- the arrangement was -- and a resource still has to look like something the moment it
# is owned rather than on offer. This build simply no longer inlines it.

def bundled_controls() -> tuple[dict, list]:
    """The three marks in the controls column, at twice the size they are drawn.

    THE RECORD GATES THESE TOO, by the same rule as every other picture on this board: a file with
    no attribution entry is left out and NAMED rather than guessed into a slot. That rule is what
    lets the twelve empty duty slots be filled without this tool, and a control is not an exception
    to it just because there are only three.

    NEWEST VERSION WINS, as it does for the backdrop. `control_<key>_icon_vNN.webp`, highest NN,
    so replacing a mark is adding a file rather than overwriting one and orphaning its sha256.

    AT 2x AND NOT AT 1x, which is the same bargain the Tithe's resources strike: the board draws a
    control at G.MARK and a retina screen asks for twice that. Resampled here rather than in the
    page, because a browser scaling a 1090-square down to 68 does it once per paint and this does
    it once per build.

    WHAT IS MISSING IS SAID OUT LOUD AND THE BOARD STILL DRAWS. A control with no cut yet falls
    back to Allocation's mark in the page, which is what it has been doing since the column was
    built; a column that refused to draw would be a worse answer than a column wearing the wrong
    emblem, because the wrong emblem is visibly wrong and an empty column looks finished.
    """
    notes: list = []
    out: dict = {}
    if not CONTROL_DIR.is_dir():
        return out, ["no controls/icons/ at %s, so the controls column keeps its placeholder"
                     % CONTROL_DIR]
    rec = {}
    if ATTRIB_FILE.is_file():
        rec = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = image_suffixes()
    # EVERY MARK THE COLUMN DRAWS. There were two lists while there were two boards, and
    # bundling by the shorter one left the fourth cut on disk with the column drawing
    # Allocation's mark over it -- a picture that exists and is not used being the harder of the
    # two faults to see.
    # EVERY CUT THE BOARD NEEDS, NOT ONE PER MARK. Hiring is pressed in the building frame now
    # and has no mark to hang its cut on; the single undo wears a cut named after a mark that
    # has gone. geometry.py owns that list so this does not keep a second rule about it.
    for key in G.ICON_KEYS:
        found = sorted(f for f in CONTROL_DIR.glob("control_%s_icon_v*" % key)
                       if f.is_file() and f.suffix.lower() in want)
        if not found:
            notes.append("no cut for the %s mark, so it draws the placeholder" % key)
            continue
        f = found[-1]
        rel = "controls/icons/%s" % f.name
        if rel not in rec:
            notes.append("%s: no attribution entry, left out" % rel)
            continue
        out["control:%s" % key] = _inline(f, (G.MARK * 2, G.MARK * 2), "PNG")
    return out, notes



def bundled_engravings() -> tuple[dict, list]:
    """One mask per building, inlined at the size it was filed rather than at twice the board.

    A MASK IS NOT A PICTURE AND IS NOT RESIZED HERE. The board paints it through a CSS mask at
    90 x 58 and the files are 256 wide, which is nearly three times that -- enough for a 2x
    screen with room to spare. Resizing to an exact box would also be the one place that could
    distort them, because a site's box and the drawing's own 3:2 are not the same shape; the
    stylesheet contains them instead.

    LOSSLESS, FOR THE REASON `_inline`'s `extra` exists. The whole drawing is in the alpha
    channel; a lossy pass frays every edge the owner's colour is then painted through.

    THE RECORD GATES THESE AS IT GATES EVERY OTHER CUT. A file with no attribution entry is left
    out and NAMED, so a building that silently lost its engraving is a note rather than a hole.
    """
    notes: list = []
    out: dict = {}
    try:
        import PIL  # noqa: F401
    except ImportError:
        return {}, ["Pillow is not installed, so no building engravings are built in."]
    if not ENGRAVING_DIR.is_dir():
        return {}, ["no buildings/engravings/ folder at %s, so the sites draw nothing"
                    % ENGRAVING_DIR]
    rec: dict = {}
    if ATTRIB_FILE.is_file():
        rec = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = image_suffixes()
    # EVERY CUT ON DISK, AND THE BUILDING IS READ OFF THE NAME. The board draws whichever twelve
    # a recording deals, and which twelve that is changes with the scenario -- so the bundle is
    # the catalogue rather than the deal, and a recording that deals a building nobody has drawn
    # yet gets a site with no picture rather than a missing site.
    found: dict = {}
    for f in sorted(ENGRAVING_DIR.glob("building_*_engraving_v*")):
        if not f.is_file() or f.suffix.lower() not in want:
            continue
        key = f.name[len("building_"):f.name.index("_engraving_v")]
        found[key] = f                       # sorted ascending, so _v03 beats _v02
    for key, f in sorted(found.items()):
        rel = "buildings/engravings/%s" % f.name
        if rel not in rec:
            notes.append("%s: no attribution entry, left out" % rel)
            continue
        out["engraving:%s" % key] = _inline(f, None, "WEBP", {"lossless": True})
    if not out:
        notes.append("no building engravings were bundled, so every site draws an empty box")
    return out, notes

# THE FOUR THE GAME HAS, IN THE ORDER IT PLAYS THEM. Spring opens, and each season end turns it
# to the next; there is no fifth, because the fourth season end is also the end of the game. The
# board numbers them 1 to 4 and this is the only place those numbers become words.
SEASONS = ("spring", "summer", "autumn", "winter")
# TWICE THE PANEL'S HEIGHT, because the panel is drawn at one size and read on screens that are
# not. The width is whatever the picture's own proportions make it, capped, because the panel's
# width is the free column's and that changes with the window -- so the page contains it with
# `cover` and a picture cut to a shape far from the panel's will lose its edges to the crop.
SEASON_BOX_H = G.PANEL_H * 2
SEASON_MAX_W = 1400
SEASON_WEBP_Q = 70


def bundled_seasons() -> tuple[dict, list]:
    """One picture per season, to stand behind the round panel.

    NONE OF THEM IS REQUIRED AND THE PANEL IS WHOLE WITHOUT THEM. The panel was built before any
    of this art existed and reads correctly on its own dark ground; a season with no picture
    filed simply has no picture, and the page draws the ground it always drew. That is why this
    returns what it finds instead of insisting on four -- the alternative is a board that cannot
    be generated until an artist has delivered the last of them.

    LOSSY, WHICH THE ENGRAVINGS ARE NOT. Those are masks whose
    whole shape is the alpha channel, and a lossy pass frays every edge. This is a painting seen
    through a scrim at the back of a panel, which is what WEBP's lossy mode is for, and four of
    them inlined losslessly would be the largest thing the page carries by a wide margin.

    THE NEWEST VERSION WINS, by the sort the engravings use:
    `seasons/season_autumn_v02.webp` supersedes v01 by being filed, with nothing here to edit.

    AND THE RECORD GATES THESE AS IT GATES EVERY OTHER CUT. A file with no attribution entry is
    left out and NAMED, so a season that silently lost its picture is a note rather than a hole.
    """
    notes: list = []
    # WHICHEVER OF THE FOUR HAS NO PICTURE IS NAMED, and that has to be true of the branches
    # that find nothing at all as well. A build that said only "no seasons/ folder" left a
    # reader to work out which seasons that cost, which is the same silence the notes exist to
    # break: the four are named here however the bundle came up empty.
    def without(reason: str) -> list:
        return ["%s, so the round panel keeps its own ground in %s"
                % (reason, ", ".join(SEASONS))]

    try:
        import PIL  # noqa: F401
    except ImportError:
        return {}, without("Pillow is not installed, so no season pictures are built in")
    if not SEASON_DIR.is_dir():
        return {}, without("no seasons/ folder at %s" % SEASON_DIR)
    rec: dict = {}
    if ATTRIB_FILE.is_file():
        rec = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = image_suffixes()
    out: dict = {}
    for season in SEASONS:
        found = [f for f in sorted(SEASON_DIR.glob("season_%s_v*" % season))
                 if f.is_file() and f.suffix.lower() in want]
        if not found:
            continue
        newest = found[-1]
        rel = "seasons/%s" % newest.name
        if rel not in rec:
            notes.append("%s: no attribution entry, left out" % rel)
            continue
        out["season:%s" % season] = _inline(newest, _season_size(newest), "WEBP",
                                            {"quality": SEASON_WEBP_Q})
    missing = [s for s in SEASONS if ("season:%s" % s) not in out]
    if missing:
        notes.append("no picture for %s, so the round panel keeps its own ground in %s"
                     % (", ".join(missing), "them" if len(missing) > 1 else "it"))
    return out, notes


def bundled_pictures() -> tuple[dict, list]:
    """One picture per building, to stand behind its card in the round panel.

    THE SEASONS' OWN ARRANGEMENT, FOR THE SAME BOX. A card fills the panel a season's picture
    stands behind, so a building's picture is cut to the same height, capped at the same width
    and inlined at the same quality, and the page crops it to the panel with `cover`. About two
    to one is the shape that loses nothing.

    NONE OF THE 24 IS REQUIRED. The card was built before any of this art exists and reads
    correctly on its own dark ground: the words stand at its foot either way, so a picture
    arriving changes what is behind them and moves nothing.

    THE BUILDING IS READ OFF THE NAME, as an engraving's is:
    `buildings/pictures/building_mill_picture_v01.webp`. The newest version wins by being
    filed, and a file with no attribution entry is left out and NAMED.

    AND THE NOTE IS ONE LINE HOWEVER MANY ARE MISSING. Four seasons are worth naming each;
    two dozen buildings with no picture yet would bury every other note the build prints.
    """
    try:
        import PIL  # noqa: F401
    except ImportError:
        return {}, ["Pillow is not installed, so no building pictures are built in and every "
                    "card keeps its own ground"]
    if not PICTURE_DIR.is_dir():
        return {}, ["no buildings/pictures/ folder at %s, so every card keeps its own ground"
                    % PICTURE_DIR]
    rec: dict = {}
    if ATTRIB_FILE.is_file():
        rec = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = image_suffixes()
    notes: list = []
    found: dict = {}
    for f in sorted(PICTURE_DIR.glob("building_*_picture_v*")):
        if not f.is_file() or f.suffix.lower() not in want:
            continue
        key = f.name[len("building_"):f.name.index("_picture_v")]
        found[key] = f                       # sorted ascending, so _v03 beats _v02
    out: dict = {}
    for key, f in sorted(found.items()):
        rel = "buildings/pictures/%s" % f.name
        if rel not in rec:
            notes.append("%s: no attribution entry, left out" % rel)
            continue
        out["picture:%s" % key] = _inline(f, _season_size(f), "WEBP",
                                          {"quality": SEASON_WEBP_Q})
    if not out:
        notes.append("no building pictures were bundled, so every card keeps its own ground")
    return out, notes


def _season_size(path: pathlib.Path) -> tuple:
    """The box a season's picture is inlined at, read off its own proportions.

    A FIXED PAIR WOULD DISTORT IT. `_inline` resizes to exactly what it is handed, so handing it
    the panel's shape would squeeze a picture cut to any other -- and the page is going to crop
    this to the panel with `cover` anyway, which is the right place for a shape to be decided.
    """
    from PIL import Image
    with Image.open(path) as im:
        w, h = im.size
    scale = SEASON_BOX_H / float(h)
    if w * scale > SEASON_MAX_W:
        scale = SEASON_MAX_W / float(w)
    return (max(1, round(w * scale)), max(1, round(h * scale)))


def cue_voices(slot: str) -> list[pathlib.Path]:
    """Every clip that answers one cue: `general/<CUE_SET>_<slot>[_<voice>]_sfx_vNN.ogg`.

    A CUE MAY BE ANSWERED BY MORE THAN ONE CLIP, and `place` is the first that is. An acolyte
    landing happens eight or ten times in a sow, twice a second in an automatic one, and one
    clip played that many times in ten seconds stops being a sound and becomes a tick. Three
    takes of the same gesture is what a real board sounds like: the same pieces, never quite the
    same landing.

    A VOICE IS NOT A VERSION, AND THE TWO AXES DO NOT MIX. `vNN` has always meant "a better take
    of this", and the highest wins, because a v02 nobody plays is the fault this resolution was
    written to end. A voice means "another clip that is also this cue", and they all play. So
    they are separate parts of the name and resolved separately: the highest version OF EACH
    VOICE. Filing `set3_place_b_sfx_v02.ogg` replaces b and leaves a and c alone.

    A SINGLE-CLIP CUE NAMES NO VOICE and is not a special case: `set3_select_sfx_v01.ogg` is a
    cue with one voice whose name is empty, and it comes back as a list of one.

    ONE LETTER, AND THAT IS DELIBERATE. A voice is not a description -- it is not "soft" or
    "hard", because what makes three takes work is that none of them is the one that means
    something. Naming them would invite the page to ask for the soft one, which is the decision
    this whole arrangement exists to keep out of the page.
    """
    folder = SFX_DIR / "general"
    best: dict[str, tuple[int, pathlib.Path]] = {}
    pat = re.compile(re.escape("%s_%s" % (CUE_SET, slot)) + r"(?:_([a-z]))?_sfx_v(\d+)$")
    for p in folder.glob("%s_%s*_sfx_v*.ogg" % (CUE_SET, slot)):
        m = pat.match(p.stem)
        if not m:
            continue
        voice, ver = m.group(1) or "", int(m.group(2))
        if voice not in best or ver > best[voice][0]:
            best[voice] = (ver, p)
    return [best[v][1] for v in sorted(best)]


def cue_file(slot: str) -> pathlib.Path | None:
    """The first clip behind one cue, or None where the cue has no clip at all.

    THE SAME RESOLUTION THE BENCH USES, so the board plays the take the bench auditions rather
    than whichever one was current when a filename was typed. Kept out of bundled_sfx() so a test
    can ask it directly -- the bench's own note on this says a closure cannot be tested, and that
    was learned by having one.

    IT IS THE FIRST VOICE NOW AND NOT THE ONLY ONE, which is a narrowing worth stating rather
    than a change of meaning: this answers "is there a clip for this cue", which is what both its
    callers ask it. Anything that plays the cue wants cue_voices.
    """
    found = cue_voices(slot)
    return found[0] if found else None


def voice_trims(found: list) -> tuple[list, list]:
    """How far each voice of one cue is held back so that the voices match each other.

    THREE TAKES OF ONE GESTURE MUST NOT DIFFER IN LOUDNESS. The set's clips keep the levels they
    were recorded at, on purpose -- a select and a confirm are different events and how loud one
    is against the other is information. Voices are the opposite case: they are the SAME event,
    so a loudness difference between them is not information, it is a fault. These three were
    recorded as they fell and sit 7.4 dB apart; played untrimmed, every third placement would
    sound like a mistake in the mix.

    THE LEVEL IS ALREADY MEASURED AND IS NOT MEASURED AGAIN HERE. `gainDb` is in each record,
    written by sfx_lab/sfx_levels.py, re-derived by a guard on every run, and it is how far the
    clip is from the cue target. The difference between two of them is the difference between
    two clips, which is the whole of what this needs.

    HELD BACK, NEVER PUSHED. The reference is the voice that asks for the MOST lift, which is the
    quietest one, so every trim is at or below unity and the cue cannot be made to clip by adding
    a voice to it. The price is that a cue is as loud as its quietest voice; the alternative is a
    cue that clips the day somebody files a loud take.

    A CEILING-CLAMPED VOICE LANDS A LITTLE HIGH, and that is the one inexactness here. gainDb is
    clamped so true peak cannot pass -1 dBTP, so a clip with a wide crest factor reports a
    smaller number than its loudness alone would ask for and comes out slightly louder than its
    siblings. Voice b is such a clip and sits about 1.7 dB over the other two. sfx_levels reports
    that clamp rather than hiding it, and at this size it reads as a piece put down harder.

    UNTRIMMED IF ANYTHING IS UNMEASURED, and said out loud. A missing gainDb is already a test
    failure of its own; what must not happen is a silent guess at how loud a clip is.
    """
    notes: list = []
    rec: dict = {}
    if ATTRIB_FILE.is_file():
        rec = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    levels = []
    for p in found:
        said = rec.get("sfx/" + p.relative_to(SFX_DIR).as_posix(), {}).get("gainDb")
        levels.append(said if isinstance(said, (int, float)) else None)
    if any(g is None for g in levels):
        notes.append("%s: not every voice carries a measured gainDb, so they play untrimmed"
                     % ", ".join(p.name for p in found))
        return [1.0] * len(found), notes
    ref = max(levels)
    return [round(10 ** ((g - ref) / 20), 4) for g in levels], notes


def bundled_sfx(slots: tuple[str, ...] = CUE_SLOTS) -> tuple[dict, list]:
    """The interface sounds, inlined like everything else the page draws.

    THE PAGE IS ONE FILE, and that is the rule a sound has to obey as much as a picture: the
    board is opened from disk and handed around, so a cue that lived beside it as a separate
    request would simply be silent for everyone but the person who built it.

    THEY ARE SMALL and no re-encode happens here. A mark is 200 x 200 PNG because the page chose
    its size; a sound has no size to choose, so these are carried across byte for byte. The beds
    are fetched instead, for reasons bundled_beds() sets out -- the difference is three orders of
    magnitude, not a change of principle.

    NAMED BY WHAT THEY DO, NOT BY WHAT THEY ARE. The page asks for `select` and `confirm`; which
    clip answers is CUE_SET's business and changes without the page knowing. It used to ask for
    `hover` too and got `tile.ogg` at a fifth of the select's gain -- the same clip twice, once
    quietly -- and that cue is gone rather than re-pointed.
    """
    out: dict = {}
    notes: list = []
    if not SFX_DIR.is_dir():
        return out, ["no sfx/ at %s, so the board is silent" % SFX_DIR]
    for cue in slots:
        found = cue_voices(cue)
        if cue in CUE_FILES:
            named = SFX_DIR / CUE_FILES[cue]
            if not named.is_file():
                raise SystemExit(
                    "%s is set to play %s and there is no such file, so every %s would be "
                    "silent and nothing would say why" % (cue, named, cue))
            if found:
                notes.append("%s is named as %s and %s also has %s, which is passed over"
                             % (cue, CUE_FILES[cue], CUE_SET,
                                ", ".join(f.name for f in found)))
            else:
                notes.append("%s plays %s, named rather than found in %s"
                             % (cue, CUE_FILES[cue], CUE_SET))
            found = [named]
        if not found and cue in CUE_BORROWS:
            lent = SFX_DIR / CUE_BORROWS[cue]
            if not lent.is_file():
                raise SystemExit(
                    "%s is set to borrow %s and there is no such file, so every %s would be "
                    "silent and nothing would say why" % (cue, lent, cue))
            found = [lent]
            notes.append("%s has no clip in %s, so it is %s on loan until it does"
                         % (cue, CUE_SET, lent.name))
        if not found:
            notes.append("no %s_%s_sfx_vNN.ogg under sfx/general/, so the %s cue is silent"
                         % (CUE_SET, cue, cue))
            continue
        trims, said = voice_trims(found)
        notes.extend(said)
        if len(found) > 1:
            notes.append("%s has %d voices and plays one of them: %s"
                         % (cue, len(found),
                            ", ".join("%s x%.4f" % (p.name, g) for p, g in zip(found, trims))))
        out[cue] = [{"src": "data:audio/ogg;base64,"
                            + base64.b64encode(p.read_bytes()).decode("ascii"), "trim": g}
                    for p, g in zip(found, trims)]
    return out, notes


def ogg_seconds(path: pathlib.Path) -> float | None:
    """How long a Vorbis file really is, read out of its own container.

    THE PAGE CANNOT ASK THE DECODER THIS. Chrome's `decodeAudioData` hands back 176 to 764 samples
    PAST the true end -- 4 to 17 ms of Vorbis padding -- so an AudioBuffer's `duration` is longer
    than the clip. Looped on that figure, every wrap gets a hole: rendered offline and measured in
    2 ms windows it reads -64.7 dB against a bed sitting at -33. sfx/README.md has the measurement
    and says what to do, which is to pin `loopEnd` to the real length; this is where the real
    length comes from.

    IT IS IN THE FILE, EXACTLY. The granule position on an Ogg page is the sample index of the end
    of the audio it completes, so the last page's granule divided by the rate in the identification
    header is the sample count -- no decoding, no numpy, and no trusting prose in a record.

    IN SECONDS, BECAUSE loopEnd IS. The AudioContext runs at whatever rate the device reports and
    not necessarily at the 48 kHz these were encoded at, so a sample count would be wrong on
    exactly the machines nobody tests on.
    """
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    first = raw.find(b"\x01vorbis")
    last = raw.rfind(b"OggS")
    if first < 0 or last < 0 or last + 14 > len(raw) or first + 16 > len(raw):
        return None
    rate = int.from_bytes(raw[first + 12:first + 16], "little")
    granule = int.from_bytes(raw[last + 6:last + 14], "little", signed=True)
    if rate <= 0 or granule <= 0:
        return None
    return granule / float(rate)


def bundled_beds() -> tuple[dict, list]:
    """Which ambient beds each duty action has, as PATHS -- the one thing here that is not inlined.

    THE CUES ARE INLINED AND THE BEDS ARE NOT, and that is a size argument rather than a change of
    mind. `tile` and `confirm` together are 9,884 bytes, which is a two-hundredth of one duty
    action card, so carrying them costs nothing and a page opened straight from disk keeps every
    sound it makes when you click. The ninety beds are 20.11 MB, 26.81 MB once base64 has
    added its third, and they would take this page from 2.73 MB to about 30 MB -- an eleven-fold
    growth, re-decoded on every reload, for audio nobody hears until an action is chosen.

    SO THE BOARD NOW HAS A SERVED MODE AND A DISK MODE, and it says which one it is in. Fetch is
    blocked on file://, so a page opened by double-clicking has its cues and no beds, and the note
    line tells you that rather than leaving you to wonder why the quarry is silent. `--serve`
    already existed for the save button; it now serves these too.

    NOTHING IS COPIED. The urls point at this repository's own sfx/ambient/, read by serve() at
    request time, so the beds are never duplicated into generated/ and a re-encoded bed is live on
    the next reload without a rebuild.

    BOTH LEVELS COME OUT OF attribution.json AND NEITHER IS INVENTED HERE. Per-file `gainDb` sits
    beside the file it belongs to; per-action `groupDb` is in the `ambientGroups` block, which
    already existed with a note, a tool that writes it and a test that refuses it when it goes
    stale. `ambientMaster` is the one gain the whole board passes through. A SECOND HOME FOR A
    NUMBER IS TWO ANSWERS, and this function wrote one for an hour before the test that guards
    `ambientGroups` pointed out there was already a place for it.

    A bed with no record is still listed and still plays -- at 0.0 dB, with a note -- because a
    missing provenance entry is a filing problem and silence would be a worse answer to it.
    """
    out: dict = {}
    notes: list = []
    folder = SFX_DIR / "ambient"
    if not folder.is_dir():
        return out, ["no sfx/ambient/ at %s, so no duty action has a bed" % folder]

    gains: dict = {}
    # ABSENT MEANS LOOPING, which is the rule the ambient bench already reads this field by: a
    # record only has to say `loop: false`. Three say so and the board ignored all three, so a
    # door that should shut once shut every 36 seconds.
    loops: dict = {}
    master, groups = 0.0, {}
    if ATTRIB_FILE.is_file():
        doc = json.loads(ATTRIB_FILE.read_text(encoding="utf-8"))
        for path, e in (doc.get("files") or {}).items():
            if path.startswith("sfx/ambient/") and e.get("state") == "present":
                gains[path] = float(e.get("gainDb") or 0.0)
                loops[path] = loop_of(e)
        master = float(doc.get("ambientMaster") or 0.0)
        groups = {k: float(v.get("groupDb") or 0.0)
                  for k, v in (doc.get("ambientGroups") or {}).items()}
    if not groups:
        notes.append("attribution.json has no ambientGroups, so every action plays at 0.0 dB")

    text = duty_text()
    silent = []
    for slug, _name, _deg in G.DUTIES:
        said = text.get(slug) or {}
        for slot in G.ACTIONS:
            if not said.get(slot):
                continue
            key = "%s_%s" % (slug, slot)
            d = folder / key
            files = sorted(p for p in d.glob("*.ogg")) if d.is_dir() else []
            if not files:
                silent.append(key)
                continue
            beds = []
            for f in files:
                rel = "sfx/ambient/%s/%s" % (key, f.name)
                if rel not in gains:
                    notes.append("%s has no attribution record, so it plays at 0.0 dB" % rel)
                secs = ogg_seconds(f)
                if secs is None:
                    notes.append("could not read a length out of %s, so it will loop on the "
                                 "decoder's padded duration" % rel)
                beds.append({"url": rel, "name": f.name, "gainDb": gains.get(rel, 0.0),
                             "seconds": secs, "loop": loops.get(rel, loop_of(None))})
            if key not in groups:
                notes.append("%s has beds and no ambientGroups entry, so it plays at 0.0 dB" % key)
            out[key] = {"groupDb": groups.get(key, 0.0), "beds": beds}

    # A SILENT ACTION IS A FACT, NOT AN OMISSION, so it is written down where the page can read it
    # rather than inferred from a missing key. The page fades the previous action out on one of
    # these: an action with no ambience should BE silent, not inherit the last quarry you stood in.
    out["__silent__"] = sorted(silent)
    out["__master__"] = master
    out["__start__"] = BED_START
    if silent:
        notes.append("no bed folder for %s, so those actions are silent" % ", ".join(sorted(silent)))
    return out, notes



def served_sfx(request_path: str) -> pathlib.Path | None:
    """The file a /sfx/ request names, or None if it names something it may not have.

    SEPARATE FROM THE HANDLER SO IT CAN BE TESTED. The rule this applies is the only part of the
    server worth arguing about, and a rule that can only be exercised by starting an HTTP server
    is a rule that gets exercised once.

    IT RESOLVES FIRST AND ASKS WHERE IT LANDED SECOND. `..` is the attack everybody writes a rule
    for; a symlink inside sfx/ pointing at the home directory is not spelled with dots and walks
    straight past any rule that only reads the string. resolve() follows both, so one question --
    is the result still under sfx/ -- answers both. The extension is checked on the RESOLVED path
    for the same reason.

    The server binds to 127.0.0.1 and this still refuses. Nobody else being able to reach it is a
    reason to be careful about what it serves, not a reason to skip the check.
    """
    want = urllib.parse.unquote(request_path.split("?", 1)[0]).lstrip("/")
    base = (BOARD / "sfx").resolve()
    try:
        f = (BOARD / want).resolve()
        f.relative_to(base)
    except (ValueError, OSError):
        return None
    return f if f.suffix.lower() == ".ogg" else None


def serve(page_path: pathlib.Path, port: int, open_it: bool) -> None:
    """Serve the page on localhost and accept its saves.

    Bound to 127.0.0.1 and nothing else. This writes files into the repository when asked, which
    is fine for a tool you started yourself on your own machine and would not be fine on any
    interface a neighbour can reach.
    """
    import http.server

    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, code, body, kind="application/json"):
            raw = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):                                            # noqa: N802
            if self.path in ("/", "/index.html"):
                return self._send(200, page_path.read_bytes(), "text/html; charset=utf-8")
            # THE BEDS, READ OUT OF THE REPOSITORY RATHER THAN COPIED BESIDE THE PAGE. 16.62 MB
            # duplicated into generated/ would be 16.62 MB to keep in step, and a re-encoded bed
            # would need a rebuild to be heard. This way the next reload has it.
            #
            # IT RESOLVES THE PATH AND THEN CHECKS WHERE IT LANDED, which is the only test that
            # holds: `..` is the obvious attack and the one everybody writes a rule for, but a
            # symlink inside sfx/ pointing anywhere is not spelled with dots and would walk
            # straight past a rule that only reads the string. resolve() follows both, so asking
            # whether the result is still under sfx/ answers both at once. This binds to localhost
            # and still refuses, because "nobody else can reach it" is a reason to be careful
            # about what it serves, not a reason to skip the check.
            if self.path.startswith("/sfx/"):
                f = served_sfx(self.path)
                if f is None:
                    # ONE REFUSAL FOR BOTH REASONS, and it names neither. Whether the path left
                    # sfx/ or simply is not a bed, the answer to whoever asked is the same, and a
                    # message that distinguishes them is a message that tells them which.
                    return self._send(403, json.dumps({"error": "not served"}))
                if not f.is_file():
                    return self._send(404, json.dumps({"error": "not found"}))
                return self._send(200, f.read_bytes(), "audio/ogg")
            return self._send(404, json.dumps({"error": "not found"}))

        def do_POST(self):                                           # noqa: N802
            if self.path != "/save":
                return self._send(404, json.dumps({"error": "not found"}))
            try:
                n = int(self.headers.get("Content-Length") or 0)
                sent = json.loads(self.rfile.read(n).decode("utf-8"))
                written = save(sent)
            except Exception as exc:                                 # noqa: BLE001
                print("  refused a save: %s" % exc)
                return self._send(400, json.dumps({"error": str(exc)}))
            for w in written:
                print("  wrote %s" % w)
            return self._send(200, json.dumps({"ok": True, "files": written}))

        def log_message(self, *a):                                   # quiet; we print what matters
            return

    srv = http.server.HTTPServer(("127.0.0.1", port), Handler)
    url = "http://127.0.0.1:%d/" % srv.server_address[1]
    print("  serving %s -- the save button writes into the repository" % url)
    print("  ctrl-c to stop")
    if open_it:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n  stopped")


def next_version(folder: pathlib.Path, stem: str) -> pathlib.Path:
    """The next _vNN beside what is already there.

    NOTHING IS EVER OVERWRITTEN. A picture that was replaced stays on disk, superseded, the way
    the briefs in duty_art_lab/prompts are kept -- and since this tool has no undo, not
    overwriting IS the undo.
    """
    n = 0
    for f in images_under(folder, deep=False):
        m = re.match(re.escape(stem) + r"_v(\d+)$", f.stem)
        if m:
            n = max(n, int(m.group(1)))
    return folder / ("%s_v%02d.png" % (stem, n + 1))


def version_of(path: pathlib.Path) -> int:
    """The _vNN on the end of a name, or -1 for a file that carries none.

    Used to pick the newest of a slot's marks when they are spread over more than one folder. A
    file with no version loses to every file that has one, which is right: the versioned names
    are the ones this tree manages.
    """
    m = re.search(r"_v(\d+)$", path.stem)
    return int(m.group(1)) if m else -1


def mark_subdir(duty: str, slot: str) -> str:
    """Which of the mark folders this duty's slot already keeps its mark in.

    A MARK ALREADY FILED IS THE ANSWER -- the same evidence slot_folder() prefers for the action
    pictures, and the same reason: the tree knows, and asking it is what keeps a saved picture
    beside its predecessor instead of opening a second home for one slot. A slot with no mark yet
    falls back to `seals`.

    THE SAME PRECEDENCE THE BOARD DRAWS BY, so a save lands beside the mark actually in play
    rather than beside the one with the biggest number on it. Comparing versions across folders
    was how this went wrong the first time.
    """
    if not ATTRIB_FILE.is_file():
        return MARK_SUBDIR
    rec = json.loads(ATTRIB_FILE.read_text(encoding="utf-8")).get("files", {})
    want = {"actionA": "left", "actionB": "right"}.get(slot, slot)
    folders = mark_folders()
    best: dict = {}
    for path, e in rec.items():
        if not path.startswith("duty_actions/%s/" % duty):
            continue
        rel = path[len("duty_actions/"):]
        parts = rel.split("/")
        if len(parts) < 3 or parts[1] not in folders or "masters" in parts:
            continue
        if slot_of(rel, e) != want:
            continue
        v = version_of(pathlib.Path(parts[-1]))
        if parts[1] not in best or v > best[parts[1]]:
            best[parts[1]] = v
    for sub_dir in folders:                    # in order, so the last one that has a mark wins
        if sub_dir in best:
            chosen = sub_dir
    return chosen if best else MARK_SUBDIR


def slot_folder(duty: str, slot: str) -> str | None:
    """Which folder this duty's slot keeps its pictures in.

    A PICTURE ALREADY PLACED IS THE STRONGER EVIDENCE of where its siblings go, so the per-file
    records are read first and attribution.json's `slotFolders` answers the slots that have none
    -- which was twelve of the fourteen. (This docstring used to claim the opposite order to the
    code underneath it. The code was right and the prose had drifted.)

    A SEAL IS NOT AN ACTION PICTURE, and it is recorded in the same vocabulary -- left and right
    -- under the same duty. So the scan steps over the non-slot folders, or the first seal filed
    for a duty with no artwork yet becomes that slot's answer: Give Alms' right action reported
    its folder as "seals", which is where the save would then have written a 590 x 295 card.
    """
    if not ATTRIB_FILE.is_file():
        return None
    doc = json.loads(ATTRIB_FILE.read_text(encoding="utf-8"))
    want = {"actionA": "left", "actionB": "right"}.get(slot, slot)
    skip = set(non_slot_folders())
    for path, e in doc.get("files", {}).items():
        if not path.startswith("duty_actions/%s/" % duty):
            continue
        rel = path[len("duty_actions/"):]
        if set(rel.split("/")) & skip:
            continue
        if slot_of(rel, e) == want:
            return rel.split("/")[1]
    return (doc.get("slotFolders", {}).get(duty) or {}).get(slot)


def empty_folders(duty: str) -> list:
    """The folders this duty already has that hold no picture yet."""
    d = ART_DIR / duty
    if not d.is_dir():
        return []
    return sorted(f.name for f in d.iterdir()
                  if f.is_dir() and f.name != "masters" and not images_under(f))


def _short(p: pathlib.Path) -> str:
    """A path to print back. Relative to the tree when it is in it, whole when it is not --
    a save under test writes to a temporary directory, and relative_to() raises on those."""
    try:
        return str(p.relative_to(BOARD.parent))
    except ValueError:
        return str(p)


def save(sent: dict) -> list:
    """Write the manifest, and any posted picture, into the repository.

    THE NAMING AND THE RECORD ARE DECIDED HERE, not in the page. The page cannot see the folder,
    so it cannot know whether _v03 already exists; it posts what it has and this decides where it
    lands and what attribution.json is told.
    """
    written: list = []
    unknown = [k for k in sent if k not in ("manifest", "images")]
    if unknown:
        raise ValueError("a save may carry `manifest` and `images`, not %s" % ", ".join(unknown))

    for img in sent.get("images") or []:
        missing = [k for k in IMAGE_REQUIRED if k not in img]
        if missing:
            raise ValueError("a posted picture is missing %s" % ", ".join(missing))
        raw = base64.b64decode(img["bytes"].split(",", 1)[-1])
        if img["kind"] == "art":
            # BESIDE ITS PREDECESSOR, under the folder that slot already uses. The existing
            # names are historical and not derivable -- `gain_piety` is Clerical's actionA and
            # `send_on_mission` is Ordination's actionB -- so the folder is looked up from the
            # record rather than invented, and a slot that has never had a picture falls back to
            # the action's own name from duty_text.json.
            # WHICH FOLDER A SLOT USES CANNOT BE DERIVED, and inventing one would quietly put a
            # second folder beside the empty one this tree already made for it. The names are
            # historical and not even consistently ordered -- Clerical's actionA is `gain_piety`
            # and its actionB `gain_coins`, while Produce's actionA is `gain_wheat` and its
            # actionB `gain_stone` -- so for a slot with no recorded file the save has to be
            # told, and is refused until it is.
            folder_name = img.get("folder") or slot_folder(img["duty"], img["slot"])
            if not folder_name:
                raise ValueError(
                    "nothing says which folder %s %s uses. Add it to attribution.json's "
                    "`slotFolders`, or post `folder` with one of: %s"
                    % (img["duty"], img["slot"], ", ".join(empty_folders(img["duty"])) or "none"))
            if "/" in folder_name or folder_name.startswith("."):
                raise ValueError("%r is not a folder name" % folder_name)
            folder = ART_DIR / img["duty"] / folder_name
            side = {"actionA": "left", "actionB": "right"}.get(img["slot"], img["slot"])
            stem = "%s_%s_%s" % (img["duty"], folder_name, side)
        elif img["kind"] == "seal":
            # BESIDE THE MARK THAT IS ALREADY THERE, which is the same rule the action pictures
            # follow and for the same reason: a slot whose mark is an icon would otherwise have a
            # seal saved into `seals/` on top of it, and the tree would be back to calling a
            # cut-out a seal. The word in the filename comes off the folder for the same reason --
            # two places saying what kind of thing this is, is one place too many.
            sub_dir = mark_subdir(img["duty"], img["slot"])
            folder = ART_DIR / img["duty"] / sub_dir
            stem = "%s_%s_%s" % (img["duty"], img["slot"], re.sub(r"s$", "", sub_dir))
        else:
            raise ValueError("a picture of kind %r has nowhere to go" % img["kind"])
        folder.mkdir(parents=True, exist_ok=True)
        dest = next_version(folder, stem)
        dest.write_bytes(raw)
        written.append(_short(dest))
        record(dest, img)

    man = sent.get("manifest")
    if man is not None:
        bad = [k for k in man if k not in MANIFEST_KEYS]
        if bad:
            raise ValueError("the manifest may carry %s, not %s"
                             % (", ".join(MANIFEST_KEYS), ", ".join(bad)))
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_text(json.dumps({
            "note": "What the action board shows: which recorded file fills each slot, and where "
                    "the acolytes stand. PATHS, NOT BYTES -- the pictures live in duty_actions/, "
                    "and a manifest carrying them would be megabytes nobody can "
                    "read a diff of. Written by ui/board_v2/action_board, read by whatever "
                    "draws the real board.",
            "version": BUILD_VERSION,
            **{k: man[k] for k in MANIFEST_KEYS if k in man},
        }, indent=2) + "\n", encoding="utf-8")
        written.append(_short(MANIFEST))
    return written


def record(dest: pathlib.Path, img: dict) -> None:
    """Add the picture to attribution.json.

    GENERATED BY CHATGPT UNLESS THE SAVE SAYS OTHERWISE, which is the standing fact about this
    tree's art. `reproducibleBy` names the BRIEF rather than the tool: "ChatGPT" alone is
    reproducible by nobody, and the brief plus its version is the only answer that still means
    something in three months.
    """
    if not ATTRIB_FILE.is_file():
        return
    doc = json.loads(ATTRIB_FILE.read_text(encoding="utf-8"))
    rel = dest.relative_to(BOARD).as_posix()
    files = doc.setdefault("files", {})
    files[rel] = {
        "generator": img.get("generator") or "ChatGPT",
        "slot": {"actionA": "left", "actionB": "right"}.get(img.get("slot"), img.get("slot")),
        "role": img.get("role") or "placed by the action board from %s" % img.get("filename"),
        "reproducibleBy": img.get("brief") or "unrecorded -- name the brief that produced it",
        "addedBy": "ui/board_v2/action_board %s" % BUILD_VERSION,
    }
    ATTRIB_FILE.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")

# =================================================================================================
# A DUTY'S NAME, SET IN A FACE OR DRAWN BY HAND.
#
# THE BOARD HAS TWO WAYS TO WRITE THE SAME EIGHT WORDS and the choice between them is a matter of
# taste, which is why it is a switch rather than a decision taken here. Set in the face the name
# is live text: it scales, it takes the board's own gold from `--line`, and a screen reader reads
# it. Drawn, it is lettering nothing else on the board can produce -- gilded, with a gradient down
# each stroke -- and it is a picture, so it does none of those three things.

#: THE FACE, SUBSET TO THE NINETEEN GLYPHS THE EIGHT NAMES USE. Cormorant Garamond Bold is 666 KB
#: whole and 2,560 bytes once the letters nobody writes are dropped, which is the difference
#: between a face this page can carry and one it cannot. Subset with fontTools; the full file is
#: not in the tree, so the names below are the only thing it can ever set.
NAMES_FACE = "CormorantGaramond-Bold.names.woff2"


def names_face() -> str:
    """The face as a data URI, ready for an `@font-face`.

    REFUSED RATHER THAN SKIPPED when the file is missing. A page that quietly fell back to a
    system serif would letter the eight names in whatever the machine happened to have, and the
    only way to notice would be to know what Cormorant looks like.
    """
    here = FONT_DIR / NAMES_FACE
    if not here.is_file():
        raise SystemExit("the duty-name face is not at %s, so the names would be set in "
                         "whatever this machine happens to have" % here)
    return "data:font/woff2;base64," + base64.b64encode(here.read_bytes()).decode("ascii")


def duty_name_drawings(slugs) -> dict:
    """One drawing per duty, as a data URI, keyed the way every other picture on the page is.

    EVERY SLUG OR NONE. A set with seven drawings in it would put seven gilded names on the
    board and leave the eighth tile wearing the face, which reads as the one tile being special
    rather than as a drawing that was never filed.

    EACH IS ITS OWN DOCUMENT, which is why these go in as `<img>` sources rather than as markup
    inlined into the plates. The drawings share the id `gold` for their gradient, and eight
    copies of one id in a single page is one gradient and seven broken references -- a fault that
    draws as black lettering on a dark plate and is unreadable rather than wrong-looking.
    """
    out = {}
    missing = []
    for slug in slugs:
        here = NAME_DIR / ("%s.svg" % slug)
        if not here.is_file():
            missing.append(slug)
            continue
        raw = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", here.read_text(encoding="utf-8")).strip()
        out["name:%s" % slug] = ("data:image/svg+xml;base64,"
                                 + base64.b64encode(raw.encode("utf-8")).decode("ascii"))
    if missing:
        raise SystemExit("duty_names/ has no drawing for %s, and a part-drawn set reads as one "
                         "tile being special" % ", ".join(sorted(missing)))
    return out


# =================================================================================================
# THE WHEEL, WHICH OUTLIVED THE PAGE IT WAS DRAWN FOR.
#
# This came back the moment v1's board was deleted: `generate_canvas_check.py` draws the real duty
# wheel by calling wheel_svg() on this module, so it is shared and not v1's. Kept here rather than
# moved into the canvas check, because the vendored SVG and its tinting are board assets like the
# icons and the beds, and this file is where the board's assets are read.

def wheel_svg() -> str:
    """The asset, stripped of its XML declaration and recoloured, ready to inline.

    The declaration has to go: left in the middle of a page it is not an error, it is a
    processing instruction the browser ignores, and the wheel would still draw -- so nothing
    would ever tell you it was there.
    """
    if not G.WHEEL_ASSET.is_file():
        raise SystemExit("the wheel drawing is not at %s, and this page is a board without it"
                         % G.WHEEL_ASSET)
    raw = G.WHEEL_ASSET.read_text(encoding="utf-8")
    return recolour(re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", raw).strip())


def recolour(text: str, palette: dict | None = None) -> str:
    """Swap the drawing's parchment for the board's slate, and refuse to do it quietly.

    EVERY ENTRY MUST MATCH SOMETHING. A palette that silently stopped applying would leave a
    cream wheel on a black field with no error anywhere, which is the failure this exists to
    prevent -- so the substitutions are counted.
    """
    palette = WHEEL_PALETTE if palette is None else palette
    for old, new in palette.items():
        text, n = re.compile(re.escape(old), re.IGNORECASE).subn(new, text)
        if not n:
            raise SystemExit("the wheel asset has no %s in it, so this palette no longer "
                             "describes the drawing it is colouring" % old)
    return text
