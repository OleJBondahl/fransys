"""`piece_names`: a piece the set joins names each wired-ends group of it by its own lead, so no two nets of a set share an id (KI-1090, R3)."""

from typing import Any, NamedTuple

import fransys as fr
from _factory import built
from fransys_el import symbol_kit
from fransys_el.placement_ids import net_key, pin_ports
from fransys_el.placement_joins import node_joins
from fransys_el.placement_nets import net_ports, wired_ends
from fransys_el.scopes import drawing_scopes, piece_names

from electrical_symbols import LIBRARY


class _Rail(NamedTuple):
    first: Any
    second: Any
    ground: Any


@fr.unit("demo-rail-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _box(u: fr.Design) -> _Rail:
    psu, lamp = u.device("T1", "DEMO-PSU-24"), u.device("P1", "DEMO-LAMP-24")
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True)
    plus, minus = x1.run("24V", 3, bridged=True, rail=fr.L_PLUS), x1.run("GND", 2, bridged=True, rail=fr.M)
    dc = u.dc_supply("24V", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    fr.series(dc.plus.pin, plus[1].inner, wire=("RD", 0.75))
    fr.series(dc.minus.pin, minus[1].inner, wire=("BK", 0.75))
    fr.series(plus[1].inner, lamp.lamp[1], wire=("RD", 0.75))
    fr.series(minus[1].inner, lamp.lamp[2], wire=("BK", 0.75))
    u.unused(plus[1])
    u.unused(minus[1])
    return _Rail(plus[2], plus[3], minus[2])


def test_two_wired_ends_groups_one_set_joins_into_one_piece_get_two_names() -> None:
    """Can-fail: a name by the piece alone gives both groups one id, and `nets_of` hands the core two nets with it."""
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    box = d.add(_box, "U1")
    h1, h2 = d.device("H1", "DEMO-LAMP-24"), d.device("H2", "DEMO-LAMP-24")
    fr.series(box.first.outer, h1.lamp[1], wire=("RD", 0.75))
    fr.series(box.second.outer, h2.lamp[1], wire=("RD", 0.75))
    fr.series(h1.lamp[2], box.ground.outer, wire=("BK", 0.75))
    fr.series(h2.lamp[2], box.ground.outer, wire=("BK", 0.75))
    model = built(d).model
    kit = symbol_kit(model, LIBRARY)
    groups = wired_ends(model)
    of_ports = [
        {port: pin for pin, ports in pin_ports(model, kit).items() if pin.sym in scope.symbols for port in ports}
        for scope in drawing_scopes(model, kit)
    ]
    scope_at, of_port = next((i, o) for i, o in enumerate(of_ports) if sum(any(p in o for p in g) for g in groups) > 1)
    scope = drawing_scopes(model, kit)[scope_at]
    one, two = [g for g in (tuple(p for p in grp if p in of_port) for grp in groups) if g][:2]
    joins = [*node_joins(kit, LIBRARY), (one[0], two[0])]
    names = piece_names(model, kit, scope, joins, groups)
    assert {names[of_port[p]] for p in one} == {net_key(model, one)}
    assert {names[of_port[p]] for p in two} == {net_key(model, two)}
    assert net_key(model, one) != net_key(model, two)
    assert {names[of_port[p]] for p in (*one, *two)} <= net_ports(model).keys()
