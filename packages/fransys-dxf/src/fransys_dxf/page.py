"""One page SVG to DXF: a block per distinct drawn shape, an insert per drawn symbol.

It reads the SVG, so dashes, line widths, arc direction and baseline stay as the SVG's writer set them.
"""

import hashlib
import io
import math
import re
import xml.etree.ElementTree as ET
from collections import Counter
from typing import Any, NamedTuple
lazy from collections.abc import Iterator

import ezdxf
from ezdxf.enums import TextEntityAlignment
from ezdxf.lldxf.const import LWPOLYLINE_PLINEGEN, VALID_DXF_LINEWEIGHTS
lazy from ezdxf.document import Drawing
lazy from ezdxf.entities import BoundaryPaths, Text
lazy from ezdxf.layouts import BaseLayout

__all__ = ["page_dxf"]

_NS = "{http://www.w3.org/2000/svg}"
# text-anchor -> the DXF alignment, and the share of the line's width that lies before the anchor
_ANCHOR = {"start": (TextEntityAlignment.LEFT, 0.0), "middle": (TextEntityAlignment.CENTER, 0.5), "end": (TextEntityAlignment.RIGHT, 1.0)}
_MOVE = re.compile(r"translate\((\S+) (\S+)\)")
_HEX = re.compile(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})")
_NAMED = {"grey": "#808080", "gray": "#808080"}  # the colour names a page is drawn in
_LAYERS = {"wire": "WIRES", "outline": "FRAMES"}  # the group classes that are plain lines, never a block


class DxfError(ValueError):
    """A part of a page SVG the DXF writer does not know."""


class _Leaf(NamedTuple):
    """One drawn element: the translate on its numbers, its pen, and the nearest group with an id."""

    element: ET.Element
    at: tuple[float, float]
    stroke: str | None
    group: ET.Element | None
    origin: tuple[float, float]  # the translate of `group`

    @property
    def tag(self) -> str:
        return self.element.tag.removeprefix(_NS)

    @property
    def content(self) -> str:
        return "".join(self.element.itertext())

    def point(self, x: float = 0.0, y: float = 0.0) -> tuple[float, float]:
        """`x`, `y` of the SVG as a DXF point: y points up."""
        return round(self.at[0] + x, 4), round(-(self.at[1] + y), 4)

    def number(self, name: str) -> float:
        return float(self.element.attrib[name])

    def within(self, origin: tuple[float, float]) -> _Leaf:
        """This leaf in the coordinates of a block whose insert stands at `origin`."""
        return self._replace(at=(self.at[0] - origin[0], self.at[1] - origin[1]))


def _moved(group: ET.Element, at: tuple[float, float]) -> tuple[float, float]:
    transform = group.get("transform", "translate(0 0)")
    found = _MOVE.fullmatch(transform)
    if not found:
        msg = f"SVG transform {transform!r} is not a translate"
        raise DxfError(msg)
    return at[0] + float(found[1]), at[1] + float(found[2])


def _leaves(parent: ET.Element, inside: _Leaf) -> Iterator[_Leaf]:
    for child in parent:
        tag = child.tag.removeprefix(_NS)
        if tag == "g":
            below = inside._replace(at=_moved(child, inside.at), stroke=child.get("stroke", inside.stroke))
            yield from _leaves(child, below._replace(group=child, origin=below.at) if child.get("id") else below)
        elif tag == "text" or tag in _ADD:
            yield inside._replace(element=child)
        elif tag != "title":  # a <title> is a symbol's hover text, drawn nowhere
            msg = f"SVG element <{tag}> is not known to the DXF writer"
            raise DxfError(msg)


def _colour(value: str | None) -> dict[str, int]:
    """The DXF colour of an SVG paint; black and none keep the layer's own."""
    if value in (None, "none", "#000"):
        return {}
    found = _HEX.fullmatch(_NAMED.get(value, value))
    if not found:
        msg = f"colour {value!r} is not known to the DXF writer: set it as #rrggbb"
        raise DxfError(msg)
    digits = found[1] if len(found[1]) > len("rgb") else "".join(2 * digit for digit in found[1])
    return {"true_color": int(digits, 16)}


def _pen(doc: Drawing, leaf: _Leaf, layer: str) -> dict[str, Any]:
    width = round(leaf.number("stroke-width") * 100)  # DXF counts line widths in 1/100 mm, and knows fixed steps
    pen = {"layer": layer, "lineweight": next(valid for valid in VALID_DXF_LINEWEIGHTS if valid >= width)}
    dashes = leaf.element.get("stroke-dasharray")
    if dashes:
        name = "DASH_" + dashes.replace(" ", "_")
        if name not in doc.linetypes:
            lengths = [float(n) for n in dashes.split()]
            doc.linetypes.add(name, pattern=[sum(lengths), *(-n if i % 2 else n for i, n in enumerate(lengths))])
        pen["linetype"] = name
    return pen | _colour(leaf.stroke)


