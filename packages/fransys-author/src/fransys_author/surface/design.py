"""The surface `Design`: bare tags, a default place and one function block."""

import contextlib
import dataclasses
from typing import cast
lazy from collections.abc import Generator, Mapping
lazy from types import EllipsisType

from fransys_author.design import Design as EngineDesign
from fransys_author.errors import AuthorError
lazy from fransys_author.design import Scope
lazy from fransys_author.handles import Group, Location
lazy from fransys_model.kernel import Draft, Id, natural_join
lazy from fransys_model.vocab import AspectNode, Function

from ._coverage import Coverage
from ._device import Devices
from ._pair import Pairs
from ._rows import IEC, table
from ._series import Series
from ._strip import Strips
from ._tags import bare
from ._units import Units
lazy from ._potential import Given, PortId
lazy from ._rows import RowValue, WiringRow


class Design(Devices, Strips, Series, Pairs, Coverage, Units):
    """One circuit under construction, built through one engine `Design`.

    Does not start a design: call fr.design.
    """

    def __init__(
        self,
        library: Draft,
        *,
        place: str | None = None,
        scope: Scope | None = None,
        wiring: Mapping[WiringRow, RowValue] | None = None,
    ) -> None:
        """Hold `library` and the default `place`; `design()` is the one way to make this.

        `scope` is the engine scope of a unit's child (`d.add`); none makes a fresh engine.
        `wiring` replaces rows of the IEC 60204-1 default table for this design's series.
        """
        self.library = library
        self._engine = cast("EngineDesign", EngineDesign(library) if scope is None else scope)  # a unit's Scope serves the calls used here
        self._place = None if place is None else bare(place, "location")
        self._locations: dict[str, tuple[Location, str]] = {}
        self._declare_default()
        self._function: str | None = None
        self._group: Group | None = None
        self._claimed: set[tuple[str | None, str]] = set()
        self._wiring = table(wiring, IEC)
        self._given: dict[PortId, Given] = {}  # the row a series gave each port (S4)
        self._wired_commons: set[PortId] = set()  # changeover commons a series wired (S7)
        self._carried: dict[PortId, tuple[str, str]] = {}  # a load's PE pin -> (label, series)
        self._taken_channels: set[Id[Function]] = set()  # PLC channels a series took (C6.5)
        self._grouped: set[Id[Function]] = set()  # functions in a d.poles group (C6.4)

    def location(self, name: str, text: str, *, within: str | None = None) -> Location:
        """Declare the place `name` (printed `+name`) with its `text`.

        `within` names the outer place, which must exist: the place prints `+outer+name`.
        Does not place anything: a device takes the default place or its own `place=`.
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
        """Declare the design's default place, if it names one, so a device in it finds it."""
        if self._place is not None:
            self._locations[self._place] = (self._engine.location(self._place, ""), "")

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
    def function(self, name: str, text: str) -> Generator[Group]:
        """Put the devices made inside the block into function `name` (printed `=name`).

        Does not nest; the block yields the handle `d.layout` takes.
        """
        bare(name, "function")
        if self._function is not None:
            msg = f"function {name!r} inside {self._function!r}: function blocks do not nest"
            raise AuthorError(msg)
        group = self._engine.group(name, text)
        self._function, self._group, self._engine._block = name, group, group.id
        try:
            yield group
        finally:
            self._function = self._group = self._engine._block = None

    def draft(self) -> Draft:
        """The records written so far.

        Does not freeze them or merge the library; `fr.build` does both.
        """
        return self._engine._design.draft()

    def _place_node(self, place: Location | EllipsisType | None) -> Location | None:
        """The node of `place`, the design's default for `...`, or a raise; `None` means no place."""
        if place is ...:
            return None if self._place is None else self._locations[self._place][0]
        if place is None:
            return None
        if not isinstance(place, Location):
            msg = f"place= takes a Location from d.location, got {place!r}"
            raise AuthorError(msg)
        if place.id not in {node.id for node, _ in self._locations.values()}:
            have = natural_join(self._locations) or "none"
            msg = f"no place +{place.key[-1]} in this design; declare it with d.location first; places: {have}"
            raise AuthorError(msg)
        return place

    def _claim(self, tag: str, *, per_function: bool) -> str:
        """The engine key name for `tag`, claimed once: a repeat raises."""
        scope = self._function if per_function else None
        if (scope, tag) in self._claimed:
            where = f" in function {scope!r}" if scope else ""
            msg = f"tag {tag!r} is already used{where}; a tag is unique there"
            raise AuthorError(msg)
        self._claimed.add((scope, tag))
        return f"{scope}/{tag}" if scope else tag


def design(
    library: Draft,
    *,
    place: str | None = None,
    wiring: Mapping[WiringRow, RowValue] | None = None,
) -> Design:
    """Start a circuit over the part `library`; `place` is its devices' default place.

    `wiring` replaces rows of the IEC 60204-1 default table for every series.
    Does not load parts: pass the Draft the facade loaded.
    """
    return Design(library, place=place, wiring=wiring)
