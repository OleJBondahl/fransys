"""Field case (KI-739): three starter outputs on one DO16 card and six valve coils on a second build with no ERROR.
With two cards the node conflict (R418) leaves two legs of one net on the driver node; they were two cross links of one name,
so the cut planned two tags per page cut and stage 8a raised `the end names no pin`."""

from contextlib import contextmanager
from itertools import count
from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _factory import folded, salted
from _model_build_cover import unit_document
from fransys.colours import BU

from fransys_model.kernel import Severity

if TYPE_CHECKING:
    from collections.abc import Generator

SALTS = ("-", "a", "b", "c", "d", "e")
_W = (BU, 0.5)


class _Io(NamedTuple):
    pass


def _skid_body(d: Any, *, hide: bool) -> _Io:  # noqa: PLR0915  one linear repro shape
    rack = d.rack("R1")
    order: list[Any] = []
    di_ch = count(1)
    do_ch = (count(1), count(1))

    @contextmanager
    def group(tag: str, name: str) -> Generator[None]:
        with d.group(tag, name) as g:
            yield
        order.append(g)

    with d.group("MDI", "Digital inputs"):
        di = d.device("A11", "DEMO-PLC-DI-16", parent=rack)
    with d.group("MDO", "Digital outputs"):
        do = [d.device(f"A{k + 2}", "DEMO-PLC-DO-16", parent=rack) for k in (1, 2)]
    with group("G1", "Mains input"):
        xl = d.terminal_strip("XL", "DEMO-TB-2.5")
        runs = [xl.run(p, 8, bridged=True) for p in ("L1", "L2", "L3")]
        nrun = xl.run("N", 8, bridged=True)
    with group("G2", "24 V supply"):
        f1 = d.device("F1", "DEMO-MCB-2P")
        psu = d.device("T1", "DEMO-PSU-24")
        dc = d.dc_supply("S", psu)
        x24 = d.terminal_strip("X24", "DEMO-TB-FUSE-2.5", 29, bridged=True)
        x0 = d.terminal_strip("X1", "DEMO-TB-2.5", 29, bridged=True)
        fr.series(runs[0][6].outer, f1.main[1], wire=(BU, 2.5))
        fr.series(f1.main[2], psu.input.L, wire=(BU, 2.5))
        fr.series(nrun[6].outer, f1.main[3], wire=(BU, 2.5))
        fr.series(f1.main[4], psu.input.N, wire=(BU, 2.5))
        fr.series(dc.plus, x24[1].inner, wire=_W)
    qs, ovs = [], []
    for k in (1, 2):
        with group(f"PU{k}", f"Pump {k}"):
            q = d.device(f"QP{k}", "DEMO-CTR-3P-NC")
            f = d.device(f"FP{k}", "DEMO-MCB-3P")
            o = d.device(f"OP{k}", "DEMO-OVERLOAD-3P")
            m = d.device(f"MP{k}", "DEMO-MOTOR-4KW")
            w = d.cable(f"WP{k}", "DEMO-CBL-4G1.5", length_m=10)
            for n, pin in enumerate("UVW", 1):
                w.core(n, o.main[2 * n], getattr(m.motor, pin))
        qs.append(q)
        ovs.append(o)
    with group("FA", "Fan"):
        q = d.device("QF", "DEMO-CTR-3P-NC")
        fr.series(tuple(r[4].outer for r in runs), f.element, q.main, tuple(getattr(m.motor, p) for p in "UVW"), wire=(BU, 2.5))
    qs.append(q)
    ovs.append(None)
    for k in (1, 2, 3):
        with group(f"SC{k}", f"Starter control {k}"):
            sel = d.device(f"KM{k}", "DEMO-SEL-3P-24")
            s = d.device(f"SS{k}", "DEMO-PB-NO")
            fe = [x24[17 + 3 * (k - 1) + j].outer for j in range(3)]
            re = [x0[17 + 2 * (k - 1) + j].outer for j in range(2)]
            fr.series(fe[0], qs[k - 1].coil, sel.co[12], sel.co[11], s.sw, re[0], wire=_W)
            fr.series(s.sw.A, getattr(do[0], f"do_{next(do_ch[0])}"), wire=_W)
            fr.series(fe[2], qs[k - 1].aux_nc, getattr(di, f"di_{next(di_ch)}"), wire=_W)
            if ovs[k - 1] is not None:
                fr.series(x24[19 + 3 * (k - 1)].inner, ovs[k - 1].aux, getattr(di, f"di_{next(di_ch)}"), wire=_W)
    with group("VR", "Valve relays"):
        zero = d.terminal_strip("XV", "DEMO-TB-2.5", 8).run("0V", 8, bridged=True, rail=fr.M)
        fr.series(dc.minus, zero[1].inner, wire=_W)
        for k in range(1, 7):
            r = d.device(f"KV{k}", "DEMO-RLY-4CO-24")
            fr.series(getattr(do[1], f"do_{next(do_ch[1])}"), r.coil, zero[k + 1].outer, wire=_W)
    with group("PLC", "Controller"):
        cpu = d.device("A1", "DEMO-PLC-CPU", parent=rack)
        fr.series(x24[29].inner, getattr(cpu.power, "24V"), wire=_W)
        fr.series(getattr(cpu.power, "0V"), x0[29].inner, wire=_W)
    fr.layout.order(*order)
    if hide:
        d.layout.profile(hide_unused_pins=True)
    return _Io()


