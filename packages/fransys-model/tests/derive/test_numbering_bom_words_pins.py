"""Pins on numbering pins, PLC words and bom lines that mutation re-measure 2026-12-16 found loose (R5393).

Each assertion is an exact printed word, JSON byte or row; the demo parts are the only design used.
"""

import json
from dataclasses import replace
from typing import Any, cast

import fransys as fr
import pytest
from _factory import built

from fransys_model import derive
from fransys_model.derive import numbering_pins as np_
from fransys_model.derive.numbering_moves import designation_moves, gone_or_moved
from fransys_model.derive.rows_baseline import NumberingItem, NumberingPins, NumberingRetired
from fransys_model.derive.rows_numbering import PinPosition
from fransys_model.derive.rows_plc import PlcChannelRow
from fransys_model.elecdef import Signal
from fransys_model.kernel import Origin, SchemaError, SchemaVersionError, evolve, make_id
from fransys_model.layout.house_text import Words
from fransys_model.layout.tables import layout_of
from fransys_model.vocab.core import Function, Terminal


def _model():
    return built(fr.design("demo_parts")).model


def _item(key, text="K1", scope=None, code=None, *, authored=False):
    return NumberingItem(key=key, scope=scope, code=code, text=text, authored=authored)


# --- numbering_moves ---------------------------------------------------------------------------


def test_gone_or_moved_orders_by_scope_then_code_then_text_with_none_last() -> None:
    source = NumberingPins(
        items=(
            _item(("a",), "T5", None, None),
            _item(("b",), "T4", ("s",), None),
            _item(("c",), "T3", ("s",), "Q"),
            _item(("d",), "T2", ("s",), "K"),
            _item(("e",), "T1", ("r",), "K"),
        ),
        retired=(NumberingRetired(scope=("s",), code="K", text="T0"),),
    )
    got = gone_or_moved(source, [])
    assert [(r.scope, r.code, r.text) for r in got] == [
        (("r",), "K", "T1"),
        (("s",), "K", "T0"),
        (("s",), "K", "T2"),
        (("s",), "Q", "T3"),
        (("s",), None, "T4"),
        (None, None, "T5"),
    ]


def test_gone_or_moved_keeps_a_pin_that_is_in_place_and_retires_a_moved_one() -> None:
    source = NumberingPins(items=(_item(("a",), "T1", ("s",), "K"), _item(("b",), "T2", ("s",), "K")), retired=())
    current = [PinPosition(key=("a",), scope=("s",), code="K"), PinPosition(key=("b",), scope=("s",), code="Q")]
    assert gone_or_moved(source, current) == (NumberingRetired(scope=("s",), code="K", text="T2"),)


def test_designation_moves_lists_only_matched_changed_texts_sorted_by_key() -> None:
    source = NumberingPins(
        items=(
            _item(("z",), "A1", ("s",), "K"),
            _item(("b",), "B1", ("s",), "K"),
            _item(("c",), "C1", ("s",), "K"),
            _item(("d",), "D1", ("s",), "K"),
        ),
        retired=(),
    )
    current = NumberingPins(
        items=(
            _item(("z",), "A2", ("s",), "K"),
            _item(("b",), "B2", ("s",), "K"),
            _item(("c",), "C1", ("s",), "K"),
            _item(("d",), "D2", ("t",), "K"),
        ),
        retired=(),
    )
    got = designation_moves(source, current)
    assert [(m.key, m.old_text, m.new_text) for m in got] == [(("b",), "B1", "B2"), (("z",), "A1", "A2")]


# --- numbering_pins codec ----------------------------------------------------------------------


def _pins() -> NumberingPins:
    return NumberingPins(
        items=(_item(("u", "k"), "K1", ("u", "b"), "K", authored=True), _item(("x",), "P2", None, None)),
        retired=(NumberingRetired(scope=("u", "b"), code="K", text="K0"), NumberingRetired(scope=None, code=None, text="Z")),
    )


def test_dumps_is_the_canonical_json_with_a_trailing_newline() -> None:
    text = np_.dumps(_pins())
    assert text.endswith("}\n")
    assert not text.endswith("\n\n")
    assert json.loads(text) == {
        "numbering_version": 1,
        "items": [
            {"key": ["u", "k"], "scope": ["u", "b"], "code": "K", "text": "K1", "authored": True},
            {"key": ["x"], "scope": None, "code": None, "text": "P2", "authored": False},
        ],
        "retired": [
            {"scope": ["u", "b"], "code": "K", "text": "K0"},
            {"scope": None, "code": None, "text": "Z"},
        ],
    }


def test_loads_reads_back_what_dumps_wrote() -> None:
    assert np_.loads(np_.dumps(_pins())) == _pins()


@pytest.mark.parametrize(
    "text",
    [
        '{"items": [], "retired": []}',
        '{"numbering_version": "1", "items": [], "retired": []}',
        '{"numbering_version": true, "items": [], "retired": []}',
        '{"numbering_version": 1, "items": {}, "retired": []}',
        '{"numbering_version": 1, "items": [], "retired": {}}',
        '{"numbering_version": 1, "items": [1], "retired": []}',
        '{"numbering_version": 1, "items": [], "retired": [1]}',
        '{"numbering_version": 1, "items": [{"key": null, "scope": null, "code": null, "text": "a", "authored": false}], "retired": []}',
        '{"numbering_version": 1, "items": [{"key": 5, "scope": null, "code": null, "text": "a", "authored": false}], "retired": []}',
    ],
)
def test_loads_refuses_a_malformed_envelope_or_entry(text: str) -> None:
    with pytest.raises(SchemaError):
        np_.loads(text)


