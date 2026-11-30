"""Every asset under ui/board_v2/ must be on the provenance record, and the record must not lie.

This exists because of what happened without it. ui/board_v2/attribution.json was added for one
vendored SVG, and over the next two releases the tree gained nine images -- a duty action master,
two crops of it, three resource tokens and their three untouched originals -- none of which was
recorded. Nothing noticed, because tools/verify_assets.py walks ui/assets and ui/assets-gothic
and has never walked this tree. The gothic tree has had a guard like this for a while; board_v2
did not, and the difference showed.

The file is data, not documentation: a reader that answers "may we ship this, and who do we
credit" has to be able to trust that a missing entry is impossible rather than merely unlikely.

THE SCOPE IS WHAT GETS SHIPPED. Gitignored working folders -- build output, the WAV masters, beds
parked on their way out, third-party reference images -- are not assets here, because a file git
refuses to track reaches nobody and credits nobody. See NOT_SHIPPED below, and the test that
holds each exclusion against the gitignore line behind it.
"""
import hashlib
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TREE = ROOT / "ui" / "board_v2"
RECORD = TREE / "attribution.json"

# What counts as an asset here. Source, documentation and the empty-folder markers are not.
# AUDIO COUNTS AS AN ASSET, which this set did not say for as long as the board had no sound
# worth recording. tile.ogg and confirm.ogg were cut months ago and sat unrecorded the whole
# time -- not because anyone decided they needed no provenance, but because the walk could not
# see them: assetDirs did not list sfx/ and this set held only picture suffixes. Both halves had
# to change or the guard goes on passing by looking away.
ASSET_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".avif",
                  ".ogg", ".mp3", ".wav", ".flac",
                  # AND VIDEO, FOR THE REASON THE AUDIO LINE ABOVE ALREADY GIVES. The first one
                  # arrived when the open-duty cue stopped being a CSS gradient and became a
                  # twelve-second loop; a set that named only pictures and sound would have let
                  # it sit in the tree unrecorded exactly as tile.ogg did, and for exactly as
                  # long -- until somebody thought to look rather than until a guard said so.
                  ".mp4", ".webm", ".mov"}

# BUILD OUTPUT IS NOT A NEW ASSET. ui/.gitignore declares every `generated/` directory under ui/
# to be output, and a generator that writes an image into one is copying a file that is already
# tracked and already recorded: the duty art viewfinder drops the camera reference beside its page
# so the page's download link has a real file to point at rather than a data URI the browser will
# not save. Recording those copies would be worse than leaving them out -- "state": "present"
# would be a claim about a path that does not exist in a fresh clone, and
# test_the_record_does_not_name_files_that_are_gone would fail on that clone. The exclusion holds
# only while the copies really are copies, and the test below is what makes that true rather than
# assumed.
GENERATED = "generated"

# GITIGNORED IS NOT SHIPPED, SO IT IS NOT AN ASSET HERE. This guard asks "may we ship this, and
# who do we credit"; a file git refuses to track is not shipped, so there is nobody to credit and
# nothing to record. That reasoning was already being applied to `generated/` and hardcoded as the
# single exception -- the comment above spells it out and then names one directory. The rule is
# the general form of that exception, and generalising it cost no coverage: on the day it was
# written the guard was failing on 197 files, EVERY ONE OF THEM GITIGNORED, and not one shippable
# asset in the tree was unrecorded.
#
# THE 197 ARE WHY THIS MATTERS AND NOT JUST WHY IT IS SAFE. 160 were WAV masters under
# sfx/_masters/, a folder created months after this guard was written; 36 were beds parked in
# _to_delete/ on their way out; one was a reference image. The guard had been red for days,
# saying 197 false things and, buried among them, nothing true. A guard nobody reads is not a
# guard, and the failure mode of a stale exclusion list is that somebody deletes the test.
#
# THE EXCLUSION IS HARDCODED ON PURPOSE rather than read out of git. Shelling out to
# `git check-ignore` would make a test depend on a binary being present, which is the exact
# mistake test_every_bed_carries_the_true_length records in its own docstring: it called ffprobe,
# passed everywhere a human ran it, and died in CI with FileNotFoundError. So the list is written
# here next to the gitignore line that justifies each entry, and
# test_every_folder_the_entry_check_skips_is_one_git_ignores holds the two together. Remove the
# ignore rule and the exclusion fails loudly instead of quietly becoming a hole.
NOT_SHIPPED = {
    "generated":  ("ui/.gitignore", "generated/"),
    "_to_delete": (".gitignore", "_to_delete/"),
    "_masters":   (".gitignore", "ui/board_v2/sfx/_masters/*"),
    "_reference": (".gitignore", "ui/board_v2/duty_art_lab/_reference/"),
}


