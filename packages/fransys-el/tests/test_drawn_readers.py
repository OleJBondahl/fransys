"""The drawn readers on hand-made stand-ins (READER-T1, R3164): no build, no layout, each case small (tier T1, R3100)."""

from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, NamedTuple, cast

import pytest
from _expected_codes import expect_codes
from fransys_el import drawn_ends as drawn_ends_module
from fransys_el import drawn_netlist as drawn_netlist_module
from fransys_el import drawn_nets as drawn_nets_module
from fransys_el import drawn_power, drawn_printed, drawn_rails, drawn_references
from fransys_el.drawn_ends import ink_without_conductor
from fransys_el.drawn_lanes import Lanes
from fransys_el.drawn_netlist import Netlist, PagePart, is_marker
from fransys_el.drawn_nets import _carried, _lined, _pairs, _stubs, not_drawn_findings
from fransys_el.drawn_pairs import dangling_findings
from fransys_el.drawn_power import join_power, power_findings
from fransys_el.drawn_rails import rail_findings
from fransys_el.drawn_shorts import ink_findings, short_findings
from fransys_el.placement_joins import node_joins
from fransys_el.placement_kit import Pick

from electrical_symbols import LIBRARY, marking_slot, power_symbol_key
from fransys_layout.core import page_graph
from fransys_layout.drawing import DrawnWire
from fransys_model.derive import (
    PowerKind,
)
from fransys_model.kernel import Id, UnionFind
from fransys_model.layout import Page, StarKind

if TYPE_CHECKING:
    from collections.abc import Sequence


@pytest.mark.rule("DRAWN-NETLIST")
def test_a_stub_on_a_line_ends_every_port_of_that_line_on_its_page():
    """R481, R754: a stub is an end for each conductor of its line, so a port on the line needs none of its own."""
    p1, p2 = (Id[Page](kind="page", value=v) for v in ("p1", "p2"))
    places: dict[Any, Any] = {"a": ((p1, (0, 0)),), "b": ((p2, (0, 0)),), "c": ((p1, (1, 1)),)}
    home = {"a": frozenset({p1}), "b": frozenset({p2}), "c": frozenset({p1})}
    pages: dict[Any, Any] = {p1: SimpleNamespace(nodes={(0, 0), (1, 1)}), p2: SimpleNamespace(nodes={(0, 0)})}
    net = Netlist(pages, UnionFind(), places, {}, {}, {}, lined={"a": "L", "b": "L", "c": "M"}, stub_lines={(p1, "L")}, home=home)
    assert _lined(net, "a")
    assert not _lined(net, "b")
    assert not _lined(net, "c")
    pages[p1].nodes.discard((0, 0))
    assert not _lined(net, "a")  # A2: the line's stub belongs to another port; a pin with no wire or stub of its own is not ended by it


def _homed(places: dict[Any, Any], joined: Sequence[Any] = (), bare: Sequence[Any] = ()) -> Netlist:
    """Ports `places` (first point of each is its home page, later ones copies) with every listed point a node; `joined` pairs are one piece."""
    pages: dict[Any, Any] = {}
    union = UnionFind()
    for points in places.values():
        for page, at in points:
            pages.setdefault(page, SimpleNamespace(nodes=set(), powers=())).nodes.add(at)
    for page, at in bare:
        pages[page].nodes.discard(at)
    for a, b in joined:
        union.union(a, b)
    net = Netlist(pages, union, places, {}, {}, {}, home={port: frozenset({points[0][0]}) for port, points in places.items()})
    net.live.update(union.find((p, at)) for p, part in pages.items() for at in part.nodes)
    return net


P1, P2 = (Id[Page](kind="page", value=v) for v in ("p1", "p2"))


def _drawn(net: Netlist, near: str, far: str, stubs: dict[str, set[str]] | None = None) -> bool:
    """True when the end of `near` at `far` is carried: ink, a stub naming `far`, its line or its where-text (R1573)."""
    held = stubs or {}
    return _carried(net, held, _pairs(net, held), (near, far))


@pytest.mark.rule("DRAWN-NETLIST")
@pytest.mark.rule("G01-CONNECTED")
def test_a_group_is_drawn_where_a_piece_holds_every_member_at_its_home():
    """R717: a copy is a second point of its port; a wired copy covers no unwired home port and a complete piece on a copy page is not whole."""
    two = {"s": ((P2, (2, 2)),), "t": ((P1, (5, 5)), (P2, (1, 1)))}
    wired = {"s": ((P2, (4, 4)),), "t": ((P1, (1, 1)), (P2, (3, 3)))}
    copies = {"s": ((P1, (1, 1)), (P2, (3, 3))), "t": ((P1, (2, 2)), (P2, (4, 4)))}
    pair = [((P2, (3, 3)), (P2, (4, 4)))]
    assert _drawn(_homed(two, [((P2, (1, 1)), (P2, (2, 2)))]), "t", "s", {"t": {"s"}})
    assert not _drawn(_homed(two), "t", "s")
    assert not _drawn(_homed(wired, pair, [(P1, (1, 1))]), "t", "s", {"s": {"t"}})
    assert not _drawn(_homed(copies, pair), "s", "t")


@pytest.mark.rule("DRAWN-NETLIST")
def test_pieces_chained_by_reference_pairs_are_one_piece():
    """R685: a group's two ends in pieces 1 and 3 are drawn when pairs 1-2 and 2-3 (the middle port is another group's) chain them."""
    p3 = Id[Page](kind="page", value="p3")
    net = _homed({"a": ((P1, (1, 1)),), "b": ((P2, (2, 2)),), "c": ((p3, (3, 3)),)})
    chained = {"a": {"b"}, "b": {"a", "c"}, "c": {"b"}}
    assert _drawn(net, "a", "c", chained)  # fails without _pairs: no stub names a member outside its piece
    assert not _drawn(net, "a", "c", {"a": {"b"}, "b": {"a"}})  # no pair between pieces 2 and 3


