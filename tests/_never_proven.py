# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""What the tests of inclusions the library refutes share: each library's own validation run
on a witness, and the check that the encoding never proves such an inclusion."""
from typing import Any


def admits(language: Any, record: Any) -> bool:
    """Whether the library behind `language` (a JSON Schema dict, read by the validator its
    `$schema` names, or a pydantic model) accepts `record`."""
    if isinstance(language, dict):
        import jsonschema
        return jsonschema.validators.validator_for(language)(language).is_valid(record)
    from pydantic import ValidationError
    try:
        language.model_validate(record)
    except ValidationError:
        return False
    return True


def assert_refuted_and_never_proven(older: Any, newer: Any, witness: Any) -> None:
    """The libraries accept `witness` on the older side and refuse it on the newer, and the
    inclusion of `older` in `newer` is not proven; when it is falsified, the record reported is
    one the libraries agree on too."""
    from mathema_language import smt
    assert admits(older, witness) and not admits(newer, witness)
    result = smt._schema_inclusion(older, newer)
    assert result.verdict != "proven", str(result)
    if result.verdict == "falsified":
        assert admits(older, result.witness) and not admits(newer, result.witness), str(result)
