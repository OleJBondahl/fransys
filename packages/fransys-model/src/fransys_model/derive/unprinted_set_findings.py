"""The WARNING for a laid-out drawing set that no document prints (R316).

No document, no layout (owner 2026-09-26): a set no document covers is named, never silent.
"""

from fransys_model.layout import DrawingSet, Page, layout_of
from fransys_model.vocab.codes import finding
from fransys_model.vocab.tables import documents
lazy from fransys_model.kernel import Finding, Model

from .designation import printed_designation
from .document_fed import feeders, printed_feeders
from .document_sets import printed_by_release, printing_document, set_unit, subjects_claimed_twice
from .document_subject import subject_label, unit_label
from .function_scopes import function_scopes
from .instance_tag import unit_system_designation
from .lookups import item_location
from .order import in_designation_order
from .placement_reads import item_functions
from .printed_sets import printed_drawing_sets

__all__ = ["check_unprinted_sets"]

UNPRINTED_SET = "UNPRINTED_SET"
FED_DEVICE_NOT_PRINTED = "FED_DEVICE_NOT_PRINTED"
DOCUMENT_SUBJECT_TWICE = "DOCUMENT_SUBJECT_TWICE"


def _items_of(model: Model, drawing_set: DrawingSet) -> str:
    """The designations of the items drawn in `drawing_set` by their own key, in designation order."""
    key = (set_unit(drawing_set), drawing_set.location)
    held = [item for item, fns in item_functions(model).items() if function_scopes(model, next(iter(fns)))[0] == key]
    names = [printed_designation(model, item) for item in in_designation_order(model, held)]
    return ", ".join(names)


def _subject(model: Model, drawing_set: DrawingSet) -> str:
    """The unit's name or the location's label a document for the set would name."""
    if (unit := set_unit(drawing_set)) is not None:
        return unit_label(model, unit)
    return "its location"


def _printed_by_release(model: Model, drawing_set: DrawingSet) -> bool:
    """Whether the set is a unit's whose own release prints it."""
    unit = set_unit(drawing_set)
    return unit is not None and printed_by_release(model, unit)


def _fed_unprinted(model: Model) -> tuple[Finding, ...]:
    """One ERROR per device that two documented units feed and no document of its own place prints (R4076, model-0496)."""
    found: list[Finding] = []
    for item in feeders(model):
        printed = printed_feeders(model, item)
        if len(printed) > 1 and printing_document(model, None, item_location(model, item)) is None:
            names = ", ".join(unit_system_designation(model, u) or unit_label(model, u) for u in printed)
            text = f"device {printed_designation(model, item)} is fed by the strips of {names}; feed it from one unit only"
            found.append(finding(FED_DEVICE_NOT_PRINTED, (item,), text))
    return tuple(found)


def _claimed_twice(model: Model) -> tuple[Finding, ...]:
    """One finding per subject two documents claim, naming their cover stems: the first prints its sets (R331, R6262)."""
    found: list[Finding] = []
    for claimed in subjects_claimed_twice(model):
        stems = [documents(model)[one].key[1] for one in claimed]
        text = (
            f"documents {', '.join(stems)} have one subject, {subject_label(model, claimed[0]) or 'the design root'}; only {stems[0]} "
            "prints its drawing sets. Give each its own location or unit, or keep one document per location or unit"
        )
        found.append(finding(DOCUMENT_SUBJECT_TWICE, claimed, text))
    return tuple(found)


def check_unprinted_sets(model: Model) -> tuple[Finding, ...]:
    """One ERROR per unprinted drawing set, naming its items; then each device two documented units feed and each subject two documents claim."""
    drawn = {page.drawing_set for page in layout_of(model, Page).values()}
    printed = {s.id for s in printed_drawing_sets(model)}
    sets = tuple(
        finding(
            UNPRINTED_SET,
            (),
            f"drawing set {s.number} has pages that no document prints; its items: "
            f"{_items_of(model, s)}. Add a document for {_subject(model, s)}, or nest it.",
        )
        for s in layout_of(model, DrawingSet).values()
        if s.id in drawn and s.id not in printed and not _printed_by_release(model, s)
    )
    return (*sets, *_fed_unprinted(model), *_claimed_twice(model))
