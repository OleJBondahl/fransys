"""Field case: an analogue input channel with an engineering range (0 to 100 % over 4 to 20 mA) written on its request.
The bug: 0.22 dropped `.scale`, so the Wago rack XML lost the channel's Unit and ScalingOperator that 0.21.2 wrote.
Fixed by model-0425, `.scale(unit, raw=, eng=)` returns and the rack XML is byte-identical to 0.21.2."""

from typing import TYPE_CHECKING

import fransys as fr
import pytest
from fransys.colours import BK

from fransys_model.kernel import SchemaError

if TYPE_CHECKING:
    from pathlib import Path


def _build(raw: tuple[int, int], eng: tuple[str, str]) -> fr.BuildResult:
    d = fr.design("demo_parts")
    rack = d.rack("U1")
    ai = d.device("A2", "DEMO-PLC-AI-4", parent=rack)
    sensor = d.device("M1", "DEMO-RLY-2CO-24")
    fr.series(sensor.co_1[14], ai.ai_1[1], wire=(BK, 1.0))
    fr.series(sensor.co_1[11], ai.ai_1[2], wire=(BK, 1.0))
    sensor.co_1.plc(fr.AI, "level").scale(fr.elecdef.Unit.PCT, raw=raw, eng=eng)
    return fr.build(d)


def _rack_xml(result: fr.BuildResult, into: Path) -> str:
    (xml,) = (p for p in fr.write(result, into) if p.name.endswith(".xml") and "wago" in p.name)
    return xml.read_text(encoding="utf-8")


def test_the_range_written_on_the_request_is_in_the_rack_xml(tmp_path: Path) -> None:
    text = _rack_xml(_build((4, 20), ("0", "100")), tmp_path)
    assert 'Unit="%"' in text
    assert 'InValue="4"' in text
    assert 'OutValue="100"' in text


def test_a_reversed_range_is_written_as_written(tmp_path: Path) -> None:
    text = _rack_xml(_build((20, 4), ("100", "0")), tmp_path)
    assert 'InValue="20" OutValue="100"' in text
    assert 'InValue="4" OutValue="0"' in text


def test_an_equal_raw_range_stops_the_wago_export(tmp_path: Path) -> None:
    result = _build((4, 4), ("0", "100"))
    with pytest.raises(SchemaError, match="two different values"):
        fr.write(result, tmp_path)
