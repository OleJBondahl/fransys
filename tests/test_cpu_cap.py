"""The per-test CPU cap (`_cpu_cap.py`): the limit, a listed ceiling, and the ceilings file that feeds them."""

import tomllib
from pathlib import Path

import pytest
from _cpu_cap import over_cap
from _export_signature import is_export

_CEILINGS = Path(__file__).resolve().parent.parent / "ceilings.toml"


def test_a_test_over_the_limit_fails(monkeypatch):
    monkeypatch.delenv("FRANSYS_RUNNER_SPEED", raising=False)
    assert "over its cap of 30 s" in over_cap("t.py::a", 30.5, 30, {})


def test_a_test_at_the_limit_passes_also_scaled_by_an_n4s_speed(monkeypatch):
    assert over_cap("t.py::a", 30.0, 30, {}) == ""
    monkeypatch.setenv("FRANSYS_RUNNER_SPEED", "0.6")
    assert over_cap("t.py::a", 50.0, 30, {}) == ""


def test_a_listed_test_has_its_own_ceiling(monkeypatch):
    monkeypatch.delenv("FRANSYS_RUNNER_SPEED", raising=False)
    assert over_cap("t.py::a", 100.0, 30, {"t.py::a": 120}) == ""
    assert "over its cap of 120 s" in over_cap("t.py::a", 121.0, 30, {"t.py::a": 120})


@pytest.mark.skipif(is_export(), reason="the export has no ceilings.toml")
def test_every_listed_test_is_over_the_limit():
    """A listed ceiling at or under the limit is dead weight: delete the entry (the cap only falls)."""
    data = tomllib.loads(_CEILINGS.read_text("utf-8"))
    assert [k for k, v in data["test_cpu"].items() if v <= data["limits"]["test_cpu_seconds"]] == []
