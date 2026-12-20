"""The PE-core fact: a core on a PE-role port must be green-yellow (IEC 60204-1, EARTH-12)."""

lazy from collections.abc import Iterable

from fransys_model.elecdef import TerminalRole, core_colour


def core_on_pe_not_gnye(colour: str, port_roles: Iterable[TerminalRole | None]) -> bool:
    """Whether a core of `colour` lands on a PE-role port without being GNYE.

    A screen (`SH`) is no conductor core and is exempt.
    The author refuses it at the call.
    """
    read = core_colour(colour)
    exempt = read is not None and (read.screen or read.protective)
    return not exempt and any(role is TerminalRole.PE for role in port_roles)
