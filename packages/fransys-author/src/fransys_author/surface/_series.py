"""Surface mixin for `series` and `parallel`; supplies and cables are its two bases."""

from functools import partial
from typing import TYPE_CHECKING, cast
lazy from collections.abc import Callable

from fransys_author._draft_view import records_view
from fransys_author._power import SeriesPower
from fransys_author.errors import AuthorError
from fransys_author.handles import Terminal, TerminalBlock
from fransys_author.surface._bare import bare_series
from fransys_author.surface._carry import refuse_repeated, series_name
from fransys_author.surface._channels import take_channels
from fransys_author.surface._detail_rows import hint_maker
from fransys_author.surface._ends import branches, width_of
from fransys_author.surface._fixed import fixed_count
from fransys_author.surface._pairing import Ends, SeriesBridge, SeriesPart
from fransys_author.surface._partless_end import only_last
from fransys_author.surface._pin_tuple import is_lone_pin
from fransys_author.surface._potential import hops, reached
from fransys_author.surface._rows import AC_N
from fransys_author.surface._strip import TerminalStrip
from fransys_author.surface._supply_rails import _Rails
from fransys_author.surface._throws import turn_throws
from fransys_author.surface._unit_strip import is_unit_strip
from fransys_author.surface._wire import LinkWire, PoleWire, RowWire, WireArg, read_wire
from fransys_model.derive import crosses_unit, item_of_port

if TYPE_CHECKING:
    from fransys_author.surface._ledger import Ledger
    from fransys_author.surface._pairing import Landed
    from fransys_author.surface._potential import Hop, PortId
    from fransys_author.wiring import Follows, Wiring
    from fransys_model.vocab import Terminal as ModelTerminal

type _Maker = Callable[[int], tuple[Callable[..., None], Callable[..., None]]]  # by pole: one wire, a parallel group


def _supply_width(design: Ledger, supply: _Rails, after: tuple[object, ...]) -> int:
    """The phases, or the phases and N, as the first fixed pole count after the supply says (S3)."""
    total = len(supply._rails)
    phases = [rail.name for rail in supply._rails if rail.row is not AC_N]
    if len(phases) == total:
        return total
    for element in after:
        count = None if isinstance(element, _Rails) else width_of(design, element)
        if count is None:
            continue
        if count in (len(phases), total):
            return count
        label = getattr(element, "_label", type(element).__name__)
        msg = (
            f"{label} has {count} pole{'' if count == 1 else 's'}, the path from {supply._name} "
            f"carries {len(phases)} ({', '.join(phases)}) or {total} (with N): run each pole "
            f"between the rails with its own "
            f"fr.series({supply._name}.<rail>, {label}, ..., <rail>), "
            f"or use a {len(phases)}-pole function"
        )
        raise AuthorError(msg)
    return total


def _width(design: Ledger, elements: tuple[object, ...]) -> int:
    for i, element in enumerate(elements):
        width = width_of(design, element)
        if width is None:
            continue
        if isinstance(element, _Rails):
            return _supply_width(design, element, elements[i + 1 :])
        return width
    if (first := next(filter(None, map(fixed_count, elements)), None)) is not None:
        return first
    if all(is_lone_pin(element) or isinstance(element, TerminalStrip) for element in elements):
        return 1  # bare pins and strips alone: one wire between each neighbouring pair
    names = ", ".join(str(getattr(e, "_label", type(e).__name__)) for e in elements if not is_lone_pin(e) and not isinstance(e, TerminalStrip))
    msg = (
        f"these elements set no width: {names}. Name a supply, a rail or a function with poles to set the width, "
        "or wire the pins one by one with fr.series(pin, pin, ...)"
    )
    raise AuthorError(msg)


