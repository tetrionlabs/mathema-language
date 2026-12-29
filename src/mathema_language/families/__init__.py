# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""The hazard families over text, registered under mathema's
`mathema.claim_families` group so `is_length_safe(s)` and
`is_encoding_safe(s)` parse and adjudicate like mathema's own members.

Each reads the language the target is declared over (`for s in
L[ascii]`), or every `str` when none is declared, and feeds the target
the language's own hazards of the kind the family is about. An
ACCIDENTAL crash, an exception type the body never raises itself, on a
member with no rejection is the falsification, with the input shrunk
to a minimal witness that stays inside the language; a deliberate
rejection (a `ValueError` the body raises) or a clean return holds.
Sampling never proves.
"""
from __future__ import annotations

import ast
import random
import unicodedata
from collections.abc import Callable
from typing import Any

from .._surface import (
    LanguageRef,
    SafetyFamily,
    call_with_target,
    pinned_float_env,
    probe_trials,
    resolve_language,
    shrink,
)
from ..text import UNICODE

#: the exception types that signal a crash rather than a rejection;
#: the same seven mathema's own fuzz family counts, pinned against it
#: by the integration test
ACCIDENTAL_CRASHES: tuple[type[BaseException], ...] = (
    TypeError, IndexError, UnicodeError, RecursionError, AttributeError,
    KeyError, OverflowError)

_LONG = 65536
#: the longest literal, in characters of its repr, that mathema reads back from a witness's
#: text to run it again
_WITNESS_LITERAL = 4096


def _languages(domain: dict[str, Any], target: str) -> tuple[str, list[Any]]:
    """Intent:
        Returns `(names, languages)`: the languages the target is declared over in the claim's
        domain, or the unicode language when the claim declares none.
    """
    bound = domain.get(target)
    if bound is None or getattr(bound, "base_type", None) != "L":
        return "unicode", [UNICODE]
    refs = [piece for piece in bound.pieces if isinstance(piece, LanguageRef)]
    return " | ".join(ref.name for ref in refs), [resolve_language(ref) for ref in refs]


def _contains(languages: list[Any], value: object) -> bool:
    """Intent:
        Whether `value` is a member of at least one of `languages`.
    """
    return any(language.contains(value) for language in languages)


def _key(value: object) -> object:
    """Intent:
        A hashable stand-in for deduplication: the value itself, or its repr when it does not
        hash (a record, a table).
    """
    try:
        hash(value)
        return value
    except TypeError:
        return repr(value)


def _hazard_values(languages: list[Any], kinds: tuple[str, ...] | None = None) -> list[Any]:
    """Intent:
        The hazard members of `languages`, restricted to `kinds` or of every kind when `kinds`
        is None, each listed once in corpus order.
    """
    out: list[Any] = []
    seen: set[object] = set()
    for language in languages:
        for hazard in language.hazards():
            key = _key(hazard.value)
            if (kinds is None or hazard.kind in kinds) and key not in seen:
                seen.add(key)
                out.append(hazard.value)
    return out


def _raised_by_the_body(tree: ast.AST | None) -> frozenset[str]:
    """Intent:
        The exception type names the parsed body raises explicitly. An exception of one of
        these types counts as a deliberate rejection rather than a crash.
    """
    if tree is None:
        return frozenset()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            if isinstance(exc, ast.Name):
                names.add(exc.id)
    return frozenset(names)


def _codecs_named(tree: ast.AST | None) -> list[str]:
    """Intent:
        The codec names passed as string literals to `.encode()` or `.decode()` calls in the
        parsed body, as written.
    """
    if tree is None:
        return []
    out: list[str] = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("encode", "decode") and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            out.append(node.args[0].value)
    return out


#: a member each codec cannot encode, the boundary the family visits
_CODEC_BOUNDARIES: dict[str, str] = {
    "ascii": "\x80", "us-ascii": "\x80", "latin-1": "Ā",
    "latin1": "Ā", "iso-8859-1": "Ā", "cp1252": "Ā",
    "utf-8": "\ud800", "utf8": "\ud800", "utf-16": "\ud800",
    "utf-32": "\ud800",
}


def _decline(fn: Any, facts: Any, lhs_src: str, rhs_src: str, relation: str,
             domain: dict[str, Any] | None = None,
             tolerance: float | None = None) -> None:
    """Intent:
        The derive half of both hazard families. It always returns None, leaving the verdict to
        the probe trials, since nothing about a crash on a hazard input is derived symbolically.
    """
    return None


def _string_params(fn: Any, facts: Any) -> set[str]:
    """Intent:
        The parameters the body treats as text, which are the targets these families suggest.
    """
    return {p for p in facts.params if facts.param_kinds.get(p) == "string"}


def _describe(value: str) -> str:
    """Intent:
        Renders a member for a witness message: its whole repr, a literal mathema reads back
        to run the witness, plus the Unicode name and category for a single character, or the
        length for a string over 40 characters.
    """
    if len(value) == 1:
        name = unicodedata.name(value, "unnamed")
        return f"{value!r} ({name}, category {unicodedata.category(value)})"
    if len(value) > 40:
        return f"{value!r} ({len(value)} characters)"
    return repr(value)


def _article(word: str) -> str:
    """Intent:
        Returns `word` prefixed with "a" or "an", chosen by whether its first letter is a vowel.
    """
    return f"{'an' if word[:1].lower() in 'aeiou' else 'a'} {word}"


def _probe_over(kinds: tuple[str, ...], extra: Callable[..., list[str]],
                crashes: tuple[type[BaseException], ...],
                what: str) -> Callable[..., Any]:
    """Intent:
        Builds a probe half that feeds the target the language's hazards of `kinds` plus the
        in-language members `extra(languages, facts)` returns, and falsifies on any of `crashes`.

    Notes:
        An exception type the body raises itself is treated as a rejection and not counted. A
        crashing input is shrunk to a minimal witness that stays inside the language; a
        RecursionError's witness is that member repeated twice where it still overflows. A
        crash whose shortest member found has a literal past `_WITNESS_LITERAL` characters
        leaves the claim unknown, naming its length, unless another member falsifies it.
    """

    def probe(fn: Any, facts: Any, cj: Any, domain: dict[str, Any],
              rng: random.Random, trials: int) -> Any:
        target = cj.lhs
        if target not in facts.params:
            return None
        names, languages = _languages(domain, target)
        deliberate = _raised_by_the_body(facts.tree)
        counted = tuple(t for t in crashes if t.__name__ not in deliberate)
        corpus = _hazard_values(languages, kinds)
        seen = {_key(v) for v in corpus}
        for value in extra(languages, facts):
            if _key(value) not in seen and _contains(languages, value):
                seen.add(_key(value))
                corpus.append(value)
        if not corpus:
            return ("skipped", 0, f"L[{names}] has no {what} hazard to try")

        def crash_on(args: list[Any], value: Any) -> str | None:
            try:
                with pinned_float_env():
                    call_with_target(fn, facts, target, args, value)
            except counted as exc:
                return type(exc).__name__
            except Exception:
                return None
            return None

        state: dict[str, Any] = {"i": 0, "too_long": None}

        def trial(args: list[Any]) -> Any:
            if state["i"] >= len(corpus):
                return True
            value = corpus[state["i"]]
            state["i"] += 1
            exc = crash_on(args, value)
            if exc is None:
                return True

            def crashes(s: Any) -> bool:
                return crash_on(args, s) is not None and _contains(languages, s)

            minimal = shrink(value, crashes)
            # a recursion overflow depends on the depth the call starts at: the member twice
            # over overflows from a shallower start too, as when mathema runs the witness again
            doubled = minimal * 2 if isinstance(minimal, str) else minimal
            if exc == "RecursionError" and len(repr(doubled)) <= _WITNESS_LITERAL \
                    and crashes(doubled):
                minimal = doubled
            if len(repr(minimal)) > _WITNESS_LITERAL:
                state["too_long"] = state["too_long"] or (exc, len(minimal))
                return None
            return (f"{target} = {_describe(minimal)} (inside L[{names}]) "
                    f"raised {exc} on {_article(what)} hazard, an unguarded crash, "
                    f"not a declared rejection")

        verdict, checked, said = probe_trials(fn, facts, target, domain, rng,
                                              max(trials, len(corpus)), trial)
        if verdict in ("holds", "skipped") and state["too_long"] is not None:
            exc, size = state["too_long"]
            return ("unknown", checked,
                    f"{target} raised {exc} on a member of {size} characters inside L[{names}], "  # :draft
                    f"the shortest found, whose literal is longer than the "
                    f"{_WITNESS_LITERAL} characters mathema reads a witness from, so it is "
                    f"not given as one")
        return verdict, checked, said

    return probe


def _long_members(languages: list[Any], facts: Any) -> list[str]:
    """Intent:
        One sixty-four kibibyte member per language, the language's first pool character
        repeated. A language with an empty pool contributes nothing.
    """
    out: list[str] = []
    for language in languages:
        pool = getattr(language, "pool", "") or ""
        if pool:
            out.append(pool[0] * _LONG)
    return out


def _codec_boundaries(languages: list[Any], facts: Any) -> list[str]:
    """Intent:
        For each codec the body names that has a known boundary, the first character that codec
        cannot encode.
    """
    return [_CODEC_BOUNDARIES[codec.lower()]
            for codec in _codecs_named(facts.tree)
            if codec.lower() in _CODEC_BOUNDARIES]


#: `is_length_safe(s)`: the long and pathological members of the
#: language (an overlong string, deep nesting, a backtracking shape)
#: reach the body without an accidental crash
LENGTH_SAFE = SafetyFamily(
    "is_length_safe", derive=_decline,
    probe=_probe_over(("length",), _long_members, ACCIDENTAL_CRASHES, "length"),
    suggest_targets=_string_params, probe_route="probe:minimal_example")

#: `is_encoding_safe(s)`: the control and format code points, the
#: combining marks, the surrogates, the characters that change under
#: case or normalisation, and the member past every codec boundary the
#: body names, reach the body without an accidental crash
ENCODING_SAFE = SafetyFamily(
    "is_encoding_safe", derive=_decline,
    probe=_probe_over(("control", "encoding"), _codec_boundaries,
                      ACCIDENTAL_CRASHES, "encoding"),
    suggest_targets=_string_params, probe_route="probe:minimal_example")

__all__ = ["ACCIDENTAL_CRASHES", "ENCODING_SAFE", "LENGTH_SAFE"]
