"""`d.rack` holds PLC modules flat; a harness holding one is refused for now (model-0178, author-0031)."""

import fransys as fr
import pytest
from _factory import built

from fransys_model.derive import item_designation
from fransys_model.vocab.tables import items

_DI = "DEMO-PLC-DI-2"
_CODE = "HARNESS_HOLDS_PLC_MODULE"


def _names(result: fr.BuildResult) -> dict[str, str]:
    return {i.tag: item_designation(result.model, i.id) for i in items(result.model).values() if i.tag}


def test_a_rack_container_keeps_its_modules_flat() -> None:
    """Can-fail: a rack that writes the harness mark prints the module `U1-KE1` and fails."""
    d = fr.design("demo_parts")
    c1 = d.location("C1", "Cabinet")
    with d.group("PLC", "PLC"):
        container = d.rack("U1", location=c1)
        d.device("KE1", _DI, name="di", parent=container, location=c1)
    result = built(d)
    assert [f.code for f in result.findings if f.code == _CODE] == []
    assert _names(result)["KE1"] == "KE1"
    assert _names(result)["U1"] == "U1"


def _cable_names(*tags: str) -> dict[str, str]:
    """Each of the cables `tags` under the rack `W1`, by authored tag, as it prints."""
    d = fr.design("demo_parts")
    c1 = d.location("C1", "Cabinet")
    with d.group("FLD", "Field"):
        rack = d.rack("W1", location=c1)
        near, far = (d.device(tag, "DEMO-MOTOR-4KW", location=c1) for tag in ("M1", "M2"))
        for tag, pin in zip(tags, ("U", "V"), strict=False):
            d.cable(tag, "DEMO-CBL-4G1.5", length_m=2, parent=rack, location=c1).core(1, near[pin], far[pin])
    names = _names(built(d))
    return {tag: names[tag] for tag in tags}


@pytest.mark.rule("G11-NAMES")
@pytest.mark.parametrize("_rule", [pytest.param(None, marks=pytest.mark.rule("LONE-CABLE-NAME"), id="LONE-CABLE-NAME")])
def test_a_lone_cable_prints_under_its_parents_designation(_rule: None) -> None:
    """Can-fail: a `lone_cable` that finds none prints the cable `W2`."""
    assert _cable_names("W2") == {"W2": "W1"}
    two = _cable_names("W2", "W3")
    assert "W1" not in two.values()
    assert two["W2"] != two["W3"]
