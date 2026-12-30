"""Field case: two modules that join terminals 1-3 and 2-4 inside, in parallel on a signal, were refused.
A join inside a part draws no wire, also when a wire ends at one of its pins (R7553)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _connector_parts import LIBRARY
from _field_designs import assert_every_connection_drawn
from _model_build_cover import unit_document
from fransys.colours import BK, WH

_PACKAGE = "two_pair_parts"
_MODULE = """schema = 2
links = [
    { a = "resistor.1", b = "second.3", kind = "conductive" },
    { a = "resistor.2", b = "second.4", kind = "conductive" },
]
[part]
mpn = "FLD-RES-2PAIR"
manufacturer = "Demo"
description = "Resistor, two terminals per end"
category = "generic"
class_code = "R"
[[function]]
name = "resistor"
kind = "generic"
symbol = "resistor"
ports = [{ name = "1", role = "generic", symbol_port = "in" }, { name = "2", role = "generic", symbol_port = "out" }]
[[function]]
name = "second"
kind = "generic"
ports = [{ name = "3", role = "generic" }, { name = "4", role = "generic" }]
"""


class _Open(NamedTuple):
    pass


@pytest.fixture(scope="module")
def library(tmp_path_factory: pytest.TempPathFactory) -> Any:
    root = tmp_path_factory.mktemp("two_pair")
    (root / _PACKAGE / "parts").mkdir(parents=True)
    (root / _PACKAGE / "__init__.py").write_text("")
    (root / _PACKAGE / "library.toml").write_text(LIBRARY)
    (root / _PACKAGE / "parts" / "module.toml").write_text(_MODULE)
    return root


# from a supply and a relay contact; from a plug; from a plug with a wire beside the joint inside the first module
@pytest.mark.parametrize(("plug", "beside"), [(False, False), (True, False), (True, True)])
def test_two_parallel_modules_draw_every_connection(library: Any, plug: bool, beside: bool) -> None:  # noqa: FBT001
    @fr.unit("fld-two-pair", revision=1, interface_version=1, date="2026-12-30", text="t", by="X")
    def _unit(u: Any) -> _Open:
        psu = u.device("G1", "DEMO-PSU-24")
        ground = u.terminal_strip("X1", "DEMO-TB-2.5").run("GND", 6, bridged=True)
        r1, r2 = (u.device(name, "FLD-RES-2PAIR") for name in ("R1", "R2"))
        if plug:
            low = getattr(psu.output, "-")
            u.dc_supply("24VDC", psu.output, plus=getattr(psu.output, "+"), minus=low, names=("24V", "GND"))
            fr.series(low, ground, wire=(BK, 0.5))
            pins = u.device("XP1", "DEMO-CONN-4P", interface=True).x1
            fr.series(ground, pins[2], wire=(BK, 0.5))
            node, zero = pins[3], ground
        else:
            supply = u.dc_supply("24VDC", psu)
            relay = u.device("K1", "DEMO-RLY-2CO-24")
            fr.series(supply.minus, ground[1], wire=(BK, 0.5))
            fr.series(supply.plus, relay.co_1[11], wire=(BK, 0.5))
            node, zero = relay.co_1[14], ground[2]
        for module in (r1, r2):
            fr.series(node, module.resistor[1], wire=(WH, 0.25))
            fr.series(zero, module.resistor[2], wire=(BK, 0.25))
            node, zero = module.second[3], module.second[4]
        fr.series(node, u.device("A1", "DEMO-PLC-DI-2").di_1.terminals[0], wire=(WH, 0.25))
        if beside:
            fr.series(r1.resistor[1], r1.second[3], wire=(WH, 0.25))
        return _Open()

    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(library))
        design = fr.design("demo_parts", _PACKAGE)
        design.add(_unit, "U1")
        assert_every_connection_drawn(fr.build(design, unit_document("fld-two-pair")))
