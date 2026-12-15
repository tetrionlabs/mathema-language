# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A pydantic field setting can change what the field accepts (`validate_default=True` checks a
default the record leaves out, a `discriminator` picks a union arm), so an inclusion over a field
with a setting the reading does not know is never proven."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import Field, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402

CASES = {
    "validate_default on the newer side": (
        create_model("A", x=(int, 0)),
        create_model("B", x=(int, Field(default="a", validate_default=True))), {}),
    "coerce_numbers_to_str on a field": (
        create_model("A", x=(str, Field(coerce_numbers_to_str=True))),
        {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]}, {"x": 1}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_a_field_setting_the_reading_does_not_know_is_never_ignored(name):
    assert_refuted_and_never_proven(*CASES[name])


def test_every_field_setting_is_read_or_declined():
    from pydantic.fields import FieldInfo

    from mathema_language.schema import _validators
    for name in FieldInfo.__slots__:
        if name.startswith("_") or name in ("annotation", "metadata"):
            continue
        assert name in _validators.READ_FIELD_SETTINGS or name in _validators.DECLINED_FIELD_SETTINGS, name
