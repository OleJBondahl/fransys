"""A unit that holds only nested units, no item of its own, releases and diffs (R7490)."""

from typing import NamedTuple

import fransys as fr

from fransys_model.derive import baseline
from fransys_model.derive.baseline_subjects import change_subjects


class _Io(NamedTuple):
    """An empty unit result."""


@fr.unit("demo-inner", revision=1, interface_version=1, date="2026-12-29", text="first", by="AB")
def _inner(d):
    d.device("M1", "DEMO-MOTOR-4KW")
    return _Io()


@fr.unit("demo-outer", revision=1, interface_version=1, date="2026-12-29", text="first", by="AB")
def _outer(d):
    d.add(_inner, "IN1")
    return _Io()


def _system(*tags):
    d = fr.design("demo_parts")
    d.project(title="T", number="P-1", customer="Demo Co", revision=1, author="XX")
    d.revision(1, date="2026-12-29", text="first", created="XX")
    for tag in tags:
        d.add(_outer, tag)
    names = ("demo-inner", "demo-outer") if len(tags) == 1 else ()  # a unit placed twice has no document by name
    return fr.build(d, *(fr.document(name, name, pages=(fr.PageKind.PARTS_LIST,)) for name in names))


def test_two_instances_of_a_unit_with_only_nested_units_get_their_tags_as_names(tmp_path):
    one = _system("U1")
    for unit in ("demo-inner", "demo-outer"):  # a release needs its nested units released, and one instance to name
        fr.release(one, tmp_path, unit=unit)
    result = _system("U1", "U2")
    fr.release(result, tmp_path)
    fr.diff(result, tmp_path)
    assert [row.instances for row in baseline.listing(result.model, None).units] == [("-U1", "-U2")]
    assert {subject for section, subject in change_subjects(result.model) if section == "units"} == {"demo-outer -U1", "demo-outer -U2"}
