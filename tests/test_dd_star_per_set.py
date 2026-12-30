"""A net wired back to its own function: every conductor is drawn."""

import fransys as fr
from _model_build_cover import unit_document
from fransys.colours import BU


def test_a_contact_chain_wired_to_itself_draws_every_conductor() -> None:
    """KI-974: a changeover's pins wired 11-12 and 12-14 are self-wired ends, 14 also runs to a coil: no conductor is dropped."""
    # UNDO: core/topology_fans.py own_wired: join only the mates that are not own-only: FAILED on OVERLAP, not CND
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("PLC", "Controller"):
        k1, k2 = (d.device(tag, "DEMO-RLY-2CO-24") for tag in ("K1", "K2"))
        co, coil = k1.co_1, k1.coil
        for a, b in ((co[11], co[12]), (co[12], co[14]), (co[14], k2.coil.A1), (coil.A1, coil.A2), (k2.coil.A2, coil.A2)):
            fr.series(a, b, wire=(BU, 0.5))
    codes = [f.code for f in fr.build(d, unit_document(cab)).findings]
    assert {"CONNECTION_NOT_DRAWN", "INK_WITHOUT_CONDUCTOR", "OVERLAP", "WIRE_OVER_REFERENCE"}.isdisjoint(codes)
