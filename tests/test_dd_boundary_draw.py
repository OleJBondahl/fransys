"""Layout-0080 (ruling 2026-09-25): how a unit's boundary pin is drawn.

Rule 1: a top-level unit's boundary pin wired out of the unit (to the top level or to another
top-level unit) gets a stub label (an OFF `LinkMarker`) on the unit's own page, whatever the
"""

import re
from typing import Any

import fransys as fr
import fransys_parts
import pytest
from _dd_core import pages_of, set_of
from _drawn_pages import drawn_pages, markers_in, ref_texts
from _factory import built
from _model_build_cover import cabinet_document, layout_trigger_document, unit_document
from fransys_author.design import Design

from fransys_model.derive import pdf_page, unit_release
from fransys_model.kernel import Severity
from fransys_model.layout import Page, layout_of

_PROJECT: dict[str, Any] = {
    "title": "Boundary draw",
    "number": "P-1012",
    "customer": "Example Co",
    "revision": 1,
    "author": "OJB",
}


def _set_name(model, page) -> str | None:
    """The unit name of the drawing set `page` is in (`None`: the top-level set)."""
    one = set_of(model, page)
    return None if one.unit is None else unit_release(model, one.unit).name


def _errors(result) -> list[tuple[str, tuple[Any, ...]]]:
    """`(code, subjects)` of every ERROR finding of the build, sorted."""
    return sorted((f.code, f.subjects) for f in result.findings if f.severity is Severity.ERROR)


def _stubs(model) -> dict[str | None, list[str]]:
    """The text of every drawn marker, by the unit name of the drawing set it stands in.

    The Drawing does not carry a marker's star kind, so every marker counts as a stub here.
    """
    found: dict[str | None, list[str]] = {}
    for page, drawing in drawn_pages(model).items():
        for marker in markers_in(drawing):
            found.setdefault(_set_name(model, page), []).extend(ref_texts(marker))
    return {name: sorted(texts) for name, texts in found.items()}


def _covered_in(model, unit_name: str | None, name: str) -> bool:
    """Whether a page of that unit's set prints item `name` and draws a wire or a marker."""
    return any(_set_name(model, page) == unit_name and (drawing.wires or markers_in(drawing)) for page, drawing in pages_of(model, name).items())


def _build_top_level_units(*, second_unit: bool, same: bool):
    """Unit `ua` with a boundary connector `f` (X1, at C1), wired `f.1` at the top level to
    either a top-level item `h` (X2) or, with `second_unit`, to the boundary connector `g`
    (X3) of a second top-level unit `ub`. The far end sits at C1 (`same`) or at C2."""
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_PROJECT)
    d.revision(1, date="2026-09-25", text="First issue", created="XX")
    c1, c2 = d.location("C1", "Cabinet"), d.location("C2", "Cabinet two")
    where = c1 if same else c2
    ua = d.scope("ua").unit("ua", revision=1, interface="1")
    ua.revision(1, date="2026-01-01", text="First release", created="XX")
    f = ua.item("DEMO-CONN-2P", name="f", designation="X1", at=c1, group=ua.group("GA", "Group A"))
    ua.boundary(f)
    units = [ua]
    if second_unit:
        ub = d.scope("ub").unit("ub", revision=1, interface="1")
        ub.revision(1, date="2026-01-01", text="First release", created="XX")
        far = ub.item("DEMO-CONN-2P", name="g", designation="X3", at=where, group=ub.group("GB", "Group B"))
        ub.boundary(far)
        units.append(ub)
    else:
        far = d.item("DEMO-CONN-2P", name="h", designation="X2", at=where)
    d.wiring(colour="BU", cross_section="0.5")(f[1], far[1])
    return built(
        parts,
        d.draft(),
        layout_trigger_document(),
        *(unit_document(u) for u in units),
        cabinet_document(c1),
        cabinet_document(where),
    )


@pytest.mark.parametrize(
    ("same", "expected"),
    [
        pytest.param(True, {"ua": ["← +C1-X2:1"]}, id="same-location-fails-on-base"),
        pytest.param(False, {"ua": ["← +C2-X2:1"]}, id="other-location-control"),
    ],
)
def test_a_unit_boundary_pin_wired_to_the_top_level_gets_a_stub_pair(same, expected) -> None:
    """Rules 1 and 2. The item `h` at the same location (C1) or another (C2).

    Exactly one OFF marker stands in ua's set, whatever the location; the top-level set wires `h`
    to ua's pin cell with no stub (R6179).
    """
    # UNDO: stages/offstubs.py `ends_in_stubs`: return only `crosses_location(a, b)` (drop the
    #   boundary-pin clause)
    result = _build_top_level_units(second_unit=False, same=same)
    assert _errors(result) == []
    assert _stubs(result.model) == expected
    assert _covered_in(result.model, None, "h")


