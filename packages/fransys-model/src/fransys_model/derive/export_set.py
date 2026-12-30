"""The set of exports a write makes (model-0283, R25).

A function of the model and the unit alone: `write` zips the rows with its producers.
"""

from fransys_model.vocab.tables import documents
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Unit
lazy from fransys_model.vocab.document import Document

from .document_pages import drawn_pages
from .document_unit import document_unit
from .export_names import document_export_name, export_name, export_ref
from .facts.house_settings import export_form_of
from .page_reference_text import svg_keys
from .report_scope import boards_in, strips_in
from .rows_export_set import ExportRow
from .unit_racks import unit_racks

__all__ = ["REPORT_KINDS", "export_set"]

# Per kind of the whole-model reports, its extension; `[export] reports` names the kinds a write makes.
_REPORTS = dict.fromkeys(("bom", "plc", "wires", "designations", "cables", "cores", "nets"), "csv") | {"listing": "json"}
# Per-document kinds beside the PDF: `[export] reports` names them too; each is named as its PDF.
_DOCUMENT_KINDS = {"ring_out": "xlsx"}
REPORT_KINDS: tuple[str, ...] = (*_REPORTS, *_DOCUMENT_KINDS)
_OVERVIEW = ("overview", "html")
# (kind, extension) of the per-rack export: `wago-<ref>.xml`, bare `wago.xml` for a root.
_ITEMS = (("wago", "xml"),)
# The lists of every strip and of every board, each one file per write (model-0437).
_LISTS = ("terminals", "connectors")


def _report_rows(model: Model, unit: Id[Unit] | None) -> list[ExportRow]:
    rows = [(kind, _REPORTS[kind]) for kind in export_form_of(model).reports if kind in _REPORTS]
    if unit is None:
        rows.append(_OVERVIEW)
    return [_whole_row(model, unit, kind, ext) for kind, ext in rows]


def _whole_row(model: Model, unit: Id[Unit] | None, kind: str, ext: str) -> ExportRow:
    return ExportRow(export_kind=kind, extension=ext, subject=None, name=export_name(model, unit, ext, kind=kind))


def _list_rows(model: Model, unit: Id[Unit] | None) -> list[ExportRow]:
    """`terminals` when `unit` (the whole model with `None`) has a strip, `connectors` when it has a board."""
    subjects = (strips_in(model, unit), boards_in(model, unit))
    return [_whole_row(model, unit, kind, "csv") for kind, found in zip(_LISTS, subjects, strict=True) if found]


def _item_rows(model: Model, unit: Id[Unit] | None) -> list[ExportRow]:
    return [
        ExportRow(
            export_kind=kind,
            extension=ext,
            subject=rack,
            name=export_name(model, unit, ext, kind=kind, fragment=export_ref(model, rack, unit)),
        )
        for kind, ext in _ITEMS
        for rack in unit_racks(model, unit)
    ]


def _sheet_kinds(model: Model, record: Document, kinds: list[str]) -> list[str]:
    """The per-document kinds `record` gets: none when no page of it is drawn."""
    if not drawn_pages(model, record.id):
        return []
    return kinds


def _page_rows(model: Model, record: Document) -> list[ExportRow]:
    """One SVG and one DXF per drawn page of `record` when `[export]` asks for them (model-0283)."""
    form = export_form_of(model)
    kinds = [(f"page_{ext}", ext) for ext, on in (("svg", form.page_svgs), ("dxf", form.page_dxf)) if on]
    return [
        ExportRow(
            export_kind=kind,
            extension=ext,
            subject=page.id,
            name=document_export_name(record, ext, page=(model, page)),
            key=svg_keys(model, page)[record.id],
        )
        for kind, ext in kinds
        for page in drawn_pages(model, record.id)
    ]


def _document_rows(model: Model, unit: Id[Unit] | None, *, design: bool) -> list[ExportRow]:
    """One PDF per document of `unit` (every document with `unit=None`)."""
    if design and unit is not None:
        return []  # KI-1452 (R375, R3687): a unit design with several instances has no placement-free unit document yet
    entries = documents(model).items()
    if unit is not None:
        entries = [(i, r) for i, r in entries if document_unit(model, r.id) == unit]
    kinds = [kind for kind in export_form_of(model).reports if kind in _DOCUMENT_KINDS]
    rows: list[ExportRow] = []
    for document_id, record in entries:
        rows.append(ExportRow(export_kind="pdf", extension="pdf", subject=document_id, name=document_export_name(record)))
        for kind in _sheet_kinds(model, record, kinds):
            ext = _DOCUMENT_KINDS[kind]
            rows.append(ExportRow(export_kind=kind, extension=ext, subject=document_id, name=document_export_name(record, ext)))
        rows += _page_rows(model, record)
    return rows


def export_set(model: Model, unit: Id[Unit] | None, *, design: bool = False) -> tuple[ExportRow, ...]:
    """Every export a write of `unit` makes (the whole model with `unit=None`), in write order.

    The reports (and the overview for the whole model), one terminal CSV and one connector CSV for
    all strips and boards, one WAGO XML per rack, then one PDF per document, each followed by its per-document kinds
    (`ring_out`, for a document with drawings) and, with `page_svgs`, one SVG per drawn page.
    `design` is true when `unit` stands for a unit design written by release name and placed several times
    (`unit_placed_once` false): it has no per-document rows yet.
    Names are unplaced: the caller puts CSV and XML into `data/`. Two rows may share a name; the caller refuses that.
    """
    return (*_report_rows(model, unit), *_list_rows(model, unit), *_item_rows(model, unit), *_document_rows(model, unit, design=design))
