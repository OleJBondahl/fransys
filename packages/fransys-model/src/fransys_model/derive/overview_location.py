"""The location fold of the system level (O9): boxes folded by the top node of the location aspect.

Each system box falls in the place at the top of its location tree; one line joins two places that
share cables. The fold exists only when the model has two or more top places. Reached as
`derive.location_fold`; `top_place_of` is the stub fold's rule too (model-0199).
"""

from collections import Counter
from typing import Any, cast
lazy from collections.abc import Iterator

from fransys_model.refdef import Aspect
from fransys_model.vocab.tables import aspect_nodes
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.aspects import AspectNode
lazy from fransys_model.vocab.core import Item, Unit

from .designation import location_node_designation, unit_location
from .lookups import effective_placement
from .order import natural_key
from .overview_levels import overview_level
from .overview_names import node_lines
from .rows_overview import LocationBox, LocationFold, LocationLine
from .unit_nodes import chain_up
lazy from .rows import OverviewLevel

__all__ = ["box_place_chain", "location_fold", "location_place_title", "location_texts", "top_place_of"]

_MIN_PLACES = 2


def _roots(model: Model) -> list[Id[AspectNode]]:
    """The location nodes with no parent."""
    return [n.id for n in aspect_nodes(model).values() if n.aspect is Aspect.LOCATION and n.parent is None]


def _top(model: Model, node: Id[AspectNode] | None) -> Id[AspectNode] | None:
    """The root of the location tree holding `node`, `None` for no node."""
    chain = tuple(chain_up(aspect_nodes(model), node))
    return chain[-1] if chain else None


def top_place_of(model: Model, item: Id[Item]) -> Id[AspectNode] | None:
    """The top place of `item`'s location, `None` when it has none or the model has under two."""
    if len(_roots(model)) < _MIN_PLACES:
        return None
    return _top(model, effective_placement(model, item, Aspect.LOCATION))


def box_place_chain(model: Model, box: Id[Unit | Item]) -> tuple[Id[AspectNode], ...]:
    """A box's place and every place above it, the top first: a unit's own location, else the item's."""
    if box.kind == "unit":
        return _chain(model, unit_location(model, cast("Id[Unit]", box)))
    return _chain(model, effective_placement(model, cast("Id[Item]", box), Aspect.LOCATION))


def _chain(model: Model, node: Id[AspectNode] | None) -> tuple[Id[AspectNode], ...]:
    return _root_first(chain_up(aspect_nodes(model), node))


def _root_first(upward: Iterator[Id[AspectNode]]) -> tuple[Id[AspectNode], ...]:
    node = next(upward, None)
    return () if node is None else (*_root_first(upward), node)


def _box_place(model: Model, box: Id[Any]) -> Id[AspectNode] | None:
    """The top place of a system box."""
    return next(iter(box_place_chain(model, box)), None)


def location_place_title(model: Model, place: Id[AspectNode], parent: Id[AspectNode] | None = None) -> str:
    """A place's printed title, its designation then its text on one line (`+ER Engine room`).

    The box prints these as two lines; the overview's panel prints the title. One spelling.
    With `parent`, the designation is the path below it (`+C1 Cabinet`).
    """
    return " ".join(node_lines(model, place, parent))


def _place_box(model: Model, place: Id[AspectNode] | None, members: list[Id[Any]]) -> LocationBox:
    """One place as a box: its designation and description, or "No location"."""
    if place is None:
        return LocationBox(place=None, lines=("No location",), boxes=tuple(members))
    return LocationBox(place=place, lines=node_lines(model, place), boxes=tuple(members))


def _lines(level: OverviewLevel, where: dict[Id[Any], Id[AspectNode] | None], rank: dict[Any, int]) -> tuple[LocationLine, ...]:
    """One line per pair of places that share cables, with those cables."""
    pairs: dict[tuple[Any, Any], set[Id[Item]]] = {}
    wires: Counter[tuple[Any, Any]] = Counter()
    for line in level.lines:
        a, b = sorted((where[line.ref.a], where[line.ref.b]), key=rank.__getitem__)
        if a != b and line.ref.via is not None:
            pairs.setdefault((a, b), set()).add(line.ref.via)
            wires[a, b] += line.count
    return tuple(
        LocationLine(a=a, b=b, count=len(cables), cables=tuple(sorted(cables)), wires=wires[a, b])
        for (a, b), cables in sorted(pairs.items(), key=lambda kv: (rank[kv[0][0]], rank[kv[0][1]]))
    )


def location_fold(model: Model) -> LocationFold | None:
    """The system level folded by top place, or `None` when the model has under two top places.

    A box in no place stands in a "No location" box, last. A line joins two boxes with the number
    of distinct cables between their members; cables inside one place are no line.
    """
    if len(_roots(model)) < _MIN_PLACES:
        return None
    level = overview_level(model, None)
    where = {box.box: _box_place(model, box.box) for box in level.boxes}
    members: dict[Id[AspectNode] | None, list[Id[Any]]] = {}
    for box, place in where.items():
        members.setdefault(place, []).append(box)
    made = [_place_box(model, place, held) for place, held in members.items()]
    made.sort(key=lambda b: (b.place is None, tuple(natural_key(t) for t in b.lines)))
    rank = {box.place: at for at, box in enumerate(made)}
    return LocationFold(boxes=tuple(made), lines=_lines(level, where, rank))


def location_texts(model: Model) -> dict[str, str]:
    """Each location label (the class key) with the designation boxes and panels print for it."""
    texts: dict[str, str] = {}
    for node in aspect_nodes(model).values():
        if node.aspect is Aspect.LOCATION:
            texts.setdefault(node.label.text, location_node_designation(model, node.id))
    return texts
