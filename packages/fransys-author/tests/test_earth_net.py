"""The one shape of a `PE` net: `earth_net` builds it, and each author site still writes it."""

import fransys as fr
import fransys_parts
import pytest
from _factory import salted
from fransys_author._earth_net import earth_net
from fransys_author._nets import Nodes
from fransys_author._origin import caller_origin
from fransys_author.errors import AuthorError
from fransys_author.surface import design

from fransys_model.kernel import make_id
from fransys_model.vocab import NetClass, Node


@pytest.fixture(scope="module")
def demo():
    return fransys_parts.load("demo_parts")


def _pe_nets(d):
    nets = [r for r in d.draft().records() if isinstance(r, Node)]
    return [n for n in nets if n.net_class is NetClass.PE]


def _assert_pe_net(net, ports):
    assert net.name == "PE"
    assert net.net_class is NetClass.PE
    assert net.potential is None
    assert net.id == make_id(Node, net.key)
    assert sorted(net.ports) == sorted(ports)


def test_earth_net_is_the_literal_pe_net(demo):
    d = design(demo, location="C1")
    p = d.device("M1", "DEMO-MOTOR-4KW").motor["PE"].id
    key = ("scope", "net", "PE")
    expected = Node(
        id=make_id(Node, key),
        key=key,
        name="PE",
        net_class=NetClass.PE,
        ports=(p,),
        potential=None,
    )
    assert earth_net(key, (p,)) == expected


def test_d_earth_gives_a_pe_net(demo):
    d = design(demo, location="C1")
    a = d.device("M1", "DEMO-MOTOR-4KW").motor["PE"]
    b = d.device("M2", "DEMO-MOTOR-4KW").motor["PE"]
    fr.earth(a, b)
    nets = _pe_nets(d)
    earthed = [n for n in nets if a.id in n.ports]
    assert len(nets) == 1
    _assert_pe_net(earthed[0], (a.id, b.id))


def _motor_pins(d, n):
    return [d.device(f"M{i}", "DEMO-MOTOR-4KW").motor["PE"] for i in range(n)]


def test_a_net_named_twice_is_one_net_holding_every_port(demo):
    d = design(demo, location="C1")
    a, b, c = _motor_pins(d, 3)
    d._engine.series_net("SDA", a, b)
    d._engine.series_net("SDA", b, c)
    (net,) = [r for r in d.draft().records() if isinstance(r, Node) and r.name == "SDA"]
    assert sorted(net.ports) == sorted((a.id, b.id, c.id))


def test_a_new_pin_for_a_net_after_the_draft_was_read_raises(demo):
    d = design(demo, location="C1")
    a, b, c = _motor_pins(d, 3)
    d._engine.series_net("SDA", a, b)
    d.draft()
    with pytest.raises(AuthorError, match="new pin"):
        d._engine.series_net("SDA", c)


def test_d_earth_beside_a_declared_pe_net_raises(demo):
    d = design(demo, location="C1")
    a, b, _ = _motor_pins(d, 3)
    d._engine.node("PE", a)
    with pytest.raises(AuthorError, match=r"PE net beside fr\.earth"):
        fr.earth(b)


def test_two_supplies_of_one_potential_keep_their_clash(demo):
    d = design(demo, location="C1")
    a, b, _ = _motor_pins(d, 3)
    d._engine.node("24V", a, cls="power", potential="24V")
    with pytest.raises(AuthorError, match="already names a different"):
        d._engine.node("24V", b, cls="power", potential="24V")


def test_a_net_named_twice_with_another_class_names_the_fix():
    nets, key, origin = Nodes(), ("scope", "net", "X"), caller_origin()
    nets.collect(Node(id=make_id(Node, key), key=key, name="X", net_class=NetClass.CONTROL, ports=(), potential=None), (), origin)
    with pytest.raises(AuthorError, match="name the second net differently"):
        nets.collect(Node(id=make_id(Node, key), key=key, name="X", net_class=NetClass.POWER, ports=(), potential="24V"), (), origin)


def _read_under(d, salts):
    for salt in salts:
        with salted(salt):
            d.draft()
    return d.draft().records()


@pytest.mark.parametrize("salts", [("a", "b"), ("b", "a"), ("a", "a"), ("-", "a")], ids=["forward", "reverse", "same", "default-first"])
def test_a_draft_read_under_other_id_namespaces_keeps_one_pe_net_and_the_same_records(demo, salts):
    def earthed():
        d = design(demo, location="C1")
        fr.earth(*_motor_pins(d, 2))
        return d

    once = _read_under(earthed(), salts[:1])
    again = _read_under(earthed(), salts)
    assert len([r for r in again if isinstance(r, Node)]) == 1
    assert tuple(again) == tuple(once)
