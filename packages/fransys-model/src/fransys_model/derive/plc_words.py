"""The words a printed PLC list uses for a channel's signal and for a channel with no function.

Both come from the model's `[words]` record (`signal_*` keys and `spare`).

Reached as `derive.signal_word` and `derive.plc_list_rows` (model-0206). The CSV keeps the
enum value, because it is data; every page that prints a signal kind calls `signal_word`.
"""

lazy from collections.abc import Iterable

from fransys_model.elecdef import Signal
lazy from fransys_model.kernel import Model

from .facts.house_settings import word
lazy from .columns import list_columns
lazy from .rows_plc import PlcChannelRow

__all__ = ["plc_list_rows", "signal_word"]

_KEYS = {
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


def signal_word(model: Model, signal: Signal) -> str:
    """The word `[words]` gives `signal`.

    Our defaults are `DI`, `DO`, `AI (V)`, `AI (mA)`, `AO (V)`, `AO (mA)`, `RTD`, `TC` and `DO (relay)`.
    """
    return word(model, _KEYS[signal])


def plc_list_rows(
    model: Model,
    rows: Iterable[PlcChannelRow],
) -> tuple[tuple[str | None, ...], ...]:
    """One `plc` column line per row for a printed list: the signal as its word.

    A channel bound to no field device, wired to nothing and named by none prints the `spare` word for its
    signal name. The cells follow the `plc` columns' order.
    """
    return tuple(_plc_cells(model, row) for row in rows)


def _plc_cells(model: Model, row: PlcChannelRow) -> tuple[str | None, ...]:
    spare = row.field_device is None and row.wired_to is None and row.signal_name is None
    cells: dict[str, str | None] = {
        "pin": row.pin,
        "channel_name": row.channel_name,
        "signal": signal_word(model, row.signal),
        "wired_to": row.wired_to,
        "signal_name": word(model, "spare") if spare else row.signal_name,
        "description": row.description,
    }
    return tuple(cells[column] for column in list_columns(model, "plc"))
