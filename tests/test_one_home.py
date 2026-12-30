"""One rule, one home (design 7.1 and section 9): a fact is read, and a literal held, in one place.

Gates over every `packages/*/src` file, each with a table in `one-home.toml` of today's
sites as `"module::name" = count`. A count above the table fails and names each `module:line`;
"""

import ast
import builtins
import functools
import importlib
import pkgutil
import sys
import tomllib
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import library_twins_scan
import pytest
from gate_scan import load_script, src_modules
from library_twins_scan import library_twins
from order_sites_scan import core_order_sites, core_text_keys, order_comparison_sites, order_id_reads, order_key_defs, order_sites
from text_joins_scan import text_joins

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / "one-home.toml"

HEADER = """\
# One rule, one home (design 7.1): today's sites, written by
# `uv run python tests/test_one_home.py --write`. A seam that moves a read into its fact
# module lowers a count; a count never rises without a reason line in the commit message.
# [field_reads]: "module::field" = reads of a fact-owned record field outside its home.
# [table_walks]: "module::name" = raw record-table reads (`ports(model)`, `model.tables[...]`)
# outside `fransys_model` (a reader walking a table itself instead of reading a fact).
# [kind_reads]: "module::name" = kind-branch reads (`FunctionKind.X`, a `.kind == "unit"`
# compare) outside the role fact, in every package but the old layout engine (design 7.2).
# [kind_reads_legacy_layout]: the same reads in `fransys_layout`, which empties as families switch.
# [literal_homes]: "module::literal" = a string constant holding a HOMES literal outside its home.
# [word_literals]: "module::word" = a string constant equal to a `[words]` value of settings.toml
# (the words' one home, R503 W4). Zero: `_not_printed_ids` skips the positions that name, select or fill a developer message.
# [selection_branches]: "module::PageKind" = compares and dispatch keys on `PageKind`
# members outside `fransys_model.derive` (root-0212).
# [render_derive_imports]: "module::name" = a `fransys_model.derive` function imported by render
# (a row type or a constant is free; the title-block-text names are exempt). Ends at none.
# [render_svg_literals]: "module::<tag" = a string constant that opens an SVG element (render,
# overview and reports draw nothing themselves; `symdef` and `electrical_symbols` do). Ends at none.
# `facade_field_reads` has no table: the facade reads no `.unit`, `.parent`, `.kind` or
# `.installed` (decision 0221), so its gate allows none and a table here would be a failure.
# [model_doors]: "package::fransys_model.door" = imports of a model door the package may not use
# (an output: any `vocab` name beyond four). Only falls (root-0220).
# [vocab_reexports]: "name" = reads of a lowercase `vocab` name outside `fransys_model`. Only
# falls; a name at zero can leave `vocab` (VOCAB-CLOSE, after P7.7; root-0220).
# [order_sites]: "module::function" = a sort, `reversed`, keyed `min` or `max`, reverse slice or
# set loop outside the order homes (spec NUMBER-SORT K13). Falls to zero.
# [core_order_sites]: the same sites in `fransys_layout.core`. Only refuses a rise.
# [core_text_keys]: `natural_key`, a `str` method, a `re` call or a string literal in a core sort
# key. Falls to zero with NS-7.
# [order_id_reads]: an `Id` tail in a sort key of `fransys_model` (a tuple's last element or a lambda's whole body read from `.id`, `.item`,
# `.cable`, `.conductor`, `.connector`, `.port`, `.via`, `.subject` or `.function`); in `derive/order*.py` also `.id`, `render_id` and a tie by
# `.value`, `.function` or `[0]`. Only falls. A kept site is the only tie-break of its sort and says why (R5636): overview::_links (the via
# item, between two cables that join the same ends), overview_stubs::_ordered (the member via, between members that differ only by it),
# cable_cores::cable_rows (the conductor, because no check refuses two cores of one cable with one index), marker_text::_reading_key (the
# port, between markers in one frame cell), order_box_ports::box_port_ranks (the function, between functions whose first port names tie;
# `functions_in_order` needs a designation the box views do not have), instantiate::_by_id (a sort that only sets up the repeated-id
# refusal: equal ids must stand next to each other).
# [order_comparison_sites]: `<`, `<=`, `>` or `>=` between two key, order or rank calls outside the homes. Only falls (ORDER-LADDER OL-0).
# [order_key_defs]: "module::name" = a def named `*_key`, `*_order`, `*_rank` or `*_tie` outside the homes, the core. Only falls (ORDER-LADDER OL-0).
# [library_twins]: "path" = code lines of a file that copies `symdef`, `elecdef` or `refdef`;
# "name:module::name" = a top-level def, class or assignment named as a library `__all__` name (the
# top-level one and every public submodule's); "enum:module::name" = an enum whose members repeat a
# library enum's (library_twins_scan.ENUM_MIN_SHARED). Only falls; lower it in the order that deletes
# (root-0409, LIB-ADOPT). Waiting row: enum SignalType (8 of 9 members of elecdef.vocab.Signal)
# waits for the model's signal rows to move onto elecdef `Signal`. The layout Orientation/Side
# rows wait for piece LIBRARY-TWIN-ORIENT (R3821 C3).
# Pole (fransys_model/derive/rows_poles.py) and elecdef.pins.Pole have different shapes and stay two types; the
# Fransys Pole is line plus pins, built from links in poles_by_links. Layout Side waits with LIBRARY-TWIN-ORIENT.
# KI-063 (decision 0423): each field read, table walk, kind read and PageKind branch becomes a fransys_model.derive
# fact or keyed lookup (NF-2 covers 13 scan sites); the stocks stay at their counts.
# KI-061 (decision 0423): [order_sites] falls to zero in NS-CLOSE (NS-4); the register row owns the plan.
"""

# Record field -> the one module that may read it (design 7.1). The home modules do not exist
# yet, so every read is allowlisted. Name-level: a same-named field on another record is a
# false positive that the allowlist holds.
FACT_FIELDS = {
    "function.kind": "fransys_model.derive.facts.roles",
    "port.pin_role": "fransys_model.derive.facts.roles",
    "net.net_class": "fransys_model.derive.facts.net_facts",
    "net.potential": "fransys_model.derive.facts.net_facts",
    "conductor.kind": "fransys_model.derive.facts.roles",
    "internal_link.kind": "fransys_model.derive.facts.roles",
    "internal_link.closed_at_rest": "fransys_model.derive.facts.roles",
    "cable_product.core_colours": "fransys_model.derive.facts.cores",
    "item.parent": "fransys_model.derive.facts.children",
    "item.unit": "fransys_model.derive.facts.unit_index",
}
HOME_OF_ATTR = {name.split(".")[1]: home for name, home in FACT_FIELDS.items()}

# `bound.kind` of a `CurrentBound` is a `Current`, `bound.role` a `LimitRole`: values of a fact, not
# a function kind or port role, so no role table replaces them (root-0215). Such a receiver is
# skipped only in a module that names `Current` or `LimitRole`; it stays counted anywhere else.
# `marker.kind` of a core `Marker` is a layout `RefKind` (stub, tag, arrow), a value of the core's
# own output and no model record's field (designer Ruling 78 §4): only `fransys_el.write_markers`
# skips it, on the receiver `marker`; any other module, even one naming `Marker`, still counts it.
NON_FACT_ENUMS = frozenset(["Current", "LimitRole"])
NON_FACT_RECEIVERS = frozenset(["bound", "limit", "load", "fault", "chosen"])
MARKER_MODULE = "fransys_el.write_markers"
MARKER_RECEIVER = "marker"

# The record-table accessors of `fransys_model.vocab.tables`.
TABLE_FUNCTIONS = frozenset(
    [
        "parts",
        "part_libraries",
        "function_templates",
        "port_templates",
        "internal_links",
        "items",
        "functions",
        "terminals",
        "nodes",
        "conductors",
        "mates",
        "units",
        "unit_releases",
        "boundaries",
        "supply_systems",
        "unused_boundaries",
        "aspect_nodes",
        "placements",
        "documents",
        "projects",
        "revisions",
        "table_of",
        "facets_of",
    ]
)
TABLE_WALK_SKIP = ("fransys_model",)

# Design 7.2: the enums whose members are the role fact's values, and the modules that may read
# them (the vocabulary, the role fact, the enum definitions and the parts lint's field specs).
# The test for this list (root-0215): a read counts when EL-2 or EL-3 switches it to a role table.
# Terminal roles and net classes are such reads, as are the kind enums. `Current` and `LimitRole` are
# values of a fact, not a kind branch, so they are not here, and neither is a `.kind`
# read on a record that holds them (`NON_FACT_RECEIVERS`). The next enum is judged by this test.
KIND_ENUMS = frozenset(["FunctionKind", "TerminalBoundary", "NetClass", "ConductorKind", "LinkKind", "ItemKind"])
KIND_HOMES = frozenset(
    [
        "fransys_model.vocab.roles",
        "fransys_model.derive.facts.roles",
        "fransys_model.vocab.enums",
        "fransys_model.vocab.core",
        "fransys_parts._fields",
    ]
)
LEGACY_LAYOUT = "fransys_layout"
CORE_PREFIX = "fransys_layout.core"


def _in_core(module: str) -> bool:
    """True for a module of the layout core, which imports the stdlib only (layout-0307)."""
    return module == CORE_PREFIX or module.startswith(CORE_PREFIX + ".")


# A printed literal -> the one module that holds it (root-0212). A literal inside another module's
# string constant (a docstring excepted) is a site. Left out for want of a home: " mm²" (two
# derive sites, no home), "(severity)" (docstrings only), "ports added " (home is a G-order).
# "Field devices (" is in two derive modules; `overview_field` is the home, the other is a site.
SETTINGS_TOML = "packages/fransys/src/fransys/settings.toml"  # R493: the words' home is data
HOMES = {
    "Block diagram": SETTINGS_TOML,
    "(cont.)": SETTINGS_TOML,
    "Own drawing: ": "fransys_model.derive.overview_tree",
    "Field devices (": "fransys_model.derive.overview_field",
    "electrical-symbols ": "electrical_symbols",
    "Digital input channel": "fransys_wago.signals",
    "ORDER_HINT_CYCLE": "fransys_model.vocab.codes",
    "ORDER_GROUP_DRAWS_NOTHING": "fransys_model.vocab.codes",
    "SHEET_GROUP_DRAWS_NOTHING": "fransys_model.vocab.codes",
    "marking.": "electrical_symbols.box_ports",
}

