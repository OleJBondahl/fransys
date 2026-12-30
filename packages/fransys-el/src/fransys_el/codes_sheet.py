"""The codes of a layout hint the drawing does not show (SHEET-HINT, ORDER-DEVICES)."""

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
    CodeInfo(
        code="ORDER_NOT_DRAWN",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause=(
            "A `fr.layout.order` call asks for an order the drawing does not show: one circuit holds both, they stand in two "
            "groups no call orders, a sheet or another order call says otherwise, no drawing set holds both, or a card with "
            "no circuit of its own stands beside the card it is wired to, last in its unit, or in its own place."
        ),
        fix=(
            "Name a function of another circuit on the same drawing set, order two groups that no call orders yet, or change "
            "the sheet or order call that says otherwise. For a card, order the group it stands beside, or remove the pair. "
            "Write: fr.layout.order(pumps, valves)"
        ),
        page="findings-render",
    ),
)