@fr.unit("demo-skid", revision=1, interface_version=1, date="2026-11-06", text="first", by="XX")
def _skid(d: Any) -> _Io:
    return _skid_body(d, hide=False)


@fr.unit("demo-skid", revision=1, interface_version=1, date="2026-11-06", text="first", by="XX")
def _skid_hidden(d: Any) -> _Io:
    return _skid_body(d, hide=True)


@folded
def _built(salt: str, *, hide: bool = False) -> fr.BuildResult:
    with salted(salt):
        d = fr.design("demo_parts")
        d.add(_skid_hidden if hide else _skid, "U1")
        return fr.build(d, unit_document("demo-skid"))


@folded
def _found(salt: str, *, hide: bool) -> tuple[Any, ...]:
    """The findings of the build at SALT, once for every test of this file that reads them."""
    return tuple(fr.check(_built(salt, hide=hide)))


def _errors(salt: str) -> list[str]:
    return sorted(f.code for f in _found(salt, hide=False) if f.severity is Severity.ERROR)


def test_three_starter_outputs_and_six_valve_coils_on_two_output_cards_build_with_no_error() -> None:
    """KI-739: no ERROR at any salt (a net whose fan splits into two out legs is one cross link)."""
    assert [_errors(salt) for salt in SALTS] == [[] for _ in SALTS]


@pytest.mark.parametrize("salt", SALTS)
def test_the_cut_row_fits_its_page_with_unused_pins_hidden(salt: str) -> None:
    """KI-777: with `hide_unused_pins` a narrower card joins a row the placement then packs wider than the page (PAGE_OVERFLOW, WIDER_THAN_PAGE)."""
    codes = {f.code for f in _found(salt, hide=True)}
    assert not codes & {"PAGE_OVERFLOW", "WIDER_THAN_PAGE"}


@pytest.mark.parametrize("hide", [False, True])
@pytest.mark.parametrize("salt", SALTS)
def test_no_reference_marker_hides_another_text_at_any_salt(salt: str, *, hide: bool) -> None:
    """A fed marker never moves, so it is placed before the markers that can: none lands on another's text, with or without hidden pins.

    One case per build: a cold worker pays one build (about 2.5 CPU-s) in its body, not all twelve against the per-test cap.
    """
    assert sum(f.code == "TEXT_HIDES_TEXT" for f in _found(salt, hide=hide)) == 0
