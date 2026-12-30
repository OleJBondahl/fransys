"""Pipeline: merge drafts, freeze, run passes, findings policy, the render-once memo."""

import dataclasses
from decimal import Decimal
from functools import partial
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, cast
lazy from collections.abc import Mapping

import fransys_pdf
import fransys_render
from fransys_el import block_wire_findings, cable_text_findings
from fransys_kicad import check as kicad_check
from fransys_parts import library_root
from fransys_parts import lint as parts_lint
from fransys_parts import load as parts_load

from fransys_layout import CableLayout, DiagramLayout, lay_out_cables, lay_out_overview
from fransys_model.derive import (
    ALL_VALIDATORS,
    Reserved,
    allocate_plc,
    assign,
    check_order_hint_cycle,
    check_order_hint_draws_nothing,
    check_unprinted_sets,
    derive_parallel_loops,
    document_sheets_of,
    has_documents,
    mm_per_division,
    numbering_findings,
    refuses,
    release_identity,
    resolve_wire_rows,
    seed_pins,
    unit_ids,
    unit_release,
)
from fransys_model.derive.cable_drawing import named_without_block
from fransys_model.derive.drawing_text import content_extent
from fransys_model.derive.numbering_pins import NumberingPins, name_findings
from fransys_model.derive.order import finding_order_key, findings_in_order
from fransys_model.kernel import (
    Finding,
    Id,
    Severity,
    digest_cached,
    evolve,
    freeze,
    merge,
)
lazy import electrical_symbols
lazy from fransys_layout.drawing import Drawing
lazy from fransys_model.kernel import Draft, Model, Origin
lazy from fransys_model.layout import Page, sheet_format_of
lazy from fransys_model.vocab import Document
lazy from fransys_model.vocab import Unit as ModelUnit

from . import _args, _revision_pins, _subjects
from ._drawing_library import refuse_authored_library, with_drawing_library
from ._finding_text import described, fix_lines
from ._front_pages import with_diagram_count, with_front_count
from ._house import refuse_authored_house, with_house
from ._layout_need import diagram_sheets_of, lay_out_diagrams_if_needed, lay_out_if_needed
from ._out_dir import folders
from ._paper import unsupported_sheet_findings
from ._release_checks import (
    _pin_source,
    _ReleaseTarget,
)
from ._seed_facets import assigned_facets, reserved_facets, tag_facets
from ._settings_library import library_of
from ._times import BuildTimes, Timer
from .errors import FransysError
from .settings import Settings, SettingsError
from .settings import settings as fr_settings

if TYPE_CHECKING:
    from electrical_symbols import Library
    from fransys_model.derive import SheetBackground, SheetKey
    from fransys_model.vocab import UnitRelease


class _SealedFindings(tuple[Finding, ...]):
    """The findings `fr.build` made for one model: the seal of a `BuildResult` (0640), out of its signature."""

    __slots__ = ("__dict__",)
    model: Model


def _sealed(model: Model, findings: tuple[Finding, ...]) -> _SealedFindings:
    """A tuple of `findings` that names `model` in its own `__dict__`, so it pickles like any tuple."""
    sealed = _SealedFindings(findings)
    sealed.model = model
    return sealed


_SEVERITY_RANK = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class BuildResult:
    """A frozen, laid-out model, every finding collected while building it and its `Settings`.

    Only `fr.build` makes one: calling `BuildResult(...)` raises `FransysError`, since a hand-made
    result carries no real findings and would let `fr.write` skip the ERROR policy. Read it and
    annotate with it. The seal binds the very model and findings `fr.build` made, so
    `dataclasses.replace` with a changed `model` or `findings` raises `TypeError` too.
    """

    model: Model
    findings: tuple[Finding, ...]
    settings: Settings = dataclasses.field(default_factory=fr_settings)
    times: BuildTimes = dataclasses.field(default=BuildTimes(), compare=False, repr=False)
    drawings: Mapping[Id[Page], Drawing] = dataclasses.field(default=MappingProxyType({}), compare=False, repr=False)
    page_svgs: Mapping[str, str] = dataclasses.field(default=MappingProxyType({}), compare=False, repr=False)
    library: electrical_symbols.Library = dataclasses.field(compare=False, repr=False)
    diagrams: DiagramLayout = dataclasses.field(default=DiagramLayout(diagrams=(), keys=()), compare=False, repr=False)
    # each later document that shows a page draws it with its own numbers; `drawings` holds the first one's
    later_drawings: Mapping[tuple[Id[Document], Id[Page]], Drawing] = dataclasses.field(default=MappingProxyType({}), compare=False, repr=False)

    def __post_init__(self) -> None:
        """Refuse a result `fr.build` did not make (0640)."""
        if not isinstance(self.findings, _SealedFindings) or self.findings.model is not self.model:
            msg = "BuildResult is made by fr.build only: call fr.build(...) with your drafts and read its result."
            raise FransysError(msg)