def test_loads_refuses_another_version_with_both_numbers() -> None:
    with pytest.raises(SchemaVersionError) as caught:
        np_.loads('{"numbering_version": 2, "items": [], "retired": []}')
    assert caught.value.expected == 1
    assert caught.value.actual == 2
    assert "numbering_version 2 is not known" in str(caught.value)
    assert "reads only 1" in str(caught.value)


def test_loads_message_for_a_non_int_version_and_a_non_mapping() -> None:
    with pytest.raises(SchemaError, match="`numbering_version` is missing or not an int"):
        np_.loads('{"numbering_version": null, "items": [], "retired": []}')
    with pytest.raises(SchemaError, match="not a mapping"):
        np_.loads("[]")
    with pytest.raises(SchemaError, match="not an array"):
        np_.loads('{"numbering_version": 1, "items": 3, "retired": []}')
    with pytest.raises(SchemaError, match="has no key"):
        np_.loads('{"numbering_version": 1, "items": [{"key": null, "scope": null, "code": null, "text": "a", "authored": false}], "retired": []}')


def test_loads_keeps_none_scope_and_code_as_none() -> None:
    got = np_.loads(np_.dumps(_pins()))
    assert got.items[1].scope is None
    assert got.items[1].code is None
    assert got.retired[1].scope is None
    assert got.items[0].key == ("u", "k")
    assert isinstance(got.items[0].key, tuple)


# --- plc_words ---------------------------------------------------------------------------------

_SIGNAL_KEYS = {
    Signal.DI: "signal_di",
    Signal.DO: "signal_do",
    Signal.AI_CURRENT: "signal_ai_ma",
    Signal.AI_VOLTAGE: "signal_ai_v",
    Signal.AO_CURRENT: "signal_ao_ma",
    Signal.AO_VOLTAGE: "signal_ao_v",
    Signal.RTD: "signal_rtd",
    Signal.TC: "signal_tc",
    Signal.RELAY: "signal_relay_do",
}


def _marked(model):
    old = next(iter(layout_of(model, Words).values()))
    table = {**old.words, **{key: f"<{key}>" for key in _SIGNAL_KEYS.values()}, "spare": "<spare>"}
    new = replace(old, words=frozendict(table))
    return evolve(model, put=(new,), remove=(old.id,), origin=Origin(file="t", line=0, note="t"))


def test_the_default_signal_words() -> None:
    model = _model()
    assert [derive.signal_word(model, s) for s in _SIGNAL_KEYS] == [
        "DI",
        "DO",
        "AI (mA)",
        "AI (V)",
        "AO (mA)",
        "AO (V)",
        "RTD",
        "TC",
        "DO (relay)",
    ]


def test_each_signal_reads_its_own_words_key() -> None:
    model = _marked(_model())
    for signal, key in _SIGNAL_KEYS.items():
        assert derive.signal_word(model, signal) == f"<{key}>"


def _channel(**over):
    base = {
        "channel": make_id(Function, ("c",)),
        "port": make_id(Terminal, ("p",)),
        "pin": "-A1:1",
        "channel_name": "I0",
        "signal": Signal.DI,
        "wired_to": None,
        "field_device": None,
        "field_device_designation": None,
        "signal_name": None,
        "description": None,
    }
    return PlcChannelRow(**cast("dict[str, Any]", {**base, **over}))


def test_plc_cells_follow_the_plc_columns_and_print_the_signal_as_its_word() -> None:
    model = _marked(_model())
    columns = derive.list_columns(model, "plc")
    row = _channel(signal=Signal.AI_VOLTAGE, wired_to="-X1:1", signal_name="level", description="tank", field_device=make_id(Function, ("f",)))
    (cells,) = derive.plc_list_rows(model, [row])
    by_column = dict(zip(columns, cells, strict=True))
    assert by_column == {
        "pin": "-A1:1",
        "channel_name": "I0",
        "signal": "<signal_ai_v>",
        "wired_to": "-X1:1",
        "signal_name": "level",
        "description": "tank",
    }


def test_a_channel_bound_to_nothing_prints_the_spare_word_for_its_signal_name() -> None:
    model = _marked(_model())
    columns = derive.list_columns(model, "plc")
    (cells,) = derive.plc_list_rows(model, [_channel()])
    assert dict(zip(columns, cells, strict=True))["signal_name"] == "<spare>"
    assert dict(zip(columns, cells, strict=True))["wired_to"] is None


@pytest.mark.parametrize(
    "over",
    [
        {"field_device": make_id(Function, ("f",))},
        {"wired_to": "-X1:1"},
        {"signal_name": "named"},
    ],
)
def test_one_binding_of_any_kind_stops_a_channel_being_spare(over: dict[str, object]) -> None:
    model = _marked(_model())
    columns = derive.list_columns(model, "plc")
    (cells,) = derive.plc_list_rows(model, [_channel(**over)])
    assert dict(zip(columns, cells, strict=True))["signal_name"] != "<spare>"


def test_plc_list_rows_keeps_row_order_and_returns_a_tuple_of_tuples() -> None:
    model = _model()
    rows = derive.plc_list_rows(model, [_channel(pin="-A1:2"), _channel(pin="-A1:1")])
    assert isinstance(rows, tuple)
    assert all(isinstance(r, tuple) for r in rows)
    pin = derive.list_columns(model, "plc").index("pin")
    assert [r[pin] for r in rows] == ["-A1:2", "-A1:1"]
    assert derive.plc_list_rows(model, []) == ()
