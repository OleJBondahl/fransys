"""`fr.build(d)` takes a surface `Design`, standing for its parts library and its circuit."""

import fransys as fr
from _factory import built

from fransys_model.vocab import Item


def _design() -> fr.Design:
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Demo cabinet")
    d.device("Q1", "DEMO-MCB-C6")
    return d


def _tags(result: fr.BuildResult) -> list[str | None]:
    return [getattr(r.tag, "text", None) for r in result.model.tables["item"].values() if isinstance(r, Item)]


def test_build_of_a_design_equals_build_of_its_library_and_draft() -> None:
    d = _design()
    assert built(d, fresh=True).model.digest == built(d.library, d.draft()).model.digest


def test_build_of_a_design_holds_its_devices() -> None:
    assert _tags(built(_design())) == ["Q1"]


def test_a_design_mixes_with_plain_drafts() -> None:
    d = _design()
    plain = built(d.library, d.draft(), fr.Draft())
    assert built(d, fr.Draft(), fresh=True).model.digest == plain.model.digest