def _is_generated(p):
    return GENERATED in p.relative_to(TREE).parts


def _not_shipped(p):
    """True for anything inside a directory the repository refuses to track."""
    return bool(NOT_SHIPPED.keys() & set(p.relative_to(TREE).parts))


@pytest.fixture(scope="module")
def record():
    return json.loads(RECORD.read_text(encoding="utf-8"))


def _assets():
    return sorted(p for p in TREE.rglob("*")
                  if p.is_file() and p.suffix.lower() in ASSET_SUFFIXES and not _not_shipped(p))


def _generated_assets():
    return sorted(p for p in TREE.rglob("*")
                  if p.is_file() and p.suffix.lower() in ASSET_SUFFIXES and _is_generated(p))


def _suggested(missing):
    """The entry the project's own default would give these files, ready to paste.

    A guard that only says "no" costs whoever hit it a trip through the other entries to work out
    the shape. Since the default is stated -- ChatGPT unless an entry says otherwise -- the
    failure can simply hand over the line it expects, and the two fields below are genuinely all
    it demands. Anything richer (what a file was cropped from, what it was rescaled by) is worth
    writing and is not required to pass.
    """
    lines = ['    "%s": { "state": "present", "licence": "openai-generated" },' % m
             for m in missing]
    return ("\n\nPaste into the \"files\" object of ui/board_v2/attribution.json:\n\n"
            + "\n".join(lines)
            + "\n\nThat is the stated default for this tree. If one of these is NOT "
              "ChatGPT-generated -- a third-party icon, a hand-drawn asset, script output -- give "
              "it the right licence and say where it came from instead; see defaultProvenance in "
              "that file.")


def test_every_asset_in_the_tree_has_an_entry(record):
    """The whole point. A file with no entry is a gap, never an implicit default."""
    assert _assets(), "found no assets under ui/board_v2/ at all -- has the tree moved?"
    missing = [str(p.relative_to(TREE)) for p in _assets()
               if str(p.relative_to(TREE)) not in record["files"]]
    assert not missing, (
        "%d asset(s) under ui/board_v2/ have no entry in attribution.json: %s%s"
        % (len(missing), ", ".join(missing), _suggested(missing)))


def test_every_folder_the_entry_check_skips_is_one_git_ignores(record):
    """The skip list, held against the thing that justifies it.

    THE ENTRY CHECK IS ONLY HONEST WHILE ITS SKIP LIST IS TRUE. Every name in NOT_SHIPPED is a
    hole in the one guard that stops an unrecorded asset reaching the tree, and the hole is
    justified by a single line in a gitignore file. Delete that line and the folder becomes
    shippable while the guard goes on looking away from it — which is the failure this module
    was written to stop, arriving through the door the fix opened.

    So the justification is checked rather than trusted. This is not a gitignore implementation
    and does not try to be: it asserts the exact line is still there, which is all that is needed
    to turn "somebody removed the ignore rule" from silence into a named failure.

    IT ALSO CHECKS THE OTHER DIRECTION, because the skip list interacts with the guard next door.
    `test_the_record_does_not_name_files_that_are_gone` builds its idea of what is in the tree
    from the same walk, so a `present` record pointing inside a skipped folder would be reported
    as naming a file that is gone — a true-sounding failure with a wrong explanation. There are
    none today. If one ever appears it should fail here, where the message says what it is.

    Falsified by adding a name to NOT_SHIPPED without an ignore rule behind it, or by removing an
    ignore rule and leaving the name.
    """
    assert NOT_SHIPPED, "the skip list is empty, so the walk skips nothing -- is that intended?"
    for name, (where, line) in sorted(NOT_SHIPPED.items()):
        f = ROOT / where
        assert f.is_file(), (
            "%s skips %r on the strength of %s, which does not exist" % (__name__, name, where))
        lines = [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines()]
        assert line in lines, (
            "the entry check skips every %r directory under ui/board_v2/ because %s ignores it "
            "with the line %r, and that line is no longer in %s. Either restore it, or drop %r "
            "from NOT_SHIPPED so the files inside are recorded like any other asset."
            % (name, where, line, where, name))
        assert name in line, (
            "NOT_SHIPPED maps %r to the line %r, which does not mention it -- one of the two is "
            "a copy-paste error" % (name, line))

    inside = sorted(k for k, v in record["files"].items()
                    if v.get("state", "present") == "present"
                    and NOT_SHIPPED.keys() & set(pathlib.PurePosixPath(k).parts))
    assert not inside, (
        "%d record(s) point inside a folder the walk skips, so nothing checks them and "
        "test_the_record_does_not_name_files_that_are_gone will call them stale: %s"
        % (len(inside), ", ".join(inside)))


