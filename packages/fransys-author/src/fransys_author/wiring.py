"""`d.wiring(...)`: a wire maker with defaults."""

from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING, Final
lazy from decimal import Decimal

from fransys_model.kernel import AuthoringKey, Id, make_id
from fransys_model.vocab import (
    AspectNode,
    Conductor,
    ConductorKind,
    RowSpec,
    WireFacet,
    WireRowHint,
)

from ._decimal import as_decimal
from ._keys import scoped, sorted_pair, spliced
from ._origin import caller_origin
from .errors import AuthorError
lazy from .handles import Terminal, as_port

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ._power import SeriesPower
    from .design import Scope
    from .handles import _Recorder

_MINIMUM_RUN_POINTS = 2


def _wire_conductor(prefix: AuthoringKey, a: Terminal, b: Terminal, n: int | None, block: Id[AspectNode] | None) -> Conductor:
    """The `wire` conductor between `a` and `b`, keyed by its ports; a parallel one needs `n=2`."""
    ends = sorted_pair(a.key, b.key)
    key = scoped(prefix, "wire", spliced(ends[0]), spliced(ends[1]))
    if n is not None:
        key = scoped(key, "n", str(n))
    return Conductor(id=make_id(Conductor, key), key=key, a=a.id, b=b.id, kind=ConductorKind.WIRE, carrier=None, block=block)


@dataclass(frozen=True, slots=True)
class WireHints:
    """A wire maker for a wire with no row yet: the conductor and a `WireRowHint`, no facet."""

    _recorder: _Recorder
    _prefix: AuthoringKey
    _block: Id[AspectNode] | None

    def __call__(  # noqa: PLR0913 -- the two ports and the hint's table, size, n and label [public keyword API kept, decision 0444]
        self,
        a: Terminal,
        b: Terminal,
        *,
        rows: Mapping[str, tuple[str, Decimal | None]],
        size: Decimal | None,
        power: SeriesPower | None = None,
        n: int | None = None,
        label: str | None = None,
    ) -> None:
        """One wire between `a` and `b`; `resolve_wire_rows` picks its row from the nets."""
        conductor = _wire_conductor(self._prefix, as_port(a), as_port(b), n, self._block)
        origin = caller_origin()
        self._recorder._add(conductor, origin)
        key = scoped(conductor.key, "row_hint")
        hint = WireRowHint(
            id=make_id(WireRowHint, key),
            key=key,
            subject=conductor.id,
            rows=frozendict({row: RowSpec(colour=colour, cross_section_mm2=cross_section) for row, (colour, cross_section) in rows.items()}),
            cross_section_mm2=size,
            label=label,
            power=False,
        )
        self._recorder._add_hint(power, hint, origin)


@dataclass(frozen=True, slots=True)
class Wiring:
    """A wire maker: `wire(a, b, **overrides)` and `wire.run(a, b, c, ...)`."""

    _recorder: _Recorder
    _prefix: AuthoringKey
    _block: Id[AspectNode] | None
    colour: str
    cross_section: Decimal
    label: str | None

    def __call__(  # noqa: PLR0913 -- the two ports and four per-wire overrides [public keyword API kept, decision 0444]
        self,
        a: Terminal,
        b: Terminal,
        *,
        n: int | None = None,
        colour: str | None = None,
        cross_section: str | Decimal | None = None,
        label: str | None = None,
    ) -> None:
        """One wire between `a` and `b`, keyed by its ports; a parallel one needs `n=2`."""
        conductor = _wire_conductor(self._prefix, as_port(a), as_port(b), n, self._block)
        key = conductor.key
        origin = caller_origin()
        self._recorder._add(conductor, origin)
        facet_key = scoped(key, "facet")
        facet = WireFacet(
            id=make_id(WireFacet, facet_key),
            key=facet_key,
            subject=conductor.id,
            colour=colour if colour is not None else self.colour,
            cross_section_mm2=as_decimal(cross_section if cross_section is not None else self.cross_section, field="cross_section"),
            length_mm=None,
            label=label if label is not None else self.label,
        )
        self._recorder._add(facet, origin)

    def run(
        self,
        *ports: Terminal,
        n: int | None = None,
        colour: str | None = None,
        cross_section: str | Decimal | None = None,
        label: str | None = None,
    ) -> None:
        """One wire between each neighbouring pair of `ports`: a daisy chain."""
        if len(ports) < _MINIMUM_RUN_POINTS:
            msg = f"wire.run needs at least {_MINIMUM_RUN_POINTS} ports, got {len(ports)}"
            raise AuthorError(msg)
        for a, b in pairwise(ports):
            self(a, b, n=n, colour=colour, cross_section=cross_section, label=label)


_LINK_KINDS = {
    "mount": ConductorKind.MOUNT,
    "bus": ConductorKind.BUSBAR,
}

BUSBAR: Final = _LINK_KINDS["bus"]


class LinkScope:
    """The `link` method of `Scope`, kept here because `design.py` has no room to grow."""

    __slots__ = ()

    def link(self: Scope, a: Terminal, b: Terminal, *, kind: str) -> None:
        """A link (`mount` or `bus`): closes its net, never a wire (author-0012)."""
        if kind not in _LINK_KINDS:
            msg = f"{kind!r} is not a valid link kind; valid: {', '.join(_LINK_KINDS)}"
            raise AuthorError(msg)
        if a.id == b.id:
            msg = f"a link needs two different ports; got '{'/'.join(a.key)}' twice"
            raise AuthorError(msg)
        ends = sorted_pair(a.key, b.key)
        key = scoped(self._prefix, "link", kind, spliced(ends[0]), spliced(ends[1]))
        conductor = Conductor(
            id=make_id(Conductor, key),
            key=key,
            a=a.id,
            b=b.id,
            kind=_LINK_KINDS[kind],
            carrier=None,
        )
        self._design._add(conductor, caller_origin())
