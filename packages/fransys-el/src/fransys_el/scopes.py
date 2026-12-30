"""The drawing scopes of the core path: one per location of the placed functions (PAGE-02, Ruling 50).

`drawing_scopes` splits the kit's symbols by the location of their function; `frame_titles` and `bare_pins` read the model for them.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from fransys_model.derive import (
    drawn_pieces,
    far_pins,
    function_abroad,
    function_is_idle_terminal,
    function_item,
    function_replicas,
    function_role,
    function_scopes,
    inner_wires,
    item_unit,
    port_function,
    scope_context,
    touching_pairs,
    unit_index,
    unit_parent,
    written_units,
)
from fransys_model.derive.drawing_text import external_frame_title, frame_title
from fransys_model.derive.order import locations_in_order, units_in_order
from fransys_model.kernel import render_id
from fransys_model.layout import GroupSheet, layout_of

from .kit_keys import function_of, pick_functions
from .placement_groups import label_of
from .placement_ids import net_key, pin_ports, symbol_key

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from fransys_layout.core import PinRef
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import AspectNode, Function, Terminal, Unit

    from .placement_kit import PickKey, SymbolKit

    type _Key = tuple[Id[Unit] | None, Id[AspectNode] | None]


__all__ = ["DrawingScope", "bare_pins", "drawing_scopes", "frame_titles", "piece_names"]


@dataclass(frozen=True, slots=True)
class DrawingScope:
    """One drawing set: the unit it is drawn inside (`None` for the top level), its location and its symbol ids.

    `owner` is the unit whose document prints the set: `of_unit` for an interior set, the feeding unit
    for the set of its fed devices at their place, which draws the field outside every unit.
    """

    of_unit: Id[Unit] | None
    location: Id[AspectNode] | None
    symbols: frozenset[str]
    copies: frozenset[str] = frozenset()
    replicas: frozenset[str] = frozenset()
    abroad: frozenset[str] = frozenset()
    frames: tuple[tuple[str, frozenset[str]], ...] = ()
    owner: Id[Unit] | None = None
    sheets: frozenset[str] = frozenset()

    @property
    def away(self) -> frozenset[str]:
        """The symbols drawn here but homed in another set: copies and replicas."""
        return self.copies | self.replicas

    @property
    def home(self) -> str:
        """The unit id's value the set's problem is paged under, "" for the top level."""
        return "" if self.of_unit is None else self.of_unit.value


type _Filed = dict[tuple[Id[Unit] | None, Id[AspectNode] | None], set[str]]


def _filed(model: Model, kit: SymbolKit) -> tuple[_Filed, _Filed, _Filed, _Filed]:
    """The symbols each set draws, of them the copies, the replicas and the ends printed in another document."""
    found: _Filed = {}
    copied: _Filed = {}
    replicated: _Filed = {}
    abroad: _Filed = {}
    for function, pick in kit.items():
        drawn = pick_functions(model, function, pick)
        home, *copies = dict.fromkeys(k for f in drawn for k in function_scopes(model, f))
        replicas = frozenset().union(*(function_replicas(model, f) for f in drawn))
        key_of = symbol_key(model, function)
        # A pin cell's replica keeps no stub to its inner wire; a terminal replica keeps its join (R652, R6212).
        for key in {k for f in drawn for k in function_abroad(model, f) if k not in replicas or function_role(model, drawn[0]).terminal}:
            abroad.setdefault(key, set()).add(key_of)
        for key in (home, *copies):
            found.setdefault(key, set()).add(key_of)
            if key in replicas:
                replicated.setdefault(key, set()).add(key_of)
            elif key != home:
                copied.setdefault(key, set()).add(key_of)
    return found, copied, replicated, abroad


type _Framed = dict[tuple[Id[Unit] | None, Id[AspectNode] | None], dict[str, set[str]]]


def home_unit(model: Model, function: PickKey) -> Id[Unit] | None:
    """The unit of a function's item: its own, never a scope it is drawn in as a rail replica (R830)."""
    return item_unit(model, function_item(model, function_of(model, function)))


def sym_units(model: Model, kit: SymbolKit) -> dict[str, str]:
    """Each symbol id -> its home unit's value, "" for the root: `restriction` tells another unit's symbols by it (R6173)."""
    return {symbol_key(model, f): "" if (u := home_unit(model, f)) is None else u.value for f in kit}


def frame_titles(model: Model, kit: SymbolKit, reading: Id[Unit] | None) -> dict[str, tuple[str, str]]:
    """Each frame key `DrawingScope.frames` holds -> its es symbol key and its title: a unit's, or the external root's own, empty by default."""
    roots = unit_index(model).external_root
    found: dict[str, tuple[str, str]] = {}
    for function in kit:
        if (home := home_unit(model, function)) is not None:
            found[render_id(home)] = ("unit-outline", frame_title(model, home, reading))
        if (root := roots.get(function_item(model, function_of(model, function)))) is not None:
            found[render_id(root)] = ("unit-outline-by-others", external_frame_title())
    return found


def _mated_frames(model: Model, function: PickKey, drawn: Id[Function], plugs: Sequence[Id[Function]], found: _Framed) -> None:
    """File a mated board connector under its unit's frame in each set above that unit where its plug is drawn too (UNIT-OUTLINE)."""
    home = home_unit(model, function)
    shared = {key for plug in plugs for key in function_scopes(model, plug)}
    for key in function_scopes(model, drawn):
        if home is not None and key in shared and scope_context(key) != home:
            found.setdefault(key, {}).setdefault(render_id(home), set()).add(symbol_key(model, function))


