# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Tetrion Ltd
"""A record whose list field holds items of a finite type (a `Literal`,
an enumeration, a bool) and states a largest length lists every member:
each sequence of items from the shortest length allowed to the largest,
in order and with repeats, beside every value of the other fields. So a
claim over the record is decided by visiting each member, and a bug
only a few members expose is among them. A list field with no largest
length, or with items that are not finite, leaves the record unlisted,
as before."""
from dataclasses import dataclass
from typing import Annotated, Literal

from annotated_types import MaxLen, MinLen

from mathema_language.schema.adaptors.dataclass import adapt

Part = Literal["network", "files"]


@dataclass(frozen=True)
class AcceptanceCase:
    scope: Literal["job", "template", "other"]
    covers: Literal["s1", "t1"]
    provider: Literal["local", "azure-vm"]
    parts: Annotated[tuple[Part, ...], MaxLen(2)]
    expired: bool
    part: Part
    job_provider: Literal["local", "azure-vm", "local-sandbox"]
    job_subject: Literal["s1", "s2", "t1"]
    job_template: Literal["t1", "t2", "s1"] | None


@dataclass(frozen=True)
class AtLeastOne:
    parts: Annotated[tuple[Part, ...], MinLen(1), MaxLen(2)]


@dataclass(frozen=True)
class Unbounded:
    parts: tuple[Part, ...]


@dataclass(frozen=True)
class FreeText:
    names: Annotated[tuple[str, ...], MaxLen(2)]


def excused(c: AcceptanceCase) -> bool:
    if c.expired or c.provider != c.job_provider or c.part not in c.parts:
        return False
    if c.scope == "job":
        return c.covers == c.job_subject
    if c.scope == "template":
        return c.job_template is not None and c.covers == c.job_template
    return False


def counted_once(c: AcceptanceCase) -> bool:
    if c.expired or c.provider != c.job_provider or list(c.parts).count(c.part) != 1:
        return False
    if c.scope == "job":
        return c.covers == c.job_subject
    if c.scope == "template":
        return c.job_template is not None and c.covers == c.job_template
    return False


def test_every_member_is_listed():
    language = adapt(AcceptanceCase)
    members = language.members(100_000)
    assert members is not None and len(members) == 12_096
    assert all(language.contains(m) for m in members)
    shown = {(m.scope, m.covers, m.provider, tuple(m.parts), m.expired, m.part,
              m.job_provider, m.job_subject, m.job_template) for m in members}
    assert len(shown) == 12_096


def test_the_list_field_takes_every_sequence_up_to_its_largest_length():
    members = adapt(AcceptanceCase).members(100_000)
    seen = {tuple(m.parts) for m in members}
    assert seen == {(), ("network",), ("files",), ("network", "network"),
                    ("network", "files"), ("files", "network"), ("files", "files")}


def test_the_shortest_length_stated_is_kept():
    members = adapt(AtLeastOne).members(100)
    assert members is not None
    assert {tuple(m.parts) for m in members} == {
        ("network",), ("files",), ("network", "network"), ("network", "files"),
        ("files", "network"), ("files", "files")}


def test_the_members_hold_every_case_a_rare_bug_fails_at():
    members = adapt(AcceptanceCase).members(100_000)
    failing = [m for m in members if counted_once(m) != excused(m)]
    assert len(failing) == 56
    assert all(tuple(m.parts) == (m.part, m.part) for m in failing)


def test_a_list_with_no_largest_length_is_not_listed():
    assert adapt(Unbounded).members(100_000) is None


def test_a_list_of_free_text_is_not_listed():
    assert adapt(FreeText).members(100_000) is None


def test_a_record_past_the_limit_is_not_listed():
    assert adapt(AcceptanceCase).members(12_095) is None