def _faces_other_unit(design: Ledger, strip: TerminalBlock, around: tuple[object, ...]) -> bool:
    """Whether `strip`, the end of a series, is wired to a pin or terminal of another unit than its own (R1507)."""
    before, after = around
    other = after if before is None else before if after is None else None
    draft = design._engine._design._draft
    if isinstance(other, TerminalBlock):
        item = other.id
    elif isinstance(other, Terminal):
        function = cast("ModelTerminal", draft.record_of(other.id)).function
        item = item_of_port(records_view(draft, other.id, function), other.id)
    else:
        return False
    return crosses_unit(records_view(draft, strip.id, item), strip.id, item)


def _entered(design: Ledger, found: list[Ends], element: object, around: tuple[object, ...]) -> list[Ends]:
    """A strip's hop lands on the side that faces the unit holding the other end (R1507).

    A unit's strip seen from outside, at either end of a series, lands outer. Any other strip
    that starts a series leaves inward, and one after a cable is entered from its outer side.
    """
    if not (isinstance(element, TerminalBlock) or (isinstance(element, SeriesPart) and element._enters_from_field)):
        return found
    before, after = around
    flipped = [Ends(e.load, e.line, e.pe) for e in found]
    if isinstance(element, TerminalBlock) and _faces_other_unit(design, element, around):
        return found if before is None else flipped
    if isinstance(element, TerminalStrip | TerminalBlock) and is_unit_strip(element, design):
        if before is None and not isinstance(after, SeriesBridge):
            return found
        if after is None and not isinstance(before, SeriesBridge):
            return flipped
    if isinstance(before, SeriesBridge) or (before is None and not isinstance(after, SeriesBridge)):
        return flipped
    return found


def _plain_ends(design: Ledger, element: object, width: int, around: tuple[object, object], *, at_edge: bool) -> list[Ends]:
    """The ends of a plain element; a bridged run at either end of the series takes one free side."""
    edge = element._edge_ends(design, width) if at_edge and isinstance(element, TerminalStrip) else None
    return _entered(design, branches(design, element, width) if edge is None else [edge], element, around)


def _resolve(design: Ledger, elements: tuple[object, ...], width: int) -> list[list[Ends]]:
    """The ends of every element; a bridge has none and needs a plain element on each side."""
    only_last(design._pairing_facts, elements)
    refuse_repeated(elements)
    last = len(elements) - 1
    found: list[list[Ends]] = []
    for i, element in enumerate(elements):
        around = (elements[i - 1] if i else None, elements[i + 1] if i < last else None)
        if isinstance(element, SeriesBridge):
            if any(other is None or isinstance(other, SeriesBridge) for other in around):
                msg = "a cable sits between two elements that are not cables"
                raise AuthorError(msg)
            found.append([])
        else:
            found.append(_plain_ends(design, element, width, around, at_edge=i in (0, last)))
    return found


def _follows(landed: list[Landed], found: list[list[Ends]], members: list[PortId]) -> Follows:
    """What a cable landed on `members`: live on the first, PE on the first with a PE port."""
    pe_of = {one.port.id: ends.pe.id for row in found for ends in row if ends.pe for side in (ends.line, ends.load) for one in side}
    first, pe = members[0], next((pe_of[member] for member in members if member in pe_of), None)
    on = [(field, one) for field, one, port in landed if port in {first, pe}]
    once = dict(on)
    return {
        "landed": first,
        "cores": tuple(one for field, one in on if field == "cores"),
        "pe": tuple(pe_of.get(member) for member in members),
        "spare": once.get("spare"),
        "earth": once.get("earth"),
    }


def _wire_group(maker: _Maker, hop: Hop, skip: set[PortId], follows: partial[Follows]) -> set[PortId]:
    """Hand each pole's port groups of a join to the loop maker, without the skipped; the ports touched."""
    touched: set[PortId] = set()
    for pole in range(hop.width if hop.pairs else 0):
        for chain in hop.chains(pole):
            sides = [kept for side in chain if (kept := [port for port in side if port.id not in skip])]
            if sum(map(len, sides)) > 1:
                first = chain[0][0].id  # a cable lands on the first listed member of the group beside it
                beside = hop.b != hop.a + 1 and first not in skip
                maker(pole)[1](sides, follows=follows([port.id for port in sides[0]]) if beside else None)
                touched |= {port.id for side in sides for port in side}
    return touched


