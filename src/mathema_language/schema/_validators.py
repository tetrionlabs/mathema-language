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

#: the JSON Schema keywords that, on the object schema itself, narrow the record as a whole
_ROOT_VALUE_KEYWORDS = ("const", "enum")


class NotListed(ValueError):
    """A value whose equal values `equal_values` does not list."""


def equality(ecosystem: str) -> str:
    """The equality the validation of `ecosystem` (an ecosystem name) compares values by."""
    return _EQUALITY.get(ecosystem, PYTHON_EQUALITY)


#: what a record language ranges over unless it is named otherwise: the values `json.loads`
#: returns, handed to the validator (`L[pkg.Model]` is `L[pkg.Model:jsonv]`) :draft
JSON_VALUES = "jsonv"

#: a record language over any Python object, as the validator receives it (`:pyobj`) :draft
PYTHON_OBJECTS = "pyobj"

#: the libraries whose records are JSON documents, so that a language of theirs ranges over
#: parsed JSON values by default; a dataclass, an argparse namespace or a plain record holds
#: Python objects
JSON_DOCUMENT_LIBRARIES = frozenset({"jsonschema", "pydantic"})

#: the premise every verdict over parsed JSON values rests on :draft
JSON_VALUES_PREMISE = "over parsed JSON values (the default input)"


#: the premise of a verdict over Python objects, where either side ranges over them :draft
PYTHON_OBJECTS_PREMISE = "over Python objects"


def input_of(language: Any) -> str:
    """What a record language ranges over: the input it names, else parsed JSON values for a
    JSON Schema or pydantic language and Python objects for any other (a dataclass, a plain
    record, an argparse namespace)."""
    named = getattr(language, "input", None)
    if named:
        return str(named)
    branches = getattr(language, "branches", None) or [language]
    if all(getattr(getattr(b, "ecosystem", None), "name", None) in JSON_DOCUMENT_LIBRARIES
           for b in branches):
        return JSON_VALUES
    return PYTHON_OBJECTS


def parsed_json(value: Any) -> bool:
    """Whether `value` is something `json.loads` returns: null, a bool, an int, a float (NaN and
    the infinities included, as Python's `json` reads them), text, a list or a mapping with text
    keys, of such values at any depth."""
    if isinstance(value, dict):
        return all(isinstance(k, str) and parsed_json(v) for k, v in value.items())
    if isinstance(value, list):
        return all(parsed_json(v) for v in value)
    return value is None or isinstance(value, (bool, int, float, str))


def as_parsed_json(value: Any) -> list[Any]:
    """Intent:
        Returns the parsed JSON values that may stand for `value` in a counterexample: itself
        when it is one, else, for a `Decimal`, the int of its value when it is whole, the float
        exactly equal to it, and its text, the forms JSON gives a number a library reads as a
        decimal. Each must be confirmed again by the validators.
    """
    import decimal
    if parsed_json(value):
        return [value]
    if isinstance(value, decimal.Decimal) and value.is_finite():
        out: list[Any] = []
        if value == value.to_integral_value():
            out.append(int(value))
        try:
            f = float(value)
        except OverflowError:
            f = None
        if f is not None and decimal.Decimal(f) == value:
            out.append(f)
        out.append(str(value))
        return out
    return []


#: the most equal lists `equal_values` lists for one list level
_MOST_LISTS = 64


def _as_float(value: int) -> float | None:
    """The float exactly equal to the int `value`, or None when no double is."""
    try:
        f = float(value)
    except OverflowError:
        return None
    return f if f == value else None


def equal_values(value: Any, how: str) -> tuple[Any, ...]:
    """Intent:
        Returns one value of each kind (bool, int, float, text, null, list) that `how`
        (`JSON_EQUALITY` or `PYTHON_EQUALITY`) finds equal to `value`.

        Under both, a whole float and the int of its value are equal (`1` and `1.0`), and a
        float is listed only where it is exactly that int. Under Python's `==` a bool equals the
        number of its value too (`True`, `1`, `1.0`). A list equals each list of the same length
        whose items equal its own, item by item.

    Raises:
        NotListed: `value` is NaN, which equals nothing (not even itself, though a container
            holding the very same NaN object matches it by identity), a mapping, or a list with
            more than `_MOST_LISTS` equal lists.
    """
    if value is None or isinstance(value, str):
        return (value,)
    if isinstance(value, (list, tuple)):
        import itertools
        choices = [equal_values(v, how) for v in value]
        count = 1
        for c in choices:
            count *= len(c)
        if count > _MOST_LISTS:
            raise NotListed(f"the list {value!r}, equal to more than {_MOST_LISTS} lists")
        return tuple(list(combo) for combo in itertools.product(*choices))
    if isinstance(value, bool):
        return (value, int(value), float(value)) if how == PYTHON_EQUALITY else (value,)
    if isinstance(value, float) and math.isnan(value):
        raise NotListed("NaN, which equals no value")
    if isinstance(value, float) and math.isinf(value):
        return (value,)
    if isinstance(value, (int, float)):
        out: list[Any] = []
        if how == PYTHON_EQUALITY and value in (0, 1):
            out.append(bool(value))
        whole = int(value) if isinstance(value, float) and value.is_integer() else value
        if isinstance(whole, int):
            out.append(whole)
            f = _as_float(whole)
            if f is not None:
                out.append(f)
        else:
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
    return _as_float(divisor) is not None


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


