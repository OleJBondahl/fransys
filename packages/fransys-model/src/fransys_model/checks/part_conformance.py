"""Validator: an item's functions and ports match its part's templates (design/vocabulary.md 7)."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from fransys_model.derive.facts.children import child_items
from fransys_model.derive.facts.junctions import junction_pins
from fransys_model.derive.facts.roles import function_role, link_role, port_boundary, port_pin_role
from fransys_model.derive.facts.unit_index import unit_index
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import (
    function_templates,
    functions,
    internal_links,
    items,
    parts,
    port_templates,
    terminals,
)
lazy from fransys_model.kernel import Finding, findings_sorted

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab.core import Function, Item, Terminal
    from fransys_model.vocab.templates import FunctionTemplate, InternalLink, TerminalTemplate

ITEM_PART_MISMATCH: Final[str] = "ITEM_PART_MISMATCH"
ITEM_WITHOUT_PART: Final[str] = "ITEM_WITHOUT_PART"
PART_POLE_WITHOUT_SIDE: Final[str] = "PART_POLE_WITHOUT_SIDE"


@dataclass(frozen=True, slots=True)
class _Pairing[I: Function | Terminal, T: FunctionTemplate | TerminalTemplate]:
    """Instances set against the templates they should come from."""

    matched: tuple[tuple[T, I], ...]
    missing: tuple[T, ...]
    repeated: tuple[tuple[T, I], ...]
    extra: tuple[I, ...]


@dataclass(frozen=True, slots=True)
class _Index:
    """The four groupings the check reads, built once per model."""

    templates_of: frozendict[Id[Any], tuple[FunctionTemplate, ...]]
    functions_of: frozendict[Id[Any], tuple[Function, ...]]
    pins_of: frozendict[Id[Any], tuple[TerminalTemplate, ...]]
    ports_of: frozendict[Id[Any], tuple[Terminal, ...]]
    links_of: frozendict[Id[Any], tuple[InternalLink, ...]]


def _group[K, R](records: Iterable[R], key_of: Callable[[R], K]) -> frozendict[K, tuple[R, ...]]:
    grouped: dict[K, list[R]] = {}
    for record in records:
        grouped.setdefault(key_of(record), []).append(record)
    return frozendict({key: tuple(found) for key, found in grouped.items()})


def _pair_up[I: Function | Terminal, T: FunctionTemplate | TerminalTemplate](instances: tuple[I, ...], templates: tuple[T, ...]) -> _Pairing[I, T]:
    """Match each template to its instance: the one with the lowest id; later ones are repeats."""
    by_template = _group(instances, lambda i: i.template)
    known = {template.id for template in templates}
    matched: list[tuple[T, I]] = []
    missing: list[T] = []
    repeated: list[tuple[T, I]] = []
    for template in templates:
        found = by_template.get(template.id, ())
        if not found:
            missing.append(template)
            continue
        matched.append((template, found[0]))
        repeated.extend((template, again) for again in found[1:])
    extra = tuple(instance for instance in instances if instance.template not in known)
    return _Pairing(tuple(matched), tuple(missing), tuple(repeated), extra)


def _mismatch(message: str, *subjects: Id[Any]) -> Finding:
    return finding(ITEM_PART_MISMATCH, subjects, message)


def _differing(*facts: tuple[str, object, object]) -> str:
    """Name the facts, written as (label, instance's, template's), that differ; `""` if none."""
    return " and ".join(label for label, own, declared in facts if own != declared)


def _port_findings(model: Model, item: Item, function: Function, template: FunctionTemplate, index: _Index) -> list[Finding]:
    pins = index.pins_of.get(template.id, ())
    where = f"function {function.name!r} of item {ref(item)}"
    pairing = _pair_up(index.ports_of.get(function.id, ()), pins)
    found = [_mismatch(f"{where} has no port for template {pin.name!r}", item.id, function.id, pin.id) for pin in pairing.missing]
    found += [_mismatch(f"{where} has a second port for template {pin.name!r}", item.id, port.id) for pin, port in pairing.repeated]
    found += [_mismatch(f"{where} has port {port.name!r}, which no port template declares", item.id, port.id) for port in pairing.extra]
    for pin, port in pairing.matched:
        differing = _differing(
            ("name", port.name, pin.name),
            ("boundary", port_boundary(model, port.id), pin.boundary),
            ("pin_role", port_pin_role(model, port.id), pin.pin_role),
            ("marking", port.marking, pin.marking),
        )
        if differing:
            message = f"port {port.name!r} of {where} differs from template {pin.name!r} in {differing}"
            found.append(_mismatch(message, item.id, port.id))
    return found


def _sideless_findings(model: Model, item: Item, function: Function, template: FunctionTemplate, index: _Index) -> list[Finding]:
    """A protecting function's conductive link whose pins state no side is no pole (model-0447, R2051)."""
    if not function_role(model, function.id).protects:
        return []
    part = parts(model)[template.part]
    name = part.mpn or part.key[-1]
    message = f"function {function.name!r} of part {name!r} protects, but a conductive link joins pins that state no side"
    sideless = (link for link in index.links_of.get(template.id, ()) if link_role(model, link.id).joins_net and not link_role(model, link.id).pole)
    return [finding(PART_POLE_WITHOUT_SIDE, (item.id, function.id, link.id), message) for link in sideless]


