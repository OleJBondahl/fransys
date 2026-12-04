"""How many conductors a terminal point takes and how many land on it (R1266, R1268)."""

from collections import Counter
from typing import Final

from fransys_model.derive.facts.rating_index import function_block
from fransys_model.derive.facts.roles import conductor_role, function_role
from fransys_model.elecdef import Connection
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab.tables import conductors
lazy from fransys_model.vocab.core import Function, Port

DEVICE_PIN_CONDUCTORS: Final[int] = 2


def conductors_per_point(model: Model, function: Id[Function]) -> int:
    """The conductors each point of a function takes: its part's `Connection.conductors_per_clamp`, else 1 for a terminal and 2 for a device pin.

    Owner 2026-10-29: "Part states capacity". Two is the least a parallel chain needs, in and out on a middle pin (R4279, R4280).
    """
    default = 1 if function_role(model, function).terminal else DEVICE_PIN_CONDUCTORS
    block = function_block(model, function)
    return (block.conductors_per_clamp or default) if isinstance(block, Connection) else default


@digest_cached(DIGEST_CACHE_SIZE)
def point_conductors(model: Model) -> frozendict[Id[Port], int]:
    """Per port, the wires and cable cores that end on it; a bridge counts none."""
    ends = Counter(end for c in conductors(model).values() if conductor_role(model, c.id).carries for end in (c.a, c.b))
    return frozendict(ends)