def test_the_record_does_not_name_files_that_are_gone(record):
    """The other direction, which rots more quietly: an entry for a deleted file reads as
    coverage and is not. Entries may declare themselves absent, and those are left alone."""
    here = {str(p.relative_to(TREE)) for p in _assets()}
    stale = [k for k, v in record["files"].items()
             if v.get("state", "present") == "present" and k not in here]
    assert not stale, "attribution.json claims files that are not in the tree: %s" % stale


def test_every_entry_names_a_licence_the_file_defines(record):
    licences = record["licences"]
    for name, entry in record["files"].items():
        assert "licence" in entry, "%s has no licence" % name
        assert entry["licence"] in licences, (
            "%s names licence %r, which this file does not define" % (name, entry["licence"]))


def test_anything_requiring_attribution_says_who_to_credit(record):
    """A licence with attributionRequired is a promise the repository has to be able to keep.

    VACUOUS TODAY, and deliberately kept: nothing in this tree currently requires attribution,
    because everything here is either OpenAI-generated or produced by a script in this
    repository. It guards the day somebody drops a CC-BY icon or a Noun Project glyph in here --
    ui/assets/ already carries four such licences, so it is a matter of when.
    """
    for name, entry in record["files"].items():
        if record["licences"][entry["licence"]].get("attributionRequired"):
            assert entry.get("creator"), (
                "%s needs attribution but names no creator" % name)


def test_the_stated_default_is_written_down_and_is_the_one_actually_used(record):
    """The project's rule is that an image here is ChatGPT-generated unless its entry says
    otherwise. That is worth an assertion rather than a convention: a rule nobody can read is a
    rule that gets applied differently by whoever touches the tree next."""
    assert "openai-generated" in record["licences"], (
        "the default licence for artwork in this tree is not defined")
    assert "ChatGPT" in record.get("defaultProvenance", ""), (
        "the default is not stated in the record itself")
    # And it is not merely declared: the artwork actually carries it.
    #
    # THIS USED TO FORBID A NON-DEFAULT LICENCE OUTRIGHT while its own failure message said
    # "each needs a source saying why" -- so the message described the rule the paragraph above
    # states and the assertion enforced a stricter one nobody had written down. It held for as
    # long as every picture here happened to be ChatGPT's. On 2026-11-17 the fourteen duty action
    # pictures and their fourteen Cold Slate twins arrived from Krea, every one of them naming a
    # creator and a source exactly as defaultProvenance says a departure must, and this guard
    # went red on a tree that was doing the right thing. It asks what it always claimed to ask
    # now: a departure is allowed, and it has to be ACCOUNTED FOR.
    art = [k for k in record["files"] if k.startswith(("duty_actions/", "tokens/"))]
    assert art, "no artwork entries to check the default against"
    assert [k for k in art if record["files"][k]["licence"] == "openai-generated"], (
        "no artwork carries the default licence any more, so calling it the default is a claim "
        "about nothing -- either the tree moved on or defaultProvenance is out of date")
    for k in art:
        entry = record["files"][k]
        if entry["licence"] == "openai-generated":
            continue
        assert entry.get("creator"), (
            "%s departs from the stated default and names no creator, so nothing says who made "
            "it" % k)
        assert entry.get("source"), (
            "%s departs from the stated default and names no source, so nothing says why" % k)


def test_a_derived_file_says_what_it_came_from(record):
    """A crop or a rescale is only trustworthy while the thing it was made from is named."""
    for name, entry in record["files"].items():
        mods = entry.get("modifications", "")
        if mods and mods != "none" and not mods.startswith("none"):
            assert entry.get("source"), "%s is modified but names no source" % name


