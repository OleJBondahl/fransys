"""Tests: `kernel.evolve`."""

import dataclasses
import importlib
import re
from collections import Counter
from typing import Any

import pytest
from freeze_probes import (
    draft_of,
    make_facet,
    make_holder,
    make_owner,
    owner_id,
)

from fransys_kernel import (
    Model,
    Origin,
    RefError,
    ValueTypeError,
    evolve,
    freeze,
)

_BASE = Origin(file="base.py", line=1, note="")
_CALL = Origin(file="pass.py", line=9, note="numbering")
evolve_module = importlib.import_module("fransys_kernel.evolve")


def _model(*records: Any) -> Model:
    return freeze(draft_of(_BASE, *records))


def _base() -> Model:
    """Owners 1, 2 and 3, a holder of owner 1, and a facet of owner 1."""
    return _model(make_owner("1"), make_owner("2"), make_owner("3"), make_holder("5"), make_facet("7", "1"))


def _aliased() -> Model:
    """Owners 1 and 2 and holder 5, with owner 8 retired in favour of owner 1."""
    draft = draft_of(_BASE, make_owner("1"), make_owner("2"), make_holder("5"))
    draft.alias(owner_id("8"), owner_id("1"))
    return freeze(draft)


def test_evolve_treats_a_retired_id_used_as_a_reference_as_any_dangling_id() -> None:
    """No rewriting: a put record that still says the old id points at nothing."""
    with pytest.raises(RefError, match="names no record") as excinfo:
        evolve(_aliased(), put=(make_holder("6", owner=owner_id("8")),), origin=_CALL)
    assert excinfo.value.target == owner_id("8")


def test_evolve_refuses_a_put_record_nested_too_deeply_to_check() -> None:
    """A `RecursionError` while checking becomes a `ValueTypeError` with an empty path."""
    nested: Any = 1
    for _ in range(5000):
        nested = frozendict({"k": nested})
    with pytest.raises(ValueTypeError, match=re.escape("a record is nested too deeply to check")) as excinfo:
        evolve(_base(), put=(make_owner("4", ext=frozendict({"deep": nested})),), origin=_CALL)
    assert excinfo.value.path == ()
    assert excinfo.value.record_id is None
    assert isinstance(excinfo.value.__cause__, RecursionError)


def test_a_removing_model_reads_each_class_fields_once_per_field_info(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checking the staying records for a dangling reference reads each class's fields once per `field_info`, not once per record or nested value."""
    model = _model(make_owner("1"), make_owner("2"), *(make_holder(str(n)) for n in range(5, 9)))
    seen: Counter[type] = Counter()
    real_fields = dataclasses.fields
    real_into = evolve_module._references_into

    def counting(cls: Any) -> Any:
        seen[cls if isinstance(cls, type) else type(cls)] += 1
        return real_fields(cls)

    def into(*args: Any) -> Any:
        with pytest.MonkeyPatch.context() as inner:
            inner.setattr(dataclasses, "fields", counting)
            return real_into(*args)

    monkeypatch.setattr(evolve_module, "_references_into", into)
    with pytest.raises(RefError):
        evolve(model, remove=(owner_id("1"),), origin=_CALL)
    assert seen
    assert max(seen.values()) <= 2  # `field_info` reads a class's fields twice: once itself, once in `annotations_of`
