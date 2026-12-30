"""Import boundaries the `[tool.importlinter]` contracts cannot see (they own the table, decision 0658): surface, third-party, purity, render."""

import ast
import sys
from pathlib import Path
from typing import cast

import pytest
import symdef
import symdef.authoring
from gate_scan import load_script, src_modules
from import_walk import top_level_imports
from test_one_home import (
    INPUTS,
    LAYOUT_FOR_INPUTS,
    compare,
    gate,
    render_derive_imports,
    render_model_imports,
    render_svg_literals,
    scan,
)

ROOT = Path(__file__).resolve().parent.parent
PACKAGES_ROOT = ROOT / "packages"

# `lean_surface` is the one home of "the surface"; the scripts are not a package, so `load_script` loads it.
lean_surface = load_script("fransys_lean_surface", "lean_surface.py")

# import name -> first-party packages it may import: `[tool.importlinter]` in the root pyproject.toml is the one home (decision 0658)
ALLOWED = cast("dict[str, frozenset[str]]", load_script("fransys_import_table", "import_table.py").allowed_table(ROOT))

FIRST_PARTY = frozenset(ALLOWED)

# Every source package gets an entry: packages that import no third-party package, except the
# ones named here. This must cover every package (not just the ones with an exception) because
# `third_party_violations` is only checked for packages listed here -- a package left out of this
# table is never checked for a third-party import at all (decision 0015). Each entry must equal
# root DESIGN 4's third-party column for that package.
THIRD_PARTY: dict[str, frozenset[str]] = {
    "fransys_kernel": frozenset({"refdef", "elecdef"}),
    "fransys_model": frozenset({"refdef", "elecdef"}),
    "electrical_symbols": frozenset({"symdef"}),
    "fransys_parts": frozenset(),
    "fransys_author": frozenset(),
    "fransys_layout": frozenset({"symdef"}),
    "fransys_el": frozenset(),
    "fransys_render": frozenset({"symdef"}),
    "fransys_reports": frozenset({"xlsxwriter"}),
    "fransys_pdf": frozenset(),
    "fransys_kicad": frozenset(),
    "fransys_wago": frozenset(),
    "fransys_overview": frozenset(),
    "fransys_generic": frozenset(),
    "fransys_dxf": frozenset({"ezdxf"}),
    "fransys": frozenset({"typst"}),
}

# A type-checker stub module: importable only under TYPE_CHECKING, absent at runtime, no dependency.
TYPE_CHECKER_ONLY = frozenset({"_typeshed"})


def third_party_violations(package: str, source: str) -> set[str]:
    """Third-party top-level packages that `source` imports and `package` may not."""
    outside = top_level_imports(source) - FIRST_PARTY - sys.stdlib_module_names - TYPE_CHECKER_ONLY
    return outside - THIRD_PARTY[package]


def _source_packages() -> list[Path]:
    """Every `packages/*/src/<name>` directory that holds at least one real `*.py` file.

    A directory left holding only a stale `__pycache__` (git deletes a package's tracked
    files but not the interpreter's cache) is not a package: its `.pyc` files never match
    """
    return sorted(p for p in PACKAGES_ROOT.glob("*/src/*") if p.is_dir() and any(p.rglob("*.py")))


def test_every_source_package_is_in_the_table():
    packages = _source_packages()
    unknown = [p.name for p in packages if p.name not in ALLOWED]
    assert unknown == []
    # A named expectation, not just `unknown == []`: an emptied glob (e.g. a broken pattern)
    # would otherwise pass this test vacuously.
    assert len(packages) == len(ALLOWED)


@pytest.mark.parametrize("package_dir", [p for p in _source_packages() if p.name in THIRD_PARTY], ids=lambda p: p.name)
def test_package_imports_no_third_party_beyond_its_exceptions(package_dir: Path):
    found = {
        f"{path.relative_to(PACKAGES_ROOT)}: {name}"
        for path in package_dir.rglob("*.py")
        for name in third_party_violations(package_dir.name, path.read_text(encoding="utf-8"))
    }
    assert found == set()


def test_the_generic_part_library_imports_nothing_and_only_the_facade_imports_it():
    assert ALLOWED["fransys_generic"] == frozenset()
    assert sorted(name for name, allowed in ALLOWED.items() if "fransys_generic" in allowed) == ["fransys"]


def test_the_table_is_read_from_the_importlinter_contracts(tmp_path: Path):
    contract = '[[tool.importlinter.contracts]]\nid = "table-{}"\nsource_modules = ["{}"]\nforbidden_modules = {}\n'
    config = "[tool.importlinter]\n" + contract.format("a", "a", '["c"]') + contract.format("b", "b", '["a", "c"]') + contract.format("c", "c", "[]")
    (tmp_path / "pyproject.toml").write_text(config, encoding="utf-8")
    table = load_script("fransys_import_table", "import_table.py").allowed_table(tmp_path)
    assert table == {"a": frozenset({"b"}), "b": frozenset(), "c": frozenset({"a", "b"})}


