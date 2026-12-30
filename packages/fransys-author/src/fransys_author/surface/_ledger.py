"""The ledger of one design's scope: what its series calls have taken so far (R4637, AD2)."""

from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property
from typing import TYPE_CHECKING, Any

from fransys_author.surface._pairing import PartFacts

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fransys_author.design import Design as EngineDesign
    from fransys_author.surface._potential import PortId
    from fransys_author.surface._rows import Spec
    from fransys_model.kernel import Draft, Id
    from fransys_model.vocab import Function, Terminal, WiringRow


@dataclass(eq=False)
class Ledger:
    """The state an `fr` verb reads and writes for its home: the engine scope, the wiring table and what series took.

    One per surface `Design`, held on its engine scope; it never refers back to the surface `Design`.
    `container` is the ledger of the design that added this one as a unit.
    """

    library: Draft
    _engine: EngineDesign
    _wiring: Mapping[WiringRow, Spec]
    container: Ledger | None = None
    interface: frozenset[Id[Function]] = frozenset()  # the functions the unit returned, set once its build ends (R4679)
    _wired_commons: set[PortId] = field(default_factory=set)  # changeover commons a series wired (S7)
    _taken_channels: set[Id[Function]] = field(default_factory=set)  # PLC channels a series took (C6.5)
    _counted: tuple[Counter[Id[Terminal]], Counter[Id[Terminal]], Any] = field(default_factory=lambda: (Counter(), Counter(), {}))  # R7482

    @cached_property
    def _pairing_facts(self) -> PartFacts:
        """The part facts of this design, indexed once (poles, sides, conductor marks)."""
        return PartFacts(self.library, self._engine._design._draft)
