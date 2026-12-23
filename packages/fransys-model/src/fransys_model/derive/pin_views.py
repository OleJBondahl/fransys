"""The connector gender (KIT-FACTS)."""

from fransys_model.derive.lookups import connector_facets
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.templates import FunctionTemplate

__all__ = ["template_gender"]


def template_gender(model: Model, template: Id[FunctionTemplate] | None) -> str | None:
    """The connector facet's gender of a function template, `None` without one."""
    shape = None if template is None else connector_facets(model).get(template)
    return None if shape is None or shape.connector.gender is None else shape.connector.gender.name.lower()
