# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A JSON Schema whose top level is an array, read as a language of
lists: `ListLanguage`. Its members are Python lists, and membership is
`jsonschema`'s draft 2020-12 validator over the schema as written, so
`items`, `minItems`, `maxItems` and `uniqueItems` mean what the
validator says. The array keywords read are exactly those four; any
other keyword at the top of the array is refused by name when the
schema is adapted.

The items are the language of the `items` schema: a record language
when it is an object with `properties` (followed through one local
`$ref`), else a neutral field read from the schema, so draws, hazards
and shrinking per item are the record or field machinery's own."""
from __future__ import annotations

import copy
import random
from collections.abc import Iterable
from typing import Any

from .._surface import HazardValue, Problem, Refusal
from . import generate as _gen
from .languages import NoMember, RowLanguage
from .model import Field, NeutralType

#: the keywords at the top of an array schema the list language reads
#: (annotations that constrain nothing are among them)
READ_KEYWORDS = frozenset({
    "type", "items", "minItems", "maxItems", "uniqueItems",
    "title", "description", "$schema", "$id", "$defs", "definitions", "$comment",
    "default", "examples", "deprecated", "readOnly", "writeOnly"})

#: draws of a whole list before a language is reported to have no member
_TRIES = 50
#: the longest list drawn when the schema states no `maxItems`
_DRAWN_LENGTH = 4
#: the length of the long list among the hazards of a list with no `maxItems`
_LONG = 1000
#: the items of a list visited when shrinking item by item
_SHRUNK_ITEMS = 8


def looks_like_array_schema(obj: Any) -> bool:
    """Whether `obj` is a dict whose `type` is `array` or a list of types
    holding `array`."""
    if not isinstance(obj, dict):
        return False
    kind = obj.get("type")
    return kind == "array" or (isinstance(kind, list) and "array" in kind)


def _refused(name: str, why: str) -> ValueError:
    """Intent:
        The refusal of an array schema the list language does not read, naming the
        language and the reason.
    """
    return ValueError(f"L[{name}]: {why}")


def _target(items: dict[str, Any], root: dict[str, Any], name: str) -> dict[str, Any]:
    """Intent:
        The item schema with one local `$ref` (`#/$defs/<name>` or
        `#/definitions/<name>`) followed to its definition.

    Raises:
        ValueError: the reference is not a local one of those forms or names no definition.
    """
    ref = items.get("$ref")
    if ref is None:
        return items
    for prefix in ("#/$defs/", "#/definitions/"):
        if isinstance(ref, str) and ref.startswith(prefix) and "/" not in ref[len(prefix):]:
            found = (root.get(prefix[2:-1]) or {}).get(ref[len(prefix):])
            if isinstance(found, dict):
                return {**found, **{k: v for k, v in items.items() if k != "$ref"}}
    raise _refused(name, f"the items $ref {ref!r} is not read: only a local "
                         "#/$defs/<name> or #/definitions/<name> is")


class _RecordItems:
    """Items that are records: a record language over the item schema."""

    def __init__(self, language: RowLanguage) -> None:
        self.language = language

    def draw(self, rng: random.Random) -> Any:
        return self.language.sample(rng)

    def simplest(self) -> Any:
        fields = self.language.schema.fields
        try:
            return self.language._build({f.name: _gen.simplest(f) for f in fields
                                         if f.required or _gen.simplest(f) is not None})
        except Exception:
            return None

    def hazards(self) -> tuple[HazardValue, ...]:
        return tuple(self.language.hazards())

    def outside(self, rng: random.Random) -> Any:
        return self.language.outside(rng)

    def shrink(self, value: Any) -> Iterable[Any]:
        return self.language.shrink(value)


class _FieldItems:
    """Items that are not records: one neutral field."""

    def __init__(self, field: Field) -> None:
        self.field = field

    def draw(self, rng: random.Random) -> Any:
        return _gen.draw(rng, self.field)

    def simplest(self) -> Any:
        return _gen.simplest(self.field)

    def hazards(self) -> tuple[HazardValue, ...]:
        return tuple(_gen.hazards(self.field))

    def outside(self, rng: random.Random) -> Any:
        found = _gen.outside(rng, self.field)
        return None if found is None else found[0]

    def shrink(self, value: Any) -> Iterable[Any]:
        return _gen.simpler(self.field, value)


