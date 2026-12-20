"""The house text records: one per `settings.toml` table, written once by the facade (SO3), and `FrontPages` (model-0462).

Each is a singleton the facade writes after `freeze()` and before any pass; an input never
authors one and no pass removes it. Derive reads a record through its one accessor in
`derive.facts.house_settings`. A field has no default: a model with no record raises there.
"""

from decimal import Decimal

from fransys_model.kernel import AuthoringKey, Id, Value, record
from fransys_model.vocab.document import Document

__all__ = [
    "FrameForm",
    "FrontPages",
    "HouseProfile",
    "ReferenceText",
    "RevisionForm",
    "RevisionTableForm",
    "StubText",
    "TitleBlockForm",
    "WireLabelText",
    "WiringForm",
    "Words",
]


@record(kind="layout.reference_text", singleton=True)
class ReferenceText:
    """The `[reference]` table: the signs of a printed reference, `p3:B2`."""

    id: Id[ReferenceText]
    key: AuthoringKey
    page_prefix: str
    cell_sep: str
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.frame_form", singleton=True)
class FrameForm:
    """The `[frame]` table: how a frame's rows and columns are named and counted."""

    id: Id[FrameForm]
    key: AuthoringKey
    row_labels: str
    column_labels: str
    row_order: str
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.stub_text", singleton=True)
class StubText:
    """The `[stub]` table: the arrows of a stub and the signs between its far end and ports."""

    id: Id[StubText]
    key: AuthoringKey
    arrow_in: str
    arrow_out: str
    port_sep: str
    port_join: str
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.wire_label_text", singleton=True)
class WireLabelText:
    """The `[wire_label]` table: the sign between a wire label's ends and whether it shows both."""

    id: Id[WireLabelText]
    key: AuthoringKey
    separator: str
    show_ends: bool
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.title_block_form", singleton=True)
class TitleBlockForm:
    """The `[title_block]` table: the cells of the block, the band's height in mm and the capital heights its stack is authored for."""

    id: Id[TitleBlockForm]
    key: AuthoringKey
    fields: tuple[str, ...]
    band_mm: Decimal
    centre_gap_mm: Decimal
    label_height_mm: Decimal
    value_height_mm: Decimal
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.revision_table_form", singleton=True)
class RevisionTableForm:
    """The `[revision_table]` table: the column keys (of `[words]`) and the wrapping width in mm."""

    id: Id[RevisionTableForm]
    key: AuthoringKey
    columns: tuple[str, ...]
    description_mm: Decimal
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.revision_form", singleton=True)
class RevisionForm:
    """The `[revision]` table: the date pattern, whether initials are needed, the printed form."""

    id: Id[RevisionForm]
    key: AuthoringKey
    date_format: str
    initials_required: bool
    format: str
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.words", singleton=True)
class Words:
    """The flat `[words]` table: every printed word of the model's text, by key."""

    id: Id[Words]
    key: AuthoringKey
    words: frozendict[str, str]
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.house_profile", singleton=True)
class HouseProfile:
    """The `[profile]` table: the house numbers of the layout rules, which an authored `Profile` replaces.

    Penalties are unitless; `marker_padding` is the clearance, in `G`, between a cable
    drawing's text and its outline, on every edge (R1032: cables only).
    `cable_end_row` and `cable_box_least` are in `G`: a cable drawing's end-box height (and the band under it)
    and its cable box's least height (R5876); `overview_row_gap` and `overview_track_pitch` are in `G`: the gap between two
    boxes of a diagram column and the pitch between two tracks of a channel; `page_pad` is in `G`: the clear space between a
    diagram page's frame line and its ink.
    """

    id: Id[HouseProfile]
    key: AuthoringKey
    marker_padding: int
    route_turn_penalty: int
    route_crossing_penalty: int
    cable_end_row: int
    cable_box_least: int
    overview_row_gap: int
    overview_track_pitch: int
    page_pad: int
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.wiring_form", singleton=True)
class WiringForm:
    """The `[wiring]` table: the size, in mm2, of a control wire whose call gave none (R4607)."""

    id: Id[WiringForm]
    key: AuthoringKey
    control_size_mm2: Decimal
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.front_pages")
class FrontPages:
    """The pages before the drawings of `document` in its PDF: the front matter's Typst page count and the block diagram sheets.

    One per document, written by the facade before any pass reads a page number (model-0462, model-0463). `count` is
    written before layout; `diagrams` stays `None` until the diagram layout has placed the sheets (R4512).
    """

    id: Id[FrontPages]
    key: AuthoringKey
    document: Id[Document]
    count: int
    diagrams: int | None = None
    ext: frozendict[str, Value] = frozendict()
