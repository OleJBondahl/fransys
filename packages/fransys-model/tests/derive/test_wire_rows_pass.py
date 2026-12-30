"""`resolve_wire_rows` (model-0260): a hinted wire takes its row from what its nets carry."""

import dataclasses
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from plant import Plant
from rating_plant import AC_400, supply
from test_plc_allocation_units_model import Site, _site
from test_rail_states import _NC, _NO, _Relay
from test_rail_states import _load as _rated_load
from test_rail_states import _plant as _ac_plant

from fransys_model.derive import resolve_wire_rows
from fransys_model.elecdef import Current
from fransys_model.kernel import Severity, evolve, make_id
from fransys_model.layout import WiringForm, layout_of
from fransys_model.vocab import NetClass, Rail, RowSpec, WireFacet, WireRowHint, WiringRow
from fransys_model.vocab.tables import facets_of

if TYPE_CHECKING:
    from test_rail_states import _Pole

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab.core import Terminal, Unit

_TABLE = {
    "DC_SUPPLY": RowSpec(colour="RD", cross_section_mm2=None),
    "DC_GROUND": RowSpec(colour="BU", cross_section_mm2=Decimal("1.5")),
    "DC_SIGNAL": RowSpec(colour="WH", cross_section_mm2=None),
    "AC_L1": RowSpec(colour="BK", cross_section_mm2=None),
    "AC_L2": RowSpec(colour="BN", cross_section_mm2=None),
    "OTHER": RowSpec(colour="WH", cross_section_mm2=None),
}
_BY_NAME = {row.value: RowSpec(colour=row.value, cross_section_mm2=None) for row in WiringRow}  # the colour names the row
_DC = {"24V": Rail(max_v=Decimal(24), phase=None), "0V": Rail(max_v=Decimal(0), phase=None)}


def _hinted(  # noqa: PLR0913 -- the plant, two ports, key, size, table and power: one keyword per thing a case varies
    plant: Plant,
    a: Id[Terminal],
    b: Id[Terminal],
    key: str,
    size: str | None = "0.75",
    *,
    table: dict[str, RowSpec] = _TABLE,
    power: bool = False,
) -> None:
    """A wire `a`-`b` with a hint over `table` and the size `size` for every wire."""
    conductor = plant.wire(a, b, key=key)
    plant.add(
        WireRowHint(
            id=make_id(WireRowHint, (key, "hint")),
            key=(key, "hint"),
            subject=conductor,
            rows=frozendict(table),
            cross_section_mm2=None if size is None else Decimal(size),
            label="W9",
            power=power,
        )
    )


def _dc_rail(plant: Plant, unit: Id[Unit] | None = None, *, key: str = "psu") -> Id[Terminal]:
    """A DC supply with a rail net on one port of its source item; returns that port."""
    item = plant.item(f"{key}-item", unit=unit)
    port = plant.port(plant.function(item, "out"), "plus")
    supply(plant, key, _DC, current=Current.DC, unit=unit, pins=[port])
    plant.net(f"{key}-24V", (port,), potential="24V")
    return port


def _load(plant: Plant, key: str, unit: Id[Unit] | None = None) -> Id[Terminal]:
    return plant.port(plant.function(plant.item(key, unit=unit), "f"), "1")


def _facet(model: Model) -> WireFacet:
    (found,) = facets_of(model, WireFacet).values()
    return found


def test_a_wire_on_a_dc_rail_takes_the_supply_row_and_the_hints_size_and_label() -> None:
    """Fails if the rail's row, the hint's size or its label do not reach the facet."""
    plant = Plant()
    _hinted(plant, _dc_rail(plant), _load(plant, "lamp"), "w")
    model, findings = resolve_wire_rows(plant.model())
    facet = _facet(model)
    assert (facet.colour, facet.cross_section_mm2, facet.label, findings) == (
        "RD",
        Decimal("0.75"),
        "W9",
        (),
    )
    assert model.origins[facet.id] == model.origins[next(iter(facets_of(model, WireRowHint)))]


