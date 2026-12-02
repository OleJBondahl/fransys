"""The scanner of the LIBRARY-TWINS gate (decision root-0409, SPEC-LIB-ADOPT R5, R7).

A twin is Fransys code that copies what `symdef`, `elecdef` or `refdef` provide. Two kinds of
site: a file of `TWINS` (counted in code lines) and a top-level def, class or assignment outside
"""

import ast
import importlib
import pkgutil
from enum import Enum
lazy from types import ModuleType

from gate_scan import ROOT, src_modules

LIBRARIES = ("symdef", "elecdef", "refdef")
DOORS = ("fransys_model.kernel", "fransys_model.elecdef", "fransys_model.refdef")
DOOR_FILES = ("fransys_kernel.naturals",)
# An enum is a twin when its member names, or its values, equal a library enum's or share this many
# members and this share of its own.
ENUM_MIN_SHARED = 4
ENUM_MIN_SHARE = 0.8
# Qualified names the scan skips, each with its reason (designer R783 Q4).
NOT_TWINS = {
    "fransys_layout.core.flow_values::Block": "a placement block, not an electrical one",
    "fransys_layout.drawing::Corner": (
        "text-anchor Literal = symdef.freetext.Corner, not exported; "
        "next batched symdef release exports it, then drawing re-exports and the Literal goes (R1622)"
    ),
    "fransys_model.layout.enums::Corner": "the model may not import symdef (owner 2026-10-24)",
    "fransys_el.placement_annexes::Corner": "CLEANUP-AFTER-022 (R1622)",
    "fransys_author.handles::Port": "a handle on one port of a Fn, not symdef's symbol connection point",
    "fransys_author.handles::Terminal": "a strip terminal handle, not refdef's designation-with-pins",
    "fransys_author.surface._device::Device": "a handle on one device item, not elecdef's pins-and-links record",
    "fransys_author.surface._handles::pick": "picks one pin by name, not elecdef's rating-range pick",
    "fransys_author.surface._rows::table": "wiring-row style table, not symdef's row-of-symbols table",
    "fransys_kernel.conform::Reference": "an Id held by a record, not symdef's standard reference",
    "fransys_kernel.findings::Finding": "an engineering finding of the pipeline, not symdef's lint finding",
    "fransys_kernel.findings::Severity": "INFO/WARNING/ERROR output-blocking policy, not symdef's lint severity",
    "fransys_layout.core.values::Finding": "a placer finding, not symdef's lint finding",
    "fransys_layout.core.values::Unit": "a unit boundary for placement, not elecdef's physical unit of measure",
    "fransys_model.vocab.core::Port": "a port of a Function record, not symdef's symbol port",
    "fransys_model.vocab.core::Unit": "a released-component instance, not elecdef's unit of measure",
    "fransys.pipeline::build": "the facade's build of drafts into a release, not symdef's symbol-file build",
    "fransys.pipeline::lint": "the facade's lint of part libraries, not symdef's symbol lint",
    "fransys_parts.lint::lint": "lint of part files, not symdef's symbol lint",
    "fransys_model.checks._finding::ordered": "orders Findings, not symdef's lint-ordering helper",
    "fransys_el.placement_problem::build": "builds a placement problem from a model, not symdef's symbol build",
    "fransys_author._cable_handles::Cable": "an authoring handle, not elecdef's cable block",
    "fransys_author.surface._cable::Cable": "an authoring handle, not elecdef's cable block",
    "fransys_author.surface._handles::Pin": "a handle on one pin of a device, not elecdef's pin record",
    "fransys_author.surface._pairing::poles": "pairs the ports of an authored Fn, not elecdef's poles of a device",
    "fransys_author.surface._throws::Throw": "an authoring series element, not elecdef's throw of a contact",
    "fransys_layout.core.values::Pin": "a pin position for placement, not elecdef's pin record",
    "fransys_layout.core.values::Size": "a width and height for placement, not refdef's PLC size",
    "fransys_layout.core.topology_chains::Link": "a link of a placement chain, not elecdef's pin link",
    "fransys_layout.engines.cable.place_links::Link": "a placed cable link, not elecdef's pin link",
    "fransys_layout.engines.overview.lanes.channels::Channel": "a routing channel, not elecdef's PLC channel",
    "fransys_model.vocab.connectivity::Conductor": "the realisation record of a two-ended connection, not elecdef's conductor figure block",
    "fransys_model.vocab.enums::ConductorKind": "WIRE/CORE/JUMPER realisation kinds, not elecdef's SOLID/STRANDED construction kinds",
    "fransys_model.vocab.supply_system::Rail": "a supply rail's voltage and phase, not elecdef's DIN rail kind",
}
M = "packages/fransys-model/src/fransys_model/"
A = "packages/fransys-author/src/fransys_author/surface/"
P = "packages/fransys-parts/src/fransys_parts/"
TWINS = [
    *(f"{M}vocab/{n}.py" for n in ["designation_scheme", "colours", "signal_types", "markings"]),
    *(f"{M}derive/facts/{n}.py" for n in ["function_ratings", "part_throws", "part_poles"]),
    f"{M}derive/contacts.py",
    f"{M}derive/texts/designation_render.py",
    f"{M}derive/texts/designation_segments.py",
    f"{M}vocab/facets/rating.py",
    f"{A}_tags.py",
    f"{A}_unit_tags.py",
    # _ratings.py is no twin (R915 P5): function_ratings and the part-level [block] mapping read Fransys records; narrowed by name, ADOPT-POLES-2
    f"{P}_protection.py",
]