class BuildFailedError(FransysError):
    """Raised by `write` or `release` when their own findings hold an `ERROR`.

    No escape hatch: there is no `allow_errors`, `force` or `draft` parameter anywhere in
    this package, and none will be added. `findings` holds every `ERROR` of the run that
    raised, each with its own `fix` template: tests read `exc.findings`, not the message. The
    message is each finding, then its printed fix (`<subject>` and `<other>` filled) and its
    code's findings-row URL.
    `findings` hold raw messages: the text describes each once, under one `CODE (severity):`
    head with its subjects.
    """

    def __init__(self, findings: tuple[Finding, ...], *, model: Model) -> None:
        """Store every `ERROR` finding of the run that raised, in `check`'s order."""
        self.findings = findings
        text = ("\n".join([described(f, model), *fix_lines(f, model)]) for f in findings)
        super().__init__("\n".join(text))


def parts(*packages: str) -> Draft:
    """Detail: load part libraries by import name and merge them into one `Draft`.

    For a draft that holds only parts, to merge beside other drafts. Try `fr.design(...)` first:
    it loads its libraries itself.

    Each name is an installed part-data package, loaded through `fransys_parts.load`. Zero
    names give an empty Draft. Pass the result to `build` beside other drafts.

    Does not build, lint or freeze; does not accept a folder path (use an import name).
    """
    return merge(*(parts_load(package) for package in packages))


def lint(*libraries: str) -> tuple[Finding, ...]:
    """Read: lint part libraries by import name and return their findings.

    Each root resolves as in `parts`; findings come library by library, in the order given, with
    the part file and line already in the message. Zero libraries give `()`.

    Does not build a model, load a library into a Draft or raise on findings.
    """
    findings: list[Finding] = []
    for library in libraries:
        with library_root(library) as root:
            findings.extend(parts_lint(root))
    return tuple(findings)


def _unit_sources(model: Model, releases: Path) -> dict[Id[ModelUnit], tuple[Path, NumberingPins]]:
    """Each unit instance's pin source (`_pin_source`), for those that have one."""
    found: dict[Id[ModelUnit], tuple[Path, NumberingPins]] = {}
    for unit in unit_ids(model):
        target = _ReleaseTarget(identity=release_identity(model, unit), path=Path())
        if (source := _pin_source(target, releases)) is not None:
            found[unit] = source
    return found


def _seed_designation_pins(model: Model, sources: dict[Id[ModelUnit], tuple[Path, NumberingPins]]) -> Model:
    """Seed assigned and reserved designation facets from pin sources, before numbering.

    Retired, gone or moved pins are reserved once per release (instances share a source), so no number is reused; an item
    outside the unit or already tagged is skipped. `build` passes no sources without `releases=`.
    """
    new_facets: list[Any] = []
    origins: dict[Id[Any], Origin] = {}
    seeded_releases: set[Id[UnitRelease]] = set()
    for unit, (_folder, source_pins) in sources.items():
        seeded = seed_pins(model, unit, source_pins)
        new_facets.extend(assigned_facets(model, seeded.assigned, origins))
        new_facets.extend(tag_facets(model, seeded.tags, origins))
        release_record = unit_release(model, unit)
        if release_record.id not in seeded_releases:
            seeded_releases.add(release_record.id)
            new_facets.extend(reserved_facets(model, release_record, seeded.reserved, origins))
    if not new_facets:
        return model
    evolved = evolve(model, put=new_facets, origin=origins[new_facets[0].id])
    merged_origins = frozendict({**evolved.origins, **origins})
    return dataclasses.replace(evolved, origins=merged_origins)


