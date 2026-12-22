"""Field case: a cabinet fed from one breaker to seven or eight starters, the motors inside the unit, builds with an error and draws no set.
Bug (KI-1715): the height cut takes each lane of a tall column on its own, so one contactor lands on several pages.
Decision: R6433 (TALL-CUT-TOGETHER cuts all lanes together)."""

import pytest
import test_a_recut_that_puts_a_switch_fan_on_one_page_draws_every_connection as cabinet


# KI-1715, at both sizes: PLACEMENT_PROBLEM, DRAWN_READ_INCOMPLETE and DRAWN_CHECKS_NOT_RUN.
@pytest.mark.parametrize("pumps", [7, 8])
def test_a_pump_cabinet_with_its_motors_inside_draws_its_set(pumps: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cabinet, "_PUMPS", pumps)
    findings = vars(cabinet._built)["__wrapped__"](motors_inside=True).findings  # unmemoised: _PUMPS is patched
    assert not [f"{f.code}: {f.message}" for f in findings if f.severity.name == "ERROR"]
