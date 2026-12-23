"""The per-test CPU cap (`_cpu_cap.py`): the limit, a listed ceiling, and the ceilings file that feeds them."""

import tomllib
from pathlib import Path

import pytest
from _cpu_cap import over_cap
from _export_signature import is_export

_CEILINGS = Path(__file__).resolve().parent.parent / "ceilings.toml"


@pytest.mark.parametrize("speed", ["1.0", "1.04"])
def test_a_test_over_the_limit_fails_on_a_runner_as_fast_as_c4a(monkeypatch, speed):
    monkeypatch.setenv("FRANSYS_RUNNER_SPEED", speed)
    assert "over its cap of 30 s" in over_cap("t.py::a", 30.5, 30, {})


def test_a_run_with_no_runner_speed_only_warns(monkeypatch):
    monkeypatch.delenv("FRANSYS_RUNNER_SPEED", raising=False)
    with pytest.warns(UserWarning, match=r"not the cap's judge: t\.py::a used 30\.5"):
        assert over_cap("t.py::a", 30.5, 30, {}) == ""


def test_a_test_at_the_limit_passes_and_a_slower_family_only_warns(monkeypatch):
    monkeypatch.setenv("FRANSYS_RUNNER_SPEED", "1.0")
    assert over_cap("t.py::a", 30.0, 30, {}) == ""
    monkeypatch.setenv("FRANSYS_RUNNER_SPEED", "0.6")
    with pytest.warns(UserWarning, match=r"t\.py::a used 90\.0 CPU-s .* cap of 30 s"):
        assert over_cap("t.py::a", 90.0, 30, {}) == ""


def test_a_listed_test_has_its_own_ceiling(monkeypatch):
    monkeypatch.setenv("FRANSYS_RUNNER_SPEED", "1.0")
    assert over_cap("t.py::a", 100.0, 30, {"t.py::a": 120}) == ""
    assert "over its cap of 120 s" in over_cap("t.py::a", 121.0, 30, {"t.py::a": 120})


@pytest.mark.skipif(is_export(), reason="the export has no ceilings.toml")
def test_every_listed_test_is_over_the_limit():
    """A listed ceiling at or under the limit is dead weight: delete the entry (the cap only falls)."""
    data = tomllib.loads(_CEILINGS.read_text("utf-8"))
    assert [k for k, v in data["test_cpu"].items() if v <= data["limits"]["test_cpu_seconds"]] == []
