"""Field case: the connector list said "no pin wired" of a header wired through its role ports.

A header pin is wired on its own port, on a role port that names it (`connector = "J1.1"`), or on the port it `joins`."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _connector_parts import LIBRARY
from _model_build_cover import unit_document

from fransys_model import derive

type _Rows = dict[str, dict[str, tuple[str, ...]]]

_PACKAGE = "header_list_parts"
_HEADERS = ("J1", "J2", "J3", "J4", "J5", "J6")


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


_SHAPES = (("J1", "", ("a", "b")), ("J2", "role", ()), ("J3", "pin", ()), ("J4", "", ("a",)), ("J5", "", ("a", "b")), ("J6", "", ("a", "b")))
_BOARD = (
    'schema = 2\n\n[part]\nmpn = "FLD-HDR"\nmanufacturer = "Demo"\ndescription = "Board with six headers"\ncategory = "generic"\nclass_code = "K"\n'
    + "".join(_header(name, joined) + _role(name, claimed) for name, joined, claimed in _SHAPES)
)


class _Open(NamedTuple):
    pass


@fr.unit("fld-header-list", revision=1, interface_version=1, date="2026-12-22", text="t", by="X")
def _unit(u: Any) -> _Open:
    board = u.device("A1", "FLD-HDR", interface=("J5",))
    for name in ("J1", "J2", "J3", "J4", "J6"):
        plug = u.device(f"X{name[1]}", "DEMO-CONN-2P")
        for i, side in enumerate("ab", 1):
            near = getattr(board, name)[i] if name in ("J3", "J6") else board[f"{side}{name}"]
            fr.series(near, plug[i], wire=("WH", 0.5))
    u.dc_supply("S", plus=board["aJ1"], minus=board["bJ1"], voltage=24)
    return _Open()


@pytest.fixture(scope="module")
def model(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """The built model of the board and its plugs."""
    root = tmp_path_factory.mktemp("header_list")
    package = root / _PACKAGE
    (package / "parts").mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "library.toml").write_text(LIBRARY)
    (package / "parts" / "board.toml").write_text(_BOARD)
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(root))
        design = fr.design("demo_parts", _PACKAGE)
        design.add(_unit, "U1")
        return fr.build(design, unit_document("fld-header-list")).model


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


@pytest.mark.parametrize(("header", "plug"), [("J3", "X3"), ("J6", "X6")], ids=["joins", "connector"])
def test_the_plc_list_names_the_far_ends_of_a_header_wired_on_its_pins(model: Any, header: str, plug: str) -> None:
    assert _plc_ends(model, header) == [f"{plug}:1", f"{plug}:2"]


def test_a_header_pin_lists_the_net_declared_on_its_role_port(model: Any) -> None:
    listed = derive.connector_rows_of(model, derive.connector_items(model))
    assert [pin.net for row in listed if row.designation.endswith("-J1") for pin in row.pins] == ["24V", "0V"]
