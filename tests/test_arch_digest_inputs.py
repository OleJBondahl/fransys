"""`just arch-digest` builds its own inputs, so an authoring API change turns this red and not the next run (R6547.2)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = [pytest.mark.private_input, pytest.mark.internal_source]  # reads internal/ (R462) and its source (R4160)

# The examples are built from another repository's staged tree, so this builds the script's other cases. A child, as the script
# runs them: its search folders are not on this process's path.
CHILD = """
import sys, arch_digest as a
sys.path[:0] = [str(a.ROOT / sub) for sub in a.SEARCH]
for name, make in a.CASES.items():
    if not name.startswith("example-"):
        make()
        print("BUILT", name)
"""


def test_the_arch_digest_script_builds_its_own_inputs() -> None:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "internal" / "scripts")}
    run = subprocess.run([sys.executable, "-c", CHILD], env=env, capture_output=True, text=True, check=False)  # noqa: S603 - fixed arguments
    assert run.returncode == 0, run.stderr
    assert [line.split()[1] for line in run.stdout.splitlines() if line.startswith("BUILT ")] == ["skid", "cable-page", "card-32"]
