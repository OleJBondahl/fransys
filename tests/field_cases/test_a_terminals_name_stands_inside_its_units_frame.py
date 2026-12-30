"""Field case: two units of strips and lamps, wired strip to strip: a terminal's name stood under its unit's frame line, outside
the unit. Fixed by R7403 NAME-LEAVES-ITS-FRAME: a strip terminal's name may also stand level on its left."""

import fransys as fr
from _model_build_cover import unit_document
from test_any_function_may_be_a_unit_boundary import _UNIT, _Open, _Plc


@fr.unit("demo-inner", **_UNIT)
def _inner(u):
    x1, x2 = (u.terminal_strip(tag, "DEMO-TB-2.5", 2, interface=True) for tag in ("X1", "X2"))
    fr.series(x1[2], u.device("H1", "DEMO-LAMP-24").lamp, x2[2])
    return _Plc(x1)


@fr.unit("demo-outer", title="Outer", number="D-1", **_UNIT)
def _outer(u):
    a, b = (u.add(_inner, tag).AI1 for tag in ("U1", "U2"))
    fr.series(a[1], b[1], a[2])
    return _Open()


def test_every_name_stands_inside_the_frame_of_its_unit() -> None:
    design = fr.design("demo_parts")
    design.add(_outer, "U9", location=None)
    names = [
        (t.text, x0 <= t.box.x <= x1 - t.box.w and y0 <= t.box.y <= y1 - t.box.h)
        for d in fr.build(design, unit_document("demo-outer")).drawings.values()
        for o, label in ((o, o.label) for o in d.outlines if o.label)
        for (x0, y0), (x1, y1) in [(min(o.points), max(o.points))]
        for t in d.texts
        if t.kind == "TAG" and t.text.startswith(f"{label.text.split()[0]}-")
    ]
    assert dict(names) == dict.fromkeys(["-U1-X1:1", "-U1-X1:2", "-U2-X1:1"], True)
