"""The outline and identity strings a `Drawing` carries (DRAWING-INVARIANTS, the page SVG identity).

`outline_of` is a library symbol's body at a page position; `ports_of` the ports each symbol draws;
`net_text` the identity of a port's drawn net (as `Net.id`). `net_identity`, `item_identity` and
`text_data` are the one home of each `data-*` value; an empty value is left out.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Literal, cast

from fransys_layout.core import Box, CoreError
from fransys_layout.drawing import built_symbol
from fransys_layout.symbols import library_symbol, stretched_body, turned_view
from fransys_model.derive import drawn_net_of, function_group, function_item, has_function, item_kind, port_designation, port_power_text, tag_text
from fransys_model.kernel import render_id

from .placement_ids import net_key, net_lead, pin_names, symbol_ids

if TYPE_CHECKING:
    from collections.abc import Mapping

    from electrical_symbols import Library
    from fransys_layout.core import Orientation
    from fransys_layout.drawing import Drawing, DrawnSymbol
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Function, Terminal, Unit

    from .placement_kit import PickKey, SymbolKit

__all__ = ["NetIdentity", "designation_of", "ink_of", "inked", "item_identity", "net_identity", "net_text", "outline_of", "ports_of", "text_data"]


def outline_of(key: str, orient: str, x: int, y: int, library: Library) -> Box:
    """The body of library symbol `key` turned to `orient`, with its origin at (x, y) in G."""
    body = turned_view(library_symbol(library, key), library, cast("Orientation", orient)).body
    return Box(x + body.x, y + body.y, body.w, body.h)


def ink_of(symbol: DrawnSymbol, library: Library) -> Box:
    """The body symdef measures of the symbol as drawn, stretched to its record's lengths and turned, at its place (W4: the reader reads ink)."""
    built = built_symbol(symbol, library)
    if other := [a for a, _ in symbol.stretch if a not in {"x", "y"}]:
        msg = f"symbol {symbol.id!r} stretches along {other[0]!r}; a stretch axis is x or y"
        raise CoreError(msg)
    lengths: Mapping[Literal["x", "y"], int] = {cast("Literal['x', 'y']", a): n for a, n in symbol.stretch}
    body = stretched_body(built, symbol.orient, lengths, library)
    return Box(symbol.x + body.x, symbol.y + body.y, body.w, body.h)


def inked(drawing: Drawing, library: Library) -> Drawing:
    """`drawing` with each symbol's outline the ink symdef measures of it, not the box the writer stamped: the reader reads ink."""
    return replace(drawing, symbols=tuple(replace(s, outline=ink_of(s, library)) if s.outline is not None else s for s in drawing.symbols))


def ports_of(model: Model, kit: SymbolKit) -> dict[str, tuple[str, ...]]:
    """For each symbol id, the values of the ports it draws, in the kit's order."""
    found: dict[str, list[str]] = {}
    for port, pin in pin_names(model, kit, symbol_ids(model, kit)).items():
        found.setdefault(pin.sym, []).append(port.value)
    return {sym: tuple(ports) for sym, ports in found.items()}


def net_text(model: Model, port: Id[Terminal]) -> str:
    """The identity of `port`'s drawn net (`drawn_net_of`, a bridge joins none), spelled as `Net.id` is (`net_key`); `""` for a port in none.

    The reader spells every drawn net from `drawn_net_of`, as the wires of the core do (el-0136).
    """
    return net_identity(model, port).net


def _data(*pairs: tuple[str, str]) -> tuple[tuple[str, str], ...]:
    """The `data-*` pairs that have a value, in the order given."""
    return tuple(pair for pair in pairs if pair[1])


@dataclass(frozen=True, slots=True)
class NetIdentity:
    """A port's drawn net: its identity (`net_text`), the power text and the id of its lead port; each `""` for a port in none."""

    net: str
    name: str
    lead: str

    @property
    def data(self) -> tuple[tuple[str, str], ...]:
        """What a wire, dot, marker and power symbol of one net share; `data-port` is its lead port (any port names its drawn net)."""
        return _data(("net", self.net), ("net-name", self.name), ("port", self.lead))


def net_identity(model: Model, port: Id[Terminal]) -> NetIdentity:
    """The identity of `port`'s drawn net; its name is the lead port's `port_power_text`, never invented."""
    net = drawn_net_of(model, port)
    if not net:
        return NetIdentity("", "", "")
    lead = net_lead(model, net.ports)
    return NetIdentity(net_key(model, (lead,)), port_power_text(model, lead) or "", render_id(lead))


def designation_of(model: Model, key: PickKey, unit: Id[Unit] | None) -> str:
    """The designation of a function or a pin's port in the set of `unit`, from derive.

    Never the printed tag: that holds a value line, or only a run terminal's point (R6867).
    """
    if has_function(model, cast("Id[Function]", key)):
        return tag_text(model, cast("Id[Function]", key), unit=unit)
    return port_designation(model, cast("Id[Terminal]", key), unit=unit)


def item_identity(model: Model, function: Id[Function], designation: str, ports: str) -> tuple[str, tuple[tuple[str, str], ...], str]:
    """(class, `data-*`, title) of an item's symbol; `designation` is empty for no tag, `ports` the markings it prints."""
    item = function_item(model, function)
    group = function_group(model, function)
    data = _data(
        ("designation", designation),
        ("function", render_id(function)),
        ("ports", ports),
        ("item", render_id(item)),
        ("group", "" if group is None else render_id(group)),
    )
    return item_kind(model, item).value, data, designation


def text_data(owner: str | None, link: str | None = None) -> tuple[tuple[str, str], ...]:
    """A text's `data-*`: the drawn item it annotates and the destination it links to."""
    return _data(("owner", owner or ""), ("target", link or ""))
