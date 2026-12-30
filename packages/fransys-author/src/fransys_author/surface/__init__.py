"""The engineer surface over the author engine.

Its names stay off `fransys_author.__all__` until the facade swap.
"""

from fransys_author.design import Scope
from fransys_author.handles import Item, Location, Terminal, TerminalBlock
from fransys_author.wiring import BUSBAR

from ._added import added_unit
from ._cable import Cable, covered_id
from ._device import Device, TypedDevice, TypedFn
from ._handles import Fn
from ._layout import Layout
from ._removed import refuse
from ._rows import (
    AC_CONTROL,
    AC_L1,
    AC_L2,
    AC_L3,
    AC_N,
    DC_CONTROL,
    DC_GROUND,
    DC_SIGNAL,
    DC_SUPPLY,
)
from ._signals import AI, AO, CONTROL, DI, DO, GENERIC, SIGNAL
from ._strip import Run, TerminalStrip
from ._supplies import AcSupply, DcSupply, SupplyRail
from ._throws import Throw
from ._units import UnitDef, unit
from ._verbs import earth, interlock, layout, mate, pair, parallel, series
from .design import Design, design

__all__ = [
    "AC_CONTROL",
    "AC_L1",
    "AC_L2",
    "AC_L3",
    "AC_N",
    "AI",
    "AO",
    "BUSBAR",
    "CONTROL",
    "DC_CONTROL",
    "DC_GROUND",
    "DC_SIGNAL",
    "DC_SUPPLY",
    "DI",
    "DO",
    "GENERIC",
    "SIGNAL",
    "AcSupply",
    "Cable",
    "DcSupply",
    "Design",
    "Device",
    "Fn",
    "Item",
    "Layout",
    "Location",
    "Run",
    "Scope",
    "SupplyRail",
    "Terminal",
    "TerminalBlock",
    "TerminalStrip",
    "Throw",
    "TypedDevice",
    "TypedFn",
    "UnitDef",
    "added_unit",
    "covered_id",
    "design",
    "earth",
    "interlock",
    "layout",
    "mate",
    "pair",
    "parallel",
    "refuse",
    "series",
    "unit",
]