# A selection function is defined in exactly one module; a compare or dispatch key on these enums
# outside `fransys_model.derive` (and the vocabulary defining them) is a site. `page_titles` is not
# a function on main, so it is left out.
SELECTIONS = frozenset(
    [
        "document_scope",
        "drawn_pages",
        "release_identity",
        "unit_racks",
        "cable_list_rows_of",
        "bridge_lanes",
    ]
)
SELECTION_ENUMS = frozenset(["PageKind"])
SELECTION_HOMES = ("fransys_model.derive", "fransys_model.vocab")

# Gate 2: render calls no derive function except these, and reads derive's row types and constants.
TITLE_BLOCK_TEXT = frozenset(["title_block_forms"])
RENDER_PACKAGE = "fransys_render"
SVG_FREE_PACKAGES = (RENDER_PACKAGE, "fransys_overview", "fransys_reports")
RENDER_MODEL_OK = frozenset(["layout", "vocab", "kernel", "derive"])
SVG_TAGS = ("<text", "<rect", "<line", "<polyline", "<circle", "<path")

# Gate 4: the fact fields the facade does not read, and the names of the `pathlib.Path` values
# whose `.parent` is a folder, not a model fact. The set only shrinks.
FACADE = "fransys"
FACADE_FIELDS = frozenset(["unit", "parent", "kind", "installed"])
PATH_RECEIVERS = frozenset(["path", "target", "folder"])

# Gate 5 (MODEL-DOORS, EL-MODEL amendment 3): which of the model's four doors a package may use.
# A package outside the table is unknown and raises; a `fransys_model` module outside the four
# doors raises. Counts only fall; the five outputs may import only two `vocab` names.
ALL_DOORS = frozenset(["kernel", "vocab", "layout", "derive", "refdef", "elecdef"])
INPUT_DOORS = ALL_DOORS
OUTPUT_DOORS = frozenset(["kernel", "derive"])
OUTPUT_VOCAB_NAMES = frozenset(["PageKind", "Aspect"])
OUTPUTS = frozenset(["fransys_reports", "fransys_pdf", "fransys_kicad", "fransys_wago", "fransys_overview", "fransys_dxf"])
MODEL_DOORS: dict[str, frozenset[str]] = {
    "fransys_author": INPUT_DOORS,
    "fransys_parts": INPUT_DOORS,
    "fransys_el": INPUT_DOORS,
    **dict.fromkeys(OUTPUTS, OUTPUT_DOORS | {"vocab"}),
    # Render keeps all four doors until P7.9 (EL-MODEL M10, 2026-10-16), when it drops `layout`.
    "fransys_render": ALL_DOORS,
    "fransys_layout": frozenset(["kernel", "vocab", "layout", "derive"]),
    "fransys": ALL_DOORS,
}
# Not scanned: the model itself, and the three packages that import no model door.
MODEL_DOORS_UNSCANNED = frozenset(["fransys_model", "fransys_kernel", "electrical_symbols", "fransys_generic"])
# The `layout` names `fransys_author` and `fransys_parts` import today, frozen (measured
# 2026-10-16): an input imports no other. The test is in `tests/test_boundaries.py`.
LAYOUT_FOR_INPUTS = frozenset(
    [
        "Side",
        "SheetFormat",
        "Profile",
        "OrderHint",
        "GroupSheet",
        "ItemOrder",
        "SymbolChoice",
        "ConnectorView",
        "ConnectorViewHint",
    ]
)
INPUTS = frozenset(["fransys_author", "fransys_parts"])
MODEL = "fransys_model"
VOCAB_MODULE = "fransys_model.vocab"

Sites = dict[str, list[int | str]]
Scanner = Callable[[ast.AST, str], list[tuple[str, int]]]


def scan(scanner: Scanner, source: str, module: str) -> Sites:
    """The `(name, line)` pairs `scanner` finds in `source`, grouped as `module::name`."""
    sites: Sites = defaultdict(list)
    for name, line in scanner(ast.parse(source), module):
        if scanner in GROUPERS:
            sites[GROUPERS[scanner](module, name)].append(f"{module}:{line}")
        else:
            sites[f"{module}::{name}"].append(line)
    return dict(sites)


def scan_tree(scanner: Scanner) -> Sites:
    """`scan` over every source file; fails first if the walk found no file."""
    files = src_modules()
    assert files, "the source walk found no file"
    sites: Sites = {}
    for module, path in files:
        for key, lines in scan(scanner, path.read_text(encoding="utf-8"), module).items():
            sites.setdefault(key, []).extend(lines)
    return sites


def _non_fact_receivers(tree: ast.AST, module: str) -> frozenset[str]:
    """`NON_FACT_RECEIVERS` when the module names `Current` or `LimitRole`; `marker` in its home."""
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    found: frozenset[str] = NON_FACT_RECEIVERS if names & NON_FACT_ENUMS else frozenset[str]()
    return found | {MARKER_RECEIVER} if module == MARKER_MODULE else found


def _is_non_fact_value(node: ast.Attribute, receivers: frozenset[str]) -> bool:
    """`bound.kind` on a receiver that holds a `Current` or `LimitRole`."""
    return node.attr == "kind" and isinstance(node.value, ast.Name) and node.value.id in receivers


def _is_id_annotation(annotation: ast.expr | None) -> bool:
    """True for `Id` and `Id[...]`."""
    base = annotation.value if isinstance(annotation, ast.Subscript) else annotation
    return isinstance(base, ast.Name) and base.id == "Id"


def _id_kind_reads(tree: ast.AST) -> set[int]:
    """`id()` of each `.kind` read whose receiver is `<name>.id` or a name annotated `Id` in its function: `Id.kind` is not the record field."""
    skipped: set[int] = set()
    for func in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)):
        args = func.args.posonlyargs + func.args.args + func.args.kwonlyargs
        names = {a.arg for a in args if _is_id_annotation(a.annotation)}
        names |= {
            n.target.id for n in ast.walk(func) if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and _is_id_annotation(n.annotation)
        }
        for node in ast.walk(func):
            if isinstance(node, ast.Attribute) and node.attr == "kind":
                recv = node.value
                if (isinstance(recv, ast.Name) and recv.id in names) or (isinstance(recv, ast.Attribute) and recv.attr == "id"):
                    skipped.add(id(node))
    return skipped


DRAWING_READS = frozenset(["DrawnOutline", "DrawnSymbol", "DrawnText", "DrawnWire", "SlotText"])


def _is_read_annotation(node: ast.expr | None) -> bool:
    """An annotation that names a `fransys_layout.drawing` read type: `DrawnText`, `Sequence[DrawnText]`, `DrawnText | None`."""
    return node is not None and any(isinstance(n, ast.Name) and n.id in DRAWING_READS for n in ast.walk(node))


def _read_typed_names(func: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    """Names of a function's read-typed parameters, and of loop or comprehension variables over one (R4150)."""
    args = func.args
    names = {a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs] if _is_read_annotation(a.annotation)}
    loops = [n for n in ast.walk(func) if isinstance(n, ast.For | ast.comprehension)]
    for _ in loops:
        for n in loops:
            if isinstance(n.target, ast.Name) and isinstance(n.iter, ast.Name) and n.iter.id in names:
                names.add(n.target.id)
    return names


def _read_receivers(tree: ast.AST) -> frozenset[int]:
    """The ids of attribute reads whose receiver is a drawing read type, by parameter or loop variable (R4150, R4151)."""
    skipped: set[int] = set()
    for func in ast.walk(tree):
        if isinstance(func, ast.FunctionDef | ast.AsyncFunctionDef):
            names = _read_typed_names(func)
            skipped |= {id(n) for n in ast.walk(func) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in names}
    return frozenset(skipped)


def _model_match_args() -> dict[str, tuple[str, ...]]:
    """Class name -> `__match_args__` for every class `fransys_model` defines, by a module walk."""
    import fransys_model

    found: dict[str, tuple[str, ...]] = {}
    for info in pkgutil.walk_packages(fransys_model.__path__, "fransys_model."):
        for name, obj in vars(importlib.import_module(info.name)).items():
            args = getattr(obj, "__match_args__", None)
            if isinstance(obj, type) and obj.__module__ == info.name and args is not None:
                found[name] = tuple(args)
    return found


def _positional_fields(node: ast.MatchClass, module: str) -> list[str]:
    """The field names a positional class pattern reads; a class that cannot be resolved fails."""
    name = ast.unparse(node.cls)
    if not node.patterns or hasattr(builtins, name):
        return []
    fields = _model_match_args().get(name)
    if fields is None or len(node.patterns) > len(fields):
        message = (
            f"{module}:{node.lineno}: positional class pattern `{name}(...)` cannot be resolved "
            "to a fransys_model class's __match_args__; use a keyword pattern"
        )
        raise AssertionError(message)
    return list(fields[: len(node.patterns)])


