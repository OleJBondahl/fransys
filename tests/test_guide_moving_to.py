"""The 0.26 upgrade page names every public name gone since v0.25.0, and its new spellings exist (R6447).

The old names are frozen here from the diff against the v0.25.0 tag: a cloud run has no history to read.
"""

import dataclasses
import importlib.util
import re
from importlib.resources import files

import elecdef
import fransys as fr
import pytest
from fransys import _codes
from fransys_author.errors import AuthorError

import electrical_symbols
from fransys_model.derive.library_grid import library_grid
from fransys_model.layout import DrawingLibrary

_CODES = {
    "MARKER_UNPLACED": "REFERENCE_UNPLACED",
    "WIRE_OVER_MARKER": "WIRE_OVER_REFERENCE",
    "MARKER_STOOD_BLOCKED": "REFERENCE_STOOD_BLOCKED",
    "FUNCTION_HALF_CONNECTED": None,
    "CONDUCTOR_ON_UNINSTALLED": None,
}
_RECORDS = {"Connection": "TerminationPoint", "Overload": "OverloadRelay", "PlcCard": "PlcIoUnit"}
_SYMBOLS = {"marker-arrow": "reference-arrow", "marker-arrow-turned": "reference-arrow-turned", "marker-box": "reference-box"}
_REMOVED = {  # by the module that exported it
    "fransys_model.derive": "ExtUsage PartFunctionRow RatingFrom core_on_pe_not_gnye ext_usage is_control part_function_rows",
    "fransys_model.derive.queries": "ext_usage",
    "fransys_model.derive.structure": "ext_usage",
    "fransys_model.derive.library_grid": "wire_pitch",
    "fransys_el.drawn_power": "PE_KEY",
    "fransys_layout.drawing_reads": "needless_bends",
    "fransys_layout.geometry": "follow port_exit",
}
_GONE_MODULES = ("fransys_model.derive.part_functions", "fransys_model.derive.facts.pe_cores", "fransys_layout.geometry.follow")
_FIELDS = ("Sym.unit", "PagePlan.unit")


def _page() -> str:
    return files("fransys").joinpath("guide", "moving-to-0.26.md").read_text(encoding="utf-8")


def _missing(page: str, names: list[str]) -> list[str]:
    """The `names` that `page` does not hold as whole words."""
    return [n for n in names if not re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", page)]


def test_the_page_names_every_old_and_new_name():
    renamed = {**_CODES, **_RECORDS, **_SYMBOLS}
    removed = [name for names in _REMOVED.values() for name in names.split()]
    names = [*renamed, *(new for new in renamed.values() if new), *removed, *_REMOVED, *_GONE_MODULES, *_FIELDS]
    names += ["PlacementProblem.unit", "power_symbol_key", "library_grid", "wire_pitch_fine"]
    assert _missing(_page(), names) == []


def test_a_page_without_a_removed_name_fails_the_check():
    page = _page()
    assert _missing(page.replace("`marker-box`", ""), ["marker-box"]) == ["marker-box"]


def test_the_old_names_are_gone_and_the_new_ones_exist():
    for old, new in _CODES.items():
        assert old not in _codes.BY_CODE
        assert new is None or new in _codes.BY_CODE
    for old, new in _RECORDS.items():
        assert not hasattr(elecdef, old)
        assert hasattr(elecdef, new)
    for old, new in _SYMBOLS.items():
        assert old not in electrical_symbols.LIBRARY.symbols
        assert new in electrical_symbols.LIBRARY.symbols
    assert not hasattr(fr.elecdef, "Connection")
    assert hasattr(fr.elecdef, "TerminationPoint")
    for module, names in _REMOVED.items():
        exported = importlib.import_module(module).__all__
        assert [n for n in names.split() if n in exported] == []
    assert [m for m in _GONE_MODULES if importlib.util.find_spec(m)] == []


def test_the_new_spellings_of_the_removed_names_resolve():
    assert electrical_symbols.power_symbol_key("pe") in electrical_symbols.LIBRARY.symbols
    fields = {f.name for f in dataclasses.fields(DrawingLibrary)}
    assert {"wire_pitch", "wire_pitch_fine"} <= fields
    assert callable(library_grid)


@pytest.mark.parametrize(
    ("tag", "part", "function", "pin"),
    [
        ("K1", "DEMO-RLY-2CO-24", "coil", "A1"),
        ("F1", "DEMO-MCB-C6", "element", "2"),
        ("F2", "DEMO-MCB-3PN-C16", "element", "N1"),
        ("G1", "DEMO-PSU-24", "output", "+"),
        ("M1", "DEMO-MOTOR-4KW", "motor", "PE"),
    ],
)
def test_each_old_pin_spelling_is_refused(tag, part, function, pin):
    device = fr.design("demo_parts").device(tag, part)
    with pytest.raises(AuthorError, match="not looked up by a string"):
        getattr(device, function)[pin]
