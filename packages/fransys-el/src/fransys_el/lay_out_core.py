"""`lay_out_drawn`: the core path, one drawing set per (unit, location) (PAGE-02, Rulings 50 and 70)."""

from collections import Counter
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from fransys_layout.core import CoreError, PinRef, solve, stood_again, stub_bundles
from fransys_model.derive import (
    drawn_groups,
    inner_wires,
    item_of_port,
    item_unit,
    ordered_pages,
    page_document,
    printed_by_release,
    svg_keys,
    unit_chain,
    unit_has_printer,
)
from fransys_model.layout import Page, layout_of

from .draw_layout import alone_of, finish_drawings, strips_of
from .draw_outlines import outline_titles
from .draw_write import write_layout_drawn
from .drawn_ids import core_symbol_id
from .drawn_marks import mark_wires
from .drawn_netlist import drawn_netlist
from .drawn_sweep import drawing_sweep
from .drawn_where import where_joined, where_named
from .measure_tags import moved_tags, remeasured
from .placement_env import make_env
from .placement_ids import pin_ports, symbol_ids, symbol_key
from .placement_joins import node_joins
from .placement_kit import ProblemError, refuse
from .placement_loose import part_boxes
from .placement_markers import crowded_pins, facing_views, marker_boxes_value, tag_boxes_value
from .placement_nets import wired_ends
from .placement_options import options
from .placement_syms import strip_tags
from .restrict import restriction
from .scopes import bare_pins, drawing_scopes, frame_titles, home_unit, piece_names, sym_units
from .set_findings import (
    read_incomplete_finding,
    set_failure_finding,
    set_unsettled_finding,
    set_without_page_findings,
    skipped_ports,
)
from .write_pages import SetPlace
from .write_tables import place_texts

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from electrical_symbols import Library
    from fransys_layout.core import CoreLayout, Options, PlacementProblem
    from fransys_layout.drawing import Drawing
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.layout import LinkMarker
    from fransys_model.vocab import Document, Terminal, Unit

    from .placement_env import Env
    from .placement_kit import SymbolKit
    from .placement_options import Conventions
    from .restrict import Restriction
    from .scopes import DrawingScope
    from .write_tables import Rooms

__all__ = ["lay_out_drawn", "set_problems"]

# KeyError and IndexError are core faults that today escape `solve`; one set's fault must not
# hide the sets that lay out (FLIP-NOW F2, KI-022), so they are findings until the core names them.
_SET_FAILURES = (CoreError, ProblemError)
_PASSES = 5  # the measure loop's cap (R3773, R4045): a set still unsettled after it is an ERROR
type SetProblem = tuple[DrawingScope, Restriction, Options]


@dataclass(frozen=True)
class _Sink:
    """What one pass collects across sets: the drawings and the marker records."""

    drawn: dict[Id[Page], Drawing]
    markers: list[LinkMarker]
    pageless: list[tuple[DrawingScope, int]]
    failed: list[DrawingScope]  # sets whose layout raised or write skipped its output steps: not checked (KI-779, R1991)
    alone: set[tuple[Id[Page], str]]  # (page, drawn symbol) alone in its run there: PRINTED_TEXT_WRONG reads the tags back against them
    titles: dict[str, str]  # the title each drawn frame owes
    strips: list[tuple[Id[Page], str, str]]  # the strip tags the pages owe (`strips_of`)
    refused_pages: set[Id[Page]]  # the pages of the skipped sets: returned, never read by a drawn-page check (R1996)

    def take(
        self,
        drawn: Mapping[Id[Page], Drawing],
        markers: Sequence[LinkMarker],
        pageless: tuple[DrawingScope, int] | None,
    ) -> None:
        """Add a set's drawings, markers and, if it got no page, its number."""
        if pageless is not None:
            self.pageless.append(pageless)
        self.drawn.update(drawn)
        self.markers.extend(markers)


@dataclass(frozen=True)
class _Run:
    """What every drawing set of one `lay_out_drawn` call shares."""

    model: Model
    sets: Sequence[SetProblem]
    kit: SymbolKit
    conventions: Conventions
    library: Library
    sink: _Sink


@dataclass(frozen=True)
class _Held:
    """What one pass leaves to measure, each by set number: the problem, the layout and the drawings; and the pass's sink."""

    parts: list[PlacementProblem]
    layouts: dict[int, CoreLayout]
    drawn: Mapping[int, Mapping[Id[Page], Drawing]]
    sink: _Sink


