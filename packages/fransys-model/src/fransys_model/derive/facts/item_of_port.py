"""The one reader of `Function.item` through a port: which item owns a port."""

from fransys_model.vocab.tables import HasTables, functions, ports
lazy from fransys_model.kernel import Id
lazy from fransys_model.vocab.core import Item, Port


def item_of_port(model: HasTables, port: Id[Port]) -> Id[Item]:
    """The item whose function owns `port`."""
    return functions(model)[ports(model)[port].function].item
