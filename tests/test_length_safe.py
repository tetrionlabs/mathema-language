# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""`is_length_safe(s)`: the long and pathological members of the
declared language reach the body; an unguarded crash on one falsifies
with a shrunk witness that stays inside the language, a body that
copes holds, and the postfix spelling reparses."""
import textwrap

import pytest

pytest.importorskip("mathema")

from mathema.conjecture import check_conjectures, claim  # noqa: E402


def _load(tmp_path, body, name="length_fns"):
    import importlib.util
    p = tmp_path / f"{name}.py"
    p.write_text(textwrap.dedent(body))
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _one(fn, law):
    (p,) = check_conjectures(fn, [claim(law, route="best")])
    return p


def test_an_unguarded_crash_on_a_long_member_falsifies(tmp_path):
    mod = _load(tmp_path, '''
        def depth(s: str) -> int:
            """The nesting depth, counted recursively."""
            if not s:
                return 0
            return depth(s[1:]) + (1 if s[0] == "(" else 0)
    ''')
    p = _one(mod.depth, "for s in L[ascii], is_length_safe(s)")
    assert p.verdict == "falsified", (p.verdict, p.note)
    assert "RecursionError" in p.counterexample and "inside L[ascii]" in p.counterexample
    assert p.route == "probe:minimal_example"


def test_a_body_that_copes_holds(tmp_path):
    mod = _load(tmp_path, '''
        def depth(s: str) -> int:
            """The nesting depth, counted with a loop."""
            level = best = 0
            for ch in s:
                level += 1 if ch == "(" else -1 if ch == ")" else 0
                best = max(best, level)
            return best
    ''')
    p = _one(mod.depth, "for s in L[ascii], is_length_safe(s)")
    assert p.verdict == "holds", (p.verdict, p.note, p.counterexample)


def test_a_deliberate_rejection_is_not_a_crash(tmp_path):
    mod = _load(tmp_path, '''
        def bounded(s: str) -> int:
            """Refuses anything past a kibibyte."""
            if len(s) > 1024:
                raise ValueError("too long")
            return len(s)
    ''')
    p = _one(mod.bounded, "for s in L[unicode], is_length_safe(s)")
    assert p.verdict == "holds", (p.verdict, p.note)


def test_the_postfix_spelling_and_the_undeclared_language(tmp_path):
    cj = claim("s is length safe")
    assert cj.relation == "is_length_safe" and cj.lhs == "s"
    mod = _load(tmp_path, '''
        def depth(s: str) -> int:
            """The nesting depth, counted recursively."""
            if not s:
                return 0
            return depth(s[1:]) + 1
    ''')
    p = _one(mod.depth, "is_length_safe(s)")
    assert p.verdict == "falsified" and "inside L[unicode]" in p.counterexample


def test_a_recursion_witness_is_the_whole_member_and_overflows_from_any_depth(tmp_path):
    import ast
    import sys
    mod = _load(tmp_path, '''
        def depth(s: str) -> int:
            """The nesting depth, counted recursively."""
            if not s:
                return 0
            return depth(s[1:]) + 1
    ''')
    (p,) = check_conjectures(mod.depth, [claim("for s in L[ascii], is_length_safe(s)")])
    text = p.counterexample or p.note
    start = text.index("s = ") + len("s = ")
    end = text.index(" (", start)
    value = ast.literal_eval(text[start:end])
    assert isinstance(value, str) and value.isascii()
    # one frame per character: past the recursion limit it overflows wherever the call starts
    assert len(value) > sys.getrecursionlimit()
    with pytest.raises(RecursionError):
        mod.depth(value)


def test_a_crash_only_past_the_rerun_literal_reads_unknown_with_its_length(tmp_path):
    import re
    mod = _load(tmp_path, '''
        def deep(s: str) -> int:
            """The length, counted by recursing once per chunk of 64 characters."""
            if len(s) <= 64:
                return len(s)
            return deep(s[64:]) + 64
    ''')
    p = _one(mod.deep, "for s in L[ascii], is_length_safe(s)")
    said = f"{p.note} {p.counterexample or ''}"
    assert p.verdict == "unknown", (p.verdict, said[:400])
    assert "RecursionError" in said and "characters" in said, said[:400]
    assert not re.search(r"'[^']{4097,}'", said)
