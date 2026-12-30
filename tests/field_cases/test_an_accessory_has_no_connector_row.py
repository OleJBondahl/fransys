"""Field case: a tagged hood holds three untagged insert modules declared unused.
The bug: the connector list and its CSV gave each module a row under the hood's tag; the guide says an accessory has none.
Fixed by R7513 addition 1: both leave out `accessory_functions`; the BOM counts the modules."""

from typing import Any, NamedTuple

import fransys as fr
from fransys_reports.csv import connectors_csv

from fransys_model.derive import bom_lines, connector_items, connector_rows, item_designation

_INSERT = "DEMO-CONN-2P"


class _Io(NamedTuple):
    board: Any


@fr.unit("demo-hood", text="x", by="AB", revision=1, interface_version=1, date="2026-01-01")
def _unit(u: Any) -> _Io:
    board = u.device("A1", "DEMO-PCB-IO")
    hood = u.device("H7", "DEMO-FUSE-LINK-4A-T", parent=board)
    for name in ("m1", "m2", "m3"):
        u.device(None, _INSERT, name=name, parent=hood, unused=True)
    u.device("J9", _INSERT, parent=board, unused=True)
    return _Io(board=board)


def test_an_accessory_module_has_no_connector_row_and_stays_on_the_bom() -> None:
    d = fr.design("demo_parts")
    d.add(_unit, "U1")
    model = fr.build(d).model
    assert {item_designation(model, item) for item in connector_items(model)} == {"U1-J9"}
    rows = [row.designation for row in connector_rows(model)]
    assert [("J9" in row, "H7" in row) for row in rows] == [(True, False)]  # a tagged unused connector keeps its row
    text = connectors_csv(model)
    assert "J9" in text
    assert "H7" not in text
    assert next(line.count for line in bom_lines(model) if line.mpn == _INSERT) == 4
