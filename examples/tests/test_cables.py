"""Cable drawing checks.

It reads `all/`'s `cables.csv` and `cores.csv`, and
checks -W11 and -W21 against E3: four cores from the `-X3` strip to the motor, each core joining
the pump's terminal to the motor pin in E3's order (U to U1, V to V1, W to W1, PE to PE). The
cable and each core end carry the printed designation (`-W11`, `-X3:U:1`, `-M1:U1`); an end is
named by its product designation (`-U1-X3`, `+EXT-M1`). A strip end's pin is its terminal's
bare `group:index` designation (`U:1`); the motor end's is its own port name. The expected
strings stay literals: computing them would test the output against itself.

The can-fail proof (drop one core of -W11 in a scratch copy of `build.py`, confirm this module
fails, undo) is a manual verification done once with `Edit`, not a permanent test.
"""

import csv
from pathlib import Path

import fransys as fr
import pytest

# (cable designation, pump number, motor designation), from E3.
PUMP_CABLES = [("-W11", 1, "-M1"), ("-W21", 2, "-M2")]


def _rows(out_dir: Path, name: str) -> list[dict[str, str]]:
    with (out_dir / "all" / "data" / f"EX-1-v1.7-{name}.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        return list(csv.DictReader(handle))


@pytest.mark.parametrize(("designation", "pump", "motor"), PUMP_CABLES)
def test_motor_cable_ends(
    built: tuple[fr.BuildResult, Path, Path], designation: str, pump: int, motor: str
) -> None:
    """Two ends: the `-X3` strip with the pump's four terminals, and the motor's four pins."""
    _, out_dir, _ = built
    cables = [row for row in _rows(out_dir, "cables") if row["designation"] == designation]
    assert len(cables) == 1, f"expected one cable {designation}, got {len(cables)}"
    assert (cables[0]["from_label"], cables[0]["to_label"]) == ("-U1-X3", f"+EXT{motor}")
    cores = [row for row in _rows(out_dir, "cores") if row["cable"] == designation]
    assert sorted(row["pin_a"] for row in cores) == sorted(
        [f"U:{pump}", f"V:{pump}", f"W:{pump}", f"PE:{pump}"]
    )
    assert sorted(row["pin_b"] for row in cores) == ["PE", "U1", "V1", "W1"]


@pytest.mark.parametrize(("designation", "pump", "motor"), PUMP_CABLES)
def test_motor_cable_cores(
    built: tuple[fr.BuildResult, Path, Path], designation: str, pump: int, motor: str
) -> None:
    """Four cores, numbered 1..4, each joining the `-X3` terminal to the motor pin (E3)."""
    _, out_dir, _ = built
    cores = sorted(
        (row for row in _rows(out_dir, "cores") if row["cable"] == designation),
        key=lambda row: int(row["core"]),
    )
    # The ends keep the authored order: `-U1-X3` first, then the motor (model-0157).
    expected = [
        (str(core), "-U1-X3", f"{phase}:{pump}", f"+EXT{motor}", pin)
        for core, phase, pin in ((1, "U", "U1"), (2, "V", "V1"), (3, "W", "W1"), (4, "PE", "PE"))
    ]
    assert [
        (row["core"], row["end_a"], row["pin_a"], row["end_b"], row["pin_b"]) for row in cores
    ] == expected


def test_system_pdf_written(built: tuple[fr.BuildResult, Path, Path]) -> None:
    """The system document lands in `out/all/` as `system.pdf`."""
    _, out_dir, _ = built
    assert (out_dir / "all" / "system.pdf").is_file()


def test_cable_list_one_row_per_top_level_cable(
    built: tuple[fr.BuildResult, Path, Path],
) -> None:
    """`all/cables.csv`: -W1, -W11, -W21 and the harness cable (-W3), one row each, in natural order, no unit column."""
    _, out_dir, _ = built
    with (out_dir / "all" / "data" / "EX-1-v1.7-cables.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert [row["designation"] for row in rows] == ["-W1", "-W3", "-W11", "-W21"]
    assert not any("unit" in column for column in rows[0])
