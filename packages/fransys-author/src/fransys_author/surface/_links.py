"""Links: `harness` and `rack` through the engine; `fr.earth` and `fr.mate` are in `_verbs`."""

from typing import TYPE_CHECKING
lazy from types import EllipsisType

from fransys_author.errors import AuthorError
from fransys_author.surface._device import Device
from fransys_author.surface._drawn_with import UnitHandle, drawn_with_unit
from fransys_author.surface._handles import Fn
from fransys_author.surface._tags import bare
lazy from fransys_author.handles import Location

if TYPE_CHECKING:
    from fransys_author.handles import Fn as EngineFn
    from fransys_author.handles import Item
    from fransys_author.surface.design import Design


def engine_handle(target: object, call: str) -> Item | EngineFn:
    """The engine handle of a surface `Device` or `Fn`."""
    if isinstance(target, Device):
        return target._item
    if isinstance(target, Fn):
        return target._fn
    msg = f"{call} takes a device or a function, got {type(target).__name__}"
    raise AuthorError(msg)


class Links:
    """The link calls of the surface `Design`."""

    def harness(
        self: "Design",
        designation: str | None = None,
        *,
        name: str | None = None,
        location: Location | EllipsisType | None = ...,
        external: bool = False,
        drawn_with: UnitHandle | None = None,
    ) -> Device:
        """Add the part-less harness `designation` (printed `-tag`); `location=None` gives it no location.

        Does not take a prefixed tag or a part. `external=True` flags it as supplied by others.
        """
        if designation is not None:
            bare(designation, "harness")
        elif name is None:
            msg = "give a tag, or name= for a harness with no tag"
            raise AuthorError(msg)
        unit = drawn_with_unit(self._engine, drawn_with, external=external, who=("d.harness", name or designation or ""))
        key = self._claim(name or designation or "", per_group=True)
        item = self._engine.harness(
            name=key,
            designation=designation,
            at=self._place_node(location),
            group=self._group,
            external=external,
            drawn_with=unit,
        )
        return Device(name or designation or "", item, self._engine, designation)

    def rack(
        self: "Design",
        designation: str,
        *,
        name: str | None = None,
        location: Location | EllipsisType | None = ...,
        external: bool = False,
        drawn_with: UnitHandle | None = None,
    ) -> Device:
        """Add the part-less PLC rack `designation` (printed `-tag`); `location=None` gives it no location.

        Put modules under it with `parent=`.
        Does not make a harness, so the modules print flat.
        """
        bare(designation, "rack")
        unit = drawn_with_unit(self._engine, drawn_with, external=external, who=("d.rack", name or designation))
        key = self._claim(name or designation, per_group=True)
        item = self._engine.item(
            None,
            name=key,
            designation=designation,
            at=self._place_node(location),
            group=self._group,
            external=external,
            drawn_with=unit,
        )
        return Device(name or designation, item, self._engine, designation)
