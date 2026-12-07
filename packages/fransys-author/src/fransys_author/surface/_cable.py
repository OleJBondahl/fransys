"""Surface mixin for cables: `cable` and the `Cable` handle with its cores ."""

from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, override
lazy from types import EllipsisType

from fransys_author.errors import AuthorError
from fransys_author.handles import Location, Port, Terminal
from fransys_author.surface._carry import earth_pin, element_name, refuse_carried
from fransys_author.surface._device import part_mpn
from fransys_author.surface._drawn_with import UnitHandle, drawn_with_unit
from fransys_author.surface._pairing import Ends, SeriesBridge, label_of, pair
from fransys_author.surface._parent import cable_parent_item
from fransys_author.surface._strip import TerminalStrip
from fransys_author.surface._tags import floating_name
from fransys_author.surface._unit_strip import take, take_pe
from fransys_author.surface.colours import GNYE
from fransys_model.derive import core_on_pe_not_gnye, cores_past_product
from fransys_model.vocab import RESERVED_CODES
lazy from fransys_author._cable_handles import Cable as EngineCable
lazy from fransys_author.surface._device import Device

if TYPE_CHECKING:
    from fransys_author.surface._ledger import Ledger
    from fransys_author.surface.design import Design

_MM_PER_M = 1000
type _Side = tuple[object, Ends]


def _length_mm(length_m: float | str | Decimal | None) -> int | None:
    """Metres as the engine's whole millimetres; read through `str`, so 4.35 is 4350."""
    if length_m is None:
        return None
    if isinstance(length_m, bool) or not isinstance(length_m, int | float | str | Decimal):
        msg = f"length_m is a number of metres, not {length_m!r}"
        raise AuthorError(msg)
    try:
        mm = Decimal(str(length_m)) * _MM_PER_M
    except InvalidOperation:
        msg = f"length_m {length_m!r} is not a number"
        raise AuthorError(msg) from None
    if not mm.is_finite() or mm != mm.to_integral_value():
        msg = f"length_m {length_m!r} is not a whole number of millimetres"
        raise AuthorError(msg)
    return int(mm)


def _outer(end: Port | Terminal | TerminalStrip, design: Ledger | None = None) -> Port:
    """A terminal stands for its field side, `.outer`: a cable core goes to the field.

    A strip or run stands for its next free terminal, the step `fr.series` takes.
    """
    if isinstance(end, TerminalStrip):
        end = take(end, design, 1)[0]
    return end.outer if isinstance(end, Terminal) else end


