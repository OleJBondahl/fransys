"""Devices: `d.device("Q1", part)` and the checked references on what it returns."""

from types import NoneType
from typing import TYPE_CHECKING, Any, Literal, Never, cast, overload, override
lazy from collections.abc import Mapping
lazy from types import EllipsisType

from fransys_author import _values
from fransys_author._catalogue import part_pair
from fransys_author.errors import AuthorAttributeError, AuthorError
from fransys_author.handles import attribute_pin
from fransys_author.surface._box import check_box, with_box
from fransys_author.surface._handles import Fn, Terminal, pick
from fransys_author.surface._tags import bare
lazy from fransys_author.design import Scope
lazy from fransys_author.handles import Item, Location, Strip, TerminalBlock, refuse_string_pin, typed_spelling
lazy from fransys_author.surface import _contacts
lazy from fransys_author.surface._mount import mount
lazy from fransys_author.surface._parent import own_handle, parent_item
lazy from fransys_model.kernel import Id, natural_join
lazy from fransys_model.vocab import Item as ModelItem
lazy from fransys_model.vocab import identifier

if TYPE_CHECKING:
    from fransys_author.surface._box_device import BoxDevice
    from fransys_author.surface._strip import TerminalStrip
    from fransys_author.surface.design import Design


class Device[K: str = Any, R = Fn]:
    """One device: `Q1`. A function by name (`Q1.coil`); a pin is on its function (`Q1.main[2]`).

    `K` is the names it accepts and `R` what a name gives: any and `Fn` by default; none on `TypedDevice`, whose stub names them;
    a pin on `BoxDevice`, which is then a `Device[Any, Terminal]`, not a bare `Device`.

    Does not have pins of its own, a box with no part aside: the refusal names the function spelling.
    """

    def __init__(self, label: str, item: Item, scope: Scope | None = None, designation: str | None = None) -> None:
        """Wrap the engine `item` as `label`, made in `scope`, with its authored `designation`."""
        self._label, self._item, self._scope, self._designation = label, item, scope, designation
        self._is_harness = False  # set by `d.harness` and by a cable put under the device

    @property
    def designation(self) -> str | None:
        """The designation given to `d.device("K1", ...)`, as written; `None` when the call gave none.

        Does not read the printed designation: `fr.tag` does.
        """
        return self._designation

    @property
    def id(self) -> Id[ModelItem]:
        """The model id of the device, the key `fr.tag` reads it by after a build.

        Does not change between the draft and the built model.
        """
        return self._item.id

    def _pins(self) -> list[tuple[str, Terminal]]:
        return [(f.name, pin) for f in self._item.functions for pin in f.ports]

    def _is_box(self) -> bool:
        return all(f.name == "box" for f in self._item.functions)

    def _pin(self, marking: str, error: type[AuthorError]) -> Terminal:
        pins = self._pins()
        on = [] if self._is_box() else [identifier(fn) for fn, pin in pins if pin.name == marking]
        if not on:
            return pick(self._label, marking, pins, error)
        spellings = natural_join(typed_spelling(marking, f"{self._label}.{fn}") for fn in on)
        msg = f"{self._label} has no pins of its own: write {spellings}"
        raise error(msg)

    @override
    def __dir__(self) -> list[str]:
        """The attribute names, and for a part-less box its pins too, so completion lists them."""
        pins = {identifier(pin.name) for _, pin in self._pins()} if self._is_box() else set()
        return sorted({*super().__dir__(), *pins})

    if TYPE_CHECKING:  # a name is a function; only `BoxDevice` declares `[ ]`

        def __getattr__(self, name: K) -> R:
            """The function `name` (`Q1.coil`).

            Does not guess: an unknown name raises an `AttributeError` that lists the functions.
            """

    else:

        def __getitem__(self, m: int) -> Terminal:
            """A box's pin `E1[1]`.

            Does not serve a device with a part, or a string.
            """
            if isinstance(m, str) and self._is_box():
                refuse_string_pin(m, self._label)
            return self._pin(str(m), AuthorError)

        def __getattr__(self, name: str) -> Fn | Terminal:
            """The function `name` (`Q1.coil`), else a box's pin of that name (`E1.U`).

            Does not guess: an unknown name raises an `AttributeError` that lists the candidates.
            """
            if name.startswith("__") or "_item" not in vars(self):  # copy, unpickle: no recursion
                raise AuthorAttributeError(name)
            box, pins = self._is_box(), self._pins()
            for function in self._item.functions:
                if not box and name in (function.name, identifier(function.name)):
                    return Fn(self._label, function, self._scope)
            pin_name = attribute_pin(name, pins)
            if any(pin.name == pin_name for _, pin in pins):
                return self._pin(pin_name, AuthorAttributeError)
            listed = natural_join((typed_spelling(p.name, self._label) for _, p in pins) if box else (f.name for f in self._item.functions))
            msg = f"{self._label} has no function or pin {name!r}; {'pins' if box else 'functions'}: {listed}"
            raise AuthorAttributeError(msg)


