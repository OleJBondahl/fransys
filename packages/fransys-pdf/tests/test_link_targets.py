"""PDF-LINK-SELFCHECK: every `link(<target>)` the Typst source emits has a label of that name in the same source (KI-1545)."""

import re
from decimal import Decimal

import fransys_render
from _build import document, drawing_set, layout_page, location, model, source, unit
from fransys_pdf._links import page_links

from electrical_symbols import LIBRARY
from fransys_model.derive import SheetRow, document_sheets_of
from fransys_model.derive.page_nav import PageAnchor, ReferenceLink
from fransys_model.kernel import render_id
from fransys_model.vocab import DocumentPreset

_LINK = re.compile(r"link\(<([^>]+)>")
_LABEL = re.compile(r'#label\("([^"]+)"\)|<([^>\s]+)>(?!,)')


def _targets_without_label(text: str):
    """The link targets of `text` that no label of `text` names."""
    labels = {a or b for a, b in _LABEL.findall(_LINK.sub("", text))}
    return set(_LINK.findall(text)) - labels


def _document_source():
    c1 = location("C1", "First cabinet")
    u = unit("u1", name="pump-cabinet")
    ds = drawing_set("ds1", location=c1, unit=u, number=1)
    pages = (layout_page("a1", drawing_set=ds, number=1), layout_page("a2", drawing_set=ds, number=2))
    doc = document("d1", preset=DocumentPreset.CABINET_SCHEMATIC, subject=u, cover="# Cover", notes=None)
    m = model(c1, u, ds, *pages, doc)
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'
    svgs = {render_id(p.id): svg for p in pages}
    return source(m, doc.id, svgs, fransys_render.sheets(document_sheets_of(m, ()), LIBRARY), diagrams=())


def _page_links_source(*, anchored: bool) -> str:
    sheet = SheetRow(
        width_mm=420, height_mm=297, content_x_mm=15, content_y_mm=10, content_width_mm=390, content_height_mm=250, module_mm=Decimal("2.5")
    )
    links = (ReferenceLink(x=4, y=8, width=40, height=2, target="p2:B2"),)
    anchors = (PageAnchor(label="p2:B2", x=Decimal(15), y=Decimal("41.25")),) if anchored else ()
    return page_links(model(), sheet, links, anchors)


def test_every_page_index_link_of_a_document_names_a_label():
    text = _document_source()
    assert _LINK.findall(text)  # the index links exist, so the check below has something to hold
    assert _targets_without_label(text) == set()


def test_a_reference_link_with_its_anchor_names_a_label():
    assert _targets_without_label(_page_links_source(anchored=True)) == set()


def test_a_reference_link_without_its_anchor_is_found():
    assert _targets_without_label(_page_links_source(anchored=False)) == {"p2:B2"}


def test_a_page_index_link_whose_label_is_removed_is_found():
    text = _document_source()
    target = _LINK.findall(text)[0]
    stripped = re.sub(rf"(?<!link\()<{re.escape(target)}>", "", text)
    assert _targets_without_label(stripped) == {target}
