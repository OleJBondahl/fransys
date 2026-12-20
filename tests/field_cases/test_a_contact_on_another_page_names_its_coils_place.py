"""Field case: a contact drawn on another page than its coil prints where the coil stands, and the coil lists the contact's place.
The bug: the core draws no coil/contact reference, so a reader cannot find the coil from the contact or the contacts from the coil.
Parked by owner R2073 A3 (strict xfail GAP-FLIP-1704, KI-1704 XREF-COIL-CONTACT): the text is `position_at` of the partner's page and cell."""

from _drawn_facts import symbol_subjects
from _drawn_pages import drawn_pages
from test_contacts_of_one_row_print_one_back_reference import _built

from fransys_model.derive import function_placements, position_at
from fransys_model.layout import Page, layout_of
from fransys_model.vocab.tables import functions

_RELAYS = 34  # enough relays to fill page 1, so the poles of K1 stand on page 2


def test_a_contact_on_another_page_prints_the_place_of_its_coil() -> None:
    model = _built(_RELAYS).model
    pages = layout_of(model, Page)
    rows = function_placements(model)
    ids = {f.id.value: f.id for f in functions(model).values()}
    placed = [s for s in symbol_subjects(model) if (s.tag or "").lstrip("-") == "K1"]
    (coil,) = (s for s in placed if s.symbol == "operating-device")
    contacts = [s for s in placed if s.symbol != "operating-device"]
    assert contacts
    assert {c.page for c in contacts} != {coil.page}, "the contacts stand with their coil: the check would pass over nothing"
    for contact in contacts:
        (coil_at,) = rows[ids[coil.owner]]
        (contact_at,) = rows[ids[contact.owner]]
        printed = {t.text for t in drawn_pages(model)[contact.page].texts}
        assert position_at(model, pages[contact.page], pages[coil_at[0]], coil_at[1].column, coil_at[1].row) in printed
        listed = {t.text for t in drawn_pages(model)[coil.page].texts}
        assert position_at(model, pages[coil.page], pages[contact_at[0]], contact_at[1].column, contact_at[1].row) in listed
