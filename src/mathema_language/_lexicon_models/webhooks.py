# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A payment provider's charge events as a JSON Schema, and an order's
lines as a JSON Schema array."""

CHARGE_EVENT = {
    "type": "object",
    "properties": {
        "type": {"enum": ["charge.succeeded", "charge.failed", "charge.refunded"]},
        "amount": {"type": "integer", "minimum": 0},
    },
    "required": ["type", "amount"],
    "additionalProperties": False,
}

#: the lines of an order as an API accepts them: one to fifty, each with
#: a quantity from 1 to 99
ORDER_LINES = {
    "type": "array",
    "minItems": 1,
    "maxItems": 50,
    "items": {"type": "object",
              "properties": {"sku": {"type": "string", "maxLength": 12},
                             "qty": {"type": "integer", "minimum": 1, "maximum": 99}},
              "required": ["sku", "qty"]},
}
