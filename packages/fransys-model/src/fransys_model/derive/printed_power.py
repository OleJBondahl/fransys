"""The text a power symbol prints: a declared rail's name, else its net's name and the declaring unit's tag (R2589, G08-POWER)."""

from fransys_model.derive.facts.closure import net_of
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.rail_source import rail_source_unit
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab import Node, PowerKind, Terminal
from fransys_model.vocab.tables import nodes

from .facts.net_facts import net_potential
from .instance_tag import unit_system_designation
from .order_ladder import ladder_key
from .power import net_whole_kind, one_zero_volt, port_power_kind, rail_of

__all__ = ["port_power_text"]


def _base_text(model: Model, net: Id[Node]) -> str | None:
    """The name a supply or ground net prints before any source tag; `None` for `PE` and `NONE`.

    `Node.name`, else `Node.potential` (which carries the sign of a negative rail, `-15V`).
    """
    declared = nodes(model)[net]
    kind = net_whole_kind(model, declared)
    if kind not in {PowerKind.SUPPLY, PowerKind.GROUND}:
        return None
    return declared.name if declared.name is not None else net_potential(model, net)


def _collides(model: Model, port: Id[Terminal], text: str | None) -> bool:
    """Whether another power net with a port in `port`'s cabinet prints `text` too: two rails claiming one node (R5741)."""
    cabinet, own = item_unit(model, item_of_port(model, port)), net_of(model, port)
    for first, other in _texts(model).items():
        if (
            other == text
            and (physical := net_of(model, first))
            and physical is not own
            and any(item_unit(model, item_of_port(model, m)) == cabinet for m in physical.ports)
        ):
            return True
    return False


def _printed(model: Model, text: str | None, kind: PowerKind, port: Id[Terminal]) -> str | None:
    """`text` as the symbol at `port` prints it: behind the unit tag of `rail_source_unit` where a rail of the cabinet prints `text` too (R5741).

    Else a ground symbol prints only where the design has two or more 0 V potentials (`one_zero_volt`).
    """
    unit = rail_source_unit(model, port)
    tag = None if unit is None or not _collides(model, port, text) else unit_system_designation(model, unit)
    if text is None:
        return None
    if tag is None:
        return text if kind is PowerKind.SUPPLY or not one_zero_volt(model) else None
    return f"{text} {tag}"


@digest_cached(DIGEST_CACHE_SIZE)
def _texts(model: Model) -> frozendict[Id[Terminal], str | None]:
    """Each power physical net (the whole, bridges joined) base text by its first port: the first declared net's, by ladder order."""
    texts: dict[Id[Terminal], str | None] = {}
    for net in sorted(nodes(model).values(), key=lambda n: ladder_key(model, n.id)):
        if net_whole_kind(model, net) is PowerKind.NONE:
            continue
        for port in net.ports:
            if (physical := net_of(model, port)) is not None:
                texts.setdefault(physical.ports[0], _base_text(model, net.id))
    return frozendict(texts)


def port_power_text(model: Model, port: Id[Terminal]) -> str | None:
    """The text the power symbol at `port` prints: the text of its physical net as the symbol prints it at `port`, else `None`.

    A load pin wired to a 24 V terminal prints that net's text. Cost: O(1) once per model digest.
    """
    physical, kind = net_of(model, port), port_power_kind(model, port)
    if physical is None or kind is PowerKind.NONE:
        return None
    if (rail := rail_of(model, port)) is not None:
        return rail.name
    return _printed(model, _texts(model).get(physical.ports[0]), kind, port)
