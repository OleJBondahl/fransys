"""The PDF check's finding codes (BUILD-MESSAGES M1)."""

from fransys_model.kernel import CodeBook, CodeInfo, Severity

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="DOCUMENT_EMPTY_LIST",
        severity=Severity.INFO,
        stage="pdf",
        who="note",
        cause=("A document's list page (PLC, terminal, connector, wire-label, designation, cable or parts list) has no rows and is left out."),
        fix="Usually nothing to fix (pdf-0019); add records to show it.",
        page="findings-pdf",
    ),
    CodeInfo(
        code="DOCUMENT_MIXED_SHEET_FORMATS",
        severity=Severity.ERROR,
        stage="pdf",
        who="consumer",
        cause="A document's pages use more than one sheet format.",
        fix=(
            "Give <subject> one sheet format for all its pages. "
            'Write: [paper] default = "A2" in the settings file, '
            "passed as fr.build(settings=fr.settings(path))"
        ),
        page="findings-pdf",
    ),
    CodeInfo(
        code="DOCUMENT_NO_DRAWINGS",
        severity=Severity.ERROR,
        stage="pdf",
        who="consumer",
        cause=(
            "A SCHEMATIC page has no drawing set and the document has no other content page, "
            "or a HARNESS_DRAWING or BLOCK_DIAGRAM page has no cable or diagram, or a drawing "
            "is missing, too large or not drawable yet: interleaved harness cables, or a part line longer than two lines."
        ),
        fix=(
            "No call clears this: add the missing content to <subject> or shorten its texts; split a harness or cable block that is "
            "too wide or not drawable over two d.harness(...) calls."
        ),
        page="findings-pdf",
    ),
    CodeInfo(
        code="DOCUMENT_NO_TOP_LEVEL_CABLES",
        severity=Severity.INFO,
        stage="pdf",
        who="note",
        cause=("A SYSTEM document's HARNESS_DRAWING section has nothing to draw: the model has no top-level cable or harness."),
        fix="Usually nothing to fix: add a top-level cable or harness if one was expected.",
        page="findings-pdf",
    ),
    CodeInfo(
        code="CABLE_NOT_SHOWN",
        severity=Severity.WARNING,
        stage="pdf",
        who="consumer",
        cause="No document draws a cable or harness, or lists its cores.",
        fix=(
            "Add PageKind.CORE_LIST to the document that covers it, or name it in covers= of a document with PageKind.HARNESS_DRAWING. "
            'Write: fr.document("harness WH2", (WH2,), pages=(fr.PageKind.HARNESS_DRAWING,))'
        ),
        page="findings-pdf",
    ),
    CodeInfo(
        code="DRAWING_SET_REPLICA_ONLY",
        severity=Severity.INFO,
        stage="pdf",
        who="note",
        cause="A document's drawing set holds only black-box replicas of another unit's boundary.",
        fix="Usually nothing to fix; add content if a page is intended.",
        page="findings-pdf",
    ),
    CodeInfo(
        code="MARKDOWN_UNSUPPORTED",
        severity=Severity.ERROR,
        stage="pdf",
        who="consumer",
        cause=("A document's cover or notes text uses a Markdown construct the PDF renderer does not support."),
        fix=("No call clears this: rewrite the cover or notes text of <subject> using only the Markdown subset in documents.md."),
        page="findings-pdf",
    ),
    CodeInfo(
        code="TITLE_BLOCK_UNIT_IDENTITY_MISSING",
        severity=Severity.WARNING,
        stage="pdf",
        who="consumer",
        cause=("A unit document's unit has an empty `title` or `number`, so that title-block cell will print empty."),
        fix=("Give the unit release a title and a number. Write: fr.unit(<name>, title=<title>, number=<number>, ...)"),
        page="findings-pdf",
    ),
)

finding = CodeBook(*FINDING_CODES).finding