def _wire_hops(maker: _Maker, joins: list[Hop], skip: set[PortId], follows: partial[Follows]) -> set[PortId]:
    """Wire each join, all but the pair a cable lands; a common a series wired is skipped (S7).

    A join of a parallel group is handed on as its port groups, one record per pole. Returns the port ids touched.
    """
    touched: set[PortId] = set()
    for hop in joins:
        if max(hop.counts) == 1:
            for pole, (port_a, port_b) in enumerate(hop.pairs):
                if not {port_a.id, port_b.id} & skip:
                    maker(pole)[0](port_a, port_b)
                    touched |= {port_a.id, port_b.id}
            continue
        touched |= _wire_group(maker, hop, skip, follows)
    return touched


def _commons(elements: tuple[object, ...]) -> set[PortId]:
    """The common ports of every changeover throw in the series."""
    return {port.id for element in elements for port in getattr(element, "_commons", ())}


def _read(design: Ledger, wire: WireArg, width: int) -> Wiring | RowWire | PoleWire | LinkWire:
    """`wire=` read once; a per-pole tuple must give one spec for each of the `width` poles."""
    read = read_wire(design, wire)
    if isinstance(read, PoleWire) and len(read.wirings) != width:
        msg = f"wire= has {len(read.wirings)} specs but the series has {width} poles: give one (colour, size) per pole, or one (colour, size) for all"
        raise AuthorError(msg)
    return read


def _maker(design: Ledger, wire: Wiring | RowWire | PoleWire | LinkWire, *, power: SeriesPower) -> _Maker:
    """Per pole, what writes one wire and what writes a parallel group's: a link, a `(colour, size)`, else a hint."""
    if isinstance(wire, LinkWire):
        engine = design._engine
        return lambda _p: (partial(engine.link, kind=wire.link), partial(engine._link_loop, kind=wire.link))
    if isinstance(wire, PoleWire):
        return lambda pole: (wire.wirings[pole], wire.wirings[pole]._loop)
    if not isinstance(wire, RowWire):
        return lambda _p: (wire, wire._loop)
    hinted = hint_maker(design, wire, power=power)
    return lambda _p: hinted


def _bridged_side(members: list[Ends]) -> Ends:
    """The first listed member's ends, with the PE port of the first member that has one (R7095)."""
    return members[0]._replace(pe=next((ends.pe for ends in members if ends.pe), None))


def _land_bridges(design: Ledger, elements: tuple[object, ...], found: list[list[Ends]]) -> list[Landed]:
    """Hand each bridge its two neighbours and their ends, and the series' name."""
    series = series_name(elements)
    landed: list[Landed] = []
    for i, element in enumerate(elements):
        if isinstance(element, SeriesBridge):
            before, after = (elements[i - 1], _bridged_side(found[i - 1])), (elements[i + 1], _bridged_side(found[i + 1]))
            landed += element._series_between(design, before, after, series)
    return landed


def wire_series(design: Ledger, elements: tuple[object, ...], wire: WireArg, node: str | None) -> None:
    """Wire `elements` end to end in `design`: the body of `fr.series`."""
    elements = turn_throws(bare_series(design, take_channels(design, elements)))
    width = _width(design, elements)
    found = _resolve(design, elements, width)
    commons, joins = _commons(elements), hops(elements, found)
    power = SeriesPower(getattr(elements[0], "_whole_supply", False), frozenset(reached(found[:1])), frozenset(reached(found)))
    design._engine._design._series.append(power)
    maker = _maker(design, _read(design, wire, width), power=power)
    landed = _land_bridges(design, elements, found)
    touched = _wire_hops(maker, joins, commons & design._wired_commons, partial(_follows, landed, found))
    if node is not None:  # the pins of every join, skipped or not, join the node
        design._engine.series_net(node, *(port for hop in joins for pair in hop.pairs for port in pair))
    design._wired_commons |= commons & touched
