"""`fr.settings` merges a consumer's TOML file over our defaults, key by key (SETTINGS ST2, ST7)."""

lazy from pathlib import Path

import fransys as fr
import pytest

pytestmark = pytest.mark.wp("facade")

BLOCK = fr.PageKind.BLOCK_DIAGRAM


def _file(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "fransys.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_our_defaults_are_a3_with_the_block_diagram_on_a2() -> None:
    s = fr.settings()
    assert s.paper["default"] == "A3"
    assert dict(s.paper_by_kind) == {BLOCK: "A2"}
    assert s.layout["row_gap"] == 24


def test_a_consumer_file_cannot_change_a_format_the_set_is_closed(tmp_path: Path) -> None:
    with pytest.raises(fr.SettingsError, match=r"\[paper\.formats\] is closed: the formats are A3, A2, all landscape"):
        fr.settings(_file(tmp_path, "[paper.formats.A3]\nframe_columns = 9\n"))
    with pytest.raises(fr.SettingsError, match=r"\[paper\.formats\] is closed"):
        fr.settings(_file(tmp_path, '[paper.formats.A5]\nname = "A5"\n'))


def test_a_consumer_default_paper_replaces_ours(tmp_path: Path) -> None:
    assert fr.settings(_file(tmp_path, '[paper]\ndefault = "A2"\n')).paper["default"] == "A2"


def test_an_unknown_table_raises(tmp_path: Path) -> None:
    with pytest.raises(fr.SettingsError, match=r"table \[papper\] is not a settings table"):
        fr.settings(_file(tmp_path, "[papper]\nx = 1\n"))


def test_every_table_the_refusal_lists_as_known_is_accepted(tmp_path: Path) -> None:
    with pytest.raises(fr.SettingsError) as refused:
        fr.settings(_file(tmp_path, "[papper]\nx = 1\n"))
    names = str(refused.value).split("known: ")[1].split(", ")
    assert "words" in names
    fr.settings(_file(tmp_path, "".join(f"[{name.strip()}]\n" for name in names)))


def test_a_per_kind_key_in_the_file_raises(tmp_path: Path) -> None:
    with pytest.raises(fr.SettingsError, match=r"fr\.settings\(paper="):
        fr.settings(_file(tmp_path, '[paper]\nblock_diagram = "A2"\n'))


def test_paper_names_a_format_per_kind_and_an_unknown_one_raises() -> None:
    assert dict(fr.settings(paper={BLOCK: "A3"}).paper_by_kind) == {BLOCK: "A3"}
    with pytest.raises(
        fr.SettingsError,
        match=r'fr\.settings\(paper=\) for BLOCK_DIAGRAM "A5" is not a paper format; known: A3, A2',
    ):
        fr.settings(paper={BLOCK: "A5"})


def test_a_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(fr.SettingsError, match="does not exist"):
        fr.settings(tmp_path / "nope.toml")


def test_a_model_only_build_takes_settings_and_the_result_carries_them() -> None:
    chosen = fr.settings(paper={BLOCK: "A3"})
    result = fr.build(fr.design("demo_parts"), settings=chosen)
    assert result.settings is chosen
    assert fr.build(fr.design("demo_parts")).settings == fr.settings()


def test_our_pdf_table_holds_the_list_share_gutter_and_page_numbers() -> None:
    assert dict(fr.settings().pdf) == {
        "list_share_pct": 40,
        "list_gutter_pct": 20,
        "page_margin_mm": 5,
        "cable_run_header_mm": 11,
        "bridge_column_mm": 15,
        "core_piece_rows": 40,
        "cable_block_gap_mm": 4,
        "cover_gap_mm": 5,
    }


def test_table_names_lists_the_merged_tables_and_each_is_readable(tmp_path: Path) -> None:
    s = fr.settings(_file(tmp_path, '[words]\nside_a = "Side A (field)"\n'))
    assert "words" in s.table_names
    assert {"pdf", "look", "layout"} <= set(s.table_names)
    assert "paper" not in s.table_names
    assert all(s.table(n) is not None for n in s.table_names)
