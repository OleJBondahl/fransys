"""`lay_out_drawn`: the core path, one drawing set per (unit, location) (PAGE-02, Rulings 50 and 70)."""

from collections import Counter
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from fransys_layout.core import CoreError, PinRef, solve, stub_bundles

from .draw_layout import alone_of, finish_drawings
from .draw_outlines import outline_titles
from .draw_write import write_layout_drawn
from .drawn_ids import core_symbol_id
from .drawn_netlist import drawn_netlist, with_lines
from .drawn_sweep import drawing_sweep
from .drawn_where import terminal_off_page, where_joined, where_named
from .placement_env import make_env
from .placement_joins import node_joins
from .placement_kit import ProblemError, refuse
from .placement_markers import facing_views, marker_boxes_value, tag_boxes_value
from .placement_nets import wired_ends
from .placement_options import options
from .placement_syms import strip_tags
from .restrict import restriction
from .scopes import bare_pins, cut_lines, drawing_scopes, frame_titles, piece_names, sym_units
from .set_findings import read_incomplete_finding, set_failure_finding, set_without_page_findings, skipped_ports
from .write_pages import SetPlace
from .write_tables import place_texts

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from electrical_symbols import Library
    from fransys_layout.core import CoreLayout, Options, PlacementProblem
    from fransys_layout.drawing import Drawing
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.layout import LinkMarker, Page

    from .placement_kit import SymbolKit
    from .placement_options import Conventions
    from .restrict import Restriction
    from .scopes import DrawingScope

__all__ = ["lay_out_drawn", "set_problems"]

# KeyError and IndexError are core faults that today escape `solve`; one set's fault must not
# hide the sets that lay out (FLIP-NOW F2, KI-022), so they are findings until the core names them.
_SET_FAILURES = (CoreError, ProblemError)


@dataclass(frozen=True)
class _Sink:
    """What `lay_out_drawn` collects across sets: the drawings and the marker records."""

    drawn: dict[Id[Page], Drawing]
    markers: list[LinkMarker]
    pageless: list[tuple[DrawingScope, int]]
    failed: list[DrawingScope]  # sets whose layout raised or write skipped its output steps: not checked (KI-779, R1991)
    alone: set[tuple[Id[Page], str]]  # (page, drawn symbol) alone in its run there: PRINTED_TEXT_WRONG reads the tags back against them
    titles: dict[str, str]  # the title each drawn frame owes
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
    problem: PlacementProblem
    kit: SymbolKit
    lines: Mapping[PinRef, str]
    conventions: Conventions
    library: Library
    sink: _Sink


def _keep_read_back(run: _Run, layout: CoreLayout, drawn: Mapping[Id[Page], Drawing]) -> None:
    """The facts `PRINTED_TEXT_WRONG` reads a set's drawings back against, kept on the sink."""
    alone = {core_symbol_id(s) for s in alone_of(layout)}
    run.sink.alone.update((page, s.id) for page, d in drawn.items() for s in d.symbols if s.id in alone)
    run.sink.titles.update(outline_titles(layout, frame_titles(run.model, run.kit)))


def _sized(chosen: Options, scope: DrawingScope, part: PlacementProblem, drawn: tuple[Model, SymbolKit, Library]) -> Options:
    """`chosen` for `scope`'s set: its copies untitled, the marker boxes fitted to `part`'s pins, the tag's for its most ends of a net."""
    model, kit, library = drawn
    pins = [PinRef(s.id, p.id) for s in part.symbols for p in s.pins]
    boxes, lines, table = marker_boxes_value(model, kit, (scope.of_unit, library), pins, stub_bundles(part))
    largest = max((len(n.pins) for n in part.nets), default=2)
    far = max(Counter(near for near, _ in part.facts.far_ends).values(), default=0)  # a tag's far pins out of the set, at most
    tag_lines, tag_table = tag_boxes_value(model, kit, (scope.of_unit, library), largest, far)
    base = replace(chosen, untitled=scope.copies, marker_vertical=facing_views(), marker_boxes=boxes, stub_lines=lines, stub_table=table)
    return replace(base, tag_lines=tag_lines, tag_table=tag_table)


