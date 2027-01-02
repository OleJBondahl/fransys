# Precious Plastic injection machine, electric schematic: the authoring script.
#
# A faithful Fransys rebuild of the published sheet (CC BY-SA 4.0, Stichting One Army); TRACE.md
# maps every element of the sheet to a call below, GAPS.md lists what the rebuild adds or cuts.
# The electric box is one unit with two interface strips: X1 takes the mains, X2 joins the
# machine side (four heating elements, two thermocouples). The consumer design wires the mains
# breaker, the heaters and the thermocouples to them.
#
# Wire colours follow the repo rule: L BN, N BU; the SSR drive and thermocouple wires are WH.

import sys
from pathlib import Path
from typing import NamedTuple

import fransys as fr
from fransys.colours import BN, BU, WH

import parts_typed as P


class BoxPoints(NamedTuple):
    L: fr.Run
    N: fr.Run
    HE1_P: fr.Run
    HE1_M: fr.Run
    HE2_P: fr.Run
    HE2_M: fr.Run
    TC1_P: fr.Run
    TC1_M: fr.Run
    TC2_P: fr.Run
    TC2_M: fr.Run


def zone(u, n, name, *, switched, neutral, live, he_m, tc_p, tc_m):
    """Author one control zone: controller `n`, its SSR, the heater and thermocouple ends.

    `switched` and `neutral` are the controller's supply terminals, `live` the SSR's mains
    terminal, `he_m`, `tc_p` and `tc_m` the X2 terminals of the zone.
    """
    with u.group(f"Z{n}", f"Zone {n}, {name}"):
        a = u.device(f"A{n}", P.REX_C100FK02_V_AN, name=f"ctrl_{name}")
        k = u.device(f"K{n}", P.SSR_40DA, name=f"ssr_{name}")
        fr.series(neutral, a.power[1], wire=(BU, 1.5))
        fr.series(switched, a.power[2], wire=(BN, 1.5))
        fr.series(a.ssr_drive[4], k.input[3], wire=(WH, 0.5))  # controller 4 (+) to SSR input 3 (+)
        fr.series(a.ssr_drive[5], k.input[4], wire=(WH, 0.5))  # controller 5 (-) to SSR input 4 (-)
        fr.series(live, k.output[1], wire=(BN, 1.5))
        fr.series(k.output[2], he_m, wire=(BN, 1.5))
        fr.series(a.tc_in[10], tc_p, wire=(WH, 0.5))  # thermocouple + side is the first port
        fr.series(a.tc_in[9], tc_m, wire=(WH, 0.5))


@fr.unit(
    "injection-box",
    revision=3,
    interface_version=2,
    date="2027-01-02",
    text="Re-release on Fransys v0.29.0: a terminal strip made in a group prints with its function, such as =PWR-X1; no part, wire or terminal changed",
    by="PP",
    title="Injection machine electric box",
    number="PP-INJ-BOX-1",
    history=[
        {
            "revision": 1,
            "date": "2026-12-03",
            "text": "First issue, rebuilt from the published schematic",
            "created": "PP",
        },
        {
            "revision": 2,
            "date": "2026-12-07",
            "text": "Re-release on Fransys v0.23.63; the design is unchanged (R4705).",
            "created": "PP",
        },
        {
            "revision": 3,
            "date": "2027-01-02",
            "text": "Re-release on Fransys v0.29.0: a terminal strip made in a group prints with its function, such as =PWR-X1; no part, wire or terminal changed",
            "created": "PP",
        },
    ],
)
def box(u):
    """The electric box: mains in, rocker switch, two PID controllers with their SSRs."""
    with u.group("PWR", "Power distribution"):
        # X1 takes the mains; X3 distributes it. The sheet has no PE: the box has none.
        x1 = u.terminal_strip("X1", P.P_2002_1201, interface=True)
        in_l, in_n = x1.run("L", 1), x1.run("N", 1)
        x3 = u.terminal_strip("X3", P.P_2002_1201)
        # L: feed, switch, two SSR outputs. N: feed, two controllers, two heater ends.
        # SW: the switch's output, to the two controllers.
        l_rail, n_rail = x3.run("L", 4, bridged=True), x3.run("N", 5, bridged=True)
        sw_rail = x3.run("SW", 3, bridged=True)
        fr.series(in_l[1], l_rail[1], wire=(BN, 1.5))
        fr.series(in_n[1], n_rail[1], wire=(BU, 1.5))
        s1 = u.device("S1", P.P_1801_1102)
        fr.series(l_rail[2], s1.sw[1], wire=(BN, 1.5))
        fr.series(s1.sw[2], sw_rail[1], wire=(BN, 1.5))

        x2 = u.terminal_strip("X2", P.P_2002_1201, interface=True)
        he1_p, he1_m = x2.run("HE1+", 3, bridged=True), x2.run("HE1-", 3, bridged=True)
        he2_p, he2_m = x2.run("HE2+", 1), x2.run("HE2-", 1)
        tc1_p, tc1_m, tc2_p, tc2_m = (x2.run(kind, 1) for kind in ("TC1+", "TC1-", "TC2+", "TC2-"))
        fr.series(n_rail[4], he1_p[1], wire=(BU, 1.5))
        fr.series(n_rail[5], he2_p[1], wire=(BU, 1.5))

    zone(
        u, 1, "general",
        switched=sw_rail[2], neutral=n_rail[2], live=l_rail[3],
        he_m=he1_m[1], tc_p=tc1_p[1], tc_m=tc1_m[1],
    )  # fmt: skip
    zone(
        u, 2, "nozzle",
        switched=sw_rail[3], neutral=n_rail[3], live=l_rail[4],
        he_m=he2_m[1], tc_p=tc2_p[1], tc_m=tc2_m[1],
    )  # fmt: skip
    return BoxPoints(in_l, in_n, he1_p, he1_m, he2_p, he2_m, tc1_p, tc1_m, tc2_p, tc2_m)


