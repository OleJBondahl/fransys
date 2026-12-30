"""Field case: the printed PLC list names a channel's signal in datasheet words.
The bug: the list printed the enum value (`ai_current`, `di`), which is data, not what a datasheet reader expects.
Fixed by model-0206 (owner H1): `signal_word` gives DI, DO, AI (V), AI (mA), RTD and so on; an unused channel prints `spare`."""

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest

from fransys_model.derive import plc_channel_rows, plc_list_rows, signal_word
from fransys_model.elecdef import Signal
from fransys_model.vocab.tables import units


class _Card(NamedTuple):
    A1: fr.Device


@fr.unit("demo-card", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _card(d: fr.Design) -> _Card:
    return _Card(d.device("A1", "DEMO-PLC-DO-16", interface=True))


@fr.unit("demo-cabinet", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _cabinet(d: fr.Design) -> _Card:
    a1 = d.add(_card, "U2").A1
    fr.series(a1.do_1[1], d.device("X1", "DEMO-CONN-2P").x1[1], wire=("BK", 0.5))
    return _Card(a1)


@pytest.fixture(scope="module")
def built() -> fr.BuildResult:
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    d.device("A1", "DEMO-PLC-DIO-1")
    d.device("A2", "DEMO-PLC-AI-4")
    return fr.build(d)


def test_the_list_prints_the_signal_words(built: fr.BuildResult) -> None:
    cells = plc_list_rows(built.model, plc_channel_rows(built.model))
    assert {cell[2] for cell in cells} == {"DI", "DO", "AI (mA)"}


def test_a_channel_with_no_function_prints_spare(built: fr.BuildResult) -> None:
    rows = plc_channel_rows(built.model)
    assert {cells[3] for cells in plc_list_rows(built.model, rows)} == {"spare"}


def test_the_csv_data_keeps_the_enum_value(built: fr.BuildResult) -> None:
    assert {row.signal for row in plc_channel_rows(built.model)} == {
        Signal.DI,
        Signal.DO,
        Signal.AI_CURRENT,
    }


def test_every_signal_type_has_a_word(built: fr.BuildResult) -> None:
    assert {signal_word(built.model, s) for s in Signal} >= {
        "AI (V)",
        "AO (V)",
        "AO (mA)",
        "RTD",
        "DO (relay)",
    }


def test_a_consumer_word_reaches_the_plc_list(tmp_path: Path) -> None:
    path = tmp_path / "fransys.toml"
    path.write_text('[words]\nsignal_di = "Digital in"\nspare = "free"\n', encoding="utf-8")
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    d.device("A1", "DEMO-PLC-DIO-1")
    model = fr.build(d, settings=fr.settings(path)).model
    cells = plc_list_rows(model, plc_channel_rows(model))
    assert {cell[2] for cell in cells} == {"Digital in", "DO"}
    assert {cell[3] for cell in cells} == {"free"}
    assert signal_word(model, Signal.DI) == "Digital in"


def test_only_an_unwired_pin_prints_spare() -> None:
    """R7497: in a unit inside a unit, a pin wired above it is not spare though its far end is blank."""
    d = fr.design("demo_parts")
    cab = d.add(_cabinet, "U1")
    fr.series(cab.A1.do_2[2], d.device("S1", "DEMO-CONN-2P").x1[1], wire=("BK", 0.5))
    model = fr.build(d).model
    (card,) = (key for key, unit in units(model).items() if unit.parent is not None)
    assert [c[3] == "spare" for c in plc_list_rows(model, plc_channel_rows(model, unit=card, design=True)[:3])] == [False, False, True]
