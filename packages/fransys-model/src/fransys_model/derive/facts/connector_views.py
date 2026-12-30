"""How a connector is drawn: the one home of "its hint, else its unit's profile"."""

from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.layout import ConnectorView, ConnectorViewHint, layout_of, profile_of
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function, Unit


@digest_cached(DIGEST_CACHE_SIZE)
def _hinted(model: Model) -> frozendict[Id[Function], ConnectorView]:
    return frozendict({h.function: h.view for h in layout_of(model, ConnectorViewHint).values()})


def view_in(model: Model, function: Id[Function], unit: Id[Unit] | None) -> ConnectorView:
    """How connector `function` is drawn in the sets inside `unit`."""
    return _hinted(model).get(function) or profile_of(model, unit).connector_view
