"""Field case: the connector list said "no pin wired" of a header wired through its role ports.

A pin is wired on its own port, a role port naming it (`connector = "J1.1"`) or the port it `joins`; every reader reads it whole (R6487, R6488)."""

from itertools import product
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _connector_parts import LIBRARY
from _drawn_pages import box_pin_texts
from _expected_codes import expect_codes
from _model_build_cover import unit_document
from fransys_el import placement_facts

from fransys_model import derive
from fransys_model.derive import build_indexes
from fransys_model.vocab.tables import functions

type _Rows = dict[str, dict[str, tuple[str, ...]]]

_PACKAGE = "header_list_parts"
_HEADERS = ("J1", "J2", "J3", "J4", "J5", "J6", "J7")
_WIRED = ("J1", "J2", "J3", "J4", "J6")


def _header(name: str, joined: str) -> str:
    """A 2-pin header; `joined` is the letter of the role ports its pins `joins`, `""` for none."""
    ports = ", ".join(
        f'{{ name = "{i}", role = "generic"' + (f', joins = "r{name}.{side}{name}"' if joined else "") + " }" for i, side in enumerate("ab", 1)
    )
    return f'\n[[function]]\nname = "{name}"\nkind = "connector"\nports = [{ports}]\n\n[function.connector]\nstyle = "header-2p"\npoles = 2\n'


def _role(name: str, claimed: tuple[str, ...]) -> str:
    """A function with ports `a<header>`, `b<header>`; the letters in `claimed` name the header's pin."""
    ports = ", ".join(
        f'{{ name = "{side}{name}", role = "generic"' + (f', connector = "{name}.{i}"' if side in claimed else "") + " }"
        for i, side in enumerate("ab", 1)
    )
    channel = f'[function.plc_channel]\nsignal = "relay"\nchannel = {name[1]}\n'
    return f'\n[[function]]\nname = "r{name}"\nkind = "plc_channel"\nports = [{ports}]\n\n{channel}'


_SHAPES = (
    ("J1", "", ("a", "b")),
    ("J2", "role", ()),
    ("J3", "pin", ()),
    ("J4", "", ("a",)),
    ("J5", "", ("a", "b")),
    ("J6", "", ("a", "b")),
    ("J7", "", ()),
)
_BOARD = (
    'schema = 2\n\n[part]\nmpn = "FLD-HDR"\nmanufacturer = "Demo"\ndescription = "Board with seven headers"\ncategory = "generic"\nclass_code = "K"\n'
    + "".join(_header(name, joined) + _role(name, claimed) for name, joined, claimed in _SHAPES)
)
# only J1's header pins are wired on this board, so no role wire keeps its role functions on the page; rJ2 is unwired
_PINS_BOARD = (
    'schema = 2\n\n[part]\nmpn = "FLD-PINS"\nmanufacturer = "Demo"\ndescription = "Board"\ncategory = "generic"\nclass_code = "K"\n'
    + "".join(_header(name, "") + _role(name, ("a", "b")) for name in ("J1", "J2"))
    + _header("J5", "")
)


class _Open(NamedTuple):
    pass


def _wired(u: Any, *, wired: tuple[str, ...], cable: bool, unused: tuple[str, ...]) -> None:
    """The board with the `wired` headers wired to plugs; `cable` adds one that has nothing to do with the board."""
    board = u.device("A1", "FLD-HDR", interface=("J5",), unused=unused or False)
    for name in wired:
        plug = u.device(f"X{name[1]}", "DEMO-CONN-2P")
        for i, side in enumerate("ab", 1):
            near = getattr(board, name)[i] if name in ("J3", "J6") else getattr(getattr(board, f"r{name}"), f"{side}{name}")
            fr.series(near, plug.x1[i], wire=("WH", 0.5))
    u.dc_supply("S", plus=board.rJ1.aJ1, minus=board.rJ1.bJ1, voltage=24)
    if cable:
        ends = tuple(u.device(name, "DEMO-CONN-2P") for name in ("X8", "X9"))
        line = u.cable("W1", "DEMO-CBL-4G1.5")
        line.core(1, ends[0].x1[1], ends[1].x1[1])
        line.core(2, ends[0].x1[2], ends[1].x1[2])


