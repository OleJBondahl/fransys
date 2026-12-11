"""`ladder_key` (ORDER-LADDER OL1): total, free of Id values, and ordered by L0 designated, L1 natural designation, L2 text, L3 key."""

from dataclasses import replace
from itertools import permutations
from typing import Any

import pytest
from plant import Plant
from query_builders import make_terminal

from fransys_model.derive.order import (
    blocks_in_print_order,
    drawn_on_page,
    far_end_key,
    ladder_key,
    pin_rungs,
    plc_channel_key,
    plc_racks,
    throw_key,
)
from fransys_model.kernel import Id, Model, make_id
from fransys_model.layout import DrawingSet, Orientation, Page, PageRole, PowerSymbol
from fransys_model.vocab.enums import PartCategory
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


def test_far_end_keys_run_pins_with_top_places_by_the_lowest_one_then_by_core_key() -> None:
    expected = [((9, 3), 8), ((4,), 0), ((4,), 1), ((), 1), ((), 2)]
    for ends in permutations(expected):
        assert sorted(ends, key=lambda e: far_end_key(*e)) == expected


def test_throws_run_by_marking_natural() -> None:
    plant = Plant()
    contact = plant.function(plant.item("k1", designation="K1"), "contact")
    found = [plant.port(contact, name) for name in ("B10", "B1", "B2")]
    model = plant.model()
    assert sorted(found, key=lambda p: throw_key(model, p)) == [found[1], found[2], found[0]]


def test_blocks_print_absolute_then_by_unit_cables_by_key_then_wire_only_by_designation() -> None:
    plant = Plant()
    units = {key: plant.unit(key, tag=tag) for key, tag in (("ua", "U10"), ("ub", "U2"), ("n2", None), ("n1", None))}
    cabled = [(None, plant.item(key, designation=tag)) for key, tag in (("a", "W9"), ("b", "W1"))]
    wired = [(None, plant.item(key, designation=tag)) for key, tag in (("c", "X10"), ("d", "X2"))]
    boxed = [(units[unit], plant.item(key)) for key, unit in (("e", "ua"), ("f", "ub"), ("g", "n2"), ("h", "n1"))]
    model = plant.model()
    expected = (*cabled, wired[1], wired[0], boxed[3], boxed[2], boxed[1], boxed[0])
    assert blocks_in_print_order(model, expected[::-1], cabled={*cabled, *boxed}) == expected


def test_plc_channels_run_by_rack_own_channels_then_module_then_channel_and_loose_items_last() -> None:
    plant = Plant()
    module = plant.part("A", key="mod", category=PartCategory.PLC_MODULE)
    ten, two = plant.item("a", designation="C10"), plant.item("z", designation="C2")
    first = plant.item("m_z", designation="M9", parent=two, part=module)
    second = plant.item("m_a", designation="M1", parent=two, part=module)
    last = plant.item("m_b", designation="M0", parent=ten, part=module)
    x10, x2 = plant.item("b", designation="X10"), plant.item("y", designation="X2")
    positions = {first: 1, second: 2}
    plant.records = [replace(one, position=positions[one.id]) if one.id in positions else one for one in plant.records]
    channels = [(two, 3, "di_3"), (first, 1, "di_1"), (first, 1, "do_1"), (first, 2, "di_2"), (second, 1, "di_1")]
    channels += [(last, 1, "di_1"), (x2, 1, "di_1"), (x10, 1, "di_1")]
    made = [(item, number, plant.function(item, name)) for item, number, name in channels]
    model = plant.model()
    racks = plc_racks(model)

    def key(one: tuple[Id[Any], int, Id[Any]]) -> Any:
        return plc_channel_key(model, racks, one[0], one[1], functions(model)[one[2]])

    backwards = made[::-1]  # a constant key would keep this order
    assert sorted(backwards, key=key) == made


@pytest.mark.parametrize("swapped", [False, True])
def test_a_page_draws_top_down_left_to_right_then_by_port_designation(*, swapped: bool) -> None:
    """Two symbols on one spot, run both ways round so the arrival (id) order cannot give the answer."""
    plant = Plant()
    tags = ("K10", "K2") if swapped else ("K2", "K10")
    pins = [plant.port(plant.function(plant.item(k, designation=t), "coil"), "A1") for k, t in zip("ab", tags, strict=True)]
    pins += [plant.port(plant.function(plant.item(k, designation=None), "coil"), "A1") for k in "cde"]
    drawing_set = DrawingSet(id=make_id(DrawingSet, ("s",)), key=("s",), location=None, number=1, produced_by="t")
    page = Page(
        id=make_id(Page, ("p",)),
        key=("p",),
        drawing_set=drawing_set.id,
        number=1,
        role=PageRole.POWER,
        sheet_format=None,
        groups=(),
        produced_by="t",
    )
    places = [(10, 10), (10, 10), (10, 10), (20, 5), (5, 5)]  # (x, y); pins[2] is undesignated and goes first on its spot
    made = [
        PowerSymbol(
            id=make_id(PowerSymbol, (str(n),)),
            key=(str(n),),
            port=pin,
            page=page.id,
            symbol="ground",
            x=x,
            y=y,
            orientation=Orientation.R0,
            produced_by="t",
        )
        for n, (pin, (x, y)) in enumerate(zip(pins, places, strict=True))
    ]
    plant.add(drawing_set, page, *made)
    k2, k10 = (made[1], made[0]) if swapped else (made[0], made[1])
    assert drawn_on_page(plant.model(), PowerSymbol, page) == (made[4], made[3], made[2], k2, k10)
