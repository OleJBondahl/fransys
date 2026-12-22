"""Two units whose interface strips a design wires to each other, for the cases of a power wire no drawing set holds both ends of."""

from typing import NamedTuple

import fransys as fr


class Cross(NamedTuple):
    strip: fr.TerminalStrip


@fr.unit("demo-cross-src", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def cross_src(u: fr.Design) -> Cross:
    psu, lamp = u.device("T1", "DEMO-PSU-24"), u.device("H1", "DEMO-LAMP-24")
    x = u.terminal_strip("X1", "DEMO-TB-2.5", interface=True).run("G", 2)
    u.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    u.dc_supply("S", psu)
    for pole, end in (("+", 1), ("-", 2)):
        fr.series(getattr(psu.output, pole), lamp.lamp[end], wire=("RD", 0.5))
        fr.series(getattr(psu.output, pole), x[end].inner, wire=("RD", 0.5))
    return Cross(x)


@fr.unit("demo-cross-load", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def cross_load(u: fr.Design) -> Cross:
    lamps = u.device("H1", "DEMO-LAMP-24"), u.device("H2", "DEMO-LAMP-24")
    x = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True).run("G", 2)
    for lamp in lamps:
        for end in (1, 2):
            fr.series(x[end].inner, lamp.lamp[end], wire=("RD", 0.5))
    return Cross(x)
