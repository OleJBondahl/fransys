"""The one reader of a reference's kind (layout-0292 b)."""

from __future__ import annotations

from .values import Ref, RefKind, StandClass

#: The reference kinds whose ends stand and fail alone; any other kind keeps all its ends or none (R1566, R4042).
#: In declaration order, so a consumer that iterates it gets one fixed order.
LONE_KINDS: tuple[RefKind, ...] = (RefKind.STUB, RefKind.COPY)


def kind_of(ref: Ref) -> RefKind:
    """A class pattern, so no `.kind` attribute read is spread about the stages."""
    match ref:
        case Ref(kind=kind):
            return kind


def pin_led(kind: RefKind, stand: StandClass) -> bool:
    """True for a marker a lead is drawn to from its pin wherever it stands; an arrow has its own wire."""
    return kind is not RefKind.ARROW and stand is StandClass.PIN
