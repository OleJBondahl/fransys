"""The input-card instances of the study, rebuilt from the tests their dumps name (Ruling 43.2).

Each model comes from the builder of the field-case test the dump's first line names, loaded by
path, and goes through `fransys_el.build` and `solve`. `w09` is the second build of its test (the
"""

import importlib.util
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from _factory import built as built_once
from _factory import folded
from conventions_fixtures import house
from fransys_el import build, symbol_kit
from fransys_el.lay_out_core import set_problems
from fransys_el.scopes import cut_lines

from electrical_symbols import LIBRARY
from fransys_layout.core import solve

if TYPE_CHECKING:
    from collections.abc import Callable

    from fransys_layout.core import CoreLayout, PlacementProblem
    from fransys_model.kernel import Model

__all__ = ["DESIGNS", "built", "counts", "field_case", "p02", "solve_problem", "solved", "w03", "w09"]

ROOT = Path(__file__).resolve().parents[3]
W01 = "test_a_series_to_a_plc_module_takes_its_lowest_free_channel"
W09 = "test_an_input_card_prints_its_pins_in_marking_order_whatever_its_partners_order"
W03 = "test_plc_list_pin_of_a_later_channel"
P02 = "test_a_strip_wired_outside_routes_every_wire_to_a_plc_module_under_it"


def field_case(name: str) -> Any:
    """A field-case module, loaded by path (it imports its helpers from `tests/`)."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / "field_cases" / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def w01() -> Model:
    """Sixteen series buttons to one module: the test's `plc_di_design` and `_button`."""
    case = field_case(W01)
    d, dc, module = case.plc_di_design()
    for number in range(1, case.COUNT + 1):
        case._button(d, dc, getattr(module, f"di_{number}"), number)
    return built_once(d).model


def w09() -> Model:
    """The fan: six contacts, each fed from its own connector pin and wired to a channel."""
    return cast("Model", field_case(W09)._built("fan"))


def w09_interleaved() -> Model:
    """Extra: three groups of two contactors whose channels interleave (the test's first build)."""
    return cast("Model", field_case(W09)._built("interleaved"))


def w03() -> Model:
    """A 4-channel analog card, each channel wired to a connector header: the fixture's body."""
    return cast("Model", field_case(W03).built.__wrapped__().model)


def p02() -> Model:
    """A unit strip wired to a module inside the unit and on to a field strip."""
    return cast("Model", field_case(P02)._built().model)


DESIGNS: dict[str, Callable[[], Model]] = {
    "w01": w01,
    "w09": w09,
    "w09_interleaved": w09_interleaved,
    "w03": w03,
    "p02": p02,
}


@folded
def built(name: str) -> tuple[Model, PlacementProblem]:
    """The model of the design `name` and its placement problem (the kit's pick, el-0011)."""
    model = DESIGNS[name]()
    problem, _ = build(model, symbol_kit(model, LIBRARY), house(), LIBRARY)
    return model, problem


def solve_problem(model: Model, problem: PlacementProblem, **plant: Any) -> tuple[CoreLayout, ...]:
    """`problem` on the core, one solve per drawing set as `lay_out_drawn` does (R6173); `plant` replaces fields of the house options."""
    kit = symbol_kit(model, LIBRARY)
    sets = set_problems(model, kit, problem, (house(), LIBRARY), cut_lines(model, kit))
    return tuple(solve(cuts.problem, replace(chosen, **plant)) for _, cuts, chosen in sets)


def solved(name: str, **plant: Any) -> tuple[CoreLayout, ...]:
    """The design `name` on the core; `plant` replaces fields of the house options."""
    return solve_problem(*built(name), **plant)


def counts(layouts: tuple[CoreLayout, ...]) -> dict[str, int]:
    """The scorer's counts of the drawing sets' layouts, summed: crossings `X` and each placement term by name."""
    found: Counter[str] = Counter()
    for layout in layouts:
        score = layout.score
        assert score is not None
        found.update({"X": score.X, **dict(score.P)})
    return dict(found)
