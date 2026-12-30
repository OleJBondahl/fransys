"""The page Drawings a built result's core layout drew: one door for the tests (DEL-4 R237).

A test that needs a drawn fact (symbol, wire, text, outline, marker) calls `drawn_pages(model)`.
The test door notes each build it tells (`note`): its `drawings` stand under its model digest, so a test reads them after later builds.
"""

from dataclasses import replace
from typing import TYPE_CHECKING, Any
lazy from collections.abc import Mapping

from fransys_el import draw_layout

from electrical_symbols import MARKER_SLOT, MARKER_TURNED, marker_symbol
lazy from fransys_layout.drawing import Drawing, DrawnSymbol, DrawnText
lazy from fransys_model.derive import box_pin_text
lazy from fransys_model.vocab.tables import functions, items, terminals

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model

__all__ = [
    "box_of",
    "box_pin_rows",
    "box_pin_texts",
    "designation_line",
    "drawn_pages",
    "lanes_as_trunk",
    "markers_in",
    "note",
    "printed_by",
    "reads_tag",
    "ref_texts",
    "tag_texts",
]

RUN_TAG_REACH = 16  # G: a run's tag may stand this far right of the first point of its run (a tag above or below it)

_NOTED: dict[str, Mapping[Id[Any], Drawing]] = {}


def note(result: Any) -> None:
    """Keep RESULT's drawings under its model's digest (a build the factory loaded ran in no process here)."""
    _NOTED.pop(result.model.digest, None)
    _NOTED[result.model.digest] = result.drawings


def drawn_pages(model: Model) -> Mapping[Id[Any], Drawing]:
    """The page Drawings `fransys.build` made for `model`; LookupError if it never built it."""
    try:
        return _NOTED[model.digest]
    except KeyError:
        msg = "no drawings for this model: only a model `fransys.build` laid out has them"
        raise LookupError(msg) from None


_MARKER_KEYS = frozenset({marker_symbol("tag"), MARKER_TURNED})


def markers_in(drawing: Drawing) -> list[DrawnSymbol]:
    """The reference markers and stubs of a page: its symbols of a marker key (layout-0444)."""
    return [s for s in drawing.symbols if s.key in _MARKER_KEYS]


def ref_texts(marker: DrawnSymbol) -> list[str]:
    """The reference text of a marker symbol: the values of its `ref` slot."""
    return [value for slot, value in marker.slots if slot == MARKER_SLOT]


def _nearest(sym: DrawnSymbol, texts: list[DrawnText]) -> DrawnText | None:
    """The TAG text nearest `sym`'s origin."""
    return min(texts, key=lambda t: abs(sym.x - t.box.x) + abs(sym.y - t.box.y), default=None)


def tag_texts(drawing: Drawing, designation: str) -> list[DrawnText]:
    """The TAG texts that print `designation`: the whole text, or for a strip terminal (`-X1:2`) its point `2` under the run tag `-X1`.

    A point belongs to the run tag nearest it among those that stand left of it (or within `RUN_TAG_REACH` right of it).
    """
    tags = [t for t in drawing.texts if t.kind == "TAG"]
    ids = {s.id for s in drawing.symbols}
    runs = [t for t in tags if t.owner not in ids]  # a run's strip tag is owned by its strip, no symbol (N3)
    strip, _, point = designation.partition(":")

    def run_of(text: DrawnText) -> DrawnText | None:
        left = [r for r in runs if r.box.x <= text.box.x + RUN_TAG_REACH]
        return min(left, key=lambda r: abs(text.box.x - r.box.x) + abs(text.box.y - r.box.y), default=None)

    return [t for t in tags if designation_line(t.text) == designation] + [
        t for t in tags if point and t.owner in ids and designation_line(t.text) == point and getattr(run_of(t), "text", None) == strip
    ]


def reads_tag(sym: DrawnSymbol, drawing: Drawing, tag: str) -> bool:
    """Whether `sym` prints `tag`: its nearest TAG text reads it, or (a strip terminal `-X1:2`) its own point text stands under the run tag `-X1`."""
    near = _nearest(sym, [t for t in drawing.texts if t.kind == "TAG" and t.text[:2] == tag[:2]])
    return (near is not None and designation_line(near.text) == tag) or any(t.owner == sym.id for t in tag_texts(drawing, tag))


def designation_line(text: str) -> str:
    """The designation a TAG text prints: its first line, the head lines after it being `tag_lines` (tests/test_box_head_lines.py)."""
    return text.split("\n", 1)[0]


def box_of(model: Model, designation: str) -> DrawnSymbol:
    """The one generic box whose head prints `designation` (R5325); ValueError if none or several."""
    (box,) = (
        s
        for d in drawn_pages(model).values()
        for s in d.symbols
        if s.key == "generic-box" and any(t.owner == s.id and t.kind == "TAG" and designation_line(t.text) == designation for t in d.texts)
    )
    return box


def box_pin_texts(model: Model, designation: str) -> list[str]:
    """The pin text of every row the box headed `designation` draws, sorted: a box names its pin rows in its slots, never in a TAG text (R5325)."""
    heads = {t.owner for d in drawn_pages(model).values() for t in d.texts if t.kind == "TAG" and designation_line(t.text) == designation}
    return sorted(value for d in drawn_pages(model).values() for s in d.symbols if s.id in heads for _, value in s.slots)


def box_pin_rows(model: Model, tag: str) -> list[str]:
    """The pin text `derive.box_pin_text` gives every port of the items tagged `tag`, sorted: the rows a box of that item must draw."""
    tags = {i.id: i.tag.text if i.tag else None for i in items(model).values()}
    return sorted(box_pin_text(model, p.id) for p in terminals(model).values() if tags[functions(model)[p.function].item] == tag)


def printed_by(model: Model, key: str) -> list[tuple[str, ...]]:
    """The marking texts of each drawn symbol of `key`, read from the pages; `()` for a symbol that prints none (R5530)."""
    return [tuple(t for slot, t in s.slots if slot.startswith("marking.")) for d in drawn_pages(model).values() for s in d.symbols if s.key == key]


def lanes_as_trunk(patch: Any) -> None:
    """Style each bundle lane "trunk" in the builds after PATCH, so a test tells it on the page: the product draws every wire alike (WIRE-PEN)."""
    real = draw_layout._wires

    def marked(wires: Any, *rest: Any) -> Any:
        wires = tuple(wires)
        return [(page, d if w.lane is None else replace(d, style="trunk")) for w, (page, d) in zip(wires, real(wires, *rest), strict=True)]

    patch.setattr(draw_layout, "_wires", marked)
