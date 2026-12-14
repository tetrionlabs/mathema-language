# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A pydantic `Literal` admits every value equal to one of its levels under Python's `==`, in
strict mode too: `Literal[1]` admits `True` and `1.0`, and `Literal[True]` admits `1`. An
inclusion such a value breaks is never proven."""
from typing import Literal

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import ConfigDict, create_model  # noqa: E402

from tests._never_proven import admits, assert_refuted_and_never_proven  # noqa: E402

STRICT = ConfigDict(strict=True)


def _model(name, annotation):
    return create_model(name, __config__=STRICT, x=(annotation, ...))


CASES = {
    "Literal[1] into a strict int": (
        _model("One", Literal[1]), _model("Int", int), {"x": True}),
    "Literal[1] into a JSON Schema integer": (
        _model("One", Literal[1]),
        {"type": "object", "properties": {"x": {"type": "integer"}}, "required": ["x"]},
        {"x": True}),
    "Literal[True] into a strict bool": (
        _model("Yes", Literal[True]), _model("Bool", bool), {"x": 1}),
    "Literal[0] into a strict int": (
        _model("Zero", Literal[0]), _model("Int", int), {"x": 0.0}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_an_inclusion_an_equal_value_breaks_is_never_proven(name):
    assert_refuted_and_never_proven(*CASES[name])


def test_a_literal_is_still_included_in_itself():
    from mathema_language import smt
    one = _model("One", Literal[1])
    for value in (1, True, 1.0):
        assert admits(one, {"x": value})
    assert smt._schema_inclusion(one, _model("Again", Literal[1])).verdict == "proven"
