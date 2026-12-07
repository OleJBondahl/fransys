"""Field case: a main switch feeds a bus, and its neutral pole runs straight into a supply box.
The bug: the box stood the bus driver and a leg on one node, so the build raised BundleError "a driver and a leg on one node".
Fixed by layout-0341 (BUNDLE), a column that puts a bundle's driver and leg on one node leaves that box pin as a cross-link wire."""

from contextlib import nullcontext

import fransys as fr
import pytest
from _model_build_cover import cabinet_document, error_messages

from fransys_model.kernel import id_namespace

POWER = 2.5


def _design() -> tuple[fr.Design, fr.Draft]:
    d = fr.design("demo_parts", place="CAB")
    cab = d.location("CAB", "Cabinet")
    d.project(title="Bus", number="B-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-10-19", text="First issue", created="XX")
    with d.function("INC", "Incomer"):
        x0 = d.terminal_strip("X90", "DEMO-TB-2.5", 4, pe="DEMO-TB-PE-2.5")
        fr.earth(x0.run("PE", 1)[1])
        mains = d.ac_supply("400V", 230, x0[1], x0[2], x0[3], n=x0[4])
        q0 = d.device("Q90", "DEMO-ISO-4P")
        fr.series(mains, q0.main, wire=16)
        load = q0.main
        bus = d.ac_supply(
            "BUS",
            230,
            load["2"],
            load["4"],
            load["6"],
            n=load["8"],
            names=("1L1", "1L2", "1L3", "1N"),
        )
    with d.function("CTL", "Control supply"):
        f0, t0 = d.device("F90", "DEMO-MCB-C6"), d.device("T90", "DEMO-PSU-24")
        feed = d.terminal_strip("X91", "DEMO-TB-2.5").run("L1", bridged=True)  # L1 has three legs: a bridged run keeps -Q90's pin to two conductors
        fr.series(bus.L1, feed, f0.element, t0.input, bus.N, wire=POWER)
        d.dc_supply("24VDC", t0)
    for k in (1, 2):
        with d.function(f"M{k}", f"Feeder {k}"):
            f, q = d.device(f"F{k}1", "DEMO-MCB-3P"), d.device(f"Q{k}1", "DEMO-CTR-3P-NC")
            x = d.terminal_strip(f"X{k}", "DEMO-TB-2.5", 3, pe="DEMO-TB-PE-2.5")
            if k == 1:
                fr.series(bus, f.element, q.main, x, wire=POWER)
                continue
            fr.series(feed, f.element.pole(1), q.main.pole(1), x[1], wire=POWER)
            for pole, rail in ((2, bus.L2), (3, bus.L3)):
                fr.series(rail, f.element.pole(pole), q.main.pole(pole), x[pole], wire=POWER)
    return d, cabinet_document(cab)


def test_the_build_has_no_error_finding() -> None:
    assert error_messages(fr.build(*_design())) == []


def _cnd(salt: str) -> int:
    with id_namespace(salt) if salt else nullcontext():
        return sum(f.code == "CONNECTION_NOT_DRAWN" for f in fr.build(*_design()).findings)


@pytest.mark.parametrize("salt", ["", "e", "l", "n", "r"])
def test_the_neutral_crossing_is_drawn_or_stood_for_by_a_reference_pair_with_leads(salt: str) -> None:
    assert _cnd(salt) == 0
