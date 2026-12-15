# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A `const` or `enum` on the object schema itself narrows the records it admits, so an
inclusion into such a schema is never proven by reading its properties alone."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("jsonschema")

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402


def _obj(prop, **extra):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"], **extra}


STR = {"type": "string"}
CASES = {
    "root enum": (_obj(STR), _obj(STR, enum=[{"x": "a"}]), {"x": "b"}),
    "root const": (_obj(STR), _obj(STR, const={"x": "a"}), {"x": "b"}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_a_root_value_keyword_is_never_ignored(name):
    assert_refuted_and_never_proven(*CASES[name])
