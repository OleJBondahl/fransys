"""The build factory (TSR-FACTORY-1): one build per key, a key that names every input, and the refusals."""

import ast
import os
import re
import subprocess
import sys
from types import SimpleNamespace
from typing import cast, get_overloads, get_type_hints
from unittest import mock
lazy from pathlib import Path

import _factory
import _factory_store as store
import fransys as fr
import fransys_parts
import pytest
from _factory_store import ENV
from demo_designs import cabinet_design

SPLIT_PAPER = {fr.PageKind.SCHEMATIC: "A2"}


@pytest.fixture(scope="module")
def parts():
    return fransys_parts.load("demo_parts")


def _stub(tag: str, drawings: dict[str, int] | None = None) -> fr.BuildResult:
    """A picklable build stand-in with the fields the store digests and `note` reads, taped under the request running."""
    made = cast(
        "fr.BuildResult", cast("object", SimpleNamespace(model=SimpleNamespace(digest=tag), findings=(), page_svgs={}, drawings=drawings or {}))
    )
    _factory.taped(made)
    return made


def _count(calls: list[int], tag: str):
    return lambda: calls.append(1) or _stub(tag)


def test_a_second_ask_is_the_first_object_and_builds_once():
    calls: list[int] = []
    first = _factory.built(builder=("once", 1), make=_count(calls, "x"))
    assert _factory.built(builder=("once", 1), make=_count(calls, "x")) is first
    assert len(calls) == 1
    assert _factory.built(builder=("once", 2), make=_count(calls, "x")) is not first


def test_fresh_builds_again_and_keeps_nothing():
    calls: list[int] = []
    first = _factory.built(builder=("fresh", 1), make=_count(calls, "x"))
    again = _factory.built(builder=("fresh", 1), make=_count(calls, "x"), fresh=True)
    assert again is not first
    assert _factory.built(builder=("fresh", 1), make=_count(calls, "x")) is first
    assert len(calls) == 2


def test_an_active_spy_refuses_the_build_and_fresh_is_the_way_out():
    with mock.patch.object(_factory, "SPIES", [1]):  # not `MonkeyPatch`: a held patch refuses the ask for its own reason
        with pytest.raises(_factory.PatchedBuildError, match="fresh=True"):
            _factory.built(builder=("spied", 1), make=lambda: _stub("s"))
        assert _factory.built(builder=("spied", 1), make=lambda: _stub("s"), fresh=True) is not None


def test_settings_that_differ_in_paper_are_two_builds(parts):
    a3 = _factory.built(parts, cabinet_design(parts).draft(), settings=fr.settings())
    a2 = _factory.built(parts, cabinet_design(parts).draft(), settings=fr.settings(paper=SPLIT_PAPER))
    assert a2 is not a3
    assert _factory.built(parts, cabinet_design(parts).draft(), settings=fr.settings()) is a3


def test_settings_that_differ_in_a_merged_table_are_two_builds(parts, tmp_path: Path):
    toml = tmp_path / "settings.toml"
    toml.write_text('[words]\nside_a = "Side Z"\n', encoding="utf-8")
    plain = _factory.built(parts, cabinet_design(parts).draft(), settings=fr.settings())
    worded = _factory.built(parts, cabinet_design(parts).draft(), settings=fr.settings(toml))
    assert worded is not plain


def test_a_salt_and_a_releases_folder_are_each_part_of_the_key(parts, tmp_path: Path):
    plain = _factory.built(parts, cabinet_design(parts).draft())
    salted = _factory.built(parts, cabinet_design(parts).draft(), salt="factory-a")
    assert salted is not plain
    assert _factory.built(parts, cabinet_design(parts).draft(), salt="factory-b") is not salted
    (tmp_path / "release.txt").write_text("one", encoding="utf-8")
    assert _factory.built(parts, cabinet_design(parts).draft(), releases=tmp_path) is not plain


def test_a_listener_hears_a_miss_and_a_hit():
    heard: list[object] = []
    with mock.patch.object(_factory, "listeners", [lambda result, _key: heard.append(result)]):
        first = _factory.built(builder=("heard", 1), make=lambda: _stub("s"))
        assert heard == [first]
        assert _factory.built(builder=("heard", 1), make=lambda: _stub("s")) is first
        assert heard == [first, first]


_LAZY_MODULES = (
    "tests/test_listing_golden.py",
    "tests/test_baseline_rules_listing.py",
    "packages/fransys/tests/test_report.py",
    "packages/fransys/tests/test_build_errors_text.py",
)
_BUILD_CALLS = {"build", "built", "cases", "_all_moves", "_demo_models"}


def _import_time_builds(source: str) -> list[str]:
    """The builds a module runs when it is imported: a call in a statement outside every `def` and `class` body (decorators run too)."""
    found: list[str] = []
    for top in ast.parse(source).body:
        nodes = top.decorator_list if isinstance(top, ast.FunctionDef | ast.ClassDef) else [top]
        calls = (n for node in nodes for n in ast.walk(node) if isinstance(n, ast.Call))
        found += [name for c in calls if (name := getattr(c.func, "attr", getattr(c.func, "id", ""))) in _BUILD_CALLS]
    return found


