"""Field case: a mate and a harness inside a unit are refused with MATES_DISABLED (R1216, R6553) and `fr.write` raises.
The plug-to-coil case (`MATE_NOT_CONNECTOR`) is deleted: its only concern was a mate, which 0.22 refuses (R1249)."""

from typing import NamedTuple
lazy from collections.abc import Callable
lazy from pathlib import Path

import fransys as fr
import pytest
from _expected_codes import expect_codes

_PLUG = "DEMO-CONN-2P"


class _Io(NamedTuple):
    X1: fr.Device
    X2: fr.Device


@fr.unit("demo-mated-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _mated_board(u: fr.Design) -> _Io:
    first, second = u.device("X1", _PLUG, interface=True), u.device("X2", _PLUG, interface=True)
    fr.mate(first, second)
    return _Io(first, second)


def _design_mate(_cover: Path) -> tuple[fr.Design, tuple[fr.Draft, ...]]:
    d = fr.design("demo_parts")
    fr.mate(d.device("P1", _PLUG), d.device("P2", _PLUG))
    return d, ()


def _design_unit_mate(_cover: Path) -> tuple[fr.Design, tuple[fr.Draft, ...]]:
    d = fr.design("demo_parts")
    d.add(_mated_board, "U1")
    return d, ()


class _One(NamedTuple):
    X1: fr.Device


@fr.unit("demo-harness-child", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _harness_child(u: fr.Design) -> _One:
    u.harness("W1")
    return _One(u.device("X1", _PLUG, interface=True, unused=True))


def _design_unit_harness(_cover: Path) -> tuple[fr.Design, tuple[fr.Draft, ...]]:
    d = fr.design("demo_parts")
    d.add(_harness_child, "U1")
    return d, ()


_MATE_FIX = "mate across two units"
_HARNESS_FIX = "draw the connection as a cable or wires"
_CASES = [(_design_mate, _MATE_FIX), (_design_unit_mate, _MATE_FIX), (_design_unit_harness, _HARNESS_FIX)]


@pytest.mark.rule("REFUSED")
@pytest.mark.parametrize("_rule", [pytest.param(None, marks=pytest.mark.rule("REFUSE-MATES-AND-HARNESS-LINES"), id="REFUSE-MATES-AND-HARNESS-LINES")])
@pytest.mark.parametrize(("make", "fix"), [pytest.param(make, fix, id=make.__name__) for make, fix in _CASES])
def test_write_refuses_a_mate_and_a_harness_inside_a_unit(
    _rule: None, make: Callable[[Path], tuple[fr.Design, tuple[fr.Draft, ...]]], fix: str, tmp_path: Path
) -> None:
    cover = tmp_path / "cover.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    d, documents = make(cover)
    result = fr.build(d, *documents)
    expect_codes(result, "MATES_DISABLED")
    with pytest.raises(fr.BuildFailedError, match=f"MATES_DISABLED.*{fix}"):
        fr.write(result, tmp_path / "out")
