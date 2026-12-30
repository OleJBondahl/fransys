"""The sets a terminal is drawn in: up only, and abroad when its own set does not draw it (R7182)."""

from typing import NamedTuple

import fransys as fr
from _factory import built
from _model_build_cover import CABINET_PAGES
from test_stands import _rail_box

from fransys_model.derive import function_abroad, function_scopes, is_rail_terminal
from fransys_model.derive.placement_reads import function_item
from fransys_model.vocab.tables import functions, items


def _named(model, *, unit: bool, tag: str):
    """The terminal functions of the strip `tag`, in a unit or at the top level."""
    wanted = [i for i, record in items(model).items() if record.tag is not None and record.tag.text == tag]
    owners = [i for i in wanted if (items(model)[i].unit is not None) is unit]
    return [f for f in functions(model) if items(model)[function_item(model, f)].parent in owners]


class _Io(NamedTuple):
    out: fr.TerminalStrip


@fr.unit("demo-up-feed", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _feed(c: fr.Design) -> _Io:
    return _Io(c.terminal_strip("X1", "DEMO-TB-2.5", 1, interface=True))


def test_a_top_level_terminal_is_not_drawn_in_the_units_it_is_wired_to() -> None:
    """X9 takes a wire from U1 and one from U2, so it stays at the top; each unit's pin is drawn there too."""
    d = fr.design("demo_parts")
    feeds = [d.add(_feed, f"U{k}") for k in (1, 2)]
    strip = d.terminal_strip("X9", "DEMO-TB-2.5", 2)
    for number, feed in enumerate(feeds, 1):
        fr.series(feed.out[1], strip[number], wire=2.5)
    model = built(d).model
    (first, second) = _named(model, unit=False, tag="X9")
    assert [{unit for unit, _ in function_scopes(model, f)} for f in (first, second)] == [{None}, {None}]
    assert all({unit for unit, _ in function_scopes(model, f)} > {None} for f in _named(model, unit=True, tag="X1"))


def test_a_boundary_rail_pin_its_own_unit_does_not_draw_is_abroad_in_every_set(tmp_path) -> None:
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    box = d.add(_rail_box, "U1")
    h1 = d.device("H1", "DEMO-LAMP-24")
    fr.series(box.rail.outer, h1.lamp[1], wire=("RD", 0.75))
    fr.series(h1.lamp[2], box.ground.outer, wire=("BK", 0.75))
    (tmp_path / "c.md").write_text("# C\n", encoding="utf-8")
    cover = tmp_path / "c.md"
    model = built(
        d,
        fr.document("demo-rail-box", "demo-rail-box", pages=CABINET_PAGES, cover=cover),
        fr.document("cabinet", cabinet, pages=CABINET_PAGES, cover=cover),
    ).model
    abroad = [f for f in functions(model) if function_abroad(model, f)]
    assert abroad
    for f in abroad:
        assert is_rail_terminal(model, function_item(model, f))
        assert function_abroad(model, f) == frozenset(function_scopes(model, f))
