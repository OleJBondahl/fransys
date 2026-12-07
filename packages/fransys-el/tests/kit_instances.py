"""The study instances the kit must draw, rebuilt from the tests that name them (Ruling 43.2).

Each model comes from the builder of the field-case test its dump names, loaded by path. The
same builders live in P7.6's `input_card_designs.py` (w03, w09, p02) and P7.4's rebuilds
"""

from typing import TYPE_CHECKING, Any

import fransys as fr
from _factory import built as built_once
from _model_build_cover import unit_document
from input_card_designs import field_case, p02, w03, w09

if TYPE_CHECKING:
    from collections.abc import Callable

    from fransys_model.kernel import Model

__all__ = ["INSTANCES"]

W06 = "test_a_wide_controller_row_leaves_no_column_past_the_content_box"
W07 = "test_a_nested_units_pages_take_the_units_title"


def _documented(d: Any, unit: str) -> Model:
    return built_once(d, unit_document(unit)).model


def w06() -> Model:
    """A wide controller: connector pins to terminals, relay groups, chains (`d.add(_control)`)."""
    d = fr.design("demo_parts")
    d.add(field_case(W06)._control, "U1")
    return _documented(d, "demo-control")


def w07() -> Model:
    """A cabinet of lamps on a board's connectors, nested units (`_cabinet` added as C1)."""
    d = fr.design("demo_parts")
    d.add(field_case(W07)._cabinet(), "C1", location=None)
    return _documented(d, "demo-cab")


INSTANCES: dict[str, Callable[[], Model]] = {
    "p02": p02,
    "w06": w06,
    "w07": w07,
    "w03": w03,
    "w09": w09,
}
