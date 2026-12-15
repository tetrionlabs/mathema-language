# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A pydantic model that admits other keys can type their values (`__pydantic_extra__:
dict[str, int]`), so an inclusion into it is never proven by reading the other keys as open."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")

from pydantic import BaseModel, ConfigDict, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402


class TypedExtra(BaseModel):
    model_config = ConfigDict(extra="allow")
    __pydantic_extra__: dict[str, int]
    x: int


def test_an_inclusion_into_typed_extra_values_is_never_proven():
    older = create_model("A", __config__=ConfigDict(extra="allow"), x=(int, ...))
    assert_refuted_and_never_proven(older, TypedExtra, {"x": 1, "z": "a"})
