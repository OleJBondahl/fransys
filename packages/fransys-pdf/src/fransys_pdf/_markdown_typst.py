"""Typst emission of the `_markdown` elements: every run is a string literal, never markup."""

from ._markdown import BulletList, Element, Heading, NumberedList, Paragraph, Run, Table
from ._tables import table_source
from ._typst import literal


def _run_typst(run: Run) -> str:
    body = f"text({literal(run.text)})"
    if run.kind == "bold":
        return f"strong({body})"
    if run.kind == "italic":
        return f"emph({body})"
    return body


def _runs_typst(runs: tuple[Run, ...]) -> str:
    return " + ".join(_run_typst(run) for run in runs)


def _table_typst(table: Table, rule: str) -> str:
    widths = ["1fr"] * len(table.header)
    rows = [[_runs_typst(cell) for cell in row] for row in table.rows]
    return table_source(widths, [_runs_typst(cell) for cell in table.header], rows, rule=rule)


def _element_typst(element: Element, rule: str) -> str:
    if isinstance(element, Heading):
        return f"#heading(level: {element.level}, {_runs_typst(element.runs)})"
    if isinstance(element, Paragraph):
        return f"#par({_runs_typst(element.runs)})"
    if isinstance(element, BulletList):
        items = ", ".join(_runs_typst(item) for item in element.items)
        return f"#list({items})"
    if isinstance(element, NumberedList):
        items = ", ".join(_runs_typst(item) for item in element.items)
        return f"#enum({items})"
    if isinstance(element, Table):
        return _table_typst(element, rule)
    return f"#par({_run_typst(Run('plain', element.text))})"


def to_typst(elements: tuple[Element, ...], rule: str) -> str:
    """`elements` as Typst source statements, one `#...` line per element; `rule` is a table's stroke width."""
    return "\n".join(_element_typst(element, rule) for element in elements)
