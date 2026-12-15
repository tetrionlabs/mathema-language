# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""Over parsed JSON values, a strict pydantic field of a type JSON never yields (a `Decimal`, a
`UUID`, a date or time, bytes, a tuple, a set, an `Enum`) admits no value at all, since strict
mode takes only an instance of the type; an inclusion into such a field is never proven."""
import datetime
import uuid
from decimal import Decimal

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import ConfigDict, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402

STRICT = ConfigDict(strict=True)


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


CASES = {
    "an integer into a strict Decimal": (
        _obj({"type": "integer", "minimum": 0, "maximum": 1}),
        create_model("B", __config__=STRICT, x=(Decimal, ...)), {"x": 1}),
    "a number into a strict Decimal": (
        _obj({"type": "number", "minimum": 0, "maximum": 1}),
        create_model("B", __config__=STRICT, x=(Decimal, ...)), {"x": 0.5}),
    "a string into a strict UUID": (
        _obj({"type": "string"}), create_model("B", __config__=STRICT, x=(uuid.UUID, ...)),
        {"x": "12345678-1234-5678-1234-567812345678"}),
    "a string into a strict date": (
        _obj({"type": "string"}), create_model("B", __config__=STRICT, x=(datetime.date, ...)),
        {"x": "2026-01-01"}),
    "an array into a strict tuple": (
        _obj({"type": "array", "items": {"type": "integer"}, "maxItems": 0}),
        create_model("B", __config__=STRICT, x=(tuple[int, ...], ...)), {"x": []}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_an_inclusion_into_a_field_no_json_value_meets_is_never_proven(name):
    assert_refuted_and_never_proven(*CASES[name])
