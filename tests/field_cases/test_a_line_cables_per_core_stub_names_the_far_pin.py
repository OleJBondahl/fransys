"""Field case: one external cable, core by core, from a module with marked pins in one unit to a probe in another.
Bug: each core's off stub printed the far device with no pin, so equal texts stood at different pins. Fixed by FAR-END-PIN (R5144)."""

from pathlib import Path
from typing import NamedTuple

import fransys as fr

from fransys_model.derive.stub_text import off_stub_text
from fransys_model.layout import LinkMarker, StarKind, layout_of


class _Io(NamedTuple):
    dev: object


def _unit(name, group, tag, mpn):
    def body(d):
        with d.group(group, name):
            return _Io(d.device(tag, mpn, interface=True))

    return fr.unit(name, revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title=name, number=name)(body)


def test_each_core_stub_names_the_far_pin() -> None:
    d = fr.design("core_pin_parts")
    module, probe = d.add(_unit("rack", "IN", "IN1", "CP-INPUT-1"), "A"), d.add(_unit("field", "SNS", "S1", "CP-PROBE-1"), "B")
    cable = d.cable("W1", "CP-CABLE-4", length_m=10, external=True)
    fr.series(module.dev.ch_1.pins, cable, probe.dev.sig.pins)
    cable.spare()
    cover = Path(__file__).parent / "data" / "core_pin_parts" / "cover.md"
    model = fr.build(d, *(fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, unit, cover=cover) for unit in ("rack", "field"))).model
    stubs = [m for m in layout_of(model, LinkMarker).values() if m.star is StarKind.OFF]
    far = [f"-W1 → -B-S1:{pin}" for pin in "123"] + [f"-W1 ← -A-IN1:{pin}" for pin in ("+A1", "B1", "-C1")]
    assert sorted(line for m in stubs for line in off_stub_text(model, m)) == sorted(far)