def set_problems(
    model: Model, kit: SymbolKit, problem: PlacementProblem, look: tuple[Conventions, Library], lines: Mapping[PinRef, str]
) -> Iterator[tuple[DrawingScope, Restriction, Options]]:
    """Each drawing set in order: its scope, its share of `problem` and the options it solves with; `lines` is `cut_lines`.

    The one home of a set's problem (R6173): `lay_out_drawn` and the write tests solve each set from here.
    """
    conventions, library = look
    scopes = drawing_scopes(model, kit)
    if problem.symbols and not scopes:
        refuse("the kit", "has no function for the problem's symbols: pass the build's kit")
    bare, tags, units = bare_pins(model, kit), strip_tags(make_env(model, kit, conventions, library)), sym_units(model, kit)
    joins, wired = node_joins(kit, library), wired_ends(model)
    chosen = options(conventions, library, {frame: title for frame, (_, title) in frame_titles(model, kit).items()})
    for scope in scopes:
        pieces = piece_names(model, kit, scope, joins, wired)
        cuts = restriction(problem, scope, bare, lines, scopes, options=conventions.options, tags=tags, units=units, pieces=pieces)
        yield scope, cuts, _sized(chosen, scope, cuts.problem, (model, kit, library))


def _one_set(
    run: _Run,
    laid: Model,
    set_cut: tuple[Restriction, Options],
    scope: DrawingScope,
    number: int,
) -> tuple[Model, tuple[Finding, ...]]:
    """`part` (`scope`'s share of the problem) solved with its options and written into `laid`; its findings.

    The set's drawings and markers are added to the run's sink (`write_layout_drawn`).
    """
    part = set_cut[0].problem
    layout = solve(part, set_cut[1])
    laid, more, drawn, markers, skipped = write_layout_drawn(
        laid,
        scope.of_unit,
        layout,
        part,
        run.kit,
        library=run.library,
        where=SetPlace(location=scope.location, number=number, owner=scope.owner),
    )
    _keep_read_back(run, layout, drawn)
    run.sink.take(drawn, markers, (scope, number) if part.symbols and not layout.pages else None)
    if skipped:
        run.sink.failed.append(scope)  # write skipped its output steps: the drawing is incomplete (KI-773, R1991)
        run.sink.refused_pages.update(drawn)
    return laid, more


def _lay_out(run: _Run) -> tuple[Model, tuple[Finding, ...]]:
    model = run.model
    found: list[Finding] = []  # model becomes the laid model set by set
    sets = set_problems(run.model, run.kit, run.problem, (run.conventions, run.library), run.lines)
    for number, (scope, cuts, sized) in enumerate(sets, 1):
        try:
            model, more = _one_set(run, model, (cuts, sized), scope, number)
        except _SET_FAILURES as error:
            more = (set_failure_finding(error, cuts.problem, scope, number),)  # a PLACEMENT_PROBLEM ERROR
            run.sink.failed.append(scope)  # a raised layout; a set whose drawing is complete is checked, whatever its findings (R1987, R1991)
        found.extend(more)
    return model, tuple(found)


def lay_out_drawn(
    model: Model,
    kit: SymbolKit,
    problem: PlacementProblem,
    conventions: Conventions,
    library: Library,
) -> tuple[
    Model,
    tuple[Finding, ...],
    Mapping[Id[Page], Drawing],
]:
    """The laid model and its findings, then the page `Drawing`s.

    The drawings come straight from the layouts (F7).
    """
    sink = _Sink({}, [], [], [], set(), {}, set())
    lines = cut_lines(model, kit)
    run = _Run(model, problem, kit, lines, conventions, library, sink)
    laid, found = _lay_out(run)
    drawings = finish_drawings(laid, sink.drawn, sink.markers, library, conventions.tints)
    drawings = place_texts(laid, kit, library, drawings)
    checked = {k: v for k, v in drawings.items() if k not in sink.refused_pages}
    net = with_lines(drawn_netlist(laid, kit, checked, sink.markers, library), laid, kit, lines)
    net = replace(
        net,
        texted=frozenset(where_joined(laid, net)),
        named=frozenset(where_named(laid, net)),
        alone=frozenset(sink.alone),
        titles=frozendict(sink.titles),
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
            *terminal_off_page(laid, net),
        ),
        drawings,
    )
