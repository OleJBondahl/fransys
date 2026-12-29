"""Vocabulary: a parallel group as authored, and the keys of the wires it becomes."""

import dataclasses
from decimal import Decimal
from typing import Final, cast

from fransys_model.kernel import AuthoringKey, Id, Record, SchemaError, Value, make_id, record

from .aspects import AspectNode
from .connectivity import Conductor, Node
from .core import Terminal, Unit
from .enums import ConductorKind
from .facets.wire import WireFacet, wire_facet_key
from .facets.wire_row_hint import RowSpec, WireRowHint, wire_row_hint_key

LINK_KINDS: Final = frozendict({"mount": ConductorKind.MOUNT, "bus": ConductorKind.BUSBAR})
_MOST_SIDES: Final = 2


@record(kind="parallel_loop")
class ParallelLoop:
    """One pole of one series hop with a parallel group, as authored; its wires are derived.

    Example: `fr.parallel(F1, F2, F3)` on one side of a hop. `sides` holds one or two port
    groups, unsorted; `derive_parallel_loops` chains each in designation order and the chain
    ends of two sides. `scope` and `words` start each wire's key. `colour` gives a wire with
    a facet, `rows` a row hint, neither a link of the kind in `words`. `landed` is the port a
    cable beside the group landed `cores` on, `pe` each member's PE port, `earth` and the open
    core keyed `spare` what the cable wrote on the first member with one.
    """

    id: Id[ParallelLoop]
    key: AuthoringKey
    scope: AuthoringKey
    sides: tuple[tuple[Id[Terminal], ...], ...]
    words: tuple[str, ...]
    block: Id[AspectNode] | None = None
    unit: Id[Unit] | None = None
    colour: str | None = None
    cross_section_mm2: Decimal | None = None
    label: str | None = None
    rows: frozendict[str, RowSpec] | None = None
    power: bool = False
    landed: Id[Terminal] | None = None
    cores: tuple[Id[Conductor], ...] = ()
    pe: tuple[Id[Terminal] | None, ...] = ()
    spare: AuthoringKey | None = None
    earth: Id[Node] | None = None
    ext: frozendict[str, Value] = frozendict()

    def __post_init__(self) -> None:
        """Refuse no side, a third side or an empty one."""
        if not (0 < len(self.sides) <= _MOST_SIDES and all(self.sides)):
            msg = "a parallel loop holds one or two sides, none empty"
            raise SchemaError(msg, kind="parallel_loop", record_id=self.id if type(self.id) is Id else None)


def spliced(key: AuthoringKey) -> str:
    """Fold `key` into one segment; length prefixes keep `("a/b", "c")` and `("a", "b/c")` apart."""
    return "/".join(f"{len(segment)}:{segment}" for segment in key)


def sorted_pair(a: AuthoringKey, b: AuthoringKey) -> list[AuthoringKey]:
    """The two keys in sorted order: one record key whichever end the caller names first."""
    return sorted((a, b))


def conductor_key(scope: AuthoringKey, words: tuple[str, ...], a: AuthoringKey, b: AuthoringKey) -> AuthoringKey:
    """The key of the wire or link between the ports `a` and `b` that `scope` writes."""
    first, second = sorted_pair(a, b)
    return (*scope, *words, spliced(first), spliced(second))


def same_but_block(old: Record | None, new: Conductor | ParallelLoop) -> bool:
    """Whether `old` is `new` made before, in another block: the first block stands."""
    return isinstance(old, type(new)) and dataclasses.replace(new, block=old.block) == old


def loop_wire(loop: ParallelLoop, a: Terminal, b: Terminal) -> tuple[Conductor, WireFacet | WireRowHint | None]:
    """The wire or link of `loop` between `a` and `b`, as the author writes one, and its facet or hint."""
    link = loop.words[0] == "link"
    key = conductor_key(loop.scope, loop.words, a.key, b.key)
    conductor = Conductor(
        id=make_id(Conductor, key),
        key=key,
        a=a.id,
        b=b.id,
        kind=LINK_KINDS[loop.words[1]] if link else ConductorKind.WIRE,
        carrier=None,
        block=None if link else loop.block,
        unit=loop.unit,
    )
    if loop.colour is not None:
        facet_key = wire_facet_key(key)
        return conductor, WireFacet(
            id=make_id(WireFacet, facet_key),
            key=facet_key,
            subject=conductor.id,
            colour=loop.colour,
            cross_section_mm2=cast("Decimal", loop.cross_section_mm2),
            length_mm=None,
            label=loop.label,
        )
    if loop.rows is None:
        return conductor, None
    hint_key = wire_row_hint_key(key)
    return conductor, WireRowHint(
        id=make_id(WireRowHint, hint_key),
        key=hint_key,
        subject=conductor.id,
        rows=loop.rows,
        cross_section_mm2=loop.cross_section_mm2,
        label=loop.label,
        power=loop.power,
    )
