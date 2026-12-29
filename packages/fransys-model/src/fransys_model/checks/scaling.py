"""Validator: an engineering range is on an analogue channel (R1753, model-0425, R1824)."""

from typing import TYPE_CHECKING, Final

from fransys_model.derive.facts.plc_wiring import plc_requests
from fransys_model.derive.facts.roles import function_channel
from fransys_model.vocab.codes import finding
from fransys_model.vocab.facets.scaling import ScalingFacet
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import facets_of
lazy from fransys_model.kernel import Finding, findings_sorted

if TYPE_CHECKING:
    from fransys_model.kernel import Model

# SCALING-UNIT-TYPED (KI-681): the unit is a free string until elecdef `Unit` carries every unit an engineer prints.
SCALING_NOT_ANALOGUE: Final[str] = "SCALING_NOT_ANALOGUE"


def _findings(scale: ScalingFacet, *, analogue: bool) -> list[Finding]:
    """The findings of one `ScalingFacet`; `analogue` says the function it scales is an analogue channel or requests one."""
    who, subjects = ref(scale.subject), (scale.id, scale.subject)
    found: list[Finding] = []
    if not analogue:
        msg = f"{who} is scaled but is not an analogue channel; request it with fr.AI, fr.AO or fr.elecdef.Signal.RTD"
        found.append(finding(SCALING_NOT_ANALOGUE, subjects, msg))
    return found


def check_scaling(model: Model) -> tuple[Finding, ...]:
    """Check each `ScalingFacet`; `SCALING_NOT_ANALOGUE` (`ERROR`).

    The signal is the requesting function's: the request's, else a spare channel function's own.
    """
    requests = plc_requests(model)
    found = []
    for scale in facets_of(model, ScalingFacet).values():
        channel = function_channel(model, scale.subject)
        request = requests.get(scale.subject)
        signal = channel.signal if channel is not None else None if request is None else request.signal
        found += _findings(scale, analogue=signal is not None and signal.analogue)
    return findings_sorted(found)
