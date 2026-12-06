# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""`json.loads` reads the bare literals `NaN`, `Infinity` and
`-Infinity`, so they are members of `L[json]`, and each is one value.
The structure measures read off the text count each as one node and
one leaf, the same as the parsed value, so a structure refinement keeps
a document holding them exactly when its parsed value fits."""
import json

import pytest

pytest.importorskip("mathema")

from mathema.domain import parse_binding  # noqa: E402

from mathema_language._surface import resolve_language  # noqa: E402
from mathema_language.text.json_structure import scan  # noqa: E402
from mathema_language.vocabulary import tree  # noqa: E402


def _language(text):
    return resolve_language(parse_binding(f"s in {text}")[1].pieces[0])


@pytest.mark.parametrize("text", [
    "NaN", "Infinity", "-Infinity", "[NaN, Infinity]", '{"a": -Infinity}',
    "[NaN,-Infinity,Infinity,1e309,-0.0]", '[{"x": NaN}, [Infinity]]',
])
def test_the_text_measures_agree_with_the_parsed_value(text):
    value = json.loads(text)
    assert scan(text) == (tree.depth(value), tree.nodes(value),
                          tree.width(value), tree.leaves(value))


@pytest.mark.parametrize("language,text", [
    ("L[json, width <= 2]", "[NaN, Infinity]"),
    ("L[json, nodes <= 1]", "Infinity"),
    ("L[json, nodes >= 1]", "NaN"),
    ("L[json, nodes <= 2]", "[-Infinity]"),
    ("L[json, width <= 1]", '{"a": -Infinity}'),
])
def test_a_structure_refinement_keeps_a_document_with_a_bare_literal(language, text):
    assert _language(language).contains(text)


@pytest.mark.parametrize("language,text", [
    ("L[json, width <= 1]", "[NaN, Infinity]"),
    ("L[json, nodes <= 2]", "[NaN, NaN]"),
])
def test_a_structure_refinement_still_leaves_out_a_document_past_its_bound(language, text):
    assert not _language(language).contains(text)
