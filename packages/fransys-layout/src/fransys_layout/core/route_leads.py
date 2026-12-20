"""Stage 6: the lead wire of a reference marker that stands out from its pin, a straight run along the pin's facing (R481, R1333, R1400)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .band import split_stand
from .errors import CoreError
from .geometry import marker_box, sized
from .outputs import Wire
from .route_env import Drawn, pin_point
from .sides import SIDE_STEP, step_out
from .values import RefKind, StandClass

if TYPE_CHECKING:
    from .outputs import Marker
    from .route_env import RouteEnv
    from .values import XY, PinRef, Side


def _near(env: RouteEnv, m: Marker, start: XY, step: tuple[int, int]) -> XY | None:
    """The near edge of the box of marker `m` seen from `start` along `step`, None when the box does not lie ahead."""
    dx, dy = step
    box = marker_box(m, env.options)
    near = (start[0] if dx == 0 else box.x + (0 if dx > 0 else box.w), start[1] if dy == 0 else box.y + (0 if dy > 0 else box.h))
    return near if (near[0] - start[0]) * dx + (near[1] - start[1]) * dy > 0 else None


def _stand(env: RouteEnv, pin: PinRef, start: XY, side: Side) -> tuple[XY, ...] | None:
    """The points of the wire from `pin` to the near edge of its pin-stand marker's box on its line, else None.

    A stub at a split pin bends at its corner, its wire from the pin so a turn at the dot leaves no bare end (REF-AT-SPLIT).
    An arrow has its own wire; a marker of another stand class is no pin stand (layout-0544).
    """
    for m in (m for m in env.markers if m.end == pin and m.kind is not RefKind.ARROW and m.stand is StandClass.PIN):
        key = (pin, str(m.kind))
        corner = (
            split_stand(sized(env.options, key, m.also, m.far), side, key, turns=False)[0]
            if env.splits.get(pin) is False and m.kind is RefKind.STUB
            else None
        )
        beyond = start if corner is None else (start[0] + corner[0], start[1] + corner[1])
        if (near := _near(env, m, beyond, SIDE_STEP[side])) is not None:
            return (start, near) if corner is None else (start, step_out(side, *start, env.options.wiring_grid), beyond, near)
    return None


def _stepped(env: RouteEnv) -> list[Wire]:
    """A straight wire from the stand of each fed marker that stepped out to a free slot, to the near edge of its box (NEXT-SLOT)."""
    out = []
    for m in env.markers:
        if not m.leads:
            continue
        start = m.leads[0][1]
        step = ((m.x > start[0]) - (m.x < start[0]), (m.y > start[1]) - (m.y < start[1]))
        for net, end in m.leads:
            if (stop := _near(env, m, end, step)) is None:
                msg = f"marker {m.net} at pin {m.end.sym}.{m.end.pin} stepped out from {end} but its box does not lie ahead: no lead can join them"
                raise CoreError(msg)
            out.append(Wire(net, env.page, (end, stop), "straight"))
    return out


def lead_wires(env: RouteEnv) -> Drawn:
    """A straight wire from each lead pin, and each pin whose marker stands off it, to where that marker stands."""
    wires = _stepped(env)
    for pin, net in env.net_of.items():
        placed = env.placed.get(pin.sym)
        start = pin_point(env, pin.sym, pin.pin)
        side = None if placed is None else env.sides.get((pin.sym, pin.pin, placed.orient))
        if start is None or side is None:
            continue  # not on this page
        points = _stand(env, pin, start, side) or ((start, step_out(side, *start, env.options.wiring_grid)) if pin in env.leads else None)
        if points is not None:
            wires.append(Wire(net, env.page, points, "straight"))
    return Drawn(wires=tuple(wires))
