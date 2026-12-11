"""The Get started page's script, which the home page shows, still builds and writes its PDF.

One full build, and the only one in this module, so it takes the few seconds a layout and a PDF
cost: the test would prove nothing with a stubbed build, since a name the surface lost only
"""

import csv
import runpy
import subprocess
import sys
from importlib.resources import files
from itertools import pairwise

import fransys as fr
import pytest
from site_markdown import script_of

from fransys_layout.core import through

SCRIPT = script_of(files("fransys").joinpath("guide", "get-started.md").read_text(encoding="utf-8"))
MAX_LINES = 50


@pytest.fixture
def example(tmp_path):
    """The script saved as `starter.py`, as the page says."""
    path = tmp_path / "starter.py"
    path.write_text(SCRIPT, encoding="utf-8")
    return path


def test_example_stays_short():
    """The home script stays at 50 lines or fewer (raised from 30 for the cabinet unit)."""
    assert len(SCRIPT.splitlines()) <= MAX_LINES


def test_example_writes_a_pdf_into_out(tmp_path, example):
    """Run in a fresh folder, the script exits 0 and leaves a PDF under `out/`."""
    run = subprocess.run(  # noqa: S603  runs the repo's own example script
        [sys.executable, str(example)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert run.returncode == 0, run.stderr
    assert list((tmp_path / "out").glob("*.pdf"))


def test_example_builds_with_no_error_and_no_warning(tmp_path, monkeypatch, example):
    """The cabinet unit has its title and number, so the build holds no ERROR or WARNING."""
    monkeypatch.chdir(tmp_path)
    result = runpy.run_path(str(example))["result"]
    severe = [f.code for f in fr.check(result) if f.severity in (fr.Severity.ERROR, fr.Severity.WARNING)]
    assert severe == []
    struck = [
        s.key
        for drawing in result.drawings.values()
        for s in drawing.symbols
        for _, box in s.slot_ink
        if any(through(a, b, box, (), ()) for w in drawing.wires for a, b in pairwise(w.points) if a != b)
    ]
    assert struck == []


def test_cabinet_bom_holds_no_field_device_and_x1_rows_end_in_pe(tmp_path, monkeypatch, example):
    """The motor and cable stand in the top design; X1 ends in a PE run and part (acc 8)."""
    monkeypatch.chdir(tmp_path)
    result = runpy.run_path(str(example))["result"]
    out = tmp_path / "unit"
    fr.write(result, out, unit="motor-starter")
    bom = (out / "data" / "motor-starter-v1.1-bom.csv").read_text(encoding="utf-8")
    assert "-M1" not in bom
    assert "-W1" not in bom
    rows = (out / "data" / "motor-starter-v1.1-terminals.csv").read_text(encoding="utf-8")
    assert [line.split(",")[0] for line in rows.splitlines()[1:] if line.startswith("-X1:")] == [
        "-X1:1",
        "-X1:2",
        "-X1:3",
        "-X1:PE:1",
    ]
    counts = {r[0]: r[4] for r in list(csv.reader(bom.splitlines()))[1:]}
    assert counts["DEMO-TB-2.5"] == "6"
    assert counts["DEMO-TB-PE-2.5"] == "1"