class Cable(SeriesBridge):
    """One cable: `W1.core(BN, a, b)` wires a core by colour or number; a series lands it.

    Does not guess a core: a doubled or missing colour raises and lists the candidates.
    """

    def __init__(self, label: str, cable: EngineCable) -> None:
        """Wrap the engine `cable` under `label`; `d.cable` makes these and binds the design."""
        self._label, self._cable = label, cable
        self._ledger: Ledger | None = None  # `d.cable` binds it to its design's ledger
        self._used: set[int] = set()
        self._by: dict[int, str] = {}  # core number -> the series that landed or parked it

    @property
    def _colours(self) -> tuple[str, ...]:
        return self._cable._core_colours

    def _index(self, which: str | int) -> int:
        """The 1-based core number of colour code or number `which`."""
        if isinstance(which, int) and not isinstance(which, bool):
            return which
        hits = [i for i, colour in enumerate(self._colours, 1) if colour == which]
        if not isinstance(which, str) or not hits:
            msg = f"{self._label} has no {which!r} core; its colours: {', '.join(self._colours)}"
            raise AuthorError(msg)
        if len(hits) > 1:
            msg = f"{self._label} has {len(hits)} {which} cores, numbers {hits}: say the number"
            raise AuthorError(msg)
        return hits[0]

    def _refuse_pe(self, index: int, ends: tuple[Port, Port]) -> None:
        """Only the GNYE core may land on a PE-role port."""
        known = not cores_past_product(len(self._colours), index)
        if known and core_on_pe_not_gnye(self._colours[index - 1], [p.pin_role for p in ends]):
            msg = f"core {index} is {self._colours[index - 1]}: the PE core is GNYE (IEC 60204-1)"
            raise AuthorError(msg)

    def _claim(self, index: int) -> None:
        """Take core `index` for a wire or a mark; a second claim is an error."""
        if index in self._used:
            by = f" by {self._by[index]}" if index in self._by else ""
            free = [str(i) for i in self._conductor_cores() if i not in self._used]
            msg = (
                f"{self._label} core {index} is already wired or marked spare{by}; "
                f"free cores: {', '.join(free) or 'none'}, "
                "so wire core(<number>, a, b) with one of them"
            )
            if index in self._by and self._colours[index - 1] == GNYE:
                msg += ": a GNYE core is wired with core(GNYE, a, b) before the series"
            raise AuthorError(msg)
        self._used.add(index)

    def core(
        self,
        which: str | int,
        a: Port | Terminal | TerminalStrip,
        b: Port | Terminal | TerminalStrip | None = None,
    ) -> None:
        """Detail: wire core `which` (a colour or a 1-based number) between `a` and `b`.

        Try `fr.series` first: it takes the next free core. `core(which, a)` is for `SH` only, refused for now.
        Does not accept a colour twice, or a non-GNYE core on a PE port.
        """
        index = self._index(which)
        if b is None:
            self._screen_end(index, a)
            return
        ends = (_outer(a, self._ledger), _outer(b, self._ledger))
        refuse_carried(self._ledger, ends)
        self._refuse_pe(index, ends)
        self._claim(index)
        self._cable.core(index, *ends)

    def _screen_end(self, index: int, a: Port | Terminal | TerminalStrip) -> None:
        if self._colours[index - 1] != RESERVED_CODES["shield"]:
            msg = f"{self._label} core {index} is not SH: park a spare with spare(..., at=)"
            raise AuthorError(msg)
        self._claim(index)
        self._cable.open_core(index, _outer(a, self._ledger))

    def spare(self, *cores: str | int, at: Port | Terminal | TerminalStrip | None = None) -> None:
        """Core: mark cores spare: `spare(GY)`, `spare(BK, at=x1[7])`, or `spare()`.

        `spare()` marks every conductor core not wired or marked so far, so wire first;
        it never marks the screen. `at=` parks one core on a pin.
        Does not take `at=` for an `SH` core (use `core(which, a)`).
        """
        if at is not None and len(cores) != 1:
            msg = f"{self._label} spare(at=) takes exactly one core, got {len(cores)}"
            raise AuthorError(msg)
        indexes = [self._index(c) for c in cores] or [i for i in self._conductor_cores() if i not in self._used]
        if at is not None and self._colours[indexes[0] - 1] == RESERVED_CODES["shield"]:
            msg = f"{self._label} core {indexes[0]} is SH: a screen connection is refused for now and returns later"
            raise AuthorError(msg)
        for index in indexes:
            self._claim(index)
            self._cable.open_core(index, None if at is None else _outer(at, self._ledger))

    def _conductor_cores(self) -> list[int]:
        """The core numbers that may carry a conductor: every core but the screens (refused for now)."""
        return [i for i, colour in enumerate(self._colours, 1) if colour != RESERVED_CODES["shield"]]

    def _pe_end(self, design: Ledger, element: object, ends: Ends) -> Port | None:
        """The PE port `element` offers a protective core, `None` when it offers none."""
        if ends.pe is not None:
            return ends.pe
        if isinstance(element, TerminalStrip) and element._pe_mpn is not None:
            return take_pe(element, design).outer
        return None

    @staticmethod
    def _offers_pe(*sides: _Side) -> bool:
        """Whether a neighbour has a PE port or a PE terminal for a protective core."""
        return any(ends.pe is not None or (isinstance(element, TerminalStrip) and element._pe_mpn) for element, ends in sides)

    def _land_pe(self, design: Ledger, pe_core: int | None, sides: tuple[_Side, _Side]) -> None:
        """Land the GNYE core on a neighbour's PE port; else mark it spare (CC4, author-0044).

        A load's PE port takes the far end, the strip's next free PE terminal the near end. A side
        with none stays open, earthed as `fr.earth` earths a pin; with no PE end at all it is spare.
        """
        if pe_core is None or pe_core in self._used:
            return
        series = self._by[pe_core]
        found = [self._pe_end(design, element, ends) for element, ends in sides]
        landed = tuple(port for port in found if port is not None)
        if not landed:
            self.spare(pe_core)
            return
        if len(landed) == len(found):
            self.core(pe_core, *landed)
        else:
            self._claim(pe_core)
            self._cable.open_core(pe_core, landed[0])
            earth_pin(design, landed[0])
        self._carry(design, sides, found, series)

    @staticmethod
    def _carry(design: Ledger, sides: tuple[_Side, _Side], found: list[Port | None], series: str) -> None:
        """Remember each load PE port the core landed on, so a later wire there is refused."""
        for (element, ends), port in zip(sides, found, strict=True):
            if ends.pe is not None and port is not None:
                design._carried[port.id] = (f"{element_name(element)}:{port.name}", series)

    def _refuse_without_pe(self, before: _Side, after: _Side, poles: int) -> None:
        """GNYE never carries a pole: no PE end and too few other cores refuses the series."""
        pe_core = self._colours.index(GNYE) + 1
        free = len([i for i in self._conductor_cores() if i != pe_core and i not in self._used])
        if free < poles and not self._offers_pe(before, after):
            msg = (
                f"{self._label} has {free} non-earth cores for {poles} poles and no PE end "
                f"for the GNYE core: pick a cable with {poles} non-earth cores, or wire the "
                "earth end with core(GNYE, a, b) before the series and leave it out of the poles"
            )
            raise AuthorError(msg)

    def _refuse_pe_end(self, before: _Side, after: _Side) -> None:
        """A PE end passed to a cable with no GNYE core has no core to land on: refuse, not drop."""
        for side, (_, ends) in ("first", before), ("last", after):
            if ends.pe is not None:
                msg = (
                    f"{self._label} has no GNYE core for the PE end of the {side} element: use a cable with a GNYE core, or connect PE with fr.earth"
                )
                raise AuthorError(msg)

    def _core_pairs(self, pairs: list[tuple[Port, Port]], taken: set[int]) -> None:
        """Wire each pair on the next free core outside `taken`, or refuse when too few remain."""
        free = [i for i in self._conductor_cores() if i not in taken]
        if len(free) < len(pairs):
            msg = f"{self._label} has {len(free)} free cores for {len(pairs)} poles: use a cable with more cores"
            raise AuthorError(msg)
        for index, (a, b) in zip(free, pairs, strict=False):
            self.core(index, a, b)

    @override
    def _series_between(self, design: Ledger, before: _Side, after: _Side, series: str = "a series") -> None:
        """Core i joins `before`'s load i to `after`'s line i, in core order without GNYE.

        Each pass of a cable takes its next free cores, so a return leg takes the next core.
        `series` names the call in a later refusal.
        """
        pairs = pair(before[1].load, after[1].line, (label_of(before[0]), label_of(after[0])))
        pe_core = next((i for i, c in enumerate(self._colours, 1) if c == GNYE), None)
        if pe_core is not None:
            self._refuse_without_pe(before, after, len(pairs))
        taken = self._used | ({pe_core} if pe_core else set())
        self._core_pairs(pairs, taken)
        if pe_core is None:
            self._refuse_pe_end(before, after)
        else:
            self._by.setdefault(pe_core, series)
        self._land_pe(design, pe_core, (before, after))


