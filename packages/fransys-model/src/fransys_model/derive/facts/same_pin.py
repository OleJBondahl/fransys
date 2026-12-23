"""Which ports are one connector pin: the header's, those that name it (`connector =`) and those it `joins`."""

lazy from collections.abc import Container, Iterable

from fransys_model.derive.facts.joins import port_joins
from fransys_model.derive.indexes import build_indexes
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.vocab.tables import functions, port_templates, terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function, Terminal


@digest_cached(DIGEST_CACHE_SIZE)
def claimed_pins(model: Model) -> dict[Id[Terminal], tuple[Id[Function], str]]:
    """Each port whose template names a connector pin, with that item's connector function (none it lacks) and the pin."""
    all_functions = functions(model)
    templates = port_templates(model)
    function_of = {(f.item, f.template): f.id for f in all_functions.values() if f.template is not None}
    found = {}
    for port in terminals(model).values():
        template = None if port.template is None else templates.get(port.template)
        if template is None or template.connector is None or template.connector_pin is None:
            continue
        target = function_of.get((all_functions[port.function].item, template.connector))
        if target is not None:
            found[port.id] = (target, template.connector_pin)
    return found


def pin_port(model: Model, function: Id[Function], pin: str) -> Id[Terminal] | None:
    """`function`'s own port called `pin`: the header port a port naming that pin is counted under."""
    held = build_indexes(model).ports_by_function.get(function, ())
    return next((port for port in held if terminals(model)[port].name == pin), None)


@digest_cached(DIGEST_CACHE_SIZE)
def _pin_groups(model: Model) -> dict[Id[Terminal], list[Id[Terminal]]]:
    """Each port that shares a pin, with the pin's ports: the header's, those that name it (`connector =`) and those it `joins`."""
    claimed = ((pin_port(model, function, pin), port) for port, (function, pin) in claimed_pins(model).items())
    groups = {}
    for header, port in (*claimed, *port_joins(model)):
        if header is not None:
            groups.setdefault(header, [header]).append(port)
    return {each: group for group in groups.values() for each in group}


def same_pin(model: Model, port: Id[Terminal]) -> tuple[Id[Terminal], ...]:
    """`port`, then each other port of its pin, asked from any of them: the one reading of what is on a connector pin."""
    return (port, *(each for each in _pin_groups(model).get(port, ()) if each != port))


def same_pin_in(model: Model, ports: Iterable[Id[Terminal]], among: Container[Id[Terminal]]) -> bool:
    """Whether another port of the pin of one of `ports` is in `among`."""
    return any(each in among for port in ports for each in same_pin(model, port)[1:])