@pytest.mark.rule("G01-CONNECTED")
def test_a_stub_counts_on_its_ports_home_page_only():
    """R815: counts are keyed on (page, port): a stub drawn on a copy page is no end of the home."""
    net = _homed({"t": ((P1, (1, 1)), (P2, (2, 2)))})
    far = SimpleNamespace(value="s")

    def stub(page):
        record = SimpleNamespace(
            star=StarKind.OFF, pairs=(SimpleNamespace(port=SimpleNamespace(value="t"), far=far),), port=SimpleNamespace(value="t"), page=page
        )
        return replace(net, records={"k": record}, markers={"k": (page, (1, 1))})

    assert _stubs(stub(P1)) == {"t": {"s"}}
    assert _stubs(stub(P2)) == {}


def test_a_bundle_stub_ends_each_listed_lane_that_is_drawn_joined_to_it():
    """BUNDLE (R1319, R1334): a stub's listed pair ends its port only when that port's ink is in the stub's piece."""
    places = {"t": ((P1, (1, 1)),), "u": ((P1, (2, 2)),), "w": ((P1, (3, 3)),), "v": ((P1, (4, 4)),)}
    net = _homed(places, [((P1, (1, 1)), (P1, (2, 2)))], [(P1, (3, 3))])
    pair = lambda port, far: SimpleNamespace(port=SimpleNamespace(value=port), far=SimpleNamespace(value=far))  # noqa: E731 - a one-line namespace
    record = SimpleNamespace(
        star=StarKind.OFF, pairs=(pair("t", "s"), pair("u", "r"), pair("w", "q"), pair("v", "p")), port=SimpleNamespace(value="t"), page=P1
    )
    found = _stubs(replace(net, records={"k": record}, markers={"k": (P1, (1, 1))}))
    # `w` has no ink, `v` has ink on the page but not joined to the stub: the plan names them, the drawing does not carry them
    assert found == {"t": {"s"}, "u": {"r"}}


@pytest.mark.rule("DRAWN-NETLIST")
@pytest.mark.parametrize(
    ("foot_x", "far_names_back", "credited"),
    [(1, True, True), (1, False, False), (2, True, False)],
    ids=["foot-on-ink-and-named-back", "far-end-does-not-name-it", "foot-off-the-stub"],
)
def test_a_bundle_lane_on_a_read_foot_ends_when_the_far_marker_names_it_back(foot_x: int, *, far_names_back: bool, credited: bool):
    """R3541: the stub's lane `v` has no ink in its piece; its end is a read foot at the stub's x, and its far marker lists the pair back."""
    net = _homed({"t": ((P1, (1, 1)),), "v": ((P1, (1, 4)),), "p": ((P1, (9, 9)),)}, [((P1, (1, 4)), (P1, (foot_x, 5)))])
    pair = lambda port, far: SimpleNamespace(port=SimpleNamespace(value=port), far=SimpleNamespace(value=far))  # noqa: E731 - a one-line namespace
    stub = lambda port, *pairs: SimpleNamespace(star=StarKind.OFF, pairs=pairs, port=SimpleNamespace(value=port), page=P1)  # noqa: E731 - a one-line namespace
    records, markers = {"k": stub("t", pair("t", "s"), pair("v", "p"))}, {"k": (P1, (1, 1))}
    if far_names_back:
        records["j"], markers["j"] = stub("p", pair("p", "v")), (P1, (9, 9))
    found = _stubs(replace(net, records=records, markers=markers, lanes=Lanes(joined={(P1, (foot_x, 5))})))
    assert ("p" in found.get("v", set())) is credited  # fails without the foot rule: the lane has no ink in the stub's piece


@pytest.mark.rule("G01-CONNECTED")
@pytest.mark.parametrize("on_port", [True, False], ids=["on-its-port", "one-grid-off"])
def test_a_marker_on_a_port_is_a_drawn_node_with_no_wire_to_it(monkeypatch: pytest.MonkeyPatch, *, on_port: bool):
    """R916 W1, R1029: the wire stands on the near pin; a marker standing on the far pin is a node, one grid off the pin is none."""
    near, far = Id[Any](kind="port", value="near"), Id[Any](kind="port", value="far")
    terminal = SimpleNamespace(id="t", key="terminal", x=0, y=16, ports=(), net=None)
    marker = SimpleNamespace(id="m", key="marker-arrow-turned", x=0, y=32 if on_port else 40, ports=("p",), net="n")
    drawing = SimpleNamespace(symbols=(terminal, marker), wires=(SimpleNamespace(points=((0, 0), (0, 16))),))
    monkeypatch.setattr(drawn_netlist_module, "port_points", lambda s, _lib: [((0, 16), "1"), ((0, 32), "2")] if s is terminal else [])
    part = drawn_netlist_module._part(cast("Any", drawing), {"t": {"1": near, "2": far}}, LIBRARY)
    assert ((marker.x, marker.y) in part.nodes) is on_port


def _coincident(monkeypatch: pytest.MonkeyPatch, nets: dict[str, str]) -> Netlist:
    """One page with two symbols whose pins `a` and `b` stand at one point and carry no wire; `nets` names each port's net."""
    ids = {p: Id[Any](kind="port", value=p) for p in nets}
    syms = [SimpleNamespace(id=name, key="box", x=0, y=0, ports=(), net=None) for name in ("s1", "s2")]
    drawing = SimpleNamespace(symbols=tuple(syms), wires=())
    monkeypatch.setattr(drawn_netlist_module, "port_points", lambda _s, _lib: [((7, 7), "p")])
    part = drawn_netlist_module._part(cast("Any", drawing), {"s1": {"p": ids["a"]}, "s2": {"p": ids["b"]}}, LIBRARY)
    page = Id[Page](kind="page", value="p")
    net = Netlist({page: part}, UnionFind(), drawn_netlist_module._placed({page: part}), ids, {}, {}, nets=nets)
    net.live.update(net.union.find((page, at)) for at in part.nodes)
    return net


@pytest.mark.rule("DRAWN-NETLIST")
def test_pins_at_one_point_are_one_node_and_a_short_when_their_nets_differ(monkeypatch: pytest.MonkeyPatch):
    """R922: two pins that coincide join with no wire between them; the same net is no finding, two nets are a short."""
    same = _coincident(monkeypatch, {"a": "n", "b": "n"})
    assert (7, 7) in next(iter(same.pages.values())).nodes
    assert short_findings(same) == ()
    apart = _coincident(monkeypatch, {"a": "n", "b": "m"})
    assert [f.code for f in short_findings(apart)] == ["DRAWING_SHORTS_NETS"]