#: the pydantic model settings the reading knows: each is read (`strict`, `extra`,
#: `regex_engine`) or leaves what a model accepts as it is; any other is not read
_READ_SETTINGS = frozenset({
    "strict", "extra", "regex_engine", "title", "frozen", "use_enum_values",
    "arbitrary_types_allowed", "protected_namespaces", "json_schema_extra",
    "json_schema_mode_override", "json_schema_serialization_defaults_required", "defer_build",
    "ser_json_bytes", "ser_json_inf_nan", "ser_json_temporal", "ser_json_timedelta",
    "serialize_by_alias", "hide_input_in_errors", "loc_by_alias", "validation_error_cause",
    "cache_strings", "model_title_generator", "field_title_generator", "use_attribute_docstrings",
    "plugin_settings", "schema_generator", "json_encoders", "ignored_types", "validate_return",
    "polymorphic_serialization", "validate_assignment",
})

#: the neutral types whose input lax mode converts under JSON input too (`"1"` for an int);
#: text, a level and a nested record are read alike in both modes from JSON
_KEPT_FROM_JSON = {"string", "categorical", "struct"}


def _strict(model: Any) -> bool:
    return (getattr(model, "model_config", None) or {}).get("strict") is True


#: the pydantic field settings the reading knows: each is read (a default, an alias) or leaves
#: what the field accepts as it is
READ_FIELD_SETTINGS = frozenset({
    "alias", "alias_priority", "validation_alias", "serialization_alias", "default",
    "default_factory", "deprecated", "description", "examples", "exclude", "exclude_if",
    "field_title_generator", "frozen", "json_schema_extra", "kw_only", "repr", "title",
})

#: the pydantic field settings that change what a field accepts and are not read, each with the
#: value that leaves acceptance as it is
DECLINED_FIELD_SETTINGS = {"validate_default": (None, False), "discriminator": (None,),
                           "init": (None, True), "init_var": (None, False)}

#: the types parsed JSON yields, which a strict field of the type can meet
_JSON_TYPES = (bool, int, float, str, list, dict, type(None), object)


def unread_field_settings(info: Any) -> list[str]:
    """The settings of a pydantic field that change what it accepts and that the reading does
    not read (`validate_default=True` checks a default the record leaves out)."""
    return sorted(k for k, harmless in DECLINED_FIELD_SETTINGS.items()
                  if getattr(info, k, None) not in harmless)


def custom_validation(model: Any) -> str | None:
    """Intent:
        Names validation a pydantic model writes for itself, or returns None: a field or model
        validator in any mode, a `model_post_init`, a `__get_pydantic_core_schema__` of its own,
        or typed values for its other keys (`__pydantic_extra__: dict[str, T]`).
    """
    decorators = getattr(model, "__pydantic_decorators__", None)
    if decorators is not None and (decorators.field_validators or decorators.model_validators):
        return "a custom validator"
    if getattr(model, "__pydantic_post_init__", None):
        return "a model_post_init of its own"
    from pydantic import BaseModel
    own = getattr(model, "__get_pydantic_core_schema__", None)
    if own is not None and getattr(own, "__func__", own) is not getattr(
            BaseModel.__get_pydantic_core_schema__, "__func__", None):
        return "a __get_pydantic_core_schema__ of its own"
    for klass in getattr(model, "__mro__", ()):
        if "__pydantic_extra__" in (getattr(klass, "__annotations__", None) or {}):
            return "typed values for the keys no field names (__pydantic_extra__)"
    return None


def _leaves(annotation: Any) -> list[Any]:
    """The classes an annotation is made of, through unions, optionals, `Annotated` and
    generics, each generic's own class (`tuple` for `tuple[int, ...]`) among them."""
    import typing
    origin = typing.get_origin(annotation)
    if origin is typing.Annotated:
        return _leaves(typing.get_args(annotation)[0])
    if origin is typing.Literal:
        return []
    out = [origin] if isinstance(origin, type) else []
    if isinstance(annotation, type):
        out.append(annotation)
    for arg in typing.get_args(annotation):
        out.extend(_leaves(arg))
    return out


