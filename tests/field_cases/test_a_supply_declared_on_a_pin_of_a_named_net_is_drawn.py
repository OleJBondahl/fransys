"""Field case: a fuse feeds a coil on a net named by `node=`, and `dc_supply` declares the supply on one of its pins.
The pin then stood on two nets and the set had no page (PLACEMENT_PROBLEM); it is one conductor, so its wire is drawn."""

from typing import NamedTuple

import fransys as fr
import pytest

from fransys_model.derive import wire_rows

_WIRE = ("BK", 0.75)


class _Out(NamedTuple):
    pass


def _build(supplied: str) -> fr.BuildResult:
    @fr.unit("demo-rack", revision=1, interface_version=1, date="2026-01-01", text="demo", by="XX")
    def rack(u: fr.Design) -> _Out:
        fuse = u.device("F1", "DEMO-FUSE-HOLDER-PCB")
        relay = u.device("K1", "DEMO-RLY-2CO-24")
        strip = u.terminal_strip("X", "DEMO-TB-2.5", 2)
        fr.series(strip[1], fuse.element[1], wire=_WIRE)
        fr.series(fuse.element[2], relay.coil.A1, wire=_WIRE, node="P24")
        fr.series(relay.coil.A2, strip[2], wire=_WIRE)
        u.dc_supply("24VDC", plus=relay.coil.A1 if supplied == "coil" else fuse.element[2], minus=strip[2], voltage=24)
        return _Out()

    d = fr.design("demo_parts")
    top = d.add(rack, "U1")
    return fr.build(d, fr.document("doc", top, pages=(fr.PageKind.SCHEMATIC,)))


@pytest.mark.parametrize("supplied", ["fuse", "coil"])
def test_the_wire_from_the_fuse_to_the_coil_is_on_the_page_and_in_the_wire_list(supplied: str) -> None:
    result = _build(supplied)
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
    ((_, drawing),) = result.drawings.items()
    at = {symbol.title: symbol for symbol in drawing.symbols}
    fuse, coil = at["-F1"], at["-K1"]
    ends = [(wire.points[0], wire.points[-1]) for wire in drawing.wires]
    assert any(all(x == fuse.x and fuse.y < y < coil.y for x, y in pair) for pair in ends)
    assert ("-U1-F1:2", "-U1-K1:A1") in {(row.from_, row.to) for row in wire_rows(result.model)}
