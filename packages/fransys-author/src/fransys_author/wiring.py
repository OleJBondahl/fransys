"""`d.wiring(...)`: a wire maker with defaults."""

from dataclasses import dataclass, replace
from itertools import pairwise
from typing import TYPE_CHECKING, Final, TypedDict, Unpack
lazy from decimal import Decimal

from fransys_model.derive import conductor_key, spliced, wire_facet_key, wire_row_hint_key
from fransys_model.kernel import AuthoringKey, Id, make_id
from fransys_model.vocab import (
    LINK_KINDS,
    AspectNode,
    Conductor,
    ConductorKind,
    ParallelLoop,
    RowSpec,
    Unit,
    WireFacet,
    WireRowHint,
)

from ._keys import scoped
from ._origin import caller_origin
from ._values import number
from .errors import AuthorError
lazy from .handles import Terminal, as_port

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ._power import SeriesPower
    from .design import Scope
    from .handles import _Recorder

_MINIMUM_RUN_POINTS = 2

type Sides = Sequence[Sequence[Terminal]]
type Follows = Mapping[str, object]  # the `ParallelLoop` fields a cable beside the group fills


def _wire_conductor(maker: WireHints | Wiring, a: Terminal, b: Terminal, n: int | None) -> Conductor:
    """The `wire` conductor between `a` and `b`, keyed by its ports; a parallel one needs `n=2`."""
    key = conductor_key(maker._prefix, ("wire",), a.key, b.key)
    if n is not None:
        key = scoped(key, "n", str(n))
    return Conductor(id=make_id(Conductor, key), key=key, a=a.id, b=b.id, kind=ConductorKind.WIRE, carrier=None, block=maker._block, unit=maker._unit)


class _Said(TypedDict, total=False):
    block: Id[AspectNode] | None
    colour: str | None
    cross_section: Decimal | None
    label: str | None
    rows: frozendict[str, RowSpec] | None
    follows: Follows | None


def _loop_record(maker: WireHints | Wiring | Scope, sides: Sides, words: tuple[str, ...], **said: Unpack[_Said]) -> ParallelLoop:
    """The record of one parallel group's wires, keyed by its ports and what is said of the wire."""
    named = [spliced(port.key) for side in sides for port in side]
    block, colour, label, rows = said.get("block"), said.get("colour"), said.get("label"), said.get("rows")
    cross_section, follows = said.get("cross_section"), said.get("follows")
    spoken = repr((colour, str(cross_section), label, list(rows.items()) if rows else None, follows))
    key = scoped(maker._prefix, "parallel", *words, str(len(sides[0])), *named, spoken)
    record = ParallelLoop(
        id=make_id(ParallelLoop, key),
        key=key,
        scope=maker._prefix,
        sides=tuple(tuple(port.id for port in side) for side in sides),
        words=words,
        unit=maker._unit,
        block=block,
        colour=colour,
        cross_section_mm2=cross_section,
        label=label,
        rows=rows,
    )
    return record if follows is None else replace(record, **follows)


@dataclass(frozen=True, slots=True)
class WireHints:
    """A wire maker for a wire with no row yet: the conductor and a `WireRowHint`, no facet."""

    _recorder: _Recorder
    _prefix: AuthoringKey
    _block: Id[AspectNode] | None
    _unit: Id[Unit] | None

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
        conductor = _wire_conductor(self, as_port(a), as_port(b), n)
        origin = caller_origin()
        self._recorder._add(conductor, origin)
        key = wire_row_hint_key(conductor.key)
        hint = WireRowHint(
            id=make_id(WireRowHint, key),
            key=key,
            subject=conductor.id,
            rows=_row_specs(rows),
            cross_section_mm2=size,
            label=label,
            power=False,
        )
        self._recorder._add_hint(power, hint, origin)

    def _loop(
        self,
        sides: Sides,
        *,
        rows: Mapping[str, tuple[str, Decimal | None]],
        size: Decimal | None,
        power: SeriesPower,
        follows: Follows | None = None,
    ) -> None:
        """The wires of one parallel group, their row picked like a lone wire's."""
        record = _loop_record(self, sides, ("wire",), block=self._block, rows=_row_specs(rows), cross_section=size, follows=follows)
        self._recorder._add_hint(power, record, caller_origin())


def _row_specs(rows: Mapping[str, tuple[str, Decimal | None]]) -> frozendict[str, RowSpec]:
    return frozendict({row: RowSpec(colour=colour, cross_section_mm2=size) for row, (colour, size) in rows.items()})


@dataclass(frozen=True, slots=True)
class Wiring:
    """A wire maker: `wire(a, b, **overrides)` and `wire.run(a, b, c, ...)`."""

    _recorder: _Recorder
    _prefix: AuthoringKey
    _block: Id[AspectNode] | None
    _unit: Id[Unit] | None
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
        conductor = _wire_conductor(self, as_port(a), as_port(b), n)
        key = conductor.key
        origin = caller_origin()
        self._recorder._add(conductor, origin)
        facet_key = wire_facet_key(key)
        facet = WireFacet(
            id=make_id(WireFacet, facet_key),
            key=facet_key,
            subject=conductor.id,
            colour=colour if colour is not None else self.colour,
            cross_section_mm2=number(cross_section if cross_section is not None else self.cross_section, "cross_section"),
            length_mm=None,
            label=label if label is not None else self.label,
        )
        self._recorder._add(facet, origin)

    def _loop(self, sides: Sides, *, follows: Follows | None = None) -> None:
        """The wires of one parallel group, in this colour and size."""
        size = number(self.cross_section, "cross_section")
        record = _loop_record(self, sides, ("wire",), block=self._block, colour=self.colour, cross_section=size, label=self.label, follows=follows)
        self._recorder._add(record, caller_origin())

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


BUSBAR: Final = LINK_KINDS["bus"]


class LinkScope:
    """The `link` method of `Scope`, kept here because `design.py` has no room to grow."""

    __slots__ = ()

    def link(self: Scope, a: Terminal, b: Terminal, *, kind: str) -> None:
        """A link (`mount` or `bus`): closes its net, never a wire (author-0012)."""
        if kind not in LINK_KINDS:
            msg = f"{kind!r} is not a valid link kind; valid: {', '.join(LINK_KINDS)}"
            raise AuthorError(msg)
        if a.id == b.id:
            msg = f"a link needs two different ports; got '{'/'.join(a.key)}' twice"
            raise AuthorError(msg)
        key = conductor_key(self._prefix, ("link", kind), a.key, b.key)
        conductor = Conductor(
            id=make_id(Conductor, key),
            key=key,
            a=a.id,
            b=b.id,
            kind=LINK_KINDS[kind],
            carrier=None,
            unit=self._unit,
        )
        self._design._add(conductor, caller_origin())

    def _link_loop(self: Scope, sides: Sides, *, kind: str, follows: Follows | None = None) -> None:
        """The links of one parallel group (`kind` as `link` takes it)."""
        self._design._add(_loop_record(self, sides, ("link", kind), follows=follows), caller_origin())
