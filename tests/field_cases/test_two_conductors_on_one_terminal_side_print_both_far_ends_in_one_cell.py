"""Field case: two lamps on one terminal side, a third lamp and the supply on the other (R5324; no bug).
One terminal row prints two far ends per side; a bridged run takes a new terminal per connection instead."""

import fransys as fr
from fransys.colours import RD

from fransys_model.derive import terminal_rows, wire_rows
from fransys_model.vocab.tables import items


def _built(*, bridged: bool) -> fr.BuildResult:
    d = fr.design("demo_parts")
    psu = d.device("TC1", "DEMO-PSU-24-PM")
    h1, h2, h3 = (d.device(f"H{n}", "DEMO-LAMP-24") for n in (1, 2, 3))
    x = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", 4 if bridged else 1, bridged=bridged)
    ends = (x[2], x[3], x[4]) if bridged else (x[1].outer, x[1].outer, x[1].inner)
    for far, pin in zip(ends, (h1.lamp[1], h2.lamp[1], h3.lamp[1]), strict=True):
        fr.series(far, pin, wire=(RD, 1.5))
    fr.series(psu.output.P, x[1].inner, wire=(RD, 1.5))
    for lamp in (h1, h2, h3):
        fr.series(lamp.lamp[2], psu.output.M, wire=(RD, 1.5))
    return fr.build(d)


def test_two_series_to_each_side_of_one_terminal_share_one_row() -> None:
    model = _built(bridged=False).model
    (strip,) = (i.id for i in items(model).values() if i.tag is not None and i.tag.text == "X1")
    (row,) = terminal_rows(model, strip)
    assert sorted(row.internal_ends) == ["-H3:1", "-TC1:P"]
    assert sorted(row.external_ends) == ["-H1:1", "-H2:1"]
    assert len(wire_rows(model)) == 7  # four on the strip, three lamp returns


def test_a_bridged_run_takes_a_new_terminal_per_connection() -> None:
    model = _built(bridged=True).model
    (strip,) = (i.id for i in items(model).values() if i.tag is not None and i.tag.text == "X1")
    assert len(terminal_rows(model, strip)) == 4
