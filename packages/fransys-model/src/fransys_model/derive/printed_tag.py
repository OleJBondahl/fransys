"""The text a drawn symbol's tag label prints: a pin's, a terminal's point, a component's, or a run's strip tag."""

from typing import TYPE_CHECKING, cast

from fransys_model.derive.designation import port_designation
from fransys_model.derive.designation_label import own_label
from fransys_model.derive.facts.children import child_items
from fransys_model.derive.facts.house_settings import export_form_of
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.roles import function_role
from fransys_model.derive.facts.strips import strip_of
from fransys_model.derive.kinds import only_connectors
from fransys_model.derive.location_text import shared_name_place
from fransys_model.derive.placement_reads import function_item, has_function, item_functions, port_function
from fransys_model.derive.tag_text import run_point_text, strip_tag_text, tag_text
from fransys_model.derive.texts.core_text import quantity_text
from fransys_model.elecdef import Current
from fransys_model.elecdef import Unit as SiUnit
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.vocab.facets.rating import OperatingFacet, PartRatingFacet, RatingFacet
from fransys_model.vocab.tables import boundaries, facets_of, functions, items, parts
lazy from fransys_model.elecdef import Range, Rating
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function, Terminal, Unit
lazy from fransys_model.vocab.operating import Operating

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

__all__ = ["printed_strip_tag", "printed_tag"]


def _function(model: Model, key: Id[Function] | Id[Terminal]) -> Id[Function] | None:
    """The key as a function when the model has it, else the function of a pin's port."""
    function = cast("Id[Function]", key)
    return function if has_function(model, function) else port_function(model, cast("Id[Terminal]", key))


@digest_cached(DIGEST_CACHE_SIZE)
def _interface_names(model: Model) -> Mapping[Id[Function], str]:
    """The first non-empty interface name of each function, from one pass over the boundaries."""
    names: dict[Id[Function], str] = {}
    for b in boundaries(model).values():
        if b.name:
            names.setdefault(b.function, b.name)
    return names


def _interface_name(model: Model, function: Id[Function]) -> str:
    """The name the unit's interface gave `function`, when it differs from its designation's last-level text, else empty."""
    name = _interface_names(model).get(function, "")
    return "" if name == own_label(model, functions(model)[function].item) else name


@digest_cached(DIGEST_CACHE_SIZE)
def _facets(model: Model) -> tuple[Mapping[object, Operating], Mapping[object, Rating], Mapping[object, Rating]]:
    """The operating envelope and the rating of each template, and the rating of each part, from one pass per model."""
    return (
        {f.subject: f.operating for f in facets_of(model, OperatingFacet).values()},
        {f.subject: f.rating for f in facets_of(model, RatingFacet).values()},
        {f.subject: f.rating for f in facets_of(model, PartRatingFacet).values()},
    )


def _printed(figure: Range, unit: SiUnit, *, ac_dc: bool) -> str:
    """One range's nominal as printed, with AC or DC when `ac_dc` and stated; empty when it states no nominal."""
    if figure.nom is None:
        return ""
    current = figure.at.get(Current) if ac_dc else None
    return quantity_text(figure.nom.to(unit).value, unit.symbol) + (f" {current.name}" if isinstance(current, Current) else "")


def _texts(sources: Iterable[tuple[Range, ...]], unit: SiUnit, *, ac_dc: bool = False) -> set[str]:
    """What each range of the first source that states any prints."""
    return {_printed(figure, unit, ac_dc=ac_dc) for figure in next((found for found in sources if found), ())}


def _stated(model: Model, function: Id[Function]) -> set[str]:
    """Every text `function` states for its figure: a protection's current, a coil's or load's voltage (DC4', R6601)."""
    record = functions(model)[function]
    if (unit := function_role(model, function).figure) is None:
        return set()
    operating, rated, of_part = _facets(model)
    item = items(model)[record.item]
    own = [r for r in (rated.get(record.template), of_part.get(item.part)) if r]
    if unit is SiUnit.A:
        links = (items(model)[c] for c in child_items(model, item.id) if not item_functions(model).get(c))
        fitted = {text for link in links if (r := of_part.get(link.part)) for text in _texts((r.current,), unit)}
        return fitted or _texts((r.current for r in own), unit)
    return _texts((r.voltage for r in (operating.get(record.template), *own) if r), unit, ac_dc=True)


def _figure(model: Model, drawn: Iterable[Id[Function]]) -> str:
    """The rating a device caption prints for the `drawn` functions: the one text all their figures print, else empty (R6655)."""
    texts = {text for function in drawn for text in _stated(model, function)}
    return texts.pop() if len(texts) == 1 else ""


def tag_lines(model: Model, function: Id[Function], *, unit: Id[Unit] | None = None, boxed: bool = False) -> tuple[str, ...]:
    """The lines of a component's tag slot: its designation, then its part's value when it has one (VALUE-TEXT, R4190).

    A generic box (`boxed`) adds, when not empty, the authored `description=` (never the part's text, R5321), the interface name if it differs,
    the MPN of a connector (CB4) and the value. `[export] device_caption` gives every symbol `description=` and a missing value's rating (R6601).
    """
    item = items(model)[functions(model)[function].item]
    record = parts(model)[item.part] if item.part else None
    mpn, value = (record.mpn, record.value) if record else ("", "")
    caption = export_form_of(model).device_caption
    drawn = item_functions(model)[item.id] if boxed else (function,)  # a box speaks for every function of its item
    value = value or (_figure(model, drawn) if caption else "")
    if boxed:
        heads = (item.description, _interface_name(model, function), mpn if only_connectors(model, item.id) else "", value)
    else:
        heads = (item.description if caption else "", value)
    return (tag_text(model, function, unit=unit), *(line for line in heads if line))


def printed_tag(model: Model, key: Id[Function] | Id[Terminal], *, unit: Id[Unit] | None = None, alone: bool = False, boxed: bool = False) -> str:
    """The tag a symbol of `key` (a function, or a connector pin's port) prints in the drawing set of `unit` (`None`: whole model).

    A pin prints its designation (`-X5:2`); a strip terminal its own point (`L2:1`), or, `alone` in its run, its full tag.
    A symbol drawn as a generic box (`boxed`) prints the lines of `tag_lines` for one.
    """
    if not has_function(model, cast("Id[Function]", key)) and not boxed:
        pin = cast("Id[Terminal]", key)
        return shared_name_place(model, item_of_port(model, pin), unit) + port_designation(model, pin, unit=unit)
    function = cast("Id[Function]", _function(model, key))
    if alone or not strip_of(model, function_item(model, function)):
        return "\n".join(tag_lines(model, function, unit=unit, boxed=boxed))
    return run_point_text(model, function)


def printed_strip_tag(model: Model, key: Id[Function] | Id[Terminal], *, unit: Id[Unit] | None = None) -> str:
    """The strip tag a run of the terminal `key` prints once above it (`-X1`, STRIP-TAG-ONCE)."""
    return strip_tag_text(model, cast("Id[Function]", _function(model, key)), unit=unit)
