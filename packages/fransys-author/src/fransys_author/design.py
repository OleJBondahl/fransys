"""`Design` and `Scope`: the builder, no global state; `fr.build` merges `parts`."""

import itertools
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast, override

from fransys_model.derive import same_but_block, spliced
from fransys_model.kernel import AuthoringKey, Draft, Id, MergeConflictError, Origin, Record, make_id
from fransys_model.layout import ConnectorView, ConnectorViewHint, GroupSheet, ItemOrder, OrderHint
from fransys_model.vocab import (
    Aspect,
    AspectNode,
    Boundary,
    Conductor,
    ParallelLoop,
    Placement,
    Project,
    Revision,
    UnitRelease,
    WireRowHint,
)
from fransys_model.vocab import Function as ModelFunction
from fransys_model.vocab import Item as ModelItem
from fransys_model.vocab import Terminal as ModelTerminal
from fransys_model.vocab import Unit as ModelUnit

from . import _values
from ._catalogue import build_catalogue
from ._design_support import _name_clash_message
from ._keys import scoped
from ._level import written_level
from ._nets import Nodes
from ._origin import caller_origin
from ._power import SeriesPower, power_paths
from ._release import unit_release
from ._scope_build import BuildScope
from ._scope_unit import UnitScope
from ._supply import SupplyScope
from .errors import AuthorError
from .wiring import LinkScope
lazy from .handles import Group

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .handles import Item, Location


_MINIMUM_ORDER_GROUPS = 2


def _group_handles(verb: str, example: str, groups: tuple[object, ...]) -> None:
    """Refuse the first of `groups` that is not a group handle, naming the call to write."""
    for group in groups:
        if not isinstance(group, Group):
            msg = (
                f"fr.layout.{verb} takes group handles, got {repr(group) if isinstance(group, str) else 'a ' + type(group).__name__}: "
                f"pass the handle of `with d.group(...) as pumps`, e.g. fr.layout.{verb}({example})"
            )
            raise AuthorError(msg)