def build(*drafts: Draft | _args.Design, releases: Path | None = None, settings: Settings | None = None) -> BuildResult:
    """Output: merge, freeze and lay out drafts or a `Design` into a `BuildResult`.

    Runs PLC allocation, numbering, every validator and layout, collecting each pass's findings.
    The schematic lays out only when no `ERROR` was found and a `Document` keeps a SCHEMATIC
    page; a symbol with no port for a model port becomes one `SYMBOL_TERMINAL_MISSING` `ERROR`. `releases` seeds
    numbering pins from that release root; `None` numbers freely. `settings` is `fr.settings(...)`;
    `None` takes our defaults. Raises `FreezeError` on a structural problem in the merged draft.

    Does not write files, run `check` or raise on findings; does not seed pins when `releases`
    is `None`.
    """
    folders(releases=releases)
    timer = Timer()
    chosen = _chosen(settings)
    library = library_of(chosen)
    model = timer.run("merge and freeze", _frozen, drafts, chosen, library)
    model, reserved, sources = timer.run("numbering", _assigned, model, releases)
    model, loop_findings = timer.run("parallel loops", derive_parallel_loops, model)
    model, row_findings = timer.run("wire rows", resolve_wire_rows, model)
    row_findings = loop_findings + row_findings
    model, plc_findings = timer.run("PLC allocation", allocate_plc, model)
    number_findings = timer.run("numbering findings", _numbering_findings, model, reserved, sources)
    found = timer.run(
        "validators",
        _validated,
        model,
        (*unsupported_sheet_findings(model, chosen), *row_findings, *plc_findings, *number_findings),
    )
    if refuses(found) or not has_documents(model):
        findings = _by_code_in_reader_order(found, model)
        return BuildResult(
            model=model,
            findings=_sealed(model, findings),
            settings=chosen,
            times=timer.times(),
            library=library,
        )
    return _with_layout(timer, model, library, chosen, found)


def _chosen(settings: object) -> Settings:
    """`settings`, or our defaults for `None`; anything else is refused."""
    chosen = fr_settings() if settings is None else settings
    if not isinstance(chosen, Settings):
        msg = f"fr.build(settings=) takes what fr.settings(...) returns, got {type(chosen).__name__}"
        raise SettingsError(msg)
    return chosen


def _with_layout(timer: Timer, model: Model, library: Library, chosen: Settings, found: tuple[Finding, ...]) -> BuildResult:
    """Output: the build's layout steps and the sealed `BuildResult` of a model that may lay out."""
    model, front_counts = timer.run("front pages", with_front_count, model, library, chosen)
    placed = timer.run("diagram layout", lay_out_diagrams_if_needed, model, library)
    model = timer.run("diagram count", with_diagram_count, model, front_counts, diagram_sheets_of(placed[0]))
    (model, layout_findings, drawn, svgs, later), diagrams = timer.run("schematic layout", lay_out_if_needed, model, library, chosen.layout, placed)
    findings = _by_code_in_reader_order((*found, *layout_findings, *check_unprinted_sets(model)), model)
    return BuildResult(
        model=model,
        findings=_sealed(model, findings),
        settings=chosen,
        times=timer.times(),
        drawings=MappingProxyType(dict(drawn)),
        page_svgs=MappingProxyType(dict(svgs)),
        later_drawings=MappingProxyType(dict(later)),
        library=library,
        diagrams=diagrams,
    )


def _frozen(drafts: tuple[Draft | _args.Design, ...], settings: Settings, library: Library) -> Model:
    """The drafts merged and frozen, with the build's drawing library and paper records."""
    merged = merge(*_args.drafts_of(drafts))
    refuse_authored_library(merged)
    refuse_authored_house(merged)
    return with_drawing_library(with_house(freeze(merged), settings), library)


def _assigned(model: Model, releases: Path | None) -> tuple[Model, Reserved, dict[Id[ModelUnit], tuple[Path, NumberingPins]]]:
    """`model` with pins seeded from `releases` and designations assigned; the reserved texts and pin sources travel on."""
    sources = {} if releases is None else _unit_sources(model, releases)
    model, reserved = assign(_seed_designation_pins(model, sources))
    if unshown := named_without_block(model):
        msg = f"covers= finds no wire to show for {', '.join(unshown)}: name a cable or harness with a wire, and a cable in a harness only through it"
        raise FransysError(msg)
    return model, reserved, sources


def _numbering_findings(model: Model, reserved: Reserved, sources: dict[Id[ModelUnit], tuple[Path, NumberingPins]]) -> tuple[Finding, ...]:
    """The numbering findings of the assigned `model`, and the new-revision pin findings."""
    return (*numbering_findings(model, reserved), *_revision_pins.new_findings(model, sources))


def _validated(model: Model, earlier: tuple[Finding, ...]) -> tuple[Finding, ...]:
    """`earlier` and every validator's findings, each named."""
    found = [finding for validator in ALL_VALIDATORS for finding in validator(model)]
    found.extend(check_order_hint_cycle(model))
    found.extend(check_order_hint_draws_nothing(model))
    return name_findings(model, (*earlier, *found))


