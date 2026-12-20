"""Builders for the current-chain tests: strings of two-port devices on a `Plant`.

Invented data only. Every device is an item `key` with one function `f`; a hub is a one-port
wiring point, so several ports may be wired to one node. A device is rated in DC and in AC, and
"""

from typing import TYPE_CHECKING

from rating_plant import figures, rated, states_block
lazy from plant import Plant

from fransys_model.elecdef import Fuse, LinkKind, Range, Role, Side, Unit
from fransys_model.kernel import make_id
from fransys_model.vocab import Operating, OperatingFacet, PartRatingFacet
from fransys_model.vocab.enums import FunctionKind, TerminalBoundary
from fransys_model.vocab.templates import FunctionTemplate, TerminalTemplate

if TYPE_CHECKING:
    from collections.abc import Sequence

    from fransys_model.kernel import Id
    from fransys_model.vocab.core import Terminal
    from fransys_model.vocab.templates import Part

Ports = tuple["Id[Terminal]", "Id[Terminal]"]


def rate(
    plant: Plant,
    key: str,
    amps: str | None,
    *,
    amps_ac: str | None = None,
) -> Id[Part]:
    """The part of item `key`, rated `amps` DC and `amps_ac` AC when given."""
    part = plant.part(key)
    if amps is not None or amps_ac is not None:
        facet = PartRatingFacet(id=make_id(PartRatingFacet, (key,)), key=(key,), subject=part, rating=rated(amps_ac=amps_ac, amps_dc=amps))
        plant.add(facet)
    return part


def device(  # noqa: PLR0913 -- one keyword per thing a test varies
    plant: Plant,
    key: str,
    *,
    amps: str | None = None,
    amps_ac: str | None = None,
    limit: str | None = None,
    limit_ac: str | None = None,
    link: LinkKind | None = None,
    kind: FunctionKind = FunctionKind.GENERIC,
    partial: bool = False,
    sided: bool = False,
    rails: Sequence[Sequence[str]] = (),
) -> Ports:
    """Item `key`: one function `f` with ports `1` and `2`, rated `amps`, limited `limit`.

    The `_ac` keywords give the AC values. With `link` the two pins are tied by an internal
    link of that kind; `sided` puts them on line and load; without, the function is a two-port source or load. `rails` names, per
    """
    part = rate(plant, key, amps, amps_ac=amps_ac)
    template = FunctionTemplate(id=make_id(FunctionTemplate, (key, "f")), key=(key, "f"), part=part, name="f", kind=kind)
    pins = [
        TerminalTemplate(
            id=make_id(TerminalTemplate, (key, "f", name)),
            key=(key, "f", name),
            function=template.id,
            name=name,
            boundary=TerminalBoundary.GENERIC,
            side=side if sided else None,
        )
        for name, side in (("1", Side.A), ("2", Side.B))
    ]
    plant.add(template, *pins)
    if partial:
        states_block(plant, template.id, Fuse(breaking_capacity=(Range(Role.RATED, min=Unit.A(4000)),)))
    if link is not None:
        plant.link(pins[0], pins[1], link, key=f"link-{key}")
    if limit is not None or limit_ac is not None:
        operating = Operating(max_current=figures(Unit.A, limit_ac, limit))
        facet_id = make_id(OperatingFacet, (key,))
        plant.add(OperatingFacet(id=facet_id, key=(key,), subject=template.id, operating=operating))
    function = plant.function(plant.item(key, part=part), "f", template=template.id, kind=kind)
    ports = (
        plant.port(function, "1", template=pins[0].id),
        plant.port(function, "2", template=pins[1].id),
    )
    for index, (port, potentials) in enumerate(zip(ports, rails, strict=False)):
        for potential in potentials:
            plant.net(f"{key}-{index}-{potential}", (port,), potential=potential)
    return ports
