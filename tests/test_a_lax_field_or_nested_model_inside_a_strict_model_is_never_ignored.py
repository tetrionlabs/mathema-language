# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""Strictness is read field by field and model by model: a field marked `strict=False` inside a
strict model, and a lax model nested in a strict one, convert their input (the text "1" for an
int), so an inclusion such a conversion breaks is never proven."""
from typing import Annotated

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import BaseModel, ConfigDict, Field, Strict, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402

STRICT = ConfigDict(strict=True)


class LaxInner(BaseModel):
    y: int


class StrictInner(BaseModel):
    model_config = ConfigDict(strict=True)
    y: int


NESTED_JSON = {"type": "object", "required": ["x"], "properties": {"x": {
    "type": "object", "properties": {"y": {"type": "integer"}}, "required": ["y"]}}}

CASES = {
    "a field with strict=False": (
        create_model("A", __config__=STRICT, x=(int, Field(strict=False))),
        create_model("B", __config__=STRICT, x=(int, ...)), {"x": "1"}),
    "a field with Strict(False)": (
        create_model("A", __config__=STRICT, x=(Annotated[int, Strict(False)], ...)),
        create_model("B", __config__=STRICT, x=(int, ...)), {"x": "1"}),
    "a lax model nested in a strict one, into a strict nested model": (
        create_model("A", __config__=STRICT, x=(LaxInner, ...)),
        create_model("B", __config__=STRICT, x=(StrictInner, ...)), {"x": {"y": "1"}}),
    "a lax model nested in a strict one, into a JSON Schema": (
        create_model("A", __config__=STRICT, x=(LaxInner, ...)), NESTED_JSON, {"x": {"y": "1"}}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_a_lax_part_of_a_strict_model_is_never_ignored(name):
    assert_refuted_and_never_proven(*CASES[name])
