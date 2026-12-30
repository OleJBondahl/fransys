"""Field case (R7451): `covers` names cables and harnesses; simple cables are told by the core list, not a drawing.
A cable no document draws or lists by core is CABLE_NOT_SHOWN, so nothing vanishes."""

import re
from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
import pypdfium2
import pytest
from fransys.colours import RD

from fransys_model import derive
from fransys_model.vocab.tables import documents

K = fr.PageKind
_PLUG = "DEMO-HSG-4F"
_FRAME_PT = 28  # 10 mm: below it ink is off the frame


class _Made(NamedTuple):
    design: fr.Design
    cable: Any
    harness: fr.Device
    inner: Any
    plug: fr.Device


class _Board(NamedTuple):
    harness: fr.Device


def _design() -> _Made:
    d = fr.design("demo_parts")
    d.project(title="Plant", number="P-1", customer="C", author="XX", revision=1)
    d.revision(1, date="2026-12-01", text="first", created="AB")
    harness = d.harness("WH2")
    near, far = (d.device(f"P{n}", _PLUG, parent=harness, contacts="DEMO-CRIMP-F") for n in (1, 2))
    inner = d.cable("W3", "DEMO-CBL-3X0.34", length_m=1, parent=harness)
    for n in (1, 2, 3):
        inner.core(n, near.x1[n], far.x1[n])
    fr.series(near.x1[4], far.x1[4], wire=(RD, 0.5))
    cable = d.cable("W1", "DEMO-CBL-3X0.34", length_m=1)
    a, b = d.device("P8", _PLUG), d.device("P9", _PLUG)
    for n in (1, 2, 3):
        cable.core(n, a.x1[n], b.x1[n])
    return _Made(d, cable, harness, inner, a)


def _pdf(result: fr.BuildResult, root: Path, name: str) -> pypdfium2.PdfDocument:
    fr.write(result, out_dir=root / "out", intermediates=root / "inter")
    (pdf,) = (root / "out").glob(f"*{name}*.pdf")
    return pypdfium2.PdfDocument(pdf)


def _shown(made: _Made, *drafts: Any) -> list[str]:
    result = fr.build(made.design, *drafts)
    return [f.message.split(" or lists")[0].split()[-1] for f in fr.check(result) if f.code == "CABLE_NOT_SHOWN"]


def test_a_document_over_a_harness_draws_and_lists_it_alone(tmp_path: Path) -> None:
    made = _design()
    named = fr.document("wh2", (made.harness,), pages=(K.HARNESS_DRAWING, K.CORE_LIST))
    cores = fr.document("cores", (made.cable,), pages=(K.CORE_LIST,))
    result = fr.build(made.design, named, cores)
    model = result.model
    rows = {row.name: row.id for row in derive.document_rows(model)}
    runs = derive.harness_runs(model, rows["wh2"], derive.document_page_kinds(model, rows["wh2"]))
    assert [block.line for block in runs or ()] == ["No part number"]
    listed = {name: set(derive.document_scope(model, i).listed_cables) for name, i in rows.items()}
    assert listed == {"wh2": {made.inner.id}, "cores": {made.cable.id}}
    assert all(d.items for d in documents(model).values())
    assert "CABLE_NOT_SHOWN" not in {f.code for f in fr.check(result)}
    pages = [p.get_textpage() for p in _pdf(result, tmp_path, "wh2")]
    text = "".join(page.get_text_range() for page in pages)
    assert "-WH2" in text
    assert "-W1" not in text
    drawing = pages[0]
    block = [drawing.get_charbox(i) for found in re.finditer("-WH2-", drawing.get_text_range()) for i in range(*found.span())]
    assert min(min(box[0], box[1]) for box in block) > _FRAME_PT


