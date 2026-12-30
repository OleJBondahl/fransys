"""`scripts/ci_gates.py`: gates run side by side, print as ordered blocks.

Synthetic one-liner gates stand in for the real ones; the real `just ci` wiring is proved by the
probe (a lint error fails it with ruff's block printed).
"""

import json
import sys
lazy from pathlib import Path

from gate_scan import load_script
lazy import pytest

ci_gates = load_script("fransys_ci_gates", "ci_gates.py")


def _gate(code: str) -> tuple[str, ...]:
    return (sys.executable, "-c", code)


def test_exit_code_is_the_first_failing_gate_and_later_blocks_still_print(capfd):
    groups = (
        (_gate("import time; time.sleep(0.5); print('ok')"),),  # finishes last, prints first
        (_gate("print('ruff block'); raise SystemExit(4)"),),
        (_gate("print('cov block'); raise SystemExit(5)"),),
    )
    assert ci_gates.run_all(groups) == 4
    out = capfd.readouterr().out
    assert out.index("ok") < out.index("ruff block") < out.index("cov block")


def test_two_failures_of_one_group_are_both_reported(capfd):
    group = (_gate("print('first red'); raise SystemExit(2)"), _gate("print('second red'); raise SystemExit(3)"))
    assert ci_gates.run_all((group,)) == 2
    out = capfd.readouterr().out
    assert "first red" in out
    assert "second red" in out


def test_an_explicit_worker_count_wins_and_outside_the_maintainers_checkout_it_is_six(monkeypatch, tmp_path) -> None:
    """The count is sized by the free-PC reading only where internal/ is (tested in internal/tests/test_run_local.py)."""
    env = {"PYTEST_WORKERS": "3"}
    assert ci_gates.pytest_workers(env) == "pytest workers: 3 (PYTEST_WORKERS set)"
    monkeypatch.setattr(ci_gates, "ROOT", tmp_path)
    env = {}
    assert ci_gates.pytest_workers(env) == "pytest workers: 6 (no free-PC reading outside the maintainers' checkout)"
    assert env["PYTEST_WORKERS"] == "6"


def test_the_internal_gate_joins_only_where_the_full_repo_has_its_recipes(tmp_path: Path) -> None:
    """R1348: the export has no internal/internal.just and runs the public groups alone."""
    assert ci_gates.all_groups(tmp_path) == ci_gates.tiered(ci_gates._GROUPS)
    (tmp_path / "internal").mkdir()
    (tmp_path / "internal" / "internal.just").write_text("", encoding="utf-8")
    assert ci_gates.all_groups(tmp_path) == ci_gates.tiered((*ci_gates._GROUPS, (("just", "internal-gate"),), ci_gates.FALLBACK))
    assert not ci_gates.runs_pytest((ci_gates.RATCHETS,))  # R2270: the ratchets run in the cheap phase


def test_the_pytest_group_starts_only_after_the_cheap_gates_are_green(tmp_path: Path, capfd) -> None:
    """AWS-COST-1: a lint failure ends the run before pytest starts; a green lint runs every group, blocks in group order."""
    started = tmp_path / "pytest-started"
    pytest_group = ((*_gate(f"open({str(started)!r}, 'w').close(); print('pytest block')"), "cov"),)
    lint_red = (_gate("print('ruff block'); raise SystemExit(4)"),)
    assert ci_gates.run_all((pytest_group, lint_red)) == 4
    out = capfd.readouterr().out
    assert not started.exists()
    assert "ruff block" in out
    assert "pytest not started" in out
    assert ci_gates.run_all((pytest_group, (_gate("print('ruff block')"),))) == 0
    out = capfd.readouterr().out
    assert started.exists()
    assert out.index("pytest block") < out.index("ruff block")


def test_every_tier_session_reports_its_xpass_ids() -> None:
    """R3469: -rX is in each session's pytest options, so a run log names its XPASS ids."""
    both = [argv for group in ci_gates.tiered(((ci_gates.COV,),)) for argv in group]
    assert len(both) == 2
    assert all("-rX" in argv[1].removeprefix("PYTEST_ADDOPTS=").split() for argv in both)


