"""F7: `document`'s subject resolution, cover/notes handling, and key-from-stem dedup/clash."""

import re

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES, subject_name
from fransys._subjects import unit_of
from fransys.errors import FransysError
from fransys_author.design import Design

from fransys_model.kernel import Id, merge
from fransys_model.vocab import Document as ModelDocument


@pytest.fixture
def parts():
    return fr.parts("demo_parts")


@pytest.fixture
def design(parts):
    return Design(parts)


def _cover(tmp_path, name="cabinet.md", text="# Demo\n"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def _only_record(draft) -> ModelDocument:
    (record,) = draft.records()
    assert isinstance(record, ModelDocument)
    return record


def test_location_handle_fills_location(design, tmp_path):
    c1 = design.location("C1", "Demo cabinet")
    draft = fr.document("c1", c1, pages=CABINET_PAGES, cover=_cover(tmp_path))
    record = _only_record(draft)
    assert record.location == c1.id


def test_aspect_node_id_subject_fills_location(tmp_path):
    subject = Id(kind="aspect_node", value="demo")
    draft = fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=_cover(tmp_path))
    assert _only_record(draft).location == subject


@pytest.mark.parametrize("subject", [Id(kind="item", value="demo"), Id(kind="part", value="demo")])
def test_an_item_or_other_id_subject_raises_type_error(subject, tmp_path):
    with pytest.raises(TypeError, match=subject.kind):
        fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=_cover(tmp_path))


def test_a_wrong_id_subject_names_its_kind_in_words(tmp_path):
    expected = "a document subject id must be an aspect_node or a unit id, not a 'net' id"
    with pytest.raises(TypeError) as err:
        fr.document(subject_name(Id(kind="net", value="demo")), Id(kind="net", value="demo"), pages=CABINET_PAGES, cover=_cover(tmp_path))
    assert str(err.value) == expected


def test_unit_of_names_a_wrong_id_kind_in_words():
    with pytest.raises(FransysError) as err:
        unit_of(Id(kind="net", value="demo"), "the argument", "a unit")
    assert str(err.value) == "the argument must be a unit id, not a 'net' id"


def test_an_item_handle_subject_raises_type_error(design, tmp_path):
    item = design.item(None, designation="WH1")
    with pytest.raises(TypeError, match="Item"):
        fr.document("item", item, pages=CABINET_PAGES, cover=_cover(tmp_path))


def test_name_subject_fills_unit_name(tmp_path):
    draft = fr.document("relay-board", "relay-board", pages=CABINET_PAGES, cover=_cover(tmp_path))
    record = _only_record(draft)
    assert record.unit_name == "relay-board"
    assert record.unit is None
    assert record.location is None


def test_two_names_get_distinct_keys(tmp_path):
    first = fr.document("relay-board", "relay-board", pages=CABINET_PAGES, cover=_cover(tmp_path, name="a.md"))
    second = fr.document("power-board", "power-board", pages=CABINET_PAGES, cover=_cover(tmp_path, name="b.md"))
    assert _only_record(first).key != _only_record(second).key


def test_a_name_and_a_scope_get_distinct_keys(design, tmp_path):
    c1 = design.location("C1", "Demo cabinet")
    name_doc = fr.document("relay-board", "relay-board", pages=CABINET_PAGES, cover=_cover(tmp_path, name="a.md"))
    scope_doc = fr.document("c1", c1, pages=CABINET_PAGES, cover=_cover(tmp_path, name="b.md"))
    assert _only_record(name_doc).key != _only_record(scope_doc).key


def test_a_name_and_a_unit_id_with_one_stem_merge(tmp_path):
    cover = _cover(tmp_path)
    name_doc = fr.document("relay-board", "relay-board", pages=CABINET_PAGES, cover=cover)
    unit_doc = fr.document(subject_name(Id(kind="unit", value="demo")), Id(kind="unit", value="demo"), pages=CABINET_PAGES, cover=cover)
    assert _only_record(name_doc).key != _only_record(unit_doc).key
    merge(name_doc, unit_doc)


def test_a_group_handle_raises_type_error(design, tmp_path):
    group = design.group("SUP", "Supply")
    with pytest.raises(TypeError, match="Group"):
        fr.document("group", group, pages=CABINET_PAGES, cover=_cover(tmp_path))


