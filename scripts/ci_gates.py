"""`just ci`: the gates run side by side, each gate's output prints as one block, in order (AW14).

The cheap groups (`check`, `dead-code`, the lean checks) run at once; `cov` with the floors and the internal gate start only when they are green.
Output is captured per gate and printed in the serial order (check, dead-code, cov, cov_floors,
lean hard, enforce, report), so a log reads as before. The exit code is the first failing
gate's; a failure never hides a later block of the same phase.
"""

import json
import os
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, MutableMapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# the ratchets run in the cheap phase, apart from `just cov` (R2270): a red stock stops the run in seconds
RATCHETS = ("uv", "run", "pytest", "-q", "-n", "4", "--override-ini=python_files=test_ratchet_*.py", "tests")

# the gate stops at its first failed test (FAIL-FAST, R3100.2); the daily sweep never runs through here and keeps every failure
COV = ("just", "cov")
# TIER-ORDER (R3102.1): session A runs T0-T2, session B T3 then T4 with coverage appended (one total); each stops at its first failure
SESSIONS = (("T0,T1,T2", "-x -rX"), ("T3,T4", "-x -rX --cov-append"))  # -rX: every log names its XPASS ids (R3469)
TIERS = "FRANSYS_TIERS"  # internal/scripts/tier_plan.py reads it, as a pytest plugin the root conftest loads

_GROUPS: tuple[tuple[tuple[str, ...], ...], ...] = (
    (("just", "check"),),
    (("just", "dead-code"),),
    (RATCHETS,),
    (
        COV,
        (
            "uv",
            "run",
            "python",
            "scripts/cov_floors.py",
            "check",
            ".fransys/coverage.json",
            "coverage-floors.toml",
        ),
    ),
    (("uv", "run", "python", "scripts/lean_check.py", "hard"),),
    (("uv", "run", "python", "scripts/lean_check.py", "enforce"),),
    (("uv", "run", "python", "scripts/lean_check.py", "report"),),
)

Block = tuple[int, bytes]
Groups = tuple[tuple[tuple[str, ...], ...], ...]
Runner = Callable[[list[str], dict[str, str]], tuple[int, str]]

ROOT = Path(__file__).resolve().parents[1]
PYTEST_MARKS = ("cov", "internal-gate")

# Tracked files a test reads as data or at import only; the sweep key (sweep_cache) hashes them.
DATA_GLOBS: tuple[str, ...] = (
    "packages/electrical-symbols/symbols/**",
    "packages/electrical-symbols/build/**",
    "examples/**",
    "**/pyproject.toml",
    "uv.lock",
    "packages/*/src/*/conventions/**",  # module-level tables are read at import only
    "packages/fransys-el/src/*/texts.py",  # the text-placement table, read at import only
    "packages/fransys-model/src/fransys_model/derive/rows.py",  # the same, for the row shapes
)
# Every non-.py file under these is data too (bundle.json, guide pages, fonts, fixtures).
NON_PY_UNDER: tuple[str, ...] = ("packages/*/src/**", "packages/*/tests/**", "tests/**")


# TSR-BASELINE (R4233): each tier session's own pytest child, measured by its rusage (a process-wide RUSAGE_CHILDREN delta would also count the
# internal gate, which runs in a parallel thread); `run_all` prints one `TSR-RECORD` line for the recorder (internal/scripts/tsr_record.py)
MARKER = "TSR-RECORD"
SESSION_CPU: dict[str, dict[str, float]] = {}


def session_of(argv: tuple[str, ...]) -> str | None:
    """The tier list of a session's argv (`FRANSYS_TIERS=...`), None for any other command."""
    return next((a.removeprefix(f"{TIERS}=") for a in argv if a.startswith(f"{TIERS}=")), None)


def run_argv(argv: tuple[str, ...]) -> Block:
    """Run one command; a tier session's children CPU (user, system) and wall seconds are kept in `SESSION_CPU` (where the OS has `wait4`)."""
    session = session_of(argv)
    if session is None or not hasattr(os, "wait4"):
        done = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)  # noqa: S603 -- fixed argv
        return done.returncode, done.stdout
    start = time.monotonic()
    with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:  # noqa: S603 -- fixed argv
        try:
            output = proc.stdout.read() if proc.stdout else b""
            _, status, usage = os.wait4(proc.pid, 0)
        except BaseException:  # an interrupt kills the child, as subprocess.run did
            proc.kill()
            proc.wait()
            raise
        proc.returncode = os.waitstatus_to_exitcode(status)  # wait4 reaped it; Popen.wait must not look again
    SESSION_CPU[session] = {"user_s": round(usage.ru_utime, 3), "sys_s": round(usage.ru_stime, 3), "wall_s": round(time.monotonic() - start, 3)}
    return proc.returncode, output


def run_group(group: tuple[tuple[str, ...], ...]) -> list[Block]:
    """Run one group's commands in order; stop the group at its first failure."""
    blocks: list[Block] = []
    for argv in group:
        blocks.append(run_argv(argv))
        if blocks[-1][0]:
            break
    return blocks


