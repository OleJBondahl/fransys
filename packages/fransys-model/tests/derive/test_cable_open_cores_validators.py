"""`CABLE_CORES_FEWER` counts open cores; `FUNCTION_HALF_CONNECTED` counts a spare pin wired."""

from decimal import Decimal
from typing import Any

from plant import Plant
from query_builders import make_part, make_pin

from fransys_model.checks.cables import (
    CABLE_CORES_FEWER,
    CORE_INDEX_PAST_PRODUCT,
    check_cables,
)
from fransys_model.checks.connectivity import FUNCTION_HALF_CONNECTED, check_connectivity
from fransys_model.checks.earth import PE_PORT_OFF_PE, check_earth
from fransys_model.derive.facts.cables import open_core_is_spare
from fransys_model.elecdef import LinkKind, PinRole
from fransys_model.kernel import Id, Severity, make_id
from fransys_model.vocab.core import Item, Port
from fransys_model.vocab.enums import FunctionKind, NetClass, PartCategory, PortBoundary
from fransys_model.vocab.facets.cable import (
    CableFacet,
    CableProductFacet,
    CoreFacet,
    CorePair,
    OpenCoreFacet,
)


def _plant(pairs: tuple[CorePair, ...] = ()) -> tuple[Plant, Id[Port]]:
    """A cable of three cores; core 1 is wired, so two are left. Also a pin for a parked spare."""
    plant = Plant()
    part = make_part(plant, "cab", "MPN-cab", category=PartCategory.CABLE)
    plant.add(
        CableProductFacet(
            id=make_id(CableProductFacet, ("cab", "product")),
            key=("cab", "product"),
            subject=part,
            core_colours=("BN", "BU", "GN"),
            cross_section_mm2=Decimal("0.5"),
            shielded=False,
            pairs=pairs,
        )
    )
    cable = plant.item("w1", designation="W1", part=part)
    plant.add(CableFacet(id=make_id(CableFacet, ("w1", "c")), key=("w1", "c"), subject=cable, length_mm=None))
    core = plant.core(make_pin(plant, "a", "A"), make_pin(plant, "b", "B"), key="c1", carrier=cable)
    plant.add(CoreFacet(id=make_id(CoreFacet, ("c1", "f")), key=("c1", "f"), subject=core, index=1))
    return plant, make_pin(plant, "park", "P")


def _open(plant: Plant, index: int, at: Id[Port] | None) -> None:
    cable = make_id(Item, ("w1",))
    key = ("w1", "open", str(index))
    plant.add(OpenCoreFacet(id=make_id(OpenCoreFacet, key), key=key, subject=cable, index=index, at=at))


def test_two_unwired_cores_warn_with_the_remedy() -> None:
    # MUTATION: the count ignores `OpenCoreFacet`
    plant, _ = _plant()
    (finding,) = check_cables(plant.model())
    assert finding.code == CABLE_CORES_FEWER
    assert "wire it, or mark it with W1.spare(...)" in finding.message


def test_open_cores_count_with_the_wired_ones() -> None:
    plant, park = _plant()
    _open(plant, 2, park)
    _open(plant, 3, None)
    assert check_cables(plant.model()) == ()


def test_one_core_too_many_stays_an_error() -> None:
    plant, _ = _plant()
    for index in (2, 3, 4):
        _open(plant, index, None)
    (finding,) = check_cables(plant.model())
    assert finding.severity.name == "ERROR"


def test_a_pin_a_spare_lands_on_is_connected() -> None:
    # MUTATION: `_half_connected` leaves `OpenCoreFacet.at` out of the wired set
    plant, _ = _plant()
    coil = plant.function(plant.item("k1"), "coil", kind=FunctionKind.COIL)
    a1, a2 = plant.port(coil, "A1"), plant.port(coil, "A2")
    plant.wire(a1, make_pin(plant, "peer", "P"), key="w")

    def open_ports() -> set[tuple[Id[Any], ...]]:
        found = check_connectivity(plant.model())
        return {f.subjects for f in found if f.code == FUNCTION_HALF_CONNECTED}

    assert open_ports() == {(a2,)}
    _open(plant, 2, a2)
    assert open_ports() == set()


