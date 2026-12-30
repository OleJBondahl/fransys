"""Field case: a mated board connector is drawn in its own set and in its plug's (R7485). A stub named its pin
on the plug's page, where the wire is not drawn; it names the place in the stub page's own drawing set."""

from dataclasses import replace
from typing import NamedTuple

import fransys as fr

from fransys_model.derive import page_document
from fransys_model.derive.marker_text import marker_line_targets, marker_text
from fransys_model.layout import LinkMarker, Page, StarKind, layout_of
from fransys_model.vocab import terminals


class _One(NamedTuple):
    M: fr.Device


def _board(u: fr.Design) -> _One:
    a1 = u.device("A1", "DEMO-PCB-IO")
    with u.group("P", "Power") as power:
        fa, fb, s = (u.device(tag, "DEMO-FUSE-HOLDER-PCB", parent=a1) for tag in ("FA", "FB", "S"))
        r = u.device("R", "DEMO-RLY-2CO-24", parent=a1)
    with u.group("H", "Header") as header:
        m = u.device("M", "DEMO-CONN-4P", parent=a1, interface=True)
    fr.series(fa.element[2], fb.element[2], s.element[1], r.co_2[24], r.coil.A1, m.x1[4], wire=fr.BUSBAR, node="P24")
    fr.layout.sheet(power)
    fr.layout.sheet(header)
    return _One(m)


def _unit(name: str, body):
    return fr.unit(f"demo-where-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(body)


def test_a_stub_names_its_far_pin_on_the_page_of_its_own_set() -> None:
    board = _unit("board", _board)
    d = fr.design("demo_parts")
    d.project(title="t", number="n", customer="c", revision=1, author="a")
    d.revision(1, date="2026-02-02", text="First", created="XX")

    def cab(u: fr.Design) -> _One:
        inner = u.add(board, "U1")
        fr.mate(u.device("X1", "DEMO-HSG-4F"), inner.M)
        return _One(inner.M)

    box = _unit("cab", cab)
    d.add(box, "C1")
    model = fr.build(d, fr.document("cab", box.name, pages=(fr.PageKind.SCHEMATIC,))).model
    pages, markers, pins = layout_of(model, Page), layout_of(model, LinkMarker), terminals(model)
    # No design puts a stub on the coil side, so the header's own stub to the coil is read the other way round.
    ((header, pair),) = [(m, p) for m in markers.values() if m.star is StarKind.OFF for p in m.pairs if pins[p.far].key[-3::2] == ("coil", "A1")]
    own = pages[header.page].drawing_set
    at_coil = next(m for m in markers.values() if m.page != header.page and pages[m.page].drawing_set == own)
    pairs = (replace(pair, port=pair.far, far=pair.port),)
    back = replace(header, page=at_coil.page, port=pair.far, pairs=pairs)
    document = page_document(model, pages[back.page])
    assert "p3:" in marker_text(model, document, back)
    (to,) = marker_line_targets(model, document, back)  # what the PDF link jumps to
    assert isinstance(to, tuple)
    assert to[0] == header.page