def tsr_marker() -> str | None:
    """The one `TSR-RECORD {json}` line of this run's tier sessions, None when none was measured."""
    if not SESSION_CPU:
        return None
    git = ["git", "rev-parse", "HEAD", "HEAD^{tree}"]
    sha, tree = subprocess.run(git, capture_output=True, text=True, check=False, cwd=ROOT).stdout.split() or ("", "")  # noqa: S603 -- fixed argv
    sessions = {name: SESSION_CPU[tiers] for name, (tiers, _) in zip("AB", SESSIONS, strict=True) if tiers in SESSION_CPU}
    return f"{MARKER} " + json.dumps({"sha": sha, "tree": tree, "cpus": os.cpu_count(), "sessions": sessions}, sort_keys=True)


def tiered(groups: Groups) -> Groups:
    """`groups` with `just cov` run as the two tier sessions."""
    both = tuple(("env", f"PYTEST_ADDOPTS={opts}", f"{TIERS}={tiers}", *COV) for tiers, opts in SESSIONS)
    return tuple(tuple(c for argv in group for c in (both if argv == COV else (argv,))) for group in groups)


def all_groups(root: Path = ROOT) -> Groups:
    """`_GROUPS`, plus the maintainers' gate (`internal-gate`) where the repo has internal/internal.just (R1348); `cov` runs as two tier sessions."""
    internal = (("just", "internal-gate"),)
    return tiered((*_GROUPS, internal) if (root / "internal" / "internal.just").is_file() else _GROUPS)


def runs_pytest(group: tuple[tuple[str, ...], ...]) -> bool:
    """True for the groups that start pytest: `just cov` and the internal gate."""
    return any(mark in argv for argv in group for mark in PYTEST_MARKS)


def pytest_workers(env: MutableMapping[str, str]) -> str:
    """R2270: the workers `just cov` runs on, set from the load unless PYTEST_WORKERS is set; the one line that says why."""
    if "PYTEST_WORKERS" in env:
        return f"pytest workers: {env['PYTEST_WORKERS']} (PYTEST_WORKERS set)"
    if not hasattr(os, "getloadavg"):
        env["PYTEST_WORKERS"] = "6"
        return "pytest workers: 6 (no load average on this platform)"
    load = os.getloadavg()[0]
    env["PYTEST_WORKERS"] = str(max(2, min(6, (os.cpu_count() or 1) - round(load))))
    return f"pytest workers: {env['PYTEST_WORKERS']} (load {load:.1f})"


def run_phase(groups: Groups) -> list[list[Block]]:
    with ThreadPoolExecutor(max(1, len(groups))) as pool:
        return list(pool.map(run_group, groups))


def run_all(groups: Groups | None = None) -> int:
    """Phase 1 runs the cheap gates at once; phase 2, the pytest groups, starts only when phase 1 is green (AWS-COST-1, lint first)."""
    groups = all_groups() if groups is None else groups
    cheap = run_phase(tuple(g for g in groups if not runs_pytest(g)))
    skipped = any(code for blocks in cheap for code, _ in blocks)
    heavy = [] if skipped else run_phase(tuple(g for g in groups if runs_pytest(g)))
    results = iter(cheap), iter(heavy)
    none: list[Block] = []
    code = 0
    for group in groups:
        for returncode, output in next(results[runs_pytest(group)], none):
            sys.stdout.flush()
            sys.stdout.buffer.write(output)
            sys.stdout.buffer.flush()
            code = code or returncode
    if marker := tsr_marker():
        sys.stdout.write(marker + "\n")
    if skipped:
        sys.stdout.write("pytest not started: a lint or lean gate failed; fix it and run again\n")
    return code


def source_files(root: Path) -> list[Path]:
    """Every `.py` under `root/packages/*/src`, sorted: the one walk of the source tree."""
    return sorted(root.glob("packages/*/src/**/*.py"))


def root_owned(rel: str, root: Path) -> bool:
    """Whether the repo path `rel` is the root's own (R4547): outside `examples/` always, under it only in a root workspace member.

    The examples folders belong to the examples export; the members are read from the root `pyproject.toml`.
    """
    if not rel.startswith("examples/"):
        return True
    members = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["uv"]["workspace"]["members"]
    return any(rel.startswith(f"{m}/") for m in members if m.startswith("examples/"))


def test_files(root: Path) -> list[Path]:
    """Every root-owned `.py` under `packages/*/tests`, `tests` and the root-level `*/tests`, sorted: the one walk of the test trees."""
    found = (f for pattern in ("packages/*/tests/**/*.py", "tests/**/*.py", "*/tests/**/*.py") for f in root.glob(pattern))
    return sorted(f for f in found if root_owned(f.relative_to(root).as_posix(), root))


if __name__ == "__main__":
    sys.stdout.write(pytest_workers(os.environ) + "\n")
    sys.exit(run_all())
