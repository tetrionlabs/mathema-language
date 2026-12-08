# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A JSON Schema (a dict with `type: object` and `properties`) as a
row schema, and one whose top level is an array as a list language
(`schema.lists`), and one whose top level is a string as a text
language (`string_language`). For a row schema, property types, `required`,
`additionalProperties`, bounds, lengths, `pattern`, `enum` and `const`
are read into the neutral model, and members are dicts validated by
`jsonschema`. A local `$ref`
(`#`, `#/$defs/<name>`, `#/definitions/<name>`) reads as a reference to
that definition, so a schema may refer to itself; any other `$ref` is
refused at adaptation. A schema that declares a `$schema` other than
draft 2020-12, at its root or inside, is refused by name, and so is
one the 2020-12 metaschema rejects, since membership is the draft
2020-12 validator's."""
from __future__ import annotations

import contextvars
import importlib.util
from typing import Any

from ..._missing import MissingLibrary
from ...adaptor_priority import DOCUMENT, priority
from ..ecosystems.jsonschema import JsonSchemaEcosystem
from ..languages import RowLanguage
from ..model import NO_DEFAULT, Base, Constraints, Field, NeutralType, RowSchema

_BASES: dict[str, Base] = {"boolean": "bool", "integer": "int", "number": "float", "string": "string",
          "array": "list", "object": "struct", "null": "any"}


def _looks_like_row_schema(obj: Any) -> bool:
    """Intent:
        Whether `obj` is a dict with `type: object` and a `properties` dict, the shape of a JSON
        Schema read as a row schema.
    """
    return isinstance(obj, dict) and obj.get("type") == "object" and isinstance(obj.get("properties"), dict)


_CONTEXT: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "the JSON Schema being read", default=None)


def _ref_type(ref: str) -> NeutralType:
    """Intent:
        A local `$ref` (`#`, `#/$defs/<name>`, `#/definitions/<name>`) as a `ref` to a named
        definition, reading that definition into the schema's definitions the first time it is met.

    Raises:
        ValueError: no schema is being read, the reference names no definition, or it is not a
            local reference of one of those forms.
    """
    context = _CONTEXT.get()
    if context is None:
        raise ValueError(f"$ref {ref!r} outside a schema being read")
    if ref == "#":
        return NeutralType("ref", ref=context["name"])
    for prefix in ("#/$defs/", "#/definitions/"):
        if ref.startswith(prefix):
            name = ref[len(prefix):]
            if "/" in name:
                break
            if name not in context["definitions"] and name not in context["reading"]:
                target = (context["root"].get(prefix[2:-1]) or {}).get(name)
                if not isinstance(target, dict):
                    raise ValueError(f"$ref {ref!r} names no definition in the schema")
                context["reading"].add(name)
                fields = _fields(target) if isinstance(target.get("properties"), dict) else []
                context["reading"].discard(name)
                policy = "exact" if target.get("additionalProperties") is False else "open"
                context["definitions"][name] = RowSchema(name, tuple(fields), column_policy=policy)
            return NeutralType("ref", ref=name)
    raise ValueError(f"$ref {ref!r} is not read: only local references (#, #/$defs/..., "
                     "#/definitions/...) are; inline or bundle the rest")


