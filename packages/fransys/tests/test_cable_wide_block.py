"""A lone cable's block wider than its page body is drawn in near-equal parts (CABLE-DRAWING)."""

from typing import cast
lazy from collections.abc import Mapping

import fransys as fr
import fransys_parts
import pytest
from _model_build_cover import _COVER, SYSTEM_PAGES
from fransys.pipeline import _cable_room
from fransys_author.design import Design

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_cables
from fransys_model.kernel import merge

_PART = 'schema = 2\n[part]\nmpn = "{mpn}"\nmanufacturer = "Demo"\ndescription = "d"\ncategory = "{category}"\nclass_code = "{code}"\n'


def _library(root, cores, pairs):
    """An invented library with one `cores`-core cable, `pairs` of them twisted."""
    (root / "parts").mkdir(parents=True)
    (root / "library.toml").write_text('schema = 2\nname = "wide"\nversion = "0.1.0"\ndescription = "d"\n')
    colours = ", ".join(f'"BK{n}"' for n in range(1, cores + 1))
    twisted = "".join(f"{{ cores = [{2 * n + 1}, {2 * n + 2}] }}, " for n in range(pairs))
    (root / "parts" / "cable.toml").write_text(
        _PART.format(mpn="WIDE-CABLE", category="cable", code="W")
        + f'[cable_product]\ncore_count = {cores}\ncore_colours = [{colours}]\ncross_section_mm2 = "0.5"\nshielded = false\npairs = [{twisted}]\n'
    )
    pins = "".join(f'{{ name = "{n}", role = "generic" }}, ' for n in range(1, 51))
    (root / "parts" / "conn.toml").write_text(
        _PART.format(mpn="WIDE-CONN", category="connector", code="X")
        + f'[[function]]\nname = "x1"\nkind = "connector"\nports = [{pins}]\n[function.connector]\nstyle = "d"\npoles = 50\ngender = "male"\n'
    )
    return fransys_parts.load_path(root)


def _block(tmp_path, cores, *, pairs=0, reverse=False, connector=False):
    """The one block of `-W1` from strip `-X1` to strip `-X2` or the 50-pin `-J1`, after a clean check."""
    parts = merge(fr.parts("demo_parts"), _library(tmp_path / "lib", cores, pairs))
    d = Design(parts)
    d.project(title="Wide cable", number="DEMO-9", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-10-07", text="First issue", created="XX")
    group = d.group("SUP", "Supply")
    near, far = d.strip("X1"), d.strip("X2")
    tops = [near.terminal("DEMO-TB-2.5", group=group).outer for _ in range(cores)]
    if connector:
        plug = d.item("WIDE-CONN", designation="J1", group=group)
        bottoms = [plug[n] for n in range(1, cores + 1)]
    else:
        bottoms = [far.terminal("DEMO-TB-2.5", group=group).outer for _ in range(cores)]
    cable = d.cable("WIDE-CABLE", designation="W1", length_mm=1000)
    for n, (top, bottom) in enumerate(zip(tops, bottoms[::-1] if reverse else bottoms, strict=True), start=1):
        cable.core(n, top, bottom)
    built = fr.build(parts, d.draft(), fr.document("system", None, pages=SYSTEM_PAGES, cover=_COVER))
    assert [f.message for f in fr.check(built) if f.severity.name != "INFO"] == []
    room = _cable_room(built.model, cast("Mapping[str, float]", built.settings.pdf))
    (block,) = lay_out_cables(built.model, LIBRARY, room)[0].blocks.values()
    assert block.width <= room
    return block


def _sizes(block):
    """The cores drawn in each cable box, top to bottom; every core is drawn once."""
    assert len({wire.conductor for wire in block.wires}) == len(block.wires)
    return [sum(part.box.y < wire.text_y < part.box.y + part.box.h for wire in block.wires) for part in block.boxes]


@pytest.mark.parametrize(("cores", "sizes"), [(40, [40]), (41, [21, 20]), (100, [34, 34, 32])])
def test_a_wide_block_is_cut_into_the_fewest_near_equal_parts(tmp_path, cores, sizes):
    block = _block(tmp_path, cores)
    assert _sizes(block) == sizes
    assert len({part.heading for part in block.boxes}) == 1


def test_a_reversed_wide_block_is_cut_the_same(tmp_path):
    assert _sizes(_block(tmp_path, 100, reverse=True)) == [34, 34, 32]


def test_a_pair_is_never_cut(tmp_path):
    block = _block(tmp_path, 41, pairs=20)
    assert _sizes(block) == [20, 21]
    assert len(block.brackets) == 20
    for bracket in block.brackets:
        ends = {bracket.run[0].x, bracket.run[-1].x}
        assert len([w for w in block.wires if w.text_x in ends and abs(w.text_y - bracket.label_y) < block.boxes[0].box.h]) == 2


def test_a_connector_with_more_pins_than_the_page_holds_draws_every_pin_once(tmp_path):
    block = _block(tmp_path, 4, connector=True)
    cells = [cell.marking for end in block.ends if end.label == "-J1" for cell in end.cells]
    assert sorted(cells, key=int) == [str(n) for n in range(1, 51)]
    assert _sizes(block) == [4]