def test_the_scan_sees_a_build_at_module_level() -> None:
    assert _import_time_builds("_M = fr.build(d).model\n@pytest.mark.parametrize('x', [built(d)])\ndef test(x): cases()\n") == ["build", "built"]


@pytest.mark.parametrize("path", _LAZY_MODULES)
def test_no_module_builds_at_collection(path: str) -> None:
    """COLLECT-LAZY: collecting a module builds nothing; its builds run in a test, through the factory."""
    assert _import_time_builds((Path(__file__).resolve().parents[1] / path).read_text(encoding="utf-8")) == []


def test_the_door_takes_a_value_that_is_no_build_and_keys_on_its_builder():
    calls: list[int] = []
    value = _factory.built(builder=("any", 1), make=lambda: calls.append(1) or SimpleNamespace(rows=(1, 2)))
    assert value.rows == (1, 2)
    assert _factory.built(builder=("any", 1), make=lambda: calls.append(1) or SimpleNamespace(rows=(3,))) is value
    assert _factory.built(builder=("any", 2), make=lambda: SimpleNamespace(rows=(3,))).rows == (3,)
    assert len(calls) == 1


def test_a_tuple_round_trips_through_the_store(tmp_path: Path):
    kept = (_stub("t"), ["abc"])
    store.stored("tuple", lambda: kept, tmp_path, label="a tuple")
    again = store.stored("tuple", lambda: pytest.fail("rebuilt"), tmp_path, label="a tuple")
    assert again[0].model.digest == "t"
    assert again[1] == ["abc"]
    path = tmp_path / "tuple.pkl"
    path.write_bytes(path.read_bytes().replace(b"abc", b"abd"))
    with pytest.raises(store.StoreMismatchError, match=r"tuple\.pkl"):
        store.stored("tuple", lambda: pytest.fail("rebuilt"), tmp_path, label="a tuple")


def test_a_value_that_does_not_pickle_names_its_builder(tmp_path: Path):
    with mock.patch.dict(os.environ, {ENV: str(tmp_path)}), pytest.raises(TypeError, match=re.escape(repr(("lam", 1)))):
        _factory.built(builder=("lam", 1), make=lambda: SimpleNamespace(f=lambda: 1))


def test_a_str_set_loads_under_another_hash_seed(tmp_path: Path):
    code = (
        "import sys; from pathlib import Path; import _factory_store as s\n"
        "w = Path(sys.argv[1])\n"
        "if sys.argv[2] == 'store': s.stored('k', lambda: ({'a', 'b', 'c', 'd', 'e'}, 'x'), w, label='k')\n"
        "else: assert s.stored('k', lambda: sys.exit('rebuilt'), w, label='k')[0] == set('abcde')\n"
    )
    for seed, step in (("1", "store"), ("2", "load")):
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(Path(__file__).parent)}
        done = subprocess.run([sys.executable, "-c", code, str(tmp_path), step], env=env, capture_output=True, text=True, check=False)  # noqa: S603 - fixed interpreter and script
        assert done.returncode == 0, done.stderr


def test_a_folded_function_builds_once_per_arguments():
    calls: list[int] = []

    @_factory.folded
    def make(n: int, *, tag: str = "a") -> SimpleNamespace:
        calls.append(1)
        return SimpleNamespace(n=n, tag=tag)

    assert make(1) is make(1)
    assert make(2).n == 2
    assert make(1, tag="b").tag == "b"
    assert len(calls) == 3


def test_a_build_the_door_serves_has_its_drawn_pages_noted(tmp_path: Path):
    import _drawn_pages

    with mock.patch.dict(os.environ, {ENV: str(tmp_path)}), mock.patch.object(_factory, "_MEMO", {}):
        _factory.built(builder=("noted", 1), make=lambda: _stub("door-noted", {"p": 1}))
        _drawn_pages._NOTED.pop("door-noted", None)  # a worker that only loads
        _factory._MEMO.clear()
        _factory.built(builder=("noted", 1), make=lambda: pytest.fail("rebuilt"))
    assert _drawn_pages.drawn_pages(SimpleNamespace(digest="door-noted")) == {"p": 1}  # ty: ignore[invalid-argument-type] - a stand-in with the one field read
    _drawn_pages._NOTED.pop("door-noted", None)


def test_built_without_make_is_typed_as_a_build_result():
    """The make-less overload returns the BuildResult, so no caller casts it (R4424)."""
    make_less = get_overloads(_factory.built)[0]
    assert get_type_hints(make_less)["return"] is fr.BuildResult


