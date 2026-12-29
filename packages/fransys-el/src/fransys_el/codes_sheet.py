"""The code of a sheet whose groups stand on more than one page (SHEET-HINT)."""

from fransys_model.kernel import CodeInfo, Severity

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="SHEET_OVERFLOWS",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause=(
            "The groups of one `fr.layout.sheet` call stand on more than one page of one drawing set: no page "
            "holds them all. The message names the groups and the pages."
        ),
        fix="Name fewer groups in the call, or draw on a larger paper with fr.settings(paper=...). Write: fr.layout.sheet(lamps)",
        page="findings-render",
    ),
)
