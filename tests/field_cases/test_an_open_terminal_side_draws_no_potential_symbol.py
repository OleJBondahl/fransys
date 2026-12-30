"""Field case (R3788, R4835): a pin no drawn conductor reaches drew a power symbol, as the open side of a wired terminal or a PSU open minus pin.
Fixed by OPEN-PINS (model-0500): a symbol stands only where a drawn conductor ends or `fr.earth` lists the pin."""

from collections import Counter

import fransys as fr
from _model_build_cover import cabinet_document
from fransys.colours import BU, RD

from fransys_model.derive import PowerKind, port_designation, stands
from fransys_model.derive.stands import drawn_stands
from fransys_model.layout import PowerSymbol, layout_of

BUTTONS = 16


def _kinds(model: object) -> Counter[str]:
    return Counter(p.symbol for p in layout_of(model, PowerSymbol).values())  # ty: ignore[invalid-argument-type] a Model


def test_a_plc_card_fed_from_a_rail_strip_draws_no_ground_on_the_open_return_pin() -> None:
    """The PSU's minus pin has no conductor: 17 supply symbols (16 feeds, the PSU's plus) and no ground (was: supply 17, ground 1)."""
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    psu = d.device("G1", "DEMO-PSU-24")
    live = d.terminal_strip("X1", "DEMO-TB-2.5", BUTTONS + 1).run("P", BUTTONS + 1, bridged=True, rail=fr.L_PLUS)
    fr.series(getattr(psu.output, "+"), live, wire=(BU, 0.75))
    d.dc_supply("24VDC", psu)
    card = d.device("A1", "DEMO-PLC-DI-16")
    for n in range(1, BUTTONS + 1):
        button = d.device(f"S{n}", "DEMO-PB-NC")
        button.sw.plc(fr.DI, f"Button {n}")
        fr.series(live, button.sw, getattr(card, f"di_{n}"), wire=(BU, 0.75))
    model = fr.build(d, cabinet_document(cabinet)).model
    assert _kinds(model) == {"power-supply": BUTTONS + 1}
    assert {port_designation(model, p) for p in stands(model) - drawn_stands(model).keys()} == {"-G1:-"}, (
        "the open pin stays a stand: ratings read it"
    )


def test_only_the_wired_side_of_a_terminal_wired_to_a_supply_pin_stands_a_potential_symbol() -> None:
    """The open side has no conductor, so it stands no symbol; the wired side keeps its one (R3788)."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    xi = d.terminal_strip("XI", "DEMO-TB-2.5", 1)
    with d.group("SUP", "Supply"):
        psu = d.device("T1", "DEMO-PSU-24")
        dc = d.dc_supply("24VDC", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24, names=("24V", "GND"))
        fr.series(dc.plus, xi[1].inner, wire=(RD, 0.75))
    model = fr.build(d, cabinet_document(cab)).model
    placed = [port_designation(model, s.port) for s in layout_of(model, PowerSymbol).values()]
    assert len([p for p in placed if p.startswith("-XI")]) == 1


def test_a_device_pin_no_conductor_ends_at_stands_no_symbol_but_a_d_earth_pin_keeps_its_earth() -> None:
    """The open supply pin loses its ground symbol; the `fr.earth` pin keeps its one PE symbol (R3817, R3818)."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("SUP", "Supply"):
        psu = d.device("T1", "DEMO-PSU-24")
        dc = d.dc_supply("24VDC", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24, names=("24V", "GND"))
        k = d.device("K1", "DEMO-RLY-2CO-24")
        fr.series(dc.plus, k.coil.A1, wire=(RD, 0.75))
        fr.earth(k.coil.A2)
    model = fr.build(d, cabinet_document(cab)).model
    assert {port_designation(model, p) for p in stands(model)} == {"-K1:A2", "-T1:-"}
    assert {port_designation(model, p): k for p, k in drawn_stands(model).items()} == {"-K1:A2": PowerKind.PE}