def field_reads(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """Loads of a fact-owned field name, outside the module that owns it.

    A class pattern reads its fields too: by keyword (`case Ref(kind=k)`, root-0215) and by
    position (`case SheetKey(document, kind, ordinal)`, through `__match_args__`).
    """
    if _in_core(module):
        return []
    found = []
    skip = _non_fact_receivers(tree, module)
    id_reads = _id_kind_reads(tree)
    typed = _read_receivers(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
            if not (_is_non_fact_value(node, skip) or id(node) in id_reads or id(node) in typed):
                found.append((node.attr, node.lineno))
        elif isinstance(node, ast.MatchClass):
            found.extend((kw, node.lineno) for kw in node.kwd_attrs)
            found.extend((f, node.lineno) for f in _positional_fields(node, module))
    return [(name, line) for name, line in found if HOME_OF_ATTR.get(name, module) != module]


def _aliases(tree: ast.AST) -> dict[str, str]:
    """Local name -> accessor name for `from ... import ports as ports_table`."""
    return {
        alias.asname: alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.asname and alias.name in TABLE_FUNCTIONS
    }


def _table_call_name(node: ast.AST, aliases: dict[str, str]) -> str | None:
    """The accessor name of `terminals(model)` or `tables.terminals(model)`, else None."""
    if not isinstance(node, ast.Call) or not node.args:
        return None
    func = node.func
    if isinstance(func, ast.Name):
        name = aliases.get(func.id, func.id)
        return name if name in TABLE_FUNCTIONS else None
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "tables":
        return func.attr if func.attr in TABLE_FUNCTIONS else None
    return None


def _is_tables_subscript(node: ast.AST) -> bool:
    """True for `<anything>.tables[...]`."""
    return isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) and node.value.attr == "tables"


def table_walks(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """Raw record-table reads outside `fransys_model`."""
    if module.split(".", maxsplit=1)[0] in TABLE_WALK_SKIP or _in_core(module):
        return []
    found: list[tuple[str, int]] = []
    aliases = _aliases(tree)
    for node in ast.walk(tree):
        name = "tables[]" if _is_tables_subscript(node) else _table_call_name(node, aliases)
        if name:
            found.append((name, getattr(node, "lineno", 0)))
    return found


def _enum_name(node: ast.AST) -> str | None:
    """`FunctionKind` of `FunctionKind.X` or `enums.FunctionKind.X`, else None."""
    if not isinstance(node, ast.Attribute):
        return None
    base = node.value
    name = base.id if isinstance(base, ast.Name) else getattr(base, "attr", None)
    assert name is None or isinstance(name, str)
    return name if name in KIND_ENUMS else None


def _is_str_operand(node: ast.AST) -> bool:
    """A string constant, or a tuple, list or set made only of string constants."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str)
    return isinstance(node, ast.Tuple | ast.List | ast.Set) and all(_is_str_operand(e) for e in node.elts)


def _is_kind_compare(node: ast.AST, typed: frozenset[int] = frozenset()) -> bool:
    """`x.kind == "unit"`, `!=`, `in`, `not in`, either order; not on a drawing read receiver (`typed`)."""
    if not isinstance(node, ast.Compare):
        return False
    operands = [node.left, *node.comparators]
    ops = (ast.Eq, ast.NotEq, ast.In, ast.NotIn)
    if not all(isinstance(op, ops) for op in node.ops):
        return False
    has_kind = any(isinstance(o, ast.Attribute) and o.attr == "kind" and id(o) not in typed for o in operands)
    return has_kind and any(_is_str_operand(o) for o in operands)


def _membership_sets(tree: ast.AST) -> list[ast.AST]:
    """Set members asked by membership: a literal or `frozenset({...})` bound to a name that `x.kind in NAME` (or `not in`) tests.

    A set difference or union (`{NetClass.PE} - s`) is not a membership read and is not returned.
    """
    tested: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Compare) and isinstance(n.left, ast.Attribute) and n.left.attr == "kind":
            for op, right in zip(n.ops, n.comparators, strict=True):
                if isinstance(op, ast.In | ast.NotIn) and isinstance(right, ast.Name):
                    tested.add(right.id)
    found: list[ast.AST] = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign | ast.AnnAssign) and n.value is not None:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            if any(isinstance(t, ast.Name) and t.id in tested for t in targets):
                value = n.value
                if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "frozenset" and value.args:
                    value = value.args[0]
                if isinstance(value, ast.Set):
                    found += value.elts
    return found


def _asked(tree: ast.AST) -> set[int]:
    """Ids of kind-enum members a question reads: a compare operand, a `case` value or a membership set (`_membership_sets`)."""
    operands: list[ast.AST] = list(_membership_sets(tree))
    for n in ast.walk(tree):
        if isinstance(n, ast.Compare):
            operands += [n.left, *n.comparators]
        elif isinstance(n, ast.MatchValue):
            operands.append(n.value)
    return {id(m) for o in operands for m in ast.walk(o) if _enum_name(m)}


def _kind_reads(tree: ast.AST, module: str, *, legacy: bool) -> list[tuple[str, int]]:
    """Enum-member reads and `.kind` string compares outside the role fact's homes."""
    in_layout = module.split(".", maxsplit=1)[0] == LEGACY_LAYOUT
    if module in KIND_HOMES or in_layout != legacy or _in_core(module):
        return []
    found: list[tuple[str, int]] = []
    typed, asked = _read_receivers(tree), _asked(tree)
    for node in ast.walk(tree):
        name = _enum_name(node)
        if name and isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load) and id(node) in asked:
            found.append((name, getattr(node, "lineno", 0)))
        elif _is_kind_compare(node, typed):
            found.append(("kind==str", getattr(node, "lineno", 0)))
    return found


def kind_reads(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """Kind-branch reads outside the old layout engine."""
    return _kind_reads(tree, module, legacy=False)


def kind_reads_legacy_layout(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """Kind-branch reads inside `fransys_layout` only."""
    return _kind_reads(tree, module, legacy=True)


def _docstring_ids(tree: ast.AST) -> set[int]:
    """The ids of the string constants that are a module, class or function docstring."""
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                ids.add(id(first.value))
    return ids


def _string_nodes(tree: ast.AST) -> list[ast.Constant]:
    """Every string constant outside a docstring; an f-string's parts too."""
    skip = _docstring_ids(tree)
    return [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip]


def _strings(tree: ast.AST) -> list[tuple[str, int]]:
    """Every string constant outside a docstring, as `(text, line)`."""
    return [(str(n.value), n.lineno) for n in _string_nodes(tree)]


def literal_homes(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """String constants holding a HOMES literal in a module that is not its home."""
    return [(literal, line) for text, line in _strings(tree) for literal, home in HOMES.items() if literal in text and module != home]


def _word_values() -> frozenset[str]:
    """The printed words of settings.toml `[words]` that carry a letter (a bare sign is no word)."""
    table: dict[str, str] = dict(tomllib.loads((ROOT / SETTINGS_TOML).read_text(encoding="utf-8"))["words"])
    return frozenset(v for v in table.values() if any(c.isalpha() for c in v))


TEXT_SINKS = {"text": 1, "upward_text": 1, "Cell": 0, "Paragraph": 0, "Heading": 0, "writerow": 0}  # callee: arguments before the text
LEAVES = ast.Constant | ast.Tuple | ast.List | ast.Set | ast.IfExp | ast.BoolOp


def _consts(node: ast.AST) -> set[int]:
    """Ids of the string constants reached through tuples, lists, sets, conditionals and `or` only, never through a call."""
    if isinstance(node, ast.Constant):
        return {id(node)}
    if not isinstance(node, LEAVES):
        return set()
    return {i for child in ast.iter_child_nodes(node) for i in _consts(child)}


def _printed_ids(tree: ast.AST) -> set[int]:
    """Ids of the string constants that reach a `TEXT_SINKS` callee, directly or through a local assigned in the same function (R794)."""
    ids: set[int] = set()
    for scope in [tree, *(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef))]:
        local: dict[str, set[int]] = defaultdict(set)
        for node in ast.walk(scope):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    local[getattr(t, "id", "")] |= _consts(node.value)
        for node in ast.walk(scope):
            if isinstance(node, ast.Call) and (skip := TEXT_SINKS.get(getattr(node.func, "id", getattr(node.func, "attr", "")))) is not None:
                for arg in [*node.args[skip:], *(k.value for k in node.keywords)]:
                    ids |= _consts(arg) | (local[arg.id] if isinstance(arg, ast.Name) else set())
    return ids


def word_literals(tree: ast.AST, _module: str) -> list[tuple[str, int]]:
    """String constants equal to a `[words]` value that reach a text sink: the word is typed outside its home (R503 W4)."""
    words = _word_values()
    printed = _printed_ids(tree)
    return [(str(n.value), n.lineno) for n in _string_nodes(tree) if n.value in words and id(n) in printed]


MAPPING_READS = frozenset(["get", "pop", "setdefault"])


def _selected_operands(node: ast.AST) -> list[ast.expr]:
    """What a member would select by in `node`: compare, key, subscript, match or `.get`."""
    out: list[ast.expr] = []
    if isinstance(node, ast.Compare):
        out = [node.left, *node.comparators]
    elif isinstance(node, ast.Dict):
        out = [k for k in node.keys if k is not None]
    elif isinstance(node, ast.Subscript):
        out = [node.slice]
    elif isinstance(node, ast.Match):
        out = [node.subject]
    elif isinstance(node, ast.MatchValue):
        out = [node.value]
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args:
        out = [node.args[0]] if node.func.attr in MAPPING_READS else []
    return out


def _enum_lookup(node: ast.AST) -> str | None:
    """The enum name of `PageKind[...]`, a member picked by a string."""
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
        return node.value.id if node.value.id in SELECTION_ENUMS else None
    return None


def selection_branches(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """Members of `PageKind` that select a branch or a value outside derive."""
    if module.startswith(SELECTION_HOMES):
        return []
    found: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        found.extend(
            (op.value.id, line)
            for op in _flat(_selected_operands(node))
            if isinstance(op, ast.Attribute) and isinstance(op.value, ast.Name) and op.value.id in SELECTION_ENUMS
        )
        if (name := _enum_lookup(node)) is not None:
            found.append((name, line))
    return found


def _flat(operands: list[ast.expr]) -> list[ast.expr]:
    """The operands with every tuple, list and set unpacked to its members."""
    out: list[ast.expr] = []
    for op in operands:
        if isinstance(op, ast.Tuple | ast.List | ast.Set):
            out.extend(_flat(list(op.elts)))
        else:
            out.append(op)
    return out


def definitions(sources: dict[str, str]) -> dict[str, list[str]]:
    """Selection name -> the modules defining it (a `def` or a module-level assignment)."""
    found: dict[str, list[str]] = {name: [] for name in SELECTIONS}
    for module, source in sources.items():
        for node in ast.walk(ast.parse(source)):
            names = []
            if isinstance(node, ast.FunctionDef):
                names = [node.name]
            elif isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            for name in names:
                if name in SELECTIONS and module not in found[name]:
                    found[name].append(module)
    return found


def _is_render(module: str) -> bool:
    return module.split(".", maxsplit=1)[0] == RENDER_PACKAGE


def _type_checking_ids(tree: ast.AST) -> set[int]:
    """The ids of every node under an `if TYPE_CHECKING:` block."""
    return {
        id(inner) for node in ast.walk(tree) if isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test) for inner in ast.walk(node)
    }


DERIVE = "fransys_model.derive"
KINDS = ("function", "class", "constant")
MEMO_WRAPPERS = frozenset(["Memo"])
Defs = dict[str, dict[str, tuple[str, ...]]]


def _target_module(node: ast.ImportFrom, module: str, *, is_package: bool) -> str:
    """The dotted module an `ImportFrom` in `module` reads, relative levels resolved."""
    if not node.level:
        return node.module or ""
    base = module.split(".")
    if not is_package:
        base = base[:-1]
    base = base[: len(base) - (node.level - 1)]
    return ".".join([*base, *([node.module] if node.module else [])])


def _assigned_kind(value: ast.expr | None) -> str:
    """A `Memo(f)` wrapper is a named function; any other assignment is a constant."""
    wrapped = isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id in MEMO_WRAPPERS
    return "function" if wrapped else "constant"


def _module_defs(tree: ast.Module, module: str, *, is_package: bool) -> dict[str, tuple[str, ...]]:
    """Module-level name -> `(kind,)` for a def, class or assignment, `("from", module, name)`."""
    out: dict[str, tuple[str, ...]] = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            out[node.name] = ("function",)
        elif isinstance(node, ast.ClassDef):
            out[node.name] = ("class",)
        elif isinstance(node, ast.Assign):
            kind = (_assigned_kind(node.value),)
            out.update({t.id: kind for t in node.targets if isinstance(t, ast.Name)})
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            out[node.target.id] = (_assigned_kind(node.value),)
        elif isinstance(node, ast.ImportFrom):
            target = _target_module(node, module, is_package=is_package)
            out.update({(a.asname or a.name): ("from", target, a.name) for a in node.names})
    return out


def _resolve(defs: Defs, module: str, name: str, depth: int = 8) -> str | None:
    """The kind of `name` in `module`, following `from x import y [as z]` chains."""
    entry = defs.get(module, {}).get(name)
    if entry is None:
        return "module" if f"{module}.{name}" in defs else None
    if entry[0] != "from":
        return entry[0]
    return _resolve(defs, entry[1], entry[2], depth - 1) if depth else None


Resolved = dict[str, dict[str, str]]


def derive_modules(sources: dict[str, str] | None = None) -> Resolved:
    """Derive module -> name -> "function", "class" or "constant", imports followed.

    `sources` is module -> source text; None reads `fransys_model` from the tree.
    """
    if sources is None:
        sources = {module: path.read_text(encoding="utf-8") for module, path in src_modules() if module.split(".")[0] == "fransys_model"}
    defs: Defs = {
        module: _module_defs(
            ast.parse(text),
            module,
            is_package=any(other.startswith(module + ".") for other in sources),
        )
        for module, text in sources.items()
    }
    resolved: Resolved = {}
    for module in defs:
        if module == DERIVE or module.startswith(DERIVE + "."):
            kinds = {name: _resolve(defs, module, name) for name in defs[module]}
            resolved[module] = {n: k for n, k in kinds.items() if k in KINDS}
    return resolved


def derive_kinds(resolved: Resolved | None = None) -> dict[str, str]:
    """Every name of `fransys_model.derive` and its modules -> its kind (a function wins a tie)."""
    kinds: dict[str, str] = {}
    for names in (derive_modules() if resolved is None else resolved).values():
        for name, kind in names.items():
            if kinds.get(name) != "function":
                kinds[name] = kind
    return kinds


_RESOLVED_CACHE: Resolved = {}


def _tree_resolved() -> Resolved:
    if not _RESOLVED_CACHE:
        _RESOLVED_CACHE.update(derive_modules())
    return _RESOLVED_CACHE


def _is_derive(module: str | None) -> bool:
    return module == DERIVE or (module or "").startswith(DERIVE + ".")


def _dotted(node: ast.AST) -> str | None:
    """`a.b.c` for a chain of names and attributes, else None."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and (head := _dotted(node.value)):
        return f"{head}.{node.attr}"
    return None


def _module_aliases(tree: ast.AST, resolved: Resolved) -> dict[str, str]:
    """Local name -> dotted module, for `import x.y as a` and `from x import y` of a module."""
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            aliases.update({a.asname: a.name for a in node.names if a.asname})
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for a in node.names:
                if (full := f"{node.module}.{a.name}") in resolved:
                    aliases[a.asname or a.name] = full
    return aliases


def _star_imports(node: ast.ImportFrom, resolved: Resolved) -> list[tuple[str, int]]:
    """One site per public derive function a `from derive import *` brings in."""
    if not any(a.name == "*" for a in node.names):
        return []
    names = resolved.get(node.module or "", {})
    return [(n, node.lineno) for n, k in names.items() if k == "function" and n[0] != "_"]


def _attribute_use(node: ast.Attribute, aliases: dict[str, str], resolved: Resolved) -> str | None:
    """The derive function `d.f` or `fransys_model.derive.f` names, else None."""
    head, _, rest = (_dotted(node.value) or "").partition(".")
    base = ".".join(part for part in (aliases.get(head, head), rest) if part)
    return node.attr if resolved.get(base, {}).get(node.attr) == "function" else None


def _derive_function_imports(tree: ast.AST, resolved: Resolved) -> list[tuple[str, int]]:
    """Every derive function the tree imports by name, by `*`, or reads off a module alias."""
    skip = _type_checking_ids(tree)
    kinds = derive_kinds(resolved)
    aliases = _module_aliases(tree, resolved)
    found = []
    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        if isinstance(node, ast.ImportFrom) and _is_derive(node.module):
            found.extend(_star_imports(node, resolved))
            found.extend((a.name, node.lineno) for a in node.names if kinds.get(a.name) == "function")
        elif isinstance(node, ast.Attribute) and (name := _attribute_use(node, aliases, resolved)):
            found.append((name, node.lineno))
    return [(name, line) for name, line in found if name not in TITLE_BLOCK_TEXT]


def render_derive_imports(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """Derive functions render uses: imported, star-imported or read off a module alias."""
    return _derive_function_imports(tree, _tree_resolved()) if _is_render(module) else []


def render_model_imports(source: str) -> set[str]:
    """The `fransys_model` modules a render source imports beyond layout, vocab, kernel, derive."""
    bad = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            targets = [node.module]
        elif isinstance(node, ast.Import):
            targets = [alias.name for alias in node.names]
        else:
            continue
        for target in targets:
            top, _, rest = target.partition(".")
            if top == "fransys_model" and rest.split(".")[0] not in RENDER_MODEL_OK:
                bad.add(target)
    return bad


def render_svg_literals(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """String constants in render, overview and reports that open an SVG element."""
    if module.split(".", maxsplit=1)[0] not in SVG_FREE_PACKAGES:
        return []
    return [(tag, line) for text, line in _strings(tree) for tag in SVG_TAGS if text.lstrip().startswith(tag)]


def facade_field_reads(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """Loads of `.unit`, `.parent`, `.kind` or `.installed` in the facade, bar a Path's parent."""
    if module.split(".", maxsplit=1)[0] != FACADE:
        return []
    id_reads = _id_kind_reads(tree)
    return [
        (node.attr, node.lineno)
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and isinstance(node.ctx, ast.Load)
        and node.attr in FACADE_FIELDS
        and not _is_path_parent(node)
        and id(node) not in id_reads
    ]


def _is_path_parent(node: ast.Attribute) -> bool:
    """True for `.parent` of a receiver named in `PATH_RECEIVERS` (`path`, `release.path`)."""
    base = node.value
    name = base.id if isinstance(base, ast.Name) else getattr(base, "attr", None)
    return node.attr == "parent" and name in PATH_RECEIVERS


def _model_door_imports(tree: ast.AST, module: str) -> list[tuple[str, list[str], int]]:
    """`(door, names, line)` for every `fransys_model` import; `*` stands for a whole module."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and not node.level and node.module:
            top, _, rest = node.module.partition(".")
            if top != MODEL:
                continue
            if not rest:
                found.extend((a.name, ["*"], node.lineno) for a in node.names)
            else:
                found.append((rest.split(".")[0], [a.name for a in node.names], node.lineno))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                top, _, rest = alias.name.partition(".")
                if top == MODEL:
                    found.append((rest.split(".")[0], ["*"], node.lineno))
    for door, _, line in found:
        if door not in ALL_DOORS:
            where = f"{module}:{line} imports fransys_model.{door}, not one of {sorted(ALL_DOORS)}"
            msg = f"{where}: add the door to MODEL_DOORS or fix the import"
            raise ValueError(msg)
    return found


def model_doors(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """A `fransys_model` door the package may not use; for an output, a `vocab` name too."""
    package = module.split(".", maxsplit=1)[0]
    if package in MODEL_DOORS_UNSCANNED:
        return []
    if package not in MODEL_DOORS:
        msg = f"{module}: {package} is not in MODEL_DOORS: add its row or an exemption"
        raise ValueError(msg)
    found = []
    for door, names, line in _model_door_imports(tree, module):
        if door not in MODEL_DOORS[package]:
            found.append((f"{MODEL}.{door}", line))
        elif door == "vocab" and package in OUTPUTS:
            found.extend((f"{MODEL}.vocab", line) for name in names if name not in OUTPUT_VOCAB_NAMES)
    return found


def _package_key(module: str, name: str) -> str:
    return f"{module.split('.', maxsplit=1)[0]}::{name}"


def _vocab_aliases(tree: ast.AST) -> set[str]:
    """Local names bound to the `fransys_model.vocab` module."""
    aliases = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == MODEL and not node.level:
            aliases |= {a.asname or a.name for a in node.names if a.name == "vocab"}
        elif isinstance(node, ast.Import):
            aliases |= {a.asname for a in node.names if a.asname and a.name == VOCAB_MODULE}
    return aliases


@functools.cache
def vocab_reexport_names() -> frozenset[str]:
    """The lowercase names in `fransys_model.vocab.__all__`, read from `lean_surface`."""
    lean_surface = load_script("fransys_lean_surface", "lean_surface.py")
    names: frozenset[str] = frozenset(str(n) for n in lean_surface.surface_names([VOCAB_MODULE])[VOCAB_MODULE])
    return frozenset(n for n in names if n[:1].islower())


def vocab_reexports(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """Reads of a lowercase `vocab` name outside `fransys_model`: an import or `vocab.name`."""
    if module.split(".", maxsplit=1)[0] == MODEL:
        return []
    names = vocab_reexport_names()
    aliases = _vocab_aliases(tree)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == VOCAB_MODULE and not node.level:
            found.extend((a.name, node.lineno) for a in node.names if a.name in names)
        elif (
            isinstance(node, ast.Attribute)
            and isinstance(node.ctx, ast.Load)
            and node.attr in names
            and ((isinstance(node.value, ast.Name) and node.value.id in aliases) or ast.unparse(node.value) == VOCAB_MODULE)
        ):
            found.append((node.attr, node.lineno))
    return found


def _name_key(_module: str, name: str) -> str:
    return name


# A scanner listed here keys its sites by this function of (module, name), not `module::name`,
# and records each site as `module:line`.
GROUPERS: dict[Scanner, Callable[[str, str], str]] = {
    model_doors: _package_key,
    vocab_reexports: _name_key,
}


SCANNERS: dict[str, Scanner] = {
    "field_reads": field_reads,
    "table_walks": table_walks,
    "kind_reads": kind_reads,
    "kind_reads_legacy_layout": kind_reads_legacy_layout,
    "literal_homes": literal_homes,
    "word_literals": word_literals,
    "selection_branches": selection_branches,
    "render_derive_imports": render_derive_imports,
    "render_svg_literals": render_svg_literals,
    "model_doors": model_doors,
    "vocab_reexports": vocab_reexports,
    "order_sites": order_sites,
    "core_order_sites": core_order_sites,
    "core_text_keys": core_text_keys,
    "order_id_reads": order_id_reads,
    "order_comparison_sites": order_comparison_sites,
    "order_key_defs": order_key_defs,
    "text_joins": text_joins,
}


def load_allowlist() -> dict[str, Any]:
    """The tables of `one-home.toml`."""
    allowlist: dict[str, Any] = tomllib.loads(ALLOWLIST.read_text(encoding="utf-8"))
    return allowlist


def compare(sites: Mapping[str, Sequence[int | str]], allowed: dict[str, int]) -> list[str]:
    """One problem line per site over its count (naming `module:line`) or under it."""
    problems = []
    for key in sorted(sites.keys() | allowed.keys()):
        lines, limit = sites.get(key, []), allowed.get(key, 0)
        module = key.split("::")[0]
        if len(lines) > limit:
            where = ", ".join(s if isinstance(s, str) else f"{module}:{s}" for s in lines)
            problems.append(f"{key} read {len(lines)} times, allowed {limit}: {where}")
        elif len(lines) < limit:
            problems.append(f"{key} read {len(lines)} times, allowed {limit}: lower the allowlist")
    return problems


def render(tables: dict[str, Sites]) -> str:
    """The `one-home.toml` text for the scanned sites."""
    out = [HEADER]
    for section, sites in tables.items():
        out.append(f"\n[{section}]\n")
        out.extend(f'"{key}" = {len(lines)}\n' for key, lines in sorted(sites.items()))
    return "".join(out)


def write() -> None:
    """Rewrite `one-home.toml` from the tree, as `lean_check.py` writes `ceilings.toml`."""
    tables = {section: scan_tree(scanner) for section, scanner in SCANNERS.items()}
    text = render({**tables, "library_twins": library_twins()})
    ALLOWLIST.write_text(text, encoding="utf-8", newline="\n")


def gate(section: str, *, done: bool = False) -> list[str]:
    """The problems of one gate; `done` marks a section at zero: no site, an empty table."""
    sites = scan_tree(SCANNERS[section])
    allowed = load_allowlist()[section]
    if done:
        found = [f"{key}: {', '.join(map(str, lines))}" for key, lines in sorted(sites.items())]
        msg = f"[{section}] stock reached zero; read the fact in fransys_model.derive instead: "
        assert not sites, msg + "; ".join(found)
        assert not allowed, f"[{section}] of one-home.toml must be empty: its stock reached zero"
        return []
    assert sites, f"the {section} walk found no site"
    assert allowed, f"[{section}] of one-home.toml is empty"
    return compare(sites, allowed)


def test_no_library_twin_grows_or_stays_after_its_deletion():
    assert compare(library_twins(), load_allowlist()["library_twins"]) == []


def _fake_library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, src: str) -> dict[str, list[int | str]]:
    """A one-module library `fakelib` (a submodule `sub` with an `__all__` and an enum) against one source module `src`."""
    lib = tmp_path / "fakelib"
    lib.mkdir()
    (lib / "__init__.py").write_text("__all__ = []\n", encoding="utf-8")
    (lib / "sub.py").write_text(
        'from enum import Enum\n__all__ = ["Thing", "Mode"]\nclass Thing: ...\n'
        'class Mode(Enum):\n    A = "a"\n    B = "b"\n    C = "c"\n    D = "d"\n    E = "e"\n',
        encoding="utf-8",
    )
    source = tmp_path / "mod.py"
    source.write_text(src, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(library_twins_scan, "LIBRARIES", ("fakelib",))
    monkeypatch.setattr(library_twins_scan, "src_modules", lambda: [("mod", source)])
    return library_twins()


def test_a_library_submodule_surface_is_scanned(tmp_path, monkeypatch):
    assert "name:mod::Thing" in _fake_library(tmp_path, monkeypatch, "class Thing: ...\n")


def test_an_enum_repeating_a_library_enum_is_a_twin(tmp_path, monkeypatch):
    src = "from enum import Enum\nclass Twin(Enum):\n    A = 'a'\n    B = 'b'\n    C = 'c'\n    D = 'd'\n"
    assert "enum:mod::Twin" in _fake_library(tmp_path, monkeypatch, src)


def test_an_enum_sharing_two_members_is_no_twin(tmp_path, monkeypatch):
    src = "from enum import Enum\nclass Other(Enum):\n    A = 'a'\n    B = 'b'\n    X = 'x'\n    Y = 'y'\n"
    assert not [k for k in _fake_library(tmp_path, monkeypatch, src) if k.startswith("enum:")]


def test_the_widened_gate_no_longer_reports_the_adopt_des_enum():
    sites = library_twins()
    assert "enum:fransys_model.vocab.enums::OperatedBy" not in sites
    assert "name:fransys.pipeline::check" in sites


def test_the_library_twin_gate_catches_a_re_added_enum(tmp_path, monkeypatch):
    twin = tmp_path / "twin.py"
    twin.write_text("from enum import Enum\n\n\nclass Direction(Enum):\n    UP = 1\n    DOWN = 2\n", encoding="utf-8")
    monkeypatch.setattr(library_twins_scan, "src_modules", lambda: [("fransys_x.twin", twin)])
    sites = library_twins()
    assert sites["name:fransys_x.twin::Direction"] == ["fransys_x.twin::Direction"]
    assert compare(sites, {}) != []


def test_the_plc_channel_template_facets_are_read_only_in_roles():
    """ "Is a channel" is `function_channels`: no other module reads the template-keyed `plc_channel_facets`."""
    readers = {
        path.name
        for path in (ROOT / "packages").glob("*/src/**/*.py")
        if path.name not in {"roles.py", "part.py"} and "plc_channel_facets" in path.read_text(encoding="utf-8")
    }
    assert not readers, readers


def test_no_field_read_outside_its_fact_module():
    assert gate("field_reads") == []


def test_no_raw_table_walk_outside_the_model():
    assert gate("table_walks") == []


def test_no_kind_branch_outside_the_role_fact():
    assert gate("kind_reads") + gate("kind_reads_legacy_layout", done=True) == []


def test_the_field_gate_can_fail():
    module = "fransys_model.derive.bom"
    sites = scan(field_reads, "x = fn.kind\ny = port.pin_role\nport.pin_role = 1\n", module)
    assert {k: len(v) for k, v in sites.items()} == {f"{module}::kind": 1, f"{module}::pin_role": 1}
    assert compare(sites, {}) != []
    assert "fransys_model.derive.bom:1" in compare(sites, {})[0]
    assert compare(sites, {f"{module}::kind": 2, f"{module}::pin_role": 1}) == [f"{module}::kind read 1 times, allowed 2: lower the allowlist"]
    home = FACT_FIELDS["function.kind"]
    assert scan(field_reads, "x = fn.kind", home) == {}


def test_the_field_gate_skips_id_kind_but_counts_record_kind():
    module = "fransys_model.derive.bom"
    source = "def f(h: Id[Net], rec: Record):\n    a = h.kind\n    b = x.id.kind\n    c = rec.kind\n"
    sites = scan(field_reads, source, module)
    assert sites == {f"{module}::kind": [4]}
    facade = scan(facade_field_reads, source, "fransys.x")
    assert facade == {"fransys.x::kind": [4]}


def test_the_facade_gate_still_fails_on_a_record_kind_read():
    source = "def f(h: Id[Net], rec: Record):\n    a = h.kind\n    return rec.kind\n"
    sites = scan(facade_field_reads, source, "fransys.x")
    assert sites == {"fransys.x::kind": [3]}
    assert compare(sites, {}) != []


def test_the_field_gate_counts_class_pattern_keywords():
    module = "fransys_model.derive.bom"
    source = "match x:\n    case Ref(kind=k, pin_role=r):\n        pass\n    case int(plain):\n        pass\n"
    sites = scan(field_reads, source, module)
    assert {k: len(v) for k, v in sites.items()} == {f"{module}::kind": 1, f"{module}::pin_role": 1}
    assert compare(sites, {}) != []
    home_sites = scan(field_reads, source, FACT_FIELDS["function.kind"])
    assert not any(key.endswith("::kind") for key in home_sites)


def test_the_field_gate_counts_positional_class_patterns():
    module = "fransys_model.derive.bom"
    source = "match x:\n    case SheetKey(document, kind, ordinal):\n        pass\n"
    sites = scan(field_reads, source, module)
    assert {k: len(v) for k, v in sites.items()} == {f"{module}::kind": 1}


def test_an_unresolvable_positional_class_pattern_fails_with_the_fix():
    source = "match x:\n    case NoSuchRecord(a):\n        pass\n"
    with pytest.raises(AssertionError, match=r"x\.y:2: .*NoSuchRecord.*use a keyword pattern"):
        scan(field_reads, source, "x.y")


def test_the_kind_gate_skips_current_and_limit_role_values():
    module = "fransys_model.vocab.x"
    source = "a = Current.AC\nb = LimitRole.MAX\nc = bound.kind is Current.AC\n"
    assert scan(kind_reads, source, module) == {}
    planted = source + "e = bound.role is TerminalBoundary.LINE\nf = port.pin_role\n"
    assert {k.split("::")[1]: v for k, v in scan(kind_reads, planted, module).items()} == {"TerminalBoundary": [4]}
    assert {k.split("::")[1]: v for k, v in scan(field_reads, planted, module).items()} == {"pin_role": [5]}


def test_the_kind_gate_counts_a_member_only_where_it_is_asked():
    module = "fransys_author.x"
    assert scan(kind_reads, "f(kind=FunctionKind.X)\nk = {a: ConductorKind.WIRE}\n", module) == {}
    asked = "a.kind is FunctionKind.X\nmatch k:\n    case ItemKind.STRIP:\n        pass\n"
    assert {k.split("::")[1]: v for k, v in scan(kind_reads, asked, module).items()} == {"FunctionKind": [1], "ItemKind": [3]}
    named = "K = frozenset({FunctionKind.X, FunctionKind.Y})\nok = a.kind in K\n"
    assert {k.split("::")[1]: v for k, v in scan(kind_reads, named, module).items()} == {"FunctionKind": [1, 1]}
    unnamed = "K = frozenset({FunctionKind.X, FunctionKind.Y})\nd = {NetClass.PE} - s\n"
    assert scan(kind_reads, unnamed, module) == {}


def test_a_bound_receiver_counts_where_no_current_is_named():
    source = "if bound.kind is ItemKind.STRIP:\n    pass\n"
    sites = scan(field_reads, source, "fransys_model.derive.x")
    assert {k.split("::")[1]: v for k, v in sites.items()} == {"kind": [1]}
    assert scan(kind_reads, source, "fransys_model.derive.x")


def test_write_is_idempotent_and_keeps_the_header(tmp_path, monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "ALLOWLIST", tmp_path / "one-home.toml")
    monkeypatch.setattr(sys.modules[__name__], "scan_tree", lambda _scanner: {"b::f": [1, 2], "a::f": [3]})
    monkeypatch.setattr(sys.modules[__name__], "library_twins", lambda: {"T": ["x"]})
    write()
    first = ALLOWLIST.read_text()
    write()
    assert ALLOWLIST.read_text() == first
    assert first.startswith(HEADER)
    assert first.index('"a::f"') < first.index('"b::f"')


def test_a_core_marker_kind_is_skipped_only_in_write_markers():
    named = "from fransys_layout.core import Marker\nk = marker.kind\n"
    assert scan(field_reads, named, MARKER_MODULE) == {}
    planted = named + "j = item.kind\n"
    sites = scan(field_reads, planted, MARKER_MODULE)
    assert {k.split("::")[1]: v for k, v in sites.items()} == {"kind": [3]}
    for other in ("fransys_el.x", "fransys_el.write_markers_x"):
        sites = scan(field_reads, named, other)
        assert {k.split("::")[1]: v for k, v in sites.items()} == {"kind": [2]}


def test_the_raw_table_gate_can_fail():
    module = "fransys_layout.stages.x"
    source = "a = terminals(model)\nb = tables.items(model)\nc = model.tables['x']\nd = items.get(1)\n"
    sites = scan(table_walks, source, module)
    assert {k.split("::")[1]: v for k, v in sites.items()} == {
        "terminals": [1],
        "items": [2],
        "tables[]": [3],
    }
    assert compare(sites, {}) != []
    assert scan(table_walks, source, "fransys_model.derive.bom") == {}
    aliased = scan(table_walks, "from m import units as u\nx = u(model)\n", module)
    assert aliased == {f"{module}::units": [2]}


def test_core_is_out_of_the_read_scopes():
    source = "a = x.unit\nb = x.kind == 'a'\nc = terminals(model)\nd = model.tables['x']\n"
    core, other = "fransys_layout.core.cut", "fransys_layout.stages.cut"
    for scanner in (field_reads, kind_reads_legacy_layout, table_walks):
        assert scan(scanner, source, core) == {}
    assert scan(field_reads, source, other) != {}
    assert scan(kind_reads_legacy_layout, source, other) != {}
    assert scan(table_walks, source, other) != {}


def test_the_kind_gate_can_fail():
    module = "fransys_model.derive.bom"
    source = (
        "if fn.kind is FunctionKind.COIL:\n    pass\n"
        "ok = box.kind == 'unit'\n"
        "ok = 'unit' != box.kind\n"
        "ok = box.kind in ('a', 'b')\n"
        "x = Energy.DC\ny = box.kind == other\nz = box.name == 'unit'\n"
        "w = x is enums.TerminalBoundary.LINE\n"
    )
    sites = scan(kind_reads, source, module)
    assert {k.split("::")[1]: v for k, v in sites.items()} == {
        "FunctionKind": [1],
        "kind==str": [3, 4, 5],
        "TerminalBoundary": [9],
    }
    assert "fransys_model.derive.bom:1" in compare(sites, {})[0]
    assert scan(kind_reads, source, "fransys_model.derive.facts.roles") == {}
    assert scan(kind_reads, source, "fransys_parts._fields") == {}
    assert scan(kind_reads, source, "fransys_layout.x") == {}
    assert scan(kind_reads_legacy_layout, source, module) == {}
    assert scan(kind_reads_legacy_layout, source, "fransys_layout.x") != {}


def test_no_homed_literal_outside_its_home():
    sites = scan_tree(literal_homes)
    assert compare(sites, load_allowlist()["literal_homes"]) == []
    files = dict(src_modules())
    for literal, home in HOMES.items():
        path = ROOT / home if home == SETTINGS_TOML else files.get(home)
        assert path is not None, f"HOMES home {home} does not exist: drop the row"
        assert literal in path.read_text(encoding="utf-8"), f"{literal!r} not in {home}"


def test_a_selection_is_defined_in_one_module():
    sources = {m: p.read_text(encoding="utf-8") for m, p in src_modules()}
    found = definitions(sources)
    assert {n: m for n, m in found.items() if len(m) != 1} == {}, "define it in one module"


def test_no_preset_or_page_kind_branch_outside_derive():
    assert gate("selection_branches") == []


def test_the_facade_reads_no_record_field():
    assert compare(scan_tree(facade_field_reads), {}) == []
    assert "facade_field_reads" not in load_allowlist()


def test_no_words_value_typed_outside_settings_toml():
    sites = scan_tree(word_literals)
    assert compare(sites, load_allowlist()["word_literals"]) == []


def test_the_word_gate_can_fail():
    module = "fransys_pdf.x"
    printed = 'ink.text("pin", at, "Block diagram")\nink.text("core", at, "Blockdiagram")\nink.text("core", at, "to")\n'
    local = 'def f():\n    h = "Pin"\n    return Cell(h)\n'
    kept = 'd = {"Pin": 1}\nd["Pin"]\nf(kind="Pin")\nfinding("C", s, "Pin")\nrow = "Pin"\nif a == "Pin":\n    pass\n'
    sources = printed + kept + local + '"""d"""\ne = word(m, "to")\n__all__ = ["Pin"]\n'
    sites = scan(word_literals, sources, module)
    assert {k.split("::")[1]: v for k, v in sites.items()} == {"Block diagram": [1], "to": [3], "Pin": [12]}
    assert compare(sites, {f"{module}::Block diagram": 1, f"{module}::to": 1, f"{module}::Pin": 1}) == []
    assert "fransys_pdf.x:1" in compare(sites, {})[0]


def test_the_literal_gate_can_fail():
    module = "fransys_pdf.x"
    source = 'x = "Digital input channel 3"\ny = f"Own drawing: {x}"\nz = "other"\n'
    sites = scan(literal_homes, source, module)
    assert {k.split("::")[1]: v for k, v in sites.items()} == {
        "Digital input channel": [1],
        "Own drawing: ": [2],
    }
    assert "fransys_pdf.x:1" in compare(sites, {})[0]
    assert compare(sites, {f"{module}::Digital input channel": 2, f"{module}::Own drawing: ": 1}) == [
        f"{module}::Digital input channel read 1 times, allowed 2: lower the allowlist"
    ]
    home = HOMES["Digital input channel"]
    assert scan(literal_homes, source, home).keys() == {f"{home}::Own drawing: "}
    docstring = '"""Digital input channel."""\ndef f():\n    """Own drawing: x"""\n'
    assert scan(literal_homes, docstring, module) == {}


def test_the_selection_gate_can_fail():
    module = "fransys_pdf.x"
    source = (
        "if kind is PageKind.PARTS_LIST:\n    pass\n"
        "ok = kind in (PageKind.COVER, PageKind.NOTES)\n"
        "table = {PageKind.PARTS_LIST: f, Energy.DC: g}\n"
        "bad = other is Energy.DC\n"
    )
    sites = scan(selection_branches, source, module)
    assert {k.split("::")[1]: v for k, v in sites.items()} == {
        "PageKind": [1, 3, 3, 4],
    }
    assert scan(selection_branches, source, "fransys_model.derive.x") == {}
    two = {"a": "def drawn_pages(): pass", "b": "drawn_pages = Memo(f)", "c": "x = 1"}
    assert definitions(two)["drawn_pages"] == ["a", "b"]
    assert definitions({"c": "x = 1"})["drawn_pages"] == []


def test_every_selection_enum_is_a_class_in_src():
    classes = {n.name for _, p in src_modules() for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))) if isinstance(n, ast.ClassDef)}
    assert classes >= SELECTION_ENUMS
    assert not classes >= SELECTION_ENUMS | {"DocumentPreset"}


def _enum_sites(source: str) -> dict[str, list[int | str]]:
    sites = scan(selection_branches, source, "fransys_pdf.x")
    return {k.split("::")[1]: sorted(v) for k, v in sites.items()}


def test_the_selection_gate_flags_a_match_on_a_member():
    source = (
        "match kind:\n    case PageKind.PARTS_LIST | PageKind.COVER:\n        pass\n"
        "    case PageKind.NOTES:\n        pass\n"
        "match PageKind.NOTES:\n    case _:\n        pass\n"
    )
    assert _enum_sites(source) == {"PageKind": [2, 2, 4, 6]}
    assert "fransys_pdf.x:2" in " ".join(compare(scan(selection_branches, source, "fransys_pdf.x"), {}))
    plain = 'match kind:\n    case "bom":\n        pass\n    case Energy.DC:\n        pass\n'
    assert _enum_sites(plain) == {}


def test_the_selection_gate_flags_a_name_or_member_subscript():
    source = 'a = PageKind["PARTS_LIST"]\nb = table[PageKind.PARTS_LIST]\nc = table[PageKind.COVER, 1]\n'
    assert _enum_sites(source) == {"PageKind": [1, 2, 3]}
    near = "a = table[kind]\nb = Other['BOM']\nc = table[Energy.DC]\nd: dict[PageKind, str] = {}\n"
    assert _enum_sites(near) == {}


def test_the_selection_gate_flags_a_mapping_read_keyed_by_a_member():
    source = "a = t.get(PageKind.PARTS_LIST)\nb = t.get(PageKind.COVER, d)\nc = t.pop(PageKind.NOTES)\nd = t.setdefault(PageKind.COVER, [])\n"
    assert _enum_sites(source) == {"PageKind": [1, 2, 3, 4]}
    near = "a = t.get(kind)\nb = t.get('x', PageKind.PARTS_LIST)\nc = t.update(PageKind.PARTS_LIST)\n"
    assert _enum_sites(near) == {}


def test_the_facade_gate_can_fail():
    source = "a = x.unit\nb = y.parent\nc = z.kind\nd = w.installed\ne = w.name\nf.unit = 1\n"
    sites = scan(facade_field_reads, source, "fransys.pipeline")
    assert {k.split("::")[1]: v for k, v in sites.items()} == {
        "unit": [1],
        "parent": [2],
        "kind": [3],
        "installed": [4],
    }
    assert "fransys.pipeline:2" in " ".join(compare(sites, {}))
    assert compare({"fransys.pipeline::unit": [1]}, {"fransys.pipeline::unit": 2}) == [
        "fransys.pipeline::unit read 1 times, allowed 2: lower the allowlist"
    ]
    assert scan(facade_field_reads, source, "fransys._subjects") != {}
    assert scan(facade_field_reads, source, "fransys_layout.x") == {}
    paths = "a = path.parent\nb = release.path.parent\nc = folder.parent\nd = record.parent\n"
    sites = scan(facade_field_reads, paths, "fransys.pipeline")
    assert {k.split("::")[1]: v for k, v in sites.items()} == {"parent": [4]}


PLANTED = {
    "fransys_model.vocab": "def real_fn(): pass\nclass lower_class: pass\n",
    "fransys_model.derive": (
        "from fransys_model.vocab import real_fn, lower_class\nfrom .a import CamelFn, lower_const, Wrapped, _hidden, limit as top\n"
    ),
    "fransys_model.derive.a": ("def CamelFn(): pass\nlower_const: Final = 3\nWrapped = Memo(f)\nlimit = 3\ndef _hidden(): pass\n"),
    "fransys_model.derive.b": "class OnlyClass: pass\nLIMIT_B = 1\n",
}


def test_the_derive_kind_lookup_can_fail():
    resolved = derive_modules(PLANTED)
    kinds = derive_kinds(resolved)
    assert kinds == {
        "real_fn": "function",
        "lower_class": "class",
        "CamelFn": "function",
        "lower_const": "constant",
        "Wrapped": "function",
        "top": "constant",
        "limit": "constant",
        "_hidden": "function",
        "OnlyClass": "class",
        "LIMIT_B": "constant",
    }
    source = "from fransys_model.derive import real_fn, CamelFn, Wrapped, lower_class, lower_const, top\n"
    flagged = _derive_function_imports(ast.parse(source), resolved)
    assert [name for name, _ in flagged] == ["real_fn", "CamelFn", "Wrapped"]
    sites = {"fransys_render.x::CamelFn": [1]}
    assert "fransys_render.x:1" in " ".join(compare(sites, {}))
    assert _derive_function_imports(ast.parse(source), {}) == []


def _flagged(source: str) -> list[tuple[str, int]]:
    return _derive_function_imports(ast.parse(source), derive_modules(PLANTED))


def _named(source: str) -> str:
    """The `compare(sites, {})` text for a planted render source: it names each `module:line`."""
    sites: Sites = {}
    for name, line in _flagged(source):
        sites.setdefault(f"fransys_render.x::{name}", []).append(line)
    return " ".join(compare(sites, {}))


def test_a_private_derive_function_is_flagged():
    assert _flagged("from fransys_model.derive.a import _hidden\n") == [("_hidden", 1)]
    assert "fransys_render.x:1" in _named("from fransys_model.derive.a import _hidden\n")
    assert _flagged("from fransys_model.derive.b import OnlyClass, LIMIT_B\n") == []


def test_a_star_import_of_derive_is_one_site_per_public_function():
    names = [name for name, _ in _flagged("from fransys_model.derive import *\n")]
    assert names == ["real_fn", "CamelFn", "Wrapped"]
    assert "fransys_render.x:1" in _named("from fransys_model.derive.a import *\n")
    assert _flagged("from fransys_model.derive.b import *\n") == []


def test_a_derive_module_alias_use_is_flagged():
    aliased = "import fransys_model.derive as d\nx = d.real_fn(d.lower_class, d.LIMIT_B)\n"
    assert _flagged(aliased) == [("real_fn", 2)]
    assert _flagged("import fransys_model.derive\nfransys_model.derive.CamelFn()\n") == [("CamelFn", 2)]
    assert _flagged("from fransys_model import derive\nderive.Wrapped(1)\n") == [("Wrapped", 2)]
    assert _flagged("from fransys_model.derive import a\na.CamelFn()\n") == [("CamelFn", 2)]
    assert "fransys_render.x:2" in _named(aliased)
    near = "import other as d\nd.real_fn()\nimport fransys_model.derive as e\ne.lower_const\n"
    assert _flagged(near) == []
    guarded = "if TYPE_CHECKING:\n    import fransys_model.derive as d\n    d.real_fn\n"
    assert _flagged(guarded) == []


def test_a_camel_case_derive_function_is_flagged():
    assert _flagged("from fransys_model.derive import CamelFn, lower_class\n") == [("CamelFn", 1)]
    assert _flagged("from fransys_model.derive import lower_class, lower_const\n") == []


def test_no_package_uses_a_model_door_it_may_not():
    assert gate("model_doors", done=True) == []


def test_no_vocab_reexport_gains_a_reader():
    msg = "a name read 0 times can leave vocab (VOCAB-CLOSE, after P7.7)"
    assert gate("vocab_reexports") == [], msg


def _door_sites(source: str, module: str = "fransys_reports.x") -> dict[str, list[int | str]]:
    return scan(model_doors, source, module)


def test_the_model_door_gate_can_fail():
    allowed = "from fransys_model.derive.bom import f\nfrom fransys_model.kernel import k\n"
    assert _door_sites(allowed) == {}
    forbidden = "x = 1\nfrom fransys_model.layout import Page\n"
    sites = _door_sites(forbidden)
    assert sites == {"fransys_reports::fransys_model.layout": ["fransys_reports.x:2"]}
    assert "fransys_reports.x:2" in compare(sites, {})[0]
    assert compare(sites, {"fransys_reports::fransys_model.layout": 2}) == [
        "fransys_reports::fransys_model.layout read 1 times, allowed 2: lower the allowlist"
    ]
    assert _door_sites("import fransys_model.layout.pages\n") == {"fransys_reports::fransys_model.layout": ["fransys_reports.x:1"]}


def test_a_derive_submodule_counts_as_the_derive_door(monkeypatch):
    monkeypatch.setitem(MODEL_DOORS, "fransys_reports", frozenset(["kernel", "vocab"]))
    sites = _door_sites("from fransys_model.derive.bom import f\nfrom fransys_model import derive\n")
    assert sites == {"fransys_reports::fransys_model.derive": ["fransys_reports.x:1", "fransys_reports.x:2"]}


def test_a_type_checking_model_import_counts():
    source = "if TYPE_CHECKING:\n    from fransys_model.layout import Page\n"
    assert list(_door_sites(source)) == ["fransys_reports::fransys_model.layout"]


def test_an_output_may_import_only_the_listed_vocab_names():
    assert _door_sites("from fransys_model.vocab import PageKind, Aspect\n") == {}
    sites = _door_sites("from fransys_model.vocab import PageKind, items, terminals\n")
    assert sites == {"fransys_reports::fransys_model.vocab": ["fransys_reports.x:1", "fransys_reports.x:1"]}
    inputs = scan(model_doors, "from fransys_model.vocab import items\n", "fransys_author.x")
    assert inputs == {}


def test_the_door_scanner_names_what_it_cannot_judge():
    with pytest.raises(ValueError, match="not in MODEL_DOORS"):
        _door_sites("x = 1\n", "new_package.x")
    with pytest.raises(ValueError, match=r"fransys_reports\.x:1 imports fransys_model\.oops"):
        _door_sites("from fransys_model.oops import a\n")
    assert _door_sites("from fransys_model.layout import Page\n", "fransys_layout.x") == {}
    assert scan(model_doors, "from fransys_model.layout import Page\n", "fransys_model.x") == {}


def _reads(source: str, module: str = "fransys_pdf.x") -> dict[str, list[int | str]]:
    return scan(vocab_reexports, source, module)


def test_the_vocab_reexport_count_can_fail():
    source = (
        "from fransys_model.vocab import terminals, functions, Aspect\nfrom fransys_model import vocab as v\ny = v.identifier(m)\nz = Page.ports\n"
    )
    sites = _reads(source)
    assert sites == {
        "terminals": ["fransys_pdf.x:1"],
        "functions": ["fransys_pdf.x:1"],
        "identifier": ["fransys_pdf.x:3"],
    }
    assert "fransys_pdf.x:1" in compare(sites, {})[0]
    assert compare(sites, {"terminals": 1, "functions": 1, "identifier": 2}) == ["identifier read 1 times, allowed 2: lower the allowlist"]
    assert _reads(source, "fransys_model.derive.x") == {}
    assert _reads("import fransys_model.vocab as v\nv.terminals\n") == {"terminals": ["fransys_pdf.x:2"]}
    assert _reads("import fransys_model.vocab\nfransys_model.vocab.functions\n") == {"functions": ["fransys_pdf.x:2"]}


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        write()
    else:
        sys.exit("usage: uv run python tests/test_one_home.py --write")


MODEL_FRAME_NAMES = frozenset({"frame_column", "frame_row", "frame_cell", "place_text", "cell"})  # SY4: the frame cell is the layout symbols layer's


def _model_frame_defs(source: str) -> list[str]:
    return [n.name for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name in MODEL_FRAME_NAMES]


def test_the_model_defines_no_frame_cell_arithmetic():
    found = [
        f"{module}::{name}"
        for module, path in src_modules()
        if module.startswith("fransys_model")
        for name in _model_frame_defs(path.read_text(encoding="utf-8"))
    ]
    assert not found, f"the frame cell is read through symdef in fransys_layout.symbols (SY4): {found}"


def test_the_frame_cell_gate_can_fail():
    assert _model_frame_defs("def frame_column(x):\n    return x\n") == ["frame_column"]
    assert _model_frame_defs("def row_letter(x):\n    return x\n") == []


def _box_roundings(source: str) -> list[int]:
    """Lines of a `Box(...)` call that builds an edge with `grid_up`: a second rounding of a box (R1706)."""
    return [
        n.lineno
        for n in ast.walk(ast.parse(source))
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id == "Box"
        and any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "grid_up" for a in n.args for c in ast.walk(a))
    ]


def test_a_box_grows_to_the_grid_in_grid_out_only():
    found = [
        f"{module}:{line}"
        for module, path in src_modules()
        if module.startswith("fransys_layout") and module != "fransys_layout.core.row_extent"
        for line in _box_roundings(path.read_text(encoding="utf-8"))
    ]
    assert not found, f"a box is grown to the grid by core grid_out (R1706): {found}"


def test_the_box_rounding_gate_can_fail():
    assert _box_roundings("Box(grid_up(a, 8), 0, 1, 1)\n") == [1]
    assert _box_roundings("Box(a, 0, 1, 1)\ngrid_up(a, 8)\n") == []


_READ_SOURCE = (
    "def f(t: DrawnText, w: Fn, ts: Sequence[DrawnWire], ms: list[Fn]):\n"
    "    a = t.kind\n    b = w.kind\n    c = [x.kind for x in ts]\n    d = [m.kind for m in ms]\n"
    "    for y in ts:\n        e = y.kind\n"
)


def test_the_field_gate_skips_drawing_read_receivers_only():
    module = "fransys_model.derive.bom"
    assert sorted(scan(field_reads, _READ_SOURCE, module)[f"{module}::kind"]) == [3, 5]
    assert scan(field_reads, "def f(t: DrawnText | None):\n    return t.kind\n", module) == {}
    assert scan(field_reads, "def f(t: SlotText):\n    return t.kind\n", module) == {}


def test_the_kind_gate_skips_drawing_read_receivers_only():
    module = "fransys_el.x"
    source = "def f(t: DrawnText, w: Fn):\n    a = t.kind == 'SLOT'\n    b = w.kind == 'x'\n"
    assert scan(kind_reads, source, module) == {f"{module}::kind==str": [3]}


ITEM_OF_PORT_HOME = "fransys_model.derive.facts.item_of_port"


def _port_to_item_copies(tree: ast.AST) -> list[int]:
    """Lines of `functions(m)[ports(m)[p].function].item`: a local copy of `item_of_port`."""

    def called(node: ast.AST, name: str) -> bool:
        return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name

    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and node.attr == "item"
        and isinstance(node.value, ast.Subscript)
        and called(node.value.value, "functions")
        and isinstance(node.value.slice, ast.Attribute)
        and node.value.slice.attr == "function"
        and isinstance(node.value.slice.value, ast.Subscript)
        and called(node.value.slice.value.value, "terminals")
    ]


def test_item_of_port_is_the_one_port_to_item_read():
    """R3821 C5: no module but the home walks `ports` then `functions` to an item."""
    found = [
        f"{module}:{line}"
        for module, path in src_modules()
        if module != ITEM_OF_PORT_HOME
        for line in _port_to_item_copies(ast.parse(path.read_text()))
    ]
    assert not found, f"a local copy of fransys_model.derive.item_of_port: {found}"


def test_the_port_to_item_scan_sees_a_copy():
    copy = "def owner(model, port):\n    return functions(model)[terminals(model)[port].function].item\n"
    assert _port_to_item_copies(ast.parse(copy)) == [2]
    assert not _port_to_item_copies(ast.parse("def f(model, fn):\n    return functions(model)[fn].item\n"))


ITEM_UNIT_HOME = FACT_FIELDS["item.unit"]


def _item_unit_reads(tree: ast.AST) -> list[int]:
    """Lines of `items(m)[i].unit` or `items(m).get(i).unit`: an Item read `item_unit` answers."""

    def items_call(node: ast.AST) -> bool:
        return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "items"

    def held(node: ast.AST) -> bool:
        get = isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get" and items_call(node.func.value)
        return get or (isinstance(node, ast.Subscript) and items_call(node.value))

    return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == "unit" and held(n.value)]


def test_no_item_unit_read_outside_item_unit():
    found = [f"{m}:{n}" for m, p in src_modules() if m != ITEM_UNIT_HOME for n in _item_unit_reads(ast.parse(p.read_text()))]
    assert not found, f"read `item_unit(model, id)` (fransys_model.derive.facts.unit_index): {found}"


def _refdef_parse_uses(tree: ast.AST) -> list[int]:
    """Lines that use `refdef.parse`, however `refdef` or the model's door to it is imported."""
    imports = [(getattr(n, "module", "") or "", a) for n in ast.walk(tree) if isinstance(n, ast.Import | ast.ImportFrom) for a in n.names]
    modules = {a.asname or a.name for _, a in imports if a.name.split(".")[-1] == "refdef"}
    names = {a.asname or a.name for m, a in imports if a.name == "parse" and "refdef" in m.split(".")}
    used: list[ast.expr] = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id in names]
    used += [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == "parse" and ast.unparse(n.value) in modules]
    return [n.lineno for n in used]


def test_refdef_parse_has_one_caller():
    """R6482: an authored tag is parsed in one place, `derive.label_refusal`."""
    found = [m for m, p in src_modules() for _ in _refdef_parse_uses(ast.parse(p.read_text()))]
    assert found == ["fransys_model.derive.instance_tag"], f"refdef.parse has one caller: {found}"


def test_the_refdef_parse_gate_can_fail():
    for head, call in (("from fransys_model.refdef import parse as p", "p"), ("from refdef import parse", "parse")):
        assert _refdef_parse_uses(ast.parse(f"{head}\n{call}('-K1')")) == [2]
    for head, door in (("from fransys_model import refdef", "refdef"), ("import refdef as r", "r")):
        assert _refdef_parse_uses(ast.parse(f"{head}\n{door}.parse('-K1')")) == [2]


def test_the_unit_gate_can_fail():
    assert _item_unit_reads(ast.parse("a = items(m)[i].unit\nb = items(m).get(i).unit\nc = level.unit\nd = items(m)[i].key\n")) == [1, 2]


def _card_edge_literals(tree: ast.AST, module: str) -> list[tuple[str, int]]:
    """Each module constant of the layout or el packages typed as a card-edge side: `"N"`, `"S"` or a tuple of them."""
    if not isinstance(tree, ast.Module) or module.split(".", maxsplit=1)[0] not in ("fransys_layout", "fransys_el"):
        return []
    found = []
    for node in (n for n in tree.body if isinstance(n, ast.Assign | ast.AnnAssign) and n.value is not None):
        values = node.value.elts if isinstance(node.value, ast.Tuple | ast.List) else [node.value]
        if values and all(isinstance(v, ast.Constant) and v.value in ("N", "S") for v in values):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            found.append((", ".join(ast.unparse(t) for t in targets), node.lineno))
    return found


def test_the_card_edges_are_typed_in_layout_toml_only():
    assert scan_tree(_card_edge_literals) == {}


def test_the_card_edge_gate_catches_a_typed_edge():
    source = 'DRIVE: str = "S"\n_NORTH, _SOUTH = "N", "S"\nEDGE = ("N", "S")\nEAST = "E"\ndef f():\n    side = "S"\n'
    got = scan(_card_edge_literals, source, "fransys_el.x")
    assert list(got.values()) == [[1], [2], [3]]
    assert scan(_card_edge_literals, source, "fransys_render.x") == {}
