"""Field case (invented circuit): two series supplies handed out at two connectors on their own pages printed one reference on the other.
A reference lying on another reference alone now steps out on its lead (R6683, FED-MARKER-STEPS-OUT)."""

import fransys as fr
from _drawn_pages import drawn_pages, markers_in
from _model_build_cover import cabinet_document
from fransys.colours import BU


def test_neighbouring_two_line_references_do_not_hide_each_other() -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    d.layout.profile(hide_unused_pins=True)
    with d.group("DOOR", "door") as door:
        door_plug = d.device("J1", "DEMO-HSG-4F")
    with d.group("BASE", "base") as base:
        base_plug = d.device("J2", "DEMO-HSG-4F")
    with d.group("PSU", "supply") as supply:
        upper, lower = d.device("T1", "DEMO-PSU-24"), d.device("T2", "DEMO-PSU-24")
        fr.series(getattr(upper.output, "-"), getattr(lower.output, "+"), wire=(BU, 1.5))
    for pin, out in ((3, getattr(upper.output, "+")), (4, getattr(lower.output, "-"))):
        for plug in (door_plug, base_plug):
            fr.series(out, plug[pin], wire=(BU, 0.75))
    for group in (door, base, supply):
        fr.layout.break_before(group)
    built = fr.build(d, cabinet_document(cab))
    codes = {f.code for f in built.findings}
    assert not codes & {"TEXT_HIDES_TEXT", "REFERENCE_STOOD_BLOCKED", "CONNECTION_NOT_DRAWN"}
    pages = drawn_pages(built.model).values()
    assert [m for page in pages for m in markers_in(page)]
    bare = [(m.x, m.y) for page in pages for m in markers_in(page) if (m.x, m.y) not in {p for w in page.wires for p in (w.points[0], w.points[-1])}]
    assert not bare
