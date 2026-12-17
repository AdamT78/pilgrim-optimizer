"""The reader that turns a folder of recordings into a list of things to look at.

A RECORDER IS WORTH NOTHING UNTIL SOMETHING READS IT. Five hundred generated games are five
hundred files nobody opens. What makes them work is a list saying which three have a draw that
fell over, which one the player marked, and which one shows a board that said one thing and sent
another.

AND THE FINDING WORTH HAVING IS THE DERIVED ONE. The board writes what it was SHOWING beside
what it SENT; the decision that follows carries the turn's own fields. A board showing a hire and
a decision that does not carry it cannot both be right -- and neither side knows it alone, which
is why nothing on the board can report it and this can.
"""

from __future__ import annotations

import json

from tools import read_recordings
from tools.board_server import recording


def _setup(**more):
    return dict({"line": "setup", "format": recording.FORMAT, "player_count": 2, "seed": 1,
                 "scenario": {"x": 1}, "rules": {"commit": "abc", "configs": "sha256:one"}},
                **more)


def _decision(n, **fields):
    return {"line": "decision", "n": n, "kind": "action", "decision_id": "turn:%d" % n,
            "seat": "player_one", "role": "human", "fields": dict({"resolution": "x"}, **fields)}


def _sent(hire=None):
    return {"line": "event", "kind": "sent", "ms": 100, "after": 0,
            "decision": "action", "decision_id": "turn:0",
            "showing": {"hire": hire, "duty": "clerical", "slot": "actionA", "tithe": None}}


def _said(lines, **more):
    return dict({"setup": _setup(), "lines": lines, "torn": 0,
                 "decisions": [one for one in lines if one.get("line") == "decision"],
                 "events": [one for one in lines if one.get("line") == "event"]}, **more)


def test_a_game_with_nothing_in_it_says_nothing():
    """The common case, and the one a reader has to get right to be worth running.

    Falsify: report a finding for an ordinary game; report the absence of one as a finding.
    """
    said = _said([_setup(), _sent(), _decision(0)])
    assert read_recordings.findings(said) == [], (
        "an ordinary game was reported as having something in it")


def test_a_mark_is_found_with_its_words_and_where_it_was_made():
    """What somebody chose to flag is the first thing a reader should surface.

    AND A BARE MARK IS STILL A FINDING. It carries no words on purpose -- something went wrong
    and there was no time to write -- so a reader that needed words would drop exactly the marks
    made in a hurry.

    Falsify: skip a mark with no text; lose the words; lose where in the game it was made.
    """
    lines = [_setup(), _decision(0),
             {"line": "event", "kind": "marked", "ms": 900, "after": 1,
              "text": "the Chapel did not take"},
             {"line": "event", "kind": "marked", "ms": 950, "after": 1, "text": ""}]
    found = read_recordings.findings(_said(lines))
    assert [one["kind"] for one in found] == ["marked", "marked"], (
        "the marks were read as %s" % [one["kind"] for one in found])
    assert found[0]["detail"] == "the Chapel did not take", (
        "a mark lost its words: %r" % found[0]["detail"])
    assert found[0]["after"] == 1, "a mark lost where it was made: %r" % found[0]["after"]
    assert found[1]["detail"], "a bare mark was reported with nothing to show for it"


def test_the_two_faults_that_have_names_are_found_by_them():
    """And by their names rather than by matching the sentence they also carry.

    A READER THAT WENT LOOKING FOR PROSE would stop finding these the day somebody improved the
    wording, which is the whole reason the board writes a kind on them.

    Falsify: match on the text; drop the building a hire names; drop where a draw fell over.
    """
    lines = [_setup(),
             {"line": "event", "kind": "hire_put_down", "ms": 10, "after": 0,
              "building": "chapel"},
             {"line": "event", "kind": "draw_fell_over", "ms": 20, "after": 0,
              "where": "drawRoundPanel", "message": "reading 'steps' of null"}]
    found = {one["kind"]: one for one in read_recordings.findings(_said(lines))}
    assert set(found) == {"hire_put_down", "draw_fell_over"}, (
        "the named faults were read as %s" % sorted(found))
    assert "chapel" in found["hire_put_down"]["detail"], (
        "the hire that went down is not named: %r" % found["hire_put_down"]["detail"])
    assert "drawRoundPanel" in found["draw_fell_over"]["detail"], (
        "the draw that fell over does not say where: %r" % found["draw_fell_over"]["detail"])


def test_a_board_showing_a_hire_the_turn_did_not_carry():
    """The one finding neither side of the file knows on its own.

    THE DECISION IS THE ONE AFTER THE REPORT. The board writes what it is sending BEFORE the
    engine takes it, so the pair is made by walking the file in order -- and a reader matching on
    the decision id alone would pair a report with a turn the player sent twice.

    Falsify: compare the report with the decision before it; report a hire that WAS carried;
    report a turn that hired something the board never showed as the same fault.
    """
    carried = _said([_setup(), _sent("chapel"), _decision(0, hired_building_id="chapel")])
    assert read_recordings.findings(carried) == [], (
        "a hire the turn did carry was reported as lost")

    lost = _said([_setup(), _sent("chapel"), _decision(0, hired_building_id=None)])
    found = read_recordings.findings(lost)
    assert [one["kind"] for one in found] == ["shown_but_not_sent"], (
        "a hire the turn did not carry was read as %s" % [one["kind"] for one in found])
    assert "chapel" in found[0]["detail"] and "nothing" in found[0]["detail"], (
        "the finding does not say what was shown and what went: %r" % found[0]["detail"])

    # ---- AND A DIFFERENT BUILDING IS THE SAME FAULT, because the pair still cannot both be
    # right -- and that one is harder to see by eye than a hire that simply vanished.
    swapped = _said([_setup(), _sent("chapel"), _decision(0, hired_building_id="mill")])
    assert [one["kind"] for one in read_recordings.findings(swapped)] == ["shown_but_not_sent"]


