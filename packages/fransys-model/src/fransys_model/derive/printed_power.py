"""The text a power symbol prints: its net's name, the protective device's tag and the declaring unit's tag (R2589, G08-POWER)."""

from fransys_model.derive.facts.closure import net_of
from fransys_model.derive.facts.protected import protected_by
from fransys_model.derive.facts.rail_source import rail_source_unit
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab import Net, Port, PowerKind
from fransys_model.vocab.tables import nets

from .facts.net_facts import net_potential
from .instance_tag import unit_system_designation
from .order import NaturalKey, natural_key
from .power import net_whole_kind, port_power_kind, power_kind
from .tag_text import item_tag_text

__all__ = ["port_power_text", "power_text"]


def _base_text(model: Model, net: Id[Net]) -> str | None:
    """The name a supply or ground net prints before any source tag; `None` for `PE` and `NONE`.

    `Net.name`, else `Net.potential` (which carries the sign of a negative rail, `-15V`). A supply net
    behind a protective device adds the tag of the nearest one, `24V -F2` (`protected_by`, G08-POWER).
    """
    declared = nets(model)[net]
    kind = net_whole_kind(model, declared)
    if kind not in {PowerKind.SUPPLY, PowerKind.GROUND}:
        return None
    name = declared.name if declared.name is not None else net_potential(model, net)
    physical = net_of(model, declared.ports[0])
    device = None if kind is PowerKind.GROUND or name is None or physical is None else protected_by(model).get(physical.ports[0])
    return name if device is None else f"{name} {item_tag_text(model, device, unit=item_unit(model, device))}"


def _printed(model: Model, text: str | None, kind: PowerKind, port: Id[Port]) -> str | None:
    """`text` as the symbol at `port` prints it: behind the declaring unit's tag where `rail_source_unit` names one (R2589).

    A ground symbol prints only then.
    """
    unit = rail_source_unit(model, port)
    tag = None if unit is None else unit_system_designation(model, unit)
    if text is None:
        return None
    if tag is None:
        return text if kind is PowerKind.SUPPLY else None
    return f"{text} {tag}"


def power_text(model: Model, net: Id[Net]) -> str | None:
    """The text a power symbol of declared `net` prints, or `None` when it prints none.

    `SUPPLY` prints `Net.name`, else `Net.potential`, with the nearest protective device's tag (`24V -F2`).
    Where the reading scope of the net's first port is fed that potential by two or more unbonded supplies, the
    symbol adds the tag of the declaring unit (`24V -U1`), and `GROUND` prints it too (`GND -U1`, R2589).
    Otherwise `GROUND`, `PE` and `NONE` print none.
    """
    kind = power_kind(model, net)
    text = None if kind is PowerKind.NONE else _base_text(model, net)
    return None if text is None else _printed(model, text, kind, nets(model)[net].ports[0])


def _text_order(model: Model, net: Net) -> tuple[NaturalKey, Id[Net]]:
    """First-wins order of declared nets: printed name or potential, naturally, then id."""
    return natural_key(net.name or net_potential(model, net.id) or ""), net.id


@digest_cached(DIGEST_CACHE_SIZE)
def _texts(model: Model) -> frozendict[Id[Port], str | None]:
    """Each power physical net (the whole, bridges joined) base text by its first port: the first declared net's, by net id."""
    texts: dict[Id[Port], str | None] = {}
    for net in sorted(nets(model).values(), key=lambda n: _text_order(model, n)):
        if net_whole_kind(model, net) is PowerKind.NONE:
            continue
        for port in net.ports:
            if (physical := net_of(model, port)) is not None:
                texts.setdefault(physical.ports[0], _base_text(model, net.id))
    return frozendict(texts)


def port_power_text(model: Model, port: Id[Port]) -> str | None:
    """The text the power symbol at `port` prints: the text of its physical net as `power_text` prints it at `port`, else `None`.

    A load pin wired to a 24 V terminal prints that net's text. Cost: O(1) once per model digest.
    """
    physical, kind = net_of(model, port), port_power_kind(model, port)
    return None if physical is None or kind is PowerKind.NONE else _printed(model, _texts(model).get(physical.ports[0]), kind, port)
