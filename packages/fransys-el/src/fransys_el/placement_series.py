"""`Facts.series` (SP3): each region's `derive.series_parallel` tree, as core values."""

from typing import TYPE_CHECKING

from fransys_model.kernel import render_id

from .kit_keys import function_of
from .placement_skips import NOT_SERIES_PARALLEL, Skipped

if TYPE_CHECKING:
    from fransys_model.derive import SeriesParallel

    from .placement_env import Env

__all__ = ["non_series_parallel_of"]


def non_series_parallel_of(env: Env, found: SeriesParallel) -> tuple[Skipped, ...]:
    """One `Skipped` per non-series-parallel region of `found`: its symbols' lead functions, as id texts."""
    lead_of = {sym: lead for lead, sym in env.ids.items()}
    out = []
    for leaves_ in found.non_series_parallel:
        ids = [render_id(function_of(env.model, lead_of[leaf])) for leaf in leaves_]
        out.append(Skipped("region", ids[0], NOT_SERIES_PARALLEL, tuple(ids[1:])))
    return tuple(out)
