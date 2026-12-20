"""Tests: validator messages name things by `ref(...)`, never by authoring key (overview-0003)."""

from plant import Plant

from fransys_model.checks.revisions import (
    REVISION_INITIALS_MISSING,
    check_revisions,
)
from fransys_model.kernel import make_id
from fransys_model.vocab.revision import Revision


def test_a_revision_without_initials_names_itself_as_it_prints() -> None:
    plant = Plant()
    key = ("rev-key", "revision", "7")
    plant.add(
        Revision(
            id=make_id(Revision, key),
            key=key,
            release=None,
            version=2,
            revision=7,
            date="2026-01-01",
            text="Invented",
            created="",
        )
    )
    (finding,) = [f for f in check_revisions(plant.model()) if f.code == REVISION_INITIALS_MISSING]
    assert finding.message == "revision 2.7 has no created initials"
    assert "rev-key" not in finding.message
