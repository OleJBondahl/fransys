"""Models and symbol kits the problem-builder tests share: a demo design and planted features."""

from typing import TYPE_CHECKING, NamedTuple, cast

import fransys as fr
from _factory import built
from conventions_fixtures import drawn_options
from fransys.colours import BU
from fransys_el import build_fitted
from fransys_el.placement_ids import symbol_key
from fransys_el.placement_kit import Pick, SymbolKit
lazy from fransys_el.placement_options import Conventions

from electrical_symbols import LIBRARY
from fransys_layout.core import Placements, build_flow, order_blocks
from fransys_layout.core.blocks import assign_blocks
from fransys_layout.core.cut import cut_pages
from fransys_layout.core.place import place_pages
from fransys_model.derive import item_designation
from fransys_model.vocab import functions, terminals

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fransys_el.kit_keys import PickKey

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Function

__all__ = ["demo_model", "fixture_codes", "kit_for", "placed", "planted_model", "sid"]

_FEATURES = ("strip", "relay", "three_pole", "generic", "unit")


class _Feed(NamedTuple):
    """The planted unit's interface: one strip, whose terminals are its boundary."""

    X1: fr.TerminalStrip


@fr.unit("planted-feed", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _feed(d: fr.Design) -> _Feed:
    return _Feed(d.terminal_strip("X1", "DEMO-TB-2.5", 2, interface=True))


def _demo_design() -> fr.Design:
    d = fr.design("demo_parts")
    g1 = d.device("G1", "DEMO-PSU-24")
    dc = d.dc_supply("24VDC", g1.output)
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3)
    s1 = d.device("S1", "DEMO-PB-NO")
    k1 = d.device("K1", "DEMO-RLY-2CO-24")
    q1 = d.device("Q1", "DEMO-MCB-3P")
    m1 = d.device("M1", "DEMO-MOTOR-4KW")
    a1 = d.device("A1", "DEMO-PLC-DI-16")
    with d.group("CTRL", "Relay control"):
        fr.series(dc.plus, s1.sw, k1.coil, dc.minus, wire=(BU, 0.75))
        fr.series(dc.plus, k1.co_1.make, a1.di_1, wire=(BU, 0.75))
    with d.group("POWER", "Motor feed"):
        fr.series(x1, q1.element, m1.motor, wire=(BU, 2.5))
    return d


def demo_model(*, fresh: bool = False) -> Model:
    """A terminal strip, a relay, a 3-pole breaker, a motor and a 16-channel PLC input module."""
    return built(_demo_design(), fresh=fresh).model


class _Parts(NamedTuple):
    """What every planted block may use: the design, its supply and supply device, the strip (when on) and the phase crossing."""

    d: fr.Design
    x1: fr.TerminalStrip | None
    crossed: bool


def _strip(p: _Parts) -> None:
    assert p.x1 is not None
    s2 = p.d.device("S2", "DEMO-PB-NO")
    s3 = p.d.device("S3", "DEMO-PB-NO")
    with p.d.group("FEED", "Strip feed"):
        fr.series(s2.sw.A, p.x1[1].inner, wire=(BU, 0.75))
        fr.series(p.x1[1].outer, s3.sw.A, wire=(BU, 0.75))
    with p.d.group("LOAD", "Strip load"):
        fr.series(s2.sw.B, s3.sw.B, wire=(BU, 0.75))


def _relay(p: _Parts) -> None:
    s1 = p.d.device("S1", "DEMO-PB-NO")
    k1 = p.d.device("K1", "DEMO-RLY-2CO-24")
    with p.d.group("RELAY", "Relay"):
        fr.series(s1.sw.B, k1.coil.A1, wire=(BU, 0.75))
        fr.series(k1.coil.A2, s1.sw.A, wire=(BU, 0.75))
        fr.series(k1.co_1.make, k1.co_2.make, wire=(BU, 0.75))


def _three_pole(p: _Parts) -> None:
    q1 = p.d.device("Q1", "DEMO-MCB-3P")
    q2 = p.d.device("Q2", "DEMO-MCB-3P")
    with p.d.group("BREAKERS", "Breaker pair"):
        if p.crossed:
            fr.series(q1.element[2], q2.element[3], wire=(BU, 2.5))
            fr.series(q1.element[4], q2.element[1], wire=(BU, 2.5))
            fr.series(q1.element[6], q2.element[5], wire=(BU, 2.5))
        else:
            fr.series(q1.element, q2.element, wire=(BU, 2.5))


def _generic(p: _Parts) -> None:
    b1 = p.d.device("B1", "DEMO-SENSOR-2W")
    a2 = p.d.device("A2", "DEMO-PLC-DI-2")
    with p.d.group("SENSE", "Two-wire sensor"):
        fr.series(b1.sig[2], a2.di_1[1], wire=(BU, 0.75))


