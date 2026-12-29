"""Tests: the facade's reads of a model, as derive facts (decision 0221).

One invented plant, frozen once for the module: a cabinet holding a panel, the panel holding a
rail, a sibling unit `other`, a pump and a relay part with a changeover function and pin
"""

import pytest
from _model_build_cover import CABINET_PAGES
from plant import Plant

from fransys_model.derive import (
    changeover_functions,
    document_ids,
    document_stems,
    has_documents,
    has_project,
    is_unit_owned_kind,
    listing_interface,
    listing_revision_text,
    mpn_text,
    part_function_pins,
    part_records,
    record_key_text,
    release_names,
    subject_kind,
    subject_part_mpn,
    unit_chain_below,
    unit_ids,
    unit_key,
    unit_owned_ids,
)
from fransys_model.derive.rows_baseline import BaselineUnit, Listing
from fransys_model.kernel import Id, Model, make_id
from fransys_model.vocab import Document
from fransys_model.vocab.aspects import AspectNode
from fransys_model.vocab.connectivity import Node
from fransys_model.vocab.core import Function, Item, Terminal, Unit
from fransys_model.vocab.enums import FunctionKind, SubjectKind, TerminalBoundary
from fransys_model.vocab.project import Project
from fransys_model.vocab.tables import documents, parts
from fransys_model.vocab.templates import FunctionTemplate, Part, TerminalTemplate

CABINET = make_id(Unit, ("cabinet",))
PANEL = make_id(Unit, ("panel",))
RAIL = make_id(Unit, ("rail",))
OTHER = make_id(Unit, ("other",))
CAB_ITEM = make_id(Item, ("cab_item",))
CAB_FN = make_id(Function, ("cab_item", "cab_fn"))
CAB_PORT = make_id(Terminal, ("cab_item", "cab_fn", "p1"))
PANEL_ITEM = make_id(Item, ("panel_item",))
RAIL_ITEM = make_id(Item, ("rail_item",))
RAIL_FN = make_id(Function, ("rail_item", "rail_fn"))
OTHER_ITEM = make_id(Item, ("other_item",))
PUMP_ITEM = make_id(Item, ("pump",))
PUMP_FN = make_id(Function, ("pump", "pump_fn"))
BARE_FN = make_id(Function, ("bare", "bare_fn"))
RELAY_PART = make_id(Part, ("part-K",))
CABINET_DOC = make_id(Document, ("docs", "cabinet"))
PANEL_DOC = make_id(Document, ("docs", "panel"))
OTHER_DOC = make_id(Document, ("docs", "other"))
NET = make_id(Node, ("n_24v",))


def _template(plant: Plant, name: str, kind: FunctionKind, pins: tuple[str, ...]) -> FunctionTemplate:
    """A function template of the relay part, with one generic pin template per name in `pins`."""
    template = FunctionTemplate(
        id=make_id(FunctionTemplate, ("relay", name)),
        key=("relay", name),
        part=RELAY_PART,
        name=name,
        kind=kind,
    )
    plant.add(template)
    for pin in pins:
        plant.add(
            TerminalTemplate(
                id=make_id(TerminalTemplate, ("relay", name, pin)),
                key=("relay", name, pin),
                function=template.id,
                name=pin,
                boundary=TerminalBoundary.GENERIC,
            )
        )
    return template


def _document(key: tuple[str, str], unit: Id[Unit]) -> Document:
    """A cabinet schematic document about `unit`, with no texts."""
    return Document(
        id=make_id(Document, key),
        key=key,
        name=key[-1],
        pages=CABINET_PAGES,
        location=None,
        cover="",
        notes=None,
        unit=unit,
    )


