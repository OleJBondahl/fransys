"""The name-key check: two names of one scope that are one name to a file system are refused (EXPORT-NAMES R2773, R2792).

A namespace is the nets of one scope, or the items of one scope that carry an explicit `name=`. Two records of one
namespace whose `name_key` is equal are `NAME_KEY_TWICE` (`ERROR`).
"""

from typing import TYPE_CHECKING, Final

from fransys_model.derive.facts.children import item_parents
from fransys_model.derive.facts.export_signs import FILE_DROPPED, NODE_DROPPED, name_key
from fransys_model.kernel import Finding, Model, natural_join
from fransys_model.vocab.codes import finding
from fransys_model.vocab.tables import items, nodes
lazy from fransys_model.kernel import findings_sorted

if TYPE_CHECKING:
    from fransys_model.kernel import AuthoringKey, Id, Record

NAME_KEY_TWICE: Final[str] = "NAME_KEY_TWICE"

_FIX: Final[dict[str, str]] = {
    "net": 'd.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))',
    "item": 'd.device("K1", "DEMO-RLY-2CO-24", name="relay-a")',
}


def _key(model: Model, kind: str, name: str) -> str:
    """The key of `name` in its namespace: a net folds what its exports drop, an item what a file name folds."""
    return name_key(model, name, dropped=NODE_DROPPED, sign="_") if kind == "net" else name_key(model, name, dropped=FILE_DROPPED)


def _named(model: Model) -> list[tuple[str, AuthoringKey, str, Record]]:
    """Each record with a name: `(namespace kind, scope key, name, record)`."""
    children = item_parents(model)
    named: list[tuple[str, AuthoringKey, str, Record]] = [
        ("net", net.key[:-1], net.name, net) for net in nodes(model).values() if net.name is not None
    ]
    named.extend(
        ("item", item.key[:-1], item.key[-1], item)
        for item in items(model).values()
        if item.id not in children and (item.tag is None or item.key[-1] != item.tag.text)
    )
    return named


def check_equal_names(model: Model) -> tuple[Finding, ...]:
    """One `NAME_KEY_TWICE` per namespace key held by two or more records."""
    groups: dict[tuple[str, AuthoringKey, str], list[tuple[str, Id[Record]]]] = {}
    for kind, scope, name, record in _named(model):
        groups.setdefault((kind, scope, _key(model, kind, name)), []).append((name, record.id))
    found = [_twice(kind, key, held) for (kind, _scope, key), held in groups.items() if len({name for name, _id in held}) > 1]
    return findings_sorted(found)


def _twice(kind: str, key: str, held: list[tuple[str, Id[Record]]]) -> Finding:
    names = natural_join(repr(name) for name in dict.fromkeys(name for name, _id in held))
    message = (
        f"{kind}s {names} are both {key!r}: one name to a file, a net or a signal. "
        f"Rename one so they differ by more than case or a designation sign. Write: {_FIX[kind]}"
    )
    return finding(NAME_KEY_TWICE, tuple(record for _name, record in held), message)