def _type_of(prop: dict[str, Any]) -> tuple[NeutralType, bool]:
    """Intent:
        The `(type, nullable)` of one property, read from its `$ref`, `enum`, `anyOf`/`oneOf`
        or `type` (with `items`, `properties` or `additionalProperties` for containers).
    """
    if "$ref" in prop:
        return _ref_type(str(prop["$ref"])), False
    if "enum" in prop and "type" not in prop:
        return NeutralType("categorical", levels=tuple(prop["enum"])), None in prop["enum"]
    if "anyOf" in prop or "oneOf" in prop:
        options = list(prop.get("anyOf") or prop.get("oneOf") or [])
        nullable = any(o.get("type") == "null" for o in options)
        others = [o for o in options if o.get("type") != "null"]
        if len(others) == 1:
            t, inner_nullable = _type_of(others[0])
            return t, nullable or inner_nullable
        return NeutralType("any"), nullable
    kind = prop.get("type")
    nullable = False
    if isinstance(kind, list):
        nullable = "null" in kind
        kinds = [k for k in kind if k != "null"]
        kind = kinds[0] if len(kinds) == 1 else None
    if kind is None:
        return NeutralType("any"), nullable
    base = _BASES.get(kind, "any")
    if base == "list":
        items = prop.get("items")
        item = _type_of(items)[0] if isinstance(items, dict) else None
        item_constraints = _constraints(items) if isinstance(items, dict) \
            and items.get("type") == "string" else None
        if item_constraints == Constraints():
            item_constraints = None
        return NeutralType("list", item=item, item_constraints=item_constraints), nullable
    if base == "struct":
        if isinstance(prop.get("properties"), dict):
            return NeutralType("struct", fields=tuple(_fields(prop))), nullable
        return NeutralType("map", key=NeutralType("string"),
                           value=_type_of(prop["additionalProperties"])[0]
                           if isinstance(prop.get("additionalProperties"), dict) else None), nullable
    return NeutralType(base), nullable


def merge_arm(prop: dict[str, Any], arm: dict[str, Any]) -> dict[str, Any]:
    """Intent:
        The keywords a property and its one non-null `anyOf` or `oneOf` arm enforce together,
        when no keyword is given by both (the encoding declines a property where one is).
    """
    return {**{k: v for k, v in prop.items() if k not in ("anyOf", "oneOf")}, **arm}


def _constraints(prop: dict[str, Any]) -> Constraints:
    """Intent:
        The neutral constraints one property spells: bounds, lengths or item counts, `pattern`,
        `enum` alongside a `type`, `const` and `multipleOf`; for an `anyOf` or `oneOf` of one
        type and `null`, those of the one type.
    """
    options = prop.get("anyOf") or prop.get("oneOf")
    if isinstance(options, list) and "$ref" not in prop:
        others = [o for o in options if isinstance(o, dict) and o.get("type") != "null"]
        if len(others) == 1 and len(others) < len(options):
            return _constraints(merge_arm(prop, others[0]))
    return Constraints(min=prop.get("minimum"), max=prop.get("maximum"),
                       exclusive_min=prop.get("exclusiveMinimum"),
                       exclusive_max=prop.get("exclusiveMaximum"),
                       min_len=prop.get("minLength", prop.get("minItems")),
                       max_len=prop.get("maxLength", prop.get("maxItems")),
                       regex=prop.get("pattern"),
                       enum=tuple(prop["enum"]) if "enum" in prop and "type" in prop else None,
                       const=prop.get("const", NO_DEFAULT), multiple_of=prop.get("multipleOf"))


def _fields(schema: dict[str, Any]) -> list[Field]:
    """Intent:
        One neutral field per entry in the object schema's `properties`, with its type,
        nullability, constraints, default, and whether `required` lists it.
    """
    required = set(schema.get("required", ()))
    out: list[Field] = []
    for name, prop in schema["properties"].items():
        if not isinstance(prop, dict):
            prop = {}
        t, nullable = _type_of(prop)
        out.append(Field(name, t, nullable=nullable, required=name in required,
                         constraints=_constraints(prop),
                         default=prop.get("default", NO_DEFAULT)))
    return out


def schema_of(schema: dict[str, Any]) -> RowSchema:
    """The row schema of a JSON Schema object, its local `$ref`s read
    into named definitions."""
    name = str(schema.get("title") or "object")
    context: dict[str, Any] = {"root": schema, "name": name, "definitions": {},
                               "reading": set()}
    token = _CONTEXT.set(context)
    try:
        fields = _fields(schema)
    finally:
        _CONTEXT.reset(token)
    policy = "exact" if schema.get("additionalProperties") is False else "open"
    return RowSchema(name, tuple(fields), column_policy=policy,
                     definitions=tuple(context["definitions"].items()))


