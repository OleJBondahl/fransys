"""The build methods of `Scope`: items, strips, cables, harnesses and their wires."""

import itertools
from typing import TYPE_CHECKING, Any, cast
lazy from decimal import Decimal

from fransys_model.derive import coil_ids, has_terminal_template, sorted_pair, spliced
from fransys_model.kernel import AuthoringKey, Id, make_id
from fransys_model.vocab import (
    CableFacet,
    Conductor,
    ConductorKind,
    HarnessFacet,
    Interlock,
    Mate,
    NetClass,
    Node,
    PartBundle,
    PartCategory,
    RailGroup,
)
from fransys_model.vocab import Item as ModelItem
lazy from fransys_model.elecdef import ConductorMark

from ._cable_handles import Cable
from ._design_support import _as_function, _identity, _stamped, _strip_text
from ._earth_net import pe_key
from ._enums import member
from ._keys import scoped
from ._origin import caller_origin
from ._values import number, text, whole
from .errors import AuthorError
from .handles import Fn, Group, Item, Location, Strip, Terminal, TerminalBlock, _item_from_stamped
from .instantiate import instantiate
from .wiring import WireHints, Wiring

if TYPE_CHECKING:
    from fransys_model.kernel import Origin, Record

    from .design import Scope


_MINIMUM_BRIDGE_TERMINALS = 2


def _joint(terminal: TerminalBlock) -> Terminal:
    """The port a bridge sits on: the internal one, else the only port of a part-less external terminal."""
    return terminal.inner if len(terminal.function.ports) > 1 else terminal.outer  # a part-less external terminal has the outer port only


