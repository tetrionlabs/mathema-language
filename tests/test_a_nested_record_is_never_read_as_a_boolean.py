# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A nested record is a value of its own kind: a field that holds a record is never taken to
hold a boolean, so an inclusion between a record and a boolean is not proven."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("jsonschema")

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402


def _obj(prop, **extra):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"], **extra}


CASES = {
    "an empty record against a boolean": (
        _obj({"type": "object", "properties": {}}), _obj({"type": "boolean"}), {"x": {}}),
    "a record of optional fields against a boolean": (
        _obj({"type": "object", "properties": {"y": {"type": "integer"}}}),
        _obj({"type": "boolean"}), {"x": {}}),
    "a boolean against a record": (
        _obj({"type": "boolean"}), _obj({"type": "object", "properties": {}}), {"x": True}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_a_record_and_a_boolean_are_never_proven_included(name):
    assert_refuted_and_never_proven(*CASES[name])