def _by_code_in_reader_order(findings: tuple[Finding, ...], model: Model) -> tuple[Finding, ...]:
    """Each code keeps its first place; its findings list by `finding_order_key` (decision 0135)."""
    by_code: dict[str, list[Finding]] = {}
    for finding in findings:
        by_code.setdefault(finding.code, []).append(finding)
    return tuple(finding for group in by_code.values() for finding in findings_in_order(model, group))


def _ordered(findings: tuple[Finding, ...], model: Model) -> list[tuple[str, Finding]]:
    """Each finding with its described text, in the reader's order: severity, code, subject, text."""
    pairs = [(described(finding, model), finding) for finding in findings]
    return sorted(pairs, key=lambda p: (_SEVERITY_RANK[p[1].severity], p[1].code, finding_order_key(model, p[1]), p[0], p[1].subjects))


def _resolved(findings: tuple[Finding, ...], model: Model) -> tuple[Finding, ...]:
    return tuple(dataclasses.replace(finding, message=text) for text, finding in _ordered(findings, model))


def _raw_ordered(findings: tuple[Finding, ...], model: Model) -> tuple[Finding, ...]:
    """`_resolved`'s order with each message left raw, for `BuildFailedError`, which describes once."""
    return tuple(finding for _, finding in _ordered(findings, model))


@dataclasses.dataclass(frozen=True, slots=True)
class _Drawn:
    """A model with the page `drawings` its build kept: what `digest_cached` keys by the digest.

    The key names the drawings too: one model drawn with other drawings is another result. The
    cache entry keeps `drawings` alive, so its `id` is not reused while the entry stands.
    """

    model: Model
    drawings: Mapping[Id[Page], Drawing]
    diagrams: DiagramLayout
    library: Library
    page_svgs: Mapping[str, str]
    pdf: Mapping[str, object] = dataclasses.field(default_factory=lambda: fr_settings().pdf)
    later: Mapping[tuple[Id[Document], Id[Page]], Drawing] = dataclasses.field(default_factory=dict)

    @property
    def digest(self) -> str:
        return f"{self.model.digest}/{id(self.drawings)}/{id(self.diagrams)}/{id(self.pdf)}"


@dataclasses.dataclass(frozen=True, slots=True)
class _Read:
    """A model with the library its engine reads: `digest_cached` keys by the digest and the library's identity."""

    model: Model
    library: Library
    pdf: Mapping[str, object] = dataclasses.field(default_factory=lambda: fr_settings().pdf)  # for the cable engine's room

    @property
    def digest(self) -> str:
        return f"{self.model.digest}/{id(self.library)}/{id(self.pdf)}"


def _cable_room(model: Model, pdf: Mapping[str, float]) -> int:
    """The width in G a cable block may fill on a page body of the build's default sheet."""
    sheet = sheet_format_of(model, None)
    width = fransys_pdf.body_size_mm((sheet.content_width_mm, sheet.content_height_mm), pdf)[0]
    return content_extent(Decimal(str(width)), mm_per_division(model, sheet))


def _lay_cables(read: _Read) -> tuple[CableLayout, tuple[Finding, ...]]:
    return lay_out_cables(read.model, read.library, _cable_room(read.model, cast("Mapping[str, float]", read.pdf)))


def _draw_svgs(drawn: _Drawn) -> dict[str, str]:
    """Page key to SVG text of the build's core pages, cable blocks and sheets.

    A cable block is keyed by `cable_block_key`, a schematic page by its page id.
    Built once per write/check, reused by `_check`, `_write_intermediates`, `_exports`.
    """
    model, ink = drawn.model, cast("str", fr_settings().look["ink"])
    return {
        **drawn.page_svgs,
        **fransys_render.cable_blocks(model, _cables(_Read(model, drawn.library, drawn.pdf))[0], drawn.library, ink=ink),
        **fransys_render.diagram_sheets(model, drawn.library, drawn.diagrams, ink=ink),
    }


# The last model's drawing only (decision 0054): memory stays flat on a big system, and every
# caller of `_svgs` below (`_check`, `write`, `release`) redraws only when the digest changes,
# not on every call. `kernel.digest_cached`, the one per-digest cache every derived result of a
# `Model` uses (model-0067) -- no second cache is written here. `maxsize=1` picks the memo apart
# from `digest_cached`'s other callers (`physical_nets` and friends), which keep
# `DIGEST_CACHE_SIZE` results: those are read many times per build across many models in one
# process (a test suite's many fixtures); `_svgs` is read at most three times (`check`, `write`,
# `release`) for the one model a caller is working on right now, so the last result is enough,
# and it is the cheapest bound this repo's biggest systems allow (WHERE's research file).
_svgs_cache = digest_cached(1)(_draw_svgs)