def test_one_document_names_the_harness_of_two_instances_absolutely(tmp_path: Path) -> None:
    @fr.unit("demo-harness-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
    def board(u: fr.Design) -> _Board:
        harness = u.harness("WH2")
        near, far = (u.device(f"P{n}", _PLUG, parent=harness, contacts="DEMO-CRIMP-F") for n in (1, 2))
        fr.series(near.x1[4], far.x1[4], wire=(RD, 0.5))
        return _Board(harness)

    d = _design().design
    both = tuple(d.add(board, tag).harness for tag in ("U1", "U2"))
    named = fr.document("both", both, pages=(K.HARNESS_DRAWING, K.CORE_LIST))
    result = fr.build(d, named)
    (document,) = documents(result.model)
    kinds = derive.document_page_kinds(result.model, document)
    runs = derive.harness_runs(result.model, document, kinds)
    assert [block.line for block in runs or ()] == ["No part number"] * 2
    drawing, cores = (page.get_textpage().get_text_range() for page in _pdf(result, tmp_path, "both"))
    for name in ("-U1-WH2-P1", "-U2-WH2-P1"):
        assert name in drawing
        assert name in cores


def test_a_systems_core_list_holds_the_wires_of_an_undrawn_harness() -> None:
    made = _design()
    model = fr.build(made.design, fr.document("system", None, pages=(K.CORE_LIST,))).model
    (document,) = documents(model)
    assert set(derive.document_scope(model, document).listed_cables) == {made.cable.id, made.inner.id}
    assert derive.document_scope(model, document).harnesses == (made.harness.id,)


@pytest.mark.parametrize(
    ("pages", "unshown"),
    [((K.CABLE_LIST,), ["-W1", "-WH2"]), ((K.CORE_LIST,), []), ((K.HARNESS_DRAWING,), [])],
    ids=["cable-list-only", "core-list", "drawing"],
)
def test_a_cable_no_document_draws_or_lists_by_core_is_a_warning(pages: tuple[fr.PageKind, ...], unshown: list[str]) -> None:
    made = _design()
    assert sorted(_shown(made, fr.document("system", None, pages=pages))) == unshown


def test_a_model_with_no_document_has_no_such_warning() -> None:
    assert _shown(_design()) == []


def test_the_cable_of_a_released_unit_is_not_this_models_to_show() -> None:
    class _Board(NamedTuple):
        X9: fr.Device

    @fr.unit("demo-cabled-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
    def board(u: fr.Design) -> _Board:
        cable, a, b = u.cable("W5", "DEMO-CBL-3X0.34", length_m=1), u.device("P1", _PLUG), u.device("P2", _PLUG)
        cable.core(1, a.x1[1], b.x1[1])
        return _Board(u.device("X9", "DEMO-CONN-2P"))

    pages = (K.CABLE_LIST,)
    for from_release, unshown in ((False, ["-U1-W5", "-W1", "-WH2"]), (True, ["-W1", "-WH2"])):
        made = _design()
        made.design.add(board, "U1", from_release=from_release)
        assert sorted(_shown(made, fr.document("system", None, pages=pages))) == unshown


@pytest.mark.parametrize(
    ("covers", "pages", "message"),
    [
        (lambda _: (), (K.CORE_LIST,), "names nothing"),
        (lambda m: (m.cable, m.cable), (K.CORE_LIST,), "twice"),
        (lambda m: (m.plug,), (K.CORE_LIST,), "not a Device"),
        (lambda m: (m.cable, m.design.location("R1", "rack")), (K.CORE_LIST,), "not a Location"),
        (lambda m: (m.inner,), (K.CORE_LIST,), "give WH2 in covers="),
        (lambda m: (m.cable,), (K.SCHEMATIC,), "not SCHEMATIC"),
    ],
    ids=["empty", "twice", "device", "mixed", "cable-of-harness", "page-kind"],
)
def test_a_covers_tuple_is_refused_at_the_call(covers, pages: tuple[fr.PageKind, ...], message: str) -> None:
    made = _design()
    with pytest.raises((fr.FransysError, fr.AuthorError), match=message):
        fr.document("x", covers(made), pages=pages)


@pytest.mark.parametrize("pick", [lambda m: m.inner.id, lambda m: m.plug.id], ids=["cable-of-harness", "plug"])
def test_a_covers_item_id_is_refused_at_the_build(pick) -> None:
    made = _design()
    with pytest.raises(fr.FransysError, match=r"no wire to show for -(P8|WH2-W3): "):
        fr.build(made.design, fr.document("x", (pick(made),), pages=(K.CORE_LIST,)))


def test_a_harness_with_no_wire_is_refused_by_name_and_an_unwired_cable_is_not() -> None:
    made = _design()
    empty = [made.design.harness(tag) for tag in ("WH10", "WH3")]
    bare = made.design.cable("W2", "DEMO-CBL-3X0.34", length_m=1)
    with pytest.raises(fr.FransysError, match="no wire to show for -WH3, -WH10: "):
        fr.build(made.design, fr.document("x", (*empty, bare), pages=(K.CORE_LIST,)))
    made = _design()
    bare = made.design.cable("W2", "DEMO-CBL-3X0.34", length_m=1)
    fr.build(made.design, fr.document("x", (bare,), pages=(K.CORE_LIST,)))
