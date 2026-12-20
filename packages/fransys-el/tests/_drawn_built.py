"""The sweep of one build's finished drawings, for the tests that plant a defect in one (READER-T1)."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from conventions_fixtures import house
from fransys_el import build, lay_out_core, lay_out_drawn
from fransys_el.drawn_netlist import Netlist, drawn_netlist, with_lines
from fransys_el.drawn_sweep import drawing_sweep

from electrical_symbols import LIBRARY
from fransys_model.kernel import UnionFind

if TYPE_CHECKING:
    import pytest


@dataclass(frozen=True)
class Built:
    """What the sweep of one build was given: the model, kit, drawings and marker records."""

    model: Any
    kit: Any
    drawings: dict[Any, Any]
    markers: Any
    lines: Any
    alone: frozenset[Any] = frozenset()
    titles: Any = None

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
        net = with_lines(drawn_netlist(self.model, self.kit, drawings, self.markers, LIBRARY), self.model, self.kit, self.lines)
        return replace(net, alone=frozenset(self.alone), titles=frozendict(self.titles or {}))

    def netlist(self):
        return self._net(self.drawings)

    def patched(self, page, **fields) -> dict[Any, Any]:
        """The drawings with `page`'s drawing replaced by the same with `fields` changed."""
        return {**self.drawings, page: replace(self.drawings[page], **fields)}


def built_of(model: Any, kit: Any, monkeypatch: pytest.MonkeyPatch) -> Built:
    conventions = house()
    problem, _ = build(model, kit, conventions, LIBRARY)
    caught: list[tuple[Any, ...]] = []
    sinks: list[Any] = []
    original, lines_of, sink_of = lay_out_core.drawn_netlist, lay_out_core.with_lines, lay_out_core._Sink

    def spy(*args):
        caught.append(args)
        return original(*args)

    def spy_lines(net, laid, kit, lines):
        caught.append(lines)
        return lines_of(net, laid, kit, lines)

    monkeypatch.setattr(lay_out_core, "drawn_netlist", spy)
    monkeypatch.setattr(lay_out_core, "with_lines", spy_lines)
    monkeypatch.setattr(lay_out_core, "_Sink", lambda *args: sinks.append(sink_of(*args)) or sinks[-1])
    lay_out_drawn(model, kit, problem, conventions, LIBRARY)
    (laid, _, drawings, markers, _), lines = caught
    return Built(laid, kit, dict(drawings), markers, lines, frozenset(sinks[0].alone), dict(sinks[0].titles))


def swept(check: Any, net: Any) -> Any:
    """`check(net, places)` for a hand-built netlist: every page in one stub drawing set, no port points; each wire net holds no port."""
    from fransys_el.drawn_places import Places

    from fransys_model.kernel import Id

    nets: dict[str, tuple[Any, ...]] = {w.net: () for part in net.pages.values() for w in part.drawing.wires}
    return check(net, Places({page: Id(kind="layout.drawing_set", value="s") for page in net.pages}, {}, nets))


def netlist(pages: Any, union: Any = None, placed: Any = (), ids: Any = (), **fields: Any) -> Netlist:
    """A `Netlist` of `pages` holding only what is passed, every dict or set frozen."""
    fields = {"markers": {}, "records": {}, **fields}
    frozen: dict[str, Any] = {k: frozendict(v) if isinstance(v, dict) else frozenset(v) if isinstance(v, set) else v for k, v in fields.items()}
    return Netlist(frozendict(pages), UnionFind() if union is None else union, frozendict(placed), frozendict(ids), **frozen)
