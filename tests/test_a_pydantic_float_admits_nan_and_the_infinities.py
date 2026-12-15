# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A pydantic `float` admits NaN and the infinities unless it says otherwise (`allow_inf_nan`
defaults to true, and `json.loads` reads `NaN`, `Infinity` and `1e309`), NaN only where no bound
applies; an inclusion one of them breaks is never proven, whichever side the pydantic field is on."""
from typing import Annotated

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import ConfigDict, Field, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402

STRICT = ConfigDict(strict=True)
NAN, INF = float("nan"), float("inf")
BIGGEST = 1.7976931348623157e308


def _model(name, annotation):
    return create_model(name, __config__=STRICT, x=(annotation, ...))


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


CASES = {
    "a float into a JSON Schema number at most 10": (
        _model("A", float), _obj({"type": "number", "maximum": 10}), {"x": INF}),
    "a float at least 0 into one at most 10 too": (
        _model("A", Annotated[float, Field(ge=0)]),
        _model("B", Annotated[float, Field(ge=0, le=10)]), {"x": INF}),
    "a JSON Schema number at least 0 into a float at least 0": (
        _obj({"type": "number", "minimum": 0}), _model("B", Annotated[float, Field(ge=0)]),
        {"x": NAN}),
    "a float into one with allow_inf_nan=False": (
        _model("A", float), _model("B", Annotated[float, Field(allow_inf_nan=False)]), {"x": NAN}),
    "a float into one bounded by minus infinity": (
        _model("A", float), _model("B", Annotated[float, Field(ge=-INF)]), {"x": NAN}),
    "a float into one bounded by both infinities": (
        _model("A", float), _model("B", Annotated[float, Field(ge=-INF, le=INF)]), {"x": NAN}),
    "a float into one within the finite doubles": (
        _model("A", float), _model("B", Annotated[float, Field(ge=-BIGGEST, le=BIGGEST)]),
        {"x": NAN}),
    "a float into a JSON Schema number within the finite doubles": (
        _model("A", float), _obj({"type": "number", "minimum": -BIGGEST, "maximum": BIGGEST}),
        {"x": INF}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_an_inclusion_a_non_finite_float_breaks_is_never_proven(name):
    assert_refuted_and_never_proven(*CASES[name])