def test_a_generated_asset_is_only_ever_a_copy_of_a_recorded_one(record):
    """The exclusion above, paid for.

    Skipping `generated/` is safe for a duplicate and unsafe for anything else. A generator that
    started writing ORIGINAL artwork into its output directory would slip past the entry check
    entirely, which is the precise failure this module was written to stop -- nine images reached
    the tree unrecorded once already, and none of them was noticed. So every asset under a
    `generated/` directory has to be byte-for-byte a file that is on the record. A copy passes and
    costs nothing; anything new fails here and has to say where it came from.

    Vacuous on a fresh clone, where nothing has been built yet. That is correct: there is nothing
    to vouch for until a generator has run.
    """
    recorded = {}
    for p in _assets():
        if str(p.relative_to(TREE)) in record["files"]:
            recorded.setdefault(hashlib.sha256(p.read_bytes()).hexdigest(),
                                str(p.relative_to(TREE)))
    strays = [str(p.relative_to(TREE)) for p in _generated_assets()
              if hashlib.sha256(p.read_bytes()).hexdigest() not in recorded]
    assert not strays, (
        "%d asset(s) under a generated/ directory are not a copy of anything on the record: %s.\n"
        "Build output is skipped by the entry check on the understanding that it duplicates a "
        "tracked file. These do not, so either the generator is producing original artwork -- in "
        "which case it belongs in the tree with an entry of its own -- or it is deriving a new "
        "image from a recorded one, in which case say so with derivedFrom."
        % (len(strays), ", ".join(strays)))


def test_every_record_carries_a_sha256(record):
    """The hash cannot be optional, because an asset with no hash cannot be checked by anything.

    WRITTEN BECAUSE THE TEST BELOW SAID TO WRITE IT. Its docstring carried the hole for as long
    as the hole existed: verifying recorded hashes is worth little while 98 of 219 entries record
    none, and the missing ones were not a scatter. They were whole families -- all 35 wax seals,
    all 35 of their masters, all 15 token files, and eleven sounds -- filed by passes that simply
    never added the field. A guard that only validates what happens to be present is satisfied by
    deleting the field, which is the wrong direction for it to be easy to satisfy in.

    THE HASHES WERE NOT TAKEN ON TRUST WHEN THEY WERE FILLED IN, and that is the part worth
    keeping in mind if this ever has to be done again. Ordination's v02 crops are the precedent:
    their records described a 1065 x 522 cut while the files were 1071 x 536, and they were
    deliberately left WITHOUT a hash rather than blessed with whatever the files happened to
    contain, because a hash on a file that contradicts its own record reads as verification and
    is the opposite. So before each of the 98 was hashed, its record was checked against the file
    for anything checkable: image dimensions where a record states them, duration and peak for
    every sound, and -- for the seals and tokens, which are the bulk -- the geometry each record
    claims. All 35 shipped seals state they were corrected to 0.906 of their square and measure
    0.9027 to 0.9067; all 35 masters match the pre-correction fraction their shipped record
    names, to within 0.0006, and every stated scale factor reproduces the shipped figure. Nothing
    contradicted anything. The hashes mean what they say from that date; they cannot vouch for
    anything before it, and no hash can.

    AN ABSENT RECORD NEEDS ONE MOST OF ALL. A record whose file is gone exists for exactly one
    reason, which attribution.json states in its own `absentNote`: a sha256 is the only way to
    tell a re-fetched download from a different file. Strip the hash and nothing is left but a
    description.

    Falsified by filing an asset without a hash, or by removing one from an entry.
    """
    import re
    HEX = re.compile(r"^[0-9a-f]{64}$")
    missing, malformed = [], []
    for key, entry in sorted(record["files"].items()):
        got = entry.get("sha256")
        if got is None:
            missing.append("%s (state %s)" % (key, entry.get("state", "present")))
        elif not HEX.match(str(got)):
            malformed.append("%s -> %r" % (key, got))
    assert not missing, (
        "%d record(s) carry no sha256:\n  %s\n"
        "Every entry needs one -- a present file so it can be verified, an absent one so a "
        "re-fetch can be told from a different file. Check the record against the file before "
        "adding it: a hash over something that contradicts its own entry reads as verification."
        % (len(missing), "\n  ".join(missing)))
    assert not malformed, (
        "%d sha256 value(s) are not 64 lowercase hex characters: %s"
        % (len(malformed), "; ".join(malformed)))