@pytest.mark.rule("G01-CONNECTED")
@pytest.mark.parametrize(("pair", "page", "joined"), [(True, P1, True), (False, P1, False), (True, P2, False)], ids=["pair", "no-pair", "other-page"])
def test_a_join_pair_joins_its_two_ports_on_a_page_with_no_ink_between_them(*, pair: bool, page: Any, joined: bool):
    """R685, R2079 G2: two ports one pitch apart, each a node of its own piece; only a `Netlist.joins` pair joins them, on a page with both."""
    a, b = Id[Any](kind="port", value="a"), Id[Any](kind="port", value="b")
    net = replace(_homed({"a": ((P1, (0, 0)),), "b": ((page, (8, 0)),)}), joins=((a, b),) if pair else ())
    drawn_netlist_module._link(net)
    assert (net.union.find((P1, (0, 0))) == net.union.find((page, (8, 0)))) is joined


@pytest.mark.rule("DRAWN-NETLIST")
def test_a_copy_pair_joins_through_its_where_text_and_not_without_it():
    """R1396: s is wired on P1 to a copy of t, t on P2 to a copy of s; the pieces are one only when both draw a where-text."""
    places = {"s": ((P1, (1, 1)), (P2, (3, 3))), "t": ((P2, (4, 4)), (P1, (2, 2)))}
    joined = [((P1, (1, 1)), (P1, (2, 2))), ((P2, (3, 3)), (P2, (4, 4)))]
    net = _homed(places, joined)
    assert not _drawn(net, "s", "t")
    net.texted.update({"s", "t"})
    assert _drawn(net, "s", "t")


@pytest.mark.rule("DRAWN-NETLIST")
def test_a_where_text_alone_draws_no_end():
    """A1: a where-text names a copy, so two texted pins with no ink between them are not drawn."""
    net = _homed({"s": ((P1, (1, 1)),), "t": ((P1, (2, 2)),)})
    net.texted.update({"s", "t"})
    assert not _drawn(net, "s", "t")


def _page(wires: tuple[DrawnWire, ...], ports: dict[str, tuple[int, int]], anchors: set[tuple[int, int]]) -> Any:
    edges = {frozenset(w.points): {i} for i, w in enumerate(wires)}
    return SimpleNamespace(
        drawing=SimpleNamespace(wires=wires, symbols=()),
        ports=ports,
        graph=SimpleNamespace(edges=edges, tees=()),
        anchors={*ports.values(), *anchors},
        nodes=frozenset({*ports.values(), *anchors, *(p for w in wires for p in (w.points[0], w.points[-1]))}),
    )


@pytest.mark.rule("BUNDLE-ARROW")
def test_a_lane_foot_whose_piece_holds_no_port_is_a_dangling_end_even_where_an_anchor_stands():
    """R2014: a foot with no port is never skipped silently; it raises DANGLING_WIRE_END where the wire end alone would be met."""
    lane = DrawnWire("lane", ((200, 108), (240, 108)), "trunk")
    pages = cast("Any", {P1: _page((lane,), {}, {(200, 108), (240, 108)})})
    assert dangling_findings(Netlist(pages, UnionFind(), {}, {}, {}, {})) == ()
    bare = dangling_findings(Netlist(pages, UnionFind(), {}, {}, {}, {}, lanes=Lanes(bare={(P1, (240, 108))})))
    assert [f.message for f in bare] == ["wire end at 240, 108"]


def replace_net(marker: SimpleNamespace, net: str) -> SimpleNamespace:
    return SimpleNamespace(**{**vars(marker), "net": net})


@pytest.mark.rule("DRAWN-NETLIST")
def test_a_wire_end_on_a_marker_origin_is_met_only_by_the_marker_of_its_own_net():
    """R3401 (checker half of KI-411): the end at a marker's origin is met by that net's marker, and dangling at another net's."""
    wire = DrawnWire("w", ((0, 0), (40, 0)), "wire", net="a")
    marker = SimpleNamespace(x=40, y=0, ports=("p",), net="a", key="reference-marker")
    part = _page((wire,), {"p": (0, 0)}, set())
    for net, found in (("a", []), ("b", ["wire end at 40, 0"])):
        part.drawing.symbols = (replace_net(marker, net),)
        assert [f.message for f in dangling_findings(_pinned_net(part))] == found


def _pinned_net(part: Any, *, pinned: bool = True) -> Netlist:
    """A one-page netlist whose wire joins the points of port p to its far end; `pinned=False` holds no port in the piece."""
    union: UnionFind[Any] = UnionFind()
    for w in part.drawing.wires:
        union.union((P1, w.points[0]), (P1, w.points[-1]))
    return Netlist(cast("Any", {P1: part}), union, {"p": ((P1, (0, 0)),)} if pinned else {}, {}, {}, {})


@pytest.mark.rule("DRAWN-NETLIST")
@pytest.mark.parametrize("on", ["marker", "tee"])
def test_a_leaf_on_a_tee_or_a_marker_of_its_own_net_is_met_only_where_its_piece_holds_a_pin(on: str):
    """R4326.2: the tee and own-net marker exemptions of DANGLING_WIRE_END hold for ink that joins a pin, never for a leaf that joins none."""
    wire = DrawnWire("w", ((0, 0), (40, 0)), "wire", net="a")
    part = _page((wire,), {"p": (0, 0)}, set())
    if on == "marker":
        part.drawing.symbols = (SimpleNamespace(x=40, y=0, ports=("p",), net="a", key="reference-marker"),)
    else:
        part.graph.tees = (((40, 0), 0, 1),)
    assert dangling_findings(_pinned_net(part)) == ()
    assert [f.message for f in dangling_findings(_pinned_net(part, pinned=False))] == ["wire end at 40, 0"]


@pytest.mark.rule("DRAWN-NETLIST")
def test_a_marker_whose_net_text_is_empty_is_still_a_marker():
    """R3417: a marker is read by its key (`MARKER_KEYS`), so a net text of `""` never unmarks it; a junction dot with a net is no marker."""
    assert is_marker(cast("Any", SimpleNamespace(key="reference-marker", ports=("p",), net="")))
    assert not is_marker(cast("Any", SimpleNamespace(key="junction-dot", ports=("p",), net="a")))


_Stands = dict[str, tuple[str, str | None, str | None, str]]


NONE = cast("Any", None)  # the monkeypatched reads take no model