@pytest.mark.parametrize(
    ("same", "expected"),
    [
        pytest.param(True, {"ua": ["← +C1-X3:1"], "ub": ["← +C1-X1:1"]}, id="same-location"),
        pytest.param(False, {"ua": ["← +C2-X3:1"], "ub": ["← +C1-X1:1"]}, id="other-location"),
    ],
)
def test_two_top_level_units_boundary_pins_wired_together_get_a_stub_each(same, expected) -> None:
    """Rules 1 and 2. `f.1` of `ua` wired to `g.1` of `ub` at the top level, `g` at the
    same location (C1) or another (C2): one OFF marker in ua's set, one in ub's, none
    anywhere else. Base: the other-location case passes (a control); the same-location case
    reports `CONNECTION_NOT_DRAWN` on both pins and draws no stub."""
    # UNDO: stages/offstubs.py `ends_in_stubs`: return only `crosses_location(a, b)` (drop the
    #   boundary-pin clause)
    result = _build_top_level_units(second_unit=True, same=same)
    assert _errors(result) == []
    assert _stubs(result.model) == expected


def _build_pass_through():
    """Top-level unit `a` holding nested unit `n`, whose connector `x1` (X1, at C1) is the
    boundary of `n` and of `a` (the pass-through the validator asks for), wired `x1.1` to the
    top-level item `h` (X2) at the same location."""
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_PROJECT)
    d.revision(1, date="2026-09-25", text="First issue", created="XX")
    c1 = d.location("C1", "Cabinet")
    a = d.scope("a").unit("a", revision=1, interface="1")
    a.revision(1, date="2026-01-01", text="First release", created="XX")
    n = a.scope("n", at=c1).unit("n", revision=1, interface="1")
    n.revision(1, date="2026-01-01", text="First release", created="XX")
    x1 = n.item("DEMO-CONN-2P", name="x1", designation="X1", at=c1, group=n.group("GN", "Group N"))
    n.boundary(x1)
    a.boundary(x1)
    h = d.item("DEMO-CONN-2P", name="h", designation="X2", at=c1)
    d.wiring(colour="BU", cross_section="0.5")(x1[1], h[1])
    return built(parts, d.draft(), layout_trigger_document(), unit_document(a), cabinet_document(c1))


def _build_nested_wire():
    """Unit `p` at the top level holding nested unit `ua` (boundary connector `f`, X1) and an
    item `h` (X2) in `p`, wired `f.1` to `h.1` in `p`'s scope."""
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_PROJECT)
    d.revision(1, date="2026-09-25", text="First issue", created="XX")
    p = d.scope("p").unit("p", revision=1, interface="1")
    p.revision(1, date="2026-01-01", text="First release", created="XX")
    box = p.location("BOX", "Box")
    ua = p.scope("ua", at=box).unit("ua", revision=1, interface="1")
    ua.revision(1, date="2026-01-01", text="First release", created="XX")
    f = ua.item("DEMO-CONN-2P", name="f", designation="X1", at=box, group=ua.group("GA", "Group A"))
    ua.boundary(f)
    h = p.item("DEMO-CONN-2P", name="h", designation="X2", at=box, group=p.group("GP", "Group P"))
    p.wiring(colour="BU", cross_section="0.5")(f[1], h[1])
    return built(parts, d.draft(), layout_trigger_document(), unit_document(p))


def test_a_nested_units_boundary_wire_is_drawn_in_the_parent_set_with_no_stub() -> None:
    """Rule 5. The wire `f.1` to `h.1` is drawn in `p`'s set at the black box's replica pin, with
    no stub there and no error. `ua`'s own page keeps one reference naming `h`'s pin and `p`'s page."""
    # UNDO: stages/exempt.py `boundary_exempt`, the own-set branch: `nested` ->
    #   `False` (the nested pin is covered and reported in its own set again)
    result = _build_nested_wire()
    model = result.model
    f, h = "f", "h"
    assert _errors(result) == []
    assert _stubs(model) == {"ua": ["← +BOX-X2:1\np3:6A"]}
    pages = layout_of(model, Page)
    assert {pdf_page(model, None, pages[page]) for page in drawn_pages(model) if _set_name(model, page) == "p"} == {3}
    assert _covered_in(model, "p", f)
    assert _covered_in(model, "p", h)


