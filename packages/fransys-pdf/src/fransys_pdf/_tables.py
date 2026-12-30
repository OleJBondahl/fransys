"""One Typst table for every list: whole rows, two on each side of a split, a continued heading.

A zero-width guide column carries the `rowspan` cells that keep the first two and the last two
body rows together, and each run of rows with one group key (a PLC channel's pins); a table of
fewer than four rows is one unbreakable block.
"""

from typing import TYPE_CHECKING, Any

from ._typst import literal

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

_PAIR = 2  # the first and last runs hold at least this many rows
_MIN_SPLIT_ROWS = 4  # fewer body rows than twice the two-row rule: the table moves whole
_PLAIN = "table.cell(stroke: none, inset: 0pt)[]"


type Split = tuple[str, str, Sequence[Any] | None]  # the carried heading, its anchor, the row group keys
WHOLE: Split = ("", "", None)


def _span(rows: int) -> str:
    return f"table.cell(rowspan: {rows}, stroke: none, inset: 0pt)[]"


def _spans(keys: Sequence[object]) -> dict[int, int]:
    """Start row to length of each kept-together run: a key's run, the first and last two rows at least."""
    runs: list[tuple[int, int]] = []
    for index, key in enumerate(keys):
        if index and key == keys[index - 1]:
            runs[-1] = (runs[-1][0], runs[-1][1] + 1)
        else:
            runs.append((index, 1))
    while len(runs) > 1 and runs[0][1] < _PAIR:
        runs[0] = (0, runs[0][1] + runs.pop(1)[1])
    while len(runs) > 1 and runs[-1][1] < _PAIR:
        length = runs.pop()[1]
        runs[-1] = (runs[-1][0], runs[-1][1] + length)
    return dict(runs)


def _title_cell(columns: int, title: str, label: str) -> str:
    """The header's first row: empty on the table's first fragment, the continued heading after.

    The header repeats on each fragment, and `context` re-evaluates per repeat: a fragment whose
    position is the table's own (`label`) is the first.
    """
    first = (
        f"let p = here().position(); let q = locate(<{label}>).position(); "
        "let first = p.page == q.page and calc.abs(p.x - q.x) < 3mm and calc.abs(p.y - q.y) < 5mm"
    )
    text = literal(title)
    carried = f"heading(level: 2, outlined: false, bookmarked: false, text({text})); block(height: 0pt)"
    return f"table.cell(colspan: {columns + 1}, stroke: none, inset: 0pt)[#context {{ {first}; if first [] else {{ {carried} }} }}]"


def _joins(rows: list[list[str]], names: Sequence[str], groups: Sequence[object], inside: Mapping[str, str]) -> list[list[bool]]:
    """Per column, whether each row's cell merges into the one above; a parent column stands left of its child."""
    joined: list[list[bool]] = []
    for column, name in enumerate(names):
        parent = inside.get(name)
        above = [i > 0 and groups[i] == groups[i - 1] and rows[i][column] == rows[i - 1][column] for i in range(len(rows))]
        if parent in names:
            above = [a and b for a, b in zip(above, joined[names.index(parent)], strict=True)]
        joined.append(above)
    return joined


def merged_rows(rows: list[list[str]], names: Sequence[str], groups: Sequence[object], inside: Mapping[str, str]) -> list[list[str]]:
    """The list form's merged cells: equal neighbours of one column and group are one `rowspan` cell, centred.

    `inside` names a column's parent, which it merges only within.
    """
    out: list[list[str]] = [[] for _ in rows]
    for column, joined in enumerate(_joins(rows, names, groups, inside)):
        for index, row in enumerate(rows):
            if joined[index]:
                continue
            end = index + 1
            while end < len(rows) and joined[end]:
                end += 1
            cell = row[column]
            out[index].append(f"table.cell(rowspan: {end - index}, align: horizon, {cell})" if end > index + 1 else cell)
    return out


def ruled_rows(rows: list[list[str]], keys: Sequence[object], stroke: str) -> list[list[str]]:
    """The list form's per-group rule: a `stroke` line above each run of equal `keys`, under one header row."""
    return [[f"table.hline(y: {i + 1}, stroke: {stroke})", *row] if not i or keys[i] != keys[i - 1] else row for i, row in enumerate(rows)]


def _body(rows: list[list[str]], spans: dict[int, int]) -> list[str]:
    """The body cells: each row after its guide cell, which a span's first row alone carries."""
    cells: list[str] = []
    covered = 0  # rows left in the current span after its first
    for index, row in enumerate(rows):
        if covered:
            covered -= 1
        else:
            length = spans.get(index, 1)
            covered = length - 1
            cells.append(_span(length) if length > 1 else _PLAIN)
        cells.extend(row)
    return cells


def table_source(
    widths: list[str],
    header: list[str],
    rows: list[list[str]],
    *,
    rule: str,
    split: Split = WHOLE,
) -> str:
    """`#table(...)` over `rows` of cell sources; `split` is how it breaks across pages: (title, label, groups).

    `rule` is the stroke width (`rule_of`); the title is the heading a carried table repeats, the
    label names it so a repeated header knows its first fragment; a run of equal `groups` never splits.
    """
    keep_whole = len(rows) < _MIN_SPLIT_ROWS
    title, label, groups = split
    spans = {} if keep_whole else _spans(groups if groups is not None else range(len(rows)))
    head = [_title_cell(len(widths), title, label)] if title else []
    cells = [f"table.header({', '.join([*head, _PLAIN, *header])})"]
    cells.extend(_body(rows, spans))
    columns = ", ".join(["0pt", *widths])
    anchor = f" <{label}>" if title else ""
    table = f"table(columns: ({columns}), stroke: {rule}, {', '.join(cells)}){anchor}"
    opener = "#block(breakable: false)[" if keep_whole else "#["
    return f"{opener}#set table.cell(breakable: false)\n#{table}\n]"
