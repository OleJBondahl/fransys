"""Field case: an older release holds one device name with a hyphen, and a later revision builds against it.
The bug: seeding made a label of every stored text, so the build stopped with TypeError; fixed by R6641 and R6925."""

import shutil
from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import unit_document

from fransys_model import derive
from fransys_model.vocab.tables import items

if TYPE_CHECKING:
    from pathlib import Path

_CODE = "DESIGNATION_OLD_NAME_TAKEN"


class _Open(NamedTuple):
    """Nothing is handed back."""


def _build(
    revision: int, *, releases: Path | None = None, relays: tuple[str, ...] = ("a", "b"), tag: str | None = None, version: int = 1
) -> fr.BuildResult:
    """A cabinet with relays and a nested unit `U1` whose one relay prints `-U1-K1`; `tag` is written on relay `a`."""

    @fr.unit("inner", revision=1, interface_version=1, date="2026-02-01", text="r", by="AB")
    def inner(u: Any) -> _Open:
        u.device(None, "DEMO-RLY-2CO-24", name="dev")
        return _Open()

    history = [{"revision": r, "date": "2026-01-01", "text": "r", "created": "AB"} for r in range(1, revision)]

    @fr.unit("demo-cab", revision=revision, version=version, interface_version=1, date="2026-02-01", text="r", by="AB", history=history)
    def cab(u: Any) -> _Open:
        for name in relays:
            u.device(tag if name == "a" else None, "DEMO-RLY-2CO-24", name=name)
        u.add(inner, "U1", name="sub")
        host = u.device("A1", "DEMO-PCB-IO", name="host")
        u.device("X7", "DEMO-CONN-2P", name="kid", parent=host)
        return _Open()

    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    d.add(cab, "U1")
    return fr.build(d, unit_document("demo-cab"), releases=releases)


@pytest.fixture(scope="module")
def released(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Revision 1.1 released, nested unit first."""
    into = tmp_path_factory.mktemp("old_name_releases")
    result = _build(1)
    inner = next(u for u in derive.units(result.model) if derive.unit_release(result.model, u).name == "inner")
    fr.release(result, into, unit=inner)
    fr.release(result, into, unit="demo-cab")
    return into


def _old(released: Path, into: Path, key: str, name: str = "U1-K1") -> Path:
    """A copy of `released` where the pin under `key` holds the one name `name`."""
    shutil.copytree(released, into)
    stored = next(p for p in into.rglob("numbering.json") if "demo-cab" in p.parts)
    before = stored.read_text(encoding="utf-8")
    after = before.replace(f'"key":{key},"scope":null,"text":"K1"', f'"key":{key},"scope":null,"text":"{name}"')
    if after == before:  # a key with no pin of its own: add one
        after = before.replace('"items":[', f'"items":[{{"authored":false,"code":"K","key":{key},"scope":null,"text":"{name}"}},')
    stored.write_text(after, encoding="utf-8")
    return into


@pytest.mark.parametrize(("key", "relays"), [('["a"]', ("a", "b")), ('["a"]', ("b",)), ('["dev"]', ("a", "b"))], ids=["kept", "gone", "nested-key"])
def test_the_old_name_printed_by_another_device_warns_once(released: Path, tmp_path: Path, key: str, relays: tuple[str, ...]) -> None:
    result = _build(2, releases=_old(released, tmp_path / "old", key), relays=relays)
    (warning,) = [f for f in result.findings if f.code == _CODE]
    assert warning.severity is fr.Severity.WARNING
    assert "prints '-U1-K1'" in warning.message
    assert "as the one name 'U1-K1'" in warning.message
    assert "1.1" in warning.message


@pytest.mark.parametrize(("key", "warned"), [('["kid"]', 0), ('["a"]', 1)], ids=["its-own-key", "another-key"])
def test_the_device_that_holds_the_old_name_by_its_key_is_not_warned(released: Path, tmp_path: Path, key: str, warned: int) -> None:
    result = _build(2, releases=_old(released, tmp_path / "old", key, "A1-X7"))
    assert sum(f.code == _CODE for f in result.findings) == warned


def test_the_renamed_device_is_one_renamed_line_and_releases_under_a_new_version(released: Path, tmp_path: Path) -> None:
    into = _old(released, tmp_path / "old", '["a"]')
    second = _build(2, releases=into, tag="K5")
    changes = fr.diff(second, into, unit="demo-cab", against="1.1")
    (line,) = [line for line in changes.splitlines() if "K5" in line]
    assert "K1" in line
    assert len(items(second.model)) == 5
    with pytest.raises(fr.BuildFailedError) as raised:
        fr.release(second, into, unit="demo-cab")
    assert "DESIGNATION_MOVED" in {f.code for f in raised.value.findings}
    assert fr.release(_build(1, releases=into, tag="K5", version=2), into, unit="demo-cab").name == "2.1"
