"""Stage 5, x: each planned row solved by the row graph; a row wider than the page is named."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .arrow_reserve import lead_reserve, row_arrows, row_legs
from .pack_row import solve_row
from .row_names import row_devices
from .rowspec import one_row
from .values import Finding, g_text

if TYPE_CHECKING:
    from .pack_row import RowSpec
    from .place_env import PageEnv


def row_specs(env: PageEnv) -> tuple[RowSpec, ...]:
    """One RowSpec per planned row, built by the one home of "a row"."""
    out: list[RowSpec] = []
    for index, row in enumerate(env.plan.rows):
        spec = one_row(row.columns, [env.blocks[b] for b in row.blocks], env.flow, env.problem, env.options)
        left, right = row_arrows(env.refs, env.plan, env.blocks, env.flow.fans, (index, env.options))
        out.append(
            replace(
                spec,
                reserves=dict(env.reserves),
                lead_extra=lead_reserve(left, env.options),
                tail_extra=lead_reserve(right, env.options) + row_legs(env.refs, env.plan, env.flow.fans, index, env.options),
            )
        )
    return tuple(out)


def _wider(env: PageEnv, index: int, overflow: int) -> Finding:
    first = env.plan.rows[index].blocks[0]
    text = (
        f"{g_text(overflow)} G wider than the page; shorten the row, "
        "lower the column count of the block, split the device over two units or choose paper A2 in the settings"
    )
    return Finding("WIDER_THAN_PAGE", text, env.plan.page, first, env.plan.unit or None, index, row_devices(env.plan, index, env.blocks, env.columns))


def place_x(env: PageEnv) -> tuple[dict[str, int], tuple[Finding, ...]]:
    """The x of every node of the page and a finding per row past the page; never raises."""
    x: dict[str, int] = {}
    findings: list[Finding] = []
    for index, spec in enumerate(row_specs(env)):
        row_x, overflow = solve_row(spec, env.problem.area.w)
        x.update(row_x)
        if overflow > 0:
            findings.append(_wider(env, index, overflow))
    return x, tuple(findings)