def json_unmet(model: Any, fields: Any, prefix: tuple[str, ...] = (), seen: Any = None) -> str | None:
    """Intent:
        Names a strict field of a pydantic model, at any depth, of a type parsed JSON never
        yields (a `Decimal`, a `UUID`, a date, bytes, a tuple, a set, an `Enum`), or returns
        None: strict mode takes only an instance of such a type, so over parsed JSON values the
        field admits nothing.
    """
    from pydantic import BaseModel
    seen = set() if seen is None else seen
    if id(model) in seen:
        return None
    seen = seen | {id(model)}
    reads = _readings(model, fields)
    infos = getattr(model, "model_fields", {}) or {}
    for f in fields or ():
        info = infos.get(f.name)
        path = (*prefix, f.name)
        if info is None:
            continue
        for leaf in _leaves(info.annotation):
            if isinstance(leaf, type) and issubclass(leaf, BaseModel):
                inner = f.type.fields or (f.type.item.fields if f.type.item is not None else None)
                found = json_unmet(leaf, inner, path, seen)
                if found:
                    return found
            elif reads.get((f.name,), (None, None, False))[2] and leaf not in _JSON_TYPES:
                return f".{'.'.join(path)} of type {leaf.__name__}"
    return None


def unread_settings(model: Any) -> list[str]:
    """The settings of a pydantic model's config that the reading does not know."""
    return sorted(set(getattr(model, "model_config", None) or {}) - _READ_SETTINGS)


def field_strict(info: Any) -> bool | None:
    """Whether a pydantic field marks itself strict (`Field(strict=...)`, `Strict(...)`, a
    `StringConstraints(strict=...)`), or None when it leaves that to its model."""
    for marker in getattr(info, "metadata", ()) or ():
        strict = getattr(marker, "strict", None)
        if isinstance(strict, bool):
            return strict
    return None


def enum_type(annotation: Any) -> str | None:
    """The name of an `Enum` class an annotation holds, itself or inside a union, an optional,
    a list or another generic, or None."""
    import enum
    import typing
    if isinstance(annotation, type) and issubclass(annotation, enum.Enum):
        return annotation.__name__
    for arg in typing.get_args(annotation):
        found = enum_type(arg)
        if found:
            return found
    return None


def _readings(model: Any, fields: Any, prefix: tuple[str, ...] = (),
              seen: Any = None) -> dict[tuple[str, ...], tuple[Any, ...]]:
    """Intent:
        Returns, for each field of a pydantic model at any depth, what decides how pydantic
        reads its input: the field's neutral type and its items' type, whether the field is
        strict (its own marker, else its model's setting), and the model class it holds, if any.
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
        info = infos.get(f.name)
        own = field_strict(info) if info is not None else None
        strict = own if own is not None else _strict(model)
        nested = _pydantic_models(getattr(info, "annotation", None)) if info is not None else []
        out[path] = (f.type.base, item.base if item is not None else None, strict,
                     nested[0] if nested else None)
        inner = f.type.fields or (item.fields if item is not None else None)
        if inner and nested:
            out.update(_readings(nested[0], inner, path, seen))
    return out


def _converts_from_json(read: tuple[Any, ...]) -> bool:
    """Whether a lax field converts some JSON input: one that is not text, a level or a record,
    or a list of such items."""
    base, item, strict, _ = read
    if strict:
        return False
    if base == "list":
        return item is not None and item not in _KEPT_FROM_JSON
    return base not in _KEPT_FROM_JSON


def converting_model(branches: Any) -> str | None:
    """Intent:
        Names the first of `branches` (record languages) that is a pydantic model with a lax
        field, at any depth, that converts input of another kind (the text "1" for an int), or
        returns None.
    """
    for b in branches:
        if b.ecosystem.name == "pydantic" and any(
                _converts_from_json(r)
                for r in _readings(b.ecosystem.model, b.schema.fields).values()):
            return str(b.name)
    return None


def conversion_unread(older: Any, newer: Any) -> str | None:
    """Intent:
        Names why the lax conversion of an `older` shape is not matched by the validation of
        `newer` (both lists of record languages), or returns None when `older` converts nothing
        or every `newer` shape is a pydantic model that reads each field `older` converts the
        same way: the same type, lax, at the same depth.
    """
    name = converting_model(older)
    if name is None:
        return None
    if any(b.ecosystem.name != "pydantic" for b in newer):
        return (f"{name} converts its input to its field types (pydantic's lax mode), which the "
                "encoding does not read against another library's validation")
    for o in older:
        if o.ecosystem.name != "pydantic":
            continue
        mine = _readings(o.ecosystem.model, o.schema.fields)
        for n in newer:
            theirs = _readings(n.ecosystem.model, n.schema.fields)
            for path, read in mine.items():
                if _converts_from_json(read) and path in theirs \
                        and theirs[path][:3] != read[:3]:
                    return (f"{name} converts its input to its field types (pydantic's lax "
                            f"mode), and {n.name} converts .{'.'.join(path)} otherwise, by "
                            "another type or strictly")
    return None


def _neutral(fields: Any, prefix: tuple[str, ...] = ()) -> dict[tuple[str, ...], Any]:
    """Every neutral field at any depth of a record's fields, by path."""
    out: dict[tuple[str, ...], Any] = {}
    for f in fields or ():
        path = (*prefix, f.name)
        out[path] = f
        if f.type.base == "struct":
            out.update(_neutral(f.type.fields, path))
    return out