def test_a_turn_the_engine_refused_is_not_a_finding():
    """A report with no decision after it is the engine declining, not the board lying.

    Falsify: report every unanswered press; carry a report past the next decision and pair it
    with a turn it was never about.
    """
    refused = _said([_setup(), _sent("chapel")])
    assert read_recordings.findings(refused) == [], (
        "a turn the engine refused was reported as a board that lied")

    # ---- AND A REPORT IS SPENT ON THE DECISION THAT FOLLOWS IT. A second decision with no
    # report of its own must not be paired with the first one's.
    after = _said([_setup(), _sent("chapel"), _decision(0, hired_building_id="chapel"),
                   _decision(1, hired_building_id=None)])
    assert read_recordings.findings(after) == [], (
        "a later turn was judged against a report that was not about it")

    # ---- AND A PRESS THAT SHOWS NO HIRE REPLACES ONE THAT DID. The player pressed Hire, changed
    # their mind and pressed again with nothing hired; the second report is the one the turn
    # that follows is about, and a reader still holding the first would report a fault from a
    # press the player had already replaced.
    again = _said([_setup(), _sent("chapel"), _sent(None), _decision(0, hired_building_id=None)])
    assert read_recordings.findings(again) == [], (
        "a report the player replaced was judged against the turn that followed the new one")


def test_half_written_lines_and_rules_that_have_moved_are_said():
    """Both are about whether the file can be trusted rather than about the game in it.

    A RECORDING PLAYED UNDER RULES THIS CHECKOUT NO LONGER HAS replays into a different game, and
    a reader that said nothing would have somebody chasing a fault nobody caused.

    Falsify: ignore torn lines; compare the stamp with itself; report a stamp that matches.
    """
    torn = _said([_setup()], torn=2)
    found = read_recordings.findings(torn, rules={"configs": "sha256:one"})
    assert [one["kind"] for one in found] == ["torn"], (
        "the torn lines were read as %s" % [one["kind"] for one in found])
    assert "2" in found[0]["detail"], "the count of torn lines is lost: %r" % found[0]["detail"]

    moved = read_recordings.findings(_said([_setup()]), rules={"configs": "sha256:another"})
    assert [one["kind"] for one in moved] == ["rules_moved"], (
        "a recording played under other rules was read as %s"
        % [one["kind"] for one in moved])
    assert read_recordings.findings(_said([_setup()]),
                                    rules={"configs": "sha256:one"}) == [], (
        "a recording played under these very rules was reported as having moved")


def test_the_reader_walks_a_folder_and_answers_for_a_build(tmp_path, capsys):
    """One line a game, the findings under it, and a count at the end.

    AND `--strict` IS FOR A BUILD TO FAIL ON, which is what makes five hundred generated games
    worth generating: nobody reads a report, and everybody reads a red build.

    Falsify: answer zero when something was found; print a game with nothing in it under
    --quiet; count a finding twice.
    """
    # STAMPED WITH THIS CHECKOUT'S OWN RULES, so the only findings are the ones being tested.
    # A file stamped with anything else is a `rules_moved` of its own -- correct, and not what
    # this is about.
    here = _setup(rules={"commit": "abc", "configs": recording._configs_digest()})
    clean = tmp_path / "2026-12-17_120000_2p_seed1.jsonl"
    clean.write_text("\n".join(json.dumps(line) for line in
                               [here, _sent(), _decision(0)]) + "\n", encoding="utf-8")
    bad = tmp_path / "2026-12-17_120001_2p_seed2.jsonl"
    bad.write_text("\n".join(json.dumps(line) for line in
                             [dict(here, seed=2), _sent("chapel"),
                              _decision(0, hired_building_id=None),
                              {"line": "event", "kind": "marked", "ms": 5, "after": 1,
                               "text": "this one"}]) + "\n", encoding="utf-8")

    assert read_recordings.main([str(tmp_path)]) == 0, "a plain read answered non-zero"
    said = capsys.readouterr().out
    assert "seed 1" in said and "seed 2" in said, "not every recording was listed:\n%s" % said

    assert read_recordings.main([str(tmp_path), "--strict"]) == 1, (
        "a folder with a finding in it answered zero to --strict")
    said = capsys.readouterr().out
    assert "showed a hire" in said, "the finding is not in the report:\n%s" % said
    assert "marked by hand" in said, "the mark is not in the report:\n%s" % said

    read_recordings.main([str(tmp_path), "--quiet"])
    said = capsys.readouterr().out
    assert "seed 2" in said, "--quiet dropped the recording with something in it:\n%s" % said
    assert "seed 1" not in said, "--quiet listed a recording with nothing in it:\n%s" % said


def test_an_empty_folder_is_not_a_failure(tmp_path, capsys):
    """Falsify: raise on an empty folder; answer non-zero for one under --strict."""
    assert read_recordings.main([str(tmp_path), "--strict"]) == 0
    assert "no recordings" in capsys.readouterr().out
