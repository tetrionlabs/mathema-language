# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""What a library's validation admits beyond a schema's neutral reading: the facts about JSON
Schema and pydantic that any reading of a schema into a formula or a term has to state, written
as plain functions of the schema and the library, with no solver.

- Equality. A JSON Schema `enum` or `const` matches a number of either kind by value and a
  boolean only by a boolean (`1` matches `1.0`, never `true`). Python's `==`, which pydantic's
  `Literal` and mathema's own records use, also makes `True == 1 == 1.0`. `equal_values` lists,
  for one level, the value of each kind that matches it.
- Numbers. Under draft 2020-12 an `integer` admits a float with no fractional part, and a
  `number` admits NaN past every bound (NaN compares false with each), refusing it only for an
  `enum` or `const`. `multipleOf` on a float is computed in float arithmetic, exact only while
  the divisor is a double.
- Dialects. A `$schema` other than draft 2020-12 gives some keywords another meaning (draft 4
  has no `const`, a boolean `exclusiveMinimum`, an `integer` that refuses `1.0`).
- Root keywords. A `const` or `enum` on the object schema itself narrows the whole record.
- Conversion. A pydantic model in lax mode admits input it converts (the text `"1"` for an int,
  `"yes"` for a bool); another lax model converts it the same way only where its field has the
  same type and is lax too.
