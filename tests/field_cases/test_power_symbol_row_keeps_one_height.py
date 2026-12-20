"""Field case: a ground symbol on a plug pin, its lead pointing into a PLC output module's box, keeps its row's height.
The bug: a small row gap left no room for the symbol, so it sat on the box edge.
Fixed by layout-0117 (owner's choice G1): a row and its box move apart by whole grids until the symbol clears."""

import fransys as fr
from _drawn_facts import box_boxes, pin_turn, symbol_boxes, symbol_subjects
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import BU

from electrical_symbols import GENERIC_BOX_KEY
from fransys_layout.core.geometry import overlaps, shift
from fransys_model.layout import PowerSymbol, layout_of


@folded
def _build() -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        module = d.device("K1", "DEMO-PLC-DO-2")
        plug = d.device("X1", "DEMO-CONN-2P")
        board = d.device("B1", "DEMO-IO-2X")
    d.ac_supply("MAINS", 230, psu.input["L"], n=psu.input["N"])
    d.dc_supply("S", psu)
    fr.series(plug.x1["1"], module.do_1["1"], wire=(BU, 0.5))
    fr.series(plug.x1["2"], psu.output["-"], wire=(BU, 0.5))
    fr.series(plug.x1["1"], board.x1["1"], wire=(BU, 0.5))
    fr.series(plug.x1["2"], board.x1["2"], wire=(BU, 0.5))
    doc = unit_document(cab)
    return fr.build(d, doc)


def _keepout(cell):
    """The keep-out of the drawn symbol `cell` on its page: a generic box from its sides and offsets, else its library symbol."""
    if cell.key == GENERIC_BOX_KEY:
        names = tuple(dict(cell.sides))
        box = box_boxes(names, tuple(dict(cell.sides)[n] for n in names), tuple(dict(cell.offsets)[n] for n in names))[1]
    else:
        box = symbol_boxes(cell.key, poles=cell.poles, orient=cell.orient)[1]
    return shift(box, cell.x, cell.y)


def _cells(model, tag):
    """The drawn cells of the item `tag`, as (cell, pin page x, pin page y).

    The pin is the port the cell's lead leaves from, else its `out` port.
    """
    found = []
    for cell in symbol_subjects(model):
        if cell.tag == tag:
            port = (cell.leads or ("out",))[0]
            if cell.key == GENERIC_BOX_KEY:
                found.append((cell, cell.x + dict(cell.offsets)[port], cell.y))
            else:
                at = pin_turn(cell.key, port, poles=cell.poles, orient=cell.orient)
                found.append((cell, cell.x + at.dx, cell.y + at.dy))
    return found


def test_the_ground_clears_its_box() -> None:
    """The ground on the plug's pin stands clear of the output module's box."""
    model = _build().model
    k1, _, _ = _cells(model, "K1")[0]
    box = _keepout(k1)
    grounds = [s for s in layout_of(model, PowerSymbol).values() if s.symbol == "ground"]
    jack = [s for s in grounds if (model.key_of(s.port) or ("",))[0] == "G/X1"]
    assert jack
    for one in jack:
        body = shift(symbol_boxes("ground", orient=one.orientation.name)[0], one.x, one.y)
        assert not overlaps(body, box)
