"""The connector facts of the drawing: its gender and how it is drawn."""

from fransys_model.derive.document_sets import scope_context
from fransys_model.derive.facts.connector_views import view_in
from fransys_model.derive.function_scopes import function_scopes
from fransys_model.derive.lookups import connector_facets
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.layout import ConnectorView
lazy from fransys_model.vocab.core import Function
lazy from fransys_model.vocab.templates import FunctionTemplate

__all__ = ["connector_view", "template_gender"]


def template_gender(model: Model, template: Id[FunctionTemplate] | None) -> str | None:
    """The connector facet's gender of a function template, `None` without one."""
    shape = None if template is None else connector_facets(model).get(template)
    return None if shape is None or shape.connector.gender is None else shape.connector.gender.name.lower()


def connector_view(model: Model, function: Id[Function]) -> ConnectorView:
    """How connector `function` is drawn: its hint, else the profile of its first scope's unit, else `BOX`."""
    return view_in(model, function, scope_context(function_scopes(model, function)[0]))
