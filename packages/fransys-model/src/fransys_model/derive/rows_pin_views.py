"""The row shape of `derive.connector_pin_views` (model-0199)."""

from fransys_model.kernel import Id, value
from fransys_model.vocab.core import Function, Item, Terminal


@value
class PinView:
    """One pin of a connector function, drawn as a view of its own.

    `gender`: the connector facet's, `""` without one. `drawn`: the pin is kept.
    """

    port: Id[Terminal]
    function: Id[Function]
    item: Id[Item]
    name: str
    gender: str
    drawn: bool
