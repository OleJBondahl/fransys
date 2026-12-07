"""Short names for the PLC signal types a block asks for (EA).

Current loops only (4-20 mA); the voltage, RTD and relay types have no short name.
`PE` and `POWER` have none: `fr.earth` and the supplies own those nets.
"""

from typing import Final

from fransys_model.elecdef import Signal
from fransys_model.vocab import NetClass

DI: Final = Signal.DI
DO: Final = Signal.DO
AI: Final = Signal.AI_CURRENT
AO: Final = Signal.AO_CURRENT

CONTROL: Final = NetClass.CONTROL
SIGNAL: Final = NetClass.SIGNAL
GENERIC: Final = NetClass.GENERIC
