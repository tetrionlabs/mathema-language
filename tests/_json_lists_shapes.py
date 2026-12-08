# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""JSON Schemas whose top level is an array, and the functions the list
language tests claim things about."""

ITEM = {"type": "object",
        "properties": {"sku": {"type": "string", "maxLength": 8},
                       "price": {"type": "number", "minimum": 0, "maximum": 100}},
        "required": ["sku", "price"]}

#: a basket: up to five items, each with a price in [0, 100]
BASKET = {"title": "Basket", "type": "array", "items": ITEM, "maxItems": 5}

#: a basket of one to three items, each priced at most 10
SMALL_BASKET = {"title": "SmallBasket", "type": "array", "minItems": 1, "maxItems": 3,
                "items": {"type": "object",
                          "properties": {"sku": {"type": "string", "maxLength": 8},
                                         "price": {"type": "number", "minimum": 0,
                                                   "maximum": 10}},
                          "required": ["sku", "price"]}}

#: prices alone, any number of them
PRICES = {"type": "array", "items": {"type": "number", "minimum": 0, "maximum": 100}}

#: at most three prices in [0, 10]
FEW_PRICES = {"type": "array", "maxItems": 3,
              "items": {"type": "number", "minimum": 0, "maximum": 10}}

#: distinct tags
TAGS = {"type": "array", "items": {"type": "string", "maxLength": 4}, "uniqueItems": True}

#: items named through a local definition
REFERRED = {"type": "array", "items": {"$ref": "#/$defs/line"}, "minItems": 1,
            "$defs": {"line": {"type": "object",
                               "properties": {"qty": {"type": "integer", "minimum": 1,
                                                      "maximum": 9}},
                               "required": ["qty"]}}}


def basket_total(xs: list) -> float:
    """The sum of the prices in a basket."""
    return sum(x["price"] for x in xs)


def dearest(xs: list) -> float:
    """The highest price in a basket."""
    return max(x["price"] for x in xs)


def identity(xs: list) -> list:
    """The basket as given."""
    return xs


#: a stock-keeping unit: three capitals, a hyphen, digits
SKU = {"type": "string", "pattern": "^[A-Z]{3}-[0-9]+$"}

#: any code of capitals, hyphens and digits
CODE = {"type": "string", "pattern": "^[A-Z0-9-]+$"}

#: a short code, by length alone
SHORT = {"type": "string", "maxLength": 8}

#: a SKU of at most eight characters
SHORT_SKU = {"type": "string", "pattern": "^[A-Z]{3}-[0-9]+$", "maxLength": 8}


def sku_number(code: str) -> int:
    """The number after a SKU's hyphen."""
    return int(code.split("-")[1])