@pytest.fixture(scope="module")
def model() -> Model:
    """The invented plant of this module, frozen once."""
    plant = Plant()
    cabinet = plant.unit("cabinet", name="cabinet")
    panel = plant.unit("panel", name="panel", parent=cabinet)
    rail = plant.unit("rail", name="rail", parent=panel)
    other = plant.unit("other", name="other")
    for key, unit in (("cab", cabinet), ("panel", panel), ("rail", rail), ("other", other)):
        plant.port(plant.function(plant.item(f"{key}_item", unit=unit), f"{key}_fn"), "p1")
    relay = plant.part("K")
    contact = _template(plant, "3", FunctionKind.CONTACT_CHANGEOVER, ("10", "2"))
    _template(plant, "12", FunctionKind.GENERIC, ("1",))
    relay_item = plant.item("relay", part=relay, unit=cabinet)
    plant.function(relay_item, "relay_co", template=contact.id, kind=FunctionKind.CONTACT_CHANGEOVER)
    pump = plant.part("P")
    plant.function(plant.item("pump", part=pump, unit=cabinet), "pump_fn")
    plant.function(plant.item("bare"), "bare_fn")
    plant.net("n_24v", ())
    plant.add(
        _document(("docs", "cabinet"), cabinet),
        _document(("docs", "panel"), panel),
        _document(("docs", "other"), other),
        Project(
            id=make_id(Project, ("project",)),
            key=("project",),
            title="Invented pump station",
            number="P-0001",
            customer="Example Co",
            revision=1,
            author="Example",
        ),
    )
    return plant.model()


def test_unit_ids_are_the_four_units_sorted(model: Model) -> None:
    """Every unit id, sorted: the four planted units."""
    assert unit_ids(model) == tuple(sorted((CABINET, PANEL, RAIL, OTHER)))


def test_unit_key_is_the_authoring_key(model: Model) -> None:
    """The key of the cabinet unit is its one-part key."""
    assert unit_key(model, CABINET) == ("cabinet",)


@pytest.mark.parametrize(
    ("below", "start", "want"),
    [(CABINET, RAIL, [RAIL, PANEL]), (None, RAIL, [RAIL, PANEL, CABINET]), (RAIL, RAIL, [])],
)
def test_unit_chain_below_ends_before_the_given_unit(model: Model, below, start, want) -> None:
    """The chain stops before the given unit, runs to the top for none, and is empty for the subject itself."""
    assert unit_chain_below(model, below, start) == want


def test_unit_owned_ids_of_the_cabinet_hold_its_subtree_not_a_sibling(model: Model) -> None:
    """The cabinet owns its items, function, port, documents and nested units; not `other`."""
    owned = unit_owned_ids(model, CABINET)
    for kept in (CAB_ITEM, CAB_FN, CAB_PORT, PANEL, RAIL, RAIL_ITEM, RAIL_FN, PUMP_ITEM, PUMP_FN):
        assert kept in owned
    assert CABINET_DOC in owned
    for dropped in (OTHER, OTHER_ITEM, OTHER_DOC):
        assert dropped not in owned


def test_unit_owned_ids_of_a_nested_unit_leave_out_its_parent(model: Model) -> None:
    """The panel owns the rail's subtree and its own document, but not the cabinet's items."""
    owned = unit_owned_ids(model, PANEL)
    assert {PANEL, RAIL, PANEL_ITEM, RAIL_ITEM, PANEL_DOC} <= owned
    assert CAB_ITEM not in owned
    assert CABINET_DOC not in owned


def test_document_ids_are_the_three_planted_documents(model: Model) -> None:
    """Every document id once; the table's order is not the plant's insertion order."""
    assert sorted(document_ids(model)) == sorted((CABINET_DOC, PANEL_DOC, OTHER_DOC))
    assert document_ids(model) == tuple(documents(model))


def test_document_stems_pair_each_document_with_its_name(model: Model) -> None:
    """Each document id with its PDF name less `.pdf`, in the id order given."""
    stems = dict(document_stems(model))
    assert stems == {CABINET_DOC: "cabinet", PANEL_DOC: "panel", OTHER_DOC: "other"}
    assert [one for one, _name in document_stems(model)] == list(document_ids(model))


