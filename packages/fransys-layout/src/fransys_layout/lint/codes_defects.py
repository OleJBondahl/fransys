"""Layout's finding codes no consumer acts on: Fransys defects and notes (BUILD-MESSAGES M1)."""

from fransys_model.kernel import CodeInfo, Severity

COULD_NOT_DRAW = "Fransys could not draw this cleanly; please report it with the smallest model"

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="CABLE_UNPLACED",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "The cable placer found no route for the cores of one cable block between its end rows, or its boxes would cross a wire, "
            "so its drawing has no page. The subjects name the unit and the cable."
        ),
        fix=(
            "No call clears this: give the cable fewer cores by splitting them over two d.cable(...) calls, "
            "or end the cores so that they do not cross, then rebuild."
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="DIAGRAM_BOX_OVERLAP",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause="Two boxes of a block diagram or of an overview view, or a tab and a box, overlap.",
        fix="No call clears this: send the smallest model that shows it.",
        page="findings-render",
    ),
    CodeInfo(
        code="DIAGRAM_LABEL_STRUCK",
        severity=Severity.INFO,
        stage="render",
        who="Fransys",
        cause="A line of a block diagram or an overview view passes through a line label.",
        fix=COULD_NOT_DRAW,
        page="findings-render",
    ),
    CodeInfo(
        code="DIAGRAM_LINE_OFF_BOX",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=("A line of a block diagram or an overview view does not end on its box's outline or tab."),
        fix="No call clears this: send the smallest model that shows it.",
        page="findings-render",
    ),
    CodeInfo(
        code="DIAGRAM_LINE_THROUGH_BOX",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause="A line of a block diagram or an overview view crosses a box other than its own two.",
        fix="No call clears this: send the smallest model that shows it.",
        page="findings-render",
    ),
    CodeInfo(
        code="DIAGRAM_LINES_SHARE_TRACK",
        severity=Severity.INFO,
        stage="render",
        who="Fransys",
        cause="Two cables of a block diagram or an overview view run along one track.",
        fix=COULD_NOT_DRAW,
        page="findings-render",
    ),
    CodeInfo(
        code="DIAGRAM_TEXT_OVERLAP",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause="Two texts of a block diagram or an overview view overlap.",
        fix="No call clears this: send the smallest model that shows it.",
        page="findings-render",
    ),
    CodeInfo(
        code="DIAGRAM_UNPLACED",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "The diagram placer found one reading of the unit too tall or too wide for its sheet, or with no track plan for its lines, "
            "so its page has no positions. The subjects name the unit and its first box."
        ),
        fix=(
            "No call clears this: split the unit's boxes over two units, "
            "so that each reading has fewer boxes in a column and fewer lines, then rebuild."
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="OVERVIEW_UNPLACED",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=("The overview placer found no room plan for one view of the system overview, so the page would have no positions for it."),
        fix="No call clears this: send the smallest model that shows it.",
        page="findings-render",
    ),
)
