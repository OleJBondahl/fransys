"""The rows of the sheet index page: one per sheet, block diagram sheets first (SI2, SI3)."""

from fransys_model.kernel import value
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.layout import Page
lazy from fransys_model.vocab import Document, PageKind

from .harness_blocks import harness_runs, run_label
from .page_headings import diagram_title, harness_drawing_title
from .page_reference_text import page_reference_text, pdf_page
from .page_titles import page_title_forms
from .rows_sheet import DiagramSheet
from .sheets import sheets

_SHEETS = 2  # SI2: the index prints from two sheets


@value
class PageIndexRow:
    """One index row: its title forms, its destination label and its page (`pdf_page`), `None` for a cable run.

    `title` is the longest form and `shorter` the others (`page_title_forms`): the PDF prints
    the first that fits, as the title block does.
    """

    title: str
    shorter: tuple[str, ...]
    destination: str
    page: int | None


def page_index_rows(
    model: Model,
    document: Id[Document],
    kinds: tuple[PageKind, ...],
    diagrams: tuple[DiagramSheet, ...],
) -> tuple[PageIndexRow, ...]:
    """One row per sheet of `sheets`, then one for the cable pages; empty for fewer than two (empty-list rule).

    `document` is the document's id; `diagrams` are every sheet the diagram engine placed.
    """
    found = sheets(model, document, kinds, diagrams)
    cables = PageKind.HARNESS_DRAWING in kinds and bool(harness_runs(model, document, kinds))
    if len(found) + cables < _SHEETS:
        return ()
    # only Typst knows the cable pages' number, as they flow over several
    cable_row = PageIndexRow(title=harness_drawing_title(model), shorter=(), destination=run_label(), page=None)
    return (*(_row(model, document, one) for one in found), *((cable_row,) if cables else ()))


def _row(model: Model, document: Id[Document], sheet: DiagramSheet | Page) -> PageIndexRow:
    forms = (diagram_title(model),) if isinstance(sheet, DiagramSheet) else page_title_forms(model, sheet)
    return PageIndexRow(
        title=forms[0],
        shorter=forms[1:],
        destination=page_reference_text(model, document, sheet),
        page=pdf_page(model, document, sheet),
    )
