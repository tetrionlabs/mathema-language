# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""Inclusion between two list languages is decided from their items and
their lengths: every list one admits, the other admits, exactly when
the lengths one allows the other allows too (the empty list aside, which
needs no item) and, where a list of one item or more is allowed, the
items of one are among the items of the other, as the record encoding
decides it. A counterexample is a list built from the item witness, or
of a length one side allows and the other does not, and both languages'
own validation confirms it before it is reported. `uniqueItems` on
either side leaves the inclusion unknown with the reason, and a list
language is never read by the record encoding."""
import pytest

pytest.importorskip("jsonschema")
pytest.importorskip("z3")

from mathema_language import smt  # noqa: E402
from mathema_language.schema.adaptors.jsonschema import adapt  # noqa: E402
from tests import _json_lists_shapes as shapes  # noqa: E402


def _prices(lo=0, hi=100, **bounds):
    return adapt({"type": "array", "items": {"type": "number", "minimum": lo, "maximum": hi},
                  **bounds})


def _confirmed(result, older, newer):
    assert result.verdict == "falsified", (result.verdict, result.reason)
    assert older.contains(result.witness) and not newer.contains(result.witness), result.witness


def test_narrower_items_and_nested_lengths_are_included():
    result = smt._list_inclusion(adapt(shapes.SMALL_BASKET), adapt(shapes.BASKET))
    assert result.verdict == "proven", result.reason


def test_wider_items_are_not_included_and_the_witness_is_confirmed():
    older, newer = adapt(shapes.BASKET), adapt(shapes.SMALL_BASKET)
    _confirmed(smt._list_inclusion(older, newer), older, newer)


def test_scalar_items_are_compared_by_their_bounds():
    assert smt._list_inclusion(_prices(0, 10), _prices(0, 100)).verdict == "proven"
    older, newer = _prices(0, 100), _prices(0, 10)
    result = smt._list_inclusion(older, newer)
    _confirmed(result, older, newer)
    assert any(x > 10 for x in result.witness)


def test_a_longer_list_one_side_allows_is_a_counterexample():
    older, newer = _prices(0, 10, maxItems=5), _prices(0, 10, maxItems=3)
    result = smt._list_inclusion(older, newer)
    _confirmed(result, older, newer)
    assert len(result.witness) in (4, 5)


def test_the_empty_list_is_a_counterexample_where_the_other_side_needs_an_item():
    older, newer = _prices(0, 10), _prices(0, 10, minItems=1)
    result = smt._list_inclusion(older, newer)
    _confirmed(result, older, newer)
    assert result.witness == []


def test_lists_that_are_all_empty_need_no_item_inclusion():
    older = _prices(0, 100, maxItems=0)
    assert smt._list_inclusion(older, _prices(0, 10)).verdict == "proven"
    newer = _prices(0, 10, minItems=1)
    _confirmed(smt._list_inclusion(older, newer), older, newer)


def test_an_unbounded_list_is_not_included_in_a_bounded_one():
    older, newer = _prices(0, 10), _prices(0, 10, maxItems=1000)
    result = smt._list_inclusion(older, newer)
    _confirmed(result, older, newer)


@pytest.mark.parametrize("which", ["older", "newer"])
def test_unique_items_on_either_side_leaves_inclusion_unknown_with_the_reason(which):
    unique = adapt({"type": "array", "items": {"type": "string", "maxLength": 4},
                    "uniqueItems": True})
    plain = adapt({"type": "array", "items": {"type": "string", "maxLength": 4}})
    older, newer = (unique, plain) if which == "older" else (plain, unique)
    result = smt._list_inclusion(older, newer)
    assert result.verdict == "unknown"
    assert "uniqueItems" in result.reason


def test_an_item_the_encoding_does_not_read_leaves_inclusion_unknown():
    older = adapt({"type": "array", "items": {"type": "string", "pattern": "(?=a)a"}})
    newer = adapt({"type": "array", "items": {"type": "string"}})
    result = smt._list_inclusion(older, newer)
    assert result.verdict == "unknown", result
    assert "not translated" in result.reason


def test_a_list_language_is_not_read_by_the_record_encoding():
    why = smt.untranslated(adapt(shapes.BASKET))
    assert why is not None and "list language" in why


def test_a_list_and_a_record_language_are_not_compared():
    result = smt._list_inclusion(adapt(shapes.BASKET), adapt(shapes.ITEM))
    assert result.verdict == "unknown"
    assert "list" in result.reason