def _heard_during(*asks) -> list[fr.BuildResult]:
    """The builds listeners were told while ASKS ran, in order."""
    heard: list[fr.BuildResult] = []
    with mock.patch.object(_factory, "listeners", [lambda result, _key: heard.append(result)]):
        for ask in asks:
            ask()
    return heard


def test_a_request_tells_every_build_it_made_and_not_its_value(tmp_path: Path):
    """A body with two builds that returns the second tells both, in order, on a miss, a memo hit and a store load."""
    first, second = _stub("two-a"), _stub("two-b")
    taped_twice = lambda: (_factory.taped(first, "key-a"), _factory.taped(second, "key-b"), second)[-1]  # noqa: E731 - one request body
    with mock.patch.dict(os.environ, {ENV: str(tmp_path)}), mock.patch.object(_factory, "_MEMO", {}):
        keys: list[str] = []
        with mock.patch.object(_factory, "listeners", [lambda result, key: keys.append(f"{result.model.digest}:{key}")]):
            _factory.built(builder=("two", 1), make=taped_twice)
            _factory.built(builder=("two", 1), make=taped_twice)
            _factory._MEMO.clear()
            _factory.built(builder=("two", 1), make=taped_twice)
    assert keys == ["two-a:key-a", "two-b:key-b"] * 3


def test_a_value_that_is_no_build_tells_the_builds_it_holds_and_a_body_with_none_tells_nothing():
    heard = _heard_during(
        lambda: _factory.built(builder=("holds", 1), make=lambda: (_stub("holds"), 1)),
        lambda: _factory.built(builder=("none", 1), make=lambda: SimpleNamespace(rows=(1,))),
    )
    assert [r.model.digest for r in heard] == ["holds"]


def test_a_request_inside_another_tells_once_from_the_outermost():
    outer = lambda: (_factory.built(builder=("in", 1), make=lambda: _stub("inner")), _stub("outer"))  # noqa: E731 - one request body
    heard = _heard_during(lambda: _factory.built(builder=("out", 1), make=outer), lambda: _factory.built(builder=("out", 1), make=outer))
    assert [r.model.digest for r in heard] == ["inner", "outer"] * 2


def test_taped_files_a_build_again_to_set_its_key_and_is_false_outside_a_request():
    made = _stub("filed")
    assert _factory.taped(made) is False
    keys: list[str] = []

    def body() -> fr.BuildResult:
        _factory.taped(made)
        assert _factory.taped(made, "set-later")
        return made

    with mock.patch.object(_factory, "listeners", [lambda _result, key: keys.append(key)]):
        _factory.built(builder=("filed", 1), make=body)
    assert keys == ["set-later"]


def test_an_ask_under_a_held_patch_is_refused_hit_and_miss_and_a_fresh_ask_keeps_nothing():
    """TSR-DOOR-PATCH: a patched build is never kept under the unpatched key; an env patch counts as a held patch."""
    versions: list[int] = []
    make = lambda: _stub(f"v{len(versions)}", versions.append(1) or {})  # noqa: E731 - one builder
    first = _factory.built(builder=("poison", 1), make=make)
    with pytest.MonkeyPatch.context() as held:
        held.setattr(_factory, "ambient_salt", _factory.ambient_salt)  # a patch that changes nothing still marks the ask
        with pytest.raises(_factory.PatchedBuildError, match="fresh=True"):
            _factory.built(builder=("poison", 1), make=make)
        with pytest.raises(_factory.PatchedBuildError):
            _factory.built(builder=("poison", 2), make=make)
        patched = _factory.built(builder=("poison", 1), make=make, fresh=True)
    assert patched is not first
    assert _factory.built(builder=("poison", 1), make=make) is first
    with pytest.MonkeyPatch.context() as held:
        held.setenv("TSR_DOOR_PATCH", "1")
        with pytest.raises(_factory.PatchedBuildError):
            _factory.built(builder=("poison", 1), make=make)


def test_a_load_proves_each_taped_builds_content_and_a_value_that_is_no_build_its_bytes(tmp_path: Path):
    """An entry whose value is a taped build digests that build's content, whatever the bytes; any other value adds its bytes."""
    page = SimpleNamespace(model=SimpleNamespace(digest="d"), findings=(), page_svgs={"p": "<svg>page</svg>"}, drawings={})
    entry = store.Entry(page, [(page, "k")])
    assert store.result_digest(entry, b"one pickle") == store.result_digest(entry, b"another pickle")
    holder = store.Entry((page, 1), [(page, "k")])
    assert store.result_digest(holder, b"one pickle") != store.result_digest(holder, b"another pickle")
    store.stored("entry", lambda: entry, tmp_path, label="an entry")
    path = tmp_path / "entry.pkl"
    path.write_bytes(path.read_bytes().replace(b"<svg>page", b"<svg>pagf"))
    with pytest.raises(store.StoreMismatchError, match=r"entry\.pkl"):
        store.stored("entry", lambda: pytest.fail("rebuilt"), tmp_path, label="an entry")
