"""`mate_partners`: the one home of the functions across a mate."""

from importlib import import_module
from types import SimpleNamespace
from typing import Any

import pytest
from connector_builders import make_connector
from plant import Plant

from fransys_model.derive import mate_carried_by_copy
from fransys_model.derive.mate_rows import mate_partners

function_scopes = import_module("fransys_model.derive.function_scopes")


def test_each_end_of_a_mate_lists_the_other_a_second_mate_adds_one_by_designation() -> None:
    """Both ends are keys; a connector with two mates lists both, in designation order."""
    plant = Plant()
    for name in ("a", "b", "c"):
        plant.item(name, designation=name.upper())
    fa, _ = make_connector(plant, ("a", "J1"), ("1",))
    fb, _ = make_connector(plant, ("b", "J1"), ("1",))
    fc, _ = make_connector(plant, ("c", "J1"), ("1",))
    plant.mate(fa, fb)
    plant.mate(fa, fc, key="mate-2")
    partners = mate_partners(plant.model())
    assert partners[fa] == (fb, fc)
    assert partners[fb] == (fa,)
    assert partners[fc] == (fa,)


@pytest.mark.parametrize(
    ("own_b", "doc_b", "expected"),
    [(("U2", None), "D1", True), (("U2", None), "D2", False), (("U1", None), "D1", False)],
    ids=["same-document-own-sets-differ", "cross-document", "one-own-set"],
)
def test_mate_carried_by_copy_truth_table(monkeypatch, own_b, doc_b, expected) -> None:
    """True only when the halves' own sets differ and `printing_document` is equal for both."""
    owns = {"a": ("U1", None), "b": own_b}
    docs = {("U1", None): "D1", own_b: doc_b}
    monkeypatch.setattr(function_scopes, "_own", lambda _model, function: owns[function])
    monkeypatch.setattr(function_scopes, "printing_document", lambda _model, unit, location: docs[unit, location])
    model: Any = None  # the stubs above never read it
    mate: Any = SimpleNamespace(a="a", b="b")
    assert mate_carried_by_copy(model, mate) is expected
