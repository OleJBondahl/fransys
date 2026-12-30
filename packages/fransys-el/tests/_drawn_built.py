"""The sweep of one build's finished drawings, for the tests that plant a defect in one (READER-T1)."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from conventions_fixtures import house
from fransys_el import build_fitted, lay_out_core, lay_out_drawn
from fransys_el.drawn_netlist import drawn_netlist
from fransys_el.drawn_sweep import drawing_sweep

from electrical_symbols import LIBRARY

if TYPE_CHECKING:
    import pytest


@dataclass(frozen=True)
class Built:
    """What the sweep of one build was given: the model, kit, drawings and marker records."""

    model: Any
    kit: Any
    drawings: dict[Any, Any]
    markers: Any
    alone: frozenset[Any] = frozenset()
    titles: Any = None
    strips: Any = ()

    def codes(self, drawings: dict[Any, Any] | None = None) -> set[str]:
        """The sweep's codes (and OVERLAP) over `drawings`, or the build's own."""
        got = drawing_sweep(self.model, self._net(drawings or self.drawings))
        return {f.code for f in got}

    def count(self, code: str, drawings: dict[Any, Any] | None = None) -> int:
        """How many findings of `code` the sweep gives over `drawings`, or the build's own."""
        return len(self.messages(code, drawings or self.drawings))

    def messages(self, code: str, drawings: dict[Any, Any]) -> list[str]:
        return [f.message for f in drawing_sweep(self.model, self._net(drawings)) if f.code == code]

    def _net(self, drawings: dict[Any, Any]):
        net = drawn_netlist(self.model, self.kit, drawings, self.markers, LIBRARY)
        return replace(net, alone=frozenset(self.alone), titles=frozendict(self.titles or {}), strips=tuple(self.strips))

    def netlist(self):
        return self._net(self.drawings)

    def patched(self, page, **fields) -> dict[Any, Any]:
        """The drawings with `page`'s drawing replaced by the same with `fields` changed."""
        return {**self.drawings, page: replace(self.drawings[page], **fields)}


def built_of(model: Any, kit: Any, monkeypatch: pytest.MonkeyPatch) -> Built:
    conventions = house()
    kit, _, sets = build_fitted(model, kit, conventions, LIBRARY)
    caught: list[tuple[Any, ...]] = []
    sinks: list[Any] = []
    original, sink_of = lay_out_core.drawn_netlist, lay_out_core._Sink

    def spy(*args):
        caught.append(args)
        return original(*args)

    monkeypatch.setattr(lay_out_core, "drawn_netlist", spy)
    monkeypatch.setattr(lay_out_core, "_Sink", lambda *args: sinks.append(sink_of(*args)) or sinks[-1])
    lay_out_drawn(model, kit, sets, conventions, LIBRARY)
    ((laid, _, drawings, markers, _),) = caught
    return Built(laid, kit, dict(drawings), markers, frozenset(sinks[-1].alone), dict(sinks[-1].titles), sinks[-1].strips)
