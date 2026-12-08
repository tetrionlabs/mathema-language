# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""The shop's JSON: settings files and the documents its API accepts."""
import json


def settings_keys(text: str) -> int:
    """How many keys a settings document holds, at every level."""
    return _keys(json.loads(text))


def _keys(value) -> int:
    if isinstance(value, dict):
        return len(value) + sum(_keys(v) for v in value.values())
    if isinstance(value, list):
        return sum(_keys(v) for v in value)
    return 0


def resave(text: str) -> str:
    """A settings document written back out after it is read."""
    return json.dumps(json.loads(text))


#: the lines of an order, as the API accepts them: a JSON array of one to
#: fifty lines
ORDER_LINES = {
    "type": "array",
    "minItems": 1,
    "maxItems": 50,
    "items": {
        "type": "object",
        "properties": {
            "sku": {"type": "string", "maxLength": 12},
            "qty": {"type": "integer", "minimum": 1, "maximum": 99},
        },
        "required": ["sku", "qty"],
    },
}


def units(lines: list) -> int:
    """How many units an order's lines hold."""
    return sum(line["qty"] for line in lines)


def audit_events(text: str) -> list:
    """The events of an audit log, one JSON document per line."""
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def audit_events_by_newline(text: str) -> list:
    """The events of an audit log, its lines split at the newline alone."""
    if text == "":
        return []
    return [json.loads(line) for line in text.removesuffix("\n").split("\n")]


def event_count(text: str) -> int:
    """How many events an audit log holds."""
    return len(audit_events_by_newline(text))
