"""The sizes Fransys handles (R7011, R7096, R7135): the one home of every declared limit."""

from typing import Final, NamedTuple


class Limits(NamedTuple):
    """The largest size of each thing; one beyond it is refused."""

    name: int = 24
    designation: int = 60
    unit_levels: int = 4
    pins: int = 200
    strip_terminals: int = 300
    pin_conductors: int = 24
    parallel_members: int = 24
    cable_cores: int = 100


LIMITS: Final = Limits()
