"""The signature walk: no public callable takes a coordinate, page or column.

Every public callable of `Design`, `Scope` and the handle types is walked; a parameter
named like a geometry concept, or annotated with a geometry type, fails the walk.
"""

import annotationlib
import ast
import inspect
from pathlib import Path

import fransys_author
from fransys_author._cable_handles import Cable
from fransys_author.design import Design, Scope
from fransys_author.handles import Fn, Group, Item, Location, Strip, Terminal, TerminalBlock
from fransys_author.wiring import Wiring

_FORBIDDEN_NAMES = frozenset({"x", "y", "page", "column", "row", "page_number", "column_number", "row_number", "points"})
_FORBIDDEN_ANNOTATION_WORDS = ("point", "coordinate")
# Not forbidden: `Project.number` (a project number like "P-1001") is a business
# field, not a layout page number; `position`/`index` are build facts (the model's
# authored-kind fields already exclude only x/y/page/number/points -- this is
# the author API's own, narrower list, since the API also carries `Project.number`).
# `__call__` (the wire maker) and `__getitem__` (port-by-marking) are genuine public API
# surfaces reached through operator syntax; every other dunder is implementation detail.
_DUNDER_ALLOWLIST = frozenset({"__call__", "__getitem__"})

_WALKED_TYPES = (Design, Scope, Cable, Fn, Group, Item, Location, Terminal, Strip, TerminalBlock, Wiring)


def _public_callables(cls: type) -> list[tuple[str, str, inspect.Signature]]:
    """Every public callable `cls` offers, including what it inherits (`Design` from `Scope`)."""
    found: list[tuple[str, str, inspect.Signature]] = []
    for name in dir(cls):
        if name not in _DUNDER_ALLOWLIST and name.startswith("_"):
            continue
        member = inspect.getattr_static(cls, name)
        if isinstance(member, property):
            member = member.fget
        if member is None or not callable(member):
            continue
        try:
            # STRING format: reads annotations as their source text, without evaluating
            # them -- most of this package's annotations are TYPE_CHECKING-only names
            # (ruff TC003/TC002), so evaluating them would raise NameError for real code.
            signature = inspect.signature(member, annotation_format=annotationlib.Format.STRING)
        except TypeError, ValueError:
            continue
        found.append((cls.__name__, name, signature))
    return found


def _violations(owner: str, name: str, signature: inspect.Signature) -> list[str]:
    problems = []
    for param_name, param in signature.parameters.items():
        if param_name in ("self", "cls"):
            continue
        if param_name.lower() in _FORBIDDEN_NAMES:
            problems.append(f"{owner}.{name}({param_name}=...): forbidden parameter name")
        annotation = str(param.annotation)
        if any(word in annotation.lower() for word in _FORBIDDEN_ANNOTATION_WORDS):
            problems.append(f"{owner}.{name}({param_name}: {annotation}): forbidden annotation")
    return problems


def test_no_public_callable_takes_a_coordinate_page_or_column():
    problems = [
        problem for cls in _WALKED_TYPES for owner, name, signature in _public_callables(cls) for problem in _violations(owner, name, signature)
    ]
    assert problems == []


def test_public_names_are_exactly_the_ones_the_spec_lists():
    assert set(fransys_author.__all__) == {
        "AuthorError",
        "Operating",
        "RowValue",
        "WiringRow",
        "caller_origin",
    }


def test_the_walk_can_fail_on_a_deliberately_bad_stub():
    class BadStub:
        def place(self, x: int, y: int) -> None: ...

        def good(self, name: str) -> None: ...

    problems = [problem for owner, name, signature in _public_callables(BadStub) for problem in _violations(owner, name, signature)]
    assert problems == [
        "BadStub.place(x=...): forbidden parameter name",
        "BadStub.place(y=...): forbidden parameter name",
    ]


def test_the_walk_can_fail_on_a_geometry_annotated_stub():
    class Point:
        pass

    class BadStub:
        def move(self, to: Point) -> None: ...

    problems = [problem for owner, name, signature in _public_callables(BadStub) for problem in _violations(owner, name, signature)]
    assert len(problems) == 1
    assert "forbidden annotation" in problems[0]


def test_the_walk_covers_every_callable_the_spec_names():
    """A sample of real, spread-out signatures -- proof the walk reaches deep call sites."""
    found = {(owner, name) for cls in _WALKED_TYPES for owner, name, _ in _public_callables(cls)}
    for owner, name in (
        ("Design", "item"),
        ("Scope", "operating"),
        ("Cable", "core"),
        ("Fn", "plc"),
        ("Fn", "scale"),
        ("Item", "fn"),
        ("Strip", "terminal"),
        ("Wiring", "__call__"),
        ("Wiring", "run"),
    ):
        assert (owner, name) in found


_PLACED = {"device", "cable", "terminal_strip", "add", "harness", "rack"}


def _str_places(source: str) -> list[int]:
    """Lines of a `location=` keyword holding a str constant or f-string on a call that takes a place handle."""
    found: list[int] = []
    for call in (n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)):
        name = call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", "")
        found += [
            k.lineno
            for k in call.keywords
            if k.arg == "location"
            and name in _PLACED
            and isinstance(k.value, ast.JoinedStr | ast.Constant)
            and (isinstance(k.value, ast.JoinedStr) or isinstance(k.value.value, str))
        ]
    return found


def test_the_str_place_check_can_fail() -> None:
    assert _str_places('d.device("K1", "P", location="C1")\nfr.design("p", location="C1")\nd.cable("W", "P", location=f"L{n}")\n') == [1, 3]


def test_no_call_passes_a_name_string_as_place() -> None:
    """`location=` takes the Location handle (PLACE-DECLARED-2); only `design(location=)` takes a name."""
    root = Path(__file__).resolve().parents[3]
    files = [f for f in root.rglob("*.py") if not {".venv", ".fransys", ".git", "node_modules"} & set(f.relative_to(root).parts)]
    found = [f"{f.relative_to(root)}:{line}" for f in files for line in _str_places(f.read_text(encoding="utf-8"))]
    assert found == []