def test_a_row_size_is_used_when_the_hint_gives_none() -> None:
    """Fails if the table's size is ignored when no size is given for every wire."""
    plant = Plant()
    _dc_rail(plant)
    ground = plant.port(plant.function(plant.item("psu-minus"), "out"), "minus")
    plant.net("zero", (ground,), potential="0V")
    _hinted(plant, ground, _load(plant, "lamp"), "w", size=None)
    model, findings = resolve_wire_rows(plant.model())
    assert (_facet(model).cross_section_mm2, findings) == (Decimal("1.5"), ())


@pytest.mark.rule("WIRE-ROW-PASSIVE")
def test_a_pin_that_states_a_source_row_gives_its_wire_that_row() -> None:
    """Fails if `Terminal.source_row` is not read for a net with no rail."""
    plant = Plant()
    out = plant.port(plant.function(plant.item("drive"), "out"), "U")
    plant.records[:] = [dataclasses.replace(r, source_row=WiringRow.AC_L2) if r.id == out else r for r in plant.records]
    _hinted(plant, out, _load(plant, "motor"), "w")
    model, findings = resolve_wire_rows(plant.model())
    assert (_facet(model).colour, findings) == ("BN", ())


@pytest.mark.rule("WIRE-ROW-PASSIVE")
def test_a_plc_channel_net_takes_the_signal_row_and_a_rail_at_rest_comes_first() -> None:
    """Fails if a DC channel loses its signal row, or is read before the rail at rest (WM1 steps 4, 5)."""
    for fed in (False, True):
        plant = Plant()
        (channel,) = _site(plant, Site("rack", "mod", "A1", 1))
        pin = plant.port(channel, "1")
        if fed:
            plant.wire(_dc_rail(plant), pin, key="feed")  # a plain wire: 24 V is on the channel's net at rest
        _hinted(plant, _load(plant, "sensor"), pin, "w", table=_BY_NAME)
        model, findings = resolve_wire_rows(plant.model())
        (hinted,) = (f for f in facets_of(model, WireFacet).values() if f.key[0] == "w")
        assert (hinted.colour, findings) == ("DC_SUPPLY" if fed else "DC_SIGNAL", ()), fed


@pytest.mark.rule("WIRE-ROW-PASSIVE")
def test_a_net_with_no_rail_and_no_stated_row_is_other() -> None:
    """Fails if the residue is an error or any row but OTHER (WM1 step 7)."""
    plant = Plant()
    a, b = _load(plant, "a"), _load(plant, "b")
    plant.net("sig", (a, b), name="SIG1")
    _hinted(plant, a, b, "w", table=_BY_NAME)
    model, findings = resolve_wire_rows(plant.model())
    assert (_facet(model).colour, findings) == ("OTHER", ())


@pytest.mark.rule("WIRE-ROW-PASSIVE")
def test_a_wire_on_an_earth_net_is_pe_even_when_a_rail_reaches_it() -> None:
    """Fails if PE is read after the rails (WM1 step 2), or the net class is not read."""
    plant = Plant()
    rail = _dc_rail(plant)
    load = _load(plant, "lamp")
    plant.net("earth", (load,), net_class=NetClass.PE)
    plant.wire(rail, load, key="tie")
    _hinted(plant, rail, load, "w", table=_BY_NAME)
    model, findings = resolve_wire_rows(plant.model())
    assert [f.colour for f in facets_of(model, WireFacet).values() if f.key[0] == "w"] == ["PE"]
    assert findings == ()


def _contact_plant(pole: _Pole) -> tuple[Plant, Id[Terminal], Id[Terminal]]:
    """Rail `A` (AC L1) on the contact's input; returns the plant, the contact's output and a load port."""
    plant = _ac_plant()
    relay = _Relay(plant, "k1", (pole,))
    load = _rated_load(plant)
    plant.net("A", (relay.pins[f"{pole[0]}.{pole[2][0][0]}"],), potential="A")
    return plant, relay.pins[f"{pole[0]}.{pole[2][1][0]}"], load.p0


