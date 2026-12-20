"""Handles; writes go through `_Recorder`: never import `design.py` (author-0002).

Later calls take handles, never a designation string: no code parses a designation.
"""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Protocol
lazy from decimal import Decimal

from fransys_model.elecdef import Signal
from fransys_model.kernel import AuthoringKey, Id, make_id, natural_join
from fransys_model.vocab import (
    AspectNode,
    Function,
    FunctionKind,
    PlcRequestFacet,
    ScalingFacet,
    TerminalBoundary,
    TerminalFacet,
)
from fransys_model.vocab import Function as ModelFunction
from fransys_model.vocab import (
    Item as ModelItem,
)
from fransys_model.vocab import (
    Terminal as ModelTerminal,
)
from fransys_model.vocab import Unit as ModelUnit
lazy from fransys_author.surface._removed import refuse
lazy from fransys_model.elecdef import TerminalRole

from ._decimal import as_decimal
from ._enums import member
from ._hint_writes import _write_placement
from ._keys import scoped
from ._origin import caller_origin
from ._partless import terminal_records
from ._plc_call import refuse_plc, refuse_scale
from .errors import AuthorError
from .instantiate import instantiate as instantiate_

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from fransys_model.kernel import Draft, Origin, Record
    from fransys_model.vocab import WireRowHint

    from ._catalogue import Catalogue
    from ._power import SeriesPower


class _Recorder(Protocol):
    """What a `Strip` or `Cable` needs back from the `Design` that made it."""

    @property
    def _catalogue(self) -> Catalogue: ...

    @property
    def _draft(self) -> Draft: ...

    def _add(self, record: Record, origin: Origin) -> None: ...

    def _add_hint(self, power: SeriesPower | None, hint: WireRowHint, origin: Origin) -> None: ...

    def _extend(self, records: Iterable[Record], origin: Origin) -> None: ...


@dataclass(frozen=True, slots=True)
class Location:
    """A `+` aspect node: where something physically is.

    Attributes:
        id: This node's id.
        key: This node's authoring key.
    """

    id: Id[AspectNode]
    key: AuthoringKey


@dataclass(frozen=True, slots=True)
class Group:
    """A `=` aspect node: a functional group."""

    id: Id[AspectNode]
    key: AuthoringKey
    _scope: Any = field(kw_only=True, compare=False, repr=False)  # the engine Scope that made it: `fr.layout.order` reads its home


@dataclass(frozen=True, slots=True)
class Terminal:
    """One port of one `Fn`, reached by its marking or role.

    Attributes:
        id: This port's id.
        key: This port's authoring key.
        name: The marking `__getitem__` matches it by.
        boundary: Which side of the unit boundary this port is on (`INTERNAL`/`EXTERNAL`).
        pin_role: The pin role the part states, `None` if none.
    """

    id: Id[ModelTerminal]
    key: AuthoringKey
    name: str
    boundary: TerminalBoundary
    pin_role: TerminalRole | None = None
    _scope: Any = field(kw_only=True, compare=False, repr=False)  # the engine Scope that made it: an `fr` verb reads its home
    _terminal: Any = field(
        default=None, init=False, compare=False, repr=False
    )  # the terminal whose `inner` or `outer` this is; a series reads the side from it


@dataclass(frozen=True, slots=True)
class Fn:
    """One function of one item."""

    id: Id[ModelFunction]
    key: AuthoringKey
    item: Id[ModelItem]
    name: str
    kind: FunctionKind
    ports: tuple[Terminal, ...]
    _recorder: _Recorder = field(compare=False, repr=False)

    def __getitem__(self, marking: str) -> Terminal:
        """The port marked `marking` on this function.

        Raises `AuthorError` when no port of this function carries `marking`.
        """
        return _port_by_marking(self.ports, marking, owner="function")

    def plc(
        self,
        signal: str | Signal | None = None,
        signal_name: str | None = None,
        *,
        routing: str | None = None,
        configured: bool = True,
        description: str | None = None,
    ) -> Fn:
        """Request a PLC channel of `signal` for this function, or set a module channel's own settings; returns `self`.

        A module's channel
        takes no `signal`: `signal_name`, `routing` and `configured` describe that channel. `description` is one line of text for the PLC list.
        """
        signal_type = None if signal is None else member(Signal, signal, field="PLC signal type")
        key = scoped(self.key, "plc_request")
        facet = PlcRequestFacet(
            id=make_id(PlcRequestFacet, key),
            key=key,
            subject=self.id,
            signal=signal_type,
            signal_name=signal_name,
            routing=routing,
            configured=configured,
            description=description,
        )
        refuse_plc(self._recorder, self, facet)
        self._recorder._add(facet, caller_origin())
        return self

    def scale(self, unit: str | None = None, *, raw: tuple[int, int], eng: tuple[str | Decimal, str | Decimal]) -> Fn:
        """Engineering-unit scaling for this function; returns `self`.

        `eng` holds `str` or `Decimal`, never `float` (an `AuthorError`). `unit=None` writes no unit.
        """
        refuse_scale(self._recorder, self, unit)
        key = scoped(self.key, "scaling")
        facet = ScalingFacet(
            id=make_id(ScalingFacet, key),
            key=key,
            subject=self.id,
            unit=unit,
            raw_min=raw[0],
            raw_max=raw[1],
            eng_min=as_decimal(eng[0], field="eng"),
            eng_max=as_decimal(eng[1], field="eng"),
        )
        self._recorder._add(facet, caller_origin())
        return self


