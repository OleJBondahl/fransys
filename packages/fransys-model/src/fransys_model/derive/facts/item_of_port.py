"""The one reader of `Function.item` through a port: which item owns a port."""

from fransys_model.vocab.tables import HasTables, functions, terminals
lazy from fransys_model.kernel import Id
lazy from fransys_model.vocab.core import Item, Terminal


def item_of_port(model: HasTables, port: Id[Terminal]) -> Id[Item]:
    """The item whose function owns `port`."""
    return functions(model)[terminals(model)[port].function].item
