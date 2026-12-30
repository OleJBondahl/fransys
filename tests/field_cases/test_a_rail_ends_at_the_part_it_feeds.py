"""Field case (R7371): a conductive breaker, overload or resistor stood the rail at its pins and load; it ends at the part, PE excepted."""

lazy from pathlib import Path

import demo_parts
import fransys as fr
import fransys_parts
import pytest
from _model_build_cover import cabinet_document
from fransys.colours import BU
from fransys_el import lay_out_core

from fransys_model.derive import is_pe_pin, port_designation
from fransys_model.derive.facts.components import components
from fransys_model.derive.stands import drawn_stands
from fransys_model.kernel import merge
from fransys_model.vocab.tables import terminals


# lamps -H: R7426, the potential was read on a net's first port, so the piece holding the lowest id got it
@pytest.mark.parametrize(
    ("tags", "by"),
    [(tags, by) for tags in (("P1",), ("P1", "P2"), ("H1", "H2")) for by in ("rail", "potential")],
)
@pytest.mark.parametrize("fed_part", [("DEMO-BREAKER", "element"), ("DEMO-OVERLOAD-3P", "main"), ("DEMO-RES-10K", "resistor")])
def test_a_rail_ends_at_the_fed_part(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fed_part: tuple[str, str], tags: tuple[str, ...], by: str
) -> None:
    (tmp_path / "parts").mkdir()
    (tmp_path / "library.toml").write_text('schema = 2\nname = "t"\nversion = "0.0.0"\ndescription = "d"\n')
    mcb = Path(demo_parts.__file__).parent / "parts" / "mcb-3p.toml"
    (tmp_path / "parts" / "breaker.toml").write_text(
        mcb.read_text().replace("-MCB-3P", "-BREAKER").replace("protective", "conductive").split("[function.block]")[0]
    )
    d = fr.Design(merge(fransys_parts.load("demo_parts"), fransys_parts.load_path(tmp_path)), location="CAB")
    cab = d.location("CAB", "Cabinet")
    psu = d.device("G1", "DEMO-PSU-24")
    live = d.terminal_strip("X1", "DEMO-TB-2.5").run("L", 1, rail=fr.L_PLUS if by == "rail" else None)
    part = getattr(d.device("F1", fed_part[0]), fed_part[1])
    lamps = [d.device(tag, "DEMO-LAMP-24") for tag in tags]
    d.dc_supply("24VDC", psu)
    fr.series(getattr(psu.output, "+"), live[1], wire=(BU, 0.75))
    fr.series(live[1], part[1], wire=(BU, 0.75))
    for lamp in lamps:
        fr.series(part[2], lamp.lamp[1], wire=(BU, 0.75))
        fr.series(getattr(psu.output, "-") if lamp is lamps[0] else lamps[0].lamp[2], lamp.lamp[2], wire=(BU, 0.75))
    caught = []
    original = lay_out_core.drawn_netlist
    monkeypatch.setattr(lay_out_core, "drawn_netlist", lambda *a: caught.append(original(*a)) or caught[-1])
    model = fr.build(d, cabinet_document(cab)).model
    fed = {"-F1:2", *(f"-{tag}:1" for tag in tags)}
    assert not fed & (stood := {port_designation(model, p) for p in drawn_stands(model)})
    assert {"-G1:+", "-F1:1"} <= stood  # the supply symbols at the supply and at the breaker
    pieces = [(sheet, piece) for sheet in caught[-1].pages.values() for piece in components(sheet.ports.values(), map(tuple, sheet.graph.edges))]
    assert any(fed <= {port_designation(model, caught[-1].ids[port]) for port, xy in sheet.ports.items() if xy in piece} for sheet, piece in pieces)


def test_protective_earth_stays_earth_past_a_conductive_link() -> None:
    d = fr.design("demo_parts", location="CAB")
    earth = d.terminal_strip("X3", "DEMO-TB-PE-2.5", 1)
    part = d.device("R1", "DEMO-RES-10K").resistor
    lamp = d.device("P1", "DEMO-LAMP-24")
    fr.earth(earth[1])
    fr.series(earth[1], part[1], wire=(BU, 0.75))
    fr.series(part[2], lamp.lamp[1], wire=(BU, 0.75))
    model = fr.build(d).model
    assert [is_pe_pin(model, p) for p in terminals(model) if port_designation(model, p) in {"-R1:2", "-P1:1"}] == [True, True]