def test_a_recorded_sha256_is_the_file_that_is_there(record):
    """A hash that no longer matches its file is worse than no hash: it reads as verification.

    THIS GUARD COULD NOT EXIST UNTIL NOW. Two entries failed it for weeks -- Ordination's v02
    crops, whose records described a 1065 x 522 cut while the files on disk were 1071 x 536, the
    fingerprints of a card geometry that moved twice under them. They were deliberately left
    wrong rather than blessed with whatever hash the files happened to have, so the sweep was run
    by hand and never written down. The files are gone now and the sweep passes, so it becomes a
    test.

    THE SCOPE WAS THE WEAKNESS AND IS NOW COVERED NEXT DOOR. This checks that a recorded hash is
    true, not that one is recorded, and for a long time most entries carried no `sha256` at all
    -- the wax seals and their masters were the bulk of it, 70 of 98. Every record now has one,
    and `test_every_record_carries_a_sha256` is what keeps it that way. The two are separate on
    purpose: one asks whether a claim exists, the other whether it is true, and a single test
    that did both would report the wrong failure half the time.
    """
    checked, wrong = 0, []
    for key, entry in record["files"].items():
        if entry.get("state", "present") != "present" or "sha256" not in entry:
            continue
        path = TREE / key
        if not path.is_file():
            continue                      # the entry-for-a-deleted-file case has its own guard
        checked += 1
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != entry["sha256"]:
            wrong.append("%s\n    recorded %s\n    actual   %s" % (key, entry["sha256"], actual))
    assert checked, "no entry under ui/board_v2/ records a sha256 -- has the field been renamed?"
    assert not wrong, (
        "%d of %d recorded sha256 values do not match the file:\n  %s"
        % (len(wrong), checked, "\n  ".join(wrong)))


def test_a_rewritten_cutout_states_the_ramp_it_was_actually_cut_at(record):
    """A cut-out's record names the luminance ramp it was cut at, and that number can go stale.

    THIS IS THE FAILURE THE RAMP MOVING ALREADY CAUSED. Each knocked-out emblem's record spells
    out the ramp in its `modifications` -- the right place for it, because it is the only thing
    that says how the file on disk was derived from the one beside it. But it is a NUMBER COPIED
    OUT OF A SCRIPT, and when LO and HI moved from 30/180 to 150/215 every one of those sentences
    became false the moment the files were rewritten. Nothing else would have noticed: the hash
    guard next door checks that the bytes are the bytes, and bytes cut at the wrong ramp hash
    perfectly well.

    IT ASKS THIS OF `cutouts/` AND NOTHING ELSE, and the line is not arbitrary. A duty cut-out
    keeps one filename and is REWRITTEN IN PLACE on every run, so its record is a claim about
    whatever the constants say today and has to move with them. The other two trees the knockout
    feeds -- the controls and the tithe resources -- are chosen by VERSION, so a run does not
    rewrite anything: it files a new vNN beside the old one, and each version's record is a claim
    about the day that version was cut. Those records should keep saying the ramp they were cut
    at forever, and the three controls still saying 30 to 180 are CORRECT, not stale: the script
    will not revisit them, because their newest version is already a cut-out with no field left
    to take off. Holding them to today's constants would be demanding that a true record be
    rewritten into a false one.

    SO THE TEST READS BOTH AND COMPARES THEM, rather than naming the pair here. Writing 150 and
    215 into this file would make a third copy of the same two numbers and a third thing to
    forget; the script is what decides, so the script is what is read.
    """
    import re as _re

    script = ROOT / "tools" / "duty_art" / "knockout_icons.py"
    assert script.is_file(), "%s is gone -- has the knockout moved?" % script
    src = script.read_text(encoding="utf-8")
    m = _re.search(r"^LO, HI = ([\d.]+), ([\d.]+)$", src, _re.M)
    assert m, "could not read LO, HI out of %s" % script
    lo, hi = int(float(m.group(1))), int(float(m.group(2)))

    # THE FOLDER THE SCRIPT REWRITES IN PLACE, read from the script rather than typed here, so a
    # rename moves this guard with it instead of quietly emptying it.
    out = _re.search(r'^OUT_DIR = "([^"]+)"$', src, _re.M)
    assert out, "could not read OUT_DIR out of %s" % script
    rewritten = "/%s/" % out.group(1)

    SAYS_A_RAMP = _re.compile(r"alpha ramped from luminance (\d+) to (\d+)")
    stale, found = [], 0
    for key, entry in sorted(record["files"].items()):
        if rewritten not in key:
            continue
        for said in SAYS_A_RAMP.finditer(str(entry.get("modifications", ""))):
            found += 1
            if (int(said.group(1)), int(said.group(2))) != (lo, hi):
                stale.append("%s says %s to %s" % (key, said.group(1), said.group(2)))
    assert found, (
        "no record under %r states a knockout ramp, so this guard is watching nothing. Either "
        "the cut-out entries have lost their `modifications` sentence, or the wording moved and "
        "%r no longer matches it -- fix the pattern rather than deleting the test."
        % (rewritten, SAYS_A_RAMP.pattern))
    assert not stale, (
        "%d of %d %s record(s) state a ramp the knockout no longer cuts at (it is now %d to %d):"
        "\n  %s\n"
        "Rerunning tools/duty_art/knockout_icons.py --write rewrites the FILES; the sentences "
        "that describe them are hand-written and have to move with the constants, or the record "
        "documents a derivation that never happened."
        % (len(stale), found, rewritten, lo, hi, "\n  ".join(stale)))


