"""The one index of the rating facets of a model digest, and a function's breaking block.

Decisions model-0079 and model-0381. Built by a single pass over `facets_of` for each digest and cached on it
(`digest_cached`); below `roles`, which reads `function_block`.
"""

import dataclasses

from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, Origin, digest_cached
from fransys_model.vocab.enums import RatingFrom
from fransys_model.vocab.facets.rating import (
    BlockFacet,
    OperatingFacet,
    PartRatingFacet,
    RatingFacet,
)
from fransys_model.vocab.tables import facets_of, functions
lazy from fransys_model.elecdef import Block, Rating
lazy from fransys_model.vocab.core import Function
lazy from fransys_model.vocab.operating import Operating
lazy from fransys_model.vocab.templates import FunctionTemplate, Part


@dataclasses.dataclass(frozen=True, slots=True)
class _Index:
    """The facet kinds of one model digest, each by its subject's id."""

    template_ratings: frozendict[Id[FunctionTemplate], Rating]
    part_ratings: frozendict[Id[Part], Rating]
    blocks: frozendict[Id[FunctionTemplate], Block]
    operating: frozendict[Id[FunctionTemplate], Operating]
    rating_facets: frozendict[Id[FunctionTemplate] | Id[Part], Id[RatingFacet] | Id[PartRatingFacet]]


@digest_cached(DIGEST_CACHE_SIZE)
def rating_index(model: Model) -> _Index:
    part_ratings = {facet.subject: facet.rating for facet in facets_of(model, PartRatingFacet).values()}
    blocks = {facet.subject: facet.block for facet in facets_of(model, BlockFacet).values()}
    return _Index(
        template_ratings=frozendict({facet.subject: facet.rating for facet in facets_of(model, RatingFacet).values()}),
        part_ratings=frozendict(part_ratings),
        blocks=frozendict(blocks),
        rating_facets=frozendict({f.subject: f.id for f in (*facets_of(model, PartRatingFacet).values(), *facets_of(model, RatingFacet).values())}),
        operating=frozendict({facet.subject: facet.operating for facet in facets_of(model, OperatingFacet).values()}),
    )


def function_block(model: Model, function: Id[Function]) -> Block | None:
    """The elecdef block of `function`'s template that states breaking figures; `None` for none."""
    record = functions(model).get(function)
    return None if record is None or record.template is None else rating_index(model).blocks.get(record.template)


def template_operating(model: Model, template: Id[FunctionTemplate] | None) -> Operating | None:
    """The operating envelope a function template states; `None` for no template or no facet."""
    return None if template is None else rating_index(model).operating.get(template)


@dataclasses.dataclass(frozen=True, slots=True)
class RatingSource:
    """The rating a function has, which record states it, and where that record was authored."""

    rating: Rating
    rating_from: RatingFrom
    origin: Origin | None


def rating_source(model: Model, template: Id[FunctionTemplate] | None, part: Id[Part] | None) -> RatingSource | None:
    """The one home of "the template's rating, else the part's"; `None` when neither states one.

    A template rating replaces the part's whole. Rows per template and checks per function both read this.
    """
    index = rating_index(model)
    if template is not None and (rating := index.template_ratings.get(template)) is not None:
        return RatingSource(rating, RatingFrom.FUNCTION, model.origin_of(index.rating_facets[template]))
    if part is not None and (rating := index.part_ratings.get(part)) is not None:
        return RatingSource(rating, RatingFrom.PART, model.origin_of(index.rating_facets[part]))
    return None
