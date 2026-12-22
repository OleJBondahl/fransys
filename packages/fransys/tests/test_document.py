"""F7: `document`'s subject resolution, cover/notes handling, and key-from-stem dedup/clash."""

import re

import fransys as fr
import pytest
from fransys._subjects import unit_of
from fransys.errors import FransysError
from fransys_author.design import Design

from fransys_model.kernel import Id, merge
from fransys_model.vocab import Document as ModelDocument
from fransys_model.vocab import DocumentPreset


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
    draft = fr.document(DocumentPreset.CABINET_SCHEMATIC, c1, cover=_cover(tmp_path))
    record = _only_record(draft)
    assert record.location == c1.id


def test_aspect_node_id_subject_fills_location(tmp_path):
    subject = Id(kind="aspect_node", value="demo")
    draft = fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=_cover(tmp_path))
    assert _only_record(draft).location == subject


@pytest.mark.parametrize("subject", [Id(kind="item", value="demo"), Id(kind="part", value="demo")])
def test_an_item_or_other_id_subject_raises_type_error(subject, tmp_path):
    with pytest.raises(TypeError, match=subject.kind):
        fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=_cover(tmp_path))


def test_a_wrong_id_subject_names_its_kind_in_words(tmp_path):
    expected = "a document subject id must be an aspect_node or a unit id, not a 'net' id"
    with pytest.raises(TypeError) as err:
        fr.document(DocumentPreset.CABINET_SCHEMATIC, Id(kind="net", value="demo"), cover=_cover(tmp_path))
    assert str(err.value) == expected


def test_unit_of_names_a_wrong_id_kind_in_words():
    with pytest.raises(FransysError) as err:
        unit_of(Id(kind="net", value="demo"), "the argument", "a unit")
    assert str(err.value) == "the argument must be a unit id, not a 'net' id"


def test_an_item_handle_subject_raises_type_error(design, tmp_path):
    item = design.item(None, designation="WH1")
    with pytest.raises(TypeError, match="Item"):
        fr.document(DocumentPreset.CABINET_SCHEMATIC, item, cover=_cover(tmp_path))


def test_name_subject_fills_unit_name(tmp_path):
    draft = fr.document(DocumentPreset.CABINET_SCHEMATIC, "relay-board", cover=_cover(tmp_path))
    record = _only_record(draft)
    assert record.unit_name == "relay-board"
    assert record.unit is None
    assert record.location is None


def test_two_names_get_distinct_keys(tmp_path):
    first = fr.document(DocumentPreset.CABINET_SCHEMATIC, "relay-board", cover=_cover(tmp_path, name="a.md"))
    second = fr.document(DocumentPreset.CABINET_SCHEMATIC, "power-board", cover=_cover(tmp_path, name="b.md"))
    assert _only_record(first).key != _only_record(second).key


def test_a_name_and_a_scope_get_distinct_keys(design, tmp_path):
    c1 = design.location("C1", "Demo cabinet")
    name_doc = fr.document(DocumentPreset.CABINET_SCHEMATIC, "relay-board", cover=_cover(tmp_path, name="a.md"))
    scope_doc = fr.document(DocumentPreset.CABINET_SCHEMATIC, c1, cover=_cover(tmp_path, name="b.md"))
    assert _only_record(name_doc).key != _only_record(scope_doc).key


def test_a_name_and_a_unit_id_with_one_stem_merge(tmp_path):
    cover = _cover(tmp_path)
    name_doc = fr.document(DocumentPreset.CABINET_SCHEMATIC, "relay-board", cover=cover)
    unit_doc = fr.document(DocumentPreset.CABINET_SCHEMATIC, Id(kind="unit", value="demo"), cover=cover)
    assert _only_record(name_doc).key != _only_record(unit_doc).key
    merge(name_doc, unit_doc)


def test_a_group_handle_raises_type_error(design, tmp_path):
    group = design.group("SUP", "Supply")
    with pytest.raises(TypeError, match="Group"):
        fr.document(DocumentPreset.CABINET_SCHEMATIC, group, cover=_cover(tmp_path))


def test_missing_cover_names_the_path(tmp_path):
    cover = tmp_path / "does-not-exist.md"
    subject = Id(kind="aspect_node", value="demo")
    with pytest.raises(FileNotFoundError, match=re.escape(cover.name)):
        fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover)


@pytest.mark.rule("G13-LISTS-AND-VIEWS")
@pytest.mark.parametrize("text", [pytest.param("notes text", marks=pytest.mark.rule("NOTES-PAGE"), id="NOTES-PAGE")])
def test_notes_file_present_is_read(tmp_path, text):
    cover = _cover(tmp_path)
    (tmp_path / "cabinet.notes.md").write_text(text, encoding="utf-8")
    subject = Id(kind="aspect_node", value="demo")
    draft = fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover)
    record = _only_record(draft)
    assert record.notes == text


def test_notes_file_and_logo_absent_are_none(tmp_path):
    cover = _cover(tmp_path)
    subject = Id(kind="aspect_node", value="demo")
    draft = fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover)
    record = _only_record(draft)
    assert record.notes is None
    assert record.logo is None


def test_logo_file_present_is_read(tmp_path):
    cover = _cover(tmp_path)
    logo = tmp_path / "logo.svg"
    logo.write_text("<svg></svg>", encoding="utf-8")
    subject = Id(kind="aspect_node", value="demo")
    draft = fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover, logo=logo)
    record = _only_record(draft)
    assert record.logo == "<svg></svg>"


def test_missing_logo_names_the_path(tmp_path):
    cover = _cover(tmp_path)
    logo = tmp_path / "does-not-exist.svg"
    subject = Id(kind="aspect_node", value="demo")
    with pytest.raises(FileNotFoundError, match=re.escape(logo.name)):
        fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover, logo=logo)


def test_key_holds_the_cover_stem_the_preset_and_the_subject(tmp_path):
    cover = _cover(tmp_path, name="my-panel.md")
    subject = Id(kind="aspect_node", value="demo")
    draft = fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover)
    (record,) = draft.records()
    assert record.key == ("document", "my-panel", "CABINET_SCHEMATIC", "demo")


def test_two_documents_with_one_stem_and_equal_content_dedupe(tmp_path):
    cover = _cover(tmp_path)
    subject = Id(kind="aspect_node", value="demo")
    first = fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover)
    second = fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover)
    merged = merge(first, second)
    assert len(merged.records()) == 1


def test_two_documents_with_one_stem_and_different_subjects_merge(tmp_path):
    cover = _cover(tmp_path)
    first = fr.document(DocumentPreset.CABINET_SCHEMATIC, "a", cover=cover)
    second = fr.document(DocumentPreset.CABINET_SCHEMATIC, "b", cover=cover)
    assert len(merge(first, second).records()) == 2


def test_notice_defaults_to_empty_and_is_stored(tmp_path):
    cover = _cover(tmp_path)
    subject = Id(kind="aspect_node", value="demo")
    plain = _only_record(fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover))
    noted = _only_record(fr.document(DocumentPreset.CABINET_SCHEMATIC, subject, cover=cover, notice="(c) Demo AS"))
    assert (plain.notice, noted.notice) == ("", "(c) Demo AS")
