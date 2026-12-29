"""The one reader of release folders (and of a consumer's symbol folder): no other facade code opens a file in one.

A release folder is `<root>/<name>/<version>.<revision>/`. Reads here are text for the stored
listing and numbering (universal newlines, so a CRLF checkout reads like LF) and bytes for hashes.
"""

import dataclasses
import hashlib
import json
import re
from typing import Any
lazy from pathlib import Path

from fransys_model.derive import baseline, numbering_pins
from fransys_model.derive.baseline import (
    ManifestFacts,
    ManifestNested,
    ManifestVersion,
    ManifestWarning,
    StoredRelease,
    StoredReleases,
)
from fransys_model.kernel import ModelError, model_digest, natural_sorted

_REVISION_DIR_RE = re.compile(r"[0-9]+\.[0-9]+")
# Every file a release folder holds beside its exports, by role, as its path in the folder (R07).
BASELINE_FILES = {
    "listing": "baseline/listing.json",
    "numbering": "baseline/numbering.json",
    "manifest": "baseline/manifest.json",
    "changes_md": "changes.md",
    "changes_csv": "changes.csv",
}


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Release:
    """One release folder under a releases root, read from its manifest.

    `name`, `version` and `revision` come from the folder's path. The rest comes from
    `baseline/manifest.json`; a folder with no manifest has them empty. `packages` and `part_libraries`
    are (name, version) pins, `warnings` the WARNINGs the release was cut with (code, subjects,
    message), `files` (path, sha256) pairs. `path` is the folder.
    """

    name: str
    version: int
    revision: int
    interface: str
    listing_digest: str
    packages: tuple[ManifestVersion, ...]
    part_libraries: tuple[ManifestVersion, ...]
    warnings: tuple[ManifestWarning, ...]
    nested: tuple[ManifestNested, ...]
    files: tuple[tuple[str, str], ...]
    path: Path


def revision_dirs(parent: Path) -> tuple[Path, ...]:
    """The `<version>.<revision>` folders of `parent`, in integer order; none when it is missing."""
    if not parent.is_dir():
        return ()
    found = [p for p in parent.iterdir() if p.is_dir() and _REVISION_DIR_RE.fullmatch(p.name)]
    return tuple(sorted(found, key=_folder_order))


def _folder_order(folder: Path) -> tuple[int, int]:
    version, revision = folder.name.split(".")
    return int(version), int(revision)


def manifest_path(folder: Path) -> Path:
    """Where `folder`'s manifest is, whether or not it exists."""
    return folder / BASELINE_FILES["manifest"]


def has_manifest(folder: Path) -> bool:
    """Whether `folder` has a `baseline/manifest.json`."""
    return manifest_path(folder).is_file()


