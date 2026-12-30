"""Field case (R7398, addition 1): coil chains and a contact's common cut over pages tied two points no conductor joins,
or wired a coil to the common. A reference pair over two sheets tied two points no conductor joins (R7425 add.1)."""

from itertools import pairwise
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import designation_line, drawn_pages, markers_in
from _factory import folded
from _model_build_cover import unit_document
from _reference_pairs import loose_pairs
from fransys.colours import BK


class _Board(NamedTuple):
    X1: fr.Device
    X2: fr.Device


class _Box(NamedTuple):
    pass


@folded
def _built(shape: str, coils: int, tie: int, link: int, boards: int) -> fr.BuildResult:
    """`boards` boards: two coil chains, or one contact's common (`tie`: also on a pin) feeding the coils but `link`, tall as a chain."""

    def board(d):
        d.layout.profile(hide_unused_pins=True)
        pcb = d.device(None, "DEMO-PCB-IO", name="board")
        x1, x2 = (d.device(t, "DEMO-CONN-4P", parent=pcb, interface=True) for t in ("X1", "X2"))
        k = [d.device(f"K{i}", "DEMO-RLY-2CO-24", parent=pcb) for i in range(1, coils + 1)]
        if shape.startswith("chains"):  # R7575: "chains-on-back" writes the second chain from its last coil
            one, two = ({"on": k, "back": k[::-1], "mixed": k[:7][::-1] + k[7:]}[how] for how in shape.split("-")[1:] or ("on", "on"))
            fr.series(x1.x1[1], *(r.coil.A1 for r in one), wire=fr.BUSBAR)
            fr.series(x2.x1[2], *(r.coil.A2 for r in two), wire=fr.BUSBAR)
            return _Board(x1, x2)
        fr.series(x1.x1[1], k[0].co_1[11], wire=fr.BUSBAR)
        if tie:
            fr.series(k[0].co_1[11], x1.x1[2], wire=fr.BUSBAR)
        if shape == "tall":
            fr.series(k[0].co_1[14], *(r.coil for r in k[1:-1]), x2.x1[2], wire=fr.BUSBAR)
            fr.series(k[0].co_1[14], k[-1].coil.A1, wire=fr.BUSBAR)
            fr.series(x1.x1[3], k[-1].coil.A2, wire=fr.BUSBAR)
            return _Board(x1, x2)
        for i, r in enumerate(k[1:], 2):
            fr.series(x1.x1[3] if i == link else k[0].co_1[14], r.coil.A1, wire=fr.BUSBAR)
        fr.series(x2.x1[2], *(r.coil.A2 for r in k), wire=fr.BUSBAR)
        return _Board(x1, x2)

    unit = fr.unit("demo-coil-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")(board)

    def box(c):
        c.layout.profile(hide_unused_pins=True)
        strip = c.terminal_strip("X1", "DEMO-TB-2.5")
        runs = {p: strip.run(f"N{p}", boards + 1, bridged=True) for p in (1, 2, 3, 6)}
        for b in range(1, boards + 1):
            u = c.add(unit, f"B{b}")
            for x, (handle, pins) in enumerate(((u.X1, (1, 2, 3)), (u.X2, (2,)))):
                plug = c.device(f"P{b}{x}", "DEMO-HSG-4F")
                fr.mate(plug, handle)
                for p in pins:
                    fr.series(runs[4 * x + p], plug.x1[p], wire=(BK, 0.5))
        return _Box()

    d = fr.design("demo_parts")
    cab = d.add(fr.unit("demo-coil-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Box")(box), "U1")
    return fr.build(d, unit_document(cab))


