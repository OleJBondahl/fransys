"""Field case: a tree of seven connector devices joined by six cables draws on the block diagram with no crossings.
The bug: two lines left the hub's east side, and the lower-starting one's first run crossed the other's vertical run.
The hub is a four-pin connector, so each pin takes at most two cores (R4279)."""
# Fixed by no decision record named; the rule: no two lines of a cable tree cross at the system top.

import tempfile
from pathlib import Path
from typing import Any

import fransys as fr
from _factory import folded
from _field_designs import fc_design
from _field_shared import crossings, diagram_lines
from _model_build_cover import SYSTEM_PAGES

_EDGES = (("P7", "P2"), ("P1", "P7"), ("P5", "P1"), ("P3", "P1"), ("P4", "P1"), ("P6", "P1"))
_TAGS = ("P1", "P2", "P3", "P4", "P5", "P6", "P7")


def _wire(d: Any, external: tuple[str, ...]) -> None:
    """The hub P1 is a four-pin connector: its five cores spread over the pins, none over two."""
    devices = {tag: d.device(tag, "DEMO-CONN-4P" if tag == "P1" else "DEMO-CONN-2P", external=tag in external) for tag in _TAGS}
    used = dict.fromkeys(_TAGS, 0)
    for n, (a, b) in enumerate(_EDGES, start=1):
        pins = []
        for tag in (a, b):
            pins.append(devices[tag].x1[1 + used[tag] % 4 if tag == "P1" else 1])
            used[tag] += 1
        d.cable(f"W{n}", "DEMO-CBL-4G1.5", length_m=2).core(1, *pins)


@folded
def _built(external: tuple[str, ...] = ()) -> fr.BuildResult:
    with tempfile.TemporaryDirectory() as tmp:
        cover = Path(tmp) / "cover.md"
        cover.write_text("# Tree\n", encoding="utf-8")
        d = fc_design("Demo plant", customer="Demo Co", author="d", date="2026-01-01", text="first", created="AB")
        _wire(d, external)
        return fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover))


def test_a_tree_of_cables_draws_with_no_crossing() -> None:
    result = _built()
    assert len(diagram_lines(result)) == len(_EDGES)
    assert crossings(result) == 0
