# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""Under draft 2020-12 an `integer` admits a float with no fractional part (`1.0`), and an
`enum` or `const` matches a number of either kind by value but never a boolean; an inclusion
such a float breaks is never proven."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import ConfigDict, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


STRICT_INT = create_model("StrictInt", __config__=ConfigDict(strict=True), x=(int, ...))
CASES = {
    "a bounded integer into a strict pydantic int": (
        _obj({"type": "integer", "minimum": 1, "maximum": 1}), STRICT_INT, {"x": 1.0}),
    "an enum of one number into a strict pydantic int": (
        _obj({"enum": [1]}), STRICT_INT, {"x": 1.0}),
    "an integer enum into a strict pydantic int": (
        _obj({"type": "integer", "enum": [1, 2]}), STRICT_INT, {"x": 2.0}),
    "an integer into an enum of whole floats it does not list": (
        _obj({"type": "integer", "minimum": 0, "maximum": 1}), _obj({"enum": [0, 1, True]}),
        None),
}


@pytest.mark.parametrize("name", [n for n in CASES if CASES[n][2] is not None])
def test_an_inclusion_a_whole_float_breaks_is_never_proven(name):
    assert_refuted_and_never_proven(*CASES[name])


def test_an_enum_holding_true_still_holds_one_and_one_point_zero():
    from mathema_language import smt

    from tests._never_proven import admits
    older, newer, _ = CASES["an integer into an enum of whole floats it does not list"]
    for value in (0, 1, 0.0, 1.0):
        assert admits(older, {"x": value}) and admits(newer, {"x": value})
    assert smt._schema_inclusion(older, newer).verdict != "falsified"
