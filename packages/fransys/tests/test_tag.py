"""`fr.tag` gives the whole design's tag of a device, terminal or cable, or an error (R7460)."""

from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from fransys.colours import BU

from fransys_model.kernel import render_id


class Io(NamedTuple):
    K1: fr.Device


@fr.unit("relay-cell", revision=1, interface_version=1, date="2026-01-01", text="issue", by="XX")
def relay_cell(u: fr.Design) -> Io:
    return Io(u.device("K1", "DEMO-RLY-2CO-24"))


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    cover: Path = tmp_path_factory.mktemp("tag") / "cover.md"
    cover.write_text("# Cell\n", encoding="utf-8")
    d = fr.design("demo_parts")
    d.project(title="Cell", number="P-1", customer="Demo Co", revision=1, author="XX")
    d.revision(1, date="2026-01-01", text="First issue", created="XX")
    with d.group("F1", "Control"):
        k1 = d.device("K1", "DEMO-RLY-2CO-24")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    cable = d.cable("W1", "DEMO-CBL-4G1.5")
    fr.series(x1, k1.coil, x1, wire=(BU, 0.75))
    cell = d.add(relay_cell, "U1")
    result = fr.build(d, fr.document("d", None, pages=(fr.PageKind.COVER, fr.PageKind.SCHEMATIC), cover=cover))
    return {"result": result, "k1": k1, "x1": x1, "cell": cell, "cable": cable}


@pytest.mark.parametrize(
    ("pick", "printed"),
    [
        (lambda b: b["k1"], "-K1"),
        (lambda b: b["x1"][1], "-X1:1"),
        (lambda b: b["x1"][1].inner, "-X1:1"),
        (lambda b: b["k1"].coil.A1, "-K1:A1"),
        (lambda b: b["cell"].K1, "-U1-K1"),
        (lambda b: b["cable"], "-W1"),
        (lambda b: render_id(b["k1"].id), "-K1"),
        (lambda b: render_id(b["k1"].coil.A1.id), "-K1:A1"),
    ],
)
def test_a_handle_or_a_data_value_gives_the_printed_tag(built: dict[str, Any], pick: Any, printed: str) -> None:
    assert fr.tag(built["result"], pick(built)) == printed


def test_every_device_a_drawing_row_lists_has_a_tag(built: dict[str, Any]) -> None:
    listed = [x for page in built["result"].drawings.values() for row in page.rows for x in row.devices]
    assert listed
    assert all(fr.tag(built["result"], x).startswith("-") for x in listed)


def _group(b: dict[str, Any]) -> str:
    return next(render_id(i) for i in b["result"].model.origins if i.kind == "aspect_node")


@pytest.mark.parametrize(
    "pick",
    [
        lambda _: "K1",
        lambda _: "-K1",
        _group,
        lambda b: render_id(b["k1"].coil.id),
        lambda b: b["k1"].coil,
        lambda b: b["x1"],
        lambda _: fr.design("demo_parts").device("Q9", "DEMO-RLY-2CO-24"),
    ],
    ids=["name", "designation", "data-group", "data-function", "fn", "strip", "other-design"],
)
def test_anything_else_raises(built: dict[str, Any], pick: Any) -> None:
    with pytest.raises(fr.FransysError, match="has no tag"):
        fr.tag(built["result"], pick(built))
