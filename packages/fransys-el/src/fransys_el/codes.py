"""Finding codes only the placement core emits: its block and cut stages (layout-0358)."""

from fransys_model.kernel import CodeInfo, Severity

from . import codes_account, codes_block, codes_keep, codes_marker, codes_netlist, codes_set, codes_symbol

_CORE: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="REFERENCE_UNPLACED",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "A reference marker has no place inside the page: every level of its stagger leaves "
            "the content box, so layout draws no marker there; the message names its pin and page."
        ),
        fix="No call clears this: send this finding as a field case; Fransys found no room for this reference on page N.",
        page="findings-render",
    ),
    CodeInfo(
        code="TAG_ACROSS_BODY",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause=(
            "A net joins a pin on one half of a generic box to a column of parts hung on its other half, "
            "so it is drawn as a tag pair, not a wire round the box."
        ),
        fix=("Wire the parts to the box pins in one path. Write: fr.series(<subject>, <other>)"),
        page="findings-render",
    ),
    CodeInfo(
        code="OVERLAP",
        severity=Severity.WARNING,
        stage="render",
        who="Fransys",
        cause=(
            "Two drawn boxes (symbol bodies, and symbols drawn at a pin end such as a power "
            "symbol), a text and a body, or a wire and a text meet on one page; the "
            "message names the page and each member: a text by its string, kind, owner and place, "
            "a wire by its id and net, a body by its key and place."
        ),
        fix="No call clears this: every fact is drawn and only the looks suffer. Report it with the smallest model that shows it.",
        page="findings-render",
    ),
    CodeInfo(
        code="WIRE_OVER_REFERENCE",
        severity=Severity.WARNING,
        stage="render",
        who="Fransys",
        cause=(
            "A wire or a junction dot meets the box of a reference marker on one page, or a wire ends in it; "
            "the message names the marker and its point."
        ),
        fix="No call clears this: every fact is drawn and only the looks suffer. Report it with the smallest model that shows it.",
        page="findings-wires",
    ),
    CodeInfo(
        code="OUT_OF_PAGE",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause="A symbol body or a text lies outside the content box of its page.",
        fix="No call clears this: report it with the smallest model that shows it.",
        page="findings-render",
    ),
    CodeInfo(
        code="LABEL_NO_ROOM",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "A tag, marking or table found no spot free of every outline, wire and text, and the recuts "
            "that asked for room beside its symbol did not free one; the message names the label and the room it needs."
        ),
        fix="No call clears this: send the smallest model that shows the label of <subject>.",
        page="findings-render",
    ),
    CodeInfo(
        code="OUTLINE_NO_ROOM",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "A nested unit stands on its parent's page, but its frame does not fit the page or would hold "
            "another unit's symbol; the unit is drawn with no frame."
        ),
        fix="No call clears this: a Fransys layout limit.",
        page="findings-render",
    ),
    CodeInfo(
        code="OUTLINE_SPLIT",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause="A framed unit's members stand in more than one row of a page, so it draws one frame per row; the message says why.",
        fix=(
            "Where no row holds them, choose paper A2 or give <subject> fewer pins on one drawing; where other symbols "
            'stand between them, no call clears this. Write: [paper] default = "A2" in the settings file, '
            "passed as fr.build(settings=fr.settings(path))"
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="ALIGN_DROPPED",
        severity=Severity.WARNING,
        stage="render",
        who="Fransys",
        cause=(
            "Symbols of a row group or a band rank, mated pins, or the legs of a trunk, "
            "cannot stand level because the stacks in their columns contradict it; "
            "layout dropped the alignment."
        ),
        fix="No call clears this: a Fransys layout limit.",
        page="findings-render",
    ),
    CodeInfo(
        code="CARD_OVERFULL",
        severity=Severity.INFO,
        stage="render",
        who="note",
        cause=("The card of a box is wider than a page; the columns that do not fit stand free of the card on later pages."),
        fix=("Nothing is wrong; each such column is joined to its pin of <subject> by a drawn tag pair."),
        page="findings-render",
    ),
    CodeInfo(
        code="PAGE_OVERFLOW",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=(
            "A row of one block is taller than the page, so it stands on a page of its own. "
            "The message names the drawing set, the page, the row and the devices standing in it, and the overflow in G."
        ),
        fix=(
            "Split <block> into smaller function blocks, or use a taller sheet; "
            "hide the unwired pins of box-drawn devices with u.layout.profile(hide_unused_pins=True). "
            'Write: [paper] default = "A2" in the settings file, '
            "passed as fr.build(settings=fr.settings(path))"
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="FILL_UNDER_MIN",
        severity=Severity.INFO,
        stage="render",
        who="note",
        cause="A page is filled less than the minimum because no cut of the blocks, measured as placed, fills it more.",
        fix="Nothing is wrong; the page holds all it can without splitting a block.",
        page="findings-render",
    ),
    CodeInfo(
        code="HEAD_OFF_LEGS",
        severity=Severity.WARNING,
        stage="render",
        who="Fransys",
        cause="A trunk is cut by a page and its head stands on the page with fewer of its legs.",
        fix="No call clears this: a Fransys layout limit.",
        page="findings-render",
    ),
    CodeInfo(
        code="NO_CELL",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "A symbol is drawn but stands in no cell of any column, or in more cells than it has "
            "elements, so layout places it by no rule; the message names it."
        ),
        fix="No call clears this: a Fransys layout limit.",
        page="findings-render",
    ),
    CodeInfo(
        code="LANE_WIRE_DROPPED",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=(
            "Two consecutive cells of a lane have no pin facing each other, or a facing pin on "
            "no net, so no wire is drawn between them; the message names the cells."
        ),
        fix=("Put the facing pins of <subject> and its neighbour on one net. Write: fr.series(pin_a, pin_b)."),
        page="findings-wires",
    ),
    CodeInfo(
        code="WIRE_MEETS_NODE",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "A fixed wire (a lane wire, join, trunk or drop) meets another net's wire and no "
            "detour exists, so it is drawn as placed; the message names the wire and its ends."
        ),
        fix="No call clears this: a Fransys layout limit.",
        page="findings-wires",
    ),
    CodeInfo(
        code="NO_BLOCK",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=("A box is drawn but belongs to no block, or to more than one, so layout places it by no rule; the message names it."),
        fix=("Wire <subject> to one function block, or remove it. Write: fr.series(a, b, ...) to draw it in a block."),
        page="findings-render",
    ),
    CodeInfo(
        code="BLOCK_NOT_PLACED",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "A block stands in no row of any page, or a whole block in more than one, so layout "
            "draws it by no rule; the message names the block and the stage."
        ),
        fix="No call clears this: send the smallest model that shows it.",
        page="findings-render",
    ),
    CodeInfo(
        code="NOT_SERIES_PARALLEL",
        severity=Severity.INFO,
        stage="render",
        who="note",
        cause="The named symbols are wired as a non-series-parallel region, which no series or parallel holds.",
        fix="Nothing is wrong: the symbols stay drawn, and their wires are routed or drawn as references."
        " CONNECTION_NOT_DRAWN names a wire only if it is left undrawn.",
        page="findings-render",
    ),
    CodeInfo(
        code="WIDER_THAN_PAGE",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=(
            "A row of columns is wider than the page even at its closest spacing. "
            "The message names the drawing set, the page, the row and the devices standing in it, and the overflow in G."
        ),
        fix=(
            "Hide the unwired pins of box-drawn devices with u.layout.profile(hide_unused_pins=True), "
            "split the device over two units, or choose paper A2. "
            'Write: [paper] default = "A2" in the settings file, '
            "passed as fr.build(settings=fr.settings(path))."
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="PLACEMENT_PROBLEM",
        severity=Severity.ERROR,
        stage="render",
        who="Fransys",
        cause=(
            "The placement core cannot take the design, or a set of it; the set draws no page. "
            "The message names the thing and what the core expected."
        ),
        fix='A card under a board part needs d.rack. Write: rack = d.rack("R1"), parent=rack. Otherwise send the smallest model that shows it.',
        page="findings-render",
    ),
)
FINDING_CODES: tuple[CodeInfo, ...] = (
    *_CORE,
    *codes_symbol.FINDING_CODES,
    *codes_netlist.FINDING_CODES,
    *codes_block.FINDING_CODES,
    *codes_keep.FINDING_CODES,
    *codes_marker.FINDING_CODES,
    *codes_set.FINDING_CODES,
    *codes_account.FINDING_CODES,
)
"""The `CodeInfo` rows of the codes only the placement core emits (layout-0358, el-0041).

The mapper `write_findings.kernel_findings` reads them beside `fransys_layout.FINDING_CODES`;
the facade merges them into its registry. A core code the old engines also emit stays in layout.
"""
