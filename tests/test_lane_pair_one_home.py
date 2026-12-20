"""The lane-pair rule and the lost-link reading each have one home in `flow_values` (R4322, R5656)."""

import ast
from pathlib import Path

CORE = Path(__file__).resolve().parent.parent / "packages/fransys-layout/src/fransys_layout/core"
HOME = "flow_values.py"
OTHER = {"fallback.py", "topology_lanes.py"}  # `Refused` per lost link; "no facing pin" as a join, not the lane pair


def _sites(source: str) -> list[int]:
    """Lines that call `facing` or iterate `.tagged`: the two rules' restatements."""
    return [
        (n.iter if isinstance(n, ast.comprehension) else n).lineno
        for n in ast.walk(ast.parse(source))
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "facing")
        or (isinstance(n, ast.comprehension) and isinstance(n.iter, ast.Attribute) and n.iter.attr == "tagged")
    ]


def test_no_core_module_but_the_home_restates_the_lane_pair_or_lost_link_rule():
    found = {f.name: lines for f in sorted(CORE.glob("*.py")) if f.name not in {HOME, *OTHER} and (lines := _sites(f.read_text()))}
    assert found == {}


def test_the_scan_sees_a_restatement():
    assert _sites("x = [p for a, b in c if (p := facing(a, b))]") == [1]
    assert _sites("x = {n.id for n in nets for t in n.tagged}") == [1]
