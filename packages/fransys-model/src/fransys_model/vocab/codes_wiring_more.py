"""More model validator codes about wiring, supplies, PLC and ratings (BUILD-MESSAGES M1)."""

from fransys_model.kernel import CodeInfo, Severity

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="BOARD_SHARES_UNIT",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A board is not the only top-level device of its unit, so it has no unit of its own to draw on.",
        fix=(
            "Make the board its own unit's only top-level device, with its parts as children. "
            'Write: @fr.unit(...) def board(d): b = d.device("A1", "DEMO-PCB-IO") and '
            'd.device("J1", "DEMO-CONN-2P", parent=b) in a unit of their own.'
        ),
        page="findings-validators",
    ),
    CodeInfo(
        code="RATING_STATES_OVER_BUDGET",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=(
            "So many items with a changeover or make-and-break contact share one wired block, or one fault chain, that the rating "
            "or fault check cannot search their states within its budget, so it cannot prove no rating is below the branch or the fault current."
        ),
        fix=(
            "Split the circuits of the named items, joining them through a terminal strip that carries no switched link. "
            'Write: d.terminal_strip("X1", "DEMO-TB-2.5", 4)'
        ),
        page="findings-validators",
    ),
    CodeInfo(
        code="DRAWN_WITH_UNIT_UNWIRED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A by-others item is drawn with a unit, but no wire joins it, or an item under its root, to that unit.",
        fix=('Wire the item to the unit, or remove drawn_with. Write: d.device("M9", None, external=True, pins=("U", "V", "W"))'),
        page="findings-validators",
    ),
    CodeInfo(
        code="RATING_BREAKING_NO_DATA",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause=("A device states breaking points, but none covers the circuit voltage or time constant."),
        fix=(
            "State a breaking point that covers the circuit voltage and time constant. Write:"
            ' breaking_capacity = [{{ nom = "15000 A", at = ["DC", "24 V", '
            '"10 ms"] }}]'
        ),
        page="findings-validators",
    ),
    CodeInfo(
        code="RATING_CURRENT_BELOW_BRANCH",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A function's rated current is below the current its branch can carry.",
        fix=('Use a function rated for the current its branch can carry. Write: current = [{{ nom = "16 A", at = ["DC"] }}]'),
        page="findings-validators",
    ),
    CodeInfo(
        code="RATING_CURRENT_KIND_UNSTATED",
        severity=Severity.WARNING,
        stage="validators",
        who="consumer",
        cause=("A function's part states a voltage rating for AC or for DC only, and the function stands on rails of the other current kind."),
        fix=('State the part\'s voltage rating for the current kind of its rails. Write: voltage = [{{ nom = "24 V", at = ["DC"] }}]'),
        page="findings-validators",
    ),
    CodeInfo(
        code="RATING_VOLTAGE_BELOW_CIRCUIT",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A function's rated voltage is below the voltage that stands across it.",
        fix=('Use a part rated for the voltage that stands across it. Write: voltage = [{{ nom = "24 V", at = ["DC"] }}]'),
        page="findings-validators",
    ),
    CodeInfo(
        code="SUPPLY_DIFFERS",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("Two declarations of one supply name disagree in current or rails."),
        fix=('Declare each supply name once, or twice with identical values. Write: d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))'),
        page="findings-validators",
    ),
    CodeInfo(
        code="WIRE_COLOUR_UNKNOWN",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=("A wire or cable-product core colour is not a recognized IEC 60757 colour code (or combination)."),
        fix=("Use an IEC 60757 code: a base code, two combined, a base with a core number, or SH. Write: d.series(a, b, wire=(fr.colours.BU, 0.75))"),
        page="findings-validators",
    ),
    CodeInfo(
        code="WIRE_ON_TWO_HARNESSES",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A wire joins plugs of two harnesses.",
        fix=("Keep each wire within one harness, or join the two harnesses through a cable. Write: d.pair(a, w1, b)"),
        page="findings-validators",
    ),
    CodeInfo(
        code="WIRE_ROW_UNRESOLVED",
        severity=Severity.ERROR,
        stage="build",
        who="consumer",
        cause=(
            "A series or detail wire was written without a row, and at build end its net carries "
            "no rail of its unit, states no `source_row` and holds no PLC channel signal, or "
            "carries rails of two rows. The message names the net and the wire's two pins."
        ),
        fix=(
            "Give the wire a (colour, size), or a size with a row table; a rail never crosses"
            " a unit boundary. Write: d.series(a, b, wire=(fr.colours.BU, 0.75))"
        ),
        page="findings-build",
    ),
    CodeInfo(
        code="SCREEN_DISABLED",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A cable screen core is connected to a pin; screen connections are refused for now.",
        fix="Leave the screen unconnected: the cable prints as shielded. Write: w1.core(fr.colours.BN, a, b)",
        page="findings-validators",
    ),
    CodeInfo(
        code="SYSTEM_DOCUMENT_NO_PROJECT",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause="A design declares a SYSTEM document and no Project title; the document's heading and where-texts name the title.",
        fix=('Declare the project and its title. Write: d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")'),
        page="findings-validators",
    ),
    CodeInfo(
        code="EXPORT_NAME_CHARACTER",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=(
            "A project number, release name or document cover stem holds a sign character the export file name "
            "would turn into the reference sign, so two names could become one file."
        ),
        fix='Rename it without "=" or "+". Write: d.project(title="Demo plant", number="P-1001", customer="Demo Co", revision=1, author="OJB")',
        page="findings-build",
    ),
    CodeInfo(
        code="NAME_KEY_TWICE",
        severity=Severity.ERROR,
        stage="validators",
        who="consumer",
        cause=(
            "Two nets of one scope, or two items of one scope with an explicit name=, differ only in case or in the designation signs "
            "the export folds, so they would be one name in a file, a net or a signal."
        ),
        fix='Rename one so they differ by more than case or a designation sign. Write: d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))',
        page="findings-build",
    ),
)