class Scope(UnitScope, BuildScope, LinkScope, SupplyScope):
    """A design-like object whose keys start with its own prefix.

    `d.scope("p1", at=c1, group=g1)` returns one, for a reusable unit: a plain Python
    function taking a `Scope` and its own options. `at`/`group` are this scope's
    defaults for every item it creates, inherited by a nested scope unless overridden.
    """

    __slots__ = ("_at", "_block", "_design", "_group", "_held", "_ledger", "_prefix", "_release", "_unit")

    def __init__(  # noqa: PLR0913 -- this scope's own prefix, defaults, unit and unit release [public keyword API kept, decision 0444]
        self,
        design: Design,
        prefix: AuthoringKey,
        *,
        at: Location | None = None,
        group: Group | None = None,
        unit: Id[ModelUnit] | None = None,
        release: UnitRelease | None = None,
    ) -> None:
        """Not called directly outside this package; use `Design(parts)` or `d.scope(...)`."""
        self._design = design
        self._prefix = prefix
        self._at = at
        self._group = group
        self._block: Id[AspectNode] | None = None  # the group block `d.group` is writing in (model-0442)
        self._unit = unit
        self._release = release
        self._held: list[tuple[Boundary, Origin, bool]] | None = None
        self._ledger: Any = None  # the surface's ledger of this scope, set by the surface `Design` (author-0002)

    # -- structure --------------------------------------------------------------

    def scope(self, name: str, *, at: Location | None = None, group: Group | None = None) -> Scope:
        """A nested scope; every key it writes starts with this scope's prefix plus `name`."""
        prefix = scoped(self._prefix, name)
        child = Scope(
            self._design,
            prefix,
            at=at if at is not None else self._at,
            group=group if group is not None else self._group,
            unit=self._unit,
            release=self._release,
        )
        child._held = self._held
        return child

    def unit(  # noqa: PLR0913 -- the release's own five fields plus the name [public keyword API kept, decision 0444]
        self,
        name: str,
        *,
        version: int = 1,
        revision: int,
        interface: str,
        title: str = "",
        number: str = "",
        tag: str | None = None,
        from_release: bool = False,
    ) -> Scope:
        """Write a `UnitRelease` and a `Unit` of it, and return a scope whose unit is the `Unit`.

        The release (`name`, `version`, `revision`, `interface`, `title`, `number`) is the product:
        every instance of one release writes an identical record, which the draft keeps once.
        `title` and `number` are the unit's own title and document number, default `""`;
        `tag` is the instance's tag; `from_release` marks the instance as printed by its own release.
        Every item created through the returned scope, or one nested in it, gets `unit=`
        the new `Unit`, whose `parent` is the unit of `self`, or `None`.

        Raises:
            AuthorError: this prefix already has a unit (`s.unit()` called twice).
            MergeConflictError: another instance wrote a release of the same name, version and
                revision with different content; it names both origins.
        """
        key = scoped(self._prefix, "unit")
        unit_id = make_id(ModelUnit, key)
        if self._design._draft.key_of(unit_id) is not None:
            existing = cast("ModelUnit", self._design._draft.record_of(unit_id))
            existing_release = cast("UnitRelease", self._design._draft.record_of(existing.release))
            msg = f"this scope already has a unit ({existing_release.name!r}); one per prefix"
            raise AuthorError(msg)
        release = unit_release(name, version, revision, interface, title=title, number=number)
        origin = caller_origin()
        # Not `_add`: its name-clash AuthorError words a `name=` fix; a release conflict is
        # the draft's own `MergeConflictError`, naming both origins.
        self._design._draft.add(release, origin=origin)
        level = None if tag is None else written_level("tag", Aspect.PRODUCT, tag)
        record = ModelUnit(id=unit_id, key=key, release=release.id, parent=self._unit, tag=level, from_release=from_release)
        self._design._add(record, origin)
        return Scope(
            self._design,
            self._prefix,
            at=self._at,
            group=self._group,
            unit=record.id,
            release=release,
        )

    def order(self, *groups: Group) -> None:
        """Draw each neighbour pair of `groups` in order: one `order_hint` each."""
        if len(groups) < _MINIMUM_ORDER_GROUPS:
            msg = f"fr.layout.order needs at least {_MINIMUM_ORDER_GROUPS} groups, got {len(groups)}"
            raise AuthorError(msg)
        _group_handles("order", "pumps, valves", groups)
        origin = caller_origin()
        for before, after in itertools.pairwise(groups):
            key = scoped(self._prefix, "order", spliced(before.key), spliced(after.key))
            record = OrderHint(id=make_id(OrderHint, key), key=key, before=before.id, after=after.id)
            self._design._add(record, origin)

    def order_items(self, sides: list[tuple[Id[ModelFunction], ...]]) -> None:
        """One `item_order` hint for each neighbour pair of the function sets `sides`."""
        if len(sides) < _MINIMUM_ORDER_GROUPS:
            msg = f"fr.layout.order needs at least {_MINIMUM_ORDER_GROUPS} devices or functions, got {len(sides)}"
            raise AuthorError(msg)
        keys = [[spliced(cast("Any", self._design._draft.record_of(f)).key) for f in side] for side in sides]
        for (before, first), (after, then) in itertools.pairwise(zip(sides, keys, strict=True)):
            key = scoped(self._prefix, "item_order", *first, "before", *then)
            self._design._add(ItemOrder(id=make_id(ItemOrder, key), key=key, before=before, after=after), caller_origin())

    def connector_view(self, view: ConnectorView, functions: Iterable[Id[ModelFunction]]) -> None:
        """One `connector_view` hint per function; a second, different view is an AuthorError."""
        for function in functions:
            key = scoped((), "connector_view", spliced(cast("Any", self._design._draft.record_of(function)).key))
            hint = ConnectorViewHint(id=make_id(ConnectorViewHint, key), key=key, function=function, view=view)
            if (first := self._design._draft.origin_of(hint.id)) is None:
                self._design._add(hint, caller_origin())
            elif cast("ConnectorViewHint", self._design._draft.record_of(hint.id)).view is not view:
                msg = f"fr.layout.connector_view gives {'/'.join(key[1:])} both views, first at {first.file}:{first.line}: keep one call"
                raise AuthorError(msg)

    def sheet(self, *groups: Group, title: str | None = None) -> None:
        """Give `groups` a run of pages of their own: one `group_sheet` record, no page number."""
        if not groups:
            msg = "fr.layout.sheet needs at least one group, got none"
            raise AuthorError(msg)
        _group_handles("sheet", "pumps", groups)
        origin = caller_origin()
        for i, group in enumerate(groups):
            if first := self._design._sheeted.get(group.id) or (origin if group in groups[:i] else None):
                label = cast("AspectNode", self._design._draft.record_of(group.id)).label.text
                msg = (
                    f"fr.layout.sheet: ={label} is given twice, first at {first.file}:{first.line}, "
                    f"again at {origin.file}:{origin.line}: keep it in one call"
                )
                raise AuthorError(msg)
        self._design._sheeted |= dict.fromkeys((group.id for group in groups), origin)
        key = scoped(self._prefix, "sheet", spliced(groups[0].key))
        record = GroupSheet(id=make_id(GroupSheet, key), key=key, groups=tuple(g.id for g in groups), title=title, unit=self._unit)
        self._design._add(record, origin)

    # -- shared placement --------------------------------------------------------------

    def _place(
        self,
        item_id: Id[ModelItem],
        key: AuthoringKey,
        *,
        at: Location | Group | None,
        default: Location | Group | None,
        origin: Origin,
    ) -> None:
        """One `placement` of `item_id` at `at` (a `+` node or a `=` node), else `default`."""
        resolved = at if at is not None else default
        if resolved is not None:
            placement_key = scoped(key, "at", *resolved.key)
            placement = Placement(
                id=make_id(Placement, placement_key),
                key=placement_key,
                item=item_id,
                node=resolved.id,
            )
            self._design._add(placement, origin)

    def _place_and_group(self, item: Item, *, at: Location | None, group: Group | None, origin: Origin) -> None:
        """`group=` is a placement at the `=` node, exactly like `at=` at `+`."""
        self._place(item.id, item.key, at=at, default=self._at, origin=origin)
        self._place(item.id, item.key, at=group, default=self._group, origin=origin)


