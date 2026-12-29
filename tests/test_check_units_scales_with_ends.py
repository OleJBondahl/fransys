"""`check_units` does work in proportion to the ends it checks, not ends times units (model-0067).

The count of `end_crosses` calls stands in for time: it is exact and needs no wall clock.
Doubling the instances doubles the ends and the units, so linear work is 2x; the old loop of
"""

from scale_units_fixture import build_scale

from fransys_model.checks import units as validators
from fransys_model.derive.facts import unit_crossings


def _crosses_calls(monkeypatch, model):
    """How many times `check_units(model)` calls `end_crosses`, counted from zero."""
    calls = 0
    original = unit_crossings.end_crosses

    def counting(*args):
        nonlocal calls
        calls += 1
        return original(*args)

    monkeypatch.setattr(unit_crossings, "end_crosses", counting)
    validators.check_units(model)
    return calls


def test_check_units_calls_grow_linearly_with_the_instances(monkeypatch):
    small = _crosses_calls(monkeypatch, build_scale(10).model)
    large = _crosses_calls(monkeypatch, build_scale(20).model)
    assert small > 0
    assert large <= 2.5 * small
