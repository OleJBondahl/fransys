"""A net whose ends are one terminal's own two ports draws no wire between them."""

from types import SimpleNamespace
from typing import Any

from fransys_layout.core import PinRef, topology_nets
from fransys_layout.core.topology_elements import NetEnd


def test_a_net_on_one_terminals_two_ports_is_no_wire(monkeypatch):
    monkeypatch.setattr(topology_nets, "_fan_net", lambda *_: False)
    monkeypatch.setattr(topology_nets, "_lane_through", lambda *_: None)
    end = NetEnd("n", "k", PinRef("t", "n"), "through")
    env: Any = SimpleNamespace(tag_across=False, syms={}, elems={"k": SimpleNamespace(n_pin="n", s_pin="s")})
    [(_, ends, _)] = topology_nets._net_cross("n", (end,), {}, env)
    assert ends == [end]
