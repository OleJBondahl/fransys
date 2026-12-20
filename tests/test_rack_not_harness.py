"""`d.rack` holds PLC modules flat; a harness holding one is refused for now (model-0178, author-0031)."""

import fransys as fr
from _factory import built

from fransys_model.derive import item_designation
from fransys_model.vocab.tables import items

_DI = "DEMO-PLC-DI-2"
_CODE = "HARNESS_HOLDS_PLC_MODULE"


def _names(result: fr.BuildResult) -> dict[str, str]:
    return {i.tag.text: item_designation(result.model, i.id) for i in items(result.model).values() if i.tag}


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
