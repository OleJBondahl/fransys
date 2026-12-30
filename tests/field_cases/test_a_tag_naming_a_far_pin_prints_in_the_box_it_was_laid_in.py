"""Field case: ten close pins of one controller connector, each wired to a load on another sheet and out of the set.
The bug: a tag was laid as two lines, the place behind the far name, and printed as three over its neighbour (R7537)."""

import re
from typing import NamedTuple

import fransys as fr
from _field_designs import fc_design, fc_unit
from _model_build_cover import unit_document
from fransys.colours import BK

from fransys_model.derive.drawing_text import marker_text
from fransys_model.derive.library_grid import divisions
from fransys_model.layout import LinkMarker, Side, layout_of

_PINS = [f"OUT{n:02d}" for n in range(1, 11)]


class _Cab(NamedTuple):
    host: fr.Device


@fc_unit("cab", title="Cabinet")
def _cab(u: fr.Design) -> _Cab:
    with u.group("CON", "Connector") as connector:
        host = u.device("K1", "DEMO-CTRL-26", interface=True)
    with u.group("LOAD", "Loads") as loads:
        plugs = [u.device(f"X{n}", "DEMO-PLUG-8") for n in (1, 2)]
        for i, pin in enumerate(_PINS):
            fr.series(getattr(host.out, pin), plugs[i // 8].x1[i % 8 + 1], wire=(BK, 0.5))
    u.unused(*[getattr(host.out, f"OUT{n:02d}") for n in range(11, 27)])
    fr.layout.sheet(connector)
    fr.layout.sheet(loads)
    return _Cab(host)


@fc_unit("plant", title="Plant")
def _plant(u: fr.Design) -> _Cab:
    host = u.add(_cab, "A1").host
    for half in (0, 1):
        far = u.device(f"X{half + 8}", "DEMO-PLUG-8")
        cable = u.cable(f"W{half + 1}", "DEMO-CBL-8G0.75", length_m=1)
        for core, pin in enumerate(_PINS[5 * half :][:5], 1):
            cable.core(core, getattr(host.out, pin), far.x1[core])
    return _Cab(host)


def test_every_references_printed_lines_fit_its_stored_box() -> None:
    d = fc_design("Demo plant")
    d.add(_plant, "U1")
    model = fr.build(d, unit_document("plant")).model
    tags = 0
    for marker in layout_of(model, LinkMarker).values():
        lines = marker_text(model, None, marker).split("\n")
        cross = marker.width if marker.facing in (Side.N, Side.S) else marker.height
        assert len(lines) * divisions(model) <= cross, lines
        if lines[0].startswith("#") and marker.pairs:  # a tag: link line, far pin, its place behind
            tags += 1
            assert re.fullmatch(r".+ [←→] .+ p\d+:\d+[A-Z]", "\n".join(lines[1:])), lines
    assert tags == len(_PINS)
