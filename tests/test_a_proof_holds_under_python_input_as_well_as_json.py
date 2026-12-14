# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A record can reach a validator as JSON or as Python objects, and the two admit different
values: a lax pydantic `list` admits a tuple and a lax `str` admits bytes, and the JSON Schema
validator matches `Decimal(1)` to an `enum` of 1 and admits it for a `number`. An inclusion is
proven only where it holds under both inputs, and is otherwise unknown with a reason that names
Python input."""
from decimal import Decimal

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import ConfigDict, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402

STRICT = ConfigDict(strict=True)


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


CASES = {
    "a lax list of text into a strict one, given a tuple": (
        create_model("A", x=(list[str], ...)), create_model("B", __config__=STRICT, x=(list[str], ...)),
        {"x": ("a",)}),
    "a lax list of text into a JSON Schema array, given a tuple": (
        create_model("A", x=(list[str], ...)),
        _obj({"type": "array", "items": {"type": "string"}}), {"x": ("a",)}),
    "a lax str into a JSON Schema string, given bytes": (
        create_model("A", x=(str, ...)), _obj({"type": "string"}), {"x": b"a"}),
    "a lax str into a strict str, given bytes": (
        create_model("A", x=(str, ...)), create_model("B", __config__=STRICT, x=(str, ...)),
        {"x": b"a"}),
    "an enum of 1 into a JSON Schema integer, given Decimal(1)": (
        _obj({"enum": [1]}), _obj({"type": "integer"}), {"x": Decimal(1)}),
    "a number in [1, 1] into a JSON Schema integer, given Decimal(1)": (
        _obj({"type": "number", "minimum": 1, "maximum": 1}), _obj({"type": "integer"}),
        {"x": Decimal(1)}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_an_inclusion_python_input_breaks_is_never_proven(name):
    from mathema_language import smt
    assert_refuted_and_never_proven(*CASES[name])
    result = smt._schema_inclusion(*CASES[name][:2])
    if result.verdict == "unknown":
        assert "Python input" in result.reason, result.reason
