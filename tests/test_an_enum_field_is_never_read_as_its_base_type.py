# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A pydantic field typed by an `Enum` admits its members' values, not every value of the type
the enum derives from (`int`, `str`), so an inclusion into such a field is never proven by
reading it as that type."""
from enum import Enum

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import ConfigDict, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402

STRICT = ConfigDict(strict=True)
LAX = ConfigDict(extra="forbid")


class Number(int, Enum):
    A = 1


class Word(str, Enum):
    A = "a"


CASES = {
    "a strict int into a strict int enum": (
        create_model("A", __config__=STRICT, x=(int, ...)),
        create_model("B", __config__=STRICT, x=(Number, ...)), {"x": 2}),
    "a lax int into a lax int enum": (
        create_model("A", __config__=LAX, x=(int, ...)),
        create_model("B", __config__=LAX, x=(Number, ...)), {"x": 2}),
    "a strict str into a strict str enum": (
        create_model("A", __config__=STRICT, x=(str, ...)),
        create_model("B", __config__=STRICT, x=(Word, ...)), {"x": "b"}),
    "a JSON Schema string into a str enum": (
        {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]},
        create_model("B", x=(Word, ...)), {"x": "b"}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_an_enum_field_is_never_read_as_its_base_type(name):
    assert_refuted_and_never_proven(*CASES[name])
