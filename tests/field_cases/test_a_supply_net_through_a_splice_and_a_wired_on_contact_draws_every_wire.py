"""Field case: a declared 24 V supply's net runs through a strip splice to a connector contact that is wired on into another unit.
The bugs: the splice stood in two columns (`_stand_hubs` read only its top pin), and a wire off the splice's unturned pin was dropped (`lanes_of`).
Fixed by R5523: a splice standing by its foot is the driver, a pair with a pin off the net is a join."""

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
from _field_designs import assert_every_connection_drawn, fc_design, fc_unit
from _model_build_cover import CABINET_PAGES, subject_name

W = (fr.colours.WH, 0.5)


class Io(NamedTuple):
    x: fr.Device


def _built(d: fr.Design, top: str, tmp_path: Path) -> None:
    cover = tmp_path / "cover.md"
    cover.write_text("# Demo\n", encoding="utf-8")
    result = fr.build(d, fr.document(subject_name(top), top, pages=CABINET_PAGES, cover=cover))
    assert not [f for f in result.findings if f.severity.name == "ERROR"]
    assert_every_connection_drawn(result)


def _supply(u: fr.Design, plug: fr.Device) -> None:
    """A 24 V supply wired to a two-point strip, the strip to `plug`'s two contacts."""
    psu, x = u.device("G1", "DEMO-PSU-24"), u.terminal_strip("X12", "DEMO-TB-2.5", 2)
    for n, port in ((1, "+"), (2, "-")):
        fr.series(plug.x1[int(n)], x[n].inner, wire=W)
        fr.series(getattr(psu.output, port), x[n].outer, wire=W)
    u.dc_supply("24V", psu.output, plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), names=("24V", "GND"))


def test_a_splice_standing_by_its_foot_is_dealt_once_and_the_set_gets_a_page(tmp_path: Path) -> None:
    """The supply's return runs plug, a strip splice, a header contact, and the loop closes in another unit: the splice stands in one column."""
    d = fc_design("Supply")

    class Board(NamedTuple):
        j6: fr.Device
        j5: fr.Device

    @fc_unit("hfj-board", title="Board", number="B-1")
    def board(u: fr.Design) -> Board:
        j6, j5 = (u.device(t, "DEMO-CONN-2P", interface=True) for t in ("X6", "X5"))
        k = u.device("K4", "DEMO-CTR-3P-24")
        fr.series(j6.x1[1], k.coil.A2, wire=W)
        fr.series(j6.x1[2], k.coil.A1, j5.x1[2], wire=W)
        return Board(j6, j5)

    @fc_unit("hfj-pack", title="Pack", number="P-1")
    def pack(u: fr.Design) -> Io:
        s = u.device("J9", "DEMO-CONN-2P", interface=True)
        fr.series(s.x1[1], s.x1[2])
        return Io(s)

    @fc_unit("hfj-cabinet", title="Cabinet", number="C-1")
    def cabinet(u: fr.Design) -> Io:
        b = u.add(board, "B1")
        p1, p2 = u.device("X1", "DEMO-CONN-2P"), u.device("X2", "DEMO-CONN-2P")
        for p, j in ((p1, b.j6), (p2, b.j5)):
            for k in "12":
                fr.series(p.x1[int(k)], j.x1[int(k)], wire=W)
        h, s = u.terminal_strip("X9", "DEMO-TB-2.5", 2), u.device("J9", "DEMO-CONN-2P", interface=True)
        for n, pin in ((1, "2"), (2, "1")):
            fr.series(p1.x1[int(pin)], h[n].inner, wire=W)
            fr.series(h[n].outer, s.x1[int(n)], wire=W)
        _supply(u, p2)
        return Io(s)

    @fc_unit("hfj-system", title="System", number="S-1")
    def system(u: fr.Design) -> Io:
        c, pk = u.add(cabinet, "U3"), u.add(pack, "U4")
        for k in "12":
            fr.series(pk.x.x1[int(k)], c.x.x1[int(k)], wire=W)
        return c

    d.add(system, "S1")
    _built(d, "hfj-system", tmp_path)


def test_a_wire_off_a_splices_unturned_pin_is_drawn_and_accounted(tmp_path: Path) -> None:
    """The contact wired on into another unit: the wire off the splice's unturned pin is drawn."""
    d = fc_design("Supply")

    @fc_unit("hfj-board", title="Board", number="B-1")
    def board(u: fr.Design) -> Io:
        j, k = u.device("X5", "DEMO-CONN-2P", interface=True), u.device("K4", "DEMO-CTR-3P-24")
        fr.series(j.x1[1], k.coil.A2, wire=W)
        fr.series(j.x1[2], k.coil.A1, wire=W)
        return Io(j)

    @fc_unit("hfj-cabinet", title="Cabinet", number="C-1")
    def cabinet(u: fr.Design) -> Io:
        b, q = u.add(board, "B1"), u.device("X2", "DEMO-CONN-2P")
        for n in "12":
            fr.series(q.x1[int(n)], b.x.x1[int(n)], wire=W)
        _supply(u, q)
        return Io(q)

    d.add(cabinet, "S1")
    _built(d, "hfj-cabinet", tmp_path)