def _powered(
    monkeypatch: pytest.MonkeyPatch,
    stands: _Stands,
    *,
    wiring: str = "lead",
    nets: dict[str, str] | None = None,
) -> Netlist:
    """One page per port of `stands` (port: symbol kind, printed text, cabinet, page): a pin at (0, 16), a power symbol at (0, 0), a lead or not."""
    ids = {p: Id[Any](kind="port", value=p) for p in stands}
    pages: dict[Any, Any] = {}
    at: dict[str, Any] = {}
    monkeypatch.setattr(drawn_netlist_module, "port_points", lambda s, _lib: at[s.id])
    for port, (kind, _, _, page) in stands.items():
        device = SimpleNamespace(id=f"d-{port}", key="box", x=0, y=16, ports=(), net=None)
        slots = ((marking_slot("1"), stands[port][1]),) if stands[port][1] else ()  # the text the page prints
        bar = SimpleNamespace(id=f"p-{port}", key=power_symbol_key(kind), x=0, y=0, ports=(port,), net=None, slots=slots)
        wires = tuple(SimpleNamespace(points=p) for p in {"lead": [((0, 16), (0, 0))], "stub": [((0, 16), (16, 16))]}.get(wiring, ()))
        at[bar.id], at[device.id] = [(((0, 16) if wiring == "zero" else (0, 0)), "1")], [((0, 16), "p")]
        pages[Id[Page](kind="page", value=page)] = drawn_netlist_module._part(
            cast("Any", SimpleNamespace(symbols=(device, bar), wires=wires)), {device.id: {"p": ids[port]}}, LIBRARY
        )
    monkeypatch.setattr(drawn_power, "item_unit", lambda _m, port: stands[port][2])
    monkeypatch.setattr(drawn_power, "page_unit", lambda _m, page: next(v[2] for v in stands.values() if v[3] == page.value))
    monkeypatch.setattr(drawn_power, "power_identity", lambda _m, _port, _kind, text: text)
    monkeypatch.setattr(drawn_power, "port_power_kind", lambda _m, port: PowerKind(stands[port.value][0]))
    monkeypatch.setattr(drawn_power, "item_of_port", lambda _m, port: port.value)
    monkeypatch.setattr(drawn_rails, "unit_label", lambda _m, unit: str(unit))
    parts = {Id[Page](kind="page", value=v[3]): pages[Id[Page](kind="page", value=v[3])] for v in stands.values()}
    return Netlist(parts, drawn_netlist_module._join(parts), drawn_netlist_module._placed(parts), ids, {}, {}, nets=nets or {})


def _same_piece(net: Netlist, one: str, other: str) -> bool:
    first, second = (next(iter(net.placed[p])) for p in (one, other))
    return net.union.find(first) == net.union.find(second)


@pytest.mark.rule("READ-RAILS")
@pytest.mark.parametrize(
    ("other", "joined"),
    [
        (("supply", "24V", "A", "p2"), True),
        (("supply", "12V", "A", "p2"), False),
        (("supply", "24V", "B", "p2"), False),
        (("ground", "24V", "A", "p2"), False),
        (("supply", "24V", None, "p2"), False),
        (("supply", None, "A", "p2"), False),
    ],
    ids=["same-text-and-cabinet", "other-text", "other-cabinet", "other-symbol", "no-cabinet", "no-printed-text"],
)
def test_two_power_symbols_join_iff_they_print_one_potential_in_one_cabinet(
    monkeypatch: pytest.MonkeyPatch, other: tuple[str, str, str, str], *, joined: bool
):
    """R3 first half (KI-1364): the join key is (cabinet, symbol, printed slot text), never the model's; a supply printing none names no potential."""
    net = _powered(monkeypatch, {"a": ("supply", "24V", "A", "p1"), "b": other})
    join_power(net, None)  # ty: ignore[invalid-argument-type] the monkeypatched reads take no model
    assert _same_piece(net, "a", "b") is joined


@pytest.mark.rule("READ-RAILS")
@pytest.mark.parametrize("kind", ["pe", "ground", "supply"])
@pytest.mark.parametrize(
    ("nets", "shared"), [({"a": "PE:A", "b": "PE:A", "c": "PE:A"}, False), ({"a": "n1", "b": "n2", "c": "n1"}, True)], ids=["bonded", "unbonded"]
)
def test_unbonded_nets_printing_one_identity_in_a_flagged_cabinet_are_rail_identity_shared(
    monkeypatch: pytest.MonkeyPatch, kind: str, nets: dict[str, str], *, shared: bool
):
    """R3 second half: three symbols of one flagged cabinet pass when their nets are one bonded class, and fail when two nets are not."""
    stands: _Stands = {p: (kind, "24V" if kind == "supply" else None, "A", f"p{p}") for p in "abc"}
    net = _powered(monkeypatch, stands, nets=nets)
    found = rail_findings(net, None)  # ty: ignore[invalid-argument-type] the monkeypatched reads take no model
    if shared:
        expect_codes(SimpleNamespace(findings=found), "RAIL_IDENTITY_SHARED")
    else:
        assert found == ()


@pytest.mark.rule("READ-RAILS")
@pytest.mark.parametrize(
    ("kind", "nets", "shared"),
    [("ground", {"a": "n1", "b": "n2"}, True), ("pe", {"a": "n1", "b": "n2"}, True), ("ground", {"a": "n1", "b": "n1"}, False)],
)
def test_with_no_flagged_rail_two_unbonded_nets_of_one_cabinet_share_an_identity_and_one_net_does_not(
    monkeypatch: pytest.MonkeyPatch, kind: str, nets: dict[str, str], *, shared: bool
):
    """R1955: a missing flag alone raises nothing; two nets under the cabinet plus potential raise, naming both remedies."""
    net = _powered(monkeypatch, {"a": (kind, None, "A", "p1"), "b": (kind, None, "A", "p2")}, nets=nets)
    found = rail_findings(net, None)  # ty: ignore[invalid-argument-type] the monkeypatched reads take no model
    if shared:
        expect_codes(SimpleNamespace(findings=found), "RAIL_IDENTITY_SHARED")
        assert ("bond the nets" in found[0].message) is (kind == "ground")
    else:
        assert found == ()


