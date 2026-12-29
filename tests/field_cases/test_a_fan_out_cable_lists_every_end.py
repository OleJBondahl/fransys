"""Field case: a 1:3 fan-out cable, core 1 from header X1 to X2, core 2 to X3, core 3 to X4, has four ends.
The bug: the cable list row named the first two ends only and dropped X3 and X4 without a finding.
Fixed by model-0155, From is the first end and To lists every other end in cable_end_rank order, joined by a comma."""

import fransys as fr
import pytest

from fransys_model.derive import cable_list_rows

_PLUG = "DEMO-CONN-4P"
_CABLE = "DEMO-CBL-4G1.5"


@pytest.fixture(scope="module")
def built() -> fr.BuildResult:
    """One cable, X1 on its near side and X2, X3, X4 on its far side."""
    d = fr.design("demo_parts")
    l0 = d.location("L0", "Workshop")
    near, *far = (d.device(tag, _PLUG, location=l0) for tag in ("X1", "X2", "X3", "X4"))
    cable = d.cable("W1", _CABLE, name="fan", location=l0)
    for core, end in enumerate(far, start=1):
        cable.core(core, near.x1[core], end.x1[core])
    return fr.build(d)


def test_the_cable_list_row_names_every_end(built: fr.BuildResult) -> None:
    """Every end's designation is in the row's From or To text."""
    (row,) = cable_list_rows(built.model)
    text = f"{row.from_label} {row.to_label}"
    for tag in ("X1", "X2", "X3", "X4"):
        assert f"-{tag}" in text
