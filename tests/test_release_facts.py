"""R7496: the release listing holds every authored fact a document of the released thing prints."""

import dataclasses
import shutil
from pathlib import Path
from typing import Any, NamedTuple, cast

import demo_parts
import fransys as fr
import pytest
from fransys.colours import BU, RD
from fransys_reports import changes_markdown
from listing_golden_cases import cases

from fransys_model.derive import baseline
from fransys_model.derive.baseline_facts import LISTED_ELSEWHERE_OR_UNPRINTED
from fransys_model.vocab.tables import units

_V24 = Path(__file__).parent / "golden" / "listing_v24"  # the goldens as listing_version 24 stored them
_PAGES = (fr.PageKind.COVER, fr.PageKind.PARTS_LIST)

_MUTATIONS = {  # name: (as released, changed)
    "unit_title": ("Pump box", "Pump cabinet"),
    "unit_number": ("P-101", "P-177"),
    "group_text": ("Supply", "Feeding"),
    "sheet_title": ("Pump control", "Pump steering"),
    "strip_description": ("", "Incoming"),
    "device_description": ("Start", "Start pump"),
    "signal_name": ("Start", "Begin"),
    "routing": (None, "Controller.Pump"),
    "plc_description": (None, "Start request"),
    "scale": ("100", "200"),
    "wire_colour": (BU, RD),
    "project_title": ("Pump station", "Water station"),
    "customer": ("Example Co", "Other Co"),
    "author": ("XX", "QQ"),
    "location_text": ("Pump station", "Pump house"),
    "motor_description": ("Pump motor", "Feed pump motor"),
    "cable_length": (15, 30),
    "core_number": (1, 4),
    "core_end": ("U", "V"),
    "spare": (False, True),
    "cover_text": ("Pump", "Pump, amended cover"),
    "document_notice": ("", "Do not copy"),
}


class _Box(NamedTuple):
    J1: fr.Device
    X1: fr.TerminalStrip


def _build(
    folder: Path, changed: str = "", *, places: tuple[str, ...] = ("U1",), documents: tuple[str, ...] = ("system", "box"), library="demo_parts"
):
    def v(name):
        return _MUTATIONS[name][name in changed.split()]

    @fr.unit(
        "demo-pump-box",
        revision=1,
        interface_version=1,
        date="2026-12-01",
        by="XX",
        text="First issue",
        title=v("unit_title"),
        number=v("unit_number"),
    )
    def box(d):
        with d.group("G1", v("group_text")) as g1:
            x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3, interface=True, description=v("strip_description"))
            psu = d.device("G1", "DEMO-PSU-24")
            d.dc_supply("24V", psu.output)
            s1 = d.device("S1", "DEMO-PB-NO", description=v("device_description"))
            s1.sw.plc(fr.DI, v("signal_name"), routing=v("routing"), description=v("plc_description"))
            a1 = d.device("A1", "DEMO-PLC-DI-16")
            fr.series(getattr(psu.output, "+"), s1.sw, a1.di_1, wire=(v("wire_colour"), 0.5))
            a2 = d.device("A2", "DEMO-PLC-AI-4")
            a2.ai_1.plc(name="Level").scale(fr.elecdef.Unit.PCT, raw=(0, 32767), eng=("0", v("scale")))
            j1 = d.device("J1", "DEMO-CONN-2P", interface=True)
            fr.layout.sheet(g1, title=v("sheet_title"))
        return _Box(j1, x1)

    d = fr.design(library, location="PS")
    d.location("PS", v("location_text"))
    d.project(title=v("project_title"), number="P-100", customer=v("customer"), revision=1, author=v("author"))
    d.revision(1, date="2026-12-01", text="First issue", created="XX")
    u, *_ = [d.add(box, place) for place in places]
    with d.group("G3", "Field"):
        m1 = d.device("M1", "DEMO-MOTOR-4KW", description=v("motor_description"))
        w1 = d.cable("W1", "DEMO-CBL-4G1.5", length_m=v("cable_length"))
        w1.core(v("core_number"), u.X1[1].outer, getattr(m1.motor, v("core_end")))
        if v("spare"):
            w1.spare()
        p1 = d.device("P1", "DEMO-CONN-2P")
        fr.mate(p1.x1, u.J1.x1)
    cover = folder / f"{changed or 'base'}.md"
    cover.write_text(f"# {v('cover_text')}\n", encoding="utf-8")
    declared = {"system": ("pump-station", None), "box": ("pump-box", "demo-pump-box")}
    return fr.build(d, *(fr.document(*declared[n], pages=_PAGES, cover=cover, notice=v("document_notice")) for n in documents))


def _listings(result):
    box = next(i for i, u in units(result.model).items() if u.key == ("U1", "unit"))
    return baseline.listing(result.model, None), baseline.listing(result.model, box)


@pytest.fixture(scope="module")
def released(tmp_path_factory):
    return _listings(_build(tmp_path_factory.mktemp("base")))


@pytest.mark.parametrize("name", _MUTATIONS)
def test_an_authored_change_moves_a_listing(name, released, tmp_path):
    changed = _listings(_build(tmp_path, name))
    assert any(baseline.differing_sections(a, b) for a, b in zip(released, changed, strict=True))


def test_a_printed_fact_beside_another_section_is_listed(released):
    rows = {(r.subject.split()[0], r.field) for listing in released for r in listing.facts}
    assert {("part", "manufacturer"), ("supply", "current"), ("wiring", "rows")} <= rows
    assert not {subject for subject, _ in rows} & {"revision"}  # a release entry is the manifest's to check (R7496)


