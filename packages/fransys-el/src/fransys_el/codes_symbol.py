"""The codes of a symbol the drawing cannot bind or find (SYMBOL_TERMINAL_MISSING, UNKNOWN_SYMBOL_KEY)."""

from fransys_model.kernel import CodeInfo, Severity

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="SYMBOL_TERMINAL_MISSING",
        severity=Severity.ERROR,
        stage="render",
        who="consumer",
        cause=("A model port matches no port on its drawn symbol by any of the three binding rules."),
        fix=("Fix the part's port names, or map them with symbol_port keys. Write: symbol_port = 'in' on the port in the part file."),
        page="findings-render",
    ),
    CodeInfo(
        code="UNKNOWN_SYMBOL_KEY",
        severity=Severity.ERROR,
        stage="el",
        who="consumer",
        cause=("A function's chosen symbol key is not in the installed symbol library; it is drawn as a generic box."),
        fix=(
            "Fix the symbol key of <subject> in its rule, choice or part data, or install a "
            "library version that has it. Write: symbol = '<symbol>' in the part file."
        ),
        page="findings-render",
    ),
)
