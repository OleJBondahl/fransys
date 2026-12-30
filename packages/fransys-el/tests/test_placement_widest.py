"""The arrow's box (`marker_boxes_value`) is sized for the widest line the pages can print (R350)."""

import tempfile
from pathlib import Path
from typing import Any, NamedTuple, cast
lazy from collections.abc import Mapping

import fransys as fr
import pytest
from _factory import built
from _model_build_cover import CABINET_PAGES
from conventions_fixtures import TINTS, house
from fransys_el import build_fitted, lay_out_drawn, symbol_kit
from fransys_el.placement_ids import symbol_ids
from fransys_el.placement_markers import marker_boxes_value, tag_boxes_value
from fransys_el.placement_views import marker_boxes
from fransys_el.placement_widest import widest_line
from fransys_el.read_markers import drawn_marker
from fransys_el.scopes import drawing_scopes
from kit_instances import INSTANCES
from ring_cases import box_kit, channels_model

from electrical_symbols import LIBRARY, MARKER_FACING, MARKER_TURN_FACING, MARKER_TURNED, marker_symbol
from fransys_layout.core import LONE_KINDS, marker_reach
from fransys_layout.symbols import library_symbol, marker_rule
from fransys_model.derive import target_lines
from fransys_model.derive.drawing_text import marker_text
from fransys_model.layout import LinkMarker, layout_of
from fransys_model.vocab.tables import documents
lazy from fransys_layout.core import Box, Orientation


def _arrow(model, kit, unit) -> Mapping[Orientation, Box]:
    """The arrow's box at each orientation, as the core is passed it."""
    return marker_boxes_value(model, kit, (unit, LIBRARY, frozenset()), [], ())[0][None, "arrow"].drawn


def _width(count: int) -> int:
    model = channels_model(count)
    return _arrow(model, box_kit(model), None)["R0"].w


def test_the_page_has_the_digits_of_the_symbol_count_and_never_fewer_than_two() -> None:
    """R7455: under ten symbols the box already holds `#99-p99:...`; a hundred symbols widen it."""
    small, large = channels_model(1), channels_model(21)
    assert len(symbol_ids(small, box_kit(small))) < 10 <= len(symbol_ids(large, box_kit(large))) < 100
    assert _width(1) == _width(21) < _width(100)


def test_the_box_is_never_narrower_than_the_plain_marker() -> None:
    assert _width(1) >= 48


