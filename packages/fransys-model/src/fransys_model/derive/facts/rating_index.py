"""A function's breaking block, read from the block facets of a model digest.

Decisions model-0079 and model-0381. Built by a single pass over `facets_of` for each digest and cached on it
(`digest_cached`); below `roles`, which reads `function_block`.
"""

from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab.facets.rating import BlockFacet
from fransys_model.vocab.tables import facets_of, functions
lazy from fransys_model.elecdef import Block
lazy from fransys_model.vocab.core import Function
lazy from fransys_model.vocab.templates import FunctionTemplate


@digest_cached(DIGEST_CACHE_SIZE)
def _blocks(model: Model) -> frozendict[Id[FunctionTemplate], Block]:
    return frozendict({facet.subject: facet.block for facet in facets_of(model, BlockFacet).values()})


def function_block(model: Model, function: Id[Function]) -> Block | None:
    """The elecdef block of `function`'s template that states breaking figures; `None` for none."""
    record = functions(model).get(function)
    return None if record is None or record.template is None else _blocks(model).get(record.template)
