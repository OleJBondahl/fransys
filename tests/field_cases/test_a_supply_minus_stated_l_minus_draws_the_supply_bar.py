"""Field case: an 864 V string's minus drew the nameless ground triangle of the 24 V 0V beside it.
The bug: every DC rail at 0 V was ground, and no ground symbol printed a name. Fixed by DC-MINUS-NOT-GROUND (R6607)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import printed_by
from _model_build_cover import CABINET_PAGES, subject_name
from fransys.colours import BU

from fransys_model.derive import port_power_text
from fransys_model.derive.power import port_power_kind
from fransys_model.vocab import PowerKind
from fransys_model.vocab.tables import functions, items, terminals


class _Io(NamedTuple):
    psu: fr.Device


def _read(model, tag: str, name: str) -> tuple[PowerKind, str | None]:
    (item,) = (i for i in items(model).values() if i.tag is not None and i.tag.text == tag)
    port = next(p.id for p in terminals(model).values() if functions(model)[p.function].item == item.id and p.name == name)
    return port_power_kind(model, port), port_power_text(model, port)


def _string(d: fr.Design, **supply: Any) -> dict[str, Any]:
    g1, q1, q2 = d.device("G1", "DEMO-STRING-864V"), d.device("Q1", "DEMO-CONTACTOR-DC"), d.device("Q2", "DEMO-CONTACTOR-DC")
    pins: dict[str, Any] = {"plus": getattr(g1.string, "+"), "minus": getattr(g1.string, "-"), "voltage": 864}
    d.dc_supply("HV", **pins, **supply)
    fr.series(getattr(g1.string, "-"), q1.pole[1], wire=(BU, 16))
    fr.series(q1.pole[1], q2.pole[1], wire=(BU, 16))
    return pins


def _control(d: fr.Design) -> fr.Device:
    psu, p1, p2 = d.device("T1", "DEMO-PSU-24"), d.device("P1", "DEMO-LAMP-24"), d.device("P2", "DEMO-LAMP-24")
    d.dc_supply("24V", psu)
    fr.series(getattr(psu.output, "-"), p1.lamp[2], wire=(BU, 0.5))
    fr.series(p1.lamp[2], p2.lamp[2], wire=(BU, 0.5))
    return psu


@pytest.mark.parametrize(("rail", "hv", "ground"), [(fr.L_MINUS, (PowerKind.SUPPLY, "HV-"), None), (None, (PowerKind.GROUND, "HV-"), "0V")])
def test_a_stated_l_minus_stands_the_supply_bar_and_the_unit_reads_the_parent_model(tmp_path, rail, hv, ground) -> None:
    @fr.unit("demo-lamp-box", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def box(u: fr.Design) -> _Io:
        return _Io(_control(u))

    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    d.add(box, "U1")
    _string(d, names=("HV+", "HV-"), rail=rail)
    (tmp_path / "c.md").write_text("# c\n", encoding="utf-8")
    documents = (fr.document(subject_name(of), of, pages=CABINET_PAGES, cover=tmp_path / "c.md") for of in ("demo-lamp-box", cabinet))
    model = fr.build(d, *documents).model
    assert [_read(model, tag, "1") for tag in ("Q1", "Q2")] == [hv] * 2
    assert _read(model, "P1", "2") == (PowerKind.GROUND, ground)
    assert ((ground,) if ground else ()) in printed_by(model, "ground")


def test_rail_names_the_minus_l_minus_and_dc_supply_says_how_to_name_two_and_refuses_the_rest() -> None:
    d = fr.design("demo_parts")
    pins = _string(d, rail=fr.L_MINUS)
    with pytest.raises(fr.AuthorError, match=r"rail= takes fr\.L_MINUS"):
        d.dc_supply("B", **pins, rail=fr.M)
    with pytest.raises(fr.AuthorError, match="with mid= the minus is already L-"):
        d.dc_supply("B", **pins, rail=fr.L_MINUS, mid=pins["plus"])
    assert _read(fr.build(d).model, "Q1", "1")[1] == "L-"
    d = fr.design("demo_parts")
    _string(d)
    with pytest.raises(fr.AuthorError, match=r"names=.*rail=fr\.L_MINUS"):
        _control(d)
