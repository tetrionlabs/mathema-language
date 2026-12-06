# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""The empty array is the JSON document a function summing, averaging
or taking the largest of a list meets first, so `L[json]` tries it
among its hazards, beside the empty object, and so does a structure
refinement that admits it."""
import pytest

pytest.importorskip("mathema")

from mathema.domain import parse_binding  # noqa: E402

from mathema_language._surface import resolve_language  # noqa: E402


def _language(text):
    return resolve_language(parse_binding(f"s in {text}")[1].pieces[0])


@pytest.mark.parametrize("language", ["L[json]", "L[json, depth <= 6]", "L[json, width <= 3]"])
def test_the_empty_array_is_a_hazard(language):
    values = [h.value for h in _language(language).hazards()]
    assert "[]" in values, values
    assert "{}" in values, values


def test_a_bound_that_leaves_out_the_empty_array_leaves_out_its_hazard():
    values = [h.value for h in _language("L[json, width >= 1]").hazards()]
    assert "[]" not in values, values
