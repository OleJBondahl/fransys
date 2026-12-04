"""Validator: aspect trees and placements (design/vocabulary.md 6)."""

from typing import TYPE_CHECKING, Any, Final

from fransys_model.checks._finding import ordered
from fransys_model.derive.facts.children import aspect_parent, aspect_word
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import aspect_nodes, placements
lazy from fransys_model.kernel import Finding

if TYPE_CHECKING:
    from collections.abc import Iterable

    from fransys_model.kernel import Id, Model

ASPECT_CROSS_PARENT: Final[str] = "ASPECT_CROSS_PARENT"
PLACEMENT_DUPLICATE: Final[str] = "PLACEMENT_DUPLICATE"


def _finding(code: str, subjects: Iterable[Id[Any]], message: str) -> Finding:
    return finding(code, tuple(subjects), message)


def _aspect_findings(model: Model) -> list[Finding]:
    nodes = aspect_nodes(model)
    found: list[Finding] = []
    for node in nodes.values():
        parent_id = aspect_parent(model, node.id)
        parent = None if parent_id is None else nodes[parent_id]
        if parent is not None and parent.aspect is not node.aspect:
            message = f"{aspect_word(node.aspect)} node {node.label} is parented under {aspect_word(parent.aspect)} node {parent.label}"
            found.append(_finding(ASPECT_CROSS_PARENT, (node.id, parent.id), message))
    return found


def _placement_findings(model: Model) -> list[Finding]:
    nodes = aspect_nodes(model)
    by_item_aspect: dict[tuple[Id[Any], str], list[Id[Any]]] = {}
    for placement in placements(model).values():
        aspect = aspect_word(nodes[placement.node].aspect)
        by_item_aspect.setdefault((placement.item, aspect), []).append(placement.id)
    return [
        _finding(
            PLACEMENT_DUPLICATE,
            (item, *placed),
            f"item {ref(item)} is placed {len(placed)} times in the {aspect} aspect",
        )
        for (item, aspect), placed in by_item_aspect.items()
        if len(placed) > 1
    ]


def check_structure(model: Model) -> tuple[Finding, ...]:
    """Check aspect trees are single-aspect and placements unique; parent cycles are refused at freeze.

    Both codes are `ERROR`, one finding per node or item, sorted by `(code, subjects, message)`.
    """
    return ordered([*_aspect_findings(model), *_placement_findings(model)])
