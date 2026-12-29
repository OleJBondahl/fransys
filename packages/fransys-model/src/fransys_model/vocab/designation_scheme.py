"""`DESIGNATION_SCHEME`: how an IEC 81346 designation is joined, and `SCHEME`, the class-code rules.

One table the model's grammar, the author's tag rules and the parts lint read. Each value is
copied from the site named on it (EL-9 part B); no reader types a sign or a letter set again.
"""

from dataclasses import dataclass
lazy from collections.abc import Iterable

from fransys_model.refdef import STANDARD, Aspect, ClassEntry


@dataclass(frozen=True, slots=True)
class DesignationScheme:
    """The aspects a reference prints, and the one join.

    `reference_aspects` is the order a reference prints its aspect segments (`=` then `+`, before
    the product part).
    """

    reference_aspects: tuple[Aspect, ...]

    def join(self, segments: Iterable[tuple[str, str]], *, bare: bool = False) -> str:
        """The one join: each (sign, label) written out; `bare` leaves the first sign off."""
        pairs = list(segments)
        text = "".join(sign + label for sign, label in pairs)
        return text[len(pairs[0][0]) :] if bare and pairs else text


DESIGNATION_SCHEME = DesignationScheme(
    reference_aspects=(Aspect.FUNCTION, Aspect.LOCATION),
)

# The class-code rules: refdef's STANDARD as it is (R776 Q4, R4761 deleted the A bar and the D, L, V, Y, Z reservation).
# J is added here once (R4764, R4775); a distinct object keeps the twin-door stock.
SCHEME = STANDARD.extend(ClassEntry("J", "connector"))
