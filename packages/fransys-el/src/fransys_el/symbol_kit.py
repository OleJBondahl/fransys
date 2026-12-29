"""The symbol kit of a model: the symbol that draws each function drawn alone (el-0005).

A copy of the schematic engine's pick (`stages/resolve`, `read/functions`), kept until the flip
(SB9). A function that draws as a box, and an item box, are `symbol_boxes` (el-0006); a connector drawn as
single pins is `symbol_pins`. The pole-group view is not here.
"""

from typing import TYPE_CHECKING

from electrical_symbols import is_generic_box, is_mating_port
from fransys_layout.symbols import library_symbol, ports_at_one_node, symbol_shape
from fransys_model.derive import (
    CarriedReason,
    accessory_functions,
    carried_functions,
    changeover_throws,
    connected_ports,
    connector_view,
    function_poles,
    function_ports,
    function_role,
    function_templates,
    functions,
    internal_links,
    items,
    link_role,
    link_state,
    operated_by,
    pole_gangs,
    port_name,
    port_templates,
    schematic_functions,
    template_gender,
    terminals,
)
from fransys_model.derive.drawing_text import pole_prefix
from fransys_model.kernel import UnionFind
from fransys_model.layout import ConnectorView

from .kit_keys import hides_unused_pins
from .placement_ids import symbol_key
from .placement_kit import Pick, PortMissingError, SymbolKit
from .symbol_apart import link_fact, refuse_joined
from .symbol_bind import Part, Shape, Target, member_of, port_of, through_ports
from .symbol_boxes import box_picks, named_picks
from .symbol_pins import pin_picks
from .symbol_rules import BREAK_MAKE_THROWS, TWO_MAKE_THROWS, Facts, port_shape, symbol_for
from .symbol_unknown import is_unknown

if TYPE_CHECKING:
    from collections.abc import Mapping

    from electrical_symbols import Library
    from fransys_layout.symbols import LibrarySymbol
    from fransys_model.derive import Pole, PoleGang
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Function, Terminal

__all__ = ["drawn_functions", "hidden_functions", "left_off_functions", "pin_functions", "symbol_kit", "unknown_symbols"]

_PAIR_NAMES = 2  # a pair is two names
_TWO_MAKES = 2

# Drawn as a channel of a module box or as single pins, never alone: the view facts are KIT-FACTS.
CHANNEL, PINS = "channel", "pins"

type Choice = tuple[str | None, frozendict[str, str]]


def _rest(model: Model, function: Function) -> str | None:
    own = {t.id for t in port_templates(model).values() if t.function == function.template}
    switched = [k for k in internal_links(model).values() if link_role(model, k.id).switched and k.a in own and k.b in own]
    if not switched:
        return None
    pairs = [{k.a, k.b} for k in switched]
    ends = next(e for pole in function_poles(model, function) if (e := {x.id for x in pole.ends}) in pairs)
    return link_state(model, function.id, switched[pairs.index(ends)].id)


def _throw_shape(model: Model, function: Function) -> str:
    """`make+make` when a pole's common closes to two make throws and no break throw, else `break+make`."""
    two_makes = any(len(t.makes) == _TWO_MAKES and not t.breaks for t in changeover_throws(model, function.id))
    return TWO_MAKE_THROWS if two_makes else BREAK_MAKE_THROWS


def _facts(model: Model, function: Function) -> Facts:
    template = function.template
    protection = None if template is None else function_templates(model)[template].protection_type
    operator = operated_by(model, function.id)
    return Facts(
        function.kind.value,
        _rest(model, function),
        None if protection is None else protection.value,
        template_gender(model, template),
        None if operator is None else operator.name.lower(),
        port_shape([port_name(model, p) for p in function_ports(model, function.id)]),
        link_fact(model, function),
        _throw_shape(model, function),
    )


def _shape(model: Model, function: Function, found: tuple[Pole, ...]) -> Shape:
    """The pole count and pole pairs `poles_and_pairs` gives, and each changeover port's throw."""
    names = [(p.ends[0].name, p.ends[1].name) for p in found]
    linked: UnionFind[str] = UnionFind()
    for line, load in names:
        linked.union(line, load)
    groups: dict[str, list[tuple[str, str]]] = {linked.find(a): [] for a, _ in names}
    for line, load in names:
        groups[linked.find(line)].append((line, load))
    pairs = tuple((i, g[0][0], g[0][1]) for i, g in enumerate(groups.values()) if len({n for pole in g for n in pole}) == _PAIR_NAMES)
    return Shape(len(groups) or 1, pairs, _throws(model, function, found))


