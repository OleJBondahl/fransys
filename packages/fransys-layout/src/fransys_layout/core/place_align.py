"""Stage 5, y: the alignments of a page as plain values, in the order they are kept.

An Align is a list of lines; each line is (graph node, shift) pairs that share one y, the
line being y(node) + shift. The builders return them in keep-order: row group, band.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from fransys_model.kernel import natural_key

from .errors import CoreError
from .order import sym_ranks
from .outputs import StripRun
from .pack import cell_node

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .constraints import Graph
    from .outputs import Placed
    from .place_env import PageEnv

Line = tuple[tuple[str, int], ...]


_ROW_GROUP = (
    "row group {}: its members cannot share one y with the stacks; dropped, shorten the stack or move the members to the same end of their columns"
)
_BAND = (
    "band {}: its cells cannot share one y with the stacks or trunks; dropped, "
    "shorten the stack above the lower cell or take the band off one of them"
)


@dataclass(frozen=True, slots=True)
class Align:
    """One item to keep or drop: `kind` and `subject` name it, `lines` are the levels it asks.

    `note` is the finding's words when it is dropped, so a drop reads no kind.
    """

    kind: str
    subject: str
    lines: tuple[Line, ...]
    note: str = ""


def _ends(env: PageEnv) -> dict[tuple[str, int, str], list[tuple[str, str]]]:
    """Per (row group, page row, head|foot): the (graph node, symbol id) of its cells at that end of their columns."""
    found: dict[tuple[str, int, str], list[tuple[str, str]]] = {}
    for pc in env.pcs.values():
        for li, cells in enumerate(pc.lanes):
            for end, i in (("head", 0), ("foot", len(cells) - 1)):
                if group := env.syms[cells[i].sym].row_group:
                    found.setdefault((group, pc.row, end), []).append((cell_node(pc.id, li, i), cells[i].sym))
    return found


def row_group_aligns(env: PageEnv, graph: Graph | None = None) -> tuple[Align, ...]:
    """Each row group, per page row, with its cells at one end of their columns level, head and foot apart.

    A column of one cell stands at the head only: at the foot too it would level a taller column's head with its foot.
    """
    found = _ends(env)
    if graph:  # two members rigid to each other at different offsets can never be level: the later one is left out
        for key, members in found.items():
            at: dict[str, int] = {}
            found[key] = [m for m in members if at.setdefault(*graph.uf.find(m[0])) == graph.uf.find(m[0])[1]]
    ranks, first = sym_ranks(env.problem), dict[str, int]()
    for s in env.syms.values():
        if s.row_group:
            first[s.row_group] = min(ranks[s.id], first.get(s.row_group, ranks[s.id]))
    out = []
    for g, row in sorted({(g, r) for g, r, _ in found}, key=lambda k: (first[k[0]], k[1])):
        head = found.get((g, row, "head"), [])
        foot = [m for m in found.get((g, row, "foot"), []) if m not in head]
        lines = tuple(tuple((n, 0) for n, _ in line) for line in (head, foot) if len(line) > 1)
        if lines:
            subject = f"{g}, row {row}"
            out.append(Align("row_group", subject, lines, _ROW_GROUP.format(subject)))
    return tuple(out)


def _parts(env: PageEnv, dropped: AbstractSet[str | None]) -> list[tuple[str, list[str]]]:
    """(row group, symbol ids) of each run: a row group's cells level at one end, each alone when its Align was dropped, a mid-column one alone."""
    seen: set[str] = set()
    parts: list[tuple[str, list[str]]] = []
    for (g, row, _), members in _ends(env).items():
        ids = [s for _, s in members if s not in seen]
        seen.update(ids)
        each = [[i] for i in ids] if f"{g}, row {row}" in dropped else [ids]
        parts.extend((g, part) for part in each if part)
    parts.extend(
        (g, [c.sym]) for pc in env.pcs.values() for cells in pc.lanes for c in cells if (g := env.syms[c.sym].row_group) and c.sym not in seen
    )
    return parts


def _beside(ids: Sequence[str], placed: Mapping[str, Placed]) -> list[list[str]]:
    """`ids` (left to right) cut where the gap to the previous one is over one pitch, its footprint width (STRIP-TAG-ONCE)."""
    cuts: list[list[str]] = []
    for i in ids:
        prev, here = placed[cuts[-1][-1]] if cuts else None, placed[i]
        if prev and prev.body.y == here.body.y and prev.body.x < here.body.x and here.footprint.x <= prev.footprint.x + 2 * prev.footprint.w:
            cuts[-1].append(i)
        else:
            cuts.append([i])
    return cuts


def strip_runs(env: PageEnv, dropped: AbstractSet[str | None], placed: Mapping[str, Placed]) -> tuple[StripRun, ...]:
    """The runs of the strip terminals, each in one run, its members left to right and side by side; `dropped` are the Aligns lost."""
    runs = []
    for g, whole in _parts(env, dropped):
        for ids in _beside(whole, placed):
            if (key := f"{g} run at {ids[0]}") in env.syms:
                msg = f"strip {g}: the run key {key!r} is also a symbol id; ids share one space"
                raise CoreError(msg)
            runs.append(StripRun(g, tuple(ids), key))
    return tuple(runs)


def _topmost(env: PageEnv) -> dict[tuple[int, int], list[tuple[str, int]]]:
    """Per (rank, row): the topmost cell of that rank in each lane, columns in natural order."""
    found: dict[tuple[int, int], list[tuple[str, int]]] = {}
    for pc in sorted(env.pcs.values(), key=lambda c: natural_key(c.id)):
        for li, cells in enumerate(pc.lanes):
            top: dict[int, int] = {}
            for i, cell in enumerate(cells):
                rank = env.syms[cell.sym].band
                if rank is not None:
                    top.setdefault(rank, i)
            for rank, i in top.items():
                found.setdefault((rank, pc.row), []).append((cell_node(pc.id, li, i), 0))
    return found


def _band(rank: int, row: int, line: Line) -> Align:
    subject = f"rank {rank}, row {row}"
    return Align("band", subject, (line,), _BAND.format(subject))


def band_aligns(env: PageEnv) -> tuple[Align, ...]:
    """One Align per (rank, row) with two or more lanes, by rank."""
    found = _topmost(env)
    return tuple(_band(rank, row, tuple(found[rank, row])) for rank, row in sorted(found) if len(found[rank, row]) > 1)


def page_aligns(env: PageEnv, graph: Graph | None = None) -> Sequence[Align]:
    """All alignments of the page in keep-order: row groups, then band ranks."""
    return (*row_group_aligns(env, graph), *band_aligns(env))
