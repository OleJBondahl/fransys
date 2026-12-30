"""`manifest_facts`: the one parse of a stored `baseline/manifest.json` (R3984, model-0267)."""

import json
from typing import cast

from fransys_model.kernel import ModelError

from .rows_baseline import ManifestFacts, ManifestFile, ManifestHistory, ManifestNested, ManifestVersion, ManifestWarning

__all__ = ["manifest_facts", "rules_version"]


def _field[T](row: object, key: str, kind: type[T], where: str) -> T:
    """`row[key]` as `kind`; a missing key, a non-object row or a wrong type names `where`."""
    if not isinstance(row, dict) or key not in row:
        msg = f"{where} has no `{key}`"
        raise ModelError(msg)
    value = row[key]
    if type(value) is not kind:
        msg = f"{where}: `{key}` must be a {kind.__name__}"
        raise ModelError(msg)
    return cast("T", value)


def _rows(data: dict[str, object], key: str, *, optional: bool = False) -> list[object]:
    """The list under `key`; `optional` reads a key an earlier release did not write as empty."""
    if optional and key not in data:
        return []
    return _field(data, key, list, "the manifest")


def _versions(data: dict[str, object], key: str) -> tuple[ManifestVersion, ...]:
    where = f"a `{key}` entry"
    return tuple(ManifestVersion(name=_field(row, "name", str, where), version=_field(row, "version", str, where)) for row in _rows(data, key))


def _warning(row: object) -> ManifestWarning:
    where = "a `warnings` entry"
    subjects = _field(row, "subjects", list, where)
    if not all(type(one) is str for one in subjects):
        msg = f"{where}: `subjects` must hold only strings"
        raise ModelError(msg)
    return ManifestWarning(code=_field(row, "code", str, where), subjects=tuple(subjects), message=_field(row, "message", str, where))


def _nested(row: object) -> ManifestNested:
    where = "a `nested` entry"
    return ManifestNested(
        name=_field(row, "name", str, where),
        version=_field(row, "version", int, where),
        revision=_field(row, "revision", int, where),
        listing_digest=_field(row, "listing_digest", str, where),
    )


def _file(row: object) -> ManifestFile:
    return ManifestFile(path=_field(row, "path", str, "a `files` entry"), sha256=_field(row, "sha256", str, "a `files` entry"))


def _recut_by(data: dict[str, object]) -> str | None:
    for record in reversed(_rows(data, "rebaselined", optional=True)):
        if isinstance(record, dict) and record.get("reason") == "rules" and isinstance(record.get("cut_by"), str):
            return cast("str", record["cut_by"])
    return None


def _history(data: dict[str, object]) -> ManifestHistory | None:
    if data.get("history") is None:
        return None
    row, keys = _field(data, "history", dict, "the manifest"), ("date", "text", "created", "checked", "approved")
    return ManifestHistory(**{key: _field(row, key, str, "`history`") for key in keys})


def rules_version(facts: ManifestFacts) -> str | None:
    """The `fransys` whose rules the stored listing holds: its last re-cut, else the `fransys` pin; `None` with neither."""
    return facts.recut_by or next((pin.version for pin in facts.packages if pin.name == "fransys"), None)


def manifest_facts(text: str) -> ManifestFacts:
    """The facts of a stored manifest's JSON `text`.

    Raises `ValueError` naming the missing or mistyped key; the caller adds the path and the fix.
    `warnings` was added to the manifest on 2026-10-05, after the first releases: a manifest without
    it reads it empty, and a missing or null `history` reads `None`. Every other missing key is an error.
    """
    try:
        data = json.loads(text)
    except ValueError as error:
        msg = f"the manifest is not JSON ({error})"
        raise ModelError(msg) from error
    return ManifestFacts(
        interface=_field(_field(data, "unit", dict, "the manifest"), "interface", str, "`unit`"),
        listing_digest=_field(data, "listing_digest", str, "the manifest"),
        packages=_versions(data, "packages"),
        part_libraries=_versions(data, "part_libraries"),
        warnings=tuple(_warning(row) for row in _rows(data, "warnings", optional=True)),
        nested=tuple(_nested(row) for row in _rows(data, "nested")),
        files=tuple(_file(row) for row in _rows(data, "files")),
        recut_by=_recut_by(data),
        history=_history(data),
    )
