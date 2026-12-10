"""Field case: a free plug mated to a connector of another unit, each plug pin fanning out to two lamps (R2223).
The rule (FAN-FACT-ONE-HOME): `cut_stands` reads the cut's carried pins; a mated fan pin keeps its off stub to the partner pin.
Witness: base and the one-home change build the same pages, with no correctness finding."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import BU

from fransys_layout.core import cut_drawn, place_env
from fransys_model.layout import LinkMarker, StarKind, layout_of

_LAMPS = 20
_CLEAN = (
    "CONNECTION_NOT_DRAWN",
    "DANGLING_WIRE_END",
    "MARKER_UNPAIRED",
    "MATES_DISABLED",
    "WIRE_OVER_MARKER",
)


class _Plug(NamedTuple):
    X1: fr.Device


@fr.unit("demo-mate-fan-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _board(u: fr.Design) -> _Plug:
    x1 = u.device("X1", "DEMO-HSG-4F", interface=True)
    first, second = u.device("H1", "DEMO-LAMP-24"), u.device("H2", "DEMO-LAMP-24")
    fr.series(x1["1"], first["1"], wire=(BU, 0.5))
    fr.series(first["2"], second["1"], wire=(BU, 0.5))
    fr.series(second["2"], x1["2"], wire=(BU, 0.5))
    return _Plug(x1)


@fr.unit("demo-mate-fan-top", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _top(u: fr.Design) -> _Plug:
    plug = u.device(None, "DEMO-HSG-4M", name="kx1")
    fr.mate(plug, u.add(_board, "A2").X1)
    plus = u.terminal_strip("XP", "DEMO-TB-2.5", _LAMPS + 1, bridged=True)
    minus = u.terminal_strip("XN", "DEMO-TB-2.5", _LAMPS + 1, bridged=True)
    fr.series(plug["1"], plus[1].inner, wire=(BU, 0.5))
    fr.series(plug["2"], minus[1].inner, wire=(BU, 0.5))
    for i in range(_LAMPS):
        lamp = u.device(f"H{i + 3}", "DEMO-LAMP-24")
        fr.series(plus[i + 2].inner, lamp["1"], wire=(BU, 0.5))
        fr.series(lamp["2"], minus[i + 2].inner, wire=(BU, 0.5))
    return _Plug(plug)


@folded
def _built() -> tuple[fr.BuildResult, list[tuple[Any, Any]]]:
    """The build and each (problem, cut) `cut_stands` read while placing."""
    seen: list[tuple[Any, Any]] = []
    stands = place_env.cut_stands

    def spy(problem: Any, cut: Any) -> Any:
        got = stands(problem, cut)
        seen.append((problem, cut))
        return got

    d = fr.design("demo_parts")
    top = d.add(_top, "U1")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(place_env, "cut_stands", spy)
        return fr.build(d, unit_document(top)), seen


def test_a_fan_out_pin_on_a_plug_mated_across_two_units_draws_every_conductor() -> None:
    result, seen = _built()
    fanned = {a.pin for problem, cut in seen for f in cut.flow.fans for a in (*f.drivers, *f.legs) if a.pin in cut_drawn.mating_stands(problem)}
    assert len(fanned) == 2  # the witness hits the path: two mated pins are fan pins that `cut_stands` reads
    assert [f.code for f in result.findings if f.code in _CLEAN or f.severity is fr.Severity.ERROR] == []
    assert sum(m.star is StarKind.OFF for m in layout_of(result.model, LinkMarker).values()) == 4  # each mated pin stands an off stub to its partner
