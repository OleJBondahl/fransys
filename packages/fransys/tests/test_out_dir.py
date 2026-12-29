"""`write` deletes and overwrites only the files its list names (R6703)."""

import warnings
from typing import Any, NamedTuple, cast

import fransys as fr
import pytest
from _model_build_cover import SYSTEM_PAGES

TIER = "T2"
__all__ = ["TIER"]


class _NoInterface(NamedTuple):
    """Nothing is reached from outside."""


def _built(name: str) -> fr.BuildResult:
    """A system with one placed unit released as `name`."""

    @fr.unit(name, revision=1, interface_version=1, date="2026-10-15", text="First issue", by="OJB", title="Io", number="R-2")
    def _unit(d: fr.Design) -> _NoInterface:
        d.terminal_strip("X1", "DEMO-TB-2.5", 2)
        return _NoInterface()

    d = fr.design("demo_parts", location="CAB")
    d.project(title="Out", number="P-1", customer="Co", revision=1, author="OJB")
    d.revision(1, date="2026-10-15", text="First issue", created="XX")
    d.location("CAB", "Cabinet")
    d.add(_unit, "U1")
    return fr.build(d)


def test_a_folder_with_no_list_keeps_every_file_and_warns_once(tmp_path) -> None:
    mine = [tmp_path / "P-1-vacation.txt", tmp_path / "hand-made.pdf"]
    for file in mine:
        file.write_bytes(b"mine")
    result = _built("demo-old")
    with pytest.warns(UserWarning, match=r"did not make: hand-made\.pdf\. Delete") as caught:
        fr.write(result, tmp_path)
    assert [w.filename for w in caught] == [__file__]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        fr.write(result, tmp_path)
    assert [file.read_bytes() for file in mine] == [b"mine", b"mine"]


def test_a_renamed_unit_leaves_no_folder_and_an_unlisted_target_is_refused(tmp_path) -> None:
    fr.write(_built("demo-old"), tmp_path)
    fr.write(_built("demo-new"), tmp_path)
    assert [p.name for p in (tmp_path / "units").iterdir()] == ["demo-new"]
    listed = tmp_path / ".fransys-written"
    names = listed.read_text(encoding="utf-8").splitlines()
    for text, message in ((names[1:], "is not a file write"), ([*names, "../up"], "outside the output folder")):
        listed.write_text("\n".join(text), encoding="utf-8")
        with pytest.raises(fr.FransysError, match=message):
            fr.write(_built("demo-new"), tmp_path)
        assert all((tmp_path / name).is_file() for name in names)


def test_a_rewrite_keeps_a_linked_data_folder(tmp_path) -> None:
    (tmp_path / "elsewhere").mkdir()
    out = tmp_path / "out"
    out.mkdir()
    (out / "data").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    fr.write(_built("demo-old"), out)
    fr.write(_built("demo-old"), out)
    assert (out / "data").is_symlink()
    assert any((tmp_path / "elsewhere").iterdir())


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda t: fr.write(_built("demo-old"), cast("Any", str(t))), "out_dir takes a pathlib.Path"),
        (lambda t: fr.verify(_built("demo-old"), t / "nope"), "nope is not a folder"),
        (lambda t: fr.document("system", None, pages=cast("Any", "system"), cover=t / "c.md"), "pages takes a tuple of PageKind"),
        (lambda t: fr.document("system", None, pages=SYSTEM_PAGES, cover=t / "c.md", logo=t / "c.md"), "c.md is not an SVG file"),
        (lambda t: fr.settings(t / "s.toml"), '"data_dir" must be a folder inside the output folder'),
    ],
)
def test_a_bad_argument_is_refused_where_it_is_given(tmp_path, call, message) -> None:
    (tmp_path / "c.md").write_text("# Cover", encoding="utf-8")
    (tmp_path / "s.toml").write_text('[export]\ndata_dir = "../up"\n', encoding="utf-8")
    with pytest.raises(fr.FransysError, match=message):
        call(tmp_path)
