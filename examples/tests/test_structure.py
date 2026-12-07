"""Structure checks: what sits outside the cabinet, the cabinet as a unit, the shape of `out/`.

Three things this design decided and nothing else pins down:

- Every item outside the cabinet is at the one location `+EXT` (owner ruling 2026-09-24). No
  location `FLD`, `DB` or `NET` exists, and an item added outside the cabinet at any other
  location fails the first test.
- The cabinet is the unit `pump-cabinet` revision `1.13`, with its thirteen revisions in order, and the
  only unit of the design.
- the two `fr.write` calls produce exactly the two folders `cabinet/` and `all/`, each with
  its own set of files, and no file directly in the root of `out/`.
"""

import csv
import importlib.util
from pathlib import Path

import fransys as fr

# The model's tables are read through `fr.derive`'s top level.
# `fr.derive.units` is the table of `Unit` records; the sorted unit ids are `fr.derive.unit_ids`.
Aspect = fr.derive.Aspect
aspect_nodes = fr.derive.aspect_nodes
items = fr.derive.items
placements = fr.derive.placements
units = fr.derive.units

# Items placed directly at +EXT: the upstream strip, both motors, the Ethernet switch, and
# every cable that runs from the cabinet to something outside it: `-W1`, `-W11`, `-W21` and `-W3`.
EXT_ITEMS = {"X0", "M1", "M2", "W1", "W11", "W21", "K1", "W3"}

CABINET_FILES = {
    "data/pump-cabinet-v1.13-bom.csv",
    "data/pump-cabinet-v1.13-terminals.csv",
    "data/pump-cabinet-v1.13-cables.csv",
    "data/pump-cabinet-v1.13-cores.csv",
    "pump-cabinet-v1.13.pdf",
    "data/pump-cabinet-v1.13-designations.csv",
    "data/pump-cabinet-v1.13-plc.csv",
    "data/pump-cabinet-v1.13-wago-U1.xml",
    "data/pump-cabinet-v1.13-wires.csv",
}
ALL_FILES = {
    "data/EX-1-v1.6-bom.csv",
    "data/EX-1-v1.6-terminals.csv",
    "pump-cabinet-v1.13.pdf",
    "data/EX-1-v1.6-cables.csv",
    "data/EX-1-v1.6-cores.csv",
    "data/EX-1-v1.6-designations.csv",
    "EX-1-v1.6-overview.html",
    "data/EX-1-v1.6-plc.csv",
    "EX-1-v1.6.pdf",
    "data/EX-1-v1.6-wago-PLC-U1-U1.xml",
    "data/EX-1-v1.6-wires.csv",
    "units/pump-cabinet/pump-cabinet-v1.13.pdf",
    "units/pump-cabinet/data/pump-cabinet-v1.13-bom.csv",
    "units/pump-cabinet/data/pump-cabinet-v1.13-cables.csv",
    "units/pump-cabinet/data/pump-cabinet-v1.13-cores.csv",
    "units/pump-cabinet/data/pump-cabinet-v1.13-designations.csv",
    "units/pump-cabinet/data/pump-cabinet-v1.13-plc.csv",
    "units/pump-cabinet/data/pump-cabinet-v1.13-terminals.csv",
    "units/pump-cabinet/data/pump-cabinet-v1.13-wago-U1.xml",
    "units/pump-cabinet/data/pump-cabinet-v1.13-wires.csv",
}
EXPECTED_FILES = {"cabinet": CABINET_FILES, "all": ALL_FILES}


def test_every_item_outside_the_cabinet_is_at_ext(built: tuple[fr.BuildResult, Path, Path]) -> None:
    """The only outside location is `+EXT`, and the items placed directly at it are exactly the expected set.

    Every item without a unit is at `+EXT`, so a new item outside the cabinet at any other
    location fails.
    """
    model = built[0].model
    nodes = aspect_nodes(model)
    locations = {node.label: node for node in nodes.values() if node.aspect is Aspect.LOCATION}
    assert locations, "the model has no location at all"
    old_names = set(locations) & {"FLD", "DB", "NET"}
    assert not old_names, f"locations that are now +EXT: {sorted(old_names)}"
    assert "EXT" in locations, f"no location EXT, only {sorted(locations)}"
    ext = locations["EXT"]

    all_items = items(model)
    placed_at_ext = {
        fr.derive.item_designation(model, placement.item)
        for placement in placements(model).values()
        if placement.node == ext.id
    }
    assert placed_at_ext, "no item is placed at +EXT"
    assert placed_at_ext == EXT_ITEMS, (
        f"items at +EXT differ; missing: {sorted(EXT_ITEMS - placed_at_ext)}, "
        f"unexpected: {sorted(placed_at_ext - EXT_ITEMS)}"
    )

    # The cabinet is a unit with no place of its own, so its items stand at `EXT`; what
    # must not happen is a unit item placed directly at `EXT`.
    at_ext = set(fr.derive.items_at(model, ext.id))
    placed_directly = {
        placement.item for placement in placements(model).values() if placement.node == ext.id
    }
    in_a_unit = {item_id for item_id in placed_directly if all_items[item_id].unit is not None}
    assert not in_a_unit, (
        f"items of a unit placed directly at +EXT: {sorted(fr.derive.item_designation(model, i) for i in in_a_unit)}"
    )
    unitless = {item_id for item_id, item in all_items.items() if item.unit is None}
    assert unitless, "no item without a unit"
    outside_ext = {fr.derive.item_designation(model, item_id) for item_id in unitless - at_ext}
    assert not outside_ext, f"items with no unit and not at +EXT: {sorted(outside_ext)}"


