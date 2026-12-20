"""The poles of a function from its own port templates: the one gathering of its pole links.

A function with no pole link falls back on its pins (`poles_of_template`, model-0128).
"""

from typing import TYPE_CHECKING

from fransys_model.derive.facts.part_pins import ordered, pair_of, poles_by_links
from fransys_model.derive.facts.part_poles import poles_of_template
from fransys_model.vocab.tables import function_templates, internal_links, port_templates
lazy from fransys_model.derive.rows_poles import Pole
lazy from fransys_model.kernel import Model
lazy from fransys_model.vocab import Function

if TYPE_CHECKING:
    from collections.abc import Iterable

    from fransys_model.kernel import Id
    from fransys_model.vocab.templates import TerminalTemplate

__all__ = ["function_poles", "poles_of"]


def poles_of(model: Model, own: Iterable[Id[TerminalTemplate]]) -> tuple[Pole, ...]:
    """The poles of a function whose port templates are `own`, in pole order."""
    templates = [port_templates(model)[t] for t in own]
    if not templates:
        return ()
    kind = function_templates(model)[templates[0].function].kind
    return poles_of_template(kind, templates, internal_links(model).values())


def function_poles(model: Model, function: Function) -> tuple[Pole, ...]:
    """The poles of a function: its pole links by role, else every link of its template, in pole order."""
    own = {t.id: t for t in port_templates(model).values() if t.function == function.template}
    links = [k for k in internal_links(model).values() if k.a in own and k.b in own]
    return poles_by_links(links, own) or ordered(pair_of(own[k.a], own[k.b]) for k in links)
