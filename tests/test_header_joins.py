"""A header pin `joins` a function port, and the model reads the join as a wire (parts-0017).

Built through `import fransys as fr` from `examples/demo-parts` (DEMO-RELAY-MOD-2) and one
throwaway one-header part. The join puts the header pin and the function port on one physical
"""

from typing import TYPE_CHECKING

import fransys as fr
import fransys_parts
from _expected_codes import expect_codes

from fransys_model.derive import net_of, port_designation, port_is_unused
from fransys_model.kernel import Id, Model, merge
from fransys_model.vocab.tables import functions, terminals

if TYPE_CHECKING:
    from pathlib import Path

    from fransys_model.vocab import Terminal

_HALF_CONNECTED = "FUNCTION_HALF_CONNECTED"
_ONE_HEADER = """schema = 2

[part]
mpn = "ONE-HEADER-MOD"
manufacturer = "Demo"
description = "One coil on one male header"
category = "generic"
class_code = "M"

[[function]]
name = "k1"
kind = "coil"
symbol = "operating-device"
ports = [
    { name = "A1", role = "generic", symbol_port = "in" },
    { name = "A2", role = "generic", symbol_port = "out" },
]

[[function]]
name = "j1"
kind = "connector"
symbol = "connector-fixed"
ports = [
    { name = "1", role = "generic", symbol_port = "in", joins = "k1.A1" },
    { name = "2", role = "generic", symbol_port = "in", joins = "k1.A2" },
]

[function.connector]
style = "header-2p"
poles = 2
gender = "male"
"""


def _module() -> fr.BuildResult:
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    d.device("M1", "DEMO-RELAY-MOD-2")
    return fr.build(d)


def _port(model: Model, designation: str) -> Id[Terminal]:
    """The port whose printed form is `designation`."""
    (found,) = (p for p in terminals(model) if port_designation(model, p) == designation)
    return found


def _net_designations(model: Model, designation: str) -> set[str]:
    net = net_of(model, _port(model, designation))
    assert net is not None
    return {port_designation(model, p) for p in net.ports}


def test_a_header_pin_not_mated_still_joins_the_relay_port() -> None:
    """With no plug, the header pin and the relay port still form a two-port net."""
    result = _module()
    model = result.model
    assert _net_designations(model, "-M1-J1:P01") == {"-M1-J1:P01", "-M1:A1"}
    assert _net_designations(model, "-M1-J2:P02") == {"-M1-J2:P02", "-M1:M"}


def _half_open(result: fr.BuildResult, model: Model) -> set[str]:
    return {port_designation(model, f.subjects[0]) for f in result.findings if f.code == _HALF_CONNECTED}


def test_a_joined_relay_port_is_connected_and_an_unjoined_one_is_not() -> None:
    """The join counts as a connection for FUNCTION_HALF_CONNECTED; a plain relay coil reports."""
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    m1 = d.device("M1", "DEMO-RELAY-MOD-2")
    k1 = d.device("K1", "DEMO-RLY-2CO-24")
    k2 = d.device("K2", "DEMO-RLY-2CO-24")
    fr.series(k1.coil["A1"], k2.coil["A1"], wire=("BK", 1.0))
    fr.series(m1.k1["A1"], k1.coil["A1"], wire=("BK", 1.0))  # M1:A2 is open but joined to J1:2
    result = fr.build(d)
    expect_codes(result, _HALF_CONNECTED)
    model = result.model
    half_open = _half_open(result, model)
    # MUTATION: connectivity `_half_connected` ignores joins (-M1:A1 then reports)
    assert not {p for p in half_open if p.startswith("-M1")}
    assert half_open == {"-K1:A2", "-K2:A2"}


def test_a_joined_relay_port_is_in_use_and_an_unjoined_one_is_unused() -> None:
    """`port_is_unused` reads the join; the same coil on a part with no joins is unused."""
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    d.device("M1", "DEMO-RELAY-MOD-2")
    d.device("K1", "DEMO-RLY-2CO-24")
    model = fr.build(d).model
    # MUTATION: unused.py ignores joins (A1 reads unused)
    assert port_is_unused(model, _port(model, "-M1:A1")) is False
    assert port_is_unused(model, _port(model, "-K1:A1")) is True


def test_a_two_header_module_prints_its_pins_with_the_header_segment() -> None:
    """Two headers J1, J2 print `-M1-J1:P01` and `-M1-J2:P01` (R1799(3): the marking is unique under each prefix); a relay port `-M1:A1`."""
    result = _module()
    printed = {port_designation(result.model, p) for p in terminals(result.model)}
    assert {"-M1-J1:P01", "-M1-J2:P01", "-M1:A1"} <= printed


def test_a_one_header_module_prints_its_pin_without_a_segment(tmp_path: Path) -> None:
    """A lone header adds no segment, so its pin reads `-M1:1`."""
    (tmp_path / "library.toml").write_text('schema = 2\nname = "t"\nversion = "0.0.0"\ndescription = "d"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "m.toml").write_text(_ONE_HEADER)
    draft = merge(fransys_parts.load("demo_parts"), fransys_parts.load_path(tmp_path))
    d = fr.Design(draft, location="C1")
    d.location("C1", "Cabinet")
    d.device("M1", "ONE-HEADER-MOD")
    model = fr.build(d).model
    printed = {port_designation(model, p) for p in terminals(model)}
    # MUTATION: connector_segments `<= 1` -> `<= 0` (the lone header prints `-M1-J1:1`)
    assert "-M1:1" in printed
    assert "-M1-J1:1" not in printed
    assert {f.name for f in functions(model).values()} >= {"k1", "j1"}
