"""Field case: an idle function sharing a supply pin with the wired main function was refused as "wired".

A shared pin's wire is its in-use function's; a join or mate is no wire. Refused if none is in use (R6487, R6650)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _connector_parts import LIBRARY
from _drawn_pages import drawn_pages
from _expected_codes import expect_codes
from _model_build_cover import unit_document

from fransys_model.layout import LinkMarker, layout_of

_PACKAGE = "shared_pin_parts"


def _port(name: str, **keys: str) -> str:
    return "{ " + ", ".join([f'name = "{name}"', 'role = "generic"', *(f'{k} = "{v}"' for k, v in keys.items())]) + " }"


def _function(name: str, ports: list[str], kind: str = "load") -> str:
    return f'\n[[function]]\nname = "{name}"\nkind = "{kind}"\nports = [{", ".join(ports)}]\n'


def _part(mpn: str, *functions: str) -> str:
    head = f'schema = 2\n\n[part]\nmpn = "{mpn}"\nmanufacturer = "Demo"\ndescription = "Detector"\n'
    return head + 'category = "generic"\nclass_code = "B"\n' + "".join(functions)


# header pins 1 to 3 join `main`; `cs` and `sw` name the two supply pins again and have one pin each of their own
_HEADER = _part(
    "FLD-DET-HDR",
    _function("j1", [_port("1", joins="main.P"), _port("2", joins="main.N"), _port("3", joins="main.OUT"), _port("4"), _port("5")], "connector")
    + '\n[function.connector]\nstyle = "header-5p"\npoles = 5\n',
    _function("main", [_port("P"), _port("N"), _port("OUT")]),
    _function("cs", [_port("CSP", connector="j1.1"), _port("CS", connector="j1.4")]),
    _function("sw", [_port("SWN", connector="j1.2"), _port("SW", connector="j1.5")]),
)
# no header: the supply ports of `cs` and `sw` join `main`'s
_JOINED = _part(
    "FLD-DET-JOIN",
    _function("main", [_port("P"), _port("N"), _port("OUT")]),
    _function("cs", [_port("CSP", joins="main.P"), _port("CS")]),
    _function("sw", [_port("SWN", joins="main.N"), _port("SW")]),
)


# the function each wired port name stands on
_FUNCTION_OF = {"P": "main", "N": "main", "OUT": "main", "CS": "cs", "CSP": "cs"}


class _Open(NamedTuple):
    pass


def _build(root: Any, mpn: str, *, unused: tuple[str, ...], wires: tuple[str, ...]) -> fr.BuildResult:
    """The detector with each of `wires` (a port name, or `j1.<pin>`) wired to its own plug."""

    @fr.unit("fld-shared-pin", revision=1, interface_version=1, date="2026-12-22", text="t", by="X")
    def _unit(u: Any) -> _Open:
        board = u.device("A1", mpn, unused=unused)
        for index, path in enumerate(wires, 1):
            head, _, pin = path.partition(".")
            near = getattr(board, head)[int(pin)] if pin else getattr(getattr(board, _FUNCTION_OF[path]), path)
            fr.series(near, u.device(f"X{index}", "DEMO-CONN-2P").x1[1], wire=("WH", 0.5))
        return _Open()

    return _built(root, _unit)


def _built(root: Any, unit: Any) -> fr.BuildResult:
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(root))
        design = fr.design("demo_parts", _PACKAGE)
        design.add(unit, "U1")
        return fr.build(design, unit_document("fld-shared-pin"))


@pytest.fixture(scope="module")
def library(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """The folder that holds the two detector parts."""
    root = tmp_path_factory.mktemp("shared_pin")
    package = root / _PACKAGE
    (package / "parts").mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "library.toml").write_text(LIBRARY)
    (package / "parts" / "header.toml").write_text(_HEADER)
    (package / "parts" / "joined.toml").write_text(_JOINED)
    return root


def _refusals(result: fr.BuildResult) -> int:
    return sum(f.code == "UNUSED_POINT_WIRED" for f in result.findings)


@pytest.mark.parametrize(
    ("mpn", "unused", "wires"),
    [
        ("FLD-DET-HDR", ("cs", "sw"), ("P", "N", "OUT")),
        ("FLD-DET-JOIN", ("cs", "sw"), ("P", "N", "OUT")),
        ("FLD-DET-HDR", ("cs", "sw"), ("j1.1", "j1.2")),
        ("FLD-DET-HDR", ("cs", "sw"), ()),
        ("FLD-DET-JOIN", ("cs", "sw"), ()),
        ("DEMO-RELAY-MOD-2", ("in24",), ()),
    ],
    ids=["header, main wired", "joins, main wired", "header pins wired", "header, no wire", "joins, no wire", "header pins never wired"],
)
def test_an_idle_function_on_a_pin_another_function_uses_is_not_wired(
    library: Any, mpn: str, unused: tuple[str, ...], wires: tuple[str, ...]
) -> None:
    assert _refusals(_build(library, mpn, unused=unused, wires=wires)) == 0


@pytest.mark.parametrize(
    ("mpn", "unused", "wires", "refused"),
    [
        ("FLD-DET-HDR", ("cs",), ("CS",), 1),
        ("FLD-DET-HDR", ("cs",), ("j1.4",), 1),
        ("FLD-DET-JOIN", ("cs",), ("CS",), 1),
        ("FLD-DET-HDR", ("cs",), ("CSP",), 1),
        ("FLD-DET-HDR", ("main", "cs"), ("j1.1",), 2),
        ("FLD-DET-JOIN", ("main", "cs"), ("P",), 2),
    ],
    ids=["own port", "own header pin", "own port, joins", "its own supply port", "all on the pin, header pin", "all on the pin, joins"],
)
def test_a_function_whose_wire_nothing_else_uses_is_refused(
    library: Any, mpn: str, unused: tuple[str, ...], wires: tuple[str, ...], refused: int
) -> None:
    result = _build(library, mpn, unused=unused, wires=wires)
    expect_codes(result, "UNUSED_POINT_WIRED")
    assert _refusals(result) == refused


def test_a_shared_pin_wired_across_a_unit_leaves_its_idle_boundary_function_unused(library: Any) -> None:
    class _Io(NamedTuple):
        board: Any

    @fr.unit("fld-shared-inner", revision=1, interface_version=1, date="2026-12-22", text="t", by="X")
    def _inner(u: Any) -> _Io:
        return _Io(u.device("A1", "FLD-DET-HDR", interface=("j1", "cs"), unused=("cs",)))

    @fr.unit("fld-shared-pin", revision=1, interface_version=1, date="2026-12-22", text="t", by="X")
    def _unit(u: Any) -> _Open:
        fr.series(u.device("X1", "DEMO-CONN-2P").x1[1], u.add(_inner, "B").board.j1[1], wire=("WH", 0.5))
        return _Open()

    assert _refusals(_built(library, _unit)) == 0


@pytest.mark.parametrize(("wires", "printed"), [(("P", "N", "OUT"), ()), (("j1.1", "j1.2"), ("P", "N"))], ids=["main", "header pins"])
def test_a_joined_header_is_wired_once_at_the_pin_the_engineer_wired(library: Any, wires: tuple[str, ...], printed: tuple[str, ...]) -> None:
    result = _build(library, "FLD-DET-HDR", unused=("cs", "sw"), wires=wires)
    assert "TAG_ACROSS_BODY" not in {f.code for f in result.findings}
    assert not layout_of(result.model, LinkMarker)
    drawn = drawn_pages(result.model).values()
    texts = [v for d in drawn for s in d.symbols for _, v in s.slots] + [t.text for d in drawn for t in d.texts]
    assert all(name in texts for name in printed)
    assert sum(len(d.wires) for d in drawn) == len(wires)
