# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A dataclass, a plain record or an argparse namespace ranges over Python objects, and parsed
JSON values are Python objects, so a relation with such a language on either side is decided
over Python objects: a proof says so, and a value only Python input gives (`Decimal(2)` for a
level of 2) breaks it. Every verdict says what it was decided over, in its own text too."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

import pytest

pytest.importorskip("z3")
pytest.importorskip("jsonschema")


@dataclass
class Two:
    x: Literal[2]


def _obj(prop):
    return {"type": "object", "properties": {"x": prop}, "required": ["x"]}


def test_a_level_into_a_json_schema_integer_is_never_proven_over_python_objects():
    import jsonschema

    from mathema_language import smt
    from mathema_language.schema.adaptors import adapt_row
    newer = _obj({"type": "integer"})
    assert smt._admits(adapt_row(Two), {"x": Decimal(2)})
    assert not jsonschema.Draft202012Validator(newer).is_valid({"x": Decimal(2)})
    result = smt._schema_inclusion(Two, newer)
    assert result.verdict != "proven", str(result)
    assert "Python objects" in str(result)


def test_a_proof_with_python_objects_on_one_side_says_so():
    from mathema_language import smt
    result = smt._schema_inclusion(Two, _obj({"enum": [2]}))
    assert result.verdict == "proven", str(result)
    assert result.premise == "over Python objects"
    assert "over Python objects" in str(result)


def test_a_proof_over_parsed_json_values_says_so_in_its_text():
    from mathema_language import smt
    result = smt._schema_inclusion(_obj({"type": "integer", "minimum": 1}), _obj({"type": "integer"}))
    assert result.verdict == "proven"
    assert "over parsed JSON values (the default input)" in str(result)