SLATE_SCRIPT = ROOT / "tools" / "duty_art" / "pilgrim_slate_batch.py"
CHARCOAL_SCRIPT = ROOT / "tools" / "duty_art" / "pilgrim_charcoal_batch.py"

# THE TWO GRADES, AND WHAT IS TRUE OF EACH. A card holds three pictures now: the colour one, the
# Cold Slate twin it rests at, and the Charcoal twin it wears where this seat may not act. Both
# twins are the same kind of thing -- one script, one source picture, one gamma, nothing resized
# -- so they are walked and checked by one pair of functions rather than by two copies that would
# drift the first time either was edited.
GRADES = (
    ("cold", SLATE_SCRIPT, "pilgrim_slate_batch.py", "0.88"),
    ("charcoal", CHARCOAL_SCRIPT, "pilgrim_charcoal_batch.py", "0.84"),
)


def _graded_pairs(folder):
    """Every graded file under one folder name, with the colour file it claims to come from."""
    out = []
    for graded in sorted((TREE / "duty_actions").rglob("%s/*.png" % folder)):
        action = graded.parent.parent
        stem = graded.name.split("_%s_v" % folder)[0]
        colour = sorted(action.glob(stem + "_v*.png"))
        if colour:
            out.append((colour[-1], graded))
    return out


def test_every_action_picture_has_both_of_its_twins(record):
    """A card with a layer missing fails QUIETLY, which is the only reason this is counted.

    The board falls back rather than breaking -- a card with no cold twin is drawn in full colour
    at every state, and one with no charcoal twin behaves as it did before that layer existed --
    because a card that went blank until you pointed at it would be indistinguishable from a
    broken one. That correctness is exactly what makes an omission invisible.

    AND THE FOLDERS TO SKIP COME FROM THE RECORD, which is the point of nonSlotFolders and was
    the thing this test was quietly not doing: it carried its own copy of the list -- masters,
    seals, icons, cutouts -- so the day a fourth kind of folder appeared under an action, all
    fourteen of its files were read as colour action pictures that had lost their twins. That is
    precisely what happened when charcoal/ arrived, and the note on nonSlotFolders describes the
    same failure happening two tools ago.

    Falsify: delete either folder, add a fifteenth action picture without grading it, or hard-code
    the skip list again.
    """
    skip = set(record["nonSlotFolders"])
    assert {"cold", "charcoal"} <= skip, (
        "the graded folders are not listed as non-slot folders, so every walk of this tree will "
        "read them as action pictures: %s" % sorted(skip))
    colour = [k for k in record["files"]
              if k.startswith("duty_actions/")
              and k.endswith(".png") and record["files"][k].get("slot") in ("left", "right")
              and record["files"][k]["state"] == "present"
              and not (set(k.split("/")) & skip)]
    assert colour, "no action pictures on record at all"
    missing = []
    for k in colour:
        action = (TREE / k).parent
        stem = (TREE / k).name.rsplit("_v", 1)[0]
        for folder, _script, _name, _gamma in GRADES:
            if not sorted((action / folder).glob("%s_%s_v*.png" % (stem, folder))):
                missing.append("%s has no %s twin" % (k, folder))
    assert not missing, (
        "%d action picture(s) are missing a graded layer, so their cards silently fall back: %s"
        % (len(missing), ", ".join(missing)))


