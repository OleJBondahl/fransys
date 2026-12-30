"""The five cross-link instances of the study (nontree.md), rebuilt from the builders it names; `drawn`'s builder stands here.

Each row loads the case builder of the field-case test the study names (by path, as the tests
cannot import a `test_` module) and returns its model. Where the test builds inline in its body
"""

import importlib.util
import tempfile
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple, cast

import fransys as fr
from _factory import built as built_once
from _model_build_cover import unit_document

if TYPE_CHECKING:
    from types import ModuleType

    from fransys_model.kernel import Model

__all__ = ["ROWS", "study_model"]

CASES = Path(__file__).resolve().parents[3] / "tests" / "field_cases"
ROWS = {
    "seal": "test_a_marker_rail_keeps_off_another_nets_wire",
    "pilot": "test_net_contact_is_not_a_spare",
    "channels": "test_a_bank_of_coils_returned_to_channels_does_not_cross",
    "units": "test_a_unit_profile_keeps_cross_references_to_the_cabinet_pages",
}


@cache
def field_case(name: str) -> ModuleType:
    """The field-case module `name`, loaded once from its file."""
    spec = importlib.util.spec_from_file_location(name, CASES / f"{name}.py")
    if spec is None or spec.loader is None:
        msg = f"cannot load {name}"
        raise ImportError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _seal(case: ModuleType) -> Model:
    d = fr.design("demo_parts")
    d.add(case._starter, "U1")
    return built_once(d).model


def _units(case: ModuleType) -> Model:
    with tempfile.TemporaryDirectory() as folder:
        # The study's instance w02 is the second build of its test: the unit body's profile.
        return cast("Model", case._built(Path(folder)).model)


class _Io(NamedTuple):
    k1: fr.Device


@fr.unit("demo-cab", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _cab(c: fr.Design) -> _Io:
    k1 = c.device("K1", "DEMO-RLY-2CO-24", interface=("coil",))
    h1 = c.device("H1", "DEMO-LAMP-24")
    psu = c.device("G1", "DEMO-PSU-24")
    wire = ("WH", 0.75)
    fr.series(getattr(psu.output, "+"), k1.coil.A1, wire=wire)
    fr.series(k1.coil.A2, getattr(psu.output, "-"), wire=wire)
    fr.series(getattr(psu.output, "+"), k1.co_1[11], wire=wire)
    fr.series(k1.co_1[14], h1.lamp[1], wire=wire)
    fr.series(h1.lamp[2], getattr(psu.output, "-"), wire=wire)
    return _Io(k1)


def _drawn() -> Model:
    """A unit's relay with its coil on the parent's page."""
    d = fr.design("demo_parts")
    d.add(_cab, "U1")
    return built_once(d, unit_document("demo-cab")).model


def study_model(row: str) -> Model:
    """The model of study row `row` (`drawn` or a key of `ROWS`), built by its named builder."""
    if row == "drawn":
        return _drawn()
    case = field_case(ROWS[row])
    builders = {
        "seal": _seal,
        "pilot": lambda c: c._built_net_contact(),
        "channels": lambda c: c._built(),
        "units": _units,
    }
    return cast("Model", builders[row](case))
