"""The group a symbol is drawn in, and the label of a group node (design 2.1, hints C2)."""

from collections import Counter
from typing import TYPE_CHECKING

from fransys_model.derive import function_group, node_label, own_nodes, unit_chain, unit_label
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached, render_id

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import AspectNode, Function

__all__ = ["group_nodes", "group_of", "label_of"]


@digest_cached(DIGEST_CACHE_SIZE)
def _ambiguous(model: Model) -> frozenset[str]:
    """The labels that two or more aspect nodes carry (a unit's group and the design's)."""
    count = Counter(node_label(model, n) for n in group_nodes(model))
    return frozenset(label for label, n in count.items() if n > 1)


def label_of(model: Model, node: Id[AspectNode]) -> str:
    """The core text of group node `node`, the name hints and `Sym.group` use.

    The label, unless another aspect node has it too; then the label and the node's id text.
    """
    label = node_label(model, node)
    return f"{label} {render_id(node)}" if label in _ambiguous(model) else label


def shared_names(model: Model) -> dict[str, str]:
    """What a message prints for each `label_of` text that carries an id: the label and its innermost unit (R7243)."""
    names = {}
    for node in group_nodes(model):
        label, text = node_label(model, node), label_of(model, node)
        if text != label:
            held = [u for u in model.tables.get("unit", {}) if node in own_nodes(model, u)]
            inner = next((u for u in held if set(held) <= set(unit_chain(model, u))), None)
            names[text] = label if inner is None else f"{label} in {unit_label(model, inner)}"
    return names


def group_nodes(model: Model) -> list[Id[AspectNode]]:
    """Every aspect node of the model: the nodes a page group can be."""
    return list(model.tables.get("aspect_node", {}))


def group_of(model: Model, function: Id[Function]) -> str | None:
    """The label of the group `function` is drawn in: its wired block, else its item's placement."""
    node = function_group(model, function)
    return None if node is None else label_of(model, node)