def _item_findings(model: Model, item: Item, templates: tuple[FunctionTemplate, ...], index: _Index) -> list[Finding]:
    where = f"item {ref(item)}"
    pairing = _pair_up(index.functions_of.get(item.id, ()), templates)
    found = [_mismatch(f"{where} has no function for template {template.name!r}", item.id, template.id) for template in pairing.missing]
    found += [
        _mismatch(f"{where} has a second function for template {template.name!r}", item.id, function.id) for template, function in pairing.repeated
    ]
    found += [
        _mismatch(
            f"{where} has function {function.name!r}, which no function template declares",
            item.id,
            function.id,
        )
        for function in pairing.extra
    ]
    for template, function in pairing.matched:
        differing = _differing(("name", function.name, template.name), ("kind", function.kind, template.kind))
        if differing:
            message = f"function {function.name!r} of {where} differs from template {template.name!r} in {differing}"
            found.append(_mismatch(message, item.id, function.id))
        found += _port_findings(model, item, function, template, index)
        found += _sideless_findings(model, item, function, template, index)
    return found


def _owns_parts(model: Model, item: Id[Item]) -> bool:
    kids = child_items(model, item)
    return bool(kids) and all(items(model)[kid].part is not None for kid in kids)


def check_part_conformance(model: Model) -> tuple[Finding, ...]:
    """Check every `Item` with a `part` has exactly its part's functions and ports.

    `ITEM_PART_MISMATCH` (`ERROR`), one per discrepancy; `ITEM_WITHOUT_PART` (`INFO`): `part=None`, not external,
    a junction or a container of parted children; `PART_POLE_WITHOUT_SIDE` (`ERROR`): a protecting link has no sides.
    """
    index = _Index(
        templates_of=_group(function_templates(model).values(), lambda template: template.part),
        functions_of=_group(functions(model).values(), lambda function: function.item),
        pins_of=_group(port_templates(model).values(), lambda pin: pin.function),
        ports_of=_group(terminals(model).values(), lambda port: port.function),
        links_of=_group(internal_links(model).values(), lambda link: port_templates(model)[link.a].function),
    )
    found: list[Finding] = []
    outside = unit_index(model).external_root
    for item in items(model).values():
        if item.part is None:
            if item.id in outside or item.id in junction_pins(model) or _owns_parts(model, item.id):
                continue
            found.append(
                finding(
                    ITEM_WITHOUT_PART,
                    (item.id,),
                    f"item {ref(item)} has no part: its functions are not checked",
                )
            )
        else:
            found += _item_findings(model, item, index.templates_of.get(item.part, ()), index)
    return findings_sorted(found)
