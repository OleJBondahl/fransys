"""Field case: a changeover feeds the boundary terminals of two strips, each cabled to a by-others box.
Each terminal also stands on the SYSTEM document; its where-line led with the project title and two labels found no free candidate (KI-1010).
Fixed by model-0466: the line leads with the document code."""

from importlib import import_module
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _field_designs import fc_design
from _model_build_cover import _COVER, CABINET_PAGES, SYSTEM_PAGES
from annex_tag_spy import ink_boxes, tags_with_annexes
from fransys.colours import GNYE

from fransys_layout.drawing import page_texts, text_overlaps

_TB = "DEMO-TBLK-2P-DUAL"
_PINS = ("2", "4", "6", "N")


class _Io(NamedTuple):
    a: tuple[Any, ...]
    b: tuple[Any, ...]


@fr.unit("demo-switchboard", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _board(d: Any) -> _Io:
    x1 = d.terminal_strip("X1", _TB, description="Feeder A", pe=_TB)
    x2 = d.terminal_strip("X2", _TB, description="Feeder B", pe=_TB)
    x3 = d.terminal_strip("X3", _TB, description="Supply", pe=_TB)
    with d.group("SW", "Supply changeover"):
        pe = d.terminal_strip("PE", _TB, 5, bridged=True)
        k2 = d.device("K2", "DEMO-CO-4P-24")
        names = ("L1", "L2", "L3", "N")
        supply = tuple(x3.run(n, 2, bridged=True, interface=False) for n in names)
        a = (*(x1.run(n, 2, bridged=True, interface=(1,)) for n in names[:2]), *(x1.run(n, 1, interface=True) for n in names[2:]))
        b = tuple(x2.run(n, 1, interface=True) for n in names)
        mains = d.ac_supply("400V", 230, *(r[1] for r in supply[:3]), n=supply[3][1])
        fr.series(mains, k2.co.make, tuple(r[1] for r in a), wire=2.5)
        fr.series(mains, k2.co.brk, tuple(r[1] for r in b), wire=2.5)
        x1_pe = x1.run("PE", 1, interface=False)
        x2_pe = x2.run("PE", 1, interface=False)
        fr.series(x1_pe, pe[1].outer, wire=(GNYE, 2.5))
        fr.series(x2_pe, pe[2].outer, wire=(GNYE, 2.5))
        fr.earth(x1_pe[1], x2_pe[1])
    return _Io(tuple(r[1] for r in a), tuple(r[1] for r in b))


def _design() -> tuple[Any, tuple[Any, ...]]:
    d = fc_design("Demo plant power and control system", customer="Demo Co", author="d", date="2026-01-01", text="first", created="AB")
    room = d.location("ROOM", "Switch room")
    fa = d.location("FA", "Field A")
    fb = d.location("FB", "Field B")
    u = d.add(_board, "U1", location=room)
    with d.group("FEED", "Feeders"):
        a7 = d.device("A7", None, external=True, location=fa, terminals=_PINS)
        a8 = d.device("A8", None, external=True, location=fb, terminals=_PINS)
        for name, ends, box in (("W11", u.a, a7), ("W12", u.b, a8)):
            w = d.cable(name, "DEMO-CBL-8G0.75", external=True)
            fr.series(ends, w, tuple(getattr(box, p) for p in _PINS))
            w.spare()
    docs = (
        fr.document("system", None, pages=SYSTEM_PAGES, cover=_COVER),
        fr.document("demo-switchboard", "demo-switchboard", pages=CABINET_PAGES, cover=_COVER),
    )
    return d, docs


@pytest.mark.parametrize("hide", [True, False])
def test_every_terminal_label_under_the_changeover_is_placed(tmp_path: Any, *, hide: bool) -> None:
    toml = tmp_path / "settings.toml"
    toml.write_text(f"[export]\nhide_pe = {str(hide).lower()}\n")
    d, docs = _design()
    result = fr.build(d, *docs, settings=fr.settings(toml))
    assert [f.message for f in result.findings if f.code in {"LABEL_NO_ROOM", "WHERE_TEXT_FAR"}] == []


@pytest.fixture(scope="module")
def drawn() -> tuple[Any, list[tuple[Any, Any, Any]]]:
    """The build's Drawings, and each tag with its core annex as (page, TAG text, annex)."""
    d, docs = _design()
    return tags_with_annexes(lambda: fr.build(d, *docs).drawings)


def test_every_tag_and_where_ink_lies_inside_its_annex(drawn: Any) -> None:
    """TEXT-KEEPS A2: the where reserve holds the widest line printed under a tag."""
    drawings, seen = drawn
    inks = ink_boxes(drawings, seen)
    assert inks
    assert [i for i, a in inks if i.x < a.x or i.y < a.y or i.x + i.w > a.x + a.w or i.y + i.h > a.y + a.h] == []


class _Rail(NamedTuple):
    rail: tuple[fr.TerminalBlock, ...]


@fr.unit("demo-short-rail", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _short_rail(u: fr.Design) -> _Rail:
    """A rail run with a one-letter name: its tag is shorter than the where line under it."""
    u.location("C1", "Cabinet")
    psu = u.device("T1", "DEMO-PSU-24")
    lamp = u.device("P1", "DEMO-LAMP-24")
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True)
    plus, minus = x1.run("V", 2, bridged=True, rail=fr.L_PLUS), x1.run("GND", 2, bridged=True, rail=fr.M)
    dc = u.dc_supply("24V", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    fr.series(dc.plus.pin, plus[1].inner, wire=2.5)
    fr.series(dc.minus.pin, minus[1].inner, wire=2.5)
    fr.series(plus[1].inner, lamp.lamp[1], wire=2.5)
    fr.series(minus[1].inner, lamp.lamp[2], wire=2.5)
    return _Rail((plus[1], plus[2], minus[1], minus[2]))


def _short_rail_drawings() -> Any:
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    io = d.add(_short_rail, "U1")
    lamps = (d.device("H1", "DEMO-LAMP-24"), d.device("H2", "DEMO-LAMP-24"))
    for pair, pole in ((io.rail[:2], "1"), (io.rail[2:], "2")):
        for terminal, lamp in zip(pair, lamps, strict=True):
            fr.series(terminal.outer, getattr(lamp.lamp, pole), wire=2.5)
    documents = (
        fr.document("demo-short-rail", "demo-short-rail", pages=CABINET_PAGES, cover=_COVER),
        fr.document("C1", cabinet, pages=CABINET_PAGES, cover=_COVER),
    )
    return fr.build(d, *documents).drawings


def test_a_turned_tag_in_a_taller_annex_stands_at_the_annex_top(monkeypatch: pytest.MonkeyPatch) -> None:
    """TEXT-KEEPS A3: a turned tag reads from the annex edge nearest its terminal, whatever the where lines reserve."""
    annex = import_module("fransys_layout.core.annex")
    first = annex._first  # without the first placement's own preference (R7164), which puts this tag flat at its right
    monkeypatch.setattr(annex, "_first", lambda *at: first(*at[:3]))
    _, seen = tags_with_annexes(_short_rail_drawings)
    turned = [(t.box.y, a.box.y) for _, t, a in seen if a.turned and a.box.h > t.box.h]
    assert turned
    assert [y for y, top in turned if y != top] == []


def test_no_two_texts_share_interior_on_any_page(drawn: Any) -> None:
    """TEXT-KEEPS A4: tags, where lines and slot ink (pin numbers, markings) keep clear of each other."""
    assert [text_overlaps(page_texts(d)) for d in drawn[0].values() if text_overlaps(page_texts(d))] == []
