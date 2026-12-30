"""`fr.interlock(k1, k2)`: each contactor's coil prints the partner under its tag; no conductor, no list (R7325)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _field_designs import fc_unit
from _model_build_cover import unit_document
from fransys.colours import BK, BU
from fransys_author.errors import AuthorError


class _Open(NamedTuple):
    """A unit with no boundary device to hand back."""


class _One(NamedTuple):
    """A unit that hands back its contactor."""

    k: fr.Device


_CTR = "DEMO-CTR-3P-24"


@fc_unit("inner")
def _inner(u: fr.Design) -> _One:
    return _One(u.device("K3", "DEMO-CTR-3P-24", interface=True))


def _built(part: str = _CTR, *, coil_of_k2: bool = True, add_on: bool = False) -> fr.BuildResult:
    @fc_unit("starters")
    def starters(u: fr.Design) -> _Open:
        x0, x3 = u.terminal_strip("X0", "DEMO-TB-2.5"), u.terminal_strip("X3", "DEMO-TB-2.5", 2)
        k1, k2 = (u.device(tag, part) for tag in ("K1", "K2"))
        if part == _CTR:
            ac = u.ac_supply("400V", 230, x0[1], x0[2], x0[3])
            fr.series(ac, fr.parallel(k1.main, k2.main), u.terminal_strip("X2", "DEMO-TB-2.5", 3), wire=(BK, 2.5))
        for coil in (k1.coil, k2.coil) if coil_of_k2 else (k1.coil,):
            fr.series(x3[1], coil, x3[2], wire=(BU, 0.75))
        fr.interlock(k2, k1)
        if add_on:
            u.device(None, "DEMO-RLY-2CO-24", name="aux", parent=k1, unused=True)
        return _Open()

    d = fr.design("demo_parts")
    return fr.build(d, unit_document(d.add(starters, "U1")))


def _lines(built: fr.BuildResult) -> dict[str, bool]:
    """Each interlock line drawn, with whether it links."""
    texts = (t for drawing in built.drawings.values() for t in drawing.texts if t.kind == "WHERE")
    return {t.text: t.link is not None for t in texts if t.text.startswith("interlock")}


_BOTH = {"interlock -K1": True, "interlock -K2": True}


@pytest.mark.rule("INTERLOCK-LINE")
@pytest.mark.parametrize(("part", "wired", "drawn"), [(_CTR, True, _BOTH), ("DEMO-RLY-2CO-24", True, _BOTH), (_CTR, False, {"interlock -K2": False})])
def test_each_coil_names_its_partner_and_links_to_it_when_it_is_drawn(*, part: str, wired: bool, drawn: dict[str, bool]) -> None:
    built = _built(part, coil_of_k2=wired)
    assert _lines(built) == drawn
    assert not [f for f in built.findings if f.code == "PRINTED_TEXT_WRONG"]


def test_a_coil_in_an_unused_add_on_takes_no_interlock_line_away() -> None:
    assert _lines(_built(add_on=True)) == _BOTH


def _stated(d: fr.Design, case: str) -> None:
    k1, k2 = (d.device(tag, "DEMO-CTR-3P-24") for tag in ("K1", "K2"))
    if case == "twice":
        fr.interlock(k1, k2)
    if case == "unit":
        k2 = d.add(_inner, "U1").k
    others: dict[str, Any] = {"same": k1, "coil": d.device("F1", "DEMO-MCB-C6"), "function": k2.coil}
    fr.interlock(k2 if case == "twice" else k1, others.get(case, k1 if case == "twice" else k2))


@pytest.mark.parametrize(
    ("case", "cure"),
    [
        ("same", "two different devices"),
        ("coil", "one coil each"),
        ("unit", "two devices of one unit"),
        ("twice", "remove one fr.interlock"),
        ("function", "pass the device"),
    ],
)
def test_a_refused_interlock_names_its_cure(case: str, cure: str) -> None:
    with pytest.raises(AuthorError, match=cure):
        _stated(fr.design("demo_parts"), case)
