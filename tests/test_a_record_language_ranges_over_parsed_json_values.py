# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A record language ranges over parsed JSON values by default: what `json.loads` returns, handed
to the validator. A proof says so, every counterexample is such a value, and the reading of
Python input (bytes for a lax `str`, a tuple for a lax `list`, an instance of a nested model, a
`Decimal` the JSON Schema validator matches by value), kept for a language over Python objects,
declines what that input breaks."""
import json
from decimal import Decimal

import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import BaseModel, ConfigDict, Field, create_model  # noqa: E402

from tests._never_proven import admits  # noqa: E402

STRICT = ConfigDict(strict=True)


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


class Inner(BaseModel):
    model_config = STRICT
    y: int


NESTED = _obj({"type": "object", "properties": {"y": {"type": "integer"}}, "required": ["y"]})

#: inclusions that hold over parsed JSON values and fail for a Python value, which follows
CASES = {
    "a lax list of text into a strict one": (
        create_model("A", x=(list[str], ...)),
        create_model("B", __config__=STRICT, x=(list[str], ...)), ("a",)),
    "a lax list of text into a JSON Schema array": (
        create_model("A", x=(list[str], ...)),
        _obj({"type": "array", "items": {"type": "string"}}), ("a",)),
    "a lax str into a JSON Schema string": (
        create_model("A", x=(str, ...)), _obj({"type": "string"}), b"a"),
    "a lax str with a length into a JSON Schema string": (
        create_model("A", x=(str, Field(max_length=9))),
        _obj({"type": "string", "maxLength": 9}), b"a"),
    "a lax str into a strict str": (
        create_model("A", x=(str, ...)), create_model("B", __config__=STRICT, x=(str, ...)), b"a"),
    "an enum of 1 into a JSON Schema integer": (_obj({"enum": [1]}), _obj({"type": "integer"}),
                                               Decimal(1)),
    "a nested model into a JSON Schema object": (
        create_model("A", __config__=STRICT, x=(Inner, ...)), NESTED, Inner(y=1)),
}


@pytest.mark.parametrize("name", list(CASES))
def test_a_proof_over_parsed_json_values_says_so(name):
    from mathema_language import smt
    older, newer, python_value = CASES[name]
    assert admits(older, {"x": python_value}) and not admits(newer, {"x": python_value})
    result = smt._schema_inclusion(older, newer)
    assert result.verdict == "proven", str(result)
    assert "parsed JSON values" in result.premise, result.premise


@pytest.mark.parametrize("name", list(CASES))
def test_the_python_input_reading_declines_what_python_input_breaks(name):
    from mathema_language import smt
    from mathema_language.schema import _validators
    from mathema_language.schema.adaptors import adapt_row
    older, newer, _ = CASES[name]
    branches = [smt._branches(x if hasattr(x, "ecosystem") else adapt_row(x)) for x in (older, newer)]
    reason = _validators.python_input_unread(*branches)
    assert reason is not None and "Python input" in reason, reason


WITNESS_CASES = [
    (_obj({"type": "integer"}), _obj({"type": "integer", "minimum": 0})),
    (_obj({"type": "number"}), _obj({"type": "integer"})),
    (_obj({"type": "number", "minimum": 0, "maximum": 0}), _obj({"type": "integer"})),
    (_obj({"type": "integer"}), create_model("B", __config__=STRICT, x=(int, ...))),
    (_obj({"type": "string"}), _obj({"type": "string", "maxLength": 1})),
    (_obj({"type": "array", "items": {"type": "integer"}}),
     _obj({"type": "array", "items": {"type": "integer"}, "maxItems": 0})),
    (_obj({"type": "object", "properties": {"y": {"type": "integer"}}, "required": ["y"]}),
     _obj({"type": "object", "properties": {"y": {"type": "integer", "maximum": 0}},
           "required": ["y"]})),
    (create_model("A", x=(Decimal, Field(max_digits=4, decimal_places=2))),
     create_model("B", x=(Decimal, Field(max_digits=4, decimal_places=1)))),
    (create_model("A", x=(Decimal, Field(ge=0))), create_model("B", x=(Decimal, Field(ge=1)))),
    (create_model("A", x=(float, ...)), create_model("B", x=(float, Field(le=0)))),
]


def _parsed(value):
    """Whether `value` is something `json.loads` returns (NaN and the infinities included, as
    Python's `json` reads them): it serialises, and holds only JSON's kinds of value."""
    try:
        json.dumps(value)
    except (TypeError, ValueError):
        return False
    return _kinds(value)


def _kinds(value):
    if isinstance(value, dict):
        return all(isinstance(k, str) and _kinds(v) for k, v in value.items())
    if isinstance(value, list):
        return all(_kinds(v) for v in value)
    return value is None or isinstance(value, (bool, int, float, str))


@pytest.mark.parametrize("older, newer", WITNESS_CASES)
def test_every_counterexample_is_a_parsed_json_value(older, newer):
    from mathema_language import smt
    result = smt._schema_inclusion(older, newer)
    if result.verdict == "falsified":
        assert _parsed(result.witness), result.witness
        assert admits(older, result.witness) and not admits(newer, result.witness)