def _items(schema: dict[str, Any], name: str) -> _RecordItems | _FieldItems:
    """Intent:
        The item kit of an array schema: records for an object item schema with
        `properties`, a neutral field otherwise (any value when `items` is absent).
    """
    from ..schema.ecosystems.jsonschema import JsonSchemaEcosystem
    from .adaptors.jsonschema import _constraints, _type_of, schema_of

    items = schema.get("items")
    if items is None:
        return _FieldItems(Field("item", NeutralType("any"), nullable=True))
    target = _target(items, schema, name)
    if target.get("type") == "object" and isinstance(target.get("properties"), dict):
        document = copy.deepcopy(target)
        for key in ("$defs", "definitions"):
            if key in schema and key not in document:
                document[key] = copy.deepcopy(schema[key])
        return _RecordItems(RowLanguage(schema_of(document), JsonSchemaEcosystem(document)))
    t, nullable = _type_of(target)
    return _FieldItems(Field("item", t, nullable=nullable, constraints=_constraints(target)))


class ListLanguage:
    """A language whose members are the lists an array schema admits."""

    kind = "sequence"
    level = "schema"

    def __init__(self, schema: dict[str, Any], name: str | None = None) -> None:
        self.document = schema
        self.name = name or str(schema.get("title") or "array")
        if schema.get("type") != "array":
            raise _refused(self.name, f"the type {schema.get('type')!r} is not read: a list "
                                      "language is an array schema with type 'array' alone")
        unread = sorted(k for k in schema if k not in READ_KEYWORDS)
        if unread:
            named = ", ".join(repr(k) for k in unread)
            raise _refused(self.name, f"the JSON Schema keyword{'s' if len(unread) > 1 else ''} "
                                      f"{named} on the array {'are' if len(unread) > 1 else 'is'} "
                                      "not read by the list language, which reads items, "
                                      "minItems, maxItems and uniqueItems")
        if "items" in schema and not isinstance(schema["items"], dict):
            raise _refused(self.name, "items given as a boolean or a list is not read: "
                                      "give items a schema")
        for key in ("minItems", "maxItems"):
            value = schema.get(key)
            if value is not None and (not isinstance(value, int) or isinstance(value, bool)
                                      or value < 0):
                raise _refused(self.name, f"{key} must be a non-negative integer, not {value!r}")
        self.min_items: int = schema.get("minItems", 0)
        self.max_items: int | None = schema.get("maxItems")
        self.unique: bool = schema.get("uniqueItems") is True
        self.items = _items(schema, self.name)
        self._validator: Any = None

    def __repr__(self) -> str:
        return f"ListLanguage({self.name!r})"

    # ---- membership

    def _validator_for(self) -> Any:
        """Intent:
            The Draft 2020-12 validator for the array schema, built on first use.
        """
        if self._validator is None:
            from jsonschema import Draft202012Validator
            self._validator = Draft202012Validator(self.document)
        return self._validator

    @property
    def refusal(self) -> Refusal:
        """A function refuses an invalid list with jsonschema's own
        validation error."""
        from jsonschema.exceptions import ValidationError
        return Refusal("jsonschema ValidationError", raises=ValidationError)

    def explain(self, value: Any) -> list[Problem] | None:
        from .ecosystems.jsonschema import _path
        if not isinstance(value, list):
            return [Problem("", "a list", value)]
        try:
            problems = [Problem(_path(err.absolute_path), err.message, err.instance)
                        for err in self._validator_for().iter_errors(value)]
        except RecursionError:
            problems = [Problem("", "within jsonschema's own depth limit", "a nested list")]
        return problems or None

    def contains(self, value: Any) -> bool:
        return self.explain(value) is None

    # ---- drawing

    def _length(self, rng: random.Random) -> int:
        """Intent:
            A list length in the schema's bounds, up to `_DRAWN_LENGTH` past the lower
            bound when no upper bound is stated.
        """
        hi = self.max_items if self.max_items is not None else self.min_items + _DRAWN_LENGTH
        return rng.randint(self.min_items, max(self.min_items, hi))

    def sample(self, rng: random.Random) -> list[Any]:
        for _ in range(_TRIES):
            n = self._length(rng)
            out: list[Any] = []
            for _ in range(n * 4 + 4):
                if len(out) == n:
                    break
                try:
                    item = self.items.draw(rng)
                except NoMember:
                    break
                if self.unique and any(_gen._same(item, seen) for seen in out):
                    continue
                out.append(item)
            if self.contains(out):
                return out
        raise NoMember(self.name, _TRIES)

    def members(self, limit: int) -> tuple[Any, ...] | None:
        """The one member of a list language whose lists are all empty,
        else None."""
        if self.max_items == 0:
            return ([],) if self.contains([]) else ()
        return None

    def _filled(self, head: list[Any]) -> list[Any] | None:
        """Intent:
            `head` padded with the simplest item up to the lower bound, or None when there
            is no simplest item to pad with.
        """
        if len(head) >= self.min_items:
            return head
        simplest = self.items.simplest()
        if simplest is None:
            return None
        return head + [copy.deepcopy(simplest) for _ in range(self.min_items - len(head))]

    def hazards(self) -> tuple[HazardValue, ...]:
        """The empty list, one simplest item, the list at each bound
        stated, a long list where no upper bound is stated, two equal
        items where duplicates are allowed, and each item hazard in a
        list of its own (padded to the lower bound); each one a member."""
        simplest = self.items.simplest()
        candidates: list[tuple[str, Any, str]] = [("empty", [], "the empty list")]
        if simplest is not None:
            candidates.append(("shape", [simplest], "one item, the simplest"))
            if self.min_items > 1:
                candidates.append(("shape", [simplest] * self.min_items,
                                   f"{self.min_items} items, the fewest allowed"))
            if self.max_items is not None and self.max_items > 1:
                candidates.append(("length", [simplest] * self.max_items,
                                   f"{self.max_items} items, the most allowed"))
            if self.max_items is None:
                candidates.append(("length", [simplest] * max(_LONG, self.min_items),
                                   f"{max(_LONG, self.min_items)} items"))
            if not self.unique:
                candidates.append(("duplicate", [simplest, copy.deepcopy(simplest)],
                                   "two equal items"))
        for hazard in self.items.hazards():
            filled = self._filled([hazard.value])
            if filled is not None:
                candidates.append((hazard.kind, filled, f"one item: {hazard.note}"))
        out: list[HazardValue] = []
        seen: list[Any] = []
        for kind, value, note in candidates:
            if any(_gen._same(value, s) for s in seen) or not self.contains(value):
                continue
            seen.append(value)
            out.append(HazardValue(kind, value, note))
        return tuple(out)

    def outside(self, rng: random.Random) -> Any:
        """A non-member near the boundary: not a list, one item past
        the upper bound or short of the lower, an item outside the item
        language, or two equal items where items must be unique."""
        simplest = self.items.simplest()
        candidates: list[Any] = [{}]
        if simplest is not None:
            if self.max_items is not None:
                candidates.append([simplest] * (self.max_items + 1))
            if self.min_items > 0:
                candidates.append([simplest] * (self.min_items - 1))
            if self.unique:
                candidates.append(self._filled([simplest, copy.deepcopy(simplest)]))
        try:
            bad = self.items.outside(rng)
        except Exception:
            bad = None
        if bad is not None:
            candidates.append(self._filled([bad]) or [bad])
        rng.shuffle(candidates)
        for value in candidates:
            if value is not None and not self.contains(value):
                return value
        return None

    def shrink(self, value: Any) -> Iterable[Any]:
        """Lists one step smaller, each a member: the empty list, each
        half, one item dropped, then one item made simpler."""
        if not isinstance(value, list) or not self.contains(value):
            return ()
        half = len(value) // 2
        candidates: list[Any] = [[], value[:half], value[half:]]
        candidates += [value[:i] + value[i + 1:] for i in range(len(value))]
        for i, item in enumerate(value[:_SHRUNK_ITEMS]):
            for smaller in list(self.items.shrink(item))[:_SHRUNK_ITEMS]:
                if not _gen._same(smaller, item):
                    candidates.append([*value[:i], smaller, *value[i + 1:]])
        out: list[Any] = []
        for candidate in candidates:
            if len(candidate) > len(value) or _gen._same(candidate, value) \
                    or any(_gen._same(candidate, s) for s in out):
                continue
            if self.contains(candidate):
                out.append(candidate)
        return out

    # ---- the rest of the protocol

    def fields(self) -> dict[str, Any] | None:
        return None

    def render(self, ascii_mode: bool = True) -> str:
        return f"L[{self.name}]"

    def to_json(self) -> dict[str, Any]:
        return copy.deepcopy(self.document)


__all__ = ["ListLanguage", "READ_KEYWORDS", "looks_like_array_schema"]
