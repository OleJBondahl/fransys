"""Field case: a mate with a nested unit's connector is drawn touching, pin on pin, the board's connector framed (R7301).

A container `JB` holds the plug `X1`; the nested unit `U1` is a board holding the header `J1`."""

from itertools import pairwise
from typing import NamedTuple

import fransys as fr
import pytest
from _drawn_pages import designation_line, drawn_pages, markers_in, ref_texts
from _model_build_cover import unit_document
from _touching import boxes, touching
from fransys.colours import BU


class _One(NamedTuple):
    X: fr.Device


def _unit(name: str, body, number: str = "") -> fr.UnitDef[_One]:
    return fr.unit(f"demo-touch-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX", number=number)(body)


def _wire(u: fr.Design, strip: str, device: fr.Device, pins: str) -> None:
    terminals = u.terminal_strip(strip, "DEMO-TB-2.5", 4)
    for pin in pins:
        fr.series(terminals[int(pin)].outer, device.x1[int(pin)], wire=(BU, 0.5))


def _board(mpn: str = "DEMO-CONN-4P", *, inside: bool = False) -> fr.UnitDef[_One]:
    def board(u: fr.Design) -> _One:
        header = u.device("J1", mpn, interface=True)
        if inside:
            relay = u.device("K1", "DEMO-RLY-2CO-24")
            fr.series(header.x1[1], relay.coil, wire=(BU, 0.5))
            u.unused(relay.co_1, relay.co_2)
        return _One(header)

    return _unit(f"board-{mpn}-{inside}", board, number="TB-1")


def _plug_box(header: fr.UnitDef[_One], *, hung: bool = False, tags: tuple[str, ...] = ("U1",), pins: str = "1234") -> fr.UnitDef[_One]:
    def box(u: fr.Design) -> _One:
        plugs = []
        for n, tag in enumerate(tags, 1):
            plug = u.device(f"X{n}", "DEMO-HSG-4F")
            if hung:
                with u.group("G1", "Controller"):
                    host = u.device("KE1", "DEMO-CTRL-26")
                for k in range(1, 5):
                    fr.series(getattr(host.out, f"OUT{k:02d}"), plug.x1[k], wire=(BU, 0.5))
                u.unused(*[getattr(host.out, f"OUT{k:02d}") for k in range(5, 27)])
            else:
                _wire(u, f"X1{n}", plug, pins)
            fr.mate(plug, u.add(header, tag).X)
            plugs.append(plug)
        return _One(plugs[-1])

    return _unit(f"box-{hung}-{len(tags)}-{pins}", box)


def _built(box: fr.UnitDef[_One], *documents: fr.Draft) -> fr.BuildResult:
    d = fr.design("demo_parts")
    result = fr.build(d, unit_document(d.add(box, "JB")), *documents)
    assert [f.code for f in result.findings if f.severity is not fr.Severity.INFO] == [], result.findings
    return result


@pytest.mark.rule("STRAIGHT")
@pytest.mark.parametrize("pins", [pytest.param("1234", marks=pytest.mark.rule("MATE-TOUCHING"), id="MATE-TOUCHING")])
def test_a_plug_touches_the_header_of_the_board_below(pins: str) -> None:
    result = _built(_plug_box(_board(), pins=pins))
    touching(result, pins=pins)
    assert sum(len(d.wires) for d in drawn_pages(result.model).values()) >= 4


@pytest.mark.parametrize(
    ("own", "parent", "wired"),  # an earth on a bare plugged header pin, stated by the board or its parent (R7536)
    [(True, False, ""), (False, True, ""), (False, True, "X1"), (False, False, ""), (False, True, "J1")],
)
def test_an_earth_on_a_bare_plugged_header_pin_is_drawn_in_the_units_set(*, own: bool, parent: bool, wired: str) -> None:
    def board(u: fr.Design) -> _One:
        header = u.device("J1", "DEMO-HSG-4M", interface=True)
        if own:
            fr.earth(header.x1[3])
        return _One(header)

    def box(u: fr.Design) -> _One:
        plug = u.device("X1", "DEMO-HSG-4F")
        header = u.add(_unit(f"bare-{own}", board, number="TB-1"), "U1").X
        fr.mate(plug, header)
        if wired:  # a wire on J1 ends the lead (R4001)
            _wire(u, "X11", {"X1": plug, "J1": header}[wired], "3")
        if parent:
            fr.earth(header.x1[3])
        return _One(plug)

    pages = sorted(  # per page: has the plug, earth symbols, has a wire (a lead counts)
        (any(h.endswith("-X1") for h in heads), sum(s.key == "protective-earth" for s in d.symbols), bool(d.wires))
        for d, heads in boxes(_built(_unit(f"box-bare-{own}-{parent}-{wired}", box)))
    )
    led = (own or parent) and wired != "J1"
    assert pages == [*([(False, 1, True)] if led else []), (True, 0, bool(wired))]


@pytest.mark.parametrize("tags", [("U1", "U2")])
def test_a_connector_only_board_without_a_document_has_no_page_of_its_own(tags: tuple[str, str]) -> None:
    result = _built(_plug_box(_board(), tags=tags))
    drawings = drawn_pages(result.model).values()
    counts = [sum(designation_line(t.text).endswith("J1") for t in d.texts if t.kind == "TAG") for d in drawings]
    assert sorted(counts) == [2], counts
    assert not [o for d in drawings for o in d.outlines if o.label is None or "drawn in full" in o.label.text]


