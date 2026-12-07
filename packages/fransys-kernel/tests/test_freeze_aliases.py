"""Tests: aliases in `freeze()`, rewritten so a `Model` holds current ids (decision 0014)."""

import pytest
from freeze_probes import (
    Derived,
    Holder,
    Holds,
    Pair,
    Refuser,
    draft_of,
    errors_of,
    make_holder,
    make_owner,
    owner_id,
)

from fransys_kernel import Id, Origin, RefError, SchemaError, ValueTypeError, freeze


def test_a_record_that_mentions_no_retired_id_is_kept_as_the_same_object(origin: Origin) -> None:
    """Rewriting rebuilds only what changed."""
    untouched, touched = make_holder("2"), make_holder("3", owner=owner_id("8"))
    draft = draft_of(origin, untouched, touched, make_owner("1"))
    draft.alias(owner_id("8"), owner_id("1"))
    model = freeze(draft)
    assert model.tables["freeze_holder_probe"][untouched.id] is untouched
    assert model.tables["freeze_holder_probe"][touched.id] is not touched


@pytest.mark.parametrize(
    ("aliases", "why"),
    [
        ([("8", "1"), ("1", "8")], "form a cycle"),
        ([("8", "9")], "names no record"),
        ([("2", "1")], "still have a record"),
    ],
    ids=["cycle", "missing-target", "old-still-exists"],
)
def test_an_alias_that_cannot_be_followed_is_a_ref_error_on_the_old_id(aliases: list[tuple[str, str]], why: str, origin: Origin) -> None:
    """Every alias problem is a `RefError` whose holder is the retired id."""
    draft = draft_of(origin, make_owner("1"), make_owner("2"))
    for old, new in aliases:
        draft.alias(owner_id(old), owner_id(new))
    errors = errors_of(draft)
    assert all(isinstance(error, RefError) and error.field == "<alias>" for error in errors)
    assert any(why in str(error) for error in errors)
    assert {error.record_id for error in errors} <= {owner_id(old) for old, _ in aliases}


def test_aliased_ids_are_rewritten_through_tuples_maps_nested_values_and_derived_records(origin: Origin) -> None:
    """Every container a retired id can sit in is rewritten; what holds none is the same object."""
    kept_map, kept_many = frozendict({"k": owner_id("1")}), (owner_id("1"),)
    holder = make_holder("2", owner=owner_id("8"), many=kept_many, anything=kept_map)
    nested = make_holder("3", nested=Holds(owner=owner_id("8")), many=(owner_id("8"), owner_id("1")), anything=frozendict({"k": owner_id("8")}))
    derived = Derived(id=Id(kind="freeze_derived_probe", value="5" * 32), key=("5",), owner=owner_id("8"), ext=frozendict({"e": owner_id("8")}))
    draft = draft_of(origin, make_owner("1"), holder, nested, derived)
    draft.alias(owner_id("8"), owner_id("1"))
    tables = freeze(draft).tables
    first, second = tables["freeze_holder_probe"][holder.id], tables["freeze_holder_probe"][nested.id]
    third = tables["freeze_derived_probe"][derived.id]
    assert isinstance(first, Holder)
    assert isinstance(second, Holder)
    assert isinstance(third, Derived)
    assert first.owner == owner_id("1")
    assert first.many is kept_many
    assert first.anything is kept_map
    assert second.nested.owner == owner_id("1")
    assert second.many == (owner_id("1"), owner_id("1"))
    assert second.anything == frozendict({"k": owner_id("1")})
    assert (third.owner, third.twin, third.ext) == (owner_id("1"), owner_id("1"), frozendict({"e": owner_id("1")}))


def test_a_record_refused_after_rewriting_is_reported_as_an_alias_problem(origin: Origin) -> None:
    """A `SchemaError` is re-stated with its kind and record; any other `ModelError` is kept as raised."""
    pair = Pair(id=Id(kind="freeze_pair_probe", value="6" * 32), key=("6",), first=owner_id("8"), second=owner_id("1"))
    refuser = Refuser(id=Id(kind="freeze_refuser_probe", value="7" * 32), key=("7",), first=owner_id("8"), second=owner_id("1"))
    draft = draft_of(origin, make_owner("1"), pair, refuser)
    draft.alias(owner_id("8"), owner_id("1"))
    pair_error, refuser_error = errors_of(draft)[:2]  # the kept originals then dangle: later stages report them
    assert type(pair_error) is SchemaError
    assert str(pair_error) == "a pair needs two different owners"
    assert (pair_error.kind, pair_error.record_id) == ("freeze_pair_probe", pair.id)
    assert type(refuser_error) is ValueTypeError
    assert str(refuser_error) == "a refuser needs two different owners"
    assert refuser_error.path == ("first",)


def test_an_alias_problem_orders_by_stage_holder_and_path(origin: Origin) -> None:
    """A rewrite problem and an alias problem of the same holder sort by their message."""
    pair = Pair(id=Id(kind="freeze_pair_probe", value="6" * 32), key=("6",), first=owner_id("8"), second=owner_id("1"))
    other = Pair(id=Id(kind="freeze_pair_probe", value="9" * 32), key=("9",), first=owner_id("8"), second=owner_id("1"))
    draft = draft_of(origin, make_owner("1"), pair, other)
    draft.alias(owner_id("8"), owner_id("1"))
    draft.alias(pair.id, other.id)
    errors = errors_of(draft)[:3]  # the kept originals then dangle: later stages report them
    assert [str(error) for error in errors] == [
        "a pair needs two different owners",
        "a retired id must not still have a record of its own",
        "a pair needs two different owners",
    ]
    assert [error.record_id for error in errors] == [pair.id, pair.id, other.id]
