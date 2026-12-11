"""The colour facts: the wire and product colours that are no code."""

from fransys_model.derive.facts.cores import core_colour_list
from fransys_model.elecdef import core_colour
from fransys_model.vocab.facets.cable import CableProductFacet
from fransys_model.vocab.facets.wire import WireFacet
from fransys_model.vocab.tables import facets_of
lazy from fransys_model.kernel import Model


def _known(colour: str) -> bool:
    """The empty colour (none recorded) or a code `elecdef` reads."""
    return colour == "" or core_colour(colour) is not None


def unknown_wire_colours(model: Model) -> tuple[WireFacet, ...]:
    """The wire facets whose colour is no IEC 60757 code; an empty colour is legal."""
    return tuple(f for f in facets_of(model, WireFacet).values() if not _known(f.colour))


def unknown_core_colours(model: Model) -> tuple[tuple[CableProductFacet, int, str], ...]:
    """Each product core colour that is no code, as (product, core index, colour)."""
    return tuple(
        (product, index, colour)
        for product in facets_of(model, CableProductFacet).values()
        for index, colour in core_colour_list(product)
        if not _known(colour)
    )