class TypedFn(Fn[Never]):
    """The base a generated module subclasses for one function of one part.

    Does not add behaviour: its subclass only declares pins for the type checker.
    """


class TypedDevice[N: str = str, S = Any](Device[Never]):
    """The base a generated module subclasses for one part; `mpn` is its whole contract.

    `N` is the part's function names and `S` the subclass itself: `device` types `interface=` by
    one and returns the other.

    Does not add behaviour: its subclass only declares functions and pins.
    """

    def __accepts__(self, name: N) -> None:
        """Use `N` contravariantly, so the checker rejects a name outside the part's functions."""


def _one_maker(design: Design, mpn: str | tuple[str, str]) -> None:
    """Raise when `mpn` is made by more than one manufacturer in the catalogue; a key names one part."""
    if isinstance(mpn, tuple):
        return
    parts = design._engine._design._catalogue.by_mpn.get(mpn, ())
    if len(parts) > 1:
        makers = natural_join(part_pair(part)[0] for part in parts)
        msg = f"MPN {mpn!r} is ambiguous across manufacturers ({makers}); the engineer API takes one part per MPN"
        raise AuthorError(msg)


def _check_tag(tag: str | None, name: str | None) -> None:
    if tag is not None:
        bare(tag, "device")
    elif name is None:
        msg = "give a tag, or name= for a device with no tag"
        raise AuthorError(msg)


def part_ref(part: str | type[Device]) -> str | tuple[str, str]:
    """What a `part` argument stands for: a string MPN, a part class's `mpn`, or its `key` when it has no MPN."""
    if isinstance(part, str):
        return part
    ref = getattr(part, "mpn", None) or getattr(part, "key", None)
    if not (isinstance(part, type) and issubclass(part, Device) and isinstance(ref, (str, tuple))):
        msg = f"part must be an MPN string or a part class with an mpn or key, not {part!r}"
        raise AuthorError(msg)
    return cast("str | tuple[str, str]", ref)


def _checked_mpn(
    design: "Design",
    part: str | type[Device] | None,
    tag: str | None,
    name: str | None,
    contacts: str | Mapping[str, str] | None,
) -> str | tuple[str, str] | None:
    """The MPN (or key) of `part` after the tag and one-maker checks; `None` for a part-less box."""
    mpn = None if part is None else part_ref(part)
    _check_tag(tag, name)
    if mpn is not None:
        _one_maker(design, mpn)
        _contacts.validate(design, mpn, contacts)
    return mpn


def _named(item: Item | TerminalBlock, what: str, *, spec: bool | tuple[str, ...]) -> list[Any]:
    """The functions of `item` that `spec` names: `True` is every one, a tuple the named ones."""
    if spec is False or spec == ():
        return []
    functions = item.functions if isinstance(item, Item) else (item.function,)
    if spec is True:
        return list(functions)
    _values.names(spec, f"{what}=")
    have = {f.name: f for f in functions}
    for name in spec:
        if name not in have:
            names = natural_join(have)
            msg = f"{what}= names {name!r}, which the part lacks; functions: {names}"
            raise AuthorError(msg)
    return [have[name] for name in spec]


def _mark_boundary(
    design: Design,
    item: Item | TerminalBlock,
    *,
    interface: bool | tuple[str, ...],
    unused: bool | tuple[str, ...],
    accessory: bool = False,
) -> None:
    """Mark `interface` functions boundaries; `unused` ones are left open on purpose too.

    A function only `unused` is a boundary just when the unit's interface holds it (author-0066).
    """
    quiet = _named(item, "unused", spec=unused)
    named = _named(item, "interface", spec=interface)
    for fn in named:
        design._engine.boundary(fn)
    for fn in quiet:
        if fn not in named:
            design._engine.boundary_if_returned(fn, accessory=accessory)
        design._engine.unused(fn)