def _throws(model: Model, function: Function, found: tuple[Pole, ...]) -> dict[str, tuple[str, int, int]]:
    """Each changeover port name to its throw, the pole of its common and its place among that pole's throws of the role."""
    names = {pid: p.name for pid, p in terminals(model).items()}
    first: dict[str, int] = {}
    for index, pole in enumerate(found):
        for end in pole.ends:
            first.setdefault(end.name, index)
    poles = sorted(changeover_throws(model, function.id), key=lambda t: first[names[t.common]])
    thrown: dict[str, tuple[str, int, int]] = {}
    for index, pole in enumerate(poles):
        thrown[names[pole.common]] = ("common", index, 0)
        thrown.update((names[p], ("break", index, nth)) for nth, p in enumerate(pole.breaks))
        thrown.update((names[p], ("make", index, nth)) for nth, p in enumerate(pole.makes))
    return thrown


def _bind_part(part: Part, symbol: str, at: tuple[Model, set[str], LibrarySymbol], taken: set[str]) -> dict[Id[Terminal], str]:
    """The symbol port of each model port of `part`, none already in `taken`."""
    model, symbol_ports, drawn = at
    names = {pid: terminals(model)[pid].name for pid in function_ports(model, part.function)}
    through = {}
    ends = through_ports(drawn, part.shape.poles)
    if ends is not None:
        for index, first, second in part.shape.pairs:
            prefix = pole_prefix(index, part.shape.poles)
            through[first] = prefix + ends[0]
            through[second] = prefix + ends[1]
    bound = {}
    for pid, name in names.items():
        at_part = Target(symbol_ports, through, len(names))
        chosen = port_of(name, part.shape, part.port_map, at_part)
        if chosen not in symbol_ports or chosen in taken or chosen in bound.values():
            raise PortMissingError(part.function, name, symbol, symbol_key(model, part.function))
        bound[pid] = chosen
    return bound


def bind(symbol: str, parts: tuple[Part, ...], model_and_library: tuple[Model, Library]) -> tuple[str, int, frozendict[Id[Terminal], str]]:
    """The symbol, its pole count and the port binding of every part (one function, or a gang)."""
    model, library = model_and_library
    poles = parts[0].shape.poles
    drawn = library_symbol(library, symbol, poles)
    symbol_ports = {p.id for p in drawn.ports if not is_mating_port(p.id)}
    bound: dict[Id[Terminal], str] = {}
    for part in parts:
        bound.update(_bind_part(part, symbol, (model, symbol_ports, drawn), set(bound.values())))
        refuse_joined(model, part.function, bound, ports_at_one_node(symbol_shape(drawn, library)))
    return symbol, poles, frozendict(bound)


def _parts(
    model: Model,
    table: Mapping[Id[Function], Function],
    function: Function,
    port_map: frozendict[str, str],
    gang: PoleGang | None,
) -> tuple[Part, ...]:
    """The function's binding part; a gang binds every member as one pole of the lead's symbol."""
    if gang is None:
        shape = _shape(model, function, function_poles(model, function))
        return (Part(function.id, shape, port_map),)
    parts = []
    for pole, member in enumerate(table[f] for f in gang.members):
        shape = _shape(model, member, function_poles(model, member))
        parts.append(
            Part(
                member.id,
                member_of(shape, pole, gang.poles),
                port_map if pole == 0 else frozendict(),
            )
        )
    return tuple(parts)


def _pick(bound: tuple[str, int, frozendict[Id[Terminal], str]], gang: PoleGang | None) -> Pick:
    """The pick of a bound symbol; a gang's later members ride on its lead."""
    return Pick(*bound, () if gang is None else gang.members[1:])


def hidden_functions(model: Model) -> frozenset[Id[Function]]:
    """The spare functions of a hiding unit, but connectors and terminals (their own views decide), are left off (model-0120)."""
    spare = (c.symbol.function for c in carried_functions(model, wired=connected_ports(model)) if c.reason is CarriedReason.SPARE and c.symbol)
    return frozenset(f for f in spare if not (function_role(model, f).terminal or function_role(model, f).pin_group) and hides_unused_pins(model, f))


def left_off_functions(model: Model) -> frozenset[Id[Function]]:
    """The schematic functions no symbol draws by choice: an accessory's own and a hiding unit's spare ones."""
    return frozenset({*accessory_functions(model), *hidden_functions(model)})


