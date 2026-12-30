"""The MODEL stage contract (TIER T2, TSR-T2-MODEL): the frozen, numbered, wire-resolved model of a draft, no layout.

Each scenario is a draft with no document, so `fr.build` stops at the model; each test reads one fact off that model through `derive`.
"""

from typing import Any

import fransys as fr
import pytest
from fransys.colours import BK, BN, GNYE

from fransys_model import derive as model_derive
from fransys_model.derive import ItemKind, item_kind
from fransys_model.derive.facts.item_predicates import terminal_items
from fransys_model.derive.kinds import item_role
from fransys_model.vocab.tables import items, parts, terminals

TIER = "T2"
__all__ = ["TIER"]  # the tier plan reads TIER; `__all__` shows the dead-code check it is read
_PE_PART = "DEMO-TB-PE-2.5"


def _gnye(model) -> list[tuple[str, str, str]]:
    """The ends and the word of the GNYE core of the model's one cable, wired or open."""
    (cable,) = model_derive.cable_items(model)
    wired = [(r.end_a_designation, r.end_b_designation, "") for r in model_derive.cable_rows(model, cable) if r.colour == GNYE]
    opened = [(r.at_designation, "", "spare" if r.spare else "") for r in model_derive.open_core_rows(model, cable) if r.colour == GNYE]
    return wired + opened


def _strip_pe_terminal(model) -> str:
    (pe,) = {
        model_derive.port_designation(model, port.id)
        for port in terminals(model).values()
        if (item := items(model)[model_derive.item_of_port(model, port.id)]).part and parts(model)[item.part].mpn == _PE_PART
    }
    return pe


def _motor_path(strip: str | None):
    """The motor starter's power path through W1; `strip` is `"pe"`, `"plain"` or `None` (no strip)."""
    d = fr.design("demo_parts")
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    q0, q1 = d.device("Q2", "DEMO-MCB-3P"), d.device("Q1", "DEMO-CTR-3P-24")
    f1 = d.device("F1", "DEMO-OVERLOAD-3P")
    path: list[object] = [ac, q0.element, q1.main, f1.main]
    if strip is not None:
        pe: dict[str, Any] = {"pe": _PE_PART} if strip == "pe" else {}
        path.append(d.terminal_strip("X1", "DEMO-TB-2.5", **pe))
    fr.series(*path, d.cable("W1", "DEMO-CBL-4G1.5"), d.device("M1", "DEMO-MOTOR-4KW"), wire=(BK, 2.5))
    return d


def test_a_gnye_core_to_a_device_without_a_pe_port_lands_on_the_strips_pe_terminal_and_stays_open_at_the_device() -> None:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", pe=_PE_PART)
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    fr.series(dc.plus, x1, d.cable("W1", "DEMO-CBL-4G1.5"), d.device("H1", "DEMO-LAMP-24").lamp, dc.minus, wire=(BK, 0.75))
    model = fr.build(d).model
    assert _gnye(model) == [(_strip_pe_terminal(model), "", "")]


def test_a_motor_power_path_runs_the_pe_core_from_the_strips_pe_terminal_to_the_motors_pe_pin() -> None:
    assert _gnye(fr.build(_motor_path("pe")).model) == [("-M1:PE", "-X1:4", "")]


@pytest.mark.parametrize("strip", ["plain", None])
def test_a_path_without_a_pe_part_earths_the_pe_cores_near_end_and_lists_it_as_no_spare(strip: str | None) -> None:
    result = fr.build(_motor_path(strip))
    assert _gnye(result.model) == [("-M1:PE", "", "")]
    assert not [f for f in fr.check(result) if "PE" in f.code or f.severity.name == "ERROR"]
    (row,) = [r for r in model_derive.core_list_rows(result.model) if r.colour == GNYE]
    assert row.note == ""


def test_an_open_core_on_a_pe_port_off_the_pe_net_is_a_spare() -> None:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
    m1 = d.device("M1", "DEMO-MOTOR-4KW")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    fr.series(m1.motor.PE, x1[1], wire=(BK, 1.5))
    w1.spare(BN, at=m1.motor.PE)
    model = fr.build(d).model
    (cable,) = model_derive.cable_items(model)
    (row,) = model_derive.open_core_rows(model, cable)
    assert (row.colour, row.spare) == (BN, True)


def test_a_pair_between_two_pe_strips_joins_them_on_the_gnye_core() -> None:
    d = fr.design("demo_parts")
    a, b = (d.terminal_strip(tag, _PE_PART, 1) for tag in ("PA", "PB"))
    fr.pair((a[1],), d.cable("W1", "DEMO-CBL-4G1.5"), (b[1],))
    model = fr.build(d).model
    (cable,) = model_derive.cable_items(model)
    assert [r.colour for r in model_derive.cable_rows(model, cable)] == [GNYE]


def test_core_list_rows_are_by_core_number_and_equal_the_rows_of_the_listed_cables() -> None:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 8)
    h1 = d.device("H1", "DEMO-LAMP-24")
    w1 = d.cable("W1", "DEMO-CBL-2X2X0.75-SP", length_m=25)
    w1.core(1, x1[1], h1.lamp[1])
    w1.spare(3, at=x1[7])
    w1.spare()
    fr.series(h1.lamp[2], x1[2], wire=(BN, 0.75))
    model = fr.build(d).model
    rows = model_derive.core_list_rows(model)
    assert [row.core for row in rows] == [1, 2, 3, 4]
    (cable,) = [row.cable for row in model_derive.cable_list_rows(model)]
    (wired,) = model_derive.cable_rows(model, cable)
    assert (f"{rows[0].end_a}:{rows[0].pin_a}", f"{rows[0].end_b}:{rows[0].pin_b}") == (wired.end_a_designation, wired.end_b_designation)
    opened = {row.index: row for row in model_derive.open_core_rows(model, cable)}
    assert [":".join(filter(None, (row.end_a, row.pin_a))) for row in rows[1:]] == [opened[i].at_designation for i in (2, 3, 4)]
    assert [row.note for row in rows] == ["", "spare", "spare", "spare"]
    assert [row.pair for row in rows] == ["P1", "P1", "P2", "P2"]
    assert model_derive.core_list_rows_of(model, {cable}, unit=None) == rows
    assert model_derive.core_list_rows_of(model, set(), unit=None) == ()


def test_the_terminal_role_flag_is_the_terminal_kind_on_every_item_of_a_strip_a_breaker_and_a_connector() -> None:
    d = fr.design("demo_parts")
    l0 = d.location("L0", "Workshop")
    with d.group("T", "Terminals"):
        strip = d.terminal_strip("X1", "DEMO-TB-2.5", 3)
        cb = d.device("CB", "DEMO-MCB-3P", location=l0)
        cn = d.device("CN", "DEMO-CONN-2P", location=l0)
        fr.series(cb.element[1], cn.x1[1], wire=(BN, 0.5))
        fr.series(cb.element[2], strip[1], wire=(BN, 0.5))
    model = fr.build(d).model
    assert {ItemKind.TERMINAL, ItemKind.STRIP, ItemKind.DEVICE} <= {item_kind(model, i) for i in items(model)}
    for item in items(model):
        assert item_role(model, item).terminal == (item in terminal_items(model)) == (item_kind(model, item) is ItemKind.TERMINAL)
