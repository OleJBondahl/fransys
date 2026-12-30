"""`fr.releases`, the one reader of release folders: order, a missing manifest, a broken one."""

import dataclasses
import json

import fransys as fr
import pytest


def _manifest(folder, *, interface="1", text=None, **lists) -> None:
    """`lists`: `nested`, `files` (pairs), `packages`, `part_libraries`, `warnings`; each defaults to empty."""
    (folder / "baseline").mkdir(parents=True, exist_ok=True)
    data: dict[str, object] = {key: [dict(r) for r in lists.get(key, ())] for key in ("nested", "packages", "part_libraries", "warnings")}
    data["files"] = [{"path": p, "sha256": h} for p, h in lists.get("files", ())]
    data |= {"listing_digest": "d" * 64, "unit": {"interface": interface}}
    (folder / "baseline" / "manifest.json").write_text(json.dumps(data) if text is None else text, encoding="utf-8")


def test_releases_sort_by_name_then_integer_version_and_revision(tmp_path):
    for name, folder in (("b", "1.1"), ("a", "1.10"), ("a", "1.9"), ("a", "2.1")):
        _manifest(tmp_path / name / folder)
    got = [(r.name, r.version, r.revision) for r in fr.releases(tmp_path)]
    assert got == [("a", 1, 9), ("a", 1, 10), ("a", 2, 1), ("b", 1, 1)]


def test_a_release_carries_its_manifest_fields(tmp_path):
    pin = {"name": "board", "version": 1, "revision": 3, "listing_digest": "e" * 64}
    _manifest(tmp_path / "cab" / "1.2", interface="7", nested=[pin], files=[("a.csv", "f" * 64)])
    (release,) = fr.releases(tmp_path)
    assert release.interface == "7"
    assert release.listing_digest == "d" * 64
    assert [dataclasses.asdict(one) for one in release.nested] == [pin]
    assert release.files == (("a.csv", "f" * 64),)
    assert release.path == tmp_path / "cab" / "1.2"


def test_a_release_carries_its_packages_part_libraries_and_warnings(tmp_path):
    pins = [{"name": "fransys", "version": "0.19.0"}, {"name": "fransys-model", "version": "0.19.0"}]
    libraries = [{"name": "demo-parts", "version": "0.1.0"}]
    warning = {"code": "UNIT_WARNING", "subjects": ["-K1", "-K2"], "message": "m"}
    _manifest(tmp_path / "cab" / "1.1", packages=pins, part_libraries=libraries, warnings=[warning])
    (release,) = fr.releases(tmp_path)
    assert [(r.name, r.version) for r in release.packages] == [("fransys", "0.19.0"), ("fransys-model", "0.19.0")]
    assert [(r.name, r.version) for r in release.part_libraries] == [("demo-parts", "0.1.0")]
    assert [(w.code, w.subjects, w.message) for w in release.warnings] == [("UNIT_WARNING", ("-K1", "-K2"), "m")]


def test_a_folder_with_no_manifest_is_listed_empty(tmp_path):
    (tmp_path / "cab" / "1.1").mkdir(parents=True)
    (release,) = fr.releases(tmp_path)
    assert (release.interface, release.listing_digest) == ("", "")
    assert release.packages == release.part_libraries == release.warnings == release.nested == release.files == ()


def test_names_that_are_not_revisions_and_a_missing_root_are_skipped(tmp_path):
    (tmp_path / "cab" / ".release-x").mkdir(parents=True)
    (tmp_path / "cab" / "1.1.1").mkdir()
    (tmp_path / "cab" / "notes.txt").write_text("x", encoding="utf-8")
    assert fr.releases(tmp_path) == ()
    assert fr.releases(tmp_path / "missing") == ()


@pytest.mark.parametrize("text", ['{"listing_digest": "x", "unit"', "[]", '{"listing_digest": "x", "unit": {}}'])
def test_a_broken_manifest_raises_value_error_naming_the_path(tmp_path, text):
    _manifest(tmp_path / "cab" / "1.1", text=text)
    with pytest.raises(ValueError, match=r"cab.1\.1.baseline.manifest\.json"):
        fr.releases(tmp_path)


@pytest.mark.parametrize(
    ("key", "entry"),
    [
        ("nested", [{"name": "x"}]),
        ("files", [{"path": "a.csv"}]),
        ("packages", [{"name": "fransys"}]),
        ("part_libraries", [{"name": "p", "version": 1}]),
        ("warnings", [{"code": "C", "subjects": [1], "message": "m"}]),
        ("warnings", ["not an object"]),
    ],
)
def test_a_malformed_entry_raises_value_error_naming_the_file_and_the_key(tmp_path, key, entry):
    _manifest(tmp_path / "a" / "1.1")
    manifest = tmp_path / "a" / "1.1" / "baseline" / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data[key] = entry
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match=rf"a.1\.1.baseline.manifest\.json: .*{key}.*restore it"):
        fr.releases(tmp_path)


def _without(tmp_path, key):
    _manifest(tmp_path / "a" / "1.1", packages=[{"name": "n", "version": "1"}])
    manifest = tmp_path / "a" / "1.1" / "baseline" / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    del data[key]
    manifest.write_text(json.dumps(data), encoding="utf-8")


def test_a_manifest_from_before_warnings_reads_them_empty(tmp_path):
    _without(tmp_path, "warnings")
    (release,) = fr.releases(tmp_path)
    assert release.warnings == ()


@pytest.mark.parametrize("key", ["nested", "files", "listing_digest", "unit", "packages", "part_libraries"])
def test_a_manifest_without_a_required_key_raises(tmp_path, key):
    _without(tmp_path, key)
    with pytest.raises(ValueError, match=rf"has no `{key}`"):
        fr.releases(tmp_path)


def test_the_rules_version_is_the_last_rules_recut_else_the_fransys_pin():
    from fransys_model.derive import baseline

    data = {
        "listing_digest": "d" * 64,
        "unit": {"interface": "1"},
        "nested": [],
        "files": [],
        "part_libraries": [],
        "packages": [{"name": "fransys", "version": "0.19.0"}],
    }
    records = [
        {"reason": "rules", "cut_by": "0.20.0"},
        {"reason": "pin", "cut_by": "0.21.0"},
        {"reason": "rules", "cut_by": "0.22.0"},
        {"reason": "pin"},
    ]
    assert baseline.rules_version(baseline.manifest_facts(json.dumps(data))) == "0.19.0"
    assert baseline.rules_version(baseline.manifest_facts(json.dumps(data | {"rebaselined": records}))) == "0.22.0"
    assert baseline.rules_version(baseline.manifest_facts(json.dumps(data | {"packages": []}))) is None


@pytest.mark.parametrize("history", ["1.1", {"date": "d"}])
def test_a_history_of_the_wrong_shape_raises(tmp_path, history):
    _without(tmp_path, "warnings")
    manifest = tmp_path / "a" / "1.1" / "baseline" / "manifest.json"
    manifest.write_text(json.dumps(json.loads(manifest.read_text(encoding="utf-8")) | {"history": history}), encoding="utf-8")
    with pytest.raises(ValueError, match="history"):
        fr.releases(tmp_path)


@pytest.mark.parametrize("command", [fr.release, fr.diff])
def test_a_system_release_without_a_project_is_refused_naming_it(tmp_path, command):
    with pytest.raises(fr.FransysError, match=r"d\.project"):
        command(fr.build(fr.Design(fr.parts("demo_parts"))), tmp_path)
