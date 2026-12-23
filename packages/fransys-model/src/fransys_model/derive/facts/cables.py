"""The cable-product facts: a cable's product, its core counts, and where they fail the product."""

from fransys_model.derive.facts.cores import conductor_count, core_colour_at, core_count, cores_past_product, is_core
from fransys_model.derive.facts.item_predicates import is_cable
from fransys_model.derive.facts.potentials import on_pe_net
from fransys_model.elecdef import core_colour
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab.colours import RESERVED_CODES
from fransys_model.vocab.facets.cable import CableProductFacet, CoreFacet, OpenCoreFacet
from fransys_model.vocab.tables import conductors, facets_of, items
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Item, Terminal
lazy from fransys_model.vocab.templates import Part


@digest_cached(DIGEST_CACHE_SIZE)
def cable_products_by_part(model: Model) -> frozendict[Id[Part], CableProductFacet]:
    """Every `CableProductFacet` by the part it describes, built once per model digest.

    The facet's `unique=True` allows at most one per part, so no first-match tie-break is needed.
    """
    return frozendict({f.subject: f for f in facets_of(model, CableProductFacet).values()})


def cable_product(model: Model, item: Id[Item]) -> CableProductFacet | None:
    """The `CableProductFacet` of `item`'s part, `None` when `item` is unknown or has none."""
    record = items(model).get(item)
    return None if record is None or record.part is None else cable_products_by_part(model).get(record.part)


def _conductor_core(model: Model, cable: Id[Item], index: int) -> bool:
    """Whether core `index` of `cable` is a conductor core: a screen is none; an unknown core counts."""
    product = cable_product(model, cable)
    colour = None if product is None else core_colour_at(product, index)
    return colour is None or colour != RESERVED_CODES["shield"]


def connected_screens(model: Model) -> tuple[tuple[Id[OpenCoreFacet] | Id[CoreFacet], Id[Item], int], ...]:
    """Each screen of a cable's product on one pin or two, as (core facet, cable, core index)."""
    wires = conductors(model)
    found: list[tuple[Id[OpenCoreFacet] | Id[CoreFacet], Id[Item], int]]
    found = [(f.id, f.subject, f.index) for f in facets_of(model, OpenCoreFacet).values() if f.at is not None]
    for f in facets_of(model, CoreFacet).values():
        wire = wires.get(f.subject)
        if wire is not None and wire.carrier is not None:
            found.append((f.id, wire.carrier, f.index))
    return tuple(t for t in found if not _conductor_core(model, t[1], t[2]))


def open_core_is_spare(model: Model, colour: str, at: Id[Terminal] | None) -> bool:
    """Whether an open core of `colour` landing at `at` is a spare: not a screen, not earthed.

    A core landing on a port of the PE net is a protective core earthed at that port. The author
    joins a PE-role port to the PE net (author-0044), so a PE-role port off it is not earthed.
    """
    return colour != RESERVED_CODES["shield"] and not (at is not None and on_pe_net(model, at))


def protective_cores_unterminated(model: Model) -> tuple[OpenCoreFacet, ...]:
    """Each open core of a protective colour that `open_core_is_spare` would print spare: on no pin, or on a pin off the PE net."""
    found = []
    for facet in facets_of(model, OpenCoreFacet).values():
        product = cable_product(model, facet.subject)
        colour = None if product is None else core_colour_at(product, facet.index)
        read = None if colour is None else core_colour(colour)
        if colour is not None and read is not None and read.protective and open_core_is_spare(model, colour, facet.at):
            found.append(facet)
    return tuple(found)


@digest_cached(DIGEST_CACHE_SIZE)
def core_counts(model: Model) -> frozendict[Id[Item], int]:
    """Conductor cores per cable: its wired cores plus its open cores, a screen in neither."""
    counts: dict[Id[Item], int] = {}
    indexes = {f.subject: f.index for f in facets_of(model, CoreFacet).values()}
    for conductor in conductors(model).values():
        index = indexes.get(conductor.id)
        if is_core(model, conductor.id) and conductor.carrier is not None and (index is None or _conductor_core(model, conductor.carrier, index)):
            counts[conductor.carrier] = counts.get(conductor.carrier, 0) + 1
    for opened in facets_of(model, OpenCoreFacet).values():
        if _conductor_core(model, opened.subject, opened.index):
            counts[opened.subject] = counts.get(opened.subject, 0) + 1
    return frozendict(counts)


@digest_cached(DIGEST_CACHE_SIZE)
def wired_cores_past_product(model: Model) -> tuple[tuple[Id[Item], Id[Conductor], int, int], ...]:
    """Each wired core numbered beyond its product, as (cable, core, index, product core count)."""
    found = []
    for facet in facets_of(model, CoreFacet).values():
        core = conductors(model).get(facet.subject)
        if core is None or core.carrier is None:
            continue
        product = cable_product(model, core.carrier)
        if product is not None and cores_past_product(core_count(product), facet.index):
            found.append((core.carrier, core.id, facet.index, core_count(product)))
    return tuple(found)


@digest_cached(DIGEST_CACHE_SIZE)
def core_count_gaps(model: Model) -> tuple[tuple[Id[Item], Id[CableProductFacet], int, int], ...]:
    """Each cable whose conductor-core count differs from its product's, as (cable, product, have, want)."""
    found = []
    for cable in items(model).values():
        product = cable_product(model, cable.id) if is_cable(model, cable.id) else None
        have = core_counts(model).get(cable.id, 0)
        if product is not None and have != conductor_count(product):
            found.append((cable.id, product.id, have, conductor_count(product)))
    return tuple(found)
