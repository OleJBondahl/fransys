"""`[symbols] folder`: the consumer's symbol files join the build's library, or the settings refuse them."""

import re
import shutil
from importlib.resources import files
from pathlib import Path

import fransys as fr
import pytest

from electrical_symbols import LIBRARY

pytestmark = pytest.mark.wp("facade")

DEMO = Path(str(files("demo_parts").joinpath("symbols")))
GUIDE = files("fransys").joinpath("guide", "own-symbols.md").read_text(encoding="utf-8")


def _settings(tmp_path: Path, folder: str = "symbols", **extra: str) -> fr.Settings:
    shutil.copytree(DEMO, tmp_path / "symbols", dirs_exist_ok=True)
    for name, text in extra.items():
        (tmp_path / "symbols" / f"{name}.toml").write_text(text, encoding="utf-8")
    (tmp_path / "fransys.toml").write_text(f'[symbols]\nfolder = "{folder}"\n', encoding="utf-8")
    return fr.settings(tmp_path / "fransys.toml")


def test_the_folder_s_files_are_read_by_stem_and_none_is_the_default(tmp_path):
    assert fr.settings().symbols == {}
    assert set(_settings(tmp_path).symbols) == {"valve-box", "valve-make"}


def test_a_standard_symbol_s_name_a_bad_file_and_a_missing_folder_are_refused(tmp_path):
    """Can-fail: without the clash refusal the file silently shadows the standard symbol."""
    box = (DEMO / "valve-box.toml").read_text(encoding="utf-8")
    with pytest.raises(fr.SettingsError, match=r"make-contact\.toml: make-contact is a standard symbol; rename"):
        _settings(tmp_path, **{"make-contact": box.replace('"valve-box"', '"make-contact"')})
    with pytest.raises(fr.SettingsError, match=r"\[symbols\].*bad\.toml: invalid TOML.*line 1"):
        _settings(tmp_path / "b", bad="schema = = 1\n")
    with pytest.raises(fr.SettingsError, match=r"\[symbols\] folder .*nowhere does not exist; fix the path"):
        _settings(tmp_path / "c", folder="nowhere")


def test_the_guide_page_shows_the_demo_files_as_they_are():
    """Can-fail: a guide fence that drifts from its file fails here, and the guide's build runs the file."""
    fences = dict(re.findall(r'```toml title="symbols/([\w-]+)\.toml"\n(.*?)```', GUIDE, re.DOTALL))
    assert fences == {path.stem: path.read_text(encoding="utf-8") for path in DEMO.glob("*.toml")}
    assert LIBRARY.standard not in "".join(fences.values())
