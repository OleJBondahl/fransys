"""Surface mixin for supplies and rails: `ac_supply`, `dc_supply` and their rail handles."""

from typing import TYPE_CHECKING, cast
lazy from collections.abc import Mapping, Sequence
lazy from decimal import Decimal

from fransys_author.errors import AuthorError
from fransys_author.surface._supplies_dc import (
    MID,
    MINUS,
    PLUS,
    _bare_facts,
    _dc_facts,
    _dc_rails,
    _forbid_voltage,
    _source,
    rail_row,
)
from fransys_author.surface._supply_rails import AcSupply, DcSupply, SupplyRail
from fransys_author.surface._wire import _port
from fransys_model.vocab import RAIL_DEFAULTS
lazy from fransys_author.handles import Terminal, TerminalBlock
lazy from fransys_author.surface._device import Device
lazy from fransys_author.surface._handles import Fn
lazy from fransys_model.elecdef import ConductorMark

if TYPE_CHECKING:
    from fransys_author.surface._ledger import Ledger
    from fransys_author.surface.design import Design

_AC = cast("tuple[tuple[ConductorMark, int], ...]", RAIL_DEFAULTS["ac"])
_NEUTRAL = cast("ConductorMark", RAIL_DEFAULTS["ac_neutral"])
_ONE_OR_THREE = (1, 3)


def _declare(
    design: Ledger,
    name: str,
    current: str,
    rails: Sequence[tuple[SupplyRail, str | Decimal]],
    marks: Mapping[str, ConductorMark] = frozendict(),
) -> None:
    """Write the supply system, then one power net per rail named after its potential."""
    specs = {rail.potential: (volts, rail.phase) for rail, volts in rails}
    design._engine.supply(
        name,
        current=current,
        rails=specs,
        pins=[rail.pin for rail, _ in rails],
        marks=marks,
    )
    for rail, _ in rails:
        net = rail.potential
        try:
            design._engine.node(net, rail.pin, cls="power", potential=net)
        except AuthorError as exc:
            if current != "dc":
                raise
            msg = f"supply {name!r}: this scope already has a net {net!r} (a DC minus is named '0V' unless you name it): "
            msg += 'give the supply its own names, e.g. names=("+24V", "0V-B"), or say rail=fr.L_MINUS where the minus is L-'
            raise AuthorError(msg) from exc


def _refuse_branch(design: Ledger, name: str, pins: tuple[Terminal, ...]) -> None:
    """A pin of a fuse or breaker feeds a branch; it is no source (authoring guide, author-0055)."""
    for pin in pins:
        if design._pairing_facts.protective(pin):
            msg = (
                f"ac_supply {name!r}: pin {pin.name} of {pin.key[0]} belongs to a fuse or "
                "breaker, and a fused branch is not a supply. Start the branch as a second series "
                "from the common feed, or wire a branch looped at its line screws with "
                "fr.series(pin, pin, wire=...), one hop per pole"
            )
            raise AuthorError(msg)


def _phases(design: Ledger, name: str, phases: tuple[Terminal | TerminalBlock, ...]) -> tuple[Terminal, ...]:
    """The phase pins as ports; only one or three phases make a supply."""
    if len(phases) not in _ONE_OR_THREE:
        msg = f"ac_supply {name!r} takes 1 or 3 phase pins, not {len(phases)}"
        raise AuthorError(msg)
    ports = tuple(_port(design, pin) for pin in phases)
    _refuse_branch(design, name, ports)
    return ports


def _ac_names(phases: int, names: tuple[str, ...] | None, *, has_n: bool) -> tuple[str, ...]:
    """The printed rail names: L1.. then N by default; `names=` must give one per pin."""
    default = tuple(mark.marking for mark, _ in _AC[:phases]) + ((_NEUTRAL.marking,) if has_n else ())
    if names is None:
        return default
    if len(names) != len(default):
        msg = f"names= is one per phase pin, then one for n: expected {len(default)}, not {names!r}"
        raise AuthorError(msg)
    return tuple(names)


def _check_minus_rail(name: str, rail: ConductorMark, mid: Terminal | TerminalBlock | None) -> None:
    """`rail=` takes `fr.L_MINUS` alone, and only without a mid, whose minus is L- already."""
    if mid is not None:
        msg = f"dc_supply {name!r}: with mid= the minus is already L-: drop rail="
        raise AuthorError(msg)
    if rail is not MINUS:
        msg = f"dc_supply {name!r}: rail= takes fr.L_MINUS, which says the minus is L-; drop rail= otherwise"
        raise AuthorError(msg)


class Supplies:
    """The supply calls of `Design`: `ac_supply` and `dc_supply`."""

    def ac_supply(
        self: "Design",
        name: str,
        voltage: str | int | Decimal,
        *phases: Terminal | TerminalBlock,
        n: Terminal | TerminalBlock | None = None,
        names: tuple[str, ...] | None = None,
    ) -> AcSupply:
        """Declare an AC supply on 1 or 3 phase pins in phase order, and `n`; rails `ac.L1`.

        `voltage` is each phase's RMS to the star point; `names=` renames the rails, one per pin.
        Does not read the voltage from a part.
        """
        pins = _phases(self._ledger, name, phases)
        printed = _ac_names(len(pins), names, has_n=n is not None)
        rails = [
            (SupplyRail(mark.marking, pin, printed[i], mark, phase, rail_row(mark)), str(voltage))
            for i, ((mark, phase), pin) in enumerate(zip(_AC, pins, strict=False))
        ]
        if n is not None:
            neutral = _port(self._ledger, n)
            _refuse_branch(self._ledger, name, (neutral,))
            rail = SupplyRail(_NEUTRAL.marking, neutral, printed[-1], _NEUTRAL, None, rail_row(_NEUTRAL))
            rails.append((rail, "0"))
        _declare(self._ledger, name, "ac", rails)
        return AcSupply(name, (rail for rail, _ in rails))

    def dc_supply(  # noqa: PLR0913 -- the call's own spec signature [public keyword API kept, decision 0444]
        self: "Design",
        name: str,
        source: Device | Fn | None = None,
        *,
        plus: Terminal | TerminalBlock | None = None,
        minus: Terminal | TerminalBlock | None = None,
        mid: Terminal | TerminalBlock | None = None,
        voltage: str | int | Decimal | None = None,
        names: tuple[str, ...] | None = None,
        rail: ConductorMark | None = None,
    ) -> DcSupply:
        """Declare a DC supply from `source`'s L+, L- pins and voltage, or from the pins given.

        `rail=fr.L_MINUS` says the minus is L-, named `L-` unless `names=`.

        Does not find a pin by name: with no `source` the pins and `voltage=` are required.
        """
        if rail is not None:
            _check_minus_rail(name, rail, mid)
        given: dict[ConductorMark, Terminal | None] = {
            PLUS: None if plus is None else _port(self._ledger, plus),
            MINUS: None if minus is None else _port(self._ledger, minus),
        }
        if mid is not None:
            given[MID] = _port(self._ledger, mid)
        if source is None:
            found = _bare_facts(name, given, voltage)
        else:
            label, fn = _source(self._ledger, source, given)
            _forbid_voltage(self._ledger, label, fn, voltage)
            found = _dc_facts(self._ledger, f"dc_supply {name!r}: {label}.{fn.name}", fn, given, voltage)
        rails = _dc_rails(found[3], found[:3], names, rail)
        _declare(self._ledger, name, "dc", rails, {} if rail is None else {rails[1][0].potential: rail})
        return DcSupply(name, (rail for rail, _ in rails))
