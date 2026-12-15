# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""An integer past what a double holds (`10**400`), as a bound, a level, a divisor or a value,
and an infinite bound, are read exactly: an inclusion over them returns a verdict and never
raises, and is never proven where the validators refute it."""
from typing import Annotated, Literal

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import ConfigDict, Field, create_model  # noqa: E402

from tests._never_proven import admits, assert_refuted_and_never_proven  # noqa: E402

BIG = 10 ** 400


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


AT_MOST_ZERO = _obj({"type": "integer", "maximum": 0})
CASES = {
    "an integer into a maximum of 10**400": (
        _obj({"type": "integer"}), _obj({"type": "integer", "maximum": BIG}), {"x": BIG + 1}),
    "a number into a maximum of 10**400": (
        _obj({"type": "number"}), _obj({"type": "number", "maximum": BIG}), {"x": BIG + 1}),
    "an enum of 10**400 into a maximum of 0": (_obj({"enum": [BIG]}), AT_MOST_ZERO, {"x": BIG}),
    "a const of 10**400 into a maximum of 0": (_obj({"const": BIG}), AT_MOST_ZERO, {"x": BIG}),
    "a multipleOf 10**400 into a maximum of 0": (
        _obj({"type": "integer", "multipleOf": BIG, "minimum": 1}), AT_MOST_ZERO, {"x": BIG}),
    "a Literal of 10**400 into a maximum of 0": (
        create_model("A", __config__=ConfigDict(strict=True), x=(Literal[BIG], ...)),
        AT_MOST_ZERO, {"x": BIG}),
    "a strict float into a float bounded below by minus infinity": (
        create_model("A", __config__=ConfigDict(strict=True), x=(float, ...)),
        create_model("B", __config__=ConfigDict(strict=True),
                     x=(Annotated[float, Field(ge=float("-inf"))], ...)), {"x": float("nan")}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_a_number_past_the_double_range_never_raises(name):
    assert_refuted_and_never_proven(*CASES[name])


def test_a_proof_beside_a_level_past_the_double_range_never_raises():
    from mathema_language import smt
    older, newer = _obj({"type": "integer", "minimum": 0, "maximum": 0}), _obj({"enum": [BIG, 0]})
    assert admits(older, {"x": 0}) and admits(newer, {"x": 0})
    assert smt._schema_inclusion(older, newer).verdict in ("proven", "unknown")
