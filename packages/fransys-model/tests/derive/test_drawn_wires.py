"""The block's wires of a harness: the caption each one prints."""

from decimal import Decimal

from plant import Plant

from fransys_model.derive.drawn_wires import block_wires
from fransys_model.kernel import make_id
from fransys_model.vocab.facets import CableProductFacet, WireFacet


def test_a_wires_caption_is_its_two_end_designations_then_colour_and_cross_section() -> None:
    """Probe: leave the colour or the cross-section out of the caption."""
    plant = Plant()
    harness = plant.item("h", designation="W1")
    ports = []
    for key in ("a", "b"):
        item = plant.item(key, designation=key.upper().replace("-", ""), parent=harness)
        ports.append(plant.port(plant.function(item, "f"), "1"))
    wire = plant.wire(ports[0], ports[1], key="w1")
    # an unmarked harness, the accepted form: a cable child makes it one (a marked harness is refused)
    cable_part = plant.part("W")
    plant.add(
        CableProductFacet(
            id=make_id(CableProductFacet, ("cable",)),
            key=("cable",),
            subject=cable_part,
            core_colours=("BK",),
            cross_section_mm2=Decimal("1.5"),
            shielded=False,
        )
    )
    plant.item("c", designation="W2", parent=harness, part=cable_part)
    plant.add(
        WireFacet(
            id=make_id(WireFacet, ("w1",)), key=("w1",), subject=wire, colour="RD", cross_section_mm2=Decimal("1.5"), length_mm=None, label=None
        )
    )
    (drawn,) = block_wires(plant.model(), harness, None)
    assert drawn.text == "-W1-A:1 -W1-B:1 RD 1.5 mm²"