def _build(root: Any, *, wired: tuple[str, ...] = _WIRED, cable: bool = False, unused: tuple[str, ...] = ()) -> fr.BuildResult:
    @fr.unit("fld-header-list", revision=1, interface_version=1, date="2026-12-22", text="t", by="X")
    def _unit(u: Any) -> _Open:
        _wired(u, wired=wired, cable=cable, unused=unused)
        return _Open()

    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(root))
        design = fr.design("demo_parts", _PACKAGE)
        design.add(_unit, "U1")
        return fr.build(design, unit_document("fld-header-list"))


@pytest.fixture(scope="module")
def library(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """The folder that holds the board's part package."""
    root = tmp_path_factory.mktemp("header_list")
    package = root / _PACKAGE
    (package / "parts").mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "library.toml").write_text(LIBRARY)
    (package / "parts" / "board.toml").write_text(_BOARD)
    (package / "parts" / "pins.toml").write_text(_PINS_BOARD)
    return root


@pytest.fixture(scope="module")
def model(library: Any) -> Any:
    """The built model of the board and its plugs."""
    return _build(library).model


@pytest.fixture(scope="module")
def rows(model: Any) -> _Rows:
    """Each header's `{pin marking: far ends}` off the built connector list."""
    found = derive.connector_rows_of(model, derive.connector_items(model))
    named = ((row.designation.rsplit("-", 1)[-1], row) for row in found)
    return {name: {pin.marking: pin.ends for pin in row.pins} for name, row in named if name in _HEADERS}


def _plug_pins(row: dict[str, tuple[str, ...]]) -> list[str]:
    return [" ".join(row[pin]).rsplit("-", 1)[-1] for pin in sorted(row)]


@pytest.mark.parametrize(("header", "plug"), [("J1", "X1"), ("J2", "X2")], ids=["connector", "joins on the role port"])
def test_a_header_wired_on_a_role_port_lists_the_far_end_of_each_pin(rows: _Rows, header: str, plug: str) -> None:
    assert _plug_pins(rows[header]) == [f"{plug}:1", f"{plug}:2"]


def test_a_header_wired_on_its_pins_lists_the_far_ends(rows: _Rows) -> None:
    assert _plug_pins(rows["J3"]) == ["X3:1", "X3:2"]
    assert _plug_pins(rows["J6"]) == ["X6:1", "X6:2"]


def test_one_claimed_pin_of_two_lists_its_far_end_and_the_other_pin_none(rows: _Rows) -> None:
    assert _plug_pins(rows["J4"]) == ["X4:1", ""]


def test_an_unwired_header_still_lists_no_end(rows: _Rows) -> None:
    assert rows["J5"] == {"1": (), "2": ()}


def _plc_ends(model: Any, header: str) -> list[str]:
    """The far end the PLC list prints on each pin of the role function on `header`."""
    return [(row.wired_to or "").rsplit("-", 1)[-1] for row in derive.plc_channel_rows(model) if row.channel_name == f"a{header}"]


@pytest.mark.parametrize(("header", "plug"), [("J1", "X1"), ("J2", "X2")], ids=["connector", "joins"])
def test_the_plc_list_names_the_far_ends_of_a_role_wired_header(model: Any, header: str, plug: str) -> None:
    assert _plc_ends(model, header) == [f"{plug}:1", f"{plug}:2"]


def _plc_rows(model: Any, header: str) -> list[Any]:
    """The PLC list rows of the role function on `header`."""
    rows = derive.plc_channel_rows(model)
    function = next(row.channel for row in rows if row.channel_name == f"a{header}")
    return [row for row in rows if row.channel == function]


@pytest.mark.parametrize(("header", "plug"), [("J3", "X3"), ("J6", "X6")], ids=["joins", "connector"])
def test_the_plc_list_names_the_far_ends_and_the_pin_of_a_header_wired_on_its_pins(model: Any, header: str, plug: str) -> None:
    assert _plc_ends(model, header) == [f"{plug}:1", f"{plug}:2"]
    wires = {(end.rsplit("-", 1)[-1], w.ends.split(" ")[0]) for w in derive.wire_rows(model) for end in w.ends.split(" ")}
    printed = [(f"{plug}:{i}", row.pin) for i, row in enumerate(_plc_rows(model, header), 1)]
    assert set(printed) <= wires