def test_every_excluded_name_is_a_field_of_its_record():
    for record, names in LISTED_ELSEWHERE_OR_UNPRINTED.items():
        assert names == "*" or set(names.split()) <= {f.name for f in dataclasses.fields(cast("Any", record))}, record.__name__


def test_a_unit_lists_the_same_alone_and_in_a_system_and_only_its_documents_may_be_one_sided(tmp_path):
    _, alone = _listings(_build(tmp_path, "project_title", documents=()))
    _, inside = _listings(_build(tmp_path))
    one_sided = {r.subject for r in set(alone.facts) ^ set(inside.facts)}
    assert one_sided
    assert all(subject.startswith("document ") for subject in one_sided)
    assert baseline.differing_sections(alone, inside) == ()


def test_a_system_over_a_released_unit_without_its_document_or_placed_twice_gives_no_finding(tmp_path):
    fr.release(_build(tmp_path), tmp_path / "releases", unit="demo-pump-box")
    for result in (_build(tmp_path, documents=("system",)), _build(tmp_path, places=("U1", "U2"), documents=("system",))):
        assert fr.verify(result, tmp_path / "releases") == ()


@pytest.mark.parametrize("name", sorted(p.name for p in _V24.glob("*.json") if '"conductors":[{' in p.read_text(encoding="utf-8")))
def test_a_version_24_listing_reports_no_change_but_a_moved_wire(name):
    old, fresh = baseline.loads((_V24 / name).read_text(encoding="utf-8")), baseline.loads(cases()[name])
    assert baseline.differing_sections(old, fresh) == ()
    rows = fresh.conductors
    moved = dataclasses.replace(fresh, conductors=(dataclasses.replace(rows[0], a="-X9:9"), *rows[1:]))
    assert baseline.differing_sections(old, moved) == ("conductors",)


def _amended_library(tmp_path: Path, name: str, old: str, new: str) -> str:
    """A copy of the demo part library, importable as `name`, with `old` in its cable's file as `new`."""
    shutil.copytree(Path(demo_parts.__file__).parent, tmp_path / name, ignore=shutil.ignore_patterns("__pycache__"))
    cable = tmp_path / name / "parts" / "cable-4g1_5.toml"
    cable.write_text(cable.read_text(encoding="utf-8").replace(old, new, 1), encoding="utf-8")
    return name


def _notes(released, changed):
    return [changes_markdown(baseline.diff(a, b)) for a, b in zip(released, changed, strict=True)]


def test_a_change_note_names_no_digest_key_or_heading_facts(released, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    library = _amended_library(tmp_path, "demo_parts_amber", '"BN"', '"BU"')
    system, box = _notes(released, _listings(_build(tmp_path, "cover_text device_description", library=library)))
    assert system == (
        "# P-100: changes from 1.1 to 1.1\n\n## Conductors\n\n"
        "- Changed between `-U1/=G1-X1:1` and `=G3+PS-M1:U`: colour BN → BU.\n\n## Parts\n\n"
        "- Changed `part DEMO-CBL-4G1.5`: core colours BN BK GY GNYE → BU BK GY GNYE.\n\n## Other details\n\n"
        "- Changed `document pump-station`: cover changed."
    )
    assert box == (
        "# demo-pump-box: changes from 1.1 to 1.1\n\n## Other details\n\n"
        "- Changed `=G1-S1`: description Start → Start pump.\n"
        "- Changed `document pump-box`: cover changed."
    )


def test_a_changed_rating_reads_as_its_one_leaf(released, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    library = _amended_library(tmp_path, "demo_parts_750", '"500 V"', '"750 V"')
    note = _notes(released, _listings(_build(tmp_path, library=library)))[0]
    assert note.endswith("## Parts\n\n- Changed `part DEMO-CBL-4G1.5`: rating voltage nom 500 V → 750 V.")


def _housing(contacts: str):
    d = fr.design("demo_parts")
    d.project(title="Fits", number="F-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-01", text="First issue", created="XX")
    d.device("P1", "DEMO-HSG-4F", contacts=contacts)
    return baseline.listing(fr.build(d).model, None)


def test_a_fitted_contact_is_named_by_its_part_number_in_the_listing_and_the_note():
    a, b = _housing("DEMO-CRIMP-F"), _housing("DEMO-CRIMP-M")
    assert [r.value for r in a.facts if r.field == "fits"] == ['{"part":"DEMO-CRIMP-F","pin":null}']
    assert "- Changed `-P1`: fits part DEMO-CRIMP-F → DEMO-CRIMP-M." in changes_markdown(baseline.diff(a, b))


def _supplied(volts: int = 24, names: tuple[str, ...] = ("L1", "L2", "L3")):
    d = fr.design("demo_parts")
    d.project(title="Fed", number="F-2", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-01", text="First issue", created="XX")
    x = d.terminal_strip("X1", "DEMO-TB-2.5", 5)
    d.dc_supply("dc", plus=x[1], minus=x[2], voltage=volts, names=("P", "Z"), rail=fr.L_MINUS)
    d.ac_supply("ac", 230, x[3], x[4], x[5], names=names)
    return baseline.listing(fr.build(d).model, None)


def test_a_supplys_change_says_which_rail_moved_from_which_voltage_or_phase():
    released = _supplied()
    assert "rails" not in changes_markdown(baseline.diff(released, _supplied()))
    higher = changes_markdown(baseline.diff(released, _supplied(48)))
    assert "`supply dc`: rails P (24 V) Z (0 V L-) → P (48 V) Z (0 V L-)." in higher
    turned = changes_markdown(baseline.diff(released, _supplied(names=("L2", "L1", "L3"))))
    assert "rails L1 (230 V 0°) L2 (230 V 120°) L3 (230 V 240°) → L1 (230 V 120°) L2 (230 V 0°) L3 (230 V 240°)." in turned