def _build_nested_chain(units_count: int):
    """Unit `p` holding nested units `u0`..`u<N-1>` (N = `units_count`), each with a boundary
    connector `c<i>` (X<i+1>), and an item `k` (X9) in `p`, all wired in `p`'s scope as a
    chain `c0.1-c1.1-...-k.1`: one net of N+1 ports."""
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_PROJECT)
    d.revision(1, date="2026-09-25", text="First issue", created="XX")
    p = d.scope("p").unit("p", revision=1, interface="1")
    p.revision(1, date="2026-01-01", text="First release", created="XX")
    box = p.location("BOX", "Box")
    pins = []
    for i in range(units_count):
        u = p.scope(f"u{i}", at=box).unit(f"u{i}", revision=1, interface="1")
        u.revision(1, date="2026-01-01", text="First release", created="XX")
        c = u.item("DEMO-CONN-2P", name=f"c{i}", designation=f"X{i + 1}", at=box, group=u.group(f"G{i}", "G"))
        u.boundary(c)
        pins.append(c[1])
    k = p.item("DEMO-CONN-2P", name="k", designation="X9", at=box, group=p.group("GP", "Group P"))
    pins.append(k[1])
    wire = p.wiring(colour="BU", cross_section="0.5")
    for i in range(len(pins) - 1):
        wire(pins[i], pins[i + 1])
    return built(parts, d.draft(), layout_trigger_document(), unit_document(p))


@pytest.mark.rule("VIEW")
@pytest.mark.parametrize("units_count", [pytest.param(2, marks=pytest.mark.rule("REPLICA-SET"), id="REPLICA-SET"), 4])
def test_a_net_through_nested_units_boundary_pins_is_drawn_in_the_parent_set_only(
    units_count,
) -> None:
    """Rules 5 and 6 together (REPLICA-SET, R6214 supersedes R1702). A net of N+1 ports (N nested units'
    boundary pins and an item `k` of `p`): `p`'s set, the lowest common unit set of every conductor,
    draws each pin replica wired, with no marker; each unit's own set keeps a stub naming its far ends.
    """
    # UNDO: derive/stub_text.py `off_stub_line`: `joined = f"{far}..."` -> `f"{far}X..."` (the far pin's text is wrong)
    result = _build_nested_chain(units_count)
    model = result.model
    names = [f"c{i}" for i in range(units_count)] + ["k"]
    homes = [f"u{i}" for i in range(units_count)] + ["p"]
    tags = [f"X{i + 1}" for i in range(units_count)] + ["X9"]
    assert _errors(result) == []
    assert [f.code for f in result.findings if f.code == "CONNECTION_NOT_DRAWN"] == []
    assert all(_covered_in(model, "p", name) for name in names)
    named: dict[str | None, set[str]] = {}
    for page, drawing in drawn_pages(model).items():
        for marker in markers_in(drawing):
            for line in re.findall(r"-\S+", ref_texts(marker)[0]):  # the names, not the places
                named.setdefault(_set_name(model, page), set()).add(line.rsplit("-", 1)[1].split(":")[0])
    expected: dict[str | None, set[str]] = {}
    for i in range(units_count):  # the conductor c_i - c_i+1 (or k): each end names the other's pin
        expected.setdefault(homes[i], set()).add(tags[i + 1])
        if i + 1 < units_count:
            expected.setdefault(homes[i + 1], set()).add(tags[i])
    assert named == expected


def test_wiring_inside_one_unit_is_untouched() -> None:
    """Control (base: passes). A unit holding two connectors wired to each other inside the
    unit, one of them its boundary: no error, no OFF marker, the wire drawn in the unit's set."""
    # UNDO: fransys_layout/stages/references/cuts.py `_case`: treat a
    #   boundary pin's wire inside the unit as leaving it (an OFF stub or a
    #   cut where both ends are in the unit)
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_PROJECT)
    d.revision(1, date="2026-09-25", text="First issue", created="XX")
    at = d.location("C1", "Cabinet")
    ua = d.scope("ua").unit("ua", revision=1, interface="1")
    ua.revision(1, date="2026-01-01", text="First release", created="XX")
    group = ua.group("GA", "Group A")
    f = ua.item("DEMO-CONN-2P", name="f", designation="X1", at=at, group=group)
    g = ua.item("DEMO-CONN-2P", name="g", designation="X2", at=at, group=group)
    ua.boundary(f)
    ua.wiring(colour="BU", cross_section="0.5")(f[1], g[1])
    result = fr.build(parts, d.draft(), layout_trigger_document(), unit_document(ua))
    model = result.model
    assert _errors(result) == []
    assert _stubs(model) == {}
    assert _covered_in(model, "ua", "f")
    assert _covered_in(model, "ua", "g")
