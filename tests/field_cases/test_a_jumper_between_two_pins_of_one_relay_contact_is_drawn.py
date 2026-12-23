"""A jumper from the common to the make pin of one relay contact is a real wire: the net's only ends are on one device.
The guard for R6760, which removed the wire that joined one element's own two ports."""

import fransys as fr
from _model_build_cover import unit_document
from fransys.colours import BU


def test_a_jumper_between_two_pins_of_one_relay_contact_is_drawn():
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("B", "Relays"):
        k = d.device("K1", "DEMO-RLY-2CO-24")
        fr.series(k.co_1[11], k.co_1[14], wire=(BU, 0.5))
    built = fr.build(d, unit_document(cab))
    assert not [f for f in built.findings if f.code == "CONNECTION_NOT_DRAWN"]
    [wire] = [w for page in built.drawings.values() for w in page.wires if " co_1 " in w.net]
    assert wire.points[0] != wire.points[-1]