def test_missing_cover_names_the_path(tmp_path):
    cover = tmp_path / "does-not-exist.md"
    subject = Id(kind="aspect_node", value="demo")
    with pytest.raises(FileNotFoundError, match=re.escape(cover.name)):
        fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=cover)


@pytest.mark.rule("LIST")
@pytest.mark.parametrize("text", [pytest.param("notes text", marks=pytest.mark.rule("NOTES-PAGE"), id="NOTES-PAGE")])
def test_notes_file_present_is_read(tmp_path, text):
    cover = _cover(tmp_path)
    (tmp_path / "cabinet.notes.md").write_text(text, encoding="utf-8")
    subject = Id(kind="aspect_node", value="demo")
    draft = fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=cover)
    record = _only_record(draft)
    assert record.notes == text


def test_notes_file_and_logo_absent_are_none(tmp_path):
    cover = _cover(tmp_path)
    subject = Id(kind="aspect_node", value="demo")
    draft = fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=cover)
    record = _only_record(draft)
    assert record.notes is None
    assert record.logo is None


def test_logo_file_present_is_read(tmp_path):
    cover = _cover(tmp_path)
    logo = tmp_path / "logo.svg"
    logo.write_text("<svg></svg>", encoding="utf-8")
    subject = Id(kind="aspect_node", value="demo")
    draft = fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=cover, logo=logo)
    record = _only_record(draft)
    assert record.logo == "<svg></svg>"


def test_missing_logo_names_the_path(tmp_path):
    cover = _cover(tmp_path)
    logo = tmp_path / "does-not-exist.svg"
    subject = Id(kind="aspect_node", value="demo")
    with pytest.raises(FileNotFoundError, match=re.escape(logo.name)):
        fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=cover, logo=logo)


def test_every_page_kind_writes(parts, design, tmp_path) -> None:
    design.project(title="Demo", number="DEMO-1", customer="Demo Co", revision=1, author="d")
    design.revision(1, date="2026-09-22", text="First issue", created="XX")
    design.item("DEMO-CONN-2P", designation="X1", at=design.location("C1", "Demo cabinet"), group=design.group("SUP", "Supply"))
    document = fr.document("a", None, pages=tuple(fr.PageKind), cover=_cover(tmp_path))
    fr.write(fr.build(parts, design.draft(), document), tmp_path / "out")
    assert list((tmp_path / "out").rglob("a.pdf"))


def test_the_key_and_the_record_hold_the_declared_name(tmp_path):
    record = _only_record(fr.document("panel", "a", pages=CABINET_PAGES, cover=_cover(tmp_path, name="my-cover.md")))
    assert (record.name, record.key) == ("panel", ("document", "panel"))


def test_two_equal_declarations_dedupe(tmp_path):
    cover = _cover(tmp_path)
    first = fr.document("a", "a", pages=CABINET_PAGES, cover=cover)
    second = fr.document("a", "a", pages=CABINET_PAGES, cover=cover)
    assert len(merge(first, second).records()) == 1


def test_two_documents_with_one_name_and_different_content_are_refused(tmp_path):
    cover = _cover(tmp_path)
    first = fr.document("a", "a", pages=CABINET_PAGES, cover=cover)
    second = fr.document("a", "b", pages=CABINET_PAGES, cover=cover)
    with pytest.raises(fr.MergeConflictError):
        merge(first, second)


@pytest.mark.parametrize(
    ("name", "covers", "pages", "message"),
    [
        ("", "a", CABINET_PAGES, "a document name is a non-empty str"),
        ("a", ("a", "b"), CABINET_PAGES, "a document subject must be"),
        ("a", "a", CABINET_PAGES, "needs cover="),
        ("a", "a", (fr.PageKind.SCHEMATIC,), "cover= needs PageKind.COVER in pages"),
    ],
    ids=["empty-name", "tuple-covers", "cover-page-without-cover", "cover-without-cover-page"],
)
def test_a_bad_declaration_is_refused(tmp_path, name, covers, pages, message) -> None:
    cover = None if message == "needs cover=" else _cover(tmp_path)
    with pytest.raises(FransysError, match=message):
        fr.document(name, covers, pages=pages, cover=cover)


def test_notice_defaults_to_empty_and_is_stored(tmp_path):
    cover = _cover(tmp_path)
    subject = Id(kind="aspect_node", value="demo")
    plain = _only_record(fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=cover))
    noted = _only_record(fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=cover, notice="(c) Demo AS"))
    assert (plain.notice, noted.notice) == ("", "(c) Demo AS")
