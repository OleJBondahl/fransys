"""The `PLACEMENT_PROBLEM` or `SYMBOL_TERMINAL_MISSING` finding of a `ProblemError`, its subjects model Ids (Ruling 28 Q1)."""

from typing import TYPE_CHECKING

from fransys_model.derive import item_functions, subject_part_mpn, symbol_port_subject
lazy from fransys_model.kernel import Finding

from .drawn_finding import drawn_finding
from .placement_ids import symbol_key
from .placement_kit import PortMissingError

if TYPE_CHECKING:
    from fransys_model.kernel import Model

    from .placement_kit import ProblemError

__all__ = ["problem_finding"]


def problem_finding(error: ProblemError, model: Model) -> Finding:
    """One `PLACEMENT_PROBLEM` `ERROR`; its subject is the function whose symbol key `error` names.

    The key-to-Id map is this one: a symbol id is its function's `render_id` (S1). A key that
    names no function of `model`, or no key, leaves the subjects empty. A `PortMissingError` is
    one `SYMBOL_TERMINAL_MISSING` `ERROR` against its port template (decision 0018, model-0283).
    """
    if isinstance(error, PortMissingError):
        mpn = subject_part_mpn(model, error.function)
        mpn = "no part" if mpn is None else mpn
        subject = symbol_port_subject(model, error.function, error.port_name)
        message = (
            f"part {mpn!r}: model port {error.port_name!r} has no port on symbol {error.symbol!r}; name a port the symbol has, or pick another symbol"
        )
        return drawn_finding("SYMBOL_TERMINAL_MISSING", (subject,), message)
    by_key = {symbol_key(model, function): function for members in item_functions(model).values() for function in members}
    subject = by_key.get(error.key) if error.key is not None else None
    return drawn_finding("PLACEMENT_PROBLEM", () if subject is None else (subject,), str(error))
