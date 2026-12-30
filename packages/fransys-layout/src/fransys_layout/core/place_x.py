"""Stage 5, x: each planned row solved by the row graph; a row wider than the page is named."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .arrow_reserve import end_rooms, lead_reserve, row_arrows, row_legs
from .pack_row import solve_row
from .row_names import row_devices
from .rowspec import one_row, with_reserves
from .topology_stand import hung_on_pins
from .values import Finding, g_text

if TYPE_CHECKING:
    from .flow_values import Stand
    from .pack_row import RowSpec
    from .place_env import PageEnv


def row_specs(env: PageEnv) -> tuple[RowSpec, ...]:
    """One RowSpec per planned row, built by the one home of "a row"."""
    out: list[RowSpec] = []
    for index, row in enumerate(env.plan.rows):
        spec = one_row(row.columns, [env.blocks[b] for b in row.blocks], env.flow, (env.problem, env.options), env.split_boxes)
        left, right = row_arrows(env.refs, env.plan, env.blocks, env.flow.fans, (index, env.options))
        out.append(
            replace(
                with_reserves(spec, env.reserves),
                rooms=end_rooms(env.refs, (env.plan,), env.flow, env.blocks, env.options),
                lead_extra=lead_reserve(left, env.options),
                tail_extra=lead_reserve(right, env.options) + row_legs(env.refs, env.plan, env.flow.fans, index, env.options),
            )
        )
    for index, stands in _joined(env).items():
        boxes = {s.box for s in stands}
        rows = [spec for spec in out if any(b.anchor in boxes for b in spec.blocks)]
        out[index] = replace(out[index], hung=(rows, stands))
    return tuple(out)


def _wider(env: PageEnv, index: int, overflow: int) -> Finding:
    first = env.plan.rows[index].blocks[0]
    text = f"{g_text(overflow)} G wider than the page"
    return Finding(
        "WIDER_THAN_PAGE", text, env.plan.page, first, env.problem.unit or None, index, row_devices(env.plan, index, env.blocks, env.columns)
    )


def _joined(env: PageEnv) -> dict[int, list[Stand]]:
    """Per row index, the hung boxes it holds or hangs on it: a hung row is solved with its host's row."""
    at = {env.blocks[b].anchor: i for i, row in enumerate(env.plan.rows) for b in row.blocks if env.blocks[b].holds_box}
    out: dict[int, list[Stand]] = {}
    for foot, _, s in hung_on_pins(env.flow.stands, at):
        out.setdefault(at[foot], []).append(s)
    return out


def place_x(env: PageEnv) -> tuple[dict[str, int], tuple[Finding, ...]]:
    """The x of every node of the page and a finding per row past the page; never raises."""
    x: dict[str, int] = {}
    findings: list[Finding] = []
    specs = row_specs(env)
    moved = {s.box for spec in specs for s in spec.hung[1]}
    for index, spec in enumerate(specs):
        if any(b.anchor in moved for b in spec.blocks):
            continue
        row_x, overflow = solve_row(spec, env.problem.area.w)
        x.update(row_x)
        if overflow > 0:
            findings.append(_wider(env, index, overflow))
    return x, tuple(findings)