class Cables:
    """The `cable` call of `Design`."""

    def cable(  # noqa: PLR0913 -- the call's own spec signature, keyword-only facts [public keyword API kept, decision 0444]
        self: "Design",
        designation: str | None,
        part: str | type[Device],
        *,
        length_m: float | str | Decimal | None = None,
        location: Location | EllipsisType | None = ...,
        parent: Device | None = None,
        name: str | None = None,
        external: bool = False,
        drawn_with: UnitHandle | None = None,
    ) -> Cable:
        """Add cable `designation` (printed `-tag`) of `part`; `length_m` is metres, stored as whole mm.

        Does not take a prefixed tag or length_mm. `None` needs `name=`; `external=True` flags it.
        """
        name = floating_name(designation, name, "cable")
        mm = _length_mm(length_m)
        parent_id = None if parent is None else cable_parent_item(parent)
        unit = drawn_with_unit(
            self._engine,
            drawn_with,
            external=external,
            who=("d.cable", name or designation or ""),
            parent=None if parent_id is None else parent_id.id,
        )
        key = self._claim(name or designation or "", per_group=True)
        engine = self._engine.cable(
            part_mpn(part),
            name=key,
            designation=designation,
            length_mm=mm,
            at=self._place_node(location),
            group=self._group,
            parent=parent_id,
            external=external,
            drawn_with=unit,
        )
        made = Cable(name or designation or "", engine)
        made._ledger = self._ledger
        return made
