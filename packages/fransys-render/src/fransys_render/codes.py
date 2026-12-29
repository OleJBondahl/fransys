"""The render check's finding codes (BUILD-MESSAGES M1)."""

from fransys_model.kernel import CodeBook, CodeInfo, Severity

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="DRAW_PROBLEM",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "A drawing set holds a record the renderer cannot draw, such as an unknown symbol "
            "key or an outline that is not a rectangle; the set draws no page."
        ),
        fix=("No call clears this: send the smallest model that shows it. The message names the record and what the renderer expected."),
        page="findings-render",
    ),
    CodeInfo(
        code="TITLE_BLOCK_NOTICE_OVERFLOW",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause=("The `notice` text passed to `fr.document(notice=)` does not fit the notice cell and would be cut."),
        fix=("Shorten the notice of <subject> to fit its cell. Write: fr.document(<preset>, <subject>, cover=<cover>, notice=<shorter notice>)"),
        page="findings-render",
    ),
    CodeInfo(
        code="TITLE_BLOCK_NO_ROOM",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause=("The sheet format's title-block band is under the required 20mm, or its title block is under the required 97.5mm wide."),
        fix=(
            "Use a sheet format with a taller title-block band or a wider title block. "
            'Write: [paper] default = "A2" in the settings file, '
            "passed as fr.build(settings=fr.settings(path))"
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="TITLE_BLOCK_STACK_OVERLAP",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=("The profile's text height needs a taller title-block band than the sheet format has, so a title-block label overlaps its value."),
        fix=(
            "Use a sheet format whose title-block band is at least the named height, or the "
            'house text height. Write: [paper] default = "A2" in the settings file, '
            "passed as fr.build(settings=fr.settings(path))"
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="TITLE_BLOCK_TEXT_OVERFLOW",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause=(
            "A one-line title-block field (title, number, customer, revision, date, author, "
            "page title, scope or sheet counter) or a label from `[words]` does not fit its cell."
        ),
        fix=(
            "Shorten the field the message names. Write: d.project(title=<shorter text>, "
            "number=<number>, customer=<shorter text>, revision=<n>, author=<shorter text>) "
            "for the title, number, customer, revision or author. For a page title or scope: "
            "d.group(<name>, <shorter text>), d.location(<name>, <shorter text>) or "
            "fr.unit(<name>, title=<shorter text>). For a label or a fixed page title: its [words] entry."
        ),
        page="findings-render",
    ),
)

finding = CodeBook(*FINDING_CODES).finding
