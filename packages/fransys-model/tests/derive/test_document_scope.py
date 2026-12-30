"""`document_scope`: one document's selections, against the pdf sites' former choices (RO-1).

EXPECTED is the base probe's output (`claude-tools/ro1_scope_probe.py`, run before the swap) for
a loose plug pair, a cable and a terminal strip: names are authoring
"""

from typing import NamedTuple

import fransys as fr
import pytest
from _factory import built
from _model_build_cover import SYSTEM_PAGES
from document_scope_probe import cases, check, document, document_scope
from fransys.colours import BU

from fransys_model import derive
from fransys_model.derive.bom import TOP_LEVEL

EXPECTED = {
    "loose_design": {
        "system": {
            "unit": None,
            "cables": ("LOOSE/cc",),
            "harnesses": (),
            "bom_scope": "TOP_LEVEL",
            "strips": ("X1",),
            "connector_items": ["LOOSE/PF1", "LOOSE/PF2"],
        },
        "location:location/L0": {
            "unit": None,
            "cables": (),
            "harnesses": (),
            "bom_scope": "location/L0",
            "strips": ("X1",),
            "connector_items": ["LOOSE/PF1", "LOOSE/PF2"],
        },
        "location:group/LOOSE": {
            "unit": None,
            "cables": (),
            "harnesses": (),
            "bom_scope": "group/LOOSE",
            "strips": (),
            "connector_items": ["LOOSE/PF1", "LOOSE/PF2"],
        },
    }
}

BUILT = {"loose_design"}


@pytest.fixture(scope="module")
def models():
    """One design: a loose plug pair with a cable and a wire, and a terminal strip at L0."""
    d = fr.design("demo_parts")
    l0 = d.location("L0", "Workshop")
    with d.group("LOOSE", "Loose"):
        a = d.device("PF1", "DEMO-CONN-2P", location=l0)
        b = d.device("PF2", "DEMO-CONN-2P", location=l0)
        d.cable("CBL", "DEMO-CBL-4G1.5", name="cc", location=l0).core(1, a.x1[1], b.x1[1])
    fr.series(a.x1[2], b.x1[2], wire=(BU, 0.5))
    with d.group("STRIP", "Strip"):
        d.terminal_strip("X1", "DEMO-TB-2.5", 2, location=l0)
    return {"loose_design": built(d).model}


@pytest.mark.parametrize(
    ("model_name", "label", "field_name", "want"),
    [(m, d, f, w) for f in ("unit", "cables", "bom_scope", "strips", "connector_items") for (m, d, w) in cases(EXPECTED, f, BUILT)],
)
def test_the_field_matches_the_old_pdf_selection(models, model_name, label, field_name, want):
    """`DocumentScope.<field>` equals the pdf sites' former selection (RO-1 part A)."""
    check(models, model_name, label, field_name, want)


def test_a_system_document_has_no_unit_and_the_top_level_scope(models):
    model = models["loose_design"]
    scope = document_scope(model, document("s", SYSTEM_PAGES))
    assert scope.unit is None
    assert scope.bom_scope is TOP_LEVEL


def test_a_system_document_leaves_nothing_out(models):
    model = models["loose_design"]
    assert document_scope(model, document("s", SYSTEM_PAGES)).bom_without == ()


class Box(NamedTuple):
    X1: fr.TerminalStrip


@fr.unit("demo-strip-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _box(u):
    strip = u.terminal_strip("X1", "DEMO-TB-2.5", interface=True)
    strip.run("5V", 2, bridged=True)
    return Box(strip)


@pytest.mark.rule("LIST")
@pytest.mark.parametrize("top", [pytest.param("-X9:24V:1", marks=pytest.mark.rule("LIST-COVERS"), id="LIST-COVERS")])
def test_a_system_documents_ring_out_bridges_are_its_own_strips_and_a_units_are_its_own(top):
    d = fr.design("demo_parts")
    d.project(title="P", number="N", customer="C", revision=1, author="A")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    l0 = d.location("L0", "Workshop")
    d.terminal_strip("X9", "DEMO-TB-2.5", location=l0).run("24V", 2, bridged=True)
    d.add(_box, "U1", location=l0)
    subjects = {"system": None, "location": l0, "unit": "demo-strip-box"}
    model = built(d, *(fr.document(name, at, pages=(fr.PageKind.TERMINAL_LIST,)) for name, at in subjects.items())).model
    found = {doc.name: [row.from_ for row in derive.ring_out_rows(model, doc.id)] for doc in derive.document_rows(model)}
    assert found == {"system": [top], "location": [top], "unit": ["-X1:5V:1"]}
