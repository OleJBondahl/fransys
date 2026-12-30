"""A demo skid: a mains breaker, fan starters, a PLC, and 16 valve relays with read-back.

The shapes of a small plant cabinet, drawn from invented `demo_parts` only. `design()` returns
the design and its cabinet document, scaled by `VALVES` and `STARTERS` so groups spill over pages.
"""

import math
import tempfile
from pathlib import Path
from typing import Any, NamedTuple

import fransys as fr
from fransys.colours import BK, BU

CABINET_PAGES = (
    fr.PageKind.COVER,
    fr.PageKind.SCHEMATIC,
    fr.PageKind.NOTES,
    fr.PageKind.PAGE_INDEX,
    fr.PageKind.PLC_LIST,
    fr.PageKind.TERMINAL_LIST,
    fr.PageKind.CONNECTOR_LIST,
    fr.PageKind.PARTS_LIST,
)

VALVES = 16
STARTERS = 3
VALVE_BREAKER = 8  # the tag number of the valve group's breaker: no fan breaker takes it
POWER = (BK, 1.5)
CONTROL = (BU, 0.5)

Handle = Any  # fransys exports no name for the run and device handles `d.*` returns


def supply(d: fr.Design, terminals: int) -> tuple[Handle, Handle, Handle]:
    """Group G6: a 24 V supply on two bridged strips, sized to the terminals the skid wires."""
    with d.group("G6", "Supply 24 V") as g6:
        live = d.terminal_strip("X10", "DEMO-TB-2.5", terminals).run("24V", terminals, bridged=True, rail=fr.L_PLUS)
        rail = d.terminal_strip("X11", "DEMO-TB-2.5", terminals).run("0V", terminals, bridged=True, rail=fr.M)
        d.dc_supply("S", plus=live[1], minus=rail[1], voltage=24)
    return live, rail, g6


def starters(d: fr.Design, live: Handle, rail: Handle) -> tuple[list[tuple[Handle, Handle]], Handle, Handle]:
    """Groups G1 and G2: the mains breaker, its strip, and one fan starter per strip row."""
    with d.group("G1", "Mains") as g1:
        x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3)
        d.ac_supply("400V", 230, x1[1], x1[2], x1[3])
        q0 = d.device("Q1", "DEMO-MCB-3P")
        x3 = d.terminal_strip("X3", "DEMO-TB-2.5-TWIN", 3 * STARTERS)
        for pole in (1, 2, 3):
            fr.series(x1[pole], q0.element[2 * pole - 1], wire=POWER)
    made = []
    breakers = [n for n in range(3, 4 + STARTERS) if n != VALVE_BREAKER][:STARTERS]
    first_overload = max(13, breakers[-1] + 1)  # the overloads follow the breakers at any size
    with d.group("G2", "Fan starters") as g2:
        for s in range(STARTERS):
            f = d.device(f"F{breakers[s]}", "DEMO-MCB-3P")
            q = d.device(f"Q{3 + s}", "DEMO-CTR-3P-NC")
            ol = d.device(f"F{first_overload + s}", "DEMO-OVERLOAD-3P")
            mo = d.device(f"M{1 + s}", "DEMO-MOTOR-4KW")
            h = d.device(f"H{3 + s}", "DEMO-LAMP-24")
            if s == 0:
                fr.series(q0.element, x3, f.element, q.main, ol.main, mo.motor, wire=POWER)
            else:
                fr.series(f.element, q.main, ol.main, mo.motor, wire=POWER)
                for pole in (1, 2, 3):  # the row jumpers: each terminal feeds the next row's
                    fr.series(x3[3 * s + pole - 3].inner, x3[3 * s + pole].inner, wire=POWER)
                    # a series from a strip leaves inner; the fuse is fed from the outer side
                    fr.series(x3[3 * s + pole].outer, f.element[2 * pole - 1], wire=POWER)
            fr.earth(mo.motor.PE)
            fr.series(live, q.aux, h.lamp, rail, wire=CONTROL)
            fr.series(q.coil, rail, wire=CONTROL)
            made.append((q, ol))
    return made, g1, g2


def valves(d: fr.Design, live: Handle, rail: Handle, chans: list[Handle]) -> tuple[list[Handle], Handle, Handle]:
    """Groups G4 and G5: valve relays behind one breaker, their contacts in a Valves group."""
    with d.group("G4", "Valve relays") as g4:
        f8 = d.device("F8", "DEMO-MCB-C6")
        fr.series(live, f8.element, wire=CONTROL)
        feed = d.terminal_strip("X12", "DEMO-TB-2.5", VALVES + 1).run("V", VALVES + 1, bridged=True, rail=fr.L_PLUS)
        fr.series(f8.element, feed, wire=CONTROL)
        relays = [d.device(f"K{i + 4}", "DEMO-RLY-2CO-24") for i in range(VALVES)]
    with d.group("G5", "Valves") as g5:
        solenoids = [d.device(f"Y{i + 4}", "DEMO-VALVE-24") for i in range(VALVES)]
    for i, (k, y) in enumerate(zip(relays, solenoids, strict=True)):
        fr.series(chans[STARTERS + i], k.coil, rail, wire=CONTROL)
        fr.series(feed, k.co_1.make, y.coil, rail, wire=CONTROL)
    return relays, g4, g5


class Skid(NamedTuple):
    """The skid unit's interface: nothing is reached from outside, the cabinet stands alone."""


@fr.unit(
    "demo-skid",
    revision=1,
    interface_version=1,
    date="2026-10-15",
    text="First issue",
    by="OJB",
    title="Skid",
    number="P-1",
)
def skid(d: fr.Design) -> Skid:
    """The skid cabinet as one unit: its parts, groups and wires."""
    live, rail, g6 = supply(d, 4 + 2 * STARTERS + 2 * VALVES)
    fans, g1, g2 = starters(d, live, rail)
    channels = STARTERS + VALVES
    with d.group("G3", "PLC") as g3:
        di = d.device("KE1", "DEMO-PLC-DI-16")
        d.device("KE2", "DEMO-PLC-AI-4", unused=True)  # no wire reaches the analogue cards: spare
        d.device("KE3", "DEMO-PLC-AI-4", unused=True)
        dos = [d.device(f"DO{i + 1}", "DEMO-PLC-DO-2") for i in range(math.ceil(channels / 2))]
    chans = [getattr(dos[c // 2], f"do_{c % 2 + 1}") for c in range(channels)]
    relays, g4, g5 = valves(d, live, rail, chans)
    fr.layout.order(g6, g1, g2, g3, g4, g5)  # the supply group is drawn first
    for (q, _), chan in zip(fans, chans, strict=False):
        fr.series(chan, q.coil, wire=CONTROL)
    reads = [c for q, ol in fans for c in (q.aux_nc, ol.aux)] + [k.co_2.make for k in relays]
    for i, contact in enumerate(reads[:16]):
        fr.series(live, contact, getattr(di, f"di_{i + 1}"), wire=CONTROL)
    return Skid()


def design() -> tuple[fr.Design, fr.Draft]:
    """The skid's `(design, document)` pair: the skid unit added as U1 to a cabinet design."""
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Skid", number="P-1", customer="Example Co", revision=1, author="OJB")
    d.revision(1, date="2026-10-15", text="First issue", created="XX")
    d.location("CAB", "Cabinet")
    d.add(skid, "U1")
    cover = Path(tempfile.mkdtemp()) / "cover.md"
    cover.write_text("# Skid\n", encoding="utf-8")
    return d, fr.document("demo-skid", "demo-skid", pages=CABINET_PAGES, cover=cover)