@folded
def _breaker(coils: int) -> fr.BuildResult:
    """R7575 addition 1: one breaker before `coils` parallel coils."""

    def body(d):
        x1, x2 = (d.device(t, "DEMO-CONN-4P") for t in ("X1", "X2"))
        k = [d.device(f"K{i}", "DEMO-RLY-2CO-24") for i in range(1, coils + 1)]
        fr.series(x1.x1[1], d.device("F1", "DEMO-MCB-C6").element, fr.parallel(*(r.coil for r in k)), x2.x1[2], wire=0.75)
        return _Box()

    d = fr.design("demo_parts")
    unit = fr.unit("demo-breaker", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")(body)
    return fr.build(d, unit_document(d.add(unit, "U1")))


_PARTS = {
    "F": "DEMO-FUSE-HOLDER-PCB",
    "K": "DEMO-RLY-2CO-24",
    "J": "DEMO-HSG-4F",
    "T": "DEMO-PSU-24",
    "S": "DEMO-CONN-4P",
    "M": "DEMO-CONN-4P",
    "X": "DEMO-CONN-4P",
    "H": "DEMO-LAMP-24",
}


@folded
def _sheets(*sheets: str) -> fr.BuildResult:
    """A sheet per entry of `sheets`, holding the devices it names, on one net: six pins of a board (of the cabinet itself when the
    first entry is "cabinet"), or a supply wired to two plugs."""
    cabinet, sheets = sheets[0] == "cabinet", sheets[sheets[0] == "cabinet" :]
    six = "K1" in "".join(sheets)

    def body(d):
        d.layout.profile(hide_unused_pins=True)
        pcb = d.device(None, "DEMO-PCB-IO", name="board") if six and not cabinet else None
        made = {}
        for n, names in enumerate(sheets):
            with d.group(f"G{n}", "sheet") as group:
                made |= {t: d.device(t, _PARTS[t[0]], parent=pcb) for t in names.split()}
            fr.layout.sheet(group)
        if six:
            f1, f2, s, k, m = (made[t] for t in ("F1", "F2", "S1", "K1", "M1"))
            fr.series(f1.element[2], f2.element[2], s.x1[1], k.co_2[24], k.coil.A1, m.x1[4], wire=(BK, 0.75) if cabinet else fr.BUSBAR)
        else:
            for plug in (made["J1"], made["J2"]):
                fr.series(getattr(made["T1"].output, "+"), plug.x1[3], wire=(BK, 0.75))
        return _Box()

    d = fr.design("demo_parts")
    unit = fr.unit("demo-sheet-net", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")(body)
    return fr.build(d, unit_document(d.add(unit, "U1")))


@folded
def _runs(sheets: tuple[str, ...], *runs: str) -> fr.BuildResult:
    """A sheet per entry of `sheets`; each of `runs` is one series of `device.pin`, a lamp named whole and `T1` a twin terminal (R7550)."""

    def body(d):
        d.layout.profile(hide_unused_pins=True)
        made = {}
        for n, names in enumerate(sheets):
            with d.group(f"G{n}", "sheet") as group:
                made |= {t: d.device(t, _PARTS[t[0]]) for t in names.split()}
            fr.layout.sheet(group)

        def end(name: str) -> Any:
            if name == "T1":
                return d.terminal_strip("X12", "DEMO-TB-2.5-TWIN").run("GO1", bridged=True)
            tag, _, pin = name.partition(".")
            x = made[tag]
            if tag[0] == "K":
                return getattr(x.coil, pin) if pin[0] == "A" else x.co_2[int(pin)]
            return x.lamp if tag[0] == "H" else (x.element if tag[0] == "F" else x.x1)[int(pin)]

        for run in runs:
            fr.series(*map(end, run.split()), wire=(BK, 0.5))
        return _Box()

    d = fr.design("demo_parts")
    unit = fr.unit("demo-sheet-net", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")(body)
    return fr.build(d, unit_document(d.add(unit, "U1")))


_LANE = ("X1.1 F2.1", "K2.21 X3.3", "K1.A2 X1.3", "K2.A2 X1.3", "H1 X1.3", "F2.2 X1.2 K1.A1 K2.24 K2.A1 X2.1")
_LOST = ("X1.1 F2.1", "K3.21 X3.4", "K1.A2 X1.3", "H4 X1.3", "H5 X1.3", "H6 X1.3", "K3.24 K1.A1 X2.2 F2.2 F1.2 K1.24")

_CASES = [
    *(("chains", 12, 0, 0, boards) for boards in (1, 7)),
    *((f"chains-{how}", n, 0, 0, 1) for how, n in (("on-back", 11), ("on-back", 12), ("back-back", 11), ("mixed-mixed", 13))),
    ("breaker", 14),
    *(("star", 16, 1, 8, boards) for boards in (1, 7)),
    *(("star", coils, tie, 0, 1) for coils in (13, 14, 18) for tie in (1, 0)),
    ("tall", 14, 1, 0, 1),
    ("S1", "F1 F2 K1 M1"),
    ("F1 F2 S1 K1", "M1"),
    ("F1 K1 M1", "F2 S1"),
    ("cabinet", "F1 F2 S1 K1", "M1"),
    ("J1", "J2", "T1"),
    # R7550: the lane's nearest piece had no conductor to the far one; a lost link the star named was routed again
    (("K1 K2 X2 F2 H1", "X3", "X1"), *_LANE),
    (("K3 X1 H6 F2", "K1 X2 X3 F1 H4 H5"), *_LOST),
    # R7551: two tags from one pin off the trunks to pins one trunk joins laid a lead on the trunk's tap, drawing it twice
    (("X2", "X1 F2"), "X1.1 F2.1", "T1 X2.1 X1.2 X2.2 F2.2 X2.3"),
]


def _case(case: tuple[Any, ...]) -> fr.BuildResult:
    if case[0] == "breaker":
        return _breaker(case[1])
    if isinstance(case[0], tuple):
        return _runs(*case)
    return _built(*case) if isinstance(case[-1], int) else _sheets(*case)


@pytest.mark.parametrize("case", _CASES, ids=lambda c: "-".join(map(str, c)))
def test_every_connection_is_drawn_and_every_pair_is_a_conductor(case: tuple[Any, ...]) -> None:
    built = _case(case)
    assert [f.message for f in fr.check(built) if f.severity is fr.Severity.ERROR] == []
    assert loose_pairs(built.model) == []
    assert [f.message for f in fr.check(built) if f.code == "WIRE_OVER_REFERENCE"] == []


@pytest.mark.rule("MARKER-FREE-SIDE")
@pytest.mark.parametrize("case", _CASES, ids=lambda c: "-".join(map(str, c)))
def test_no_wire_covers_a_side_of_a_marker_box(case: tuple[Any, ...]) -> None:
    covered = []
    for page in drawn_pages(_case(case).model).values():
        for box in (m.outline for m in markers_in(page) if m.outline):
            for (ax, ay), (bx, by) in (s for w in page.wires for s in pairwise(w.points)):
                upright = ax == bx in (box.x, box.x + box.w) and min(ay, by) <= box.y and max(ay, by) >= box.y + box.h
                flat = ay == by in (box.y, box.y + box.h) and min(ax, bx) <= box.x and max(ax, bx) >= box.x + box.w
                covered += [(box, (ax, ay), (bx, by))] if upright or flat else []
    assert covered == []


@pytest.mark.rule("BOX-BY-ITS-PINS")
def test_the_plugs_that_touch_seven_boards_stand_on_one_page() -> None:
    """Fourteen plugs, each touching its board's connector, share rows where they fit (PLUGS-IN-ONE-ROW)."""
    pages = drawn_pages(_built("chains", 12, 0, 0, 7).model).values()
    assert sum(any(designation_line(t.text).startswith("-P") for t in d.texts if t.kind == "TAG") for d in pages) == 1
