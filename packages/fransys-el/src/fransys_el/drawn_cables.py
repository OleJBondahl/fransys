"""PRINTED_TEXT_WRONG: a page that draws a cable's core as a wire prints the cable's name (R6632.3)."""

from typing import TYPE_CHECKING

from fransys_model.derive import conductor_cables, conductor_ends, item_tag_text, page_document, pdf_page
from fransys_model.layout import Page, layout_of

from .drawn_finding import drawn_finding
from .drawn_netlist import join_pages
from .drawn_power import page_unit

if TYPE_CHECKING:
    from fransys_model.kernel import Finding, Model

    from .drawn_netlist import Netlist

__all__ = ["cable_name_findings"]


def cable_name_findings(model: Model, net: Netlist) -> tuple[Finding, ...]:
    """PRINTED_TEXT_WRONG per page and cable drawn there with no name."""
    cores = [(cable, conductor_ends(model, k)) for k, cable in conductor_cables(model).items()]
    found = []
    for page, part in net.pages.items():
        at = part.ports
        joined = join_pages({page: part})  # this page alone: `net.union` also joins across pages
        for a, b in net.joins:
            if a.value in at and b.value in at:
                joined.union((page, at[a.value]), (page, at[b.value]))
        drawn = {c for c, (a, b) in cores if a.value in at and b.value in at and joined.find((page, at[a.value])) == joined.find((page, at[b.value]))}
        printed = {(t.owner, t.text) for t in part.drawing.texts}
        for cable in drawn:
            want = item_tag_text(model, cable, unit=page_unit(model, page))
            if (cable.value, want) not in printed:
                sheet = layout_of(model, Page)[page]
                text = f"page {pdf_page(model, page_document(model, sheet), sheet)}: cable {want} is drawn as wires with no name"
                found.append(drawn_finding("PRINTED_TEXT_WRONG", (cable, page), text))
    return tuple(found)
