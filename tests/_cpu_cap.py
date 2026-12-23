"""The per-test CPU cap (SUITE-CUT S9): a test body's own CPU may not pass `ceilings.toml`'s `test_cpu_seconds`.

Only the call phase is charged, so a shared build in a fixture is not (R4990). A test above the limit is listed in `[test_cpu]`
(`path::function`, every parameter of it) at a ceiling that only falls. The cap judges only at a runner speed of 1.0 or more (R6785)."""

import os
import time
import tomllib
import warnings
from pathlib import Path
lazy from collections.abc import Generator

import pytest
from _export_signature import is_export

_ROOT = Path(__file__).resolve().parent.parent


def cap_for(key: str, limit: int, listed: dict[str, int]) -> int:
    """The seconds `key` may use: its listed ceiling, else the limit."""
    return listed.get(key, limit)


def over_cap(key: str, cpu: float, limit: int, listed: dict[str, int]) -> str:
    """The failure message when `cpu` passes the cap of `key`, else the empty string; with no runner speed, or one under 1.0, it only warns."""
    cap = cap_for(key, limit, listed)
    message = f"{key} used {cpu:.1f} CPU-s in its body, over its cap of {cap} s: share its build in a fixture, or cut the case" if cpu > cap else ""
    if message and float(os.environ.get("FRANSYS_RUNNER_SPEED", "0")) < 1.0:
        warnings.warn(f"not judged, this machine is not the cap's judge: {message}", stacklevel=2)
        return ""
    return message


_CEILINGS = {} if is_export() else tomllib.loads((_ROOT / "ceilings.toml").read_text("utf-8"))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Function) -> Generator[None, object, object]:
    """Fail a test whose body used more CPU than its cap."""
    start = time.process_time()
    result = yield
    if _CEILINGS:
        key = f"{item.path.relative_to(_ROOT).as_posix()}::{item.function.__qualname__}"
        if message := over_cap(key, time.process_time() - start, _CEILINGS["limits"]["test_cpu_seconds"], _CEILINGS.get("test_cpu", {})):
            pytest.fail(f"FAILED {message}", pytrace=False)  # the line `ci_log.failed_nodes` reads (R6768)
    return result
