# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A witness drawn from `L[json]` is shrunk by its structure before its
characters: every value inside a document is a document on its own, so
the first smaller members offered are the values along the document's
deepest path, the innermost container first, then half its nesting, a quarter and
so on down to one level less. A document nested ten thousand deep
reaches a shallow member within a few candidates, and a falsified claim
whose witness is that document is settled in seconds."""
import json
import signal
import textwrap
from itertools import islice

import pytest

pytest.importorskip("mathema")

from mathema.conjecture import check_conjectures, claim  # noqa: E402
from mathema.languages import resolve_language  # noqa: E402

from mathema_language.text.json_structure import scan  # noqa: E402


def _deepest_hazard():
    language = resolve_language("json")
    return language, max((h.value for h in language.hazards()), key=lambda v: scan(v)[0])


def test_the_first_candidates_are_values_along_the_deepest_path():
    language, deep = _deepest_hazard()
    depth = scan(deep)[0]
    assert depth > 5000
    first = list(islice(language.shrink(deep), 4))
    assert all(language.contains(c) for c in first)
    depths = [scan(c)[0] for c in first]
    assert depths[0] <= 1, depths
    assert depth - depth // 2 in depths, depths
    assert len(set(first)) == len(first)


@pytest.mark.parametrize("text,inner", [
    ('{"a": [1, {"b": [[2]]}], "c": 3}', '[2]'),
    ('[0, [1, [2, [3]]], 4]', '[3]'),
])
def test_the_values_offered_lie_along_the_deepest_path(text, inner):
    language = resolve_language("json")
    candidates = list(islice(language.shrink(text), 6))
    assert candidates[0] == inner, candidates
    for c in candidates:
        json.loads(c)


def test_a_scalar_document_still_shrinks_by_its_characters():
    language = resolve_language("json")
    assert "0" in list(language.shrink("10"))


def _module(tmp_path, source):
    import importlib.util
    import sys
    p = tmp_path / "json_shrink_fns.py"
    p.write_text(textwrap.dedent(source))
    spec = importlib.util.spec_from_file_location("json_shrink_fns", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["json_shrink_fns"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_a_claim_falsified_over_json_is_settled_promptly(tmp_path):
    mod = _module(tmp_path, '''
        import json

        def total(text: str) -> float:
            """The sum of a JSON array of numbers."""
            return sum(json.loads(text))
    ''')

    class Expired(BaseException):
        pass

    def expire(signum, frame):
        raise Expired("the claim was not settled within 120 seconds")

    previous = signal.signal(signal.SIGALRM, expire)
    signal.alarm(120)
    try:
        (result,) = check_conjectures(mod.total, [claim("for text in L[json], f(text) >= 0")])
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
    assert result.verdict == "falsified", (result.verdict, result.note)
