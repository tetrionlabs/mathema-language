# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A JSON Schema whose `$schema` names a dialect other than draft 2020-12 is validated by that
dialect's rules (draft 4 has no `const`, a boolean `exclusiveMinimum` and an `integer` that
refuses `1.0`), so an inclusion between such schemas is never proven by reading them as draft
2020-12, and asking returns an answer rather than an error."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("jsonschema")

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402

DRAFT4 = "http://json-schema.org/draft-04/schema#"
DRAFT7 = "http://json-schema.org/draft-07/schema#"


def _obj(prop, dialect=None):
    out = {"type": "object", "properties": {"x": prop}, "required": ["x"]}
    if dialect:
        out["$schema"] = dialect
    return out


CASES = {
    "a draft 4 const, which draft 4 ignores": (
        _obj({"type": "integer", "const": 4}, DRAFT4),
        _obj({"type": "integer", "maximum": 4}, DRAFT4), {"x": 5}),
    "a 2020-12 integer into a draft 4 one": (
        _obj({"type": "integer", "enum": [1]}),
        _obj({"type": "integer", "enum": [1]}, DRAFT4), {"x": 1.0}),
    "a draft 4 boolean exclusiveMinimum": (
        _obj({"type": "integer", "minimum": 0}, DRAFT4),
        _obj({"type": "integer", "minimum": 0, "exclusiveMinimum": True}, DRAFT4), {"x": 0}),
    "a draft 7 const in a nested schema": (
        _obj({"type": "integer", "maximum": 9}),
        _obj({"type": "integer", "maximum": 9, "not": {"const": 5}}, DRAFT7), {"x": 5}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_an_inclusion_across_dialects_is_never_proven(name):
    assert_refuted_and_never_proven(*CASES[name])