d = fr.design(P, location="MACH")
d.location("MACH", "Machine")
ext = d.location("EXT", "Mains outlet")
d.project(
    title="Precious Plastic injection, electric",
    number="PP-INJ-1",
    customer="Open hardware (Precious Plastic)",
    revision=2,
    author="fransys-examples",
)
d.revision(
    1, date="2026-12-03", text="First issue, rebuilt from the published schematic", created="PP"
)
d.revision(
    2,
    date="2027-01-02",
    text="References now name the function: -U1-X1 is =PWR-U1-X1, -U1-X2 is =PWR-U1-X2, -U1-X3 is =PWR-U1-X3, -X0 is =SUP+EXT-X0 (Fransys 0.29.0)",
    created="PP",
)

injection_box = d.add(box, "U1", location=None)

# -- the machine side and the supply, outside the box --------------------------------------
with d.group("SUP", "Mains supply") as supply:
    x0 = d.terminal_strip(
        "X0", P.P_2002_1201, external=True, location=ext
    )  # the upstream outlet, by others
    up_l, up_n = x0.run("L", 1), x0.run("N", 1)
    d.ac_supply("mains", 230, up_l[1], n=up_n[1])
    f1 = d.device("F1", P.P_5SY6506_7, location=ext)
    fr.series(up_l[1], f1.pole[1], wire=(BN, 1.5))
    fr.series(up_n[1], getattr(f1.pole, "3 N"), wire=(BU, 1.5))
    fr.series(f1.pole[2], injection_box.L[1], wire=(BN, 1.5))
    fr.series(getattr(f1.pole, "N 4"), injection_box.N[1], wire=(BU, 1.5))

ZONES = (
    (
        1,
        "General",
        3,
        injection_box.HE1_P,
        injection_box.HE1_M,
        injection_box.TC1_P,
        injection_box.TC1_M,
    ),
    (
        2,
        "Nozzle",
        1,
        injection_box.HE2_P,
        injection_box.HE2_M,
        injection_box.TC2_P,
        injection_box.TC2_M,
    ),
)
heater_no = 0
zones = []
for n, name, count, he_p, he_m, tc_p, tc_m in ZONES:
    with d.group(f"H{n}", f"Zone {n}, {name}, heating and measuring") as zone_group:
        for point in range(1, count + 1):
            heater_no += 1
            heater = d.device(f"E{heater_no}", P.a12022000ux0095)
            lead = d.cable(f"W{heater_no}", P.P_2x1_5_heater_lead, length_m=2)
            lead.core(1, he_p[point], heater.heater[1])
            lead.core(2, he_m[point], heater.heater[2])
        sensor = d.device(f"B{n}", P.a18111600ux0387)
        lead = d.cable(f"W{4 + n}", P.P_2x0_5_thermocouple_lead, length_m=2)
        lead.core(1, tc_p[1], sensor.sig[1])
        lead.core(2, tc_m[1], sensor.sig[2])
    zones.append(zone_group)

# The groups are drawn supply first, then each zone.
fr.layout.order(supply, *zones)

HERE = Path(__file__).parent
LOGO = HERE.parent / "assets" / "fransys-mark.svg"
CABINET_PAGES = (
    fr.PageKind.COVER,
    fr.PageKind.SCHEMATIC,
    fr.PageKind.NOTES,
    fr.PageKind.PAGE_INDEX,
    fr.PageKind.PLC_LIST,
    fr.PageKind.TERMINAL_LIST,
    fr.PageKind.CONNECTOR_LIST,
    fr.PageKind.PARTS_LIST,
)
SYSTEM_PAGES = (
    fr.PageKind.COVER,
    fr.PageKind.BLOCK_DIAGRAM,
    fr.PageKind.SCHEMATIC,
    fr.PageKind.HARNESS_DRAWING,
    fr.PageKind.NOTES,
    fr.PageKind.PAGE_INDEX,
    fr.PageKind.CABLE_LIST,
    fr.PageKind.CORE_LIST,
    fr.PageKind.PARTS_LIST,
)
documents = (
    fr.document(
        "injection-box", "injection-box", pages=CABINET_PAGES, cover=HERE / "box.md", logo=LOGO
    ),
    fr.document("system", None, pages=SYSTEM_PAGES, cover=HERE / "system.md", logo=LOGO),
)


def main(argv: list[str]) -> None:
    """Check the model, write the two folders, and with `--release` freeze the unit."""
    built = fr.build(d, *documents)
    errors = [f for f in fr.check(built) if f.severity is fr.Severity.ERROR]
    if errors:
        raise SystemExit("\n".join(f"{f.code}: {f.message}" for f in errors))
    out = HERE / "out"
    fr.write(built, out_dir=out / "box", unit="injection-box")
    fr.write(built, out_dir=out / "all", intermediates=HERE / ".fransys/intermediates")
    if "--release" in argv:
        fr.release(built, Path("releases"), unit="injection-box")


if __name__ == "__main__":
    main(sys.argv[1:])
