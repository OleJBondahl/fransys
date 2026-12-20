"""Field case: a modular connector is pin modules X1 and X2 (each a device) in a housing with a PE frame.
The bug: none; R5888 Q3 rules the convention, the case pins it: one BOM line per part, housing and frame untagged parent= accessories.
Housing and frame are accessories of X1 and print its designation; the modules print theirs."""

import fransys as fr

from fransys_model.derive import bom_lines, item_designation

_MODULE = "DEMO-CRIMP-M"  # a functionless demo part, standing in for a pin module
_HOUSING = "DEMO-FUSE-LINK-4A-T"  # a functionless demo part, standing in for the housing
_FRAME = "DEMO-BRIDGE-BAR-3P"  # a functionless demo part, standing in for the PE frame


def _design() -> tuple[fr.Design, list[fr.Device]]:
    """Modules X1 and X2, a housing and a frame fitted to X1."""
    d = fr.design("demo_parts")
    x1, x2 = (d.device(tag, _MODULE) for tag in ("X1", "X2"))
    housing = d.device(None, _HOUSING, name="housing", parent=x1)
    frame = d.device(None, _FRAME, name="frame", parent=x1)
    return d, [x1, x2, housing, frame]


def test_each_part_has_one_bom_line_with_its_count_and_designations() -> None:
    """Two modules on one line; the housing and the frame one line each, printing X1."""
    d, _ = _design()
    lines = {ln.mpn: ln for ln in bom_lines(fr.build(d).model)}
    assert (lines[_MODULE].count, lines[_MODULE].designations) == (2, ("-X1", "-X2"))
    assert (lines[_HOUSING].count, lines[_HOUSING].designations) == (1, ("-X1",))
    assert (lines[_FRAME].count, lines[_FRAME].designations) == (1, ("-X1",))


def test_the_housing_and_the_frame_attach_as_untagged_accessories_of_a_module() -> None:
    """They carry no tag of their own: their designation is the module's."""
    d, (x1, x2, housing, frame) = _design()
    model = fr.build(d).model
    assert [item_designation(model, i.id) for i in (x1, x2, housing, frame)] == ["X1", "X2", "X1", "X1"]
