"""Speed guard: `fields_of`/`annotations_of` (kernel/schema.py) run once per class
touched during a freeze, not once per record (decision model-0102). `checks.record_problems`
and the hashing loop in `freeze._freeze` each build one `{class: FieldInfo}` memo
"""

import sys
from typing import TYPE_CHECKING, get_origin

import pytest
from fransys import pipeline
from root_library import freeze
from scale_units_fixture import build_scale

from fransys_kernel import schema

if TYPE_CHECKING:
    from types import CodeType

    from fransys_model.kernel import Draft, Model

_TARGETS = (schema.fields_of, schema.annotations_of, get_origin)


def _merged_draft(n: int) -> Draft:
    """The `Draft` `fr.build`'s `merge(*drafts)` produces for `build_scale(n)`, captured live."""
    captured: dict[str, Draft] = {}
    original = pipeline.freeze

    def capture(draft: Draft) -> Model:
        captured["draft"] = draft
        return original(draft)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(pipeline, "freeze", capture)
        build_scale(n)
    return captured["draft"]


def _derivation_counts(draft: Draft) -> dict[str, int]:
    """`{fields_of, annotations_of, get_origin}`'s call counts over one `freeze(draft)`, by code object."""
    codes = {target.__code__: target.__name__ for target in _TARGETS}
    counts = dict.fromkeys(codes.values(), 0)
    tool = 3
    try:
        sys.monitoring.use_tool_id(tool, "freeze-field-derivation-count")
    except ValueError:  # a previous, un-freed use in this process (shared with scale_counter)
        tool = 4
        sys.monitoring.use_tool_id(tool, "freeze-field-derivation-count")

    def on_start(code: CodeType, _offset: int) -> None:
        counts[codes[code]] += 1

    try:
        sys.monitoring.register_callback(tool, sys.monitoring.events.PY_START, on_start)
        for code in codes:
            sys.monitoring.set_local_events(tool, code, sys.monitoring.events.PY_START)
        freeze(draft)
    finally:
        for code in codes:
            sys.monitoring.set_local_events(tool, code, 0)
        sys.monitoring.register_callback(tool, sys.monitoring.events.PY_START, None)
        sys.monitoring.free_tool_id(tool)
    return counts


def test_field_derivation_runs_once_per_class_not_once_per_record() -> None:
    # UNDO: conform.py, `_check_record` -> derive `annotations_of(cls)`/`fields_of(cls)`
    #     directly instead of `cached_field_info(type(record), specs)` (the per-record
    #     derivation `check_record` had before B8): the counts below then grow with n.
    draft8 = _merged_draft(8)
    draft16 = _merged_draft(16)
    counts8 = _derivation_counts(draft8)
    counts16 = _derivation_counts(draft16)
    for name in ("fields_of", "annotations_of"):
        assert counts8[name] > 0, f"{name} never ran: the counter saw nothing"
        assert counts16[name] == counts8[name], (
            f"{name} ran {counts8[name]} times at n=8 but {counts16[name]} times at n=16: per-record derivation is back"
        )


def test_get_origin_runs_once_per_class_field_not_once_per_value() -> None:
    # UNDO: conform.py/encode.py, `_walk`/`_encode_value` -> call `get_origin(annotation)` per value
    #     instead of reading the field's `Shape` (the per-value dispatch before TSR-FIELD-SHAPES).
    counts8 = _derivation_counts(_merged_draft(8))["get_origin"]
    counts16 = _derivation_counts(_merged_draft(16))["get_origin"]
    assert counts8 > 0, "get_origin never ran: the counter saw nothing"
    assert counts16 == counts8, f"get_origin ran {counts8} times at n=8 but {counts16} times at n=16: per-value dispatch is back"
