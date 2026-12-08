# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""Membership in a JSON Schema language is the draft 2020-12 validator,
so a schema that declares another dialect in `$schema` (draft 4, 6, 7,
2019-09, or one this package does not know) is declined by name when it
is read, never validated, drawn or compared as 2020-12. Under draft 4 a
`const` is no keyword and `exclusiveMinimum` is a boolean, so reading
such a schema as 2020-12 would admit or refuse the wrong records. A
schema with no `$schema`, or one naming 2020-12, is read as before."""
import pytest

pytest.importorskip("jsonschema")

from mathema_language.schema.adaptors.jsonschema import adapt  # noqa: E402

DRAFT4 = "http://json-schema.org/draft-04/schema#"
OLD = {"$schema": DRAFT4, "type": "object", "required": ["x"],
       "properties": {"x": {"type": "integer", "const": 4}}}
NEW = {"$schema": DRAFT4, "type": "object", "required": ["x"],
       "properties": {"x": {"type": "integer", "maximum": 4}}}


def take_x(row):
    return row["x"]


@pytest.mark.parametrize("dialect", [
    DRAFT4,
    "http://json-schema.org/draft-06/schema#",
    "http://json-schema.org/draft-07/schema#",
    "https://json-schema.org/draft/2019-09/schema",
    "https://example.com/my-own-dialect",
])
@pytest.mark.parametrize("shape", [
    {"type": "object", "properties": {"x": {"type": "integer"}}},
    {"type": "array", "items": {"type": "integer"}},
])
def test_a_schema_of_another_dialect_is_declined_by_name(dialect, shape):
    with pytest.raises(ValueError) as found:
        adapt({"$schema": dialect, **shape})
    assert dialect in str(found.value)
    assert "2020-12" in str(found.value)


@pytest.mark.parametrize("dialect", [
    "https://json-schema.org/draft/2020-12/schema",
    "https://json-schema.org/draft/2020-12/schema#",
    "http://json-schema.org/draft/2020-12/schema",
])
def test_a_schema_naming_2020_12_is_read(dialect):
    language = adapt({"$schema": dialect, "type": "object",
                      "properties": {"x": {"type": "integer"}}})
    assert language.contains({"x": 1})


def test_a_dialect_declared_on_a_definition_is_declined():
    schema = {"type": "object", "properties": {"x": {"$ref": "#/$defs/x"}},
              "$defs": {"x": {"$schema": DRAFT4, "type": "integer", "minimum": 0,
                              "exclusiveMinimum": True}}}
    with pytest.raises(ValueError, match="draft-04"):
        adapt(schema)


def test_the_draft_4_pair_is_never_proven_included():
    pytest.importorskip("z3")
    from mathema_language import smt
    with pytest.raises(ValueError, match="draft-04"):
        smt._schema_inclusion(OLD, NEW)


def test_a_claim_over_a_draft_4_schema_does_not_hold():
    pytest.importorskip("mathema")
    from mathema.conjecture import check_conjectures, claim
    (found,) = check_conjectures(take_x, [claim(f"for row in L[{__name__}.OLD], f(row) <= 4")])
    assert found.verdict not in ("holds", "proven"), (found.verdict, found.note)


def test_a_draft_4_boolean_bound_with_no_dialect_named_is_declined():
    """`exclusiveMinimum: true` is draft 4's spelling; under 2020-12 the
    keyword takes a number, so the schema is not a 2020-12 schema."""
    schema = {"type": "object", "properties": {
        "x": {"type": "integer", "minimum": 0, "exclusiveMinimum": True}}}
    with pytest.raises(ValueError, match="exclusiveMinimum|not a valid"):
        adapt(schema)