@dataclass(frozen=True, slots=True)
class Item:
    """One physical thing: the item `d.item(...)` (or `d.harness(...)`) stamped.

    Attributes:
        id: This item's id.
        key: This item's authoring key.
        functions: This item's functions, sorted by id.
    """

    id: Id[ModelItem]
    key: AuthoringKey
    functions: tuple[Fn, ...]

    def fn(self, name: str) -> Fn:
        """The function of this item named `name`.

        Args:
            name: A function name of this item.

        Returns:
            That function.

        Raises:
            AuthorError: no function of this item is named `name`.
        """
        for function in self.functions:
            if function.name == name:
                return function
        names = natural_join(f.name for f in self.functions) or "none"
        msg = f"this item has no function named {name!r}; it has: {names}"
        raise AuthorError(msg)

    def __getitem__(self, marking: str) -> Terminal:
        """The port marked `marking` on any function of this item.

        Raises `AuthorError` when no port carries `marking`, or two functions do: then
        write `item.fn("<name>")[marking]`.
        """
        ports = [port for function in self.functions for port in function.ports]
        return _port_by_marking(ports, marking, owner="item")

    def as_function(self) -> Fn:
        """This item's one function, for a call that expects a function.

        Raises:
            AuthorError: the item has zero, or more than one, function.
        """
        if len(self.functions) != 1:
            count = len(self.functions)
            msg = f"an item stands in for a function only with exactly one; this has {count}"
            if count:
                msg += f": name one of {self._handles()}"
            raise AuthorError(msg)
        return self.functions[0]

    def _handles(self) -> str:
        """This item's function handles as the API spells them: `k1.coil`, the tag in lower case."""
        tag = self.key[-1].rsplit("/", 1)[-1].lower() if self.key else ""
        owner = tag if tag.isidentifier() else "<device>"
        return natural_join(f"{owner}.{function.name}" for function in self.functions)


@dataclass(frozen=True, slots=True)
class TerminalBlock:
    """One terminal of a `Strip`: one function, ports `inner`/`outer`.

    Attributes:
        id: This terminal's id.
        key: This terminal's authoring key.
        function: This terminal's one function, whose ports `inner` and `outer` reach.
    """

    id: Id[ModelItem]
    key: AuthoringKey
    function: Fn
    _scope: Any = field(kw_only=True, compare=False, repr=False)  # the engine Scope that made it: an `fr` verb reads its home
    _fixed: bool = field(
        default=False, init=False, compare=False, repr=False
    )  # a series named this terminal by number; a container's whole-strip take skips it

    if not TYPE_CHECKING:

        def __getattr__(self, name: str) -> None:
            """Raise the AttributeError for a missing name."""
            refuse("TerminalBlock", name)

    @property
    def inner(self) -> Terminal:
        """The `internal` (panel-wiring side) port.

        Returns:
            This terminal's `internal` port.

        Raises:
            AuthorError: this terminal's function has no `internal` port.
        """
        return _side_of(self, TerminalBoundary.INTERNAL)

    @property
    def outer(self) -> Terminal:
        """The `external` (field-cable side) port.

        Returns:
            This terminal's `external` port.

        Raises:
            AuthorError: this terminal's function has no `external` port.
        """
        return _side_of(self, TerminalBoundary.EXTERNAL)


def as_port(value: Terminal | TerminalBlock) -> Terminal:
    """`value` as a port; a `TerminalBlock` has two, so it is refused with the choice named."""
    if isinstance(value, TerminalBlock):
        msg = f"terminal '{'/'.join(value.key)}' is not a port: use `.inner` (a wire inside the cabinet) or `.outer` (a cable core to the field)"
        raise AuthorError(msg)
    return value


