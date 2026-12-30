"""Field case: a contact drawn on another page than its coil prints where the coil stands.
The bug: the core drew no coil/contact reference, so a reader could not find the coil from the contact.
A contact off its coil's page prints the coil's place (R6614), as `position_at` gives it; a coil lists no contacts (R6803)."""

import pytest
from _drawn_facts import symbol_subjects
from _drawn_pages import drawn_pages
from test_contacts_of_one_row_print_one_back_reference import _built

from fransys_model.derive import function_placements, position_at
from fransys_model.layout import FrameCell, Page, layout_of
from fransys_model.vocab.tables import functions

_RELAYS = 34  # enough relays to fill page 1, so the poles of K1 stand on page 2


@pytest.mark.rule("REFERENCE-TRUE")
@pytest.mark.parametrize("relays", [pytest.param(_RELAYS, marks=pytest.mark.rule("COIL-CONTACT-MIRROR"), id="COIL-CONTACT-MIRROR")])
def test_a_contact_off_its_coils_page_prints_the_coils_place(relays: int) -> None:
    model = _built(relays).model
    pages = layout_of(model, Page)
    rows = function_placements(model)
    ids = {f.id.value: f.id for f in functions(model).values()}
    placed = [s for s in symbol_subjects(model) if (s.tag or "").lstrip("-") == "K1"]
    (coil,) = (s for s in placed if s.symbol == "operating-device")
    (coil_at,) = rows[ids[coil.owner]]
    off = [s for s in placed if s.page != coil.page]
    assert off, "the contacts stand with their coil: the check would pass over nothing"
    for contact in off:
        printed = {t.text for t in drawn_pages(model)[contact.page].texts}
        assert position_at(model, None, pages[contact.page], pages[coil_at[0]], FrameCell(column=coil_at[1].column, row=coil_at[1].row)) in printed
    # a contact on the coil's own page prints no place of it
    on = {t.text for t in drawn_pages(model)[coil.page].texts}
    assert position_at(model, None, pages[coil.page], pages[coil_at[0]], FrameCell(column=coil_at[1].column, row=coil_at[1].row)) not in on