# The overview engine's one pure call, shared by `check` (its findings) and `write` (the page's
# layout), as `_svgs` is (OVERVIEW O25). `build` never runs it: no document, no layout.
_overview = digest_cached(1)(lambda read: lay_out_overview(read.model, read.library))


# The cable engine's one pure call, shared by `_draw_svgs` and `check` (its block sizes), as
# `_overview` is (layout-0408).
_cables = digest_cached(1)(_lay_cables)


def _draw_sheets(drawn: _Drawn) -> frozendict[SheetKey, SheetBackground]:
    """`fransys_render.sheets` of the model's `document_sheets_of`, in the build's library."""
    return fransys_render.sheets(document_sheets_of(drawn.model, diagram_sheets_of(drawn.diagrams)), drawn.library)


_sheets = digest_cached(1)(_draw_sheets)


def _svgs(drawn: _Drawn) -> dict[str, str]:
    """`_draw_svgs(model)` memoised on `model.digest`, last model only (decision 0054); fresh dict.

    `check`, `write` and `release` are its only callers and treat the dict as read-only;
    the copy keeps that safe by contract.
    """
    return dict(_svgs_cache(drawn))


def _cable_sizes(model: Model, library: Library, pdf: Mapping[str, object]) -> dict[str, tuple[int, int]]:
    """Each laid-out cable block's `(width, height)` in G, for the pdf check."""
    return {key: (b.width, b.height) for key, b in _cables(_Read(model, library, pdf))[0].blocks.items()}


def _laid_out(result: BuildResult) -> bool:
    """True when the build laid out: no `ERROR`, or a layout `ERROR` in some set while other sets drew (KI-779, R1978)."""
    return not refuses(result.findings) or bool(result.drawings)


def _result_svgs(result: BuildResult) -> dict[str, str]:
    """The drawing of a laid-out `result` (a `Document`, and the sets that laid out); `{}` otherwise."""
    laid_out = _laid_out(result) and has_documents(result.model)
    drawn = _Drawn(result.model, result.drawings, result.diagrams, result.library, result.page_svgs, result.settings.pdf, result.later_drawings)
    return _svgs(drawn) if laid_out else {}


def _raw_findings(result: BuildResult, svgs: dict[str, str]) -> tuple[Finding, ...]:
    """Every finding of a build before `describe`.

    `describe` embeds `file:line (key)`, not reproducible across checkouts, so `release`'s manifest
    reads each WARNING's raw `message` from here.
    """
    model = result.model
    raw = list(result.findings)
    for board in _subjects.boards(model):
        raw.extend(kicad_check(model, board))
    laid_out = _laid_out(result)
    if laid_out:
        raw.extend(_overview(_Read(model, result.library))[1])
    if laid_out and has_documents(model):
        sheets = diagram_sheets_of(result.diagrams)
        raw.extend(
            fransys_pdf.check(
                model,
                svgs,
                diagrams=sheets,
                laid=_cable_sizes(model, result.library, result.settings.pdf),
                pdf=cast("Mapping[str, float]", result.settings.pdf),
                wrap=partial(fransys_render.wrapped_lines, font=result.library.font, bold=True),
            )
        )
        raw.extend(fransys_render.sheet_check(model, document_sheets_of(model, sheets), result.library))
        cables, unplaced = _cables(_Read(model, result.library, result.settings.pdf))
        raw.extend((*unplaced, *block_wire_findings(model, cables), *cable_text_findings(model, cables)))
    return tuple(raw)


def _check(result: BuildResult, svgs: dict[str, str]) -> tuple[Finding, ...]:
    return _resolved(_raw_findings(result, svgs), result.model)


def check(result: BuildResult) -> tuple[Finding, ...]:
    """Output: collect every finding about a built model.

    They are `build`'s, plus the KiCad, PDF and render checks.

    Findings come back ordered `ERROR`, `WARNING`, `INFO`, then by `(code, subjects, message)`,
    each message already run through `describe` so subjects read `file:line (key)`. The PDF and
    render checks run only on a laid-out model (no `ERROR`, at least one `Document`); the KiCad
    check always runs.

    Does not raise on findings, write files or draw a page for a model that was never laid out.
    """
    return _check(result, _result_svgs(result))
