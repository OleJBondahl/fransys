"""Field case: a relay contact and a fuse on their own pages share one pin of a mated board header.
Both wires were lost (CONNECTION_NOT_ACCOUNTED): the tap was dropped (R6772), or a tag naming the mate held the whole pin (R6790)."""

import itertools
from typing import NamedTuple

import fransys as fr
import pytest
from _model_build_cover import unit_document
from fransys.colours import BU


class _Board(NamedTuple):
    J1: fr.Device


class _Box(NamedTuple):
    pass


def _unit(name: str, body):
    return fr.unit(f"demo-shared-pin-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(body)


def _board(u: fr.Design) -> _Board:
    with u.group("R", "Relay") as relay:
        contact = u.device("K1", "DEMO-RLY-2CO-24")
    with u.group("F", "Fuse") as fuse:
        holder = u.device("F1", "DEMO-FUSE-HOLDER-PCB")
    with u.group("H", "Header") as header:
        pins = u.device("J1", "DEMO-HSG-4M", interface=True)
    fr.series(contact.co_1[14], pins.x1[1], wire=(BU, 0.5))
    fr.series(holder.element[2], pins.x1[1], wire=(BU, 0.5))
    fr.layout.order(relay, fuse, header)
    fr.layout.sheet(fuse)
    fr.layout.sheet(header)
    return _Board(pins)


def _box(u: fr.Design) -> _Box:
    plug = u.device("X1", "DEMO-HSG-4F")
    fr.mate(plug, u.add(_unit("board", _board), "U1").J1)
    return _Box()


class _Headers(NamedTuple):
    J1: fr.Device
    J2: fr.Device


def _two_headers(u: fr.Design) -> _Headers:
    with u.group("P", "Parts") as parts:
        k1, k2, k3 = (u.device(tag, "DEMO-RLY-2CO-24") for tag in ("K1", "K2", "K3"))
        f1, l1 = u.device("F1", "DEMO-FUSE-HOLDER-PCB"), u.device("L1", "DEMO-LAMP-24")
    with u.group("H", "Headers") as headers:
        j1, j2 = (u.device(tag, "DEMO-HSG-4M", interface=True) for tag in ("J1", "J2"))
    chain = (f1.element[1], j2.x1[3], j1.x1[1], k2.co_1[14])
    for a, b in (*itertools.pairwise(chain), (k3.co_1[14], j1.x1[3]), (j1.x1[3], l1.lamp[1]), (k2.co_1[11], k1.coil.A1), (k1.coil.A2, f1.element[2])):
        fr.series(a, b, wire=(BU, 0.5))
    fr.layout.order(parts, headers)
    fr.layout.sheet(headers)
    return _Headers(j1, j2)


def _two_plugs(u: fr.Design) -> _Box:
    for tag, header in zip(("X1", "X2"), u.add(_unit("headers", _two_headers), "U1"), strict=True):
        fr.mate(u.device(tag, "DEMO-HSG-4F"), header)
    return _Box()


@pytest.mark.rule("JOINTS")
def test_a_mated_header_pin_accounts_the_wires_from_two_other_pages() -> None:
    design = fr.design("demo_parts")
    result = fr.build(design, unit_document(design.add(_unit("box", _box), "JB")))
    assert not [f.message for f in result.findings if f.code in ("CONNECTION_NOT_ACCOUNTED", "CONNECTION_NOT_DRAWN")]


@pytest.mark.rule("JOINTS")
def test_a_mated_pin_with_a_tag_accounts_its_other_wire() -> None:
    design = fr.design("demo_parts")
    result = fr.build(design, unit_document(design.add(_unit("plugs", _two_plugs), "JB")))
    assert not [f.message for f in result.findings if f.code in ("CONNECTION_NOT_ACCOUNTED", "CONNECTION_NOT_DRAWN")]
