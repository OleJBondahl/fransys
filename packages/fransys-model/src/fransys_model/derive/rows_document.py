"""The row shape of `derive.document_scope`: what one document selects from its model (model-0268).

It sits beside `rows.py` (model-0199); the selections are ids and `HarnessCable` rows.
"""

from typing import Any

from fransys_model.kernel import Id, value
from fransys_model.layout import DrawingSet
from fransys_model.vocab.aspects import AspectNode
from fransys_model.vocab.connectivity import Conductor
from fransys_model.vocab.core import Function, Item, Unit

from .bom import TOP_LEVEL, TopLevelScope
from .rows import HarnessCable

__all__ = ["DocumentScope"]


@value
class DocumentScope:
    """The selections one `Document` makes, each read once from its subject.

    `unit` is `document_unit` (`SYSTEM` has none); `bom_without` is the harness items a location
    document does not draw; `here` and `wires` are a location's, else empty.
    """

    unit: Id[Unit] | None
    cables: tuple[HarnessCable, ...]
    harnesses: tuple[Id[Item], ...]
    bom_location: Id[AspectNode] | None
    bom_without: tuple[Id[Any], ...]
    top_level: bool
    strips: tuple[Id[Item], ...]
    connector_items: tuple[Id[Item], ...]
    drawing_sets: tuple[Id[DrawingSet], ...] = ()
    held: tuple[Id[Item], ...] = ()
    here: tuple[Id[Function], ...] = ()
    wires: tuple[Id[Conductor], ...] = ()
    listed_cables: tuple[Id[Item], ...] = ()

    @property
    def bom_scope(self) -> Id[Item] | Id[AspectNode] | Id[Unit] | TopLevelScope | None:
        """The scope `bom_lines` takes: the unit, else `TOP_LEVEL` (`top_level`), else `bom_location`."""
        if (unit := self.unit) is not None:
            return unit
        if self.top_level:
            return TOP_LEVEL
        return self.bom_location
