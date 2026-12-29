"""Speed guard: one question about one port or wire does the same work in a small and a large model.

Work is counted as Python calls and loop back-edges inside `fransys_model`, never as time. The
digest caches are filled by a first ask, so a counted second ask holds only what each ask repeats.
"""

import sys
from importlib import import_module
from typing import TYPE_CHECKING

from connector_builders import make_connector
from plant import Plant
from query_builders import make_pin

from fransys_model.derive.connected_ports import _rail_ends, _sets
from fransys_model.derive.far_pins import far_pins
from fransys_model.derive.unused import port_is_unused
from fransys_model.kernel import make_id
from fransys_model.vocab.connectivity import Mate
from fransys_model.vocab.tables import conductors, functions

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import CodeType

    import pytest

_TOOL = 4
# the module: `derive` exports a function of the same name
scopes = import_module("fransys_model.derive.function_scopes")


def _work(ask: Callable[[], object]) -> int:
    """The calls and loop turns in `fransys_model` of a second `ask()`."""
    ask()
    count = 0

    def on_event(code: CodeType, *_offsets: int) -> None:
        nonlocal count
        count += "fransys_model" in code.co_filename

    events = sys.monitoring.events
    sys.monitoring.use_tool_id(_TOOL, "lookups-asked-once")
    sys.monitoring.register_callback(_TOOL, events.PY_START, on_event)
    sys.monitoring.register_callback(_TOOL, events.JUMP, on_event)
    try:
        sys.monitoring.set_events(_TOOL, events.PY_START | events.JUMP)
        ask()
    finally:
        sys.monitoring.set_events(_TOOL, 0)
        sys.monitoring.free_tool_id(_TOOL)
    return count


def _plant(pairs: int):
    """`pairs` mated connector pairs, each with one wire from its own device pin."""
    plant = Plant()
    firsts = []
    for k in range(pairs):
        ends = []
        for side in ("a", "b"):
            plant.item(f"{side}{k}", designation=f"X{side.upper()}{k}")
            ends.append(make_connector(plant, (f"{side}{k}", "c"), ("1", "2")))
        (a, a_pins), (b, _) = ends
        plant.add(Mate(id=make_id(Mate, (f"m{k}",)), key=(f"m{k}",), a=a, b=b))
        device = make_pin(plant, f"p{k}", f"P{k}")
        plant.wire(device, a_pins["1"], key=f"w{k}")
        firsts.append((device, a_pins["1"], a_pins["2"]))
    return plant.model(), firsts[0]


def _asks(pairs: int) -> dict[str, int]:
    model, (device, wired, idle) = _plant(pairs)
    wire = next(c for c in conductors(model).values() if device in (c.a, c.b))
    sets = _sets(model)[0]
    return {
        "port_is_unused": _work(lambda: port_is_unused(model, idle)),
        "far_pins": _work(lambda: far_pins(model, (device, wired))),
        "_rail_ends": _work(lambda: _rail_ends(model, wire, sets)),
    }


def test_one_question_does_no_more_work_in_a_larger_model() -> None:
    assert _asks(12) == _asks(2)


def test_one_function_is_filed_once_per_model(monkeypatch: pytest.MonkeyPatch) -> None:
    model = _plant(3)[0]
    asked: list[object] = []
    monkeypatch.setattr(scopes, "far_pins", lambda m, ports: asked.append(ports) or far_pins(m, ports))
    for function in [*functions(model), *functions(model)]:
        scopes.function_scopes(model, function)
        scopes.function_replicas(model, function)
        scopes.function_abroad(model, function)
    assert len(asked) == len(functions(model))
