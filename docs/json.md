<!-- github-only -->
> This page is part of the mathema documentation, [read it on the site](https://mathema.tetrionlabs.com/language/reference/json/).
<!-- /github-only -->

# JSON

<!-- shop: config -->
<!-- requires-python: 3.12 -->

`L[json]` is every document Python's JSON parser accepts, which is more
than the JSON standard: a bare `NaN`, `Infinity` and `-Infinity` are
members, since a function reading JSON with `json.loads` will be handed
them, and a function that breaks on them is falsified rather than the
language narrowed. The probe tries JSON's own hazards first: a number
past the largest double, the bare `NaN`, an escaped lone surrogate,
fifty nested arrays, and documents nested past Python's recursion limit
that the parser still accepts.

The examples are the shop's settings files, from
`examples/shop/config.py`.

## Nesting

Code that walks a parsed document recursively stops at Python's
recursion limit, a thousand frames, while from Python 3.12 the parser
accepts documents nested almost ten thousand deep:

```python
def settings_keys(text: str) -> int:
    """How many keys a settings document holds, at every level."""
    return _keys(json.loads(text))
```

```text
f = settings_keys
for text in L[json], f(text) >= 0
    falsified

for text in L[json, depth <= 100], f(text) >= 0
    holds
```

The first is falsified by a document nested past the recursion limit,
which raises `RecursionError`; the second states the depth the service
accepts and holds. Three refinements bound a document inside the
brackets, counted over the document's values and containers:

| Refinement | Counts | A document at 3 |
|---|---|---|
| `depth` | containers along the deepest path | `[[[]]]` |
| `nodes` | every value and container | `{"a": 0, "b": 0}` |
| `width` | the most items or keys one container holds | `[0, 0, 0]` |

Each reads `<=`, `<`, `>=`, `>` or an interval, `in [1, 50]`, and they
combine: `L[json, depth <= 6, width <= 100]`. The probe tries the
document at each bound, as an array and as an object, and one just past
it:

```text
f = settings_keys
for text in L[json, nodes <= 20], f(text) <= 9
    falsified   text = '{" ":0,"1":0,"a":0,"k":0,"3":0,"":0,"5":0,"6":0,"7":0,"8":0}': 10 vs 9

for text in L[json, nodes <= 20], f(text) <= 19
    holds
```

## Round trips and the bare NaN

Reading a document and writing it back is the most common JSON
operation, and the claim that it loses nothing is stated over the
parsed values, with `json.loads` bound in the claim:

```python
def resave(text: str) -> str:
    """A settings document written back out after it is read."""
    return json.dumps(json.loads(text))
```

```text
f = resave
let loads = json.loads, for text in L[json, depth <= 100], loads(f(text)) == loads(text)
    falsified   text = 'NaN': nan vs nan, and a nan is no value
```

A bare `NaN` parses to a float NaN, and a NaN is no value and equal to
nothing, itself included, so the round trip cannot be shown to preserve
it. A service that must never store one says so by rejecting it on the
way in.

## Arrays

A JSON Schema whose top level is an array reads as a language of
lists, with no new word: `L[shop.config.ORDER_LINES]` names the array
schema the shop's API accepts, and its members are Python lists. Its
items are the language of the `items` schema, a record language when the
items are objects, and the bounds the array states, `minItems`,
`maxItems` and `uniqueItems`, hold in membership and in every list
drawn. Membership is the `jsonschema` validator's, as for a record
schema ([JSON Schema](adaptor-jsonschema.md)).

```python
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
```

```text
f = units
for lines in L[shop.config.ORDER_LINES], f(lines) >= 1
    holds

for lines in L[shop.config.ORDER_LINES], f(lines) <= 4950
    holds
```

The probe tries the empty list (where the schema allows it), one item,
the list at each bound, a thousand items where no `maxItems` is stated,
two equal items where duplicates are allowed, and each item hazard in a
list of its own. A witness shrinks by dropping items before it
simplifies the ones left.

A function's output is held to a list language with `in`, which is
decided by running the code: `for x in ..., f(x) in L[pkg.LINES]`.

Any other keyword at the top of the array, such as `prefixItems`,
`contains`, `enum` or `not`, is refused by name when the schema is
read, as are `items` given as a boolean and a nullable array
(`"type": ["array", "null"]`).

## JSON Lines

`L[jsonl]` (:draft) is the JSON Lines documents, as
[jsonlines.org](https://jsonlines.org) describes them: lines separated
by `\n`, each one JSON value `json.loads` reads. A line ends at `\n`
alone. Where the format leaves a case open, the language takes the
strict reading:

| Document | Member | Why |
|---|---|---|
| `""` | yes | the empty document holds zero records |
| `"0\n"`, `"0"` | yes | a final `\n` is allowed, and so is its absence |
| `"0\r\n1\r\n"` | yes | a `\r` is part of its line, and JSON reads it as whitespace |
| a raw U+2028, U+2029 or U+0085 inside a string | yes | only `\n` ends a line |
| `"\n"`, `"0\n\n1\n"`, `"0\n \n1\n"` | no | a blank line, or one of whitespace alone, is not a JSON value |
| a leading byte-order mark | no | `json.loads` refuses it |
| a document written across lines | no | each of its lines is a fragment |

`str.splitlines` also splits at U+2028, U+2029, U+0085 and other
characters that `json.dumps(..., ensure_ascii=False)` writes raw inside
a string, so a reader built on it breaks a valid record in two. The
probe tries those records first, then the empty document, one record
with and without a final newline, CRLF and mixed line ends, records of
different kinds, a record nested past the recursion limit, and ten
thousand records.

```python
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
```

```text
f = audit_events
for text in L[jsonl], is_language_defined(text)
    falsified   text = '{"":"\u2028"}' (inside L[jsonl]) raised JSONDecodeError

f = audit_events_by_newline
for text in L[jsonl], is_language_defined(text)
    holds

f = event_count
for text in L[jsonl, lines <= 100], f(text) <= 100
    holds
```

`is_language_defined` also feeds the reader documents just outside the
language, a blank line among them, and the second reader refuses each
one, since `json.loads` raises on an empty line.

The `lines` refinement (:draft) bounds the number of records, and
`depth`, `nodes` and `width` bound the largest line:
`L[jsonl, lines <= 1000, depth <= 6]`. `lines` on any other language is
refused.

## Inclusion between list languages

`L[pkg.A] subset L[pkg.B]` over two list languages, or over `L[jsonl]`,
is reported unknown, with the reason: mathema decides a relation between
languages from their regular-language definitions, and these languages
are not regular. It is never approximated. What a function returns is
held to a list language with `in`, as above.

## Recipes

| To say | Write |
|---|---|
| it handles any document the parser accepts | `for s in L[json], is_language_defined(s)` |
| it handles documents up to the depth you accept | `for s in L[json, depth <= 100], ...` |
| reading and writing loses nothing | `let loads = json.loads, for s in L[json], loads(f(s)) == loads(s)` |
| formatting twice is formatting once | `for s in L[json], f(f(s)) == f(s)` |
| it handles every list an array schema admits | `for xs in L[pkg.LINES], is_language_defined(xs)` |
| it reads every JSON Lines document | `for s in L[jsonl], is_language_defined(s)` |
| it reads logs of up to 1000 records | `for s in L[jsonl, lines <= 1000], ...` |
