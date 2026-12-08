# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""`L[jsonl]` is the JSON Lines documents: lines separated by `\\n`
alone, each one JSON value `json.loads` reads, with a final `\\n`
allowed. A `\\r` belongs to its line, where JSON reads it as whitespace,
so a CRLF document is a member. The empty document holds zero records
and is a member; a blank line, or a line of whitespace alone, is not a
JSON value and leaves its document out, so `"\\n"` is outside. A raw
U+2028, U+2029 or U+0085 inside a string is part of its line, and the
probe tries those first, since `str.splitlines` splits there. The
`lines` refinement counts records, and `depth`, `nodes` and `width`
measure the largest line."""
import random

import pytest

pytest.importorskip("mathema")

from mathema.domain import parse_binding  # noqa: E402

from mathema_language._surface import resolve_language  # noqa: E402


def _language(text):
    return resolve_language(parse_binding(f"s in {text}")[1].pieces[0])


INSIDE = [
    ("", "the empty document"),
    ("0\n", "one line ending in a newline"),
    ("0", "one line with no final newline"),
    ('{"a": 1}\n[2]\n"s"\n', "lines of different kinds"),
    ("0\n1", "two lines, the last with no final newline"),
    ("0\r\n1\r\n", "CRLF line ends"),
    ("0\n1\r\n", "mixed line ends"),
    ("0\r", "a carriage return on the last line, JSON whitespace"),
    ('"a b"\n', "U+2028 inside a string"),
    ('[" "]\n', "U+2029 inside a string"),
    ('{"k": "\x85"}\n', "U+0085 inside a string"),
    ("NaN\n", "a NaN line, which json.loads reads"),
    (' 0 \n', "a value with spaces around it"),
]

OUTSIDE = [
    ("\n", "one blank line"),
    ("\n\n", "two blank lines"),
    ("0\n\n", "a blank line after a record"),
    ("0\n\n1\n", "a blank line between records"),
    ("0\n \n1\n", "a line of a space alone"),
    ("\r\n", "a line of a carriage return alone"),
    ("﻿0\n", "a leading byte-order mark"),
    ('{\n  "a": 0\n}\n', "a document written across lines"),
    ("0 1\n", "two values on one line"),
    ("0 1\n", "U+2028 outside a string"),
]


@pytest.mark.parametrize("text, why", INSIDE, ids=[w for _, w in INSIDE])
def test_a_member(text, why):
    assert _language("L[jsonl]").contains(text), why


@pytest.mark.parametrize("text, why", OUTSIDE, ids=[w for _, w in OUTSIDE])
def test_not_a_member(text, why):
    assert not _language("L[jsonl]").contains(text), why


def test_every_draw_is_a_member_and_draws_vary_in_records():
    language = _language("L[jsonl]")
    rng = random.Random(0)
    drawn = [language.sample(rng) for _ in range(100)]
    assert all(language.contains(s) for s in drawn)
    counts = {s.count("\n") for s in drawn}
    assert len(counts) >= 3, counts
    assert any(s and not s.endswith("\n") for s in drawn)
    assert any(s.endswith("\n") for s in drawn)


def test_the_hazards_try_line_separators_inside_strings_first():
    hazards = [h.value for h in _language("L[jsonl]").hazards()]
    first = hazards[:3]
    for ch in (" ", " ", "\x85"):
        assert any(ch in h for h in first), (ch, first)


@pytest.mark.parametrize("text", ["", "0\n", "0", "0\r\n1\r\n", "0\n1"])
def test_the_hazards_hold_the_line_cases(text):
    hazards = [h.value for h in _language("L[jsonl]").hazards()]
    assert text in hazards, hazards[:12]


def test_every_hazard_is_a_member():
    language = _language("L[jsonl]")
    assert all(language.contains(h.value) for h in language.hazards())


def test_outside_draws_include_a_blank_line_and_are_never_members():
    language = _language("L[jsonl]")
    rng = random.Random(0)
    found = [language.outside(rng) for _ in range(60)]
    assert all(v is None or not language.contains(v) for v in found)
    assert any(isinstance(v, str) and ("\n\n" in v or v == "\n") for v in found), found


def test_shrinking_drops_whole_records_and_keeps_members():
    language = _language("L[jsonl]")
    text = '{"a": [1, 2]}\n"x"\n3\n'
    smaller = list(language.shrink(text))
    assert all(language.contains(s) for s in smaller)
    assert '"x"\n3\n' in smaller or '{"a": [1, 2]}\n3\n' in smaller
    assert "" in smaller


def rows_by_splitlines(text: str) -> list:
    """Records read with str.splitlines, as many JSON Lines readers do."""
    import json
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def test_a_reader_that_splits_with_splitlines_is_falsified():
    from mathema.conjecture import check_conjectures, claim
    (found,) = check_conjectures(rows_by_splitlines,
                                 [claim("for text in L[jsonl], is_language_defined(text)")])
    assert found.verdict == "falsified", (found.verdict, found.note)
    witness = str(found.counterexample)
    assert any(ch in witness for ch in ("\\u2028", "\\u2029", "\\x85")), witness


def test_lines_counts_records():
    language = _language("L[jsonl, lines <= 2]")
    assert language.contains("")
    assert language.contains("0\n1\n")
    assert language.contains("0\n1")
    assert not language.contains("0\n1\n2\n")
    assert not language.contains("\n")


def test_the_document_at_the_lines_bound_is_a_hazard():
    language = _language("L[jsonl, lines in [2, 4]]")
    hazards = [h.value for h in language.hazards()]
    assert any(h.count("\n") == 4 and language.contains(h) for h in hazards), hazards
    assert "" not in hazards
    rng = random.Random(0)
    for _ in range(30):
        s = language.sample(rng)
        assert language.contains(s)


def test_lines_on_a_language_that_is_not_json_lines_is_refused():
    with pytest.raises(Exception, match="jsonl"):
        _language("L[unicode, lines <= 2]")


def test_the_structure_keys_measure_the_largest_line():
    language = _language("L[jsonl, depth <= 1]")
    assert language.contains("[0]\n[1]\n")
    assert not language.contains("[0]\n[[1]]\n")
    assert language.contains("")
    wide = _language("L[jsonl, width <= 2]")
    assert wide.contains("[0, 1]\n[2, 3]\n")
    assert not wide.contains("[0]\n[1, 2, 3]\n")


def test_jsonl_states_why_it_has_no_regular_term():
    form = _language("L[jsonl]").to_json()
    assert "term" not in form
    assert "no_term" in form and form["no_term"]
