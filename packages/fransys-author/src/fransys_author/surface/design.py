"""The surface `Design`: bare tags, a default location and one group block."""

import contextlib
import dataclasses
from typing import TYPE_CHECKING, NoReturn, cast
lazy from collections.abc import Generator, Mapping
lazy from types import EllipsisType

from fransys_author._origin import caller_origin
from fransys_author.design import Design as EngineDesign
from fransys_author.errors import AuthorError
lazy from fransys_author.design import Scope
lazy from fransys_author.handles import Group, Location
lazy from fransys_model.kernel import Draft, natural_join
lazy from fransys_model.vocab import AspectNode

from ._cable import Cables
from ._coverage import Coverage
from ._device import Devices
from ._ledger import Ledger
from ._removed import refuse_moved
from ._rows import DEFAULT_ROWS, table, wiring_table
from ._strip import Strips
from ._supplies import Supplies
from ._tags import bare
from ._units import Units
lazy from ._rows import RowValue, WiringRow


class Design(Devices, Strips, Supplies, Cables, Coverage, Units):
    """One design under construction, built through one engine `Design`.

    The levels are circuit (implicit: `fr.series` makes it), group (`d.group`), unit (`d.add`)
    and system (the whole integrated design).

    Does not start a design: call fr.design.
    """

    def __init__(
        self,
        library: Draft,
        *,
        location: str | None = None,
        scope: Scope | None = None,
        wiring: Mapping[WiringRow, RowValue] | None = None,
    ) -> None:
        """Hold `library` and the default `location`; `design()` is the one way to make this.

        `scope` is the engine scope of a unit's child (`d.add`); none makes a fresh engine.
        `wiring` replaces rows of the default table for this design's series.
        """
        self.library = library
        self._engine = cast("EngineDesign", EngineDesign(library) if scope is None else scope)  # a unit's Scope serves the calls used here
        self._default_location = None if location is None else bare(location, "location")
        self._locations: dict[str, tuple[Location, str]] = {}
        self._declare_default()
        self._group_name: str | None = None
        self._group: Group | None = None
        self._claimed: set[tuple[str | None, str]] = set()
        self._ledger = Ledger(library, self._engine, table(wiring, DEFAULT_ROWS))
        if scope is None:  # the root design's table is the model's; a unit's never moves it (R5676)
            self._engine._add(wiring_table(self._ledger._wiring), caller_origin())
        self._engine._ledger = self._ledger

    if not TYPE_CHECKING:

        def __getattr__(self, name: str) -> NoReturn:
            """Refuse a missing name; a connection verb that moved to `fr` names its new spelling."""
            refuse_moved("Design", name)

    def location(self, name: str, text: str, *, within: str | None = None) -> Location:
        """Declare the location `name` (printed `+name`) with its `text`.

        `within` names the outer place, which must exist: the place prints `+outer+name`.
        Does not place anything: a device takes the default location or its own `location=`.
        """
        bare(name, "location")
        outer = None if within is None else self._outer_place(name, within)
        known = self._locations.get(name)
        if known is None:
            node = self._engine.location(name, text, outer)
            self._locations[name] = (node, text)
            return node
        return self._known_place(name, text, known, outer)

    def _declare_default(self) -> None:
        """Declare the design's default location, if it names one, so a device in it finds it."""
        if self._default_location is not None:
            self._locations[self._default_location] = (self._engine.location(self._default_location, ""), "")

    def _outer_place(self, name: str, within: str) -> Location:
        """The place `within`, or a raise listing the places made so far."""
        bare(within, "location")
        if within not in self._locations:
            have = natural_join(self._locations) or "none"
            msg = f"no place {within!r} to put {name!r} within; places: {have}"
            raise AuthorError(msg)
        return self._locations[within][0]

    def _known_place(self, name: str, text: str, known: tuple[Location, str], outer: Location | None) -> Location:
        """A repeat call for `name`: it may add its text once, and never moves the place."""
        node, had = known
        records = self._engine._design._draft._records  # A place a device made first
        old = cast("AspectNode", records[node.id])  # the record of a place is an AspectNode
        if outer is not None and old.parent != outer.id:
            msg = f"place {name!r} already exists elsewhere; give within= when it is first made"
            raise AuthorError(msg)
        if had and text and had != text:
            msg = f"place {name!r} has the text {had!r} and was given {text!r}; a place has one text"
            raise AuthorError(msg)
        if text and not had:
            records[node.id] = dataclasses.replace(old, description=text)
            self._locations[name] = (node, text)
        return node

    @contextlib.contextmanager
    def group(self, name: str, text: str) -> Generator[Group]:
        """Put the devices made inside the block into group `name` (printed `=name`).

        Does not nest; the block yields the handle `d.layout` takes.
        """
        bare(name, "function")
        if self._group_name is not None:
            msg = f"group {name!r} inside {self._group_name!r}: group blocks do not nest"
            raise AuthorError(msg)
        group = self._engine.group(name, text)
        self._group_name, self._group, self._engine._block = name, group, group.id
        try:
            yield group
        finally:
            self._group_name = self._group = self._engine._block = None

    def draft(self) -> Draft:
        """The records written so far.

        Does not freeze them or merge the library; `fr.build` does both.
        """
        return self._engine._design.draft()

    def _place_node(self, location: Location | EllipsisType | None) -> Location | None:
        """The node of `location`, the design's default for `...`, or a raise; `None` means no location."""
        if location is ...:
            return None if self._default_location is None else self._locations[self._default_location][0]
        if location is None:
            return None
        if not isinstance(location, Location):
            msg = f"location= takes a Location from d.location, got {location!r}"
            raise AuthorError(msg)
        if location.id not in {node.id for node, _ in self._locations.values()}:
            have = natural_join(self._locations) or "none"
            msg = f"no location +{location.key[-1]} in this design; declare it with d.location first; locations: {have}"
            raise AuthorError(msg)
        return location

    def _claim(self, tag: str, *, per_group: bool) -> str:
        """The engine key name for `tag`, claimed once: a repeat raises."""
        scope = self._group_name if per_group else None
        if (scope, tag) in self._claimed:
            where = f" in group {scope!r}" if scope else ""
            msg = f"tag {tag!r} is already used{where}; a tag is unique there"
            raise AuthorError(msg)
        self._claimed.add((scope, tag))
        return f"{scope}/{tag}" if scope else tag


def design(
    library: Draft,
    *,
    location: str | None = None,
    wiring: Mapping[WiringRow, RowValue] | None = None,
) -> Design:
    """Start a circuit over the part `library`; `location` is its devices' default location.

    `wiring` replaces rows of the default table for every series.
    Does not load parts: pass the Draft the facade loaded.
    """
    return Design(library, location=location, wiring=wiring)
