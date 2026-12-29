"""SDP-R2B: a `SYSTEM` document's `keep_units` and `keep_items` name top-level units and items only."""

import pytest
from _model_build_cover import SYSTEM_PAGES
from plant import Plant

from fransys_model.checks.documents import DOCUMENT_KEEP_NOT_TOP_LEVEL, check_documents
from fransys_model.derive.numbering_pins import name_findings
from fransys_model.kernel import SchemaError, make_id
from fransys_model.vocab import AspectNode, CableProductFacet, Document, HarnessFacet, PartCategory, Unit

_SYSTEM, _UNIT = SYSTEM_PAGES, make_id(Unit, ("u",))


def _document(preset=_SYSTEM, location=None, **fields):
    return Document(id=make_id(Document, ("keep",)), key=("keep",), name="keep", pages=preset, location=location, cover="", notes=None, **fields)


@pytest.mark.parametrize(
    ("preset", "subject", "want"),
    [
        (_SYSTEM, {"location": make_id(AspectNode, ("c",))}, "names no location"),
        (_SYSTEM, {"unit": _UNIT}, "names no location"),
        (_SYSTEM, {"unit_name": "x"}, "names no location"),
    ],
)
def test_the_record_refuses_a_keep(preset, subject, want):
    with pytest.raises(SchemaError, match=want):
        _document(preset, keep_units=(_UNIT,), **subject)


def _kept(*keys):
    """The keep findings, as printed, of a document keeping the units and items keyed `keys`."""
    p = Plant()
    p.item("H1", designation="H1", unit=p.unit("U2", tag="U2", parent=p.unit("U1", tag="U1")))
    p.item("K2", designation="K2", parent=p.item("K1", designation="K1"))
    w = p.part("W", category=PartCategory.CABLE)
    p.add(CableProductFacet(id=make_id(CableProductFacet, ("W",)), key=("W",), subject=w, core_colours=(), cross_section_mm2=None, shielded=False))
    p.item("W1", designation="W1", part=w)
    p.add(HarnessFacet(id=make_id(HarnessFacet, ("loom",)), key=("loom",), subject=p.item("loom")))
    ids = {r.key[0]: r.id for r in p.records if r.id.kind in ("unit", "item")}
    p.add(_document(**{f"keep_{kind}s": tuple(ids[k] for k in keys if ids[k].kind == kind) for kind in ("unit", "item")}))
    return [f for f in name_findings(p.model(), check_documents(p.model())) if f.code == DOCUMENT_KEEP_NOT_TOP_LEVEL]


@pytest.mark.parametrize(
    ("key", "want"),
    [
        ("U2", "unit -U2, which sits inside unit -U1"),
        ("H1", "-U1-U2-H1, which sits inside unit -U2"),
        ("K2", "-K2, which sits inside -K1"),
        ("W1", "-W1, which is a cable or harness"),
        ("loom", "harness, which is a cable or harness"),
    ],
)
def test_a_member_below_the_top_level_or_a_cable_or_harness_is_refused(key, want):
    (finding,) = _kept(key)
    assert finding.message == f"A document keeps {want}; keep names top-level units and items only."
    assert finding.fix.startswith("Keep the top-level unit that holds it; a cable or harness follows")


def test_a_top_level_unit_and_item_are_kept():
    assert _kept("U1", "K1") == []