def test_cabinet_is_unit_pump_cabinet_rev_1_12_with_all_revisions(
    built: tuple[fr.BuildResult, Path, Path],
) -> None:
    """`pump-cabinet` rev `1.13` has revisions `1` to `13`, oldest first, and is the only unit.

    The cabinet's `bom.csv` lists the two interface relays and no board part.
    """
    result, out_dir, _ = built
    model = result.model
    by_release_name = {
        fr.derive.unit_release(model, unit.id).name: unit for unit in units(model).values()
    }
    assert set(by_release_name) == {"pump-cabinet"}, sorted(by_release_name)
    cabinet = by_release_name["pump-cabinet"]
    cabinet_release = fr.derive.unit_release(model, cabinet.id)
    assert cabinet_release.revision == 13, f"cabinet revision is {cabinet_release.revision!r}"
    assert cabinet.parent is None, "the cabinet unit must be a top-level unit"

    history = fr.derive.revision_history(model, cabinet.release)
    assert history, "the cabinet unit has no revision history"
    assert [(r.revision, r.date, r.text, r.created) for r in history] == [
        (1, "2026-09-01", "First release", "SK"),
        (2, "2026-09-23", "Overload feedback to the PLC", "SK"),
        (3, "2026-10-02", "TeSys D parts, 24V and GND rails, IEC wire colours", "SK"),
        (4, "2026-10-05", "Unit tags, links, busbars and rail bonds, energy on fed supplies", "SK"),
        (5, "2026-10-06", "Three phases on four terminals each, pump n on terminal n+2", "SK"),
        (
            6,
            "2026-10-06",
            (
                "Owner ruling 2026-10-06, a cabinet is a unit: the place C1 is gone. The change list "
                "reads No changes. because the listing drops a place that holds the whole unit, "
                "baseline L2, kept by design (REL-DIFF-PLACE)"
            ),
            "SK",
        ),
        (7, "2026-10-16", "Re-cut under fransys 0.19.9, drawings redrawn, no design change", "SK"),
        (
            8,
            "2026-10-25",
            "Pump contact blocks LADN22: the running feedback leaves on the block's second make contact, 83-84 (R780)",
            "SK",
        ),
        (
            9,
            "2026-10-26",
            "Terminal strip X01 is X4 and breaker F01 is F1: a tag takes no leading zero (R1114)",
            "SK",
        ),
        (
            10,
            "2026-10-28",
            "No mate, board unit or harness line: the interface relays are wired in the cabinet, and the Ethernet link is a cable (R1216, R1253)",
            "SK",
        ),
        (11, "2026-11-06", "Re-release on Fransys v0.22.6; the design is unchanged (R1807).", "SK"),
        (
            12,
            "2026-12-07",
            "The fuse holder -F1 is one three-pole function and the -X2 24V and GND runs are declared rails (R4705, R4721).",
            "SK",
        ),
        (13, "2026-12-07", "jumper -> bridge listing word, 0.23.63", "SK"),
    ]

    with (out_dir / "cabinet" / "data" / "pump-cabinet-v1.13-bom.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert rows, "the cabinet's bom.csv has no line"
    relays = [row for row in rows if row["mpn"] == "40.61.9.024.1000"]
    assert [(row["count"], row["designations"]) for row in relays] == [("2", "-K1; -K2")], relays
    assert not [row for row in rows if row["mpn"] == "SKX-RIB-2"], (
        "the board is no longer a part of the design"
    )


def test_out_holds_exactly_cabinet_and_all(
    built: tuple[fr.BuildResult, Path, Path],
) -> None:
    """`out/` has the two folders and no file in its root; each folder has exactly its files."""
    _, out_dir, _ = built
    entries = list(out_dir.iterdir())
    assert entries, "the out folder is empty"
    loose_files = sorted(p.name for p in entries if p.is_file())
    assert not loose_files, f"files directly in the out root: {loose_files}"
    assert sorted(p.name for p in entries) == sorted(EXPECTED_FILES), (
        f"folders in the out root: {sorted(p.name for p in entries)}"
    )
    for folder, expected in EXPECTED_FILES.items():
        assert expected, f"no expected file listed for {folder}/"
        found = {
            path.relative_to(out_dir / folder).as_posix()
            for path in (out_dir / folder).rglob("*")
            if path.is_file()
        }
        assert found, f"{folder}/ holds no file"
        assert found == expected, (
            f"{folder}/ differs; missing: {sorted(expected - found)}, "
            f"unexpected: {sorted(found - expected)}"
        )


def _skip_members(parent: Path) -> set[str]:
    """Load `skip_members.py` by path, as the build scripts are loaded, and ask it."""
    spec = importlib.util.spec_from_file_location(
        "skip_members", Path(__file__).resolve().parent.parent / "skip_members.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.skip_members(parent / "pyproject.toml")


def test_root_workspace_members_are_skipped(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.uv.workspace]\nmembers = ["packages/a", "examples/x", "examples/y"]\n'
    )
    assert _skip_members(tmp_path) == {"x", "y"}


def test_nothing_is_skipped_without_a_parent_pyproject(tmp_path: Path) -> None:
    assert _skip_members(tmp_path) == set()
