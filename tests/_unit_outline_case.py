"""The unit-with-outline case of P7.4: a unit's interface strip wired inside and out (SW8).

Invented demo data only (invariant 6): `examples/demo-parts`.
"""

import atexit
import shutil
import tempfile
from pathlib import Path
from typing import Any, NamedTuple

import fransys as fr
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU

__all__ = ["TERMINALS", "unit_outline_case_drafts"]

TERMINALS = 4


class _Io(NamedTuple):
    X: Any


@fr.unit("demo-switch-cab", revision=1, interface_version=1, date="2026-01-01", text="1", by="AB")
def _cab(u: Any) -> _Io:
    x = u.terminal_strip("X", "DEMO-TB-2.5", TERMINALS, interface=True)
    buttons = [u.device(f"S{n}", "DEMO-PB-NO") for n in range(1, TERMINALS + 1)]
    for n, button in enumerate(buttons, 1):
        fr.series(x[n].inner, button.sw.A, wire=(BU, 0.5))
    zero = u.terminal_strip("Z", "DEMO-TB-2.5", TERMINALS, bridged=True, rail=fr.M)
    live = u.terminal_strip("P", "DEMO-TB-2.5", 1)
    u.dc_supply("S", plus=live[1], minus=zero[1], voltage=24)
    for n, button in enumerate(buttons, 1):
        fr.series(button.sw.B, zero[n].inner, wire=(BU, 0.5))
    return _Io(x)


def unit_outline_case_drafts() -> tuple[fr.Design, Any, Any]:
    """The design and cabinet documents (the room, the unit): unit U1 (strip X, four push buttons) and a field strip X9.

    Each terminal of X is wired to its push button inside the unit and, on its outer side, to the
    same-numbered terminal of the container's field strip X9, so every net crosses the unit.
    """
    d = fr.design("demo_parts")
    room = d.location("R", "Room")
    cab = d.add(_cab, "U1", location=room)
    field = d.terminal_strip("X9", "DEMO-TB-2.5", TERMINALS, external=True, location=room)
    for n in range(1, TERMINALS + 1):
        fr.series(cab.X[n].outer, field[n].inner, wire=(BU, 0.5))
    scratch = tempfile.mkdtemp()
    atexit.register(shutil.rmtree, scratch, ignore_errors=True)
    cover = Path(scratch) / "cover.md"
    cover.write_text("# Room\n", encoding="utf-8")
    return (
        d,
        fr.document("room", room, pages=CABINET_PAGES, cover=cover),
        fr.document("demo-switch-cab", "demo-switch-cab", pages=CABINET_PAGES, cover=cover),
    )
