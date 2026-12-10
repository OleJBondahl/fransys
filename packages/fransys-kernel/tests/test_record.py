"""Acceptance tests for `kernel.record`."""

import dataclasses
import re
import types
from typing import Any, cast

import pytest
from freeze_probes import Facet, Single

from fransys_kernel import AuthoringKey, Id, SchemaError, UnionFind, Value, field_specs, record, value


def test_field_specs_lists_reference_fields_with_target_kind() -> None:
    """`Id[K]`, `Id[K] | None` and `tuple[Id[K], ...]` are recognised as references.

    A plain field has `ref_kind is None`.
    """

    @record(kind="referenced_probe")
    class Referenced:
        id: Id[Referenced]
        key: AuthoringKey
        ext: frozendict[str, Value] = frozendict()

    @value
    class Refs:
        plain: str
        single: Id[Referenced]
        optional: Id[Referenced] | None
        many: tuple[Id[Referenced], ...]

    specs = {spec.name: spec for spec in field_specs(Refs)}
    assert specs["plain"].ref_kind is None
    assert specs["single"].ref_kind == "referenced_probe"
    assert specs["optional"].ref_kind == "referenced_probe"
    assert specs["many"].ref_kind == "referenced_probe"


_BAD_ID, _BAD_KEY, _BAD_EXT = cast("Any", Id)["Bad"], AuthoringKey, frozendict[str, Value]
_NEEDS = "a @record needs `id`, `key` and `ext`"
_SCHEMA_REFUSALS = [
    ("rec_missing_id", {"key": _BAD_KEY, "ext": _BAD_EXT}, {}, "id", _NEEDS),
    ("rec_missing_key", {"id": _BAD_ID, "ext": _BAD_EXT}, {}, "key", _NEEDS),
    ("rec_missing_ext", {"id": _BAD_ID, "key": _BAD_KEY}, {}, "ext", _NEEDS),
    ("rec_id_int", {"id": int, "key": _BAD_KEY, "ext": _BAD_EXT}, {}, "id", "must be annotated Id[Bad]"),
    ("rec_id_other", {"id": Id[Facet], "key": _BAD_KEY, "ext": _BAD_EXT}, {}, "id", "must be annotated Id[Bad]"),
    ("rec_key_str", {"id": _BAD_ID, "key": str, "ext": _BAD_EXT}, {}, "key", "must be annotated AuthoringKey, imported at runtime"),
    (
        "rec_ext_args",
        {"id": _BAD_ID, "key": _BAD_KEY, "ext": frozendict[str, int]},
        {},
        "ext",
        "must be annotated frozendict[str, Value], imported at runtime",
    ),
    ("rec_ext_default", {"id": _BAD_ID, "key": _BAD_KEY, "ext": _BAD_EXT}, {"no_default": True}, "ext", "needs a default, frozendict()"),
    (
        "rec_unique_nosubject",
        {"id": _BAD_ID, "key": _BAD_KEY, "ext": _BAD_EXT},
        {"unique": True},
        "<unique>",
        "unique=True needs a `subject` field to group by",
    ),
    (
        "rec_subject_plain",
        {"id": _BAD_ID, "key": _BAD_KEY, "name": str, "ext": _BAD_EXT},
        {"subject": "name"},
        "name",
        "`subject` must name a plain Id[K] field",
    ),
]


@pytest.mark.parametrize(("kind", "annotations", "options", "field", "why"), _SCHEMA_REFUSALS, ids=[row[0] for row in _SCHEMA_REFUSALS])
def test_record_refuses_a_malformed_schema_with_its_field_and_fix(
    kind: str, annotations: dict[str, Any], options: dict[str, Any], field: str, why: str
) -> None:
    """Each refusal names the class, the field and the fix, and carries the declared kind."""
    options = dict(options)
    no_default = options.pop("no_default", False)
    namespace = {} if no_default or "ext" not in annotations else {"ext": frozendict()}
    cls = types.new_class("Bad", (), exec_body=lambda ns: ns.update(namespace, __annotations__=annotations))
    with pytest.raises(SchemaError, match=f"^{re.escape(f'Bad.{field}: {why}')}$") as raised:
        record(kind=kind, **options)(cls)
    assert raised.value.kind == kind
    assert raised.value.record_id is None


def test_record_keeps_its_declared_cardinality_and_is_frozen_slotted_keyword_only() -> None:
    """The decorator stores `kind`, `subject`, `unique`, `singleton` and builds the strict dataclass."""
    facet, single = vars(Facet), vars(Single)
    assert (facet["__kind__"], facet["__subject__"], facet["__unique__"], facet["__singleton__"]) == (
        "freeze_unique_probe",
        "subject",
        True,
        False,
    )
    assert (single["__subject__"], single["__unique__"], single["__singleton__"]) == (None, False, True)
    assert Facet.__dataclass_params__.frozen
    assert "__slots__" in vars(Facet)
    assert all(field.kw_only for field in dataclasses.fields(Facet))


@pytest.mark.parametrize(
    ("unions", "members", "root"),
    [
        ([(3, 1), (2, 3)], (1, 2, 3), 1),
        ([(2, 3), (3, 1)], (1, 2, 3), 1),
        ([(9, 7), (7, 8), (8, 4)], (4, 7, 8, 9), 4),
        ([(5, 6), (6, 5)], (5, 6), 5),
    ],
)
def test_union_find_root_is_the_smallest_member_whatever_the_union_order(unions: list[tuple[int, int]], members: tuple[int, ...], root: int) -> None:
    """After the unions, `find` of each member of a set is the set's smallest member."""
    uf: UnionFind[int] = UnionFind()
    for a, b in unions:
        uf.union(a, b)
    assert [uf.find(m) for m in members] == [root] * len(members)