def _keep_read_back(run: _Run, laid: Model, layout: CoreLayout, drawn: Mapping[Id[Page], Drawing], job: tuple[DrawingScope, int]) -> None:
    """The facts `PRINTED_TEXT_WRONG` reads a set's drawings back against, kept on the sink."""
    alone = {(page, core_symbol_id(s)) for page, s in alone_of(layout)}
    pages = layout_of(laid, Page)
    run.sink.alone.update((page, s.id) for page, d in drawn.items() for s in d.symbols if (pages[page].number, s.id) in alone)
    run.sink.strips.extend((page, strip, core_symbol_id(lead)) for page in drawn for n, strip, lead in strips_of(layout) if n == pages[page].number)
    run.sink.titles.update(outline_titles(job[1], layout, frame_titles(run.model, run.kit, job[0].of_unit)))


def _sized(chosen: Options, scope: DrawingScope, part: PlacementProblem, drawn: tuple[Model, SymbolKit, Library]) -> Options:
    """`chosen` for `scope`'s set: untitled symbols (R6214, R7060), marker boxes fitted to its pins, the tag's for its most ends of a net."""
    model, kit, library = drawn
    pins = [PinRef(s.id, p.id) for s in part.symbols for p in s.pins]
    drawn_in = (scope.of_unit, library)
    boxes, lines, table = marker_boxes_value(model, kit, (*drawn_in, crowded_pins(model, kit, drawn_in, part)), pins, stub_bundles(part))
    largest = max((len(n.pins) for n in part.nets), default=2)
    far = max(Counter(near for near, _ in part.facts.far_ends).values(), default=0)  # a tag's far pins out of the set, at most
    tag_lines, tag_table = tag_boxes_value(model, kit, (scope.of_unit, library), largest, far * max(map(len, lines.values()), default=0))
    owned = {s.group for s in part.symbols if not s.in_row and s.id not in scope.away}  # strip terminals name no group drawn here (PAGE-TITLE)
    untitled = scope.away | {s.id for s in part.symbols if s.in_row and s.group in owned}
    base = replace(chosen, untitled=untitled, marker_vertical=facing_views(), marker_boxes=boxes, stub_lines=lines, stub_table=table)
    return replace(base, tag_lines=tag_lines, tag_table=tag_table)


def _unit_view(
    model: Model, unit: Id[Unit] | None, problem: PlacementProblem, of_pin: Mapping[Id[Terminal], PinRef]
) -> tuple[PlacementProblem, set[PinRef]]:
    """`problem` and `unit`'s inner pins: an own pin wired only from above keeps its mark, not its group; another unit's from inside, neither."""
    left = inner_wires(model, unit)
    drawn = [g for g in drawn_groups(model) if g not in left]
    inner, out = ({of_pin[p] for g in groups for p in g if p in of_pin} for groups in (left, drawn))
    own = {pin for port, pin in of_pin.items() if item_unit(model, item_of_port(model, port)) == unit}
    within = inner - out
    kept = (tuple(p for p in g if p not in within) for g in problem.facts.groups)  # a set holding the whole problem keeps its groups
    facts = replace(problem.facts, groups=tuple(g for g in kept if len(g) > 1))
    gone = within - own  # out of sight: the pin leaves the anchors, as it leaves the groups
    marked = {b for a, b in problem.facts.far_ends if a in own}
    seen = {p.sym for p in out | own}  # a net loses a pin only with its whole symbol, and none an own pin's mark names (R7498)
    nets = (replace(n, pins=tuple(p for p in n.pins if p not in gone - marked or p.sym in seen)) for n in problem.nets)
    anchors = tuple(a for a in problem.anchors if a.pin not in gone)
    return replace(problem, nets=tuple(n for n in nets if n.pins), anchors=anchors, facts=facts), inner