class Design(Scope):
    """The builder: holds the draft being written and the part catalogue."""

    __slots__ = (
        "__weakref__",
        "_added_units",
        "_assumed_version",
        "_bridged",
        "_catalogue",
        "_draft",
        "_hints",
        "_nets",
        "_project_version",
        "_series",
        "_sheeted",
        "_spelled",
    )

    def __init__(self, parts: Draft) -> None:
        """Read `parts` once into a private index by `(manufacturer, mpn)` and by `mpn`."""
        self._draft = Draft()
        self._nets = Nodes()
        self._spelled: dict[Id[AspectNode], str] = {}  # a scope name as first written, by node id (R5722)
        self._series: list[SeriesPower] = []  # what each series said of power, in call order
        self._sheeted: dict[Id[AspectNode], Origin] = {}  # each group on a sheet: its call (SHEET-HINT)
        self._hints: list[tuple[SeriesPower | None, WireRowHint | ParallelLoop, Origin]] = []  # row hints, written when the draft is read
        self._bridged: list[frozenset[Id[ModelTerminal]]] = []  # per `bridge` call: every port of its terminals (S3)
        self._catalogue = build_catalogue(parts)
        self._project_version: int | None = None
        self._assumed_version = False
        # What `d.add` returned, by id, with the unit it built.
        self._added_units: dict[int, tuple[object, Id[ModelUnit] | None]] = {}
        super().__init__(self, ())

    def project(  # noqa: PLR0913 -- the title-block facts, project()'s own shape [public keyword API kept, decision 0444]
        self,
        *,
        title: str,
        number: str,
        customer: str,
        revision: int,
        author: str,
        version: int = 1,
    ) -> None:
        """The title-block facts every document shows; at most one per model.

        `revision` names the current history entry; `version` is the release version.
        """
        if version != 1 and self._assumed_version:
            msg = (
                f"project(version={version}) came after a d.revision(...) without version=, "
                "which was written as version 1; call d.project(...) first, "
                "or pass version= to d.revision(...)"
            )
            raise AuthorError(msg)
        for field, value in (("title", title), ("number", number), ("customer", customer), ("author", author)):
            _values.text(value, field)
        key = ("project",)
        record = Project(
            id=make_id(Project, key),
            key=key,
            title=title,
            number=number,
            customer=customer,
            revision=revision,
            author=author,
            version=version,
        )
        self._add(record, caller_origin())
        self._project_version = version

    @override
    def revision(
        self,
        revision: int,
        *,
        date: str,
        text: str,
        created: str,
        checked: str = "",
        approved: str = "",
        version: int | None = None,
    ) -> None:
        """Write one `Revision` history entry for the project (`release=None`).

        `version=None` is the project's version, else 1; same version and revision must match.
        """
        entry_version = version if version is not None else self._project_version
        if entry_version is None:
            entry_version = 1
            self._assumed_version = True
        key = scoped(self._prefix, "revision", str(entry_version), str(revision))
        self._write_revision(
            Revision(
                id=make_id(Revision, key),
                key=key,
                release=None,
                version=entry_version,
                revision=revision,
                date=date,
                text=text,
                created=created,
                checked=checked,
                approved=approved,
            )
        )

    def draft(self) -> Draft:
        """The `Draft` written so far; `fr.build` merges it with the part catalogue's own.

        Each net's collected ports become its `Node` here, and a later call naming a net raises.
        """
        for net, origin in self._nets.nodes():
            self._add(net, origin)
        self._write_hints()
        return self._draft

    def _add_hint(self, power: SeriesPower | None, hint: WireRowHint | ParallelLoop, origin: Origin) -> None:
        """Hold `hint` until the draft is read: a series is a power path only over every bridge, so its flag waits."""
        self._hints.append((power, hint, origin))

    def _write_hints(self) -> None:
        """Write each held hint, `power` set when its series is a power path over the bridges made so far."""
        paths = power_paths(self._series, self._bridged)
        for power, hint, origin in self._hints:
            self._add(replace(hint, power=True) if power in paths else hint, origin)
        self._hints.clear()

    def _add(self, record: Record, origin: Origin) -> None:
        first = self._draft.origin_of(record.id) if isinstance(record, ModelItem) else None
        if self._made_again(record):
            return
        try:
            self._draft.add(record, origin=origin)
        except MergeConflictError as exc:
            raise AuthorError(_name_clash_message(record, clash=exc)) from exc
        if first is not None:
            raise AuthorError(_name_clash_message(record, first, origin))

    def _made_again(self, record: Record) -> bool:
        """Whether `record` is a wire or group made before, in another block: the first block stands (model-0442)."""
        return isinstance(record, Conductor | ParallelLoop) and same_but_block(self._draft.record_of(record.id), record)

    def _extend(self, records: Iterable[Record], origin: Origin) -> None:
        for record in records:
            self._add(record, origin)
