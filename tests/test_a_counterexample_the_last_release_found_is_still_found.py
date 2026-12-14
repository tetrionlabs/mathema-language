# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A counterexample is still found when the solver's first candidate is one the validators do
not confirm, a list level holding numbers is read, and a counterexample on an integer field is
reported as an int."""
from enum import Enum

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import ConfigDict, create_model  # noqa: E402

from tests._never_proven import admits  # noqa: E402

FORBID = ConfigDict(extra="forbid")


class Number(int, Enum):
    A = 1


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


CASES = {
    "an enum of 1 into a lax int that forbids other keys": (
        _obj({"enum": [1]}), create_model("B", __config__=FORBID, x=(int, ...))),
    "a JSON Schema integer into a lax int that forbids other keys": (
        _obj({"type": "integer"}), create_model("B", __config__=FORBID, x=(int, ...))),
    "an enum of 1 into a lax int enum that forbids other keys": (
        _obj({"enum": [1]}), create_model("B", __config__=FORBID, x=(Number, ...))),
    "a list level holding 1 into one holding true": (
        _obj({"enum": [[1]]}), _obj({"enum": [[True]]})),
}


@pytest.mark.parametrize("name", list(CASES))
def test_the_counterexample_is_still_found(name):
    from mathema_language import smt
    older, newer = CASES[name]
    result = smt._schema_inclusion(older, newer)
    assert result.verdict == "falsified", str(result)
    assert admits(older, result.witness) and not admits(newer, result.witness)


def test_a_counterexample_on_an_integer_field_is_an_int():
    from mathema_language import smt
    result = smt._schema_inclusion(_obj({"type": "integer"}),
                                   _obj({"type": "integer", "minimum": 0}))
    assert result.verdict == "falsified", str(result)
    assert type(result.witness["x"]) is int, result.witness
