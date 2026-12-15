# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""An inclusion between records whose patterns hold Unicode word classes and word boundaries
(`\\b`, `\\w`, `\\d`) returns within its backstop, `unknown` when the backstop stops it, and
never proves what the validator refutes."""
import json
import subprocess
import sys
import textwrap

import pytest

pytest.importorskip("z3")
pytest.importorskip("jsonschema")

from tests._never_proven import admits  # noqa: E402

#: the backstop each inclusion here runs under, in seconds
BACKSTOP = 8

#: the seconds one inclusion may take here: its backstop, and the time to start a process
LIMIT = 60

CASES = {
    r"\bx into x": (r"\bx", "x", None),
    r"x\b into x": (r"x\b", "x", None),
    r"x into \bx": ("x", r"\bx", "ax"),
    r"\Bx into x": (r"\Bx", "x", None),
    r"\wx into x": (r"\wx", "x", None),
    r"\d into \w": (r"\d", r"\w", None),
    r"^\w+$ into ^a": (r"^\w+$", "^a", "b"),
}


def _obj(pattern):
    return {"type": "object", "properties": {"x": {"type": "string", "pattern": pattern}},
            "required": ["x"]}


@pytest.mark.parametrize("name", list(CASES))
def test_a_word_class_pattern_is_decided_in_bounded_time(name):
    older, newer, refuting = CASES[name]
    program = textwrap.dedent(f"""
        import json
        from mathema_language import smt
        r = smt._schema_inclusion({_obj(older)!r}, {_obj(newer)!r}, backstop_seconds={BACKSTOP})
        print(json.dumps([r.verdict, r.reason, r.witness]))
    """)
    run = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True,
                         timeout=LIMIT)
    assert run.returncode == 0, run.stderr[-2000:]
    verdict, reason, witness = json.loads(run.stdout.strip().splitlines()[-1])
    if refuting is not None:
        assert admits(_obj(older), {"x": refuting}) and not admits(_obj(newer), {"x": refuting})
        assert verdict != "proven", reason
    if verdict == "falsified":
        assert admits(_obj(older), witness) and not admits(_obj(newer), witness)