@pytest.mark.rule("READ-RAILS")
def test_a_ground_identity_carries_its_source_and_two_sources_are_two_classes(monkeypatch: pytest.MonkeyPatch):
    """R2590: two unbonded sources in one cabinet are two ground classes; each joins its own symbols by ink and never the other's."""
    rails = frozenset({"0V"})
    ident = {"a": (rails, "U1"), "b": (rails, "U1"), "c": (rails, "U2"), "d": (rails, "U2")}
    net = _powered(monkeypatch, {p: ("ground", None, "A", f"p{p}") for p in ident})
    monkeypatch.setattr(drawn_power, "power_identity", lambda _m, port, _kind, _text: ident[port.value])
    join_power(net, None)  # ty: ignore[invalid-argument-type] the monkeypatched reads take no model
    assert _same_piece(net, "a", "b")
    assert _same_piece(net, "c", "d")
    assert not _same_piece(net, "a", "c")


@pytest.mark.rule("READ-RAILS")
@pytest.mark.parametrize(("scope", "drawn"), [("A", True), ("B", False)], ids=["one-scope", "two-scopes"])
def test_a_conductor_between_two_inked_power_symbols_is_drawn_only_when_one_scope_holds_both(
    monkeypatch: pytest.MonkeyPatch, scope: str, *, drawn: bool
):
    """R3699 (W3): symbols of two drawing sets are two pieces, so their conductor is undrawn unless a wire or stub carries it."""
    net = _powered(monkeypatch, {"a": ("ground", None, "A", "p1"), "b": ("ground", None, scope, "p2")})
    join_power(net, NONE)
    net.home.update({port: frozenset(page for page, _ in at) for port, at in net.placed.items()})
    net.live.update(net.union.find((page, node)) for page, part in net.pages.items() for node in part.nodes)
    assert _carried(net, {}, _pairs(net, {}), ("a", "b")) is drawn


@pytest.mark.rule("READ-POWER-INK")
@pytest.mark.parametrize("wiring", ["lead", "none", "stub", "zero"], ids=["lead", "no-ink", "off-a-pin-with-another-wire", "stands-on-its-pin"])
def test_a_power_symbol_is_joined_to_its_pin_by_ink_alone(monkeypatch: pytest.MonkeyPatch, wiring: str):
    """R4 over ink (KI-1363): a lead, or the symbol standing on its pin, joins it; one off its pin is an ERROR, even on a pin with another wire."""
    found = power_findings(_powered(monkeypatch, {"a": ("ground", None, "A", "p1")}, wiring=wiring), NONE)
    if wiring in ("lead", "zero"):
        assert found == ()
    else:
        expect_codes(SimpleNamespace(findings=found), "POWER_SYMBOL_NOT_JOINED")
        assert "report it" in found[0].message


@pytest.mark.rule("READ-POWER-INK")
@pytest.mark.parametrize(("kind", "found"), [("ground", False), ("supply", True), ("pe", True)], ids=["same-kind", "pin-is-supply", "pin-is-pe"])
def test_a_power_symbol_of_another_kind_than_its_pin_is_power_symbol_wrong_kind(monkeypatch: pytest.MonkeyPatch, kind: str, *, found: bool):
    """A5: the symbol key is the key of the pin's potential kind; ground drawn as protective earth is an ERROR."""
    net = _powered(monkeypatch, {"a": ("ground", None, "A", "p1")})
    monkeypatch.setattr(drawn_power, "port_power_kind", lambda _m, _port: PowerKind(kind))
    codes = {f.code for f in power_findings(net, NONE)}
    assert (codes == {"POWER_SYMBOL_WRONG_KIND"}) is found
    assert found or codes == set()


H, V = [(-20, 0), (20, 0)], [(0, -20), (0, 20)]


FOUR = [[(-20, 0), (0, 0)], [(0, 0), (20, 0)], [(0, 0), (0, 20)], [(0, 0), (0, -20)]]


def _rule(rule: str, code: str | None, geometry: Any) -> Any:
    return pytest.param(code, geometry, marks=pytest.mark.rule(rule), id=f"{rule}-{code or 'drawn-right'}")


INK_CASES = [
    _rule("READ-T-DOT", "MISSING_JUNCTION_DOT", (FOUR, set(), [])),
    _rule("READ-T-DOT", None, (FOUR, {(0, 0)}, [])),
    _rule("READ-DOT-CROSSING", "DOT_ON_CROSSING", ([H, V], {(0, 0)}, [])),
    _rule("READ-DOT-CROSSING", None, ([H, V], set(), [])),
    _rule("READ-WIRE-OVER-TIP", "WIRE_OVER_PIN_TIP", ([H], set(), [(0, 0)])),
    _rule("READ-WIRE-OVER-TIP", None, ([[(-20, 0), (0, 0)]], set(), [(0, 0)])),
]


def _ink(wires: list[list[tuple[int, int]]], dots: set[tuple[int, int]], tips: list[tuple[int, int]]) -> tuple[Any, ...]:
    page = Id[Page](kind="page", value="p")
    return ink_findings(cast("Any", SimpleNamespace(pages={page: SimpleNamespace(graph=page_graph(wires, dots, tips))})))


@pytest.mark.parametrize(("code", "geometry"), INK_CASES)
def test_ink_the_page_graph_lists_is_an_error_of_its_code_and_ink_drawn_right_gives_none(code: str | None, geometry: Any):
    """R5, R6, R7: a four-way with no dot, a dot on a crossing and a wire over a pin tip each give one finding; the same drawn right, none."""
    found = _ink(*geometry)
    assert len(found) == (code is not None)
    if code:
        expect_codes(SimpleNamespace(findings=found), code)


@pytest.mark.rule("READ-T-DOT")
def test_a_dotless_three_way_is_reported_once_by_the_sweep_side_of_tees_only():
    """R6: a dotless T is a tee, which short_findings reports; ink_findings leaves it to avoid a second finding."""
    assert _ink([H, [(0, 0), (0, 20)]], set(), []) == ()


@pytest.mark.rule("G01-CONNECTED")
def test_two_kit_mapped_nets_drawn_on_one_node_are_joined_by_ink():
    """W5 (KI-1365): a terminal symbol draws its pins n and s at one node; the kit maps them to ports of two nets no link group names: one piece."""
    a, b, c = (Id[Any](kind="port", value=v) for v in "abc")
    assert node_joins({"lead": Pick("terminal", 1, frozendict({a: "n", b: "s", c: "e"}))}, LIBRARY) == ((a, b), (a, c))  # ty: ignore[invalid-argument-type] a hand kit keyed by a plain name


