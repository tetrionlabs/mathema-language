# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""JSON allows a space, a tab, a carriage return or a newline between
any two tokens, and a document saved to a file is often written across
lines (`json.dumps(value, indent=2)`) and ends with a newline. `L[json]`
tries such documents among its hazards, so code that reads a document a
line at a time meets one."""
import json

import pytest

pytest.importorskip("mathema")

from mathema.languages import resolve_language  # noqa: E402


def _hazards():
    return [h.value for h in resolve_language("json").hazards()]


def test_a_hazard_is_written_across_lines():
    across = [v for v in _hazards() if "\n" in v.strip()]
    assert across, _hazards()
    for text in across:
        json.loads(text)
        lines = text.splitlines()
        assert len(lines) > 1
        assert any(_fails(line) for line in lines), text


def test_a_hazard_ends_with_a_newline():
    assert any(v.endswith("\n") and v.strip() for v in _hazards()), _hazards()


def test_a_hazard_ends_lines_with_a_carriage_return():
    assert any("\r\n" in v for v in _hazards()), _hazards()


def _fails(line):
    try:
        json.loads(line)
    except ValueError:
        return True
    return False
