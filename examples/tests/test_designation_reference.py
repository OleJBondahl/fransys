"""Reference-designation check (release read fixes).

R1: a reference ends with the designation the row prints (`derive.designation.
reference_designation`, folded with its `unit=` form). At an earlier release a terminal's
reference dropped its strip (`-X4:L1:1` read `=SUP+<place>-L1:1`, no `X4:` in it), so this checks
every row of every `designations.csv` -- cabinet and all -- against the row it names,
not against a hardcoded expectation: the fix must hold for every row, not just the ones this
test's author thought to enumerate.
"""

import csv
from pathlib import Path


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _assert_references_end_with_their_designation(path: Path) -> None:
    rows = _read_rows(path)
    assert rows, f"{path} has no rows"
    for row in rows:
        designation = row["designation"]
        reference = row["reference"]
        assert reference.endswith(designation), (
            f"{path}: designation {designation!r} has reference {reference!r}, "
            f"which does not end with it"
        )


def test_cabinet_designations_reference_ends_with_designation(built: tuple) -> None:
    _result, out_dir, _intermediates = built
    _assert_references_end_with_their_designation(
        out_dir / "cabinet" / "data" / "pump-cabinet-v1.13-designations.csv"
    )


def test_all_designations_reference_ends_with_designation(built: tuple) -> None:
    _result, out_dir, _intermediates = built
    _assert_references_end_with_their_designation(
        out_dir / "all" / "data" / "EX-1-v1.6-designations.csv"
    )
