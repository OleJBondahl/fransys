"""Lay a built design out again from its unlaid model, for tests that compare with the facade (F7).

`fr.build` lays the model out once and keeps the Drawings in its memo. A test that wants an
independent run takes the model the facade handed the core layout step and calls `lay_out_drawn`.
"""

import tomllib
from pathlib import Path
from typing import Any

import fransys as fr
import pytest
from _last_pass import last_pass
from conventions_fixtures import TINTS
from fransys import _layout_need as layout_need
from fransys_el import build_fitted, draw_write, house_conventions, lay_out_core, lay_out_drawn, symbol_kit
from sheet_formats import a3

import fransys_layout
from electrical_symbols import LIBRARY
from fransys_layout.core import route_loop

LAYOUT = tomllib.loads((Path(fransys_layout.__file__).parent / "layout.toml").read_text(encoding="utf-8"))["layout"]

SHEET = a3()  # the A3 sheet


def built_with_unlaid(build_it):
    """(the `BuildResult`, the model the facade handed the core layout step with no records)."""
    observed = watched_build(build_it)
    return observed.result, observed.caught("unlaid")[0]


class Observed:
    """A build result and what its spies caught; `caught` fails a read of nothing, as the corpus runner's Observed does."""

    def __init__(self, result: fr.BuildResult, captured: dict[str, list[Any]]):
        self.result = result
        self.captured = captured

    def caught(self, kind: str) -> list[Any]:
        got = self.captured[kind]
        assert got, f"the build caught no {kind}: the test would pass with nothing to compare"
        return got


def watched_build(build_it) -> Observed:
    """Build once with the spies the corpus runner's `watching` puts on a build, kept here for the demo skid (no internal/).

    Kinds: `unlaid` (the model the layout step gets), `draw_sets` ((layout, pages) per drawing set), `solves`
    ((problem, options, core layout)), `plans` and `inks` (the cut's drawn ink of the last plan, per solve).
    """
    kinds: dict[str, list[Any]] = {k: [] for k in ("unlaid", "draw_sets", "solves", "plans", "inks")}
    real_layout, real_draw = layout_need.lay_out_on_core, draw_write.draw_set
    real_solve, real_plan = lay_out_core.solve, route_loop.plan_of

    def spy_layout(model, library, *rest, **kw):
        kinds["unlaid"].append(model)
        return real_layout(model, library, *rest, **kw)

    def spy_draw(written, *rest, **kw):
        kinds["draw_sets"].append((written.layout, written.pages))
        return real_draw(written, *rest, **kw)

    def spy_plan(*args, **kw):
        out = real_plan(*args, **kw)
        kinds["plans"].append(out.cut.spec.drawn)
        return out

    def spy_solve(*args, **kw):
        out = real_solve(*args, **kw)
        kinds["solves"].append((args[0], args[1], out))
        kinds["inks"].append(kinds["plans"][-1] if kinds["plans"] else frozenset())
        return out

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(layout_need, "lay_out_on_core", spy_layout)
        patch.setattr(draw_write, "draw_set", spy_draw)
        patch.setattr(lay_out_core, "solve", spy_solve)
        patch.setattr(route_loop, "plan_of", spy_plan)
        with last_pass([kinds["solves"], kinds["plans"], kinds["inks"]], [kinds["draw_sets"]]):
            result = build_it()
    assert isinstance(result, fr.BuildResult)
    return Observed(result, kinds)


def laid_again(unlaid):
    """`lay_out_drawn` over `unlaid` with the house conventions: (laid model, Drawings)."""
    conventions = house_conventions(fr.settings().layout, LIBRARY, text_height=8, sheet=SHEET, tints=TINTS)
    kit = symbol_kit(unlaid, LIBRARY)
    kit, _, sets = build_fitted(unlaid, kit, conventions, LIBRARY)
    laid, _, drawn, _ = lay_out_drawn(unlaid, kit, sets, conventions, LIBRARY)
    return laid, drawn