#: the `$schema` values that name draft 2020-12, the dialect membership is decided in
_DIALECT_2020_12 = {"https://json-schema.org/draft/2020-12/schema",
                    "http://json-schema.org/draft/2020-12/schema"}


def other_dialect(schema: Any) -> str | None:
    """The first `$schema` in `schema` or any schema inside it that
    names a dialect other than draft 2020-12, or None."""
    stack = [schema]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            declared = node.get("$schema")
            if isinstance(declared, str) and declared.rstrip("#") not in _DIALECT_2020_12:
                return declared
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return None


#: the keywords on a string schema the text language reads, annotations among them
_STRING_KEYWORDS = frozenset({
    "type", "pattern", "minLength", "maxLength", "title", "description", "$schema", "$id",
    "$comment", "default", "examples", "deprecated", "readOnly", "writeOnly"})


def _looks_like_string_schema(obj: Any) -> bool:
    """Intent:
        Whether `obj` is a dict whose `type` is `string`.
    """
    return isinstance(obj, dict) and obj.get("type") == "string"


def string_language(schema: dict[str, Any]) -> Any:
    """The text language of a string schema: every `str` where it states
    no `pattern`, else the strings `re.search` finds the pattern in, as
    the jsonschema validator reads `pattern`, and within `minLength` and
    `maxLength` in code points.

    Raises:
        ValueError: the schema states a keyword the text language does not read.
    """
    unread = sorted(k for k in schema if k not in _STRING_KEYWORDS)
    if unread:
        named = ", ".join(repr(k) for k in unread)
        raise ValueError(f"the JSON Schema keyword{'s' if len(unread) > 1 else ''} {named} on "
                         "a string schema is not read by its text language, which reads "
                         "pattern, minLength and maxLength")
    from ...text import UNICODE, regex_language
    language: Any = UNICODE
    if isinstance(schema.get("pattern"), str):
        language = regex_language(schema["pattern"], "contains")
    lo, hi = schema.get("minLength", 0), schema.get("maxLength")
    if lo or hi is not None:
        from ...refinements import length, length_bound
        language = length(language, length_bound(int(lo), None if hi is None else int(hi)))
    return language


@priority(DOCUMENT)
def adapt(obj: Any) -> Any:
    """The row language of a JSON Schema object, the list language of a
    JSON Schema array, the text language of a JSON Schema string, or None
    for anything else; a JSON Schema with the
    jsonschema package not installed is refused with the extra to
    install, and an array schema with a keyword the list language does
    not read is refused by name."""
    from ..lists import ListLanguage, looks_like_array_schema

    is_array = looks_like_array_schema(obj)
    is_string = _looks_like_string_schema(obj)
    if not is_array and not is_string and not _looks_like_row_schema(obj):
        return None
    if importlib.util.find_spec("jsonschema") is None:
        raise MissingLibrary("L[a JSON Schema]", "jsonschema", "jsonschema")
    dialect = other_dialect(obj)
    if dialect is not None:
        raise ValueError(
            f"the JSON Schema declares $schema {dialect!r}, which is not read: membership is "
            "decided by the draft 2020-12 validator, and another dialect gives some keywords "
            "another meaning (draft 4 has no const and a boolean exclusiveMinimum). Write the "
            "schema in draft 2020-12, or drop $schema if it already reads that way")
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import SchemaError
    try:
        Draft202012Validator.check_schema(obj)
    except SchemaError as e:
        at = "/".join(str(p) for p in e.absolute_path) or "the root"
        raise ValueError(f"the JSON Schema is not a valid draft 2020-12 schema at {at}: "
                         f"{e.message}") from None
    if is_array:
        return ListLanguage(obj)
    if is_string:
        return string_language(obj)
    return RowLanguage(schema_of(obj), JsonSchemaEcosystem(obj))


__all__ = ["adapt", "other_dialect", "schema_of", "string_language"]