@dataclass(slots=True)
class Strip:
    """A part-less item that only holds terminals: `d.strip(tag)`."""

    _recorder: _Recorder
    id: Id[ModelItem]
    key: AuthoringKey
    _unit: Id[ModelUnit] | None
    _scope: Any
    _counters: dict[str, int] = field(default_factory=dict)

    def terminal(
        self,
        mpn: str | tuple[str, str] | None,
        group_text: str = "",
        *,
        index: int | None = None,
        group: Group | None = None,
    ) -> TerminalBlock:
        """One terminal on this strip; returns the new terminal.

        `mpn` is the part's MPN or `None`; terminals sharing `group_text` count up together.
        """
        if index is None:
            index = self._counters.get(group_text, 0) + 1
        self._counters[group_text] = max(self._counters.get(group_text, 0), index)
        # AuthoringKey segments must be non-empty (model design/kernel-records.md 5.2), so an empty
        # (the default) `group_text` contributes no segment of its own.
        middle = (group_text,) if group_text else ()
        key = scoped(self.key, "terminal", *middle, str(index))
        origin = caller_origin()
        stamped = self._stamp(mpn, key)
        self._recorder._extend(stamped, origin)
        item = _item_from_stamped(key, stamped, self._recorder, self._scope)
        facet_key = scoped(key, "facet")
        facet = TerminalFacet(
            id=make_id(TerminalFacet, facet_key),
            key=facet_key,
            subject=item.id,
            group=group_text,
            index=index,
        )
        self._recorder._add(facet, origin)
        if group is not None:
            _write_placement(self._recorder, item.id, item.key, group, origin)
        return TerminalBlock(id=item.id, key=item.key, function=item.as_function(), _scope=self._scope)

    def _stamp(self, mpn: str | tuple[str, str] | None, key: AuthoringKey) -> tuple[Record, ...]:
        """The records of one terminal: the part's, or the part-less terminal's, in this strip's unit."""
        if mpn is None:
            stamped = terminal_records(key, self.id)
        else:
            bundle = self._recorder._catalogue.bundle(self._recorder._catalogue.find(mpn))
            stamped = instantiate_(bundle, key, parent=self.id)
        if self._unit is None:
            return stamped
        return tuple(replace(record, unit=self._unit) if isinstance(record, ModelItem) else record for record in stamped)


def _item_from_stamped(key: AuthoringKey, stamped: tuple[Record, ...], recorder: _Recorder, scope: object) -> Item:
    """Build an `Item` handle from the records `instantiate()` (or a part-less item) gave."""
    functions_by_id: dict[Id[ModelFunction], ModelFunction] = {}
    ports_by_function: dict[Id[ModelFunction], list[Terminal]] = {}
    for record in stamped:
        if isinstance(record, Function):
            functions_by_id[record.id] = record
        elif isinstance(record, ModelTerminal):
            ports_by_function.setdefault(record.function, []).append(
                Terminal(id=record.id, key=record.key, name=record.name, boundary=record.boundary, pin_role=record.pin_role, _scope=scope)
            )
    functions = tuple(
        Fn(
            id=function.id,
            key=function.key,
            item=function.item,
            name=function.name,
            kind=function.kind,
            ports=tuple(ports_by_function.get(function.id, ())),
            _recorder=recorder,
        )
        for function in sorted(functions_by_id.values(), key=lambda f: (f.name, f.id))
    )
    return Item(id=make_id(ModelItem, key), key=key, functions=functions)


def _port_by_marking(ports: Sequence[Terminal], marking: str, *, owner: str) -> Terminal:
    matches = [port for port in ports if port.name == marking]
    if not matches:
        markings = natural_join({port.name for port in ports}) or "none"
        msg = f"this {owner} has no port marked {marking!r}; it has: {markings}"
        raise AuthorError(msg)
    if len(matches) > 1:
        msg = f'port {marking!r} is ambiguous on this {owner}: two functions carry it; write item.fn("<function name>")[{marking!r}] instead'
        raise AuthorError(msg)
    return matches[0]


def _side_of(terminal: TerminalBlock, boundary: TerminalBoundary) -> Terminal:
    """The port of `terminal` with `role`, remembering the terminal it is a side of."""
    side = replace(_port_by_role(terminal, boundary))
    object.__setattr__(side, "_terminal", terminal)  # frozen, init=False field
    return side


def _port_by_role(terminal: TerminalBlock, boundary: TerminalBoundary) -> Terminal:
    matches = [port for port in terminal.function.ports if port.boundary is boundary]
    if not matches:
        strip, number = "/".join(terminal.key[:-2]), terminal.key[-1]
        msg = (
            f"strip {strip}, terminal {number}: no {boundary.value} port, as a part-less strip offers only .outer; "
            f"write {strip}[{number}].outer, or give the strip a part for both sides"
        )
        raise AuthorError(msg)
    return matches[0]
