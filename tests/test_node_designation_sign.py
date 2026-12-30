"""`location_node_designation` signs from the node: `+CAB` for a location, `=G` for a group."""

import fransys as fr

from fransys_model.derive import location_node_designation
from fransys_model.vocab import Aspect
from fransys_model.vocab.tables import aspect_nodes


def test_the_sign_comes_from_the_nodes_own_aspect() -> None:
    d = fr.design("demo_parts", location="CAB")
    d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        d.device("K1", "DEMO-RLY-2CO-24")
    model = fr.build(d).model
    text = {node.aspect: location_node_designation(model, node.id) for node in aspect_nodes(model).values() if node.label.text in {"CAB", "G"}}
    assert text == {Aspect.LOCATION: "+CAB", Aspect.FUNCTION: "=G"}


def test_the_layout_names_an_unnamed_group_by_that_designation() -> None:
    """V6a: `UNIT_GROUP_SPLIT` prints `GroupInfo.designation` for a group with no description."""
    d = fr.design("demo_parts", location="CAB")
    d.location("CAB", "Cabinet")
    with d.group("G", ""):
        d.device("K1", "DEMO-RLY-2CO-24")
    model = fr.build(d).model
    (group,) = (node for node in aspect_nodes(model).values() if node.aspect is Aspect.FUNCTION)
    assert (group.label.text, location_node_designation(model, group.id)) == ("G", "=G")