def _fill(leaf: _Leaf, space: BaseLayout, layer: str) -> BoundaryPaths | None:
    """The paths of a new solid hatch in the leaf's fill colour, or None for an unfilled shape."""
    fill = leaf.element.get("fill", "none")
    if fill == "none":
        return None
    return space.add_hatch(dxfattribs={"layer": layer} | _colour(fill)).paths


def _line(doc: Drawing, leaf: _Leaf, space: BaseLayout, layer: str) -> None:
    start = leaf.point(leaf.number("x1"), leaf.number("y1"))
    end = leaf.point(leaf.number("x2"), leaf.number("y2"))
    space.add_line(start, end, dxfattribs=_pen(doc, leaf, layer))


def _circle(doc: Drawing, leaf: _Leaf, space: BaseLayout, layer: str) -> None:
    centre, radius = leaf.point(leaf.number("cx"), leaf.number("cy")), leaf.number("r")
    paths = _fill(leaf, space, layer)
    if paths is not None:
        paths.add_edge_path().add_arc(centre, radius, 0, 360)
    space.add_circle(centre, radius, dxfattribs=_pen(doc, leaf, layer))


def _bulge(start: tuple[float, float], end: tuple[float, float], radius: float, *, large: bool, sweep: bool) -> float:
    """The tangent of a quarter of the arc's angle, by square root alone: the same number on every CPU."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    half = math.sqrt(dx * dx + dy * dy) / 2
    rest = math.sqrt(max(0.0, radius * radius - half * half))
    sagitta = radius + rest if large else radius - rest
    return round(sagitta / half * (-1 if sweep else 1), 6)


def _arcs(leaf: _Leaf) -> list[tuple[float, float, float]]:
    """The `(x, y, bulge)` points of a path of circular arcs, `M x y` then `A r r 0 large sweep x y`."""
    d = leaf.element.attrib["d"]
    words = d.split()
    if words[0] != "M" or len(words[3:]) % 8 or set(words[3::8]) != {"A"}:
        msg = f"SVG path {d!r} is not made of circular arcs"
        raise DxfError(msg)
    ends, bulges = [leaf.point(float(words[1]), float(words[2]))], []
    for at in range(3, len(words), 8):
        _, radius, _, _, large, sweep, x, y = words[at : at + 8]
        ends.append(leaf.point(float(x), float(y)))
        bulges.append(_bulge(ends[-2], ends[-1], float(radius), large=large == "1", sweep=sweep == "1"))
    return [(*end, bulge) for end, bulge in zip(ends, [*bulges, 0.0], strict=True)]


def _polyline(doc: Drawing, leaf: _Leaf, space: BaseLayout, layer: str) -> None:
    if leaf.tag == "path":
        points = _arcs(leaf)
    else:
        pairs = (pair.split(",") for pair in leaf.element.attrib["points"].split())
        points = [(*leaf.point(float(x), float(y)), 0.0) for x, y in pairs]
    paths = _fill(leaf, space, layer)
    if paths is not None:
        paths.add_polyline_path([(x, y) for x, y, _ in points], is_closed=True)
    pen = _pen(doc, leaf, layer)
    line = space.add_lwpolyline(points, format="xyb", close=leaf.tag == "polygon", dxfattribs=pen)
    if "linetype" in pen:
        line.dxf.flags |= LWPOLYLINE_PLINEGEN  # a dash pattern runs on past each corner, as in SVG


_ADD = {"line": _line, "circle": _circle, "polyline": _polyline, "polygon": _polyline, "path": _polyline}


class _Page(NamedTuple):
    doc: Drawing
    cap_ratio: float

    def style(self, leaf: _Leaf) -> str:
        """The text style of the leaf's font, by the family the SVG names: a CAD picks the TrueType face by it."""
        family = leaf.element.attrib["font-family"]
        bold = leaf.element.get("font-weight") == "bold"
        name = f"{family} Bold" if bold else family
        if name not in self.doc.styles:
            self.doc.styles.add(name, font="").set_extended_font_data(family, bold=bold)  # no file: the family names it
        return name

    def look(self, leaf: _Leaf, layer: str) -> dict[str, Any]:
        element = leaf.element
        turn = element.get("transform")
        if turn not in (None, f"rotate(-90 {element.get('x')} {element.get('y')})"):
            msg = f"SVG text transform {turn!r} is not a quarter turn about its point"
            raise DxfError(msg)
        height = round(leaf.number("font-size") * self.cap_ratio, 4)
        look = {"layer": layer, "height": height, "rotation": 90 if turn else 0, "style": self.style(leaf)}
        return look | _colour(element.get("fill"))

    def place(self, text: Text, leaf: _Leaf) -> None:  # an ATTDEF and an ATTRIB are each a Text
        x, y = leaf.point(leaf.number("x"), leaf.number("y"))
        align, share = _ANCHOR[leaf.element.get("text-anchor", "start")]
        length = leaf.element.get("textLength")
        if length is None:
            text.set_placement((x, y), align=align)
            return
        # the SVG stretches the line to `textLength`; DXF's FIT does so between the line's two ends, in any CAD font
        dx, dy = (0.0, float(length)) if leaf.element.get("transform") else (float(length), 0.0)
        start = round(x - share * dx, 4), round(y - share * dy, 4)
        text.set_placement(start, (round(start[0] + dx, 4), round(start[1] + dy, 4)), align=TextEntityAlignment.FIT)

    def draw(self, leaf: _Leaf, space: BaseLayout, layer: str) -> None:
        if leaf.tag == "text":
            self.place(space.add_text(leaf.content, dxfattribs=self.look(leaf, layer)), leaf)
        else:
            _ADD[leaf.tag](self.doc, leaf, space, layer)

    def insert(self, members: list[_Leaf], owned: list[_Leaf]) -> None:
        """One symbol: the block of its shape, and each of its printed lines as an attribute."""
        origin = members[0].origin
        drawn = [m for m in members if "textLength" not in m.element.attrib]  # shapes and the symbol's own text
        slots = [m for m in members if "textLength" in m.element.attrib]
        lines = [*_named(owned), *((f"S{n}", slot) for n, slot in enumerate(slots, 1))]
        name = _block_name(members[0], drawn, [tag for tag, _ in lines])
        if name not in self.doc.blocks:
            block = self.doc.blocks.new(name)
            for leaf in drawn:
                self.draw(leaf.within(origin), block, "0")
            for tag, leaf in lines:  # where this symbol has it, so a CAD attribute resync keeps it there
                self.place(block.add_attdef(tag, dxfattribs=self.look(leaf, "0")), leaf.within(origin))
        at = (round(origin[0], 4), round(-origin[1], 4))
        insert = self.doc.modelspace().add_blockref(name, at, dxfattribs={"layer": "SYMBOLS"})
        for tag, leaf in lines:
            self.place(insert.add_attrib(tag, leaf.content, dxfattribs=self.look(leaf, "SYMBOLS")), leaf)

    def walk(self, root: ET.Element) -> None:
        free, groups = [], {}
        for leaf in _leaves(root, _Leaf(root, (0.0, 0.0), None, None, (0.0, 0.0))):
            (free if leaf.group is None else groups.setdefault(leaf.group, [])).append(leaf)
        # a symbol is a group that holds a shape: a group of text alone, a wire's mark, is plain text
        symbols = {
            group.get("id"): members
            for group, members in groups.items()
            if group.get("class") not in _LAYERS and any(m.tag != "text" for m in members)
        }
        owned = {ident: [t for t in free if t.element.get("data-owner") == ident] for ident in symbols}
        space = self.doc.modelspace()
        for group, members in groups.items():
            if group.get("id") in symbols:
                self.insert(members, owned[group.get("id")])
            else:
                for leaf in members:
                    self.draw(leaf, space, _LAYERS.get(group.get("class", ""), "TEXTS"))
        for leaf in free:
            if leaf.element.get("data-owner") not in symbols:
                self.draw(leaf, space, "TEXTS")


