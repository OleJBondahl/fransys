"""The one shape of a `PE` net: every author site that declares one builds it here."""

from typing import TYPE_CHECKING

from fransys_model.kernel import make_id
from fransys_model.vocab import NetClass, Node

from ._keys import scoped

if TYPE_CHECKING:
    from fransys_model.kernel import AuthoringKey, Id
    from fransys_model.vocab import Terminal


def earth_net(key: AuthoringKey, ports: tuple[Id[Terminal], ...]) -> Node:
    """The `PE` net under `key` that joins `ports`, with no potential of its own."""
    return Node(
        id=make_id(Node, key),
        key=key,
        name="PE",
        net_class=NetClass.PE,
        ports=ports,
        potential=None,
    )


def pe_key(prefix: AuthoringKey) -> AuthoringKey:
    """The authoring key of the scope `prefix`'s `PE` net."""
    return scoped(prefix, "net", "PE")
