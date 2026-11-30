"""The signal-type table: one row per `Signal`, as data (EL-3 C1).

`SIGNAL_TYPES[signal]` is a plain lookup: no default row and no `.get`. A signal type without a
row fails at import (`complete`). `derive.signal_kind` reads the two fields.
"""

from fransys_model.elecdef import Signal
from fransys_model.kernel import value

from .roles_types import complete


@value
class SignalRow:
    """What a `Signal` is: `output` for a PLC output channel, `analogue` for a value signal.

    Example: `SIGNAL_TYPES[Signal.RELAY]` is `output` and not `analogue`.
    """

    output: bool
    analogue: bool

    @property
    def digital_out(self) -> bool:
        """Whether the signal is a digital output: `DO` and `RELAY`."""
        return self.output and not self.analogue


# kinds.py: DI is digital in; DO and RELAY are digital out; the analogue inputs, RTD and TC are analogue in; the two analogue outputs are analogue out
_OUTPUT = (Signal.DO, Signal.RELAY, Signal.AO_CURRENT, Signal.AO_VOLTAGE)
_ANALOGUE = (Signal.AI_CURRENT, Signal.AI_VOLTAGE, Signal.RTD, Signal.TC, Signal.AO_CURRENT, Signal.AO_VOLTAGE)
SIGNAL_TYPES = complete(frozendict({s: SignalRow(output=s in _OUTPUT, analogue=s in _ANALOGUE) for s in Signal}), Signal)
