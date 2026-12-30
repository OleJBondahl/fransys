"""The page's one obstacle index: hard boxes and wire marks on the wiring grid.

A cell is hard (a box, with the symbols that own it) or carries wires as (net, axis). The exact
runs of the same wires are kept beside the cells, so `collinear` and `columns_used` read the marks,
not the wires again. The on-grid cells are mirrored in flat lists at index x*rows+y, which the
search reads; every write goes through the methods here, which keep both in step.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import pairwise
from typing import TYPE_CHECKING, Literal

from .net_keys import net_of_key

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from .outputs import Gap
    from .values import XY, Box

Run = tuple[int, int, str]
INF = 1 << 60
Mark = tuple[int, int, int, int]  # (net id, wires along h, wires along v, ends) of one net in one cell


def cells_between(a: XY, b: XY, step: int) -> list[XY]:
    """The grid cells a straight run from a to b covers, both ends included."""
    (x0, y0), (x1, y1) = a, b
    if y0 == y1:
        return [(i, y0 // step) for i in range(min(x0, x1) // step, max(x0, x1) // step + 1)]
    return [(x0 // step, j) for j in range(min(y0, y1) // step, max(y0, y1) // step + 1)]


@dataclass(slots=True)
class Occupancy:
    """Cells that are hard or used by wires, per net and axis, the exact runs of those wires.

    Also the history cost a negotiated search adds: per cell and axis, it outlives `remove_net`.
    """

    cols: int
    rows: int
    step: int
    hard: dict[XY, frozenset[str]] = field(default_factory=dict)
    used: dict[XY, list[tuple[str, str]]] = field(default_factory=dict)
    runs: dict[tuple[bool, int], list[Run]] = field(default_factory=lambda: defaultdict(list))
    ends: dict[XY, list[str]] = field(default_factory=dict)
    admitted: dict[XY, set[tuple[str, str]]] = field(default_factory=dict)
    history: dict[tuple[XY, str], int] = field(default_factory=dict)
    labelled: set[XY] = field(default_factory=set)  # the cells a standing label covers, a subset of `hard`
    log: list[tuple[str, Sequence[XY]]] = field(default_factory=list)  # every wire marked, so a lift undoes its own
    laid: tuple[tuple[str, Sequence[XY]], ...] = ()  # the page's fixed wires, marked before any link is routed
    share_cost: int = 0  # above 0 a path may share a present cell and pays for it
    ids: dict[str, int] = field(default_factory=dict)
    marks: list[tuple[Mark, ...] | None] = field(init=False)  # `used` and `ends` by cell index
    walls: list[frozenset[str] | None] = field(init=False)  # `hard` by cell index
    toll: list[int] = field(init=False)  # `history` by cell index * 3 + axis code

    def __post_init__(self) -> None:
        size = self.cols * self.rows
        self.marks, self.walls, self.toll = [None] * size, [None] * size, [0] * (3 * size)

    def index(self, cell: XY) -> int | None:
        """The cell's place in the flat lists, or None off the grid; off-grid cells live only in the dicts."""
        x, y = cell
        return x * self.rows + y if 0 <= x < self.cols and 0 <= y < self.rows else None

    def _sync(self, cell: XY) -> None:
        """Rewrite the cell's flat mark from `used` and `ends`."""
        if (i := self.index(cell)) is None:
            return
        found: dict[str, list[int]] = {}
        for net, axis in self.used.get(cell, ()):
            found.setdefault(net, [0, 0, 0])[axis == "v"] += 1
        for net in self.ends.get(cell, ()):
            found.setdefault(net, [0, 0, 0])[2] += 1
        self.marks[i] = tuple((self.ids.setdefault(net, len(self.ids)), h, v, e) for net, (h, v, e) in found.items()) or None

    def _harden(self, cells: Iterable[XY], owners: frozenset[str]) -> None:
        for cell in cells:
            self.hard[cell] = self.hard.get(cell, frozenset()) | owners
            if (i := self.index(cell)) is not None:
                self.walls[i] = self.hard[cell]

    def _cells(self, box: Box, *, closed: bool = False) -> list[XY]:
        """The grid cells of `box`; `closed` takes the far edges too, as `clearance` and el count (R535, layout-0395)."""
        s = self.step
        ex, ey = box.x + box.w, box.y + box.h
        end_i, end_j = (ex // s + 1, ey // s + 1) if closed else (-(-ex // s), -(-ey // s))
        return [(i, j) for i in range(box.x // s, end_i) for j in range(box.y // s, end_j)]

    def mark_box(self, box: Box, owners: frozenset[str] = frozenset(), *, edge: Literal["open", "closed"] = "open") -> None:
        """Hard cells of the box; "closed" takes its far edges too, as `clearance` and el count (R535). A symbol in `owners` may enter them (R-A)."""
        self._harden(self._cells(box, closed=edge == "closed"), owners)

    def mark_text(self, box: Box) -> None:
        """A standing label's interior: hard, and kept in `labelled` so an anchor run can be tested against labels alone (layout-0582)."""
        self._harden(self._cells(box, closed=True), frozenset())
        self.labelled.update(self._cells(box))

    def admit(self, cell: XY, owner: str, net: str) -> None:
        """A wire of `net` that belongs to `owner` may enter the hard `cell` of its pin (R-A)."""
        self._harden((cell,), frozenset())
        self.admitted.setdefault(cell, set()).add((owner, net))

    def mark_wire(self, net: str, points: Sequence[XY]) -> None:
        touched = {(x // self.step, y // self.step) for x, y in points}
        self.log.append((net, points))
        for p in points:
            self.ends.setdefault((p[0] // self.step, p[1] // self.step), []).append(net)
        for a, b in pairwise(points):
            axis = "h" if a[1] == b[1] else "v"
            for cell in cells_between(a, b, self.step):
                self.used.setdefault(cell, []).append((net, axis))
                touched.add(cell)
            if a[1] == b[1] and a[0] != b[0]:
                self.runs[(True, a[1])].append((min(a[0], b[0]), max(a[0], b[0]), net))
            elif a[0] == b[0] and a[1] != b[1]:
                self.runs[(False, a[0])].append((min(a[1], b[1]), max(a[1], b[1]), net))
        for cell in touched:
            self._sync(cell)

    def unmark_wire(self, net: str, points: Sequence[XY]) -> None:
        """Reverse `mark_wire` for one point list; the net's other wires and its pin ends stay."""
        for p in points:
            cell = (p[0] // self.step, p[1] // self.step)
            if net in self.ends.get(cell, ()):
                self.ends[cell].remove(net)
                if not self.ends[cell]:
                    del self.ends[cell]
                self._sync(cell)
        for a, b in pairwise(points):
            self._unmark_run(net, a, b)

    def _unmark_run(self, net: str, a: XY, b: XY) -> None:
        axis = "h" if a[1] == b[1] else "v"
        for cell in cells_between(a, b, self.step):
            if (net, axis) in self.used.get(cell, ()):
                self.used[cell].remove((net, axis))
                if not self.used[cell]:
                    del self.used[cell]
                self._sync(cell)
        if a[1] == b[1] and a[0] != b[0]:
            self._drop_run((True, a[1]), (min(a[0], b[0]), max(a[0], b[0]), net))
        elif a[0] == b[0] and a[1] != b[1]:
            self._drop_run((False, a[0]), (min(a[1], b[1]), max(a[1], b[1]), net))

    def _drop_run(self, key: tuple[bool, int], run: tuple[int, int, str]) -> None:
        if run in self.runs[key]:
            self.runs[key].remove(run)

    def mark_end(self, net: str, point: XY) -> None:
        """A port end of `net` at `point`: no other net's wire may end, turn or run on it (R472)."""
        cell = (point[0] // self.step, point[1] // self.step)
        self.ends.setdefault(cell, []).append(net)
        self._sync(cell)

    def remove_net(self, net: str) -> None:
        held = {c for c, ws in self.used.items() if any(o == net for o, _ in ws)} | {c for c, ns in self.ends.items() if net in ns}
        for cell in list(self.used):
            self.used[cell] = [u for u in self.used[cell] if u[0] != net]
            if not self.used[cell]:
                del self.used[cell]
        for cell in list(self.ends):
            self.ends[cell] = [n for n in self.ends[cell] if n != net]
            if not self.ends[cell]:
                del self.ends[cell]
        for key in list(self.runs):
            self.runs[key] = [r for r in self.runs[key] if r[2] != net]
        for cell in held:
            self._sync(cell)

    def add_history(self, cell: XY, axis: str, amount: int) -> None:
        """Add `amount` to the cost of entering the cell on the axis; `remove_net` keeps it."""
        self.history[(cell, axis)] = self.history.get((cell, axis), 0) + amount
        if (i := self.index(cell)) is not None:
            self.toll[i * 3 + (1 if axis == "h" else 2)] = self.history[(cell, axis)]

    def price_rounding(self, box: Box, out: Box, amount: int) -> None:
        right, bottom = (box.x + box.w) // self.step, (box.y + box.h) // self.step
        for i, j in self._cells(out, closed=True):
            for axis, added in (("v", i > right), ("h", j > bottom)):
                if added:
                    self.add_history((i, j), axis, amount)

    def passable(self, net: str, own: frozenset[str]) -> set[int]:
        """The hard cells an admitted wire of `net` of one of `own` enters (R-A)."""
        wanted = {(o, net_of_key(net)) for o in own}
        return {i for cell, pairs in self.admitted.items() if pairs & wanted and (i := self.index(cell)) is not None}

    def touched(self, cell: XY, net: str) -> bool:
        """Another net has an end or a corner in the cell (R391)."""
        return any(n != net for n in self.ends.get(cell, ()))

    def foreign(self, cell: XY, net: str) -> bool:
        """Another net's wire is in the cell: a path may cross it straight, never end or turn."""
        return any(o != net for o, _ in self.used.get(cell, ()))

    def own(self, cell: XY, net: str) -> bool:
        """The net's own wire is in the cell: a wire of it ends on its tree there, never along it."""
        return any(o == net for o, _ in self.used.get(cell, ()))

    def crossing(self, cell: XY, axis: str, net: str) -> int:
        """The wires of other nets on the other axis in the cell."""
        return sum(1 for o, a in self.used.get(cell, ()) if o != net and a != axis)

    def conflicts(self, net: str, points: Sequence[XY]) -> list[tuple[XY, str]]:
        """Where the polyline meets another net (R391), as (cell, axis).

        An end or corner on its wire lists both axes; a run along it or through its end, the run's.
        """
        step = self.step
        out: list[tuple[XY, str]] = []
        for x, y in points:
            cell = (x // step, y // step)
            if self.foreign(cell, net):
                out += [(cell, "h"), (cell, "v")]
        for a, b in pairwise(points):
            axis = "h" if a[1] == b[1] else "v"
            out += [
                (cell, axis)
                for cell in cells_between(a, b, step)
                if self.touched(cell, net) or any(o != net and k == axis for o, k in self.used.get(cell, ()))
            ]
        return out

    def collinear(self) -> int:
        """Pairs of runs of different nets on one line that share more than a point."""
        return sum(
            1 for row in self.runs.values() for i, a in enumerate(row) for b in row[i + 1 :] if a[2] != b[2] and max(a[0], b[0]) < min(a[1], b[1])
        )

    def columns_used(self, gap: Gap) -> int:
        """Tracks the gap must hold: the nets with a vertical run strictly inside it (R391: one net per column), never fewer than their distinct x."""
        banded = gap.y0 is not None and gap.y1 is not None
        top, bottom = (gap.y0, gap.y1) if banded else (-INF, INF)
        hits = [
            (x, net)
            for (horizontal, x), row in self.runs.items()
            if not horizontal and gap.x0 < x < gap.x1
            for lo, hi, net in row
            if lo <= bottom and hi >= top
        ]
        return max(len({x for x, _ in hits}), len({net for _, net in hits}))
