"""Field case UNUSED-HIDDEN-BOUNDARY: a unit's interface device, one function declared `unused=`, the unit hiding unused pins.
The bug: the build refused PLACEMENT_PROBLEM (no pick), the unit's boundary pins still listing the hidden function's pins.
Fixed by leaving those pins undrawn (`symbol_kit.left_off_functions`)."""

from typing import TYPE_CHECKING, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES

if TYPE_CHECKING:
    from pathlib import Path


class _Io(NamedTuple):
    B1: fr.Device
    B2: fr.Device


@pytest.mark.parametrize(
    ("part", "spare", "carrier"),
    [
        ("DEMO-GAS-DETECTOR", "signal", "supply"),
        ("DEMO-CONN-2P-TEMP", "temperature", "x1"),
    ],
    ids=["device-box", "connector"],
)
def test_an_unused_function_of_a_boundary_device_is_hidden_and_builds(tmp_path: Path, part: str, spare: str, carrier: str) -> None:
    @fr.unit("demo-hidden", revision=1, interface_version=1, title="Demo", number="D-1", date="2026-01-01", text="x", by="AB")
    def unit(u: fr.Design) -> _Io:
        u.layout.profile(hide_unused_pins=True)
        a, b = (u.device(tag, part, interface=True, unused=(spare,)) for tag in ("B1", "B2"))
        for pin in (1, 2):
            fr.series(getattr(a, carrier)[pin], getattr(b, carrier)[pin], wire=("RD", 0.75))
        return _Io(a, b)

    design = fr.design("demo_parts")
    design.add(unit, "U1")
    (tmp_path / "cover.md").write_text("# Demo\n")
    document = fr.document("demo-hidden", "demo-hidden", pages=CABINET_PAGES, cover=tmp_path / "cover.md")
    result = fr.build(design, document)

    assert not [f for f in fr.check(result) if f.severity is not fr.Severity.INFO]
