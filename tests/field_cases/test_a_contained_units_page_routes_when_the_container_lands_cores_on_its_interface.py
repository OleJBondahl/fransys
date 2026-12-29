"""Field case: a unit holds a seven-terminal interface strip and a 16-channel input module, inside a container that lands cores on the strip.
The bug: with the cores landed the unit's CABINET_SCHEMATIC gave CONNECTION_NOT_DRAWN at the last channel and terminal.
Fixed by layout-0272, a contained unit's schematic routes when the container lands cores on its interface terminals."""

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
from _field_designs import fc_unit
from _model_build_cover import CABINET_PAGES, subject_name
from fransys.colours import WH

N = 7


class _Out(NamedTuple):
    T: fr.TerminalStrip


@fc_unit("U1", version=1, text="First", by="XX", title="Unit", number="R-1")
def _u1(d: fr.Design) -> _Out:
    t = d.terminal_strip("T", "DEMO-TB-2.5", N, interface=True)
    di = d.device("DI", "DEMO-PLC-DI-16")
    for n in range(1, N + 1):
        fr.series(getattr(di, f"di_{n}"), t[n], wire=(WH, 0.5))
    return _Out(t)


def _findings(d: fr.Design, root: Path, *rooms: object) -> list[fr.Finding]:
    (root / "c.md").write_text("# c\n", encoding="utf-8")
    preset = CABINET_PAGES
    docs = [fr.document(subject_name(_u1.name), _u1.name, pages=preset, cover=root / "c.md")]
    docs += [fr.document(subject_name(room), room, pages=preset, cover=root / "c.md") for room in rooms]
    return list(fr.build(d, *docs).findings)


def _errors(d: fr.Design, root: Path, *rooms: object) -> list[str]:
    found = _findings(d, root, *rooms)
    return [f"{f.code}: {f.message}" for f in found if f.severity == fr.Severity.ERROR]


def _container() -> tuple[fr.Design, object]:
    """The container and its room, whose document prints the external device and the cables."""
    d = fr.design("demo_parts", location="ROOM")
    room = d.location("ROOM", "Room")
    u = d.add(_u1, "U1")
    ext = d.device("EXT", None, external=True, terminals=tuple(str(n) for n in range(1, N + 1)))
    for k in range(0, N, 4):  # the demo cable has 4 cores
        w = d.cable(f"W{k // 4 + 1}", "DEMO-CBL-4G1.5", external=True)
        for core, n in enumerate(range(k + 1, min(k + 4, N) + 1), start=1):
            w.core(core, ext[n], u.T[n])
    return d, room


def _container_args(root: Path) -> tuple[fr.Design, Path, object]:
    d, room = _container()
    return d, root, room


def test_the_unit_alone_builds(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    d.add(_u1, "U1")
    assert _errors(d, tmp_path) == []


def test_the_unit_in_a_container_builds(tmp_path: Path) -> None:
    assert _errors(*_container_args(tmp_path)) == []
