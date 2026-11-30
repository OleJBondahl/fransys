"""Facet: the signal a non-PLC device's control input or status output carries (R3837)."""

from fransys_model.elecdef import OutputKind, Signal
from fransys_model.kernel import AuthoringKey, Id, Value, record
from fransys_model.vocab.templates import FunctionTemplate


@record(kind="facet.signal", subject="subject", unique=True)
class SignalFacet:
    """Which signal a `signal` function template carries: a PSU's remote input, a drive's status output.

    Example: a PSU's remote-on input carries `signal=Signal.DI`; its status output carries
    `signal=Signal.DO, output=OutputKind.TRANSISTOR`. Never a PLC channel: no allocation reads it.
    """

    id: Id[SignalFacet]
    key: AuthoringKey
    subject: Id[FunctionTemplate]
    signal: Signal
    output: OutputKind | None = None
    ext: frozendict[str, Value] = frozendict()
