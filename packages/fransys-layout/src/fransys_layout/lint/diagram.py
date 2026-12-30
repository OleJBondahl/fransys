"""The six ERROR checks on a block diagram's own scene (block-diagrams spec, LEGACY-B3 L12)."""

from itertools import pairwise
lazy from collections.abc import Iterable, Mapping
lazy from collections.abc import Set as AbstractSet

from fransys_layout.core import overlaps
from fransys_layout.core.values import Box
from fransys_layout.fix_text import finding
from fransys_layout.geometry import Point, contains_point
from fransys_layout.routing.cell_index import CellIndex
from fransys_layout.routing.space import crosses, run_of
from fransys_layout.routing.track_index import TrackIndex
lazy from fransys_model.kernel import Finding, findings_sorted

from ._diagram_scene import Ident, Scene, SceneLine, shapes
from .codes import (
    DIAGRAM_BOX_OVERLAP,
    DIAGRAM_LABEL_STRUCK,
    DIAGRAM_LINE_OFF_BOX,
    DIAGRAM_LINE_THROUGH_BOX,
    DIAGRAM_LINES_SHARE_TRACK,
    DIAGRAM_TEXT_OVERLAP,
)

type Solids = CellIndex[tuple[Box, int]]


def scene_solids(scene: Scene) -> Solids:
    """The rectangle and tabs of every box of `scene`, each with its box number."""
    return CellIndex((shape, (shape, i)) for i, one in enumerate(scene.boxes) for shape in shapes(one))


def _meeting[T](index: CellIndex[T], box: Box) -> tuple[T, ...]:
    return index.meeting(box.x, box.y, box.x + box.w, box.y + box.h)


def check_box_overlap(scene: Scene, solids: Solids) -> tuple[Finding, ...]:
    """Two boxes share interior, or a tab of one overlaps another box's rectangle or tab."""
    pairs = dict.fromkeys(
        (i, j) for i, one in enumerate(scene.boxes) for a in shapes(one) for b, j in _meeting(solids, a) if i < j and overlaps(a, b)
    )
    return tuple(finding(DIAGRAM_BOX_OVERLAP, (scene.boxes[i].box, scene.boxes[j].box), "Two boxes overlap.") for i, j in pairs)


def check_text_overlap(scene: Scene, solids: Solids) -> tuple[Finding, ...]:
    """Two printed texts share interior area, or a line label shares it with a box or a tab."""
    printed = CellIndex((one.rect, i) for i, one in enumerate(scene.texts))
    texts = tuple(
        finding(DIAGRAM_TEXT_OVERLAP, (one.owner, scene.texts[j].owner), "Two texts overlap.")
        for i, one in enumerate(scene.texts)
        for j in _meeting(printed, one.rect)
        if i < j and overlaps(one.rect, scene.texts[j].rect)
    )
    on_box = tuple(
        finding(DIAGRAM_TEXT_OVERLAP, (label.owner, scene.boxes[i].box), "A label overlaps a box.")
        for label in scene.labels
        for i in dict.fromkeys(i for shape, i in _meeting(solids, label.rect) if overlaps(label.rect, shape))
    )
    return texts + on_box


type Tracks = TrackIndex[int]


def _crossed(shapes_by_id: Iterable[tuple[Box, int]], tracks: Tracks) -> set[tuple[int, int]]:
    """The `(line, id)` of each line with a run through the interior of a shape."""
    return {(j, i) for shape, i in shapes_by_id for run, j in tracks.near(shape) if crosses(shape, run)}


def check_line_through_box(scene: Scene, tracks: Tracks) -> tuple[Finding, ...]:
    """A line passes through the interior of a box or tab other than its own two."""
    hits = _crossed(((shape, i) for i, one in enumerate(scene.boxes) for shape in shapes(one)), tracks)
    return tuple(
        finding(DIAGRAM_LINE_THROUGH_BOX, (scene.lines[j].cable, scene.boxes[i].box), "A line crosses a third box.")
        for j, i in hits
        if scene.boxes[i].box not in (scene.lines[j].start, scene.lines[j].stop)
    )


