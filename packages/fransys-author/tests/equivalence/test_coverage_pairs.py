"""Each spelling of the coverage order, in the engine and the surface, one model."""

from typing import TYPE_CHECKING, Any

import fransys as fr
from fransys_author.design import Design
from fransys_author.surface import design
from series_parts import pair_library

if TYPE_CHECKING:
    from fransys_model.kernel import Draft

_RLY = "TEST-RLY-2CO"


def _engine_relays(e: Design) -> tuple[Any, ...]:
    a, b = e.group("A", "First"), e.group("B", "Second")
    k1 = e.item(_RLY, name="A/K1", designation="K1", group=a)
    k2 = e.item(_RLY, name="B/K2", designation="K2", group=b)
    return a, b, k1, k2


def _surface_relays(d):
    with d.group("A", "First") as a:
        k1 = d.device("K1", _RLY)
    with d.group("B", "Second") as b:
        k2 = d.device("K2", _RLY)
    return a, b, k1, k2


def test_order_hint_pair(library: Draft, same_model) -> None:
    def engine(lib: Draft) -> Draft:
        e = Design(lib)
        a, b, *_ = _engine_relays(e)
        e.order(a, b)
        return e.draft()

    def surface(lib: Draft) -> Draft:
        d = design(lib)
        a, b, *_ = _surface_relays(d)
        fr.layout.order(a, b)
        return d.draft()

    same_model(library, engine, surface)


def test_profile_pair(library: Draft, same_model) -> None:
    def engine(lib: Draft) -> Draft:
        e = Design(lib)
        e.profile(hide_unused_pins=True)
        return e.draft()

    def surface(lib: Draft) -> Draft:
        d = design(lib)
        d.layout.profile(hide_unused_pins=True)
        return d.draft()

    same_model(library, engine, surface)


def test_earth_net_and_busbar_pair(same_model) -> None:
    def engine(lib: Draft) -> Draft:
        e = Design(lib)
        k1 = e.item(_RLY, name="K1", designation="K1")
        k2 = e.item(_RLY, name="K2", designation="K2")
        m1 = e.item("TEST-MOTOR-3P", name="M1", designation="M1")
        x1 = e.strip("X1")
        e.node("PE", x1.terminal("TEST-TB", index=1).inner, m1.fn("load")["PE"], cls="pe")
        e.link(k1.fn("coil")["A1"], k2.fn("coil")["A1"], kind="bus")
        return e.draft()

    def surface(lib: Draft) -> Draft:
        d = design(lib)
        k1 = d.device("K1", _RLY)
        k2 = d.device("K2", _RLY)
        m1 = d.device("M1", "TEST-MOTOR-3P")
        x1 = d.terminal_strip("X1", "TEST-TB")
        fr.earth(x1[1], m1["PE"])
        fr.series(k1.coil.A1, k2.coil.A1, wire=fr.BUSBAR)
        return d.draft()

    same_model(pair_library(), engine, surface)


def test_mate_harness_project_and_revision_pair(library: Draft, same_model) -> None:

    def engine(lib: Draft) -> Draft:
        e = Design(lib)
        c1 = e.item("TEST-CONN-2P", name="X2", designation="X2")
        c2 = e.item("TEST-CONN-2P", name="X3", designation="X3")
        e.mate(c1, c2)
        e.harness(name="W5", designation="W5")
        e.project(title="T", number="N", customer="C", revision=1, author="A")
        e.revision(1, date="2026-10-02", text="first", created="A")
        return e.draft()

    def surface(lib: Draft) -> Draft:
        d = design(lib)
        c1 = d.device("X2", "TEST-CONN-2P")
        c2 = d.device("X3", "TEST-CONN-2P")
        fr.mate(c1, c2)
        d.harness("W5")
        d.project(title="T", number="N", customer="C", revision=1, author="A")
        d.revision(1, date="2026-10-02", text="first", created="A")
        return d.draft()

    same_model(library, engine, surface)
