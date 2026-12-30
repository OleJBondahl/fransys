"""The room a terminal's where-text takes under its tag, reserved before any page exists (R1397, R1883).

A terminal placed more than once prints, under its tag, one line per place `tag_places` names. The pages are unknown when the
tag is measured, so a terminal reserves its widest line, once per place: the highest frame cell of the formats and a page number
of `PAGE_DIGITS` digits (KI-541), or the cable name or stub text another PDF prints instead (R7079, R7455).
"""

from typing import TYPE_CHECKING

from fransys_layout.symbols import text_width_g
from fransys_model.derive import (
    far_pins,
    function_ports,
    port_function,
    position_room,
    prints_where,
    scope_context,
    stub_far,
    stub_texts,
    where_line,
    where_targets,
)
from fransys_model.layout import sheet_for
from fransys_model.vocab import PageKind

from .placement_widest import PAGE_DIGITS, widest_digit

if TYPE_CHECKING:
    from collections.abc import Sequence

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import AspectNode, Function, Terminal, Unit

    from .placement_env import Env

__all__ = ["where_room"]


def _width(env: Env, text: str) -> int:
    return text_width_g(env.library.font, text, height=env.conventions.text_height)


def _widest_line(env: Env, frame: tuple[int, int], digit: str) -> str:
    """The position text symdef measures widest over every frame row: a width, never a character count (TP7)."""
    lines = (position_room(env.model, PAGE_DIGITS, (frame[0], rows), digit) for rows in range(1, frame[1] + 1))
    by_width = {_width(env, text): text for text in lines}
    return by_width[max(by_width)]


def _named_from(
    model: Model, function: Id[Function], ports: Sequence[Id[Terminal]], here: tuple[Id[Unit] | None, Id[AspectNode] | None], near: str
) -> tuple[list[str], int]:
    """The forms a tag in the set `here` may print, `near` standing for a position, and its most lines."""
    forms: list[str] = []
    lines = 0
    for target, scope in where_targets(model, function):
        if (target, scope) == (function, here):
            continue
        if target == function:
            forms += [near, where_line(model, None, ports, "")]
            lines += 1
        else:
            pins = [pin for _, pin in far_pins(model, ports) if port_function(model, pin) == target]
            stubs = stub_texts(model, scope_context(here), stub_far(model, ports, pins), north=False)
            forms += [near, *stubs]
            lines += max(1, len(stubs))
    return forms, lines


def least_line(env: Env, function: Id[Function]) -> str:
    """The shortest where-line `function` can print, page 1 cell 1A: a repeat prints one at least this wide."""
    least = position_room(env.model, 1, (1, 1), "1")
    return where_line(env.model, None, function_ports(env.model, function), least)


def where_room(env: Env, function: Id[Function]) -> str:
    """The tag slot's extra lines: the widest line `tag_places` can give, once per line of the reading set that gives most (R7079)."""
    targets = where_targets(env.model, function)
    ports = function_ports(env.model, function)
    pick = env.kit.get(function)  # a box's own pick holds its members' ports too
    if not targets[1:] or not prints_where(env.model, pick.ports if pick else ports):
        return ""
    sheets = [sheet_for(env.model, kind) for kind in PageKind]
    frame = (max(s.frame_columns for s in sheets), max(s.frame_rows for s in sheets))
    sample = len(position_room(env.model, PAGE_DIGITS, frame, "1"))
    near = where_line(env.model, None, ports, _widest_line(env, frame, widest_digit(env.library, sample)))
    named = [_named_from(env.model, function, ports, here, near) for target, here in targets if target == function]
    by_width = {_width(env, line): line for forms, _ in named for line in forms}
    return ("\n" + by_width[max(by_width)]) * max(count for _, count in named) if by_width else ""
