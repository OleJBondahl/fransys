"""Field case: a list page with no rows is not in the PDF.
The bug: the PDF held a page for the PLC list that said only `None.`, and counted it in the page numbers.
Fixed by pdf-0019 (amending pdf-0011): a list page with no rows is not emitted; page numbers count emitted pages only."""

import re
import tempfile
from itertools import pairwise
from pathlib import Path

import fransys as fr
from _drawn_pages import drawn_pages
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU


def _plant(d) -> None:
    """Two supplies and a redundancy module, one 24 V feed through two strips (the I3 plant)."""
    with d.group("G", "Group"):
        psus = {tag: d.device(tag, "DEMO-PSU-24") for tag in ("T1", "T2")}
        module = d.device("U1", "DEMO-RED-2IN")
    live = d.terminal_strip("X1", "DEMO-TB-2.5", 2).run("L", 2, bridged=True, rail=fr.L_PLUS)
    zero = d.terminal_strip("X2", "DEMO-TB-2.5", 2).run("L", 2, bridged=True, rail=fr.M)
    d.dc_supply("S", plus=live[1], minus=zero[1], voltage=24)
    fr.series(getattr(module.out, "+"), live[1].outer, wire=(BU, 0.5))
    fr.series(getattr(module.out, "-"), zero[1].outer, wire=(BU, 0.5))
    for tag, group, n in (("T1", module.in_1, "1"), ("T2", module.in_2, "2")):
        fr.series(getattr(psus[tag].output, "+"), getattr(group, f"{n}+"), wire=(BU, 0.5))
        fr.series(getattr(psus[tag].output, "-"), getattr(group, f"{n}-"), wire=(BU, 0.5))


def _pdf_and_source() -> tuple[bytes, str]:
    """The I3 cabinet's PDF bytes and the Typst source it was compiled from."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    _plant(d)
    work = Path(tempfile.mkdtemp())
    (work / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    doc = fr.document("cab", cab, pages=CABINET_PAGES, cover=work / "cover.md")
    result = fr.build(d, doc)
    fr.write(result, work / "out", intermediates=work / "im")
    (pdf,) = (work / "out").glob("*.pdf")
    (typ,) = (work / "im").glob("*.typ")
    return pdf.read_bytes(), typ.read_text(encoding="utf-8")


def test_the_cabinet_with_no_plc_channel_has_four_pages_and_no_none_page() -> None:
    """Cover, schematic, the strips in one flowed page and the BOM: four pages, no "None."."""
    pdf, source = _pdf_and_source()
    assert len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf)) == 4
    assert "None." not in source


def test_no_drawn_wire_ends_on_the_run_of_another_net() -> None:
    """SHORTS-ROUTE (layout-0381): the supplies' join to the module needs a turn row of its own.

    A join between pins one grid apart bent on a pin row and ran through the module's next pin.
    """
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    _plant(d)
    work = Path(tempfile.mkdtemp())
    (work / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    result = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=work / "cover.md"))
    for drawing in drawn_pages(result.model).values():
        for wire in drawing.wires:
            for a, b in pairwise(wire.points):
                for other in drawing.wires:
                    ends = {other.points[0], other.points[-1]}
                    on = [p for p in ends if min(a, b) < p <= max(a, b) and (p[0] == a[0] == b[0] or p[1] == a[1] == b[1])]
                    assert other.net == wire.net or not on, (wire.points, other.points)