def test_a_board_wired_inside_shows_only_its_connector_on_the_plugs_page() -> None:
    board = _board(inside=True)
    document = fr.document("board", board.name, pages=(fr.PageKind.SCHEMATIC,))
    result = _built(_plug_box(board), document)
    touching(result)
    pages = [b for _, b in boxes(result)]
    assert [any(h.endswith("-K1") for h in b) for b in pages if any(h.endswith("-X1") for h in b)] == [False]
    ((own, heads),) = [(d, b) for d, b in boxes(result) if not any(x.endswith("-X1") for x in b)]
    assert any(h.endswith("J1") for h in heads), "the board document draws J1"
    assert any(t.text.endswith("-K1") for t in own.texts), "the relay wired inside"
    assert any("-X1" in text for m in markers_in(own) for text in ref_texts(m)), "a flag names the plug"


@pytest.mark.rule("UNIT-OUTLINE")
@pytest.mark.parametrize(("page", "named"), [(fr.PageKind.SCHEMATIC, ", drawn in full in TB-1"), (fr.PageKind.PARTS_LIST, "")])
def test_the_frame_of_a_wired_board_names_the_document_that_draws_it(page: fr.PageKind, named: str) -> None:
    board = _board(inside=True)  # no pin of it touches a plug (R7516)

    def box(u: fr.Design) -> _One:
        header = u.add(board, "U1").X
        _wire(u, "X11", header, "2")
        return _One(header)

    result = _built(_unit("box-named", box), fr.document("board", board.name, pages=(page,)))
    (label,) = [o.label.text for d in drawn_pages(result.model).values() for o in d.outlines if o.label]
    assert label.partition(" rev 1.1")[2] == named


@pytest.mark.rule("UNIT-OUTLINE")
def test_the_board_frame_stands_on_the_mating_edge_and_names_the_document() -> None:
    board = _board(inside=True)
    result = _built(_plug_box(board), fr.document("board", board.name, pages=(fr.PageKind.SCHEMATIC,)))
    edge = touching(result)
    ((outline),) = [o for d in drawn_pages(result.model).values() for o in d.outlines]
    assert edge in {y for _, y in outline.points}
    assert outline.label is not None
    assert "drawn in full in TB-1" in outline.label.text
    drawn = next(d for d in drawn_pages(result.model).values() if d.outlines)
    ring = (*outline.points, outline.points[0])
    lines = [(min(x0, x1), max(x0, x1), y) for (x0, y), (x1, y1) in pairwise(ring) if y == y1]
    boxes_of = [(t.text, t.box) for t in drawn.texts]  # the line is 1 G each side of its edge: a text stands clear of it
    assert [(n, y) for n, b in boxes_of for x0, x1, y in lines if b.x < x1 and x0 < b.x + b.w and b.y - 1 < y < b.y + b.h + 1] == []


def test_a_plug_at_top_level_touches_and_frames_the_board_connector() -> None:
    d = fr.design("demo_parts")
    d.project(title="t", number="n", customer="c", revision=1, author="a")
    d.revision(1, date="2026-02-02", text="First", created="XX")
    plug, board = d.device("X1", "DEMO-HSG-4F"), _board()
    _wire(d, "X11", plug, "1234")
    fr.mate(plug, d.add(board, "U1").X)
    pages = (fr.PageKind.SCHEMATIC,)
    result = fr.build(d, fr.document("system", None, pages=pages), fr.document("board", board.name, pages=pages))
    edge = touching(result)
    ((outline),) = [o for drawn in drawn_pages(result.model).values() for o in drawn.outlines]
    assert edge in {y for _, y in outline.points}


def test_a_two_pin_header_under_a_four_pin_housing_touches_pins_one_and_two() -> None:
    result = _built(_plug_box(_board("DEMO-CONN-2P"), pins="12"))
    touching(result, pins="12")


@pytest.mark.rule("BOX-BY-ITS-PINS")
def test_a_plug_that_hangs_on_a_wider_box_carries_the_header() -> None:
    result = _built(_plug_box(_board(), hung=True))
    touching(result)
    assert any(h.endswith("-KE1") for _, b in boxes(result) for h in b)


def test_a_board_connector_wired_outside_its_board_is_drawn_with_its_wires() -> None:
    def box(u: fr.Design) -> _One:
        header = u.add(_board(), "U1").X
        _wire(u, "X11", header, "12")
        fr.mate(header, plug := u.device("X1", "DEMO-HSG-4F"))
        return _One(plug)

    (page,) = drawn_pages(_built(_unit("box-wired", box)).model).values()
    assert len(page.wires) == 14


def test_a_wired_host_below_its_plug_keeps_its_own_row() -> None:
    def box(u: fr.Design) -> _One:
        one, two = u.add(_board("DEMO-CONN-2P"), "U1").X, u.add(_board(), "U2").X
        fr.mate(x1 := u.device("X1", "DEMO-CONN-2P"), one)
        fr.mate(x2 := u.device("X2", "DEMO-HSG-4F"), two)
        with u.group("G1", "Controller"):
            host = u.device("KE1", "DEMO-CTRL-26")
        for k in range(1, 5):
            fr.series(getattr(host.out, f"OUT{k:02d}"), x2.x1[k], wire=(BU, 0.5))
        u.unused(*[getattr(host.out, f"OUT{k:02d}") for k in range(5, 27)])
        fr.series(x1.x1[1], x2.x1[1], wire=(BU, 0.5))
        fr.series(x1.x1[2], x2.x1[2], wire=(BU, 0.5))
        return _One(x1)

    assert drawn_pages(_built(_unit("box-row", box)).model)
