"""`assert_same_model` also compares what each wire prints (R5739)."""

import fransys as fr
import pytest
from equivalence_helpers import assert_same_model
from fransys_author.surface import design
from fransys_author.surface.colours import BU
from series_parts import series_library

from fransys_model.vocab import WiringRow


def _script(other: tuple[str, str]):
    def build(lib):
        d = design(lib, location="C1", wiring={WiringRow.OTHER: other})
        g1, s1, a1 = d.device("G1", "TEST-PSU-24V"), d.device("S1", "TEST-BTN-NO"), d.device("A1", "TEST-PLC-CH")
        dc = d.dc_supply("24VDC", g1, names=("P24", "P0"))
        fr.series(dc.plus, s1.contact, a1.channel, wire=(BU, 0.75))
        return d.draft()

    return build


def test_two_scripts_that_differ_only_in_the_design_table_must_print_the_same_markings() -> None:
    """Fails if the compare leaves out wire_marking: the OTHER row alone moves which wire "differing" marks."""
    assert_same_model(series_library(), _script(("BU", "0.75")), _script(("BU", "0.75")))
    with pytest.raises(pytest.fail.Exception, match="builds another model"):
        assert_same_model(series_library(), _script(("BU", "0.75")), _script(("BK", "1")))