def _parent_handle(design: "Design", parent: "Device | TerminalStrip | None") -> Item | Strip | None:
    """The handle `parent=` nests under: a device's item, a strip, or a refusal."""
    if parent is None:
        return None
    holder = parent._item if isinstance(parent, Device) else parent_item(design, parent)
    own_handle("d.device parent=", design, parent)
    return holder


class Devices:
    """The `device` call of `Design`."""

    @overload
    def device[N: str, S](
        self: "Design",
        designation: str | None,
        part: type[TypedDevice[N, S]],
        *,
        location: Location | EllipsisType | None = ...,
        parent: "Device | TerminalStrip | None" = None,
        name: str | None = None,
        interface: bool | tuple[N, ...] = False,
        unused: bool | tuple[N, ...] = False,
        mounted_on: Device | Fn | None = None,
        description: str = "",
        position: int | None = None,
        installed: bool = True,
        external: bool = False,
        contacts: str | Mapping[str, str] | None = None,
    ) -> S: ...
    @overload
    def device[D: Device](
        self: "Design",
        designation: str | None,
        part: type[D],
        *,
        location: Location | EllipsisType | None = ...,
        parent: "Device | TerminalStrip | None" = None,
        name: str | None = None,
        interface: bool = False,
        unused: bool = False,
        mounted_on: Device | Fn | None = None,
        description: str = "",
        position: int | None = None,
        installed: bool = True,
        external: bool = False,
        contacts: str | Mapping[str, str] | None = None,
    ) -> D: ...
    @overload
    def device(
        self: "Design",
        designation: str,
        part: None,
        *,
        terminals: tuple[str, ...],
        external: Literal[True],
        location: Location | EllipsisType | None = ...,
        parent: "Device | TerminalStrip | None" = None,
        name: str | None = None,
        description: str = "",
        position: int | None = None,
    ) -> BoxDevice: ...
    @overload
    def device(
        self: "Design",
        designation: str | None,
        part: str,
        *,
        location: Location | EllipsisType | None = ...,
        parent: "Device | TerminalStrip | None" = None,
        name: str | None = None,
        interface: bool | tuple[str, ...] = False,
        unused: bool | tuple[str, ...] = False,
        mounted_on: Device | Fn | None = None,
        description: str = "",
        position: int | None = None,
        installed: bool = True,
        external: bool = False,
        contacts: str | Mapping[str, str] | None = None,
    ) -> Any: ...  # noqa: ANN401 -- the string-MPN path is untyped by design; a Device return breaks the tuple[Device, ...] flows of the tests
    def device(  # noqa: PLR0913 -- the call's own spec signature [public keyword API kept, decision 0444]
        self: "Design",
        designation: str | None,
        part: str | type[Device] | None,
        *,
        terminals: tuple[str, ...] | None = None,
        location: Location | EllipsisType | None = ...,
        parent: "Device | TerminalStrip | None" = None,
        name: str | None = None,
        interface: bool | tuple[str, ...] = False,
        unused: bool | tuple[str, ...] = False,
        mounted_on: Device | Fn | None = None,
        description: str = "",
        position: int | None = None,
        installed: bool = True,
        external: bool = False,
        contacts: str | Mapping[str, str] | None = None,
    ) -> Any:
        """Add device `designation` (printed `-tag`) of `part`, a part class or an MPN string.

        Does not take a prefixed tag or mount by name. `interface`, `unused`: `True` or names.
        `part=None` makes an `external=True` box of `terminals=`, with a tag and no BOM line.
        """
        check_box(part, tag=designation, external=external, terminals=terminals)
        mpn = _checked_mpn(self, part, designation, name, contacts)
        holder = _parent_handle(self, parent)
        _values.instance(mounted_on, (Device, Fn, NoneType), "mounted_on=", "a device or a function")
        own_handle("d.device mounted_on=", self, mounted_on)
        key = self._claim(name or designation or "", per_group=True)
        item = self._engine.item(
            mpn,
            name=key,
            designation=designation,
            at=self._place_node(location),
            group=self._group,
            parent=holder,
            position=position,
            description=description,
            installed=installed,
            external=external,
        )
        if mpn is None:
            item = with_box(self._engine, item, terminals or ())
        _mark_boundary(
            self,
            item,
            interface=interface,
            unused=unused,
            accessory=designation is None and holder is not None,
        )
        _contacts.fit(self, item, contacts)
        made = (part if isinstance(part, type) else Device)(name or designation or "", item, self._engine, designation)
        if mounted_on is not None:
            mount(self._ledger, made, mounted_on)
        return made
