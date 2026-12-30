"""Cable drawings through the facade.

One SYSTEM document, one drawable top-level two-end cable `W1` (a strip to a motor, `demo_parts`).
The model is built once per variant and the good one is written once, shared by the tests.
"""

import functools

import fransys as fr
import pytest
from _factory import folded
from _model_build_cover import _COVER, SYSTEM_PAGES
from fransys_author.design import Design


def _design(*, extra=None):
    """A strip `X1` and a motor `M1` joined by `W1`; `extra` adds `W2`.

    `extra="loop"`: W2 joins two strip terminals (a cable of row links).
    """
    parts = fr.parts("demo_parts")
    d = Design(parts)
    d.project(title="Cable drawings", number="DEMO-5", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-10-07", text="First issue", created="XX")
    loc = d.location("C1", "Demo cabinet")
    grp = d.group("SUP", "Supply")
    strip = d.strip("X1", at=loc)
    terminals = [strip.terminal("DEMO-TB-2.5", group=grp) for _ in range(4)]
    motor = d.item("DEMO-MOTOR-4KW", designation="M1", at=loc, group=grp)
    cable = d.cable("DEMO-CBL-4G1.5", designation="W1", length_mm=5000)
    cable.core(1, terminals[0].outer, motor.U)
    cable.core(2, terminals[1].outer, motor.V)
    if extra == "loop":
        second = d.cable("DEMO-CBL-4G1.5", designation="W2", length_mm=500)
        second.core(1, terminals[2].outer, terminals[3].outer)
    return parts, d.draft()


@folded
def _built(variant: str):
    kwargs = {
        "good": {},
        "loop": {"extra": "loop"},
    }[variant]
    parts, draft = _design(**kwargs)
    return fr.build(parts, draft, fr.document("system", None, pages=SYSTEM_PAGES, cover=_COVER))


def _write_good(work):
    return fr.write(_built("good"), work / "out", intermediates=work / "inter"), work / "inter"


@pytest.fixture(scope="module")
def good_written(tmp_path_factory):
    """The good model's write, run once on first call inside a test: `(out files, inter dir)`.

    Called in the test body, so a probe that breaks the write fails the test, not the fixture.
    """
    return functools.cache(lambda: _write_good(tmp_path_factory.mktemp("good")))


def test_write_embeds_the_cable_block_svg_in_the_typst_source(good_written):
    """Facade half: the SYSTEM `.typ` holds the block as an SVG image, not a table.

    Probe: `_draw_svgs` without `fransys_render.cable_blocks` (no block SVG, the pdf check then
    errors).
    """
    paths, inter = good_written()
    assert any(p.suffix == ".pdf" for p in paths)
    sources = [p.read_text(encoding="utf-8") for p in sorted(inter.glob("*.typ"))]
    assert len(sources) == 1
    assert "image(bytes(" in sources[0]
    # The cable block, the SYSTEM block diagram sheet and the schematic page of the top-level set (R2368): one SVG each.
    assert sources[0].count("#image(bytes(") == 2
    assert sources[0].count("let art = image(bytes(") == 1
    assert "-W1, 5000 mm" in sources[0]  # the block's heading, inside the SVG literal
    assert sources[0].count('strong(text("Core"))') == 1  # the core list page's one header cell, not the old core table in the block


def test_write_draws_a_cable_of_row_links(tmp_path):
    """Facade half: W2, both core ends on one strip, draws.

    Probe: the engine's `drawable` predicate refusing a cable of row links.
    """
    paths = fr.write(_built("loop"), tmp_path / "out", intermediates=tmp_path / "inter")
    assert any(p.suffix == ".pdf" for p in paths)
