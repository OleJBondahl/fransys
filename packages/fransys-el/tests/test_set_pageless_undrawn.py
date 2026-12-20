"""A set whose symbols vanish for a non-spare reason leaves its nets undrawn, and CONNECTION_NOT_DRAWN says so (SET-PAGELESS-UNDRAWN).

The residual of EARTH-BOUNDARY-SET: a spare is listed and not drawn; any other vanished symbol is a conductor end no ink draws.
"""

from typing import Any

import fransys as fr
import pytest
from _drawn_built import built_of
from _factory import built as built_once
from fransys.colours import BU
from fransys_el import symbol_kit

from electrical_symbols import LIBRARY


@pytest.fixture(scope="module")
def lamp_drawn() -> Any:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    lamp = d.device("H1", "DEMO-LAMP-24")
    fr.series(x1[1].inner, lamp.lamp["1"], wire=(BU, 0.5))
    fr.series(x1[2].inner, lamp.lamp["2"], wire=(BU, 0.5))
    model = built_once(d).model
    with pytest.MonkeyPatch.context() as patch:
        return built_of(model, symbol_kit(model, LIBRARY), patch)


def test_a_clean_build_has_every_conductor_end_drawn(lamp_drawn: Any) -> None:
    assert lamp_drawn.count("CONNECTION_NOT_DRAWN") == 0


def test_the_symbols_of_a_set_vanishing_leave_its_nets_to_connection_not_drawn(lamp_drawn: Any) -> None:
    """Every page of the set loses its symbols and wires, though the model still holds the conductors: the ends are named."""
    pages = lamp_drawn.drawings
    planted = {page: lamp_drawn.patched(page, symbols=(), wires=())[page] for page in pages}
    assert lamp_drawn.count("CONNECTION_NOT_DRAWN", planted) > 0
