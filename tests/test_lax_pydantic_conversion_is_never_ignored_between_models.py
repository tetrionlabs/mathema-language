# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A pydantic model in lax mode admits input it converts (the text "1" for an int, "yes" for a
bool), so an inclusion of a lax model into a model that converts less, a strict one or one of
other field types, is never proven."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")

from pydantic import BaseModel, ConfigDict, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402

FORBID = ConfigDict(extra="forbid")
STRICT = ConfigDict(extra="forbid", strict=True)


class LaxInner(BaseModel):
    y: int


class StrictInner(BaseModel):
    model_config = ConfigDict(strict=True)
    y: int


CASES = {
    "a lax bool into a strict model's bool": (
        create_model("A", __config__=FORBID, x=(bool, ...)),
        create_model("B", __config__=STRICT, x=(bool, ...)), {"x": "yes"}),
    "a lax int into a strict model's int": (
        create_model("A", __config__=FORBID, x=(int, ...)),
        create_model("B", __config__=STRICT, x=(int, ...)), {"x": "1"}),
    "a lax bool into a lax int": (
        create_model("A", __config__=FORBID, x=(bool, ...)),
        create_model("B", __config__=FORBID, x=(int, ...)), {"x": "yes"}),
    "a lax nested model into a strict one": (
        create_model("A", __config__=FORBID, x=(LaxInner, ...)),
        create_model("B", __config__=FORBID, x=(StrictInner, ...)), {"x": {"y": "1"}}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_an_inclusion_a_lax_conversion_breaks_is_never_proven(name):
    assert_refuted_and_never_proven(*CASES[name])