def test_has_documents_and_has_project_are_true_for_the_plant(model: Model) -> None:
    """The plant holds documents and its one project."""
    assert has_documents(model)
    assert has_project(model)


def test_an_empty_model_has_no_documents_and_no_project() -> None:
    """A model with nothing in it has neither."""
    empty = Plant().model()
    assert not has_documents(empty)
    assert not has_project(empty)


def test_release_names_are_one_per_planted_unit(model: Model) -> None:
    """One release name per planted unit; the table's order is not the insertion order."""
    assert sorted(release_names(model)) == ["cabinet", "other", "panel", "rail"]


@pytest.mark.parametrize(("subject", "want"), [(PUMP_ITEM, "EXAMPLE-P"), (PUMP_FN, "EXAMPLE-P"), (BARE_FN, None)])
def test_subject_part_mpn_of_an_item_and_of_its_function(model: Model, subject, want) -> None:
    """The pump item and its function give the pump's mpn; the bare function's item has no part, so none."""
    assert subject_part_mpn(model, subject) == want


def test_part_records_are_the_plants_parts(model: Model) -> None:
    """The two planted parts, by mpn."""
    assert sorted(mpn_text(part.mpn) for part in part_records(model)) == ["EXAMPLE-K", "EXAMPLE-P"]
    assert part_records(model) == tuple(parts(model).values())


def test_part_function_pins_sort_functions_and_pins_by_marking(model: Model) -> None:
    """Pins `10` and `2` sort as 2 then 10, and functions `3` then `12`."""
    assert part_function_pins(model) == {
        RELAY_PART: [("3", ["2", "10"]), ("12", ["1"])],
    }


def test_changeover_functions_is_the_one_contact_co_template(model: Model) -> None:
    """Only the CONTACT_CHANGEOVER template `3` of the relay part is a changeover function."""
    assert changeover_functions(model) == {(RELAY_PART, "3")}


def test_subject_kind_classifies_each_handle_by_its_id_kind() -> None:
    """`Id.kind` is the kind text; `subject_kind` and `is_unit_owned_kind` classify from it."""
    cases = [
        (make_id(Item, ("i",)), "item", SubjectKind.ITEM, True),
        (make_id(Terminal, ("p",)), "port", SubjectKind.PORT, True),
        (make_id(Function, ("f",)), "function", SubjectKind.FUNCTION, True),
        (make_id(Unit, ("u",)), "unit", SubjectKind.UNIT, True),
        (make_id(AspectNode, ("a",)), "aspect_node", SubjectKind.ASPECT_NODE, False),
        (make_id(Document, ("d",)), "document", SubjectKind.OTHER, True),
        (NET, "net", SubjectKind.OTHER, False),
    ]
    assert [(i.kind, subject_kind(i), is_unit_owned_kind(i)) for i, *_ in cases] == [c[1:] for c in cases]


def test_record_key_text_of_a_net_is_its_key(model: Model) -> None:
    """The net's record key joined with `/`, and a unit's key the same way."""
    assert record_key_text(model, NET) == "n_24v"
    assert record_key_text(model, PANEL) == "panel"


def test_is_unit_owned_kind_is_true_for_an_item_and_false_for_a_net() -> None:
    """An item is owned by a unit; a net is not."""
    assert is_unit_owned_kind(PUMP_ITEM)
    assert not is_unit_owned_kind(NET)


def test_listing_interface_and_revision_text_of_a_listing() -> None:
    """The interface is the unit's text as given; the revision prints as `version.revision`."""
    listing = Listing(
        unit=BaselineUnit(name="cabinet", version=2, revision=10, interface="24 V DC"),
        items=(),
        units=(),
        boundary=(),
        conductors=(),
        mates=(),
        nets=(),
    )
    assert listing_interface(listing) == "24 V DC"
    assert listing_revision_text(listing) == "2.10"


def test_mpn_text_prints_a_missing_mpn_as_nothing() -> None:
    assert (mpn_text(None), mpn_text("EXAMPLE-K")) == ("", "EXAMPLE-K")
