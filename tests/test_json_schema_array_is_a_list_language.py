# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A JSON Schema whose top level is an array reads as a language of
lists. Its items are the language of the `items` schema; `minItems`,
`maxItems` and `uniqueItems` bound its members, in membership and in
every draw; any other keyword at the top of the array is refused by
name. Its hazards hold the empty list, one item, the list at each bound
and a long list; it shrinks a list by dropping items and simplifying
the ones left; and a claim over it lands on the function's verdict."""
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


def _draws(language, n=60, seed=0):
    rng = random.Random(seed)
    return [language.sample(rng) for _ in range(n)]


def test_an_array_schema_adapts_to_a_language_of_lists():
    language = adapt(shapes.BASKET)
    assert language is not None
    assert language.kind == "sequence"
    assert language.contains([])
    assert language.contains([{"sku": "a", "price": 1.5}])
    assert not language.contains({"sku": "a", "price": 1.5})
    assert not language.contains([{"sku": "a", "price": 101}])
    assert not language.contains([{"sku": "a"}])


def test_the_language_resolves_by_its_module_name():
    language = _language(f"L[{HERE}.BASKET]")
    assert language.kind == "sequence"
    assert language.contains([{"sku": "", "price": 0}])


def test_min_and_max_items_bound_membership():
    language = adapt(shapes.SMALL_BASKET)
    one = {"sku": "a", "price": 1}
    assert not language.contains([])
    assert language.contains([one])
    assert language.contains([one] * 3)
    assert not language.contains([one] * 4)


@pytest.mark.parametrize("schema", [shapes.BASKET, shapes.SMALL_BASKET, shapes.PRICES,
                                    shapes.FEW_PRICES, shapes.TAGS, shapes.REFERRED])
def test_every_draw_is_a_member(schema):
    language = adapt(schema)
    for value in _draws(language):
        assert isinstance(value, list)
        assert language.contains(value), value


def test_draws_reach_lists_of_several_lengths():
    lengths = {len(v) for v in _draws(adapt(shapes.BASKET), n=120)}
    assert len(lengths) >= 3, lengths
    assert max(lengths) <= 5


def test_unique_items_bound_membership_and_draws():
    language = adapt(shapes.TAGS)
    assert not language.contains(["a", "a"])
    assert language.contains(["a", "b"])
    for value in _draws(language):
        assert len(set(value)) == len(value), value


@pytest.mark.parametrize("keyword, extra", [
    ("prefixItems", {"prefixItems": [{"type": "integer"}]}),
    ("contains", {"contains": {"type": "integer"}}),
    ("minContains", {"contains": {"type": "integer"}, "minContains": 2}),
    ("unevaluatedItems", {"unevaluatedItems": False}),
    ("enum", {"enum": [[1]]}),
    ("not", {"not": {"maxItems": 0}}),
])
def test_a_keyword_the_list_language_does_not_read_is_refused_by_name(keyword, extra):
    schema = {"type": "array", "items": {"type": "integer"}, **extra}
    with pytest.raises(ValueError, match=keyword):
        adapt(schema)


def test_items_given_as_a_boolean_are_refused():
    with pytest.raises(ValueError, match="items"):
        adapt({"type": "array", "items": False})


def test_a_nullable_array_is_not_read_as_a_list_language():
    with pytest.raises(ValueError, match="type"):
        adapt({"type": ["array", "null"], "items": {"type": "integer"}})


def test_hazards_hold_the_empty_list_one_item_and_the_bounds():
    language = adapt(shapes.BASKET)
    values = [h.value for h in language.hazards()]
    assert all(language.contains(v) for v in values)
    assert [] in values
    assert any(len(v) == 1 for v in values)
    assert any(len(v) == 5 for v in values)


def test_a_list_at_the_lower_bound_is_a_hazard_and_the_empty_list_is_not_when_left_out():
    language = adapt(shapes.SMALL_BASKET)
    values = [h.value for h in language.hazards()]
    assert [] not in values
    assert any(len(v) == 1 for v in values)
    assert any(len(v) == 3 for v in values)


def test_an_unbounded_list_has_a_long_list_among_its_hazards():
    values = [h.value for h in adapt(shapes.PRICES).hazards()]
    assert max(len(v) for v in values) >= 1000


def test_item_hazards_are_tried_inside_a_one_item_list():
    values = [h.value for h in adapt(shapes.PRICES).hazards()]
    assert [100] in values or [100.0] in values
    assert [0] in values or [0.0] in values


def test_a_duplicate_item_is_a_hazard_where_duplicates_are_allowed():
    language = adapt(shapes.PRICES)
    hazards = language.hazards()
    assert any(h.kind == "duplicate" and len(h.value) == 2 and h.value[0] == h.value[1]
               for h in hazards)
    unique = adapt(shapes.TAGS).hazards()
    assert not any(h.kind == "duplicate" for h in unique)


def test_outside_draws_are_not_members():
    language = adapt(shapes.SMALL_BASKET)
    rng = random.Random(1)
    found = [language.outside(rng) for _ in range(20)]
    assert any(v is not None for v in found)
    assert all(not language.contains(v) for v in found if v is not None)


def test_shrinking_drops_items_and_keeps_members():
    language = adapt(shapes.BASKET)
    value = [{"sku": "abc", "price": 50.5}, {"sku": "d", "price": 7}, {"sku": "", "price": 3}]
    smaller = list(language.shrink(value))
    assert smaller
    assert all(language.contains(v) for v in smaller)
    assert any(len(v) < len(value) for v in smaller)
    assert [] in smaller


def test_a_list_with_items_referred_to_by_name_reads_the_definition():
    language = adapt(shapes.REFERRED)
    assert language.contains([{"qty": 3}])
    assert not language.contains([{"qty": 0}])
    assert not language.contains([])


def test_the_persisted_form_is_the_array_schema():
    form = adapt(shapes.SMALL_BASKET).to_json()
    assert form["type"] == "array"
    assert form["minItems"] == 1 and form["maxItems"] == 3


def _verdict(fn, text):
    from mathema.conjecture import check_conjectures, claim
    (found,) = check_conjectures(fn, [claim(text)])
    return found


def test_a_claim_over_the_list_language_holds_where_the_function_does():
    found = _verdict(shapes.basket_total, f"for xs in L[{HERE}.BASKET], f(xs) <= 500")
    assert found.verdict in ("holds", "proven"), (found.verdict, found.note)


def test_a_claim_over_the_list_language_is_falsified_at_the_empty_list():
    found = _verdict(shapes.dearest, f"for xs in L[{HERE}.BASKET], f(xs) >= 0")
    assert found.verdict == "falsified", (found.verdict, found.note)
    assert "[]" in str(found.counterexample), found.counterexample


def test_a_function_s_output_list_is_checked_against_a_list_language():
    held = _verdict(shapes.identity, f"for xs in L[{HERE}.SMALL_BASKET], f(xs) in L[{HERE}.BASKET]")
    assert held.verdict in ("holds", "proven"), (held.verdict, held.note)
    broken = _verdict(shapes.identity, f"for xs in L[{HERE}.BASKET], f(xs) in L[{HERE}.SMALL_BASKET]")
    assert broken.verdict == "falsified", (broken.verdict, broken.note)
