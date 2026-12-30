"""Field case (R7425): a supply net that joins one relay's contact to its own coil printed a reference pair no conductor makes.
Beside relays off that net it lost conductors: a pin that left the net's trunk was linked to a pin no conductor joins it to (R7523)."""

from contextlib import nullcontext
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _factory import folded
from _model_build_cover import unit_document
from _reference_pairs import loose_pairs

from fransys_model.layout import LinkMarker, StarKind, layout_of


class _Io(NamedTuple):
    pass


@folded
def _built(*, cabinet: bool) -> fr.BuildResult:
    """K2's contact 24 and coil A1 on one six-pin net, on a board or loose in a cabinet, with four other short nets."""

    def body(d):
        d.layout.profile(hide_unused_pins=True)
        pcb = None if cabinet else d.device(None, "DEMO-PCB-IO", name="board")
        x1, x6, x7, x8 = (d.device(t, "DEMO-CONN-4P", parent=pcb) for t in ("X1", "X6", "X7", "X8"))
        f1, f2 = (d.device(t, "DEMO-FUSE-HOLDER-PCB", parent=pcb) for t in ("F1", "F2"))
        k1, k2, k3, k4 = (d.device(t, "DEMO-RLY-2CO-24", parent=pcb) for t in ("K1", "K2", "K3", "K4"))
        wire = ("BK", 0.75) if cabinet else fr.BUSBAR
        fr.series(f1.element[2], f2.element[2], x8.x1[1], k2.co_2[24], k2.coil.A1, x6.x1[4], wire=wire, node="P24")
        fr.series(x1.x1[2], k4.co_1[11], wire=wire)
        fr.series(x1.x1[4], k4.coil.A2, k3.coil.A2, wire=wire)
        fr.series(x7.x1[4], k1.co_1[14], k2.co_1[11], wire=wire)
        fr.series(x6.x1[2], k4.co_2[24], wire=wire)
        return _Io()

    return _drawn(body, "demo-supply-net")


