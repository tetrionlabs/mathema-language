# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""Validation a class writes for itself (`model_post_init`, a `model_validator` in any mode, a
`__get_pydantic_core_schema__` of its own, a dataclass `__post_init__`) can refuse what its
fields admit, so an inclusion into such a class is never proven."""
from dataclasses import dataclass
from typing import Any

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import BaseModel, ConfigDict, create_model, model_validator  # noqa: E402

from tests._never_proven import admits  # noqa: E402

STRICT = ConfigDict(strict=True)


class PostInit(BaseModel):
    x: int

    def model_post_init(self, context: Any) -> None:
        if self.x > 5:
            raise ValueError("too big")


class After(BaseModel):
    x: int

    @model_validator(mode="after")
    def small(self):
        if self.x > 5:
            raise ValueError("too big")
        return self


class Before(BaseModel):
    x: int

    @model_validator(mode="before")
    @classmethod
    def small(cls, data):
        if isinstance(data, dict) and isinstance(data.get("x"), int) and data["x"] > 5:
            raise ValueError("too big")
        return data


class Wrap(BaseModel):
    x: int

    @model_validator(mode="wrap")
    @classmethod
    def small(cls, data, handler):
        model = handler(data)
        if model.x > 5:
            raise ValueError("too big")
        return model


class Outer(BaseModel):
    inner: PostInit


@dataclass
class Checked:
    x: int

    def __post_init__(self) -> None:
        if self.x > 5:
            raise ValueError("too big")


STRICT_INT = create_model("A", __config__=STRICT, x=(int, ...))
CASES = {
    "model_post_init": (STRICT_INT, PostInit, {"x": 6}),
    "an after model validator": (STRICT_INT, After, {"x": 6}),
    "a before model validator": (STRICT_INT, Before, {"x": 6}),
    "a wrap model validator": (STRICT_INT, Wrap, {"x": 6}),
    "model_post_init on a nested model": (
        create_model("A", __config__=STRICT, inner=(create_model("I", __config__=STRICT, x=(int, ...)), ...)),
        Outer, {"inner": {"x": 6}}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_custom_model_validation_is_never_proven_past(name):
    from mathema_language import smt
    older, newer, witness = CASES[name]
    assert admits(older, witness) and not admits(newer, witness)
    assert smt._schema_inclusion(older, newer).verdict != "proven"


def test_a_dataclass_post_init_is_never_proven_past():
    from mathema_language import smt
    from mathema_language.schema.adaptors import adapt_row
    older = {"type": "object", "properties": {"x": {"type": "integer"}}, "required": ["x"]}
    assert not smt._admits(adapt_row(Checked), {"x": 6})
    assert smt._schema_inclusion(older, Checked).verdict != "proven"
