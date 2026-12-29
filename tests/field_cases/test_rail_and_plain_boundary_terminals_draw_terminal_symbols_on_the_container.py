"""Field case: a unit's boundary strip holds a bridged `24V` rail terminal and a plain terminal, both wired to a lamp.
Rule (designer R4447; owner 2026-11-21): the unit page draws a flagged rail terminal as its power symbol; the container page draws every
boundary terminal, rail or plain, as a black-box terminal symbol with its wires; the unit page draws no stub."""

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
from _drawn_pages import drawn_pages, markers_in, ref_texts, tag_texts
from _model_build_cover import CABINET_PAGES

from fransys_model.layout import DrawingSet, Page, PowerSymbol, layout_of

if TYPE_CHECKING:
    from pathlib import Path


class _Io(NamedTuple):
    rail: tuple[fr.TerminalBlock, ...]
    gnd: tuple[fr.TerminalBlock, ...]
    plain: fr.TerminalBlock


@fr.unit("demo-mixed-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _box(u: fr.Design) -> _Io:
    u.location("C1", "Cabinet")
    psu = u.device("T1", "DEMO-PSU-24")
    lamp = u.device("P1", "DEMO-LAMP-24")
    sig = u.device("P2", "DEMO-LAMP-24")
    tap = u.device("P3", "DEMO-LAMP-24")
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True)
    plus, minus = x1.run("24V", 2, bridged=True, rail=fr.L_PLUS), x1.run("GND", 2, bridged=True, rail=fr.M)
    plain = x1.run("SIG", 1)
    dc = u.dc_supply("24V", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    fr.series(dc.plus.pin, plus[1].inner, wire=("RD", 0.75))
    fr.series(dc.minus.pin, minus[1].inner, wire=("BK", 0.75))
    fr.series(plus[1].inner, lamp.lamp[1], wire=("RD", 0.75))
    fr.series(minus[1].inner, lamp.lamp[2], wire=("BK", 0.75))
    fr.series(plain[1].inner, sig.lamp[1], wire=("WH", 0.75))
    fr.series(minus[2].inner, sig.lamp[2], wire=("BK", 0.75))
    fr.series(plus[2].inner, tap.lamp[1], wire=("RD", 0.75))
    fr.series(minus[2].inner, tap.lamp[2], wire=("BK", 0.75))
    return _Io((plus[1], plus[2]), (minus[1], minus[2]), plain[1])


def _build(tmp_path: Path) -> fr.BuildResult:
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    io = d.add(_box, "U1")
    h1, h2, h3 = (d.device(tag, "DEMO-LAMP-24") for tag in ("H1", "H2", "H3"))
    fr.series(io.rail[0].outer, h1.lamp[1], wire=("RD", 0.75))
    fr.series(io.gnd[0].outer, h1.lamp[2], wire=("BK", 0.75))
    fr.series(io.plain.outer, h2.lamp[1], wire=("WH", 0.75))
    fr.series(io.gnd[1].outer, h2.lamp[2], wire=("BK", 0.75))
    fr.series(io.rail[1].outer, h3.lamp[1], wire=("RD", 0.75))
    fr.series(io.gnd[1].outer, h3.lamp[2], wire=("BK", 0.75))
    (tmp_path / "own.md").write_text("# Mixed box\n", encoding="utf-8")
    (tmp_path / "box.md").write_text("# Container\n", encoding="utf-8")
    preset = CABINET_PAGES
    own = fr.document("demo-mixed-box", "demo-mixed-box", pages=preset, cover=tmp_path / "own.md")
    return fr.build(d, own, fr.document("cabinet", cabinet, pages=preset, cover=tmp_path / "box.md"))


def _pages(model: Any, *, container: bool) -> list[Any]:
    sets = layout_of(model, DrawingSet)
    ids = {p.id for p in layout_of(model, Page).values() if (sets[p.drawing_set].location is not None) is container}
    return [d for page, d in drawn_pages(model).items() if page in ids]


def _near(model: Any, designation: str) -> list[str]:
    """The key of the nearest non-marker symbol to each print of `designation` on the container's pages (a drawn symbol names no subject)."""
    return [
        min(
            (s for s in d.symbols if not s.key.startswith(("reference-arrow", "reference-box"))),
            key=lambda s, t=tag: abs(s.x - t.box.x) + abs(s.y - t.box.y),
        ).key
        for d in _pages(model, container=True)
        for tag in tag_texts(d, designation)
    ]


def _stubs(model: Any, *, container: bool) -> list[str]:
    return [t for d in _pages(model, container=container) for m in markers_in(d) for t in ref_texts(m)]


def test_the_container_draws_a_rail_boundary_terminal_as_it_draws_a_plain_one(tmp_path: Path) -> None:
    result = _build(tmp_path)
    assert [f for f in fr.check(result) if f.severity is fr.Severity.ERROR] == []
    model = result.model
    assert _near(model, "-U1-X1:24V:2") == ["terminal"]
    assert _near(model, "-U1-X1:SIG:1") == ["terminal"]


def test_the_unit_draws_a_rail_boundary_terminal_as_its_power_symbol_and_no_stub(tmp_path: Path) -> None:
    model = _build(tmp_path).model
    sets = layout_of(model, DrawingSet)
    own = {p.id for p in layout_of(model, Page).values() if sets[p.drawing_set].unit is not None}
    assert {p.symbol for p in layout_of(model, PowerSymbol).values() if p.page in own} == {"power-supply", "ground"}
    assert not any("-U1-X1" in text for text in _stubs(model, container=False))


# TEXT_HIDES_TEXT: a falling stock of this file's builds, KI-1133 (R2647, TEXT-WIRE P0).