def _on_outline(point: Point, rect: Box) -> bool:
    interior = rect.x < point.x < rect.x + rect.w and rect.y < point.y < rect.y + rect.h
    return contains_point(rect, point.x, point.y) and not interior


def _off_ends(line: SceneLine, outlines: Mapping[Ident, list[Box]], markers: AbstractSet[Point]) -> list[tuple[Ident, Ident]]:
    """The `(cable, box)` of each end of `line` that is not where it belongs."""
    off = []
    if not any(_on_outline(line.points[0], shape) for shape in outlines.get(line.start, ())):
        off.append((line.cable, line.start))
    if line.stop is None:
        if line.points[-1] not in markers:
            off.append((line.cable, line.start))
    elif not any(_on_outline(line.points[-1], shape) for shape in outlines.get(line.stop, ())):
        off.append((line.cable, line.stop))
    return off


def check_line_off_box(scene: Scene) -> tuple[Finding, ...]:
    """A line end is not on the outline of its box or a tab of it, or of a marker."""
    outlines: dict[Ident, list[Box]] = {}
    for one in scene.boxes:
        outlines.setdefault(one.box, []).extend(shapes(one))
    markers = set(scene.markers)
    return tuple(
        finding(DIAGRAM_LINE_OFF_BOX, subjects, "A line end is off its box outline.")
        for line in scene.lines
        for subjects in _off_ends(line, outlines, markers)
    )


def check_label_struck(scene: Scene, tracks: Tracks) -> tuple[Finding, ...]:
    """A line passes through the interior of a line label: a label never lies under a line."""
    hits = _crossed(((label.rect, i) for i, label in enumerate(scene.labels)), tracks)
    return tuple(finding(DIAGRAM_LABEL_STRUCK, (scene.labels[i].owner, scene.lines[j].cable), "A line strikes a label.") for j, i in hits)


def check_collinear_overlap(scene: Scene, tracks: Tracks) -> tuple[Finding, ...]:
    """Two lines of different cables share a track segment of positive length."""
    straight: dict[tuple[bool, int], list[tuple[int, int, int]]] = {}
    for run, line in tracks.entries:
        if run.y == run.to_y and run.x < run.to_x:
            straight.setdefault((True, run.y), []).append((run.x, run.to_x, line))
        elif run.x == run.to_x and run.y < run.to_y:
            straight.setdefault((False, run.x), []).append((run.y, run.to_y, line))
    pairs: set[tuple[int, int]] = set()
    for spans in straight.values():
        open_: list[tuple[int, int]] = []  # the end and line of each earlier run that reaches past this start
        for start, stop, line in sorted(spans):
            open_ = [(end, other) for end, other in open_ if end > start]
            pairs.update((min(line, other), max(line, other)) for _, other in open_ if other != line)
            open_.append((stop, line))
    return tuple(
        finding(DIAGRAM_LINES_SHARE_TRACK, (scene.lines[a].cable, scene.lines[b].cable), "Two cables share a track.")
        for a, b in pairs
        if scene.lines[a].cable != scene.lines[b].cable
    )


def scene_tracks(scene: Scene) -> Tracks:
    """The runs of every line of `scene`, keyed by track: the one index the checks share."""
    return TrackIndex((run_of(a, b), j) for j, line in enumerate(scene.lines) for a, b in pairwise(line.points))


def lint_diagram(scene: Scene) -> tuple[Finding, ...]:
    """All six checks, sorted by code and subjects."""
    tracks, solids = scene_tracks(scene), scene_solids(scene)
    found = (
        *check_label_struck(scene, tracks),
        *check_collinear_overlap(scene, tracks),
        *check_box_overlap(scene, solids),
        *check_line_through_box(scene, tracks),
        *check_text_overlap(scene, solids),
        *check_line_off_box(scene),
    )
    return findings_sorted(found, by_message=False)
