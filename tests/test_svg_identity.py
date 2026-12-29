"""SVG-IDENTITY (R6892): the ids and `data-*` values of the page SVGs, against the model and across pages."""

from itertools import pairwise
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import fransys as fr
from _factory import built, folded
from _model_build_cover import unit_document
from fransys import pipeline
from fransys.colours import BN, GN, WH, YE
from fransys_el.drawn_identity import designation_of
from gate_scan import load_module

from fransys_model.derive import drawn_net_of, port_power_text
from fransys_model.kernel import render_id
from fransys_model.vocab import terminals


@folded
def _chain() -> fr.BuildResult:
    """Twelve clamp devices in one series chain: two pages, so the cut nets carry paired reference markers."""
    d = fr.design("demo_parts", location="CAB")
    d.layout.profile(hide_unused_pins=True)
    cab = d.location("CAB", "Cabinet")
    with d.group("CHAIN", "Chain"):
        chain = [d.device(f"A{k}", "DEMO-IO-CLAMPS") for k in range(1, 13)]
        for a, b in pairwise(chain):
            fr.series(a.clamps.terminals[4:], b.clamps.terminals[:4], wire=((GN, 0.5), (WH, 0.5), (BN, 0.5), (YE, 0.5)))
    return built(d, unit_document(cab))


@folded
def _skid() -> fr.BuildResult:
    return built(*load_module("demo_skid_svg_values", Path(__file__).resolve().parents[1] / "examples/demo-skid/skid.py").design())


def _elements(result: fr.BuildResult) -> list[list[ET.Element]]:
    return [list(ET.fromstring(page).iter()) for page in pipeline._result_svgs(result).values()]  # noqa: S314 - this build's own page SVG


def test_a_connector_pins_designation_names_its_connector() -> None:
    d = fr.design("demo_parts", location="CAB")
    d.device("A1", "DEMO-IO-2X")
    model = built(d).model
    found = sorted(designation_of(model, port, None) for port in terminals(model))
    assert found == ["-A1-X1:1", "-A1-X1:2", "-A1-X2:1", "-A1-X2:2"]


def test_a_markers_target_is_another_marker_of_its_net() -> None:
    markers = {e.get("id"): e for page in _elements(_chain()) for e in page if e.get("class") == "marker"}
    assert markers
    for ident, marker in markers.items():
        targets = marker.get("data-target", "").split()
        assert targets
        assert ident not in targets
        assert {markers[t].get("data-net") for t in targets} == {marker.get("data-net")}


def test_a_where_texts_target_is_its_link() -> None:
    result = _skid()
    want = sorted((t.owner, t.link) for drawing in result.drawings.values() for t in drawing.texts if t.kind == "WHERE")
    assert want
    found = sorted((e.get("data-owner"), e.get("data-target")) for page in _elements(result) for e in page if e.get("class") == "WHERE")
    assert found == want


def test_every_id_on_a_page_is_unique_filled_and_without_space() -> None:
    for page in (*_elements(_skid()), *_elements(_chain())):
        ids = [e.get("id") for e in page if e.get("id") is not None]
        assert len(ids) == len(set(ids))
        assert all(i and i.split() == [i] for i in ids)
        assert all(e.get("id") for e in page if e.tag.endswith("}g") and e.get("class"))


def _drawn(result: fr.BuildResult) -> list[tuple[Any, dict[str, str]]]:
    """Each wire and symbol with the port it names (a wire's `data-port`, a symbol's first port) and its `data-*`."""
    ports = {render_id(i): i for i in terminals(result.model)} | {i.value: i for i in terminals(result.model)}
    found = []
    for drawing in result.drawings.values():
        wires = [(dict(w.data).get("port"), dict(w.data)) for w in drawing.wires]
        symbols = [(s.ports[0] if s.ports else None, dict(s.data)) for s in drawing.symbols if s.kind in ("power", "marker")]
        found += [(ports[name], data) for name, data in (*wires, *symbols) if name]
    return found


def test_data_net_is_one_value_for_one_drawn_net() -> None:
    for result in (_skid(), _chain()):
        nets: dict[frozenset[Any], set[str]] = {}
        for port, data in _drawn(result):
            net = drawn_net_of(result.model, port)
            assert net is not None
            nets.setdefault(frozenset(net.ports), set()).add(data["net"])
        assert all(len(values) == 1 for values in nets.values())
        assert len(set().union(*nets.values())) == len(nets)
        dots = [dict(s.data)["net"] for d in result.drawings.values() for s in d.symbols if s.kind == "junction"]
        assert set(dots) <= set().union(*nets.values())


def test_data_net_name_is_on_the_wires_with_a_power_text_and_equals_it() -> None:
    result = _skid()
    ports = {render_id(i): i for i in terminals(result.model)}
    wires = [dict(w.data) for d in result.drawings.values() for w in d.wires]
    assert {"net-name" in data for data in wires} == {True, False}
    for data in wires:
        assert data.get("net-name") == port_power_text(result.model, ports[data["port"]])
