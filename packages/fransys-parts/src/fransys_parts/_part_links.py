"""A part file's top-level `links` (R5391 item 5): conductive links between ports of two functions.

An end is spelled `<function>.<port>`; a function name holds no ".", so the first "." splits it.
The link belongs to the function of end `a`, as a function's own link does.
"""

from operator import itemgetter
from typing import TYPE_CHECKING

from fransys_model.elecdef import LinkKind
from fransys_model.kernel import Draft, Origin, make_id
from fransys_model.vocab import InternalLink, TerminalTemplate

from . import _fields, _lint_ports, _toml

if TYPE_CHECKING:
    from fransys_model.kernel import Finding

_KIND_WORD = "conductive"
_SWITCHED_FIX = "a switched path is a contact inside one function: state it in that function's `links`"


def _line(origins: _toml.Origins, index: int) -> int:
    return origins.get(("links", index), origins.get(("links",), 1))


def _ports_of(data: _toml.Table) -> dict[str, set[str]]:
    """The port names of each function of the part, by function name."""
    functions = data.get("function")
    tables = (f for f in functions if isinstance(f, dict) and type(f.get("name")) is str) if type(functions) is list else ()
    return {t["name"]: {p["name"] for p in t.get("ports", ()) if isinstance(p, dict) and type(p.get("name")) is str} for t in tables}


def _split(end: str) -> tuple[str, str]:
    function, _, port = end.partition(".")
    return function, port


def _check_kind(link: _toml.Table, path: str, line: int) -> list[Finding]:
    kind = link.get("kind")
    if type(kind) is not str or kind == _KIND_WORD:
        return []
    fix = f": {_SWITCHED_FIX}" if kind == "switched" else ""
    text = f"links.kind must be {_KIND_WORD!r}, not {kind!r}{fix}"
    return [_toml.finding("ENUM_VALUE", path, line, text, subject="kind", valid=_KIND_WORD)]


def check(data: _toml.Table, path: str, origins: _toml.Origins) -> list[Finding]:
    """The findings of the top-level `links`: fields, kind, and the ends, self and duplicate checks of `_lint_ports.check_link`."""
    if "links" not in data:
        return []
    links = data["links"]
    if type(links) is not list:
        return [_toml.finding("FIELD_TYPE", path, _line(origins, 0), "links must be an array of tables")]
    scope = _lint_ports.LinkScope(
        {(function, port) for function, ports in _ports_of(data).items() for port in ports}, _split, "part", function_of=itemgetter(0)
    )
    findings: list[Finding] = []
    for index, link in enumerate(links):
        line = _line(origins, index)
        findings.extend(_fields.check_fields(link, _fields.PART_LINK_FIELDS, path=path, line=line, table_name="links"))
        if isinstance(link, dict):
            findings.extend(_check_kind(link, path, line))
            findings.extend(_lint_ports.check_link(link, scope, path, line))
    return findings


def build(draft: Draft, data: _toml.Table, part_key: tuple[str, ...], parsed: _toml.ParsedFile) -> None:
    """Add one `InternalLink` per `links` entry, keyed by its four end names, at the authored line."""
    for index, link in enumerate(data.get("links", ())):
        (fa, pa), (fb, pb) = _split(link["a"]), _split(link["b"])
        key = (*part_key, "link", fa, pa, fb, pb)
        draft.add(
            InternalLink(
                id=make_id(InternalLink, key),
                key=key,
                a=make_id(TerminalTemplate, (*part_key, "function", fa, "port", pa)),
                b=make_id(TerminalTemplate, (*part_key, "function", fb, "port", pb)),
                kind=LinkKind.CONDUCTIVE,
            ),
            origin=Origin(file=parsed.path, line=_line(parsed.origins, index), note=""),
        )
