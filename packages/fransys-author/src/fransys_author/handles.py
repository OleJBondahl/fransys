"""Handles; writes go through `_Recorder`: never import `design.py` (author-0002).

Later calls take handles, never a designation string: no code parses a designation.
"""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Never, Protocol
lazy from decimal import Decimal

from fransys_model.derive import has_terminal_template
from fransys_model.elecdef import Signal, Unit
from fransys_model.kernel import AuthoringKey, Id, make_id, natural_join
from fransys_model.vocab import (
    AspectNode,
    Function,
    FunctionKind,
    PlcRequestFacet,
    ScalingFacet,
    TerminalBoundary,
    TerminalFacet,
    identifier,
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

from ._enums import member
from ._hint_writes import _write_placement
from ._keys import scoped
from ._origin import caller_origin
from ._partless import terminal_records
from ._plc_call import refuse_plc, refuse_scale
from ._values import number
from .errors import AuthorAttributeError, AuthorError
from .instantiate import instantiate as instantiate_

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from fransys_model.kernel import Draft, Origin, Record
    from fransys_model.vocab import ParallelLoop, WireRowHint

    from ._catalogue import Catalogue
    from ._power import SeriesPower


class _Recorder(Protocol):
    """What a `Strip` or `Cable` needs back from the `Design` that made it."""

    @property
    def _catalogue(self) -> Catalogue: ...

    @property
    def _draft(self) -> Draft: ...

    def _add(self, record: Record, origin: Origin) -> None: ...

    def _add_hint(self, power: SeriesPower | None, hint: WireRowHint | ParallelLoop, origin: Origin) -> None: ...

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


def _pin_attribute(self: Fn | Item, name: str) -> Terminal:
    """The `__getattr__` of `Fn` and `Item`: the port named `name`, by its marking or its identifier (`A1`, `P_1_L1`)."""
    if name.startswith("__"):  # copy and pickle probe
        raise AuthorAttributeError(name)
    owner, functions = ("item", self.functions) if isinstance(self, Item) else ("function", (self,))
    return _port_named([port for function in functions for port in function.ports], name, owner=owner)


def _pin_item(self: Fn | Item, marking: int) -> Terminal:
    """The `__getitem__` of `Fn` and `Item`: the port marked `marking`, an integer (`fn[2]`); a string is refused."""
    if isinstance(marking, str):
        refuse_string_pin(marking)
    return _pin_attribute(self, str(marking))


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

    __getattr__ = _pin_attribute
    __getitem__ = _pin_item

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

    def scale(self, unit: Unit | None = None, *, raw: tuple[int, int], eng: tuple[str | Decimal, str | Decimal]) -> Fn:
        """Engineering-unit scaling for this function; returns `self`.

        `eng` holds numbers or their text; a float is read through `str`. `unit=None` writes no unit.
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
            eng_min=number(eng[0], "eng"),
            eng_max=number(eng[1], "eng"),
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

    __getattr__ = _pin_attribute
    __getitem__ = _pin_item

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
    _units: dict[str, int] = field(kw_only=True, compare=False, repr=False)  # its part's clamping units, by side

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
        return TerminalBlock(id=item.id, key=item.key, function=item.as_function(), _scope=self._scope, _units=self._units_of(mpn))

    def _units_of(self, mpn: str | tuple[str, str] | None) -> dict[str, int]:
        """The clamping units on the `inner` and `outer` side of one terminal of `mpn`; unstated is one."""
        found = {}
        if mpn is not None:
            bundle = self._recorder._catalogue.bundle(self._recorder._catalogue.find(mpn))
            found = {port.boundary: port.clamping_units for port in bundle.port_templates}
        sides = (("inner", TerminalBoundary.INTERNAL), ("outer", TerminalBoundary.EXTERNAL))
        return {side: found.get(boundary) or 1 for side, boundary in sides}

    def _stamp(self, mpn: str | tuple[str, str] | None, key: AuthoringKey) -> tuple[Record, ...]:
        """The records of one terminal: the part's, or the part-less terminal's, in this strip's unit."""
        if mpn is None:
            stamped = terminal_records(key, self.id)
        else:
            part = self._recorder._catalogue.find(mpn)
            bundle = self._recorder._catalogue.bundle(part)
            if not has_terminal_template(bundle.function_templates):
                msg = f"strip terminal: part {part.mpn!r} is not a terminal part: give a terminal part, or None"
                raise AuthorError(msg)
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


def attribute_pin(name: str, found: Sequence[tuple[str, Terminal]]) -> str:
    """The pin name that attribute `name` stands for: `P_1_L1` for the pin `1/L1`.

    Does not guess: a name that matches no pin, or several, stays as written for `pick` to report.
    """
    if any(pin.name == name for _, pin in found):
        return name
    named = {pin.name for _, pin in found if identifier(pin.name) == name}
    return named.pop() if len(named) == 1 else name


def typed_spelling(marking: str, owner: str = "") -> str:
    """How pin `marking` of `owner` is written: `[13]` for a number, `.A1` for a name, `getattr(fn, '+')` for `+`."""
    name = identifier(marking)
    return f"{owner}[{marking}]" if marking.isdigit() else f"getattr({owner or 'fn'}, {marking!r})" if name[0] == "_" else f"{owner}.{name}"


def refuse_string_pin(marking: str, owner: str = "") -> Never:
    """Raise the refusal of a pin looked up by a string, with the typed spelling."""
    msg = f"a pin is not looked up by a string, {marking!r}: write {typed_spelling(marking, owner)}"
    raise AuthorError(msg)


def _port_named(ports: Sequence[Terminal], name: str, *, owner: str) -> Terminal:
    """The one port whose marking, or its Python identifier, is `name`; none or two raise `AuthorAttributeError`."""
    name = attribute_pin(name, [(owner, port) for port in ports])
    matches = [port for port in ports if port.name == name]
    if not matches:
        markings = natural_join({port.name for port in ports}) or "none"
        msg = f"this {owner} has no port marked {name!r}; it has: {markings}"
        raise AuthorAttributeError(msg)
    if len(matches) > 1:
        msg = f'port {name!r} is ambiguous on this {owner}: two functions carry it; write item.fn("<function name>"){typed_spelling(name)} instead'
        raise AuthorAttributeError(msg)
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