def _plugs(model: Model) -> dict[Id[Function], list[Id[Function]]]:
    """Each touching function -> the functions that plug into it."""
    plugs: dict[Id[Function], list[Id[Function]]] = {}
    for outer, inner in touching_pairs(model):
        if (near := port_function(model, outer)) and (far := port_function(model, inner)):
            plugs.setdefault(far, []).append(near)
    return plugs


def _framed(model: Model, kit: SymbolKit, drawn: _Filed, replicated: _Filed) -> _Framed:
    """Per set, the symbols it draws grouped by frame key.

    Replicas go by their own unit (never a place set, R833), external symbols by their root in each set of a page with no unit above it
    (UNIT-SCOPE, R631 B6).
    """
    found: _Framed = {}
    roots = unit_index(model).external_root
    plugs = _plugs(model)
    for function, pick in kit.items():
        for f in pick_functions(model, function, pick):
            _mated_frames(model, function, f, plugs.get(f, ()), found)
        name = symbol_key(model, function)
        home = home_unit(model, function)
        for key, names in replicated.items():
            if name in names and home is not None and scope_context(key) is not None:
                found.setdefault(key, {}).setdefault(render_id(home), set()).add(name)
        if (root := roots.get(function_item(model, function_of(model, function)))) is None:
            continue
        for key, names in drawn.items():
            if name in names and ((context := scope_context(key)) is None or unit_parent(model, context) is None):
                found.setdefault(key, {}).setdefault(render_id(root), set()).add(name)
    return found


def _scope_keys(model: Model, found: Iterable[_Key]) -> list[_Key]:
    """The keys in file order: field sets by location (top level, then each feeding unit), the keyless top level, each unit's interior."""
    keys = set(found)
    units = units_in_order(model, {u for u, _ in keys if u is not None})
    ordered: list[_Key] = []
    for place in locations_in_order(model, {p for _, p in keys if p is not None}):
        ordered += [(u, place) for u in (None, *units) if (u, place) in keys]
    ordered += [(None, None)] * ((None, None) in keys)
    return ordered + [(unit, None) for unit in units if (unit, None) in keys]


def _sheeted(model: Model, units: Collection[Id[Unit] | None], unit: Id[Unit] | None) -> frozenset[str]:
    """The groups whose sheet the sets drawn inside `unit` take: called in it, or below it in a unit with no set (R6858)."""
    hints = layout_of(model, GroupSheet).values()
    taken = (h for h in hints if next((u for u in written_units(model, h) if u in units), None) == unit)
    return frozenset(label_of(model, g) for h in taken for g in h.groups)


def drawing_scopes(model: Model, kit: SymbolKit) -> tuple[DrawingScope, ...]:
    """The scopes of the kit's functions, filed as today's engine files them (layout-0081).

    Field sets by location in `derive.order` order, then the keyless top level, then each unit's
    interior in `units_in_order`; an interior is never split by place.
    """
    found, copied, replicated, abroad = _filed(model, kit)
    framed = _framed(model, kit, found, replicated)
    drawn = {scope_context(key) for key in found}
    return tuple(
        DrawingScope(
            scope_context((unit, place)),
            place,
            frozenset(found[unit, place]),
            frozenset(copied.get((unit, place), ())),
            frozenset(replicated.get((unit, place), ())),
            frozenset(abroad.get((unit, place), ())),
            tuple((k, frozenset(s)) for k, s in framed.get((unit, place), {}).items()),
            unit,
            _sheeted(model, drawn, scope_context((unit, place))),
        )
        for unit, place in _scope_keys(model, found)
    )


def bare_pins(model: Model, kit: SymbolKit) -> frozenset[PinRef]:
    """The pins a cut net never ends at: none leaves them by a conductor, or an unreached terminal.

    No conductor leaves a pin when `derive.far_pins` finds none at its ports: its function's through path is no conductor (R1544). A
    terminal no wire inside its drawing reaches is drawn only by its table (L7).
    """
    found = set()
    for pin, names in pin_ports(model, kit).items():
        function = port_function(model, names[0])
        idle = function is not None and function_is_idle_terminal(model, function)
        if idle or not far_pins(model, names):
            found.add(pin)
    return frozenset(found)


def piece_names(
    model: Model, kit: SymbolKit, scope: DrawingScope, joins: Iterable[tuple[Id[Terminal], Id[Terminal]]], wired: Iterable[Iterable[Id[Terminal]]]
) -> Mapping[PinRef, str]:
    """Each pin of `scope` with the name of the piece of its net that the scope itself joins (`derive.drawn_pieces`, KI-1090).

    `joins` are the pairs a symbol holds at one node; `wired` are the ends groups `nets_of` makes a net of. The name is the `net_key`
    of the piece's ports, or of the part of one group inside it: one id to one net.
    """
    of_port = {port: pin for pin, ports in pin_ports(model, kit).items() if pin.sym in scope.symbols for port in ports}
    group_of = {port: frozenset(group) for group in wired for port in group}
    names: dict[PinRef, str] = {}
    for piece in drawn_pieces(model, of_port, joins, inner=frozenset(inner_wires(model, scope.of_unit))):
        by_group = {g: net_key(model, piece if g is None else [p for p in piece if p in g]) for g in {group_of.get(p) for p in piece}}
        names.update({of_port[port]: by_group[group_of.get(port)] for port in piece})
    return names