def test_each_lean_check_is_its_own_group_and_the_ratchets_use_four_workers() -> None:
    """CI-PHASE1 (R3168): hard and report run side by side; the ratchets run on -n 4."""
    lean = [g for g in ci_gates._GROUPS if any("lean_check.py" in a for a in g[0])]
    assert [g[0][-1] for g in lean] == ["hard", "report"]
    assert all(len(g) == 1 for g in lean)
    assert ci_gates.RATCHETS[ci_gates.RATCHETS.index("-n") + 1] == "4"


def test_the_quick_check_runs_the_file_ceilings() -> None:
    """R7292: the train runs `just check` on each squash, so a file over its ceiling is red there and names the row."""
    recipe = (ci_gates.ROOT / "justfile").read_text(encoding="utf-8").partition("\n_check:\n")[2].partition("\n\n")[0]
    assert "scripts/lean_check.py enforce" in recipe


def test_each_tier_session_is_measured_by_its_own_child_and_the_marker_names_both(monkeypatch: pytest.MonkeyPatch) -> None:
    """R4233: a session's CPU is its pytest child's rusage (the busy loop shows), not a process-wide delta; one TSR-RECORD line carries A and B."""
    busy = "sum(range(3_000_000))"
    monkeypatch.setattr(ci_gates, "SESSION_CPU", {})
    for tiers, _ in ci_gates.SESSIONS:
        code, _out = ci_gates.run_argv(("env", f"{ci_gates.TIERS}={tiers}", sys.executable, "-c", busy))
        assert code == 0
    marker = ci_gates.tsr_marker()
    assert marker is not None
    record = json.loads(marker.removeprefix(f"{ci_gates.MARKER} "))
    assert sorted(record["sessions"]) == ["A", "B"]
    assert all(s["user_s"] + s["sys_s"] > 0 and s["wall_s"] > 0 for s in record["sessions"].values())


def test_a_command_that_is_no_session_is_not_measured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ci_gates, "SESSION_CPU", {})
    assert ci_gates.run_argv(_gate("print('x')")) == (0, b"x\n")
    assert ci_gates.tsr_marker() is None


def test_run_all_prints_one_wall_line_per_step_named_from_its_argv(tmp_path: Path, capfd) -> None:
    """GATE-WALL-KPI: each step ends with `<name> <seconds>s` (also after output with no final newline); the name comes from the argv alone."""
    for name, text in (("one", "print('a')"), ("two", "print('b', end='')")):
        (tmp_path / f"{name}.py").write_text(text, encoding="utf-8")
    group = tuple((sys.executable, str(tmp_path / f"{name}.py")) for name in ("one", "two"))
    assert ci_gates.run_all((group,)) == 0
    assert list(ci_gates.wall_times(capfd.readouterr().out, ["one", "two"])) == ["one", "two"]


def test_every_gate_step_has_its_own_name() -> None:
    steps = [argv for group in ci_gates.tiered(ci_gates._GROUPS) for argv in group]
    assert [ci_gates.step_name(a) for a in steps] == [
        "check", "dead-code", "pytest", "cov-T0,T1,T2", "cov-T3,T4", "cov_floors-check",
        "lean_check-hard", "lean_check-report",
    ]  # fmt: skip


def test_wall_times_keeps_only_the_named_steps() -> None:
    """WALL-TIMES-STEP-NAMES: a `<word> <n.n>s` line that is no step (`timeout:`) is not a wall time."""
    log = "check 3.2s\ntimeout: 180.0s\ncov-T3,T4 335.5s\n"
    assert ci_gates.wall_times(log, ["check", "cov-T3,T4"]) == {"check": 3.2, "cov-T3,T4": 335.5}


def test_the_recorded_wall_names_are_step_names() -> None:
    names = [ci_gates.step_name(a) for g in ci_gates.all_groups() for a in g]
    assert ci_gates.wall_times("timeout: 180.0s\npytest 15.5s\n", names) == {"pytest": 15.5}
