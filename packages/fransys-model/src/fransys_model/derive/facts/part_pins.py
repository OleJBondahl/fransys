"""The one home of the template to elecdef `Terminal` mapping: the throws and the poles a function's links make (R1077, R2046).

A pin is keyed by its printed marking; only the pins a switched link joins are built, so an
unlinked pin's marking never has to be valid. The elecdef throws come back as template ids.
"""

lazy from collections.abc import Collection, Iterable, Mapping

from fransys_model import elecdef
from fransys_model.derive.rows_poles import Pole
from fransys_model.elecdef import Link, LinkKind, Side, TerminalRole, pair_poles, poles, throws
from fransys_model.kernel import Id, ModelError
from fransys_model.vocab.markings import port_order_key
lazy from fransys_model.vocab.templates import InternalLink, TerminalTemplate


def _marking(template: TerminalTemplate) -> str:
    return template.name if template.marking is None else template.marking


_SIDE_ROLES = {Side.A: TerminalRole.LINE, Side.B: TerminalRole.LOAD}


def _pin(marking: str, template: TerminalTemplate) -> elecdef.Terminal:
    """The elecdef terminal of `template`: its stated role, else the line or load role its side gives."""
    return elecdef.Terminal(marking, template.pin_role or _SIDE_ROLES.get(template.side) or TerminalRole.SIGNAL, template.side)


def _join(templates: Mapping[Id[TerminalTemplate], TerminalTemplate], link: InternalLink) -> Link:
    return Link((_marking(templates[link.a]), _marking(templates[link.b])), link.kind, link.closed_at_rest)


def _key(template: TerminalTemplate) -> tuple[str, Side | None]:
    return _marking(template), template.side


def pair_of(a: TerminalTemplate, b: TerminalTemplate, line: TerminalTemplate | None = None) -> Pole:
    """The pole joining `a` and `b`: `line` first when it is one of them, else the end on `Side.A` when exactly one is.

    ELECDEF-POLE-PAIRS: the one pairing rule elecdef `poles` does not give (a pair inside a pin group); it goes with it.
    """
    held = line is a or line is b
    for first, second in ((a, b), (b, a)):
        if first is line if held else (first.side is Side.A and second.side is not Side.A):
            return Pole(first, (first, second))
    first, second = sorted((a, b), key=port_order_key)
    return Pole(None, (first, second))


def ordered(found: Iterable[Pole]) -> tuple[Pole, ...]:
    """The poles in natural order of each pole's markings (9 before 10)."""
    return tuple(sorted(found, key=lambda pole: (min(map(port_order_key, pole.ends)), max(map(port_order_key, pole.ends)))))


def poles_by_links(links: Iterable[InternalLink], templates: Mapping[Id[TerminalTemplate], TerminalTemplate]) -> tuple[Pole, ...]:
    """The poles elecdef `poles` makes of the links of one function: a pair per held link, `line` from its group's stated line pin."""
    own = [link for link in links if link.a in templates and link.b in templates]
    by_key = {_key(templates[end]): templates[end] for link in own for end in (link.a, link.b)}
    pins = tuple(_pin(_marking(t), t) for t in by_key.values())
    found = []
    for pole in poles(pins, tuple(_join(templates, k) for k in own)):
        run = {(pin.marking, pin.side) for pin in pole.terminals}
        top = by_key[(pole.line.marking, pole.line.side)] if pole.line is not None else None
        line = top if top is not None and top.side is Side.A else None
        found += [pair_of(a, b, line) for a, b in ((templates[k.a], templates[k.b]) for k in own) if {_key(a), _key(b)} <= run]
    return ordered(found)


def link_kind(links: Iterable[InternalLink], own: Collection[Id[TerminalTemplate] | None]) -> LinkKind | None:
    """The `LinkKind` of the link joining two of `own`, a terminal's port templates; `None` when no link does."""
    return next((link.kind for link in links if link.a in own and link.b in own), None)


def template_throws(
    templates: Mapping[Id[TerminalTemplate], TerminalTemplate], links: Iterable[InternalLink]
) -> tuple[tuple[Id[TerminalTemplate], Id[TerminalTemplate], bool], ...]:
    """`(common, throw, closed_at_rest)` for each switched link that joins a common to a throw, in elecdef's marking order."""
    switched = [link for link in links if link.kind is LinkKind.SWITCHED]
    by_marking: dict[str, TerminalTemplate] = {}
    for end in {end for link in switched for end in (link.a, link.b)}:
        template = templates[end]
        held = by_marking.setdefault(_marking(template), template)
        if held is not template:
            msg = f"function {template.function}: two pins of a switched link are both marked {_marking(template)!r}"
            raise ModelError(msg)
    built = [_pin(marking, template) for marking, template in by_marking.items()]
    joins = tuple(_join(templates, link) for link in switched)
    return tuple((by_marking[t.common.marking].id, by_marking[t.throw.marking].id, t.closed_at_rest) for t in throws(tuple(built), joins))


def pair_unlinked(templates: Iterable[TerminalTemplate]) -> tuple[Pole, ...]:
    """The poles of pins no pole link joins, by elecdef `pair_poles`: an odd number with the next, any other pin alone `(pin, pin)`."""
    by_key = {_key(t): t for t in templates}
    found = []
    for pole in pair_poles(tuple(_pin(_marking(t), t) for t in by_key.values())):
        first, *rest = (by_key[(pin.marking, pin.side)] for pin in pole.terminals)
        line = by_key[(pole.line.marking, pole.line.side)] if pole.line is not None else None
        found.append(pair_of(first, rest[0], line if line is not None and line.side is Side.A else None) if rest else Pole(None, (first, first)))
    return tuple(found)