@pytest.mark.rule("WIRE-ROW-PASSIVE")
def test_a_no_contact_hides_the_rail_at_rest_and_a_power_path_keeps_it() -> None:
    """Fails if rest_rails and port_rails swap (steps 3, 4) or the control row is lost (step 6)."""
    for power, row in ((False, "AC_CONTROL"), (True, "AC_L1")):
        plant, out, load = _contact_plant(_NO)
        _hinted(plant, out, load, "w", table=_BY_NAME, power=power)
        model, findings = resolve_wire_rows(plant.model())
        assert ([f.colour for f in facets_of(model, WireFacet).values()], findings) == ([row], ()), power


@pytest.mark.rule("WIRE-ROW-PASSIVE")
def test_an_nc_contact_keeps_the_rail_at_rest_for_a_wire_that_is_no_power_path() -> None:
    """Fails if a rail behind an NC contact is read as control: the contact is closed at rest."""
    plant, out, load = _contact_plant(_NC)
    _hinted(plant, out, load, "w", table=_BY_NAME)
    model, _ = resolve_wire_rows(plant.model())
    assert [f.colour for f in facets_of(model, WireFacet).values()] == ["AC_L1"]


@pytest.mark.rule("WIRE-ROW-PASSIVE")
def test_the_owner_example_of_a_dc_control_circuit() -> None:
    """Fails if a wire of the rail, of the contact's far side or of 0 V takes another row (spec 4)."""
    plant = Plant()
    plus = _dc_rail(plant)
    minus = plant.port(plant.function(plant.item("psu-minus"), "out"), "minus")
    plant.net("zero", (minus,), potential="0V")
    relay = _Relay(plant, "k1", (_NO, _NC))
    coil, lamp = _load(plant, "coil"), _load(plant, "lamp")
    coil_b = plant.port(plant.function(plant.item("coil-item"), "g"), "2")  # the coil's other pin
    plant.net("tap", (relay.pins["no.13"], relay.pins["nc.21"]), potential="24V")
    for a, b, key in (
        (plus, relay.pins["no.13"], "w1"),
        (relay.pins["no.14"], coil, "w2"),
        (relay.pins["nc.22"], lamp, "w3"),
        (minus, coil_b, "w4"),
    ):
        _hinted(plant, a, b, key, table=_BY_NAME)
    model, findings = resolve_wire_rows(plant.model())
    colours = {f.key[0]: f.colour for f in facets_of(model, WireFacet).values() if f.key[0].startswith("w")}
    assert colours == {"w1": "DC_SUPPLY", "w2": "DC_CONTROL", "w3": "DC_SUPPLY", "w4": "DC_GROUND"}
    assert findings == ()


def test_a_control_row_with_no_size_anywhere_takes_half_a_square_millimetre() -> None:
    """Fails if a control wire with no stated size is refused or sized otherwise (WM1, R4591)."""
    plant = Plant()
    _hinted(plant, _dc_rail(plant), _load(plant, "lamp"), "w", size=None)
    model, findings = resolve_wire_rows(plant.model())
    assert findings == ()
    assert {f.cross_section_mm2 for f in facets_of(model, WireFacet).values()} == {Decimal("0.5")}


@pytest.mark.rule("WIRE-ROW-PASSIVE")
def test_a_power_path_row_with_no_size_is_refused_with_the_fix_wire() -> None:
    """Fails if a power path gets a default size or the refusal drops the wire or its fix (WM3b)."""
    plant, out, load = _contact_plant(_NO)
    _hinted(plant, out, load, "w", size=None, table=_BY_NAME, power=True)
    model, findings = resolve_wire_rows(plant.model())
    (finding,) = findings
    assert (finding.code, finding.severity) == ("WIRE_ROW_UNRESOLVED", Severity.ERROR)
    assert "power path" in finding.message
    assert "wire=" in finding.message
    assert not facets_of(model, WireFacet)


