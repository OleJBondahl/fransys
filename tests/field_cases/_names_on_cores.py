"""The cable names on a drawn page that stand beside wire no core of their cable runs on (R7508)."""

from collections import defaultdict
from itertools import pairwise
from typing import Any
lazy from collections.abc import Iterator

from electrical_symbols import LIBRARY
from fransys_layout.drawing import port_points


def _way(wire: set[Any], a: set[Any], b: set[Any]) -> set[Any]:
    """The points of a shortest way over `wire` from one of `a` to one of `b`."""
    came = dict.fromkeys(a & wire)
    todo = list(came)
    for x, y in todo:
        for to in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if to in wire and to not in came:
                came[to] = (x, y)
                todo.append(to)
    at, on = next((p for p in todo if p in b), None), set()
    while at is not None:
        on.add(at)
        at = came[at]
    return on


def _stands_on(text: Any, wire: set[Any], own: set[Any]) -> bool:
    """Whether the wire nearest the text, of that running along it, is all among `own`."""
    across, along, low, size = int(not text.turned), int(text.turned), (text.box.x, text.box.y), (text.box.w, text.box.h)
    gaps = {p: max(low[across] - p[across], p[across] - low[across] - size[across]) for p in wire if 0 < p[along] - low[along] < size[along]}
    return bool(gaps) and {p for p, gap in gaps.items() if gap == min(gaps.values())} <= own


def off_their_cores(model: Any, drawings: Any) -> Iterator[str]:
    """Each cable name, with its place, whose nearest wire is on no way between the two ends of a core of its cable."""
    cores = [c for c in model.tables["conductor"].values() if c.carrier is not None]
    for drawing in drawings.values():
        pins = {
            end.value: {at for s in drawing.symbols if end.value in s.ports for at, _ in port_points(s, LIBRARY)} for c in cores for end in (c.a, c.b)
        }
        nets, runs, own = defaultdict(set), defaultdict(set), defaultdict(set)  # `runs`: the upright wire and the level
        for wire in drawing.wires:
            for (x, y), (u, v) in pairwise(wire.points):
                points = {(i, j) for i in range(min(x, u), max(x, u) + 1) for j in range(min(y, v), max(y, v) + 1)}
                nets[wire.net] |= points
                runs[x == u] |= points
        for c in cores:
            for wire in nets.values():
                own[c.carrier.value] |= _way(wire, pins[c.a.value], pins[c.b.value])
        off = (t for t in drawing.texts if t.owner in own and not _stands_on(t, runs[t.turned], own[t.owner]))
        yield from (f"{t.text} at {t.box.x},{t.box.y}" for t in off)
