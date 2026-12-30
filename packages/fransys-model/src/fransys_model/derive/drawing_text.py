"""Text that layout and render must agree on: one fact, one place (decision model-0032).

See derive-text.md.

The layout engine sizes a marker's box and a cross-reference label from their text; render
must print exactly that text but may not import `fransys_layout`. Pure formatters on
plain values (`position_text`) and a family of readers on a
laid-out model (`marker_text`, `cross_reference_text`) hold that
text so both sides call the same code. `fransys_el` calls the formatters and
keeps no copy; render will call the readers. `port_designation_in` applies
the same location rule to a list's end (`terminal_rows`, `wire_rows` and
`connector_rows` call it).

Not re-exported from `fransys_model.derive`: `fransys-layout`'s import-layering
exception (DESIGN 4, decision layout-0037) is keyed to the qualified module path
`fransys_model.derive.drawing_text`, so every stage imports it directly.
"""

from fransys_model.derive.designation import connector_designation, port_designation, port_marking
from fransys_model.derive.document_sets import own_document, set_context
from fransys_model.derive.document_subject import release_name
from fransys_model.derive.facts.house_settings import revision_form_of, wire_label_text_of, word
from fransys_model.derive.facts.revision_label import revision_label
from fransys_model.derive.frame_position import (
    content_extent,
    partner_position_text,
    position_text,
    row_letter,
)
from fransys_model.derive.instance_tag import instance_name, instance_tags
from fransys_model.derive.location_text import (
    product_location,
    stub_far_end,
)
from fransys_model.derive.marker_targets import more_text
from fransys_model.derive.marker_text import REF_SLOTS, marker_text, reference_slot
from fransys_model.derive.pole_ports import pole_prefix
from fransys_model.derive.reference_heads import heads_group
from fransys_model.derive.stub_text import (
    line_stub_line,
    off_stub_line,
)
from fransys_model.derive.tag_text import (
    external_note,
    is_device_terminal,
    item_tag_text,
    tag_text,
)
from fransys_model.derive.title_block import document_facts
from fransys_model.derive.unit_nodes import own_nodes
from fransys_model.derive.unit_release import unit_release
from fransys_model.derive.wire_ends import ordered_wire_ends
from fransys_model.kernel import Id, Model, SchemaError
from fransys_model.layout import (
    DrawingSet,
    Page,
    PageGroup,
    WireLabelText,
    layout_of,
)
from fransys_model.vocab.tables import conductors
lazy from fransys_model.layout import RevisionForm
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Unit, UnitRelease


def wire_label_text(form: WireLabelText, end_a: str, end_b: str) -> str:
    """The text at both ends of a wire, `-B12:96 -Q11:A1`: the join's one home.

    `form` is the `[wire_label]` record: its separator joins the ends, and `show_ends` false
    prints the first end alone.
    """
    return f"{end_a}{form.separator}{end_b}" if form.show_ends else end_a


def wire_text(model: Model, conductor: Id[Conductor], *, unit: Id[Unit] | None = None) -> str:
    """A WIRE label's text via `wire_label_text`; `unit` makes the ends unit-relative."""
    record = conductors(model)[conductor]
    ends = ordered_wire_ends(model, record.a, record.b)
    return wire_label_text(wire_label_text_of(model), *(port_designation(model, port, unit=unit) for port in ends))


def release_title(form: RevisionForm, release: UnitRelease) -> str:
    """A release as a title block prints it: `"Pump rev 1.1"`.

    The title (else the name) and the revision text: the one home of the text, called by
    `outline_title` and by a finding naming a release.
    """
    return f"{release_name(release)} rev {revision_label(form, release.version, release.revision)}"


def outline_title(model: Model, unit: Id[Unit] | None) -> str:
    """A black box's title: `"<unit label> rev <revision_text>"`, `"Pump rev 1.1"` (model-0066)."""
    if unit is None:
        msg = "an outline title needs a unit"
        raise SchemaError(msg, kind="unit")
    return release_title(revision_form_of(model), unit_release(model, unit))


def frame_title(model: Model, unit: Id[Unit], reading: Id[Unit] | None) -> str:
    """A nested unit's frame title in `reading`'s set: `"-U1-U2  <label> rev <text>"`, its designation as the device tags read it (R2485)."""
    tags = instance_tags(model, unit, reading)
    title = f"{instance_name(tags)}  {outline_title(model, unit)}" if tags else outline_title(model, unit)
    document = own_document(model, unit)  # a frame says where its unit is drawn in full (UNIT-OUTLINE)
    number = "" if document is None else document_facts(model, document)[1]
    return f"{title}, {word(model, 'drawn_in_full_in')} {number}" if number else title


def external_frame_title() -> str:
    """The corner text of every by-others frame: empty by default (R2127); KI-910 adds the consumer's text and the arguments it reads."""
    return ""


def page_title_groups(model: Model, page: Page) -> tuple[PageGroup, ...]:
    """Which of `page.groups` title `page` (model-0097).

    A unit's own groups only, when the page's drawing set has a unit; every group, unfiltered,
    when the set has no unit (a location-subject page). `page_title_forms` calls this, so the
    rule has one home.
    """
    unit = set_context(layout_of(model, DrawingSet)[page.drawing_set])
    if unit is None:
        return page.groups
    own = own_nodes(model, unit)
    return tuple(group for group in page.groups if group.group in own)


__all__ = [
    "REF_SLOTS",
    "connector_designation",
    "content_extent",
    "external_frame_title",
    "external_note",
    "frame_title",
    "heads_group",
    "is_device_terminal",
    "item_tag_text",
    "line_stub_line",
    "marker_text",
    "more_text",
    "off_stub_line",
    "outline_title",
    "page_title_groups",
    "partner_position_text",
    "pole_prefix",
    "port_marking",
    "position_text",
    "product_location",
    "reference_slot",
    "release_title",
    "row_letter",
    "stub_far_end",
    "tag_text",
]
