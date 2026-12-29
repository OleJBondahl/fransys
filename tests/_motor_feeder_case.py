"""The motor feeder case of P7.2: fan starters on a mains breaker, bundles of three poles (SW8).

The shape of the skid's G2 block from `examples/demo-skid`: a mains breaker feeds a strip, and
each starter runs breaker, contactor, overload and motor. Every function is wired, so today's
"""

import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import fransys as fr
from _drawn_pages import markers_in
from _model_build_cover import CABINET_PAGES
from _page_drawings import page_drawings
from fransys.colours import BK, BU

from fransys_layout.core.score_wiring import crossing_points

__all__ = ["motor_feeder_case_drafts"]

BUNDLE_PITCH = 8  # the wire pitch of the lanes of one bundle

POWER = (BK, 1.5)
CONTROL = (BU, 0.5)


def motor_feeder_case_drafts(starters: int = 3, *, control: bool = True) -> tuple[Any, ...]:
    """The design and cabinet document of `starters` fan starters under one mains breaker."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G3", "Supply 24 V"):
        n = 2 * starters + 1  # a terminal point takes one conductor (R1266): a bridged run of terminals, one per wire
        live = d.terminal_strip("X10", "DEMO-TB-2.5", n).run("P", n, bridged=True, rail=fr.L_PLUS)
        rail = d.terminal_strip("X11", "DEMO-TB-2.5", n).run("M", n, bridged=True, rail=fr.M)
        d.dc_supply("24VDC", plus=live[1], minus=rail[1], voltage=24)
    with d.group("G1", "Mains"):
        q0 = d.device("Q1", "DEMO-MCB-3P")
        x3 = d.terminal_strip("X3", "DEMO-TB-2.5-TWIN", 3 * starters)
    with d.group("G2", "Fan starters"):
        for s in range(starters):
            f = d.device(f"F{3 + s}", "DEMO-MCB-3P")
            q = d.device(f"Q{3 + s}", "DEMO-CTR-3P-NC")
            ol = d.device(f"F{13 + s}", "DEMO-OVERLOAD-3P")
            m = d.device(f"M{1 + s}", "DEMO-MOTOR-4KW")
            h = d.device(f"H{3 + s}", "DEMO-LAMP-24")
            for i, (a, b) in enumerate((("1", "2"), ("3", "4"), ("5", "6"))):
                t = x3[3 * s + i + 1]
                src = getattr(q0.element, b) if s == 0 else x3[3 * (s - 1) + i + 1].inner
                fr.series(src, t.inner, wire=POWER)
                fr.series(t.outer, getattr(f.element, a), wire=POWER)
                fr.series(getattr(f.element, b), getattr(q.main, a), wire=POWER)
                fr.series(getattr(q.main, b), getattr(ol.main, a), wire=POWER)
                fr.series(getattr(ol.main, b), getattr(m.motor, "UVW"[i]), wire=POWER)
            if control:
                fr.series(live, ol.aux, q.aux_nc, q.coil, rail, wire=CONTROL)
                fr.series(live, q.aux, h.lamp, rail, wire=CONTROL)
    cover = Path(tempfile.mkdtemp()) / "cover.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    doc = fr.document("cab", cab, pages=CABINET_PAGES, cover=cover)
    return d, doc


def _bundles(wires) -> dict[str, str]:
    """Each trunk line and each stem ending on one, by its stack of lines (one bundle, RL-W1)."""
    lines = sorted((w for w in wires if w.style == "trunk"), key=lambda w: w.points[0][1])
    group: dict[str, str] = {}
    for w in lines:
        near = [
            group[o.id]
            for o in lines
            if o.id in group
            and 0 < w.points[0][1] - o.points[0][1] <= BUNDLE_PITCH
            and w.points[0][0] <= o.points[-1][0]
            and o.points[0][0] <= w.points[-1][0]
        ]
        group[w.id] = near[0] if near else w.id
    for w in wires:
        for line in lines:
            ends = (w.points[0], w.points[-1])
            (x0, y), (x1, _) = line.points[0], line.points[-1]
            if w.style != "trunk" and any(e[1] == y and x0 <= e[0] <= x1 for e in ends):
                group.setdefault(w.id, group[line.id])
    return group


def feeder_counts(result) -> tuple[int, int]:
    """(references, crossings) of the pages the core path drew for `result` (SW8 row P7.2).

    References are the drawings' markers; crossings are points where a wire passes straight across
    another (`score_wiring.crossing_points`, one counter), page by page.
    """
    refs = crossings = 0
    for drawing in page_drawings(result).values():
        refs += len(markers_in(drawing))
        wires = [SimpleNamespace(net=w.id, page=0, points=w.points, kind=w.style) for w in drawing.wires]
        crossings += len(crossing_points(wires, _bundles(drawing.wires)))
    return refs, crossings
