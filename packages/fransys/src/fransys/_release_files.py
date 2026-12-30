"""Released files never change: `verify` re-hashes every release folder."""

import hashlib
from pathlib import Path

lazy from fransys_model.kernel import Finding

from ._codes import finding
from ._release_reader import (
    BASELINE_FILES,
    file_bytes,
    folder_files,
    has_manifest,
    read_manifest,
    read_release,
    release_folders,
)

# Text exports only: a Windows git checkout may turn their LF into CRLF; a PDF never is.
_TEXT_SUFFIXES = frozenset({".csv", ".json", ".md", ".xml", ".html", ".svg", ".dxf", ".txt"})


def _finding(code: str, release_name: str, folder: Path, detail: str) -> Finding:
    return finding(code, (), f"{release_name} {folder.name}: {detail}")


def _same(data: bytes, relative: str, expected: str) -> bool:
    """Whether `data` hashes to `expected`; a text file also passes with CRLF read as LF."""
    if hashlib.sha256(data).hexdigest() == expected:
        return True
    if Path(relative).suffix not in _TEXT_SUFFIXES:
        return False
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() == expected


def manifest_broken(folder: Path) -> bool:
    """Whether `folder`'s manifest exists and `read_manifest` refuses it."""
    if not has_manifest(folder):
        return False
    try:
        read_manifest(folder)
    except ValueError:
        return True
    return False


def _manifest_finding(folder: Path) -> Finding | None:
    """The finding for a missing or broken manifest, else `None`."""
    name = folder.parent.name
    if not has_manifest(folder):
        return _finding("RELEASE_FILE_MISSING", name, folder, BASELINE_FILES["manifest"])
    if manifest_broken(folder):
        return _finding("RELEASE_FILE_CHANGED", name, folder, BASELINE_FILES["manifest"])
    return None


def folder_findings(folder: Path) -> list[Finding]:
    """Every missing, changed and unlisted file of one release folder."""
    bad_manifest = _manifest_finding(folder)
    if bad_manifest is not None:
        return [bad_manifest]
    release = read_release(folder)
    findings: list[Finding] = []
    for relative, expected in release.files:
        data = file_bytes(folder, relative)
        if data is None:
            findings.append(_finding("RELEASE_FILE_MISSING", release.name, folder, relative))
        elif not _same(data, relative, expected):
            findings.append(_finding("RELEASE_FILE_CHANGED", release.name, folder, relative))
    listed = {relative for relative, _ in release.files} | {BASELINE_FILES["manifest"]}
    for relative in sorted(folder_files(folder) - listed):
        detail = f"{relative} (not in the manifest)"
        findings.append(_finding("RELEASE_FILE_CHANGED", release.name, folder, detail))
    return findings


def release_file_findings(baselines: Path) -> tuple[Finding, ...]:
    """`RELEASE_FILE_CHANGED` and `RELEASE_FILE_MISSING` over every release under `baselines`."""
    return tuple(f for folder in release_folders(baselines) for f in folder_findings(folder))
