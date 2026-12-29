"""What a `SYSTEM` document's `keep_units` and `keep_items` leave out of the system (SDP-R2B).

The kept members and all they own stay, and every other unit and item goes, except a loose cable or
harness (a top-level one in no unit), which is judged by the parts its conductor ends lie on.
Reached as `fransys_model.derive.left_out.<name>`, not re-exported from `derive/__init__.py`.
"""

import dataclasses

from fransys_model.derive.facts.children import children_index
from fransys_model.derive.facts.closure import net_of
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.item_predicates import cable_items
from fransys_model.derive.facts.junctions import junction_at
from fransys_model.derive.facts.net_facts import net_potential
from fransys_model.derive.facts.roles import function_role
from fransys_model.derive.facts.system_document import is_keep_document
from fransys_model.derive.facts.unit_index import descendants, item_unit, unit_index
from fransys_model.derive.facts.units import is_harness, is_owned_plug, item_root
from fransys_model.kernel import index_ids
from fransys_model.vocab.tables import conductors, documents, functions, items, mates, nodes, terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.connectivity import Node
lazy from fransys_model.vocab.core import Function, Item, Terminal, Unit
lazy from fransys_model.vocab.document import Document

from .cable_end_rank import cable_end_owner
from .memo import Memo
from .wire_harness import harness_of_wire


@dataclasses.dataclass(frozen=True, slots=True)
class LeftOut:
    """The units, items and potentials a document drops; `cables` are the cables among `items`."""

    units: frozenset[Id[Unit]] = frozenset()
    items: frozenset[Id[Item]] = frozenset()
    cables: frozenset[Id[Item]] = frozenset()
    potentials: frozenset[Id[Node]] = frozenset()


def _owned(model: Model, roots: set[Id[Item]]) -> set[Id[Item]]:
    """`roots` and all they own."""
    return roots.union(*(descendants(children_index(model), root) for root in roots))


def _lies_on(model: Model, mated: frozendict[Id[Function], tuple[Id[Function], ...]], port: Id[Terminal]) -> set[Id[Item]]:
    """The parts the conductor end at `port` lies on; a plug of a cable or harness lies on what it is mated with."""
    port = junction_at(model, port)
    item, function = item_of_port(model, port), terminals(model)[port].function
    if not (function_role(model, function).pin_group and is_owned_plug(model, item)):
        return {cable_end_owner(model, item)}
    partners = (functions(model)[partner].item for partner in mated.get(function, ()))
    return {cable_end_owner(model, other) for other in partners if not is_owned_plug(model, other)}


def _reaches(lies: frozendict[Id[Item], tuple[Id[Item], ...]], holders: set[Id[Item]], kept: set[Id[Item]], gone: set[Id[Item]]) -> bool:
    """Whether the ends of the holders' conductors lie on a kept part and none on a dropped one (R6404)."""
    on = {part for holder in holders for part in lies.get(holder, ())}
    return bool(on & kept) and not on & gone


def _loose_dropped(model: Model, loose: set[Id[Item]], kept: set[Id[Item]], gone: set[Id[Item]]) -> set[Id[Item]]:
    """What the `loose` cables and harnesses drop: a cable by its cores, a harness by its cables, else by its wires."""
    mated = index_ids(pair for m in mates(model).values() for pair in ((m.a, m.b), (m.b, m.a)))
    runs = ((at, c) for c in conductors(model).values() if (at := c.carrier or harness_of_wire(model, c.id)))
    lies = index_ids((at, part) for at, c in runs for port in (c.a, c.b) for part in _lies_on(model, mated, port))
    lost: set[Id[Item]] = set()
    for root in loose:
        held = _owned(model, {root})
        cables = held & cable_items(model)
        live = {cable for cable in cables if _reaches(lies, {cable}, kept, gone)}
        stands = root in live if root in cables else bool(live) or (not cables and _reaches(lies, held, kept, gone))
        lost |= _owned(model, cables - live) if stands else held
    return lost


def _left_out(model: Model, document: Id[Document]) -> LeftOut:
    """What the document `document` (its id) leaves out; nothing when it keeps no unit and no item."""
    record = documents(model)[document]
    if not is_keep_document(model, document):
        return LeftOut()
    index = unit_index(model)
    kept = _owned(model, set(record.keep_items).union(*(index.items_of[unit] for unit in record.keep_units)))
    tops = {item for item in items(model) if item_root(model, item) == item and item_unit(model, item) is None}
    loose = {item for item in tops - kept if item in cable_items(model) or is_harness(model, item)}
    gone = {item for item in items(model) if item_root(model, item) not in loose} - kept
    lost = frozenset((gone | _loose_dropped(model, loose, kept, gone)) - kept)
    wired = {n: {item_of_port(model, end) for p in net.ports if (at := net_of(model, p)) for end in at.ports} for n, net in nodes(model).items()}
    potentials = frozenset(n for n, on in wired.items() if net_potential(model, n) is not None and on and on <= lost)
    units = frozenset(index.subtree_of).difference(*(index.subtree_of[unit] for unit in record.keep_units))
    return LeftOut(units=units, items=lost, cables=lost & cable_items(model), potentials=potentials)


left_out = Memo(_left_out)