class BuildScope:
    """The build methods of `Scope`: items, strips, cables, harnesses and their wires."""

    __slots__ = ()

    def item(  # noqa: PLR0913 -- the item's identity, placement and six build facts [public keyword API kept, decision 0444]
        self: Scope,
        mpn: str | tuple[str, str] | None,
        *,
        name: str | None = None,
        designation: str | None = None,
        at: Location | None = None,
        group: Group | None = None,
        parent: Item | Strip | None = None,
        position: int | None = None,
        description: str = "",
        installed: bool = True,
        external: bool = False,
    ) -> Item:
        """One physical thing: a part instance, or part-less with `mpn=None`.

        `external=True` marks it supplied and owned by someone else.
        """
        ident = _identity(name, designation)
        if position is not None:
            whole(position, "position", 0)
        key = scoped(self._prefix, ident.name)
        origin = caller_origin()
        parent_id = parent.id if parent is not None else None
        if mpn is None:
            record = ModelItem(
                id=make_id(ModelItem, key),
                key=key,
                part=None,
                parent=parent_id,
                position=position,
                tag=ident.tag,
                description=description,
                installed=installed,
                unit=self._unit,
                external=external,
            )
            self._design._add(record, origin)
            handle = Item(id=record.id, key=key, functions=())
        else:
            stamped = instantiate(
                self._item_bundle(ident.name, mpn),
                key,
                tag=ident.tag,
                parent=parent_id,
                position=position,
                description=description,
                installed=installed,
            )
            handle = self._extend_stamped(key, stamped, origin, external=external)
        self._place_and_group(handle, at=at, group=group, origin=origin)
        return handle

    def _item_bundle(self: Scope, name: str, mpn: str | tuple[str, str]) -> PartBundle:
        """The bundle of `mpn` for `d.item`: a terminal is authored only on a strip (author-0072)."""
        part = self._design._catalogue.find(mpn)
        bundle = self._design._catalogue.bundle(part)
        if part.category is PartCategory.TERMINAL and has_terminal_template(bundle.function_templates):
            msg = f"item {name!r}: part {part.mpn!r} is a terminal, authored only on a strip; use d.terminal_strip(tag, part)"
            raise AuthorError(msg)
        return bundle

    def _extend_stamped(self: Scope, key: AuthoringKey, stamped: tuple[Record, ...], origin: Origin, *, external: bool) -> Item:
        """Mark `stamped` with this scope's unit, add it to the design and return its item handle."""
        stamped = _stamped(stamped, unit=self._unit, external=external)
        self._design._extend(stamped, origin)
        return _item_from_stamped(key, stamped, self._design, self)

    def strip(  # noqa: PLR0913 -- identity, placement and the strip's own facts [public keyword API kept, decision 0444]
        self: Scope,
        designation: str | None,
        *,
        name: str | None = None,
        at: Location | None = None,
        group: Group | None = None,
        external: bool = False,
        description: str = "",
    ) -> Strip:
        """A part-less terminal strip.

        `external=True` flags the strip alone; its terminals are external through the
        parent chain. `description` prints at the strip's list heading.
        """
        ident = _identity(name, designation)
        key = scoped(self._prefix, ident.name)
        origin = caller_origin()
        record = ModelItem(
            id=make_id(ModelItem, key),
            key=key,
            part=None,
            parent=None,
            position=None,
            tag=ident.tag,
            description=description,
            unit=self._unit,
            external=external,
        )
        self._design._add(record, origin)
        self._place(record.id, key, at=at, default=self._at, origin=origin)
        self._place(record.id, key, at=group, default=self._group, origin=origin)
        return Strip(self._design, record.id, key, self._unit, self)

    def cable(  # noqa: PLR0913 -- identity, placement and the cable's own build facts [public keyword API kept, decision 0444]
        self: Scope,
        mpn: str | tuple[str, str],
        *,
        name: str | None = None,
        designation: str | None = None,
        length_mm: int | None = None,
        at: Location | None = None,
        group: Group | None = None,
        parent: Item | None = None,
        external: bool = False,
    ) -> Cable:
        """A cable item: `cable.core(index, a, b)` reads colour from the part.

        `external=True` flags the cable's item; its conductors carry no flag.
        """
        ident = _identity(name, designation)
        key = scoped(self._prefix, ident.name)
        origin = caller_origin()
        part = self._design._catalogue.find(mpn)
        bundle = self._design._catalogue.bundle(part)
        parent_id = parent.id if parent is not None else None
        stamped = instantiate(bundle, key, tag=ident.tag, parent=parent_id)
        handle = self._extend_stamped(key, stamped, origin, external=external)
        facet_key = scoped(key, "cable_facet")
        facet = CableFacet(id=make_id(CableFacet, facet_key), key=facet_key, subject=handle.id, length_mm=length_mm)
        self._design._add(facet, origin)
        self._place(handle.id, key, at=at, default=self._at, origin=origin)
        self._place(handle.id, key, at=group, default=self._group, origin=origin)
        colours = self._design._catalogue.cable_product(part).core_colours
        return Cable(self._design, handle.id, key, colours)

    def harness(
        self: Scope,
        *,
        name: str | None = None,
        designation: str | None,
        at: Location | None = None,
        group: Group | None = None,
        external: bool = False,
    ) -> Item:
        """A harness item: a part-less `d.item(...)`.

        `external=True` is passed to `item`.

        `designation` is required: a part-less harness
        gets no class letter from numbering, so an untagged harness would never gain a
        designation, and `derive.item_designation` now refuses to render one of its
        members instead of silently rendering it flat (model-0043's amendment).
        """
        item = self.item(None, name=name, designation=designation, at=at, group=group, external=external)
        key = scoped(item.key, "harness_facet")
        self._design._add(HarnessFacet(id=make_id(HarnessFacet, key), key=key, subject=item.id), caller_origin())
        return item

    def wiring(self: Scope, *, colour: str, cross_section: str | Decimal, label: str | None = None) -> Wiring:
        """A wire maker with defaults."""
        return Wiring(
            self._design,
            self._prefix,
            self._block,
            self._unit,
            colour=colour,
            cross_section=number(cross_section, "cross_section"),
            label=label,
        )

    def _wire_hints(self: Scope) -> WireHints:
        """A maker for a wire whose row is resolved after freeze (model-0260)."""
        return WireHints(self._design, self._prefix, self._block, self._unit)

    def node(self: Scope, name: str, *ports: Terminal, cls: str = "control", potential: str | None = None) -> None:
        """A declared `Node`; a second net of the same name in the scope is a name clash."""
        net_class = member(NetClass, cls, field="net class")
        key = scoped(self._prefix, "net", name)
        if key == pe_key(self._prefix):
            self._design._nets.refuse_declared(key)
        record = Node(id=make_id(Node, key), key=key, name=name, net_class=net_class, ports=tuple(port.id for port in ports), potential=potential)
        self._design._add(record, caller_origin())

    def series_net(self: Scope, name: str, *ports: Terminal) -> None:
        """Add `ports` to the scope's net `name`; every `node=` of a series naming it joins this one `Node` (SERIES-NET)."""
        text(name, "node=")
        key = scoped(self._prefix, "net", name)
        net_class = member(NetClass, "control", field="net class")
        proto = Node(id=make_id(Node, key), key=key, name=name, net_class=net_class, ports=(), potential=None)
        self._design._nets.collect(proto, tuple(port.id for port in ports), caller_origin())

    def earth(self: Scope, *ports: Terminal) -> None:
        """Collect `ports` for the scope's one `PE` net, which the draft gets when it is read."""
        key = pe_key(self._prefix)
        self._design._nets.earth(key, tuple(p.id for p in ports), caller_origin(), self._design._draft)

    def mate(self: Scope, a: Fn | Item, b: Fn | Item) -> None:
        """Record a mate; the model checks it (`MATES_DISABLED` inside one unit)."""
        fn_a, fn_b = _as_function(a), _as_function(b)
        if fn_a.id == fn_b.id:
            msg = "mate needs two different devices, got one twice"
            raise AuthorError(msg)
        ends = sorted_pair(fn_a.key, fn_b.key)
        key = scoped(self._prefix, "mate", spliced(ends[0]), spliced(ends[1]))
        record = Mate(id=make_id(Mate, key), key=key, a=fn_a.id, b=fn_b.id)
        self._design._add(record, caller_origin())

    def interlock(self: Scope, a: Item, b: Item) -> None:
        """Record a mechanical interlock of two devices; a refusal names the cure (R7325)."""
        if a.id == b.id:
            msg = "fr.interlock needs two different devices, got one twice: pass the other contactor"
            raise AuthorError(msg)
        for item in (a, b):
            if len(coil_ids(cast("Any", item.functions))) != 1:
                msg = f"an interlock joins two devices with one coil each; {'/'.join(item.key)} has not one coil: pass two contactors or relays"
                raise AuthorError(msg)
        ends = sorted_pair(a.key, b.key)
        key = scoped((), "interlock", spliced(ends[0]), spliced(ends[1]))
        record = Interlock(id=make_id(Interlock, key), key=key, a=a.id, b=b.id)
        if self._design._draft.key_of(record.id) is not None:
            msg = f"the interlock of {'/'.join(a.key)} and {'/'.join(b.key)} is stated twice: remove one fr.interlock"
            raise AuthorError(msg)
        self._design._add(record, caller_origin())

    def bridge(self: Scope, *terminals: TerminalBlock) -> None:
        """A `bridge` conductor between each consecutive pair of `terminals`.

        At least two terminals, all children of one strip, none repeated. Each bridge sits
        on its pair's `internal` ports, carries no `wire` facet and no label. The bridge's
        key is its pair's two terminal keys, so the same pair bridged twice is the existing
        duplicate-key error.

        Raises:
            AuthorError: fewer than two terminals, a terminal given twice, or the terminals
                are not all children of one strip.
        """
        self._check_bridge(terminals)
        self._design._bridged.append(frozenset(p.id for t in terminals for p in t.function.ports))
        origin = caller_origin()
        for a, b in itertools.pairwise(terminals):
            ends = sorted_pair(a.key, b.key)
            key = scoped(self._prefix, "bridge", spliced(ends[0]), spliced(ends[1]))
            conductor = Conductor(
                id=make_id(Conductor, key),
                key=key,
                a=_joint(a).id,
                b=_joint(b).id,
                kind=ConductorKind.BRIDGE,
                carrier=None,
                unit=self._unit,
            )
            self._design._add(conductor, origin)

    def rail(self: Scope, *terminals: TerminalBlock, mark: ConductorMark, name: str) -> None:
        """One `RailGroup` over `terminals`: the bridged group the engineer declares a power rail.

        All terminals are children of one strip, none repeated; one terminal is allowed.
        """
        if len(terminals) > 1:
            self._check_bridge(terminals)
        key = scoped(self._prefix, "rail", spliced(terminals[0].key))
        record = RailGroup(id=make_id(RailGroup, key), key=key, terminals=tuple(t.id for t in terminals), mark=mark, name=name)
        self._design._add(record, caller_origin())

    def _check_bridge(self: Scope, terminals: tuple[TerminalBlock, ...]) -> None:
        """Refuse fewer than two terminals, a repeated terminal, or terminals of several strips."""
        if len(terminals) < _MINIMUM_BRIDGE_TERMINALS:
            msg = (
                f"a bridge needs at least {_MINIMUM_BRIDGE_TERMINALS} terminals, "
                f"got {len(terminals)}; "
                "bridge a strip with d.terminal_strip(bridged=...)"
            )
            raise AuthorError(msg)
        seen: set[Id[ModelItem]] = set()
        for terminal in terminals:
            if terminal.id in seen:
                msg = f"terminal '{'/'.join(terminal.key)}' is given twice to a bridge"
                raise AuthorError(msg)
            seen.add(terminal.id)
        strip_keys = [self._strip_key(terminal) for terminal in terminals]
        if len(set(strip_keys)) > 1:
            named = ", ".join(
                f"'{'/'.join(terminal.key)}' (strip {_strip_text(strip_key)})" for terminal, strip_key in zip(terminals, strip_keys, strict=True)
            )
            msg = f"a bridge needs terminals of one strip; got {named}"
            raise AuthorError(msg)

    def _strip_key(self: Scope, terminal: TerminalBlock) -> AuthoringKey | None:
        """The authoring key of the item `terminal` is a child of, or `None`."""
        record = self._design._draft.record_of(terminal.id)
        if not isinstance(record, ModelItem) or record.parent is None:
            return None
        return self._design._draft.key_of(record.parent)
