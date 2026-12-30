"""The block's wires of a harness: the caption each one prints."""

from decimal import Decimal

import pytest
from plant import Plant

from fransys_model.derive.drawn_wires import block_wires
from fransys_model.kernel import make_id
from fransys_model.vocab.facets import CableProductFacet, WireFacet


def _captions(*wires: tuple[str, str, int | None]) -> list[str]:
    """The captions of a harness with one wire per (colour, cross-section, length), from device `A` to `B`, `C` to `D`, ..."""
    plant = Plant()
    harness = plant.item("h", designation="W1")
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
    plant.item("cab", designation="W2", parent=harness, part=cable_part)
    for n, (colour, size, length) in enumerate(wires):
        a, b = (plant.port(plant.function(plant.item(k, designation=k.upper(), parent=harness), "f"), "1") for k in "abcdef"[2 * n : 2 * n + 2])
        key = f"w{n}"
        wire = plant.wire(a, b, key=key)
        plant.add(
            WireFacet(
                id=make_id(WireFacet, (key,)),
                key=(key,),
                subject=wire,
                colour=colour,
                cross_section_mm2=Decimal(size),
                length_mm=length,
                label=None,
            )
        )
    return [w.text for w in block_wires(plant.model(), harness, None)]


def test_a_wires_caption_is_its_two_end_designations_then_colour_and_cross_section() -> None:
    """Probe: leave the colour or the cross-section out of the caption."""
    assert _captions(("RD", "1.5", None)) == ["-W1-A:1 -W1-B:1 RD 1.5 mm²"]


@pytest.mark.rule("WIRE-CAPTION")
def test_every_wire_of_a_block_is_captioned_by_its_own_ends_colour_and_size() -> None:
    """Three wires, one without a colour and one with a length: each caption is its own, and no length is printed."""
    assert _captions(("RD", "1.5", None), ("", "0.75", 250), ("BU", "2.5", None)) == [
        "-W1-A:1 -W1-B:1 RD 1.5 mm²",
        "-W1-C:1 -W1-D:1 0.75 mm²",
        "-W1-E:1 -W1-F:1 BU 2.5 mm²",
    ]