def set_problems(model: Model, kit: SymbolKit, problem: PlacementProblem, look: tuple[Conventions, Library]) -> Iterator[SetProblem]:
    """Each drawing set in order: its scope, its share of `problem` and the options it solves with.

    The one home of a set's problem (R6173): `build_fitted` hands these to `lay_out_drawn`; the write tests read them too.
    """
    conventions, library = look
    scopes = drawing_scopes(model, kit)
    if problem.symbols and not scopes:
        refuse("the kit", "has no function for the problem's symbols: pass the build's kit")
    bare, tags, units = bare_pins(model, kit), strip_tags(make_env(model, kit, conventions, library)), sym_units(model, kit)
    joins, wired, boxes = node_joins(kit, library), wired_ends(model), part_boxes(kit, symbol_ids(model, kit))
    of_pin = {port: pin for pin, ports in pin_ports(model, kit).items() for port in ports}
    held = {
        symbol_key(model, f): unit_chain(model, u)[1:]
        for f in kit
        if (u := home_unit(model, f)) and (unit_has_printer(model, u) or printed_by_release(model, u))
    }
    for scope in scopes:
        chosen = options(conventions, library, {frame: title for frame, (_, title) in frame_titles(model, kit, scope.of_unit).items()})
        pieces = piece_names(model, kit, scope, joins, wired)
        part, inner = _unit_view(model, scope.of_unit, problem, of_pin)
        printed = {key for key, above in held.items() if scope.of_unit is None or scope.of_unit in above}  # units below this one
        cuts = restriction(
            part,
            scope,
            bare,
            scopes,
            options=conventions.options,
            tags=tags,
            units=units,
            pieces=pieces,
            inner=inner,
            printed=printed,
            boxes=boxes,
        )
        yield scope, cuts, _sized(chosen, scope, cuts.problem, (model, kit, library))


def _one_set(
    run: _Run, laid: Model, job: tuple[DrawingScope, int], part: PlacementProblem, layout: CoreLayout
) -> tuple[Model, tuple[Finding, ...], Mapping[Id[Page], Drawing]]:
    """The layout of `job`'s set (scope and number) written into `laid`; its findings and drawings.

    The set's drawings and markers are added to the run's sink (`write_layout_drawn`).
    """
    scope, number = job
    laid, more, drawn, markers, skipped = write_layout_drawn(
        laid,
        scope.of_unit,
        layout,
        part,
        run.kit,
        library=run.library,
        where=SetPlace(location=scope.location, number=number, owner=scope.owner),
    )
    _keep_read_back(run, laid, layout, drawn, job)
    run.sink.take(drawn, markers, (scope, number) if part.symbols and not layout.pages else None)
    if skipped:
        run.sink.failed.append(scope)  # write skipped its output steps: the drawing is incomplete (KI-773, R1991)
        run.sink.refused_pages.update(drawn)
    return laid, more, drawn


def _written(
    run: _Run, sets: Sequence[SetProblem], parts: Sequence[PlacementProblem], layouts: dict[int, CoreLayout]
) -> tuple[Model, list[Finding], _Sink, dict[int, Mapping[Id[Page], Drawing]]]:
    """Every set written into a fresh copy of the model, a set with no layout in `layouts` solved first.

    Returns the model, the findings, a new sink and each written set's drawings.
    """
    run = replace(run, sink=_Sink({}, [], [], [], set(), {}, [], set()))
    model = run.model
    found: list[Finding] = []
    drawn: dict[int, Mapping[Id[Page], Drawing]] = {}
    for i, (scope, _, sized) in enumerate(sets):
        try:
            if i not in layouts:
                layouts[i] = solve(parts[i], sized)
            model, more, drawn[i] = _one_set(run, model, (scope, i + 1), parts[i], layouts[i])
            found.extend(more)
        except _SET_FAILURES as error:
            found.append(set_failure_finding(error, parts[i], scope, i + 1))  # a PLACEMENT_PROBLEM ERROR
            run.sink.failed.append(scope)  # a raised layout; a complete drawing is checked, whatever its findings (R1987, R1991)
    return model, found, run.sink, drawn


def _restand(env: Env, job: tuple[int, DrawingScope, Options], laid: Model, held: _Held) -> bool:
    """Set `job`'s tags that print larger than laid, stood again alone; True when one meets something: the set is solved again (R6802)."""
    i, scope, sized = job
    if (new := remeasured(env, laid, held.parts[i], scope, held.drawn[i])) is None:
        return False
    stood = stood_again(held.layouts[i], held.parts[i], new, sized)
    held.parts[i] = new
    if stood is None:
        return True
    held.sink.drawn.update(moved_tags(held.drawn[i], held.layouts[i], stood))  # only the tags move: no second solve, no second write
    held.layouts[i] = stood
    return False


