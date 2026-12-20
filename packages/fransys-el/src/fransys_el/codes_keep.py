"""The code of a kept group that stands on more than one page (LAYOUT-KEEP-TOGETHER)."""

from fransys_model.kernel import CodeInfo, Severity

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="KEEP_TOGETHER_SPLIT",
        severity=Severity.WARNING,
        stage="render",
        who="consumer",
        cause=(
            "A group given `fr.layout.keep_together` stands on more than one page: it is kept in one row only when one row holds it, "
            "or the group spans units. The message names the pages."
        ),
        fix=(
            "Draw on paper A2, make the group smaller, or drop the hint. "
            'Write: [paper] default = "A2" in the settings file, passed as fr.build(settings=fr.settings(path))'
        ),
        page="findings-render",
    ),
)
