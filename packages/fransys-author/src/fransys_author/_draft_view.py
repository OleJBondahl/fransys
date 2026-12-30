"""The draft's records as a read-only view the model's facts accept (EL-7, spec M4)."""

import dataclasses
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from fransys_model.kernel import Draft, Id, Record


@dataclasses.dataclass(frozen=True, slots=True)
class DraftView:
    """A snapshot of a `Draft` with the `tables` a fact reads; never a `Model`, hashed nowhere."""

    tables: frozendict[str, frozendict[Id[Any], Record]]


def draft_view(draft: Draft) -> DraftView:
    """The view of `draft` as it stands now; a later `add` is not in it."""
    return DraftView(draft.tables())


def records_view(draft: Draft, *asked: Id[Any]) -> DraftView:
    """A view of the `asked` records alone, each by `Draft.record_of`, for a fact that reads no other."""
    found = [cast("Record", draft.record_of(one)) for one in asked]
    return DraftView(frozendict({kind: frozendict({r.id: r for r in found if r.id.kind == kind}) for kind in {r.id.kind for r in found}}))
