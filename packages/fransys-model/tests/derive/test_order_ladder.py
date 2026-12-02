"""`ladder_key` (ORDER-LADDER OL1): total, free of Id values, and ordered by L0 designated, L1 natural designation, L2 text, L3 key."""

from typing import Any

import pytest
from plant import Plant
from query_builders import make_terminal

from fransys_model.derive.order import ladder_key, pin_rungs
from fransys_model.kernel import Id, Model
from fransys_model.vocab.tables import conductors, functions, items, nets, ports


def _model() -> tuple[Model, dict[str, Any]]:
    """Items -K1, -K2, -K10 and an undesignated `m`; strip -X1 with terminals 2 and 10; -K1's coil A1 and contact 13; four nets, one unnamed."""
    plant = Plant()
    found: dict[str, Any] = {}
    for name in ("k10", "k2", "k1", "m"):
        found[name] = plant.item(name, designation=None if name == "m" else name.upper())
    plant.item("x1", designation="X1")
    found["t10"] = make_terminal(plant, "x1", "t10", group="", index=10)
    found["t2"] = make_terminal(plant, "x1", "t2", group="", index=2)
    coil, contact = plant.function(found["k1"], "coil"), plant.function(found["k1"], "contact")
    found["a1"], found["p13"] = plant.port(coil, "A1"), plant.port(contact, "13")
    found["coil"], found["contact"] = coil, contact
    found["n24"] = plant.net("n24", (found["a1"],), name="24V")
    found["n5"] = plant.net("n5", (found["p13"],), name="5V")
    found["nz"] = plant.net("nz", (found["a1"],), name="Zed")
    found["nu"] = plant.net("Net-(-K2-A1)", (found["p13"],))
    found["wire"] = plant.wire(found["a1"], found["p13"], key="w1")
    return plant.model(), found


def _flat(key: object) -> list[object]:
    return [leaf for part in key for leaf in (_flat(part) if isinstance(part, tuple) else [part])] if isinstance(key, tuple) else [key]


def test_items_run_designated_first_by_natural_designation_then_undesignated() -> None:
    """Catches L0 dropped (the undesignated `m` first) and L1 a plain string (`-K10` before `-K2`)."""
    model, f = _model()
    ranked = sorted((f[k] for k in ("m", "k10", "k2", "k1")), key=lambda i: ladder_key(model, i))
    assert ranked == [f["k1"], f["k2"], f["k10"], f["m"]]


def test_terminals_run_by_strip_then_natural_group_and_index() -> None:
    model, f = _model()
    assert sorted((f["t10"].item, f["t2"].item), key=lambda i: ladder_key(model, i)) == [f["t2"].item, f["t10"].item]


def test_a_device_pins_and_functions_run_by_marking_natural_with_no_contact_rank() -> None:
    """R4309: the function with the digit marking `13` runs by marking text, not after the rest as a contact."""
    model, f = _model()
    assert sorted((f["a1"], f["p13"]), key=lambda p: ladder_key(model, p)) == [f["p13"], f["a1"]]
    assert sorted((f["coil"], f["contact"]), key=lambda fn: ladder_key(model, fn)) == [f["contact"], f["coil"]]


def test_nets_run_by_printed_name_named_and_unnamed_interleaved() -> None:
    """Catches unnamed nets sorted last: the unnamed `Net-(-K2-A1)` runs between `24V` and `Zed`, not after `Zed`."""
    model, f = _model()
    ranked = sorted((f["nz"], f["nu"], f["n24"], f["n5"]), key=lambda n: ladder_key(model, n))
    assert ranked == [f["n5"], f["n24"], f["nu"], f["nz"]]


def test_pin_rungs_order_markings_naturally_then_by_authoring_key() -> None:
    marked = sorted(["A1", "10", "2", "1"], key=lambda m: pin_rungs(m, (m,)))
    assert marked == ["1", "2", "10", "A1"]


def test_every_record_has_a_key_and_no_key_holds_an_id_value() -> None:
    """Catches a rung that reads `subject.value`: no flattened key part may equal any record's Id text."""
    model, _ = _model()
    subjects: list[Id[Any]] = [*items(model), *ports(model), *functions(model), *nets(model), *conductors(model)]
    ids = {s.value for s in subjects}
    for subject in subjects:
        leaves = _flat(ladder_key(model, subject))
        assert not [leaf for leaf in leaves if isinstance(leaf, Id) or (isinstance(leaf, str) and leaf in ids)], subject


def test_an_undesignated_item_is_ranked_not_refused() -> None:
    """The ladder is total: `item_designation` would raise for `m`, the ladder gives it L0 = 1."""
    model, f = _model()
    assert ladder_key(model, f["m"])[0] == 1
    assert ladder_key(model, f["k1"])[0] == 0


def test_a_subject_of_another_kind_is_refused() -> None:
    model, _ = _model()
    with pytest.raises(Exception, match="ladder_key"):
        ladder_key(model, Id(kind="unit", value="u"))