@pytest.fixture(scope="module", params=[False, True], ids=["no cable", "cable"])
def checked(request: pytest.FixtureRequest, library: Any) -> tuple[list[str], list[fr.Finding]]:
    result = _build(library, cable=bool(request.param))
    return box_pin_texts(result.model, "-A1"), list(fr.check(result))


def _named_by(findings: list[fr.Finding], code: str) -> str:
    return " ".join(f.message for f in findings if f.code == code)


def test_a_header_wired_by_any_spelling_is_not_reported_unwired(checked: tuple[list[str], list[fr.Finding]]) -> None:
    drawn, findings = checked
    said = _named_by(findings, "FUNCTION_NOT_WIRED")
    assert [name for name in _HEADERS if f":{name} " in said] == []
    assert {"-J7:1", "-J7:2"} <= set(drawn)  # the unwired header stands in the board's box, so it is not left off


@pytest.mark.parametrize("hide", [False, True], ids=["pins shown", "unused pins hidden"])
def test_a_role_function_whose_header_pins_are_wired_is_not_spare(library: Any, *, hide: bool) -> None:
    @fr.unit("fld-header-pins", revision=1, interface_version=1, date="2026-12-22", text="t", by="X")
    def _unit(u: Any) -> _Open:
        u.layout.profile(hide_unused_pins=hide)
        board = u.device("A1", "FLD-PINS", interface=("J5",))
        plug = u.device("X1", "DEMO-CONN-2P")
        fr.series(board.J1[1], plug.x1[1], wire=("WH", 0.5))
        fr.series(board.J1[2], plug.x1[2], wire=("WH", 0.5))
        return _Open()

    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(library))
        design = fr.design("demo_parts", _PACKAGE)
        design.add(_unit, "U1")
        result = fr.build(design, unit_document("fld-header-pins"))
    spare = {s for f in fr.check(result) if f.code == "SPARE_FUNCTIONS" for s in f.subjects}
    held = build_indexes(result.model).ports_by_function
    named = {f.name for f in functions(result.model).values() if spare & {f.id, *held.get(f.id, ())}}
    assert ("rJ2" in named) == hide  # spare only where it is left off; with pins shown it stands in the box
    assert ("-J2:aJ2" in box_pin_texts(result.model, "-A1")) != hide
    assert "rJ1" not in named


def test_the_box_draws_one_cell_per_pin_the_wired_port_or_the_one_naming_the_header_pin(model: Any) -> None:
    drawn = set(box_pin_texts(model, "-A1"))
    # J2 and J3 `joins` their role ports: a role port keeps its cell, an unwired header pin yields to its wired role port (R6890)
    stays = {"-J1:aJ1", "-J1:bJ1", "aJ2", "bJ2", "-J3:1", "-J3:2", "aJ3", "bJ3", "-J4:aJ4", "-J5:aJ5", "-J5:bJ5", "-J6:1", "-J6:2"}
    goes = {"-J1:1", "-J1:2", "-J2:1", "-J2:2", "-J4:1", "-J5:1", "-J5:2", "-J6:aJ6", "-J6:bJ6"}
    assert stays <= drawn
    assert not goes & drawn


def test_an_unwired_joined_header_pin_keeps_its_own_cell(library: Any) -> None:
    """R6661, R6488.3: a joined header pin is a pin of its own; "one cell per pin" is for a port stating `connector=`."""
    assert {"-J2:1", "aJ2", "-J3:1", "aJ3"} <= set(box_pin_texts(_build(library, wired=("J1",)).model, "-A1"))


@pytest.mark.parametrize("header", ["J1", "J2", "J3", "J6"])
def test_unused_on_a_wired_header_is_contradicted(library: Any, header: str) -> None:
    result = _build(library, unused=(header,))
    expect_codes(result, "UNUSED_POINT_WIRED")
    function = next(f.id for f in functions(result.model).values() if f.name == header)
    assert [f for f in fr.check(result) if f.code == "UNUSED_POINT_WIRED" and function in f.subjects]


