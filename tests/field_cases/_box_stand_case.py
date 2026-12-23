"""The build and asserts of the box-by-its-pins field cases: a box stands on the pins it is wired to."""

lazy from collections.abc import Callable
lazy from typing import Any

import fransys as fr
from _drawn_pages import drawn_pages, markers_in
from _model_build_cover import unit_document
from fransys.colours import BU

WIRE = (BU, 0.5)


def build(fill: Callable[[fr.Design], None], *documents: Any) -> fr.BuildResult:
    """The schematic of one cabinet drawn by `fill`."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    fill(d)
    return fr.build(d, unit_document(cab), *documents)


def quiet(result: fr.BuildResult) -> None:
    """Every connection is accounted for and no finding above INFO is raised."""
    assert not [f.code for f in result.findings if f.severity.name != "INFO"], result.findings


def on_pins(fill: Callable[[fr.Design], None], count: int, bends: int = 0) -> list[tuple[str, int]]:
    """`fill` draws quietly and twice alike, no link marker, `count` wires, `bends` not vertical; (key, y) top first."""
    result = build(fill)
    quiet(result)
    assert build(fill).page_svgs == result.page_svgs
    drawings = drawn_pages(result.model).values()
    assert not [m for dr in drawings for m in markers_in(dr)], "a link marker stands where a wire should run"
    wires = [w.points for dr in drawings for w in dr.wires]
    bent = [p for p in wires if len({x for x, _ in p}) > 1]
    assert len(wires) >= count, len(wires)
    assert len(bent) <= bends, bent[:3]
    return sorted(((s.key, s.y) for dr in drawings for s in dr.symbols), key=lambda v: v[1])