def test_a_core_past_its_product_is_an_error_naming_the_remedy() -> None:
    # MUTATION: `_past_product` tests `index > len` with `>=`, or is not called by `check_cables`
    plant, _ = _plant()
    core = plant.core(
        make_pin(plant, "c", "C"),
        make_pin(plant, "d", "D"),
        key="c5",
        carrier=make_id(Item, ("w1",)),
    )
    plant.add(CoreFacet(id=make_id(CoreFacet, ("c5", "f")), key=("c5", "f"), subject=core, index=5))
    (finding,) = [f for f in check_cables(plant.model()) if f.code == CORE_INDEX_PAST_PRODUCT]
    assert finding.severity is Severity.ERROR
    assert "core 5, its product has 3 cores" in finding.message
    assert "use a core from 1 to 3 or a part with more cores" in finding.message


def test_a_core_inside_its_product_gives_no_index_finding() -> None:
    plant, _ = _plant()
    assert [f for f in check_cables(plant.model()) if f.code == CORE_INDEX_PAST_PRODUCT] == []


def _pe_port_plant(*, wired: bool) -> tuple[Plant, Id[Port]]:
    """A PE-role port; wired to a loose pin when asked, and no declared net lists either."""
    plant, _ = _plant()
    function = plant.function(plant.item("m1"), "motor")
    key = ("m1", "motor", "PE")
    port = Port(
        id=make_id(Port, key),
        key=key,
        function=function,
        template=None,
        name="PE",
        boundary=PortBoundary.GENERIC,
        pin_role=PinRole.PE,
    )
    plant.add(port)
    port = port.id
    if wired:
        plant.wire(port, make_pin(plant, "loose", "L"), key="loose")
    return plant, port


def test_a_pe_port_on_a_loose_wire_warns_and_a_core_there_is_a_spare() -> None:
    # MUTATION: `_port_findings` needs a declared net again / `_is_pe` counts the PE role
    plant, port = _pe_port_plant(wired=True)
    model = plant.model()
    (finding,) = check_earth(model)
    assert (finding.code, finding.subjects) == (PE_PORT_OFF_PE, (port,))
    assert open_core_is_spare(model, "GNYE", port)


def test_a_lone_pe_port_with_no_wire_stays_silent() -> None:
    plant, port = _pe_port_plant(wired=False)
    assert check_earth(plant.model()) == ()
    assert open_core_is_spare(plant.model(), "GNYE", port)


def _pe_terminal_run() -> Plant:
    """A PE run of -X1..-X4, each two ports joined by the part's own link; -X1 earthed and wired, -X4 wired off the earth net."""
    plant = Plant()
    part, template, first, second = plant.relay_part()
    plant.link(first, second, LinkKind.CONDUCTIVE)
    ports = {}
    for name in ("x1", "x2", "x3", "x4"):
        function = plant.function(plant.item(name, part=part.id), "fn", template=template.id)
        for source in (first, second):
            key = (name, "fn", source.name)
            port = Port(
                id=make_id(Port, key),
                key=key,
                function=function,
                template=source.id,
                name=source.name,
                boundary=PortBoundary.GENERIC,
                pin_role=PinRole.PE,
            )
            plant.add(port)
            ports[name, source.name] = port.id
    plant.net("earth", (ports["x1", "1"],), net_class=NetClass.PE)
    plant.wire(ports["x1", "2"], make_pin(plant, "l1", "L1"), key="w1")
    plant.wire(ports["x4", "2"], make_pin(plant, "l4", "L4"), key="w4")
    return plant


def test_a_spare_pe_terminal_is_silent_and_a_wired_one_off_the_earth_net_warns() -> None:
    # MUTATION: `pe_ports_off_pe` reads `is_wired`, which counts a terminal's own link
    model = _pe_terminal_run().model()
    warned = {finding.subjects[0] for finding in check_earth(model) if finding.code == PE_PORT_OFF_PE}
    assert warned == {make_id(Port, ("x4", "fn", "2"))}