def test_a_graded_twin_is_what_its_record_says_the_script_made(record):
    """The provenance claim under cold/ and charcoal/, RUN rather than read.

    EVERY ONE OF THESE RECORDS SAYS THE SAME THING: that the file is
    tools/duty_art/pilgrim_slate_batch.py applied to the colour picture named in `derivedFrom`,
    at gamma 0.88, with nothing resized, regenerated or filtered. That is either true of the
    bytes on disk or it is a story, and the difference is one function call -- so it is made.

    IT IS ALSO WHAT THE BOARD'S CROSSFADE RESTS ON. The card fades the colour picture over the
    cold one and the result only reads as colour arriving because the two are the same drawing
    pixel for pixel. A cold file that drifted from its twin -- regenerated, re-exported at
    another size, graded at another gamma -- would still look like a picture and would ghost
    under the fade, which is the kind of wrong nobody reports precisely.

    AND THE CHARCOAL LAYER IS HELD TO THE SAME THING, at its own gamma and through its own
    script. The three pictures stack in one card and the fades between them only read as one
    drawing changing state because all three are the same drawing pixel for pixel.

    Falsify: regrade one file at --gamma 0.9, or re-save it through any editor.
    """
    pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image", reason="Pillow is needed to read the pictures")
    import importlib.util

    for folder, script, name, _gamma in GRADES:
        assert script.is_file(), (
            "the grading script is not at %s, so nothing in %s/ can be reproduced and every "
            "record under it is an unverifiable claim" % (script.relative_to(ROOT), folder))
        spec = importlib.util.spec_from_file_location(name[:-3], script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        # EACH SCRIPT'S OWN ENTRY POINT AND ITS OWN DEFAULT GAMMA. They are separate files with
        # separate names on purpose: the gamma is the one setting that changes the output, and a
        # shared signature would invite one call site to pass the other's.
        grade = getattr(module, "convert_image", None) or module.grade_image

        pairs = _graded_pairs(folder)
        assert pairs, "no %s/ files to check" % folder
        bad = []
        for colour, graded in pairs:
            with Image.open(colour) as src:
                made = grade(src)
            with Image.open(graded) as have:
                if made.tobytes() != have.convert("RGBA").tobytes():
                    bad.append(graded.relative_to(TREE).as_posix())
        assert not bad, (
            "%d of %d %s file(s) are NOT what %s makes from their colour twin, so their records "
            "describe a transform that did not produce them: %s"
            % (len(bad), len(pairs), folder, name, ", ".join(bad)))


def test_a_graded_record_names_the_script_that_made_it(record):
    """The bytes are checked above; this holds that the record points at the thing that was run.

    A file that reproduces and a record that does not say how are two different kinds of right.
    The check above would go on passing if every `reproducibleBy` were deleted tomorrow.

    AND IT HOLDS EACH GRADE TO ITS OWN SCRIPT AND GAMMA, because the two are nearly the same
    transform: a charcoal record naming the slate script at 0.88 would describe something that
    does exist and did not make this file, which is a worse kind of wrong than a blank.
    """
    seen = {folder: 0 for folder, _s, _n, _g in GRADES}
    for name, entry in record["files"].items():
        for folder, _script, script_name, gamma in GRADES:
            if "/%s/" % folder not in name:
                continue
            seen[folder] += 1
            assert entry.get("derivedFrom"), (
                "%s does not say which picture it was graded from" % name)
            assert script_name in (entry.get("reproducibleBy") or ""), (
                "%s does not name the script that makes it" % name)
            said = (entry.get("modifications") or "") + (entry.get("reproducibleBy") or "")
            assert gamma in said, (
                "%s does not state its gamma, which is the one setting that changes the output"
                % name)
            other = [g for f, _s, _n, g in GRADES if f != folder]
            assert not [g for g in other if g in said], (
                "%s states the other grade's gamma, so its record describes a transform that "
                "did not make it" % name)
    for folder, count in seen.items():
        assert count, "no %s/ records at all, so this guard checked nothing" % folder
