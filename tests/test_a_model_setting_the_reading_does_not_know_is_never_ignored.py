# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A pydantic model setting can change what the model accepts (`coerce_numbers_to_str` admits
the number 1 for a `str`), so an inclusion from a model carrying a setting the reading does not
know is never proven."""
import pytest

pytest.importorskip("z3")
pytest.importorskip("pydantic")
pytest.importorskip("jsonschema")

from pydantic import ConfigDict, create_model  # noqa: E402

from tests._never_proven import assert_refuted_and_never_proven  # noqa: E402

COERCE = ConfigDict(coerce_numbers_to_str=True)
CASES = {
    "coerce_numbers_to_str into a JSON Schema string": (
        create_model("A", __config__=COERCE, x=(str, ...)),
        {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]}, {"x": 1}),
    "coerce_numbers_to_str into a lax str": (
        create_model("A", __config__=COERCE, x=(str, ...)), create_model("B", x=(str, ...)),
        {"x": 1}),
    "coerce_numbers_to_str into a strict str": (
        create_model("A", __config__=COERCE, x=(str, ...)),
        create_model("B", __config__=ConfigDict(strict=True), x=(str, ...)), {"x": 1}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_a_setting_the_reading_does_not_know_is_never_ignored(name):
    assert_refuted_and_never_proven(*CASES[name])
