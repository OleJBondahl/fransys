"""Field case: a non-PLC device with a control input and a status output, wired to a PLC module.
The gap: a part could not state a signal, so a DO wired into another DO went unseen, and no signal function could stay off the PLC list.
Fixed by SIGNAL-KIND (R3837): `kind = "signal"` carries an elecdef Signal; SIGNAL_MISMATCH warns and the PLC list never holds it."""

import fransys as fr
from fransys.colours import BK

from fransys_model.derive import plc_channel_rows

CODE = "SIGNAL_MISMATCH"


def _build(*, status_into_do: bool):
    d = fr.design("demo_parts", "signal_parts")
    rack = d.rack("U1")
    plc = d.device("A1", "DEMO-PLC-DIO-1", parent=rack)
    psu = d.device("G1", "DEMO-PSU-SIGNAL")
    fr.series(plc.do_1["O1"], psu.remote["REM"], wire=(BK, 1.0))  # a DO feeds the remote input: right
    fr.series(
        psu.status["OK"], (plc.do_1["O1"] if status_into_do else plc.di_1["I1"]), wire=(BK, 1.0)
    )  # the status output feeds a DI: right; a DO: wrong
    return fr.build(d)


def test_a_do_feeding_the_remote_input_and_the_status_output_feeding_a_di_give_no_finding() -> None:
    result = _build(status_into_do=False)
    assert CODE not in {f.code for f in fr.check(result)}
    assert {row.pin for row in plc_channel_rows(result.model)} == {"-A1:O1", "-A1:I1"}  # no signal function is a PLC channel


def test_a_status_output_wired_to_a_do_names_both_ends_and_the_fix() -> None:
    found = [f for f in fr.check(_build(status_into_do=True)) if f.code == CODE]
    assert found
    assert all(f.severity is fr.Severity.WARNING for f in found)
    assert any("-G1" in f.message and "-A1" in f.message and "[function.signal]" in f.message for f in found)
