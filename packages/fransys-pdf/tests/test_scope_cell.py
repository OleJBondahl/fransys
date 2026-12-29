"""The Scope cell of a drawing page prints the full location path (model-0301)."""

from typing import TYPE_CHECKING

import pytest
from _build import document, location, model, project
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES
from connector_builders import make_connector
from options_fixtures import core_options
from plant import Plant
from query_builders import make_part
from test_signed_scope import _nested_cabinet, _schematic_background
from turn_fixtures import marker_views, plain_boxes, views_of

from fransys_layout.core import Box, Facts, Hints, Net, Pin, PinRef, PlacementProblem, Size, Sym, build_flow, order_blocks
from fransys_layout.core.blocks import assign_blocks
from fransys_layout.core.cut import cut_pages
from fransys_model.derive import documents, port_designation, scope_path
from fransys_model.derive.order import in_place_order, natural_key
from fransys_model.kernel import make_id
from fransys_model.vocab.enums import FunctionKind, TerminalBoundary
from fransys_model.vocab.templates import FunctionTemplate, TerminalTemplate

if TYPE_CHECKING:
    from collections.abc import Callable


def _doc(subject):
    return document("d1", pages=CABINET_PAGES, subject=subject, cover="# Cover")


def test_a_sub_place_page_prints_the_full_path_in_the_scope_cell():
    room, cabinet = _nested_cabinet()
    svg = _schematic_background(room, cabinet)
    assert ">+ER+C1</text>" in svg
    assert ">C1</text>" not in svg


def test_a_top_level_place_page_prints_its_one_label_signed():
    room = location("ER", "Electrical room")
    assert ">+ER</text>" in _schematic_background(room)


def test_scope_path_of_a_sub_place_is_the_path_alone():
    room, cabinet = _nested_cabinet()
    doc = _doc(cabinet)
    m = model(room, cabinet, doc)
    record = documents(m)[doc.id]
    assert scope_path(m, record.id) == "+ER+C1"


def test_scope_path_of_a_top_level_place_is_exactly_its_label():
    room = location("ER", "Electrical room")
    doc = _doc(room)
    m = model(room, doc)
    assert scope_path(m, doc.id) == "+ER"


def test_scope_path_of_a_system_document_is_empty_as_the_title_cell_holds_the_project_title():
    doc = document("d1", pages=SYSTEM_PAGES, subject=None, cover="# Cover")
    m = model(project(title="A long project title"), doc)
    assert scope_path(m, doc.id) == ""


def _scope_cell_full_path():
    room, cabinet = _nested_cabinet()
    svg = _schematic_background(room, cabinet)
    assert ">+ER+C1</text>" in svg
    assert ">C1</text>" not in svg
    doc = _doc(cabinet)
    assert scope_path(model(room, cabinet, doc), doc.id) == "+ER+C1"
    top = _doc(room)
    assert scope_path(model(room, top), top.id) == "+ER"


def _designation_scheme():
    plant = Plant()
    item = plant.item("u", designation="U1")
    for c in ("j1", "j2"):
        make_connector(plant, ("u", c), ("P09",), marking=c.upper())
    role = plant.function(item, "q")
    template = FunctionTemplate(
        id=make_id(FunctionTemplate, ("q",)), key=("q",), part=make_part(plant, "cp-q", "CP-q"), name="q", kind=FunctionKind.GENERIC
    )
    plant.add(template)
    named = {}
    for name, connector in (("a", "j1"), ("b", "j2")):
        port_template = TerminalTemplate(
            id=make_id(TerminalTemplate, ("q", name)),
            key=("q", name),
            function=template.id,
            name=name,
            boundary=TerminalBoundary.GENERIC,
            connector=make_id(FunctionTemplate, ("u", connector, "template")),
            connector_pin="P01",
        )
        plant.add(port_template)
        named[name] = plant.port(role, name, template=port_template.id)
    built = plant.model()
    assert port_designation(built, named["a"]) == "-U1-J1:P01"
    assert port_designation(built, named["b"]) == "-U1-J2:P01"


def _number_sort():
    assert in_place_order([(5, 9, "c"), (1, 7, "b1"), (1, 2, "a"), (1, 7, "b2")]) == ("a", "b1", "b2", "c")
    assert sorted(["X10", "X2", "X1"], key=natural_key) == ["X1", "X2", "X10"]


_SWAP = {"A 1": "A 2", "A 2": "A 1", "B 1": "B 1", "B 2": "B 2"}
_IDS = tuple(_SWAP)


def _pages(spelling):
    """The symbols of each page of the cut of four equal symbols, named by the first spelling."""
    items = {"A 1": "I1", "A 2": "I1", "B 1": "I2", "B 2": "I2"}
    box = Box(-20, -20, 40, 40)
    pins = (Pin("e", "E", 20, 0, 0),)
    syms = tuple(
        Sym(spelling[i], "G", {"": Size(16, 8)}, pins, (("e",),), views=views_of(box, box, box, pins, ("R0",)), item=items[i], rank=0) for i in _IDS
    )
    refs = tuple(PinRef(spelling[i], "e") for i in ("A 1", "B 1", "B 2"))
    prob = PlacementProblem(Size(150, 200), syms, (Net("n", refs),), Facts(far_ends=()), Hints())
    opts = core_options(marker_boxes=plain_boxes(marker_views(Box(0, -8, 48, 16))))
    flow = build_flow(prob, opts)
    result = cut_pages(order_blocks(assign_blocks(flow, prob, opts), flow, opts, prob.symbols, ("row_group", "net")), flow, prob, opts)
    back = {new: old for old, new in spelling.items()}
    return {frozenset(back[c.removeprefix("c:").split("#")[0]] for r in p.rows for c in r.columns) for p in result.spec.pages}


def _rank_invariance():
    """Two pages of two whatever the ids are named, and a respelling that keeps their order leaves the split."""
    base = _pages({i: i for i in _IDS})
    assert sorted(len(p) for p in base) == [2, 2]
    assert sorted(len(p) for p in _pages(_SWAP)) == [2, 2]
    assert _pages({i: f"Z{i}" for i in _IDS}) == base


@pytest.mark.rule("ONCE")
@pytest.mark.rule("SAME-BYTES")
@pytest.mark.rule("WORDS")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(_scope_cell_full_path, marks=pytest.mark.rule("SCOPE-CELL-FULL-PATH"), id="SCOPE-CELL-FULL-PATH"),
        pytest.param(_designation_scheme, marks=pytest.mark.rule("DESIGNATION-SCHEME"), id="DESIGNATION-SCHEME"),
        pytest.param(_number_sort, marks=pytest.mark.rule("NUMBER-SORT"), id="NUMBER-SORT"),
        pytest.param(_rank_invariance, marks=pytest.mark.rule("RANK-INVARIANCE"), id="RANK-INVARIANCE"),
    ],
)
def test_names(case: Callable[[], None]) -> None:
    """G11: each member holds under a changed name, path or spelling (`ratchets.toml [law-members]`)."""
    case()
