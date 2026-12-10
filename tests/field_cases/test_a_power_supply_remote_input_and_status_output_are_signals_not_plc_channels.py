"""Field case: a non-PLC device with a control input and a status output, wired to a PLC module.
The gap: a part could not state a signal, so no signal function could stay off the PLC list.
Fixed by SIGNAL-KIND (R3837): `kind = "signal"` carries an elecdef Signal, and the PLC list never holds it."""

import fransys as fr
from fransys.colours import BK

from fransys_model.derive import plc_channel_rows


def _build():
    d = fr.design("demo_parts", "signal_parts")
    rack = d.rack("U1")
    plc = d.device("A1", "DEMO-PLC-DIO-1", parent=rack)
    psu = d.device("G1", "DEMO-PSU-SIGNAL")
    fr.series(plc.do_1["O1"], psu.remote["REM"], wire=(BK, 1.0))  # a DO feeds the remote input
    fr.series(psu.status["OK"], plc.di_1["I1"], wire=(BK, 1.0))  # the status output feeds a DI
    return fr.build(d)


def test_a_do_feeding_the_remote_input_and_the_status_output_feeding_a_di_are_not_plc_channels() -> None:
    result = _build()
    assert {row.pin for row in plc_channel_rows(result.model)} == {"-A1:O1", "-A1:I1"}  # no signal function is a PLC channel