def drawn_functions(model: Model) -> list[Id[Function]]:
    """The drawn functions in schematic order: an accessory's own and a hiding unit's spare ones are not drawn."""
    left_off = left_off_functions(model)
    return [f for f in schematic_functions(model) if f not in left_off]


def _scope(model: Model) -> tuple[list[Id[Function]], Mapping[Id[Function], Function]]:
    """The drawn functions in order, and every function by id."""
    return drawn_functions(model), functions(model)


def _views(model: Model, order: list[Id[Function]]) -> dict[Id[Function], str | None]:
    """How each function is viewed: `CHANNEL` (a box function), `PINS` or `None` (drawn alone)."""
    pins = set(pin_functions(model, order))
    return {f: PINS if f in pins else CHANNEL if (role := function_role(model, f)).pin_group or role.channel else None for f in order}


def pin_functions(model: Model, order: list[Id[Function]] | None = None) -> list[Id[Function]]:
    """The drawn connectors shown as single pins (`derive.connector_view`)."""
    return [
        f
        for f in (drawn_functions(model) if order is None else order)
        if function_role(model, f).pin_group and connector_view(model, f) is ConnectorView.PINS
    ]


def _raw_choices(model: Model, order: list[Id[Function]], table: Mapping[Id[Function], Function]) -> dict[Id[Function], Choice]:
    """The symbol key and port map the choice or the table gives each function a symbol may draw."""
    viewed = _views(model, order)
    return {f: symbol_for(model, table[f], items(model)[table[f].item].part, _facts(model, table[f])) for f in order if viewed[f] != CHANNEL}


def _chosen(
    model: Model,
    library: Library,
    order: list[Id[Function]],
    table: Mapping[Id[Function], Function],
) -> dict[Id[Function], Choice]:
    """The choices, a key the library lacks as none: that function draws as a box (el-0039)."""
    return {
        f: (None, pm) if key and (is_generic_box(key) or is_unknown(library, key)) else (key, pm)
        for f, (key, pm) in _raw_choices(model, order, table).items()
    }


def unknown_symbols(model: Model, library: Library) -> dict[Id[Function], str]:
    """Each function whose chosen symbol key `library` lacks, with that key."""
    return {f: key for f, (key, _) in _raw_choices(model, *_scope(model)).items() if key is not None and is_unknown(library, key)}


def _alone(
    model: Model,
    library: Library,
    order: list[Id[Function]],
    table: Mapping[Id[Function], Function],
) -> tuple[dict[Id[Function], Pick], list[Function], list[Function], dict[Id[Function], Choice]]:
    """The picks of the functions a symbol draws alone, those no symbol draws, and the channels."""
    viewed = _views(model, order)
    chosen = _chosen(model, library, order, table)
    gangs = {g.lead: g for g in pole_gangs(model, frozenset(order)) if chosen.get(g.lead, (None,))[0]}
    later = {m for gang in gangs.values() for m in gang.members[1:]}
    kit: dict[Id[Function], Pick] = {}
    boxed: list[Function] = []
    for function in (table[f] for f in chosen if f not in later and viewed[f] is None):
        symbol, port_map = chosen[function.id]
        if symbol is None:
            boxed.append(function)
        else:
            gang = gangs.get(function.id)
            parts = _parts(model, table, function, port_map, gang)
            kit[function.id] = _pick(bind(symbol, parts, (model, library)), gang)
    pins = {f: c for f, c in chosen.items() if viewed[f] == PINS}
    return kit, boxed, [table[f] for f in order if viewed[f] == CHANNEL], pins


def symbol_kit(model: Model, library: Library) -> SymbolKit:
    """The pick of each function of `model` a symbol draws alone (choice, then the table).

    `library` is the build's: the symbols are bound by the ports it holds (SETTINGS ST4). A pole
    group is the lead's pick, with the other members listed and bound as its later poles. A PLC
    channel or a connector joins the generic boxes (`symbol_boxes`), which read
    `derive.connected_ports` (el-0014).
    """
    order, table = _scope(model)
    kit, boxed, channels, pins = _alone(model, library, order, table)
    wired = connected_ports(model)
    boxes = box_picks(model, [*boxed, *channels], {c.id for c in channels}, wired)
    return frozendict({**named_picks(model, table, kit, wired), **boxes, **pin_picks(model, library, pins)})
