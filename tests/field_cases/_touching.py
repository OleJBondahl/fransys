"""The box points of each drawn page, and the mate pairs that stand at one point (MATE-TOUCHING)."""

from _drawn_pages import designation_line, drawn_pages, markers_in
lazy import fransys as fr

from electrical_symbols import LIBRARY
from fransys_layout.drawing import port_points
lazy from fransys_layout.drawing import Drawing


def boxes(result: fr.BuildResult) -> list[tuple[Drawing, dict[str, dict[str, tuple[int, int]]]]]:
    """Per drawing, each box's points by its head designation: `{head: {pin name: point}}`."""
    found = []
    for drawing in drawn_pages(result.model).values():
        heads = {t.owner: designation_line(t.text) for t in drawing.texts if t.kind == "TAG"}
        points = {
            heads[s.id]: {pin.removeprefix("x1."): at for at, pin in port_points(s, LIBRARY)}
            for s in drawing.symbols
            if s.key == "generic-box" and s.id in heads
        }
        found.append((drawing, points))
    return found


def touching(result: fr.BuildResult, plug: str = "-X1", header: str = "J1", pins: str = "1234", *, marks: bool = True) -> int:
    """The y of the shared edge: each of `pins` has one point of plug and header alike, and no wire ends there."""
    ((drawing, here),) = [(d, b) for d, b in boxes(result) if any(h.endswith(plug) for h in b) and any(h.endswith(header) for h in b)]
    near = next(b for h, b in here.items() if h.endswith(plug))
    far = next(b for h, b in here.items() if h.endswith(header))
    ends = {point for wire in drawing.wires for point in (wire.points[0], wire.points[-1])}
    met: set[tuple[int, int]] = set()
    for pin in pins:
        one = {near[pin], near[f"{pin}.mate"]} & {far[pin], far.get(f"{pin}.mate")}
        assert len(one) == 1, (pin, near, far)
        assert not one & ends, "a wire ends on the touching edge"
        met |= one
    assert not marks or not markers_in(drawing), "a reference stands on the plug's page"
    ((y),) = {y for _, y in met}
    return y
