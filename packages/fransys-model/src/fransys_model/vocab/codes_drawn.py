"""Model finding codes for things the placement problem left out of the drawing (model-0314)."""

from fransys_model.kernel import CodeInfo, Severity

REFERENCE_OFF_DOCUMENT = "REFERENCE_OFF_DOCUMENT"

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="FUNCTION_NOT_DRAWN",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=(
            "A function of a connected set has no symbol (reason function_without_symbol), so "
            "the layout leaves it out of the drawing. The message names the function and the "
            "reason."
        ),
        fix=('Give the function a part whose kind has a symbol. Write: d.device("K1", "DEMO-RLY-2CO-24")'),
        page="findings-render",
    ),
    CodeInfo(
        code="FUNCTION_NOT_WIRED",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause=("An undeclared function's symbol is on no net, so the page leaves it off (reason function_unwired). The message names the function."),
        fix=('Wire a pin of <subject> to another function, declare it spare, or remove it. Write: d.device("K1", "DEMO-RLY-2CO-24", unused=True)'),
        page="findings-wires",
    ),
    CodeInfo(
        code="NODE_NOT_DRAWN",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=("A net of two or more ends has under two drawn pins, so it is left out. A lone pin gives none. The message names the port."),
        fix="Give the net a second drawn pin. Write: fr.series(a, <subject>)",
        page="findings-wires",
    ),
    CodeInfo(
        code=REFERENCE_OFF_DOCUMENT,
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause=(
            "A printed reference points to a page that no page of its own document holds, and its "
            "text names no document. The message "
            "names the reference, its page and the target page."
        ),
        fix=(
            "Print both drawing sets in one document, or print the target's drawing set in a "
            "document so the reference names it. "
            "Write: fr.document(<preset>, <subject>, cover=<cover>)"
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="SET_WITHOUT_PAGE",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=(
            "A drawing set holds symbols but every net of them has its other end in another "
            "set, so the core path gives it no page. The message names the set."
        ),
        fix=(
            "Put the set's functions in the unit and location of the functions they are wired "
            'to. Write: r = d.location("R", "Room"), then d.device("K1", "DEMO-RLY-2CO-24", location=r) with the same place.'
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="SPARE_FUNCTIONS",
        severity=Severity.INFO,
        stage="render",
        who="note",
        cause=(
            "A function on no net, on an item that has other wired functions or declared `unused=`, is a "
            "spare: it is left off the schematic. One finding per document names the count and the items."
        ),
        fix="Nothing is wrong; wire the function if it is not a spare.",
        page="findings-render",
    ),
    CodeInfo(
        code="SPARE_TERMINALS",
        severity=Severity.INFO,
        stage="render",
        who="note",
        cause=(
            "A terminal none of whose nets has a second end is a spare: it stands in the "
            "terminal list and is not drawn on the schematic. One finding per document names "
            "the count and the strips."
        ),
        fix="Nothing is wrong; wire the terminal if it is not a spare.",
        page="findings-render",
    ),
    CodeInfo(
        code="FED_DEVICE_NOT_PRINTED",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=(
            "A device that a unit's strips feed is drawn in a set of that unit, printed by the document of its place or of "
            "the unit. Two units with documents feed the one device, and no document of its place prints it."
        ),
        fix=(
            "Feed the device from the strips of one unit only, or give its place a document, passing its handle as the subject. "
            "Write: fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, cabinet, cover=cover)"
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="DOCUMENT_SUBJECT_TWICE",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause="Two documents have one subject, a location, a unit or the design root; only the first prints its drawing sets.",
        fix=(
            "Give each document its own location or unit, or keep one document per location or unit. "
            "Write: fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, cabinet, cover=cover)"
        ),
        page="findings-render",
    ),
    CodeInfo(
        code="UNPRINTED_SET",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=("A drawing set has pages but no document prints it, so its items are not in any export."),
        fix=(
            "Add a document for the set's unit or location, passing its handle as the subject, "
            "or nest the unit in one that has one. "
            "A unit whose own release prints it is placed with d.add(<unit>, <tag>, from_release=True). "
            "A by-others set prints on the SYSTEM document: add one, fr.document(fr.DocumentPreset.SYSTEM, ...) with d.project(...). "
            "Write: fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, cabinet, cover=cover)"
        ),
        page="findings-render",
    ),
)
