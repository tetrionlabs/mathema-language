# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""The JSON Schema validator admits NaN for a number however it is bounded, since NaN compares
false with every bound, and refuses it for an `enum` or `const`; an inclusion that NaN breaks is
never proven."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("jsonschema")

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


NAN = {"x": float("nan")}
CASES = {
    "a closed interval into its points": (
        _obj({"type": "number", "minimum": 0, "maximum": 0}),
        _obj({"type": "number", "enum": [0, 0.0]}), NAN),
    "a bounded number into an integer": (
        _obj({"type": "number", "minimum": 0, "maximum": 0}), _obj({"type": "integer"}), NAN),
    "a closed interval into a const": (
        _obj({"type": "number", "minimum": 0, "maximum": 0}),
        _obj({"type": "number", "const": 0}), NAN),
}


@pytest.mark.parametrize("name", list(CASES))
def test_an_inclusion_nan_breaks_is_never_proven(name):
    assert_refuted_and_never_proven(*CASES[name])
