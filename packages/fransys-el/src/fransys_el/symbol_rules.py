"""The default symbol of a function: a first-match table, and the authored choices over it.

A copy of the schematic engine's rule (`conventions/symbols.py`, `stages/resolve._symbol_for`),
kept until the flip (SB9). A kind row, then a state row, as the engine's two lookups combined.
"""

from typing import TYPE_CHECKING, NamedTuple

from fransys_model.derive import protection_symbols
from fransys_model.layout import SymbolChoice, layout_of
from fransys_model.vocab import LINK_STATES

from .placement_ids import symbol_key
from .placement_kit import refuse

if TYPE_CHECKING:
    from collections.abc import Collection

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Function, Part

__all__ = ["Facts", "symbol_for"]

TWO_MAKE_THROWS = "make+make"
BREAK_MAKE_THROWS = "break+make"


class Facts(NamedTuple):
    """What the table reads of one function; a missing value is `None`."""

    kind: str
    rest: str | None
    protection_type: str | None
    gender: str | None
    operated_by: str | None
    port_shape: str = "other"
    link: str = "none"
    throws: str = BREAK_MAKE_THROWS


def port_shape(names: Collection[str]) -> str:
    """`three-phase` when every port name is a motor terminal's, else `other` (R479)."""
    return "three-phase" if names and set(names) <= MOTOR_MAP.keys() else "other"


NO_MAP: frozendict[str, str] = frozendict(dict[str, str]())
# A motor (Ruling 68 A1); the symbol's ports are lower case.
MOTOR_MAP: frozendict[str, str] = frozendict({**{n: n.lower()[0] for n in ("U", "V", "W", "U1", "V1", "W1")}, "PE": "pe"})


class Row(NamedTuple):
    """A symbol, the facts it needs (all must equal), and its port map."""

    symbol: str
    when: tuple[tuple[str, str | None], ...]
    port_map: frozendict[str, str] = NO_MAP


def _kind(symbol: str, kind: str, *more: tuple[str, str | None]) -> Row:
    return Row(symbol, (("kind", kind), *more))


def _operated(symbol: str, operator: str, rest: str) -> Row:
    return _kind(symbol, "switch", ("operated_by", operator), ("rest", rest))


_REST = ("rest", "rest")
_OPERATED = LINK_STATES

TABLE: tuple[Row, ...] = (
    _operated("push-button", "push", "operated"),
    _operated("push-button-break", "push", "rest"),
    _operated("emergency-stop", "mushroom", "rest"),
    _operated("selector-make", "turn", "operated"),
    _operated("selector-break", "turn", "rest"),
    _operated("position-switch-make", "position", "operated"),
    _operated("position-switch-break", "position", "rest"),
    _kind("make-contact", "switch", _OPERATED),
    _kind("break-contact", "switch", _REST),
    _kind("make-contact", "generic", _OPERATED),
    _kind("break-contact", "generic", _REST),
    _kind("operating-device", "coil"),
    _kind("contact-female", "connector", ("gender", "female")),
    _kind("contact-male", "connector", ("gender", "male")),
    _kind("contact", "connector"),
    _kind("two-make-contact", "contact_changeover", ("throws", TWO_MAKE_THROWS)),
    _kind("change-over-contact", "contact_changeover"),
    _kind("break-contact", "contact_break"),
    _kind("make-contact", "contact_make"),
    _kind("circuit-breaker", "protection"),
    _kind("plc-channel", "plc_channel"),
    _kind("make-contact", "switch"),
    # The part-less terminal names its outside port `external`; the symbol's is `s`.
    Row("terminal-fuse", (("kind", "terminal"), ("link", "protective")), frozendict({"internal": "n", "external": "s"})),
    Row("terminal", (("kind", "terminal"),), frozendict({"external": "s"})),
    # A motor (Ruling 68 A1); the symbol's ports are lower case.
    Row(
        "motor-3ph-pe",
        (("kind", "actuator"), ("port_shape", "three-phase")),
        MOTOR_MAP,
    ),
)


def _subject(facts: Facts) -> dict[str, str | None]:
    return {
        "kind": facts.kind,
        "rest": facts.rest or "none",
        "protection_type": facts.protection_type or "none",
        "gender": facts.gender or "none",
        "operated_by": facts.operated_by or "none",
        "port_shape": facts.port_shape,
        "link": facts.link,
        "throws": facts.throws,
    }


def default_row(facts: Facts) -> Row | None:
    """The first row of `TABLE` whose facts all equal `facts`'; `None` draws a labelled box."""
    subject = _subject(facts)
    if subject["kind"] == "protection" and (symbols := protection_symbols(subject["protection_type"])):
        return Row(symbols[0], (("kind", "protection"), ("protection_type", subject["protection_type"])))
    return next((r for r in TABLE if all(subject[k] == v for k, v in r.when)), None)


def _choices_at(model: Model, function: Function, part: Id[Part] | None) -> tuple[list[SymbolChoice], ...]:
    """The authored choices for `function` by specificity: function (or template), part, kind."""
    found = list(layout_of(model, SymbolChoice).values())
    own = [c for c in found if c.function == function.id]
    from_template = [c for c in found if function.template is not None and c.template == function.template]
    return (
        own or from_template,
        [c for c in found if part is not None and c.part == part],
        [c for c in found if c.kind is function.kind],
    )


def symbol_for(model: Model, function: Function, part: Id[Part] | None, facts: Facts) -> tuple[str | None, frozendict[str, str]]:
    """The symbol key (`None`: a box) and the port map of `function`: choice, then the table."""
    for level in _choices_at(model, function, part):
        if len(level) > 1:
            refuse(
                f"function {function.id}",
                "several symbol choices of one specificity apply",
                symbol_key(model, function.id),
            )
        if level:
            return level[0].symbol, level[0].port_map
    row = default_row(facts)
    if row is None:
        return None, NO_MAP
    return row.symbol, row.port_map
