"""A lone cable block wider than its room: its columns in near-equal parts, stacked under one another.

A column is a core, or one free pin of each row; the cores come first, then the free pins in drawing order.
"""

from dataclasses import replace
from itertools import zip_longest
from typing import Any

from fransys_layout.engines.cable.place import place_block
from fransys_layout.geometry import WIRING_GRID, Point
lazy from fransys_layout.engines.cable.read.values import BlockFacts, CoreFacts, EndFacts
lazy from fransys_layout.engines.cable.values import PlacedBlock
lazy from fransys_model.kernel import Id

_GAP = 4 * WIRING_GRID  # between one part's bottom labels and the next part's top labels

type _Column = CoreFacts | frozenset[Id[Any]]  # a core, or one free pin of each row


def _columns(facts: BlockFacts) -> tuple[_Column, ...]:
    free = ([pin.port for end in row for pin in end.pins if not pin.cores] for row in (facts.top, facts.bottom))
    return (*facts.cables[0].cores, *(frozenset(ports) - {None} for ports in zip_longest(*free)))


def _end(end: EndFacts, keys: frozenset[Id[Any]], ports: frozenset[Id[Any]]) -> EndFacts | None:
    """`end` with the pins that hold a core of `keys`, and its free pins of `ports`."""
    pins = tuple(
        replace(pin, cores=tuple(c for c in pin.cores if c in keys)) for pin in end.pins if pin.port in ports or any(c in keys for c in pin.cores)
    )
    return replace(end, pins=pins) if pins else None


def _part(facts: BlockFacts, columns: tuple[_Column, ...]) -> BlockFacts:
    cores = tuple(c for c in columns if not isinstance(c, frozenset))
    keys = frozenset(core.conductor for core in cores)
    ports = frozenset().union(*(c for c in columns if isinstance(c, frozenset)))
    top, bottom = (tuple(e for end in row if (e := _end(end, keys, ports)) is not None) for row in (facts.top, facts.bottom))
    brackets = tuple(b for b in facts.brackets if b.core_a in keys)
    return replace(facts, cables=(replace(facts.cables[0], cores=cores),), top=top, bottom=bottom, brackets=brackets)


def _cut(facts: BlockFacts, columns: tuple[_Column, ...], parts: int) -> list[tuple[_Column, ...]] | None:
    """`columns` in at most `parts` near-equal runs; a pair bracket is never cut."""
    pairs = [{b.core_a, b.core_b} for b in facts.brackets]
    keys = [None if isinstance(c, frozenset) else c.conductor for c in columns]
    size = -(-len(columns) // parts)
    runs, start = [], 0
    while start < len(columns) and len(runs) < parts:
        stop = min(start + size, len(columns))
        while stop < len(columns) and {keys[stop - 1], keys[stop]} in pairs:
            stop -= 1
        runs.append(columns[start:stop])
        start = stop
    return runs if start == len(columns) and all(runs) else None


def _placed(facts: BlockFacts) -> PlacedBlock | None:
    """`place_block` of one part; a part with free pins only has its end rows and no cable box."""
    block = place_block(facts)
    if block is None or facts.cores:
        return block
    ends, y, row = [], 0, facts.end_row * WIRING_GRID
    for top in (True, False):
        found = [replace(e, y=y + (row if top else 0)) for e in block.ends if e.top is top]
        if found:
            ends += found
            y += 2 * row + _GAP
    return replace(block, boxes=(), ends=tuple(ends), height=y - _GAP)


def _points(run: tuple[Point, ...], dy: int) -> tuple[Point, ...]:
    return tuple(Point(x=p.x, y=p.y + dy) for p in run)


def _stack(blocks: tuple[PlacedBlock, ...]) -> PlacedBlock:
    ends, boxes, wires, brackets, y = [], [], [], [], 0
    for block in blocks:
        ends += [replace(e, y=e.y + y) for e in block.ends]
        boxes += [replace(c, box=replace(c.box, y=c.box.y + y)) for c in block.boxes]
        wires += [replace(w, run_a=_points(w.run_a, y), run_b=_points(w.run_b, y), text_y=w.text_y + y) for w in block.wires]
        brackets += [replace(b, run=_points(b.run, y), label_y=b.label_y + y) for b in block.brackets]
        y += block.height + _GAP
    width = max(b.width for b in blocks)
    return replace(blocks[0], width=width, height=y - _GAP, ends=tuple(ends), boxes=tuple(boxes), wires=tuple(wires), brackets=tuple(brackets))


def place_fitted(facts: BlockFacts, whole: PlacedBlock | None, room: int | None) -> PlacedBlock | None:
    """`whole` of `place_block`, or a lone cable wider than `room` G in the fewest near-equal parts that fit."""
    if whole is None or room is None or whole.width <= room or facts.harness_width is not None:
        return whole
    columns = _columns(facts)
    for parts in range(2, len(columns) + 1):
        runs = _cut(facts, columns, parts)
        if runs is None:
            continue
        placed = [_placed(_part(facts, run)) for run in runs]
        drawn = tuple(b for b in placed if b is not None and b.width <= room)
        if len(drawn) == len(runs):
            return _stack(drawn)
    return whole