def test_a_header_pin_lists_the_net_declared_on_its_role_port(model: Any) -> None:
    listed = derive.connector_rows_of(model, derive.connector_items(model))
    assert [pin.net for row in listed if row.designation.endswith("-J1") for pin in row.pins] == ["24V", "0V"]


def test_a_header_with_no_symbol_is_still_reported_not_drawn(library: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """A wire under another port of one pin takes back "not wired" only, never "not drawn"."""

    @fr.unit("fld-header-symbol", revision=1, interface_version=1, date="2026-12-22", text="t", by="X")
    def _unit(u: Any) -> _Open:
        board = u.device("A1", "FLD-HDR", interface=("J5",))
        plug = u.device("X4", "DEMO-CONN-2P")
        fr.series(board.rJ4.aJ4, plug.x1[1], wire=("WH", 0.5))
        fr.series(board.J4[2], plug.x1[2], wire=("WH", 0.5))
        ends = tuple(u.device(name, "DEMO-CONN-2P") for name in ("X8", "X9"))
        line = u.cable("W1", "DEMO-CBL-4G1.5")
        line.core(1, ends[0].x1[1], ends[1].x1[1])
        line.core(2, ends[0].x1[2], ends[1].x1[2])
        return _Open()

    real = placement_facts._drawn_by

    def _without_j4(env: Any) -> Any:
        table = functions(env.model)
        return {function: symbols for function, symbols in real(env).items() if table[function].name != "J4"}

    monkeypatch.setattr(placement_facts, "_drawn_by", _without_j4)
    with monkeypatch.context() as patch:
        patch.syspath_prepend(str(library))
        design = fr.design("demo_parts", _PACKAGE)
        design.add(_unit, "U1")
        result = fr.build(design, unit_document("fld-header-symbol"))
    expect_codes(result, "CONNECTION_TO_UNDRAWN", "FUNCTION_NOT_DRAWN")
    assert ":J4 " in _named_by(list(fr.check(result)), "FUNCTION_NOT_DRAWN")


class _Inner(NamedTuple):
    board: Any


def _nested(root: Any, *, iface: str, on: str) -> fr.BuildResult:
    """A board in a nested unit, wired from outside on J1's header pins (`on="pin"`), its role ports or not at all."""

    @fr.unit("fld-pins-inner", revision=1, interface_version=1, date="2026-12-22", text="t", by="X")
    def _inner(u: Any) -> Any:
        return _Inner(u.device("A1", "FLD-PINS", interface=(iface,) if iface else False))

    @fr.unit("fld-pins-outer", revision=1, interface_version=1, date="2026-12-22", text="t", by="X")
    def _unit(u: Any) -> _Open:
        board, plug = u.add(_inner, "B").board, u.device("X1", "DEMO-CONN-2P")
        for i, side in enumerate("ab" if on else "", 1):
            fr.series(plug.x1[i], board.J1[i] if on == "pin" else getattr(board.rJ1, f"{side}J1"), wire=("WH", 0.5))
        return _Open()

    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(root))
        design = fr.design("demo_parts", _PACKAGE)
        design.add(_unit, "U1")
        return fr.build(design, unit_document("fld-pins-outer"))


@pytest.mark.parametrize(
    ("iface", "on", "code"),
    # the third case is the interface J1 left unwired: the warning is the outer plug X1, which nothing wires either
    [*product(("J1", "rJ1"), ("pin", "role"), ("",)), ("J1", "", "FUNCTION_NOT_WIRED"), ("", "pin", "UNIT_BOUNDARY_BYPASSED")],
)
def test_a_pin_is_wired_and_crosses_its_unit_under_either_name(library: Any, iface: str, on: str, code: str) -> None:
    result = _nested(library, iface=iface, on=on)
    if code:
        expect_codes(result, code)
    said = {f.code for f in fr.check(result)}
    assert said & {"UNIT_BOUNDARY_BYPASSED", "FUNCTION_NOT_WIRED", "SPARE_FUNCTIONS"} == {code} - {""}
    pins = [f.id for f in functions(result.model).values() if f.name in ("J1", "rJ1")]
    assert [derive.function_is_loose(result.model, f) or derive.function_is_unused(result.model, f) for f in pins] == [not on] * 2
