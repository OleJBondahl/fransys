"""Invented plants for the query tests: strips, PLC racks, cables, boards, trees.

Every id comes from `make_id` over a key the caller chooses; nothing names a real project.
"""

import dataclasses
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from fransys_model.kernel import Id, Model, make_id
from fransys_model.vocab.core import Function, Item, Port
from fransys_model.vocab.enums import (
    ConductorKind,
    FunctionKind,
    PartCategory,
    PortBoundary,
)
from fransys_model.vocab.facets.plc import PlcChannelFacet
from fransys_model.vocab.facets.terminal import TerminalFacet
from fransys_model.vocab.facets.wire import WireFacet
from fransys_model.vocab.templates import FunctionTemplate, Part
lazy from fransys_model.elecdef import Signal

if TYPE_CHECKING:
    from plant import Plant

    from fransys_model.vocab.connectivity import Net


@dataclasses.dataclass(frozen=True)
class Terminal:
    """A terminal item and its two ports."""

    item: Id[Item]
    internal: Id[Port]
    external: Id[Port]


def make_terminal(plant: Plant, strip_key: str, label: str, *, group: str, index: int) -> Terminal:
    """A terminal under the strip item keyed `strip_key`, which the caller adds."""
    key = (strip_key, label)
    item = Item(
        id=make_id(Item, key),
        key=key,
        part=None,
        parent=make_id(Item, (strip_key,)),
        position=None,
        tag=f"{group}:{index}",
        description="Invented",
        installed=True,
    )
    function = Function(
        id=make_id(Function, (*key, "terminal")),
        key=(*key, "terminal"),
        item=item.id,
        template=None,
        name="terminal",
        kind=FunctionKind.TERMINAL,
    )
    ports = [
        Port(
            id=make_id(Port, (*function.key, role.value)),
            key=(*function.key, role.value),
            function=function.id,
            template=None,
            name=role.value,
            boundary=role,
        )
        for role in (PortBoundary.INTERNAL, PortBoundary.EXTERNAL)
    ]
    facet = TerminalFacet(
        id=make_id(TerminalFacet, (*key, "facet")),
        key=(*key, "facet"),
        subject=item.id,
        group=group,
        index=index,
    )
    plant.add(item, function, *ports, facet)
    return Terminal(item.id, ports[0].id, ports[1].id)


def make_pin(plant: Plant, key: str, designation: str | None, *, parent: Id[Item] | None = None) -> Id[Port]:
    """A numbered item with one function and one port `1`."""
    item = plant.item(key, designation=designation, parent=parent)
    return plant.port(plant.function(item, "f"), "1")


def item_of(plant: Plant, port: Id[Port]) -> Id[Item]:
    """The item that owns `port`."""
    function = next(r for r in plant.records if isinstance(r, Port) and r.id == port).function
    return next(r for r in plant.records if isinstance(r, Function) and r.id == function).item


def make_strip(plant: Plant) -> tuple[Id[Item], tuple[Terminal, ...]]:
    """Strip `x1`: L 2, L 1 and N 1 (authored in that order), one jumper L1-L2, one wire."""
    strip = plant.item("x1", designation="X1")
    l2 = make_terminal(plant, "x1", "t-l2", group="L", index=2)
    l1 = make_terminal(plant, "x1", "t-l1", group="L", index=1)
    n1 = make_terminal(plant, "x1", "t-n1", group="N", index=1)
    plant.wire(l1.internal, l2.internal, key="x1-jumper", kind=ConductorKind.BRIDGE)
    plant.wire(make_pin(plant, "field-a", "B1"), l1.external, key="x1-field-a")
    plant.wire(make_pin(plant, "panel-a", "K1"), l1.internal, key="x1-panel-a")
    return strip, (l2, l1, n1)


def make_channels(plant: Plant, key: str, designation: str | None, signals: tuple[Signal, ...]) -> list[Id[Function]]:
    """A numbered module item with one channel function per signal, numbered from 1."""
    part = Part(
        id=make_id(Part, (key, "part")),
        key=(key, "part"),
        mpn=f"EXAMPLE-{key}",
        manufacturer="Example Co",
        description="Invented",
        category=PartCategory.PLC_MODULE,
        class_code="A",
    )
    plant.add(part)
    module = plant.item(key, designation=designation, part=part.id)
    found = []
    for number, signal in enumerate(signals, start=1):
        template = FunctionTemplate(
            id=make_id(FunctionTemplate, (key, "part", f"ch{number}")),
            key=(key, "part", f"ch{number}"),
            part=part.id,
            name=f"ch{number}",
            kind=FunctionKind.PLC_CHANNEL,
        )
        facet = PlcChannelFacet(
            id=make_id(PlcChannelFacet, (key, str(number), "facet")),
            key=(key, str(number), "facet"),
            subject=template.id,
            signal=signal,
            channel=number,
        )
        plant.add(template, facet)
        found.append(plant.function(module, f"ch{number}", template=template.id))
    return found


def reversed_tables(model: Model) -> Model:
    """Tables backwards, under another digest so the model's own cached result is not reused.

    The digest names the model it came from: the caches are keyed by digest alone, so one
    fixed digest for every model would hand one test's cached result to another.
    """
    backwards = dataclasses.replace(
        model,
        digest=f"reversed-{model.digest}",
        tables=type(model.tables)({kind: type(table)(reversed(table.items())) for kind, table in reversed(model.tables.items())}),
    )
    assert list(backwards.tables) != list(model.tables)
    return backwards


def make_part(plant: Plant, key: str, mpn: str, *, category: PartCategory = PartCategory.GENERIC) -> Id[Part]:
    """A part with this `mpn`, generic unless `category` says otherwise."""
    part = Part(
        id=make_id(Part, (key,)),
        key=(key,),
        mpn=mpn,
        manufacturer="Example Co",
        description=f"Invented {key}",
        category=category,
        class_code="K",
    )
    plant.add(part)
    return part.id


def make_labelled(plant: Plant, key: str, a: Id[Port], b: Id[Port], label: str | None) -> Id[Any]:
    """A wire between `a` and `b` with a `wire` facet carrying `label`."""
    conductor = plant.wire(a, b, key=key)
    plant.add(
        WireFacet(
            id=make_id(WireFacet, (key, "facet")),
            key=(key, "facet"),
            subject=conductor,
            colour="black",
            cross_section_mm2=Decimal("0.75"),
            length_mm=None,
            label=label,
        )
    )
    return conductor


def leg_net(plant: Plant, *, wired_to: int | None) -> tuple[Id[Net], Id[Item], list[Id[Port]]]:
    """Net of one port on `src` and two on other items; `src` wired to candidate `wired_to`."""
    src = make_pin(plant, "src", "S1")
    candidates = sorted(make_pin(plant, f"far-{n}", f"F{n}") for n in (1, 2))
    if wired_to is not None:
        plant.wire(src, candidates[wired_to], key="leg")
    net = plant.net("n", (src, *candidates))
    return net, item_of(plant, src), candidates


def with_ext(plant: Plant, record_id: Id[Any], ext: dict[str, Any]) -> None:
    """Give the record `ext` (replaced in place; records are frozen)."""
    record = next(r for r in plant.records if r.id == record_id)
    plant.records.remove(record)
    plant.add(dataclasses.replace(record, ext=frozendict(ext)))
