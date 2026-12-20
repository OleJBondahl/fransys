"""Which wire is marked, and with what text (WM4, WM8)."""

from typing import Literal
lazy from decimal import Decimal

from fransys_model.derive.facts.house_settings import wire_size
from fransys_model.derive.facts.roles import conductor_role
from fransys_model.derive.memo import Memo
from fransys_model.derive.texts.core_text import marking_text
from fransys_model.kernel import SchemaError
from fransys_model.vocab.facets.wire import WireFacet
from fransys_model.vocab.facets.wire_row_hint import WiringTable
from fransys_model.vocab.tables import facets_of, table_of
from fransys_model.vocab.wiring_rows import WiringRow
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.connectivity import Conductor


@Memo
def _facets(model: Model) -> frozendict[Id[Conductor], WireFacet]:
    return frozendict({facet.subject: facet for facet in facets_of(model, WireFacet).values()})


@Memo
def _default_wire(model: Model) -> tuple[str, Decimal]:
    """The colour and size of the design table's `OTHER` row (R5676)."""
    tables = table_of(model, WiringTable).values()
    if not tables:
        msg = "this model carries no wiring_table record, so no wire is the default: build it through `fr.design`"
        raise SchemaError(msg, kind="wiring_table")
    other = next(iter(tables)).rows[WiringRow.OTHER.value]
    return other.colour, wire_size(model, other.cross_section_mm2)


def wire_marking(model: Model, conductor: Id[Conductor], mode: Literal["all", "differing"]) -> str | None:
    """The marking text of wire `conductor`, or `None` when `mode` "differing" leaves it unmarked.

    A wire is unmarked when its colour and size are the design table's `OTHER` row, whatever its series `wire=`.
    A conductor its role says is no wire is `None`: a cable core's marking is the WM-CORE-MARK row's.
    """
    if not conductor_role(model, conductor).wire:
        return None
    facet = _facets(model)[conductor]
    if mode == "differing" and (facet.colour, facet.cross_section_mm2) == _default_wire(model):
        return None
    return marking_text(facet.colour, facet.cross_section_mm2)