def _unit(p: _Parts) -> None:
    """Two switches in parallel between the unit's two terminals: each terminal is a net of three pins."""
    io = p.d.add(_feed, "U1")
    s4 = p.d.device("S4", "DEMO-PB-NO", location=p.d.location("C1", "Cabinet"))  # a second set reaches -U1-X1
    s5 = p.d.device("S5", "DEMO-PB-NO")
    s8 = p.d.device("S8", "DEMO-PB-NO")
    s9 = p.d.device("S9", "DEMO-PB-NO")
    with p.d.group("FIELD", "Unit feed"):
        fr.series(io.X1[1].inner, s4.sw.A, wire=(BU, 0.75))
        fr.series(io.X1[1].outer, s5.sw.A, wire=(BU, 0.75))
        fr.series(s4.sw.B, io.X1[2].inner, wire=(BU, 0.75))
        fr.series(s5.sw.B, io.X1[2].outer, wire=(BU, 0.75))
        fr.series(s5.sw.A, s8.sw.A, wire=(BU, 0.75))
        fr.series(s8.sw.B, s9.sw.A, wire=(BU, 0.75))
        fr.series(s9.sw.B, s8.sw.A, wire=(BU, 0.75))  # the loop closes on s8: a pin takes 2 conductors (R4280)


_BLOCKS = {"strip": _strip, "relay": _relay, "three_pole": _three_pole, "generic": _generic, "unit": _unit}


def _planted_design(*, crossed: bool = False, reverse: bool = False, **features: bool) -> fr.Design:
    unknown = set(features) - set(_FEATURES)
    if unknown:
        msg = f"planted_model has no feature {sorted(unknown)}"
        raise ValueError(msg)
    on = dict.fromkeys(_FEATURES, True) | features
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3) if on["strip"] else None
    parts = _Parts(d, x1, crossed)
    names = [n for n in _FEATURES if on[n]]
    for name in reversed(names) if reverse else names:
        _BLOCKS[name](parts)
    return d


def planted_model(*, crossed: bool = False, reverse: bool = False, fresh: bool = False, **features: bool) -> Model:
    """A design with each of the five features strip, relay, three_pole, generic and unit on or off.

    `crossed=True` swaps phases 1 and 2 between the two breakers; `reverse=True` authors the blocks in reverse. No net joins 24 V to 0 V.
    `fresh=True` builds it anew: a test that patches the code first asks so (the door refuses a kept build under a patch).
    """
    return built(_planted_design(crossed=crossed, reverse=reverse, **features), fresh=fresh).model


def fixture_codes(**features: bool) -> frozenset[str]:
    """The finding codes of the planted model under `features` (`demo=True` takes the demo model instead)."""
    d = _demo_design() if features.pop("demo", False) else _planted_design(**features)
    return frozenset(str(f.code) for f in built(d).findings)


# Function name -> (symbol key, poles, model port name -> symbol port name). A row serves every
# function of that name; `co_1` and `co_2` have different port names, so each has its own row.
_SYMBOLS: dict[str, tuple[str, int, dict[str, str]]] = {
    "input": ("generic-box", 1, {"L": "L", "N": "N"}),
    "output": ("psu", 1, {"+": "plus", "-": "minus"}),
    "sw": ("push-button", 1, {"A": "in", "B": "out"}),
    "coil": ("coil", 1, {"A1": "in", "A2": "out"}),
    "co_1": ("change-over-contact", 1, {"11": "com", "12": "nc", "14": "no"}),
    "co_2": ("change-over-contact", 1, {"21": "com", "22": "nc", "24": "no"}),
    "element": (
        "circuit-breaker",
        3,
        {"1": "1.in", "2": "1.out", "3": "2.in", "4": "2.out", "5": "3.in", "6": "3.out"},
    ),
    "terminal": ("terminal", 1, {"internal": "n", "external": "s"}),
    "motor": ("motor-3ph-pe", 1, {"PE": "pe", "U": "u", "V": "v", "W": "w"}),
    "sig": ("generic-box", 1, {"1": "1", "2": "2"}),
    "x1": ("generic-box", 1, {"1": "1", "2": "2"}),
    **{f"di_{n}": ("plc-channel", 1, {str(n): "in"}) for n in range(1, 17)},
}


def leads[V](kit: Mapping[PickKey, V]) -> dict[Id[Function], V]:
    """The entries of `kit` (or any map by pick key) keyed by a function: no pin pick."""
    return {cast("Id[Function]", k): v for k, v in kit.items() if k.kind == "function"}


def kit_for(model: Model) -> SymbolKit:
    """The symbol kit of `model`: each function's symbol key, poles and port names."""
    all_ports = terminals(model)
    found: dict[PickKey, Pick] = {}
    for function, record in functions(model).items():
        key, poles, names = _SYMBOLS[record.name]
        own = {port: names[p.name] for port, p in all_ports.items() if p.function == function}
        found[function] = Pick(key, poles, frozendict(own))
    return frozendict(found)


def sid(model: Model, text: str) -> str:
    """The symbol id (`symbol_key`) of the one function printed `<designation>.<name>`."""
    found = [symbol_key(model, f) for f, record in functions(model).items() if f"{item_designation(model, record.item)}.{record.name}" == text]
    assert len(found) == 1, (text, len(found))
    return found[0]


def placed(model: Model, kit: SymbolKit, conventions: Conventions) -> Placements:
    """Problem, then the five stages in the order of the layout tests' `placed_of`."""
    kit, (prob, _), _ = build_fitted(model, kit, conventions, LIBRARY)
    opts = drawn_options(model, kit, prob, conventions)
    flow = build_flow(prob, opts)
    lists = order_blocks(assign_blocks(flow, prob, opts), flow, opts, prob, ("row_group", "net"))
    return place_pages(cut_pages(lists, flow, prob, opts), prob, opts)
