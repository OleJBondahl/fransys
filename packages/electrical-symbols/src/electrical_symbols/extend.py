"""A user's own symbol set joined to a `Library`, through symdef's load checks (es-0095)."""

import hashlib
import json
from dataclasses import replace
from types import MappingProxyType
from typing import Any
lazy from collections.abc import Iterator, Mapping

from symdef import Finding, Library, LibraryError, Symbol, repeat
from symdef.authoring import LibraryConfig, lint
from symdef.lint.textbody import text_outside_body
from symdef.load import dash_findings, parse_toml
from symdef.resolve import resolve_library
from symdef.serialize import symbol_to_data
from symdef.vocabulary import vocabulary_findings

from electrical_symbols._codes import ERROR
from electrical_symbols._rules import NUMBER_PATTERN, REQUIRED_SLOTS

# The base library's settings a user's set resolves and lints under.
_CARRIED = ("vocabulary", "wires", "grid", "lines", "dash", "font", "port_format")


def _parsed(stem: str, text: str, library: Library) -> tuple[dict[str, Any] | None, tuple[Finding, ...]]:
    """One file's data and its findings; a standard symbol's number is refused before resolve."""
    if stem in library.symbols:
        return None, (Finding("clash", ERROR, f"{stem} is a standard symbol; rename the file and its reference.number"),)
    data, problems = parse_toml(text)
    return data, (*problems, *(vocabulary_findings(data, library.vocabulary, text) if data is not None else ()))


def _checked(symbol: Symbol, library: Library) -> tuple[Finding, ...]:
    """The lint errors of `symbol`, and of it repeated 3 times when it has a through path, as `symdef check`."""
    found = lint(symbol, REQUIRED_SLOTS, library.grid)
    if any(path.through for path in symbol.paths):
        found += lint(repeat(symbol, 3, port_format=library.port_format), REQUIRED_SLOTS, library.grid)
    errors = tuple({(f.rule, f.message): f for f in found if f.severity is ERROR}.values())  # once, not once per orientation
    return errors + text_outside_body(symbol, library.font, library.grid.module_mm)


type _Found = tuple[Finding, ...]


def _per_file(parsed: dict[str, tuple[Any, _Found]], resolved: Mapping[str, _Found], added: dict[str, Symbol], library: Library) -> Iterator[Finding]:
    """Each file's findings: parse, resolve, lint and text, each message prefixed `<stem>.toml:`.

    A file refused before resolve (no data) takes no resolve findings: its stem may be a standard symbol's.
    """
    for stem, (data, problems) in parsed.items():
        own = [*problems, *(resolved.get(stem, ()) if data is not None else ())]
        if stem in added:
            own += _checked(added[stem], library)
        yield from (replace(f, message=f"{stem}.toml: {f.message}") for f in own)


def extend(library: Library, texts: Mapping[str, str], *, standard: str) -> Library:
    """`library` with the symbols of `texts` added: each a symbol file's TOML, keyed by its file stem.

    Each file passes the checks a symbol set's own files pass: TOML, vocabulary, schema, its
    `reference.standard` equal to `standard` and its number equal to its stem, resolve (a part may
    `use` a symbol of `library`), lint and lint repeated 3 times, dashes and text inside its body.
    Files are checked in the order of `texts`, which sets the order of findings.
    A lint WARNING is dropped, as `symdef build` drops it. No `texts` returns `library` itself.

    Raises:
        LibraryError: `findings` holds every finding, each message prefixed `<stem>.toml:`; a stem
            `library` already holds, or `standard` equal to `library.standard`, is refused.
    """
    if not texts:
        return library
    if standard == library.standard:
        raise LibraryError((Finding("metadata", ERROR, f"the standard {standard!r} is the library's own; name your own set's standard"),))
    parsed = {stem: _parsed(stem, texts[stem], library) for stem in texts}
    sources = {stem: data for stem, (data, _) in parsed.items() if data is not None}
    config = LibraryConfig(standard, standard, NUMBER_PATTERN, required_slots=REQUIRED_SLOTS, **{n: getattr(library, n) for n in _CARRIED})
    resolution = resolve_library(config, {**{number: symbol_to_data(symbol) for number, symbol in library.symbols.items()}, **sources})
    added = {stem: resolution.symbols[stem] for stem in sources if stem in resolution.symbols}
    problems = (*_per_file(parsed, resolution.findings, added, library), *dash_findings(added.values(), library.wires, library.dash))
    if problems:
        raise LibraryError(problems)
    return replace(library, symbols=MappingProxyType({**library.symbols, **added}))


def own_set(library: Library, standard: str) -> str:
    """`" + <set> <12 hex>"` for the symbols of `library` outside `standard`, else empty.

    The hash is sha256 over the JSON, keys sorted, of each symbol's data by number, the same on every machine.
    """
    own = [symbol for symbol in library if symbol.reference.standard != standard]
    data = json.dumps({symbol.reference.number: symbol_to_data(symbol) for symbol in own}, sort_keys=True, separators=(",", ":"))
    return f" + {own[0].reference.standard} {hashlib.sha256(data.encode()).hexdigest()[:12]}" if own else ""