def _drawn(body, name: str) -> fr.BuildResult:
    d = fr.design("demo_parts")
    unit = fr.unit(name, revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")(body)
    return fr.build(d, unit_document(d.add(unit, "U1")))


def _latch(k, f1, x) -> list[tuple[Any, ...]]:
    """K1 seals in through 21-24, started by the fused start input F1 or by K2; X2.3 and X3.4 are lamp outputs, K3 a spare channel."""
    (k1, k2, k3), (x1, x2, x3) = k, x
    runs = [(f1[2], x2[3], k1.co_2[24], k2.co_2[24], k1.coil.A1, x3[4]), (x1[1], k1.co_2[21]), (x2[1], k1.coil.A2), (x1[2], f1[1])]
    runs += [(x2[4], k2.co_2[21]), (x1[4], k2.coil.A2), (x1[3], k2.coil.A1)]
    return [*runs, (x3[3], k3.co_2[21]), (x2[2], k3.coil.A2), (x3[1], k3.coil.A1), (x3[2], k3.co_2[24])]


def _bank(k, f1, x) -> list[tuple[Any, ...]]:
    """F1 feeds contact 24 and coil A1 of K1 to K4 in device order and X7.4; every other pin, K5 to K8's too, has its own connector pin."""
    fed, own = k[:4], k[4:]
    alone = [f1[1], *(p for r in fed for p in (r.coil.A2, r.co_2[21])), *(p for r in own for p in (r.coil.A1, r.coil.A2, r.co_2[21], r.co_2[24]))]
    pins = [c[p] for c in x for p in (1, 2, 3, 4)]
    return [(f1[2], *(p for r in fed for p in (r.co_2[24], r.coil.A1)), pins[-1]), *zip(pins, alone, strict=False)]


@folded
def _sealed(*, latch: bool) -> fr.BuildResult:
    def body(d):
        if not latch:
            d.layout.profile(hide_unused_pins=True)
        pcb = d.device(None, "DEMO-PCB-IO", name="board")
        k = [d.device(f"K{i}", "DEMO-RLY-2CO-24", parent=pcb) for i in range(1, 4 if latch else 9)]
        f1 = d.device("F1", "DEMO-FUSE-HOLDER-PCB", parent=pcb).element
        x = [d.device(f"X{i}", "DEMO-CONN-4P", parent=pcb).x1 for i in range(1, 4 if latch else 8)]
        for run in (_latch if latch else _bank)(k, f1, x):
            fr.series(*run, wire=fr.BUSBAR)
        return _Io()

    return _drawn(body, "demo-latch-board")


@folded
def _grouped(order: str, *, supplied: bool = False) -> fr.BuildResult:
    """One supply net, run in `order`, of a relay, two fuses, two connectors and a terminal T (in G2 if `supplied`), three groups on two sheets."""

    def body(d):
        d.layout.profile(hide_unused_pins=True)
        pcb = None if "T" in order else d.device(None, "DEMO-PCB-IO", name="board")
        wire = fr.BUSBAR if pcb else ("BK", 0.75)
        with d.group("G1", "Contacts"):
            k, x3 = d.device("K1", "DEMO-RLY-2CO-24", parent=pcb), d.device("X3", "DEMO-CONN-4P", parent=pcb).x1
            f1 = d.device("F1", "DEMO-FUSE-HOLDER-PCB", parent=pcb).element
        with d.group("G2", "Supply") as supply:
            f2, x1 = d.device("F2", "DEMO-FUSE-HOLDER-PCB", parent=pcb).element, d.device("X1", "DEMO-CONN-4P", parent=pcb).x1
            lamp = d.device("H1", "DEMO-LAMP-24", parent=pcb).lamp
        with d.group("G3", "Out") as out:
            x2 = d.device("X2", "DEMO-CONN-4P", parent=pcb).x1
        for run in ((x3[1], f1[1]), (k.co_2[21], x3[2]), (x1[1], f2[1]), (x1[4], lamp, x1[3]), (k.coil.A2, x1[3])):
            fr.series(*run, wire=wire)
        ends = {"24": k.co_2[24], "A1": k.coil.A1, "F1": f1[2], "F2": f2[2], "X1": x1[2], "X2": x2[1]}
        if not pcb:
            with d.group("G2", "Supply") if supplied else nullcontext():
                ends["T"] = d.terminal_strip("X4", "DEMO-TB-2.5-TWIN").run("P24", bridged=True)
        fr.series(*(ends[e] for e in order.split()), wire=wire, node="P24")
        fr.layout.sheet(supply, out)
        return _Io()

    return _drawn(body, "demo-grouped-board")


@folded
def _terminal_fed(order: str, lamps: int) -> fr.BuildResult:
    """Sealed relays, two fuses and two connectors on one supply net through a bridged terminal GO, run in `order`; `lamps` on the 0 V pin."""

    def body(d):
        d.layout.profile(hide_unused_pins=True)
        go = d.terminal_strip("X11", "DEMO-TB-2.5-TWIN").run("GO", bridged=True)
        k = [d.device(f"K{i}", "DEMO-RLY-2CO-24") for i in range(1, 3 if "K2" in order else 2)]
        x3, f1 = d.device("X3", "DEMO-CONN-4P").x1, d.device("F1", "DEMO-FUSE-HOLDER-PCB").element
        f2, x1 = d.device("F2", "DEMO-FUSE-HOLDER-PCB").element, d.device("X1", "DEMO-CONN-4P").x1
        h = [d.device(f"H{i}", "DEMO-LAMP-24").lamp for i in range(1, lamps + 1)]
        x2 = d.device("X2", "DEMO-CONN-4P").x1
        runs: list[tuple[Any, ...]] = [
            (x3[1], f1[1]),
            (x1[1], f2[1]),
            *((r.co_2[21], x3[i]) for i, r in enumerate(k, 2)),
            *((r.coil.A2, x1[3]) for r in k),
        ]
        runs += [(d.device(f"X{20 + i}", "DEMO-CONN-4P").x1[1], lamp, x1[3]) for i, lamp in enumerate(h)]
        ends = {"GO": go, "F1": f1[2], "F2": f2[2], "X1": x1[2], "X2": x2[1]}
        ends |= {f"K{i}.{p}": pin for i, r in enumerate(k, 1) for p, pin in (("24", r.co_2[24]), ("A1", r.coil.A1))}
        for run in (*runs, [ends[e] for e in order.split()]):
            fr.series(*run, wire=("BU", 0.5))
        return _Io()

    return _drawn(body, "demo-terminal-fed")


@pytest.mark.parametrize("cabinet", [False, True], ids=["board", "cabinet"])
def test_every_conductor_is_drawn_and_every_pair_is_a_conductor(*, cabinet: bool) -> None:
    built = _built(cabinet=cabinet)
    assert [f.message for f in fr.check(built) if f.severity is fr.Severity.ERROR] == []
    assert loose_pairs(built.model) == []


@pytest.mark.parametrize("latch", [True, False], ids=["three-relay-latch", "eight-relays-in-device-order"])
def test_every_conductor_is_drawn_beside_relays_off_the_supply_net(*, latch: bool) -> None:
    built = _sealed(latch=latch)
    assert [f.message for f in fr.check(built) if f.severity is fr.Severity.ERROR] == []
    assert loose_pairs(built.model) == []


@pytest.mark.parametrize(
    ("order", "supplied"),
    [
        ("24 F1 X2 A1 X1 F2", False),
        ("X1 A1 24 F1 X2 F2", False),
        ("A1 X1 24 F1 X2 F2", False),
        ("X1 T F2 24 X2 A1 F1", False),
        ("F2 A1 X2 24 T X1 F1", True),
    ],
    ids=["loop-at-coil", "named-twice", "leg-drawn-twice", "through-a-terminal", "through-a-terminal-on-the-other-sheet"],
)
def test_a_coil_pin_off_the_supply_trunk_closes_no_loop_and_is_named_once(order: str, *, supplied: bool) -> None:
    built = _grouped(order, supplied=supplied)
    assert [f.message for f in fr.check(built) if f.severity is fr.Severity.ERROR] == []
    assert loose_pairs(built.model) == []
    assert [m for m in layout_of(built.model, LinkMarker).values() if m.star is StarKind.OFF] == []  # each pin has its pair: no plain reference


@pytest.mark.parametrize(
    ("order", "lamps"),
    [("K1.A1 GO X1 K1.24 X2 F1 F2", 1), ("F2 X1 K1.A1 K2.24 K2.A1 K1.24 GO F1 X2", 5)],
    ids=["lane-wire-closes-a-loop", "heights-close-a-ring"],
)
def test_a_pin_off_the_supply_trunk_still_counts_where_a_lane_wire_or_a_height_needs_it(order: str, lamps: int) -> None:
    built = _terminal_fed(order, lamps)
    assert [f.message for f in fr.check(built) if f.severity is fr.Severity.ERROR] == []
    assert loose_pairs(built.model) == []