def code_lines(path: str) -> list[str]:
    """`path:N` for every line of the file that is neither blank nor a comment."""
    file = ROOT / path
    rows = file.read_text(encoding="utf-8").splitlines() if file.exists() else []
    return [f"{path}:{i}" for i, row in enumerate(rows, 1) if row.strip() and not row.lstrip().startswith("#")]


def _top_names(tree: ast.Module) -> list[str]:
    found: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            found.append(node.name)
        elif isinstance(node, ast.Assign):
            found += [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            found.append(node.target.id)
    return found


def _public_modules() -> list[ModuleType]:
    """Each library and every public submodule that declares an `__all__` (its own surface, never a hand-typed list)."""
    found: list[ModuleType] = []
    for lib in LIBRARIES:
        top = importlib.import_module(lib)
        found.append(top)
        names = [i.name for i in pkgutil.walk_packages(top.__path__, f"{lib}.")]
        found += [importlib.import_module(n) for n in names if not any(part.startswith("_") for part in n.split("."))]
    return [mod for mod in found if hasattr(mod, "__all__")]


def library_names(modules: list[ModuleType] | None = None) -> frozenset[str]:
    """Every public name of the three libraries and of each public submodule that has an `__all__`."""
    return frozenset(str(n) for mod in (_public_modules() if modules is None else modules) for n in mod.__all__)


def library_enums(modules: list[ModuleType] | None = None) -> dict[str, frozenset[str]]:
    """Each public library enum, by `module.Name`, with its member names and values as one set."""
    found: dict[str, frozenset[str]] = {}
    for mod in _public_modules() if modules is None else modules:
        for name in mod.__all__:
            obj = getattr(mod, name, None)
            if isinstance(obj, type) and issubclass(obj, Enum) and obj is not Enum:
                found[f"{mod.__name__}.{name}"] = frozenset(m.name for m in obj) | frozenset(str(m.value) for m in obj)
    return found


def _enum_members(node: ast.ClassDef) -> tuple[frozenset[str], frozenset[str]]:
    """The member names and the string values of an enum class body."""
    names, values = set(), set()
    for stmt in node.body:
        if isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Constant):
            names |= {t.id for t in stmt.targets if isinstance(t, ast.Name)}
            values.add(str(stmt.value.value))
    return frozenset(names), frozenset(values)


def _is_enum(node: ast.ClassDef) -> bool:
    return any((isinstance(b, ast.Name) and b.id.endswith("Enum")) or (isinstance(b, ast.Attribute) and b.attr.endswith("Enum")) for b in node.bases)


def enum_twin_of(members: tuple[frozenset[str], frozenset[str]], enums: dict[str, frozenset[str]]) -> str | None:
    """The library enum whose members `members` repeat (names or values), else None."""
    for qualified, library in enums.items():
        for own in members:
            shared = len(own & library)
            if own and (own == library or (shared >= ENUM_MIN_SHARED and shared >= ENUM_MIN_SHARE * len(own))):
                return qualified
    return None


def library_twins(names: frozenset[str] | None = None, enums: dict[str, frozenset[str]] | None = None) -> dict[str, list[int | str]]:
    """Every twin site, keyed as the `[library_twins]` table keys it, with its `path:line` list."""
    names = library_names() if names is None else names
    enums = library_enums() if enums is None else enums
    sites: dict[str, list[int | str]] = {path: list(code_lines(path)) for path in TWINS}
    for module, path in src_modules():
        if module.startswith(DOORS) or module in DOOR_FILES:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name not in names and _is_enum(node) and enum_twin_of(_enum_members(node), enums):
                sites[f"enum:{module}::{node.name}"] = [f"{module}::{node.name}"]
        for name in dict.fromkeys(_top_names(tree)):
            if name in names and f"{module}::{name}" not in NOT_TWINS:
                sites[f"name:{module}::{name}"] = [f"{module}::{name}"]
    return sites
