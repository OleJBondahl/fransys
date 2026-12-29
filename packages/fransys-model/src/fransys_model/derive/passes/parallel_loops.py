"""The parallel-loop pass: each `ParallelLoop` becomes its wires, chained in designation order (R4297).

It runs after numbering, so an untagged member takes its assigned designation. A side is
chained by `parallel_order`; the chain of two sides runs on from one to the next, so the first
side ends at the place the wire goes to and the second starts at the place it comes from. A wire
that is already written the same way is left alone; one written another way is a
`WIRE_ROW_UNRESOLVED` `ERROR`.
"""

import dataclasses
from itertools import pairwise
from typing import TYPE_CHECKING

from fransys_model.derive.order import parallel_order
from fransys_model.derive.passes.wire_rows import WIRE_ROW_UNRESOLVED
from fransys_model.kernel import Finding, Model, evolve, make_id
from fransys_model.vocab.codes import finding
from fransys_model.vocab.connectivity import Conductor, Node
from fransys_model.vocab.facets.cable import OpenCoreFacet
from fransys_model.vocab.facets.wire import WireFacet
from fransys_model.vocab.facets.wire_row_hint import WireRowHint
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.parallel_loop import loop_wire, same_but_block
from fransys_model.vocab.tables import conductors, facets_of, nodes, parallel_loops, terminals

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fransys_model.kernel import Id, Record
    from fransys_model.vocab.core import Terminal
    from fransys_model.vocab.parallel_loop import ParallelLoop

type _Spec = WireFacet | WireRowHint | None
type _Landable = Conductor | OpenCoreFacet | Node


def _chain(model: Model, loop: ParallelLoop) -> Iterator[tuple[Id[Terminal], Id[Terminal]]]:
    first, *rest = loop.sides
    second = rest[0] if rest else ()
    head = parallel_order(model, first, goes_to=second[0] if len(second) == 1 else None)
    return pairwise((*head, *parallel_order(model, second, comes_from=head[-1])))


def _clash(loop: ParallelLoop, conductor: Conductor) -> Finding:
    message = (
        f"the wire from {ref(conductor.a)} to {ref(conductor.b)} is written two ways by two series "
        "that share a parallel group: give both series one wire="
    )
    return finding(WIRE_ROW_UNRESOLVED, (loop.id, conductor.id), message)


def _on(record: _Landable, swap: dict[Id[Terminal], Id[Terminal]]) -> _Landable:
    """`record` with each end that `swap` names moved."""
    if isinstance(record, OpenCoreFacet):
        return record if record.at is None else dataclasses.replace(record, at=swap.get(record.at, record.at))
    if isinstance(record, Node):
        return dataclasses.replace(record, ports=tuple(swap.get(port, port) for port in record.ports))
    return dataclasses.replace(record, a=swap.get(record.a, record.a), b=swap.get(record.b, record.b))


class _Written:
    """The wires of the model and those this pass makes, each with its facet or hint."""

    def __init__(self, model: Model) -> None:
        self.wires = dict(conductors(model))
        self.specs: dict[Id[Conductor], _Spec] = {f.subject: f for kind in (WireFacet, WireRowHint) for f in facets_of(model, kind).values()}
        self.made: list[Record] = []
        self.moved: dict[Id[Record], _Landable] = {}
        self.landable: dict[Id[Record], _Landable] = {**self.wires, **nodes(model), **facets_of(model, OpenCoreFacet)}

    def follow(self, loop: ParallelLoop, landed: Id[Terminal], chain: tuple[tuple[Id[Terminal], Id[Terminal]], ...]) -> None:
        """Move what a cable landed to the first in `chain`, its PE to the first member there with a PE port."""
        swap = {landed: chain[0][0]}
        if (first := next((port for port in loop.pe if port is not None), None)) is not None:
            offers = dict(zip(loop.sides[0], loop.pe, strict=True))
            swap[first] = next(pe for member in (chain[0][0], *(b for _, b in chain)) if (pe := offers[member]) is not None)
        spare = None if loop.spare is None else make_id(OpenCoreFacet, loop.spare)
        for one in (*loop.cores, spare, loop.earth):
            if one is not None:
                old = self.moved.get(one, self.landable[one])
                if (new := _on(old, swap)) != old:
                    self.moved[one] = new

    def add(self, conductor: Conductor, spec: _Spec) -> Conductor | None:
        """Keep a new wire; the wire already there when it is written another way, else `None`."""
        old = self.wires.get(conductor.id)
        if old is None:
            self.wires[conductor.id], self.specs[conductor.id] = conductor, spec
            self.made += [conductor] if spec is None else [conductor, spec]
            return None
        return None if same_but_block(old, conductor) and self.specs.get(conductor.id) == spec else old


def derive_parallel_loops(model: Model) -> tuple[Model, tuple[Finding, ...]]:
    """Write the wires of every `ParallelLoop`; a wire written two ways is an `ERROR` finding.

    A wire already written the same way is skipped, so a second run changes nothing and the
    model comes back as the same object when it holds no loop to write.
    """
    ports = terminals(model)
    written = _Written(model)
    origins = {}
    findings: list[Finding] = []
    for loop in parallel_loops(model).values():
        chain = tuple(_chain(model, loop))
        if loop.landed is not None:
            written.follow(loop, loop.landed, chain)
        for a, b in chain:
            before = len(written.made)
            if (old := written.add(*loop_wire(loop, ports[a], ports[b]))) is not None:
                findings.append(_clash(loop, old))
            origins |= {record.id: model.origins[loop.id] for record in written.made[before:]}
    origins |= {moved: model.origins[moved] for moved in written.moved}
    if not origins:
        return model, tuple(findings)
    evolved = evolve(model, put=[*written.made, *written.moved.values()], remove=written.moved, origin=next(iter(origins.values())))
    return dataclasses.replace(evolved, origins=frozendict({**evolved.origins, **origins})), tuple(findings)