def _text(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.is_file() else None


def stored_listing(folder: Path) -> str | None:
    """`folder`'s stored `baseline/listing.json` text, or `None` when it has none."""
    return _text(folder / BASELINE_FILES["listing"])


def listed_siblings(parent: Path) -> tuple[tuple[Path, str], ...]:
    """Each `<version>.<revision>` folder of `parent` that has a stored listing, with its text."""
    pairs = ((folder, stored_listing(folder)) for folder in revision_dirs(parent))
    return tuple((folder, text) for folder, text in pairs if text is not None)


def file_bytes(folder: Path, relative: str) -> bytes | None:
    """The raw bytes of `relative` (a manifest path) inside `folder`, or `None` when it is gone."""
    path = folder / relative
    return path.read_bytes() if path.is_file() else None


def folder_files(folder: Path) -> frozenset[str]:
    """Every file below `folder`, as `/`-separated paths relative to it."""
    return frozenset(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def folder_texts(folder: Path, suffix: str) -> dict[str, str] | None:
    """The text of each `*suffix` file of `folder` by stem, in name order; none when it is no folder."""
    if not folder.is_dir():
        return None
    found = {p.stem: p.read_text(encoding="utf-8") for p in folder.glob(f"*{suffix}")}
    return {stem: found[stem] for stem in natural_sorted(found)}


def released_revisions(parent: Path) -> frozenset[tuple[int, int]]:
    """`(version, revision)` of every folder of `parent` that holds a stored listing."""
    return frozenset(_folder_order(folder) for folder, _ in listed_siblings(parent))


def _broken(folder: Path, why: str) -> ValueError:
    return ValueError(f"{manifest_path(folder)}: {why}")


def manifest_data(folder: Path) -> dict[str, Any]:
    """`folder`'s manifest, parsed whole.

    Raises `ValueError` naming the manifest when it is missing or does not parse to an object.
    """
    try:
        data = json.loads(manifest_path(folder).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise _broken(folder, f"cannot be read ({error!r})") from error
    if not isinstance(data, dict):
        raise _broken(folder, "is not a JSON object")
    return data


def stored_fransys_version(folder: Path) -> str | None:
    """The `fransys` whose rules `folder`'s listing holds, by `derive.baseline.rules_version`.

    `None` when the manifest is missing or names no `fransys`. A broken manifest raises `ValueError` (see `read_manifest`).
    """
    if not has_manifest(folder):
        return None
    return baseline.rules_version(read_manifest(folder))


def read_manifest(folder: Path) -> ManifestFacts:
    """The `ManifestFacts` of `folder`'s manifest, parsed once by `derive.baseline.manifest_facts`.

    Raises `ValueError` naming the manifest and the fix when it cannot be read or lacks a key.
    The manifest must exist; `read_release` handles a folder without one.
    """
    try:
        return baseline.manifest_facts(manifest_path(folder).read_text(encoding="utf-8"))
    except (OSError, ValueError, ModelError) as error:
        raise _broken(folder, f"{error}; restore it from version control or release the unit again") from error


def read_release(folder: Path) -> Release:
    """The `Release` of one `<root>/<name>/<version>.<revision>` folder.

    Raises `ValueError` naming the manifest when it exists and is broken.
    """
    version, revision = _folder_order(folder)
    identity = {"name": folder.parent.name, "version": version, "revision": revision}
    if not has_manifest(folder):
        return Release(**identity, interface="", listing_digest="", packages=(), part_libraries=(), warnings=(), nested=(), files=(), path=folder)
    facts = read_manifest(folder)
    return Release(
        **identity,
        interface=facts.interface,
        listing_digest=facts.listing_digest,
        packages=facts.packages,
        part_libraries=facts.part_libraries,
        warnings=facts.warnings,
        nested=facts.nested,
        files=tuple((one.path, one.sha256) for one in facts.files),
        path=folder,
    )


def release_folders(root: Path) -> tuple[Path, ...]:
    """Every release folder under `root`, in (name, version, revision) order."""
    if not root.is_dir():
        return ()
    names = sorted(p for p in root.iterdir() if p.is_dir())
    return tuple(folder for name in names for folder in revision_dirs(name))


def releases(root: Path) -> tuple[Release, ...]:
    """Output: every release folder under `root`, read from its manifest.

    They come in name, version, revision order.

    `root` holds `<name>/<version>.<revision>/` folders, as `fr.release` writes them. Versions and
    revisions sort as integers. A folder with no manifest is listed with empty `interface`,
    `listing_digest`, `packages`, `part_libraries`, `warnings`, `nested` and `files`. A missing `root` gives `()`.

    Raises:
        ValueError: a manifest does not parse or lacks a key; the message names its path.

    Does not write files, check a file's hash or read any model.
    """
    return tuple(read_release(folder) for folder in release_folders(root))


def read_stored(parent: Path) -> StoredReleases:
    """Every release folder of `parent` (`<into>/<name>/`) that has a stored listing, read once.

    The one fill of `StoredReleases`: derive chooses the previous release and the pin source.
    """
    stored = []
    for folder, listing_text in listed_siblings(parent):
        numbering_text = _text(folder / BASELINE_FILES["numbering"])
        numbering = None if numbering_text is None else numbering_pins.loads(numbering_text)
        stored.append(
            StoredRelease(
                folder=folder.name,
                listing=baseline.loads(listing_text),
                numbering=numbering,
            )
        )
    return StoredReleases(releases=tuple(stored))


def tree_hash(root: Path) -> str:
    """The digest of each file's SHA-256 by its path under `root`; `model_digest` fixes the order."""
    return model_digest({p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()})
