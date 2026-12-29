"""Facet: a wire whose row the author could not state (model-0260)."""

from decimal import Decimal

from fransys_model.kernel import AuthoringKey, Id, Value, record, value
from fransys_model.vocab.connectivity import Conductor


@value
class RowSpec:
    """A wiring row's colour and, when the table states one, its cross-section in mm2."""

    colour: str
    cross_section_mm2: Decimal | None


@record(kind="facet.wire_row_hint", subject="subject", unique=True)
class WireRowHint:
    """A `wire`-kind `Conductor` with no `WireFacet` yet: the table its row is read from.

    Example: a series from a PLC terminal to a channel reaches no rail when written, so it hints
    `rows` (the wiring table in force, keyed by `WiringRow` value) and no facet; the
    `resolve_wire_rows` pass picks the row from the nets and writes the `WireFacet`, or reports
    `WIRE_ROW_UNRESOLVED`. `cross_section_mm2` is a size the call gave for every wire (it wins over a
    row's size); `label` goes to the facet. `power` marks a power path: the pass reads its rail with
    every contact closed, and a size is then the engineer's (none by default). The pass removes no record: it adds the facet.
    """

    id: Id[WireRowHint]
    key: AuthoringKey
    subject: Id[Conductor]
    rows: frozendict[str, RowSpec]
    cross_section_mm2: Decimal | None = None
    label: str | None = None
    power: bool = False
    ext: frozendict[str, Value] = frozendict()


@record(kind="wiring_table", singleton=True)
class WiringTable:
    """The design's wiring table as authored: each `WiringRow` value to its `RowSpec`; one per model (R5676).

    The root design writes it, so a unit's table never moves it; `derive.wire_marking` reads its `OTHER` row.
    """

    id: Id[WiringTable]
    key: AuthoringKey
    rows: frozendict[str, RowSpec]
    ext: frozendict[str, Value] = frozendict()


def wire_row_hint_key(conductor: AuthoringKey) -> AuthoringKey:
    """The key of the `WireRowHint` of the conductor keyed `conductor`."""
    return (*conductor, "row_hint")
