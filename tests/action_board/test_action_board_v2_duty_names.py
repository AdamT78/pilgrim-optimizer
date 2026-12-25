"""Guards for the two ways a duty tile writes its name: set in a face, or drawn.

A NAME IS ONE FACT WITH TWO DRAWINGS OF IT, and the switch between them is a matter of taste.
What is not a matter of taste is that both say the same eight words, that neither can go missing
quietly, and that the face the page carries is the subset and not the whole family.
"""

from __future__ import annotations

import pathlib
import re
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BOARD = ROOT / "ui" / "board_v2"
NAME_DIR = BOARD / "duty_names"
FONT_DIR = BOARD / "fonts"

sys.path.insert(0, str(BOARD / "action_board"))

import board_assets as assets  # noqa: E402
import geometry as G  # noqa: E402

SLUGS = tuple(slug for slug, _name, _deg in G.DUTIES)


def test_every_duty_has_a_drawing_and_no_drawing_is_an_orphan():
    """Falsified by a seven-drawing set, and by a ninth filed under a name nothing deals.

    A PART-DRAWN SET READS AS ONE TILE BEING SPECIAL. Seven gilded names and one lettered is
    not a board half-converted, it is a board that looks like it is telling you something about
    the eighth tile -- and the only way to notice is to know what the set should contain.

    AND AN ORPHAN IS A FILE NOBODY WILL EVER LOAD. The page reads by slug, so a drawing filed
    under a name the geometry does not deal is dead weight that reads as coverage.
    """
    filed = {p.stem for p in NAME_DIR.glob("*.svg")}
    assert filed == set(SLUGS), (
        "duty_names/ holds %r and the board deals %r"
        % (sorted(filed), sorted(SLUGS)))


def test_the_drawings_are_vector_and_carry_no_face_of_their_own():
    """Falsified by a bitmap in an SVG wrapper, and by lettering that needs a font installed.

    OUTLINES AND NOT TEXT. A drawing carrying `<text>` is lettered by whatever face the machine
    opening the page happens to have, which is the one thing these exist to stop being true.

    AND NOT A BITMAP EITHER. The board scales to fit the window, so a raster name is soft at
    every size but one; a wrapper around a PNG looks like a vector in the file listing and is
    not one.

    AND ON THE BOX THE LABEL OCCUPIES, which is the plate less its border and its padding:
    131.5 - 2 - 12 by 62 - 2. A drawing on any other box is letterboxed inside that one, so it
    draws smaller than the name beside it with nothing saying why.
    """
    for slug in SLUGS:
        raw = (NAME_DIR / ("%s.svg" % slug)).read_text(encoding="utf-8")
        assert "<text" not in raw, (
            "%s is lettered with a face rather than outlined, so it needs that face installed"
            % slug)
        assert "data:image" not in raw, (
            "%s wraps a bitmap, which is soft at every scale but one" % slug)
        box = re.search(r'viewBox="([^"]*)"', raw)
        assert box and box.group(1) == "0 0 117.5 60", (
            "%s is drawn on %r and the label's box is '0 0 117.5 60'"
            % (slug, box.group(1) if box else None))
        assert "<path" in raw, "%s has no outlines in it at all" % slug


def test_the_face_is_the_subset_and_its_licence_travels_with_it():
    """Falsified by the whole family landing in the tree, and by a licence left behind.

    THE WHOLE FAMILY IS 666 KB AND THE SUBSET IS 2,560 BYTES. That is the difference between a
    face this page can inline and one it cannot, and the page inlines everything -- so a build
    that quietly picked up the full file would add two thirds of a megabyte to every load.

    THE SIZE IS THE TEST BECAUSE THE SIZE IS THE POINT. A ceiling rather than an equality: a
    resubset with a glyph more is fine and a family is not.

    AND THE LICENCE IS NOT OPTIONAL. Cormorant is SIL OFL 1.1, which requires the licence to
    travel with the font; `fonts/OFL.txt` is already there for Pirata One and covers this too,
    so the guard is that it has not been removed.
    """
    face = FONT_DIR / assets.NAMES_FACE
    assert face.is_file(), "the duty-name face is missing from ui/board_v2/fonts/"
    assert face.read_bytes()[:4] == b"wOF2", (
        "%s is not woff2, so it is not the compressed subset the page expects" % face.name)
    assert face.stat().st_size < 8192, (
        "the face is %d bytes; the subset is 2,560 and the whole family is 666 KB, so this is "
        "the family or close to it" % face.stat().st_size)
    assert (FONT_DIR / "OFL.txt").is_file(), (
        "the Open Font Licence has gone from ui/board_v2/fonts/, and it has to travel with the "
        "font it covers")


def test_a_part_drawn_set_is_refused_rather_than_half_built():
    """Falsified by a build that ships seven names and says nothing.

    THE REFUSAL IS THE GUARD THAT RUNS ON EVERY BUILD. The test above checks the tree as it
    stands; this checks that a tree which stopped being right would stop the build rather than
    produce a board with one tile unlike the others.
    """
    with pytest.raises(SystemExit) as refused:
        assets.duty_name_drawings(list(SLUGS) + ["no_such_duty"])
    assert "no_such_duty" in str(refused.value)


def test_each_drawing_is_its_own_document_so_the_gradients_cannot_collide():
    """Falsified by inlining the eight drawings into one page as markup.

    EIGHT COPIES OF ONE ID IS ONE GRADIENT AND SEVEN BROKEN REFERENCES. Every drawing names its
    gradient `gold`, which is correct in a file of its own and fatal in a shared document: the
    first wins, the rest resolve to nothing, and lettering with no fill draws black on a dark
    plate -- unreadable rather than obviously wrong.

    SO THEY GO IN AS `<img>` SOURCES, each its own document with its own id space. This pins
    the reason rather than the mechanism: if the drawings ever stop sharing an id, the comment
    and this guard should both go.
    """
    ids = set()
    for slug in SLUGS:
        raw = (NAME_DIR / ("%s.svg" % slug)).read_text(encoding="utf-8")
        ids.update(re.findall(r'\bid="([^"]+)"', raw))
    assert ids, "no drawing declares an id, so there is nothing for this to be about"
    got = assets.duty_name_drawings(SLUGS)
    assert set(got) == {"name:%s" % slug for slug in SLUGS}, sorted(got)
    for key, uri in got.items():
        assert uri.startswith("data:image/svg+xml;base64,"), (
            "%s is not a document of its own: %r" % (key, uri[:40]))
