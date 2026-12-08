# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A JSON Schema whose top level is a string (`type: string` with a
`pattern`, `minLength` or `maxLength`) reads as a text language, with
no new word: its members are exactly the strings the jsonschema
validator accepts, `pattern` read as `re.search` reads it, and it
states the regular-language term of those strings, so mathema decides
`subset` between two such schemas, and between one and the package's
other text languages. Any other keyword on the string is refused by
name."""
import random

import pytest

pytest.importorskip("jsonschema")
pytest.importorskip("mathema")

from mathema.domain import parse_binding  # noqa: E402

from mathema_language._surface import resolve_language  # noqa: E402
from mathema_language.schema.adaptors.jsonschema import adapt  # noqa: E402
from tests import _json_lists_shapes as shapes  # noqa: E402

HERE = "tests._json_lists_shapes"


def _language(text):
    return resolve_language(parse_binding(f"s in {text}")[1].pieces[0])


def _validator_agrees(schema, language, texts):
    import jsonschema
    check = jsonschema.Draft202012Validator(schema)
    for text in texts:
        assert language.contains(text) == check.is_valid(text), text


TEXTS = ["", "ABC-1", "ABC-12345", "abc-1", "ABC-", "xABC-1", "ABC-1\n", "ABC-1x",
         "ABCD-1", "A-1", "ABC-1234567", "ÉBC-1", "ABC-١"]


@pytest.mark.parametrize("name", ["SKU", "CODE", "SHORT", "SHORT_SKU"])
def test_membership_is_the_validator_s(name):
    schema = getattr(shapes, name)
    language = adapt(schema)
    assert language.kind == "string"
    _validator_agrees(schema, language, TEXTS)
    assert not language.contains(5)


@pytest.mark.parametrize("name", ["SKU", "CODE", "SHORT", "SHORT_SKU"])
def test_every_draw_and_hazard_is_a_member(name):
    language = adapt(getattr(shapes, name))
    rng = random.Random(0)
    assert all(language.contains(language.sample(rng)) for _ in range(40))
    assert all(language.contains(h.value) for h in language.hazards())


def test_the_language_resolves_by_its_module_name():
    language = _language(f"L[{HERE}.SKU]")
    assert language.contains("ABC-7")


def test_the_language_states_a_term():
    assert "term" in adapt(shapes.SKU).to_json()
    assert "term" in adapt(shapes.SHORT_SKU).to_json()


@pytest.mark.parametrize("keyword, extra", [
    ("format", {"format": "email"}),
    ("enum", {"enum": ["a"]}),
    ("const", {"const": "a"}),
    ("not", {"not": {"pattern": "a"}}),
    ("contentEncoding", {"contentEncoding": "base64"}),
])
def test_a_keyword_the_text_language_does_not_read_is_refused_by_name(keyword, extra):
    with pytest.raises(ValueError, match=keyword):
        adapt({"type": "string", "pattern": "a", **extra})


def _relation(text):
    from mathema.conjecture import check_conjectures, claim
    (found,) = check_conjectures(shapes.sku_number, [claim(text)])
    return found


def test_subset_between_two_string_schemas_is_decided():
    pytest.importorskip("z3")
    proven = _relation(f"L[{HERE}.SKU] subset L[{HERE}.CODE]")
    assert proven.verdict == "proven", (proven.verdict, proven.note)
    refuted = _relation(f"L[{HERE}.CODE] subset L[{HERE}.SKU]")
    assert refuted.verdict == "falsified", (refuted.verdict, refuted.note)


def test_subset_with_a_length_bound_is_decided():
    pytest.importorskip("z3")
    assert _relation(f"L[{HERE}.SHORT_SKU] subset L[{HERE}.SKU]").verdict == "proven"
    assert _relation(f"L[{HERE}.SKU] subset L[{HERE}.SHORT_SKU]").verdict == "falsified"


def test_a_claim_over_the_string_schema_runs_the_function():
    from mathema.conjecture import check_conjectures, claim
    (found,) = check_conjectures(shapes.sku_number, [claim(f"for code in L[{HERE}.SKU], f(code) >= 0")])
    assert found.verdict in ("holds", "proven"), (found.verdict, found.note)