def _ink_net(
    monkeypatch: pytest.MonkeyPatch, edges: list[tuple[tuple[int, int], tuple[int, int]]], pairs: list[tuple[str, str]], **kw: Any
) -> list[str]:
    """INK_WITHOUT_CONDUCTOR messages of one page: ports a, b, c, h stand at fixed points, `edges` join points, `pairs` are the model's conductors."""
    at = {"a": (0, 0), "b": (16, 0), "c": (8, 16), "h": (8, 0)}
    ids = {p: Id[Any](kind="port", value=p) for p in at}
    mark = [SimpleNamespace(x=x, y=y, key="reference-marker", ports=("p",), net="n") for x, y in kw.get("markers", ())]
    part = _page(tuple(DrawnWire("n", e, "w") for e in edges), at, set())
    part.powers, part.drawing.symbols = kw.get("powers", {}), mark
    union = UnionFind()
    for a, b in edges:
        union.union((P1, a), (P1, b))
    for x, y in kw.get("markers", ()) if kw.get("partner") else ():  # the marker's far piece holds port h
        union.union((P1, (x, y)), (P1, at["h"]))
    for a, b in kw.get("joined", ()):  # a reference pair between two points
        union.union((P1, a), (P1, b))
    placed = {p: ((P1, xy),) for p, xy in at.items()}
    net = SimpleNamespace(
        pages={P1: part},
        ids=ids,
        joins=kw.get("joins", ()),
        lanes=Lanes(bare={(P1, f) for f in kw.get("feet", ())}),
        union=union,
        placed=placed,
        nets=dict.fromkeys(at, "n") | kw.get("nets", {}),
    )
    monkeypatch.setattr(drawn_ends_module, "far_pins", lambda _m, _near: tuple((ids[x], ids[y]) for x, y in pairs))
    monkeypatch.setattr(drawn_ends_module, "port_designation", lambda _m, i: i.value)
    monkeypatch.setattr(drawn_ends_module, "port_joins", lambda _m: tuple((ids[x], ids[y]) for x, y in kw.get("header", ())))
    return [f.message for f in ink_without_conductor(cast("Any", None), cast("Any", net))]


_DOT = (8, 8)


_STAR = [((0, 0), _DOT), ((16, 0), _DOT), ((8, 16), _DOT)]  # a, b, c joined by a dot


_HUB = [("a", "h"), ("b", "h"), ("c", "h")]


@pytest.mark.rule("DRAWN-NETLIST")
@pytest.mark.parametrize(
    ("edges", "pairs", "kw", "found"),
    [
        ([((0, 0), (16, 0))], [("a", "b")], {}, 0),
        ([((0, 0), (16, 0))], [("a", "h"), ("b", "h")], {}, 1),
        ([((0, 0), (16, 0))], [("a", "b"), ("a", "b")], {}, 0),  # twin conductors: one run certifies the set
        ([((0, 0), (16, 0))], [], {"joins": ((Id[Any](kind="port", value="a"), Id[Any](kind="port", value="b")),)}, 0),
        (_STAR, [("a", "b"), ("b", "c")], {}, 0),
        (_STAR, [("a", "b")], {}, 1),
        ([((0, 0), (16, 0))], [], {"header": [("a", "b")]}, 0),  # a part's own join (`joins =`) is no ink without a conductor
        ([((0, 0), (16, 0))], [], {}, 1),
        (_STAR, _HUB, {"feet": [_DOT]}, 0),  # a bundle lane foot: the arrow joins ports of one net
        (_STAR, [("a", "h"), ("b", "h")], {"feet": [_DOT]}, 1),  # R2298: ports of two nets at a foot
        ([*_STAR, ((8, 0), _DOT)], _HUB, {}, 0),  # the hub is a terminal of the dot: the pair graph is connected
        ([((0, 0), (16, 0))], [("a", "h"), ("b", "h")], {"markers": [(0, 0)]}, 1),  # a marker on a port point hides no piece
        ([((0, 0), (16, 4))], [("a", "h"), ("b", "h")], {"markers": [(16, 4)], "partner": True}, 0),  # a star onto the marker's far hub
        (_STAR, _HUB, {"markers": [_DOT]}, 1),  # a marker joins no ports of its piece: the hub is in no piece it reaches
        ([((0, 0), (16, 0))], [("a", "h"), ("b", "h")], {"powers": {"a": (0, 0)}}, 0),
        ([((0, 0), (16, 0))], [], {"powers": {"a": (0, 0)}}, 1),  # R2298: ports of two nets at a power symbol
        ([((0, 0), (8, 4)), ((8, 4), (16, 0))], [], {"markers": [(8, 4)]}, 1),  # R2298: ports of two nets through an off-port marker
        ([], [], {"markers": [(0, 0), (16, 0)], "joined": [((0, 0), (16, 0))]}, 0),  # R4326: a tag pair on two ports of one net, no ink
        ([], [], {"markers": [(0, 0), (16, 0)], "joined": [((0, 0), (16, 0))], "nets": {"b": "m"}}, 1),  # gap 1: tags on ports of two nets
        ([((0, 0), (16, 0))], [], {"joins": ((Id[Any](kind="port", value="a"), Id[Any](kind="port", value="b")),), "nets": {"b": "m"}}, 1),  # gap 2
        (
            [((0, 0), (8, 16))],
            [("a", "b")],
            {"joins": ((Id[Any](kind="port", value="b"), Id[Any](kind="port", value="c")),), "nets": {"a": "m", "c": "m"}},
            1,
        ),  # gap 2: a join of ports of two nets lends the run no conductor
        (
            [((0, 0), (8, 16))],
            [("a", "b")],
            {"joins": ((Id[Any](kind="port", value="b"), Id[Any](kind="port", value="c")),)},
            0,
        ),
        (
            [((0, 0), (16, 4))],
            [("a", "h")],
            {"markers": [(16, 4)], "partner": True, "nets": {"h": "m"}},
            1,
        ),  # gap 3: one terminal, a tag to another net
        (
            [((0, 0), (8, 4)), ((8, 4), (16, 0))],
            [("a", "b")],
            {"markers": [(8, 4)], "partner": True, "nets": {"h": "m"}},
            1,
        ),  # gap 4: a conductor does not excuse a tag onto another net
        ([((0, 0), (8, 4)), ((8, 4), (16, 0))], [("a", "b")], {"markers": [(8, 4)], "partner": True}, 0),
    ],
    ids=[
        *("run", "run-via-hub", "twin", "node", "dot-tree", "dot-split", "part-join", "no-join"),
        *(
            "lane-foot",
            "foot-two-nets",
            "dot-with-hub",
            "marker-on-port",
            "marker-star",
            "marker-two-parts",
            "power",
            "power-two-nets",
            "marker-two-nets",
        ),
        *(
            "tag-pair",
            "tag-two-nets",
            "join-two-nets",
            "join-lends-no-conductor",
            "join-one-net",
            "one-terminal-tag",
            "tag-over-conductor",
            "tag-over-conductor-one-net",
        ),
    ],
)
def test_ink_between_ports_is_a_model_conductor(monkeypatch: pytest.MonkeyPatch, edges: Any, pairs: Any, kw: Any, found: int):
    """CONDUCTOR-INK, R2297: a run needs a conductor or symbol node between its classes, a dot a connected pair graph; R2287 item 5 clauses."""
    assert len(_ink_net(monkeypatch, edges, pairs, **kw)) == found


