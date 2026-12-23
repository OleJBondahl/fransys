"""Which ports carry any connection."""

from fransys_model.derive.facts.joins import joined_ports
from fransys_model.derive.facts.mates import mate_pairs
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, digest_cached
from fransys_model.vocab.facets.cable import OpenCoreFacet
from fransys_model.vocab.tables import HasTables, conductors, facets_of
lazy from fransys_model.vocab.core import Terminal


@digest_cached(DIGEST_CACHE_SIZE)
def wired_ports(model: HasTables) -> frozenset[Id[Terminal]]:
    """Every port a conductor ends on, a header join joins, or an open core lands at."""
    ends = {end for c in conductors(model).values() for end in (c.a, c.b)}
    ends |= joined_ports(model)
    ends |= {port for _, a, b in mate_pairs(model) for port in (a, b)}
    ends |= {f.at for f in facets_of(model, OpenCoreFacet).values() if f.at is not None}
    return frozenset(ends)
