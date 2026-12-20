"""Field case: a button in series with a branch holding a digital input channel fixed by the IO list (`a1.di_1`), then a second button.
The bug: `take_channels` read only the top-level elements of a series, so a fixed channel inside a `d.parallel` was not marked taken.
Fixed by author-0047 P4 (amended for C6.5-FIX), a fixed channel is taken wherever it sits, even inside a d.parallel."""

import fransys as fr
import pytest
from _field_designs import assert_every_connection_drawn, plc_di_design
from _model_build_cover import cabinet_document
from fransys.colours import BU

from fransys_model.derive import plc_channel_rows


def test_a_fixed_channel_inside_a_parallel_is_skipped_by_a_later_whole_module() -> None:
    d, dc, a1 = plc_di_design()
    first = d.device("S1", "DEMO-PB-NC")
    first.sw.plc(fr.DI, "First")
    fr.series(dc, first.sw, fr.parallel(a1.di_1, a1.di_3), wire=(BU, 0.75))  # each member's run ends on its PLC input
    second = d.device("S3", "DEMO-PB-NC")
    second.sw.plc(fr.DI, "Second")
    with pytest.raises(fr.AuthorError, match=r"write the pin: A1\.di_2$"):  # the fixed di_1 and di_3 in the parallel are taken
        fr.series(dc, second.sw, a1, wire=(BU, 0.75))
    fr.series(dc, second.sw, a1.di_2, wire=(BU, 0.75))
    result = fr.build(d, cabinet_document(d.location("C1", "Cabinet")))
    assert_every_connection_drawn(result)
    rows = plc_channel_rows(result.model)
    assert {row.signal_name: row.pin for row in rows if row.signal_name} == {
        "First": "-A1:1",
        "Second": "-A1:2",
    }
    assert not [f for f in result.findings if f.code == "PLC_CHANNEL_CONTESTED"]


def test_a_one_pin_channel_in_the_middle_of_a_loop_builds_with_no_error() -> None:
    d, dc, a1 = plc_di_design()
    first = d.device("S1", "DEMO-PB-NC")
    coil = d.device("K1", "DEMO-CTR-3P-24")
    minus = d.dc_supply("24VDC-B", d.device("G2", "DEMO-PSU-24"), names=("N24", "N0")).minus
    fr.series(dc, first.sw, fr.parallel(a1.di_1, coil.coil), minus, wire=(BU, 0.75))
    result = fr.build(d, cabinet_document(d.location("C1", "Cabinet")))
    assert_every_connection_drawn(result)
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []  # three conductors on the one-pin channel A1:1 (DRC later)
