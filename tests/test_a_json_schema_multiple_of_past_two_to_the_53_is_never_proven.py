# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""The JSON Schema validator checks `multipleOf` on a float in float arithmetic, where a divisor
past 2**53 rounds; an inclusion that such a rounded check breaks is never proven."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("jsonschema")

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


M = 2 ** 53 + 1
CASES = {
    "the multiples up to 2**54 into the two exact ones": (
        _obj({"type": "integer", "minimum": 0, "maximum": 2 ** 54, "multipleOf": M}),
        _obj({"enum": [0, M]}), {"x": 2.0 ** 54}),
    "the multiples up to 2**54 into an integer enum": (
        _obj({"type": "integer", "minimum": 0, "maximum": 2 ** 54, "multipleOf": M}),
        _obj({"type": "integer", "enum": [0, M]}), {"x": 2.0 ** 53}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_an_inclusion_float_arithmetic_breaks_is_never_proven(name):
    assert_refuted_and_never_proven(*CASES[name])