def extra_layout_names(source: str) -> list[tuple[int, str]]:
    """`(line, name)` of every `fransys_model.layout` import beyond `LAYOUT_FOR_INPUTS`."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and not node.level:
            if node.module == "fransys_model.layout":
                found.extend((node.lineno, a.name) for a in node.names)
            elif node.module == "fransys_model":
                found.extend((node.lineno, a.name) for a in node.names if a.name == "layout")
        elif isinstance(node, ast.Import):
            found.extend((node.lineno, a.name) for a in node.names if a.name.startswith("fransys_model.layout"))
    return [(line, name) for line, name in found if name not in LAYOUT_FOR_INPUTS]


def test_inputs_import_no_layout_name_beyond_the_frozen_list():
    files = [path for package in sorted(INPUTS) for path in sorted((PACKAGES_ROOT / package.replace("_", "-") / "src").rglob("*.py"))]
    assert files, "the input source walk found no file"
    extra = [f"{path.relative_to(ROOT)}:{line} {name}" for path in files for line, name in extra_layout_names(path.read_text(encoding="utf-8"))]
    assert extra == [], "an input imports no `layout` name beyond the 9 frozen ones (M10)"


def test_the_frozen_layout_list_check_can_fail():
    assert len(LAYOUT_FOR_INPUTS) == 9
    ok = "from fransys_model.layout import Side, OrderHint\n"
    assert extra_layout_names(ok) == []
    bad = "x = 1\nfrom fransys_model.layout import Side, Page\n"
    assert extra_layout_names(bad) == [(2, "Page")]
    assert extra_layout_names("from fransys_model.layout import *\n") == [(1, "*")]
    assert extra_layout_names("from fransys_model import layout\n") == [(1, "layout")]
    assert extra_layout_names("import fransys_model.layout as lay\n") == [(1, "fransys_model.layout")]
    assert extra_layout_names("from fransys_model.vocab import Page\n") == []


def test_the_third_party_check_can_fail():
    assert third_party_violations("electrical_symbols", "import jsonschema") == {"jsonschema"}
    assert third_party_violations("fransys_model", "import deal") == {"deal"}
    assert third_party_violations("electrical_symbols", "import symdef") == set()
    assert third_party_violations("electrical_symbols", "from . import x\nimport typing") == set()
    assert third_party_violations("fransys_model", "from _typeshed import DataclassInstance") == set()
    assert third_party_violations("fransys_reports", "import symdef") == {"symdef"}
    assert third_party_violations("fransys_layout", "import elecdef") == {"elecdef"}
    assert third_party_violations("fransys_pdf", "import refdef") == {"refdef"}
    assert third_party_violations("fransys_pdf", "import elecdef") == {"elecdef"}
    assert third_party_violations("fransys_kernel", "import refdef") == set()
    assert third_party_violations("fransys_kernel", "import elecdef") == set()


# --- symdef is reached through its surface only (SB10, decision 0229): `import symdef`,
# `from symdef import <name in symdef.__all__>` or
# `from symdef.authoring import <name in its __all__>`.
SYMDEF_DOORS: dict[str, frozenset[str]] = {
    "symdef": frozenset(symdef.__all__),
    "symdef.authoring": frozenset(symdef.authoring.__all__),
}


def _symdef_message(node: ast.stmt, name: str) -> str | None:
    """The message for one imported name, or None when it comes through a door."""
    if isinstance(node, ast.Import):
        return None if name == "symdef" else f"`import {name}`: use `import symdef`"
    assert isinstance(node, ast.ImportFrom)
    door = SYMDEF_DOORS.get(node.module or "")
    if door is None:
        return f"`from {node.module} import {name}`: use `from symdef import {name}`"
    if name not in door:
        return f"`{name}` is not in `{node.module}.__all__`: ask for a symdef release"
    return None


def symdef_path_violations(source: str) -> list[tuple[int, str]]:
    """(line, message) for each symdef import that is off the doors or names a non-public name."""
    found: list[tuple[int, str]] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names if a.name.split(".")[0] == "symdef"]
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "symdef":
            names = [a.name for a in node.names]
        else:
            continue
        messages = (_symdef_message(node, name) for name in names)
        found.extend((node.lineno, m) for m in messages if m)
    return found


# designer R5953 2026-12-18 (es-0095): `extend` wraps these symdef internals, held still by the exact
# pin, until a symdef release makes a public extend; each import is admitted by name, in that file only.
_EXTEND = "packages/electrical-symbols/src/electrical_symbols/extend.py"
SYMDEF_INTERNALS_ADMITTED = {
    _EXTEND: tuple(
        f"`from symdef.{module} import {name}`"
        for module, name in (
            ("lint.textbody", "text_outside_body"),
            ("load", "dash_findings"),
            ("load", "parse_toml"),
            ("resolve", "resolve_library"),
            ("serialize", "symbol_to_data"),
            ("vocabulary", "vocabulary_findings"),
        )
    ),
}


def _unadmitted(path: Path) -> list[str]:
    admitted = SYMDEF_INTERNALS_ADMITTED.get(path.relative_to(ROOT).as_posix(), ())
    found = symdef_path_violations(path.read_text(encoding="utf-8"))
    return [f"{path.relative_to(ROOT)}:{line}: {message}" for line, message in found if not message.startswith(admitted)]


def test_symdef_is_reached_through_its_surface_only():
    """SB10: every symdef import in `packages/*/src` goes through `symdef` or `symdef.authoring`."""
    sources = sorted(PACKAGES_ROOT.glob("*/src/**/*.py"))
    assert len(sources) > 100
    assert [hit for path in sources for hit in _unadmitted(path)] == []


def test_each_admitted_symdef_internal_is_used():
    """Can-fail: an admission whose import is gone fails, so the list only shrinks."""
    used = {message.split(":")[0] for _, message in symdef_path_violations((ROOT / _EXTEND).read_text(encoding="utf-8"))}
    assert used == set(SYMDEF_INTERNALS_ADMITTED[_EXTEND])


def test_the_symdef_surface_check_can_fail():
    assert symdef_path_violations("import symdef\nfrom symdef import Symbol, nodes_of\n") == []
    assert symdef_path_violations("from symdef.authoring import check\n") == []
    assert symdef_path_violations("from symdef.model import Symbol\n") == [(1, "`from symdef.model import Symbol`: use `from symdef import Symbol`")]
    assert len(symdef_path_violations("from symdef.geometry import Line\n")) == 1
    assert len(symdef_path_violations("import symdef.model\n")) == 1
    assert len(symdef_path_violations("from symdef import _private\n")) == 1
    assert len(symdef_path_violations("from symdef.authoring import _x\n")) == 1


# --- The import surface (decision 0046): outside a package, source
# crosses into another workspace package only through that package's own top-level `__all__`
# or, for the model, one of its named modules. `lean_surface` is the one home
# of "the surface"; this test keeps no module list of its own. `symdef` is outside:
# it is third-party, never a workspace package, so it never reaches `FIRST_PARTY` at all.

SURFACE_MODULES = frozenset[str](lean_surface.surface_modules())
SURFACE_NAMES = cast("dict[str, tuple[str, ...]]", lean_surface.surface_names())


def _surface_import_targets(node: ast.Import | ast.ImportFrom, package: str) -> list[tuple[str, str]]:
    """`(bound_name, full_dotted_target)` for every name `node` pulls from another first-party
    workspace package (never `package`'s own, never third-party or stdlib).
    """
    found: list[tuple[str, str]] = []
    if isinstance(node, ast.Import):
        for alias in node.names:
            top = alias.name.split(".")[0]
            if top in FIRST_PARTY and top != package:
                found.append((alias.asname or top, alias.name if alias.asname else top))
        return found
    if node.level or node.module is None:
        return found  # a relative import is always this same package
    top = node.module.split(".")[0]
    if top not in FIRST_PARTY or top == package:
        return found
    return [(alias.asname or alias.name, f"{node.module}.{alias.name}") for alias in node.names]


def surface_violations(package: str, source: str) -> set[str]:
    """Every crossing import or attribute read in `source` that the surface rules forbid.

    A name whose full dotted path is itself a surface module (`lean_surface.surface_modules()`)
    binds that module: the import itself passes, and every attribute the file later reads
    """
    tree = ast.parse(source)
    module_aliases: dict[str, str] = {}
    found: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Import | ast.ImportFrom):
            continue
        for bound, target in _surface_import_targets(node, package):
            if target in SURFACE_MODULES:
                module_aliases[bound] = target
                continue
            module_path, _, name = target.rpartition(".")
            if module_path not in SURFACE_MODULES or name.startswith("_") or name not in SURFACE_NAMES.get(module_path, ()):
                found.add(target)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in module_aliases:
            target = module_aliases[node.value.id]
            if node.attr.startswith("_") or node.attr not in SURFACE_NAMES.get(target, ()):
                found.add(f"{target}.{node.attr}")
    return found


@pytest.mark.parametrize("package_dir", _source_packages(), ids=lambda p: p.name)
def test_package_crosses_into_another_package_only_through_its_surface(package_dir: Path):
    found = {
        f"{path.relative_to(PACKAGES_ROOT)}: {name}"
        for path in package_dir.rglob("*.py")
        for name in surface_violations(package_dir.name, path.read_text(encoding="utf-8"))
    }
    assert found == set()


def test_the_surface_check_can_fail():
    # A deep path, even of a name in its entry point's own `__all__`, fails; the
    # same name from the surface module itself passes.
    assert surface_violations("fransys_render", "from fransys_model.vocab.tables import functions") == {"fransys_model.vocab.tables.functions"}
    assert surface_violations("fransys_render", "from fransys_model.vocab import functions") == set()
    # A name not in the module's `__all__` fails, and so does a `_` name.
    assert surface_violations("fransys_render", "from fransys_model.vocab import not_a_real_name") == {"fransys_model.vocab.not_a_real_name"}
    assert surface_violations("fransys_render", "from fransys_model.vocab import _hidden") == {"fransys_model.vocab._hidden"}
    # A name in `derive.drawing_text`'s own `__all__` passes.
    assert surface_violations("fransys_render", "from fransys_model.derive.drawing_text import outline_title") == set()
    # A facade import from layout's internals fails; the same name from
    # layout's own top level passes.
    assert surface_violations("fransys", "from fransys_layout.engines import lay_out_cables") == {"fransys_layout.engines.lay_out_cables"}
    assert surface_violations("fransys", "from fransys_layout import lay_out_cables") == set()
    # Module binding: `baseline.listing` passes; `baseline._common_location`
    # and a submodule bound directly (`designation`, not one of the named modules) both fail.
    assert (
        surface_violations(
            "fransys",
            "from fransys_model.derive import baseline\nbaseline.listing(model, unit)\n",
        )
        == set()
    )
    assert surface_violations(
        "fransys",
        "from fransys_model.derive import baseline\nbaseline._common_location(model, unit)\n",
    ) == {"fransys_model.derive.baseline._common_location"}
    assert surface_violations("fransys", "from fransys_model.derive import designation") == {"fransys_model.derive.designation"}
    # `derive.cable_drawing` (model-0159): a name in its `__all__` passes, a private name and a
    # private attribute off the bound module both fail.
    assert surface_violations("fransys_render", "from fransys_model.derive.cable_drawing import cable_heading") == set()
    assert surface_violations("fransys_render", "from fransys_model.derive.cable_drawing import _not_in_all") == {
        "fransys_model.derive.cable_drawing._not_in_all"
    }
    assert surface_violations(
        "fransys",
        "from fransys_model.derive import cable_drawing\ncable_drawing._hidden()\n",
    ) == {"fransys_model.derive.cable_drawing._hidden"}
    # Layout's own deep model imports are exempt, until its follow-up.
    assert surface_violations("fransys_layout", "from fransys_model.derive.order import bom_sort_key") == set()


def test_a_leading_underscore_fails_even_when_the_surface_itself_lists_it(monkeypatch):
    """The `_`-prefix rule fires on its own, not only as a side effect of a name being absent
    from `__all__` -- every other `_` case above is also absent, so this proves the clause
    matters by making the checker's own copy of a real `__all__` list a `_` name, which no
    module's real `__all__` ever does.
    """
    monkeypatch.setitem(
        SURFACE_NAMES,
        "fransys_model.vocab",
        (*SURFACE_NAMES["fransys_model.vocab"], "_hidden"),
    )
    assert surface_violations("fransys_render", "from fransys_model.vocab import _hidden") == {"fransys_model.vocab._hidden"}


def test_a_leading_underscore_attribute_fails_even_when_listed(monkeypatch):
    """The same proof as above, for the attribute-off-a-bound-module check."""
    monkeypatch.setitem(
        SURFACE_NAMES,
        "fransys_model.derive.baseline",
        (*SURFACE_NAMES["fransys_model.derive.baseline"], "_common_location"),
    )
    assert surface_violations(
        "fransys",
        "from fransys_model.derive import baseline\nbaseline._common_location(model, unit)\n",
    ) == {"fransys_model.derive.baseline._common_location"}


def test_a_deep_import_under_type_checking_still_fails():
    # The order's own wording ("including TYPE_CHECKING blocks"): `ast.walk` already reaches
    # this body (the same way `top_level_imports`/`violations` do), so no `_runtime_imports`-style
    # skip is needed -- this guards against someone later switching to that style by mistake.
    source = "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from fransys_model.vocab.tables import items\n"
    assert surface_violations("fransys_render", source) == {"fransys_model.vocab.tables.items"}


def test_a_plain_import_of_a_deep_path_fails():
    assert surface_violations("fransys_render", "import fransys_model.vocab.tables as t") == {"fransys_model.vocab.tables"}


def test_a_plain_top_level_import_still_checks_its_attribute_reads():
    source = "import fransys_pdf\nfransys_pdf._geometry.document_metadata\n"
    assert surface_violations("fransys", source) == {"fransys_pdf._geometry"}


# --- Output purity (design section 3, invariant 4): every package in PURITY_SCOPE is checked for
# a stdlib-name and call-name deny-list. Matching is deliberately crude, by name only, never by
# type or scope: a false positive is fixed by renaming a method, a false negative is the thing
# this guards against (ruling; see decision 0012).

# Every first-party package except `fransys` (the facade may do all of it) and
# `fransys_parts` (reads part files by contract).
PURITY_SCOPE: frozenset[str] = frozenset(ALLOWED) - {"fransys", "fransys_parts"}

# Forbidden by top-level import name. NOT forbidden, and each for a stated reason: `datetime`
# (parsing an authored date is pure), `pathlib` (a path is a value; `font_dir()` returns one),
# `uuid`, `io` (reports writes CSV to a StringIO). `sys` is also not here: most of `sys` is a
# value or introspection (`_getframe`, `maxsize`, `stdlib_module_names`) and is pure -- `fransys
# _author`'s `caller_origin()` reads `sys._getframe(1)` to satisfy the Input contract's Origin
# (design section 3), not to touch the process environment. What the list was reaching for through
# `sys` is named directly below instead.
FORBIDDEN_IMPORTS: frozenset[str] = frozenset(
    {
        "time",
        "random",
        "secrets",
        "tempfile",
        "shutil",
        "subprocess",
        "os",
        "glob",
        "socket",
        "threading",
        "multiprocessing",
        "asyncio",
    }
)

# Forbidden by attribute-call name, whatever the receiver (crude by design). `uuid.uuid5` is
# deliberately absent: it is deterministic (same namespace and name give the same id), which is
# why `uuid1` and `uuid4` are denied and `uuid5` is not -- and it is a real current use (netlist
# tstamps, model ids).
FORBIDDEN_CALLS: frozenset[str] = frozenset(
    {
        "now",
        "today",
        "utcnow",
        "read_text",
        "read_bytes",
        "write_text",
        "write_bytes",
        "mkdir",
        "unlink",
        "open",
        "touch",
        "print",
        "rename",
        "exists",
        "is_file",
        "iterdir",
        "glob",
        "uuid1",
        "uuid4",
        "getenv",
    }
)

# Forbidden `sys.<attr>` access, qualified to the Name `sys` (unlike the rest of this file's
# crude by-name matching): the process environment, not stack introspection.
FORBIDDEN_SYS_ATTRS: frozenset[str] = frozenset({"argv", "stdin", "stdout", "stderr", "exit", "path", "modules"})

# Recorded exceptions, module by module, never package-wide, and ONLY while the gate would
# otherwise fail on the module: the can-fail tests prove the gate fires, this table lists what it
# fires on. This is not the workspace's full list of file I/O -- invariant 4 is. The
# `electrical_symbols` bundle read at import (invariant 4) is real, recorded there, and
# invisible to this ast scan of our own source: the read happens inside
# `symdef.load_bundle`, not a name on either deny-list. It needs no entry here, and
# adding one anyway would let a reader mistake this table for the exhaustive list.
# The other such exception, the wireviz `dot` spawn, was removed: no third-party package
# spawns a subprocess for this workspace any more.
PURITY_EXEMPT: frozenset[tuple[str, str]] = frozenset(
    {
        ("fransys_kicad", "__main__.py"),  # invariant 4: developer command (kicad-sym skeleton)
    }
)


def purity_violations(source: str) -> set[str]:
    """Deny-listed imports, calls, `os.environ` and `sys.<attr>` access (design section 3)."""
    found = top_level_imports(source) & FORBIDDEN_IMPORTS
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in {"open", "print"}:
                found.add(func.id)
            elif isinstance(func, ast.Attribute) and func.attr in FORBIDDEN_CALLS:
                found.add(func.attr)
        elif isinstance(node, ast.Attribute) and node.attr == "environ":
            found.add("environ")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "sys" and node.attr in FORBIDDEN_SYS_ATTRS:
            found.add(f"sys.{node.attr}")
    return found


def _purity_scope_packages() -> list[Path]:
    return [p for p in _source_packages() if p.name in PURITY_SCOPE]


@pytest.mark.parametrize("package_dir", _purity_scope_packages(), ids=lambda p: p.name)
def test_package_output_is_pure(package_dir: Path):
    found = {
        f"{path.relative_to(PACKAGES_ROOT)}: {name}"
        for path in package_dir.rglob("*.py")
        if (package_dir.name, path.relative_to(package_dir).as_posix()) not in PURITY_EXEMPT
        for name in purity_violations(path.read_text(encoding="utf-8"))
    }
    assert found == set()


def test_the_purity_check_can_fail():
    # `import random` in a fransys_reports source is a violation.
    assert purity_violations("import random") == {"random"}
    # `Path("x").read_text()` in a fransys_pdf source is a violation.
    assert purity_violations('from pathlib import Path\nPath("x").read_text()') == {"read_text"}
    # `sys.argv` in a fransys_reports source is a violation (the process environment).
    assert purity_violations("import sys\nsys.argv") == {"sys.argv"}
    # `Path.open`, `io.open`, `builtins.open`, `Path.touch` and `print` are violations too.
    assert purity_violations('from pathlib import Path\nPath("x").open()') == {"open"}
    assert purity_violations('import io\nio.open("x")') == {"open"}
    assert purity_violations('import builtins\nbuiltins.open("x")') == {"open"}
    assert purity_violations('from pathlib import Path\nPath("x").touch()') == {"touch"}
    assert purity_violations('print("x")') == {"print"}


def test_the_purity_check_does_not_fire_on_deterministic_or_allowed_code():
    # `uuid.uuid5(...)` in fransys_kicad is deterministic (netlist tstamps, model ids): not a
    # violation, unlike `uuid1`/`uuid4`.
    assert purity_violations("import uuid\nuuid.uuid5(namespace, name)") == set()
    # `from pathlib import Path` in fransys_pdf is not a violation.
    assert purity_violations("from pathlib import Path") == set()
    # `sys._getframe(1)` in fransys_author is stack introspection, not the process environment:
    # not a violation (this is what lets `caller_origin()`'s Input contract pass with no
    # exception).
    assert purity_violations("import sys\nsys._getframe(1)") == set()


# --- Import cycles: the module graph of the whole workspace has no strongly connected component
# of more than one module. Nodes are the modules under every `packages/*/src` (`__init__.py` is
# the module named by its package); an edge is an import of another workspace module.


def _module_names(src_root: Path) -> dict[str, Path]:
    """Dotted module name -> file, for every `*.py` under `src_root`; `pkg/__init__.py` is `pkg`."""
    names: dict[str, Path] = {}
    for path in sorted(src_root.rglob("*.py")):
        parts = list(path.relative_to(src_root).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        if parts:
            names[".".join(parts)] = path
    return names


def _is_type_checking(test: ast.expr) -> bool:
    if isinstance(test, ast.Name):
        return test.id == "TYPE_CHECKING"
    return isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"


def _runtime_imports(node: ast.AST) -> list[ast.Import | ast.ImportFrom]:
    """Every import under `node`, at any depth (a function-level import counts), that can run.

    The body of `if TYPE_CHECKING:` (or `if typing.TYPE_CHECKING:`) never runs, so its imports are
    left out; the `else:` branch of such an `if` runs, so its imports stay.
    """
    found: list[ast.Import | ast.ImportFrom] = []
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.Import | ast.ImportFrom):
            found.append(child)
        elif isinstance(child, ast.If) and _is_type_checking(child.test):
            for branch_node in child.orelse:
                found.extend(_runtime_imports(ast.Module(body=[branch_node], type_ignores=[])))
        else:
            found.extend(_runtime_imports(child))
    return found


def _import_targets(node: ast.Import | ast.ImportFrom, package: str, modules: dict[str, Path]) -> set[str]:
    """Workspace modules that one import statement in a module of `package` depends on.

    `import a.b.c` depends on `a.b.c` only (the parents' implicit import is not an edge).
    `from x import y` depends on `x.y` when that is a workspace module, else on `x`.
    """
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names if alias.name in modules}
    base: list[str] = []
    if node.level:
        parts = package.split(".")
        base = parts[: len(parts) - (node.level - 1)]
    if node.module:
        base += node.module.split(".")
    source = ".".join(base)
    targets = {f"{source}.{alias.name}" for alias in node.names} & modules.keys()
    if not targets and source in modules:
        targets.add(source)
    return targets


def _strongly_connected(graph: dict[str, set[str]]) -> list[list[str]]:
    """Tarjan's algorithm: the components of `graph` with more than one node, each sorted."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    components: list[list[str]] = []

    def visit(name: str) -> None:
        index[name] = low[name] = len(index)
        stack.append(name)
        on_stack.add(name)
        for target in sorted(graph[name]):
            if target not in index:
                visit(target)
                low[name] = min(low[name], low[target])
            elif target in on_stack:
                low[name] = min(low[name], index[target])
        if low[name] == index[name]:
            component = stack[stack.index(name) :]
            del stack[stack.index(name) :]
            on_stack.difference_update(component)
            if len(component) > 1:
                components.append(sorted(component))

    for name in sorted(graph):
        if name not in index:
            visit(name)
    return sorted(components)


def import_cycles(*src_roots: Path) -> list[list[str]]:
    """Import cycles among the modules under `src_roots`, each a sorted list of module names."""
    modules: dict[str, Path] = {}
    for src_root in src_roots:
        modules.update(_module_names(src_root))
    graph: dict[str, set[str]] = {}
    for name, path in modules.items():
        package = name if path.name == "__init__.py" else name.rpartition(".")[0]
        tree = ast.parse(path.read_text(encoding="utf-8"))
        targets: set[str] = set()
        for node in _runtime_imports(tree):
            targets |= _import_targets(node, package, modules)
        graph[name] = targets - {name}
    return _strongly_connected(graph)


def test_the_workspace_has_no_import_cycle():
    cycles = import_cycles(*sorted(PACKAGES_ROOT.glob("*/src")))
    assert cycles == [], "import cycles:\n" + "\n".join(f"  {', '.join(c)}" for c in cycles)


def _write_tree(root: Path, files: dict[str, str]) -> Path:
    for relative, source in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    return root


def test_the_cycle_check_catches_two_modules_importing_each_other(tmp_path: Path):
    _write_tree(tmp_path, {"a.py": "import b\n", "b.py": "from a import x\n"})
    assert import_cycles(tmp_path) == [["a", "b"]]


def test_the_cycle_check_catches_a_cycle_closed_by_a_function_level_import(tmp_path: Path):
    _write_tree(tmp_path, {"a.py": "import b\n", "b.py": "def f():\n    import a\n"})
    assert import_cycles(tmp_path) == [["a", "b"]]


def test_the_cycle_check_ignores_an_import_under_type_checking(tmp_path: Path):
    _write_tree(
        tmp_path,
        {
            "a.py": "import b\n",
            "b.py": "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import a\n",
            "c.py": "import d\n",
            "d.py": "import typing\nif typing.TYPE_CHECKING:\n    import c\n",
        },
    )
    assert import_cycles(tmp_path) == []
    # The `else:` branch of such an `if` runs, so a cycle closed there is real.
    _write_tree(
        tmp_path,
        {"b.py": "if TYPE_CHECKING:\n    pass\nelse:\n    import a\n"},
    )
    assert import_cycles(tmp_path) == [["a", "b"]]


def test_the_cycle_check_leaves_an_acyclic_pair_alone(tmp_path: Path):
    _write_tree(tmp_path, {"a.py": "import b\nimport os\nimport missing\n", "b.py": "x = 1\n"})
    assert import_cycles(tmp_path) == []


def test_the_cycle_check_catches_a_cycle_through_a_package_init(tmp_path: Path):
    _write_tree(
        tmp_path,
        {
            "pkg/__init__.py": "from . import m\n",
            "pkg/m.py": "from pkg import x\n",
            "pkg/sub/__init__.py": "",
            "pkg/sub/n.py": "from .. import m\n",
        },
    )
    assert import_cycles(tmp_path) == [["pkg", "pkg.m"]]
    # A relative import resolves against the importing module's package (`..` from `pkg.sub`).
    _write_tree(tmp_path, {"pkg/m.py": "from .sub import n\n"})
    assert import_cycles(tmp_path) == [["pkg.m", "pkg.sub.n"]]


# Gate 2 (root-0212): render calls no derive function except the title-block-text names, and may
# read derive's row types and constants. The scanners and the counts (`one-home.toml`
# `[render_derive_imports]`, `[render_svg_literals]`) belong to `test_one_home.py`; the counts
# only fall, and reach zero at the last family switch.
RENDER_SRC = PACKAGES_ROOT / "fransys-render" / "src"


def test_render_imports_only_layout_vocab_kernel_and_derive_of_the_model():
    found = {
        f"{path.relative_to(PACKAGES_ROOT)}: {name}"
        for path in RENDER_SRC.rglob("*.py")
        for name in render_model_imports(path.read_text(encoding="utf-8"))
    }
    assert found == set(), "render imports fransys_model.layout, .vocab, .kernel or .derive only"


def test_render_calls_no_derive_function_beyond_its_allowlist():
    assert gate("render_derive_imports", done=True) == []


def test_render_holds_no_svg_element_literal_beyond_its_allowlist():
    assert gate("render_svg_literals", done=True) == []


def test_the_render_derive_gate_can_fail():
    module = "fransys_render.x"
    source = (
        "from fransys_model.derive import title_block_forms, grid_to_mm, SheetBackground\n"
        "from fransys_model.derive.print_sizes import CAPITAL_RATIO, font_size_mm\n"
        "if TYPE_CHECKING:\n    from fransys_model.derive import notice_unfit\n"
    )
    sites = scan(render_derive_imports, source, module)
    assert {k.split("::")[1]: v for k, v in sites.items()} == {
        "grid_to_mm": [1],
        "font_size_mm": [2],
    }
    assert f"{module}:1" in " ".join(compare(sites, {}))
    assert compare(sites, {f"{module}::grid_to_mm": 2, f"{module}::font_size_mm": 1}) == [
        f"{module}::grid_to_mm read 1 times, allowed 2: lower the allowlist"
    ]
    assert scan(render_derive_imports, source, "fransys_pdf.x") == {}
    assert render_model_imports("from fransys_model.layout import Placement\n") == set()
    assert render_model_imports("from fransys_model.records import Item\n") == {"fransys_model.records"}
    assert render_model_imports("import fransys_model.vocab\n") == set()
    assert render_model_imports("import fransys_model\n") == {"fransys_model"}


def test_the_render_svg_literal_gate_can_fail():
    module = "fransys_render.x"
    source = (
        "a = '<rect x=\"1\"/>'\nb = f'  <text x=\"{x}\">'\nc = '<svg viewBox=\"0\">'\n"
        "d = '<g id=\"a\">'\ne = 'no <rect' \nf = '<polyline points=\"\"/>'\n"
    )
    sites = scan(render_svg_literals, source, module)
    assert {k.split("::")[1]: v for k, v in sites.items()} == {
        "<rect": [1],
        "<text": [2],
        "<polyline": [6],
    }
    assert f"{module}:1" in " ".join(compare(sites, {}))
    assert compare(sites, {f"{module}::<rect": 2}) != []
    assert scan(render_svg_literals, source, "fransys_pdf.x") == {}
    for package in ("fransys_overview", "fransys_reports"):
        assert scan(render_svg_literals, source, f"{package}.x") != {}


# Gate 3 (root-0212): an output defines no row type. A dataclass, NamedTuple or TypedDict in pdf,
# reports, kicad, wago, overview or render is a violation unless (module path, class) is here.
# The set only shrinks: an entry whose class is gone fails "lower the allowlist".
ROW_OUTPUT_PACKAGES = ("pdf", "reports", "kicad", "wago", "overview", "render")
ROW_EXEMPT: frozenset[tuple[str, str]] = frozenset(
    {
        # The Markdown element tree of the notes page: a parse result, not a model row.
        ("fransys-pdf/src/fransys_pdf/_markdown.py", "Run"),
        ("fransys-pdf/src/fransys_pdf/_markdown.py", "Heading"),
        ("fransys-pdf/src/fransys_pdf/_markdown.py", "Paragraph"),
        ("fransys-pdf/src/fransys_pdf/_markdown.py", "BulletList"),
        ("fransys-pdf/src/fransys_pdf/_markdown.py", "NumberedList"),
        ("fransys-pdf/src/fransys_pdf/_markdown.py", "Table"),
        ("fransys-pdf/src/fransys_pdf/_markdown.py", "Unsupported"),
        # A helper value of the bridge drawing of the page frame, not a model row.
        ("fransys-pdf/src/fransys_pdf/_bridge.py", "_BridgeMark"),
        # The signal-format option of the WAGO export: a setting, not a model row.
        ("fransys-wago/src/fransys_wago/signals.py", "SignalFormat"),
        # A pen: a stroke value, not a row about a model thing.
        ("fransys-render/src/fransys_render/_cable_pen.py", "Pen"),
    }
)
ROW_BASES = frozenset({"NamedTuple", "TypedDict"})


def row_types(source: str) -> set[str]:
    """Names of the classes in `source` that are a dataclass, a NamedTuple or a TypedDict."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.ClassDef):
            continue
        decorated = any("dataclass" in ast.unparse(d) for d in node.decorator_list)
        based = any(ast.unparse(b).split(".")[-1] in ROW_BASES for b in node.bases)
        if decorated or based:
            found.add(node.name)
    return found


def _output_row_types() -> set[tuple[str, str]]:
    return {
        (path.relative_to(PACKAGES_ROOT).as_posix(), name)
        for package in ROW_OUTPUT_PACKAGES
        for path in sorted((PACKAGES_ROOT / f"fransys-{package}" / "src").rglob("*.py"))
        for name in row_types(path.read_text(encoding="utf-8"))
    }


def test_an_output_defines_no_row_type():
    found = _output_row_types()
    assert found - ROW_EXEMPT == set(), "a row shape goes in fransys_model.derive.rows (model-0199)"
    assert ROW_EXEMPT - found == set(), "lower the allowlist: drop the class from ROW_EXEMPT"


def test_the_row_type_gate_can_fail():
    source = (
        "@dataclass(frozen=True)\nclass A: ...\nclass B(NamedTuple): ...\n"
        "class C(typing.TypedDict): ...\nclass D: ...\n@functools.cache\nclass E: ...\n"
    )
    assert row_types(source) == {"A", "B", "C"}
    assert row_types("class P(Protocol): ...\n") == set()


SALT_NAMES = frozenset({"id_namespace", "_NAMESPACE"})  # the id namespace's two doors; a test salts through `_factory.salted` or `built(salt=)` (R8)
SALT_HOMES = (ROOT / "tests" / "_factory.py", ROOT / "packages" / "fransys-kernel" / "tests")


def salt_door_uses(source: str) -> list[tuple[int, str]]:
    """Every import, name or attribute in SOURCE that is one of the id namespace's doors."""
    found = []
    for node in ast.walk(ast.parse(source)):
        name = node.name if isinstance(node, ast.alias) else node.attr if isinstance(node, ast.Attribute) else getattr(node, "id", None)
        if name in SALT_NAMES:
            found.append((getattr(node, "lineno", 0), name))
    return sorted(found)


def _test_files() -> list[Path]:
    roots = [ROOT / "tests", ROOT / "internal" / "tests", *PACKAGES_ROOT.glob("*/tests")]
    return sorted({ROOT / "conftest.py", *(p for r in roots for p in r.rglob("*.py"))})


@pytest.mark.private_input  # reads internal/ (R462)
@pytest.mark.internal_source  # reads internal/ source (R4160)
def test_a_test_salts_only_through_the_factory():
    factory, kernel_tests = SALT_HOMES
    found = [
        f"{path.relative_to(ROOT)}:{line} {name}"
        for path in _test_files()
        if path != factory and kernel_tests not in path.parents
        for line, name in salt_door_uses(path.read_text(encoding="utf-8"))
    ]
    assert found == [], "salt through `_factory.salted(salt)` or `built(salt=)`, not the id namespace itself (R8, TSR-ID-NS)"


@pytest.mark.parametrize(
    ("source", "name"),
    [
        ('with id_namespace("a"):\n    pass\n', "id_namespace"),
        ("from fransys_model.kernel import id_namespace\n", "id_namespace"),
        ('import fransys_model.kernel as k\nwith k.id_namespace("a"):\n    pass\n', "id_namespace"),
        ('from fransys_kernel.ids import _NAMESPACE\n_NAMESPACE.set("a")\n', "_NAMESPACE"),
        ('_NAMESPACE.set("a")\n', "_NAMESPACE"),
    ],
)
def test_the_salt_door_gate_can_fail(source: str, name: str):
    assert name in {n for _, n in salt_door_uses(source)}
    assert salt_door_uses('with salted("a"):\n    pass\nbuilt(salt="a")\n') == []


def _rank_reads(source: str) -> list[int]:
    """The lines reading `.rank` past `order.sym_ranks`; `env`, `found`, `facts` and `plan` hold other ranks."""
    nodes = list(ast.walk(ast.parse(source)))
    home = {n for f in nodes if isinstance(f, ast.FunctionDef) and f.name == "sym_ranks" for n in ast.walk(f)}
    reads = [n for n in nodes if isinstance(n, ast.Attribute) and n.attr == "rank" and n not in home]
    return [n.lineno for n in reads if ast.unparse(n.value) not in {"env", "found", "facts", "plan"}]


def test_a_symbol_rank_is_read_only_through_sym_ranks():
    assert _rank_reads("def f(env, s):\n    return env.rank, env.syms[s].rank\n") == [2]
    layout = [(m, p) for m, p in src_modules() if m.startswith("fransys_layout.")]
    assert [(m, line) for m, p in layout for line in _rank_reads(p.read_text(encoding="utf-8"))] == []
