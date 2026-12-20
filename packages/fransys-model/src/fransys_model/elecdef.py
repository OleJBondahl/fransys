"""Door to the family library `elecdef` (spec LIB-ADOPT R1): the names a reader needs.

`At`, `Quantity`, `Range`, `Rating`, `Role` and `Unit` carry the figures of a part file (a
rating, a coil window, a breaking capacity); `Current` is the AC/DC condition of a figure and `Utilisation` its use category (AC-15);
`Signal` and `OutputKind` type a signal function (decision R3837).
"""

from elecdef import At, Block, CircuitBreaker, Connection, Fuse, Quantity, Range, Rating, Role, Unit
from elecdef.cable import core_colour
from elecdef.connector import Connector
from elecdef.terminals import Link, LinkKind, Side, Terminal, TerminalRole, pair_poles, poles, throws
from elecdef.vocab import Colour, ConductorMark, ContactForm, Current, Gender, OutputKind, Signal, Utilisation

__all__ = [
    "At",
    "Block",
    "CircuitBreaker",
    "Colour",
    "ConductorMark",
    "Connection",
    "Connector",
    "ContactForm",
    "Current",
    "Fuse",
    "Gender",
    "Link",
    "LinkKind",
    "OutputKind",
    "Quantity",
    "Range",
    "Rating",
    "Role",
    "Side",
    "Signal",
    "Terminal",
    "TerminalRole",
    "Unit",
    "Utilisation",
    "core_colour",
    "pair_poles",
    "poles",
    "throws",
]
