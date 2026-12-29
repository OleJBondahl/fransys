"""The connector facts of the drawing: its gender and how it is drawn."""

from fransys_model.derive.document_sets import scope_context
from fransys_model.derive.function_scopes import function_scopes
from fransys_model.derive.lookups import connector_facets
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.layout import ConnectorView, ConnectorViewHint, layout_of, profile_of
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function
lazy from fransys_model.vocab.templates import FunctionTemplate

__all__ = ["connector_view", "template_gender"]


def template_gender(model: Model, template: Id[FunctionTemplate] | None) -> str | None:
    """The connector facet's gender of a function template, `None` without one."""
    shape = None if template is None else connector_facets(model).get(template)
    return None if shape is None or shape.connector.gender is None else shape.connector.gender.name.lower()


@digest_cached(DIGEST_CACHE_SIZE)
def _hinted(model: Model) -> frozendict[Id[Function], ConnectorView]:
    return frozendict({h.function: h.view for h in layout_of(model, ConnectorViewHint).values()})


def connector_view(model: Model, function: Id[Function]) -> ConnectorView:
    """How connector `function` is drawn: its hint, else the profile of its first scope's unit, else `BOX`."""
    if view := _hinted(model).get(function):
        return view
    return profile_of(model, scope_context(function_scopes(model, function)[0])).connector_view