@pytest.mark.rule("READ-REFERENCES")
def test_an_off_stub_drawn_on_no_ink_is_reference_not_readable(monkeypatch: pytest.MonkeyPatch):
    """KI-1091: a stub printed at its port with no node on ink is a fault naming it, as a pair marker on no wire is; it is not silently unread."""

    class Name(NamedTuple):
        value: str

    pair = SimpleNamespace(far=Name("f"), port=Name("p"))
    stub = SimpleNamespace(id=SimpleNamespace(value="k"), pairs=[pair])
    monkeypatch.setattr(drawn_references, "_lexicon", lambda *_: {(P1, "p", "T"): [stub]})
    for nodes, faulty in (({}, True), ({(1, 1): 0}, False)):
        pages = cast("Any", {P1: SimpleNamespace(nodes=nodes)})
        read = drawn_references._read_stubs(cast("Any", None), {(P1, "p", "T"): [(1, 1)]}, pages, set(), frozenset())
        assert [m for _, _, m in read.faults] == (["stub prints 'T': on no wire of its net"] if faulty else [])
        assert ("k" in read.markers) is not faulty


@pytest.mark.rule("READ-REFERENCES")
def test_a_number_naming_two_groups_in_one_drawing_set_is_a_fault_at_each_end_and_one_group_is_none(monkeypatch: pytest.MonkeyPatch):
    """READ-REFERENCES: `#1` naming two groups in one drawing set faults at both ends; `#2` naming one group gives none."""
    monkeypatch.setattr(drawn_references, "reference_targets", lambda _m: {(P1, "c"): [("m1", 1, "A", 0), ("m2", 1, "B", 0), ("m3", 2, "C", 0)]})
    monkeypatch.setattr(drawn_references, "layout_of", lambda *_: {P1: SimpleNamespace(drawing_set="D")})
    assert [marker for _, marker, _ in drawn_references._ambiguous(NONE)] == ["m1", "m2"]


@pytest.mark.rule("MATE-REFERENCE")
@pytest.mark.parametrize("on_mating", [True, False], ids=["at-the-mating-port", "one-grid-off"])
def test_a_marker_on_a_pins_mating_port_is_a_drawn_node_with_no_wire_to_it(monkeypatch: pytest.MonkeyPatch, *, on_mating: bool):
    """the reader keys each pin's mating point (`PagePart.mating`); a stub standing there is a node, one grid off it is none."""
    pin = Id[Any](kind="port", value="pin")
    connector = SimpleNamespace(id="c", key="connector-fixed", x=0, y=0, ports=(), net=None)
    marker = SimpleNamespace(id="m", key="marker-arrow-turned", x=0, y=16 if on_mating else 24, ports=("p",), net="n")
    drawing = SimpleNamespace(symbols=(connector, marker), wires=())
    points = [((0, -8), "in"), ((0, 8), "out"), ((0, 16), "mate")]
    monkeypatch.setattr(drawn_netlist_module, "port_points", lambda s, _lib: points if s is connector else [])
    part = drawn_netlist_module._part(cast("Any", drawing), {"c": {"in": pin}}, LIBRARY)
    assert part.mating == {"pin": (0, 16)}
    assert ((marker.x, marker.y) in part.nodes) is on_mating


@pytest.mark.parametrize(("wire", "found"), [([], ["CONNECTION_NOT_DRAWN"]), ([((P1, (1, 1)), (P1, (5, 5)))], [])], ids=["no-wire", "wire"])
def test_a_conductor_end_with_no_wire_between_its_ports_is_connection_not_drawn(monkeypatch: pytest.MonkeyPatch, wire: Any, found: list[str]):
    """The release-bar plant: a conductor's two ports in two pieces give the finding; the same drawing with the wire between them gives none."""
    net = _homed({"a": ((P1, (1, 1)),), "b": ((P1, (5, 5)),)}, wire)
    net = replace(net, ids={p: Id[Any](kind="port", value=p) for p in "ab"})
    monkeypatch.setattr(drawn_nets_module, "far_pins", lambda _m, _held: ((net.ids["a"], net.ids["b"]),))
    monkeypatch.setattr(drawn_nets_module, "rail_drawn_by", lambda _m: {})
    monkeypatch.setattr(drawn_nets_module, "ink_without_conductor", lambda _m, _n: ())
    assert [f.code for f in not_drawn_findings(cast("Any", None), net)] == found


def _laid(wires: list[list[tuple[int, int]]], ports: dict[str, tuple[int, int]], nets: dict[str, str] | None = None) -> Netlist:
    """One page of `wires` and `ports` read through the real page graph: no symbol, no library, a port's net as `nets` names it."""
    graph = page_graph(wires, set(), list(ports.values()))
    nodes = frozenset({p for edge in graph.edges for p in edge} | graph.joints)
    drawing = SimpleNamespace(wires=tuple(SimpleNamespace(points=w, net="n") for w in wires), symbols=())
    pages = {P1: PagePart(cast("Any", drawing), ports, graph, nodes, frozenset(ports.values()))}
    ids = {p: Id[Any](kind="port", value=p) for p in ports}
    net = Netlist(pages, drawn_netlist_module._join(pages), drawn_netlist_module._placed(pages), ids, {}, {}, nets=nets or {})
    net.live.update(net.union.find((P1, at)) for at in nodes)
    return net


