"""Gates core_terminal_kind (stock 0) and symbol_kind_reads (R6798, R6800).

The core branches on no "terminal" or "strip" kind; only code counts, never docstrings or comments.
What a symbol is, asked through proxies, is a per-file stock that only falls (ratchets.toml).
"""

import ast
import tomllib

import pytest
from gate_scan import RATCHETS, ROOT, Stock, check_stock

CORE = ROOT / "packages" / "fransys-layout" / "src" / "fransys_layout" / "core"
EL = ROOT / "packages" / "fransys-el" / "src" / "fransys_el"
PROXIES = {"row_group", "in_row", "far_rung", "beside_upright", "child_of", "connectors", "hangs"}
DEMANDS = {"d", "old", "w", "p"}  # the names that hold a `Demand` or its like: their `.box` is a rectangle, no symbol's
EL_CALLS = {"is_generic_box", "is_rail_terminal", "terminal_items", "only_connectors", "strip_of"}
WORDS = {"terminal", "strip"}
NAMES = {"TERMINAL", "STRIP", "terminal", "strip"}
COMPARES = (ast.Eq, ast.NotEq, ast.In, ast.NotIn, ast.Is, ast.IsNot)


def _is_kind(node: ast.expr) -> bool:
    """True for a string equal to a kind word, or a name or attribute that names one."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str) and node.value.casefold() in WORDS
    if isinstance(node, ast.Name):
        return node.id in NAMES
    return isinstance(node, ast.Attribute) and node.attr in NAMES


def _tests(tree: ast.AST) -> list[ast.expr]:
    """The test expressions that branch: If, While, IfExp and comprehension ifs."""
    found: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.While, ast.IfExp)):
            found.append(node.test)
        elif isinstance(node, ast.comprehension):
            found.extend(node.ifs)
    return found


def terminal_cases(source: str) -> list[int]:
    """The line of each kind comparison in a branch test, and each kind pattern in a match."""
    tree = ast.parse(source)
    sites: dict[ast.AST, int] = {}
    for test in _tests(tree):
        for node in ast.walk(test):
            if (
                isinstance(node, ast.Compare)
                and any(isinstance(op, COMPARES) for op in node.ops)
                and any(_is_kind(side) for side in (node.left, *node.comparators))
            ):
                sites[node] = node.lineno
    for case in ast.walk(tree):
        if isinstance(case, ast.match_case):
            for pat in ast.walk(case.pattern):
                if isinstance(pat, ast.MatchValue) and _is_kind(pat.value):
                    sites[pat] = pat.lineno
    return list(sites.values())


def _name(node: ast.expr) -> str:
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else ""


def proxy_reads(tree: ast.AST) -> list[int]:
    """The line of each read of a kind proxy, and of each `PinRef` of a pin named in the code."""
    lines = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and n.attr in PROXIES]
    return lines + [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and _name(n.func) == "PinRef" and any(isinstance(a, ast.Constant) and a.value for a in n.args[1:])
    ]


def box_reads(tree: ast.AST) -> list[int]:
    """The line of each read of `holds_box`, and of each branch on whether a symbol has a box."""
    branched = [*_tests(tree), *(v for n in ast.walk(tree) if isinstance(n, ast.BoolOp) for v in n.values)]
    tested = [*branched, *(t.operand for t in branched if isinstance(t, ast.UnaryOp))]
    compares = (n for n in ast.walk(tree) if isinstance(n, ast.Compare))
    tested += [n.left for n in compares if isinstance(c := n.comparators[0], ast.Constant) and c.value is None]
    boxes = {t for t in tested if isinstance(t, ast.Attribute) and t.attr == "box" and _name(t.value) not in DEMANDS}
    holds = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and n.attr == "holds_box"]
    return [n.lineno for n in [*boxes, *holds]]


def el_reads(tree: ast.AST) -> list[int]:
    """The line of each call that asks what a thing is, and of each read of a `.terminal` role."""
    return [
        n.lineno
        for n in ast.walk(tree)
        if (isinstance(n, ast.Call) and _name(n.func) in EL_CALLS)
        or (isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and n.attr == "terminal")
    ]


@pytest.mark.private_input  # a private-gate count (R462)
@pytest.mark.parametrize(
    ("table", "folder", "pattern", "reads"),
    [
        ("kind_reads_core", CORE, "*.py", proxy_reads),
        ("box_reads_core", CORE, "*.py", box_reads),
        ("kind_reads_el", EL, "placement_*.py", el_reads),
    ],
    ids=["kind_core", "box_core", "kind_el"],
)
def test_symbol_kind_reads_only_fall(table, folder, pattern, reads):
    stocks = tomllib.loads(RATCHETS.read_text(encoding="utf-8")).get(table, {})
    found = {p.stem: len(reads(ast.parse(p.read_text(encoding="utf-8")))) for p in folder.glob(pattern)}
    for name in sorted(found.keys() | stocks.keys()):
        check_stock(f"{table} {name}", found.get(name, 0), Stock(stocks.get(name, 0), table, name))


@pytest.mark.private_input  # a private-gate count (R462)
def test_core_terminal_kind_is_zero():
    found = sum(len(terminal_cases(path.read_text(encoding="utf-8"))) for path in CORE.rglob("*.py"))
    assert found == 0


def test_synthetic_equality_on_terminal_string_counts_one():
    assert terminal_cases('def f(kind):\n    if kind == "terminal":\n        pass\n') == [2]


def test_synthetic_identity_with_terminal_attribute_counts_one():
    assert terminal_cases("if kind is ItemKind.TERMINAL:\n    pass\n") == [1]


@pytest.mark.parametrize("source", ['def f(kind):\n    """A terminal, or a strip."""\n    return kind\n', 'if kind == "box":\n    pass\n'])
def test_synthetic_docstring_or_other_kind_counts_zero(source):
    assert terminal_cases(source) == []


def test_synthetic_match_case_strip_counts_one():
    assert terminal_cases('match kind:\n    case "strip":\n        pass\n') == [2]


def test_synthetic_compare_inside_an_if_test_counts_one():
    assert terminal_cases("if any(c == STRIP for c in xs):\n    pass\n") == [1]


@pytest.mark.parametrize(
    ("reads", "source", "count"),
    [
        (proxy_reads, "if sym.in_row or sym.far_rung:\n    pass\n", 2),
        (proxy_reads, 'PinRef(s, "n")\n', 1),
        (proxy_reads, "PinRef(s, pin)\n", 0),
        (box_reads, "a = [s for s in syms if s.box is not None]\n", 1),
        (box_reads, "if not sym.box or b.holds_box:\n    pass\n", 2),
        (box_reads, "if d.box is None:\n    pass\n", 0),
        (el_reads, "if is_generic_box(key) or role.terminal:\n    pass\n", 2),
    ],
)
def test_synthetic_kind_read_is_counted(reads, source, count):
    assert len(reads(ast.parse(source))) == count
