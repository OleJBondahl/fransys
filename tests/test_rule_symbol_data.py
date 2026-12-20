"""SYMDEF-DATA and LIBRARY-SYMBOL: whole-class tests over every library symbol and every drawn thing of the demo skid."""

import pytest
import symdef
from _factory import built
from fransys_el import style, symbol_kit, unknown_symbols
from fransys_el.symbol_kit import _raw_choices, _scope, drawn_functions
from fransys_render.draw import _built as render_built
from test_build_drawings import _skid_drafts
from test_one_home import gate
lazy import fransys as fr

from electrical_symbols import GENERIC_BOX_KEY, LIBRARY
from fransys_layout.drawing import port_points

KEYS = sorted(LIBRARY.symbols)


@pytest.fixture(scope="module")
def skid() -> fr.BuildResult:
    return built(*_skid_drafts())


@pytest.mark.rule("SYMDEF-DATA")
@pytest.mark.parametrize("key", KEYS)
def test_every_library_symbol_has_a_body_a_keep_out_around_it_and_its_declared_ports(key: str) -> None:
    symbol = LIBRARY.get(key)
    measured = symdef.measure(symbol, symdef.Orientation.R0, LIBRARY)
    body, keep = measured.body, measured.keepout
    assert (keep.min.x, keep.min.y) <= (body.min.x, body.min.y), key
    assert (keep.max.x, keep.max.y) >= (body.max.x, body.max.y), key
    assert set(measured.ports) == {port.id for port in symbol.ports}, key


@pytest.mark.rule("SYMDEF-DATA")
def test_the_symbol_render_draws_is_the_one_layout_measured_on_every_page_of_the_skid(skid: fr.BuildResult) -> None:
    render_style = style(LIBRARY, muted="grey")
    seen = 0
    for drawing in skid.drawings.values():
        for drawn in drawing.symbols:
            laid = {port: point for point, port in port_points(drawn, LIBRARY)}
            drawn_ports = symdef.measure(render_built(drawn, LIBRARY, render_style), symdef.Orientation.R0, LIBRARY).ports.values()
            assert laid == {p.id: (drawn.x + p.x, drawn.y + p.y) for p in drawn_ports}, drawn.id
            seen += 1
    assert seen > 100


@pytest.mark.rule("SYMDEF-DATA")
def test_render_draws_no_svg_element_of_its_own() -> None:
    assert gate("render_svg_literals", done=True) == []


@pytest.mark.rule("LIBRARY-SYMBOL")
@pytest.mark.parametrize("key", KEYS)
def test_every_library_symbol_names_its_iec_60617_entry(key: str) -> None:
    reference = LIBRARY.get(key).reference
    assert reference is not None, key
    assert (reference.standard, bool(reference.number)) == ("IEC 60617", True), key


@pytest.mark.rule("LIBRARY-SYMBOL")
def test_a_function_is_a_box_only_when_the_table_names_no_known_key(skid: fr.BuildResult) -> None:
    model = skid.model
    order, table = _scope(model)
    raw = _raw_choices(model, order, table)
    picks = symbol_kit(model, LIBRARY)
    box_picks = [(k, pick) for k, pick in picks.items() if pick.key == GENERIC_BOX_KEY]
    boxed = {k for k, _ in box_picks} | {m for _, pick in box_picks for m in pick.members}
    unknown = set(unknown_symbols(model, LIBRARY))
    keyed = {f for f, (key, _) in raw.items() if key is not None and f not in unknown}
    assert keyed
    assert keyed.isdisjoint(boxed), "a function the table gives a library key is drawn as a box"
    unkeyed = [f for f in drawn_functions(model) if f not in keyed]
    assert unkeyed
    assert all(f in boxed for f in unkeyed), "a function with no known table key is drawn as a box"