_RUN = [(0, 0), (16, 0)]
_BOTH = {"a": (0, 0), "b": (16, 0)}


@pytest.mark.rule("DRAWN-NETLIST")
@pytest.mark.parametrize(
    ("wires", "ports", "found"),
    [
        ([_RUN], _BOTH, []),
        ([_RUN], {"a": (0, 0)}, ["wire end at 16, 0"]),
        ([_RUN], {"b": (16, 0)}, ["wire end at 0, 0"]),
        ([[(0, 0), (32, 0)], [(16, 0), (16, 16)]], {"a": (0, 0), "b": (32, 0), "c": (16, 16)}, []),
        ([[(0, 0), (40, 0)], [(10, 0), (30, 0)]], {"a": (0, 0), "b": (40, 0)}, ["wire end at 10, 0", "wire end at 30, 0"]),
    ],
    ids=["both-on-ports", "last-on-nothing", "first-on-nothing", "tee-on-a-wire", "overlap-along-a-wire"],
)
def test_a_wire_end_that_meets_no_port_dot_or_wire_is_a_dangling_end(wires: Any, ports: Any, found: list[str]):
    """A wire end stands on a port or a wire it ends on; an end on nothing, or lying along another wire, is DANGLING_WIRE_END."""
    assert sorted(f.message for f in dangling_findings(_laid(wires, ports))) == found


@pytest.mark.rule("DRAWN-NETLIST")
@pytest.mark.parametrize(
    ("ports", "nets", "found"),
    [
        (_BOTH, {"a": "n", "b": "n"}, []),
        (_BOTH, {"a": "n", "b": "m"}, ["2 nets in one piece"]),
        ({**_BOTH, "c": (16, 16)}, {"a": "n", "b": "m", "c": "o"}, ["3 nets in one piece"]),
        ({**_BOTH, "c": (50, 50)}, {"a": "n", "b": "n", "c": "m"}, []),
    ],
    ids=["one-net", "two-nets", "three-nets", "other-net-on-no-ink"],
)
def test_a_piece_holding_ports_of_two_nets_is_drawing_shorts_nets(ports: Any, nets: Any, found: list[str]):
    """The planted wire between ports of two nets is a short naming how many; a port no ink reaches is not counted."""
    wires = [_RUN, [(16, 0), (16, 16)]] if "c" in ports and ports["c"] == (16, 16) else [_RUN]
    assert [f.message for f in short_findings(_laid(wires, ports, nets))] == found


@pytest.mark.rule("DRAWN-NETLIST")
@pytest.mark.parametrize(
    ("nets", "codes"), [({"a": "n", "b": "n", "c": "n"}, ["MISSING_JUNCTION_DOT"]), ({"a": "n", "b": "n", "c": "m"}, ["DRAWING_SHORTS_NETS"])]
)
def test_a_dotless_t_is_a_missing_dot_on_one_net_and_a_short_between_two(nets: dict[str, str], codes: list[str]):
    """A wire ending on another with no dot: a short when the two carry two nets, else only the dot is missing."""
    net = _laid([[(0, 0), (32, 0)], [(16, 0), (16, 16)]], {"a": (0, 0), "b": (32, 0), "c": (16, 16)}, nets)
    assert [f.code for f in short_findings(net)] == codes


def _marking(monkeypatch: pytest.MonkeyPatch, wanted: dict[str, str | None], drawn: dict[str, str], hidden: str = "") -> int:
    """Pin-marking rows the printed-text reader gives for model markings `wanted` against printed `drawn`, `hidden` ports left off."""
    ids = {p: Id[Any](kind="port", value=p) for p in wanted}
    symbol = SimpleNamespace(id="s1", slots=tuple((f"marking.{p}", t) for p, t in drawn.items()))
    net = SimpleNamespace(marks={p: f"marking.{p}" for p in wanted}, ids=ids, owners=dict.fromkeys(wanted, "s1"))
    net.pages = {P1: SimpleNamespace(drawing=SimpleNamespace(symbols=(symbol,)))}
    monkeypatch.setattr(drawn_printed, "hidden_pins", lambda _m: {ids[p] for p in hidden})
    monkeypatch.setattr(drawn_printed, "port_marking", lambda _m, port: wanted[port.value])
    return len(list(drawn_printed._markings(NONE, cast("Any", net))))


@pytest.mark.rule("READ-IDENTITY")
@pytest.mark.parametrize(
    ("wanted", "drawn", "hidden", "count"),
    [
        ({"a": "14"}, {"a": "14"}, "", 0),
        ({"a": "14"}, {"a": "13"}, "", 1),
        ({"a": "14"}, {"a": ""}, "", 1),
        ({"a": ""}, {"a": "13"}, "", 1),
        ({"a": None}, {}, "", 0),
        ({"a": "14"}, {}, "", 1),
        ({"a": "14"}, {"a": "13"}, "a", 0),
        ({"a": "1", "b": "2"}, {"a": "2", "b": "1"}, "", 2),
    ],
    ids=["equal", "differs", "drawn-empty", "wanted-empty", "no-marking-none-drawn", "slot-missing", "hidden-pin", "two-swapped"],
)
def test_a_marking_the_symbol_prints_other_than_the_models_is_printed_text_wrong(
    monkeypatch: pytest.MonkeyPatch, wanted: Any, drawn: Any, hidden: str, count: int
):
    """One row per declared slot whose drawn text is not the model's marking of its port; a hidden pin is not read."""
    assert _marking(monkeypatch, wanted, drawn, hidden) == count


@pytest.mark.rule("READ-RAILS")
def test_two_power_symbols_with_no_ink_to_their_pins_are_no_rail_identity_shared(monkeypatch: pytest.MonkeyPatch):
    """R3: a symbol with no lead to its pin is not one drawn piece with the pin's net, so two unbonded nets under it share nothing."""
    net = _powered(monkeypatch, {p: ("ground", None, "A", f"p{p}") for p in "ab"}, wiring="none", nets={"a": "n1", "b": "n2"})
    assert rail_findings(net, NONE) == ()