def _star_model(*, parent_lamps: int, own_document: bool = True):
    """A three-lamp unit, alone or inside a parent that draws `parent_lamps` lamps of its own."""

    class _Io(NamedTuple):
        lamp: object

    @fr.unit("demo-star", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def star(u: fr.Design) -> _Io:
        lamp, second, third = (u.device(f"P{n}", "DEMO-LAMP-24") for n in (2, 3, 4))
        fr.series(lamp.lamp[1], second.lamp[1], wire=("WH", 0.75))
        fr.series(lamp.lamp[1], third.lamp[1], wire=("WH", 0.75))
        fr.series(lamp.lamp[2], second.lamp[2], wire=("WH", 0.75))
        fr.series(lamp.lamp[2], third.lamp[2], wire=("WH", 0.75))
        return _Io(lamp)

    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    if own_document:
        d.add(star, "U1")
    for n in range(parent_lamps):
        first, second = d.device(f"P{100 + n}", "DEMO-LAMP-24"), d.device(f"P{200 + n}", "DEMO-LAMP-24")
        fr.series(first.lamp[1], second.lamp[1], wire=("WH", 0.75))
        fr.series(first.lamp[2], second.lamp[2], wire=("WH", 0.75))
    with tempfile.TemporaryDirectory() as tmp:
        cover = Path(tmp) / "cover.md"
        cover.write_text("# Star\n", encoding="utf-8")
        preset = CABINET_PAGES
        own = [fr.document("demo-star", "demo-star", pages=preset, cover=cover)] if own_document else []
        return built(d, *own, fr.document("cabinet", cabinet, pages=preset, cover=cover)).model


def _unit_fit(parent_lamps: int):
    model = _star_model(parent_lamps=parent_lamps)
    kit = box_kit(model)
    (unit,) = {s.of_unit for s in drawing_scopes(model, kit) if s.of_unit is not None}
    return _arrow(model, kit, unit), _arrow(model, kit, None)


def test_a_unit_built_alone_has_the_arrow_box_it_has_inside_its_parent() -> None:
    """The unit reads its own symbols and sheets only; the parent's lamps widen the parent's box."""
    alone, _ = _unit_fit(0)
    inside, parent = _unit_fit(50)
    assert alone == inside
    assert parent["R0"].w > inside["R0"].w


@pytest.mark.rule("REF-BOX-OWN-LENGTH")
def test_a_tag_box_of_a_multi_document_build_is_the_single_document_one() -> None:
    """Every end of a reference stands in one set that one document prints, so no tag prints a scope (R2066): a second document adds no width."""
    many, one = _star_model(parent_lamps=1), _star_model(parent_lamps=1, own_document=False)
    assert len(documents(many)) == 2
    assert len(documents(one)) == 1
    assert _arrow(many, box_kit(many), None) == _arrow(one, box_kit(one), None)


def _records(laid) -> list[Any]:
    return list(layout_of(laid, LinkMarker).values())


def _laid_markers(model, kit):
    conventions = house()
    kit, _, sets = build_fitted(model, kit, conventions, LIBRARY)
    laid, *_ = lay_out_drawn(model, kit, sets, conventions, LIBRARY)
    return laid, _records(laid)


def _body(rec, size):
    """The body box a marker of `rec`'s facing draws at `size`, and its orientation."""
    side = rec.facing.name
    along = side in MARKER_TURN_FACING
    orient = cast("Orientation", (MARKER_TURN_FACING if along else MARKER_FACING)[side])
    key = MARKER_TURNED if along else marker_symbol(rec.key[3])
    return marker_rule(library_symbol(LIBRARY, key), orient, size, LIBRARY, along=along)[1], orient


@pytest.mark.rule("REF-BOX-OWN-LENGTH")
def test_a_drawn_reference_is_the_box_of_its_own_text_inside_the_reserve(channels23) -> None:
    """R2175, R7455: tags of different texts draw different lengths, each inside the reserve; a stub of several lanes keeps their height."""
    laid = channels23[3]
    records = _records(laid)
    tags = [r for r in records if r.key[3] not in LONE_KINDS]
    assert tags
    lengths = set()
    for rec in tags:
        out = drawn_marker(laid, rec, LIBRARY, TINTS, None).outline
        assert out is not None
        reserve, _ = _body(rec, (rec.width, rec.height))
        own = marker_boxes(LIBRARY, marker_text(laid, None, rec))[cast("Orientation", MARKER_FACING[rec.facing.name])]
        want, _ = _body(rec, (own.w, own.h))
        assert (out.w, out.h) == (want.w, want.h)
        assert out.w <= reserve.w
        assert out.h <= reserve.h
        lengths.add(out.w + out.h)
    assert len(lengths) > 1
    model = INSTANCES["w07"]()
    laid, records = _laid_markers(model, symbol_kit(model, LIBRARY))
    stubs = [r for r in records if r.key[3] in LONE_KINDS]
    drawn = [drawn_marker(laid, rec, LIBRARY, TINTS, None).outline for rec in stubs]
    assert sorted(out.h for out in drawn if out) == [98] * 9 + [107]  # its text alone: the room is 10 higher, the far end's place line


def test_the_tag_tables_hold_the_lines_the_marker_rule_prints_and_n_widest_lines_of_box() -> None:
    """ANNEX-ONE-LOOP A3 (b): `tag_lines[k]` is `target_lines` over k other ends, `tag_table[n]` the box of n widest lines."""
    model = channels_model(1)
    kit = box_kit(model)
    lines, table = tag_boxes_value(model, kit, (None, LIBRARY), 6)
    assert lines == {k: len(target_lines(1, [str(i) for i in range(k)])) for k in range(1, 7)}
    assert [lines[k] for k in range(1, 7)] == [1, 2, 1, 1, 1, 1]
    wide = widest_line(model, kit, LIBRARY, None)
    assert set(table) == {1, 2}
    for n, boxes in table.items():
        assert boxes == marker_reach(marker_boxes(LIBRARY, "\n".join([wide] * n)), int(LIBRARY.grid.wire_pitch))
