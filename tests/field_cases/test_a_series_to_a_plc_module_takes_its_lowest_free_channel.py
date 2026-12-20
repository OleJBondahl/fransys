"""Field case: sixteen push buttons in series from a 24 V supply to one 16-channel digital input module.
The bug: the engineer wrote `a1.di_1` to `a1.di_16` by hand, so the channel map lived twice. Superseded by plc-channel-not-fixed
(R4650, R5303): a module passed whole is refused, naming the lowest free pin; the channel map is the engineer's `a1.di_<n>`."""

from typing import Any

import fransys as fr
import pytest
from _field_designs import plc_di_design
from fransys.colours import BU

from fransys_model.derive import plc_channel_rows

COUNT = 16


def _make(d: fr.Design, number: int) -> Any:
    button = d.device(f"S{number}", "DEMO-PB-NC")
    button.sw.plc(fr.DI, f"Button {number}")
    return button


def _button(d: fr.Design, dc: Any, target: Any, number: int) -> None:
    fr.series(dc, _make(d, number).sw, target, wire=(BU, 0.75))


def _channels(d: fr.Design) -> dict[str, str]:
    """The channel pin each named signal sits on."""
    rows = plc_channel_rows(fr.build(d).model)
    return {row.signal_name: row.pin for row in rows if row.signal_name}


def test_sixteen_buttons_in_io_list_order_take_channels_one_to_sixteen() -> None:
    d, dc, a1 = plc_di_design()
    for number in range(1, COUNT + 1):
        _button(d, dc, getattr(a1, f"di_{number}"), number)
    assert _channels(d) == {f"Button {n}": f"-A1:{n}" for n in range(1, COUNT + 1)}


def test_a_fixed_channel_is_taken_and_the_refusal_names_the_next_pin() -> None:
    d, dc, a1 = plc_di_design()
    _button(d, dc, a1.di_2, 9)
    first, second = _make(d, 1), _make(d, 2)
    with pytest.raises(fr.AuthorError, match=r"PLC_CHANNEL_NOT_FIXED: A1 at .*:\d+ is picked by series order; write the pin: A1\.di_1$"):
        fr.series(dc, first.sw, a1, wire=(BU, 0.75))
    fr.series(dc, first.sw, a1.di_1, wire=(BU, 0.75))
    with pytest.raises(fr.AuthorError, match=r"write the pin: A1\.di_3$"):
        fr.series(dc, second.sw, a1, wire=(BU, 0.75))
    fr.series(dc, second.sw, a1.di_3, wire=(BU, 0.75))
    assert _channels(d) == {"Button 9": "-A1:2", "Button 1": "-A1:1", "Button 2": "-A1:3"}


def test_a_module_in_the_middle_of_a_path_raises_ahead_of_the_pick_refusal() -> None:
    d, dc, a1 = plc_di_design()
    button = d.device("S1", "DEMO-PB-NC")
    with pytest.raises(fr.AuthorError, match="middle of a path") as raised:
        fr.series(dc, a1, button.sw, wire=(BU, 0.75))
    assert "PLC_CHANNEL_NOT_FIXED" not in str(raised.value)


def test_the_whole_module_form_is_refused_and_its_fixed_twin_builds_the_list() -> None:
    d, dc, a1 = plc_di_design(4)
    with pytest.raises(fr.AuthorError, match="PLC_CHANNEL_NOT_FIXED"):
        _button(d, dc, a1, 1)
    fixed, dc2, a2 = plc_di_design(4)
    for number in range(1, 5):
        _button(fixed, dc2, getattr(a2, f"di_{number}"), number)
    assert _channels(fixed) == {f"Button {n}": f"-A1:{n}" for n in range(1, 5)}
