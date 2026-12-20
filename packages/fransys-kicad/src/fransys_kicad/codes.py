"""The KiCad check's finding codes (BUILD-MESSAGES M1)."""

from fransys_model.kernel import CodeBook, CodeInfo, Severity

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="NODE_NAME_DUPLICATE",
        severity=Severity.ERROR,
        stage="kicad",
        who="consumer",
        cause="Two or more KiCad netlist nets share a name, so KiCad would merge them on import.",
        fix="No call clears this: rename one of the two supplies that share the name.",
        page="findings-kicad",
    ),
    CodeInfo(
        code="NODE_SINGLE_TERMINAL",
        severity=Severity.INFO,
        stage="kicad",
        who="note",
        cause="A KiCad netlist net has one pin.",
        fix="Nothing is wrong; wire a second end only if one was meant.",
        page="findings-kicad",
    ),
    CodeInfo(
        code="NODE_WITHOUT_COMPONENT",
        severity=Severity.ERROR,
        stage="kicad",
        who="consumer",
        cause=("A netlist pin belongs to an item with no footprint (or is the board's own pin), so KiCad drops it on import."),
        fix=("No call clears this: give the item's part a footprint, or model the connector as a child item with one."),
        page="findings-kicad",
    ),
    CodeInfo(
        code="PAD_ON_MULTIPLE_NODES",
        severity=Severity.ERROR,
        stage="kicad",
        who="consumer",
        cause="One component pad is in more than one KiCad netlist net.",
        fix="No call clears this: fix the wiring so each pad is on exactly one net.",
        page="findings-kicad",
    ),
    CodeInfo(
        code="PART_WITHOUT_FOOTPRINT",
        severity=Severity.INFO,
        stage="kicad",
        who="part author",
        cause="A board item's part has no footprint, so the KiCad netlist omits it.",
        fix="Add a `footprint` to the part's data file.",
        page="findings-kicad",
    ),
    CodeInfo(
        code="TERMINAL_ID_COLLISION",
        severity=Severity.ERROR,
        stage="kicad",
        who="part author",
        cause=(
            "Two pins of one board part would write one KiCad pin id, because KiCad keys a pin by "
            "its name, which is the footprint pad name. A labelled connector may repeat a pin name "
            "in the drawing; the netlist cannot."
        ),
        fix=("No call clears this: rename the part's pins so each is its footprint pad name, in the part file."),
        page="findings-kicad",
    ),
    CodeInfo(
        code="REFERENCE_DUPLICATE",
        severity=Severity.ERROR,
        stage="kicad",
        who="consumer",
        cause="Two board parts share one reference designation in the KiCad netlist.",
        fix=("Give each part a distinct tag, which sets its designation. Write: d.device(<tag>, <mpn>)"),
        page="findings-kicad",
    ),
    CodeInfo(
        code="UNCONNECTED_TERMINAL",
        severity=Severity.INFO,
        stage="kicad",
        who="note",
        cause="A pin of a board part is in no net in the KiCad netlist.",
        fix="Usually nothing to fix unless a connection was meant.",
        page="findings-kicad",
    ),
)

finding = CodeBook(*FINDING_CODES).finding