def _lay_out(run: _Run) -> tuple[Model, list[Finding], _Sink, Rooms]:
    """Every set laid, with each tag's reserved box.

    A tag that prints larger than it was laid stands again alone, else its set is laid again (R6802).
    """
    env = make_env(run.model, run.kit, run.conventions, run.library)
    sets = run.sets
    parts = [cuts.problem for _, cuts, _ in sets]
    layouts: dict[int, CoreLayout] = {}
    for passes in range(1, _PASSES + 1):
        laid, found, sink, drawn = _written(run, sets, parts, layouts)
        held = _Held(parts, layouts, drawn, sink)
        again = [i for i in drawn if _restand(env, (i, sets[i][0], sets[i][2]), laid, held)]
        if not again or passes == _PASSES:
            break
        for i in again:
            del layouts[i]  # solved again in the next pass
    found.extend(set_unsettled_finding(parts[i], sets[i][0], i + 1, _PASSES) for i in again)
    numbers = {(i, page.number): page.id for i, pages in drawn.items() for page in (layout_of(laid, Page)[p] for p in pages)}
    rooms = {(numbers[i, a.page], a.box.x, a.box.y): a.box for i in drawn for a in layouts[i].annotations.annexes}
    return laid, found, sink, rooms


def _shown(laid: Model, drawn: Mapping[Id[Page], Drawing]) -> dict[Id[Document] | None, dict[Id[Page], Drawing]]:
    """The pages of `drawn` each document shows, `None` holding those no document does."""
    pages = layout_of(laid, Page)
    keys = {page: svg_keys(laid, pages[page]) for page in drawn}
    return {d: {page: drawing for page, drawing in drawn.items() if d in keys[page]} for found in keys.values() for d in found}


def _printed(
    laid: Model, kit: SymbolKit, sink: _Sink, rooms: Rooms, on: tuple[Conventions, Library]
) -> tuple[dict[Id[Page], Drawing], dict[tuple[Id[Document], Id[Page]], Drawing], list[Finding]]:
    """Each page's `Drawing` as the first document showing it prints it, then as each later one does, the later ones marked."""
    conventions, library = on
    pages = layout_of(laid, Page)
    firsts: dict[Id[Page], Drawing] = {}
    later: dict[tuple[Id[Document], Id[Page]], Drawing] = {}
    unmarked: list[Finding] = []
    for document, own in _shown(laid, sink.drawn).items():
        done = finish_drawings(laid, own, sink.markers, (library, conventions.tints), document)
        done = place_texts(laid, kit, (library, document), done, rooms)
        firsts |= {page: d for page, d in done.items() if page_document(laid, pages[page]) == document}
        if document is None:  # the pages no document shows are all firsts
            continue
        rest = {page: d for page, d in done.items() if page_document(laid, pages[page]) != document}
        marked, more = mark_wires(laid, kit, {p: d for p, d in rest.items() if p not in sink.refused_pages}, (conventions.options, library))
        later |= {(document, page): marked.get(page, d) for page, d in rest.items()}
        unmarked += more
    return {p.id: firsts[p.id] for p in ordered_pages(laid) if p.id in firsts}, later, unmarked


def lay_out_drawn(
    model: Model,
    kit: SymbolKit,
    sets: Sequence[SetProblem],
    conventions: Conventions,
    library: Library,
) -> tuple[
    Model,
    tuple[Finding, ...],
    Mapping[Id[Page], Drawing],
    Mapping[tuple[Id[Document], Id[Page]], Drawing],
]:
    """The laid model and its findings, then the page `Drawing`s, then those of each later document that shows a page.

    The drawings come straight from the layouts (F7).
    """
    laid, found, sink, rooms = _lay_out(_Run(model, sets, kit, conventions, library, _Sink({}, [], [], [], set(), {}, [], set())))
    drawings, later, unshown = _printed(laid, kit, sink, rooms, (conventions, library))
    checked = {k: v for k, v in drawings.items() if k not in sink.refused_pages}
    checked, unmarked = mark_wires(laid, kit, checked, (conventions.options, library))
    drawings |= checked
    net = drawn_netlist(laid, kit, checked, sink.markers, library)
    net = replace(
        net,
        texted=frozenset(where_joined(laid, net)),
        named=frozenset(where_named(laid, net)),
        alone=frozenset(sink.alone),
        titles=frozendict(sink.titles),
        strips=tuple(sink.strips),
        skipped=frozenset(skipped_ports(laid, kit, sink.failed)),
    )
    unread = (
        (read_incomplete_finding(laid, tuple(k for k in drawings if k in sink.refused_pages), net.skipped),)
        if sink.failed or sink.refused_pages
        else ()
    )
    return (
        laid,
        (
            *found,
            *set_without_page_findings(laid, kit, net, sink.pageless),
            *drawing_sweep(laid, net),
            *unread,
            *dict.fromkeys((*unmarked, *unshown)),
        ),
        drawings,
        later,
    )
