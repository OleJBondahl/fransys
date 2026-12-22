"""Hand-built netlists for the reader tests: no build, so a file that imports only this stays out of T3 (EL-READER)."""

from typing import Any

from fransys_el.drawn_netlist import Netlist

from electrical_symbols import LIBRARY
from fransys_model.kernel import UnionFind


def swept(check: Any, net: Any) -> Any:
    """`check(net, places)` for a hand-built netlist: every page in one stub drawing set, no port points; each wire net holds no port."""
    from fransys_el.drawn_places import Places

    from fransys_model.kernel import Id

    nets: dict[str, tuple[Any, ...]] = {w.net: () for part in net.pages.values() for w in part.drawing.wires}
    return check(net, Places({page: Id(kind="layout.drawing_set", value="s") for page in net.pages}, {}, nets))


def netlist(pages: Any, union: Any = None, placed: Any = (), ids: Any = (), **fields: Any) -> Netlist:
    """A `Netlist` of `pages` holding only what is passed, every dict or set frozen."""
    fields = {"markers": {}, "records": {}, "library": LIBRARY, **fields}
    frozen: dict[str, Any] = {k: frozendict(v) if isinstance(v, dict) else frozenset(v) if isinstance(v, set) else v for k, v in fields.items()}
    return Netlist(frozendict(pages), UnionFind() if union is None else union, frozendict(placed), frozendict(ids), **frozen)