def _numeric_levels(f: Any) -> bool:
    """Whether a field is matched by equality to a level that is a number (not a bool)."""
    from .model import NO_DEFAULT
    c = f.constraints
    levels = [*(f.type.levels or ()), *(c.enum or ()),
              *([c.const] if c.const is not NO_DEFAULT else [])]
    return any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in levels)


#: the ecosystems whose records are Python objects checked by mathema's own rules
_OBJECT_RECORDS = frozenset({"plain", "attribute", "argparse"})


def _other_numbers(ecosystem: str, f: Any) -> str | None:
    """Intent:
        Returns which numbers of another Python type a field admits by their value: `"any"`
        (a `Decimal`, a `Fraction`, any number equal to what it admits: a JSON Schema `number`,
        or a level matched by `==` in JSON Schema, pydantic or mathema's own records), `"decimal"`
        (a `Decimal`, for a decimal field of mathema's own records), or None.
    """
    if ecosystem == "jsonschema" and f.type.base == "float":
        return "any"
    if ecosystem in ("jsonschema", "pydantic", *_OBJECT_RECORDS) and _numeric_levels(f):
        return "any"
    if ecosystem in _OBJECT_RECORDS and f.type.base == "decimal":
        return "decimal"
    return None


def _admits_other_numbers(ecosystem: str, f: Any) -> bool:
    """Whether a field admits a number of another Python type (`Decimal`, `Fraction`) by its
    value (`_other_numbers`)."""
    return _other_numbers(ecosystem, f) is not None


def python_input_unread(older: Any, newer: Any) -> str | None:
    """Intent:
        For a language over Python objects (`PYTHON_OBJECTS`), names a value Python input gives
        `older` (a list of record languages) that parsed JSON never holds and `newer` may read
        otherwise, or returns None when the two inputs agree:
        bytes for a lax pydantic text field and a tuple for a lax list (lax mode converts
        both), an instance of a nested pydantic model, and a number of another Python type
        (`Decimal(1)`) that JSON Schema matches by value.
    """
    shapes = {id(n): _neutral(n.schema.fields) for n in newer}
    reads = {id(n): _readings(n.ecosystem.model, n.schema.fields)
             for n in newer if n.ecosystem.name == "pydantic"}

    def at(path: tuple[str, ...]) -> str:
        return ".".join(path)

    for o in older:
        if o.ecosystem.name == "pydantic":
            for path, read in _readings(o.ecosystem.model, o.schema.fields).items():
                base, _, strict, model = read
                same = all(reads.get(id(n), {}).get(path) == read for n in newer)
                if not strict and base in ("string", "list") and not same:
                    what = "bytes for the text" if base == "string" else "a tuple for the list"
                    return (f"under Python input, {o.name} admits {what} .{at(path)} in lax "
                            "mode, which JSON input never holds")
                if model is not None and not same:
                    return (f"under Python input, {o.name} admits an instance of "
                            f"{model.__name__} at .{at(path)}, which JSON input never holds")
        for path, f in _neutral(o.schema.fields).items():
            mine = _other_numbers(o.ecosystem.name, f)
            if mine is None:
                continue
            for n in newer:
                g = shapes[id(n)].get(path)
                theirs = _other_numbers(n.ecosystem.name, g) if g is not None else "any"
                if theirs is None or (mine == "any" and theirs == "decimal"):
                    return (f"under Python input, {o.name} admits a number of another type "
                            f"(Decimal(1)) at .{at(path)} by its value, which JSON input "
                            f"never holds and {n.name} reads otherwise")
    return None
