# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""The refinement keys this package serves inside `L[...]`, each
registered under mathema's `mathema.language_refinements` group and
built from mathema's `RefinedLanguage` kit.

- `len`: the length in code points, Python's `len`; the plain member of
  length `n` is one repeated simple character the language admits
  (`"a" * 80`), a built member a run of the language's own members cut
  to length.
- `depth`, `nodes`, `width`: the structure of a nested member. On a
  row language they count records (`schema.structure`): records along
  the deepest path, records in all, and the most records one record
  holds directly. On `L[json]` they count as `vocabulary.tree` does,
  every container a level and every value a node, measured off the text
  so any depth is read. On a language of plain text they are refused. The
  plain member at a bound for `L[json]` is the simplest document with
  that measure (`[[[]]]` for depth 3), and built members are random
  documents of exactly that measure. On `L[jsonl]` they measure the
  largest line.
- `lines` (:draft): the records of a JSON Lines document, on `L[jsonl]`
  alone; the plain member of `n` records is `n` lines of `0`."""
from __future__ import annotations

import random
from typing import Any

from ._surface import HazardValue, RefinedLanguage, domain_bound_from_json

_SIMPLE = ("a", "0", "x", "A", " ")


def _range(interval: Any) -> tuple[int, int | None]:
    """Intent:
        The integer bounds an interval admits, (first, last), with last None when the
        interval is unbounded above; an open end moves the bound inward by one.
    """
    lo, hi = interval[0], interval[1]
    first = int(lo) if getattr(interval, "closed_lo", True) else int(lo) + 1
    if hi == float("inf"):
        return first, None
    return first, int(hi) if getattr(interval, "closed_hi", True) else int(hi) - 1


def length(language: Any, interval: Any) -> Any:
    """The members of `language` whose length in code points lies in
    `interval`."""

    def plain(n: int) -> str | None:
        for ch in _SIMPLE:
            if language.contains(ch * n):
                return ch * n
        return None

    def build(rng: random.Random, n: int) -> str | None:
        for _ in range(100):
            s = language.sample(rng)
            if isinstance(s, str) and len(s) == n:
                return s
        for _ in range(100):
            run = ""
            while len(run) < n:
                piece = language.sample(rng)
                if not isinstance(piece, str):
                    return None
                run += piece or _SIMPLE[0]
            if language.contains(run[:n]):
                return run[:n]
        return None

    lo, hi = _range(interval)
    schema = {"minLength": lo, **({"maxLength": hi} if hi is not None else {})}
    return _LengthLanguage(language, "len", interval, measure=len, plain=plain, build=build,
                           schema=schema, hazard_kind="length")


def _changes_length(s: str) -> bool:
    """Intent:
        Whether case mapping or a Unicode normal form changes the length of `s`.
    """
    import unicodedata
    forms = (s.upper(), s.lower(), s.casefold(),
             *(unicodedata.normalize(f, s) for f in ("NFC", "NFD", "NFKC", "NFKD")))
    return any(len(t) != len(s) for t in forms)


class _LengthLanguage(RefinedLanguage):
    """A length-bounded language whose hazards also hold each base
    hazard that changes length under case mapping or normalisation,
    repeated up to the upper bound: the input that grows the most."""

    def to_json(self) -> dict[str, Any]:
        """The base's persisted form with the length bound; a base that
        states a `term` states the refined one, its strings of a
        length in the bound."""
        out = dict(super().to_json())
        if isinstance(out.get("term"), dict):
            from .text._algebra import of_length
            out["term"] = of_length(out["term"], int(self.lo), self.hi)
        if self.hi is not None:
            # a language of bounded length is finite, so a base's reason
            # for having no term does not carry over
            out.pop("no_term", None)
        return out

    def hazards(self) -> tuple[Any, ...]:
        out = list(super().hazards())
        if self.hi is None:
            return tuple(out)
        seen = [h.value for h in out]
        for h in self.base.hazards():
            v = h.value
            if not isinstance(v, str) or not v or len(v) > self.hi or not _changes_length(v):
                continue
            filled = v * (self.hi // len(v))
            if filled not in seen and self.contains(filled):
                seen.append(filled)
                out.append(HazardValue("length", filled,
                                       f"{h.note}, repeated to len {len(filled)}"))
        return tuple(out)


def length_bound(lo: int, hi: int | None) -> Any:
    """The interval of lengths from `lo` to `hi` (None for no upper
    bound), as a refinement reads it."""
    return domain_bound_from_json({"lo": float(lo), "hi": float("inf") if hi is None else float(hi),
                                   "closed_lo": True, "closed_hi": True})


_STRUCTURE_KEYS = {"depth": 0, "nodes": 1, "width": 2}


def _denotes_json(language: Any) -> bool:
    """Intent:
        Whether the language beneath any refinements of `language` is `L[json]`.
    """
    base = language
    while hasattr(base, "base"):
        base = base.base
    return getattr(base, "name", None) == "json"


def _denotes_jsonl(language: Any) -> bool:
    """Intent:
        Whether the language beneath any refinements of `language` is `L[jsonl]`.
    """
    base = language
    while hasattr(base, "base"):
        base = base.base
    return getattr(base, "name", None) == "jsonl"


def _largest_line(index: int) -> Any:
    """Intent:
        The function that takes a JSON Lines document to the largest `index` measure
        (depth, nodes or width) over its lines, 0 for the empty document.
    """
    from .text.json_structure import scan
    from .text.predicates import jsonl_lines

    def measure(value: Any) -> int | None:
        if not isinstance(value, str):
            return None
        return max((scan(line)[index] for line in jsonl_lines(value)), default=0)
    return measure


def _structure_measure(language: Any, key: str) -> Any:
    """Intent:
        The function that takes the `key` measure (depth, nodes or width) of a member of
        `language`: off the text for `L[json]`, in records for a row language, else in
        containers and values.

    Raises:
        ValueError: `language` is a language of plain text, which has no structure to
            measure.
    """
    from .text.json_structure import scan
    from .vocabulary.tree import _walk

    index = _STRUCTURE_KEYS[key]
    if _denotes_jsonl(language):
        return _largest_line(index)
    if _denotes_json(language):
        return lambda value: scan(value)[index] if isinstance(value, str) else None
    if getattr(language, "kind", None) in ("string",):
        raise ValueError(
            f"{key} measures the structure of a nested value; L[{language.name}] "
            "is plain text. Refine a language of nested values: L[json], or a "
            "record language such as L[myapp.Comment]")
    base = _row_base(language)
    if base is not None:
        from .schema.structure import record_measures
        return lambda value: record_measures(base.schema, value)[index]
    return lambda value: _walk(value)[index]


def _row_base(language: Any) -> Any:
    """Intent:
        The row language beneath any refinements of `language`, or None when it is not a row
        language with a schema.
    """
    base = language
    while hasattr(base, "base"):
        base = base.base
    return base if getattr(base, "kind", None) == "row" and hasattr(base, "schema") else None


def _json_plain(key: str, n: int) -> str | None:
    """Intent:
        The simplest JSON document whose `key` measure is exactly `n`, or None when no
        document has it.

    Notes:
        Depth n is n nested empty arrays (`0` at depth 0); nodes and width use one flat
        array of zeros.
    """
    if n < 0:
        return None
    if key == "depth":
        return "[" * n + "]" * n if n else "0"
    if key == "nodes":
        return None if n == 0 else "0" if n == 1 else "[" + ",".join(["0"] * (n - 1)) + "]"
    return "[" + ",".join(["0"] * n) + "]"


def _json_build(key: str, rng: random.Random, n: int) -> str | None:
    """Intent:
        A random JSON document whose `key` measure (depth, nodes or width) is `n`; None only
        for a node count below one, which no document has.
    """
    import json

    def scalar() -> Any:
        return rng.choice([0, 1, -1, 2.5, "a", "", True, False, None])

    if key == "depth":
        value: Any = scalar()
        for _ in range(n):
            extra = [scalar() for _ in range(rng.randint(0, 3))]
            if rng.random() < 0.5:
                value = [*extra[:1], value, *extra[1:]]
            else:
                value = {"k": value, **{f"v{i}": x for i, x in enumerate(extra)}}
        return json.dumps(value)
    if key == "nodes":
        if n < 1:
            return None
        # a random tree of exactly n nodes: each new node hangs under an
        # earlier one, and a node with children is a container
        parents = [rng.randrange(i) for i in range(1, n)]
        kids: dict[int, list[int]] = {}
        for child, parent in enumerate(parents, start=1):
            kids.setdefault(parent, []).append(child)
        built: dict[int, Any] = {}
        for node in range(n - 1, -1, -1):
            below = [built[k] for k in kids.get(node, [])]
            built[node] = below if node in kids else scalar()
        return json.dumps(built[0])
    width = n
    rows = [scalar() for _ in range(width)]
    for i in range(len(rows)):
        if rng.random() < 0.3:
            rows[i] = [scalar() for _ in range(rng.randint(0, max(0, width)))]
    return json.dumps(rows)


def _row_member(language: Any, key: str, n: int) -> Any:
    """Intent:
        A member of a recursive row language whose `key` measure is exactly `n`, from its
        one-chain spines and its single wide node, or None when neither shape has that
        measure.
    """
    base = _row_base(language)
    if n < 0 or base is None or not hasattr(base, "_spine"):
        return None
    measure = _structure_measure(language, key)
    shapes = (base._wide,) if key == "width" else (base._spine, base._wide)
    for shape in shapes:
        size = 0 if shape == base._wide else 1
        while size <= n + 2:
            candidate = shape(size)
            if candidate is None:
                break
            measured = measure(candidate)
            if measured == n:
                return candidate
            if measured > n:
                break
            size += 1
    return None


def _json_object(key: str, n: int) -> str | None:
    """Intent:
        A JSON document made of objects whose `key` measure is exactly `n`, or None when
        none has it: nested one key deep for depth, one flat object for nodes (itself and
        its values) and width (its keys).
    """
    import json

    if key == "depth":
        if n < 1:
            return None
        value: Any = {}
        for _ in range(n - 1):
            value = {"k": value}
        return json.dumps(value)
    count = n - 1 if key == "nodes" else n
    if count < 0:
        return None
    return json.dumps({f"k{i}": 0 for i in range(count)})


class _JsonStructureLanguage(RefinedLanguage):
    """A structure refinement of `L[json]` whose hazards also hold an
    object at the upper bound, beside the array the plain member is, so
    code that walks keys meets the bound as well as code that walks
    items."""

    def to_json(self) -> dict[str, Any]:
        """The base's persisted form with the length bound; a base that
        states a `term` states the refined one, its strings of a
        length in the bound."""
        out = dict(super().to_json())
        if isinstance(out.get("term"), dict):
            from .text._algebra import of_length
            out["term"] = of_length(out["term"], int(self.lo), self.hi)
        # the base's reason speaks of every document, not of the ones a
        # structure bound keeps
        out.pop("no_term", None)
        return out

    def hazards(self) -> tuple[Any, ...]:
        out = list(super().hazards())
        if self.hi is None:
            return tuple(out)
        document = _json_object(self.key, self.hi)
        if document is not None and self.contains(document) \
                and document not in [h.value for h in out]:
            out.append(HazardValue(self.hazard_kind, document,
                                   f"an object with {self.key} {self.hi}, at the bound"))
        return tuple(out)


def structure(key: str) -> Any:
    """The refinement for `key` in `depth`, `nodes`, `width`."""

    def refine(language: Any, interval: Any) -> Any:
        measure = _structure_measure(language, key)
        if _denotes_jsonl(language):
            return RefinedLanguage(
                language, key, interval, measure=measure,
                plain=lambda n: _one_line(_json_plain(key, n)),
                build=lambda rng, n: _one_line(_json_build(key, rng, n)),
                schema={"x-mathema": {key: [_range(interval)[0], _range(interval)[1]]}},
                hazard_kind="shape")
        json_text = _denotes_json(language)
        kit = _JsonStructureLanguage if json_text else RefinedLanguage
        return kit(
            language, key, interval, measure=measure,
            plain=(lambda n: _json_plain(key, n)) if json_text else
            (lambda n: _row_member(language, key, n)),
            build=(lambda rng, n: _json_build(key, rng, n)) if json_text else None,
            schema={"x-mathema": {key: [_range(interval)[0], _range(interval)[1]]}},
            hazard_kind="shape")

    return refine


def _one_line(document: str | None) -> str | None:
    """Intent:
        A JSON document as a JSON Lines document of one record, ended by a newline.
    """
    return None if document is None else document + "\n"


def _jsonl_build(rng: random.Random, n: int) -> str:
    """Intent:
        A random JSON Lines document of exactly `n` records, each a document `L[json]`
        draws, its lines ended by a newline.
    """
    from .text.predicates import _generate_json
    return "".join(_generate_json(rng) + "\n" for _ in range(n))


def lines(language: Any, interval: Any) -> Any:
    """The JSON Lines documents of `language` whose number of records
    lies in `interval`.

    Raises:
        ValueError: `language` is not `L[jsonl]`, so it has no records to count.
    """
    if not _denotes_jsonl(language):
        raise ValueError(
            f"lines counts the records of a JSON Lines document; L[{language.name}] is not "
            "one. Refine L[jsonl]: L[jsonl, lines <= 1000]")
    from .text.predicates import jsonl_lines
    lo, hi = _range(interval)
    return RefinedLanguage(
        language, "lines", interval,
        measure=lambda value: len(jsonl_lines(value)) if isinstance(value, str) else None,
        plain=lambda n: "0\n" * n if n >= 0 else None,
        build=_jsonl_build,
        schema={"x-mathema": {"lines": [lo, hi]}}, hazard_kind="length")


depth = structure("depth")
nodes = structure("nodes")
width = structure("width")


__all__ = ["depth", "length", "length_bound", "lines", "nodes", "width"]
