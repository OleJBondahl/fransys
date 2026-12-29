"""Field case: a three-wire sensor with no line or load side, as the bare last element of a series.
The bug: the refusal said "has no pole pair" and told the part's author to add a port key `side`, not to spell `.pins`.
Fixed by author-0061, the refusal names the `.pins` spelling, not the part file."""

import sys
from typing import TYPE_CHECKING, Any

import fransys as fr
import pytest
from _series_ends import cores
from fransys.colours import BK

from fransys_model.derive import function_templates, port_templates

if TYPE_CHECKING:
    from pathlib import Path

_PART = (
    'schema = 2\n\n[part]\nmpn = "PLANT-SENS-3W"\nmanufacturer = "Plant"\n'
    'description = "Planted three-wire sensor, no side"\ncategory = "generic"\nclass_code = "B"\n\n'
    '[[function]]\nname = "sig"\nkind = "sensor"\n'
    "ports = [\n"
    '    { name = "1", role = "generic" },\n'
    '    { name = "2", role = "generic" },\n'
    '    { name = "3", role = "generic" },\n'
    "]\n"
)
_PINS = 'ports = [{ name = "A1", role = "generic" }, { name = "A2", role = "generic" }]\n[function.connector]\nstyle = "s"\npoles = 2\n'
_CONNECTOR = _PART.split("[[function]]", maxsplit=1)[0] + '[[function]]\nname = "x9"\nkind = "connector"\n' + _PINS


def _series_parts(root: Path, monkeypatch: pytest.MonkeyPatch, part: str = _PART) -> tuple[fr.Design, tuple[Any, ...]]:
    """A design on demo parts plus one planted sensor with pins 1 to 3 and no side.

    Returns the design and the (terminal strip ends 1 to 3, cable, sensor device) handles.
    """
    package = root / "fieldcase_bare_fn_parts"
    (package / "parts").mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "library.toml").write_text(
        'schema = 2\nname = "fieldcase_bare_fn_parts"\nversion = "0.1.0"\ndescription = "Planted"\n',
        encoding="utf-8",
    )
    (package / "parts" / "sensor3w.toml").write_text(part, encoding="utf-8")
    monkeypatch.syspath_prepend(str(root))
    d = fr.design("fieldcase_bare_fn_parts", "demo_parts", location="CAB")
    strip = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
    cable = d.cable("W1", "DEMO-CBL-3X0.34")
    sensor = d.device("B1", "PLANT-SENS-3W")
    return d, (strip[1:4], cable, sensor)


def test_a_bare_sensor_end_is_refused_and_names_the_pins_spelling(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, (ends, cable, sensor) = _series_parts(tmp_path, monkeypatch)
    with pytest.raises(fr.AuthorError) as raised:
        fr.series(ends, cable, sensor.sig, wire=(BK, 0.75))
    message = str(raised.value)
    assert "has no line/load pole pair" in message
    assert "sig.terminals" in message
    assert "adds the port key" not in message
    assert "`side`" not in message


def test_the_explicit_pins_spelling_builds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d, (ends, cable, sensor) = _series_parts(tmp_path, monkeypatch)
    fr.series(ends, cable, sensor.sig.terminals, wire=(BK, 0.75))
    assert cores(fr.build(d).model, "W1") == {"1": frozenset({"X1:1", "B1:1"}), "2": frozenset({"X1:2", "B1:2"}), "3": frozenset({"X1:3", "B1:3"})}


def test_a_connector_marked_a1_a2_gets_no_side_and_no_series_through_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(sys.modules, "fieldcase_bare_fn_parts", raising=False)  # another test's parts are cached by name
    d, (ends, cable, conn) = _series_parts(tmp_path, monkeypatch, _CONNECTOR)
    model = fr.build(d).model
    sides = {(p.name, p.side) for p in port_templates(model).values() if function_templates(model)[p.function].name == "x9"}
    assert sides == {("A1", None), ("A2", None)}
    with pytest.raises(fr.AuthorError, match="has no line/load pole pair"):
        fr.series(ends, cable, conn.x9, wire=(BK, 0.75))