def test_a_wire_whose_ends_carry_two_rows_is_an_error() -> None:
    """Fails if a net holding two rails of different rows picks one silently."""
    plant = Plant()
    ac = plant.port(plant.function(plant.item("ac"), "out"), "L1")
    dc = _dc_rail(plant)
    supply(plant, "mains", AC_400, pins=[ac])
    plant.net("mains-L1", (ac,), potential="L1")
    plant.wire(ac, dc, key="tie")
    _hinted(plant, dc, _load(plant, "x"), "w")
    _, findings = resolve_wire_rows(plant.model())
    assert [f.code for f in findings] == ["WIRE_ROW_UNRESOLVED"]


def test_a_container_rail_does_not_reach_a_nested_units_wire() -> None:
    """Fails if a rail crosses a unit boundary from its container into the nested unit."""
    plant = Plant()
    outer = plant.unit("outer")
    inner = plant.unit("inner", parent=outer)
    rail = _dc_rail(plant, outer)
    load = _load(plant, "lamp", inner)
    plant.wire(rail, load, key="boundary")  # the container's rail is on the nested unit's net
    _hinted(plant, load, _load(plant, "lamp2", inner), "w", table=_BY_NAME)
    model, findings = resolve_wire_rows(plant.model())
    assert ([f.colour for f in facets_of(model, WireFacet).values() if f.key[0] == "w"], findings) == (["OTHER"], ())


def test_a_nested_units_rail_reaches_a_wire_in_its_container_and_in_the_unit_itself() -> None:
    """Fails if units below, or the unit's own rails, stop counting."""
    for wire_in_inner in (False, True):
        plant = Plant()
        outer = plant.unit("outer")
        inner = plant.unit("inner", parent=outer)
        rail = _dc_rail(plant, inner)
        _hinted(plant, rail, _load(plant, "lamp", inner if wire_in_inner else outer), "w")
        model, findings = resolve_wire_rows(plant.model())
        assert (_facet(model).colour, findings) == ("RD", ()), wire_in_inner


def test_a_second_run_changes_nothing() -> None:
    """Fails if the pass writes a facet twice or reports an already resolved wire."""
    plant = Plant()
    _hinted(plant, _dc_rail(plant), _load(plant, "lamp"), "w")
    once, _ = resolve_wire_rows(plant.model())
    twice, findings = resolve_wire_rows(once)
    assert twice is once
    assert findings == ()


def _inner_wire_rows(*, inside_container: bool) -> tuple[str, tuple[object, ...]]:
    """A nested unit's own wire row, built alone or in a container with an AC rail on its net."""
    plant = Plant()
    outer = plant.unit("outer") if inside_container else None
    inner = plant.unit("inner", parent=outer)
    rail = _dc_rail(plant, inner)
    load = _load(plant, "lamp", inner)
    if inside_container:
        mains = plant.port(plant.function(plant.item("ac", unit=outer), "out"), "L1")
        supply(plant, "mains", AC_400, unit=outer, pins=[mains])
        plant.net("mains-L1", (mains,), potential="L1")
        plant.wire(mains, load, key="boundary")  # the container's AC rail is on the unit's net
    _hinted(plant, rail, load, "w")
    model, findings = resolve_wire_rows(plant.model())
    return _facet(model).colour, findings


def test_a_nested_units_wire_rows_built_alone_equal_its_rows_in_a_container() -> None:
    """Fails if a rail crosses a unit boundary: the container's AC rail changes the unit's row."""
    assert _inner_wire_rows(inside_container=True) == _inner_wire_rows(inside_container=False)


def test_an_unsized_control_wire_takes_the_size_of_the_wiring_record() -> None:
    """Fails if the control size is not read from the model's `[wiring]` record."""
    plant = Plant()
    _hinted(plant, _dc_rail(plant), _load(plant, "lamp"), "w", size=None)
    built = plant.model()
    (wiring,) = layout_of(built, WiringForm).values()
    model = evolve(built, remove=[wiring.id], put=[dataclasses.replace(wiring, control_size_mm2=Decimal("0.75"))], origin=built.origins[wiring.id])
    result, findings = resolve_wire_rows(model)
    assert (_facet(result).cross_section_mm2, findings) == (Decimal("0.75"), ())
