"""A paired cable with spare cores through the facade: the block SVG's printed marks (CC6, CC10).

One strip `X1` and a motor `M1` joined by `W1` of a 2x2x0.75 part with a screen per pair.
Cores 1 and 2 (pair P1) are wired, cores 3 and 4 (pair P2) are spares parked on `X1`, the two screens land on `X1` too.
"""

from dataclasses import replace

import fransys as fr
from _factory import built
from fransys.colours import BU
from fransys_render import cable_blocks

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_cables


def _model():
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 8)
    h1 = d.device("H1", "DEMO-LAMP-24")
    w1 = d.cable("W1", "DEMO-CBL-2X2X0.75-SP", length_m=25)
    w1.core(1, x1[1], h1.lamp[1])
    w1.core(2, x1[2], h1.lamp[2])
    w1.spare(3, at=x1[7])
    w1.spare(4, at=x1[4])
    w1.spare()
    return built(d).model


def _open_wires(model):
    return [w for b in lay_out_cables(model, LIBRARY)[0].blocks.values() for w in b.wires if w.open]


def _svg() -> str:
    (svg,) = dict(cable_blocks(_model(), lay_out_cables(_model(), LIBRARY)[0], LIBRARY, ink="black")).values()
    return svg


def test_the_block_writes_one_open_core_wire_per_spare_core():
    assert len(_open_wires(_model())) == 2


def test_a_pair_is_bracketed_and_labelled_and_a_spare_is_marked():
    """Probe: `block_brackets` returns `()`: no "P1" or "P2" text, this test fails."""
    svg = _svg()
    assert ">P1<" in svg
    assert ">P2<" in svg
    assert "spare" in svg


def test_the_heading_names_the_pairs():
    assert "2x2x0.75, screened pairs, 25000 mm" in _svg()


def test_a_cable_with_no_open_core_writes_no_open_core_wire():
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    h1 = d.device("H1", "DEMO-LAMP-24")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5", length_m=5)
    w1.core(1, x1[1], h1.lamp[1])
    w1.core(2, x1[2], h1.lamp[2])
    model = built(d).model
    cables = lay_out_cables(model, LIBRARY)[0]
    assert not _open_wires(model)
    assert ">spare<" not in dict(cable_blocks(model, cables, LIBRARY, ink="black")).popitem()[1]


def test_a_stub_stands_one_grid_unit_long_and_clear_of_the_tracks():
    """Every open wire has a run of one grid unit or a routed lower run, none of zero length."""
    for wire in _open_wires(_model()):
        stubs = [run for run in (wire.run_a, wire.run_b) if run]
        assert len(stubs) == 2
        for run in stubs:
            assert len({p.x for p in run}) == 1
            assert abs(run[-1].y - run[0].y) > 0


def test_a_bracket_is_placed_by_layout_over_its_two_cores_texts():
    """Probe: `place_brackets` puts the line at the tick's y: line and tick coincide and this test fails."""
    cables, _ = lay_out_cables(_model(), LIBRARY)
    (block,) = cables.blocks.values()
    top = block.boxes[0].box.y
    xs = {w.conductor: w.text_x for w in block.wires}
    assert [b.label for b in block.brackets] == ["P1", "P2"]
    for bracket in block.brackets:
        tick_a, line_a, line_b, tick_b = bracket.run
        assert top < bracket.label_y < line_a.y == line_b.y < tick_a.y == tick_b.y
        assert {line_a.x, line_b.x} <= set(xs.values())


def _linked_pair_model():
    """Cores 1, 2 and 4 close an odd ring, so core 4 is a row link whose text stands at an odd x beside core 3's."""
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 8)
    h1, h2, h3 = (d.device(name, "DEMO-LAMP-24") for name in ("H1", "H2", "H3"))
    w1 = d.cable("W1A", "DEMO-CBL-2X2X0.75-SP", length_m=25)
    w1.core(1, x1[1], h1.lamp[1])
    w1.core(2, h1.lamp[2], h2.lamp[1])
    w1.core(3, x1[3], h3.lamp[1])
    w1.core(4, h2.lamp[2], x1[2])
    fr.series(h3.lamp[2], x1[5], wire=(BU, 0.75))
    return built(d).model


def test_a_bracket_label_stands_at_the_exact_middle_of_its_two_cores_texts_even_when_a_link_makes_it_a_half_unit():
    """Probe: `label_x` is `(a + b) // 2`: the odd sum loses its half unit and this test fails (R4261)."""
    cables, _ = lay_out_cables(_linked_pair_model(), LIBRARY)
    (block,) = cables.blocks.values()
    sums = [bracket.run[0].x + bracket.run[3].x for bracket in block.brackets]
    assert any(total % 2 for total in sums)
    assert [bracket.label_x * 2 for bracket in block.brackets] == sums


def test_render_draws_the_brackets_layout_places():
    """Probe: render reads the brackets from the model again: the swapped labels draw as before and this test fails."""
    model = _model()
    cables = lay_out_cables(model, LIBRARY)[0]
    ((key, block),) = cables.blocks.items()
    p1, p2 = block.brackets
    swapped = replace(block, brackets=(replace(p1, label=p2.label), replace(p2, label=p1.label)))
    (svg,) = dict(cable_blocks(model, cables, LIBRARY, ink="black")).values()
    (moved,) = dict(cable_blocks(model, replace(cables, blocks=frozendict({key: swapped})), LIBRARY, ink="black")).values()
    assert svg.index(">P1<") < svg.index(">P2<")
    assert moved.index(">P2<") < moved.index(">P1<")