"""
from __future__ import annotations

import math
from typing import Any

#: the `$schema` values that name draft 2020-12
DIALECT_2020_12 = frozenset({"https://json-schema.org/draft/2020-12/schema",
                             "http://json-schema.org/draft/2020-12/schema"})

#: an equality that matches numbers by value and booleans only by booleans (JSON Schema's)
JSON_EQUALITY = "json"

#: Python's `==`, under which `True == 1 == 1.0` and `False == 0 == 0.0`
PYTHON_EQUALITY = "python"

#: the equality each record ecosystem's validation compares an `enum`, `const` or level by
_EQUALITY = {"jsonschema": JSON_EQUALITY, "pydantic": PYTHON_EQUALITY,
             "plain": PYTHON_EQUALITY, "attribute": PYTHON_EQUALITY,
             "argparse": PYTHON_EQUALITY}

#: the neutral types whose input pydantic reads the same in lax and strict mode
_UNCONVERTED = {"categorical", "string"}

#: the JSON Schema keywords that, on the object schema itself, narrow the record as a whole
_ROOT_VALUE_KEYWORDS = ("const", "enum")


class NotListed(ValueError):
    """A value whose equal values `equal_values` does not list."""


def equality(ecosystem: str) -> str:
    """The equality the validation of `ecosystem` (an ecosystem name) compares values by."""
    return _EQUALITY.get(ecosystem, PYTHON_EQUALITY)


def equal_values(value: Any, how: str) -> tuple[Any, ...]:
    """Intent:
        Returns one value of each kind (bool, int, float, text, null, list) that `how`
        (`JSON_EQUALITY` or `PYTHON_EQUALITY`) finds equal to `value`.

        Under both, a whole float and the int of its value are equal (`1` and `1.0`), and a
        float is listed only where it is exactly that int. Under Python's `==` a bool equals the
        number of its value too (`True`, `1`, `1.0`).

    Raises:
        NotListed: `value` is NaN, which equals nothing (not even itself, though a container
            holding the very same NaN object matches it by identity), a mapping, or a list
            holding a number or a bool, whose equal lists have other items too.
    """
    if value is None or isinstance(value, str):
        return (value,)
    if isinstance(value, (list, tuple)):
        if all(v is None or isinstance(v, str) for v in value):
            return (list(value),)
        raise NotListed(f"the list {value!r}, equal to other lists of numbers")
    if isinstance(value, bool):
        return (value, int(value), float(value)) if how == PYTHON_EQUALITY else (value,)
    if isinstance(value, float) and math.isnan(value):
        raise NotListed("NaN, which equals no value")
    if isinstance(value, (int, float)):
        out: list[Any] = []
        if how == PYTHON_EQUALITY and value in (0, 1):
            out.append(bool(value))
        if isinstance(value, float) and value.is_integer():
            out.append(int(value))
        elif isinstance(value, int):
            out.append(value)
        if not isinstance(value, float) and float(value) == value:
            out.append(float(value))
        elif isinstance(value, float):
            out.append(value)
        return tuple(out)
    raise NotListed(f"the value {value!r}")


def integer_admits_whole_floats(ecosystem: str) -> bool:
    """Whether an integer field of `ecosystem` admits a float with no fractional part: draft
    2020-12's `integer` does (`1.0`), a strict pydantic int and mathema's own int do not."""
    return ecosystem == "jsonschema"


def number_admits_nan(ecosystem: str) -> bool:
    """Whether a number field of `ecosystem` admits NaN whatever its bounds: JSON Schema's
    `number` does, since NaN compares false with every bound."""
    return ecosystem == "jsonschema"


def float_multiple_is_exact(divisor: int) -> bool:
    """Whether `multipleOf: divisor` checked on a float, in float arithmetic, is exact: it is
    while the divisor is a double (`abs(divisor) <= 2**53`, or a power of two past it), since
    a float remainder by a double is exact."""
    return float(divisor) == divisor


def other_dialect(schema: Any) -> str | None:
    """The first `$schema` in `schema`, at its root or inside, that names a dialect other than
    draft 2020-12, or None."""
    stack = [schema]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            declared = node.get("$schema")
            if isinstance(declared, str) and declared.rstrip("#") not in DIALECT_2020_12:
                return declared
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return None


def root_value_keywords(schema: Any) -> list[str]:
    """The `const` and `enum` on a JSON object schema itself, which narrow the whole record."""
    if not isinstance(schema, dict):
        return []
    return [k for k in _ROOT_VALUE_KEYWORDS if k in schema]


def _strict(model: Any) -> bool:
    return (getattr(model, "model_config", None) or {}).get("strict") is True


def converts(fields: Any) -> bool:
    """Whether a lax pydantic model with these neutral fields converts some input: it does for
    any field that is not text, at any depth."""
    for f in fields or ():
        t = f.type
        if t.base == "struct":
            if converts(t.fields):
                return True
        elif t.base == "list":
            if t.item is not None and (t.item.base != "string" or
                                       converts(getattr(t.item, "fields", None))):
                return True
        elif t.base != "string":
            return True
    return False


def converting_model(branches: Any) -> str | None:
    """Intent:
        Names the first of `branches` (record languages) that is a pydantic model in lax mode
        with a field that is not text, at any depth, or returns None: such a model admits input
        of other kinds (the text "1" for an int) by converting it.
    """
    for b in branches:
        if b.ecosystem.name == "pydantic" and not _strict(b.ecosystem.model) \
                and converts(b.schema.fields):
            return str(b.name)
    return None


def _conversions(model: Any, fields: Any, prefix: tuple[str, ...] = (),
                 seen: Any = None) -> dict[tuple[str, ...], tuple[Any, ...]]:
    """Intent:
        Returns, for each field of a pydantic model at any depth, what decides how lax mode
        converts its input: the field's neutral type, its items' type, and whether its model is
        strict.
    """
    seen = set() if seen is None else seen
    out: dict[tuple[str, ...], tuple[Any, ...]] = {}
    if id(model) in seen:
        return out
    seen = seen | {id(model)}
    from ..smt import _pydantic_models
    infos = getattr(model, "model_fields", {}) or {}
    for f in fields or ():
        path = (*prefix, f.name)
        item = f.type.item
        # a level is matched by `==` in either mode, and text is not converted in either
        bases = {f.type.base, item.base if item is not None else None} - {None}
        strict = _strict(model) if bases - _UNCONVERTED else None
        out[path] = (f.type.base, item.base if item is not None else None, strict)
        inner = f.type.fields or (item.fields if item is not None else None)
        info = infos.get(f.name)
        nested = _pydantic_models(getattr(info, "annotation", None)) if info is not None else []
        if inner and nested:
            out.update(_conversions(nested[0], inner, path, seen))
    return out


def conversion_unread(older: Any, newer: Any) -> str | None:
    """Intent:
        Names why the lax conversion of an `older` shape is not matched by the validation of
        `newer` (both lists of record languages), or returns None when `older` converts nothing
        or every `newer` shape is a pydantic model that converts each field they share the same
        way: the same type, in lax mode, at every depth.
    """
    name = converting_model(older)
    if name is None:
        return None
    if any(b.ecosystem.name != "pydantic" for b in newer):
        return (f"{name} converts its input to its field types (pydantic's lax mode), which the "
                "encoding does not read against another library's validation")
    for o in older:
        if o.ecosystem.name != "pydantic" or _strict(o.ecosystem.model):
            continue
        mine = _conversions(o.ecosystem.model, o.schema.fields)
        for n in newer:
            theirs = _conversions(n.ecosystem.model, n.schema.fields)
            for path in mine.keys() & theirs.keys():
                if mine[path] != theirs[path]:
                    return (f"{name} converts its input to its field types (pydantic's lax "
                            f"mode), and {n.name} converts .{'.'.join(path)} otherwise, by "
                            "another type or strictly")
    return None