def _named(owned: list[_Leaf]) -> Iterator[tuple[str, _Leaf]]:
    """A symbol's own lines by their kind, in SVG order: `TAG`, `TAG2`, `WHERE`."""
    seen: Counter[str] = Counter()
    for leaf in owned:
        kind = leaf.element.attrib["class"]
        seen[kind] += 1
        yield f"{kind}{seen[kind] if seen[kind] > 1 else ''}", leaf


def _block_name(first: _Leaf, drawn: list[_Leaf], tags: list[str]) -> str:
    """The group's class and a hash of what the block holds: the shapes, their pen and the attribute names."""
    shapes = [(ET.tostring(m.element, encoding="unicode").strip(), m.stroke, m.within(first.origin).at) for m in drawn]
    group = "symbol" if first.group is None else first.group.get("class", "symbol")
    return f"{group}-{hashlib.sha256(repr((shapes, tags)).encode()).hexdigest()[:8]}"


def page_dxf(svg: str, cap_ratio: float) -> bytes:
    """The DXF of one page SVG, in mm; `cap_ratio` is the font's cap height over its em.

    Raises ValueError for an element, transform or colour it does not know: nothing is left out.
    """
    root = ET.fromstring(svg)  # noqa: S314 - the SVG is the build's own
    kept = ezdxf.options.write_fixed_meta_data_for_testing
    ezdxf.options.write_fixed_meta_data_for_testing = True  # no time and no GUID: equal bytes each run
    try:
        doc = ezdxf.new("R2018", units=4)
        for layer in ("SYMBOLS", "WIRES", "FRAMES", "TEXTS"):
            doc.layers.add(layer)
        _Page(doc, cap_ratio).walk(root)
        for entity in doc.entitydb.values():  # ezdxf adds CLASS records in set order, which differs from
            doc.classes.add_class(entity.dxftype())  # run to run: add them first, in the order they were made
        stream = io.StringIO()
        doc.write(stream)
    finally:
        ezdxf.options.write_fixed_meta_data_for_testing = kept
    return doc.encode(stream.getvalue())
