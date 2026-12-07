"""The code of a reference marker that stands with no clear slot (MARKER-STANDS-BLOCKED)."""

from fransys_model.kernel import CodeInfo, Severity

FINDING_CODES: tuple[CodeInfo, ...] = (
    CodeInfo(
        code="MARKER_STOOD_BLOCKED",
        severity=Severity.INFO,
        stage="render",
        who="Fransys",
        cause=(
            "A reference marker has no clear place on its page, so it stands at its preferred place, where its box meets other ink; "
            "the message names its pin and page. The drawing is complete; the marker is only less tidy."
        ),
        fix="Nothing to do: Fransys steps a stub out to its next free slot where one is left, and a marker is reported only where its side has none.",
        page="findings-render",
    ),
)
