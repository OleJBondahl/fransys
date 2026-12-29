"""SVG-IDENTITY: the text of an id on a drawn page gives the source lines that made the thing."""

from pathlib import Path

import fransys as fr
import pytest
from _factory import built
from _model_build_cover import unit_document
from test_svg_identity import _chain, _elements, _skid

_ATTRIBUTES = ("data-item", "data-function", "data-group", "data-port")


def _lines(path: str) -> list[str]:
    return Path(path).read_text(encoding="utf-8").splitlines()


def test_every_typed_id_on_the_skid_pages_gives_its_line_in_the_skid() -> None:
    result = _skid()
    found = {(name, e.get(name, "")) for page in _elements(result) for e in page for name in _ATTRIBUTES if e.get(name)}
    assert {name for name, _ in found} == set(_ATTRIBUTES)
    for name, value in found:
        first = fr.origin(result, value)[0]
        assert first.file.endswith("skid.py")
        if name == "data-group":
            assert "d.group(" in _lines(first.file)[first.line - 1]
    folder = str(Path(fr.origin(result, next(v for n, v in found if n == "data-group"))[0].file).parent)
    assert not any(folder in page for page in fr.pipeline._result_svgs(result).values())


def test_a_wires_port_gives_the_line_that_wired_it() -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Pair"):
        first, second = (d.device(f"A{k}", "DEMO-IO-CLAMPS") for k in (1, 2))
        fr.series(first.clamps.terminals[4], second.clamps.terminals[0], wire=(fr.colours.GN, 0.5))  # the run
    result = built(d, unit_document(cab), fresh=True)
    wanted = next(n for n, text in enumerate(_lines(__file__), 1) if text.endswith("# the " + "run"))
    ports = {e.get("data-port", "") for page in _elements(result) for e in page if e.get("class") == "wire"}
    assert ports
    for port in ports:
        assert wanted in [o.line for o in fr.origin(result, port)]


def test_every_element_of_a_net_names_a_port_that_gives_its_line() -> None:
    classes = set()
    for result in (_skid(), _chain()):
        for element in [e for page in _elements(result) for e in page if e.get("data-net")]:
            classes.add(element.get("class"))
            found = fr.origin(result, element.get("data-port", ""))
            assert found
            if element.get("class") == "marker" or (element.get("class") == "power" and element.get("data-net-name")):  # an earth has no wire
                assert any("fr.series(" in _lines(o.file)[o.line - 1] for o in found[1:])
    assert classes == {"wire", "junction", "power", "marker"}


def test_a_drawn_id_and_unknown_text_are_refused_with_the_attributes_named() -> None:
    result = _skid()
    drawn = next(e.get("id", "") for page in _elements(result) for e in page if e.get("class") == "wire")
    for text in (drawn, "-K4", ""):
        with pytest.raises(fr.FransysError, match=", ".join(_ATTRIBUTES[:3]) + " or data-port"):
            fr.origin(result, text)
